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
import json
import os
import threading

import numpy as np

from . import config, midia, placas_tela

LARGURA = 960
PROPORCAO = (2.0, 6.2)        # largura / altura do retângulo da placa (Mercosul 40x13 cm ≈ 3,1)
LARG_FRAC = (0.025, 0.40)     # largura da placa em fração do quadro
ALT_FRAC = 0.12               # altura máxima (fração do quadro): acima disso é quase sempre texto de tela
# 1.7.4 (crítico visual): em 960 px a busca só junta as letras de placa de até ~12-16% da largura do quadro (~300 px em
# 1080p deitado, ~160-200 em pé). A placa que já começa GRANDE na tela (parado atrás de um carro, o próprio carro em close)
# nunca era achada e saía nítida. A mesma busca roda também na imagem reduzida; ali só vale nota alta (placa de verdade
# dá 0,93-1,00): é o que segura o texto de celular, letreiro e afins
# DESLIGADA na 1.7.4: em filmagem de verdade ela tomou para-brisa, celular e lataria por placa e borrou até 67% da tela (5 de 14
# vídeos). O detector melhor (placas_ia) continua achando a placa grande. Só religar provando em vídeo real, com letras soltas
ESCALAS_GRANDE = ()
GRANDE_FRAC = (0.85, 0.30)    # largura e altura máximas da placa nessas escalas
NOTA_GRANDE = 0.90
MOLDURA_CHEIA = 70            # % do lado que tem de estar escuro: a outra linha de um letreiro cobre só metade (as letras), a moldura cobre tudo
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
# 1.8.1 (print da dona): a tela do celular no suporte ficava coberta por borrões enormes. A trilha FRACA (nenhuma nota
# forte) e sem nenhuma leitura de letra de placa (placas_tela) continua borrada onde o detector a viu, mas não ganha as
# pontas longas nem é seguida por até 20 s; a que tem cara de tela sai. A caixa parada das pontas tem teto de tamanho
PONTA_FRACA = 0.6             # s de borrão antes da 1ª e depois da última detecção da trilha fraca
SEGUIR_FRACA = 2.0            # s que a trilha fraca é seguida para cada lado...
SEGUIR_BRILHO = 0.8           # ...e a que só mostra traço muito claro em fundo escuro (painel, janela de noite)
N_FIRME = (6, 12)             # detecções que fazem a trilha sem leitura valer como firme (detector melhor, simples)
LARG_LEGIVEL = 0.10           # largura (fração do quadro) em que a letra de uma placa sempre se separa na leitura
NOTA_TELA = 0.80              # nota do detector melhor a partir da qual nem a leitura de "tela" tira a placa
FLUXO_MAX = 2.5               # s que a placa firme é levada só pelo movimento do carro em volta dela (reflexo, tremido e
                              # giro mudam a cara da placa e a comparação falha; antes a caixa parava e a placa saía dela)
FLUXO_FOLGA = 0.25            # ...com a caixa crescendo até isso para cada lado enquanto não há certeza
FOLGA_TETO = (0.07, 0.06)     # a folga da caixa existe por causa do movimento: em fração do quadro ela não passa disso (caixa de
                              # metade da tela ganhava 15% de cada lado e virava a tela toda)
RUMO_MAX = 0.6                # a ponta parada cresce no máximo isso (em caixas) para o lado do movimento
SAINDO_MAX = 0.8              # idem para a placa saindo pela borda do quadro (era 1,5 caixa)
RAIO_IA = 0.5                 # s em volta em que o detector melhor compara o tamanho da placa (o simples: 1,5 s)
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
        if not encosta and (lado.size == 0 or float(np.percentile(lado, MOLDURA_CHEIA, axis=1).min()) > limite):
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


