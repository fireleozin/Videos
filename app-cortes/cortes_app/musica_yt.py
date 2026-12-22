"""Músicas do app (1.5.0): buscar e baixar só o áudio do YouTube, músicas livres, batida (BPM) e a escolha por
lote/corte que o render usa. Tudo fica na pasta do app no D: (dados/musicas), nunca no GitHub.

Pastas (dentro de dados/musicas):
- youtube/  faixas baixadas do YouTube pelo app (risco de strike/direitos: a tela avisa, uma vez por canal);
- livres/   faixas que a usuária baixou da Biblioteca de Áudio do YouTube ou do Pixabay Music (sem risco);
- audios/   MP3 extraídos de vídeos e cortes ("Baixar o áudio").
O índice das faixas do YouTube fica em biblioteca.json; as livres são lidas da pasta (o que ela puser ali vale).

Escolha da música (plano do lote, gravado pela revisão):
- plano.musica = {modo: "config"|"nenhuma"|"faixa", faixa: id, ritmo: bool, volume: "baixo"|"medio"|"alto"}
  "config" (padrão) = como sempre: Configurações › Edição (música ligada/desligada, arquivo ou pasta).
- Corte.musica (e plano.edicao.musica) = {modo: "lote"|"nenhuma"|"faixa", faixa: id}; "lote" (padrão) segue o lote.
`cfg_do_corte` traduz isso para as chaves que o render já entende (musica_cortes, musica_arquivo, ...).
"""
import hashlib
import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from . import config, midia, ritmo

EXT_AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".webm"}
CODECS_OK = {"aac", "mp3", "opus", "vorbis", "flac", "pcm_s16le", "pcm_s24le", "pcm_f32le", "alac"}
FORMATOS_OK = {"mov,mp4,m4a,3gp,3g2,mj2", "matroska,webm", "mp3", "ogg", "wav", "flac", "aac"}
MAX_DURACAO = 20 * 60          # faixa de até 20 min (mixes de 1 h ocupam disco e não servem num corte)
MAX_BYTES = 80 * 1024 * 1024
PREVIA_S = 20
LIMITE_BUSCA = 10
ID_YT = re.compile(r"^[\w\-]{6,20}$")
ID_FAIXA = re.compile(r"^(yt|lv)_[\w\-]{4,40}$")
VOLUMES = {"baixo": 22, "medio": 18, "alto": 14}        # LU abaixo da voz enquanto ele fala

FONTES_LIVRES = [
    {"id": "yt_audio_library", "nome": "Biblioteca de Áudio do YouTube",
     "url": "https://www.youtube.com/audiolibrary",
     "descricao": "Grátis para usar em vídeos do YouTube, sem strike. Algumas pedem crédito na descrição "
                  "(aparece o ícone de atribuição ao lado da faixa).",
     "passos": ["Abra o YouTube Studio, com a conta do canal aberta › Biblioteca de áudio.",
                "Filtre por gênero, humor ou duração e clique em Baixar.",
                "Mova o arquivo baixado para a pasta Músicas livres do app (botão Abrir pasta).",
                "Se a faixa pedir atribuição, copie o texto de crédito para a descrição do vídeo."]},
    {"id": "pixabay_music", "nome": "Pixabay Music",
     "url": "https://pixabay.com/music/",
     "descricao": "Músicas livres de royalties para uso comercial, sem precisar dar crédito. Vale para TikTok, "
                  "Reels, Shorts e YouTube.",
     "passos": ["Abra pixabay.com/music e procure pelo clima (ex.: \"upbeat\", \"lofi\", \"funk\").",
                "Clique em Download (precisa de conta grátis).",
                "Mova o arquivo para a pasta Músicas livres do app.",
                "Guarde o nome do autor: se alguém reclamar, o certificado fica na página da faixa."]},
]


# ---------------------------------------------------------------- pastas e índice
def pasta(qual: str = "") -> Path:
    base = config.DADOS / "musicas"
    p = base / qual if qual else base
    p.mkdir(parents=True, exist_ok=True)
    return p


