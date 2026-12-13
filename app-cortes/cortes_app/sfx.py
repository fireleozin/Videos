"""Efeitos sonoros gerados por código (nossos: sem licença de terceiros).

Os WAVs ficam em <app>/sfx e vão junto com o app; se faltarem, são gerados de novo aqui (sempre iguais: semente fixa).
  pop.wav     - estalo curto, junto com o emoji
  ding.wav    - sininho, junto com o pop-up de dinheiro
  whoosh.wav  - "vuuush" da transição chicote (atravessa da esquerda para a direita)
"""
import wave
from pathlib import Path

import numpy as np

from . import config

SR = 48000
NOMES = ("pop", "ding", "whoosh")


def _salvar(caminho: Path, x: np.ndarray) -> None:
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        x = x[:, None]
    x = x / max(float(np.abs(x).max()), 1e-9) * 0.89          # pico em -1 dBFS
    tmp = caminho.with_name(caminho.name + ".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    tmp.replace(caminho)


def _pop(d=0.09):
    t = np.arange(int(d * SR)) / SR
    f = 900 * np.exp(-t * 35) + 180                           # cai de ~1 kHz para 180 Hz: "plop"
    fase = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(fase) * np.exp(-t * 45) * np.minimum(t * 2000, 1)


def _ding(d=1.1):
    t = np.arange(int(d * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, a, k in
            ((1760, 1.0, 4), (2640, 0.5, 6), (3520, 0.35, 9), (5280, 0.15, 14)))
    return x * np.minimum(t * 3000, 1)


def _whoosh(d=0.45, f0=250, f1=4000):
    rng = np.random.default_rng(7)
    n, hop, win = int(d * SR), 256, 1024
    ruido = rng.standard_normal(n + win)
    out = np.zeros(n + win)
    freqs = np.fft.rfftfreq(win, 1 / SR)
    janela = np.hanning(win)
    for i in range(0, n, hop):
        p = i / n
        fc = f0 * (f1 / f0) ** p                               # o ruído "sobe" de grave para agudo
        spec = np.fft.rfft(ruido[i:i + win] * janela)
        spec *= np.exp(-0.5 * (np.log(freqs + 1) - np.log(fc)) ** 2 / 0.35 ** 2)
        out[i:i + win] += np.fft.irfft(spec) * janela * np.sin(np.pi * p) ** 1.5
    x = out[:n]
    pan = np.linspace(-0.8, 0.8, n)
    return np.stack([x * (1 - pan) / 2, x * (1 + pan) / 2], 1)


_GERADORES = {"pop": _pop, "ding": _ding, "whoosh": _whoosh}


def caminho(nome: str) -> Path | None:
    """Arquivo do efeito (gera se estiver faltando). None se não der para gerar (ex.: pasta sem permissão)."""
    arq = config.SFX / f"{nome}.wav"
    if arq.is_file() and arq.stat().st_size > 1000:
        return arq
    try:
        config.SFX.mkdir(parents=True, exist_ok=True)
        _salvar(arq, _GERADORES[nome]())
        return arq
    except (OSError, KeyError):
        return None


def garantir() -> None:
    for n in NOMES:
        caminho(n)


if __name__ == "__main__":
    garantir()
    print(sorted(p.name for p in config.SFX.glob("*.wav")))
