"""Corte automático de pausas (jump cuts), sem cortar risadas e reações.

A transcrição não registra risada como palavra; por isso, antes de cortar um silêncio,
olhamos o volume do áudio naquele intervalo: se estiver alto como fala, é reação e fica.
"""
import hashlib
import json
import os
import re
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
        try:      # cache quebrado (PC desligou no meio da gravação): recalcula
            return np.array(json.loads(arq.read_text(encoding="utf-8")), dtype=np.float32)
        except (OSError, ValueError, TypeError):
            pass
    audio = midia.audio_16k(caminho)
    n = int(16000 * PASSO)
    k = len(audio) // n
    if k == 0:
        return np.zeros(0, np.float32)
    rms = np.sqrt(np.mean(audio[: k * n].reshape(k, n) ** 2, axis=1) + 1e-10)
    db = np.round(20 * np.log10(rms), 1)
    try:
        config.gravar_atomico(arq, json.dumps(db.tolist()))
    except OSError:
        pass                           # sem cache desta vez; o resultado vale igual
    return db.astype(np.float32)


def fala_vad(caminho: str, so_cache: bool = False) -> list:
    """Trechos com voz humana [(ini, fim)] no arquivo todo, pelo Silero VAD (separa fala de motor/rua). Com cache.
    Vazio se o VAD não estiver disponível."""
    st = os.stat(caminho)
    chave = hashlib.sha1(f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|vad2".encode()).hexdigest()[:16]
    arq = config.CACHE / f"{chave}_vad.json"
    if arq.exists():
        try:
            return [tuple(x) for x in json.loads(arq.read_text(encoding="utf-8"))]
        except (OSError, ValueError, TypeError):
            pass                       # cache quebrado: recalcula
    if so_cache:
        return []
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        audio = midia.audio_16k(caminho)
        ts = get_speech_timestamps(audio, VadOptions(threshold=0.35, min_silence_duration_ms=250, speech_pad_ms=80,
                                                     min_speech_duration_ms=150))
        res = [(round(t["start"] / 16000, 2), round(t["end"] / 16000, 2)) for t in ts]
    except Exception:
        return []
    try:
        config.gravar_atomico(arq, json.dumps(res))
    except OSError:
        pass
    return res


def _fim_real(w) -> float:
    """O Whisper às vezes 'estica' uma palavra por cima do silêncio seguinte (ex.: 'hoje' de 46,2 a 50,8 s).
    Limita a duração da palavra a algo plausível para o tamanho dela."""
    return min(w[1], w[0] + max(0.5, 0.09 * len(str(w[2]))))


def intervalos(a: float, b: float, palavras: list, db: np.ndarray | None,
               max_pausa: float = 0.7, folga: float = 0.15, reacao_max: float = 1.5, vad: list | None = None) -> list:
    """Intervalos [(ini, fim)] (tempo do vídeo original) dentro de [a, b], sem as pausas mortas.
    Um silêncio só fica se tiver reação de verdade (risada, grito): bem acima do ruído do carro e perto do volume
    da fala. Mesmo assim, no máximo `reacao_max` segundos dele ficam."""
    ws = [w for w in palavras if a <= w[0] < b]
    if len(ws) < 3:                     # cena sem fala (estrada): mantém inteira
        return [(a, b)]
    nivel_fala = piso = None
    if db is not None and len(db):
        idx = [int(w[0] / PASSO) for w in ws if int(w[0] / PASSO) < len(db)]
        trecho = db[int(a / PASSO): int(b / PASSO) + 1]
        if idx and len(trecho):
            nivel_fala = float(np.median(db[idx]))
            piso = float(np.percentile(trecho, 10))     # ruído de fundo (motor, rua)

    def tem_reacao(g0, g1):
        if nivel_fala is None:
            return False
        g1 = min(g1, g0 + 3.0)      # a reação vem logo depois da fala: olha só os primeiros 3 s do silêncio
        t = db[int(g0 / PASSO): max(int(g1 / PASSO), int(g0 / PASSO) + 1)]
        return len(t) > 0 and float(np.percentile(t, 70)) >= max(nivel_fala - 3, piso + 12)

    # pedaços com voz: pelo VAD (mais preciso com motor ligado) e, por segurança, o começo de cada palavra
    pedacos_voz = [(max(a, x), min(b, y)) for x, y in (vad or []) if y > a and x < b]
    if pedacos_voz:
        cobertos = [w for w in ws if not any(x - 0.05 <= w[0] <= y for x, y in pedacos_voz)]
        pedacos_voz += [(w[0], min(_fim_real(w), w[0] + 0.4)) for w in cobertos]
    else:
        pedacos_voz = [(w[0], _fim_real(w)) for w in ws]
    # blocos de fala: voz com silêncio curto entre os pedaços
    falas = []
    for ini_w, fim_w in sorted(pedacos_voz):
        if falas and ini_w - falas[-1][1] <= max_pausa:
            falas[-1][1] = max(falas[-1][1], fim_w)
        else:
            falas.append([ini_w, fim_w])
    out = []
    # começo (antes da primeira fala)
    g0, g1 = a, falas[0][0]
    if g1 - g0 > max_pausa and tem_reacao(g0, g1):
        out.append((max(a, g1 - reacao_max), g1))
    elif g1 - g0 > max_pausa:
        out.append((max(a, g1 - folga - 0.1), g1))
    else:
        out.append((a, g1))
    for k, (f0, f1) in enumerate(falas):
        fim_fala = min(b, f1 + folga)
        out.append((max(a, f0 - folga), fim_fala))
        prox = falas[k + 1][0] if k + 1 < len(falas) else b
        if tem_reacao(f1, prox):           # risada depois da fala: fica (no máximo reacao_max s)
            out.append((fim_fala, min(prox, f1 + reacao_max, b)))
    # junta pedaços colados
    res = []
    for x, y in sorted(out):
        x, y = max(a, x), min(b, y)
        if y - x < 0.05:
            continue
        if res and x <= res[-1][1] + 0.05:
            res[-1] = (res[-1][0], max(res[-1][1], y))
        else:
            res.append((x, y))
    # o fim do corte: depois da última fala, só fica se for reação (já incluída acima) ou se for curtinho
    if b - falas[-1][1] <= max_pausa and res:
        res[-1] = (res[-1][0], b)
    return [(x, y) for x, y in res if y - x >= 0.25] or [(a, b)]


def duracao_sem_pausas(trechos: list, videos: dict, transcricoes: dict, max_pausa: float,
                       rapido: bool = False) -> float:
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
        total += sum(y - x for x, y in intervalos(float(t["inicio"]), float(t["fim"]), tr["palavras"], db, max_pausa,
                                                  vad=fala_vad(videos[vid], so_cache=rapido)))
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
    piso = float(np.percentile(db, 10))
    # risada/grito: quase tão alto quanto a fala e bem acima do ruído do carro; bomba de combustível e motor
    # (som constante e longo) não contam
    alto = (db >= max(nivel - 2, piso + 12)) & ~fala
    out, ini = [], None
    for i, v in enumerate(np.append(alto, False)):
        if v and ini is None:
            ini = i
        elif not v and ini is not None:
            if min_dur <= (i - ini) * PASSO <= 4.0:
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


def eventos_som(palavras: list, db: np.ndarray | None, reacoes: list | None = None) -> dict:
    """Risada e grito sem IA (sinal leve, não um classificador): {"t": [s], "risada": [0-1], "grito": [0-1]}.
    - risada: trecho de som alto sem fala (`reacoes`) cujo volume "pulsa" de 3 a 7 vezes por segundo (o "ha-ha-ha")
      e fica perto do volume da fala; ou "kkk"/"haha"/"rsrs" escrito na transcrição;
    - grito: 0,25 s ou mais pelo menos 5,5 dB acima da fala típica do próprio arquivo (com ou sem palavra; o áudio
      da GoPro é muito comprimido e um grito fica só uns 5 a 7 dB acima da fala).
    Os valores são relativos ao próprio arquivo (microfone e ruído mudam de vídeo para vídeo)."""
    out = {"t": [], "risada": [], "grito": []}
    if db is None or not len(db):
        return out
    idx = [int(w[0] / PASSO) for w in palavras or [] if int(w[0] / PASSO) < len(db)]
    nivel = float(np.median(db[idx])) if idx else float(np.median(db))

    def add(t, ris, gri):
        out["t"].append(round(float(t), 2))
        out["risada"].append(round(float(ris), 2))
        out["grito"].append(round(float(gri), 2))

    for a, b in reacoes or []:
        env = db[int(a / PASSO): int(b / PASSO) + 1].astype(np.float64)
        if len(env) < 12:
            continue
        x = (env - env.mean()) * np.hanning(len(env))
        esp = np.abs(np.fft.rfft(x)) ** 2
        freq = np.fft.rfftfreq(len(x), PASSO)
        total = float(esp[1:].sum()) or 1e-9
        ritmo = float(esp[(freq >= 3) & (freq <= 7)].sum()) / total
        alto = float(np.clip((np.percentile(env, 90) - nivel + 4) / 8, 0, 1))
        ris = float(np.clip((ritmo - 0.22) / 0.35, 0, 1)) * (0.5 + 0.5 * alto)
        if ris >= 0.15:
            add((a + b) / 2, ris, 0.0)
    for w in palavras or []:
        if re.search(r"^(k{3,}|(ha){2,}|(he){2,}|rs{2,})", str(w[2]).lower()):
            add(w[0], 0.6, 0.0)
    acima = db >= nivel + 5.5
    ini = None
    for i, v in enumerate(np.append(acima, False)):
        if v and ini is None:
            ini = i
        elif not v and ini is not None:
            if (i - ini) * PASSO >= 0.25:
                pico = float(db[ini:i].max())
                add((ini + i) / 2 * PASSO, 0.0, float(np.clip((pico - nivel - 5.5) / 5 + 0.4, 0, 1)))
            ini = None
    ordem = np.argsort(out["t"])
    return {k: [out[k][i] for i in ordem] for k in out}
