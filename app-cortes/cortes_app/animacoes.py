"""Animações próprias do app, desenhadas em ASS (libass) pelo FFmpeg: nenhuma licença de terceiros.

- contador_rs  "R$ subindo": o valor conta do zero até o número (verde #3EE58A, card preto do guia de estilo);
- seta         seta amarela que aponta para um ponto, com um pulinho;
- circulo      círculo de destaque em volta de um ponto (entra com "pop" e pulsa);
- curte_segue  "CURTE" + "SEGUE" (duas pílulas com coração), para pedir o like e o follow;
- sininho      sino balançando + "ATIVA O SININHO";
- moldura_rec  moldura de gravação: cantos, bolinha vermelha piscando, "REC" e o cronômetro.

As medidas são de um vídeo de 1080 px de largura (escala junto no 16:9 e na prévia). Cores e movimento seguem o
docs/GUIA_DE_ESTILO_VIDEO.md (Inter Black, amarelo #FFE14D, verde #3EE58A, preto 60–85%, entrada de 120–250 ms
desacelerando, saída até 200 ms). Lugares dentro da área segura (x 60–900/1020, y 230–1440).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import uuid
from functools import lru_cache
from pathlib import Path

from . import config, legendas, midia

AMARELO, VERDE, VERMELHO, BRANCO, PRETO = "#FFE14D", "#3EE58A", "#FF3B5C", "#FFFFFF", "#000000"

CATALOGO = [
    {"id": "contador_rs", "nome": "R$ subindo", "dur": 2.4, "alvo": False, "lugar": True, "valor": True,
     "descricao": "O valor em reais conta do zero até o número, em verde.",
     "auto": "No momento em que ele fala um valor em reais (e com esse valor)."},
    {"id": "seta", "nome": "Seta", "dur": 2.0, "alvo": True, "lugar": False, "valor": False,
     "descricao": "Seta amarela apontando para alguma coisa, com um pulinho.",
     "auto": "Numa reação forte (risada, susto) depois do gancho."},
    {"id": "circulo", "nome": "Círculo de destaque", "dur": 2.0, "alvo": True, "lugar": False, "valor": False,
     "descricao": "Círculo amarelo em volta de um detalhe (o painel, a tela do app, a placa de preço).",
     "auto": "Numa reação forte (risada, susto) depois do gancho."},
    {"id": "curte_segue", "nome": "Curte e segue", "dur": 3.0, "alvo": False, "lugar": True, "valor": False,
     "descricao": "“CURTE” e “SEGUE” com um coração, para pedir o like e o follow.",
     "auto": "Perto do fim (termina 2 s antes do último quadro)."},
    {"id": "sininho", "nome": "Sininho", "dur": 2.6, "alvo": False, "lugar": True, "valor": False,
     "descricao": "Sino balançando com “ATIVA O SININHO”.",
     "auto": "Perto do fim (termina 2 s antes do último quadro)."},
    {"id": "moldura_rec", "nome": "Moldura REC", "dur": None, "alvo": False, "lugar": False, "valor": False,
     "descricao": "Cantos de câmera, bolinha vermelha piscando, “REC” e o cronômetro.",
     "auto": "O vídeo todo."},
]
POR_ID = {a["id"]: a for a in CATALOGO}
DUR_MIN, DUR_MAX = 0.8, 600.0


def _cor(hex_rgb: str) -> str:
    return f"&H{legendas._cor_tag(hex_rgb)}&"


def _ts(t: float) -> str:
    return legendas._ts(t)


def _ev(t0: float, t1: float, camada: int, tags: str, corpo: str, estilo: str = "Anim") -> str:
    return f"Dialogue: {camada},{_ts(t0)},{_ts(t1)},{estilo},,0,0,0,,{{{tags}}}{corpo}"


def _num(v: float, casas: int = 0) -> str:
    return f"{v:.{casas}f}"


def _caminho(pontos: list, fechar: bool = True) -> str:
    """Polígono ASS (\\p1) a partir de pontos já com coordenadas >= 0."""
    p0 = pontos[0]
    s = f"m {p0[0]:.0f} {p0[1]:.0f} " + " ".join(f"l {x:.0f} {y:.0f}" for x, y in pontos[1:])
    return s


def _circulo(cx: float, cy: float, r: float) -> str:
    k = r * 0.5523
    return (f"m {cx:.1f} {cy - r:.1f} b {cx + k:.1f} {cy - r:.1f} {cx + r:.1f} {cy - k:.1f} {cx + r:.1f} {cy:.1f} "
            f"b {cx + r:.1f} {cy + k:.1f} {cx + k:.1f} {cy + r:.1f} {cx:.1f} {cy + r:.1f} "
            f"b {cx - k:.1f} {cy + r:.1f} {cx - r:.1f} {cy + k:.1f} {cx - r:.1f} {cy:.1f} "
            f"b {cx - r:.1f} {cy - k:.1f} {cx - k:.1f} {cy - r:.1f} {cx:.1f} {cy - r:.1f}")


def _escala(path: str, k: float) -> str:
    """Multiplica as coordenadas de um desenho ASS por k."""
    out = []
    for tok in path.split():
        try:
            out.append(f"{float(tok) * k:.1f}")
        except ValueError:
            out.append(tok)
    return " ".join(out)


CORACAO = ("m 50 95 b 20 72 0 52 0 30 b 0 12 14 0 30 0 b 40 0 47 6 50 14 b 53 6 60 0 70 0 "
           "b 86 0 100 12 100 30 b 100 52 80 72 50 95")          # caixa 100 x 95
SINO = ("m 50 0 b 56 0 60 4 60 9 b 78 14 88 30 88 52 l 88 70 b 88 79 93 85 100 89 l 100 96 l 0 96 l 0 89 "
        "b 7 85 12 79 12 70 l 12 52 b 12 30 22 14 40 9 b 40 4 44 0 50 0 "
        "m 40 100 b 40 113 60 113 60 100")                       # caixa 100 x ~110 (badalo embaixo)
_SETA = [(38, 0), (82, 0), (82, 92), (120, 92), (60, 170), (0, 92), (38, 92)]   # apontando para baixo; ponta (60, 170)


def _valor_rs(v: float) -> str:
    """1008.69 -> 'R$ 1.008,69'; 340 -> 'R$ 340' (sem ,00, como os pop-ups do app)."""
    v = max(0.0, float(v))
    inteiro = int(math.floor(v + 1e-9))
    cent = int(round((v - inteiro) * 100))
    if cent == 100:
        inteiro, cent = inteiro + 1, 0
    s = f"{inteiro:,}".replace(",", ".")
    return f"R$ {s},{cent:02d}" if cent else f"R$ {s}"


def _suave(x: float) -> float:
    """Desaceleração (ease-out cúbica): rápido no começo, assentando no fim."""
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def _y(p: dict, H: int, padrao: str) -> float:
    """Centro vertical: o "y" (px) escolhido pelo render (desvia do rosto, da legenda e do gancho) ou o lugar."""
    if isinstance(p.get("y"), (int, float)):
        return float(p["y"])
    return _lugar_y(p.get("lugar") or padrao, H)


ESCALA_CURTE = 1.4               # "curte e segue" é chamada para ação: pílulas maiores que um selo


def caixa(anim_id: str, W: int, H: int, params: dict | None = None) -> tuple:
    """(largura, meia_altura_acima, meia_altura_abaixo) do desenho em px de W x H, em volta do centro "y".
    Para o render escolher um lugar livre. None para quem não usa lugar (seta, círculo, REC)."""
    k = min(W, H) / 1080
    p = params or {}
    if anim_id == "contador_rs":
        fs = 96 * k
        txt = _valor_rs(float(p.get("valor") or 9999))
        larg = legendas._largura(legendas._fonte_pil(int(fs), "Inter-Black.otf"), txt) + 1.1 * fs
        return larg, 0.78 * fs + 24 * k, 0.78 * fs
    if anim_id == "curte_segue":
        fs = 64 * k * ESCALA_CURTE
        return 7.6 * fs, 0.85 * fs, 0.85 * fs
    if anim_id == "sininho":
        alt = 112 * 1.5 * k
        return 420 * k, alt / 2 + 6 * k, alt / 2 + 0.25 * 46 * k + 1.6 * 46 * k
    return None


def _lugar_y(lugar: str, H: int, alto: float = 0.27, baixo: float = 0.58) -> float:
    return H * (baixo if lugar == "baixo" else alto)


# ---------------------------------------------------------------- cada animação
def _contador(t0, dur, W, H, k, p) -> list:
    valor = float(p.get("valor") or 0)
    if valor <= 0:
        return []
    final = _valor_rs(valor)
    verde = p.get("cor") if isinstance(p.get("cor"), str) and len(p["cor"]) == 7 else VERDE    # cor do dinheiro do projeto
    fs = int(96 * k)
    f = legendas._fonte_pil(fs, "Inter-Black.otf")
    bw = legendas._largura(f, final) + 1.1 * fs
    bh = 1.55 * fs
    cx = W / 2
    cy = _y(p, H, "alto")
    t1 = t0 + dur
    entrada = 0.16
    ev = [_ev(t0, t1, 20, f"\\an5\\move({cx:.0f},{cy + 24 * k:.0f},{cx:.0f},{cy:.0f},0,{int(entrada * 1000)})"
                          f"\\c{_cor('#141615')}\\alpha&H33&\\bord{2 * k:.1f}\\3c{_cor(verde)}\\3a&H66&\\shad0"
                          f"\\fad(120,180)\\p1", legendas._ret_arredondado(0, 0, bw, bh, 0.36 * fs))]
    contar = min(1.0, dur * 0.45)
    passo = 1 / 20
    n = max(int(contar / passo), 1)
    casas = 2 if abs(valor - round(valor)) > 0.004 else 0
    for i in range(n + 1):
        a = t0 + i * passo
        b = t1 if i == n else a + passo
        frac = 1.0 if i == n else _suave(i / n)
        v = valor * frac
        txt = final if i == n else _valor_rs(round(v, casas) if casas else math.floor(v))
        dy = 24 * k * (1 - _suave((a - t0) / entrada)) if a - t0 < entrada else 0
        fad = "\\fad(120,0)" if i == 0 else ("\\fad(0,180)" if i == n else "")
        pulo = "\\t(0,90,\\fscx108\\fscy108)\\t(90,220,\\fscx100\\fscy100)" if i == n else ""
        ev.append(_ev(a, b, 21, f"\\an5\\pos({cx:.0f},{cy + dy:.0f})\\fs{fs}\\c{_cor(verde)}\\bord0\\shad0{fad}{pulo}",
                      legendas._esc(txt)))
    return ev


def _alvo(p, W, H) -> tuple:
    x = min(max(float(p.get("x_pct", 50)), 8), 92) / 100 * W
    y = min(max(float(p.get("y_pct", 55)), 14), 76) / 100 * H
    return x, y


def _seta(t0, dur, W, H, k, p) -> list:
    tx, ty = _alvo(p, W, H)
    # vem de cima, inclinada para dentro da tela (a cauda fica do lado com mais espaço)
    ang = math.radians(-32 if tx > W / 2 else 32)
    ks = 1.3 * k                                         # seta de ~220 px
    ponta = (60 * ks, 170 * ks)
    pts = []
    for x, y in _SETA:
        x, y = x * ks - ponta[0], y * ks - ponta[1]
        xr = x * math.cos(ang) - y * math.sin(ang)
        yr = x * math.sin(ang) + y * math.cos(ang)
        pts.append((xr, yr))
    mx, my = min(x for x, _ in pts), min(y for _, y in pts)
    pts = [(x - mx, y - my) for x, y in pts]
    w_, h_ = max(x for x, _ in pts), max(y for _, y in pts)
    # centro do desenho (\\an5): a ponta, que era (0, 0), ficou em (-mx, -my) dentro da caixa do desenho
    cx0 = tx + mx + w_ / 2
    cy0 = ty + my + h_ / 2
    # direção da seta (da cauda para a ponta) depois de girar o (0, 1); recua 18 px (não cobre o alvo) e pula 26 px
    dirx, diry = -math.sin(ang), math.cos(ang)
    recuo, pulo = 18 * k, 26 * k
    base = (cx0 - dirx * recuo, cy0 - diry * recuo)
    longe = (base[0] - dirx * pulo, base[1] - diry * pulo)
    desenho = _caminho(pts)
    tags = f"\\c{_cor(AMARELO)}\\bord{7 * k:.1f}\\3c{_cor(PRETO)}\\shad{3 * k:.1f}\\4a&H80&"
    ev = []
    ciclo = 0.32
    t = t0
    i = 0
    t1 = t0 + dur
    while t < t1 - 0.01:
        a = t
        b = min(t + ciclo, t1)
        ida = i % 2 == 0
        de, para = (longe, base) if ida else (base, longe)
        fad = "\\fad(120,0)" if i == 0 else ("\\fad(0,180)" if b >= t1 - 1e-6 else "")
        ev.append(_ev(a, b, 22, f"\\an5\\move({de[0]:.0f},{de[1]:.0f},{para[0]:.0f},{para[1]:.0f})"
                                f"{tags}{fad}\\p1", desenho))
        t = b
        i += 1
    return ev


def _circulo_destaque(t0, dur, W, H, k, p) -> list:
    tx, ty = _alvo(p, W, H)
    r = float(p.get("raio") or 130) * k
    t1 = t0 + dur
    desenho = _circulo(r + 1, r + 1, r)
    anim = ("\\fscx55\\fscy55\\t(0,150,\\fscx110\\fscy110)\\t(150,250,\\fscx100\\fscy100)"
            "\\t(700,950,\\fscx106\\fscy106)\\t(950,1200,\\fscx100\\fscy100)")
    return [_ev(t0, t1, 22, f"\\an5\\pos({tx:.0f},{ty:.0f})\\1a&HFF&\\bord{11 * k:.1f}\\3c{_cor(AMARELO)}"
                            f"\\shad{3 * k:.1f}\\4a&H90&{anim}\\fad(100,180)\\p1", desenho)]


def _curte_segue(t0, dur, W, H, k, p) -> list:
    fs = int(64 * k * ESCALA_CURTE)
    f = legendas._fonte_pil(fs, "Inter-Black.otf")
    cor_w = 1.0 * fs
    bh = 1.6 * fs
    w1 = legendas._largura(f, "CURTE") + cor_w + 1.3 * fs
    w2 = legendas._largura(f, "+ SEGUE") + 1.0 * fs
    gap = 0.35 * fs
    cy = _y(p, H, "baixo")
    x0 = W / 2 - (w1 + gap + w2) / 2
    t1 = t0 + dur
    pop = "\\fscx70\\fscy70\\t(0,140,\\fscx106\\fscy106)\\t(140,240,\\fscx100\\fscy100)"
    raio = 0.36 * fs
    c1 = (x0 + w1 / 2, cy)
    c2 = (x0 + w1 + gap + w2 / 2, cy)
    d = 0.15
    h0, h1 = int(0.85 * cor_w), int(1.05 * cor_w)      # coração (desenho de 100 px) com ~0,85 da fonte; pulsa
    ev = [
        _ev(t0, t1, 22, f"\\an5\\pos({c1[0]:.0f},{c1[1]:.0f})\\c{_cor(BRANCO)}\\bord0\\shad{4 * k:.1f}\\4a&H90&{pop}"
                        f"\\fad(120,180)\\p1", legendas._ret_arredondado(0, 0, w1, bh, raio)),
        _ev(t0, t1, 23, f"\\an4\\pos({x0 + 0.55 * fs + cor_w + 0.2 * fs:.0f},{cy:.0f})\\fs{fs}\\c{_cor('#111111')}"
                        f"\\bord0\\shad0{pop}\\fad(120,180)", "CURTE"),
        _ev(t0, t1, 24, f"\\an5\\pos({x0 + 0.55 * fs + cor_w / 2:.0f},{cy:.0f})\\c{_cor(VERMELHO)}\\bord0\\shad0"
                        f"\\fscx{h0}\\fscy{h0}\\t(500,650,\\fscx{h1}\\fscy{h1})\\t(650,800,\\fscx{h0}\\fscy{h0})"
                        f"\\t(1300,1450,\\fscx{h1}\\fscy{h1})\\t(1450,1600,\\fscx{h0}\\fscy{h0})"
                        f"\\fad(120,180)\\p1", CORACAO),
        _ev(t0 + d, t1, 22, f"\\an5\\pos({c2[0]:.0f},{c2[1]:.0f})\\c{_cor(VERMELHO)}\\bord0\\shad{4 * k:.1f}\\4a&H90&"
                            f"{pop}\\fad(120,180)\\p1", legendas._ret_arredondado(0, 0, w2, bh, raio)),
        _ev(t0 + d, t1, 23, f"\\an5\\pos({c2[0]:.0f},{c2[1]:.0f})\\fs{fs}\\c{_cor(BRANCO)}\\bord0\\shad0{pop}"
                            f"\\fad(120,180)", "+ SEGUE"),
    ]
    return ev


def _sininho(t0, dur, W, H, k, p) -> list:
    tam = 1.5 * k                                        # sino de ~150 px
    cy = _y(p, H, "alto")
    cx = W / 2
    t1 = t0 + dur
    sino = _escala(SINO, tam)
    alt_sino = 112 * tam
    topo = cy - alt_sino / 2
    balanco = "".join(f"\\t({a},{a + 140},\\frz{g})" for a, g in
                      ((0, 16), (140, -14), (280, 11), (420, -8), (560, 5), (700, 0), (1300, 12), (1440, -9),
                       (1580, 5), (1720, 0)))
    fs = int(46 * k)
    f = legendas._fonte_pil(fs, "Inter-Black.otf")
    txt = "ATIVA O SININHO"
    bw = legendas._largura(f, txt) + 1.2 * fs
    bh = 1.6 * fs
    y_txt = cy + alt_sino / 2 + 0.25 * fs + bh / 2
    return [
        _ev(t0, t1, 22, f"\\an5\\pos({cx:.0f},{cy:.0f})\\org({cx:.0f},{topo:.0f})\\c{_cor(AMARELO)}"
                        f"\\bord{6 * k:.1f}\\3c{_cor(PRETO)}\\shad{3 * k:.1f}\\4a&H80&"
                        f"\\fscx70\\fscy70\\t(0,150,\\fscx104\\fscy104)\\t(150,250,\\fscx100\\fscy100){balanco}"
                        f"\\fad(120,180)\\p1", sino),
        _ev(t0 + 0.12, t1, 22, f"\\an5\\pos({cx:.0f},{y_txt:.0f})\\c{_cor('#141615')}\\alpha&H33&\\bord0\\shad0"
                               f"\\fad(150,180)\\p1", legendas._ret_arredondado(0, 0, bw, bh, 0.36 * fs)),
        _ev(t0 + 0.12, t1, 23, f"\\an5\\pos({cx:.0f},{y_txt:.0f})\\fs{fs}\\c{_cor(BRANCO)}\\bord0\\shad0"
                               f"\\fad(150,180)", txt),
    ]


def _rec(t0, dur, W, H, k, p) -> list:
    vertical = H > W
    x0, x1 = 60 * k, W - 60 * k
    y0, y1 = (230.0, 1440.0) if vertical else (50 * k, H - 50 * k)
    L, e = 90 * k, 8 * k
    t1 = t0 + dur
    cantos = [
        (x0, y0, f"m 0 0 l {L:.0f} 0 l {L:.0f} {e:.0f} l {e:.0f} {e:.0f} l {e:.0f} {L:.0f} l 0 {L:.0f}"),
        (x1 - L, y0, f"m 0 0 l {L:.0f} 0 l {L:.0f} {L:.0f} l {L - e:.0f} {L:.0f} l {L - e:.0f} {e:.0f} l 0 {e:.0f}"),
        (x0, y1 - L, f"m 0 0 l {e:.0f} 0 l {e:.0f} {L - e:.0f} l {L:.0f} {L - e:.0f} l {L:.0f} {L:.0f} l 0 {L:.0f}"),
        (x1 - L, y1 - L, f"m {L - e:.0f} 0 l {L:.0f} 0 l {L:.0f} {L:.0f} l 0 {L:.0f} l 0 {L - e:.0f} "
                         f"l {L - e:.0f} {L - e:.0f}"),
    ]
    ev = [_ev(t0, t1, 18, f"\\an7\\pos({x:.0f},{y:.0f})\\c{_cor(BRANCO)}\\alpha&H30&\\bord0\\shad{2 * k:.1f}"
                          f"\\4a&HA0&\\fad(200,200)\\p1", d) for x, y, d in cantos]
    fs = int(44 * k)
    ty = y0 + 26 * k + fs / 2
    r = 13 * k
    # "REC" e o cronômetro ficam no alto: enquanto o gancho está na tela, só os cantos (o texto colidia com ele)
    tx = min(max(float(p.get("texto_desde") or t0), t0), t1)
    # bolinha: acesa 0,6 s, apagada 0,4 s
    t = tx
    while t < t1 - 0.05:
        b = min(t + 0.6, t1)
        ev.append(_ev(t, b, 19, f"\\an5\\pos({x0 + 36 * k + r:.0f},{ty:.0f})\\c{_cor(VERMELHO)}\\bord0\\shad0\\p1",
                      _circulo(r, r, r)))
        t += 1.0
    if tx < t1 - 0.05:
        ev.append(_ev(tx, t1, 19, f"\\an4\\pos({x0 + 36 * k + 2 * r + 14 * k:.0f},{ty:.0f})\\fs{fs}\\c{_cor(BRANCO)}"
                                  f"\\bord{2 * k:.1f}\\3c{_cor(PRETO)}\\3a&H60&\\shad0\\fad(200,200)", "REC"))
    seg = 0
    while t0 + seg < t1 - 0.01:
        a, b = max(t0 + seg, tx), min(t0 + seg + 1, t1)
        if b - a < 0.02:
            seg += 1
            continue
        hh, mm, ss = seg // 3600, seg // 60 % 60, seg % 60
        ev.append(_ev(a, b, 19, f"\\an6\\pos({x1 - 36 * k:.0f},{ty:.0f})\\fs{fs}\\c{_cor(BRANCO)}\\bord{2 * k:.1f}"
                                f"\\3c{_cor(PRETO)}\\3a&H60&\\shad0", f"{hh:02d}:{mm:02d}:{ss:02d}"))
        seg += 1
    return ev


_FAZER = {"contador_rs": _contador, "seta": _seta, "circulo": _circulo_destaque, "curte_segue": _curte_segue,
          "sininho": _sininho, "moldura_rec": _rec}


def eventos(anim_id: str, t0: float, dur: float, W: int, H: int, params: dict | None = None) -> list:
    """Linhas "Dialogue" do ASS (tempo do vídeo final; coordenadas em W x H). Lista vazia = não dá para desenhar
    (ex.: contador sem valor)."""
    if anim_id not in _FAZER:
        return []
    dur = min(max(float(dur), DUR_MIN), DUR_MAX)
    k = min(W, H) / 1080
    return _FAZER[anim_id](float(t0), dur, W, H, k, dict(params or {}))


def cabecalho(W: int, H: int) -> str:
    return (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\n"
            f"ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
            "MarginR, MarginV, Encoding\n"
            f"Style: Anim,{legendas.FONTE},64,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,0,0,"
            "5,0,0,0,1\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")


def gerar_ass(lista: list, W: int, H: int, caminho: str | Path) -> int:
    """lista: [{id, t, dur, params}]. Grava o .ass e devolve quantas animações entraram."""
    linhas, n = [], 0
    for a in lista:
        ev = eventos(a["id"], a["t"], a["dur"], W, H, a.get("params"))
        if ev:
            linhas += ev
            n += 1
    Path(caminho).write_text(cabecalho(W, H) + "\n".join(linhas) + "\n", encoding="utf-8")
    return n


def dur_padrao(anim_id: str, total: float | None = None) -> float:
    d = POR_ID.get(anim_id, {}).get("dur")
    if d is None:
        return max(float(total or 6.0), DUR_MIN)
    return float(d)


PARAMS_PREVIA = {"contador_rs": {"valor": 340}, "seta": {"x_pct": 38, "y_pct": 58},
                 "circulo": {"x_pct": 50, "y_pct": 58}}


def previa(anim_id: str, params: dict | None = None) -> Path:
    """Vídeo curto (540x960) da animação sobre um fundo de exemplo, para a tela. Fica no cache."""
    if anim_id not in POR_ID:
        raise KeyError(anim_id)
    p = dict(PARAMS_PREVIA.get(anim_id, {}))
    for k_, v in (params or {}).items():
        if k_ in ("valor", "x_pct", "y_pct", "lugar"):
            p[k_] = v
    dur = dur_padrao(anim_id) if anim_id != "moldura_rec" else 3.2
    chave = hashlib.sha1(json.dumps([anim_id, p, 3], sort_keys=True).encode()).hexdigest()[:12]
    pasta = config.CACHE / "animacoes"
    saida = pasta / f"{anim_id}_{chave}.mp4"
    if saida.is_file() and saida.stat().st_size > 1000:
        return saida
    pasta.mkdir(parents=True, exist_ok=True)
    _limpar_cache(pasta)
    # pasta de trabalho e arquivo parcial únicos por pedido: dois pedidos iguais ao mesmo tempo não se atrapalham
    trab = pasta / f"trab_{chave}_{uuid.uuid4().hex[:8]}"
    trab.mkdir(parents=True)
    tmp = saida.with_name(f"{saida.stem}.{trab.name[-8:]}.parcial.mp4")
    try:
        shutil.copytree(config.FONTES, trab / "fontes")
        gerar_ass([{"id": anim_id, "t": 0.25, "dur": dur, "params": p}], 1080, 1920, trab / "a.ass")
        total = dur + 0.6
        fundo = (f"gradients=s=540x960:c0=0x27314f:c1=0x0b0c12:x0=0:y0=0:x1=540:y1=960:d={total:.2f}:r=30"
                 if _tem_filtro("gradients") else f"color=c=0x1d2233:s=540x960:d={total:.2f}:r=30")
        midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", fundo,
                     "-vf", "ass=a.ass:fontsdir=fontes,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                     "-crf", "26", "-movflags", "+faststart", "-an", str(tmp.resolve())], cwd=str(trab), timeout=120)
        os.replace(tmp, saida)
    finally:
        shutil.rmtree(trab, ignore_errors=True)
        tmp.unlink(missing_ok=True)
    return saida


CACHE_MAX_ARQUIVOS, CACHE_MAX_BYTES = 80, 60 * 1024 * 1024
TRAB_VELHO = 3600.0


def _limpar_cache(pasta: Path) -> None:
    """Prévias guardadas: no máximo 80 arquivos / 60 MB (apaga as mais antigas) e sobras de trabalho com +1 h."""
    import time
    try:
        agora = time.time()
        for p in pasta.iterdir():
            if (p.name.startswith("trab_") or ".parcial." in p.name) and agora - p.stat().st_mtime > TRAB_VELHO:
                shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
        prontas = sorted((p for p in pasta.glob("*.mp4") if ".parcial." not in p.name),
                         key=lambda p: p.stat().st_mtime, reverse=True)
        total = 0
        for k, p in enumerate(prontas):
            total += p.stat().st_size
            if k >= CACHE_MAX_ARQUIVOS or total > CACHE_MAX_BYTES:
                p.unlink(missing_ok=True)
    except OSError:
        pass


@lru_cache(maxsize=8)
def _tem_filtro(nome: str) -> bool:
    try:
        r = midia.rodar([midia.FFMPEG, "-hide_banner", "-filters"], timeout=30)
        return f" {nome} " in r.stdout.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- para o editor da 1.6 (editor_render.py)
def listar() -> list:
    """[{id, nome, duracao, descricao}] das animações do app."""
    return [{"id": a["id"], "nome": a["nome"], "duracao": a["dur"] or 4.0, "descricao": a["descricao"]}
            for a in CATALOGO]


def gerar(anim_id: str, destino: str | Path, largura: int = 1080, altura: int = 1920, duracao: float | None = None,
          fps: int = 30, **params) -> Path | None:
    """Vídeo com TRANSPARÊNCIA (.mov, codec qtrle) da animação, do tamanho do vídeo, começando em 0. Para quem monta
    o efeito por fora do ASS (o editor da 1.6). params: valor, x_pct, y_pct, lugar. None se não der (ex.: contador
    sem valor)."""
    if anim_id not in POR_ID:
        return None
    p = {k_: v for k_, v in params.items() if k_ in ("valor", "x_pct", "y_pct", "lugar", "y", "texto_desde")
         and v is not None}
    if anim_id == "contador_rs" and not p.get("valor"):
        return None
    W, H = (1080, 1920) if altura >= largura else (1920, 1080)
    dur = float(duracao or dur_padrao(anim_id))
    destino = Path(destino)
    trab = destino.parent / f"anim_trab_{anim_id}_{uuid.uuid4().hex[:8]}"
    trab.mkdir(parents=True)
    try:
        shutil.copytree(config.FONTES, trab / "fontes")
        if not gerar_ass([{"id": anim_id, "t": 0.0, "dur": dur, "params": p}], W, H, trab / "a.ass"):
            return None
        midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i",
                     f"color=c=black@0.0:s={int(largura)}x{int(altura)}:r={int(fps)}:d={dur:.3f},format=rgba",
                     "-vf", "ass=a.ass:fontsdir=fontes:alpha=1", "-c:v", "qtrle", str(destino.resolve())],
                    cwd=str(trab), timeout=180)
        return destino if destino.is_file() else None
    finally:
        shutil.rmtree(trab, ignore_errors=True)
