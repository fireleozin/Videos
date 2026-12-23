"""Tipo do vídeo da edição completa e narração gravada à parte (1.4.1: N1 e N2).

Dois jeitos de ter o áudio num lote de "Edição completa":
- **Áudio do próprio vídeo** (o de sempre):
  - "conversa": só as falas, sem pausas. É exatamente o comportamento da 1.4.0 (este módulo não mexe em nada);
  - "juntar" (1.7.7): todos os vídeos inteiros, na ordem da lista, com o som deles; nada é cortado nem enfeitado;
  - "vlog": as falas e, entre elas, cenas curtas sem fala (2-4 s) com imagem boa (ver com_broll).
- **Narração por cima** (um áudio separado, ex.: .m4a do celular gravado assistindo o vídeo). A narração é a linha
  do tempo mestre:
  - "montado": o vídeo já vem montado. Nada é cortado; o vídeo só acelera/desacelera um pouco (0,85-1,25x) entre
    as âncoras para cada fala cair na cena certa;
  - "bruto": gravação crua. Para cada frase da narração o app pega o trecho da gravação na ordem certa (âncoras;
    sem âncora, posição proporcional), pulando imagem escura, parada ou repetida. Sem buraco de imagem congelada;
  - "hibrido": fala na câmera + narração nos vãos. A fala da câmera tem prioridade e nunca fica embaixo da narração;
    a narração entra nos vãos sem fala, dividida nas pausas. Se não couber, avisa e oferece esticar o B-roll
    (até 25% mais lento) ou aumentar o vão (usar também a imagem mais parada do vão).

Âncoras automáticas: a fala do próprio vídeo e a narração são comparadas palavra por palavra (iguais ou parecidas,
palavras raras valem mais), escolhendo a sequência que mantém a ordem nas duas (subsequência crescente de maior
peso), e as que destoam do atraso das vizinhas saem. Sem fala no vídeo: alinha do começo, com o deslocamento manual.

Som: a narração na frente; o som original do vídeo NUNCA é zerado (padrão -8 dB, ajustável de -24 a 0 dB) e ainda
abaixa mais enquanto a narração fala (compressor por sidechain); no "hibrido" a fala da câmera volta ao volume cheio.
Volume final -14 LUFS / -1,5 dBTP. Legenda da narração no estilo "branca" (só letra branca, contorno fino e sombra,
sem tarja); a fala da câmera mantém o estilo do canal. Palavrão escondido só na legenda.

Render com memória baixa (lição do teste manual, que estourou a memória com 12 cortes num filtro só): cada pedaço
com velocidade própria vira um arquivo intermediário (busca com -ss, um de cada vez), depois junta (concat) e só
então mistura o som e grava as legendas. Tudo na pasta de trabalho do lote (no D:).

Estado do lote em <lote>/narracao.json (separado do plano.json: a tela da revisão salva o plano inteiro e não pode
desfazer o que esta tela ajustou).
"""
from __future__ import annotations

import bisect
import difflib
import json
import math
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

from . import config, midia, transcrever

TIPOS_PROPRIO = ("conversa", "vlog", "juntar")
TIPOS_NARRACAO = ("montado", "bruto", "hibrido")
TIPOS = TIPOS_PROPRIO + TIPOS_NARRACAO
NOMES = {"conversa": "Conversa", "vlog": "Vlog (fala + cenas curtas)",
         "juntar": "Só juntar os vídeos",
         "montado": "Vídeo já montado (só narração e legenda)", "bruto": "Gravação bruta + narração",
         "hibrido": "Misto (fala na câmera + narração nos vãos)"}
VEL_MIN, VEL_MAX = 0.85, 1.25          # duração na saída / duração no original (1,25 = 20% mais lento): com gente
VEL_LIVRE = (0.65, 1.6)                # trecho sem fala na câmera e sem rosto (tela do celular, estrada) aguenta mais
SILENCIO_LONGO = 3.0                   # silêncio da narração maior que isto encurta para ~1 s (parecia corte)
SILENCIO_FICA = 1.0
FALA_ANTIGA_DB = -30.0                 # fala que já estava no som do vídeo (narração antiga): quase muda
PROMPT_GIRIA = ("Vlog falado do jeito que a pessoa fala, com gíria, sem corrigir: tá, tô, pra, pro, cê, nóis, tamo, "
                "vamo que vamo, bora que bora, mano, moleque, rapaziada, véi, num sei, tá ligado, mó, caô, carai, "
                "conto, pila, corridinha.")
# coisas que aparecem na tela quando são ditas (âncora visual: a pessoa escolhe a cena com um clique)
VISIVEIS = set("""99 uber indrive indriver calculadora mercedes carregador posto gasolina etanol combustivel waze
dinamico painel shopping aeroporto pix extrato nubank faturamento quilometragem km comfort black chuteira perfume
odometro""".split())
VOLUME_PADRAO = -8.0
ORIGINAL_MAIS_BAIXO_DB = -4.0          # 1.6.2: "Som original mais baixo" (só com música de fundo)
VOLUME_MIN, VOLUME_MAX = -24.0, 0.0    # nunca zera o som original
DESLOC_MAX = 30.0
AJUSTE_MAX = 15.0
BROLL_MIN, BROLL_MAX = 2.0, 4.0        # cena sem fala no vlog
BROLL_FRACAO = 0.35                    # no máximo 35% do vídeo final sem fala (vlog)
BROLL_SEGUIDOS = 6.0                   # nunca mais que ~6 s seguidos sem fala (sem música/narração por cima)
# 1.6.3: + gravadores de Android: .3ga (AAC num contêiner 3GP), .amr (AMR-NB) e .awb (AMR-WB). O .3gp pode ser
# vídeo OU só áudio: fica fora daqui e é decidido pelo conteúdo (e_audio)
EXT_AUDIO = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".3ga", ".amr", ".awb"}
EXT_VIDEO_COM_SOM = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".3gp"}   # a narração usa só o som deles
ARQ = "narracao.json"
VERSAO = 1
# palavrões que a censura padrão do app não tem (só na legenda; o áudio fica como foi falado)
PALAVROES_EXTRA = {"fuder": "f*der", "foder": "f*der", "fudendo": "f*dendo", "fodendo": "f*dendo",
                   "porra": "p*rra", "caralho": "c*ralho", "merda": "m*rda", "puta": "p*ta", "carai": "c*rai",
                   "caraio": "c*raio", "krl": "k*l", "fudido": "f*dido", "fodido": "f*dido", "porr": "p*rr"}


# ---------------------------------------------------------------- utilidades
def _num(v, padrao: float = 0.0) -> float:
    try:
        x = float(v)
        return x if math.isfinite(x) else padrao
    except (TypeError, ValueError):
        return padrao


def _limitar(x: float, a: float, b: float) -> float:
    return max(a, min(b, x))


def duracao(caminho: str) -> float:
    """Duração de qualquer mídia (áudio sozinho também: o midia.info exige imagem)."""
    r = midia.rodar([midia.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of",
                     "default=nw=1:nk=1", str(caminho)], timeout=60)
    return _num(r.stdout.decode("utf-8", "replace").strip())


def tem_audio(caminho: str) -> bool:
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                         "-of", "csv=p=0", str(caminho)], timeout=60)
        return bool(r.stdout.strip())
    except Exception:  # noqa: BLE001
        return False


def _tem_imagem(caminho: str) -> bool:
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries",
                         "stream=codec_type,disposition", "-of", "json", str(caminho)], timeout=60)
        streams = json.loads(r.stdout or b"{}").get("streams") or []
        return any(not (s.get("disposition") or {}).get("attached_pic") for s in streams)
    except Exception:  # noqa: BLE001
        return False


def e_audio(caminho: str) -> bool:
    """O arquivo é só áudio? Pela extensão; o .3gp (vídeo ou gravação de voz do Android) pelo conteúdo: sem imagem
    = áudio."""
    suf = Path(str(caminho)).suffix.lower()
    if suf in EXT_AUDIO:
        return True
    return suf == ".3gp" and not _tem_imagem(str(caminho))


def validar_arquivo(caminho: str) -> str:
    """Caminho da narração conferido (existe, é áudio ou vídeo com som). Levanta ValueError com a explicação."""
    caminho = str(caminho or "").strip().strip('"')
    if not caminho:
        raise ValueError("Escolha o arquivo da narração.")
    p = Path(caminho)
    if not p.is_absolute():
        raise ValueError("Use o caminho completo da narração (ex.: D:\\Videos\\narracao.m4a).")
    if not p.is_file():
        raise ValueError(f"Não encontrei a narração no PC: {caminho}")
    if p.suffix.lower() not in EXT_AUDIO | EXT_VIDEO_COM_SOM:
        raise ValueError("A narração precisa ser um áudio (M4A, MP3, WAV, AAC, OGG, OPUS, FLAC, 3GA, 3GP, AMR) ou um "
                         "vídeo com som.")
    if not tem_audio(str(p)):
        raise ValueError("Esse arquivo não tem som. Escolha o áudio da narração.")
    return str(p)


def _norm(p: str) -> str:
    s = unicodedata.normalize("NFKD", str(p).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s)


# palavras que não servem de âncora (muito comuns na fala)
_VAZIAS = set("""a o as os um uma uns umas de da do das dos e é em no na nos nas num numa que eu ele ela eles elas me
te se lhe mim meu minha seu sua pra pro para por pelo pela com sem mas ou entao ai la aqui ali isso isto esse essa
este esta aquele aquela foi era ta tava to tou vai vou ser ter tem ja nao sim so tambem mais quando como onde porque
voce ce vc nos gente coisa assim dai ao aos tudo bem agora hoje lo le deu fui fez faz ne hein mano tipo cara olha
vamos bora tome lhe mesmo muito pouco ainda depois antes aqui oi opa eh uh ah oh hum hm tá né pra num vem ver vi""".split())


# ---------------------------------------------------------------- transcrição da narração (cache próprio)
def _modelo(cfg: dict) -> str:
    return cfg.get("whisper_modelo", "large-v3-turbo")


def prompt_giria(cfg: dict) -> str:
    """Prompt do Whisper para a narração: gíria escrita como se fala + o "jeito de falar" e os nomes do canal.
    (A transcrição dos vídeos usa transcrever.prompt_giria, a mesma ideia, quando o canal liga a gíria.)"""
    extra = []
    canal = cfg.get("canal") or cfg.get("canal_atual") or ""
    jeito = (cfg.get("jeito_de_falar") or {}).get(canal, "") if isinstance(cfg.get("jeito_de_falar"), dict) else ""
    for linha in str(jeito or "").splitlines():
        de, sep, para = linha.partition("=")
        if sep and para.strip():
            extra.append(para.strip())
    try:
        hw = transcrever.hotwords(cfg)
    except Exception:  # noqa: BLE001
        hw = ""
    if hw:
        extra.append(hw)
    txt = PROMPT_GIRIA + (" " + ", ".join(extra) + "." if extra else "")
    return txt[:600]


def _arq_cache_narracao(caminho: str, cfg: dict) -> Path:
    import hashlib
    hp = hashlib.sha1(prompt_giria(cfg).encode("utf-8")).hexdigest()[:8]
    return config.CACHE / f"narr_{transcrever._chave_cache(str(caminho), _modelo(cfg))}_g{hp}.json"


def narracao_em_cache(caminho: str, cfg: dict) -> dict | None:
    """A transcrição da narração já feita: a do prompt atual ou, se a lista de nomes do canal mudou depois, a mais
    recente deste arquivo (trocar o tipo/ajustar na revisão nunca transcreve de novo)."""
    arq = _arq_cache_narracao(caminho, cfg)
    candidatos = [arq]
    try:
        candidatos += sorted(arq.parent.glob(arq.name.rsplit("_g", 1)[0] + "_g*.json"),
                             key=lambda x: -x.stat().st_mtime)
    except OSError:
        pass
    for c in candidatos:
        try:
            d = json.loads(c.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("palavras"), list):
                return d
        except (OSError, ValueError):
            continue
    return None


def transcrever_narracao(caminho: str, cfg: dict, progresso=None) -> dict:
    """Mesmo formato do transcrever.transcrever ({duracao, segmentos, palavras}); aceita áudio sem imagem."""
    d = narracao_em_cache(caminho, cfg)
    if d is not None:
        return d
    # sempre com o prompt de gíria (mesmo quando a narração vem num arquivo com imagem)
    dur = duracao(caminho)
    modelo = transcrever._carregar_modelo(_modelo(cfg), int(cfg.get("whisper_threads") or 0))
    hw = transcrever.hotwords(cfg) if transcrever.suporta_hotwords() else ""
    audio = midia.audio_16k(caminho)
    segs, _ = modelo.transcribe(
        audio, language="pt", word_timestamps=True, vad_filter=True, beam_size=5,
        condition_on_previous_text=False, initial_prompt=prompt_giria(cfg),
        vad_parameters=dict(threshold=0.35, min_silence_duration_ms=600, speech_pad_ms=300),
        **transcrever._opcoes_extra(modelo, hw))
    segmentos, palavras = [], []
    for s in segs:
        ws = [w for w in (s.words or []) if w.word.strip()]
        if progresso and dur:
            progresso(min(float(s.end) / dur, 1.0))
        prob = (sum(float(w.probability) for w in ws) / len(ws)) if ws else None
        if transcrever._inventado(s.text, float(getattr(s, "no_speech_prob", 0.0) or 0.0),
                                  float(getattr(s, "avg_logprob", 0.0) or 0.0), prob,
                                  float(getattr(s, "compression_ratio", 0.0) or 0.0), None):
            continue
        segmentos.append({"ini": round(float(s.start), 2), "fim": round(float(s.end), 2), "texto": s.text.strip()})
        palavras += [[round(float(w.start), 2), round(float(w.end), 2), w.word.strip(), round(float(w.probability), 2)]
                     for w in ws]
    res = {"duracao": dur, "segmentos": segmentos, "palavras": palavras}
    res = {k: v for k, v in res.items() if not str(k).startswith("_")}
    try:
        config.CACHE.mkdir(parents=True, exist_ok=True)
        config.gravar_atomico(_arq_cache_narracao(caminho, cfg), json.dumps(res, ensure_ascii=False))
    except OSError:
        pass
    return res