def _arq_indice() -> Path:
    return pasta() / "biblioteca.json"


def _arq_avisos() -> Path:
    return pasta() / "avisos.json"


_trava = threading.Lock()
_estado: dict = {}             # id -> {estado, progresso, erro} dos downloads em andamento (memória)
_threads: dict = {}


def _ler_indice() -> dict:
    try:
        d = json.loads(_arq_indice().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar_indice(d: dict) -> None:
    config.gravar_atomico(_arq_indice(), json.dumps(d, ensure_ascii=False, indent=1))


def id_valido(fid: str) -> bool:
    return bool(ID_FAIXA.match(str(fid or "")))


def _id_livre(nome: str) -> str:
    return "lv_" + hashlib.sha1(nome.encode("utf-8")).hexdigest()[:12]


def _eh_audio(p: Path) -> bool:
    return (p.is_file() and p.suffix.lower() in EXT_AUDIO and not p.name.startswith(("._", "."))
            and ".parcial" not in p.name)


# ---------------------------------------------------------------- aviso de risco (uma vez por canal)
def aviso_aceito(canal: str) -> bool:
    try:
        d = json.loads(_arq_avisos().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(isinstance(d, dict) and d.get(str(canal or "")))


def aceitar_aviso(canal: str) -> None:
    with _trava:
        try:
            d = json.loads(_arq_avisos().read_text(encoding="utf-8"))
            d = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            d = {}
        d[str(canal or "")] = int(time.time())
        config.gravar_atomico(_arq_avisos(), json.dumps(d, ensure_ascii=False))


# ---------------------------------------------------------------- conferência do arquivo (ffprobe)
def conferir_audio(caminho: Path) -> dict:
    """Confere com o ffprobe que o arquivo é SÓ áudio de verdade (não importa a extensão): formato e codec
    conhecidos, sem trilha de vídeo (capa de álbum é aceita), duração razoável. Devolve {duracao, codec, formato};
    levanta ValueError com o motivo em português."""
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                         str(caminho)], timeout=30)
        d = json.loads(r.stdout or b"{}")
    except Exception as e:  # noqa: BLE001
        linhas = [ln.strip() for ln in str(e).splitlines() if ln.strip()]
        raise ValueError(f"o arquivo não abriu como áudio ({(linhas[-1] if linhas else type(e).__name__)[:80]})")
    sts = d.get("streams") or []
    fmt = (d.get("format") or {}).get("format_name") or ""
    audios = [s for s in sts if s.get("codec_type") == "audio"]
    videos = [s for s in sts if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")]
    if not audios:
        raise ValueError("o arquivo não tem som")
    if videos:
        raise ValueError("o arquivo tem imagem de vídeo (esperava só o áudio)")
    if fmt not in FORMATOS_OK:
        raise ValueError(f"formato de arquivo inesperado ({fmt or 'desconhecido'})")
    codec = audios[0].get("codec_name") or ""
    if codec not in CODECS_OK:
        raise ValueError(f"codec de áudio inesperado ({codec or 'desconhecido'})")
    try:
        dur = float((d.get("format") or {}).get("duration") or audios[0].get("duration") or 0)
    except (TypeError, ValueError):
        dur = 0.0
    if dur < 5:
        raise ValueError("a faixa tem menos de 5 segundos")
    if dur > MAX_DURACAO + 30:
        raise ValueError("a faixa passa de 20 minutos")
    return {"duracao": round(dur, 2), "codec": codec, "formato": fmt}


# ---------------------------------------------------------------- lista de faixas
def _faixa_livre(p: Path) -> dict:
    st = p.stat()
    info = ritmo.em_cache(str(p)) or {}
    return {"id": _id_livre(p.name), "origem": "livre", "titulo": p.stem.replace("_", " ")[:120], "autor": "",
            "url_origem": "", "duracao": info.get("duracao") or None, "arquivo": str(p), "tamanho": st.st_size,
            "bpm": info.get("bpm"), "confianca": info.get("confianca"), "estado": "pronto" if info else "analisando",
            "progresso": None, "erro": "", "criado": int(st.st_mtime), "risco": False, "miniatura_url": None}


def listar() -> list:
    """Faixas do YouTube (índice) + livres (pasta), as mais novas primeiro. Faixa sem BPM ainda entra para
    análise em segundo plano."""
    out = []
    with _trava:
        ind = _ler_indice()
        andamento = {k: dict(v) for k, v in _estado.items()}
    for fid, f in ind.items():
        f = dict(f, id=fid)
        arq = Path(f.get("arquivo") or "")
        if fid in andamento:
            f.update(andamento[fid], _ocupada=True)
        elif f.get("estado") == "baixando":      # o app fechou no meio do download
            if arq.name and arq.is_file():
                f.update(estado="pronto", progresso=None)
            else:
                f.update(estado="erro", progresso=None, erro="O app foi fechado durante o download. Baixe de novo.")
        if fid in andamento or f.get("estado") == "erro":
            pass
        elif not arq.name or not arq.is_file():
            f.update(estado="erro", erro="O arquivo sumiu da pasta. Baixe de novo ou apague da lista.")
        elif f.get("bpm") is None and f.get("estado") == "pronto" and not ritmo.em_cache(str(arq)):
            f["estado"] = "analisando"
        f["risco"] = True
        out.append(f)
    for p in sorted(pasta("livres").iterdir(), key=lambda x: x.name.lower()):
        if _eh_audio(p):
            try:
                out.append(_faixa_livre(p))
            except OSError:
                continue
    falta = [f for f in out if f.get("estado") == "analisando" and not f.pop("_ocupada", False)]
    for f in out:
        f.pop("_ocupada", None)
    if falta:
        _analisar_em_fundo([f["arquivo"] for f in falta])
    out.sort(key=lambda f: -(f.get("criado") or 0))
    return out


def faixa(fid: str) -> dict | None:
    if not id_valido(fid):
        return None
    if fid.startswith("yt_"):
        with _trava:
            f = _ler_indice().get(fid)
        return dict(f, id=fid, risco=True) if f else None
    for p in pasta("livres").iterdir():
        if _eh_audio(p) and _id_livre(p.name) == fid:
            return _faixa_livre(p)
    return None


_analisando: set = set()


def _analisar_em_fundo(arquivos: list) -> None:
    novos = [a for a in arquivos if a not in _analisando]
    if not novos:
        return
    _analisando.update(novos)

    def trabalhar():
        for a in novos:
            try:
                d = ritmo.analisar(a)
                _gravar_ritmo(a, d)
            finally:
                _analisando.discard(a)
    threading.Thread(target=trabalhar, name="musica-ritmo", daemon=True).start()


def _gravar_ritmo(arquivo: str, d: dict) -> None:
    with _trava:
        ind = _ler_indice()
        mudou = False
        for f in ind.values():
            if f.get("arquivo") == arquivo:
                f["bpm"], f["confianca"] = d.get("bpm"), d.get("confianca")
                if d.get("duracao"):
                    f["duracao"] = d["duracao"]
                mudou = True
        if mudou:
            _gravar_indice(ind)


def apagar(fid: str) -> bool:
    f = faixa(fid)
    if not f:
        return False
    if cancelar(fid):                    # ainda baixando: cancela (o trabalho tira a faixa da lista)
        return True
    arq = Path(f.get("arquivo") or "")
    base = pasta("youtube" if fid.startswith("yt_") else "livres").resolve()
    if arq.name and arq.exists():
        if arq.resolve().parent != base:
            raise RuntimeError("Arquivo fora da pasta de músicas do app.")
        try:
            arq.unlink()
        except PermissionError:
            from .memes import ArquivoPreso
            raise ArquivoPreso("A música está aberta (tocando na tela ou em outro programa). Pare e tente de novo.")
    if fid.startswith("yt_"):
        with _trava:
            ind = _ler_indice()
            ind.pop(fid, None)
            _gravar_indice(ind)
    return True


# ---------------------------------------------------------------- YouTube: busca, trecho e download
def _yt(args: list, timeout: int) -> tuple:
    from . import memes
    return memes._rodar_yt(args, timeout=timeout)


def _base_yt() -> list:
    return ["--no-playlist", "--no-warnings", "--cache-dir", str(config.CACHE / "yt-dlp")]


def buscar(q: str) -> list:
    """Busca pelo nome no YouTube (ytsearch do yt-dlp, sem baixar nada). Devolve até 10 resultados."""
    q = re.sub(r"\s+", " ", str(q or "")).strip()[:100]
    if len(q) < 2:
        raise ValueError("Escreva o nome da música (pelo menos 2 letras).")
    codigo, texto = _yt(_base_yt() + ["--flat-playlist", "-J", "--", f"ytsearch{LIMITE_BUSCA}:{q}"], timeout=60)
    if codigo != 0:
        from . import memes
        if "tempo esgotado" in texto:
            raise ConnectionError("A busca demorou demais. Confira a internet e tente de novo.")
        if any(k in texto.lower() for k in memes._PEDE_LOGIN):
            raise ConnectionError("O YouTube pediu verificação. Em Configurações › Downloads, escolha o navegador "
                                  "em que a sua conta está aberta e tente de novo.")
        raise ConnectionError("Não consegui buscar no YouTube agora. Confira a internet e tente de novo.")
    ini = texto.find("{")
    try:
        d = json.loads(texto[ini:texto.rfind("}") + 1]) if ini >= 0 else {}
    except ValueError:
        d = {}
    with _trava:
        ind = _ler_indice()
    out = []
    for e in d.get("entries") or []:
        vid = str(e.get("id") or "")
        if not ID_YT.match(vid):
            continue
        try:
            dur = float(e.get("duration") or 0) or None
        except (TypeError, ValueError):
            dur = None
        out.append({"video_id": vid, "titulo": str(e.get("title") or "")[:160],
                    "autor": str(e.get("channel") or e.get("uploader") or "")[:80], "duracao": dur,
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "miniatura_url": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
                    "baixada": f"yt_{vid}" in ind, "longa": bool(dur and dur > MAX_DURACAO),
                    "ao_vivo": bool(e.get("live_status") in ("is_live", "is_upcoming"))})
    return out


def _tentar_yt(args_base: list, url: str, timeout: int, destino: Path, padrao: str) -> Path:
    """Roda o yt-dlp (sem login; depois com o login do navegador se o site pedir) e devolve o arquivo baixado."""
    from . import memes
    texto = ""
    for extra in memes._tentativas_login():
        for velho in destino.glob(padrao):
            velho.unlink(missing_ok=True)
        codigo, texto = _yt(args_base + extra + ["--", url], timeout=timeout)
        achados = [p for p in destino.glob(padrao) if not p.name.endswith((".part", ".ytdl"))]
        if codigo == 0 and achados:
            return achados[0]
        if memes._link_morto(texto) or not any(k in texto.lower() for k in memes._PEDE_LOGIN):
            break
    baixo = texto.lower()
    if memes._link_morto(texto):
        raise ConnectionError("Esse vídeo saiu do YouTube (removido ou privado).")
    if any(k in baixo for k in memes._PEDE_LOGIN):
        raise ConnectionError("O YouTube pediu login ou verificação. Em Configurações › Downloads, escolha o "
                              "navegador em que a sua conta está aberta e tente de novo.")
    if "tempo esgotado" in baixo:
        raise ConnectionError("Demorou demais. Confira a internet e tente de novo.")
    raise ConnectionError("Não consegui baixar agora. Confira a internet e tente de novo.")


def previa(video_id: str, duracao: float | None = None) -> Path:
    """Trecho de ~20 s (só o áudio) para ouvir antes de baixar: pega do meio do começo da música (30 s ou 1/4)."""
    if not ID_YT.match(str(video_id or "")):
        raise ValueError("Música inválida.")
    destino = config.CACHE / "musica_previa"
    destino.mkdir(parents=True, exist_ok=True)
    pronto = next((p for p in destino.glob(f"{video_id}.*") if not p.name.endswith((".part", ".ytdl"))), None)
    if pronto and pronto.stat().st_size > 1000:
        return pronto
    ini = 30.0
    if duracao and duracao > 0:
        ini = max(0.0, min(30.0, duracao / 4, duracao - PREVIA_S))
    tmp = destino / f"tmp_{video_id}_{uuid.uuid4().hex[:6]}"
    tmp.mkdir()
    try:
        args = _base_yt() + ["--retries", "2", "-f", "ba[ext=m4a]/ba", "--download-sections",
                             f"*{ini:.0f}-{ini + PREVIA_S:.0f}", "-o", str(tmp / "previa.%(ext)s")]
        arq = _tentar_yt(args, f"https://www.youtube.com/watch?v={video_id}", 120, tmp, "previa.*")
        try:
            conferir_audio_curto(arq)
        except ValueError as e:
            raise ConnectionError(f"O trecho baixado não é um áudio válido ({e}).")
        final = destino / f"{video_id}{arq.suffix.lower()}"
        os.replace(arq, final)
        _limpar_previas(destino)
        return final
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def conferir_audio_curto(caminho: Path) -> None:
    """Como conferir_audio, mas para o trecho da prévia (dura ~20 s)."""
    r = midia.rodar([midia.FFPROBE, "-v", "error", "-print_format", "json", "-show_streams", str(caminho)],
                    timeout=30)
    sts = json.loads(r.stdout or b"{}").get("streams") or []
    if not any(s.get("codec_type") == "audio" for s in sts):
        raise ValueError("sem som")
    if any(s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic") for s in sts):
        raise ValueError("veio com vídeo")


def _limpar_previas(destino: Path, manter: int = 40) -> None:
    arqs = sorted((p for p in destino.iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in arqs[manter:]:
        try:
            p.unlink()
        except OSError:
            pass


def baixar(video_id: str, titulo: str = "", autor: str = "", duracao: float | None = None) -> str:
    """Começa a baixar só o áudio em segundo plano. Devolve o id da faixa ("yt_<id>")."""
    if not ID_YT.match(str(video_id or "")):
        raise ValueError("Música inválida.")
    if duracao and duracao > MAX_DURACAO:
        raise ValueError("Essa faixa passa de 20 minutos (mix ou live). Escolha a música sozinha.")
    fid = f"yt_{video_id}"
    for velha in pasta("youtube").glob(".tmp_*"):      # sobra de um download interrompido (app fechado)
        try:
            if velha.is_dir() and time.time() - velha.stat().st_mtime > 2 * 3600:
                shutil.rmtree(velha, ignore_errors=True)
        except OSError:
            pass
    with _trava:
        ind = _ler_indice()
        if fid in _estado:
            return fid
        if fid in ind and Path(ind[fid].get("arquivo") or "").is_file():
            return fid
        ind[fid] = {"origem": "youtube", "titulo": (titulo or video_id)[:160], "autor": (autor or "")[:80],
                    "url_origem": f"https://www.youtube.com/watch?v={video_id}", "duracao": duracao,
                    "arquivo": "", "tamanho": 0, "bpm": None, "confianca": None, "estado": "baixando",
                    "progresso": 0.0, "erro": "", "criado": int(time.time()),
                    "miniatura_url": f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"}
        _gravar_indice(ind)
        _estado[fid] = {"estado": "baixando", "progresso": 0.0, "erro": ""}
    t = threading.Thread(target=_baixar_trabalho, args=(fid, video_id), name=f"musica-{fid}", daemon=True)
    _threads[fid] = t
    t.start()
    return fid


TEMPO_DOWNLOAD = 15 * 60.0          # uma faixa de até 20 min baixa em bem menos que isso; travou = para


class _Cancelado(Exception):
    pass


def cancelar(fid: str) -> bool:
    """Para o download em andamento dessa faixa (o yt-dlp é encerrado e a faixa sai da lista)."""
    with _trava:
        if fid not in _estado:
            return False
        _estado[fid]["cancelar"] = True
        return True


def _baixar_trabalho(fid: str, video_id: str) -> None:
    from .pipeline import _rodar_ytdlp           # mesmo yt-dlp do resto do app (progresso pela saída)
    tmp = pasta("youtube") / f".tmp_{video_id}_{uuid.uuid4().hex[:6]}"
    tmp.mkdir()
    erro_msg = ""
    try:
        def prog(p, _txt):
            with _trava:
                if fid in _estado:
                    _estado[fid]["progresso"] = round(min(max(p, 0.0), 1.0) * 0.9, 3)
        from . import memes
        args = _base_yt() + ["--newline", "--retries", "3", "--fragment-retries", "5", "-f", "ba[ext=m4a]/ba",
                             "--max-filesize", str(MAX_BYTES), "--match-filter", f"duration<{MAX_DURACAO}",
                             "-o", str(tmp / "faixa.%(ext)s")]
        url = f"https://www.youtube.com/watch?v={video_id}"
        arq = None
        texto = ""
        for extra in memes._tentativas_login():
            codigo, ultimas = _rodar_ytdlp(args + extra + ["--", url], prog, timeout=TEMPO_DOWNLOAD,
                                           cancelar=lambda: bool(_estado.get(fid, {}).get("cancelar")))
            texto = "\n".join(ultimas)
            if "ERROR: cancelado" in texto:
                raise _Cancelado()
            if "ERROR: tempo esgotado" in texto:
                raise ConnectionError("O download demorou demais e foi interrompido. Confira a internet e tente de novo.")
            achados = [p for p in tmp.glob("faixa.*") if not p.name.endswith((".part", ".ytdl"))]
            if codigo == 0 and achados:
                arq = achados[0]
                break
            if memes._link_morto(texto) or not any(k in texto.lower() for k in memes._PEDE_LOGIN):
                break
        if arq is None:
            baixo = texto.lower()
            if "does not pass filter" in baixo or "max-filesize" in baixo or "larger than max" in baixo:
                raise ConnectionError("A faixa é longa ou grande demais (máximo 20 min).")
            if memes._link_morto(texto):
                raise ConnectionError("Esse vídeo saiu do YouTube (removido ou privado).")
            if any(k in baixo for k in memes._PEDE_LOGIN):
                raise ConnectionError("O YouTube pediu login ou verificação. Em Configurações › Downloads, escolha "
                                      "o navegador em que a sua conta está aberta e tente de novo.")
            raise ConnectionError("Não consegui baixar agora. Confira a internet e tente de novo.")
        info = conferir_audio(arq)                 # tipo de verdade pelo ffprobe (não pela extensão)
        ext = {"mov,mp4,m4a,3gp,3g2,mj2": ".m4a", "matroska,webm": ".webm", "mp3": ".mp3", "ogg": ".ogg"}.get(
            info["formato"], arq.suffix.lower())
        final = pasta("youtube") / f"{video_id}{ext}"
        os.replace(arq, final)
        with _trava:
            _estado[fid] = {"estado": "analisando", "progresso": 0.95, "erro": ""}
            ind = _ler_indice()
            if fid in ind:
                ind[fid].update(arquivo=str(final), tamanho=final.stat().st_size, duracao=info["duracao"],
                                codec=info["codec"])
                _gravar_indice(ind)
        d = ritmo.analisar(str(final))
        with _trava:
            ind = _ler_indice()
            if fid in ind:
                ind[fid].update(bpm=d.get("bpm"), confianca=d.get("confianca"), estado="pronto", progresso=None,
                                erro="")
                _gravar_indice(ind)
    except _Cancelado:                              # a pessoa apagou enquanto baixava: some da lista
        with _trava:
            ind = _ler_indice()
            if ind.pop(fid, None) is not None:
                _gravar_indice(ind)
    except Exception as e:  # noqa: BLE001
        erro_msg = str(e) if isinstance(e, (ConnectionError, ValueError)) else f"Erro inesperado: {e}"
        if isinstance(e, ValueError):
            erro_msg = f"O arquivo baixado não passou na conferência: {e}. Nada foi guardado."
        with _trava:
            ind = _ler_indice()
            if fid in ind:
                ind[fid].update(estado="erro", erro=erro_msg[:300], progresso=None)
                _gravar_indice(ind)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        with _trava:
            _estado.pop(fid, None)
            _threads.pop(fid, None)


def baixando() -> int:
    with _trava:
        return len(_estado)


# ---------------------------------------------------------------- escolha da música no render
def _plano_musica(plano: dict | None) -> dict:
    m = (plano or {}).get("musica")
    return m if isinstance(m, dict) else {}


def cfg_do_corte(cfg: dict, corte: dict, plano: dict | None) -> dict:
    """Configuração do render deste corte com a música escolhida na revisão (lote e corte). Sem escolha nenhuma,
    devolve a mesma configuração (comportamento de antes: Configurações › Edição)."""
    lote_m = _plano_musica(plano)
    corte_m = corte.get("musica") if isinstance(corte.get("musica"), dict) else {}
    modo_c = str(corte_m.get("modo") or "lote")
    if modo_c == "lote" and not lote_m:
        return cfg
    novo = dict(cfg)
    if modo_c == "nenhuma":
        escolha = {"modo": "nenhuma"}
    elif modo_c == "faixa":
        escolha = {"modo": "faixa", "faixa": corte_m.get("faixa")}
    else:
        escolha = {"modo": str(lote_m.get("modo") or "config"), "faixa": lote_m.get("faixa")}
    if escolha["modo"] == "nenhuma":
        novo["musica_cortes"] = novo["musica_edicao"] = False
    elif escolha["modo"] == "faixa":
        f = faixa(str(escolha.get("faixa") or ""))
        arq = (f or {}).get("arquivo") or ""
        if arq and Path(arq).is_file():
            novo.update(musica_cortes=True, musica_edicao=True, musica_arquivo=arq, musica_pasta="")
        else:                                       # faixa apagada: sai sem música (a revisão mostra o aviso)
            novo["musica_cortes"] = novo["musica_edicao"] = False
            novo["musica_faltando"] = str(escolha.get("faixa") or "")
    ritmo_lig = corte_m.get("ritmo") if isinstance(corte_m.get("ritmo"), bool) else lote_m.get("ritmo")
    novo["musica_ritmo"] = bool(ritmo_lig)
    vol = str(lote_m.get("volume") or "")
    if vol in VOLUMES:
        novo["musica_lu_abaixo_voz"] = VOLUMES[vol]
    try:                                            # 1.6.1 (M1): ajuste fino em % por cima do nível
        novo["musica_ajuste_pct"] = min(max(float(lote_m.get("ajuste") or 0), -50.0), 100.0)
    except (TypeError, ValueError):
        novo["musica_ajuste_pct"] = 0.0
    return novo


# ---------------------------------------------------------------- MP3 de um vídeo ou corte (D6)
def extrair_mp3(origem: Path, nome: str) -> Path:
    """Extrai o áudio do vídeo em MP3 (192 kbps) para dados/musicas/audios/<nome>.mp3."""
    if not origem.is_file():
        raise FileNotFoundError("Vídeo não encontrado.")
    try:
        tem_som = midia.info(str(origem)).tem_audio
    except Exception:  # noqa: BLE001
        tem_som = True
    if not tem_som:
        raise ValueError("Esse vídeo não tem som.")
    limpo = re.sub(r"[^\w\-]+", "_", nome, flags=re.UNICODE).strip("_")[:80] or "audio"
    destino = pasta("audios") / f"{limpo}.mp3"
    tmp = destino.with_name(f"{limpo}.parcial.mp3")
    try:
        midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-i", str(origem), "-vn", "-map", "0:a:0",
                     "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "48000", str(tmp)], timeout=1800)
        if not tmp.exists() or tmp.stat().st_size < 1000:
            raise RuntimeError("O MP3 saiu vazio.")
        os.replace(tmp, destino)
    finally:
        tmp.unlink(missing_ok=True)
    return destino
