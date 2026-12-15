"""Rotas dos efeitos prontos (/api/efeitos_prontos), das animações do app (/api/animacoes) e da logo própria
(/api/aparencia/logo). A lógica fica em efeitos_prontos.py, animacoes.py e extras_corte.py."""
import io
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, Body, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from . import animacoes, config, efeitos_prontos, extras_corte
from .memes_api import _arquivo_do_form, _formulario, _texto

router = APIRouter()

LIMITE_PACK = 2 * 1024 ** 3            # 2 GB (o .zip do pack)
LIMITE_LOGO = 10 * 1024 * 1024         # 10 MB
MIME = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
        ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg", ".m4a": "audio/mp4",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def _erro(status: int, msg: str):
    from .servidor import erro
    erro(status, msg)


def _id(eid: str) -> str:
    if not efeitos_prontos.id_valido(eid):
        _erro(404, "Efeito não encontrado.")
    return eid


async def _salvar(arquivo, limite: int, sufixo: str) -> Path:
    """Copia o envio em blocos para o tmp dos efeitos, conferindo o limite a cada bloco."""
    tmp_dir = efeitos_prontos._pasta_tmp()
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
                    raise OverflowError
                f.write(bloco)
    except OverflowError:
        destino.unlink(missing_ok=True)
        _erro(413, f"Arquivo grande demais (máximo {limite // (1024 * 1024)} MB).")
    except OSError as e:
        destino.unlink(missing_ok=True)
        _erro(507 if getattr(e, "errno", None) == 28 else 500,
              "Não consegui guardar o arquivo: o disco D: está cheio." if getattr(e, "errno", None) == 28
              else f"Não consegui guardar o arquivo ({e}).")
    finally:
        try:
            await arquivo.close()
        except Exception:  # noqa: BLE001
            pass
    if total == 0:
        destino.unlink(missing_ok=True)
        _erro(400, "O arquivo veio vazio.")
    return destino


# ---------------------------------------------------------------- efeitos prontos
@router.get("/api/efeitos_prontos")
def lista():
    return efeitos_prontos.biblioteca()


@router.post("/api/efeitos_prontos/baixar")
def baixar(d: dict = Body(default={})):
    """{ids: [...]} | {categoria: "sons"} | {todos: true}: baixa (ou tenta de novo) os itens da lista oficial."""
    bib = efeitos_prontos.itens()
    da_lista = [i for i in bib if not i["proprio"]]
    if d.get("todos") or d.get("categoria"):
        cat = d.get("categoria")
        if cat and cat not in efeitos_prontos.CATEGORIAS:
            _erro(400, "Categoria inválida.")
        alvo = [i["id"] for i in da_lista if i["status"] != "fora" and not i["baixado"] and (not cat or i["categoria"] == cat)]
    else:
        ids = d.get("ids")
        if not isinstance(ids, list) or not ids:
            _erro(400, "Diga quais efeitos baixar.")
        por_id = {i["id"]: i for i in da_lista}
        alvo = []
        for eid in ids:
            i = por_id.get(str(eid))
            if not i:
                _erro(404, "Efeito não encontrado.")
            if i["status"] == "fora" or (i["baixado"] and not d.get("refazer")):
                continue
            alvo.append(i["id"])
    efeitos_prontos.limpar_erros(alvo)
    n = efeitos_prontos.enfileirar(alvo)
    return {"na_fila": n, "fila": efeitos_prontos.estado_fila()}


@router.post("/api/efeitos_prontos/parar")
def parar():
    return {"tirados": efeitos_prontos.parar_fila(), "fila": efeitos_prontos.estado_fila()}


@router.post("/api/efeitos_prontos/importar")
async def importar(request: Request):
    """Formulário: arquivo (.zip do pack) e nome (opcional)."""
    form = await _formulario(request, LIMITE_PACK)
    try:
        arq = _arquivo_do_form(form)
        nome = _texto(form, "nome") or Path(arq.filename or "pack").stem
        if Path(arq.filename or "").suffix.lower() != ".zip":
            await arq.close()
            _erro(400, "Envie o pack como um arquivo .zip (ou escolha uma pasta).")
        tmp = await _salvar(arq, LIMITE_PACK, ".zip")
    finally:
        await form.close()
    try:
        rel = await run_in_threadpool(efeitos_prontos.importar_zip, tmp, nome)
    except ValueError as e:
        _erro(400, str(e))
    finally:
        efeitos_prontos._apagar_se_der(tmp)
    return {**efeitos_prontos.biblioteca(), "relatorio": rel}


@router.post("/api/efeitos_prontos/importar_pasta")
async def importar_pasta(d: dict = Body(...)):
    """{caminho}: uma pasta deste PC com os arquivos do pack."""
    try:
        rel = await run_in_threadpool(efeitos_prontos.importar_pasta, str(d.get("caminho") or ""))
    except ValueError as e:
        _erro(400, str(e))
    return {**efeitos_prontos.biblioteca(), "relatorio": rel}


@router.put("/api/efeitos_prontos/{eid}")
def editar(eid: str, d: dict = Body(...)):
    _id(eid)
    try:
        return efeitos_prontos.editar(eid, d)
    except KeyError:
        _erro(404, "Efeito não encontrado.")
    except (TypeError, ValueError) as e:
        _erro(400, str(e) or "Confira os dados do efeito.")


