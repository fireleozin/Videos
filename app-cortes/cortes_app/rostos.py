"""Detecção de rostos para enquadramento automático e desfoque de passageiros."""
import subprocess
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
        det = _yunet.get((w, h))
        if det is None:
            det = _yunet[(w, h)] = cv2.FaceDetectorYN.create(str(_YUNET_ARQ), "", (w, h), 0.6, 0.3, 50)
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


def _quadros(caminho: str, inicio: float, dur: float, fps: float, largura: int, altura: int):
    """Gera (t, quadro BGR) do trecho, já girado como aparece na tela."""
    proc = subprocess.Popen(
        [midia.FFMPEG, "-v", "error", "-ss", f"{inicio:.3f}", "-t", f"{dur:.3f}", "-i", caminho,
         "-vf", f"fps={fps},scale={largura}:{altura},format=bgr24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    tam = largura * altura * 3
    i = 0
    while True:
        buf = proc.stdout.read(tam)
        if len(buf) < tam:
            break
        yield i / fps, np.frombuffer(buf, np.uint8).reshape(altura, largura, 3)
        i += 1
    proc.wait()


def amostrar(caminho: str, inicio: float, fim: float, inf: midia.InfoVideo, fps: float = 5.0) -> list:
    """[(t_relativo, [(cx, cy, tamanho) normalizados])] ao longo do trecho."""
    alt = int(round(LARG_ANALISE * inf.altura / inf.largura / 2) * 2)
    out = []
    for t, g in _quadros(caminho, inicio, fim - inicio, fps, LARG_ANALISE, alt):
        caixas = _detectar(g)
        out.append((t, [((x + w / 2) / LARG_ANALISE, (y + h / 2) / alt, w / LARG_ANALISE) for (x, y, w, h) in caixas]))
    return out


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
    if dois >= 0.35:
        return "duplo"
    if com_rosto >= 0.3:
        return "rosto"
    return "cinema"


def _suavizar(xs: list, zona_morta: float = 0.035, alfa: float = 0.22) -> list:
    if not xs:
        return xs
    k = 2
    med = [float(np.median(xs[max(0, i - k): i + k + 1])) for i in range(len(xs))]
    out, atual = [], med[0]
    for v in med:
        if abs(v - atual) > zona_morta:
            atual += alfa * (v - atual)
        out.append(atual)
    return out


def trilha(amostras: list, lado: str | None = None) -> list:
    """Centro horizontal (0-1) a seguir em cada amostra. lado: None (maior rosto), 'esq' ou 'dir'."""
    alvo, ultimo = [], 0.5 if lado is None else (0.25 if lado == "esq" else 0.75)
    for _, fs in amostras:
        if lado == "esq":
            fs = [f for f in fs if f[0] < 0.5]
        elif lado == "dir":
            fs = [f for f in fs if f[0] >= 0.5]
        if fs:
            ultimo = max(fs, key=lambda f: f[2])[0]
        alvo.append(ultimo)
    return _suavizar(alvo)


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


def desfocar_passageiros(caminho: str, inicio: float, fim: float, inf: midia.InfoVideo,
                         saida: str, fps: float, manter_maior: bool = True) -> None:
    """Cria uma cópia do trecho com os rostos desfocados (mantém o maior rosto, o do motorista)."""
    w, h = inf.largura - inf.largura % 2, inf.altura - inf.altura % 2
    escala = LARG_ANALISE / w
    alt_an = int(h * escala)
    dur = fim - inicio
    leitor = subprocess.Popen(
        [midia.FFMPEG, "-v", "error", "-ss", f"{inicio:.3f}", "-t", f"{dur:.3f}", "-i", caminho,
         "-vf", f"fps={fps},scale={w}:{h},format=bgr24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    escritor = subprocess.Popen(
        [midia.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
         "-r", f"{fps}", "-i", "-", "-ss", f"{inicio:.3f}", "-t", f"{dur:.3f}", "-i", caminho,
         "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-shortest", saida],
        stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    tam = w * h * 3
    caixas, i = [], 0
    while True:
        buf = leitor.stdout.read(tam)
        if len(buf) < tam:
            break
        q = np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
        if i % 3 == 0:   # detecta a cada 3 quadros e reaproveita as caixas
            caixas = sorted(_detectar(cv2.resize(q, (LARG_ANALISE, alt_an))), key=lambda c: c[2] * c[3], reverse=True)
            if manter_maior:
                caixas = caixas[1:]
        for (x, y, cw, ch) in caixas:
            x0, y0 = max(0, int((x - cw * 0.25) / escala)), max(0, int((y - ch * 0.3) / escala))
            x1, y1 = min(w, int((x + cw * 1.25) / escala)), min(h, int((y + ch * 1.35) / escala))
            if x1 > x0 and y1 > y0:
                k = max(31, ((x1 - x0) // 3) | 1)
                q[y0:y1, x0:x1] = cv2.GaussianBlur(q[y0:y1, x0:x1], (k, k), 0)
        escritor.stdin.write(q.tobytes())
        i += 1
    leitor.wait()
    escritor.stdin.close()
    escritor.wait()
    if escritor.returncode != 0:
        raise RuntimeError("Falha ao gerar o trecho com desfoque.")
