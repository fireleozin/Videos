"""Rotas da 1.5.0: biblioteca de efeitos prontos (lista, aprovar, baixar sem internet, importar pack .zip e pasta,
apagar), animações do app (lista e prévia) e logo própria (enviar, info, apagar, arquivo ruim)."""
import io
import subprocess
import zipfile

import pytest
from PIL import Image

from conftest import FFMPEG
from cortes_app import efeitos_prontos as ep

pytestmark = pytest.mark.api


def png_bytes(w=400, h=200, cor=(255, 225, 77, 255), margem=0) -> bytes:
    im = Image.new("RGBA", (w + 2 * margem, h + 2 * margem), (0, 0, 0, 0))
    im.paste(Image.new("RGBA", (w, h), cor), (margem, margem))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def test_lista_inicial(cliente):
    d = cliente.get("/api/efeitos_prontos").json()
    assert len(d["itens"]) == 87 and d["fila"]["ativa"] is False
    assert {"assets.mixkit.co", "cdn.freesound.org"} <= set(d["hosts"])
    assert all(i["status"] == "a_conferir" and not i["baixado"] and i["licenca"] for i in d["itens"])
    assert {i["categoria"] for i in d["itens"]} == {"sons", "overlays", "transicoes", "elementos"}
    som = next(i for i in d["itens"] if i["id"] == "freesound_653929")
    assert "OminousPlayer" in som["credito"] and som["url_pagina"].startswith("https://freesound.org/")


def test_aprovar_e_fora(cliente):
    r = cliente.put("/api/efeitos_prontos/freesound_653929", json={"status": "aprovado"})
    assert r.status_code == 200 and r.json()["status"] == "aprovado"
    assert cliente.put("/api/efeitos_prontos/freesound_653929", json={"status": "xx"}).status_code == 400
    assert cliente.put("/api/efeitos_prontos/nao_existe", json={"status": "fora"}).status_code == 404
    assert cliente.put("/api/efeitos_prontos/..%2F..%2Fx", json={"status": "fora"}).status_code in (404, 405)
    # item da lista não troca nome/categoria
    r = cliente.put("/api/efeitos_prontos/freesound_653929", json={"nome": "outro", "categoria": "overlays"}).json()
    assert r["nome"] == "Suspense" and r["categoria"] == "sons"


def test_baixar_sem_internet_vira_erro_no_item(cliente, monkeypatch):
    import urllib.error

    def sem_rede(url, timeout=30.0):      # (o proxy local do ambiente deixaria passar: a rede é simulada aqui)
        raise urllib.error.URLError("getaddrinfo failed (teste)")
    monkeypatch.setattr(ep, "_abrir", sem_rede)
    r = cliente.post("/api/efeitos_prontos/baixar", json={"ids": ["freesound_585257"]})
    assert r.status_code == 200 and r.json()["na_fila"] == 1
    import time
    t0 = time.time()
    while cliente.get("/api/efeitos_prontos").json()["fila"]["ativa"] and time.time() - t0 < 15:
        time.sleep(0.1)
    i = next(x for x in cliente.get("/api/efeitos_prontos").json()["itens"] if x["id"] == "freesound_585257")
    assert "Sem conexão" in i["erro"] and not i["baixado"]
    assert cliente.post("/api/efeitos_prontos/baixar", json={}).status_code == 400
    assert cliente.post("/api/efeitos_prontos/baixar", json={"categoria": "xx"}).status_code == 400
    assert cliente.get("/api/efeitos_prontos/freesound_585257/arquivo").status_code == 404


