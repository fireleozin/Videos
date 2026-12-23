"""1.7.6: o ícone perto do relógio. Até a 1.7.5 ele nunca apareceu: o pystray recusa ação de menu com mais de 2 parâmetros."""
import sys
import threading
import types

import pytest

from cortes_app import bandeja, diagnostico, servidor


@pytest.fixture
def pystray(monkeypatch):
    """O pystray de verdade, com o ícone de mentira. Sai da memória no fim: senão o teste do Windows usaria este."""
    def esquecer():
        for m in [m for m in sys.modules if m.split(".")[0] == "pystray"]:
            del sys.modules[m]
    esquecer()
    monkeypatch.setenv("PYSTRAY_BACKEND", "dummy")
    yield pytest.importorskip("pystray")
    esquecer()


def test_diagnostico_diz_se_o_icone_apareceu(app_isolado, monkeypatch):
    monkeypatch.setitem(servidor.BANDEJA, "situacao", "não apareceu: OSError: recusado")
    assert "Ícone perto do relógio: não apareceu: OSError: recusado" in diagnostico.montar()["texto"]


def test_menu_de_verdade_abre_e_cada_item_chama_o_seu(pystray):
    feitos = []

    def sair(_icone=None, _item=None, perguntar=True):         # a mesma assinatura do inicio.py, que derrubava o ícone
        feitos.append(("sair", _icone, perguntar))
    menu = bandeja.montar_menu(lambda: feitos.append("abrir"), lambda: feitos.append("atualizacoes"), sair)
    itens = [i for i in menu if i is not pystray.Menu.SEPARATOR and getattr(i, "text", "")  != "- - - -"]
    assert [i.text for i in itens] == ["Abrir o Destaq", "Verificar atualizações", "Sair"] and itens[0].default
    for i in itens:
        i(None)
    assert feitos == ["abrir", "atualizacoes", ("sair", None, True)]


def _falso(monkeypatch, aceita: bool):
    """pystray de mentira com a parte do Windows: Shell_NotifyIcon responde se aceitou; quem usa a biblioteca não vê a resposta."""
    win32 = types.SimpleNamespace(NIM_ADD=0, Shell_NotifyIcon=lambda codigo, dados: int(aceita))

    class Icon:
        def __init__(self, *a):
            self.fim = threading.Event()

        def __setattr__(self, k, v):
            object.__setattr__(self, k, v)
            if k == "visible":
                win32.Shell_NotifyIcon(win32.NIM_ADD, None)

        def run(self, setup):
            threading.Thread(target=setup, args=(self,), daemon=True).start()
            assert self.fim.wait(10)

        def stop(self):
            self.fim.set()

    class Menu:
        SEPARATOR = object()

        def __init__(self, *a): pass
    mod = types.SimpleNamespace(Icon=Icon, Menu=Menu, MenuItem=lambda *a, **k: a, _win32=types.SimpleNamespace(win32=win32))
    monkeypatch.setitem(sys.modules, "pystray", mod)


def test_windows_recusou_vira_erro_para_tentar_de_novo(monkeypatch):
    _falso(monkeypatch, aceita=False)
    vistos = []
    for _ in range(2):                                          # a segunda tentativa não embrulha a função duas vezes
        with pytest.raises(OSError, match="recusou"):
            bandeja.rodar(lambda: 0, lambda: 0, lambda: 0, lambda ic: 0, lambda: vistos.append(1))
    assert vistos == []


def test_windows_aceitou(monkeypatch):
    _falso(monkeypatch, aceita=True)
    guarda, vistos = [], []

    def apareceu():
        vistos.append(1)
        guarda[0].stop()                                        # a pessoa clicou em Sair
    bandeja.rodar(lambda: 0, lambda: 0, lambda: 0, guarda.append, apareceu)
    assert vistos == [1]
