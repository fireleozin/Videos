"""Rotas da Música (/api/musica) com um yt-dlp FALSO (nada de internet): busca, trecho para ouvir, aviso de risco
por canal antes de baixar, download só do áudio conferido pelo ffprobe (arquivo disfarçado é recusado e nada fica
na pasta), BPM na biblioteca, músicas livres da pasta, apagar, caminhos maliciosos e o MP3 de um corte/vídeo."""
import json
import time
from pathlib import Path

import pytest

from conftest import FFMPEG
from cortes_app import config, musica_yt

pytestmark = pytest.mark.midia

YT_FALSO = r'''
import json, os, subprocess, sys
args = sys.argv[1:]
ff = os.environ["FAKE_FFMPEG"]
modo = os.environ.get("FAKE_MODO", "ok")
if "-J" in args:
    q = args[-1].split(":", 1)[1]
    if modo == "sem_rede":
        print("ERROR: Unable to download API page: <urlopen error [Errno 11001] getaddrinfo failed>", file=sys.stderr)
        sys.exit(1)
    print(json.dumps({"entries": [
        {"id": "abcDEF12345", "title": q + " (clipe oficial)", "channel": "Banda X", "duration": 201},
        {"id": "longoLONGO1", "title": q + " 1 hora", "channel": "Mix", "duration": 3600},
        {"id": "../../etc", "title": "id ruim", "duration": 10}]}))
    sys.exit(0)
saida = args[args.index("-o") + 1].replace("%(ext)s", "m4a")
if modo == "video":
    cmd = [ff, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:d=8", "-f", "lavfi", "-i", "sine=d=8",
           "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-f", "mp4", saida]
else:
    dur = 20 if "--download-sections" in args else 30
    expr = "if(gte(t,0.5),sin(2*PI*1500*t)*exp(-60*mod(t-0.5,0.5)),0)"
    cmd = [ff, "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc=exprs='{expr}':s=44100:d={dur}", "-c:a", "aac",
           saida]
print("[download]  10.0% of 1.00MiB", flush=True)
subprocess.run(cmd, check=True)
print("[download] 100.0% of 1.00MiB", flush=True)
'''


@pytest.fixture
def yt(yt_falso, monkeypatch):
    monkeypatch.setenv("FAKE_FFMPEG", FFMPEG)
    yt_falso(YT_FALSO)
    return monkeypatch


def esperar(c, fid, lim=60):
    t0 = time.time()
    while time.time() - t0 < lim:
        f = next((x for x in c.get("/api/musica").json()["faixas"] if x["id"] == fid), None)
        if f and f["estado"] in ("pronto", "erro"):
            return f
        time.sleep(0.2)
    raise AssertionError("download não terminou")


def test_lista_vazia_e_fontes_livres(cliente):
    d = cliente.get("/api/musica").json()
    assert d["faixas"] == [] and d["aviso_aceito"] is False and d["canal"] == "danilo"
    nomes = [f["nome"] for f in d["fontes_livres"]]
    assert "Biblioteca de Áudio do YouTube" in nomes and "Pixabay Music" in nomes
    assert all(f["url"].startswith("https://") for f in d["fontes_livres"])
    assert Path(d["pastas"]["livres"]).parent == config.DADOS / "musicas"
    assert cliente.get("/api/musica?canal=naoexiste").status_code == 404


def test_busca(cliente, yt):
    r = cliente.get("/api/musica/buscar", params={"q": "  funk  do   carro "})
    assert r.status_code == 200
    res = r.json()["resultados"]
    assert [x["video_id"] for x in res] == ["abcDEF12345", "longoLONGO1"]       # id estranho fica fora
    assert res[0]["titulo"].startswith("funk do carro") and res[0]["autor"] == "Banda X"
    assert res[1]["longa"] is True and res[0]["longa"] is False and res[0]["baixada"] is False
    assert cliente.get("/api/musica/buscar", params={"q": "a"}).status_code == 400


def test_busca_sem_internet(cliente, yt):
    yt.setenv("FAKE_MODO", "sem_rede")
    r = cliente.get("/api/musica/buscar", params={"q": "lofi"})
    assert r.status_code == 502 and "internet" in r.json()["detail"]


def test_previa_de_20s(cliente, yt):
    r = cliente.post("/api/musica/previa", json={"video_id": "abcDEF12345", "duracao": 201})
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    a = cliente.get(url)
    assert a.status_code == 200 and a.headers["content-type"].startswith("audio/") and len(a.content) > 1000
    parcial = cliente.get(url, headers={"Range": "bytes=0-99"})          # o player pula no trecho
    assert parcial.status_code == 206 and len(parcial.content) == 100
    assert cliente.post("/api/musica/previa", json={"video_id": "../x"}).status_code == 400
    assert cliente.get("/api/musica/previa/..%2F..%2Fconfig.json").status_code == 404


