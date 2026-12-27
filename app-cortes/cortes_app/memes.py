"""Biblioteca de memes: sons e vídeos curtos de reação usados nos cortes.

- A lista do repositório (memes/lista.json) só tem links e trechos sugeridos. Os arquivos são baixados no PC de cada
  pessoa, em dados/memes/arquivos (no D:, como tudo do app), e NUNCA vão para o repositório.
- O estado local (dados/memes/estado.json) guarda, por id: status (a_conferir | aprovado | fora), trecho, etiquetas,
  arquivo baixado e erro. Memes próprios (adicionados por link ou enviados do PC) também ficam lá, com "proprio": true.
- Os downloads saem de uma fila única em segundo plano: um por vez, com 3 s de pausa entre eles, para o YouTube não
  pedir verificação ("não sou um robô").
- Todo arquivo passa pelo padronizador: corta o trecho, tira o silêncio das pontas, iguala o volume (loudnorm -16 LUFS),
  fade-in curto e fade-out suave. Som vira .m4a; vídeo vira .mp4 H.264 + AAC, 30 fps, lado maior 854.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path

from . import config, midia

ETIQUETAS = ["risada", "choque", "vergonha", "fail", "vitoria", "suspense", "dinheiro", "confusao", "raiva", "tchau"]
STATUS = ("a_conferir", "aprovado", "fora")
TIPOS = ("som", "video", "imagem")
EXT = {"som": "m4a", "video": "mp4", "imagem": "png"}
MIME = {"m4a": "audio/mp4", "mp4": "video/mp4", "png": "image/png"}
MAX_DUR = {"som": 5.0, "video": 4.0}       # duração máxima do arquivo final (s)
MAX_TRECHO = 30.0                           # trecho máximo que dá para pedir (antes de tirar silêncio e cortar)
FOLGA = 0.3                                 # folga do trecho baixado (o corte exato é feito no ffmpeg)
PAUSA = 3.0                                 # entre downloads do YouTube
EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")
_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ---------------------------------------------------------------- pastas
def pasta() -> Path:
    return config.DADOS / "memes"


def pasta_arquivos() -> Path:
    return pasta() / "arquivos"


def pasta_originais() -> Path:
    """Arquivos enviados do PC (guardados para dar para reajustar o trecho depois)."""
    return pasta() / "originais"


def _pasta_tmp() -> Path:
    return pasta() / "tmp"


def _arq_estado() -> Path:
    return pasta() / "estado.json"


def _arq_lista() -> Path:
    return config.BASE / "memes" / "lista.json"


def id_valido(mid: str) -> bool:
    return bool(_ID.fullmatch(mid or ""))


def _dentro(base: Path, nome: str) -> Path | None:
    """Caminho base/nome só se continuar dentro de base (nada de ../)."""
    if not nome or "/" in nome or "\\" in nome or nome.startswith("."):
        return None
    p = (base / nome).resolve()
    try:
        p.relative_to(base.resolve())
    except ValueError:
        return None
    return p


# ---------------------------------------------------------------- arquivos presos (Windows)
class ArquivoPreso(RuntimeError):
    """O Windows não deixou trocar/apagar o arquivo (tocando na tela, antivírus, indexador)."""


MSG_PRESO = ("O Windows não deixou mexer no arquivo do meme agora (ele pode estar tocando na tela ou sendo "
             "verificado pelo antivírus). Espere uns segundos e tente de novo.")


def _com_tentativas(acao, tentativas: int = 8):
    """Repete `acao` enquanto o Windows disser que o arquivo está em uso (espera curta e crescente, ~3,5 s no total)."""
    for n in range(tentativas):
        try:
            return acao()
        except PermissionError:
            if n == tentativas - 1:
                raise ArquivoPreso(MSG_PRESO) from None
            time.sleep(0.1 * (n + 1))


def _trocar(origem: Path, destino: Path) -> None:
    """os.replace com novas tentativas (arquivo preso no Windows). Mesma unidade: é só renomear."""
    _com_tentativas(lambda: os.replace(origem, destino))


def _apagar_se_der(p: Path) -> bool:
    """Apaga com novas tentativas; se continuar preso, deixa para a limpeza da próxima abertura do app."""
    try:
        _com_tentativas(lambda: p.unlink(missing_ok=True), tentativas=5)
        return True
    except (ArquivoPreso, OSError):
        return False


LIXEIRA_DIAS = 30               # órfãos de arquivos/ ficam na lixeira esse tempo antes de sumir
LIMITE_ORFAOS = 0.20            # mais que isso dos arquivos "sem dono" = algo errado no estado: não mexe em nada


def pasta_lixeira() -> Path:
    return pasta() / "lixeira"


def _usados_no_estado() -> set | None:
    """Nomes de arquivo (arquivos/ e originais/) que algum meme do estado usa; None se o estado não deu para ler
    (ou não existe): nesse caso a limpeza de órfãos NÃO roda."""
    try:
        d = json.loads(_arq_estado().read_text(encoding="utf-8"))
        memes_est = d["memes"]
        if not isinstance(memes_est, dict):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    usados = set()
    for e in memes_est.values():
        if isinstance(e, dict):
            for k in ("arquivo", "original"):
                if isinstance(e.get(k), str):
                    usados.add(e[k])
    return usados


def _orfaos_para_lixeira(agora: float, idade: float) -> int:
    """Arquivos de arquivos/ que nenhum meme usa (sobra de trocar/apagar com o arquivo preso no Windows) vão para a
    lixeira, nunca direto para o nada. originais/ (o que a usuária enviou do PC) NUNCA é mexido automaticamente.
    Se fossem mais de LIMITE_ORFAOS dos arquivos, o estado provavelmente está errado: não faz nada."""
    usados = _usados_no_estado()
    if usados is None or not pasta_arquivos().is_dir():
        return 0
    todos = [p for p in pasta_arquivos().iterdir() if p.is_file() and ".parcial" not in p.name]
    orfaos = []
    for p in todos:
        try:
            if p.name not in usados and agora - p.stat().st_mtime > idade:
                orfaos.append(p)
        except OSError:
            pass
    if not orfaos or (len(orfaos) > 1 and len(orfaos) > LIMITE_ORFAOS * len(todos)):
        return 0
    lix = pasta_lixeira()
    lix.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in orfaos:
        destino = lix / f"{time.strftime('%Y%m%d-%H%M%S')}_{p.name}"
        try:
            _trocar(p, destino)
            n += 1
        except (ArquivoPreso, OSError):
            continue
        try:
            os.utime(destino, None)          # o replace mantém a data antiga: o prazo conta a partir de agora
        except OSError:
            pass
    return n


def _entrou_na_lixeira(p: Path) -> float | None:
    """Quando o arquivo foi para a lixeira: a data do prefixo do nome (AAAAMMDD-HHMMSS_), senão a do arquivo."""
    m = re.match(r"^(\d{8}-\d{6})_", p.name)
    if m:
        try:
            return time.mktime(time.strptime(m.group(1), "%Y%m%d-%H%M%S"))
        except (ValueError, OverflowError):
            pass
    try:
        return p.stat().st_mtime
    except OSError:
        return None


def _esvaziar_lixeira(agora: float) -> int:
    n = 0
    if pasta_lixeira().is_dir():
        for p in pasta_lixeira().iterdir():
            try:
                entrou = _entrou_na_lixeira(p) if p.is_file() else None
                if entrou is not None and agora - entrou > LIXEIRA_DIAS * 86400 and _apagar_se_der(p):
                    n += 1
            except OSError:
                pass
    return n


def limpar_sobras(idade: float = 3600.0) -> int:
    """Na abertura do app: apaga o que sobrou de envios, exportações, downloads e gravações interrompidas
    (dados/memes/tmp, estado.*.parcial, *.parcial.* em arquivos) com mais de `idade` segundos, manda para a lixeira
    os arquivos de meme sem dono e esvazia a lixeira de mais de LIXEIRA_DIAS dias. Devolve quantos mexeu."""
    agora, n = time.time(), 0

    def velho(p: Path) -> bool:
        try:
            return agora - p.stat().st_mtime > idade
        except OSError:
            return False

    alvos: list[Path] = []
    tmp = _pasta_tmp()
    if tmp.is_dir():
        alvos += [p for p in tmp.iterdir()]
    if pasta().is_dir():
        alvos += list(pasta().glob("estado.*.parcial"))
    if pasta_arquivos().is_dir():
        alvos += list(pasta_arquivos().glob("*.parcial.*"))
    for p in alvos:
        if not velho(p):
            continue
        try:
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p, ignore_errors=True)
                n += 0 if p.exists() else 1
            elif _apagar_se_der(p):
                n += 1
        except OSError:
            pass
    with _trava:
        n += _orfaos_para_lixeira(agora, idade)
    n += _esvaziar_lixeira(agora)
    return n


# ---------------------------------------------------------------- estado
_trava = threading.RLock()


def _lista() -> list[dict]:
    try:
        d = json.loads(_arq_lista().read_text(encoding="utf-8"))
        return [m for m in d.get("memes", []) if isinstance(m, dict) and id_valido(m.get("id", ""))]
    except (OSError, ValueError):
        return []


MAX_CORROMPIDOS = 5


class EstadoEstragado(ArquivoPreso):
    """estado.json ilegível e sem cópia boa: nada pode ser gravado por cima (perderia a biblioteca)."""


def _arq_bak() -> Path:
    return pasta() / "estado.bak.json"


def _validar_estado(texto: str) -> dict:
    d = json.loads(texto)
    if not isinstance(d, dict) or not isinstance(d.get("memes"), dict):
        raise ValueError("estado sem a lista de memes")
    return d


def _ler_estado() -> dict:
    """Estado local. Vazio SÓ quando o arquivo não existe (primeira vez).
    - arquivo preso (antivírus/indexador): tenta de novo; continuando preso, ArquivoPreso (nada é gravado por cima);
    - arquivo estragado (queda de energia): guarda uma cópia em estado.corrompido.<data>.json e usa o estado.bak.json
      se ele for bom; se não houver cópia boa, EstadoEstragado (nunca grava um estado vazio por cima)."""
    arq = _arq_estado()
    texto = None
    for n in range(6):
        try:
            texto = arq.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return {"versao": 1, "memes": {}}
        except OSError:
            if n == 5:
                raise ArquivoPreso(MSG_PRESO) from None
            time.sleep(0.1 * (n + 1))
    try:
        return _validar_estado(texto)
    except ValueError:
        pass
    copia = pasta() / f"estado.corrompido.{time.strftime('%Y%m%d-%H%M%S')}.json"
    try:
        if not any(p.read_bytes() == texto.encode("utf-8") for p in pasta().glob("estado.corrompido.*.json")):
            copia.write_text(texto, encoding="utf-8")
        # guarda só as MAX_CORROMPIDOS mais novas (o nome tem a data: ordem alfabética = ordem de data)
        for velha in sorted(pasta().glob("estado.corrompido.*.json"), key=lambda p: p.name)[:-MAX_CORROMPIDOS]:
            _apagar_se_der(velha)
    except OSError:
        pass
    try:
        return _validar_estado(_arq_bak().read_text(encoding="utf-8"))   # a versão anterior (boa)
    except (OSError, ValueError):
        pass
    raise EstadoEstragado(
        "A lista de memes deste PC (estado.json) estragou, provavelmente numa queda de energia, e não há cópia boa. "
        f"Os arquivos dos memes continuam no PC. Guardei o arquivo estragado em {copia.name}, na pasta {pasta()}. "
        "Para recomeçar a lista, apague o estado.json dessa pasta.")


def _gravar_estado(est: dict) -> None:
    pasta().mkdir(parents=True, exist_ok=True)
    tmp = _arq_estado().with_name(f"estado.{uuid.uuid4().hex[:6]}.parcial")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(est, ensure_ascii=False, indent=1))
            f.flush()
            os.fsync(f.fileno())                # queda de energia logo depois não deixa o arquivo vazio/pela metade
        _guardar_bak()
        # Windows: antivírus/indexador às vezes segura o arquivo por um instante
        _com_tentativas(lambda: os.replace(tmp, _arq_estado()), tentativas=10)
    except BaseException:
        _apagar_se_der(tmp)
        raise


def _guardar_bak() -> None:
    """estado.bak.json = versão atual (se for boa), antes de trocar pela nova. Sem copiar estado estragado."""
    try:
        texto = _arq_estado().read_text(encoding="utf-8")
        _validar_estado(texto)
    except (OSError, ValueError):
        return
    tmp_bak = _arq_bak().with_name(f"estado.bak.{uuid.uuid4().hex[:6]}.parcial")
    try:
        with open(tmp_bak, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        _com_tentativas(lambda: os.replace(tmp_bak, _arq_bak()), tentativas=5)
    except (ArquivoPreso, OSError):
        _apagar_se_der(tmp_bak)                  # sem cópia desta vez; o estado novo é gravado igual


def _mudar(mid: str, **campos) -> dict:
    with _trava:
        est = _ler_estado()
        e = est["memes"].setdefault(mid, {})
        for k, v in campos.items():
            if v is None and k in ("erro",):
                e.pop(k, None)
            else:
                e[k] = v
        _gravar_estado(est)
        return dict(e)


def _base(mid: str, est: dict | None = None) -> dict | None:
    """Meme já combinado (lista do repositório + estado local), sem os campos de tela."""
    est = est if est is not None else _ler_estado()
    e = est["memes"].get(mid) or {}
    da_lista = next((m for m in _lista() if m["id"] == mid), None)
    if da_lista is None and not e.get("proprio"):
        return None
    m = dict(da_lista or {})
    m.update({k: v for k, v in e.items()})
    m["id"] = mid
    m.setdefault("status", "a_conferir")
    m["proprio"] = bool(e.get("proprio"))
    m["origem"] = e.get("origem") or ("lista" if da_lista else "link")
    m["tags"] = [t for t in (m.get("tags") or []) if t in ETIQUETAS]
    m["inicio"] = float(m.get("inicio") or 0)
    m["fim"] = float(m.get("fim") or (m["inicio"] + MAX_DUR.get(m.get("tipo"), 5.0)))
    return m


def _arquivo(m: dict) -> Path | None:
    nome = m.get("arquivo")
    if not nome:
        return None
    p = _dentro(pasta_arquivos(), nome)
    return p if p and p.is_file() else None


def _para_tela(m: dict) -> dict:
    arq = _arquivo(m)
    with _trava_fila:
        baixando = "baixando" if _fila_estado["atual"] == m["id"] else "fila" if m["id"] in _fila else None
    return {
        "id": m["id"], "nome": m.get("nome") or m.get("titulo") or m["id"], "titulo": m.get("titulo") or "",
        "url": m.get("url") or None, "tipo": m.get("tipo") or "som", "tags": m["tags"],
        "inicio": round(m["inicio"], 2), "fim": round(m["fim"], 2),
        "duracao_original": m.get("duracao_original"), "visualizacoes": m.get("visualizacoes"),
        "em_alta": bool(m.get("em_alta")), "classico": bool(m.get("classico")),
        "status": m["status"] if m["status"] in STATUS else "a_conferir",
        "proprio": m["proprio"], "origem": m["origem"],
        "baixado": bool(arq), "duracao": m.get("duracao") if arq else None,
        "arquivo_url": f"/api/memes/{m['id']}/arquivo?v={int(arq.stat().st_mtime)}" if arq else None,
        "original_url": f"/api/memes/{m['id']}/original" if m["origem"] == "arquivo" and _original(m) else None,
        "baixado_em": m.get("baixado_em") if arq else None,
        "erro": None if arq and not baixando else m.get("erro") or None,
        "baixando": baixando,
        "trocado": bool(m.get("trocado")), "url_original": m.get("url_original") or None,
    }


def biblioteca() -> dict:
    est = _ler_estado()
    ids = [m["id"] for m in _lista()] + [k for k, v in est["memes"].items() if v.get("proprio")]
    vistos, memes = set(), []
    for mid in ids:
        if mid in vistos or not id_valido(mid):
            continue
        vistos.add(mid)
        m = _base(mid, est)
        if m:
            memes.append(_para_tela(m))
    memes.sort(key=lambda m: (not m["proprio"], 0))      # os próprios primeiro; a lista mantém a ordem do arquivo
    return {"memes": memes, "fila": estado_fila(), "etiquetas": ETIQUETAS, "pasta": str(pasta())}


def um(mid: str) -> dict | None:
    m = _base(mid)
    return _para_tela(m) if m else None


def aprovados() -> list[dict]:
    """Memes que podem entrar nos vídeos (aprovados e com arquivo no PC), com o caminho do arquivo.
    Estado ilegível agora: sem memes neste vídeo (o render não cai por isso)."""
    try:
        return _aprovados()
    except ArquivoPreso:
        return []


def _aprovados() -> list[dict]:
    est = _ler_estado()
    saida = []
    for item in biblioteca()["memes"]:
        if item["status"] == "aprovado" and item["baixado"]:
            m = _base(item["id"], est)
            arq = _arquivo(m) if m else None
            if arq:
                saida.append({**item, "caminho": str(arq)})
    return saida


# ---------------------------------------------------------------- mídia (ffprobe / ffmpeg)
def sondar(caminho: str | Path) -> dict:
    r = midia.rodar([midia.FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(caminho)],
                    timeout=60)
    d = json.loads(r.stdout or b"{}")
    sts = d.get("streams", [])
    vid = next((s for s in sts if s.get("codec_type") == "video"
                and not (s.get("disposition") or {}).get("attached_pic")), None)
    return {"duracao": float((d.get("format") or {}).get("duration") or 0),
            "video": vid is not None, "audio": any(s.get("codec_type") == "audio" for s in sts),
            "largura": int(vid["width"]) if vid else 0, "altura": int(vid["height"]) if vid else 0,
            "imagem": vid is not None and (d.get("format") or {}).get("format_name", "") in
            ("png_pipe", "image2", "jpeg_pipe", "webp_pipe", "bmp_pipe")}


def _pontas_silencio(entrada: Path, ini: float, dur: float) -> tuple[float, float]:
    """Tira o silêncio do começo e do fim do trecho. Devolve (início, duração) novos."""
    r = subprocess.run([midia.FFMPEG, "-hide_banner", "-nostats", "-ss", f"{ini:.3f}", "-t", f"{dur:.3f}",
                        "-i", str(entrada), "-vn", "-af", "silencedetect=n=-45dB:d=0.12", "-f", "null", "-"],
                       capture_output=True, creationflags=_FLAGS, timeout=120)
    txt = r.stderr.decode("utf-8", "replace")
    inicios = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", txt)]
    fins = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", txt)]
    a, b = 0.0, dur
    if inicios and inicios[0] <= 0.05 and fins:
        a = max(0.0, fins[0] - 0.04)                          # silêncio colado no começo
    if inicios and (len(fins) < len(inicios) or fins[-1] >= dur - 0.05) and inicios[-1] > a:
        b = min(dur, inicios[-1] + 0.06)                      # silêncio até o fim
    if b - a < 0.3:                                           # quase tudo silêncio (ou sem áudio): não mexe
        return ini, dur
    return ini + a, b - a


def _medir_volume(entrada: Path, ini: float, dur: float, filtro_extra: str = "") -> dict | None:
    r = subprocess.run([midia.FFMPEG, "-hide_banner", "-nostats", "-ss", f"{ini:.3f}", "-t", f"{dur:.3f}",
                        "-i", str(entrada), "-vn", "-af", f"{filtro_extra}loudnorm=I=-16:TP=-2:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, creationflags=_FLAGS, timeout=120)
    txt = r.stderr.decode("utf-8", "replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", txt, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        if any(str(d.get(k, "")).strip() in ("-inf", "inf", "nan", "") for k in ("input_i", "input_tp", "input_lra", "input_thresh")):
            return None
        return d
    except ValueError:
        return None


def _filtro_audio(medida: dict | None, dur: float) -> str:
    partes = []
    if medida:
        partes.append("loudnorm=I=-16:TP=-2:LRA=11:linear=true:"
                      f"measured_I={medida['input_i']}:measured_TP={medida['input_tp']}:"
                      f"measured_LRA={medida['input_lra']}:measured_thresh={medida['input_thresh']}:"
                      f"offset={medida.get('target_offset', 0)}")
    partes += ["aresample=48000", "afade=t=in:st=0:d=0.03",
               f"afade=t=out:st={max(0.0, dur - 0.15):.3f}:d=0.15"]
    return ",".join(partes)


def padronizar(entrada: str | Path, saida: str | Path, tipo: str, inicio: float = 0.0, duracao: float | None = None) -> dict:
    """Deixa o meme no padrão do app. `inicio`/`duracao` são relativos ao arquivo de entrada.
    Devolve {"duracao": s, "tipo": tipo}."""
    entrada, saida = Path(entrada), Path(saida)
    info = sondar(entrada)
    if tipo == "imagem":
        if not info["video"]:
            raise RuntimeError("Não achei imagem nesse arquivo.")
        tmp = saida.with_name(saida.stem + ".parcial.png")
        try:
            midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-i", str(entrada), "-frames:v", "1",
                         *midia.vf_com_sdr(entrada, "scale='if(gte(iw,ih),min(854,iw),-2)':'if(gte(iw,ih),-2,min(854,ih))'"),
                         str(tmp)], timeout=60)
            _trocar(tmp, saida)
        finally:
            _apagar_se_der(tmp)
        return {"duracao": None, "tipo": "imagem"}
    if tipo == "video" and not info["video"]:
        tipo = "som"                                   # o link só tinha áudio
    if tipo == "som" and not info["audio"]:
        raise RuntimeError("Esse arquivo não tem som.")
    total = info["duracao"] or 0
    ini = max(0.0, float(inicio or 0))
    if total and ini >= total:
        ini = 0.0
    dur = float(duracao) if duracao else (total - ini if total else MAX_DUR[tipo])
    if total:
        dur = min(dur, total - ini)
    if dur <= 0.05:
        raise RuntimeError("O trecho escolhido ficou vazio.")
    if info["audio"]:
        ini, dur = _pontas_silencio(entrada, ini, dur)
    dur = min(dur, MAX_DUR[tipo])
    medida = _medir_volume(entrada, ini, dur) if info["audio"] else None
    tmp = saida.with_name(saida.stem + ".parcial" + saida.suffix)
    base = [midia.FFMPEG, "-v", "error", "-y", "-ss", f"{ini:.3f}", "-t", f"{dur:.3f}", "-i", str(entrada)]
    if tipo == "som":
        args = base + ["-vn", "-af", _filtro_audio(medida, dur), "-ac", "2", "-c:a", "aac", "-b:a", "160k",
                       "-movflags", "+faststart", str(tmp)]
    else:
        vf = (f"{midia.sdr_do_arquivo(entrada)}fps=30,"      # clipe gravado em HDR: entra com a cor certa
              "scale='if(gte(iw,ih),min(854,trunc(iw/2)*2),-2)':'if(gte(iw,ih),-2,min(854,trunc(ih/2)*2))',"
              "setsar=1,format=yuv420p")
        if info["audio"]:
            args = base + ["-map", "0:v:0", "-map", "0:a:0", "-vf", vf, "-af", _filtro_audio(medida, dur)]
        else:                                           # vídeo mudo: põe uma faixa de silêncio (mixar fica simples)
            args = base + ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
                           "-map", "0:v:0", "-map", "1:a:0", "-vf", vf, "-shortest"]
        args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-profile:v", "high", "-pix_fmt", "yuv420p",
                 "-ac", "2", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)]
    try:
        midia.rodar(args, timeout=300)
        final = sondar(tmp)["duracao"]
        if final <= 0.05:
            raise RuntimeError("O arquivo final ficou vazio.")
        _trocar(tmp, saida)
    finally:
        _apagar_se_der(tmp)
    return {"duracao": round(min(final, MAX_DUR[tipo]), 2), "tipo": tipo}


# ---------------------------------------------------------------- download (yt-dlp)
class ErroDownload(Exception):
    def __init__(self, motivo: str, mensagem: str, detalhe: str = ""):
        super().__init__(mensagem)
        self.motivo = motivo           # login | morto | outro
        self.detalhe = detalhe


_PEDE_LOGIN = ("sign in to confirm", "not a bot", "login required", "log in", "cookies", "rate-limit",
               "age-restricted", "confirm your age", "faça login", "não é um bot", "confirmar sua idade")
# Link morto de verdade (vale trocar o link escolhido a dedo). Cuidado: "HTTP Error 503: Service Unavailable" e
# "temporarily unavailable" são falhas passageiras do site, NÃO link morto.
_MORTO = ("video unavailable", "this video is unavailable", "this video is no longer available", "private video",
          "video is private", "has been removed", "was removed", "been removed by the uploader", "video was deleted",
          "copyright claim", "copyright grounds",
          "vídeo indisponível", "video indisponivel", "vídeo privado", "foi removido")
_MORTO_RE = re.compile(r"account associated with this video has been terminated|"
                       r"(?:account|channel|conta|canal)\b[^\n]{0,80}\b(?:terminated|encerrad[ao])")
_PASSAGEIRO = ("try again later", "service unavailable", "temporarily unavailable", "timed out", "time out",
               "timeout", "tempo esgotado", "connection reset", "connection aborted", "connection refused",
               "network is unreachable", "temporary failure", "name resolution", "getaddrinfo failed",
               "too many requests", "http error 429", "http error 500", "http error 502", "http error 503",
               "http error 504", "internal server error", "bad gateway", "gateway time", "remote end closed",
               "ssl", "tente novamente mais tarde")


def _link_morto(texto: str) -> bool:
    """O yt-dlp disse que o vídeo não existe mais (e não que o site falhou por um instante)?
    Olha as linhas de ERROR (a parte do texto que diz o motivo); falha passageira nunca conta como morto."""
    baixo = texto.lower()
    erros = [ln for ln in baixo.splitlines() if "error" in ln] or [baixo]
    for ln in erros:
        if any(k in ln for k in _PASSAGEIRO):
            continue
        if any(k in ln for k in _MORTO) or _MORTO_RE.search(ln):
            return True
        # 404/410 só na PÁGINA do vídeo; em "unable to download video data" / fragmento é falha do servidor de vídeo
        if "unable to download webpage" in ln and ("http error 404" in ln or "http error 410" in ln):
            return True
    return False


def _rodar_yt(args: list, timeout: int = 240) -> tuple[int, str]:
    from . import contas_sites
    with contas_sites.com_conta(args) as prontos:
        codigo, texto = _rodar_yt_pronto(prontos, timeout)
    contas_sites.anotar_uso(args, codigo, texto)
    return codigo, texto


def _rodar_yt_pronto(args: list, timeout: int = 240) -> tuple[int, str]:
    from .links_seguros import conferir_args
    from .pipeline import env_navegador
    try:
        args = conferir_args(args)        # "--" antes dos links: um link nunca vira opção do yt-dlp
    except ValueError as e:
        return 1, f"ERROR: {e}"
    usa_navegador = "--cookies-from-browser" in args
    p = subprocess.Popen([sys.executable, "-m", "yt_dlp"] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         stdin=subprocess.DEVNULL, creationflags=_FLAGS, env=env_navegador() if usa_navegador else None,
                         start_new_session=(os.name != "nt"))
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _matar_arvore(p)
        return 1, "tempo esgotado"
    return p.returncode, (out or b"").decode("utf-8", "replace") + "\n" + (err or b"").decode("utf-8", "replace")


def _matar_arvore(p: subprocess.Popen) -> None:
    """Timeout: mata o yt-dlp E os filhos dele (ffmpeg), senão o ffmpeg fica rodando e segurando o arquivo."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=30,
                           creationflags=_FLAGS)
        else:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
    except Exception:  # noqa: BLE001
        pass
    try:
        p.kill()
    except OSError:
        pass
    try:
        p.communicate(timeout=10)
    except Exception:  # noqa: BLE001
        pass


