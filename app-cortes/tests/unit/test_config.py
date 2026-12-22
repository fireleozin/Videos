"""config: aparência (identidade vinda de Configurações, faixas, tipos), booleanos, padrões do canal e migração."""
import copy
import json
import math

import pytest

from cortes_app import config as C

NOME, ARROBA = "Fulano Motorista", "@fulano_motora"      # identidade fictícia (nada de dados reais)


def ident(cfg):
    return C.aparencia({**C.PADRAO, **cfg})["identidade"]


# ---------------------------------------------------------------- regras fixas do canal (CLAUDE.md)
def test_padroes_do_canal():
    p = C.PADRAO
    assert p["cortes_por_lote"] == 5 and p["cortes_longos"] >= 2
    assert p["duracao_longa_min"] >= 65
    assert p["horarios"] == ["09:00", "12:00", "15:00", "18:00", "21:00"]
    assert p["usar_tela_final"] is False, "tela final é opcional e DESLIGADA por padrão"
    assert C.APARENCIA["marca_dagua"]["mostrar"] is False, "marca d'água DESLIGADA por padrão"
    assert p["desfocar_padrao"] is False
    assert p["cidade_clima"] is None, "repositório público: nenhuma cidade padrão"
    assert p["nome_canal"] == p["arroba"] == p["marca_dagua"] == "", "1.7.4: nada de provisório escrito na tela"


# ---------------------------------------------------------------- identidade
def test_nome_provisorio_nao_vai_para_o_video():
    assert ident({"aparencia": {"identidade": {"mostrar": True, "nome": "SEU CANAL", "arroba": "@seucanal"}}})[
        "mostrar"] is False
    assert ident({"aparencia": {"identidade": {"mostrar": True, "nome": "seu  canal ", "arroba": ""}}})[
        "mostrar"] is False


def test_identidade_vem_de_configuracoes():
    i = ident({"nome_canal": NOME, "arroba": ARROBA, "aparencia": {"identidade": {"mostrar": True, "nome": "",
                                                                                  "arroba": ""}}})
    assert (i["mostrar"], i["nome"], i["arroba"]) == (True, NOME, ARROBA)
    i = ident({"nome_canal": NOME, "arroba": ARROBA,
               "aparencia": {"identidade": {"mostrar": True, "nome": "Nome Antigo", "arroba": "@antigo"}}})
    assert (i["nome"], i["arroba"]) == (NOME, ARROBA), "Configurações manda (aparência antiga não sobrepõe)"


def test_identidade_migracao_e_vazios():
    i = ident({"nome_canal": "", "arroba": "", "aparencia": {"identidade": {"mostrar": True, "nome": "Fulano",
                                                                            "arroba": ARROBA}}})
    assert i["nome"] == "Fulano" and i["mostrar"] is True
    i = ident({"aparencia": {"identidade": {"mostrar": True, "nome": "Fulano", "arroba": ARROBA}}})
    assert (i["nome"], i["arroba"], i["mostrar"]) == ("Fulano", ARROBA, True)
    assert ident({"nome_canal": "", "arroba": "", "aparencia": {"identidade": {"mostrar": True, "nome": "",
                                                                               "arroba": ""}}})["mostrar"] is False
    assert ident({"nome_canal": "Fulano", "aparencia": {"identidade": {"mostrar": True}}})["mostrar"] is False
    assert ident({"nome_canal": "Fulano", "arroba": ARROBA,
                  "aparencia": {"identidade": {"mostrar": False}}})["mostrar"] is False
    assert ident({})["mostrar"] is False and ident({})["nome"] == ""


def test_identidade_provisoria_igual_a_tela():
    assert C.identidade_provisoria("Fulano", "seucanal")
    assert C.identidade_provisoria(" seu canal ", "@x")
    assert not C.identidade_provisoria("Fulano", ARROBA)
    assert C.identidade_provisoria("Fulano", "")