# ---------------------------------------------------------------- linha do tempo dos vídeos do lote
def linha_do_tempo(videos: list) -> list:
    """[(id, caminho, início na linha do tempo, duração)] dos vídeos do lote, um depois do outro."""
    out, t = [], 0.0
    for v in videos:
        d = _num(v.get("duracao")) or 0.0
        out.append((v["id"], v["caminho"], t, d))
        t += d
    return out


def _palavras_linha(linha: list, trs: dict) -> list:
    """Palavras de todos os vídeos na linha do tempo única: [(ini, fim, palavra)]."""
    out = []
    for vid, _cam, ini, dur in linha:
        for w in (trs.get(vid) or {}).get("palavras") or []:
            if 0 <= _num(w[0]) < dur + 0.5:
                out.append((ini + _num(w[0]), ini + _num(w[1]), str(w[2])))
    return sorted(out)


def _para_video(linha: list, t: float) -> tuple:
    """Tempo da linha única -> (id, tempo dentro do vídeo)."""
    for vid, _cam, ini, dur in linha:
        if t < ini + dur - 1e-6:
            return vid, max(0.0, t - ini)
    vid, _cam, ini, dur = linha[-1]
    return vid, max(0.0, min(dur, t - ini))


def _fatiar(linha: list, a: float, b: float) -> list:
    """Pedaço [a, b] da linha única -> [(id, caminho, ini_local, fim_local, ini_global)] sem passar a emenda."""
    out = []
    for vid, cam, ini, dur in linha:
        x, y = max(a, ini), min(b, ini + dur)
        if y - x > 0.04:
            out.append((vid, cam, x - ini, y - ini, x))
    return out


def tempo_de_fala(palavras: list, juntar: float = 0.8) -> float:
    """Segundos com fala (palavras emendadas quando a pausa é curta)."""
    tot, cur = 0.0, None
    for w in sorted(palavras, key=lambda x: _num(x[0])):
        a, b = _num(w[0]), max(_num(w[1]), _num(w[0]) + 0.15)
        if cur and a - cur[1] <= juntar:
            cur[1] = max(cur[1], b)
        else:
            if cur:
                tot += cur[1] - cur[0]
            cur = [a, b]
    if cur:
        tot += cur[1] - cur[0]
    return tot


# ---------------------------------------------------------------- sugestão do tipo
def sugerir_tipo(duracoes: list, fala_s: float | None, narracao_s: float | None) -> dict:
    """{tipo, motivo}: só uma sugestão (a pessoa sempre confirma na tela)."""
    total = sum(_num(d) for d in duracoes)
    frac = (fala_s / total) if (fala_s is not None and total > 0) else None
    if narracao_s:
        if total >= 1.6 * narracao_s:
            return {"tipo": "bruto", "motivo": f"A gravação ({total / 60:.0f} min) é bem mais longa que a narração "
                    f"({narracao_s / 60:.1f} min): parece material cru, e o app escolhe as cenas pela narração."}
        if frac is not None and frac >= 0.3:
            return {"tipo": "hibrido", "motivo": f"O vídeo tem bastante fala na câmera ({frac:.0%} do tempo): a fala "
                    "fica inteira e a narração entra nos vãos sem fala."}
        motivo = ("Parece um vídeo já montado: tem narração separada e pouca fala no vídeo." if frac is not None else
                  "Parece um vídeo já montado: a narração tem quase a mesma duração do vídeo.")
        return {"tipo": "montado", "motivo": motivo}
    if frac is None:
        return {"tipo": "conversa", "motivo": "Padrão (o app ainda não ouviu estes vídeos). Dá para trocar na revisão."}
    if frac >= 0.5:
        return {"tipo": "conversa", "motivo": f"A maior parte do vídeo é fala ({frac:.0%} do tempo)."}
    return {"tipo": "vlog", "motivo": f"Tem bastante cena sem fala ({1 - frac:.0%} do tempo): o vlog guarda cenas "
            "curtas entre as falas."}


def sugerir_para_arquivos(caminhos: list, narracao: str | None, cfg: dict) -> dict:
    """Sugestão no Estúdio, antes de analisar: duração dos arquivos e, se já houver, a transcrição em cache."""
    from . import pipeline
    duracoes, fala, conhecida = [], 0.0, True
    for c in caminhos[:60]:
        p = Path(c)
        arqs = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.suffix.lower() in pipeline.EXT_VIDEO)[:60] \
            if p.is_dir() else []
        for a in arqs:
            try:
                duracoes.append(duracao(str(a)))
            except Exception:  # noqa: BLE001
                continue
            tr = None
            try:
                tr = transcrever.em_cache(str(a), cfg)
            except Exception:  # noqa: BLE001
                tr = None
            if tr is None:
                conhecida = False
            else:
                fala += tempo_de_fala(tr.get("palavras") or [])
    narr_s = None
    if narracao:
        try:
            narr_s = duracao(narracao)
        except Exception:  # noqa: BLE001
            narr_s = None
    r = sugerir_tipo(duracoes, fala if conhecida and duracoes else None, narr_s)
    r.update(duracao_videos=round(sum(duracoes), 1), duracao_narracao=round(narr_s, 1) if narr_s else None,
             nome=NOMES[r["tipo"]])
    return r


