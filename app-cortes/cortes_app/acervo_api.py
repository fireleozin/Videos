"""Rotas da aba Biblioteca (1.8.0). A tela só manda a chave do item; o caminho sai do índice de cada módulo."""
import mimetypes

from fastapi import APIRouter, Body
from fastapi.responses import FileResponse

from . import acervo

router = APIRouter(prefix="/api/acervo")


def _erro(status: int, msg: str):
    from .servidor import erro
    erro(status, msg)


def _fazer(fn, *a):
    try:
        return fn(*a)
    except KeyError:
        _erro(404, "Este item não está mais no PC. A lista foi atualizada.")
    except acervo.NaoPode as e:
        _erro(409, str(e))


@router.get("")
def lista():
    return acervo.listar()


@router.get("/ocupacao")
def ocupacao():
    return acervo.ocupacao()


@router.get("/arquivo")
def arquivo(id: str):  # noqa: A002
    p = _fazer(acervo.caminho, id)
    from .musica_api import TIPOS
    som = id.startswith("musica:") or p.suffix.lower() != ".webm"
    return FileResponse(p, media_type=(TIPOS.get(p.suffix.lower()) if som else None) or mimetypes.guess_type(p.name)[0] or "application/octet-stream")


@router.post("/mostrar")
def mostrar(d: dict = Body(...)):
    p = _fazer(acervo.caminho, str(d.get("id") or ""))
    from . import explorador
    explorador.mostrar(p)
    return {"ok": True, "caminho": str(p)}


@router.post("/guardar")
def guardar(d: dict = Body(...)):
    _fazer(acervo.guardar, str(d.get("id") or ""), d.get("guardado") is True)
    return {"ok": True}


@router.post("/apagar")
def apagar(d: dict = Body(...)):
    try:
        return _fazer(acervo.apagar, str(d.get("id") or ""))
    except Exception as e:  # noqa: BLE001
        from fastapi import HTTPException
        from .voz_clone import ErroVoz
        if isinstance(e, HTTPException):
            raise
        if isinstance(e, (ErroVoz, RuntimeError)):      # inclui memes.ArquivoPreso: a mensagem já é para a pessoa
            _erro(409, str(e))
        raise
