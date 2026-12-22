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

from . import config, editor_render, efeitos, legendas, midia, pausas, privacidade, ritmo, rostos, telafinal
from .destaq import base as destaq_base, efeitos_projeto, legenda_projeto, midia_imagem, midia_item, tempo

FADE_PEDACO = 0.008       # microfade de áudio em cada emenda (evita o "clique")
DUR_TELA_FINAL = 2.0
FADE_TELA_FINAL = 0.25
ZOOM = 1.10               # zoom dos pedaços alternados nos cortes secos
TAMANHOS = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}
TRECHOS_POR_BLOCO = 10
TRECHOS_POR_BLOCO_SEGURO = 4    # modo seguro (1.6.3): comandos menores; uma trava perde menos
EMOJIS_MAX = 4
# transições (só nas pontas: os últimos D s de uma cena e os primeiros D s da seguinte viram um pedaço só)
TRANSICOES = {"chicote": 0.2, "preto": 0.4, "jcut": 0.3}
TRANSICAO_ESPACO = 30.0   # cortes: no máximo 1 transição (chicote/J-cut) a cada 30 s; o resto é corte seco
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
RESPIRO_ALVO = 0.5        # respiro mínimo depois da última palavra (com a imagem parada se a fala seguinte vier colada)
FADE_FINAL = 0.2          # fade do áudio no fim do vídeo (depois da limpeza de voz e da música)
# planos (trocas de câmera dentro do trecho): trocas a menos de 0,6 s viram uma só; plano com menos de 1,5 s fica
# com o vizinho (a tela não "pisca"); layout, recorte e altura da legenda são decididos UMA vez por plano
PLANO_TROCA_MIN = 0.6
PLANO_VISUAL_MIN = 0.9    # nenhuma troca de enquadramento/zoom dura menos que isso na tela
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
                   y_a: int, y_b: int, amp: float = AMP_CINEMA_MANUAL, alt: float | None = None,
                   vista: dict | None = None) -> str:
    """Filtros que transformam [s{i}] em ow x oh, saída [lay{i}]. amp: largura da imagem no layout cinema.
    vista: recorte da GoPro (editor_render.vista_para) no lugar do cinema, quando a cena não tem rosto."""
    if vista and modo == "cinema" and (vista.get("livre") or oh > ow and not inf.vertical):     # livre: Destaq Cut, à mão
        return editor_render.filtro_vista(i, vista, inf, ow, oh)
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
    if getattr(amostras, "gravado", None):                  # destaq: decisão gravada na base (destaq/base.py)
        return amostras.gravado["plano"].get("alt") or ALT_ROSTO
    cy = rostos.altura_olhos(amostras) if amostras else None
    return ALT_ROSTO_BAIXO if cy is not None and cy > 0.45 else ALT_ROSTO


SALTO_MIN_INTERVALO = 0.9     # o recorte só "corta" de lugar uma vez a cada 0,9 s (senão pisca: 3 trocas em 0,4 s)


def _segurar_saltos(amostras, tr: list, meia: float | None, intervalo: float = SALTO_MIN_INTERVALO,
                    salto: float = 0.1) -> list:
    """Tira os saltos do recorte que vêm a menos de `intervalo` s do anterior (detecção que oscila entre duas
    posições). Exceção: se ficar parado cortaria o rosto na borda (o rosto passou de 85% da meia largura do
    recorte), o salto acontece: nunca enquadrar com o rosto cortado."""
    if len(tr) < 2:
        return tr
    ts = [t for t, _ in amostras]
    out, t_salto = [tr[0]], -1e9
    for k in range(1, len(tr)):
        v, ant = tr[k], out[-1]
        if abs(v - ant) > salto:
            fs = amostras[k][1] if k < len(amostras) else []
            f_alvo = min(fs, key=lambda f: abs(f[0] - v)) if fs else None
            # o rosto INTEIRO (centro + meia largura dele) precisa caber no recorte parado
            cortaria = f_alvo is not None and meia and abs(f_alvo[0] - ant) + f_alvo[2] / 2 > 0.92 * meia
            if ts[k] - t_salto < intervalo and not cortaria:
                v = ant
            else:
                t_salto = ts[k]
        out.append(v)
    return out


def _trilha(amostras, lado: str | None, fixo: bool, meia: float | None = None) -> list:
    """Centro do recorte em cada amostra: a trilha suavizada (segue o rosto) ou, num plano curto, um lugar só
    (a mediana do rosto no plano): o recorte é decidido uma vez por plano. meia: meia largura do recorte (fração da
    fonte), para os saltos não deixarem o rosto cortado na borda."""
    if getattr(amostras, "gravado", None):
        return destaq_base.centros(amostras.gravado, lado, [t for t, _ in amostras])
    tr = rostos.trilha(amostras, lado)
    if fixo and tr:
        c = float(np.median(tr))
        return [c] * len(tr)
    return _segurar_saltos(amostras, tr, meia)


