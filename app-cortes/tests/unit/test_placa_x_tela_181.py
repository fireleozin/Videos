"""1.8.1 (print da dona): o desfoque automático de placas cobria a TELA DO CELULAR no suporte com borrões enormes.
Imagens e detecções sintéticas (nunca mídia de verdade): tela escura com letra clara, etiqueta de preço do mapa, placa
clara, placa à noite, placa vermelha antiga, placa em movimento, e o teto de tamanho das caixas."""
from types import SimpleNamespace

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from cortes_app import config, editor_render as er, placas, placas_ia, placas_tela as pt  # noqa: E402

W, H = 800, 450


def _fonte(tam, nome="Inter-Bold.otf"):
    return ImageFont.truetype(str(config.FONTES / nome), tam)


def _texto(d, caixa, texto, tinta, enche=0.86, alt=0.62):
    x, y, w, h = caixa
    tam = int(h * alt * 1.3)
    while _fonte(tam).getlength(texto) > w * enche:
        tam -= 1
    b = _fonte(tam).getbbox(texto)
    d.text((x + (w - b[2] + b[0]) / 2 - b[0], y + (h - b[3] + b[1]) / 2 - b[1]), texto, font=_fonte(tam), fill=tinta)


def _quadro(fundo=(60, 62, 66)):
    im = Image.new("RGB", (W * 2, H * 2), fundo)
    return im, ImageDraw.Draw(im)


def _pronto(im, desfoque=1.0, ruido=3.0):
    q = cv2.resize(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR), (W, H), interpolation=cv2.INTER_AREA)
    q = cv2.GaussianBlur(q, (0, 0), desfoque) if desfoque else q
    r = np.random.default_rng(4).normal(0, ruido, q.shape)
    return (q.astype(np.float32) + r).clip(0, 255).astype(np.uint8)


def _placa(texto="FTV1D23", claro=(235, 235, 235), letra=(20, 20, 20), carro=(50, 50, 60), larg=100, luz=1.0, giro=0.0):
    im, d = _quadro(carro)
    x, y, w, h = 600, 400, larg * 2, int(larg * 0.65)
    d.rectangle((x, y, x + w, y + h), fill=claro)
    if claro[0] == claro[1]:
        d.rectangle((x, y, x + w, y + h * 0.2), fill=(20, 60, 160))
    _texto(d, (x, y + h * 0.18, w, h * 0.82), texto, letra, alt=0.7)
    if giro:
        im = im.rotate(giro, center=(x + w / 2, y + h / 2), resample=Image.BICUBIC, fillcolor=carro)
    q = _pronto(im)
    return (q * luz).astype(np.uint8), (x / 2 - 4, y / 2 - 4, w / 2 + 8, h / 2 + 8)


# ---------------------------------------------------------------- a leitura de uma caixa
@pytest.mark.parametrize("texto,tinta", [("R$ 10,00", (245, 245, 245)), ("AUDIO", (230, 110, 30)), ("RESETAR", (140, 200, 250)),
                                         ("120.5 km", (240, 240, 240))])
def test_letra_clara_em_tela_escura_e_tela(texto, tinta):
    im, d = _quadro((12, 13, 20))
    _texto(d, (600, 400, 220, 74), texto, tinta)
    assert pt.cara(_pronto(im), (300, 200, 110, 37)) in ("tela", "tela7")


def test_etiqueta_de_preco_do_mapa():
    for texto in ("+R$ 5,00", "+R$ 15,00"):
        im, d = _quadro((150, 40, 200))
        d.rounded_rectangle((600, 400, 760, 456), 28, fill=(250, 205, 235))
        _texto(d, (600, 400, 160, 56), texto, (90, 40, 90), enche=0.7, alt=0.45)
        q = _pronto(im)
        assert pt.cara(q, (296, 196, 88, 36)) == "etiqueta"                     # a caixa do detector melhor
        assert pt.cara(q, (304, 204, 64, 20), justa=True) == "etiqueta"         # a do simples: em volta das letras


@pytest.mark.parametrize("kw", [{}, {"larg": 60}, {"larg": 200}, {"luz": 0.45}, {"giro": 8}, {"giro": -10, "luz": 0.6},
                                {"claro": (185, 185, 185)}, {"letra": (170, 20, 25)}, {"carro": (150, 20, 25)}],
                         ids=["dia", "pequena", "perto", "noite", "torta", "torta_noite", "cinza", "comercial", "carro_vermelho"])
