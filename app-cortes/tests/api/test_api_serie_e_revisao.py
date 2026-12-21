"""1.4.0 (interface): listas de estilos para a tela, série do canal ("DIA N · META") com o faturamento do dia, os
canais nunca desfeitos pelo "Salvar configurações", o "Tirar bipe"/"Mostrar" da revisão e o texto do selo com {pct}."""
import datetime

from cortes_app import config, renderizar, servidor


def test_opcoes_de_aparencia_vem_do_motor(cliente):
    d = cliente.get("/api/aparencia/opcoes").json()
    assert d["estilos_legenda"] == list(config.ESTILOS_LEGENDA)
    assert d["estilos_gancho"] == list(config.ESTILOS_GANCHO)
    assert isinstance(d["gancho_padrao_canal"], dict)


def test_serie_salva_e_conta_o_dia(cliente):
    comeco = (datetime.date.today() - datetime.timedelta(days=9)).isoformat()
    r = cliente.put("/api/canais/danilo/serie", json={"ligado": "sim", "tipo": "dia", "comeco": comeco, "valor_total": "30000",
                                                      "texto": "DIA {n} · {pct}", "tipo_errado": 1})
    assert r.status_code == 200
    s = r.json()
    assert s["ligado"] is True and s["tipo"] == "dia" and s["n"] == 10 and s["valor_total"] == 30000
    assert cliente.get("/api/canais/danilo/serie").json()["comeco"] == comeco
    # valores ruins não quebram: tipo desconhecido fica como estava, data inválida vira vazia
    s = cliente.put("/api/canais/danilo/serie", json={"tipo": "xpto", "comeco": "ontem", "n": "abc"}).json()
    assert s["tipo"] == "dia" and s["comeco"] == "" and s["n"] >= 1
    assert cliente.put("/api/canais/nao_existe/serie", json={}).status_code == 404


def test_faturamento_soma_e_corrige_o_dia(cliente):
    cliente.put("/api/canais/danilo/serie", json={"ligado": True, "valor_total": 30000, "acumulado": 1000})
    s = cliente.post("/api/canais/danilo/faturamento", json={"valor": "380,50", "data": "2026-12-14"}).json()
    assert s["acumulado"] == 1380.5 and s["dias"]["2026-12-14"] == 380.5
    # gravar de novo no mesmo dia corrige (soma só a diferença)
    s = cliente.post("/api/canais/danilo/faturamento", json={"valor": 400, "data": "2026-12-14"}).json()
    assert s["acumulado"] == 1400
    assert cliente.post("/api/canais/danilo/faturamento", json={"valor": -5}).status_code == 400
    assert cliente.post("/api/canais/danilo/faturamento", json={"valor": 10, "data": "14/12"}).status_code == 400


def test_salvar_configuracoes_nao_desfaz_a_serie(cliente):
    cliente.put("/api/canais/danilo/serie", json={"ligado": True, "texto": "EP {n}", "tipo": "episodio"})
    velha = cliente.get("/api/config").json()
    velha["canais"] = [{"id": "danilo", "nome": "Danilo"}]           # cópia antiga que a tela tinha
    velha["hashtags"] = "#novas"
    assert cliente.put("/api/config", json=velha).status_code == 200
    cfg = config.carregar()
    assert cfg["hashtags"] == "#novas"
    assert cfg["canais"][0]["selo_serie"]["texto"] == "EP {n}"


def test_texto_do_selo_com_porcentagem():
    cfg = dict(config.PADRAO, canais=[{"id": "danilo", "nome": "D", "selo_serie": {
        "ligado": True, "texto": "META {pct} · R$ {acumulado}", "acumulado": 8400, "valor_total": 30000}}])
    assert renderizar.texto_serie(cfg, "danilo") == "META 28% · R$ 8.400"


def test_ocultar_liberado_sai_da_lista():
    c = {"ocultar": [{"video": "V1", "inicio": 10.0, "fim": 11.0, "acao": "bipar", "motivo": "endereço", "texto": "Rua X"},
                     {"video": "V1", "inicio": 20.0, "fim": 20.4, "acao": "mascarar", "motivo": "baixa_confianca", "texto": "Comfortt"}],
         "ocultar_liberado": [{"video": "V1", "inicio": 10.2, "acao": "bipar"}, "lixo", {"video": "V2", "inicio": 20.0, "acao": "mascarar"}]}
    servidor._aplicar_liberados(c)
    assert [x["texto"] for x in c["ocultar"]] == ["Comfortt"]