@pytest.mark.midia
def test_importar_pack_zip_e_apagar(cliente, tmp_path):
    wav = tmp_path / "pop.wav"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=500:d=0.7", str(wav)], check=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pop.wav", wav.read_bytes())
        z.writestr("seta.png", png_bytes())
        z.writestr("trojan.mp4", b"MZ" + b"\x00" * 5000)
    r = cliente.post("/api/efeitos_prontos/importar", files={"arquivo": ("Meu pack.zip", buf.getvalue(), "application/zip")},
                     data={"nome": "Meu pack"})
    assert r.status_code == 200, r.text
    rel = r.json()["relatorio"]
    assert len(rel["importados"]) == 2 and rel["recusados"][0]["arquivo"] == "trojan.mp4"
    proprios = [i for i in r.json()["itens"] if i["proprio"]]
    assert len(proprios) == 2 and all(i["status"] == "aprovado" for i in proprios)
    som = next(i for i in proprios if i["categoria"] == "sons")
    a = cliente.get(som["arquivo_url"])
    assert a.status_code == 200 and a.headers["content-type"] == "audio/wav"
    assert a.headers.get("x-content-type-options") == "nosniff"
    r = cliente.put(f"/api/efeitos_prontos/{som['id']}", json={"nome": "Pop meu", "credito": "Feito por mim"})
    assert r.json()["nome"] == "Pop meu" and r.json()["credito"] == "Feito por mim"
    assert cliente.delete(f"/api/efeitos_prontos/{som['id']}").json() == {"item": None}
    assert not any(i["id"] == som["id"] for i in cliente.get("/api/efeitos_prontos").json()["itens"])
    # não é zip / zip quebrado / pasta
    assert cliente.post("/api/efeitos_prontos/importar", files={"arquivo": ("x.rar", b"Rar!", "application/x-rar")}
                        ).status_code == 400
    assert cliente.post("/api/efeitos_prontos/importar", files={"arquivo": ("x.zip", b"PK\x03\x04quebrado", "application/zip")}
                        ).status_code == 400
    assert cliente.post("/api/efeitos_prontos/importar_pasta", json={"caminho": str(tmp_path / "nada")}).status_code == 400


def test_zip_slip_pela_api(cliente, tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("../../escapou.png", png_bytes())
    r = cliente.post("/api/efeitos_prontos/importar", files={"arquivo": ("p.zip", buf.getvalue(), "application/zip")})
    assert r.status_code == 400 and "perigoso" in r.json()["detail"]
    assert not (tmp_path.parent / "escapou.png").exists()


def test_animacoes_lista(cliente):
    a = cliente.get("/api/animacoes").json()
    assert [x["id"] for x in a] == ["contador_rs", "seta", "circulo", "curte_segue", "sininho", "moldura_rec"]
    assert cliente.get("/api/animacoes/nada/previa.mp4").status_code == 404


@pytest.mark.midia
def test_animacao_previa(cliente):
    r = cliente.get("/api/animacoes/contador_rs/previa.mp4?valor=1008.69")
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4" and len(r.content) > 2000


def test_logo(cliente):
    assert cliente.get("/api/aparencia/logo/info").json()["url"] is None
    assert cliente.get("/api/aparencia/logo").status_code == 404
    r = cliente.post("/api/aparencia/logo", files={"arquivo": ("logo.png", png_bytes(margem=50), "image/png")})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["url"].startswith("/api/aparencia/logo?v=") and (d["largura"], d["altura"]) == (400, 200)  # borda cortada
    assert d["transparente"] is False
    assert cliente.get("/api/aparencia/logo").headers["content-type"] == "image/png"
    # arquivo que não é imagem / imagem toda transparente / grande demais
    assert cliente.post("/api/aparencia/logo", files={"arquivo": ("x.png", b"MZ\x00\x00", "image/png")}).status_code == 400
    assert cliente.post("/api/aparencia/logo", files={"arquivo": ("x.png", png_bytes(cor=(0, 0, 0, 0)), "image/png")}
                        ).status_code == 400
    assert cliente.post("/api/aparencia/logo", files={"arquivo": ("x.png", b"\x00" * (11 * 1024 * 1024), "image/png")}
                        ).status_code == 413
    assert cliente.delete("/api/aparencia/logo").json()["url"] is None
    assert cliente.get("/api/aparencia/logo/info").json()["url"] is None
    # a aparência guarda as escolhas da logo (desligada por padrão)
    ap = cliente.get("/api/aparencia").json()
    assert not (ap.get("logo") or {}).get("mostrar")
    ap["logo"] = {"mostrar": True, "largura_pct": 12, "posicao": "sup_esq", "opacidade_pct": 80}
    assert cliente.put("/api/aparencia", json=ap).json()["logo"]["posicao"] == "sup_esq"
