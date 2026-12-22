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


class Travou(RuntimeError):
    """O processo ficou parado (sem avançar) tempo demais, ou passou do teto absoluto, e foi encerrado."""


class Lento(Travou):
    """1.6.3: o ffmpeg andava, mas devagar demais: no ritmo dos últimos minutos ele só terminaria depois do tempo
    máximo (o teto), então encerrar agora economiza horas. É uma trava para a memória de travas do render."""


AQUECIMENTO_LENTO = 300.0   # s: antes disso não se mede a velocidade (abrir 4K, pular até o trecho, etc.)
JANELA_CURTA = 60.0         # s: ritmo dos últimos 60 s (um começo lento que já voltou ao normal não é lentidão)
_VEL_EPS = 1e-4             # x do tempo real: piso da velocidade na projeção (evita dividir por zero)


def _agora() -> float:
    """Relógio do vigia (os testes trocam por um relógio falso)."""
    import time
    return time.monotonic()


class Vigia:
    """Vigia de travamento: encerra os processos se ninguém chamar batida() por `parado` segundos, ou se passar do
    teto absoluto. Para leituras/gravações em laço (desfoque, análise) e para o ffmpeg com -progress.
    velocidade_min (1.6.3) liga o detector de lentidão (o ffmpeg informa o tempo processado com progresso()):
    - com `duracao` e `teto`: depois de `aquecimento` s, projeta quando ele termina no ritmo atual,
      decorrido + (duracao - processado) / velocidade, e só encerra se a projeção passar do teto (ele ia ser
      encerrado mesmo, só que horas depois). A velocidade é a MELHOR entre a janela de `aquecimento` s e a dos
      últimos JANELA_CURTA s: um começo lento (antivírus, HD acordando, outro programa pesado) que já voltou ao
      normal não é encerrado; uma queda duradoura é, bem antes do teto;
    - sem duração (ou sem teto): só depois de 2 x aquecimento, e só se as duas janelas estiverem abaixo de
      velocidade_min."""

    def __init__(self, procs: list, parado: float = 120.0, teto: float | None = None, nome: str = "ffmpeg",
                 velocidade_min: float | None = None, aquecimento: float = AQUECIMENTO_LENTO, iniciar: bool = True,
                 duracao: float | None = None):
        import threading
        self.procs, self.parado, self.teto, self.nome = list(procs), parado, teto, nome
        self.velocidade_min, self.aquecimento = velocidade_min, max(float(aquecimento), 1.0)
        self.duracao = float(duracao) if duracao and float(duracao) > 0 else None
        self._t0 = self._ultima = _agora()
        self._amostras = [(self._t0, 0.0)]     # (relógio, tempo processado) para a média da janela
        self.processado = 0.0
        self.lento = False
        self.motivo = ""
        self.detalhe = ""                      # números da lentidão (só para o log/diagnóstico)
        self._fim = threading.Event()
        self._th = threading.Thread(target=self._rodar, daemon=True)
        if iniciar:
            self._th.start()

    def batida(self) -> None:
        self._ultima = _agora()

    def progresso(self, t: float) -> None:
        """O ffmpeg informou o tempo processado `t` (s) e ele andou."""
        agora = _agora()
        self._ultima = agora
        self.processado = max(float(t), self.processado)
        self._amostras.append((agora, self.processado))
        corte = agora - self.aquecimento
        while len(self._amostras) > 2 and self._amostras[1][0] <= corte:
            del self._amostras[0]                    # guarda uma amostra de antes da janela (a referência)

    def _vel_janela(self, agora: float, janela: float) -> float:
        """Velocidade (x do tempo real) nos últimos `janela` s (ou desde o começo, se ainda não deu esse tanto)."""
        corte = agora - janela
        ref = self._amostras[0]
        for amostra in self._amostras:
            if amostra[0] <= corte:
                ref = amostra
            else:
                break
        return (self.processado - ref[1]) / max(agora - ref[0], 1e-6)

    def velocidade(self, agora: float) -> tuple:
        """(média desde o começo, média na janela dos últimos `aquecimento` s), em x do tempo real."""
        gasto = max(agora - self._t0, 1e-6)
        return self.processado / gasto, self._vel_janela(agora, self.aquecimento)

    def projecao(self, agora: float) -> float | None:
        """Quando (s desde o começo) o ffmpeg termina no ritmo atual; None sem a duração esperada."""
        if not self.duracao:
            return None
        vel = max(self._vel_janela(agora, self.aquecimento), self._vel_janela(agora, JANELA_CURTA), _VEL_EPS)
        return (agora - self._t0) + max(self.duracao - self.processado, 0.0) / vel

    def checar(self, agora: float | None = None) -> str:
        """Motivo para encerrar agora ("" = segue). Não encerra nada; só decide."""
        agora = _agora() if agora is None else agora
        if agora - self._ultima > self.parado:
            return f"{self.nome} ficou {self.parado:.0f} s sem avançar"
        if self.teto and agora - self._t0 > self.teto:
            return f"{self.nome} passou do tempo máximo ({self.teto:.0f} s)"
        if not self.velocidade_min:
            return ""
        decorrido = agora - self._t0
        if self.duracao and self.teto:
            if decorrido < self.aquecimento:
                return ""
            fim = self.projecao(agora)
            if fim is None or fim <= self.teto:
                return ""
            vel = (self.duracao - self.processado) / max(fim - decorrido, 1e-6)
            self.detalhe = (f"{vel:.3f}x do tempo real; {self.processado:.0f} de {self.duracao:.0f} s em "
                            f"{decorrido:.0f} s; terminaria em ~{fim:.0f} s, teto {self.teto:.0f} s")
        else:
            if decorrido < 2 * self.aquecimento:
                return ""
            vel = max(self._vel_janela(agora, self.aquecimento), self._vel_janela(agora, JANELA_CURTA))
            if vel >= self.velocidade_min:
                return ""
            self.detalhe = (f"{vel:.3f}x do tempo real; mínimo {self.velocidade_min:.3f}x; "
                            f"{self.processado:.0f} s feitos em {decorrido:.0f} s")
        self.lento = True
        return f"{self.nome} estava lento demais ({self.detalhe})"

    def _rodar(self) -> None:
        while not self._fim.wait(2.0):
            motivo = self.checar()
            if not motivo:
                continue
            self.motivo = motivo
            for pr in self.procs:
                try:
                    if pr.poll() is None:
                        pr.kill()
                except Exception:   # noqa: BLE001
                    pass
            try:
                import logging
                logging.getLogger("cortes").warning("Vigia encerrou %s: %s", self.nome, self.motivo)
            except Exception:   # noqa: BLE001
                pass
            return

    def parar(self) -> None:
        self._fim.set()