def _atraso(inf, fps_leitura: float) -> float:
    """1.8.1: o filtro fps do FFmpeg entrega, no instante k/fps, o ÚLTIMO quadro que arredonda para k, e não o primeiro:
    lendo 1 a cada 5 quadros, o quadro "de t" é o de t + 2 quadros. A caixa ficava 0,07 s atrasada (a placa em movimento
    aparecia deslocada nela). Devolve quanto somar ao instante para ele ser o do quadro lido."""
    fps = float(getattr(inf, "fps", 0) or 30.0)
    passo = int(round(fps / max(float(fps_leitura), 1e-6)))
    return max(passo - 1, 0) // 2 / fps if fps < 200 else 0.0


def _ler(caminho: str, inicio: float, dur: float, fps_leitura: float, inf, achar, reduzir=None, justa: bool = True) -> list:
    """Lê os quadros de [inicio, inicio+dur] e roda `achar(img) -> [(x, y, w, h, nota)]` em pixels do quadro lido.
    Devolve [{t, x, y, w, h, nota, rosto, cara}] em frações; `rosto` = a caixa cai em cima de um rosto (marcado, não
    tirado: quem decide é a trilha, ver montar_trilhas); `cara` = o que as letras parecem (placas_tela.cara, com `justa` = a
    caixa é a do detector simples)."""
    from . import rostos   # noqa: PLC0415  (leitor de quadros já girado como aparece na tela)
    lw, lh = reduzir or (LARGURA, int(LARGURA * inf.altura / max(inf.largura, 1)) // 2 * 2)
    out = []
    guardar = reduzir is None and getattr(_GUARDA, "q", None) is not None
    atraso = _atraso(inf, fps_leitura)
    for t, img in rostos._quadros(caminho, float(inicio), dur, fps_leitura, lw, lh, midia.filtro_sdr(inf)):
        _avisar_leitura(t, dur)
        t = min(float(t) + atraso, float(dur))
        if guardar:
            _guardar(caminho, float(inicio) + float(t), img)
        try:
            caixas = achar(img)
            marcas = perto_do_rosto(caixas, img)
        except Exception:  # noqa: BLE001  (quadro estranho: segue para o próximo)
            caixas, marcas = [], []
        for (x, y, w, h, nota), perto in zip(caixas, marcas):
            try:
                cara = placas_tela.cara(img, (float(x), float(y), float(w), float(h)), justa)
            except Exception:  # noqa: BLE001  (sem a leitura, vale a regra de sempre: borra)
                cara = ""
            out.append({"t": round(float(inicio) + float(t), 3), "x": round(float(x) / lw, 4),
                        "y": round(float(y) / lh, 4), "w": round(float(w) / lw, 4), "h": round(float(h) / lh, 4),
                        "nota": round(float(nota), 3), "rosto": bool(perto), "cara": cara})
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


def detectar(caminho: str, inicio: float, fim: float, passo: float = 1.0, inf=None, densos=()) -> list:
    """Detecções [{t, x, y, w, h, nota, rosto}] (t no vídeo de origem; caixa em fração do quadro).
    1ª leitura a cada `passo` s; onde aparece qualquer candidata, lê de novo ±1,5 s a cada 4 quadros (acompanha a
    placa enquanto a câmera mexe e preenche os buracos entre as leituras). 1.7.3: os primeiros DENSO_INICIO s da
    janela e de cada instante em `densos` (o começo de cada trecho de verdade) também são lidos a cada 4 quadros."""
    inf = inf or midia.info(caminho)
    a = float(inicio)
    b = min(float(fim), inf.duracao or float(fim))
    if b - a <= 0.05:
        return []
    out = _ler(caminho, a, b - a, 1.0 / max(passo, 0.2), inf, detectar_quadro)
    fps_denso = (inf.fps or 30.0) / PASSO_DENSO_Q
    if fps_denso > 1.0 / max(passo, 0.2):
        # o mesmo quadro lido nas duas passadas não conta duas vezes (os instantes diferem por milésimos)
        perto = 0.5 / (inf.fps or 30.0)
        vistos = sorted({d["t"] for d in out})
        js = _janelas(out, JANELA_DENSA, a, b) if out else []
        for c in [a, *[float(x) for x in densos or ()]]:
            if a <= c < b:
                js.append([c, min(b, c + DENSO_INICIO)])
        for x0, x1 in _juntar_janelas(js):
            if x1 - x0 <= 0.02:
                continue
            novas = []
            for d in _ler(caminho, x0, x1 - x0, fps_denso, inf, detectar_quadro):
                if all(abs(d["t"] - v) > perto for v in vistos):
                    novas.append(d)
            vistos.extend({d["t"] for d in novas})
            out.extend(novas)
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
    atraso = _atraso(inf, fps)
    for t, img in rostos._quadros(caminho, float(x0), float(x1 - x0), fps, lw, lh, midia.filtro_sdr(inf)):
        out.append((round(float(x0) + min(float(t) + atraso, float(x1 - x0)), 3), cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)))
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


