"""1.7.2 (V1, crítico): placa que se mexe por muito tempo NUNCA volta nítida.

O detector segue a placa em pedaços curtos (um por par de detecções, ~0,1-0,2 s). Uma placa na tela por 80 s dava
~720 áreas e o filtro só borrava as 160 primeiras (`areas[:MAX_AREAS_TRECHO]`): a placa voltava NÍTIDA de ~18 s em
diante. Agora as áreas seguidas da mesma placa viram pedaços (~1,2 s, caixa = união) e nada é descartado.

Vídeo sintético (gerado aqui, nunca mídia de verdade): placa Mercosul "BRA2E19" que balança ±24 px, 24 s, com
detecções a cada 0,1 s (~240 áreas, bem acima do limite de 160), montadas pelo mesmo placas.montar_trilhas do app e
passando pelo mesmo caminho do render (editor_render.extras_trecho -> filtro_borrar). Confere a nitidez (variância
do laplaciano) da região da placa em quadros do começo, do meio e do fim."""
import math
import subprocess

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from cortes_app import editor_render, midia, placas  # noqa: E402

pytestmark = pytest.mark.midia

W, H, FPS, DUR = 640, 360, 15, 24.0
PW, PH = 128, 42                  # placa em px
PASSO_DET = 0.1                   # s entre detecções (o detector melhor lê a cada 5 quadros a 30/60 fps)


def _px(t: float) -> tuple:
    """Canto superior esquerdo da placa no instante t."""
    return int(round(256 + 24 * math.sin(t * 1.3))), 230


def _quadro(t: float) -> np.ndarray:
    img = np.zeros((H, W, 3), np.uint8)
    img[:] = (60 + int(20 * math.sin(t)), 70, 80)
    cv2.rectangle(img, (0, int(H * 0.55)), (W, H), (50, 50, 50), -1)          # asfalto
    cv2.rectangle(img, (150, 120), (490, 290), (30, 30, 140), -1)             # traseira do carro
    x, y = _px(t)
    cv2.rectangle(img, (x, y), (x + PW, y + PH), (235, 235, 235), -1)         # placa
    cv2.rectangle(img, (x, y), (x + PW, y + 9), (150, 60, 0), -1)             # faixa azul do Mercosul
    cv2.putText(img, "BRA2E19", (x + 5, y + 37), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (20, 20, 20), 2, cv2.LINE_AA)
    return img


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    arq = tmp_path_factory.mktemp("placa172") / "placa.mp4"
    p = subprocess.Popen([midia.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                          "-pix_fmt", "yuv420p", str(arq)], stdin=subprocess.PIPE)
    for i in range(int(FPS * DUR)):
        p.stdin.write(_quadro(i / FPS).tobytes())
    p.stdin.close()
    assert p.wait(timeout=300) == 0
    return arq


def _deteccoes() -> list:
    dets, t = [], 0.0
    while t <= DUR - 0.05:
        x, y = _px(t)
        dets.append({"t": round(t, 3), "x": x / W, "y": y / H, "w": PW / W, "h": PH / H, "nota": 0.9})
        t += PASSO_DET
    return dets


def _inf():
    return midia.InfoVideo("sintetico", DUR, W, H, float(FPS), False, "", 8)


def _lap(img: np.ndarray, t: float) -> float:
    x, y = _px(t)
    cinza = cv2.cvtColor(img[y + 10:y + PH - 2, x + 4:x + PW - 4], cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(cinza, cv2.CV_64F).var())


def _quadros(arq, trecho: str, tempos: list) -> list:
    out = []
    for t in tempos:
        r = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-filter_complex",
                            f"[0:v]setpts=PTS-STARTPTS{trecho}[v]", "-map", "[v]", "-ss", f"{t:.3f}",
                            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           capture_output=True, timeout=300)
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-2000:]
        out.append(np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3))
    return out


def test_placa_longa_borrada_do_comeco_ao_fim(video, monkeypatch):
    trilhas = placas.montar_trilhas(_deteccoes(), 0.7, min_n=2, min_n_forte=1, solo=0.7)
    monkeypatch.setattr(placas, "placas_do_trecho", lambda *a, **k: [dict(x) for x in trilhas])
    ext = editor_render.extras_trecho({"placas_auto": True}, {}, "v1", str(video), _inf(), 0.0, DUR, "auto",
                                      "horizontal", usa_cinema=False)
    res = ext["borrar_resumo"]
    assert res["areas"] > editor_render.MAX_AREAS_TRECHO, res        # o caso que vazava
    assert res["pedacos"] <= editor_render.MAX_AREAS_TRECHO and res["placas"] == 1, res
    # nenhuma área ficou de fora: cada uma está dentro (tempo e caixa) de algum pedaço
    for a in trilhas:
        assert any(p["t0"] <= a["inicio"] + 1e-6 and p["t1"] >= min(a["fim"], DUR) - 1e-6
                   and p["x"] <= a["x"] + 1e-6 and p["x"] + p["w"] >= a["x"] + a["w"] - 1e-6
                   and p["y"] <= a["y"] + 1e-6 and p["y"] + p["h"] >= a["y"] + a["h"] - 1e-6
                   for p in ext["borrar"]), a
    assert editor_render.contar_placas(ext["borrar"]) == 1
    filtro = editor_render.filtro_borrar({"borrar": ext["borrar"], "inf": _inf()}, 0)
    assert filtro.count("overlay=") == res["pedacos"]

    tempos = [0.0, 0.5, 11.7, 12.3, 20.0, 23.5]                     # começo, meio e fim (antes vazava de ~16 s)
    nitidos = [_lap(q, t) for q, t in zip(_quadros(video, "", tempos), tempos)]
    borrados = [_lap(q, t) for q, t in zip(_quadros(video, filtro, tempos), tempos)]
    for t, n, b in zip(tempos, nitidos, borrados):
        assert n > 300, (t, n)                                      # a placa original é bem legível
        assert b < 0.1 * n and b < 60, (t, n, b)                    # borrada de verdade em todo o vídeo


def test_juntar_nunca_descarta_mesmo_com_muitas_placas():
    """400 placas diferentes, curtas e espalhadas numa janela de 40 s: cabe no limite com pedaços maiores e toda área
    continua coberta. (1.7.3: o limite vale por janela de 60 s; ver tests/unit/test_placas_173.py)"""
    areas = [{"x": (k % 20) / 20, "y": (k // 20) / 20, "w": 0.04, "h": 0.04, "t0": k * 0.1, "t1": k * 0.1 + 0.05,
              "placa": True, "trilha": k} for k in range(400)]
    juntas, forcou = editor_render.juntar_areas(areas)
    assert forcou and len(juntas) <= editor_render.MAX_AREAS_TRECHO
    for a in areas:
        assert any(p["t0"] <= a["t0"] and p["t1"] >= a["t1"] and p["x"] <= a["x"] + 1e-9
                   and p["x"] + p["w"] >= a["x"] + a["w"] - 1e-9 and p["y"] <= a["y"] + 1e-9
                   and p["y"] + p["h"] >= a["y"] + a["h"] - 1e-9 for p in juntas), a
    assert editor_render.contar_placas(juntas) == 400