def _tentativas_login(link: str = "https://www.youtube.com/") -> list[list]:
    from . import contas_sites
    cfg = config.carregar()
    tent = [[], *contas_sites.tentativa(link)]
    if cfg.get("cookies_arquivo") and Path(cfg["cookies_arquivo"]).exists():
        tent.append(["--cookies", cfg["cookies_arquivo"]])
    if cfg.get("cookies_navegador"):
        tent.append(["--cookies-from-browser", cfg["cookies_navegador"]])
    return tent


def baixar_trecho(url: str, inicio: float, fim: float, tipo: str, destino: Path) -> Path:
    """Baixa só o trecho [inicio-FOLGA, fim+FOLGA] com o yt-dlp. Devolve o arquivo baixado (dentro de `destino`)."""
    a, b = max(0.0, inicio - FOLGA), fim + FOLGA
    fmt = "ba[ext=m4a]/ba/b" if tipo == "som" else "b[height<=480][ext=mp4]/bv*[height<=480]+ba/b[height<=480]/b"
    base = ["--no-playlist", "--no-warnings", "--newline", "--cache-dir", str(config.CACHE / "yt-dlp"),
            "--retries", "3", "--fragment-retries", "5",
            "--download-sections", f"*{a:.2f}-{b:.2f}", "--force-keyframes-at-cuts", "-f", fmt,
            "-o", str(destino / "bruto.%(ext)s")]
    if tipo != "som":
        base += ["--merge-output-format", "mp4"]
    texto = ""
    for extra in _tentativas_login(url):
        for velho in destino.glob("bruto.*"):
            velho.unlink(missing_ok=True)
        codigo, texto = _rodar_yt(base + extra + ["--", url])
        achados = [p for p in destino.glob("bruto.*") if not p.name.endswith((".part", ".ytdl"))]
        if codigo == 0 and achados:
            return achados[0]
        if _link_morto(texto) or not any(k in texto.lower() for k in _PEDE_LOGIN):
            break                       # erro que login não resolve (vídeo privado/removido também não)
    baixo = texto.lower()
    ultima = next((ln.strip() for ln in reversed(texto.splitlines()) if "ERROR" in ln), texto.strip()[-300:])
    # morto antes de login: a mensagem de vídeo privado do yt-dlp vem com "Use --cookies-from-browser..."
    if _link_morto(texto):
        raise ErroDownload("morto", "Esse vídeo saiu do YouTube (removido ou privado).", ultima)
    if any(k in baixo for k in _PEDE_LOGIN):
        cfg = config.carregar()
        from . import contas_sites
        dica = contas_sites.dica(url, cfg, texto)
        raise ErroDownload("login", f"O YouTube pediu login ou verificação. {dica}", ultima)
    if "tempo esgotado" in baixo:
        raise ErroDownload("outro", "O download demorou demais. Confira a internet e tente de novo.", ultima)
    raise ErroDownload("outro", "Não consegui baixar agora. Confira a internet e tente de novo.", ultima)


