"""Rotas da 1.4.1 (uso do dia a dia): diagnóstico, exportar, previsão de tempo, comentário para fixar, resultado dos
posts, vídeo para o celular (QR), pacote do canal, estoque de cortes, valores de R$, disco e "pedido para este vídeo".
Contrato em docs/API.md ("Rotas da 1.4.1"). A lógica fica nos módulos próprios; aqui só a validação e o HTTP."""
import re
import time
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import Response

from . import canais, config

router = APIRouter(prefix="/api")


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _id_ok(x: str) -> str:
    if not re.fullmatch(r"[\w\-]+", x or ""):
        _erro(404, "Não encontrado.")
    return x


def _lote(lote: str) -> str:
    _id_ok(lote)
    if not (config.LOTES / lote / "lote.json").exists():
        _erro(404, "Lote não encontrado.")
    return lote


def _canal(canal: str) -> str:
    cfg = config.carregar()
    if not any(isinstance(c, dict) and c.get("id") == canal for c in cfg.get("canais") or []):
        _erro(404, "Canal não encontrado.")
    return canal


def _versao() -> str:
    from . import atualizacao
    try:
        return atualizacao.instalada().get("versao") or "dev"
    except Exception:  # noqa: BLE001
        return "dev"


# ---------------------------------------------------------------- G6 diagnóstico
@router.get("/diagnostico")
def diagnostico():
    from . import diagnostico as dg
    return dg.montar(_versao())


_FOLGA_RELATO = 512 * 1024          # cabeçalhos do multipart e o texto do relato


class _RelatoGrandeDemais(Exception):
    pass


async def _form_relato(request: Request):
    """Lê o multipart do relato contando os bytes que CHEGAM (passou do total, para na hora: nada de encher o TEMP)."""
    from starlette.formparsers import MultiPartException, MultiPartParser
    from . import diagnostico as dg
    teto = dg.LIMITE_TOTAL + _FOLGA_RELATO
    msg = f"Os anexos passaram de {dg.LIMITE_TOTAL // (1024 * 1024)} MB por relato. Tire algum e tente de novo."
    cl = request.headers.get("content-length", "")
    if cl.isdigit() and int(cl) > teto:
        _erro(413, msg)
    recebido = 0

    async def corpo():
        nonlocal recebido
        async for bloco in request.stream():
            recebido += len(bloco)
            if recebido > teto:
                raise _RelatoGrandeDemais
            yield bloco

    try:
        return await MultiPartParser(request.headers, corpo(), max_files=dg.MAX_ANEXOS + 1, max_fields=10,
                                     max_part_size=64 * 1024).parse()
    except _RelatoGrandeDemais:
        _erro(413, msg)
    except MultiPartException as e:
        if "files" in e.message:
            _erro(400, f"No máximo {dg.MAX_ANEXOS} anexos por relato.")
        _erro(400, f"O envio veio estragado ({e.message}). Tente de novo.")


@router.post("/diagnostico/relato")
async def relatar(request: Request):
    """JSON {descricao} (sem anexos, como antes) ou multipart: `descricao` + `anexos` (até 6 arquivos).
    Grava a pasta dados/relatos/relato_AAAAMMDD_HHMMSS/ com relato.txt, anexos/ e o .zip com tudo."""
    from starlette.concurrency import run_in_threadpool
    from . import diagnostico as dg
    tipo = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    arquivos: list = []
    if tipo == "multipart/form-data":
        form = await _form_relato(request)
        desc = form.get("descricao", "")
        desc = desc if isinstance(desc, str) else ""
        arquivos = [a for a in form.getlist("anexos") if not isinstance(a, str)]
    else:
        try:
            d = await request.json()
        except Exception:  # noqa: BLE001
            d = {}
        desc = str((d or {}).get("descricao") or "") if isinstance(d, dict) else ""
    try:
        r = await run_in_threadpool(dg.salvar_relato, desc, _versao(),
                                    [(a.filename or "anexo", a.file) for a in arquivos])
    except dg.ErroRelato as e:
        _erro(e.status, str(e))
    finally:
        for a in arquivos:
            await a.close()
    return {"id": r["id"], "nome": r["nome"], "texto": r["texto"], "pasta": f"dados\\relatos\\{r['id']}",
            "zip": r["zip"], "anexos": r["anexos"]}


