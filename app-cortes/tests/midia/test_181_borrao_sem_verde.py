"""1.8.1 (print da dona): em PC de 12+ núcleos, o gblur num quadro minúsculo zerava linhas da cor e o borrão da placa saía verde e roxo."""
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG
from cortes_app import editor_render, midia


@pytest.mark.parametrize("mascara", [False, True])
def test_cor_do_borrao_nao_depende_dos_nucleos(mascara, tmp_path):
    inf = midia.InfoVideo("x", 0.0, 1920, 1080, 30.0, False, "", 8)
    areas = [{"x": 0.3, "y": 0.2, "w": 0.25, "h": 0.5}, {"x": 0.6, "y": 0.7, "w": 0.12, "h": 0.06}]
    if mascara:
        areas = [dict(a, t0=0.0, t1=1.0) for a in areas]
        vf = editor_render._borrar_mascara(areas, inf, "r", str(tmp_path), 30.0)
    else:
        vf = editor_render._cadeia_borrar(areas, inf, "r")

    def cor(fios):
        r = subprocess.run([FFMPEG, "-v", "error", "-filter_threads", fios, "-filter_complex_threads", fios, "-f", "lavfi", "-i",
                            "color=0x7f8a94:s=1920x1080:r=30:d=0.1", "-filter_complex", f"[0:v]format=yuv420p{vf}[v]", "-map", "[v]",
                            "-frames:v", "2", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"], capture_output=True, cwd=tmp_path, timeout=120)
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-400:]
        return np.frombuffer(r.stdout, np.uint8).reshape(2, -1)[:, 1920 * 1080:].astype(int)
    for fios in ("1", "16", "32"):
        c = cor(fios)
        assert c.min() > 110 and c.max() < 145, (fios, c.min(), c.max())      # fundo cinza-azulado: nenhuma linha verde (0) ou roxa
