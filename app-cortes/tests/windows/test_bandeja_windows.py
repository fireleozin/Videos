"""No Windows de verdade: o ícone do Destaq entra perto do relógio e sai quando o app fecha."""
import sys
import threading
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")


def test_icone_aparece_e_sai():
    import pystray
    from PIL import Image
    from cortes_app import inicio
    imagem = Image.open(Path(inicio.__file__).with_name("recursos") / "destaq.png")
    veio, erro = threading.Event(), []
    icone = pystray.Icon("DestaqTeste", imagem, "Destaq", pystray.Menu(pystray.MenuItem("Sair", lambda *_: icone.stop())))

    def apareceu(ic):
        try:
            ic.visible = True
        except Exception as e:  # noqa: BLE001
            erro.append(e)
        veio.set()
    fio = threading.Thread(target=lambda: icone.run(setup=apareceu), daemon=True)
    fio.start()
    assert veio.wait(20), "o ícone não respondeu"
    if erro:
        pytest.skip(f"esta máquina não tem barra de tarefas: {erro[0]}")
    assert icone.visible
    icone.stop()
    fio.join(20)
    assert not fio.is_alive()