def buscar_substituto(busca: str, excluir: str = "") -> dict | None:
    """Procura no YouTube um vídeo parecido (quando o link da lista morreu). Devolve {url, titulo, duracao}."""
    codigo, texto = _rodar_yt(["--flat-playlist", "--no-warnings", "--print", "%(id)s|%(duration)s|%(title)s",
                               "--", f"ytsearch3:{busca}"], timeout=90)
    if codigo != 0:
        return None
    velho = re.search(r"(?:v=|youtu\.be/|shorts/)([\w\-]{6,})", excluir or "")
    for ln in texto.splitlines():
        partes = ln.strip().split("|", 2)
        if len(partes) != 3 or not re.fullmatch(r"[\w\-]{6,20}", partes[0]):
            continue
        if velho and partes[0] == velho.group(1):
            continue
        try:
            dur = float(partes[1])
        except ValueError:
            dur = 0.0
        if dur and dur > 600:
            continue
        return {"url": f"https://www.youtube.com/watch?v={partes[0]}", "titulo": partes[2], "duracao": dur or None}
    return None


# ---------------------------------------------------------------- fila de downloads
_fila: deque = deque()
_trava_fila = threading.Lock()
_acordar = threading.Event()
_fila_estado = {"atual": None, "total": 0, "feitos": 0, "erros": 0}
_thread: threading.Thread | None = None
_refazer: set = set()                       # pedidos para o meme que está baixando agora (trecho mudou): refaz depois
ESPERA_FILA = 60.0                          # s parada antes de a thread da fila terminar


