"""Acelerar uma pausa: 4 receitas de som para o mesmo encurtamento (imagem 4x), com pausas reais (só local)."""
import json, subprocess, wave
import numpy as np
import base
from audio_util import X, SR, db, rms, medir

PAUSAS = [(3.98, 6.22), (8.76, 10.5), (11.78, 13.26), (22.44, 23.98), (29.02, 30.52), (31.88, 33.48), (42.82, 44.30)]
FPS, VEZES = 30, 4
MARGEM_A, MARGEM_D = 0.15, 0.20            # fim e começo das falas em volta ficam em velocidade normal


def ff(y, af):
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", af,
                        "-f", "f32le", "-"], input=y.astype(np.float32).tobytes(), capture_output=True)
    return np.frombuffer(r.stdout, np.float32).astype(np.float64)


def terco(z):
    """Espectro em 24 faixas (dB) do trecho inteiro."""
    n = 2048
    if len(z) < n:
        z = np.pad(z, (0, n - len(z)))
    q = np.mean([np.abs(np.fft.rfft(z[k:k + n] * np.hanning(n))) ** 2 for k in range(0, len(z) - n + 1, n // 2)], axis=0)
    b = np.unique(np.geomspace(3, n // 2, 25).astype(int))
    return 10 * np.log10(np.array([q[x:y].mean() for x, y in zip(b[:-1], b[1:])]) + 1e-14)


def oscila(z, n=int(0.01 * SR)):
    """Tremor do nível (desvio dos RMS de 10 ms, em dB): fundo natural é estável, atempo borbulha."""
    v = [db(rms(z[k:k + n])) for k in range(0, len(z) - n, n)]
    return float(np.std(v)) if len(v) > 2 else 0.0


res = {k: [] for k in ("atempo4", "atempo2x2", "fundo_fusao40", "fundo_fade8", "mudo")}
nat = []
for a0, b0 in PAUSAS:
    a = np.ceil((a0 + MARGEM_A) * FPS) / FPS
    b = np.floor((b0 - MARGEM_D) * FPS) / FPS
    q = max(round((b - a) / VEZES * FPS), 2)                  # quadros que sobram
    d = q / FPS
    ia, ib = int(round(a * SR)), int(round(b * SR))
    p, n = X[ia:ib], int(round(d * SR))
    v = SR
    esq, dir_ = X[ia - v:ia], X[ib:ib + v]
    nat.append((oscila(p),))
    jeitos = {"atempo4": ff(p, f"atempo={(b - a) / d:.6f}"), "atempo2x2": ff(p, f"atempo={((b - a) / d) ** .5:.6f},atempo={((b - a) / d) ** .5:.6f}")}
    m = n // 2
    h = min(int(0.020 * SR), m - 1)                           # som de fundo do próprio lugar: começo + fim da pausa, com fusão
    t = np.linspace(0, np.pi / 2, 2 * h)
    c, f = X[ia:ia + m + h].copy(), X[ib - (n - m) - h:ib].copy()
    c[-2 * h:] *= np.cos(t); f[:2 * h] *= np.sin(t)
    jeitos["fundo_fusao40"] = np.concatenate([c[:-2 * h], c[-2 * h:] + f[:2 * h], f[2 * h:]])
    c, f = X[ia:ia + m].copy(), X[ib - (n - m):ib].copy()
    k = int(0.008 * SR)
    c[-k:] *= np.linspace(1, 0, k); f[:k] *= np.linspace(0, 1, k)
    jeitos["fundo_fade8"] = np.concatenate([c, f])
    jeitos["mudo"] = np.zeros(n)
    for nome, z in jeitos.items():
        z = z[:n] if len(z) >= n else np.pad(z, (0, n - len(z)))
        y = np.concatenate([esq, z, dir_])
        emendas = [medir(y, len(esq)), medir(y, len(esq) + n)] + ([medir(y, len(esq) + m)] if nome.startswith("fundo") else [])
        res[nome].append((max(e[0] for e in emendas), min(e[1] for e in emendas),
                          float(np.sqrt(np.mean((terco(z) - terco(p)) ** 2))) if nome != "mudo" else 99, oscila(z), d))
out = {"pausas": len(PAUSAS), "tremor_natural_dB": round(float(np.median([x[0] for x in nat])), 1)}
for k, v in res.items():
    v = np.array(v)
    out[k] = {"pior_estalo_dB": round(float(v[:, 0].max()), 1), "pior_buraco_dB": round(float(v[:, 1].min()), 1),
              "buraco_mediana_dB": round(float(np.median(v[:, 1])), 1),
              "diferença_do_timbre_dB": round(float(np.median(v[:, 2])), 1), "tremor_dB": round(float(np.median(v[:, 3])), 1)}
print(json.dumps(out, ensure_ascii=False, indent=1))
base.guardar("audio_pausa", out)
