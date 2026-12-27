"""Instagram pela API oficial da Meta, na conta da própria pessoa (acesso comum, sem análise). A chave é da Página ligada ao Instagram e fica só no
arquivo protegido; ela vai no cabeçalho, nunca no endereço (endereço aparece em registro)."""
from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import base

VERSAO = "v25.0"
GRAPH = "https://graph.facebook.com"
ENVIO = "https://rupload.facebook.com"
PRECISA = ("instagram_basic", "instagram_content_publish", "pages_show_list")
BLOCO = 1024 * 1024
_CONTA = {190, 102, 10, 200, 803}
_LIMITE = {4, 17, 32, 613, 9}
_PASSA = {1, 2}


def _erro_da_meta(status: int, corpo: bytes) -> base.ErroRede:
    try:
        e = json.loads(corpo.decode("utf-8", "replace")).get("error") or {}
    except (ValueError, AttributeError):
        e = {}
    cod = e.get("code")
    if cod in _CONTA:
        return base.ErroRede("O Instagram não aceitou mais a chave. Conecte a conta de novo.", "conta")
    if cod in _LIMITE or status == 429:
        return base.ErroRede("O Instagram pediu para esperar: muitas postagens ou pedidos em pouco tempo.", "limite")
    if cod in _PASSA or e.get("is_transient") or status >= 500:
        return base.ErroRede("O Instagram está com problema agora.", "passa")
    dito = str(e.get("error_user_msg") or e.get("error_user_title") or "").strip()[:200]
    return base.ErroRede("O Instagram recusou" + (f": {dito}" if dito else f" (código {cod or status})."), "pessoa")


def _pedir(metodo: str, url: str, chave: str, dados: dict | None = None, corpo=None, cabecalhos: dict | None = None, espera: float = 60.0) -> dict:
    cab = {"Authorization": f"{'OAuth' if corpo is not None else 'Bearer'} {chave}", "Accept": "application/json", **(cabecalhos or {})}
    if dados is not None and metodo == "GET":
        url += "?" + urllib.parse.urlencode(dados)
    elif dados is not None:
        corpo = urllib.parse.urlencode(dados).encode("utf-8")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=corpo, headers=cab, method=metodo), timeout=espera) as r:
            d = json.loads(r.read(4 * 1024 * 1024).decode("utf-8"))
            return d if isinstance(d, dict) else {}
    except urllib.error.HTTPError as e:
        raise _erro_da_meta(e.code, e.read(65536)) from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise base.ErroRede("Sem resposta do Instagram. Confira a internet.", "passa") from None


def _g(caminho: str) -> str:
    return f"{GRAPH}/{VERSAO}/{caminho}"


def contas_da_chave(chave: str) -> list:
    """[{pagina, nome_pagina, conta, usuario, foto, token_pagina}] do que a chave colada alcança. Diz o que falta quando não dá."""
    chave = (chave or "").strip()
    if not chave or any(c.isspace() for c in chave):
        raise base.ErroRede("Cole a chave inteira, sem espaços no meio.")
    dadas = {p.get("permission") for p in _pedir("GET", _g("me/permissions"), chave).get("data") or [] if p.get("status") == "granted"}
    falta = [p for p in PRECISA if p not in dadas]
    if falta:
        raise base.ErroRede("Falta marcar na Meta, antes de gerar a chave: " + ", ".join(falta) + ".")
    paginas = _pedir("GET", _g("me/accounts"), chave,
                     {"fields": "id,name,access_token,instagram_business_account{id,username,profile_picture_url}", "limit": "100"}).get("data") or []
    out = [{"pagina": str(p["id"]), "nome_pagina": str(p.get("name") or ""), "conta": str(ig["id"]), "usuario": str(ig.get("username") or ""),
            "foto": ig.get("profile_picture_url"), "token_pagina": p["access_token"]}
           for p in paginas if (ig := p.get("instagram_business_account")) and p.get("access_token")]
    if not out:
        raise base.ErroRede("Achei a Página do Facebook, mas nenhum Instagram profissional ligado a ela." if paginas else
                            "Esta chave não alcança nenhuma Página do Facebook. Ao gerar, marque a Página e o Instagram.")
    _vence_logo(chave, out[0]["token_pagina"])
    return out