def test_baixar_pede_o_aviso_e_confere_o_arquivo(cliente, yt):
    corpo = {"video_id": "abcDEF12345", "titulo": "Música X", "autor": "Banda X", "duracao": 30, "canal": "danilo"}
    r = cliente.post("/api/musica/baixar", json=corpo)
    assert r.status_code == 409 and "Entendi" in r.json()["detail"]
    assert cliente.post("/api/musica/aviso", json={"canal": "danilo"}).json()["ok"]
    assert cliente.get("/api/musica").json()["aviso_aceito"] is True
    fid = cliente.post("/api/musica/baixar", json=corpo).json()["id"]
    assert fid == "yt_abcDEF12345"
    f = esperar(cliente, fid)
    assert f["estado"] == "pronto", f
    assert f["risco"] is True and f["origem"] == "youtube" and f["titulo"] == "Música X"
    assert abs(f["bpm"] - 120) <= 2 and "arquivo" not in f
    a = cliente.get(f["arquivo_url"])
    assert a.status_code == 200 and a.headers["content-type"] == "audio/mp4"
    arqs = [p.name for p in musica_yt.pasta("youtube").iterdir()]
    assert arqs == ["abcDEF12345.m4a"]                                # nada de temporário sobrando
    busca = cliente.get("/api/musica/buscar", params={"q": "xy"}).json()["resultados"]
    assert busca[0]["baixada"] is True
    # outro canal ainda não viu o aviso
    config.salvar(dict(config.carregar(), canais=[{"id": "danilo", "nome": "D"}, {"id": "outro", "nome": "O"}]))
    assert cliente.get("/api/musica?canal=outro").json()["aviso_aceito"] is False
    assert cliente.post("/api/musica/baixar", json=dict(corpo, canal="outro", video_id="zzzZZZ99999")).status_code == 409
    # apagar
    assert cliente.delete(f"/api/musica/{fid}").json()["ok"]
    assert list(musica_yt.pasta("youtube").iterdir()) == []
    assert cliente.delete(f"/api/musica/{fid}").status_code == 404
    assert cliente.delete("/api/musica/..%2F..%2Fconfig").status_code in (404, 405)


def test_baixar_recusa_video_disfarcado_e_longo(cliente, yt):
    musica_yt.aceitar_aviso("danilo")
    yt.setenv("FAKE_MODO", "video")
    fid = cliente.post("/api/musica/baixar", json={"video_id": "vidVID12345", "canal": "danilo"}).json()["id"]
    f = esperar(cliente, fid)
    assert f["estado"] == "erro" and "conferência" in f["erro"] and f["arquivo_url"] is None
    assert [p for p in musica_yt.pasta("youtube").iterdir()] == []
    r = cliente.post("/api/musica/baixar", json={"video_id": "longoLONGO1", "duracao": 3600, "canal": "danilo"})
    assert r.status_code == 400 and "20 minutos" in r.json()["detail"]


def test_musicas_livres_da_pasta(cliente, tmp_path):
    import subprocess
    livres = musica_yt.pasta("livres")
    expr = "if(gte(t,0.5),sin(2*PI*1500*t)*exp(-60*mod(t-0.5,0.6)),0)"     # 100 BPM
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc=exprs='{expr}':s=44100:d=20",
                    str(livres / "Pixabay - Lofi Carro.mp3")], check=True, timeout=60)
    (livres / "leia-me.txt").write_text("não é música", encoding="utf-8")
    t0 = time.time()
    while True:
        fs = cliente.get("/api/musica").json()["faixas"]
        assert len(fs) == 1
        if fs[0]["estado"] == "pronto" or time.time() - t0 > 30:
            break
        time.sleep(0.2)
    f = fs[0]
    assert f["origem"] == "livre" and f["risco"] is False and f["titulo"] == "Pixabay - Lofi Carro"
    assert f["estado"] == "pronto" and abs(f["bpm"] - 100) <= 2
    assert cliente.get(f["arquivo_url"]).status_code == 200
    assert cliente.post("/api/musica/abrir_pasta", json={"qual": "livres"}).json()["ok"]
    assert cliente.post("/api/musica/abrir_pasta", json={"qual": "../.."}).status_code == 400


def test_mp3_do_corte_e_do_video(cliente, lote_sintetico):
    from cortes_app import pipeline
    lt = lote_sintetico("lmp3", tipo="deitado", dur=4.0)
    r = cliente.post("/api/musica/extrair_audio", json={"lote": lt.id, "video": "V1"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["nome"].endswith(".mp3") and Path(d["caminho"]).parent == musica_yt.pasta("audios")
    a = cliente.get(d["url"])
    assert a.status_code == 200 and a.headers["content-type"] == "audio/mpeg"
    assert "attachment" in a.headers.get("content-disposition", "")
    # corte ainda não gerado
    plano = pipeline.ler(lt.id, "plano.json")
    cid = (plano.get("cortes") or [{}])[0].get("id", "C1")
    assert cliente.post("/api/musica/extrair_audio", json={"lote": lt.id, "item_id": cid}).status_code == 404
    # corte "pronto": arquivo dentro de prontos/
    pronto = config.LOTES / lt.id / "prontos" / "18h00_C1_teste.mp4"
    pronto.write_bytes(Path(lt.videos["V1"]).read_bytes())
    with config.trava(config.LOTES / lt.id / "plano.json"):
        plano = pipeline.ler(lt.id, "plano.json")
        if plano.get("cortes"):
            plano["cortes"][0]["arquivo"] = str(pronto)
            pipeline.gravar(lt.id, "plano.json", plano)
    if plano.get("cortes"):
        r = cliente.post("/api/musica/extrair_audio", json={"lote": lt.id, "item_id": cid})
        assert r.status_code == 200 and r.json()["nome"] == "18h00_C1_teste.mp3"
    assert cliente.post("/api/musica/extrair_audio", json={"lote": "../x", "video": "V1"}).status_code == 404
    assert cliente.get("/api/musica/audio/..%2Fbiblioteca.json").status_code == 404
    assert json.loads(json.dumps(d))
