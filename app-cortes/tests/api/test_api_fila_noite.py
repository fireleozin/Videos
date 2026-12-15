"""1.6.1 (L4): fila da noite pela API (criar lote "à noite", gerar à noite, lista, começar agora, tirar da fila)
e o estado do modo PC leve."""
from cortes_app import fila, pipeline


def _sem_processo(monkeypatch):
    chamadas = []
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a, **k: chamadas.append(a) or 777)
    return chamadas


def test_criar_lote_a_noite(cliente, video_sintetico, monkeypatch):
    chamadas = _sem_processo(monkeypatch)
    v = video_sintetico("deitado", dur=2.0)
    r = cliente.post("/api/lotes", json={"caminhos": [str(v)], "modo": "cortes", "quando": "noite"})
    assert r.status_code == 200, r.text
    lote = r.json()["id"]
    assert r.json()["noite"]["etapa"] == "analisar" and not chamadas          # não começou agora
    lst = cliente.get("/api/lotes").json()
    item = next(x for x in lst if x["id"] == lote)
    assert item["etapa"] == "agendado" and item["noite"]["hora"] == "01:00"
    f = cliente.get("/api/fila").json()
    assert [i["lote"] for i in f["itens"]] == [lote] and f["pc_leve"] is False
    assert cliente.post(f"/api/fila/{lote}/agora").status_code == 202
    assert chamadas == [("analisar", lote)]
    assert cliente.get("/api/fila").json()["itens"] == []
    assert cliente.post(f"/api/fila/{lote}/agora").status_code == 404


def test_gerar_a_noite_e_tirar(cliente, lote_sintetico, monkeypatch):
    chamadas = _sem_processo(monkeypatch)
    lt = lote_sintetico(nome="noite_render")
    plano = pipeline.ler(lt.id, "plano.json")
    if not plano:
        pipeline.gravar(lt.id, "plano.json", {"modo": "cortes", "cortes": [
            {"id": "C1", "aprovado": True, "trechos": [{"video": "V1", "inicio": 0.0, "fim": 2.0}]}]})
    pipeline.status(lt.id, "revisao", 0.0, "Esperando você")
    # as mesmas conferências do "Gerar": avisos (cortes longos, horários vazios) precisam ser confirmados
    conf = cliente.post(f"/api/fila/{lt.id}/conferir", json={"itens": ["C1"]}).json()
    assert not conf["bloqueios"] and any("1 minuto" in a for a in conf["avisos"])
    r = cliente.post(f"/api/lotes/{lt.id}/renderizar", json={"itens": ["C1"], "quando": "noite"})
    assert r.status_code == 409 and r.json()["detail"]["avisos"] == conf["avisos"] and not fila.tem_pendentes()
    r = cliente.post(f"/api/lotes/{lt.id}/renderizar", json={"itens": ["C1"], "quando": "noite",
                                                            "avisos_aceitos": conf["avisos"]})
    assert r.status_code == 202 and r.json()["noite"]["etapa"] == "renderizar"
    assert fila.item(lt.id)["conferencia"]["avisos_aceitos"] == conf["avisos"]
    assert not chamadas and pipeline.ler(lt.id, "status.json")["etapa"] == "revisao"
    assert fila.item(lt.id)["extra"] == ["C1"]
    d = cliente.get(f"/api/lotes/{lt.id}").json()
    assert d["noite"]["posicao"] == 1
    assert cliente.delete(f"/api/fila/{lt.id}").status_code == 200
    assert cliente.get(f"/api/lotes/{lt.id}").json()["noite"] is None
    assert cliente.delete(f"/api/fila/{lt.id}").status_code == 404
    # pela rota da fila, e "gerar agora" tira da fila (não gera duas vezes)
    assert cliente.post(f"/api/fila/{lt.id}", json={"etapa": "renderizar"}).status_code == 409   # sem confirmar
    assert cliente.post(f"/api/fila/{lt.id}", json={"etapa": "renderizar", "avisos_aceitos": conf["avisos"]}).status_code == 200
    assert cliente.post(f"/api/lotes/{lt.id}/renderizar", json={}).status_code == 202
    assert chamadas and not fila.tem_pendentes()


