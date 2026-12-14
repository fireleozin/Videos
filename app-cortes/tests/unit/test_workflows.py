"""Os workflows do GitHub Actions (../.github/workflows) são YAML válido e rodam a bateria certa."""
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
PASTA = Path(__file__).resolve().parents[3] / ".github" / "workflows"


def _ler(nome):
    arq = PASTA / nome
    if not arq.exists():
        pytest.skip("fora do repositório completo (sem .github/workflows)")
    d = yaml.safe_load(arq.read_text(encoding="utf-8"))
    return d, d.get("on", d.get(True))          # o YAML 1.1 lê a chave "on" como True


def _comandos(d):
    return "\n".join(str(p.get("run", "")) for j in d["jobs"].values() for p in j["steps"])


def test_ci():
    d, on = _ler("ci.yml")
    assert "app-cortes/**" in on["push"]["paths"] and "app-cortes/**" in on["pull_request"]["paths"]
    assert d["concurrency"]["cancel-in-progress"] is True
    cmds = _comandos(d)
    assert '-m "rapido or api or midia"' in cmds and "npm ci" in cmds and "tsc --noEmit" in cmds
    assert "npm run build" in cmds and "ffmpeg" in cmds


def test_versao():
    d, on = _ler("versao.yml")
    assert on["push"]["tags"] == ["v*"] and "workflow_dispatch" in on
    assert d["jobs"]["windows"]["runs-on"] == "windows-latest"
    cmds = _comandos(d)
    assert '"not rede and not windows"' in cmds and '"rapido or api or midia or windows"' in cmds
    assert "WhisperModel('tiny'" in cmds


@pytest.mark.parametrize("nome", ["ci.yml", "versao.yml"])
def test_nada_de_rede_nem_segredo(nome):
    d, _ = _ler(nome)
    cmds = _comandos(d)
    assert "CORTES_TESTE_REDE" not in (PASTA / nome).read_text(encoding="utf-8")
    assert "secrets." not in (PASTA / nome).read_text(encoding="utf-8")
    for j in d["jobs"].values():
        for p in j["steps"]:
            if "uses" in p:
                assert "@" in p["uses"], f"ação sem versão fixa: {p['uses']}"
    assert " -m rede" not in cmds
