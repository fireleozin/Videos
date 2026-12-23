"""Rotas da tela "Voz" (/api/voz): clonar a voz e gerar fala. A lógica fica em voz_clone.py e voz_elevenlabs.py.

Nada daqui devolve a chave nem os tokens da ElevenLabs: só "tem_chave" e a chave mascarada (sk_…abcd).
"""
import html
import os
import re

from fastapi import APIRouter, Body, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse

from . import voz_clone as vc
from . import voz_elevenlabs as el
from . import voz_voicestudio as vs
from . import vcredist
from . import voz_voicestudio_local as vsl
from . import segredos

router = APIRouter(prefix="/api/voz")


def _erro(status: int, msg: str):
    from .servidor import erro             # mesmo padrão de erro do resto do app (import aqui: evita import circular)
    erro(status, msg)


def _rodar(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except vc.ErroVoz as e:
        _erro(e.status, str(e))
    except el.ErroEleven as e:
        _erro(e.status if 400 <= e.status < 600 else 400, el._sem_segredos(str(e)))
    except vs.ErroVS as e:
        _erro(e.status if 400 <= e.status < 600 else 400, el._sem_segredos(str(e)))
    except vsl.ErroGerenciado as e:
        _erro(e.status if 400 <= e.status < 600 else 400, el._sem_segredos(str(e)))
    except (TypeError, ValueError) as e:
        _erro(400, el._sem_segredos(str(e)) or "Confira os dados.")
    except segredos.ErroSegredos as e:          # 1.7.2: o Windows não deixou gravar/abrir as chaves protegidas
        _erro(500, str(e))


async def _rodar_fundo(fn, *a, **kw):
    return await run_in_threadpool(_rodar, fn, *a, **kw)


def _redirect() -> str:
    porta = int(os.environ.get("CORTES_PORTA", "8765"))
    return f"http://127.0.0.1:{porta}/api/voz/elevenlabs/retorno"


@router.get("")
def tudo():
    return {"consentimento": vc.CONSENTIMENTO, "aviso_descricao": vc.AVISO_DESCRICAO,
            "preferencias": vc.preferencias(), "motor": vc.estado_motores(), "perfis": vc.perfis(),
            "tarefas": vc.tarefas(), "elevenlabs": el.estado(), "voicestudio": vs.estado(),
            "voicestudio_app": vsl.estado(), "vcredist": vcredist.estado(),
            "limites": {"texto": vc.LIMITE_TEXTO, "ref_min": vc.REF_MIN, "ref_max": vc.REF_MAX,
                        "vel_min": vc.VEL_MIN, "vel_max": vc.VEL_MAX, "upload_mb": vc.LIMITE_UPLOAD // (1024 * 1024)}}


@router.put("/preferencias")
def preferencias(d: dict = Body(...)):
    return _rodar(vc.salvar_preferencias, d)


# ---------------------------------------------------------------- Visual C++ da Microsoft (único item no C:)
@router.get("/vcredist")
def vcredist_estado():
    return vcredist.estado()


@router.post("/vcredist/instalar")
def vcredist_instalar(d: dict = Body(default={})):
    if d.get("confirmo") is not True:
        _erro(400, "Confirme antes: o componente da Microsoft vai para o disco C:.")
    return vcredist.instalar(True)


# ---------------------------------------------------------------- modelo local
@router.get("/motor")
def motor():
    return vc.estado_motores()


@router.post("/motor/{mid}/instalar")
def instalar(mid: str):
    return _rodar(vc.instalar_motor, mid)


@router.delete("/motor/{mid}")
async def remover(mid: str):
    return await _rodar_fundo(vc.remover_motor, mid)


# ---------------------------------------------------------------- perfis
@router.get("/exemplo/{mid}")
def ouvir_exemplo(mid: str):
    """Exemplo de cada modelo, gerado neste PC com a voz padrão do modelo (ninguém real)."""
    arq = vc.exemplo(mid)
    if not arq:
        _erro(404, "O exemplo fica disponível depois de instalar o modelo.")
    return FileResponse(arq, media_type="audio/mpeg", headers={"Cache-Control": "no-cache"})


@router.post("/exemplo/{mid}")
def criar_exemplo(mid: str):
    return _rodar(vc.gerar_exemplo, mid)


@router.get("/perfis")
def perfis():
    return vc.perfis()


@router.post("/perfis")
async def novo_perfil(request: Request):
    """Formulário: arquivo (a gravação), nome, consentimento ("true"), inicio (s, opcional)."""
    from .memes_api import _arquivo_do_form, _formulario, _texto
    form = await _formulario(request, vc.LIMITE_UPLOAD)
    arquivo = _arquivo_do_form(form)
    consent = _texto(form, "consentimento").strip().lower() == "true"
    if not consent:                       # recusa ANTES de guardar o áudio
        await arquivo.close()
        _erro(403, f"Para criar uma voz, marque: \"{vc.CONSENTIMENTO}\".")
    sufixo = os.path.splitext(arquivo.filename or "")[1].lower()
    if sufixo not in vc.EXT_REF:
        await arquivo.close()
        _erro(400, "Envie um áudio (WAV, M4A, MP3, OGG, OPUS, FLAC, WEBM) ou um vídeo com a sua fala.")
    tmp = vc._tmp() / f"envio_{os.urandom(5).hex()}{sufixo}"
    total = 0
    try:
        with open(tmp, "wb") as f:
            while True:
                bloco = await arquivo.read(1024 * 1024)
                if not bloco:
                    break
                total += len(bloco)
                if total > vc.LIMITE_UPLOAD:
                    raise OverflowError
                f.write(bloco)
    except OverflowError:
        tmp.unlink(missing_ok=True)
        _erro(413, f"Arquivo grande demais (máximo {vc.LIMITE_UPLOAD // (1024 * 1024)} MB).")
    except OSError as e:
        tmp.unlink(missing_ok=True)
        _erro(507 if getattr(e, "errno", None) == 28 else 500, "Não consegui guardar a gravação (disco cheio?).")
    finally:
        await arquivo.close()
    try:
        inicio = float(_texto(form, "inicio") or 0)
    except ValueError:
        inicio = 0.0
    return await _rodar_fundo(vc.criar_perfil, _texto(form, "nome"), tmp, True, inicio)


@router.put("/perfis/{pid}")
def editar_perfil(pid: str, d: dict = Body(...)):
    return _rodar(vc.editar_perfil, pid, d)


@router.delete("/perfis/{pid}")
async def apagar_perfil(pid: str):
    return await _rodar_fundo(vc.apagar_perfil, pid)


@router.get("/perfis/{pid}/referencia")
def ouvir_referencia(pid: str):
    arq = _rodar(vc.referencia, pid)
    return FileResponse(arq, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/perfis/{pid}/elevenlabs")
async def criar_na_elevenlabs(pid: str):
    return await _rodar_fundo(vc.clonar_na_elevenlabs, pid)


# ---------------------------------------------------------------- gerar
@router.post("/estimar")
def estimar(d: dict = Body(...)):
    return _rodar(vc.estimativa, str(d.get("provedor") or "local"), str(d.get("motor") or vc.MOTOR_PADRAO),
                  str(d.get("texto") or ""))


@router.post("/gerar")
def gerar(d: dict = Body(...)):
    return _rodar(vc.gerar, d)


@router.get("/tarefas")
def tarefas():
    return vc.tarefas()


@router.post("/tarefas/{tid}/cancelar")
def cancelar(tid: str):
    return _rodar(vc.cancelar, tid)


@router.delete("/tarefas/{tid}")
def excluir_tarefa(tid: str):
    return _rodar(vc.excluir_tarefa, tid)


@router.get("/arquivo")
def arquivo(caminho: str):
    p = _rodar(vc.caminho_permitido, caminho)
    tipo = "audio/mp4" if p.suffix.lower() == ".m4a" else "audio/wav"
    return FileResponse(p, media_type=tipo, filename=p.name, content_disposition_type="inline")


@router.post("/mostrar")
def mostrar(d: dict = Body(...)):
    """Mostra a fala gerada no Explorador do Windows (só arquivos que o app gerou)."""
    p = _rodar(vc.caminho_permitido, str(d.get("arquivo") or ""))
    from . import explorador
    explorador.mostrar(p)                  # só no Windows; vírgula no caminho: ver explorador.py
    return {"ok": True, "caminho": str(p)}


@router.post("/narracao")
def narracao(d: dict = Body(...)):
    lote = d.get("lote")
    if lote is not None and not re.fullmatch(r"[\w\-]+", str(lote)):
        _erro(404, "Lote não encontrado.")
    return _rodar(vc.usar_como_narracao, str(d.get("arquivo") or ""), lote)


@router.get("/registro")
def registro(limite: int = 200):
    return vc.registro(max(1, min(int(limite), 2000)))


# ---------------------------------------------------------------- VoiceStudio (app grátis à parte, API local)
@router.get("/voicestudio")
def voicestudio():
    return vs.estado()


@router.put("/voicestudio")
def configurar_voicestudio(d: dict = Body(...)):
    """{url?, chave?, motor?}: chave "" apaga; nada aqui devolve a chave (só mascarada)."""
    r = _rodar(vs.configurar, d.get("url"), d.get("chave"))
    if "motor" in d:
        r = _rodar(vs.escolher_motor, str(d.get("motor") or ""))
    return r


@router.delete("/voicestudio")
def esquecer_voicestudio():
    return vs.esquecer()


@router.post("/voicestudio/testar")
async def testar_voicestudio():
    """Confere a conexão e lista os modelos (com a licença de cada um) e as vozes do VoiceStudio."""
    return await _rodar_fundo(vs.testar)


# VoiceStudio DENTRO do app: instalar, ligar/desligar escondido, modelos pela API dele
@router.get("/voicestudio/app")
def vs_app():
    return vsl.estado()


@router.post("/voicestudio/app/instalar")
def vs_app_instalar(d: dict = Body(default={})):
    return _rodar(vsl.instalar, bool(d.get("gpu")))


@router.post("/voicestudio/app/ligar")
async def vs_app_ligar():
    await _rodar_fundo(vsl.garantir)
    vs.escolher_motor(vs.estado()["motor"])
    return vsl.estado()


@router.post("/voicestudio/app/desligar")
async def vs_app_desligar():
    await _rodar_fundo(vsl.parar)
    return vsl.estado()


@router.delete("/voicestudio/app")
async def vs_app_remover():
    return await _rodar_fundo(vsl.remover)


@router.get("/voicestudio/modelos")
async def vs_modelos():
    return {"modelos": await _rodar_fundo(vs.catalogo), "progresso": await _rodar_fundo(vs.progresso_modelos)}


@router.post("/voicestudio/modelos/instalar")
async def vs_modelo_instalar(d: dict = Body(...)):
    return await _rodar_fundo(vs.instalar_modelo, str(d.get("repo_id") or ""), bool(d.get("aceito")))


# ---------------------------------------------------------------- ElevenLabs
@router.get("/elevenlabs")
def eleven():
    return el.estado()


@router.put("/elevenlabs/chave")
def salvar_chave(d: dict = Body(...)):
    return _rodar(el.salvar_chave, str(d.get("chave") or ""))


@router.delete("/elevenlabs/chave")
def remover_chave():
    return el.remover_chave()


@router.post("/elevenlabs/testar")
async def testar():
    return await _rodar_fundo(el.testar_chave)


@router.get("/elevenlabs/saldo")
async def saldo():
    return await _rodar_fundo(el.assinatura)


@router.get("/elevenlabs/vozes")
async def vozes():
    return await _rodar_fundo(el.vozes_da_conta)


@router.post("/elevenlabs/entrar")
def entrar():
    return {"url": _rodar(el.url_login, _redirect())}


@router.post("/elevenlabs/sair")
async def sair():
    return await _rodar_fundo(el.sair)


@router.post("/elevenlabs/conferir_login")
async def conferir_login():
    """Pergunta ao MCP quais ferramentas a conta logada tem (e se dá para clonar só com o login)."""
    nomes = await _rodar_fundo(el.ferramentas_mcp)
    return {**el.estado(), "ferramentas": nomes}


_PAGINA = """<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Destaq</title><body style="font-family:system-ui,sans-serif;background:#111;color:#eee;display:grid;
place-items:center;min-height:90vh;margin:0"><div style="max-width:420px;padding:24px;text-align:center">
<h1 style="font-size:20px">{titulo}</h1><p style="color:#bbb;line-height:1.5">{texto}</p>
<p style="color:#888;font-size:13px">Pode fechar esta janela e voltar para o app.</p></div>
<script>try{{window.opener&&window.opener.postMessage({{tipo:'elevenlabs',ok:{ok}}},location.origin)}}catch(e){{}}
setTimeout(function(){{try{{window.close()}}catch(e){{}}}},2500)</script></body></html>"""


@router.get("/elevenlabs/retorno")
async def retorno(code: str = "", state: str = "", error: str = "", error_description: str = ""):
    """Volta do login no site da ElevenLabs (OAuth). Troca o código pelo acesso e guarda só neste PC."""
    if error or not code:
        motivo = "Você cancelou o login." if error == "access_denied" else \
            f"A ElevenLabs não confirmou o login ({html.escape(error_description or error or 'sem código')})."
        return HTMLResponse(_PAGINA.format(titulo="Login não concluído", texto=motivo, ok="false"), status_code=400)
    try:
        await run_in_threadpool(el.concluir_login, code, state)
    except el.ErroEleven as e:
        return HTMLResponse(_PAGINA.format(titulo="Login não concluído", texto=html.escape(el._sem_segredos(str(e))),
                                           ok="false"), status_code=400)
    try:
        await run_in_threadpool(el.ferramentas_mcp)
    except el.ErroEleven:
        pass                               # confere de novo quando a tela pedir
    return HTMLResponse(_PAGINA.format(titulo="Conta ElevenLabs conectada",
                                       texto="Pronto! O app já pode gerar fala com as vozes da sua conta.",
                                       ok="true"))
