"""1.8.3 "Entrar nas suas contas": login no YouTube ou no Instagram por uma janela do próprio app, para baixar o que o site só mostra a quem
tem conta. Antes, o app lia o login do navegador, e o Chrome e o Edge novos não deixam mais. Não posta nada.

Como funciona: 1) abre o Edge (ou o Chrome) com um perfil só para isto, dentro de dados/ (D:). É uma janela normal, sem canal de depuração (o
Google recusa login em navegador monitorado); a pessoa entra no site DELE (o app não vê a senha) e fecha a janela. 2) O app abre o mesmo
perfil sem janela por uns segundos, lê os cookies só daquele site (127.0.0.1, porta sorteada), guarda no arquivo protegido do Windows e apaga
o perfil. O login só é usado para baixar, e só depois que o site pediu."""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from . import config, segredos

SEGREDO = "contas_sites"
SITES = {
    # prova: cookies que só existem depois do login; dominio: só os cookies deste site são guardados (nada da conta Google em geral)
    "youtube": {"nome": "YouTube", "dominio": "youtube.com", "prova": ("LOGIN_INFO", "SAPISID"),
                "url": "https://accounts.google.com/ServiceLogin?service=youtube&hl=pt-BR&continue=https%3A%2F%2Fwww.youtube.com%2Fsignin%3Faction_handle_signin%3Dtrue%26next%3D%252F"},
    "instagram": {"nome": "Instagram", "dominio": "instagram.com", "prova": ("sessionid", "ds_user_id"), "url": "https://www.instagram.com/accounts/login/"},
}
PRAZO_S = 600.0          # a janela de login espera no máximo 10 min
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MARCA = "conta:"         # argumento do yt-dlp trocado pelo arquivo na hora de rodar (ver com_conta)

_trava = threading.RLock()
_entrando: dict = {}     # {"site", "vez", "cancelar": Event}; uma janela por vez
_ultimo: dict = {}       # site -> aviso do último login que não deu certo


class ErroConta(RuntimeError):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


# ---------------------------------------------------------------- o que está guardado
def _guardadas() -> dict:
    d = segredos.ler_ou_vazio(SEGREDO, {})
    return d if isinstance(d, dict) else {}


def site_do_link(link: str) -> str | None:
    try:
        u = urlsplit(str(link or "").strip().lower())
        host = (u.hostname or "") if u.scheme in ("http", "https") and "@" not in u.netloc else ""
    except ValueError:
        host = ""
    if host in ("youtu.be", "www.youtu.be"):
        return "youtube"
    return next((s for s, c in SITES.items() if host == c["dominio"] or host.endswith("." + c["dominio"])), None)


def estado() -> dict:
    g = _guardadas()
    with _trava:
        atual = _entrando.get("site")
        avisos, conferindo = dict(_ultimo), bool(_entrando.get("conferindo"))
    return {"sites": [{"id": s, "nome": c["nome"], "conectada": bool((g.get(s) or {}).get("segredo_cookies")), "desde": (g.get(s) or {}).get("desde"),
                       "recusada": bool((g.get(s) or {}).get("recusada")), "entrando": s == atual, "conferindo": s == atual and conferindo, "aviso": avisos.get(s)} for s, c in SITES.items()]}


def sair(site: str) -> dict:
    if site not in SITES:
        raise ErroConta("Site desconhecido.", 404)
    segredos.atualizar(SEGREDO, lambda d: {k: v for k, v in (d or {}).items() if k != site})
    with _trava:
        _ultimo.pop(site, None)
    return estado()


def marcar_recusada(link: str) -> None:
    """O site pediu login mesmo com a conta: a tela sugere entrar de novo."""
    site = site_do_link(link)
    if site and _guardadas().get(site):
        with contextlib.suppress(segredos.ErroSegredos):
            segredos.atualizar(SEGREDO, lambda d: {**(d or {}), site: {**d[site], "recusada": True}} if (d or {}).get(site) else d)


def dica(link: str, cfg: dict) -> str:
    """O que fazer quando o site pediu login. Com a conta já conectada, anota que o site a recusou."""
    site = site_do_link(link)
    if site:
        nome = SITES[site]["nome"]
        if (_guardadas().get(site) or {}).get("segredo_cookies"):
            marcar_recusada(link)
            return f"O {nome} não aceitou mais a conta conectada. Entre de novo em “Entrar nas suas contas” e tente outra vez."
        return f"Entre na sua conta do {nome} em “Entrar nas suas contas” e tente de novo."
    if cfg.get("cookies_navegador"):
        return ("Mesmo com o login do navegador o site recusou. Abra o vídeo no navegador uma vez, com a sua conta aberta, e tente de novo; se "
                "continuar, use outro navegador em Configurações › Sistema › Downloads.")
    return "Em Configurações › Sistema › Downloads, escolha o navegador em que a sua conta está aberta e tente de novo."