def _comandos_enquadramento(pasta: Path, i: int, modo: str, inf, amostras, d, alt: float | None = None,
                            fixo: bool = False) -> tuple:
    """Grava os comandos de movimento do recorte; devolve (arq_a, arq_b, y_a, y_b). fixo: plano curto, o recorte
    fica parado no lugar do rosto (a câmera "corta" junto com o plano, sem passear)."""
    cmd_a, cmd_b = f"cmd_a{i}.txt", f"cmd_b{i}.txt"
    cw, ch = _dims(modo, inf, alt)
    folga = inf.altura - inf.altura % 2 - ch
    olhos = OLHOS_Y_BAIXO if alt and alt < ALT_ROSTO else OLHOS_Y
    gravado = getattr(amostras, "gravado", None)

    def y_para(lado):
        cy = destaq_base.olhos(gravado, lado) if gravado else rostos.altura_olhos(amostras, lado)
        if cy is None or folga <= 0:
            return folga // 2 // 2 * 2
        return int(min(max(cy * inf.altura - olhos * ch, 0), folga)) // 2 * 2

    y_a = y_b = 0
    if gravado and modo in ("rosto", "duplo"):      # destaq: o mesmo lugar da base, quadro a quadro
        for lado, nome, arq in ((None, f"crop@ca{i}", cmd_a),) if modo == "rosto" else (
                ("esq", f"crop@ca{i}", cmd_a), ("dir", f"crop@cb{i}", cmd_b)):
            (pasta / arq).write_text(destaq_base.comandos_crop(gravado, lado, nome, inf.largura, cw, d), encoding="utf-8")
        if modo == "rosto":
            y_a = y_para(None)
    elif modo == "rosto":
        y_a = y_para(None)
        (pasta / cmd_a).write_text(
            rostos.comandos_crop(amostras, _trilha(amostras, None, fixo, cw / inf.largura / 2), f"crop@ca{i}",
                                 inf.largura, cw, d)
            or f"0.0 crop@ca{i} x {(inf.largura - cw) // 2};\n", encoding="utf-8")
    elif modo == "duplo":
        for lado, nome, arq in (("esq", f"crop@ca{i}", cmd_a), ("dir", f"crop@cb{i}", cmd_b)):
            (pasta / arq).write_text(
                rostos.comandos_crop(amostras, _trilha(amostras, lado, fixo, cw / inf.largura / 2), nome,
                                     inf.largura, cw, d)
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


def _picos_no_pedaco(enfase: list, x: float, y: float, corta: bool = False) -> list:
    """Ênfases (tempo relativo ao trecho) que cabem inteiras no pedaço [x, y): o zoom precisa voltar ao normal
    antes do fim do pedaço (senão a emenda seguinte não muda de escala e parece um "pulo").
    corta=True (punch-in): o zoom pode terminar no próprio corte seco (a emenda esconde a volta, como no zoom
    alternado); basta subir e segurar pelo menos 0,3 s antes do fim do pedaço."""
    picos = []
    for e in enfase:
        r = e - x
        if r < 0.15 or e >= y:
            continue
        resto = (y - x) - 0.05 - (r - 0.1) - 0.25
        segura = min(1.0, resto - 0.45)
        if corta and segura < 0.4 and resto >= 0.55:
            segura = min(1.0, resto + 0.05)          # segura até o corte (a descida fica depois do fim)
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
        desloca = t.get("desloca")           # som ou imagem que começam depois ficam no relógio do arquivo
        # (projeto: meio milésimo antes, senão 0,0667 vira 0,067 e o primeiro quadro, que está em 0,06667, fica de fora)
        ss = f"{max(t['a'] - 0.0005, 0):.6f}" if t.get("proj") else f"{t['a']:.3f}"
        entradas += (["-ss", ss] if not desloca or t["a"] > 0 else []) + ["-t", f"{t['d'] + 0.1:.3f}"] + HWACCEL + ["-i", t["src"]]
        # pedaços: (ini, fim, plano_aberto, emenda_seca, papel). plano_aberto = sem rosto na câmera (mostra tudo);
        # emenda_seca = começa depois de um corte de pausa (leva microfade e alterna o zoom)
        trans = t.get("trans") if i > 0 else None
        prox = trechos[i + 1].get("trans") if i + 1 < len(trechos) else None
        pedacos = _pontas(t["pedacos"], trans[1] if trans else 0.0, prox[1] if prox else 0.0)
        abertos = [p for p in pedacos if p[2]]
        fechados = [p for p in pedacos if not p[2]]
        sdr = midia.filtro_sdr(inf)          # HDR/10 bits -> SDR 8 bits antes de tudo (vazio na GoPro)
        borrar = editor_render.filtro_borrar(dict(t, fps_saida=fps), i)   # 1.7.3 (F7): máscara no fps do grafo
        if abertos and fechados:
            filtros.append(f"[{i}:v]{sdr}fps={fps}{':start_time=0' if desloca else ''},setpts=PTS-STARTPTS{borrar},split=2[s{i}][s{i}c]")
        else:
            filtros.append(f"[{i}:v]{sdr}fps={fps}{':start_time=0' if desloca else ''},setpts=PTS-STARTPTS{borrar}[s{i}]")
        rot_layout = {}
        amp_cin = t.get("amp_cinema", AMP_CINEMA_MANUAL)
        # sempre um layout: trecho só com pedaços "abertos" (sem rosto) vai inteiro para o cinema
        if fechados:
            filtros.append(_filtro_layout(i, t["modo"], inf, ow, oh,
                                          t["cmd_a"], t["cmd_b"], t["y_a"], t["y_b"], amp_cin, t.get("alt_rosto"),
                                          vista=t.get("vista")))
            rot_layout[False] = f"lay{i}"
        else:
            filtros.append(_filtro_layout(i, "cinema", inf, ow, oh, "", "", 0, 0, amp_cin, vista=t.get("vista")))
            rot_layout[True] = f"lay{i}"
        if abertos and fechados:
            filtros.append(_filtro_layout(f"{i}c", "cinema", inf, ow, oh, "", "", 0, 0, amp_cin, vista=t.get("vista")))
            rot_layout[True] = f"lay{i}c"
        for aberto, rot in rot_layout.items():
            meus = [j for j, p in enumerate(pedacos) if p[2] == aberto]
            filtros.append(f"[{rot}]setsar=1,format=yuv420p" + (f",split={len(meus)}" if len(meus) > 1 else "")
                           + "".join(f"[lv{i}_{j}]" for j in meus))
        k = len(pedacos)
        if inf.tem_audio:
            # imagem parada no fim (respiro/meme): mais uma cópia do som, para o som ambiente que fica por baixo
            tom = t.get("tom_ambiente") if t.get("congela_fim") else None
            tom_usado = False
            n_sp = k + (1 if tom else 0)
            filtros.append(f"[{i}:a]{destaq_base.SOM_NO_RELOGIO if desloca else ''}aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS"
                           + (f",asplit={n_sp}" if n_sp > 1 else "") + "".join(f"[la{i}_{j}]" for j in range(k))
                           + (f"[la{i}_rt]" if tom else ""))
        frases = t.get("frases")
        fd_ped = t.get("fade_emenda") or FADE_PEDACO     # projeto do Destaq Cut: 2 ms (a emenda já cai no ponto quieto)
        # projeto: o som de cada pedaço dura exatamente os quadros dele. Em milésimos sobrava até 0,5 ms por emenda, o concat
        # somava, e depois de centenas de cortes o bipe caía antes do palavrão
        cd = 6 if t.get("proj") else 3
        for j, (x, y, aberto, seca, papel, parado) in enumerate(pedacos):
            dur = y - x
            # o zoom do corte seco só muda no começo de uma frase (no meio dela, o enquadramento continua)
            # (pedaço curto não troca: 0,2 s de zoom diferente entre dois iguais é um "flash")
            if seca and (frases is None or any(abs(x - f) < 2e-3 for f in frases)) and dur >= PLANO_VISUAL_MIN:
                n_pedaco += 1
            pode_zoom = t["modo"] != "duplo" and not aberto
            com_zoom = zoom and pode_zoom and n_pedaco % 2 == 0
            z = (f",scale={int(ow * ZOOM) // 2 * 2}:{int(oh * ZOOM) // 2 * 2}:flags=bicubic,"
                 f"crop={ow}:{oh}:(iw-{ow})/2:(ih-{oh})*0.35") if com_zoom else ""
            if pode_zoom and not com_zoom and not papel and parado is None and t.get("enfase"):
                # zoom de ênfase só nos pedaços sem o punch-in fixo (os dois nunca somam)
                picos = _picos_no_pedaco(t["enfase"], x, y, corta=bool(t.get("punch")))
                if picos:
                    if t.get("punch"):        # punch-in pela voz: entra rápido, ancorado nos olhos (queixo no quadro)
                        z = efeitos.expr_zoom(picos, ow, oh, t["punch"], entrada="rapida", ancora=0.40)
                    else:
                        z = efeitos.expr_zoom(picos, ow, oh, amp_enfase)
                    t.setdefault("enfase_usada", []).extend(x + p for p, _ in picos)
            congela = t.get("congela_fim") if j == k - 1 and not papel else None
            pad_v = f",tpad=stop_mode=clone:stop_duration={congela:.3f}" if congela else ""
            if parado is None:
                filtros.append(f"[lv{i}_{j}]trim=start={x:.3f}:end={y:.3f},setpts=PTS-STARTPTS{z}{pad_v}[pv{i}_{j}]")
            else:   # imagem preta com fala: o som segue e a imagem fica no quadro bom mais próximo
                n = max(int(round(dur * fps)), 1)
                laco = f"loop=loop={n - 1}:size=1:start=0,setpts=N/{fps}/TB"
                if 0 <= parado <= t["d"] - 1 / fps:
                    filtros.append(f"[lv{i}_{j}]trim=start={parado:.4f}:end={parado + 0.9 / fps:.4f},"
                                   f"setpts=PTS-STARTPTS,{laco}{z}{pad_v}[pv{i}_{j}]")
                else:     # quadro de fora do trecho: entrada própria, enquadramento aberto
                    filtros.append(f"[lv{i}_{j}]nullsink")
                    rot = f"{i}g{j}"
                    extras.append((rot, ["-ss", f"{max(t['orig_a'] + parado, 0):.3f}", "-t", "0.5",
                                         "-i", t.get("src_orig", t["src"])]))
                    filtros.append(f"[{{ENTRADA_{rot}}}:v]{midia.filtro_sdr(t.get('inf_orig', inf))}fps={fps},"
                                   f"setpts=PTS-STARTPTS,trim=end_frame=1"
                                   f"{editor_render.filtro_borrar_quadro(t, rot, parado)}[s{rot}]")
                    if t["modo"] == "rosto" and not t.get("desfocado") and t.get("x_inicial") is not None:
                        cw, ch = _dims("rosto", inf, t.get("alt_rosto"))
                        filtros.append(f"[s{rot}]crop={cw}:{ch}:{t['x_inicial']}:{t['y_a']},"
                                       f"{_escala(ow, oh, cw, ch)}[lay{rot}]")
                    else:
                        filtros.append(_filtro_layout(rot, "cinema", t.get("inf_orig", inf), ow, oh, "", "", 0, 0,
                                                      amp_cin, vista=t.get("vista")))
                    borrao = ",gblur=sigma=20" if t.get("desfocado") else ""   # sem a cópia desfocada: borra tudo
                    filtros.append(f"[lay{rot}]setsar=1,format=yuv420p{borrao},{laco}{z}{pad_v}[pv{i}_{j}]")
            if inf.tem_audio:
                fade_in = f",afade=t=in:st=0:d={fd_ped}" if seca and papel != "cabeca" else ""
                fim_seco = (j + 1 >= k or pedacos[j + 1][3]) and papel != "cauda"
                fade_out = f",afade=t=out:st={max(dur - fd_ped, 0):.{cd}f}:d={fd_ped}" if fim_seco else ""
                if congela:
                    # som ambiente do próprio trecho (uma pausa sem fala que o corte de pausas tirou) em laço por
                    # baixo da imagem parada, sumindo em 0,2 s: sem "silêncio digital" seco. Nunca a fala seguinte.
                    tom = t.get("tom_ambiente")
                    filtros.append(f"[la{i}_{j}]atrim=start={x:.{cd}f}:end={y:.{cd}f},asetpts=PTS-STARTPTS"
                                   f"{fade_in}[pa{i}_{j}x]")
                    fd = min(0.2, congela / 2)
                    if tom:
                        n_am = max(int((tom[1] - tom[0]) * 48000), 480)
                        ganho = f"volume={tom[2]:.1f}dB," if len(tom) > 2 and abs(tom[2]) >= 0.5 else ""
                        filtros.append(f"[la{i}_rt]atrim=start={tom[0]:.3f}:end={tom[1]:.3f},asetpts=PTS-STARTPTS,"
                                       f"{ganho}aloop=loop=-1:size={n_am},atrim=duration={congela:.{cd}f},asetpts=N/SR/TB,"
                                       f"afade=t=in:st=0:d=0.02,afade=t=out:st={max(congela - fd, 0):.3f}:d={fd:.3f}"
                                       f"[rt{i}_{j}]")
                    else:              # sem pausa no trecho para copiar: um ruído marrom bem baixo
                        filtros.append(f"anoisesrc=color=brown:amplitude=0.006:r=48000:d={congela:.{cd}f},"
                                       f"aformat=channel_layouts=stereo,afade=t=out:st={max(congela - fd, 0):.3f}:"
                                       f"d={fd:.3f}[rt{i}_{j}]")
                    filtros.append(f"[pa{i}_{j}x][rt{i}_{j}]concat=n=2:v=0:a=1[pa{i}_{j}]")
                    if tom:
                        tom_usado = True
                else:
                    filtros.append(f"[la{i}_{j}]atrim=start={x:.{cd}f}:end={y:.{cd}f},asetpts=PTS-STARTPTS"
                                   f"{fade_in}{fade_out}[pa{i}_{j}]")
            else:
                filtros.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={dur + (congela or 0):.{cd}f}[pa{i}_{j}]")
            if papel == "cauda":
                pendente = (f"[pv{i}_{j}]", f"[pa{i}_{j}]")
            elif papel == "cabeca" and pendente:
                rotulos.append(_transicao(i, trans[0], trans[1], pendente, (f"[pv{i}_{j}]", f"[pa{i}_{j}]"),
                                          fps, ow, filtros))
                pendente = None
            else:
                rotulos.append(f"[pv{i}_{j}][pa{i}_{j}]")
        if inf.tem_audio and tom and not tom_usado:      # a cópia do som ambiente não foi usada: descarta
            filtros.append(f"[la{i}_rt]anullsink")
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
    if getattr(amostras, "gravado", None):
        return destaq_base.pedacos(amostras.gravado, rel)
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
    # troca de enquadramento curtinha (ex.: 0,2 s aberto no começo da cena, ou 0,2 s de recorte entre dois trechos
    # abertos) vira um piscar ("zoom flash"): menos de 0,9 s fica com o enquadramento do vizinho
    out = [(a, b, aberto and (b - a) >= PLANO_VISUAL_MIN, seca) for a, b, aberto, seca in out]
    for k, (a, b, aberto, seca) in enumerate(out):
        if b - a >= PLANO_VISUAL_MIN or aberto:
            continue
        viz = [out[j][2] for j in (k - 1, k + 1) if 0 <= j < len(out)]
        if viz and all(viz):                 # recorte curtinho entre aberturas: abre também
            out[k] = (a, b, True, seca)
    return out or [(x, y, False, True) for x, y in rel]


PARADO_MAX = 120.0        # ffmpeg sem avançar (-progress) por esse tanto: travou
# 1.6.3: ffmpeg andando, mas devagar demais (x do tempo real, medido depois de midia.AQUECIMENTO_LENTO = 5 min):
# também é trava. Caso do Danilo: a montagem andava tão devagar que o "parado" nunca disparava e só o teto
# (120 s + 20x a duração) encerrava, depois de ~2 h.
# Calibração (A5, 20/12; Edição completa de 10 trechos de um 4K HEVC HLG 10 bits com legenda e placas, libx264 1080p,
# FFmpeg 8.1): 4 núcleos ~0,20-0,29x; 1 núcleo só ~0,08x (pior janela de 60 s: 0,06x). O teto já mata, no fim, tudo
# abaixo de ~0,05x (20x a duração): 0,04x fica abaixo dele (não encerra nada que o teto deixaria terminar) e 2x abaixo
# do PC de 1 núcleo; a diferença é que encerra em ~5 min, e não em horas.
VELOCIDADE_MIN = 0.04


def _tempo_limite(dur: float) -> float:
    """Teto absoluto (bem folgado) de um ffmpeg de montagem: 120 s + 20x a duração do vídeo. Quem pega o
    travamento de verdade é o vigia de progresso (PARADO_MAX sem o tempo processado andar)."""
    return 120.0 + 20.0 * max(float(dur or 0.0), 0.0)


def _tempo_limite_seguro(dur: float) -> float:
    """1.6.3: teto do modo seguro (tudo no processador, num PC que já travou): o dobro de folga (120 s + 40x a
    duração). Lá não há detector de lentidão (devagar é o esperado); só o vigia de parado (PARADO_MAX)."""
    return 120.0 + 40.0 * max(float(dur or 0.0), 0.0)


def _motivo_curto(e: Exception) -> str:
    """Motivo curto (para a tela e o log) de uma falha do ffmpeg."""
    if isinstance(e, midia.Lento):
        return "lento demais"
    if isinstance(e, midia.Travou):
        return "travou sem avançar"
    linhas = [ln.strip() for ln in str(e).splitlines() if ln.strip() and not ln.startswith("Falha ao executar")]
    txt = linhas[-1] if linhas else str(e)
    for chave, curto in (("amf", "driver AMF"), ("10 bit", "vídeo de 10 bits"), ("out of memory", "sem memória"),
                         ("no such filter", "filtro ausente no FFmpeg"), ("device", "placa indisponível")):
        if chave in txt.lower():
            return curto
    return txt[:80]


def _entrada_que_falhou(erro: Exception) -> str | None:
    """Caminho da entrada que o FFmpeg não conseguiu abrir (arquivo estragado, truncado ou sumido), ou None."""
    for ln in str(erro).splitlines():
        m = re.search(r"Error opening input file (.+?)\.?\s*$", ln) or re.search(r"^(.+?): No such file or directory", ln)
        if m:
            return m.group(1).strip()
    return None


# 1.6.3 (A2): uma trava custa minutos, não horas. O que já travou neste processo (um lote gerando):
# - a placa de vídeo travou uma vez: os próximos comandos vão direto para o processador (sem esperar 120 s de novo);
# - o mesmo tipo de comando (bloco, montagem final, prévia) travou TRAVAS_MAX vezes no mesmo vídeo: não roda de novo
#   nos blocos seguintes (o vídeo para na hora com a mensagem clara; os outros vídeos do lote seguem).
TRAVAS_MAX = 2
DICA_SEGURO = "Use “Gerar no modo seguro” ou feche outros programas e tente de novo."
DICA_JA_SEGURO = "Já estava no modo seguro: reinicie o PC e tente de novo."
_TRAVAS = {"placa": 0, "placa_item": False, "por_tipo": {}, "max": TRAVAS_MAX, "seguro": False, "lento": False}


def zerar_travas(placa_travou: bool = False) -> None:
    """Começo de um lote (pipeline.renderizar). placa_travou=True: a placa já travou neste lote, então nem tenta.
    (1.6.3: a prévia travada NÃO usa isto; ela vale só para o item dela, em _travas_do_item.)"""
    _TRAVAS.update(placa=1 if placa_travou else 0, placa_item=False, por_tipo={}, max=TRAVAS_MAX, seguro=False,
                   lento=False)


def _travas_do_item(cfg: dict) -> None:
    """Começo de um vídeo: a contagem por tipo é deste vídeo; a da placa vale para o lote todo. Prévia que já
    travou: este vídeo vai direto ao processador e a primeira trava da montagem basta para parar (repetir não
    ajuda); os outros vídeos do lote seguem usando a placa."""
    _TRAVAS["por_tipo"] = {}
    _TRAVAS["lento"] = False
    _TRAVAS["max"] = 1 if cfg.get("_previa_travou") else TRAVAS_MAX
    _TRAVAS["placa_item"] = bool(cfg.get("_previa_travou"))
    _TRAVAS["seguro"] = bool(cfg.get("render_seguro"))


def _tipo_cmd(enc: str) -> str:
    return enc if enc in ("previa", "intermediario") else "final"


def _msg_travou(vezes: int) -> str:
    dica = DICA_JA_SEGURO if _TRAVAS["seguro"] else DICA_SEGURO
    if _TRAVAS.get("lento"):
        # a última trava foi lentidão: o PC estava levando horas (o vídeo andava, mas muito devagar)
        return ("A montagem do vídeo travou: andava devagar demais e ia levar horas, então foi interrompida. "
                f"{dica}")
    if vezes >= 2:
        return f"A montagem do vídeo travou {vezes} vezes e foi interrompida para não perder mais tempo. {dica}"
    return f"A montagem do vídeo travou (parou de avançar) e foi interrompida. {dica}"


def _no_processador(args: list, enc: str) -> tuple:
    """O mesmo comando sem decodificar na placa e, se o encoder for de placa, com libx264."""
    novo = _sem_hwaccel(args)
    if enc not in ("libx264", "previa", "intermediario") and "-c:v" in novo and "-pix_fmt" in novo:
        i0, i1 = novo.index("-c:v"), novo.index("-pix_fmt")
        novo[i0:i1] = midia.args_encoder("libx264")
        return novo, "libx264"
    return novo, enc


def _executar(args: list, pasta: Path, enc: str, dur: float | None = None, principais: set | None = None) -> dict:
    """Roda o ffmpeg; se falhar ou travar (ex.: driver AMF), tenta de novo tudo no processador (sem decodificar
    na placa e com libx264). Se travar num comando que já era esse, falha com mensagem clara (repetir não ajuda).
    1.6.3: a placa já travou neste lote (ou modo seguro) = vai direto para o processador; o mesmo tipo de comando
    já travou TRAVAS_MAX vezes neste vídeo = nem roda (falha na hora).
    Se ainda falhar e o filtro tiver loudnorm, tenta sem ele (o volume é corrigido depois, na conferência final).
    principais: caminhos das entradas obrigatórias (os vídeos do corte). Se o erro for ao abrir uma entrada que NÃO
    está nelas (meme, emoji, música, efeito), não adianta repetir o mesmo comando: _Refazer monta o corte de novo
    sem esses extras.
    Devolve {"queda": motivo ou None, "encoder": o encoder que gerou o arquivo, "sem_loudnorm": bool}."""
    seguro = _TRAVAS["seguro"]
    # 1.6.3: no modo seguro, teto maior e sem detector de lentidão (tudo no processador é devagar mesmo; o
    # vigia de parado continua)
    limite = (_tempo_limite_seguro(dur) if seguro else _tempo_limite(dur)) if dur else None
    vel_min = None if seguro else VELOCIDADE_MIN
    tipo = _tipo_cmd(enc)
    ja = _TRAVAS["por_tipo"].get(tipo, 0)
    if ja >= _TRAVAS["max"]:
        _aviso(f"Pulando {tipo}: este tipo de comando já travou {ja} vez(es) neste vídeo")
        raise RuntimeError(_msg_travou(ja))
    novo, enc_cpu = _no_processador(args, enc)
    tem_placa = novo != list(args)

    def rodar(cmd, na_placa: bool):
        try:
            midia.rodar(cmd, cwd=str(pasta), timeout=limite, parado=PARADO_MAX, duracao=dur,
                        velocidade_min=vel_min)
        except midia.Travou as e:
            _TRAVAS["lento"] = isinstance(e, midia.Lento)
            _TRAVAS["por_tipo"][tipo] = _TRAVAS["por_tipo"].get(tipo, 0) + 1
            if na_placa:
                _TRAVAS["placa"] += 1
            raise

    def opcional_quebrada(e):
        if principais is None or isinstance(e, midia.Travou):
            return
        caminho = _entrada_que_falhou(e)
        if caminho and not any(Path(caminho) == Path(x) or caminho.endswith(str(x)) for x in principais):
            raise _Refazer(f"Um extra do vídeo não abriu ({Path(caminho).name}: {_motivo_curto(e)}); refazendo o "
                           f"corte sem meme, emoji, música e efeitos.", SEM_EXTRAS_CORTE, SEM_EXTRAS_CFG,
                           "sem efeitos", caminho) from e
    if tem_placa and (_TRAVAS["placa"] > 0 or _TRAVAS["placa_item"] or seguro):
        # a placa já travou antes neste lote, a prévia deste vídeo travou (ou modo seguro): direto no processador,
        # sem esperar 120 s de novo
        motivo = None if seguro else "travou antes neste lote" if _TRAVAS["placa"] > 0 else "a prévia travou"
        if motivo:
            _aviso(f"Montando {tipo} direto no processador (libx264): {motivo}.")
    else:
        try:
            rodar(args, tem_placa)
            return {"queda": None, "encoder": enc, "sem_loudnorm": False}
        except midia.Travou as e:
            travou, primeiro = e, e
        except RuntimeError as e:
            travou, primeiro = None, e
        opcional_quebrada(primeiro)
        motivo = _motivo_curto(primeiro)
        if travou is not None and (not tem_placa or _TRAVAS["por_tipo"].get(tipo, 0) >= _TRAVAS["max"]):
            raise RuntimeError(_msg_travou(_TRAVAS["por_tipo"].get(tipo, 0))) from travou
        _aviso(f"FFmpeg falhou ({enc}, {motivo}); tentando de novo só no processador (libx264). "
               f"Detalhe: {str(primeiro)[-300:]}")
    try:
        rodar(novo, False)
        return {"queda": motivo, "encoder": enc_cpu, "sem_loudnorm": False}
    except midia.Travou as e:
        raise RuntimeError(_msg_travou(_TRAVAS["por_tipo"].get(tipo, 0))) from e
    except RuntimeError as e:
        segundo = e
    opcional_quebrada(segundo)
    # último recurso: o mesmo comando sem o loudnorm (o volume é conferido e corrigido no fim)
    arq = None
    for k, x in enumerate(novo):
        if x in ("-/filter_complex", "-filter_complex_script") and k + 1 < len(novo):
            arq = Path(pasta) / novo[k + 1]
    if arq is None or not arq.is_file() or "loudnorm=" not in arq.read_text(encoding="utf-8"):
        raise segundo
    texto = arq.read_text(encoding="utf-8")
    arq.write_text(re.sub(r"loudnorm=I=[^,\[;]*,", "", texto), encoding="utf-8")
    _aviso(f"FFmpeg falhou de novo ({_motivo_curto(segundo)}); seguindo sem o loudnorm (o volume é corrigido "
           f"na conferência final).")
    try:
        rodar(novo, False)
    except midia.Travou as e:
        raise RuntimeError(_msg_travou(_TRAVAS["por_tipo"].get(tipo, 0))) from e
    return {"queda": motivo, "encoder": enc_cpu, "sem_loudnorm": True}


def _emojis_no_tempo(corte: dict, trechos_info: list, inicios: list) -> list:
    """Converte os emojis sugeridos (tempo do vídeo original) para o tempo do vídeo final."""
    out = []
    for e in (corte.get("emojis") or [])[:EMOJIS_MAX]:
        nome = str(e.get("emoji", "")).strip()
        if not (config.EMOJIS / f"{nome}.png").exists():
            continue
        for t, ini in zip(trechos_info, inicios):
            if t.get("cold"):
                continue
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
                if t.get("cold"):
                    continue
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


# ---------- Destaq Cut: projeto editado à mão (corte["manter_tudo"]) ----------
# O motor não corta, não junta e não enfeita nada sozinho. Placa, bipe, limpeza da voz e volume continuam. A música do
# projeto vem só de corte["musicas"].
MANTER_CORTE = {"edicao": True, "tirar_pausas": False, "titulo_gancho": "", "selos": [], "selos_ligado": False,
                "sem_emojis": True, "comentarios": [], "memes_auto": False, "comentarios_auto": False, "extras": []}
MANTER_CFG = {"jcut_edicao": False, "transicao_capitulos": False, "sfx_edicao": False, "musica_edicao": False,
              "musica_ritmo": False, "selo_serie_lote": "", "usar_tela_final": False, "esticar_enfase": False}
MANTER_APARENCIA = {"memes": {k: False for k in ("emojis", "zoom", "popup_dinheiro", "popup_numeros", "zoom_enfase",
                                                 "comentarios", "punch_in", "auto", "comentarios_auto",
                                                 "abertura_forte")}, "legenda": {"emoji": False}}
FADE_EMENDA_MANTER = 0.002


def _trechos_manter(corte: dict, trechos: list, videos: dict, transcricoes: dict, infos: dict, fps: int) -> list:
    """Trechos do projeto com a conta de tempo do Destaq Cut (destaq/tempo.py): cada um leva `_rel` (o que fica, em
    segundos na grade de quadros). As passadas (velocidade, pausa acelerada, replay) ficam em corte["_passadas"]."""
    for v in dict.fromkeys(t["video"] for t in trechos):       # palavrão e dado pessoal só se acham na fala
        if infos[v].tem_audio and (not midia_imagem._ouvida(transcricoes.get(v)) or not destaq_base._ouvido_ate(
                corte, v, max(min(float(t["fim"]), infos[v].duracao) for t in trechos if t["video"] == v))):
            raise RuntimeError("Ainda estou ouvindo os vídeos do projeto: gere de novo quando a fala estiver pronta.")
    pausas.gravar_emendas(corte, videos, transcricoes)
    base = dict(corte, trechos=[dict(t, id=t.get("id") or f"t{t['_oi'] + 1}") for t in trechos])
    falas = {v: (transcricoes.get(v) or {}).get("palavras") or [] for v in infos}
    durs = {v: i.duracao for v, i in infos.items()}
    calc = corte["_calc"] = legenda_projeto.contar(corte, trechos, falas, durs, fps)
    corte["_passadas"] = calc["passadas"]
    # efeitos no lugar certo, com aviso do que ficou de fora
    efeitos_projeto.preparar(corte, calc, base, falas, {v: {"dur": d} for v, d in durs.items()})
    out = []
    for p in tempo.trechos_do_render(calc):
        t = dict(trechos[p["k"]], inicio=p["a"], fim=p["b"], _rel=[(x / fps, y / fps) for x, y in p["rel"]])
        if p["congela"]:
            t["_congela"] = p["congela"] / fps
        if p["cont"]:
            t.update(_cont=True, _herda=True, _n=0)
        out.append(t)
    return out


def _planos_manter(t: dict, planos: list, a: float, fps: int) -> list:
    """Trocas de câmera do trecho sem perder nem ganhar quadro (a soma tem de ser a do projeto)."""
    rel = [(round(x * fps), round(y * fps)) for x, y in t["_rel"]]
    limites = [0] + [round(p[0] * fps) for p in planos[1:]] + [max(rel[-1][1], round(planos[-1][1] * fps))]
    subs = []
    for c0, c1, fatia in tempo.fatiar(rel, limites, fps):
        meio = (c0 + c1) / 2 / fps
        r0, r1, modo, am = next((p for p in planos if p[0] <= meio < p[1]), planos[-1])
        s = dict(t, inicio=a + c0 / fps, fim=a + c1 / fps, _amostras=am, _modo=modo, _sub=True,
                 _cont=bool(subs) or bool(t.get("_cont")), _n=t.get("_n", 1) if not subs else 0,
                 _fixo=(r1 - r0) <= PLANO_CURTO_FIXO, _rel=[(x / fps, y / fps) for x, y in fatia])
        s.pop("_congela", None)
        subs.append(s)
    if t.get("_congela"):
        subs[-1]["_congela"] = t["_congela"]
    return subs


def _fechar_pedacos(pedacos: list, rel: list) -> list:
    """Os pedaços cobrem `rel` inteiro: lasca que a divisão por rosto descartou volta para o vizinho."""
    out = []
    for x, y in rel:
        meus = [list(p) for p in pedacos if x - 1e-6 <= (p[0] + p[1]) / 2 <= y + 1e-6] or [[x, y, False, True]]
        meus[0][0], meus[0][3], meus[-1][1] = x, True, y
        for p, prox in zip(meus, meus[1:]):
            p[1] = prox[0]
        out += [tuple(p) for p in meus]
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
    if (info.get("vista") or {}).get("livre"):         # destaq: o recorte que a pessoa pôs à mão
        w, h, x, y = editor_render.retangulo_vista(info["vista"], inf, ow, oh)
        pts = [((cx * inf.largura - x) / w, (cy * inf.altura - y) / h, 0.625 * tam * inf.largura / h) for _, fs in amostras
               for cx, cy, tam in fs]
        return [p for p in pts if -0.1 <= p[0] <= 1.1 and -0.1 <= p[1] <= 1.1]
    if modo == "rosto" and info.get("amostras"):   # onde o recorte (que segue o rosto) está nesse momento
        try:
            todas = info["amostras"]
            ts, centros = info.get("_trilha_pronta") or (
                [t for t, _ in todas], _trilha(todas, None, bool(info.get("fixo")), cw / inf.largura / 2))
            c = float(np.interp(tr, ts, centros))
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


def _enfases_finais(info_trechos: list) -> list:
    """Tempos (vídeo final) dos zooms de ênfase que entraram de fato."""
    out = []
    for x in info_trechos:
        ints = [(p + x["orig_a"], q + x["orig_a"]) for p, q in x["ints"]]
        for e in x.get("enfase_usada", []):
            r = pausas.mapear(e + x["orig_a"], ints)
            if r is not None:
                out.append(x["offset"] + r)
    return sorted(out)


def _inicios_planos(info_trechos: list) -> list:
    """[(tempo_final, layout)] em que o PLANO muda: começo de cada cena, cada troca de câmera e cada vez que o
    enquadramento troca de verdade (recorte do rosto <-> cena aberta no cinema, quando ele some da câmera). Os
    cortes secos no meio do mesmo enquadramento NÃO contam: a legenda fica numa altura só por plano."""
    out, ultimo = [], None
    for info in info_trechos:
        modo = info.get("modo") or ""
        for k, p in enumerate(info.get("pedacos") or [(0.0, 0.0, False)]):
            lay = "cinema" if (p[2] or modo == "cinema") else modo
            novo_trecho = k == 0 and not info.get("herda")
            if lay == ultimo and not novo_trecho:
                continue
            try:
                r = pausas.mapear(p[0], info["ints"]) if k else 0.0
            except Exception:  # noqa: BLE001
                r = None
            if r is None:
                continue
            t = round(float(info["offset"]) + r, 3)
            if out and abs(out[-1][0] - t) < 1e-3:
                out[-1] = (t, lay)
            else:
                out.append((t, lay))
            ultimo = lay
    return out


def _rostos_no_tempo(info_trechos: list, ow: int, oh: int, passo: float = 0.2) -> list:
    """Rostos no vídeo final ao longo do tempo, só das amostras que já existem (sem nova análise):
    [(tempo_final, [(cx, cy, meia_altura)])]. Serve para a legenda desviar dos olhos."""
    out = []
    for info in info_trechos:
        am = info.get("amostras") or []
        if not am or info.get("modo") not in ("rosto", "duplo") and not (info.get("vista") or {}).get("livre"):
            continue
        if info["modo"] == "rosto":       # a trilha é a mesma em todas as amostras: feita uma vez (1 h de câmera fixa)
            try:
                meia = _dims("rosto", info["inf"], info.get("alt_rosto"))[0] / info["inf"].largura / 2
                info = dict(info, _trilha_pronta=(np.array([t for t, _ in am], float),
                                                  np.array(_trilha(am, None, bool(info.get("fixo")), meia), float)))
            except Exception:  # noqa: BLE001  (cai na conta de cada amostra, que trata o erro)
                pass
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


def _emojis_da_legenda(lista: list, entradas: list, filtros: list, n_ent: int, fps: int, escala: float) -> int:
    """Emoji PNG (emojis/) acima da palavra-chave da legenda, decidido pelo legendas.gerar_ass ([{t, fim, nome, x,
    y, lado}] em px do vídeo de 1080): entra subindo 24 px em 150 ms com fade de 0,1 s e sai em fade de 0,2 s.
    Liga "[vass]" (vídeo com o .ass) a "[vleg]". Devolve o novo número de entradas."""
    atual = "[vass]"
    for k, e in enumerate(lista):
        lado = max(int(e["lado"] * escala) // 2 * 2, 16)
        dur = max(float(e["fim"]) - float(e["t"]), 0.5)
        x = int(e["x"] * escala) - lado // 2
        y = int(e["y"] * escala) - lado // 2
        t0 = float(e["t"])
        entradas += ["-loop", "1", "-t", f"{dur:.3f}", "-framerate", str(fps), "-i", str(config.EMOJIS / f"{e['nome']}.png")]
        filtros.append(f"[{n_ent}:v]format=rgba,scale={lado}:{lado}:flags=lanczos,fade=t=in:st=0:d=0.1:alpha=1,"
                       f"fade=t=out:st={max(dur - 0.2, 0):.3f}:d=0.2:alpha=1,setpts=PTS-STARTPTS+{t0:.3f}/TB[eleg{k}]")
        sobe = f"{24 * escala:.1f}*max(0\\,1-(t-{t0:.3f})/0.15)"
        saida = "[vleg]" if k == len(lista) - 1 else f"[vel{k}]"
        filtros.append(f"{atual}[eleg{k}]overlay=x={x}:y={y}+{sobe}:eval=frame:eof_action=pass{saida}")
        atual = saida
        n_ent += 1
    return n_ent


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


# ---------- planos (trocas de câmera) ----------
def _fatiar_amostras(amostras, r0: float, r1: float):
    """Amostras (e brilho) de [r0, r1) do trecho, com o tempo recomeçando em 0."""
    out = rostos.Amostras((t - r0, fs) for t, fs in amostras if r0 - 1e-6 <= t < r1 - 1e-6)
    out.luma = [(t - r0, *v) for t, *v in (getattr(amostras, "luma", None) or []) if r0 - 1e-6 <= t < r1 - 1e-6]
    out.trocas = None
    return out


def _modo_do_plano(inf, amostras, modo_pedido: str) -> tuple:
    """(layout, amostras) de um plano: a mesma decisão de antes (rosto/duplo/cinema), agora por plano."""
    modo = modo_pedido
    if modo == "auto":
        modo = rostos.decidir_modo(inf, amostras)
        if modo == "cinema":       # fonte 4K com rosto em parte do plano: recorte vertical seguindo o rosto
            filtradas = _preferir_recorte(inf, amostras)
            if filtradas is not None:
                modo, amostras = "rosto", filtradas
    if modo in ("rosto", "duplo") and not amostras:
        modo = "cinema"
    return modo, amostras


def _centro_rosto(amostras) -> tuple | None:
    """(cx, cy) mediano do maior rosto do plano, ou None."""
    xs = [max(fs, key=lambda f: f[2])[:2] for _, fs in amostras if fs]
    if not xs:
        return None
    return float(np.median([x for x, _ in xs])), float(np.median([y for _, y in xs]))


def _planos_do_trecho(inf, amostras, d: float, modo_pedido: str) -> list:
    """Divide o trecho nas trocas de plano (scdet medido na mesma leitura dos rostos) e decide o layout de cada plano
    uma vez só. Trocas a menos de 0,6 s viram uma; plano com menos de 1,5 s fica com o vizinho; planos seguidos com o
    mesmo layout e o rosto no mesmo lugar (falso corte: farol, túnel) viram um só. Devolve [(r0, r1, layout, amostras)]
    relativos ao trecho; um item só = trecho sem troca de plano (o caso da GoPro presa no carro)."""
    trocas = getattr(amostras, "trocas", None) or []
    cortes = [0.0]
    for t in sorted(trocas):
        if t - cortes[-1] >= PLANO_TROCA_MIN and d - t >= PLANO_TROCA_MIN:
            cortes.append(float(t))
    faixas = list(zip(cortes, cortes[1:] + [d]))
    if len(faixas) == 1:
        return [(0.0, d, None, amostras)]
    # plano curto junta com o anterior (o primeiro, com o seguinte)
    juntas = []
    for r0, r1 in faixas:
        if juntas and r1 - r0 < PLANO_MIN:
            juntas[-1] = (juntas[-1][0], r1)
        else:
            juntas.append((r0, r1))
    if len(juntas) > 1 and juntas[0][1] - juntas[0][0] < PLANO_MIN:
        juntas[1] = (juntas[0][0], juntas[1][1])
        juntas.pop(0)
    planos = []
    for r0, r1 in juntas:
        am = _fatiar_amostras(amostras, r0, r1)
        modo, am_m = _modo_do_plano(inf, am, modo_pedido)
        planos.append([r0, r1, modo, am_m, _centro_rosto(am_m) if modo != "cinema" else None])
    unidos = []
    for pl in planos:
        if unidos:
            ant = unidos[-1]
            mesmo_lugar = (ant[2] == pl[2] == "cinema") or (
                ant[2] == pl[2] and ant[4] and pl[4] and abs(ant[4][0] - pl[4][0]) < 0.08
                and abs(ant[4][1] - pl[4][1]) < 0.06)
            if mesmo_lugar:
                am = _fatiar_amostras(amostras, ant[0], pl[1])
                modo, am_m = _modo_do_plano(inf, am, modo_pedido)
                unidos[-1] = [ant[0], pl[1], modo, am_m, _centro_rosto(am_m) if modo != "cinema" else None]
                continue
        unidos.append(pl)
    if len(unidos) == 1:
        return [(0.0, d, None, amostras)]
    return [(r0, r1, modo, am) for r0, r1, modo, am, _ in unidos]


def _tom_ambiente(rel: list, d: float, minimo: float = 0.25, maximo: float = 1.0, db=None, a: float = 0.0,
                  fim_fala: float | None = None):
    """(ini, fim, ganho_db) relativos ao trecho: som só de ambiente para pôr por baixo da imagem parada. Vem de uma
    pausa que o corte de pausas tirou (nunca da fala; 60 ms de folga nas pontas) e, com o volume medido (db =
    pausas.energia do vídeo, a = início do trecho no original), é igualado ao fundo logo antes do fim (o que vem
    depois da última palavra, fim_fala): até +20 dB, nunca acima desse fundo. Pausa que precisaria de mais de +20 dB:
    a pausa mais perto do fim que não precise (ou o próprio fundo depois da última palavra). None se não houver."""
    lacunas = [(y + 0.06, x2 - 0.06) for (_, y), (x2, _) in zip(rel, rel[1:]) if x2 - y - 0.12 >= minimo]
    cauda = None
    if fim_fala is not None and rel and rel[-1][1] - (fim_fala + 0.08) >= 0.12:
        cauda = (fim_fala + 0.08, rel[-1][1])
    if db is None or not len(db):
        if not lacunas:
            return None
        g0, g1 = max(lacunas, key=lambda g: g[1] - g[0])
        return round(g0, 3), round(min(g1, g0 + maximo, d), 3), 0.0
    P = pausas.PASSO

    def nivel(x0, x1):
        i0, i1 = int((a + x0) / P), int((a + x1) / P) + 1
        v = db[max(i0, 0):max(min(i1, len(db)), i0 + 1)]
        return float(10 * np.log10(np.mean(10 ** (np.asarray(v, np.float64) / 10)))) if len(v) else None

    alvo_reg = cauda or ((max(rel[-1][1] - 0.3, rel[-1][0]), rel[-1][1]) if rel else None)
    alvo = nivel(*alvo_reg) if alvo_reg else None
    cands = []
    for g0, g1 in lacunas:
        g1 = min(g1, g0 + maximo, d)
        nv = nivel(g0, g1)
        if nv is not None:
            cands.append((g0, g1, nv))
    if alvo is None:
        if not cands:
            return None
        g0, g1, _ = max(cands, key=lambda c: c[1] - c[0])
        return round(g0, 3), round(g1, 3), 0.0
    bons = [c for c in cands if alvo - c[2] <= 20.0]        # precisa de até +20 dB (ou de menos volume)
    if bons:
        g0, g1, nv = max(bons, key=lambda c: c[1])          # a mais perto do fim
        return round(g0, 3), round(g1, 3), round(min(alvo - nv, 20.0), 1)
    if cauda:                                               # o próprio fundo depois da última palavra
        return round(cauda[0], 3), round(cauda[1], 3), 0.0
    if cands:
        g0, g1, nv = max(cands, key=lambda c: c[2])         # a mais alta, com +20 dB (nunca acima do fundo)
        return round(g0, 3), round(g1, 3), 20.0
    return None


def _fim_fala_rel(palavras: list, a: float, b: float) -> float | None:
    """Fim (plausível) da última palavra do trecho [a, b), relativo ao início dele."""
    ws = [w for w in palavras if a <= float(w[0]) < b]
    return pausas._fim_real(ws[-1]) - a if ws else None


def _inicios_de_frase(pedacos: list, palavras: list, a: float) -> set:
    """Inícios (relativos ao trecho) dos pedaços que começam uma FRASE: o zoom do corte seco só muda nesses (no
    meio da frase, o mesmo enquadramento continua). Começo de frase = a palavra anterior termina com . ? ! ou
    houve 1,2 s ou mais de silêncio antes (no original), ou não há fala antes no trecho."""
    out = set()
    ws = sorted((float(w[0]), pausas._fim_real(w), str(w[2])) for w in palavras)
    for p in pedacos:
        x = p[0]
        t = a + x
        antes = [w for w in ws if w[0] < t - 0.02 and w[0] >= a - 3.0]
        depois = next((w for w in ws if w[0] >= t - 0.05), None)
        if not antes:
            out.add(round(x, 3))
            continue
        ult = antes[-1]
        if re.search(r"[.?!…]$", ult[2].strip()) or (depois is not None and depois[0] - ult[1] >= 1.2):
            out.add(round(x, 3))
    return out


# ---------- privacidade: campo "ocultar" do corte ----------
MOTIVOS_BIPAR = ("endereco", "nome", "telefone", "cpf", "placa", "cep", "palavrao")
MOTIVOS_SEM_LEGENDA = ("gps", "oracao", "cortesia")
ACOES_OCULTAR = ("bipar", "mascarar", "sem_legenda")


def _liberado(item: dict, liberados: list) -> bool:
    """O item de "ocultar" foi liberado pela pessoa na revisão ("Tirar bipe", "Mostrar")? Mesma regra do servidor:
    mesmo vídeo, mesma ação e início a menos de 0,6 s."""
    for lib in liberados:
        try:
            if (isinstance(lib, dict) and lib.get("video") == item.get("video")
                    and (lib.get("acao") is None or lib.get("acao") == item.get("acao"))
                    and abs(float(lib.get("inicio")) - float(item.get("inicio"))) < 0.6):
                return True
        except (TypeError, ValueError):
            continue
    return False


def _itens_ocultar(corte: dict) -> list:
    """[(ini, fim, motivo, video ou None, acao)] válidos do campo "ocultar" (tempo do vídeo de origem).
    Formato da seleção (docs/API.md, 1.4.0): {video, inicio, fim, motivo, acao, texto}; também aceita o antigo
    {ini, fim, motivo}. acao: "bipar" (bipe/silêncio + "•••"), "mascarar" ("•••" com o áudio normal) ou
    "sem_legenda" (áudio normal, a palavra fora da legenda). Sem acao, vem do motivo (endereço/nome/telefone/cpf/
    placa/cep -> bipar; gps/oração/cortesia/baixa_confianca -> sem_legenda). Itens em "ocultar_liberado" (a pessoa
    liberou na tela) NUNCA são escondidos. Plano antigo sem o campo, ou item mal formado: ignorado."""
    out = []
    lista = corte.get("ocultar")
    liberados = corte.get("ocultar_liberado") if isinstance(corte.get("ocultar_liberado"), list) else []
    for it in lista if isinstance(lista, list) else []:
        try:
            if not isinstance(it, dict):
                continue
            ini = it.get("inicio") if it.get("inicio") is not None else it.get("ini")
            a, b = float(ini), float(it.get("fim"))
            if not (math.isfinite(a) and math.isfinite(b)) or b <= a or b - a > 30:
                continue
            motivo = unicodedata.normalize("NFKD", str(it.get("motivo") or "")).encode("ascii", "ignore").decode()
            motivo = motivo.strip().lower()
            acao = str(it.get("acao") or "").strip().lower()
            if acao not in ACOES_OCULTAR:
                if motivo in MOTIVOS_BIPAR:
                    acao = "bipar"
                elif motivo in MOTIVOS_SEM_LEGENDA or motivo == "baixa_confianca":
                    acao = "sem_legenda"
                else:
                    continue
            if _liberado(dict(it, inicio=a, acao=it.get("acao") or acao), liberados):
                continue
            out.append((a, b, motivo, it.get("video") or None, acao))
        except (TypeError, ValueError):
            continue
    return out


def _mascarar_palavrao(palavra: str, cfg: dict) -> str:
    """"caralho," -> "c*ralho," (a mesma lista da legenda da narração, com as gírias como "carai")."""
    from .narracao import PALAVROES_EXTRA
    censura = cfg.get("censura") if isinstance(cfg.get("censura"), dict) else {}
    return legendas.censurar(str(palavra), {**(config.PADRAO.get("censura") or {}), **PALAVROES_EXTRA, **censura})


def _plano_v2(corte: dict) -> bool:
    """Corte de plano versão 2 (1.4.0): a seleção já decidiu o que esconder (campo "ocultar"); a detecção antiga de
    dado pessoal (privacidade.trechos_sensiveis) fica só para os lotes antigos. Sem isso, o "Tirar bipe" da tela não
    tiraria o bipe do vídeo."""
    try:
        if int(corte.get("_plano_versao") or corte.get("plano_versao") or 0) >= 2:
            return True
    except (TypeError, ValueError):
        pass
    return any(k in corte for k in ("ocultar", "ocultar_liberado", "sugerido_por", "sugestao_original",
                                    "abrir_com_ligado", "selos_ligado"))


def _mapear_faixa(a: float, b: float, abs_ints: list):
    """Faixa do tempo original -> faixa no tempo do trecho sem pausas (ou None se ficou de fora)."""
    if b <= abs_ints[0][0] or a >= abs_ints[-1][1]:
        return None
    pedacos = []
    for x, y in abs_ints:
        p0, p1 = max(a, x), min(b, y)
        if p1 - p0 > 1e-3:
            r0, r1 = pausas.mapear(p0, abs_ints), pausas.mapear(p1 - 1e-4, abs_ints)
            if r0 is not None and r1 is not None:
                pedacos.append((r0, r1 + 1e-4))
    if not pedacos:
        return None
    return min(x for x, _ in pedacos), max(y for _, y in pedacos)


# ---------- selos ----------
def _fmt_num(v) -> str:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return str(v or "")
    if not math.isfinite(n):
        return ""
    txt = f"{abs(n):,.0f}".replace(",", ".")
    return ("-" if n < 0 else "") + txt


def _fmt_curto(v) -> str:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return str(v or "")
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "M"
    if n >= 1000:
        return f"{n / 1000:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "K"
    return _fmt_num(n)


def serie_no_dia(sel: dict, data: str | None) -> dict:
    """A série como estava NO DIA DA GRAVAÇÃO (data = AAAA-MM-DD), não no dia do render: N contado do "comeco" até a
    data (tipo "dia"; dia 1 = começo) e acumulado = o que já havia antes dos dias anotados + os dias anotados até a
    data (dias = {AAAA-MM-DD: valor}). Devolve uma cópia de sel com n/acumulado ajustados e
    "faturamento_do_dia": True/False (a data tem valor anotado?). Sem data válida: sel como está."""
    import datetime as _dt
    out = dict(sel)
    if not data or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data)):
        return out
    try:
        dia = _dt.date.fromisoformat(str(data))
    except ValueError:
        return out
    if str(sel.get("tipo") or "dia") == "dia" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(sel.get("comeco") or "")):
        try:
            out["n"] = max(1, (dia - _dt.date.fromisoformat(str(sel["comeco"]))).days + 1)
        except ValueError:
            pass
    dias = sel.get("dias") if isinstance(sel.get("dias"), dict) else {}
    if dias:
        def num(v):
            try:
                x = float(v)
                return x if math.isfinite(x) else 0.0
            except (TypeError, ValueError):
                return 0.0
        total_dias = sum(num(v) for v in dias.values())
        base = num(sel.get("acumulado")) - total_dias            # o que já havia antes de anotar dia a dia
        out["acumulado"] = round(base + sum(num(v) for d, v in dias.items() if str(d) <= str(data)), 2)
    out["faturamento_do_dia"] = str(data) in dias
    return out


