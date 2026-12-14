"""Renderiza um vídeo final: vertical 1080x1920 (cortes) ou horizontal 1920x1080 (edição completa).

Numa exportação só: enquadramento (segue o rosto), cortes secos nas pausas (cada pedaço com microfade de áudio,
sem estalo, e zoom alternado para não parecer um "pulo"), zoom de ênfase, transições só nas pontas das cenas,
emojis de reação, pop-up de dinheiro, selo do canal, legendas, tela final, efeitos sonoros e música.
Edições longas (muitos trechos) são montadas em blocos para não estourar a linha de comando do Windows.
"""
import hashlib
import json
import math
import re
import shutil
import time
import unicodedata
from pathlib import Path

import numpy as np

from . import config, efeitos, legendas, midia, pausas, privacidade, rostos, telafinal

FADE_PEDACO = 0.008       # microfade de áudio em cada emenda (evita o "clique")
DUR_TELA_FINAL = 2.0
FADE_TELA_FINAL = 0.25
ZOOM = 1.10               # zoom dos pedaços alternados nos cortes secos
TAMANHOS = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}
TRECHOS_POR_BLOCO = 10
EMOJIS_MAX = 4
# transições (só nas pontas: os últimos D s de uma cena e os primeiros D s da seguinte viram um pedaço só)
TRANSICOES = {"chicote": 0.2, "preto": 0.4, "jcut": 0.3}
FOLGA_TRANSICAO = 0.25    # o pedaço precisa ter pelo menos D + isto para receber a transição
# decodificação pela placa de vídeo (4K da GoPro pesa no processador); "-hwaccel auto" cai para o processador
# sozinho se a placa não suportar. Removido na segunda tentativa se algo falhar.
HWACCEL = midia.HWACCEL
# layout "cinema" (vídeo deitado inteiro dentro do vertical): largura da imagem nítida em relação à tela.
# 1,2 = escolha manual "Vertical com fundo desfocado" (mostra quase a cena toda); 1,8 = quando o app decide
# sozinho (cena sem rosto): a imagem ocupa ~57% da altura em vez de ~38% (antes sobrava fundo demais)
AMP_CINEMA_MANUAL = 1.2
AMP_CINEMA_AUTO = 1.8
# recorte que segue o rosto: altura em fração da fonte e onde ficam os olhos no quadro final. Com o rosto baixo
# (câmera alta, olhos abaixo de 45% da altura) o recorte normal não tem folga para subir o rosto e a legenda
# (68%) cai em cima dos óculos: recorta 85% da altura (zoom ~1,05x; 4K ainda dá ~1033 px de largura)
ALT_ROSTO, ALT_ROSTO_BAIXO = 1 / 1.12, 0.85
TAM_ROSTO = 0.06          # rosto "de verdade" (largura em fração do quadro): o mesmo limiar no auto e nos pedaços
OLHOS_Y, OLHOS_Y_BAIXO = 0.40, 0.39
# recorte vertical que segue o rosto só vale a pena se a fonte tiver resolução (4K: ~1084 px de largura)
LARG_MIN_RECORTE = 900
# final do corte: respiro depois da última palavra e fade do áudio
# fim do corte: a pausa depois da última palavra é procurada de +0,35 a +1,2 s, relativa ao ruído de fundo
RESPIRO_MIN, RESPIRO_MAX = 0.35, 1.2
PAUSA_DB = 3.0            # pausa = até 3 dB acima do fundo (p10 do volume ao redor)
VOLTA_DB = 6.0            # som que volta acima de fundo + 6 dB logo depois = ainda tem fala/risada
FADE_FINAL = 0.2          # fade do áudio no fim do vídeo (depois da limpeza de voz e da música)
# planos (trocas de câmera dentro do trecho): trocas a menos de 0,6 s viram uma só; plano com menos de 1,5 s fica
# com o vizinho (a tela não "pisca"); layout, recorte e altura da legenda são decididos UMA vez por plano
PLANO_TROCA_MIN = 0.6
PLANO_MIN = 1.5
PLANO_CURTO_FIXO = 4.0    # plano curto (até 4 s): recorte parado no lugar do rosto; mais longo (GoPro fixa): segue
# punch-in pela voz: zoom de 1,12 (1,10 se a fonte for 1080p), entra em 0,25 s (ease-out), segura até 1 s, sai em
# 0,45 s. No máximo 1 a cada 6 s e 2 a cada 30 s, nunca em cinema/sem rosto, nem a menos de 1 s de outro elemento
PUNCH_AMP, PUNCH_AMP_1080 = 0.12, 0.10
PUNCH_ESPACO, PUNCH_POR_30S = 6.0, 2
# memes automáticos (no máximo 1 por corte, só numa pausa de verdade, nunca por cima da fala)
MEME_DUR = {"video": (0.8, 2.0), "som": (0.8, 2.0), "imagem": (1.0, 1.5)}
MEME_LU_ABAIXO = 5.0      # o som do meme fica 5 LU abaixo da fala (-14 LUFS): -19 LUFS
MEME_LARG = 0.48          # miniatura: 48% da largura, no terço de cima
# volume final: -14 LUFS (±0,5) e pico real até -1,5 dBTP; fora disso, uma passada de correção só no áudio
LUFS_ALVO, LUFS_TOL, PICO_MAX = -14.0, 0.4, -1.5


def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:40] or "corte"


