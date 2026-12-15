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

import numpy as np

from . import config, midia

LARGURA = 960
PROPORCAO = (2.0, 6.2)        # largura / altura do retângulo da placa (Mercosul 40x13 cm ≈ 3,1)
LARG_FRAC = (0.025, 0.40)     # largura da placa em fração do quadro
LETRAS = (5, 9)               # Mercosul e a antiga têm 7 caracteres; folga para hífen/sujeira
NOTA_MIN = 0.45
ANTES_DEPOIS = 1.75           # 1.4.1: a placa é borrada 1,75 s antes da 1ª detecção e depois da última (do 1º quadro)
PASSO_CV = 0.5                # o detector simples lê 2 quadros por segundo (o melhor, a cada 5 quadros)
MIN_SEGUIDAS = 2              # crítico 1.6: uma detecção solta (n=1) é quase sempre falso (volante, cinto, bochecha)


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
    H, W = img.shape[:2]
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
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
        if h < 10 or not (LARG_FRAC[0] * W <= w <= LARG_FRAC[1] * W) or h > 0.12 * H:   # alta demais: texto de tela
            continue
        if not (PROPORCAO[0] <= w / h <= PROPORCAO[1]):
            continue
        # um pouco de margem: o fundo claro da placa em volta das letras
        mx, my = int(w * 0.06), int(h * 0.18)
        x0, y0, x1, y1 = max(x - mx, 0), max(y - my, 0), min(x + w + mx, W), min(y + h + my, H)
        roi = cinza[y0:y1, x0:x1]
        if roi.size == 0:
            continue
        claro = float(np.percentile(roi, 75))
        escuro = float(np.percentile(roi, 10))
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
    return finais[:4]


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


def detectar(caminho: str, inicio: float, fim: float, passo: float = 1.0, inf=None) -> list:
    """Detecções [{t, x, y, w, h, nota}] (t no vídeo de origem; caixa em fração do quadro) a cada `passo` s."""
    from . import rostos   # noqa: PLC0415  (leitor de quadros já girado como aparece na tela)
    inf = inf or midia.info(caminho)
    dur = max(0.0, min(float(fim), inf.duracao or float(fim)) - float(inicio))
    if dur <= 0.05:
        return []
    alt = int(LARGURA * inf.altura / max(inf.largura, 1)) // 2 * 2
    pre = midia.filtro_sdr(inf)
    out = []
    for t, img in rostos._quadros(caminho, float(inicio), dur, 1.0 / max(passo, 0.2), LARGURA, alt, pre):
        _avisar_leitura(t, dur)
        try:
            caixas = fora_do_rosto(detectar_quadro(img), img)
        except Exception:  # noqa: BLE001  (quadro estranho: segue para o próximo)
            caixas = []
        for x, y, w, h, nota in caixas:
            out.append({"t": round(float(inicio) + t, 2), "x": round(x / LARGURA, 4), "y": round(y / alt, 4),
                        "w": round(w / LARGURA, 4), "h": round(h / alt, 4), "nota": nota})
    return out


def trilhas(dets: list, passo: float = 1.0, iou_min: float = 0.15) -> list:
    """Junta detecções seguidas no mesmo lugar: [{inicio, fim, x, y, w, h, nota, n, t}] (caixa que cobre todas,
    com 15% de folga; o tempo vai meio passo para cada lado)."""
    grupos = []
    for d in sorted(dets, key=lambda d: d["t"]):
        caixa = (d["x"], d["y"], d["w"], d["h"])
        for g in grupos:
            if d["t"] - g["ult"] <= passo * 2.5 and _iou(caixa, g["caixa_ult"]) >= iou_min:
                g["dets"].append(d)
                g["ult"], g["caixa_ult"] = d["t"], caixa
                break
        else:
            grupos.append({"dets": [d], "ult": d["t"], "caixa_ult": caixa})
    out = []
    for g in grupos:
        ds = g["dets"]
        if len(ds) < MIN_SEGUIDAS:           # detecção solta: falso quase sempre (e virava 4 s de borrão parado)
            continue
        x0 = min(d["x"] for d in ds)
        y0 = min(d["y"] for d in ds)
        x1 = max(d["x"] + d["w"] for d in ds)
        y1 = max(d["y"] + d["h"] for d in ds)
        fx, fy = (x1 - x0) * 0.15, (y1 - y0) * 0.15
        x0, y0, x1, y1 = max(0.0, x0 - fx), max(0.0, y0 - fy), min(1.0, x1 + fx), min(1.0, y1 + fy)
        melhor = max(ds, key=lambda d: d["nota"])
        out.append({"inicio": round(max(ds[0]["t"] - passo / 2 - ANTES_DEPOIS, 0.0), 2),
                    "fim": round(ds[-1]["t"] + passo / 2 + ANTES_DEPOIS, 2),
                    "x": round(x0, 4), "y": round(y0, 4), "w": round(x1 - x0, 4), "h": round(y1 - y0, 4),
                    "nota": round(float(np.mean([d["nota"] for d in ds])), 3), "n": len(ds), "t": melhor["t"]})
    return out