def estado_fila() -> dict:
    with _trava_fila:
        pend = len(_fila)
        ativa = bool(pend or _fila_estado["atual"])
        return {"ativa": ativa, "atual": _fila_estado["atual"], "pendentes": pend,
                "total": _fila_estado["total"] if ativa else 0, "feitos": _fila_estado["feitos"] if ativa else 0,
                "erros": _fila_estado["erros"] if ativa else 0}


def enfileirar(ids: list[str]) -> int:
    global _thread
    n = 0
    with _trava_fila:
        if not _fila and not _fila_estado["atual"]:
            _fila_estado.update(total=0, feitos=0, erros=0)
        for mid in ids:
            if not id_valido(mid) or mid in _fila:
                continue
            if mid == _fila_estado["atual"]:
                _refazer.add(mid)            # está baixando com o trecho velho: volta para a fila quando terminar
                n += 1
                continue
            _fila.append(mid)
            _fila_estado["total"] += 1
            n += 1
        if _fila and (_thread is None or not _thread.is_alive()):
            _thread = threading.Thread(target=_trabalhar, name="memes-downloads", daemon=True)
            _thread.start()
    _acordar.set()
    return n


def parar_fila() -> int:
    with _trava_fila:
        n = len(_fila)
        _fila.clear()
        _refazer.clear()
        _fila_estado["total"] -= n
        return n