def rodar(args, timeout: float | None = None, parado: float | None = None, duracao: float | None = None,
          velocidade_min: float | None = None, **kw):
    """Executa um comando e levanta erro com a saída do ffmpeg se falhar.
    timeout (s): teto absoluto. parado (s): só para o ffmpeg; encerra se o tempo processado (-progress) não
    avançar por esse tanto (um 4K lento num PC fraco continua; um ffmpeg travado num driver não segura o app).
    Estouro de qualquer um dos dois vira Travou (RuntimeError).
    duracao (s): duração esperada da saída. Perto do fim o ffmpeg para de informar progresso enquanto grava o
    final do arquivo (+faststart reescreve tudo; num HD comum leva minutos): aí só vale o teto absoluto.
    velocidade_min (x do tempo real; só com parado) liga o detector de lentidão (ver Vigia): com duracao e timeout,
    depois de AQUECIMENTO_LENTO s encerra se, no ritmo atual, o ffmpeg só terminaria depois do timeout (o caso que o
    "parado" não pega: avança um pouquinho e leva horas). Vira Lento."""
    import threading
    from . import leve
    args = leve.args_ffmpeg(args)            # 1.6.1 (L3): modo PC leve = metade dos núcleos
    eh_ffmpeg = parado is not None and os_path_base(args[0]).startswith("ffmpeg")
    if eh_ffmpeg:
        args = [args[0], "-progress", "pipe:1", "-nostats"] + list(args[1:])
    if not eh_ffmpeg and timeout is None:
        r = subprocess.run(args, capture_output=True, creationflags=_FLAGS, **kw)
    else:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_FLAGS, **kw)
        vigia = Vigia([proc], parado=parado or float("inf"), teto=timeout, nome=os_path_base(args[0]),
                      velocidade_min=velocidade_min if eh_ffmpeg else None, duracao=duracao)
        saida, erro = [], []

        def ler_out():
            if not eh_ffmpeg:            # saída do programa (ex.: áudio cru): lê em blocos
                while True:
                    bloco = proc.stdout.read(1 << 20)
                    if not bloco:
                        return
                    saida.append(bloco)
            ultimo = None
            for linha in proc.stdout:    # -progress: "out_time_us=..." a cada ~0,5 s
                if linha.startswith(b"out_time_us=") or linha.startswith(b"out_time_ms="):
                    if linha != ultimo:      # o tempo processado andou
                        ultimo = linha
                        try:
                            t = int(linha.split(b"=", 1)[1]) / 1e6           # os dois campos vêm em microssegundos
                        except ValueError:
                            vigia.batida()
                            continue
                        vigia.progresso(t)
                        if duracao and t >= float(duracao) - 1.5:
                            vigia.parado = float("inf")                     # gravando o final: não é travamento
                            vigia.velocidade_min = None                     # (nem lentidão)

        def ler_err():
            for linha in proc.stderr:
                erro.append(linha)
                del erro[:-200]

        th = [threading.Thread(target=ler_out, daemon=True), threading.Thread(target=ler_err, daemon=True)]
        for t in th:
            t.start()
        proc.wait()
        for t in th:
            t.join(5)
        vigia.parar()
        if vigia.motivo:
            classe = Lento if vigia.lento else Travou
            raise classe(f"Tempo esgotado: {vigia.motivo} ({' '.join(map(str, args[:1]))})")
        r = subprocess.CompletedProcess(args, proc.returncode, b"".join(saida), b"".join(erro))
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace")[-3000:]
        raise RuntimeError(f"Falha ao executar {args[0]}:\n{err}")
    return r


