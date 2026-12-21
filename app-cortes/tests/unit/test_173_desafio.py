"""1.7.3 — Desafio do canal (cortes_app/desafio.py): migração do selo_serie/meta antigo com o MESMO selo (ouro),
espelho para PCs na 1.7.2, marcadores novos e antigos, corte por palavra, meta com unidade, valor atual que sobe ou
desce com valor inicial, prazo e novo ciclo, EP que avança só no 1º render, "vale para", pacote novo e antigo e o
estilo "Podcast" que saiu do roxo. Tudo fictício: nada de dados pessoais nem mídia real."""
import copy
import datetime as dt
import io
import json
import time
import zipfile

import pytest

from cortes_app import config, desafio, pipeline, renderizar

META_ANTIGA = {"ligado": True, "valor_total": 30000, "acumulado": 8400, "dia_n": 12}
SELO_ANTIGO = {"ligado": True, "tipo": "dia", "texto": "DIA {n} · META {total_curto}: R$ {acumulado}",
               "comeco": "2026-12-01", "valor_total": 30000, "acumulado": 800,
               "dias": {"2026-12-10": 300, "2026-12-13": 400, "2026-12-14": 250}}


def _cfg(canal: dict) -> dict:
    return dict(copy.deepcopy(config.PADRAO), canais=[dict({"id": "danilo", "nome": "Danilo (motorista de app)",
                                                           "tipo": "motorista"}, **canal)],
                canal_padrao="danilo", canal_atual="danilo")


def _gravar(arq: dict) -> None:
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_text(json.dumps(arq, ensure_ascii=False), encoding="utf-8")


def _disco() -> dict:
    return json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- ouro: o selo do Danilo não muda
@pytest.mark.parametrize("canal,data,esperado", [
    ({"meta": META_ANTIGA}, "2026-12-13", "DIA 12 · META 30K: R$ 8.400"),
    ({"selo_serie": SELO_ANTIGO}, "2026-12-13", "DIA 13 · META 30K: R$ 550"),
    ({"selo_serie": SELO_ANTIGO}, "2026-12-14", "DIA 14 · META 30K: R$ 800"),
    ({"selo_serie": {"ligado": True, "texto": "META {pct} · R$ {acumulado}", "valor_total": 30000,
                     "acumulado": 8400}}, None, "META 28% · R$ 8.400"),
    ({"selo_serie": {"ligado": True, "tipo": "episodio", "texto": "EP {n}", "n": 3}}, None, "EP 3"),
    ({"selo_serie": {"ligado": True, "tipo": "livre", "texto": "RUMO AOS 30 MIL"}}, None, "RUMO AOS 30 MIL"),
    ({"selo_serie": {"ligado": False, "texto": "DIA {n}"}}, None, ""),
])
def test_ouro_migracao_mesmo_selo(canal, data, esperado):
    cfg = _cfg(canal)
    antes = renderizar.texto_serie(cfg, "danilo", data)
    d = desafio.migrar_legado(cfg, "danilo")
    assert antes == esperado
    assert desafio.texto_do_selo(d, data, d["n"] if d["tipo"] == "episodio" else None) == esperado
    cfg["canais"][0]["desafio"] = d                     # depois de gravado, o mesmo texto
    assert renderizar.texto_serie(cfg, "danilo", data) == esperado


def test_migracao_do_danilo_campos_e_continua_contando():
    d = desafio.migrar_legado(_cfg({"selo_serie": SELO_ANTIGO}), "danilo")
    assert (d["tipo"], d["nome"], d["unidade"], d["unidade_lado"], d["registro"]) == ("meta", "Meta do ano", "R$", "antes", "somar")
    assert d["texto"] == SELO_ANTIGO["texto"] and d["alvo"] == 30000 and d["feito"] == 800
    assert d["pergunta"] == "Quanto você fez hoje?" and d["pedir_na_revisao"] and d["ouvir_no_video"]
    # decisão da dona (21/12): "continua contando" na virada do ano: sem prazo, nunca "terminou"
    assert d["prazo"] == ""
    e = desafio.estado(d, "2027-01-05")
    assert e["terminou"] is False and e["n"] == 36 and e["atual"] == 800
    assert desafio.texto_do_selo(d, "2027-01-05") == "DIA 36 · META 30K: R$ 800"


