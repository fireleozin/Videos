"""Quanto a IA custa: tabela de preços, conta de cada chamada e o registro do mês (dados/uso_ia.json)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .. import config

# Preço por milhão de tokens (entrada, saída) em US$ — tabela pública da Anthropic (dez/2026)
PRECOS = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
NOMES_MODELOS = {"claude-opus-5-5": "Opus 5.5 (melhor)", "claude-sonnet-5-5": "Sonnet 5.5 (equilíbrio)",
                 "claude-haiku-5-5": "Haiku 5.5 (econômico)"}
# outros modelos que podem RESPONDER (reserva do servidor quando o escolhido recusa, escolha manual na config)
_OUTROS = {"claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0), "claude-sonnet-5": (2.0, 10.0),
           "claude-sonnet-4-6": (3.0, 15.0), "claude-haiku-4-5": (1.0, 5.0), "claude-fable-5-2": (8.0, 40.0)}
_FAMILIAS = {"claude-opus": (5.0, 25.0), "claude-sonnet": (3.0, 15.0), "claude-haiku": (1.0, 5.0),
             "claude-fable": (10.0, 50.0), "claude-mythos": (10.0, 50.0)}
# Haiku 5.5: pedido com MAIS de 100 mil tokens é cobrado inteiro na tabela de cima (conferido em 12/2026)
FAIXA_LONGA = {"claude-haiku-5-5": (100_000, (0.50, 2.50))}
# desconto do que é relido do cache (vezes o preço de entrada); gravar no cache (5 min) custa 1,25 vez
_RELIDO = {"claude-opus-5-5": 0.05, "claude-opus-5-6": 0.05, "claude-sonnet-5-5": 0.05, "claude-sonnet-5-6": 0.05}
GRAVAR_CACHE = 1.25
SEM_COBRANCA = ("assinatura", "local", "simulado")        # o resto conta no teto do mês


def _base(modelo: str) -> str:
    """"claude-haiku-5-5-20260101[1m]" -> "claude-haiku-5-5"."""
    return re.sub(r"(-\d{8})?(\[\w+\])?$", "", str(modelo or ""))


def preco(modelo: str, entrada: int = 0) -> tuple:
    """(entrada, saída) em US$ por milhão de tokens, para um pedido desse tamanho."""
    m = _base(modelo)
    if m in FAIXA_LONGA and entrada > FAIXA_LONGA[m][0]:
        return FAIXA_LONGA[m][1]
    if m in PRECOS or m in _OUTROS:
        return PRECOS.get(m) or _OUTROS[m]
    return next((v for k, v in _FAMILIAS.items() if m.startswith(k)), PRECOS["claude-opus-5-5"])


def custo(modelo: str, entrada: int, saida: int, relido: int = 0, escrita: int = 0) -> float:
    """US$ de uma chamada. `entrada` = tokens fora do cache; `relido` e `escrita` = lidos e gravados no cache."""
    pe, ps = preco(modelo, entrada + relido + escrita)
    cheios = entrada + relido * _RELIDO.get(_base(modelo), 0.1) + escrita * GRAVAR_CACHE
    return (cheios * pe + saida * ps) / 1e6


def _arquivo_uso() -> Path:
    return config.DADOS / "uso_ia.json"


def registrar_uso(modelo: str, entrada: int, saida: int, usd: float | None, via: str, origem: str = "lote") -> None:
    """Guarda o gasto de cada chamada (para o medidor de gastos e o limite mensal). Nunca levanta."""
    if usd is None:
        usd = custo(modelo, entrada, saida)
    try:
        with config.trava(_arquivo_uso()):
            dados = _ler()
            if dados is None:
                return          # não consegui ler: melhor perder este registro do que apagar o histórico do mês
            dados.append({"quando": time.time(), "mes": time.strftime("%Y-%m"), "modelo": modelo,
                          "entrada": int(entrada), "saida": int(saida), "usd": round(float(usd), 7), "via": via,
                          "origem": origem})
            mes = dados[-1]["mes"]    # o mês atual fica inteiro (o teto depende dele); do resto, só o recente
            velhos = [d for d in dados if not isinstance(d, dict) or d.get("mes") != mes][-2000:]
            dados = velhos + [d for d in dados if isinstance(d, dict) and d.get("mes") == mes]
            config.gravar_atomico(_arquivo_uso(), json.dumps(dados, ensure_ascii=False))
    except Exception:  # noqa: BLE001  (o registro nunca derruba a resposta que já chegou)
        pass


def _ler() -> list | None:
    if not _arquivo_uso().exists():
        return []
    for _ in range(5):
        try:
            d = json.loads(_arquivo_uso().read_text(encoding="utf-8"))
            return d if isinstance(d, list) else None
        except (ValueError, OSError):
            time.sleep(0.1)
    return None


def uso_do_mes(mes: str | None = None) -> dict:
    """`usd_api` soma TODA via paga (não só a chave da Anthropic): é o número que o teto do mês olha."""
    mes = mes or time.strftime("%Y-%m")
    do_mes = [d for d in _ler() or [] if isinstance(d, dict) and d.get("mes") == mes]
    return {"mes": mes, "chamadas": len(do_mes),
            "usd_api": round(sum(float(d.get("usd") or 0) for d in do_mes if d.get("via") not in SEM_COBRANCA), 4),
            "usd_assinatura_equivalente": round(sum(float(d.get("usd") or 0) for d in do_mes
                                                    if d.get("via") == "assinatura"), 4)}


def estimar_custo(minutos_video: float, critico: bool = True, n_cortes: int = 7) -> list:
    """Estimativa de tokens e custo (US$) de um lote, por modelo. Base: ~260 tokens de transcrição por minuto de
    vídeo falado, ~2,5 mil de instruções, ~600 tokens de resposta por corte + o raciocínio do modelo."""
    transcricao = 260 * minutos_video
    chamadas = [(2500 + transcricao, 600 * n_cortes + 4000)]        # raciocínio (thinking) é cobrado como saída
    if critico:
        chamadas.append((2500 + transcricao + 300 * n_cortes, 250 * n_cortes + 2500))
    out = []
    for modelo in PRECOS:
        usd = sum(custo(modelo, e, s) for e, s in chamadas)         # a faixa de preço vale para CADA chamada
        out.append({"modelo": modelo, "nome": NOMES_MODELOS[modelo], "tokens_entrada": int(sum(e for e, _ in chamadas)),
                    "tokens_saida": int(sum(s for _, s in chamadas)), "usd": round(usd, 4),
                    "lotes_com_10_usd": int(10 / usd) if usd else None})
    return out


def texto_custo(usd: float | None, via: str = "api") -> str:
    """Custo escrito para quem não é da área."""
    if via == "assinatura":
        return "usa um pouco do limite do seu plano"
    if via in SEM_COBRANCA:
        return "grátis: roda no seu PC"
    c = float(usd or 0) * 100
    if c < 1:
        return "menos de 1 centavo de dólar"
    if c < 100:
        n = int(-(-c // 1))                                          # arredonda para cima: nunca promete menos
        return f"uns {n} centavos de dólar" if n > 1 else "1 centavo de dólar"
    return f"uns US$ {c / 100:.2f}".replace(".", ",")