def texto_serie(cfg: dict, canal: str | None = None, data: str | None = None) -> str:
    """Texto do selo do desafio do canal (vazio se desligado), no dia da GRAVAÇÃO (data = AAAA-MM-DD; sem data, o
    cfg["data_gravacao"] ou hoje). 1.7.3: o cálculo é do desafio.py (marcadores novos e antigos, corte por palavra)."""
    from . import desafio
    try:
        d = desafio.do_canal(cfg, canal)
        return desafio.texto_do_selo(d, data or cfg.get("data_gravacao"), d["n"] if d["tipo"] == "episodio" else None)
    except Exception:  # noqa: BLE001  (o selo é extra: nunca quebra o render)
        return ""


def _canal_de_motorista(cfg: dict, corte: dict) -> bool:
    """O canal do lote é do tipo "Motorista de app"? (rótulos e emojis de corrida só nele)"""
    from . import canais
    return canais.eh_motorista(cfg, cfg.get("canal") or corte.get("canal"))


def _serie_do_lote(cfg: dict, corte: dict) -> str:
    """Selo do desafio deste corte. Congelado por lote: a pipeline grava o texto no lote no 1º render e passa em
    cfg["selo_serie_lote"] (gerar de novo, depois da meia-noite ou com o acumulado já maior, não muda um vídeo já
    postado). Sem ele, calcula pelo dia da gravação (cfg["data_gravacao"])."""
    from . import desafio
    try:
        d = desafio.do_canal(cfg, corte.get("canal"))
        if not d["ligado"] or not desafio.vale(d, cfg.get("modo_lote")):    # desligado, ou não vale neste modo
            return ""
    except Exception:  # noqa: BLE001
        return ""
    if isinstance(cfg.get("selo_serie_lote"), str):
        return desafio.caber(legendas.texto_tela(cfg["selo_serie_lote"]))
    return texto_serie(cfg, corte.get("canal"), cfg.get("data_gravacao"))


def _texto_parte(corte: dict) -> str:
    """ "PARTE 1" / "PARTE 2" para corte com parte = {n, de} (história em 2 partes), ou ""."""
    pt = corte.get("parte")
    try:
        n, de = int(pt.get("n")), int(pt.get("de"))
    except (AttributeError, TypeError, ValueError):
        return ""
    return f"PARTE {n}" if 1 <= n <= de and de >= 2 else ""


# selo de horário do arco do dia: 46 px no vertical (crítico editorial: 44 a 48 px; o padrão da legenda era 40)
SELO_TAM_HORARIO = 46
if getattr(legendas, "SELO_TAM", SELO_TAM_HORARIO) < SELO_TAM_HORARIO:
    legendas.SELO_TAM = SELO_TAM_HORARIO


