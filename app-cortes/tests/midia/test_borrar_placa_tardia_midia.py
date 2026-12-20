"""1.6.3: desfoque de uma placa que só aparece tarde no vídeo (editor_render.filtro_borrar com t0/t1).

O pedaço borrado é calculado só no tempo dele (trim) e volta ao tempo certo com quadros vazios (tpad). Sem o tpad, o
overlay segurava o vídeo principal até receber o 1º quadro borrado: o FFmpeg guardava t0 segundos de vídeo na
memória (uma Edição completa 4K com placas passava de 11 GB e era morta por falta de memória).

Confere, com vídeo sintético (lavfi, nunca mídia de verdade):
- os quadros são IGUAIS aos da referência simples (o mesmo borrão no vídeo todo, ligado só com enable);
- a memória do FFmpeg fica baixa com a placa aos 40 s, e o mesmo grafo SEM o tpad (o jeito antigo) acumula: assim
  o teste prova que pegaria a volta do problema. Resolução pequena (640x360) para ser rápido; o acúmulo de 40 s
  (~1200 quadros, ~400 MB) continua bem visível."""
import os
import re
import subprocess
import sys

import pytest

from cortes_app import editor_render, midia

pytestmark = pytest.mark.skipif(os.name == "nt", reason="mede a memória com resource (só Linux/macOS)")

W, H, FPS, DUR = 640, 360, 30, 46.0
T0, T1 = 40.0, 45.0
AREA = {"x": 0.4, "y": 0.6, "w": 0.1, "h": 0.05}


def _inf():
    return midia.InfoVideo("sintetico", DUR, W, H, float(FPS), False, "", 8)


def _fonte() -> list:
    return ["-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r={FPS}:d={DUR}"]


def _grafo(trecho: str) -> str:
    return f"[0:v]null{trecho}[v]"


def _com_tempo() -> str:
    return editor_render.filtro_borrar({"inf": _inf(), "borrar": [dict(AREA, t0=T0, t1=T1)]}, 0)


def _referencia() -> str:
    """O mesmo borrão sem trim/tpad (calculado em todo quadro), ligado só no tempo da placa."""
    sem = editor_render.filtro_borrar({"inf": _inf(), "borrar": [dict(AREA)]}, 0)
    m = re.search(r"overlay=(\d+):(\d+)$", sem)
    assert m, sem
    return sem[:m.start()] + f"overlay={m.group(1)}:{m.group(2)}:enable='between(t,{T0:.3f},{T1:.3f})'"


def _quadros(trecho: str, de: float, ate: float) -> list:
    """MD5 de cada quadro entre `de` e `ate` s (o grafo roda no vídeo inteiro, como no render)."""
    r = subprocess.run([midia.FFMPEG, "-hide_banner", "-v", "error", *_fonte(), "-filter_complex",
                        _grafo(trecho) + f";[v]select='between(t,{de},{ate})'[s]", "-map", "[s]",
                        "-pix_fmt", "yuv420p", "-f", "framemd5", "-"], capture_output=True, timeout=300)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-2000:]
    linhas = [ln for ln in r.stdout.decode().splitlines() if ln and not ln.startswith("#")]
    return [ln.split(",")[-1].strip() for ln in linhas]


_MEDIR = ("import resource, subprocess, sys\n"
          "r = subprocess.run(sys.argv[1:], capture_output=True)\n"
          "sys.stderr.write(r.stderr.decode('utf-8', 'replace')[-2000:])\n"
          "print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, r.returncode)\n")


def _pico_mb(trecho: str) -> float:
    """Pico de memória (MB) de um FFmpeg que roda o grafo no vídeo todo, num processo novo (o máximo dos filhos
    é só dele)."""
    r = subprocess.run([sys.executable, "-c", _MEDIR, midia.FFMPEG, "-hide_banner", "-v", "error", *_fonte(),
                        "-filter_complex", _grafo(trecho), "-map", "[v]", "-f", "null", "-"],
                       capture_output=True, timeout=300)
    kb, rc = r.stdout.decode().split()
    assert rc == "0", r.stderr.decode("utf-8", "replace")
    return int(kb) / 1024.0 / (1024.0 if sys.platform == "darwin" else 1.0)


def test_placa_tardia_quadros_iguais_a_referencia():
    com, ref = _com_tempo(), _referencia()
    assert "tpad=start_duration=40.000" in com and "trim=start=40.000" in com
    a, b = _quadros(com, T0 - 0.5, T1 + 0.6), _quadros(ref, T0 - 0.5, T1 + 0.6)
    assert len(a) == len(b) >= int((T1 - T0 + 1.0) * FPS) - 2
    diferentes = [k for k, (x, y) in enumerate(zip(a, b)) if x != y]
    assert not diferentes, f"{len(diferentes)} quadros diferentes da referência (o 1º no índice {diferentes[0]})"
    # e o borrão está mesmo lá: dentro do tempo da placa, diferente do vídeo sem desfoque
    limpo = _quadros("", T0 + 1.0, T0 + 1.2)
    assert _quadros(com, T0 + 1.0, T0 + 1.2) != limpo


def test_placa_tardia_nao_acumula_memoria():
    com = _com_tempo()
    sem_tpad = re.sub(r",tpad=start_duration=[\d.]+:color=black@0", "", com)
    assert sem_tpad != com
    novo, antigo = _pico_mb(com), _pico_mb(sem_tpad)
    # 40 s de 640x360 guardados = ~1200 quadros x 0,35 MB = ~400 MB. Com o tpad o pico fica perto do de um FFmpeg
    # sem filtro nenhum; o jeito antigo passa de 250 MB a mais (prova de que o teste pega o acúmulo)
    assert novo < 200, f"pico de {novo:.0f} MB com a placa aos 40 s: está acumulando quadros"
    assert antigo > novo + 250, f"sem o tpad: {antigo:.0f} MB; com: {novo:.0f} MB (o teste não mede o acúmulo?)"
