"""O ícone do Destaq perto do relógio (a setinha do Windows): Abrir, Verificar atualizações, Sair.

Até a 1.7.5 ele nunca apareceu: o pystray só aceita ação de menu com até 2 parâmetros, e o "Sair" tinha 3 (ValueError antes de falar com
o Windows). Aqui o menu é montado numa função só, testada fora do Windows também, e o Windows recusar o ícone vira erro de verdade."""
from __future__ import annotations

from pathlib import Path

IMAGEM = Path(__file__).with_name("recursos") / "destaq.png"


def montar_menu(abrir, atualizacoes, sair):
    import pystray
    return pystray.Menu(
        pystray.MenuItem("Abrir o Destaq", lambda *_: abrir(), default=True),
        pystray.MenuItem("Verificar atualizações", lambda *_: atualizacoes()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Sair", lambda *_: sair()),
    )


def _aceitou(pystray) -> dict:
    """O pystray não olha se o Windows aceitou o ícone: guarda a resposta do último pedido de "pôr" (None = não dá para saber)."""
    resposta = {"ok": None}
    w = getattr(getattr(pystray, "_win32", None), "win32", None)
    if w is None:
        return resposta
    real = getattr(w.Shell_NotifyIcon, "_real", w.Shell_NotifyIcon)

    def chamar(codigo, dados):
        r = real(codigo, dados)
        if codigo == w.NIM_ADD:
            resposta["ok"] = bool(r)
        return r
    chamar._real = real
    w.Shell_NotifyIcon = chamar
    return resposta


def rodar(abrir, atualizacoes, sair, ao_criar, ao_aparecer) -> None:
    """Põe o ícone e só volta quando ele sai. Levanta se ele não chegou a aparecer (quem chama tenta de novo)."""
    import pystray
    from PIL import Image
    icone = pystray.Icon("EstudioDeCortes", Image.open(IMAGEM), "Destaq", montar_menu(abrir, atualizacoes, sair))   # o 1º nome é interno
    resposta, falhou = _aceitou(pystray), []

    def apareceu(ic) -> None:                  # roda em outra thread: o erro daqui não chega sozinho a quem chamou
        try:
            ic.visible = True
            if resposta["ok"] is False:
                raise OSError("o Windows recusou o ícone")
            ao_aparecer()
        except Exception as e:  # noqa: BLE001
            falhou.append(e)
            ic.stop()
    ao_criar(icone)
    icone.run(setup=apareceu)
    if falhou:
        raise falhou[0]