def test_carregar_migra_identidade(app_isolado):
    ap122 = copy.deepcopy(C.APARENCIA)
    ap122["identidade"].update(nome=NOME, arroba=ARROBA, mostrar=True)
    C.CONFIG_FILE.write_text(json.dumps({"aparencia": ap122, "nome_canal": "SEU CANAL", "arroba": "@seucanal"}))
    cfg = C.carregar()
    salvo = json.loads(C.CONFIG_FILE.read_text())
    assert cfg["nome_canal"] == NOME and salvo["nome_canal"] == NOME and salvo["arroba"] == ARROBA
    assert salvo["aparencia"]["identidade"]["nome"] == "" and salvo["aparencia"]["identidade"]["arroba"] == ""
    salvo["nome_canal"] = ""
    C.CONFIG_FILE.write_text(json.dumps(salvo))
    assert C.carregar()["nome_canal"] == "", "esvaziado depois da migração: não volta o nome velho"
    C.CONFIG_FILE.write_text(json.dumps({"aparencia": ap122, "nome_canal": "Outro Nome", "arroba": "@outro"}))
    cfg = C.carregar()
    assert cfg["nome_canal"] == "Outro Nome" and cfg["arroba"] == "@outro"


def test_carregar_sem_arquivo_e_estragado(app_isolado):
    assert C.carregar()["cortes_por_lote"] == 5
    C.CONFIG_FILE.write_text('{"cortes_por_lote": 3, "estra')
    cfg = C.carregar()
    assert isinstance(cfg, dict) and cfg.get("horarios") == C.PADRAO["horarios"]


def test_salvar_e_carregar(app_isolado):
    cfg = C.carregar()
    cfg["tema_interface"] = "grafite"
    C.salvar(cfg)
    assert C.carregar()["tema_interface"] == "grafite"
    assert not list(app_isolado.dados.glob("*.tmp")), "gravação atômica não deixa .tmp"


# ---------------------------------------------------------------- tipos e faixas da aparência
@pytest.mark.parametrize("valor,esperado", [
    (True, True), (False, False), ("false", False), ("False", False), (" FALSE ", False), ("não", False),
    ("Não", False), ("0", False), (0, False), (1, True), (2, True), (None, True), ("yes", True), ("no", False),
    ("talvez", True), (float("nan"), True), ([], True), ({}, True), ("desligada", False), ("ligado", True),
])
def test_booleano(valor, esperado):
    assert C._booleano(valor, True) is esperado


def test_faixas_e_arredondamento():
    u = copy.deepcopy(C.APARENCIA)
    u["legenda"].update(max_palavras=0, tamanho_pct=115.5)
    u["titulo"].update(pos_y_pct=1e9, largura_max_pct="-3", tamanho_pct="140,4")
    u["titulo"]["fundo"]["opacidade_pct"] = 250
    a = C.aparencia({"aparencia": u})
    assert a["legenda"]["max_palavras"] == 1 and a["legenda"]["tamanho_pct"] == 116
    assert (a["titulo"]["pos_y_pct"], a["titulo"]["largura_max_pct"], a["titulo"]["tamanho_pct"]) == (100, 20, 140)
    assert a["titulo"]["fundo"]["opacidade_pct"] == 100
    assert all(type(a["titulo"][k]) is int for k in ("tamanho_pct", "pos_y_pct", "pos_x_pct"))


@pytest.mark.parametrize("bloco,chave,valor,esperado", [
    ("legenda", "max_palavras", "3", 3), ("legenda", "max_palavras", 3.7, 4), ("legenda", "max_palavras", -5, 1),
    ("titulo", "tamanho_pct", None, 100), ("legenda", "cor", None, "#FFFFFF"), ("titulo", "pos_y_pct", 1e9, 100),
    ("titulo", "tamanho_pct", float("inf"), 100), ("titulo", "tamanho_pct", "abc", 100),
])
def test_tipos_estranhos_da_tela(bloco, chave, valor, esperado):
    u = copy.deepcopy(C.APARENCIA)
    u[bloco][chave] = valor
    assert C.aparencia({"aparencia": u})[bloco][chave] == esperado


