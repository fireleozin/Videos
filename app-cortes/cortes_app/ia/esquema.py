"""Confere a resposta da IA contra o esquema pedido (o pedaço do JSON Schema que o app usa), sem biblioteca nova.

O provedor promete o formato, mas a promessa falha (o Claude Code às vezes entrega texto solto, um servidor local pode
ignorar o esquema): quem decide é esta conferência.
"""
from __future__ import annotations

_TIPOS = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def _tipo_ok(v, tipo: str) -> bool:
    if tipo == "integer":
        return not isinstance(v, bool) and (isinstance(v, int) or (isinstance(v, float) and v == v and v % 1 == 0))
    if tipo == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, _TIPOS.get(tipo, object))


def conferir(v, schema: dict, fundo: bool = True, onde: str = "resposta") -> tuple:
    """(valor sem campo a mais, None) ou (None, o que está errado).

    `fundo=False` confere só o primeiro nível: os lotes têm filtros próprios que aproveitam o que veio bom de uma
    lista com um item ruim, e uma conferência total jogaria fora a resposta inteira."""
    tipos = schema.get("type")
    tipos = [tipos] if isinstance(tipos, str) else tipos or []
    if tipos and not any(_tipo_ok(v, t) for t in tipos):
        return None, f"{onde}: tipo errado"
    if "enum" in schema and v not in schema["enum"]:
        return None, f"{onde}: valor fora da lista"
    if isinstance(v, dict) and "properties" in schema:
        props, novo = schema["properties"], {}
        for k in schema.get("required", []):
            if k not in v:
                return None, f"{onde}: falta {k}"
        for k, x in v.items():
            if k not in props:
                continue                                  # campo a mais: sai sem reclamar
            if fundo:
                x, erro = conferir(x, props[k], True, f"{onde}.{k}")
            else:
                erro = None if _raso(x, props[k]) else f"{onde}.{k}: tipo errado"
            if erro:
                return None, erro
            novo[k] = x
        return novo, None
    if fundo and isinstance(v, list) and isinstance(schema.get("items"), dict):
        novo = []
        for i, x in enumerate(v):
            x, erro = conferir(x, schema["items"], True, f"{onde}[{i}]")
            if erro:
                return None, erro
            novo.append(x)
        return novo, None
    return v, None


def _raso(v, schema: dict) -> bool:
    t = schema.get("type")
    return not isinstance(t, str) or _tipo_ok(v, t) or (t == "integer" and _tipo_ok(v, "number"))
