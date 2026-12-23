"""1.7.2: app neutro, canal do Danilo vira um canal comum (AUDITORIA_GENERICO.md).

Ouro: a config de um PC antigo (1.7.1) migrada dá as MESMAS saídas das funções puras (prompts do Claude, plano sem
IA, hashtags, hotwords, estilo, identidade, selo, opções e regras do lote) que o código da 1.7.1 dava
(tests/unit/dados/ouro_canal_v171.json, gerado antes de mudar o código)."""
import copy
import json

import pytest

import ouro_canal
from cortes_app import canais, config

OURO = json.loads(ouro_canal.ARQ_OURO.read_text(encoding="utf-8"))


@pytest.fixture
def limpo(app_isolado):
    import shutil
    shutil.rmtree(config.DADOS / "canais", ignore_errors=True)
    config.CONFIG_FILE.unlink(missing_ok=True)
    yield app_isolado


def _cfg(nome):
    return copy.deepcopy(OURO["_cfg_completa"] if nome == "completa" else
                         {"minima": ouro_canal.CFG_MINIMA, "sem_canais": ouro_canal.CFG_SEM_CANAIS}[nome])


@pytest.mark.parametrize("nome", ["minima", "sem_canais", "completa"])
def test_ouro_canal_antigo_sai_igual_depois_da_migracao(limpo, nome):
    novo = ouro_canal.capturar(_cfg(nome))
    velho = OURO[nome]
    assert set(novo) == set(velho)
    for canal, r in velho.items():
        n = novo[canal]
        for chave, v in r.items():
            if chave == "prompts" and canal == "cortes_x":
                # único efeito de propósito num canal antigo que não é de motorista: os textos para o Claude perdem
                # os exemplos de carro/estrada/passageiro (P10). O resto do canal sai igual.
                assert len(n[chave]) == len(v) and all("passageiro" not in t.lower() for t in n[chave])
                continue
            if chave == "opcoes":                 # a 1.7.2 só acrescenta "ocultar_nomes" (ligado = como era)
                assert {k: n[chave][k] for k in v} == v, (canal, chave)
                assert n[chave]["ocultar_nomes"] is True
            else:
                assert n[chave] == v, (nome, canal, chave)


def test_migracao_idempotente_e_nao_troca_o_que_a_pessoa_mudou(limpo):
    arq = copy.deepcopy(ouro_canal.CFG_MINIMA)
    arq["canais"][0]["bipe_palavrao"] = False          # a dona já tinha desligado
    arq["hotwords"] = {"danilo": "Só isto"}
    config.REGRAS.write_text("regras antigas", encoding="utf-8")
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_text(json.dumps(arq), encoding="utf-8")
    cfg1 = config.carregar()
    salvo1 = config.CONFIG_FILE.read_text(encoding="utf-8")
    d = canais.canal(cfg1, "danilo")
    assert d["bipe_palavrao"] is False and d["desfocar_placas"] is True and d["hora_algarismo"] is True
    assert d["tipo"] == "motorista" and d["estilo_legenda"] == "branca" and d["estilo_gancho"] == "palavra_destaque"
    assert d["lote"] == {"cortes": 5, "longos": 2, "duracao_longa_min": 66.0,
                         "horarios": ["09:00", "12:00", "15:00", "18:00", "21:00"], "reserva": 2}
    assert cfg1["hotwords"] == {"danilo": "Só isto"} and cfg1["jeito_de_falar"] == {"danilo": "mesmo = memo"}
    assert cfg1["temas"] == {"danilo": "motorista"} and cfg1["versao_canais"] == 1 and cfg1["canal_legado"] == "danilo"
    regras = config.DADOS / "canais" / "danilo" / "regras.md"
    assert regras.read_text(encoding="utf-8") == "regras antigas"
    # a pessoa muda as regras e uma opção; carregar de novo não mexe em nada
    regras.write_text("regras novas", encoding="utf-8")
    config.REGRAS.write_text("outra coisa", encoding="utf-8")
    cfg2 = config.carregar()
    assert config.CONFIG_FILE.read_text(encoding="utf-8") == salvo1
    assert regras.read_text(encoding="utf-8") == "regras novas"
    assert canais.migrar(json.loads(salvo1)) is False
    assert canais.canal(cfg2, "danilo") == d