def test_carregar_grava_desafio_uma_vez_sem_mexer_no_antigo(app_isolado):
    _gravar({"canais": [{"id": "danilo", "nome": "D", "meta": META_ANTIGA}], "canal_padrao": "danilo"})
    cfg = config.carregar()
    disco = _disco()
    c = disco["canais"][0]
    assert c["desafio"]["tipo"] == "meta" and c["meta"] == META_ANTIGA and "selo_serie" not in c
    assert config.selo_serie(cfg, "danilo")["acumulado"] == 8400          # leitura antiga igual
    assert renderizar.texto_serie(config.carregar(), "danilo", "2026-12-13") == "DIA 12 · META 30K: R$ 8.400"
    antes = config.CONFIG_FILE.read_text(encoding="utf-8")
    config.carregar()
    assert config.CONFIG_FILE.read_text(encoding="utf-8") == antes          # idempotente


# ---------------------------------------------------------------- espelho (1.7.2) e downgrade
def test_gravar_escreve_selo_serie_equivalente_para_a_172():
    cfg = _cfg({"selo_serie": SELO_ANTIGO})
    c = cfg["canais"][0]
    d = desafio.gravar(c, desafio.do_canal(cfg, "danilo"))
    sel = c["selo_serie"]
    assert sel["texto"] == SELO_ANTIGO["texto"] and sel["valor_total"] == 30000 and sel["acumulado"] == 800
    assert sel["dias"] == SELO_ANTIGO["dias"] and sel["comeco"] == "2026-12-01"
    # o que um PC na 1.7.2 calcularia com esse selo_serie: o mesmo texto
    leg = renderizar.serie_no_dia(dict(config.selo_serie(cfg, "danilo")), "2026-12-13")
    assert (leg["n"], leg["acumulado"]) == (13, 550)
    assert d["espelho_selo"] == sel


def test_meta_com_unidade_vira_texto_fixo_no_espelho():
    d = desafio.normalizar({"ligado": True, "tipo": "meta", "unidade": "seguidores", "unidade_lado": "depois",
                            "texto": "{feito}/{alvo_curto} {unidade}", "alvo": 10000, "feito": 4200})
    esp = desafio.espelho_legado(d)
    assert esp["texto"] == "{acumulado}/{total_curto} SEGUIDORES"      # 1.7.3 (F5): como no vídeo da 1.7.3
    assert desafio.texto_do_selo(d) == "4.200/10K SEGUIDORES"


def test_versao_antiga_mexeu_no_selo_serie_e_o_desafio_traz():
    cfg = _cfg({"selo_serie": SELO_ANTIGO})
    c = cfg["canais"][0]
    desafio.gravar(c, dict(desafio.do_canal(cfg, "danilo"), unidade="R$", prazo="2027-06-30"))
    # downgrade: a 1.7.2 anotou um dia e mudou o texto
    c["selo_serie"] = dict(c["selo_serie"], texto="DIA {n} · R$ {acumulado}", acumulado=1000,
                           dias=dict(SELO_ANTIGO["dias"], **{"2026-12-15": 200}))
    d = desafio.do_canal(cfg, "danilo")
    assert d["texto"] == "DIA {n} · R$ {acumulado}" and d["feito"] == 1000 and d["dias"]["2026-12-15"] == 200
    assert d["prazo"] == "2027-06-30"                     # o que a 1.7.2 não conhece fica


