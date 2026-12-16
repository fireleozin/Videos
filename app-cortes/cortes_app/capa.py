"""Capa (miniatura .jpg) da edição completa escolhida num quadro forte, sem legenda (1.6.2).

Antes, o …_reels.jpg (e o .jpg do vídeo longo) era o quadro de 1 s do vídeo PRONTO: quase sempre o começo, com a
legenda queimada por cima. Agora o app olha alguns momentos do vídeo ORIGINAL (antes da legenda, já convertido de
HDR para SDR com midia.sdr_do_arquivo) e escolhe o melhor:
- tem rosto (o maior rosto ganha; capa sem gente vale menos);
- nítido (variância do Laplaciano: quadro tremido/borrado perde);
- o momento mais animado (volume da fala por perto) e o "momento_thumbnail" do roteiro, quando existe, ganha bônus;
- nunca um quadro escuro (câmera tapada, túnel).
Na versão em pé (9:16) de um vídeo deitado, o recorte segue o rosto. Qualquer erro: volta ao quadro de antes.

Privacidade (bloqueio do agente de premissas, 1.6.2): o original NÃO tem os desfoques do render. Por isso um momento só
vira capa se for SEGURO: fora de qualquer janela de desfoque do próprio render (editor_render.areas_borrar: placas do
detector com cache, desfoques à mão como a tela do app de corrida), sem placa no próprio quadro (placas.detectar_quadro)
e, fora das cenas encenadas, com no máximo 1 rosto (passageiro nunca vira capa). Nenhum seguro: devolve None e o
pipeline usa o quadro do vídeo PRONTO (já borrado), como antes.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import midia

N_CANDIDATOS = 10
LARG_ANALISE = 960          # placa pequena precisa de resolução para o detector achar
FOLGA_DESFOQUE = 0.6        # s antes e depois de cada janela de desfoque também ficam de fora


def _trecho_de(item: dict, vid: str, t: float) -> tuple | None:
    for tr in item.get("trechos") or []:
        try:
            a, b = float(tr["inicio"]), float(tr["fim"])
        except (KeyError, TypeError, ValueError):
            continue
        if tr.get("video") == vid and a <= t <= b:
            return a, b
    return None


def dentro_de_desfoque(item: dict, cfg: dict, vid: str, src: str, t: float) -> bool:
    """O instante t cai numa área que o render borra (placa, desfoque à mão) ou não dá para saber -> True."""
    from . import editor_render
    ab = _trecho_de(item, vid, t)
    if ab is None:
        return True
    a, b = ab
    try:
        areas = editor_render.areas_borrar(item, cfg or {}, vid, src, midia.info(str(src)), a, b)
    except Exception:  # noqa: BLE001  (sem saber o que é borrado: não arrisca)
        return True
    rel = t - a
    for ar in areas:
        t0, t1 = ar.get("t0"), ar.get("t1")
        if t0 is None or t1 is None:            # área no trecho todo
            return True
        if float(t0) - FOLGA_DESFOQUE <= rel <= float(t1) + FOLGA_DESFOQUE:
            return True
    return False


def _tem_placa(img) -> bool:
    try:
        from . import placas
        return bool(placas.detectar_quadro(img))
    except Exception:  # noqa: BLE001  (detector com problema: não arrisca)
        return True


def _candidatos(item: dict, videos: dict, n: int = N_CANDIDATOS) -> list:
    """[(vídeo, t, bônus)] espalhados pelos trechos (o miolo de cada um, longe das pontas)."""
    trechos = [t for t in item.get("trechos") or [] if t.get("video") in videos]
    out = []
    m = item.get("momento_thumbnail") or {}
    if m.get("video") in videos:
        try:
            out.append((m["video"], (float(m["inicio"]) + float(m["fim"])) / 2, 0.15))
        except (KeyError, TypeError, ValueError):
            pass
    pedacos = []
    for t in trechos:
        try:
            a, b = float(t["inicio"]), float(t["fim"])
        except (KeyError, TypeError, ValueError):
            continue
        if b - a >= 1.0:
            pedacos.append((t["video"], a, b))
    total = sum(b - a for _v, a, b in pedacos)
    if total <= 0:
        return out
    passo = total / (n + 1)
    alvo, acc = passo, 0.0
    for vid, a, b in pedacos:
        while alvo <= acc + (b - a) and len(out) < n + 1:
            t = a + (alvo - acc)
            out.append((vid, min(max(t, a + 0.4), b - 0.4), 0.0))
            alvo += passo
        acc += b - a
    return out


def _quadro(src: str, t: float):
    import cv2
    r = midia.rodar([midia.FFMPEG, "-v", "error", "-ss", f"{max(t, 0):.2f}", "-i", str(src), "-frames:v", "1",
                     *midia.vf_com_sdr(src, f"scale={LARG_ANALISE}:-2"), "-f", "image2pipe", "-vcodec", "png", "-"],
                    timeout=60)
    img = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise RuntimeError("quadro vazio")
    return img


def _energia(src: str, t: float) -> float:
    try:
        x = midia.audio_16k(str(src), max(t - 0.75, 0.0), 1.5)
    except Exception:  # noqa: BLE001
        return -60.0
    if not len(x):
        return -60.0
    return float(20 * math.log10(float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) + 1e-6))


def nota(img, energia_db: float, rostos_max: int | None = None) -> tuple:
    """(nota, centro x do maior rosto 0-1 ou None). Pura: dá para testar com uma imagem qualquer.
    rostos_max: com mais rostos que isso, o quadro não serve (nota -10)."""
    import cv2
    from .rostos import _detectar
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    media = float(g.mean())
    if media < 35 or float(g.std()) < 12:            # escuro ou chapado: nunca vira capa
        return -10.0, None
    nitidez = float(cv2.Laplacian(g, cv2.CV_64F).var())
    nit = min(math.log10(nitidez + 1.0) / 3.0, 1.0)  # ~1000 = bem nítido
    caixas = _detectar(img)
    if rostos_max is not None and len(caixas) > rostos_max:
        return -10.0, None                       # passageiro (ou outra pessoa) na capa: nunca
    rosto, cx = 0.0, None
    if caixas:
        x, _y, w, _h = max(caixas, key=lambda c: c[2] * c[3])
        rosto = min(w / img.shape[1] / 0.25, 1.0)    # rosto ocupando 1/4 da largura = nota cheia
        cx = (x + w / 2) / img.shape[1]
    ener = min(max((energia_db + 45.0) / 30.0, 0.0), 1.0)   # -45 dB (quieto) a -15 dB (animado)
    return 0.45 * (0.4 + 0.6 * rosto if caixas else 0.0) + 0.3 * nit + 0.25 * ener, cx


def escolher(item: dict, videos: dict, n: int = N_CANDIDATOS, cfg: dict | None = None) -> dict | None:
    """{"video", "t", "cx", "nota"} do melhor quadro SEGURO (sem placa, sem área borrada, sem passageiro), ou None."""
    cfg = cfg or {}
    rostos_max = None if cfg.get("cenas_encenadas") else 1
    melhor = None
    for vid, t, bonus in _candidatos(item, videos, n):
        src = videos[vid]
        if dentro_de_desfoque(item, cfg, vid, src, t):
            continue
        try:
            img = _quadro(src, t)
        except Exception:  # noqa: BLE001
            continue
        if _tem_placa(img):
            continue
        n_, cx = nota(img, _energia(src, t), rostos_max)
        n_ += bonus
        if melhor is None or n_ > melhor["nota"]:
            melhor = {"video": vid, "t": round(t, 2), "cx": cx, "nota": round(n_, 3)}
    return melhor if melhor and melhor["nota"] > 0 else None


def gravar(src: str, t: float, saida: Path, vertical: bool, cx: float | None = None, largura: int | None = 540) -> bool:
    """Grava o quadro de `src` em `t` (sem legenda, cor SDR). vertical: recorte 9:16 seguindo o rosto (se o
    original for deitado). largura None = resolução cheia (miniatura do YouTube)."""
    try:
        inf = midia.info(str(src))
        vf = []
        if vertical and not inf.vertical:
            c = 0.5 if cx is None else min(max(float(cx), 0.0), 1.0)
            vf.append(f"crop=trunc(ih*9/16/2)*2:ih:'min(max(iw*{c:.3f}-ih*9/32,0),iw-trunc(ih*9/16/2)*2)':0")
        if largura:
            vf.append(f"scale={int(largura)}:-2")
        tmp = Path(saida).with_name(Path(saida).stem + ".parcial.jpg")
        midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{max(t, 0):.2f}", "-i", str(src), "-frames:v", "1",
                     *midia.vf_com_sdr(src, ",".join(vf)), "-q:v", "3" if largura else "2", str(tmp)], timeout=90)
        if not tmp.is_file() or tmp.stat().st_size < 500:
            tmp.unlink(missing_ok=True)
            return False
        import os
        os.replace(tmp, saida)
        return True
    except Exception:  # noqa: BLE001  (capa é extra)
        return False
