"""Bug 8 (1.6.2.2): sem versao_instalada.json o app se achava 0.0.0. Agora cai no versao.json que veio com o código.
1.6.3: o instalador chamado pelo atualizador roda com PYTHONUTF8=1."""
import json

from cortes_app import atualizacao, atualizador


def _arqs(tmp_path, monkeypatch, instalada=None, local=None):
    a, b = tmp_path / "versao_instalada.json", tmp_path / "app" / "versao.json"
    b.parent.mkdir(exist_ok=True)
    for arq, conteudo in ((a, instalada), (b, local)):
        if conteudo is not None:
            arq.write_text(conteudo if isinstance(conteudo, str) else json.dumps(conteudo), encoding="utf-8")
    monkeypatch.setattr(atualizacao, "ARQ_INSTALADA", a)
    monkeypatch.setattr(atualizacao, "ARQ_VERSAO_LOCAL", b)


def test_usa_versao_instalada_quando_existe(tmp_path, monkeypatch):
    _arqs(tmp_path, monkeypatch, {"versao": "1.6.2.3", "commit": "abc"}, {"versao": "1.6.2.2", "commit": "x"})
    assert atualizacao.instalada() == {"versao": "1.6.2.3", "commit": "abc"}


def test_sem_versao_instalada_cai_no_versao_json_local(tmp_path, monkeypatch):
    _arqs(tmp_path, monkeypatch, None, {"versao": "1.6.2.3", "commit": "de-outro-commit", "novidades": ["x"]})
    assert atualizacao.instalada() == {"versao": "1.6.2.3", "commit": ""}


def test_versao_instalada_estragada_ou_vazia_cai_no_local(tmp_path, monkeypatch):
    _arqs(tmp_path, monkeypatch, "{quebrado", {"versao": "1.6.2.3"})
    assert atualizacao.instalada()["versao"] == "1.6.2.3"
    _arqs(tmp_path, monkeypatch, {"versao": "", "commit": ""}, {"versao": "1.6.2.3"})
    assert atualizacao.instalada()["versao"] == "1.6.2.3"


def test_versao_json_do_bloco_de_notas_com_bom(tmp_path, monkeypatch):
    _arqs(tmp_path, monkeypatch, None, "\ufeff" + json.dumps({"versao": "1.6.2.3"}))
    assert atualizacao.instalada()["versao"] == "1.6.2.3"


def test_sem_nenhum_dos_dois_fica_zero(tmp_path, monkeypatch):
    _arqs(tmp_path, monkeypatch, None, None)
    assert atualizacao.instalada() == {"versao": "0.0.0", "commit": ""}


def test_mesma_versao_do_site_nao_oferece_atualizacao(tmp_path, monkeypatch):
    _arqs(tmp_path, monkeypatch, None, {"versao": "1.6.2.3"})
    monkeypatch.setattr(atualizacao, "ARQ_RESULTADO", tmp_path / "nada.json")
    monkeypatch.setattr(atualizacao, "_cache", {"quando": 9e18, "dados": {"versao": "1.6.2.3", "commit": "c"},
                                                "vence_em_dias": None})
    r = atualizacao.verificar()
    assert r["atual"] == "1.6.2.3" and r["ha_nova"] is False


def test_versao_local_do_codigo_existe_e_tem_versao():
    dados = json.loads(atualizacao.ARQ_VERSAO_LOCAL.read_text(encoding="utf-8"))
    assert dados.get("versao")


def test_instalador_filho_roda_em_utf8(monkeypatch):
    monkeypatch.setenv("PYTHONUTF8", "0")
    env = atualizador.env_instalador()
    assert env["PYTHONUTF8"] == "1" and env["PYTHONIOENCODING"] == "utf-8"
    assert "PATH" in env
