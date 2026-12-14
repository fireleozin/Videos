"""Biblioteca de memes pela API: lista, envio do PC (som, vídeo, imagem: padronizados pelo FFmpeg), download
simulado (sem YouTube), edição de trecho, caminhos maliciosos, exportar/importar (zip malicioso), arquivo preso
no Windows (409), disco cheio (507) e limites de envio (413)."""
import io
import json
import os
import subprocess
import time
import zipfile
from pathlib import Path

import pytest

from conftest import FFMPEG, ffprobe_json
from cortes_app import config, memes, memes_api

pytestmark = pytest.mark.midia


def gera(tmp_path, args, nome):
    p = tmp_path / nome
    subprocess.run([FFMPEG, "-v", "error", "-y"] + args + [str(p)], check=True, timeout=120)
    return p


def loud(p):
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(p), "-af", "loudnorm=print_format=json",
                        "-f", "null", "-"], capture_output=True, timeout=120)
    t = r.stderr.decode()
    return json.loads(t[t.rindex("{"):t.rindex("}") + 1])


def esperar_fila(c, lim=60):
    t = time.time()
    while time.time() - t < lim:
        if not c.get("/api/memes").json()["fila"]["ativa"]:
            return True
        time.sleep(0.1)
    return False


def pega(c, mid):
    return next((m for m in c.get("/api/memes").json()["memes"] if m["id"] == mid), None)


def enviar(c, arq, nome_arquivo, mime, **data):
    with open(arq, "rb") as f:
        return c.post("/api/memes/upload", files={"arquivo": (nome_arquivo, f, mime)}, data=data)


def test_lista_inicial(cliente):
    d = cliente.get("/api/memes").json()
    n = len(json.loads((config.BASE / "memes" / "lista.json").read_text(encoding="utf-8"))["memes"])
    assert len(d["memes"]) == n
    assert all(m["status"] == "a_conferir" and not m["baixado"] and m["arquivo_url"] is None for m in d["memes"])
    assert d["fila"]["ativa"] is False and d["etiquetas"][0] == "risada"


def test_upload_som_tira_silencio_e_normaliza(cliente, tmp_path):
    som = gera(tmp_path, ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=1", "-f", "lavfi",
                          "-i", "sine=f=440:d=3:sample_rate=44100", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=1.5",
                          "-filter_complex", "[1]volume=0.05[s];[0][s][2]concat=n=3:v=0:a=1"], "som_baixo.wav")
    r = enviar(cliente, som, "som baixo.wav", "audio/wav", nome="Bip de teste", tags="risada,choque,xpto")
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["tipo"] == "som" and m["proprio"] and m["status"] == "aprovado" and m["tags"] == ["risada", "choque"]
    assert 2.8 <= m["duracao"] <= 3.3, "silêncio das pontas saiu"
    arq = memes.pasta_arquivos() / f"{m['id']}.m4a"
    L = loud(arq)
    assert abs(float(L["input_i"]) + 16) <= 1.5 and float(L["input_tp"]) <= -1.0
    assert ffprobe_json(arq)["streams"][0]["codec_name"] == "aac"
    r = cliente.get(m["arquivo_url"])
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mp4"
    assert cliente.get(m["original_url"]).status_code == 200


def test_upload_som_longo_corta_em_5s(cliente, tmp_path):
    longo = gera(tmp_path, ["-f", "lavfi", "-i", "sine=f=330:d=9"], "longo.mp3")
    m = enviar(cliente, longo, "longo.mp3", "audio/mpeg", tags="tchau").json()
    assert 4.8 <= m["duracao"] <= 5.05 and m["nome"] == "longo"