def test_placa_nunca_e_tela_nem_etiqueta(kw):
    q, caixa = _placa(**kw)
    assert pt.cara(q, caixa) == "placa"


def test_placa_borrada_estourada_ou_vermelha_antiga_nunca_e_descartada():
    q, caixa = _placa()
    for ruim in (cv2.GaussianBlur(q, (0, 0), 4), cv2.blur(q, (15, 1)), cv2.resize(cv2.resize(q, (200, 112)), (W, H))):
        assert pt.cara(ruim, caixa) not in ("tela", "etiqueta")
    q, caixa = _placa(claro=(170, 25, 25), letra=(240, 240, 240))
    assert pt.cara(q, caixa) not in ("tela", "etiqueta", "brilho")


# ---------------------------------------------------------------- a trilha
def _dets(n, nota=0.55, cara="", t0=5.0, passo=0.167, x=0.4, y=0.5, w=0.1, h=0.05, vx=0.0):
    return [{"t": round(t0 + k * passo, 3), "x": x + vx * k * passo, "y": y, "w": w, "h": h, "nota": nota, "rosto": False,
             "cara": cara} for k in range(n)]


def test_tela_e_etiqueta_saem_e_placa_fica():
    assert placas_ia.trilhas(_dets(5, cara="tela"), 30.0) == []
    assert placas_ia.trilhas(_dets(5, cara="etiqueta"), 30.0) == []
    assert placas.trilhas(_dets(5, nota=0.97, cara="tela")) == []               # a nota do simples não é certeza
    assert placas_ia.trilhas(_dets(5, nota=0.85, cara="tela"), 30.0)            # certeza do detector melhor: borra
    misto = _dets(5)
    misto[1]["cara"], misto[2]["cara"], misto[3]["cara"] = "placa", "placa", "tela"
    assert placas_ia.trilhas(misto, 30.0)


def test_trilha_fraca_continua_borrada_mas_com_pontas_curtas_e_pouco_seguida():
    pedidos = []

    def seguir(tr):
        pedidos.append(tr[0].get("seguir_max"))
        return tr
    tr = placas_ia.trilhas(_dets(3), 30.0, seguir=seguir)
    assert min(t["inicio"] for t in tr) == pytest.approx(5.0 - placas.PONTA_FRACA)
    assert max(t["fim"] for t in tr) <= 5.334 + placas.PONTA_FRACA + 0.06
    placas_ia.trilhas(_dets(3, cara="brilho"), 30.0, seguir=seguir)
    for firme in (_dets(3, cara="placa"), _dets(3, nota=0.75), _dets(placas.N_FIRME[0])):
        t = placas_ia.trilhas(firme, 30.0, seguir=seguir)
        assert min(p["inicio"] for p in t) == pytest.approx(5.0 - placas.ANTES)
    assert pedidos == [placas.SEGUIR_FRACA, placas.SEGUIR_BRILHO, None, None, None]


def test_simples_larga_sem_letra_nenhuma_sai():
    """Lataria, janela, parede: o detector simples conta sujeira como letra, a leitura não acha nenhuma."""
    assert placas.trilhas(_dets(5, nota=0.95, w=0.2)) == []
    assert placas.trilhas(_dets(5, nota=0.95, w=0.2, cara="placa"))
    assert placas.trilhas(_dets(5, nota=0.95, w=0.06))                          # pequena: na dúvida, borra


def test_janela_que_enche_a_tela_sem_letra_sai_e_placa_grande_fica():
    assert placas_ia.trilhas(_dets(3, nota=0.72, x=0.1, w=0.7, h=0.2), 30.0) == []
    assert placas_ia.trilhas(_dets(3, nota=0.72, x=0.1, w=0.7, h=0.2, cara="placa"), 30.0)


