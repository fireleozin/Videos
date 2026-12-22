"""Vídeos sintéticos com um alvo (placa ou rosto) de lugar conhecido em cada quadro, para provar destaq/base.seguir_area.

cena(tipo, situacao, semente) descreve; gerar(...) grava o vídeo e devolve a verdade; medir(...) compara com a trilha.
O rosto é um desenho que o detector de rostos do app aceita; com CORTES_FOTOS_ROSTO=<pasta> entram fotos (fora do
repositório: aqui não vai mídia de ninguém)."""
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np

W, H, FPS = 1280, 720, 30
SITUACOES = ("andando", "tamanho", "rotacao", "balanco", "oclusao", "vizinho", "cruza", "luz", "saida", "troca", "substitui",
             "rapido", "pequeno", "tudo", "noite", "perspectiva", "reflexo", "parcial")
SO_ROSTO = ("vira", "expressao", "costas")
LETRAS = "ABCDEFGHJKLMNPRSTUVXYZ"


# ------------------------------------------------------------------ desenhos: (BGR, alfa, quadrilátero do alvo dentro dele)
def placa(rng, cor=None, texto=None):
    """Traseira de carro com placa Mercosul; o alvo é só a placa."""
    if texto is None:
        t = [LETRAS[i] for i in rng.integers(0, len(LETRAS), 4)]
        n = [str(i) for i in rng.integers(0, 10, 3)]
        texto = "".join([t[0], t[1], t[2], n[0], t[3], n[1], n[2]])
    cor = cor if cor is not None else tuple(int(v) for v in rng.integers(25, 200, 3))
    img = np.zeros((420, 900, 3), np.uint8)
    alfa = np.zeros((420, 900), np.uint8)
    cv2.rectangle(alfa, (20, 20), (880, 400), 255, -1)
    img[:] = cor
    cv2.rectangle(img, (0, 290), (900, 420), tuple(int(c * 0.45) for c in cor), -1)
    for x in (40, 720):
        cv2.rectangle(img, (x, 60), (x + 140, 150), (40, 40, 190), -1)
        cv2.rectangle(img, (x + 90, 70), (x + 130, 140), (215, 220, 225), -1)
    cv2.line(img, (20, 190), (880, 190), tuple(int(c * 0.6) for c in cor), 5)
    x0, y0, w, h = 290, 205, 320, 104
    cv2.rectangle(img, (x0, y0), (x0 + w, y0 + h), (236, 236, 236), -1)
    cv2.rectangle(img, (x0, y0), (x0 + w, y0 + 20), (150, 60, 20), -1)
    cv2.rectangle(img, (x0, y0), (x0 + w, y0 + h), (30, 30, 30), 3)
    cv2.putText(img, texto, (x0 + 12, y0 + 88), cv2.FONT_HERSHEY_SIMPLEX, 2.05, (22, 22, 22), 7, cv2.LINE_AA)
    return img, cv2.GaussianBlur(alfa, (5, 5), 0), np.float32([[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]])


