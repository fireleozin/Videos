"""1.7.2 (correções dos críticos e do agente de premissas): config ilegível nunca apaga os canais, migração pela
metade não fica como completa, config estranha não derruba o app, tipo do canal migrado, canal apagado com lote
rodando, horários, referências antigas do Danilo, instalação nova "Sem IA", pacote num PC novo, Novidades."""
import copy
import json
import os

import pytest

import ouro_canal
from cortes_app import canais, config


@pytest.fixture
def limpo(app_isolado):
    import shutil
    shutil.rmtree(config.DADOS / "canais", ignore_errors=True)
    config.CONFIG_FILE.unlink(missing_ok=True)
    yield app_isolado


def _gravar_cfg(arq, bom=False):
    config.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_bytes(json.dumps(arq, ensure_ascii=False).encode("utf-8-sig" if bom else "utf-8"))


def _disco():
    return json.loads(config.CONFIG_FILE.read_text(encoding="utf-8-sig"))


DANILO = {"canais": [{"id": "danilo", "nome": "Danilo (motorista de app)"}], "canal_padrao": "danilo",
          "nome_canal": "DANILO"}


# ---------------------------------------------------------------- 1. config ilegível
def test_config_com_bom_e_lida(limpo):
    _gravar_cfg(DANILO, bom=True)
    cfg = config.carregar()
    assert [c["id"] for c in canais.lista(cfg)] == ["danilo"] and not cfg.get("_config_ilegivel")
    assert _disco()["versao_canais"] == 1          # migrou e gravou


@pytest.mark.parametrize("bruto", [b'{"canais": [', b"[1, 2]", b"\xff\xfe\x00lixo"])
def test_config_ilegivel_nunca_e_gravada_por_cima(limpo, bruto):
    config.CONFIG_FILE.write_bytes(bruto)
    cfg = config.carregar()
    assert cfg["_config_ilegivel"] is True and "versao_canais" not in cfg
    cfg["tema_interface"] = "grafite"
    with pytest.raises(config.ConfigIlegivel):
        config.salvar(cfg)
    assert config.CONFIG_FILE.read_bytes() == bruto        # nada mudou no disco


def test_config_presa_pelo_antivirus_nao_vira_padrao(limpo, monkeypatch):
    _gravar_cfg(DANILO)
    original = type(config.CONFIG_FILE).read_text

    def preso(self, *a, **k):
        if self == config.CONFIG_FILE:
            raise PermissionError("arquivo em uso por outro processo")
        return original(self, *a, **k)
    with monkeypatch.context() as m:
        m.setattr(type(config.CONFIG_FILE), "read_text", preso)
        m.setattr(config.time, "sleep", lambda s: None)
        cfg = config.carregar()
        assert cfg["_config_ilegivel"] is True
        with pytest.raises(config.ConfigIlegivel):
            config.salvar(cfg)
    assert json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))["canais"][0]["id"] == "danilo"


def test_api_responde_503_e_nao_grava_com_config_ilegivel(limpo, cliente):
    config.CONFIG_FILE.write_bytes(b'{"canais": [')
    r = cliente.put("/api/config", json={"tema_interface": "grafite"})
    assert r.status_code == 503 and "config" in r.json()["detail"].lower()
    r = cliente.post("/api/canais", json={"nome": "Novo"})
    assert r.status_code == 503
    assert config.CONFIG_FILE.read_bytes() == b'{"canais": ['


def test_instalacao_nova_nasce_migrada_e_sem_ia(limpo):
    cfg = config.carregar()
    assert cfg["versao_canais"] == 1 and cfg["acesso_claude"] == "offline"
    assert "versao_canais" not in config.PADRAO
    config.salvar(cfg)
    assert _disco()["versao_canais"] == 1 and _disco()["acesso_claude"] == "offline"
    assert _disco().get("versao_instalada") == cfg["versao_instalada"]


