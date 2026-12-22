"""1.4.1: ditar o "Pedido para este vídeo" pelo microfone.

O áudio gravado no navegador (webm/opus, até ~60 s) é transcrito AQUI no PC, com o mesmo faster-whisper do app
(o modelo já carregado é reaproveitado), em português: funciona sem internet e não custa nada. Nada de Web Speech API
(no Chrome/Edge ela manda o áudio para o Google e falha sem internet). O arquivo temporário fica em dados/tmp (no D:,
Regra 0) e é apagado logo depois.

Destaq Cut (contrato 1.1, §9.5): o microfone do chat tem um modelo só dele, carregado antes (`aquecer`), devolvido
depois de 10 min parado, e que não completa a fala com silêncio até 30 s. Enquanto ouve, existe dados/tmp/ditando: a
escuta dos vídeos espera (`ditando()`). O ditado dos lotes não usa nada disso.
"""
import contextlib
import contextvars
import os
import re
import threading
import time
import uuid
from pathlib import Path

from . import config

MAX_BYTES = 6 * 1024 * 1024          # ~60 s de opus sobra muito
MAX_SEGUNDOS = 75.0


LONGA = "A gravação passou de 1 minuto. Grave um pedido mais curto."
TEXTOS = {                           # contrato §9.5; a tela usa os mesmos
    "preparando": "Preparando o microfone…",
    "bloqueado": "O microfone está bloqueado. Clique no cadeado ao lado do endereço e permita.",
    "sem_microfone": "Não achei um microfone neste PC.",
    "nada": "Não ouvi nada. Fale mais perto e tente de novo.",
    "demorando": "Está demorando.",
}
_OPCOES = dict(language="pt", vad_filter=True, beam_size=1, condition_on_previous_text=False)
_NO_CHAT = contextvars.ContextVar("ditado_no_chat", default=False)


class ErroDitado(Exception):
    pass


def _texto(segmentos) -> str:
    t = " ".join(str(getattr(s, "text", s) or "").strip() for s in segmentos)
    return re.sub(r"\s+", " ", t).strip()


def transcrever_arquivo(caminho: Path, cfg: dict | None = None) -> str:
    from . import midia, transcrever
    cfg = cfg or config.carregar()
    if _NO_CHAT.get():
        som = midia.audio_16k(str(caminho))
        if len(som) > MAX_SEGUNDOS * 16000:
            raise ErroDitado(LONGA)
        with _usar(cfg) as modelo:
            return _texto(modelo.transcribe(som, **_OPCOES)[0])      # as frases só são ouvidas aqui dentro
    modelo = transcrever._carregar_modelo(_nome(cfg), int(cfg.get("whisper_threads") or 0))
    try:
        segs, info = modelo.transcribe(str(caminho), **_OPCOES)
    except TypeError:                                     # o PyAV 19 não abre mais o arquivo pelo faster-whisper 1.2
        segs, info = modelo.transcribe(midia.audio_16k(str(caminho)), **_OPCOES)
    if getattr(info, "duration", 0) and float(info.duration) > MAX_SEGUNDOS:
        raise ErroDitado(LONGA)
    return _texto(segs)


def transcrever_bytes(dados: bytes, sufixo: str = ".webm") -> str:
    """O pedido ditado de um lote (até 600 caracteres)."""
    from .pedido import limpar_pedido
    return limpar_pedido(_ouvir(dados, sufixo))


def ditar_no_chat(dados: bytes, sufixo: str = ".webm") -> dict:
    """Microfone do chat: {"texto", "aviso"}. Cabe 1 minuto de fala; se passar, o aviso diz até onde foi."""
    from .pedido import limpar_com_aviso
    marca = _NO_CHAT.set(True)
    try:
        with _passar_na_frente():
            texto, aviso = limpar_com_aviso(_ouvir(dados, sufixo))
    finally:
        _NO_CHAT.reset(marca)
    return {"texto": texto, "aviso": aviso if texto else TEXTOS["nada"]}


def _ouvir(dados: bytes, sufixo: str) -> str:
    """Grava num temporário de dados/tmp, transcreve e apaga (sempre)."""
    if not dados:
        raise ErroDitado("Não chegou nenhum áudio. Tente gravar de novo.")
    if len(dados) > MAX_BYTES:
        raise ErroDitado("Gravação grande demais (máximo 1 minuto).")
    pasta = config.DADOS / "tmp"
    pasta.mkdir(parents=True, exist_ok=True)
    sufixo = sufixo if re.fullmatch(r"\.(webm|ogg|wav|m4a|mp4|mp3)", sufixo or "") else ".webm"
    arq = pasta / f"pedido_{uuid.uuid4().hex}{sufixo}"
    try:
        arq.write_bytes(dados)
        try:
            return transcrever_arquivo(arq)
        except ErroDitado:
            raise
        except Exception as e:  # noqa: BLE001
            raise ErroDitado(f"Não consegui ouvir a gravação ({type(e).__name__}). Tente de novo ou digite o pedido.")
    finally:
        try:
            arq.unlink(missing_ok=True)
        except OSError:
            pass


