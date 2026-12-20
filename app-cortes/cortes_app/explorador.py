"""1.6.3: "Mostrar no Explorador" (abre a pasta com o arquivo já selecionado) num lugar só.

O explorer.exe não lê a linha de comando como os outros programas: com lista ([..., "/select,", caminho]) o
subprocess põe aspas só quando há espaço e o explorer quebra o caminho na VÍRGULA ("Corte 1, final.mp4" abria
"Documentos"). Por isso vai uma string única com o caminho entre aspas: explorer /select,"D:\\...\\a, b.mp4".
Aspas não existem em nome de arquivo no Windows, então o caminho nunca fecha as aspas antes da hora."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


def comando_selecionar(caminho) -> str:
    """A linha de comando exata passada ao Windows."""
    alvo = str(Path(caminho))
    if '"' in alvo:
        raise ValueError("Caminho com aspas não é válido no Windows.")
    return f'explorer /select,"{alvo}"'


def mostrar(caminho, windows: bool | None = None) -> bool:
    """Abre o Explorador com o arquivo selecionado (só no Windows). Devolve True se o comando foi disparado."""
    if not (os.name == "nt" if windows is None else windows):
        return False
    subprocess.Popen(comando_selecionar(caminho),   # noqa: S603 (string de propósito: ver o topo do arquivo)
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return True
