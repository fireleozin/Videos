"""Opções que valem por CANAL (1.4.1; 1.7.2: padrão neutro em todo canal novo, cada canal liga o seu).

- `bipe_palavrao`: palavrão ganha bipe no áudio (cortes, edição completa, fala na câmera do Misto e narração) e a
  legenda mostra a palavra mascarada (C*RALHO).
- `desfocar_placas`: placas de carro borradas desde o 1º quadro, em todos os modos. Migração: quem tinha ligado o
  antigo `desfocar_placas` geral (Configurações) continua ligado nos canais que ainda não têm o valor próprio.
- `hora_algarismo` (1.6.3): "Hora e números em algarismo" na legenda ("às onze e meia" → "às 11:30").
- `giria_transcricao`: transcrição com gíria (prompt próprio; só lotes novos).
- `atraso_narracao_s`: a narração entra um pouco DEPOIS do começo da cena (padrão +0,3 s).
- `ocultar_nomes` (1.7.2, P8): nomes de outras pessoas ditos na fala ganham bipe e "•••" (endereço e telefone
  continuam sempre escondidos). Padrão pelo tipo do canal: desligado em Podcast/entrevista.

Antes da 1.7.2 o canal de id "danilo" tinha padrões próprios no código; agora eles estão gravados no próprio canal
(canais.migrar) e nenhuma regra depende do id. Gravado em `canais[i][chave]`. `aplicar(cfg, canal)` põe os valores
em `cfg` (pipeline.cfg_do_lote), e o resto do app só lê `cfg["bipe_palavrao"]` etc.
"""
import copy

from fastapi import APIRouter, Body, HTTPException

from . import canais, config

PADROES = canais.OPCOES_PADRAO            # chave: padrão neutro (o tipo do canal pode trocar, ex. ocultar_nomes)
ATRASO_MAX = 3.0

router = APIRouter(prefix="/api")


def _canal(cfg: dict, cid: str) -> dict | None:
    return next((c for c in cfg.get("canais") or [] if isinstance(c, dict) and c.get("id") == cid), None)


def _normal(chave: str, v):
    if chave == "atraso_narracao_s":
        try:
            x = float(v)
        except (TypeError, ValueError):
            return None
        return round(max(-ATRASO_MAX, min(ATRASO_MAX, x)), 2) if x == x else None
    return v if isinstance(v, bool) else None


def padrao(cfg: dict, cid: str, chave: str):
    """Padrão da opção num canal que ainda não escolheu: o do tipo do canal (ou o neutro)."""
    return canais.padrao_do_tipo(canais.tipo(cfg, cid), chave)


def valor(cfg: dict, cid: str, chave: str):
    """Valor efetivo da opção no canal (o do canal, a migração do antigo geral ou o padrão do tipo)."""
    c = _canal(cfg, cid) or {}
    v = _normal(chave, c.get(chave)) if chave in c else None
    if v is not None:
        return v
    if chave == "desfocar_placas" and cfg.get("desfocar_placas") is True and not c:   # migração do antigo geral
        return True
    return padrao(cfg, cid, chave)


def todas(cfg: dict, cid: str) -> dict:
    return {k: valor(cfg, cid, k) for k in PADROES}


def aplicar(cfg: dict, cid: str) -> dict:
    """Põe as opções do canal em cfg (cópia já feita pelo chamador)."""
    cfg.update(todas(cfg, cid))
    return cfg


@router.get("/canais/{canal}/opcoes")
def ver(canal: str):
    cfg = config.carregar()
    if _canal(cfg, canal) is None:
        raise HTTPException(status_code=404, detail="Canal não encontrado.")
    return {"opcoes": todas(cfg, canal), "padroes": {k: padrao(cfg, canal, k) for k in PADROES}}


@router.put("/canais/{canal}/opcoes")
def salvar(canal: str, d: dict = Body(...)):
    """{bipe_palavrao?, desfocar_placas?, atraso_narracao_s?, giria_transcricao?, hora_algarismo?, ocultar_nomes?}
    -> canais[i].
    Valores estranhos: 400."""
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["canais"] = copy.deepcopy(cfg.get("canais") or [])    # nunca mexe na lista padrão (config.PADRAO)
        c = _canal(cfg, canal)
        if c is None:
            raise HTTPException(status_code=404, detail="Canal não encontrado.")
        for k, v in (d or {}).items():
            if k not in PADROES:
                continue
            n = _normal(k, v)
            if n is None:
                raise HTTPException(status_code=400, detail=f"Valor inválido para {k}.")
            c[k] = n
        config.salvar(cfg)
        return {"opcoes": todas(cfg, canal)}
