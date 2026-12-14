"""Rotas do Estúdio (vídeos de uma pasta do PC + miniaturas, com nomes da GoPro e pasta com espaço/acento) e da
previsão do tempo (sem cidade, sem internet = 503 amigável, com previsão, busca de cidades)."""
from urllib.parse import quote

import pytest

from cortes_app import clima
from dados_clima import resposta_real


@pytest.fixture
def pasta_vids(video_sintetico, tmp_path):
    pasta = tmp_path / "Vídeos do motorista ção" / "dia 1"
    for nome in ("GH010581.MP4", "GH010580.MP4", "Vlog 10 - carro.mp4", "Vlog 9 - casa.mp4"):
        video_sintetico("deitado", nome=nome, pasta=pasta, dur=2.0)
    (pasta / "notas.txt").write_text("x")
    (pasta / "GH010582.parcial.mp4").write_bytes(b"x")
    (pasta / "._GH010583.MP4").write_bytes(b"x")
    return pasta


@pytest.mark.midia
def test_pasta_videos_ordem_natural(cliente, pasta_vids):
    r = cliente.get("/api/pasta_videos", params={"caminho": str(pasta_vids)})
    assert r.status_code == 200, r.text
    itens = r.json()
    assert [i["nome"] for i in itens] == ["GH010580.MP4", "GH010581.MP4", "Vlog 9 - casa.mp4", "Vlog 10 - carro.mp4"]
    assert all(1.5 <= i["duracao"] <= 2.5 and i["tamanho"] > 0 for i in itens)
    r = cliente.get("/api/pasta_videos", params={"caminho": str(pasta_vids / "GH010581.MP4")})
    assert r.status_code == 200 and len(r.json()) == 1
    r = cliente.get("/api/pasta_videos", params={"caminho": f'"{pasta_vids}"'})
    assert r.status_code == 200 and len(r.json()) == 4, "caminho colado com aspas (Copiar como caminho do Windows)"


@pytest.mark.parametrize("caminho", ["relativo/pasta", "", "NAO_EXISTE"])
def test_pasta_videos_erros(cliente, tmp_path, caminho):
    if caminho == "NAO_EXISTE":
        caminho = str(tmp_path / "nao_existe")
    r = cliente.get("/api/pasta_videos", params={"caminho": caminho})
    assert r.status_code == 400 and r.json()["detail"]


def test_pasta_videos_arquivo_que_nao_e_video(cliente, tmp_path):
    (tmp_path / "notas.txt").write_text("x")
    r = cliente.get("/api/pasta_videos", params={"caminho": str(tmp_path / "notas.txt")})
    assert r.status_code == 400 and "não é um vídeo" in r.json()["detail"]


@pytest.mark.midia
def test_miniatura_e_cache(cliente, pasta_vids, app_isolado):
    url = cliente.get("/api/pasta_videos", params={"caminho": str(pasta_vids)}).json()[0]["miniatura_url"]
    r = cliente.get(url)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content[:3] == b"\xff\xd8\xff"
    cache = list((app_isolado.cache / "miniaturas").iterdir())
    assert len(cache) == 1 and cache[0].suffix == ".jpg"
    assert cliente.get(url).status_code == 200
    for cam in [pasta_vids / "notas.txt", pasta_vids / "GH010582.parcial.mp4", "x.mp4", pasta_vids / "nada.mp4"]:
        assert cliente.get("/api/miniatura_video", params={"caminho": str(cam)}).status_code == 404


@pytest.mark.midia
def test_mp4_estragado(cliente, tmp_path, app_isolado):
    (tmp_path / "v2").mkdir()
    (tmp_path / "v2" / "quebrado.mp4").write_bytes(b"lixo" * 100)
    j = cliente.get("/api/pasta_videos", params={"caminho": str(tmp_path / "v2")}).json()
    assert j[0]["duracao"] is None
    assert cliente.get(j[0]["miniatura_url"]).status_code == 404
    assert not list((app_isolado.cache / "miniaturas").glob("*parcial*"))


def test_miniatura_caminho_codificado(cliente, tmp_path):
    assert cliente.get(f"/api/miniatura_video?caminho={quote('../../etc/passwd', safe='')}").status_code == 404


# ---------------------------------------------------------------- clima
@pytest.fixture
def com_cidade(monkeypatch, app_isolado):
    from cortes_app import config
    cfg = {"cidade_clima": None}
    orig = config.carregar
    monkeypatch.setattr(config, "carregar", lambda: dict(orig(), **cfg))
    return cfg


def test_clima_sem_cidade(cliente, com_cidade):
    x = cliente.get("/api/clima")
    assert x.status_code == 200 and x.json()["cidade"] is None and x.json()["timezone"] == "America/Sao_Paulo"


def test_clima_sem_internet_e_com_previsao(cliente, com_cidade, monkeypatch, rede_falsa):
    com_cidade["cidade_clima"] = {"nome": "Cidade Teste", "admin1": "Estado", "latitude": -7.23,
                                  "longitude": -35.88, "timezone": "America/Fortaleza"}
    rede_falsa.modo = "sem_rede"
    monkeypatch.setattr(clima.previsao, "__defaults__", (rede_falsa, None))
    x = cliente.get("/api/clima")
    assert x.status_code == 503 and "Sem internet" in x.json()["detail"]
    clima._ultima_falha.clear()
    from datetime import datetime, timedelta, timezone
    hoje = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%d")
    rede_falsa.modo, rede_falsa.respostas = "ok", {"forecast": resposta_real(hoje)}
    x = cliente.get("/api/clima")
    assert x.status_code == 200 and x.json()["cidade"]["nome"] == "Cidade Teste" and len(x.json()["dias"]) >= 1


def test_clima_cidades(cliente, monkeypatch, rede_falsa):
    rede_falsa.modo = "sem_rede"
    monkeypatch.setattr(clima.buscar_cidades, "__defaults__", (rede_falsa,))
    assert cliente.get("/api/clima/cidades?q=Recife").status_code == 503
    clima._cidades_falha[0] = 0.0
    rede_falsa.modo = "ok"
    rede_falsa.respostas = {"geocoding": {"results": [{"name": "Campinas", "latitude": -22.9, "longitude": -47.06,
                                                        "country_code": "BR", "admin1": "São Paulo",
                                                        "timezone": "America/Sao_Paulo"}]}}
    x = cliente.get("/api/clima/cidades?q=Campinas")
    assert x.status_code == 200 and x.json()[0]["nome"] == "Campinas"
