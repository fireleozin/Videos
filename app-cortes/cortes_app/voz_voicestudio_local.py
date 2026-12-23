"""VoiceStudio DENTRO do app: o Estúdio baixa, instala, liga e desliga o "motor" (backend) do VoiceStudio sozinho,
escondido, sem a pessoa abrir outro programa.

Como (do próprio repositório do VoiceStudio: scripts/setup-api.mjs, scripts/dev-backend.mjs, docs/install/script.md):
- o backend é um servidor Python (FastAPI/uvicorn) que roda sem janela: `uv sync --locked` (grupo "cpu" do PyTorch)
  e `uv run --no-sync uvicorn main:app --app-dir backend --host 127.0.0.1 --port N`; `GET /health` responde 503
  enquanto carrega e 200 quando está pronto; `POST /system/shutdown-intent` + fechar a árvore de processos é como o
  próprio app dele desliga;
- dados do VoiceStudio em OMNIVOICE_DATA_DIR, chave em OMNIVOICE_API_KEY (no 127.0.0.1 ele nem pede a chave; o app
  gera uma aleatória mesmo assim).

Licença (isolamento): o VoiceStudio é AGPL-3.0. Nenhuma linha dele entra no repositório do Estúdio: o código é
BAIXADO no PC da pessoa, direto do GitHub oficial (codeload.github.com, versão fixa TAG), e roda como um PROCESSO
SEPARADO com o qual o Estúdio só conversa por HTTP (agregação). Se o Estúdio um dia for vendido, revisar (TERCEIROS.md).

Regra 0: fonte, ambiente Python, caches (uv, Hugging Face, torch), temporários e modelos ficam em
dados/voz/voicestudio (no D:). O `scripts/setup.py` dele NÃO é rodado no modo CPU: no Windows ele instala o
VC++ Redistributable no sistema (C:), e no modo CPU nada dele é necessário.
"""
from __future__ import annotations

import atexit
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from . import config

TAG = "v0.6.1"                                       # versão fixa (o "main" muda todo dia)
URL_FONTE = f"https://codeload.github.com/debpalash/VoiceStudio/zip/refs/tags/{TAG}"
HOSTS_OFICIAIS = ("codeload.github.com", "github.com", "objects.githubusercontent.com")
SHA256_FONTE: str | None = None                      # o GitHub não publica checksum do zip: a 1ª instalação anota
TAMANHO_GB = 5.0                                     # fonte + Python + PyTorch (CPU) + bibliotecas, sem modelos
MAX_ZIP = 400 * 1024 * 1024
OCIOSO_S = 10 * 60                                   # desliga depois de 10 min sem uso (como o próprio VoiceStudio)
VIGIA_S = 15.0
ESPERA_SAUDE_S = 300

_trava = threading.RLock()
_inst = {"rodando": False, "etapa": "", "progresso": 0.0, "erro": None, "log": []}
_proc: dict = {"p": None, "porta": None, "ultimo_uso": 0.0, "iniciando": False, "erro": None, "saude": None}


