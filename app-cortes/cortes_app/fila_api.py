"""Rotas da fila da noite (1.6.1, L4) e do estado do modo PC leve. Lógica em fila.py e leve.py."""
import re
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException

from . import config, fila, leve, pipeline

router = APIRouter(prefix="/api")


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _lote(lote: str) -> str:
    if not re.fullmatch(r"[\w\-]+", lote or "") or not (config.LOTES / lote / "lote.json").exists():
        _erro(404, "Lote não encontrado.")
    return lote


@router.get("/fila")
def ver_fila():
    return dict(fila.para_tela(), pc_leve=leve.ligado(), pc_leve_ocupado=leve.ocupado())


def validar_render(lote: str) -> None:
    """As mesmas conferências do "Gerar agora" (servidor.renderizar)."""
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    if any(not Path(v["caminho"]).exists() for v in dados.get("videos", [])):
        _erro(409, "Os vídeos originais deste lote já foram apagados pela limpeza automática "
                   "(ou mudaram de pasta). Para refazer, crie um lote novo com os vídeos.")
    plano = pipeline.ler(lote, "plano.json")
    if not plano:
        _erro(400, "O lote ainda não tem sugestões.")
    if plano.get("modo") != "edicao" and not any(c.get("aprovado") for c in plano.get("cortes", [])):
        _erro(400, "Nenhum corte selecionado.")


@router.post("/fila/{lote}")
def por_na_fila(lote: str, d: dict = Body(default={})):
    """{etapa: "analisar"|"renderizar", itens?: [ids]} -> o lote entra na fila da noite."""
    _lote(lote)
    d = d if isinstance(d, dict) else {}
    etapa = d.get("etapa") or "renderizar"
    if etapa not in fila.ETAPAS:
        _erro(400, "Etapa desconhecida.")
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote já está sendo processado agora.")
    if etapa == "renderizar":
        validar_render(lote)
    fila.agendar(lote, etapa, [str(i) for i in (d.get("itens") or [])])
    return dict(fila.para_tela(), lote=fila.resumo_lote(lote))


@router.post("/fila/{lote}/agora", status_code=202)
def comecar_agora(lote: str):
    _lote(lote)
    if fila.item(lote) is None:
        _erro(404, "Este lote não está na fila da noite.")
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        fila.remover(lote)
        _erro(409, "O lote já está sendo processado agora.")
    fila.comecar_agora(lote)
    return {"ok": True}


@router.delete("/fila/{lote}")
def tirar_da_fila(lote: str):
    _lote(lote)
    if not fila.cancelar(lote):
        _erro(404, "Este lote não está na fila da noite.")
    return {"ok": True}