def test_upload_video_e_imagem(cliente, tmp_path):
    vid = gera(tmp_path, ["-f", "lavfi", "-i", "testsrc2=s=1280x720:r=25:d=7", "-f", "lavfi", "-i", "sine=f=500:d=7",
                          "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"],
               "video.mp4")
    r = enviar(cliente, vid, "video.mp4", "video/mp4", nome="Vídeo teste", tipo="video", inicio="0,5", fim="6")
    assert r.status_code == 200, r.text
    m = r.json()
    s = ffprobe_json(memes.pasta_arquivos() / f"{m['id']}.mp4")
    v = next(x for x in s["streams"] if x["codec_type"] == "video")
    a = next((x for x in s["streams"] if x["codec_type"] == "audio"), None)
    assert (v["codec_name"], v["width"], v["height"], v["avg_frame_rate"]) == ("h264", 854, 480, "30/1")
    assert a is not None and a["codec_name"] == "aac"
    assert 3.8 <= float(s["format"]["duration"]) <= 4.1
    assert cliente.get(m["arquivo_url"]).headers["content-type"] == "video/mp4"
    # ajustar o trecho do enviado do PC: refaz a partir do original
    cliente.put(f"/api/memes/{m['id']}", json={"inicio": 2, "fim": 4})
    assert esperar_fila(cliente)
    assert 1.9 <= pega(cliente, m["id"])["duracao"] <= 2.1
    # vídeo mudo em pé ganha faixa de silêncio
    mudo = gera(tmp_path, ["-f", "lavfi", "-i", "testsrc2=s=721x1281:r=60:d=2", "-c:v", "libx264", "-preset",
                           "ultrafast", "-pix_fmt", "yuv420p"], "mudo.mp4")
    m = enviar(cliente, mudo, "mudo.mp4", "video/mp4").json()
    s = ffprobe_json(memes.pasta_arquivos() / f"{m['id']}.mp4")
    v = next(x for x in s["streams"] if x["codec_type"] == "video")
    assert m["tipo"] == "video" and v["height"] == 854 and v["width"] % 2 == 0
    assert any(x["codec_type"] == "audio" for x in s["streams"])
    img = gera(tmp_path, ["-f", "lavfi", "-i", "testsrc2=s=1600x900:d=1", "-frames:v", "1"], "img.png")
    m = enviar(cliente, img, "img.png", "image/png", tags="vitoria").json()
    assert m["tipo"] == "imagem" and cliente.get(m["arquivo_url"]).headers["content-type"] == "image/png"
    assert ffprobe_json(memes.pasta_arquivos() / f"{m['id']}.png")["streams"][0]["width"] == 854


def test_upload_arquivo_estragado(cliente):
    r = cliente.post("/api/memes/upload", files={"arquivo": ("lixo.mp3", io.BytesIO(b"nada de audio" * 50),
                                                             "audio/mpeg")})
    assert r.status_code == 400 and "Não consegui" in r.json()["detail"]
    assert not list((memes.pasta() / "tmp").glob("envio_*"))


@pytest.fixture
def downloads_falsos(cliente, monkeypatch):
    """baixar_trecho gera o trecho com o FFmpeg (no lugar do yt-dlp); `ruins` = url -> erro."""
    chamadas, ruins = [], {}

    def falso(url, inicio, fim, tipo, destino):
        chamadas.append((url, inicio, fim, tipo, time.time()))
        if url in ruins:
            raise ruins[url]
        dur = (fim + memes.FOLGA) - max(0, inicio - memes.FOLGA)
        if tipo == "som":
            p = destino / "bruto.webm"
            subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=600:d={dur:.2f}",
                            "-c:a", "libopus", str(p)], check=True)
        else:
            p = destino / "bruto.mp4"
            subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=854x480:r=30:d={dur:.2f}",
                            "-f", "lavfi", "-i", f"sine=f=700:d={dur:.2f}", "-c:v", "libx264", "-preset", "ultrafast",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(p)], check=True)
        return p
    monkeypatch.setattr(memes, "baixar_trecho", falso)
    monkeypatch.setattr(memes, "buscar_substituto", lambda busca, excluir="": {
        "url": "https://www.youtube.com/watch?v=NOVO123abc", "titulo": "Substituto", "duracao": 8.0})
    return chamadas, ruins