def _selos_do_corte(corte: dict, info_trechos: list, desloc: float) -> list:
    """[(t_final, texto)] do campo "selos". Formatos aceitos, nesta ordem de preferência:
    {video, tempo, texto} da seleção (tempo do vídeo de origem, convertido pelo corte das pausas; "inicio" vale como
    "tempo"); {trecho, texto} (selo no começo do trecho de índice `trecho` do plano: usado quando o tempo cai numa
    pausa que saiu, e no formato da rodada 2, cujo `t` era na soma BRUTA dos trechos); {t, texto} (segundos do corte,
    somado ao cold open, que vem antes). "selos_ligado": false (hora da câmera não confirmada) = nenhum selo."""
    out = []
    if "selos_ligado" in corte and not config._booleano(corte.get("selos_ligado"), False):
        return out
    lista = corte.get("selos")
    historia = [x for x in info_trechos if not x.get("cold")]

    def pelo_tempo(vid, tempo):
        for info in historia:
            if info["video"] == vid and info["orig_a"] - 0.3 <= tempo < info["orig_a"] + info["d"]:
                ints = [(x + info["orig_a"], y + info["orig_a"]) for x, y in info["ints"]]
                r = pausas.mapear(max(tempo, ints[0][0]), ints)
                if r is None:                    # caiu numa pausa que saiu: o próximo pedaço que ficou
                    r = next((pausas.mapear(x, ints) for x, _ in ints if x >= tempo), None)
                if r is not None:
                    return info["offset"] + r
        return None

    def pelo_trecho(k):
        infos_k = [x for x in historia if x.get("oi") is not None and x["oi"] <= k]
        if not infos_k:
            return None
        alvo = max(x["oi"] for x in infos_k)       # trecho juntado com o anterior: o mais próximo antes
        info = next(x for x in historia if x.get("oi") == alvo)
        return info["offset"] + (info["trans"][1] if info.get("trans") else 0.0) + 0.2

    for it in lista if isinstance(lista, list) else []:
        try:
            texto = legendas.texto_tela(it.get("texto"))[:32].strip()
            if not texto:
                continue
            tf = None
            tempo = it.get("tempo") if it.get("tempo") is not None else it.get("inicio")
            if it.get("video") is not None and tempo is not None:
                tf = pelo_tempo(it["video"], float(tempo))
            k = it.get("trecho")
            if tf is None and k is not None and not isinstance(k, bool):
                tf = pelo_trecho(int(k))
            if tf is None and it.get("t") is not None and it.get("video") is None:
                t = float(it["t"])
                if math.isfinite(t) and t >= 0:
                    tf = t + desloc
            if tf is not None and math.isfinite(tf):
                out.append((round(tf, 3), texto))
        except (TypeError, ValueError, AttributeError, KeyError, StopIteration):
            continue
    return out


# ---------- memes e comentários automáticos ----------
def _arq_auto(pasta_trabalho: Path) -> Path:
    """Registro do lote (moldes e memes já usados por outros cortes): fica na pasta do lote, não na de trabalho."""
    pt = Path(pasta_trabalho)
    base = pt.parent.parent if pt.parent.name == "trabalho" else pt.parent
    return base / "automaticos.json"


def _ler_auto(pasta_trabalho: Path) -> dict:
    try:
        d = json.loads(_arq_auto(pasta_trabalho).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar_auto(pasta_trabalho: Path, cid: str, chave: str, valor) -> None:
    try:
        arq = _arq_auto(pasta_trabalho)
        with config.trava(arq):
            d = _ler_auto(pasta_trabalho)
            d.setdefault(chave, {})[str(cid)] = valor
            config.gravar_atomico(arq, json.dumps(d, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        pass


def _escolher_meme(tipo: str, semente: str, usados_outros: set):
    """Meme aprovado e baixado com a etiqueta do gatilho (sorteio fixo por corte, evitando os que outros cortes do
    lote já usaram). None se a biblioteca estiver vazia ou nada casar."""
    try:
        from . import memes as memes_lib
        lista = memes_lib.aprovados()
    except Exception:  # noqa: BLE001
        return None
    for etq in efeitos.ETIQUETAS_MEME.get(tipo, [tipo]):
        cands = [m for m in lista if etq in (m.get("tags") or []) and Path(str(m.get("caminho") or "")).is_file()]
        if not cands:
            continue
        novos = [m for m in cands if m.get("id") not in usados_outros] or cands
        k = int(hashlib.sha1(f"{semente}|{etq}".encode("utf-8")).hexdigest()[:8], 16) % len(novos)
        return dict(novos[k])
    return None


class _EstimaFinal:
    """Tempo FINAL estimado (depois do corte de pausas) de um instante do vídeo de origem, ANTES do render: os mesmos
    intervalos que o render vai manter (pausas.intervalos, com energia e VAD do cache). Serve para decidir os
    conflitos do meme (gancho, começo/fim) antes de devolver a pausa dele aos intervalos."""

    def __init__(self, trechos, videos, transcricoes, energias, infos, tirar: bool, max_pausa: float):
        self.ints = []
        for t in trechos:
            vid = t["video"]
            a, b = float(t["inicio"]), float(t["fim"])
            ints = [(a, b)]
            if tirar:
                try:
                    db = energias.get(vid)
                    if db is None and infos[vid].tem_audio:
                        db = energias[vid] = pausas.energia(videos[vid])
                    vad = pausas.fala_vad(videos[vid], so_cache=True) if infos[vid].tem_audio else None
                    ints = pausas.intervalos(a, b, transcricoes.get(vid, {}).get("palavras", []), db,
                                             max_pausa=max_pausa, vad=vad)
                except Exception:  # noqa: BLE001
                    ints = [(a, b)]
            self.ints.append(ints)
        self.total = sum(y - x for ints in self.ints for x, y in ints)

    def __call__(self, k: int, t: float) -> float:
        antes = sum(y - x for ints in self.ints[:k] for x, y in ints)
        return antes + sum(max(0.0, min(y, t) - x) for x, y in self.ints[k])


def _meme_valido(caminho: str, tipo: str) -> str | None:
    """Confere o arquivo do meme ANTES de usar (ffprobe e uma decodificação curta, com tempo-limite): arquivo
    estragado, truncado ou sem a trilha esperada derrubaria o corte inteiro. None = ok; senão, o motivo."""
    try:
        if not Path(caminho).is_file():
            return "arquivo não encontrado"
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                         str(caminho)], timeout=20)
        d = json.loads(r.stdout or b"{}")
        sts = d.get("streams") or []
        tem_v = any(x.get("codec_type") == "video" for x in sts)
        tem_a = any(x.get("codec_type") == "audio" for x in sts)
        if (tipo in ("video", "imagem") and not tem_v) or (tipo == "som" and not tem_a):
            return "sem a imagem/o som esperado"
        midia.rodar([midia.FFMPEG, "-v", "error", "-xerror", "-t", "2.2", "-i", str(caminho), "-f", "null", "-"],
                    timeout=30)
        return None
    except Exception as e:  # noqa: BLE001
        linhas = [ln.strip() for ln in str(e).splitlines() if ln.strip()]
        return (linhas[-1].split(": ")[-1] if linhas else type(e).__name__)[:80]


def _planejar_meme(trechos: list, videos: dict, transcricoes: dict, energias: dict, infos: dict,
                   com_popup: bool = True, estima=None, tit: float = 0.0, popups_orig: list | None = None,
                   coment_orig: list | None = None) -> dict | None:
    """Gatilho + pausa de verdade para o meme (tempo do vídeo de origem). Procura, depois da palavra-gatilho (até
    2,5 s), um silêncio entre duas falas de 0,9 s ou mais (sem voz no VAD); sem ele, o congelamento logo depois do
    gatilho. Os conflitos são decididos AQUI, antes de a pausa voltar ao vídeo: tempo final estimado (estima) fora
    do gancho/3 s iniciais e dos 2 s finais, longe de pop-up (popups_orig: [(video, t)]) e de comentário
    (coment_orig: [(video, t)]); meme de dinheiro nunca com o pop-up de dinheiro ligado.
    Devolve {video, tipo, g0, gap, idx, congela?, t_est} do melhor (dinheiro > fail/raiva/choque > risada; pausa de
    verdade antes do congelamento; o mais cedo), ou None."""
    cands = []
    popups_orig, coment_orig = popups_orig or [], coment_orig or []

    def livre(k, vid, g0, dur_max):
        if any(v == vid and g0 - 1.5 <= tp <= g0 + dur_max + 0.6 for v, tp in popups_orig):
            return False
        if any(v == vid and g0 - 3.5 <= tc <= g0 + dur_max + 0.6 for v, tc in coment_orig):
            return False
        if estima is None:
            return True
        tf = estima(k, g0)
        return tf >= max(3.0, tit + 0.3) and tf + dur_max + 2.0 <= estima.total

    for k, t in enumerate(trechos):
        vid = t["video"]
        a, b = float(t["inicio"]), float(t["fim"])
        if t.get("_cold"):
            continue
        ws = sorted((w for w in transcricoes.get(vid, {}).get("palavras", []) if a <= float(w[0]) < b),
                    key=lambda w: float(w[0]))
        if len(ws) < 3:
            continue
        reac = []
        try:
            if infos[vid].tem_audio:
                if vid not in energias:
                    energias[vid] = pausas.energia(videos[vid])
                reac = [(r0, r1) for r0, r1 in pausas.reacoes(transcricoes[vid].get("palavras", []), energias[vid])
                        if a <= r0 < b]
        except Exception:  # noqa: BLE001
            reac = []
        try:
            vad = pausas.fala_vad(videos[vid], so_cache=True) if infos[vid].tem_audio else []
        except Exception:  # noqa: BLE001
            vad = []
        for te, tipo in efeitos.gatilhos_meme(ws, reac):
            if te - a < 3.0:                       # perto do começo: o gancho ainda está na tela
                continue
            if tipo == "dinheiro" and com_popup:   # o pop-up de dinheiro já marca o valor: meme junto polui
                continue
            # sem pausa de verdade logo depois: congela a imagem 0,8-1,2 s logo depois da palavra-gatilho (a voz
            # para; o resto do vídeo anda para a frente). Só se a próxima palavra não começar colada nela.
            prox_w = next((float(w[0]) for w in ws if float(w[0]) >= te - 0.02), None)
            primeiro = k == next((j for j, x in enumerate(trechos) if not x.get("_cold")), 0)
            g0c = round(te + 0.05, 3)
            if (b - te >= 3.5 and (prox_w is None or prox_w - te >= 0.15) and not (primeiro and te - a < 6.5)
                    and livre(k, vid, g0c, 1.2)):
                cands.append((-efeitos.PRIORIDADE_MEME.get(tipo, 1), 1, k, te, {
                    "video": vid, "tipo": tipo, "g0": g0c, "gap": 0.0, "idx": k, "congela": True}))
            for j, w in enumerate(ws):
                fim_w = pausas._fim_real(w)
                if fim_w < te - 0.05:
                    continue
                if float(w[0]) > te + 2.5:
                    break
                prox = float(ws[j + 1][0]) if j + 1 < len(ws) else None
                if prox is None:
                    break                          # depois da última fala: fim do trecho (respiro), não serve
                g0 = fim_w + 0.05
                gap = prox - 0.08 - g0
                if gap < 0.6:                      # pausa de 0,6 s ou mais (o som do meme cabe nela)
                    continue
                if any(min(v1, g0 + gap) - max(v0, g0) > 0.05 for v0, v1 in vad):
                    continue                       # alguém fala no silêncio (passageiro sem transcrição)
                if livre(k, vid, g0, min(gap, 2.0)):
                    cands.append((-efeitos.PRIORIDADE_MEME.get(tipo, 1), 0, k, g0, {
                        "video": vid, "tipo": tipo, "g0": g0, "gap": gap, "idx": k}))
                break
    if not cands:
        return None
    return min(cands, key=lambda c: c[:4])[4]      # mais forte; pausa de verdade antes do congelamento; mais cedo


def _caixas_ass(caminho: Path, t0: float, t1: float, W: int, H: int) -> list:
    """Retângulos (x0, x1, y0, y1, nas coordenadas do ASS) do que o legendas.ass desenha entre t0 e t1: legenda,
    selos, pop-ups, comentários, gancho. Aproximado (texto: ~0,62 x tamanho por letra), sempre para o lado seguro."""
    def seg(ts):
        h, m, x = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(x)
    tam_estilo, caixas = {}, []
    try:
        linhas = Path(caminho).read_text(encoding="utf-8").splitlines()
    except OSError:
        return caixas
    for ln in linhas:
        if ln.startswith("Style:"):
            c = ln[6:].split(",")
            try:
                tam_estilo[c[0].strip()] = float(c[2])
            except (IndexError, ValueError):
                pass
        if not ln.startswith("Dialogue:"):
            continue
        c = ln.split(",", 9)
        if len(c) < 10:
            continue
        try:
            a, b = seg(c[1]), seg(c[2])
        except ValueError:
            continue
        if b <= t0 or a >= t1:
            continue
        txt = c[9]
        m = re.search(r"\\pos\(([-\d.]+),([-\d.]+)\)", txt)
        if not m:
            continue
        x, y = float(m.group(1)), float(m.group(2))
        an = re.search(r"\\an(\d)", txt)
        an = int(an.group(1)) if an else 5
        if "\\p1" in txt:
            nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"\{[^}]*\}", "", txt))]
            bw, bh = (max(nums[0::2]), max(nums[1::2])) if len(nums) >= 2 else (0, 0)
        else:
            fs = re.search(r"\\fs(\d+(?:\.\d+)?)", txt)
            fs = float(fs.group(1)) if fs else tam_estilo.get(c[3].strip(), 60.0)
            limpo = re.sub(r"\{[^}]*\}", "", txt).replace("\\N", "\n")
            linhas_t = limpo.split("\n") or [limpo]
            bw = 0.62 * fs * max(len(l) for l in linhas_t) + 20
            bh = 1.3 * fs * len(linhas_t)
        col = (an - 1) % 3          # 0 esquerda, 1 centro, 2 direita
        lin = (an - 1) // 3         # 0 embaixo, 1 meio, 2 em cima
        x0 = x - (0 if col == 0 else bw / 2 if col == 1 else bw)
        y0 = y - (bh if lin == 0 else bh / 2 if lin == 1 else 0)
        caixas.append((x0, x0 + bw, y0, y0 + bh))
    return caixas


def _lugar_meme(ass: Path, t: float, dur: float, zonas_rosto: list, ow: int, oh: int, W: int, H: int):
    """(centro_x, centro_y, largura, altura) em pixels do vídeo para a miniatura do meme: 48% (ou 40%) da largura,
    no terço de cima ou no meio, sem cobrir rosto (testa-boca), legenda, selo, pop-up nem comentário que estejam na
    tela no tempo dele. None = nenhum lugar livre."""
    sx, sy = ow / W, oh / H
    caixas = [(x0 * sx, x1 * sx, y0 * sy, y1 * sy) for x0, x1, y0, y1 in _caixas_ass(ass, t - 0.1, t + dur + 0.1, W, H)]
    obst = caixas + [tuple(z) for z in zonas_rosto]
    topo = oh * 240 / 1920
    for larg in (MEME_LARG, 0.40):
        lw = int(ow * larg) // 2 * 2
        lh = int(lw * 0.62) // 2 * 2           # clipe 16:9 com borda; imagem quadrada cabe dentro (decrease)
        for fy in (0.22, 0.30, 0.38, 0.50):
            cy = max(oh * fy, topo + lh / 2 + 8)
            for fx in (0.5, 0.30, 0.70):
                cx = min(max(ow * fx, lw / 2 + 12), ow - lw / 2 - 12)
                x0, x1, y0, y1 = cx - lw / 2, cx + lw / 2, cy - lh / 2, cy + lh / 2
                if not any(x0 < bx1 + 8 and bx0 - 8 < x1 and y0 < by1 + 8 and by0 - 8 < y1
                           for bx0, bx1, by0, by1 in obst):
                    return int(cx), int(cy), lw, lh
    return None


def _comentario_auto(corte: dict, trechos: list, transcricoes: dict, energias: dict, usados: set,
                     evitar: list | None = None, motorista: bool = True) -> dict | None:
    """Comentário do narrador sem IA: o gatilho mais claro (dinheiro, km, choque...) vira um molde curto ainda não
    usado no lote. evitar: [(video, tempo)] (o meme): nada a menos de 4 s. {video, tempo, texto, molde} (tempo de
    origem) ou None."""
    evitar = evitar or []
    melhor = None
    ordem = {"dinheiro": 0, "km": 1, "choque": 2, "fail": 2, "vergonha": 2, "raiva": 2, "vitoria": 2, "risada": 3}
    for k, t in enumerate(trechos):
        if t.get("_cold"):
            continue
        vid = t["video"]
        a, b = float(t["inicio"]), float(t["fim"])
        ws = [w for w in transcricoes.get(vid, {}).get("palavras", []) if a <= float(w[0]) < b]
        if len(ws) < 3:
            continue
        reac = []
        try:
            if vid in energias:
                reac = [(r0, r1) for r0, r1 in pausas.reacoes(transcricoes[vid].get("palavras", []), energias[vid])
                        if a <= r0 < b]
        except Exception:  # noqa: BLE001
            reac = []
        primeiro = k == next((j for j, x in enumerate(trechos) if not x.get("_cold")), 0)
        for tg, tipo in efeitos.gatilhos_comentario(ws, reac, motorista):
            if tg - a < (6.5 if primeiro else 2.0):      # no primeiro trecho, só depois do gancho
                continue
            if any(v == vid and abs(tg - te_) < 4.0 for v, te_ in evitar):
                continue
            molde = efeitos.escolher_molde(tipo, str(corte.get("id", "")), usados)
            if molde:
                chave = (ordem.get(tipo, 9), k, tg)
                if melhor is None or chave < melhor[0]:
                    melhor = (chave, {"video": vid, "tempo": tg + 0.25, "texto": molde, "molde": molde})
    return melhor[1] if melhor else None


def _dur_midia(caminho: str) -> float:
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of",
                         "default=nw=1:nk=1", str(caminho)], timeout=30)
        v = float(r.stdout.decode().strip() or 0)
        return v if math.isfinite(v) else 0.0
    except Exception:  # noqa: BLE001
        return 0.0


def _tem_audio(caminho: str) -> bool:
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                         "-of", "csv=p=0", str(caminho)], timeout=30)
        return bool(r.stdout.strip())
    except Exception:  # noqa: BLE001
        return False


# ---------- cold open ----------
def _cold_open(corte: dict, trechos: list, transcricoes: dict, videos: dict, cfg: dict, max_pausa: float):
    """Trecho de 1,2 a 3 s (frase completa) do campo "abrir_com" ({video, inicio, fim, ...} da seleção, ou o antigo
    {video, ini, fim}) que abre o vídeo antes da história, ou None. Liga com "abrir_com_ligado" OU "cold_open"
    (a tela grava os dois iguais); sem nenhum dos dois no corte, vale aparencia.memes.abertura_forte (padrão
    desligado). Não vale se for a última frase do corte, se já estiver no começo da história (a legenda repetiria
    logo em seguida) ou se o corte longo passaria de 90 s."""
    ab = corte.get("abrir_com")
    # Quem decide: 1) a revisão (a tela grava "cold_open" e "abrir_com_ligado" iguais, como booleanos); 2) sem
    # decisão da tela, "abrir_com_ligado": true da seleção liga; 3) senão, o padrão de Configurações
    # (aparencia.memes.abertura_forte). A seleção grava abrir_com_ligado: false e cold_open: null por padrão: isso
    # NÃO é uma decisão da pessoa, então a configuração ligada vale.
    try:
        padrao = config._booleano(config.aparencia(cfg)["memes"].get("abertura_forte"), False)
    except Exception:  # noqa: BLE001
        padrao = False
    if isinstance(corte.get("cold_open"), bool):
        ligado = corte["cold_open"] or corte.get("abrir_com_ligado") is True
    else:
        ligado = corte.get("abrir_com_ligado") is True or padrao
    if not ligado or not isinstance(ab, dict) or not cfg.get("cold_open", True):
        return None
    try:
        vid = ab.get("video") or (trechos[0]["video"] if trechos else None)
        a = float(ab.get("inicio") if ab.get("inicio") is not None else ab.get("ini"))
        b = float(ab.get("fim"))
    except (TypeError, ValueError):
        return None
    if vid not in videos or not (math.isfinite(a) and math.isfinite(b)) or b <= a:
        return None
    ws = sorted(((float(w[0]), float(w[1])) for w in transcricoes.get(vid, {}).get("palavras", [])), key=lambda w: w[0])
    # frase completa: começa no início da palavra em curso e termina no fim da palavra em curso
    # (palavra que só encosta na ponta — o Whisper sobrepõe palavras vizinhas — não conta)
    a = min((w0 for w0, w1 in ws if w0 <= a < w1 and (w0 + w1) / 2 >= a - 0.05), default=a)
    b = max((min(w1, w0 + 1.2) for w0, w1 in ws if w0 < b <= w1 + 0.05 and (w0 + w1) / 2 <= b + 0.05), default=b)
    a, b = max(a - 0.05, 0.0), b + 0.12
    if b - a > 3.0:
        b = a + 3.0
        dentro = [w1 for w0, w1 in ws if a <= w0 and w1 <= b]           # termina na última palavra inteira
        if dentro:
            b = max(dentro) + 0.08
    if b - a < 1.2:
        return None
    for t in trechos:                    # já está no começo da história (ou se sobrepõe a ele): repetiria a legenda
        if t["video"] == vid and float(t["inicio"]) - 1.0 <= a <= float(t["inicio"]) + 3.0:
            return None
    ult = trechos[-1]                    # nunca a última frase do corte (o desfecho)
    fala_ult = [w for w in ws if ult["video"] == vid and float(ult["inicio"]) <= w[0] < float(ult["fim"])]
    if fala_ult and ult["video"] == vid:
        ultimas = fala_ult[-8:]
        if any(a - 0.1 <= w0 < b for w0, _ in ultimas):
            return None
    if corte.get("longo"):
        try:
            est = pausas.duracao_sem_pausas(trechos, videos, transcricoes, max_pausa, rapido=True)
            if est + (b - a) > 90.0:
                return None
        except Exception:  # noqa: BLE001
            pass
    return {"video": vid, "inicio": round(a, 3), "fim": round(b, 3), "_cold": True, "_n": 0}


