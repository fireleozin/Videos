"""Claude nos dois acessos: assinatura (o programa Claude Code no PC) e chave (SDK da Anthropic)."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .. import config
from . import ErroIA, Resposta, relogio, uso

_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FORA_DO_FORMATO = "O Claude devolveu uma resposta fora do formato esperado. Tente analisar de novo."
SEM_LOGIN = "O Claude Code não está conectado à sua conta. Abra 'Entrar no Claude' no menu do app."

# Na assinatura, nada que leve a cobrança (ou o login) para outro lugar: com ANTHROPIC_API_KEY no Windows, o Claude
# Code usava a CHAVE e o app registrava como assinatura
TIRAR = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS",
         "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")
# Variável que a versão instalada não conhece é ignorada (opção desconhecida derruba o programa: por isso variáveis)
FECHADO = {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",
           "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}


def caminho_claude_code(cfg: dict | None = None) -> str | None:
    """Onde está o Claude Code: configuração, pasta do app no D: ou o PATH."""
    cfg = cfg or {}
    raiz = config.BASE.parent
    proprio = cfg.get("claude_code_caminho") or ""
    # só aceita um caminho configurado se estiver dentro da pasta do app (segurança)
    if proprio and raiz.resolve() not in Path(proprio).resolve().parents:
        proprio = ""
    candidatos = [proprio, os.environ.get("CORTES_CLAUDE", ""),
                  str(raiz / "ferramentas" / "claude" / "claude.exe"), str(raiz / "ferramentas" / "claude" / "claude")]
    for c in candidatos:
        if c and Path(c).is_file():
            return c
    return shutil.which("claude")


def status_claude_code(cfg: dict) -> dict:
    """{instalado, logado, versao}. 'logado' é uma estimativa (existe credencial na pasta de configuração)."""
    exe = caminho_claude_code(cfg)
    if not exe:
        return {"instalado": False, "logado": False, "versao": ""}
    versao = ""
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, timeout=20, creationflags=_SEM_JANELA)
        versao = r.stdout.decode("utf-8", "replace").strip()
    except Exception:  # noqa: BLE001
        pass
    pasta = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    logado = (pasta / ".credentials.json").exists() or bool(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"))
    return {"instalado": True, "logado": logado, "versao": versao}


# ---------------------------------------------------------------- assinatura
def ambiente(max_tokens: int, chat: bool, com_imagem: bool) -> dict:
    """Ambiente do Claude Code: sem chave, sem CLAUDE.md, sem conexões extras e sem contar onde o app está."""
    env = {k: v for k, v in os.environ.items() if k.upper() not in TIRAR}
    env.setdefault("PYTHONUTF8", "1")
    env.update(FECHADO)
    if not com_imagem:                    # com imagem ele abre o arquivo e talvez precise saber a pasta
        env["CLAUDE_CODE_DISABLE_ENVIRONMENT_INFO"] = "1"
    if chat:
        env.update(CLAUDE_CODE_MAX_RETRIES="1", MAX_STRUCTURED_OUTPUT_RETRIES="1",
                   CLAUDE_CODE_MAX_OUTPUT_TOKENS=str(max_tokens))
    else:
        # no lote ninguém espera na frente da tela: mais paciência, e folga para o raciocínio (aqui não é cobrado)
        env.update(CLAUDE_CODE_MAX_RETRIES="4", CLAUDE_CODE_MAX_OUTPUT_TOKENS=str(max(2 * max_tokens, 32000)))
    return env


def _matar(p: subprocess.Popen) -> None:
    """Mata o programa e os filhos. No Windows o `claude` do PATH pode ser um .cmd, que abre outro processo."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=15,
                           creationflags=_SEM_JANELA)
        else:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        p.kill()
    except OSError:
        pass