def os_path_base(caminho) -> str:
    return _os.path.basename(str(caminho)).lower()


@dataclass
class InfoVideo:
    caminho: str
    duracao: float
    largura: int      # já considerando a rotação (como aparece na tela)
    altura: int
    fps: float
    tem_audio: bool
    hdr: str = ""     # "smpte2084" (HDR10/HDR10+) ou "arib-std-b67" (HLG): precisa virar SDR antes de tudo
    bits: int = 8     # profundidade de cor (10 bits: celular em HDR/"10-bit"; a GoPro HERO8 grava 8 bits)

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
    trc = str(v.get("color_transfer") or "").lower()
    hdr = trc if trc in TRANSFER_HDR else ""
    pix = str(v.get("pix_fmt") or "").lower()
    bits = 12 if "12" in pix else 10 if ("10" in pix or pix.startswith("p010")) else 8
    try:
        bits = max(bits, int(v.get("bits_per_raw_sample") or 0)) if bits == 8 and pix.startswith("yuv") else bits
    except (TypeError, ValueError):
        pass
    return InfoVideo(caminho, dur, w, h, fps if 1 < fps < 241 else 30.0, audio, hdr, bits if bits in (8, 10, 12) else 8)


# ---------- HDR / 10 bits -> SDR 8 bits ----------
# Celular gravando em HDR (HDR10/HDR10+ = PQ "smpte2084"; HLG = "arib-std-b67") sai lavado/cinza se for tratado como
# SDR, e o encoder da AMD (AMF) recusa 10 bits. Tudo que lê a imagem (enquadramento, rostos, montagem) passa antes
# por este filtro. A GoPro HERO8 grava 8 bits SDR: o filtro fica vazio e nada muda.
TRANSFER_HDR = ("smpte2084", "arib-std-b67")


@lru_cache(maxsize=1)
def tem_zscale() -> bool:
    """O FFmpeg tem o zscale (biblioteca zimg)? As builds do Windows (gyan/BtbN) têm; algumas do Linux não."""
    try:
        r = rodar([FFMPEG, "-hide_banner", "-filters"], timeout=30)
        return any(ln.split()[1:2] == ["zscale"] for ln in r.stdout.decode("utf-8", "replace").splitlines()
                   if len(ln.split()) > 1)
    except Exception:
        return False


