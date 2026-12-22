"""Bipe nos palavrões e nos dados pessoais da narração que a pessoa grava no projeto (mídia com papel "narracao").

O bipe vai DENTRO do arquivo, assim que a fala dela é ouvida: a prévia da tela, a janela e o vídeo final tocam o mesmo som
protegido, sem mais nenhuma conta. O núcleo chama, com a transcrição da gravação (tempo do próprio arquivo):

    faixas = bipe_narracao.faixas(palavras, cfg)                 # vazia = nada a fazer
    if faixas: bipe_narracao.bipar(gravacao, faixas, protegida)  # e o item passa a apontar para o arquivo protegido
"""
from __future__ import annotations

import os
import time
import uuid
from pathlib import Path

from .. import midia, pausas

RAMPA_S = 0.01
FREQ, NIVEL = 1000, 0.1          # o mesmo bipe do vídeo (efeitos.Mistura): 1 kHz a -20 dBFS


def faixas(palavras: list, cfg: dict) -> list:
    """[(ini, fim)] a cobrir, juntando as coladas: palavrão, se o bipe do canal está ligado (a mesma regra da fala do vídeo), e
    telefone, endereço, CEP, CPF e placa, SEMPRE (contrato 8.4)."""
    from .. import privacidade
    from ..narracao import e_palavrao
    ws = sorted(palavras or [], key=lambda w: float(w[0]))
    cobrir = [(float(a) - 0.04, float(b) + 0.04) for a, b, _ in privacidade.trechos_sensiveis(ws)]
    if cfg.get("bipe_palavrao"):
        cobrir += [(float(w[0]) - 0.02, float(pausas._fim_real(w)) + 0.02) for w in ws if e_palavrao(str(w[2]), cfg)]
    out: list = []
    for a, b in sorted((max(a, 0.0), b) for a, b in cobrir):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return [(round(a, 3), round(b, 3)) for a, b in out]


def bipar(origem, onde: list, destino) -> Path:
    """Cópia do som com bipe nas faixas `onde` (a voz some ali). O destino (.wav ou .m4a) só aparece pronto. Dá erro se
    não conseguir: quem chama não pode usar a gravação sem proteção."""
    origem, destino = Path(origem), Path(destino)
    if not onde:
        raise ValueError("Nenhuma faixa para bipar.")
    dur = float(midia.info_duracao(str(origem)))
    from . import base
    relogio = base.SOM_NO_RELOGIO if any(base.atrasos(origem)) else ""      # o som que começa depois continua no lugar dele
    # em árvore (cada amostra só olha as faixas vizinhas): 10 min com 125 bipes não podem estourar o tempo
    env = base._rampas(base._unir_exato(sorted((a - RAMPA_S, b + RAMPA_S) for a, b in onde)))
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(f"{destino.stem}.{uuid.uuid4().hex[:8]}.parcial{destino.suffix}")
    filtro = destino.with_name(f"{destino.stem}.{uuid.uuid4().hex[:8]}.filtro.txt")
    cod = ["-c:a", "pcm_s16le"] if destino.suffix.lower() == ".wav" else ["-c:a", "aac", "-b:a", "192k"]
    try:
        filtro.write_text(
            f"[0:a]{relogio}aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"aeval=exprs='val(0)*(1-min(1,{env}))+{NIVEL}*sin(2*PI*{FREQ}*t)*min(1,{env})|"
            f"val(1)*(1-min(1,{env}))+{NIVEL}*sin(2*PI*{FREQ}*t)*min(1,{env})':c=same[a]", encoding="utf-8")
        midia.rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(origem.resolve())]
                    + midia.args_filtro_arquivo(filtro.name) + ["-map", "[a]", "-ar", "48000"] + cod + [parcial.name],
                    cwd=str(destino.parent.resolve()), timeout=120.0 + 2 * dur)
        limite = time.monotonic() + 8.0
        while True:                       # no Windows, arquivo aberto (a prévia tocando, o antivírus) não deixa trocar
            try:
                os.replace(parcial, destino)
                break
            except PermissionError:
                if time.monotonic() > limite:
                    raise
                time.sleep(0.25)
    finally:
        parcial.unlink(missing_ok=True)
        filtro.unlink(missing_ok=True)
    return destino
