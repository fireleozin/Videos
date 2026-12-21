"""Provedor de mentira: só existe com CORTES_SIMULAR, para testar o app inteiro sem chave e sem rede."""
from __future__ import annotations

import os

from . import ErroIA, Resposta


def chamar(schema: dict, pedido) -> Resposta:
    if not os.environ.get("CORTES_SIMULAR"):
        raise ErroIA("falhou", "O modo de teste está desligado.")
    from .. import simulador
    return Resposta(simulador.responder(schema.get("required", []), pedido), "simulado", 0, 0, 0.0, "simulado", 0.0)
