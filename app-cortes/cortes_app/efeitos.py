"""Efeitos de edição sem IA: pop-up de dinheiro, gatilhos do zoom de ênfase, efeitos sonoros e música com ducking.

Tudo é decidido a partir do texto (tempos das palavras) e das risadas já detectadas, não do volume do áudio:
a GoPro tem um controle automático de ganho forte e o motor nunca deixa o áudio em silêncio.
"""
import hashlib
import re
import unicodedata
import wave
from pathlib import Path

import numpy as np

from . import midia, sfx

# ---------- dinheiro ----------
_NUM = re.compile(r"^(?:R\$)?(\d{1,3}(?:\.\d{3})+|\d{1,6})(?:,(\d{1,2}))?[,.!?;:]*$")
_MOEDA = re.compile(r"^(reais|real|conto|contos|pila|pilas|mango|mangos|mangote|mangotes|pratas)[,.!?;:]*$", re.I)
_MOEDA_COLADA = re.compile(r"^(pau|paus|mil)[,.!?;:]*$", re.I)   # "100 pau", "2 mil (reais)"


def _norm(p: str) -> str:
    t = unicodedata.normalize("NFKD", p or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9$]+", "", t)


def _valor_texto(inteiro: str, cent: str | None, mil: bool) -> str:
    n = int(inteiro.replace(".", ""))
    txt = f"{n:,}".replace(",", ".")
    if cent and int(cent) > 0:
        txt += "," + cent.ljust(2, "0")
    return f"R$ {txt} mil" if mil else f"R$ {txt}"


def achar_dinheiro(palavras: list, janela: int = 3, espaco: float = 4.0) -> list:
    """Valores em reais falados: número seguido de "reais/conto/pila/mango" em até 3 palavras, "R$123" ou "100 pau".
    palavras: [(ini, fim, texto, ...)]. Devolve [(tempo, "R$ 300")]. Dois valores a menos de 4 s: fica o mais
    recente (normalmente o desfecho: "deu 340")."""
    from .legendas import _juntar_hifens   # junta "R" "$8" ",00" que o Whisper separa
    pal = _juntar_hifens([(w[0], w[1], str(w[2]), w[3] if len(w) > 3 else 0) for w in palavras])
    achados = []
    for i, (a, _, p, _) in enumerate(pal):
        m = _NUM.match(p.strip())
        if not m or "•" in p:
            continue
        seguintes = [x[2] for x in pal[i + 1:i + 1 + janela]]
        mil = bool(seguintes) and seguintes[0].lower().strip(",.!?") == "mil"
        tem_moeda = p.startswith("R$") or any(_MOEDA.match(x) for x in seguintes) or (
            bool(seguintes) and _MOEDA_COLADA.match(seguintes[0]) and seguintes[0].lower().startswith("pau"))
        if not tem_moeda:
            continue
        n = int(m.group(1).replace(".", ""))
        if n <= 0 or n > 100000:
            continue
        txt = _valor_texto(m.group(1), m.group(2), mil)
        perto = [_norm(x[2]) for x in pal[max(i - 2, 0):i] + pal[i + 1:i + 1 + janela + 2]]
        if any(d in ("quilometro", "km") for d in perto):     # "2 reais o quilômetro", "faço KM 3 reais" -> R$ 2/km
            txt += "/km"
        achados.append((a, txt))
    out = []
    for t, txt in sorted(achados):
        if out and t - out[-1][0] < espaco:
            out[-1] = (t, txt)
        else:
            out.append((t, txt))
    return out


# ---------- outros números falados (pop-ups além do dinheiro) ----------
_UNIDADES = [
    (re.compile(r"^(quil[oô]metros?|km|kms)[,.!?;:]*$", re.I), "km", "DISTÂNCIA"),
    (re.compile(r"^(horas?|hrs?|h)[,.!?;:]*$", re.I), "h", "HORAS"),     # rótulo pelo contexto: _rotulo_horas
    (re.compile(r"^(corridas?|viagens?)[,.!?;:]*$", re.I), "corridas", "CORRIDAS"),
]


# "11 horas e 27 reais/corridas/km": o número depois do "e" não é minuto
_NAO_MINUTO = {"reais", "real", "conto", "contos", "corridas", "corrida", "viagens", "viagem", "km", "quilometros",
               "quilometro", "mil", "pila", "pilas"}


