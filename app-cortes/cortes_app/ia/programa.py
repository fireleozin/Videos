"""Roda o Claude Code com tempo máximo, cancelar, limite de memória e sem deixar programa órfão."""
from __future__ import annotations

import os
import subprocess
import threading
import time

from . import ErroIA, relogio

_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MAX_SAIDA = 20_000_000                                    # guarda só o fim da saída (o resultado é a última linha)
MAX_ERRO = 200_000


class _Grupo:
    """O programa e todos os filhos dele, para matar juntos.

    Linux: um grupo de processos. Windows: um "job", que morre inteiro quando o app o fecha, mesmo que o `claude.cmd`
    já tenha saído e deixado um filho, e sem esperar o `taskkill` (que fica de reserva, se não der para criar o job)."""

    def __init__(self, p: subprocess.Popen):
        self.p, self.job = p, None
        if os.name == "nt":
            try:
                self.job = _criar_job(int(p._handle))
            except Exception:  # noqa: BLE001
                self.job = None

    def matar(self) -> None:
        if os.name != "nt":
            import signal
            try:
                os.killpg(self.p.pid, signal.SIGKILL)
            except OSError:
                pass
        elif self.job:
            _fechar(self.job)
            self.job = None
        elif self.p.poll() is None:
            # o taskkill demora: roda à parte, para a tela não esperar
            pid = str(self.p.pid)
            threading.Thread(target=_taskkill, args=(pid, self.p), daemon=True, name="ia-taskkill").start()
            return
        try:
            self.p.kill()
        except OSError:
            pass


def _taskkill(pid: str, p: subprocess.Popen) -> None:
    try:
        subprocess.run(["taskkill", "/T", "/F", "/PID", pid], capture_output=True, timeout=15,
                       creationflags=_SEM_JANELA)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        p.kill()
    except OSError:
        pass


def _criar_job(processo: int) -> int:
    """Job do Windows com "mata tudo ao fechar" (só ctypes)."""
    import ctypes
    from ctypes import wintypes as w

    class Basico(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD), ("c", ctypes.c_size_t),
                    ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]

    class Completo(ctypes.Structure):
        _fields_ = [("Basico", Basico), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = w.HANDLE, [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    job = k.CreateJobObjectW(None, None)
    if not job:
        raise OSError("job")
    info = Completo()
    info.Basico.LimitFlags = 0x2000                       # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
            and k.AssignProcessToJobObject(job, processo)):
        _fechar(job)
        raise OSError("job")
    return job


def _fechar(job) -> None:
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CloseHandle.argtypes = [w.HANDLE]
    k.CloseHandle(job)


def _ler(cano, destino: bytearray, maximo: int) -> None:
    """Lê até o fim, guardando só os últimos `maximo` bytes: um programa que escreve sem parar não enche a memória."""
    try:
        while True:
            pedaco = os.read(cano.fileno(), 1 << 16)
            if not pedaco:
                return
            destino += pedaco
            if len(destino) > maximo + (1 << 20):
                del destino[:-maximo]
    except (OSError, ValueError):
        pass


def _escrever(cano, dados: bytes) -> None:
    try:
        resto = memoryview(dados)
        while resto:                                      # cano cheio: a escrita pode levar só um pedaço
            resto = resto[cano.write(resto) or 0:]
    except (OSError, ValueError):                         # o programa saiu sem ler tudo
        pass
    try:
        cano.close()
    except (OSError, ValueError):
        pass


def rodar(args: list, entrada: bytes, pasta: str, ambiente: dict, limite_s: float, cancelar) -> tuple:
    """(código de saída, saída, erros). Levanta ErroIA no cancelar e no fim do tempo, e OSError se não abrir."""
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=pasta,
                         env=ambiente, creationflags=_SEM_JANELA, start_new_session=(os.name != "nt"), bufsize=0)
    grupo, saida, erro = _Grupo(p), bytearray(), bytearray()
    linhas = [threading.Thread(target=f, args=a, daemon=True, name="ia-cano") for f, a in (
        (_ler, (p.stdout, saida, MAX_SAIDA)), (_ler, (p.stderr, erro, MAX_ERRO)), (_escrever, (p.stdin, entrada)))]
    for t in linhas:
        t.start()
    fim = time.monotonic() + limite_s
    try:
        while p.poll() is None:
            motivo = ("cancelado" if cancelar is not None and cancelar.is_set() else
                      "demorou" if time.monotonic() > fim else "")
            if motivo:
                raise ErroIA(motivo, relogio.MSG[motivo])
            linhas[0].join(0.05)                          # a saída fecha quando o programa acaba
            if not linhas[0].is_alive():
                try:
                    p.wait(0.05)
                except subprocess.TimeoutExpired:
                    pass
        # um filho esquecido pode segurar a saída aberta: o que o programa escreveu já chegou
        for t in linhas[:2]:
            t.join(0.5)
        return p.returncode, bytes(saida), bytes(erro)
    finally:
        grupo.matar()                                     # também leva embora o filho que ficou
        for cano, t in zip((p.stdout, p.stderr, p.stdin), linhas):
            t.join(0.3)
            if not t.is_alive():
                try:
                    cano.close()
                except (OSError, ValueError):
                    pass
        try:
            p.wait(0.5)
        except subprocess.TimeoutExpired:
            pass
