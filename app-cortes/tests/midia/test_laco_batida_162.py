"""1.6.2: laço da música com transição curta (0,4 s) e, quando a faixa tem batida, a volta seguinte entra na batida
(a grade de batidas continua igual através da emenda). Sem batida: transição curta fixa, sem erro."""
import subprocess

import numpy as np

from conftest import FFMPEG
from cortes_app import efeitos

SR = 48000


def _ff(args):
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y"] + args, check=True, capture_output=True, timeout=180)


def _pcm(arq) -> np.ndarray:
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(arq), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, timeout=120, check=True)
    return np.frombuffer(r.stdout, np.float32)


def _ataques(x: np.ndarray) -> list:
    lim = 0.3 * float(np.abs(x).max())
    acima = np.abs(x) > lim
    out, ult = [], -1.0
    for i in np.flatnonzero(acima):
        t = i / SR
        if t - ult > 0.1:
            out.append(t)
        ult = t
    return out


def _mix(tmp_path, dur, batidas, total):
    mus = tmp_path / "clique.wav"
    # clique a cada 0,5 s (120 BPM) começando em 0,3 s; a faixa (7,75 s) termina fora da batida
    _ff(["-f", "lavfi", "-i", f"aevalsrc='0.9*gte(t,0.3)*lt(mod(t-0.3,0.5),0.004)':s={SR}:d={dur}", str(mus)])
    mist = efeitos.Mistura(total)
    mist.musica = (str(mus), 0.0, efeitos.envelope_ducking([], total, str(tmp_path / "env.wav")))
    mist.batidas = batidas
    saida = tmp_path / "mix.wav"
    _ff(["-f", "lavfi", "-t", f"{total}", "-i", f"anullsrc=r={SR}:cl=stereo"] + mist.entradas()
        + ["-filter_complex", mist.filtro("[0:a]", 1, "am"), "-map", "[am]", "-ac", "1", str(saida)])
    return _pcm(saida), mist


def test_laco_na_batida_mantem_a_grade(tmp_path):
    dur, total = 7.75, 20.0
    batidas = [0.3 + 0.5 * k for k in range(15)]                 # 0,3 … 7,3
    assert efeitos.periodo_loop(dur, batidas) == 7.0            # 14 batidas inteiras
    x, mist = _mix(tmp_path, dur, batidas, total)
    assert mist._voltas() == efeitos.voltas_musica(dur, total, batidas) == 3
    at = [t for t in _ataques(x) if 1.0 < t < total - 2.0]      # sem as fades de entrada e saída
    assert len(at) > 20
    intervalos = np.diff(at)
    assert np.all(np.abs(intervalos - 0.5) < 0.012), intervalos  # nenhuma batida fora do lugar na emenda


def test_sem_batida_transicao_curta_fixa(tmp_path):
    dur, total = 7.75, 20.0
    assert efeitos.periodo_loop(dur, None) == dur - efeitos.XFADE_LOOP
    x, mist = _mix(tmp_path, dur, None, total)                   # música sem batida reconhecida: não falha
    assert mist._voltas() == 3 and len(x) >= int(SR * (total - 0.1))
