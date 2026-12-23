"""1.8.0: aba Biblioteca. A lista junta os tipos, diz quem usa e quando some; apagar nunca leva o que um lote ainda precisa."""
import json
import os

import pytest

from cortes_app import acervo, config, limpeza, pipeline, servidor


def _baixar(did, tam=100, pasta="", audio=False, velho=False, nome=None):
    base = config.DADOS / "downloads" / did if not pasta else pasta
    base.mkdir(parents=True, exist_ok=True)
    (config.DADOS / "downloads" / did).mkdir(parents=True, exist_ok=True)
    arq = base / (nome or (f"{did}.mp3" if audio else f"{did}.mp4"))
    arq.write_bytes(b"x" * tam)
    if velho:
        os.utime(arq, (1e9, 1e9))
        os.utime(base, (1e9, 1e9))
    servidor._dl_estado[did] = {"id": did, "url": "https://x", "pasta": str(pasta or ""), "titulo": f"Título {did}", "estado": "pronto",
                                "arquivo": str(arq), "arquivos": [str(arq)], "criado": 1.0, "audio": audio, "plataforma": "youtube"}
    return arq


def _lote(lid, etapa, **dados):
    (config.LOTES / lid).mkdir(parents=True)
    (config.LOTES / lid / "lote.json").write_text(json.dumps({"id": lid, "nome": f"Lote {lid}", "modo": "cortes", **dados}), encoding="utf-8")
    pipeline.status(lid, etapa, 1.0, "x")


@pytest.fixture
def bib(app_isolado, cliente, monkeypatch):
    servidor._dl_estado.clear()
    acervo._textos.clear()
    acervo._ocupado.update(t=0.0, r=None)
    monkeypatch.setattr(servidor, "_DL_ARQ", config.DADOS / "downloads" / "downloads.json")
    (config.DADOS / "downloads").mkdir(parents=True, exist_ok=True)
    yield cliente
    servidor._dl_estado.clear()


def _itens(c):
    r = c.get("/api/acervo").json()
    assert r["falhas"] == []
    return {i["id"]: i for i in r["itens"]}


def test_lista_o_maior_primeiro_com_uso_e_prazo(bib, tmp_path):
    v = _baixar("v1", 300)
    _baixar("a1", 900, audio=True)
    _baixar("p1", 50, pasta=tmp_path / "minha")
    _lote("2026-12-20_100000", "revisao", videos=[{"id": "V1", "caminho": str(v)}])
    r = bib.get("/api/acervo").json()
    assert [i["id"] for i in r["itens"]][:3] == ["download:a1", "download:v1", "download:p1"]
    i = {x["id"]: x for x in r["itens"]}
    assert i["download:v1"]["usado_em"][0]["nome"] == "Lote 2026-12-20_100000" and i["download:v1"]["some_em_dias"] is None
    assert i["download:a1"]["some_em_dias"] in (2, 3) and i["download:a1"]["ver"] == "audio" and i["download:v1"]["ver"] == "video"
    assert i["download:p1"]["acao"] == "tirar" and i["download:p1"]["some_em_dias"] is None and i["download:p1"]["guardado"] is None


def test_apagar_respeita_lote_e_pasta_da_pessoa(bib, tmp_path):
    v, livre, dela = _baixar("v1"), _baixar("v2"), _baixar("p1", pasta=tmp_path / "minha")
    _lote("2026-12-20_100000", "revisao", videos=[{"id": "V1", "caminho": str(v)}])
    r = bib.post("/api/acervo/apagar", json={"id": "download:v1"})
    assert r.status_code == 409 and "Lote 2026-12-20_100000" in json.dumps(r.json(), ensure_ascii=False) and v.exists()
    r = bib.post("/api/acervo/apagar", json={"id": "download:v2"}).json()
    assert r["liberado"] == 100 and not livre.exists()
    r = bib.post("/api/acervo/apagar", json={"id": "download:p1"}).json()
    assert r["liberado"] == 0 and dela.exists()                               # na pasta da pessoa: só sai da lista
    assert set(_itens(bib)) == {"download:v1"}
    pipeline.status("2026-12-20_100000", "pronto", 1.0, "x")                  # lote já gerado: pode
    assert bib.post("/api/acervo/apagar", json={"id": "download:v1"}).status_code == 200 and not v.exists()
    assert bib.post("/api/acervo/apagar", json={"id": "download:v1"}).status_code == 404