def test_aparencia_gravada_volta_igual():
    """O que a tela grava (inclusive chaves novas) volta igual, só com os tipos certos."""
    ui = copy.deepcopy(C.APARENCIA)
    ui["memes"].update(cor_por_voz=True, comentarios=False, nova_lista=[1, 2])
    ui["legenda"].update(max_palavras=4, cor_outra_voz="#FF5FB4", estilo="karaoke")
    ui["titulo"]["fundo"].update(opacidade_pct=0, mostrar=False)
    ui["extra_top"] = {"qualquer": "coisa"}
    ap = C.aparencia({"aparencia": ui})
    assert ap["memes"]["nova_lista"] == [1, 2] and ap["extra_top"] == {"qualquer": "coisa"}
    assert ap["legenda"]["estilo"] == "karaoke" and ap["legenda"]["cor_outra_voz"] == "#FF5FB4"
    assert ap["titulo"]["fundo"]["opacidade_pct"] == 0 and ap["titulo"]["fundo"]["mostrar"] is False


@pytest.mark.parametrize("extra", [{"memes": None}, {"memes": "x"}, {"legenda": None}, {"identidade": None},
                                   {"marca_dagua": {"mostrar": "false"}}, {"memes": {"comentarios": "false",
                                                                                     "cor_por_voz": 0}}])
def test_blocos_estragados_nao_derrubam(extra):
    a = C.aparencia({"aparencia": extra})
    assert isinstance(a["memes"], dict) and isinstance(a["legenda"], dict) and isinstance(a["identidade"], dict)
    assert isinstance(a["marca_dagua"]["mostrar"], bool)
    if extra.get("marca_dagua"):
        assert a["marca_dagua"]["mostrar"] is False
    if isinstance(extra.get("memes"), dict):
        assert a["memes"]["comentarios"] is False and a["memes"]["cor_por_voz"] is False


def test_legado_sem_aparencia():
    assert C.aparencia({"zoom_cortes": "false"})["memes"]["zoom"] is False
    assert C.aparencia({"legenda_estilo": "inexistente"})["legenda"]["estilo"] == "padrao"


def test_estilos_prontos():
    for e in C.ESTILOS:
        ap = C.estilo(e["id"])
        assert ap["estilo"] == e["id"] and ap["titulo"]["fundo"]["cor"].startswith("#")
    assert not math.isnan(C.aparencia({})["titulo"]["tamanho_pct"])


def test_gravar_atomico_preso_nao_deixa_tmp(tmp_path, monkeypatch):
    import os
    alvo = tmp_path / "g" / "x.json"

    def preso(a, b):
        raise PermissionError(13, "preso")
    monkeypatch.setattr(os, "replace", preso)
    with pytest.raises(PermissionError):
        C.gravar_atomico(alvo, "{}")
    monkeypatch.undo()
    assert not list((tmp_path / "g").glob("*.tmp"))


def test_regras_do_canal():
    # 1.7.2: nenhum canal usa o regras.md do app (o do Danilo foi copiado para a pasta dele na migração)
    assert C.regras_do_canal("danilo") == C.DADOS / "canais" / "danilo" / "regras.md"
    assert C.regras_do_canal(None).parent.parent == C.DADOS / "canais"
    assert C.regras_do_canal("outro_canal").parent.name == "outro_canal"
    assert "_invalido" in str(C.regras_do_canal("../../etc"))


def test_tema_padrao_brasa_so_em_instalacao_nova(app_isolado):
    """1.7.1: instalação nova começa no Brasa; quem já tinha config sem ter escolhido tema continua no Faixa."""
    if C.CONFIG_FILE.exists():
        C.CONFIG_FILE.unlink()
    assert C.carregar()["tema_interface"] == "brasa"
    C.CONFIG_FILE.write_text('{"cortes_por_lote": 5}', encoding="utf-8")
    assert C.carregar()["tema_interface"] == "faixa"
    C.CONFIG_FILE.write_text('{"tema_interface": "grafite"}', encoding="utf-8")
    assert C.carregar()["tema_interface"] == "grafite"
