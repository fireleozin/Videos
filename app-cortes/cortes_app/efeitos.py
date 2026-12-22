"""Efeitos de edição sem IA: pop-up de dinheiro, gatilhos do zoom de ênfase, efeitos sonoros e música com ducking.

Tudo é decidido a partir do texto (tempos das palavras) e das risadas já detectadas, não do volume do áudio:
a GoPro tem um controle automático de ganho forte e o motor nunca deixa o áudio em silêncio.
"""
import hashlib
import math
import os
import re
import subprocess
import tempfile
import time
import unicodedata
import uuid
import wave
import weakref
from pathlib import Path

import numpy as np

from . import midia, sfx

# ---------- dinheiro ----------
_NUM = re.compile(r"^(?:R\$)?(\d{1,3}(?:\.\d{3})+|\d{1,6})(?:,(\d{1,2}))?[,.!?;:]*$")
_MOEDA = re.compile(r"^(reais|real|conto|contos|pila|pilas|mango|mangos|mangote|mangotes|pratas)[,.!?;:]*$", re.I)
_NUM_RS = re.compile(r"^R\$\s?(\d{1,3}(?:\.\d{3})+|\d{1,6})(?:,(\d{1,2}))?[,.!?;:]*$")       # "R$ 50", "R$ 1.008,69"
_GRANDE = re.compile(r"^(milh|bilh|trilh)", re.I)               # "R$ 2 milhões" não é "R$ 2"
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


def _juntar_rs(palavras: list) -> list:
    """Junta o "R$" que a transcrição separou do número ("R" "$50", "R$" "50", "R$ 1.008" ",69"), mesmo quando cada
    parte tem uma confiança diferente (na transcrição crua o 4º campo é a confiança; o _juntar_hifens só cola iguais)."""
    out = []
    for a, b, p, seg in sorted(palavras):
        p = p.strip()
        ant = out[-1][2] if out else ""
        vao = a - out[-1][1] if out else 99.0
        cola = vao <= 1.0 and (ant.upper() == "R" and p[:1] == "$" or ant.endswith("R$") and p[:1].isdigit()
                               or re.fullmatch(r"R\$\s?\d[\d.]*", ant) and re.match(r"[.,]\d", p)
                               or re.fullmatch(r"R\$\s?\d[\d.]*[.,]", ant) and re.match(r"\d", p) and vao <= 0.12)
        if cola:
            out[-1] = (out[-1][0], b, ant + p, out[-1][3])
        else:
            out.append((a, b, p, seg))
    return out


def achar_dinheiro(palavras: list, janela: int = 3, espaco: float = 4.0) -> list:
    """Valores em reais falados: número seguido de "reais/conto/pila/mango" em até 3 palavras, "R$ 123" ou "100 pau".
    palavras: [(ini, fim, texto, ...)]. Devolve [(tempo, "R$ 300")]. Dois valores a menos de 4 s: fica o mais
    recente (normalmente o desfecho: "deu 340")."""
    from .legendas import _juntar_hifens   # junta "R" "$8" ",00" que o Whisper separa
    pal = _juntar_hifens(_juntar_rs([(w[0], w[1], str(w[2]), w[3] if len(w) > 3 else 0) for w in palavras]))
    achados = []

    def ler(i: int, m) -> None:
        a, p = pal[i][0], pal[i][2]
        seguintes = [x[2] for x in pal[i + 1:i + 1 + janela]]
        mil = bool(seguintes) and seguintes[0].lower().strip(",.!?") == "mil"
        tem_moeda = p.startswith("R$") or any(_MOEDA.match(x) for x in seguintes) or (
            bool(seguintes) and _MOEDA_COLADA.match(seguintes[0]) and seguintes[0].lower().startswith("pau"))
        if not tem_moeda:
            return
        n = int(m.group(1).replace(".", ""))
        if n <= 0 or n > 100000:
            return
        txt = _valor_texto(m.group(1), m.group(2), mil)
        try:                                   # "340 e poucos", "300 e cacetada": valor aproximado, nunca ",00"
            from .numeros import VAGOS
            prox2 = [_norm(x) for x in seguintes[:2]]
            if len(prox2) == 2 and prox2[0] == "e" and prox2[1] in VAGOS:
                txt = txt.split(",")[0] + "+"
        except Exception:  # noqa: BLE001
            pass
        perto = [_norm(x[2]) for x in pal[max(i - 2, 0):i] + pal[i + 1:i + 1 + janela + 2]]
        if any(d in ("quilometro", "km") for d in perto):     # "2 reais o quilômetro", "faço KM 3 reais" -> R$ 2/km
            txt += "/km"
        achados.append((a, txt))

    lidos = set()                          # palavras que já viraram valor: nenhuma conta duas vezes
    for i, (_, _, p, _) in enumerate(pal):
        m = _NUM.match(p.strip())
        rs = _NUM_RS.match(p.strip())
        if rs and rs.group(2) and i + 1 < len(pal) and _norm(pal[i + 1][2]) == "mil":
            m = rs                         # "R$ 2,5 mil": por extenso virava R$ 25.000
        if m and "•" not in p:
            antes = len(achados)
            ler(i, m)
            lidos |= {i} if len(achados) > antes else set()
    # valor dito por extenso ("chegamos mil e oito e sessenta e nove", "trezentos e cacetada reais"), com contexto
    # de dinheiro (moeda logo depois ou palavra de dinheiro até 25 s antes): o pop-up dispara na revelação
    try:
        from . import numeros
        ja = {round(t, 1) for t, _ in achados}
        for i0, i1, txt in numeros.converter_palavras(pal, dinheiro=None):
            if any(pal[k][2].startswith("R$") for k in range(i0 + 1, i1 + 1)):
                continue                   # "R$ 50 e R$ 80" são dois valores, não "R$ 50,80"
            if txt.startswith("R$") or (i1 + 1 < len(pal) and _MOEDA.match(pal[i1 + 1][2])):
                t = pal[i0][0]
                valor = txt if txt.startswith("R$") else "R$ " + txt
                if round(t, 1) not in ja and not any(abs(t - x) < 1.0 for x, _ in achados):
                    achados.append((t, valor.replace("+", "")))
                    lidos.update(range(i0, i1 + 1))
    except Exception:  # noqa: BLE001  (o pop-up do valor por extenso é um extra)
        pass
    for i, (_, _, p, _) in enumerate(pal):  # "R$ 50": o que ainda não saiu por um dos dois caminhos de cima
        m = _NUM_RS.match(p.strip()) if i not in lidos else None
        if m and not (i + 1 < len(pal) and _GRANDE.match(pal[i + 1][2])):
            ler(i, m)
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


def _rotulo_horas(pal: list, i: int, motorista: bool = True) -> str:
    """Rótulo do card de horas pelo que ele falou perto (6 palavras antes e depois). Sem contexto claro, o
    genérico "HORAS" (um rótulo fixo "TEMPO NA RUA" contradizia "11h27 de carro ligado")."""
    if not motorista:                     # 1.7.2: "TEMPO NA RUA"/"CARRO LIGADO" só no tipo Motorista de app
        return "HORAS"
    perto = " ".join(_norm(x[2]) for x in pal[max(i - 6, 0):i + 8])
    if "narua" in perto.replace(" ", "") or " rua" in f" {perto}":
        return "TEMPO NA RUA"
    if "ligado" in perto:
        return "CARRO LIGADO"
    if any(k in perto for k in ("rodando", "rodei", "rodar", "trabalh", "dirigind", "online")):
        return "TEMPO RODANDO"
    return "HORAS"


