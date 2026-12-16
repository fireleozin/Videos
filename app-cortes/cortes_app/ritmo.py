"""Batida da música (BPM e tempo de cada batida), sem bibliotecas pesadas: só numpy.

Como funciona (o mesmo caminho do librosa, em versão enxuta):
1. o FFmpeg decodifica a faixa em mono 11 025 Hz;
2. envelope de ataques: fluxo espectral (quanto o espectro "sobe" de um quadro para o outro, em escala log);
3. andamento: autocorrelação do envelope entre 50 e 210 BPM, com preferência suave perto de 120 BPM
   (resolve a dúvida entre o dobro e a metade);
4. batidas: programação dinâmica de Ellis (2007), que escolhe ataques fortes espaçados ~1 período;
5. o BPM final sai da regressão linear das batidas (bem mais preciso que o pico da autocorrelação).

O resultado fica em cache por faixa (caminho + tamanho + data), em dados/cache/ritmo/.
O render usa `grade_do_render` (tempos das batidas no vídeo final, com a música em loop desde o começo) e as
funções `na_batida`, `encaixar_fim_cena`, `encaixar_enfases` e `encaixar_popups` (opção "Cortar no ritmo").
"""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from . import config, midia

SR = 11025
N_FFT = 1024
HOP = 128
N_BANDAS = 48                 # faixas em escala mel: o bumbo (grave) pesa tanto quanto o chimbal (agudo)                     # 11,6 ms por quadro
QUADRO = HOP / SR
ATRASO = 0.030                # o pico do fluxo vem ~30 ms antes do ataque (janela de Hann); medido no click track
BPM_MIN, BPM_MAX = 50.0, 210.0
BPM_PREFERIDO = 120.0
MAX_ANALISE = 12 * 60.0       # analisa no máximo 12 min da faixa
JANELA = 0.12                 # "perto da batida": ±120 ms
VERSAO_CACHE = 1


# ---------------------------------------------------------------- decodificar e envelope
def _bandas() -> tuple:
    """Início (bin da FFT) e largura de cada faixa mel entre 30 Hz e 5 kHz (faixas de pelo menos 1 bin)."""
    freqs = np.fft.rfftfreq(N_FFT, 1.0 / SR)
    mel = lambda f: 2595.0 * np.log10(1.0 + f / 700.0)   # noqa: E731
    bordas = 700.0 * (10 ** (np.linspace(mel(30.0), mel(5000.0), N_BANDAS + 1) / 2595.0) - 1.0)
    ini = sorted(set(int(np.searchsorted(freqs, f)) for f in bordas[:-1]))
    fim = int(np.searchsorted(freqs, bordas[-1]))
    ini = [i for i in ini if i < fim]
    larg = np.diff(ini + [fim]).astype(np.float32)
    return np.array(ini), larg[None, :]


