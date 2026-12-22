"""Quem pode responder ao app, com o que cada um cobra e o que sai do PC. Tabela única.

`acesso_claude` (lotes) continua com os três valores de sempre. O chat tem chave própria, `ia_chat`:
{"provedor": "", "modelo": "", "base": ""}; provedor vazio herda o acesso dos lotes e modelo vazio é o mais barato.
"""
from __future__ import annotations

from . import ErroIA, SemIA

MODELO_LOTE, MODELO_CHAT = "claude-opus-5-5", "claude-haiku-5-5"
_CLAUDES = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]

PROVEDORES = {
    "assinatura": {"nome": "Claude pela sua assinatura", "tipo": "assinatura", "base": "", "modelos": _CLAUDES,
                   "chave": "", "sai_do_pc": True, "esquema": True, "imagem": True, "preco": "plano",
                   "aviso": "O texto sai do seu PC e vai para o Claude. Usa um pouco do limite do seu plano."},
    "api": {"nome": "Claude com chave", "tipo": "chave", "base": "", "modelos": _CLAUDES,
            "chave": "anthropic_api_key", "sai_do_pc": True, "esquema": True, "imagem": True, "preco": "pago",
            "aviso": "O texto sai do seu PC e vai para o Claude. Cada pedido é cobrado na sua chave."},
    "local": {"nome": "Servidor no meu PC (avançado)", "tipo": "compat", "base": "", "modelos": [],
              "chave": "local", "sai_do_pc": False, "esquema": False, "imagem": False, "preco": "gratis",
              "aviso": "Fica no seu PC e não custa nada. Entende menos que o Claude."},
}


def escolher(cfg: dict, origem: str = "lote", provedor: str | None = None) -> str:
    """Id do provedor desta chamada. Levanta SemIA quando não há nenhum."""
    chat = cfg.get("ia_chat") if isinstance(cfg.get("ia_chat"), dict) else {}
    pid = provedor or (str(chat.get("provedor") or "") if origem == "chat" else "")
    pid = pid or str(cfg.get("acesso_claude", "assinatura") or "")
    if pid not in PROVEDORES:                      # "offline", ou um valor que esta versão não conhece
        raise SemIA("Modo sem IA")
    return pid


def modelo(cfg: dict, pid: str, origem: str = "lote") -> str:
    chat = cfg.get("ia_chat") if isinstance(cfg.get("ia_chat"), dict) else {}
    if PROVEDORES[pid]["tipo"] == "compat":
        return str(chat.get("modelo") or "local")
    if origem == "chat":
        m = str(chat.get("modelo") or "")
        return m if m.startswith("claude-") else MODELO_CHAT
    if pid == "assinatura":
        return str(cfg.get("modelo_claude_code") or cfg.get("modelo_claude") or "")
    return str(cfg.get("modelo_claude") or MODELO_LOTE)


def base(cfg: dict, pid: str) -> str:
    chat = cfg.get("ia_chat") if isinstance(cfg.get("ia_chat"), dict) else {}
    return PROVEDORES[pid]["base"] or str(chat.get("base") or "")


def chave(cfg: dict, pid: str) -> str:
    """Chave do provedor, do cofre (`segredos`, nome "ia"). A de um nunca vai para outro."""
    if pid == "api":
        return str(cfg.get("anthropic_api_key") or "").strip()
    if not PROVEDORES[pid]["chave"]:
        return ""
    from .. import segredos
    todas = segredos.ler_ou_vazio("ia", {}) or {}
    return str((todas.get(PROVEDORES[pid]["chave"]) or {}).get("chave") or "").strip()


def pode_chat(cfg: dict) -> dict:
    """{"pode", "provedor", "modelo", "aviso"} para a tela, sem usar a rede nem abrir programa."""
    try:
        pid = escolher(cfg, "chat")
    except SemIA:
        return {"pode": False, "provedor": "", "modelo": "", "aviso": ""}
    return {"pode": True, "provedor": pid, "modelo": modelo(cfg, pid, "chat"), "aviso": PROVEDORES[pid]["aviso"]}


_TESTE = {"type": "object", "additionalProperties": False, "required": ["frase"],
          "properties": {"frase": {"type": "string"}}}


def testar(cfg: dict, pid: str, cancelar=None) -> dict:
    """Pedido fixo, com falas inventadas: {ok, segundos, formato_ok, codigo, mensagem}. Gasta uma chamada."""
    import time
    from . import chamar
    t = time.monotonic()
    res = {"ok": False, "segundos": 0.0, "formato_ok": True, "codigo": "", "mensagem": "Funcionou."}
    try:
        r = chamar(cfg, "Responda só com o JSON do formato. Em \"frase\", o código da fala que fala de comida.",
                   '{"falas":{"F1":"hoje choveu muito","F2":"comi um pastel de queijo","F3":"o ônibus atrasou"}}',
                   _TESTE, max_tokens=1000, limite_s=60, cancelar=cancelar, esforco="low", provedor=pid, origem="chat")
        res["ok"] = r.dados["frase"].strip().upper() == "F2"
        if not res["ok"]:
            res["mensagem"] = "Respondeu, mas errou a pergunta de teste. Pode não entender bem os seus pedidos."
    except (ErroIA, SemIA) as e:
        res.update(codigo=getattr(e, "codigo", "falhou"), mensagem=str(e))
        res["formato_ok"] = res["codigo"] != "formato"
    res["segundos"] = round(time.monotonic() - t, 1)
    return res