def achar_numeros(palavras: list, espaco: float = 4.0, motorista: bool = True) -> list:
    """"143 quilômetros", "14 horas", "12 corridas". Devolve [(tempo, texto, rótulo)] (o dinheiro é à parte).
    1.7.2: fora do tipo Motorista de app, sem a unidade "corridas" e sem os rótulos de carro nas horas."""
    from .legendas import _juntar_hifens
    pal = _juntar_hifens([(w[0], w[1], str(w[2]), w[3] if len(w) > 3 else 0) for w in palavras])
    achados = []
    for i, (a, _, p, _) in enumerate(pal):
        mh = re.match(r"^(\d{1,2})h(\d{2})?[,.!?;:]*$", p.strip(), re.I)      # "14h", "11h27" numa palavra só
        if mh and 1 <= int(mh.group(1)) <= 24 and (not mh.group(2) or int(mh.group(2)) < 60):
            antes = " ".join(_norm(x[2]) for x in pal[max(0, i - 2):i])
            if not re.search(r"(agora|sao|as)$", antes):        # "agora são 14h" é a hora do relógio, não duração
                txt = f"{int(mh.group(1))}h{mh.group(2) or ''}"
                achados.append((a, txt, _rotulo_horas(pal, i, motorista)))
            continue
        m = re.match(r"^(\d{1,4})(?:,(\d))?[,.!?;:]*$", p.strip())
        if not m or i + 1 >= len(pal):
            continue
        prox = pal[i + 1][2]
        for rx, un, rot in _UNIDADES:
            if un == "corridas" and not motorista:
                continue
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
                    rot = _rotulo_horas(pal, i, motorista)
                achados.append((a, txt, rot))
                break
    out = []
    for t, txt, rot in sorted(achados):
        if out and t - out[-1][0] < espaco:
            out[-1] = (t, txt, rot)
        else:
            out.append((t, txt, rot))
    return out


def rotulo_dinheiro(palavras: list, t: float, motorista: bool = True) -> tuple:
    """Pelo que ele falou perto do valor: ("GANHO DA CORRIDA" | "GASTO" | "RESULTADO DO DIA" | "", ganho?).
    1.7.2 (P7): os rótulos são do tipo Motorista de app; nos outros canais o pop-up sai sem rótulo ("R$ 300")."""
    if not motorista:          # 1.7.4: nem como "ganho" (a Etiqueta punha "+" num valor que podia ser gasto)
        return "", False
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
                     longe: float = 1.0, max_janela: int | None = None, janela: float = 30.0) -> list:
    """cands: [(tempo_final, peso)]. Mais forte primeiro, no máximo um a cada `espaco` s (e no máximo `max_janela`
    em qualquer janela de 30 s), nunca nos primeiros 2 s (o gancho está na tela) nem a menos de 1 s de uma emenda
    entre cenas ou de outro elemento novo (pop-up, meme...) passados em `evitar`."""
    evitar = evitar or []
    escolhidos = []
    for t, _ in sorted(cands, key=lambda c: (-c[1], c[0])):
        if t < inicio_min or any(abs(t - e) < longe for e in evitar):
            continue
        if not all(abs(t - o) >= espaco for o in escolhidos):
            continue
        if max_janela is not None and not cabe_na_janela(escolhidos, t, max_janela, janela):
            continue
        escolhidos.append(t)
    return sorted(escolhidos)


def cabe_na_janela(tempos: list, t: float, maximo: int, janela: float = 30.0) -> bool:
    """Pôr mais um em t ainda deixa no máximo `maximo` em QUALQUER janela de `janela` s?"""
    todos = sorted(list(tempos) + [t])
    for i, a in enumerate(todos):
        if sum(1 for b in todos[i:] if b - a < janela) > maximo:
            return False
    return True


def expr_zoom(picos: list, base_w: int, base_h: int, amp: float, sobe=0.25, segura=1.0, desce=0.45,
              ancora: float = 0.35, entrada: str = "suave") -> str:
    """Filtros scale+crop com zoom nos tempos `picos` (relativos ao pedaço). picos: [(t, segura)].
    entrada "suave": smoothstep; "rapida" (punch-in pela voz): ease-out (chega rápido e assenta). A saída é sempre
    suave. ancora: altura (fração) que fica parada no zoom (0,40 = a linha dos olhos: o queixo não sai do quadro)."""
    termos = []
    for p, seg in picos:
        t0 = max(p - 0.1, 0.0)
        s1 = f"clip((t-{t0:.3f})/{sobe},0,1)"
        s2 = f"clip((t-{t0 + sobe + seg:.3f})/{desce},0,1)"
        sobe_e = f"(1-(1-{s1})*(1-{s1}))" if entrada == "rapida" else f"{s1}*{s1}*(3-2*{s1})"
        termos.append(f"({sobe_e}-{s2}*{s2}*(3-2*{s2}))")
    e = f"(1+{amp:.3f}*({'+'.join(termos)}))"
    return (f",scale=w='trunc({base_w}*{e}/2)*2':h='trunc({base_h}*{e}/2)*2':eval=frame:flags=bicubic,"
            f"crop={base_w}:{base_h}:(iw-{base_w})/2:(ih-{base_h})*{ancora:.2f}")


def picos_de_voz(palavras: list, db, minimo_db: float = 3.0, janela: float = 5.0) -> list:
    """Ênfase pela VOZ (sem IA): palavra dita bem mais alto que as vizinhas (±5 s). Relativo de propósito: o
    controle de ganho da GoPro achata o volume, então conta a diferença para o redor, não o nível absoluto.
    palavras: [(ini, fim, texto, ...)] no tempo do vídeo; db: pausas.energia (dB a cada 50 ms).
    Devolve [(tempo_do_inicio_da_palavra, peso)]: peso 2 (6 dB ou mais acima) ou 1,5 (3 dB ou mais)."""
    if db is None or not len(db) or len(palavras) < 4:
        return []
    from . import pausas
    P = pausas.PASSO
    niveis = []
    for w in palavras:
        i0, i1 = int(float(w[0]) / P), int(min(float(w[1]), float(w[0]) + 0.35) / P) + 1
        trecho = db[max(i0, 0):max(min(i1, len(db)), i0 + 1)]
        niveis.append(float(np.max(trecho)) if len(trecho) else None)
    out = []
    for k, (w, nv) in enumerate(zip(palavras, niveis)):
        if nv is None or len(_norm(str(w[2]))) < 3:          # "é", "o", "aí": nunca a palavra da ênfase
            continue
        viz = [n for j, n in enumerate(niveis) if n is not None and j != k
               and abs(float(palavras[j][0]) - float(w[0])) <= janela]
        if len(viz) < 3:
            continue
        acima = nv - float(np.median(viz))
        if acima >= minimo_db:
            out.append((float(w[0]), 2.0 if acima >= 6.0 else 1.5))
    return out


DUR_ENFASE = 0.25 + 1.0 + 0.45   # sobe + segura + desce


# ---------- efeitos sonoros ----------
GANHO_SFX = {"whoosh": -14.0, "ding": -16.0, "pop": -14.0,   # medidos: pico ~-26 LUFS momentânea, ~12 LU abaixo da fala
             "whoosh_leve": -24.0}                           # punch-in pela voz: discreto, quase só sentido
PRIORIDADE_SFX = {"whoosh": 3, "ding": 2, "pop": 1, "whoosh_leve": 0}
ARQUIVO_SFX = {"whoosh_leve": "whoosh"}                      # mesmo arquivo, outro volume
SFX_POR_30S = 3                                              # densidade máxima de efeitos sonoros


def agendar_sfx(eventos: list, espaco: float = 4.0, total: float | None = None) -> list:
    """eventos: [(tempo, nome)]. No máximo um efeito a cada 4 s e 3 a cada 30 s (o mais importante ganha)."""
    ok = []
    for t, nome in sorted(eventos, key=lambda e: (-PRIORIDADE_SFX.get(e[1], 0), e[0])):
        if t < 0 or (total is not None and t > total - 0.2):
            continue
        if all(abs(t - o) >= espaco for o, _ in ok) and cabe_na_janela([o for o, _ in ok], t, SFX_POR_30S):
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


