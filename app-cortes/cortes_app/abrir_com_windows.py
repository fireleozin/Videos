"""1.6.2 "Abrir o Destaq quando o Windows ligar" (desligado por padrão).

Um atalho pequeno (~2 KB) na pasta Inicializar do usuário: %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup.
Essa pasta fica no perfil do usuário (disco C:), como o atalho da Área de Trabalho que o instalador já cria; é a
única coisa que esta opção grava fora da pasta do app, e só quando a pessoa liga. Desligar apaga o atalho.

O app troca o APPDATA para a pasta dele (Regra 0): aqui usamos o APPDATA ORIGINAL (CORTES_APPDATA_ORIGINAL), que é
onde o Windows procura o que abrir ao ligar.

O atalho passa `--ao-ligar`: aberto assim na hora da fila da noite, o app continua a fila sozinho depois de uma
contagem de 60 s na tela ("Continuando a fila em 60 s… Agora / Hoje à noite"). Só roda depois que alguém entra no
Windows (é a pasta Inicializar do usuário).

1.7.0: o app passou a se chamar Destaq. O atalho antigo ("Estúdio de Cortes.lnk") conta como ligado; ao abrir o app,
`migrar()` cria o "Destaq.lnk" e só depois apaga o antigo. Desligar apaga os dois.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from . import config

# Saída do PowerShell num pipe vem na página de código do console (OEM, ex.: cp850): "oem" só existe no Windows.
_ENCODING_PS = "oem" if os.name == "nt" else None

NOME = "Destaq.lnk"
NOME_ANTIGO = "Estúdio de Cortes.lnk"     # até a 1.6.3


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


def atalho_antigo() -> Path | None:
    p = pasta_inicializar()
    return p / NOME_ANTIGO if p else None


def ligado() -> bool:
    """Ligado se o atalho novo OU o antigo (de antes da 1.7.0) existe."""
    return any(a is not None and a.exists() for a in (atalho(), atalho_antigo()))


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
        raise ValueError("Não achei o programa do Destaq (rode o instalar.bat de novo).")
    icone = config.BASE / "cortes_app" / "recursos" / "destaq.ico"
    q = lambda p: str(p).replace("'", "''")     # noqa: E731 (aspas no PowerShell)
    ps = rf"""
$s = New-Object -ComObject WScript.Shell
New-Item -ItemType Directory -Force -Path '{q(a.parent)}' | Out-Null
$l = $s.CreateShortcut('{q(a)}')
$l.TargetPath = '{q(alvo)}'
$l.Arguments = '-m cortes_app.inicio --ao-ligar'
$l.WorkingDirectory = '{q(config.BASE)}'
$l.IconLocation = '{q(icone)},0'
$l.Description = 'Destaq'
$l.WindowStyle = 7
$l.Save()
"""
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       env=_env_original(), capture_output=True, text=True, timeout=60,
                       encoding=_ENCODING_PS, errors="replace",       # erro com acento não derruba a leitura
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0 or not a.exists():
        print(f"[abrir com o Windows] {(r.stderr or r.stdout).strip()[-300:]}", flush=True)
        raise ValueError("Não deu para criar o atalho de abrir com o Windows.")


def desligar() -> None:
    """Apaga o atalho novo e o antigo (de antes da 1.7.0)."""
    for a in (atalho(), atalho_antigo()):
        if a and a.exists():
            try:
                a.unlink()
            except OSError as e:
                raise ValueError("Não deu para apagar o atalho (feche o Explorador e tente de novo).") from e


def migrar() -> bool:
    """1.7.0, ao abrir o app: se só existe o atalho antigo, cria o "Destaq.lnk" e só depois apaga o antigo. Se o novo
    não sair, o antigo fica (a opção continua ligada). Nunca liga quem estava desligado. Devolve True se trocou."""
    if not suportado():
        return False
    antigo = atalho_antigo()
    if antigo is None or not antigo.exists():
        return False
    novo = atalho()
    if novo is None:
        return False
    if not novo.exists():
        try:
            ligar()
        except Exception as e:   # sem o novo, o antigo continua abrindo o app
            print(f"[abrir com o Windows] não deu para trocar o atalho: {e}", flush=True)
            return False
    if not novo.exists():
        return False
    try:
        antigo.unlink()
    except OSError:
        return False
    return True


def estado() -> dict:
    return {"suportado": suportado(), "ligado": ligado() if suportado() else False}
