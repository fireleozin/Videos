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


def test_183_dia_manda_a_versao_certa_e_nao_o_que_ja_saiu(cliente, app_isolado, monkeypatch):
    """Crítico (1.8.3): em "os dois" o celular recebia o vídeo longo duas vezes; e às 22h só dava para mandar hoje."""
    import json

    from cortes_app import celular, config
    config.salvar(dict(config.carregar(), redes_edicao=["youtube"], redes_cortes=["reels", "tiktok"]))
    pasta = config.LOTES / "l1"
    pasta.mkdir(parents=True)
    for n in ("longo", "curto", "postado"):
        (pasta / f"{n}.mp4").write_bytes(n.encode())
    (pasta / "lote.json").write_text(json.dumps({"modo": "edicao", "criado": 1, "postar_em": "2027-01-05"}), encoding="utf-8")
    (pasta / "plano.json").write_text(json.dumps({"edicoes": [], "cortes": [
        {"id": "E1", "titulo": "Os dois", "arquivo": str(pasta / "longo.mp4"), "arquivo_curto": str(pasta / "curto.mp4"), "destino": "os_dois",
         "versao_curta": True},
        {"id": "E2", "titulo": "Já saiu", "arquivo": str(pasta / "postado.mp4"), "postado": True}]}), encoding="utf-8")
    recebidos = []
    monkeypatch.setattr(celular, "abrir_dia", lambda itens, dia: recebidos.extend(itens) or {"itens": []})
    assert cliente.post("/api/celular/dia", json={"data": "2027-01-05"}).status_code == 200
    assert {(i["versao"], i["arquivo"].replace("\\", "/").rsplit("/", 1)[1]) for i in recebidos} == {("longa", "longo.mp4"), ("curta", "curto.mp4")}
    assert next(i for i in recebidos if i["versao"] == "curta")["falta"] == ["reels", "tiktok"]
    h = celular.pagina_dia({"dia": "2027-01-05", "itens": [{**i, "nome": "a.mp4", "horario": "12:00"} for i in recebidos]}, "/v/x")
    assert "terça, 05/01 12:00" in h and "Versão curta" in h and "Vídeo longo" in h and str(pasta) not in h and "E1" not in h


def test_183_link_do_dia_aguenta_a_janela_minimizada(app_isolado, monkeypatch, tmp_path):
    from cortes_app import celular
    v = tmp_path / "a.mp4"
    v.write_bytes(b"x")
    monkeypatch.setattr(celular, "ip_da_rede", lambda: "192.168.0.9")
    monkeypatch.setattr(celular, "_subir", lambda ip: 8767)
    dia, um = celular.abrir_dia([{"arquivo": str(v), "titulo": "a"}], "2027-01-05"), celular.abrir(str(v), "a.mp4")
    agora = celular._links[dia["token"]]["sinal"]
    celular._limpar_expirados(agora + 100)
    assert dia["token"] in celular._links and um["token"] not in celular._links
    celular._limpar_expirados(agora + 200)
    assert dia["token"] not in celular._links


def test_183_postar_pela_api_fica_desligado(cliente):
    assert cliente.post("/api/redes/instagram/postagens", json={}).status_code == 403
