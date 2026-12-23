"""Rotas da Música (/api/musica): busca e download do áudio do YouTube, músicas livres, batida (BPM),
aviso de risco por canal e "Baixar o áudio (MP3)" de um vídeo ou corte. A lógica fica em musica_yt.py e ritmo.py."""
import os
import re
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Body
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from . import canais, config, musica_yt

router = APIRouter(prefix="/api/musica")

TIPOS = {".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".webm": "audio/webm", ".opus": "audio/ogg",
         ".ogg": "audio/ogg", ".oga": "audio/ogg", ".wav": "audio/wav", ".flac": "audio/flac", ".aac": "audio/aac"}


def _erro(status: int, msg: str):
    from .servidor import erro            # mesmo padrão de erro do resto do app (import aqui: evita import circular)
    erro(status, msg)


def _canal(canal: str) -> str:
    cfg = config.carregar()
    canal = (canal or canais.canal_padrao(cfg)).strip()
    if canal not in {c.get("id") for c in cfg.get("canais") or []}:
        _erro(404, "Canal não encontrado.")
    return canal


def _publica(f: dict) -> dict:
    """Faixa para a tela: sem o caminho do PC, com a URL para ouvir."""
    out = {k: v for k, v in f.items() if k not in ("arquivo", "codec")}
    arq = Path(f.get("arquivo") or "")
    out["arquivo_url"] = (f"/api/musica/arquivo/{f['id']}?v={int(arq.stat().st_mtime)}"
                          if f.get("estado") in ("pronto", "analisando") and arq.name and arq.is_file() else None)
    out["nome_arquivo"] = arq.name or None
    return out


def _cfg_musica(cfg: dict) -> dict:
    return {k: cfg.get(k) for k in ("musica_cortes", "musica_edicao", "musica_arquivo", "musica_pasta",
                                    "musica_lu_abaixo_voz")}


@router.get("")
def listar(canal: str = ""):
    canal = _canal(canal)
    faixas = [_publica(f) for f in musica_yt.listar()]
    return {"faixas": faixas, "aviso_aceito": musica_yt.aviso_aceito(canal), "canal": canal,
            "baixando": musica_yt.baixando(), "fontes_livres": musica_yt.FONTES_LIVRES,
            "pastas": {"livres": str(musica_yt.pasta("livres")), "youtube": str(musica_yt.pasta("youtube")),
                       "audios": str(musica_yt.pasta("audios"))},
            "config": _cfg_musica(config.carregar())}


@router.post("/aviso")
def aceitar_aviso(d: dict = Body(default={})):
    canal = _canal(str(d.get("canal") or ""))
    musica_yt.aceitar_aviso(canal)
    return {"ok": True, "canal": canal}


@router.get("/buscar")
async def buscar(q: str = ""):
    try:
        return {"resultados": await run_in_threadpool(musica_yt.buscar, q)}
    except ValueError as e:
        _erro(400, str(e))
    except ConnectionError as e:
        _erro(502, str(e))


@router.post("/previa")
async def previa(d: dict = Body(...)):
    vid = str(d.get("video_id") or "")
    try:
        dur = float(d.get("duracao") or 0) or None
    except (TypeError, ValueError):
        dur = None
    try:
        arq = await run_in_threadpool(musica_yt.previa, vid, dur)
    except ValueError as e:
        _erro(400, str(e))
    except ConnectionError as e:
        _erro(502, str(e))
    return {"url": f"/api/musica/previa/{quote(arq.name)}?v={int(arq.stat().st_mtime)}", "segundos": musica_yt.PREVIA_S}


@router.get("/previa/{nome}")
def arquivo_previa(nome: str):
    if not re.fullmatch(r"[\w\-]{6,20}\.\w{2,5}", nome or ""):
        _erro(404, "Trecho não encontrado.")
    arq = config.CACHE / "musica_previa" / nome
    if not arq.is_file():
        _erro(404, "Trecho não encontrado.")
    return FileResponse(arq, media_type=TIPOS.get(arq.suffix.lower(), "application/octet-stream"))


@router.post("/baixar")
def baixar(d: dict = Body(...)):
    canal = _canal(str(d.get("canal") or ""))
    if not musica_yt.aviso_aceito(canal):
        _erro(409, "Leia o aviso sobre direitos autorais e clique em \"Entendi\" antes de baixar.")
    try:
        dur = float(d.get("duracao") or 0) or None
    except (TypeError, ValueError):
        dur = None
    try:
        fid = musica_yt.baixar(str(d.get("video_id") or ""), str(d.get("titulo") or ""), str(d.get("autor") or ""),
                               dur)
    except ValueError as e:
        _erro(400, str(e))
    return {"id": fid}