# ---------------------------------------------------------------- o teto de tamanho
def test_borrao_nao_cresce_sem_limite():
    """O caso medido: placa de 0,16 x 0,09 em movimento virava uma caixa de 0,83 x 0,48."""
    ds = _dets(6, nota=0.72, cara="placa", w=0.16, h=0.09, vx=0.3, x=0.3)
    ds[2].update(w=0.20, h=0.10)
    tr = placas_ia.trilhas(ds, 30.0)
    assert max(t["w"] for t in tr) <= 0.55 and max(t["h"] for t in tr) <= 0.22
    for d in ds:                    # e nenhuma beirada escapa
        cob = [t for t in tr if t["inicio"] <= d["t"] <= t["fim"]]
        assert any(t["x"] <= d["x"] and t["x"] + t["w"] >= d["x"] + d["w"] for t in cob)
    x, y, w, h = placas_ia.expandir(0.2, 0.3, 0.5, 0.2)
    assert w <= 0.5 + 2 * placas.FOLGA_TETO[0] + 1e-9 and h <= 0.2 + 2 * placas.FOLGA_TETO[1] + 1e-9


def test_pedacos_juntos_nao_viram_a_largura_do_caminho():
    areas = [{"x": 0.05 + 0.08 * k, "y": 0.5, "w": 0.1, "h": 0.05, "t0": k * 0.15, "t1": (k + 1) * 0.15, "placa": True,
              "trilha": 1} for k in range(10)]
    juntas, forcou = er.juntar_areas(areas)
    assert not forcou and max(p["w"] for p in juntas) <= 0.21
    for a in areas:
        assert any(p["t0"] <= a["t0"] and p["t1"] >= a["t1"] and p["x"] <= a["x"] and p["x"] + p["w"] >= a["x"] + a["w"] - 1e-9
                   for p in juntas)
    assert all("_maior" not in p for p in juntas)


# ---------------------------------------------------------------- instante certo e seguir pelo movimento
def test_instante_e_o_do_quadro_que_o_fps_entrega():
    inf = SimpleNamespace(fps=30.0)
    assert placas._atraso(inf, 6.0) == pytest.approx(2 / 30)
    assert placas._atraso(inf, 7.5) == pytest.approx(1 / 30)
    assert placas._atraso(inf, 30.0) == 0.0


def test_reflexo_na_placa_nao_faz_a_caixa_parar(monkeypatch):
    """O carro anda e um reflexo muda a cara da placa: a caixa continua em cima dela pelo movimento do carro."""
    rng = np.random.default_rng(7)
    fundo = np.full((540, 960), 90, np.uint8)
    carro = cv2.GaussianBlur(rng.normal(70, 60, (220, 420)).clip(0, 255).astype(np.uint8), (0, 0), 2)
    qs, onde = [], []
    for k in range(12):
        img, x = fundo.copy(), 60 + 22 * k
        img[200:420, x:x + 420] = carro
        px, py = x + 150, 300
        cv2.rectangle(img, (px, py), (px + 120, py + 40), 225, -1)
        cv2.putText(img, "FTV1D23", (px + 4, py + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.8, 20, 2, cv2.LINE_AA)
        if k >= 3:
            cv2.rectangle(img, (px + 8 * (k % 4), py), (px + 60 + 14 * (k % 5), py + 40), 40 + 50 * (k % 5), -1)
        qs.append((round(k * 4 / 30, 3), img))
        onde.append((px / 960, py / 540, 120 / 960, 40 / 540))
    monkeypatch.setattr(placas, "_cinza_quadros", lambda c, i, a, b, f: [q for q in qs if a - 1e-3 <= q[0] <= b + 1e-3])
    x, y, w, h = onde[0]
    tr = [{"t": 0.0, "x": x, "y": y, "w": w, "h": h, "nota": 0.8}]
    saida = placas.seguir_trilhas("x", SimpleNamespace(fps=30.0), [tr], 0.0, 1.5)[0]
    assert saida[-1]["t"] >= qs[9][0] - 1e-3
    for d in saida:
        x, y, w, h = onde[[q[0] for q in qs].index(d["t"])]
        a, b, c, e = placas_ia.expandir(d["x"], d["y"], d["w"], d["h"])
        assert a <= x + 1e-3 and a + c >= x + w - 1e-3 and b <= y + 1e-3 and b + e >= y + h - 1e-3, d["t"]
    fraca = [dict(tr[0], seguir_max=placas.SEGUIR_FRACA)]
    assert placas.seguir_trilhas("x", SimpleNamespace(fps=30.0), [fraca], 0.0, 1.5)[0][-1]["t"] < saida[-1]["t"]
