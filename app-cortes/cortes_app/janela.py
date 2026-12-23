"""Abre a janela do app (leve: não carrega o servidor, para a segunda instância abrir rápido)."""
import os
import re
from pathlib import Path

from . import config


def abrir_janela(url: str) -> None:
    """Abre o app numa janela própria (Edge/Chrome em modo app), com o perfil do navegador no D:."""
    import subprocess
    import webbrowser
    perfil = config.DADOS / "navegador"   # fica em dados/ (a atualização nunca mexe nessa pasta)
    perfil.mkdir(parents=True, exist_ok=True)
    candidatos = []
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                     os.environ.get("LOCALAPPDATA", "")):
            candidatos += [Path(base) / "Microsoft/Edge/Application/msedge.exe",
                           Path(base) / "Google/Chrome/Application/chrome.exe"]
    # o navegador roda com as pastas normais do Windows, mas com o perfil e o cache dentro de dados/ (D:)
    env = dict(os.environ)
    for var, orig in (("USERPROFILE", "CORTES_PERFIL_ORIGINAL"), ("APPDATA", "CORTES_APPDATA_ORIGINAL"),
                      ("LOCALAPPDATA", "CORTES_LOCALAPPDATA_ORIGINAL")):
        if os.environ.get(orig):
            env[var] = os.environ[orig]
    if os.name == "nt" and env.get("LOCALAPPDATA"):
        candidatos.append(Path(env["LOCALAPPDATA"]) / "Google/Chrome/Application/chrome.exe")
    for exe in candidatos:
        if exe.is_file():
            subprocess.Popen([str(exe), f"--app={url}", f"--user-data-dir={perfil}", "--no-first-run",
                              "--no-default-browser-check", "--disk-cache-dir=" + str(perfil / "cache")], env=env,
                             cwd=str(config.BASE.parent / "tmp") if (config.BASE.parent / "tmp").is_dir() else None)
            return
    webbrowser.open(url)


# ---------------------------------------------------------------- janelas que sobraram (1.7.7)
# o título muda com o andamento (web/src/lib/contexto.tsx); 127.0.0.1 é a página do app sem o programa por trás
TITULO_DO_APP = re.compile(r"(\(\d+%\) |● Revisar \(\d+\) · )?Destaq|127\.0\.0\.1(:8765)?")


def _navegadores_do_app() -> set:
    """Processos do Edge/Chrome abertos com o perfil do app (nunca o navegador do dia a dia da pessoa)."""
    import psutil
    perfil = os.path.normcase(str(config.DADOS / "navegador"))
    pids = set()
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if (p.info.get("name") or "").lower() not in ("msedge.exe", "chrome.exe"):
                continue
            if any(os.path.normcase(x) == "--user-data-dir=" + perfil for x in p.cmdline()):
                pids.add(p.pid)
        except Exception:  # noqa: BLE001  (o processo sumiu no meio ou é de outro usuário)
            continue
    return pids


def janelas_do_app() -> list:
    """Janelas do Destaq abertas agora (só Windows). As outras do mesmo perfil (o YouTube ou o TikTok aberto para postar) ficam de fora
    pelo título."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes
    pids = _navegadores_do_app()
    if not pids:
        return []
    u = ctypes.WinDLL("user32", use_last_error=True)
    tipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.EnumWindows.argtypes = [tipo, wintypes.LPARAM]
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    achadas = []

    def ver(h, _):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and u.IsWindowVisible(h):
            texto = ctypes.create_unicode_buffer(300)
            u.GetWindowTextW(h, texto, 300)
            if TITULO_DO_APP.fullmatch(texto.value.strip()):
                achadas.append(h)
        return True
    u.EnumWindows(tipo(ver), 0)
    return achadas


def _pedir_para_fechar(h) -> None:
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u.PostMessageW(h, 0x0010, 0, 0)          # WM_CLOSE: igual a clicar no X


def trocar_janela(url: str, espera: float = 40.0) -> int:
    """Abre a janela e fecha as do Destaq que já estavam na tela: o programa acabou de subir, então elas são de antes (a atualização
    deixava duas abertas, a antiga e a nova). A antiga só fecha depois que a nova apareceu. Devolve quantas fechou."""
    import time
    try:
        antigas = janelas_do_app()
    except Exception as e:  # noqa: BLE001  (sem a lista: abre como sempre)
        print(f"janelas antigas: não deu para ver ({e})", flush=True)
        antigas = []
    abrir_janela(url)
    if not antigas:
        return 0
    fim = time.monotonic() + espera
    while time.monotonic() < fim:
        time.sleep(0.5)
        try:
            agora = janelas_do_app()
        except Exception:  # noqa: BLE001
            continue
        if any(h not in antigas for h in agora):
            velhas = [h for h in antigas if h in agora]
            for h in velhas:
                _pedir_para_fechar(h)
            return len(velhas)
    return 0


def fechar_todas() -> int:
    """1.8.0: "Fechar" (no menu ou perto do relógio) fecha também a janela. A página nem sempre pode se fechar sozinha (o navegador só deixa
    antes de a pessoa trocar de tela), e ficava aberta dizendo "O app está fechado"."""
    try:
        abertas = janelas_do_app()
        for h in abertas:
            _pedir_para_fechar(h)
        return len(abertas)
    except Exception as e:  # noqa: BLE001  (sem isso, a janela fica com o aviso, como antes)
        print(f"fechar a janela: {e}", flush=True)
        return 0
