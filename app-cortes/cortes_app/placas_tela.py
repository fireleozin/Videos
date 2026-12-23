"""1.8.1: separa a placa da TELA (celular no suporte, painel, multimídia), para o borrão não cobrir o aplicativo da corrida.

Duas perguntas sobre cada caixa que um detector de placas aponta, respondidas só com OpenCV no quadro que ele já leu:
- `leitura`: as letras são CLARAS em fundo ESCURO ("tela": painel, app em modo escuro) ou ESCURAS em fundo CLARO
  ("placa": Mercosul, cinza antiga, comercial de letra vermelha)? Sem letra separada que dê para contar (borrada, longe,
  estourada de luz) a resposta é "" e quem decide é a trilha, sempre a favor de borrar (placas.montar_trilhas).
- `etiqueta`: o claro da caixa tem as pontas redondas? É o preço no mapa do app ("+R$ 5,00"), que tem as mesmas letras
  escuras em fundo claro da placa.
Placa de fundo vermelho com letra clara (a comercial antiga) nunca é "tela".
Procurar o retângulo do celular (lados retos e paralelos) foi testado e ficou de fora: em filmagem de verdade ele também
aparecia em volta de placa (lataria, portão).
"""
from __future__ import annotations

import numpy as np

LARG = 240               # largura em que o recorte é analisado (px)


def _cv():
    import cv2   # noqa: PLC0415
    return cv2


def _recorte(img, caixa, fx: float = 0.0, fy: float = 0.0):
    H, W = img.shape[:2]
    x, y, w, h = caixa[:4]
    x0, y0 = max(int(x - fx * w), 0), max(int(y - fy * h), 0)
    x1, y1 = min(int(np.ceil(x + (1 + fx) * w)), W), min(int(np.ceil(y + (1 + fy) * h)), H)
    return img[y0:y1, x0:x1]


def _letras(cv2, m: np.ndarray) -> list:
    """Letras da máscara `m`: pedaços soltos, que não encostam na beirada, com altura de letra e quase alinhados."""
    h, w = m.shape
    n, _, st, _ = cv2.connectedComponentsWithStats(m, 8)
    c = [tuple(int(v) for v in st[k][:5]) for k in range(1, n)]
    c = [(x, y, a, b, ar) for x, y, a, b, ar in c if 0.22 * h <= b <= 0.85 * h and 0.012 * w <= a <= 0.30 * w
         and a <= 1.6 * b and ar >= 0.15 * a * b and x > 0 and y > 0 and x + a < w and y + b < h]
    melhor: list = []
    for r in c:            # o maior grupo com a mesma altura, na mesma linha (a placa torta sobe/desce aos poucos)
        g = [q for q in c if 0.7 <= q[3] / r[3] <= 1.4
             and abs((q[1] + q[3] / 2) - (r[1] + r[3] / 2)) <= 0.25 * r[3] + 0.22 * abs(q[0] - r[0])]
        if len(g) > len(melhor):
            melhor = g
    return melhor


def _analise(img: np.ndarray, caixa: tuple, folga: tuple):
    """(recorte LARG px, cinza, máscara clara de Otsu, fundo, claro, letras claras, letras escuras) ou None."""
    cv2 = _cv()
    if img.ndim != 3:
        return None
    rec = _recorte(img, caixa, *folga)
    if rec.shape[0] < 8 or rec.shape[1] < 20:
        return None
    e = LARG / rec.shape[1]
    rec = cv2.resize(rec, None, fx=e, fy=e, interpolation=cv2.INTER_AREA if e < 1 else cv2.INTER_CUBIC)
    g = cv2.cvtColor(rec, cv2.COLOR_BGR2GRAY)
    lo, hi = (float(v) for v in np.percentile(g, (4, 96)))
    if hi - lo < 25:
        return None
    h = g.shape[0]
    _, otsu = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mascaras = [otsu] + [cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY,
                                               max(int(h * k) | 1, 15), 0) for k in (0.8, 0.5)]
    # o borrão da filmagem gruda as letras no limiar do meio: um mais exigente de cada lado as separa
    alto = ((g > lo + 0.72 * (hi - lo)) * 255).astype(np.uint8)
    baixo = ((g < lo + 0.28 * (hi - lo)) * 255).astype(np.uint8)
    claras = max(len(_letras(cv2, m)) for m in (*mascaras, alto))
    escuras = max(len(_letras(cv2, m)) for m in (*[255 - m for m in mascaras], baixo))
    fundo = rec[otsu == 0].astype(np.float32)
    return rec, g, otsu, fundo, hi, claras, escuras


FOLGAS_CV = ((0.04, 0.08), (0.2, 0.3))     # a caixa do detector simples às vezes corta as letras: lê também com folga
NITIDA = 6.5                               # ver etiqueta
LETRAS_DA_PLACA = 7                        # ABC1D23, ABC 1234: "R$ 27,40" e "UBER X" não têm 7 ("ACEITAR" e "R$ 127,40" têm)
GRANDE_LARG = 0.45                         # caixa mais larga que isso (fração do quadro): leitura mais exigente


