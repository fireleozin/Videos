"""Rotas de postar no Instagram: /api/redes/instagram. Nenhuma devolve a chave nem o caminho do vídeo."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Body

from .. import segredos
from . import base, contas, postagens

router = APIRouter(prefix="/api/redes/instagram")
STATUS = {"conta": 409, "limite": 429, "passa": 503}


def _rodar(f, *a):
    from ..servidor import erro
    try:
        return f(*a)
    except base.ErroRede as e:
        erro(STATUS.get(e.tipo, 400), str(e))
    except segredos.ErroSegredos as e:
        erro(409, str(e))


def _canal(c: str) -> str:
    from .. import canais, config
    from ..servidor import _canal_valido
    return _canal_valido(c) or canais.canal_legado(config.carregar())


def marcar_postado(i: dict) -> None:
    from ..servidor import editar_corte
    editar_corte(i["lote"], i["item_id"], {"postado_em": {"reels": True}})


@router.get("")
def estado():
    """Tudo de uma vez: a conta de cada canal e a fila (a tela Hoje e a Publicar mostram vídeos de vários canais)."""
    return {"contas": _rodar(contas.todas), "postagens": _rodar(postagens.listar)}


@router.post("/chave")
def chave(d: dict = Body(...)):
    """Confere a chave colada e diz a que contas ela dá acesso. Só guarda depois de escolher."""
    return {"contas": _rodar(contas.olhar_chave, _canal(str(d.get("canal") or "")), str(d.get("chave") or ""))}


@router.post("/conta")
def escolher(d: dict = Body(...)):
    return _rodar(contas.escolher, _canal(str(d.get("canal") or "")), str(d.get("conta") or ""))


@router.delete("/conta")
def sair(canal: str = ""):
    _rodar(contas.sair, _canal(canal))
    return {"ok": True}


def _video(lote: str, item: str, versao: str) -> tuple:
    from .. import canais, config, pipeline
    from ..servidor import _lote_existe, erro
    _lote_existe(lote)
    c = pipeline._item(pipeline.ler(lote, "plano.json"), item)
    arq = str((c or {}).get("arquivo_curto" if versao == "curta" else "arquivo") or "")
    if not arq or not Path(arq).is_file():
        erro(404, "O vídeo pronto não foi encontrado. Gere de novo o lote.")
    canal = canais.canal_do_lote(pipeline.ler(lote, "lote.json", {}) or {}, config.carregar())
    if (c.get("postado_em") or {}).get("reels") or c.get("postado") or c.get("descartado_curta" if versao == "curta" else "descartado"):
        erro(409, "Este vídeo já está marcado como postado ou fora da fila. Desmarque antes de postar.")
    return canal, arq, str(c.get("titulo") or c.get("titulo_gancho") or "")


@router.post("/postagens")
def aprovar(d: dict = Body(...)):
    from .. import config
    if not config.carregar().get("postar_instagram"):
        from ..servidor import erro
        erro(403, "Postar pelo Destaq está desligado.")
    lote, item, versao = str(d.get("lote") or ""), str(d.get("item_id") or ""), "curta" if d.get("versao") == "curta" else "unica"
    canal, arq, titulo = _video(lote, item, versao)
    conta = _rodar(contas.estado, canal)
    if conta and d.get("conta") != conta["conta"]:           # a tela mostrava outra conta: a aprovação não vale
        from ..servidor import erro
        erro(409, "A conta do Instagram mudou. Confira o @ e aprove de novo.")
    quando = _rodar(postagens.dia_e_hora, str(d["quando"])) if d.get("quando") else 0
    return _rodar(postagens.aprovar, canal, lote, item, versao, arq, titulo, str(d.get("legenda") or ""), quando)


@router.post("/postagens/{ident}/cancelar")
def cancelar(ident: str):
    _rodar(postagens.cancelar, ident)
    return {"ok": True}


@router.post("/postagens/{ident}/tentar")
def tentar(ident: str):
    _rodar(postagens.tentar_de_novo, ident)
    return {"ok": True}


@router.post("/postagens/{ident}/responder")
def responder(ident: str, d: dict = Body(...)):
    if not isinstance(d.get("saiu"), bool):
        from ..servidor import erro
        erro(400, "Responda sim ou não.")
    _rodar(postagens.responder, ident, d["saiu"])
    return {"ok": True}
