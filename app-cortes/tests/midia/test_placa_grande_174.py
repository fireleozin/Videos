"""1.7.4 (crítico visual, já existia): o trecho que começa com a placa GRANDE na tela (parado atrás de um carro, o próprio
carro em close) saía com a placa NÍTIDA: o detector simples só achava placa de até ~12-16% da largura do quadro, e o
detector melhor achava a grande, mas o próprio app a descartava por ser "alta demais".

Quadros e vídeos sintéticos, gerados aqui (nunca mídia de verdade), com letras de placa de duas fontes do app."""
import subprocess

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from conftest import FFMPEG  # noqa: E402
from cortes_app import config, editor_render as er, midia, narracao, placas, placas_ia  # noqa: E402

pytestmark = pytest.mark.midia
FONTES = ("BebasNeue-Regular.ttf", "Inter-Bold.otf")


@pytest.fixture
def busca_grande(monkeypatch):
    """A busca da placa grande do detector simples está desligada na 1.7.4 (errava em filmagem de verdade); o código fica para quando voltar."""
    monkeypatch.setattr(placas, "ESCALAS_GRANDE", (1 / 2, 1 / 3, 1 / 5, 1 / 8))


def test_busca_grande_do_detector_simples_fica_desligada():
    assert placas.ESCALAS_GRANDE == ()


def _placa(fonte: str, pw: int, texto: str = "FTV1D23") -> np.ndarray:
    """Placa Mercosul desenhada: faixa azul, fundo claro, letras escuras e moldura fina."""
    ph = int(pw * 0.325)
    im = Image.new("RGB", (pw, ph), (238, 238, 238))
    d = ImageDraw.Draw(im)
    y0 = int(ph * 0.2)
    d.rectangle((0, 0, pw, y0), fill=(20, 60, 160))
    tam = int((ph - y0) * 0.95)
    f = ImageFont.truetype(str(config.FONTES / fonte), tam)
    while f.getlength(texto) > pw * 0.9:
        tam -= 1
        f = ImageFont.truetype(str(config.FONTES / fonte), tam)
    b = f.getbbox(texto)
    d.text(((pw - (b[2] - b[0])) / 2 - b[0], y0 + (ph - y0 - (b[3] - b[1])) / 2 - b[1]), texto, font=f, fill=(18, 18, 18))
    d.rectangle((0, 0, pw - 1, ph - 1), outline=(30, 30, 30), width=max(1, pw // 130))
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)


def _cena(W: int, H: int, pw: int, fonte: str, dx: int = 0, dy: int = 0, carro=(50, 50, 110)) -> tuple:
    """(quadro, caixa da placa em px): a traseira de um carro com a placa de `pw` px, num fundo com textura."""
    rng = np.random.default_rng(2)
    img = cv2.GaussianBlur(rng.normal(105, 25, (H, W, 3)).clip(0, 255).astype(np.uint8), (5, 5), 0)
    p = _placa(fonte, pw)
    ph = p.shape[0]
    x, y, m = (W - pw) // 2 + dx, int(H * 0.4) + dy, int(ph * 0.8)
    img[max(y - 2 * m, 0):y + ph + 2 * m, max(x - m, 0):x + pw + m] = carro
    img[y:y + ph, x:x + pw] = p
    return img, (x, y, pw, ph)


def _cobre(caixas, caixa, esc: float) -> bool:
    """Alguma caixa, com a folga que o app dá, cobre a placa inteira de lado a lado e todas as letras?"""
    x, y, w, h = (v * esc for v in caixa)
    fx, fy = placas.FOLGA_CV
    return any(a - fx * c <= x + 2 and a + c + fx * c >= x + w - 2 and b - fy * d <= y + 0.3 * h and b + d + fy * d >= y + 0.9 * h
               for a, b, c, d, *_ in caixas)


@pytest.mark.parametrize("carro", [(50, 50, 110), (228, 228, 228)], ids=["carro_vermelho", "carro_branco"])
@pytest.mark.parametrize("fonte", FONTES)
@pytest.mark.parametrize("W,H,larguras", [(1920, 1080, (160, 240, 300, 380, 480, 640, 760)),
                                          (1080, 1920, (120, 200, 280, 340, 430))])
def test_detector_simples_acha_da_placa_pequena_a_grande(fonte, W, H, larguras, carro, busca_grande):
    lh = int(placas.LARGURA * H / W) // 2 * 2
    perdidas = []
    for pw in larguras:
        # 3 lugares um pouco diferentes (a câmera mexe): achar em 2 já faz a trilha
        vistas = 0
        for dx, dy in ((0, 0), (13, 7), (21, 15)):
            img, caixa = _cena(W, H, pw, fonte, dx, dy, carro)
            q = cv2.resize(img, (placas.LARGURA, lh), interpolation=cv2.INTER_AREA)
            vistas += _cobre(placas.detectar_quadro(q), caixa, placas.LARGURA / W)
        if vistas < 2:
            perdidas.append((pw, vistas))
    assert not perdidas, f"(largura, vezes) não achadas em {W}x{H} ({fonte}): {perdidas}"


def test_placa_pequena_continua_com_a_mesma_caixa(monkeypatch, busca_grande):
    """A busca nas imagens reduzidas só acrescenta a placa grande: a pequena sai com a caixa de sempre."""
    img, _ = _cena(1920, 1080, 160, FONTES[1])
    q = cv2.resize(img, (960, 540), interpolation=cv2.INTER_AREA)
    agora = placas.detectar_quadro(q)
    monkeypatch.setattr(placas, "ESCALAS_GRANDE", ())
    assert agora and agora == placas.detectar_quadro(q)


def test_texto_grande_de_tela_nao_vira_placa(busca_grande):
    """Tela de celular e letreiro: linhas de texto grandes, preto no branco e branco no escuro."""
    for textos, tam in ((("GANHOS DE HOJE", "R$ 214,80", "12 viagens"), 110), (("PROMOÇÃO DO DIA", "LEVE 3 PAGUE 2"), 130),
                        (("Bom dia, tudo bem?", "Chego em 5 minutos", "Pode esperar na porta"), 80)):
        for fundo, tinta in ((245, 20), (25, 235)):
            im = Image.new("RGB", (1080, 1920), (90, 90, 90))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle((60, 300, 1020, 1500), 60, fill=(fundo,) * 3)
            f = ImageFont.truetype(str(config.FONTES / "Inter-Bold.otf"), tam)
            for k, t in enumerate(textos):
                d.text((120, 420 + k * int(tam * 1.9)), t, font=f, fill=(tinta,) * 3)
            q = cv2.resize(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR), (960, 1706), interpolation=cv2.INTER_AREA)
            grandes = [c for c in placas.detectar_quadro(q) if c[2] > 0.2 * 960]
            assert not grandes, (textos, fundo, grandes)