def rosto(rng, pele=None, cabelo=None):
    """Busto desenhado."""
    pele = pele if pele is not None else [(150, 180, 225), (90, 125, 175), (60, 85, 130)][int(rng.integers(3))]
    cabelo = cabelo if cabelo is not None else [(25, 25, 30), (40, 70, 110), (90, 140, 190), (120, 120, 125)][int(rng.integers(4))]
    img, alfa = np.zeros((640, 560, 3), np.uint8), np.zeros((640, 560), np.uint8)
    c, esc = (280, 250), tuple(int(v * 0.72) for v in pele)
    roupa = tuple(int(v) for v in rng.integers(20, 220, 3))
    for m, cor in ((alfa, 255), (img, roupa)):
        cv2.ellipse(m, (280, 640), (235, 190), 0, 180, 360, cor, -1)
    cv2.rectangle(alfa, (225, 360), (335, 480), 255, -1)
    cv2.rectangle(img, (225, 360), (335, 480), esc, -1)
    cv2.ellipse(alfa, (280, 225), (150, 185), 0, 0, 360, 255, -1)
    cv2.ellipse(img, (280, 225), (150, 185), 0, 0, 360, cabelo, -1)
    cv2.ellipse(img, c, (122, 165), 0, 0, 360, pele, -1)
    cv2.ellipse(img, (280, 128), (118, int(rng.integers(35, 62))), 0, 0, 360, cabelo, -1)
    sombra = np.clip(1.12 - np.abs(np.arange(560) - 265) / 420, 0.55, 1.1)[None, :, None]
    for lado in (-1, 1):
        x = 280 + lado * 50
        cv2.ellipse(img, (x, 232), (25, 13), 0, 0, 360, (240, 240, 240), -1)
        cv2.circle(img, (x, 232), 11, (45, 40, 35), -1)
        cv2.ellipse(img, (x, 206), (32, 10), 0, 180, 360, cabelo, 7)
    cv2.line(img, (283, 240), (292, 296), esc, 5)
    cv2.ellipse(img, (280, 300), (24, 10), 0, 0, 180, esc, 6)
    cv2.ellipse(img, (280, 340), (46, int(rng.integers(8, 20))), 0, 0, 180, (75, 70, 165), -1)
    if rng.random() < 0.4:
        for x in (230, 330):
            cv2.circle(img, (x, 232), 36, (20, 20, 20), 5)
    img = np.clip(cv2.GaussianBlur(img, (7, 7), 0) * sombra, 0, 255).astype(np.uint8)
    return img, cv2.GaussianBlur(alfa, (5, 5), 0), np.float32([[165, 90], [395, 90], [395, 412], [165, 412]])


