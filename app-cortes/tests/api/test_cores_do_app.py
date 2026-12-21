"""Cores do app (fundo claro, escuro ou igual ao Windows): a escolha no /api/config e a página que já sai com ela escrita,
para a janela não abrir com uma cor e trocar para outra."""
import json
import re

import pytest

from cortes_app import config, pagina_tela


def _html(cliente, rota="/"):
    r = cliente.get(rota)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.headers["cache-control"] == "no-cache", "a página guardada pelo navegador voltaria com a cor antiga"
    return re.search(r"<html[^>]*>", r.text)[0]


@pytest.fixture
def pagina(app_isolado, monkeypatch, tmp_path):
    """Um web/dist de mentira, com o index.html de verdade desta versão (o pacote pronto só muda na publicação)."""
    from cortes_app import servidor
    index = tmp_path / "dist com acentuação" / "index.html"
    index.parent.mkdir()
    index.write_text((config.BASE / "web" / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(servidor, "WEB", index.parent)
    return index


@pytest.fixture
def tela(pagina, cliente):
    if not any(getattr(r, "path", "") == "/{resto:path}" for r in cliente.app.routes):
        pytest.skip("sem web/dist nesta cópia")
    return cliente


def test_quem_ja_usava_continua_no_escuro(tela):
    """Atualizou e abriu: a mesma cor de ontem no fundo de ontem, sem pergunta."""
    d = tela.get("/api/config").json()
    assert d["fundo_interface"] == "escuro"
    assert _html(tela) == f'<html lang="pt-BR" data-tema="{d["tema_interface"]}" data-fundo-escolhido="escuro">'


def test_instalacao_nova_comeca_no_escuro(tela):
    config.CONFIG_FILE.unlink(missing_ok=True)
    assert _html(tela) == '<html lang="pt-BR" data-tema="brasa" data-fundo-escolhido="escuro">'


@pytest.mark.parametrize("fundo", ["claro", "windows", "escuro"])
def test_escolha_grava_e_a_proxima_abertura_ja_sai_certa(tela, fundo):
    r = tela.put("/api/config", json={"fundo_interface": fundo, "tema_interface": "grafite"})
    assert r.status_code == 200
    assert json.loads(config.CONFIG_FILE.read_text(encoding="utf-8-sig"))["fundo_interface"] == fundo
    assert _html(tela) == f'<html lang="pt-BR" data-tema="grafite" data-fundo-escolhido="{fundo}">'
    assert _html(tela, "/configuracoes?aba=sistema") == _html(tela), "abrir direto em outra tela é igual"


@pytest.mark.parametrize("fundo,esquema", [("claro", "light"), ("escuro", "dark"), ("windows", "light dark")])
def test_janela_ja_e_pintada_da_cor_certa_enquanto_o_resto_nao_chega(tela, fundo, esquema):
    """O primeiro <meta> do <head> diz ao navegador a cor da janela vazia; "light dark" = ele segue o Windows sozinho."""
    tela.put("/api/config", json={"fundo_interface": fundo})
    html = tela.get("/").text
    assert re.findall(r'<meta name="color-scheme" content="([^"]*)"', html) == [esquema]
    assert re.search(r"<head>\s*(<[^>]+>)", html)[1] == f'<meta name="color-scheme" content="{esquema}" />'


def test_trocar_so_o_fundo_nao_mexe_no_resto(tela):
    antes = tela.get("/api/config").json()
    tela.put("/api/config", json={"fundo_interface": "claro"})
    depois = tela.get("/api/config").json()
    assert {k for k in depois if depois[k] != antes.get(k)} == {"fundo_interface"}


@pytest.mark.parametrize("ruim", ["rosa", "", None, 3, ["claro"], {"a": 1}, '"><script>alert(1)</script>'])
def test_valor_estranho_vira_escuro_e_nunca_entra_na_pagina(tela, ruim):
    assert tela.put("/api/config", json={"fundo_interface": ruim}).status_code == 200
    assert tela.get("/api/config").json()["fundo_interface"] == "escuro"
    assert 'data-fundo-escolhido="escuro"' in _html(tela)


@pytest.mark.parametrize("valor", ['"><script>', ["claro"], {"a": 1}, None, 7])
def test_config_mexida_na_mao(tela, valor):
    """config.json editado por fora com lixo: a página abre, sem escrever nada do arquivo nela."""
    dados = json.loads(config.CONFIG_FILE.read_text(encoding="utf-8-sig"))
    dados.update(tema_interface=valor, fundo_interface=valor)
    config.CONFIG_FILE.write_text(json.dumps(dados), encoding="utf-8")
    assert _html(tela) == '<html lang="pt-BR">'


def test_config_ilegivel_a_pagina_abre_e_usa_o_que_o_navegador_lembra(tela):
    config.CONFIG_FILE.write_bytes(b"{ estragado")
    assert _html(tela) == '<html lang="pt-BR">'


def test_erro_na_cor_nunca_impede_o_app_de_abrir(tela, monkeypatch):
    def quebra(*a, **k):
        raise OSError("disco ocupado")
    monkeypatch.setattr(pagina_tela, "com_cores", quebra)
    assert _html(tela) == '<html lang="pt-BR">'


def test_so_o_primeiro_html_e_escrito():
    """Pacote de versão antiga (sem os atributos, com class no <html>) continua valendo."""
    velha = '<!doctype html><html lang="pt-BR" class="dark"><body><!-- <html lang="pt-BR"> --></body></html>'
    nova = pagina_tela.com_cores(velha, {"tema_interface": "painel", "fundo_interface": "claro"})
    assert nova.count("data-tema") == 1 and nova.count("color-scheme") == 0, "sem <head>, só os atributos"
    assert '<html lang="pt-BR" data-tema="painel" data-fundo-escolhido="claro" class="dark">' in nova
