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
# Só valem quando o segmento INTEIRO é só isso (e o próprio trecho não parece fala clara).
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
# um arquivo criado de forma exclusiva ao lado do cache, com "pid token início_do_processo"; quem está transcrevendo
# "toca" o arquivo a cada poucos segundos. Quem chega depois espera e lê o cache.
# Dono morto: se o processo do pid não existe mais (ou é outro processo com o mesmo pid), a trava é tomada na hora.
# Se não dá para saber, vale o toque: parada há mais de _VELHA s e sem toque por mais um ciclo. Processo vivo mas
# parado (PC suspenso, processo congelado) só perde a trava depois de _VELHA_VIVO s sem toque.
_TOQUE = 5.0          # s entre toques de quem está transcrevendo
_VELHA = 60.0         # s sem toque para achar que o dono morreu (quando não dá para ver o processo)
_VELHA_VIVO = 600.0   # s sem toque com o processo do dono ainda existindo
_ESPERA_AVISO = "esperando outro lote terminar de ouvir este vídeo"
_travas_locais: dict = {}
_travas_locais_lock = threading.Lock()
_minhas: set = set()                  # travas que ESTE processo tem agora (para achar trava órfã do próprio processo)


def _trava_local(chave: str) -> threading.Lock:
    with _travas_locais_lock:
        return _travas_locais.setdefault(chave, threading.Lock())


def _inicio_processo(pid: int) -> float | None:
    try:
        import psutil
        return float(psutil.Process(pid).create_time())
    except Exception:  # noqa: BLE001
        return None


_MEU_INICIO = _inicio_processo(os.getpid())


def _processo_vivo(pid: int, inicio: float | None) -> bool | None:
    """True/False se dá para saber; None se não dá. `inicio` = hora de início gravada na trava (pid reaproveitado)."""
    if pid <= 0:
        return None
    try:
        import psutil
        try:
            p = psutil.Process(pid)
            if p.status() == psutil.STATUS_ZOMBIE:
                return False
            if inicio and abs(p.create_time() - inicio) > 2:
                return False                      # o pid foi reaproveitado por outro programa
            return True
        except psutil.NoSuchProcess:
            return False
        except psutil.AccessDenied:
            return True
    except ImportError:
        pass
    except Exception:  # noqa: BLE001
        return None
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return False if k32.GetLastError() == 87 else None   # 87 = parâmetro inválido: pid não existe
            try:
                codigo = ctypes.c_ulong()
                if k32.GetExitCodeProcess(h, ctypes.byref(codigo)):
                    return codigo.value == 259                       # STILL_ACTIVE
                return None
            finally:
                k32.CloseHandle(h)
        except Exception:  # noqa: BLE001
            return None
    try:
        os.kill(pid, 0)                                  # sinal 0 só pergunta (NUNCA usar isto no Windows)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return None


def _ler_trava(arq: Path) -> tuple | None:
    """(pid, token, início) gravados na trava, ou None."""
    try:
        partes = arq.read_text().split()
        return int(partes[0]), partes[1], (float(partes[2]) if len(partes) > 2 and partes[2] != "-" else None)
    except (OSError, ValueError, IndexError):
        return None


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
            os.write(fd, f"{os.getpid()} {self.token} {_MEU_INICIO if _MEU_INICIO else '-'}".encode())
        finally:
            os.close(fd)
        _minhas.add(str(self.arq))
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
        if self._tocador is not None:
            self._tocador.join(1.0)          # Windows: o toque (utime) no mesmo instante impede apagar o arquivo
        for n in range(10):
            try:
                lida = _ler_trava(self.arq)
                if lida is None or lida[1] != self.token:
                    break                                    # já não é minha (ou já foi apagada)
                self.arq.unlink(missing_ok=True)
                break
            except PermissionError:
                time.sleep(0.05 * (n + 1))
            except OSError:
                break
        _minhas.discard(str(self.arq))     # se não deu para apagar, quem vier depois reconhece como órfã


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


