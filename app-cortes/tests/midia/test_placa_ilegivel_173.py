"""1.7.3 (crítico, CRÍTICO, existia na 1.7.2): placa média/grande continuava LEGÍVEL depois do borrão.

O borrão reduzia a caixa sempre 12x: placa perto da câmera (400-640 px de largura em 1080p) ficava com ~17 px de altura
na imagem reduzida e "FTV1D23" dava para ler. Agora a redução é ABSOLUTA pela altura da caixa (a caixa reduzida fica
com ~5 px; a placa, ~3 px), nos dois caminhos: a fila de overlays (_cadeia_borrar) e a máscara (_borrar_mascara,
por faixas de tamanho).

Imagem sintética (gerada aqui com OpenCV, nunca mídia de verdade): placas brancas "FTV1D23" de 160 a 800 px de
largura em 1080p e 4K, com a caixa do detector (+32% dos lados, +35% em cima e embaixo). Legibilidade medida de
verdade: correlação normalizada do DETALHE (imagem menos o borrão dela na escala das letras) do recorte borrado com o
do recorte original. Calibração: com a redução antiga (12x fixa) a correlação passa do limiar em 400/640 px.
Também: sem placa verde (borrão de quadro minúsculo), borda de cima sem linha nítida (V2) e o borrão não vaza longe."""
import subprocess

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from conftest import FFMPEG  # noqa: E402
from cortes_app import editor_render as er, midia  # noqa: E402

pytestmark = pytest.mark.midia

LARGURAS = (160, 240, 400, 640, 800)
LIMIAR = 0.20            # correlação do detalhe: a redução antiga dá 0,57 (400 px) e 0,73 (640 px) em 1080p


class _Inf:
    def __init__(self, w, h):
        self.largura, self.altura, self.fps = w, h, 30.0


def _cena(W: int, H: int, larguras, folga=(0.32, 0.35)):
    """Placas lado a lado numa linha (caixa de uma não encosta na folga macia da outra)."""
    rng = np.random.default_rng(1)
    img = cv2.GaussianBlur(rng.normal(110, 25, (H, W, 3)).clip(0, 255).astype(np.uint8), (5, 5), 0)
    caixas, placas = [], []
    x = 40
    for pw in larguras:
        ph = int(pw * 0.325)
        fx, fy = pw * folga[0], ph * folga[1]
        F = 0.35 * (ph + 2 * fy)
        xx, y = int(x + fx + 2 * F), int(H * 0.45)
        if len(larguras) == 1:
            xx = (W - pw) // 2
        assert xx + pw + fx + F < W and y + ph + fy + F < H, "cena não coube no quadro"
        cv2.rectangle(img, (xx, y), (xx + pw, y + ph), (240, 240, 240), -1)
        cv2.putText(img, "FTV1D23", (xx + int(pw * .05), y + int(ph * .8)), cv2.FONT_HERSHEY_SIMPLEX, pw / 165,
                    (15, 15, 15), max(2, pw // 55), cv2.LINE_AA)
        caixas.append({"x": (xx - fx) / W, "y": (y - fy) / H, "w": (pw + 2 * fx) / W, "h": (ph + 2 * fy) / H,
                       "t0": 0.0, "t1": 3.0, "placa": True})
        placas.append((xx, y, pw, ph))
        x = int(xx + pw + fx + 2 * F)
    return img, caixas, placas


GRUPOS = {1920: ((160, 240), (400,), (640,), (800,)), 3840: ((160, 240, 400, 640), (800,))}


def _detalhe(g: np.ndarray, ph: int) -> np.ndarray:
    return g - cv2.GaussianBlur(g, (0, 0), max(ph * 0.36, 1.0))


def _ncc(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 0 else 0.0


def _cinza(img, p):
    x, y, w, h = p
    return cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY).astype(np.float32)


def legibilidade(orig, out, p) -> float:
    return _ncc(_detalhe(_cinza(orig, p), p[3]), _detalhe(_cinza(out, p), p[3]))


def _rodar(img, filtro: str, pasta) -> np.ndarray:
    cv2.imwrite(str(pasta / "src.png"), img)
    (pasta / "g.txt").write_text(f"[0:v]format=yuv420p,setpts=PTS-STARTPTS{filtro},format=bgr24[v]", encoding="utf-8")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-t", "1", "-i", "src.png",
                    *midia.args_filtro_arquivo("g.txt"), "-map", "[v]", "-frames:v", "1", "saida.png"],
                   cwd=str(pasta), check=True, capture_output=True, timeout=300)
    out = cv2.imread(str(pasta / "saida.png"))
    assert out is not None and out.shape == img.shape
    return out