def _texto_e_imagens(pedido, pasta: Path) -> tuple:
    """(texto do pedido, tem imagem?). As imagens viram arquivos na pasta de trabalho."""
    partes, tem = [], False
    for i, bloco in enumerate(pedido if isinstance(pedido, list) else [{"type": "text", "text": pedido}]):
        if bloco.get("type") == "image":
            arq = pasta / f"imagem_{i}.jpg"
            arq.write_bytes(base64.standard_b64decode(bloco["source"]["data"]))
            partes.append(f"[Imagem para analisar: leia o arquivo {arq.name} nesta pasta com a ferramenta Read.]")
            tem = True
        else:
            partes.append(bloco.get("text", ""))
    return "\n\n".join(partes), tem


def assinatura(cfg: dict, sistema: str, pedido, schema: dict, *, modelo: str, esforco: str, max_tokens: int,
               limite_s: float, cancelar, chat: bool) -> Resposta:
    """Usa o Claude Code instalado no PC (assinatura do Claude da usuária, sem custo de API)."""
    exe = caminho_claude_code(cfg)
    if not exe:
        raise ErroIA("sem_login", "Claude Code não encontrado. Rode o instalador de novo ou veja o guia "
                                  "(Acesso ao Claude).")
    trabalho = config.DADOS / "claude_trabalho"
    trabalho.mkdir(parents=True, exist_ok=True)
    t = time.monotonic()
    # (no Windows a pasta pode continuar presa um instante depois do kill: a sobra não vira erro)
    with tempfile.TemporaryDirectory(dir=trabalho, ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        texto, usa_imagem = _texto_e_imagens(pedido, tmp)
        (tmp / "sistema.txt").write_text(sistema, encoding="utf-8")
        args = [exe, "-p", "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False),
                "--system-prompt-file", str(tmp / "sistema.txt"), "--no-session-persistence", "--effort", esforco,
                "--tools", "Read" if usa_imagem else "", "--permission-mode", "dontAsk", "--strict-mcp-config"]
        if usa_imagem:
            args += ["--allowedTools", "Read"]
        if modelo:   # mesma escolha de modelo da configuração (opus/sonnet/haiku), usando o limite da assinatura
            args += ["--model", modelo]
        try:
            p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 cwd=str(tmp), env=ambiente(max_tokens, chat, usa_imagem), creationflags=_SEM_JANELA,
                                 start_new_session=(os.name != "nt"))
        except OSError as e:
            raise ErroIA("falhou", f"Não consegui abrir o Claude Code ({type(e).__name__}). Rode o instalador de "
                                   "novo.") from None
        try:
            saida, erro = relogio.esperar(lambda: p.communicate(texto.encode("utf-8")), limite_s, cancelar,
                                          lambda: _matar(p))
        except ErroIA as e:
            if e.codigo == "demorou" and not chat:
                raise ErroIA("demorou", "O Claude demorou demais para responder. Tente de novo com menos vídeos no "
                                        "lote.") from None
            raise
        finally:
            if p.poll() is None:
                _matar(p)
    saida, erro = saida.decode("utf-8", "replace").strip(), erro.decode("utf-8", "replace").strip()
    d = _ultimo_json(saida)
    quem, gasto = _quem_respondeu(d, modelo), _uso_assinatura(d)
    base = {"modelo": quem, "entrada": gasto[0], "saida": gasto[1], "usd": d.get("total_cost_usd"), "via": "assinatura"}
    if p.returncode != 0 or d.get("is_error"):
        e = _erro_assinatura(d, saida, erro)
        e.uso = base if gasto[0] else None
        raise e
    if d.get("stop_reason") == "refusal":
        raise ErroIA("recusa", "O Claude se recusou a analisar este material.", uso=base)
    dados = d.get("structured_output")
    if not isinstance(dados, dict):                       # terminou "bem", mas sem o formato: tenta ler o texto solto
        dados = _json_no_texto(d.get("result"))
    if dados is None:
        raise ErroIA("formato", FORA_DO_FORMATO, uso=base)
    return Resposta(dados, quem, gasto[0], gasto[1], d.get("total_cost_usd") or 0.0, "assinatura",
                    round(time.monotonic() - t, 2))


