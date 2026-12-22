"""1.6.1 (L2) Cópia leve (720p) só para ANALISAR: rostos (YuNet), placas e trocas de cena.

Um trecho de 4K/1080p é lido várias vezes na análise (rostos para o enquadramento, placas, de novo na prévia e no
render final). Cada leitura decodifica o original inteiro naquele trecho, o que pesa muito no processador. Aqui o
trecho é convertido UMA vez numa cópia pequena (lado menor 720, H.264 rápido, sem áudio, já em SDR) e as leituras
de análise passam a ler a cópia. O vídeo final sempre sai do original (quem grava nunca usa a cópia).

Coordenadas: todos os leitores devolvem caixas e centros em FRAÇÃO do quadro (0..1) e a cópia tem a mesma proporção
e a mesma orientação de tela do original (o FFmpeg já gira o vídeo de celular em pé ao converter). Assim a fração
lida na cópia é a mesma do original (o teste test_copia_leve confere). Tempo: a cópia de [a0, b0] começa no 0, e a
leitura de [t, t+d] do original vira [t-a0, t-a0+d] na cópia.

HDR: a conversão usa midia.filtro_sdr do original (tonemap correto) e a cópia já sai SDR 8 bits; quem lê a cópia
NÃO aplica o filtro de novo (ver para_ler: `pre_ok` = False).

Fica em dados/tmp/copia_leve (no D: do app), é reaproveitada enquanto o trecho for o mesmo e é apagada no fim do
render do lote e pela limpeza (mais de 2 dias sem uso). Vídeo de até 720p: não faz cópia (não compensa).
"""
import hashlib
import os
import time
import uuid
from pathlib import Path

from . import config, midia

LADO = 720                 # lado menor da cópia
MIN_TRECHO = 8.0           # s: trecho curto lê o original direto (fazer a cópia não compensa)
MARGEM = 3.5               # s antes e depois: a busca das placas lê ±3,25 s (placas.ANTES_DEPOIS + 1,5); com 2,0 ela fazia outra cópia do 4K
# Diferença ESPERADA contra a 1.7.3 (medida quadro a quadro no canal do Danilo): com a margem nova a busca das placas lê outra
# cópia reduzida e as caixas do borrão andam um pouco (até ~2% da tela no pior quadro); nenhuma placa fica descoberta. Com 2,0
# a busca volta a dar exatamente o resultado da 1.7.3: numa comparação de imagem, use 2,0 dos dois lados.
MAX_TRECHO = 1800.0        # s: acima disso, cópia por pedaços seria melhor; lê o original
IDADE_MAX_H = 48.0
_infos: dict = {}


def pasta() -> Path:
    return config.DADOS / "tmp" / "copia_leve"


def ligado(cfg: dict | None = None) -> bool:
    if os.environ.get("CORTES_SEM_COPIA_LEVE"):
        return False
    try:
        cfg = cfg if cfg is not None else config.carregar()
        return bool(cfg.get("copia_leve", True))
    except Exception:  # noqa: BLE001
        return True


def _info(caminho: str):
    try:
        st = os.stat(caminho)
    except OSError:
        return None
    chave = (os.path.abspath(caminho), st.st_size, int(st.st_mtime))
    if chave not in _infos:
        try:
            _infos[chave] = midia.info(caminho)
        except Exception:  # noqa: BLE001
            _infos[chave] = None
    return _infos[chave]


def precisa(inf, lado: int = LADO) -> bool:
    """Só vale a pena acima de 720p."""
    return inf is not None and min(int(inf.largura or 0), int(inf.altura or 0)) > lado


def dimensoes(inf, lado: int = LADO) -> tuple:
    """(largura, altura) da cópia: lado menor 720, mesma proporção da tela (pares, para o H.264)."""
    w, h = int(inf.largura), int(inf.altura)
    if w >= h:
        return max(2, int(round(lado * w / h / 2)) * 2), lado
    return lado, max(2, int(round(lado * h / w / 2)) * 2)


