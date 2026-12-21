"""PROTÓTIPO da camada de provedores (rascunho): Claude por assinatura, Claude por chave e compatível com OpenAI."""
import http.client, json, os, queue, socket, ssl, subprocess, sys, threading, time, urllib.parse
from dataclasses import dataclass
from pathlib import Path

class ErroIA(RuntimeError):
    def __init__(self, codigo, msg): super().__init__(msg); self.codigo = codigo
@dataclass(frozen=True)
class Resposta:
    dados: dict; modelo: str; entrada: int; saida: int; usd: float | None; via: str; segundos: float

TIRAR = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
FECHADO = {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_DISABLE_ENVIRONMENT_INFO": "1", "CLAUDE_CODE_MAX_RETRIES": "1", "MAX_STRUCTURED_OUTPUT_RETRIES": "1"}

def _objeto(texto):
    try: d = json.loads(texto)
    except (TypeError, ValueError): raise ErroIA("formato", "A IA respondeu fora do formato.") from None
    if not isinstance(d, dict): raise ErroIA("formato", "A IA respondeu fora do formato.")
    return d

def assinatura(exe, sistema, pedido, schema, *, modelo, esforco, max_tokens, limite_s, cancelar, trabalho, env_extra=None):
    trabalho.mkdir(parents=True, exist_ok=True); arq = trabalho / f"sis_{os.getpid()}_{threading.get_ident()}.txt"; arq.write_text(sistema, encoding="utf-8")
    args = [exe, "-p", "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False), "--system-prompt-file", str(arq), "--no-session-persistence",
            "--effort", esforco, "--tools", "", "--permission-mode", "dontAsk", "--strict-mcp-config", "--model", modelo]
    env = {k: v for k, v in os.environ.items() if k not in TIRAR} | FECHADO | {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(max_tokens)} | (env_extra or {})
    t = time.monotonic(); caixa = {}
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=trabalho.anchor, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    th = threading.Thread(target=lambda: caixa.update(s=p.communicate(pedido.encode("utf-8"))), daemon=True); th.start()
    try:
        while th.is_alive():
            th.join(0.1)
            motivo = "cancelado" if cancelar is not None and cancelar.is_set() else "demorou" if time.monotonic() - t > limite_s else ""
            if motivo and th.is_alive(): p.kill(); th.join(5); raise ErroIA(motivo, motivo)      # Windows com claude.cmd: taskkill /T /F /PID
    finally:
        arq.unlink(missing_ok=True)
    try: d = json.loads(caixa["s"][0].decode("utf-8", "replace").strip().splitlines()[-1])
    except (KeyError, IndexError, ValueError): raise ErroIA("formato", "O Claude Code não devolveu JSON.") from None
    if d.get("is_error") or p.returncode:
        st, fim = d.get("api_error_status"), d.get("terminal_reason")
        cod = {401: "sem_login", 403: "sem_login", 429: "ocupado", 529: "ocupado"}.get(st) or {"structured_output_retry_exhausted": "formato"}.get(fim) or "falhou"
        raise ErroIA(cod, str(d.get("result") or d.get("errors") or "")[:200])
    if not isinstance(d.get("structured_output"), dict): raise ErroIA("formato", "sem structured_output")
    u = d.get("usage") or {}
    ent = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return Resposta(d["structured_output"], modelo, ent, int(u.get("output_tokens") or 0), d.get("total_cost_usd"), "assinatura", round(time.monotonic() - t, 2))

def _em_thread(func, limite_s, cancelar, derrubar):
    q = queue.Queue()
    def corre():
        try: q.put((True, func()))
        except BaseException as e: q.put((False, e))
    th = threading.Thread(target=corre, daemon=True); th.start(); t = time.monotonic()
    while True:
        try: ok, v = q.get(timeout=0.1); break
        except queue.Empty:
            m = "cancelado" if cancelar is not None and cancelar.is_set() else "demorou" if time.monotonic() - t > limite_s else ""
            if m:
                derrubar(); th.join(2); raise ErroIA(m, m) from None
    if ok: return v
    raise v

def chave(api_key, sistema, pedido, schema, *, modelo, esforco, max_tokens, limite_s, cancelar, base_url=None, leitura=30.0):
    import anthropic
    t = time.monotonic(); caixa = {}
    cli = anthropic.Anthropic(api_key=api_key, base_url=base_url, max_retries=1, timeout=anthropic.Timeout(leitura, connect=10.0))
    extra = {} if modelo.startswith("claude-haiku") else {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    def func():
        with cli.beta.messages.stream(model=modelo, max_tokens=max_tokens, output_config={"effort": esforco, "format": {"type": "json_schema", "schema": schema}},
                                      system=[{"type": "text", "text": sistema}], messages=[{"role": "user", "content": pedido}], **extra) as f:
            caixa["f"] = f; return f.get_final_message()
    def derrubar():
        try: caixa["f"].response.extensions["network_stream"].get_extra_info("socket").shutdown(socket.SHUT_RDWR)
        except Exception as e: caixa["derrubar"] = repr(e)
    try: r = _em_thread(func, limite_s, cancelar, derrubar)
    except anthropic.AuthenticationError: raise ErroIA("sem_login", "chave recusada") from None
    except anthropic.RateLimitError: raise ErroIA("ocupado", "muitos pedidos") from None
    except (anthropic.APITimeoutError,): raise ErroIA("demorou", "tempo") from None
    except anthropic.APIConnectionError: raise ErroIA("sem_rede", "sem conexão") from None
    except anthropic.APIStatusError as e: raise ErroIA("ocupado" if e.status_code == 529 else "falhou", f"erro {e.status_code}") from None
    finally: chave.ultimo = caixa.get("derrubar")
    if r.stop_reason == "refusal": raise ErroIA("recusa", "recusou")
    if r.stop_reason == "max_tokens": raise ErroIA("cortado", "cortado")
    u = r.usage
    return Resposta(_objeto("".join(b.text for b in r.content if b.type == "text")), r.model, (u.input_tokens or 0) + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0), u.output_tokens or 0, None, "api", round(time.monotonic() - t, 2))

def openai_compat(base, api_key, sistema, pedido, schema, *, modelo, max_tokens, limite_s, cancelar, extra=None):
    """Só biblioteca padrão (serve no celular). Não segue redirecionamento e não usa proxy: a chave só vai ao endereço configurado."""
    u = urllib.parse.urlsplit(base); t = time.monotonic(); caixa = {}
    if u.scheme == "http" and u.hostname not in ("127.0.0.1", "localhost", "::1"): raise ErroIA("endereco", "http só no próprio PC")
    con = (http.client.HTTPSConnection(u.hostname, u.port, timeout=limite_s, context=ssl.create_default_context()) if u.scheme == "https" else http.client.HTTPConnection(u.hostname, u.port, timeout=limite_s))
    corpo = {"model": modelo, "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": pedido}], "max_tokens": max_tokens, "stream": False,
             "response_format": {"type": "json_schema", "json_schema": {"name": "ops", "strict": True, "schema": schema}}} | (extra or {})
    cab = {"content-type": "application/json"} | ({"authorization": "Bearer " + api_key} if api_key else {})
    def func():
        con.connect(); caixa["s"] = con.sock
        con.request("POST", u.path.rstrip("/") + "/chat/completions", json.dumps(corpo, ensure_ascii=False).encode("utf-8"), cab)
        r = con.getresponse(); return r.status, r.read(2_000_000)
    def derrubar():
        try: caixa["s"].shutdown(socket.SHUT_RDWR)
        except Exception as e: caixa["derrubar"] = repr(e)
    try: st, b = _em_thread(func, limite_s, cancelar, derrubar)
    except TimeoutError: raise ErroIA("demorou", "tempo") from None      # vem antes: TimeoutError também é OSError
    except (OSError, http.client.HTTPException): raise ErroIA("sem_rede", "não consegui falar com o servidor") from None
    finally: con.close()
    if st in (401, 403): raise ErroIA("sem_login", "chave recusada")
    if st == 429: raise ErroIA("ocupado", "limite do serviço")
    if st != 200: raise ErroIA("falhou", f"resposta {st}")
    d = _objeto(b.decode("utf-8", "replace")); c = (d.get("choices") or [{}])[0]
    if c.get("finish_reason") == "length": raise ErroIA("cortado", "cortado")
    m = c.get("message") or {}
    if m.get("refusal"): raise ErroIA("recusa", "recusou")
    us = d.get("usage") or {}
    return Resposta(_objeto(m.get("content")), d.get("model") or modelo, int(us.get("prompt_tokens") or 0), int(us.get("completion_tokens") or 0), None, "local" if u.scheme == "http" else "gratis", round(time.monotonic() - t, 2))