def test_migracao_grava_identidade_global_em_todos_os_canais(limpo):
    arq = {"nome_canal": "Fulano", "arroba": "@fulano", "marca_dagua": "FUL", "usar_tela_final": True,
           "canais": [{"id": "danilo", "nome": "D"}, {"id": "outro", "nome": "Outro"}], "canal_padrao": "danilo"}
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_text(json.dumps(arq), encoding="utf-8")
    cfg = config.carregar()
    for cid in ("danilo", "outro"):
        assert canais.identidade(cfg, cid) == {"nome": "Fulano", "arroba": "@fulano", "marca_dagua": "FUL",
                                               "tela_final": True}
    assert canais.canal(cfg, "outro")["tipo"] == "vlog" and canais.canal(cfg, "outro")["bipe_palavrao"] is False
    assert canais.canal(cfg, "danilo")["hashtags"].startswith("#motoristadeaplicativo")
    assert "hashtags" not in canais.canal(cfg, "outro")
    assert (config.DADOS / "canais" / "outro" / "regras.md").read_text(encoding="utf-8") == ""


# ---------------------------------------------------------------- instalação nova: neutra
def test_instalacao_nova_e_neutra(limpo):
    from cortes_app import canal_opcoes, heuristica, pipeline, transcrever
    cfg = config.carregar()
    assert [c["id"] for c in cfg["canais"]] == ["meu_canal"] and cfg["canal_padrao"] == "meu_canal"
    assert cfg["hashtags"] == "" and cfg["hotwords"] == {} and cfg["jeito_de_falar"] == {} and cfg["temas"] == {}
    texto = json.dumps(config.PADRAO, ensure_ascii=False).lower()
    for palavra in ("danilo", "mercedes", "motoristadeaplicativo", "memo"):
        assert palavra not in texto, palavra
    c = pipeline.cfg_do_lote({"opcoes": {}})
    assert c["canal"] == "meu_canal" and c["tipo_canal"] == "vlog"
    assert canal_opcoes.todas(cfg, "meu_canal") == {"bipe_palavrao": False, "desfocar_placas": False,
                                                    "atraso_narracao_s": 0.3, "giria_transcricao": False,
                                                    "hora_algarismo": False, "ocultar_nomes": True}
    assert heuristica.hashtags_do_canal(c) == "" and transcrever.hotwords(c) == ""
    assert heuristica.tema_do_lote([], c) is None
    ap = config.aparencia(c)
    assert ap["legenda"]["estilo"] == "padrao" and ap["titulo"]["estilo"] == "atual"
    assert c["cortes_por_lote"] == 5 and c["cortes_longos"] == 0
    assert "Meu canal" in pipeline._regras({"canal": "meu_canal"})
    assert "Danilo" not in pipeline._regras({"canal": "meu_canal"})


def test_regras_md_do_instalador_e_referencias_iniciais_sao_neutras():
    base = config.BASE
    texto = (base / "regras.md").read_text(encoding="utf-8").lower()
    for palavra in ("danilo", "mercedes", "30 mil", "passageiro"):
        assert palavra not in texto, palavra
    assert not list((base / "referencias_iniciais").glob("danilo_*.json"))


def test_prompts_do_claude_sem_motorista_fora_do_tipo_motorista():
    from cortes_app import selecionar
    neutro = {"canal": "x", "canais": [{"id": "x", "nome": "X", "tipo": "vlog"}]}
    mot = {"canal": "x", "canais": [{"id": "x", "nome": "X", "tipo": "motorista"}]}
    for f in (selecionar.prompt_base, selecionar.tarefa_cortes, selecionar.tarefa_edicao, selecionar.prompt_critico):
        t = f(neutro).lower()
        for palavra in ("estrada", "passageiro", "motorista", "painel"):
            assert palavra not in t, (f.__name__, palavra)
    assert "passageiro" in selecionar.tarefa_cortes(mot).lower()
    assert selecionar.prompt_base(mot) == selecionar.BASE and selecionar.tarefa_cortes(mot) == selecionar.TAREFA_CORTES