# ---------------------------------------------------------------- marcadores e tamanho
def test_marcadores_novos_e_antigos():
    d = desafio.normalizar({"ligado": True, "tipo": "dias", "comeco": "2026-12-01", "total_dias": 100,
                            "texto": "DIA {n}/{de}"})
    assert desafio.texto_do_selo(d, "2026-12-12") == "DIA 12/100"
    assert desafio.fim(d) == dt.date(2027, 3, 10)
    m = desafio.normalizar({"ligado": True, "tipo": "meta", "alvo": 120, "feito": 45, "unidade": "km",
                            "unidade_lado": "depois", "casas": 1,
                            "texto": "{feito} DE {alvo} {unidade} · FALTA {falta} · {pct} · {acumulado}/{total}"})
    assert desafio.texto_cru(m) == "45 DE 120 KM · FALTA 75 · 38% · 45/120"
    # marcador desconhecido não quebra; some como antes (texto_tela tira o que parece tag)
    assert desafio.texto_do_selo(dict(m, texto="DIA {xyz} X")) == "DIA X"


def test_corte_por_palavra_e_unidade_encurtada():
    assert desafio.caber("DIA 12 · META 10K: 4.200 SEGUIDORES NO INSTAGRAM") == "DIA 12 · META 10K: 4.200 SEG. NO"
    t = desafio.caber("UMA FRASE MUITO COMPRIDA QUE PASSA DO LIMITE DE QUARENTA")
    assert len(t) <= 40 and t == "UMA FRASE MUITO COMPRIDA QUE PASSA DO"
    assert desafio.caber("DIA 12 · META 30K: R$ 8.400") == "DIA 12 · META 30K: R$ 8.400"
    assert desafio.caber("ABC · " + "X" * 50) == "ABC"                  # nunca termina no separador
    d = desafio.normalizar({"ligado": True, "tipo": "texto", "texto": "A" * 10 + " " + "B" * 35})
    ui = desafio.para_ui(d)
    assert ui["selo_cortado"] is True and ui["selo_tamanho"] == 46 and ui["selo_hoje"] == "A" * 10


# ---------------------------------------------------------------- meta: valor atual, descer, inicial
def test_valor_atual_descendo_com_inicial():
    d = desafio.normalizar({"ligado": True, "tipo": "meta", "registro": "valor_atual", "sentido": "descer",
                            "inicial": 92, "alvo": 80, "unidade": "kg", "unidade_lado": "depois", "casas": 1,
                            "texto": "{feito} {unidade} · FALTAM {falta}", "comeco": "2026-12-01"})
    d = desafio.anotar(d, 90.5, "2026-12-05", 1.0)
    d = desafio.anotar(d, 89, "2026-12-10", 2.0)
    assert d["feito"] == 89
    e = desafio.estado(d, "2026-12-10")
    assert e["atual"] == 89 and e["falta"] == 9 and round(e["pct"]) == 25
    assert desafio.estado(d, "2026-12-07")["atual"] == 90.5          # o último anotado até o dia
    assert desafio.estado(d, "2026-12-02")["atual"] == 92            # antes de anotar: o inicial
    assert desafio.texto_do_selo(d, "2026-12-07") == "90,5 KG · FALTAM 10,5"
    assert desafio.estado(desafio.anotar(d, 79, "2026-12-20", 3.0), "2026-12-20")["batida"] is True


def test_valor_atual_subindo_e_soma():
    d = desafio.normalizar({"ligado": True, "tipo": "meta", "registro": "valor_atual", "inicial": 1000,
                            "alvo": 11000, "unidade": "seguidores", "unidade_lado": "depois"})
    d = desafio.anotar(d, 3500, "2026-12-10", 1.0)
    e = desafio.estado(d, "2026-12-10")
    assert round(e["pct"]) == 25 and e["falta"] == 7500
    s = desafio.normalizar({"ligado": True, "tipo": "meta", "alvo": 12, "unidade": "livros", "unidade_lado": "depois"})
    s = desafio.anotar(desafio.anotar(s, 1, "2026-12-10", 1.0), 2, "2026-12-11", 1.0)
    s = desafio.anotar(s, 1, "2026-12-11", 2.0)                          # corrigir o dia soma só a diferença
    assert s["feito"] == 2


