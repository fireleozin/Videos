"""Quem está falando, sem IA e sem programas pesados: o tom da voz (frequência fundamental) de cada frase.

A voz principal do vídeo (o criador) é a mais comum; frases com a voz bem mais aguda que ela (quase sempre uma
mulher) viram "outra voz" e a legenda fica rosa. Homem com homem não dá para separar só pelo tom: fica para a
correção manual. O tom de cada frase fica guardado em cache (por arquivo); a decisão (comparar com a voz principal)
é refeita na hora, porque a referência pode ser a do lote inteiro (`referencia_do_lote`).

Memória: o áudio é lido em janelas de até JANELA segundos (só os trechos com fala), nunca o vídeo inteiro.
"""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from . import config, midia

SR = 16000
LIMIAR = 1.45          # "outra voz" = tom pelo menos 45% acima da voz principal...
TOM_MIN = 165.0        # ... e acima de 165 Hz (Hz de verdade: é o que _f0 devolve). Homem gritando fica abaixo disso
JANELA = 120.0         # s de áudio lidos de cada vez (120 s = ~7,7 MB em float32)
VAO_MAX = 20.0         # s de silêncio entre frases que ainda cabe na mesma janela (mais que isso: janela nova)
_QUADRO, _PASSO = int(0.04 * SR), int(0.01 * SR)
_JAN_HANN = np.hanning(_QUADRO)


def _ac_janela() -> np.ndarray:
    """Autocorrelação da própria janela de Hann (método de Boersma): dividir por ela tira o viés que
    favorece atrasos curtos e fazia a voz do Danilo (~160 Hz) ser lida na oitava de cima (~330 Hz)."""
    esp = np.fft.rfft(_JAN_HANN, n=2 * _QUADRO)
    ac = np.fft.irfft(esp * np.conj(esp), n=2 * _QUADRO)
    return np.maximum(ac / ac[0], 1e-3)


_AC_JANELA = _ac_janela()


def _f0(x: np.ndarray) -> float | None:
    """Mediana do tom (Hz) de um pedaço de áudio, por autocorrelação (quadros de 40 ms, passo de 10 ms).
    Mesma conta do np.correlate quadro a quadro, só que feita por FFT em todos os quadros de uma vez."""
    f, h = _QUADRO, _PASSO
    if len(x) <= f:
        return None
    n = (len(x) - f - 1) // h + 1                    # mesmos quadros de range(0, len(x) - f, h)
    lo, hi = SR // 420, SR // 70
    out = []
    for c in range(0, n, 500):                       # 500 quadros (5 s) por vez: memória limitada
        idx = np.arange(f)[None, :] + h * np.arange(c, min(n, c + 500))[:, None]
        q = x[idx].astype(np.float64) * _JAN_HANN
        q -= q.mean(axis=1, keepdims=True)
        q = q[np.sqrt(np.mean(q ** 2, axis=1)) >= 0.01]  # quadros quase mudos ficam de fora
        if not len(q):
            continue
        esp = np.fft.rfft(q, n=2 * f, axis=1)
        ac = np.fft.irfft(esp * np.conj(esp), n=2 * f, axis=1)[:, :hi + 1] / _AC_JANELA[:hi + 1]
        # só vale pico de verdade (maior que os vizinhos): ruído/vento faz a autocorrelação só cair
        # e o máximo ficaria colado na borda (SR/lo = 421 Hz), pintando o motorista de rosa
        meio = ac[:, lo:hi]
        pico = (meio > ac[:, lo - 1:hi - 1]) & (meio >= ac[:, lo + 1:hi + 1])
        val = np.where(pico, meio, -np.inf)
        maior = val.max(axis=1, keepdims=True)
        # custo de oitava (Boersma): entre os picos quase tão altos quanto o maior (>= 90%), fica o de
        # MENOR atraso; o argmax puro escolhia múltiplos do período e lia 350 Hz como 175 Hz
        k = lo + np.argmax(val >= 0.9 * maior, axis=1)
        a0 = ac[:, 0]
        linhas = np.arange(len(ac))
        ak = ac[linhas, k]
        bom = (a0 > 0) & pico.any(axis=1) & (ak > 0.5 * a0)
        y0, ym, yp = ak, ac[linhas, k - 1], ac[linhas, k + 1]
        den = ym - 2 * y0 + yp
        frac = np.where(den < 0, 0.5 * (ym - yp) / np.where(den < 0, den, -1.0), 0.0)   # pico por parábola
        out.append(SR / (k + np.clip(frac, -0.5, 0.5))[bom])
    out = np.concatenate(out) if out else np.array([])
    return float(np.median(out)) if len(out) > 5 else None