def tirar_da_fila(mid: str) -> None:
    with _trava_fila:
        _refazer.discard(mid)
        if mid in _fila:
            _fila.remove(mid)
            _fila_estado["total"] -= 1


def _trabalhar() -> None:
    global _thread
    ultimo_yt = 0.0
    while True:
        with _trava_fila:
            if not _fila:
                _fila_estado["atual"] = None
                _acordar.clear()
                mid = None
            else:
                mid = _fila.popleft()
                _fila_estado["atual"] = mid
        if mid is None:
            if not _acordar.wait(timeout=ESPERA_FILA):
                with _trava_fila:
                    if not _fila:
                        # nada a fazer: a thread termina. Zera _thread AINDA com a trava, para o enfileirar (que
                        # também usa a trava) nunca ver esta thread "viva" depois que ela já decidiu sair
                        if _thread is threading.current_thread():
                            _thread = None
                        return
            continue
        usou_yt = False
        ok = False
        try:
            m = _base(mid)
            usou_yt = bool(m and m.get("origem") != "arquivo")
            if usou_yt:
                espera = PAUSA - (time.time() - ultimo_yt)
                if espera > 0:
                    time.sleep(espera)
            ok = processar(mid)
        except Exception as e:  # noqa: BLE001  (nunca derrubar a fila)
            try:
                _mudar(mid, erro=f"Não consegui preparar este meme ({str(e)[:160]}).")
            except Exception:  # noqa: BLE001
                pass
        finally:
            if usou_yt:
                ultimo_yt = time.time()
            with _trava_fila:
                if mid in _refazer:
                    # o trecho mudou enquanto baixava: não conta (nem como feito nem como erro) e refaz já
                    _refazer.discard(mid)
                    if mid not in _fila:
                        _fila.appendleft(mid)
                else:
                    _fila_estado["feitos"] += 1
                    if not ok:
                        _fila_estado["erros"] += 1
                _fila_estado["atual"] = None


