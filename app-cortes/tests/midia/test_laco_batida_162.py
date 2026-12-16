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


def _ataques(x: np.ndarray, frac: float = 0.3) -> list:
    lim = frac * float(np.abs(x).max())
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
    assert efeitos.voltas_musica(dur, total, batidas) == 3 and mist._voltas() in (3, 4)   # 4: sem o rabo mudo
    at = [t for t in _ataques(x) if 1.0 < t < total - 2.0]      # sem as fades de entrada e saída
    assert len(at) > 20
    intervalos = np.diff(at)
    assert np.all(np.abs(intervalos - 0.5) < 0.012), intervalos  # nenhuma batida fora do lugar na emenda


def test_sem_batida_transicao_curta_fixa(tmp_path):
    dur, total = 7.75, 20.0
    assert efeitos.periodo_loop(dur, None) == dur - efeitos.XFADE_LOOP
    x, mist = _mix(tmp_path, dur, None, total)                   # música sem batida reconhecida: não falha
    assert mist._voltas() == 3 and len(x) >= int(SR * (total - 0.1))


# ---------------------------------------------------------------- crítico visual (bloqueio): introdução e rabo mudo
def _faixa_com_intro(tmp_path):
    """3 s de introdução (220 Hz, sem batida), corpo de 3 a 12 s (440 Hz + clique a cada 0,5 s) e 3 s de silêncio
    digital no fim: 15 s ao todo, como uma faixa de funk de verdade em miniatura."""
    mus = tmp_path / "intro.wav"
    expr = ("if(lt(t,3),0.3*sin(2*PI*220*t),if(lt(t,12),0.3*sin(2*PI*440*t)"
            "+0.5*lt(mod(t-3,0.5),0.002),0))")
    _ff(["-f", "lavfi", "-i", f"aevalsrc='{expr}':s={SR}:d=15", str(mus)])
    return mus


def _janelas_db(x, ini, fim, jan=0.1):
    a, b = int(ini * SR), int(fim * SR)
    n = (b - a) // int(jan * SR)
    seg = x[a: a + n * int(jan * SR)].astype(np.float64).reshape(n, -1)
    return 20 * np.log10(np.sqrt((seg ** 2).mean(axis=1)) + 1e-9)


def _mix_intro(tmp_path, batidas, total=40.0):
    mus = _faixa_com_intro(tmp_path)
    assert efeitos.limites_som(str(mus)) == (0.0, 12.0)          # o rabo mudo sai; a introdução (com som) fica
    mist = efeitos.Mistura(total)
    mist.musica = (str(mus), 0.0, efeitos.envelope_ducking([], total, str(tmp_path / "env.wav")))
    mist.batidas = batidas
    saida = tmp_path / "mix_intro.wav"
    _ff(["-f", "lavfi", "-t", f"{total}", "-i", f"anullsrc=r={SR}:cl=stereo"] + mist.entradas()
        + ["-filter_complex", mist.filtro("[0:a]", 1, "am"), "-map", "[am]", "-ac", "1", str(saida)])
    return _pcm(saida), mist._plano()


def test_laco_pula_a_introducao_e_entra_na_batida(tmp_path):
    batidas = [3.0 + 0.5 * k for k in range(18)]                  # 3,0 … 11,5
    x, pl = _mix_intro(tmp_path, batidas)
    assert pl["alinhado"] and pl["o"] == 2.6 and pl["corte"] == 11.5 and pl["P"] == 8.5
    niveis = _janelas_db(x, 3.2, 40.0 - 2.0)                      # do corpo até antes do fade do fim
    assert niveis.min() > np.median(niveis) - 3.0, niveis.min()   # nada de buraco nem de introdução na emenda
    at = [t for t in _ataques(x, 0.6) if 3.2 < t < 38.0]           # clique (0,8) acima do tom (0,3)
    d = np.diff(at)
    assert len(at) > 50 and np.all(np.abs(d - 0.5) < 0.012), d     # a batida continua na grade através das emendas
    # e o ritmo.batidas_no_video acha as mesmas batidas que tocaram
    from cortes_app import ritmo
    grade = ritmo.batidas_no_video({"bpm": 120, "confianca": 0.9, "batidas": batidas, "duracao": 15.0}, 40.0,
                                   (0.0, 12.0))
    perto = [min(abs(g - t) for g in grade) for t in at]
    assert max(perto) < 0.012


def test_laco_sem_batida_sem_rabo_mudo(tmp_path):
    x, pl = _mix_intro(tmp_path, None)
    assert not pl["alinhado"] and pl["corte"] == 12.0                # o silêncio do fim não toca
    niveis = _janelas_db(x, 0.9, 40.0 - 2.0)
    assert niveis.min() > np.median(niveis) - 3.0, niveis.min()