def test_fila_de_downloads(cliente, downloads_falsos, monkeypatch):
    chamadas, ruins = downloads_falsos
    d = cliente.get("/api/memes").json()
    som = next(m for m in d["memes"] if m["tipo"] == "som")
    vid = next(m for m in d["memes"] if m["tipo"] == "video")
    morto, login = d["memes"][5], d["memes"][6]
    ruins[morto["url"]] = memes.ErroDownload("morto", "Esse vídeo saiu do YouTube.", "ERROR: Video unavailable")
    ruins[login["url"]] = memes.ErroDownload("login", "O YouTube pediu login ou verificação.", "ERROR: Sign in")
    monkeypatch.setattr(memes, "PAUSA", 0.5)
    r = cliente.post("/api/memes/baixar", json={"ids": [som["id"], vid["id"], morto["id"], login["id"]]})
    assert r.status_code == 200 and r.json()["na_fila"] == 4
    f = cliente.get("/api/memes").json()["fila"]
    assert f["ativa"] and f["total"] == 4
    assert esperar_fila(cliente)
    tempos = [x[4] for x in chamadas]
    assert all(b - a >= 0.45 for a, b in zip(tempos, tempos[1:])), "um por vez, com pausa"
    m1, m2, m3, m4 = (pega(cliente, x["id"]) for x in (som, vid, morto, login))
    assert m1["baixado"] and m1["duracao"] <= 5.0
    assert abs(chamadas[0][1] - som["inicio"]) < 0.01 and abs(chamadas[0][2] - som["fim"]) < 0.01
    assert m2["baixado"] and m2["arquivo_url"].startswith(f"/api/memes/{m2['id']}/arquivo") and m2["duracao"] <= 4.0
    assert m3["baixado"] and m3["trocado"] and m3["url_original"] == morto["url"] and "NOVO123abc" in m3["url"]
    assert m3["status"] == "a_conferir"
    assert not m4["baixado"] and "login" in m4["erro"]
    monkeypatch.setattr(memes, "PAUSA", 0.0)
    del ruins[login["url"]]
    cliente.post("/api/memes/baixar", json={"ids": [login["id"]]})
    esperar_fila(cliente)
    m4 = pega(cliente, login["id"])
    assert m4["baixado"] and not m4["erro"], "tentar de novo funcionou"
    morto2 = d["memes"][7]
    ruins[morto2["url"]] = memes.ErroDownload("morto", "Esse vídeo saiu do YouTube.", "x")
    monkeypatch.setattr(memes, "buscar_substituto", lambda busca, excluir="": None)
    cliente.post("/api/memes/baixar", json={"ids": [morto2["id"]]})
    esperar_fila(cliente)
    assert "troque o link" in pega(cliente, morto2["id"])["erro"]
    # editar status / trecho
    r = cliente.put(f"/api/memes/{m1['id']}", json={"status": "aprovado", "tags": ["risada", "vitoria"]})
    assert r.status_code == 200 and r.json()["status"] == "aprovado" and r.json()["baixado"]
    n = len(chamadas)
    r = cliente.put(f"/api/memes/{m1['id']}", json={"inicio": 1.0, "fim": 3.5})
    assert r.status_code == 200 and not r.json()["baixado"] and r.json()["baixando"] in ("fila", "baixando")
    esperar_fila(cliente)
    m = pega(cliente, m1["id"])
    assert m["baixado"] and len(chamadas) == n + 1 and abs(chamadas[-1][1] - 1.0) < 0.01
    assert 2.3 <= m["duracao"] <= 2.6
    for corpo in ({"inicio": 3, "fim": 2}, {"inicio": "abc"}, {"status": "talvez"}):
        assert cliente.put(f"/api/memes/{m1['id']}", json=corpo).status_code == 400, corpo
    assert cliente.put("/api/memes/nao_existe", json={"status": "fora"}).status_code == 404
    # baixar todos (sem os "fora") e parar
    cliente.put(f"/api/memes/{d['memes'][10]['id']}", json={"status": "fora"})
    esperados = sum(1 for m in cliente.get("/api/memes").json()["memes"] if m["status"] != "fora" and not m["baixado"])
    r = cliente.post("/api/memes/baixar", json={"todos": True})
    assert r.json()["na_fila"] == esperados and r.json()["fila"]["total"] == esperados
    assert cliente.post("/api/memes/parar").status_code == 200
    assert esperar_fila(cliente)


def test_novo_por_link_e_apagar(cliente, downloads_falsos):
    r = cliente.post("/api/memes", json={"url": "https://www.youtube.com/watch?v=abcdefghijk", "nome": "Meu meme",
                                         "tipo": "video", "tags": ["fail"], "inicio": 2, "fim": 5})
    assert r.status_code == 200 and r.json()["proprio"] and r.json()["origem"] == "link"
    mid = r.json()["id"]
    esperar_fila(cliente)
    assert pega(cliente, mid)["baixado"]
    assert cliente.post("/api/memes", json={"url": "nada", "tipo": "som"}).status_code == 400
    assert cliente.post("/api/memes", json={"url": "https://x.com/a", "tipo": "som", "inicio": 0,
                                            "fim": 99}).status_code == 400
    assert cliente.post("/api/memes", json={"url": "javascript:alert(1)", "tipo": "som"}).status_code == 400
    r = cliente.delete(f"/api/memes/{mid}")
    assert r.status_code == 200 and pega(cliente, mid) is None
    assert not list(memes.pasta_arquivos().glob(f"{mid}.*"))
    da_lista = cliente.get("/api/memes").json()["memes"][0]["id"]
    r = cliente.delete(f"/api/memes/{da_lista}")
    assert r.json()["meme"]["status"] == "fora" and pega(cliente, da_lista) is not None