@router.delete("/api/efeitos_prontos/{eid}")
def apagar(eid: str):
    _id(eid)
    try:
        return {"item": efeitos_prontos.apagar(eid)}
    except KeyError:
        _erro(404, "Efeito não encontrado.")


@router.get("/api/efeitos_prontos/{eid}/arquivo")
def arquivo(eid: str, v: str = ""):
    p = efeitos_prontos.caminho_arquivo(_id(eid))
    if not p:
        _erro(404, "Este efeito ainda não foi baixado.")
    return FileResponse(p, media_type=MIME.get(p.suffix.lower(), "application/octet-stream"),
                        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})


# ---------------------------------------------------------------- animações do app
@router.get("/api/animacoes")
def lista_animacoes():
    return [{k: a[k] for k in ("id", "nome", "descricao", "auto", "dur", "alvo", "lugar", "valor")}
            for a in animacoes.CATALOGO]


@router.get("/api/animacoes/{aid}/previa.mp4")
def previa_animacao(aid: str, valor: float | None = None, x_pct: float | None = None, y_pct: float | None = None,
                    lugar: str | None = None):
    if aid not in animacoes.POR_ID:
        _erro(404, "Animação não encontrada.")
    p = {}
    if valor is not None and 0 < valor < 1e9:
        p["valor"] = round(valor, 2)
    if x_pct is not None:
        p["x_pct"] = round(min(max(x_pct, 0), 100))
    if y_pct is not None:
        p["y_pct"] = round(min(max(y_pct, 0), 100))
    if lugar in ("alto", "baixo"):
        p["lugar"] = lugar
    try:
        arq = animacoes.previa(aid, p)
    except Exception as e:  # noqa: BLE001
        _erro(500, f"Não consegui gerar a prévia da animação ({str(e)[-200:]}).")
    return FileResponse(arq, media_type="video/mp4", headers={"Cache-Control": "private, max-age=86400"})


# ---------------------------------------------------------------- logo própria (G2)
def _info_logo() -> dict:
    p = extras_corte.arquivo_logo()
    if not p.is_file():
        return {"url": None, "largura": None, "altura": None}
    try:
        from PIL import Image
        with Image.open(p) as im:
            w, h = im.size
    except Exception:  # noqa: BLE001
        return {"url": None, "largura": None, "altura": None}
    return {"url": f"/api/aparencia/logo?v={int(p.stat().st_mtime)}", "largura": w, "altura": h}


@router.get("/api/aparencia/logo/info")
def info_logo():
    return _info_logo()


@router.get("/api/aparencia/logo")
def ver_logo(v: str = ""):
    p = extras_corte.arquivo_logo()
    if not p.is_file():
        _erro(404, "Sem logo.")
    return FileResponse(p, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


def _processar_logo(dados: bytes) -> dict:
    """Abre com o Pillow (só PNG/JPG/WebP), corta a borda transparente, reduz para no máximo 800 px e grava um
    PNG novo (nada do arquivo original passa adiante além dos pixels)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        with Image.open(io.BytesIO(dados)) as im:
            if (im.format or "").upper() not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("Use uma imagem PNG (de preferência com fundo transparente), JPG ou WebP.")
            im.verify()
        with Image.open(io.BytesIO(dados)) as im:
            im.seek(0)
            img = im.convert("RGBA")
    except ValueError:
        raise
    except Exception:  # noqa: BLE001  (arquivo estragado, bomba de pixels)
        raise ValueError("Não consegui abrir a imagem. Use PNG, JPG ou WebP.") from None
    caixa = img.getchannel("A").getbbox()
    if not caixa:
        raise ValueError("A imagem está toda transparente.")
    img = img.crop(caixa)
    if max(img.size) < 32:
        raise ValueError("A logo é pequena demais (use pelo menos 200 px).")
    img.thumbnail((800, 800), Image.LANCZOS)
    config.MARCA.mkdir(parents=True, exist_ok=True)
    destino = extras_corte.arquivo_logo()
    tmp = destino.with_name(f"logo.{uuid.uuid4().hex[:6]}.tmp.png")
    img.save(tmp, "PNG", optimize=True)
    efeitos_prontos._com_tentativas(lambda: tmp.replace(destino))
    transparente = img.getchannel("A").getextrema()[0] < 250
    return {**_info_logo(), "transparente": transparente}


@router.post("/api/aparencia/logo")
async def enviar_logo(request: Request):
    form = await _formulario(request, LIMITE_LOGO)
    try:
        arq = _arquivo_do_form(form)
        dados = b""
        while True:
            bloco = await arq.read(1024 * 1024)
            if not bloco:
                break
            dados += bloco
            if len(dados) > LIMITE_LOGO:
                _erro(413, "Imagem grande demais (máximo 10 MB).")
        await arq.close()
    finally:
        await form.close()
    if not dados:
        _erro(400, "O arquivo veio vazio.")
    try:
        return await run_in_threadpool(_processar_logo, dados)
    except ValueError as e:
        _erro(400, str(e))


@router.delete("/api/aparencia/logo")
def apagar_logo():
    p = extras_corte.arquivo_logo()
    if p.is_file():
        efeitos_prontos._com_tentativas(lambda: p.unlink(missing_ok=True))
    return {"url": None, "largura": None, "altura": None, "apagado_em": int(time.time())}