@router.post("/diagnostico/relato/{rid}/abrir")
def abrir_relato(rid: str):
    """Abre no Explorador a pasta de UM relato (só dentro de dados/relatos), já com o .zip selecionado."""
    import os
    from . import diagnostico as dg
    pasta = dg.pasta_do_relato(rid)
    if not pasta:
        _erro(404, "Relato não encontrado (foi apagado?).")
    alvo = pasta / f"{pasta.name}.zip"
    if os.name == "nt":
        if alvo.is_file():
            from . import explorador
            explorador.mostrar(alvo)       # pasta do próprio app (vírgula no caminho: ver explorador.py)
        else:
            os.startfile(str(pasta))   # noqa: S606
    return {"ok": True, "caminho": str(pasta)}


# ---------------------------------------------------------------- G3 exportar
@router.post("/exportar")
def exportar(d: dict = Body(...)):
    from . import exportar as ex
    itens = d.get("itens")
    if not isinstance(itens, list) or not itens:
        _erro(400, "Escolha pelo menos um vídeo.")
    if len(itens) > 500:
        _erro(400, "No máximo 500 vídeos por vez.")
    try:
        return ex.iniciar(itens, str(d.get("destino") or ""), bool(d.get("com_legenda", True)))
    except ex.ErroExportar as e:
        _erro(400, str(e))


@router.get("/exportar/{tid}")
def ver_exportar(tid: str):
    from . import exportar as ex
    est = ex.estado(_id_ok(tid))
    if not est:
        _erro(404, "Cópia não encontrada (o app foi fechado?).")
    return est


@router.delete("/exportar/{tid}")
def cancelar_exportar(tid: str):
    from . import exportar as ex
    est = ex.cancelar(_id_ok(tid))
    if not est:
        _erro(404, "Cópia não encontrada.")
    return est


@router.post("/exportar/{tid}/abrir")
def abrir_destino(tid: str):
    """Abre no Explorador a pasta para onde a cópia foi feita (só a desta cópia)."""
    import os
    from . import exportar as ex
    est = ex.estado(_id_ok(tid))
    if not est or not Path(est["destino"]).is_dir():
        _erro(404, "Pasta não encontrada (o pen drive foi tirado?).")
    if os.name == "nt":
        os.startfile(est["destino"])   # noqa: S606 (pasta escolhida pela pessoa nesta cópia)
    return {"ok": True, "caminho": est["destino"]}


# ---------------------------------------------------------------- G7 previsão
@router.get("/previsao")
def previsao(minutos: float = 30.0, modo: str = "cortes", canal: str = ""):
    from . import canal_opcoes
    from . import previsao as pv
    if modo not in ("cortes", "edicao"):
        modo = "cortes"
    cfg = config.carregar()
    canal = canal if any(isinstance(c, dict) and c.get("id") == canal for c in cfg.get("canais") or []) else \
        canais.canal_padrao(cfg)
    return pv.estimar(max(0.1, min(float(minutos), 24 * 60)), modo,
                      placas=bool(canal_opcoes.valor(cfg, canal, "desfocar_placas")))


# ---------------------------------------------------------------- H1 comentário / H2 resultado
def _editar_item(lote: str, item: str, mudar) -> dict:
    from . import pipeline
    _lote(lote)
    _id_ok(item)
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json")
        alvo = pipeline._item(plano, item) if plano else None
        if alvo is None:
            _erro(404, "Vídeo não encontrado.")
        mudar(alvo)
        pipeline.gravar(lote, "plano.json", plano)
    return alvo


@router.put("/cortes/{lote}/{item}/comentario")
def salvar_comentario(lote: str, item: str, d: dict = Body(...)):
    """{texto}: "" volta para a sugestão do app."""
    from . import comentario, pipeline
    texto = re.sub(r"\s+", " ", str(d.get("texto") or "")).strip()[:500]

    def mudar(c):
        if texto:
            c["comentario_fixar"] = texto
        else:
            c.pop("comentario_fixar", None)
    alvo = _editar_item(lote, item, mudar)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    cfg = config.carregar()
    return comentario.do_item(alvo, cfg, canais.canal_do_lote(dados, cfg), lote)


@router.put("/cortes/{lote}/{item}/resultado")
def salvar_resultado(lote: str, item: str, d: dict = Body(...)):
    from . import resultados
    _lote(lote)
    _id_ok(item)
    try:
        return {"resultado_post": resultados.salvar(lote, item, d)}
    except ValueError as e:
        _erro(400, str(e))
    except LookupError as e:
        _erro(404, str(e))


@router.get("/resultados/pendentes")
def resultados_pendentes():
    from . import resultados
    from .servidor import biblioteca
    return resultados.pendentes(itens=biblioteca())