def test_popups_sem_rotulo_de_corrida_fora_do_tipo_motorista():
    from cortes_app import efeitos
    pal = [[0, .3, "a", .9], [.4, .7, "corrida", .9], [.8, 1.0, "veio", .9], [1.1, 1.4, "300", .9], [1.5, 1.8, "reais", .9]]
    assert efeitos.rotulo_dinheiro(pal, 1.1)[0] == "GANHO DA CORRIDA"
    assert efeitos.rotulo_dinheiro(pal, 1.1, motorista=False) == ("", False)       # 1.7.4: nem rótulo nem "+" de ganho
    pal2 = [[0, .3, "fiz", .9], [.4, .7, "12", .9], [.8, 1.0, "corridas", .9]]
    assert efeitos.achar_numeros(pal2) and not efeitos.achar_numeros(pal2, motorista=False)


# ---------------------------------------------------------------- rotas: criar, renomear, apagar, padrão
def test_canal_chamado_danilo_nao_herda_nada(limpo, cliente):
    cfg = config.carregar()
    cfg["canais"] = canais.LEGADO["canais"] + [{"id": "meu_canal", "nome": "Meu canal"}]
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_text(json.dumps({"canais": cfg["canais"], "canal_padrao": "danilo"}), encoding="utf-8")
    config.carregar()                                       # migra (o danilo de verdade guarda o que é dele)
    r = cliente.post("/api/canais", json={"nome": "Danilo", "tipo": "vlog"})
    assert r.status_code == 200, r.text
    novo = r.json()
    assert novo["id"] != "danilo" and novo["tipo"] == "vlog"
    op = cliente.get(f"/api/canais/{novo['id']}/opcoes").json()["opcoes"]
    assert op["bipe_palavrao"] is False and op["desfocar_placas"] is False and op["hora_algarismo"] is False
    assert "Danilo" in cliente.get(f"/api/regras?canal={novo['id']}").json()["texto"]       # o modelo, com o nome
    assert "regras antigas" not in cliente.get(f"/api/regras?canal={novo['id']}").json()["texto"]
    assert novo["estilo_legenda"] == "padrao" and novo["estilo_gancho"] == "atual"
    assert cliente.get(f"/api/canais/{novo['id']}/hashtags").json()["hashtags"] == ""


def test_canal_danilo_em_instalacao_nova_nao_tem_regra_por_id(limpo, cliente):
    r = cliente.post("/api/canais", json={"nome": "Danilo"}).json()
    assert r["id"] == "danilo"                               # não há outro: o id pode ser esse, mas nada é mágico
    op = cliente.get("/api/canais/danilo/opcoes").json()
    assert op["opcoes"]["bipe_palavrao"] is False and op["padroes"]["desfocar_placas"] is False
    from cortes_app import pipeline
    c = pipeline.cfg_do_lote({"canal": "danilo"})
    assert c["cortes_longos"] == 0 and config.aparencia(c)["legenda"]["estilo"] == "padrao"


