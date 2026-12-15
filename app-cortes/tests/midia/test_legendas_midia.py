"""Legenda desenhada de verdade pelo libass (FFmpeg): o Revelar fica ancorado na linha de cima (a 2ª linha entra
embaixo, nunca empurra a 1ª para o queixo) e as fontes novas são achadas pela pasta fontes/."""
import copy
import shutil
import subprocess

import numpy as np

from conftest import FFMPEG
from cortes_app import config
from cortes_app import legendas as L

FALA = [(0.2, 0.5, "Hoje", 0), (0.5, 0.7, "eu", 0), (0.7, 1.0, "rodei", 0), (1.0, 1.3, "o", 0), (1.3, 1.7, "dia", 0),
        (1.7, 2.0, "todo", 0), (2.0, 2.4, "na", 0), (2.4, 3.0, "chuva", 0)]


def _quadro(pasta, t):
    r = subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=black:s=1080x1920:d=4", "-vf",
                        "ass=l.ass:fontsdir=fontes", "-ss", f"{t}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt",
                        "gray", "-"], cwd=pasta, capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(1920, 1080)


def _linhas_com_texto(q):
    ys = np.where((q > 200).sum(axis=1) > 3)[0]
    return (int(ys.min()), int(ys.max())) if len(ys) else None


def test_revelar_linha_de_cima_fixa(tmp_path):
    shutil.copytree(config.FONTES, tmp_path / "fontes")
    ap = copy.deepcopy(config.APARENCIA)
    ap["titulo"]["mostrar"] = False
    ap["legenda"]["estilo"] = "revelar"
    L.gerar_ass(FALA, 4.0, "", ap, "rosto", {}, str(tmp_path / "l.ass"))
    assert "Poppins ExtraBold" in (tmp_path / "l.ass").read_text(encoding="utf-8")
    uma = _linhas_com_texto(_quadro(tmp_path, 0.45))        # só "HOJE"
    duas = _linhas_com_texto(_quadro(tmp_path, 2.3))        # o bloco em 2 linhas
    assert uma and duas
    assert abs(uma[0] - duas[0]) <= 6                       # o topo da 1ª linha não sobe quando a 2ª entra
    assert duas[1] - duas[0] > (uma[1] - uma[0]) * 1.6       # a 2ª linha entrou embaixo
    assert duas[1] <= L.Y_MAX_LEGENDA                        # fora da área dos botões
