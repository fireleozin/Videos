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


SAIDA_DO_LOTE = 8000         # tokens de uma análise com o raciocínio (7 cortes: 600 cada + 4 mil)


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
            "usd_max": uso.custo_maximo(modelo, pior, max_tokens)}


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
    recibo = ""
    if p["preco"] == "pago":
        e = estimar(modelo, contar_letras(sistema, pedido, schema), max_tokens, 800 if chat else SAIDA_DO_LOTE)
        # chat: o máximo que pode custar. Lote: 2,5 vezes o típico (o pior caso, com a reserva do servidor cheia, é
        # umas 7 vezes o que um lote gasta, e recusava lote normal no meio do mês)
        recibo = uso.reservar(cfg, e["usd_max"] if chat else min(e["usd_max"], 2.5 * e["usd"]), chat, cancelar)
    if cancelar is not None and cancelar.is_set():        # cancelaram enquanto esperava a vez: nada sai
        uso.soltar(recibo)
        raise ErroIA("cancelado", "Pedido cancelado.")
    try:
        r = _perguntar(cfg, pid, p, sistema, pedido, schema, comum)
        uso.registrar_uso(r.modelo, r.entrada, r.saida, r.usd, r.via, origem=origem, recibo=recibo)
    except ErroIA as e:
        if e.uso:                                         # recusou, cortou ou foi cancelada: o que já gastou conta
            uso.registrar_uso(origem=origem, recibo=recibo, **e.uso)
        else:
            uso.soltar(recibo)
        raise
    except BaseException:
        uso.soltar(recibo)
        raise
    dados, erro = esquema.conferir(r.dados, schema, fundo=chat)
    if erro:
        raise ErroIA("formato", "A IA devolveu uma resposta fora do formato esperado. Tente de novo.")
    return Resposta(dados, r.modelo, r.entrada, r.saida, r.usd, r.via, r.segundos)


def _perguntar(cfg: dict, pid: str, p: dict, sistema: str, pedido, schema: dict, comum: dict) -> Resposta:
    """Chama o provedor. Só sai ErroIA daqui: resposta estranha de um programa de fora não vira erro cru na tela."""
    from . import provedores
    try:
        if p["tipo"] == "assinatura":
            from . import claude
            return claude.assinatura(cfg, sistema, pedido, schema, **comum)
        if p["tipo"] == "chave":
            from . import claude
            return claude.chave(cfg, sistema, pedido, schema, **comum)
        from . import compat
        return compat.chamar(provedores.base(cfg, pid), provedores.chave(cfg, pid), sistema, pedido, schema, **comum)
    except ErroIA:
        raise
    except Exception as e:  # noqa: BLE001
        raise ErroIA("falhou", f"A IA não respondeu direito ({type(e).__name__}). Tente de novo.") from None


def _textos(v) -> list:
    """Todos os textos de uma estrutura."""
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [t for k, x in v.items() for t in ([str(k)] if len(str(k)) > 8 else []) + _textos(x)]
    return [t for x in v for t in _textos(x)] if isinstance(v, list) else []


def _barrar_dado_pessoal(pedido) -> None:
    """Última barreira do chat: se sobrou telefone, placa, caminho ou chave no texto, ele não sai do PC. O pedido é um
    JSON: olha os textos de dentro, não o JSON escrito ("A:\\nbeleza" não é um caminho)."""
    import json
    from . import filtro
    textos = _textos(pedido)
    if isinstance(pedido, str):
        try:
            textos = _textos(json.loads(pedido)) or textos
        except (ValueError, RecursionError):
            pass
    if any(filtro.vaza(t) for t in textos):
        raise ErroIA("falhou", "Achei um dado pessoal no texto que ia sair do seu PC, então não enviei. "
                               "Tire o dado do pedido e tente de novo.")
