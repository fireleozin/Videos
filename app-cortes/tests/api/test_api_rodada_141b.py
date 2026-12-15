"""Rotas da rodada 1.4.1 (15/12): opções do canal, "mandar o dia para o celular" e pasta do Drive com áudio."""
import subprocess
import time

from cortes_app import config, pipeline
from conftest import FFMPEG


def test_opcoes_do_canal(cliente):
    r = cliente.get("/api/canais/danilo/opcoes")
    assert r.status_code == 200 and r.json()["opcoes"]["bipe_palavrao"] is True
    r = cliente.put("/api/canais/danilo/opcoes", json={"bipe_palavrao": False, "atraso_narracao_s": 9, "xpto": 1})
    assert r.status_code == 200 and r.json()["opcoes"]["bipe_palavrao"] is False
    assert r.json()["opcoes"]["atraso_narracao_s"] == 3.0                       # preso no limite
    assert cliente.put("/api/canais/danilo/opcoes", json={"desfocar_placas": "sim"}).status_code == 400
    assert cliente.get("/api/canais/nao_existe/opcoes").status_code == 404
    assert pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})["bipe_palavrao"] is False


def test_celular_dia_sem_videos(cliente):
    assert cliente.post("/api/celular/dia", json={"data": "2026-13-99x"}).status_code == 400
    r = cliente.post("/api/celular/dia", json={"data": "2026-12-15"})
    assert r.status_code == 404 and "Nenhum" in r.json()["detail"]
    assert cliente.get("/api/celular/dia", params={"data": "2026-12-15"}).status_code in (404, 405)   # só POST


def test_previsao_com_placas_do_canal(cliente):
    r = cliente.get("/api/previsao", params={"minutos": 10, "modo": "cortes", "canal": "danilo"})
    assert r.status_code == 200 and any(e["etapa"] == "placas" for e in r.json()["etapas"])


def test_pasta_do_drive_com_video_e_audio_sugere_narracao(cliente, app_isolado, monkeypatch, tmp_path, video_sintetico):
    from cortes_app import servidor
    v = video_sintetico("em_pe", dur=3.0)
    a = tmp_path / "narracao.m4a"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=2", "-c:a", "aac", str(a)], check=True)
    monkeypatch.setattr(pipeline, "baixar_link", lambda *x, **k: [str(v), str(a)])
    r = cliente.post("/api/downloads", json={"url": "https://drive.google.com/drive/folders/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg"})
    did = r.json()["id"]
    for _ in range(200):
        d = next(x for x in cliente.get("/api/downloads").json() if x["id"] == did)
        if d["estado"] in ("pronto", "erro"):
            break
        time.sleep(0.05)
    assert d["estado"] == "pronto", d
    assert d["arquivos"] == [str(v)] and d["audios"] == [str(a)]
    assert d["sugestao_narracao"] == {"video": str(v), "narracao": str(a)}


def test_pasta_do_drive_so_com_audio_nao_da_erro(cliente, app_isolado, monkeypatch, tmp_path):
    a = tmp_path / "so.m4a"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=2", "-c:a", "aac", str(a)], check=True)
    monkeypatch.setattr(pipeline, "baixar_link", lambda *x, **k: [str(a)])
    did = cliente.post("/api/downloads", json={"url": "https://drive.google.com/drive/folders/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg"}).json()["id"]
    for _ in range(200):
        d = next(x for x in cliente.get("/api/downloads").json() if x["id"] == did)
        if d["estado"] in ("pronto", "erro"):
            break
        time.sleep(0.05)
    assert d["estado"] == "pronto" and d.get("audio") and d["audios"] == [str(a)] and d["sugestao_narracao"] is None