def test_guardar_vence_a_limpeza(bib):
    a, b = _baixar("a1", velho=True), _baixar("b1", velho=True)
    assert bib.post("/api/acervo/guardar", json={"id": "download:a1", "guardado": True}).status_code == 200
    i = _itens(bib)
    assert i["download:a1"]["guardado"] is True and i["download:a1"]["some_em_dias"] is None and i["download:b1"]["some_em_dias"] == 0
    cfg = dict(config.carregar(), limpeza_ativa=True)
    limpeza.executar(cfg=cfg)
    assert a.exists() and not b.exists()
    (config.DADOS / "guardados.json").write_text("{estragado", encoding="utf-8")
    c = _baixar("c1", velho=True)
    limpeza.executar(cfg=cfg)
    assert a.exists() and c.exists()                                          # lista ilegível: na dúvida, não apaga nada


def test_guardado_que_um_lote_vencido_usou_fica(bib):
    a = _baixar("a1", velho=True)
    _lote("2026-01-01_100000", "pronto", videos=[{"id": "V1", "caminho": str(a)}])
    st = config.LOTES / "2026-01-01_100000" / "status.json"
    d = json.loads(st.read_text(encoding="utf-8"))
    d["atualizado"] = 1e9
    st.write_text(json.dumps(d), encoding="utf-8")
    acervo.guardar("download:a1", True)
    limpeza.executar(cfg=dict(config.carregar(), limpeza_ativa=True))
    assert a.exists()


def test_arquivo_em_pedacos_e_so_por_chave(bib):
    _baixar("a1", audio=True)
    r = bib.get("/api/acervo/arquivo", params={"id": "download:a1"}, headers={"Range": "bytes=0-9"})
    assert r.status_code == 206 and r.headers["content-type"] == "audio/mpeg"
    for ruim in ("download:../x", "extraido:../../config.json", "extraido:a/b.mp3", "meme:..", "voz:..", "fala:x", "C:\\x", "", "nada"):
        assert bib.get("/api/acervo/arquivo", params={"id": ruim}).status_code == 404, ruim
        assert bib.post("/api/acervo/apagar", json={"id": ruim}).status_code == 404, ruim


def test_musicas_e_falas_entram_e_saem(bib):
    from cortes_app import musica_yt, voz_clone
    ext = musica_yt.pasta("audios") / "corte_1.mp3"
    ext.write_bytes(b"x" * 10)
    fala = config.DADOS / "downloads" / "Voz clonada" / "oi.wav"
    fala.parent.mkdir(parents=True)
    fala.write_bytes(b"x" * 20)
    voz_clone._anotar({"acao": "gerado", "arquivo": str(fala), "nome": "Minha voz", "texto": "Fala galera", "duracao": 2})
    i = _itens(bib)
    f = next(x for x in i.values() if x["id"].startswith("fala:"))
    assert f["nome"] == "Fala galera" and f["some_em_dias"] is None and i["extraido:corte_1.mp3"]["ver"] == "audio"
    for k in (f["id"], "extraido:corte_1.mp3"):
        assert bib.post("/api/acervo/apagar", json={"id": k}).status_code == 200
    assert not fala.exists() and not ext.exists()


def test_um_tipo_quebrado_nao_esconde_os_outros(bib, monkeypatch):
    _baixar("v1")
    monkeypatch.setattr(acervo, "_memes", lambda: 1 / 0)
    r = bib.get("/api/acervo").json()
    assert r["falhas"] == ["memes"] and any(i["id"] == "download:v1" for i in r["itens"])


def test_o_que_mais_ocupa(bib):
    _baixar("v1", 5000)
    r = bib.get("/api/acervo/ocupacao").json()
    assert r["partes"][0]["tamanho"] >= 5000 and sum(p["tamanho"] for p in r["partes"]) == r["total"]
