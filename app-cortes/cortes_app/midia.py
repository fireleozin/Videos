"""Utilitários de mídia: leitura de propriedades, áudio e escolha do encoder."""
import json
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
# Decodificação pela placa de vídeo quando houver (o 4K da GoPro pesa no processador). Desligue com CORTES_SEM_GPU=1.
import os as _os
HWACCEL = [] if _os.environ.get("CORTES_SEM_GPU") else ["-hwaccel", "auto"]
# Não abrir janela de console a cada chamada no Windows
_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def rodar(args, timeout: float | None = None, **kw):
    """Executa um comando e levanta erro com a saída do ffmpeg se falhar. timeout (s): passou disso, o processo
    é encerrado e vira RuntimeError (ffmpeg travado num driver de vídeo não segura o app para sempre)."""
    try:
        r = subprocess.run(args, capture_output=True, creationflags=_FLAGS, timeout=timeout, **kw)
    except subprocess.TimeoutExpired as e:      # o subprocess.run já matou o processo
        raise RuntimeError(f"Tempo esgotado ({timeout:.0f} s) ao executar {args[0]}") from e
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace")[-3000:]
        raise RuntimeError(f"Falha ao executar {args[0]}:\n{err}")
    return r


@dataclass
class InfoVideo:
    caminho: str
    duracao: float
    largura: int      # já considerando a rotação (como aparece na tela)
    altura: int
    fps: float
    tem_audio: bool

    @property
    def vertical(self) -> bool:
        return self.altura > self.largura


