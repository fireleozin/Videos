"""Corte automático de pausas (jump cuts), sem cortar risadas e reações.

A transcrição não registra risada como palavra; por isso, antes de cortar um silêncio,
olhamos o volume do áudio naquele intervalo: se estiver alto como fala, é reação e fica.
"""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from . import config, midia

PASSO = 0.05   # resolução do envelope de volume (s)


def energia(caminho: str) -> np.ndarray:
    """Volume em dB a cada 50 ms (com cache)."""
    st = os.stat(caminho)
    chave = hashlib.sha1(f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|en".encode()).hexdigest()[:16]
    arq = config.CACHE / f"{chave}_energia.json"
    if arq.exists():
        return np.array(json.loads(arq.read_text()), dtype=np.float32)
    audio = midia.audio_16k(caminho)
    n = int(16000 * PASSO)
    k = len(audio) // n
    if k == 0:
        return np.zeros(0, np.float32)
    rms = np.sqrt(np.mean(audio[: k * n].reshape(k, n) ** 2, axis=1) + 1e-10)
    db = np.round(20 * np.log10(rms), 1)
    config.CACHE.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(db.tolist()))
    return db.astype(np.float32)


def intervalos(a: float, b: float, palavras: list, db: np.ndarray | None,
               max_pausa: float = 0.7, folga: float = 0.15) -> list:
    """Intervalos [(ini, fim)] (tempo do vídeo original) dentro de [a, b], sem as pausas mortas."""
    ws = [w for w in palavras if a <= w[0] < b]
    if len(ws) < 3:                     # cena sem fala (estrada): mantém inteira
        return [(a, b)]
    nivel_fala = None
    if db is not None and len(db):
        idx = [int(w[0] / PASSO) for w in ws if int(w[0] / PASSO) < len(db)]
        if idx:
            nivel_fala = float(np.median(db[idx]))

    def gap_tem_reacao(g0, g1):
        if nivel_fala is None:
            return False
        trecho = db[int(g0 / PASSO): max(int(g1 / PASSO), int(g0 / PASSO) + 1)]
        # som alto e sustentado no "silêncio" = risada, grito, reação
        return len(trecho) and float(np.percentile(trecho, 70)) >= nivel_fala - 7

    out = []
    # começo: só corta o silêncio antes da primeira palavra se não houver reação nele
    g0 = ws[0][0] - folga - 0.1
    ini = a if (g0 - a <= max_pausa or gap_tem_reacao(a, g0)) else max(a, g0)
    for w_prev, w in zip(ws, ws[1:]):
        g0, g1 = w_prev[1], w[0]
        if g1 - g0 > max_pausa and not gap_tem_reacao(g0, g1):
            out.append((ini, min(b, g0 + folga)))
            ini = max(a, g1 - folga)
    # fim: a risada/reação depois da última fala fica
    g1 = ws[-1][1] + folga + 0.15
    fim = b if (b - g1 <= max_pausa or gap_tem_reacao(g1, b)) else min(b, g1)
    out.append((ini, fim))
    return [(x, y) for x, y in out if y - x >= 0.25] or [(a, b)]


def duracao_sem_pausas(trechos: list, videos: dict, transcricoes: dict, max_pausa: float) -> float:
    """Duração estimada depois de tirar as pausas. videos: id -> caminho."""
    total = 0.0
    for t in trechos:
        vid = t["video"]
        tr = transcricoes.get(vid)
        if not tr or vid not in videos:
            total += t["fim"] - t["inicio"]
            continue
        try:
            db = energia(videos[vid])
        except Exception:
            db = None
        total += sum(y - x for x, y in intervalos(float(t["inicio"]), float(t["fim"]), tr["palavras"], db, max_pausa))
    return round(total, 1)


def reacoes(palavras: list, db: np.ndarray | None, min_dur: float = 0.8) -> list:
    """Trechos com som alto sem fala transcrita (risada, grito, buzina...): [(ini, fim)]."""
    if db is None or not len(db) or len(palavras) < 5:
        return []
    idx = [int(w[0] / PASSO) for w in palavras if int(w[0] / PASSO) < len(db)]
    nivel = float(np.median(db[idx])) if idx else float(np.median(db))
    fala = np.zeros(len(db), bool)
    for w in palavras:
        fala[int(w[0] / PASSO): int(w[1] / PASSO) + 1] = True
    alto = (db >= nivel - 6) & ~fala
    out, ini = [], None
    for i, v in enumerate(np.append(alto, False)):
        if v and ini is None:
            ini = i
        elif not v and ini is not None:
            if (i - ini) * PASSO >= min_dur:
                out.append((round(ini * PASSO, 1), round(i * PASSO, 1)))
            ini = None
    return out


def mapear(t: float, ints: list) -> float | None:
    """Tempo original -> tempo depois de tirar as pausas (relativo ao início do trecho)."""
    acc = 0.0
    for x, y in ints:
        if x <= t < y:
            return acc + (t - x)
        acc += y - x
    return None


def expr_select(ints: list, a: float) -> str:
    """Expressão para select/aselect com tempos relativos ao início do trecho."""
    return "+".join(f"between(t,{x - a:.3f},{y - a:.3f})" for x, y in ints)
