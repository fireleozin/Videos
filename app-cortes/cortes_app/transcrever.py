"""Transcrição com Whisper (faster-whisper), com cache por arquivo.

Cache: dados/cache/<chave>.json, chave = sha1(nome|tamanho|mtime|modelo|versão)[:16]. Quando a versão da
transcrição muda (ex.: VAD mais sensível), os vídeos JÁ transcritos continuam usando a transcrição antiga: é ela
que o Claude analisou e que o lote usa para os tempos dos cortes. A versão nova vale só para vídeos novos.
"""
import hashlib
import inspect
import json
import os
import re
import threading
import time
import unicodedata
import uuid
from pathlib import Path

from . import config, midia

_modelo = None
_modelo_nome = None
# a transcrição tende a "corrigir" a fala para o português padrão; isto puxa para o jeito falado
PROMPT_COLOQUIAL = ("Transcrição fiel da fala coloquial brasileira, do jeito que a pessoa falou, sem corrigir: "
                    "tô, tá, pra, pro, cê, memo, né, tamo, vamo, num, véi, mano, tipo, aí.")

# Versão atual primeiro; depois as anteriores, da mais nova para a mais velha ("" = a primeira, sem sufixo).
# coloquial3 = coloquial2 (VAD sensível) + filtro de alucinação. NUNCA tire versões daqui: é o que mantém as
# transcrições dos lotes que já existem.
VERSAO = "coloquial3"
VERSOES_ANTIGAS = ("coloquial2", "coloquial1", "")

# Frases que o Whisper inventa em trecho de ruído/silêncio (vêm das legendas da internet em que ele foi treinado).
# Só valem quando o segmento INTEIRO é só isso.
_SEMPRE_INVENTADAS = ("legendas pela comunidade", "legenda pela comunidade", "legendado por", "legendas por",
                      "legenda por", "legendas e revisao", "subtitulos por", "transcricao e legendas", "traducao por")
_TALVEZ_INVENTADAS = {
    "obrigado por assistir", "obrigada por assistir", "obrigado por assistirem", "obrigada por assistirem",
    "obrigado por ver", "obrigado por assistir ao video", "obrigado por assistir o video",
    "inscreva se no canal", "se inscreva no canal", "inscrevase no canal", "inscreva se", "se inscreva",
    "deixe seu like", "deixa seu like", "ative o sininho", "ativa o sininho", "ate o proximo video",
    "ate a proxima", "tchau tchau", "tchau tchau tchau", "obrigado", "obrigada", "muito obrigado",
    "muito obrigada",
}


def _chave_cache(caminho: str, modelo: str, versao: str = VERSAO) -> str:
    st = os.stat(caminho)
    base = f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|{modelo}"
    if versao:
        base += f"|{versao}"
    return hashlib.sha1(base.encode()).hexdigest()[:16]


def _ler_cache(arq: Path) -> dict | None:
    """Transcrição do cache, ou None se não existe / está estragada (gravação interrompida)."""
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("segmentos"), list) or not isinstance(d.get("palavras"), list):
        return None
    return d


def em_cache(caminho: str, cfg: dict) -> dict | None:
    """Transcrição já feita deste vídeo (versão atual ou, se não houver, a mais nova das antigas)."""
    nome = cfg.get("whisper_modelo", "large-v3-turbo")
    for versao in (VERSAO,) + VERSOES_ANTIGAS:
        d = _ler_cache(config.CACHE / f"{_chave_cache(caminho, nome, versao)}.json")
        if d is not None:
            return d
    return None


def _carregar_modelo(nome: str, threads: int):
    global _modelo, _modelo_nome
    if _modelo is None or _modelo_nome != nome:
        from faster_whisper import WhisperModel
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        _modelo = WhisperModel(nome, device="cpu", compute_type="int8",
                               download_root=str(config.MODELOS), cpu_threads=threads or 0)
        _modelo_nome = nome
    return _modelo


# ---------------------------------------------------------------- trava (um Whisper por vídeo de cada vez)
# O servidor e os processos de fundo (pipeline) podem pedir a transcrição do mesmo vídeo ao mesmo tempo. A trava é
# um arquivo criado de forma exclusiva ao lado do cache; quem está transcrevendo "toca" o arquivo a cada poucos
# segundos. Quem chega depois espera e lê o cache. Trava sem toque há muito tempo = processo que morreu.
_TOQUE = 5.0          # s entre toques de quem está transcrevendo
_VELHA = 60.0         # s sem toque para achar que o dono morreu
_travas_locais: dict = {}
_travas_locais_lock = threading.Lock()