def _original(m: dict) -> Path | None:
    nome = m.get("original")
    if not nome:
        return None
    p = _dentro(pasta_originais(), nome)
    return p if p and p.is_file() else None


def processar(mid: str) -> bool:
    """Baixa (ou reaproveita o original enviado) e padroniza um meme. Devolve True se ficou pronto."""
    m = _base(mid)
    if not m or m["status"] == "fora":
        return False
    tipo = m.get("tipo") if m.get("tipo") in TIPOS else "som"
    destino_final = pasta_arquivos() / f"{mid}.{EXT[tipo]}"
    pasta_arquivos().mkdir(parents=True, exist_ok=True)
    trab = _pasta_tmp() / mid
    shutil.rmtree(trab, ignore_errors=True)
    trab.mkdir(parents=True, exist_ok=True)
    chave = (m.get("url"), m["inicio"], m["fim"])
    try:
        if m.get("origem") == "arquivo":
            orig = _original(m)
            if not orig:
                _mudar(mid, erro="O arquivo enviado não está mais no PC. Envie de novo.")
                return False
            r = padronizar(orig, trab / f"pronto.{EXT[tipo]}", tipo, m["inicio"], m["fim"] - m["inicio"])
        else:
            url = m.get("url") or ""
            if not url:
                _mudar(mid, erro="Este meme não tem link.")
                return False
            try:
                bruto = baixar_trecho(url, m["inicio"], m["fim"], tipo, trab)
            except ErroDownload as e:
                novo = None
                if e.motivo == "morto" and m.get("busca") and not m.get("trocado"):
                    novo = buscar_substituto(m["busca"], excluir=url)
                if not novo:
                    msg = str(e) + (" Não achei outro parecido: troque o link ou marque Fora."
                                    if e.motivo == "morto" else "")
                    _mudar(mid, erro=msg, erro_detalhe=e.detalhe[-300:])
                    return False
                fim_novo = min(novo["duracao"] or MAX_DUR.get(tipo, 5.0), MAX_DUR.get(tipo, 5.0) + 1)
                _mudar(mid, url=novo["url"], url_original=url, trocado=True, titulo=novo["titulo"], inicio=0.0,
                       fim=round(fim_novo, 2), status="a_conferir" if m["status"] != "fora" else "fora",
                       duracao_original=novo["duracao"])
                m = _base(mid)
                chave = (m.get("url"), m["inicio"], m["fim"])
                time.sleep(PAUSA)            # a busca também falou com o YouTube
                bruto = baixar_trecho(m["url"], m["inicio"], m["fim"], tipo, trab)
            desloc = m["inicio"] - max(0.0, m["inicio"] - FOLGA)
            r = padronizar(bruto, trab / f"pronto.{EXT[tipo]}", tipo, desloc, m["fim"] - m["inicio"])
        tipo_final = r["tipo"]
        atual = _base(mid)
        if not atual or (atual.get("url"), atual["inicio"], atual["fim"]) != chave or atual["status"] == "fora":
            return False                 # mudou o trecho (ou saiu) enquanto baixava: o pedido novo vale
        destino_final = pasta_arquivos() / f"{mid}.{EXT[tipo_final]}"
        for velho in pasta_arquivos().glob(f"{mid}.*"):
            if velho != destino_final:
                _apagar_se_der(velho)
        _trocar(trab / f"pronto.{EXT[tipo]}", destino_final)
        _mudar(mid, arquivo=destino_final.name, duracao=r["duracao"], baixado_em=int(time.time()), erro=None,
               erro_detalhe="", tipo=tipo_final)
        return True
    except ErroDownload as e:
        _mudar(mid, erro=str(e), erro_detalhe=e.detalhe[-300:])
        return False
    except ArquivoPreso as e:
        _mudar(mid, erro=str(e))
        return False
    except Exception as e:  # noqa: BLE001
        _mudar(mid, erro=f"Baixei, mas não consegui preparar o arquivo ({str(e).splitlines()[-1][:160] if str(e) else 'erro'}).")
        return False
    finally:
        shutil.rmtree(trab, ignore_errors=True)


# ---------------------------------------------------------------- ações
def apagar_arquivo(mid: str) -> None:
    with _trava:
        est = _ler_estado()
        e = est["memes"].get(mid)
        if e and e.get("arquivo"):
            p = _dentro(pasta_arquivos(), e["arquivo"])
            if p:
                _apagar_se_der(p)        # preso (tocando na tela)? o próximo download troca o arquivo por cima
            e.pop("arquivo", None)
            e.pop("duracao", None)
            e.pop("baixado_em", None)
            _gravar_estado(est)


