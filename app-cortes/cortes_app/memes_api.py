"""Rotas da Biblioteca de memes (/api/memes). A lógica fica em memes.py."""
import re
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, Body, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from . import memes

router = APIRouter(prefix="/api/memes")

LIMITE_UPLOAD = 500 * 1024 * 1024        # 500 MB (um meme enviado do PC)
LIMITE_IMPORTAR = 1024 ** 3              # 1 GB (zip com a biblioteca)
FOLGA_MULTIPART = 256 * 1024             # cabeçalhos do formulário + campos de texto


def limite_do_caminho(caminho: str) -> int | None:
    """Limite (bytes do corpo) dos POST com arquivo; o middleware do servidor recusa antes de ler o corpo."""
    if caminho.rstrip("/") == f"{router.prefix}/upload":
        return LIMITE_UPLOAD + FOLGA_MULTIPART
    if caminho.rstrip("/") == f"{router.prefix}/importar":
        return LIMITE_IMPORTAR + FOLGA_MULTIPART
    return None


def _erro(status: int, msg: str):
    from .servidor import erro            # mesmo padrão de erro do resto do app (import aqui: evita import circular)
    erro(status, msg)


def _id(mid: str) -> str:
    if not memes.id_valido(mid):
        _erro(404, "Meme não encontrado.")
    return mid


class _GrandeDemais(Exception):
    pass


def _msg_grande(limite: int) -> str:
    return f"Arquivo grande demais (máximo {limite // (1024 * 1024)} MB)."


async def _formulario(request: Request, limite: int):
    """Lê o formulário (multipart) contando os bytes que CHEGAM: passou do limite, para de receber na hora (nada de
    gravar 5 GB no TEMP para depois recusar). Vale também sem content-length (envio "chunked")."""
    from starlette.formparsers import MultiPartException, MultiPartParser
    teto = limite + FOLGA_MULTIPART
    cl = request.headers.get("content-length", "")
    if cl.isdigit() and int(cl) > teto:
        _erro(413, _msg_grande(limite))
    tipo = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if tipo != "multipart/form-data":
        _erro(400, "Envie o arquivo pelo formulário do app.")
    recebido = 0

    async def corpo():
        nonlocal recebido
        async for bloco in request.stream():
            recebido += len(bloco)
            if recebido > teto:
                raise _GrandeDemais
            yield bloco

    try:
        return await MultiPartParser(request.headers, corpo(), max_files=1, max_fields=20).parse()
    except _GrandeDemais:
        _erro(413, _msg_grande(limite))
    except MultiPartException as e:
        _erro(400, f"O envio veio estragado ({e.message}). Tente de novo.")


def _arquivo_do_form(form) -> UploadFile:
    arq = form.get("arquivo")
    if arq is None or isinstance(arq, str):
        _erro(400, "Escolha um arquivo para enviar.")
    return arq


def _texto(form, campo: str) -> str:
    v = form.get(campo, "")
    return v if isinstance(v, str) else ""


async def _salvar_upload(arquivo: UploadFile, limite: int, sufixo: str) -> Path:
    """Copia o envio em blocos para dados/memes/tmp, conferindo o limite A CADA BLOCO: passou, para na hora e apaga o
    pedaço já gravado. Qualquer outra falha (disco cheio, envio interrompido) também apaga o pedaço."""
    msg_grande = _msg_grande(limite)
    tam = getattr(arquivo, "size", None)
    if isinstance(tam, int) and tam > limite:                 # já se sabe o tamanho: nem começa a copiar
        await arquivo.close()
        _erro(413, msg_grande)
    tmp_dir = memes.pasta() / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    destino = tmp_dir / f"envio_{uuid.uuid4().hex[:10]}{sufixo}"
    total = 0
    try:
        with open(destino, "wb") as f:
            while True:
                bloco = await arquivo.read(4 * 1024 * 1024)
                if not bloco:
                    break
                total += len(bloco)
                if total > limite:
                    raise _GrandeDemais
                f.write(bloco)
    except _GrandeDemais:
        destino.unlink(missing_ok=True)
        _erro(413, msg_grande)
    except OSError as e:
        destino.unlink(missing_ok=True)
        _erro(507 if getattr(e, "errno", None) == 28 else 500,
              "Não consegui guardar o arquivo enviado: o disco D: está cheio." if getattr(e, "errno", None) == 28
              else f"Não consegui guardar o arquivo enviado ({e}).")
    except BaseException:
        destino.unlink(missing_ok=True)
        raise
    finally:
        try:
            await arquivo.close()                              # libera o temporário do próprio servidor
        except Exception:  # noqa: BLE001
            pass
    if total == 0:
        destino.unlink(missing_ok=True)
        _erro(400, "O arquivo veio vazio.")
    return destino


def _apagar_depois(p: Path):
    """Para o BackgroundTask: apagar sem estourar erro (no Windows o arquivo pode estar preso por um instante;
    o que sobrar é limpo na próxima abertura do app)."""
    def apagar():
        try:
            memes._apagar_se_der(p)
        except Exception:  # noqa: BLE001
            pass
    return apagar


@router.get("")
def lista():
    return memes.biblioteca()