def test_quem_ja_usava_continua_na_assinatura(limpo):
    _gravar_cfg(DANILO)
    assert config.carregar()["acesso_claude"] == "assinatura"
    _gravar_cfg(dict(DANILO, acesso_claude="api"))
    assert config.carregar()["acesso_claude"] == "api"
    assert not config.carregar().get("versao_instalada")      # não é instalação nova: vê o histórico de Novidades


# ---------------------------------------------------------------- 2. migração pela metade
def test_copia_das_regras_falha_nao_marca_migrado_e_tenta_de_novo(limpo):
    config.REGRAS.write_text("# Regras do Danilo: ação é reação\n", encoding="utf-8")
    _gravar_cfg(DANILO)
    (config.DADOS / "canais").write_text("bloqueio")          # a pasta não pode ser criada
    cfg = config.carregar()
    assert "versao_canais" not in cfg
    # enquanto a cópia não deu certo, as regras do canal legado continuam as do regras.md do app
    assert canais.regras_texto("danilo", "Danilo", cfg).startswith("# Regras do Danilo")
    cfg["tema_interface"] = "brasa"
    config.salvar(cfg)                                       # qualquer tela salva no meio
    assert "versao_canais" not in _disco() and _disco()["canais"][0]["id"] == "danilo"
    (config.DADOS / "canais").unlink()
    cfg = config.carregar()
    assert cfg["versao_canais"] == 1 and _disco()["versao_canais"] == 1
    assert config.regras_do_canal("danilo").read_text(encoding="utf-8").startswith("# Regras do Danilo")


def test_regras_reserva_so_para_o_canal_legado(limpo):
    config.REGRAS.write_text("regras antigas", encoding="utf-8")
    cfg = {"canais": [{"id": "a"}, {"id": "b"}], "canal_legado": "a"}
    assert canais.regras_texto("a", "A", cfg) == "regras antigas"
    assert canais.regras_texto("b", "B", cfg).startswith("# Regras do canal B")


# ---------------------------------------------------------------- 3. config estranha não derruba o app
@pytest.mark.parametrize("arq", [
    {"canais": [{"id": "danilo"}], "versao_canais": "abc"},
    {"canais": [{"id": 5, "nome": "cinco"}, {"id": "danilo"}]},
    {"canais": {"danilo": {}}},
    {"canais": [{"id": "danilo"}], "temas": ["x"]},
])
def test_config_estranha_migra_sem_erro(limpo, arq):
    _gravar_cfg(arq)
    cfg = config.carregar()
    assert not cfg.get("_config_ilegivel")
    assert all(isinstance(c["id"], str) for c in canais.lista(cfg)) and canais.canal(cfg, "danilo") is not None
    assert cfg["versao_canais"] == 1


def test_erro_inesperado_na_migracao_nao_derruba_nem_grava(limpo, monkeypatch):
    _gravar_cfg(DANILO)
    antes = config.CONFIG_FILE.read_bytes()

    def explode(arq):
        arq["canais"] = []                    # mexeu no meio e quebrou: nada disso pode ficar
        raise KeyError("inesperado")
    monkeypatch.setattr(canais, "migrar", explode)
    cfg = config.carregar()
    assert cfg["_config_ilegivel"] is True and canais.canal(cfg, "danilo") is not None
    with pytest.raises(config.ConfigIlegivel):
        config.salvar(cfg)
    assert config.CONFIG_FILE.read_bytes() == antes


def test_lista_so_aceita_id_texto():
    assert canais.lista({"canais": [{"id": 5}, {"id": ""}, {"id": "ok"}, "x", None]}) == [{"id": "ok"}]
    assert canais.lista({"canais": {"a": {}}}) == []


