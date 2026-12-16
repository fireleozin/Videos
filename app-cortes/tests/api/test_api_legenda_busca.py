"""1.6.2: rota das frases da aba "Legenda" (E1) e "Buscar na fala" (R3)."""
from cortes_app import pipeline


def test_frases_da_legenda_e_troca_salva_no_plano(cliente, lote_sintetico):
    l = lote_sintetico(dur=6.0)
    corpo = {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 4.0}]}
    r = cliente.post(f"/api/lotes/{l.id}/legenda", json=corpo)
    assert r.status_code == 200, r.text
    ls = r.json()["linhas"]
    assert ls and all(x["video"] == "V1" and x["palavras"] for x in ls)
    assert "palavra0" in ls[0]["original"]
    alvo = ls[0]
    troca = {"id": "t1", "video": "V1", "inicio": alvo["inicio"], "fim": alvo["fim"], "texto": "frase nova certa",
             "original": alvo["original"], "versao": "ambas"}
    r2 = cliente.post(f"/api/lotes/{l.id}/legenda", json=dict(corpo, legenda_trocas=[troca]))
    l1 = next(x for x in r2.json()["linhas"] if x["troca"] == "t1")
    assert l1["texto"] == "frase nova certa" and [w["w"] for w in l1["novas"]] == ["frase", "nova", "certa"]
    # a troca é um campo do corte: o PUT do plano guarda (não destrutivo, sobrevive ao recálculo)
    p = cliente.get(f"/api/lotes/{l.id}").json()["plano"]
    p["cortes"][0]["legenda_trocas"] = [troca]
    assert cliente.put(f"/api/lotes/{l.id}/plano", json=p).status_code == 200
    assert pipeline.ler(l.id, "plano.json")["cortes"][0]["legenda_trocas"][0]["texto"] == "frase nova certa"


def test_frases_da_legenda_erros(cliente, lote_sintetico):
    l = lote_sintetico(dur=6.0)
    assert cliente.post(f"/api/lotes/{l.id}/legenda", json={"trechos": []}).status_code == 400
    assert cliente.post("/api/lotes/nao_existe/legenda", json={"trechos": [{"video": "V1"}]}).status_code == 404
    r = cliente.post(f"/api/lotes/{l.id}/legenda", json={"trechos": [{"video": "V9", "inicio": 0, "fim": 2}]})
    assert r.status_code == 200 and r.json()["linhas"] == [] and r.json()["sem_transcricao"]


def test_buscar_na_fala(cliente, lote_sintetico):
    l = lote_sintetico(n_videos=2, dur=6.0)
    r = cliente.get(f"/api/busca_fala?q=PALAVRA3&lote={l.id}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["total"] == 2 and {x["video"] for x in d["resultados"]} == {"V1", "V2"}
    x = d["resultados"][0]
    assert x["achado"].startswith("palavra3") and x["lote"] == l.id and x["frase_ini"] <= x["inicio"] < x["frase_fim"]
    assert x["cortes"] and x["cortes"][0]["id"] == "C1"                  # o momento já está no corte C1
    assert cliente.get(f"/api/busca_fala?q=palavr&lote={l.id}").json()["total"] == 24    # pela metade
    assert cliente.get("/api/busca_fala?q=palavra3").json()["total"] == 2                  # todos os lotes
    assert cliente.get(f"/api/busca_fala?q=a&lote={l.id}").status_code == 400
    assert cliente.get("/api/busca_fala?q=palavra&lote=nao_existe").status_code == 404