# ---------- HDR: proteção contra o vídeo apagado (1.6.3) ----------
# O hable com o pico padrão do FFmpeg (10 x o branco de referência, ~2000 nits) foi calibrado contra a exportação
# SDR do próprio celular (S26 Ultra, HLG): bate. Mas um HDR "comportado" (BT.2408: tudo até o branco de referência, 203
# nits, sem altas luzes acima dele; ex.: SDR convertido para HDR, alguns editores e câmeras) sai ~30% mais escuro com
# esse pico, porque o branco dele vira cinza-claro (239 -> 149). Antes de escolher o filtro, o app mede o pico REAL do
# vídeo (percentil 99,9 da luz linear, npl=203, em 4 quadros espalhados) e:
#   - pico >= PICO_CALIBRADO (altas luzes de verdade: céu, janela, farol; o caso do celular): hable como sempre;
#   - pico <= PICO_SEM_ALTAS: hable com peak = 1,2 x o pico (o branco do vídeo volta a ser branco);
#   - entre os dois, peak sobe aos poucos até 10 (sem salto entre vídeos parecidos).
# Falha na medição (arquivo de teste, FFmpeg sem zscale, quadro ilegível) = comportamento de antes (peak 10).
# A decisão é por ARQUIVO (cache por caminho/tamanho/data, na memória e em dados/cache/hdr_pico.json): prévia,
# render, miniaturas, narração, editor e análise usam o mesmo filtro_sdr, então todos recebem a mesma decisão.
PEAK_PADRAO = 10.0          # o que o tonemap do FFmpeg usa sem metadados (luz linear com npl=203): o caso calibrado
PICO_CALIBRADO = 2.5        # x branco de referência (~510 nits; HLG ~90%): acima disso, nada muda
PICO_SEM_ALTAS = 1.25       # x branco de referência (~250 nits; HLG ~78%): vídeo sem altas luzes
FOLGA_PEAK = 1.2            # peak = 1,2 x o pico medido (o branco de referência sai em ~230 de 255, como no SDR)
PERCENTIL_PICO = 99.9       # ignora pixels soltos (ruído), mas não uma janela, um céu ou um farol
POSICOES_PICO = (0.12, 0.37, 0.62, 0.87)
LARG_PICO = 480
AUTO_BRILHO_HDR = True      # False = sempre o hable calibrado (para testes e para comparar)

_PICO_MEM: dict = {}
_PICO_TRAVA = None


PICO_ESCURO = 0.6     # abaixo disso a cena é escura: mantém o tonemap calibrado


def peak_por_pico(pico) -> float:
    """O 'peak' do tonemap hable para um vídeo cujo pico medido (x branco de referência) é `pico`.
    None (sem medida) ou pico >= PICO_CALIBRADO: PEAK_PADRAO (o calibrado com o celular)."""
    # 1.6.3 (crítico visual): cena escura (noite sem farol) não tem "branco que virou cinza" para consertar: fica como
    # antes (calibrado), para não dar salto de brilho entre arquivos da mesma corrida à noite
    if pico is None or pico >= PICO_CALIBRADO or pico < PICO_ESCURO:
        return PEAK_PADRAO
    if pico <= PICO_SEM_ALTAS:
        return round(FOLGA_PEAK * max(float(pico), 1.0), 2)
    import math
    a, b = math.log(FOLGA_PEAK * PICO_SEM_ALTAS), math.log(PEAK_PADRAO)
    f = (math.log(pico) - math.log(PICO_SEM_ALTAS)) / (math.log(PICO_CALIBRADO) - math.log(PICO_SEM_ALTAS))
    return round(math.exp(a + (b - a) * f), 2)


def _medir_pico(caminho: str, hdr: str, duracao: float) -> float | None:
    """Percentil 99,9 da luz linear (maior canal, BT.2020, 1,0 = 203 nits) no quadro mais claro de 4 espalhados."""
    picos = []
    for frac in POSICOES_PICO:
        t = max(0.0, float(duracao or 0) * frac) if (duracao or 0) > 1.0 else 0.0
        r = rodar([FFMPEG, "-hide_banner", "-v", "error", "-ss", f"{t:.3f}", "-i", str(caminho), "-frames:v", "1",
                   "-an", "-vf", f"scale={LARG_PICO}:-2:flags=area,zscale=tin={hdr}:min=bt2020nc:pin=bt2020:rin=tv:"
                   "t=linear:npl=203,format=gbrpf32le", "-f", "rawvideo", "-pix_fmt", "gbrpf32le", "-"], timeout=60)
        a = np.frombuffer(r.stdout or b"", np.float32)
        if a.size < 3 * LARG_PICO:
            continue
        a = a[: a.size - a.size % 3].reshape(3, -1)          # planar: G, B, R
        a = np.nan_to_num(a.max(0), nan=0.0, posinf=0.0, neginf=0.0)
        picos.append(float(np.percentile(a, PERCENTIL_PICO)))
    return round(max(picos), 3) if picos else None