# ---------------------------------------------------------------- âncoras automáticas
def _iguais(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if a.isdigit() or b.isdigit() or min(len(a), len(b)) < 4:
        return 0.0
    curto, longo = sorted((a, b), key=len)
    if longo.startswith(curto) and len(curto) >= 4:      # video / videozinho
        return 0.8
    pref = len(os.path.commonprefix([a, b]))
    if pref >= 5 and pref >= 0.6 * len(curto):           # corrida / corridinha
        return 0.7
    sm = difflib.SequenceMatcher(None, a, b)
    if sm.real_quick_ratio() < 0.78 or sm.quick_ratio() < 0.78:
        return 0.0
    r = sm.ratio()
    return r if r >= 0.8 else 0.0


def _tokens(palavras: list) -> list:
    """[(ini, chave, palavra)]: números viram só os dígitos ("86km" -> "86", "R$270" -> "270")."""
    out = []
    for w in palavras:
        raw = str(w[2])
        n = _norm(raw)
        if not n:
            continue
        dig = re.sub(r"\D", "", n)
        if dig and len(dig) >= 2:
            n = dig
        elif n in _VAZIAS or len(n) < 3:
            continue
        out.append((_num(w[0]), n, raw))
    return out


def _lis_ponderada(pares: list) -> list:
    """Maior soma de pesos com i e j crescentes. pares: [(i, j, peso)] -> índices escolhidos (em ordem)."""
    if not pares:
        return []
    js = sorted({p[1] for p in pares})
    pos = {j: k + 1 for k, j in enumerate(js)}
    n = len(js)
    arv = [(0.0, -1)] * (n + 1)               # Fenwick de máximo: (soma, índice do par)

    def melhor(k):
        r = (0.0, -1)
        while k > 0:
            if arv[k][0] > r[0]:
                r = arv[k]
            k -= k & -k
        return r

    def por(k, v):
        while k <= n:
            if v[0] > arv[k][0]:
                arv[k] = v
            k += k & -k
    ordem = sorted(range(len(pares)), key=lambda x: (pares[x][0], -pares[x][1]))
    antes, soma = [-1] * len(pares), [0.0] * len(pares)
    for x in ordem:
        i, j, w = pares[x]
        b = melhor(pos[j] - 1)
        soma[x] = b[0] + w
        antes[x] = b[1]
        por(pos[j], (soma[x], x))
    x = max(range(len(pares)), key=lambda k: soma[k])
    cadeia = []
    while x != -1:
        cadeia.append(x)
        x = antes[x]
    return cadeia[::-1]


def _cadeia_coerente(pares: list, tv: list, tn: list, escala: float, montado: bool) -> list:
    """Como a _lis_ponderada, mas o atraso entre a fala do vídeo e a da narração só muda devagar: pular de
    "7 s atrasada" para "0 s" em 10 s de vídeo custa caro (é palavra repetida casando no lugar errado).
    Pares muito longe (mais de 90 s) se ligam sem custo (o atraso pode ter mudado no meio)."""
    if not pares:
        return []
    JAN = 90.0
    ordem = sorted(range(len(pares)), key=lambda x: (tv[pares[x][0]][0], tn[pares[x][1]][0]))
    d = [tn[p[1]][0] * escala - tv[p[0]][0] for p in pares]
    js = sorted({p[1] for p in pares})
    pos = {j: k + 1 for k, j in enumerate(js)}
    n = len(js)
    arv = [(0.0, -1)] * (n + 1)

    def melhor(k):
        r = (0.0, -1)
        while k > 0:
            if arv[k][0] > r[0]:
                r = arv[k]
            k -= k & -k
        return r

    def por(k, v):
        while k <= n:
            if v[0] > arv[k][0]:
                arv[k] = v
            k += k & -k
    soma, antes = [0.0] * len(pares), [-1] * len(pares)
    longe = 0                       # ponteiro: tudo antes dele já está a mais de JAN s (entra na árvore)
    for a, x in enumerate(ordem):
        i, j, w = pares[x]
        t = tv[i][0]
        while longe < a and t - tv[pares[ordem[longe]][0]][0] > JAN:
            y = ordem[longe]
            por(pos[pares[y][1]], (soma[y], y))
            longe += 1
        best, de = melhor(pos[j] - 1)
        for b in range(longe, a):
            y = ordem[b]
            iy, jy, _wy = pares[y]
            if iy >= i or jy >= j:
                continue
            dv = t - tv[iy][0]
            lim = (0.25 * dv + 1.5) if montado else (0.5 * dv + 4.0)
            pen = max(0.0, abs(d[x] - d[y]) - lim) * 2.0
            v = soma[y] - pen
            if v > best:
                best, de = v, y
        soma[x] = max(0.0, best) + w
        antes[x] = de if best > 0 else -1
    x = max(range(len(pares)), key=lambda k: soma[k])
    cadeia = []
    while x != -1:
        cadeia.append(x)
        x = antes[x]
    return cadeia[::-1]


def ancoras_automaticas(pal_video: list, pal_narr: list, tipo: str = "montado",
                        dur_video: float = 0.0, dur_narr: float = 0.0) -> list:
    """Âncoras [{n, v, nota, fala, cena}] (n: tempo na narração, v: tempo na linha do tempo dos vídeos)."""
    tv, tn = _tokens(pal_video), _tokens(pal_narr)
    if not tv or not tn:
        return []
    cont: dict = {}
    for _t, k, _r in tn + tv:
        cont[k] = cont.get(k, 0) + 1
    escala = (dur_video / dur_narr) if (tipo != "montado" and dur_narr > 0 and dur_video > 0) else 1.0
    banda = 40.0 if tipo == "montado" else max(60.0, 0.3 * dur_video)
    por_chave: dict = {}
    for j, (_t, k, _r) in enumerate(tn):
        por_chave.setdefault(k, []).append(j)
    chaves_n = list(por_chave)
    sim_cache: dict = {}
    pares = []
    for i, (t_v, kv, _r) in enumerate(tv):
        if kv not in sim_cache:
            sim_cache[kv] = [(kn, s) for kn in chaves_n if (s := _iguais(kv, kn)) > 0]
        for kn, s in sim_cache[kv]:
            # palavra rara nas duas falas vale mais (a parecida-mas-rara não ganha da igual-e-comum)
            freq = max(cont.get(kn, 1), cont.get(kv, 1))
            peso = s * math.log(1 + 20.0 / freq) * (1.3 if kn.isdigit() else 1.2 if len(kn) >= 7 else 1.0)
            for j in por_chave[kn]:
                if abs(t_v - tn[j][0] * escala) <= banda:
                    pares.append((i, j, peso))
    cadeia = [pares[x] for x in _cadeia_coerente(pares, tv, tn, escala if tipo != "montado" else 1.0,
                                                 tipo == "montado")]
    # a mesma palavra aparece várias vezes na narração ("chover ou não chover"): fica a ocorrência com o atraso
    # mais parecido com o das vizinhas (sem quebrar a ordem)
    por_i: dict = {}
    for i, j, w in pares:
        por_i.setdefault(i, []).append((j, w))
    for k, (i, j, w) in enumerate(cadeia):
        viz = [tn[jj][0] - tv[ii][0] for m, (ii, jj, _w) in enumerate(cadeia)
               if m != k and abs(tv[ii][0] - tv[i][0]) <= 30]
        if not viz:
            continue
        viz.sort()
        med = viz[len(viz) // 2]
        j_ant = cadeia[k - 1][1] if k else -1
        j_dep = cadeia[k + 1][1] if k + 1 < len(cadeia) else len(tn)
        opcoes = [(abs(tn[jj][0] - tv[i][0] - med), jj) for jj, ww in por_i[i] if j_ant < jj < j_dep and ww >= w - 1e-9]
        if opcoes:
            cadeia[k] = (i, min(opcoes)[1], w)
    pts = [{"v": tv[i][0], "n": tn[j][0], "w": w, "rv": tv[i][2], "rn": tn[j][2]} for i, j, w in cadeia]
    # tira o que destoa do atraso das vizinhas (o atraso muda devagar: até ~10 s em 4 min)
    for _ in range(2):
        bons = []
        for k, p in enumerate(pts):
            viz = [q["n"] - q["v"] * (escala if tipo != "montado" else 1) for m, q in enumerate(pts)
                   if m != k and abs(q["v"] - p["v"]) <= 45]
            if len(viz) >= 2:
                viz.sort()
                med = viz[len(viz) // 2]
                if abs((p["n"] - p["v"] * (escala if tipo != "montado" else 1)) - med) > (4.0 if tipo == "montado"
                                                                                       else 25.0):
                    continue
            bons.append(p)
        pts = bons
    # agrupa palavras vizinhas da mesma frase numa âncora só (vale a palavra de maior peso)
    grupos = []
    for p in pts:
        g = grupos[-1] if grupos else None
        if g and p["v"] - g[-1]["v"] <= 3.0 and abs((p["n"] - p["v"]) - (g[-1]["n"] - g[-1]["v"])) <= 1.5:
            g.append(p)
        else:
            grupos.append([p])
    ancoras = []
    for g in grupos:
        nota = sum(p["w"] for p in g)
        if nota < 2.2:
            continue
        m = max(g, key=lambda p: p["w"])
        ancoras.append({"n": round(m["n"], 2), "v": round(m["v"], 2), "nota": round(nota, 2),
                        "fala": _trecho_texto(pal_narr, m["n"]), "cena": _trecho_texto(pal_video, m["v"])})
    # inclinação plausível entre âncoras seguidas (no "montado" o vídeo só muda de 0,85x a 1,25x)
    if tipo == "montado":
        mudou = True
        while mudou and len(ancoras) > 1:
            mudou = False
            for k in range(len(ancoras) - 1):
                a, b = ancoras[k], ancoras[k + 1]
                dv, dn = b["v"] - a["v"], b["n"] - a["n"]
                if dv < 2.5 or not (0.6 <= dn / dv <= 1.6):
                    ancoras.pop(k if a["nota"] < b["nota"] else k + 1)
                    mudou = True
                    break
    return ancoras


def _trecho_texto(palavras: list, t: float, antes: int = 3, depois: int = 4) -> str:
    ws = sorted(palavras, key=lambda w: _num(w[0]))
    idx = bisect.bisect_left([_num(w[0]) for w in ws], t - 0.01)
    sel = ws[max(0, idx - antes): idx + depois]
    return " ".join(str(w[2]).strip() for w in sel).strip()[:90]


# ---------------------------------------------------------------- frases da narração
def frases(palavras: list, pausa: float = 0.55, maximo: float = 6.5) -> list:
    """[{ini, fim, texto}] da narração, divididas nas pausas, na pontuação e a cada ~6 s no máximo."""
    ws = sorted(([_num(w[0]), max(_num(w[1]), _num(w[0]) + 0.05), str(w[2]).strip()] for w in palavras if str(w[2]).strip()),
                key=lambda w: w[0])
    out, cur = [], []
    for w in ws:
        if cur and (w[0] - cur[-1][1] >= pausa or w[1] - cur[0][0] > maximo):
            out.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.?!…]$", w[2]) and w[1] - cur[0][0] >= 1.2:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [{"ini": round(c[0][0], 2), "fim": round(c[-1][1], 2), "texto": " ".join(x[2] for x in c)} for c in out]


# ---------------------------------------------------------------- planos (a linha do tempo final)
def _mapa(ancoras: list, n0: float, n1: float, v0: float, v1: float):
    """Função n -> v (narração -> vídeo) que passa pelas âncoras; sem âncora, proporcional."""
    pts = [(n0, v0)]
    for a in sorted(ancoras, key=lambda a: a[0]):
        if n0 < a[0] < n1 and pts[-1][1] < a[1] < v1 and a[0] > pts[-1][0]:
            pts.append(a)
    pts.append((max(n1, pts[-1][0] + 0.01), max(v1, pts[-1][1])))
    ns, vs = [p[0] for p in pts], [p[1] for p in pts]

    def f(n):
        if n <= ns[0]:
            return vs[0]
        if n >= ns[-1]:
            return vs[-1]
        k = bisect.bisect_right(ns, n) - 1
        a, b = ns[k], ns[k + 1]
        return vs[k] + (vs[k + 1] - vs[k]) * (n - a) / (b - a)
    return f


def _seg(v0, v1, f, o0, fala=False) -> dict:
    return {"v_ini": round(v0, 3), "v_fim": round(v1, 3), "fator": round(f, 4), "o_ini": round(o0, 3),
            "o_fim": round(o0 + (v1 - v0) * f, 3), "fala": bool(fala)}


def plano_montado(V: float, n_fim: float, ancoras: list, desloc: float = 0.0, n_ini: float = 0.0,
                  limites=None) -> dict:
    """Vídeo já montado: nada sai; velocidade por trecho entre as âncoras [(n, v)] (já com os ajustes).
    limites(v0, v1) -> (mín, máx) da velocidade do trecho (padrão 0,85-1,25; sem gente na tela, 0,65-1,6)."""
    avisos = []
    o_narr0 = max(0.0, desloc + n_ini)
    pecas = [{"n_ini": round(max(0.0, -desloc, n_ini), 3), "n_fim": round(n_fim, 3), "o_ini": round(o_narr0, 3)}]
    o_fim_narr = n_fim + desloc
    pts = [(0.0, 0.0)]
    for n, v in sorted(ancoras, key=lambda a: a[1]):
        o = n + desloc
        if 0.5 < v < V - 0.5 and o > pts[-1][0] + 0.3 and v > pts[-1][1] + 0.3:
            pts.append((o, v))
    if len(pts) > 1:
        pts.append((max(o_fim_narr + 0.8, pts[-1][0] + 0.5), V))
    else:   # sem âncora: alinha do começo; se a narração passa do fim, o vídeo desacelera um pouco (até 1,25x)
        f = _limitar((o_fim_narr + 0.8) / V, 1.0, VEL_MAX) if V > 0 and o_fim_narr + 0.8 > V else 1.0
        pts.append((V * f, V))
    segs, cur, erros = [], 0.0, []
    for (o0, v0), (o1, v1) in zip(pts, pts[1:]):
        dv = v1 - v0
        if dv < 0.05:
            continue
        lo, hi = limites(v0, v1) if limites else (VEL_MIN, VEL_MAX)
        f = _limitar((o1 - cur) / dv, lo, hi)
        segs.append(_seg(v0, v1, f, cur))
        cur += dv * f
        erros.append(round(cur - o1, 2))
    total = cur
    if o_fim_narr > total + 0.3:
        corta = o_fim_narr - total
        pecas[0]["n_fim"] = round(n_fim - corta, 3)
        avisos.append(f"A narração passa {corta:.0f} s do fim do vídeo, mesmo com o vídeo 20% mais lento: o final "
                      "da narração fica de fora. Adiante a narração ou confira as âncoras.")
    return {"segmentos": segs, "pecas": pecas, "fala_camera": [], "duracao": round(total, 3), "avisos": avisos,
            "erros_ancoras": erros[:-1]}


def _pegar_imagem(bons: list, de: float, precisa: float, max_pedaco: float = 6.0) -> tuple:
    """Junta `precisa` s de imagem boa a partir de `de` (pedaços de no máximo max_pedaco s; pula 1 s entre
    pedaços longos para variar o plano). Devolve ([(a, b)], onde_parou)."""
    out, falta, cur = [], precisa, de
    for x, y in bons:
        if y <= cur + 0.3:
            continue
        a = max(x, cur)
        while falta > 0.05 and y - a >= 0.5:
            d = min(falta, y - a, max_pedaco)
            if d < 0.5 and falta >= 0.5:
                break
            out.append((a, a + d))
            falta -= d
            a = a + d + (1.0 if d >= max_pedaco - 1e-6 else 0.0)
        cur = a
        if falta <= 0.05:
            break
    return out, cur


def plano_bruto(V: float, bons: list, frs: list, ancoras: list, n_fim: float) -> dict:
    """Gravação crua + narração: cada frase da narração ganha o seu pedaço de imagem, na ordem, sem buracos."""
    avisos = []
    if not frs:
        return {"segmentos": [], "pecas": [], "fala_camera": [], "duracao": 0.0,
                "avisos": ["A narração não tem fala reconhecida."], "erros_ancoras": []}
    base = max(0.0, frs[0]["ini"] - 0.3)
    fim_n = max(frs[-1]["fim"] + 0.8, base + 1.0)
    bons = [b for b in bons if b[1] - b[0] >= 0.5] or [(0.0, V)]
    v_ini, v_fim = bons[0][0], bons[-1][1]
    mapa = _mapa(ancoras, base, fim_n, v_ini, v_fim)
    total_bom = sum(y - x for x, y in bons)

    def resto(de):
        return sum(max(0.0, y - max(x, de)) for x, y in bons)
    segs, cur_v, o = [], v_ini, 0.0
    for k, fr in enumerate(frs):
        o_k1 = (frs[k + 1]["ini"] - base) if k + 1 < len(frs) else fim_n - base
        d = o_k1 - o
        if d < 0.05:
            continue
        alvo = mapa(fr["ini"])
        de = max(alvo, cur_v)
        if resto(de) < d:                     # a ordem já passou do fim: volta para a posição da frase
            de = alvo
        if resto(de) < d:                     # nem assim: os últimos segundos da gravação
            de = max(v_ini, v_fim - d - 1.0)
        pedacos, cur_v = _pegar_imagem(bons, de, d)
        if not pedacos:
            x0 = max(0.0, min(de, V - d))
            pedacos = [(x0, min(V, x0 + d))]
        tot = sum(b - a for a, b in pedacos)
        f = 1.0 if tot >= d - 0.05 else _limitar(d / max(tot, 0.1), 1.0, VEL_MAX)
        if tot * f < d - 0.05:                # ainda falta: o último pedaço anda mais (nunca imagem congelada)
            a, b = pedacos[-1]
            pedacos[-1] = (a, min(V, b + (d - tot * f) / f))
            if pedacos[-1][1] - pedacos[-1][0] < (d - (tot - (b - a)) * f) / f - 0.05:
                a2 = max(0.0, pedacos[-1][1] - (d - (tot - (b - a)) * f) / f)
                pedacos[-1] = (a2, pedacos[-1][1])
        for a, b in pedacos:
            segs.append(_seg(a, b, f, o))
            o = segs[-1]["o_fim"]
    if total_bom < 0.6 * (fim_n - base):
        avisos.append("A gravação tem pouca imagem boa (muito trecho escuro ou parado) para o tamanho da narração: "
                      "algumas cenas se repetem.")
    return {"segmentos": segs, "pecas": [{"n_ini": round(base, 3), "n_fim": round(fim_n, 3), "o_ini": 0.0}],
            "fala_camera": [], "duracao": round(o, 3), "avisos": avisos, "erros_ancoras": []}


def blocos_de_fala(pal_video: list, V: float, juntar: float = 1.2) -> list:
    """Blocos [(ini, fim)] da fala na câmera (palavras com pausa curta), com folga nas pontas."""
    bl = []
    for w in sorted(pal_video, key=lambda x: _num(x[0])):
        a, b = _num(w[0]), max(_num(w[1]), _num(w[0]) + 0.15)
        if bl and a - bl[-1][1] <= juntar:
            bl[-1][1] = max(bl[-1][1], b)
            bl[-1][2] += 1
        else:
            bl.append([a, b, 1])
    out = []
    for a, b, n in bl:
        if n < 2 and b - a < 0.8:
            continue
        x, y = max(0.0, a - 0.25), min(V, b + 0.45)
        if out and x <= out[-1][1]:
            out[-1] = (out[-1][0], y)
        else:
            out.append((x, y))
    return out


def plano_hibrido(V: float, bons: list, pal_video: list, frs: list, ancoras: list, n_fim: float,
                  esticar: bool = False, estender: bool = False) -> dict:
    """Fala na câmera (prioridade, volume cheio) + narração nos vãos sem fala."""
    falas = blocos_de_fala(pal_video, V)
    vaos, ant = [], 0.0
    for a, b in falas + [(V, V)]:
        if a - ant >= 0.8:
            vaos.append([ant, a])
        ant = max(ant, b)

    def imagem_do_vao(vao):
        if estender:
            return [(vao[0], vao[1])]
        return [(max(x, vao[0]), min(y, vao[1])) for x, y in bons if min(y, vao[1]) - max(x, vao[0]) >= 0.5]

    cap = [sum(y - x for x, y in imagem_do_vao(g)) * (VEL_MAX if esticar else 1.0) for g in vaos]
    base = frs[0]["ini"] if frs else 0.0
    mapa = _mapa(ancoras, base, max(n_fim, base + 1), 0.0, V)
    usado = [0.0] * len(vaos)
    dono: list = [[] for _ in vaos]
    sobra = []
    g = 0
    for fr in frs:
        d = fr["fim"] - fr["ini"]
        alvo = mapa(fr["ini"])
        while g < len(vaos) - 1 and vaos[g][1] < alvo - 2.0 and usado[g] == 0:
            g += 1
        k = g
        while k < len(vaos) and usado[k] + d + (0.25 if dono[k] else 0.6) > cap[k]:
            k += 1
        if k >= len(vaos):
            sobra.append(fr)
            continue
        usado[k] += d + (0.25 if dono[k] else 0.6)
        dono[k].append(fr)
        g = k
    segs, pecas, fala_cam, o = [], [], [], 0.0
    eventos = sorted([("fala", a, b, None) for a, b in falas] + [("vao", x, y, k) for k, (x, y) in enumerate(vaos)],
                     key=lambda e: e[1])
    broll_livre = 0.0
    for tipo, a, b, k in eventos:
        if tipo == "fala":
            segs.append(_seg(a, b, 1.0, o, fala=True))
            fala_cam.append([round(o, 3), segs[-1]["o_fim"]])
            o = segs[-1]["o_fim"]
            continue
        frs_k = dono[k]
        img = imagem_do_vao([a, b])
        if frs_k:
            precisa = 0.3 + sum(f["fim"] - f["ini"] for f in frs_k) + 0.25 * (len(frs_k) - 1) + 0.3
            lim = VEL_MAX if esticar else 1.0
            de = _limitar(mapa(frs_k[0]["ini"]) - 0.3, a, b)
            if sum(max(0.0, y - max(x, de)) for x, y in img) * lim < precisa:
                de = a
            disp = sum(max(0.0, y - max(x, de)) for x, y in img)
            f = 1.0 if disp >= precisa else _limitar(precisa / max(disp, 0.1), 1.0, lim)
            pedacos, _ = _pegar_imagem(img, de, precisa / f)
            falta = precisa / f - sum(y - x for x, y in pedacos)
            if falta > 0.02:        # pedacinhos curtos ficaram de fora: completa com o próprio vão
                x0 = pedacos[-1][1] if pedacos else de
                if x0 + falta <= b:
                    pedacos.append((x0, x0 + falta))
                else:
                    pedacos.append((max(a, b - falta), b))
            o_vao = o
            for x, y in pedacos:
                segs.append(_seg(x, y, f, o))
                o = segs[-1]["o_fim"]
            oo = o_vao + 0.3
            for fr in frs_k:
                pecas.append({"n_ini": fr["ini"], "n_fim": fr["fim"], "o_ini": round(oo, 3)})
                oo += fr["fim"] - fr["ini"] + 0.25
        else:   # vão sem narração: no máximo uma cena curta (como no vlog)
            janela = next(((x, min(y, x + BROLL_MAX)) for x, y in img if y - x >= BROLL_MIN), None)
            if janela and broll_livre + (janela[1] - janela[0]) <= BROLL_FRACAO * max(V, 1.0):
                segs.append(_seg(janela[0], janela[1], 1.0, o))
                o = segs[-1]["o_fim"]
                broll_livre += janela[1] - janela[0]
    avisos = []
    if sobra:
        s = sum(f["fim"] - f["ini"] for f in sobra)
        dica = []
        if not esticar:
            dica.append("“Esticar o B-roll” (até 25% mais lento)")
        if not estender:
            dica.append("“Aumentar os vãos” (usa também a imagem mais parada)")
        avisos.append(f"{len(sobra)} frase(s) da narração ({s:.0f} s) não couberam nos vãos sem fala e ficaram de "
                      f"fora (a fala da câmera nunca fica embaixo da narração)."
                      + (f" Tente {' ou '.join(dica)}." if dica else " Use “Gravação bruta” se a narração for o principal."))
    return {"segmentos": segs, "pecas": pecas, "fala_camera": fala_cam, "duracao": round(o, 3), "avisos": avisos,
            "erros_ancoras": [], "sobra_s": round(sum(f["fim"] - f["ini"] for f in sobra), 2)}


# ---------------------------------------------------------------- vlog (N2): cenas sem fala entre as falas
def aplicar_juntar(item: dict, videos: list) -> None:
    """1.7.7 "Só juntar os vídeos": cada vídeo inteiro, na ordem da lista. Sem tirar pausa e sem legenda (a legenda pode ser ligada na
    revisão); os enfeites automáticos ficam de fora no render (renderizar._so_juntar). Vídeo de menos de 0,2 s (arquivo vazio) não entra."""
    item["trechos"] = [{"video": v["id"], "inicio": 0.0, "fim": round(_num(v.get("duracao")), 3), "capitulo": ""}
                       for v in videos if _num(v.get("duracao")) >= 0.2]
    item["tirar_pausas"] = False
    item["legendas"] = False


def com_broll(trechos: list, videos: list, musica_ou_narracao: bool = False, log=None) -> list:
    """Trechos de fala do roteiro + cenas curtas sem fala (2-4 s; até 6 s com música/narração por cima) nos vãos
    entre falas do mesmo vídeo, com imagem boa. No máximo 35% do vídeo final sem fala e nunca duas cenas sem fala
    seguidas. A ordem e as falas não mudam."""
    from . import cenas
    if not trechos:
        return trechos
    caminhos = {v["id"]: v["caminho"] for v in videos}
    durs = {v["id"]: _num(v.get("duracao")) for v in videos}
    dmax = BROLL_MAX + (2.0 if musica_ou_narracao else 0.0)
    fala_total = sum(_num(t["fim"]) - _num(t["inicio"]) for t in trechos)
    teto = BROLL_FRACAO / (1 - BROLL_FRACAO) * fala_total
    amostras = {}
    cands = []    # (nota, posição, trecho novo)
    for k, t in enumerate(trechos):
        vid = t.get("video")
        prox = trechos[k + 1] if k + 1 < len(trechos) else None
        a = _num(t["fim"]) + 0.3
        b = (_num(prox["inicio"]) - 0.3) if prox and prox.get("video") == vid else min(a + 30.0, durs.get(vid, a))
        if b - a < BROLL_MIN + 0.2 or vid not in caminhos:
            continue
        if vid not in amostras:
            try:
                amostras[vid] = cenas.amostras(caminhos[vid])
            except Exception as e:  # noqa: BLE001  (sem leitura das cenas: o vlog sai só com as falas)
                amostras[vid] = None
                if log:
                    log(f"Cenas sem fala: não deu para ler {Path(caminhos[vid]).name} ({e})")
        am = amostras[vid]
        if not am:
            continue
        j = cenas.melhor_janela(am, a, b, BROLL_MIN, dmax)
        if not j:
            continue
        idx = [i for i, x in enumerate(am["t"]) if j[0] <= x < j[1]]
        mov = sorted(am["mov"][i] for i in idx)[len(idx) // 2] if idx else 0.0
        cands.append((min(mov, 12.0), k, {"video": vid, "inicio": j[0], "fim": j[1],
                                          "capitulo": t.get("capitulo", ""), "sem_fala": True}))
    usados, soma = set(), 0.0
    for nota, k, novo in sorted(cands, key=lambda c: -c[0]):
        d = novo["fim"] - novo["inicio"]
        if soma + d > teto:
            continue
        usados.add(k)
        soma += d
    out = []
    for k, t in enumerate(trechos):
        out.append(t)
        if k in usados:
            out.append(next(c[2] for c in cands if c[1] == k))
    return out


# ---------------------------------------------------------------- estado do lote
def _arq(lote: str) -> Path:
    return config.LOTES / lote / ARQ


def ler_estado(lote: str) -> dict | None:
    try:
        d = json.loads(_arq(lote).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and d.get("tipo") in TIPOS else None
    except (OSError, ValueError):
        return None


def gravar_estado(lote: str, est: dict) -> None:
    config.gravar_atomico(_arq(lote), json.dumps(est, ensure_ascii=False, indent=1))


def ativa(lote: str) -> bool:
    """O lote usa a narração (render e prévia por este módulo)?"""
    est = ler_estado(lote)
    return bool(est and est.get("tipo") in TIPOS_NARRACAO and est.get("arquivo"))


def opcoes_validas(opcoes: dict) -> dict:
    """Opções do lote (Estúdio) conferidas: tipo conhecido; narração obrigatória e válida nos tipos com narração;
    sem narração nos outros. Levanta ValueError com a explicação."""
    op = dict(opcoes or {})
    tipo = str(op.get("tipo_video") or ("montado" if op.get("narracao") else "conversa"))
    if tipo not in TIPOS:
        raise ValueError("Tipo de vídeo desconhecido.")
    op["tipo_video"] = tipo
    if tipo in TIPOS_NARRACAO:
        op["narracao"] = validar_arquivo(op.get("narracao"))
    else:
        op.pop("narracao", None)
    if "desfocar_placas" in op:
        op["desfocar_placas"] = bool(op["desfocar_placas"])
    sug = op.get("sugestao_tipo")
    if isinstance(sug, dict) and sug.get("tipo") in TIPOS:
        op["sugestao_tipo"] = {"tipo": sug["tipo"], "motivo": str(sug.get("motivo") or "")[:300]}
    else:
        op.pop("sugestao_tipo", None)
    return op


def tipo_do_lote(dados: dict) -> str:
    op = (dados or {}).get("opcoes") or {}
    t = str(op.get("tipo_video") or "")
    if t in TIPOS_NARRACAO and not op.get("narracao"):
        return "conversa"
    return t if t in TIPOS else ("montado" if op.get("narracao") else "conversa")


def _novo_estado(tipo: str, arquivo: str | None, sugestao: dict | None) -> dict:
    return {"versao": VERSAO, "tipo": tipo, "arquivo": arquivo, "sugestao": sugestao, "desloc": 0.0,
            "volume_original_db": VOLUME_PADRAO, "abafar": True, "legenda_narracao": True, "esticar": False,
            "estender": False, "ancoras": [], "ancoras_tipo": None,
            # 1.4.1 (pedido da dona e da esposa do Danilo depois do vlog do dia 14)
            "bipe_palavrao": True,          # bipe de 1 kHz no palavrão da narração (a legenda mostra C*RALHO)
            "encurtar_silencios": True,     # silêncio de mais de 3 s na narração vira ~1 s
            "abaixar_fala_antiga": True,    # fala que já estava no som do vídeo fica quase muda (-30 dB)
            "placas": True,                 # borrar placas de carro (sugerido em vlog e narração)
            # 1.6.2: com música de fundo, o som original do vídeo fica mais ~4 dB abaixo (opção; desligada)
            "original_mais_baixo": False,
            # 1.8.1: cartão "R$ 300" com o plim quando a narração (ou a fala da câmera) diz um valor. Lote antigo, sem o campo: fica como era
            "cartoes": True,
            "visuais_dispensados": []}


def _contexto(lote: str, cfg: dict) -> dict:
    """Vídeos, transcrições (só do cache) e cenas do lote, para planejar sem ouvir nada de novo."""
    from . import cenas, pipeline
    dados = pipeline.ler(lote, "lote.json") or {}
    videos = [v for v in dados.get("videos") or [] if v.get("caminho")]
    linha = linha_do_tempo(videos)
    trs = {}
    for v in videos:
        tr = transcrever.em_cache(v["caminho"], cfg)
        trs[v["id"]] = tr or {"palavras": []}
    bons = []
    for vid, cam, ini, dur in linha:
        try:
            am = cenas.amostras(cam)
            bons += [(ini + a, ini + b) for a, b in cenas.bons_intervalos(am, 0.0, dur)]
        except Exception:  # noqa: BLE001  (sem leitura das cenas: toda a imagem conta como boa)
            bons.append((ini, ini + dur))
    gente = []        # onde tem rosto na tela (só o cache da análise; sem cache, conta a fala na câmera)
    for vid, cam, ini, dur in linha:
        for t, n in _rostos_em_cache(cam):
            if n:
                gente.append(ini + float(t))
    return {"dados": dados, "videos": videos, "linha": linha, "trs": trs, "bons": bons, "gente": gente,
            "V": linha[-1][2] + linha[-1][3] if linha else 0.0, "pal_video": _palavras_linha(linha, trs)}


def _rostos_em_cache(caminho: str) -> list:
    """[(t, n_rostos)] que a análise já guardou (rostos.presenca); vazio se não houver (nunca lê o vídeo aqui)."""
    import hashlib
    try:
        st = os.stat(caminho)
        chave = hashlib.sha1(f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|presenca".encode()).hexdigest()[:16]
        d = json.loads((config.CACHE / f"{chave}_rostos.json").read_text(encoding="utf-8"))
        return [(float(x[0]), int(x[1])) for x in d if isinstance(x, (list, tuple)) and len(x) >= 2]
    except (OSError, ValueError, TypeError):
        return []


def limites_de_velocidade(ctx: dict):
    """(v0, v1) -> (mín, máx): com fala na câmera ou rosto na tela, 0,85-1,25x; sem gente (tela do celular,
    estrada), 0,65-1,6x."""
    falas = blocos_de_fala(ctx.get("pal_video") or [], ctx.get("V") or 0.0)
    gente = sorted(ctx.get("gente") or [])

    def f(v0, v1):
        if any(a < v1 and b > v0 for a, b in falas):
            return VEL_MIN, VEL_MAX
        k = bisect.bisect_left(gente, v0 - 0.5)
        if k < len(gente) and gente[k] <= v1 + 0.5:
            return VEL_MIN, VEL_MAX
        return VEL_LIVRE
    return f


# ---------------------------------------------------------------- silêncios longos da narração
def silencios_longos(palavras: list, limite: float = SILENCIO_LONGO, fica: float = SILENCIO_FICA) -> list:
    """Cortes [(a, b)] (tempo da narração) que deixam cada silêncio de mais de `limite` s com ~`fica` s."""
    ws = sorted((_num(w[0]), _num(w[1])) for w in palavras)
    out = []
    for (a0, a1), (b0, _b1) in zip(ws, ws[1:]):
        if b0 - a1 > limite:
            out.append((round(a1 + fica / 2, 3), round(b0 - fica / 2, 3)))
    return out


def _n2(t: float, cortes: list) -> float:
    """Tempo da narração original -> narração sem os silêncios cortados."""
    menos = 0.0
    for a, b in cortes:
        if t >= b:
            menos += b - a
        elif t > a:
            return a - menos
    return t - menos


def _pecas_no_original(pecas: list, cortes: list) -> list:
    """Pedaços no tempo editado -> pedaços do áudio original (pulando os silêncios cortados)."""
    if not cortes:
        return pecas
    mantidos, ant = [], 0.0
    for a, b in cortes:
        mantidos.append((ant, a))
        ant = b
    mantidos.append((ant, float("inf")))
    out = []
    for pc in pecas:
        e0, e1 = pc["n_ini"], pc["n_fim"]
        for ka, kb in mantidos:
            ea = _n2(ka, cortes)
            eb = ea + (kb - ka)
            x0, x1 = max(e0, ea), min(e1, eb)
            if x1 - x0 > 0.01:
                out.append({"n_ini": round(ka + (x0 - ea), 3), "n_fim": round(ka + (x1 - ea), 3),
                            "o_ini": round(pc["o_ini"] + (x0 - e0), 3)})
    return out


def atualizar_ancoras_auto(est: dict, ctx: dict, narr: dict) -> None:
    """Refaz as âncoras automáticas para o tipo atual; ajustes e âncoras manuais ficam."""
    if est.get("ancoras_tipo") == est["tipo"] and est.get("ancoras"):
        return
    velhas = {round(a["n"], 1): a for a in est.get("ancoras") or [] if a.get("auto")}
    manuais = [a for a in est.get("ancoras") or [] if not a.get("auto")]
    novas = []
    for a in ancoras_automaticas(ctx["pal_video"], narr.get("palavras") or [], est["tipo"], ctx["V"],
                                 _num(narr.get("duracao"))):
        v = velhas.get(round(a["n"], 1))
        novas.append(dict(a, auto=True, ajuste=v.get("ajuste", 0.0) if v else 0.0,
                          ativa=v.get("ativa", True) if v else True))
    todas = sorted(novas + manuais, key=lambda a: a["n"])
    for k, a in enumerate(todas, 1):
        a["id"] = a.get("id") if not a.get("auto") and a.get("id") else f"A{k}"
    est["ancoras"] = todas
    est["ancoras_tipo"] = est["tipo"]


def _ancoras_efetivas(est: dict) -> list:
    return [(a["n"], a["v"] + _num(a.get("ajuste"))) for a in est.get("ancoras") or [] if a.get("ativa", True)]


def planejar(est: dict, ctx: dict, narr: dict | None) -> dict:
    """Plano da linha do tempo final para o tipo do estado (sem ouvir nada: só caches)."""
    V = ctx["V"]
    if est["tipo"] not in TIPOS_NARRACAO or not narr:
        return {"segmentos": [], "pecas": [], "fala_camera": [], "duracao": 0.0, "avisos": [], "erros_ancoras": []}
    pal_orig = narr.get("palavras") or []
    cortes = silencios_longos(pal_orig) if est.get("encurtar_silencios", True) else []
    pal_n = [[_n2(_num(w[0]), cortes), _n2(_num(w[1]), cortes)] + list(w[2:]) for w in pal_orig]
    n_fim = max([_num(w[1]) for w in pal_n] or [_num(narr.get("duracao"))])
    n_ini = min([_num(w[0]) for w in pal_n] or [0.0])
    anc = [(_n2(n, cortes), v) for n, v in _ancoras_efetivas(est)]
    if est["tipo"] == "montado":
        p = plano_montado(V, n_fim, anc, _num(est.get("desloc")), n_ini=max(0.0, n_ini - 0.3),
                          limites=limites_de_velocidade(ctx))
    elif est["tipo"] == "bruto":
        p = plano_bruto(V, ctx["bons"], frases(pal_n), anc, n_fim)
        atraso = _num(est.get("desloc"))
        if atraso > 0 and p["segmentos"]:     # a narração entra um pouco depois do começo de cada cena
            for pc in p["pecas"]:
                pc["o_ini"] = round(pc["o_ini"] + atraso, 3)
            ult = p["segmentos"][-1]
            ult["v_fim"] = round(min(V, ult["v_fim"] + atraso / ult["fator"]), 3)
            ult["o_fim"] = round(ult["o_ini"] + (ult["v_fim"] - ult["v_ini"]) * ult["fator"], 3)
            p["duracao"] = ult["o_fim"]
    else:
        p = plano_hibrido(V, ctx["bons"], ctx["pal_video"], frases(pal_n), anc, n_fim,
                          bool(est.get("esticar")), bool(est.get("estender")))
    p["pecas"] = _pecas_no_original(p["pecas"], cortes)
    p["cortes_silencio"] = cortes
    if cortes:
        p["avisos"].append(f"{len(cortes)} silêncio(s) longo(s) da narração ficaram com ~1 s "
                           f"({sum(b - a for a, b in cortes):.0f} s a menos).")
    vels = [s["fator"] for s in p["segmentos"]] or [1.0]
    p["vel_min"], p["vel_max"] = min(vels), max(vels)
    if not est.get("ancoras") and est["tipo"] == "montado":
        p["avisos"].append("Não achei fala do vídeo para encaixar com a narração: ela foi alinhada do começo. "
                           "Ajuste “Adiantar/atrasar a narração” ou adicione uma âncora à mão.")
    return p


def trechos_do_plano(p: dict, ctx: dict, capitulo: str = "") -> list:
    """Trechos (no tempo de cada vídeo) do plano, para a revisão, a miniatura e os capítulos."""
    out = []
    for s in p["segmentos"]:
        for vid, _cam, a, b, _g in _fatiar(ctx["linha"], s["v_ini"], s["v_fim"]):
            out.append({"video": vid, "inicio": round(a, 2), "fim": round(b, 2), "capitulo": capitulo,
                        **({"sem_fala": True} if not s["fala"] else {})})
    return out


# ---------------------------------------------------------------- análise (gancho no pipeline)
def preparar_edicao(lote: str, dados: dict, videos: list, cfg: dict, item: dict, status=None, log=None) -> dict:
    """Chamado pela análise da edição completa logo depois do roteiro da fala. "conversa" (ou lote sem as opções
    novas): devolve o item sem mexer em nada (igual à 1.4.0)."""
    tipo = tipo_do_lote(dados)
    op = dados.get("opcoes") or {}
    if tipo == "conversa" and not op.get("tipo_video"):
        return item
    if tipo == "conversa":
        gravar_estado(lote, _novo_estado("conversa", None, op.get("sugestao_tipo")))
        return item
    item = dict(item)
    item["tipo_video"] = tipo
    item["trechos_fala"] = [dict(t) for t in item.get("trechos") or []]
    est = _novo_estado(tipo, op.get("narracao") if tipo in TIPOS_NARRACAO else None, op.get("sugestao_tipo"))
    # placas: sugerido ligado em vlog e narração (a dona quer sempre borradas); o Estúdio pode desligar
    est["placas"] = bool(op.get("desfocar_placas", cfg.get("desfocar_placas", True)))
    est["bipe_palavrao"] = bool(cfg.get("bipe_palavrao", True))
    if tipo in ("montado", "bruto"):       # a narração entra um pouco depois do começo da cena (opção do canal)
        est["desloc"] = round(float(cfg.get("atraso_narracao_s", 0.3) or 0.0), 2)
    if tipo == "juntar":
        aplicar_juntar(item, videos)
        gravar_estado(lote, est)
        return item
    if tipo == "vlog" and est["placas"]:
        item["placas_auto"] = True        # o render normal (editor_render) borra as placas achadas
        if status:
            status("escolhendo", 0.8, "Procurando cenas sem fala com imagem boa…")
        item["trechos"] = com_broll(item["trechos"], videos, bool(cfg.get("musica_edicao")), log=log)
        gravar_estado(lote, est)
        return item
    arquivo = validar_arquivo(op.get("narracao"))
    if status:
        status("transcrevendo", 0.72, "Ouvindo a narração…")
    narr = transcrever_narracao(arquivo, cfg, progresso=lambda p: status and status(
        "transcrevendo", 0.72 + 0.1 * p, f"Ouvindo a narração ({int(p * 100)}%)"))
    if status:
        status("escolhendo", 0.84, "Encaixando a narração nas cenas…")
    ctx = _contexto(lote, cfg)
    atualizar_ancoras_auto(est, ctx, narr)
    p = planejar(est, ctx, narr)
    est["resumo"] = _resumo(p)
    gravar_estado(lote, est)
    aplicar_no_item(item, p, ctx)
    return item


def aplicar_no_item(item: dict, p: dict, ctx: dict) -> None:
    base = item.get("trechos_fala") or item.get("trechos") or []
    cap = base[0].get("capitulo", "") if base else ""
    novos = trechos_do_plano(p, ctx, cap)
    if novos:
        item["trechos"] = novos
    item["tirar_pausas"] = False
    item["narracao"] = True
    item["duracao_narracao"] = p["duracao"]


def _resumo(p: dict) -> dict:
    sem_fala = sum(s["o_fim"] - s["o_ini"] for s in p["segmentos"] if not s["fala"])
    return {"duracao": p["duracao"], "vel_min": p.get("vel_min", 1.0), "vel_max": p.get("vel_max", 1.0),
            "segmentos": len(p["segmentos"]), "avisos": list(p.get("avisos") or []), "sem_fala_s": round(sem_fala, 1),
            "fala_camera_s": round(sum(b - a for a, b in p.get("fala_camera") or []), 1),
            "narracao_s": round(sum(x["n_fim"] - x["n_ini"] for x in p.get("pecas") or []), 1)}


# ---------------------------------------------------------------- legendas
def _blocos_legenda(palavras: list) -> list:
    """Blocos curtos para a letra grande: até 3 palavras / ~17 letras / 1,9 s; quebra na pausa e na pontuação."""
    blocos, cur = [], []
    for p in palavras:
        txt = re.sub(r"[,.]", "", " ".join(x[2] for x in cur + [p]))
        if cur and (len(cur) >= 3 or p[0] - cur[-1][1] > 0.45 or p[1] - cur[0][0] > 1.9 or len(txt) > 17):
            blocos.append(cur)
            cur = []
        cur.append(p)
        if re.search(r"[.,?!]$", p[2]):
            blocos.append(cur)
            cur = []
    if cur:
        blocos.append(cur)
    return blocos


def _ts(t: float) -> str:
    t = max(0.0, t)
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def estilo_branca(W: int, H: int) -> str:
    """Linha de estilo ASS do "Só letra branca" (mesma fonte, tamanho, contorno e sombra do estilo "branca")."""
    from . import legendas
    fonte, tam = legendas._NOVOS.get("branca", ("Montserrat ExtraBold", 92))[:2]
    if H >= W:
        tam_px, margem_v, margem_l = int(tam * W / 1080), int(round(H * 540 / 1920)), int(80 * W / 1080)
    else:
        tam_px, margem_v, margem_l = int(70 * H / 1080), int(H * 0.09), int(200 * W / 1920)
    a_c, a_s = getattr(legendas, "BRANCA_CONTORNO_ALFA", "00"), getattr(legendas, "BRANCA_SOMBRA_ALFA", "70")
    return (f"Style: Narr,{fonte},{tam_px},&H00FFFFFF,&H00FFFFFF,&H{a_c}000000,&H{a_s}000000,0,0,0,0,100,100,1,0,1,"
            f"{legendas.BRANCA_CONTORNO},{legendas.BRANCA_SOMBRA},2,{margem_l},{margem_l},{margem_v},1")


def _mapa_censura(censura: dict) -> dict:
    return {**PALAVROES_EXTRA, **(censura or {})}


def texto_legenda(palavra: str, censura: dict) -> str:
    """Como a palavra aparece na legenda da narração: do jeito que foi falada (gíria fica gíria), em CAIXA ALTA,
    com o palavrão mascarado (C*RALHO)."""
    from . import legendas
    return legendas.censurar(str(palavra).strip(), _mapa_censura(censura)).upper()


def _numeros_narracao(palavras_saida: list) -> list:
    """Opção do canal "Hora e números em algarismo" (1.6.3) na legenda da narração: "às onze e meia" vira "às 11:30"
    (uma palavra com o tempo das três), "três corridas" vira "3 corridas" e "trezentos reais" vira "300 reais", com o
    valor em reais marcado para sair verde, como nas outras legendas. [(ini, fim, palavra)] → [(ini, fim, palavra,
    verde)]."""
    from . import legendas
    juntas = legendas._numeros_por_extenso([(a, b, w, 0) for a, b, w in palavras_saida], hora_algarismo=True)
    nuc = [legendas._sem_acento(re.sub(r"[^\wÀ-ú$]", "", str(w)).lower()) for _a, _b, w, _s in juntas]
    out = []
    for k, (a, b, w, _s) in enumerate(juntas):
        tem_num = bool(re.search(r"\d", str(w)))
        moeda_depois = k + 1 < len(juntas) and nuc[k + 1] in legendas._MOEDA_LEG
        num_antes = k > 0 and bool(re.search(r"\d", str(juntas[k - 1][2])))
        verde = bool(re.match(r"R\$", str(w))) or (tem_num and moeda_depois) or (nuc[k] in legendas._MOEDA_LEG and num_antes)
        out.append((a, b, w, verde))
    return out


def ass_narracao(palavras_saida: list, W: int, H: int, censura: dict, caminho: Path, fim: float,
                 hora_algarismo: bool = False) -> int:
    """Legenda da narração (só letra branca, grande e em caixa alta). Cada palavra só aparece quando é dita: as
    próximas já ocupam o lugar, invisíveis, para a linha não andar. palavras_saida: [(ini, fim, palavra)].
    hora_algarismo: opção do canal (1.6.3): hora e números em algarismo e o valor em reais verde."""
    from . import legendas
    pal = []
    saida = _numeros_narracao(sorted(palavras_saida)) if hora_algarismo else \
        [(a, b, w, False) for a, b, w in sorted(palavras_saida)]
    for a, b, w, verde in saida:
        t = texto_legenda(w, censura)
        if t and a < fim - 0.1:
            pal.append((a, min(b, fim - 0.1), legendas._esc(t), verde))
    cor_verde = legendas._cor_tag(legendas.COR_VERDE)
    linhas = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0",
              "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
              "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
              "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
              "MarginL, MarginR, MarginV, Encoding", estilo_branca(W, H), "", "[Events]",
              "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]

    def limpa(x):
        t = re.sub(r"[,.;:]+$", "", x[2])
        return f"{{\\1c&H{cor_verde}&}}{t}{{\\1c&HFFFFFF&}}" if x[3] else t
    blocos = _blocos_legenda(pal)
    for i, bl in enumerate(blocos):
        fim_b = bl[-1][1] + 0.30
        if i + 1 < len(blocos):
            fim_b = min(fim_b, blocos[i + 1][0][0] - 0.02)
        fim_b = min(fim_b, fim - 0.05)
        for k, w in enumerate(bl):
            ini = w[0]
            ate = bl[k + 1][0] if k + 1 < len(bl) else fim_b
            if ate - ini < 0.04:
                continue
            vistas = " ".join(limpa(x) for x in bl[:k + 1])
            futuras = " ".join(limpa(x) for x in bl[k + 1:])
            txt = vistas + (" {\\alpha&HFF&}" + futuras if futuras else "")
            linhas.append(f"Dialogue: 0,{_ts(ini)},{_ts(ate)},Narr,,0,0,0,,{txt}")
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return len(blocos)


def e_palavrao(raw: str, cfg: dict) -> bool:
    """A palavra é palavrão? Lista da seleção (heuristica.PALAVRAO), censura padrão do app, os mascarados da
    censura do canal e gírias como "carai". A troca do "jeito de falar" (mesmo = memo) não conta."""
    try:
        from .heuristica import PALAVRAO
    except Exception:  # noqa: BLE001
        PALAVRAO = None
    chaves = {_norm(k) for k in (config.PADRAO.get("censura") or {})} | {_norm(k) for k in PALAVROES_EXTRA}
    for k, v in (cfg.get("censura") or {}).items() if isinstance(cfg.get("censura"), dict) else []:
        if "*" in str(v):
            chaves.add(_norm(k))
    return _norm(raw) in chaves or bool(PALAVRAO is not None and PALAVRAO.search(str(raw)))


def palavroes(palavras: list, cfg: dict) -> list:
    """Faixas [(ini, fim)] (tempo da narração) dos palavrões ditos (ver e_palavrao)."""
    return [(max(0.0, _num(w[0]) - 0.04), _num(w[1]) + 0.04) for w in palavras if e_palavrao(str(w[2]), cfg)]


def palavras_narracao_na_saida(pal_n: list, pecas: list) -> list:
    out = []
    for pc in pecas:
        for w in pal_n:
            a = _num(w[0])
            if pc["n_ini"] - 0.05 <= a < pc["n_fim"]:
                d = pc["o_ini"] - pc["n_ini"]
                out.append((a + d, min(_num(w[1]), pc["n_fim"]) + d, str(w[2])))
    return out


def palavras_fala_na_saida(pal_video: list, segs: list) -> list:
    out = []
    for s in segs:
        if not s["fala"]:
            continue
        for w in pal_video:
            if s["v_ini"] <= w[0] < s["v_fim"]:
                out.append((s["o_ini"] + (w[0] - s["v_ini"]) * s["fator"],
                            s["o_ini"] + (min(w[1], s["v_fim"]) - s["v_ini"]) * s["fator"], w[2]))
    return out


# ---------------------------------------------------------------- placas e bipes
def placa_plausivel(q: dict, inf) -> bool:
    """Tira os falsos da tela do celular (texto de app): proporção de placa (1,7 a 6,5) e tamanho (até 45% da
    largura e 12% da altura do quadro)."""
    if q.get("fonte") == "ia":          # o detector melhor já filtrou na caixa crua (esta já vem com a folga)
        return True
    try:
        from .placas import NOTA_GRANDE   # noqa: PLC0415
        larg_px, alt_px = q["w"] * inf.largura, q["h"] * inf.altura
        # 1.7.4: placa grande, perto da câmera (só entra com nota alta, ver placas.ESCALAS_GRANDE): o tamanho não a tira
        cabe = (q["w"] <= 0.45 and q["h"] <= 0.12) or float(q.get("nota") or 0) >= NOTA_GRANDE
        return cabe and 1.7 <= larg_px / max(alt_px, 1e-6) <= 6.5
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def placas_plausiveis(caminho: str, dur: float, inf) -> list:
    """Trilhas de placa do vídeo inteiro (cache do detector do app, placas.py) já filtradas."""
    try:
        from . import placas
        return [q for q in placas.placas_do_trecho(caminho, 0.0, dur, inf=inf) if placa_plausivel(q, inf)]
    except Exception:  # noqa: BLE001  (detector é extra: sem ele, o vídeo sai sem o borrão automático)
        return []


def bipes_na_saida(pal_n: list, pecas: list, cfg: dict) -> list:
    """Palavrões da narração no tempo do vídeo final: [(ini, fim)]."""
    out = []
    for a, b in palavroes(pal_n, cfg):
        for pc in pecas:
            if pc["n_ini"] - 0.05 <= a < pc["n_fim"]:
                d = pc["o_ini"] - pc["n_ini"]
                out.append((round(a + d, 3), round(min(b, pc["n_fim"]) + d, 3)))
    return sorted(out)


# ---------------------------------------------------------------- render
def _geometria(item: dict, inf, previa: bool) -> tuple:
    vertical = (item.get("formato") or "horizontal") == "vertical"
    W, H = (1080, 1920) if vertical else (1920, 1080)
    qual = item.get("qualidade") or "1080p"
    menor = min(inf.largura, inf.altura) if inf else 1080
    f = 0.5 if previa else (2 / 3 if qual == "720p" else 4 / 3 if qual == "1440p" and menor >= 1440 else 1.0)
    return int(W * f) // 2 * 2, int(H * f) // 2 * 2


def _filtro_imagem(inf, W: int, H: int, fator: float, fps: int, depois: str = "", antes: str = "") -> str:
    """Imagem de um pedaço: velocidade, quadros por segundo, tamanho final (fundo desfocado se o formato do
    original for outro) e `depois` (as legendas, já no tempo do vídeo final)."""
    sdr = midia.filtro_sdr(inf)
    ar_src = inf.largura / max(inf.altura, 1)
    ar_dst = W / H
    base = f"[0:v]{sdr}null{antes},setpts=(PTS-STARTPTS)*{fator:.5f},fps={fps}"
    fim = f",tpad=stop_mode=clone:stop_duration=0.5{depois},format=yuv420p[v]"
    if abs(ar_src - ar_dst) / ar_dst < 0.08:
        return f"{base},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1{fim}"
    fundo = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},scale={max(W // 4, 2) // 2 * 2}:"
             f"{max(H // 4, 2) // 2 * 2},gblur=sigma=10,scale={W}:{H},eq=brightness=-0.05")
    return (f"{base},split=2[a][b];[a]{fundo}[bg];[b]scale={W}:{H}:force_original_aspect_ratio=decrease:"
            f"flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1{fim}")


def _executar(args: list, dur: float, cwd: Path | None = None, seguro: bool = False) -> None:
    """seguro (1.6.3, modo seguro): o dobro de folga no teto (tudo no processador num PC que já travou)."""
    midia.rodar(args, timeout=300.0 + (60.0 if seguro else 30.0) * max(dur, 1.0), parado=180.0, duracao=dur,
                cwd=str(cwd) if cwd else None)


def renderizar(lote: str, item: dict, cfg: dict, trabalho: Path, saida: Path, progresso=None,
               previa: bool = False, limite: float | None = None, curta: bool = False) -> float:
    """Render dos tipos com narração. Devolve a duração do vídeo final. Grava em item: inicios_trechos,
    relatorio_render."""
    est = ler_estado(lote)
    if not est or est.get("tipo") not in TIPOS_NARRACAO:
        raise RuntimeError("Este lote não usa narração.")
    arquivo = validar_arquivo(est.get("arquivo"))
    narr = narracao_em_cache(arquivo, cfg) or transcrever_narracao(arquivo, cfg)
    ctx = _contexto(lote, cfg)
    if not ctx["linha"]:
        raise RuntimeError("O lote não tem vídeo.")
    atualizar_ancoras_auto(est, ctx, narr)
    p = planejar(est, ctx, narr)
    if curta:       # 1.6.1: versão curta (até 2min59): sai o que foi escolhido, imagem e narração juntas
        from . import versao_curta
        p = versao_curta.recortar_plano(p, versao_curta.spans_ativos(item.get("versao_curta")))
    if not p["segmentos"]:
        raise RuntimeError("Não deu para montar a linha do tempo com a narração.")
    total = p["duracao"]
    if limite:
        total = min(total, float(limite))
    t0 = time.time()

    def prog(x, msg):
        if progresso:
            progresso(_limitar(x, 0.0, 1.0), msg)

    shutil.rmtree(trabalho, ignore_errors=True)
    trabalho.mkdir(parents=True, exist_ok=True)
    infos = {vid: midia.info(cam) for vid, cam, _i, _d in ctx["linha"]}
    W, H = _geometria(item, next(iter(infos.values())), previa)
    fps_cfg = str(cfg.get("fps_saida", "auto"))
    fps = int(fps_cfg) if fps_cfg.isdigit() else (60 if max(i.fps for i in infos.values()) >= 50 else 30)
    if previa:
        fps = min(fps, 30)
    vol = _limitar(_num(est.get("volume_original_db"), VOLUME_PADRAO), VOLUME_MIN, VOLUME_MAX)

    # 1) pedaços (cada um com a sua velocidade), no tempo do vídeo final
    pedacos = []
    for s in p["segmentos"]:
        if s["o_ini"] >= total - 0.02:
            break
        for vid, cam, a, b, g in _fatiar(ctx["linha"], s["v_ini"], s["v_fim"]):
            o_ini = s["o_ini"] + (g - s["v_ini"]) * s["fator"]
            dur_o = min((b - a) * s["fator"], total - o_ini)
            if dur_o > 0.04:
                pedacos.append((vid, cam, a, b, s["fator"], round(dur_o, 3), s["fala"], o_ini, g))
    pecas = [pc for pc in p["pecas"] if pc["o_ini"] < total - 0.05 and pc["n_fim"] - pc["n_ini"] > 0.05]

    # 2) legendas (antes das imagens: entram em cada pedaço já no tempo final; o vídeo é gravado uma vez só)
    prog(0.03, "Escrevendo as legendas")
    fontes = trabalho / "fontes"
    if config.FONTES.exists() and not fontes.exists():
        shutil.copytree(config.FONTES, fontes)
    legs = []
    censura = cfg.get("censura") if isinstance(cfg.get("censura"), dict) else config.PADRAO.get("censura") or {}
    avisos_render = []
    pal_video = ctx["pal_video"]
    if item.get("legenda_trocas") and p.get("fala_camera"):      # 1.6.2 (E1): frases reescritas na aba "Legenda" (valem no cartão também)
        try:
            from . import legendas
            trs_l = {vid: {"palavras": legendas.aplicar_trocas((ctx["trs"].get(vid) or {}).get("palavras") or [],
                                                               item.get("legenda_trocas"), vid, curta=curta, cfg=cfg)}
                     for vid, _c, _i, _d in ctx["linha"]}
            pal_video = _palavras_linha(ctx["linha"], trs_l)
        except Exception as e:  # noqa: BLE001
            avisos_render.append(f"As frases reescritas da legenda não entraram ({str(e)[:120]}).")
    em_pe = H > W                     # legenda da fala e cartões: na medida cheia, seja 720p ou prévia (o libass ajusta o tamanho)
    if item.get("legendas", True) and p.get("fala_camera"):
        try:
            from . import canais, legendas
            pf = [(a, b, w, 0) for a, b, w in palavras_fala_na_saida(pal_video, p["segmentos"]) if a < total]
            if pf:
                legendas.gerar_ass(pf, total, "", config.aparencia(cfg), item.get("modo") or "auto", _mapa_censura(censura),
                                   str(trabalho / "fala.ass"), largura=1080 if em_pe else 1920, altura=1920 if em_pe else 1080,
                                   hora_algarismo=bool(cfg.get("hora_algarismo")),
                                   motorista=canais.eh_motorista(cfg, cfg.get("canal") or item.get("canal")))
                legs.append("fala.ass")
        except Exception as e:  # noqa: BLE001  (a legenda da fala é extra: o vídeo sai sem ela)
            avisos_render.append(f"Legenda da fala da câmera não entrou ({str(e)[:120]}).")
    if est.get("legenda_narracao", True):
        pal_saida = palavras_narracao_na_saida(narr.get("palavras") or [], pecas)
        if ass_narracao(pal_saida, W, H, censura, trabalho / "narr.ass", total,
                        hora_algarismo=bool(cfg.get("hora_algarismo"))):      # opção do canal (1.6.3)
            legs.append("narr.ass")

    plins = []
    if est.get("cartoes") is True:            # 1.8.1: cartão "R$ 300" na hora da fala, da narração e da câmera
        ditas = [(a, b, w) for a, b, w in palavras_narracao_na_saida(narr.get("palavras") or [], pecas)]
        ditas += [(a, b, w) for a, b, w in palavras_fala_na_saida(pal_video, p["segmentos"])]
        usados = _cartoes(cfg, item, ditas, pedacos, infos, total, W, H, trabalho, avisos_render)
        if usados:
            legs.append("cartoes.ass")
            from . import efeitos
            plins = efeitos.agendar_sfx([(t, "ding") for t, _x in usados], 4.0, total)

    # 3) cada pedaço vira um arquivo, um de cada vez (memória baixa), já com o encoder final
    # 1.6.3: modo seguro ("Gerar no modo seguro"): tudo no processador (libx264, a decodificação já é no processador
    # aqui) e teto maior. A narração não tem meme, emoji nem efeito de imagem; a legenda, o desfoque de placas, a
    # música e o bipe continuam iguais.
    seguro = bool(cfg.get("render_seguro")) and not previa

    def _exe(args_, dur_, cwd_=None):
        _executar(args_, dur_, cwd_, seguro=seguro)
    # 1.6.3: a prévia DESTE vídeo travou (cfg["_previa_travou"], posto por pipeline.renderizar só para este item):
    # vai direto ao processador, como o placa_item dos cortes/edição (renderizar._TRAVAS); os outros vídeos seguem
    # na placa
    previa_travou = bool(cfg.get("_previa_travou")) and not previa and not seguro
    enc = "libx264" if previa or seguro or previa_travou else midia.escolher_encoder(cfg.get("encoder", "auto"))
    queda = "a prévia travou; gravado direto pelo processador" if previa_travou else None

    def venc():
        return (["-c:v", "libx264", "-preset", "veryfast", "-crf", "27"] if previa else midia.args_encoder(enc))

    # placas de carro (1.4.1: sugerido ligado em vlog e narração): detector do app, sem os falsos da tela do celular
    placas_v: dict = {}
    if est.get("placas", True):
        for vid, cam, _i, dur_v in ctx["linha"]:
            placas_v[vid] = placas_plausiveis(cam, dur_v, infos[vid])
    # fala que já estava no som do vídeo (ex.: narração antiga): quase muda, para não ouvir duas vozes
    falas_antigas = (blocos_de_fala(ctx["pal_video"], ctx["V"])
                     if est.get("abaixar_fala_antiga", True) and est["tipo"] in ("montado", "bruto") else [])

    placas_usadas: set = set()

    def gravar_pedacos():
        lista_, soma_ = [], 0.0
        for k, (vid, cam, a, b, f, dur_o, fala, o_ini, g) in enumerate(pedacos):
            prog(0.05 + 0.75 * k / max(len(pedacos), 1), f"Montando as cenas ({k + 1} de {len(pedacos)})")
            inf = infos[vid]
            arq = trabalho / f"seg_{k:04d}.mkv"
            depois = ""
            if legs:   # a legenda usa o tempo do vídeo final: desloca, desenha e volta a zero
                depois = (f",setpts=PTS+{o_ini:.4f}/TB," + ",".join(f"ass={x}:fontsdir=fontes" for x in legs)
                          + ",setpts=PTS-STARTPTS")
            areas = [{"x": q["x"], "y": q["y"], "w": q["w"], "h": q["h"], "t0": max(q["inicio"] - a, 0.0),
                      "t1": min(q["fim"] - a, b - a), "placa": True, "trilha": q.get("trilha")}
                     for q in placas_v.get(vid) or []
                     if q["inicio"] < b and q["fim"] > a]
            placas_usadas.update((vid, q["inicio"], q["x"], q["y"]) for q in placas_v.get(vid) or []
                                 if q["inicio"] < b and q["fim"] > a)
            antes = ""
            if areas:
                from .editor_render import filtro_borrar
                # 1.7.3: com muitas placas o borrão usa uma máscara gravada aqui (o FFmpeg roda nesta pasta)
                antes = filtro_borrar({"borrar": areas, "inf": inf, "pasta_borrar": str(trabalho)}, k)
            filtro = _filtro_imagem(inf, W, H, f, fps, depois, antes)
            ganho = 0.0 if fala else vol
            mudo = [] if fala else [(max(x - g, 0.0) - 0.2, min(y - g, b - a) + 0.25) for x, y in falas_antigas
                                    if x < g + (b - a) and y > g]
            entradas = [midia.FFMPEG, "-v", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{(b - a) + 0.1:.3f}", "-i", cam]
            if inf.tem_audio:
                vol_f = (f"volume={ganho:.1f}dB" if not mudo else
                         "volume='if(" + "+".join(f"between(t,{x:.3f},{y:.3f})" for x, y in mudo)
                         + f",{10 ** (FALA_ANTIGA_DB / 20):.5f},{10 ** (ganho / 20):.5f})':eval=frame")
                filtro += (f";[0:a]asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,{vol_f},"
                           f"atempo={1 / f:.5f},aresample=48000,apad[a]")
            else:
                entradas += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
                filtro += ";[1:a]anull[a]"
            (trabalho / f"seg_{k:04d}.txt").write_text(filtro, encoding="utf-8")
            _exe(entradas + midia.args_filtro_arquivo(f"seg_{k:04d}.txt") +
                      ["-map", "[v]", "-map", "[a]", "-t", f"{dur_o:.3f}", *venc(), "-g", str(fps * 2),
                       "-pix_fmt", "yuv420p", *midia.TAGS_BT709, "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", arq.name],
                      dur_o, trabalho)
            lista_.append(f"file '{arq.name}'")
            soma_ += dur_o
        return lista_, soma_
    try:
        lista, soma = gravar_pedacos()
    except RuntimeError as e:
        if enc == "libx264":
            raise
        queda = f"{enc} falhou ({str(e)[-120:]}); gravado pelo processador"
        enc = "libx264"
        lista, soma = gravar_pedacos()
    (trabalho / "lista.txt").write_text("\n".join(lista) + "\n", encoding="utf-8")
    prog(0.82, "Juntando as cenas")
    _exe([midia.FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "lista.txt", "-c", "copy",
               "base.mkv"], soma, trabalho)
    for k in range(len(pedacos)):            # os pedaços já estão no base.mkv: libera o disco logo
        (trabalho / f"seg_{k:04d}.mkv").unlink(missing_ok=True)

    # 4) faixa da narração já no lugar (pedaços com o tempo da saída)
    prog(0.86, "Preparando a narração")
    partes, rot = [], []
    trat = ("aresample=48000,aformat=sample_rates=48000:channel_layouts=mono,highpass=f=70,"
            "acompressor=threshold=-20dB:ratio=3:attack=10:release=200")
    if pecas:
        # silêncio + pedaço + silêncio + pedaço... emendados (concat: cada pedaço cai exatamente no seu tempo)
        pecas_ord = sorted(pecas, key=lambda x: x["o_ini"])
        partes.append(f"[0:a]{trat},asplit={len(pecas_ord)}" + "".join(f"[p{i}]" for i in range(len(pecas_ord)))
                      if len(pecas_ord) > 1 else f"[0:a]{trat}[p0]")
        cursor = 0.0
        for i, pc in enumerate(pecas_ord):
            ini_o = max(pc["o_ini"], cursor)
            n0 = pc["n_ini"] + (ini_o - pc["o_ini"])
            d = min(pc["n_fim"] - n0, total - ini_o)
            if ini_o - cursor > 0.001:
                partes.append(f"anullsrc=r=48000:cl=mono,atrim=0:{ini_o - cursor:.4f}[s{i}]")
                rot.append(f"[s{i}]")
            if d <= 0.01:
                partes.append(f"[p{i}]anullsink")
                continue
            partes.append(f"[p{i}]atrim={n0:.4f}:{n0 + d:.4f},asetpts=PTS-STARTPTS,"
                          f"afade=t=in:d=0.03,afade=t=out:st={max(d - 0.05, 0):.4f}:d=0.05[q{i}]")
            rot.append(f"[q{i}]")
            cursor = ini_o + d
        bipes = bipes_na_saida(narr.get("palavras") or [], pecas, cfg) if est.get("bipe_palavrao", True) else []
        bipes = [(x, min(y, total)) for x, y in bipes if x < total]
        cola = f"{''.join(rot)}concat=n={len(rot)}:v=0:a=1,apad=whole_dur={total:.3f},atrim=0:{total:.3f}"
        if bipes:   # palavrão: a voz some na palavra e entra o bipe de 1 kHz (o mesmo do app), com rampa de 10 ms
            dentro = "+".join(f"between(t,{x:.3f},{y:.3f})" for x, y in bipes)
            env = "+".join(f"clip((t-{x:.3f})/0.01,0,1)*clip(({y:.3f}-t)/0.01,0,1)" for x, y in bipes)
            partes.append(f"{cola},volume='if({dentro},0,1)':eval=frame[nv]")
            partes.append(f"aevalsrc=exprs='0.12*sin(2*PI*1000*t)*({env})':s=48000:d={total:.3f}[bp]")
            partes.append("[nv][bp]amix=inputs=2:duration=first:normalize=0,"
                          "aformat=sample_rates=48000:channel_layouts=stereo[n]")
        else:
            partes.append(f"{cola},aformat=sample_rates=48000:channel_layouts=stereo[n]")
        (trabalho / "narr.txt").write_text(";\n".join(partes), encoding="utf-8")
        _exe([midia.FFMPEG, "-v", "error", "-y", "-i", arquivo] + midia.args_filtro_arquivo("narr.txt") +
                  ["-map", "[n]", "-c:a", "pcm_s16le", "narr.wav"], total, trabalho)
    else:
        _exe([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                   "-t", f"{total:.3f}", "-c:a", "pcm_s16le", "narr.wav"], total, trabalho)

    # 5) mistura final (o vídeo não é gravado de novo): narração na frente, som original baixo (nunca zerado) e
    #    abafado enquanto a narração fala; na fala da câmera do "misto" a narração está calada e o som volta cheio
    prog(0.9, "Misturando o som")
    # palavrão na fala da câmera (Misto): a voz some na palavra e entra o bipe (opção do canal)
    bip_fala = []
    if est.get("bipe_palavrao", cfg.get("bipe_palavrao", True)):
        for s in p["segmentos"]:
            if not s["fala"]:
                continue
            for w in ctx["pal_video"]:
                if s["v_ini"] <= w[0] < s["v_fim"] and e_palavrao(str(w[2]), cfg):
                    x = s["o_ini"] + (max(w[0] - 0.04, s["v_ini"]) - s["v_ini"]) * s["fator"]
                    y = s["o_ini"] + (min(w[1] + 0.04, s["v_fim"]) - s["v_ini"]) * s["fator"]
                    if x < total:
                        bip_fala.append((round(x, 3), round(min(y, total), 3)))
    mudo_fala = ("," + "volume='if(" + "+".join(f"between(t,{x:.3f},{y:.3f})" for x, y in bip_fala)
                 + ",0,1)':eval=frame") if bip_fala else ""
    graf = ["[1:a]asplit=2[nar][sc]", f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo{mudo_fala}[amb0]"]
    if est.get("abafar", True):
        graf.append("[amb0][sc]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=500[amb]")
    else:
        graf += ["[sc]anullsink", "[amb0]anull[amb]"]
    if bip_fala:
        env = "+".join(f"clip((t-{x:.3f})/0.01,0,1)*clip(({y:.3f}-t)/0.01,0,1)" for x, y in bip_fala)
        graf.append(f"aevalsrc=exprs='0.12*sin(2*PI*1000*t)*({env})':s=48000:d={total:.3f},"
                    "aformat=sample_rates=48000:channel_layouts=stereo[bpf]")
        graf.append("[nar][amb][bpf]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,"
                    f"aresample=48000,afade=t=out:st={max(total - 0.2, 0):.3f}:d=0.2[aout]")
    else:
        graf.append("[nar][amb]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,"
                    f"aresample=48000,afade=t=out:st={max(total - 0.2, 0):.3f}:d=0.2[aout]")
    # 1.6.1 (M1): música de fundo (a mesma escolha do lote), uma vez só sobre o áudio final inteiro: em loop até o fim,
    # abaixando sob a voz (narração e fala da câmera), com fade no fim. Nunca por pedaço (o loop recomeçaria a cada corte).
    mist, musica_nome = None, ""
    if cfg.get("musica_edicao"):
        mist, musica_nome = _musica_narracao(cfg, item, lote, narr, pecas, p, ctx, total, trabalho, avisos_render)
    com_musica = mist is not None
    if plins:                                  # o plim entra na mesma mistura final, com ou sem música
        from . import efeitos
        mist = mist or efeitos.Mistura(total)
        mist.sfx = plins
    if com_musica and est.get("original_mais_baixo") is True:
        # 1.6.2: "Som original mais baixo" com música: o som do vídeo desce mais 4 dB (a voz e o total seguem em
        # -14 LUFS / -1,5 dBTP: o loudnorm do fim é o mesmo)
        graf[1] = graf[1].replace("[amb0]", f",volume={ORIGINAL_MAIS_BAIXO_DB:.1f}dB[amb0]")
    if mist is not None:
        # a voz já sai normalizada (a música é medida contra ela); depois da música, normaliza o total de novo para
        # o volume final não subir: -14 LUFS e pico real -1,5 dBTP, como sem música
        graf[-1] = graf[-1].replace("[aout]", "[voz]")
        graf.append(mist.filtro("[voz]", 2, "mix"))
        graf.append("[mix]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")
    (trabalho / "final.txt").write_text(";\n".join(graf), encoding="utf-8")
    temp = trabalho / ("final" + saida.suffix)
    _exe([midia.FFMPEG, "-v", "error", "-y", "-i", "base.mkv", "-i", "narr.wav"]
              + (mist.entradas() if mist is not None else [])
              + midia.args_filtro_arquivo("final.txt")
              + ["-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                 "-t", f"{total:.3f}", "-movflags", "+faststart", temp.name], total, trabalho)
    saida.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(temp, saida)
    except OSError:
        shutil.copy2(temp, saida)
    lufs, pico = None, None
    try:
        from . import renderizar as rend
        lufs, pico = rend._medir_loudness(str(saida))[:2]
    except Exception:  # noqa: BLE001
        pass
    prog(1.0, "Pronto")

    # o que a tela e os capítulos precisam
    inicios, acc = [], 0.0
    for t in item.get("trechos") or []:
        inicios.append(round(acc, 2))
        acc += _num(t.get("fim")) - _num(t.get("inicio"))
    o_por_trecho = []
    for s in p["segmentos"]:
        for _vid, _cam, a, _b, g in _fatiar(ctx["linha"], s["v_ini"], s["v_fim"]):
            o_por_trecho.append(round(s["o_ini"] + (g - s["v_ini"]) * s["fator"], 2))
    item["inicios_trechos"] = o_por_trecho if len(o_por_trecho) == len(item.get("trechos") or []) else inicios
    n_anc = len([a for a in est.get("ancoras") or [] if a.get("ativa", True)])
    linha = (f"{NOMES[est['tipo']]}: {n_anc} âncora(s), velocidade {p['vel_min']:.2f}x a {p['vel_max']:.2f}x, "
             f"som original {vol:.0f} dB" + (" (abafado sob a narração)" if est.get("abafar", True) else "")
             + (f" e mais {abs(ORIGINAL_MAIS_BAIXO_DB):.0f} dB por causa da música"
                if com_musica and est.get("original_mais_baixo") is True else ""))
    if musica_nome:
        linha += f" · música {musica_nome}"
    if plins:
        linha += f" · {len(plins)} cartão(ões) de valor com plim"
    item["placas_borradas"] = len(placas_usadas)
    if seguro:
        linha += " · modo seguro (processador)"
    item["relatorio_render"] = {"placas_borradas": len(placas_usadas), "linha": linha, "encoder": enc, "queda": queda,
        "seguro": seguro, "etapas": {
        "total_s": round(time.time() - t0, 1)}, "avisos": list(p.get("avisos") or []) + avisos_render,
        "lufs": lufs, "pico_dbtp": pico, **({"musica": musica_nome} if musica_nome else {})}
    if not previa:
        est["resumo"] = _resumo(p)
        try:
            gravar_estado(lote, est)
        except OSError:
            pass
    for nome in ("base.mkv", "narr.wav"):
        (trabalho / nome).unlink(missing_ok=True)
    return round(total, 2)


def _rostos_na_saida(pedacos: list, infos: dict, t: float, W: int, H: int) -> list:
    """Rostos no vídeo final perto do tempo t: [(cx, cy, meia_altura)] normalizados, para o cartão não cobrir ninguém."""
    from . import rostos
    for vid, cam, a, b, fator, dur_o, _fala, o_ini, _g in pedacos:
        if not o_ini <= t < o_ini + dur_o:
            continue
        inf, no_video = infos[vid], a + (t - o_ini) / max(fator, 0.01)
        achados = rostos.amostrar(cam, max(no_video - 0.6, 0.0), min(no_video + 0.6, b + 0.6), inf)
        # o mesmo encaixe do _filtro_imagem: enche o quadro (formato igual) ou fica inteiro no meio (fundo desfocado)
        ex, ey = W / inf.largura, H / inf.altura
        e = max(ex, ey) if abs(ex / ey - 1) < 0.08 else min(ex, ey)
        fw, fh = inf.largura * e / W, inf.altura * e / H
        return [(0.5 + (cx - 0.5) * fw, 0.5 + (cy - 0.5) * fh, 0.625 * tam * inf.largura * e / H) for _t, fs in achados for cx, cy, tam in fs]
    return []


def _cartoes(cfg: dict, item: dict, palavras: list, pedacos: list, infos: dict, total: float, W: int, H: int, trabalho: Path,
             avisos: list) -> list:
    """Escreve cartoes.ass (os pop-ups de Estilo dos vídeos) e devolve os que entraram: [(tempo, texto)]. É extra: erro não impede o vídeo."""
    try:
        from . import canais, efeitos, legendas
        mot = canais.eh_motorista(cfg, cfg.get("canal") or item.get("canal"))
        ap = config.aparencia(cfg)
        cartoes = efeitos.cartoes_da_fala([w for w in sorted(palavras) if w[0] < total - legendas.dur_popup(ap["memes"].get("estilo_popup", "classico")) - 0.2],
                                          ap["memes"], mot)
        if not cartoes:
            return []
        for c in cartoes:
            c["rostos"] = _rostos_na_saida(pedacos, infos, c["t"], W, H)
        # na medida cheia, seja 720p ou prévia (a regra de lugar do cartão é em pixels dela; o libass ajusta o tamanho),
        # e nunca na faixa da legenda da narração/da fala
        em_pe = H > W
        usados = legendas.gerar_ass([], total, "", ap, item.get("modo") or "auto", {}, str(trabalho / "cartoes.ass"),
                                  largura=1080 if em_pe else 1920, altura=1920 if em_pe else 1080, mostrar_legendas=False,
                                  popups=cartoes, motorista=mot, reservado=[(0.56, 0.78) if em_pe else (0.74, 1.0)])
        fora = len(cartoes) - len(usados)
        if fora > 0:
            avisos.append(f"{fora} valor{'es' if fora > 1 else ''} sem cartão: não havia lugar livre na tela, longe do rosto.")
        return usados
    except Exception as e:  # noqa: BLE001
        avisos.append(f"Os cartões de valor não entraram ({str(e)[:120]}).")
        return []


def _musica_narracao(cfg: dict, item: dict, lote: str, narr: dict, pecas: list, p: dict, ctx: dict, total: float,
                     trabalho: Path, avisos: list):
    """(Mistura com a música, nome do arquivo) ou (None, ""). As falas (narração + câmera) no tempo final abaixam a
    música; o nível segue Volume da música (baixo/médio/alto) + o ajuste fino em %. Erro não impede o vídeo."""
    try:
        from . import efeitos
        falas = [(a, b) for a, b, _w in palavras_narracao_na_saida(narr.get("palavras") or [], pecas) if a < total]
        falas += [(a, b) for a, b, _w in palavras_fala_na_saida(ctx["pal_video"], p["segmentos"]) if a < total]
        mist = efeitos.Mistura(total)
        semente = f"{lote}|{item.get('id', '')}|{item.get('titulo', '')}"
        if not efeitos.preparar_musica(mist, cfg, semente, falas, Path(trabalho).resolve()):
            return None, ""
        return mist, Path(mist.musica[0]).name
    except Exception as e:  # noqa: BLE001
        avisos.append(f"A música de fundo não entrou ({str(e)[:120]}).")
        return None, ""


# ---------------------------------------------------------------- tela da revisão
def para_tela(lote: str, cfg: dict) -> dict:
    """Estado + plano calculado (para a revisão)."""
    est = ler_estado(lote)
    if not est:
        return {"ativo": False}
    out = {"ativo": True, "tipo": est["tipo"], "nome_tipo": NOMES[est["tipo"]], "nomes": NOMES,
           "sugestao": est.get("sugestao"), "tem_narracao": bool(est.get("arquivo")),
           "arquivo_nome": Path(est["arquivo"]).name if est.get("arquivo") else None,
           "desloc": est.get("desloc", 0.0), "volume_original_db": est.get("volume_original_db", VOLUME_PADRAO),
           "abafar": est.get("abafar", True), "legenda_narracao": est.get("legenda_narracao", True),
           "esticar": est.get("esticar", False), "estender": est.get("estender", False),
           "bipe_palavrao": est.get("bipe_palavrao", True), "encurtar_silencios": est.get("encurtar_silencios", True),
           "abaixar_fala_antiga": est.get("abaixar_fala_antiga", True), "placas": est.get("placas", True),
           "original_mais_baixo": est.get("original_mais_baixo", False) is True,
           "cartoes": est.get("cartoes", False) is True,
           "candidatos_visuais": [],
           "limites": {"volume_min": VOLUME_MIN, "volume_max": VOLUME_MAX, "desloc_max": DESLOC_MAX,
                       "ajuste_max": AJUSTE_MAX, "vel_min": VEL_MIN, "vel_max": VEL_MAX},
           "ancoras": [], "resumo": est.get("resumo")}
    if est["tipo"] in TIPOS_NARRACAO and est.get("arquivo"):
        narr = narracao_em_cache(est["arquivo"], cfg)
        if narr is None:
            out["resumo"] = {"avisos": ["A narração ainda não foi ouvida."]}
            return out
        ctx = _contexto(lote, cfg)
        atualizar_ancoras_auto(est, ctx, narr)
        p = planejar(est, ctx, narr)
        out["resumo"] = _resumo(p)
        out["duracao_narracao"] = _num(narr.get("duracao"))
        out["duracao_video"] = ctx["V"]
        f_v = _mapa_saida(p)
        for a in est.get("ancoras") or []:
            v_ef = a["v"] + _num(a.get("ajuste"))
            vid, t_local = _para_video(ctx["linha"], v_ef)
            o_alvo = _n_para_saida(a["n"], p["pecas"])
            o_real = f_v(v_ef)
            out["ancoras"].append({**{k: a.get(k) for k in ("id", "n", "v", "ajuste", "ativa", "auto", "nota",
                                                            "fala", "cena")},
                                   "video": vid, "v_local": round(t_local, 2),
                                   "erro": round(o_real - o_alvo, 2) if None not in (o_real, o_alvo) else None})
        out["candidatos_visuais"] = candidatos_visuais(est, p, ctx, narr)
    return out


def _n_para_saida(n: float, pecas: list):
    """Tempo da narração (original) -> tempo no vídeo final (None se aquele pedaço da narração ficou de fora)."""
    for pc in pecas:
        if pc["n_ini"] - 0.05 <= n <= pc["n_fim"] + 0.05:
            return pc["o_ini"] + (n - pc["n_ini"])
    return None


def _saida_para_video(o: float, p: dict):
    for s in p["segmentos"]:
        if s["o_ini"] - 1e-6 <= o <= s["o_fim"] + 1e-6:
            return s["v_ini"] + (o - s["o_ini"]) / max(s["fator"], 1e-6)
    return None


def candidatos_visuais(est: dict, p: dict, ctx: dict, narr: dict, maximo: int = 12) -> list:
    """Falas da narração que citam algo que aparece na tela (99, calculadora, Mercedes, carregador…) e ainda não
    têm âncora: a revisão mostra uma tira de quadros em volta de onde a fala cai hoje, para escolher a cena com um
    clique (vira uma âncora à mão)."""
    ancoradas = [a["n"] for a in est.get("ancoras") or [] if a.get("ativa", True)]
    dispensados = {round(_num(x), 1) for x in est.get("visuais_dispensados") or []}
    pal_n = narr.get("palavras") or []
    V = ctx["V"]
    out, ult = [], -99.0
    for w in sorted(pal_n, key=lambda x: _num(x[0])):
        t = _num(w[0])
        if _norm(w[2]) not in VISIVEIS or t - ult < 6 or round(t, 1) in dispensados:
            continue
        if any(abs(t - n) < 4 for n in ancoradas):
            continue
        o = _n_para_saida(t, p["pecas"])
        v_est = _saida_para_video(o, p) if o is not None else None
        if v_est is None:
            continue
        opcoes = []
        for d in (-6, -4, -2, 0, 2, 4, 6):
            v = round(_limitar(v_est + d, 0.0, max(V - 0.1, 0.0)), 2)
            vid, loc = _para_video(ctx["linha"], v)
            if not opcoes or abs(opcoes[-1]["v"] - v) > 0.5:
                opcoes.append({"v": v, "video": vid, "v_local": round(loc, 2), "rel": d})
        out.append({"id": f"C{len(out) + 1}", "n": round(t, 2), "palavra": str(w[2]).strip(" ,.?!"),
                    "fala": _trecho_texto(pal_n, t, 2, 4), "v_estimado": round(v_est, 2), "opcoes": opcoes})
        ult = t
        if len(out) >= maximo:
            break
    return out


def _mapa_saida(p: dict):
    segs = p["segmentos"]

    def f(v):
        for s in segs:
            if s["v_ini"] - 1e-6 <= v <= s["v_fim"] + 1e-6:
                return s["o_ini"] + (v - s["v_ini"]) * s["fator"]
        return None
    return f


def ajustar(lote: str, mudancas: dict, cfg: dict) -> dict:
    """Aplica os ajustes da revisão (tipo, deslocamento, volume, âncoras) e refaz o plano só com o cache."""
    from . import pipeline
    est = ler_estado(lote)
    if not est:
        plano = pipeline.ler(lote, "plano.json") or {}
        if plano.get("modo") != "edicao":
            raise ValueError("Só a edição completa tem tipo de vídeo.")
        est = _novo_estado("conversa", None, None)
    tipo = mudancas.get("tipo")
    if tipo is not None and not isinstance(tipo, str):
        raise ValueError("Tipo de vídeo desconhecido.")
    if tipo is not None:
        if tipo not in TIPOS:
            raise ValueError("Tipo de vídeo desconhecido.")
        if tipo in TIPOS_NARRACAO and not est.get("arquivo"):
            raise ValueError("Este lote foi criado sem narração. Para usar a narração, crie o lote de novo no "
                             "Estúdio escolhendo “Narração por cima”.")
        est["tipo"] = tipo
    if "desloc" in mudancas:
        est["desloc"] = round(_limitar(_num(mudancas["desloc"]), -DESLOC_MAX, DESLOC_MAX), 2)
    if "volume_original_db" in mudancas:
        est["volume_original_db"] = round(_limitar(_num(mudancas["volume_original_db"], VOLUME_PADRAO),
                                                   VOLUME_MIN, VOLUME_MAX), 1)
    for k in ("abafar", "legenda_narracao", "esticar", "estender", "bipe_palavrao", "encurtar_silencios",
              "abaixar_fala_antiga", "placas", "original_mais_baixo", "cartoes"):
        if k in mudancas:
            est[k] = bool(mudancas[k])
    por_id = {a["id"]: a for a in est.get("ancoras") or []}
    lista = mudancas.get("ancoras")
    for m in lista if isinstance(lista, list) else []:
        a = por_id.get(str(m.get("id"))) if isinstance(m, dict) else None
        if not a:
            continue
        if "ajuste" in m:
            a["ajuste"] = round(_limitar(_num(m["ajuste"]), -AJUSTE_MAX, AJUSTE_MAX), 2)
        if "ativa" in m:
            a["ativa"] = bool(m["ativa"])
    nova = mudancas.get("nova_ancora")
    if isinstance(nova, dict):
        n, v = _num(nova.get("n"), -1), _num(nova.get("v"), -1)
        if n < 0 or v < 0:
            raise ValueError("Informe o tempo na narração e o tempo no vídeo da nova âncora.")
        ids = {a["id"] for a in est.get("ancoras") or []}
        k = 1
        while f"M{k}" in ids:
            k += 1
        est.setdefault("ancoras", []).append({"id": f"M{k}", "n": round(n, 2), "v": round(v, 2), "ajuste": 0.0,
                                              "ativa": True, "auto": False, "nota": None, "fala": "", "cena": ""})
        est["ancoras"].sort(key=lambda a: a["n"])
    disp = mudancas.get("dispensar_visual")
    if disp is not None and not isinstance(disp, bool) and _num(disp, -1) >= 0:
        est.setdefault("visuais_dispensados", []).append(round(_num(disp), 2))
    apagar = mudancas.get("apagar_ancora")
    if isinstance(apagar, str) and apagar:
        est["ancoras"] = [a for a in est.get("ancoras") or [] if a["id"] != apagar or a.get("auto")]
    # o roteiro (plano.json) acompanha o tipo
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json") or {}
        item = plano.get("edicao") if plano.get("modo") == "edicao" else None
        if item is not None:
            if "trechos_fala" not in item:
                item["trechos_fala"] = [dict(t) for t in item.get("trechos") or []]
            era_juntar = item.get("tipo_video") == "juntar"
            item["tipo_video"] = est["tipo"]
            if era_juntar and est["tipo"] != "juntar":
                item["legendas"] = bool(cfg.get("legendas_edicao", True))
            if est["tipo"] in TIPOS_PROPRIO:
                fala = [dict(t) for t in item["trechos_fala"]]
                if tipo in ("conversa", "vlog") and not fala:
                    raise ValueError("Não achei fala nestes vídeos, então não dá para montar pela fala. Use “Só juntar os vídeos”.")
                dados = pipeline.ler(lote, "lote.json") or {}
                item["trechos"] = com_broll(fala, dados.get("videos") or [], bool(cfg.get("musica_edicao"))) \
                    if est["tipo"] == "vlog" else fala
                if est["tipo"] == "vlog":
                    item["placas_auto"] = bool(est.get("placas", True))
                item["tirar_pausas"] = bool(cfg.get("tirar_pausas", True))
                if est["tipo"] == "juntar":
                    aplicar_juntar(item, dados.get("videos") or [])
                item.pop("narracao", None)
                item.pop("duracao_narracao", None)
                item["duracao"] = round(sum(_num(t["fim"]) - _num(t["inicio"]) for t in item["trechos"]), 1)
                item["duracao_estimada"] = item["duracao"]
            else:
                narr = narracao_em_cache(est["arquivo"], cfg)
                if narr is not None:
                    ctx = _contexto(lote, cfg)
                    atualizar_ancoras_auto(est, ctx, narr)
                    p = planejar(est, ctx, narr)
                    est["resumo"] = _resumo(p)
                    aplicar_no_item(item, p, ctx)
                    item["duracao"] = round(sum(_num(t["fim"]) - _num(t["inicio"]) for t in item["trechos"]), 1)
                    item["duracao_estimada"] = p["duracao"]
            item["previa_estado"] = None if item.get("previa_estado") != "gerando" else item["previa_estado"]
            pipeline.gravar(lote, "plano.json", plano)
    if tipo is not None:              # 1.7.7: "Analisar de novo" respeita o tipo escolhido na revisão
        with config.trava(config.LOTES / lote / "lote.json"):
            dados = pipeline.ler(lote, "lote.json", {}) or {}
            if dados:
                dados["opcoes"] = dict(dados.get("opcoes") or {}, tipo_video=est["tipo"])
                pipeline.gravar(lote, "lote.json", dados)
    gravar_estado(lote, est)
    if item is not None and item.get("destino") in ("curto", "os_dois"):   # 1.6.1: a versão curta acompanha
        from . import versao_curta
        with config.trava(config.LOTES / lote / "plano.json"):
            plano = pipeline.ler(lote, "plano.json") or {}
            if plano.get("modo") == "edicao":
                versao_curta.calcular(lote, plano["edicao"], cfg)
                pipeline.gravar(lote, "plano.json", plano)
    return para_tela(lote, cfg)


def previa(lote: str, item: dict, cfg: dict, saida: Path, trabalho: Path, limite: float = 60.0) -> Path:
    alvo = dict(item)
    renderizar(lote, alvo, cfg, trabalho, saida, previa=True, limite=limite)
    return saida
