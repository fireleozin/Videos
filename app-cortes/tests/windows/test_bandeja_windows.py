"""No Windows de verdade: o ícone do Destaq (o mesmo código do app) entra perto do relógio e sai quando o app fecha."""
import sys
import threading

import pytest

pytestmark = [pytest.mark.windows, pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")]


def test_icone_do_app_aparece_e_sai():
    import pystray
    from cortes_app import bandeja
    assert pystray.Icon.__module__ == "pystray._win32", "outro teste deixou o pystray de mentira na memória"
    guarda, veio, erro = [], threading.Event(), []

    def rodar():
        try:
            bandeja.rodar(lambda: 0, lambda: 0, lambda *_a, perguntar=True: 0, guarda.append, veio.set)
        except Exception as e:  # noqa: BLE001
            erro.append(e)
            veio.set()
    fio = threading.Thread(target=rodar, daemon=True)
    fio.start()
    assert veio.wait(30), "o ícone não respondeu"
    if erro and isinstance(erro[0], OSError) and "recusou" in str(erro[0]):
        pytest.skip("esta máquina não tem barra de tarefas (o menu e a janela do ícone abriram)")
    assert not erro, erro
    assert guarda[0].visible
    guarda[0].stop()
    fio.join(20)
    assert not fio.is_alive()