# ---------------------------------------------------------------- prazo e novo ciclo
def test_prazo_vencido_para_de_contar_e_novo_ciclo_guarda_historico(monkeypatch):
    monkeypatch.setattr(desafio, "hoje", lambda: dt.date(2027, 1, 3))
    d = desafio.normalizar({"ligado": True, "tipo": "meta", "nome": "Meta de 2026", "comeco": "2026-12-01",
                            "prazo": "2026-12-31", "alvo": 30000, "texto": desafio.texto_padrao("meta")})
    for dia, v in (("2026-12-10", 300), ("2026-12-31", 700), ("2027-01-02", 150)):
        d = desafio.anotar(d, v, dia, 1.0)
    e = desafio.estado(d)
    assert e["terminou"] is True and e["fim"] == "2026-12-31" and e["n"] == 31 and e["atual"] == 1000
    assert desafio.texto_do_selo(d, "2027-01-02") == "DIA 31 · META 30K: R$ 1.000"    # não conta sozinho
    sel = desafio.selo_do_lote(_cfg({"desafio": d}), {"modo": "cortes"}, "danilo", "2027-01-02")
    assert sel["terminou"] == {"fim": "2026-12-31", "nome": "Meta de 2026"} and sel["pendente"] is None
    ui = desafio.para_ui(d)
    assert ui["sugestao_novo_ciclo"] == {"comeco": "2027-01-01", "prazo": "2027-12-31", "alvo": 30000, "inicial": 0,
                                         "nome": "Meta de 2026"}
    novo = desafio.novo_ciclo(d, {"alvo": 40000, "nome": "Meta de 2027"})
    hist = novo["ciclos_anteriores"][-1]
    assert (hist["comeco"], hist["fim"], hist["alvo"], hist["feito"]) == ("2026-12-01", "2026-12-31", 30000, 1000)
    assert hist["selo_final"] == "DIA 31 · META 30K: R$ 1.000"
    assert (novo["comeco"], novo["prazo"], novo["alvo"], novo["nome"]) == ("2027-01-01", "2027-12-31", 40000, "Meta de 2027")
    assert novo["dias"] == {"2027-01-02": 150} and novo["feito"] == 150      # o dia 02/01 já era do ciclo novo
    assert desafio.texto_do_selo(novo, "2027-01-03") == "DIA 3 · META 40K: R$ 150"


def test_sem_prazo_nunca_termina_e_recomecar_antes_fecha_ontem(monkeypatch):
    monkeypatch.setattr(desafio, "hoje", lambda: dt.date(2026, 12, 21))
    d = desafio.normalizar({"ligado": True, "tipo": "dias", "comeco": "2026-12-01"})
    assert desafio.estado(d, "2030-01-01")["terminou"] is False
    novo = desafio.novo_ciclo(d)
    assert novo["ciclos_anteriores"][-1]["fim"] == "2026-12-20" and novo["comeco"] == "2026-12-21"


# ---------------------------------------------------------------- lote: EP no 1º render, vale para, pergunta
def _config_com(app_isolado, des: dict) -> None:
    cfg = config.carregar()
    cfg["canais"] = [{"id": "danilo", "nome": "Canal Teste", "tipo": "podcast"}]
    cfg["canal_padrao"] = "danilo"
    desafio.gravar(cfg["canais"][0], des)
    config.salvar(cfg)


def _lote(nome: str, modo: str = "cortes", dia: str = "2026-12-13") -> str:
    pipeline.gravar(nome, "lote.json", {"id": nome, "nome": "t", "criado": time.time(), "modo": modo,
                                        "canal": "danilo", "dia": dia, "videos": []})
    return nome


