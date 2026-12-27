"""Rotas de "Conecte suas contas" (1.8.3): /api/contas. Nenhuma devolve cookie nem token."""
from __future__ import annotations

from fastapi import APIRouter

from . import contas_sites, segredos

router = APIRouter(prefix="/api/contas")


def _rodar(f, *a):
    from .servidor import erro
    try:
        return f(*a)
    except contas_sites.ErroConta as e:
        erro(e.status, str(e))
    except segredos.ErroSegredos as e:
        erro(409, str(e))


@router.get("")
def estado():
    return contas_sites.estado()


@router.post("/cancelar")
def cancelar():
    return contas_sites.cancelar()


@router.post("/pronto")
def pronto():
    return contas_sites.pronto()


@router.post("/{site}/entrar")
def entrar(site: str):
    return _rodar(contas_sites.entrar, site)


@router.delete("/{site}")
def sair(site: str):
    from . import pipeline
    pipeline.esquecer_consultas()
    return _rodar(contas_sites.sair, site)