def cara(img: np.ndarray, caixa: tuple, justa: bool = False) -> str:
    """O que a caixa de um detector parece: "placa", "tela", "etiqueta", "brilho" ou "" (ver leitura e etiqueta).
    `justa` = a caixa vem do detector simples (em volta das letras, não da placa inteira)."""
    if etiqueta(img, caixa, (0.45, 0.9) if justa else (0.25, 0.35)):
        return "etiqueta"
    ls = [leitura(img, caixa, f) for f in (FOLGAS_CV if justa else FOLGAS_CV[:1])]
    return next((c for c in ("placa", "tela7", "tela", "brilho") if c in ls), "")


def leitura(img: np.ndarray, caixa: tuple, folga: tuple = (0.04, 0.08)) -> str:
    """O que dá para dizer da caixa (x, y, w, h em px de `img`, BGR):
    "placa"  4+ letras escuras em fundo claro;
    "tela"   4+ letras claras em fundo escuro (e nada de letra escura); "tela7" = exatamente 7, como na placa preta, verde ou azul;
    "brilho" traços muito claros num fundo bem escuro, sem nenhuma letra escura (tela tremida, painel de longe);
    ""       não dá para dizer."""
    a = _analise(img, caixa, folga)
    if a is None:
        return ""
    _, _, otsu, fundo, hi, claras, escuras = a
    if caixa[2] > GRANDE_LARG * img.shape[1]:
        # placa enchendo a tela tem letra que se separa até no limiar simples; a persiana e a janela, não
        return "placa" if len(_letras(_cv(), 255 - otsu)) >= 4 else ""
    if escuras >= 4 and escuras > claras:
        return "placa"
    if not len(fundo) or float(np.median(fundo[:, 2] - np.maximum(fundo[:, 0], fundo[:, 1]))) > 35:
        return ""                     # fundo vermelho (letra clara): placa comercial antiga
    if claras >= 4 and claras >= escuras + 3 and float(np.median(fundo)) <= 0.45 * hi + 10:
        return "tela7" if claras == LETRAS_DA_PLACA else "tela"
    if escuras == 0 and float(np.median(fundo)) <= 45 and hi >= 140 and float((otsu > 0).mean()) <= 0.62:
        return "brilho"
    return ""


def etiqueta(img: np.ndarray, caixa: tuple, folga: tuple = (0.25, 0.35)) -> bool:
    """O claro da caixa é uma pílula (pontas redondas: o preço no mapa do app), e não um retângulo (placa)? Nos 4 cantos
    da pílula não há nada claro, e no meio de cada lado há; a placa torta perde no máximo 2 cantos."""
    cv2 = _cv()
    if caixa[3] < 9 or img.ndim != 3:             # poucos pixels: qualquer canto parece redondo
        return False
    rec = _recorte(img, caixa, *folga)
    if rec.shape[0] < 8 or rec.shape[1] < 20:
        return False
    e = 240 / rec.shape[1]
    g = cv2.cvtColor(cv2.resize(rec, None, fx=e, fy=e, interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2GRAY)
    _, m = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    H, W = g.shape
    cs = [c for c in cs if cv2.pointPolygonTest(c, (W / 2, H / 2), True) > -0.12 * H and cv2.contourArea(c) >= 0.12 * W * H]
    if not cs:
        return False
    c = max(cs, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(c)
    if x <= 0 or y <= 0 or x + w >= W or y + h >= H or not (1.6 <= w / h <= 5.5):
        return False
    cheio = np.zeros_like(m)
    cv2.drawContours(cheio, [c], -1, 255, -1)
    (cx, cy), (a, b), ang = cv2.minAreaRect(c)
    if a < b:
        a, b, ang = b, a, ang - 90
    ang = (ang + 90) % 180 - 90
    giro = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    r = cv2.warpAffine(cheio, giro, (W, H))
    x0, y0, x1, y1 = cx - a / 2, cy - b / 2, cx + a / 2, cy + b / 2
    q = max(0.13 * b, 2.0)

    def cobre(px, py):
        t = r[max(int(py - q / 2), 0):int(py + q / 2) + 1, max(int(px - q / 2), 0):int(px + q / 2) + 1]
        return float((t > 0).mean()) if t.size else 0.0
    cantos = [cobre(px, py) for px in (x0 + q / 2, x1 - q / 2) for py in (y0 + q / 2, y1 - q / 2)]
    meios = [cobre(cx, y0 + q), cobre(cx, y1 - q), cobre(x0 + q, cy), cobre(x1 - q, cy)]
    if max(cantos) > 0.35 or min(meios) < 0.6:
        return False
    # placa fora de foco também fica de canto redondo: só vale com a beirada nítida (a subida do escuro para o claro bem
    # mais curta que a altura da pílula)
    faixa = cv2.warpAffine(g, giro, (W, H))[:, max(int(cx - 0.3 * a), 0):int(cx + 0.3 * a) + 1].astype(np.float32).mean(axis=1)
    sobe = np.gradient(faixa)
    y0, y1, m = int(y0), int(y1), max(int(0.3 * b), 2)
    topo, pe = faixa[max(y0 - m, 0):y0 + m], faixa[max(y1 - m, 0):y1 + m]
    if len(topo) < 3 or len(pe) < 3:
        return False
    nitida = min(float(sobe[max(y0 - m, 0):y0 + m].max()) / max(float(np.ptp(topo)), 1.0),
                 float(-sobe[max(y1 - m, 0):y1 + m].min()) / max(float(np.ptp(pe)), 1.0)) * b
    return nitida >= NITIDA
