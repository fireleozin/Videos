"""1.7.4: com centenas de cortes de pausa, o bipe continua em cima do palavrão até o fim do vídeo.

O som de cada pedaço era cortado em milésimos, e a sobra (até 0,5 ms por emenda) somava no concat: depois de uns 400 cortes a voz
já vinha uns 0,1 s depois da conta do app, e o fim do palavrão escapava do bipe. Achado na construção do Destaq Cut."""
import subprocess

import numpy as np
import pytest

from cortes_app import midia, pausas, pipeline, renderizar

pytestmark = [pytest.mark.midia, pytest.mark.timeout(900)]
DUR = 100


def _som(arq) -> np.ndarray:
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-vn", "-ac", "1", "-ar", "48000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(cru, np.float32)


def test_bipe_no_lugar_depois_de_centenas_de_cortes(app_isolado, tmp_path, monkeypatch):
    """A "voz" de 2 kHz só existe dentro do palavrão: o que se ouvir dela no vídeo pronto é palavrão que escapou."""
    v = tmp_path / "v.mp4"
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=gray:s=192x108:r=30:d={DUR}", "-f", "lavfi", "-i",
                    rf"aevalsrc=0.2*sin(2*PI*300*t)+0.3*sin(2*PI*2000*t)*between(mod(t\,20)\,18\,18.4):s=48000:d={DUR}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(v)], check=True)
    ints, ini = [], 0.0
    for k in range(int(DUR / 0.4)):                  # fica com 8 quadros (0,2667 s, que virava 0,267) e tira 4
        a, b = k * 0.4 + 8 / 30, k * 0.4 + 0.4
        if not 17.5 < a % 20 < 19:
            ints.append((ini, a))
            ini = b
    ints.append((ini, float(DUR)))
    ints = [(x, y) for x, y in ints if y - x > 0.05]
    assert len(ints) > 220
    monkeypatch.setattr(pausas, "intervalos", lambda a, b, *r, **k: [(max(x, a), min(y, b)) for x, y in ints if y > a and x < b])
    tr = {"duracao": DUR, "segmentos": [], "palavras": [[20 * k + 18.0, 20 * k + 18.4, "caralho", 0.95] for k in range(DUR // 20)]}
    c = {"id": "E1", "formato": "horizontal", "titulo_gancho": "", "modo": "cinema", "tirar_pausas": True, "legendas": False,
         "trechos": [{"video": "V1", "inicio": 0.0, "fim": float(DUR)}],
         "ocultar": [{"video": "V1", "inicio": w[0], "fim": w[1], "motivo": "palavrao", "acao": "bipar"} for w in tr["palavras"]]}
    cfg = dict(pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}}), limpar_audio=False)
    renderizar.renderizar_corte(c, {"V1": str(v)}, {"V1": tr}, cfg, tmp_path / "t", tmp_path / "s.mp4")
    x = _som(tmp_path / "s.mp4")
    assert abs(len(x) / 48000 - sum(b - a for a, b in ints)) < 1.5        # o respiro do fim é do app
    onda = np.exp(-2j * np.pi * 2000 * np.arange(480) / 48000)
    voz = np.array([2 * abs(np.mean(x[k:k + 480] * onda)) for k in range(0, len(x) - 480, 480)])
    alto = np.where(voz > 0.03)[0]
    grupos = np.split(alto, np.where(np.diff(alto) > 50)[0] + 1) if len(alto) else []
    escapou = [(round(int(g[0]) / 100, 1), len(g) * 10) for g in grupos]                  # (segundo, ms que se ouve)
    assert all(ms <= 40 for _, ms in escapou), escapou                   # só a rampa da borda, igual do começo ao fim