# ---------- enquadramento ----------
def _dims(modo: str, inf: midia.InfoVideo, alt: float | None = None) -> tuple:
    """(largura, altura) do recorte em pixels da fonte. alt: altura do recorte "rosto" em fração da altura da
    fonte (padrão 1/1,12; rosto baixo no quadro: 0,85, ver _alt_rosto)."""
    ih = inf.altura - inf.altura % 2
    if modo == "rosto":   # recorte 9:16 um pouco menor que a altura total: dá espaço para posicionar os olhos
        hc = int(ih * (alt or ALT_ROSTO)) // 2 * 2
        return min(inf.largura, int(hc * 9 / 16) // 2 * 2), hc
    if modo == "duplo":   # cada metade é 9:8
        return min(inf.largura, int(ih * 9 / 8) // 2 * 2), ih
    return inf.largura - inf.largura % 2, ih


def _escala(dst_w: int, dst_h: int, src_w: int, src_h: int) -> str:
    """scale com lanczos e, se estiver ampliando bastante, uma nitidez leve."""
    f = f"scale={dst_w}:{dst_h}:flags=lanczos"
    if dst_w / max(src_w, 1) >= 1.3:
        f += ",unsharp=5:5:0.5"
    return f


def _fundo_desfocado(ow: int, oh: int) -> str:
    """Fundo ampliado e desfocado (feito em baixa resolução: bem mais rápido)."""
    return (f"scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},"
            f"scale={max(ow // 4, 2) // 2 * 2}:{max(oh // 4, 2) // 2 * 2},gblur=sigma=10,"
            f"scale={ow}:{oh},eq=brightness=-0.05:saturation=1.25")


def _geo_cinema(ow: int, oh: int, inf: midia.InfoVideo, amp: float = AMP_CINEMA_MANUAL) -> tuple:
    """(largura, altura, y do topo) da imagem nítida no layout cinema (horizontal dentro do vertical)."""
    fw = int(ow * amp) // 2 * 2
    fh = int(fw * inf.altura / inf.largura) // 2 * 2
    y = int(max(min(oh * 0.45 - fh / 2, oh - fh), 0)) if fh <= oh else (oh - fh) // 2
    return fw, fh, y


def _filtro_layout(i, modo: str, inf: midia.InfoVideo, ow: int, oh: int, cmd_a: str, cmd_b: str,
                   y_a: int, y_b: int, amp: float = AMP_CINEMA_MANUAL, alt: float | None = None) -> str:
    """Filtros que transformam [s{i}] em ow x oh, saída [lay{i}]. amp: largura da imagem no layout cinema."""
    if modo == "cinema" and oh > ow and not inf.vertical:
        # horizontal num vídeo vertical: imagem ampliada (amp x a largura) no centro, fundo desfocado
        fw, fh, y = _geo_cinema(ow, oh, inf, amp)
        return (f"[s{i}]split=2[bg{i}][fg{i}];[bg{i}]{_fundo_desfocado(ow, oh)}[bgb{i}];"
                f"[fg{i}]{_escala(fw, fh, inf.largura, inf.altura)},crop={ow}:{fh}[fgs{i}];"
                f"[bgb{i}][fgs{i}]overlay=0:{y}[lay{i}]")
    if modo in ("vertical", "cinema"):
        mesma_proporcao = abs(inf.largura / inf.altura - ow / oh) < 0.02
        if mesma_proporcao:
            return f"[s{i}]{_escala(ow, oh, inf.largura, inf.altura)}[lay{i}]"
        # vídeo inteiro por cima de uma versão ampliada e desfocada dele mesmo
        return (f"[s{i}]split=2[bg{i}][fg{i}];[bg{i}]{_fundo_desfocado(ow, oh)}[bgb{i}];"
                f"[fg{i}]scale={ow}:{oh}:force_original_aspect_ratio=decrease:flags=lanczos[fgs{i}];"
                f"[bgb{i}][fgs{i}]overlay=(W-w)/2:(H-h)/2[lay{i}]")
    cw, ch = _dims(modo, inf, alt)
    if modo == "rosto":
        return (f"[s{i}]sendcmd=f={cmd_a},crop@ca{i}=w={cw}:h={ch}:x={(inf.largura - cw) // 2}:y={y_a},"
                f"{_escala(ow, oh, cw, ch)}[lay{i}]")
    # duplo: dois recortes empilhados (rosto da esquerda em cima) com uma linha divisória
    meia = oh // 2
    return (f"[s{i}]split=2[da{i}][db{i}];"
            f"[da{i}]sendcmd=f={cmd_a},crop@ca{i}=w={cw}:h={ch}:x=0:y={y_a},{_escala(ow, meia, cw, ch)}[ta{i}];"
            f"[db{i}]sendcmd=f={cmd_b},crop@cb{i}=w={cw}:h={ch}:x={inf.largura - cw}:y={y_b},"
            f"{_escala(ow, meia, cw, ch)}[tb{i}];"
            f"[ta{i}][tb{i}]vstack=inputs=2,drawbox=x=0:y={meia - 4}:w={ow}:h=8:color=black@0.9:t=fill[lay{i}]")


def _preferir_recorte(inf: midia.InfoVideo, amostras: list, frac_min: float = 0.12, seguidas_min: int = 8):
    """No modo automático, o detector só escolhe o recorte que segue o rosto com rosto em 30% da cena; abaixo
    disso ia tudo para o layout cinema (vídeo pequeno no meio, muito fundo desfocado). Com fonte de alta
    resolução (4K: o recorte 9:16 ainda tem ~1084 px de largura, sem ampliar) vale recortar mesmo com rosto em
    só parte da cena: os pedaços sem rosto abrem sozinhos no cinema (_pedacos). Devolve as amostras sem os
    "rostos" minúsculos (falso positivo no painel, que puxariam o recorte para o lado errado) ou None."""
    if inf.vertical or not amostras:
        return None
    cw, _ = _dims("rosto", inf)
    if cw < LARG_MIN_RECORTE:          # 1080p/2.7K: o recorte sairia ampliado (borrado); fica o cinema
        return None
    limpas = rostos.Amostras((t, [f for f in fs if f[2] >= TAM_ROSTO]) for t, fs in amostras)
    limpas.luma = getattr(amostras, "luma", [])
    com = [bool(fs) for _, fs in limpas]
    maior, seq = 0, 0
    for c in com:
        seq = seq + 1 if c else 0
        maior = max(maior, seq)
    if sum(com) / len(com) < frac_min or maior < seguidas_min:   # rosto de verdade, por ~1,5 s seguidos
        return None
    return limpas


def _fim_com_respiro(palavras: list, a: float, b: float, db, dur_arq: float, vad: list | None = None):
    """Fim do corte (tempo do vídeo original), nos dois sentidos (pode alongar ou encurtar o trecho):
    procura de 0,35 a 1,2 s depois do fim da última palavra (sempre antes da próxima fala - 0,08 s e do fim do
    arquivo) a primeira PAUSA de verdade: mínimo local até 3 dB acima do ruído de fundo, sem som alto (fala,
    risada) nos 0,2 s seguintes. Tudo relativo ao fundo: no carro o ruído fica em ~-18 dB e nunca chega a -35.
    Sem pausa na janela: o ponto mais baixo dela (ou o fim planejado, se ele vai além e o som continua alto,
    ex.: risada comprida). None se o trecho não termina em fala (cena de estrada: fica como está)."""
    ws = [w for w in palavras if a <= float(w[0]) < b]
    if not ws:
        return None
    ult = ws[-1]
    dur_arq = float(dur_arq) if dur_arq and dur_arq > 0 else float("inf")
    # (o Whisper às vezes marca a última palavra passando do fim do arquivo)
    fim_fala = min(float(ult[1]), float(ult[0]) + max(0.6, 0.09 * len(str(ult[2])) + 0.2), dur_arq)
    if b - fim_fala > 3.0:              # o trecho continua bem depois da fala (de propósito): não mexe
        return None
    prox = min((float(w[0]) for w in palavras if float(w[0]) > float(ult[0]) + 1e-3), default=None)
    # teto de TODO retorno: nunca passa do arquivo (imagem e som com a mesma duração) nem entra na próxima fala
    limite = min(dur_arq, prox - 0.08 if prox is not None else dur_arq)
    lo, hi = fim_fala + RESPIRO_MIN, min(fim_fala + RESPIRO_MAX, limite)
    if hi <= lo:                        # a próxima fala vem colada (ou o arquivo acaba): termina no limite
        return round(limite, 3)
    if db is None or not len(db):
        return round(min(fim_fala + 0.6, hi), 3)
    P = pausas.PASSO

    def nivel(t):
        return float(db[min(max(int(t / P), 0), len(db) - 1)])

    janela = db[max(int((fim_fala - 8) / P), 0): int((fim_fala + 3) / P) + 1]
    fundo = float(np.percentile(janela, 10)) if len(janela) else float(np.percentile(db, 10))
    pausa, alto = fundo + PAUSA_DB, fundo + VOLTA_DB
    t0 = int(np.ceil(lo / P - 1e-6))
    pontos = [k * P for k in range(t0, int(hi / P) + 1)]
    for t in pontos:
        v = nivel(t)
        if v > pausa or v > nivel(t - P) or v > nivel(t + P):
            continue
        seguinte = [nivel(t + k * P) for k in range(1, 5)]          # 0,2 s depois
        if max(seguinte) < alto:
            return round(min(t + P / 2, hi), 3)
    if b > hi and nivel(hi) >= alto:     # som alto até o fim da janela (risada longa): fica o fim planejado
        return None
    if not pontos or min(nivel(t) for t in pontos) >= alto:   # risada a janela inteira: vai até o fim dela
        return round(hi, 3)
    t = min(pontos, key=nivel)
    return round(min(t + P / 2, hi), 3)


def _alt_rosto(amostras: list) -> float:
    """Altura do recorte "rosto": 85% da fonte quando os olhos ficam baixos no quadro (mediana > 45%)."""
    cy = rostos.altura_olhos(amostras) if amostras else None
    return ALT_ROSTO_BAIXO if cy is not None and cy > 0.45 else ALT_ROSTO


def _comandos_enquadramento(pasta: Path, i: int, modo: str, inf, amostras, d, alt: float | None = None) -> tuple:
    """Grava os comandos de movimento do recorte; devolve (arq_a, arq_b, y_a, y_b)."""
    cmd_a, cmd_b = f"cmd_a{i}.txt", f"cmd_b{i}.txt"
    cw, ch = _dims(modo, inf, alt)
    folga = inf.altura - inf.altura % 2 - ch
    olhos = OLHOS_Y_BAIXO if alt and alt < ALT_ROSTO else OLHOS_Y

    def y_para(lado):
        cy = rostos.altura_olhos(amostras, lado)
        if cy is None or folga <= 0:
            return folga // 2 // 2 * 2
        return int(min(max(cy * inf.altura - olhos * ch, 0), folga)) // 2 * 2

    y_a = y_b = 0
    if modo == "rosto":
        y_a = y_para(None)
        (pasta / cmd_a).write_text(
            rostos.comandos_crop(amostras, rostos.trilha(amostras), f"crop@ca{i}", inf.largura, cw, d)
            or f"0.0 crop@ca{i} x {(inf.largura - cw) // 2};\n", encoding="utf-8")
    elif modo == "duplo":
        for lado, nome, arq in (("esq", f"crop@ca{i}", cmd_a), ("dir", f"crop@cb{i}", cmd_b)):
            (pasta / arq).write_text(
                rostos.comandos_crop(amostras, rostos.trilha(amostras, lado), nome, inf.largura, cw, d)
                or f"0.0 {nome} x 0;\n", encoding="utf-8")
    return cmd_a, cmd_b, y_a, y_b


# ---------- montagem dos trechos ----------
def _pontas(pedacos: list, d_in: float, d_out: float) -> list:
    """Separa a "cabeça" (primeiros d_in s) e a "cauda" (últimos d_out s) da cena para a transição.
    Devolve [(ini, fim, aberto, emenda_seca, papel, quadro_parado)] com papel "", "cabeca" ou "cauda"."""
    peds = [(x, y, ab, seca, "", g) for x, y, ab, seca, g in pedacos]
    if d_in:
        x, y, ab, _, _, g = peds[0]
        peds[0:1] = [(x, x + d_in, ab, True, "cabeca", g), (x + d_in, y, ab, False, "", g)]
    if d_out:
        x, y, ab, seca, papel, g = peds[-1]
        peds[-1:] = [(x, y - d_out, ab, seca, papel, g), (y - d_out, y, ab, False, "cauda", g)]
    return peds


def _cabe_transicao(pedacos: list, d_in: float, d_out: float) -> bool:
    """A cena tem pedaço comprido o bastante nas pontas para a transição (senão fica o corte seco)."""
    if not pedacos:
        return False
    if any(p[4] is not None for p in (pedacos[0], pedacos[-1])):   # ponta com imagem parada: corte seco
        return False
    if len(pedacos) == 1:
        x, y = pedacos[0][:2]
        return y - x >= d_in + d_out + FOLGA_TRANSICAO
    ok_in = not d_in or pedacos[0][1] - pedacos[0][0] >= d_in + FOLGA_TRANSICAO
    ok_out = not d_out or pedacos[-1][1] - pedacos[-1][0] >= d_out + FOLGA_TRANSICAO
    return ok_in and ok_out


def _subtrair(rel: list, s0: float, s1: float) -> list:
    out = []
    for x, y in rel:
        for p0, p1 in ((x, min(y, s0)), (max(x, s1), y)):
            if p1 - p0 > 0.04:
                out.append((p0, p1))
    return out


def _quadro_bom(s0: float, s1: float, lumas: list, d: float, src: str, a: float):
    """Tempo (relativo ao trecho) do quadro bom mais próximo de um trecho preto: antes dele, depois dele e,
    se o trecho todo estiver preto, até 3 s antes/depois do trecho (fora dele: tempo < 0 ou > d)."""
    bons = [t for t, *v in lumas if not rostos.escuro(*v)]
    antes = [t for t in bons if t <= s0]
    depois = [t for t in bons if t >= s1]
    if antes:
        return max(antes)
    if depois:
        return min(depois)
    try:
        fora = [t for t, *v in rostos.luma(src, max(a - 3.0, 0.0), a) if not rostos.escuro(*v)]
        if fora:
            return max(fora) - min(a, 3.0)
        fora = [t for t, *v in rostos.luma(src, a + d, a + d + 3.0) if not rostos.escuro(*v)]
        if fora:
            return d + min(fora)
    except Exception:
        pass
    return None


def _congelar(pedacos: list, congelar: list) -> list:
    """Divide os pedaços nas bordas dos trechos pretos com fala: lá o som continua e a imagem fica parada no
    quadro bom mais próximo. Devolve [(ini, fim, aberto, emenda_seca, quadro_parado ou None)]."""
    out = []
    for x, y, ab, seca in pedacos:
        cortes = sorted({x, y} | {c for s0, s1, _ in congelar for c in (s0, s1) if x < c < y})
        for k, (p0, p1) in enumerate(zip(cortes, cortes[1:])):
            if p1 - p0 < 1e-3:
                continue
            meio = (p0 + p1) / 2
            g = next((g for s0, s1, g in congelar if s0 <= meio < s1), None)
            out.append((p0, p1, ab, seca if k == 0 else False, g))
    return out


def _picos_no_pedaco(enfase: list, x: float, y: float) -> list:
    """Ênfases (tempo relativo ao trecho) que cabem inteiras no pedaço [x, y): o zoom precisa voltar ao normal
    antes do fim do pedaço (senão a emenda seguinte não muda de escala e parece um "pulo")."""
    picos = []
    for e in enfase:
        r = e - x
        if r < 0.15 or e >= y:
            continue
        segura = min(1.0, (y - x) - 0.05 - (r - 0.1) - 0.25 - 0.45)
        if segura >= 0.4 and all(abs(r - p) >= efeitos.DUR_ENFASE for p, _ in picos):
            picos.append((r, segura))
    return picos


def _grafo(trechos: list, ow: int, oh: int, fps: int, zoom: bool, n_pedaco: int, amp_enfase: float = 0.10) -> tuple:
    """trechos: [{src, a, d, ints (relativos ao início), modo, inf, cmd_a, cmd_b, y_a, y_b, trans, enfase}].
    trans = (tipo, D): transição da cena anterior para esta (chicote | preto | jcut), feita só nas pontas:
    a cauda da anterior e a cabeça desta viram um pedaço de D s (a sincronia fica exata e a memória, baixa).
    Devolve (entradas, filtros, n_pedaco) e deixa o resultado em [cv][ca]."""
    entradas, filtros, rotulos = [], [], []
    extras = []        # entradas a mais: quadro bom de fora do trecho (trecho todo preto com fala)
    pendente = None    # cauda da cena anterior: (vídeo, áudio) esperando a cabeça desta
    for i, t in enumerate(trechos):
        inf = t["inf"]
        # +0,1 s de folga: os pedaços estão na grade de quadros e o último pode passar meio quadro do fim
        entradas += ["-ss", f"{t['a']:.3f}", "-t", f"{t['d'] + 0.1:.3f}"] + HWACCEL + ["-i", t["src"]]
        # pedaços: (ini, fim, plano_aberto, emenda_seca, papel). plano_aberto = sem rosto na câmera (mostra tudo);
        # emenda_seca = começa depois de um corte de pausa (leva microfade e alterna o zoom)
        trans = t.get("trans") if i > 0 else None
        prox = trechos[i + 1].get("trans") if i + 1 < len(trechos) else None
        pedacos = _pontas(t["pedacos"], trans[1] if trans else 0.0, prox[1] if prox else 0.0)
        abertos = [p for p in pedacos if p[2]]
        fechados = [p for p in pedacos if not p[2]]
        if abertos and fechados:
            filtros.append(f"[{i}:v]fps={fps},setpts=PTS-STARTPTS,split=2[s{i}][s{i}c]")
        else:
            filtros.append(f"[{i}:v]fps={fps},setpts=PTS-STARTPTS[s{i}]")
        rot_layout = {}
        amp_cin = t.get("amp_cinema", AMP_CINEMA_MANUAL)
        # sempre um layout: trecho só com pedaços "abertos" (sem rosto) vai inteiro para o cinema
        if fechados:
            filtros.append(_filtro_layout(i, t["modo"], inf, ow, oh,
                                          t["cmd_a"], t["cmd_b"], t["y_a"], t["y_b"], amp_cin, t.get("alt_rosto")))
            rot_layout[False] = f"lay{i}"
        else:
            filtros.append(_filtro_layout(i, "cinema", inf, ow, oh, "", "", 0, 0, amp_cin))
            rot_layout[True] = f"lay{i}"
        if abertos and fechados:
            filtros.append(_filtro_layout(f"{i}c", "cinema", inf, ow, oh, "", "", 0, 0, amp_cin))
            rot_layout[True] = f"lay{i}c"
        for aberto, rot in rot_layout.items():
            meus = [j for j, p in enumerate(pedacos) if p[2] == aberto]
            filtros.append(f"[{rot}]setsar=1,format=yuv420p" + (f",split={len(meus)}" if len(meus) > 1 else "")
                           + "".join(f"[lv{i}_{j}]" for j in meus))
        k = len(pedacos)
        if inf.tem_audio:
            filtros.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS"
                           + (f",asplit={k}" if k > 1 else "") + "".join(f"[la{i}_{j}]" for j in range(k)))
        for j, (x, y, aberto, seca, papel, parado) in enumerate(pedacos):
            dur = y - x
            if seca:
                n_pedaco += 1
            pode_zoom = t["modo"] != "duplo" and not aberto
            com_zoom = zoom and pode_zoom and n_pedaco % 2 == 0
            z = (f",scale={int(ow * ZOOM) // 2 * 2}:{int(oh * ZOOM) // 2 * 2}:flags=bicubic,"
                 f"crop={ow}:{oh}:(iw-{ow})/2:(ih-{oh})*0.35") if com_zoom else ""
            if pode_zoom and not com_zoom and not papel and parado is None and t.get("enfase"):
                # zoom de ênfase só nos pedaços sem o punch-in fixo (os dois nunca somam)
                picos = _picos_no_pedaco(t["enfase"], x, y)
                if picos:
                    z = efeitos.expr_zoom(picos, ow, oh, amp_enfase)
                    t.setdefault("enfase_usada", []).extend(x + p for p, _ in picos)
            if parado is None:
                filtros.append(f"[lv{i}_{j}]trim=start={x:.3f}:end={y:.3f},setpts=PTS-STARTPTS{z}[pv{i}_{j}]")
            else:   # imagem preta com fala: o som segue e a imagem fica no quadro bom mais próximo
                n = max(int(round(dur * fps)), 1)
                laco = f"loop=loop={n - 1}:size=1:start=0,setpts=N/{fps}/TB"
                if 0 <= parado <= t["d"] - 1 / fps:
                    filtros.append(f"[lv{i}_{j}]trim=start={parado:.4f}:end={parado + 0.9 / fps:.4f},"
                                   f"setpts=PTS-STARTPTS,{laco}{z}[pv{i}_{j}]")
                else:     # quadro de fora do trecho: entrada própria, enquadramento aberto
                    filtros.append(f"[lv{i}_{j}]nullsink")
                    rot = f"{i}g{j}"
                    extras.append((rot, ["-ss", f"{max(t['orig_a'] + parado, 0):.3f}", "-t", "0.5",
                                         "-i", t.get("src_orig", t["src"])]))
                    filtros.append(f"[{{ENTRADA_{rot}}}:v]fps={fps},setpts=PTS-STARTPTS,trim=end_frame=1[s{rot}]")
                    if t["modo"] == "rosto" and not t.get("desfocado") and t.get("x_inicial") is not None:
                        cw, ch = _dims("rosto", inf, t.get("alt_rosto"))
                        filtros.append(f"[s{rot}]crop={cw}:{ch}:{t['x_inicial']}:{t['y_a']},"
                                       f"{_escala(ow, oh, cw, ch)}[lay{rot}]")
                    else:
                        filtros.append(_filtro_layout(rot, "cinema", t.get("inf_orig", inf), ow, oh, "", "", 0, 0,
                                                      amp_cin))
                    borrao = ",gblur=sigma=20" if t.get("desfocado") else ""   # sem a cópia desfocada: borra tudo
                    filtros.append(f"[lay{rot}]setsar=1,format=yuv420p{borrao},{laco}{z}[pv{i}_{j}]")
            if inf.tem_audio:
                fade_in = f",afade=t=in:st=0:d={FADE_PEDACO}" if seca and papel != "cabeca" else ""
                fim_seco = (j + 1 >= k or pedacos[j + 1][3]) and papel != "cauda"
                fade_out = f",afade=t=out:st={max(dur - FADE_PEDACO, 0):.3f}:d={FADE_PEDACO}" if fim_seco else ""
                filtros.append(f"[la{i}_{j}]atrim=start={x:.3f}:end={y:.3f},asetpts=PTS-STARTPTS"
                               f"{fade_in}{fade_out}[pa{i}_{j}]")
            else:
                filtros.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={dur:.3f}[pa{i}_{j}]")
            if papel == "cauda":
                pendente = (f"[pv{i}_{j}]", f"[pa{i}_{j}]")
            elif papel == "cabeca" and pendente:
                rotulos.append(_transicao(i, trans[0], trans[1], pendente, (f"[pv{i}_{j}]", f"[pa{i}_{j}]"),
                                          fps, ow, filtros))
                pendente = None
            else:
                rotulos.append(f"[pv{i}_{j}][pa{i}_{j}]")
    filtros.append("".join(rotulos) + f"concat=n={len(rotulos)}:v=1:a=1[cv][ca]")
    for k, (rot, args) in enumerate(extras):   # as entradas extras vêm depois das dos trechos
        entradas += args
        filtros = [f.replace(f"{{ENTRADA_{rot}}}", str(len(trechos) + k)) for f in filtros]
    return entradas, filtros, n_pedaco


def _transicao(i, tipo: str, d: float, cauda: tuple, cabeca: tuple, fps: int, ow: int, filtros: list) -> str:
    """Junta a cauda da cena anterior com a cabeça desta num pedaço de d s.
    chicote: desliza para o lado com desfoque horizontal; preto: mergulho no preto;
    jcut: a imagem ainda é da cena anterior, mas o som já é o da seguinte."""
    (tv, ta), (hv, ha) = cauda, cabeca
    if tipo == "jcut":
        filtros.append(f"{tv}null[ovv{i}]")
        filtros.append(f"{hv}nullsink")
        f_out, f_in = 0.08, 0.05
    else:
        nome = "fadeblack" if tipo == "preto" else "slideleft"
        # o slideleft deixa a coluna da borda sem imagem no 1º quadro (vira verde no yuv): espalha a borda antes do desfoque
        borrao = (f",fillborders=left=8:right=8:mode=smear,gblur=sigma={45 * ow / 1080:.1f}:sigmaV=0.01:steps=2"
                  if tipo == "chicote" else "")
        filtros.append(f"{tv}settb=1/{fps}[ova{i}x];{hv}settb=1/{fps}[ovb{i}x];"
                       f"[ova{i}x][ovb{i}x]xfade=transition={nome}:duration={d:.4f}:offset=0{borrao}[ovv{i}]")
        f_out = f_in = d
    filtros.append(f"{ta}afade=t=out:st=0:d={f_out:.3f}[ova{i}a];{ha}afade=t=in:st=0:d={f_in:.3f}[ovb{i}a];"
                   f"[ova{i}a][ovb{i}a]amix=inputs=2:normalize=0:duration=longest,asetpts=N/SR/TB[ova{i}]")
    return f"[ovv{i}][ova{i}]"


def _sem_hwaccel(args: list) -> list:
    out, i = [], 0
    while i < len(args):
        if args[i] == "-hwaccel":
            i += 2
            continue
        out.append(args[i])
        i += 1
    return out


def _pedacos(rel: list, amostras: list, tam_min: float | None = None, dur_min: float = 1.5) -> list:
    """Divide os intervalos mantidos onde a câmera fica sem rosto por 1,5 s ou mais (Danilo mostrando o celular,
    o painel, a estrada): nesses pedaços o enquadramento abre e mostra a imagem toda em vez de recortar no vazio."""
    tam_min = TAM_ROSTO if tam_min is None else tam_min
    sem_rosto = []
    if amostras:
        ini = None
        for t, fs in amostras + [(amostras[-1][0] + 1, [(0.5, 0.5, 1.0)])]:
            tem = any(f[2] >= tam_min for f in fs)
            if not tem and ini is None:
                ini = t
            elif tem and ini is not None:
                if t - ini >= dur_min:
                    sem_rosto.append((ini, t))
                ini = None
    out = []
    for x, y in rel:
        cortes = sorted({x, y} | {c for a, b in sem_rosto for c in (a, b) if x < c < y})
        for k, (p0, p1) in enumerate(zip(cortes, cortes[1:])):
            if p1 - p0 < 0.05:
                continue
            meio = (p0 + p1) / 2
            aberto = any(a <= meio < b for a, b in sem_rosto)
            out.append((p0, p1, aberto, k == 0))
    # trecho "aberto" curtinho (ex.: 0,2 s no começo da cena) vira um piscar de enquadramento: não vale a troca
    out = [(a, b, aberto and (b - a) >= 0.6, seca) for a, b, aberto, seca in out]
    return out or [(x, y, False, True) for x, y in rel]


PARADO_MAX = 120.0        # ffmpeg sem avançar (-progress) por esse tanto: travou


def _tempo_limite(dur: float) -> float:
    """Teto absoluto (bem folgado) de um ffmpeg de montagem: 120 s + 20x a duração do vídeo. Quem pega o
    travamento de verdade é o vigia de progresso (PARADO_MAX sem o tempo processado andar)."""
    return 120.0 + 20.0 * max(float(dur or 0.0), 0.0)


def _executar(args: list, pasta: Path, enc: str, dur: float | None = None) -> None:
    """Roda o ffmpeg; se falhar ou travar (ex.: driver AMF), tenta de novo tudo no processador (sem decodificar
    na placa e com libx264). Se travar num comando que já era esse, falha com mensagem clara (repetir não ajuda)."""
    limite = _tempo_limite(dur) if dur else None
    try:
        midia.rodar(args, cwd=str(pasta), timeout=limite, parado=PARADO_MAX, duracao=dur)
        return
    except midia.Travou as e:
        travou = e
    except RuntimeError:
        travou = None
    novo = _sem_hwaccel(args)
    if enc not in ("libx264", "previa", "intermediario"):
        i0, i1 = novo.index("-c:v"), novo.index("-pix_fmt")
        novo[i0:i1] = midia.args_encoder("libx264")
    if travou is not None and novo == list(args):
        raise RuntimeError("A montagem do vídeo travou (o FFmpeg parou de avançar) e foi interrompida. "
                           "Feche outros programas pesados e tente de novo; se repetir, reinicie o PC.") from travou
    try:
        midia.rodar(novo, cwd=str(pasta), timeout=limite, parado=PARADO_MAX, duracao=dur)
    except midia.Travou as e:
        raise RuntimeError("A montagem do vídeo travou duas vezes (com a placa de vídeo e só no processador) e foi "
                           "interrompida. Tente de novo com menos programas abertos.") from e


def _emojis_no_tempo(corte: dict, trechos_info: list, inicios: list) -> list:
    """Converte os emojis sugeridos (tempo do vídeo original) para o tempo do vídeo final."""
    out = []
    for e in (corte.get("emojis") or [])[:EMOJIS_MAX]:
        nome = str(e.get("emoji", "")).strip()
        if not (config.EMOJIS / f"{nome}.png").exists():
            continue
        for t, ini in zip(trechos_info, inicios):
            if t["video"] == e.get("video") and t["orig_a"] <= float(e.get("tempo", -1)) < t["orig_a"] + t["d"]:
                rel = pausas.mapear(float(e["tempo"]), [(x + t["orig_a"], y + t["orig_a"]) for x, y in t["ints"]])
                if rel is not None:
                    out.append((ini + rel, nome))
                break
    out.sort()
    filtrados = []
    for tm, nome in out:   # no máximo um a cada 3 s, e nunca nos primeiros 2 s (o gancho está na tela)
        if tm >= 2.0 and (not filtrados or tm - filtrados[-1][0] >= 3.0):
            filtrados.append((tm, nome))
    return filtrados


def _comentarios_no_tempo(corte: dict, trechos_info: list, inicios: list, total: float) -> list:
    """Comentários na tela (tempo do vídeo original) -> tempo do vídeo final. Nunca no gancho (2,5 s), no máximo 2,
    com 4 s entre eles."""
    out = []
    lista = corte.get("comentarios") or []
    validos = 0
    for c in lista if isinstance(lista, list) else []:
        if validos >= 2:               # no máximo 2 (contando só os bem formados)
            break
        # item mal formado (não é dict, "tempo": null, texto vazio) é pulado: nunca derruba o vídeo inteiro
        try:
            if not isinstance(c, dict):
                continue
            texto = legendas.texto_tela(c.get("texto"))[:44].strip()   # sem quebra de linha, tag ASS nem emoji
            tempo = c.get("tempo")
            if not texto or isinstance(tempo, bool) or not isinstance(tempo, (int, float, str)):
                continue
            tempo = float(tempo)
            if tempo != tempo or tempo in (float("inf"), float("-inf")):   # NaN/infinito
                continue
            validos += 1
            for t, ini in zip(trechos_info, inicios):
                if t["video"] == c.get("video") and t["orig_a"] <= tempo < t["orig_a"] + t["d"]:
                    rel = pausas.mapear(tempo, [(x + t["orig_a"], y + t["orig_a"]) for x, y in t["ints"]])
                    if rel is not None and 2.5 <= ini + rel <= total - 2.4:
                        out.append((ini + rel, texto))
                    break
        except (TypeError, ValueError, AttributeError, KeyError):
            continue
    out.sort()
    res = []
    for tm, tx in out:
        if not res or tm - res[-1][0] >= 4.0:
            res.append((tm, tx))
    return res


def _comentarios_com_rostos(corte: dict, info_trechos: list, inicios: list, total: float, popups: list,
                            ow: int, oh: int, ap: dict) -> list:
    """[(tempo, texto, rostos)]: cada comentário com os rostos visíveis durante ele (para a caixa ficar com folga
    do rosto). Quem decide se ele divide a tela com um pop-up é o gerar_ass (só ele sabe quais pop-ups entram)."""
    out = []
    for tm, tx in _comentarios_no_tempo(corte, info_trechos, inicios, total):
        dur = legendas.duracao_comentario(tx)
        rostos_c = []
        try:
            k = max((j for j, x in enumerate(info_trechos) if x["offset"] <= tm + 1e-6), default=0)
            info = info_trechos[k]
            r0, r1 = tm - info["offset"], tm + dur - info["offset"]
            t0, t1 = _inverso(r0, info["ints"]), _inverso(r1, info["ints"])
            am = [(t, fs) for t, fs in (info.get("amostras") or []) if t0 - 0.3 <= t <= t1 + 0.3]
            if not am and not info.get("amostras"):   # cinema sem análise: UMA leitura do trecho do comentário
                a0 = max(info["orig_a"] + t0 - 0.2, 0.0)
                am = [(a0 - info["orig_a"] + t, fs) for t, fs in
                      rostos.amostrar(info["src_orig"], a0, a0 + max(t1 - t0, 0.5) + 0.4, info["inf_orig"], fps=2.5)]
            for t, fs in am:
                rostos_c += _rostos_finais(info, [(t, fs)], t, ow, oh)
        except Exception:
            pass
        out.append((tm, tx, rostos_c))
    return out


def _x_inicial(arq: Path) -> int | None:
    """Posição x do recorte do rosto no começo do trecho (1ª linha do sendcmd)."""
    try:
        return int(arq.read_text(encoding="utf-8").split(";")[0].split()[-1])
    except Exception:
        return None


def _sem_sobreposicao(trechos: list) -> list:
    """Trechos seguidos do mesmo vídeo que se sobrepõem (ou quase se tocam) viram um só: senão ele fala a mesma
    frase duas vezes."""
    out = []
    for t in trechos:
        t = dict(t)
        if out and out[-1]["video"] == t["video"]:
            ant = out[-1]
            a0, b0, a1, b1 = float(ant["inicio"]), float(ant["fim"]), float(t["inicio"]), float(t["fim"])
            if a0 <= a1 < b0 + 0.05:          # começa dentro do anterior: junta
                ant["fim"] = max(b0, b1)
                ant["_n"] = ant.get("_n", 1) + 1
                continue
            if a1 < a0 < b1:                  # volta no tempo por cima do anterior: corta a parte repetida
                t["fim"] = a0
                if a0 - a1 < 0.3:
                    ant["_n"] = ant.get("_n", 1) + 1
                    continue
        out.append(t)
    return out


def _eh_edicao(corte: dict) -> bool:
    """Edição completa (vídeo longo) ou corte curto. O plano da edição tem "titulos" e id "E…"."""
    return bool(corte.get("edicao")) or "titulos" in corte or str(corte.get("id", "")).startswith("E")


def _tipo_transicao(cfg: dict, edicao: bool, ant: dict, trecho: dict, vid: str, a: float, primeira_fala: float | None,
                    ultima_fala_ant: float | None, fim_ant: float) -> str | None:
    """Transição entre a cena anterior e esta (None = corte seco, o padrão).
    Cortes: chicote só quando muda o vídeo ou a hora (outra corrida). Edição completa: mergulho no preto entre
    capítulos; J-cut quando a cena nova começa falando e a anterior termina sem fala."""
    if edicao:
        cap_a, cap_b = ant.get("capitulo") or "", trecho.get("capitulo") or ""
        if cfg.get("transicao_capitulos", True) and cap_a and cap_b and cap_a != cap_b:
            return "preto"
        d = TRANSICOES["jcut"]
        if (cfg.get("jcut_edicao", True) and primeira_fala is not None and primeira_fala <= 0.6
                and (ultima_fala_ant is None or ultima_fala_ant <= fim_ant - d - 0.05)):
            return "jcut"
        return None
    if cfg.get("chicote_cortes", True) and (vid != ant["video"] or abs(a - ant["orig_b"]) > 60):
        return "chicote"
    return None


def _inverso(r: float, ints: list) -> float:
    """Tempo depois de tirar as pausas (relativo ao trecho) -> tempo relativo ao início do trecho original."""
    acc = 0.0
    for x, y in ints:
        if r < acc + (y - x):
            return x + (r - acc)
        acc += y - x
    return ints[-1][1] if ints else r


def _rostos_popup(info: dict, r_final: float, ow: int, oh: int) -> list:
    """Rostos visíveis no vídeo final perto do momento r_final (relativo ao trecho): [(cx, cy, meia_altura)]
    normalizados, para o pop-up de dinheiro não cobrir os olhos."""
    tr = _inverso(r_final, info["ints"])
    amostras = [(t, fs) for t, fs in (info.get("amostras") or []) if abs(t - tr) <= 0.8]
    if not amostras:   # enquadramento sem análise de rosto (cinema/horizontal): olha só este pedacinho
        try:
            a0 = max(info["orig_a"] + tr - 0.6, 0.0)
            amostras = rostos.amostrar(info["src_orig"], a0, a0 + 1.2, info["inf_orig"])
        except Exception:
            amostras = []
    return _rostos_finais(info, amostras, tr, ow, oh)


def _rostos_finais(info: dict, amostras: list, tr: float, ow: int, oh: int) -> list:
    """Converte rostos das amostras (normalizados na fonte) para o quadro final do trecho no instante tr
    (relativo ao trecho original): [(cx, cy, meia_altura)] normalizados."""
    inf, modo = info["inf"], info["modo"]
    cw, ch = _dims(modo, inf, info.get("alt_rosto"))
    x_crop = (inf.largura - cw) / 2
    if modo == "rosto" and info.get("amostras"):   # onde o recorte (que segue o rosto) está nesse momento
        try:
            todas = info["amostras"]
            centros = rostos.trilha(todas)
            c = float(np.interp(tr, [t for t, _ in todas], centros))
            x_crop = min(max(c * inf.largura - cw / 2, 0), inf.largura - cw)
        except Exception:
            pass
    out = []
    for _, fs in amostras:
        for cx, cy, tam in fs:
            if modo == "rosto":
                fx = (cx * inf.largura - x_crop) / cw
                if -0.1 <= fx <= 1.1:   # só quem aparece dentro do recorte
                    out.append((fx, (cy * inf.altura - info["y_a"]) / ch, 0.625 * tam * inf.largura / ch))
            elif modo == "duplo":
                base, x0 = (0.0, 0) if cx < 0.5 else (0.5, inf.largura - cw)
                out.append(((cx * inf.largura - x0) / cw, base + 0.5 * cy, 0.3 * tam * inf.largura / ch))
            elif oh > ow and not inf.vertical:   # horizontal dentro do vertical (faixa no meio, cortada dos lados)
                fw, fh, yb = _geo_cinema(ow, oh, inf, info.get("amp_cinema", AMP_CINEMA_MANUAL))
                out.append(((cx * fw - (fw - ow) / 2) / ow, (yb + cy * fh) / oh, 0.625 * tam * fw / oh))
            else:
                out.append((cx, cy, 0.625 * tam * ow / oh))
    return out


def _inicios_planos(info_trechos: list) -> list:
    """Tempos (no vídeo final) em que o plano muda: começo de cada cena e de cada pedaço entre cortes secos
    (o zoom alterna) ou troca de enquadramento (rosto <-> cinema). A legenda fica numa altura só por plano."""
    out = []
    for info in info_trechos:
        out.append(float(info["offset"]))
        for p in info.get("pedacos", []):
            try:
                r = pausas.mapear(p[0], info["ints"])
                if r is not None:
                    out.append(float(info["offset"]) + r)
            except Exception:   # noqa: BLE001
                continue
    return sorted(set(round(t, 3) for t in out))


def _rostos_no_tempo(info_trechos: list, ow: int, oh: int, passo: float = 0.2) -> list:
    """Rostos no vídeo final ao longo do tempo, só das amostras que já existem (sem nova análise):
    [(tempo_final, [(cx, cy, meia_altura)])]. Serve para a legenda desviar dos olhos."""
    out = []
    for info in info_trechos:
        am = info.get("amostras") or []
        if not am or info.get("modo") not in ("rosto", "duplo"):
            continue
        ultimo = -1.0
        for t, fs in am:
            if t - ultimo < passo - 1e-6:
                continue
            r = pausas.mapear(t, info["ints"])
            if r is None:
                continue
            # pedaço "aberto" (sem rosto, layout cinema): os rostos não estão onde o recorte diria
            if any(p0 <= t < p1 and aberto for p0, p1, aberto, *_ in info.get("pedacos", [])):
                continue
            ultimo = t
            try:
                out.append((info["offset"] + r, _rostos_finais(info, [(t, fs)], t, ow, oh)))
            except Exception:
                continue
    return sorted(out, key=lambda x: x[0])


def _lugar_emoji(info_trechos: list, tm: float, ow: int, oh: int, lado: int) -> tuple:
    """Centro do emoji: ao lado do rosto (ou acima da cabeça, se o rosto ocupar a largura toda), sem cobrir a
    cara. Acima da cabeça só depois do gancho (que fica no topo nos primeiros segundos)."""
    if oh > ow:
        cand = [(0.80, 0.36), (0.20, 0.36), (0.80, 0.46), (0.20, 0.46), (0.80, 0.27), (0.20, 0.27)]
        if tm >= 6.5:
            cand += [(0.78, 0.20), (0.22, 0.20)]
    else:
        cand = [(0.80, 0.18), (0.20, 0.18), (0.80, 0.50), (0.20, 0.50)]
    k = max((j for j, x in enumerate(info_trechos) if x["offset"] <= tm + 1e-6), default=0)
    try:
        zonas = legendas.zonas_rosto(_rostos_popup(info_trechos[k], tm - info_trechos[k]["offset"], ow, oh), ow, oh)
    except Exception:
        zonas = []
    m = lado / 2

    def sobreposicao(c):
        x, y = c[0] * ow, c[1] * oh
        return sum(max(0.0, min(x + m, zx1) - max(x - m, zx0)) * max(0.0, min(y + m, zy1) - max(y - m, zy0))
                   for zx0, zx1, zy0, zy1 in zonas)

    melhor = min(cand, key=sobreposicao)   # min() fica com o primeiro em caso de empate (a ordem é a preferência)
    return int(melhor[0] * ow), int(melhor[1] * oh)


_F0_LOTE: dict = {}


def _f0_do_lote(videos: dict, transcricoes: dict):
    """Tom de referência (mediana de f0) da voz principal, calculado uma vez para o lote todo (todos os vídeos
    com transcrição) e igual para cada vídeo: num vídeo em que a passageira fala mais que o motorista, a
    referência do próprio vídeo seria a voz dela. None se vozes.referencia_do_lote ainda não existir."""
    try:
        from . import vozes
        if not hasattr(vozes, "referencia_do_lote"):
            return None
        itens = sorted((str(videos[v]), transcricoes[v].get("segmentos", []) or [])
                       for v in videos if v in transcricoes and isinstance(transcricoes.get(v), dict))
        if not itens:
            return None
        chave = tuple((c, len(s), s[0].get("ini") if s else None, s[-1].get("fim") if s else None) for c, s in itens)
        if chave not in _F0_LOTE:
            _F0_LOTE.clear()            # um lote por vez: não acumula memória
            _F0_LOTE[chave] = vozes.referencia_do_lote(itens)
        return _F0_LOTE[chave]
    except Exception:
        return None


def _trocar_arquivo(novo: Path, destino: Path) -> Path:
    """Põe o arquivo novo no lugar do antigo. No Windows, se o antigo estiver aberto (tocando na interface),
    não dá para substituir: salva com outro nome (…_v2) em vez de falhar."""
    import time
    for _ in range(10):
        try:
            novo.replace(destino)
            return destino
        except PermissionError:
            time.sleep(0.2)
    for n in range(2, 50):
        alt = destino.with_name(f"{destino.stem}_v{n}{destino.suffix}")
        try:
            novo.replace(alt)
            return alt
        except PermissionError:
            continue
    raise RuntimeError(f"Não consegui salvar {destino.name}: feche o vídeo se estiver aberto e tente de novo.")


def renderizar_corte(corte: dict, videos: dict, transcricoes: dict, cfg: dict,
                     pasta_trabalho: Path, saida: Path, progresso=None, previa: bool = False) -> float:
    """corte: {titulo_gancho, trechos:[{video, inicio, fim}], modo, desfocar, tirar_pausas, formato, legendas, emojis}.
    videos: id -> caminho; transcricoes: id -> transcrição. Retorna a duração final (s).
    previa=True: versão rápida e pequena para a revisão (sem desfoque e sem tela final)."""
    def prog(p, msg):
        if progresso:
            try:
                progresso(p, msg)
            except Exception:
                pass

    trechos = [t for t in corte.get("trechos", []) if t.get("video") in videos and float(t["fim"]) > float(t["inicio"])]
    trechos = _sem_sobreposicao(trechos)
    if not trechos:
        raise RuntimeError("Este corte não tem trechos válidos.")
    pasta_trabalho.mkdir(parents=True, exist_ok=True)
    fontes_local = pasta_trabalho / "fontes"
    if not fontes_local.exists():
        shutil.copytree(config.FONTES, fontes_local)

    ap = config.aparencia(cfg)
    formato = corte.get("formato", "vertical")
    W, H = TAMANHOS[formato]
    infos = {vid: midia.info(videos[vid]) for vid in {t["video"] for t in trechos}}
    qual = corte.get("qualidade")
    # 1440p só quando o original tem resolução para isso (GoPro 2.7K/4K, celular 4K); senão sai em 1080p
    menor_lado = min((min(i.largura, i.altura) for i in infos.values()), default=0)   # todos precisam aguentar
    fator = 1 / 2 if previa else (2 / 3 if qual == "720p" else 4 / 3 if qual == "1440p" and menor_lado >= 1440 else 1.0)
    ow, oh = int(W * fator) // 2 * 2, int(H * fator) // 2 * 2
    fps_cfg = str(cfg.get("fps_saida", "auto"))
    fps = int(fps_cfg) if fps_cfg.isdigit() else (60 if infos[trechos[0]["video"]].fps >= 50 else 30)
    if previa:
        fps = min(fps, 30)
    tirar = corte.get("tirar_pausas", cfg.get("tirar_pausas", True))
    max_pausa = float(cfg.get("pausa_max_cortes" if formato == "vertical" else "pausa_max_edicao", 0.7))
    zoom = bool(ap["memes"].get("zoom", True)) and tirar
    memes = ap["memes"]
    edicao = _eh_edicao(corte)
    usar_enfase = bool(memes.get("zoom_enfase", True))
    amp_enfase, espaco_enfase = (0.08, 20.0) if edicao else (0.10, 5.0)
    usar_popup = bool(memes.get("popup_dinheiro", True))
    usar_sfx = bool(cfg.get("sfx_edicao" if edicao else "sfx_cortes", not edicao))
    usar_musica = bool(cfg.get("musica_edicao" if edicao else "musica_cortes", False))
    cand_enfase = []   # (tempo_final, peso, índice em info_trechos, tempo relativo ao trecho)
    reac_final = []    # risadas/reações detectadas, no tempo do vídeo final (emoji só nelas)

    info_trechos, palavras, inicios, modos_usados, energias = [], [], [], [], {}
    outras_final, outras_por_video = [], {}      # frases de outra voz (passageira): legenda em outra cor
    ocultar = cfg.get("ocultar_dados_pessoais", True)
    sensiveis = {vid: privacidade.trechos_sensiveis(transcricoes.get(vid, {}).get("palavras", [])) if ocultar else []
                 for vid in {t["video"] for t in trechos}}
    mudos = []   # trechos do vídeo final com dado pessoal na fala (ficam sem som)
    offset = 0.0
    for i, t in enumerate(trechos):
        prog(0.03 + 0.35 * i / len(trechos), f"Enquadrando a cena {i + 1} de {len(trechos)}")
        vid = t["video"]
        inf = infos[vid]
        src = videos[vid]
        a = max(0.0, float(t["inicio"]))
        b = min(float(t["fim"]), inf.duracao) if inf.duracao else float(t["fim"])
        d = b - a
        if d <= 0.05:
            continue
        palavras_vid = transcricoes.get(vid, {}).get("palavras", [])

        # 0) final do corte: termina na primeira pausa de verdade depois da última palavra (de +0,35 a +1,2 s,
        # relativa ao ruído do carro), sem cortar a risada no meio, sem pegar a próxima fala nem passar do arquivo.
        # Vale nos dois sentidos: alonga ou encurta o fim planejado
        fim_respiro = None
        if i == len(trechos) - 1 and palavras_vid:
            try:
                if inf.tem_audio and vid not in energias:
                    energias[vid] = pausas.energia(src)
                fim_respiro = _fim_com_respiro(palavras_vid, a, b, energias.get(vid), inf.duracao or b)
            except Exception:
                fim_respiro = None
            if fim_respiro is not None and fim_respiro - a >= 0.5:
                b = fim_respiro
                d = b - a
            else:
                fim_respiro = None

        # 1) enquadramento
        modo_pedido = corte.get("modo") or "auto"
        modo = modo_pedido
        if formato == "horizontal":
            modo = "cinema"
        elif inf.vertical:
            modo = "vertical"
        amostras = rostos.amostrar(src, a, b, inf) if modo in ("auto", "rosto", "duplo") else []
        if modo == "auto":
            modo = rostos.decidir_modo(inf, amostras)
            if modo == "cinema":       # fonte 4K com rosto em parte da cena: recorte vertical seguindo o rosto
                filtradas = _preferir_recorte(inf, amostras)
                if filtradas is not None:
                    modo, amostras = "rosto", filtradas
        if modo in ("rosto", "duplo") and not amostras:
            modo = "cinema"
        modos_usados.append(modo)
        # layout cinema escolhido pela pessoa: mostra quase a cena toda; escolhido pelo app (cena sem rosto ou
        # pedaços sem rosto dentro do recorte): imagem maior, para não sobrar fundo desfocado demais
        amp_cinema = AMP_CINEMA_MANUAL if modo_pedido == "cinema" else AMP_CINEMA_AUTO

        # 2) pausas a remover (intervalos mantidos, relativos ao início do trecho)
        ints = [(a, b)]
        if tirar:
            if vid not in energias and inf.tem_audio:
                energias[vid] = pausas.energia(src)
            ints = pausas.intervalos(a, b, palavras_vid, energias.get(vid), max_pausa=max_pausa,
                                     vad=pausas.fala_vad(src) if inf.tem_audio else None)
            # o corte de pausas tira o silêncio depois da última fala: o respiro do final volta
            if fim_respiro is not None and ints and ints[-1][1] < fim_respiro <= ints[-1][1] + 1.5:
                ints[-1] = (ints[-1][0], fim_respiro)
        # na grade de quadros: cada pedaço vira um número inteiro de quadros, então o tempo planejado (legenda,
        # emojis, pop-ups) é exatamente o do vídeo montado (sem isso, ~5 ms de desvio a cada emenda se acumulam)
        q = lambda v: round(v * fps) / fps   # noqa: E731
        rel = [(q(max(x - a, 0.0)), q(min(y - a, d))) for x, y in ints]
        rel = [(x, y) for x, y in rel if y - x > 0.04] or [(0.0, q(d))]

        # 2b) imagem preta (câmera ligando, tapada, virada): sem fala, sai como uma pausa; com fala, o som fica
        # e a imagem para no quadro bom mais próximo (nunca tela preta no meio do vídeo)
        lumas = getattr(amostras, "luma", None)
        if lumas is None:
            try:
                lumas = rostos.luma(src, a, b)
            except Exception:
                lumas = []
        congelar = []
        pretos = rostos.escuros(lumas, d)
        escuros_ = rostos.escuros(lumas, d, minimo=0.3, criterio=lambda m, *_: m < rostos.ESCURO_MEDIA)
        vad = (pausas.fala_vad(src) if inf.tem_audio else []) if (pretos or escuros_) else []
        for s0, s1 in escuros_:   # escuro (mesmo com alguma luz) e sem ninguém falando: sai
            if not any(w[0] < a + s1 and pausas._fim_real(w) > a + s0 for w in palavras_vid) and not any(
                    min(v1, a + s1) - max(v0, a + s0) > 0.1 for v0, v1 in vad):
                rel = _subtrair(rel, q(s0), q(s1))
        if pretos:
            for s0, s1 in pretos:
                s0, s1 = q(s0), q(s1)
                # fala dentro do preto (palavras e VAD, com 0,15 s de folga), relativa ao trecho
                falas = sorted([(w[0] - a - 0.15, pausas._fim_real(w) - a + 0.15) for w in palavras_vid
                                if w[0] < a + s1 and pausas._fim_real(w) > a + s0]
                               + [(v0 - a - 0.15, v1 - a + 0.15) for v0, v1 in vad
                                  if min(v1, a + s1) - max(v0, a + s0) > 0.15])
                mudo, cur = [], s0          # partes sem fala: saem (se tiverem 0,3 s ou mais)
                for f0, f1 in falas:
                    if f0 - cur >= 0.3:
                        mudo.append((cur, f0))
                    cur = max(cur, f1)
                if s1 - cur >= 0.3:
                    mudo.append((cur, s1))
                for m0, m1 in mudo:
                    rel = _subtrair(rel, q(m0), q(m1))
                if falas:                   # o que sobrou do preto tem fala: imagem parada no quadro bom
                    g = _quadro_bom(s0, s1, lumas, d, src, a)
                    if g is not None:
                        congelar.append((s0, s1, q(g)))
        if not rel:          # o trecho era só imagem preta sem fala
            modos_usados.pop()
            continue
        d_final = sum(y - x for x, y in rel)

        # 3) desfoque de passageiros (gera uma cópia do trecho)
        src_uso, a_uso, inf_uso = src, a, inf
        if corte.get("desfocar") and not previa:
            prog(0.03 + 0.35 * (i + 0.5) / len(trechos), f"Desfocando passageiros (cena {i + 1})")
            tmp = pasta_trabalho / f"desfocado_{i}.mkv"
            rostos.desfocar_passageiros(src, a, b, inf, str(tmp), fps, larg_max=2560 if max(ow, oh) > 1920 else 1920)
            # a cópia desfocada pode ter outra resolução (4K vira 1080p): o enquadramento usa as medidas dela
            src_uso, a_uso, inf_uso = str(tmp), 0.0, midia.info(str(tmp))
            inf_uso.tem_audio = inf.tem_audio and inf_uso.tem_audio

        alt_rosto = _alt_rosto(amostras) if modo == "rosto" else None
        cmd_a, cmd_b, y_a, y_b = _comandos_enquadramento(pasta_trabalho, i, modo, inf_uso, amostras, d, alt_rosto)
        pedacos = [(q(x), q(y), ab, seca) for x, y, ab, seca in _pedacos(rel, amostras if modo in ("rosto", "duplo") else [])]
        pedacos = [p for p in pedacos if p[1] - p[0] > 0.02] or [(rel[0][0], rel[-1][1], False, True)]
        if modo in ("rosto", "duplo") and all(p[2] for p in pedacos):   # ninguém no trecho todo: cinema
            modo = modos_usados[-1] = "cinema"
            alt_rosto = None
            pedacos = [(x, y, False, seca) for x, y, _, seca in pedacos]
        pedacos = _congelar(pedacos, congelar)
        abs_ints = [(x + a, y + a) for x, y in rel]

        # 4) transição com a cena anterior (só dentro do mesmo bloco; entre blocos fica o corte seco)
        trans = None
        if info_trechos and len(info_trechos) % TRECHOS_POR_BLOCO != 0:
            ant = info_trechos[-1]
            primeira = next((r for r in (pausas.mapear(w[0], abs_ints) for w in palavras_vid
                                         if abs_ints[0][0] - 0.05 <= w[0] < abs_ints[-1][1]) if r is not None), None)
            ultima = max((w[1] for w in palavras if w[3] == ant["idx"]), default=None)
            tipo = _tipo_transicao(cfg, edicao, ant, t, vid, a, primeira, ultima, offset)
            if tipo:
                dur_t = max(round(TRANSICOES[tipo] * fps), 1) / fps
                d_in_ant = ant["trans"][1] if ant.get("trans") else 0.0
                if _cabe_transicao(ant["pedacos"], d_in_ant, dur_t) and _cabe_transicao(pedacos, dur_t, 0.0):
                    trans = (tipo, dur_t)
                    offset -= dur_t      # a cauda da anterior e a cabeça desta ocupam o mesmo tempo
                    # o que a cena anterior fala na cauda fica por baixo da transição: sai da legenda
                    palavras[:] = [w for w in palavras if not (w[3] == ant["idx"] and w[0] >= offset - 0.05)]
        info_trechos.append({"src": src_uso, "a": a_uso, "d": d, "ints": rel, "pedacos": pedacos, "modo": modo,
                             "inf": inf_uso, "amp_cinema": amp_cinema, "alt_rosto": alt_rosto,
                             "cmd_a": cmd_a, "cmd_b": cmd_b, "y_a": y_a, "y_b": y_b,
                             "video": vid, "orig_a": a, "orig_b": b, "idx": i, "trans": trans, "offset": offset,
                             "capitulo": t.get("capitulo") or "", "amostras": amostras,
                             "src_orig": src, "inf_orig": inf, "desfocado": src_uso != src,
                             "x_inicial": _x_inicial(pasta_trabalho / cmd_a) if modo == "rosto" else None})
        inicios.append(round(offset, 2))

        # 5) palavras da legenda no tempo do vídeo final
        if memes.get("cor_por_voz", False) and vid not in outras_por_video:
            try:
                from . import vozes
                segs = transcricoes.get(vid, {}).get("segmentos", [])
                f0_ref = _f0_do_lote(videos, transcricoes)
                if f0_ref is not None:
                    try:
                        outras_por_video[vid] = vozes.outras_vozes(src, segs, f0_ref=f0_ref)
                    except TypeError:          # vozes.py ainda sem o parâmetro
                        outras_por_video[vid] = vozes.outras_vozes(src, segs)
                else:
                    outras_por_video[vid] = vozes.outras_vozes(src, segs)
            except Exception:
                outras_por_video[vid] = []
        for w in palavras_vid:
            if abs_ints[0][0] - 0.05 <= w[0] < abs_ints[-1][1]:
                ini = pausas.mapear(max(w[0], abs_ints[0][0]), abs_ints)
                if ini is None:
                    continue
                fim = pausas.mapear(min(w[1], abs_ints[-1][1]) - 0.001, abs_ints)
                fim = ini + 0.1 if fim is None or fim <= ini else fim
                texto = "•••" if privacidade.dentro(w[0], sensiveis.get(vid, [])) else w[2]
                palavras.append((offset + ini, offset + max(fim, ini + 0.1), texto, i))
                if any(va <= w[0] < vb for va, vb in outras_por_video.get(vid, [])):
                    outras_final.append((offset + ini - 0.01, offset + max(fim, ini + 0.1)))
        for sa, sb, _ in sensiveis.get(vid, []):
            if sb > abs_ints[0][0] and sa < abs_ints[-1][1]:
                ma = pausas.mapear(max(sa, abs_ints[0][0]), abs_ints)
                mb = pausas.mapear(min(sb, abs_ints[-1][1]) - 0.001, abs_ints)
                if ma is not None and mb is not None and mb > ma:
                    mudos.append((offset + ma, offset + mb))

        # 6) momentos para o zoom de ênfase: valores, "cê é louco", "caraca" e risadas
        reac = []
        if inf.tem_audio:
            try:
                if vid not in energias:
                    energias[vid] = pausas.energia(src)
                reac = [(r0, r1) for r0, r1 in pausas.reacoes(palavras_vid, energias[vid]) if r1 > a and r0 < b]
            except Exception:
                reac = []
        for r0, r1 in reac:
            m0, m1 = pausas.mapear(max(r0, abs_ints[0][0]), abs_ints), pausas.mapear(min(r1, abs_ints[-1][1]) - 0.001, abs_ints)
            if m0 is not None or m1 is not None:
                reac_final.append((offset + (m0 if m0 is not None else m1), offset + (m1 if m1 is not None else m0)))
        if usar_enfase and modo != "duplo":
            cands = efeitos.gatilhos_texto([w for w in palavras_vid if a <= w[0] < b])
            cands += [(r0 + 0.1, 2) for r0, _ in reac if a <= r0 < b]
            for ts_, peso in cands:
                rr = pausas.mapear(ts_, abs_ints)
                if rr is not None:
                    cand_enfase.append((offset + rr, peso, len(info_trechos) - 1, ts_ - a))
        offset += d_final

    if not info_trechos:
        raise RuntimeError("Este corte não tem trechos válidos.")
    total = offset

    # zoom de ênfase: no máximo 1 a cada 5 s (20 s na edição longa), fora do gancho e longe das emendas
    if cand_enfase:
        emendas = [x["offset"] for x in info_trechos[1:]] + [x["offset"] + x["trans"][1]
                                                             for x in info_trechos if x.get("trans")]
        ok = set(efeitos.escolher_enfases([(c[0], c[1]) for c in cand_enfase], espaco_enfase, 2.0, emendas))
        for tf, _, k, rel_t in cand_enfase:
            if tf in ok:
                info_trechos[k].setdefault("enfase", []).append(rel_t)
                ok.discard(tf)

    # pop-up de dinheiro ("R$ 300!") no momento em que ele fala o valor, longe do rosto
    popups = []
    if usar_popup:
        visiveis = [w for w in palavras if "•" not in w[2]]
        achados = [(tp, texto, *efeitos.rotulo_dinheiro(visiveis, tp), "dinheiro")
                   for tp, texto in efeitos.achar_dinheiro(visiveis, espaco=15.0)]
        if memes.get("popup_numeros", True):          # km, horas, corridas (longe dos pop-ups de dinheiro)
            achados += [(tp, texto, rot, False, "numero") for tp, texto, rot in efeitos.achar_numeros(visiveis, 15.0)
                        if all(abs(tp - x[0]) >= 6 for x in achados)]
        for tp, texto, rotulo, ganho, tipo in sorted(achados):
            k = max((j for j, x in enumerate(info_trechos) if x["offset"] <= tp + 1e-6), default=0)
            popups.append({"t": tp, "texto": texto, "rotulo": rotulo, "ganho": ganho, "tipo": tipo,
                           "rostos": _rostos_popup(info_trechos[k], tp - info_trechos[k]["offset"], ow, oh)})

    # ---------- montagem (direto ou em blocos) ----------
    enc = "previa" if previa else midia.escolher_encoder(cfg.get("encoder", "auto"))
    if len(info_trechos) <= TRECHOS_POR_BLOCO:
        entradas, filtros, _ = _grafo(info_trechos, ow, oh, fps, zoom, 0, amp_enfase)
    else:
        blocos, n_pedaco = [], 0
        grupos = [info_trechos[k:k + TRECHOS_POR_BLOCO] for k in range(0, len(info_trechos), TRECHOS_POR_BLOCO)]
        for bi, grupo in enumerate(grupos):
            prog(0.4 + 0.3 * bi / len(grupos), f"Juntando as cenas (parte {bi + 1} de {len(grupos)})")
            ent, filt, n_pedaco = _grafo(grupo, ow, oh, fps, zoom, n_pedaco, amp_enfase)
            arq_filtro = f"filtro_bloco{bi}.txt"
            (pasta_trabalho / arq_filtro).write_text(";\n".join(filt), encoding="utf-8")
            destino = pasta_trabalho / f"bloco{bi}.mkv"
            _executar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + ent
                      + midia.args_filtro_arquivo(arq_filtro) + ["-map", "[cv]", "-map", "[ca]",
                      "-c:v", "libx264", "-preset", "ultrafast" if previa else "veryfast", "-crf", "14",
                      "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(destino.resolve())], pasta_trabalho, "intermediario",
                      sum(x["d"] for x in grupo))
            blocos.append(destino)
        entradas = []
        for blk in blocos:
            entradas += ["-i", str(blk.resolve())]
        filtros = ["".join(f"[{k}:v][{k}:a]" for k in range(len(blocos))) + f"concat=n={len(blocos)}:v=1:a=1[cv][ca]"]
    n_ent = entradas.count("-i")

    # ---------- sobreposições: emojis e selo do canal ----------
    atual = "[cv]"
    emojis_usados = []
    if ap["memes"].get("emojis") and not corte.get("sem_emojis"):
        # emoji e pop-up de dinheiro ao mesmo tempo poluem a tela: o pop-up (informação) ganha
        fim_util = total - 0.3 if (cfg.get("usar_tela_final", True) and formato == "vertical" and not previa) else total
        lista = [(tm, nome) for tm, nome in _emojis_no_tempo(corte, info_trechos, inicios)
                 if all(abs(tm - p["t"]) >= 1.6 for p in popups) and tm + 1.6 <= fim_util
                 and any(r0 - 1.0 <= tm <= r1 + 1.0 for r0, r1 in reac_final)][:2]
        for k, (tm, nome) in enumerate(lista):
            x, y = _lugar_emoji(info_trechos, tm, ow, oh, int(280 * fator))
            animado = config.EMOJIS_ANIMADOS / f"{nome}.png"
            if memes.get("emoji_animado", True) and animado.is_file():
                # Fluent Emoji animado (APNG): mais bonito e mais leve que girar o PNG parado
                lado = int(280 * fator) // 2 * 2
                entradas += ["-stream_loop", "-1", "-t", "1.6", "-i", str(animado)]
                filtros.append(f"[{n_ent}:v]fps={fps},format=rgba,scale={lado}:{lado}:flags=lanczos,"
                               f"fade=t=in:st=0:d=0.1:alpha=1,fade=t=out:st=1.35:d=0.25:alpha=1,"
                               f"setpts=PTS-STARTPTS+{tm:.3f}/TB[emo{k}]")
            else:
                lado = int(260 * fator) // 2 * 2
                entradas += ["-loop", "1", "-t", "1.3", "-framerate", str(fps), "-i", str(config.EMOJIS / f"{nome}.png")]
                filtros.append(f"[{n_ent}:v]format=rgba,scale={lado}:{lado},rotate=0.12*sin(2*PI*t*1.5):c=none:ow=hypot(iw\\,ih):oh=ow,"
                               f"fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st=1.05:d=0.25:alpha=1,"
                               f"setpts=PTS-STARTPTS+{tm:.3f}/TB[emo{k}]")
            filtros.append(f"{atual}[emo{k}]overlay={x - lado // 2}:{y - lado // 2}:eof_action=pass[ve{k}]")
            atual = f"[ve{k}]"
            n_ent += 1
            emojis_usados.append(tm)
    ident = ap.get("identidade", {})
    mostrar_ident = bool(ident.get("mostrar")) and (ident.get("nome") or ident.get("arroba"))
    if mostrar_ident:
        png = telafinal.gerar_identidade(ap, pasta_trabalho / "identidade.png")
        if png:
            entradas += ["-loop", "1", "-framerate", str(fps), "-i", str(png)]
            esc = f",scale=iw*{fator:.4f}:-2" if abs(fator - 1) > 0.01 else ""     # acompanha 720p/1440p/prévia
            pos = (f"(W-w)/2:{int(oh * 0.765)}-h/2" if oh > ow else f"{int(40 * fator)}:{int(40 * fator)}")
            filtros.append(f"[{n_ent}:v]format=rgba{esc}[ident]")
            filtros.append(f"{atual}[ident]overlay={pos}:shortest=1[vid]")
            atual = "[vid]"
            n_ent += 1

    # ---------- legendas ----------
    legendas.ESTICAR_ENFASE = bool(cfg.get("esticar_enfase", True))
    usar_tela = cfg.get("usar_tela_final", True) and formato == "vertical" and not previa
    ap_leg = config.mesclar(ap, {"marca_dagua": {"mostrar": False}}) if mostrar_ident else ap
    popups_usados = legendas.gerar_ass(palavras, total, corte.get("titulo_gancho", ""), ap_leg,
                                       modos_usados[0] if modos_usados else "", cfg.get("censura", {}),
                                       str(pasta_trabalho / "legendas.ass"), largura=W, altura=H,
                                       mostrar_legendas=corte.get("legendas", True),
                                       fim_legendas=total - 0.3 if usar_tela else total, popups=popups,
                                       outras_vozes=outras_final, rostos_tempo=_rostos_no_tempo(info_trechos, ow, oh),
                                       planos=_inicios_planos(info_trechos),
                                       comentarios=_comentarios_com_rostos(corte, info_trechos, inicios, total, popups,
                                                                           ow, oh, ap)
                                       if memes.get("comentarios", True) else []) or []
    filtros.append(f"{atual}ass=legendas.ass:fontsdir=fontes[vleg]")
    # com o DeepFilterNet instalado, a limpeza da voz é feita depois (bem melhor); senão, o filtro do FFmpeg
    usar_dfn = cfg.get("limpar_audio", True) and not previa and midia.deep_filter() is not None
    limpeza = ("highpass=f=70," if usar_dfn else "highpass=f=70,afftdn=nr=14:nf=-30,") \
        if cfg.get("limpar_audio", True) else ""
    silencio = ""
    if mudos:   # endereço/nome de passageiro dito pela voz do app: some do áudio
        silencio = "volume=0:enable='" + "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in mudos) + "',"
    filtros.append(f"[ca]{silencio}{limpeza}loudnorm=I=-14:TP=-2.0:LRA=11,aresample=48000,afade=t=in:st=0:d=0.03[anorm]")

    # ---------- tela final ----------
    final_total = total
    if usar_tela:
        tela, sobrepor = telafinal.caminho_tela_final(cfg)
        D, F, T = DUR_TELA_FINAL, FADE_TELA_FINAL, total
        # +2 quadros de sobra e corte exato no fim: imagem e som com a mesma duração (T + D)
        filtros.append(f"[vleg]fps={fps},tpad=stop_mode=clone:stop_duration={D + 2 / fps:.4f},settb=1/{fps},split[vx][vy]")
        if sobrepor:   # último quadro desfocado + elementos por cima
            filtros.append(f"[vy]trim=start={T:.3f},setpts=PTS-STARTPTS,scale={ow // 4}:{oh // 4},gblur=sigma=8,"
                           f"scale={ow}:{oh},eq=brightness=-0.25:saturation=1.1[vyb]")
            filtros.append(f"[vx][vyb]xfade=transition=fade:duration={F}:offset={T:.3f}[vbg]")
            entradas += ["-loop", "1", "-t", f"{D}", "-framerate", str(fps), "-i", str(tela)]
            filtros.append(f"[{n_ent}:v]format=rgba,scale={ow}:{oh},fade=t=in:st=0:d=0.3:alpha=1,"
                           f"setpts=PTS-STARTPTS+{T:.3f}/TB[cartao]")
            filtros.append("[vbg][cartao]overlay=0:0:eof_action=pass[vout]")
        else:          # imagem própria da usuária, tela cheia
            filtros.append("[vy]nullsink")
            entradas += ["-loop", "1", "-t", f"{D}", "-framerate", str(fps), "-i", str(tela)]
            filtros.append(f"[{n_ent}:v]scale={ow}:{oh},setsar=1,format=yuv420p,fps={fps},settb=1/{fps}[cartao]")
            filtros.append(f"[vx][cartao]xfade=transition=fade:duration={F}:offset={T:.3f}[vout]")
        n_ent += 1
        # som ambiente bem baixo por baixo da tela final (silêncio total faz a pessoa passar o vídeo)
        filtros.append(f"[anorm]apad=whole_dur={T + D:.3f},afade=t=out:st={max(T - 0.1, 0):.3f}:d=0.5[afim]")
        filtros.append(f"anoisesrc=color=brown:amplitude=0.25:r=48000:d={T + D:.3f},lowpass=f=600,"
                       f"aformat=channel_layouts=stereo,volume=0:enable='lt(t,{T - 0.2:.3f})',"
                       f"afade=t=in:st={max(T - 0.2, 0):.3f}:d=0.4[ambiente]")
        filtros.append("[afim][ambiente]amix=inputs=2:normalize=0:duration=first[aout]")
        final_total = T + D
        filtros.append(f"[vout]trim=duration={T + D:.4f},setpts=PTS-STARTPTS[vfim]")
        vmap, amap = "[vfim]", "[aout]"
    else:
        # final sem "clique": o áudio some suave nos últimos 0,2 s (o corte termina numa pausa depois da última
        # palavra/risada; a fade é repetida no fim de tudo, depois da música e da limpeza de voz)
        fade_fim = min(FADE_FINAL, max(total / 4, 0.05))
        filtros.append(f"[anorm]afade=t=out:st={max(total - fade_fim, 0):.3f}:d={fade_fim:.3f}[afimsuave]")
        vmap, amap = "[vleg]", "[afimsuave]"
    fade_final = None if usar_tela else total

    # ---------- efeitos sonoros e música (entram por cima da voz já limpa) ----------
    mist = efeitos.Mistura(final_total)
    if usar_sfx:
        eventos = [(tp, "ding") for tp, _ in popups_usados]   # emoji sem som: efeito demais vira "CapCut"
        eventos += [(x["offset"] + x["trans"][1] / 2 - 0.22, "whoosh") for x in info_trechos
                    if x.get("trans") and x["trans"][0] == "chicote"]
        mist.sfx = efeitos.agendar_sfx(eventos, 4.0, total)
    if usar_musica:
        try:
            efeitos.preparar_musica(mist, cfg, f"{corte.get('id', '')}|{corte.get('titulo_gancho', '')}"
                                    f"|{corte.get('titulo', '')}", [(w[0], w[1]) for w in palavras], pasta_trabalho)
        except Exception:
            mist.musica = None   # música com problema não impede o vídeo
    if not mist.vazia() and not usar_dfn:
        entradas += mist.entradas()
        filtros.append(mist.filtro(amap, n_ent, "amixf"))
        n_ent += len(mist.entradas()) // 2 - (1 if mist.musica else 0)
        amap = "[amixf]"
        if fade_final:      # a música/efeito por cima também some junto no fim
            fd = min(FADE_FINAL, max(total / 4, 0.05))
            filtros.append(f"[amixf]afade=t=out:st={max(total - fd, 0):.3f}:d={fd:.3f}[amixff]")
            amap = "[amixff]"

    (pasta_trabalho / "filtro.txt").write_text(";\n".join(filtros), encoding="utf-8")
    saida.parent.mkdir(parents=True, exist_ok=True)
    temp_saida = saida.with_name(saida.stem + ".parcial" + saida.suffix)
    args = ([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + entradas
            + midia.args_filtro_arquivo("filtro.txt") + ["-map", vmap, "-map", amap]
            + (["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"] if previa else midia.args_encoder(enc))
            + ["-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "128k" if previa else "192k",
               "-ar", "48000", "-movflags", "+faststart", str(temp_saida.resolve())])
    prog(0.72, "Gerando a prévia" if previa else "Montando o vídeo final")
    _executar(args, pasta_trabalho, enc, final_total)
    if usar_dfn:
        prog(0.9, "Limpando o barulho do carro no áudio")
        limpo = temp_saida.with_name(temp_saida.stem + "_voz" + temp_saida.suffix)
        if midia.limpar_voz(str(temp_saida), str(limpo), str(pasta_trabalho),
                            manter_desde=total if usar_tela else None, mistura=None if mist.vazia() else mist,
                            fade_fim=fade_final):
            temp_saida.unlink(missing_ok=True)
            limpo.replace(temp_saida)
        elif not mist.vazia():   # a limpeza falhou: os efeitos entram mesmo assim, numa passada só de áudio
            if midia.misturar_audio(str(temp_saida), str(limpo), mist, fade_fim=fade_final):
                temp_saida.unlink(missing_ok=True)
                limpo.replace(temp_saida)
    saida = _trocar_arquivo(temp_saida, saida)

    if formato == "horizontal" and not previa and corte.get("legendas", True):
        legendas.gerar_srt(palavras, cfg.get("censura", {}), str(saida.with_suffix(".srt")))
    prog(1.0, "Pronto")
    corte["arquivo_gerado"] = str(saida)
    corte["modos_usados"] = modos_usados
    # um início por trecho do plano (trechos juntados repetem o início): a pipeline casa com os capítulos
    corte["inicios_trechos"] = [ini for ini, x in zip(inicios, info_trechos)
                                for _ in range(trechos[x["idx"]].get("_n", 1))]
    corte["efeitos_usados"] = {   # para conferência (interface/crítico): o que entrou de fato
        "popups": [[round(t, 2), txt] for t, txt in popups_usados],
        "enfases": sorted(round(x["offset"] + pausas.mapear(e + x["orig_a"], [(p + x["orig_a"], q + x["orig_a"])
                                                                              for p, q in x["ints"]]), 2)
                          for x in info_trechos for e in x.get("enfase_usada", [])
                          if pausas.mapear(e + x["orig_a"], [(p + x["orig_a"], q + x["orig_a"]) for p, q in x["ints"]])
                          is not None),
        "transicoes": [[round(x["offset"], 2), x["trans"][0]] for x in info_trechos if x.get("trans")],
        "sfx": [[round(t, 2), n] for t, n in mist.sfx], "musica": Path(mist.musica[0]).name if mist.musica else "",
        "emojis": [round(t, 2) for t in emojis_usados],
    }
    return round(final_total, 1)