# ---------------------------------------------------------------- o modelo do chat, já quente
MEMORIA_LIVRE = 4 * 1024 ** 3        # só carrega antes da hora com isto livre (o large-v3-turbo ocupa 1,7 GB)
PARADO_S = 600.0                     # sem uso por este tempo: devolve a memória
JANELA_MIN, JANELA_FOLGA = 1500, 400      # quadros de 10 ms: 15 s no mínimo, e 4 s de silêncio depois da fala


class _Quente:
    """O que está carregado. `trava` guarda estes campos (rápida); `carga` deixa carregar um por vez (demorada)."""
    def __init__(self):
        self.trava, self.carga = threading.Lock(), threading.Lock()
        self.modelo = self.nome = self.vigia = None
        self.ultimo, self.carregando, self.usando = 0.0, 0, 0


_q = _Quente()


def _nome(cfg: dict) -> str:
    return cfg.get("whisper_modelo", "large-v3-turbo")


def memoria_livre() -> int | None:
    """Bytes livres no PC, sem psutil; None se não dá para saber."""
    try:
        if os.name == "nt":
            return _memoria_windows()
        for linha in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            if linha.startswith("MemAvailable:"):
                return int(linha.split()[1]) * 1024
    except Exception:  # noqa: BLE001
        pass
    return None


def _memoria_windows() -> int | None:
    import ctypes

    class Estado(ctypes.Structure):          # MEMORYSTATUSEX
        _fields_ = [("tamanho", ctypes.c_uint32), ("uso", ctypes.c_uint32)] + [
            (n, ctypes.c_uint64) for n in ("total", "livre", "total_pag", "livre_pag", "total_v", "livre_v", "ext")]
    e = Estado()
    e.tamanho = ctypes.sizeof(e)
    return int(e.livre) if ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(e)) else None


def estado(cfg: dict | None = None) -> str:
    """Para a tela: "pronto", "preparando" ou "frio" (carrega na hora de usar)."""
    with _q.trava:
        if _q.carregando:
            return "preparando"
        if _q.modelo is not None and (cfg is None or _q.nome == _nome(cfg)):
            return "pronto"
    return "pronto" if _emprestado(_nome(cfg or config.carregar())) is not None else "frio"


def aquecer(cfg: dict | None = None) -> str:
    """Carrega o modelo em segundo plano e devolve o estado na hora. Chamar de novo não carrega outra vez. Não baixa
    nada: modelo que ainda não está no PC fica para a hora de usar, como sempre foi."""
    cfg = cfg or config.carregar()
    livre = memoria_livre()
    with _q.trava:
        if _q.carregando:
            return "preparando"
        if _q.modelo is not None and _q.nome == _nome(cfg):
            _q.ultimo = time.monotonic()
            return "pronto"
        cabe = livre is not None and livre >= MEMORIA_LIVRE
        if cabe:
            _q.carregando += 1
    if not cabe:
        return estado(cfg)

    def fundo() -> None:
        try:
            with _q.carga:
                _carregar(cfg)
        except Exception:  # noqa: BLE001  (sem o modelo quente, o microfone só demora mais)
            pass
        finally:
            with _q.trava:
                _q.carregando -= 1
    try:
        threading.Thread(target=fundo, name="ditado-aquecer", daemon=True).start()
    except RuntimeError:
        with _q.trava:
            _q.carregando -= 1
        return "frio"
    return "preparando"


def _carregar(cfg: dict):
    """O modelo do chat (com `carga` na mão): o que já está quente ou um novo."""
    nome = _nome(cfg)
    with _q.trava:
        if _q.modelo is not None and _q.nome == nome:
            return _q.modelo
        _q.modelo = _q.nome = None                        # trocou nas Configurações: solta o antigo antes
    modelo = _criar(nome, int(cfg.get("whisper_threads") or 0))
    with _q.trava:
        _q.modelo, _q.nome, _q.ultimo = modelo, nome, time.monotonic()
        if _q.vigia is None:
            _q.vigia = threading.Thread(target=_vigiar, name="ditado-vigia", daemon=True)
            _q.vigia.start()
    return modelo


def _criar(nome: str, threads: int):
    """Só abre o que já está na pasta do app (Regra 0), sem perguntar nada à internet."""
    from faster_whisper import WhisperModel

    from . import leve

    class Curto(WhisperModel):
        """O Whisper completa toda fala com silêncio até 30 s, e quase todo o tempo vai nisso: aqui, até 15 s."""
        def encode(self, features):
            return super().encode(_encurtar(features))
    return Curto(nome, device="cpu", compute_type="int8", download_root=str(config.MODELOS),
                 cpu_threads=leve.threads_whisper(threads), local_files_only=True)


