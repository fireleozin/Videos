"""Quem está falando, sem IA e sem programas pesados: o tom da voz (frequência fundamental) de cada frase.

A voz principal do vídeo (o criador) é a mais comum; frases com a voz bem mais aguda que ela (quase sempre uma
mulher) viram "outra voz" e a legenda fica rosa. Homem com homem não dá para separar só pelo tom: fica para a
correção manual. Resultado guardado em cache (por arquivo).
"""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from . import config, midia

SR = 16000


def _f0(x: np.ndarray) -> float | None:
    """Mediana do tom (Hz) de um pedaço de áudio, por autocorrelação (quadros de 40 ms)."""
    f, h = int(0.04 * SR), int(0.01 * SR)
    jan = np.hanning(f)
    out = []
    for i in range(0, len(x) - f, h):
        q = x[i:i + f] * jan
        q = q - q.mean()
        if np.sqrt(np.mean(q ** 2)) < 0.01:
            continue
        ac = np.correlate(q, q, "full")[f - 1:]
        lo, hi = SR // 420, SR // 70
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[0] > 0 and ac[k] / ac[0] > 0.5:
            out.append(SR / k)
    return float(np.median(out)) if len(out) > 5 else None


def outras_vozes(caminho: str, segmentos: list) -> list:
    """[(ini, fim)] (tempo do vídeo original) das frases ditas por uma voz bem mais aguda que a principal."""
    if not segmentos:
        return []
    st = os.stat(caminho)
    marca = f"{len(segmentos)}|{segmentos[0]['ini']}|{segmentos[-1]['fim']}"     # muda se a transcrição mudar
    chave = hashlib.sha1(f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|{marca}|vozes1".encode()).hexdigest()[:16]
    arq = config.CACHE / f"vozes_{chave}.json"
    if arq.exists():
        try:
            return [tuple(x) for x in json.loads(arq.read_text(encoding="utf-8"))]
        except (OSError, ValueError):
            pass
    audio = midia.audio_16k(caminho)
    tons = []
    for s in segmentos:
        a, b = int(s["ini"] * SR), int(s["fim"] * SR)
        tons.append(_f0(audio[a:b]) if b - a > SR * 0.3 else None)
    validos = [t for t in tons if t]
    res = []
    if len(validos) >= 3:
        base = float(np.median(validos))
        for s, t in zip(segmentos, tons):
            if t and t > base * 1.45:
                res.append((float(s["ini"]), float(s["fim"])))
    config.CACHE.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(res), encoding="utf-8")
    return res
