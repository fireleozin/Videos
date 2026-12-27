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
ONDE = "Configurações › Sistema › Downloads › Entrar nas suas contas"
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


# o site recusou ESTA conta, nas frases do yt-dlp (vídeo privado, idade, perfil que ela não segue, excesso de pedidos e link errado não são
# culpa dela: entrar de novo não resolveria)
_RECUSOU = ("not a bot", "login required", "you need to log in", "cookies are no longer valid", "redirected to the login page",
            "locked behind the login page")
_IDADE = ("confirm your age", "age-restricted", "confirmar sua idade")


def _erros(texto: str) -> str:
    """Só as linhas de erro: o título do vídeo também aparece na saída ("private" num nome de arquivo não é vídeo privado)."""
    linhas = [x for x in texto.lower().split("\n") if "error:" in x]
    return " ".join(linhas) or texto.lower()


def anotar_uso(args: list, codigo: int, texto: str) -> None:
    """Depois de baixar com a conta: deu certo, sai o "entre de novo"; o site pediu login mesmo assim, ele entra. Sem conta nos argumentos,
    nada muda (ela pode ter entrado enquanto o download já rodava)."""
    site = next((str(a)[len(MARCA):] for a in args if str(a).startswith(MARCA)), None)
    baixo = _erros(texto)
    recusou = codigo != 0 and "private" not in baixo and any(k in baixo for k in _RECUSOU)
    if site not in SITES or (codigo != 0 and not recusou):
        return
    if bool((_guardadas().get(site) or {}).get("recusada")) != recusou:
        with contextlib.suppress(segredos.ErroSegredos):
            segredos.atualizar(SEGREDO, lambda d: {**(d or {}), site: {**d[site], "recusada": recusou}} if (d or {}).get(site) else d)


def dica(link: str, cfg: dict, texto: str = "") -> str:
    """O que fazer quando o site pediu login."""
    site = site_do_link(link)
    baixo = _erros(texto)
    privado = "private" in baixo
    if site:
        nome, conta = SITES[site]["nome"], _guardadas().get(site) or {}
        if conta.get("segredo_cookies") and privado:
            return f"Este vídeo é privado, e a conta do {nome} que você conectou não tem acesso a ele."
        if conta.get("segredo_cookies") and "follow this account" in baixo:
            return "Só quem segue esse perfil vê esta publicação, e a conta que você conectou não segue."
        if conta.get("segredo_cookies") and any(k in baixo for k in _IDADE):
            return f"Este vídeo tem limite de idade. Confirme a idade na sua conta, no site do {nome}, e tente de novo."
        if conta.get("recusada"):
            return f"O {nome} não aceitou mais a conta conectada. Entre de novo e tente outra vez ({ONDE})."
        if conta.get("segredo_cookies"):
            return f"A sua conta do {nome} está conectada, mas o vídeo não veio. Espere uns minutos e tente de novo ou entre de novo na conta."
        return (f"{'Este vídeo é privado: só abre com uma conta que tenha acesso. ' if privado else ''}"
                f"Entre na sua conta do {nome} e tente de novo ({ONDE}).")
    if cfg.get("cookies_navegador"):
        return ("Mesmo com o login do navegador o site recusou. Abra o vídeo no navegador uma vez, com a sua conta aberta, e tente de novo; se "
                "continuar, use outro navegador em Configurações › Sistema › Downloads.")
    return "Em Configurações › Sistema › Downloads, escolha o navegador em que a sua conta está aberta e tente de novo."


def entrando() -> bool:
    with _trava:
        return bool(_entrando)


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
            novo = _so_do_site(arq.read_text(encoding="utf-8"), site)
            if novo != texto and all(f"\t{p}\t" in novo for p in SITES[site]["prova"]):
                # só se ninguém mexeu desde o começo: a pessoa pode ter saído ou trocado de conta, ou outro download já renovou
                segredos.atualizar(SEGREDO, lambda d: {**d, site: {**d[site], "segredo_cookies": novo}}
                                   if ((d or {}).get(site) or {}).get("segredo_cookies") == texto else d)
    finally:
        _apagar(arq)