def test_ep_avanca_so_no_primeiro_render(app_isolado):
    _config_com(app_isolado, {"ligado": True, "tipo": "episodio", "texto": "EP {n}", "n": 5})
    a, b = _lote("ep_a"), _lote("ep_b")
    assert pipeline.serie_do_lote(a, congelar=False) == "EP 5"          # criar/analisar não gasta
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 5
    assert pipeline.serie_do_lote(a, congelar=True) == "EP 5"           # 1º render: gasta o 5
    assert pipeline.ler(a, "lote.json")["selo_serie"]["ep"] == 5
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 6
    assert pipeline.serie_do_lote(a, congelar=True) == "EP 5"           # gerar de novo: o mesmo EP
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 6
    # um lote criado e apagado sem gerar não gasta número
    _lote("ep_apagado")
    pipeline.serie_do_lote("ep_apagado", congelar=False)
    import shutil
    shutil.rmtree(config.LOTES / "ep_apagado")
    assert pipeline.serie_do_lote(b, congelar=True) == "EP 6"
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 7
    # selo do lote (a função única) diz que está congelado
    s = desafio.selo_do_lote(config.carregar(), pipeline.ler(b, "lote.json"))
    assert s["congelado"] and s["ep"] == 6 and s["texto"] == "EP 6" and s["posicao"]["lugar"] == "topo"


def test_ep_manual_nao_avanca(app_isolado):
    _config_com(app_isolado, {"ligado": True, "tipo": "episodio", "texto": "EP {n}", "n": 9, "avancar": "manual"})
    assert pipeline.serie_do_lote(_lote("m1"), congelar=True) == "EP 9"
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 9


def test_editar_ep_na_revisao(cliente):
    _config_com(None, {"ligado": True, "tipo": "episodio", "texto": "EP {n}", "n": 5})
    lt = _lote("ep_rev")
    r = cliente.put(f"/api/lotes/{lt}/selo_serie", json={"n": 7})
    assert r.status_code == 200 and r.json()["selo_serie"]["texto"] == "EP 7"
    assert cliente.get(f"/api/lotes/{lt}").json()["selo_desafio"]["texto"] == "EP 7"
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 8
    assert pipeline.serie_do_lote(lt, congelar=True) == "EP 7"
    assert cliente.put(f"/api/lotes/{lt}/selo_serie", json={"n": 0}).status_code == 400


def test_vale_para_so_edicao(app_isolado):
    _config_com(app_isolado, {"ligado": True, "tipo": "episodio", "texto": "EP {n}", "n": 1, "vale_para": "edicao"})
    assert pipeline.serie_do_lote(_lote("c1", "cortes"), congelar=True) == ""
    assert desafio.do_canal(config.carregar(), "danilo")["n"] == 1             # cortes não gastam EP
    assert pipeline.serie_do_lote(_lote("e1", "edicao"), congelar=True) == "EP 1"
    cfg = dict(config.carregar(), modo_lote="cortes", selo_serie_lote="EP 1")
    assert renderizar._serie_do_lote(cfg, {"canal": "danilo"}) == ""


def test_pergunta_so_na_meta_que_soma(app_isolado):
    base = {"ligado": True, "tipo": "meta", "alvo": 100, "unidade": "km", "unidade_lado": "depois",
            "pedir_na_revisao": True, "pergunta": "Quantos km você correu hoje?"}
    _config_com(app_isolado, base)
    lt = _lote("p1")
    pipeline.serie_do_lote(lt, congelar=True)
    pend = pipeline.ler(lt, "lote.json")["serie_faturamento_pendente"]
    assert pend["pergunta"] == "Quantos km você correu em 13/12?" and pend["unidade"] == "km"
    assert "selo_serie" not in pipeline.ler(lt, "lote.json")                 # sem o valor, não congela
    for extra in ({"registro": "valor_atual"}, {"tipo": "dias"}, {"pedir_na_revisao": False}):
        _config_com(app_isolado, dict(base, **extra))
        pipeline.serie_do_lote(lt, congelar=False)
        assert pipeline.ler(lt, "lote.json")["serie_faturamento_pendente"] is None
    assert desafio.pergunta_do_dia({"pergunta": "Quanto vendeu?"}, "2026-12-13") == "Quanto vendeu em 13/12?"