def _trava_local(chave: str) -> threading.Lock:
    with _travas_locais_lock:
        return _travas_locais.setdefault(chave, threading.Lock())


class _TravaArquivo:
    def __init__(self, arq: Path):
        self.arq = arq
        self.token = uuid.uuid4().hex
        self._parar = threading.Event()
        self._tocador = None

    def tentar(self) -> bool:
        try:
            fd = os.open(str(self.arq), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):      # PermissionError: Windows apagando o arquivo agora
            return False
        try:
            os.write(fd, f"{os.getpid()} {self.token}".encode())
        finally:
            os.close(fd)
        self._tocador = threading.Thread(target=self._tocar, name="trava-transcricao", daemon=True)
        self._tocador.start()
        return True

    def _tocar(self) -> None:
        while not self._parar.wait(_TOQUE):
            try:
                os.utime(self.arq, None)
            except OSError:
                pass

    def soltar(self) -> None:
        self._parar.set()
        try:
            if self.arq.read_text().split(" ")[-1] == self.token:
                self.arq.unlink(missing_ok=True)
        except OSError:
            pass


def limpar_travas(idade: float = 3600.0) -> int:
    """Na abertura do app: apaga travas de transcrição que sobraram de um processo que morreu (o dono toca a trava
    a cada poucos segundos, então uma trava parada há mais de `idade` s é sobra)."""
    n = 0
    for p in config.CACHE.glob("*.transcrevendo") if config.CACHE.is_dir() else []:
        i = _idade(p)
        if i is not None and i > idade:
            try:
                p.unlink(missing_ok=True)
                n += 1
            except OSError:
                pass
    return n


def _idade(arq: Path) -> float | None:
    try:
        return time.time() - arq.stat().st_mtime
    except OSError:
        return None


def _pegar_trava(arq_trava: Path, caminho: str, cfg: dict):
    """Devolve ("cache", transcrição) se outro terminou enquanto esperava, ou ("trava", _TravaArquivo)."""
    suspeita = None                      # (mtime visto) da trava que parece abandonada
    while True:
        d = em_cache(caminho, cfg)
        if d is not None:
            return "cache", d
        t = _TravaArquivo(arq_trava)
        if t.tentar():
            d = em_cache(caminho, cfg)   # pode ter terminado entre a leitura e a trava
            if d is not None:
                t.soltar()
                return "cache", d
            return "trava", t
        idade = _idade(arq_trava)
        if idade is not None and idade > _VELHA:
            try:
                mt = arq_trava.stat().st_mtime
            except OSError:
                mt = None
            if suspeita is not None and mt == suspeita:
                # parada há mais de _VELHA e sem nenhum toque durante mais um ciclo (PC voltando da suspensão
                # retoma os toques; processo morto não): o dono morreu
                try:
                    arq_trava.unlink(missing_ok=True)
                except OSError:
                    pass
                suspeita = None
                continue
            suspeita = mt
            time.sleep(_TOQUE * 3)
            continue
        suspeita = None
        time.sleep(1.0)


