"""Fim do corte com a fala seguinte colada (crítico visual 1.4.0: 4 de 5 cortes acabavam 0,26-0,30 s depois da
última palavra). O render segura a última imagem, em silêncio, até ~0,5 s depois da palavra: o vídeo não acaba "do
nada" e a fala seguinte nunca entra."""
import copy
import subprocess

import numpy as np

from conftest import FFMPEG
from cortes_app import config, renderizar as rend


def _palavras_coladas():
    """Fala contínua de 0,3 a 4,0 s e a PRÓXIMA frase começando em 4,25 s (colada no fim planejado de 4,2 s)."""
    out, t = [], 0.3
    while t < 3.95:
        out.append([round(t, 2), round(t + 0.3, 2), "palavra", 0.9])
        t += 0.35
    out[-1][1] = 4.0
    out.append([4.25, 4.6, "proxima", 0.9])
    out.append([4.6, 5.0, "frase", 0.9])
    return out


def _audio(arquivo):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(arquivo), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, timeout=120).stdout
    return np.frombuffer(raw, np.float32)


def _db(x):
    return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-9)


def test_fim_com_fala_colada_tem_respiro_sem_a_proxima_fala(app_isolado, video_sintetico, tmp_path):
    v = video_sintetico("deitado", dur=6.0)            # tom contínuo de 220 Hz: "fala" o tempo todo
    pal = _palavras_coladas()
    tr = {"duracao": 6.0, "segmentos": [], "palavras": pal}
    cfg = config.carregar()
    cfg["encoder"] = "libx264"
    corte = {"id": "C1", "titulo_gancho": "", "modo": "auto", "trechos": [{"video": "V1", "inicio": 0.0, "fim": 4.2}]}
    saida = tmp_path / "fim.mp4"
    dur = rend.renderizar_corte(corte, {"V1": str(v)}, {"V1": tr}, copy.deepcopy(cfg), tmp_path / "trab", saida,
                                previa=True)
    a = _audio(saida)
    total = len(a) / 16000
    # a última palavra termina em 4,0 s (sem pausas tiradas: o tempo final é o mesmo): sobram 0,35 a 1,2 s depois dela
    assert 4.0 + 0.35 <= total <= 4.0 + 1.2, (dur, total)
    # o rabo é silêncio (imagem parada): a fala seguinte (4,25 s no original) nunca aparece
    rabo = a[int((4.2 + 0.05) * 16000):]
    meio = a[int(2.0 * 16000):int(3.0 * 16000)]
    assert len(rabo) > 0.15 * 16000
    assert _db(rabo) < _db(meio) - 25, (_db(rabo), _db(meio))