def _so_do_site(texto: str, site: str) -> str:
    """O arquivo que o yt-dlp devolveu, só com as linhas do site desta conta (nunca o login de outro)."""
    dom = SITES[site]["dominio"]

    def serve(linha):
        d = linha.removeprefix("#HttpOnly_").split("\t")[0].lstrip(".").lower()
        return linha.count("\t") == 6 and (d == dom or d.endswith("." + dom))
    return "# Netscape HTTP Cookie File\n\n" + "".join(x + "\n" for x in texto.splitlines() if serve(x))


def _apagar(arq: Path) -> None:
    """Zera e apaga. Preso por outro programa (antivírus), tenta um pouco e deixa para a próxima abertura: o download já terminou."""
    for _ in range(10):
        try:
            segredos._apagar_texto_puro(arq)
            return
        except OSError:
            time.sleep(0.2)


# ---------------------------------------------------------------- a janela de login
def _navegadores() -> list:
    from . import janela
    if os.name != "nt":
        return [p for p in (os.environ.get("CORTES_NAVEGADOR_TESTE"),) if p]
    return _achar_navegadores(janela._env_do_windows())


def _achar_navegadores(env: dict) -> list:
    """Edge primeiro, depois Chrome. Numa cópia do ambiente do Windows os nomes vêm em MAIÚSCULAS ("PROGRAMFILES(X86)")."""
    env, out = {k.upper(): v for k, v in env.items()}, []
    for rel in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
        for var in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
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
        opcoes = {"open_timeout": 10, "close_timeout": 2, "max_size": 16 * 1024 * 1024}
        try:
            self._porta = connect(endereco, proxy=None, **opcoes)
        except TypeError:                                # websockets antigo: não conhece `proxy` (nem usa)
            self._porta = connect(endereco, **opcoes)
        self.ws = self._porta.__enter__()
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
            self._porta.__exit__(None, None, None)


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


_ABRIU = time.time()


def limpar_sobras() -> None:
    """Ao abrir o app: o que um fechamento no meio deixou (janela de login, perfil com sessão ou arquivo de cookies). Só o que é de antes."""
    base = config.DADOS / "entrar_contas"
    for p in base.glob("*") if base.is_dir() else []:
        with contextlib.suppress(OSError):
            if p.stat().st_mtime < _ABRIU:
                _encerrar(p)
                _apagar_perfil(p)
    for p in (config.DADOS / "contas_tmp").glob("conta_*.txt"):
        with contextlib.suppress(OSError):
            if p.stat().st_mtime < _ABRIU:
                _apagar(p)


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
        vez = {"site": site, "cancelar": threading.Event(), "pronto": threading.Event()}
        _entrando.update(vez)
        _ultimo.pop(site, None)
    threading.Thread(target=_acompanhar, args=(site, navegadores, vez["cancelar"], vez["pronto"]), daemon=True).start()
    return estado()


def pronto() -> dict:
    """"Já entrei": o app fecha a janela e confere (para quem não sabe que é só fechar, ou se o navegador continuar rodando por trás)."""
    with _trava:
        if _entrando:
            _entrando["pronto"].set()
    return estado()


def cancelar() -> dict:
    with _trava:
        if _entrando:
            _entrando["cancelar"].set()
    return estado()


def _acompanhar(site: str, navegadores: list, parar, pronto_) -> None:
    aviso = None
    try:
        for k, exe in enumerate(navegadores):
            with _trava:
                _entrando.pop("conferindo", None)
            pronto_.clear()
            try:
                aviso = _login(site, exe, parar, pronto_)
                break
            except (ErroConta, OSError) as e:
                # só passa para o Chrome se a janela do Edge nunca abriu; se a pessoa já entrou e a conferência falhou, avisa e para
                conferia = bool(_entrando.get("conferindo"))
                if conferia or k == len(navegadores) - 1:
                    aviso = str(e) if isinstance(e, ErroConta) else "Não consegui conferir o login. Tente de novo." if conferia else \
                        "Não consegui abrir a janela de login. Tente de novo."
                    break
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