def _levar(antes, agora, caixa: tuple):
    """1.8.1: para onde foi a `caixa` (frações) de um quadro cinza ao outro, pelo movimento dos pontos dela e do que está em
    volta (a traseira do carro anda junto com a placa). None se os pontos não concordam. Tenta com mais e com menos em
    volta: longe da placa entram o chão, a pessoa e outro carro, que se mexem de outro jeito."""
    for volta in ((0.6, 1.2), (0.3, 0.6), (0.9, 2.2)):
        r = _levar_com(antes, agora, caixa, *volta)
        if r is not None:
            return r
    return None


def _levar_com(antes, agora, caixa: tuple, ex: float, ey: float):
    cv2 = _cv()
    H, W = antes.shape[:2]
    x, y, w, h = caixa
    mx, my = max(ex * w, 20 / W), max(ey * h, 20 / H)
    x0, y0 = max(int((x - mx) * W), 0), max(int((y - my) * H), 0)
    x1, y1 = min(int((x + w + mx) * W) + 1, W), min(int((y + h + my) * H) + 1, H)
    if x1 - x0 < 16 or y1 - y0 < 12:
        return None
    masc = np.zeros((H, W), np.uint8)
    masc[y0:y1, x0:x1] = 255
    p0 = cv2.goodFeaturesToTrack(antes, 120, 0.01, 4, mask=masc)
    if p0 is None or len(p0) < 10:
        return None
    lk = {"winSize": (25, 25), "maxLevel": 4}
    p1, ok1, _ = cv2.calcOpticalFlowPyrLK(antes, agora, p0, None, **lk)
    volta, ok2, _ = cv2.calcOpticalFlowPyrLK(agora, antes, p1, None, **lk)
    bons = (ok1.ravel() == 1) & (ok2.ravel() == 1) & (np.abs(volta - p0).reshape(-1, 2).max(axis=1) < 1.5)
    if bons.sum() < 10 or bons.sum() < 0.12 * len(p0):
        return None
    m, dentro = cv2.estimateAffinePartial2D(p0[bons], p1[bons], method=cv2.RANSAC, ransacReprojThreshold=4.0)
    if m is None or dentro.sum() < 9 or dentro.mean() < 0.4:
        return None
    esc = float(np.hypot(m[0, 0], m[1, 0]))
    if not 0.8 <= esc <= 1.25:
        return None
    cx, cy = m @ np.array([(x + w / 2) * W, (y + h / 2) * H, 1.0])
    nw, nh = w * esc, h * esc
    nx, ny = cx / W - nw / 2, cy / H - nh / 2
    return (nx, ny, nw, nh) if nx + nw > 0.01 and ny + nh > 0.01 and nx < 0.99 and ny < 0.99 else None


