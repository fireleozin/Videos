"""Detecção de rostos para enquadramento automático e desfoque de passageiros."""
import re
import subprocess
import threading
from pathlib import Path

import cv2
import numpy as np

from . import midia

_FRONTAL = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
_PERFIL = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
LARG_ANALISE = 480
_YUNET_ARQ = Path(__file__).resolve().parent.parent / "modelos" / "face_detection_yunet_2023mar.onnx"
_yunet = {}


def _detectar(img: np.ndarray) -> list:
    """Rostos (x, y, w, h) em pixels do quadro reduzido. Usa o YuNet (preciso, pega rosto de lado e
    com pouca luz); se o modelo não estiver disponível, usa o detector clássico (Haar)."""
    if _YUNET_ARQ.exists() and hasattr(cv2, "FaceDetectorYN"):
        h, w = img.shape[:2]
        meus = _yunet.setdefault(threading.get_ident(), {})      # o detector não pode ser usado por duas linhas de uma vez
        det = meus.get((w, h))
        if det is None:
            for morta in set(_yunet) - {t.ident for t in threading.enumerate()} - {threading.get_ident()}:
                _yunet.pop(morta, None)
            det = meus[(w, h)] = cv2.FaceDetectorYN.create(str(_YUNET_ARQ), "", (w, h), 0.6, 0.3, 50)
        bgr = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        _, faces = det.detect(bgr)
        if faces is None:
            return []
        return [tuple(int(v) for v in f[:4]) for f in faces if f[2] > 8 and f[3] > 8]
    gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    min_lado = max(20, gray.shape[1] // 22)
    caixas = list(_FRONTAL.detectMultiScale(gray, 1.15, 5, minSize=(min_lado, min_lado)))
    for (x, y, w, h) in _PERFIL.detectMultiScale(gray, 1.15, 6, minSize=(min_lado, min_lado)):
        if all(abs(x - a) > w * 0.6 or abs(y - b) > h * 0.6 for (a, b, _, _) in caixas):
            caixas.append((x, y, w, h))
    for (x, y, w, h) in _PERFIL.detectMultiScale(cv2.flip(gray, 1), 1.15, 6, minSize=(min_lado, min_lado)):
        x = gray.shape[1] - x - w
        if all(abs(x - a) > w * 0.6 or abs(y - b) > h * 0.6 for (a, b, _, _) in caixas):
            caixas.append((x, y, w, h))
    return [tuple(int(v) for v in c) for c in caixas]


LADO_PERTO = 192             # px: recorte em volta de um rosto que está sendo seguido


def detector_perto():
    """Detector só de quem segue um rosto (destaq/base.seguir_area): o de _detectar é dividido entre as linhas de execução.
    None = sem o modelo."""
    if not (_YUNET_ARQ.exists() and hasattr(cv2, "FaceDetectorYN")):
        return None
    return cv2.FaceDetectorYN.create(str(_YUNET_ARQ), "", (LADO_PERTO, LADO_PERTO), 0.5, 0.3, 20)


def perto(det, img: np.ndarray, caixa: tuple) -> list:
    """Rostos em volta de `caixa` (x, y, w, h em px), com três vezes o lado dela: [(x, y, w, h)] em px do quadro."""
    x, y, w, h = caixa
    lado = max(3.0 * max(w, h), 48.0)
    k = lado / LADO_PERTO
    M = np.float32([[k, 0, x + w / 2 - lado / 2], [0, k, y + h / 2 - lado / 2]])
    rec = cv2.warpAffine(img, M, (LADO_PERTO, LADO_PERTO), flags=(cv2.INTER_AREA if k > 1 else cv2.INTER_LINEAR) | cv2.WARP_INVERSE_MAP)
    _, faces = det.detect(rec)
    return [] if faces is None else [(float(f[0] * k + M[0, 2]), float(f[1] * k + M[1, 2]), float(f[2] * k), float(f[3] * k))
                                     for f in faces]


def _vigia(proc, dur: float, nome: str = "leitura de rostos"):
    """Encerra o ffmpeg de leitura se ele travar (driver de vídeo, arquivo corrompido): 120 s sem quadro novo
    ou 20x a duração no total. Fica registrado no log (dados/app.log) quando encerra."""
    return midia.Vigia([proc], parado=120.0, teto=120.0 + 20.0 * max(float(dur or 0.0), 0.0), nome=nome)


# troca de plano (corte de câmera) pelo scdet do FFmpeg: mudança de 0 a 100 entre quadros seguidos, medida numa
# cópia de 320 px de largura (rápido e sem se enganar com o tremido). 10 = troca de câmera de verdade; a estrada
# passando na janela fica bem abaixo disso. Ideia do Serial ClipPRO (MIT, ver TERCEIROS.md).
LIMIAR_TROCA = 10
LARG_TROCA = 320
_RE_TROCA = re.compile(r"lavfi\.scd\.time:\s*(-?[\d.]+)")


# destaq: tarefa de fundo desta linha de execução (destaq/base.py): cancela a leitura, limita os núcleos, faz a cópia leve
# antes e confere se a leitura chegou ao fim. None = como sempre.
_LOCAL = threading.local()


def _quadros(caminho: str, inicio: float, dur: float, fps: float, largura: int, altura: int, pre: str = "",
             trocas: list | None = None):
    """Gera (t, quadro BGR) do trecho, já girado como aparece na tela. pre: filtros antes de tudo (HDR -> SDR).
    trocas: lista que recebe, na MESMA leitura (sem decodificar duas vezes), os instantes (relativos) de troca de
    plano medidos em todos os quadros do trecho (não só nos amostrados)."""
    from . import copia_leve       # 1.6.1 (L2): lê a cópia leve (720p, já SDR) quando houver; as frações não mudam
    tarefa = getattr(_LOCAL, "tarefa", None)
    if tarefa:
        tarefa.antes_de_ler(caminho, inicio, dur)
    caminho, inicio, pre_ok = copia_leve.para_ler(caminho, inicio, dur, largura, altura)
    if not pre_ok:
        pre = ""
    if trocas is None:
        args = ["-vf", f"{pre}fps={fps},scale={largura}:{altura},format=bgr24"]
        nivel, err = "error", None
    else:
        args = ["-filter_complex", f"[0:v]{pre}split=2[sx][sy];[sx]scale={LARG_TROCA}:-2,"
                f"scdet=threshold={LIMIAR_TROCA},nullsink;[sy]fps={fps},scale={largura}:{altura},format=bgr24[so]",
                "-map", "[so]"]
        nivel, err = "info", subprocess.PIPE
    cmd = ([midia.FFMPEG, "-v", nivel, "-nostats", "-ss", f"{inicio:.3f}", "-t", f"{dur:.3f}"] + midia.HWACCEL
           + ["-i", caminho] + args + ["-an", "-f", "rawvideo", "-"])
    proc = subprocess.Popen(
        tarefa.args(cmd) if tarefa else cmd,
        stdout=subprocess.PIPE, stderr=err, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    leitor = None
    if trocas is not None:           # o stderr precisa ser esvaziado em paralelo (senão o ffmpeg trava no buffer)
        def _ler_err():
            try:
                for ln in iter(proc.stderr.readline, b""):
                    m = _RE_TROCA.search(ln.decode("utf-8", "replace"))
                    if m:
                        trocas.append(float(m.group(1)))
            except Exception:  # noqa: BLE001
                pass
        leitor = threading.Thread(target=_ler_err, daemon=True)
        leitor.start()
    vigia = _vigia(proc, dur)
    tam = largura * altura * 3
    i = 0
    try:
        if tarefa:
            tarefa.abriu(proc, caminho, dur)
        while True:
            if tarefa:
                tarefa.conferir()
            buf = proc.stdout.read(tam)
            if len(buf) < tam:
                if tarefa:
                    tarefa.leu(i / fps, dur, fps)
                break
            vigia.batida()
            yield i / fps, np.frombuffer(buf, np.uint8).reshape(altura, largura, 3)
            i += 1
    finally:
        vigia.parar()
        if proc.poll() is None:      # leitura interrompida no meio: não deixa o ffmpeg pendurado
            proc.kill()
        proc.wait()
        if leitor is not None:
            leitor.join(timeout=5)


class Amostras(list):
    """Lista [(t, rostos)] como antes, com .luma = [(t, média, desvio, fração escura)] do brilho a cada 0,1 s
    e .trocas = instantes (relativos) de troca de plano (None = não medido)."""
    luma: list = []
    trocas: list | None = None


def _brilho(img: np.ndarray) -> tuple:
    g = cv2.cvtColor(img[::4, ::4], cv2.COLOR_BGR2GRAY)
    return float(g.mean()), float(g.std()), float((g < 28).mean())


def amostrar(caminho: str, inicio: float, fim: float, inf: midia.InfoVideo, fps: float = 5.0) -> list:
    """[(t_relativo, [(cx, cy, tamanho) normalizados])] ao longo do trecho. Na mesma leitura mede o brilho
    (o dobro de quadros, só para isso): .luma serve para achar a câmera tapada/escura."""
    alt = int(round(LARG_ANALISE * inf.altura / inf.largura / 2) * 2)
    out = Amostras()
    out.luma = []
    pre = midia.filtro_sdr(inf)
    for tentativa in (0, 1):
        # 1ª leitura já mede as trocas de plano; se ela não entregar nada (FFmpeg sem scdet), a leitura simples
        trocas = [] if tentativa == 0 else None
        for k, (t, g) in enumerate(_quadros(caminho, inicio, fim - inicio, fps * 2, LARG_ANALISE, alt, pre, trocas)):
            out.luma.append((t, *_brilho(g)))
            if k % 2:
                continue
            caixas = _detectar(g)
            out.append((t, [((x + w / 2) / LARG_ANALISE, (y + h / 2) / alt, w / LARG_ANALISE)
                            for (x, y, w, h) in caixas]))
        if out.luma or tentativa == 1:
            out.trocas = sorted(x for x in trocas if 0 < x < fim - inicio) if trocas is not None else None
            break
    return out


def luma(caminho: str, inicio: float, fim: float, fps: float = 10.0) -> list:
    """Só o brilho [(t_relativo, média, desvio, fração escura)] (trechos sem análise de rosto). Baixa resolução."""
    w, h = 96, 54
    proc = subprocess.Popen(
        [midia.FFMPEG, "-v", "error", "-ss", f"{max(inicio, 0):.3f}", "-t", f"{max(fim - inicio, 0.05):.3f}"]
        + midia.HWACCEL + ["-i", caminho, "-vf", f"fps={fps},scale={w}:{h},{midia.sdr_do_arquivo(caminho)}format=gray",
                           "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    vigia = _vigia(proc, fim - inicio, "leitura de brilho")
    out, i = [], 0
    try:
        while True:
            buf = proc.stdout.read(w * h)
            if len(buf) < w * h:
                break
            vigia.batida()
            g = np.frombuffer(buf, np.uint8).astype(np.float32)
            out.append((i / fps, float(g.mean()), float(g.std()), float((g < 28).mean())))
            i += 1
    finally:
        vigia.parar()
        if proc.poll() is None:
            proc.kill()
        proc.wait()
    return out


ESCURO_MEDIA, ESCURO_DESVIO = 25.0, 15.0


def escuro(media: float, desvio: float, fracao: float = 0.0) -> bool:
    """Quadro praticamente preto (câmera tapada, ligando, no escuro total): escuro e uniforme, ou 97% dos pixels
    escuros (como o blackdetect). Cena noturna com luzes (lanterna, tela do celular) tem média baixa mas
    desvio alto e uma parte clara: não conta."""
    return (media < ESCURO_MEDIA and desvio < ESCURO_DESVIO) or fracao >= 0.97


def escuros(lumas: list, dur: float, minimo: float = 0.2, criterio=None) -> list:
    """Trechos pretos [(ini, fim)] (relativos) com pelo menos `minimo` s. criterio(média, desvio, fração) troca a
    regra de "preto" (ex.: só escuro, média < 25)."""
    criterio = criterio or escuro
    if not lumas:
        return []
    passo = lumas[1][0] - lumas[0][0] if len(lumas) > 1 else 0.1
    spans = []
    for t, *v in lumas:
        if criterio(*v):
            # um passo inteiro de cada lado: os quadros entre duas medições também podem estar pretos
            a, b = max(t - passo, 0.0), min(t + passo, dur)
            if spans and a - spans[-1][1] < 0.35:     # colado ou "piscada" curta entre dois pretos: junta
                spans[-1][1] = b
            else:
                spans.append([a, b])
    # quadros pretos colados no começo/fim do trecho vão até a ponta
    for sp in spans:
        if sp[0] <= passo:
            sp[0] = 0.0
        if dur - sp[1] <= passo:
            sp[1] = dur
    return [(a, b) for a, b in spans if b - a >= minimo]


def decidir_modo(inf: midia.InfoVideo, amostras: list) -> str:
    """vertical | duplo | rosto | cinema."""
    if inf.vertical:
        return "vertical"
    if not amostras:
        return "cinema"
    n = len(amostras)
    com_rosto = sum(1 for _, fs in amostras if fs) / n
    dois = sum(1 for _, fs in amostras
               if len(fs) >= 2 and max(f[0] for f in fs) - min(f[0] for f in fs) > 0.28) / n
    if dois >= 0.35 and sobreposicao_duplo(amostras) < 0.6:
        return "duplo"
    if com_rosto >= 0.3:
        return "rosto"
    return "cinema"


def _suavizar(xs: list, zona_morta: float = 0.025, alfa: float = 0.25, passo_max: float = 0.08,
              salto: float = 0.15) -> list:
    """Movimento de câmera calmo: mediana (tira tremido), zona morta (não persegue pequenos movimentos)
    e velocidade máxima por amostra (nada de chicotada)."""
    if not xs:
        return xs
    k = 2
    med = [float(np.median(xs[max(0, i - k): i + k + 1])) for i in range(len(xs))]
    out, atual = [], med[0]
    for v in med:
        if abs(v - atual) > salto:          # a câmera mexeu (ou ele mudou de lugar): corta direto para o rosto
            atual = v
        elif abs(v - atual) > zona_morta:
            atual += float(np.clip(alfa * (v - atual), -passo_max, passo_max))
        out.append(atual)
    return out


def trilha(amostras: list, lado: str | None = None, persistencia: int = 5, perto: float = 0.15) -> list:
    """Centro horizontal (0-1) a seguir em cada amostra. lado: None (rosto principal), 'esq' ou 'dir'.
    Continuidade: segue o rosto mais próximo do anterior; só troca de pessoa se a outra
    aparecer de forma consistente por `persistencia` amostras (~1 s)."""
    alvo = []
    ultimo = None
    candidato, cont = None, 0
    for _, fs in amostras:
        if lado == "esq":
            fs = [f for f in fs if f[0] < 0.5]
        elif lado == "dir":
            fs = [f for f in fs if f[0] >= 0.5]
        if fs:
            if ultimo is None:
                ultimo = max(fs, key=lambda f: f[2])[0]
            else:
                proximo = min(fs, key=lambda f: abs(f[0] - ultimo))
                if abs(proximo[0] - ultimo) <= perto:
                    ultimo, candidato, cont = proximo[0], None, 0
                else:   # só outro rosto à vista: espera confirmar antes de mudar
                    maior = max(fs, key=lambda f: f[2])[0]
                    if candidato is not None and abs(maior - candidato) <= perto:
                        cont += 1
                    else:
                        candidato, cont = maior, 1
                    if cont >= persistencia:
                        ultimo, candidato, cont = maior, None, 0
        alvo.append(ultimo)
    padrao = 0.5 if lado is None else (0.25 if lado == "esq" else 0.75)
    primeiro = next((x for x in alvo if x is not None), padrao)
    alvo = [primeiro if x is None else x for x in alvo]
    return _suavizar(alvo)


def altura_olhos(amostras: list, lado: str | None = None) -> float | None:
    """Altura típica (0-1) do centro do rosto no trecho, para posicionar o recorte vertical."""
    ys = []
    for _, fs in amostras:
        if lado == "esq":
            fs = [f for f in fs if f[0] < 0.5]
        elif lado == "dir":
            fs = [f for f in fs if f[0] >= 0.5]
        if fs:
            ys.append(max(fs, key=lambda f: f[2])[1])
    return float(np.median(ys)) if ys else None


def sobreposicao_duplo(amostras: list) -> float:
    """Quanto as trilhas esquerda e direita ficam próximas (0 = longe, 1 = mesmo lugar)."""
    a, b = trilha(amostras, "esq"), trilha(amostras, "dir")
    if not a:
        return 1.0
    dist = float(np.median([abs(x - y) for x, y in zip(a, b)]))
    return max(0.0, 1 - dist / 0.5)


def comandos_crop(amostras: list, centros: list, nome: str, larg_fonte: int, larg_crop: int,
                  dur: float, passo: float = 1 / 15) -> str:
    """Texto para o filtro sendcmd mover o recorte suavemente (x em pixels da fonte)."""
    if not amostras:
        return ""
    ts = [t for t, _ in amostras]
    linhas, t = [], 0.0
    while t <= dur + 1e-6:
        c = float(np.interp(t, ts, centros))
        x = int(min(max(c * larg_fonte - larg_crop / 2, 0), larg_fonte - larg_crop))
        linhas.append(f"{t:.3f} {nome} x {x - x % 2};")
        t += passo
    return "\n".join(linhas) + "\n"


def _iou(a, b) -> float:
    ax1, ay1, ax2, ay2 = a[0], a[1], a[0] + a[2], a[1] + a[3]
    bx1, by1, bx2, by2 = b[0], b[1], b[0] + b[2], b[1] + b[3]
    iw, ih = max(0, min(ax2, bx2) - max(ax1, bx1)), max(0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    return inter / max(a[2] * a[3] + b[2] * b[3] - inter, 1)


def desfocar_passageiros(caminho: str, inicio: float, fim: float, inf: midia.InfoVideo,
                         saida: str, fps: float, manter_maior: bool = True, larg_max: int = 1920) -> None:
    """Cria uma cópia do trecho com os rostos dos passageiros desfocados.
    - detecta em todos os quadros e liga as caixas entre quadros (não pisca);
    - o motorista (rosto principal do trecho) é escolhido uma vez e fica nítido;
    - cada rosto continua desfocado por ~0,4 s depois de sumir da detecção (segurança);
    - pixeliza + desfoca com borda suave (máscara elíptica)."""
    w0, h0 = inf.largura, inf.altura
    fator = min(1.0, larg_max / max(w0, 1))          # 4K vira ~1080p: mais rápido, mesma aparência final
    w, h = int(w0 * fator) // 2 * 2, int(h0 * fator) // 2 * 2
    escala = LARG_ANALISE / w
    alt_an = int(h * escala) // 2 * 2
    dur = fim - inicio
    from .destaq.base import atrasos   # noqa: PLC0415
    desloca = any(atrasos(caminho))        # som ou imagem que começam depois ficam no lugar deles também na cópia
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    leitor = subprocess.Popen(
        [midia.FFMPEG, "-v", "error", "-ss", f"{inicio:.3f}", "-t", f"{dur:.3f}"] + midia.HWACCEL + ["-i", caminho,
         "-vf", f"{midia.filtro_sdr(inf)}fps={fps}{':start_time=0' if desloca else ''},scale={w}:{h},format=bgr24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, creationflags=flags)
    escritor = subprocess.Popen(
        [midia.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
         "-r", f"{fps}", "-i", "-", "-ss", f"{inicio:.3f}", "-t", f"{dur:.3f}", "-i", caminho,
         "-map", "0:v", "-map", "1:a?"] + (["-af", "aresample=48000:async=1:first_pts=0"] if desloca and inf.tem_audio else []) + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
         "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-shortest", saida],
        stdin=subprocess.PIPE, creationflags=flags)
    tam = w * h * 3
    MANTER = max(6, int(fps * 0.4))
    trilhas = []        # [{caixa (em px do quadro de análise), idade, area_total, n}]
    motorista = None    # índice da trilha do motorista
    i = 0
    # vigia de travamento: 120 s sem um quadro novo (ou 20x a duração no total) encerra leitor e escritor
    vigia = midia.Vigia([leitor, escritor], parado=120.0, teto=120.0 + 20.0 * max(dur, 0.0), nome="desfoque")
    try:
        while True:
            buf = leitor.stdout.read(tam)
            if len(buf) < tam:
                break
            vigia.batida()
            q = np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
            dets = _detectar(cv2.resize(q, (LARG_ANALISE, alt_an)))
            usados = set()
            for tr in trilhas:
                melhor, iou = None, 0.15
                for j, d in enumerate(dets):
                    if j not in usados and _iou(tr["caixa"], d) > iou:
                        melhor, iou = j, _iou(tr["caixa"], d)
                if melhor is not None:
                    usados.add(melhor)
                    d = dets[melhor]
                    tr["caixa"] = tuple(0.6 * a + 0.4 * b for a, b in zip(d, tr["caixa"]))
                    tr["idade"] = 0
                    tr["area"] += d[2] * d[3]
                    tr["n"] += 1
                else:
                    tr["idade"] += 1
            for j, d in enumerate(dets):
                if j not in usados:
                    trilhas.append({"caixa": tuple(float(v) for v in d), "idade": 0, "area": d[2] * d[3], "n": 1})
            vivas = [tr for tr in trilhas if tr["idade"] <= MANTER]
            if motorista is not None and all(tr is not motorista for tr in vivas) and motorista["idade"] <= fps * 3:
                vivas.append(motorista)            # o motorista some por instantes (virou o rosto)
            trilhas = vivas
            if manter_maior and trilhas:
                # motorista = rosto com maior presença acumulada (área x tempo), estável ao longo do trecho
                cand = max(trilhas, key=lambda tr: tr["area"])
                if motorista is None or (cand is not motorista and cand["area"] > motorista["area"] * 1.8):
                    motorista = cand
            for tr in trilhas:
                if manter_maior and tr is motorista:
                    continue
                x, y, cw, ch = tr["caixa"]
                x0, y0 = max(0, int((x - cw * 0.3) / escala)), max(0, int((y - ch * 0.35) / escala))
                x1, y1 = min(w, int((x + cw * 1.3) / escala)), min(h, int((y + ch * 1.4) / escala))
                if x1 - x0 < 4 or y1 - y0 < 4:
                    continue
                reg = q[y0:y1, x0:x1]
                rw, rh = x1 - x0, y1 - y0
                pix = cv2.resize(cv2.resize(reg, (max(1, rw // 14), max(1, rh // 14)), interpolation=cv2.INTER_LINEAR),
                                 (rw, rh), interpolation=cv2.INTER_NEAREST)
                k = max(51, (rw // 2) | 1)
                borrado = cv2.GaussianBlur(pix, (k, k), 0)
                mask = np.zeros((rh, rw), np.uint8)
                cv2.ellipse(mask, (rw // 2, rh // 2), (max(1, rw // 2 - 2), max(1, rh // 2 - 2)), 0, 0, 360, 255, -1)
                mask = cv2.GaussianBlur(mask, (21, 21), 0).astype(np.float32)[..., None] / 255.0
                q[y0:y1, x0:x1] = (borrado * mask + reg * (1 - mask)).astype(np.uint8)
            escritor.stdin.write(q.tobytes())
            i += 1
    except OSError:      # o vigia encerrou o escritor no meio da escrita
        if not vigia.motivo:
            raise
    finally:
        vigia.parar()
        leitor.stdout.close()
        if leitor.poll() is None:
            leitor.kill()
        leitor.wait()
        try:
            escritor.stdin.close()
        except OSError:
            pass
        escritor.wait()
    if vigia.motivo:
        raise RuntimeError(f"O desfoque dos rostos travou ({vigia.motivo}) e foi interrompido.")
    if escritor.returncode != 0:
        raise RuntimeError("Falha ao gerar o trecho com desfoque.")


def presenca(caminho: str, inf: midia.InfoVideo | None = None) -> list:
    """[(t, n_rostos)] a ~1 quadro por segundo, lendo só os quadros-chave (rápido mesmo em 4K). Com cache."""
    import hashlib
    import json
    import os
    from . import config
    st = os.stat(caminho)
    chave = hashlib.sha1(f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|presenca".encode()).hexdigest()[:16]
    arq = config.CACHE / f"{chave}_rostos.json"
    inf = inf or midia.info(caminho)
    sdr = midia.filtro_sdr(inf)      # celular em HDR: rostos no quadro convertido (como no render), não no lavado
    if sdr:
        arq = config.CACHE / f"{chave}_rostos_sdr.json"
    if arq.exists():
        return json.loads(arq.read_text(encoding="utf-8"))
    alt = int(round(LARG_ANALISE * inf.altura / max(inf.largura, 1) / 2) * 2)
    proc = subprocess.Popen(
        [midia.FFMPEG, "-v", "error", "-skip_frame", "nokey"] + midia.HWACCEL + ["-i", caminho] + midia.args_sem_repetir_quadro() + [
         "-vf", f"scale={LARG_ANALISE}:{alt},{sdr}format=bgr24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    tam = LARG_ANALISE * alt * 3
    quadros = []
    while True:
        buf = proc.stdout.read(tam)
        if len(buf) < tam:
            break
        quadros.append(len(_detectar(np.frombuffer(buf, np.uint8).reshape(alt, LARG_ANALISE, 3))))
    proc.wait()
    if not quadros and midia.HWACCEL:   # a placa recusou: lê de novo pelo processador
        proc = subprocess.Popen(
            [midia.FFMPEG, "-v", "error", "-skip_frame", "nokey", "-i", caminho] + midia.args_sem_repetir_quadro() + [
             "-vf", f"scale={LARG_ANALISE}:{alt},{sdr}format=bgr24", "-f", "rawvideo", "-"],
            stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        while True:
            buf = proc.stdout.read(tam)
            if len(buf) < tam:
                break
            quadros.append(len(_detectar(np.frombuffer(buf, np.uint8).reshape(alt, LARG_ANALISE, 3))))
        proc.wait()
    # quadros-chave são espaçados de forma regular: distribui no tempo do vídeo
    n = len(quadros)
    res = [(round(inf.duracao * (i + 0.5) / n, 2), c) for i, c in enumerate(quadros)] if n else []
    config.CACHE.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(res), encoding="utf-8")
    return res


def fracao_com_rosto(pres: list, a: float, b: float) -> float | None:
    dentro = [c for t, c in pres if a <= t < b]
    return (sum(1 for c in dentro if c) / len(dentro)) if dentro else None
