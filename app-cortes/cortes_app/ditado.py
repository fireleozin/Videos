"""1.4.1: ditar o "Pedido para este vídeo" pelo microfone.

O áudio gravado no navegador (webm/opus, até ~60 s) é transcrito AQUI no PC, com o mesmo faster-whisper do app
(o modelo já carregado é reaproveitado), em português: funciona sem internet e não custa nada. Nada de Web Speech API
(no Chrome/Edge ela manda o áudio para o Google e falha sem internet). O arquivo temporário fica em dados/tmp (no D:,
Regra 0) e é apagado logo depois.
"""
import re
import uuid
from pathlib import Path

from . import config

MAX_BYTES = 6 * 1024 * 1024          # ~60 s de opus sobra muito
MAX_SEGUNDOS = 75.0


class ErroDitado(Exception):
    pass


def _texto(segmentos) -> str:
    t = " ".join(str(getattr(s, "text", s) or "").strip() for s in segmentos)
    return re.sub(r"\s+", " ", t).strip()


def transcrever_arquivo(caminho: Path, cfg: dict | None = None) -> str:
    from . import midia, transcrever
    cfg = cfg or config.carregar()
    modelo = transcrever._carregar_modelo(cfg.get("whisper_modelo", "large-v3-turbo"), int(cfg.get("whisper_threads") or 0))
    # 1.7.4: o som é lido pelo FFmpeg do app; dando o arquivo, o faster-whisper usa o PyAV, e o PyAV 19 quebra essa leitura
    segs, info = modelo.transcribe(midia.audio_16k(str(caminho)), language="pt", vad_filter=True, beam_size=1,
                                   condition_on_previous_text=False)
    if getattr(info, "duration", 0) and float(info.duration) > MAX_SEGUNDOS:
        raise ErroDitado("A gravação passou de 1 minuto. Grave um pedido mais curto.")
    return _texto(segs)


def transcrever_bytes(dados: bytes, sufixo: str = ".webm") -> str:
    """O pedido ditado de um lote (até 600 caracteres)."""
    from .pedido import limpar_pedido
    return limpar_pedido(_ouvir(dados, sufixo))


def ditar_no_chat(dados: bytes, sufixo: str = ".webm") -> dict:
    """Microfone do chat: {"texto", "aviso"}. Cabe 1 minuto de fala; se passar, o aviso diz até onde foi."""
    from .pedido import limpar_com_aviso
    texto, aviso = limpar_com_aviso(_ouvir(dados, sufixo))
    return {"texto": texto, "aviso": aviso}


def _ouvir(dados: bytes, sufixo: str) -> str:
    """Grava num temporário de dados/tmp, transcreve e apaga (sempre)."""
    if not dados:
        raise ErroDitado("Não chegou nenhum áudio. Tente gravar de novo.")
    if len(dados) > MAX_BYTES:
        raise ErroDitado("Gravação grande demais (máximo 1 minuto).")
    pasta = config.DADOS / "tmp"
    pasta.mkdir(parents=True, exist_ok=True)
    sufixo = sufixo if re.fullmatch(r"\.(webm|ogg|wav|m4a|mp4|mp3)", sufixo or "") else ".webm"
    arq = pasta / f"pedido_{uuid.uuid4().hex}{sufixo}"
    try:
        arq.write_bytes(dados)
        try:
            return transcrever_arquivo(arq)
        except ErroDitado:
            raise
        except Exception as e:  # noqa: BLE001
            raise ErroDitado(f"Não consegui ouvir a gravação ({type(e).__name__}). Tente de novo ou digite o pedido.")
    finally:
        try:
            arq.unlink(missing_ok=True)
        except OSError:
            pass
