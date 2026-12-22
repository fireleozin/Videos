"""Detector simples de placas de carro (P14), sem IA e sem modelo baixado: só OpenCV.

Nunca é perfeito (sombra, ângulo, placa suja): por isso o resultado vai para a revisão, que mostra as caixas achadas
para a pessoa confirmar ("Borrar" / "Não é placa"). O render só borra o que ela não descartou.

Como funciona, em cada quadro (reduzido a 960 px):
1. black-hat (letras escuras em fundo claro, como a placa Mercosul e a cinza antiga) + gradiente horizontal;
2. fecha os traços em blocos e acha contornos com proporção de placa (2:1 a 6:1);
3. confere dentro do bloco: fundo claro e 5 a 9 "letras" (componentes com a altura parecida, lado a lado).
Detecções seguidas no mesmo lugar viram uma trilha [inicio, fim] com a caixa que cobre todas.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import threading

import numpy as np

from . import config, midia

LARGURA = 960
PROPORCAO = (2.0, 6.2)        # largura / altura do retângulo da placa (Mercosul 40x13 cm ≈ 3,1)
LARG_FRAC = (0.025, 0.40)     # largura da placa em fração do quadro
ALT_FRAC = 0.12               # altura máxima (fração do quadro): acima disso é quase sempre texto de tela
# 1.7.4 (crítico visual): em 960 px a busca só junta as letras de placa de até ~12-16% da largura do quadro (~300 px em
# 1080p deitado, ~160-200 em pé). A placa que já começa GRANDE na tela (parado atrás de um carro, o próprio carro em close)
# nunca era achada e saía nítida. A mesma busca roda também na imagem reduzida; ali só vale nota alta (placa de verdade
# dá 0,93-1,00): é o que segura o texto de celular, letreiro e afins
ESCALAS_GRANDE = (1 / 2, 1 / 3, 1 / 5, 1 / 8)
GRANDE_FRAC = (0.85, 0.30)    # largura e altura máximas da placa nessas escalas
NOTA_GRANDE = 0.90
NOTA_GRANDE_MAX = 0.96        # uma leitura sozinha não basta (montar_trilhas, `solo`): placa grande aparece em várias seguidas
LETRAS = (5, 9)               # Mercosul e a antiga têm 7 caracteres; folga para hífen/sujeira
NOTA_MIN = 0.45
ANTES_DEPOIS = 1.75           # 1.4.1: a placa é borrada 1,75 s antes da 1ª detecção e depois da última (do 1º quadro)
PASSO_CV = 0.5                # o detector simples lê 2 quadros por segundo (o melhor, a cada 5 quadros)
MIN_SEGUIDAS = 2              # crítico 1.6: uma detecção solta (n=1) é quase sempre falso (volante, cinto, bochecha)
NOTA_FORTE = 0.90             # ...a não ser que seja muito forte e longe de rosto (placa de verdade passando rápido)
PASSO_DENSO_Q = 4             # achou algo: lê de novo a cada 4 quadros...
JANELA_DENSA = 1.5            # ...1,5 s para cada lado
FOLGA_CV = (0.32, 0.20)       # a caixa cresce 32% da largura para cada lado (crítico 1.6.1: a beirada da placa escapava)
GAP_MAX = 1.3                 # até 1,3 s entre duas detecções da mesma placa
ANTES = 2.5                   # crítico 1.6.1: para TRÁS a caixa segura mais (a placa entrando, a mão na frente: o
                              # detector só confirma ~2 s depois de ela ficar legível)
SEGURA_BORDA = 3.5            # placa saindo pela borda (meio cortada, o detector perde): segura mais tempo
# 1.7.3 (crítico, ALTA desde a 1.6.1): placa que JÁ está na tela no 1º quadro do trecho só era confirmada segundos
# depois (o detector simples falha com fundo poluído, sombra, letra suja) e ficava nítida ~3-4 s. Agora:
DENSO_INICIO = 2.0            # os primeiros 2 s de cada trecho são lidos a cada 4 quadros (não só a cada 0,5 s)
SEGUIR_LIMIAR = 0.62          # correlação mínima (aparência) para dizer "é a mesma placa" num quadro sem detecção
SEGUIR_REFAZ = 0.85           # acima disso o modelo da aparência é renovado (placa chegando perto, mudando de tamanho)
SEGUIR_FALHAS = 2             # leituras seguidas sem achar a placa antes de desistir (mão, reflexo passando)
SEGUIR_BLOCO = 4.0            # s lidos por vez para trás/para frente...
SEGUIR_1O_BLOCO = 1.0         # ...menos na 1ª leitura: a placa que entrou normal (não estava lá antes) sai barato
SEGUIR_MAX = 20.0             # s no máximo para cada lado (custo; era 90); o detector costuma reencontrar a placa antes
SEGUIR_PERTO = 8.0            # trilha que começa até 8 s depois do início do trecho (ou na borda do quadro): para trás
                              # sem limite, até o início da janela (a placa que já estava lá no 1º quadro)
SEGUIR_PULO = 2               # depois do 1º bloco cada lado usa 1 de cada 2 quadros (~3,75 por s a 30 fps)
INICIO_PERTO = 4.0            # trilha que começa até 4 s depois do início do trecho: o borrão vai até o início


def perto_do_rosto(caixas: list, img) -> list:
    """[bool] para cada caixa [(x, y, w, h, ...)] (pixels do quadro): cai em cima de um rosto (≥20% da caixa)?"""
    if not caixas:
        return []
    zonas = _zonas_rosto(img)
    out = []
    for c in caixas:
        area = max(c[2] * c[3], 1e-6)
        cobre = max([(max(0.0, min(c[0] + c[2], z[0] + z[2]) - max(c[0], z[0]))
                      * max(0.0, min(c[1] + c[3], z[1] + z[3]) - max(c[1], z[1]))) / area for z in zonas] or [0.0])
        out.append(cobre >= 0.2)
    return out


def _zonas_rosto(img) -> list:
    """Rostos do quadro, aumentados para baixo (boca, queixo e pescoço) e para os lados: placa não fica ali."""
    try:
        from . import rostos   # noqa: PLC0415
        out = []
        for x, y, w, h in rostos._detectar(img):
            out.append((x - 0.3 * w, y - 0.15 * h, 1.6 * w, 1.9 * h))
        return out
    except Exception:  # noqa: BLE001
        return []


def fora_do_rosto(caixas: list, img) -> list:
    """Tira as caixas [(x, y, w, h, ...)] (pixels do quadro) que caem em cima de um rosto (falso: bochecha, boca,
    óculos). Só procura rosto quando há caixa, então custa pouco."""
    if not caixas:
        return caixas
    zonas = _zonas_rosto(img)
    if not zonas:
        return caixas
    out = []
    for c in caixas:
        area = max(c[2] * c[3], 1e-6)
        cobre = max((max(0.0, min(c[0] + c[2], z[0] + z[2]) - max(c[0], z[0]))
                     * max(0.0, min(c[1] + c[3], z[1] + z[3]) - max(c[1], z[1]))) / area for z in zonas)
        if cobre < 0.2:
            out.append(c)
    return out


def _cv():
    import cv2   # noqa: PLC0415  (opcional: sem OpenCV o detector só não acha nada)
    return cv2


def _letras(cv2, roi: np.ndarray) -> tuple[int, float]:
    """(quantas "letras" escuras alinhadas, regularidade 0-1) dentro do recorte cinza da placa."""
    h, w = roi.shape[:2]
    if h < 8 or w < 20:
        return 0, 0.0
    _, bw = cv2.threshold(roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    n, _, stats, cent = cv2.connectedComponentsWithStats(bw, 8)
    comps = []
    for k in range(1, n):
        x, y, cw, ch, area = stats[k]
        if 0.35 * h <= ch <= 0.95 * h and cw <= 0.6 * w and area >= 0.12 * cw * ch:
            comps.append((x, cw, ch))
    if not comps:
        return 0, 0.0
    estreitos = [cw for _, cw, ch in comps if cw <= 0.8 * ch]
    larg = float(np.median(estreitos)) if estreitos else float(np.median([c[2] for c in comps])) * 0.6
    # letras grudadas (sujeira, fonte grossa, placa pequena) contam pela largura
    n_letras = sum(max(1, int(round(cw / max(larg, 1.0)))) if cw > 1.4 * larg else 1 for _, cw, _ in comps)
    if n_letras < LETRAS[0]:
        return n_letras, 0.0
    alts = np.array([c[2] for c in comps], np.float32)
    reg = float(max(0.0, 1.0 - np.std(alts) / max(np.mean(alts), 1.0) * 2.5))   # alturas parecidas
    x0 = min(c[0] for c in comps)
    x1 = max(c[0] + c[1] for c in comps)
    espalha = (x1 - x0) / w                                                      # ocupam a largura da placa
    return n_letras, reg * min(1.0, espalha / 0.6)


def detectar_quadro(img: np.ndarray) -> list:
    """Placas prováveis num quadro BGR: [(x, y, w, h, nota)] em pixels do quadro."""
    cv2 = _cv()
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    finais = _procurar(cinza, LARG_FRAC[1], ALT_FRAC)[:4]
    # 1.7.4 (crítico visual): placa grande, perto da câmera: ver ESCALAS_GRANDE
    grandes = []
    for esc in ESCALAS_GRANDE:
        for x, y, w, h, nota in _procurar(cv2.resize(cinza, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA), *GRANDE_FRAC):
            a = (x / esc, y / esc, w / esc, h / esc, min(nota, NOTA_GRANDE_MAX))
            if nota >= NOTA_GRANDE and _tem_moldura(cinza, a):
                grandes.append(a)
    for a in sorted(grandes, key=lambda a: -a[4]):
        k = next((k for k, b in enumerate(finais) if _iou(a, b) >= 0.3 or _dentro(b, a) >= 0.7), None)
        if k is None:
            finais.append(a)
        elif a[2] >= 1.1 * finais[k][2]:         # a busca normal achou só parte das letras: fica a caixa que cobre tudo
            b = finais[k]
            x0, y0 = min(a[0], b[0]), min(a[1], b[1])
            x1, y1 = max(a[0] + a[2], b[0] + b[2]), max(a[1] + a[3], b[1] + b[3])
            finais[k] = (x0, y0, x1 - x0, y1 - y0, max(a[4], b[4]))
    return finais[:6]


def _tem_moldura(cinza: np.ndarray, caixa: tuple) -> bool:
    """O fundo claro acaba logo em volta das letras, nos 4 lados (a faixa azul, a moldura preta ou a lataria)? Separa a
    placa grande do texto grande: o "R$ 214,80" da tela do celular está no meio de um fundo claro que continua."""
    H, W = cinza.shape[:2]
    x, y, w, h = (int(round(v)) for v in caixa[:4])
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 - x0 < 20 or y1 - y0 < 8:
        return False
    limite = float(np.percentile(cinza[y0:y1, x0:x1], 75)) - 35
    dx, dy = int(0.3 * w), int(1.1 * h)
    mx, my = (x1 - x0) // 8, (y1 - y0) // 5            # o miolo de cada lado: a placa torta e a curva do canto não atrapalham
    fx, fy = (x1 - x0) // 19, (y1 - y0) // 8           # a margem que a caixa já tem em volta das letras (ver _procurar)
    lados = (cinza[max(y0 - dy, 0):y0 + fy, x0 + mx:x1 - mx], cinza[y1 - fy:y1 + dy, x0 + mx:x1 - mx],
             cinza[y0 + my:y1 - my, max(x0 - dx, 0):x0 + fx].T, cinza[y0 + my:y1 - my, x1 - fx:x1 + dx].T)
    for k, lado in enumerate(lados):
        encosta = (y0 <= 1, y1 >= H - 1, x0 <= 1, x1 >= W - 1)[k]          # a placa sai pela borda do quadro
        if not encosta and (lado.size == 0 or float(np.median(lado, axis=1).min()) > limite):
            return False
    return True


def letras_de_placa(cinza: np.ndarray, caixa: tuple) -> bool:
    """1.7.4: a `caixa` (x, y, w, h em px, a placa inteira) tem de 5 a 9 letras escuras alinhadas em fundo claro? Confirma a
    placa GRANDE do detector melhor (placas_ia.GRANDE), que também aponta botão e letreiro de tela."""
    cv2 = _cv()
    H, W = cinza.shape[:2]
    x, y, w, h = caixa[:4]
    x0, y0, x1, y1 = (int(v) for v in (max(x - 0.06 * w, 0), max(y - 0.1 * h, 0), min(x + 1.06 * w, W), min(y + 1.1 * h, H)))
    if x1 - x0 < 40 or y1 - y0 < 12:
        return False
    rec = cinza[y0:y1, x0:x1]
    for larg in (110, 140, 180):              # a busca junta as letras quando a placa tem ~100 a 200 px
        esc = larg / max(w, 1.0)
        p = rec if esc >= 1 else cv2.resize(rec, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)
        if any(a[2] >= 0.55 * min(esc, 1.0) * w for a in _procurar(p, 1.0, 1.0)):
            return True
    return False


def _procurar(cinza: np.ndarray, larg_max: float, alt_max: float) -> list:
    """A busca numa imagem cinza (ver o começo do arquivo), da nota maior para a menor, sem caixas repetidas. `larg_max` e
    `alt_max`: tamanho máximo da placa em fração do quadro."""
    cv2 = _cv()
    H, W = cinza.shape[:2]
    k_bh = cv2.getStructuringElement(cv2.MORPH_RECT, (max(W // 70, 9), max(W // 200, 3)))
    bh = cv2.morphologyEx(cinza, cv2.MORPH_BLACKHAT, k_bh)
    gx = np.absolute(cv2.Sobel(bh, cv2.CV_32F, 1, 0, ksize=-1))
    lo, hi = float(np.min(gx)), float(np.max(gx))
    if hi - lo < 1e-3:
        return []
    gx = ((gx - lo) / (hi - lo) * 255).astype("uint8")
    gx = cv2.GaussianBlur(gx, (5, 5), 0)
    gx = cv2.morphologyEx(gx, cv2.MORPH_CLOSE, k_bh)
    _, bw = cv2.threshold(gx, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bw = cv2.erode(bw, None, iterations=1)
    bw = cv2.dilate(bw, None, iterations=2)
    contornos, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    achados = []
    for c in contornos:
        x, y, w, h = cv2.boundingRect(c)
        if h < 10 or not (LARG_FRAC[0] * W <= w <= larg_max * W) or h > alt_max * H:    # alta demais: texto de tela
            continue
        if not (PROPORCAO[0] <= w / h <= PROPORCAO[1]):
            continue
        # um pouco de margem: o fundo claro da placa em volta das letras
        mx, my = int(w * 0.06), int(h * 0.18)
        x0, y0, x1, y1 = max(x - mx, 0), max(y - my, 0), min(x + w + mx, W), min(y + h + my, H)
        roi = cinza[y0:y1, x0:x1]
        if roi.size == 0:
            continue
        claro, escuro = (float(v) for v in np.percentile(roi, (75, 10)))
        if claro < 110 or claro - escuro < 45:        # placa tem fundo claro e letra bem escura
            continue
        n, reg = _letras(cv2, roi)
        if not (LETRAS[0] <= n <= LETRAS[1] + 3):
            continue
        nota = 0.45 * reg + 0.35 * min(1.0, (claro - escuro) / 120) + 0.2 * (1.0 if LETRAS[0] <= n <= LETRAS[1] else 0.5)
        if nota >= NOTA_MIN:
            achados.append((x0, y0, x1 - x0, y1 - y0, round(nota, 3)))
    # caixas sobrepostas: fica a de nota maior
    achados.sort(key=lambda a: -a[4])
    finais = []
    for a in achados:
        if all(_iou(a, b) < 0.3 for b in finais):
            finais.append(a)
    return finais


def _dentro(a, b) -> float:
    """Quanto da caixa `a` está dentro da `b` (0 a 1)."""
    iw = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    ih = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    return iw * ih / max(a[2] * a[3], 1e-6)


def _iou(a, b) -> float:
    ax1, ay1, bx1, by1 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = max(0.0, min(ax1, bx1) - max(a[0], b[0]))
    ih = max(0.0, min(ay1, by1) - max(a[1], b[1]))
    inter = iw * ih
    uni = a[2] * a[3] + b[2] * b[3] - inter
    return inter / uni if uni > 0 else 0.0


# quem acompanha a procura (a "Procurar placas agora" da revisão): chamado com a fração lida do trecho atual
AO_LER = None


def _avisar_leitura(t: float, dur: float) -> None:
    if AO_LER is not None:
        try:
            AO_LER(min(t / max(dur, 1e-6), 1.0))
        except Exception:  # noqa: BLE001
            pass


def _ler(caminho: str, inicio: float, dur: float, fps_leitura: float, inf, achar, reduzir=None,
         trocas: list | None = None) -> list:
    """Lê os quadros de [inicio, inicio+dur] e roda `achar(img) -> [(x, y, w, h, nota)]` em pixels do quadro lido.
    Devolve [{t, x, y, w, h, nota, rosto}] em frações; `rosto` = a caixa cai em cima de um rosto (marcado, não
    tirado: quem decide é a trilha, ver montar_trilhas). `trocas`: recebe os instantes (no vídeo) de troca de câmera."""
    from . import rostos   # noqa: PLC0415  (leitor de quadros já girado como aparece na tela)
    lw, lh = reduzir or (LARGURA, int(LARGURA * inf.altura / max(inf.largura, 1)) // 2 * 2)
    out = []
    guardar = reduzir is None and getattr(_GUARDA, "q", None) is not None
    ler, rel = (caminho, float(inicio), dur, fps_leitura, lw, lh, midia.filtro_sdr(inf)), []
    leitura = None
    if trocas is not None:
        leitura = rostos._quadros(*ler, rel)
        prim = next(leitura, None)
        leitura = itertools.chain([prim], leitura) if prim is not None else None     # None = FFmpeg sem o scdet
    for t, img in leitura or rostos._quadros(*ler):
        _avisar_leitura(t, dur)
        if guardar:
            _guardar(caminho, float(inicio) + float(t), img)
        try:
            caixas = achar(img)
            marcas = perto_do_rosto(caixas, img)
        except Exception:  # noqa: BLE001  (quadro estranho: segue para o próximo)
            caixas, marcas = [], []
        for (x, y, w, h, nota), perto in zip(caixas, marcas):
            out.append({"t": round(float(inicio) + float(t), 3), "x": round(float(x) / lw, 4),
                        "y": round(float(y) / lh, 4), "w": round(float(w) / lw, 4), "h": round(float(h) / lh, 4),
                        "nota": round(float(nota), 3), "rosto": bool(perto)})
    if trocas is not None:
        trocas[:] = sorted(round(float(inicio) + x, 3) for x in rel if 0 < x < dur)
    return out


def _janelas(dets: list, folga: float, a: float, b: float) -> list:
    """Janelas [inicio, fim] em volta das detecções (juntas quando se encostam), dentro de [a, b]."""
    js = []
    for d in sorted(dets, key=lambda d: d["t"]):
        x0, x1 = max(a, d["t"] - folga), min(b, d["t"] + folga)
        if js and x0 <= js[-1][1] + 0.05:
            js[-1][1] = max(js[-1][1], x1)
        else:
            js.append([x0, x1])
    return js


def _juntar_janelas(js: list) -> list:
    out = []
    for x0, x1 in sorted(js):
        if out and x0 <= out[-1][1] + 0.05:
            out[-1][1] = max(out[-1][1], x1)
        else:
            out.append([x0, x1])
    return out


def detectar(caminho: str, inicio: float, fim: float, passo: float = 1.0, inf=None, densos=(),
             trocas: list | None = None) -> list:
    """Detecções [{t, x, y, w, h, nota, rosto}] (t no vídeo de origem; caixa em fração do quadro).
    1ª leitura a cada `passo` s; onde aparece qualquer candidata, lê de novo ±1,5 s a cada 4 quadros (acompanha a
    placa enquanto a câmera mexe e preenche os buracos entre as leituras). 1.7.3: os primeiros DENSO_INICIO s da
    janela e de cada instante em `densos` (o começo de cada trecho de verdade) também são lidos a cada 4 quadros."""
    inf = inf or midia.info(caminho)
    a = float(inicio)
    b = min(float(fim), inf.duracao or float(fim))
    if b - a <= 0.05:
        return []
    out = _ler(caminho, a, b - a, 1.0 / max(passo, 0.2), inf, detectar_quadro,
               **({} if trocas is None else {"trocas": trocas}))
    densos = [*(densos or ()), *(trocas or ())]
    fps_denso = (inf.fps or 30.0) / PASSO_DENSO_Q
    if fps_denso > 1.0 / max(passo, 0.2):
        vistos = {round(d["t"], 2) for d in out}
        js = _janelas(out, JANELA_DENSA, a, b) if out else []
        for c in [a, *[float(x) for x in densos or ()]]:
            if a <= c < b:
                js.append([c, min(b, c + DENSO_INICIO)])
        for x0, x1 in _juntar_janelas(js):
            if x1 - x0 <= 0.02:
                continue
            for d in _ler(caminho, x0, x1 - x0, fps_denso, inf, detectar_quadro):
                if round(d["t"], 2) not in vistos:
                    vistos.add(round(d["t"], 2))
                    out.append(d)
    return sorted(out, key=lambda d: d["t"])


# ---------------------------------------------------------------- 1.7.3: seguir a placa pela aparência
# 1.7.3 (crítico, F1): os quadros que o detector já leu (a 2ª leitura, a cada 4 quadros, em volta de toda candidata)
# ficam guardados (cinza 960 px, JPEG qualidade 92) durante o placas_do_trecho: o 1º bloco do seguimento de cada placa
# (1 s antes da 1ª detecção e depois da última) quase sempre já está ali e não abre o vídeo de novo.
# 1.7.4 (crítico): memória medida de verdade: ~50 KB por quadro numa cena lisa e até ~110 KB numa cena cheia de
# detalhe (estrada, folhas, chuva). Com o teto de 3000 quadros: ~150 a ~330 MB no pior caso, só enquanto o trecho é
# lido (some no fim do placas_do_trecho; um trecho por vez).
_GUARDA = threading.local()
GUARDA_MAX = 3000             # quadros guardados no máximo (~150-330 MB no pior caso); passou disso, lê do vídeo


def _guardar(caminho: str, t: float, img) -> None:
    g = getattr(_GUARDA, "q", None)
    if g is None or g["caminho"] != caminho or len(g["t"]) >= GUARDA_MAX:
        return
    cv2 = _cv()
    cinza = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ok, buf = cv2.imencode(".jpg", cinza, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if ok:
        g["t"][round(float(t), 3)] = buf.tobytes()


def _guardados(caminho: str, x0: float, x1: float, fps: float):
    """Os quadros guardados de [x0, x1] se cobrem o intervalo na densidade `fps` (senão None)."""
    g = getattr(_GUARDA, "q", None)
    if not g or g["caminho"] != caminho or not g["t"]:
        return None
    ts = sorted(t for t in g["t"] if x0 - 1e-3 <= t <= x1 + 1e-3)
    passo = 1.0 / fps
    if not ts or ts[0] > x0 + 1.01 * passo or ts[-1] < x1 - 1.01 * passo:
        return None
    if any(b - a > 1.51 * passo for a, b in zip(ts, ts[1:])):
        return None
    cv2 = _cv()
    out, ultimo = [], None
    for t in ts:
        if ultimo is not None and t - ultimo < 0.75 * passo:     # mais denso que o pedido: pula
            continue
        img = cv2.imdecode(np.frombuffer(g["t"][t], np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None
        out.append((t, img))
        ultimo = t
    return out


def _cinza_quadros(caminho: str, inf, x0: float, x1: float, fps: float) -> list:
    """[(t no vídeo, quadro cinza 960 px)] de [x0, x1] (dos quadros já lidos pelo detector, quando cobrem)."""
    from . import rostos   # noqa: PLC0415
    cv2 = _cv()
    lw, lh = LARGURA, int(LARGURA * inf.altura / max(inf.largura, 1)) // 2 * 2
    out = []
    if x1 - x0 <= 0.01:
        return out
    ja = _guardados(caminho, float(x0), float(x1), fps)
    if ja is not None:
        return ja
    for t, img in rostos._quadros(caminho, float(x0), float(x1 - x0), fps, lw, lh, midia.filtro_sdr(inf)):
        out.append((round(float(x0) + float(t), 3), cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)))
    return out


def _recorte(img, caixa: tuple):
    H, W = img.shape[:2]
    x, y, w, h = caixa
    x0, y0 = int(round(x * W)), int(round(y * H))
    x1, y1 = int(round((x + w) * W)), int(round((y + h) * H))
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 - x0 < 12 or y1 - y0 < 6:
        return None
    return img[y0:y1, x0:x1]


def _achar_de_novo(img, modelo, caixa: tuple) -> tuple:
    """Procura `modelo` (recorte cinza da placa) perto de `caixa` (frações) em `img`. (nota, caixa nova)."""
    cv2 = _cv()
    H, W = img.shape[:2]
    x, y, w, h = caixa
    mx, my = max(0.7 * w, 14 / W), max(0.9 * h, 10 / H)
    sx0, sy0 = max(int((x - mx) * W), 0), max(int((y - my) * H), 0)
    sx1, sy1 = min(int((x + w + mx) * W) + 1, W), min(int((y + h + my) * H) + 1, H)
    regiao = img[sy0:sy1, sx0:sx1]
    melhor = (-1.0, caixa)
    for esc in (1.0, 0.92, 1.08):
        m = modelo if esc == 1.0 else cv2.resize(modelo, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)
        mh, mw = m.shape[:2]
        if mh < 6 or mw < 12 or mh > regiao.shape[0] or mw > regiao.shape[1]:
            continue
        r = cv2.matchTemplate(regiao, m, cv2.TM_CCOEFF_NORMED)
        _, nota, _, (px, py) = cv2.minMaxLoc(r)
        if nota > melhor[0]:
            melhor = (float(nota), ((sx0 + px) / W, (sy0 + py) / H, mw / W, mh / H))
    return melhor


class _Lado:
    """Um lado (para trás ou para frente) de uma trilha sendo seguida pela aparência."""
    __slots__ = ("t_ref", "caixa", "limite", "modelo", "falhas", "out", "nota", "ultimo", "fim")

    def __init__(self, d: dict, limite: float, nota: float):
        self.t_ref = float(d["t"])
        self.caixa = (d["x"], d["y"], d["w"], d["h"])
        self.limite, self.nota = float(limite), nota
        self.modelo, self.falhas, self.out, self.ultimo, self.fim = None, 0, [], None, False


def _seguir_lado(caminho: str, inf, d: dict, para_tras: bool, a: float, b: float, nota: float) -> list:
    """Segue a placa da detecção `d` para trás (ou para frente) enquanto a aparência bate. Detecções novas.
    (Compatibilidade: um lado só; o render usa _varrer com todos os lados de todas as trilhas de uma vez.)"""
    limite = max(a, float(d["t"]) - SEGUIR_MAX) if para_tras else min(b, float(d["t"]) + SEGUIR_MAX)
    lado = _Lado(d, limite, nota)
    _varrer(caminho, inf, [lado], para_tras)
    return lado.out


def _passo_lado(lado: _Lado, t: float, img, para_tras: bool, fps: float) -> None:
    """Procura a placa do `lado` no quadro (t, img)."""
    if lado.fim or (t >= lado.t_ref - 1e-3 if para_tras else t <= lado.t_ref + 1e-3):
        return
    if (t < lado.limite - 0.02) if para_tras else (t > lado.limite + 0.02):
        lado.fim = True
        return
    # depois do 1º bloco, 1 de cada SEGUIR_PULO quadros (custo): a placa já está sendo seguida
    if abs(t - lado.t_ref) > SEGUIR_1O_BLOCO and lado.ultimo is not None and \
            abs(t - lado.ultimo) < SEGUIR_PULO / fps - 0.25 / fps:
        return
    lado.ultimo = t
    nt, nova = _achar_de_novo(img, lado.modelo, lado.caixa)
    if nt >= SEGUIR_LIMIAR:
        lado.falhas = 0
        lado.caixa = nova
        lado.out.append({"t": round(t, 3), "x": round(nova[0], 4), "y": round(nova[1], 4), "w": round(nova[2], 4),
                         "h": round(nova[3], 4), "nota": lado.nota, "rosto": False, "seguida": True})
        if nt >= SEGUIR_REFAZ:
            novo = _recorte(img, lado.caixa)
            if novo is not None and float(novo.std()) >= 12.0:
                lado.modelo = novo
    else:
        lado.falhas += 1
        if lado.falhas > SEGUIR_FALHAS:
            lado.fim = True


def _varrer(caminho: str, inf, lados: list, para_tras: bool) -> int:
    """1.7.3 (crítico, F1 desempenho): segue TODOS os `lados` (de todas as trilhas) numa varredura só, no mesmo
    sentido: cada janela de tempo é lida UMA vez e serve a todas as placas que estão sendo seguidas nela (antes cada
    trilha lia os seus blocos: a análise de 60 s de estrada ficava +85% mais lenta). Devolve quantos blocos leu."""
    fps = (inf.fps or 30.0) / PASSO_DENSO_Q
    meio = 0.5 / fps
    pend = sorted(lados, key=lambda l: l.t_ref, reverse=para_tras)
    ativos: list = []
    cur, lidos = None, 0
    while pend or ativos:
        if not ativos:
            cur = pend[0].t_ref
        velhos = any(abs(cur - l.t_ref) > SEGUIR_1O_BLOCO for l in ativos)
        bloco = SEGUIR_BLOCO if velhos else SEGUIR_1O_BLOCO
        if para_tras:
            x1 = cur + meio
            novos = [l for l in pend if l.t_ref >= cur - bloco]
            x0 = max(cur - bloco, min(l.limite for l in ativos + novos))
        else:
            x0 = cur - meio
            novos = [l for l in pend if l.t_ref <= cur + bloco]
            x1 = min(cur + bloco, max(l.limite for l in ativos + novos))
        pend = [l for l in pend if l not in novos]
        # lados novos/no 1º bloco: todos os quadros; os outros pulam (ver _passo_lado) e, se só há desses, o bloco
        # já é lido com menos quadros (menos para converter e comparar; 4K sem cópia leve)
        jovens = novos or any(abs(cur - l.t_ref) <= SEGUIR_1O_BLOCO for l in ativos)
        qs = []
        if x1 - x0 > 0.02:
            qs = _cinza_quadros(caminho, inf, x0, x1, fps if jovens else fps / SEGUIR_PULO)
            lidos += 1
        if not qs:
            # 1.7.4 (crítico): leitura vazia (trecho ilegível do arquivo, janela curta demais) para só os lados DESTA
            # janela; os lados pendentes (outras placas, mais longe) continuam sendo seguidos. Antes era `break` e
            # todos os pendentes ficavam sem seguimento (as pontas seguravam como antes do 1.7.3)
            for l in ativos + novos:
                l.fim = True
            ativos = []
            continue
        for l in novos:     # a aparência vem do quadro da própria detecção
            _, img = min(qs, key=lambda q: abs(q[0] - l.t_ref))
            l.modelo = _recorte(img, l.caixa)
            if l.modelo is not None and float(l.modelo.std()) >= 12.0:     # liso demais: casaria com qualquer coisa
                ativos.append(l)
        for t, img in (qs[::-1] if para_tras else qs):
            for l in ativos:
                _passo_lado(l, t, img, para_tras, fps)
        ativos = [l for l in ativos if not l.fim and ((x0 > l.limite + 0.02) if para_tras else (x1 < l.limite - 0.02))]
        cur = x0 if para_tras else x1
    return lidos


def _perto_do_inicio(d: dict, a: float, cortes=()) -> bool:
    """A trilha começa logo depois do início da janela ou de um trecho de verdade, ou na borda do quadro."""
    t = float(d["t"])
    return _encosta_na_borda(d) or any(float(c) - 0.05 <= t <= float(c) + SEGUIR_PERTO for c in (a, *(cortes or ())))


def seguir_trilhas(caminho: str, inf, trs: list, a: float, b: float, cortes=()) -> list:
    """1.7.3 (crítico, ALTA): cada trilha confirmada (detecções da mesma placa) é estendida PARA TRÁS e PARA FRENTE
    enquanto a mesma placa (aparência e posição, quadro a quadro) continua na tela, dentro de [a, b]: a placa que já
    estava na tela no 1º quadro é borrada desde ele, mesmo que o detector só a confirme segundos depois. O seguimento
    para depois de SEGUIR_FALHAS+1 leituras sem a placa (ela saiu, foi tapada, a cena mudou).
    Custo (F1): todas as trilhas numa varredura por sentido (_varrer); para trás sem limite só quando a trilha começa
    perto do início da janela/de um trecho ou na borda do quadro; senão no máximo SEGUIR_MAX s para cada lado."""
    try:
        _cv()
    except ImportError:
        return trs
    if not trs:
        return trs
    tras, frente = [], []
    for tr in trs:
        nota = round(float(np.mean([d["nota"] for d in tr])), 3)
        d0, d1 = tr[0], tr[-1]
        lim0 = a if _perto_do_inicio(d0, a, cortes) else max(a, float(d0["t"]) - SEGUIR_MAX)
        tras.append(_Lado(d0, lim0, nota))
        frente.append(_Lado(d1, min(b, float(d1["t"]) + SEGUIR_MAX), nota))
    try:
        _varrer(caminho, inf, tras, True)
        _varrer(caminho, inf, frente, False)
    except Exception as e:  # noqa: BLE001  (seguir é extra: sem ele, as pontas seguram como antes)
        print(f"[placas] não consegui seguir as placas ({e})", flush=True)
        return trs
    return [sorted(lt.out, key=lambda d: d["t"]) + list(tr) + sorted(lf.out, key=lambda d: d["t"])
            for tr, lt, lf in zip(trs, tras, frente)]


def seguir_trilha(caminho: str, inf, tr: list, a: float, b: float, cortes=()) -> list:
    """Uma trilha só (ver seguir_trilhas)."""
    return seguir_trilhas(caminho, inf, [tr], a, b, cortes)[0]


# ------------------------------------------------------------------ seguir uma caixa marcada à mão (destaq/base.seguir_area)
ALVO_LADO = (32, 96)          # px: lado maior do retrato do alvo
ALVO_NOTA = 0.70              # semelhança mínima com os retratos para "é ele"
ALVO_CELULAS = 0.60           # parte do alvo que tem de bater: menos que isso, algo está na frente
ALVO_QUEDA = 0.10             # queda de um quadro para o outro que já é suspeita (outra coisa entrou no lugar)
ALVO_VOLTA = (0.85, 0.06)     # depois de tapado: nota mínima, e quanto pode ficar abaixo do que era (outra placa: até 0,82)
ALVO_VOLTA_ROSTO = (0.90, 0.02)     # rosto parecido chega a 0,96 do que era: só volta se for quase igual
ALVO_COR = (5.0, 2.5)         # diferença de cor (a e b do Lab) aceita na volta; a segunda, de rosto (pele de outro tom)
ALVO_CONFIRMA = 4             # quadros seguidos para acreditar que voltou


class Alvo:
    """Uma caixa marcada à mão (placa, rosto ou outra coisa) seguida quadro a quadro. O lugar vem do fluxo óptico e é acertado
    contra um retrato do alvo (não contra o quadro anterior: não escorrega aos poucos); a mesma comparação diz se ainda é ele.
    `A` leva o retrato (pw x ph) ao quadro."""

    def __init__(self, img, caixa: tuple):
        cv2 = _cv()
        self.H, self.W = img.shape[:2]
        x, y, w, h = caixa
        e = float(np.clip(max(w, h), *ALVO_LADO)) / max(w, h)
        self.pw, self.ph = max(int(round(w * e)), 10), max(int(round(h * e)), 10)
        self.A = np.float32([[w / self.pw, 0, x], [0, h / self.ph, y]])
        g = self.pw / self.ph
        self.nx, self.ny = (6, 2) if g > 2 else (4, 3) if g > 1.2 else (3, 4)
        self.ant = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        self.retratos = [self._retrato(self.ant, self.A)[0]]
        self.cor = self._cor(img, self.A)
        self.liso = float(self.retratos[0].std()) < 3.0        # sem desenho nenhum: casaria com qualquer coisa
        self.vel, self.nivel, self.usado, self.novos = np.zeros(2), None, 0, 0
        self.nota = self.celulas = self.fluxo = 0.0
        self.visivel = self._visivel(self.A)
        self.det, self.rel, self.visto_rosto, self.extra = None, None, 0, None
        self._procurar_rosto(img, caixa)

    # ---------------------------------------------------------- contas
    @staticmethod
    def _compor(a, b):
        return np.hstack([a[:, :2] @ b[:, :2], (a[:, :2] @ b[:, 2] + a[:, 2])[:, None]]).astype(np.float32)

    def _cantos(self, A):
        return np.float32([[0, 0], [self.pw, 0], [self.pw, self.ph], [0, self.ph]]) @ A[:, :2].T + A[:, 2]

    def _visivel(self, A) -> float:
        """Fração do alvo que está dentro do quadro."""
        g = np.stack(np.meshgrid((np.arange(12) + 0.5) / 12 * self.pw, (np.arange(12) + 0.5) / 12 * self.ph), -1).reshape(-1, 2)
        p = g @ A[:, :2].T + A[:, 2]
        return float(((p[:, 0] >= 0) & (p[:, 0] < self.W) & (p[:, 1] >= 0) & (p[:, 1] < self.H)).mean())

    def caixa(self) -> tuple:
        """(x0, y0, x1, y1) em px, com o que o detector de rosto viu um pouco fora dela."""
        c, e = self._caixa_de(self.A), self.extra
        return c if not e else (min(c[0], e[0]), min(c[1], e[1]), max(c[2], e[2]), max(c[3], e[3]))

    def _caixa_de(self, A) -> tuple:
        c = self._cantos(A)
        return tuple(float(v) for v in (*c.min(0), *c.max(0)))

    def _retrato(self, cinza, A, m: int = 0) -> tuple:
        """(retrato do que está em `A`, com `m` px de beirada; o que dele cai dentro do quadro)."""
        cv2 = _cv()
        P, tam = self._compor(A, np.float32([[1, 0, -m], [0, 1, -m]])), (self.pw + 2 * m, self.ph + 2 * m)
        esc = float(np.sqrt(abs(np.linalg.det(A[:, :2]))))
        if esc > 1.6:                      # reduz com média: sem serrilhado
            c, r = self._cantos(A).mean(0), int(max(tam) * esc * 0.75) + 8
            x0, y0, x1, y1 = int(max(c[0] - r, 0)), int(max(c[1] - r, 0)), int(min(c[0] + r, self.W)), int(min(c[1] + r, self.H))
            if x1 - x0 > 8 and y1 - y0 > 8:
                cinza = cv2.resize(cinza[y0:y1, x0:x1], None, fx=1 / esc, fy=1 / esc, interpolation=cv2.INTER_AREA)
                kx, ky = cinza.shape[1] / (x1 - x0), cinza.shape[0] / (y1 - y0)
                P = self._compor(np.float32([[kx, 0, -x0 * kx], [0, ky, -y0 * ky]]), P)
        z = cv2.warpAffine(cinza, P, tam, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        gx, gy = np.meshgrid(np.arange(tam[0]) - m, np.arange(tam[1]) - m)
        X, Y = A[0, 0] * gx + A[0, 1] * gy + A[0, 2], A[1, 0] * gx + A[1, 1] * gy + A[1, 2]
        return cv2.GaussianBlur(z, (3, 3), 0.8), (X >= 0) & (X <= self.W - 1) & (Y >= 0) & (Y <= self.H - 1)

    def _cor(self, img, A):
        cv2 = _cv()
        z = cv2.warpAffine(img, A, (self.pw, self.ph), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return cv2.cvtColor(cv2.GaussianBlur(z, (0, 0), 3), cv2.COLOR_BGR2LAB)[..., 1:].astype(np.float32)

    @staticmethod
    def _parecido(a, b, m=None) -> float:
        a, b = (z.astype(np.float32) if m is None else z[m].astype(np.float32) for z in (a, b))
        if a.size < 20:
            return 0.0
        a, b = a - a.mean(), b - b.mean()
        return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-3))

    def _comparar(self, p, dentro, ref) -> tuple:
        """(semelhança, parte das células com desenho que batem uma a uma)."""
        n, bons, tot = self._parecido(p, ref, None if dentro.all() else dentro), 0, 0
        xs, ys = np.linspace(0, self.pw, self.nx + 1).astype(int), np.linspace(0, self.ph, self.ny + 1).astype(int)
        minimo = max(0.35 * float(ref.std()), 4.0)
        for i in range(self.nx):
            for j in range(self.ny):
                c = np.s_[ys[j]:ys[j + 1], xs[i]:xs[i + 1]]
                if dentro[c].mean() >= 0.9 and ref[c].std() >= minimo:
                    tot += 1
                    bons += self._parecido(p[c], ref[c]) > 0.5
        return n, bons / tot if tot else n

    # ---------------------------------------------------------- lugar
    def _fluxo(self, cinza):
        """O movimento do alvo do quadro anterior para este (translação, tamanho e giro), pela maioria dos pontos dele."""
        cv2 = _cv()
        self.fluxo = 0.0
        c = self._cantos(self.A)
        (x0, y0), (x1, y1) = c.min(0), c.max(0)
        w, h = x1 - x0, y1 - y0
        mx, my = max(0.5 * w, 40), max(0.5 * h, 40)
        X0, Y0, X1, Y1 = int(max(x0 - mx, 0)), int(max(y0 - my, 0)), int(min(x1 + mx, self.W)), int(min(y1 + my, self.H))
        if X1 - X0 < 16 or Y1 - Y0 < 16:
            return None
        k = min(1.0, 150 / max(w, h))
        pares = []
        for z in (self.ant, cinza):         # cada um com o próprio brilho médio: a luz pode mudar de repente
            z = z[Y0:Y1, X0:X1]
            z = (cv2.resize(z, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else z).astype(np.float32)
            pares.append(np.clip((z - z.mean()) / (z.std() + 2) * 45 + 128, 0, 255).astype(np.uint8))
        a, b = pares
        masc, esc = np.zeros(a.shape, np.uint8), (a.shape[1] / (X1 - X0), a.shape[0] / (Y1 - Y0))
        cv2.fillConvexPoly(masc, np.round((c - [X0, Y0]) * esc).astype(np.int32), 255)
        pts = cv2.goodFeaturesToTrack(a, 60, 0.01, 3, mask=masc, blockSize=3)
        if pts is None or len(pts) < 5:
            return None
        op = {"winSize": (15, 15), "maxLevel": 3, "criteria": (3, 15, 0.03)}
        vai, s1, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None, **op)
        volta, s2, _ = cv2.calcOpticalFlowPyrLK(b, a, vai, None, **op)
        ok = (s1.ravel() > 0) & (s2.ravel() > 0) & (np.abs(volta - pts).max(-1).ravel() < 1.0)
        if ok.sum() < 5:
            return None
        M, dentro = cv2.estimateAffinePartial2D(pts[ok], vai[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5, maxIters=300)
        if M is None or not 0.8 < np.sqrt(abs(np.linalg.det(M[:, :2]))) < 1.25:
            return None
        self.fluxo = float(dentro.sum() / len(pts))
        G = self._compor(np.float32([[1 / esc[0], 0, X0], [0, 1 / esc[1], Y0]]), M)
        return self._compor(G, np.float32([[esc[0], 0, -X0 * esc[0]], [0, esc[1], -Y0 * esc[1]]]))

    def _acertar(self, cinza, P, ref):
        """`P` acertado contra o retrato, ou None."""
        cv2 = _cv()
        m = int(round(0.2 * min(self.pw, self.ph) + 4))
        c, dentro = self._retrato(cinza, P, m)
        try:
            _, E = cv2.findTransformECC(ref, c, np.float32([[1, 0, m], [0, 1, m]]), cv2.MOTION_AFFINE, (3, 20, 2e-3),
                                        dentro.astype(np.uint8) * 255, 3)
        except cv2.error:                 # não converge: não é ele, ou está muito diferente
            return None
        E = E.astype(np.float32)
        E[:, 2] -= m
        maior, menor = np.linalg.svd(E[:, :2])[1]
        N = self._compor(P, E)
        esc = np.sqrt(abs(np.linalg.det(P[:, :2])))
        if maior > 1.3 or menor < 0.77 or np.abs(self._cantos(N) - self._cantos(P)).max() > 0.4 * max(self.pw, self.ph) * esc:
            return None
        return N

    def _avaliar(self, cinza, P):
        """(nota, células, lugar, qual retrato, retrato de agora) do melhor acerto em volta de `P`, ou None."""
        melhor = None
        for k in dict.fromkeys((self.usado, len(self.retratos) - 1, 0)):
            for A in (self._acertar(cinza, P, self.retratos[k]), P):
                if A is None:
                    continue
                p, dentro = self._retrato(cinza, A)
                if dentro.mean() < 0.3:
                    continue
                n, c = self._comparar(p, dentro, self.retratos[k])
                if melhor is None or n > melhor[0]:
                    melhor = (n, c, A, k, p)
                if n > 0.93:
                    break
            if melhor and melhor[0] > 0.93:
                break
        return melhor

    # ---------------------------------------------------------- rosto
    def _procurar_rosto(self, img, caixa) -> None:
        """A caixa marcada é de um rosto? Aí o detector do app confere o lugar de tempos em tempos."""
        from . import rostos   # noqa: PLC0415
        det = rostos.detector_perto()
        x, y, w, h = caixa
        for f in rostos.perto(det, img, caixa) if det is not None else []:
            iou = _iou(f, caixa)
            if iou >= 0.3 and (self.rel is None or iou > self.rel[0]):
                self.rel = (iou, (f[0] - x) / w, (f[1] - y) / h, f[2] / w, f[3] / h)
        if self.rel:
            self.det = det

    def _conferir_rosto(self, img) -> None:
        """Puxa a caixa para o rosto que o detector vê no lugar dela (cabeça que vira escorrega devagar do retrato)."""
        from . import rostos   # noqa: PLC0415
        self.extra = None
        c = self._cantos(self.A)
        (x0, y0), (x1, y1) = c.min(0), c.max(0)
        w, h = x1 - x0, y1 - y0
        _, rx, ry, rw, rh = self.rel
        eu = (x0 + rx * w, y0 + ry * h, rw * w, rh * h)
        achou = max(rostos.perto(self.det, img, (x0, y0, w, h)), key=lambda f: _iou(f, eu), default=None)
        if achou is None or _iou(achou, eu) < 0.35:
            self.visto_rosto += 1
            return
        self.visto_rosto = 0
        ew, eh = achou[2] / rw, achou[3] / rh
        ex, ey = achou[0] - rx * ew, achou[1] - ry * eh
        self.extra = (ex, ey, ex + ew, ey + eh)
        dx, dy, k = ex + ew / 2 - (x0 + x1) / 2, ey + eh / 2 - (y0 + y1) / 2, float(np.sqrt(ew * eh / (w * h)))
        if max(abs(dx) / w, abs(dy) / h) > 0.08 or not 0.88 < k < 1.14:
            k, m = k ** 0.4, c.mean(0)
            S = np.float32([[k, 0, m[0] * (1 - k) + 0.4 * dx], [0, k, m[1] * (1 - k) + 0.4 * dy]])
            self.A = self._compor(S, self.A)

    # ---------------------------------------------------------- um quadro
    def passo(self, img, conferir: bool = True) -> bool:
        """Anda um quadro. False = não dá para garantir que é ele (tapado, fora do quadro, ou outra coisa)."""
        cv2 = _cv()
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        G = self._fluxo(cinza)
        P = self._compor(G, self.A) if G is not None else np.hstack([self.A[:, :2], (self.A[:, 2] + self.vel)[:, None]]).astype(np.float32)
        self.ant, self.nota, self.celulas = cinza, 0.0, 0.0
        self.visivel = self._visivel(P)
        if self.visivel < 0.12:
            return False
        r = self._avaliar(cinza, P)
        if r is None:
            return False
        self.nota, self.celulas, A, k, retrato = r
        if self.nivel is None:
            self.nivel = self.nota
        saindo = self.visivel < 0.6 and self.fluxo > 0.5 and self.nota > 0.5
        if not (self.nota >= ALVO_NOTA and self.celulas >= ALVO_CELULAS or saindo):
            return False
        if self.visivel > 0.98 and self.nivel - self.nota > ALVO_QUEDA and self.fluxo < 0.7:
            return False
        self.nivel += 0.1 * (self.nota - self.nivel)
        antes = self._cantos(self.A).mean(0)
        self.A, self.usado = A, k
        self.vel = 0.6 * self.vel + 0.4 * (self._cantos(A).mean(0) - antes)
        if self.det is not None and conferir:
            self._conferir_rosto(img)
        if conferir and self.visivel > 0.98 and self.celulas >= 0.85 and self.nota >= self.nivel - 0.03:
            self.cor = self._cor(img, A)       # a luz muda: a cor que vale na volta é a de pouco antes de sumir
        # o alvo muda devagar (vira, chega perto): retrato novo, só com ele inteiro e o movimento certo
        self.novos = self.novos + 1 if self.nota < 0.92 and self.celulas >= 0.8 and self.visivel > 0.98 and self.fluxo > 0.5 else 0
        if self.novos >= 3:
            self.novos = 0
            if self.det is not None or self._parecido(retrato, self.retratos[0]) >= 0.5:
                if len(self.retratos) >= 10:
                    self.retratos.pop(5)
                self.retratos.append(retrato)
                self.usado = len(self.retratos) - 1
        return True

    def guardar(self) -> tuple:
        return self.A.copy(), self.vel.copy(), self.extra

    def repor(self, g: tuple) -> None:
        self.A, self.vel, self.extra = g[0].copy(), g[1].copy(), g[2]

    def procurar(self, img, quadros: int, borda: bool) -> bool:
        """Tapado há `quadros`: está de volta perto de onde deveria estar? Só aceita se não houver dúvida de que é o mesmo."""
        cv2 = _cv()
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        if borda:
            P = self._no_quadro_todo(cinza)
            return P is not None and self._voltou(img, cinza, P)
        P = self.A.copy()
        P[:, 2] += self.vel * min(quadros, 12)
        m = int(0.55 * max(self.pw, self.ph) + 4)
        c, _ = self._retrato(cinza, P, m)
        melhor = (0.55, None)
        for k in dict.fromkeys((len(self.retratos) - 1, self.usado, 0)):
            for e in (0.9, 1.0, 1.1):
                r = cv2.matchTemplate(c, cv2.resize(self.retratos[k], None, fx=e, fy=e), cv2.TM_CCOEFF_NORMED)
                _, v, _, (px, py) = cv2.minMaxLoc(r)
                if v > melhor[0]:
                    melhor = (v, np.float32([[e, 0, px - m], [0, e, py - m]]))
        return melhor[1] is not None and self._voltou(img, cinza, self._compor(P, melhor[1]))

    def _no_quadro_todo(self, cinza):
        """Saiu da imagem: pode voltar por qualquer lugar. O ponto do quadro mais parecido com um dos retratos, ou None."""
        cv2 = _cv()
        esc = 1.0 / float(np.sqrt(abs(np.linalg.det(self.A[:, :2]))))
        k0 = min(1.0, esc, 40.0 / max(self.pw, self.ph) * esc)          # basta o alvo com uns 40 px: o acerto fino vem depois
        q = cv2.resize(cinza, None, fx=k0, fy=k0, interpolation=cv2.INTER_AREA) if k0 < 1 else cinza
        kx, ky, melhor = q.shape[1] / cinza.shape[1], q.shape[0] / cinza.shape[0], (0.6, None)
        for k in dict.fromkeys((len(self.retratos) - 1, self.usado, 0)):
            for e in (0.85, 1.0, 1.18):
                f = e * k0 / esc
                z = cv2.resize(self.retratos[k], None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
                if min(z.shape) < 4 or z.shape[0] >= q.shape[0] or z.shape[1] >= q.shape[1]:
                    continue
                _, v, _, (px, py) = cv2.minMaxLoc(cv2.matchTemplate(q, z, cv2.TM_CCOEFF_NORMED))
                if v > melhor[0]:
                    melhor = (v, np.float32([[z.shape[1] / self.pw / kx, 0, px / kx], [0, z.shape[0] / self.ph / ky, py / ky]]))
        return melhor[1]

    def _voltou(self, img, cinza, P) -> bool:
        """O que está em `P` é mesmo ele? Então o alvo passa a estar ali."""
        r = self._avaliar(cinza, P)
        if r is None or not self._mesmo(r[0], r[1]) or self._visivel(r[2]) < 0.9 or \
                float(np.abs(self._cor(img, r[2]) - self.cor).mean()) > ALVO_COR[self.det is not None]:
            return False
        self.nota, self.celulas, self.A, self.usado = r[:4]
        self.ant, self.extra = cinza, None
        return True

    def _mesmo(self, nota: float, celulas: float) -> bool:
        minimo, queda = ALVO_VOLTA_ROSTO if self.det is not None else ALVO_VOLTA
        return celulas >= 0.85 and nota >= max(minimo, (self.nivel or 1.0) - queda)

    def confirmar(self, img) -> bool:
        return self.passo(img, False) and self._mesmo(self.nota + 0.01, self.celulas)


def _centro(d) -> tuple:
    return d["x"] + d["w"] / 2, d["y"] + d["h"] / 2


def _mesma_placa(ult: dict, d: dict) -> float | None:
    """Distância normalizada entre a última caixa da trilha e a nova, ou None se não pode ser a mesma placa. A folga
    cresce com o tamanho da caixa e com o tempo entre as duas (a câmera do celular mexe rápido)."""
    gap = d["t"] - ult["t"]
    if gap <= 0 or gap > GAP_MAX:
        return None
    if not (0.5 <= d["w"] / max(ult["w"], 1e-6) <= 2.0):
        return None
    (cx0, cy0), (cx1, cy1) = _centro(ult), _centro(d)
    tx = ult["w"] * (0.5 + 1.5 * gap) + 0.012
    ty = ult["h"] * (0.8 + 2.5 * gap) + 0.012
    dx, dy = abs(cx1 - cx0) / tx, abs(cy1 - cy0) / ty
    return max(dx, dy) if dx <= 1.0 and dy <= 1.0 else None


def _associar(dets: list) -> list:
    """Junta as detecções em placas (trilhas), pela distância dos centros (não só pela sobreposição)."""
    trilhas_ = []
    for d in sorted(dets, key=lambda d: d["t"]):
        melhor, dist = None, None
        for tr in trilhas_:
            v = _mesma_placa(tr[-1], d)
            if v is not None and (dist is None or v < dist):
                melhor, dist = tr, v
        if melhor is None:
            trilhas_.append([d])
        else:
            melhor.append(d)
    return trilhas_


def _encosta_na_borda(d: dict) -> bool:
    return d["x"] <= 0.01 or d["y"] <= 0.01 or d["x"] + d["w"] >= 0.99 or d["y"] + d["h"] >= 0.99


def montar_trilhas(dets: list, forte: float = NOTA_FORTE, folga: tuple = (0.15, 0.15), segura: float = 0.0,
                   expandir=None, fonte: str | None = None, min_n: int = 3, min_n_forte: int = 2,
                   solo: float = 0.97, seguir=None, cortes=()) -> list:
    """Detecções -> caixas com tempo [{inicio, fim, x, y, w, h, nota, n, n_placa, t, trilha}].
    Regra da dona: placa de verdade é SEMPRE borrada (um falso é ruim, uma placa perdida é pior).
    - Detecção fraca (nota < forte) em cima de um rosto sai (bochecha, óculos); a forte fica.
    - Placa = `min_n`+ detecções seguidas (centros perto, com folga para a câmera mexendo), ou `min_n_forte`+ com
      alguma forte, ou 1 só acima de `solo` longe de rosto. No detector simples a vizinhança de toda candidata é
      relida a cada 4 quadros: a placa de verdade aparece várias vezes seguidas; o falso (volante, cinto, um reflexo)
      pisca uma vez só, mesmo com nota alta.
    - A caixa acompanha o movimento: um pedaço por par de detecções seguidas (sem faixa parada larga); antes da 1ª e
      depois da última, a caixa fica parada mais ANTES_DEPOIS s (SEGURA_BORDA s se a placa está saindo pela borda,
      meio cortada: aí o detector não acha, mas ela continua legível).
    - 1.7.3: `seguir(trilha) -> trilha` (seguir_trilha) estende a placa confirmada pela aparência, para trás e para
      frente; `cortes` = instantes de início de trecho: a trilha que começa até INICIO_PERTO s depois de um deles
      é borrada desde ele (a placa já estava lá e o detector demorou). A caixa parada das pontas cresce para o lado
      de onde a placa vinha / para onde ia (sem "lasca" nítida na beirada quando ela se mexe)."""
    boas = [d for d in dets if not (d.get("rosto") and d["nota"] < forte)]
    out = []
    confirmadas = []
    for k, tr in enumerate(_associar(boas)):
        maior = max(d["nota"] for d in tr)
        longe = not all(d.get("rosto") for d in tr)
        if not (len(tr) >= min_n or (len(tr) >= min_n_forte and maior >= forte and longe)
                or (maior >= solo and longe)):
            continue
        confirmadas.append((k, tr))
    if seguir is not None and confirmadas:
        # 1.7.3 (F1): seguir.lote segue todas as trilhas de uma vez (uma leitura por janela de tempo)
        lote = getattr(seguir, "lote", None)
        seguidas = lote([tr for _, tr in confirmadas]) if lote else [seguir(tr) for _, tr in confirmadas]
        confirmadas = [(k, tr) for (k, _), tr in zip(confirmadas, seguidas)]
    for k, tr in confirmadas:
        caixa = expandir or (lambda x, y, w, h: _folga(x, y, w, h, folga))
        cx = _tamanho_da_placa([caixa(d["x"], d["y"], d["w"], d["h"]) for d in tr], [d["t"] for d in tr])
        media = round(float(np.mean([d["nota"] for d in tr])), 3)
        pedacos = []
        if len(tr) == 1:
            pedacos.append((tr[0]["t"] - segura, tr[0]["t"] + segura, cx[0], tr[0]))
        for j in range(len(tr) - 1):          # de uma detecção à seguinte: caixa que cobre as duas
            a_, b_ = cx[j], cx[j + 1]
            x0, y0 = min(a_[0], b_[0]), min(a_[1], b_[1])
            x1, y1 = max(a_[0] + a_[2], b_[0] + b_[2]), max(a_[1] + a_[3], b_[1] + b_[3])
            pedacos.append((tr[j]["t"], tr[j + 1]["t"], (x0, y0, x1 - x0, y1 - y0),
                            max(tr[j], tr[j + 1], key=lambda d: d["nota"])))
        # pontas: a caixa da 1ª/última detecção, parada
        if _encosta_na_borda(tr[0]):
            # entrando pela borda (meio cortada antes da 1ª detecção): segura mais para trás, na caixa que vem do
            # lado de onde ela entrou (o mesmo cálculo da saída, com a trilha ao contrário)
            pedacos.insert(0, (tr[0]["t"] - SEGURA_BORDA, tr[0]["t"], _caixa_saindo(tr[::-1], cx[0]), tr[0]))
        else:
            ini = tr[0]["t"] - ANTES
            for c in cortes or ():
                if float(c) <= tr[0]["t"] <= float(c) + INICIO_PERTO:
                    ini = min(ini, float(c))
            pedacos.insert(0, (ini, tr[0]["t"], _caixa_rumo(tr, cx, False, tr[0]["t"] - ini), tr[0]))
        if _encosta_na_borda(tr[-1]):
            # saindo pela borda (meio cortada, o detector perde): segura mais tempo, numa caixa maior que segue o
            # rumo que a placa levava (a câmera continua mexendo)
            pedacos.append((tr[-1]["t"], tr[-1]["t"] + SEGURA_BORDA, _caixa_saindo(tr, cx[-1]), tr[-1]))
        else:
            pedacos.append((tr[-1]["t"], tr[-1]["t"] + ANTES_DEPOIS, _caixa_rumo(tr, cx, True, ANTES_DEPOIS),
                            tr[-1]))
        for a_, b_, (x, y, w, h), d in pedacos:
            item = {"inicio": round(max(float(a_), 0.0), 3), "fim": round(float(b_) + 0.05, 3), "x": round(float(x), 4),
                    "y": round(float(y), 4), "w": round(float(w), 4), "h": round(float(h), 4), "nota": media, "n": len(tr), "n_placa": len(tr),
                    "t": float(d["t"]), "trilha": k, "estendida": True}
            if fonte:
                item["fonte"] = fonte
            out.append(item)
    return out


def _tamanho_da_placa(cx: list, ts: list, raio: float = 1.5) -> list:
    """1.7.3: o detector às vezes acha só parte das letras (caixa curta: "BRA2" sem o "E19") e o resto da placa
    ficava nítido. A placa não muda de tamanho de repente: cada caixa menor que o tamanho típico da placa nos
    `raio` s em volta (a MAIOR caixa vista ali: no sintético o detector acha a placa inteira só em ~1 de cada 6
    leituras) cresce a diferença INTEIRA para cada lado (não se sabe que lado faltou). Borra um pouco a mais, nunca
    a menos; a associação da trilha já não junta caixas com mais que o dobro da largura."""
    if len(cx) < 3:
        return cx
    out = []
    j0 = 0
    for i, (x, y, w, h) in enumerate(cx):
        while ts[j0] < ts[i] - raio:
            j0 += 1
        j1 = i
        while j1 + 1 < len(ts) and ts[j1 + 1] <= ts[i] + raio:
            j1 += 1
        ws = [c[2] for c in cx[j0:j1 + 1]]
        hs = [c[3] for c in cx[j0:j1 + 1]]
        pw, ph = max(ws), max(hs)
        dw = pw - w if w < 0.9 * pw else 0.0
        dh = ph - h if h < 0.9 * ph else 0.0
        if dw or dh:
            x0, y0 = max(0.0, x - dw), max(0.0, y - dh)
            x1, y1 = min(1.0, x + w + dw), min(1.0, y + h + dh)
            x, y, w, h = x0, y0, x1 - x0, y1 - y0
        out.append((x, y, w, h))
    return out


def _caixa_rumo(tr: list, cx: list, fim: bool, dur: float) -> tuple:
    """1.7.3: caixa parada da ponta (antes da 1ª / depois da última detecção) somada à mesma caixa deslocada pelo
    rumo que a placa levava (velocidade das detecções da ponta, ~0,6 s), por até `dur` s e no máximo 1 caixa: se ela
    continua se mexendo sem ser vista, a beirada não escapa."""
    x, y, w, h = (cx[-1] if fim else cx[0])
    if len(tr) < 2 or dur <= 0:
        return x, y, w, h
    if fim:
        b_ = tr[-1]
        a_ = next((d for d in reversed(tr[:-1]) if b_["t"] - d["t"] >= 0.3), tr[-2])
    else:
        a_ = tr[0]
        b_ = next((d for d in tr[1:] if d["t"] - a_["t"] >= 0.3), tr[1])
    dt = max(b_["t"] - a_["t"], 1e-3)
    vx, vy = (_centro(b_)[0] - _centro(a_)[0]) / dt, (_centro(b_)[1] - _centro(a_)[1]) / dt
    if not fim:
        vx, vy = -vx, -vy               # para trás no tempo: a placa estava do lado de onde veio
    dx = max(-w, min(w, vx * dur))
    dy = max(-h, min(h, vy * dur))
    x0, y0 = max(0.0, x + min(dx, 0.0)), max(0.0, y + min(dy, 0.0))
    x1, y1 = min(1.0, x + w + max(dx, 0.0)), min(1.0, y + h + max(dy, 0.0))
    return x0, y0, x1 - x0, y1 - y0


def _caixa_saindo(tr: list, ult: tuple) -> tuple:
    """Caixa para segurar uma placa que sai pela borda: a última, 60% mais alta e 30% mais larga, somada à mesma caixa
    deslocada pelo rumo das últimas detecções (no máximo 1,5 caixa), dentro do quadro."""
    x, y, w, h = ult
    vx = vy = 0.0
    if len(tr) >= 2:
        a, b = tr[-2], tr[-1]
        dt = max(b["t"] - a["t"], 1e-3)
        vx, vy = (_centro(b)[0] - _centro(a)[0]) / dt * 0.7, (_centro(b)[1] - _centro(a)[1]) / dt * 0.7
    vx = max(-1.5 * w, min(1.5 * w, vx))
    vy = max(-1.5 * h, min(1.5 * h, vy))
    x0, y0 = x - 0.15 * w + min(vx, 0.0), y - 0.3 * h + min(vy, 0.0)
    x1, y1 = x + 1.15 * w + max(vx, 0.0), y + 1.3 * h + max(vy, 0.0)
    x0, y0, x1, y1 = max(0.0, x0), max(0.0, y0), min(1.0, x1), min(1.0, y1)
    return x0, y0, x1 - x0, y1 - y0


def _folga(x, y, w, h, folga):
    fx, fy = w * folga[0], h * folga[1]
    x0, y0 = max(0.0, x - fx), max(0.0, y - fy)
    return x0, y0, min(1.0, x + w + fx) - x0, min(1.0, y + h + fy) - y0


def trilhas(dets: list, passo: float = 1.0, iou_min: float = 0.15, seguir=None, cortes=()) -> list:
    """Detecções do detector simples -> caixas com tempo (ver montar_trilhas). `passo`/`iou_min`: compatibilidade."""
    return montar_trilhas(dets, NOTA_FORTE, FOLGA_CV, seguir=seguir, cortes=cortes)


def estender_pontas(trs: list, extra: float = ANTES_DEPOIS) -> list:
    """Estica para trás a 1ª caixa e para a frente a última de cada placa (caixas seguidas no mesmo lugar são a
    mesma placa): o borrão começa antes da placa ficar legível e não some antes dela sair."""
    out = [dict(t) for t in trs]
    for t in out:
        if t.get("estendida"):           # montar_trilhas já pôs as pontas
            continue
        if int(t.get("n_placa") or t.get("n") or 0) < MIN_SEGUIDAS:   # detecção solta (só se muito forte): sem esticar
            continue
        caixa = (t["x"], t["y"], t["w"], t["h"])
        antes = any(o is not t and o["fim"] >= t["inicio"] - 1.0 and o["inicio"] < t["inicio"]
                    and _iou(caixa, (o["x"], o["y"], o["w"], o["h"])) >= 0.05 for o in out)
        depois = any(o is not t and o["inicio"] <= t["fim"] + 1.0 and o["fim"] > t["fim"]
                     and _iou(caixa, (o["x"], o["y"], o["w"], o["h"])) >= 0.05 for o in out)
        if not antes:
            t["inicio"] = round(max(t["inicio"] - extra, 0.0), 3)
        if not depois:
            t["fim"] = round(t["fim"] + extra, 3)
    return out


def detectar_ia(caminho: str, inicio: float, fim: float, inf=None, trocas: list | None = None) -> tuple:
    """Detector melhor (placas_ia, se baixado): a cada 5 quadros, no tamanho que o modelo usa. (dets, fps)."""
    from . import placas_ia   # noqa: PLC0415
    inf = inf or midia.info(caminho)
    dur = max(0.0, min(float(fim), inf.duracao or float(fim)) - float(inicio))
    fps = inf.fps or 30.0
    if dur <= 0.05:
        return [], fps
    sess = placas_ia.sessao_atual()
    lw, lh = (placas_ia.ENTRADA if inf.largura >= inf.altura else placas_ia.ENTRADA[::-1])
    r = min(lw / inf.largura, lh / inf.altura, 1.0)
    w, h = max(int(inf.largura * r) // 2 * 2, 2), max(int(inf.altura * r) // 2 * 2, 2)
    dets = _ler(caminho, float(inicio), dur, fps / placas_ia.PASSO_QUADROS, inf,
                lambda img: placas_ia.detectar_quadro(img, sess), (w, h), trocas=trocas)
    return dets, fps


def detector_em_uso() -> str:
    """"ia-s"/"ia-n" quando o detector melhor está baixado e ligado; senão "cv" (o simples, só OpenCV)."""
    try:
        from . import placas_ia   # noqa: PLC0415
        if placas_ia.ligado():
            return f"ia-{placas_ia.instalado()}"
    except Exception:  # noqa: BLE001
        pass
    return "cv"


# 1.7.4: versão do cache de placas (CACHE/placas/<chave>.v<N>.json). Subir quando a busca muda (o cache antigo vira
# sobra e é apagado por limpar_caches_antigos). 10: a placa grande, perto da câmera, também é procurada.
VERSAO_CACHE = 10
SOBRA_DIAS = 30.0             # cache SEM versão no nome (1.7.3 e antes): apagado se ninguém usou há 30 dias (no
                              # Windows a data do último acesso costuma não ser atualizada: 7 dias era pouco)
_NOME_CACHE = None


def limpar_caches_antigos(agora: float | None = None, maximo: int = 5000) -> int:
    """1.7.4 (crítico): apaga com segurança o cache de placas que não vale mais (versões antigas, ex.: o v8 da 1.7.2,
    que ficava no disco para sempre). Só mexe em CACHE/placas, só em arquivo comum com o nome exato do cache
    (<20 hex>[.v<N>].json; nada de pasta, atalho ou outro arquivo), e:
    - com versão no nome diferente da atual: apaga;
    - sem versão no nome (1.7.3 e antes): apaga só se ninguém usou há SOBRA_DIAS dias (serve a quem voltar de versão).
    Nunca falha (erro = deixa o arquivo). Devolve quantos apagou."""
    import re   # noqa: PLC0415
    import stat as st_   # noqa: PLC0415
    import time   # noqa: PLC0415
    global _NOME_CACHE
    if _NOME_CACHE is None:
        _NOME_CACHE = re.compile(r"[0-9a-f]{20}(?:\.v(\d{1,4}))?\.json")
    agora = time.time() if agora is None else float(agora)
    pasta = config.CACHE / "placas"
    n = 0
    try:
        itens = list(os.scandir(pasta))
    except OSError:
        return 0
    for e in itens[: max(int(maximo), 0)]:
        m = _NOME_CACHE.fullmatch(e.name)
        if not m:
            continue
        try:
            info = os.lstat(e.path)
            if not st_.S_ISREG(info.st_mode):           # atalho, pasta ou outra coisa: nunca
                continue
            if m.group(1) is not None:
                velho = int(m.group(1)) != VERSAO_CACHE
            else:
                velho = agora - max(info.st_mtime, info.st_atime) > SOBRA_DIAS * 86400
            if velho:
                os.unlink(e.path)
                n += 1
        except OSError:
            continue
    return n


def placas_do_trecho(caminho: str, inicio: float, fim: float, passo: float | None = None, inf=None,
                     cortes=(), seguir_em: tuple | None = None, com_trocas: bool = False) -> list:
    """trilhas(detectar(...)) com cache em disco (o mesmo trecho não é lido duas vezes: prévia e render final).
    Com o detector melhor baixado e ligado (placas_ia), usa ele; se ele falhar, cai no simples.
    1.7.3: `cortes` = instantes onde começa um trecho de verdade dentro de [inicio, fim] (lidos com mais cuidado; a
    placa confirmada perto deles é borrada desde eles). Toda placa confirmada é seguida pela aparência para trás e
    para frente (seguir_trilha).
    Destaq Cut (vídeo analisado em pedaços): `seguir_em` = (de, ate) até onde a placa é seguida, além de [inicio, fim];
    `com_trocas` = troca de câmera dentro do vídeo conta como começo de trecho."""
    detector = detector_em_uso()
    if passo is None:
        passo = PASSO_CV if detector == "cv" else 1.0
    cortes = tuple(sorted({round(float(c), 2) for c in cortes or ()}))
    try:
        st = os.stat(caminho)
        chave = hashlib.sha1(f"{caminho}|{st.st_size}|{int(st.st_mtime)}|{float(inicio):.2f}|{float(fim):.2f}|"
                             f"{passo}|{detector}|{cortes}|v{VERSAO_CACHE}{f'|{seguir_em}|{com_trocas}' if seguir_em or com_trocas else ''}"
                             .encode()).hexdigest()[:20]
    except OSError:
        return []
    pasta = config.CACHE / "placas"
    arq = pasta / f"{chave}.v{VERSAO_CACHE}.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    lido = {"inf": inf}
    trocas = [] if com_trocas else None

    def seguir_lote(trs):
        if lido["inf"] is None:
            lido["inf"] = midia.info(caminho)
        i_ = lido["inf"]
        de, ate = seguir_em or (inicio, fim)
        return seguir_trilhas(caminho, i_, trs, float(de), min(float(ate), i_.duracao or float(ate)),
                              (*cortes, *(trocas or ())))

    def seguir(tr):
        return seguir_lote([tr])[0]
    seguir.lote = seguir_lote

    _GUARDA.q = {"caminho": caminho, "t": {}}
    try:
        res, caiu = _placas_sem_cache(caminho, inicio, fim, passo, inf, cortes, detector, seguir, trocas)
    finally:
        _GUARDA.q = None
    if caiu:
        return res              # caiu no simples: não guarda no cache do detector melhor
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        config.gravar_atomico(arq, json.dumps(res))
    except OSError:
        pass
    return res


def _placas_sem_cache(caminho, inicio, fim, passo, inf, cortes, detector, seguir, trocas=None):
    res = None
    if detector != "cv":
        try:
            from . import placas_ia   # noqa: PLC0415
            dets, fps = detectar_ia(caminho, inicio, fim, inf, **({} if trocas is None else {"trocas": trocas}))
            res = placas_ia.trilhas(dets, fps, seguir=seguir, cortes=(*cortes, *(trocas or ())))
        except Exception as e:  # noqa: BLE001  (modelo com problema: o simples resolve, e o próximo uso tenta de novo)
            from . import vcredist   # noqa: PLC0415  (1.6.1: DLL do Visual C++ faltando)
            dica = vcredist.mensagem_dll(e, "o detector de placas melhor")
            print(f"[placas] detector melhor falhou ({dica or e}); usando o simples", flush=True)
            res = None
    if res is None:
        dets = detectar(caminho, inicio, fim, passo, inf, densos=cortes,
                        **({} if trocas is None else {"trocas": trocas}))
        res = trilhas(dets, passo, seguir=seguir, cortes=(*cortes, *(trocas or ())))
        return res, detector != "cv"
    return res, False