def _id(caminho: str) -> str | None:
    try:
        st = os.stat(caminho)
    except OSError:
        return None
    base = f"{os.path.abspath(caminho)}|{st.st_size}|{int(st.st_mtime)}|v1"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


def _faixa(nome: str) -> tuple | None:
    """nome = <id>_<a0 ms>_<b0 ms>_<w>x<h>.mp4 -> (a0, b0, w, h)."""
    try:
        _, a, b, wh = Path(nome).stem.split("_")
        w, h = wh.split("x")
        return int(a) / 1000.0, int(b) / 1000.0, int(w), int(h)
    except ValueError:
        return None


def achar(caminho: str, inicio: float, fim: float, largura: int = 0, altura: int = 0) -> tuple | None:
    """(cópia, a0) já pronta que cobre [inicio, fim] e tem pelo menos largura x altura; senão None."""
    ident = _id(caminho)
    if not ident or not pasta().is_dir():
        return None
    melhor = None
    for arq in pasta().glob(f"{ident}_*.mp4"):
        fx = _faixa(arq.name)
        if not fx:
            continue
        a0, b0, w, h = fx
        if a0 <= inicio + 1e-3 and fim <= b0 + 0.05 and w >= largura - 2 and h >= altura - 2:
            if melhor is None or b0 - a0 < melhor[2]:
                melhor = (arq, a0, b0 - a0)
    if melhor is None:
        return None
    try:
        os.utime(melhor[0])            # usada agora: a limpeza conta a idade a partir daqui
    except OSError:
        pass
    return melhor[0], melhor[1]


def criar(caminho: str, inicio: float, fim: float, inf=None, lado: int = LADO, rodar=None) -> tuple | None:
    """Faz (ou reaproveita) a cópia leve de [inicio, fim] (+ margem). (cópia, a0) ou None se não compensa/falhou.
    Destaq Cut (destaq/base.py): `rodar` = quem roda o FFmpeg (dá para cancelar); nesse caso a cópia sempre tem a margem
    e guarda o instante exato de cada quadro (celular com fps variável), porque a base é montada a partir dela."""
    if not ligado():
        return None
    inf = inf if inf is not None else _info(caminho)
    if not precisa(inf, lado):
        return None
    dur_total = float(inf.duracao or 0) or float(fim)
    a0 = max(0.0, float(inicio) - MARGEM)
    b0 = min(dur_total, float(fim) + MARGEM)
    if b0 - a0 < MIN_TRECHO or b0 - a0 > MAX_TRECHO:
        return None
    w, h = dimensoes(inf, lado)
    ja = achar(caminho, a0 if rodar else inicio, b0 if rodar else fim, w, h)
    if ja:
        return ja
    ident = _id(caminho)
    if not ident:
        return None
    destino = pasta() / f"{ident}_{int(a0 * 1000)}_{int(b0 * 1000)}_{w}x{h}.mp4"
    parcial = destino.with_name(destino.stem + f".{os.getpid()}-{uuid.uuid4().hex[:8]}.parcial.mp4")
    sincronia = ["-fps_mode", "passthrough"] if midia.versao_ffmpeg() >= 5 else ["-vsync", "0"]
    gop = max(1, int(round(float(inf.fps or 30.0))))           # um quadro-chave por segundo: o -ss na cópia é rápido
    # imagem que começa depois do som: a cópia só tem imagem, e sem isto ela perderia o atraso (a placa seria borrada antes da hora)
    from .destaq.base import atrasos   # noqa: PLC0415
    falta = atrasos(caminho)[0] - a0
    comeco = f"setpts=PTS-STARTPTS,tpad=start_duration={falta:.4f}:start_mode=clone," if falta > 0 else ""
    args = ([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{a0:.3f}", "-t", f"{b0 - a0:.3f}"] + midia.HWACCEL
            + ["-i", str(caminho), "-map", "0:v:0", "-an", "-sn", "-dn",
               "-vf", f"{comeco}{midia.filtro_sdr(inf)}scale={w}:{h}:flags=bicubic,setsar=1,format=yuv420p"]
            + sincronia + (["-enc_time_base", "1:90000"] if rodar else []) + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-g", str(gop),
                           "-map_metadata", "-1", "-movflags", "+faststart", "-f", "mp4", str(parcial)])
    try:
        pasta().mkdir(parents=True, exist_ok=True)
        (rodar or midia.rodar)(args, timeout=120.0 + 4.0 * (b0 - a0), parado=90.0, duracao=b0 - a0)
        if not parcial.exists() or parcial.stat().st_size < 1000:
            raise RuntimeError("cópia vazia")
        config.trocar_cache(parcial, destino)
    except Exception as e:  # noqa: BLE001  (sem a cópia, a análise lê o original como sempre)
        print(f"[copia_leve] não deu para fazer a cópia leve de {Path(caminho).name}: {e}", flush=True)
        try:
            parcial.unlink(missing_ok=True)
        except OSError:
            pass
        return None
    except BaseException:       # cancelado no meio (destaq/base.py): não deixa sobra
        try:
            parcial.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return destino, a0


