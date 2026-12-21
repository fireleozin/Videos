"""1.7.2 — chaves protegidas no D: (arquivo protegido em dados/, DPAPI no Windows; modo de teste marcado fora dele).

Confere: gravar/ler, a migração do texto puro (config.json, dados/voz/segredos.json, github_token.txt) que só apaga
depois de conferir, que nada se perde se a gravação ou a conferência falhar, o arquivo ilegível (perfil do Windows
trocado) pedindo a chave de novo sem perder o resto, e que a API, o diagnóstico e o pacote nunca levam segredos.
"""
import json
import os

import pytest

from cortes_app import atualizacao, config, diagnostico, segredos

CHAVE = "sk-" + "ant-api03-TESTE-protegida-1234567890-WXYZ"
CHAVE_EL = "sk_" + "0123456789abcdef0123456789abcdef"
TOKEN_GH = "github_pat_" + "TESTE1234567890abcdefghijklmnop"


@pytest.fixture
def isolado(app_isolado, monkeypatch):
    monkeypatch.setattr(atualizacao, "ARQ_CHAVE", app_isolado.raiz / "github_token.txt")
    segredos._estado.update(erro=None, migracao=None)
    return app_isolado


def _bruto_config() -> dict:
    return json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))


def test_grava_le_e_nunca_em_texto_puro(isolado):
    segredos.definir(segredos.ANTHROPIC, CHAVE)
    assert segredos.ler(segredos.ANTHROPIC) == CHAVE
    texto = segredos.arquivo().read_text(encoding="utf-8")
    assert CHAVE not in texto
    env = json.loads(texto)
    assert env["formato"] == segredos.FORMATO
    if os.name != "nt":                              # fora do Windows: modo de teste claramente marcado
        assert env["modo"] == segredos.MODO_TESTE and "NÃO É SEGURO" in env["aviso"]
        assert segredos.estado()["protegido"] is False
    segredos.definir(segredos.ANTHROPIC, None)
    assert segredos.ler(segredos.ANTHROPIC) is None


def test_gravacao_atomica_sem_sobras(isolado):
    for i in range(5):
        segredos.definir(segredos.ANTHROPIC, CHAVE + str(i))
    assert segredos.ler(segredos.ANTHROPIC) == CHAVE + "4"
    assert not [p for p in config.DADOS.iterdir() if p.name.endswith(".tmp")]


def test_config_salvar_leva_a_chave_para_o_arquivo_protegido(isolado):
    cfg = config.carregar()
    cfg["anthropic_api_key"] = CHAVE
    config.salvar(cfg)
    assert "anthropic_api_key" not in _bruto_config()             # nunca no config.json
    assert config.carregar()["anthropic_api_key"] == CHAVE          # quem lê a config continua achando a chave
    # salvar uma config sem a chave (ou com vazio) NUNCA apaga a chave guardada
    cfg2 = config.carregar()
    cfg2["anthropic_api_key"] = ""
    config.salvar(cfg2)
    config.salvar({k: v for k, v in config.carregar().items() if k != "anthropic_api_key"})
    assert config.carregar()["anthropic_api_key"] == CHAVE
    config.remover_chave()
    assert config.carregar()["anthropic_api_key"] == ""


def _texto_puro_antigo(isolado):
    cfg = _bruto_config()
    cfg["anthropic_api_key"] = CHAVE
    config.CONFIG_FILE.write_text(json.dumps(cfg), encoding="utf-8")
    voz = config.DADOS / "voz" / "segredos.json"
    voz.parent.mkdir(parents=True, exist_ok=True)
    voz.write_text(json.dumps({"chave": CHAVE_EL, "voicestudio": {"url": "http://127.0.0.1:3900", "chave": "vs-chave-123456"}}),
                   encoding="utf-8")
    atualizacao.ARQ_CHAVE.write_text(TOKEN_GH + "\n", encoding="utf-8")
    return voz


def test_migracao_completa(isolado):
    voz = _texto_puro_antigo(isolado)
    # antes de migrar, tudo continua funcionando pelo texto puro
    assert config.carregar()["anthropic_api_key"] == CHAVE
    assert atualizacao.chave() == TOKEN_GH
    from cortes_app import voz_elevenlabs as el
    assert el._chave() == CHAVE_EL
    # salvar a config com a migração pendente não perde a chave em texto puro
    config.salvar(config.carregar())
    assert _bruto_config()["anthropic_api_key"] == CHAVE
    r = segredos.migrar()
    assert sorted(r["migrados"]) == sorted([segredos.ANTHROPIC, segredos.VOZ, segredos.GITHUB]) and not r["erro"]
    # texto puro apagado; nenhum backup em texto ficou para trás
    assert "anthropic_api_key" not in _bruto_config()
    assert not voz.exists() and not atualizacao.ARQ_CHAVE.exists()
    for p in config.DADOS.rglob("*"):
        if p.is_file():
            conteudo = p.read_bytes()
            for s in (CHAVE, CHAVE_EL, TOKEN_GH):
                assert s.encode() not in conteudo, p
    # tudo lido do arquivo protegido
    assert config.carregar()["anthropic_api_key"] == CHAVE
    assert atualizacao.chave() == TOKEN_GH
    assert el._chave() == CHAVE_EL and el.estado()["tem_chave"]
    from cortes_app import voz_voicestudio as vs
    assert vs.estado()["tem_chave"]
    # rodar de novo não faz nada
    assert segredos.migrar()["migrados"] == []