def _arq_cache_pico():
    from . import config
    return config.CACHE / "hdr_pico.json"


def pico_hdr(inf) -> float | None:
    """Pico medido do vídeo HDR (x branco de referência), com cache por arquivo. None = não deu para medir."""
    global _PICO_TRAVA
    hdr = getattr(inf, "hdr", "")
    caminho = getattr(inf, "caminho", "")
    if not hdr or not caminho or not AUTO_BRILHO_HDR:
        return None
    try:
        st = _os.stat(str(caminho))
        chave = f"{_os.path.abspath(str(caminho))}|{st.st_size}|{int(st.st_mtime)}|{hdr}"
    except (OSError, TypeError, ValueError):
        return None
    if _PICO_TRAVA is None:
        import threading
        _PICO_TRAVA = threading.Lock()
    with _PICO_TRAVA:
        if chave in _PICO_MEM:
            return _PICO_MEM[chave]
        disco: dict = {}
        try:
            disco = json.loads(_arq_cache_pico().read_text(encoding="utf-8"))
            if not isinstance(disco, dict):
                disco = {}
        except Exception:  # noqa: BLE001  (sem cache ainda, ou ilegível)
            disco = {}
        if chave in disco:
            v = disco[chave]
            import math as _m
            v = (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and _m.isfinite(v) and v > 0
                 else None)
            _PICO_MEM[chave] = v
            return v
        try:
            v = _medir_pico(str(caminho), hdr, getattr(inf, "duracao", 0.0))
        except Exception:  # noqa: BLE001  (medição falhou: comportamento de antes; não tenta de novo neste processo)
            _PICO_MEM[chave] = None
            return None
        _PICO_MEM[chave] = v
        if v is not None:
            try:
                arq = _arq_cache_pico()
                arq.parent.mkdir(parents=True, exist_ok=True)
                if len(disco) > 2000:
                    disco = {}
                disco[chave] = v
                tmp = arq.with_name(f"{arq.name}.{_os.getpid()}.tmp")
                tmp.write_text(json.dumps(disco), encoding="utf-8")
                _os.replace(tmp, arq)
            except Exception:  # noqa: BLE001  (disco cheio/sem permissão: fica só na memória)
                pass
        return v


def filtro_sdr(inf) -> str:
    """Filtros (com vírgula no fim, ou "") que deixam o quadro em SDR BT.709 8 bits.
    HDR (HLG e PQ): zscale para luz linear (npl=203) + tonemap hable (desat=0) e volta para BT.709; o peak do hable
    vem do pico medido do vídeo (pico_hdr/peak_por_pico; sem medida = o calibrado). Sem zscale, o colorspace
    (aproximado, mas sem o cinza lavado). Só 10 bits SDR: só a conversão para 8 bits."""
    if inf is None:
        return ""
    hdr, bits = getattr(inf, "hdr", ""), getattr(inf, "bits", 8)
    if hdr:
        if tem_zscale():
            # npl=203 (branco de referência do BT.2408, o que os celulares usam) + hable. 1.6.3: medido contra a
            # exportação SDR feita pelo próprio celular (vídeo HLG 4K, 4 quadros), diferença de brilho médio de
            # -0,9 a +0,6 (0-255) nos quadros alinhados; o mobius saía 15 a 35 mais claro (~27% a mais). Igual no
            # FFmpeg 6.1, 8.1 e master. PQ (HDR10) com a mesma cena convertida dá o mesmo brilho do HLG.
            # Vídeo sem altas luzes (pico medido baixo): peak menor, senão o branco vira cinza (ver pico_hdr).
            peak = peak_por_pico(pico_hdr(inf))
            extra = "" if peak >= PEAK_PADRAO else f":peak={peak:g}"
            return (f"zscale=tin={hdr}:min=bt2020nc:pin=bt2020:rin=tv:t=linear:npl=203,format=gbrpf32le,"
                    f"zscale=p=bt709,tonemap=tonemap=hable:desat=0{extra},"
                    "zscale=t=bt709:m=bt709:r=tv:d=error_diffusion,"
                    "format=yuv420p,")
        return ("colorspace=all=bt709:iall=bt2020:itrc=bt2020-10:fast=1:format=yuv420p,"
                "eq=contrast=1.12:saturation=1.15:gamma=0.92,")
    if bits > 8:
        return "format=yuv420p,"
    return ""