# ---------------------------------------------------------------- H3 celular (QR)
@router.post("/celular")
def celular_abrir(d: dict = Body(...)):
    from . import celular, pipeline
    lote, item = _lote(str(d.get("lote") or "")), _id_ok(str(d.get("item") or ""))
    plano = pipeline.ler(lote, "plano.json") or {}
    c = pipeline._item(plano, item)
    if not c or not c.get("arquivo") or not Path(c["arquivo"]).exists():
        _erro(404, "O vídeo pronto não está no PC.")
    titulo = c.get("titulo") or c.get("titulo_gancho") or item
    try:
        return celular.abrir(c["arquivo"], f"{titulo[:60]}.mp4")
    except celular.ErroCelular as e:
        _erro(409, str(e))


@router.post("/celular/dia")
def celular_dia(d: dict = Body(default={})):
    """1.4.1: "Mandar o dia para o celular" ({data?: AAAA-MM-DD}): um link (QR) com todos os vídeos prontos do
    dia, com os textos para copiar. POST porque abre o servidor da rede de casa e cria o código do link.
    {token, url, qr_svg, expira, itens: [{titulo, descricao, hashtags, comentario, video_url, horario}]}."""
    import datetime as _dt
    from . import celular, pipeline
    from .servidor import biblioteca
    data = str((d or {}).get("data") or "") if isinstance(d, dict) else ""
    data = data or _dt.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
        _erro(400, "Data inválida (use AAAA-MM-DD).")
    itens = []
    for x in biblioteca():
        if x.get("dia") != data or x.get("descartado") or x.get("postado"):       # 1.8.3: o que já saiu em todas não vai de novo
            continue
        c = pipeline._item(pipeline.ler(x["lote"], "plano.json") or {}, x["item_id"]) or {}
        arquivo = c.get("arquivo_curto") if x.get("versao") == "curta" else c.get("arquivo")     # "os dois": a curta é outro arquivo
        if not arquivo:
            continue
        itens.append({"arquivo": arquivo, "versao": x.get("versao") or "", "lote": x["lote"], "item_id": x["item_id"],
                      "falta": [r for r, ok in (x.get("postado_em") or {}).items() if not ok], "titulo": x.get("titulo") or "", "descricao": x.get("descricao") or "",
                      "hashtags": x.get("hashtags") or "", "comentario": x.get("comentario_fixar") or "",
                      "horario": x.get("horario") or "",
                      "aprovado_pelo_app": bool(x.get("aprovado_pelo_app"))})     # 1.6.2: selo "confira antes"
    itens.sort(key=lambda i: (i["horario"] or "99:99", i["titulo"]))
    try:
        return celular.abrir_dia(itens, data)
    except celular.ErroCelular as e:
        _erro(409 if itens else 404, str(e))


@router.post("/celular/{token}/manter")
def celular_manter(token: str):
    from . import celular
    r = celular.manter(_id_ok(token))
    if not r:
        _erro(410, "O link expirou. Abra o QR de novo.")
    return r


@router.delete("/celular/{token}")
def celular_fechar(token: str):
    from . import celular
    celular.fechar(_id_ok(token))
    return {"ok": True}