def _filtro(caminho: str, caixas, inf, pasta) -> str:
    if caminho == "cadeia":
        return er._cadeia_borrar(caixas, inf, "bz0")
    return er._borrar_mascara(caixas, inf, "bz0", str(pasta), 30.0)


@pytest.mark.parametrize("caminho", ["cadeia", "mascara"])
@pytest.mark.parametrize("res", [(1920, 1080), (3840, 2160)])
def test_placa_de_160_a_800_px_fica_ilegivel(tmp_path, caminho, res):
    W, H = res
    notas = {}
    for grupo in GRUPOS[W]:
        img, caixas, placas = _cena(W, H, grupo)
        out = _rodar(img, _filtro(caminho, caixas, _Inf(W, H), tmp_path), tmp_path)
        notas.update({p[2]: round(legibilidade(img, out, p), 3) for p in placas})
        _conferir_borda_e_cor(img, out, placas, caixas, W, H)
    print(f"\n[{caminho} {W}x{H}] correlação do detalhe por largura da placa: {notas}")
    assert set(notas) == set(LARGURAS)
    ruins = {k: v for k, v in notas.items() if v >= LIMIAR}
    assert not ruins, f"placa legível ({caminho}, {W}x{H}): {ruins}"


def _conferir_borda_e_cor(img, out, placas, caixas, W, H):
    for (x, y, w, h), cx in zip(placas, caixas):
        q = out[y:y + h, x:x + w].astype(int)
        # sem placa verde (o borrão de quadro minúsculo estragava a cor): a cena é cinza, o borrão também
        cor = q.reshape(-1, 3).mean(axis=0)
        assert cor.max() - cor.min() < 12, (w, cor)
        # V2: nenhuma linha nítida na beirada de cima (no original: 240 contra ~110 do fundo)
        faixa = out[max(y - 8, 0):y + 8, x + w // 4:x + 3 * w // 4].astype(int).mean(axis=(1, 2))
        assert np.abs(np.diff(faixa)).max() < 20, (w, np.abs(np.diff(faixa)).max())
        # o borrão não vaza longe da caixa: além da caixa + 2x a folga macia, a imagem é a original
        bx1 = int((cx["x"] + cx["w"]) * W)
        F = int(min(cx["w"] * W, cx["h"] * H) * 0.35)
        col = min(bx1 + 2 * F + 8, W - 2)
        assert np.abs(out[y:y + h, col:col + 2].astype(int) - img[y:y + h, col:col + 2].astype(int)).mean() < 6


@pytest.mark.parametrize("caminho", ["cadeia", "mascara"])
def test_calibracao_reducao_antiga_era_legivel(tmp_path, monkeypatch, caminho):
    """A medida pega o problema: com a redução antiga (sempre 12x) as placas de 400 e 640 px passam do limiar."""
    monkeypatch.setattr(er, "REDUZ_ALVO_PX", 1e9)       # fator = REDUZ_MIN sempre (o código antigo)
    W, H = 1920, 1080
    notas = {}
    for grupo in ((160, 400), (640,)):
        img, caixas, placas = _cena(W, H, grupo)
        out = _rodar(img, _filtro(caminho, caixas, _Inf(W, H), tmp_path), tmp_path)
        notas.update({p[2]: legibilidade(img, out, p) for p in placas})
    print(f"\n[antigo {caminho}] {notas}")
    assert notas[400] >= LIMIAR and notas[640] >= LIMIAR, notas


def test_caixa_justa_sem_folga_tambem_fica_ilegivel(tmp_path):
    """Desfoque à mão desenhado justo na placa (sem a folga do detector): mesmo assim ilegível."""
    W, H = 1920, 1080
    img, caixas, placas = _cena(W, H, (240, 640), folga=(0.0, 0.0))
    for caminho in ("cadeia", "mascara"):
        out = _rodar(img, _filtro(caminho, caixas, _Inf(W, H), tmp_path), tmp_path)
        notas = {p[2]: round(legibilidade(img, out, p), 3) for p in placas}
        print(f"\n[justa {caminho}] {notas}")
        assert all(v < LIMIAR for v in notas.values()), (caminho, notas)


def test_mascara_com_placas_de_tamanhos_diferentes_no_mesmo_trecho(tmp_path):
    """Muitas placas pequenas e uma grande passando perto no mesmo trecho (estrada): cada faixa de tamanho tem o seu
    borrão; a grande fica ilegível e a pequena também."""
    W, H = 3840, 2160
    img, caixas, placas = _cena(W, H, (160, 240, 400, 640))
    filtro = er._borrar_mascara(caixas, _Inf(W, H), "bz0", str(tmp_path), 30.0)
    assert filtro.count("movie=") >= 2          # mais de uma faixa de tamanho
    out = _rodar(img, filtro, tmp_path)
    notas = {p[2]: round(legibilidade(img, out, p), 3) for p in placas}
    assert all(v < LIMIAR for v in notas.values()), notas


def test_reducao_absoluta_pela_altura():
    assert er._fator_reducao(40) == er.REDUZ_MIN
    # placa de 640 px em 1080p: caixa ~354 px de altura -> reduzida para ~5 px (antes 29 px)
    assert er._fator_reducao(354) == pytest.approx(354 / er.REDUZ_ALVO_PX)
    pw, ph, sigma = er._reducao(1300, 600, 354)
    assert (pw, ph) == (er.REDUZ_PISO[0], er.REDUZ_PISO[1]) and sigma == 2.5
    pw, ph, _ = er._reducao(10, 6, 4)       # recorte menor que o piso: nunca maior que ele mesmo
    assert pw <= 10 and ph <= 6 and pw % 2 == 0 and ph % 2 == 0


def _placa_em_area_de_rosto(img_wh, larg_caixa: int, prop: float):
    """Área desenhada à mão com motivo "Rosto", `prop` vezes mais larga que alta, com uma placa ocupando a largura."""
    W, H = img_wh
    pw = int(larg_caixa * 0.94)
    img, _, placas = _cena(W, H, (pw,), folga=(0.0, 0.0))
    x, y, w, h = placas[0]
    alt = int(larg_caixa / prop)
    ar = {"x": (x - (larg_caixa - w) / 2) / W, "y": (y + h / 2 - alt / 2) / H, "w": larg_caixa / W, "h": alt / H,
          "t0": 0.0, "t1": 3.0, "rosto": True}
    return img, ar, placas[0]


@pytest.mark.parametrize("caminho", ["cadeia", "mascara"])
def test_placa_dentro_de_area_marcada_como_rosto_fica_ilegivel(tmp_path, monkeypatch, caminho):
    """1.7.4 (crítico visual): o borrão suave de rosto numa caixa larga (duas pessoas, para-brisa) deixava ler a placa."""
    W, H = 1920, 1080
    notas, antigas = {}, {}
    for larg in (300, 700):
        for prop in (0.8, 1.0, 1.2, 1.6, 2.3, 2.8):
            img, ar, p = _placa_em_area_de_rosto((W, H), larg, prop)
            notas[larg, prop] = legibilidade(img, _rodar(img, _filtro(caminho, [ar], _Inf(W, H), tmp_path), tmp_path), p)
            if prop > 2:                    # calibração: sem o limite de formato, a medida acusa a placa legível
                with monkeypatch.context() as m:
                    m.setattr(er, "ROSTO_LARGURA_MAX", 99.0)
                    antigas[larg, prop] = legibilidade(
                        img, _rodar(img, _filtro(caminho, [ar], _Inf(W, H), tmp_path), tmp_path), p)
    print(f"\n[rosto com placa, {caminho}] agora={ {k: round(v, 2) for k, v in notas.items()} } "
          f"sem o limite={ {k: round(v, 2) for k, v in antigas.items()} }")
    assert all(v < LIMIAR for v in notas.values()), notas
    assert max(antigas.values()) >= LIMIAR, antigas