def _rotulo_horas(pal: list, i: int) -> str:
    """Rótulo do card de horas pelo que ele falou perto (6 palavras antes e depois). Sem contexto claro, o
    genérico "HORAS" (um rótulo fixo "TEMPO NA RUA" contradizia "11h27 de carro ligado")."""
    perto = " ".join(_norm(x[2]) for x in pal[max(i - 6, 0):i + 8])
    if "narua" in perto.replace(" ", "") or " rua" in f" {perto}":
        return "TEMPO NA RUA"
    if "ligado" in perto:
        return "CARRO LIGADO"
    if any(k in perto for k in ("rodando", "rodei", "rodar", "trabalh", "dirigind", "online")):
        return "TEMPO RODANDO"
    return "HORAS"


def achar_numeros(palavras: list, espaco: float = 4.0) -> list:
    """"143 quilômetros", "14 horas", "12 corridas". Devolve [(tempo, texto, rótulo)] (o dinheiro é à parte)."""
    from .legendas import _juntar_hifens
    pal = _juntar_hifens([(w[0], w[1], str(w[2]), w[3] if len(w) > 3 else 0) for w in palavras])
    achados = []
    for i, (a, _, p, _) in enumerate(pal):
        m = re.match(r"^(\d{1,4})(?:,(\d))?[,.!?;:]*$", p.strip())
        if not m or i + 1 >= len(pal):
            continue
        prox = pal[i + 1][2]
        for rx, un, rot in _UNIDADES:
            if rx.match(prox):
                n = int(m.group(1))
                if (un == "h" and not 1 <= n <= 24) or (un == "corridas" and not 2 <= n <= 80) or (un == "km" and n < 2):
                    break
                txt = f"{m.group(1)}{',' + m.group(2) if m.group(2) else ''} {un}"
                if un == "h":
                    # "11 horas e 27 (minutos)" -> "11h27": o valor inteiro, como ele falou
                    seg = [_norm(x[2]) for x in pal[i + 2:i + 5]]
                    if (not m.group(2) and len(seg) >= 2 and seg[0] == "e" and re.fullmatch(r"\d{1,2}", seg[1])
                            and int(seg[1]) < 60 and (len(seg) < 3 or seg[2] not in _NAO_MINUTO)):
                        txt = f"{m.group(1)}h{int(seg[1]):02d}"
                    rot = _rotulo_horas(pal, i)
                achados.append((a, txt, rot))
                break
    out = []
    for t, txt, rot in sorted(achados):
        if out and t - out[-1][0] < espaco:
            out[-1] = (t, txt, rot)
        else:
            out.append((t, txt, rot))
    return out


def rotulo_dinheiro(palavras: list, t: float) -> tuple:
    """Pelo que ele falou perto do valor: ("GANHO DA CORRIDA" | "GASTO" | "RESULTADO DO DIA" | "", ganho?)."""
    perto = " ".join(_norm(w[2]) for w in palavras if t - 6 <= w[0] <= t + 2)
    if any(k in perto for k in ("gast", "combust", "gasolin", "etanol", "paguei", "pedagio", "custo", "abastec")):
        return "GASTO", False
    if any(k in perto for k in ("fatur", "resultado", "terminei", "fechei", "total", "hoje", "dia")):
        return "RESULTADO DO DIA", True
    if any(k in perto for k in ("corrida", "viagem", "tocou", "veio", "aceitei", "dinamico")):
        return "GANHO DA CORRIDA", True
    return "", True


# ---------- zoom de ênfase ----------
EXPRESSOES = [
    "ce e louco", "voce e louco", "ce ta louco", "voce ta louco", "ta louco", "e louco", "caraca", "caramba",
    "meu deus", "nossa senhora", "mano do ceu", "pelo amor de deus", "que isso", "absurdo", "inacreditavel",
    "socorro", "caralho", "puta merda", "eita", "olha isso", "nao acredito", "surreal",
]
_EXPR = [e.split() for e in EXPRESSOES]


def gatilhos_texto(palavras: list) -> list:
    """Momentos fortes no texto: valores em dinheiro e expressões ("cê é louco", "caraca").
    palavras: [(ini, fim, texto, ...)] (qualquer escala de tempo). Devolve [(tempo, peso)]."""
    out = [(t, 3) for t, _ in achar_dinheiro(palavras)]
    toks = [(_norm(w[2]), w[0]) for w in palavras]
    usados = set()
    for i in range(len(toks)):
        for e in _EXPR:
            if i + len(e) <= len(toks) and all(toks[i + k][0] == e[k] for k in range(len(e))) and i not in usados:
                out.append((toks[i][1], 2))
                usados.update(range(i, i + len(e)))
                break
        if str(palavras[i][2]).endswith("!") and i not in usados:
            out.append((palavras[i][0], 1))
    return sorted(out)