def duracao_som(arquivo: str) -> float:
    """Duração (s) de qualquer arquivo com som, com ou sem imagem (midia.info exige imagem). 0.0 = não deu para ler."""
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of",
                         "default=nw=1:nk=1", str(arquivo)], timeout=60)
        return float(r.stdout.decode("utf-8", "replace").strip() or 0.0)
    except Exception:  # noqa: BLE001
        return 0.0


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


# ---------- música em laço sem emenda (crítico 1.6.1) ----------
# O "-stream_loop -1" recomeçava a música seco: um estalo (+31 dB de agudo) a cada volta. Agora cada volta entra por
# cima do fim da anterior com uma transição de XFADE_LOOP s (as duas em curva de potência constante): sem estalo nem
# buraco. O período do laço passa a ser duração - transição (ritmo.batidas_no_video usa o mesmo cálculo).
# 1.6.2: a transição caiu de 1,5 s para 0,4 s (crítico visual: em música tonal, duas cópias tocando juntas muito tempo
# se cancelam em parte) e, quando a faixa tem batida clara, a volta seguinte entra NA BATIDA: a 1ª batida da nova
# volta cai em cima de uma batida da anterior (o período vira um número inteiro de batidas). Sem batida (música sem
# bateria, análise falhou): a transição curta fixa de sempre, sem erro.
XFADE_LOOP = 0.4
CONFIANCA_BATIDA = 0.15        # a mesma do ritmo.grade_do_render: abaixo disso a música "não tem batida clara"


def xfade_loop(dur: float) -> float:
    """Transição usada entre duas voltas de uma música de `dur` s (curta: no máximo 1/4 dela)."""
    return round(max(min(XFADE_LOOP, float(dur) / 4), 0.02), 3)


def batidas_para_laco(info: dict | None) -> list | None:
    """Batidas da faixa (ritmo.analisar) que servem para alinhar o laço; None = sem batida clara."""
    try:
        if not info or not info.get("bpm") or float(info.get("confianca") or 0) < CONFIANCA_BATIDA:
            return None
        b = [float(x) for x in info.get("batidas") or []]
        return b if len(b) >= 8 else None
    except (TypeError, ValueError):
        return None


MIN_SILENCIO = 0.5             # silêncio de pelo menos 0,5 s no começo/fim da faixa sai antes do laço
LIMIAR_SILENCIO_DB = -55.0     # quadro de 10 ms abaixo disso (RMS) conta como silêncio
QUEDA_FIM_DB = 6.0             # o fim da faixa que já caiu 6 dB abaixo do nível típico (fade, rabo) não entra no laço
RABO_MIN = 0.25                # e só sai quando passa de 0,25 s
_LIMITES: dict = {}


def envelope_original(faixas: list, total: float, caminho: str, antes: float = 0.15, depois: float = 0.3,
                      sr: int = 1000) -> str:
    """WAV estéreo de ganho para o som do vídeo: em cada faixa (ini, fim, dB) ele desce antes de a narração começar e
    volta depois que ela acaba, em rampa. Faixas sobrepostas: vale a que abaixa mais."""
    x = np.arange(int((total + 1.0) * sr)) / sr
    db = np.zeros(len(x))
    for a, b, quanto in faixas:
        rampa = np.minimum(np.clip((x - (a - antes)) / antes, 0, 1), np.clip((b + depois - x) / depois, 0, 1))
        db = np.minimum(db, min(float(quanto), 0.0) * rampa)
    g = np.round(10 ** (db / 20) * 32767).astype("<i2")
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.stack([g, g], 1).tobytes())
    return str(caminho)


def limites_som(arquivo: str) -> tuple | None:
    """(começo, fim) do som da faixa, sem o silêncio digital das pontas (só quando passa de 0,5 s). None = não leu."""
    p = perfil_som(arquivo)
    return (p[0], p[1]) if p else None


def perfil_som(arquivo: str) -> tuple | None:
    """(começo, fim, nível em dB a cada 10 ms) da faixa; o nível escolhe onde o laço emenda sem degrau."""
    try:
        st = os.stat(str(arquivo))
        chave = (str(arquivo), st.st_size, int(st.st_mtime))
    except (OSError, TypeError):
        return None
    if chave in _LIMITES:
        return _LIMITES[chave]
    try:
        r = midia.rodar([midia.FFMPEG, "-v", "error", "-i", str(arquivo), "-vn", "-ac", "1", "-ar", "8000",
                         "-f", "f32le", "-"], timeout=180)
        x = np.frombuffer(r.stdout, np.float32)
    except Exception:  # noqa: BLE001
        return None
    if not len(x):
        return None
    fr = 80                                              # 10 ms a 8 kHz
    n = len(x) // fr
    dur = len(x) / 8000.0
    if n < 2:
        res = (0.0, dur, None)
    else:
        q = 20 * np.log10(np.sqrt(np.mean(x[: n * fr].astype(np.float64).reshape(n, fr) ** 2, axis=1)) + 1e-9)
        vivo = np.flatnonzero(q > LIMIAR_SILENCIO_DB)
        if not len(vivo):
            res = (0.0, dur, q)
        else:
            ini = vivo[0] * fr / 8000.0
            # fim: o último pedaço com som de verdade. Além do silêncio digital, o final que já está sumindo (fade,
            # nota que morre) também sai: o laço emenda no corpo da música, nunca num rabo 10 dB abaixo dela
            w = 25                                       # janelas de 0,25 s para o nível típico da faixa
            m = len(q) // w
            jan = 10 * np.log10(np.mean((10 ** (q[: m * w] / 10)).reshape(m, w), axis=1) + 1e-12) if m else q
            tipico = float(np.median(jan[jan > LIMIAR_SILENCIO_DB])) if np.any(jan > LIMIAR_SILENCIO_DB) else -20.0
            alto = np.flatnonzero(jan >= max(LIMIAR_SILENCIO_DB, tipico - QUEDA_FIM_DB))
            fim = min((alto[-1] + 1) * w * fr / 8000.0, dur) if len(alto) else min((vivo[-1] + 1) * fr / 8000.0, dur)
            res = (round(float(ini), 3) if ini >= MIN_SILENCIO else 0.0,
                   round(float(fim), 3) if dur - fim >= RABO_MIN else round(dur, 3), q.astype(np.float32))
    if len(_LIMITES) > 64:
        _LIMITES.clear()
    _LIMITES[chave] = res
    return res


NIVEL_JANELA = 2.0             # s de cada lado da emenda comparados
NIVEL_MAX_DIF = 3.0            # dB: o pedaço que entra não pode ser mais de 3 dB diferente do que sai


def _nivel(perfil, a: float, b: float) -> float | None:
    if perfil is None or b <= a:
        return None
    i, j = max(int(a * 100), 0), min(int(b * 100), len(perfil))
    if j <= i:
        return None
    return float(10 * np.log10(np.mean(10 ** (np.asarray(perfil[i:j], np.float64) / 10)) + 1e-12))


def _tipico(perfil) -> float | None:
    """Nível típico da faixa (mediana das janelas de 0,25 s com som)."""
    if perfil is None or len(perfil) < 25:
        return None
    m = len(perfil) // 25
    jan = 10 * np.log10(np.mean(10 ** (np.asarray(perfil[: m * 25], np.float64).reshape(m, 25) / 10), axis=1) + 1e-12)
    vivo = jan[jan > LIMIAR_SILENCIO_DB]
    return float(np.median(vivo)) if len(vivo) else None


def _corpo(perfil, a: float, b: float, tipico: float | None) -> bool:
    """[a, b] é corpo da música: nível perto do típico e sem pausa (nenhum 0,25 s quase mudo)."""
    if perfil is None or tipico is None:
        return True
    n = _nivel(perfil, a, b)
    if n is None or n < tipico - 6.0:
        return False
    return all((_nivel(perfil, t, t + 0.25) or -99) >= tipico - 15.0 for t in np.arange(a, b - 0.2, 0.25))


