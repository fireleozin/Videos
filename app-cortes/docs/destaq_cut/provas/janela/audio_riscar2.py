"""Mais jeitos de emendar o som: microfade curto no ponto quieto (cabe no motor de hoje sem mudar o grafo)."""
import json
import numpy as np
import base
from audio_util import *
FPS = 30
def fade(a, b, ms):
    ia, ib = int(round(a * SR)), int(round(b * SR)); v = SR * 2
    e, d = X[max(ia - v, 0):ia].copy(), X[ib:ib + v].copy()
    n = max(int(ms / 1000 * SR), 1)
    e[-n:] *= np.linspace(1, 0, n); d[:n] *= np.linspace(0, 1, n)
    return np.concatenate([e, d]), len(e)
cand = [i for i in range(2, len(P) - 2) if 0.15 <= P[i][1] - P[i][0] <= 1.0]
res = {}
for ms in (1, 2, 4, 8):
    l = []
    for i in cand:
        a, b = P[i][0], P[i][1]
        ma = min(0.10, (P[i - 1][1] - P[i - 1][0]) / 2); mb = min(0.10, (P[i + 1][1] - P[i + 1][0]) / 2)
        qa = ponto_quieto(a, max(ma, min(a - P[i - 1][1], 0.3)), 0.06)
        qb = ponto_quieto(b, 0.06, max(mb, min(P[i + 1][0] - b, 0.3)))
        n = max(round((qb - qa) * FPS), 1); s = n / FPS - (qb - qa)
        y, k = fade(qa - s / 2, qb + s / 2, ms)
        l.append(medir(y, k))
    l = np.array(l)
    res[f"quieto_fade{ms}"] = {"estalo": [round(float(np.median(l[:, 0])), 1), round(float(np.percentile(l[:, 0], 90)), 1), int((l[:, 0] > 0).sum())],
                              "buraco": [round(float(np.median(l[:, 1])), 1), round(float(np.percentile(l[:, 1], 10)), 1)]}
print(json.dumps(res, ensure_ascii=False, indent=0))
base.guardar("audio_riscar2", res)