def _janelas(segmentos: list) -> list:
    """Agrupa as frases (com mais de 0,3 s) em janelas de leitura: [(ini, fim, [índices])]."""
    ordem = sorted((i for i, s in enumerate(segmentos) if float(s["fim"]) - float(s["ini"]) > 0.3),
                   key=lambda i: float(segmentos[i]["ini"]))
    blocos = []
    for i in ordem:
        a, b = max(0.0, float(segmentos[i]["ini"])), float(segmentos[i]["fim"])
        if blocos:
            ini, fim, ids = blocos[-1]
            if b - ini <= JANELA and a - fim <= VAO_MAX:
                blocos[-1] = (ini, max(fim, b), ids + [i])
                continue
        blocos.append((a, min(b, a + JANELA), [i]))      # frase maior que a janela: lê só o começo dela
    return blocos


def _chave(caminho: str, segmentos: list) -> str:
    st = os.stat(caminho)
    tempos = ";".join(f"{float(s['ini']):.2f}-{float(s['fim']):.2f}" for s in segmentos)   # muda se a transcrição mudar
    marca = hashlib.sha1(tempos.encode()).hexdigest()[:12]
    return hashlib.sha1(f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|{len(segmentos)}|{marca}|vozes5"
                        .encode()).hexdigest()[:16]


def tons(caminho: str, segmentos: list) -> list:
    """Tom (Hz) de cada frase, na ordem de `segmentos` (None quando não deu para medir). Com cache."""
    if not segmentos:
        return []
    arq = config.CACHE / f"vozes_{_chave(caminho, segmentos)}.json"
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("tons"), list) and len(d["tons"]) == len(segmentos):
            return [float(t) if t else None for t in d["tons"]]
    except (OSError, ValueError, TypeError):
        pass
    res: list = [None] * len(segmentos)
    for ini, fim, ids in _janelas(segmentos):
        audio = midia.audio_16k(caminho, inicio=ini, duracao=max(fim - ini, 0.05))
        for i in ids:
            a = int((float(segmentos[i]["ini"]) - ini) * SR)
            b = int((float(segmentos[i]["fim"]) - ini) * SR)
            a, b = max(0, a), min(len(audio), b)
            res[i] = _f0(audio[a:b]) if b - a > SR * 0.3 else None
        del audio
    try:
        config.gravar_atomico(arq, json.dumps({"tons": [round(t, 1) if t else None for t in res]}))
    except OSError:
        pass                                          # sem cache desta vez; o resultado vale igual
    return res


def referencia_do_lote(itens) -> float | None:
    """Tom da voz principal do LOTE: mediana dos tons de todas as frases de todos os vídeos.
    `itens` = [(caminho, segmentos), ...]. Num vídeo curto em que o passageiro fala mais que o Danilo, a mediana do
    próprio arquivo seria a voz do passageiro; a do lote inteiro não. None se não houver frases suficientes."""
    todos = []
    for caminho, segmentos in itens or []:
        try:
            todos += [t for t in tons(caminho, segmentos or []) if t]
        except Exception:  # noqa: BLE001  (um vídeo com problema não derruba a referência dos outros)
            continue
    return float(np.median(todos)) if len(todos) >= 3 else None


def outras_vozes(caminho: str, segmentos: list, f0_ref: float | None = None) -> list:
    """[(ini, fim)] (tempo do vídeo original) das frases ditas por uma voz bem mais aguda que a principal.
    `f0_ref` (Hz): tom da voz principal a usar (ex.: `referencia_do_lote`); sem ele, usa a mediana deste arquivo."""
    if not segmentos:
        return []
    ts = tons(caminho, segmentos)
    if f0_ref:
        base = float(f0_ref)
    else:
        validos = [t for t in ts if t]
        if len(validos) < 3:
            return []
        base = float(np.median(validos))
    limite = max(base * LIMIAR, TOM_MIN)
    return [(float(s["ini"]), float(s["fim"])) for s, t in zip(segmentos, ts) if t and t > limite]