@router.get("/arquivo/{fid}")
def arquivo(fid: str):
    f = musica_yt.faixa(fid)
    arq = Path((f or {}).get("arquivo") or "")
    if not f or not arq.name or not arq.is_file():
        _erro(404, "Música não encontrada.")
    return FileResponse(arq, media_type=TIPOS.get(arq.suffix.lower(), "application/octet-stream"))


@router.delete("/{fid}")
def apagar(fid: str):
    if not musica_yt.id_valido(fid):
        _erro(404, "Música não encontrada.")
    try:
        ok = musica_yt.apagar(fid)
    except RuntimeError as e:
        from .memes import ArquivoPreso
        if isinstance(e, ArquivoPreso):
            raise
        _erro(409, str(e))
    if not ok:
        _erro(404, "Música não encontrada.")
    return {"ok": True}


@router.post("/abrir_pasta")
def abrir_pasta(d: dict = Body(default={})):
    if d.get("id"):                    # 1.7.8: mostra o arquivo desta música no Explorador
        f = musica_yt.faixa(str(d["id"]))
        arq = Path(str((f or {}).get("arquivo") or ""))
        if not f or not arq.name or not arq.is_file():
            _erro(404, "O arquivo desta música não está mais na pasta.")
        from . import explorador
        explorador.mostrar(arq)
        return {"ok": True, "caminho": str(arq)}
    qual = str(d.get("qual") or "livres")
    if qual not in ("livres", "youtube", "audios"):
        _erro(400, "Pasta inválida.")
    p = musica_yt.pasta(qual)
    if os.name == "nt":
        os.startfile(str(p))   # noqa: S606 (só pastas do próprio app)
    return {"ok": True, "caminho": str(p)}


# ---------------------------------------------------------------- MP3 de um vídeo do lote ou de um corte pronto
def _origem_mp3(d: dict) -> tuple:
    from . import pipeline
    lote = str(d.get("lote") or "")
    if not re.fullmatch(r"[\w\-]+", lote) or not (config.LOTES / lote / "lote.json").exists():
        _erro(404, "Lote não encontrado.")
    if d.get("item_id"):
        plano = pipeline.ler(lote, "plano.json") or {}
        itens = [plano["edicao"]] if plano.get("modo") == "edicao" and plano.get("edicao") else plano.get("cortes") or []
        item = next((c for c in itens if c.get("id") == d["item_id"]), None)
        arq = Path(str((item or {}).get("arquivo") or ""))
        prontos = (config.LOTES / lote / "prontos").resolve()
        if not item or not arq.name or not arq.is_file() or arq.resolve().parent != prontos:
            _erro(404, "Esse corte ainda não foi gerado.")
        return arq, arq.stem
    vid = str(d.get("video") or "")
    dados = pipeline.ler(lote, "lote.json") or {}
    v = next((x for x in dados.get("videos") or [] if x.get("id") == vid), None)
    if not v or not Path(v.get("caminho") or "").is_file():
        _erro(404, "Vídeo não encontrado (foi apagado ou movido?).")
    return Path(v["caminho"]), f"{lote}_{vid}_{Path(v['caminho']).stem}"


@router.post("/extrair_audio")
async def extrair_audio(d: dict = Body(...)):
    origem, nome = _origem_mp3(d)
    try:
        arq = await run_in_threadpool(musica_yt.extrair_mp3, origem, nome)
    except (ValueError, FileNotFoundError) as e:
        _erro(400, str(e))
    except Exception as e:  # noqa: BLE001
        _erro(500, f"Não consegui extrair o áudio ({str(e).strip().splitlines()[-1][:120] if str(e) else e}).")
    return {"nome": arq.name, "caminho": str(arq), "tamanho": arq.stat().st_size,
            "url": f"/api/musica/audio/{quote(arq.name)}"}


@router.get("/audio/{nome}")
def baixar_audio(nome: str):
    # só um nome simples de .mp3 DENTRO da pasta de áudios (nada de "C:x.mp3", "..", UNC ou fluxo alternativo)
    import re as _re
    base = musica_yt.pasta("audios").resolve()
    if not _re.fullmatch(r"[^\\/:*?\"<>|\x00-\x1f]{1,200}\.mp3", nome) or nome.startswith(".") or ".." in nome:
        _erro(404, "Áudio não encontrado.")
    arq = (base / nome).resolve()
    if arq.parent != base or not arq.is_file():
        _erro(404, "Áudio não encontrado.")
    return FileResponse(arq, media_type="audio/mpeg", filename=arq.name)
