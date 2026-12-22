"""Base leve do Destaq Cut: o vídeo pequeno que a tela toca, e as decisões que a base, a janela e o vídeo final repetem.

Ordem (quem agenda é o preparo.py; tudo é por pedaço de dividir(dur), cancelável e retomável):
1. enquadrar + achar_placas em cada pedaço; juntar_enquadramento e juntar_placas; gravar em corte["base"][video];
2. fazer_pedaco em cada pedaço (já com a base completa no corte) e fazer_som uma vez.
O 4K é decodificado UMA vez: a primeira leitura de cada pedaço faz a cópia leve (copia_leve.py, 720p; 960 px de largura no
celular em pé) e a análise e a imagem da base saem dela. Além disso só a tira de miniaturas, que lê os quadros-chave.
Sem corte["base"], fazer_pedaco analisa o vídeo inteiro (com cache por pedaço), para não haver emenda visível.

corte["base"][video] = {"enquadramento": {...}, "placas": [...]}, em JSON puro. Tempos em segundos do vídeo de origem;
a unidade das posições está em cada parte: o enquadramento usa FRAÇÃO (0 a 1); as placas usam % (0 a 100). `desfoques` e
`placas_ignoradas` do corte são fração (0 a 1). A conversão das placas mora em _em_pct e _em_fracao, e em mais lugar nenhum.

enquadramento (posições em fração, 0 a 1):
  versao, video, tam (bytes do arquivo), dur, w, h, formato, modo (o pedido: auto|rosto|duplo|cinema)
  cobre     [[de, ate]]: o que já foi analisado
  amostras  [[t, [[cx, cy, largura], ...]], ...]: rostos no tempo, 5 por segundo (vazio quando o layout não depende deles)
  trocas    [t, ...]: trocas de câmera
  decisoes  [{de, ate, layout: vertical|cinema|rosto|duplo, fixo, alt (altura do recorte), rosto_min,
              olhos: {meio|esq|dir: cy}, centros: {meio|esq|dir: [[t, cx], ...]} (centro do recorte, em linha reta entre os
              pontos), abertos: [[t0, t1]] (sem rosto na câmera: mostra a cena toda)}]
  planos, rostos: só para a legenda, no quadro FINAL (ver destaq/legenda_projeto.py)
placas (posições em %, 0 a 100): lista de
  {"tipo": "cobertura", video, inicio, fim, tam, busca, detector, unidade: "%", x: 0, y: 0, w: 0, h: 0}: "aqui já procurei" (é o que
  separa "não tem placa" de "ninguém olhou"; sem ela o vídeo final procura de novo);
  {video, inicio, fim, x, y, w, h, nota, n, t, trilha}: a caixa da placa; `trilha` = a mesma placa.

O vídeo final (renderizar.py, editor_render.py) usa a base só se ela for deste arquivo (tamanho), desta versão e cobrir o
pedaço inteiro. Na dúvida, analisa. `desfoques` e `placas_ignoradas` do corte valem por cima (na base, o desfoque à mão não
entra: a tela desenha). assinatura() e assinatura_som() dizem quando refazer um pedaço ou o som.
O pedido de layout de um vídeo é corte["enquadramento"][video]["modo"], ou corte["modo"], ou o que a base gravou.
"""
from __future__ import annotations

import contextlib
import functools
import hashlib
import json
import math
import os
import shutil
import subprocess
import threading
import time
import uuid
from bisect import bisect_left
from pathlib import Path
from types import SimpleNamespace

from . import tempo

VERSAO = 1                   # do enquadramento gravado
VERSAO_IMAGEM = 1            # da imagem da base: subir refaz os pedaços
VERSAO_SOM = 1
FPS = 30
TAMANHO = {"vertical": (540, 960), "horizontal": (960, 540)}
PEDACO_S = 60.0
RESTO_MIN = 10.0             # s: o último pedaço engole um resto menor que isso
FOLGA_PLACA = 3.5            # s: cada pedaço procura placa um pouco além das duas pontas (= copia_leve.MARGEM)
SEGUIR_ALEM = 30.0           # s: a placa achada num pedaço é seguida pela aparência até isso dentro dos vizinhos
SEGUIR_LADO = (960, 1280)    # px: lado maior do quadro lido por seguir_area (o segundo, para alvo pequeno)
SEGUIR_PEQUENO = 48          # px (no quadro de 1280): alvo menor que isso é lido no tamanho maior
SEGUIR_FOLGA = 0.08          # de cada lado: a caixa da trilha é um pouco maior que o alvo
SEGUIR_ESPERA = 1.2          # s: alvo tapado por mais que isso está perdido
SEGUIR_FORA = 4.0            # s: desde que some de vista: quem saiu da imagem por uns 3 s ainda é reencontrado
SEGUIR_SEM_ROSTO = 1.5       # s: rosto que o detector não vê há isso está perdido
SEGUIR_INCHA = 1.25          # a caixa entre dois pontos da trilha não passa disso vezes a do alvo
FOLGA_ROSTO = 1.0            # s antes: a troca de câmera bem na divisa é vista
LARG_TIRA_MAX = 4800         # px: vídeo longo quebra em linhas (imagem muito larga não abre em todo navegador)
ESPERA_ARQUIVO_S = 8.0       # arquivo aberto por outro programa (Windows)
_TRAVA, _ATIVAS = threading.Lock(), []
LUFS = "apad=whole_dur=4,loudnorm=I=-14:TP=-2.0:LRA=11"      # com menos de 3 s, ele divide pelo silêncio e o som não sai


class Cancelado(RuntimeError):
    """A pessoa (ou outra tarefa) mandou parar. Nada ficou pela metade no disco."""


class _Parar(BaseException):
    """Cancelamento por dentro: passa pelos "except Exception" da análise (que trocariam de detector, por exemplo)."""


