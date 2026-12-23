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
    assert i["download:a1"]["some_em_dias"] == 3 and i["download:a1"]["ver"] == "audio" and i["download:v1"]["ver"] == "video"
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
    arq = config.DADOS / "guardados.json"
    for estrago in ("{estragado", "", "null", "{}"):                          # queda de energia: vale a cópia de antes
        arq.write_text(estrago, encoding="utf-8")
        limpeza.executar(cfg=cfg)
        assert a.exists() and _itens(bib)["download:a1"]["guardado"] is True
    c = _baixar("c1", velho=True)
    arq.with_suffix(".bak").write_text("x", encoding="utf-8")
    limpeza.executar(cfg=cfg)
    assert a.exists() and c.exists()                                          # nenhuma das duas: na dúvida, não apaga nada
    r = bib.get("/api/acervo").json()
    assert "guardou" in r["falhas"][0] and len(r["itens"]) == 2               # e a aba continua mostrando tudo
    acervo.guardar("download:a1", True)                                       # Guardar conserta a lista
    limpeza.executar(cfg=cfg)
    assert a.exists() and not c.exists()


def test_guardar_no_meio_da_limpeza_vale(bib, monkeypatch):
    a = _baixar("a1", velho=True)
    original = limpeza._apagar_solto

    def no_meio(p, did, simular):
        acervo.guardar("download:a1", True)                                   # a pessoa clica com a limpeza já rodando
        return original(p, did, simular)
    monkeypatch.setattr(limpeza, "_apagar_solto", no_meio)
    limpeza.executar(cfg=dict(config.carregar(), limpeza_ativa=True))
    assert a.exists()


def test_audio_que_veio_com_o_video_e_narracao_de_um_lote(bib):
    _baixar("p1", 300)
    narr = config.DADOS / "downloads" / "p1" / "narracao.m4a"
    narr.write_bytes(b"x" * 50)
    servidor._dl_estado["p1"]["audios"] = [str(narr)]
    _lote("2026-12-20_100000", "revisao", opcoes={"narracao": str(narr)})
    i = _itens(bib)["download:p1"]
    assert i["tamanho"] == 350 and i["n"] == 2 and i["usado_em"] and i["some_em_dias"] is None
    assert bib.post("/api/acervo/apagar", json={"id": "download:p1"}).status_code == 409 and narr.exists()


def test_o_prazo_mostrado_e_o_da_limpeza(bib):
    """Lote já gerado: os originais saem limpeza_dias depois. A aba dizia só "Usado em 1 lote", como se estivesse protegido."""
    import time
    v = _baixar("v1")
    _lote("2026-12-20_100000", "pronto", videos=[{"id": "V1", "caminho": str(v)}])
    st = config.LOTES / "2026-12-20_100000" / "status.json"
    d, cfg = json.loads(st.read_text(encoding="utf-8")), dict(config.carregar(), limpeza_ativa=True)
    for passou, some, fica in ((0, 3, True), (2.5, 0, True), (3.1, 0, False)):
        st.write_text(json.dumps(dict(d, atualizado=time.time() - passou * 86400)), encoding="utf-8")
        i = _itens(bib)["download:v1"]
        assert i["some_em_dias"] == some and i["usado_em"][0]["livre"] is True
        limpeza.executar(cfg=cfg)
        assert v.exists() is fica


def test_previa_gerando_ou_lote_ilegivel_impedem(bib, monkeypatch):
    v = _baixar("v1")
    lid = "2026-12-20_100000"
    _lote(lid, "pronto", videos=[{"id": "V1", "caminho": str(v)}])
    pipeline.gravar(lid, "plano.json", {"modo": "cortes", "cortes": [{"id": "C1", "previa_estado": "gerando"}]})
    assert bib.post("/api/acervo/apagar", json={"id": "download:v1"}).status_code == 409
    pipeline.gravar(lid, "plano.json", {"modo": "cortes", "cortes": []})
    acervo._textos.clear()
    monkeypatch.setattr(acervo, "_ler_textos", lambda arq: (_ for _ in ()).throw(PermissionError()))
    r = bib.post("/api/acervo/apagar", json={"id": "download:v1"})
    assert r.status_code == 409 and "conferir" in json.dumps(r.json(), ensure_ascii=False) and v.exists()
    monkeypatch.undo()


def test_lote_estragado_ainda_diz_o_que_usa(bib):
    v = _baixar("v1")
    _lote("2026-12-20_100000", "revisao")
    (config.LOTES / "2026-12-20_100000" / "lote.json").write_text('{"videos": [{"caminho": ' + json.dumps(str(v)) + '}, {', encoding="utf-8")
    assert _itens(bib)["download:v1"]["usado_em"]


def test_arquivo_preso_nao_some_da_lista_nem_diz_que_liberou(bib, monkeypatch):
    from cortes_app import voz_clone
    pasta = voz_clone._perfis() / "abcdef123456"
    pasta.mkdir(parents=True)
    (pasta / "referencia.wav").write_bytes(b"x" * 10)
    (pasta / "perfil.json").write_text(json.dumps({"id": "abcdef123456", "nome": "Minha", "criado": 1.0, "duracao": 9}), encoding="utf-8")
    _baixar("v1")
    chamou = []
    monkeypatch.setattr(voz_clone, "apagar_perfil", lambda pid: chamou.append(pid))
    monkeypatch.setattr(acervo, "_solto", lambda p: False)
    monkeypatch.setattr(acervo.time, "sleep", lambda s: None)
    for k in ("voz:abcdef123456", "download:v1"):
        assert bib.post("/api/acervo/apagar", json={"id": k}).status_code == 409
        assert k in _itens(bib)
    assert not chamou


