"""Destaq (antes "Estúdio de Cortes").

No Windows o app roda sem console (pythonw). Sem isto, cada programa de linha de comando que ele chama (FFmpeg,
Claude Code, yt-dlp, deno, DeepFilterNet) abriria uma janela preta piscando. Aqui todo subprocesso ganha
CREATE_NO_WINDOW, a menos que quem chamou já tenha escolhido as flags.
"""
import os
import subprocess

if os.name == "nt" and not getattr(subprocess, "_cortes_sem_janela", False):
    _SEM_JANELA = 0x08000000      # CREATE_NO_WINDOW
    _popen_init = subprocess.Popen.__init__

    def _init_sem_janela(self, *args, **kwargs):
        if not kwargs.get("creationflags"):
            kwargs["creationflags"] = _SEM_JANELA
        _popen_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = _init_sem_janela
    subprocess._cortes_sem_janela = True
