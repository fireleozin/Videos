"""Rotas do servidor com TestClient: configuração, regras, aparência (corpos estranhos nunca dão 500), lotes
(lote sintético), biblioteca de cortes, proteção contra outros sites e caminhos maliciosos."""
import copy
import json

import pytest

from cortes_app import config, pipeline


def test_saude(cliente):
    r = cliente.get("/api/saude")
    assert r.status_code == 200 and r.json()["app"] == "estudio-de-cortes"


def test_rota_inexistente(cliente):
    assert cliente.get("/api/nao_existe").status_code == 404


def test_config_nao_devolve_a_chave(cliente):
    r = cliente.put("/api/config", json={"anthropic_api_key": "sk-teste-123", "tema_interface": "painel",
                                         "chave_que_nao_existe": 1, "acesso_claude": "hackeado"})
    assert r.status_code == 200
    d = cliente.get("/api/config").json()
    assert "anthropic_api_key" not in d and d["tem_chave"] is True
    assert d["tema_interface"] == "painel" and "chave_que_nao_existe" not in d
    assert d["acesso_claude"] == "assinatura", "valor inválido volta ao padrão"
    assert config.carregar()["anthropic_api_key"] == "sk-teste-123"
    cliente.put("/api/config", json={"anthropic_api_key": "-"})
    assert cliente.get("/api/config").json()["tem_chave"] is False


def test_regras_ficam_no_tmp(cliente, app_isolado):
    r = cliente.put("/api/regras", json={"texto": "# regras de teste"})
    assert r.status_code == 200
    assert cliente.get("/api/regras").json()["texto"] == "# regras de teste"
    arq = config.regras_do_canal("danilo")             # 1.7.2: as regras são do canal padrão, na pasta dele
    assert arq.read_text(encoding="utf-8") == "# regras de teste"
    assert config.REGRAS.read_text(encoding="utf-8") != "# regras de teste"
    assert str(arq).startswith(str(app_isolado.raiz)), "nunca grava no regras.md de verdade"
    assert cliente.put("/api/regras?canal=inexistente", json={"texto": "x"}).status_code == 400


def test_aparencia_put_da_tela_nova_nao_perde_o_nome(cliente):
    ap122 = copy.deepcopy(config.APARENCIA)
    ap122["identidade"].update(nome="Fulano Motorista", arroba="@fulano_motora", mostrar=True)
    config.CONFIG_FILE.write_text(json.dumps({"aparencia": ap122, "nome_canal": "SEU CANAL", "arroba": "@seucanal"}))
    a = cliente.get("/api/aparencia").json()
    a["identidade"].update(nome="", arroba="")
    a["legenda"]["cor_destaque"] = "#00E5FF"
    assert cliente.put("/api/aparencia", json=a).status_code == 200
    g = cliente.get("/api/aparencia").json()
    assert g["identidade"]["nome"] == "Fulano Motorista" and g["identidade"]["mostrar"] is True
    assert g["legenda"]["cor_destaque"] == "#00E5FF"
    assert config.carregar()["nome_canal"] == "Fulano Motorista"


@pytest.mark.parametrize("corpo", [{"identidade": None}, {"legenda": None}, {"memes": "x"}, [], "texto", {}, 5])
def test_aparencia_corpos_estranhos(cliente, corpo):
    r = cliente.put("/api/aparencia", json=corpo)
    assert r.status_code in (200, 400), r.text
    assert cliente.get("/api/aparencia").status_code == 200


def test_aparencia_json_estragado(cliente):
    r = cliente.put("/api/aparencia", content=b"{estragado", headers={"content-type": "application/json"})
    assert r.status_code == 400


def test_estilos(cliente):
    r = cliente.get("/api/aparencia/estilos")
    assert r.status_code == 200 and {e["id"] for e in r.json()} >= {"padrao", "neon"}
    assert cliente.get("/api/aparencia/avatar").status_code == 404