def estender_pontas(trs: list, extra: float = ANTES_DEPOIS) -> list:
    """Estica para trás a 1ª caixa e para a frente a última de cada placa (caixas seguidas no mesmo lugar são a
    mesma placa): o borrão começa antes da placa ficar legível e não some antes dela sair."""
    out = [dict(t) for t in trs]
    for t in out:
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
    from . import placas_ia, rostos   # noqa: PLC0415
    inf = inf or midia.info(caminho)
    dur = max(0.0, min(float(fim), inf.duracao or float(fim)) - float(inicio))
    fps = inf.fps or 30.0
    if dur <= 0.05:
        return [], fps
    sess = placas_ia.sessao_atual()
    lw, lh = (placas_ia.ENTRADA if inf.largura >= inf.altura else placas_ia.ENTRADA[::-1])
    r = min(lw / inf.largura, lh / inf.altura, 1.0)
    w, h = max(int(inf.largura * r) // 2 * 2, 2), max(int(inf.altura * r) // 2 * 2, 2)
    out = []
    for t, img in rostos._quadros(caminho, float(inicio), dur, fps / placas_ia.PASSO_QUADROS, w, h,
                                  midia.filtro_sdr(inf)):
        _avisar_leitura(t, dur)
        for x, y, bw, bh, nota in fora_do_rosto(placas_ia.detectar_quadro(img, sess), img):
            out.append({"t": round(float(inicio) + t, 3), "x": x / w, "y": y / h, "w": bw / w, "h": bh / h,
                        "nota": nota})
    return out, fps


def detector_em_uso() -> str:
    """"ia-s"/"ia-n" quando o detector melhor está baixado e ligado; senão "cv" (o simples, só OpenCV)."""
    try:
        from . import placas_ia   # noqa: PLC0415
        if placas_ia.ligado():
            return f"ia-{placas_ia.instalado()}"
    except Exception:  # noqa: BLE001
        pass
    return "cv"


def placas_do_trecho(caminho: str, inicio: float, fim: float, passo: float | None = None, inf=None) -> list:
    """trilhas(detectar(...)) com cache em disco (o mesmo trecho não é lido duas vezes: prévia e render final).
    Com o detector melhor baixado e ligado (placas_ia), usa ele; se ele falhar, cai no simples."""
    detector = detector_em_uso()
    if passo is None:
        passo = PASSO_CV if detector == "cv" else 1.0
    try:
        st = os.stat(caminho)
        chave = hashlib.sha1(f"{caminho}|{st.st_size}|{int(st.st_mtime)}|{float(inicio):.2f}|{float(fim):.2f}|"
                             f"{passo}|{detector}|v4".encode()).hexdigest()[:20]
    except OSError:
        return []
    pasta = config.CACHE / "placas"
    arq = pasta / f"{chave}.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    res = None
    if detector != "cv":
        try:
            from . import placas_ia   # noqa: PLC0415
            dets, fps = detectar_ia(caminho, inicio, fim, inf)
            res = estender_pontas(placas_ia.trilhas(dets, fps))
        except Exception as e:  # noqa: BLE001  (modelo com problema: o simples resolve, e o próximo uso tenta de novo)
            print(f"[placas] detector melhor falhou ({e}); usando o simples", flush=True)
            res = None
    if res is None:
        if detector != "cv":           # caiu no simples: não guarda no cache do detector melhor
            return trilhas(detectar(caminho, inicio, fim, passo, inf), passo)
        res = trilhas(detectar(caminho, inicio, fim, passo, inf), passo)
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        config.gravar_atomico(arq, json.dumps(res))
    except OSError:
        pass
    return res
