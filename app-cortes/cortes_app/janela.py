"""Abre a janela do app (leve: não carrega o servidor, para a segunda instância abrir rápido)."""
import os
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