# ------------------------------------------------------------------ tarefa: cancelar, limitar e conferir
def nucleos() -> int:
    """Núcleos que o preparo pode usar: metade no PC de até 4 (ou no modo PC leve); nos outros sobram dois. À noite, todos."""
    from .. import leve   # noqa: PLC0415
    n = os.cpu_count() or 2
    if os.environ.get(leve.ENV_NOITE) == "1":
        return n
    return max(1, n // 2) if n <= 4 or leve.limitar_nucleos() else n - 2


def _args_limitados(args: list, n: int) -> list:
    args = [str(x) for x in args]
    if "-i" not in args or "-threads" in args:
        return args
    n, i = str(n), args.index("-i")
    a = args[:i] + ["-threads", n] + args[i:]
    extra = ["-filter_threads", n]
    if any(x in a for x in ("-filter_complex", "-filter_complex_script", "-/filter_complex")):
        extra += ["-filter_complex_threads", n]
    return a[:1] + extra + a[1:-1] + ["-threads", n, a[-1]]


def _sem_placa_de_video(args: list) -> list:
    if "-hwaccel" not in args:
        return list(args)
    i = args.index("-hwaccel")
    return args[:i] + args[i + 2:]


class _Tarefa:
    """O que rostos._quadros e copia_leve.criar precisam saber desta tarefa de fundo."""

    def __init__(self, caminho, cancelar=None):
        self.parou = (cancelar.is_set if hasattr(cancelar, "is_set") else cancelar) or (lambda: False)
        self.caminho, self.n, self.sem_gpu = str(caminho), nucleos(), False
        self.lido = 0.0              # s decodificados do arquivo original
        self.sem_imagem = None       # s no fim do arquivo que só têm som
        self.curtas: list = []       # leituras que pararam antes da hora (quantos s faltaram)
        self.instantes = 0           # quadros que o showinfo contou no último FFmpeg
        self._falhou: set = set()
        self._leitor = None          # o FFmpeg da leitura em curso (rostos._quadros)
        self._fim = threading.Event()

    def vigiar(self) -> None:
        """Mandou parar com a leitura esperando um quadro: encerra o FFmpeg, para a resposta não depender do vídeo."""
        while not self._fim.wait(0.2):
            if self.parou():
                p = self._leitor
                with contextlib.suppress(Exception):
                    if p is not None and p.poll() is None:
                        p.kill()

    def terminar(self) -> None:
        self._fim.set()

    def conferir(self) -> None:
        if self.parou():
            raise _Parar()

    def abrir(self):
        """Dados do vídeo. Em HDR, a medida do brilho (até 4 quadros do 4K, uma vez por arquivo) não segura o cancelar."""
        from .. import midia   # noqa: PLC0415
        inf = _info(self.caminho)
        if inf.hdr:
            t = threading.Thread(target=midia.filtro_sdr, args=(inf,), daemon=True)
            t.start()
            while t.is_alive():
                t.join(0.2)
                self.conferir()
        return inf

    def args(self, args: list) -> list:
        return _args_limitados(_sem_placa_de_video(args) if self.sem_gpu else args, self.n)

    def abriu(self, proc, caminho=None, dur: float = 0.0) -> None:
        try:                          # prioridade baixa: a tela e o player vêm antes
            import psutil   # noqa: PLC0415
            p = psutil.Process(proc.pid)
            p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else max(p.nice(), 10))
        except Exception:  # noqa: BLE001
            pass
        if caminho is not None:
            self._leitor = proc
            if str(caminho) == self.caminho:
                self.lido += dur

    def leu(self, feito: float, dur: float, fps: float) -> None:
        self.conferir()
        if dur - feito <= 1.0 + 2.0 / max(fps, 0.1):
            return
        if self.sem_imagem is None:       # o som pode passar do fim da imagem: ali não falta nada
            self.sem_imagem = max(float(_info(self.caminho).duracao or 0.0) - _tempos_da_imagem(self.caminho)[1], 0.0)
        if dur - feito > self.sem_imagem + 1.0 + 2.0 / max(fps, 0.1):
            self.curtas.append(dur - feito)

    def rodar(self, args: list, timeout=None, parado=300.0, duracao=None, cwd=None, original_s: float = 0.0, minimo: float = 300.0, **_):
        """Um FFmpeg que obedece ao cancelar. Falhou com a placa de vídeo: repete no processador."""
        from .. import midia   # noqa: PLC0415
        tentativas = [self.args(args)]
        if "-hwaccel" in tentativas[0]:
            tentativas.append(_sem_placa_de_video(tentativas[0]))
        for k, cmd in enumerate(tentativas):
            self.lido += original_s
            try:
                return self._rodar(cmd, timeout, max(parado or 0.0, minimo), duracao, cwd, midia)
            except RuntimeError:
                if k == len(tentativas) - 1:
                    raise

    def _rodar(self, cmd, timeout, parado, duracao, cwd, midia):
        self.conferir()
        cmd = [cmd[0], "-progress", "pipe:1", "-nostats"] + cmd[1:]
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.abriu(proc)
        self.instantes = 0
        vigia = midia.Vigia([proc], parado=parado, teto=timeout, nome="ffmpeg")
        erro: list = []

        def progresso():
            ultimo = b""
            for ln in proc.stdout:
                if ln.startswith(b"out_time_us=") and ln != ultimo:
                    ultimo = ln
                    vigia.batida()
                    with contextlib.suppress(ValueError):
                        if duracao and int(ln.split(b"=", 1)[1]) / 1e6 >= duracao - 1.5:
                            vigia.parado = float("inf")          # fechando o arquivo

        def erros():
            for ln in proc.stderr:
                self.instantes += b"pts_time:" in ln
                erro.append(ln)
                del erro[:-100]
        fios = [threading.Thread(target=f, daemon=True) for f in (progresso, erros)]
        for f in fios:
            f.start()
        try:
            while True:
                try:
                    proc.wait(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    self.conferir()
        finally:
            vigia.parar()
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            for f in fios:
                f.join(5)
            proc.stdout.close()
            proc.stderr.close()
        if vigia.motivo or proc.returncode != 0:
            texto = b"".join(erro).decode("utf-8", "replace")
            raise RuntimeError(f"Falha ao preparar o vídeo: {vigia.motivo or texto[-1500:]}")

    # -------------------------------------------------------------- cópia leve
    def antes_de_ler(self, caminho, inicio: float, dur: float) -> None:
        """Garante a cópia leve do pedaço antes de a análise abrir o original."""
        self.conferir()
        if str(caminho) == self.caminho and dur > 0.05:
            self.copia(float(inicio), float(inicio) + float(dur))

    def copia(self, a: float, b: float) -> tuple | None:
        """(cópia, a0) que cobre [a, b] do original, feita agora se faltar; None = não compensa, ou não deu."""
        from .. import copia_leve   # noqa: PLC0415
        inf = _info(self.caminho)
        lado = _lado_copia(inf)
        if not copia_leve.ligado() or not copia_leve.precisa(inf, lado):
            return None
        dur, m = float(inf.duracao or b), copia_leve.MARGEM
        a, b = max(0.0, a), min(b, dur)
        ja = copia_leve.achar(self.caminho, a, b, *copia_leve.dimensoes(inf, lado))
        if ja:
            return ja
        blocos = [(x, y) for x, y in dividir(dur) if max(0.0, x - m) <= a + 1e-3 and b <= min(dur, y + m) + 1e-3]
        # o bloco em que o pedaço está mais no meio; pedaço fora da divisão: uma cópia só dele
        x, y = min(blocos, key=lambda p: abs(p[0] + p[1] - a - b)) if blocos else (a, b)
        if (x, y) in self._falhou or y - x + 2 * m < copia_leve.MIN_TRECHO:
            return None
        lidos = min(dur, y + m) - max(0.0, x - m)
        feito = copia_leve.criar(self.caminho, x, y, inf, lado=lado,
                                 rodar=lambda *p, **k: self.rodar(*p, **dict(k, original_s=lidos)))
        if feito is None:
            self._falhou.add((x, y))
        return feito


def _borra_placas(corte: dict, cfg: dict | None) -> bool:
    """A chave do canal (a mesma do vídeo final). Sem configuração, procura: na dúvida, protege."""
    from .. import editor_render as E   # noqa: PLC0415
    return cfg is None or E.placas_ligadas(corte, cfg)


def _lado_copia(inf) -> int:
    """O celular em pé precisa de 960 px de largura: é o tamanho em que as placas são procuradas."""
    return 960 if inf.altura > inf.largura else 720


@contextlib.contextmanager
def _tarefa(caminho, cancelar=None):
    from .. import rostos   # noqa: PLC0415
    if not Path(caminho).is_file():
        raise RuntimeError(f"Não achei o vídeo {Path(caminho).name}. Ele mudou de lugar?")
    antes = getattr(rostos._LOCAL, "tarefa", None)
    t = _Tarefa(caminho, cancelar)
    rostos._LOCAL.tarefa = t
    with _TRAVA:                      # tarefas ao mesmo tempo: a primeira guarda o valor do OpenCV e a última devolve
        if not _ATIVAS:
            _ATIVAS.append(rostos.cv2.getNumThreads())
        _ATIVAS.append(t)
        rostos.cv2.setNumThreads(t.n)
    if cancelar is not None:
        threading.Thread(target=t.vigiar, daemon=True).start()
    try:
        t.conferir()
        yield t
    except _Parar:
        raise Cancelado("O preparo foi interrompido.") from None
    finally:
        t.terminar()
        if antes is not None and antes.caminho == t.caminho:
            antes.lido += t.lido
        rostos._LOCAL.tarefa = antes
        with _TRAVA:
            _ATIVAS.remove(t)
            if len(_ATIVAS) == 1:
                rostos.cv2.setNumThreads(_ATIVAS.pop())


# ------------------------------------------------------------------ arquivos
def _info(caminho):
    from .. import copia_leve, midia   # noqa: PLC0415
    return copia_leve._info(str(caminho)) or midia.info(str(caminho))


def _tam(caminho) -> int:
    return os.stat(caminho).st_size


def _id_arquivo(caminho) -> str:
    st = os.stat(caminho)
    return f"{Path(caminho).name}|{st.st_size}|{int(st.st_mtime)}"


def _parcial(destino: Path) -> Path:
    """Nome provisório ao lado do destino. Sobra de um processo que morreu é apagada aqui."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    for velho in destino.parent.glob(f"{_escapar(destino.stem)}.*.parcial*"):
        with contextlib.suppress(OSError):
            if f".{os.getpid()}-" not in velho.name or time.time() - velho.stat().st_mtime > 3600:      # o de um pedido igual, agora, fica
                _apagar(velho)
    return destino.with_name(f"{destino.stem}.{os.getpid()}-{uuid.uuid4().hex[:8]}.parcial{destino.suffix}")


def _escapar(nome: str) -> str:
    import glob   # noqa: PLC0415
    return glob.escape(nome)


def _apagar(p: Path) -> None:
    try:
        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    except OSError:
        pass


def _por_no_lugar(parcial: Path, destino: Path, tarefa: _Tarefa) -> None:
    """Troca de uma vez só. No Windows, arquivo aberto por outro programa não deixa: tenta por alguns segundos."""
    fim = time.monotonic() + ESPERA_ARQUIVO_S
    while True:
        try:
            os.replace(parcial, destino)
            return
        except PermissionError:
            if time.monotonic() >= fim:
                raise RuntimeError(f"Não consegui gravar {destino.name}: outro programa está com o arquivo aberto. "
                                   "Feche o vídeo e tente de novo.") from None
            tarefa.conferir()
            time.sleep(0.25)


@contextlib.contextmanager
def _gravando(destino: Path, tarefa: _Tarefa):
    """Dá o arquivo provisório; só vira o destino se tudo terminou."""
    parcial = _parcial(destino)
    try:
        yield parcial
        if not parcial.is_file() or parcial.stat().st_size < 100:
            raise RuntimeError(f"O arquivo {destino.name} saiu vazio.")
        tarefa.conferir()
        _por_no_lugar(parcial, destino, tarefa)
    finally:
        _apagar(parcial)


def _chave(*partes) -> str:
    return hashlib.sha1(json.dumps(partes, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:20]


def _sondar(caminho, *campos) -> dict:
    from .. import midia   # noqa: PLC0415
    r = midia.rodar([midia.FFPROBE, "-v", "error", "-of", "json", *campos, str(caminho)], timeout=120)
    return json.loads(r.stdout or b"{}")


def _ja_pronto(destino: Path, chave: str) -> bool:
    """O destino já é exatamente este pedido? (a chave fica gravada dentro do arquivo)"""
    if not destino.is_file():
        return False
    try:
        return (_sondar(destino, "-show_entries", "format_tags=comment").get("format") or {}).get("tags", {}).get(
            "comment") == chave
    except Exception:  # noqa: BLE001  (arquivo estragado: refaz)
        return False


def _tempos_da_imagem(caminho) -> tuple:
    """(quando a imagem começa, quando acaba), em s do arquivo."""
    d = _sondar(caminho, "-select_streams", "v:0", "-show_entries", "stream=start_time,duration:format=start_time,duration")
    s, f = (d.get("streams") or [{}])[0], d.get("format") or {}

    def n(v, padrao=0.0):
        return tempo._f(v, padrao)
    ini = max(n(s.get("start_time")) - n(f.get("start_time")), 0.0)
    return ini, ini + n(s.get("duration"), n(f.get("duration")))


SOM_NO_RELOGIO = "aresample=48000:async=1:first_pts=0,"        # completa com silêncio até o som começar


@functools.lru_cache(maxsize=256)
def _atrasos_do(ident: str, caminho: str) -> tuple:
    try:
        d = _sondar(caminho, "-show_entries", "stream=codec_type,start_time:stream_disposition=attached_pic:format=start_time")
    except (OSError, RuntimeError, ValueError):
        return 0.0, 0.0
    zero = tempo._f((d.get("format") or {}).get("start_time"), 0.0)

    def de(tipo):
        s = next((s for s in d.get("streams") or [] if s.get("codec_type") == tipo
                  and not (s.get("disposition") or {}).get("attached_pic")), {})
        return max(tempo._f(s.get("start_time"), zero) - zero, 0.0)
    v, a = de("video"), de("audio")
    return (v if v > 0.5 / FPS else 0.0), (a if a > 0.01 else 0.0)


def atrasos(caminho) -> tuple:
    """(s até a imagem começar, s até o som começar) no relógio do arquivo; 0 no arquivo comum. Um clipe baixado pode ter um
    dos dois começando depois, e quem só zera o começo de cada um tira o som da boca e o bipe do palavrão."""
    try:
        return _atrasos_do(_id_arquivo(caminho), str(caminho))
    except OSError:                      # o arquivo sumiu: quem for abrir reclama
        return 0.0, 0.0


@functools.lru_cache(maxsize=64)
def _pulo_da_escuta(ident: str, caminho: str) -> float:
    """Quantos segundos do começo do arquivo a escuta antiga não contava (até a 1.7.4: `-ss 0` e sem completar o silêncio). Medido
    refazendo o começo dos dois jeitos: com a imagem atrasada, o corte cai no pacote de som mais perto, e não na hora exata."""
    from .. import midia   # noqa: PLC0415
    novo = len(midia.audio_16k(caminho, 0.0, 20.0))
    antigo = len(midia.rodar([midia.FFMPEG, "-v", "error", "-ss", "0", "-t", "20", "-i", caminho, "-vn", "-ac", "1", "-ar", "16000",
                              "-f", "f32le", "-"], timeout=160.0).stdout) // 4
    return max((novo - antigo) / 16000, 0.0)


def falas_no_relogio(caminho, falas):
    """A fala como o app a ouviu ([[ini, fim, palavra, ...]], ou a transcrição inteira) conta do começo do SOM: aqui ela vai para o
    relógio do arquivo, que é o do projeto. Sem atraso, volta a mesma lista. Transcrição já convertida ("relogio": "arquivo")
    não é convertida de novo."""
    if not falas or isinstance(falas, dict) and falas.get("relogio") == "arquivo":      # antes de medir: abre o FFmpeg
        return falas
    if not any(atrasos(caminho)):
        return falas
    a = _pulo_da_escuta(_id_arquivo(caminho), str(caminho))
    if not a:
        return falas
    if isinstance(falas, dict):
        segs = [dict(s, **{k: s[k] + a for k in ("inicio", "fim", "ini", "start", "end") if isinstance(s.get(k), (int, float))})
                if isinstance(s, dict) else s for s in falas.get("segmentos") or []]
        return dict(falas, palavras=falas_no_relogio(caminho, falas.get("palavras") or []), segmentos=segs, relogio="arquivo")
    return [[round(w[0] + a, 3), round(w[1] + a, 3), *w[2:]] for w in falas]


# ------------------------------------------------------------------ pedaços
def dividir(dur: float, passo: float | None = None) -> list:
    """[(de, ate)] do vídeo: pedaços de ~60 s em segundo cheio; o último engole um resto de menos de 10 s."""
    dur, passo = float(dur or 0.0), passo or PEDACO_S
    if dur <= 0:
        return []
    n = max(1, math.floor(dur / passo) + (1 if dur % passo >= RESTO_MIN else 0))
    pontos = [k * passo for k in range(n)] + [dur]
    return list(zip(pontos, pontos[1:]))


def quadros_do_pedaco(de: float, ate: float, dur: float) -> tuple:
    """(primeiro quadro, um depois do último) na grade do projeto: emendados, os pedaços têm quadro(dur) quadros."""
    total = tempo.quadro(dur, FPS)
    q1 = total if ate >= dur - 0.5 / FPS else tempo.quadro(ate, FPS)
    return min(max(tempo.quadro(de, FPS), 0), total), min(q1, total)


def _cobre(faixas, a: float, b: float, folga: float = 0.05) -> bool:
    ate = a
    for x, y in sorted((float(p[0]), float(p[1])) for p in faixas):
        if x > ate + folga:
            break
        ate = max(ate, y)
    return ate >= b - folga


def _unir(faixas) -> list:
    out = []
    for x, y in sorted((float(p[0]), float(p[1])) for p in faixas):
        if out and x <= out[-1][1] + 0.05:
            out[-1][1] = max(out[-1][1], y)
        else:
            out.append([x, y])
    return out


# ------------------------------------------------------------------ enquadramento: analisar
def modo_do_video(corte: dict, video: str) -> str:
    """O layout pedido para o vídeo (auto | rosto | duplo | cinema)."""
    e = (corte.get("enquadramento") or {}).get(video) if isinstance(corte.get("enquadramento"), dict) else None
    m = (e or {}).get("modo") if isinstance(e, dict) else None
    m = (None if m == "livre" else m) or corte.get("modo")
    if not m and corte.get("base"):
        try:
            m = corte["base"][video]["enquadramento"]["modo"]
        except (KeyError, TypeError):
            m = None
    return m or "auto"


# ------------------------------------------------------------------ enquadramento à mão (contrato, 8.5)
COLA_S = 0.07                 # divisa de uma parte a menos disso de uma troca de câmera: as duas viram uma (não fica lasca)


def partes_a_mao(corte: dict, video: str) -> list:
    """[{de, ate, modo, vista}] que a pessoa escolheu para pedaços do vídeo, em segundos da origem. vista = (x, y, escala):
    centro do recorte em fração da filmagem. Parte estragada fica de fora."""
    e = (corte.get("enquadramento") or {}).get(video) if isinstance(corte.get("enquadramento"), dict) else None
    out = []
    for p in (e.get("partes") if isinstance(e, dict) and isinstance(e.get("partes"), list) else None) or []:
        if not isinstance(p, dict) or p.get("modo") not in ("auto", "rosto", "duplo", "cinema", "livre"):
            continue
        de, ate = tempo._f(p.get("inicio"), 0.0), tempo._f(p.get("fim"), math.inf)
        if ate - de < 2 / FPS:
            continue
        vista = None
        if p["modo"] == "livre":
            vista = (min(max(tempo._f(p.get("x_pct"), 50.0) / 100, 0.0), 1.0), min(max(tempo._f(p.get("y_pct"), 50.0) / 100, 0.0), 1.0),
                     min(max(tempo._f(p.get("escala"), 1.0), 1.0), 4.0))
        out.append({"de": max(de, 0.0), "ate": ate, "modo": p["modo"], "vista": vista})
    return out


def modo_para_olhar(corte: dict, video: str) -> str:
    """O modo a pedir em enquadrar(): o do vídeo, ou "auto" quando só uma parte dele depende dos rostos."""
    m = modo_do_video(corte, video)
    return "auto" if m == "cinema" and any(p["modo"] in ("auto", "rosto", "duplo") for p in partes_a_mao(corte, video)) else m


def _fixo(corte: dict, video: str, w: int, h: int) -> str | None:
    """Layout do vídeo inteiro quando ele não depende dos rostos nem tem parte à mão."""
    return None if partes_a_mao(corte, video) else _sem_rosto(corte.get("formato", "vertical"), modo_do_video(corte, video), w, h)


def _enq(corte: dict, video: str, src=None, legenda: bool = False) -> dict | None:
    """O enquadramento gravado com as partes à mão por cima ("a_mao": True). Não olha o vídeo: None = falta analisar. `src` só
    é preciso quando não há nada gravado. Sem partes, devolve o gravado como está."""
    b = (corte.get("base") if isinstance(corte.get("base"), dict) else {}).get(video)
    e = b.get("enquadramento") if isinstance(b, dict) else None
    partes = partes_a_mao(corte, video)
    if not partes or isinstance(e, dict) and e.get("a_mao"):
        return e
    formato, modo = corte.get("formato", "vertical"), modo_do_video(corte, video)
    tem = isinstance(e, dict) and e.get("versao") == VERSAO and e.get("formato") == formato and "decisoes" in e
    if not tem:
        if src is None:
            return None
        i = _info(src)
        e = {"versao": VERSAO, "video": video, "tam": _tam(src), "dur": float(i.duracao), "w": i.largura, "h": i.altura, "formato": formato,
             "modo": "cinema", "cobre": [], "amostras": [], "trocas": []}
    w, h, dur = e["w"], e["h"], float(e["dur"])
    inf = SimpleNamespace(largura=w, altura=h, vertical=h > w)
    fundo = _sem_rosto(formato, modo, w, h)
    olhar = [p for p in partes if p["modo"] != "livre" and _sem_rosto(formato, p["modo"], w, h) is None]
    if fundo is None and (not tem or e["modo"] != modo) or olhar and e["modo"] == "cinema":
        return None
    if fundo:
        ds = [dict(_plano(0.0, dur, fundo, None, inf), manual=modo == "cinema")]
        planos, rostos = [[0.0, fundo]], []
    else:
        ds, planos, rostos = e["decisoes"], e.get("planos") or [], e.get("rostos") or []
    out = dict(e, modo=modo, a_mao=True, cobre=e["cobre"] if fundo is None or olhar else [[0.0, dur]])
    for p in partes:
        i, f = p["de"], min(p["ate"], dur)
        juntas = [x for d in ds for x in (d["de"], d["ate"])]
        i, f = (min(juntas, key=lambda x: abs(x - v)) if min(abs(x - v) for x in juntas) < COLA_S else v for v in (i, f))
        if f - i < 1 / FPS:
            continue
        if p["modo"] == "livre" or p not in olhar:
            nova = _plano(i, f, "cinema" if p["modo"] == "livre" else _sem_rosto(formato, p["modo"], w, h), None, inf)
            meus = [dict(nova, manual=p["modo"] == "cinema", **({"vista": _vista_livre(p["vista"], w, h, formato)} if p["vista"] else {}))]
        else:
            cobre = [[max(x, i), min(y, f)] for x, y in e["cobre"] if min(y, f) - max(x, i) > 1 / FPS]
            meus = _decisoes(dict(e, modo=p["modo"], cobre=cobre))
        ds = sorted([x for d in ds for x in _sem_faixa(d, i, f)] + meus, key=lambda d: d["de"])
        if legenda:
            volta = [lay for t, lay in planos if t <= f + 1e-6][-1:]
            ps, rs = _legenda_de(dict(e, decisoes=meus))
            planos = sorted([x for x in planos if not i - 1e-3 <= x[0] < f + 1e-3] + ps + ([[f, volta[0]]] if volta and f < dur - 0.05 else []),
                            key=lambda x: x[0])
            rostos = sorted([x for x in rostos if not i <= x[0] < f] + rs, key=lambda x: x[0])
    return dict(out, decisoes=ds, planos=planos, rostos=rostos)


def _sem_faixa(d: dict, i: float, f: float) -> list:
    """A decisão sem [i, f]: 0, 1 ou 2 pedaços. "inteiro" guarda o plano de antes (a vista da GoPro é escolhida por ele)."""
    if d["ate"] <= i + 1e-6 or d["de"] >= f - 1e-6:
        return [d]
    d = dict(d, inteiro=d.get("inteiro") or [d["de"], d["ate"]])
    return ([dict(d, ate=round(i, 3))] if i - d["de"] > 1e-3 else []) + ([dict(d, de=round(f, 3))] if d["ate"] - f > 1e-3 else [])


def _vista_livre(v: tuple, w: int, h: int, formato: str) -> dict:
    """O recorte à mão em fração da filmagem: escala 1 = o maior que cabe no formato."""
    from .. import renderizar as R   # noqa: PLC0415
    ow, oh = R.TAMANHOS[formato]
    lh = min(1.0, w * oh / ow / h) / v[2]
    lw = lh * h * ow / oh / w
    return {"livre": True, "x": round(min(max(v[0] - lw / 2, 0.0), 1.0 - lw), 5), "y": round(min(max(v[1] - lh / 2, 0.0), 1.0 - lh), 5),
            "w": round(lw, 5), "h": round(lh, 5)}


def com_a_mao(corte: dict, video: str, caminho=None) -> dict:
    """base[video] com as partes à mão já por cima: é a que placa_no_ponto e area_na_origem precisam receber."""
    b = (corte.get("base") or {}).get(video) or {}
    return dict(b, enquadramento=_enq(corte, video, caminho) or b.get("enquadramento") or {})


def garantir_partes(corte: dict, videos: dict, trechos: list, cfg: dict) -> None:
    """Para o render: vídeo com parte à mão que depende dos rostos e sem análise na base é analisado agora, só onde aparece."""
    from .. import editor_render as E   # noqa: PLC0415
    for v in dict.fromkeys(t["video"] for t in trechos):
        if not partes_a_mao(corte, v):
            continue
        usos = [(float(t["inicio"]), float(t["fim"])) for t in trechos if t["video"] == v]
        try:
            dur = float(_info(videos[v]).duracao)
            modo = modo_do_video(corte, v)
            if all(planos_gravados(corte, v, videos[v], a, min(b, dur), modo) is not None for a, b in usos):
                continue
            es = [enquadrar(videos[v], v, a, b, corte.get("formato", "vertical"), modo_para_olhar(corte, v), cfg)
                  for a, b in dividir(dur) if any(x < b and y > a for x, y in usos)]
            antes = corte.get("base") if isinstance(corte.get("base"), dict) else {}
            corte["base"] = {**antes, v: dict(antes.get(v) or {}, enquadramento=juntar_enquadramento(es))}
        except Cancelado:
            raise
        except Exception as ex:  # noqa: BLE001  (o vídeo sai com o enquadramento automático, e a pessoa fica sabendo)
            corte["enquadramento"] = {**corte["enquadramento"], v: {"modo": modo_do_video(corte, v)}}
            E.avisar(f"O enquadramento que você escolheu em alguns pedaços não entrou ({type(ex).__name__}).")


def cinema_da_pessoa(amostras, padrao: bool) -> bool:
    g = getattr(amostras, "gravado", None)
    return bool(g["plano"].get("manual", padrao)) if g else padrao


def vista_do_plano(amostras) -> dict:
    """Para o info_trechos do render: a vista do pedaço que a pessoa enquadrou (nenhuma, se ela pediu a cena toda)."""
    g = getattr(amostras, "gravado", None)
    p = g["plano"] if g else {}
    return {"vista": p["vista"]} if p.get("vista") else {"vista": None} if p.get("manual") else {}


def _sem_rosto(formato: str, modo: str, w: int, h: int) -> str | None:
    """Layout que não depende dos rostos (não lê o vídeo), ou None."""
    if formato == "horizontal":
        return "cinema"
    if h > w:
        return "vertical"
    return "cinema" if modo == "cinema" else None


def enquadrar(caminho, video: str, de: float, ate: float, formato: str, modo: str, cfg: dict | None = None,
              cancelar=None) -> dict:
    """Rostos, trocas de câmera e a decisão de enquadramento de [de, ate]. Junte os pedaços com juntar_enquadramento: a
    decisão final olha o vídeo inteiro."""
    modo = modo if modo in ("auto", "rosto", "duplo", "cinema") else "auto"
    with _tarefa(caminho, cancelar) as tar:
        inf = tar.abrir()
        dur = float(inf.duracao or ate)
        de, ate = max(0.0, float(de)), min(float(ate), dur)
        out = {"versao": VERSAO, "video": video, "tam": _tam(caminho), "dur": round(dur, 3), "w": inf.largura,
               "h": inf.altura, "formato": formato, "modo": modo, "cobre": [[round(de, 3), round(ate, 3)]],
               "amostras": [], "trocas": []}
        if _sem_rosto(formato, modo, inf.largura, inf.altura) is None:
            out["amostras"], out["trocas"] = _rostos_do_pedaco(caminho, inf, de, ate, tar)
        return _decidir(out)


def _rostos_do_pedaco(caminho, inf, de: float, ate: float, tar: _Tarefa) -> tuple:
    from .. import config, rostos   # noqa: PLC0415
    arq = config.CACHE / "destaq" / f"rostos_{_chave(_id_arquivo(caminho), round(de, 3), round(ate, 3), VERSAO)}.json"
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        return d["amostras"], d["trocas"]
    except (OSError, ValueError, KeyError):
        pass
    a0 = max(0.0, de - FOLGA_ROSTO)
    for tentativa in (0, 1):
        tar.curtas.clear()
        am = rostos.amostrar(str(caminho), a0, ate, inf)
        if am and not tar.curtas:
            break
        tar.sem_gpu = True                # leitura que não chegou ao fim: de novo, só no processador
    amostras = [[round(a0 + t, 3), [[round(float(v), 4) for v in f] for f in fs]] for t, fs in am
                if de - 1e-6 <= a0 + t < ate - 1e-6]
    trocas = [round(a0 + t, 3) for t in am.trocas or [] if de - 1e-6 <= a0 + t < ate - 1e-6 and a0 + t > 1e-3]
    if not tar.curtas:
        _guardar(arq, {"amostras": amostras, "trocas": trocas})
    return amostras, trocas


def _guardar(arq: Path, dados) -> None:
    from .. import config   # noqa: PLC0415
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        config.gravar_atomico(arq, json.dumps(dados))
    except OSError:
        pass


def juntar_enquadramento(partes: list) -> dict:
    """Junta os pedaços de enquadrar (do mesmo vídeo, formato e modo) e decide de novo, olhando o vídeo inteiro."""
    partes = [p for p in partes if p]
    if not partes:
        return {}
    k = ("versao", "tam", "formato", "modo", "w", "h")
    if any([p.get(x) for x in k] != [partes[0].get(x) for x in k] for p in partes):
        raise ValueError("Os pedaços do enquadramento são de vídeos ou pedidos diferentes.")
    out = {x: v for x, v in partes[0].items() if x not in ("decisoes", "planos", "rostos")}
    out["cobre"] = _unir(f for p in partes for f in p["cobre"])
    out["amostras"] = [v for _, v in sorted({a[0]: a for p in partes for a in p["amostras"]}.items())]
    out["trocas"] = sorted({t for p in partes for t in p["trocas"]})
    return _decidir(out)


def _amostras(lista, a: float = 0.0, rosto_min: float = 0.0):
    from .. import rostos   # noqa: PLC0415
    return rostos.Amostras((t - a, [tuple(f) for f in fs if f[2] >= rosto_min]) for t, fs in lista)


def _fatia(lista: list, a: float, b: float) -> list:
    """Os itens [t, ...] com a <= t < b de uma lista em ordem de tempo, sem percorrer a lista toda."""
    return lista[bisect_left(lista, a, key=lambda x: x[0]):bisect_left(lista, b, key=lambda x: x[0])]


def _decidir(enq: dict) -> dict:
    """Preenche `decisoes`, e `planos` e `rostos`, da legenda."""
    enq["decisoes"] = _decisoes(enq)
    enq["planos"], enq["rostos"] = _legenda_de(enq)
    return enq


def _decisoes(enq: dict) -> list:
    """O layout e o recorte de cada plano, com as mesmas regras do render (renderizar._planos_do_trecho), sobre tudo o que está coberto."""
    from .. import renderizar as R   # noqa: PLC0415
    inf = SimpleNamespace(largura=enq["w"], altura=enq["h"], vertical=enq["h"] > enq["w"])
    fixo = _sem_rosto(enq["formato"], enq["modo"], enq["w"], enq["h"])
    planos = []
    for c0, c1 in enq["cobre"]:
        am = _amostras(_fatia(enq["amostras"], c0 - 1e-6, c1), c0)
        if fixo or not am:
            planos.append(_plano(c0, c1, fixo or "cinema", None, inf))
            continue
        am.trocas = [t - c0 for t in enq["trocas"] if c0 < t < c1]
        lista = R._planos_do_trecho(inf, am, c1 - c0, enq["modo"])
        if len(lista) == 1:
            lista = [(0.0, c1 - c0, *R._modo_do_plano(inf, am, enq["modo"]))]
        for r0, r1, layout, am_p in lista:
            filtrado = layout == "rosto" and sum(len(f) for _, f in am_p) < sum(
                len(f) for _, f in _fatia(am, r0 - 1e-6, r1 - 1e-6))
            planos.append(_plano(c0 + r0, c0 + r1, layout, am_p, inf, R.TAM_ROSTO if filtrado else 0.0))
    return planos


def _plano(de: float, ate: float, layout: str, am, inf, rosto_min: float = 0.0) -> dict:
    from .. import renderizar as R, rostos   # noqa: PLC0415
    p = {"de": round(de, 3), "ate": round(ate, 3), "layout": layout}
    if layout not in ("rosto", "duplo") or not am:
        return p
    d = ate - de
    abertos = [(x, y) for x, y, aberto, _ in R._pedacos([(0.0, d)], am) if aberto]
    if abertos and sum(y - x for x, y in abertos) >= d - 0.05:       # ninguém no plano todo
        return dict(p, layout="cinema")
    alt = R._alt_rosto(am) if layout == "rosto" else None
    fixo = d <= R.PLANO_CURTO_FIXO
    cw, _ = R._dims(layout, inf, alt)
    lados = {"meio": None} if layout == "rosto" else {"esq": "esq", "dir": "dir"}
    p.update(fixo=fixo, alt=alt, rosto_min=rosto_min, abertos=[[round(de + x, 3), round(de + y, 3)] for x, y in abertos],
             olhos={k: _arred(rostos.altura_olhos(am, v)) for k, v in lados.items()},
             centros={k: _enxugar([[round(de + t, 3), round(c, 4)] for (t, _), c in zip(
                 am, R._trilha(am, v, fixo, cw / inf.largura / 2))]) for k, v in lados.items()})
    return p


def _arred(v):
    return None if v is None else round(float(v), 4)


def _enxugar(pontos: list) -> list:
    """Tira os pontos do meio de um lugar parado."""
    return [p for k, p in enumerate(pontos) if k in (0, len(pontos) - 1) or not pontos[k - 1][1] == p[1] == pontos[k + 1][1]]


# ------------------------------------------------------------------ enquadramento: usar (render, prévia, janela e base)
def planos_gravados(corte: dict, video: str, src, a: float, b: float, modo: str) -> list | None:
    """[(r0, r1, layout, amostras)] de [a, b], relativos a `a`, como renderizar._planos_do_trecho. `amostras.gravado` leva a
    decisão da base. None = sem base, base de outro pedido ou que não cobre tudo: o render analisa. src None = não confere o arquivo (legenda)."""
    try:
        enq = _enq(corte, video, src)
        mao = bool(enq.get("a_mao"))
        if not mao and (modo not in ("auto", "rosto", "duplo") or enq["formato"] != "vertical" or enq["modo"] != modo) \
                or enq["versao"] != VERSAO or (src is not None and enq["tam"] != _tam(src)) or not _cobre(enq["cobre"], a, b):
            return None
        meus = [p for p in enq["decisoes"] if p["ate"] > a + 1e-3 and p["de"] < b - 1e-3]
        if len(meus) > 1:             # lasca de um plano na ponta do corte: fica com o vizinho
            meus = [p for p in meus if min(p["ate"], b) - max(p["de"], a) > 0.06] or meus[:1]
        if not meus or any(p["layout"] not in ("rosto", "duplo", "cinema") + (("vertical",) if mao else ()) for p in meus):
            return None
        pontos = [a] + [p["de"] for p in meus[1:]] + [b]
        out = []
        for p, x, y in zip(meus, pontos, pontos[1:]):
            _conferir_plano(p)
            out.append((x - a, y - a, p["layout"], no_trecho({"plano": p, "amostras": enq["amostras"]}, x, y)))
        return out
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, OSError):
        return None


def _conferir_plano(p: dict) -> None:
    if p["layout"] in ("rosto", "duplo"):
        for k in ("meio",) if p["layout"] == "rosto" else ("esq", "dir"):
            if not p["centros"][k] or any(len(x) != 2 for x in p["centros"][k]):
                raise ValueError("plano sem o lugar do recorte")


def no_trecho(gravado: dict, a: float, b: float):
    """As amostras do pedaço [a, b], no relógio dele, com a decisão da base junto."""
    p = gravado["plano"]
    am = _amostras(_fatia(gravado["amostras"], a - 1e-6, b - 1e-6), a, float(p.get("rosto_min") or 0.0))
    am.luma, am.trocas, am.gravado = None, None, {"plano": p, "amostras": gravado["amostras"], "a": a}
    return am


def do_plano(amostras) -> dict:
    """Para editor_render.extras_trecho: a vista da GoPro é escolhida pelo plano inteiro."""
    g = getattr(amostras, "gravado", None)
    return {"plano": tuple(g["plano"].get("inteiro") or (g["plano"]["de"], g["plano"]["ate"]))} if g else {}


def centros(gravado: dict, lado: str | None, ts: list) -> list:
    """Centro do recorte (fração da largura) nos instantes `ts`, relativos ao trecho."""
    import numpy as np   # noqa: PLC0415
    pts = gravado["plano"]["centros"][lado or "meio"]
    return [float(v) for v in np.interp([gravado["a"] + t for t in ts], [p[0] for p in pts], [p[1] for p in pts])]


def olhos(gravado: dict, lado: str | None):
    return (gravado["plano"].get("olhos") or {}).get(lado or "meio")


def comandos_crop(gravado: dict, lado: str | None, nome: str, larg: int, larg_crop: int, dur: float) -> str:
    """Texto do sendcmd com o x do recorte em cada quadro (vale para 30 e 60 fps); só as mudanças."""
    linhas, ultimo = [], None
    ts = [k / 60 for k in range(int(max(dur, 0.0) * 60) + 2)]
    for t, c in zip(ts, centros(gravado, lado, ts)):
        x = int(min(max(c * larg - larg_crop / 2, 0), larg - larg_crop))
        x -= x % 2
        if x != ultimo:
            linhas.append(f"{max(t - 0.004, 0.0):.3f} {nome} x {x};")
            ultimo = x
    return "\n".join(linhas) + "\n"


def pedacos(gravado: dict, rel: list) -> list:
    """renderizar._pedacos com as aberturas da base: [(ini, fim, aberto, emenda seca)]."""
    a, abertos = gravado["a"], gravado["plano"].get("abertos") or []
    out = []
    for x, y in rel:
        pontos = sorted({x, y} | {c - a for f in abertos for c in f if x + 0.05 < c - a < y - 0.05})
        for k, (p0, p1) in enumerate(zip(pontos, pontos[1:])):
            out.append((p0, p1, any(f[0] <= a + (p0 + p1) / 2 < f[1] for f in abertos), k == 0))
    return out


def _legenda_de(enq: dict) -> tuple:
    """("planos", "rostos") no formato que o destaq/legenda_projeto.py lê (e converte para o montado): as saídas de
    renderizar._inicios_planos e _rostos_no_tempo com o vídeo inteiro num trecho só."""
    from .. import renderizar as R   # noqa: PLC0415
    inf = SimpleNamespace(largura=enq["w"], altura=enq["h"], vertical=enq["h"] > enq["w"])
    infos = []
    for p in enq["decisoes"]:
        d, lay = p["ate"] - p["de"], p["layout"]
        info = {"offset": p["de"], "ints": [(0.0, d)], "pedacos": [(0.0, d, False)], "modo": lay, "amostras": [], "inf": inf}
        if lay in ("rosto", "duplo"):
            am = no_trecho({"plano": p, "amostras": enq["amostras"]}, p["de"], p["ate"])
            info.update(amostras=am, pedacos=pedacos(am.gravado, [(0.0, d)]), alt_rosto=p["alt"], fixo=p["fixo"],
                        y_a=_y_recorte(R, am.gravado, None, inf, p["alt"]))
        elif p.get("vista"):
            info.update(amostras=no_trecho({"plano": p, "amostras": enq["amostras"]}, p["de"], p["ate"]), vista=p["vista"])
        infos.append(info)
    return ([[t, lay] for t, lay in R._inicios_planos(infos)],
            [[round(t, 3), [[round(float(v), 4) for v in r] for r in lst]]
             for t, lst in R._rostos_no_tempo(infos, *R.TAMANHOS[enq["formato"]])])


def recusou(corte: dict, video: str, modo: str, usou: bool) -> bool:
    """O render montou este trecho sem o enquadramento gravado, ou com outro pedido de layout? (Só conta o gravado por este
    módulo, com `decisoes`: quem trouxe só "planos" e "rostos" quer a legenda neles.)"""
    b = corte["base"].get(video) if isinstance(corte.get("base"), dict) else None
    e = b.get("enquadramento") if isinstance(b, dict) else None
    return isinstance(e, dict) and "decisoes" in e and not usou and (e.get("modo", modo) != modo or modo in ("auto", "rosto", "duplo"))


def sem_recusados(corte: dict, recusados: dict) -> dict:
    """O corte sem o enquadramento gravado dos vídeos em que o render não pôde usá-lo ({video: modo pedido}): a legenda
    tem de seguir a imagem que saiu."""
    if not recusados:
        return corte
    base = dict(corte.get("base") or {})
    for v, modo in recusados.items():
        base[v] = dict(base.get(v) if isinstance(base.get(v), dict) else {}, enquadramento={"modo": modo})
    return dict(corte, base=base)


def _y_recorte(R, gravado: dict, lado: str | None, inf, alt) -> int:
    """O y do recorte em pixels: a mesma conta de renderizar._comandos_enquadramento."""
    p = gravado["plano"]
    if p["layout"] != "rosto":
        return 0                      # no duplo cada metade usa a altura toda
    _, ch = R._dims("rosto", inf, alt)
    folga = inf.altura - inf.altura % 2 - ch
    cy = olhos(gravado, lado)
    if cy is None or folga <= 0:
        return folga // 2 // 2 * 2
    alvo = R.OLHOS_Y_BAIXO if alt and alt < R.ALT_ROSTO else R.OLHOS_Y
    return int(min(max(cy * inf.altura - alvo * ch, 0), folga)) // 2 * 2


# ------------------------------------------------------------------ placas
def achar_placas(caminho, video: str, de: float, ate: float, cfg: dict | None = None, cancelar=None) -> list:
    """Placas de [de, ate] (procuradas com folga nas pontas e seguidas para dentro dos vizinhos: a placa que atravessa a
    divisa fica coberta dos dois lados). O 1º item diz até onde a procura foi. Junte os pedaços com juntar_placas.
    Canal com o desfoque de placas desligado: não procura (lista vazia); ligando depois, a falta da cobertura faz procurar."""
    from .. import placas   # noqa: PLC0415
    if not _borra_placas({}, cfg):
        with _tarefa(caminho, cancelar):
            return []
    with _tarefa(caminho, cancelar) as tar:
        inf = tar.abrir()
        dur = float(inf.duracao or ate)
        de, ate = max(0.0, float(de)), min(float(ate), dur)
        a, b = max(0.0, de - FOLGA_PLACA), min(dur, ate + FOLGA_PLACA)
        tentar = {"seguir_em": (round(max(0.0, a - SEGUIR_ALEM), 2), round(min(dur, b + SEGUIR_ALEM), 2)), "com_trocas": True}
        for tentativa in (0, 1):
            tar.curtas.clear()
            achadas = placas.placas_do_trecho(str(caminho), round(a, 2), round(b, 2), inf=inf,
                                              cortes=(0.0,) if de <= 0 else (), **tentar)
            if not tar.curtas or tentativa:
                break
            # a leitura parou no meio (placa de vídeo, disco): de novo no processador, sem o resultado guardado
            tar.sem_gpu = True
            tentar["seguir_em"] = (tentar["seguir_em"][0], round(tentar["seguir_em"][1] - 0.01, 2))
        if tar.curtas:
            raise RuntimeError(f"Não consegui ler um pedaço de {Path(caminho).name} para procurar placas.")
        id0 = int(round(de * 10)) * 1000
        out = [{"tipo": "cobertura", "video": video, "inicio": round(de, 3), "fim": round(ate, 3), "tam": _tam(caminho),
                "busca": placas.VERSAO_CACHE, "detector": placas.detector_em_uso(), "unidade": "%",
                "x": 0, "y": 0, "w": 0, "h": 0}]
        for p in achadas:
            if p["fim"] > p["inicio"]:
                out.append({"video": video, **{k: p[k] for k in ("inicio", "fim", "nota", "n", "t")}, **_em_pct(p),
                            "trilha": id0 + int(p.get("trilha") or 0)})
        return out


def juntar_placas(partes: list) -> list:
    """Junta as listas de achar_placas: a mesma placa vista por dois pedaços vira uma trilha só."""
    marcas: dict = {}
    itens, donos = [], []
    for k, parte in enumerate(partes):
        for p in parte or []:
            if p.get("tipo") == "cobertura":
                marcas.setdefault((p["video"], p["tam"], p["busca"], p["detector"]), []).append((p["inicio"], p["fim"]))
            else:
                itens.append(p)
                donos.append(k)
    pai: dict = {}

    def raiz(x):
        while pai.get(x, x) != x:
            x = pai[x]
        return x
    ordem = sorted(range(len(itens)), key=lambda i: itens[i]["inicio"])
    vivos: list = []
    for i in ordem:
        p = itens[i]
        vivos = [j for j in vivos if itens[j]["fim"] >= p["inicio"]]
        for j in vivos:
            q = itens[j]
            if donos[j] != donos[i] and raiz(p["trilha"]) != raiz(q["trilha"]) and _iou(p, q) >= 0.3:
                x, y = sorted((raiz(p["trilha"]), raiz(q["trilha"])))
                pai[y] = x
        vivos.append(i)
    base = {"unidade": "%", "x": 0, "y": 0, "w": 0, "h": 0}
    out = [{"tipo": "cobertura", "video": v, "inicio": x, "fim": y, "tam": tam, "busca": bu, "detector": d, **base}
           for (v, tam, bu, d), fx in marcas.items() for x, y in _unir(fx)]
    return out + [dict(itens[i], trilha=raiz(itens[i]["trilha"])) for i in ordem]


def _em_pct(p: dict) -> dict:
    return {k: round(float(p[k]) * 100, 3) for k in ("x", "y", "w", "h")}


def _em_fracao(p: dict) -> dict:
    return {k: float(p[k]) / 100 for k in ("x", "y", "w", "h")}


def _iou(p: dict, q: dict) -> float:
    iw = min(p["x"] + p["w"], q["x"] + q["w"]) - max(p["x"], q["x"])
    ih = min(p["y"] + p["h"], q["y"] + q["h"]) - max(p["y"], q["y"])
    inter = max(iw, 0.0) * max(ih, 0.0)
    return inter / max(p["w"] * p["h"] + q["w"] * q["h"] - inter, 1e-9)


def areas_gravadas(corte: dict, video: str, src, a: float, b: float) -> list | None:
    """Áreas de placa de [a, b] para editor_render.areas_borrar (tempos relativos a `a`), ou None = a base não garante este
    pedaço e a procura tem de ser feita agora. Os pedaços são juntados no relógio do vídeo inteiro, e só depois cortados:
    a caixa em cada instante é a mesma na base, na janela e no vídeo final."""
    from .. import editor_render as E, placas   # noqa: PLC0415
    b_ = corte["base"].get(video) if isinstance(corte.get("base"), dict) else None
    lista = b_.get("placas") if isinstance(b_, dict) else None
    if not isinstance(lista, list):
        return None
    tam = _tam(src) if src is not None else None
    marcas = [(p["inicio"], p["fim"]) for p in lista if p.get("tipo") == "cobertura" and tam in (None, p.get("tam"))
              and p.get("busca") == placas.VERSAO_CACHE and p.get("video") == video and p.get("unidade") == "%"]
    if not _cobre(marcas, a, b):
        return None
    areas, primeira = [], {}
    fora, soltas = _trilhas_ignoradas(lista, video, corte.get("placas_ignoradas"))
    for p in lista:
        if p.get("tipo") == "cobertura":
            continue
        p = dict(p, **_em_fracao(p))
        vals = [tempo._f(p[k]) for k in ("inicio", "fim", "x", "y", "w", "h")]
        if None in vals or vals[4] <= 0 or vals[5] <= 0:
            return None                                   # item estragado: na dúvida, procura de novo
        if p.get("trilha") in fora or E._ignorada(dict(p, video=video), soltas):
            continue
        ar = {"x": vals[2], "y": vals[3], "w": vals[4], "h": vals[5], "t0": vals[0], "t1": vals[1], "placa": True,
              "trilhas": [p["trilha"]]}
        areas.append(ar)
        k = p["trilha"]
        if k not in primeira or ar["t0"] < primeira[k][0]["t0"]:
            primeira[k] = (ar, float(p.get("t") or ar["t0"]))
    juntas = E._juntar(areas, E.JUNTAR_PEDACO, E.JUNTAR_FOLGA, "trilha")
    # corte feito pela pessoa: como no render de sempre, a placa confirmada até 4 s depois dele é borrada desde ele
    if a > 0 and not corte.get("_pedaco_base") and not _troca_de_plano(b_, a):
        juntas += [dict(ar, t0=a, t1=ar["t0"]) for ar, t in primeira.values() if a < ar["t0"] and t <= a + placas.INICIO_PERTO]
    return [dict(p, t0=max(p["t0"] - a, 0.0), t1=min(p["t1"] - a, b - a), gravada=True)
            for p in juntas if p["t1"] > a and p["t0"] < b]


def _trilhas(lista: list) -> dict:
    """{trilha: {"inicio","fim","x","y","w","h"}} da placa inteira, em fração do quadro de origem."""
    out: dict = {}
    for p in lista:
        if p.get("tipo") == "cobertura":
            continue
        q, k = _em_fracao(p), p["trilha"]
        x0, y0, x1, y1 = q["x"], q["y"], q["x"] + q["w"], q["y"] + q["h"]
        a = out.setdefault(k, [p["inicio"], p["fim"], x0, y0, x1, y1])
        out[k] = [min(a[0], p["inicio"]), max(a[1], p["fim"]), min(a[2], x0), min(a[3], y0), max(a[4], x1), max(a[5], y1)]
    return {k: {"inicio": a[0], "fim": a[1], "x": a[2], "y": a[3], "w": a[4] - a[2], "h": a[5] - a[3]} for k, a in out.items()}


def _trilhas_ignoradas(lista: list, video: str, ignoradas) -> tuple:
    """(trilhas que saem inteiras, as ignoradas que não são de trilha nenhuma). "Não é placa" (placa_no_ponto) guarda a caixa
    e o tempo da trilha inteira: tira só a trilha que bate com os dois, e nunca a placa vizinha que está dentro da caixa."""
    fora, soltas, ts = set(), [], None
    for g in ignoradas if isinstance(ignoradas, list) else []:
        try:
            if g.get("inicio") is None or g.get("fim") is None or g.get("video") not in (None, video):
                raise ValueError
            ts = _trilhas(lista) if ts is None else ts
            a, b, melhor = float(g["inicio"]), float(g["fim"]), (0.8, None)
            cx = {k: float(g[k]) for k in ("x", "y", "w", "h")}
            for k, t in ts.items():
                junto = min(b, t["fim"]) - max(a, t["inicio"])
                nota = min(_iou(cx, t), junto / max(max(b, t["fim"]) - min(a, t["inicio"]), 1e-6))
                if nota > melhor[0]:
                    melhor = (nota, k)
            if melhor[1] is None:
                raise ValueError
            fora.add(melhor[1])
        except (KeyError, TypeError, ValueError, AttributeError):
            soltas.append(g)
    return fora, soltas


def _para_a_origem(base_do_video: dict, s: float, x: float, y: float, info: dict, formato: str, fora: bool = False,
                   metade: float | None = None) -> tuple | None:
    """Ponto do quadro do projeto (fração) -> ponto do quadro de origem (fração) no instante `s`. None = o ponto está no
    fundo desfocado, ou o enquadramento deste instante não está gravado. fora=True: devolve também o ponto de fora da
    imagem. metade = o y que diz em qual metade do "duplo" a conta é feita (sem ele, o do próprio ponto)."""
    from .. import renderizar as R   # noqa: PLC0415
    enq = base_do_video.get("enquadramento") or {}
    inf = SimpleNamespace(largura=int(info["w"]), altura=int(info["h"]), vertical=info["h"] > info["w"])
    ow, oh = R.TAMANHOS[formato]
    lay = None if enq.get("a_mao") else _sem_rosto(formato, str(enq.get("modo") or "auto"), inf.largura, inf.altura)
    p = None
    if lay is None:
        if enq.get("formato", formato) != formato:
            return None
        ds = enq.get("decisoes") or []
        p = next((d for d in ds if d["de"] <= s < d["ate"]), ds[-1] if ds and abs(s - ds[-1]["ate"]) < 0.5 else None)
        if p is None:
            return None
        lay = "cinema" if any(a <= s < b for a, b in p.get("abertos") or []) else p["layout"]
    if p and p.get("vista"):              # à mão
        from .. import editor_render as E   # noqa: PLC0415
        w, h, x0, y0 = E.retangulo_vista(p["vista"], inf, ow, oh)
        px, py = x0 + x * w, y0 + y * h
    elif lay in ("rosto", "duplo"):
        g = {"plano": p, "amostras": [], "a": s}
        alt = p.get("alt") if lay == "rosto" else None
        cw, ch = R._dims(lay, inf, alt)
        lado, topo, alto = (None, 0.0, 1.0) if lay == "rosto" else ("esq", 0.0, 0.5) if (y if metade is None else metade) < 0.5 else ("dir", 0.5, 0.5)
        x0 = min(max(centros(g, lado, [0.0])[0] * inf.largura - cw / 2, 0), inf.largura - cw)
        px, py = x0 + x * cw, _y_recorte(R, g, lado, inf, alt) + (y - topo) / alto * ch
    elif lay == "cinema" and oh > ow and not inf.vertical:
        fw, fh, yb = R._geo_cinema(ow, oh, inf, R.AMP_CINEMA_MANUAL if (p or {}).get("manual", enq.get("modo") == "cinema") else R.AMP_CINEMA_AUTO)
        px, py = (x * ow + (fw - ow) / 2) / fw * inf.largura, (y * oh - yb) / fh * inf.altura
    elif abs(inf.largura / inf.altura - ow / oh) < 0.02:
        px, py = x * inf.largura, y * inf.altura
    else:                                 # o vídeo inteiro no meio, com o fundo desfocado em volta
        e = min(ow / inf.largura, oh / inf.altura)
        px, py = (x * ow - (ow - inf.largura * e) / 2) / e, (y * oh - (oh - inf.altura * e) / 2) / e
    px, py = px / inf.largura, py / inf.altura
    return (px, py) if fora or (-0.001 <= px <= 1.001 and -0.001 <= py <= 1.001) else None


def area_na_origem(base_do_video: dict, s: float, area: dict, info: dict, formato: str) -> dict | None:
    """A caixa que a pessoa arrastou na prévia ({"x","y","w","h"}, canto e tamanho, em fração do quadro do PROJETO) no quadro
    de ORIGEM, também em fração, no instante `s`: pronta para desfoque.inserir. No "duplo", vale a metade em que está o meio
    da caixa. O que cai no fundo desfocado fica de fora; None = nada dela está na imagem, ou falta o enquadramento."""
    x, y, w, h = (tempo._f(area.get(k)) for k in "xywh")
    if None in (x, y, w, h) or w <= 0 or h <= 0:
        return None
    meio = y + h / 2
    a = _para_a_origem(base_do_video or {}, float(s), x, y, info, formato, True, meio)
    b = _para_a_origem(base_do_video or {}, float(s), x + w, y + h, info, formato, True, meio)
    if a is None or b is None:
        return None
    (x0, y0), (x1, y1) = ((min(max(v, 0.0), 1.0) for v in p) for p in (a, b))
    if x1 - x0 < 0.004 or y1 - y0 < 0.004:
        return None
    return {"x": round(x0, 5), "y": round(y0, 5), "w": round(x1 - x0, 5), "h": round(y1 - y0, 5)}


def placa_no_ponto(base_do_video: dict, video: str, s: float, x: float, y: float, info: dict, formato: str,
                   copia: int = 0) -> dict | None:
    """A placa borrada em que a pessoa tocou. s = instante na origem; x, y = fração do quadro do PROJETO (já enquadrado).
    {"video","inicio","fim","x","y","w","h"} em fração do quadro de ORIGEM, da trilha inteira, pronto para placa.ignorar; None =
    não há placa ali. `copia` não muda a resposta: o pedaço repetido mostra a mesma imagem de origem."""
    ponto = _para_a_origem(base_do_video or {}, float(s), float(x), float(y), info, formato)
    if ponto is None:
        return None
    lista, melhor = [p for p in (base_do_video.get("placas") or []) if p.get("tipo") != "cobertura"], None
    for p in lista:
        if not p["inicio"] - 0.05 <= s <= p["fim"] + 0.05 or p.get("video") not in (None, video):
            continue
        q = _em_fracao(p)
        # o borrão passa um pouco da caixa; e no toque a mais perto do centro ganha
        dx, dy = (abs(ponto[0] - q["x"] - q["w"] / 2) / max(q["w"], 1e-6), abs(ponto[1] - q["y"] - q["h"] / 2) / max(q["h"], 1e-6))
        if dx <= 0.65 and dy <= 0.85 and (melhor is None or max(dx, dy) < melhor[0]):
            melhor = (max(dx, dy), p["trilha"])
    if melhor is None:
        return None
    t = _trilhas([p for p in lista if p["trilha"] == melhor[1]])[melhor[1]]
    return {"video": video, "inicio": round(t["inicio"], 3), "fim": round(t["fim"], 3), **{k: round(t[k], 5) for k in "xywh"}}


# ------------------------------------------------------------------ borrão à mão que anda com o alvo
def seguir_area(caminho, video: str, s: float, area: dict, de: float, ate: float, cfg: dict | None = None, cancelar=None) -> dict:
    """Segue o que está na caixa `area` (fração da FILMAGEM) no instante `s`, para trás e para a frente, dentro de [de, ate].
    {"trilha": [[s, x, y, w, h]], "inicio", "fim", "perdeu", "perdeu_em": [s], "saiu_em": [s], "paradas": [{"s", "motivo"}]}. Entre
    dois pontos vale a caixa que cobre os dois. `perdeu` = não dá mais para garantir que é ele: para antes de borrar outra coisa.
    `saiu_em` = saiu da imagem e não voltou em SEGUIR_FORA s. `paradas` = todo lugar em que o borrão acaba e o vídeo pedido continua,
    para a pessoa ser avisada: "perdeu", "saiu", "troca" (de câmera) ou "limite" (SEGUIR_ALEM s de cada lado). Trilha vazia = não dá para seguir
    (área lisa ou pequena demais): caixa parada por uns 3 s."""
    from .. import placas   # noqa: PLC0415
    with _tarefa(caminho, cancelar) as tar:
        inf = tar.abrir()
        dur = float(inf.duracao or ate)
        imagem = _tempos_da_imagem(caminho)[1]
        dur = min(dur, imagem) if imagem > 0 else dur           # o som pode passar do fim da imagem
        s = min(max(float(s), 0.0), dur)
        a, b = max(0.0, min(float(de), s), s - SEGUIR_ALEM), min(dur, max(float(ate), s), s + SEGUIR_ALEM)
        x, y = (min(max(float(area[k]), 0.0), 1.0) for k in "xy")
        w, h = min(float(area["w"]), 1.0 - x), min(float(area["h"]), 1.0 - y)
        parada = {"trilha": [], "inicio": round(s, 3), "fim": round(min(max(s + 0.1, min(s + 3.0, b)), max(dur, s + 0.1)), 3),
                  "perdeu": True, "perdeu_em": [round(s, 3)], "saiu_em": [], "paradas": [{"s": round(s, 3), "motivo": "perdeu"}]}
        if w <= 0 or h <= 0:
            return parada
        ler = _LeituraDoAlvo(tar, caminho, inf, w, h)
        quadros, _ = ler(max(s - 1.0 / ler.fps, 0.0), min(s + 1.5, max(b, s + 2.0 / ler.fps)))
        if not quadros:
            return parada
        t0, img = min(quadros, key=lambda q: abs(q[0] - s))
        caixa = (x * ler.w, y * ler.h, w * ler.w, h * ler.h)
        if min(caixa[2:]) < 5 or max(caixa[2:]) < 12 or placas.Alvo(img, caixa).liso:
            return parada
        ini, p_tras, m_tras = _seguir_lado(tar, ler, placas.Alvo(img, caixa), t0, a, -1)
        fim, p_frente, m_frente = _seguir_lado(tar, ler, placas.Alvo(img, caixa), t0, b, 1)
        meio = _com_folga((caixa[0], caixa[1], caixa[0] + caixa[2], caixa[1] + caixa[3]), ler.w, ler.h)
        pontos = _enxugar_trilha([*p_tras[::-1], (t0, *meio), *p_frente])
        ini, fim = max(min(ini, s), 0.0), min(max(fim, s), dur)
        if fim - ini < 0.1:
            fim = min(ini + 0.1, max(dur, ini + 0.1))
        pedido = max(0.0, min(float(de), s)), min(dur, max(float(ate), s))
        paradas = [{"s": round(t, 3), "motivo": m} for t, m, falta in ((ini, m_tras, ini - pedido[0]), (fim, m_frente, pedido[1] - fim))
                   if m == "perdeu" or falta > 0.1]
        return {"trilha": [[round(p[0], 3), *(round(v, 5) for v in (p[1], p[2], p[3] - p[1], p[4] - p[2]))] for p in pontos],
                "inicio": round(ini, 3), "fim": round(fim, 3), "perdeu": "perdeu" in (m_tras, m_frente),
                "perdeu_em": [round(t, 3) for t, m in ((ini, m_tras), (fim, m_frente)) if m == "perdeu"],
                "saiu_em": [p["s"] for p in paradas if p["motivo"] == "saiu"], "paradas": paradas}


class _LeituraDoAlvo:
    """Os quadros de um pedaço curto, com a hora de cada um no vídeo, e as trocas de câmera dele."""

    def __init__(self, tar, caminho, inf, w: float, h: float):
        self.tar, self.caminho, self.inf = tar, str(caminho), inf
        self.fps = min(float(inf.fps or 30.0), 30.0)
        maior = max(inf.largura, inf.altura)
        alvo = math.sqrt(w * inf.largura * h * inf.altura) * SEGUIR_LADO[1] / maior
        k = min(1.0, SEGUIR_LADO[alvo < SEGUIR_PEQUENO] / maior)
        self.w, self.h = (max(int(v * k) // 2 * 2, 16) for v in (inf.largura, inf.altura))
        self.bloco = 2.0 if self.w * self.h > 600_000 else 3.0          # s por leitura (até 170 MB de quadros)

    def __call__(self, x0: float, x1: float) -> tuple:
        from .. import midia, rostos   # noqa: PLC0415
        pre = midia.filtro_sdr(self.inf)
        for tentativa in (0, 1):
            self.tar.curtas.clear()
            trocas: list | None = []
            qs = [(x0 + t, q) for t, q in rostos._quadros(self.caminho, x0, x1 - x0, self.fps, self.w, self.h, pre, trocas)]
            if not qs:                    # FFmpeg sem o medidor de troca de câmera
                trocas = []
                qs = [(x0 + t, q) for t, q in rostos._quadros(self.caminho, x0, x1 - x0, self.fps, self.w, self.h, pre)]
            if qs and not self.tar.curtas:
                break
            self.tar.sem_gpu = True
        return qs, sorted(x0 + t for t in trocas if t > 0.25 / self.fps)


def _com_folga(c: tuple, W: int, H: int, folga: float = 0.0) -> tuple:
    """(x0, y0, x1, y1) em px -> a caixa a borrar, em fração, aparada no quadro."""
    folga += SEGUIR_FOLGA
    mx, my = max(folga * (c[2] - c[0]), 2.0), max(folga * (c[3] - c[1]), 2.0)
    return (min(max((c[0] - mx) / W, 0.0), 1.0), min(max((c[1] - my) / H, 0.0), 1.0),
            min(max((c[2] + mx) / W, 0.0), 1.0), min(max((c[3] + my) / H, 0.0), 1.0))


def _seguir_lado(tar, ler, alvo, t0: float, limite: float, lado: int) -> tuple:
    """(até onde foi, [(t, x0, y0, x1, y1)] em ordem de distância de t0, por que parou) para trás (-1) ou para a frente (1)."""
    from .. import placas   # noqa: PLC0415
    um = 1.0 / ler.fps
    pontos, t, espera, junto = [], t0, 0, []
    guarda, na_borda, n, visto = alvo.guardar(), False, 0, t0
    fim = None                                       # por que parou: "limite" | "troca" | "saiu" | "perdeu"

    def ponto(q):
        return q, *_com_folga(alvo.caixa(), ler.w, ler.h)
    while fim is None:
        bloco = ler.bloco if n else 1.5
        x0, x1 = (t, min(t + bloco, limite)) if lado > 0 else (max(t - bloco, limite), t + 0.5 * um)
        if (x1 - x0 if lado > 0 else t - x0) < 0.9 * um:
            fim = "limite"
            break
        qs, trocas = ler(x0, x1 + (0.5 * um if lado > 0 else 0.0))
        qs = [q for q in qs[::lado] if (q[0] - t) * lado > 0.5 * um]
        if not qs:                                    # o arquivo acaba antes do que diz
            fim = "limite" if abs(limite - t) < 0.5 else "perdeu"
            break
        for q, img in qs:
            tar.conferir()
            de, t, n = t, q, n + 1
            corte = next((c for c in trocas if min(de, q) + 0.25 * um < c <= max(de, q) + 0.25 * um), None)
            if not espera:
                antes = alvo.guardar()
                ok = alvo.passo(img, n % 3 == 0)
                if corte is not None and not (ok and alvo._mesmo(alvo.nota, alvo.celulas)):
                    fim, t = "troca", max(corte, t0) if lado > 0 else min(corte, t0)
                    break
                if ok:
                    pontos.append(ponto(q))
                    if alvo.det is None or not alvo.visto_rosto:
                        visto = q
                    elif abs(q - visto) > SEGUIR_SEM_ROSTO:
                        fim = "perdeu"                # o rosto virou de costas, ou já não é ele
                        pontos = [p for p in pontos if abs(p[0] - visto) <= 0.3 or (visto - p[0]) * lado > 0]
                        break
                    continue
                guarda, espera, junto = antes, 0, []
                c = alvo._cantos(antes[0]) + antes[1] * 4
                na_borda = alvo.visivel < 0.97 or c.min() < 2 or c[:, 0].max() > ler.w - 3 or c[:, 1].max() > ler.h - 3
                alvo.repor(guarda)
            elif corte is not None:
                fim = "troca" if na_borda else "perdeu"
                break
            espera += 1
            if junto:                                 # parece ter voltado: confirma por alguns quadros
                if alvo.confirmar(img):
                    junto.append(ponto(q))
                    if len(junto) >= placas.ALVO_CONFIRMA and na_borda and espera > 0.4 * ler.fps:
                        volta = _entrada(junto, um)
                        saida = [p for p in _saida(alvo, guarda, pontos[-1][0] if pontos else t0, lado, um, limite, ler)[0]
                                 if (volta[0][0] - p[0]) * lado > 0]
                        pontos += saida               # fora da imagem, a caixa fica na beirada por onde saiu, até ele voltar
                        if pontos:
                            pontos.append((volta[0][0] - lado * 0.001, *pontos[-1][1:]))
                        pontos += volta
                        espera, junto, visto = 0, [], q
                    elif len(junto) >= placas.ALVO_CONFIRMA:
                        x, y = pontos[-1] if pontos else (t0, *_com_folga(alvo._caixa_de(guarda[0]), ler.w, ler.h)), junto[0]
                        mx, my = 0.1 * (y[3] - y[1]), 0.1 * (y[4] - y[2])      # tapado, pode ter saído da linha reta
                        pontos.append(((x[0] + y[0]) / 2, max(min(x[1], y[1]) - mx, 0.0), max(min(x[2], y[2]) - my, 0.0),
                                       min(max(x[3], y[3]) + mx, 1.0), min(max(x[4], y[4]) + my, 1.0)))
                        pontos += junto
                        espera, junto, visto = 0, [], q
                else:
                    junto = []
                    alvo.repor(guarda)
            elif alvo.procurar(img, espera, na_borda):
                junto = [ponto(q)]
            if espera > (SEGUIR_FORA if na_borda else SEGUIR_ESPERA) * ler.fps and not junto:
                fim = "saiu" if na_borda else "perdeu"
                break
    if espera and fim in ("limite", "troca"):
        fim = "saiu" if na_borda else "perdeu"
    if fim == "saiu":                                 # termina de sair, no passo em que ia
        saida, visivel = _saida(alvo, guarda, pontos[-1][0] if pontos else t0, lado, um, limite, ler)
        if visivel < 0.3:
            pontos += saida
        else:                                         # estava na beirada, mas não ia sair: pode estar lá ainda
            fim = "perdeu"
    if fim in ("saiu", "perdeu"):
        t = (pontos[-1][0] if pontos else t0) + lado * 0.5 * um
    elif fim == "limite":
        t = limite                                    # o vídeo pode ter mais quadros por segundo do que os que foram lidos
    return min(max(t, min(t0, limite)), max(t0, limite)), pontos, fim


def _saida(alvo, guarda: tuple, q: float, lado: int, um: float, limite: float, ler) -> tuple:
    """([(t, caixa)] do alvo terminando de sair da imagem no passo em que ia, quanto dele ainda ficou à vista)."""
    A, v, junto, t0 = guarda[0].copy(), guarda[1], [], q
    while alvo._visivel(A) >= 0.03 and len(junto) < ler.fps / 2 and abs(q - t0) < abs(limite - t0):
        A[:, 2] += v
        q += lado * um
        junto.append((q, *_com_folga(alvo._caixa_de(A), ler.w, ler.h)))
    return [p for p in junto if p[3] > p[1] and p[4] > p[2]], alvo._visivel(A)


def _entrada(junto: list, um: float) -> list:
    """`junto` (os primeiros quadros em que foi reconhecido de volta, já inteiro) com os de antes, em que ele ainda entrava: no
    passo em que vinha, com folga, até a beirada (no máximo 0,8 s)."""
    p, u, n = junto[0], junto[-1], len(junto) - 1
    v = [(b - a) / n for a, b in zip(p[1:], u[1:])]
    dt, w, h, antes = (u[0] - p[0]) / n, p[3] - p[1], p[4] - p[2], []
    for k in range(1, int(0.8 / um) + 1):
        f = min(0.05 + 0.02 * k, 0.4)
        c = (max(p[1] - k * v[0] - f * w, 0.0), max(p[2] - k * v[1] - f * h, 0.0), min(p[3] - k * v[2] + f * w, 1.0),
             min(p[4] - k * v[3] + f * h, 1.0))
        if c[2] - c[0] < 1e-3 or c[3] - c[1] < 1e-3:
            break
        antes.append((p[0] - k * dt, *c))
    return antes[::-1] + junto


def _enxugar_trilha(pontos: list) -> list:
    """Menos pontos, sem perder cobertura: a caixa que cobre dois pontos seguidos cobre todos os que saíram do meio, e não
    fica muito maior que o alvo."""
    def uniao(p, q):
        return min(p[1], q[1]), min(p[2], q[2]), max(p[3], q[3]), max(p[4], q[4])

    def area(c):
        return (c[2] - c[0]) * (c[3] - c[1])
    out, i = pontos[:1], 0
    while i < len(pontos) - 1:
        j, maior = i + 1, area(pontos[i][1:])
        for k in range(i + 2, len(pontos)):
            maior = max(maior, area(pontos[k - 1][1:]))
            u = uniao(pontos[i], pontos[k])
            if pontos[k][0] - pontos[i][0] > 0.5 or area(u) > SEGUIR_INCHA * max(maior, area(pontos[k][1:])):
                break
            if all(p[1] >= u[0] - 1e-6 and p[2] >= u[1] - 1e-6 and p[3] <= u[2] + 1e-6 and p[4] <= u[3] + 1e-6 for p in pontos[i + 1:k]):
                j = k
        out.append(pontos[j])
        i = j
    return out


def caixas_do_desfoque(d: dict, a: float, b: float) -> list:
    """[(de, até, (x, y, w, h))] do desfoque já normalizado (editor_render.normalizar_desfoques) dentro de [a, b], em fração e
    tempo da filmagem, emendados. Entre dois pontos da trilha, a caixa que cobre os dois; antes do primeiro e depois do
    último, a da ponta. É a conta única do vídeo final, da janela e do desenho da prévia."""
    a = max(a, d["inicio"]) if d["inicio"] is not None else a
    b = min(b, d["fim"]) if d["fim"] is not None else b
    if b <= a:
        return []
    tr = d.get("trilha") or [(a, d["x"], d["y"], d["w"], d["h"])]
    pcs = [(a, tr[0][0], tr[0][1:])]
    for p, q in zip(tr, tr[1:]):
        x0, y0 = min(p[1], q[1]), min(p[2], q[2])
        pcs.append((p[0], q[0], (x0, y0, max(p[1] + p[3], q[1] + q[3]) - x0, max(p[2] + p[4], q[2] + q[4]) - y0)))
    pcs.append((tr[-1][0], b, tr[-1][1:]))
    return [(max(x, a), min(y, b), c) for x, y, c in pcs if min(y, b) > max(x, a)]


def _do_quadro_de_origem(base_do_video: dict, a: float, b: float, info: dict, formato: str) -> list:
    """A ida (origem -> quadro do projeto), inverso de _para_a_origem: [(de, até, [janela])] de [a, b]. A janela
    {"faixa": (y0, y1) do quadro, "x": f(instantes), "y", "w", "h"} mostra naquela faixa o pedaço x, y, w, h da filmagem (em
    fração; `x` anda com o rosto). Duas janelas = "duplo". Sem janela = enquadramento não gravado ali.
    As medidas saem do próprio _para_a_origem: um layout novo só precisa entrar lá e dizer aqui, em `pontos`, onde ele começa e
    acaba (e ficar fora do `if` do recorte que anda)."""
    import numpy as np   # noqa: PLC0415
    enq = base_do_video.get("enquadramento") or {}
    fixo = not enq.get("a_mao") and _sem_rosto(formato, str(enq.get("modo") or "auto"), int(info["w"]), int(info["h"]))
    decisoes = [] if fixo else enq.get("decisoes") or []          # com parte à mão, quem chama passa com_a_mao(corte, video)
    pontos = {a, b} | {t for d in decisoes for t in (d["de"], d["ate"], *(v for f in d.get("abertos") or [] for v in f)) if a < t < b}
    out = []
    for x, y in zip(sorted(pontos), sorted(pontos)[1:]):
        meio, janelas = (x + y) / 2, []
        d = next((p for p in decisoes if p["de"] <= meio < p["ate"]), None)
        so_este = dict(base_do_video, enquadramento=dict(enq, decisoes=[d])) if d else base_do_video
        for metade in (0.25, 0.75):
            p, q = (_para_a_origem(so_este, meio, v, v, info, formato, True, metade) for v in (0.0, 1.0))
            if p is None or q is None:
                break
            janelas.append({"faixa": (0.0, 1.0), "x0": p[0], "y": p[1], "w": q[0] - p[0], "h": q[1] - p[1]})
        if janelas and janelas[0] == janelas[-1]:
            janelas = janelas[:1]
        else:
            for j, fx in zip(janelas, ((0.0, 0.5), (0.5, 1.0))):
                j["faixa"] = fx
        anda = d and d["layout"] in ("rosto", "duplo") and not any(f[0] <= meio < f[1] for f in d.get("abertos") or [])
        for j, lado in zip(janelas, ("esq", "dir") if len(janelas) == 2 else ("meio",)):
            if anda:
                pts, w = d["centros"][lado], j["w"]
                j["x"] = lambda ts, pts=pts, w=w: np.clip(np.interp(ts, [k[0] for k in pts], [k[1] for k in pts]) - w / 2, 0.0, 1.0 - w)
                j["muda"] = [k[0] for k, z in zip(pts, pts[1:]) if k[1] != z[1]], [z[0] for k, z in zip(pts, pts[1:]) if k[1] != z[1]]
            else:
                j["x"] = lambda ts, x0=j["x0"]: np.full(len(ts), x0)
        out.append((x, y, janelas))
    return out


def quadros_do_desfoque(base_do_video: dict, desfoque: dict, info: dict, formato: str) -> list:
    """[[s, x, y, w, h]] do borrão no quadro do PROJETO (fração, aparado), para a tela desenhar em linha reta entre os pontos (erro
    de até 1%): a caixa que o vídeo pronto borra. w = h = 0: não aparece naquele instante. No "duplo", se está nas duas metades, a
    maior. s = instante da filmagem. [] = desfoque desligado ou inválido, ou enquadramento ainda não gravado."""
    import numpy as np   # noqa: PLC0415
    from .. import editor_render as E   # noqa: PLC0415
    ds = E.normalizar_desfoques([desfoque])
    if not ds:
        return []
    out, achou = [], False
    caixas = caixas_do_desfoque(ds[0], 0.0, float(info["dur"]))
    if not caixas:
        return []
    for de, ate, janelas in _do_quadro_de_origem(base_do_video or {}, caixas[0][0], caixas[-1][1], info, formato):
        achou = achou or bool(janelas)
        for x, y, (cx, cy, cw, ch) in caixas:
            x, y = max(x, de), min(y, ate)
            if y - x < 1e-6:
                continue
            fim = max(y - 0.001, (x + y) / 2)          # o degrau de um pedaço para o outro cabe em 1 ms
            ts = {x, fim}
            for j in janelas:
                for m0, m1 in zip(*j.get("muda", ((), ()))):         # o recorte anda: um ponto por quadro, e depois enxuga
                    m0, m1 = max(m0, x), min(m1, fim)
                    if m1 > m0:
                        ts.update(np.linspace(m0, m1, max(int((m1 - m0) * FPS) + 1, 2)).tolist())
            ts = np.array(sorted(ts))
            q = _maior_janela(janelas, ts, cx, cy, cw, ch)
            borda = np.flatnonzero((q[1:, 2] > 0) != (q[:-1, 2] > 0))
            if len(borda):                 # em que instante, entre dois quadros, ele aparece ou some
                ts = np.unique(np.concatenate([ts, *(np.linspace(ts[k], ts[k + 1], 9) for k in borda)]))
                q = _maior_janela(janelas, ts, cx, cy, cw, ch)
            pts: list = []
            for t, v in zip(ts.tolist(), q.tolist()):
                if pts and (v[2] > 0) != (pts[-1][3] > 0) and t - pts[-1][0] > 0.003:      # aparece ou some de uma vez, sem crescer do canto
                    pts.append([t - 0.001 if v[2] > 0 else pts[-1][0] + 0.001, 0.0, 0.0, 0.0, 0.0])
                pts.append([t, *v])
            out += _enxugar_quadros(pts)
    return [[round(p[0], 3), *(round(v, 4) for v in p[1:])] for p in _sem_repetir(out)] if achou else []


def _maior_janela(janelas: list, ts, cx: float, cy: float, cw: float, ch: float):
    """[x, y, w, h] da caixa da filmagem no quadro do projeto em cada instante: zeros onde não aparece."""
    import numpy as np   # noqa: PLC0415
    melhor = np.zeros((len(ts), 4))
    for j in janelas:
        (f0, f1), x0 = j["faixa"], j["x"](ts)
        q = np.stack([np.clip((cx - x0) / j["w"], 0, 1), np.full(len(ts), min(max((cy - j["y"]) / j["h"], f0), f1)),
                      np.clip((cx + cw - x0) / j["w"], 0, 1), np.full(len(ts), min(max((cy + ch - j["y"]) / j["h"], f0), f1))], 1)
        q[:, 2:] -= q[:, :2]
        q[(q[:, 2] < 1e-4) | (q[:, 3] < 1e-4)] = 0.0
        maior = q[:, 2] * q[:, 3] > 1.02 * melhor[:, 2] * melhor[:, 3]         # empate: a de cima, sem piscar
        melhor[maior] = q[maior]
    return melhor


def _enxugar_quadros(pts: list, erro: float = 0.004) -> list:
    """Tira os pontos que a linha reta entre os vizinhos já dá (até `erro`); aparecer e sumir ficam. Uma passada: guarda, para
    cada medida, as inclinações que ainda servem a todos os pontos pulados."""
    out, i = pts[:1], 0
    while i < len(pts) - 1:
        p, j = pts[i], i + 1
        baixo, cima = [-math.inf] * 4, [math.inf] * 4
        for k in range(i + 1, len(pts)):
            q = pts[k]
            if (q[3] > 0) != (p[3] > 0):
                break
            d = max(q[0] - p[0], 1e-9)
            inc = [(q[c] - p[c]) / d for c in (1, 2, 3, 4)]
            if all(lo <= v <= hi for lo, v, hi in zip(baixo, inc, cima)):
                j = k
            folga = erro / d
            baixo = [max(lo, v - folga) for lo, v in zip(baixo, inc)]
            cima = [min(hi, v + folga) for hi, v in zip(cima, inc)]
            if any(lo > hi for lo, hi in zip(baixo, cima)):
                break
        out.append(pts[j])
        i = j
    return out


def _sem_repetir(pts: list) -> list:
    return [p for k, p in enumerate(pts) if k in (0, len(pts) - 1) or not pts[k - 1][1:] == p[1:] == pts[k + 1][1:]]


def _troca_de_plano(base: dict, a: float) -> bool:
    e = base.get("enquadramento")
    return any(abs(float(p.get("de", -1)) - a) < 0.05 for p in (e.get("decisoes") if isinstance(e, dict) else None) or [])


# ------------------------------------------------------------------ o vídeo inteiro
def assinatura(video: str, de: float, ate: float, corte: dict, cfg: dict) -> str:
    """Muda só quando a imagem do pedaço [de, ate] precisa ser refeita: formato, enquadramento e placas DESTA janela (já sem
    as ignoradas) e a versão do gerador. Texto, legenda, corte, efeito e desfoque à mão não contam. Não abre o vídeo."""
    formato, modo, enq, partes, pl = corte.get("formato", "vertical"), modo_do_video(corte, video), {}, None, None
    q0, q1 = tempo.quadro(float(de), FPS), tempo.quadro(float(ate), FPS)
    try:
        enq = _enq(corte, video)
        inf = SimpleNamespace(largura=enq["w"], altura=enq["h"], duracao=max(enq["dur"], float(ate)))
        serve = _fixo(corte, video, enq["w"], enq["h"]) or planos_gravados(corte, video, None, float(de), float(ate), modo)
        partes = [_seg_resumido(x) for x in _segmentos(corte, cfg, None, video, inf, q0, q1, formato)] if serve else None
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        partes = None
    try:
        ar = areas_gravadas(dict(corte, _pedaco_base=True), video, None, q0 / FPS, q1 / FPS)
        pl = None if ar is None else [[round(a[k], 4) for k in ("t0", "t1", "x", "y", "w", "h")] for a in ar]
    except (KeyError, TypeError, ValueError, AttributeError):
        pl = None
    if not _borra_placas(corte, cfg):
        pl = "desligado"
    return _chave(VERSAO_IMAGEM, q0, q1, formato, modo, partes, pl, cfg.get("vistas_gopro") or None,
                  enq.get("tam") if isinstance(enq, dict) else None)


def _seg_resumido(s: dict) -> list:
    """O segmento sem o que é de fora dele (a trilha do recorte só no tempo do pedaço)."""
    p, out = s["plano"], [s["q0"], s["q1"], s["layout"], bool(s.get("manual"))]
    if p:
        g = {"plano": p, "amostras": [], "a": s["q0"] / FPS}
        lados = (None,) if s["layout"] == "rosto" else ("esq", "dir")
        out += [p.get("alt"), [[olhos(g, k), comandos_crop(g, k, "x", 10000, 0, (s["q1"] - s["q0"]) / FPS)] for k in lados]]
    elif (s["vista"] or {}).get("livre"):
        out.append(s["vista"])
    return out


def assinatura_som(video: str, corte: dict, cfg: dict) -> str:
    """Muda só quando o som do vídeo precisa ser refeito: faixas de bipe, limpeza da voz e versão do gerador. A fala vem de
    corte["falas"][video] (a mesma que fazer_som usa); sem ela, contam só os bipes já marcados em corte["ocultar"]."""
    palavras = _palavras(corte, video, None)
    faixas = _unir_exato(faixas_do_som(corte, video, palavras or [], cfg, 1e9))
    return _chave("som", VERSAO_SOM, faixas, str(cfg.get("ocultar_som", "bipe")).lower() != "silencio",
                  bool(cfg.get("limpar_audio", True)), palavras is None, bool(cfg.get("bipe_palavrao")))


def pedaco_valido(caminho, video: str, de: float, ate: float, corte: dict, cfg: dict, arquivo, antes: dict | None = None) -> bool:
    """O arquivo da base ainda é o que fazer_pedaco faria agora? Lê a chave gravada dentro dele: pedaço feito antes de a
    pessoa ligar o desfoque de placas (ou de outro vídeo, ou de outro enquadramento) não serve.
    antes: a base[video] com que ele foi feito; serve também se foi feito mesmo com ela e a de agora é quase igual."""
    q0, q1 = quadros_do_pedaco(float(de), float(ate), float(_info(caminho).duracao))
    if antes and assinatura(video, de, ate, corte, cfg) != assinatura(video, de, ate, _com_base(corte, video, antes), cfg):
        agora = (corte.get("base") or {}).get(video)
        if pedaco_valido(caminho, video, de, ate, corte, cfg, arquivo):
            return True
        if not quase_igual(video, de, ate, antes, agora, cfg):
            return False
        corte = _com_base(corte, video, antes)
    assina = assinatura(video, de, ate, corte, cfg)
    try:
        return any(_ja_pronto(Path(arquivo), _chave(_id_arquivo(caminho), c, q0, q1, assina)) for c in (True, False))
    except (OSError, RuntimeError, ValueError):
        return False


def _com_base(corte: dict, video: str, base_do_video) -> dict:
    return dict(corte, base={**(corte.get("base") or {}), video: base_do_video})


CENTRO_FOLGA, CENTRO_PARTE = 0.01, 0.95        # quanto o recorte pode andar sem ninguém notar, e em que parte do pedaço


def quase_igual(video: str, de: float, ate: float, antes: dict, agora: dict, cfg: dict) -> bool:
    """Trocar a base[video] `antes` pela `agora` muda pouco a imagem de [de, ate]? O layout, a altura do recorte, a vista e
    as placas têm de ser os mesmos; o lugar do recorte pode andar até 1% da filmagem em 95% dos quadros. Na dúvida, False."""
    q0, q1 = tempo.quadro(float(de), FPS), tempo.quadro(float(ate), FPS)
    try:
        lados = []
        for b in (antes, agora):
            e = b["enquadramento"]
            c = {"formato": e["formato"], "base": {video: b}, "_pedaco_base": True}
            inf = SimpleNamespace(largura=e["w"], altura=e["h"], duracao=max(e["dur"], float(ate)))
            if _sem_rosto(e["formato"], e["modo"], e["w"], e["h"]) is None and planos_gravados(
                    c, video, None, float(de), float(ate), e["modo"]) is None:
                return False
            pl = None
            if _borra_placas({}, cfg):
                ar = areas_gravadas(c, video, None, q0 / FPS, q1 / FPS)
                if ar is None:
                    return False
                pl = sorted([round(a[k], 4) for k in ("t0", "t1", "x", "y", "w", "h")] for a in ar)
            lados.append(([e[k] for k in ("versao", "tam", "formato", "modo", "w", "h")], pl,
                          _por_quadro(_segmentos(c, cfg, None, video, inf, q0, q1, e["formato"]))))
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return False
    (ia, pa, (fa, ca)), (ib, pb, (fb, cb)) = lados
    if ia != ib or pa != pb or fa != fb or len(ca) != len(cb):
        return False
    longe = sum(any(abs(x - y) > CENTRO_FOLGA for x, y in zip(a, b)) for a, b in zip(ca, cb))
    return longe <= (1 - CENTRO_PARTE) * len(ca)


def _por_quadro(segs: list) -> tuple:
    """([o que não pode mudar em cada quadro], [os lugares do recorte em cada quadro: x, e a altura dos olhos])."""
    fixos, lugares = [], []
    for s in segs:
        n, p, lay = s["q1"] - s["q0"], s["plano"], s["layout"]
        fixos += [[lay, bool(s.get("manual")), s["vista"], p.get("alt") if p else None]] * n
        if not p:
            lugares += [()] * n
            continue
        g, ts = {"plano": p, "a": s["q0"] / FPS}, [k / FPS for k in range(n)]
        lados = (None,) if lay == "rosto" else ("esq", "dir")
        ys = [olhos(g, k) for k in lados] if lay == "rosto" else []       # no duplo cada metade usa a altura toda
        fixos[-n:] = [f + [[y is None for y in ys]] for f in fixos[-n:]]
        lugares += list(zip(*[centros(g, k, ts) for k in lados], *[[y or 0.0] * n for y in ys]))
    return fixos, lugares


def _chave_som(caminho, corte: dict, video: str, palavras, cfg: dict, dur: float) -> tuple:
    faixas = _unir_exato(faixas_do_som(corte, video, palavras or [], cfg, dur))
    bipe = str(cfg.get("ocultar_som", "bipe")).lower() != "silencio"
    return faixas, bipe, _chave("som", VERSAO_SOM, _id_arquivo(caminho), faixas, bipe, bool(cfg.get("limpar_audio", True)))


def som_valido(caminho, video: str, corte: dict, cfg: dict, arquivo, falas: dict | None = None) -> bool:
    """O .m4a ainda tem os bipes certos (palavrão novo na fala, chave do canal ligada depois)?"""
    try:
        dur = tempo.quadro(float(_info(caminho).duracao), FPS) / FPS
        return _ja_pronto(Path(arquivo), _chave_som(caminho, corte, video, _palavras(corte, video, falas), cfg, dur)[2])
    except (OSError, RuntimeError, ValueError):
        return False


def base_completa(corte: dict, caminho, video: str, cfg: dict, dur: float, de: float = 0.0) -> bool:
    """corte["base"] já tem tudo o que a imagem deste vídeo precisa, de `de` até `dur`?"""
    inf, modo = _info(caminho), modo_do_video(corte, video)
    try:
        tem_placas = not _borra_placas(corte, cfg) or areas_gravadas(corte, video, caminho, de, dur) is not None
    except (KeyError, TypeError, ValueError, AttributeError):
        tem_placas = False
    return tem_placas and (_fixo(corte, video, inf.largura, inf.altura) is not None
                           or bool(corte.get("base") or partes_a_mao(corte, video)) and planos_gravados(corte, video, caminho, de, dur, modo) is not None)


def analisar_video(caminho, video: str, corte: dict, cfg: dict, cancelar=None, progresso=None) -> dict:
    """{"enquadramento", "placas"} do vídeo inteiro, pedaço a pedaço (o que já foi analisado sai do cache)."""
    dur, formato, modo = float(_info(caminho).duracao), corte.get("formato", "vertical"), modo_para_olhar(corte, video)
    pcs, enq, pl = dividir(dur), [], []
    for k, (de, ate) in enumerate(pcs):
        enq.append(enquadrar(caminho, video, de, ate, formato, modo, cfg, cancelar))
        pl.append(achar_placas(caminho, video, de, ate, cfg, cancelar))
        if progresso:
            progresso((k + 1) / len(pcs))
    return {"enquadramento": juntar_enquadramento(enq), "placas": juntar_placas(pl)}


# ------------------------------------------------------------------ imagem
def fazer_pedaco(caminho, video: str, de: float, ate: float, corte: dict, cfg: dict, destino, cancelar=None, janela: bool = False) -> dict:
    """Imagem de [de, ate] em 540p, 30 quadros por segundo, sem som e sem legenda, um quadro-chave por segundo.
    {"arquivo", "quadros", "primeiro_quadro", "fps", "w", "h", "de", "ate", "assinatura", "reaproveitado", "original_lido_s",
    "base": a análise feita aqui, ou None}. Chamar de novo com o mesmo pedido e o arquivo no lugar não refaz nada.
    janela=True (destaq/janela.py): só este pedaço é analisado, e o desfoque à mão de
    corte["desfoques"] entra na imagem: esse arquivo não serve de base. Com desfoques=[] serve (é a 1ª volta do preparo)."""
    from .. import editor_render as E, midia   # noqa: PLC0415
    destino = Path(destino).resolve()
    with _tarefa(caminho, cancelar) as tar:
        inf = tar.abrir()
        dur, formato = float(inf.duracao), corte.get("formato", "vertical")
        nova = None
        if janela and not base_completa(corte, caminho, video, cfg, min(float(ate), dur), float(de)):
            x, y = max(0.0, float(de) - 0.5), min(float(ate) + 0.5, dur)
            nova = {"enquadramento": juntar_enquadramento([enquadrar(caminho, video, x, y, formato, modo_para_olhar(corte, video), cfg,
                                                                     tar.parou)]),
                    "placas": juntar_placas([achar_placas(caminho, video, x, y, cfg, tar.parou)])}
        elif not janela and not base_completa(corte, caminho, video, cfg, dur):
            nova = analisar_video(caminho, video, corte, cfg, tar.parou)
        if nova:
            corte = dict(corte, base={**(corte.get("base") or {}), video: nova})
        ow, oh = TAMANHO[formato]
        q0, q1 = quadros_do_pedaco(float(de), float(ate), dur)
        if q1 <= q0:
            raise ValueError("Pedaço vazio.")
        a, b = q0 / FPS, min(q1 / FPS, dur)
        copia = tar.copia(max(0.0, a - 0.2), b) if min(inf.largura, inf.altura) > 1088 or inf.hdr else None
        fonte = _info(copia[0]) if copia else inf
        # placa entra sempre; o desfoque à mão fica de fora: a tela desenha por cima, sem refazer a base
        areas = E.extras_trecho(dict(corte, _pedaco_base=True, desfoques=corte.get("desfoques") or [] if janela else []), cfg, video, str(caminho), inf, a, b, "auto", formato, False,
                                pasta=destino.parent)
        segs = _segmentos(corte, cfg, caminho, video, inf, q0, q1, formato)
        assina = assinatura(video, de, ate, corte, cfg)
        chave = _chave(_id_arquivo(caminho), bool(copia), q0, q1, assina)
        out = {"arquivo": str(destino), "quadros": q1 - q0, "primeiro_quadro": q0, "fps": FPS, "w": ow, "h": oh,
               "de": round(q0 / FPS, 6), "ate": round(q1 / FPS, 6), "chave": chave, "assinatura": assina, "reaproveitado": True, "base": nova}
        if not _ja_pronto(destino, chave):
            out["reaproveitado"] = False
            with _gravando(destino, tar) as parcial:
                trab = parcial.with_name(parcial.name + ".trab")        # comandos do recorte e máscaras das placas
                trab.mkdir(parents=True, exist_ok=True)
                try:
                    _montar_pedaco(tar, midia, caminho, copia, fonte, areas, segs, q0, q1, ow, oh, chave, trab, parcial)
                finally:
                    _apagar(trab)
        out["original_lido_s"] = round(tar.lido, 1)
        return out


def _segmentos(corte, cfg, caminho, video, inf, q0: int, q1: int, formato: str) -> list:
    """[{q0, q1, layout, plano, vista}] do pedaço, em quadros do vídeo inteiro."""
    from .. import editor_render as E   # noqa: PLC0415
    modo, dur = modo_do_video(corte, video), float(inf.duracao)
    layout = _fixo(dict(corte, formato=formato), video, inf.largura, inf.altura)
    if layout:
        return [{"q0": q0, "q1": q1, "layout": layout, "plano": None, "vista": None, "manual": modo == "cinema"}]
    enq, out = _enq(corte, video, caminho), []
    planos = [p for p in enq["decisoes"] if p["ate"] > p["de"]]
    pontos = [0] + [tempo.quadro(p["de"], FPS) for p in planos[1:]] + [tempo.quadro(dur, FPS)]
    for p, x, y in zip(planos, pontos, pontos[1:]):
        abertos = p.get("abertos") or []
        cortes = sorted({x, y} | {q for f in abertos for q in (tempo.quadro(v, FPS) for v in f) if x < q < y})
        for c0, c1 in zip(cortes, cortes[1:]):
            s0, s1 = max(c0, q0), min(c1, q1)
            if s1 <= s0:
                continue
            if p.get("vista") or p.get("manual") or p["layout"] == "vertical":       # à mão, ou o vídeo em pé em volta
                out.append({"q0": s0, "q1": s1, "layout": p["layout"], "plano": None, "vista": p.get("vista"), "manual": bool(p.get("manual"))})
                continue
            aberto = p["layout"] == "cinema" or any(f[0] <= (c0 + c1) / 2 / FPS < f[1] for f in abertos)
            vista = E.vista_para(cfg, str(caminho), inf, *(p.get("inteiro") or (p["de"], p["ate"]))) if aberto and formato == "vertical" and modo != "cinema" else None
            out.append({"q0": s0, "q1": s1, "layout": "cinema" if aberto else p["layout"], "plano": None if aberto else p,
                        "vista": vista})
    return out


def _montar_pedaco(tar, midia, caminho, copia, fonte, areas, segs, q0, q1, ow, oh, chave, trab, parcial) -> None:
    from .. import editor_render as E, renderizar as R   # noqa: PLC0415
    n = q1 - q0
    arq, a0 = (str(copia[0]), copia[1]) if copia else (str(caminho), 0.0)
    # começa a ler num segundo cheio: em vídeo de 60 fps metade dos quadros cai no meio exato do quadro de 30, e qualquer
    # arredondamento do instante trocaria a imagem por outra 1/60 s depois
    ss = float(max(math.floor(q0 / FPS - 1.0 - a0), 0))
    borrar = E.filtro_borrar(dict(areas, inf=fonte, pasta_borrar=str(trab) if areas.get("pasta_borrar") else None,
                                  fps_saida=FPS), "0")
    filtros = [f"[0:v]{'' if copia else midia.filtro_sdr(fonte)}setpts=PTS+{a0 + ss:.3f}/TB,"
               f"fps={FPS}:start_time={q0 / FPS:.6f},tpad=stop=-1:stop_mode=clone,trim=end_frame={n},"
               f"setpts=N/({FPS}*TB){borrar}[limpo]",
               "[limpo]" + (f"split={len(segs)}" if len(segs) > 1 else "null") + "".join(f"[e{j}]" for j in range(len(segs)))]
    for j, s in enumerate(segs):
        filtros.append(f"[e{j}]trim=start_frame={s['q0'] - q0}:end_frame={s['q1'] - q0},setpts=PTS-STARTPTS[s{j}]")
        cmds, ys, alt = ["", ""], [0, 0], None
        if s["plano"]:
            p, lay = s["plano"], s["layout"]
            alt = p.get("alt") if lay == "rosto" else None
            g = {"plano": p, "amostras": [], "a": s["q0"] / FPS}
            cw, _ = R._dims(lay, fonte, alt)
            for k, lado in enumerate((None,) if lay == "rosto" else ("esq", "dir")):
                cmds[k] = f"cmd_{'ab'[k]}{j}.txt"
                (trab / cmds[k]).write_text(comandos_crop(g, lado, f"crop@c{'ab'[k]}{j}", fonte.largura, cw,
                                                          (s["q1"] - s["q0"]) / FPS), encoding="utf-8")
                ys[k] = _y_recorte(R, g, lado, fonte, alt)
        amp = R.AMP_CINEMA_MANUAL if s.get("manual") else R.AMP_CINEMA_AUTO
        filtros.append(R._filtro_layout(j, s["layout"], fonte, ow, oh, cmds[0], cmds[1], ys[0], ys[1], amp, alt, s["vista"]))
        filtros.append(f"[lay{j}]setsar=1,format=yuv420p[p{j}]")
    filtros.append("".join(f"[p{j}]" for j in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=0[v]")
    (trab / "filtro.txt").write_text(";\n".join(filtros), encoding="utf-8")
    lidos = 0.0 if copia else n / FPS + 2.0
    tar.rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{n / FPS + 3.0:.3f}"]
              + ([] if copia else midia.HWACCEL) + ["-i", str(Path(arq).resolve())] + midia.args_filtro_arquivo("filtro.txt")
              + ["-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-bf", "0", "-g", str(FPS),
                 "-keyint_min", str(FPS), "-sc_threshold", "0", "-pix_fmt", "yuv420p", *midia.TAGS_BT709, "-r", str(FPS),
                 "-video_track_timescale", "15360", "-map_metadata", "-1", "-metadata", f"comment={chave}",
                 "-movflags", "+faststart", "-f", "mp4", str(parcial)],
              timeout=300.0 + 60.0 * n / FPS, duracao=n / FPS, cwd=str(trab), original_s=lidos)


# ------------------------------------------------------------------ som
def faixas_do_som(corte: dict, video: str, palavras: list, cfg: dict, dur: float) -> list:
    """[(ini, fim)] sem a voz no vídeo inteiro: as mesmas faixas que o render cala e bipa (palavrão do canal, dado pessoal
    marcado), inclusive nos pedaços cortados, que a pessoa pode devolver."""
    from .. import editor_render as E, pausas, renderizar as R   # noqa: PLC0415
    c = dict(corte, manter_tudo=True, _plano_versao=2, trechos=[{"video": video, "inicio": 0.0, "fim": dur}])
    E.garantir_palavroes(c, {video: {"palavras": palavras}}, cfg)
    out = []
    for oa, ob, motivo, v, acao in R._itens_ocultar(c):
        if v not in (None, video) or acao != "bipar":
            continue
        if motivo == "palavrao":
            dentro = [w for w in palavras if oa <= (float(w[0]) + pausas._fim_real(w)) / 2 <= ob]
            fx = (min(float(w[0]) for w in dentro), max(pausas._fim_real(w) for w in dentro)) if dentro else (oa, ob)
        else:
            dentro = [w for w in palavras if w[0] < ob and pausas._fim_real(w) > oa]
            fx = (min([oa] + [float(w[0]) - 0.04 for w in dentro]), max([ob] + [pausas._fim_real(w) + 0.04 for w in dentro]))
        x, y = max(fx[0], 0.0), min(fx[1], dur)
        if y > x:
            out.append((x, y))
    return sorted(out)


def _rampas(faixas: list) -> str:
    """Expressão do FFmpeg: 1 dentro das faixas, rampa de 10 ms nas pontas (a mesma do render). Em árvore: com centenas de
    bipes, cada amostra do som só calcula as faixas vizinhas."""
    if len(faixas) <= 3:
        return "+".join(f"clip((t-{a:.3f})/0.01,0,1)*clip(({b:.3f}-t)/0.01,0,1)" for a, b in faixas) or "0"
    m = len(faixas) // 2
    return f"if(lt(t,{(faixas[m - 1][1] + faixas[m][0]) / 2:.4f}),{_rampas(faixas[:m])},{_rampas(faixas[m:])})"


def _palavras(corte: dict, video: str, falas) -> list | None:
    f = falas if falas is not None else corte.get("falas")
    f = f.get(video) if isinstance(f, dict) else None
    return f.get("palavras") if isinstance(f, dict) else f


def _ouvido_ate(corte: dict, video: str, ate: float) -> bool:
    """A fala do vídeo já foi ouvida até ali? corte["ouvido"] = {video: s} dos que ainda estão sendo ouvidos."""
    o = tempo._f((corte.get("ouvido") if isinstance(corte.get("ouvido"), dict) else {}).get(video))
    return o is None or o >= ate - 0.05


def fazer_som(caminho, video: str, corte: dict, cfg: dict, destino, cancelar=None, falas: dict | None = None) -> dict:
    """Som do vídeo inteiro em .m4a: voz limpa, volume de publicação e bipe. `falas` = {video: [[ini, fim, palavra, prob]]}
    (ou corte["falas"]). Sem a fala não dá para achar palavrão: sai só com o que já estiver em corte["ocultar"], e
    "falta_fala" avisa que o som precisa ser refeito quando a transcrição chegar.
    {"arquivo", "segundos", "faixas", "bipe", "tem_som", "falta_fala", "chave", "reaproveitado"}"""
    from .. import midia   # noqa: PLC0415
    destino = Path(destino).resolve()
    with _tarefa(caminho, cancelar) as tar:
        inf = tar.abrir()
        dur = tempo.quadro(float(inf.duracao), FPS) / FPS
        palavras = _palavras(corte, video, falas)
        faixas, bipe, chave = _chave_som(caminho, corte, video, palavras, cfg, dur)
        limpar = bool(cfg.get("limpar_audio", True))
        out = {"arquivo": str(destino), "segundos": round(dur, 3), "faixas": [[round(x, 3), round(y, 3)] for x, y in faixas],
               "bipe": bipe, "tem_som": bool(inf.tem_audio), "chave": chave, "reaproveitado": True,
               "falta_fala": bool(inf.tem_audio) and (palavras is None or not _ouvido_ate(corte, video, dur))}
        if _ja_pronto(destino, chave):
            return out
        out["reaproveitado"] = False
        env = _rampas(faixas)
        if inf.tem_audio:
            mudo = f"aeval=exprs='val(0)*(1-min(1,{env}))|val(1)*(1-min(1,{env}))':c=same," if faixas else ""
            limpeza = "highpass=f=70,afftdn=nr=14:nf=-30," if limpar else ""
            f = (f"[0:a:0]{SOM_NO_RELOGIO if any(atrasos(caminho)) else ''}aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,{mudo}{limpeza}{LUFS},"
                 f"aresample=48000,asetpts=N/SR/TB[voz]")
            if faixas and bipe:
                f += (f";aevalsrc=exprs='0.1*sin(2*PI*1000*t)*({env})':s=48000:d={dur:.3f},"
                      "aformat=sample_fmts=fltp:channel_layouts=stereo[bipe];[voz][bipe]amix=inputs=2:normalize=0:"
                      "duration=first,alimiter=limit=0.75:level=disabled:latency=1,aresample=48000[mix]")
            f += f";{'[mix]' if faixas and bipe else '[voz]'}apad=whole_dur={dur:.6f},atrim=end={dur:.6f}[a]"
            entrada = ["-vn", "-i", str(Path(caminho).resolve())]
        else:
            f, entrada = "[0:a]anull[a]", ["-f", "lavfi", "-t", f"{dur:.6f}", "-i", "anullsrc=r=48000:cl=stereo"]
        with _gravando(destino, tar) as parcial:
            filtro = parcial.with_name(parcial.name + ".txt")
            filtro.write_text(f, encoding="utf-8")
            try:
                tar.rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + entrada
                          + midia.args_filtro_arquivo(filtro.name) + ["-map", "[a]", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
                          "-map_metadata", "-1", "-metadata", f"comment={chave}", "-movflags", "+faststart", "-f", "ipod", str(parcial)],
                          timeout=600.0 + 5.0 * dur, duracao=dur, cwd=str(filtro.parent))
            finally:
                _apagar(filtro)
        return out


def _unir_exato(faixas: list) -> list:
    out: list = []
    for x, y in faixas:
        if out and x <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], y))
        else:
            out.append((x, y))
    return out


# ------------------------------------------------------------------ miniaturas
def tira_de_miniaturas(caminho, destino, passo_s: float = 2.0, altura: int = 54, cancelar=None) -> dict:
    """Uma imagem só com as miniaturas em linhas, da esquerda para a direita: a de número k mostra o vídeo em k * passo_s e
    está na coluna k % colunas, linha k // colunas. Lê só os quadros-chave.
    {"url" (nome do arquivo), "passo_s", "w", "h", "n" (total), "colunas"}"""
    from .. import midia   # noqa: PLC0415
    destino = Path(destino).resolve()
    with _tarefa(caminho, cancelar) as tar:
        inf = tar.abrir()
        dur, h = float(inf.duracao), int(altura) // 2 * 2
        w = max(int(round(h * inf.largura / max(inf.altura, 1) / 2)) * 2, 2)
        passo = max(float(passo_s), 0.1)
        n = max(1, math.ceil(dur / passo - 1e-6))
        colunas = min(n, max(LARG_TIRA_MAX // w, 1))
        chave = _chave("tira", 2, _id_arquivo(caminho), passo, w, h, n, colunas)
        out = {"url": destino.name, "passo_s": passo, "w": w, "h": h, "n": n, "colunas": colunas}
        if _marca_da_tira(destino) == chave:
            return out
        with _gravando(destino, tar) as parcial:
            for so_chave in (True, False):
                tar.rodar(
                    [midia.FFMPEG, "-hide_banner", "-loglevel", "info", "-y"] + (["-skip_frame", "nokey"] if so_chave else [])
                    + midia.HWACCEL + ["-i", str(caminho), "-map", "0:v:0", "-an", "-sn", "-vf",
                                       f"scale={w}:{h}:flags=area,{midia.filtro_sdr(inf)}showinfo=checksum=0,"
                                       f"fps=1000/{round(passo * 1000)}:start_time=0,tpad=stop=-1:stop_mode=clone,trim=end_frame={n},"
                                       f"tile={colunas}x{math.ceil(n / colunas)}:nb_frames={n},format=yuvj420p", "-frames:v", "1", "-q:v", "4", "-f", "mjpeg", str(parcial)],
                    timeout=300.0 + 5.0 * dur, original_s=0.0 if so_chave else dur)
                # quadro-chave raro (menos de um por miniatura): as miniaturas sairiam repetidas; lê o vídeo todo
                if tar.instantes >= 0.6 * n or not so_chave:
                    break
            with open(parcial, "ab") as f:                 # depois do fim do JPEG: os leitores ignoram
                f.write(f"destaq:{chave}".encode())
        return out


def _marca_da_tira(destino: Path) -> str:
    try:
        with open(destino, "rb") as f:
            f.seek(-27, os.SEEK_END)
            fim = f.read().decode("ascii", "ignore")
        return fim[7:] if fim.startswith("destaq:") else ""
    except (OSError, ValueError):
        return ""