def test_varios_arquivos_com_o_primeiro_apagado_continuam_na_lista(bib):
    a = _baixar("v1")
    b = a.with_name("b.mp4")
    b.write_bytes(b"x" * 70)
    servidor._dl_estado["v1"]["arquivos"] = [str(a), str(b)]
    a.unlink()
    assert _itens(bib)["download:v1"]["tamanho"] == 70 and acervo.caminho("download:v1") == b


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


def test_limpeza_nao_apaga_no_escuro(bib, monkeypatch):
    v = _baixar("v1", velho=True)
    lid = "2026-12-20_100000"
    _lote(lid, "revisao", videos=[{"id": "V1", "caminho": str(v)}])
    cfg = dict(config.carregar(), limpeza_ativa=True)
    lj = config.LOTES / lid / "lote.json"
    inteiro = lj.read_text(encoding="utf-8")
    for estrago in ('{"id": "x", "vid', inteiro[:-3]):            # cortado antes e depois dos caminhos
        lj.write_text(estrago, encoding="utf-8")
        limpeza.executar(cfg=cfg)
        assert v.exists()
        assert bib.post("/api/acervo/apagar", json={"id": "download:v1"}).status_code == 409 and v.exists()


def test_download_com_uma_parte_em_uso_fica_inteiro(bib):
    v = _baixar("p1", velho=True)
    narr = v.with_name("n.m4a")
    narr.write_bytes(b"x")
    servidor._dl_estado["p1"]["audios"] = [str(narr)]
    _lote("2026-01-01_100000", "pronto", videos=[{"id": "V1", "caminho": str(v)}])
    st = config.LOTES / "2026-01-01_100000" / "status.json"
    st.write_text(json.dumps(dict(json.loads(st.read_text(encoding="utf-8")), atualizado=1e9)), encoding="utf-8")
    _lote("2026-12-20_100000", "revisao", opcoes={"narracao": str(narr)})
    limpeza.executar(cfg=dict(config.carregar(), limpeza_ativa=True))
    assert v.exists() and narr.exists() and _itens(bib)["download:p1"]["some_em_dias"] is None


def test_excluir_a_fala_na_propria_tela_de_voz(bib):
    """1.8.1 (pedido da dona): a fala que não agradou sai dali mesmo, com a regra da Biblioteca."""
    from cortes_app import voz_clone
    pasta = config.DADOS / "downloads" / "Voz clonada"
    pasta.mkdir(parents=True, exist_ok=True)
    base = {"perfil": "p", "perfil_nome": "Voz", "texto": "oi", "motor": "chatterbox", "criado": 1.0}
    try:
        for tid, estado in (("t1", "pronto"), ("t2", "gerando"), ("t3", "erro"), ("t4", "pronto")):
            arq = pasta / f"{tid}.wav"
            if estado == "pronto":
                arq.write_bytes(b"x" * 9)
                voz_clone._anotar({"acao": "gerado", "arquivo": str(arq), "nome": "Voz", "texto": "oi", "duracao": 1})
            voz_clone._tarefas[tid] = {**base, "id": tid, "estado": estado, "arquivo": str(arq) if estado == "pronto" else None}
        assert voz_clone.excluir_tarefa("t1") == {"ok": True} and not (pasta / "t1.wav").exists()
        with pytest.raises(voz_clone.ErroVoz):
            voz_clone.excluir_tarefa("t2")
        voz_clone.excluir_tarefa("t3")
        (pasta / "t4.wav").unlink()                      # apagada por fora: some da lista sozinha
        assert [t["id"] for t in voz_clone.tarefas()] == ["t2"]
        with pytest.raises(voz_clone.ErroVoz):
            voz_clone.excluir_tarefa("t1")
    finally:
        for tid in ("t1", "t2", "t3", "t4"):
            voz_clone._tarefas.pop(tid, None)


def test_fala_continua_na_lista_depois_de_fechar_o_app(bib):
    """1.8.1: "onde foi parar a voz que gerei?": a lista só valia enquanto o app estava aberto."""
    from cortes_app import voz_clone
    pasta = config.DADOS / "downloads" / "Voz clonada"
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / "de antes.m4a"
    arq.write_bytes(b"x" * 9)
    for _ in range(2):                                   # regravada no mesmo arquivo: uma linha só
        voz_clone._anotar({"acao": "gerado", "arquivo": str(arq), "nome": "Leo", "perfil": "p1", "provedor": "elevenlabs", "motor": "elevenlabs",
                           "via": "chave", "texto": "Salve", "duracao": 6.0})
    voz_clone._anotar({"acao": "gerado", "arquivo": str(pasta / "apagada.m4a"), "nome": "Leo", "texto": "x"})
    lista = voz_clone.tarefas()
    assert [(t["texto"], t["estado"], t["perfil_nome"]) for t in lista] == [("Salve", "pronto", "Leo")]
    assert voz_clone.excluir_tarefa(lista[0]["id"]) == {"ok": True}
    assert not arq.exists() and voz_clone.tarefas() == []
