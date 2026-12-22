"""1.7.4 (crítico visual da 1.7.3): rosto de outra pessoa usava a redução da PLACA (caixa reduzida a ~5 px) e o rosto
grande virava um BLOCO CHAPADO (2-3 tons, parece um tijolo). Agora o rosto tem redução própria (~11 px de altura):
continua irreconhecível, mas com tons (um borrão natural).

Rosto SINTÉTICO desenhado aqui com OpenCV (oval de pele, olhos, sobrancelhas, nariz, boca e cabelo): nunca mídia de
verdade. Medidas:
- irreconhecível: correlação do DETALHE (traços na escala dos olhos/boca) do borrado com o original abaixo do limiar;
- não chapado: o desvio-padrão dentro do rosto borrado passa de um mínimo (a redução de placa fica abaixo dele)."""
import subprocess

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from conftest import FFMPEG  # noqa: E402
from cortes_app import config, editor_render as er, midia  # noqa: E402

pytestmark = pytest.mark.midia

LIMIAR_DETALHE = 0.25        # correlação dos traços: o original contra ele mesmo dá 1,0
DESVIO_MIN = 6.0             # tons dentro do rosto borrado (cinza 0-255): abaixo disso é um bloco chapado


class _Inf:
    def __init__(self, w, h):
        self.largura, self.altura, self.fps = w, h, 30.0


