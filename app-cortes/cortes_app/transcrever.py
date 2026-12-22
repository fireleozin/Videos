"""Transcrição com Whisper (faster-whisper), com cache por arquivo.

Cache: dados/cache/<chave>.json, chave = sha1(nome|tamanho|mtime|modelo|versão)[:16]. Quando a versão da
transcrição muda (ex.: VAD mais sensível), os vídeos JÁ transcritos continuam usando a transcrição antiga: é ela
que o Claude analisou e que o lote usa para os tempos dos cortes. A versão nova vale só para vídeos novos.

Hotwords (1.4.0): cada canal pode ter uma lista CURTA de palavras que o Whisper costuma errar (config "hotwords",
{canal: "Comfort, Black, ..."}). Elas só valem em transcrições NOVAS, e a transcrição feita com elas fica numa chave
própria (versão + "|hw:" + hash da lista): um vídeo já transcrito nunca muda, e a lista de um canal nunca vaza para
outro (o canal B não lê a transcrição feita com as hotwords do canal A, nem o contrário).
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
# 1.4.1 (decisão de 15/12): no canal do Danilo (opção do canal "giria_transcricao") a fala é transcrita do jeito
# falado, com gíria: prompt próprio + o "jeito de falar" do canal. Muda a chave do cache (versão "coloquial3-giria
# <hash do prompt>"): lote que já existe continua com a transcrição que gravou (transcricao_chave); só lote novo usa.
PROMPT_GIRIA = ("Vlog falado do jeito que a pessoa fala, com gíria, sem corrigir: tá, tô, pra, pro, cê, nóis, tamo, "
                "vamo que vamo, bora que bora, mano, moleque, rapaziada, véi, num sei, tá ligado, mó, caô, carai, "
                "conto, pila, corridinha.")


def prompt_giria(cfg: dict) -> str:
    """Prompt de gíria + o "jeito de falar" do canal (+ as hotwords quando o Whisper não aceita hotwords)."""
    extra = []
    canal = cfg.get("canal") or cfg.get("canal_atual") or ""
    jeito = (cfg.get("jeito_de_falar") or {}).get(canal, "") if isinstance(cfg.get("jeito_de_falar"), dict) else ""
    for linha in str(jeito or "").splitlines():
        _de, sep, para = linha.partition("=")
        if sep and para.strip():
            extra.append(para.strip())
    if not suporta_hotwords():
        hw = hotwords(cfg)
        if hw:
            extra.append(hw)
    return (PROMPT_GIRIA + (" " + ", ".join(extra) + "." if extra else ""))[:600]


def versao_giria(cfg: dict) -> str:
    """Versão do cache com gíria deste canal ("" quando o canal não usa)."""
    if not cfg.get("giria_transcricao"):
        return ""
    return f"{VERSAO}-giria{hashlib.sha1(prompt_giria(cfg).encode('utf-8')).hexdigest()[:8]}"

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


def _chave_cache(caminho: str, modelo: str, versao: str = VERSAO, hw: str = "") -> str:
    st = os.stat(caminho)
    base = f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}|{modelo}"
    if versao:
        base += f"|{versao}"
    if hw:                                  # transcrição feita com as hotwords de um canal: chave própria
        base += f"|hw:{hw}"
    return hashlib.sha1(base.encode()).hexdigest()[:16]


HOTWORDS_MAX = 20            # palavras; lista longa piora a transcrição (o Whisper passa a "ouvir" as palavras)
HOTWORDS_MAX_CHARS = 160


def hotwords(cfg: dict) -> str:
    """Lista curta de hotwords DO CANAL do lote (cfg["canal"]), já limpa: "Comfort, Black, X". Vazio sem canal
    ou sem lista. Aceita texto separado por vírgula/linha ou lista."""
    canal = cfg.get("canal")
    if not canal:
        return ""
    bruto = (cfg.get("hotwords") or {}).get(canal, "") if isinstance(cfg.get("hotwords"), dict) else ""
    itens = bruto if isinstance(bruto, list) else re.split(r"[,;\n]+", str(bruto or ""))
    out, vistos, total = [], set(), 0
    for it in itens:
        w = " ".join(str(it).split())[:30]
        if not w or w.lower() in vistos:
            continue
        if len(out) >= HOTWORDS_MAX or total + len(w) + 2 > HOTWORDS_MAX_CHARS:
            break
        vistos.add(w.lower())
        out.append(w)
        total += len(w) + 2
    return ", ".join(out)


def _hash_hotwords(hw: str) -> str:
    return hashlib.sha1(hw.lower().encode("utf-8")).hexdigest()[:10] if hw else ""


def _indice(caminho: str, modelo: str) -> Path:
    """Índice das variantes com hotwords deste arquivo (para quem pede a transcrição sem saber o canal)."""
    return config.CACHE / f"{_chave_cache(caminho, modelo, 'indice-hw')}.idx.json"


def _variantes(caminho: str, modelo: str) -> list:
    """[(canal, chave)] das transcrições com hotwords deste arquivo (formato antigo: só a chave → canal None)."""
    try:
        bruto = json.loads(_indice(caminho, modelo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for x in bruto if isinstance(bruto, list) else []:
        if isinstance(x, str):
            out.append((None, x))
        elif isinstance(x, (list, tuple)) and len(x) == 2 and isinstance(x[1], str):
            out.append((x[0], x[1]))
    return out


def _registrar_variante(caminho: str, modelo: str, chave: str, canal: str | None = None) -> None:
    arq = _indice(caminho, modelo)
    atuais = _variantes(caminho, modelo)
    if (canal, chave) not in atuais:
        try:
            config.gravar_atomico(arq, json.dumps([list(x) for x in atuais + [(canal, chave)]]))
        except OSError:
            pass


def _ler_cache(arq: Path) -> dict | None:
    """Transcrição do cache, ou None se não existe / está estragada (gravação interrompida)."""
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("segmentos"), list) or not isinstance(d.get("palavras"), list):
        return None
    return d


def _com_chave(d: dict | None, chave: str) -> dict | None:
    if d is not None:
        d["_chave"] = chave          # (só na memória) qual cache foi usado: o lote grava em lote.json
    return d


def chave_do_lote(caminho: str, cfg: dict) -> str | None:
    """A chave de transcrição que o LOTE gravou para este vídeo (cfg["transcricao_chaves"], por caminho)."""
    chaves = cfg.get("transcricao_chaves")
    if isinstance(chaves, dict):
        return chaves.get(str(caminho)) or chaves.get(Path(caminho).name)
    return None


def em_cache(caminho: str, cfg: dict) -> dict | None:
    """Transcrição já feita deste vídeo, sem nunca trocar a de um lote que já existe. Ordem:
    1) a chave que o próprio lote gravou (lote.json → cfg["transcricao_chaves"]);
    2) a versão atual sem hotwords e as versões antigas (o que os lotes anteriores usaram);
    3) a feita com as hotwords atuais DESTE canal; 4) qualquer outra variante DESTE canal (a lista mudou depois:
    não transcreve de novo); 5) sem canal no cfg (quem não sabe o canal): qualquer variante.
    A transcrição de um canal nunca é lida por outro canal (passos 3 e 4)."""
    nome = cfg.get("whisper_modelo", "large-v3-turbo")
    do_lote = chave_do_lote(caminho, cfg)
    if do_lote:
        d = _ler_cache(config.CACHE / f"{do_lote}.json")
        if d is not None:
            return _com_chave(d, do_lote)
    vg = versao_giria(cfg)
    if vg:                       # 1.4.1: a com gíria deste canal vem antes das antigas
        for hw_ in {_hash_hotwords(hotwords(cfg)) if suporta_hotwords() else "", ""}:
            chave = _chave_cache(caminho, nome, vg, hw_)
            d = _ler_cache(config.CACHE / f"{chave}.json")
            if d is not None:
                return _com_chave(d, chave)
    for versao in (VERSAO,) + VERSOES_ANTIGAS:
        chave = _chave_cache(caminho, nome, versao)
        d = _ler_cache(config.CACHE / f"{chave}.json")
        if d is not None:
            return _com_chave(d, chave)
    hw = _hash_hotwords(hotwords(cfg))
    if hw:
        chave = _chave_cache(caminho, nome, VERSAO, hw)
        d = _ler_cache(config.CACHE / f"{chave}.json")
        if d is not None:
            return _com_chave(d, chave)
    canal = cfg.get("canal")
    variantes = list(reversed(_variantes(caminho, nome)))
    for dono, chave in variantes:
        if "canal" in cfg and dono != canal:
            continue
        d = _ler_cache(config.CACHE / f"{chave}.json")
        if d is not None:
            return _com_chave(d, chave)
    # último recurso: variante do formato antigo (índice sem o canal, lotes de teste da 1.4.0), só para o mesmo canal
    # de quando ela foi feita (o canal atual do app) ou quando o pedido não diz o canal: nunca cruza canais
    # a variante antiga não diz de que canal é: só vale para quem também não diz (nunca cruza canais)
    if cfg.get("canal"):
        return None
    for dono, chave in variantes:
        if dono is None:
            d = _ler_cache(config.CACHE / f"{chave}.json")
            if d is not None:
                return _com_chave(d, chave)
    return None


def _carregar_modelo(nome: str, threads: int):
    global _modelo, _modelo_nome
    if _modelo is None or _modelo_nome != nome:
        from . import leve      # 1.6.1 (L3): modo PC leve = metade dos núcleos quando estiver no automático
        try:
            from faster_whisper import WhisperModel
            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
            _modelo = WhisperModel(nome, device="cpu", compute_type="int8",
                                   download_root=str(config.MODELOS), cpu_threads=leve.threads_whisper(threads))
        except (OSError, ImportError) as e:   # 1.6.1: DLL do Visual C++ faltando -> mensagem simples
            from . import vcredist
            msg = vcredist.mensagem_dll(e, "ouvir os vídeos (transcrição)")
            if msg:
                raise RuntimeError(msg) from e
            raise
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
    pegos = (list(config.CACHE.glob("*.transcrevendo")) + list(config.CACHE.glob("*.transcrevendo.roubo"))
             if config.CACHE.is_dir() else [])
    for p in pegos:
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
        suspeita.clear()
        return False
    # parada além do limite: confirma que ninguém toca por mais um tempo. Dono VIVO (PC voltando de suspensão longa,
    # os toques demoram a recomeçar): 3 ciclos ou 30 s. Sem como saber do processo: 3 ciclos.
    try:
        mt = arq.stat().st_mtime
    except OSError:
        return False
    confirmar = max(3 * _TOQUE, 30.0) if vivo else 3 * _TOQUE
    agora = time.monotonic()
    if suspeita.get("mt") != (token, mt):
        suspeita.clear()
        suspeita.update(mt=(token, mt), desde=agora)
        return False
    return agora - suspeita["desde"] >= confirmar


def _tomar(arq: Path, token_visto: str) -> bool:
    """Apaga a trava abandonada SÓ se ela ainda for a mesma que foi julgada (com o token visto). Uma trava de
    roubo (com o pid de quem rouba) garante que dois que esperam não apaguem a trava nova que um terceiro acabou de
    criar. Devolve True se a trava abandonada saiu (ou já tinha saído)."""
    roubo = arq.with_name(arq.name + ".roubo")
    try:
        fd = os.open(str(roubo), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        try:
            os.write(fd, f"{os.getpid()}".encode())
        finally:
            os.close(fd)
    except (FileExistsError, PermissionError):
        # sobra de quem morreu no meio do roubo (o roubo leva milissegundos): pid morto, ou mais de 5 s
        try:
            pid = int((roubo.read_text() or "0").split()[0])
        except (OSError, ValueError, IndexError):
            pid = 0
        i = _idade(roubo)
        # (o pid é escrito logo depois de criar: vazio há mais de 1 s = quem criou morreu antes de escrever)
        if ((pid and pid != os.getpid() and _processo_vivo(pid, None) is False) or (i is not None and i > 5)
                or (not pid and i is not None and i > 1)):
            try:
                roubo.unlink(missing_ok=True)
            except OSError:
                pass
        return False
    try:
        lida = _ler_trava(arq)
        if lida is not None and lida[1] == token_visto:
            arq.unlink(missing_ok=True)
        elif lida is None and token_visto == "" and (_idade(arq) or 0) > _VELHA:
            arq.unlink(missing_ok=True)                        # ilegível e velha
        return not arq.exists() or (_ler_trava(arq) or (0, ""))[1] != token_visto
    except OSError:
        return False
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


def _pegar_trava(arq_trava: Path, caminho: str, cfg: dict, progresso=None, ler=None):
    """Devolve ("cache", transcrição) se outro terminou enquanto esperava, ou ("trava", _TravaArquivo).
    ler(): como procurar a transcrição pronta (padrão: em_cache; a com gíria só aceita a própria chave)."""
    suspeita: dict = {}
    avisou = False
    ler = ler or (lambda: em_cache(caminho, cfg))
    while True:
        d = ler()
        if d is not None:
            return "cache", d
        t = _TravaArquivo(arq_trava)
        if t.tentar():
            d = ler()                    # pode ter terminado entre a leitura e a trava
            if d is not None:
                t.soltar()
                return "cache", d
            return "trava", t
        lida = _ler_trava(arq_trava)
        if _abandonada(arq_trava, suspeita):
            if not _tomar(arq_trava, lida[1] if lida else ""):
                time.sleep(0.2)                  # outro está roubando agora (ou o Windows segurou): sem laço ocupado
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
LIMITE_ENERGIA_DB = 3.0         # pico do trecho menos de 3 dB acima do ruído de fundo LOCAL (±5 s) = quase só ruído
JANELA_FUNDO = 5.0              # s para cada lado para medir o ruído de fundo em volta do segmento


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
    # sem medida de energia, a incerteza das palavras decide sozinha; com medida, precisa das DUAS (fala de carro
    # real fica só 3 a 5 dB acima do motor, e o Whisper erra palavras de voz baixa)
    sem_voz = energia_db < LIMITE_ENERGIA_DB if energia_db is not None else True
    duvidoso = incerto and sem_voz
    if no_speech > 0.6 and duvidoso:                            # "não tem fala aqui" e o próprio trecho confirma
        return True
    if "amara org" in n or _CREDITOS.fullmatch(n):
        return True
    if _repete_prompt(n):
        return True
    if n in _TALVEZ_INVENTADAS:
        # "tchau tchau", "obrigado", "obrigado por assistir"... também são ditos de verdade (passageiro descendo,
        # fim do vlog): só descarta quando as palavras são incertas E o trecho é quase só ruído
        return duvidoso
    return False


_QUADRO_E = 800                 # 50 ms a 16 kHz


def _energias(audio) -> tuple:
    """(dB de cada quadro de 50 ms, ruído de fundo do arquivo inteiro em dB). Em float32 e em blocos de 10 mil
    quadros: memória extra pequena mesmo em vídeo de horas. O filtro usa o fundo LOCAL de cada segmento
    (_energia_segmento); o do arquivo inteiro fica só como informação."""
    import numpy as np
    q = _QUADRO_E
    n = len(audio) // q
    if n < 4:
        return None, None
    db = np.empty(n, dtype=np.float32)
    passo = 10000
    for i in range(0, n, passo):
        j = min(n, i + passo)
        bloco = np.asarray(audio[i * q:j * q], dtype=np.float32).reshape(j - i, q)
        ms = np.einsum("ij,ij->i", bloco, bloco) / np.float32(q)
        db[i:j] = 10 * np.log10(ms + np.float32(1e-10))
    return db, float(np.percentile(db, 10))


def _energia_segmento(db, ini: float, fim: float) -> float | None:
    """Pico do segmento (percentil 90) menos o ruído de fundo LOCAL (percentil 10 de ±JANELA_FUNDO s), em dB."""
    if db is None:
        return None
    import numpy as np
    t = _QUADRO_E / 16000
    a, b = int(ini / t), max(int(ini / t) + 1, int(np.ceil(fim / t)))
    trecho = db[a:b]
    if not len(trecho):
        return None
    viz = db[max(0, a - int(JANELA_FUNDO / t)):b + int(JANELA_FUNDO / t)]
    return float(np.percentile(trecho, 90) - np.percentile(viz, 10))


# hallucination_silence_threshold do faster-whisper (>= 1.0, precisa de word_timestamps): DESLIGADO de propósito.
# Testado no faster-whisper 1.2.1 com o nosso VAD sensível, num áudio com 20 s de ruído antes da fala: com 2 s ele
# comeu o começo de uma frase real ("E aí, gente, entrou essas passageiras..."), com 8 s apagou TUDO. No carro há
# silêncio longo o tempo todo; perder fala do passageiro é pior que uma frase inventada (que o filtro por segmento
# abaixo já tira). Para religar, ponha um número de segundos aqui.
SILENCIO_ALUCINACAO: float | None = None


def _opcoes_extra(modelo, hw: str = "") -> dict:
    """Opções que dependem da versão instalada do faster-whisper (se não tiver, segue sem)."""
    try:
        params = inspect.signature(modelo.transcribe).parameters
    except (TypeError, ValueError):
        return {}
    out = {}
    if SILENCIO_ALUCINACAO and "hallucination_silence_threshold" in params:
        out["hallucination_silence_threshold"] = float(SILENCIO_ALUCINACAO)
    if hw and "hotwords" in params:          # faster-whisper >= 1.0
        out["hotwords"] = hw
    return out


def suporta_hotwords() -> bool:
    """A versão instalada do faster-whisper aceita hotwords? (sem carregar o modelo)"""
    try:
        from faster_whisper import WhisperModel
        return "hotwords" in inspect.signature(WhisperModel.transcribe).parameters
    except Exception:  # noqa: BLE001
        return False


def _transcrever_agora(caminho: str, cfg: dict, nome: str, progresso=None, hw: str = "",
                       prompt: str = PROMPT_COLOQUIAL) -> dict:
    inf = midia.info(caminho)
    if not inf.tem_audio:
        return {"duracao": inf.duracao, "segmentos": [], "palavras": []}
    modelo = _carregar_modelo(nome, int(cfg.get("whisper_threads") or 0))
    audio = midia.audio_16k(caminho)
    segs, _ = modelo.transcribe(
        audio, language="pt", word_timestamps=True, vad_filter=True, beam_size=5,
        condition_on_previous_text=False, initial_prompt=prompt,
        # mais sensível que o padrão (0,5): senão a voz baixa de quem está no banco de trás (passageiro) some
        vad_parameters=dict(threshold=0.3, min_silence_duration_ms=800, speech_pad_ms=400),
        **_opcoes_extra(modelo, hw))
    try:
        db, _fundo = _energias(audio)
    except Exception:  # noqa: BLE001
        db = None
    segmentos, palavras = [], []
    for s in segs:
        ws = [w for w in (s.words or []) if w.word.strip()]
        prob = (sum(float(w.probability) for w in ws) / len(ws)) if ws else None
        if progresso and inf.duracao:
            progresso(min(s.end / inf.duracao, 1.0))
        if _inventado(s.text, float(getattr(s, "no_speech_prob", 0.0) or 0.0),
                      float(getattr(s, "avg_logprob", 0.0) or 0.0), prob,
                      float(getattr(s, "compression_ratio", 0.0) or 0.0),
                      _energia_segmento(db, float(s.start), float(s.end))):
            continue
        segmentos.append({"ini": round(float(s.start), 2), "fim": round(float(s.end), 2), "texto": s.text.strip()})
        for w in ws:
            palavras.append([round(float(w.start), 2), round(float(w.end), 2), w.word.strip(), round(float(w.probability), 2)])
    res = {"duracao": inf.duracao, "segmentos": segmentos, "palavras": palavras}
    if hw:
        res["hotwords"] = hw
    from .destaq.base import atrasos   # noqa: PLC0415
    if any(atrasos(caminho)):
        res["relogio"] = "arquivo"          # já conta do começo do arquivo (destaq/base.falas_no_relogio não converte de novo)
    return res


def transcrever(caminho: str, cfg: dict, progresso=None) -> dict:
    """Retorna {'duracao', 'segmentos': [{ini, fim, texto}], 'palavras': [[ini, fim, palavra, prob]]}."""
    nome = cfg.get("whisper_modelo", "large-v3-turbo")
    vg = versao_giria(cfg)
    hw = hotwords(cfg) if suporta_hotwords() else ""
    if vg and cfg.get("_transcricao_nova") and not cfg.get("_lote_existente") and not chave_do_lote(caminho, cfg):
        # análise de lote NOVO de canal com gíria: só serve a transcrição com gíria (a antiga "corrigida" não volta)
        chave_g = _chave_cache(caminho, nome, vg, _hash_hotwords(hw))
        d = _ler_cache(config.CACHE / f"{chave_g}.json")
        if d is not None:
            return _com_chave(d, chave_g)
    else:
        d = em_cache(caminho, cfg)
        if d is not None:
            return d
        vg = ""
    prompt = prompt_giria(cfg) if vg else PROMPT_COLOQUIAL
    chave = _chave_cache(caminho, nome, vg or VERSAO, _hash_hotwords(hw))
    arq_cache = config.CACHE / f"{chave}.json"
    config.CACHE.mkdir(parents=True, exist_ok=True)
    with _trava_local(chave):                          # threads do mesmo processo: esperam sem ficar consultando
        ler = None
        if vg:
            def ler(ch=chave):
                d_ = _ler_cache(config.CACHE / f"{ch}.json")
                return _com_chave(d_, ch) if d_ is not None else None
        tipo, valor = _pegar_trava(config.CACHE / f"{chave}.transcrevendo", caminho, cfg, progresso, ler)
        if tipo == "cache":
            return valor
        trava = valor
        try:
            res = _transcrever_agora(caminho, cfg, nome, progresso, hw, prompt)
            try:
                config.gravar_atomico(arq_cache, json.dumps(res, ensure_ascii=False))
                if hw:
                    _registrar_variante(caminho, nome, chave, cfg.get("canal"))
            except OSError:
                # arquivo preso / disco cheio: a transcrição feita vale para este pedido (o lote segue);
                # só não fica guardada, e o próximo pedido transcreve de novo
                pass
        finally:
            trava.soltar()
    res["_chave"] = chave
    return res
