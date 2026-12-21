"""ElevenLabs (opção PAGA da tela "Voz"): clonar a voz e gerar fala pela conta da própria pessoa.

Duas formas de ligar, e as duas podem ficar ligadas ao mesmo tempo:
- **Chave de API** (Perfil › API Keys no site da ElevenLabs): usa a API REST oficial (api.elevenlabs.io). Faz tudo:
  clonar a voz dentro do app (POST /v1/voices/add, exige plano pago), gerar fala (POST /v1/text-to-speech) e mostrar
  o saldo (GET /v1/user/subscription).
- **Entrar com ElevenLabs** (OAuth com PKCE, sem chave): o login da ElevenLabs só vale para o servidor MCP hospedado
  deles (https://api.elevenlabs.io/v1/mcp). Pelo login dá para listar as vozes da conta e gerar fala. Clonar uma voz
  nova pelo login só funciona se o MCP tiver uma ferramenta de clonagem (o app procura em tools/list); se não tiver,
  a tela pede a chave para clonar e continua gerando pelo login.

Privacidade e segurança:
- A chave e os tokens ficam SÓ neste PC, no arquivo protegido dados/segredos.protegido (1.7.2; antes dados/voz/segredos.json, em texto puro; a pasta dados nunca vai para o GitHub), fora do
  config.json: nada de chave em /api/config, no diagnóstico, no app.log ou em mensagens de erro.
- Toda mensagem de erro passa por `_sem_segredos` antes de sair daqui.
- O app NUNCA usa a conta de outra pessoa: cada cliente usa a própria chave/login.

Para testar sem internet, os testes trocam `_http` por uma versão falsa (tests/unit/test_voz_elevenlabs.py).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from . import config

API = "https://api.elevenlabs.io"
MCP_URL = "https://api.elevenlabs.io/v1/mcp"
AUTORIZAR_URL = "https://elevenlabs.io/app/oauth/authorize"
TOKEN_URL = "https://api.us.elevenlabs.io/v1/oauth/token"
REVOGAR_URL = "https://api.us.elevenlabs.io/v1/oauth/revoke"
# client_id do app = endereço (https) de um documento de metadados do cliente (CIMD). O JSON está em
# docs/elevenlabs-client.json e precisa estar publicado NESTE endereço para o "Entrar com ElevenLabs" funcionar.
def _client_id_padrao() -> str:
    from .atualizacao import RAMO, REPO
    return f"https://raw.githubusercontent.com/{REPO}/{RAMO}/app-cortes/docs/elevenlabs-client.json"


CLIENT_ID_URL = os.environ.get("CORTES_ELEVENLABS_CLIENT_ID") or _client_id_padrao()
ESCOPOS = "text_to_speech voice_generation flows user_read"
PAGINA_CHAVES = "https://elevenlabs.io/app/settings/api-keys"
PAGINA_VOZES = "https://elevenlabs.io/app/voice-lab"
MODELO = "eleven_multilingual_v2"          # fala português do Brasil; 1 crédito por caractere
CREDITOS_POR_CARACTERE = {"eleven_multilingual_v2": 1.0, "eleven_v3": 1.0, "eleven_flash_v2_5": 0.5,
                          "eleven_turbo_v2_5": 0.5}
CONFIRMAR_ACIMA = 1000                     # caracteres: acima disso a tela pede confirmação do gasto
LIMITE_TEXTO = 5000                        # por pedido (o próprio limite do modelo multilingual v2 é 10 000)

_trava = threading.Lock()
_pkce: dict = {}                           # state -> {verificador, criado}: login em andamento (só na memória)


class ErroEleven(Exception):
    """Erro já explicado em português, pronto para a tela."""

    def __init__(self, msg: str, status: int = 400, codigo: str = ""):
        super().__init__(msg)
        self.status = status
        self.codigo = codigo


# ---------------------------------------------------------------- segredos (só neste PC)
def _arq() -> Path:
    """Arquivo ANTIGO, em texto puro (até a 1.7.1). 1.7.2: só é lido enquanto a migração não rodou."""
    return config.DADOS / "voz" / "segredos.json"


def _ler() -> dict:
    """Chave, login e VoiceStudio. 1.7.2: no arquivo protegido (segredos.py); o texto puro antigo vale enquanto não
    migrou. Arquivo protegido que o Windows não abre: {} (a tela pede para colar a chave de novo)."""
    try:
        d = json.loads(_arq().read_text(encoding="utf-8"))
        if isinstance(d, dict) and d:
            return d
    except (OSError, ValueError):
        pass
    from . import segredos
    d = segredos.ler_ou_vazio(segredos.VOZ, {})
    return dict(d) if isinstance(d, dict) else {}


def _gravar(d: dict) -> None:
    """Grava no arquivo protegido e só então apaga o texto puro antigo (se ainda existir)."""
    from . import segredos
    segredos.definir(segredos.VOZ, dict(d) or None)
    if _arq().exists():
        segredos._apagar_texto_puro(_arq())


def _chave() -> str:
    return str(_ler().get("chave") or "").strip()


def mascarar(chave: str) -> str:
    """sk_1234…abcd: o suficiente para a pessoa reconhecer qual chave é, sem mostrar a chave."""
    c = (chave or "").strip()
    if not c:
        return ""
    if len(c) <= 10:
        return "•" * len(c)
    return f"{c[:3]}…{c[-4:]}"


def _sem_segredos(texto: str) -> str:
    """Tira a chave e os tokens de qualquer texto (erro, log) antes de mostrar ou gravar."""
    t = str(texto or "")
    d = _ler()
    for s in (d.get("chave"), (d.get("oauth") or {}).get("access_token"), (d.get("oauth") or {}).get("refresh_token"),
              (d.get("voicestudio") or {}).get("chave")):
        if s and len(str(s)) >= 6:
            t = t.replace(str(s), "[oculto]")
    t = re.sub(r"sk_[A-Za-z0-9]{16,}", "[chave-elevenlabs]", t)
    t = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{12,}", r"\1[oculto]", t)
    return t


def salvar_chave(chave: str) -> dict:
    chave = (chave or "").strip()
    if not chave:
        raise ErroEleven("Cole a chave da API da ElevenLabs (começa com sk_).")
    if len(chave) < 20 or not re.fullmatch(r"[A-Za-z0-9_\-]+", chave):
        raise ErroEleven("Essa chave não parece uma chave da ElevenLabs. Copie de novo em Perfil › API Keys "
                         "(começa com sk_), sem espaços.")
    with _trava:
        d = _ler()
        d["chave"] = chave
        d.pop("chave_ok", None)
        _gravar(d)
    return estado()


def remover_chave() -> dict:
    with _trava:
        d = _ler()
        d.pop("chave", None)
        d.pop("chave_ok", None)
        _gravar(d)
    return estado()


def estado() -> dict:
    """O que a tela precisa saber, SEM a chave nem os tokens."""
    d = _ler()
    oauth = d.get("oauth") or {}
    return {
        "tem_chave": bool(d.get("chave")),
        "chave_mascarada": mascarar(d.get("chave") or ""),
        "chave_ok": d.get("chave_ok"),
        "logado": bool(oauth.get("access_token")),
        "login_desde": oauth.get("criado"),
        "mcp_clona": oauth.get("mcp_clona"),                 # None = ainda não conferido
        "login_disponivel": bool(CLIENT_ID_URL),
        "pagina_chaves": PAGINA_CHAVES,
        "pagina_vozes": PAGINA_VOZES,
        "modelo": MODELO,
        "confirmar_acima": CONFIRMAR_ACIMA,
        "limite_texto": LIMITE_TEXTO,
    }


# ---------------------------------------------------------------- HTTP (troca nos testes)
def _http(metodo: str, url: str, headers: dict | None = None, corpo: bytes | None = None,
          timeout: float = 60.0) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, data=corpo, method=metodo, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b""
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroEleven("Não consegui falar com a ElevenLabs. Confira a internet e tente de novo. "
                         f"({_sem_segredos(getattr(e, 'reason', e))})", 503, "sem_internet") from None


def _detalhe(corpo: bytes) -> tuple[str, str]:
    """(status, mensagem) do erro no formato da ElevenLabs: {"detail": {"status": "...", "message": "..."}}."""
    try:
        j = json.loads(corpo.decode("utf-8", "replace"))
    except ValueError:
        return "", corpo.decode("utf-8", "replace")[:300]
    det = j.get("detail", j) if isinstance(j, dict) else j
    if isinstance(det, dict):
        return str(det.get("status") or det.get("code") or ""), str(det.get("message") or "")
    if isinstance(det, list):
        return "validacao", "; ".join(str(x.get("msg", x)) if isinstance(x, dict) else str(x) for x in det)[:300]
    return "", str(det)[:300]


def explicar(status: int, corpo: bytes, acao: str = "") -> ErroEleven:
    """Erro da ElevenLabs em português simples (sem a chave)."""
    cod, msg = _detalhe(corpo)
    c = f"{cod} {msg}".lower()
    if "quota" in c or "credits" in c and "exceed" in c:
        t = ("Acabaram os créditos da sua conta ElevenLabs neste mês. Veja o saldo e o plano no site da ElevenLabs "
             "ou use a opção \"No meu PC (grátis)\".")
        return ErroEleven(t, 402, "sem_creditos")
    if "instant_voice_cloning" in c or "can_not_use" in c or ("voice" in c and "subscription" in c) \
            or "voice_limit" in c or "upgrade" in c:
        if "voice_limit" in c:
            return ErroEleven("Sua conta ElevenLabs já tem o máximo de vozes do plano. Apague uma voz antiga no site "
                              "(Vozes › Minhas vozes) e tente de novo.", 403, "limite_vozes")
        return ErroEleven("Clonar voz na ElevenLabs precisa de plano pago (a partir do Starter). O plano grátis só "
                          "usa as vozes prontas. Assine no site da ElevenLabs ou use \"No meu PC (grátis)\".",
                          403, "plano")
    if "missing_permissions" in c or "permission" in c:
        return ErroEleven("A chave não tem permissão para isso. No site da ElevenLabs, em Perfil › API Keys, edite a "
                          "chave e libere \"Text to Speech\", \"Voices\" (escrita) e \"User\" (leitura).",
                          403, "permissao")
    if status == 401 or "invalid_api_key" in c or "unauthorized" in c:
        return ErroEleven("A ElevenLabs recusou a chave (ou o login expirou). Confira se copiou a chave inteira, "
                          "ou entre de novo.", 401, "chave_invalida")
    if "unusual_activity" in c or "free_users_not_allowed" in c:
        return ErroEleven("A ElevenLabs bloqueou o uso grátis por \"atividade incomum\" (comum com VPN ou várias "
                          "contas). Só um plano pago libera.", 403, "bloqueado")
    if status == 429 or "too_many" in c or "system_busy" in c:
        return ErroEleven("A ElevenLabs está ocupada ou você mandou pedidos demais ao mesmo tempo. Espere um "
                          "minuto e tente de novo.", 429, "ocupado")
    if status == 422 or cod == "validacao":
        return ErroEleven(f"A ElevenLabs não aceitou o pedido{(' de ' + acao) if acao else ''}: "
                          f"{_sem_segredos(msg) or 'dados inválidos'}.", 400, "invalido")
    if status >= 500:
        return ErroEleven("A ElevenLabs teve um problema do lado dela. Tente de novo em alguns minutos.", 502,
                          "servidor")
    return ErroEleven(f"A ElevenLabs respondeu com erro {status}{(' ao ' + acao) if acao else ''}: "
                      f"{_sem_segredos(msg) or 'sem detalhes'}.", 400 if status < 500 else 502, cod or "erro")


def _rest(metodo: str, caminho: str, corpo: bytes | None = None, tipo: str | None = "application/json",
          acao: str = "", timeout: float = 120.0) -> tuple[dict, bytes]:
    chave = _chave()
    if not chave:
        raise ErroEleven("Adicione sua chave da API da ElevenLabs para usar essa função.", 400, "sem_chave")
    h = {"xi-api-key": chave, "Accept": "application/json, audio/mpeg"}
    if tipo:
        h["Content-Type"] = tipo
    st, hd, dados = _http(metodo, API + caminho, h, corpo, timeout)
    if st >= 300:
        raise explicar(st, dados, acao)
    return hd, dados


# ---------------------------------------------------------------- chave: conta e saldo
def assinatura() -> dict:
    """Saldo da conta pela chave: {plano, usados, limite, restantes, renova_em, pode_clonar}."""
    _, dados = _rest("GET", "/v1/user/subscription", tipo=None, acao="ler o saldo", timeout=30)
    try:
        j = json.loads(dados.decode("utf-8"))
    except ValueError:
        raise ErroEleven("A ElevenLabs mandou uma resposta que não entendi ao ler o saldo.", 502) from None
    usados, limite = int(j.get("character_count") or 0), int(j.get("character_limit") or 0)
    return {"plano": str(j.get("tier") or ""), "usados": usados, "limite": limite,
            "restantes": max(0, limite - usados), "renova_em": j.get("next_character_count_reset_unix"),
            "pode_clonar": bool(j.get("can_use_instant_voice_cloning")), "status": str(j.get("status") or "")}


def testar_chave() -> dict:
    """Confere a chave com o pedido mais barato (saldo da conta: não gasta crédito)."""
    try:
        conta = assinatura()
        ok = True
    except ErroEleven as e:
        if e.codigo == "permissao":        # chave válida, só sem permissão de ler a conta
            conta, ok = None, True
        else:
            with _trava:
                d = _ler()
                if d.get("chave"):
                    d["chave_ok"] = False
                    _gravar(d)
            raise
    with _trava:
        d = _ler()
        if d.get("chave"):
            d["chave_ok"] = ok
            _gravar(d)
    return {"ok": ok, "conta": conta, **estado()}


def estimar(texto: str, modelo: str = MODELO) -> dict:
    n = len((texto or "").strip())
    cred = int(round(n * CREDITOS_POR_CARACTERE.get(modelo, 1.0)))
    return {"caracteres": n, "creditos": cred, "confirmar": n > CONFIRMAR_ACIMA, "modelo": modelo}


# ---------------------------------------------------------------- multipart (clonar com arquivos)
def _multipart(campos: dict, arquivos: list[tuple[str, str, bytes, str]]) -> tuple[bytes, str]:
    limite = "----estudio" + uuid.uuid4().hex
    partes = []
    for k, v in campos.items():
        partes.append(f"--{limite}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
    for campo, nome, dados, tipo in arquivos:
        partes.append(f"--{limite}\r\nContent-Disposition: form-data; name=\"{campo}\"; filename=\"{nome}\"\r\n"
                      f"Content-Type: {tipo}\r\n\r\n".encode("utf-8") + dados + b"\r\n")
    partes.append(f"--{limite}--\r\n".encode())
    return b"".join(partes), f"multipart/form-data; boundary={limite}"


def clonar_com_chave(nome: str, referencia: Path, descricao: str = "") -> str:
    """Clonagem instantânea (IVC) pela chave: manda a gravação de referência e devolve o voice_id."""
    corpo, tipo = _multipart(
        {"name": nome[:100], "description": (descricao or "Voz própria criada no Destaq")[:500],
         "remove_background_noise": "true"},
        [("files", referencia.name, referencia.read_bytes(), "audio/wav")])
    _, dados = _rest("POST", "/v1/voices/add", corpo, tipo, acao="clonar a voz", timeout=180)
    try:
        vid = json.loads(dados.decode("utf-8")).get("voice_id")
    except ValueError:
        vid = None
    if not vid:
        raise ErroEleven("A ElevenLabs não devolveu a voz criada. Tente de novo.", 502)
    return str(vid)


def apagar_voz_com_chave(voice_id: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9]{6,64}", voice_id or ""):
        return
    _rest("DELETE", f"/v1/voices/{voice_id}", tipo=None, acao="apagar a voz", timeout=30)


def falar_com_chave(voice_id: str, texto: str, velocidade: float = 1.0, modelo: str = MODELO) -> bytes:
    """Gera a fala (MP3 44,1 kHz) com a chave. Velocidade da própria ElevenLabs: 0,7 a 1,2."""
    if not re.fullmatch(r"[A-Za-z0-9]{6,64}", voice_id or ""):
        raise ErroEleven("Voz da ElevenLabs inválida. Crie o perfil de novo.")
    corpo = json.dumps({"text": texto, "model_id": modelo,
                        "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "style": 0.0,
                                           "use_speaker_boost": True,
                                           "speed": max(0.7, min(1.2, float(velocidade)))}}).encode("utf-8")
    _, dados = _rest("POST", f"/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128", corpo,
                     acao="gerar a fala", timeout=300)
    if len(dados) < 200:
        raise ErroEleven("A ElevenLabs devolveu um áudio vazio. Tente de novo.", 502)
    return dados


# ---------------------------------------------------------------- login (OAuth + PKCE)
def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def url_login(redirect_uri: str) -> str:
    """Endereço para abrir no navegador. O retorno chega em /api/voz/elevenlabs/retorno."""
    if not CLIENT_ID_URL:
        raise ErroEleven("O login da ElevenLabs ainda não está disponível nesta versão. Use a chave de API.")
    verificador = _b64(secrets.token_bytes(48))
    state = _b64(secrets.token_bytes(18))
    agora = time.time()
    with _trava:
        for k in [k for k, v in _pkce.items() if agora - v["criado"] > 900]:
            _pkce.pop(k, None)
        _pkce[state] = {"verificador": verificador, "criado": agora, "redirect": redirect_uri}
    q = {"response_type": "code", "client_id": CLIENT_ID_URL, "redirect_uri": redirect_uri,
         "scope": ESCOPOS, "state": state, "code_challenge": _b64(hashlib.sha256(verificador.encode()).digest()),
         "code_challenge_method": "S256", "resource": MCP_URL}
    return AUTORIZAR_URL + "?" + urllib.parse.urlencode(q)


def _guardar_tokens(j: dict, anterior: dict | None = None) -> None:
    if not j.get("access_token"):
        raise ErroEleven("A ElevenLabs não devolveu o acesso. Tente entrar de novo.", 502)
    anterior = anterior or {}
    oauth = {"access_token": j["access_token"],
             "refresh_token": j.get("refresh_token") or anterior.get("refresh_token"),
             "expira": time.time() + float(j.get("expires_in") or 3600) - 60,
             "escopo": j.get("scope") or ESCOPOS, "criado": anterior.get("criado") or time.time(),
             "mcp_clona": anterior.get("mcp_clona")}
    with _trava:
        d = _ler()
        d["oauth"] = oauth
        _gravar(d)


def concluir_login(code: str, state: str) -> dict:
    with _trava:
        p = _pkce.pop(state or "", None)
    if not p or time.time() - p["criado"] > 900:
        raise ErroEleven("Esse login expirou ou não foi aberto por este app. Clique em \"Entrar com ElevenLabs\" "
                         "de novo.", 400, "state")
    corpo = urllib.parse.urlencode({"grant_type": "authorization_code", "code": code, "redirect_uri": p["redirect"],
                                    "client_id": CLIENT_ID_URL, "code_verifier": p["verificador"],
                                    "resource": MCP_URL}).encode()
    st, _, dados = _http("POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded",
                                             "Accept": "application/json"}, corpo, 30)
    if st >= 300:
        raise explicar(st, dados, "entrar")
    _guardar_tokens(json.loads(dados.decode("utf-8")))
    return estado()


def _token() -> str:
    """Token de acesso válido (renova sozinho quando está para vencer)."""
    oauth = _ler().get("oauth") or {}
    if not oauth.get("access_token"):
        raise ErroEleven("Entre com a sua conta ElevenLabs (ou use a chave de API).", 400, "sem_login")
    if time.time() < float(oauth.get("expira") or 0):
        return oauth["access_token"]
    if not oauth.get("refresh_token"):
        raise ErroEleven("O login da ElevenLabs expirou. Clique em \"Entrar com ElevenLabs\" de novo.", 401,
                         "login_expirou")
    corpo = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": oauth["refresh_token"],
                                    "client_id": CLIENT_ID_URL, "resource": MCP_URL}).encode()
    st, _, dados = _http("POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded",
                                             "Accept": "application/json"}, corpo, 30)
    if st >= 300:
        raise ErroEleven("O login da ElevenLabs expirou. Clique em \"Entrar com ElevenLabs\" de novo.", 401,
                         "login_expirou")
    _guardar_tokens(json.loads(dados.decode("utf-8")), oauth)
    return _ler()["oauth"]["access_token"]


def sair() -> dict:
    """Sai da conta: revoga o token na ElevenLabs (se der) e apaga do PC de qualquer jeito."""
    oauth = _ler().get("oauth") or {}
    for tok, tipo in ((oauth.get("refresh_token"), "refresh_token"), (oauth.get("access_token"), "access_token")):
        if tok:
            try:
                _http("POST", REVOGAR_URL, {"Content-Type": "application/x-www-form-urlencoded"},
                      urllib.parse.urlencode({"token": tok, "token_type_hint": tipo,
                                              "client_id": CLIENT_ID_URL}).encode(), 15)
            except ErroEleven:
                pass                       # sem internet: apaga daqui mesmo assim
    with _trava:
        d = _ler()
        d.pop("oauth", None)
        _gravar(d)
    _mcp_sessao.clear()
    return estado()


# ---------------------------------------------------------------- MCP hospedado (JSON-RPC por HTTP)
_mcp_sessao: dict = {}


def _ler_rpc(hd: dict, dados: bytes) -> dict:
    """Resposta do MCP: JSON direto ou um fluxo SSE ("data: {...}")."""
    txt = dados.decode("utf-8", "replace")
    if "text/event-stream" in (hd.get("content-type") or "") or txt.lstrip().startswith(("event:", "data:")):
        ultimo = None
        for linha in txt.splitlines():
            if linha.startswith("data:"):
                try:
                    j = json.loads(linha[5:].strip())
                except ValueError:
                    continue
                if isinstance(j, dict) and ("result" in j or "error" in j):
                    ultimo = j
        return ultimo or {}
    try:
        return json.loads(txt)
    except ValueError:
        return {}


def _rpc(metodo: str, params: dict | None = None, notificacao: bool = False) -> dict:
    h = {"Authorization": f"Bearer {_token()}", "Content-Type": "application/json",
         "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"}
    if _mcp_sessao.get("id"):
        h["Mcp-Session-Id"] = _mcp_sessao["id"]
    msg = {"jsonrpc": "2.0", "method": metodo, **({"params": params} if params is not None else {})}
    if not notificacao:
        msg["id"] = uuid.uuid4().hex[:8]
    st, hd, dados = _http("POST", MCP_URL, h, json.dumps(msg).encode(), 120)
    if st == 404 and _mcp_sessao.get("id"):
        _mcp_sessao.clear()                # sessão do MCP venceu: começa outra
        return _rpc_iniciado(metodo, params, notificacao)
    if st >= 300:
        raise explicar(st, dados, "usar a conta")
    if hd.get("mcp-session-id"):
        _mcp_sessao["id"] = hd["mcp-session-id"]
    if notificacao:
        return {}
    j = _ler_rpc(hd, dados)
    if j.get("error"):
        raise ErroEleven(f"A ElevenLabs recusou o pedido: {_sem_segredos(j['error'].get('message', ''))}", 400)
    return j.get("result") or {}


def _rpc_iniciado(metodo: str, params: dict | None = None, notificacao: bool = False) -> dict:
    if not _mcp_sessao.get("pronto"):
        _rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                            "clientInfo": {"name": "estudio-de-cortes", "version": "1.6"}})
        _rpc("notifications/initialized", notificacao=True)
        _mcp_sessao["pronto"] = True
    return _rpc(metodo, params, notificacao)


def _conteudo(res: dict):
    """Resultado de uma ferramenta do MCP: structuredContent ou o JSON que vem no texto."""
    if res.get("isError"):
        txt = " ".join(c.get("text", "") for c in res.get("content") or [] if isinstance(c, dict))
        raise ErroEleven(f"A ElevenLabs recusou: {_sem_segredos(txt)[:300] or 'sem detalhes'}", 400)
    if isinstance(res.get("structuredContent"), dict):
        return res["structuredContent"]
    for c in res.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "text":
            try:
                return json.loads(c["text"])
            except (ValueError, TypeError):
                return {"texto": c.get("text")}
    return {}


def ferramentas_mcp() -> list[str]:
    nomes = [t.get("name", "") for t in (_rpc_iniciado("tools/list").get("tools") or [])]
    clona = next((n for n in nomes if re.search(r"(clone|clonar|voices?_add|add_voice|instant_voice|ivc)", n, re.I)),
                 None)
    with _trava:
        d = _ler()
        if d.get("oauth"):
            d["oauth"]["mcp_clona"] = bool(clona)
            d["oauth"]["mcp_ferramenta_clonar"] = clona
            _gravar(d)
    return nomes


def ferramenta_clonar_mcp() -> str | None:
    oauth = _ler().get("oauth") or {}
    if oauth.get("mcp_clona") is None:
        ferramentas_mcp()
        oauth = _ler().get("oauth") or {}
    return oauth.get("mcp_ferramenta_clonar")


def vozes_da_conta() -> list[dict]:
    """Vozes da conta: pela chave (REST) se houver; senão pelo login (MCP)."""
    if _chave():
        _, dados = _rest("GET", "/v2/voices?page_size=100&voice_type=personal", tipo=None, acao="listar as vozes",
                         timeout=30)
        j = json.loads(dados.decode("utf-8"))
        return [{"voice_id": v.get("voice_id"), "nome": v.get("name"), "tipo": v.get("category")}
                for v in j.get("voices") or [] if v.get("voice_id")]
    res = _conteudo(_rpc_iniciado("tools/call", {"name": "creative_list_voices",
                                                 "arguments": {"languages": ["pt"], "page_size": 100}}))
    lista = res.get("voices") if isinstance(res, dict) else res
    return [{"voice_id": v.get("voice_id") or v.get("id"), "nome": v.get("name"), "tipo": v.get("category")}
            for v in lista or [] if isinstance(v, dict) and (v.get("voice_id") or v.get("id"))]


def _links(obj) -> list[str]:
    """Todos os endereços de arquivo de áudio dentro da resposta (generation_links e parecidos)."""
    achados = []
    if isinstance(obj, str):
        if re.match(r"https://", obj):
            achados.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("canvas_url", "edit_url", "view_url"):
                continue
            achados += _links(v)
    elif isinstance(obj, list):
        for v in obj:
            achados += _links(v)
    return achados


def falar_com_login(voice_id: str, texto: str, cancelado=lambda: False, estimar_so: bool = False) -> bytes | dict:
    """Gera a fala pelo MCP hospedado: dispara, espera terminar e baixa o arquivo."""
    args = {"prompt": texto, "model_id": MODELO, "voice_id": voice_id, "generations_count": 1}
    if estimar_so:
        return _conteudo(_rpc_iniciado("tools/call", {"name": "creative_generate_speech",
                                                      "arguments": {**args, "estimate_only": True}}))
    ini = _conteudo(_rpc_iniciado("tools/call", {"name": "creative_generate_speech", "arguments": args}))
    flow, sessoes = ini.get("flow_id"), ini.get("session_ids") or []
    if not flow or not sessoes:
        raise ErroEleven("A ElevenLabs não começou a gerar a fala. Tente de novo.", 502)
    espera = float(ini.get("poll_after_seconds") or 3)
    fim = time.time() + 600
    while time.time() < fim:
        if cancelado():
            raise ErroEleven("Cancelado.", 400, "cancelado")
        time.sleep(max(1.0, min(espera, 15.0)))
        st = _conteudo(_rpc_iniciado("tools/call", {"name": "creative_get_flow_run_status",
                                                    "arguments": {"flow_id": flow, "session_ids": sessoes}}))
        if st.get("has_failures"):
            raise ErroEleven("A ElevenLabs não conseguiu gerar essa fala (confira os créditos da conta).", 502)
        if st.get("all_completed"):
            links = _links(st.get("generation_links") or st)
            if not links:
                raise ErroEleven("A ElevenLabs terminou, mas não mandou o arquivo. Tente de novo.", 502)
            s, _, dados = _http("GET", links[0], {}, None, 120)
            if s >= 300 or len(dados) < 200:
                raise ErroEleven("Não consegui baixar o áudio gerado pela ElevenLabs.", 502)
            return dados
        espera = float(st.get("poll_after_seconds") or espera)
    raise ErroEleven("A ElevenLabs demorou demais para gerar a fala. Tente de novo.", 504)


def clonar_com_login(nome: str, referencia: Path) -> str:
    """Clonagem pelo login: só se o MCP tiver ferramenta para isso. Hoje o MCP hospedado não tem (só "criar voz
    por descrição"), então a tela pede a chave. Fica aqui para quando a ElevenLabs liberar."""
    ferr = ferramenta_clonar_mcp()
    if not ferr:
        raise ErroEleven("Para clonar pela conta logada, adicione também sua chave de API (a ElevenLabs ainda não "
                         "deixa clonar só com o login). Depois disso o app continua gerando a fala pelo login.",
                         400, "precisa_chave")
    audio = base64.b64encode(referencia.read_bytes()).decode()
    res = _conteudo(_rpc_iniciado("tools/call", {"name": ferr, "arguments": {"name": nome, "audio_base64": audio}}))
    vid = res.get("voice_id") if isinstance(res, dict) else None
    if not vid:
        raise ErroEleven("A ElevenLabs não devolveu a voz criada. Use a chave de API para clonar.", 502,
                         "precisa_chave")
    return str(vid)