# ---------------------------------------------------------------- H6 pacote do canal
@router.get("/canais/{canal}/pacote")
def pacote_exportar(canal: str):
    from . import pacote_canal
    _canal(canal)
    try:
        dados, nome = pacote_canal.exportar(canal)
    except pacote_canal.ErroPacote as e:
        _erro(400, str(e))
    return Response(content=dados, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store"})


async def _zip_do_form(request: Request) -> tuple:
    from . import pacote_canal
    from .memes_api import _formulario
    form = await _formulario(request, pacote_canal.MAX_ZIP)     # conta os bytes que chegam: passou, para na hora
    arq = form.get("arquivo")
    if arq is None or not hasattr(arq, "read"):
        _erro(400, "Escolha o arquivo do pacote (.zip).")
    partes, total = [], 0
    while True:
        b = await arq.read(1024 * 1024)
        if not b:
            break
        total += len(b)
        if total > pacote_canal.MAX_ZIP:
            _erro(413, "Pacote grande demais (máximo 25 MB).")
        partes.append(b)
    return b"".join(partes), form


@router.post("/canais/pacote/conferir")
async def pacote_conferir(request: Request):
    from . import pacote_canal
    conteudo, _ = await _zip_do_form(request)
    try:
        return pacote_canal.resumo(conteudo)
    except pacote_canal.ErroPacote as e:
        _erro(400, str(e))


@router.post("/canais/pacote/importar")
async def pacote_importar(request: Request):
    from . import pacote_canal
    conteudo, form = await _zip_do_form(request)
    try:
        return pacote_canal.importar(conteudo, trocar_logo=str(form.get("trocar_logo") or "") in ("1", "true", "sim"),
                                     tornar_padrao=str(form.get("tornar_padrao") or "") in ("1", "true", "sim"))
    except pacote_canal.ErroPacote as e:
        _erro(400, str(e))


# ---------------------------------------------------------------- P1 estoque / H7
def _hoje_agora(hoje: str, agora: str) -> tuple:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", hoje or ""):
        hoje = time.strftime("%Y-%m-%d")
    if not re.fullmatch(r"\d{2}:\d{2}", agora or ""):
        agora = time.strftime("%H:%M")
    return hoje, agora


@router.get("/agenda/estoque")
def estoque(hoje: str = "", agora: str = ""):
    from . import agenda_dia
    from .servidor import biblioteca
    hoje, agora = _hoje_agora(hoje, agora)
    cfg = config.carregar()             # 1.7.2: os horários são do canal (o padrão)
    return agenda_dia.planejar(biblioteca(), canais.lote(cfg, canais.canal_padrao(cfg))["horarios"], hoje, agora)


@router.post("/agenda/estoque")
def aplicar_estoque(d: dict = Body(...)):
    from . import agenda_dia
    mud = d.get("mudancas")
    if not isinstance(mud, list):
        _erro(400, "Nada para agendar.")
    return {"movidos": agenda_dia.aplicar(mud[:200])}


# ---------------------------------------------------------------- P2 / P3 valores
@router.get("/lotes/{lote}/valores/{item}")
def valores_do_corte(lote: str, item: str):
    from . import valores
    _lote(lote)
    try:
        return valores.do_corte(lote, _id_ok(item))
    except LookupError as e:
        _erro(404, str(e))


@router.get("/canais/{canal}/valor_ouvido")
def valor_ouvido(canal: str, data: str = ""):
    from . import valores
    _canal(canal)
    if data and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
        _erro(400, "Data inválida.")
    return {"ouvido": valores.ouvido_no_fechamento(canal, data or None)}


# ---------------------------------------------------------------- P11 disco
@router.get("/disco")
def disco():
    from . import disco as dk
    return dk.resumo()


@router.post("/disco/apagar_copias")
def apagar_copias(d: dict = Body(...)):
    from . import disco as dk
    lotes = [str(x) for x in d.get("lotes") or [] if isinstance(x, str) and re.fullmatch(r"[\w\-]+", x)]
    if not lotes:
        _erro(400, "Escolha os lotes.")
    return dk.apagar_copias(lotes)


# ---------------------------------------------------------------- pedido para este vídeo
@router.post("/transcrever_pedido")
async def transcrever_pedido(request: Request):
    """Microfone do "Pedido para este vídeo": multipart `arquivo` (webm/opus) -> {texto}. Transcrito no PC."""
    from starlette.concurrency import run_in_threadpool
    from . import ditado
    from .memes_api import _formulario
    form = await _formulario(request, ditado.MAX_BYTES)         # conta os bytes que chegam: passou, para na hora
    arq = form.get("arquivo")
    if arq is None or not hasattr(arq, "read"):
        _erro(400, "Não chegou nenhum áudio.")
    dados = await arq.read(ditado.MAX_BYTES + 1)
    nome = str(getattr(arq, "filename", "") or "")
    sufixo = ("." + nome.rsplit(".", 1)[-1].lower()) if "." in nome else ".webm"
    try:
        texto = await run_in_threadpool(ditado.transcrever_bytes, dados, sufixo)
    except ditado.ErroDitado as e:
        _erro(400, str(e))
    if not texto:
        _erro(422, "Não entendi nada na gravação. Fale mais perto do microfone ou digite o pedido.")
    return {"texto": texto}


@router.post("/lotes/{lote}/refazer_pedido", status_code=202)
def refazer_pedido(lote: str, d: dict = Body(...)):
    """"Refazer com outro pedido": grava o pedido novo e refaz só a escolha (transcrição e sinais do cache)."""
    from . import pipeline
    from .pedido import limpar_pedido
    _lote(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote já está sendo processado.")
    texto = limpar_pedido(d.get("pedido"))
    with config.trava(config.LOTES / lote / "lote.json"):
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        op = dict(dados.get("opcoes") or {})
        op["pedido"] = texto
        dados["opcoes"] = op
        pipeline.gravar(lote, "lote.json", dados)
    pid = pipeline.iniciar_em_segundo_plano("analisar", lote)
    pipeline.status(lote, "na_fila", 0.0, "Refazendo a escolha com o pedido novo…", pid=pid)
    return {"ok": True, "pedido": texto}