def test_renomear_tipo_lote_identidade(limpo, cliente):
    cid = cliente.post("/api/canais", json={"nome": "Podcast X", "tipo": "podcast"}).json()["id"]
    d = cliente.get(f"/api/canais/{cid}/detalhes").json()
    assert d["tipo"] == "podcast" and d["lote"]["cortes"] == 8 and d["opcoes"]["ocultar_nomes"] is False
    r = cliente.put(f"/api/canais/{cid}", json={"nome": "Podcast Y", "tipo": "motorista",
                                                  "lote": {"cortes": 6, "longos": 9, "horarios": ["18:00", "09:00"]},
                                                  "identidade": {"nome": "Y", "arroba": "@y", "tela_final": True}})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["nome"] == "Podcast Y" and j["tipo"] == "motorista" and j["recursos"]["motorista"] is True
    assert j["lote"]["cortes"] == 6 and j["lote"]["longos"] == 6 and j["lote"]["horarios"] == ["09:00", "18:00"]
    # 1.7.4: canal novo nasce com o nome dele na marca d'água (desligada), e renomear leva a marca junto
    assert j["identidade"] == {"nome": "Y", "arroba": "@y", "marca_dagua": "Podcast Y", "tela_final": True}
    assert cliente.put(f"/api/canais/{cid}", json={"tipo": "nada"}).status_code == 400
    assert cliente.put(f"/api/canais/{cid}", json={"lote": {"horarios": ["25:00"]}}).status_code == 400
    assert cliente.put(f"/api/canais/{cid}", json={"nome": "  "}).status_code == 400
    from cortes_app import pipeline
    c = pipeline.cfg_do_lote({"canal": cid})
    assert c["nome_canal"] == "Y" and c["arroba"] == "@y" and c["usar_tela_final"] is True
    assert c["cortes_por_lote"] == 6 and c["horarios"] == ["09:00", "18:00"]
    assert config.aparencia(dict(c))["identidade"]["nome"] == "Y"


def test_padrao_e_apagar(limpo, cliente):
    from cortes_app import pipeline
    a = cliente.post("/api/canais", json={"nome": "Canal A"}).json()["id"]
    b = cliente.post("/api/canais", json={"nome": "Canal B"}).json()["id"]
    lote = pipeline.criar_lote([], [], "teste", canal=a)
    velho = pipeline.criar_lote([], [], "sem canal")
    d = pipeline.ler(velho, "lote.json")
    d.pop("canal")
    pipeline.gravar(velho, "lote.json", d)                  # lote antigo, sem o campo
    for x in (lote, velho):                                 # parados na revisão (lote rodando: ver test_apagar_ocupado)
        pipeline.status(x, "revisao", 1, "Pronto para você revisar")
    r = cliente.put("/api/canais/padrao", json={"id": a})
    assert r.status_code == 200 and r.json()["padrao"] == a
    assert cliente.put("/api/canais/padrao", json={"id": "nao_existe"}).status_code == 404
    assert config.carregar()["canal_legado"] == "meu_canal"   # lotes antigos continuam do canal de antes
    assert cliente.delete(f"/api/canais/{a}?destino={a}").status_code == 400
    r = cliente.delete(f"/api/canais/{a}?destino={b}")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["padrao"] == b and j["lotes_movidos"] == 1 and a not in [c["id"] for c in j["canais"]]
    assert pipeline.ler(lote, "lote.json")["canal"] == b                     # o lote ficou, em outro canal
    # o id apagado nunca volta para um canal novo com o mesmo nome
    assert cliente.post("/api/canais", json={"nome": "Canal A"}).json()["id"] != a
    for c in config.carregar()["canais"][:-1]:
        cliente.delete(f"/api/canais/{c['id']}")
    assert len(config.carregar()["canais"]) == 1
    so = config.carregar()["canais"][0]["id"]
    r = cliente.delete(f"/api/canais/{so}")
    assert r.status_code == 409                                              # nunca apaga o último


def test_trocar_padrao_nao_muda_o_estilo_dos_outros(limpo, cliente):
    cfg = config.carregar()
    cfg["aparencia"] = {"legenda": {"estilo": "neon"}}
    config.salvar(cfg)
    b = cliente.post("/api/canais", json={"nome": "B"}).json()["id"]
    antes = cliente.get("/api/aparencia?canal=meu_canal").json()["legenda"]["estilo"]
    cliente.put("/api/canais/padrao", json={"id": b})
    assert cliente.get("/api/aparencia?canal=meu_canal").json()["legenda"]["estilo"] == antes == "neon"


