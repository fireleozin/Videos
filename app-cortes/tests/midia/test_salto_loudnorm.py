"""O loudnorm deixa um salto no relógio do som perto do fim, em certas durações (12,034 s: 66 ms). Lê os pts dos pacotes: um
aresample=async=1 na leitura esconderia o defeito."""
import re
import subprocess
from pathlib import Path

import pytest

from cortes_app import config, memes, midia, renderizar

pytestmark = pytest.mark.midia
APITOS = r"aevalsrc=0.5*sin(2*PI*1000*t)*lt(mod(t\,0.5)\,0.05):s=48000"


def ff(*a):
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)


def saltos(arq):
    r = subprocess.run([midia.FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(arq)],
                       capture_output=True, text=True, check=True).stdout
    p = [float(x.strip(",")) for x in r.split()]
    assert len(p) > 300
    return [(round(x, 2), round(1000 * (y - x - 1024 / 48000))) for x, y in zip(p, p[1:]) if abs(y - x - 1024 / 48000) > 0.002]


@pytest.fixture
def video(app_isolado, tmp_path):
    v = tmp_path / "vídeo.mp4"
    ff("-f", "lavfi", "-i", "color=gray:s=320x180:r=30:d=14", "-f", "lavfi", "-i", f"{APITOS}:d=14", "-pix_fmt", "yuv420p", "-c:a", "aac", v)
    return v


@pytest.mark.parametrize("projeto", [False, True], ids=["edição de hoje", "projeto"])
def test_render(video, tmp_path, projeto):
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False})
    c = {"id": "E1", "edicao": True, "titulos": ["a"], "titulo": "a", "formato": "horizontal", "modo": "cinema", "legendas": False,
         "tirar_pausas": False, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 12.034}], **({"manter_tudo": True} if projeto else {})}
    renderizar.renderizar_corte(c, {"V1": str(video)}, {"V1": {"palavras": [], "segmentos": []}}, cfg, tmp_path / "t", tmp_path / "s.mp4", previa=True)
    assert saltos(tmp_path / "s.mp4") == []


def test_meme(video, tmp_path):
    ff("-i", video, "-t", "12.034", "-af", memes._filtro_audio({"input_i": -30, "input_tp": -6, "input_lra": 1, "input_thresh": -40}, 12.034),
       "-vn", "-c:a", "aac", tmp_path / "m.mp4")
    assert saltos(tmp_path / "m.mp4") == []


def test_todo_loudnorm_que_vira_som_do_video_acerta_o_relogio():
    """Loudnorm novo sem o acerto volta a atrasar o fim do som. Fora: as medidas (print_format) e os que só gravam WAV."""
    pasta, faltam = Path(renderizar.__file__).parent, []
    for arq in sorted(pasta.rglob("*.py")):
        s = arq.read_text(encoding="utf-8")
        for m in re.finditer(r"loudnorm=I=-?\d", s):
            if "asetpts=N/SR/TB" not in s[m.start():m.start() + 420] and "print_format" not in s[m.start():m.start() + 60]:
                faltam.append(f"{arq.name}:{s.count(chr(10), 0, m.start()) + 1}")
    assert {x.split(":")[0] for x in faltam} <= {"voz_clone.py", "base.py"} and len(faltam) <= 3, faltam
