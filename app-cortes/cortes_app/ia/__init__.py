"""Porta única da IA do app: quem precisa de uma resposta em JSON chama `chamar()` e não sabe quem respondeu.

Aqui só entra biblioteca padrão. O SDK da Anthropic é importado dentro de `claude.chave`, na hora do uso: o app abre e
funciona (sem IA) num aparelho onde ele não existe.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass

CODIGOS = ("sem_login", "ocupado", "limite", "teto", "sem_rede", "demorou", "cancelado", "recusa", "cortado", "formato",
           "falhou")


class ErroIA(RuntimeError):
    """A IA não respondeu. A mensagem é para a pessoa; `codigo` é para o programa. `uso` = gasto já conhecido."""

    def __init__(self, codigo: str, mensagem: str, tentar_em_s: int = 0, uso: dict | None = None):
        super().__init__(mensagem)
        self.codigo = codigo if codigo in CODIGOS else "falhou"
        self.tentar_em_s = int(tentar_em_s or 0)
        self.uso = uso


class SemIA(RuntimeError):
    """O app está no modo offline (sem Claude): quem chamou usa a heurística."""


@dataclass(frozen=True)
class Resposta:
    dados: dict
    modelo: str            # o modelo que RESPONDEU (pode não ser o pedido)
    entrada: int
    saida: int
    usd: float | None      # None = o custo sai da tabela de preços
    via: str               # assinatura | api | local | simulado
    segundos: float


def contar_letras(*partes) -> int:
    """Letras que vão no pedido (texto, lista de blocos ou esquema). Imagem conta como ~5 mil tokens."""
    import json
    n = 0
    for p in partes:
        if isinstance(p, str):
            n += len(p)
        elif isinstance(p, list):
            for b in p:
                n += 9000 if isinstance(b, dict) and b.get("type") == "image" else len(str((b or {}).get("text") or ""))
        elif p:
            n += len(json.dumps(p, ensure_ascii=False))
    return n


def estimar(modelo: str, caracteres: int, max_tokens: int, saida_tipica: int = 800) -> dict:
    """{entrada, usd, usd_max}: o provável e o MÁXIMO que um pedido custa (sem usar a rede)."""
    from . import uso
    entrada = round(caracteres / 2.5)                     # medido em 24 transcrições: 2,45 letras por token
    pior = int(caracteres / 1.7) + 400                    # texto cheio de número e sinal rende mais tokens
    return {"entrada": entrada, "usd": uso.custo(modelo, entrada, min(saida_tipica, max_tokens)),
            "usd_max": uso.custo(modelo, 0, max_tokens, escrita=pior)}


def chamar(cfg: dict, sistema: str, pedido, schema: dict, *, max_tokens: int = 16000, limite_s: float = 1800.0,
           cancelar: threading.Event | None = None, esforco: str | None = None, modelo: str | None = None,
           provedor: str | None = None, origem: str = "lote") -> Resposta:
    """Uma chamada com resposta em JSON no formato do `schema`. Levanta ErroIA, ou SemIA no modo sem IA.

    `limite_s` é o relógio do app (vale para todos os provedores) e `cancelar` solta a chamada no meio.
    `origem`: "lote" ou "chat"; vai para o registro de gastos e escolhe o provedor e o modelo do chat."""
    from . import esquema, provedores, uso
    chat = origem == "chat"
    if os.environ.get("CORTES_SIMULAR"):                  # só para testes, sem chave
        from . import falso
        return falso.chamar(schema, pedido)
    pid = provedores.escolher(cfg, origem, provedor)
    p = provedores.PROVEDORES[pid]
    if chat:
        _barrar_dado_pessoal(pedido)
    if cancelar is not None and cancelar.is_set():
        raise ErroIA("cancelado", "Pedido cancelado.")
    modelo = modelo or provedores.modelo(cfg, pid, origem)
    comum = {"modelo": modelo, "esforco": esforco or cfg.get("esforco") or "medium", "max_tokens": max_tokens,
             "limite_s": limite_s, "cancelar": cancelar, "chat": chat}
    if p["preco"] == "pago":
        _conferir_teto(cfg, estimar(modelo, contar_letras(sistema, pedido, schema), max_tokens)["usd_max"])
    try:
        if p["tipo"] == "assinatura":
            from . import claude
            r = claude.assinatura(cfg, sistema, pedido, schema, **comum)
        elif p["tipo"] == "chave":
            from . import claude
            r = claude.chave(cfg, sistema, pedido, schema, **comum)
        else:
            from . import compat
            r = compat.chamar(provedores.base(cfg, pid), provedores.chave(cfg, pid), sistema, pedido, schema, **comum)
    except ErroIA as e:
        if e.uso:                                         # recusou, cortou ou foi cancelada: o que já gastou conta
            uso.registrar_uso(origem=origem, **e.uso)
        raise
    uso.registrar_uso(r.modelo, r.entrada, r.saida, r.usd, r.via, origem=origem)
    dados, erro = esquema.conferir(r.dados, schema, fundo=chat)
    if erro:
        raise ErroIA("formato", "A IA devolveu uma resposta fora do formato esperado. Tente de novo.")
    return Resposta(dados, r.modelo, r.entrada, r.saida, r.usd, r.via, r.segundos)


def _conferir_teto(cfg: dict, usd_max: float) -> None:
    """O teto do mês conta o que já foi gasto MAIS o máximo que este pedido pode custar."""
    from . import uso
    try:
        limite = float(cfg.get("limite_mensal_usd") or 0)
    except (TypeError, ValueError):
        limite = 0.0
    if limite <= 0:
        return
    gasto = uso.uso_do_mes()["usd_api"]
    if gasto >= limite:
        raise ErroIA("teto", f"O limite de gasto do mês com a IA (US$ {limite:.2f}) foi atingido")
    if gasto + usd_max > limite:
        raise ErroIA("teto", f"Este pedido pode passar do limite de gasto do mês com a IA (US$ {limite:.2f}; já foram "
                             f"US$ {gasto:.2f})")


def _barrar_dado_pessoal(pedido) -> None:
    """Última barreira do chat: se sobrou telefone, placa, caminho ou chave no texto, ele não sai do PC."""
    from . import filtro
    textos = [pedido] if isinstance(pedido, str) else [str((b or {}).get("text") or "") for b in pedido or []]
    if any(filtro.vaza(t) for t in textos):
        raise ErroIA("falhou", "Achei um dado pessoal no texto que ia sair do seu PC, então não enviei. "
                               "Tire o dado do pedido e tente de novo.")