# ---------- volume final ----------
def _medir_loudness(arquivo: str, limite: float | None = None) -> tuple:
    """(integrado LUFS, pico real dBTP) pelo ebur128, ou (None, None). limite: tempo máximo (s)."""
    if limite is None:
        limite = 120.0 + 2.0 * midia.info_duracao(arquivo)
    try:
        r = midia.rodar([midia.FFMPEG, "-hide_banner", "-nostats", "-i", arquivo, "-vn", "-af",
                         "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], timeout=limite)
        txt = r.stderr.decode("utf-8", "replace")
        i = re.findall(r"I:\s+(-?[\d.]+) LUFS", txt)
        tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", txt)
        val_i = float(i[-1]) if i else None
        val_tp = float(tp[-1]) if tp and tp[-1] != "-inf" else None
        return val_i, val_tp
    except Exception:  # noqa: BLE001
        return None, None


def _passada_audio(arquivo: Path, filtro: str, limite: float | None, sufixo: str) -> tuple:
    """Refaz só o áudio do vídeo pronto (o vídeo é copiado) com `filtro`. Devolve (arquivo_novo, lufs, pico)."""
    novo = arquivo.with_name(arquivo.stem + sufixo + arquivo.suffix)
    midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-i", str(arquivo), "-map", "0:v", "-map", "0:a",
                 "-c:v", "copy", "-af", filtro, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                 "-movflags", "+faststart", str(novo)], timeout=limite or 600)
    i2, tp2 = _medir_loudness(str(novo), limite)
    return novo, i2, tp2


def _ajustar_loudness(arquivo: Path, pasta: Path, fade_fim: float | None, dur: float | None = None) -> dict:
    """Confere o volume do vídeo pronto (-14 LUFS ±0,4 e pico real até -1,5 dBTP) e corrige só o áudio (o vídeo é
    copiado): fora da faixa de volume ou de pico, ganho + limitador de pico real (a 192 kHz) numa passada, refeita
    até 5x (ajustando o ganho e o teto do limitador); fica a melhor (o original se nenhuma for melhor). Devolve {"lufs", "pico", "corrigido"}."""
    limite = 120.0 + 2.0 * max(float(dur or 0.0), 0.0) if dur else None   # edição de 15 min: ~32 min, não 10
    i, tp = _medir_loudness(str(arquivo), limite)
    res = {"lufs": i, "pico": tp, "corrigido": False}
    if i is None or i < -50:             # sem áudio de verdade (vídeo mudo): nada a fazer
        return res
    fade = ""
    if fade_fim:
        fd = min(FADE_FINAL, max(fade_fim / 4, 0.05))
        fade = f",afade=t=out:st={max(fade_fim - fd, 0):.3f}:d={fd:.3f}"
    try:
        if abs(i - LUFS_ALVO) > LUFS_TOL or (tp is not None and tp > PICO_MAX):
            # crítico 1.6.1: o loudnorm linear não sobe o volume quando o pico já está alto (ficava -15 LUFS e
            # -1,1 dBTP). Agora é ganho + limitador de pico real (a 192 kHz, em -2,2 dBFS: o AAC cria ~0,5 dB entre
            # as amostras) numa passada só, a partir do original; se o limitador comer volume, ajusta e refaz (até 5x).
            lim_db = PICO_MAX - 0.7
            ganho, melhor = LUFS_ALVO - i, None
            for _ in range(5):
                lim = 10 ** (lim_db / 20)
                novo, i2, tp2 = _passada_audio(arquivo, f"volume={ganho:.2f}dB,aresample=192000,alimiter="
                                                        f"limit={lim:.4f}:attack=1:release=60:level=disabled,"
                                                        f"aresample=48000{fade}", limite, f"_lufs{_}")
                if i2 is None or tp2 is None:
                    novo.unlink(missing_ok=True)
                    break
                nota = abs(i2 - LUFS_ALVO) + max(tp2 - PICO_MAX, 0.0) * 4
                if melhor is None or nota < melhor[0]:
                    if melhor is not None:
                        melhor[1].unlink(missing_ok=True)
                    melhor = (nota, novo, i2, tp2)
                else:
                    novo.unlink(missing_ok=True)
                if abs(i2 - LUFS_ALVO) <= LUFS_TOL and tp2 <= PICO_MAX:
                    break
                ganho = min(ganho + LUFS_ALVO - i2, LUFS_ALVO - i + 12.0)
                if tp2 > PICO_MAX:          # o AAC passou do pico: o limitador desce o que passou (+0,1 dB)
                    lim_db = max(lim_db - (tp2 - PICO_MAX) - 0.1, -6.0)
            antes = abs(i - LUFS_ALVO) + max((tp if tp is not None else PICO_MAX) - PICO_MAX, 0.0) * 4
            if melhor is not None and melhor[0] < antes:
                arquivo.unlink(missing_ok=True)
                melhor[1].replace(arquivo)
                res.update(lufs=melhor[2], pico=melhor[3], corrigido=True)
            elif melhor is not None:
                melhor[1].unlink(missing_ok=True)
    except Exception as e:  # noqa: BLE001  (a correção é um extra: o vídeo já está pronto)
        _aviso(f"Correção de volume não aplicada: {str(e)[-160:]}")
    return res