# ---------------------------------------------------------------- 4. tipo do canal migrado
@pytest.mark.parametrize("cid,tema,tipo", [
    ("danilo", "auto", "motorista"), ("danilo", "generico", "motorista"), ("danilo", None, "motorista"),
    ("outro", "motorista", "motorista"), ("outro", "auto", "vlog"), ("outro", None, "vlog"),
])
def test_tipo_migrado(limpo, cid, tema, tipo):
    arq = {"canais": [{"id": cid, "nome": cid}]}
    if tema:
        arq["temas"] = {cid: tema}
    _gravar_cfg(arq)
    cfg = config.carregar()
    assert canais.tipo(cfg, cid) == tipo
    if tema:
        assert canais.tema(cfg, cid) == tema            # a seleção sem IA continua com o tema que tinha


# ---------------------------------------------------------------- 5. canal apagado com lote rodando
def test_lote_de_canal_que_nao_existe_vai_para_o_legado():
    cfg = {"canais": [{"id": "a"}, {"id": "b"}], "canal_padrao": "b", "canal_legado": "a"}
    assert canais.canal_do_lote({"canal": "fantasma"}, cfg) == "a"
    assert canais.canal_do_lote({}, cfg) == "a"
    assert canais.canal_do_lote({"canal": "b"}, cfg) == "b"
    assert canais.canal_do_lote({"canal": "x"}, {"canais": [{"id": "b"}], "canal_padrao": "b"}) == "b"
    # referência de canal apagado continua dele (nunca vale para outro canal)
    assert canais.canal_da_ref({"canal": "fantasma"}, cfg) == "fantasma"


def test_gravar_lote_preserva_o_canal_do_disco(limpo):
    from cortes_app import pipeline
    config.carregar()
    lote = pipeline.criar_lote([], [], "teste", canal="meu_canal")
    copia = pipeline.ler(lote, "lote.json")             # o processo tem esta cópia na memória
    pipeline.trocar_canal_do_lote(lote, "outro")         # o canal foi apagado e o lote mudou de dono
    copia["nome"] = "x"
    pipeline.gravar_lote(lote, copia)
    assert pipeline.ler(lote, "lote.json")["canal"] == "outro"


def test_apagar_canal_com_lote_rodando_ou_na_fila_da_409(limpo, cliente):
    from cortes_app import fila, pipeline
    a = cliente.post("/api/canais", json={"nome": "A"}).json()["id"]
    lote = pipeline.criar_lote([], [], "teste", canal=a)
    pipeline.status(lote, "transcrevendo", 0.3, "Ouvindo", pid=os.getpid())
    r = cliente.delete(f"/api/canais/{a}")
    assert r.status_code == 409 and "processado" in r.json()["detail"]
    assert cliente.get(f"/api/canais/{a}/detalhes").json()["ocupado"]
    pipeline.status(lote, "revisao", 1, "Pronto para você revisar")
    d = fila._ler()
    d["itens"].append({"lote": lote, "etapa": "analisar"})
    fila._gravar(d)
    r = cliente.delete(f"/api/canais/{a}")
    assert r.status_code == 409 and "fila da noite" in r.json()["detail"]
    fila._gravar({"itens": [], "rodando": None})
    assert cliente.delete(f"/api/canais/{a}").status_code == 200
    assert pipeline.ler(lote, "lote.json")["canal"] == "meu_canal"


def test_detalhes_diz_se_a_serie_esta_ligada(limpo, cliente):
    a = cliente.post("/api/canais", json={"nome": "A"}).json()["id"]
    assert cliente.get(f"/api/canais/{a}/detalhes").json()["serie_ligada"] is False
    cfg = config.carregar()
    canais.canal(cfg, a)["selo_serie"] = {"ligado": True, "texto": "DIA {n}"}
    config.salvar(cfg)
    assert cliente.get(f"/api/canais/{a}/detalhes").json()["serie_ligada"] is True