class _Lado:
    """Um lado (para trás ou para frente) de uma trilha sendo seguida pela aparência."""
    __slots__ = ("t_ref", "caixa", "limite", "modelo", "falhas", "out", "nota", "ultimo", "fim", "img", "visto", "firme")

    def __init__(self, d: dict, limite: float, nota: float, firme: bool = False):
        self.t_ref = float(d["t"])
        self.caixa = (d["x"], d["y"], d["w"], d["h"])
        self.limite, self.nota = float(limite), nota
        self.modelo, self.falhas, self.out, self.ultimo, self.fim = None, 0, [], None, False
        # quadro anterior, instante em que a aparência bateu pela última vez, e se pode ser levada pelo movimento
        self.img, self.visto, self.firme = None, self.t_ref, firme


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
    certa = nt >= SEGUIR_REFAZ
    if lado.firme and not certa and lado.img is not None and abs(t - lado.visto) <= FLUXO_MAX:
        # a aparência bateu mais ou menos (ou nada): o movimento do carro diz melhor onde a placa está
        levada = _levar(lado.img, img, lado.caixa)
        if levada is not None:
            nova, nt = levada, max(nt, SEGUIR_LIMIAR)
    if nt < SEGUIR_LIMIAR:
        lado.falhas += 1
        if lado.falhas > SEGUIR_FALHAS:
            lado.fim = True
        return                       # o movimento é medido desde o último quadro em que se sabia onde ela estava
    lado.falhas = 0
    lado.caixa, lado.img = nova, img
    if certa:
        lado.visto = t
    x, y, w, h = nova
    if lado.firme:                   # quanto mais tempo sem certeza, mais folga (até FLUXO_FOLGA de cada lado)
        f = FLUXO_FOLGA * min(abs(t - lado.visto) / FLUXO_MAX * 2, 1.0)
        fx, fy = min(f * w, FOLGA_TETO[0]), min(f * h, FOLGA_TETO[1])
        x, y, w, h = x - fx, y - fy, w + 2 * fx, h + 2 * fy
    x0, y0, x1, y1 = max(x, 0.0), max(y, 0.0), min(x + w, 1.0), min(y + h, 1.0)
    if x1 - x0 < 0.004 or y1 - y0 < 0.004:          # saiu do quadro
        lado.fim = True
        return
    lado.out.append({"t": round(t, 3), "x": round(x0, 4), "y": round(y0, 4), "w": round(x1 - x0, 4),
                     "h": round(y1 - y0, 4), "nota": lado.nota, "rosto": False, "seguida": True})
    if certa:
        novo = _recorte(img, lado.caixa)
        if novo is not None and float(novo.std()) >= 12.0:
            lado.modelo = novo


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
            l.modelo, l.img = _recorte(img, l.caixa), img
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
        maximo = float(d0.get("seguir_max", SEGUIR_MAX))        # trilha fraca: pouco para cada lado (montar_trilhas)
        perto = _perto_do_inicio(d0, a, cortes) and maximo >= SEGUIR_MAX
        lim0 = a if perto else max(a, float(d0["t"]) - maximo)
        firme = maximo >= SEGUIR_MAX
        tras.append(_Lado(d0, lim0, nota, firme))
        frente.append(_Lado(d1, min(b, float(d1["t"]) + maximo), nota, firme))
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