@pytest.mark.parametrize("url", ["/api/memes/..%2F..%2Fconfig/arquivo", "/api/memes/%2E%2E/arquivo",
                                 "/api/memes/a.b/arquivo", "/api/memes/x%5C..%5Cy/original"])
def test_caminhos_maliciosos(cliente, url):
    assert cliente.get(url).status_code == 404


def test_exportar_importar_e_zip_malicioso(cliente, tmp_path, monkeypatch, app_isolado):
    som = gera(tmp_path, ["-f", "lavfi", "-i", "sine=f=440:d=2"], "som.wav")
    m = enviar(cliente, som, "som.wav", "audio/wav", nome="ok").json()
    lista_ids = [x["id"] for x in cliente.get("/api/memes").json()["memes"]]
    cliente.put(f"/api/memes/{lista_ids[1]}", json={"status": "fora"})
    r = cliente.get("/api/memes/exportar")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    assert "memes_estudio_" in r.headers.get("content-disposition", "")
    nomes = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert "estado.json" in nomes and [n for n in nomes if n.startswith("arquivos/")] == [f"arquivos/{m['id']}.m4a"]
    assert not list((memes.pasta() / "tmp").glob("exportar_*"))
    zip_bytes = r.content
    # "outro PC" (pasta nova)
    monkeypatch.setattr(config, "DADOS", tmp_path / "dados_outro_pc")
    r = cliente.post("/api/memes/importar", files={"arquivo": ("memes.zip", io.BytesIO(zip_bytes), "application/zip")})
    assert r.status_code == 200 and r.json()["arquivos"] == 1
    bib = {x["id"]: x for x in r.json()["memes"]}
    assert bib[m["id"]]["baixado"] and bib[m["id"]]["status"] == "aprovado"
    assert bib[lista_ids[1]]["status"] == "fora"
    mal = io.BytesIO()
    with zipfile.ZipFile(mal, "w") as zz:
        zz.writestr("estado.json", json.dumps({"memes": {
            "../../x": {"status": "aprovado"},
            "p_evil": {"proprio": True, "nome": "x", "tipo": "som", "url": "javascript:alert(1)"},
            lista_ids[0]: {"status": "aprovado", "tags": ["<b>"], "inicio": "abc"}}}))
        zz.writestr("../../fora.m4a", b"x")
        zz.writestr("arquivos/../../fora2.m4a", b"x")
        zz.writestr("arquivos/p_evil.exe", b"x")
    r = cliente.post("/api/memes/importar", files={"arquivo": ("mal.zip", mal.getvalue(), "application/zip")})
    assert r.status_code == 200
    assert not list(tmp_path.rglob("fora*.m4a")) and not list(tmp_path.rglob("*.exe")), "nada fora da pasta"
    bib = {x["id"]: x for x in r.json()["memes"]}
    assert "p_evil" not in bib and bib[lista_ids[0]]["status"] == "aprovado" and bib[lista_ids[0]]["tags"] == []
    r = cliente.post("/api/memes/importar", files={"arquivo": ("x.zip", io.BytesIO(b"nao sou zip"),
                                                               "application/zip")})
    assert r.status_code == 400 and "zip" in r.json()["detail"]


def test_aprovados_para_o_motor(cliente, tmp_path):
    som = gera(tmp_path, ["-f", "lavfi", "-i", "sine=f=440:d=2"], "som.wav")
    m = enviar(cliente, som, "som.wav", "audio/wav").json()
    ap = memes.aprovados()
    assert [x for x in ap if Path(x["caminho"]).is_file()] and any(m["id"] in x["caminho"] for x in ap)