def _aviso(msg: str) -> None:
    """Registro visível (app.log via stdout do processo e logging), nunca calado."""
    try:
        print(f"[render] {msg}", flush=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        import logging
        logging.getLogger("cortes").warning("%s", msg)
    except Exception:  # noqa: BLE001
        pass


def _linha_relatorio(rel: dict) -> str:
    """Linha simples para a tela: "Feito com a placa de vídeo (AMD) · 4 min" ou "Feito no processador (...)"."""
    seg = float(rel.get("segundos") or 0)
    dur = f"{seg / 60:.0f} min" if seg >= 90 else f"{seg:.0f} s"
    enc = rel.get("encoder", "")
    marca = {"h264_amf": "AMD", "h264_nvenc": "NVIDIA", "h264_qsv": "Intel"}.get(enc)
    if rel.get("previa"):
        return f"Prévia feita no processador · {dur}"
    if rel.get("seguro"):
        if rel.get("projeto"):        # Destaq Cut: memes, imagens e textos que a pessoa pôs ficam
            return f"Feito no modo seguro (só no processador, com tudo o que você colocou) · {dur}"
        return f"Feito no modo seguro (processador, sem memes, emojis e efeitos de imagem) · {dur}"
    if marca and not rel.get("queda"):
        return f"Feito com a placa de vídeo ({marca}) · {dur}"
    if rel.get("queda"):
        return f"Feito no processador (a placa falhou: {rel['queda']}) · {dur}"
    return f"Feito no processador · {dur}"


class _Refazer(Exception):
    """O corte precisa ser refeito sem algum extra (meme descartado depois de a pausa dele entrar no vídeo; entrada
    opcional estragada: meme, emoji, música, efeito sonoro, imagem da tela final)."""

    def __init__(self, motivo: str, corte: dict, cfg: dict, rotulo: str = "sem efeitos", caminho: str | None = None):
        super().__init__(motivo)
        self.motivo, self.corte, self.cfg = motivo, corte, cfg
        self.rotulo = rotulo          # vai para a linha do relatório: "(refeito sem o meme)"
        self.caminho = caminho        # a entrada que o FFmpeg não abriu (None = não identificada)


def _refinar_refazer(r: "_Refazer", meme: dict | None, musica: str | None) -> "_Refazer":
    """Tira só o que quebrou: o meme, o emoji, a música, o efeito sonoro ou a imagem da tela final. Sem saber qual
    entrada foi, todos os extras (SEM_EXTRAS_*)."""
    if not r.caminho:
        return r
    cam = Path(r.caminho)

    def mesmo(x):
        try:
            return x is not None and (cam == Path(x) or cam.resolve() == Path(x).resolve())
        except OSError:
            return False

    def dentro(pasta):
        try:
            return cam.resolve().is_relative_to(Path(pasta).resolve())
        except (OSError, ValueError):
            return False
    nome = cam.name
    if meme and mesmo(meme.get("caminho")):
        return _Refazer(f"O meme \"{meme.get('nome') or meme.get('id')}\" não abriu ({nome}); refazendo o corte sem "
                        f"ele (o resto fica).", {"memes_auto": False}, {}, "sem o meme", r.caminho)
    if dentro(config.EMOJIS):
        return _Refazer(f"Um emoji não abriu ({nome}); refazendo o corte sem emojis.", {"sem_emojis": True}, {},
                        "sem os emojis", r.caminho)
    if musica and mesmo(musica):
        return _Refazer(f"A música não abriu ({nome}); refazendo o corte sem música.", {},
                        {"musica_cortes": False, "musica_edicao": False}, "sem a música", r.caminho)
    if dentro(config.SFX):
        return _Refazer(f"Um efeito sonoro não abriu ({nome}); refazendo o corte sem efeitos sonoros.", {},
                        {"sfx_cortes": False, "sfx_edicao": False}, "sem os efeitos sonoros", r.caminho)
    if dentro(config.DADOS / "efeitos_prontos") or nome.startswith("efeito_som_"):
        return _Refazer(f"Um efeito pronto não abriu ({nome}); refazendo o corte sem os efeitos prontos.",
                        {"_sem_prontos": True}, {}, "sem os efeitos prontos", r.caminho)
    if dentro(config.MARCA) and nome == "logo.png":
        return _Refazer(f"A logo não abriu ({nome}); refazendo o corte sem ela.", {"sem_logo": True}, {},
                        "sem a logo", r.caminho)
    if dentro(config.MARCA) or "tela" in nome.lower():
        return _Refazer(f"A imagem da tela final não abriu ({nome}); refazendo o corte sem ela.", {},
                        {"usar_tela_final": False}, "sem a tela final", r.caminho)
    return r


# amostras de rosto reaproveitadas entre as passadas de um mesmo corte (refazer sem um extra não lê o vídeo de novo)
_CACHE_AMOSTRAS: dict | None = None


def _amostrar(src: str, a: float, b: float, inf):
    chave = (str(src), round(float(a), 3), round(float(b), 3))
    if _CACHE_AMOSTRAS is not None and chave in _CACHE_AMOSTRAS:
        return _CACHE_AMOSTRAS[chave]
    am = rostos.amostrar(src, a, b, inf)
    if _CACHE_AMOSTRAS is not None:
        _CACHE_AMOSTRAS[chave] = am
    return am


SEM_EXTRAS_CORTE = {"memes_auto": False, "sem_emojis": True, "_sem_prontos": True, "sem_logo": True}
SEM_EXTRAS_CFG = {"sfx_cortes": False, "sfx_edicao": False, "musica_cortes": False, "musica_edicao": False,
                  "usar_tela_final": False}
# 1.6.3: o modo seguro tira só as camadas de IMAGEM (meme, emoji, efeitos prontos, logo, tela final). Som é leve:
# música, efeitos sonoros e o bipe do palavrão continuam; desfoque de placas, de passageiros e legenda também.
SEGURO_CORTE = SEM_EXTRAS_CORTE
SEGURO_CFG = {"usar_tela_final": False}


def renderizar_corte(corte: dict, videos: dict, transcricoes: dict, cfg: dict,
                     pasta_trabalho: Path, saida: Path, progresso=None, previa: bool = False) -> float:
    """Renderiza o corte (ver _renderizar_corte). Se um extra opcional quebrar (meme estragado, emoji/música/efeito
    que o FFmpeg não abre) ou o meme for descartado depois de a pausa dele entrar no vídeo, refaz o corte sem esses
    extras (no máximo 2 vezes), com aviso no log e no relatório, em vez de perder o corte inteiro."""
    global _CACHE_AMOSTRAS
    c_uso, cfg_uso, avisos, rotulos = corte, cfg, [], []
    if cfg.get("render_seguro") and not previa:
        # 1.6.3 (A2) modo seguro: tudo no processador, blocos menores e sem as camadas de imagem (meme, emoji,
        # efeitos prontos, logo, tela final). Música, efeitos sonoros, bipe, legenda e desfoque de placas e de
        # passageiros continuam.
        c_uso = dict(corte, **SEGURO_CORTE)
        cfg_uso = dict(cfg, **SEGURO_CFG, encoder="libx264")
    if corte.get("manter_tudo"):        # Destaq Cut: nada automático, no vídeo final, na prévia e na janela
        c_uso = dict(c_uso, **MANTER_CORTE, _plano_versao=2)
        cfg_uso = dict(cfg_uso, **MANTER_CFG)
    _travas_do_item(cfg_uso)
    t0 = time.monotonic()
    _CACHE_AMOSTRAS = {}
    try:
        for _ in range(4):
            try:
                dur = _renderizar_corte(c_uso, videos, transcricoes, cfg_uso, pasta_trabalho, saida, progresso, previa)
                break
            except _Refazer as r:
                _aviso(r.motivo)
                avisos.append(r.motivo)
                rotulos.append(r.rotulo)
                c_uso = dict(c_uso, **r.corte)
                cfg_uso = dict(cfg_uso, **r.cfg)
        else:
            raise RuntimeError("Não deu para montar o corte nem sem os extras (meme, emoji, música, efeitos).")
    finally:
        _CACHE_AMOSTRAS = None
    if c_uso is not corte:      # os resultados voltam para o corte original (a pipeline lê dele)
        for k in ("arquivo_gerado", "modos_usados", "inicios_trechos", "efeitos_usados", "relatorio_render"):
            if k in c_uso:
                corte[k] = c_uso[k]
        if corte.get("manter_tudo") and "placas_borradas" in c_uso:
            corte["placas_borradas"] = c_uso["placas_borradas"]
        rel = corte.get("relatorio_render")
        if isinstance(rel, dict):
            rel["avisos"] = list(rel.get("avisos") or []) + avisos
            rel["refeito"] = list(dict.fromkeys(rotulos))
            rel["segundos"] = round(time.monotonic() - t0, 1)      # as passadas descartadas contam
            rel["linha"] = _linha_relatorio(rel) + (f" (refeito {', '.join(rel['refeito'])})" if rotulos else "")
    return dur


def _renderizar_corte(corte: dict, videos: dict, transcricoes: dict, cfg: dict,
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

    seguro = bool(cfg.get("render_seguro")) and not previa
    por_bloco = TRECHOS_POR_BLOCO_SEGURO if seguro else TRECHOS_POR_BLOCO
    t_comeco = time.monotonic()
    editor_render.novo_render()      # avisos do editor desta tentativa (vão para o relatório do vídeo)
    # a fala no relógio do arquivo (só muda em arquivo cujo som começa depois): senão o bipe cai antes do palavrão
    transcricoes = {v: destaq_base.falas_no_relogio(videos[v], x) if v in videos and Path(videos[v]).is_file() else x
                    for v, x in transcricoes.items()}
    if corte.get("manter_tudo"):
        editor_render.avisar_desfoque_estragado(corte)
        editor_render.avisar_bipe_estragado(corte)
    if _plano_v2(corte):             # corte à mão / trechos mexidos: o bipe de palavrão do canal vale igual
        editor_render.garantir_palavroes(corte, transcricoes, cfg)
    etapas = {}                      # tempo de cada etapa (s): vai para o relatório do render
    # _oi: índice do trecho no plano (os selos da seleção se posicionam por ele)
    trechos = [dict(t, _oi=k) for k, t in enumerate(corte.get("trechos", []))
               if t.get("video") in videos and float(t["fim"]) > float(t["inicio"])]
    manter = bool(corte.get("manter_tudo"))
    if not manter:
        trechos = _sem_sobreposicao(trechos)
    if not trechos:
        raise RuntimeError("Este corte não tem trechos válidos.")
    pasta_trabalho.mkdir(parents=True, exist_ok=True)
    fontes_local = pasta_trabalho / "fontes"
    if not fontes_local.exists():
        shutil.copytree(config.FONTES, fontes_local)

    ap = config.aparencia(cfg)
    ap = legenda_projeto.aparencia(ap, corte)
    if manter:
        ap = config.mesclar(ap, MANTER_APARENCIA)
    formato = corte.get("formato", "vertical")
    W, H = TAMANHOS[formato]
    edicao = _eh_edicao(corte)
    max_pausa = float(cfg.get("pausa_max_cortes" if formato == "vertical" else "pausa_max_edicao", 0.7))
    # cold open: o trecho forte (2-3 s) abre o vídeo e um chicote leva ao começo da história
    cold = None
    if formato == "vertical" and not edicao:
        try:
            cold = _cold_open(corte, trechos, transcricoes, videos, cfg, max_pausa)
        except Exception as e:  # noqa: BLE001  (extra: sem ele, o corte sai como sempre)
            _aviso(f"Cold open ignorado: {e}")
            cold = None
        if cold:
            trechos.insert(0, cold)
    infos = {vid: midia.info(videos[vid]) for vid in {t["video"] for t in trechos}}
    if manter:
        destaq_base.garantir_partes(corte, videos, trechos, cfg)
    for vid, inf_v in infos.items():
        if inf_v.hdr and not midia.tem_zscale():
            _aviso(f"Vídeo em HDR ({inf_v.hdr}) e o FFmpeg sem zscale: convertendo com o colorspace (aproximado).")
    qual = corte.get("qualidade")
    # 1440p só quando o original tem resolução para isso (GoPro 2.7K/4K, celular 4K); senão sai em 1080p
    menor_lado = min((min(i.largura, i.altura) for i in infos.values()), default=0)   # todos precisam aguentar
    fator = 1 / 2 if previa else (2 / 3 if qual == "720p" else 4 / 3 if qual == "1440p" and menor_lado >= 1440 else 1.0)
    ow, oh = int(W * fator) // 2 * 2, int(H * fator) // 2 * 2
    fps_cfg = str(cfg.get("fps_saida", "auto"))
    fps = int(fps_cfg) if fps_cfg.isdigit() else (60 if infos[trechos[0]["video"]].fps >= 50 else 30)
    if previa:
        fps = min(fps, 30)
    trechos_projeto = trechos            # Destaq Cut: antes de dividir nas trocas de câmera (a legenda usa estes)
    if manter:
        trechos = _trechos_manter(corte, trechos, videos, transcricoes, infos, fps)
        if not trechos:
            raise RuntimeError("Tudo foi cortado: não sobrou nada para montar.")
    tirar = corte.get("tirar_pausas", cfg.get("tirar_pausas", True))
    zoom = bool(ap["memes"].get("zoom", True)) and tirar
    memes = ap["memes"]
    usar_enfase = bool(memes.get("zoom_enfase", True))
    amp_enfase, espaco_enfase = (0.08, 20.0) if edicao else (0.10, 5.0)
    # punch-in pela voz (cortes): 1,12 com fonte de alta resolução; 1,10 se a fonte for 1080p
    usar_punch = usar_enfase and not edicao and bool(memes.get("punch_in", True))
    amp_punch = PUNCH_AMP if menor_lado >= 1440 else PUNCH_AMP_1080
    if usar_punch:
        espaco_enfase = PUNCH_ESPACO
    usar_popup = bool(memes.get("popup_dinheiro", True))
    usar_sfx = bool(cfg.get("sfx_edicao" if edicao else "sfx_cortes", not edicao))
    usar_musica = bool(cfg.get("musica_edicao" if edicao else "musica_cortes", False))
    # 1.5 "Cortar no ritmo" (desligado por padrão): batidas da música no tempo do vídeo final (ver ritmo.py)
    semente_musica = f"{corte.get('id', '')}|{corte.get('titulo_gancho', '')}|{corte.get('titulo', '')}"
    grade_ritmo = None
    # editor 1.6: velocidade/replay mudam o tempo DEPOIS da montagem: a música entra depois deles (senão ficaria
    # lenta ou repetida) e as cenas não dá para casar com a batida
    tempo_editor = editor_render.tem_efeito_de_tempo(corte)
    if usar_musica and cfg.get("musica_ritmo") and tempo_editor:
        editor_render.avisar("“Cortar no ritmo” ficou desligado neste corte: a velocidade e o replay do editor mudam o "
                             "tempo das cenas.")
    if usar_musica and cfg.get("musica_ritmo") and not tempo_editor:
        try:
            grade_ritmo = ritmo.grade_do_render(cfg, efeitos.escolher_musica(cfg, semente_musica),
                                                sum(float(t["fim"]) - float(t["inicio"]) for t in trechos) + 15)
        except Exception as e:  # noqa: BLE001  (sem a batida, o corte sai como sempre)
            _aviso(f"Cortar no ritmo ignorado: {e}")
    cand_enfase = []   # (tempo_final, peso, índice em info_trechos, tempo relativo ao trecho)
    reac_final = []    # risadas/reações detectadas, no tempo do vídeo final (emoji só nelas)

    info_trechos, palavras, inicios, modos_usados, energias = [], [], [], [], {}
    outras_final, outras_por_video = [], {}      # frases de outra voz (passageira): legenda em outra cor
    ocultar = cfg.get("ocultar_dados_pessoais", True)
    if _plano_v2(corte):           # plano novo: só o campo "ocultar" (o que a pessoa liberou fica liberado)
        ocultar = False
    sensiveis = {vid: privacidade.trechos_sensiveis(transcricoes.get(vid, {}).get("palavras", [])) if ocultar else []
                 for vid in {t["video"] for t in trechos}}
    mudos = []   # trechos do vídeo final com dado pessoal na fala (ficam sem som)
    # campo "ocultar" do corte (1.4): baixa_confianca -> a palavra não aparece; endereco/nome -> ••• e bipe/silêncio
    itens_ocultar = _itens_ocultar(corte)
    plano_v2 = _plano_v2(corte)
    liberados_corte = corte.get("ocultar_liberado") if isinstance(corte.get("ocultar_liberado"), list) else []
    duvidosas = []   # faixas (tempo final) de palavras de baixa confiança
    bipes = []       # faixas (tempo final) com bipe por cima (endereço/nome)
    som_ocultar = str(cfg.get("ocultar_som", "bipe")).lower()
    som_ocultar = som_ocultar if som_ocultar in ("bipe", "silencio") else "bipe"

    # memes automáticos e comentário sem IA (1.4): ligados por corte ("memes_auto"), padrão da config
    vertical_corte = formato == "vertical" and not edicao
    memes_auto = config._booleano(corte.get("memes_auto"), bool(memes.get("auto", False))) and vertical_corte
    plano_meme, meme = None, None
    auto_lote = _ler_auto(pasta_trabalho) if vertical_corte else {}
    # (dois renders do mesmo lote ao mesmo tempo podem escolher o mesmo meme/molde: o registro do lote só é gravado
    #  no fim de cada render. Aceitável: o pipeline renderiza um corte por vez.)
    comentarios_auto = (config._booleano(corte.get("comentarios_auto"), bool(memes.get("comentarios_auto", False)))
                        and vertical_corte and not (corte.get("comentarios") or []))
    coment_auto = None
    if memes_auto:
        try:
            # conflitos decididos ANTES de a pausa do meme voltar ao vídeo (senão, meme descartado = ~1 s vazio)
            estima = _EstimaFinal(trechos, videos, transcricoes, energias, infos, bool(tirar), max_pausa)
            tit_est = 6.0 if legendas.texto_tela(corte.get("titulo_gancho", "")) else 0.0
            popups_orig = []
            if usar_popup:
                for t_ in trechos:
                    ws_ = [w for w in transcricoes.get(t_["video"], {}).get("palavras", [])
                           if float(t_["inicio"]) <= float(w[0]) < float(t_["fim"])]
                    popups_orig += [(t_["video"], tp) for tp, _ in efeitos.achar_dinheiro(ws_, espaco=15.0)]
                    if memes.get("popup_numeros", True):
                        popups_orig += [(t_["video"], tp) for tp, _, _ in efeitos.achar_numeros(
                            ws_, 15.0, __import__("cortes_app.canais", fromlist=["x"]).eh_motorista(
                                cfg, cfg.get("canal") or corte.get("canal")))]
            coment_orig = []
            if memes.get("comentarios", True):
                for c_ in corte.get("comentarios") or []:      # o automático vem depois e desvia do meme
                    try:
                        coment_orig.append((c_.get("video"), float(c_.get("tempo"))))
                    except (TypeError, ValueError, AttributeError):
                        continue
            plano_meme = _planejar_meme(trechos, videos, transcricoes, energias, infos,
                                        bool(memes.get("popup_dinheiro", True)), estima, tit_est,
                                        popups_orig, coment_orig)
            if plano_meme:
                usados_m = {v for k, v in (auto_lote.get("memes") or {}).items() if k != str(corte.get("id"))}
                meme = _escolher_meme(plano_meme["tipo"], str(corte.get("id", "")), usados_m)
            if meme:
                tipo_m = meme.get("tipo") if meme.get("tipo") in MEME_DUR else "som"
                ruim = _meme_valido(meme["caminho"], tipo_m)      # estragado/truncado: o corte sai sem meme
                if ruim:
                    _aviso(f"Meme automático \"{meme.get('nome') or meme.get('id')}\" ignorado: arquivo com "
                           f"problema ({ruim}). O corte sai sem meme.")
                    meme = None
            if meme:
                dmin, dmax = MEME_DUR[tipo_m]
                dur_arq = _dur_midia(meme["caminho"]) if tipo_m != "imagem" else 0.0
                if plano_meme.get("congela"):          # imagem congelada: 0,8 a 1,2 s
                    dmin, dmax = max(dmin, 0.8), 1.2
                    dur_m = min(dmax, dur_arq if dur_arq > 0 else dmax)
                    dur_som = dur_m
                else:
                    # o SOM do meme cabe na pausa (nunca por cima da fala); a imagem pode durar o mínimo dela
                    # (0,8 s clipe / 1 s imagem), até 0,4 s além da pausa, sem cobrir rosto nem legenda
                    dur_som = min(dmax, plano_meme["gap"] - 0.1, dur_arq if dur_arq > 0 else dmax)
                    dur_m = dur_som if tipo_m == "som" else min(max(dur_som, dmin), plano_meme["gap"] + 0.4, dmax,
                                                                 dur_arq if dur_arq > 0 else dmax)
                if dur_m < dmin or dur_som < 0.5:
                    meme = None
                else:
                    meme.update(tipo=tipo_m, dur=round(dur_m, 3), dur_som=round(dur_som, 3))
                    if plano_meme.get("congela"):      # divide o trecho no gatilho: o 1º pedaço termina congelado
                        k = plano_meme["idx"]
                        tk = trechos[k]
                        trechos[k:k + 1] = [dict(tk, fim=plano_meme["g0"], _congela=meme["dur"], _fim_todo=tk["fim"]),
                                            dict(tk, inicio=plano_meme["g0"], _cont=True, _herda=True, _n=0)]
        except Exception as e:  # noqa: BLE001  (meme é extra: biblioteca ilegível não derruba o vídeo)
            _aviso(f"Meme automático ignorado: {e}")
            meme = None
        if not meme:
            plano_meme = None
    if comentarios_auto:            # depois do meme: o comentário automático nunca cai junto dele
        try:
            usados_c = {v for k, v in (auto_lote.get("comentarios") or {}).items() if k != str(corte.get("id"))}
            coment_auto = _comentario_auto(corte, trechos, transcricoes, energias, usados_c,
                                           [(plano_meme["video"], plano_meme["g0"])] if plano_meme else [],
                                           __import__("cortes_app.canais", fromlist=["x"]).eh_motorista(
                                               cfg, cfg.get("canal") or corte.get("canal")))
        except Exception as e:  # noqa: BLE001
            _aviso(f"Comentário automático ignorado: {e}")
            coment_auto = None
    meme_congela_t = None
    etapas["preparar"] = round(time.monotonic() - t_comeco, 1)
    t_etapa = time.monotonic()

    offset = 0.0
    base_recusada = {}               # destaq: vídeos em que o enquadramento gravado não serviu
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
        if i == len(trechos) - 1 and palavras_vid and not manter:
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
        # a próxima fala vem colada (o fim fica a menos de 0,35 s da última palavra): em vez de acabar "do nada",
        # a última imagem fica parada mais um pouco, em silêncio, até ~0,5 s depois da palavra (a próxima fala
        # nunca entra: o som do trecho acaba antes dela)
        respiro_extra = 0.0
        if i == len(trechos) - 1 and palavras_vid and not manter:
            ws_fim = [w for w in palavras_vid if a <= float(w[0]) < b]
            if ws_fim:
                folga_fim = b - pausas._fim_real(ws_fim[-1])
                if -0.05 <= folga_fim < RESPIRO_MIN:
                    respiro_extra = round(max(RESPIRO_ALVO - max(folga_fim, 0.0), 0.0), 3)
                    respiro_extra = respiro_extra if respiro_extra >= 0.05 else 0.0

        # 1) enquadramento
        modo_pedido = destaq_base.modo_do_video(corte, vid)
        modo = modo_pedido
        if formato == "horizontal":
            modo = "cinema"
        elif inf.vertical:
            modo = "vertical"
        if t.get("_amostras") is not None:          # plano já separado (troca de câmera dentro do trecho)
            amostras, modo = t["_amostras"], t["_modo"]
        elif t.get("_congela") and not manter and modo in ("auto", "rosto", "duplo") and i + 1 < len(trechos):
            # trecho dividido para o meme congelado: o layout é decidido no trecho INTEIRO (as duas partes são o
            # mesmo plano) e cada parte usa a sua fatia das amostras
            b_todo = min(float(t.get("_fim_todo") or b), inf.duracao or float("inf"))
            todas = _amostrar(src, a, b_todo, inf)
            modo, todas = _modo_do_plano(inf, todas, modo)
            amostras = _fatiar_amostras(todas, 0.0, d)
            seg = trechos[i + 1]
            seg["_amostras"], seg["_modo"] = _fatiar_amostras(todas, d, b_todo - a), modo
        else:
            # destaq: o enquadramento gravado na base (None = não há, ou não cobre este pedaço: analisa agora)
            planos_tr = destaq_base.planos_gravados(corte, vid, src, a, b, modo) if corte.get("base") or manter else None
            amostras = _amostrar(src, a, b, inf) if modo in ("auto", "rosto", "duplo") and not planos_tr else []
            if planos_tr:
                modo, amostras = planos_tr[0][2:]
            elif modo in ("auto", "rosto", "duplo") and amostras:
                try:
                    planos_tr = _planos_do_trecho(inf, amostras, d, modo)
                except Exception:  # noqa: BLE001  (sem a divisão, o trecho todo é um plano, como antes)
                    planos_tr = None
            if planos_tr and len(planos_tr) > 1:
                # um sub-trecho por plano: layout, recorte e altura da legenda decididos uma vez em cada
                subs = [dict(t, inicio=round(a + r0, 3), fim=round(a + r1, 3), _amostras=am, _modo=mp, _sub=True,
                             _cont=k > 0, _n=(t.get("_n", 1) if k == 0 else 0), _fixo=(r1 - r0) <= PLANO_CURTO_FIXO)
                        for k, (r0, r1, mp, am) in enumerate(planos_tr)] if not manter else \
                    _planos_manter(t, planos_tr, a, fps)
                trechos[i:i + 1] = subs
                t = trechos[i]
                a = float(t["inicio"]) if manter else a
                b = float(t["fim"])
                d = b - a
                fim_respiro = None              # o fim deste plano é uma troca de câmera, não o fim do corte
                respiro_extra = 0.0
                amostras, modo = t["_amostras"], t["_modo"]
            elif modo == "auto" or (modo in ("rosto", "duplo") and not amostras and not planos_tr):
                modo, amostras = _modo_do_plano(inf, amostras, modo)
        if getattr(amostras, "gravado", None):
            amostras = destaq_base.no_trecho(amostras.gravado, a, b)     # relógio e rostos deste pedaço
        if corte.get("base") and destaq_base.recusou(corte, vid, modo_pedido, bool(getattr(amostras, "gravado", None))
                                                     or formato == "horizontal" or inf.vertical):
            base_recusada[vid] = modo_pedido
        modos_usados.append(modo)
        # layout cinema escolhido pela pessoa: mostra quase a cena toda; escolhido pelo app (cena sem rosto ou
        # pedaços sem rosto dentro do recorte): imagem maior, para não sobrar fundo desfocado demais
        amp_cinema = AMP_CINEMA_MANUAL if destaq_base.cinema_da_pessoa(amostras, modo_pedido == "cinema") else AMP_CINEMA_AUTO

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
            elif fim_respiro is None and i == len(trechos) - 1 and ints:
                # sem respiro calculado (o trecho seguia 3 s ou mais depois da fala): o corte de pausas terminava
                # 0,15 s depois da última palavra e o vídeo "acabava do nada". Fica um respiro de 0,6 s.
                ws_fim = [w for w in palavras_vid if a <= float(w[0]) < b]
                if ws_fim:
                    fim_fala = pausas._fim_real(ws_fim[-1])
                    if fim_fala - 0.5 <= ints[-1][1] < fim_fala + 0.45:
                        ints[-1] = (ints[-1][0], min(b, max(ints[-1][1], fim_fala + 0.6)))
        # pausa de verdade para o meme automático: o silêncio que o corte de pausas tirou volta (nunca sobre fala)
        if plano_meme and plano_meme["video"] == vid and a <= plano_meme["g0"] < b and not plano_meme.get("usado"):
            g0 = plano_meme["g0"]
            g1 = min(g0 + meme["dur"] + 0.12, b)
            juntos = sorted(ints + [(max(g0 - 0.02, a), g1)])
            ints = []
            for x, y in juntos:
                if ints and x <= ints[-1][1] + 0.01:
                    ints[-1] = (ints[-1][0], max(ints[-1][1], y))
                else:
                    ints.append((x, y))
            plano_meme["usado"] = True
        # na grade de quadros: cada pedaço vira um número inteiro de quadros, então o tempo planejado (legenda,
        # emojis, pop-ups) é exatamente o do vídeo montado (sem isso, ~5 ms de desvio a cada emenda se acumulam)
        q = lambda v: round(v * fps) / fps   # noqa: E731
        rel = [(q(max(x - a, 0.0)), q(min(y - a, d))) for x, y in ints]
        rel = [(x, y) for x, y in rel if y - x > 0.04] or [(0.0, q(d))]
        if manter:                      # a conta de tempo do projeto, já com riscos e pausas (destaq/tempo.py)
            rel = [(q(x), q(y)) for x, y in t["_rel"]]

        # 2b) imagem preta (câmera ligando, tapada, virada): sem fala, sai como uma pausa; com fala, o som fica
        # e a imagem para no quadro bom mais próximo (nunca tela preta no meio do vídeo)
        lumas = getattr(amostras, "luma", None) if not manter else []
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
        if grade_ritmo and i + 1 < len(trechos) and not trechos[i + 1].get("_cont") and not t.get("_congela"):
            # troca de cena na batida (±120 ms): mexe só no silêncio do fim da cena, nunca na fala
            fala_fim = max((pausas._fim_real(w) - a for w in palavras_vid
                            if a <= float(w[0]) < a + rel[-1][1]), default=None)
            # pode alongar até 0,06 s antes da próxima palavra do original (nunca entra fala de fora da cena)
            prox = min((float(w[0]) for w in palavras_vid if float(w[0]) >= a + rel[-1][1] - 1e-3),
                       default=float(inf.duracao or b))
            limite_fim = max(min(prox - 0.06, float(inf.duracao or b)) - a, d)
            rel = ritmo.encaixar_fim_cena(rel, offset, limite_fim, grade_ritmo, fps, fala_fim)
            if rel[-1][1] > d:                  # alongou além do fim planejado: o trecho passa a ir até ali
                b = a + rel[-1][1]
                d = b - a
        d_final = sum(y - x for x, y in rel)

        # 3) desfoque de passageiros (gera uma cópia do trecho)
        src_uso, a_uso, inf_uso = src, a, inf
        if corte.get("desfocar") and not previa:
            prog(0.03 + 0.35 * (i + 0.5) / len(trechos), f"Desfocando rostos de outras pessoas (cena {i + 1})")
            tmp = pasta_trabalho / f"desfocado_{i}.mkv"
            rostos.desfocar_passageiros(src, a, b, inf, str(tmp), fps, larg_max=2560 if max(ow, oh) > 1920 else 1920)
            # a cópia desfocada pode ter outra resolução (4K vira 1080p): o enquadramento usa as medidas dela
            src_uso, a_uso, inf_uso = str(tmp), 0.0, midia.info(str(tmp))
            inf_uso.tem_audio = inf.tem_audio and inf_uso.tem_audio

        alt_rosto = _alt_rosto(amostras) if modo == "rosto" else None
        fixo = bool(t.get("_fixo"))
        cmd_a, cmd_b, y_a, y_b = _comandos_enquadramento(pasta_trabalho, i, modo, inf_uso, amostras, d, alt_rosto, fixo)
        pedacos = [(q(x), q(y), ab, seca) for x, y, ab, seca in _pedacos(rel, amostras if modo in ("rosto", "duplo") else [])]
        if manter:
            pedacos = _fechar_pedacos(pedacos, rel)
        pedacos = [p for p in pedacos if p[1] - p[0] > 0.02] or [(rel[0][0], rel[-1][1], False, True)]
        if modo in ("rosto", "duplo") and all(p[2] for p in pedacos):   # ninguém no trecho todo: cinema
            modo = modos_usados[-1] = "cinema"
            alt_rosto = None
            pedacos = [(x, y, False, seca) for x, y, _, seca in pedacos]
        pedacos = _congelar(pedacos, congelar)
        abs_ints = [(x + a, y + a) for x, y in rel]

        # 4) transição com a cena anterior (só dentro do mesmo bloco; entre blocos fica o corte seco)
        trans = None
        if info_trechos and len(info_trechos) % por_bloco != 0:
            ant = info_trechos[-1]
            primeira = next((r for r in (pausas.mapear(w[0], abs_ints) for w in palavras_vid
                                         if abs_ints[0][0] - 0.05 <= w[0] < abs_ints[-1][1]) if r is not None), None)
            ultima = max((w[1] for w in palavras if w[3] == ant["idx"]), default=None)
            tipo = _tipo_transicao(cfg, edicao, ant, t, vid, a, primeira, ultima, offset)
            if t.get("_cont"):
                tipo = None                  # outro plano do mesmo trecho: a troca de câmera já é o corte
            elif ant.get("cold"):
                tipo = "chicote"             # do cold open para o começo da história: chicote com whoosh
            elif tipo and tipo != "preto" and not edicao:
                # orçamento: no máximo 1 transição a cada 30 s nos cortes (4 chicotes em 71 s cansam); o resto, seco
                if any(offset - x["offset"] < TRANSICAO_ESPACO for x in info_trechos if x.get("trans")):
                    tipo = None
            if tipo and editor_render.transicao_do_usuario(corte, t):
                tipo = None                  # a pessoa escolheu a transição deste trecho no editor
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
                             "x_inicial": _x_inicial(pasta_trabalho / cmd_a) if modo == "rosto" else None,
                             "fixo": fixo, "cold": bool(t.get("_cold")), "cont": bool(t.get("_cont")),
                             "oi": t.get("_oi"), **({"fade_emenda": FADE_EMENDA_MANTER, "proj": corte["_proj"],
                                                         "id": t.get("id"), "copia": t.get("copia") or 0} if manter else {}),
                             "desloca": src_uso == src and any(destaq_base.atrasos(src)),
                             "frases": _inicios_de_frase(pedacos, palavras_vid, a) if palavras_vid else None,
                             "congela_fim": t.get("_congela") or (respiro_extra or None),
                             "tom_ambiente": _tom_ambiente(
                                 rel, d, db=energias.get(vid), a=a,
                                 fim_fala=_fim_fala_rel(palavras_vid, a, b)) if (t.get("_congela") or respiro_extra)
                             else None,
                             "herda": bool(t.get("_herda")),
                             "punch": amp_punch if usar_punch else None,
                             # editor 1.6: áreas borradas (na origem) e recorte da vista da GoPro
                             **editor_render.extras_trecho(corte, cfg, vid, src, inf, a, b, modo_pedido, formato,
                                                           modo == "cinema" or any(p[2] for p in pedacos),
                                                           pasta=pasta_trabalho,
                                                           **destaq_base.do_plano(amostras)),
                             **destaq_base.vista_do_plano(amostras)})
        inicios.append(round(offset, 2))

        # 5) palavras da legenda no tempo do vídeo final
        if manter and vid not in outras_por_video and legenda_projeto.vozes_gravadas(corte, vid) is not None:
            outras_por_video[vid] = legenda_projeto.vozes_gravadas(corte, vid)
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
        oc_vid = [(oa, ob, acao) for oa, ob, _mot, ov, acao in itens_ocultar if ov in (None, vid)]
        # palavrão (1.4.1): bipe no áudio, mas a legenda mostra a palavra mascarada (C*RALHO), não "•••"
        oc_palavrao = [(oa, ob) for oa, ob, mot, ov, acao in itens_ocultar
                       if ov in (None, vid) and mot == "palavrao" and acao == "bipar"]
        if not manter:                   # o projeto monta as palavras de uma vez só, depois do laço (legenda_projeto)
            # 1.6.2 (E1): frases que a pessoa reescreveu na aba "Legenda" (só a legenda; o áudio e os bipes ficam)
            legenda_projeto.palavras_do_trecho(
                palavras, duvidosas, outras_final,
                legendas.aplicar_trocas(palavras_vid, corte.get("legenda_trocas"), vid,
                                        curta=bool(corte.get("_render_curto")), cfg=cfg),
                video=vid, i=i, offset=offset, ints=abs_ints, itens_ocultar=itens_ocultar, cfg=cfg,
                continua=bool(t.get("_cont")), sensiveis=sensiveis.get(vid, []), plano_v2=plano_v2,
                liberados=liberados_corte, outras_vozes=outras_por_video.get(vid, []))
        faixas_som = [(sa, sb) for sa, sb, _ in sensiveis.get(vid, [])]
        for oa, ob, ac in oc_vid:
            if ac == "bipar" and (oa, ob) in oc_palavrao:
                # palavrão (1.4.1): só a própria palavra (o Whisper cola as palavras; esticar até as vizinhas comia
                # o "dia" e o "mano" de "que dia caralho mano")
                ws_in = [w for w in palavras_vid if oa <= (float(w[0]) + pausas._fim_real(w)) / 2 <= ob]
                if ws_in:
                    faixas_som.append((min(float(w[0]) for w in ws_in), max(pausas._fim_real(w) for w in ws_in)))
                else:          # 1.6.2: bipe posto à mão (aba "Legenda") sem palavra da transcrição ali: a faixa dele
                    faixas_som.append((oa, ob))
                continue
            if ac == "bipar":
                # o bipe cobre o campo (que já vem com ±250 ms) e 40 ms além de cada palavra dita dentro dele
                ws_in = [w for w in palavras_vid if w[0] < ob and pausas._fim_real(w) > oa]
                fa = min([oa] + [float(w[0]) - 0.04 for w in ws_in])
                fb = max([ob] + [pausas._fim_real(w) + 0.04 for w in ws_in])
                faixas_som.append((fa, fb))
        for sa, sb in faixas_som:
            fx = _mapear_faixa(sa, sb, abs_ints)
            if fx is not None and fx[1] > fx[0]:
                mudos.append((offset + fx[0], offset + fx[1]))
                if som_ocultar == "bipe":
                    bipes.append((offset + fx[0], offset + fx[1]))

        # 6) momentos para o zoom de ênfase: valores, "cê é louco", "caraca" e risadas
        reac = []
        if inf.tem_audio and not manter:      # só serve para enfeite automático (e lê o som do arquivo inteiro)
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
        # punch-in (cortes): só com rosto no recorte (nunca no cinema nem sem rosto); edição: o zoom suave de antes
        if usar_enfase and modo != "duplo" and (not usar_punch or modo in ("rosto", "vertical")) and not t.get("_cold"):
            ws_tr = [w for w in palavras_vid if a <= w[0] < b]
            cands = efeitos.gatilhos_texto(ws_tr)
            cands += [(r0 + 0.1, 2) for r0, _ in reac if a <= r0 < b]
            if usar_punch and inf.tem_audio:
                try:
                    cands += efeitos.picos_de_voz(ws_tr, energias.get(vid))
                except Exception:  # noqa: BLE001
                    pass
            for ts_, peso in cands:
                rr = pausas.mapear(ts_, abs_ints)
                if rr is not None:
                    cand_enfase.append((offset + rr, peso, len(info_trechos) - 1, ts_ - a))
        if t.get("_congela"):            # imagem congelada no fim (meme): o tempo dela entra no vídeo
            meme_congela_t = round(offset + d_final, 3)
            d_final += float(t["_congela"])
        elif respiro_extra:              # respiro final com a imagem parada (próxima fala colada)
            d_final += respiro_extra
        offset += d_final

    if not info_trechos:
        raise RuntimeError("Este corte não tem trechos válidos.")
    total = offset

    etapas["enquadramento"] = round(time.monotonic() - t_etapa, 1)
    desloc_cold = info_trechos[1]["offset"] if (len(info_trechos) > 1 and info_trechos[0].get("cold")) else 0.0
    # até quando o gancho fica na tela (o mesmo cálculo das legendas): nada de elemento novo por cima dele
    try:
        tit_ate = legendas.duracao_titulo(sorted((w[0], w[1], w[2], w[3]) for w in palavras)) \
            if legendas.texto_tela(corte.get("titulo_gancho", "")) else 0.0
    except Exception:  # noqa: BLE001
        tit_ate = 3.5

    # pop-up de dinheiro ("R$ 300!") no momento em que ele fala o valor, longe do rosto (no máximo 2 a cada 30 s)
    popups = []
    if usar_popup:
        visiveis = [w for w in palavras if "•" not in w[2]]
        _mot = _canal_de_motorista(cfg, corte)     # 1.7.2 (P7): rótulos de corrida só no tipo Motorista de app
        achados = [(tp, texto, *efeitos.rotulo_dinheiro(visiveis, tp, _mot), "dinheiro")
                   for tp, texto in efeitos.achar_dinheiro(visiveis, espaco=15.0)]
        if memes.get("popup_numeros", True):          # km, horas, corridas (longe dos pop-ups de dinheiro)
            achados += [(tp, texto, rot, False, "numero")
                        for tp, texto, rot in efeitos.achar_numeros(visiveis, 15.0, _mot)
                        if all(abs(tp - x[0]) >= 6 for x in achados)]
        from . import valores        # P2 (1.4.1): "Corrigir"/"Tirar" da revisão nos pop-ups de R$
        achados = valores.aplicar_render(achados, corte, info_trechos)
        postos = []
        for tp, texto, rotulo, ganho, tipo in sorted(achados, key=lambda x: (x[4] != "dinheiro", x[0])):
            if not efeitos.cabe_na_janela(postos, tp, 2):
                continue
            postos.append(tp)
            k = max((j for j, x in enumerate(info_trechos) if x["offset"] <= tp + 1e-6), default=0)
            popups.append({"t": tp, "texto": texto, "rotulo": rotulo, "ganho": ganho, "tipo": tipo,
                           "rostos": _rostos_popup(info_trechos[k], tp - info_trechos[k]["offset"], ow, oh)})
        popups.sort(key=lambda x: x["t"])
        if grade_ritmo:                  # "Cortar no ritmo": o pop-up entra na batida mais perto (±120 ms)
            popups = ritmo.encaixar_popups(popups, grade_ritmo)

    # comentários na tela: os do Claude ou, sem eles, o automático sem IA (moldes)
    comentarios = []
    if memes.get("comentarios", True):
        corte_c = corte
        if coment_auto:
            corte_c = dict(corte, comentarios=[coment_auto])
        try:
            comentarios = _comentarios_com_rostos(corte_c, info_trechos, inicios, total, popups, ow, oh, ap)
        except Exception:  # noqa: BLE001
            comentarios = []
        if coment_auto:                   # o automático nunca junto com o gancho
            comentarios = [c for c in comentarios if not (c[1] == coment_auto["texto"] and c[0] < tit_ate + 0.3)]
        # no máximo 1 comentário a cada 30 s (densidade)
        dens = []
        for c in comentarios:
            if efeitos.cabe_na_janela([x[0] for x in dens], c[0], 1):
                dens.append(c)
        comentarios = dens

    # meme automático: tempo final, conferido contra gancho, começo/fim e os outros elementos
    meme_t = None
    if meme and plano_meme:
        if plano_meme.get("congela"):
            meme_t = meme_congela_t
        else:
            for info in info_trechos:
                if info["video"] == plano_meme["video"] and info["orig_a"] <= plano_meme["g0"] < info["orig_b"]:
                    r = pausas.mapear(plano_meme["g0"] + 0.02, [(x + info["orig_a"], y + info["orig_a"])
                                                                 for x, y in info["ints"]])
                    if r is not None:
                        meme_t = round(info["offset"] + r, 3)
                    break
        dm = meme["dur"]
        motivo_meme = ""
        if meme_t is None:
            motivo_meme = "a pausa dele saiu do corte"
        elif meme_t < max(3.0, tit_ate + 0.1) or meme_t + dm > total - 2.0:
            motivo_meme = "caiu no gancho, nos 3 s iniciais ou nos 2 s finais"
        elif not Path(meme["caminho"]).is_file():          # apagado entre a escolha e o render
            motivo_meme = "o arquivo sumiu antes do render"
        if motivo_meme:
            if plano_meme.get("congela") or plano_meme.get("usado"):
                # a pausa (ou o congelamento) do meme já está no vídeo: sem ele seria ~1 s vazio. Refaz sem meme.
                raise _Refazer(f"Meme automático descartado ({motivo_meme}); refazendo o corte sem ele.",
                               {"memes_auto": False}, {}, "sem o meme")
            _aviso(f"Meme automático descartado ({motivo_meme}).")
            meme_t, meme = None, None
        else:
            # a pausa do meme já está no vídeo: ele fica; o que cairia junto (pop-up, comentário) sai
            popups = [p for p in popups if not (meme_t - 1.0 < p["t"] < meme_t + dm + 0.4)]
            comentarios = [c for c in comentarios if not (c[0] - 1.0 < meme_t + dm
                                                          and meme_t < c[0] + legendas.duracao_comentario(c[1]) + 0.4)]
    evitar_novos = [p["t"] for p in popups] + [c[0] for c in comentarios] + ([meme_t] if meme_t is not None else [])
    enfases_escolhidas = []

    # zoom de ênfase / punch-in: no máximo 1 a cada 6 s e 2 a cada 30 s (cortes), fora do gancho, longe das emendas
    # e a mais de 1 s de qualquer outro elemento novo (pop-up, comentário, meme)
    def _cabe_no_pedaco(k, rel_t):
        """O zoom cabe num pedaço com rosto (não aberto, sem imagem parada)? Senão ele nem entraria no vídeo."""
        info = info_trechos[k]
        for pd in info.get("pedacos") or []:
            x, y, aberto = pd[0], pd[1], pd[2]
            parado = pd[4] if len(pd) > 4 else None
            if x <= rel_t < y:
                return (not aberto and parado is None
                        and bool(_picos_no_pedaco([rel_t], x, y, corta=bool(info.get("punch")))))
        return False

    if grade_ritmo:                      # "Cortar no ritmo": zoom/punch-in na batida mais perto (±120 ms)
        cand_enfase = ritmo.encaixar_enfases(cand_enfase, grade_ritmo)
    cand_enfase = [c for c in cand_enfase if _cabe_no_pedaco(c[2], c[3])]
    if cand_enfase:
        emendas = [x["offset"] for x in info_trechos[1:]] + [x["offset"] + x["trans"][1]
                                                             for x in info_trechos if x.get("trans")]
        ok = set(efeitos.escolher_enfases([(c[0], c[1]) for c in cand_enfase], espaco_enfase,
                                          max(2.0, tit_ate) if usar_punch else 2.0, emendas + evitar_novos,
                                          max_janela=PUNCH_POR_30S if usar_punch else None))
        enfases_escolhidas = sorted(round(x, 2) for x in ok)
        for tf, _, k, rel_t in cand_enfase:
            if tf in ok:
                info_trechos[k].setdefault("enfase", []).append(rel_t)
                ok.discard(tf)

    # ---------- montagem (direto ou em blocos) ----------
    enc = "previa" if previa else midia.escolher_encoder(cfg.get("encoder", "auto"))
    queda_blocos = None
    t_etapa = time.monotonic()
    if len(info_trechos) <= por_bloco:
        entradas, filtros, _ = _grafo(info_trechos, ow, oh, fps, zoom, 0, amp_enfase)
    else:
        blocos, n_pedaco = [], 0
        grupos = [info_trechos[k:k + por_bloco] for k in range(0, len(info_trechos), por_bloco)]
        for bi, grupo in enumerate(grupos):
            prog(0.4 + 0.3 * bi / len(grupos), f"Juntando as cenas (parte {bi + 1} de {len(grupos)})")
            ent, filt, n_pedaco = _grafo(grupo, ow, oh, fps, zoom, n_pedaco, amp_enfase)
            arq_filtro = f"filtro_bloco{bi}.txt"
            (pasta_trabalho / arq_filtro).write_text(";\n".join(filt), encoding="utf-8")
            destino = pasta_trabalho / f"bloco{bi}.mkv"
            res_bloco = _executar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + ent
                      + midia.args_filtro_arquivo(arq_filtro) + ["-map", "[cv]", "-map", "[ca]",
                      "-c:v", "libx264", "-preset", "ultrafast" if previa else "veryfast", "-crf", "14",
                      "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(destino.resolve())], pasta_trabalho, "intermediario",
                      sum(x["d"] for x in grupo))
            if res_bloco.get("queda"):
                queda_blocos = res_bloco["queda"]
            blocos.append(destino)
        entradas = []
        for blk in blocos:
            entradas += ["-i", str(blk.resolve())]
        filtros = ["".join(f"[{k}:v][{k}:a]" for k in range(len(blocos))) + f"concat=n={len(blocos)}:v=1:a=1[cv][ca]"]
    n_ent = entradas.count("-i")

    # ---------- sobreposições: emojis e selo do canal ----------
    atual = "[cv]"
    if manter:          # projeto: na grade de quadros antes de qualquer efeito, texto ou imagem (o concat sai com tempos quebrados)
        # e com a conta exata: o último quadro, depois de um borrão, chega sem duração, e o fps= o jogava fora
        filtros.append(f"[cv]fps={fps},tpad=stop_mode=clone:stop=3,trim=end_frame={corte['_calc']['total']}[cvg]")
        atual = "[cvg]"
    emojis_usados = []
    if ap["memes"].get("emojis") and not corte.get("sem_emojis"):
        # emoji e pop-up de dinheiro ao mesmo tempo poluem a tela: o pop-up (informação) ganha
        fim_util = total - 0.3 if (cfg.get("usar_tela_final", True) and formato == "vertical" and not previa) else total
        lista = [(tm, nome) for tm, nome in _emojis_no_tempo(corte, info_trechos, inicios)
                 if all(abs(tm - p["t"]) >= 1.6 for p in popups) and tm + 1.6 <= fim_util
                 and all(abs(tm - x) >= 1.0 for x in evitar_novos)
                 and (meme_t is None or not (meme_t - 1.6 <= tm <= meme_t + meme["dur"]))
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

    # ---------- meme automático (miniatura no terço de cima, fora dos olhos) ----------
    if meme and meme_t is not None and meme["tipo"] in ("video", "imagem"):
        try:
            dm = meme["dur"]
            lw = int(ow * MEME_LARG) // 2 * 2
            lh_max = int(oh * 0.30) // 2 * 2
            k = max((j for j, x in enumerate(info_trechos) if x["offset"] <= meme_t + 1e-6), default=0)
            try:
                zonas = legendas.zonas_rosto(_rostos_popup(info_trechos[k], meme_t - info_trechos[k]["offset"], ow, oh),
                                             ow, oh)
            except Exception:  # noqa: BLE001
                zonas = []
            topo_min = int(oh * 240 / 1920)
            cy = max(int(oh * 0.20), topo_min + lh_max // 2 + 8)
            cands = [(ow // 2, cy), (int(ow * 0.28), cy), (int(ow * 0.72), cy)]

            def cobre(c):
                x0, x1, y0, y1 = c[0] - lw / 2, c[0] + lw / 2, c[1] - lh_max / 2, c[1] + lh_max / 2
                return sum(max(0.0, min(x1, zx1) - max(x0, zx0)) * max(0.0, min(y1, zy1) - max(y0, zy0))
                           for zx0, zx1, zy0, zy1 in zonas)
            mx, my = "{MEME_X}", "{MEME_Y}"      # decidido depois das legendas (_lugar_meme)
            meme_rostos = zonas
            if meme["tipo"] == "imagem":
                entradas += ["-loop", "1", "-framerate", str(fps), "-t", f"{dm:.3f}", "-i", meme["caminho"]]
            else:
                entradas += ["-stream_loop", "-1", "-t", f"{dm:.3f}", "-i", meme["caminho"]]
            borda = max(int(6 * fator * 2), 4) // 2 * 2
            filtros.append(f"[{n_ent}:v]fps={fps},scale={{MEME_W}}:{{MEME_H}}:"
                           f"force_original_aspect_ratio=decrease:flags=lanczos,setsar=1,"
                           f"pad=iw+{2 * borda}:ih+{2 * borda}:{borda}:{borda}:color=white,format=rgba,"
                           f"fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st={max(dm - 0.15, 0):.3f}:d=0.15:alpha=1,"
                           f"setpts=PTS-STARTPTS+{meme_t:.3f}/TB[meme]")
            filtros.append(f"{atual}[meme]overlay={mx}-w/2:{my}-h/2:eof_action=pass[vmeme]")
            atual = "[vmeme]"
            n_ent += 1
        except Exception as e:  # noqa: BLE001
            _aviso(f"Meme (imagem) não entrou: {e}")

    # ---------- efeitos prontos, animações do app e logo (1.5.0, extras_corte.py) ----------
    _extras = None
    if True:    # sempre: além dos extras e da logo, prepara o lugar livre das animações do editor (1.6)
        try:
            from . import extras_corte
            _extras = extras_corte.aplicar(corte, ap, cfg, total=total, W=W, H=H, ow=ow, oh=oh, fps=fps,
                                           pasta=pasta_trabalho, info_trechos=info_trechos, popups=popups,
                                           reacoes=reac_final, tit_ate=tit_ate, entradas=entradas, filtros=filtros,
                                           atual=atual, n_ent=n_ent, previa=previa)
            atual, n_ent, popups = _extras.atual, _extras.n_ent, _extras.popups
        except Exception as e:  # noqa: BLE001  (extra: sem ele, o corte sai como sempre)
            _aviso(f"Efeitos prontos/logo ignorados: {e}")
            _extras = None

    # ---------- legendas ----------
    meme_rostos = locals().get("meme_rostos") or []
    t_leg = time.monotonic()
    legendas.ESTICAR_ENFASE = bool(cfg.get("esticar_enfase", True))
    usar_tela = cfg.get("usar_tela_final", True) and formato == "vertical" and not previa
    ap_leg = config.mesclar(ap, {"marca_dagua": {"mostrar": False}}) if mostrar_ident else ap
    emojis_leg = []                  # emojis da palavra-chave (legenda com "emoji" ligado), em px de W x H
    if manter:                       # Destaq Cut: a mesma função que faz a legenda ao vivo da tela
        leg_proj = legenda_projeto.escrever(
            destaq_base.sem_recusados(corte, base_recusada), trechos_projeto, corte["_calc"],
            {v: (transcricoes.get(v) or {}).get("palavras") or []
             for v in [*infos, *(str(e.get("id")) for e in legenda_projeto.narracoes(corte))]}, cfg,
            ap_leg, {v: x.vertical for v, x in infos.items()}, pasta_trabalho / "legendas.ass",
            outras_por_video if memes.get("cor_por_voz", False) else None,
            lambda: (_inicios_planos(info_trechos), _rostos_no_tempo(info_trechos, ow, oh)))
        palavras, popups_usados = leg_proj["palavras"], []
        for msg in leg_proj["avisos"]:
            editor_render.avisar(msg)
    else:
        popups_usados = legendas.gerar_ass(palavras, total, corte.get("titulo_gancho", ""), ap_leg,
                                           modos_usados[0] if modos_usados else "", cfg.get("censura", {}),
                                           str(pasta_trabalho / "legendas.ass"), largura=W, altura=H,
                                           mostrar_legendas=legenda_projeto.mostrar(corte, ap_leg),
                                           fim_legendas=total - 0.3 if usar_tela else total, popups=popups,
                                           outras_vozes=outras_final, rostos_tempo=_rostos_no_tempo(info_trechos, ow, oh),
                                           planos=_inicios_planos(info_trechos), comentarios=comentarios,
                                           selos=_selos_do_corte(corte, info_trechos, desloc_cold),
                                           selo_serie=_serie_do_lote(cfg, corte) if formato == "vertical" else "",
                                           selo_parte=_texto_parte(corte) if formato == "vertical" else "",
                                           duvidosas=duvidosas,
                                           evitar=[meme_t] if meme_t is not None else [],
                                           emojis_legenda=emojis_leg,
                                           hora_algarismo=bool(cfg.get("hora_algarismo")),   # opção do canal
                                           motorista=_canal_de_motorista(cfg, corte)) or []
    if _extras is not None and _extras.anims:   # animação nunca em cima da legenda (que desvia do rosto e sobe)
        try:
            extras_corte.conferir_legenda(_extras, pasta_trabalho / "legendas.ass", total)
        except Exception as e:  # noqa: BLE001
            _aviso(f"Conferência das animações com a legenda ignorada: {e}")
    etapas["legenda"] = round(time.monotonic() - t_leg, 1)
    # emoji acima da palavra-chave (modificador da legenda): nunca junto de um emoji de reação nem do meme
    emojis_leg = [e for e in emojis_leg if all(abs(e["t"] - x) >= 1.6 for x in emojis_usados)
                  and (meme_t is None or not (meme_t - 1.0 <= e["t"] <= meme_t + meme["dur"] + 0.4))]
    # editor 1.6: congelar, zoom, tremor, transição escolhida e efeito pronto, por baixo da legenda
    atual, n_ent = editor_render.filtros_antes_legenda(corte, info_trechos, atual, entradas, filtros, n_ent,
                                                       ow, oh, fps, total, pasta_trabalho)
    if manter:                            # memes, emojis e imagens do projeto, por cima dos efeitos e por baixo da legenda
        rostos_t = _rostos_no_tempo(info_trechos, ow, oh)
        atual, n_ent, postas = midia_imagem.aplicar(
            corte, atual, entradas, filtros, n_ent, ow, oh, fps, total, pasta_trabalho, info_trechos,
            lambda t0, t1: [tuple(v * ow / W for v in c) for c in _caixas_ass(pasta_trabalho / "legendas.ass", t0, t1, W, H)],
            lambda t0, t1: [r for t, rs in rostos_t if t0 - 0.2 <= t <= t1 + 0.2 for r in rs],
            editor_render._AVISOS, cfg.get("_projeto"), cfg=cfg)
        corte.setdefault("_edicoes_aplicadas", []).extend(postas)
    filtros.append(f"{atual}ass=legendas.ass:{f'original_size={W}x{H}:' if manter else ''}fontsdir=fontes{'[vass]' if emojis_leg else '[vleg]'}")
    if emojis_leg:
        n_ent = _emojis_da_legenda(emojis_leg, entradas, filtros, n_ent, fps, ow / W)
    try:     # 1.6.2 (R4): barra de progresso opcional (desligada por padrão), por cima de tudo menos da tela final
        from . import barra_progresso
        barra_progresso.aplicar(filtros, ap, total, ow, oh, fps, "[vleg]", vertical=formato == "vertical" and not previa)
    except Exception as e:  # noqa: BLE001  (extra: sem ela, o corte sai como sempre)
        _aviso(f"Barra de progresso ignorada: {e}")
    # com o DeepFilterNet instalado, a limpeza da voz é feita depois (bem melhor); senão, o filtro do FFmpeg
    usar_dfn = cfg.get("limpar_audio", True) and not previa and midia.deep_filter() is not None
    limpeza = ("highpass=f=70," if usar_dfn else "highpass=f=70,afftdn=nr=14:nf=-30,") \
        if cfg.get("limpar_audio", True) else ""
    silencio = ""
    if mudos:   # endereço/nome de passageiro dito pela voz do app: some do áudio (rampa de 10 ms, sem estalo)
        env = "+".join(f"clip((t-{a:.3f})/0.01,0,1)*clip(({b:.3f}-t)/0.01,0,1)" for a, b in sorted(mudos)) if not manter \
            else destaq_base._rampas(destaq_base._unir_exato(sorted(mudos)))       # centenas de bipes sem pesar
        silencio = f"aeval=exprs='val(0)*(1-min(1,{env}))|val(1)*(1-min(1,{env}))':c=same,"
    # projeto de menos de 3 s: o loudnorm divide pelo silêncio e o som não sai
    curto = ("apad=whole_dur=4,", f",atrim=end={total:.6f}") if manter and total < 4 else ("", "")
    # asetpts: o loudnorm deixa um salto no relógio e o som dos últimos 3 s saía até 0,1 s atrasado (tests/salto_loudnorm.py)
    filtros.append(f"[ca]{silencio}{limpeza}{curto[0]}loudnorm=I=-14:TP=-2.0:LRA=11,aresample=48000,"
                   f"asetpts=N/SR/TB{curto[1]},afade=t=in:st=0:d=0.03[anorm]")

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
    mist = efeitos_projeto.mistura(corte, final_total, pasta_trabalho) if manter else efeitos.Mistura(final_total)
    if usar_sfx:
        eventos = [(tp, "ding") for tp, _ in popups_usados]   # emoji sem som: efeito demais vira "CapCut"
        chicotes = [x for x in info_trechos if x.get("trans") and x["trans"][0] == "chicote"]
        # o 1º chicote com whoosh; os seguintes com o whoosh discreto (o mesmo som repetido vira "efeito de app")
        eventos += [(x["offset"] + x["trans"][1] / 2 - 0.22, "whoosh" if k == 0 else "whoosh_leve")
                    for k, x in enumerate(chicotes)]
        # punch-in pela voz: whoosh bem discreto terminando no pico do zoom
        eventos += [(tf - 0.32, "whoosh_leve") for tf in _enfases_finais(info_trechos)] if usar_punch else []
        mist.sfx = efeitos.agendar_sfx(eventos, 4.0, total)
    if bipes:                      # dado pessoal: bipe de 1 kHz por cima do trecho sem som
        mist.bipes = sorted(bipes)
    if meme and meme_t is not None and meme["tipo"] in ("video", "som") and _tem_audio(meme["caminho"]):
        lufs_m = efeitos.loudness(meme["caminho"])
        alvo = LUFS_ALVO - MEME_LU_ABAIXO
        ganho_m = float(min(max(alvo - lufs_m, -24.0), 6.0)) if lufs_m is not None else -3.0
        mist.extras = [(meme["caminho"], meme_t, meme.get("dur_som", meme["dur"]), ganho_m)]
    if _extras and _extras.sons:     # sons dos efeitos prontos (já com folga nas pontas e o ganho do guia)
        mist.extras = list(mist.extras) + list(_extras.sons)
    if usar_musica and not tempo_editor:
        try:
            efeitos.preparar_musica(mist, cfg, semente_musica, [(w[0], w[1]) for w in palavras], pasta_trabalho)
        except Exception:
            mist.musica = None   # música com problema não impede o vídeo
    if not tempo_editor and midia_item.tem_som(corte):       # Destaq Cut: sons e músicas que a pessoa pôs
        try:
            midia_item.por_som(mist, midia_imagem.som_protegido(corte, cfg, editor_render._AVISOS, transcricoes), info_trechos,
                               [(w[0], w[1]) for w in palavras], cfg, pasta_trabalho,
                               avisos=editor_render._AVISOS, projeto=cfg.get("_projeto"))
        except Exception:  # noqa: BLE001
            editor_render.avisar("Os sons que você colocou não entraram neste vídeo.")
    if not mist.vazia() and not usar_dfn:
        entradas += mist.entradas()
        filtros.append(mist.filtro(amap, n_ent, "amixf"))
        n_ent += mist.entradas().count("-i")
        amap = "[amixf]"
        if fade_final:      # a música/efeito por cima também some junto no fim
            fd = min(FADE_FINAL, max(total / 4, 0.05))
            filtros.append(f"[amixf]afade=t=out:st={max(total - fd, 0):.3f}:d={fd:.3f}[amixff]")
            amap = "[amixff]"

    if any("{MEME_X}" in f for f in filtros):
        # a miniatura do meme vai para um lugar que não cobre rosto, legenda, selo, pop-up nem comentário (as
        # posições deles saem do legendas.ass já gerado); sem lugar, só o som do meme fica
        lugar = _lugar_meme(pasta_trabalho / "legendas.ass", meme_t, meme["dur"], meme_rostos, ow, oh, W, H)
        borda = max(int(6 * fator * 2), 4) // 2 * 2
        if lugar is None:
            _aviso("Meme: sem lugar livre na tela (rosto/legenda); entra só o som.")
            lugar = (-10 * ow, -10 * oh, 2 * borda + 2, 2 * borda + 2)
        mx, my, lw_, lh_ = lugar
        trocas = {"{MEME_X}": str(int(mx)), "{MEME_Y}": str(int(my)), "{MEME_W}": str(max(int(lw_) - 2 * borda, 2)),
                  "{MEME_H}": str(max(int(lh_) - 2 * borda, 2))}
        for k_, f_ in enumerate(filtros):
            for a_, b_ in trocas.items():
                f_ = f_.replace(a_, b_)
            filtros[k_] = f_
    (pasta_trabalho / "filtro.txt").write_text(";\n".join(filtros), encoding="utf-8")
    saida.parent.mkdir(parents=True, exist_ok=True)
    temp_saida = saida.with_name(saida.stem + ".parcial" + saida.suffix)
    args = ([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + entradas
            + midia.args_filtro_arquivo("filtro.txt") + ["-map", vmap, "-map", amap]
            + (["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"] if previa else midia.args_encoder(enc))
            + ["-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-color_range", "tv", "-r", str(fps), "-c:a", "aac", "-b:a", "128k" if previa else "192k",
               "-ar", "48000", "-movflags", "+faststart", str(temp_saida.resolve())])
    prog(0.72, "Gerando a prévia" if previa else "Montando o vídeo final")
    principais = {str(x["src"]) for x in info_trechos} | {str(x["src_orig"]) for x in info_trechos}
    principais |= {str(Path(entradas[k + 1])) for k, x in enumerate(entradas[:-1])
                   if x == "-i" and str(entradas[k + 1]).endswith(".mkv") and Path(entradas[k + 1]).parent == pasta_trabalho.resolve()}
    try:
        res_exec = _executar(args, pasta_trabalho, enc, final_total, principais)
    except _Refazer as r:      # tira só o extra que quebrou (o meme, a música...), não todos
        if r.caminho and str(r.caminho) in (corte.get("_midia_arquivos") or []):     # imagem que a pessoa pôs no projeto
            raise _Refazer(f"Uma imagem que você colocou não abriu ({Path(r.caminho).name}); o vídeo saiu sem ela.",
                           {"_midia_fora": list(corte.get("_midia_fora") or []) + [str(r.caminho)]}, {}, "sem uma imagem", r.caminho)
        raise _refinar_refazer(r, meme if meme_t is not None else None, mist.musica[0] if mist.musica else None)
    if res_exec.get("queda"):
        prog(0.85, f"A placa de vídeo falhou ({res_exec['queda']}): vídeo montado no processador")
    etapas["render"] = round(time.monotonic() - t_etapa, 1)
    t_etapa = time.monotonic()
    if usar_dfn:
        prog(0.9, "Limpando o ruído de fundo do áudio")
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
            elif manter:
                editor_render.avisar("Os sons, os volumes e o bipe não entraram neste vídeo (o trecho do bipe ficou mudo). "
                                     "Gere de novo.")
    # editor 1.6: sons prontos e velocidade/replay (mudam a duração) no vídeo já montado
    novo_total = editor_render.pos_processar(temp_saida, corte, info_trechos, final_total, pasta_trabalho, previa,
                                             enc, fps)
    if novo_total:
        final_total = novo_total
        fade_final = novo_total if fade_final is not None else None
    musica_depois = None
    if tempo_editor and midia_item.tem_som(corte):           # Destaq Cut: sons e músicas no tempo já acelerado
        musica_depois = midia_item.som_depois(
            temp_saida, cfg, semente_musica,
            editor_render.mapear_faixas(corte.get("_pecas_tempo"), [(w[0], w[1]) for w in palavras]), final_total,
            pasta_trabalho, fade_final, midia_imagem.som_protegido(corte, cfg, editor_render._AVISOS, transcricoes), info_trechos,
            com_musica=usar_musica, avisos=editor_render._AVISOS,
            projeto=cfg.get("_projeto"))
    elif usar_musica and tempo_editor:     # a música entra agora, no tempo novo (nem lenta nem repetida)
        musica_depois = editor_render.musica_depois(
            temp_saida, cfg, semente_musica,
            editor_render.mapear_faixas(corte.get("_pecas_tempo"), [(w[0], w[1]) for w in palavras]),
            final_total, pasta_trabalho, fade_final)
    # volume final conferido (-14 LUFS ±0,4, pico real ≤ -1,5 dBTP): os 5 cortes do lote ficam iguais
    prog(0.95, "Conferindo o volume")
    volume = _ajustar_loudness(temp_saida, pasta_trabalho, fade_final, final_total)
    etapas["audio_loudnorm"] = round(time.monotonic() - t_etapa, 1)
    saida = _trocar_arquivo(temp_saida, saida)

    if formato == "horizontal" and not previa and legenda_projeto.mostrar(corte, ap):
        palavras_srt = legenda_projeto.palavras_do_srt(leg_proj, corte.get("_pecas_tempo")) if manter else palavras
        legendas.gerar_srt(palavras_srt, cfg.get("censura", {}), str(saida.with_suffix(".srt")),
                           hora_algarismo=bool(cfg.get("hora_algarismo")), regras=legendas._regras_numeros(ap["legenda"]),
                           motorista=_canal_de_motorista(cfg, corte))
    if meme and meme_t is not None:
        _gravar_auto(pasta_trabalho, corte.get("id", ""), "memes", meme.get("id"))
    if coment_auto and any(c[1] == coment_auto["texto"] for c in comentarios):
        _gravar_auto(pasta_trabalho, corte.get("id", ""), "comentarios", coment_auto["molde"])
    prog(1.0, "Pronto")
    queda = res_exec.get("queda") or queda_blocos
    relatorio = {"encoder": res_exec.get("encoder", enc) if not previa else "libx264",
                 "placa": (not previa) and res_exec.get("encoder") in ("h264_amf", "h264_nvenc", "h264_qsv")
                 and not res_exec.get("queda"),
                 "queda": queda, "sem_loudnorm": bool(res_exec.get("sem_loudnorm")), "previa": previa,
                 "decodificacao": "placa" if midia.HWACCEL and not queda and not seguro else "processador",
                 "seguro": seguro, **({"projeto": True} if manter else {}),
                 "segundos": round(time.monotonic() - t_comeco, 1), "etapas": etapas,
                 "lufs": volume.get("lufs"), "pico_dbtp": volume.get("pico"), "volume_corrigido": volume.get("corrigido")}
    relatorio["linha"] = _linha_relatorio(relatorio)
    relatorio["avisos"] = list(_extras.avisos) if _extras else []
    relatorio["avisos"] += [x for x in editor_render.avisos() if x not in relatorio["avisos"]]   # editor 1.6
    # 1.4.1: quantas placas o app borrou (selo "N placas desfocadas · conferir" na revisão)
    # 1.7.2 (V1): uma por placa (trilha) em cada trecho, não uma por pedaço/área (uma placa que se mexe por 80 s
    # eram ~720 áreas); quantas áreas viraram quantos pedaços vai junto, para conferência
    relatorio["placas_borradas"] = sum(editor_render.contar_placas(t.get("borrar") or []) for t in info_trechos)
    _res = [t.get("borrar_resumo") or {} for t in info_trechos]
    if any(_res):
        relatorio["desfoque_areas"] = {"areas": sum(r.get("areas", 0) for r in _res),
                                       "areas_placa": sum(r.get("areas_placa", 0) for r in _res),
                                       "pedacos": sum(r.get("pedacos", 0) for r in _res)}
    corte["placas_borradas"] = relatorio["placas_borradas"]
    if previa and corte.get("desfocar"):
        relatorio["aviso_previa"] = "A prévia sai sem o desfoque; o vídeo final sai com desfoque"
        relatorio["avisos"].append(relatorio["aviso_previa"])
    corte["relatorio_render"] = relatorio
    _aviso(f"Corte {corte.get('id', '')}: {relatorio['linha']} | encoder={relatorio['encoder']} "
           f"queda={queda or '-'} etapas={etapas} lufs={volume.get('lufs')} pico={volume.get('pico')}")
    corte["arquivo_gerado"] = str(saida)
    corte["modos_usados"] = modos_usados
    # um início por trecho do plano (trechos juntados repetem o início): a pipeline casa com os capítulos
    corte["inicios_trechos"] = [ini for ini, x in zip(inicios, info_trechos)
                                for _ in range(trechos[x["idx"]].get("_n", 1))]   # cold open e planos: _n = 0
    corte["efeitos_usados"] = {   # para conferência (interface/crítico): o que entrou de fato
        "popups": [[round(t, 2), txt] for t, txt in popups_usados],
        "enfases": sorted(round(x["offset"] + pausas.mapear(e + x["orig_a"], [(p + x["orig_a"], q + x["orig_a"])
                                                                              for p, q in x["ints"]]), 2)
                          for x in info_trechos for e in x.get("enfase_usada", [])
                          if pausas.mapear(e + x["orig_a"], [(p + x["orig_a"], q + x["orig_a"]) for p, q in x["ints"]])
                          is not None),
        "transicoes": [[round(x["offset"], 2), x["trans"][0]] for x in info_trechos if x.get("trans")],
        "sfx": [[round(t, 2), n] for t, n in mist.sfx], "musica": Path(mist.musica[0]).name if mist.musica else "",
        "ritmo": bool(grade_ritmo and mist.musica),
        "emojis": [round(t, 2) for t in emojis_usados],
        "planos": [[round(t, 2), m] for t, m in _inicios_planos(info_trechos)],
        # respiro depois da última palavra (guia: 0,35 a 1,2 s); o fim da palavra é limitado ao tamanho plausível dela
        "respiro_final": round(total - max((min(w[1], w[0] + max(0.5, 0.09 * len(str(w[2])) + 0.2))
                                            for w in palavras), default=total), 2) if palavras else None,
        "enfases_candidatas": [[round(c[0], 2), c[1]] for c in sorted(cand_enfase)],
        "enfases_escolhidas": enfases_escolhidas,
        "meme": [round(meme_t, 2), meme.get("nome") or meme.get("id"), meme["tipo"], meme["dur"]]
        if meme and meme_t is not None else None,
        "comentario_auto": coment_auto["texto"] if coment_auto and any(c[1] == coment_auto["texto"]
                                                                         for c in comentarios) else None,
        "cold_open": [round(info_trechos[0]["orig_a"], 2), round(info_trechos[0]["orig_b"], 2)]
        if info_trechos and info_trechos[0].get("cold") else None,
        "ocultos": [[round(a, 2), round(b, 2)] for a, b in sorted(mudos)],
        "duvidosas": [[round(a, 2), round(b, 2)] for a, b in duvidosas],
        "edicoes": corte.pop("_edicoes_aplicadas", None) or [],      # editor 1.6: o que entrou de fato
        **({"musica": musica_depois} if musica_depois else {}),
        "prontos": _extras.usados if _extras else [],                 # 1.5.0: efeitos prontos e animações
        "logo": bool(_extras and _extras.logo),
    }
    editor_render.reajustar_tempos(corte)      # capítulos e tela no tempo de depois da velocidade/replay
    return round(final_total, 1)
