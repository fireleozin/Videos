"""1.8.1: página de fora (login da ElevenLabs, licenças…) abre no navegador do dia a dia, não na janela do app (Edge)."""
import subprocess
from pathlib import Path

import pytest

from cortes_app import janela


@pytest.fixture
def pc(monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(janela.os, "name", "nt")
    monkeypatch.setattr(janela, "_env_do_windows", lambda: {})
    monkeypatch.setattr(subprocess, "Popen", lambda args, **k: chamadas.append(args))

    def montar(padrao, chrome):
        monkeypatch.setattr(janela, "_navegador_padrao", lambda: padrao)
        monkeypatch.setattr(janela, "_chrome", lambda env: chrome)
        return chamadas
    return montar


URL = "https://elevenlabs.io/app/sign-in?a=1&b=2"


@pytest.mark.parametrize("padrao, tem_chrome, no_chrome", [
    ("MSEdgeHTM", True, True), ("", True, True), ("MSEdgeHTM", False, False), ("FirefoxURL-308", True, False), ("ChromeHTML", True, False)])
def test_navegador_certo(pc, padrao, tem_chrome, no_chrome):
    chamadas = pc(padrao, "chrome.exe" if tem_chrome else None)
    assert janela.abrir_site(URL) is True
    assert chamadas == [["chrome.exe", URL] if no_chrome else ["rundll32.exe", "url.dll,FileProtocolHandler", URL]]


@pytest.mark.parametrize("ruim", ["", "file:///C:/x.exe", "javascript:alert(1)", "calc.exe", "--flag", "https://a b", 'https://a"b.com'])
def test_so_endereco_de_site(pc, ruim):
    chamadas = pc("", "chrome.exe")
    with pytest.raises(ValueError):
        janela.abrir_site(ruim)
    assert not chamadas


def test_acha_o_chrome(tmp_path):
    exe = tmp_path / "Google/Chrome/Application/chrome.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    assert janela._chrome({"LOCALAPPDATA": str(tmp_path)}) == Path(exe) and janela._chrome({}) is None