@router.post("/baixar")
def baixar(d: dict = Body(default={})):
    """{ids: [...]} baixa (ou tenta de novo) esses; {todos: true} baixa todos que não estão "fora" e ainda não baixaram."""
    bib = memes.biblioteca()["memes"]
    por_id = {m["id"]: m for m in bib}
    if d.get("todos"):
        alvo = [m["id"] for m in bib if m["status"] != "fora" and not m["baixado"] and (m["url"] or m["origem"] == "arquivo")]
    else:
        ids = d.get("ids")
        if not isinstance(ids, list) or not ids:
            _erro(400, "Diga quais memes baixar.")
        alvo = []
        for mid in ids:
            m = por_id.get(str(mid))
            if not m:
                _erro(404, "Meme não encontrado.")
            if m["status"] == "fora":
                continue
            if m["baixado"] and not d.get("refazer"):
                continue
            alvo.append(m["id"])
    memes.limpar_erros(alvo)
    n = memes.enfileirar(alvo)
    return {"na_fila": n, "fila": memes.estado_fila()}


@router.post("/parar")
def parar():
    return {"tirados": memes.parar_fila(), "fila": memes.estado_fila()}


@router.post("")
def novo(d: dict = Body(...)):
    try:
        return memes.novo_por_link(d)
    except (TypeError, ValueError) as e:
        _erro(400, str(e) or "Confira os dados do meme.")


@router.post("/upload")
async def upload(request: Request):
    """Formulário: arquivo, nome, tags, tipo, inicio, fim."""
    form = await _formulario(request, LIMITE_UPLOAD)
    try:
        arquivo = _arquivo_do_form(form)
        nome, tags, tipo = _texto(form, "nome"), _texto(form, "tags"), _texto(form, "tipo")
        inicio, fim = _texto(form, "inicio"), _texto(form, "fim")
        sufixo = Path(arquivo.filename or "").suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,5}", sufixo or ""):
            sufixo = ""
        tmp = await _salvar_upload(arquivo, LIMITE_UPLOAD, sufixo)
    finally:
        await form.close()
    try:
        ini = float(inicio.replace(",", ".")) if inicio.strip() else None
        fim_v = float(fim.replace(",", ".")) if fim.strip() else None
    except ValueError:
        memes._apagar_se_der(tmp)
        _erro(400, "Confira os números do trecho (em segundos, ex.: 1,5).")
    try:
        return await run_in_threadpool(memes.novo_por_arquivo, tmp, arquivo.filename or "", nome, tags, tipo, ini, fim_v)
    except ValueError as e:
        _erro(400, str(e))
    except memes.ArquivoPreso as e:
        _erro(409, str(e))
    except RuntimeError as e:
        txt = str(e)
        if "Falha ao executar" in txt or "Invalid data" in txt:
            txt = "Não consegui abrir esse arquivo. Envie um áudio (MP3, M4A, WAV…), um vídeo (MP4…) ou uma imagem."
        _erro(400, txt)
    finally:
        memes._apagar_se_der(tmp)


@router.get("/exportar")
def exportar():
    tmp_dir = memes.pasta() / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    destino = tmp_dir / f"exportar_{uuid.uuid4().hex[:8]}.zip"
    try:
        memes.exportar(destino)                 # em qualquer erro, o exportar já apaga o zip pela metade
    except memes.ArquivoPreso as e:
        _erro(409, str(e))
    except OSError as e:
        _erro(507 if e.errno == 28 else 500, "Não consegui montar o arquivo: o disco D: está cheio." if e.errno == 28
              else f"Não consegui montar o arquivo ({e}).")
    except Exception as e:  # noqa: BLE001
        _erro(500, f"Não consegui montar o arquivo ({e}).")
    nome = f"memes_estudio_{time.strftime('%Y-%m-%d')}.zip"
    return FileResponse(destino, media_type="application/zip", filename=nome,
                        background=BackgroundTask(_apagar_depois(destino)))


@router.post("/importar")
async def importar(request: Request):
    """Formulário: arquivo (o .zip gerado em "Mandar memes")."""
    form = await _formulario(request, LIMITE_IMPORTAR)
    try:
        tmp = await _salvar_upload(_arquivo_do_form(form), LIMITE_IMPORTAR, ".zip")
    finally:
        await form.close()
    try:
        r = await run_in_threadpool(memes.importar, tmp)
    except ValueError as e:
        _erro(400, str(e))
    except memes.ArquivoPreso as e:
        _erro(409, str(e))
    finally:
        memes._apagar_se_der(tmp)
    return {**memes.biblioteca(), "importados": r["memes"], "arquivos": r["arquivos"]}


@router.put("/{mid}")
def editar(mid: str, d: dict = Body(...)):
    _id(mid)
    try:
        return memes.editar(mid, d)
    except KeyError:
        _erro(404, "Meme não encontrado.")
    except (TypeError, ValueError) as e:
        _erro(400, str(e) or "Confira os dados do meme.")


@router.delete("/{mid}")
def apagar(mid: str):
    _id(mid)
    try:
        return {"meme": memes.apagar(mid)}
    except KeyError:
        _erro(404, "Meme não encontrado.")


@router.get("/{mid}/arquivo")
def arquivo(mid: str, v: str = ""):
    p = memes.caminho_arquivo(_id(mid))
    if not p:
        _erro(404, "Este meme ainda não foi baixado.")
    return FileResponse(p, media_type=memes.MIME.get(p.suffix.lstrip(".").lower(), "application/octet-stream"),
                        headers={"Cache-Control": "private, max-age=3600"})


@router.get("/{mid}/original")
def original(mid: str):
    """Arquivo enviado do PC (para a prévia do "Ajustar trecho")."""
    p = memes.caminho_arquivo(_id(mid), original=True)
    if not p:
        _erro(404, "O arquivo original não está mais no PC.")
    import mimetypes
    tipo = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    return FileResponse(p, media_type=tipo)
