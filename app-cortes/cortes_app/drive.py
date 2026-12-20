"""Download de UM arquivo público do Google Drive (vídeo ou áudio), com as checagens de segurança (1.4.1).

Aceita os links que o Drive dá ao compartilhar:
  https://drive.google.com/file/d/<id>/view?usp=drivesdk   (e /edit, /preview, sem nada depois)
  https://drive.google.com/open?id=<id>   https://drive.google.com/uc?id=<id>&export=download
  https://drive.usercontent.google.com/download?id=<id>
Baixa direto de https://drive.usercontent.google.com/download?id=<id>&export=download&confirm=t (sem a página de
"não foi possível verificar vírus" dos arquivos grandes), para a pasta de downloads do app (no D:) ou a escolhida.

Segurança (as mesmas regras dos outros downloads):
- só tipos de mídia (vídeo: MP4, MOV, MKV, WEBM, M4V, AVI, 3GP; áudio: M4A, MP3, WAV, AAC, OGG, OPUS, FLAC, WMA);
- o nome vem do cabeçalho Content-Disposition, limpo (sem pastas, sem caracteres proibidos do Windows, sem nomes
  reservados como CON/PRN, até 120 letras);
- tamanho máximo (vídeo 30 GB, áudio 2 GB), conferido no cabeçalho e durante o download, e espaço livre no disco;
- os primeiros bytes precisam ser de mídia de verdade (assinatura do formato) e o ffprobe precisa achar som ou
  imagem; senão o arquivo é apagado;
- baixa para "<nome>.parcial" e só troca para o nome final no fim (nada pela metade com cara de pronto).
"""
from __future__ import annotations

import os
import re
import shutil
import time
import unicodedata
import uuid
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

URL = "https://drive.usercontent.google.com/download"
EXT_VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".3gp"}
EXT_AUDIO = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma",
             ".3ga", ".amr", ".awb"}     # 1.6.3: gravadores do Android (.3gp, vídeo ou só voz, está em EXT_VIDEO)
LIMITE_VIDEO = 30 * 1024 ** 3
LIMITE_AUDIO = 2 * 1024 ** 3
FOLGA_DISCO = 2 * 1024 ** 3
_RESERVADOS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
_ID = r"([A-Za-z0-9_-]{10,})"


def id_do_link(link: str) -> str | None:
    """Id do arquivo num link do Drive (None se não for link de arquivo do Drive; pasta não conta)."""
    try:
        u = urlparse(str(link or "").strip())
    except ValueError:
        return None
    host = (u.hostname or "").lower()
    if host not in ("drive.google.com", "drive.usercontent.google.com", "docs.google.com"):
        return None
    if "/folders/" in u.path:
        return None
    m = re.match(r"^/file/d/" + _ID + r"(?:/|$)", u.path)
    if m:
        return m.group(1)
    if u.path in ("/open", "/uc", "/download"):
        ids = parse_qs(u.query).get("id") or []
        if ids and re.fullmatch(_ID, ids[0]):
            return ids[0]
    return None


def _nome_do_cabecalho(cd: str) -> str:
    cd = cd or ""
    m = re.search(r"filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)", cd)
    if m:
        return unquote(m.group(1).strip().strip('"'))
    m = re.search(r'filename\s*=\s*"([^"]*)"', cd) or re.search(r"filename\s*=\s*([^;]+)", cd)
    return m.group(1).strip() if m else ""


