"""O vídeo pronto do Destaq -> um arquivo que o Instagram e o Facebook aceitam: MP4 com o índice no começo, H.264 sem quadros B, som e imagem
começando juntos em zero e sem "edit list" (o nosso sai com duas, e a rede recusa). Só trocar a embalagem não serve: a imagem começa atrasada."""
from __future__ import annotations

import hashlib
import json
import os
import struct
import time
from pathlib import Path

from .. import midia
from . import base

MAX_BYTES = 290 * 1024 * 1024          # a Meta aceita 300 MB
DUR_MIN, DUR_MAX = 3.0, 900.0


def _caminho(origem: Path) -> Path:
    st = origem.stat()
    ident = hashlib.sha1(f"{origem}|{st.st_size}|{st.st_mtime_ns}|1".encode("utf-8")).hexdigest()[:16]
    return base.pasta() / "envio" / f"{ident}.mp4"


def tem_edit_list(arq: Path) -> bool:
    """Procura a caixa "elst" dentro do "moov" (lendo só o índice, não o vídeo)."""
    with open(arq, "rb") as f:
        tam = os.fstat(f.fileno()).st_size
        pos = 0
        while pos + 8 <= tam:
            f.seek(pos)
            n, tipo = struct.unpack(">I4s", f.read(8))
            if n == 1:
                n = struct.unpack(">Q", f.read(8))[0]
            if n < 8:
                break
            if tipo == b"moov":
                f.seek(pos)
                return b"elst" in f.read(min(n, 64 * 1024 * 1024))
            pos += n
    return False


def _indice_no_comeco(arq: Path) -> bool:
    with open(arq, "rb") as f:
        cabeca = f.read(4 * 1024 * 1024)
    m, d = cabeca.find(b"moov"), cabeca.find(b"mdat")
    return m >= 0 and (d < 0 or m < d)


def conferir(arq: Path) -> dict:
    """{duracao, largura, altura, tamanho}. Levanta ErroRede("video") se a rede recusaria."""
    r = midia.rodar([midia.FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(arq)], timeout=60)
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s.get("codec_type") == "video"), None)
    a = next((s for s in d["streams"] if s.get("codec_type") == "audio"), None)
    if not v or v.get("codec_name") != "h264" or int(v.get("has_b_frames") or 0) or v.get("pix_fmt") not in ("yuv420p", "yuvj420p"):
        raise base.ErroRede("A cópia para envio não ficou no formato que a rede aceita.", "video")
    if a and a.get("codec_name") != "aac":
        raise base.ErroRede("O som da cópia para envio não ficou no formato que a rede aceita.", "video")
    if tem_edit_list(arq) or not _indice_no_comeco(arq) or abs(float(v.get("start_time") or 0)) > 0.001:
        raise base.ErroRede("A cópia para envio não ficou no formato que a rede aceita.", "video")
    dur, tam = float(d["format"].get("duration") or 0), arq.stat().st_size
    if not DUR_MIN <= dur <= DUR_MAX:
        raise base.ErroRede("O Instagram aceita vídeos de 3 segundos a 15 minutos." , "video")
    if tam > MAX_BYTES:
        raise base.ErroRede("O vídeo ficou grande demais para o Instagram (máximo de 300 MB).", "video")
    return {"duracao": round(dur, 2), "largura": int(v["width"]), "altura": int(v["height"]), "tamanho": tam}


def preparar(origem: str | Path) -> tuple:
    """(cópia, dados dela). Reaproveita a que já está pronta para este mesmo arquivo."""
    origem = Path(origem)
    if not origem.is_file():
        raise base.ErroRede("O vídeo pronto não está mais no lugar dele. Gere de novo o lote.", "video")
    destino = _caminho(origem)
    if destino.is_file():
        try:
            return destino, conferir(destino)
        except (base.ErroRede, RuntimeError, ValueError, StopIteration):
            destino.unlink(missing_ok=True)
    inf = midia.info(str(origem))
    if not DUR_MIN <= float(inf.duracao or 0) <= DUR_MAX:
        raise base.ErroRede("O Instagram aceita vídeos de 3 segundos a 15 minutos.", "video")
    destino.parent.mkdir(parents=True, exist_ok=True)
    kbps = int(min(8000, MAX_BYTES * 8 / 1000 / float(inf.duracao) - 200))        # vídeo longo: a taxa que cabe nos 290 MB
    parcial = destino.with_name(destino.stem + f".{os.getpid()}.parcial.mp4")
    larg, alt = (1080, 1920) if inf.altura >= inf.largura else (1920, 1080)
    try:
        midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-i", str(origem), "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn", "-vf",
                     f"{midia.filtro_sdr(inf)}scale={larg}:{alt}:force_original_aspect_ratio=decrease,pad={larg}:{alt}:-1:-1,setsar=1,fps=30,format=yuv420p",
                     "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k",
                     "-bf", "0", "-g", "60", "-flags", "+cgop", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-map_metadata", "-1",
                     "-use_editlist", "0", "-movflags", "+faststart", "-f", "mp4", str(parcial)],
                    timeout=300.0 + 6.0 * float(inf.duracao), parado=120.0, duracao=float(inf.duracao))
        dados = conferir(parcial)
        os.replace(parcial, destino)
        return destino, dados
    finally:
        parcial.unlink(missing_ok=True)


def limpar(dias: float = 2.0) -> None:
    for p in (base.pasta() / "envio").glob("*.mp4"):
        try:
            if time.time() - p.stat().st_mtime > dias * 86400:
                p.unlink()
        except OSError:
            continue
