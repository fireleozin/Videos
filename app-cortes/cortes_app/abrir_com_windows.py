"""1.6.2 "Abrir o Estúdio quando o Windows ligar" (desligado por padrão).

Um atalho pequeno (~2 KB) na pasta Inicializar do usuário: %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup.
Essa pasta fica no perfil do usuário (disco C:), como o atalho da Área de Trabalho que o instalador já cria; é a
única coisa que esta opção grava fora da pasta do app, e só quando a pessoa liga. Desligar apaga o atalho.

O app troca o APPDATA para a pasta dele (Regra 0): aqui usamos o APPDATA ORIGINAL (CORTES_APPDATA_ORIGINAL), que é
onde o Windows procura o que abrir ao ligar.

O atalho passa `--ao-ligar`: aberto assim na hora da fila da noite, o app continua a fila sozinho depois de uma
contagem de 60 s na tela ("Continuando a fila em 60 s… Agora / Hoje à noite"). Só roda depois que alguém entra no
Windows (é a pasta Inicializar do usuário).
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from . import config

NOME = "Estúdio de Cortes.lnk"


def suportado() -> bool:
    return os.name == "nt"


def pasta_inicializar() -> Path | None:
    base = os.environ.get("CORTES_APPDATA_ORIGINAL") or os.environ.get("APPDATA")
    if not base:
        return None
    return Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def atalho() -> Path | None:
    p = pasta_inicializar()
    return p / NOME if p else None


def ligado() -> bool:
    a = atalho()
    return bool(a and a.exists())


def _env_original() -> dict:
    env = dict(os.environ)
    for var, orig in (("USERPROFILE", "CORTES_PERFIL_ORIGINAL"), ("APPDATA", "CORTES_APPDATA_ORIGINAL"),
                      ("LOCALAPPDATA", "CORTES_LOCALAPPDATA_ORIGINAL")):
        if env.get(orig):
            env[var] = env[orig]
    return env


def ligar() -> None:
    if not suportado():
        raise ValueError("Só no Windows.")
    a = atalho()
    if a is None:
        raise ValueError("Não achei a pasta Inicializar do Windows.")
    raiz = config.BASE.parent
    alvo = raiz / "venv" / "Scripts" / "pythonw.exe"
    if not alvo.exists():
        raise ValueError("Não achei o programa do Estúdio (rode o instalar.bat de novo).")
    icone = config.BASE / "cortes_app" / "recursos" / "icone.ico"
    q = lambda p: str(p).replace("'", "''")     # noqa: E731 (aspas no PowerShell)
    ps = rf"""
$s = New-Object -ComObject WScript.Shell
New-Item -ItemType Directory -Force -Path '{q(a.parent)}' | Out-Null
$l = $s.CreateShortcut('{q(a)}')
$l.TargetPath = '{q(alvo)}'
$l.Arguments = '-m cortes_app.inicio --ao-ligar'
$l.WorkingDirectory = '{q(config.BASE)}'
$l.IconLocation = '{q(icone)},0'
$l.Description = 'Estúdio de Cortes'
$l.WindowStyle = 7
$l.Save()
"""
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       env=_env_original(), capture_output=True, text=True, timeout=60,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0 or not a.exists():
        print(f"[abrir com o Windows] {(r.stderr or r.stdout).strip()[-300:]}", flush=True)
        raise ValueError("Não deu para criar o atalho de abrir com o Windows.")


def desligar() -> None:
    a = atalho()
    if a and a.exists():
        try:
            a.unlink()
        except OSError as e:
            raise ValueError("Não deu para apagar o atalho (feche o Explorador e tente de novo).") from e


def estado() -> dict:
    return {"suportado": suportado(), "ligado": ligado() if suportado() else False}