def test_validacoes(cliente, lote_sintetico, monkeypatch):
    _sem_processo(monkeypatch)
    lt = lote_sintetico(nome="noite_val")
    assert cliente.post("/api/fila/nao_existe", json={}).status_code == 404
    assert cliente.post(f"/api/fila/{lt.id}", json={"etapa": "apagar"}).status_code == 400
    pipeline.gravar(lt.id, "plano.json", {"modo": "cortes", "cortes": [{"id": "C1", "aprovado": False, "trechos": []}]})
    assert cliente.post(f"/api/fila/{lt.id}", json={"etapa": "renderizar"}).status_code == 400
    pipeline.status(lt.id, "renderizando", 0.2, "gerando")       # pid deste processo: vivo
    assert cliente.post(f"/api/fila/{lt.id}", json={"etapa": "analisar"}).status_code == 409


def test_config_pc_leve(cliente):
    cfg = cliente.get("/api/config").json()
    assert cfg["pc_leve"] is False and cfg["copia_leve"] is True and cfg["fila_noite_hora"] == "01:00"
    cfg2 = cliente.put("/api/config", json={"pc_leve": True, "fila_noite_hora": "02:30"}).json()
    assert cfg2["pc_leve"] is True
    f = cliente.get("/api/fila").json()
    assert f["pc_leve"] is True and f["hora"] == "02:30"


def test_bloqueio_nao_entra_na_fila(cliente, lote_sintetico, monkeypatch):
    _sem_processo(monkeypatch)
    lt = lote_sintetico(nome="noite_bloq")
    pipeline.gravar(lt.id, "plano.json", {"modo": "cortes", "cortes": [{"id": "C1", "aprovado": False, "trechos": []}]})
    assert cliente.post(f"/api/fila/{lt.id}/conferir", json={}).json()["bloqueios"]
    r = cliente.post(f"/api/lotes/{lt.id}/renderizar", json={"quando": "noite", "avisos_aceitos": []})
    assert r.status_code == 400 and not fila.tem_pendentes()


def test_a_noite_confere_de_novo(cliente, lote_sintetico, monkeypatch):
    """Os cortes mudaram depois de entrar na fila: bloqueio não gera e deixa aviso (sino e Hoje); aviso novo gera."""
    from datetime import datetime
    chamadas = _sem_processo(monkeypatch)
    lt = lote_sintetico(nome="noite_muda")
    conf = cliente.post(f"/api/fila/{lt.id}/conferir", json={}).json()
    assert cliente.post(f"/api/lotes/{lt.id}/renderizar", json={"quando": "noite", "avisos_aceitos": conf["avisos"]}).status_code == 202
    plano = pipeline.ler(lt.id, "plano.json")
    for c in plano["cortes"]:
        c["aprovado"] = False                   # tirou todos os cortes depois de pôr na fila
    pipeline.gravar(lt.id, "plano.json", plano)
    pipeline.status(lt.id, "revisao", 1.0, "x")
    assert fila.processar(datetime(2026, 12, 16, 1, 0)) is None and not chamadas
    f = cliente.get("/api/fila").json()
    assert f["itens"] == [] and f["avisos"][0]["lote"] == lt.id and "Nenhum corte" in f["avisos"][0]["texto"]
    ev = [e for e in pipeline.eventos() if e.get("lote") == lt.id and e.get("nivel") == "erro"]
    assert ev and "não gerou" in ev[0]["titulo"]
    assert cliente.delete(f"/api/fila/avisos/{lt.id}").status_code == 200
    assert cliente.get("/api/fila").json()["avisos"] == []
    # agora com um aviso novo (dois cortes no mesmo horário), sem bloqueio: gera e avisa no sino
    for c in plano["cortes"]:
        c["aprovado"] = True
    pipeline.gravar(lt.id, "plano.json", plano)
    assert cliente.post(f"/api/lotes/{lt.id}/renderizar",
                        json={"quando": "noite", "avisos_aceitos": cliente.post(f"/api/fila/{lt.id}/conferir", json={}).json()["avisos"]}).status_code == 202
    plano["cortes"][0]["horario"] = plano["cortes"][1]["horario"] = "18:00"
    pipeline.gravar(lt.id, "plano.json", plano)
    assert fila.processar(datetime(2026, 12, 16, 1, 0)) == lt.id and chamadas == [("renderizar", lt.id)]
    assert any("mudaram" in e["titulo"] for e in pipeline.eventos() if e.get("lote") == lt.id)
