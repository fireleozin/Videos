"""Qual Instagram atende cada canal do Destaq. A chave fica no arquivo protegido; aqui, só o que pode aparecer na tela."""
from __future__ import annotations

from .. import segredos
from . import base, meta

SEGREDO = "redes"
_mem: dict = {}            # o que a chave colada alcançou, até a pessoa escolher (nunca vai para a tela com a chave)


def _todas() -> dict:
    return ((segredos.ler(SEGREDO, {}) or {}).get("instagram")) or {}


def _publica(c: dict | None) -> dict | None:
    return None if not c else {k: c.get(k) for k in ("conta", "usuario", "nome_pagina", "foto", "desde", "recusada")}


def estado(canal: str) -> dict | None:
    return _publica(_todas().get(canal))


def todas() -> dict:
    """{canal: conta} para a tela, sem chave."""
    return {k: _publica(c) for k, c in _todas().items()}


def olhar_chave(canal: str, chave: str) -> list:
    achadas = meta.contas_da_chave(chave)
    with base.TRAVA:
        _mem[canal] = achadas
    return [_publica(c) for c in achadas]


def escolher(canal: str, conta: str) -> dict:
    with base.TRAVA:
        achada = next((c for c in _mem.get(canal) or [] if c["conta"] == conta), None)
        if not achada:
            raise base.ErroRede("Cole a chave de novo.")
        nova = {**achada, "desde": base.agora(), "recusada": False}

        def por(d):
            d = d if isinstance(d, dict) else {}
            return {**d, "instagram": {**(d.get("instagram") or {}), canal: nova}}
        segredos.atualizar(SEGREDO, por)
        _mem.pop(canal, None)
    return _publica(nova)


def recusou(canal: str, conta: str) -> None:
    """Só marca se a conta do canal ainda é aquela (um post da conta antiga não estraga a nova)."""
    def marca(d):
        c = ((d or {}).get("instagram") or {}).get(canal)
        c = c if c and c.get("conta") == conta else None
        return {**d, "instagram": {**d["instagram"], canal: {**c, "recusada": True}}} if c else (d or {})
    segredos.atualizar(SEGREDO, marca)


def sair(canal: str) -> None:
    segredos.atualizar(SEGREDO, lambda d: {**(d or {}), "instagram": {k: v for k, v in ((d or {}).get("instagram") or {}).items() if k != canal}})


def com_chave(canal: str, conta: str) -> str:
    """A chave da conta em que a pessoa APROVOU postar. Trocou de conta depois? Não posta na outra."""
    try:
        c = _todas().get(canal)
    except segredos.ErroSegredos:                 # preso pelo antivírus por um instante: tenta de novo daqui a pouco
        raise base.ErroRede("O Windows não deixou ler a chave do Instagram agora.", "passa") from None
    if not c or c.get("conta") != conta:
        raise base.ErroRede("A conta em que este vídeo ia sair não está mais conectada.", "conta")
    return c["token_pagina"]