def para_ler(caminho: str, inicio: float, dur: float, largura: int = 0, altura: int = 0,
             criar_se_faltar: bool = True) -> tuple:
    """(arquivo, inicio no arquivo, pre_ok) para uma leitura de ANÁLISE de [inicio, inicio+dur] do original no
    tamanho largura x altura. Usa a cópia leve quando ela existe (ou dá para fazer) e é pelo menos desse tamanho.
    pre_ok=False: o arquivo devolvido já é SDR 8 bits (não aplicar midia.filtro_sdr de novo)."""
    try:
        if not ligado():
            return caminho, inicio, True
        fim = float(inicio) + float(dur)
        ach = achar(caminho, float(inicio), fim, largura, altura)
        if ach is None and criar_se_faltar and float(dur) >= MIN_TRECHO:
            inf = _info(caminho)
            if precisa(inf) and all(d >= n - 2 for d, n in zip(dimensoes(inf), (largura, altura))):
                ach = criar(caminho, float(inicio), fim, inf)
        if ach is not None:
            arq, a0 = ach
            return str(arq), max(0.0, float(inicio) - a0), False
    except Exception as e:  # noqa: BLE001
        print(f"[copia_leve] lendo o original ({e})", flush=True)
    return caminho, inicio, True


def preparar(caminho: str, inicio: float, fim: float) -> bool:
    """Faz antes a cópia de um trecho inteiro (ex.: todos os pedaços de um corte), para as leituras menores
    dentro dele reaproveitarem a mesma cópia. True se tem cópia."""
    try:
        return criar(caminho, float(inicio), float(fim)) is not None
    except Exception:  # noqa: BLE001
        return False


def limpar(caminhos=None, idade_h: float | None = IDADE_MAX_H) -> int:
    """Apaga as cópias dos vídeos `caminhos` (fim do render) e as sem uso há mais de idade_h horas.
    Devolve quantos bytes liberou. Arquivo aberto (Windows) fica para a próxima limpeza."""
    if not pasta().is_dir():
        return 0
    ids = {i for i in (_id(c) for c in (caminhos or [])) if i}
    limite = time.time() - idade_h * 3600 if idade_h is not None else None
    total = 0
    for arq in pasta().iterdir():
        try:
            st = arq.stat()
            velha = limite is not None and st.st_mtime < limite
            parcial_velha = arq.name.endswith(".parcial.mp4") and st.st_mtime < time.time() - 6 * 3600
            if arq.name.split("_")[0] in ids or velha or parcial_velha:
                arq.unlink()
                total += st.st_size
        except OSError:
            continue
    return total
