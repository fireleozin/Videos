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


@router.post("/fila/retomar")
def retomar(d: dict = Body(default={})):
    """1.6.2: depois de o app ficar fechado (ou o PC reiniciar) na hora da fila. {quando: "agora"|"noite"}."""
    d = d if isinstance(d, dict) else {}
    try:
        return fila.retomar(str(d.get("quando") or ""))
    except ValueError as e:
        _erro(400, str(e))


@router.delete("/fila/relatorio")
def fechar_relatorio():
    """"Entendi" no cartão "O que a noite fez" da tela Hoje."""
    fila.fechar_relatorio()
    return {"ok": True}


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


def agendar_render(lote: str, itens: list, d: dict) -> dict:
    """"Gerar à noite": as mesmas conferências do "Gerar" na hora de pôr na fila. Bloqueio -> 400; aviso que a pessoa
    não confirmou (avisos_aceitos) -> 409 com a lista (a tela pergunta e manda de novo). O que foi confirmado fica
    guardado no item da fila; à noite, se os cortes mudaram, confere de novo (fila.processar)."""
    validar_render(lote)
    so_fortes = bool(d.get("so_fortes"))
    r = fila.conferir_render(lote, itens, so_fortes)
    if r["bloqueios"]:
        _erro(400, " ".join(r["bloqueios"]))
    aceitos = [str(a) for a in (d.get("avisos_aceitos") or [])]
    faltam = [a for a in r["avisos"] if a not in aceitos]
    if faltam:
        raise HTTPException(status_code=409, detail={"mensagem": "Confirme os avisos antes de pôr na fila da noite.",
                                                     "avisos": faltam})
    conf = {"assinatura": r["assinatura"], "avisos_aceitos": r["avisos"], "so_fortes": so_fortes}
    fila.agendar(lote, "renderizar", [str(i) for i in itens], conf)
    return conf


@router.post("/fila/{lote}")
def por_na_fila(lote: str, d: dict = Body(default={})):
    """{etapa: "analisar"|"renderizar", itens?: [ids], avisos_aceitos?: [...], so_fortes?} -> entra na fila da noite."""
    _lote(lote)
    d = d if isinstance(d, dict) else {}
    etapa = d.get("etapa") or "renderizar"
    if etapa not in fila.ETAPAS:
        _erro(400, "Etapa desconhecida.")
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote já está sendo processado agora.")
    if etapa == "renderizar":
        agendar_render(lote, [str(i) for i in (d.get("itens") or [])], d)
    else:
        fila.agendar(lote, etapa, gerar_depois=bool(d.get("gerar_depois")))
    return dict(fila.para_tela(), lote=fila.resumo_lote(lote))


@router.post("/fila/{lote}/conferir")
def conferir(lote: str, d: dict = Body(default={})):
    """{itens?, so_fortes?} -> {bloqueios, avisos}: o que a tela mostra antes de pôr o render na fila da noite."""
    _lote(lote)
    d = d if isinstance(d, dict) else {}
    r = fila.conferir_render(lote, [str(i) for i in (d.get("itens") or [])], bool(d.get("so_fortes")))
    return {"bloqueios": r["bloqueios"], "avisos": r["avisos"]}


@router.delete("/fila/avisos/{lote}")
def fechar_aviso(lote: str):
    """"Entendi" no aviso da tela Hoje (lote que não gerou à noite)."""
    fila.fechar_aviso(lote)
    return {"ok": True}


@router.post("/fila/{lote}/agora", status_code=202)
def comecar_agora(lote: str):
    _lote(lote)
    if fila.item(lote) is None:
        _erro(404, "Este lote não está na fila da noite.")
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        fila.remover(lote)
        _erro(409, "O lote já está sendo processado agora.")
    pid = fila.comecar_agora(lote)
    return {"ok": True, "esperando": pid is None and fila.item(lote) is not None}


@router.delete("/fila/{lote}")
def tirar_da_fila(lote: str):
    _lote(lote)
    if not fila.cancelar(lote):
        _erro(404, "Este lote não está na fila da noite.")
    return {"ok": True}