class ErroGerenciado(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


# ---------------------------------------------------------------- pastas
def pasta() -> Path:
    return config.DADOS / "voz" / "voicestudio"


def _fonte() -> Path:
    return pasta() / "fonte"


def _venv() -> Path:
    return pasta() / "venv"


def _marca() -> Path:
    return pasta() / "pronto.json"


def _arq_pid() -> Path:
    return pasta() / "processo.json"


def instalado() -> bool:
    return _marca().exists() and (_fonte() / "backend" / "main.py").exists()


def _uv() -> str | None:
    from .voz_clone import _uv as uv
    return uv()


def _env() -> dict:
    """Tudo do VoiceStudio dentro de dados/voz/voicestudio (Regra 0)."""
    b = pasta()
    env = dict(os.environ)
    env.update({
        "UV_PROJECT_ENVIRONMENT": str(_venv()), "UV_CACHE_DIR": env.get("UV_CACHE_DIR") or str(b / "cache" / "uv"),
        "HF_HOME": str(b / "cache" / "huggingface"), "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DISABLE_XET": "1",
        "TORCH_HOME": str(b / "cache" / "torch"), "XDG_CACHE_HOME": str(b / "cache"),
        "TMP": str(b / "tmp"), "TEMP": str(b / "tmp"), "TMPDIR": str(b / "tmp"),
        "OMNIVOICE_DATA_DIR": str(b / "dados"), "OMNIVOICE_BIND_HOST": "127.0.0.1",
        "OMNIVOICE_MCP_DISABLE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "DO_NOT_TRACK": "1",
    })
    for d in ("tmp", "dados", "cache"):
        (b / d).mkdir(parents=True, exist_ok=True)
    return env


def estado() -> dict:
    limpar_orfao()
    with _trava:
        inst = {k: v for k, v in _inst.items() if k != "log"}
        p = _proc["p"]
        ligado = bool(p and p.poll() is None and _proc["saude"] == "ok")
        return {"instalado": instalado(), "instalacao": inst, "ligado": ligado, "iniciando": _proc["iniciando"],
                "erro": _proc["erro"], "porta": _proc["porta"] if ligado else None, "tag": TAG,
                "tamanho_gb": TAMANHO_GB, "gpu": _ler_marca().get("gpu", False),
                "dispositivo": _proc.get("dispositivo"), "pasta": str(pasta())}


def _ler_marca() -> dict:
    try:
        return json.loads(_marca().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- instalar
def instalar(gpu: bool = False) -> dict:
    from . import vcredist      # 1.6.1 (V2): o VoiceStudio também precisa do Visual C++ da Microsoft
    if vcredist.falta():
        raise ErroGerenciado(vcredist.MOTIVO + " Instale o componente primeiro (o app pede a confirmação).", 428)
    with _trava:
        if _inst["rodando"]:
            raise ErroGerenciado("Já estou instalando o VoiceStudio. Espere terminar.", 409)
        try:
            pasta().mkdir(parents=True, exist_ok=True)
            livre = shutil.disk_usage(pasta()).free / 1e9
        except OSError:
            livre = 999
        if livre < TAMANHO_GB + 3:                   # + um modelo pequeno
            precisa, tem = f"{TAMANHO_GB + 3:.0f}", f"{livre:.1f}".replace(".", ",")
            raise ErroGerenciado(f"Falta espaço: o VoiceStudio precisa de uns {precisa} GB (com um modelo) e há {tem} GB "
                                 "livres no disco do app.", 507)
        if not _uv():
            raise ErroGerenciado("Não achei o instalador de pacotes (uv) do app. Rode o instalar.bat de novo.", 500)
        _inst.update(rodando=True, etapa="Baixando o VoiceStudio", progresso=0.02, erro=None, log=[])
    threading.Thread(target=_instalar, args=(bool(gpu),), daemon=True, name="voicestudio-instalar").start()
    return estado()


def _baixar_fonte(destino: Path) -> str:
    """Baixa o zip da versão TAG do GitHub oficial (só desses hosts) e devolve o sha256."""
    req = urllib.request.Request(URL_FONTE, headers={"User-Agent": "EstudioDeCortes"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=120) as r:
        final = urllib.parse.urlsplit(r.geturl()).hostname or ""
        if final not in HOSTS_OFICIAIS:
            raise ErroGerenciado(f"O download foi desviado para um endereço que não é o GitHub oficial ({final}).")
        total = 0
        with open(destino, "wb") as f:
            while True:
                bloco = r.read(1 << 20)
                if not bloco:
                    break
                total += len(bloco)
                if total > MAX_ZIP:
                    raise ErroGerenciado("O arquivo do VoiceStudio veio grande demais. Download cancelado.")
                h.update(bloco)
                f.write(bloco)
                with _trava:
                    _inst["progresso"] = min(0.12, 0.02 + total / 60e6 * 0.1)
    return h.hexdigest()


def conferir_zip(arq: Path, destino: Path) -> None:
    """Confere e extrai: zip íntegro, nada fora da pasta (../), e é mesmo o VoiceStudio (pyproject "omnivoice",
    uv.lock e backend/main.py)."""
    try:
        z = zipfile.ZipFile(arq)
    except zipfile.BadZipFile:
        raise ErroGerenciado("O arquivo baixado do VoiceStudio veio estragado. Tente de novo.") from None
    with z:
        if z.testzip() is not None:
            raise ErroGerenciado("O arquivo baixado do VoiceStudio veio estragado. Tente de novo.")
        nomes = z.namelist()
        raiz = nomes[0].split("/")[0] + "/" if nomes else ""
        for n in nomes:
            if n.startswith("/") or ".." in Path(n).parts or not n.startswith(raiz) or ":" in n:
                raise ErroGerenciado("O arquivo do VoiceStudio tem um caminho suspeito. Instalação cancelada.")
        for obrig in ("pyproject.toml", "uv.lock", "backend/main.py"):
            if raiz + obrig not in nomes:
                raise ErroGerenciado("O arquivo baixado não parece o VoiceStudio. Instalação cancelada.")
        if 'name = "omnivoice"' not in z.read(raiz + "pyproject.toml").decode("utf-8", "replace"):
            raise ErroGerenciado("O arquivo baixado não parece o VoiceStudio. Instalação cancelada.")
        tmp = destino.with_name(destino.name + ".novo")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        z.extractall(tmp)
    shutil.rmtree(destino, ignore_errors=True)
    (tmp / raiz.rstrip("/")).rename(destino)
    shutil.rmtree(tmp, ignore_errors=True)


def _rodar(args: list, etapa: str, ini: float, fim: float, teto: float, env: dict) -> None:
    with _trava:
        _inst.update(etapa=etapa, progresso=ini)
    p = subprocess.Popen([str(a) for a in args], cwd=str(_fonte()), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0 = time.time()
    for linha in p.stdout:
        with _trava:
            _inst["log"] = (_inst["log"] + [linha.decode("utf-8", "replace").strip()])[-40:]
            _inst["progresso"] = min(fim - 0.01, ini + (fim - ini) * (1 - 1 / (1 + (time.time() - t0) / 300)))
        if time.time() - t0 > teto:
            p.kill()
    p.wait()
    if p.returncode != 0:
        raise RuntimeError(f"{etapa} falhou ({' | '.join(_inst['log'][-3:])[-400:]})")


def _windows() -> bool:
    return os.name == "nt"


def _pacotes_nvidia(lock: str) -> list[str]:
    return sorted({m for m in re.findall(r'^name = "(nvidia-[a-z0-9-]+)"$', lock, re.M) if m != "nvidia-ml-py"})


def _instalar(gpu: bool) -> None:
    env = _env()
    uv = _uv()
    try:
        _marca().unlink(missing_ok=True)
        zipf = pasta() / "tmp" / f"voicestudio-{TAG}.zip"
        sha = _baixar_fonte(zipf)
        if SHA256_FONTE and sha != SHA256_FONTE:
            raise ErroGerenciado("O arquivo do VoiceStudio não bate com o esperado (sha256). Instalação cancelada.")
        with _trava:
            _inst.update(etapa="Conferindo o arquivo", progresso=0.13)
        conferir_zip(zipf, _fonte())
        zipf.unlink(missing_ok=True)
        usou_gpu = False
        if gpu and _windows():
            try:                                      # receita oficial do VoiceStudio para AMD no Windows (RX 6600 = gfx1032)
                lock = (_fonte() / "uv.lock").read_text(encoding="utf-8")
                nao = [x for n in ["torch", "torchaudio", "torchvision", "ctranslate2", *_pacotes_nvidia(lock)]
                       for x in ("--no-install-package", n)]
                genv = dict(env, OMNIVOICE_TORCH_VARIANT="rocm")
                _rodar([uv, "sync", "--locked", "--inexact", *nao, "--python", "3.12"], "Instalando (placa de vídeo AMD)",
                       0.15, 0.6, 7200, genv)
                _rodar([uv, "run", "--no-sync", "python", "-m", "backend.core.windows_rocm.install", "--uv", uv],
                       "Instalando o ROCm da AMD (experimental)", 0.6, 0.95, 7200, genv)
                usou_gpu = True
            except Exception as e:  # noqa: BLE001   placa não deu: volta para o processador
                with _trava:
                    _inst["log"].append(f"Placa de vídeo não deu certo ({e}); usando o processador.")
                shutil.rmtree(_venv(), ignore_errors=True)
        if not usou_gpu:
            _rodar([uv, "sync", "--locked", "--no-group", "cuda", "--group", "cpu"],
                   "Instalando o motor do VoiceStudio (PyTorch e bibliotecas, ~4 GB)", 0.15, 0.97, 7200, env)
        _marca().write_text(json.dumps({"tag": TAG, "sha256": sha, "em": time.time(), "gpu": usou_gpu}), encoding="utf-8")
        from . import voz_voicestudio as vs           # daqui em diante o app usa o VoiceStudio dele mesmo
        vs._salvar_cfg({**vs._cfg(), "gerenciado": True, "url": vs._cfg().get("url") or vs.URL_PADRAO})
        with _trava:
            _inst.update(rodando=False, etapa="Pronto", progresso=1.0,
                         erro=None if usou_gpu or not gpu else "A placa de vídeo não funcionou; instalado para o processador.")
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "No space" in msg or "Errno 28" in msg:
            msg = "O disco do app encheu durante a instalação. Libere espaço e tente de novo."
        elif isinstance(e, OSError) and not isinstance(e, ErroGerenciado):
            msg = f"A internet caiu ou o GitHub não respondeu ({e}). Tente de novo."
        with _trava:
            _inst.update(rodando=False, etapa="Falhou", erro=msg[:600])


def remover() -> dict:
    parar()
    if _inst["rodando"]:
        raise ErroGerenciado("O VoiceStudio está sendo instalado. Espere terminar.", 409)
    shutil.rmtree(pasta(), ignore_errors=True)
    if pasta().exists():
        raise ErroGerenciado(f"Não consegui apagar tudo (algum arquivo está aberto). Feche o app e apague {pasta()}.", 409)
    from . import voz_voicestudio as vs
    c = vs._cfg()
    if c.get("gerenciado"):
        vs.esquecer()
        from . import voz_clone      # as vozes criadas nele sumiram junto: o próximo uso recria
        voz_clone.esquecer_vozes_voicestudio()
    return estado()


# ---------------------------------------------------------------- ligar / desligar (escondido)
def _porta_livre() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


def _http_saude(url: str):
    from . import voz_voicestudio as vs
    try:
        st, _, dados = vs._http("GET", f"{url}/health", {}, None, 5)
    except Exception:  # noqa: BLE001
        return None, {}
    try:
        return st, json.loads(dados.decode("utf-8"))
    except ValueError:
        return st, {}


def _comando(porta: int) -> list[str]:
    return [_uv() or "uv", "run", "--no-sync", "uvicorn", "main:app", "--app-dir", "backend",
            "--host", "127.0.0.1", "--port", str(porta)]


def garantir(espera_s: float = ESPERA_SAUDE_S) -> str:
    """Liga o motor (se precisar) e devolve o endereço. Chamado antes de cada pedido ao VoiceStudio gerenciado."""
    if not instalado():
        raise ErroGerenciado("O VoiceStudio ainda não está instalado. Clique em \"Instalar VoiceStudio\".", 409)
    with _trava:
        p = _proc["p"]
        if p and p.poll() is None and _proc["saude"] == "ok":
            _proc["ultimo_uso"] = time.time()
            return f"http://127.0.0.1:{_proc['porta']}"
        if not (p and p.poll() is None):
            limpar_orfao()
            porta = _porta_livre()
            chave = secrets.token_urlsafe(32)
            env = dict(_env(), OMNIVOICE_PORT=str(porta), OMNIVOICE_API_KEY=chave)
            log = open(pasta() / "voicestudio.log", "ab")
            kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0) |
                  getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)} if os.name == "nt" else {"start_new_session": True}
            p = subprocess.Popen(_comando(porta), cwd=str(_fonte()), stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, env=env, **kw)
            log.close()
            _proc.update(p=p, porta=porta, iniciando=True, erro=None, saude=None, ultimo_uso=time.time())
            _arq_pid().write_text(json.dumps({"pid": p.pid, "porta": porta, "inicio": time.time()}), encoding="utf-8")
            from . import voz_voicestudio as vs
            vs._salvar_cfg({**vs._cfg(), "url": f"http://127.0.0.1:{porta}", "chave": chave, "gerenciado": True})
            _vigia()
    url = f"http://127.0.0.1:{_proc['porta']}"
    fim = time.time() + espera_s
    while time.time() < fim:
        if p.poll() is not None:
            with _trava:
                _proc.update(iniciando=False, erro="O VoiceStudio fechou ao ligar. Veja dados/voz/voicestudio/voicestudio.log.")
            raise ErroGerenciado(_proc["erro"], 503)
        st, j = _http_saude(url)
        if st == 200:
            with _trava:
                _proc.update(iniciando=False, saude="ok", dispositivo=j.get("device"), ultimo_uso=time.time())
            return url
        time.sleep(1.0)
    with _trava:
        _proc.update(iniciando=False, erro="O VoiceStudio demorou demais para ligar.")
    parar()
    raise ErroGerenciado("O VoiceStudio demorou demais para ligar. Tente de novo (a 1ª vez é mais lenta).", 504)


def usou() -> None:
    _proc["ultimo_uso"] = time.time()


def _matar_arvore(pid: int) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/pid", str(pid), "/T", "/F"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=30)
        else:
            import signal
            os.killpg(os.getpgid(pid), signal.SIGTERM)
            time.sleep(1.0)
            try:
                os.killpg(os.getpgid(pid), signal.SIGKILL)
            except OSError:
                pass
    except Exception:  # noqa: BLE001
        pass


def parar() -> dict:
    with _trava:
        p, porta = _proc["p"], _proc["porta"]
        _proc.update(p=None, saude=None, iniciando=False)
    if p and p.poll() is None:
        try:                                          # como o app do VoiceStudio: avisa e fecha a árvore
            from . import voz_voicestudio as vs
            vs._http("POST", f"http://127.0.0.1:{porta}/system/shutdown-intent", {}, None, 5)
        except Exception:  # noqa: BLE001
            pass
        _matar_arvore(p.pid)
        try:
            p.wait(timeout=10)
        except Exception:  # noqa: BLE001
            pass
    _apagar_pid()
    return {"ligado": False}


def _apagar_pid() -> None:
    """O vigia e a tela podem apagar juntos: no Windows, o segundo recebe "acesso negado". Se o arquivo sobrar, a próxima limpeza o tira."""
    for _ in range(5):
        try:
            _arq_pid().unlink(missing_ok=True)
            return
        except OSError:
            time.sleep(0.05)


def limpar_orfao() -> None:
    """Sobrou um VoiceStudio de uma sessão anterior (o app fechou de mau jeito)? Fecha, se for mesmo o nosso."""
    arq = _arq_pid()
    if not arq.exists() or (_proc["p"] and _proc["p"].poll() is None):
        return
    try:
        info = json.loads(arq.read_text(encoding="utf-8"))
        import psutil
        pr = psutil.Process(int(info["pid"]))
        linha = " ".join(pr.cmdline())
        if "uvicorn" in linha and "main:app" in linha:     # só o nosso (pid pode ter sido reaproveitado)
            _matar_arvore(pr.pid)
    except Exception:  # noqa: BLE001   processo já não existe
        pass
    _apagar_pid()


_vigia_th: dict = {"t": None}


def _vigia() -> None:
    """Desliga o motor depois de OCIOSO_S sem uso (o VoiceStudio come memória parado)."""
    if _vigia_th["t"] and _vigia_th["t"].is_alive():
        return

    def laco():
        while True:
            time.sleep(VIGIA_S)
            p = _proc["p"]
            if not p or p.poll() is not None:
                return
            if _proc["iniciando"]:
                continue                               # ainda ligando: não conta como parado
            if time.time() - _proc["ultimo_uso"] > OCIOSO_S and not _ocupado():
                parar()
                return
    _vigia_th["t"] = threading.Thread(target=laco, daemon=True, name="voicestudio-vigia")
    _vigia_th["t"].start()


def _ocupado() -> bool:
    from . import voz_clone as vc
    return any(t["estado"] in ("na_fila", "gerando") and t["provedor"] == "voicestudio" for t in vc.tarefas())


atexit.register(parar)
