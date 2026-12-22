"""Espera uma chamada em outra linha de execução, com tempo máximo e botão de cancelar que funcionam de verdade."""
from __future__ import annotations

import queue
import socket
import threading
import time

from . import ErroIA

MSG = {"cancelado": "Pedido cancelado.", "demorou": "A IA demorou demais para responder. Tente de novo."}


def esperar(func, limite_s: float, cancelar: threading.Event | None, derrubar):
    """Resultado de `func()`. No cancelar ou no fim do tempo chama `derrubar()` (que solta a rede ou mata o
    programa) e levanta ErroIA na hora, sem esperar a outra linha terminar."""
    q: queue.Queue = queue.Queue()

    def corre():
        try:
            q.put((True, func()))
        except BaseException as e:  # noqa: BLE001  (vai para quem chamou)
            q.put((False, e))
    threading.Thread(target=corre, daemon=True, name="ia-chamada").start()
    fim = time.monotonic() + limite_s
    while True:
        try:
            ok, v = q.get(timeout=0.1)
            break
        except queue.Empty:
            motivo = ("cancelado" if cancelar is not None and cancelar.is_set() else
                      "demorou" if time.monotonic() > fim else "")
            if motivo:
                derrubar()
                raise ErroIA(motivo, MSG[motivo]) from None
    if ok:
        return v
    raise v


def soltar(sock) -> None:
    """Fecha os dois sentidos do soquete: `close()` de outra linha não acorda uma leitura presa; isto acorda."""
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except (OSError, AttributeError, ValueError):
        pass


def dormir(segundos: float, parou: threading.Event) -> bool:
    """Espera antes de tentar de novo. False = cancelaram no meio (e aí não se tenta mais nada)."""
    return not parou.wait(max(0.0, segundos))