def info(caminho: str) -> InfoVideo:
    r = rodar([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", caminho])
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s.get("codec_type") == "video")
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = rot or int(float(v.get("tags", {}).get("rotate", 0) or 0))
    if abs(rot) % 180 == 90:          # vídeo de celular gravado em pé
        w, h = h, w
    num, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    dur = float(d["format"].get("duration") or v.get("duration") or 0)
    audio = any(s.get("codec_type") == "audio" for s in d["streams"])
    return InfoVideo(caminho, dur, w, h, fps if 1 < fps < 241 else 30.0, audio)


def audio_16k(caminho: str, inicio: float = 0.0, duracao: float | None = None) -> np.ndarray:
    """Áudio mono 16 kHz em float32 (formato que o Whisper usa)."""
    args = [FFMPEG, "-v", "error", "-ss", f"{inicio:.3f}"]
    if duracao:
        args += ["-t", f"{duracao:.3f}"]
    args += ["-i", caminho, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    return np.frombuffer(rodar(args).stdout, dtype=np.float32)


@lru_cache(maxsize=1)
def encoders_disponiveis() -> set:
    try:
        r = rodar([FFMPEG, "-hide_banner", "-encoders"])
        return {ln.split()[1] for ln in r.stdout.decode().splitlines() if ln.strip().startswith("V")}
    except Exception:
        return set()


@lru_cache(maxsize=4)
def _encoder_funciona(nome: str) -> bool:
    """Testa de verdade (a placa pode não estar presente mesmo com o encoder compilado)."""
    try:
        rodar([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.5",
               "-c:v", nome, "-f", "null", "-"])
        return True
    except Exception:
        return False


def escolher_encoder(preferencia: str = "auto") -> str:
    if preferencia not in ("auto", ""):
        return preferencia
    for enc in ("h264_amf", "h264_nvenc", "h264_qsv"):   # AMD (RX 6600), NVIDIA, Intel
        if enc in encoders_disponiveis() and _encoder_funciona(enc):
            return enc
    return "libx264"


# Ajustes recomendados pela AMD para a melhor qualidade no h264_amf (placas RDNA2 como a RX 6600).
# Os nomes das opções mudam entre versões do FFmpeg: testamos antes e, se falhar, usamos o básico.
_AMF_BASICO = ["-c:v", "h264_amf", "-quality", "quality", "-rc", "vbr_peak", "-b:v", "12M", "-maxrate", "16M"]
_AMF_AVANCADO = _AMF_BASICO + ["-vbaq", "true", "-preanalysis", "true", "-preencode", "true", "-bf", "3",
                               "-pa_lookahead_buffer_depth", "40", "-pa_taq_mode", "2"]


@lru_cache(maxsize=1)
def _amf_avancado_ok() -> bool:
    try:
        rodar([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=1", "-pix_fmt", "yuv420p"]
              + _AMF_AVANCADO + ["-f", "null", "-"])
        return True
    except Exception:
        return False


def args_encoder(enc: str) -> list:
    if enc == "h264_amf":
        return list(_AMF_AVANCADO if _amf_avancado_ok() else _AMF_BASICO)
    if enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "20", "-b:v", "0"]
    if enc == "h264_qsv":
        return ["-c:v", "h264_qsv", "-global_quality", "21"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high"]


@lru_cache(maxsize=1)
def versao_ffmpeg() -> int:
    """Versão principal do FFmpeg instalado (0 se não der para saber)."""
    try:
        import re
        linha = rodar([FFMPEG, "-hide_banner", "-version"]).stdout.decode("utf-8", "replace").splitlines()[0]
        m = re.search(r"version\D*(\d+)", linha)
        return int(m.group(1)) if m else 0
    except Exception:
        return 0


def args_filtro_arquivo(nome: str) -> list:
    """Lê o filtro de um arquivo (evita o limite de tamanho da linha de comando do Windows).
    O FFmpeg 7+ trocou -filter_complex_script por -/filter_complex."""
    return ["-/filter_complex", nome] if versao_ffmpeg() >= 7 else ["-filter_complex_script", nome]


def deep_filter() -> str | None:
    """Limpador de ruído DeepFilterNet (motor, rua). Instalado pelo instalador em ferramentas/deepfilter."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent.parent
    for c in (raiz / "ferramentas" / "deepfilter" / "deep-filter.exe", raiz / "ferramentas" / "deepfilter" / "deep-filter"):
        if c.is_file():
            return str(c)
    return shutil.which("deep-filter")


def limpar_voz(video: str, saida: str, pasta_trabalho: str, atenuacao_db: int = 20,
               manter_desde: float | None = None, mistura=None, fade_fim: float | None = None) -> bool:
    """Tira o ruído do carro do áudio do vídeo pronto (o vídeo não é recodificado). False se não deu.
    mistura (efeitos.Mistura): efeitos sonoros e música entram DEPOIS da limpeza (o limpador os apagaria).
    fade_fim (s): duração do vídeo; o áudio some em 0,2 s no fim (o loudnorm daqui desfaz a fade de antes)."""
    import os
    from pathlib import Path
    exe = deep_filter()
    if not exe:
        return False
    pt = Path(pasta_trabalho) / "voz"
    pt.mkdir(parents=True, exist_ok=True)
    bruto = pt / "audio.wav"
    try:
        rodar([FFMPEG, "-v", "error", "-y", "-i", video, "-vn", "-ac", "2", "-ar", "48000", str(bruto)])
        rodar([exe, "-a", str(atenuacao_db), "-D", str(bruto), "-o", str(pt / "limpo")])
        limpo = pt / "limpo" / "audio.wav"
        if not limpo.exists():
            return False
        if manter_desde:   # tela final: o som ambiente de lá fica como estava (o limpador o apagaria)
            filtro = (f"[1:a]atrim=end={manter_desde:.3f},loudnorm=I=-14:TP=-2.0:LRA=11,aresample=48000,afade=t=in:d=0.03[a1];"
                      f"[0:a]atrim=start={manter_desde:.3f},asetpts=PTS-STARTPTS,aresample=48000[a2];"
                      f"[a1][a2]concat=n=2:v=0:a=1[a]")
        else:
            filtro = "[1:a]loudnorm=I=-14:TP=-2.0:LRA=11,aresample=48000,afade=t=in:d=0.03[a]"   # sem pico no início
        extras, rot = [], "[a]"
        if mistura is not None and not mistura.vazia():
            extras = mistura.entradas()
            filtro += ";" + mistura.filtro("[a]", 2, "am")
            rot = "[am]"
        filtro, rot = _com_fade_fim(filtro, rot, fade_fim)
        rodar([FFMPEG, "-v", "error", "-y", "-i", video, "-i", str(limpo)] + extras + ["-filter_complex", filtro,
               "-map", "0:v", "-map", rot, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", saida])
        return os.path.getsize(saida) > 0
    except Exception:
        return False


def _com_fade_fim(filtro: str, rot: str, fade_fim: float | None, dur: float = 0.2) -> tuple:
    """Acrescenta a fade de saída do áudio (últimos 0,2 s do vídeo) no fim do filtro."""
    if not fade_fim or fade_fim <= 0:
        return filtro, rot
    d = min(dur, max(fade_fim / 4, 0.05))
    return filtro + f";{rot}afade=t=out:st={max(fade_fim - d, 0):.3f}:d={d:.3f}[afimx]", "[afimx]"


def misturar_audio(video: str, saida: str, mistura, fade_fim: float | None = None) -> bool:
    """Põe efeitos sonoros/música no áudio de um vídeo pronto (o vídeo não é recodificado). Usado quando a
    limpeza da voz falha depois de o vídeo já ter sido montado sem eles."""
    import os
    try:
        filtro, rot = _com_fade_fim(mistura.filtro("[0:a]", 1, "am"), "[am]", fade_fim)
        rodar([FFMPEG, "-v", "error", "-y", "-i", video] + mistura.entradas() + ["-filter_complex", filtro,
               "-map", "0:v", "-map", rot, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", saida])
        return os.path.getsize(saida) > 0
    except Exception:
        return False
