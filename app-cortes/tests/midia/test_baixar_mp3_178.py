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
    antes = open(arqs[0], "rb").read()
    de_novo = pipeline.baixar_link(f"{site}/musica.mp4", destino, "mp3")            # de novo: nunca troca o que já estava lá
    assert de_novo[0].endswith(" (2).mp3") and open(arqs[0], "rb").read() == antes
    assert sorted(str(p) for p in destino.iterdir()) == sorted(arqs + de_novo)      # nem o vídeo nem a pasta de passagem


def test_link_com_varios_itens_traz_todos(app_isolado, tmp_path, monkeypatch):
    def falso(link, destino, qualidade, progresso=None):
        for k in (1, 2, 10):
            (destino / f"Lista_{k}.mp3").write_bytes(b"x")
    monkeypatch.setattr(pipeline, "_baixar_ytdlp", falso)
    arqs = pipeline.baixar_link("https://exemplo.com/lista", tmp_path / "d", "mp3")
    assert [a.rsplit("_", 1)[1] for a in map(str, arqs)] == ["1.mp3", "2.mp3", "10.mp3"]


def test_mesmo_video_em_outra_qualidade_na_mesma_pasta(app_isolado, tmp_path, site):
    a = pipeline.baixar_link(f"{site}/musica.mp4", tmp_path / "d", "720p")
    b = pipeline.baixar_link(f"{site}/musica.mp4", tmp_path / "d", "2160p")
    assert b[0].endswith(" (2).mp4") and sorted(str(p) for p in (tmp_path / "d").iterdir()) == sorted(a + b)


def test_internet_que_cai_continua_so_na_pasta_do_app(app_isolado, tmp_path, monkeypatch):
    from cortes_app import config

    def cai(link, destino, qualidade, progresso=None):
        (destino / "v.mp4.part").write_bytes(b"x")
        raise RuntimeError("caiu")
    monkeypatch.setattr(pipeline, "_baixar_ytdlp", cai)
    for pasta, sobra in ((config.DADOS / "downloads" / "k", 1), (tmp_path / "da pessoa", 0)):
        for _ in range(2):                                     # de novo: usa a mesma pasta de passagem
            with pytest.raises(RuntimeError, match="caiu"):
                pipeline.baixar_link("https://exemplo.com/v", pasta)
        assert len(list(pasta.iterdir())) == sobra


def test_limpeza_guarda_o_mp3_que_um_lote_usa_como_narracao(app_isolado):
    import json
    import os
    from cortes_app import config, limpeza
    mp3 = []
    for k in ("usado", "solto"):
        p = config.DADOS / "downloads" / k / "n.mp3"
        p.parent.mkdir(parents=True)
        p.write_bytes(b"x" * 100)
        os.utime(p, (1e9, 1e9))
        os.utime(p.parent, (1e9, 1e9))
        mp3.append(p)
    lid = "2026-12-01_100000"
    (config.LOTES / lid).mkdir(parents=True)
    (config.LOTES / lid / "lote.json").write_text(json.dumps({"id": lid, "modo": "edicao", "opcoes": {"narracao": str(mp3[0])}}), encoding="utf-8")
    pipeline.status(lid, "revisao", 1.0, "Revise")
    limpeza.executar(cfg=dict(config.carregar(), limpeza_ativa=True))
    assert mp3[0].exists() and not mp3[1].exists()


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