# marcação do vídeo pronto (SDR BT.709, faixa de TV): o player não precisa adivinhar a cor
TAGS_BT709 = ("-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv")

_SDR_ARQ: dict = {}


def sdr_do_arquivo(caminho) -> str:
    """filtro_sdr(info(caminho)) para quem só tem o caminho (miniaturas, capturas, prévias, leituras de análise).
    Lê o cabeçalho uma vez por arquivo (cache por tamanho e data); "" se não der para ler (o comando segue como
    antes). 1.6.1 (H1d): todo FFmpeg que decodifica o vídeo de origem passa por aqui ou por filtro_sdr."""
    try:
        st = _os.stat(str(caminho))
        chave = (str(caminho), st.st_size, int(st.st_mtime))
    except (OSError, TypeError, ValueError):
        return ""
    f = _SDR_ARQ.get(chave)
    if f is None:
        try:
            f = filtro_sdr(info(str(caminho)))
        except Exception:  # noqa: BLE001  (não é vídeo, arquivo estranho: sem conversão, como antes)
            return ""
        if len(_SDR_ARQ) > 512:
            _SDR_ARQ.clear()
        _SDR_ARQ[chave] = f
    return f


def vf_com_sdr(caminho, vf: str = "") -> list:
    """["-vf", <SDR do arquivo> + vf] (ou [] se não sobrar filtro nenhum). Sem vf, termina num scale neutro: o
    JPEG (mjpeg) pede yuvj420p e o format=yuv420p do fim da conversão não pode ser a última palavra."""
    sdr = sdr_do_arquivo(caminho)
    f = (sdr + ((vf or "") or ("scale=iw:ih" if sdr else ""))).rstrip(",")
    return ["-vf", f] if f else []


# ---------- o Windows não dorme no meio do trabalho ----------
_ES_CONTINUOUS, _ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def manter_acordado() -> bool:
    """Pede ao Windows para não suspender enquanto ESTE processo estiver vivo (análise, render, fila de
    referências). A tela pode apagar normalmente; ao terminar o processo o pedido acaba sozinho.
    Em outros sistemas não faz nada. Devolve True se o pedido foi aceito."""
    if _os.name != "nt":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(_ES_CONTINUOUS | _ES_SYSTEM_REQUIRED))
    except Exception:
        return False


def liberar_sono() -> None:
    """Desfaz o manter_acordado() (fim do render/análise): o Windows volta a poder suspender."""
    if _os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(_ES_CONTINUOUS)
    except Exception:
        pass


