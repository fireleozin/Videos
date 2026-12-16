"""Crítico visual/áudio da 1.6.1: música em laço sem estalo na emenda e volume final -14 LUFS (±0,5) com pico real
até -1,5 dBTP mesmo quando o áudio tem picos altos e volume baixo (antes ficava -15 LUFS / -1,1 dBTP)."""
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG
from cortes_app import efeitos, renderizar as rend


def _ff(args):
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y"] + args, check=True, capture_output=True, timeout=180)


def _pcm(arq, sr=48000) -> np.ndarray:
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(arq), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, timeout=120, check=True)
    return np.frombuffer(r.stdout, np.float32)


def test_musica_em_laco_sem_estalo_na_emenda(tmp_path):
    # música de 4,03 s que termina no meio do ciclo: o laço seco (stream_loop) dá um degrau na emenda
    mus = tmp_path / "musica.wav"
    _ff(["-f", "lavfi", "-i", "sine=f=440:d=4.03:sample_rate=48000", "-af", "volume=0.5", str(mus)])
    total = 11.0
    n = efeitos.voltas_musica(4.03, total)
    assert n == 3                                   # 1.6.2: transição de 0,4 s -> 4,03 + 2 x (4,03 - 0,4) >= 11
    mist = efeitos.Mistura(total)
    env = efeitos.envelope_ducking([], total, str(tmp_path / "env.wav"))
    mist.musica = (str(mus), 0.0, env)
    ent = mist.entradas()
    assert "-stream_loop" not in ent and ent.count("-i") == n + 1      # as voltas + o envelope
    saida = tmp_path / "mix.wav"
    _ff(["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=48000:cl=stereo"] + ent
        + ["-filter_complex", mist.filtro("[0:a]", 1, "am"), "-map", "[am]", "-ac", "1", str(saida)])
    x = _pcm(saida)
    assert len(x) >= int(48000 * (total - 0.1))
    meio = x[48000: int(48000 * (total - 2))]                          # sem as fades de entrada e saída
    pico = float(np.abs(meio).max())
    assert pico > 0.01
    salto = float(np.abs(np.diff(meio)).max())
    # seno de 440 Hz: entre duas amostras muda no máximo 2·π·440/48000 ≈ 0,058 do pico; o degrau seco passava de 0,5
    assert salto < 0.12 * pico, (salto, pico)
    # e não some o som na emenda (a transição é de potência constante)
    janelas = np.sqrt(np.convolve(meio ** 2, np.ones(2400) / 2400, mode="valid"))
    assert janelas.min() > 0.5 * janelas.max()
    # o ritmo usa o mesmo período do laço
    per = efeitos.periodo_loop(4.03)
    assert abs(per - (4.03 - efeitos.xfade_loop(4.03))) < 1e-9 and efeitos.xfade_loop(200) == efeitos.XFADE_LOOP


def test_volume_e_pico_real_no_alvo_com_picos_altos(tmp_path):
    """Fala baixinha (-24 LUFS) com estalos que chegam a 0 dBFS: o loudnorm linear não subia o volume."""
    v = tmp_path / "pronto.mp4"
    _ff(["-f", "lavfi", "-i", "color=c=gray:s=320x180:r=30:d=12",
         "-f", "lavfi", "-i", "anoisesrc=color=white:amplitude=0.12:d=12:r=48000:seed=7",
         "-f", "lavfi", "-i", "aevalsrc='0.99*sgn(sin(2*PI*3000*t))*lt(mod(t,1.5),0.0015)':s=48000:d=12",
         "-filter_complex", "[1:a][2:a]amix=inputs=2:normalize=0,aformat=channel_layouts=stereo[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "192k",
         "-shortest", str(v)])
    i0, tp0 = rend._medir_loudness(str(v))
    assert i0 is not None and i0 < -14.6 and tp0 is not None and tp0 > -1.5     # o caso do crítico: baixo e com pico
    res = rend._ajustar_loudness(v, tmp_path, None, 12.0)
    i, tp = rend._medir_loudness(str(v))
    assert res["corrigido"]
    assert abs(i - rend.LUFS_ALVO) <= 0.5, (i, tp)
    assert tp <= rend.PICO_MAX + 0.05, (i, tp)
    assert not list(tmp_path.glob("pronto_*.mp4")), "as passadas de teste não ficam na pasta"


@pytest.mark.parametrize("dur,total,n", [(200.0, 60.0, 1), (60.0, 60.0, 1), (30.0, 100.0, 4), (0.1, 10.0, 1)])
def test_voltas_da_musica(dur, total, n):
    assert efeitos.voltas_musica(dur, total) == n
    if n > 1:
        assert dur + (n - 1) * efeitos.periodo_loop(dur) >= total
