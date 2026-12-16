"""Barra de progresso opcional (1.6.2, R4): uma faixa fina que enche da esquerda para a direita durante o vídeo.

Desligada por padrão (aparência do canal › "barra_progresso"). Só nos vídeos em pé (cortes e versão curta): no
vídeo longo do YouTube a própria plataforma já mostra a barra. Por padrão só nos cortes de 65 s ou mais.
Fica colada na borda (embaixo ou no topo), com 16 px num vídeo de 1080 de largura: a interface do TikTok e do Reels
cobre a parte de baixo, mas a borda de 16 px fica livre e longe da legenda (que mora por volta de 68% da altura).
Desenho: trilho preto a 45% + a cor por cima, entrando em x = -w + W*t/D (a mesma amostra aprovada).
"""
from __future__ import annotations

import re

ALTURA_1080 = 16
MIN_LONGO = 65.0
COR_PADRAO = "#F5C518"


def opcoes(ap: dict | None) -> dict:
    b = (ap or {}).get("barra_progresso")
    b = b if isinstance(b, dict) else {}
    cor = str(b.get("cor") or COR_PADRAO).strip()
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", cor):
        cor = COR_PADRAO
    return {"mostrar": b.get("mostrar") is True, "posicao": "topo" if b.get("posicao") == "topo" else "baixo",
            "cor": cor.upper(), "so_longos": b.get("so_longos") is not False}


def vale(ap: dict | None, duracao: float, vertical: bool = True) -> bool:
    o = opcoes(ap)
    if not o["mostrar"] or not vertical or not duracao or duracao <= 0.5:
        return False
    return not o["so_longos"] or duracao >= MIN_LONGO - 0.05


def filtros(ap: dict | None, duracao: float, ow: int, oh: int, fps: int, entrada: str, saida: str) -> list:
    """Filtros (filter_complex) que levam `entrada` a `saida` com a barra por cima. Lista vazia = sem barra."""
    o = opcoes(ap)
    d = float(duracao)
    h = max(4, int(round(ow * ALTURA_1080 / 1080 / 2)) * 2)
    y = 0 if o["posicao"] == "topo" else oh - h
    cor = "0x" + o["cor"][1:]
    return [f"color=c={cor}:s={ow}x{h}:r={fps}:d={d:.3f},format=yuv420p[bprog]",
            f"{entrada}drawbox=x=0:y={y}:w={ow}:h={h}:color=black@0.45:t=fill:enable='lt(t,{d:.3f})'[btrilho]",
            f"[btrilho][bprog]overlay=x='-w+W*t/{d:.3f}':y={y}:eval=frame:eof_action=pass{saida}"]


def aplicar(filtros_: list, ap: dict | None, duracao: float, ow: int, oh: int, fps: int, rotulo: str,
            vertical: bool = True) -> bool:
    """Põe a barra no último filtro que termina em `rotulo` (renomeia a saída dele e liga de volta em `rotulo`)."""
    if not vale(ap, duracao, vertical):
        return False
    for k in range(len(filtros_) - 1, -1, -1):
        if filtros_[k].endswith(rotulo):
            filtros_[k] = filtros_[k][: -len(rotulo)] + "[bantes]"
            filtros_.extend(filtros(ap, duracao, ow, oh, fps, "[bantes]", rotulo))
            return True
    return False