def _anda(tr: list) -> bool:
    """A trilha atravessa o quadro ou cresce, como a placa de outro carro? Celular no suporte e painel ficam quase parados. É o que separa a
    placa de letra clara (preta, verde, azul) do texto claro da tela escura."""
    if len(tr) < 3 or tr[-1]["t"] - tr[0]["t"] < 0.3:
        return False
    cx, cy = zip(*[_centro(d) for d in tr])
    ws = sorted(d["w"] for d in tr)
    k = max(len(ws) // 10, 0)
    # cresce E anda: o texto de uma tela parada muda de largura sozinho (outra linha), sem sair do lugar
    passeio = max(max(cx) - min(cx), max(cy) - min(cy))
    return passeio >= 0.18 or (passeio >= 0.06 and ws[-1 - k] >= 1.5 * max(ws[k], 1e-6))


def _firmeza(tr: list, forte: float, ia: bool) -> str | None:
    """1.8.1: quanto a trilha confirmada merece o borrão completo.
    None = é tela, painel ou etiqueta de preço: sai. "firme" = regra de sempre (pontas longas, seguida até 20 s).
    "fraca"/"brilho" = na dúvida continua borrada onde foi vista, com pontas curtas. Sem a leitura (`cara` ausente, ex.:
    detecções de fora), é firme. A nota do detector simples não mede certeza: nele só as letras decidem."""
    caras = [d["cara"] for d in tr if d.get("cara") is not None]
    if not caras:
        return "firme"
    maior = max(d["nota"] for d in tr)
    n = {c: caras.count(c) for c in ("placa", "tela", "etiqueta", "brilho")}
    if not ia or maior < NOTA_TELA:
        sete = caras.count("tela7")
        n["tela"] += sete
        if n["tela"] > n["placa"] and 3 * n["etiqueta"] < len(caras):
            # placa de letra clara: 7 letras na maioria das leituras (carro parado ou o da frente quase não sai do lugar). Sem as 7, o texto que
            # atravessa o quadro (celular na mão) fica com o borrão justo: na dúvida, borra
            if 2 * sete >= n["tela"]:
                return "firme" if sete >= 3 else "fraca"
            if _anda(tr) or (sete and len(tr) >= N_FIRME[0 if ia else 1]):      # à noite ou longe, as 7 só se leem de vez em quando
                return "fraca"
        if n["tela"] > n["placa"] or n["etiqueta"] > n["placa"] or (n["etiqueta"] and 3 * n["etiqueta"] >= len(caras)):
            return None
        if ia and not n["placa"] and 2 * sum(d["w"] > placas_tela.GRANDE_LARG for d in tr) >= len(tr):
            return None                       # enche a tela e não tem letra nenhuma: janela, persiana
    if not ia and not n["placa"] and float(np.median([d["w"] for d in tr])) >= LARG_LEGIVEL:
        return None                           # o simples só aponta o que tem "letras": deste tamanho daria para lê-las
    if n["placa"] or (ia and maior >= forte):
        return "firme"
    if 2 * n["brilho"] >= len(caras):
        return "brilho"
    return "firme" if len(tr) >= N_FIRME[0 if ia else 1] else "fraca"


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
      de onde a placa vinha / para onde ia (sem "lasca" nítida na beirada quando ela se mexe).
    - 1.8.1: tela de celular, painel e etiqueta de preço saem; trilha fraca tem pontas curtas (ver _firmeza)."""
    boas = [d for d in dets if not (d.get("rosto") and d["nota"] < forte)]
    out = []
    confirmadas = []
    for k, tr in enumerate(_associar(boas)):
        maior = max(d["nota"] for d in tr)
        longe = not all(d.get("rosto") for d in tr)
        if not (len(tr) >= min_n or (len(tr) >= min_n_forte and maior >= forte and longe)
                or (maior >= solo and longe)):
            continue
        firmeza = _firmeza(tr, forte, fonte == "ia")
        if firmeza is None:
            continue
        if firmeza != "firme":
            tr = [dict(d, seguir_max=SEGUIR_BRILHO if firmeza == "brilho" else SEGUIR_FRACA) for d in tr]
        confirmadas.append((k, tr))
    if seguir is not None and confirmadas:
        # 1.7.3 (F1): seguir.lote segue todas as trilhas de uma vez (uma leitura por janela de tempo)
        lote = getattr(seguir, "lote", None)
        seguidas = lote([tr for _, tr in confirmadas]) if lote else [seguir(tr) for _, tr in confirmadas]
        confirmadas = [(k, tr) for (k, _), tr in zip(confirmadas, seguidas)]
    for k, tr in confirmadas:
        caixa = expandir or (lambda x, y, w, h: _folga(x, y, w, h, folga))
        cx = _tamanho_da_placa([caixa(d["x"], d["y"], d["w"], d["h"]) for d in tr], [d["t"] for d in tr],
                               **({"raio": RAIO_IA, "lado": 0.5} if fonte == "ia" else {}))
        media = round(float(np.mean([d["nota"] for d in tr])), 3)
        fraca = any("seguir_max" in d for d in tr)
        pedacos = []
        if len(tr) == 1:
            pedacos.append((tr[0]["t"] - segura, tr[0]["t"] + segura, cx[0], tr[0]))
        for j in range(len(tr) - 1):          # de uma detecção à seguinte: caixa que cobre as duas
            a_, b_ = cx[j], cx[j + 1]
            if fraca and tr[j + 1]["t"] - tr[j]["t"] > 0.3:
                pedacos.extend(_caminho(tr[j], tr[j + 1], a_, b_))
                continue
            x0, y0 = min(a_[0], b_[0]), min(a_[1], b_[1])
            x1, y1 = max(a_[0] + a_[2], b_[0] + b_[2]), max(a_[1] + a_[3], b_[1] + b_[3])
            pedacos.append((tr[j]["t"], tr[j + 1]["t"], (x0, y0, x1 - x0, y1 - y0),
                            max(tr[j], tr[j + 1], key=lambda d: d["nota"])))
        # pontas: a caixa da 1ª/última detecção, parada
        if fraca:
            ini = tr[0]["t"] - PONTA_FRACA
            for c in cortes or ():               # já estava lá no começo do trecho: borrada desde ele, como as outras
                if float(c) <= tr[0]["t"] <= float(c) + PONTA_FRACA + 1.0:
                    ini = min(ini, float(c))
            pedacos.insert(0, (ini, tr[0]["t"], _caixa_rumo(tr, cx, False, tr[0]["t"] - ini), tr[0]))
        elif _encosta_na_borda(tr[0]):
            # entrando pela borda (meio cortada antes da 1ª detecção): segura mais para trás, na caixa que vem do
            # lado de onde ela entrou (o mesmo cálculo da saída, com a trilha ao contrário)
            pedacos.insert(0, (tr[0]["t"] - SEGURA_BORDA, tr[0]["t"], _caixa_saindo(tr[::-1], cx[0]), tr[0]))
        else:
            ini = tr[0]["t"] - ANTES
            for c in cortes or ():
                if float(c) <= tr[0]["t"] <= float(c) + INICIO_PERTO:
                    ini = min(ini, float(c))
            pedacos.insert(0, (ini, tr[0]["t"], _caixa_rumo(tr, cx, False, tr[0]["t"] - ini), tr[0]))
        if fraca:
            pedacos.append((tr[-1]["t"], tr[-1]["t"] + PONTA_FRACA, _caixa_rumo(tr, cx, True, PONTA_FRACA), tr[-1]))
        elif _encosta_na_borda(tr[-1]):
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


def _caminho(d0: dict, d1: dict, a: tuple, b: tuple) -> list:
    """Trilha fraca com um vão grande entre duas detecções: em vez de uma caixa parada da largura do caminho todo, pedaços
    de ~0,15 s que andam de `a` até `b`, com 15% do deslocamento de folga."""
    t0, t1 = d0["t"], d1["t"]
    n = max(int(np.ceil((t1 - t0) / 0.15)), 1)
    gx = 0.15 * abs((b[0] + b[2] / 2) - (a[0] + a[2] / 2))
    gy = 0.15 * abs((b[1] + b[3] / 2) - (a[1] + a[3] / 2))
    out = []
    for k in range(n):
        p, q = ([a[i] + (b[i] - a[i]) * f for i in range(4)] for f in (k / n, (k + 1) / n))
        x0, y0 = max(min(p[0], q[0]) - gx, 0.0), max(min(p[1], q[1]) - gy, 0.0)
        x1 = min(max(p[0] + p[2], q[0] + q[2]) + gx, 1.0)
        y1 = min(max(p[1] + p[3], q[1] + q[3]) + gy, 1.0)
        out.append((t0 + (t1 - t0) * k / n, t0 + (t1 - t0) * (k + 1) / n, (x0, y0, x1 - x0, y1 - y0),
                    max(d0, d1, key=lambda d: d["nota"])))
    return out


def _tamanho_da_placa(cx: list, ts: list, raio: float = 1.5, lado: float = 1.0) -> list:
    """1.7.3: o detector às vezes acha só parte das letras (caixa curta: "BRA2" sem o "E19") e o resto da placa
    ficava nítido. A placa não muda de tamanho de repente: cada caixa menor que o tamanho típico da placa nos
    `raio` s em volta (a MAIOR caixa vista ali: no sintético o detector acha a placa inteira só em ~1 de cada 6
    leituras) cresce a diferença INTEIRA para cada lado (não se sabe que lado faltou). Borra um pouco a mais, nunca
    a menos; a associação da trilha já não junta caixas com mais que o dobro da largura.
    1.8.1: o detector melhor marca a placa inteira (a diferença é tremido ou a placa chegando perto): nele a comparação é
    só com o que está perto no tempo e cresce metade da diferença de cada lado (`lado` = 0,5), até o tamanho da maior."""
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
        dw = lado * (pw - w) if w < 0.9 * pw else 0.0
        dh = lado * (ph - h) if h < 0.9 * ph else 0.0
        if dw or dh:
            x0, y0 = max(0.0, x - dw), max(0.0, y - dh)
            x1, y1 = min(1.0, x + w + dw), min(1.0, y + h + dh)
            x, y, w, h = x0, y0, x1 - x0, y1 - y0
        out.append((x, y, w, h))
    return out


def _caixa_rumo(tr: list, cx: list, fim: bool, dur: float) -> tuple:
    """1.7.3: caixa parada da ponta (antes da 1ª / depois da última detecção) somada à mesma caixa deslocada pelo
    rumo que a placa levava (velocidade das detecções da ponta, ~0,6 s), por até `dur` s e no máximo RUMO_MAX caixa: se ela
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
    # quem já foi seguida até a ponta parou porque sumiu (e a caixa já tem a folga da dúvida): cresce a metade
    teto = RUMO_MAX / 2 if (tr[-1] if fim else tr[0]).get("seguida") else RUMO_MAX
    dx = max(-teto * w, min(teto * w, vx * dur))
    dy = max(-teto * h, min(teto * h, vy * dur))
    x0, y0 = max(0.0, x + min(dx, 0.0)), max(0.0, y + min(dy, 0.0))
    x1, y1 = min(1.0, x + w + max(dx, 0.0)), min(1.0, y + h + max(dy, 0.0))
    return x0, y0, x1 - x0, y1 - y0


def _caixa_saindo(tr: list, ult: tuple) -> tuple:
    """Caixa para segurar uma placa que sai pela borda: a última, 60% mais alta e 30% mais larga, somada à mesma caixa
    deslocada pelo rumo das últimas detecções (no máximo SAINDO_MAX caixa), dentro do quadro."""
    x, y, w, h = ult
    vx = vy = 0.0
    if len(tr) >= 2:
        a, b = tr[-2], tr[-1]
        dt = max(b["t"] - a["t"], 1e-3)
        vx, vy = (_centro(b)[0] - _centro(a)[0]) / dt * 0.7, (_centro(b)[1] - _centro(a)[1]) / dt * 0.7
    teto = SAINDO_MAX / 2 if tr[-1].get("seguida") else SAINDO_MAX      # ver _caixa_rumo
    vx = max(-teto * w, min(teto * w, vx))
    vy = max(-teto * h, min(teto * h, vy))
    x0, y0 = x - 0.15 * w + min(vx, 0.0), y - 0.3 * h + min(vy, 0.0)
    x1, y1 = x + 1.15 * w + max(vx, 0.0), y + 1.3 * h + max(vy, 0.0)
    x0, y0, x1, y1 = max(0.0, x0), max(0.0, y0), min(1.0, x1), min(1.0, y1)
    return x0, y0, x1 - x0, y1 - y0


def _folga(x, y, w, h, folga):
    fx, fy = min(w * folga[0], FOLGA_TETO[0]), min(h * folga[1], FOLGA_TETO[1])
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


def detectar_ia(caminho: str, inicio: float, fim: float, inf=None) -> tuple:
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
                lambda img: placas_ia.detectar_quadro(img, sess), (w, h), justa=False)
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
# sobra e é apagado por limpar_caches_antigos). 11: tela de celular/painel fora e caixa com teto; 10: a placa grande, perto da câmera, também é procurada.
VERSAO_CACHE = 11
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
                     cortes=()) -> list:
    """trilhas(detectar(...)) com cache em disco (o mesmo trecho não é lido duas vezes: prévia e render final).
    Com o detector melhor baixado e ligado (placas_ia), usa ele; se ele falhar, cai no simples.
    1.7.3: `cortes` = instantes onde começa um trecho de verdade dentro de [inicio, fim] (lidos com mais cuidado; a
    placa confirmada perto deles é borrada desde eles). Toda placa confirmada é seguida pela aparência para trás e
    para frente (seguir_trilha)."""
    detector = detector_em_uso()
    if passo is None:
        passo = PASSO_CV if detector == "cv" else 1.0
    cortes = tuple(sorted({round(float(c), 2) for c in cortes or ()}))
    try:
        st = os.stat(caminho)
        chave = hashlib.sha1(f"{caminho}|{st.st_size}|{int(st.st_mtime)}|{float(inicio):.2f}|{float(fim):.2f}|"
                             f"{passo}|{detector}|{cortes}|v{VERSAO_CACHE}".encode()).hexdigest()[:20]
    except OSError:
        return []
    pasta = config.CACHE / "placas"
    arq = pasta / f"{chave}.v{VERSAO_CACHE}.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    lido = {"inf": inf}

    def seguir_lote(trs):
        if lido["inf"] is None:
            lido["inf"] = midia.info(caminho)
        i_ = lido["inf"]
        return seguir_trilhas(caminho, i_, trs, float(inicio), min(float(fim), i_.duracao or float(fim)), cortes)

    def seguir(tr):
        return seguir_lote([tr])[0]
    seguir.lote = seguir_lote

    _GUARDA.q = {"caminho": caminho, "t": {}}
    try:
        res, caiu = _placas_sem_cache(caminho, inicio, fim, passo, inf, cortes, detector, seguir)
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


def _placas_sem_cache(caminho, inicio, fim, passo, inf, cortes, detector, seguir):
    res = None
    if detector != "cv":
        try:
            from . import placas_ia   # noqa: PLC0415
            dets, fps = detectar_ia(caminho, inicio, fim, inf)
            res = placas_ia.trilhas(dets, fps, seguir=seguir, cortes=cortes)
        except Exception as e:  # noqa: BLE001  (modelo com problema: o simples resolve, e o próximo uso tenta de novo)
            from . import vcredist   # noqa: PLC0415  (1.6.1: DLL do Visual C++ faltando)
            dica = vcredist.mensagem_dll(e, "o detector de placas melhor")
            print(f"[placas] detector melhor falhou ({dica or e}); usando o simples", flush=True)
            res = None
    if res is None:
        res = trilhas(detectar(caminho, inicio, fim, passo, inf, densos=cortes), passo, seguir=seguir, cortes=cortes)
        return res, detector != "cv"
    return res, False