def escolher_enfases(cands: list, espaco: float, inicio_min: float = 2.0, evitar: list | None = None,
                     longe: float = 1.0) -> list:
    """cands: [(tempo_final, peso)]. Mais forte primeiro, no máximo um a cada `espaco` s, nunca nos primeiros
    2 s (o gancho está na tela) nem a menos de 1 s de uma emenda entre cenas."""
    evitar = evitar or []
    escolhidos = []
    for t, _ in sorted(cands, key=lambda c: (-c[1], c[0])):
        if t < inicio_min or any(abs(t - e) < longe for e in evitar):
            continue
        if all(abs(t - o) >= espaco for o in escolhidos):
            escolhidos.append(t)
    return sorted(escolhidos)


def expr_zoom(picos: list, base_w: int, base_h: int, amp: float, sobe=0.25, segura=1.0, desce=0.45) -> str:
    """Filtros scale+crop com zoom suave (smoothstep) nos tempos `picos` (relativos ao pedaço). picos: [(t, segura)]."""
    termos = []
    for p, seg in picos:
        t0 = max(p - 0.1, 0.0)
        s1 = f"clip((t-{t0:.3f})/{sobe},0,1)"
        s2 = f"clip((t-{t0 + sobe + seg:.3f})/{desce},0,1)"
        termos.append(f"({s1}*{s1}*(3-2*{s1})-{s2}*{s2}*(3-2*{s2}))")
    e = f"(1+{amp:.3f}*({'+'.join(termos)}))"
    return (f",scale=w='trunc({base_w}*{e}/2)*2':h='trunc({base_h}*{e}/2)*2':eval=frame:flags=bicubic,"
            f"crop={base_w}:{base_h}:(iw-{base_w})/2:(ih-{base_h})*0.35")


DUR_ENFASE = 0.25 + 1.0 + 0.45   # sobe + segura + desce


# ---------- efeitos sonoros ----------
GANHO_SFX = {"whoosh": -14.0, "ding": -16.0, "pop": -14.0}   # medidos: pico ~-26 LUFS momentânea, ~12 LU abaixo da fala
PRIORIDADE_SFX = {"whoosh": 3, "ding": 2, "pop": 1}


def agendar_sfx(eventos: list, espaco: float = 4.0, total: float | None = None) -> list:
    """eventos: [(tempo, nome)]. No máximo um efeito a cada 4 s (o mais importante ganha)."""
    ok = []
    for t, nome in sorted(eventos, key=lambda e: (-PRIORIDADE_SFX.get(e[1], 0), e[0])):
        if t < 0 or (total is not None and t > total - 0.2):
            continue
        if all(abs(t - o) >= espaco for o, _ in ok):
            ok.append((t, nome))
    return sorted(ok)


# ---------- música com ducking por roteiro ----------
EXT_AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma"}


def escolher_musica(cfg: dict, semente: str) -> str | None:
    """Arquivo escolhido ou uma faixa da pasta (sorteio fixo por vídeo: renderizar de novo usa a mesma)."""
    arq = str(cfg.get("musica_arquivo") or "").strip()
    if arq and Path(arq).is_file():
        return arq
    pasta = str(cfg.get("musica_pasta") or "").strip()
    if pasta and Path(pasta).is_dir():
        faixas = sorted(p for p in Path(pasta).iterdir() if p.is_file() and p.suffix.lower() in EXT_AUDIO)
        if faixas:
            k = int(hashlib.sha1(semente.encode("utf-8")).hexdigest()[:8], 16) % len(faixas)
            return str(faixas[k])
    return None


def loudness(arquivo: str, limite: float = 120.0) -> float | None:
    """Loudness integrada (LUFS) dos primeiros 2 minutos do arquivo."""
    try:
        r = midia.rodar([midia.FFMPEG, "-hide_banner", "-nostats", "-t", f"{limite:.0f}", "-i", arquivo, "-vn",
                         "-af", "ebur128=framelog=quiet", "-f", "null", "-"])
        m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode("utf-8", "replace"))
        v = float(m[-1]) if m else None
        return v if v is not None and v > -70 else None
    except Exception:
        return None