def test_avatar(cliente, app_isolado):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (300, 200), (200, 30, 30)).save(buf, "PNG")
    r = cliente.post("/api/aparencia/avatar", files={"arquivo": ("foto ção.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200, r.text
    assert (config.MARCA / "avatar.png").exists() and str(config.MARCA).startswith(str(app_isolado.raiz))
    assert cliente.get("/api/aparencia").json()["identidade"]["avatar_url"].startswith("/api/aparencia/avatar")
    r = cliente.post("/api/aparencia/avatar", files={"arquivo": ("x.png", b"nao sou imagem", "image/png")})
    assert r.status_code == 400


# ---------------------------------------------------------------- segurança
def test_outro_site_recebe_403(cliente):
    r = cliente.put("/api/config", json={"tema_interface": "faixa"}, headers={"Origin": "http://evil.com"})
    assert r.status_code == 403
    r = cliente.post("/api/memes/baixar", json={"ids": ["x"]}, headers={"Origin": "https://127.0.0.1.evil.com"})
    assert r.status_code == 403


def test_formato_de_pedido_nao_aceito(cliente):
    r = cliente.put("/api/config", content=b"tema=x", headers={"content-type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415


def test_host_desconhecido_dns_rebinding():
    from fastapi.testclient import TestClient
    from cortes_app import servidor
    c = TestClient(servidor.app, base_url="http://site-malicioso.com")
    assert c.get("/api/saude").status_code == 400


# ---------------------------------------------------------------- lotes
def test_lotes_lista_e_detalhe(cliente, lote_sintetico):
    lote = lote_sintetico()
    r = cliente.get("/api/lotes")
    assert r.status_code == 200 and [x["id"] for x in r.json()] == [lote.id]
    d = cliente.get(f"/api/lotes/{lote.id}").json()
    assert len(d["plano"]["cortes"]) == 5 and d["videos"][0]["nome"] == "GH010581.MP4"
    assert d["prontos"] == [] and d["originais_apagados"] is False
    assert cliente.get(f"/api/video?lote={lote.id}&video=V1").status_code == 200
    assert cliente.get(f"/api/video?lote={lote.id}&video=V9").status_code == 404


@pytest.mark.parametrize("lote", ["%2E%2E", "..%2Fdados", "nao_existe", "a b", "x%2F..%2F..", "l1.json"])
def test_lote_invalido(cliente, lote):
    assert cliente.get(f"/api/lotes/{lote}").status_code == 404


def test_arquivo_do_lote_nao_sai_da_pasta(cliente, lote_sintetico, app_isolado):
    lote = lote_sintetico()
    (app_isolado.dados / "segredo.txt").write_text("x")
    for c in ["../../segredo.txt", "..%2F..%2Fsegredo.txt", "entrada/../../../segredo.txt", "nao_existe.mp4"]:
        assert cliente.get(f"/api/lotes/{lote.id}/arquivo/{c}").status_code == 404, c
    assert cliente.get(f"/api/lotes/{lote.id}/arquivo/entrada/GH010581.MP4").status_code == 200


def test_salvar_plano_preserva_campos_do_servidor(cliente, lote_sintetico):
    lote = lote_sintetico()
    plano = pipeline.ler(lote.id, "plano.json")
    plano["cortes"][0]["arquivo"] = "/caminho/real.mp4"
    pipeline.gravar(lote.id, "plano.json", plano)
    novo = cliente.get(f"/api/lotes/{lote.id}").json()["plano"]
    novo["cortes"][0]["titulo_gancho"] = "Novo gancho"
    novo["cortes"][0]["arquivo"] = "C:/Windows/system32/x.mp4"        # a tela não manda nisso
    r = cliente.put(f"/api/lotes/{lote.id}/plano", json=novo)
    assert r.status_code == 200, r.text
    salvo = pipeline.ler(lote.id, "plano.json")
    assert salvo["cortes"][0]["titulo_gancho"] == "Novo gancho"
    assert salvo["cortes"][0]["arquivo"] == "/caminho/real.mp4"
    assert cliente.put(f"/api/lotes/{lote.id}/plano", json={"modo": "edicao"}).status_code == 400


def test_lote_ocupado_nao_edita_nem_apaga(cliente, lote_sintetico):
    lote = lote_sintetico()
    pipeline.status(lote.id, "renderizando", 0.3, "Vídeo 1 de 5", pid=__import__("os").getpid())
    plano = cliente.get(f"/api/lotes/{lote.id}").json()["plano"]
    assert cliente.put(f"/api/lotes/{lote.id}/plano", json=plano).status_code == 409
    assert cliente.delete(f"/api/lotes/{lote.id}").status_code == 409
    a = cliente.get("/api/atividade").json()
    assert a["trabalhos"] and a["trabalhos"][0]["tipo"] == "renderizacao" and a["trabalhos"][0]["total"] == 5


def test_editar_e_apagar_lote(cliente, lote_sintetico):
    lote = lote_sintetico()
    assert cliente.put(f"/api/lotes/{lote.id}", json={"postar_em": "amanhã"}).status_code == 400
    assert cliente.put(f"/api/lotes/{lote.id}", json={"nome": "Sexta", "postar_em": "2026-12-18"}).status_code == 200
    dados = pipeline.ler(lote.id, "lote.json")
    assert dados["nome"] == "Sexta" and dados["postar_em"] == "2026-12-18"
    assert cliente.delete(f"/api/lotes/{lote.id}").status_code == 200
    assert not lote.pasta.exists()


def test_criar_lote_nao_dispara_processo_com_erro(cliente, monkeypatch, tmp_path):
    disparos = []
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a: disparos.append(a) or 4242)
    assert cliente.post("/api/lotes", json={}).status_code == 400
    assert cliente.post("/api/lotes", json={"caminhos": [str(tmp_path / "nao_existe.mp4")]}).status_code == 400
    v = tmp_path / "pasta com espaço" / "vídeo ção.mp4"
    v.parent.mkdir()
    v.write_bytes(b"x")
    assert cliente.post("/api/lotes", json={"caminhos": [str(v)], "canal": "outro"}).status_code == 400
    r = cliente.post("/api/lotes", json={"caminhos": [str(v)], "nome": "teste"})
    assert r.status_code == 200 and disparos and disparos[0][0] == "analisar"
    assert pipeline.ler(r.json()["id"], "lote.json")["arquivos"] == [str(v)]


def test_biblioteca_de_cortes(cliente, lote_sintetico):
    lote = lote_sintetico()
    plano = pipeline.ler(lote.id, "plano.json")
    pronto = lote.pasta / "prontos" / "18h00_C1_x.mp4"
    pronto.write_bytes(b"x")
    plano["cortes"][0].update(arquivo=str(pronto), duracao_final=70.0, horario="18:00", descricao_final="desc")
    pipeline.gravar(lote.id, "plano.json", plano)
    lista = cliente.get("/api/cortes").json()
    assert len(lista) == 1 and lista[0]["item_id"] == "C1" and lista[0]["duracao"] == 70.0
    assert cliente.get("/api/cortes?busca=nada_disso").json() == []
    r = cliente.put(f"/api/cortes/{lote.id}/C1", json={"postado_em": {"tiktok": True}, "descricao": "nova"})
    assert r.status_code == 200
    item = cliente.get("/api/cortes").json()[0]
    assert item["postado_em"]["tiktok"] is True and item["postado"] is False and item["descricao"] == "nova"
    assert cliente.put(f"/api/cortes/{lote.id}/C99", json={}).status_code == 404


def test_eventos_e_limpeza(cliente):
    assert cliente.get("/api/eventos").status_code == 200
    r = cliente.get("/api/limpeza")
    assert r.status_code == 200