def _ultimo_json(saida: str) -> dict:
    try:
        d = json.loads(saida.splitlines()[-1] if saida else "{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _json_no_texto(texto) -> dict | None:
    s = str(texto or "")
    try:
        d = json.loads(s[s.find("{"): s.rfind("}") + 1])
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _uso_assinatura(d: dict) -> tuple:
    u = d.get("usage") if isinstance(d.get("usage"), dict) else {}
    return (sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
            int(u.get("output_tokens") or 0))


def _quem_respondeu(d: dict, pedido: str) -> str:
    """O modelo que escreveu a resposta: o que mais escreveu em `modelUsage` (pode haver um ajudante pequeno)."""
    m = d.get("modelUsage")
    if isinstance(m, dict) and m:
        return str(max(m, key=lambda k: (m[k] or {}).get("outputTokens") or 0 if isinstance(m[k], dict) else 0))
    return pedido or "claude-opus-5-5"


def _erro_assinatura(d: dict, saida: str, erro: str) -> ErroIA:
    """Traduz a falha do Claude Code. O número do erro vale mais que o texto; "muita gente usando agora" (passa em
    minutos) não pode virar "o limite do seu plano acabou" (só volta em horas)."""
    status, fim = d.get("api_error_status"), str(d.get("terminal_reason") or d.get("subtype") or "")
    texto = " ".join([str(d.get("result") or d.get("errors") or ""), saida[-600:], erro[-600:]]).lower()
    passageiro = "not your usage limit" in texto
    if status in (401, 403) or (status is None and any(k in texto for k in (
            "please run /login", "not logged", "authenticat", "unauthorized", "invalid api key", "oauth token"))):
        return ErroIA("sem_login", SEM_LOGIN)
    if not passageiro and any(k in texto for k in ("usage limit", "limit reached", "hit your limit", "5-hour",
                                                   "weekly limit", "session limit")):
        return ErroIA("limite", "O limite de uso da sua assinatura do Claude acabou por agora. "
                                "Tente mais tarde (ou use o modo sem IA).")
    if status in (429, 500, 502, 503, 504, 529) or passageiro or "overloaded" in texto or "rate limit" in texto:
        return ErroIA("ocupado", "O Claude está com muita gente agora. Tente de novo em alguns minutos.", 60)
    if "structured_output" in fim:
        return ErroIA("formato", FORA_DO_FORMATO)
    if "output token maximum" in texto or "max_output_tokens" in fim:
        return ErroIA("cortado", "A resposta do Claude foi cortada (limite de tamanho). Peça menos coisas de uma vez.")
    if any(k in texto for k in ("connection error", "enotfound", "econnrefused", "econnreset", "getaddrinfo",
                                "fetch failed", "network error")):
        return ErroIA("sem_rede", "Sem conexão com o Claude. Verifique a internet.")
    return ErroIA("falhou", f"O Claude Code falhou: {str(d.get('result') or erro or saida)[-500:]}")


# ---------------------------------------------------------------- chave (SDK)
def _cliente(anthropic, cfg: dict, chat: bool, caixa: dict):
    """Cliente do SDK. Guarda o soquete de cada conexão em `caixa`, para o cancelar soltar uma leitura presa mesmo
    antes de a resposta começar."""
    def anotar(evento: str, info: dict) -> None:
        if evento in ("connection.connect_tcp.complete", "connection.start_tls.complete"):
            try:
                caixa["soquete"] = info["return_value"].get_extra_info("socket")
            except Exception:  # noqa: BLE001
                pass

    def antes(req) -> None:
        req.extensions["trace"] = anotar

    # chat: 45 s de leitura (o servidor pode ficar 30 s calado enquanto monta o JSON). Lote sem internet: desiste de
    # conectar em 30 s e segue no modo sem IA; a resposta em si pode demorar
    tempo = anthropic.Timeout(45.0, connect=10.0) if chat else anthropic.Timeout(900.0, connect=30.0)
    chave = str(cfg.get("anthropic_api_key") or "").strip()
    http = anthropic.DefaultHttpxClient(event_hooks={"request": [antes]}, timeout=tempo)
    return anthropic.Anthropic(**({"api_key": chave} if chave else {}), timeout=tempo, max_retries=1 if chat else 2,
                               http_client=http)


def chave(cfg: dict, sistema: str, pedido, schema: dict, *, modelo: str, esforco: str, max_tokens: int, limite_s: float,
          cancelar, chat: bool) -> Resposta:
    """API da Anthropic com a chave da pessoa."""
    try:
        import anthropic
    except ImportError:
        raise ErroIA("falhou", "Falta a peça que conversa com o Claude neste aparelho. Rode o instalador de "
                               "novo.") from None
    t, caixa = time.monotonic(), {}
    # se o modelo recusar, o próprio servidor tenta outro. O Haiku não tem reserva (a recusa continua recusa)
    reserva = {} if modelo.startswith("claude-haiku") else {"betas": ["server-side-fallback-2026-07-01"],
                                                           "fallbacks": "default"}
    instrucoes = {"type": "text", "text": sistema}
    if not chat:                                          # o crítico relê as mesmas regras minutos depois
        instrucoes["cache_control"] = {"type": "ephemeral"}

    def pedir():
        with _cliente(anthropic, cfg, chat, caixa) as cli:
            # streaming: obrigatório para respostas grandes e evita tempo limite em análises longas
            with cli.beta.messages.stream(
                    model=modelo, max_tokens=max_tokens, system=[instrucoes],
                    output_config={"effort": esforco, "format": {"type": "json_schema", "schema": schema}},
                    messages=[{"role": "user", "content": pedido}], **reserva) as fluxo:
                caixa["fluxo"] = fluxo
                return fluxo.get_final_message()

    def ja_gasto() -> dict | None:
        try:
            return _uso_api(caixa["fluxo"].current_message_snapshot, modelo)
        except Exception:  # noqa: BLE001  (a resposta nem começou: nada a registrar)
            return None
    try:
        resp = relogio.esperar(pedir, limite_s, cancelar, lambda: relogio.soltar(caixa.get("soquete")))
    except ErroIA as e:
        e.uso = ja_gasto()
        raise
    except Exception as e:  # noqa: BLE001
        erro = _erro_api(anthropic, e)
        erro.uso = ja_gasto()
        raise erro from None
    gasto = _uso_api(resp, modelo)
    if resp.stop_reason == "refusal":
        raise ErroIA("recusa", "O Claude se recusou a analisar este material.", uso=gasto)
    if resp.stop_reason in ("max_tokens", "model_context_window_exceeded"):
        raise ErroIA("cortado", "A resposta do Claude foi cortada (limite de tamanho). " +
                     ("Peça menos coisas de uma vez." if chat else "Tente com menos vídeos por lote."), uso=gasto)
    textos = [b.text for b in resp.content if b.type == "text"]
    dados = None
    for s in ("".join(textos), textos[-1] if textos else ""):     # com a reserva, pode sobrar um começo do 1º modelo
        try:
            dados = json.loads(s)
            break
        except ValueError:
            continue
    if not isinstance(dados, dict) or resp.stop_reason == "schema_enforcement_failed":
        raise ErroIA("formato", FORA_DO_FORMATO, uso=gasto)
    return Resposta(dados, gasto["modelo"], gasto["entrada"], gasto["saida"], gasto["usd"], "api",
                    round(time.monotonic() - t, 2))


def _uso_api(resp, modelo: str) -> dict:
    """Tokens e US$ de verdade. Com a reserva do servidor, cada tentativa é cobrada no preço do modelo dela."""
    def soma(u, m) -> tuple:
        lido, gravado = u.cache_read_input_tokens or 0, u.cache_creation_input_tokens or 0
        ent, sai = u.input_tokens or 0, u.output_tokens or 0
        return ent + lido + gravado, sai, uso.custo(m, ent, sai, lido, gravado)
    quem = str(resp.model or modelo)
    voltas = [i for i in getattr(resp.usage, "iterations", None) or [] if getattr(i, "type", "") in (
        "message", "fallback_message")]
    partes = [soma(i, str(getattr(i, "model", None) or quem)) for i in voltas] or [soma(resp.usage, quem)]
    return {"modelo": quem, "entrada": sum(p[0] for p in partes), "saida": sum(p[1] for p in partes),
            "usd": sum(p[2] for p in partes), "via": "api"}


def _erro_api(anthropic, e: Exception) -> ErroIA:
    """Erro do SDK -> ErroIA. O tempo esgotado vem antes: ele também é um erro de conexão."""
    if isinstance(e, anthropic.AuthenticationError):
        return ErroIA("sem_login", "Chave da API da Anthropic inválida ou ausente. Configure em ⚙️ Configurações.")
    if isinstance(e, anthropic.PermissionDeniedError):
        return ErroIA("sem_login", "A chave da API não tem permissão (confira créditos e plano no console da "
                                   "Anthropic).")
    if isinstance(e, anthropic.RateLimitError):
        if _codigo_detalhe(e) == "enforced_spend_limit_reached":
            return ErroIA("limite", "O limite de gasto da sua conta na Anthropic acabou neste mês.")
        return ErroIA("ocupado", "Limite de uso da API atingido. Tente de novo em alguns minutos.", _espera(e))
    if isinstance(e, anthropic.APITimeoutError):
        return ErroIA("demorou", relogio.MSG["demorou"])
    if isinstance(e, anthropic.APIConnectionError):
        return ErroIA("sem_rede", "Sem conexão com a API da Anthropic. Verifique a internet.")
    if isinstance(e, anthropic.APIStatusError):
        if e.status_code == 402:
            return ErroIA("limite", "Acabou o crédito da sua conta na Anthropic. Confira em Configurações.")
        if e.status_code >= 500:
            return ErroIA("ocupado", f"O Claude está com problema agora ({e.status_code}). Tente de novo em alguns "
                                     "minutos.", _espera(e) or 60)
        return ErroIA("falhou", f"Erro da API da Anthropic ({e.status_code}): {str(e.message)[:300]}")
    # sem chave nenhuma o SDK nem chega a chamar: cada versão reclama de um jeito
    if type(e).__name__ == "CredentialsError" or (isinstance(e, (TypeError, anthropic.AnthropicError))
                                                  and "authentication" in str(e).lower()):
        return ErroIA("sem_login", "Chave da API da Anthropic inválida ou ausente. Configure em ⚙️ Configurações.")
    if isinstance(e, ValueError):                         # o SDK não conseguiu ler o JSON que chegou
        return ErroIA("formato", FORA_DO_FORMATO)
    return ErroIA("falhou", f"O Claude não respondeu ({type(e).__name__}).")


def _espera(e) -> int:
    try:
        return max(0, min(int(float(e.response.headers.get("retry-after") or 0)), 86400))
    except (AttributeError, TypeError, ValueError):
        return 0


def _codigo_detalhe(e) -> str:
    try:
        return str(e.body["error"]["details"]["error_code"])
    except (AttributeError, KeyError, TypeError):
        return ""


def aquecer() -> None:
    """Carrega o SDK fora da hora do uso (leva 2 a 3 s num PC lento). Chamar em segundo plano ao abrir a aba."""
    try:
        import anthropic  # noqa: F401
    except ImportError:
        pass
