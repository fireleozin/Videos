"""1.4.1: borrão de placa pequena nunca vira um bloco verde (o gblur num quadro minúsculo estragava a cor)."""
import subprocess
from types import SimpleNamespace

import numpy as np

from conftest import FFMPEG
from cortes_app import editor_render


def test_placa_pequena_borrada_sem_bloco_verde():
    inf = SimpleNamespace(largura=1920, altura=1080)
    for ar in ({"x": 0.49, "y": 0.58, "w": 0.042, "h": 0.031}, {"x": 0.3, "y": 0.7, "w": 0.3, "h": 0.15}):
        f = editor_render.filtro_borrar({"borrar": [dict(ar, t0=0.0, t1=2.0)], "inf": inf}, 0)
        x, y = int(ar["x"] * 1920) // 2 * 2, int(ar["y"] * 1080) // 2 * 2
        w, h = int(ar["w"] * 1920) // 2 * 2, int(ar["h"] * 1080) // 2 * 2
        r = subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=0xC8B4AA:s=1920x1080:d=1:r=30",
                            "-filter_complex", f"[0:v]format=yuv420p,setpts=PTS-STARTPTS{f},crop={w}:{h}:{x}:{y}[v]",
                            "-map", "[v]", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           capture_output=True, check=True, timeout=60)
        m = np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3).astype(float).mean(axis=(0, 1))
        assert abs(m[0] - 0xC8) < 25 and abs(m[1] - 0xB4) < 25 and abs(m[2] - 0xAA) < 25, m
