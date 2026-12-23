"""Lista de vídeos de uma pasta (com duração e miniatura) para o Estúdio escolher quais entram e em que ordem."""
import concurrent.futures as cf
import hashlib
import os
import threading
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from . import config, midia, pipeline

router = APIRouter(prefix="/api")

LIMITE = 500
_duracoes: dict = {}                      # (caminho, tamanho, mtime) -> (duração, em pé?) (None se o ffprobe falhou)
_trava_dur = threading.Lock()
_vagas_miniatura = threading.Semaphore(3)  # no máximo 3 ffmpeg de miniatura ao mesmo tempo


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _eh_video(p: Path) -> bool:
    # ".parcial" = cópia/junção pela metade; "._" = lixo do macOS em cartões e pendrives
    return p.suffix.lower() in pipeline.EXT_VIDEO and ".parcial" not in p.name and not p.name.startswith("._") and not pipeline._de_passagem(p)


def _caminho_valido(caminho: str) -> Path:
    caminho = (caminho or "").strip().strip('"')
    if not caminho:
        _erro(400, "Informe a pasta ou o arquivo de vídeo.")
    from .links_seguros import caminho_de_rede
    if caminho_de_rede(caminho):
        _erro(400, "Caminho de rede não é aceito. Copie os vídeos para uma pasta deste PC (no D:).")
    p = Path(caminho)
    if not p.is_absolute():
        _erro(400, "Use o caminho completo, começando pela letra do disco (ex.: D:\\Videos\\Meu canal).")
    if not p.exists():
        _erro(400, f"Não encontrei no PC: {caminho}")
    return p


def _medidas_px(p: Path, st: os.stat_result) -> tuple:
    """(duração, em pé?, largura, altura) do vídeo, com cache (ffprobe uma vez por arquivo/tamanho/data). Largura e
    altura já consideram a rotação (como aparece na tela)."""
    chave = (str(p), st.st_size, int(st.st_mtime))
    with _trava_dur:
        if chave in _duracoes:
            return _duracoes[chave]
    try:
        inf = midia.info(str(p))
        m = (round(inf.duracao, 1) or None, bool(getattr(inf, "vertical", False)),
             int(inf.largura or 0) or None, int(inf.altura or 0) or None)
    except Exception:
        m = (None, None, None, None)
    with _trava_dur:
        _duracoes[chave] = m
    return m


def _medidas(p: Path, st: os.stat_result) -> tuple:
    """(duração, em pé?) do vídeo, com cache. Em pé = mais alto que largo depois da rotação (1.6.3: o Estúdio esconde
    o enquadramento quando todos os vídeos já são em pé)."""
    return _medidas_px(p, st)[:2]


def medidas_px(caminho: str) -> tuple:
    """1.6.3: (largura, altura) em pixels de um vídeo do PC, pelo mesmo cache; (None, None) se não abrir."""
    try:
        p = Path(caminho)
        return _medidas_px(p, p.stat())[2:]
    except (OSError, TypeError, ValueError):
        return None, None


def _duracao(p: Path, st: os.stat_result):
    return _medidas(p, st)[0]


_gravados: dict = {}                      # a mesma chave das durações -> hora da gravação (None: o arquivo não diz)


def _gravado_em(p: Path, st: os.stat_result) -> str | None:
    chave = (str(p), st.st_size, int(st.st_mtime))
    if chave not in _gravados:
        _gravados[chave] = pipeline.hora_gravacao(str(p))
    return _gravados[chave]


@router.get("/pasta_videos")
def pasta_videos(caminho: str = ""):
    p = _caminho_valido(caminho)
    if p.is_dir():
        try:
            achados = [x for x in p.rglob("*") if _eh_video(x) and x.is_file()]
        except OSError as e:
            _erro(400, f"Não consegui ler essa pasta ({e}).")
    elif _eh_video(p):
        achados = [p]
    else:
        _erro(400, "Esse arquivo não é um vídeo (MP4, MOV, MKV…).")
    achados = [Path(c) for c in pipeline.ordem_natural(achados)][:LIMITE]

    def item(x: Path):
        try:
            st = x.stat()
        except OSError:
            return None
        dur, vertical = _medidas(x, st)
        return {"caminho": str(x), "nome": x.name, "tamanho": st.st_size, "duracao": dur, "vertical": vertical,
                "gravado_em": _gravado_em(x, st),          # 1.7.7: "Ordenar pela hora da gravação"
                "miniatura_url": f"/api/miniatura_video?caminho={quote(str(x), safe='')}&v={int(st.st_mtime)}"}

    with cf.ThreadPoolExecutor(8) as ex:          # ffprobe em paralelo: 25 vídeos em ~1 s
        itens = [i for i in ex.map(item, achados) if i]
    return itens


@router.get("/miniatura_video")
def miniatura_video(caminho: str = "", v: str = ""):
    from .links_seguros import caminho_de_rede
    p = Path((caminho or "").strip())
    if caminho_de_rede(caminho) or not p.is_absolute() or not _eh_video(p) or not p.is_file():
        _erro(404, "Vídeo não encontrado.")
    st = p.stat()
    nome = hashlib.sha1(f"{p}|{st.st_mtime}".encode("utf-8")).hexdigest()
    pasta = config.CACHE / "miniaturas"
    arq = pasta / f"{nome}.jpg"
    if not arq.exists():
        pasta.mkdir(parents=True, exist_ok=True)
        with _vagas_miniatura:
            if not arq.exists():
                dur = _duracao(p, st) or 0
                t = min(3.0, dur / 2) if dur else 0
                tmp = pasta / f"{nome}.parcial.jpg"
                try:
                    midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1",
                                 *midia.vf_com_sdr(p, "scale=320:-2"), "-q:v", "6", str(tmp)], timeout=60)
                    if not tmp.exists() or tmp.stat().st_size == 0:
                        raise RuntimeError("sem quadro")
                    tmp.replace(arq)
                except Exception:
                    tmp.unlink(missing_ok=True)
                    _erro(404, "Não consegui gerar a miniatura.")
    return FileResponse(arq, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})