def test_fontes_so_da_lista(cliente):
    r = cliente.get("/api/fontes/Anton-Regular.ttf")
    assert r.status_code == 200 and r.headers["content-type"] == "font/ttf" and "max-age" in r.headers["cache-control"]
    assert len(r.content) > 1000
    for ruim in ("LICENCA-Anton-OFL.txt", "..%2Fconfig.py", "%2E%2E%2Fservidor.py", "nao_existe.ttf", "Anton-Regular.TTF.exe"):
        assert cliente.get(f"/api/fontes/{ruim}").status_code == 404
    assert cliente.get("/api/fontes/../cortes_app/servidor.py").status_code == 404


def test_hashtags_por_canal(cliente):
    cliente.post("/api/canais", json={"nome": "Cortes Alanzoka"})
    # a lista antiga (global) foi gravada só no canal padrão na migração da 1.7.2
    antiga = next(c for c in config.carregar()["canais"] if c["id"] == "danilo")["hashtags"]
    assert antiga.startswith("#motoristadeaplicativo") and config.carregar()["hashtags"] == ""
    assert cliente.get("/api/canais/danilo/hashtags").json()["hashtags"] == antiga
    assert cliente.get("/api/canais/cortes_alanzoka/hashtags").json()["hashtags"] == ""
    # salvar o outro canal não tira as do padrão; "#" automático, sem espaço, sem repetir
    r = cliente.put("/api/canais/cortes_alanzoka/hashtags", json={"hashtags": "games, #Alan zoka games #fyp!"})
    assert r.status_code == 200 and r.json()["hashtags"] == "#games #Alan #zoka #fyp"
    assert cliente.get("/api/canais/danilo/hashtags").json()["hashtags"] == antiga.strip()
    assert cliente.put("/api/canais/danilo/hashtags", json={"hashtags": "#uber #99"}).json()["hashtags"] == "#uber #99"
    assert cliente.get("/api/canais/cortes_alanzoka/hashtags").json()["hashtags"] == "#games #Alan #zoka #fyp"
    assert cliente.put("/api/canais/nao_existe/hashtags", json={"hashtags": "#a"}).status_code == 404


def test_lote_mostra_serie_pendente_e_atualiza_selo(cliente, lote_sintetico):
    from cortes_app import pipeline
    lote = lote_sintetico()
    cliente.put("/api/canais/danilo/serie", json={"ligado": True, "tipo": "dia", "valor_total": 30000})
    dados = pipeline.ler(lote.id, "lote.json")
    dados["serie_faturamento_pendente"] = {"data": "2026-12-13", "canal": "danilo", "pergunta": "Quanto o Danilo fez em 13/12?"}
    dados["selo_serie"] = {"texto": "DIA 12", "data": "2026-12-13", "fixado_em": 1}
    pipeline.gravar(lote.id, "lote.json", dados)
    d = cliente.get(f"/api/lotes/{lote.id}").json()
    # 1.7.3: a pergunta do lote antigo é refeita com a pergunta do desafio (sem "o Danilo")
    assert d["serie_faturamento_pendente"]["pergunta"] == "Quanto você fez em 13/12?" and d["selo_serie"]["texto"] == "DIA 12"
    assert cliente.delete(f"/api/lotes/{lote.id}/selo_serie").status_code == 200
    assert cliente.get(f"/api/lotes/{lote.id}").json()["selo_serie"] is None


def test_faturamento_salvo_tira_a_pergunta_dos_lotes(cliente, lote_sintetico):
    from cortes_app import pipeline
    cliente.put("/api/canais/danilo/serie", json={"ligado": True, "tipo": "dia", "valor_total": 30000, "comeco": "2026-12-01"})
    a = lote_sintetico(nome="la")
    b = lote_sintetico(nome="lb")
    for lote, data in ((a.id, "2026-12-13"), (b.id, "2026-12-12")):
        dados = pipeline.ler(lote, "lote.json")
        dados["dia"] = data                       # dia da gravação do lote
        dados["serie_faturamento_pendente"] = {"data": data, "canal": "danilo", "pergunta": "Quanto o Danilo fez?"}
        pipeline.gravar(lote, "lote.json", dados)
    assert cliente.post("/api/canais/danilo/faturamento", json={"valor": 300, "data": "2026-12-13"}).status_code == 200
    # o lote daquele dia para de perguntar já (sem recarregar nem gerar); o de outro dia continua perguntando
    assert cliente.get(f"/api/lotes/{a.id}").json()["serie_faturamento_pendente"] is None
    assert cliente.get(f"/api/lotes/{b.id}").json()["serie_faturamento_pendente"]["data"] == "2026-12-12"