def _encurtar(f):
    """Tira do fim o silêncio de enchimento (colunas só de zeros), deixando a folga. Fala longa não muda."""
    cheias = f.any(axis=tuple(range(f.ndim - 1))).nonzero()[0]
    fim = int(cheias[-1]) + 1 if len(cheias) else 0
    return f[..., :max(JANELA_MIN, (fim + JANELA_FOLGA + 1) // 2 * 2)]


def _emprestado(nome: str):
    """O modelo que este processo já carregou para os vídeos, se for o mesmo; senão None."""
    import sys
    t = sys.modules.get(f"{__package__}.transcrever")
    return t._modelo if t is not None and t._modelo_nome == nome else None


@contextlib.contextmanager
def _usar(cfg: dict):
    """O modelo para uma escuta: o quente (esperando, se está carregando), o dos vídeos, ou carrega agora."""
    from . import transcrever
    with _q.trava:
        contei = int(_q.modelo is None or _q.nome != _nome(cfg))
        _q.carregando += contei
        _q.usando += 1
    try:
        try:
            with _q.carga:
                with _q.trava:
                    modelo = _q.modelo if _q.nome == _nome(cfg) else None
                if modelo is None:
                    modelo = _emprestado(_nome(cfg))
                if modelo is None:
                    try:
                        modelo = _carregar(cfg)
                    except Exception:  # noqa: BLE001  (não está no PC: o caminho de sempre baixa, ou explica)
                        modelo = transcrever._carregar_modelo(_nome(cfg), int(cfg.get("whisper_threads") or 0))
        finally:
            with _q.trava:
                _q.carregando -= contei
        yield modelo
    finally:
        with _q.trava:
            _q.usando -= 1
            _q.ultimo = time.monotonic()


def _vigiar() -> None:
    """Devolve a memória depois de `PARADO_S` sem uso, nunca no meio de uma escuta."""
    while True:
        with _q.trava:
            falta = PARADO_S if _q.usando else _q.ultimo + PARADO_S - time.monotonic()
            if _q.modelo is None and not _q.carregando or falta <= 0:
                _q.modelo = _q.nome = _q.vigia = None
                break
        time.sleep(min(max(falta, 0.01), 30.0))
    import ctypes
    import gc
    gc.collect()
    if os.name != "nt":                                   # o Linux guarda para si o que foi pedido por outra linha
        with contextlib.suppress(Exception):
            ctypes.CDLL(None).malloc_trim(0)


# ---------------------------------------------------------------- "estou ouvindo": a escuta dos vídeos espera
VALE_S, TOQUE_S = 20.0, 5.0          # sinal com mais de 20 s sem toque não vale
MAXIMO_S = 180.0                     # escuta travada: para de tocar, e o preparo segue
_ouvindo = [0]
_ouvindo_trava = threading.Lock()


def _sinal() -> Path:
    return config.DADOS / "tmp" / "ditando"


def ditando() -> bool:
    """Alguém está falando com o app agora? (para o preparo, em qualquer processo)"""
    try:
        return abs(time.time() - _sinal().stat().st_mtime) <= VALE_S
    except OSError:
        return False


@contextlib.contextmanager
def _passar_na_frente():
    """dados/tmp/ditando existe aqui dentro, tocado de tempos em tempos. Falhar nisso nunca atrapalha a escuta."""
    arq, parar = _sinal(), threading.Event()

    def tocar() -> None:
        fim = time.monotonic() + MAXIMO_S
        while not parar.wait(TOQUE_S) and time.monotonic() < fim:
            with contextlib.suppress(OSError):
                os.utime(arq)
    with _ouvindo_trava:
        _ouvindo[0] += 1
        with contextlib.suppress(OSError):
            arq.parent.mkdir(parents=True, exist_ok=True)
            arq.write_text(str(os.getpid()), encoding="ascii")
    fio = threading.Thread(target=tocar, name="ditado-sinal", daemon=True)
    with contextlib.suppress(RuntimeError):
        fio.start()
    try:
        yield
    finally:
        parar.set()
        with _ouvindo_trava:
            _ouvindo[0] -= 1
            if not _ouvindo[0]:                           # duas gravações juntas: só a última apaga
                _apagar(arq)


def _apagar(arq: Path) -> None:
    for n in range(8):                                    # Windows: alguém pode estar olhando o arquivo agora
        try:
            arq.unlink(missing_ok=True)
            return
        except OSError:
            time.sleep(0.02 * (n + 1))