def _dif_nivel(perfil, saida: float, entrada: float) -> float:
    """dB entre os NIVEL_JANELA s antes de `saida` (o fim de uma volta) e os depois de `entrada` (o começo da outra)."""
    a = _nivel(perfil, saida - NIVEL_JANELA, saida)
    b = _nivel(perfil, entrada, entrada + NIVEL_JANELA)
    return abs(a - b) if a is not None and b is not None else 0.0


def plano_laco(dur: float, total: float, batidas: list | None = None, s0: float = 0.0,
               s1: float | None = None, perfil=None) -> dict:
    """Como a música vira laço (a MESMA conta para o render e para ritmo.batidas_no_video).
    - a 1ª volta toca de `a0` (fim do silêncio do começo) até `corte`; as seguintes, de `o` até `corte`;
    - cada volta entra com uma transição de `L` s por cima do fim da anterior (potência constante);
    - com batida clara: a volta seguinte pula a introdução (começa em b0 - L) e a transição TERMINA na batida b_j da
      anterior, exatamente quando a 1ª batida (b0) da nova volta toca: a grade de batidas não quebra (período b_j - b0);
    - sem batida: de s0 a s1 (sem o silêncio das pontas), transição curta fixa.
    Devolve {n, a0, o, corte, L, P, V: [início de cada volta no vídeo], alinhado}."""
    dur = float(dur)
    s1 = min(float(s1), dur) if s1 else dur
    s0 = max(0.0, min(float(s0 or 0.0), s1 - 0.2))
    util = s1 - s0
    L = xfade_loop(util)
    base = {"a0": s0, "L": L, "alinhado": False}
    if util <= 0.2 or util >= total - 1e-6:
        return dict(base, n=1, o=s0, corte=s1, P=None, V=[0.0])
    o, corte, alinhado = s0, s1, False
    minimo = max(0.6 * util, 2.0)        # alinhar nunca pode jogar fora muito da música
    b = sorted(float(x) for x in (batidas or []) if s0 <= float(x) <= s1)
    if len(b) >= 8 and util > 1.0:
        # par (batida de entrada b_i, batida de saída b_j): a volta nova toca b_i junto com b_j da anterior. Escolhe
        # o laço mais longo cujo nível dos 2 s depois de b_i combina (até 3 dB) com o dos 2 s antes de b_j; sem par
        # assim, o de menor diferença. A introdução fica de fora a partir da 2ª volta.
        melhor, tip = None, _tipico(perfil)
        for bi in b[: max(1, len(b) // 3)]:
            o_b = max(bi - L, s0)
            entra_ok = _corpo(perfil, bi, bi + NIVEL_JANELA, tip)
            for bj in reversed(b):
                c = bj - bi + o_b + L
                if c > s1 + 1e-6:
                    continue
                per = bj - bi
                if per < minimo:
                    break
                dif = _dif_nivel(perfil, bj, bi)
                bom = dif <= NIVEL_MAX_DIF and entra_ok and _corpo(perfil, bj - NIVEL_JANELA, bj, tip)
                chave = (bom, per if bom else -dif)
                if melhor is None or chave > melhor[0]:
                    melhor = (chave, o_b, c)
                if bom:
                    break                        # o mais longo para esta entrada
        if melhor is not None:
            o, corte, alinhado = melhor[1], melhor[2], True
    elif perfil is not None and util > 4.0:
        # sem batida: a volta nova entra num ponto (a cada 0,1 s, no 1º terço) com o nível do fim da faixa
        melhor = None
        for g in np.arange(s0, s0 + util / 3, 0.1):
            if s1 - L - g < minimo:
                break
            dif = _dif_nivel(perfil, s1, g + L)
            if melhor is None or dif < melhor[0] - 0.5:
                melhor = (dif, float(g))
            if dif <= 1.0:
                break
        if melhor is not None:
            o = round(melhor[1], 2)
    P = corte - L - o
    if P <= 0.1:
        return dict(base, n=1, o=s0, corte=s1, P=None, V=[0.0])
    V = [0.0, corte - s0 - L]
    while V[-1] + (corte - o) < total and len(V) < 80:
        V.append(V[-1] + P)
    return dict(base, n=len(V), o=round(o, 4), corte=round(corte, 4), P=round(P, 4), V=[round(v, 4) for v in V],
                alinhado=alinhado)


def ponto_loop_batida(dur: float, batidas: list | None) -> float | None:
    """Período do laço alinhado à batida (b_j - b_0), ou None (sem batida que sirva)."""
    pl = plano_laco(dur, float("inf"), batidas)
    return pl["P"] if pl["alinhado"] else None


def periodo_loop(dur: float, batidas: list | None = None) -> float:
    """De quanto em quanto tempo a música recomeça no vídeo (a volta seguinte começa durante a transição)."""
    pl = plano_laco(dur, float("inf"), batidas)
    return pl["P"] if pl["P"] is not None else float(dur) - xfade_loop(dur)


def voltas_musica(dur: float, total: float, batidas: list | None = None) -> int:
    """Quantas cópias da música cobrem `total` s com as transições (1 = não precisa repetir)."""
    if dur <= 0.2 or dur >= total + 0.05:
        return 1
    return plano_laco(dur, total, batidas)["n"]


# ---------- sons e músicas que a pessoa pôs (Destaq Cut) ----------
# Tudo é lido aos poucos (um ffmpeg por som, só enquanto ele toca), somado em blocos e gravado num FLAC só. A memória
# não depende da quantidade nem da duração, e o ffmpeg final recebe uma entrada em vez de dezenas.
SR_JUNTAR = 48000
BLOCO_JUNTAR = SR_JUNTAR * 2                # quadros por vez (2 s)
FOLGA_JUNTAR_DB = 24.0                      # gravado 24 dB mais baixo e devolvido no filtro: a soma nunca satura
ENTRA_ITEM, SAI_ITEM = 0.005, 0.08          # curto na entrada: o ataque do som não pode sumir
CURTINHO, ENTRA_CURTINHO = 0.3, 0.001       # "pop" e cliques: o pico vem nos primeiros ms, 5 ms já tiravam 1,6 dB
AVISO_SONS = "Os sons e as músicas que você colocou não entraram neste vídeo. Tente gerar de novo."
ENTRA_PEDACO, SAI_PEDACO = 0.4, 0.8         # pontas da música por pedaço
ENTRA_GERAL, SAI_GERAL = 0.8, 1.5           # as mesmas pontas de sempre da música do vídeo todo
# O filtro de sempre passa a curva (mono) para estéreo e a música perde 3 dB; aqui também, para "médio" soar igual no
# vídeo todo e num pedaço.
CURVA_DB = -10 * math.log10(2)


def trocar_arquivo(origem, destino) -> None:
    """os.replace que espera até ~3 s quando o Windows segura o arquivo (antivírus, indexador, player), como
    config.gravar_atomico."""
    for tentativa in range(25):
        try:
            os.replace(origem, destino)
            return
        except PermissionError:
            if tentativa == 24:
                raise
            time.sleep(min(0.02 * (tentativa + 1), 0.25))


def apagar_sobra(caminho) -> None:
    """Apaga um arquivo de trabalho; preso no Windows, tenta por ~1 s e deixa para a limpeza da pasta."""
    for tentativa in range(10):
        try:
            os.unlink(caminho)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.02 * (tentativa + 1))


def _abrir_pcm(arquivo: str, af: str, estereo: bool) -> tuple:
    """(processo do ffmpeg, canais): 48 kHz em float pela saída. O formato AU conta quantos canais vêm: o som mono é
    copiado inteiro para os dois lados aqui (o ffmpeg tiraria 3 dB e a prévia, que não tira, soaria mais alta).
    estereo: do jeito do filtro de sempre, com a perda (só a música do vídeo todo)."""
    layouts = "stereo" if estereo else "mono|stereo"
    proc = subprocess.Popen([midia.FFMPEG, "-v", "error", "-nostdin", "-threads", "1", "-i", str(arquivo), "-map",
                             "0:a:0", "-af", af.format(layouts=layouts), "-c:a", "pcm_f32be", "-f", "au", "-"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                            creationflags=midia._FLAGS)
    cab = proc.stdout.read(24)                              # ".snd", onde começa o som, tamanho, tipo, taxa, canais
    if len(cab) < 24:
        return proc, 2
    proc.stdout.read(max(int.from_bytes(cab[4:8], "big") - 24, 0))
    return proc, int.from_bytes(cab[20:24], "big")


def _quadros(dados: bytes, canais: int) -> np.ndarray:
    x = np.frombuffer(dados[: len(dados) // (4 * canais) * 4 * canais], ">f4").astype(np.float32).reshape(-1, canais)
    return np.repeat(x, 2, axis=1) if canais == 1 else x


class _Curto:
    """Som curto que se repete muitas vezes: decodificado uma vez só e guardado (até CURTO_MAX s = ~12 MB)."""

    def __init__(self, arquivo, estereo: bool):
        self.arquivo, self.estereo, self.pcm = str(arquivo), estereo, None

    def pedaco(self, comeco: float, dur: float, vigia) -> np.ndarray:
        if self.pcm is None:
            proc, canais = _abrir_pcm(self.arquivo, "aresample=48000,aformat=sample_fmts=flt:channel_layouts={layouts}",
                                      self.estereo)
            vigia.procs.append(proc)
            self.pcm = _quadros(proc.stdout.read(), canais)
            proc.stdout.close()
            proc.wait()
            vigia.batida()
        return self.pcm[int(round(comeco * SR_JUNTAR)):int(round((comeco + dur) * SR_JUNTAR))]


CURTO_MAX = 30.0


class _Fonte:
    """Um som lido aos poucos (48 kHz, estéreo), com o ganho e as pontas suaves aplicados. `em` e `dur` em s. curto: o
    som já na memória (_Curto), para não abrir um ffmpeg por volta."""

    def __init__(self, arquivo, em: float, comeco: float, dur: float, ganho: float = 1.0, entra: float = 0.0,
                 sai: float = 0.0, com_imagem: bool = False, estereo: bool = False, curto: _Curto | None = None):
        self.arquivo, self.comeco, self.dur, self.ganho = str(arquivo), max(float(comeco), 0.0), float(dur), ganho
        self.ini = int(round(max(float(em), 0.0) * SR_JUNTAR))
        self.n_entra, self.n_sai = int(entra * SR_JUNTAR), int(sai * SR_JUNTAR)
        self.com_imagem, self.estereo, self.curto, self.canais = com_imagem, estereo, curto, 2
        self.proc, self.buf, self.pos, self.lido, self.acabou = None, np.zeros((0, 2), np.float32), 0, False, False

    def _abrir(self, vigia) -> None:
        if self.curto:
            self.proc, self.lido = False, True
            self.buf = self.curto.pedaco(self.comeco, self.dur, vigia)
            return
        # som de clipe que começa depois da imagem mantém o atraso (first_pts): a boca e o som ficam juntos
        ritmo_ok = ":async=1:first_pts=0" if self.com_imagem else ""
        af = (f"aresample=48000{ritmo_ok},aformat=sample_fmts=flt:channel_layouts={{layouts}},"
              f"atrim=start={self.comeco:.4f}:end={self.comeco + self.dur:.4f}")
        self.proc, self.canais = _abrir_pcm(self.arquivo, af, self.estereo)
        vigia.procs.append(self.proc)

    def ler(self, n: int, vigia) -> np.ndarray:
        """Próximos `n` quadros (menos no fim). Olha a saída suave adiante para saber onde o som acaba."""
        if self.proc is None:
            self._abrir(vigia)
        falta = n + self.n_sai - len(self.buf)
        if falta > 0 and not self.lido:
            dados = self.proc.stdout.read(falta * 4 * self.canais)
            vigia.batida()
            self.lido = len(dados) < falta * 4 * self.canais
            novo = _quadros(dados, self.canais)
            self.buf = np.concatenate([self.buf, novo]) if len(self.buf) else novo
        if self.pos == 0 and self.lido and len(self.buf) < CURTINHO * SR_JUNTAR and self.comeco == 0:
            self.n_entra = min(self.n_entra, int(ENTRA_CURTINHO * SR_JUNTAR))
        y = self.buf[:n] * self.ganho
        i = self.pos + np.arange(len(y))
        if self.n_entra and self.pos < self.n_entra:
            y = y * np.sin(np.pi / 2 * np.minimum(i / self.n_entra, 1.0))[:, None]
        if self.n_sai and self.lido:
            total = self.pos + len(self.buf)
            sai = max(min(self.n_sai, total // 3), 1)
            y = y * np.sin(np.pi / 2 * np.clip((total - i) / sai, 0.0, 1.0))[:, None]
        self.buf = self.buf[n:].copy()          # copy: não segura o bloco anterior na memória
        self.pos += len(y)
        self.acabou = self.lido and not len(self.buf)
        return y

    def fechar(self) -> None:
        self.acabou, self.buf = True, np.zeros((0, 2), np.float32)
        if self.proc:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.stdout.close()
            self.proc.wait()


def _voltas_do_pedaco(arquivo: str, ini: float, fim: float, comeco: float = 0.0, batidas: list | None = None,
                      estereo: bool = False) -> list:
    """Fontes que cobrem [ini, fim] com a música a partir de `comeco`: a 1ª volta sai de lá; as seguintes seguem o
    plano_laco da faixa inteira (na batida quando há), para não repetir só o restinho do fim."""
    total, dur = fim - ini, duracao_som(arquivo)
    if dur <= 0:
        raise ValueError("a faixa não abriu")
    s0, s1, perfil = perfil_som(arquivo) or (0.0, dur, None)
    a = comeco if s0 < comeco < s1 - 0.5 else s0
    if s1 - a >= total:
        return [_Fonte(arquivo, ini, a, total, estereo=estereo)]
    if batidas is None:
        try:
            from . import ritmo
            batidas = batidas_para_laco(ritmo.analisar(arquivo))
        except Exception:  # noqa: BLE001  (sem batida: transição curta fixa)
            batidas = None
    pl = plano_laco(dur, float("inf"), batidas, s0, s1, perfil)
    if pl["P"] is None:
        return [_Fonte(arquivo, ini, a, min(s1 - a, total), estereo=estereo)]
    curto = _Curto(arquivo, estereo) if dur <= CURTO_MAX else None
    L, fontes, em = pl["L"], [], ini
    corte = pl["corte"] if a < pl["corte"] - 1.0 else s1
    while em < fim - 0.02:
        ultima = em + (corte - a) >= fim
        fontes.append(_Fonte(arquivo, em, a, min(corte - a, fim - em), entra=L if fontes else 0.0,
                             sai=0.0 if ultima else L, estereo=estereo, curto=curto))
        em += corte - a - L
        a, corte = pl["o"], pl["corte"]
    return fontes


class _Pedaco:
    """Uma música entre `ini` e `fim`, com as pontas suaves e o quanto ela faz as de baixo saírem."""

    def __init__(self, fontes: list, ini: float, fim: float, ganho_db: float, entra: float, sai: float,
                 reta: bool = False):
        self.fontes, self.ganho, self.reta = fontes, 10 ** (ganho_db / 20), reta
        self.a, self.b = int(round(ini * SR_JUNTAR)), int(round(fim * SR_JUNTAR))
        self.n_e = max(min(int(entra * SR_JUNTAR), (self.b - self.a) // 3), 1)
        self.n_s = max(min(int(sai * SR_JUNTAR), (self.b - self.a) // 3), 1)

    def curva(self, i: np.ndarray) -> np.ndarray:
        """0 a 1, potência constante: enquanto esta sobe, a de baixo desce por raiz(1 - curva²). reta: pontas em linha
        reta, como as da música do vídeo todo sempre foram."""
        e, s = np.clip((i - self.a) / self.n_e, 0.0, 1.0), np.clip((self.b - i) / self.n_s, 0.0, 1.0)
        return e * s if self.reta else np.sin(np.pi / 2 * e) * np.sin(np.pi / 2 * s)


def _ler_envelope(caminho: str | None):
    """(ganho por amostra, amostras por s) do WAV de envelope_ducking; None sem ele."""
    if not caminho:
        return None
    with wave.open(str(caminho), "rb") as w:
        curva = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        return curva * 10 ** (CURVA_DB / 20), w.getframerate()


def _curva_do_bloco(env: tuple, i: np.ndarray) -> np.ndarray:
    """A curva que abaixa a música, nos quadros `i` (seguidos)."""
    curva, sr = env
    x = i * (sr / SR_JUNTAR)
    k = min(int(x[0]), len(curva) - 1)
    parte = curva[k:int(x[-1]) + 3]
    return np.interp(x, np.arange(k, k + len(parte)), parte).astype(np.float32)


def _somar(alvo: np.ndarray, b: int, fontes: list, vigia) -> bool:
    """Soma em `alvo` (que começa no quadro `b`) o que cada fonte toca neste bloco. True se alguma tocou."""
    tocou = False
    while fontes and fontes[0].acabou:
        fontes.pop(0)
    for f in fontes:                         # em ordem de entrada
        if f.ini >= b + len(alvo):
            break
        if f.acabou:
            continue
        p = max(f.ini - b, 0)
        y = f.ler(len(alvo) - p, vigia)
        alvo[p:p + len(y)] += y
        tocou = tocou or bool(len(y))
        if f.acabou:
            f.fechar()
    return tocou


def juntar_sons(saida: Path, total: float, itens: list, musicas: list, envelope: str | None = None,
                geral: tuple | None = None, avisos: list | None = None, fundos: list = ()) -> Path:
    """Mistura `itens` [(arquivo, t, dur, ganho_db, começo)] e `musicas` [(arquivo, ganho_db, ini, fim, começo)] num
    FLAC de `total` s, FOLGA_JUNTAR_DB mais baixo. geral = (arquivo, ganho_db, batidas): a música do vídeo todo, que sai
    enquanto um pedaço toca e volta depois. UMA curva só (envelope) abaixa a soma das músicas nas falas; os itens não.
    Pedaço em cima de pedaço: o último da lista fica no lugar. fundos [(arquivo, ganho_db, ini, fim)]: som que se repete
    e não abaixa na fala. Som que não abre fica de fora, com aviso."""
    avisos = avisos if avisos is not None else []
    sons, pedacos = [], []
    for arq, t, dur, ganho_db, comeco in itens:
        t, dur = max(float(t), 0.0), min(float(dur), total - max(float(t), 0.0))
        if dur > 0.01:
            sons.append(_Fonte(arq, t, comeco, dur, 10 ** (float(ganho_db) / 20), ENTRA_ITEM, SAI_ITEM, True))
    if geral:
        try:
            fontes = _voltas_do_pedaco(geral[0], 0.0, total, 0.0, geral[2] or [], estereo=True)
        except Exception:  # noqa: BLE001  (sem a duração: uma volta só, como no filtro de sempre)
            fontes = [_Fonte(geral[0], 0.0, 0.0, total, estereo=True)]
        pedacos.append(_Pedaco(fontes, 0.0, total, geral[1], ENTRA_GERAL, SAI_GERAL, reta=True))
    for arq, ganho_db, ini, fim, comeco in musicas:
        ini, fim = max(float(ini), 0.0), min(float(fim), total)
        if fim - ini < 0.1:
            continue
        try:
            fontes = _voltas_do_pedaco(str(arq), ini, fim, float(comeco or 0.0))
        except Exception:  # noqa: BLE001
            avisos.append("Uma das músicas não abriu neste PC e ficou de fora.")
            continue
        pedacos.append(_Pedaco(fontes, ini, fim, float(ganho_db), ENTRA_PEDACO, SAI_PEDACO))
    env = _ler_envelope(envelope) if pedacos else None
    voltas = []
    for arq, ganho_db, ini, fim in fundos:
        ini, fim = max(float(ini), 0.0), min(float(fim), total)
        try:
            fontes = _voltas_do_pedaco(str(arq), ini, fim, 0.0, []) if fim - ini >= 0.1 else []
        except Exception:  # noqa: BLE001
            avisos.append("Um dos sons não abriu neste PC e ficou de fora.")
            continue
        for f in fontes:
            f.ganho = 10 ** (float(ganho_db) / 20)
        if fontes:
            fontes[0].n_entra = fontes[0].n_entra or int(ENTRA_ITEM * SR_JUNTAR)
            fontes[-1].n_sai = fontes[-1].n_sai or int(SAI_ITEM * SR_JUNTAR)
        voltas += fontes
    fim_som = max([f.ini + int(f.dur * SR_JUNTAR) for f in sons + voltas] + [p.b for p in pedacos] + [SR_JUNTAR // 10])
    todas = sorted(sons + voltas, key=lambda f: f.ini)
    fila, por_pedaco = list(todas), [(p, list(p.fontes)) for p in pedacos]
    n_total = min(fim_som, int(math.ceil(total * SR_JUNTAR)))
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    parcial = saida.with_name(saida.stem + ".parcial" + saida.suffix)
    baixa = 10 ** (-FOLGA_JUNTAR_DB / 20)
    enc = subprocess.Popen([midia.FFMPEG, "-v", "error", "-y", "-f", "f32le", "-ar", str(SR_JUNTAR), "-ac", "2", "-i",
                            "pipe:0", "-c:a", "flac", "-sample_fmt", "s32", "-compression_level", "0", str(parcial)],
                           stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=midia._FLAGS)
    vigia = midia.Vigia([enc], parado=120.0)
    ok = False
    try:
        for b in range(0, n_total, BLOCO_JUNTAR):
            n = min(BLOCO_JUNTAR, n_total - b)
            soma = np.zeros((n, 2), np.float32)
            _somar(soma, b, fila, vigia)
            vivos = [(p, fontes) for p, fontes in por_pedaco if p.a < b + n and p.b > b]
            if vivos:
                i = b + np.arange(n)
                curvas = [p.curva(i) for p, _ in vivos]
                mus = np.zeros((n, 2), np.float32)
                for k, (p, fontes) in enumerate(vivos):
                    uma = np.zeros((n, 2), np.float32)
                    if not _somar(uma, b, fontes, vigia):
                        continue
                    g = curvas[k] * p.ganho
                    for c in curvas[k + 1:]:                # quem está por cima faz esta sair e voltar
                        g = g * np.sqrt(np.maximum(1.0 - c * c, 0.0))
                    mus += uma * g[:, None].astype(np.float32)
                if env is not None:
                    mus *= _curva_do_bloco(env, i)[:, None]
                soma += mus
            enc.stdin.write(np.clip(soma * baixa, -1.0, 1.0).astype("<f4").tobytes())
            vigia.batida()
        enc.stdin.close()
        ok = enc.wait() == 0 and not vigia.motivo
    finally:
        vigia.parar()
        for f in todas + [f for p in pedacos for f in p.fontes]:
            f.fechar()
        if enc.poll() is None:
            enc.kill()
            enc.wait()
        if not ok:
            apagar_sobra(parcial)
    if not ok:
        raise RuntimeError(vigia.motivo or "não deu para gravar os sons juntos")
    mudos, passou = 0, 0
    for f in sons:
        if f.proc is not None and not f.pos:
            d = duracao_som(f.arquivo) if f.comeco > 0 else 0.0
            passou, mudos = passou + (0 < d <= f.comeco + 0.05), mudos + (not 0 < d <= f.comeco + 0.05)
    if passou:
        avisos.append("Um dos sons ficou de fora: ele é mais curto do que o ponto de começo escolhido.")
    if any(all(not f.pos for f in p.fontes) for p in pedacos):
        avisos.append("Uma das músicas não abriu neste PC e ficou de fora.")
    if mudos:
        avisos.append("Um dos sons não abriu neste PC e ficou de fora." if mudos == 1
                      else f"{mudos} sons não abriram neste PC e ficaram de fora.")
    try:
        trocar_arquivo(parcial, saida)
    except OSError:
        apagar_sobra(parcial)
        raise
    return saida


class Mistura:
    """Efeitos sonoros e música que entram por cima da voz já limpa e normalizada.
    Vai no último ffmpeg (depois do DeepFilterNet, que apagaria tudo isso).
    `itens` e `musicas` (Destaq Cut) viram UM arquivo pronto antes (ver juntar_sons): 40 sons e 8 músicas custam uma
    entrada só, sem estourar a memória nem o limite da linha de comando do Windows. Sem eles, nada muda."""

    def __init__(self, total: float, pasta=None):
        self.total = total
        self.sfx = []          # [(tempo, nome)]
        self.musica = None     # (arquivo, ganho_db, envelope_wav)
        self.extras = []       # som de meme: [(arquivo, tempo, duração, ganho_db)]
        self.bipes = []        # dado pessoal na fala: [(ini, fim)] com bipe de 1 kHz
        self.batidas = None    # 1.6.2: batidas da música (laço na batida); None = transição curta fixa
        self.itens = []        # sons que a pessoa pôs: [(arquivo, tempo, duração, ganho_db, começo no arquivo)]
        self.musicas = []      # música por pedaço: [(arquivo, ganho_db, início, fim, começo na faixa)]
        self.fundos = []       # som que se repete ("o vídeo todo"): [(arquivo, ganho_db, início, fim)]
        self.baixar_voz = None  # WAV de envelope_original: abaixa o som do vídeo por baixo da narração gravada
        self.envelope = None   # WAV de envelope_ducking para `musicas` quando não há `musica` (que já traz o dela)
        self.pasta = pasta     # onde fica o arquivo pronto; None = pasta temporária que some sozinha
        self.avisos = []       # sons que ficaram de fora (texto para a pessoa)
        self._pronto = None    # (o que foi juntado, arquivo ou None)

    def arquivo_novo(self, nome: str, ext: str) -> Path:
        """Arquivo de trabalho só desta mistura (nome único), apagado quando ela não é mais usada."""
        if self.pasta is None:
            from . import config
            (config.DADOS / "tmp").mkdir(parents=True, exist_ok=True)      # Regra 0: nunca no TEMP do Windows
            self._tmp = tempfile.TemporaryDirectory(dir=config.DADOS / "tmp", prefix="som_", ignore_cleanup_errors=True)
            self.pasta = self._tmp.name
        pasta = Path(self.pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        for velho in pasta.glob(f"{nome}_*"):               # sobra de um vídeo interrompido (queda de energia)
            try:
                if time.time() - velho.stat().st_mtime > 24 * 3600:
                    velho.unlink()
            except OSError:
                pass
        novo = pasta / f"{nome}_{uuid.uuid4().hex[:10]}{ext}"
        weakref.finalize(self, apagar_sobra, str(novo))
        return novo

    def vazia(self) -> bool:
        return not (self.sfx or self.musica or self.extras or self.bipes or self.itens or self.musicas
                    or self.fundos or self.baixar_voz)

    def _por_cima(self) -> str | None:
        """Arquivo com `itens`, `fundos` e `musicas` já misturados (feito uma vez); None sem eles ou se não deu."""
        if not self.itens and not self.musicas and not self.fundos:
            return None
        chave = repr((self.total, self.itens, self.fundos, self.musicas, self.envelope, self.musica, self.batidas))
        if self._pronto and self._pronto[0] == chave:
            return self._pronto[1]
        saida = None
        try:
            env = self.envelope or (self.musica[2] if self.musica else None)
            geral = (self.musica[0], self.musica[1], self.batidas) if self.musica and self.musicas else None
            saida = str(juntar_sons(self.arquivo_novo("som_por_cima", ".flac"), self.total, self.itens, self.musicas,
                                    env, geral, self.avisos, self.fundos))
        except Exception:  # noqa: BLE001  (som com problema não impede o vídeo)
            self.avisos.append(AVISO_SONS)
        self._pronto = (chave, saida)
        return saida

    def _musica_na_receita(self) -> bool:
        """A música do vídeo todo entra pelo filtro de sempre? (com `musicas`, ela já vai no arquivo pronto)."""
        return bool(self.musica) and not (self.musicas and self._por_cima())

    def entradas(self) -> list:
        args = []
        for nome in self._nomes_sfx():
            args += ["-i", str(sfx.caminho(ARQUIVO_SFX.get(nome, nome)))]
        for arq, _, dur, _ in self.extras:
            args += ["-t", f"{dur + 0.05:.3f}", "-i", str(arq)]
        if self._por_cima():
            args += ["-i", self._por_cima()]
        if self.baixar_voz:
            args += ["-i", str(self.baixar_voz)]
        if self._musica_na_receita():
            args += ["-i", self.musica[0]] * self._voltas() + ["-i", self.musica[2]]
        return args

    def _dur_musica(self) -> float:
        if getattr(self, "_dur_mus", None) is None or self._dur_mus[0] != self.musica[0]:
            self._dur_mus = (self.musica[0], duracao_som(self.musica[0]))   # 0 = uma volta só, sem repetir
        return self._dur_mus[1]

    def _plano(self) -> dict | None:
        """plano_laco da música (com o silêncio das pontas tirado); None sem duração."""
        d = self._dur_musica()
        if d <= 0:
            return None
        pf = perfil_som(self.musica[0]) or (0.0, d, None)
        return plano_laco(d, self.total, self.batidas, pf[0], pf[1], pf[2])

    def _voltas(self) -> int:
        pl = self._plano()
        return pl["n"] if pl else 1

    def _nomes_sfx(self) -> list:
        return [n for n in dict.fromkeys(n for _, n in self.sfx) if sfx.caminho(ARQUIVO_SFX.get(n, n))]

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
        for j, (_, t, dur, ganho) in enumerate(self.extras):    # som do meme: entra em 120 ms, sai em 150 ms
            ms = int(round(max(t, 0) * 1000))
            linhas.append(f"[{k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                          f"atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,volume={ganho:.2f}dB,afade=t=in:st=0:d=0.12,"
                          f"afade=t=out:st={max(dur - 0.15, 0):.3f}:d=0.15,adelay={ms}|{ms}[sm{j}]")
            rot.append(f"[sm{j}]")
            k += 1
        if self._por_cima():
            linhas.append(f"[{k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                          f"volume={FOLGA_JUNTAR_DB:.2f}dB[cima]")
            rot.append("[cima]")
            k += 1
        if self.baixar_voz:                 # curva estéreo (sem perda) e mais longa que o vídeo (não corta o fim)
            linhas.append(f"{base}aformat=sample_fmts=fltp:channel_layouts=stereo,aresample=48000[voz0];"
                          f"[{k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[vozenv];"
                          "[voz0][vozenv]amultiply[voz1]")
            rot[0] = "[voz1]"
            k += 1
        if self.bipes:          # 1 kHz a -20 dBFS, com rampa de 10 ms nas pontas (sem estalo)
            env = "+".join(f"clip((t-{a:.3f})/0.01,0,1)*clip(({b:.3f}-t)/0.01,0,1)" for a, b in self.bipes)
            linhas.append(f"aevalsrc=exprs='0.1*sin(2*PI*1000*t)*({env})':s=48000:d={T:.3f},"
                          f"aformat=sample_fmts=fltp:channel_layouts=stereo[bipe]")
            rot.append("[bipe]")
        if self._musica_na_receita():
            _, ganho, _ = self.musica
            fim = max(T - 1.5, 0.0)
            pl = self._plano()
            n = pl["n"] if pl else 1
            fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
            if n == 1:
                ini = f",atrim=start={pl['a0']:.4f},asetpts=PTS-STARTPTS" if pl and pl["a0"] > 0 else ""
                linhas.append(f"[{k}:a]{fmt}{ini}[musb]")
            else:                       # cada volta entra por cima do fim da anterior (sem estalo, na batida)
                for j in range(n):
                    a = pl["a0"] if j == 0 else pl["o"]
                    linhas.append(f"[{k + j}:a]{fmt},atrim=start={a:.4f}:end={pl['corte']:.4f},"
                                  f"asetpts=PTS-STARTPTS[mv{j}]")
                atual = "[mv0]"
                for j in range(1, n):
                    linhas.append(f"{atual}[mv{j}]acrossfade=d={pl['L']:.3f}:c1=qsin:c2=qsin[mx{j}]")
                    atual = f"[mx{j}]"
                linhas.append(f"{atual}anull[musb]")
            linhas.append(f"[musb]atrim=0:{T:.3f},asetpts=PTS-STARTPTS,volume={ganho:.2f}dB,"
                          f"afade=t=in:st=0:d=0.8,afade=t=out:st={fim:.3f}:d=1.5[mus0]")
            k += n - 1
            linhas.append(f"[{k + 1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                          f"apad=whole_dur={T:.3f},atrim=0:{T:.3f}[musenv]")
            linhas.append("[mus0][musenv]amultiply[mus]")
            rot.append("[mus]")
        linhas.append("".join(rot) + f"amix=inputs={len(rot)}:normalize=0:duration=first,"
                      f"alimiter=limit=0.75:level=disabled:latency=1,aresample=48000[{saida}]")   # -2,5 dBFS: pico real ≤ -1,5 dBTP
        return ";".join(linhas)


DUCK_MUSICA_DB = 8.0           # quanto a música desce enquanto ele fala


def ganho_musica(lufs: float, abaixo: float, cfg: dict, voz_lufs: float = -14.0) -> float:
    """Ganho (dB) da música nas pausas, para ela ficar `abaixo` LU da voz durante a fala. cfg: "musica_ajuste_pct"."""
    ganho = (voz_lufs - abaixo + DUCK_MUSICA_DB) - lufs
    ganho += ajuste_musica_db(cfg)                     # 1.6.1 (M1): ajuste fino do lote em % (+30% = +2,3 dB)
    return float(min(max(ganho, -40.0), 12.0))


def ajuste_musica_db(cfg: dict) -> float:
    """"Ajuste fino" do volume da música em % (-50 a +100; 0 = como o nível escolhido) em dB de amplitude."""
    try:
        pct = float(cfg.get("musica_ajuste_pct") or 0)
    except (TypeError, ValueError):
        return 0.0
    pct = min(max(pct, -50.0), 100.0)
    return 20 * math.log10(1 + pct / 100)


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
    ganho = ganho_musica(lufs, abaixo, cfg, voz_lufs)   # nível da música nas pausas
    env = envelope_ducking(falas, mist.total, str(pasta / "musica_envelope.wav"), duck_db=-DUCK_MUSICA_DB)
    mist.musica = (arq, ganho, env)
    mist.batidas = None
    try:            # 1.6.2: laço na batida (só quando a música precisa repetir; análise em cache no D:)
        d = mist._dur_musica()
        if 0 < d < mist.total:
            from . import ritmo
            mist.batidas = batidas_para_laco(ritmo.analisar(arq))
    except Exception:  # noqa: BLE001  (sem batida: transição curta fixa)
        mist.batidas = None
    return True


# ---------- memes e comentários automáticos (sem IA) ----------
# Gatilhos claros na fala -> etiqueta da biblioteca de memes. Valem para qualquer canal: só expressões comuns do
# português falado. Dinheiro vem do achar_dinheiro (valor dito), risada das reações detectadas no áudio.
GATILHOS_MEME = {
    "fail": ["errei", "vacilei", "deu ruim", "puta que pariu", "putz", "que burro", "fiz besteira", "ferrou",
             "lascou", "fudeu", "fodeu", "me ferrei", "perdi"],
    "vergonha": ["que vergonha", "vergonha", "mico", "que mico", "passei vergonha"],
    "raiva": ["nao toca nada", "que raiva", "odio", "palhacada", "sacanagem", "absurdo", "tomar banho",
              "nao aguento", "estressado", "irritado"],
    "choque": ["caraca", "caramba", "meu deus", "ce e louco", "voce e louco", "que isso", "mano do ceu",
               "nao acredito", "surreal", "inacreditavel"],
    "vitoria": ["consegui", "bati a meta", "batemos a meta", "bateu a meta", "conseguimos", "deu certo"],
}
PRIORIDADE_MEME = {"dinheiro": 3, "fail": 2, "vergonha": 2, "raiva": 2, "choque": 2, "vitoria": 2, "risada": 1}
# a etiqueta procurada na biblioteca (a primeira que tiver meme aprovado ganha)
ETIQUETAS_MEME = {"dinheiro": ["dinheiro", "vitoria"], "fail": ["fail", "vergonha"], "vergonha": ["vergonha", "fail"],
                  "raiva": ["raiva"], "choque": ["choque"], "vitoria": ["vitoria"], "risada": ["risada"]}


def gatilhos_meme(palavras: list, reacoes: list | None = None) -> list:
    """[(tempo_fim_do_gatilho, tipo)] no tempo do vídeo. tipo: dinheiro | fail | vergonha | raiva | choque | vitoria
    | risada. palavras: [(ini, fim, texto, ...)]."""
    out = []
    pal = [(float(w[0]), float(w[1]), str(w[2])) for w in palavras]
    for t, _ in achar_dinheiro(palavras):
        fim = next((b for a, b, _ in pal if a >= t - 1e-3), t + 0.4)
        prox = [b for a, b, p in pal if t <= a <= t + 2.0 and _MOEDA.match(p)]   # "300 reais": termina no "reais"
        out.append((max([fim] + prox), "dinheiro"))
    toks = [(_norm(p), a, b) for a, b, p in pal]
    for tipo, frases in GATILHOS_MEME.items():
        for fr in frases:
            e = fr.split()
            for i in range(len(toks) - len(e) + 1):
                if all(toks[i + k][0] == e[k] for k in range(len(e))):
                    out.append((toks[i + len(e) - 1][2], tipo))
    for r0, r1 in reacoes or []:
        if r1 - r0 >= 0.8:
            out.append((float(r1), "risada"))
    return sorted(out)


# Comentário do narrador SEM IA: moldes curtos, um por gatilho claro. Sem emoji (o libass desenha um quadrado).
# Os de dinheiro e km só aparecem quando a fala tem valor/km de verdade (achar_dinheiro/achar_numeros).
MOLDES_COMENTARIO = {
    "dinheiro": ["Vale a pena?", "Compensou?", "E aí, compensa?"],
    "km": ["Quanto rende isso?", "Rende quanto por km?"],
    "choque": ["Sério isso?", "Não acredito"],
    "fail": ["Quem nunca?", "Acontece..."],
    "vergonha": ["Quem nunca?", "Faz parte"],
    "raiva": ["Paciência...", "Dia difícil"],
    "vitoria": ["Mereceu!", "Isso aí!"],
    "risada": ["Não aguentei", "Rindo até agora"],
}


def gatilhos_comentario(palavras: list, reacoes: list | None = None, motorista: bool = True) -> list:
    """[(tempo, tipo)] para os moldes: os do meme + "km" (distância dita; só no tipo Motorista de app)."""
    out = [(t, tipo) for t, tipo in gatilhos_meme(palavras, reacoes)]
    if motorista:
        out += [(t, "km") for t, _, rot in achar_numeros(palavras) if rot == "DISTÂNCIA"]
    return sorted(out)


def escolher_molde(tipo: str, semente: str, usados: set) -> str | None:
    """Um molde do tipo que ainda não foi usado no lote (sorteio fixo por corte). None se todos já foram."""
    opcoes = [m for m in MOLDES_COMENTARIO.get(tipo, []) if m not in usados]
    if not opcoes:
        return None
    k = int(hashlib.sha1(f"{semente}|{tipo}".encode("utf-8")).hexdigest()[:8], 16) % len(opcoes)
    return opcoes[k]