def test_migracao_nao_apaga_se_a_gravacao_falhar(isolado, monkeypatch):
    voz = _texto_puro_antigo(isolado)

    def falha(_d):
        raise segredos.ErroSegredos(segredos.MSG_GRAVAR)
    monkeypatch.setattr(segredos, "_gravar_disco", falha)
    r = segredos.migrar()
    assert r["erro"] and r["migrados"] == []
    assert _bruto_config()["anthropic_api_key"] == CHAVE and voz.exists() and atualizacao.ARQ_CHAVE.exists()
    assert config.carregar()["anthropic_api_key"] == CHAVE


def test_migracao_nao_apaga_se_a_conferencia_falhar(isolado, monkeypatch):
    _texto_puro_antigo(isolado)
    original = segredos._ler_disco

    def le_errado(usar_cache=True):
        d = original(usar_cache)
        return dict(d, **{segredos.ANTHROPIC: "outra-coisa"}) if not usar_cache else d
    monkeypatch.setattr(segredos, "_ler_disco", le_errado)
    r = segredos.migrar()
    assert r["erro"] and segredos.ANTHROPIC not in r["migrados"]
    assert _bruto_config()["anthropic_api_key"] == CHAVE              # o texto puro continua valendo


def test_arquivo_ilegivel_pede_a_chave_de_novo_sem_perder_o_resto(isolado, cliente):
    cliente.put("/api/canais/danilo/hashtags", json={"hashtags": "#teste"})
    segredos.definir(segredos.ANTHROPIC, CHAVE)
    # simula o Windows recusando (perfil recriado): o conteúdo cifrado deixa de abrir
    env = json.loads(segredos.arquivo().read_text(encoding="utf-8"))
    env["dados"] = "@@@não-é-base64@@@"
    segredos.arquivo().write_text(json.dumps(env), encoding="utf-8")
    assert config.carregar()["anthropic_api_key"] == ""                 # não quebra quem lê a config
    d = cliente.get("/api/config").json()
    assert d["tem_chave"] is False and "Cole a chave de novo" in (d["chave_erro"] or "")
    # colar a chave de novo funciona; o arquivo estragado sai do caminho (continua cifrado, nunca vira texto)
    d = cliente.put("/api/config", json={"anthropic_api_key": CHAVE}).json()
    assert d["tem_chave"] is True and not d["chave_erro"]
    assert list(config.DADOS.glob(segredos.NOME_ARQUIVO + ".ilegivel-*"))
    assert cliente.get("/api/canais").status_code == 200
    assert "#teste" in json.dumps(config.carregar().get("canais"))     # o resto do app continua igual


def test_api_nunca_devolve_a_chave_inteira(isolado, cliente):
    d = cliente.put("/api/config", json={"anthropic_api_key": CHAVE}).json()
    assert d["tem_chave"] is True and d["chave_final"] == CHAVE[-4:]
    assert CHAVE not in json.dumps(d) and "anthropic_api_key" not in d
    assert CHAVE not in config.CONFIG_FILE.read_text(encoding="utf-8")
    d = cliente.put("/api/config", json={"anthropic_api_key": "-"}).json()
    assert d["tem_chave"] is False and d["chave_final"] == ""
    assert segredos.ler(segredos.ANTHROPIC) is None


def test_erro_do_windows_ao_gravar_vira_mensagem_clara(isolado, cliente, monkeypatch):
    def falha(_d):
        raise segredos.ErroSegredos(segredos.MSG_GRAVAR)
    monkeypatch.setattr(segredos, "_gravar_disco", falha)
    r = cliente.put("/api/config", json={"anthropic_api_key": CHAVE})
    assert r.status_code == 500 and "protegida" in r.text and CHAVE not in r.text


def test_diagnostico_tira_os_segredos_guardados(isolado):
    segredos.definir(segredos.VOZ, {"chave": "vs-segredo-elevenlabs-ABCDEFGH", "oauth": {"access_token": "tok-abcdefgh123"}})
    segredos.definir(segredos.GITHUB, "tokengithubsemprefixo123456")
    t = diagnostico.redigir("erro vs-segredo-elevenlabs-ABCDEFGH e tok-abcdefgh123 e tokengithubsemprefixo123456")
    assert "ABCDEFGH" not in t and "tok-abcdefgh123" not in t and "tokengithubsemprefixo" not in t


def test_pacote_do_canal_sem_segredos_com_chaves_protegidas(isolado, cliente):
    import io
    import zipfile
    cliente.put("/api/config", json={"anthropic_api_key": CHAVE})
    segredos.definir(segredos.GITHUB, TOKEN_GH)
    r = cliente.get("/api/canais/danilo/pacote")
    assert r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        for nome in z.namelist():
            assert segredos.NOME_ARQUIVO not in nome
            conteudo = z.read(nome)
            assert CHAVE.encode() not in conteudo and TOKEN_GH.encode() not in conteudo


def test_github_token_salvo_protegido(isolado):
    atualizacao.salvar_chave(TOKEN_GH)
    assert not atualizacao.ARQ_CHAVE.exists()
    assert atualizacao.chave() == TOKEN_GH
    atualizacao.salvar_chave("")
    assert atualizacao.chave() == ""


def test_windows_le_so_dpapi(isolado, monkeypatch):
    """Um arquivo no modo de teste nunca é aceito no Windows (e o contrário)."""
    with pytest.raises(segredos.ErroSegredos):
        segredos._decifrar(segredos.MODO_DPAPI if os.name != "nt" else segredos.MODO_TESTE, b"{}")