# ---------------------------------------------------------------- pacote
def test_pacote_novo_leva_tipo_opcoes_lote_identidade(limpo, cliente):
    from cortes_app import pacote_canal
    cid = cliente.post("/api/canais", json={"nome": "Viagem", "tipo": "motorista"}).json()["id"]
    cliente.put(f"/api/canais/{cid}", json={"lote": {"cortes": 7}, "identidade": {"nome": "Via", "arroba": "@via"}})
    cliente.put(f"/api/canais/{cid}/opcoes", json={"bipe_palavrao": True})
    zipb, _ = pacote_canal.exportar(cid)
    # outro PC: instalação nova
    config.CONFIG_FILE.unlink()
    r = pacote_canal.importar(zipb, tornar_padrao=True)
    assert r["criado"] and r["padrao"]
    cfg = config.carregar()
    c = canais.canal(cfg, cid)
    assert c["tipo"] == "motorista" and c["bipe_palavrao"] is True and canais.lote(cfg, cid)["cortes"] == 7
    assert canais.identidade(cfg, cid)["arroba"] == "@via" and canais.canal_padrao(cfg) == cid


def test_pacote_antigo_continua_entrando(limpo):
    import io
    import zipfile
    from cortes_app import pacote_canal
    antigo = {"formato": pacote_canal.FORMATO, "versao": 1, "exportado_em": 1,
              "canal": {"id": "danilo", "nome": "Danilo (motorista de app)", "hashtags": "#a #b",
                        "selo_serie": {"ligado": True, "texto": "EP {n}", "n": 3}},
              "por_canal": {"temas": "motorista", "hotwords": "Comfort", "jeito_de_falar": "mesmo = memo"},
              "identidade": {"nome_canal": "Fulano", "arroba": "@fulano"}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pacote.json", json.dumps(antigo))
        z.writestr("regras.md", "regras do pacote")
    r = pacote_canal.importar(buf.getvalue())
    assert r["criado"] and r["canal"] == "danilo"
    cfg = config.carregar()
    c = canais.canal(cfg, "danilo")
    # pacote antigo: o canal chega com o que tinha no PC que exportou (padrões da 1.7.1)
    assert c["tipo"] == "motorista" and c["bipe_palavrao"] is True and c["estilo_legenda"] == "branca"
    assert c["hashtags"] == "#a #b" and canais.identidade(cfg, "danilo")["nome"] == "Fulano"
    assert config.regras_do_canal("danilo").read_text(encoding="utf-8") == "regras do pacote"
    assert cfg["hotwords"]["danilo"] == "Comfort"


def test_lote_do_canal_padrao_espelha_no_geral_e_config_nao_troca_o_padrao(limpo, cliente):
    cid = cliente.post("/api/canais", json={"nome": "Outro"}).json()["id"]
    cliente.put("/api/canais/meu_canal", json={"lote": {"horarios": ["10:00", "20:00"], "cortes": 4}})
    cfg = cliente.get("/api/config").json()
    assert cfg["horarios"] == ["10:00", "20:00"] and cfg["cortes_por_lote"] == 4
    cliente.put("/api/config", json={"canal_padrao": cid, "versao_canais": 0})
    assert config.carregar()["canal_padrao"] == "meu_canal" and config.carregar()["versao_canais"] == 1
    cliente.put("/api/canais/padrao", json={"id": cid})
    assert cliente.get("/api/config").json()["horarios"] == ["09:00", "12:00", "15:00", "18:00", "21:00"]


def test_referencias_antigas_sem_canal_continuam_do_danilo(app_isolado, cliente):
    from cortes_app import referencias
    referencias.salvar({"id": "ref_antiga", "nome": "Antiga", "links": ["https://example.com/x"], "ativa": True,
                        "guia": "guia", "resumo": ""})
    cid = cliente.post("/api/canais", json={"nome": "Novo"}).json()["id"]
    cliente.put("/api/canais/padrao", json={"id": cid})
    assert [r["id"] for r in cliente.get("/api/referencias?canal=danilo").json()] == ["ref_antiga"]
    assert cliente.get(f"/api/referencias?canal={cid}").json() == []
    assert "guia" in referencias.guias_ativos(None, "danilo") and referencias.guias_ativos(None, cid) == ""


def test_pacote_do_danilo_migrado_leva_tudo_para_uma_instalacao_nova(limpo):
    from cortes_app import canal_opcoes, pacote_canal, pipeline
    config.REGRAS.write_text("regras do canal antigo", encoding="utf-8")
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_text(json.dumps(ouro_canal.CFG_MINIMA), encoding="utf-8")
    antes = pipeline.cfg_do_lote({"canal": "danilo"})
    zipb, _ = pacote_canal.exportar("danilo")
    import shutil
    shutil.rmtree(config.DADOS / "canais", ignore_errors=True)
    config.CONFIG_FILE.unlink()                           # outro PC, instalação nova (neutra)
    pacote_canal.importar(zipb, tornar_padrao=True)
    depois = pipeline.cfg_do_lote({"canal": "danilo"})
    for k in ("cortes_por_lote", "cortes_longos", "horarios", "bipe_palavrao", "desfocar_placas", "hora_algarismo",
              "giria_transcricao", "tipo_canal", "nome_canal", "arroba"):
        assert depois[k] == antes[k], k
    assert canal_opcoes.todas(config.carregar(), "danilo") == canal_opcoes.todas(antes, "danilo")
    assert config.aparencia(depois)["legenda"]["estilo"] == "branca"
    assert config.regras_do_canal("danilo").read_text(encoding="utf-8") == "regras do canal antigo"
    assert depois["hotwords"]["danilo"] == antes["hotwords"]["danilo"]


# ---------------------------------------------------------------- padrões por tipo (premissas 1.7.2): só canal NOVO
def test_motorista_novo_nasce_com_2_longos_e_podcast_com_mais_sugestoes(limpo, cliente):
    from cortes_app import pipeline
    mot = cliente.post("/api/canais", json={"nome": "Corridas", "tipo": "motorista"}).json()
    assert mot["lote"]["longos"] == 2 and mot["lote"]["duracao_longa_min"] >= 65 and mot["lote"]["mais_sugestoes"] is False
    c = pipeline.cfg_do_lote({"canal": mot["id"]})
    assert c["cortes_longos"] == 2 and c["duracao_longa_min"] >= 65
    pod = cliente.post("/api/canais", json={"nome": "Papo", "tipo": "podcast"}).json()
    assert pod["lote"]["mais_sugestoes"] is True and pod["lote"]["longos"] == 0 and pod["lote"]["cortes"] == 8
    total, extras = canais.sugestoes(pod["lote"])
    assert total == canais.SUGESTOES_MAX and extras > 0
    vlog = cliente.post("/api/canais", json={"nome": "Dia a dia", "tipo": "vlog"}).json()
    assert vlog["lote"]["longos"] == 0 and vlog["lote"]["mais_sugestoes"] is False
    # a pessoa desliga: fica desligado (o que ela grava vale mais que o padrão do tipo)
    r = cliente.put(f"/api/canais/{pod['id']}", json={"lote": {"mais_sugestoes": False}}).json()
    assert r["lote"]["mais_sugestoes"] is False


def test_danilo_migrado_nao_muda_com_os_padroes_novos_do_tipo(limpo):
    arq = copy.deepcopy(ouro_canal.CFG_MINIMA)
    arq["cortes_longos"] = 1                                   # o que o PC antigo tinha gravado continua valendo
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_text(json.dumps(arq), encoding="utf-8")
    cfg = config.carregar()
    lt = canais.lote(cfg, "danilo")
    assert canais.tipo(cfg, "danilo") == "motorista"
    assert lt["longos"] == 1 and lt["mais_sugestoes"] is False and lt["cortes"] == 5