# ---------------------------------------------------------------- filtro de alucinação
def _normalizar(txt: str) -> str:
    t = unicodedata.normalize("NFKD", txt.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(t.split())


_PROMPT_NORM = _normalizar(PROMPT_COLOQUIAL)


def _inventado(texto: str, no_speech: float, logprob: float, prob_palavras: float | None, compressao: float) -> bool:
    """True se o segmento parece frase inventada pelo Whisper (e não fala de verdade)."""
    n = _normalizar(texto)
    if not n:
        return True
    if no_speech > 0.6 and logprob < -1.0:                     # "não tem fala aqui" e pouca certeza no texto
        return True
    if "amara org" in n or any(n.startswith(f) for f in _SEMPRE_INVENTADAS):
        return True
    if len(n.split()) >= 4 and n in _PROMPT_NORM:               # repetiu o próprio prompt
        return True
    if n in _TALVEZ_INVENTADAS:
        # "tchau tchau", "obrigado por assistir"... também são ditos de verdade (passageiro descendo, fim do vlog):
        # só descarta quando o Whisper não está seguro do que ouviu
        incerto = (no_speech > 0.3 or logprob < -0.6 or compressao > 2.4
                   or (prob_palavras is not None and prob_palavras < 0.6))
        return incerto
    return False


# hallucination_silence_threshold do faster-whisper (>= 1.0, precisa de word_timestamps): DESLIGADO de propósito.
# Testado no faster-whisper 1.2.1 com o nosso VAD sensível, num áudio com 20 s de ruído antes da fala: com 2 s ele
# comeu o começo de uma frase real ("E aí, gente, entrou essas passageiras..."), com 8 s apagou TUDO. No carro há
# silêncio longo o tempo todo; perder fala do passageiro é pior que uma frase inventada (que o filtro por segmento
# abaixo já tira). Para religar, ponha um número de segundos aqui.
SILENCIO_ALUCINACAO: float | None = None


def _opcoes_extra(modelo) -> dict:
    """Opções que dependem da versão instalada do faster-whisper (se não tiver, segue sem)."""
    if not SILENCIO_ALUCINACAO:
        return {}
    try:
        params = inspect.signature(modelo.transcribe).parameters
    except (TypeError, ValueError):
        return {}
    return ({"hallucination_silence_threshold": float(SILENCIO_ALUCINACAO)}
            if "hallucination_silence_threshold" in params else {})


def _transcrever_agora(caminho: str, cfg: dict, nome: str, progresso=None) -> dict:
    inf = midia.info(caminho)
    if not inf.tem_audio:
        return {"duracao": inf.duracao, "segmentos": [], "palavras": []}
    modelo = _carregar_modelo(nome, int(cfg.get("whisper_threads") or 0))
    audio = midia.audio_16k(caminho)
    segs, _ = modelo.transcribe(
        audio, language="pt", word_timestamps=True, vad_filter=True, beam_size=5,
        condition_on_previous_text=False, initial_prompt=PROMPT_COLOQUIAL,
        # mais sensível que o padrão (0,5): senão a voz baixa de quem está no banco de trás (passageiro) some
        vad_parameters=dict(threshold=0.3, min_silence_duration_ms=800, speech_pad_ms=400),
        **_opcoes_extra(modelo))
    segmentos, palavras = [], []
    for s in segs:
        ws = [w for w in (s.words or []) if w.word.strip()]
        prob = (sum(float(w.probability) for w in ws) / len(ws)) if ws else None
        if progresso and inf.duracao:
            progresso(min(s.end / inf.duracao, 1.0))
        if _inventado(s.text, float(getattr(s, "no_speech_prob", 0.0) or 0.0),
                      float(getattr(s, "avg_logprob", 0.0) or 0.0), prob,
                      float(getattr(s, "compression_ratio", 0.0) or 0.0)):
            continue
        segmentos.append({"ini": round(float(s.start), 2), "fim": round(float(s.end), 2), "texto": s.text.strip()})
        for w in ws:
            palavras.append([round(float(w.start), 2), round(float(w.end), 2), w.word.strip(), round(float(w.probability), 2)])
    return {"duracao": inf.duracao, "segmentos": segmentos, "palavras": palavras}


def transcrever(caminho: str, cfg: dict, progresso=None) -> dict:
    """Retorna {'duracao', 'segmentos': [{ini, fim, texto}], 'palavras': [[ini, fim, palavra, prob]]}."""
    nome = cfg.get("whisper_modelo", "large-v3-turbo")
    d = em_cache(caminho, cfg)
    if d is not None:
        return d
    chave = _chave_cache(caminho, nome)
    arq_cache = config.CACHE / f"{chave}.json"
    config.CACHE.mkdir(parents=True, exist_ok=True)
    with _trava_local(chave):                          # threads do mesmo processo: esperam sem ficar consultando
        tipo, valor = _pegar_trava(config.CACHE / f"{chave}.transcrevendo", caminho, cfg)
        if tipo == "cache":
            return valor
        trava = valor
        try:
            res = _transcrever_agora(caminho, cfg, nome, progresso)
            config.gravar_atomico(arq_cache, json.dumps(res, ensure_ascii=False))
        finally:
            trava.soltar()
    return res
