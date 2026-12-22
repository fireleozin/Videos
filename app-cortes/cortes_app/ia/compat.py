"""Servidor de IA no próprio PC que fala o formato da OpenAI (llama.cpp, LM Studio). Só biblioteca padrão.

Só 127.0.0.1: o endereço vem da configuração, e o texto do vídeo não pode ir parar em outro computador por engano.
"""
from __future__ import annotations

import http.client
import json
import time
import urllib.parse

from . import ErroIA, Resposta, relogio

MAX_BYTES = 2_000_000


def _endereco(base: str) -> tuple:
    """(porta, caminho). Recusa tudo o que não for http neste PC."""
    try:
        u = urllib.parse.urlsplit(str(base or "").strip())
        porta = u.port or 80
    except ValueError:
        u, porta = None, 0
    if u is None or u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost") or u.username or u.query:
        raise ErroIA("falhou", "O servidor de IA tem que estar neste PC (endereço começando com http://127.0.0.1).")
    return porta, u.path.rstrip("/")


def chamar(base: str, chave: str, sistema: str, pedido, schema: dict, *, modelo: str, esforco: str, max_tokens: int,
           limite_s: float, cancelar, chat: bool) -> Resposta:
    porta, raiz = _endereco(base)
    if not isinstance(pedido, str):
        if any(b.get("type") != "text" for b in pedido):
            raise ErroIA("falhou", "O servidor deste PC não entende imagem.")
        pedido = "\n\n".join(b.get("text") or "" for b in pedido)
    # o llama-server não mostra o esquema ao modelo: ele vai também no texto
    sistema += "\n\nFormato da resposta (JSON Schema):\n" + json.dumps(schema, ensure_ascii=False)
    corpo = {"model": modelo, "stream": False, "max_tokens": max_tokens,
             "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": pedido}],
             "response_format": {"type": "json_schema",
                                 "json_schema": {"name": "resposta", "strict": True, "schema": schema}}}
    cab = {"Content-Type": "application/json", **({"Authorization": "Bearer " + chave} if chave else {})}
    t, caixa = time.monotonic(), {}
    con = http.client.HTTPConnection("127.0.0.1", porta, timeout=limite_s)     # http.client não segue desvio nem proxy

    def pedir():
        try:
            con.connect()
            caixa["soquete"] = con.sock
            con.request("POST", raiz + "/chat/completions", json.dumps(corpo, ensure_ascii=False).encode("utf-8"), cab)
            r = con.getresponse()
            return r.status, r.getheader("retry-after"), r.read(MAX_BYTES + 1)
        finally:
            con.close()
    try:
        status, espera, bruto = relogio.esperar(pedir, limite_s, cancelar,
                                                lambda: relogio.soltar(caixa.get("soquete")))
    except TimeoutError:                                  # vem antes: TimeoutError também é OSError
        raise ErroIA("demorou", relogio.MSG["demorou"]) from None
    except (OSError, http.client.HTTPException):
        raise ErroIA("sem_rede", "Não consegui falar com o servidor de IA deste PC. Ele está aberto?") from None
    _conferir_status(status, espera)
    if len(bruto) > MAX_BYTES:
        raise ErroIA("formato", "O servidor de IA deste PC mandou uma resposta grande demais.")
    dados, d = _ler_resposta(bruto)
    us = d.get("usage") if isinstance(d.get("usage"), dict) else {}
    return Resposta(dados, str(d.get("model") or modelo), _int(us.get("prompt_tokens")),
                    _int(us.get("completion_tokens")), 0.0, "local", round(time.monotonic() - t, 2))


def _int(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e9 else 0


def _conferir_status(status: int, espera) -> None:
    if status == 200:
        return
    if status in (401, 403):
        raise ErroIA("sem_login", "O servidor de IA deste PC recusou a chave.")
    if status in (429, 503):
        seg = int(espera) if str(espera or "").isdigit() else 0
        raise ErroIA("ocupado", "O servidor de IA deste PC está ocupado. Tente de novo daqui a pouco.", min(seg, 86400))
    raise ErroIA("falhou", f"O servidor de IA deste PC respondeu com erro ({status}).")


def _ler_resposta(bruto: bytes) -> tuple:
    """(o JSON que a IA escreveu, a resposta inteira)."""
    fora = ErroIA("formato", "O servidor de IA deste PC respondeu fora do formato.")
    try:
        d = json.loads(bruto.decode("utf-8", "replace"))
        escolha = d["choices"][0]
        msg = escolha["message"]
        if escolha.get("finish_reason") == "length":
            raise ErroIA("cortado", "A resposta foi cortada (limite de tamanho). Peça menos coisas de uma vez.")
        if msg.get("refusal"):
            raise ErroIA("recusa", "A IA não quis responder a este pedido.")
        dados = json.loads(msg["content"])
    except ErroIA:
        raise
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        raise fora from None
    if not isinstance(dados, dict):
        raise fora
    return dados, d