def fotos():
    """[(BGR, alfa, quadrilátero)] das fotos de CORTES_FOTOS_ROSTO, achadas pelo detector do app."""
    from cortes_app import rostos
    out = []
    for f in sorted(Path(os.environ["CORTES_FOTOS_ROSTO"]).glob("*.*")):
        img = cv2.imread(str(f))
        e = 480 / max(img.shape[:2])
        achou = rostos._detectar(cv2.resize(img, None, fx=e, fy=e))
        if len(achou) != 1 or achou[0][2] < 40 or achou[0][0] < 5:
            continue
        x, y, w, h = (v / e for v in achou[0])
        x0, y0, x1, y1 = (int(v) for v in (max(x - 0.75 * w, 0), max(y - 0.5 * h, 0), min(x + 1.75 * w, img.shape[1]),
                                           min(y + 1.9 * h, img.shape[0])))
        k = 300 / w
        rec = cv2.resize(img[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        alfa = np.zeros(rec.shape[:2], np.uint8)
        cx, cy = (x - x0 + w / 2) * k, (y - y0 + h / 2) * k
        cv2.ellipse(alfa, (int(cx), int(cy - 0.03 * h * k)), (int(0.68 * w * k), int(0.66 * h * k)), 0, 0, 360, 255, -1)
        cv2.ellipse(alfa, (int(cx), alfa.shape[0]), (int(1.2 * w * k), int(0.8 * h * k)), 0, 180, 360, 255, -1)
        q = np.float32([[0, 0], [w, 0], [w, h], [0, h]]) * k + np.float32([(x - x0) * k, (y - y0) * k])
        out.append((rec, cv2.GaussianBlur(alfa, (9, 9), 0), q))
    return out


def fundo(rng):
    """Cena maior que o quadro: céu, prédios com janelas, chão com textura."""
    h, w = H + 400, W + 800
    g = np.linspace(210, 90, h)[:, None, None] * np.array([1.0, 0.93, 0.86])
    img = np.repeat(g, w, 1).astype(np.uint8)
    for _ in range(26):
        x, y, lw, lh = int(rng.integers(-80, w)), int(rng.integers(60, 520)), int(rng.integers(70, 330)), int(rng.integers(120, 480))
        cor = tuple(int(v) for v in rng.integers(40, 215, 3))
        cv2.rectangle(img, (x, y), (x + lw, y + lh), cor, -1)
        for jx in range(x + 12, x + lw - 14, 34):
            for jy in range(y + 14, y + lh - 16, 46):
                cv2.rectangle(img, (jx, jy), (jx + 17, jy + 25), tuple(int(v * rng.uniform(0.3, 1.2)) % 256 for v in cor), -1)
    cv2.rectangle(img, (0, 700), (w, h), (92, 92, 96), -1)
    for x in range(0, w, 170):
        cv2.rectangle(img, (x, 860), (x + 90, 876), (215, 215, 215), -1)
    r = rng.normal(0, 1, (h // 3, w // 3, 1))
    r = cv2.resize(cv2.GaussianBlur(r, (3, 3), 0), (w, h))[..., None] * 9 + rng.normal(0, 4, (h, w, 1))
    return np.clip(img + r, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ a cena
def _onda(rng, amp, f0, f1, n=3):
    a, f, p = rng.uniform(0.4, 1, n), rng.uniform(f0, f1, n), rng.uniform(0, 6.28, n)
    a = a / a.sum() * amp
    return lambda t: float(sum(x * np.sin(2 * np.pi * y * t + z) for x, y, z in zip(a, f, p)))


def _virar(img, alfa, ang):
    """A foto como um cilindro que gira `ang` graus."""
    h, w = alfa.shape
    r = w * 0.62
    u = np.arange(w) - w / 2
    a = np.arcsin(np.clip(u / r, -0.99, 0.99))
    fx = (np.sin(a - np.radians(ang)) * r + w / 2).astype(np.float32)
    mx, my = np.meshgrid(fx, np.arange(h, dtype=np.float32))
    return cv2.remap(img, mx, my, cv2.INTER_LINEAR), cv2.remap(alfa, mx, my, cv2.INTER_LINEAR), \
        lambda q: np.float32([[np.sin(np.arcsin(np.clip((x - w / 2) / r, -0.99, 0.99)) + np.radians(ang)) * r + w / 2, y] for x, y in q])


def _expressao(img, quad, t, rng_f):
    """Boca que abre e fecha, sobrancelha e cabeça que mexem: o rosto não é uma figurinha rígida."""
    h, w = img.shape[:2]
    (x0, y0), (x1, y1) = quad.min(0), quad.max(0)
    fw, fh = x1 - x0, y1 - y0
    mx, my = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    def monte(cx, cy, r):     # noqa: E306
        return np.exp(-(((mx - cx) / (r * fw)) ** 2 + ((my - cy) / (r * fh)) ** 2))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dy = rng_f[0](t) * fh * monte(cx, y0 + 0.92 * fh, 0.28) + rng_f[1](t) * fh * monte(cx, y0 + 0.2 * fh, 0.3)
    dx = rng_f[2](t) * fw * monte(cx, cy, 0.35)
    return cv2.remap(img, (mx - dx).astype(np.float32), (my - dy).astype(np.float32), cv2.INTER_LINEAR)


def _perspectiva(quad, yaw, pitch):
    """Homografia que gira o desenho em 3D em volta do meio do alvo."""
    m, d = quad.mean(0), 3.0 * float(quad[1][0] - quad[0][0])
    a, b = np.radians(yaw), np.radians(pitch)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]) @ \
        np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    P = np.array([[d, 0, 0], [0, d, 0], [0, 0, 1.0]]) @ np.column_stack([R[:, 0], R[:, 1], [0, 0, d]])
    vai, vem = np.array([[1, 0, -m[0]], [0, 1, -m[1]], [0, 0, 1.0]]), np.array([[1, 0, m[0]], [0, 1, m[1]], [0, 0, 1.0]])
    return (vem @ P @ vai).astype(np.float32)


def _por(quadro, img, alfa, M):
    a = cv2.warpAffine(alfa, M, (W, H), flags=cv2.INTER_AREA)
    if not a.any():
        return
    x, y, w, h = cv2.boundingRect(a)
    f = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_AREA)[y:y + h, x:x + w]
    k = a[y:y + h, x:x + w, None].astype(np.float32) / 255
    quadro[y:y + h, x:x + w] = (quadro[y:y + h, x:x + w] * (1 - k) + f * k).astype(np.uint8)


def _mat(q, cx, cy, larg, ang):
    """Leva o meio do alvo `q` a (cx, cy) com `larg` px de largura e `ang` graus."""
    m = q.mean(0)
    e = larg / float(q[1][0] - q[0][0])
    M = cv2.getRotationMatrix2D((float(m[0]), float(m[1])), ang, e)
    M[:, 2] += (cx - m[0], cy - m[1])
    return M


VOLTAS = ("volta", "volta_longe", "nao_volta")       # sai do quadro e volta em ~2 s: no mesmo lugar, ou noutra altura; ou volta OUTRO


def gerar(destino, tipo, situacao, semente, dur=8.0, s=None, crf=21, fonte=None):
    """Grava o vídeo. Verdade: {"s", "area", "quadros": [{"alvo": quad|None, "visto": 0 a 1, "vizinho": quad|None}]} em px."""
    rng = np.random.default_rng([semente, (SITUACOES + SO_ROSTO + VOLTAS).index(situacao) if situacao != "vira" else 99, tipo == "rosto"])
    if fonte is not None:
        i, j = rng.permutation(len(fonte))[:2]
        eu, outro = fonte[i], fonte[j]
    else:
        faz = placa if tipo == "placa" else rosto
        cor = tuple(int(v) for v in rng.integers(25, 200, 3))
        eu = faz(rng, cor) if tipo == "placa" else faz(rng)
        outro = faz(rng, cor if rng.random() < 0.5 else None) if tipo == "placa" else faz(rng)
    tem = lambda *n: situacao in n or (situacao == "tudo" and n[-1] == "tudo")     # noqa: E731
    n = int(round(dur * FPS))
    s = dur / 2 if s is None else s
    cena1, cena2 = fundo(rng), fundo(rng)
    larg0 = float(rng.uniform(90, 200) if tipo == "placa" else rng.uniform(80, 190))
    if situacao == "pequeno":
        larg0 = float(rng.uniform(38, 55) if tipo == "placa" else rng.uniform(26, 40))
    sent = 1 if rng.random() < 0.5 else -1
    vx = {"rapido": 330.0, "andando": 60.0, "saida": 110.0, "tudo": 25.0}.get(situacao, 18.0) * sent
    vy = float(rng.uniform(-12, 12))
    x_s, y_s = W / 2 + float(rng.uniform(-120, 120)), H * 0.55 + float(rng.uniform(-60, 60))
    if situacao == "saida":
        x_s = W * (0.72 if sent > 0 else 0.28)
        vx = sent * (W * 0.28 + larg0) / (dur / 2 * rng.uniform(0.45, 0.75))
    amp = 26.0 if tem("balanco") else 10.0 if situacao == "tudo" else 3.0
    bx, by, bang = _onda(rng, amp, 0.4, 3.2), _onda(rng, amp * 0.8, 0.4, 3.2), _onda(rng, 1.6 if tem("balanco", "tudo") else 0.2, 0.3, 1.5)
    gira = _onda(rng, 12.0 if tem("rotacao") else 5.0 if situacao == "tudo" else 1.0, 0.1, 0.4)
    vira = _onda(rng, 38.0, 0.12, 0.4, 2) if situacao == "vira" else (lambda t: 0.0)
    if situacao == "costas":
        vira = lambda t: float(np.clip((t - s - 1.0) / 1.2, 0, 1) * 88)     # noqa: E731
    boca = [_onda(rng, a, 0.5, 2.5) for a in (0.07, 0.03, 0.04)]
    yaw, pit = _onda(rng, 42.0, 0.1, 0.3, 2), _onda(rng, 14.0, 0.1, 0.4, 2)
    lado_e = 1 if rng.random() < 0.5 else -1
    ocl = float(s + lado_e * rng.uniform(0.8, 2.0))
    ocl_d = float(rng.uniform(0.35, 0.6))
    larg_viz = larg0 * float(rng.uniform(0.85, 1.15))
    troca = s + 0.5 * dur * float(rng.uniform(0.35, 0.65)) if situacao == "troca" else None
    luz_t = float(s + lado_e * rng.uniform(0.7, 1.6))

    def alvo(t):
        d = t - s
        e = 1.0
        if tem("tamanho"):
            e = float(np.exp(np.log(2) * d / (dur / 2) * sent))
        elif situacao == "tudo":
            e = float(np.exp(0.35 * d / (dur / 2) * sent))
        elif situacao == "saida":
            e = 1 + 0.05 * d
        if situacao in VOLTAS:                # sai por um lado, fica fora uns 2 s e volta
            f = float(np.interp(d, [0.5, 2.1, 3.4, 5.0], [0, 1, 1, 0]))
            return (x_s + sent * f * (W / 2 + larg0 * 0.9 + 60) + bx(t) - bx(s),
                    y_s + by(t) - by(s) + (0 if situacao != "volta_longe" or d < 2.7 else 110 * (1 if y_s < H * 0.55 else -1)), larg0, gira(t))
        return x_s + vx * d + bx(t) - bx(s), y_s + vy * d + by(t) - by(s), larg0 * e, gira(t)

    def vizinho(t):
        x, y, lg, _ = alvo(t)
        passo = 2.35 if tipo == "placa" else 1.75
        if situacao in ("vizinho", "luz", "balanco", "tudo"):
            f = passo + (0.0 if situacao != "vizinho" else 0.5 * np.sin(t * 1.3))
            return x - sent * f * lg, y + 0.05 * lg, larg_viz * lg / larg0, 0.0
        if situacao == "cruza":              # passa na frente do alvo, no instante `ocl`
            return x + sent * (t - ocl) * larg0 * 2.2, y + 0.06 * lg, larg_viz * 1.12, 0.0
        if situacao == "substitui" and (t - ocl) * lado_e > 0:
            return x + larg0 * 0.2, y + 3, larg_viz, 0.0          # tapado, o alvo some e outro parecido aparece no lugar
        return None
    p = subprocess.Popen([os.environ.get("FFMPEG", "/usr/bin/ffmpeg" if os.path.exists("/usr/bin/ffmpeg") else "ffmpeg"), "-y", "-v",
                          "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v",
                          "libx264", "-preset", "veryfast", "-threads", "2", "-crf", str(crf), "-pix_fmt", "yuv420p", str(destino)],
                         stdin=subprocess.PIPE)
    ruido = rng.normal(0, 3.0, (H, W, 3)).astype(np.float32)
    quadros = []
    for k in range(n):
        t = k / FPS
        depois = troca is not None and t >= troca or situacao == "nao_volta" and t - s > 2.7
        x, y, lg, ang = alvo(t)
        cx, cy = 400 - (vx * 0.35 * (t - s)) - bx(t), 200 - by(t)
        M = cv2.getRotationMatrix2D((W / 2 + cx, H / 2 + cy), bang(t), 1.0)
        M[:, 2] -= (cx, cy)
        q = cv2.warpAffine(cena2 if depois else cena1, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        img, alfa, quad = eu
        if situacao == "expressao":
            img = _expressao(img, quad, t, boca)
        if situacao == "perspectiva":
            G = _perspectiva(quad, yaw(t), pit(t))
            img, alfa = (cv2.warpPerspective(z, G, (z.shape[1], z.shape[0])) for z in (img, alfa))
            quad = cv2.perspectiveTransform(quad[None], G)[0]
        if situacao in ("vira", "costas"):
            img, alfa, f = _virar(img, alfa, vira(t))
            quad = f(quad)
        v, viz_na_frente = vizinho(t), situacao == "cruza"
        sumiu = situacao == "substitui" and (t - ocl) * lado_e > 0
        Mv, qv, qa = None, None, None
        if v:
            Mv = _mat(outro[2], *v)
            qv = cv2.transform(outro[2][None], Mv)[0]
            if not viz_na_frente:
                _por(q, outro[0], outro[1], Mv)
        visto = 0.0
        if depois:                          # outra câmera, com outro parecido quase no mesmo lugar
            Mv = _mat(outro[2], x + larg0 * 0.15, y - 4, larg_viz, 0.0)
            qv = cv2.transform(outro[2][None], Mv)[0]
            _por(q, outro[0], outro[1], Mv)
        elif not sumiu:
            Ma = _mat(eu[2], x, y, lg, ang + bang(t))
            if situacao == "reflexo":              # um brilho que atravessa o alvo
                cg = eu[2][:, 0].mean() + float(eu[2][1][0] - eu[2][0][0]) * 1.2 * np.sin((t - s) * 1.7 + 1.2)
                br = np.exp(-(((np.arange(img.shape[1]) - cg) / (0.13 * float(eu[2][1][0] - eu[2][0][0]))) ** 2))[None, :, None]
                img = np.clip(img + 190 * br, 0, 255).astype(np.uint8)
            _por(q, img, alfa, Ma)
            qa = cv2.transform(quad[None], Ma)[0]
            masc = np.zeros((H, W), np.uint8)
            cv2.fillConvexPoly(masc, np.round(qa).astype(np.int32), 255)
            area = max(cv2.contourArea(qa), 1.0)
            if viz_na_frente and v:
                _por(q, outro[0], outro[1], Mv)
                masc[cv2.warpAffine(outro[1], Mv, (W, H)) > 128] = 0
        if situacao in ("oclusao", "substitui"):         # um poste (ou caminhão) passa na frente
            larg_p = lg * (1.3 if situacao == "oclusao" else 2.2)
            vel = (larg_p + lg) / (ocl_d * 1.6)
            px = int(x + sent * (t - ocl) * vel - larg_p / 2)
            cv2.rectangle(q, (px, -5), (int(px + larg_p), H + 5), (70, 88, 96), -1)
            cv2.line(q, (int(px + larg_p * 0.3), 0), (int(px + larg_p * 0.3), H), (100, 120, 130), 5)
            if qa is not None:
                masc[:, max(px, 0):max(int(px + larg_p), 0)] = 0
        if qa is not None:
            if situacao == "parcial" and abs(t - ocl) < 0.9:       # a mão cobre metade do alvo e vai embora
                xq, wq, sobe = float(qa[:, 0].mean()), lg * 0.55, abs(t - ocl) / 0.9 * lg * 1.3
                cv2.ellipse(q, (int(xq + lado_e * lg * 0.32), int(qa[:, 1].mean() + sobe + lg * 0.3)), (int(wq / 2), int(lg * 0.75)), 0, 0, 360,
                            (95, 120, 165), -1)
                cv2.ellipse(masc, (int(xq + lado_e * lg * 0.32), int(qa[:, 1].mean() + sobe + lg * 0.3)), (int(wq / 2), int(lg * 0.75)), 0, 0,
                            360, 0, -1)
            visto = float((masc > 0).sum() / area)
        if tem("luz", "tudo"):
            g = 1.0 - (0.68 if situacao == "luz" else 0.4) / (1 + np.exp(-(t - luz_t) * lado_e / 0.06))
            q = np.clip(q * g + (6 if g < 0.7 else 0), 0, 255).astype(np.uint8)
        if situacao in ("rapido", "saida"):
            m = max(int(abs(vx) / FPS * 0.45), 1)
            q = cv2.blur(q, (m, 1))
        if situacao == "noite":
            q = np.clip(cv2.GaussianBlur(q, (0, 0), 1.3) * 0.20 + 9, 0, 255).astype(np.uint8)
        d = np.roll(ruido, (int(rng.integers(H)), int(rng.integers(W))), (0, 1))
        q = np.clip(cv2.GaussianBlur(q, (3, 3), 0) + d, 0, 255).astype(np.uint8)
        p.stdin.write(q.tobytes())
        quadros.append({"alvo": qa, "visto": visto, "vizinho": qv})
    p.stdin.close()
    if p.wait(timeout=300):
        raise RuntimeError("não gravou")
    a = quadros[int(round(s * FPS))]["alvo"]
    x0, y0, x1, y1 = a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()
    f = rng.uniform(-0.02, 0.14, 4)             # a caixa que a pessoa arrasta: um pouco torta
    x0, x1, y0, y1 = x0 - f[0] * (x1 - x0), x1 + f[1] * (x1 - x0), y0 - f[2] * (y1 - y0), y1 + f[3] * (y1 - y0)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if situacao == "costas":                    # de lado, já não é rosto que se reconheça
        for k, q in enumerate(quadros):
            if k / FPS > s + 1.0 + 1.2 * 0.8:
                q.update(visto=0.0, alvo=None)
    return {"s": s, "area": {"x": float(x0 / W), "y": float(y0 / H), "w": float((x1 - x0) / W), "h": float((y1 - y0) / H)},
            "quadros": quadros, "dur": dur}


# ------------------------------------------------------------------ a medida
def caixa_em(trilha, t):
    """(x0, y0, x1, y1) borrado em `t`: entre dois pontos, a caixa que cobre os dois (como editor_render.areas_borrar)."""
    ant = [p for p in trilha if p[0] <= t + 1e-6][-1:]
    dep = [p for p in trilha if p[0] >= t - 1e-6][:1]
    ps = ant + dep
    return (min(p[1] for p in ps), min(p[2] for p in ps), max(p[1] + p[3] for p in ps), max(p[2] + p[4] for p in ps)) if ps else None


def _coberto(quad, cx):
    """Fração do alvo (só o que está dentro do quadro) que fica dentro da caixa."""
    tela = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    a, dentro = cv2.intersectConvexConvex(quad.astype(np.float32), tela)
    if a < 1 or dentro is None:
        return 1.0
    x0, y0, x1, y1 = cx[0] * W, cx[1] * H, cx[2] * W, cx[3] * H
    b, _ = cv2.intersectConvexConvex(dentro.reshape(-1, 2).astype(np.float32), np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]))
    return float(b / a)


def medir(verdade, r):
    """coberto: fração dos quadros vistos com 95% do alvo dentro da caixa; falso_s: s borrando outra coisa (o alvo já não
    existe); pulou: s em cima do vizinho; seguiu: fração do tempo em que o alvo se vê que ficou protegida; folga: área da
    caixa / área do alvo."""
    ok, n, falso, pulou, vistos, seguidos, folga, pior = 0, 0, 0, 0, 0, 0, [], 1.0
    qs = verdade["quadros"]
    ult = [k for k, q in enumerate(qs) if q["visto"] > 0.02]
    for k, q in enumerate(qs):
        t = k / FPS
        dentro = r["trilha"] and r["inicio"] - 1e-6 <= t <= r["fim"] + 1e-6
        visto = q["visto"] > 0.15
        vistos += visto
        if not dentro:
            continue
        cx = caixa_em(r["trilha"], t)
        if visto:
            c = _coberto(q["alvo"], cx)
            n, ok, seguidos, pior = n + 1, ok + (c >= 0.95), seguidos + 1, min(pior, c)
            folga.append((cx[2] - cx[0]) * W * (cx[3] - cx[1]) * H / max(cv2.contourArea(q["alvo"]), 1))
            if c < 0.5 and q["vizinho"] is not None and _coberto(q["vizinho"], cx) > 0.5:
                pulou += 1
        elif not ult[0] <= k <= ult[-1]:
            falso += 1
    return {"coberto": ok / max(n, 1), "pior": pior, "falso_s": falso / FPS, "pulou_s": pulou / FPS, "seguiu": seguidos / max(vistos, 1),
            "folga": float(np.median(folga)) if folga else 0.0, "perdeu": bool(r["perdeu"]), "quadros": n, "ruins": n - ok}
