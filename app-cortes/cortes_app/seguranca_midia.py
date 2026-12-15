"""Conferência de segurança de arquivos de mídia que vêm de fora (efeitos prontos baixados, packs importados).

O arquivo só é liberado se passar em TUDO; se falhar em qualquer ponto, quem chamou apaga na hora (nunca abre,
executa nem move para a biblioteca). As regras são as do efeitos_prontos/LEIAME.md:

1. extensão na lista (só áudio, vídeo e imagem; executável, script e compactado nunca);
2. tipo real pelos primeiros bytes (assinatura) batendo com a extensão — um .exe renomeado para .mp4 é recusado;
3. nada grudado no fim: a estrutura do arquivo (átomos do MP4, páginas do OGG, quadros do MP3, blocos do PNG...)
   tem de ir até o último byte (tolerância de 2 KB só para a etiqueta de texto do MP3/OGG);
4. tamanho no limite;
5. o ffprobe abre e acha a trilha esperada (vídeo, áudio ou imagem), com codec de mídia conhecido;
6. sha256 calculado (quem chamou confere com o da lista ou grava no primeiro download aprovado);
7. no Windows, o Windows Defender verifica o arquivo (MpCmdRun.exe -Scan -ScanType 3 -File ...). Fora do Windows,
   ou sem o Defender, essa etapa é pulada e fica anotada.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import struct
import subprocess
from pathlib import Path

from . import midia

_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# extensão -> (tipo real esperado pela assinatura, trilha que o ffprobe tem de achar)
EXTENSOES = {
    ".mp4": ("mp4", "video"), ".m4v": ("mp4", "video"), ".mov": ("mp4", "video"), ".webm": ("webm", "video"),
    ".mp3": ("mp3", "audio"), ".wav": ("wav", "audio"), ".ogg": ("ogg", "audio"), ".m4a": ("mp4", "audio"),
    ".png": ("png", "imagem"), ".jpg": ("jpg", "imagem"), ".jpeg": ("jpg", "imagem"), ".webp": ("webp", "imagem"),
}
# nunca entram, nem renomeadas: o motivo aparece na tela
PERIGOSAS = {
    ".exe", ".msi", ".msp", ".scr", ".com", ".pif", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse",
    ".wsf", ".wsh", ".hta", ".html", ".htm", ".svg", ".lnk", ".url", ".iso", ".img", ".dll", ".sys", ".cpl", ".msc",
    ".jar", ".py", ".pyw", ".sh", ".reg", ".inf", ".zip", ".rar", ".7z", ".tar", ".gz", ".cab", ".apk", ".app",
    ".dmg", ".deb", ".rpm", ".docm", ".xlsm", ".pptm", ".chm", ".appx", ".msix", ".ocx", ".application", ".gadget",
}
LIMITE_PADRAO = 300 * 1024 * 1024          # 300 MB (regra da lista)
TOLERANCIA_ETIQUETA = 2048                 # ID3v1/APE no fim do MP3/OGG
DUR_MAX = 15 * 60.0                        # nenhum efeito pronto tem mais que isso

CODECS = {
    "video": {"h264", "hevc", "vp8", "vp9", "av1", "mpeg4", "prores", "mjpeg", "png", "qtrle", "dnxhd", "mpeg2video",
              "h263", "theora"},
    "audio": {"aac", "mp3", "vorbis", "opus", "flac", "alac", "mp2", "ac3", "eac3"},       # + pcm_*
    "imagem": {"png", "mjpeg", "webp", "apng"},
}
FORMATOS = {   # o format_name do ffprobe tem de ter um destes
    "mp4": ("mov", "mp4", "m4a"), "webm": ("matroska", "webm"), "mp3": ("mp3",), "wav": ("wav",), "ogg": ("ogg",),
    "png": ("png_pipe", "apng", "image2"), "jpg": ("jpeg_pipe", "image2", "mjpeg"), "webp": ("webp_pipe", "image2", "webp"),
}


class Reprovado(Exception):
    """O arquivo não passou numa das checagens (a mensagem diz qual, em português)."""


# ---------------------------------------------------------------- assinatura (primeiros bytes)
def tipo_pela_assinatura(cabeca: bytes) -> str | None:
    """Tipo real pelos primeiros bytes: mp4, webm, mp3, wav, ogg, png, jpg, webp, ou o tipo perigoso (exe, elf,
    zip, script, pdf...). None = desconhecido."""
    c = cabeca
    if c[:2] == b"MZ":
        return "exe"
    if c[:4] == b"\x7fELF":
        return "elf"
    if c[:4] in (b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
        return "macho"
    if c[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08") or c[:6] == b"7z\xbc\xaf\x27\x1c" or c[:4] == b"Rar!":
        return "compactado"
    if c[:4] == b"%PDF":
        return "pdf"
    if c[:2] == b"#!":
        return "script"
    if len(c) >= 12 and c[4:8] == b"ftyp":
        return "mp4"
    if c[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if c[:4] == b"RIFF" and c[8:12] == b"WAVE":
        return "wav"
    if c[:4] == b"RIFF" and c[8:12] == b"WEBP":
        return "webp"
    if c[:4] == b"OggS":
        return "ogg"
    if c[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if c[:3] == b"\xff\xd8\xff":
        return "jpg"
    if c[:3] == b"ID3" or (len(c) >= 2 and c[0] == 0xFF and (c[1] & 0xE0) == 0xE0 and _cabecalho_mp3(c[:4])):
        return "mp3"
    texto = c[:512].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if texto.startswith((b"<", b"function", b"var ", b"const ", b"import ", b"@echo", b"set ", b"powershell",
                         b"dim ", b"on error", b"wscript", b"createobject", b"[autorun]")):
        return "script"
    return None


_NOME_PERIGOSO = {"exe": "um programa do Windows (.exe)", "elf": "um programa", "macho": "um programa",
                  "compactado": "um arquivo compactado", "pdf": "um PDF", "script": "um script ou página"}


# ---------------------------------------------------------------- estrutura até o fim do arquivo
def _fim_mp4(f, tam: int) -> int:
    """Bytes que sobram depois dos átomos de topo (0 = o arquivo é só o MP4)."""
    pos = 0
    vistos = set()
    while pos < tam:
        f.seek(pos)
        h = f.read(16)
        if len(h) < 8:
            return tam - pos
        n, tipo = struct.unpack(">I4s", h[:8])
        if not all(32 <= b < 127 for b in tipo):
            return tam - pos
        if n == 1:
            if len(h) < 16:
                return tam - pos
            n = struct.unpack(">Q", h[8:16])[0]
            if n < 16:
                return tam - pos
        elif n == 0:
            n = tam - pos                     # "até o fim do arquivo"
        elif n < 8:
            return tam - pos
        if pos + n > tam:
            raise Reprovado("o vídeo está cortado (incompleto)")
        vistos.add(tipo)
        pos += n
    if b"moov" not in vistos:
        raise Reprovado("o MP4 não tem o índice do vídeo (moov)")
    return 0


def _vint(f):
    """Inteiro de tamanho variável do EBML (Matroska/WebM): (valor, bytes lidos, desconhecido?)."""
    b = f.read(1)
    if not b:
        return None, 0, False
    p = b[0]
    n = 1
    mask = 0x80
    while n <= 8 and not (p & mask):
        mask >>= 1
        n += 1
    if n > 8:
        return None, 1, False
    valor = p & (mask - 1)
    resto = f.read(n - 1)
    if len(resto) < n - 1:
        return None, n, False
    for x in resto:
        valor = (valor << 8) | x
    desconhecido = valor == (1 << (7 * n)) - 1
    return valor, n, desconhecido


def _fim_webm(f, tam: int) -> int:
    pos = 0
    tem_segmento = False
    while pos < tam:
        f.seek(pos)
        b = f.read(1)
        if not b:
            break
        n_id = 1
        mask = 0x80
        while n_id <= 4 and not (b[0] & mask):
            mask >>= 1
            n_id += 1
        if n_id > 4:
            return tam - pos
        ident = b + f.read(n_id - 1)
        tamanho, n_tam, desconhecido = _vint(f)
        if tamanho is None:
            return tam - pos
        if ident == b"\x18\x53\x80\x67":
            tem_segmento = True
        if desconhecido:                       # segmento "até o fim" (gravação ao vivo)
            return 0 if tem_segmento else tam - pos
        fim = pos + n_id + n_tam + tamanho
        if fim > tam:
            raise Reprovado("o vídeo está cortado (incompleto)")
        if ident not in (b"\x1a\x45\xdf\xa3", b"\x18\x53\x80\x67", b"\xec"):   # cabeçalho, segmento, enchimento
            return tam - pos
        pos = fim
    if not tem_segmento:
        raise Reprovado("o WebM não tem o conteúdo do vídeo")
    return 0


def _fim_riff(f, tam: int) -> int:
    f.seek(4)
    n = struct.unpack("<I", f.read(4))[0]
    fim = 8 + n + (n & 1)
    if fim > tam + 1:
        raise Reprovado("o arquivo está cortado (incompleto)")
    return max(tam - fim, 0)


def _fim_png(f, tam: int) -> int:
    pos = 8
    while pos + 12 <= tam:
        f.seek(pos)
        n, tipo = struct.unpack(">I4s", f.read(8))
        pos += 12 + n
        if tipo == b"IEND":
            if pos > tam:
                raise Reprovado("a imagem está cortada (incompleta)")
            return tam - pos
    raise Reprovado("a imagem está cortada (sem o fim do PNG)")


def _fim_jpg(f, tam: int) -> int:
    """JPEG: a última marca de fim (FFD9) tem de estar no fim (até 16 bytes de enchimento)."""
    ler = min(tam, 64 * 1024)
    f.seek(tam - ler)
    rabo = f.read(ler)
    k = rabo.rfind(b"\xff\xd9")
    if k < 0:
        raise Reprovado("a imagem está cortada (sem o fim do JPEG)")
    sobra = ler - (k + 2)
    return 0 if sobra <= 16 and not rabo[k + 2:].strip(b"\x00") else sobra


def _fim_ogg(f, tam: int) -> int:
    pos = 0
    while pos + 27 <= tam:
        f.seek(pos)
        h = f.read(27)
        if h[:4] != b"OggS":
            break
        nseg = h[26]
        lac = f.read(nseg)
        if len(lac) < nseg:
            raise Reprovado("o áudio está cortado (incompleto)")
        prox = pos + 27 + nseg + sum(lac)
        if prox > tam:
            raise Reprovado("o áudio está cortado (incompleto)")
        pos = prox
    sobra = tam - pos
    return 0 if sobra <= TOLERANCIA_ETIQUETA else sobra


_BR = {  # kbit/s: (versão MPEG, camada) -> tabela
    (1, 1): [0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448],
    (1, 2): [0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384],
    (1, 3): [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    (2, 1): [0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256],
    (2, 2): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}
_SR = {1: [44100, 48000, 32000], 2: [22050, 24000, 16000], 25: [11025, 12000, 8000]}


def _cabecalho_mp3(h: bytes):
    """Tamanho do quadro MPEG de áudio que começa em h (4 bytes), ou None se não for um cabeçalho válido."""
    if len(h) < 4 or h[0] != 0xFF or (h[1] & 0xE0) != 0xE0:
        return None
    ver_b = (h[1] >> 3) & 3
    cam_b = (h[1] >> 1) & 3
    br_i = h[2] >> 4
    sr_i = (h[2] >> 2) & 3
    pad = (h[2] >> 1) & 1
    if ver_b == 1 or cam_b == 0 or br_i in (0, 15) or sr_i == 3:
        return None
    versao = {3: 1, 2: 2, 0: 25}[ver_b]
    camada = {3: 1, 2: 2, 1: 3}[cam_b]
    tabela = _BR[(1, camada)] if versao == 1 else _BR[(2, 1 if camada == 1 else 2)]
    br = tabela[br_i] * 1000
    sr = _SR[versao][sr_i]
    if camada == 1:
        return (12 * br // sr + pad) * 4
    if camada == 3 and versao != 1:
        return 72 * br // sr + pad
    return 144 * br // sr + pad


def _fim_mp3(f, tam: int) -> int:
    f.seek(0)
    h = f.read(10)
    pos = 0
    if h[:3] == b"ID3" and len(h) == 10:
        n = (h[6] & 0x7F) << 21 | (h[7] & 0x7F) << 14 | (h[8] & 0x7F) << 7 | (h[9] & 0x7F)
        pos = 10 + n + (10 if h[5] & 0x10 else 0)
    # pula enchimento depois do ID3 até o primeiro quadro (no máximo 64 KB)
    f.seek(pos)
    janela = f.read(65536)
    k = 0
    while k + 4 <= len(janela) and _cabecalho_mp3(janela[k:k + 4]) is None:
        k += 1
    if k + 4 > len(janela):
        raise Reprovado("não achei o áudio MP3 dentro do arquivo")
    pos += k
    quadros = 0
    while pos + 4 <= tam:
        f.seek(pos)
        n = _cabecalho_mp3(f.read(4))
        if not n or n < 24:
            break
        if pos + n > tam:                      # último quadro incompleto: o resto conta como sobra
            break
        pos += n
        quadros += 1
    if quadros < 2:
        raise Reprovado("o MP3 não tem quadros de áudio válidos")
    sobra = tam - pos
    return 0 if sobra <= TOLERANCIA_ETIQUETA else sobra


_FIM = {"mp4": _fim_mp4, "webm": _fim_webm, "wav": _fim_riff, "webp": _fim_riff, "png": _fim_png, "jpg": _fim_jpg,
        "ogg": _fim_ogg, "mp3": _fim_mp3}


def bytes_sobrando(caminho: Path, tipo: str) -> int:
    tam = caminho.stat().st_size
    with open(caminho, "rb") as f:
        return _FIM[tipo](f, tam)


# ---------------------------------------------------------------- ffprobe
def sondar(caminho: Path, tipo_real: str, trilha: str) -> dict:
    """ffprobe abre o arquivo e acha a trilha esperada. Devolve {duracao, largura, altura, codec, pix_fmt, audio}."""
    try:
        r = subprocess.run([midia.FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                            str(caminho)], capture_output=True, timeout=60, creationflags=_FLAGS)
    except (OSError, subprocess.TimeoutExpired):
        raise Reprovado("o ffprobe não conseguiu abrir o arquivo") from None
    if r.returncode != 0:
        raise Reprovado("o ffprobe não reconheceu o arquivo como mídia")
    try:
        d = json.loads(r.stdout or b"{}")
    except ValueError:
        raise Reprovado("o ffprobe não reconheceu o arquivo como mídia") from None
    fmt = str((d.get("format") or {}).get("format_name") or "")
    if not any(x in fmt.split(",") for x in FORMATOS[tipo_real]):
        raise Reprovado(f"o conteúdo não é do tipo da extensão (o ffprobe leu “{fmt or '?'}”)")
    streams = d.get("streams") or []
    videos = [s for s in streams if s.get("codec_type") == "video"]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    if trilha in ("video", "imagem") and not videos:
        raise Reprovado("não tem imagem (trilha de vídeo)")
    if trilha == "audio" and not audios:
        raise Reprovado("não tem som (trilha de áudio)")
    alvo = videos[0] if trilha in ("video", "imagem") else audios[0]
    codec = str(alvo.get("codec_name") or "")
    if not (codec in CODECS[trilha] or (trilha == "audio" and codec.startswith("pcm_"))):
        raise Reprovado(f"formato de {'imagem' if trilha != 'audio' else 'som'} não aceito ({codec or '?'})")
    try:
        dur = float((d.get("format") or {}).get("duration") or alvo.get("duration") or 0)
    except (TypeError, ValueError):
        dur = 0.0
    if trilha != "imagem" and not (0.03 <= dur <= DUR_MAX):
        raise Reprovado("a duração do arquivo não faz sentido para um efeito")
    w, h = int(videos[0].get("width") or 0) if videos else 0, int(videos[0].get("height") or 0) if videos else 0
    if videos and (w < 16 or h < 16 or w > 8192 or h > 8192):
        raise Reprovado("o tamanho da imagem não faz sentido")
    return {"duracao": round(dur, 3), "largura": w, "altura": h, "codec": codec,
            "pix_fmt": str(videos[0].get("pix_fmt") or "") if videos else "", "audio": bool(audios),
            "formato": fmt}


# ---------------------------------------------------------------- Windows Defender
def _mpcmdrun() -> str | None:
    if os.name != "nt":
        return None
    cands = []
    pd = os.environ.get("ProgramData") or r"C:\ProgramData"
    cands += sorted(glob.glob(os.path.join(pd, "Microsoft", "Windows Defender", "Platform", "*", "MpCmdRun.exe")),
                    reverse=True)                                  # a versão mais nova primeiro
    for pf in (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432"), r"C:\Program Files"):
        if pf:
            cands.append(os.path.join(pf, "Windows Defender", "MpCmdRun.exe"))
    return next((c for c in cands if os.path.isfile(c)), None)


def escanear_defender(caminho: Path, timeout: float = 240.0) -> dict:
    """{rodou, ameaca, texto}. Código 0 = nada encontrado; 2 = ameaça. Sem Windows/Defender: rodou=False."""
    exe = _mpcmdrun()
    if not exe:
        return {"rodou": False, "ameaca": False,
                "texto": "Windows Defender não disponível neste PC" if os.name == "nt" else "só no Windows"}
    try:
        r = subprocess.run([exe, "-Scan", "-ScanType", "3", "-File", str(Path(caminho).resolve()),
                            "-DisableRemediation"], capture_output=True, timeout=timeout, creationflags=_FLAGS)
    except subprocess.TimeoutExpired:
        return {"rodou": False, "ameaca": False, "texto": "o Windows Defender demorou demais"}
    except OSError as e:
        return {"rodou": False, "ameaca": False, "texto": f"não deu para chamar o Windows Defender ({e})"}
    if r.returncode == 0:
        return {"rodou": True, "ameaca": False, "texto": "Windows Defender: nada encontrado"}
    if r.returncode == 2:
        return {"rodou": True, "ameaca": True, "texto": "Windows Defender encontrou uma ameaça"}
    return {"rodou": False, "ameaca": False, "texto": f"o Windows Defender não conferiu (código {r.returncode})"}


# ---------------------------------------------------------------- tudo junto
def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def conferir(caminho: Path, ext: str | None = None, trilha: str | None = None, limite: int = LIMITE_PADRAO,
             tamanho_esperado: int | None = None, sha_esperado: str | None = None, antivirus: bool = True,
             escanear=None) -> dict:
    """Confere um arquivo JÁ GRAVADO (num tmp). Levanta Reprovado com o motivo; não apaga nada (quem chamou apaga).
    ext: a extensão de verdade do arquivo (da URL ou do nome no pack). trilha: "video" | "audio" | "imagem" (padrão:
    a da extensão). Devolve {tipo_real, trilha, sha256, tamanho, sobra, antivirus, **sonda}."""
    caminho = Path(caminho)
    ext = (ext or caminho.suffix).lower()
    if ext in PERIGOSAS:
        raise Reprovado("é executável, script ou compactado (não é mídia)")
    if ext not in EXTENSOES:
        raise Reprovado(f"o tipo {ext or 'sem extensão'} não é aceito (só áudio, vídeo e imagem)")
    tipo_esperado, trilha_ext = EXTENSOES[ext]
    trilha = trilha or trilha_ext
    tam = caminho.stat().st_size
    if tam == 0:
        raise Reprovado("o arquivo veio vazio")
    if tam > limite:
        raise Reprovado(f"o arquivo é grande demais ({tam / 1e6:.0f} MB; máximo {limite / 1e6:.0f} MB)")
    if tamanho_esperado and not (0.9 * tamanho_esperado <= tam <= 1.1 * tamanho_esperado):
        raise Reprovado(f"o tamanho não bate com o da lista ({tam:,} bytes; esperado ~{tamanho_esperado:,})"
                        .replace(",", "."))
    with open(caminho, "rb") as f:
        cabeca = f.read(64)
    real = tipo_pela_assinatura(cabeca)
    if real in _NOME_PERIGOSO:
        raise Reprovado(f"é {_NOME_PERIGOSO[real]} disfarçado de {ext}")
    if real != tipo_esperado:
        raise Reprovado(f"o conteúdo não é {ext} de verdade (assinatura {real or 'desconhecida'})")
    sobra = bytes_sobrando(caminho, real)
    if sobra:
        raise Reprovado(f"tem {sobra:,} bytes estranhos grudados no fim do arquivo".replace(",", "."))
    sonda = sondar(caminho, real, trilha)
    dig = sha256(caminho)
    if sha_esperado and dig.lower() != str(sha_esperado).lower():
        raise Reprovado("o arquivo não é o mesmo que foi conferido antes (sha256 diferente)")
    av = {"rodou": False, "ameaca": False, "texto": "não verificado"}
    if antivirus:
        av = (escanear or escanear_defender)(caminho)
        if av.get("ameaca"):
            raise Reprovado("o Windows Defender encontrou uma ameaça no arquivo")
    return {"tipo_real": real, "trilha": trilha, "sha256": dig, "tamanho": tam, "sobra": sobra,
            "antivirus": av, **sonda}
