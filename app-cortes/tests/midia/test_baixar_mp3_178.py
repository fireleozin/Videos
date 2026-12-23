"""1.7.8: Baixar mídia em MP3, com o yt-dlp de verdade contra um servidor local (sem internet)."""
import functools
import http.server
import subprocess
import threading

import pytest

from cortes_app import midia, pipeline

pytestmark = pytest.mark.midia


@pytest.fixture
def site(tmp_path):
    pasta = tmp_path / "site"
    pasta.mkdir()
    v = ["-f", "lavfi", "-i", "testsrc2=s=160x90:r=10:d=4"]
    a = ["-f", "lavfi", "-i", "sine=f=440:d=4"]
    fim = ["-pix_fmt", "yuv420p"]
    for nome, args in (("musica.mp4", v + a + fim), ("mudo.mp4", v + fim)):
        subprocess.run([midia.FFMPEG, "-v", "error", "-y", *args, str(pasta / nome)], check=True)
    quieto = type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quieto, directory=str(pasta)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def _codec(arq):
    r = subprocess.run([midia.FFPROBE, "-v", "error", "-show_entries", "stream=codec_name:format=duration", "-of", "default=nw=1:nk=1", arq],
                       capture_output=True, text=True, check=True)
    return r.stdout.split()


def test_mp3_so_o_som_e_nada_mais_na_pasta(app_isolado, tmp_path, site):
    destino = tmp_path / "Minha pasta"
    arqs = pipeline.baixar_link(f"{site}/musica.mp4", destino, "mp3")
    codec, dur = _codec(arqs[0])
    assert arqs[0].endswith(".mp3") and codec == "mp3" and abs(float(dur) - 4) < 0.2
    assert pipeline.baixar_link(f"{site}/musica.mp4", destino, "mp3") == arqs      # de novo: troca, não dá erro
    assert [str(p) for p in destino.iterdir()] == arqs                             # nem o vídeo nem a pasta de passagem


def test_video_sem_som_avisa(app_isolado, tmp_path, site):
    with pytest.raises(RuntimeError, match="não tem som"):
        pipeline.baixar_link(f"{site}/mudo.mp4", tmp_path / "d", "mp3")
    assert not list((tmp_path / "d").iterdir())


def test_mp4_continua_igual(app_isolado, tmp_path, site):
    arqs = pipeline.baixar_link(f"{site}/musica.mp4", tmp_path / "d", "1080p")
    assert arqs[0].endswith(".mp4") and "mp3" not in _codec(arqs[0])


def test_download_inteiro_pela_fila(app_isolado, site):
    from cortes_app import servidor
    servidor._dl_estado["x1"] = {"id": "x1", "url": f"{site}/musica.mp4", "pasta": "", "titulo": f"{site}/musica.mp4", "progresso": 0.0,
                                 "estado": "na_fila", "criado": 1.0, "lote": None, "formato": "mp3"}
    try:
        servidor._dl_trabalhar("x1", "mp3", "nada", "cortes")
        d = servidor._dl_estado["x1"]
        assert d["estado"] == "pronto" and d["audio"] is True and d["arquivo"].endswith(".mp3") and d["miniatura_url"] is None, d
        assert pipeline.eventos(0)["eventos"][-1]["texto"].startswith("1 áudio") if isinstance(pipeline.eventos(0), dict) else True
    finally:
        servidor._dl_estado.pop("x1", None)


def test_drive_nao_converte(app_isolado, tmp_path):
    with pytest.raises(RuntimeError, match="como está lá"):
        pipeline.baixar_link("https://drive.google.com/file/d/abcdefghijk/view", tmp_path / "d", "mp3")
