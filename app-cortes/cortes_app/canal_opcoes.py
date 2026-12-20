"""Opções que valem por CANAL (1.4.1, decisões da dona em 15/12, registradas no CLAUDE.md).

- `bipe_palavrao`: palavrão ganha bipe no áudio (cortes, edição completa, fala na câmera do Misto e narração) e a
  legenda mostra a palavra mascarada (C*RALHO). Padrão: ligado no canal do Danilo, desligado nos canais novos.
- `desfocar_placas`: placas de carro borradas desde o 1º quadro, em todos os modos. Padrão: ligado no Danilo,
  desligado nos outros. Migração: quem tinha ligado o antigo `desfocar_placas` geral (Configurações) continua ligado
  nos canais que ainda não têm o valor próprio.
- `hora_algarismo` (1.6.3): "Hora e números em algarismo" na legenda ("às onze e meia" → "às 11:30", "três corridas"
  → "3 corridas"). Padrão: ligado no Danilo (foi o pedido dele), desligado nos canais novos.
- `atraso_narracao_s`: a narração entra um pouco DEPOIS do começo da cena (padrão +0,3 s), aplicado depois das
  âncoras; aparece no controle ±0,5 s da revisão.

Gravado em `canais[i][chave]` no config.json. `aplicar(cfg, canal)` põe os valores em `cfg` (feito pelo
pipeline.cfg_do_lote), e o resto do app só lê `cfg["bipe_palavrao"]`, `cfg["desfocar_placas"]`, `cfg["atraso_narracao_s"]`.
"""
import copy

from fastapi import APIRouter, Body, HTTPException

from . import config

PADROES = {
    # chave: (padrão do canal do Danilo, padrão dos outros canais)
    "bipe_palavrao": (True, False),
    "desfocar_placas": (True, False),
    "atraso_narracao_s": (0.3, 0.3),
    "giria_transcricao": (True, False),   # transcrição com gíria (prompt próprio; só lotes novos)
    # 1.6.3 (aprovada em 20/12): legenda com hora e números pequenos em algarismo ("às 11:30", "3 corridas");
    # vale nos cortes, na edição completa e na narração (numeros.converter_palavras)
    "hora_algarismo": (True, False),
}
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


def valor(cfg: dict, cid: str, chave: str):
    """Valor efetivo da opção no canal (o do canal, a migração do antigo geral ou o padrão)."""
    c = _canal(cfg, cid) or {}
    v = _normal(chave, c.get(chave)) if chave in c else None
    if v is not None:
        return v
    danilo, outros = PADROES[chave]
    if cid == "danilo":
        return danilo
    if chave == "desfocar_placas" and cfg.get("desfocar_placas") is True:     # migração do antigo geral
        return True
    return outros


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
    return {"opcoes": todas(cfg, canal), "padroes": {k: (v[0] if canal == "danilo" else v[1]) for k, v in PADROES.items()}}


@router.put("/canais/{canal}/opcoes")
def salvar(canal: str, d: dict = Body(...)):
    """{bipe_palavrao?, desfocar_placas?, atraso_narracao_s?, giria_transcricao?, hora_algarismo?} -> canais[i].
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