def _rosto(W: int, H: int, alt: int):
    """Fundo com textura + um rosto desenhado de `alt` px de altura no meio. (imagem, área do desfoque, caixa px)."""
    rng = np.random.default_rng(7)
    img = cv2.GaussianBlur(rng.normal(95, 22, (H, W, 3)).clip(0, 255).astype(np.uint8), (7, 7), 0)
    cx, cy = W // 2, H // 2
    ax, ay = int(alt * 0.36), alt // 2
    cv2.ellipse(img, (cx, cy - int(ay * 0.55)), (int(ax * 1.08), int(ay * 0.62)), 0, 180, 360, (40, 30, 25), -1)  # cabelo
    cv2.ellipse(img, (cx, cy), (ax, ay), 0, 0, 360, (150, 175, 215), -1)                                        # pele
    # sombra suave de um lado (rosto de verdade tem volume: o borrão bom guarda essa variação)
    sombra = np.zeros((H, W), np.float32)
    cv2.ellipse(sombra, (cx + ax // 2, cy), (ax // 2, ay), 0, 0, 360, 1.0, -1)
    sombra = cv2.GaussianBlur(sombra, (0, 0), ax / 4)
    img = (img.astype(np.float32) * (1 - 0.35 * sombra[..., None])).astype(np.uint8)
    for s in (-1, 1):
        ox = cx + s * int(ax * 0.42)
        oy = cy - int(ay * 0.18)
        cv2.ellipse(img, (ox, oy), (int(ax * 0.2), int(ay * 0.08)), 0, 0, 360, (245, 245, 245), -1)   # olho
        cv2.circle(img, (ox, oy), int(ay * 0.06), (30, 20, 15), -1)                                    # íris
        cv2.line(img, (ox - int(ax * 0.22), oy - int(ay * 0.17)), (ox + int(ax * 0.22), oy - int(ay * 0.2)),
                 (35, 25, 20), max(3, alt // 45))                                                         # sobrancelha
    cv2.line(img, (cx, cy - int(ay * 0.05)), (cx - int(ax * 0.08), cy + int(ay * 0.22)), (110, 125, 160), max(3, alt // 60))
    cv2.ellipse(img, (cx, cy + int(ay * 0.45)), (int(ax * 0.38), int(ay * 0.1)), 0, 0, 180, (60, 50, 140), max(4, alt // 40))
    x0, y0, w, h = cx - ax, cy - ay, 2 * ax, 2 * ay
    area = {"x": x0 / W, "y": y0 / H, "w": w / W, "h": h / H, "t0": 0.0, "t1": 3.0}
    return img, area, (x0, y0, w, h)


def _rodar(img, filtro: str, pasta) -> np.ndarray:
    cv2.imwrite(str(pasta / "src.png"), img)
    (pasta / "g.txt").write_text(f"[0:v]format=yuv420p,setpts=PTS-STARTPTS{filtro},format=bgr24[v]", encoding="utf-8")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-t", "1", "-i", "src.png",
                    *midia.args_filtro_arquivo("g.txt"), "-map", "[v]", "-frames:v", "1", "saida.png"],
                   cwd=str(pasta), check=True, capture_output=True, timeout=300)
    out = cv2.imread(str(pasta / "saida.png"))
    assert out is not None and out.shape == img.shape
    for nome in ("src.png", "saida.png"):
        (pasta / nome).unlink(missing_ok=True)
    return out


def _medidas(img, out, caixa) -> tuple:
    x, y, w, h = caixa
    a = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY).astype(np.float32)
    b = cv2.cvtColor(out[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY).astype(np.float32)
    # só o miolo do rosto (sem o fundo dos cantos da caixa)
    m = np.zeros_like(a, np.uint8)
    cv2.ellipse(m, (w // 2, h // 2), (int(w * 0.42), int(h * 0.42)), 0, 0, 360, 1, -1)
    sig = max(h * 0.03, 1.0)

    def det(g):
        return g - cv2.GaussianBlur(g, (0, 0), sig * 3)
    da, db = det(a)[m > 0], det(b)[m > 0]
    da, db = da - da.mean(), db - db.mean()
    d = float(np.sqrt((da * da).sum() * (db * db).sum()))
    ncc = float((da * db).sum() / d) if d > 0 else 0.0
    return ncc, float(b[m > 0].std())


def _filtro(caminho, area, inf, pasta):
    if caminho == "cadeia":
        return er._cadeia_borrar([area], inf, "bz0")
    return er._borrar_mascara([area], inf, "bz0", str(pasta), 30.0)


@pytest.mark.parametrize("caminho", ["cadeia", "mascara"])
@pytest.mark.parametrize("alt", [240, 520, 900])
def test_rosto_grande_irreconhecivel_e_sem_bloco_chapado(tmp_path, caminho, alt):
    W, H = 1920, 1080
    img, area, caixa = _rosto(W, H, alt)
    out = _rodar(img, _filtro(caminho, dict(area, rosto=True), _Inf(W, H), tmp_path), tmp_path)
    ncc, desvio = _medidas(img, out, caixa)
    print(f"\n[rosto {caminho} {alt}px] traços={ncc:.3f} desvio={desvio:.1f}")
    assert ncc < LIMIAR_DETALHE, f"rosto reconhecível ({caminho}, {alt} px): {ncc:.3f}"
    assert desvio > DESVIO_MIN, f"rosto virou bloco chapado ({caminho}, {alt} px): desvio {desvio:.1f}"


@pytest.mark.parametrize("caminho", ["cadeia", "mascara"])
def test_calibracao_reducao_de_placa_no_rosto_grande_e_chapada(tmp_path, caminho):
    """A medida pega o problema da 1.7.3: com a redução de placa (~5 px), o rosto grande fica mais chapado (menos tons,
    menos forma) que com a redução de rosto."""
    W, H = 1920, 1080
    img, area, caixa = _rosto(W, H, 400)        # rosto grande típico (perto da câmera); com 900+ px os dois caem no piso
    out_placa = _rodar(img, _filtro(caminho, dict(area, placa=True), _Inf(W, H), tmp_path), tmp_path)
    out_rosto = _rodar(img, _filtro(caminho, dict(area, rosto=True), _Inf(W, H), tmp_path), tmp_path)
    n_placa, d_placa = _medidas(img, out_placa, caixa)
    n_rosto, d_rosto = _medidas(img, out_rosto, caixa)
    print(f"\n[calibração {caminho}] placa: traços={n_placa:.3f} desvio={d_placa:.1f} | "
          f"rosto: traços={n_rosto:.3f} desvio={d_rosto:.1f}")
    # o borrão de rosto guarda mais tons e mais da forma (natural), mas continua abaixo do limiar dos traços. Na máscara (muitas
    # áreas) o FFmpeg 8.1 deixa os dois mais parecidos que o 6.1: a diferença é menor, e para o mesmo lado
    tons, forma = (1.08, 1.3) if caminho == "cadeia" else (1.04, 1.0)
    assert d_rosto > d_placa * tons and n_rosto > n_placa * forma, (n_placa, d_placa, n_rosto, d_rosto)
    assert n_rosto < LIMIAR_DETALHE


def test_rosto_pequeno_continua_com_a_reducao_minima(tmp_path):
    """Rosto pequeno (longe da câmera) fica igual a antes: 12x, irreconhecível."""
    W, H = 1920, 1080
    img, area, caixa = _rosto(W, H, 120)
    out = _rodar(img, er._cadeia_borrar([dict(area, rosto=True)], _Inf(W, H), "bz0"), tmp_path)
    ncc, _ = _medidas(img, out, caixa)
    assert ncc < LIMIAR_DETALHE, ncc


# ---- número curto dentro de uma área quase quadrada marcada como rosto
def _semelhanca(img, out, caixa) -> float:
    """Quanto das letras do original ainda aparece no borrado (1 = igual)."""
    x, y, w, h = caixa

    def det(q):
        g = cv2.cvtColor(q[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY).astype(np.float32)
        g = g - cv2.GaussianBlur(g, (0, 0), h * 0.36)
        return g - g.mean()
    a, b = det(img), det(out)
    return float((a * b).sum() / max(float(np.sqrt((a * a).sum() * (b * b).sum())), 1e-6))


@pytest.mark.parametrize("caminho", ["cadeia", "mascara"])
def test_numero_curto_em_area_quase_quadrada_nao_da_para_adivinhar(tmp_path, caminho):
    """1.7.4 (crítico visual): "127" enchendo uma área de 0,9:1 a 1,35:1 marcada como rosto saía legível (semelhança de
    0,6 a 0,7). As áreas ficam espalhadas pelo quadro: na máscara, é o pior caso (a região borrada é o quadro todo)."""
    W, H = 1920, 1080
    fonte = ImageFont.truetype(str(config.FONTES / "BebasNeue-Regular.ttf"), 300)
    b = fonte.getbbox("127")
    letras = Image.new("L", (b[2] - b[0], b[3] - b[1]), 0)
    ImageDraw.Draw(letras).text((-b[0], -b[1]), "127", font=fonte, fill=255)
    rng = np.random.default_rng(3)
    img = cv2.GaussianBlur(rng.normal(110, 25, (H, W, 3)).clip(0, 255).astype(np.uint8), (5, 5), 0)
    areas, caixas = [], []
    y = 40
    for alt in (90, 110, 160, 300):
        x = 40
        for formato in (0.9, 1.0, 1.1, 1.2, 1.3, 1.35):
            w, h = int(alt * formato) // 2 * 2, alt
            larg = int(w * 0.94)
            t = letras.resize((int(larg * 0.9), int(larg / 1.3 * 0.8)), Image.LANCZOS)
            placa = Image.new("RGB", (larg, int(larg / 1.3)), (245, 245, 245))
            placa.paste((15, 15, 15), ((placa.width - t.width) // 2, (placa.height - t.height) // 2), t)
            px, py = x + (w - placa.width) // 2, y + (h - placa.height) // 2
            img[py:py + placa.height, px:px + placa.width] = np.array(placa)[:, :, ::-1]
            areas.append({"x": x / W, "y": y / H, "w": w / W, "h": h / H, "t0": 0.0, "t1": 3.0, "rosto": True})
            caixas.append((formato, alt, (px, py, placa.width, placa.height)))
            x += int(1.9 * w) + 40
            if x + 1.6 * alt > W:
                break
        y += int(1.6 * alt) + 30
    f = er._cadeia_borrar(areas, _Inf(W, H), "bz0") if caminho == "cadeia" else \
        er._borrar_mascara(areas, _Inf(W, H), "bz0", str(tmp_path), 30.0)
    out = _rodar(img, f, tmp_path)
    notas = {(formato, alt): round(_semelhanca(img, out, c), 2) for formato, alt, c in caixas}
    print(f"\n[127 {caminho}] {notas}")
    assert max(notas.values()) < 0.40, {k: v for k, v in notas.items() if v >= 0.40}