def nome_seguro(nome: str, fid: str = "") -> str:
    """Nome de arquivo seguro para o Windows, mantendo o nome original quando dá. Levanta ValueError se não for
    um tipo de mídia aceito."""
    nome = unicodedata.normalize("NFC", str(nome or ""))
    nome = nome.replace("\\", "/").split("/")[-1]                 # nunca uma pasta no nome
    nome = re.sub(r'[<>:"|?*\x00-\x1f]', "_", nome).strip().strip(".")
    base, ext = os.path.splitext(nome)
    ext = ext.lower()
    if ext not in EXT_VIDEO | EXT_AUDIO:
        raise ValueError(f"O arquivo do Drive não é vídeo nem áudio ({ext or 'sem extensão'}). Só dá para baixar "
                         "vídeos (MP4, MOV, MKV…) e áudios (M4A, MP3, WAV…).")
    base = re.sub(r"\s+", " ", base).strip(" .") or f"drive_{fid[:12]}"
    base = re.sub(r"[^\w\-. ()À-ÿ]", "_", base)
    if base.lower().split(".")[0] in _RESERVADOS:
        base = "_" + base
    return base[:120] + ext


def tipo_pelos_bytes(cab: bytes) -> str | None:
    """'video', 'audio' ou 'midia' pela assinatura do formato nos primeiros bytes (None = não é mídia)."""
    if len(cab) < 12:
        return None
    if cab[4:8] == b"ftyp":                                   # MP4/MOV/M4A/3GP
        marca = cab[8:12]
        return "audio" if marca in (b"M4A ", b"M4B ", b"M4P ") else "midia"
    if cab[:4] == b"\x1a\x45\xdf\xa3":                        # MKV/WebM
        return "video"
    if cab[:4] == b"RIFF" and cab[8:12] == b"AVI ":
        return "video"
    if cab[:4] == b"RIFF" and cab[8:12] == b"WAVE":
        return "audio"
    if cab[:3] == b"ID3" or (cab[0] == 0xFF and (cab[1] & 0xE0) == 0xE0):   # MP3 / AAC (ADTS)
        return "audio"
    if cab[:4] in (b"OggS", b"fLaC"):
        return "audio"
    if cab[:6] == b"#!AMR\n" or cab[:9] == b"#!AMR-WB\n":                # 1.6.3: gravador de voz do Android
        return "audio"
    if cab[:16] == bytes.fromhex("3026b2758e66cf11a6d900aa0062ce6c"):     # WMA/WMV (ASF)
        return "midia"
    if cab[4:8] in (b"moov", b"mdat", b"wide", b"free", b"skip"):        # MOV antigo
        return "midia"
    return None


def conferir_midia(caminho: Path) -> dict:
    """Confere o arquivo baixado (assinatura + ffprobe). Devolve {tipo, duracao}; levanta ValueError."""
    from . import midia
    with open(caminho, "rb") as fh:
        cab = fh.read(64)
    if tipo_pelos_bytes(cab) is None:
        raise ValueError("O arquivo baixado não é um vídeo ou áudio de verdade (formato desconhecido). Ele foi apagado.")
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                         "-of", "json", str(caminho)], timeout=120)
        import json
        d = json.loads(r.stdout or b"{}")
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"O arquivo baixado não abre como vídeo/áudio ({str(e)[-120:]}). Ele foi apagado.") from e
    tipos = {s.get("codec_type") for s in d.get("streams") or []}
    dur = float((d.get("format") or {}).get("duration") or 0)
    if not (tipos & {"video", "audio"}) or dur <= 0:
        raise ValueError("O arquivo baixado não tem som nem imagem. Ele foi apagado.")
    return {"tipo": "video" if "video" in tipos else "audio", "duracao": dur}


def _abrir(sess, fid: str, inicio: int = 0):
    h = {"Range": f"bytes={inicio}-"} if inicio else {}
    r = sess.get(URL, params={"id": fid, "export": "download", "confirm": "t"}, headers=h, stream=True,
                 timeout=(20, 90))
    tipo = (r.headers.get("Content-Type") or "").lower()
    if r.status_code in (403, 429) or "text/html" in tipo:
        r.close()
        raise RuntimeError("O Drive não liberou o arquivo. Confira se ele está como “Qualquer pessoa com o link” "
                           "(botão Compartilhar). Se estiver, o Google pode ter bloqueado por excesso de downloads: "
                           "espere algumas horas.")
    if r.status_code == 404:
        r.close()
        raise RuntimeError("Arquivo não encontrado no Drive (o link está certo?).")
    r.raise_for_status()
    return r


