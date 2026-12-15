"""Rotas do destino e da versão curta (1.6.1, D1). Lógica em versao_curta.py; aqui só a validação e o HTTP."""
import re

from fastapi import APIRouter, Body, HTTPException

from . import config, pipeline, versao_curta

router = APIRouter(prefix="/api")


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _lote(lote: str) -> str:
    if not re.fullmatch(r"[\w\-]+", lote or "") or not (config.LOTES / lote / "lote.json").exists():
        _erro(404, "Lote não encontrado.")
    return lote


def _para_tela(item: dict) -> dict:
    vc = item.get("versao_curta")
    return {"destino": item.get("destino") or "youtube", "nomes": versao_curta.NOMES, "limite": versao_curta.LIMITE,
            "versao_curta": ({k: v for k, v in vc.items() if k != "pedacos"} if isinstance(vc, dict) else None),
            "pedacos": (vc or {}).get("pedacos") if isinstance(vc, dict) else None,
            "arquivo_curto": bool(item.get("arquivo_curto")), "duracao_curta": item.get("duracao_curta"),
            # 1.6.1: só a versão curta não saiu ("Gerar versão curta"): a longa está pronta; a tela oferece tentar de novo
            "erro_curta": item.get("erro_curta") or None}


@router.get("/lotes/{lote}/versao_curta")
def ver(lote: str):
    _lote(lote)
    plano = pipeline.ler(lote, "plano.json") or {}
    if plano.get("modo") != "edicao":
        _erro(400, "Só a edição completa tem destino (os cortes já ficam abaixo de 1min30).")
    return _para_tela(plano["edicao"])


@router.put("/lotes/{lote}/versao_curta")
def mudar(lote: str, d: dict = Body(...)):
    """{destino?: youtube|curto|os_dois, devolver?: id, tirar?: id, refazer?: true}. Refazer volta à escolha automática
    (o que foi devolvido continua devolvido)."""
    _lote(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote está sendo processado agora. Espere terminar.")
    d = d if isinstance(d, dict) else {}
    destino = d.get("destino")
    if destino is not None and destino not in versao_curta.DESTINOS:
        _erro(400, "Destino desconhecido.")
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json", {}) or {})
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json") or {}
        if plano.get("modo") != "edicao":
            _erro(400, "Só a edição completa tem destino.")
        item = plano["edicao"]
        if destino is not None:
            item["destino"] = destino
        if destino is not None or d.get("refazer") or not item.get("versao_curta"):
            versao_curta.calcular(lote, item, cfg)
        vc = item.get("versao_curta")
        try:
            if vc and (d.get("devolver") is not None or d.get("tirar") is not None):
                item["versao_curta"] = versao_curta.mudar(vc, devolver=d.get("devolver"), tirar=d.get("tirar"))
        except ValueError as e:
            _erro(400, str(e))
        pipeline.gravar(lote, "plano.json", plano)
    return _para_tela(item)


@router.post("/lotes/{lote}/versao_curta/gerar", status_code=202)
def gerar(lote: str):
    """"Gerar versão curta" (aviso do Publicar): passa o destino para "os dois", calcula o que sai e gera os vídeos."""
    from . import fila
    _lote(lote)
    r = mudar(lote, {"destino": "os_dois"} if (ver(lote)["destino"] == "youtube") else {})
    fila.remover(lote)                  # gerar agora: sai da fila da noite (não gera duas vezes)
    # "+curta": só a versão curta; a longa pronta é reaproveitada (renomeada para …_youtube.mp4)
    plano = pipeline.ler(lote, "plano.json") or {}
    pid = pipeline.iniciar_em_segundo_plano("renderizar", lote, (plano.get("edicao") or {}).get("id", "E1"), "+curta")
    pipeline.status(lote, "renderizando", 0.0, "Gerando a versão curta…", pid=pid)
    return r