def test_letreiro_grande_quase_nunca_vira_placa(busca_grande):
    """O Windows arredonda diferente e um único letreiro no limite passava: aqui são 40, de tamanhos e lugares variados. A busca da placa
    grande não pode apontar mais do que a busca normal já aponta."""
    import random
    sorte, novos = random.Random(174), 0
    frases = (("PROMOÇÃO DO DIA", "LEVE 3 PAGUE 2"), ("GANHOS DE HOJE", "R$ 214,80", "12 viagens"), ("CORRIDA 99", "R$ 32,50"),
              ("Bom dia, tudo bem?", "Chego em 5 minutos"), ("SAÍDA 27B", "CENTRO"))
    for _ in range(40):
        textos, tam, (fundo, tinta) = sorte.choice(frases), sorte.randint(70, 150), sorte.choice(((245, 20), (255, 0), (230, 40), (25, 235)))
        im = Image.new("RGB", (1080, 1920), (90, 90, 90))
        d = ImageDraw.Draw(im)
        x0, y0 = sorte.randint(40, 80), sorte.randint(250, 340)
        d.rounded_rectangle((x0, y0, 1080 - x0, y0 + 1200), sorte.choice((0, 30, 60)), fill=(fundo,) * 3)
        f = ImageFont.truetype(str(config.FONTES / sorte.choice(FONTES)), tam)
        for k, t in enumerate(textos):
            d.text((x0 + 50, y0 + 100 + k * int(tam * 1.9)), t, font=f, fill=(tinta,) * 3)
        q = cv2.resize(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR), (960, 1706), interpolation=cv2.INTER_AREA)
        normal = placas._procurar(cv2.cvtColor(q, cv2.COLOR_BGR2GRAY), placas.LARG_FRAC[1], placas.ALT_FRAC)[:4]
        novos += len(placas.detectar_quadro(q)) > len(normal)
    assert novos <= 2, f"{novos} de 40 letreiros viraram placa grande"


def test_placa_grande_vista_uma_vez_so_nao_borra_nada(busca_grande):
    """Um reflexo ou um pedaço de volante pode parecer placa num quadro; a placa grande de verdade aparece em vários."""
    img, _ = _cena(1920, 1080, 640, FONTES[1])
    q = cv2.resize(img, (960, 540), interpolation=cv2.INTER_AREA)
    x, y, w, h, nota = max(placas.detectar_quadro(q), key=lambda c: c[2])
    assert w > 200 and placas.NOTA_GRANDE <= nota <= placas.NOTA_GRANDE_MAX
    d = {"x": x / 960, "y": y / 540, "w": w / 960, "h": h / 540, "nota": nota, "rosto": False}
    assert placas.trilhas([dict(d, t=2.0)]) == []
    assert placas.trilhas([dict(d, t=2.0), dict(d, t=2.13)])