# ---------------------------------------------------------------- API
def test_api_desafio_salvar_ciclo_e_lista(cliente, monkeypatch):
    monkeypatch.setattr(desafio, "hoje", lambda: dt.date(2027, 1, 2))
    r = cliente.put("/api/canais/danilo/desafio", json={"ligado": True, "tipo": "meta", "unidade": "kg",
                                                       "unidade_lado": "depois", "alvo": 10, "comeco": "2026-12-01",
                                                       "prazo": "2026-12-31"})
    j = r.json()
    assert r.status_code == 200 and j["texto"] == desafio.texto_padrao("meta", "depois")
    assert j["estado"]["terminou"] is True and j["sugestao_novo_ciclo"]["comeco"] == "2027-01-01"
    assert cliente.put("/api/canais/danilo/desafio", json={"tipo": "xpto"}).status_code == 400
    assert cliente.put("/api/canais/danilo/desafio", json={"prazo": "31/12"}).status_code == 400
    assert cliente.put("/api/canais/nao_existe/desafio", json={}).status_code == 404
    lista = cliente.get("/api/desafios").json()["desafios"]
    assert [x["canal"] for x in lista] == ["danilo"]
    f = cliente.post("/api/canais/danilo/faturamento", json={"valor": 3, "data": "2026-12-20"}).json()
    assert f["desafio"]["feito"] == 3
    n = cliente.post("/api/canais/danilo/desafio/novo_ciclo", json={"alvo": 20}).json()
    assert n["alvo"] == 20 and n["feito"] == 0 and n["ciclos_anteriores"][-1]["feito"] == 3
    assert n["estado"]["terminou"] is False
    # o selo_serie equivalente foi gravado junto (PC na 1.7.2)
    c = next(c for c in _disco()["canais"] if c["id"] == "danilo")
    assert c["selo_serie"]["valor_total"] == 20 and "espelho_selo" in c["desafio"]
    assert "espelho_selo" not in n
    cliente.put("/api/canais/danilo/desafio", json={"ligado": False})
    assert cliente.get("/api/desafios").json()["desafios"] == []


def test_api_desafio_trocar_unidade_zera_feito(cliente, monkeypatch):
    """Modelo "Meta de seguidores" em cima da meta de R$: a tela manda o objeto inteiro, com o feito velho (8.400).
    8.400 R$ não pode virar 8.400 seguidores: o feito volta ao valor no começo (valor atual) ou 0 (soma)."""
    monkeypatch.setattr(desafio, "hoje", lambda: dt.date(2026, 12, 20))
    base = {"ligado": True, "tipo": "meta", "unidade": "R$", "unidade_lado": "antes", "registro": "somar",
            "alvo": 30000, "comeco": "2026-12-01", "feito": 8400}
    assert cliente.put("/api/canais/danilo/desafio", json=base).json()["feito"] == 8400
    # sem dias anotados, com o feito velho no pedido
    j = cliente.put("/api/canais/danilo/desafio", json=dict(base, unidade="seguidores", unidade_lado="depois",
                                                            registro="valor_atual", inicial=1200)).json()
    assert j["unidade"] == "seguidores" and j["feito"] == 1200 and j["estado"]["atual"] == 1200
    # volta para R$ somando: zera (não herda os 1.200 seguidores)
    j = cliente.put("/api/canais/danilo/desafio", json=dict(j, unidade="R$", unidade_lado="antes", registro="somar")).json()
    assert j["feito"] == 0
    # com dias anotados: guarda em "Ciclos anteriores" e zera, mesmo com o feito velho no pedido
    cliente.post("/api/canais/danilo/faturamento", json={"valor": 300, "data": "2026-12-19"})
    j = cliente.get("/api/canais/danilo/desafio").json()
    assert j["feito"] == 300
    j = cliente.put("/api/canais/danilo/desafio", json=dict(j, unidade="km", unidade_lado="depois")).json()
    assert j["feito"] == 0 and j["dias"] == {} and j["ciclos_anteriores"][-1]["feito"] == 300
    # número digitado de propósito para a meta nova (diferente do velho) fica
    j = cliente.put("/api/canais/danilo/desafio", json=dict(j, unidade="livros", feito=7)).json()
    assert j["unidade"] == "livros" and j["feito"] == 7
    # mesma unidade e mesmo jeito: o feito do pedido vale como sempre
    j = cliente.put("/api/canais/danilo/desafio", json=dict(j, feito=9)).json()
    assert j["feito"] == 9