def _apagar_perfil(perfil: Path) -> None:
    for _ in range(20):                                  # o Windows solta os arquivos do navegador aos poucos
        shutil.rmtree(perfil, ignore_errors=True)
        if not perfil.exists():
            return
        time.sleep(0.25)


def _fechar(proc) -> None:
    from . import memes
    if proc.poll() is None:
        with contextlib.suppress(Exception):
            memes._matar_arvore(proc)


def _encerrar(perfil: Path, com_calma: float = 0.0) -> None:
    """Fecha o navegador deste perfil. Com calma: pede para fechar e espera ele gravar os cookies (até 30 s depois do login); depois, encerra."""
    import psutil

    from . import janela
    if com_calma:
        for h, _t in janela.janelas_dos_processos(janela.navegadores_do_perfil(perfil)):
            with contextlib.suppress(Exception):
                janela._pedir_para_fechar(h)
        if os.name != "nt":
            for pid in janela.navegadores_do_perfil(perfil):
                with contextlib.suppress(psutil.Error):
                    psutil.Process(pid).terminate()
        fim = time.monotonic() + com_calma
        while time.monotonic() < fim and janela.navegadores_do_perfil(perfil):
            time.sleep(0.5)
    for pid in janela.navegadores_do_perfil(perfil):
        with contextlib.suppress(psutil.Error):
            p = psutil.Process(pid)
            for f in p.children(recursive=True):
                with contextlib.suppress(psutil.Error):
                    f.kill()
            p.kill()


ESPERA_JANELA_S = 6.0    # até a janela aparecer (o msedge.exe pode devolver na hora e abrir em outro processo)


def _esperar_login(proc, perfil: Path, parar, pronto_) -> str:
    """Até a pessoa fechar a janela: "fechou", "cancelou", "prazo" ou "nada" (nunca abriu)."""
    from . import janela
    abriu = time.monotonic()
    viu_processo = viu_janela = False
    sem_janela = 0
    while True:
        if parar.wait(0.5):
            return "cancelou"
        pids = janela.navegadores_do_perfil(perfil)
        viu_processo = viu_processo or bool(pids)
        if not pids and proc.poll() is not None:
            if viu_processo:
                return "fechou"
            if time.monotonic() - abriu > ESPERA_JANELA_S:         # antes disso, a janela ainda pode aparecer em outro processo
                return "fechou" if any(perfil.iterdir()) else "nada"
        if pids and os.name == "nt":                     # a janela fechou e o Edge continua por trás
            if janela.janelas_dos_processos(pids):
                viu_janela, sem_janela = True, 0
            elif viu_janela:
                sem_janela += 1
                if sem_janela >= 3:
                    return "fechou"
        if pronto_.is_set():
            return "fechou"
        if time.monotonic() - abriu > PRAZO_S:
            return "prazo"


def _login(site: str, exe: str, parar, pronto_) -> str | None:
    """Uma janela de login até o fim. None = deu certo; texto = por que não."""
    perfil = config.DADOS / "entrar_contas" / uuid.uuid4().hex[:10]
    perfil.mkdir(parents=True)
    nome = SITES[site]["nome"]
    try:
        proc = _abrir(exe, perfil, SITES[site]["url"])
        fim = _esperar_login(proc, perfil, parar, pronto_)
        if fim == "cancelou":
            _encerrar(perfil)
            _fechar(proc)
            return "Login cancelado."
        if fim == "nada":
            raise ErroConta("Não consegui abrir a janela de login.")
        with _trava:
            _entrando["conferindo"] = True
        _encerrar(perfil, com_calma=32.0)
        _fechar(proc)
        cookies = _ler_cookies(exe, perfil)
        if not _entrou(cookies, site):
            return (f"O login no {nome} demorou mais de 10 minutos e a janela foi fechada." if fim == "prazo" else
                    f"A janela foi fechada antes de terminar o login no {nome}.")
        texto = _netscape(_do_site(cookies, site))
        segredos.atualizar(SEGREDO, lambda d: {**(d or {}), site: {"segredo_cookies": texto, "desde": time.time()}})
        from . import pipeline
        pipeline.esquecer_consultas()
        return None
    finally:
        _encerrar(perfil)
        _apagar_perfil(perfil)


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