def audio_16k(caminho: str, inicio: float = 0.0, duracao: float | None = None) -> np.ndarray:
    """Áudio mono 16 kHz em float32 (formato que o Whisper usa)."""
    from .destaq.base import atrasos   # noqa: PLC0415
    desloca = any(atrasos(caminho))       # som (ou imagem) que começa depois: silêncio até ele, para contar do começo do arquivo
    args = [FFMPEG, "-v", "error"] + ([] if desloca and inicio <= 0 else ["-ss", f"{inicio:.3f}"])
    if duracao:
        args += ["-t", f"{duracao:.3f}"]
    args += ["-i", caminho, "-vn"] + (["-af", "aresample=16000:async=1:first_pts=0"] if desloca else []) + ["-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    # vigia de travamento: o áudio sai pelo stdout, então o tempo é vigiado só pelo teto (arquivo de rede/USB lento)
    teto = 120.0 + 2.0 * (duracao if duracao else info_duracao(caminho))
    return np.frombuffer(rodar(args, timeout=teto).stdout, dtype=np.float32)


def info_duracao(caminho: str) -> float:
    try:
        return float(info(caminho).duracao or 0.0) or 3600.0
    except Exception:   # noqa: BLE001
        return 3600.0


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


def _encoder_pelo_teste() -> str | None:
    """O que o "Testar minha placa de vídeo" mediu neste PC (placa_video.encoder_pelo_teste): "libx264" quando o
    processador exportou mais rápido (ou a placa falhou no teste), None sem teste válido. Nunca derruba a escolha."""
    try:
        from . import placa_video
        return placa_video.encoder_pelo_teste()
    except Exception:  # noqa: BLE001  (resultado ilegível: segue como antes)
        return None


def escolher_encoder(preferencia: str = "auto") -> str:
    """Escolha manual é respeitada. No "auto": a placa de vídeo que funciona (AMD, NVIDIA, Intel), a não ser que o
    teste da placa deste PC tenha mostrado que o processador exporta mais rápido (1.6.3): aí libx264."""
    if preferencia not in ("auto", ""):
        return preferencia
    if _encoder_pelo_teste() == "libx264":
        return "libx264"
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


def args_sem_repetir_quadro() -> list:
    """Saída sem duplicar nem descartar quadros. O FFmpeg 5+ usa -fps_mode passthrough; o -vsync antigo foi
    removido no FFmpeg 8/master ("Unrecognized option 'vsync'"). A versão "N-xxxxx" (master) conta como nova."""
    return ["-fps_mode", "passthrough"] if versao_ffmpeg() >= 5 else ["-vsync", "0"]


def args_filtro_arquivo(nome: str) -> list:
    """Lê o filtro de um arquivo (evita o limite de tamanho da linha de comando do Windows).
    O FFmpeg 7+ trocou -filter_complex_script por -/filter_complex."""
    return ["-/filter_complex", nome] if versao_ffmpeg() >= 7 else ["-filter_complex_script", nome]


def _filtro_longo(filtro: str, saida: str) -> list:
    """Centenas de bipes passam do limite de tamanho de um comando no Windows: aí o filtro vai num arquivo, ao lado da saída."""
    if len(filtro) < 6000:
        return ["-filter_complex", filtro]
    arq = str(saida) + ".filtro.txt"
    with open(arq, "w", encoding="utf-8") as f:
        f.write(filtro)
    return args_filtro_arquivo(arq)


def _apagar_filtro(saida: str) -> None:
    try:
        _os.remove(str(saida) + ".filtro.txt")
    except OSError:
        pass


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
        teto = 120.0 + 20.0 * info_duracao(video)          # vigia: nada de limpeza travada para sempre
        rodar([FFMPEG, "-v", "error", "-y", "-i", video, "-vn", "-ac", "2", "-ar", "48000", str(bruto)],
              timeout=teto, parado=120.0)
        rodar([exe, "-a", str(atenuacao_db), "-D", str(bruto), "-o", str(pt / "limpo")], timeout=teto)
        limpo = pt / "limpo" / "audio.wav"
        if not limpo.exists():
            return False
        if manter_desde:   # tela final: o som ambiente de lá fica como estava (o limpador o apagaria)
            filtro = (f"[1:a]atrim=end={manter_desde:.3f},loudnorm=I=-14:TP=-2.0:LRA=11,aresample=48000,asetpts=N/SR/TB,afade=t=in:d=0.03[a1];"
                      f"[0:a]atrim=start={manter_desde:.3f},asetpts=PTS-STARTPTS,aresample=48000[a2];"
                      f"[a1][a2]concat=n=2:v=0:a=1[a]")
        else:
            filtro = "[1:a]loudnorm=I=-14:TP=-2.0:LRA=11,aresample=48000,asetpts=N/SR/TB,afade=t=in:d=0.03[a]"   # sem pico no início
        extras, rot = [], "[a]"
        if mistura is not None and not mistura.vazia():
            extras = mistura.entradas()
            filtro += ";" + mistura.filtro("[a]", 2, "am")
            rot = "[am]"
        filtro, rot = _com_fade_fim(filtro, rot, fade_fim)
        rodar([FFMPEG, "-v", "error", "-y", "-i", video, "-i", str(limpo)] + extras + [*_filtro_longo(filtro, saida),
               "-map", "0:v", "-map", rot, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", saida], timeout=120.0 + 20.0 * info_duracao(video), parado=120.0)
        return os.path.getsize(saida) > 0
    except Exception:
        return False
    finally:
        _apagar_filtro(saida)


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
        rodar([FFMPEG, "-v", "error", "-y", "-i", video] + mistura.entradas() + [*_filtro_longo(filtro, saida),
               "-map", "0:v", "-map", rot, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", saida], timeout=120.0 + 20.0 * info_duracao(video), parado=120.0)
        return os.path.getsize(saida) > 0
    except Exception:
        return False
    finally:
        _apagar_filtro(saida)
