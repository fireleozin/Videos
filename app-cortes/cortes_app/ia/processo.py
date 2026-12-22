"""Um processo ainda existe? (sem psutil: isto também roda no celular)"""
from __future__ import annotations

import os
from pathlib import Path


def inicio(pid: int) -> str | None:
    """Marca de quando o processo começou; "" se ele não existe; None se não dá para saber. O Windows e o Linux dão o
    mesmo número a outro programa depois: por isso a marca, e não só o número."""
    try:
        return _windows(pid) if os.name == "nt" else _unix(pid)
    except Exception:  # noqa: BLE001
        return None


def _unix(pid: int) -> str | None:
    if Path("/proc/self/stat").exists():
        try:
            campos = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()
        except FileNotFoundError:
            return ""
        return "" if campos[0] in ("Z", "X") else campos[19]
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return ""
    except PermissionError:
        pass
    return None


def _windows(pid: int) -> str | None:
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype, k.OpenProcess.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]
    k.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
    k.CloseHandle.argtypes = [w.HANDLE]
    h = k.OpenProcess(0x1000, False, pid)                 # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return "" if ctypes.get_last_error() == 87 else None      # 87: não existe; 5: existe e não deixa olhar
    try:
        codigo, t = w.DWORD(), [w.FILETIME() for _ in range(4)]
        if k.GetExitCodeProcess(h, ctypes.byref(codigo)) and codigo.value != 259:      # 259: ainda rodando
            return ""
        if not k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
            return None
        return str((t[0].dwHighDateTime << 32) | t[0].dwLowDateTime)
    finally:
        k.CloseHandle(h)


def morreu(pid, marca) -> bool:
    """Certeza de que o processo acabou. Na dúvida, não."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    agora = inicio(pid)
    return agora == "" or bool(agora and marca and agora != marca)