def _decodificar(arquivo: str, limite: float = MAX_ANALISE) -> np.ndarray:
    r = midia.rodar([midia.FFMPEG, "-v", "error", "-nostdin", "-t", f"{limite:.0f}", "-i", str(arquivo), "-vn",
                     "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], timeout=240)
    x = np.frombuffer(r.stdout or b"", dtype="<i2").astype(np.float32) / 32768.0
    return x


def envelope(x: np.ndarray) -> np.ndarray:
    """Envelope de ataques (1 valor por quadro de 11,6 ms; quadro k centrado em k*HOP/SR)."""
    if len(x) < N_FFT * 4:
        return np.zeros(0, dtype=np.float32)
    x = np.concatenate([np.zeros(N_FFT // 2, np.float32), x, np.zeros(N_FFT // 2, np.float32)])
    n = 1 + (len(x) - N_FFT) // HOP
    jan = np.hanning(N_FFT).astype(np.float32)
    inicios, larguras = _bandas()
    saida = np.zeros(n, dtype=np.float32)
    anterior = None
    bloco = 4096
    for i0 in range(0, n, bloco):          # em blocos: 12 min de música não estouram a memória
        i1 = min(n, i0 + bloco)
        idx = (np.arange(i0, i1) * HOP)[:, None] + np.arange(N_FFT)[None, :]
        mag = np.abs(np.fft.rfft(x[idx] * jan, axis=1)).astype(np.float32)
        s = np.log1p(100.0 * np.add.reduceat(mag, inicios, axis=1) / larguras)
        if anterior is None:
            dif = np.vstack([np.zeros((1, s.shape[1]), np.float32), np.diff(s, axis=0)])
        else:
            dif = np.diff(np.vstack([anterior[None, :], s]), axis=0)
        saida[i0:i1] = np.maximum(dif, 0.0).sum(axis=1)
        anterior = s[-1]
    # tira a "subida lenta" (crescendo) e deixa só os ataques
    k = max(int(0.4 / QUADRO), 1)
    media = np.convolve(saida, np.ones(k, np.float32) / k, mode="same")
    env = np.maximum(saida - media, 0.0)
    dp = float(env.std()) or 1.0
    return env / dp


# ---------------------------------------------------------------- andamento
def _autocorr(env: np.ndarray) -> np.ndarray:
    n = len(env)
    m = 1 << int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(env - env.mean(), m)
    ac = np.fft.irfft(f * np.conj(f), m)[:n]
    return ac / (ac[0] if ac[0] > 0 else 1.0)


def andamento(env: np.ndarray) -> tuple:
    """(bpm aproximado, confiança 0-1). Confiança baixa = música sem batida clara (ambiente, piano livre)."""
    if len(env) < int(8 / QUADRO):
        return 0.0, 0.0
    # suaviza (~±35 ms) antes: ataque estreito + período fora da grade de quadros derrubaria o pico certo
    ac = _autocorr(np.convolve(env, np.hanning(7), mode="same"))
    l_min = int(np.floor(60.0 / BPM_MAX / QUADRO))
    l_max = min(int(np.ceil(60.0 / BPM_MIN / QUADRO)), len(ac) - 2)
    lags = np.arange(l_min, l_max + 1)
    bpms = 60.0 / (lags * QUADRO)
    peso = np.exp(-0.5 * (np.log2(bpms / BPM_PREFERIDO) / 0.9) ** 2)
    # o pico do período reforçado pelos múltiplos (2x e 3x o período): batida regular de verdade
    reforco = ac[lags].copy()
    for mult in (2, 3):
        ok = lags * mult < len(ac)
        reforco[ok] += 0.5 * ac[lags[ok] * mult]
    pont = reforco * peso
    j = int(np.argmax(pont))
    lag = float(lags[j])
    if 0 < j < len(lags) - 1:              # interpolação parabólica: período fora da grade de quadros
        a, b, c = pont[j - 1], pont[j], pont[j + 1]
        den = a - 2 * b + c
        if den < 0:
            lag += 0.5 * (a - c) / den
    conf = float(np.clip(ac[int(round(lag))] / 0.35, 0.0, 1.0))
    return 60.0 / (lag * QUADRO), conf


def _batidas_dp(env: np.ndarray, periodo: float, rigidez: float = 100.0) -> list:
    """Programação dinâmica de Ellis: batidas nos ataques fortes, espaçadas ~1 período (em quadros)."""
    n = len(env)
    if n == 0 or periodo <= 1:
        return []
    # ataques suavizados por uma janela do tamanho de ~1/4 de período (perdoa ataques um pouco fora do lugar)
    k = max(int(periodo / 8), 1)
    loc = np.convolve(env, np.hanning(2 * k + 1), mode="same")
    p = periodo
    off = np.arange(-int(round(2 * p)), -int(round(p / 2)) + 1)
    custo = -rigidez * np.log(-off / p) ** 2
    score = loc.astype(np.float64).copy()
    origem = -np.ones(n, dtype=np.int64)
    for t in range(n):
        idx = t + off
        ok = idx >= 0
        if not ok.any():
            continue
        cand = score[idx[ok]] + custo[ok]
        j = int(np.argmax(cand))
        if cand[j] > 0:
            score[t] = loc[t] + cand[j]
            origem[t] = idx[ok][j]
    # última batida: o melhor score no último período (score acima da mediana dos picos)
    fim = n - 1
    ini = max(0, int(n - 1.5 * p))
    t = ini + int(np.argmax(score[ini:fim + 1]))
    out = []
    while t >= 0:
        out.append(t)
        t = int(origem[t])
    out.reverse()
    # tira batidas do começo/fim sem ataque nenhum (silêncio da introdução)
    limite = 0.2 * float(np.median(loc[out])) if out else 0.0
    while out and loc[out[0]] < limite:
        out.pop(0)
    while out and loc[out[-1]] < limite:
        out.pop()
    return out


def analisar_sinal(x: np.ndarray) -> dict:
    """{bpm, batidas: [s], confianca, duracao} de um sinal mono em SR Hz."""
    dur = len(x) / SR
    env = envelope(x)
    bpm0, conf = andamento(env)
    if bpm0 <= 0:
        return {"bpm": None, "batidas": [], "confianca": 0.0, "duracao": round(dur, 3)}
    quadros = _batidas_dp(env, 60.0 / bpm0 / QUADRO)
    tempos = np.array(quadros, dtype=np.float64) * QUADRO + ATRASO
    bpm = bpm0
    if len(tempos) >= 8:                   # BPM pela reta que melhor passa pelas batidas
        k = np.arange(len(tempos))
        incl = float(np.polyfit(k, tempos, 1)[0])
        if incl > 0 and abs(60.0 / incl - bpm0) / bpm0 < 0.08:
            bpm = 60.0 / incl
    return {"bpm": round(float(bpm), 2), "batidas": [round(float(t), 3) for t in tempos if 0 <= t <= dur],
            "confianca": round(conf, 2), "duracao": round(dur, 3)}


# ---------------------------------------------------------------- cache por faixa
def _chave(arquivo: str) -> str | None:
    try:
        st = os.stat(arquivo)
    except OSError:
        return None
    base = f"{Path(arquivo).resolve()}|{st.st_size}|{int(st.st_mtime)}|{VERSAO_CACHE}"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def _pasta_cache() -> Path:
    return config.CACHE / "ritmo"


def em_cache(arquivo: str) -> dict | None:
    ch = _chave(arquivo)
    if not ch:
        return None
    arq = _pasta_cache() / f"{ch}.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def analisar(arquivo: str) -> dict:
    """Batidas da faixa (do cache quando já analisada). Erro de leitura -> {bpm: None, batidas: []}."""
    d = em_cache(arquivo)
    if d is not None:
        return d
    try:
        x = _decodificar(arquivo)
        d = analisar_sinal(x)
        try:
            dur_total = midia.info(str(arquivo)).duracao or d["duracao"]
        except Exception:  # noqa: BLE001
            dur_total = d["duracao"]
        d["duracao"] = round(float(max(dur_total, d["duracao"])), 3)
    except Exception as e:  # noqa: BLE001  (faixa estragada: sem ritmo, a música ainda pode tocar)
        return {"bpm": None, "batidas": [], "confianca": 0.0, "duracao": 0.0, "erro": str(e)[-200:]}
    ch = _chave(arquivo)
    if ch:
        pasta = _pasta_cache()
        try:
            pasta.mkdir(parents=True, exist_ok=True)
            tmp = pasta / f"{ch}.parcial"
            tmp.write_text(json.dumps(d), encoding="utf-8")
            os.replace(tmp, pasta / f"{ch}.json")
        except OSError:
            pass
    return d


# ---------------------------------------------------------------- uso no render
def batidas_no_video(info: dict, total: float, som: tuple | None = None) -> list:
    """Tempos das batidas no vídeo final, com a música em laço exatamente como o render monta (efeitos.plano_laco: a
    1ª volta desde o fim do silêncio do começo, as seguintes pulando a introdução e entrando na batida). Na transição
    vale a batida da volta que está entrando. som = efeitos.perfil_som (começo, fim, nível) da faixa."""
    from .efeitos import batidas_para_laco, plano_laco     # noqa: PLC0415
    bat = sorted(float(b) for b in info.get("batidas") or [])
    dur = float(info.get("duracao") or 0)
    if not bat or dur <= 1.0:
        return []
    s0, s1 = (som[0], som[1]) if som else (0.0, dur)
    perfil = som[2] if som and len(som) > 2 else None   # efeitos.perfil_som: a mesma emenda do render
    pl = plano_laco(dur, total + 1, batidas_para_laco(info), s0, s1, perfil)
    meio, out = pl["L"] / 2, []
    for k, v in enumerate(pl["V"]):
        ini = pl["a0"] if k == 0 else pl["o"]
        fim = pl["corte"] if pl["n"] > 1 else s1
        ultima = k == pl["n"] - 1
        for b in bat:
            if b < ini or (k > 0 and b < ini + meio) or b > fim or (not ultima and b >= fim - meio):
                continue
            t = v + (b - ini)
            if t <= total + 1:
                out.append(round(t, 4))
    return out


def grade_do_render(cfg: dict, arquivo_musica: str | None, total_max: float = 3600.0) -> list | None:
    """Batidas (tempo do vídeo final) quando "Cortar no ritmo" está ligado e há música; senão None."""
    if not cfg.get("musica_ritmo") or not arquivo_musica:
        return None
    info = analisar(arquivo_musica)
    if not info.get("bpm") or float(info.get("confianca") or 0) < 0.15:
        return None                        # música sem batida clara: nada muda de lugar
    from .efeitos import perfil_som     # noqa: PLC0415
    grade = batidas_no_video(info, total_max, perfil_som(arquivo_musica))
    return grade or None


def na_batida(t: float, batidas: list, janela: float = JANELA) -> float:
    """A batida mais perto de t, se estiver a até ±120 ms; senão t."""
    if not batidas:
        return t
    arr = np.asarray(batidas)
    i = int(np.searchsorted(arr, t))
    melhor = None
    for j in (i - 1, i):
        if 0 <= j < len(arr) and (melhor is None or abs(arr[j] - t) < abs(melhor - t)):
            melhor = float(arr[j])
    return melhor if melhor is not None and abs(melhor - t) <= janela + 1e-9 else t


def encaixar_fim_cena(rel: list, offset: float, d: float, batidas: list, fps: int,
                      fim_fala: float | None = None, janela: float = JANELA) -> list:
    """Muda o fim do último pedaço da cena (tempo relativo ao trecho) para a troca de cena cair na batida.
    rel: [(x, y)] mantidos; offset: onde a cena começa no vídeo final; d: até onde o fim pode ir no original
    (relativo; o render passa o fim do trecho ou, se for mais, 0,06 s antes da próxima palavra); fim_fala: fim da
    última palavra da cena (relativo): nunca corta fala (fica 0,08 s depois dela)."""
    if not rel or not batidas:
        return rel
    fim = offset + sum(y - x for x, y in rel)
    alvo = na_batida(fim, batidas, janela)
    if alvo == fim:
        return rel
    x0, y0 = rel[-1]
    novo = y0 + (alvo - fim)
    novo = round(novo * fps) / fps         # grade de quadros (o tempo planejado é o do vídeo montado)
    piso = max(x0 + 0.3, (fim_fala + 0.08) if fim_fala is not None else -1.0)
    if novo > d + 1e-6 or novo < piso - 1e-6 or abs(novo - y0) > janela + 1.0 / max(fps, 1):
        return rel
    return rel[:-1] + [(x0, novo)]


def encaixar_enfases(cands: list, batidas: list, janela: float = JANELA) -> list:
    """Zoom de ênfase / punch-in: [(t_final, peso, k, t_rel)] com o tempo puxado para a batida mais perto."""
    if not batidas:
        return cands
    out = []
    for c in cands:
        t = na_batida(float(c[0]), batidas, janela)
        dlt = t - float(c[0])
        out.append((round(t, 3), c[1], c[2], c[3] + dlt) + tuple(c[4:]))
    return out


def encaixar_popups(popups: list, batidas: list, janela: float = JANELA) -> list:
    """Pop-ups ("R$ 300!") na batida mais perto (±120 ms); o resto do pop-up não muda."""
    if not batidas:
        return popups
    return sorted((dict(p, t=round(na_batida(float(p["t"]), batidas, janela), 3)) for p in popups),
                  key=lambda p: p["t"])