# ---------------------------------------------------------------- 6. horários
@pytest.mark.parametrize("horarios,esperado", [
    ("18:00", canais.HORARIOS_PADRAO), (["18:00", "x"], canais.HORARIOS_PADRAO), (None, canais.HORARIOS_PADRAO),
    (["21:00", "09:00", "21:00"], ["09:00", "21:00"]),
])
def test_horarios_migrados(limpo, horarios, esperado):
    arq = copy.deepcopy(DANILO)
    if horarios is not None:
        arq["horarios"] = horarios
    _gravar_cfg(arq)
    cfg = config.carregar()
    assert canais.lote(cfg, "danilo")["horarios"] == esperado


def test_lote_ignora_horarios_estragados():
    cfg = {"canais": [{"id": "a", "lote": {"horarios": "18:00"}}]}
    assert canais.lote(cfg, "a")["horarios"] == canais.HORARIOS_PADRAO


# ---------------------------------------------------------------- 7. referências antigas do Danilo
def test_semear_ignora_e_apaga_referencias_antigas_do_danilo(app_isolado, monkeypatch, tmp_path):
    from cortes_app import referencias
    base = tmp_path / "app"
    (base / "referencias_iniciais").mkdir(parents=True)
    (base / "referencias_iniciais" / "danilo_meta.json").write_text(json.dumps({"id": "danilo_meta", "nome": "x"}))
    (base / "referencias_iniciais" / "geral.json").write_text(json.dumps({"id": "geral", "nome": "Geral"}))
    monkeypatch.setattr(config, "BASE", base)
    assert referencias.semear() == 1
    assert [r["id"] for r in referencias.listar()] == ["geral"]
    assert not (base / "referencias_iniciais" / "danilo_meta.json").exists()


# ---------------------------------------------------------------- premissas
def test_trocar_o_tipo_limpa_o_tema_escolhido_a_mao(limpo, cliente):
    cfg = config.carregar()
    cfg["temas"] = {"meu_canal": "motorista"}
    config.salvar(cfg)
    cliente.put("/api/canais/meu_canal", json={"tipo": "podcast"})
    cfg = config.carregar()
    assert "meu_canal" not in cfg["temas"] and canais.tema(cfg, "meu_canal") == "generico"


def _pacote_de(cliente, nome="Viagem", tipo="motorista"):
    from cortes_app import pacote_canal
    cid = cliente.post("/api/canais", json={"nome": nome, "tipo": tipo}).json()["id"]
    zipb, _ = pacote_canal.exportar(cid)
    return cid, zipb


def test_importar_num_pc_novo_nao_muda_o_padrao_do_codigo(limpo, cliente):
    from cortes_app import pacote_canal
    _, zipb = _pacote_de(cliente)
    config.CONFIG_FILE.unlink()
    pacote_canal.importar(zipb)
    assert [c["id"] for c in config.PADRAO["canais"]] == ["meu_canal"]


def test_pacote_num_pc_novo_substitui_o_meu_canal_vazio(limpo, cliente):
    from cortes_app import pacote_canal
    cid, zipb = _pacote_de(cliente)
    config.CONFIG_FILE.unlink()                                  # outro PC, instalação nova
    res = pacote_canal.resumo(zipb)
    assert res["sugerir_padrao"] and res["substitui_meu_canal"]
    r = pacote_canal.importar(zipb)                              # sem marcar "usar como padrão"
    assert r["padrao"] and r["removido"] == "meu_canal"
    cfg = config.carregar()
    assert [c["id"] for c in canais.lista(cfg)] == [cid] and canais.canal_padrao(cfg) == cid
    assert canais.canal_legado(cfg) == cid