def limpar_tags(tags) -> list[str]:
    if isinstance(tags, str):
        tags = re.split(r"[,;\s]+", tags)
    vistas = []
    for t in tags or []:
        t = str(t).strip().lower()
        if t in ETIQUETAS and t not in vistas:
            vistas.append(t)
    return vistas


def editar(mid: str, d: dict) -> dict:
    m = _base(mid)
    if not m:
        raise KeyError(mid)
    campos: dict = {}
    if "status" in d and d["status"] is not None:
        if d["status"] not in STATUS:
            raise ValueError("Status inválido.")
        campos["status"] = d["status"]
    if "tags" in d and d["tags"] is not None:
        campos["tags"] = limpar_tags(d["tags"])
    if m["proprio"] and isinstance(d.get("nome"), str) and d["nome"].strip():
        campos["nome"] = d["nome"].strip()[:120]
    trecho_mudou = False
    if d.get("inicio") is not None or d.get("fim") is not None:
        ini = _num(d.get("inicio"), m["inicio"])
        fim = _num(d.get("fim"), m["fim"])
        validar_trecho(ini, fim)
        if m.get("tipo") != "imagem" and (round(ini, 2) != round(m["inicio"], 2) or round(fim, 2) != round(m["fim"], 2)):
            campos["inicio"], campos["fim"] = round(ini, 2), round(fim, 2)
            trecho_mudou = True
    if campos:
        _mudar(mid, **campos)
    novo_status = campos.get("status", m["status"])
    if trecho_mudou:
        apagar_arquivo(mid)
        _mudar(mid, erro=None)
    if novo_status == "fora":
        tirar_da_fila(mid)
    elif trecho_mudou:
        enfileirar([mid])
    return um(mid)


def _num(v, padrao=None) -> float | None:
    if v is None or (isinstance(v, str) and not v.strip()):
        return padrao
    try:
        n = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        raise ValueError("Confira os números do trecho (em segundos, ex.: 1,5).")
    if n != n or n in (float("inf"), float("-inf")):
        raise ValueError("Confira os números do trecho (em segundos, ex.: 1,5).")
    return n


def limpar_erros(ids: list[str]) -> None:
    with _trava:
        est = _ler_estado()
        mudou = False
        for mid in ids:
            e = est["memes"].get(mid)
            if e and e.get("erro"):
                e.pop("erro", None)
                mudou = True
        if mudou:
            _gravar_estado(est)


def validar_trecho(ini: float, fim: float) -> None:
    if ini < 0 or fim <= ini:
        raise ValueError("O fim do trecho precisa vir depois do início.")
    if fim - ini > MAX_TRECHO:
        raise ValueError(f"Escolha um trecho de até {int(MAX_TRECHO)} segundos (o meme final tem no máximo 5 s).")


def novo_por_link(d: dict) -> dict:
    url = str(d.get("url") or "").strip()
    if not re.match(r"^https?://\S+$", url):
        raise ValueError("Cole o link completo, começando com https://")
    tipo = d.get("tipo") or "som"
    if tipo not in ("som", "video"):
        raise ValueError("Escolha se o meme é som ou vídeo.")
    ini = _num(d.get("inicio"), 0.0)
    fim = _num(d.get("fim"), ini + MAX_DUR[tipo])
    validar_trecho(ini, fim)
    mid = f"p_{uuid.uuid4().hex[:10]}"
    nome = str(d.get("nome") or "").strip()[:120] or "Meme sem nome"
    _mudar(mid, proprio=True, origem="link", nome=nome, url=url, tipo=tipo, tags=limpar_tags(d.get("tags")),
           inicio=round(ini, 2), fim=round(fim, 2), status="aprovado", criado_em=int(time.time()))
    enfileirar([mid])
    return um(mid)


def novo_por_arquivo(origem: Path, nome_arquivo: str, nome: str, tags, tipo: str = "", inicio=None, fim=None) -> dict:
    """Arquivo do PC (áudio, vídeo ou imagem): guarda o original e padroniza na hora."""
    ext = Path(nome_arquivo or "").suffix.lower()
    info = sondar(origem)
    if ext in EXT_IMAGEM or info.get("imagem"):
        tipo = "imagem"
    elif tipo not in ("som", "video"):
        tipo = "video" if info["video"] else "som"
    if tipo == "video" and not info["video"]:
        tipo = "som"
    if tipo != "imagem" and not info["audio"] and not info["video"]:
        raise ValueError("Não reconheci esse arquivo. Envie um áudio (MP3, M4A, WAV…), um vídeo (MP4…) ou uma imagem.")
    ini = _num(inicio, 0.0)
    fim_v = _num(fim, None)
    if tipo != "imagem":
        if fim_v is None:
            fim_v = ini + min(MAX_TRECHO, max(info["duracao"] - ini, 0.1)) if info["duracao"] else ini + MAX_DUR[tipo]
        validar_trecho(ini, fim_v)
    else:
        ini, fim_v = 0.0, 0.0
    mid = f"p_{uuid.uuid4().hex[:10]}"
    pasta_originais().mkdir(parents=True, exist_ok=True)
    pasta_arquivos().mkdir(parents=True, exist_ok=True)
    ext_ok = ext if re.fullmatch(r"\.[a-z0-9]{1,5}", ext) else ""
    original = pasta_originais() / f"{mid}{ext_ok}"
    try:
        _trocar(Path(origem), original)          # mesma pasta dados/memes: só renomeia
    except OSError:
        shutil.move(str(origem), original)       # outra unidade (não deveria acontecer)
    saida = pasta_arquivos() / f"{mid}.{EXT[tipo]}"
    try:
        r = padronizar(original, saida, tipo, ini, (fim_v - ini) if tipo != "imagem" else None)
        if r["tipo"] != tipo:
            tipo = r["tipo"]
            nova = pasta_arquivos() / f"{mid}.{EXT[tipo]}"
            _trocar(saida, nova)
            saida = nova
    except BaseException:
        _apagar_se_der(original)
        _apagar_se_der(saida)
        raise
    _mudar(mid, proprio=True, origem="arquivo", nome=(nome or Path(nome_arquivo or "meme").stem or "Meme").strip()[:120],
           url=None, tipo=tipo, tags=limpar_tags(tags), inicio=round(ini, 2), fim=round(fim_v, 2), status="aprovado",
           arquivo=saida.name, duracao=r["duracao"], baixado_em=int(time.time()), original=original.name,
           criado_em=int(time.time()))
    return um(mid)


def apagar(mid: str) -> dict | None:
    """Próprio: apaga de vez (arquivo e original). Da lista: marca "fora"."""
    m = _base(mid)
    if not m:
        raise KeyError(mid)
    tirar_da_fila(mid)
    if not m["proprio"]:
        _mudar(mid, status="fora")
        return um(mid)
    with _trava:
        est = _ler_estado()
        e = est["memes"].pop(mid, {})
        for base, nome in ((pasta_arquivos(), e.get("arquivo")), (pasta_originais(), e.get("original"))):
            p = _dentro(base, nome) if nome else None
            if p:
                _apagar_se_der(p)
        _gravar_estado(est)
    return None


