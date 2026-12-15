"""Cenas sem fala (B-roll): onde a imagem presta e onde está parada, escura ou repetida (1.4.1, N2).

Lê o vídeo em miniatura (64x36, tons de cinza), só os quadros-chave (rápido mesmo em GoPro 4K), e mede para cada
amostra o brilho médio e quanto a imagem mudou desde a anterior. Com isso:
- `ruins`: trechos escuros (tela preta, carro à noite sem luz), parados (quadro congelado, câmera no chão) ou
  repetidos (a mesma imagem de novo logo depois);
- `melhor_janela`: o melhor pedaço de 2-4 s dentro de um vão sem fala (movimento moderado, sem corte de câmera
  no meio), para entrar entre duas falas.
Nada aqui decide o que a pessoa fala: o roteiro da fala continua o mesmo (ver narracao.com_broll).
O resultado fica no cache (dados/cache/cenas_*.json) e não é refeito para o mesmo arquivo.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

from . import config, midia

VERSAO = 1
LARG, ALT = 64, 36
ESCURO = 22.0          # brilho médio (0-255) abaixo disso: escuro demais para B-roll
PARADO = 1.2           # diferença média entre amostras (0-255) abaixo disso: imagem parada
CORTE = 28.0           # diferença acima disso: troca de cena (corte de câmera)
REPETIDO = 2.0         # quadro quase igual a um dos 6 anteriores (ida e volta da mesma imagem)
_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _chave(caminho: str) -> str:
    st = os.stat(caminho)
    base = f"{os.path.abspath(caminho)}|{st.st_size}|{int(st.st_mtime)}|{VERSAO}"
    if midia.sdr_do_arquivo(caminho):      # 1.6.1: HDR passou a ser lido já em SDR (a análise velha não vale)
        base += "|sdr"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:20]


def _ler_quadros(caminho: str, so_chave: bool, dur: float) -> tuple:
    """(tempos, quadros[n, ALT*LARG]) lendo o vídeo pelo FFmpeg (memória fixa: 2,3 KB por quadro)."""
    args = [midia.FFMPEG, "-v", "info", "-nostats", "-hide_banner"]
    if so_chave:
        args += ["-skip_frame", "nokey"]
    # celular em HDR: o brilho (escuro demais/parado) é medido no quadro já em SDR, como ele sai no vídeo
    filtro = f"scale={LARG}:{ALT}:flags=area,{midia.sdr_do_arquivo(caminho)}format=gray,showinfo"
    if not so_chave:
        filtro = "fps=2," + filtro
    sincronia = ["-fps_mode", "passthrough"] if midia.versao_ffmpeg() >= 5 else ["-vsync", "0"]
    args += ["-i", caminho, "-an", "-sn", "-vf", filtro] + sincronia + ["-f", "rawvideo", "-"]
    teto = 120.0 + 3.0 * max(dur, 1.0)
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_FLAGS)
    tempos: list = []

    def ler_err():
        for linha in proc.stderr:
            m = re.search(rb"pts_time:\s*([\d.]+)", linha)
            if m:
                tempos.append(float(m.group(1)))
    import threading
    th = threading.Thread(target=ler_err, daemon=True)
    th.start()
    estourou = []
    relogio = threading.Timer(teto, lambda: (estourou.append(1), proc.kill()))
    relogio.start()
    try:
        dados = proc.stdout.read()
        proc.wait()
    finally:
        relogio.cancel()
    th.join(5)
    if estourou:
        raise RuntimeError("A leitura das cenas demorou demais.")
    tam = LARG * ALT
    n = min(len(dados) // tam, len(tempos))
    quadros = np.frombuffer(dados[: n * tam], dtype=np.uint8).reshape(n, tam) if n else np.zeros((0, tam), np.uint8)
    return tempos[:n], quadros


def amostras(caminho: str) -> dict:
    """{"t": [...], "luma": [...], "mov": [...], "rep": [...], "duracao"} do vídeo (cache)."""
    arq = config.CACHE / f"cenas_{_chave(caminho)}.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        dur = float(midia.info(caminho).duracao or 0)
    except Exception:  # noqa: BLE001
        dur = 0.0
    tempos, q = _ler_quadros(caminho, True, dur)
    if dur and len(tempos) < max(4, dur / 3):      # poucos quadros-chave (GOP longo): lê 2 quadros por segundo
        tempos, q = _ler_quadros(caminho, False, dur)
    f = q.astype(np.float32)
    luma = f.mean(axis=1) if len(f) else np.zeros(0)
    mov = np.zeros(len(f))
    rep = np.zeros(len(f), dtype=bool)
    for i in range(1, len(f)):
        mov[i] = float(np.abs(f[i] - f[i - 1]).mean())
        if i >= 2:
            ant = f[max(0, i - 6): i - 1]
            rep[i] = bool(len(ant) and float(np.abs(ant - f[i]).mean(axis=1).min()) < REPETIDO and mov[i] >= PARADO)
    if len(mov) > 1:
        mov[0] = mov[1]
    res = {"versao": VERSAO, "duracao": dur, "t": [round(x, 3) for x in tempos],
           "luma": [round(float(x), 1) for x in luma], "mov": [round(float(x), 2) for x in mov],
           "rep": [bool(x) for x in rep]}
    try:
        config.CACHE.mkdir(parents=True, exist_ok=True)
        config.gravar_atomico(arq, json.dumps(res))
    except OSError:
        pass
    return res


def _ruim(am: dict, i: int) -> bool:
    return am["luma"][i] < ESCURO or am["mov"][i] < PARADO or am["rep"][i]


def bons_intervalos(am: dict, a: float, b: float, minimo: float = 0.8) -> list:
    """Pedaços [(ini, fim)] de [a, b] sem imagem escura, parada ou repetida (com pelo menos `minimo` s).
    Cada amostra vale do seu tempo até a próxima; antes da 1ª vale a 1ª."""
    t = am.get("t") or []
    if not t:
        return [(round(a, 2), round(b, 2))] if b - a >= minimo else []
    out = []
    for i, ti in enumerate(t):
        x0 = a if i == 0 else ti
        x1 = t[i + 1] if i + 1 < len(t) else max(b, ti + 0.5)
        x0, x1 = max(a, x0), min(b, x1)
        if x1 <= x0 or _ruim(am, i):
            continue
        if out and x0 - out[-1][1] < 1e-6:
            out[-1][1] = x1
        else:
            out.append([x0, x1])
    return [(round(x, 2), round(y, 2)) for x, y in out if y - x >= minimo]


def tem_corte(am: dict, a: float, b: float) -> bool:
    return any(a < x < b and am["mov"][i] >= CORTE for i, x in enumerate(am.get("t") or []))


def cortes_por_minuto(am: dict) -> float:
    dur = float(am.get("duracao") or 0) or ((am.get("t") or [0])[-1])
    movs = am.get("mov") or []
    limiar = max(CORTE, 2.2 * float(np.median(movs))) if movs else CORTE   # câmera na mão mexe muito: relativo
    n = sum(1 for m in movs if m >= limiar)
    return n / max(dur / 60.0, 0.1)


def melhor_janela(am: dict, a: float, b: float, dmin: float = 2.0, dmax: float = 4.0) -> tuple | None:
    """Melhor pedaço de dmin-dmax s dentro de [a, b] com imagem boa (movimento moderado, sem corte no meio).
    None se o vão não tiver nada que preste."""
    melhor, nota_m = None, -1.0
    t = am.get("t") or []
    for x, y in bons_intervalos(am, a, b, dmin):
        d = min(dmax, y - x)
        passo = 0.5
        p = x
        while p + d <= y + 1e-6:
            idx = [i for i, ti in enumerate(t) if p <= ti < p + d]
            movs = [am["mov"][i] for i in idx] or [PARADO * 2]
            m = float(np.median(movs))
            # movimento moderado vale mais (estrada andando); muito tremido ou com corte no meio vale menos
            nota = min(m, 12.0) - max(0.0, m - 20.0) * 0.5 - (4.0 if tem_corte(am, p + 0.3, p + d - 0.3) else 0.0)
            nota += d * 0.5
            if nota > nota_m:
                melhor, nota_m = (round(p, 2), round(p + d, 2)), nota
            p += passo
    return melhor