def _vence_logo(chave: str, da_pagina: str) -> None:
    """A chave da Página só não vence se a chave colada foi "estendida" antes. Sem isso, os posts parariam em uma hora, em silêncio."""
    try:
        d = _pedir("GET", _g("debug_token"), chave, {"input_token": da_pagina}).get("data") or {}
    except base.ErroRede:
        return                                                  # a Meta não disse: não impede de conectar
    if 0 < int(d.get("expires_at") or 0) < base.agora() + 7 * 86400:
        raise base.ErroRede("Esta chave vence em pouco tempo. Na página da Meta, use \"Estender token de acesso\" e cole a chave nova.")


def criar_envio(conta: str, chave: str, legenda: str, no_feed: bool = True) -> str:
    """Reserva o lugar do vídeo (container). Ainda não aparece para ninguém; vale 24 h."""
    d = _pedir("POST", _g(f"{conta}/media"), chave, {"media_type": "REELS", "upload_type": "resumable", "caption": legenda,
                                                     "thumb_offset": "1000",       # a mesma capa que o app mostra (1 s)
                                                     "share_to_feed": "true" if no_feed else "false"})
    if not d.get("id"):
        raise base.ErroRede("O Instagram não abriu espaço para o vídeo.", "passa")
    return str(d["id"])


class _Arquivo:
    """O arquivo aos pedaços, sem carregar inteiro na memória; `parar()` True interrompe."""

    def __init__(self, arq: Path, progresso=None, parar=None):
        self.f, self.tam, self.lido, self.progresso, self.parar = open(arq, "rb"), os.path.getsize(arq), 0, progresso, parar

    def read(self, n: int = -1) -> bytes:
        if self.parar and self.parar():
            raise OSError("cancelado")
        b = self.f.read(BLOCO if n is None or n < 0 else min(n, BLOCO))
        self.lido += len(b)
        if self.progresso and self.tam:
            self.progresso(self.lido / self.tam)
        return b


def enviar(envio: str, chave: str, arq: Path, progresso=None, parar=None) -> None:
    corpo = _Arquivo(arq, progresso, parar)
    try:
        d = _pedir("POST", f"{ENVIO}/ig-api-upload/{VERSAO}/{envio}", chave, corpo=corpo, espera=300.0, cabecalhos={
            "offset": "0", "file_size": str(corpo.tam), "Content-Length": str(corpo.tam), "Content-Type": "application/octet-stream"})
    finally:
        corpo.f.close()
    if not d.get("success"):
        raise base.ErroRede("O vídeo não chegou inteiro ao Instagram.", "passa")


def situacao(envio: str, chave: str) -> str:
    """"processando", "pronto", "publicado", "vencido" ou "recusado"."""
    s = str(_pedir("GET", _g(envio), chave, {"fields": "status_code"}).get("status_code") or "")
    return {"IN_PROGRESS": "processando", "FINISHED": "pronto", "PUBLISHED": "publicado", "EXPIRED": "vencido", "ERROR": "recusado"}.get(s, "processando")


def publicar(conta: str, chave: str, envio: str) -> str:
    """O passo sem volta. Quem chama já gravou que ia fazer isto."""
    d = _pedir("POST", _g(f"{conta}/media_publish"), chave, {"creation_id": envio}, espera=120.0)
    if not d.get("id"):
        raise base.ErroRede("O Instagram não confirmou a postagem.", "passa")
    return str(d["id"])


def link(postagem: str, chave: str) -> str | None:
    return _pedir("GET", _g(postagem), chave, {"fields": "permalink"}).get("permalink")


def procurar(conta: str, chave: str, legenda: str, desde: float, menos: set = frozenset()) -> dict | None:
    """O post com esta legenda, entre os últimos da conta, feito depois de `desde` (quando a resposta do publicar se perdeu).
    `menos`: posts que o app já sabe de quem são (dois vídeos podem ter o mesmo texto)."""
    from datetime import datetime
    for p in _pedir("GET", _g(f"{conta}/media"), chave, {"fields": "id,caption,permalink,timestamp", "limit": "25"}).get("data") or []:
        try:
            quando = datetime.strptime(str(p.get("timestamp")), "%Y-%m-%dT%H:%M:%S%z").timestamp()
        except ValueError:
            continue
        if str(p.get("id")) not in menos and quando >= desde - 120 and str(p.get("caption") or "").strip() == legenda.strip():
            return {"id": str(p["id"]), "url": p.get("permalink")}
    return None
