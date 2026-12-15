"""1.6.1 (L3) Modo "PC leve": o app trabalha sem travar o computador.

Ligado em Configurações (config "pc_leve", desligado por padrão). Com ele ligado:
- os processos pesados (análise, render, FFmpeg, transcrição) rodam com prioridade baixa (abaixo do normal no
  Windows, "nice" no Linux): o PC continua respondendo para quem está usando;
- o FFmpeg e o Whisper usam no máximo metade dos núcleos;
- só uma tarefa pesada de cada vez: a segunda espera a primeira terminar (trava entre processos, ver `vez`);
- os modelos leves viram o padrão (detector de placas "Rápido"; voz Chatterbox): a pessoa ainda pode escolher outro.

Os processos de fundo herdam a escolha pela variável CORTES_PC_LEVE ("1"/"0"), gravada por quem os dispara: mudar
a opção no meio não muda o que já está rodando.
"""
import contextlib
import os
import time
from pathlib import Path

from . import config

ENV = "CORTES_PC_LEVE"
BELOW_NORMAL = 0x00004000          # BELOW_NORMAL_PRIORITY_CLASS (Windows)
IDLE = 0x00000040                  # IDLE_PRIORITY_CLASS (Windows)
NICE_LEVE = 10                     # Linux/macOS (testes)


def ligado(cfg: dict | None = None) -> bool:
    v = os.environ.get(ENV)
    if cfg is None and v in ("0", "1"):
        return v == "1"
    try:
        cfg = cfg if cfg is not None else config.carregar()
        return bool(cfg.get("pc_leve"))
    except Exception:  # noqa: BLE001  (config ilegível: segue o normal)
        return False


ENV_NOITE = "CORTES_NOITE"         # 1.6.1: tarefa da fila da noite (ninguém usando o PC): sem limite de núcleos


def limitar_nucleos() -> bool:
    """Metade dos núcleos só no modo PC leve e fora da fila da noite (a prioridade baixa continua)."""
    return ligado() and os.environ.get(ENV_NOITE) != "1"


def metade_dos_nucleos() -> int:
    return max(1, (os.cpu_count() or 2) // 2)


def threads_whisper(pedido: int = 0) -> int:
    """Núcleos do Whisper: o que a pessoa escolheu; senão (0 = automático) metade dos núcleos no modo PC leve."""
    pedido = int(pedido or 0)
    if pedido > 0:
        return pedido
    return metade_dos_nucleos() if limitar_nucleos() else 0


def env_filho(base: dict | None = None) -> dict:
    """Ambiente para um processo de fundo: leva a escolha atual do modo PC leve."""
    env = dict(base if base is not None else os.environ)
    env[ENV] = "1" if ligado() else "0"
    return env


def flags_criacao() -> int:
    """Flag extra do Popen no Windows (prioridade abaixo do normal). Os filhos (FFmpeg) herdam a prioridade."""
    return BELOW_NORMAL if os.name == "nt" and ligado() else 0


def baixar_prioridade() -> bool:
    """Põe ESTE processo em prioridade baixa (vale para os FFmpeg que ele abrir). True se mudou."""
    if not ligado():
        return False
    try:
        import psutil
        p = psutil.Process()
        if os.name == "nt":
            if p.nice() not in (psutil.BELOW_NORMAL_PRIORITY_CLASS, psutil.IDLE_PRIORITY_CLASS):
                p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        elif p.nice() < NICE_LEVE:
            p.nice(NICE_LEVE)
        return True
    except Exception:  # noqa: BLE001  (sem permissão: segue na prioridade normal)
        return False


def args_ffmpeg(args: list) -> list:
    """No modo PC leve, limita os núcleos do FFmpeg (decodificar, filtros e gravar) a metade dos núcleos.
    Só mexe em comandos do ffmpeg com entrada (-i) e que ainda não escolheram -threads."""
    try:
        if not args or not os.path.basename(str(args[0])).lower().startswith("ffmpeg"):
            return args
        if "-i" not in args or "-threads" in args or not limitar_nucleos():
            return args
    except Exception:  # noqa: BLE001
        return args
    n = str(metade_dos_nucleos())
    a = list(args)
    i = a.index("-i")
    a = a[:i] + ["-threads", n] + a[i:]               # decodificação da 1ª entrada
    extra = ["-filter_threads", n]                    # filtros simples (-vf/-af; opção global)
    if "-filter_complex" in a or "-filter_complex_script" in a or "-/filter_complex" in a:
        extra += ["-filter_complex_threads", n]       # o grafo do -filter_complex usa outra opção
    a = [a[0]] + extra + a[1:]
    return a[:-1] + ["-threads", n] + a[-1:]          # encoder da saída (o último argumento é a saída)


# ---------------------------------------------------------------- uma tarefa pesada por vez
def _arq_vez() -> Path:
    return config.DADOS / "pc_leve.vez"


def _tentar(f) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _soltar(f) -> None:
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


@contextlib.contextmanager
def vez(esperando=None, intervalo: float = 2.0, avisar_a_cada: float = 30.0):
    """Só uma tarefa pesada de cada vez no modo PC leve (entre processos). Fora dele, não espera nada.
    A trava é do sistema: se o processo morrer (PC desligou), ela some sozinha e a próxima tarefa segue.
    esperando(): chamado ao começar a esperar e a cada `avisar_a_cada` s (para o status do lote)."""
    if not ligado():
        yield False
        return
    arq = _arq_vez()
    f = None
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        f = open(arq, "a+b")
        if os.name == "nt":
            f.seek(0, 2)
            if f.tell() == 0:
                f.write(b"0")
                f.flush()
    except OSError:
        if f is not None:
            f.close()
        yield False                      # sem como travar: segue (melhor rodar do que ficar parado)
        return
    try:
        ultimo = 0.0
        esperou = False
        while not _tentar(f):
            agora = time.monotonic()
            if esperando is not None and agora - ultimo >= avisar_a_cada:
                ultimo = agora
                try:
                    esperando()
                except Exception:  # noqa: BLE001
                    pass
            esperou = True
            time.sleep(intervalo)
        try:
            yield esperou
        finally:
            _soltar(f)
    finally:
        f.close()


def ocupado() -> bool:
    """Tem uma tarefa pesada segurando a vez agora? (só informativo; não segura nada)."""
    arq = _arq_vez()
    if not arq.exists():
        return False
    try:
        with open(arq, "a+b") as f:
            if _tentar(f):
                _soltar(f)
                return False
            return True
    except OSError:
        return False