def _legivel(b: float) -> str:
    for u in ("B", "KiB", "MiB", "GiB"):
        if b < 1024 or u == "GiB":
            return f"{b:.1f}{u}"
        b /= 1024
    return f"{b:.1f}GiB"


def baixar_arquivo(link: str, destino: Path, progresso=None, cancelar=None, sess=None) -> Path:
    """Baixa o arquivo do link para `destino`. Devolve o caminho final (já conferido)."""
    fid = id_do_link(link)
    if not fid:
        raise ValueError("Esse não é um link de arquivo do Google Drive.")
    if sess is None:
        import requests
        sess = requests.Session()
        sess.headers["User-Agent"] = "Mozilla/5.0"
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    r = _abrir(sess, fid)
    nome = nome_seguro(_nome_do_cabecalho(r.headers.get("Content-Disposition", "")), fid)
    total = int(r.headers.get("Content-Length") or 0)
    ext = Path(nome).suffix.lower()
    limite = LIMITE_AUDIO if ext in EXT_AUDIO else LIMITE_VIDEO
    if total and total > limite:
        r.close()
        raise ValueError(f"O arquivo do Drive é grande demais ({_legivel(total)}; o limite é {_legivel(limite)}).")
    final = destino / nome
    if final.exists() and total and final.stat().st_size == total:      # já baixado antes: não baixa de novo
        r.close()
        return final
    if final.exists():
        base, k = final.stem, 2
        while (destino / f"{base} ({k}){ext}").exists():
            k += 1
        final = destino / f"{base} ({k}){ext}"
    livre = shutil.disk_usage(destino).free
    if total and livre < total + min(FOLGA_DISCO, total // 2 + 200 * 1024 ** 2):   # arquivo pequeno não pede 2 GB
        r.close()
        raise RuntimeError(f"Falta espaço no disco: o arquivo tem {_legivel(total)} e o disco tem {_legivel(livre)} "
                           "livres (é bom sobrar uns 2 GB). Libere espaço ou escolha outra pasta.")
    # nome único por download: dois downloads do mesmo arquivo ao mesmo tempo não gravam no mesmo .parcial
    parcial = final.with_name(f"{final.name}.{uuid.uuid4().hex[:8]}.parcial")
    baixado, t0, ultimo = 0, time.time(), 0.0
    try:
        with open(parcial, "wb") as fh:
            for bloco in r.iter_content(1 << 20):
                if cancelar and cancelar():
                    from .pipeline import DownloadCancelado
                    raise DownloadCancelado("cancelado")
                if not bloco:
                    continue
                fh.write(bloco)
                baixado += len(bloco)
                if baixado > limite:
                    raise ValueError(f"O arquivo passou do limite de {_legivel(limite)} e o download parou.")
                agora = time.time()
                if progresso and (agora - ultimo > 0.5):
                    ultimo = agora
                    vel = baixado / max(agora - t0, 0.01)
                    p = baixado / total if total else 0.0
                    eta = (total - baixado) / vel if total and vel > 0 else 0
                    progresso(min(p, 0.99), f"[download] {p * 100:.1f}% at {_legivel(vel)}/s "
                                            f"ETA {int(eta // 60):02d}:{int(eta % 60):02d}")
        r.close()
        if total and baixado < total:
            raise RuntimeError("O download do Drive parou no meio. Tente de novo.")
        try:
            conferir_midia(parcial)
        except ValueError:
            parcial.unlink(missing_ok=True)
            raise
        os.replace(parcial, final)
    except BaseException:
        r.close()
        parcial.unlink(missing_ok=True)
        raise
    if progresso:
        progresso(1.0, "[download] 100%")
    return final
