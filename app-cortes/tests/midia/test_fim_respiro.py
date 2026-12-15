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


def test_tom_ambiente_e_a_maior_pausa_tirada():
    """O som ambiente vem de uma pausa que o corte de pausas tirou (nunca da fala), com folga nas pontas."""
    assert rend._tom_ambiente([(0.0, 1.0), (1.2, 2.0), (3.0, 4.0)], 4.0) == (2.06, 2.94, 0.0)
    assert rend._tom_ambiente([(0.0, 1.0), (1.1, 2.0)], 2.0) is None          # nenhuma pausa de 0,25 s


def test_imagem_parada_no_fim_tem_som_ambiente_e_some_suave(app_isolado, video_sintetico, tmp_path):
    """Fim com a fala seguinte colada E uma pausa tirada no meio: por baixo da imagem parada fica o som ambiente
    dessa pausa (o C4 caía de -25 dB para silêncio digital), sumindo nos últimos ~0,2 s."""
    v = video_sintetico("deitado", dur=8.0)
    pal = [[round(0.3 + 0.35 * k, 2), round(0.6 + 0.35 * k, 2), "palavra", 0.9] for k in range(8)]      # até ~3 s
    t = 4.6                                                                                              # pausa de 1,6 s
    while t < 6.95:
        pal.append([round(t, 2), round(t + 0.3, 2), "palavra", 0.9])
        t += 0.35
    pal[-1][1] = 7.0
    pal += [[7.25, 7.6, "proxima", 0.9]]
    tr = {"duracao": 8.0, "segmentos": [], "palavras": pal}
    cfg = config.carregar()
    cfg["encoder"] = "libx264"
    corte = {"id": "C1", "titulo_gancho": "", "modo": "auto", "trechos": [{"video": "V1", "inicio": 0.0, "fim": 7.2}]}
    saida = tmp_path / "fim_tom.mp4"
    rend.renderizar_corte(corte, {"V1": str(v)}, {"V1": tr}, copy.deepcopy(cfg), tmp_path / "trab", saida, previa=True)
    filtro = (tmp_path / "trab" / "filtro.txt").read_text(encoding="utf-8")
    assert "aloop=loop=-1" in filtro                     # o som ambiente da pausa em laço por baixo
    a = _audio(saida)
    rabo = a[-int(0.45 * 16000):-int(0.25 * 16000)]      # imagem parada, antes da fade final
    assert _db(rabo) > -60                               # nunca silêncio digital
    assert _db(a[-int(0.05 * 16000):]) < _db(rabo) - 6   # e some suave no fim
