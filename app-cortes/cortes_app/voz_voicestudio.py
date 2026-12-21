"""VoiceStudio (terceira opção da tela "Voz"): um app GRÁTIS à parte, instalado pela própria pessoa, que roda modelos
de voz no PC dela. O Destaq NÃO traz o VoiceStudio nem copia o código dele (AGPL-3.0): só conversa com
ele pela API local, no endereço que a pessoa informar (padrão http://127.0.0.1:3900).

API usada (a "compatível com ElevenLabs" do VoiceStudio, docs/elevenlabs-api.md no repositório dele):
- GET  /elevenlabs/v1/models                 → os ids eleven_* (= o motor ativo no app) + cada motor instalado
- GET  /elevenlabs/v1/voices                 → perfis de voz (cloned) + "default"
- POST /elevenlabs/v1/voices/add             → clonagem a partir de UMA gravação (multipart: name, files)
- POST /elevenlabs/v1/text-to-speech/{voz}   → fala (JSON: text, model_id, language_code, seed, voice_settings.speed)
Autenticação: no mesmo PC (127.0.0.1) não precisa de chave; de outro aparelho, a chave do VoiceStudio
(OMNIVOICE_API_KEY) vai no cabeçalho xi-api-key.

LICENÇA (crítico): o modelo padrão do VoiceStudio (OmniVoice, k2-fsa) tem pesos CC-BY-NC = só uso NÃO comercial.
Cada motor tem a sua licença; quando a API não informa, o app usa a tabela LICENCAS abaixo e, no que não conhece,
trata como "desconhecida". Motor não comercial ou desconhecido só gera com a confirmação "não vou usar em vídeo
monetizado", e o registro guarda o aviso.

A chave fica no arquivo protegido dados/segredos.protegido (como a da ElevenLabs; 1.7.2): nunca no git, no log ou no diagnóstico.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from pathlib import Path

from . import voz_elevenlabs as el

URL_PADRAO = "http://127.0.0.1:3900"
PAGINA_DOWNLOAD = "https://github.com/debpalash/VoiceStudio/releases/latest"
AVISO_PADRAO = ("O modelo padrão do VoiceStudio (OmniVoice) é só para uso NÃO comercial: não use em vídeo monetizado. "
                "Escolha no VoiceStudio um modelo com licença comercial.")

# id do motor (como aparece em /v1/models) → (licença, pode em canal monetizado?). Conferido nos cards dos modelos em
# 15/12/2026. O que não está aqui é "desconhecida" (pede confirmação). Prefixos valem para variantes (gguf, subprocess).
LICENCAS = [
    (r"omnivoice", "CC-BY-NC 4.0 (só uso não comercial)", False),
    (r"voxcpm", "Apache-2.0", True),
    (r"cosyvoice", "Apache-2.0", True),
    (r"chatterbox", "MIT", True),
    (r"kitten", "Apache-2.0", True),
    (r"f5", "CC-BY-NC 4.0 (só uso não comercial)", False),
    (r"xtts", "Coqui Public Model License (só uso não comercial)", False),
    (r"breeze|audio[-_.]?cpp", "pesquisa / não comercial", False),
]


class ErroVS(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


# ---------------------------------------------------------------- configuração (endereço + chave opcional)
def _cfg() -> dict:
    return dict(el._ler().get("voicestudio") or {})


def _salvar_cfg(c: dict) -> None:
    with el._trava:
        d = el._ler()
        d["voicestudio"] = c
        el._gravar(d)


def _local(url: str) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1") or host.startswith("127.")


def estado() -> dict:
    c = _cfg()
    url = c.get("url") or URL_PADRAO
    return {"url": url, "configurado": bool(c.get("url")), "tem_chave": bool(c.get("chave")),
            "chave_mascarada": el.mascarar(c.get("chave") or ""), "ok": c.get("ok"), "local": _local(url),
            "motor": c.get("motor") or "", "pagina_download": PAGINA_DOWNLOAD, "aviso_padrao": AVISO_PADRAO,
            "gerenciado": bool(c.get("gerenciado"))}


def configurar(url: str | None = None, chave: str | None = None) -> dict:
    c = _cfg()
    if url is not None:
        u = (url or "").strip().rstrip("/") or URL_PADRAO
        if not re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]+(:\d{2,5})?", u):
            raise ErroVS("Endereço inválido. Use algo como http://127.0.0.1:3900 (o padrão do VoiceStudio).")
        c["url"] = u
        c.pop("ok", None)
        c.pop("gerenciado", None)              # endereço digitado = VoiceStudio aberto à parte
    if chave is not None:
        k = (chave or "").strip()
        if k and (len(k) < 8 or not re.fullmatch(r"[A-Za-z0-9_\-.]+", k)):
            raise ErroVS("Essa chave não parece a do VoiceStudio (OMNIVOICE_API_KEY). Copie de novo, sem espaços.")
        if k:
            c["chave"] = k
        else:
            c.pop("chave", None)
        c.pop("ok", None)
    _salvar_cfg(c)
    return estado()


def escolher_motor(motor: str) -> dict:
    c = _cfg()
    c["motor"] = str(motor or "")[:80]
    _salvar_cfg(c)
    return estado()


def esquecer() -> dict:
    with el._trava:
        d = el._ler()
        d.pop("voicestudio", None)
        el._gravar(d)
    return estado()


# ---------------------------------------------------------------- licença de cada motor
def licenca(motor_id: str, info: dict | None = None) -> dict:
    """{texto, comercial: True | False | None (desconhecida)}. A da API (se vier) vale mais que a tabela."""
    info = info or {}
    lic = info.get("license") or info.get("licence") or info.get("license_id") or ""
    if isinstance(lic, dict):
        lic = lic.get("name") or lic.get("id") or ""
    com = info.get("commercial_use", info.get("commercial"))
    if lic:
        t = str(lic)
        if com is None:
            if re.search(r"\bNC\b|non[- ]?commercial|não comercial|research", t, re.I):
                com = False
            elif re.search(r"apache|\bmit\b|bsd|cc[- ]by[- ]4|cc0", t, re.I):
                com = True
        return {"texto": t, "comercial": com if isinstance(com, bool) else None}
    mid = (motor_id or "").lower()
    if mid.startswith("eleven_") or mid in ("", "default"):
        return {"texto": "o motor que estiver ativo no VoiceStudio (licença desconhecida)", "comercial": None}
    for padrao, texto, comercial in LICENCAS:
        if re.search(padrao, mid):
            return {"texto": texto, "comercial": comercial}
    return {"texto": "desconhecida (confira no Gerenciador de modelos do VoiceStudio)", "comercial": None}


# ---------------------------------------------------------------- HTTP
def _http(metodo, url, headers=None, corpo=None, timeout=60.0):
    return el._http(metodo, url, headers, corpo, timeout)


def _pedir(metodo: str, caminho: str, corpo: bytes | None = None, tipo: str | None = "application/json",
           timeout: float = 120.0, acao: str = "", nativa: bool = False) -> tuple[dict, bytes]:
    """nativa=True: rotas próprias do VoiceStudio (/models...); senão, a API compatível com ElevenLabs."""
    c = _cfg()
    if c.get("gerenciado"):                     # VoiceStudio instalado DENTRO do app: liga sozinho, escondido
        from . import voz_voicestudio_local as local
        try:
            local.garantir()
        except local.ErroGerenciado as e:
            raise ErroVS(str(e), e.status) from None
        local.usou()
        c = _cfg()
    base = (c.get("url") or URL_PADRAO).rstrip("/")
    h = {"Accept": "application/json, audio/mpeg"}
    if tipo:
        h["Content-Type"] = tipo
    if c.get("chave"):
        h["xi-api-key"] = c["chave"]                       # rotas /elevenlabs
        h["Authorization"] = f"Bearer {c['chave']}"       # rotas próprias dele
    try:
        st, hd, dados = _http(metodo, f"{base}{'' if nativa else '/elevenlabs'}{caminho}", h, corpo, timeout)
    except el.ErroEleven:
        raise ErroVS("Não consegui falar com o VoiceStudio. Abra o app VoiceStudio neste PC (ele precisa estar "
                     f"aberto) e confira o endereço ({base}).", 503) from None
    if st >= 300:
        cod, msg = el._detalhe(dados)
        msg = el._sem_segredos(msg)
        if st in (401, 403):
            raise ErroVS("O VoiceStudio recusou a chave. Confira a chave (OMNIVOICE_API_KEY) ou deixe em branco se ele "
                         "roda neste mesmo PC.", 401)
        # 404 em /v1/voices/{id} ou em /v1/text-to-speech/{id}: a voz sumiu de lá (o app recria na próxima fala)
        if cod == "voice_not_found" or (st == 404 and ("voice" in caminho or "/text-to-speech/" in caminho)):
            raise ErroVS("Essa voz não existe mais no VoiceStudio. Crie de novo (o app faz isso sozinho na próxima "
                         "fala).", 404)
        if st == 422:
            raise ErroVS(f"O VoiceStudio não aceitou o pedido{(' de ' + acao) if acao else ''}: {msg or 'dados inválidos'}.")
        raise ErroVS(f"O VoiceStudio respondeu com erro {st}{(' ao ' + acao) if acao else ''}: {msg or 'sem detalhes'}.",
                     502 if st >= 500 else 400)
    return hd, dados


def _json(dados: bytes):
    try:
        return json.loads(dados.decode("utf-8"))
    except ValueError:
        raise ErroVS("O VoiceStudio mandou uma resposta que não entendi.", 502) from None


def motores() -> list[dict]:
    """Os motores do VoiceStudio, cada um com a licença. Os ids eleven_* viram um item só: "o motor ativo"."""
    _, dados = _pedir("GET", "/v1/models", tipo=None, acao="listar os modelos", timeout=20)
    j = _json(dados)
    lista = j.get("models") if isinstance(j, dict) else j
    saida, ativo = [], False
    for m in lista or []:
        if not isinstance(m, dict):
            continue
        mid = str(m.get("model_id") or m.get("id") or "")
        if not mid:
            continue
        if mid.startswith("eleven_"):
            ativo = True
            continue
        lic = licenca(mid, m)
        saida.append({"id": mid, "nome": str(m.get("name") or mid), "licenca": lic["texto"],
                      "comercial": lic["comercial"], "clona": m.get("can_do_voice_conversion", True) is not False})
    if ativo:
        lic = licenca("eleven_multilingual_v2")
        saida.insert(0, {"id": "eleven_multilingual_v2", "nome": "O modelo ativo no VoiceStudio",
                         "licenca": lic["texto"], "comercial": None, "clona": True})
    return saida


def vozes() -> list[dict]:
    _, dados = _pedir("GET", "/v1/voices", tipo=None, acao="listar as vozes", timeout=20)
    j = _json(dados)
    return [{"voice_id": v.get("voice_id"), "nome": v.get("name"), "tipo": v.get("category")}
            for v in (j.get("voices") if isinstance(j, dict) else j) or [] if isinstance(v, dict) and v.get("voice_id")]


def testar() -> dict:
    """Confere a conexão (lista modelos e vozes; não gera nada)."""
    try:
        ms, vs = motores(), vozes()
        ok = True
    except ErroVS:
        c = _cfg()
        c["ok"] = False
        _salvar_cfg(c)
        raise
    c = _cfg()
    c["ok"] = ok
    c.setdefault("url", URL_PADRAO)
    _salvar_cfg(c)
    return {**estado(), "motores": ms, "vozes": vs}


def clonar(nome: str, referencia: Path) -> str:
    corpo, tipo = el._multipart({"name": nome[:100], "description": "Voz própria criada no Destaq"},
                                [("files", referencia.name, referencia.read_bytes(), "audio/wav")])
    _, dados = _pedir("POST", "/v1/voices/add", corpo, tipo, acao="criar a voz", timeout=600)
    vid = (_json(dados) or {}).get("voice_id")
    if not vid:
        raise ErroVS("O VoiceStudio não devolveu a voz criada. Tente de novo.", 502)
    return str(vid)


def falar(voice_id: str, texto: str, motor: str, velocidade: float = 1.0, semente: int = 7) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9_\-.:]{1,80}", voice_id or ""):
        raise ErroVS("Voz do VoiceStudio inválida.")
    corpo = json.dumps({"text": texto, "model_id": motor or "eleven_multilingual_v2", "language_code": "pt",
                        "seed": int(semente), "voice_settings": {"speed": max(0.7, min(1.3, float(velocidade)))}}
                       ).encode("utf-8")
    _, dados = _pedir("POST", f"/v1/text-to-speech/{urllib.parse.quote(voice_id, safe='')}"
                              "?output_format=mp3_44100_128", corpo, acao="gerar a fala", timeout=3600)
    if len(dados) < 200:
        raise ErroVS("O VoiceStudio devolveu um áudio vazio. Tente de novo.", 502)
    return dados


def apagar_voz(voice_id: str) -> bool:
    """Apaga a voz lá. O VoiceStudio de dentro do app desligado NÃO é ligado só para isso (levaria minutos): a
    referência some com o perfil e a voz que sobrar lá não atrapalha. True se pediu para apagar."""
    if _cfg().get("gerenciado"):
        from . import voz_voicestudio_local as local
        if not local.estado().get("ligado"):
            return False
    if re.fullmatch(r"[A-Za-z0-9_\-.:]{1,80}", voice_id or ""):
        _pedir("DELETE", f"/v1/voices/{urllib.parse.quote(voice_id, safe='')}", tipo=None, acao="apagar a voz", timeout=20)
        return True
    return False



# ---------------------------------------------------------------- catálogo de modelos (instalar pela API dele)
def catalogo() -> list[dict]:
    """Modelos do Gerenciador de modelos do VoiceStudio, com a licença de cada um."""
    _, dados = _pedir("GET", "/models", tipo=None, acao="listar o catálogo", timeout=30, nativa=True)
    j = _json(dados)
    saida = []
    for m in (j.get("models") if isinstance(j, dict) else j) or []:
        if not isinstance(m, dict) or not m.get("repo_id"):
            continue
        lic = licenca(str(m.get("engine") or m.get("backend_id") or m["repo_id"]), m)
        saida.append({"repo_id": m["repo_id"], "nome": m.get("name") or m.get("label") or m["repo_id"],
                      "instalado": bool(m.get("installed")), "suportado": m.get("supported", True) is not False,
                      "tamanho_gb": round(float(m.get("size_gb") or (m.get("size_bytes") or 0) / 1e9), 1) or None,
                      "licenca": lic["texto"], "comercial": lic["comercial"]})
    return saida


def instalar_modelo(repo_id: str, aceito: bool) -> dict:
    """Baixa um modelo pelo VoiceStudio. As licenças que ele pede só são aceitas com `aceito` (a pessoa leu na tela)."""
    if not re.fullmatch(r"[A-Za-z0-9_.\-/]{3,120}", repo_id or ""):
        raise ErroVS("Modelo inválido.")
    q = urllib.parse.quote(repo_id, safe="")
    _, dados = _pedir("GET", f"/models/licenses/acceptance/{q}", tipo=None, acao="ler a licença", timeout=30, nativa=True)
    termos = _json(dados)
    own = termos.get("acceptance", termos) if isinstance(termos, dict) else {}
    if own.get("required") and not own.get("accepted"):
        if not aceito:
            _, det = _pedir("GET", f"/models/licenses/details/{q}", tipo=None, acao="ler a licença", timeout=30, nativa=True)
            info = (_json(det).get("info") or {}) if isinstance(_json(det), dict) else {}
            raise ErroVS(f"Esse modelo pede para aceitar a licença dele ({info.get('license') or 'veja os termos'}). "
                         "Confirme para continuar.", 428)
        if not own.get("fingerprint"):
            raise ErroVS("O VoiceStudio não mandou os termos da licença. Aceite no próprio VoiceStudio.", 502)
        _pedir("POST", "/models/licenses/accept", json.dumps({"repo_id": repo_id, "fingerprint": own["fingerprint"],
                                                                 "accepted": True}).encode(), acao="aceitar a licença",
               nativa=True)
    _, dados = _pedir("POST", "/models/install", json.dumps({"repo_id": repo_id, "target": "local"}).encode(),
                      acao="instalar o modelo", timeout=60, nativa=True)
    return _json(dados) if dados else {}


def progresso_modelos() -> dict:
    _, dados = _pedir("GET", "/models/install/status", tipo=None, acao="ver os downloads", timeout=20, nativa=True)
    return _json(dados) if dados else {}