# ---------------------------------------------------------------- pacote do canal
def _zip(pac_canal: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pacote.json", json.dumps({"formato": "estudio-de-cortes/pacote-canal", "versao": 1,
                                              "canal": pac_canal}))
    return buf.getvalue()


def test_pacote_exporta_desafio_e_selo_serie(app_isolado):
    from cortes_app import pacote_canal
    _config_com(app_isolado, {"ligado": True, "tipo": "meta", "alvo": 50, "unidade": "livros",
                              "unidade_lado": "depois", "texto": "{feito}/{alvo} {unidade}", "feito": 7})
    conteudo, _ = pacote_canal.exportar("danilo")
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        pac = json.loads(z.read("pacote.json"))["canal"]
    assert pac["desafio"]["unidade"] == "livros" and "espelho_selo" not in pac["desafio"]
    assert pac["selo_serie"]["texto"] == "{acumulado}/{total} LIVROS" and pac["selo_serie"]["acumulado"] == 7


def test_pacote_novo_junta_dias(app_isolado):
    from cortes_app import pacote_canal
    _config_com(app_isolado, {"ligado": True, "tipo": "meta", "alvo": 30000, "texto": desafio.texto_padrao("meta"),
                              "dias": {"2026-12-10": 100}, "dias_em": {"2026-12-10": 50.0}, "feito": 100})
    vindo = desafio.normalizar({"ligado": True, "tipo": "meta", "alvo": 35000, "texto": desafio.texto_padrao("meta"),
                                "dias": {"2026-12-10": 120, "2026-12-11": 80},
                                "dias_em": {"2026-12-10": 10.0, "2026-12-11": 60.0}, "feito": 200,
                                "ciclos_anteriores": [{"comeco": "2025-01-01", "fim": "2025-12-31", "feito": 9}]})
    assert pacote_canal.resumo(_zip({"id": "danilo", "desafio": vindo}))["dias_novos"] == 1
    pacote_canal.importar(_zip({"id": "danilo", "desafio": vindo}))
    d = desafio.do_canal(config.carregar(), "danilo")
    assert d["dias"] == {"2026-12-10": 100, "2026-12-11": 80}         # o 10/12 daqui é mais novo
    assert d["feito"] == 180 and d["alvo"] == 35000 and d["ciclos_anteriores"][0]["feito"] == 9


def test_pacote_antigo_so_selo_serie_mantem_o_que_a_172_nao_conhece(app_isolado):
    from cortes_app import pacote_canal
    _config_com(app_isolado, {"ligado": True, "tipo": "meta", "alvo": 30000, "texto": desafio.texto_padrao("meta"),
                              "prazo": "2027-12-31", "pergunta": "Quanto entrou hoje?"})
    pacote_canal.importar(_zip({"id": "danilo", "selo_serie": dict(SELO_ANTIGO, acumulado=950)}))
    d = desafio.do_canal(config.carregar(), "danilo")
    assert d["texto"] == SELO_ANTIGO["texto"] and d["feito"] == 950 and d["dias"] == SELO_ANTIGO["dias"]
    assert d["prazo"] == "2027-12-31" and d["pergunta"] == "Quanto entrou hoje?" and d["tipo"] == "meta"
    assert renderizar.texto_serie(config.carregar(), "danilo", "2026-12-13") == "DIA 13 · META 30K: R$ 700"