def caminho_arquivo(mid: str, original: bool = False) -> Path | None:
    m = _base(mid)
    if not m:
        return None
    return _original(m) if original else _arquivo(m)


# ---------------------------------------------------------------- exportar / importar (mandar para o Danilo)
_ARQ_ZIP = re.compile(r"^arquivos/([A-Za-z0-9_\-]{1,64})\.(m4a|mp4|png)$")
LIMITE_ZIP = 1024 ** 3          # 1 GB descompactado


def exportar(destino: Path) -> dict:
    """Zip com o estado.json e os arquivos dos memes aprovados."""
    import zipfile
    try:
        return _exportar(destino, zipfile)
    except BaseException:
        _apagar_se_der(Path(destino))          # nunca deixa zip pela metade (disco cheio, arquivo preso, ...)
        raise


def _exportar(destino: Path, zipfile) -> dict:
    est = _ler_estado()
    memes_est = {}
    n = 0
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for item in biblioteca()["memes"]:
            m = _base(item["id"], est)
            e = dict(est["memes"].get(item["id"]) or {})
            for privado in ("original", "erro", "erro_detalhe"):
                e.pop(privado, None)
            arq = _arquivo(m) if m and item["status"] == "aprovado" else None
            if arq:
                z.write(arq, f"arquivos/{arq.name}")
                n += 1
            else:
                for k in ("arquivo", "duracao", "baixado_em"):
                    e.pop(k, None)
            if e:
                if e.get("proprio") and e.get("origem") == "arquivo" and not arq:
                    continue            # enviado do PC e sem arquivo: não tem como o outro PC refazer
                memes_est[item["id"]] = e
        z.writestr("estado.json", json.dumps({"versao": 1, "exportado_em": int(time.time()), "memes": memes_est},
                                             ensure_ascii=False, indent=1))
    return {"memes": len(memes_est), "arquivos": n}


def _limpar_entrada(e: dict) -> dict:
    s: dict = {}
    if e.get("status") in STATUS:
        s["status"] = e["status"]
    for k in ("inicio", "fim", "duracao", "duracao_original"):
        try:
            if e.get(k) is not None:
                s[k] = round(float(e[k]), 2)
        except (TypeError, ValueError):
            pass
    if "tags" in e:
        s["tags"] = limpar_tags(e.get("tags"))
    for k in ("nome", "titulo"):
        if isinstance(e.get(k), str):
            s[k] = e[k][:160]
    for k in ("url", "url_original"):
        if isinstance(e.get(k), str) and re.match(r"^https?://\S+$", e[k]):
            s[k] = e[k][:500]
    if e.get("tipo") in TIPOS:
        s["tipo"] = e["tipo"]
    if e.get("origem") in ("lista", "link", "arquivo"):
        s["origem"] = e["origem"]
    for k in ("proprio", "trocado"):
        if k in e:
            s[k] = bool(e[k])
    if isinstance(e.get("baixado_em"), (int, float)):
        s["baixado_em"] = int(e["baixado_em"])
    return s


def importar(zip_caminho: Path) -> dict:
    import zipfile
    try:
        z = zipfile.ZipFile(zip_caminho)
    except zipfile.BadZipFile:
        raise ValueError("Esse arquivo não é um .zip de memes do Destaq.")
    with z:
        nomes = {i.filename: i for i in z.infolist() if not i.is_dir()}
        if "estado.json" not in nomes:
            raise ValueError("Esse .zip não tem a lista de memes (estado.json). Use o arquivo gerado em “Mandar memes”.")
        if sum(i.file_size for i in nomes.values()) > LIMITE_ZIP:
            raise ValueError("Esse .zip é grande demais para ser de memes.")
        try:
            dados = json.loads(z.read("estado.json").decode("utf-8"))
            entradas = dados["memes"] if isinstance(dados.get("memes"), dict) else {}
        except (ValueError, KeyError, AttributeError):
            raise ValueError("A lista de memes dentro do .zip está estragada.")
        arquivos = {}
        for nome in nomes:
            mm = _ARQ_ZIP.fullmatch(nome)
            if mm:
                arquivos[mm.group(1)] = nome
        ids_lista = {m["id"] for m in _lista()}
        pasta_arquivos().mkdir(parents=True, exist_ok=True)
        n, n_arq = 0, 0
        with _trava:
            est = _ler_estado()
            for mid, e in entradas.items():
                if not id_valido(mid) or not isinstance(e, dict):
                    continue
                limpo = _limpar_entrada(e)
                if not limpo.get("proprio") and mid not in ids_lista:
                    continue                    # meme da lista que este PC não conhece: ignora
                if limpo.get("proprio") and not limpo.get("url") and mid not in arquivos:
                    continue
                atual = est["memes"].get(mid, {})
                novo = {**{k: v for k, v in atual.items() if k in ("original",)}, **limpo}
                if mid in arquivos:
                    nome_zip = arquivos[mid]
                    nome_arq = nome_zip.split("/", 1)[1]
                    destino = _dentro(pasta_arquivos(), nome_arq)
                    if destino:
                        tmp = destino.with_name(destino.stem + ".parcial" + destino.suffix)
                        try:
                            with z.open(nome_zip) as src, open(tmp, "wb") as dst:
                                shutil.copyfileobj(src, dst)
                            for velho in pasta_arquivos().glob(f"{mid}.*"):
                                if velho != destino and velho != tmp:
                                    _apagar_se_der(velho)
                            _trocar(tmp, destino)
                        except BaseException:
                            _apagar_se_der(tmp)
                            try:
                                _gravar_estado(est)     # o que já foi importado fica valendo
                            except Exception:  # noqa: BLE001
                                pass
                            raise
                        novo["arquivo"] = destino.name
                        novo.setdefault("baixado_em", int(time.time()))
                        n_arq += 1
                else:
                    trecho_igual = (round(float(atual.get("inicio", -1)), 2) == limpo.get("inicio", -2)
                                    and round(float(atual.get("fim", -1)), 2) == limpo.get("fim", -2))
                    if atual.get("arquivo") and (trecho_igual or "inicio" not in limpo):
                        novo["arquivo"] = atual["arquivo"]
                        if "duracao" in atual:
                            novo["duracao"] = atual["duracao"]
                    elif atual.get("arquivo"):
                        p = _dentro(pasta_arquivos(), atual["arquivo"])
                        if p:
                            _apagar_se_der(p)
                        novo.pop("duracao", None)
                est["memes"][mid] = novo
                n += 1
            _gravar_estado(est)
    return {"memes": n, "arquivos": n_arq}