# ---------------------------------------------------------------- cookies: formato do yt-dlp
def _do_site(cookies: list, site: str) -> list:
    dom = SITES[site]["dominio"]
    out = []
    for c in cookies:
        d = str(c.get("domain") or "").lstrip(".").lower()
        campos = [str(c.get(k) or "") for k in ("name", "value", "domain", "path")]
        if (d == dom or d.endswith("." + dom)) and campos[0] and not any(re.search(r"[\t\r\n]", x) for x in campos):
            out.append(c)
    return out


def _entrou(cookies: list, site: str) -> bool:
    nomes = {c["name"] for c in _do_site(cookies, site) if c.get("value")}
    return all(p in nomes for p in SITES[site]["prova"])


def _netscape(cookies: list) -> str:
    linhas = ["# Netscape HTTP Cookie File", ""]
    for c in cookies:
        dom = str(c["domain"])
        exp = c.get("expires") or 0
        linhas.append("\t".join([("#HttpOnly_" if c.get("httpOnly") else "") + dom, "TRUE" if dom.startswith(".") else "FALSE", str(c.get("path") or "/"),
                                 "TRUE" if c.get("secure") else "FALSE", str(int(exp)) if exp and exp > 0 else "0", str(c["name"]), str(c["value"])]))
    return "\n".join(linhas) + "\n"


def tentativa(link: str) -> list:
    """[["--cookies", "conta:youtube"]] se a pessoa entrou no site deste link (vai depois da tentativa sem login); senão []."""
    site = site_do_link(link)
    return [["--cookies", MARCA + site]] if site and (_guardadas().get(site) or {}).get("segredo_cookies") else []


@contextlib.contextmanager
def com_conta(args: list):
    """Troca "conta:<site>" por um arquivo de cookies que só existe enquanto o yt-dlp roda. O yt-dlp devolve ali os cookies renovados: ficam
    guardados, senão a conta sairia sozinha em alguns dias."""
    args = [str(a) for a in args]
    alvo = args.index("--") if "--" in args else len(args)
    i = next((k for k in range(1, alvo) if args[k - 1] == "--cookies" and args[k].startswith(MARCA)), None)
    if i is None:
        yield args
        return
    site = args[i][len(MARCA):]
    texto = (_guardadas().get(site) or {}).get("segredo_cookies") or "# Netscape HTTP Cookie File\n"
    base = config.DADOS / "contas_tmp"             # pasta própria, no D:, esvaziada ao abrir o app (ver limpar_sobras)
    base.mkdir(parents=True, exist_ok=True)
    fd, nome = tempfile.mkstemp(prefix="conta_", suffix=".txt", dir=str(base))
    arq = Path(nome)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        yield args[:i] + [nome] + args[i + 1:]
        with contextlib.suppress(OSError, UnicodeDecodeError, segredos.ErroSegredos):
            novo = arq.read_text(encoding="utf-8")
            if novo != texto and all(f"\t{p}\t" in novo for p in SITES[site]["prova"]):
                segredos.atualizar(SEGREDO, lambda d: {**(d or {}), site: {**d[site], "segredo_cookies": novo}} if (d or {}).get(site) else d)
    finally:
        segredos._apagar_texto_puro(arq)


# ---------------------------------------------------------------- a janela de login
def _navegadores() -> list:
    from . import janela
    env = janela._env_do_windows()
    if os.name != "nt":
        return [p for p in (os.environ.get("CORTES_NAVEGADOR_TESTE"),) if p]
    out = []
    for rel in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
        for var in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            p = Path(env.get(var) or "") / rel
            if env.get(var) and p.is_file():
                out.append(str(p))
    return out


