"""Atualização dentro do app.

O repositório tem um `versao.json` com a versão "pronta para usar" e o COMMIT exato dela:
    {"versao": "1.1.0", "commit": "<sha completo>", "data": "2026-12-13", "novidades": ["...", "..."]}
O app só oferece o que está nesse arquivo (nunca a ponta do branch, que pode ter trabalho pela metade) e baixa o
zip daquele commit. Quem troca os arquivos é o `atualizador.py`, rodando fora do app (com o Python base, não o do
venv), depois que o app fecha; se algo der errado, ele volta para a versão anterior sozinho.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import config

REPO = "fireleozin/Videos"
RAMO = "claude/viral-shorts-cuts-y1hbv5"
URL_VERSAO = f"https://raw.githubusercontent.com/{REPO}/{RAMO}/app-cortes/versao.json"
RAIZ = config.BASE.parent
ARQ_INSTALADA = RAIZ / "versao_instalada.json"
ARQ_RESULTADO = config.DADOS / "ultima_atualizacao.json"
_cache: dict = {"quando": 0.0, "dados": None}


def instalada() -> dict:
    try:
        return json.loads(ARQ_INSTALADA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"versao": "0.0.0", "commit": ""}


def _num(v: str) -> tuple:
    try:
        return tuple(int(x) for x in str(v).strip().split("."))
    except ValueError:
        return (0,)


def verificar(forcar: bool = False) -> dict:
    """Compara a versão instalada com a do GitHub (guarda a resposta por 30 min)."""
    atual = instalada()
    if forcar or not _cache["dados"] or time.time() - _cache["quando"] > 1800:
        try:
            req = urllib.request.Request(URL_VERSAO + f"?t={int(time.time())}", headers={"User-Agent": "EstudioDeCortes"})
            with urllib.request.urlopen(req, timeout=15) as r:
                _cache["dados"] = json.loads(r.read().decode("utf-8"))
                _cache["quando"] = time.time()
        except urllib.error.HTTPError as e:
            if e.code == 404:          # ainda não há versão publicada pelo atualizador
                return {"atual": atual.get("versao"), "disponivel": None, "ha_nova": False, "erro": None}
            return {"atual": atual.get("versao"), "disponivel": None, "ha_nova": False,
                    "erro": f"Não consegui verificar agora (GitHub respondeu {e.code}). Tente mais tarde."}
        except Exception:
            return {"atual": atual.get("versao"), "disponivel": None, "ha_nova": False,
                    "erro": "Não consegui verificar agora. Confira a internet e tente de novo."}
    remoto = _cache["dados"] or {}
    ha_nova = bool(remoto.get("commit")) and _num(remoto.get("versao", "0")) > _num(atual.get("versao", "0"))
    resultado = None
    try:
        resultado = json.loads(ARQ_RESULTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return {"atual": atual.get("versao"), "disponivel": remoto.get("versao"), "ha_nova": ha_nova,
            "novidades": remoto.get("novidades", []) if ha_nova else [], "data": remoto.get("data"),
            "ultima": resultado, "erro": None}


def python_base() -> str:
    """Python fora do venv (o venv pode ser atualizado; seus arquivos não podem estar em uso)."""
    base = Path(getattr(sys, "_base_executable", "") or sys.executable)
    w = base.with_name("pythonw.exe")
    return str(w if os.name == "nt" and w.exists() else base)


def iniciar(porta: int) -> dict:
    """Prepara e dispara o atualizador. Quem chama deve fechar o app logo depois."""
    info = verificar(forcar=True)
    if not info.get("ha_nova"):
        raise RuntimeError(info.get("erro") or "Você já está na versão mais nova.")
    remoto = _cache["dados"]
    tmp = RAIZ / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    script = tmp / "atualizador.py"
    shutil.copy2(Path(__file__).with_name("atualizador.py"), script)    # roda a cópia: o original vai ser trocado
    args = [python_base(), "-I", str(script), "--raiz", str(RAIZ), "--commit", remoto["commit"],
            "--versao", remoto["versao"], "--de", instalada().get("versao", "?"), "--pid", str(os.getpid()),
            "--porta", str(porta), "--repo", REPO]
    flags = 0x00000008 | 0x00000200 | 0x08000000 if os.name == "nt" else 0   # DETACHED | NEW_GROUP | NO_WINDOW
    subprocess.Popen(args, cwd=str(tmp), creationflags=flags, close_fds=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                     start_new_session=(os.name != "nt"))
    return {"ok": True, "versao": remoto["versao"]}