def _abandonada(arq: Path, suspeita: dict) -> bool:
    """A trava `arq` é de um dono que morreu (ou desta mesma execução, mas solta sem conseguir apagar)?"""
    lida = _ler_trava(arq)
    idade = _idade(arq)
    if lida is None or idade is None:
        return bool(idade is not None and idade > _VELHA)     # trava ilegível e velha
    pid, token, inicio = lida
    if pid == os.getpid() and (inicio is None or _MEU_INICIO is None or abs(inicio - _MEU_INICIO) < 2):
        return str(arq) not in _minhas                         # do próprio processo: órfã se ninguém daqui a tem
    vivo = _processo_vivo(pid, inicio)
    if vivo is False:
        return True
    limite = _VELHA_VIVO if vivo else _VELHA
    if idade <= limite:
        suspeita.pop("mt", None)
        return False
    # parada além do limite: confirma que ninguém toca durante mais um ciclo
    try:
        mt = arq.stat().st_mtime
    except OSError:
        return False
    if suspeita.get("mt") == (token, mt):
        return True
    suspeita["mt"] = (token, mt)
    return False


def _tomar(arq: Path, token_visto: str) -> None:
    """Apaga a trava abandonada SÓ se ela ainda for a mesma que foi julgada (com o token visto). Uma trava de
    roubo garante que dois que esperam não apaguem a trava nova que um terceiro acabou de criar."""
    roubo = arq.with_name(arq.name + ".roubo")
    try:
        fd = os.open(str(roubo), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
    except (FileExistsError, PermissionError):
        i = _idade(roubo)
        if i is not None and i > 10:                           # sobra de quem morreu no meio do roubo
            try:
                roubo.unlink(missing_ok=True)
            except OSError:
                pass
        return
    try:
        lida = _ler_trava(arq)
        if lida is not None and lida[1] == token_visto:
            arq.unlink(missing_ok=True)
        elif lida is None and token_visto == "" and (_idade(arq) or 0) > _VELHA:
            arq.unlink(missing_ok=True)                        # ilegível e velha
    except OSError:
        pass
    finally:
        try:
            roubo.unlink(missing_ok=True)
        except OSError:
            pass


def _avisar_espera(progresso) -> None:
    if not progresso:
        return
    try:
        params = inspect.signature(progresso).parameters
        aceita = "aviso" in params or any(p.kind == p.VAR_KEYWORD for p in params.values())
    except (TypeError, ValueError):
        aceita = False
    if aceita:
        try:
            progresso(0.0, aviso=_ESPERA_AVISO)
        except Exception:  # noqa: BLE001
            pass


def _pegar_trava(arq_trava: Path, caminho: str, cfg: dict, progresso=None):
    """Devolve ("cache", transcrição) se outro terminou enquanto esperava, ou ("trava", _TravaArquivo)."""
    suspeita: dict = {}
    avisou = False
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
        lida = _ler_trava(arq_trava)
        if _abandonada(arq_trava, suspeita):
            _tomar(arq_trava, lida[1] if lida else "")
            suspeita.clear()
            continue
        if not avisou:
            _avisar_espera(progresso)
            avisou = True
        time.sleep(min(1.0, max(_TOQUE, 0.05)) if not suspeita else _TOQUE * 1.5)


# ---------------------------------------------------------------- filtro de alucinação
def _normalizar(txt: str) -> str:
    t = unicodedata.normalize("NFKD", txt.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(t.split())


_PROMPT_NORM = _normalizar(PROMPT_COLOQUIAL)
# créditos de legenda: a frase COMPLETA (não só o começo: "Legenda por favor, coloca legenda aí" é fala real)
_CREDITOS = re.compile(r"(?:legendas? (?:pela|da) comunidade(?: (?:do |da |de )?amara(?: org)?)?"
                       r"|subtitulos? (?:realizados? )?por la comunidad(?: de amara(?: org)?)?"
                       r"|legendad[oa]s? (?:pela comunidade|por) [a-z0-9 ]{2,40})")
_PROMPT_MARCAS = {"transcricao", "fiel", "coloquial", "corrigir"}
_PROMPT_GIRIAS = set(_normalizar(PROMPT_COLOQUIAL.split(":", 1)[1]).split())


def _repete_prompt(n: str) -> bool:
    """O Whisper às vezes "lê" o initial_prompt no ruído. Só conta se for trecho do prompt por palavras inteiras, com
    6+ palavras E com algo que só o prompt tem (as palavras de instrução ou a lista de gírias em sequência):
    "Do jeito que a pessoa falou" é fala real."""
    p = n.split()
    if len(p) < 6 or f" {n} " not in f" {_PROMPT_NORM} ":
        return False
    return bool(_PROMPT_MARCAS & set(p)) or sum(w in _PROMPT_GIRIAS for w in p) >= 5


LIMITE_PROB_PALAVRAS = 0.45     # média das probabilidades das palavras do PRÓPRIO segmento
LIMITE_ENERGIA_DB = 6.0         # pico do trecho menos de 6 dB acima do ruído de fundo = quase só ruído


def _inventado(texto: str, no_speech: float, logprob: float, prob_palavras: float | None, compressao: float,
               energia_db: float | None = None) -> bool:
    """True se o segmento parece frase inventada pelo Whisper (e não fala de verdade).

    Atenção: no faster-whisper, no_speech_prob, avg_logprob e compression_ratio são da JANELA de 30 s inteira (todas
    as frases dela recebem o mesmo valor). A decisão usa o que é do próprio segmento: a probabilidade média das
    palavras e a energia do trecho acima do ruído de fundo (`energia_db`). no_speech só conta acima de 0,6.
    """
    n = _normalizar(texto)
    if not n:
        return True
    incerto = prob_palavras is None or prob_palavras < LIMITE_PROB_PALAVRAS
    sem_voz = energia_db is not None and energia_db < LIMITE_ENERGIA_DB
    if no_speech > 0.6 and (incerto or sem_voz):                # "não tem fala aqui" e o próprio trecho confirma
        return True
    if "amara org" in n or _CREDITOS.fullmatch(n):
        return True
    if _repete_prompt(n):
        return True
    if n in _TALVEZ_INVENTADAS:
        # "tchau tchau", "obrigado", "obrigado por assistir"... também são ditos de verdade (passageiro descendo,
        # fim do vlog): só descarta quando o próprio trecho mostra que não é fala clara
        return incerto or sem_voz or no_speech > 0.6
    return False


def _energias(audio) -> tuple:
    """(dB de cada quadro de 50 ms, ruído de fundo em dB) do áudio inteiro, para medir cada segmento."""
    import numpy as np
    q = 800
    n = len(audio) // q
    if n < 4:
        return None, None
    blocos = np.asarray(audio[:n * q], dtype=np.float32).reshape(n, q)
    db = 10 * np.log10(np.mean(blocos.astype(np.float64) ** 2, axis=1) + 1e-10)
    return db, float(np.percentile(db, 10))


def _energia_segmento(db, fundo, ini: float, fim: float) -> float | None:
    if db is None:
        return None
    import numpy as np
    a, b = int(ini / 0.05), max(int(ini / 0.05) + 1, int(np.ceil(fim / 0.05)))
    trecho = db[a:b]
    if not len(trecho):
        return None
    return float(np.percentile(trecho, 90) - fundo)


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
    try:
        db, fundo = _energias(audio)
    except Exception:  # noqa: BLE001
        db, fundo = None, None
    segmentos, palavras = [], []
    for s in segs:
        ws = [w for w in (s.words or []) if w.word.strip()]
        prob = (sum(float(w.probability) for w in ws) / len(ws)) if ws else None
        if progresso and inf.duracao:
            progresso(min(s.end / inf.duracao, 1.0))
        if _inventado(s.text, float(getattr(s, "no_speech_prob", 0.0) or 0.0),
                      float(getattr(s, "avg_logprob", 0.0) or 0.0), prob,
                      float(getattr(s, "compression_ratio", 0.0) or 0.0),
                      _energia_segmento(db, fundo, float(s.start), float(s.end))):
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
        tipo, valor = _pegar_trava(config.CACHE / f"{chave}.transcrevendo", caminho, cfg, progresso)
        if tipo == "cache":
            return valor
        trava = valor
        try:
            res = _transcrever_agora(caminho, cfg, nome, progresso)
            try:
                config.gravar_atomico(arq_cache, json.dumps(res, ensure_ascii=False))
            except OSError:
                # arquivo preso / disco cheio: a transcrição feita vale para este pedido (o lote segue);
                # só não fica guardada, e o próximo pedido transcreve de novo
                pass
        finally:
            trava.soltar()
    return res