def _abrir(exe: str, perfil: Path, url: str | None):
    """Com `url`: a janela da pessoa. Sem: o mesmo perfil, sem janela, com o canal local para ler os cookies."""
    from . import janela
    extra = json.loads(os.environ.get("CORTES_NAVEGADOR_ARGS_TESTE") or "[]") if os.name != "nt" else []
    return subprocess.Popen([exe, f"--user-data-dir={perfil}", "--no-first-run", "--no-default-browser-check",
                             "--disable-extensions", "--disable-sync", "--disable-background-mode", *extra,
                             *(["--window-size=560,780", f"--app={url}"] if url else ["--headless=new", "--remote-debugging-port=0", "about:blank"])],
                            env=janela._env_do_windows(), creationflags=SEM_JANELA, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


class _Canal:
    """O mínimo do protocolo de depuração do navegador (um pedido por vez)."""

    def __init__(self, endereco: str):
        from websockets.sync.client import connect
        self.ws = connect(endereco, open_timeout=10, close_timeout=2, max_size=16 * 1024 * 1024, proxy=None)
        self.n = 0

    def pedir(self, metodo: str, **params) -> dict:
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": metodo, "params": params}))
        fim = time.monotonic() + 10
        while time.monotonic() < fim:
            r = json.loads(self.ws.recv(timeout=max(fim - time.monotonic(), 0.1)))
            if r.get("id") == self.n:
                if "error" in r:
                    raise OSError(f"{metodo}: {r['error'].get('message')}")
                return r.get("result") or {}
        raise TimeoutError(metodo)

    def fechar(self) -> None:
        with contextlib.suppress(Exception):
            self.ws.close()


def _endereco(perfil: Path, proc, prazo: float) -> str:
    arq = perfil / "DevToolsActivePort"
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        with contextlib.suppress(OSError, ValueError, IndexError):
            porta, caminho = arq.read_text(encoding="utf-8").split("\n")[:2]
            return f"ws://127.0.0.1:{int(porta)}{caminho.strip()}"
        if proc.poll() is not None:
            break
        time.sleep(0.2)
    raise ErroConta("Não consegui conferir o login. Tente de novo.")


def _limpar_perfis() -> None:
    """Perfil de um login interrompido (app fechado no meio): tem sessão dentro, sai na primeira chance."""
    base = config.DADOS / "entrar_contas"
    for p in base.glob("*") if base.is_dir() else []:
        shutil.rmtree(p, ignore_errors=True)


def limpar_sobras() -> None:
    """Ao abrir o app: o que um fechamento no meio deixou (perfil com sessão ou arquivo de cookies)."""
    _limpar_perfis()
    for p in (config.DADOS / "contas_tmp").glob("conta_*.txt"):
        segredos._apagar_texto_puro(p)


def entrar(site: str) -> dict:
    """Abre a janela de login; a tela acompanha por estado()."""
    if site not in SITES:
        raise ErroConta("Site desconhecido.", 404)
    navegadores = _navegadores()
    if not navegadores:
        raise ErroConta("Não achei o Microsoft Edge nem o Google Chrome neste PC. Instale um deles para entrar.", 409)
    with _trava:
        if _entrando:
            raise ErroConta("A janela de login já está aberta. Termine nela ou cancele.", 409)
        _limpar_perfis()
        vez = {"site": site, "cancelar": threading.Event()}
        _entrando.update(vez)
        _ultimo.pop(site, None)
    threading.Thread(target=_acompanhar, args=(site, navegadores, vez["cancelar"]), daemon=True).start()
    return estado()


def cancelar() -> dict:
    with _trava:
        if _entrando:
            _entrando["cancelar"].set()
    return estado()


def _acompanhar(site: str, navegadores: list, parar) -> None:
    aviso = None
    try:
        for k, exe in enumerate(navegadores):
            try:
                aviso = _login(site, exe, parar)
                break
            except (ErroConta, OSError) as e:           # o Edge não abriu: tenta o Chrome
                if k == len(navegadores) - 1:
                    aviso = str(e) if isinstance(e, ErroConta) else "A janela de login fechou antes da hora. Tente de novo."
    except segredos.ErroSegredos as e:
        aviso = f"Você entrou, mas o Windows não deixou guardar o login. {e}"
    except Exception as e:  # noqa: BLE001
        print(f"[contas] login no {site} falhou: {type(e).__name__}", flush=True)       # nunca o conteúdo: pode ter cookie
        aviso = "Não deu para terminar o login. Tente de novo."
    finally:
        with _trava:
            _entrando.clear()
            if aviso:
                _ultimo[site] = aviso


def _fechar(proc) -> None:
    from . import memes
    if proc.poll() is None:
        with contextlib.suppress(Exception):
            memes._matar_arvore(proc)


def _login(site: str, exe: str, parar) -> str | None:
    """Uma janela de login até o fim. None = deu certo (ou cancelou); texto = por que não."""
    perfil = config.DADOS / "entrar_contas" / uuid.uuid4().hex[:10]
    perfil.mkdir(parents=True)
    nome = SITES[site]["nome"]
    try:
        abriu = time.monotonic()
        proc = _abrir(exe, perfil, SITES[site]["url"])
        try:
            while proc.poll() is None:
                if parar.wait(0.5):
                    return None
                if time.monotonic() - abriu > PRAZO_S:
                    return f"O login no {nome} demorou mais de 10 minutos e a janela foi fechada."
        finally:
            _fechar(proc)
        if time.monotonic() - abriu < 2.0 and not any(perfil.iterdir()):
            raise ErroConta("Não consegui abrir a janela de login.")
        with _trava:
            _entrando["conferindo"] = True
        cookies = _ler_cookies(exe, perfil)
        if not _entrou(cookies, site):
            return f"A janela foi fechada antes de terminar o login no {nome}."
        texto = _netscape(_do_site(cookies, site))
        segredos.atualizar(SEGREDO, lambda d: {**(d or {}), site: {"segredo_cookies": texto, "desde": time.time()}})
        from . import pipeline
        pipeline.esquecer_consultas()
        return None
    finally:
        for _ in range(20):                              # o Windows solta os arquivos do navegador aos poucos
            shutil.rmtree(perfil, ignore_errors=True)
            if not perfil.exists():
                break
            time.sleep(0.25)


def _ler_cookies(exe: str, perfil: Path) -> list:
    (perfil / "DevToolsActivePort").unlink(missing_ok=True)
    proc, canal = _abrir(exe, perfil, None), None
    try:
        canal = _Canal(_endereco(perfil, proc, 30.0))
        return canal.pedir("Storage.getCookies").get("cookies") or []
    finally:
        if canal:
            with contextlib.suppress(Exception):
                canal.pedir("Browser.close")
            canal.fechar()
        with contextlib.suppress(Exception):
            proc.wait(timeout=5)
        _fechar(proc)
