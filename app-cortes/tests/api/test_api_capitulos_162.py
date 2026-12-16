"""1.6.2 (R2): capítulos do YouTube pela API (ver, renomear, tirar, devolver, desligar) e a descrição final."""
from cortes_app import pipeline


def _lote(lote_sintetico, pronto=False, destino=None):
    lt = lote_sintetico(nome="ed_caps", modo="edicao", dur=30.0)
    trechos = [{"video": "V1", "inicio": i * 3.0, "fim": i * 3.0 + 3.0, "capitulo": c}
               for i, c in enumerate(["A meta do dia", "A meta do dia", "Corrida pro aeroporto", "Corrida pro aeroporto",
                                      "Parada no posto", "Fechamento"])]
    ed = {"id": "E1", "titulo": "T", "titulos": ["T"], "descricao": "Vlog do dia", "formato": "horizontal",
          "legendas": True, "tirar_pausas": True, "modo": "auto", "trechos": trechos, "duracao": 18.0,
          "duracao_estimada": 360.0}
    if pronto:
        ed.update(inicios_trechos=[0, 60, 120, 180, 240, 300], duracao_final=360.0, descricao_final="velha")
    if destino:
        ed.update(destino=destino, versao_curta={"removidos": []})
    pipeline.gravar(lt.id, "plano.json", {"modo": "edicao", "edicao": ed})
    return lt


def test_ver_e_ajustar_capitulos(cliente, lote_sintetico):
    lt = _lote(lote_sintetico, pronto=True)
    url = f"/api/lotes/{lt.id}/capitulos"
    d = cliente.get(url).json()
    assert d["real"] and [c["titulo"] for c in d["validos"]] == ["A meta do dia", "Corrida pro aeroporto",
                                                                 "Parada no posto", "Fechamento"]
    assert [c["t"] for c in d["validos"]] == [0, 120, 240, 300]
    d = cliente.put(url, json={"renomear": {"chave": "Parada no posto", "titulo": "Posto e lanche"}}).json()
    assert d["validos"][2]["titulo"] == "Posto e lanche"
    final = pipeline.ler(lt.id, "plano.json")["edicao"]["descricao_final"]
    assert final.startswith("Vlog do dia\n\n0:00 A meta do dia") and "4:00 Posto e lanche" in final
    d = cliente.put(url, json={"remover": "Corrida pro aeroporto"}).json()
    assert [c["titulo"] for c in d["validos"]] == ["A meta do dia", "Posto e lanche", "Fechamento"]
    d = cliente.put(url, json={"remover": "Fechamento"}).json()
    assert d["validos"] == [] and d["aviso"]                               # só 2: fica sem capítulos
    assert "0:00" not in pipeline.ler(lt.id, "plano.json")["edicao"]["descricao_final"]
    d = cliente.put(url, json={"devolver": "Fechamento"}).json()
    assert len(d["validos"]) == 3
    d = cliente.put(url, json={"ligado": False}).json()
    assert not d["ligado"] and d["validos"] == []
    d = cliente.put(url, json={"ligado": True, "restaurar": True}).json()
    assert len(d["validos"]) == 4
    assert cliente.put(url, json={"remover": "Não existe"}).status_code == 404
    assert cliente.put(url, json={"ligado": "sim"}).status_code == 400
    assert cliente.put(url, json={"renomear": "x"}).status_code == 400


def test_curto_nao_tem_capitulos_e_cortes_400(cliente, lote_sintetico):
    lt = _lote(lote_sintetico, destino="curto")
    d = cliente.get(f"/api/lotes/{lt.id}/capitulos").json()
    assert d["sem_capitulos_no_destino"] and d["destino"] == "curto"
    lt2 = lote_sintetico(nome="cortes_caps", modo="cortes", dur=10.0)
    pipeline.gravar(lt2.id, "plano.json", {"modo": "cortes", "cortes": []})
    assert cliente.get(f"/api/lotes/{lt2.id}/capitulos").status_code == 400
    assert cliente.get("/api/lotes/nao_existe/capitulos").status_code == 404


def test_previsao_da_fila_vazia(cliente):
    d = cliente.get("/api/fila/previsao").json()
    assert d["termina"] is None and d["cabe"]


def test_lote_mostra_hdr_falso_no_sdr(cliente, lote_sintetico):
    lt = _lote(lote_sintetico)
    vids = cliente.get(f"/api/lotes/{lt.id}").json()["videos"]
    assert vids and vids[0]["hdr"] is False