# ---------------------------------------------------------------- arquivo preso, disco cheio, limites
def test_arquivo_preso_vira_409(cliente, tmp_path, monkeypatch):
    som = gera(tmp_path, ["-f", "lavfi", "-i", "sine=f=440:d=2"], "som.wav")
    real = os.replace
    monkeypatch.setattr(memes.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError(32, "em uso")))
    r = enviar(cliente, som, "som.wav", "audio/wav", nome="preso")
    assert r.status_code == 409 and "Windows" in r.json()["detail"]
    monkeypatch.setattr(memes.os, "replace", real)
    r = enviar(cliente, som, "som.wav", "audio/wav", nome="ok")
    assert r.status_code == 200 and r.json()["baixado"]
    mid = r.json()["id"]
    assert not [p for p in memes.pasta_originais().iterdir() if "preso" in p.name]
    memes.editar(mid, {"status": "aprovado"})
    zb = cliente.get("/api/memes/exportar").content
    monkeypatch.setattr(memes.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError(32, "em uso")))
    r = cliente.post("/api/memes/importar", files={"arquivo": ("m.zip", io.BytesIO(zb), "application/zip")})
    assert r.status_code == 409 and "Windows" in r.json()["detail"]
    monkeypatch.setattr(memes.os, "replace", real)
    assert not list(memes.pasta_arquivos().glob("*.parcial.*"))
    monkeypatch.setattr(memes, "apagar", lambda mid: (_ for _ in ()).throw(memes.ArquivoPreso(memes.MSG_PRESO)))
    r = cliente.delete(f"/api/memes/{mid}")
    assert r.status_code == 409 and "Windows" in r.json()["detail"], "ArquivoPreso em qualquer rota vira 409"


def test_estado_estragado_vira_409(cliente):
    memes.pasta().mkdir(parents=True, exist_ok=True)
    memes._arq_estado().write_text("{")
    r = cliente.get("/api/memes")
    assert r.status_code == 409 and "estragou" in r.json()["detail"]
    assert memes._arq_estado().read_text() == "{"


def test_exportar_com_disco_cheio(cliente, tmp_path, monkeypatch):
    som = gera(tmp_path, ["-f", "lavfi", "-i", "sine=f=440:d=2"], "som.wav")
    enviar(cliente, som, "som.wav", "audio/wav")
    monkeypatch.setattr(zipfile.ZipFile, "write",
                        lambda self, *a, **k: (_ for _ in ()).throw(OSError(28, "No space left on device")))
    r = cliente.get("/api/memes/exportar")
    assert r.status_code == 507 and "cheio" in r.json().get("detail", "")
    assert not list((memes.pasta() / "tmp").glob("exportar_*"))


@pytest.fixture
def contador_multipart(monkeypatch):
    import starlette.formparsers as fp
    lido = {"n": 0}
    orig = fp.MultiPartParser.on_part_data

    def conta(self, data, start, end):
        lido["n"] += end - start
        return orig(self, data, start, end)
    monkeypatch.setattr(fp.MultiPartParser, "on_part_data", conta)
    monkeypatch.setattr(memes_api, "LIMITE_UPLOAD", 1024 * 1024)
    return lido


CORPO = (b"--XyZ\r\nContent-Disposition: form-data; name=\"arquivo\"; filename=\"g.mp4\"\r\nContent-Type: video/mp4"
         b"\r\n\r\n" + b"\0" * (20 * 1024 * 1024) + b"\r\n--XyZ--\r\n")
TIPO = {"content-type": "multipart/form-data; boundary=XyZ"}


def test_upload_acima_do_limite(cliente, contador_multipart):
    r = cliente.post("/api/memes/upload", files={"arquivo": ("grande.mp4", io.BytesIO(os.urandom(3 * 1024 * 1024)),
                                                             "video/mp4")})
    assert r.status_code == 413 and "grande" in r.json().get("detail", "")
    assert not list((memes.pasta() / "tmp").glob("envio_*"))


def test_limite_antes_de_ler_o_corpo(cliente, contador_multipart):
    r = cliente.post("/api/memes/upload", content=CORPO, headers=TIPO)
    assert r.status_code == 413 and contador_multipart["n"] == 0, "recusa pelo content-length sem ler o formulário"


def test_limite_chunked(cliente, contador_multipart):
    def pedacos():
        yield CORPO[:100000]
        for i in range(100000, len(CORPO), 256 * 1024):
            yield CORPO[i:i + 256 * 1024]
    r = cliente.post("/api/memes/upload", content=pedacos(), headers=TIPO)
    assert r.status_code == 413 and contador_multipart["n"] < 2 * 1024 * 1024


def test_limite_no_router_sozinho(app_isolado, contador_multipart):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app2 = FastAPI()
    app2.include_router(memes_api.router)
    r = TestClient(app2).post("/api/memes/upload", content=CORPO, headers=TIPO)
    assert r.status_code == 413 and contador_multipart["n"] == 0