def test_narracao_nao_descarta_a_placa_grande():
    class Inf:
        largura, altura = 1920, 1080
    grande = {"x": 0.2, "y": 0.4, "w": 0.55, "h": 0.30, "nota": 0.97}
    assert narracao.placa_plausivel(grande, Inf)
    assert not narracao.placa_plausivel(dict(grande, nota=0.7), Inf)             # texto de tela: continua fora
    assert not narracao.placa_plausivel(dict(grande, w=0.3, h=0.5), Inf)         # não tem formato de placa


# ---- vídeo de verdade (sintético): a placa já está grande no 1º quadro do trecho
def _legibilidade(orig, out, caixa) -> float:
    """Correlação do detalhe das letras (a mesma medida do test_placa_ilegivel_173: 1 = igual, até 0,35 = ilegível)."""
    x, y, w, h = caixa

    def det(q):
        g = cv2.cvtColor(q[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY).astype(np.float32)
        g = g - cv2.GaussianBlur(g, (0, 0), h * 0.36)
        return g - g.mean()
    a, b = det(orig), det(out)
    return float((a * b).sum() / max(float(np.sqrt((a * a).sum() * (b * b).sum())), 1e-6))


def _video_do_carro(arq, W: int, H: int, pw: int, dur: float = 2.0, fps: int = 30) -> list:
    """Vídeo com a placa já grande no 1º quadro e o carro andando devagar na tela. [(quadro, caixa da placa)]."""
    cenas = []
    p = subprocess.Popen([FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p", str(arq)],
                         stdin=subprocess.PIPE)
    for k in range(int(dur * fps)):
        img, caixa = _cena(W, H, pw, FONTES[1], dx=int(k * 0.8), dy=int(k * 0.3))
        cenas.append((img, caixa))
        p.stdin.write(img.tobytes())
    p.stdin.close()
    assert p.wait(timeout=120) == 0
    return cenas


def _legiveis(arq, grafo: str, pasta, cenas: list) -> list:
    """[(quadro, nota)] do vídeo pronto em que dá para ler a placa. O que passar do fim repete o último quadro."""
    H, W = cenas[0][0].shape[:2]
    (pasta / "g.txt").write_text(grafo, encoding="utf-8")
    r = subprocess.run([FFMPEG, "-v", "error", "-i", arq.name, *midia.args_filtro_arquivo("g.txt"), "-map", "[v]", "-pix_fmt",
                        "bgr24", "-f", "rawvideo", "-"], cwd=str(pasta), capture_output=True, timeout=300)
    assert r.returncode == 0, r.stderr[-500:]
    saida = np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W, 3)
    assert len(saida) >= len(cenas) - 1
    notas = [_legibilidade(*cenas[min(k, len(cenas) - 1)][:1], q, cenas[min(k, len(cenas) - 1)][1]) for k, q in enumerate(saida)]
    return [(k, round(n, 2)) for k, n in enumerate(notas) if n >= 0.35]


@pytest.mark.parametrize("W,H,pw", [(1280, 720, 430), (720, 1280, 280)])
def test_trecho_que_comeca_com_a_placa_grande_sai_ilegivel_do_primeiro_ao_ultimo_quadro(app_isolado, tmp_path, monkeypatch, busca_grande,
                                                                                       W, H, pw):
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    arq = tmp_path / "GH010174.mp4"
    cenas = _video_do_carro(arq, W, H, pw)
    inf = midia.info(str(arq))
    areas = er.areas_borrar({}, {"desfocar_placas": True}, "V1", str(arq), inf, 0.0, 2.0)
    assert areas, "a placa grande não foi achada"
    borrar = er.filtro_borrar({"borrar": areas, "inf": inf, "fps_saida": 30}, 0)
    ruins = _legiveis(arq, f"[0:v]fps=30,setpts=PTS-STARTPTS{borrar},format=bgr24[v]", tmp_path, cenas)
    assert not ruins, ruins[:10]


def test_narracao_borra_a_placa_ate_o_ultimo_quadro_do_arquivo(app_isolado, tmp_path, monkeypatch, busca_grande):
    """Na narração o borrão vem antes do filtro de quadros por segundo, com os tempos do arquivo: o último pedaço de borrão
    acabava um quadro antes do vídeo e a placa aparecia nítida no fim (e esse quadro ainda era repetido por 0,5 s)."""
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    arq = tmp_path / "fim.mp4"
    cenas = _video_do_carro(arq, 1280, 720, 430)
    inf = midia.info(str(arq))
    areas = er.areas_borrar({}, {"desfocar_placas": True}, "V1", str(arq), inf, 0.0, 2.0)
    antes = er.filtro_borrar({"borrar": areas, "inf": inf, "pasta_borrar": str(tmp_path)}, 0)
    ruins = _legiveis(arq, narracao._filtro_imagem(inf, 1280, 720, 1.0, 30, "", antes), tmp_path, cenas)
    assert not ruins, ruins[:10]
