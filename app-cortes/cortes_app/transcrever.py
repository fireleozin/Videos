"""Transcrição com Whisper (faster-whisper), com cache por arquivo."""
import hashlib
import json
import os
from pathlib import Path

from . import config, midia

_modelo = None
_modelo_nome = None
# a transcrição tende a "corrigir" a fala para o português padrão; isto puxa para o jeito falado
PROMPT_COLOQUIAL = ("Transcrição fiel da fala coloquial brasileira, do jeito que a pessoa falou, sem corrigir: "
                    "tô, tá, pra, pro, cê, memo, né, tamo, vamo, num, véi, mano, tipo, aí.")


def _chave_cache(caminho: str, modelo: str) -> str:
    st = os.stat(caminho)
    base = f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|{modelo}|coloquial2"
    return hashlib.sha1(base.encode()).hexdigest()[:16]


def _carregar_modelo(nome: str, threads: int):
    global _modelo, _modelo_nome
    if _modelo is None or _modelo_nome != nome:
        from faster_whisper import WhisperModel
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        _modelo = WhisperModel(nome, device="cpu", compute_type="int8",
                               download_root=str(config.MODELOS), cpu_threads=threads or 0)
        _modelo_nome = nome
    return _modelo


def transcrever(caminho: str, cfg: dict, progresso=None) -> dict:
    """Retorna {'duracao', 'segmentos': [{ini, fim, texto}], 'palavras': [[ini, fim, palavra]]}."""
    nome = cfg.get("whisper_modelo", "large-v3-turbo")
    arq_cache = config.CACHE / f"{_chave_cache(caminho, nome)}.json"
    if arq_cache.exists():
        return json.loads(arq_cache.read_text(encoding="utf-8"))

    inf = midia.info(caminho)
    if not inf.tem_audio:
        res = {"duracao": inf.duracao, "segmentos": [], "palavras": []}
    else:
        modelo = _carregar_modelo(nome, int(cfg.get("whisper_threads") or 0))
        audio = midia.audio_16k(caminho)
        segs, _ = modelo.transcribe(
            audio, language="pt", word_timestamps=True, vad_filter=True, beam_size=5,
            condition_on_previous_text=False, initial_prompt=PROMPT_COLOQUIAL,
            # mais sensível que o padrão (0,5): senão a voz baixa de quem está no banco de trás (passageiro) some
            vad_parameters=dict(threshold=0.3, min_silence_duration_ms=800, speech_pad_ms=400))
        segmentos, palavras = [], []
        for s in segs:
            segmentos.append({"ini": round(float(s.start), 2), "fim": round(float(s.end), 2), "texto": s.text.strip()})
            for w in s.words or []:
                if w.word.strip():
                    palavras.append([round(float(w.start), 2), round(float(w.end), 2), w.word.strip(), round(float(w.probability), 2)])
            if progresso and inf.duracao:
                progresso(min(s.end / inf.duracao, 1.0))
        res = {"duracao": inf.duracao, "segmentos": segmentos, "palavras": palavras}

    config.CACHE.mkdir(parents=True, exist_ok=True)
    arq_cache.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res