def test_pacote_nao_tira_canal_com_lote_nem_renomeado(limpo, cliente):
    from cortes_app import pacote_canal, pipeline
    cid, zipb = _pacote_de(cliente)
    config.CONFIG_FILE.unlink()
    config.carregar()
    lote = pipeline.criar_lote([], [], "teste", canal="meu_canal")
    pipeline.status(lote, "revisao", 1, "ok")
    res = pacote_canal.resumo(zipb)
    assert not res["sugerir_padrao"] and not res["substitui_meu_canal"]
    r = pacote_canal.importar(zipb)
    assert not r["padrao"] and not r["removido"]
    assert {c["id"] for c in canais.lista(config.carregar())} == {"meu_canal", cid}
    # renomeado (boas-vindas) e sem lote: sugere padrão, mas não apaga
    import shutil
    shutil.rmtree(config.LOTES / lote)
    config.CONFIG_FILE.unlink()
    cliente.put("/api/canais/meu_canal", json={"nome": "Canal da Ana"})
    res = pacote_canal.resumo(zipb)
    assert res["sugerir_padrao"] and not res["substitui_meu_canal"]


def test_versao_instalada_so_na_instalacao_nova(limpo, cliente):
    from cortes_app import atualizacao
    j = cliente.get("/api/sistema").json()
    assert j["versao_instalada"] == atualizacao.instalada().get("versao")


def test_boas_vindas_grava_nome_tipo_e_nome_liberado(limpo, cliente):
    r = cliente.post("/api/boas-vindas", json={"nome_canal": "Receitas da Ana", "tipo": "vlog", "seu_nome": "Ana"})
    assert r.status_code == 200, r.text
    cfg = config.carregar()
    c = canais.canal(cfg, "meu_canal")
    assert c["nome"] == "Receitas da Ana" and c["tipo"] == "vlog" and "Ana" in c["nomes_liberados"]
    assert cfg["boas_vindas"] == "feita"
    assert cliente.get("/api/boas-vindas").json()["mostrar"] is False


def test_boas_vindas_so_na_primeira_abertura(limpo, cliente, app_isolado):
    assert cliente.get("/api/boas-vindas").json()["mostrar"] is True
    assert cliente.post("/api/boas-vindas", json={"pular": True}).status_code == 200
    assert cliente.get("/api/boas-vindas").json()["mostrar"] is False
    # PC antigo (o do Danilo): nunca
    _gravar_cfg(ouro_canal.CFG_MINIMA)
    assert cliente.get("/api/boas-vindas").json()["mostrar"] is False


# ---------------------------------------------------------------- tipo Motorista: placas desfocadas por padrão
def test_canal_motorista_novo_nasce_com_placas_desfocadas(limpo, cliente):
    from cortes_app import canal_opcoes, pipeline
    ids = {t: cliente.post("/api/canais", json={"nome": f"Canal {t}", "tipo": t}).json()["id"]
           for t in ("motorista", "vlog", "podcast")}
    cfg = config.carregar()
    assert canal_opcoes.valor(cfg, ids["motorista"], "desfocar_placas") is True
    assert canal_opcoes.valor(cfg, ids["vlog"], "desfocar_placas") is False
    assert canal_opcoes.valor(cfg, ids["podcast"], "desfocar_placas") is False
    assert pipeline.cfg_do_lote({"canal": ids["motorista"]})["desfocar_placas"] is True
    # rostos de passageiros continuam escolha por vídeo (como no canal do Danilo): nada liga sozinho
    assert pipeline.cfg_do_lote({"canal": ids["motorista"]})["desfocar_padrao"] is False
    # quem desliga à mão fica desligado
    cliente.put(f"/api/canais/{ids['motorista']}/opcoes", json={"desfocar_placas": False})
    assert canal_opcoes.valor(config.carregar(), ids["motorista"], "desfocar_placas") is False


def test_danilo_migrado_continua_igual_com_o_padrao_novo(limpo):
    from cortes_app import canal_opcoes
    _gravar_cfg(dict(DANILO, canais=[{"id": "danilo", "nome": "D", "desfocar_placas": False}]))
    cfg = config.carregar()
    assert canal_opcoes.valor(cfg, "danilo", "desfocar_placas") is False     # o que ele escolheu fica
    _gravar_cfg(DANILO)
    assert canal_opcoes.valor(config.carregar(), "danilo", "desfocar_placas") is True
