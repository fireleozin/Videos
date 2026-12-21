"""1.7.4: um efeito longe do começo não pode guardar na memória tudo o que vem antes dele.

Antes, `_ramo` atrasava o pedaço do efeito com `setpts=PTS+t0`; o overlay esperava esse pedaço e o FFmpeg segurava os
quadros até lá (~90 MB por segundo em 1080p). Na Edição completa, um zoom no minuto 2 pedia uns 11 GB e o vídeo travava.
"""
import subprocess
import sys

import numpy as np
import pytest

from cortes_app import copia_leve, editor_render, midia, placas

L, A, FPS, DUR = 640, 360, 30, 16


def _grafo(t0, t1, cadeia):
    filtros = []
    fim = editor_render._ramo("[0:v]", 1, t0, t1, cadeia, filtros)
    return ";".join(filtros), fim


def _cadeia(t0, t1):
    return f"trim=start={t0:.4f}:end={t1:.4f},setpts=PTS-STARTPTS,negate"


def _quadros(grafo, fim):
    r = subprocess.run([midia.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={L}x{A}:r={FPS}:d={DUR}",
                        "-filter_complex", grafo, "-map", fim, "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=240)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-800:]
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, A, L)


def test_efeito_entra_so_no_seu_tempo():
    t0, t1 = 12.0, 13.0
    com = _quadros(*_grafo(t0, t1, _cadeia(t0, t1)))
    sem = _quadros("[0:v]null[x]", "[x]")
    assert len(com) == len(sem) == DUR * FPS
    dif = np.abs(com.astype(np.int16) - sem.astype(np.int16)).mean(axis=(1, 2))
    a, b = int(t0 * FPS), int(t1 * FPS)
    assert dif[:a].max() < 1.5 and dif[b + 1:].max() < 1.5          # fora do efeito, a imagem é a mesma
    assert dif[a + 1:b - 1].min() > 20                              # dentro, o efeito está lá


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="mede a memória pelo /proc do Linux")
def test_memoria_nao_cresce_com_a_distancia():
    def pico(t0):
        grafo, fim = _grafo(t0, t0 + 1.0, _cadeia(t0, t0 + 1.0))
        cod = ("import resource,subprocess,sys;r=subprocess.run(sys.argv[1:]);"
               "print(r.returncode,resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)")
        r = subprocess.run([sys.executable, "-c", cod, midia.FFMPEG, "-v", "error", "-f", "lavfi", "-i",
                            f"testsrc2=s=1280x720:r={FPS}:d={DUR}", "-filter_complex", grafo, "-map", fim,
                            "-f", "null", "-"], capture_output=True, text=True, timeout=280)
        cod_ff, kb = r.stdout.split()
        assert cod_ff == "0", r.stderr[-800:]
        return int(kb) / 1024
    perto, longe = pico(1.0), pico(14.0)
    assert longe < perto + 150, f"efeito aos 14 s: {longe:.0f} MB; ao 1 s: {perto:.0f} MB"


def test_copia_leve_cobre_a_busca_das_placas():
    """A cópia de 720p feita para os rostos serve também à busca das placas (senão o 4K é lido outra vez)."""
    assert copia_leve.MARGEM >= placas.ANTES_DEPOIS + 1.5