def test_pacote_antigo_em_pc_novo(app_isolado):
    from cortes_app import pacote_canal
    pacote_canal.importar(_zip({"id": "novo_canal", "nome": "Novo", "selo_serie": dict(SELO_ANTIGO)}))
    assert renderizar.texto_serie(config.carregar(), "novo_canal", "2026-12-14") == "DIA 14 · META 30K: R$ 800"


# ---------------------------------------------------------------- estilo "Podcast" sem roxo (decisão de 21/12)
def test_podcast_salvo_vira_podcast_roxo_com_as_mesmas_cores(app_isolado):
    roxo = config.estilo("podcast_roxo")
    assert roxo["titulo"]["fundo"]["cor"] == "#7C5CFF" and roxo["legenda"]["cor_destaque"] == "#B9A8FF"
    salvo = copy.deepcopy(roxo)
    salvo["estilo"] = "podcast"                       # como a 1.7.2 gravava ao aplicar o estilo
    _gravar({"canais": [{"id": "a", "nome": "A"}, {"id": "b", "nome": "B"}], "canal_padrao": "a",
             "aparencia_canais": {"a": salvo}, "aparencia": {"estilo": "podcast", "legenda": {"cor_destaque": "#B9A8FF"}}})
    cfg = config.carregar()
    assert cfg["aparencia_canais"]["a"]["estilo"] == "podcast_roxo"
    assert cfg["aparencia"]["estilo"] == "podcast_roxo"
    ap = config.aparencia(dict(cfg, canal_atual="a"))
    assert ap["titulo"]["fundo"]["cor"] == "#7C5CFF" and ap["legenda"]["cor_destaque"] == "#B9A8FF"
    # o Podcast novo é coral; aplicado depois da migração, continua "podcast" (a migração roda uma vez só)
    novo = config.estilo("podcast")
    assert novo["titulo"]["fundo"]["cor"] == "#FF5A36" and "7C5CFF" not in json.dumps(novo)
    cfg["aparencia_canais"]["b"] = novo
    config.salvar(cfg)
    assert config.carregar()["aparencia_canais"]["b"]["estilo"] == "podcast"
    assert {e["id"] for e in config.ESTILOS} >= {"podcast", "podcast_roxo"}


def test_instalacao_nova_ja_nasce_com_o_podcast_novo(app_isolado):
    if config.CONFIG_FILE.exists():
        config.CONFIG_FILE.unlink()
    cfg = config.carregar()
    cfg["aparencia"] = config.estilo("podcast")
    config.salvar(cfg)
    assert config.carregar()["aparencia"]["estilo"] == "podcast"


def test_trocar_unidade_guarda_o_anotado_e_comeca_do_zero(cliente, monkeypatch):
    monkeypatch.setattr(desafio, "hoje", lambda: dt.date(2026, 12, 21))
    cliente.put("/api/canais/danilo/desafio", json={"ligado": True, "tipo": "meta", "alvo": 30000, "unidade": "R$"})
    cliente.post("/api/canais/danilo/faturamento", json={"valor": 300, "data": "2026-12-20"})
    j = cliente.put("/api/canais/danilo/desafio", json={"unidade": "seguidores", "registro": "valor_atual",
                                                       "inicial": 1000, "alvo": 5000}).json()
    assert j["dias"] == {} and j["feito"] == 1000 and j["ciclos_anteriores"][-1]["feito"] == 300
    assert j["ciclos_anteriores"][-1]["unidade"] == "R$"
    # mudar só a meta não mexe nos dias
    cliente.post("/api/canais/danilo/faturamento", json={"valor": 1200, "data": "2026-12-21"})
    j = cliente.put("/api/canais/danilo/desafio", json={"alvo": 6000}).json()
    assert j["dias"] == {"2026-12-21": 1200} and len(j["ciclos_anteriores"]) == 1
