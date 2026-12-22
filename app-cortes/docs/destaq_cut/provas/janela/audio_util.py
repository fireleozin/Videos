"""Medidas de emenda de som (fala real, só local)."""
import wave
import numpy as np
import base

SR = 48000
w = wave.open(str(base.AQUI / "audio" / "584.wav"))
X = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float64).mean(axis=1) / 32768
P = base.transcricao("GH010584")["palavras"]
FPS = 30


def rms(x):
    return float(np.sqrt(np.mean(x ** 2) + 1e-14))


def db(v):
    return 20 * np.log10(max(v, 1e-7))


def energia_fina(t0, t1, jan=0.010, passo=0.002):
    """[(t centro, dB)] em janelas de 10 ms a cada 2 ms."""
    n, p = int(jan * SR), int(passo * SR)
    i0, i1 = int(max(t0, 0) * SR), int(t1 * SR)
    out = []
    for i in range(i0, max(i1 - n, i0 + 1), p):
        out.append(((i + n / 2) / SR, db(rms(X[i:i + n]))))
    return out


def ponto_quieto(t, antes, depois):
    """Instante mais silencioso em volta da borda do Whisper (nunca além do meio da palavra vizinha)."""
    e = energia_fina(t - antes, t + depois)
    return min(e, key=lambda x: x[1])[0] if e else t


def medir(y, i):
    """Emenda na amostra i de y: estalo (dB acima do normal) e buraco (dB abaixo do ruído de fundo)."""
    d2 = np.abs(np.diff(y, 2))
    perto = d2[i - 48:i + 48].max()
    viz = np.concatenate([d2[i - 9600:i - 480], d2[i + 480:i + 9600]])
    estalo = db(perto) - db(np.percentile(viz, 99.9))
    n = int(0.003 * SR)
    j = [db(rms(y[k:k + n])) for k in range(i - int(0.015 * SR), i + int(0.015 * SR), 48)]
    viz = y[max(i - SR, 0):i + SR]
    fundo = np.percentile([db(rms(viz[k:k + n])) for k in range(0, len(viz) - n, n)], 5)
    # degrau: distância entre o espectro logo antes e logo depois da emenda
    def esp(z):
        f = np.abs(np.fft.rfft(z * np.hanning(len(z)))) + 1e-6
        k = np.array([f[a:b].mean() for a, b in zip(np.unique(np.geomspace(2, len(f) - 1, 20).astype(int))[:-1],
                                                    np.unique(np.geomspace(2, len(f) - 1, 20).astype(int))[1:])])
        return 20 * np.log10(k)
    m = int(0.02 * SR)
    deg = float(np.sqrt(np.mean((esp(y[i - m - 480:i - 480]) - esp(y[i + 480:i + 480 + m])) ** 2)))
    return estalo, min(j) - fundo, deg


def emendar(a, b, jeito, h=0.012):
    """Som sem [a, b]: (vizinhança da emenda, índice). h = meia fusão."""
    ia, ib = int(round(a * SR)), int(round(b * SR))
    v = SR * 2
    esq, dir_ = X[max(ia - v, 0):ia].copy(), X[ib:ib + v].copy()
    if jeito == "seco":
        return np.concatenate([esq, dir_]), len(esq)
    if jeito == "fade8":                      # como o motor hoje: 8 ms para baixo e 8 ms para cima
        n = int(0.008 * SR)
        esq[-n:] *= np.linspace(1, 0, n)
        dir_[:n] *= np.linspace(0, 1, n)
        return np.concatenate([esq, dir_]), len(esq)
    n = int(h * SR)                           # fusão centrada na emenda: cada lado empresta h do som tirado
    e2 = X[max(ia - v, 0):ia + n].copy()
    d2 = X[ib - n:ib + v].copy()
    t = np.linspace(0, np.pi / 2, 2 * n)
    e2[-2 * n:] *= np.cos(t)
    d2[:2 * n] *= np.sin(t)
    out = np.concatenate([e2[:-2 * n], e2[-2 * n:] + d2[:2 * n], d2[2 * n:]])
    return out, len(e2) - n