def envelope_ducking(falas: list, total: float, caminho: str, duck_db: float = -8.0, ataque: float = 0.15,
                     soltura: float = 0.4, junta: float = 0.35, sr: int = 1000) -> str:
    """WAV de ganho (1 kHz) para a música: desce `duck_db` 0,12 s antes de cada fala e sobe em 0,45 s.
    Pausas menores que 0,6 s não contam (a música não "respira" entre as palavras)."""
    blocos = []
    for a, b in sorted(falas):
        if blocos and a - blocos[-1][1] < junta:
            blocos[-1][1] = max(blocos[-1][1], b)
        else:
            blocos.append([a, b])
    n = int(total * sr) + 2
    alvo = np.zeros(n)
    for a, b in blocos:
        alvo[max(int((a - ataque) * sr), 0):max(int(b * sr), 0)] = 1.0
    ka = 1 - np.exp(-1 / (ataque * sr / 3))
    kr = 1 - np.exp(-1 / (soltura * sr / 3))
    g = np.empty(n)
    y = 0.0
    for i in range(n):          # suavização assimétrica (desce rápido, sobe devagar)
        v = alvo[i]
        y += (v - y) * (ka if v > y else kr)
        g[i] = y
    ganho = 10 ** (duck_db * g / 20)
    with wave.open(caminho, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(ganho, 0, 1) * 32767).astype("<i2").tobytes())
    return caminho


class Mistura:
    """Efeitos sonoros e música que entram por cima da voz já limpa e normalizada.
    Vai no último ffmpeg (depois do DeepFilterNet, que apagaria tudo isso)."""

    def __init__(self, total: float):
        self.total = total
        self.sfx = []          # [(tempo, nome)]
        self.musica = None     # (arquivo, ganho_db, envelope_wav)

    def vazia(self) -> bool:
        return not self.sfx and not self.musica

    def entradas(self) -> list:
        args = []
        for nome in self._nomes_sfx():
            args += ["-i", str(sfx.caminho(nome))]
        if self.musica:
            args += ["-stream_loop", "-1", "-i", self.musica[0], "-i", self.musica[2]]
        return args

    def _nomes_sfx(self) -> list:
        return [n for n in dict.fromkeys(n for _, n in self.sfx) if sfx.caminho(n)]

    def filtro(self, base: str, idx0: int, saida: str = "amix") -> str:
        """Filtro que mistura [base] com os efeitos (entradas a partir de idx0) e deixa o resultado em [saida]."""
        T = self.total
        linhas, rot = [], [base]
        k = idx0
        for nome in self._nomes_sfx():
            tempos = [t for t, n in self.sfx if n == nome]
            ganho = GANHO_SFX.get(nome, -16.0)
            linhas.append(f"[{k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={ganho}dB"
                          + (f",asplit={len(tempos)}" if len(tempos) > 1 else "")
                          + "".join(f"[sx_{nome}{j}]" for j in range(len(tempos))))
            for j, t in enumerate(tempos):
                ms = int(round(max(t, 0) * 1000))
                linhas.append(f"[sx_{nome}{j}]adelay={ms}|{ms}[sy_{nome}{j}]")
                rot.append(f"[sy_{nome}{j}]")
            k += 1
        if self.musica:
            _, ganho, _ = self.musica
            fim = max(T - 1.5, 0.0)
            linhas.append(f"[{k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                          f"atrim=0:{T:.3f},asetpts=PTS-STARTPTS,volume={ganho:.2f}dB,"
                          f"afade=t=in:st=0:d=0.8,afade=t=out:st={fim:.3f}:d=1.5[mus0]")
            linhas.append(f"[{k + 1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                          f"apad=whole_dur={T:.3f},atrim=0:{T:.3f}[musenv]")
            linhas.append("[mus0][musenv]amultiply[mus]")
            rot.append("[mus]")
        linhas.append("".join(rot) + f"amix=inputs={len(rot)}:normalize=0:duration=first,"
                      f"alimiter=limit=0.85:level=disabled:latency=1,aresample=48000[{saida}]")
        return ";".join(linhas)


def preparar_musica(mist: Mistura, cfg: dict, semente: str, falas: list, pasta: Path,
                    voz_lufs: float = -14.0) -> bool:
    """Liga a música na mistura: nível ~18 LU abaixo da voz enquanto ele fala e 8 dB acima disso nas pausas longas."""
    arq = escolher_musica(cfg, semente)
    if not arq:
        return False
    lufs = loudness(arq)
    if lufs is None:
        return False
    abaixo = float(cfg.get("musica_lu_abaixo_voz", 18) or 18)
    duck = 8.0
    ganho = (voz_lufs - abaixo + duck) - lufs           # nível da música nas pausas
    ganho = float(min(max(ganho, -40.0), 12.0))
    env = envelope_ducking(falas, mist.total, str(pasta / "musica_envelope.wav"), duck_db=-duck)
    mist.musica = (arq, ganho, env)
    return True
