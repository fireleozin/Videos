"""Servidor local do Destaq (antes "Estúdio de Cortes"): API (docs/API.md) + interface web (web/dist).

  python -m cortes_app.servidor            abre em http://127.0.0.1:8765 (só neste PC)

Tudo que é gravado fica dentro de dados/ (no D:, Regra 0), inclusive os temporários de upload.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

from . import config

# temporários (uploads grandes, etc.) dentro da pasta do app, nunca no C:
_TMP = config.DADOS / "tmp"
_TMP.mkdir(parents=True, exist_ok=True)
for _v in ("TMP", "TEMP", "TMPDIR"):
    os.environ[_v] = str(_TMP)
tempfile.tempdir = str(_TMP)

from fastapi import Body, FastAPI, HTTPException, Request, UploadFile, File  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from . import midia, pausas, pipeline, referencias, selecionar, transcrever  # noqa: E402

from . import atualizacao  # noqa: E402
from . import comentario  # noqa: E402  (H1: comentário para fixar)
from . import canais as canais_mod  # noqa: E402  (1.7.2: canais neutros)
from .janela import abrir_janela  # noqa: E402,F401

VERSAO = atualizacao.instalada().get("versao") or "dev"
ao_encerrar = None            # definido por inicio.py: fecha o app (usado pela atualização)
fechar_janela = False         # 1.8.0: a pessoa clicou em Fechar/Sair: a janela fecha junto (inicio._fechar_janela_se_pedido)
depois_de_fechar = None       # algo a fazer depois que o servidor fechou
_ultimo_sinal = time.time()
# 1.7.6: o ícone perto do relógio (a setinha do Windows) está lá? "" = ainda não tentou. Vai no diagnóstico
BANDEJA = {"situacao": ""}
WEB = config.BASE / "web" / "dist"
PORTA = int(os.environ.get("CORTES_PORTA", "8765"))
app = FastAPI(title="Destaq", docs_url=None, redoc_url=None)
from .videos_api import router as _videos_router  # noqa: E402
app.include_router(_videos_router)   # lista de vídeos de uma pasta + miniaturas (Estúdio)
from .memes_api import router as _memes_router; app.include_router(_memes_router)  # noqa: E402,E702  biblioteca de memes
from .editor_api import router as _editor_router; app.include_router(_editor_router)  # noqa: E402,E702  editor do corte (1.6)
from .dia_a_dia_api import router as _dia_router; app.include_router(_dia_router)  # noqa: E402,E702  rotas da 1.4.1
from .musica_api import router as _musica_router; app.include_router(_musica_router)  # noqa: E402,E702  música (1.5)
from .efeitos_prontos_api import router as _prontos_router; app.include_router(_prontos_router)  # noqa: E402,E702  efeitos prontos, animações e logo (1.5)
from .narracao_api import router as _narr_router; app.include_router(_narr_router)  # noqa: E402,E702  narração e tipo do vídeo (1.4.1)
from .canal_opcoes import router as _canal_op_router; app.include_router(_canal_op_router)  # noqa: E402,E702  opções por canal (1.4.1)
from .canais_api import router as _canais_router; app.include_router(_canais_router)  # noqa: E402,E702  canais (1.7.2)
from .desafio_api import router as _desafio_router; app.include_router(_desafio_router)  # noqa: E402,E702  desafio do canal (1.7.3)
from .curta_api import router as _curta_router; app.include_router(_curta_router)  # noqa: E402,E702  destino e versão curta (1.6.1)
from .fila_api import router as _fila_router; app.include_router(_fila_router)  # noqa: E402,E702  fila da noite e PC leve (1.6.1)
from .capitulos_api import router as _cap_router; app.include_router(_cap_router)  # noqa: E402,E702  capítulos do YouTube (1.6.2)
from .previsao_api import router as _prev_router; app.include_router(_prev_router)  # noqa: E402,E702  fim da fila da noite (1.6.2)
from . import fila  # noqa: E402
from .pc_api import router as _pc_router; app.include_router(_pc_router)  # noqa: E402,E702  1.6.2: placa, PC, início
from .voz_api import router as _voz_router; app.include_router(_voz_router)  # noqa: E402,E702  clonar voz (1.6)
from .contas_sites_api import router as _contas_router; app.include_router(_contas_router)  # noqa: E402,E702  contas do YouTube e do Instagram para baixar (1.8.3)
from .redes.api import router as _redes_router; app.include_router(_redes_router)  # noqa: E402,E702  postar no Instagram (1.8.4)
from .acervo_api import router as _acervo_router; app.include_router(_acervo_router)  # noqa: E402,E702  aba Biblioteca (1.8.0)
from . import narracao  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from starlette.middleware.trustedhost import TrustedHostMiddleware  # noqa: E402

# só este PC: recusa outros nomes de host (protege contra "DNS rebinding" de sites maliciosos)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def _so_o_proprio_app(request: Request, call_next):
    """Pedidos que mudam algo só valem vindos da própria interface: nada de outro site mandando comandos."""
    if request.method in ("GET", "HEAD") and request.url.path.startswith("/api/"):
        # rotas que abrem um caminho do PC: nada de caminho de rede (vazaria o hash NTLM) e só a própria interface
        # (ou o navegador direto) pede; uma página de outro site (img/video src) recebe 403
        from .links_seguros import CHAVES_CAMINHO, caminho_de_rede
        com_caminho = [v for k, v in request.query_params.multi_items() if k.lower() in CHAVES_CAMINHO]
        if com_caminho or "/arquivo/" in request.url.path:
            if any(caminho_de_rede(v) for v in com_caminho):
                return JSONResponse(status_code=400, content={"detail": "Caminho de rede não é aceito. Use uma pasta deste PC."})
            site = (request.headers.get("sec-fetch-site") or "").lower()
            if site and site not in ("same-origin", "none"):
                return JSONResponse(status_code=403, content={"detail": "Pedido recusado (origem desconhecida)."})
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        origem = request.headers.get("origin")
        if origem and not re.match(r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$", origem):
            return JSONResponse(status_code=403, content={"detail": "Pedido recusado (origem desconhecida)."})
        tipo = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
        tem_corpo = request.headers.get("content-length", "0") not in ("", "0")
        if tem_corpo and tipo not in ("application/json", "multipart/form-data"):
            return JSONResponse(status_code=415, content={"detail": "Formato de pedido não aceito."})
        if request.method == "POST":
            # envio de arquivo grande demais: recusa ANTES de ler o corpo (senão o Starlette grava tudo no TEMP).
            # Sem content-length (envio "chunked"), a rota confere bloco a bloco enquanto recebe.
            from .memes_api import limite_do_caminho
            limite = limite_do_caminho(request.url.path)
            cl = request.headers.get("content-length", "")
            if limite is not None and cl.isdigit() and int(cl) > limite:
                mb = (limite // (1024 * 1024))
                return JSONResponse(status_code=413, content={"detail": f"Arquivo grande demais (máximo {mb} MB)."},
                                    headers={"Connection": "close"})
    return await call_next(request)


def erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _arquivo_preso(request: Request, exc: Exception):
    """Arquivo preso no Windows (tocando na tela, antivírus): 409 com a mensagem em português, nunca 500."""
    return JSONResponse(status_code=409, content={"detail": str(exc)})


from .memes import ArquivoPreso as _ArquivoPreso  # noqa: E402
app.add_exception_handler(_ArquivoPreso, _arquivo_preso)   # qualquer rota: arquivo preso no Windows -> 409


def _config_ilegivel(request: Request, exc: Exception):
    """1.7.2: o config.json não foi lido e o salvar() recusou gravar por cima (os canais da pessoa sumiriam)."""
    return JSONResponse(status_code=503, content={"detail": str(exc) or config.MSG_ILEGIVEL})


app.add_exception_handler(config.ConfigIlegivel, _config_ilegivel)


@app.exception_handler(Exception)
async def _erro_geral(request: Request, exc: Exception):
    from .memes import ArquivoPreso
    if isinstance(exc, ArquivoPreso):
        return _arquivo_preso(request, exc)
    if isinstance(exc, config.ConfigIlegivel):
        return _config_ilegivel(request, exc)
    return JSONResponse(status_code=500, content={"detail": f"Erro interno: {exc}"})


# ---------------------------------------------------------------- utilidades
def _lote_existe(lote: str) -> Path:
    if not re.fullmatch(r"[\w\-]+", lote or "") or not (config.LOTES / lote / "lote.json").exists():
        erro(404, "Lote não encontrado.")
    return config.LOTES / lote


def _url_arquivo_lote(lote: str, caminho: Path, versao=None) -> str:
    rel = caminho.relative_to(config.LOTES / lote).as_posix()
    v = versao if versao is not None else int(caminho.stat().st_mtime) if caminho.exists() else 0
    return f"/api/lotes/{lote}/arquivo/{rel}?v={v}"


def _itens(plano: dict | None) -> list:
    if not plano:
        return []
    return [plano["edicao"]] if plano.get("modo") == "edicao" else plano.get("cortes", [])


def _tamanho_pasta(p: Path) -> int:
    total = 0
    for raiz, _, arqs in os.walk(p):
        for a in arqs:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total


_cache_ocupado = {"t": 0.0, "gb": 0.0}


def _ocupado_gb() -> float:
    if time.time() - _cache_ocupado["t"] > 60:
        _cache_ocupado.update(t=time.time(), gb=round(_tamanho_pasta(config.DADOS) / 1e9, 1))
    return _cache_ocupado["gb"]


def _disco_app() -> str:
    d = os.path.splitdrive(str(config.BASE))[0]
    return d.upper() if d else "/"


# ---------------------------------------------------------------- sistema
@app.get("/api/sistema")
def sistema():
    import psutil
    cfg = config.carregar()
    discos = []
    vistos = set()
    try:
        particoes = psutil.disk_partitions(all=False)
    except Exception:
        particoes = []
    for p in particoes:
        nome = (os.path.splitdrive(p.mountpoint)[0] or p.mountpoint).upper()
        if nome in vistos or "cdrom" in (p.opts or "") or p.fstype == "":
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except Exception:
            continue
        if os.name != "nt" and p.mountpoint not in ("/",):
            continue
        vistos.add(nome)
        discos.append({"nome": nome, "livre_gb": round(u.free / 1e9, 1), "total_gb": round(u.total / 1e9, 1)})
    st = selecionar.status_claude_code(cfg)
    tem_chave = bool((cfg.get("anthropic_api_key") or "").strip() or os.environ.get("ANTHROPIC_API_KEY"))
    modo = cfg.get("acesso_claude", "assinatura")
    ok = {"assinatura": st["instalado"] and st["logado"], "api": tem_chave, "offline": True}.get(modo, False)
    try:
        enc = midia.escolher_encoder(cfg.get("encoder", "auto"))
    except Exception:
        enc = "libx264"
    return {"versao": VERSAO, "versao_instalada": str(cfg.get("versao_instalada") or ""),
            "simulacao": bool(os.environ.get("CORTES_SIMULAR")), "credencial_ok": ok,
            "encoder": enc, "armazenamento": discos, "ocupado_gb_dados": _ocupado_gb(),
            "claude": {"modo": modo, "claude_code_instalado": st["instalado"],
                       "claude_code_logado": st["logado"], "tem_chave": tem_chave},
            "disco_app": _disco_app(), "pasta_dados": str(config.DADOS),
            "limpeza_voz": midia.deep_filter() is not None}


@app.get("/api/atividade")
def atividade():
    trabalhos, aguardando, n_cortes = [], 0, 0
    tipos = {"baixando": "analise", "transcrevendo": "analise", "escolhendo": "analise", "criticando": "analise",
             "previas": "analise", "na_fila": "analise", "renderizando": "renderizacao"}
    for p in sorted(config.LOTES.glob("*/lote.json")) if config.LOTES.exists() else []:
        lote = p.parent.name
        st = pipeline.status_real(lote)
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        plano = pipeline.ler(lote, "plano.json")
        itens = _itens(plano)
        n_cortes += sum(1 for c in itens if c.get("arquivo") and Path(c["arquivo"]).exists())
        etapa = st.get("etapa")
        if etapa == "revisao":
            aguardando += 1
        if etapa in tipos:
            msg = st.get("mensagem", "")
            m = re.search(r"(\d+) de (\d+)", msg)
            trabalhos.append({"tipo": tipos[etapa], "lote": lote, "titulo": dados.get("nome") or lote,
                              "progresso": st.get("progresso", 0), "mensagem": msg, "eta_s": st.get("eta_s"),
                              "atual": int(m.group(1)) if m else None, "total": int(m.group(2)) if m else None})
        for c in itens:
            if c.get("previa_estado") == "gerando":
                trabalhos.append({"tipo": "previa", "lote": lote, "titulo": f"Prévia {c['id']}",
                                  "progresso": 0.5, "mensagem": "Gerando prévia…"})
    for d in _downloads_lista():
        if d["estado"] in ("na_fila", "baixando"):
            trabalhos.append({"tipo": "download", "titulo": d["titulo"] or d["url"], "progresso": d["progresso"],
                              "mensagem": d.get("velocidade") or "Baixando…"})
    for r in referencias.listar():
        if (r.get("status") or {}).get("etapa") not in (None, "pronto", "erro", "na_fila"):
            trabalhos.append({"tipo": "referencia", "titulo": r["nome"], "progresso": 0.5,
                              "mensagem": r["status"].get("mensagem", "")})
    return {"trabalhos": trabalhos, "aguardando_revisao": aguardando, "n_cortes": n_cortes}


# ---------------------------------------------------------------- configuração
@app.get("/api/config")
def ler_config():
    cfg = config.carregar()
    chave = (cfg.pop("anthropic_api_key", "") or "").strip()
    cfg.pop("aparencia", None)
    from . import segredos
    # 1.7.2: a chave nunca sai inteira: só "configurada" e os 4 últimos caracteres; chave_erro = o Windows não abriu
    # o arquivo protegido (a tela pede para colar de novo)
    st = segredos.estado()
    # 1.7.4: "SEU CANAL" e "@seucanal" (o provisório de antes) vão vazios para a tela
    ident = canais_mod.sem_provisorio({"nome": cfg["nome_canal"], "arroba": cfg["arroba"], "marca_dagua": cfg["marca_dagua"]})
    cfg.update(nome_canal=ident["nome"], arroba=ident["arroba"], marca_dagua=ident["marca_dagua"])
    cfg["canais"] = [dict(c, identidade=canais_mod.sem_provisorio(canais_mod.identidade(cfg, c["id"])))
                     if isinstance(c.get("identidade"), dict) else c for c in canais_mod.lista(cfg)]
    return dict(cfg, tem_chave=bool(chave), chave_final=segredos.final(chave),
                chave_erro=None if chave else st["erro"], chaves_protegidas=st["protegido"])


@app.put("/api/config")
async def salvar_config(request: Request):
    novo = await request.json()
    cfg = config.carregar()
    chave = novo.pop("anthropic_api_key", None)
    for k in ("tem_chave", "chave_final", "chave_erro", "chaves_protegidas"):
        novo.pop(k, None)
    novo.pop("aparencia", None)
    novo.pop("canais", None)       # canais e a série de cada um têm rotas próprias (cópia antiga da tela desfaria)
    for k in ("canal_padrao", "canal_legado", "canais_apagados", "versao_canais"):   # 1.7.2: só pelas rotas dos canais
        novo.pop(k, None)
    for k, v in novo.items():
        if k in config.PADRAO:
            cfg[k] = v
    from . import segredos
    if cfg.get("acesso_claude") not in ("assinatura", "api", "offline"):
        cfg["acesso_claude"] = "assinatura"
    if cfg.get("fundo_interface") not in ("escuro", "claro", "windows"):
        cfg["fundo_interface"] = "escuro"
    try:
        if chave == "-":
            config.remover_chave()
            cfg["anthropic_api_key"] = ""
        elif isinstance(chave, str) and chave.strip():
            cfg["anthropic_api_key"] = chave.strip()       # config.salvar leva para o arquivo protegido
        config.salvar(cfg)
    except segredos.ErroSegredos as e:
        erro(500, str(e))
    return ler_config()


_LEGADO_CACHE: dict = {}


def _canal_legado() -> str:
    """Dono dos lotes e referências antigos (sem o campo "canal"): uma leitura da config enquanto ela não muda."""
    try:
        mtime = config.CONFIG_FILE.stat().st_mtime if config.CONFIG_FILE.exists() else 0
    except OSError:
        mtime = 0
    if _LEGADO_CACHE.get("mtime") != mtime or "valor" not in _LEGADO_CACHE:
        _LEGADO_CACHE.update(mtime=mtime, valor=canais_mod.canal_legado(config.carregar()))
    return _LEGADO_CACHE["valor"]


def _canal_valido(canal: str) -> str:
    if not canal:
        return ""
    if canal not in {c["id"] for c in config.carregar().get("canais", [])}:
        erro(400, "Canal desconhecido.")
    return canal


@app.get("/api/regras")
def ler_regras(canal: str = ""):
    canal = _canal_valido(canal)
    cfg = config.carregar()
    canal = canal or canais_mod.canal_padrao(cfg)
    nome = (canais_mod.canal(cfg, canal) or {}).get("nome") or canal
    return {"texto": canais_mod.regras_texto(canal, nome), "canal": canal}


@app.put("/api/regras")
def salvar_regras(d: dict = Body(...), canal: str = ""):
    canal = _canal_valido(canal)
    texto = d.get("texto", "")
    canal = canal or canais_mod.canal_padrao(config.carregar())
    config.gravar_atomico(config.regras_do_canal(canal), texto)
    return {"texto": texto, "canal": canal}


# ---------------------------------------------------------------- aparência
def _avatar() -> Path | None:
    return next((p for p in (config.MARCA / "avatar.png", config.MARCA / "avatar.jpg") if p.exists()), None)


def _ap_com_avatar(ap: dict) -> dict:
    av = _avatar()
    ap = json.loads(json.dumps(ap))
    ap["identidade"]["avatar_url"] = f"/api/aparencia/avatar?v={int(av.stat().st_mtime)}" if av else None
    return ap


def _segue_canal(cfg: dict) -> dict:
    """Se a legenda e o gancho SALVOS estão vazios ("" = o padrão do canal). O GET da aparência já devolve o estilo
    resolvido (ex.: "revelar"), então a tela precisa disto para marcar "Padrão do canal"."""
    salva = config.aparencia_salva(cfg)          # P12: a do canal (ou a geral, se o canal não tem a própria)
    leg = (salva.get("legenda") or {}) if isinstance(salva.get("legenda"), dict) else {}
    tit = (salva.get("titulo") or {}) if isinstance(salva.get("titulo"), dict) else {}
    leg_salva = leg.get("estilo") if salva else cfg.get("legenda_estilo", "")
    return {"legenda": leg_salva not in getattr(config, "ESTILOS_LEGENDA", []),
            "gancho": tit.get("estilo") not in getattr(config, "ESTILOS_GANCHO", [])}


def _cfg_do_canal_aparencia(canal: str) -> tuple:
    """P12: (cfg, canal) com o canal_atual trocado para ler/gravar o estilo daquele canal ("" = o padrão)."""
    canal = _canal_valido(canal) if canal else ""
    cfg = config.carregar()
    if canal:
        cfg["canal_atual"] = canal
    return cfg, canal or canais_mod.canal_padrao(cfg)


@app.get("/api/aparencia")
def ler_aparencia(canal: str = ""):
    cfg, canal = _cfg_do_canal_aparencia(canal)
    proprio = isinstance((cfg.get("aparencia_canais") or {}).get(canal), dict)
    ap = config.aparencia(cfg)
    ident, marca = ap["identidade"], ap["marca_dagua"]
    ident["nome"] = "" if config.nome_provisorio(ident["nome"]) else ident["nome"]
    ident["arroba"] = "" if config.arroba_provisoria(ident["arroba"]) else ident["arroba"]
    if not marca["mostrar"] and config.nome_provisorio(marca["texto"]):
        marca["texto"] = ""        # ligada com "SEU CANAL" (canal antigo), vai como está: a tela avisa para trocar
    return dict(_ap_com_avatar(ap), segue_canal=_segue_canal(cfg), canal=canal,
                estilo_proprio=proprio, estilo_geral=canal == canais_mod.canal_padrao(cfg))


@app.delete("/api/aparencia")
def apagar_aparencia_canal(canal: str = ""):
    """P12: o canal volta a usar o estilo geral (o de antes de ter estilo próprio)."""
    cfg, canal = _cfg_do_canal_aparencia(canal)
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        (cfg.get("aparencia_canais") or {}).pop(canal, None)
        config.salvar(cfg)
    return ler_aparencia(canal)


@app.put("/api/aparencia")
async def salvar_aparencia(request: Request, canal: str = ""):
    try:
        ap = await request.json()
    except ValueError:
        erro(400, "Os dados do estilo vieram estragados.")
    if not isinstance(ap, dict):
        erro(400, "Os dados do estilo vieram estragados.")
    ap.pop("segue_canal", None)                  # só informativo (GET)
    # bloco nulo ou de tipo errado ({"identidade": null}) volta ao padrão em vez de derrubar o servidor
    ap = config._conforme_padrao(ap, config.APARENCIA)
    ap["identidade"].pop("avatar_url", None)
    canal = _canal_valido(canal) if canal else ""
    cfg = config.carregar()                       # (já migra nome/@ antigos da aparência para Configurações)
    nova = config.mesclar(config.APARENCIA, ap)
    padrao_canal = canais_mod.canal_padrao(cfg)
    if canal and canal != padrao_canal:           # P12: estilo só deste canal (os outros ficam como estavam)
        if not isinstance(cfg.get("aparencia_canais"), dict):
            cfg["aparencia_canais"] = {}
        cfg["aparencia_canais"][canal] = nova
    else:                                         # o canal padrão usa o estilo geral (o de antes da 1.4.1)
        cfg["aparencia"] = nova
        if isinstance(cfg.get("aparencia_canais"), dict):
            cfg["aparencia_canais"].pop(padrao_canal, None)
    if not canal or canal == padrao_canal:
        # campos antigos acompanham (usados na tela final e na descrição)
        cfg["cor_destaque"] = nova["legenda"]["cor_destaque"]
        cfg["marca_dagua"] = nova["marca_dagua"]["texto"]
    dono = canais_mod.canal(cfg, canal or padrao_canal)     # 1.7.2: a marca d'água é do canal
    if dono is not None and isinstance(dono.get("identidade"), dict):
        dono["identidade"]["marca_dagua"] = nova["marca_dagua"]["texto"]
    # nome e @ moram em Configurações › Canal. Um cliente antigo que ainda mande o nome aqui só preenche
    # Configurações se lá estiver vazio/provisório (nunca troca um nome real definido em Configurações)
    ident = nova["identidade"]
    if not config.nome_provisorio(ident.get("nome")) and config.nome_provisorio(cfg.get("nome_canal")):
        cfg["nome_canal"] = str(ident["nome"]).strip()
    if not config.arroba_provisoria(ident.get("arroba")) and config.arroba_provisoria(cfg.get("arroba")):
        cfg["arroba"] = str(ident["arroba"]).strip()
    if dono is not None:                        # 1.7.2: e na identidade do canal (o lugar dela agora)
        di = dono["identidade"] if isinstance(dono.get("identidade"), dict) else canais_mod.identidade(cfg, dono["id"])
        if not config.nome_provisorio(ident.get("nome")) and config.nome_provisorio(di.get("nome")):
            di["nome"] = str(ident["nome"]).strip()
        if not config.arroba_provisoria(ident.get("arroba")) and config.arroba_provisoria(di.get("arroba")):
            di["arroba"] = str(ident["arroba"]).strip()
        dono["identidade"] = di
    ident["nome"], ident["arroba"] = "", ""
    config.salvar(cfg)
    (config.DADOS / "tela_final_sobreposicao.png").unlink(missing_ok=True)   # refaz com o nome/@ novos
    return ler_aparencia(canal)


@app.get("/api/aparencia/estilos")
def estilos():
    return [dict(e, aparencia=_ap_com_avatar(config.estilo(e["id"]))) for e in config.ESTILOS]


@app.get("/api/aparencia/opcoes")
def opcoes_aparencia():
    """Listas que a tela monta sozinha (estilos de legenda e do gancho que o motor conhece agora), para um estilo
    novo no motor aparecer na tela sem mudar a interface."""
    cfg = config.carregar()
    return {"estilos_legenda": list(getattr(config, "ESTILOS_LEGENDA", ["padrao"])),
            "estilos_gancho": list(getattr(config, "ESTILOS_GANCHO", ["atual"])),
            "gancho_padrao_canal": {c["id"]: canais_mod.estilo_padrao(cfg, c["id"])[1] for c in canais_mod.lista(cfg)},
            "legenda_padrao_canal": {c["id"]: canais_mod.estilo_padrao(cfg, c["id"])[0] for c in canais_mod.lista(cfg)}}


# ---------------------------------------------------------------- fontes dos estilos (prévia ao vivo)
FONTES = config.BASE / "fontes"
_TIPO_FONTE = {".ttf": "font/ttf", ".otf": "font/otf"}


def _fontes_permitidas() -> dict:
    """Só as fontes que existem na pasta fontes/ (todas OFL, licenças junto): nome do arquivo -> caminho."""
    try:
        return {f.name: f for f in FONTES.iterdir()
                if f.is_file() and f.suffix.lower() in _TIPO_FONTE and re.fullmatch(r"[A-Za-z0-9_-]+\.(ttf|otf)", f.name)}
    except OSError:
        return {}


@app.get("/api/fontes/{arquivo}")
def fonte(arquivo: str):
    """Arquivo de fonte para a prévia dos estilos na tela (só leitura, só a lista da pasta fontes/)."""
    caminho = _fontes_permitidas().get(arquivo)
    if caminho is None:
        erro(404, "Fonte não encontrada.")
    return FileResponse(caminho, media_type=_TIPO_FONTE[caminho.suffix.lower()],
                        headers={"Cache-Control": "public, max-age=604800"})


@app.get("/api/aparencia/avatar")
def ver_avatar():
    av = _avatar()
    if not av:
        erro(404, "Sem foto do canal.")
    return FileResponse(av)


@app.post("/api/aparencia/avatar")
async def enviar_avatar(arquivo: UploadFile = File(...)):
    from PIL import Image
    config.MARCA.mkdir(parents=True, exist_ok=True)
    try:
        img = Image.open(arquivo.file).convert("RGBA")
    except Exception:
        erro(400, "Não consegui abrir a imagem. Use PNG ou JPG.")
    lado = min(img.size)
    img = img.crop(((img.width - lado) // 2, (img.height - lado) // 2,
                    (img.width + lado) // 2, (img.height + lado) // 2)).resize((512, 512))
    for velho in (config.MARCA / "avatar.jpg",):
        velho.unlink(missing_ok=True)
    img.save(config.MARCA / "avatar.png")
    (config.DADOS / "tela_final_sobreposicao.png").unlink(missing_ok=True)
    return {"avatar_url": f"/api/aparencia/avatar?v={int(time.time())}"}


@app.get("/api/aparencia/previa.png")
def previa_aparencia(formato: str = "vertical", canal: str = ""):
    """Quadro de exemplo com o estilo aplicado (gerado pelo próprio motor de legendas)."""
    from . import legendas
    W, H = (1080, 1920) if formato == "vertical" else (1920, 1080)
    trab = config.CACHE / "previa_aparencia"
    if trab.exists():
        shutil.rmtree(trab, ignore_errors=True)
    trab.mkdir(parents=True)
    shutil.copytree(config.FONTES, trab / "fontes")
    cfg, canal = _cfg_do_canal_aparencia(canal)
    ap = config.aparencia(cfg)
    texto = ("Ela jurou que eu era o ex dela" if canais_mod.eh_motorista(cfg, canal)      # 1.7.4: nos outros, neutro
             else "Ninguém esperava esse resultado")
    a, b, c = texto.upper().split()[:3]
    palavras = [(0.0, 0.4, a, 0), (0.4, 0.8, b, 0), (0.8, 1.6, c, 0)]
    legendas.gerar_ass(palavras, 2.0, texto, ap, "rosto", {}, str(trab / "l.ass"), W, H)
    saida = trab / "previa.png"
    midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x2a2f3a:s={W}x{H}:d=1",
                 "-vf", "ass=l.ass:fontsdir=fontes", "-ss", "0.5", "-frames:v", "1", str(saida)], cwd=str(trab))
    return FileResponse(saida, media_type="image/png")


# ---------------------------------------------------------------- uploads
@app.post("/api/upload")
async def upload(arquivo: UploadFile = File(...)):
    destino_dir = config.DADOS / "uploads"
    destino_dir.mkdir(parents=True, exist_ok=True)
    nome = re.sub(r"[^\w.\- ]+", "_", Path(arquivo.filename or "video.mp4").name)
    destino = destino_dir / nome
    if destino.exists():
        destino = destino_dir / f"{destino.stem}_{uuid.uuid4().hex[:6]}{destino.suffix}"
    parcial = destino.with_name(destino.name + ".parcial")
    with open(parcial, "wb") as f:
        while True:
            bloco = await arquivo.read(8 * 1024 * 1024)
            if not bloco:
                break
            f.write(bloco)
    parcial.replace(destino)
    return {"caminho": str(destino), "nome": destino.name, "tamanho": destino.stat().st_size}


# ---------------------------------------------------------------- lotes
def _resumo_lote(lote: str) -> dict:
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    st = pipeline.status_real(lote)
    plano = pipeline.ler(lote, "plano.json")
    itens = _itens(plano)
    prontos = [c for c in itens if c.get("arquivo") and Path(c["arquivo"]).exists()]
    mini = None
    for c in prontos:
        jpg = Path(c["arquivo"]).with_suffix(".jpg")
        if jpg.exists():
            mini = _url_arquivo_lote(lote, jpg)
            break
    if not mini and dados.get("videos"):
        mini = f"/api/miniatura?lote={lote}&video={dados['videos'][0]['id']}&t=5.0"
    return {"id": lote, "nome": dados.get("nome") or lote, "criado": dados.get("criado", 0),
            "modo": dados.get("modo", "cortes"), "formato": dados.get("formato", "vertical"),
            "etapa": st.get("etapa", "na_fila"), "progresso": st.get("progresso", 0),
            "mensagem": st.get("mensagem", ""), "eta_s": st.get("eta_s"), "postar_em": dados.get("postar_em"),
            "etapa_desde": st.get("inicio"), "canal": dados.get("canal") or _canal_legado(),
            # vídeos do lote: os já preparados ou, logo após criar, os arquivos e links escolhidos
            "n_videos": len(dados.get("videos") or []) or len(dados.get("arquivos") or []) + len(dados.get("links") or []),
            "n_links": len(dados.get("links") or []),       # 1.6.3: a etapa "Baixando" só aparece com links
            "n_sugestoes": len(itens),
            "n_aprovados": sum(1 for c in itens if c.get("aprovado")), "n_prontos": len(prontos),
            "n_reservas": sum(1 for c in itens if c.get("reserva") and not c.get("aprovado")),
            "miniatura_url": mini, "noite": fila.resumo_lote(lote),    # 1.6.1 (L4): na fila da noite
            # 1.6.3: a geração atual (ou a última) foi no modo seguro ("+seguro"); falso numa geração normal
            "modo_seguro": bool(dados.get("modo_seguro"))}


@app.get("/api/lotes")
def lotes():
    if not config.LOTES.exists():
        return []
    out = [_resumo_lote(p.parent.name) for p in config.LOTES.glob("*/lote.json")]
    return sorted(out, key=lambda x: -x["criado"])


@app.post("/api/lotes")
async def criar_lote(request: Request):
    d = await request.json()
    links, caminhos = d.get("links") or [], d.get("caminhos") or []
    faltando = [c for c in caminhos if not Path(c).exists()]
    if faltando:
        erro(400, f"Não encontrei no PC: {faltando[0]}")
    if not links and not caminhos:
        erro(400, "Escolha pelo menos um vídeo, link ou pasta.")
    modo = d.get("modo", "cortes")
    formato = d.get("formato") or ("vertical" if modo == "cortes" else "horizontal")
    cfg = config.carregar()
    canal = d.get("canal") or canais_mod.canal_padrao(cfg)
    if canal not in {c["id"] for c in cfg.get("canais", [])}:
        erro(400, "Canal desconhecido.")
    refs_canal = {r["id"] for r in referencias.listar() if canais_mod.canal_da_ref(r, cfg) == canal}
    refs = [r for r in (d.get("referencias") or []) if r in refs_canal] or None   # nunca referência de outro canal
    opcoes = dict(d.get("opcoes") or {})
    if "pedido" in opcoes:                     # 1.4.1: "O que você quer neste vídeo?" (limpo e com limite)
        from .pedido import limpar_pedido
        opcoes["pedido"] = limpar_pedido(opcoes.get("pedido"))
    if "destino" in opcoes:                    # 1.6.1: só a edição tem destino; "youtube" é o de sempre (nada a gravar)
        if modo != "edicao" or opcoes.get("destino") in (None, "", "youtube"):
            opcoes.pop("destino")
        elif opcoes["destino"] not in ("curto", "os_dois"):
            erro(400, "Destino desconhecido.")
    if modo == "edicao" and (opcoes.get("narracao") or opcoes.get("tipo_video")):   # 1.4.1: tipo e narração
        try:
            opcoes = narracao.opcoes_validas(opcoes)
        except ValueError as e:
            erro(400, str(e))
    lote = pipeline.criar_lote(links, caminhos, d.get("nome") or "", modo, formato, refs, opcoes, canal)
    if d.get("quando") in ("noite", "noite_gerar"):  # 1.6.1 (L4): "Processar à noite"; 1.6.2: "e já gerar"
        fila.agendar(lote, "analisar", gerar_depois=d.get("quando") == "noite_gerar")
        return {"id": lote, "noite": fila.resumo_lote(lote)}
    pid = pipeline.iniciar_em_segundo_plano("analisar", lote)
    pipeline.status(lote, "na_fila", 0.0, "Começando…", pid=pid)
    return {"id": lote}


def _completar_item_para_ui(lote: str, c: dict) -> dict:
    c = dict(c)
    prev = config.LOTES / lote / "previas" / (c.get("previa_arquivo") or f"{c['id']}.mp4")
    c["previa_url"] = _url_arquivo_lote(lote, prev, c.get("previa_versao")) if prev.exists() else None
    if c.get("previa_estado") is None or (c.get("previa_estado") == "pronta" and not prev.exists()):
        c["previa_estado"] = "pronta" if prev.exists() else None
    if c.get("previa_estado") == "gerando" and time.time() - float(c.get("previa_desde") or 0) > 900:
        c["previa_estado"] = "erro"   # o processo da prévia morreu sem avisar
    c.setdefault("critica", None)
    c.setdefault("etiquetas", [])
    c.setdefault("ganchos_alternativos", [])
    c.setdefault("horario", "")
    return c


def _video_hdr(caminho) -> bool:
    """O vídeo original estava em HDR (o app converte para SDR em todo render). Lido do cabeçalho uma vez por
    arquivo (midia.sdr_do_arquivo guarda em cache); original apagado ou ilegível: False."""
    try:
        return bool(caminho) and "bt2020" in midia.sdr_do_arquivo(caminho)
    except Exception:  # noqa: BLE001
        return False


@app.get("/api/lotes/{lote}")
def ver_lote(lote: str):
    p = _lote_existe(lote)
    r = _resumo_lote(lote)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    st = pipeline.status_real(lote)
    cfg = pipeline.cfg_do_lote(dados)
    plano = pipeline.ler(lote, "plano.json")
    if plano:
        if plano.get("modo") == "edicao":
            plano = dict(plano, edicao=_completar_item_para_ui(lote, plano["edicao"]))
        else:
            plano = dict(plano, cortes=[_completar_item_para_ui(lote, c) for c in plano.get("cortes", [])])
    # 1.6.3: largura/altura (pixels, já com a rotação) para o aviso de 4K pesado em PC modesto. Pelo cache de
    # medidas (ffprobe uma vez por arquivo), em paralelo: a rota não fica lenta nas próximas aberturas
    from . import videos_api
    caminhos = [str(v.get("caminho") or "") for v in dados.get("videos", [])]
    if caminhos:
        import concurrent.futures as _cf
        with _cf.ThreadPoolExecutor(min(len(caminhos), 8)) as ex:
            px = dict(zip(caminhos, ex.map(videos_api.medidas_px, caminhos)))
    else:
        px = {}
    videos = [{"id": v["id"], "nome": v["nome"], "duracao": v.get("duracao", 0), "vertical": v.get("vertical", False),
               "largura": px.get(str(v.get("caminho") or ""), (None, None))[0],
               "altura": px.get(str(v.get("caminho") or ""), (None, None))[1],
               "url": f"/api/video?lote={lote}&video={v['id']}", "caminho": v.get("caminho", ""),
               "gravado_em": v.get("gravado_em"), "hilights": v.get("hilights") or [],   # P7 / H4 (1.4.1)
               "hdr": _video_hdr(v.get("caminho")),          # 1.6.2: selo "Cor do celular corrigida (HDR)"
               "miniatura_url": f"/api/miniatura?lote={lote}&video={v['id']}&t=5.0"} for v in dados.get("videos", [])]
    prontos = []
    for c in _itens(plano):
        arq = Path(c.get("arquivo") or "")
        if not c.get("arquivo") or not arq.exists():
            continue
        descricao = c.get("descricao_final", c.get("descricao", ""))
        hashtags = c.get("hashtags", _hashtags_do_lote(dados))     # as do CANAL do lote (nunca as de outro canal)
        q = c.get("qualidade_final") or {"tecnico": [], "visual": None}
        jpg = arq.with_suffix(".jpg")
        prontos.append({"item_id": c["id"], "arquivo": str(arq), "url": _url_arquivo_lote(lote, arq),
                        "duracao": c.get("duracao_final", 0),
                        # 1.6.1: a versão curta de um 16:9 sai em pé (formato_curto)
                        "formato": (c.get("formato_curto") if c.get("destino") == "curto" else None)
                        or c.get("formato") or dados.get("formato") or "vertical",
                        "titulo": c.get("titulo") or c.get("titulo_gancho", ""), "horario": c.get("horario", ""),
                        "descricao": descricao, "hashtags": hashtags,
                        "legenda_completa": f"{descricao}\n\n{hashtags}".strip(),
                        "qualidade": {"tecnico": q.get("tecnico", []), "visual": q.get("visual")},
                        "postado": _postagem(c, _redes_item(cfg, dados.get("modo", "cortes"), c))[1],
                        "postado_em": _postagem(c, _redes_item(cfg, dados.get("modo", "cortes"), c))[0],
                        "descartado": bool(c.get("descartado")),
                        "aprovado_pelo_app": bool(c.get("aprovado_pelo_app")),     # 1.6.2
                        "miniatura_url": _url_arquivo_lote(lote, jpg) if jpg.exists() else None,
                        "resultado_post": c.get("resultado_post"),
                        **comentario.do_item(c, cfg, canais_mod.canal_do_lote(dados, cfg), lote)})
        _com_versao_curta(prontos, c, lote)
    log_final = None
    if r["etapa"] == "erro":
        linhas = []
        for nome in ("log.txt", "processo.txt"):
            try:
                linhas += (p / nome).read_text(encoding="utf-8", errors="replace").splitlines()[-20:]
            except OSError:
                pass
        log_final = "\n".join(linhas) or None
    aviso = dados.get("aviso")
    return dict(r, erro=st.get("erro") or None, log_final=log_final, videos=videos, plano=plano, prontos=prontos,
                opcoes=dados.get("opcoes") or {}, avaliador=dados.get("avaliador"), aviso=aviso,
                postar_em=dados.get("postar_em"), copiado_do_cartao=bool(dados.get("copiado_do_cartao")),
                serie_faturamento_pendente=_pendente_atual(dados),
                selo_desafio=_selo_desafio(dados),
                selo_serie=dados.get("selo_serie") if isinstance(dados.get("selo_serie"), dict) else None,
                originais_apagados=pipeline.originais_sumiram(dados))


def _pendente_atual(dados: dict):
    """1.7.3: a pergunta do lote ("Quanto você fez em 13/12?") é refeita com a pergunta e a unidade de hoje do desafio
    (lotes antigos guardavam "Quanto o Danilo fez…"). Desafio desligado ou que não pede mais: sem pergunta."""
    pend = dados.get("serie_faturamento_pendente")
    if not isinstance(pend, dict) or not isinstance(pend.get("data"), str):
        return None
    try:
        from . import desafio
        cfg = config.carregar()
        d = desafio.do_canal(cfg, pend.get("canal") or dados.get("canal"))
        if not desafio.pede_valor(d) or desafio.estado(d, pend["data"])["valor_do_dia"] is not None:
            return None
        return dict(pend, pergunta=desafio.pergunta_do_dia(d, pend["data"]), unidade=d["unidade"],
                    unidade_lado=d["unidade_lado"], casas=d["casas"])
    except Exception:  # noqa: BLE001
        return pend


def _selo_desafio(dados: dict):
    """O selo do desafio deste lote (o mesmo cálculo do render): texto, se já está congelado, EP, se o desafio terminou."""
    try:
        from . import desafio
        s = desafio.selo_do_lote(config.carregar(), dados)
        return {k: s[k] for k in ("mostrar", "texto", "congelado", "ep", "terminou", "tipo", "data")}
    except Exception:  # noqa: BLE001
        return None


_SERVIDOR = {"previa_url", "previa_estado", "previa_versao", "previa_arquivo", "duracao", "duracao_estimada",
             "alerta_longo", "arquivo", "duracao_final", "qualidade_final", "descricao_final", "modos_usados",
             "inicios_trechos", "postado", "postado_em", "hashtags", "descartado", "previa_desde",
             # 1.4.0: escritos só pelo motor (registro de decisões e "desfazer poda")
             "sugestao_original", "_decisao", "sugerido_por", "trechos_antes_da_poda",
             # o que o render fez (linha "Feito com a placa de vídeo", efeitos que entraram)
             "relatorio_render", "efeitos_usados",
             "placas_borradas",           # 1.4.1: quantas placas o render borrou
             # 1.6.1: destino e versão curta têm rota própria (a tela salva o plano inteiro e não pode desfazer)
             "destino", "versao_curta", "arquivo_curto", "duracao_curta", "formato_curto", "descartado_curta",
             "erro_curta",
             # 1.6.3: a prévia travou/deu erro (escritos pelo motor; a tela salvando o plano não pode apagar o aviso)
             "previa_travou", "previa_falha",
             # 1.7.7: o tipo do vídeo tem rota própria (PUT /narracao)
             "tipo_video", "trechos_fala", "narracao", "duracao_narracao"}


def _aplicar_liberados(c: dict) -> None:
    """"Tirar bipe" / "Mostrar" da revisão: o item de `ocultar` que a pessoa liberou (`ocultar_liberado`:
    [{video, inicio, acao}]) sai da lista, mesmo que o motor o encontre de novo ao recalcular."""
    lib = c.get("ocultar_liberado")
    oc = c.get("ocultar")
    if not isinstance(lib, list) or not lib or not isinstance(oc, list):
        return

    def bate(x, l) -> bool:
        try:
            return (isinstance(x, dict) and isinstance(l, dict) and x.get("video") == l.get("video")
                    and x.get("acao") == l.get("acao") and abs(float(x.get("inicio")) - float(l.get("inicio"))) < 0.6)
        except (TypeError, ValueError):
            return False
    c["ocultar"] = [x for x in oc if not any(bate(x, l) for l in lib)]


@app.put("/api/lotes/{lote}/plano")
def salvar_plano(lote: str, novo: dict = Body(...)):
    # função comum (não async): roda numa thread, então esperar a trava não congela o servidor
    _lote_existe(lote)
    st = pipeline.status_real(lote)
    if st.get("etapa") in pipeline.ETAPAS_ATIVAS:
        erro(409, "O lote está sendo processado agora. Espere terminar para editar.")
    with config.trava(config.LOTES / lote / "plano.json"):
        return _salvar_plano_travado(lote, novo)


def _salvar_plano_travado(lote: str, novo: dict):
    atual = pipeline.ler(lote, "plano.json")
    if not atual or novo.get("modo") != atual.get("modo"):
        erro(400, "Plano inválido.")
    por_id = {c["id"]: c for c in _itens(atual) + list(atual.get("sugestoes") or []) if isinstance(c, dict) and "id" in c}
    itens_novos = [novo["edicao"]] if novo.get("modo") == "edicao" else novo.get("cortes", [])
    for c in itens_novos:
        # sugestão que a tela trouxe para os cortes (id novo, "veio_de": "S3"): leva o registro do motor junto
        velho = por_id.get(c.get("id")) or por_id.get(c.get("veio_de")) or {}
        # 1.7.7: a tela ainda não viu a troca de tipo (ex.: "Só juntar os vídeos"): as cenas dela são as de antes e não desfazem a troca
        if velho and c.get("tipo_video") != velho.get("tipo_video"):
            for k in ("trechos", "tirar_pausas", "legendas"):
                if k in velho:
                    c[k] = velho[k]
        for k in list(c.keys()):
            if k in _SERVIDOR:
                c.pop(k)
        for k in _SERVIDOR:
            if k in velho:
                c[k] = velho[k]
    plano = pipeline.recalcular(lote, novo)
    for c in _itens(plano):
        _aplicar_liberados(c)
    pipeline.gravar(lote, "plano.json", plano)
    return {"ok": True, "plano": ver_lote(lote)["plano"]}


@app.put("/api/lotes/{lote}/selo_serie")
def editar_selo_serie(lote: str, d: dict = Body(...)):
    """1.7.3: "este é o EP 7" (n) ou um texto próprio (texto) para o selo deste lote: fica congelado no lote. Com
    episódio que avança sozinho, o próximo lote passa a usar o número seguinte."""
    from . import desafio
    _lote_existe(lote)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    cfg = config.carregar()
    canal = dados.get("canal") or canais_mod.canal_padrao(cfg)
    des = desafio.do_canal(cfg, canal)
    data = dados.get("dia") or dados.get("data_gravacao") or time.strftime("%Y-%m-%d")
    fixo = {"data": data, "fixado_em": int(time.time()), "editado": True}
    if d.get("n") is not None:
        n = int(_numero(d.get("n"), 0, 0, 1000000))
        if n < 1:
            erro(400, "Número inválido.")
        fixo["texto"] = desafio.texto_do_selo(dict(des, ligado=True), data, n)
        if des["tipo"] == "episodio":
            fixo["ep"] = n
    elif isinstance(d.get("texto"), str):
        from . import legendas
        fixo["texto"] = desafio.caber(legendas.texto_tela(d["texto"]))
    else:
        erro(400, "Mande o número (n) ou o texto do selo.")
    with config.trava(config.LOTES / lote / "lote.json"):
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        dados["selo_serie"] = fixo
        pipeline.gravar_lote(lote, dados)
    if fixo.get("ep") and des["avancar"] == "por_lote":
        pipeline.avancar_episodio(canal, int(fixo["ep"]))
    return {"ok": True, "selo_serie": fixo}


@app.delete("/api/lotes/{lote}/selo_serie")
def atualizar_selo_serie(lote: str):
    """Selo da série congelado no lote: apaga para o próximo render calcular de novo (botão "Atualizar")."""
    _lote_existe(lote)
    with config.trava(config.LOTES / lote / "lote.json"):
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        dados.pop("selo_serie", None)
        pipeline.gravar_lote(lote, dados)
    return {"ok": True}


@app.put("/api/lotes/{lote}")
def editar_lote(lote: str, d: dict = Body(...)):
    """Muda o nome do lote ou o dia de postar ({nome?, postar_em?: "AAAA-MM-DD"})."""
    _lote_existe(lote)
    if "postar_em" in d and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d["postar_em"])):
        erro(400, "Data inválida.")
    with config.trava(config.LOTES / lote / "lote.json"):
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        if "nome" in d and str(d["nome"]).strip():
            dados["nome"] = str(d["nome"]).strip()[:80]
        if "postar_em" in d:
            dados["postar_em"] = d["postar_em"]
        pipeline.gravar(lote, "lote.json", dados)
    return _resumo_lote(lote)


@app.post("/api/lotes/{lote}/reagendar")
def reagendar(lote: str):
    """Redistribui os horários entre os cortes aprovados (depois de trocar um corte por uma reserva)."""
    _lote_existe(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        erro(409, "O lote está sendo processado agora.")
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json")
        if not plano or plano.get("modo") != "cortes":
            erro(400, "Só lotes de cortes têm horários.")
        cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json", {}) or {})
        plano["cortes"] = selecionar.agendar(plano["cortes"], cfg)
        pipeline.gravar(lote, "plano.json", plano)
    return {"ok": True, "plano": ver_lote(lote)["plano"]}


_login: dict = {"proc": None, "inicio": 0.0}


@app.post("/api/claude/entrar")
def claude_entrar():
    """Login na assinatura do Claude sem janela preta: roda `claude auth login`, que abre o navegador normal da
    usuária (onde ela já está logada no claude.ai). A credencial fica em CLAUDE_CONFIG_DIR (no D:)."""
    exe = selecionar.caminho_claude_code(config.carregar())
    if not exe:
        erro(404, "O Claude Code não está instalado. Rode o instalar.bat de novo.")
    p = _login.get("proc")
    if p and p.poll() is None:
        return {"ok": True, "ja_abrindo": True}
    env = pipeline.env_navegador()                  # navegador com o perfil normal do Windows
    env["CLAUDE_CONFIG_DIR"] = os.environ.get("CLAUDE_CONFIG_DIR", "")
    if not env["CLAUDE_CONFIG_DIR"]:
        env.pop("CLAUDE_CONFIG_DIR")
    env.pop("ANTHROPIC_API_KEY", None)              # na assinatura, nunca cobrar na chave da API
    log = config.DADOS / "login_claude.txt"
    pasta_tmp = config.BASE.parent / "tmp"
    with open(log, "w", encoding="utf-8") as saida:
        proc = subprocess.Popen([exe, "auth", "login", "--claudeai"], env=env, stdin=subprocess.DEVNULL,
                                stdout=saida, stderr=subprocess.STDOUT,
                                cwd=str(pasta_tmp) if pasta_tmp.is_dir() else None)   # nunca segurar a pasta app
    _login.update(proc=proc, inicio=time.time())

    def _desistir(p=proc):          # login esquecido aberto: fecha sozinho em 5 min
        if p.poll() is None:
            p.kill()
    tm = threading.Timer(300, _desistir)
    tm.daemon = True
    tm.start()
    return {"ok": True}


@app.get("/api/claude/entrar")
def claude_entrar_estado():
    """{abrindo, logado, link}: enquanto o login está aberto, a tela consulta isto. Desiste depois de 5 min."""
    p = _login.get("proc")
    abrindo = bool(p and p.poll() is None)
    if abrindo and time.time() - _login["inicio"] > 300:
        p.kill()
        abrindo = False
    link = None
    try:      # se o navegador não abriu sozinho, o Claude Code mostra o link: a tela oferece para abrir
        texto = (config.DADOS / "login_claude.txt").read_text(encoding="utf-8", errors="replace")
        m = re.search(r"https://\S+", texto)
        link = m.group(0) if m else None
    except OSError:
        pass
    pasta = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    logado = (pasta / ".credentials.json").exists() or bool(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"))
    return {"abrindo": abrindo, "logado": logado, "link": link}


_trava_pasta = threading.Lock()


@app.post("/api/escolher_pasta")
def escolher_pasta(para: str = ""):
    """Abre a janela do Windows para escolher uma pasta e devolve o caminho (ou vazio se cancelar)."""
    if not _trava_pasta.acquire(blocking=False):
        erro(409, "A janela de escolher pasta já está aberta (veja na barra de tarefas).")
    # A janela roda num processo à parte, com as pastas normais do Windows (o app troca USERPROFILE/APPDATA para
    # o D:, e a janela usaria isso para achar a Área de Trabalho: "D:\\CortesApp\\perfil\\Desktop não está
    # disponível"). Assim nada muda para os outros trabalhos do app enquanto ela está aberta.
    try:
        cfg_atual = config.carregar()
        ultima = (cfg_atual.get("pasta_downloads") if para == "downloads" else "") or cfg_atual.get("ultima_pasta") or ""
        if not (ultima and Path(ultima).exists()):       # começa no disco do app (D:), nunca no C:
            ultima = os.path.splitdrive(str(config.BASE.resolve()))[0] + os.sep if os.name == "nt" else ""
        titulo = ("Escolha onde salvar os vídeos baixados" if para == "downloads" else
                  "Escolha a pasta ou o pen drive para onde copiar os vídeos" if para == "exportar" else
                  "Escolha a pasta do pack de efeitos (sons, vídeos e imagens)" if para == "pack" else
                  "Escolha a pasta com os vídeos")
        script = (
            "import json,sys,tkinter\nfrom tkinter import filedialog\n"
            "r=tkinter.Tk();r.geometry('1x1+200+200');r.attributes('-alpha',0.0);r.attributes('-topmost',True)\n"
            "r.update();r.lift();r.focus_force()\n"
            "p=filedialog.askdirectory(parent=r,title=sys.argv[1],initialdir=sys.argv[2] or None)\n"
            "r.destroy();sys.stdout.write(json.dumps({'p':p or ''}))\n")
        py = Path(sys.executable)
        if py.name.lower() == "pythonw.exe" and py.with_name("python.exe").exists():
            py = py.with_name("python.exe")            # pythonw não devolve a resposta (sem saída padrão)
        r = subprocess.run([str(py), "-I", "-c", script, titulo, ultima], capture_output=True, text=True,
                           env=pipeline.env_navegador(), timeout=3600, encoding="utf-8")
        pasta = json.loads((r.stdout or "").strip() or "{}").get("p", "")
        if r.returncode != 0 and not pasta:
            raise RuntimeError((r.stderr or "").strip()[-200:] or f"código {r.returncode}")
    except Exception as e:
        erro(500, f"Não consegui abrir a janela de pastas ({e}). Cole o caminho da pasta no campo.")
    finally:
        _trava_pasta.release()
    if not pasta:
        return {"caminho": "", "videos": 0}
    pasta = str(Path(pasta))
    cfg = config.carregar()
    cfg["ultima_pasta"] = str(Path(pasta).parent)
    config.salvar(cfg)
    if para in ("downloads", "exportar"):
        return {"caminho": pasta, "videos": 0}
    arquivos = [x for x in Path(pasta).rglob("*") if x.suffix.lower() in pipeline.EXT_VIDEO and not pipeline._de_passagem(x)]
    segundos = 0.0
    for x in arquivos[:200]:          # duração total (para estimar o custo da IA)
        try:
            segundos += midia.info(str(x)).duracao
        except Exception:
            pass
    return {"caminho": pasta, "videos": len(arquivos), "minutos": round(segundos / 60, 1)}


@app.post("/api/abrir_site")
def abrir_site(d: dict = Body(...)):
    from . import janela
    try:
        return {"aberto": janela.abrir_site(str(d.get("url") or ""))}
    except ValueError as e:
        erro(400, str(e))


@app.post("/api/escolher_videos")
def escolher_videos():
    """1.8.1: a janela do Windows que MOSTRA os vídeos (a de pasta só mostra pastas), para pegar um ou vários. {caminhos: []} se cancelar."""
    if not _trava_pasta.acquire(blocking=False):
        erro(409, "A janela de escolher já está aberta (veja na barra de tarefas).")
    try:
        ultima = config.carregar().get("ultima_pasta_videos") or config.carregar().get("ultima_pasta") or ""
        if not (ultima and Path(ultima).exists()):       # começa no disco do app (D:), nunca no C:
            ultima = os.path.splitdrive(str(config.BASE.resolve()))[0] + os.sep if os.name == "nt" else ""
        tipos = " ".join(f"*{e} *{e.upper()}" if os.name != "nt" else f"*{e}" for e in sorted(pipeline.EXT_VIDEO))
        script = (
            "import json,sys,tkinter\nfrom tkinter import filedialog\n"
            "r=tkinter.Tk();r.geometry('1x1+200+200');r.attributes('-alpha',0.0);r.attributes('-topmost',True)\n"
            "r.update();r.lift();r.focus_force()\n"
            "p=filedialog.askopenfilenames(parent=r,title=sys.argv[1],initialdir=sys.argv[2] or None,filetypes=[('Vídeos',sys.argv[3])])\n"
            "p=r.tk.splitlist(p) if p else ()\n"
            "r.destroy();sys.stdout.write(json.dumps({'p':list(p)}))\n")
        py = Path(sys.executable)
        if py.name.lower() == "pythonw.exe" and py.with_name("python.exe").exists():
            py = py.with_name("python.exe")            # pythonw não devolve a resposta (sem saída padrão)
        r = subprocess.run([str(py), "-I", "-c", script, "Escolha um ou mais vídeos (Ctrl ou Shift marca vários)", ultima, tipos], capture_output=True,
                           text=True, env=pipeline.env_navegador(), timeout=3600, encoding="utf-8")
        escolhidos = json.loads((r.stdout or "").strip() or "{}").get("p", [])
        if r.returncode != 0 and not escolhidos:
            raise RuntimeError((r.stderr or "").strip()[-200:] or f"código {r.returncode}")
    except Exception as e:  # noqa: BLE001
        erro(500, f"Não consegui abrir a janela ({e}). Use “Outras origens” para arrastar os vídeos ou colar o caminho.")
    finally:
        _trava_pasta.release()
    caminhos = [str(p) for p in map(Path, escolhidos) if p.suffix.lower() in pipeline.EXT_VIDEO and p.is_file()]
    if caminhos:
        cfg = config.carregar()
        cfg["ultima_pasta_videos"] = str(Path(caminhos[0]).parent)
        config.salvar(cfg)
    return {"caminhos": pipeline.ordem_natural(caminhos)}


@app.post("/api/lotes/{lote}/renderizar", status_code=202)
async def renderizar(lote: str, request: Request):
    _lote_existe(lote)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    if pipeline.originais_sumiram(dados):
        erro(409, "Os vídeos originais deste lote já foram apagados pela limpeza automática "
                  "(ou mudaram de pasta). Para refazer, crie um lote novo com os vídeos.")
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        erro(409, "O lote já está sendo processado.")
    try:
        corpo = await request.json()
    except Exception:
        corpo = {}
    itens = [str(i) for i in (corpo or {}).get("itens") or []]
    plano = pipeline.ler(lote, "plano.json")
    if not plano:
        erro(400, "O lote ainda não tem sugestões.")
    if plano.get("modo") != "edicao" and not any(c.get("aprovado") for c in plano.get("cortes", [])):
        erro(400, "Nenhum corte selecionado.")
    if (corpo or {}).get("quando") == "noite":     # 1.6.1 (L4): "Gerar à noite" (com as conferências do "Gerar")
        from .fila_api import agendar_render
        agendar_render(lote, itens, corpo or {})
        return {"ok": True, "noite": fila.resumo_lote(lote)}
    fila.remover(lote)                             # gerar agora: sai da fila da noite (não gera duas vezes)
    _tirar_selo_do_app(lote, itens)                # 1.6.2: a pessoa revisou e gerou: deixa de ser "aprovado pelo app"
    pid = pipeline.iniciar_em_segundo_plano("renderizar", lote, *itens)
    pipeline.status(lote, "renderizando", 0.0, "Começando a renderização…", pid=pid)
    return {"ok": True}


def _tirar_selo_do_app(lote: str, itens: list) -> None:
    try:
        with config.trava(config.LOTES / lote / "plano.json"):
            plano = pipeline.ler(lote, "plano.json") or {}
            if plano.get("modo") == "edicao":
                alvos = [plano.get("edicao") or {}]
            else:
                alvos = [c for c in plano.get("cortes") or [] if (c.get("id") in itens if itens else c.get("aprovado"))]
            if any(a.pop("aprovado_pelo_app", None) for a in alvos):
                pipeline.gravar(lote, "plano.json", plano)
    except Exception as e:  # noqa: BLE001
        print(f"[selo aprovado pelo app] {e}", flush=True)


@app.post("/api/lotes/{lote}/reanalisar", status_code=202)
def reanalisar(lote: str):
    _lote_existe(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        erro(409, "O lote já está sendo processado.")
    fila.remover(lote)                             # 1.6.1 (L4): analisar agora tira da fila da noite
    pid = pipeline.iniciar_em_segundo_plano("analisar", lote)
    pipeline.status(lote, "na_fila", 0.0, "Recomeçando a análise…", pid=pid)
    return {"ok": True}


@app.post("/api/lotes/{lote}/previa/{item}", status_code=202)
def nova_previa(lote: str, item: str):
    _lote_existe(lote)
    plano = pipeline.ler(lote, "plano.json")
    alvo = pipeline._item(plano, item)
    if alvo is None:
        erro(404, "Corte não encontrado.")
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json")
        alvo = pipeline._item(plano, item)
        alvo["previa_estado"] = "gerando"
        alvo["previa_desde"] = time.time()
        pipeline.gravar(lote, "plano.json", plano)
    pipeline.iniciar_em_segundo_plano("previa", lote, item)
    return {"ok": True}


@app.delete("/api/lotes/{lote}")
def apagar_lote(lote: str):
    p = _lote_existe(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        erro(409, "O lote está sendo processado agora. Espere terminar para apagar.")
    # apaga tudo menos o lote.json; só no fim apaga o lote.json (se algum vídeo estiver aberto no Windows,
    # o lote continua aparecendo e dá para tentar de novo, em vez de sumir deixando GBs escondidos)
    presos = []
    for raiz, pastas, arqs in os.walk(p, topdown=False):
        for a in arqs:
            f = Path(raiz) / a
            if f.name == "lote.json" and f.parent == p:
                continue
            try:
                f.unlink()
            except OSError:
                presos.append(f.name)
        for d in pastas:
            try:
                (Path(raiz) / d).rmdir()
            except OSError:
                pass
    if presos:
        erro(409, f"Não deu para apagar {len(presos)} arquivo(s) que estão abertos (ex.: {presos[0]}). "
                  "Feche o vídeo e tente de novo.")
    shutil.rmtree(p, ignore_errors=True)   # vídeos usados por caminho (pasta do PC) não são apagados
    return {"ok": True}


@app.get("/api/lotes/{lote}/arquivo/{caminho:path}")
def arquivo_lote(lote: str, caminho: str):
    base = _lote_existe(lote).resolve()
    alvo = (base / caminho).resolve()
    if base not in alvo.parents or not alvo.is_file():
        erro(404, "Arquivo não encontrado.")
    return FileResponse(alvo)


def _caminho_video(lote: str, video: str) -> str:
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    v = next((v for v in dados.get("videos", []) if v["id"] == video), None)
    if not v or not Path(v["caminho"]).exists():
        erro(404, "Vídeo não encontrado.")
    return v["caminho"]


@app.get("/api/video")
def video_original(lote: str, video: str):
    _lote_existe(lote)
    return FileResponse(_caminho_video(lote, video), media_type="video/mp4")


@app.get("/api/miniatura")
def miniatura(lote: str, video: str, t: float = 5.0):
    _lote_existe(lote)
    src = _caminho_video(lote, video)
    pasta = config.CACHE / "miniaturas"
    pasta.mkdir(parents=True, exist_ok=True)
    import hashlib
    chave = hashlib.sha1(f"{src}|{os.path.getmtime(src)}|{t:.1f}".encode()).hexdigest()[:16]
    arq = pasta / f"{chave}.jpg"
    if not arq.exists():
        dur = midia.info(src).duracao
        tt = min(max(t, 0), max(dur - 0.5, 0))
        try:
            midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{tt:.2f}", "-i", src, "-frames:v", "1",
                         *midia.vf_com_sdr(src, "scale=480:-2"), "-q:v", "5", str(arq)])
        except RuntimeError:
            erro(404, "Sem miniatura.")
    return FileResponse(arq, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@app.get("/api/lotes/{lote}/linha_do_tempo/{video}")
def linha_do_tempo(lote: str, video: str, barras: int = 400):
    _lote_existe(lote)
    src = _caminho_video(lote, video)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    cfg = pipeline.cfg_do_lote(dados)
    tr = transcrever.transcrever(src, cfg)
    import numpy as np
    db = pausas.energia(src)
    dur = float(tr.get("duracao") or len(db) * pausas.PASSO)
    barras = max(20, min(int(barras), 2000))
    if len(db):
        partes = np.array_split(db, barras)
        vals = np.array([float(np.max(p)) if len(p) else -90.0 for p in partes])
        lo, hi = np.percentile(vals, 5), np.percentile(vals, 99)
        norm = np.clip((vals - lo) / max(hi - lo, 1e-6), 0, 1)
    else:
        norm = np.zeros(barras)
    fala, atual = [], None
    for s in tr["segmentos"]:
        if atual and s["ini"] - atual[1] < 1.0:
            atual[1] = s["fim"]
        else:
            if atual:
                fala.append(atual)
            atual = [s["ini"], s["fim"]]
    if atual:
        fala.append(atual)
    reac = pausas.reacoes(tr["palavras"], db)
    return {"duracao": round(dur, 2), "barras": [round(float(x), 3) for x in norm],
            "reacoes": [[float(a), float(b)] for a, b in reac], "fala": [[float(a), float(b)] for a, b in fala]}


@app.get("/api/lotes/{lote}/transcricao/{video}")
def transcricao(lote: str, video: str):
    _lote_existe(lote)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    tr = transcrever.transcrever(_caminho_video(lote, video), pipeline.cfg_do_lote(dados))
    return {"segmentos": tr["segmentos"]}


def _redes(cfg: dict, modo: str) -> list:
    return list(cfg.get("redes_edicao" if modo == "edicao" else "redes_cortes") or [])


def _redes_item(cfg: dict, modo: str, c: dict) -> list:
    """1.6.1: edição com destino "curto" vai para as redes de vídeo curto; "os dois" (com a curta pronta) usa as duas
    listas: a longa fica com as de edição e a curta com as de cortes (ver _com_versao_curta)."""
    if modo != "edicao" or not c.get("versao_curta"):
        return _redes(cfg, modo)
    if c.get("destino") == "curto":
        return _redes(cfg, "cortes")
    if c.get("destino") == "os_dois" and c.get("arquivo_curto"):
        return list(dict.fromkeys(_redes(cfg, "edicao") + _redes(cfg, "cortes")))
    return _redes(cfg, modo)


def _postagem(c: dict, redes: list) -> tuple:
    """(postado_em {rede: bool}, postado = todas as redes marcadas)."""
    em = {r: bool((c.get("postado_em") or {}).get(r)) for r in redes}
    if c.get("postado") and not any(em.values()):   # marcação antiga ("Já postei" geral)
        em = {r: True for r in redes}
    return em, bool(em) and all(em.values())


# ---------------------------------------------------------------- biblioteca
def _com_versao_curta(lista: list, c: dict, lote: str) -> None:
    """1.6.1 "Os dois": a versão curta (…_reels.mp4) entra logo depois da longa, com `versao: "curta"` (a longa
    fica `versao: "longa"`). Mesmo item_id: postar/descrição são do mesmo vídeo."""
    curto = Path(c.get("arquivo_curto") or "")
    if c.get("destino") != "os_dois" or not c.get("arquivo_curto") or not curto.exists() or not lista \
            or lista[-1].get("item_id") != c.get("id"):     # só "os dois" tem duas versões (curto velho não aparece)
        return
    longa = lista[-1]
    longa["versao"] = "longa"
    cfg = config.carregar()
    redes_l, redes_c = _redes(cfg, "edicao"), _redes(cfg, "cortes")
    em = dict(longa.get("postado_em") or {})
    longa["postado_em"] = {r: bool(em.get(r)) for r in redes_l}
    longa["postado"] = bool(redes_l) and all(longa["postado_em"].values())
    em_c = {r: bool(em.get(r)) for r in redes_c}
    jpg = curto.with_suffix(".jpg")
    lista.append(dict(longa, versao="curta", **({"arquivo": str(curto)} if "arquivo" in longa else {}),
                      url=_url_arquivo_lote(lote, curto),
                      descartado=bool(c.get("descartado_curta", c.get("descartado"))),   # lote antigo: o do item
                      duracao=c.get("duracao_curta") or 0, formato=c.get("formato_curto") or longa.get("formato")
                      or c.get("formato") or "horizontal", postado_em=em_c, postado=bool(em_c) and all(em_c.values()),
                      miniatura_url=_url_arquivo_lote(lote, jpg) if jpg.exists() else longa.get("miniatura_url"),
                      **({"criado": curto.stat().st_mtime} if "criado" in longa else {})))


@app.get("/api/cortes")
def biblioteca(busca: str = "", filtro: str = "todos", ordem: str = "recentes"):
    out = []
    cfg = config.carregar()
    if not config.LOTES.exists():
        return out
    for p in config.LOTES.glob("*/lote.json"):
        lote = p.parent.name
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        modo = dados.get("modo", "cortes")
        if filtro in ("cortes", "edicao") and modo != filtro:
            continue
        for c in _itens(pipeline.ler(lote, "plano.json")):
            arq = Path(c.get("arquivo") or "")
            if not c.get("arquivo") or not arq.exists():
                continue
            descricao = c.get("descricao_final", c.get("descricao", ""))
            hashtags = c.get("hashtags", _hashtags_do_lote(dados))
            titulo = c.get("titulo") or c.get("titulo_gancho", "")
            texto = f"{titulo} {descricao} {hashtags}".lower()
            if busca and busca.lower() not in texto:
                continue
            jpg = arq.with_suffix(".jpg")
            visual = (c.get("qualidade_final") or {}).get("visual") or {}
            out.append({"lote": lote, "item_id": c["id"], "titulo": titulo, "url": _url_arquivo_lote(lote, arq),
                        "miniatura_url": _url_arquivo_lote(lote, jpg) if jpg.exists() else None,
                        "duracao": c.get("duracao_final", 0),
                        "formato": (c.get("formato_curto") if c.get("destino") == "curto" else None)
                        or c.get("formato", "vertical"),
                        "criado": arq.stat().st_mtime, "horario": c.get("horario", ""),
                        "postado": _postagem(c, _redes_item(cfg, modo, c))[1], "postado_em": _postagem(c, _redes_item(cfg, modo, c))[0],
                        # P1 (1.4.1): o item pode ter dia próprio (sobra agendada para outro dia)
                        "dia": c.get("postar_em") or dados.get("postar_em")
                        or time.strftime("%Y-%m-%d", time.localtime(dados.get("criado", 0))),
                        "descricao": descricao, "hashtags": hashtags,
                        "legenda_completa": f"{descricao}\n\n{hashtags}".strip(), "nota_visual": visual.get("nota"),
                        "modo": modo, "lote_nome": dados.get("nome") or lote, "avaliador": dados.get("avaliador"),
                        "descartado": bool(c.get("descartado")),
                        "aprovado_pelo_app": bool(c.get("aprovado_pelo_app")),     # 1.6.2: à noite, sem revisão
                        "resultado_post": c.get("resultado_post"), "canal": canais_mod.canal_do_lote(dados, cfg),
                        **comentario.do_item(c, cfg, canais_mod.canal_do_lote(dados, cfg), lote)})
            _com_versao_curta(out, c, lote)
    if ordem == "nota":
        out.sort(key=lambda x: -(x["nota_visual"] or 0))
    else:
        out.sort(key=lambda x: -x["criado"])
    return out


@app.put("/api/cortes/{lote}/{item}")
def editar_corte(lote: str, item: str, d: dict = Body(...)):
    _lote_existe(lote)
    # 1.8.4: marcou à mão um vídeo agendado no Instagram: ele sai da fila ANTES (se não der para tirar, não diz que marcou)
    from .redes import base as _redes_base, postagens
    em = d.get("postado_em")
    reels = d.get("postado", em.get("reels") if isinstance(em, dict) else None)
    ag = None
    try:
        if reels:
            ag = postagens.resolvido_a_mao(lote, item, True)
        elif d.get("descartado"):
            ag = postagens.resolvido_a_mao(lote, item, False, "curta" if d.get("versao") == "curta" else "unica")
        elif reels is not None:
            postagens.desmarcado_a_mao(lote, item)
    except (_redes_base.ErroRede, OSError):
        erro(503, "Não consegui mexer na fila do Instagram agora. Tente de novo, para o vídeo não sair duas vezes.")
    with config.trava(config.LOTES / lote / "plano.json"):
        r = _editar_corte_travado(lote, item, d)
    return {**r, "agendamento": ag} if ag else r


def _editar_corte_travado(lote: str, item: str, d: dict):
    plano = pipeline.ler(lote, "plano.json")
    alvo = pipeline._item(plano, item)
    if alvo is None:
        erro(404, "Vídeo não encontrado.")
    cfg = config.carregar()
    redes = _redes_item(cfg, (pipeline.ler(lote, "lote.json", {}) or {}).get("modo", "cortes"), alvo)
    em, _ = _postagem(alvo, redes)
    if "postado" in d:                 # "Já postei" geral marca/desmarca todas as redes
        em = {r: bool(d["postado"]) for r in redes}
    if isinstance(d.get("postado_em"), dict):
        em.update({r: bool(v) for r, v in d["postado_em"].items() if r in redes})
    alvo["postado_em"] = em
    alvo["postado"] = bool(em) and all(em.values())
    if "descricao" in d:
        alvo["descricao_final"] = str(d["descricao"])
    if "hashtags" in d:
        alvo["hashtags"] = str(d["hashtags"])
    if "titulo" in d:
        alvo["titulo"] = str(d["titulo"])
    if "descartado" in d:              # "Não vou postar": sai da fila de postagem (o vídeo continua na pasta)
        # 1.6.1: "os dois" tem duas versões; a curta guarda o seu (a longa e o vídeo único usam "descartado")
        alvo["descartado_curta" if d.get("versao") == "curta" else "descartado"] = bool(d["descartado"])
    if "postado" in d or "postado_em" in d or "descartado" in d:
        pipeline.registrar_decisoes(lote, plano, "postado")      # nunca levanta erro
    pipeline.gravar(lote, "plano.json", plano)
    try:
        pipeline._agenda(lote, pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json", {}) or {}))
    except OSError:
        pass
    return {"ok": True}


@app.get("/api/custo_ia")
def custo_ia(minutos: float = 36.0, canal: str = "", cortes: int = 0, mais_sugestoes: str = "", total: int = 0):
    """Quanto um lote custaria com a chave da API, por modelo (estimativa). 1.7.2: com `canal`, usa as regras do lote
    DELE (cortes, reservas e "Mais sugestões", que pede mais cortes ao Claude); `cortes` = a quantidade escolhida na
    tela do lote; `mais_sugestoes` = "1"/"0" simula a opção ligada/desligada (a tela do canal mostra antes de salvar)."""
    cfg = config.carregar()
    lt = dict(canais_mod.lote(cfg, _canal_valido(canal)) if canal else
              {"cortes": cfg.get("cortes_por_lote", 5), "reserva": cfg.get("cortes_reserva", 2)})
    if cortes > 0:
        lt["cortes"] = min(int(cortes), 20)
    if mais_sugestoes in ("0", "1"):
        lt["mais_sugestoes"] = mais_sugestoes == "1"
    if total > 0:
        lt["sugestoes_total"] = int(total)
    _total, extras = canais_mod.sugestoes(lt)
    n = int(lt.get("cortes") or 5) + int(lt.get("reserva") or 0) + extras
    return {"minutos": minutos, "modelo_atual": cfg.get("modelo_claude"), "n_cortes": n, "extras_ia": extras,
            "modelos": selecionar.estimar_custo(minutos, bool(cfg.get("critico_editorial", True)), n)}


@app.get("/api/uso_ia")
def uso_ia():
    """Medidor de gastos com IA no mês (chave da API) e o equivalente consumido da assinatura."""
    cfg = config.carregar()
    return dict(selecionar.uso_do_mes(), limite_usd=float(cfg.get("limite_mensal_usd") or 0))


@app.get("/api/limpeza")
def previa_limpeza(incluir_cartao: bool = False):
    from . import limpeza
    r = limpeza.executar(simular=True, incluir_cartao=incluir_cartao)
    cfg = config.carregar()
    return {"liberaria_gb": round(r["bytes"] / 1e9, 2), "itens": r["itens"],
            "ativa": bool(cfg.get("limpeza_ativa", True)), "dias": cfg.get("limpeza_dias", 3)}


@app.post("/api/limpeza")
def rodar_limpeza(incluir_cartao: bool = False):
    """incluir_cartao=true: apaga também as cópias do cartão SD de lotes prontos (só com confirmação da usuária)."""
    from . import limpeza
    cfg = dict(config.carregar(), limpeza_ativa=True)
    r = limpeza.executar(cfg=cfg, incluir_cartao=incluir_cartao)
    _cache_ocupado["t"] = 0
    return {"liberado_gb": round(r["bytes"] / 1e9, 2), "itens": r["itens"]}


def _atualizar_baixador_diario():
    """Uma vez por dia, atualiza o baixador de vídeos (yt-dlp) em segundo plano."""
    marca = config.CACHE / "yt_dlp_atualizado.txt"
    hoje = time.strftime("%Y-%m-%d")
    if marca.exists() and marca.read_text().strip() == hoje:
        return
    try:
        if pipeline.atualizar_baixador() == "ok":
            config.CACHE.mkdir(parents=True, exist_ok=True)
            marca.write_text(hoje)
    except Exception:
        pass


def _limpeza_periodica():
    from . import limpeza
    while True:
        try:
            limpeza.executar()
        except Exception:
            pass
        time.sleep(6 * 3600)


@app.post("/api/abrir_pasta")
async def abrir_pasta(request: Request):
    """Abre no Explorador do Windows a pasta dos vídeos prontos (ou de dados/downloads)."""
    d = await request.json()
    alvo = d.get("alvo", "prontos")
    if alvo == "arquivo":   # mostra o arquivo selecionado no Explorador (vídeo pronto de um lote)
        base = _lote_existe(d.get("lote", "")).resolve()
        arq = (base / str(d.get("caminho", ""))).resolve()
        if base not in arq.parents or not arq.is_file():
            erro(404, "Arquivo não encontrado.")
        from . import explorador
        explorador.mostrar(arq)            # só no Windows; vírgula no nome do vídeo: ver explorador.py
        return {"ok": True, "caminho": str(arq)}
    if alvo == "download":    # 1.7.8: mostra o arquivo baixado no Explorador
        x = next((x for x in _downloads_lista() if x["id"] == d.get("id")), None)
        if not x or not x.get("arquivo") or not Path(x["arquivo"]).is_file():
            erro(404, "O arquivo não está mais na pasta.")
        from . import explorador
        explorador.mostrar(Path(x["arquivo"]))
        return {"ok": True, "caminho": x["arquivo"]}
    if alvo == "prontos":
        pasta = _lote_existe(d.get("lote", "")) / "prontos"
    elif alvo == "downloads":
        pasta = config.DADOS / "downloads"
    else:
        pasta = config.DADOS
    pasta.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(str(pasta))   # noqa: S606 (só pastas do próprio app)
    return {"ok": True, "caminho": str(pasta)}


# ---------------------------------------------------------------- downloads
_DL_ARQ = config.DADOS / "downloads" / "downloads.json"
_dl_trava = threading.Lock()
_dl_estado: dict = {}
_dl_cancelar: set = set()          # ids de downloads que a usuária mandou cancelar


def _plataforma(url: str) -> str:
    u = url.lower()
    for chave, nome in (("youtu", "youtube"), ("tiktok", "tiktok"), ("instagram", "instagram"),
                        ("twitch", "twitch"), ("kick.com", "kick"), ("drive.google", "drive"), ("docs.google", "drive")):
        if chave in u:
            return nome
    host = "." + re.sub(r"^https?://", "", u).split("/")[0]
    return "facebook" if host.endswith((".facebook.com", ".fb.watch", ".fb.com")) else "outro"


def _dl_carregar():
    if not _dl_estado and _DL_ARQ.exists():
        try:
            for d in json.loads(_DL_ARQ.read_text(encoding="utf-8")):
                if d["estado"] in ("na_fila", "baixando"):
                    d.update(estado="erro", erro="O app foi fechado durante o download. Tente de novo.")
                _dl_estado[d["id"]] = d
        except (json.JSONDecodeError, OSError, KeyError):
            pass


def _dl_salvar():
    config.gravar_atomico(_DL_ARQ, json.dumps(list(_dl_estado.values()), ensure_ascii=False, indent=1))


def _downloads_lista() -> list:
    with _dl_trava:
        _dl_carregar()
        for d in _dl_estado.values():   # arquivo apagado pela limpeza (ou pela usuária)
            if d.get("estado") == "pronto" and d.get("arquivo") and not Path(d["arquivo"]).exists():
                resta = next((a for a in [*(d.get("arquivos") or []), *(d.get("audios") or [])] if Path(a).exists()), None)
                if resta:                # 1.8.0: vieram vários e só alguns saíram
                    d["arquivo"] = resta
                    continue
                d.update(estado="erro", erro="O arquivo foi apagado para liberar espaço.", arquivo=None,
                         miniatura_url=None)
        return sorted(_dl_estado.values(), key=lambda d: -d["criado"])


def _dl_trabalhar(did: str, qualidade: str, depois: str, modo: str):
    d = _dl_estado[did]
    destino = Path(d["pasta"]) if d.get("pasta") else config.DADOS / "downloads" / did
    (config.DADOS / "downloads" / did).mkdir(parents=True, exist_ok=True)   # miniatura fica sempre no app

    def prog(p, linha, extra=None):
        m_vel = re.search(r"at\s+([\d.]+\s*\w+/s)", linha)
        m_eta = re.search(r"ETA\s+([\d:]+)", linha)
        with _dl_trava:
            d.update(progresso=round(p, 3), velocidade=m_vel.group(1) if m_vel else d.get("velocidade"),
                     eta=m_eta.group(1) if m_eta else d.get("eta"), estado="baixando", **(extra or {}))

    try:
        with _dl_trava:
            d["estado"] = "baixando"
            _dl_salvar()
        arqs = pipeline.baixar_link(d["url"], destino, qualidade, prog, cancelar=lambda: did in _dl_cancelar)
        # 1.4.1: áudio do Drive (narração) vem separado dos vídeos; 1 vídeo + 1 áudio = sugestão de narração
        # 1.6.3: o .3gp só de voz (gravador do Android) é áudio; o .3gp com imagem continua vídeo (narracao.e_audio)
        audios = [a for a in arqs if narracao.e_audio(a)]
        so_videos = [a for a in arqs if a not in audios]
        arq = (so_videos or audios)[0]
        e_audio = not so_videos
        inf = SimpleNamespace(duracao=narracao.duracao(arq)) if e_audio else midia.info(arq)
        mini = config.DADOS / "downloads" / did / "miniatura.jpg"   # nunca suja a pasta da usuária
        try:
            midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{min(5, inf.duracao / 2):.1f}", "-i", arq,
                         "-frames:v", "1", *midia.vf_com_sdr(arq, "scale=480:-2"), "-q:v", "5", str(mini)])
        except RuntimeError:
            pass
        with _dl_trava:
            d.update(estado="pronto", progresso=1.0, arquivo=arq, arquivos=list(so_videos or audios), audios=audios,
                     sugestao_narracao=({"video": so_videos[0], "narracao": audios[0]}
                                        if len(so_videos) == 1 and len(audios) == 1 else None),
                     tamanho=sum(os.path.getsize(a) for a in arqs if os.path.exists(a)), duracao=round(inf.duracao, 1),
                     titulo=d["titulo"] if d["titulo"] != d["url"] else Path(arq).stem.rsplit("_", 1)[0].replace("_", " "),
                     miniatura_url=f"/api/downloads/{did}/miniatura" if mini.exists() else None,
                     velocidade=None, eta=None)
        n = len(arqs)
        quantos = f"{n} {'áudio' if e_audio else 'vídeo'}{'s' if n != 1 else ''}"
        pipeline.evento("download", "Download pronto", f"{quantos} · {d['titulo'][:60]}" if d["titulo"] != d["url"] else quantos, nivel="ok")
        if e_audio:
            with _dl_trava:
                d["audio"] = True
        if depois == "criar_lote" and not e_audio:
            formato = "vertical" if (modo or "cortes") == "cortes" else "horizontal"
            lote = pipeline.criar_lote([], so_videos, d["titulo"][:40], modo or "cortes", formato, None, {})
            pipeline.iniciar_em_segundo_plano("analisar", lote)
            with _dl_trava:
                d["lote"] = lote
    except pipeline.DownloadCancelado:
        with _dl_trava:
            _dl_estado.pop(did, None)
            _dl_cancelar.discard(did)
            _dl_salvar()
        return
    except Exception as e:
        with _dl_trava:
            from . import contas_sites
            d.update(estado="erro", erro=str(e)[-600:], pede_login=contas_sites.site_do_link(d["url"]) if isinstance(e, pipeline.PedeLogin) else None)
        pipeline.evento("download", "Download com erro", str(e)[-200:], nivel="erro")
    with _dl_trava:
        _dl_salvar()


@app.get("/api/downloads")
def downloads():
    return _downloads_lista()


def _pasta_downloads_valida(pasta: str, lembrar: bool = True) -> str:
    """Pasta escolhida pela usuária para os downloads ("" = pasta do app). Regra 0: se o app está fora do C:,
    nada de downloads no C:. A escolha fica lembrada na configuração."""
    if pasta:
        p = Path(pasta)
        if not p.is_absolute():
            erro(400, "Escolha a pasta pelo botão (precisa ser um caminho completo, como D:\\Videos).")
        unidade_app = os.path.splitdrive(str(config.BASE.resolve()))[0].upper()
        unidade = os.path.splitdrive(str(p))[0].upper()
        if os.name == "nt" and unidade == "C:" and unidade_app != "C:":
            erro(400, "Essa pasta fica no disco C:, e o app está configurado para não gravar nada lá. "
                      "Escolha uma pasta no D: (ou em outro disco).")
        try:
            p.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            erro(400, f"Não consegui usar essa pasta ({e}).")
        pasta = str(p)
    cfg = config.carregar()
    if lembrar and cfg.get("pasta_downloads", "") != pasta:
        cfg["pasta_downloads"] = pasta
        config.salvar(cfg)
    return pasta


@app.post("/api/downloads")
async def novo_download(request: Request):
    d = await request.json()
    url = (d.get("url") or "").strip()
    if not re.match(r"https?://", url):
        erro(400, "Cole um link começando com http:// ou https://")
    som = d.get("formato") if d.get("formato") in pipeline.TIPOS_AUDIO else None      # 1.7.9: só o som (MP3, M4A ou WAV)
    if som and _plataforma(url) == "drive":
        erro(400, "Do Google Drive o arquivo vem como está lá. Escolha “Vídeo (MP4)”.")
    pasta = _pasta_downloads_valida((d.get("pasta") or "").strip(), lembrar=not d.get("de_novo"))
    did = uuid.uuid4().hex[:10]
    with _dl_trava:
        _dl_carregar()
        _dl_estado[did] = {"id": did, "url": url, "pasta": pasta, "plataforma": _plataforma(url), "titulo": url, "progresso": 0.0,
                           "velocidade": None, "eta": None, "estado": "na_fila", "erro": None, "arquivo": None,
                           "duracao": None, "miniatura_url": None, "criado": time.time(), "lote": None,
                           "formato": som or "mp4",
                           # 1.8.3: para "entrar e tentar de novo" repetir o mesmo pedido
                           "pedido": {"qualidade": d.get("qualidade", "1080p"), "depois": d.get("depois", "nada"), "modo": d.get("modo", "cortes")}}
        _dl_salvar()
    threading.Thread(target=_dl_trabalhar, args=(did, som or d.get("qualidade", "1080p"), "nada" if som else d.get("depois", "nada"),
                                                 d.get("modo", "cortes")), daemon=True).start()
    return {"id": did}


@app.get("/api/downloads/{did}/miniatura")
def miniatura_download(did: str):
    d = next((x for x in _downloads_lista() if x["id"] == did), None)
    if not d or not d.get("arquivo"):
        erro(404, "Sem miniatura.")
    jpg = config.DADOS / "downloads" / did / "miniatura.jpg"
    if not jpg.exists():
        jpg = Path(d["arquivo"]).with_suffix(".jpg")      # downloads antigos
    if not jpg.exists():
        erro(404, "Sem miniatura.")
    return FileResponse(jpg)


@app.post("/api/downloads/consultar")
def consultar_link(d: dict = Body(...)):
    """1.7.9: o que o link tem (título, duração e qualidades com o tamanho aproximado), antes de baixar."""
    from .links_seguros import link_valido
    url = str(d.get("url") or "").strip()
    if not link_valido(url):
        erro(400, "Cole um link começando com http:// ou https://")
    return pipeline.consultar_link(url)


@app.get("/api/downloads/{did}/audio")
def ouvir_download(did: str):
    """1.7.8: o áudio baixado, para ouvir no app (a barra avança e volta: o FileResponse atende pedaços)."""
    d = next((x for x in _downloads_lista() if x["id"] == did), None)
    arq = Path((d or {}).get("arquivo") or "")
    if not d or not d.get("audio") or not arq.is_file():
        erro(404, "Áudio não encontrado.")
    from .musica_api import TIPOS
    return FileResponse(arq, media_type=TIPOS.get(arq.suffix.lower(), "application/octet-stream"))


@app.delete("/api/downloads/{did}")
def apagar_download(did: str):
    with _dl_trava:
        _dl_carregar()
        d = _dl_estado.get(did)
        if not d:
            erro(404, "Download não encontrado.")
        if d["estado"] in ("na_fila", "baixando"):
            if "drive.google" in d["url"] and "/folders/" in d["url"]:
                _dl_cancelar.add(did)        # a pasta do Drive para no próximo bloco; o que já baixou fica
                return {"ok": True, "cancelando": True}
            erro(409, "Espere o download terminar para remover.")
        _dl_estado.pop(did)
        _dl_salvar()
    usado = any(did in json.dumps(pipeline.ler(p.parent.name, "lote.json", {}) or {})
                for p in config.LOTES.glob("*/lote.json")) if config.LOTES.exists() else False
    if not usado and not d.get("pasta"):   # só apaga se nenhum lote usa; pasta da usuária nunca é apagada
        shutil.rmtree(config.DADOS / "downloads" / did, ignore_errors=True)
    elif d.get("pasta"):
        shutil.rmtree(config.DADOS / "downloads" / did, ignore_errors=True)   # só a miniatura
    return {"ok": True}


# ---------------------------------------------------------------- referências
def _ref_para_ui(r: dict, fila: list | None = None, vivo: bool | None = None) -> dict:
    st = r.get("status") or {}
    etapa = st.get("etapa", "na_fila")
    fila = referencias.na_fila() if fila is None else fila
    vivo = referencias._trabalhador_vivo() if vivo is None else vivo
    erro_st = st.get("erro") or None
    if etapa in ("na_fila", "buscando", "analisando", "escrevendo") and (r["id"] not in fila or not vivo):
        etapa, erro_st = "erro", "A análise parou no meio (o app ou o PC foi fechado). Clique em Tentar de novo."
    anterior = r.get("guia_anterior") or None
    return {"id": r["id"], "nome": r.get("nome", ""), "links": r.get("links", []), "ativa": bool(r.get("ativa")),
            "canal": r.get("canal") or _canal_legado(), "tema": r.get("tema", ""),
            "analise_leve": bool(r.get("analise_leve")), "observacao": r.get("observacao", ""),
            "guia": r.get("guia", ""), "resumo": r.get("resumo", ""),
            "videos": [{"titulo": v.get("titulo", ""), "url": v.get("url"),
                        "duracao_total_s": v.get("duracao_total_s"), "cortes_por_minuto": v.get("cortes_por_minuto"),
                        "palavras_por_minuto": v.get("palavras_por_minuto")} for v in r.get("videos", [])],
            "status": {"etapa": "pronto" if etapa == "pronta" else etapa, "mensagem": st.get("mensagem", ""),
                       "erro": erro_st, "atual": st.get("atual") or 0, "total": st.get("total") or 0,
                       "posicao_fila": fila.index(r["id"]) if r["id"] in fila else None},
            "assistidos": int(r.get("assistidos") or 0), "tentados": int(r.get("tentados") or 0),
            "completo": bool(r.get("guia")) and not r.get("analise_leve")
                        and int(r.get("assistidos") or 0) >= min(4, max(int(r.get("tentados") or 0), 1)),
            "titulos_lidos": len(r.get("videos") or []) if r.get("analise_leve") else 0,
            "analisado": r.get("analisado") or r.get("criado"),
            "bloqueados": r.get("bloqueados") or [], "guia_editado": bool(r.get("guia_editado")),
            "guia_anterior": anterior}


def _precisa_claude():
    """No modo Sem IA o guia viraria só números (pior que o atual): assistir aos vídeos precisa do Claude."""
    if config.carregar().get("acesso_claude", "assinatura") == "offline":
        erro(409, "Para assistir aos vídeos e escrever o guia, o Claude precisa estar ligado "
                  "(Configurações › Acesso ao Claude). No modo Sem IA o guia atual continua valendo.")


@app.get("/api/referencias")
def listar_referencias(canal: str = ""):
    fila, vivo = referencias.na_fila(), referencias._trabalhador_vivo()
    return [_ref_para_ui(r, fila, vivo) for r in referencias.listar() if not canal or (r.get("canal") or _canal_legado()) == canal]


@app.post("/api/referencias/completar", status_code=202)
def completar_referencias(canal: str = ""):
    """Põe na fila todas as referências do canal com guia incompleto (só títulos), uma por vez."""
    _precisa_claude()
    ids = [r["id"] for r in referencias.listar() if (not canal or (r.get("canal") or _canal_legado()) == canal)
           and not _ref_para_ui(r)["completo"]]
    for rid in ids:
        referencias._status(rid, "na_fila", "Na fila para assistir aos vídeos")
        referencias.iniciar_em_segundo_plano(rid)
    return {"ok": True, "n": len(ids)}


@app.get("/api/canais")
def canais():
    cfg = config.carregar()
    return {"canais": [canais_mod.para_ui(cfg, c["id"]) for c in canais_mod.lista(cfg)],
            "padrao": canais_mod.canal_padrao(cfg),
            "tipos": [{"id": k, "nome": t["nome"], "descricao": t["descricao"]} for k, t in canais_mod.TIPOS.items()
                      if t.get("disponivel")]}


# ---------------------------------------------------------------- série do canal (selo "DIA N · META") e faturamento
_TIPOS_SERIE = ("dia", "episodio", "livre")


def _numero(v, padrao: float = 0.0, minimo: float = 0.0, maximo: float = 1e9) -> float:
    try:
        n = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return padrao
    if n != n or n in (float("inf"), float("-inf")):
        return padrao
    return min(max(n, minimo), maximo)


def _n_da_serie(sel: dict) -> None:
    """Série "Dia N": o N é contado a partir do dia em que a série começou (comeco = AAAA-MM-DD; dia 1 = começo)."""
    import datetime as _dt
    if sel.get("tipo", "dia") != "dia" or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(sel.get("comeco") or "")):
        return
    try:
        comeco = _dt.date.fromisoformat(sel["comeco"])
    except ValueError:
        return
    sel["n"] = max(1, (_dt.date.today() - comeco).days + 1)


def _canal_da_serie(cfg: dict, canal: str) -> dict:
    c = next((c for c in cfg.get("canais", []) if isinstance(c, dict) and c.get("id") == canal), None)
    if c is None:
        erro(404, "Canal não encontrado.")
    return c


def _serie_para_ui(cfg: dict, canal: str) -> dict:
    sel = config.selo_serie(cfg, canal)
    c = _canal_da_serie(cfg, canal)
    proprio = c.get("selo_serie") if isinstance(c.get("selo_serie"), dict) else {}
    dias = proprio.get("dias") if isinstance(proprio.get("dias"), dict) else {}
    return dict(sel, tipo=proprio.get("tipo") or sel.get("tipo") or "dia", comeco=proprio.get("comeco") or "", dias=dias)


# ---------------------------------------------------------------- hashtags do canal
def _limpar_hashtags(texto) -> str:
    """"motorista, #Uber 99pop" -> "#motorista #Uber #99pop": "#" automático, sem espaços, sem repetir, até 30."""
    vistas, out = set(), []
    for parte in re.split(r"[\s,;]+", str(texto or "")):
        t = re.sub(r"[^\w]", "", parte.lstrip("#"))[:60]
        if t and t.lower() not in vistas:
            vistas.add(t.lower())
            out.append("#" + t)
    return " ".join(out[:30])


_HASHTAGS_CACHE: dict = {}


def _hashtags_do_lote(dados: dict) -> str:
    """Hashtags fixas do canal do lote (modo Claude e Edição não gravam hashtags no corte). Uma leitura por canal
    enquanto a config não muda (a biblioteca chama isto por corte)."""
    try:
        mtime = config.CONFIG_FILE.stat().st_mtime if config.CONFIG_FILE.exists() else 0
        chave = ((dados or {}).get("canal") or "", mtime)
        if chave not in _HASHTAGS_CACHE:
            from . import heuristica
            if len(_HASHTAGS_CACHE) > 32:
                _HASHTAGS_CACHE.clear()
            _HASHTAGS_CACHE[chave] = heuristica.hashtags_do_canal(pipeline.cfg_do_lote(dados or {}))
        return _HASHTAGS_CACHE[chave]
    except Exception:  # noqa: BLE001
        return ""


def _hashtags_efetivas(cfg: dict, canal: str) -> str:
    from . import heuristica
    return heuristica.hashtags_do_canal(dict(cfg, canal=canal))


@app.get("/api/canais/{canal}/hashtags")
def ver_hashtags(canal: str):
    """Hashtags que valem para o canal agora."""
    cfg = config.carregar()
    _canal_da_serie(cfg, canal)
    return {"hashtags": _hashtags_efetivas(cfg, canal)}


@app.put("/api/canais/{canal}/hashtags")
def salvar_hashtags(canal: str, d: dict = Body(...)):
    """{hashtags: "#a #b"} -> canais[i].hashtags (1.7.2: a lista global antiga já foi gravada no canal padrão)."""
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = _canal_da_serie(cfg, canal)
        c["hashtags"] = _limpar_hashtags(d.get("hashtags", ""))
        c.pop("hashtags_filtrar_plataformas", None)     # editada pela pessoa: fica exatamente como ela escreveu
        config.salvar(cfg)
    return {"hashtags": c["hashtags"]}


def _nome_ok(nome) -> str:
    nome = " ".join(str(nome or "").split())[:40]
    if not re.fullmatch(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' -]{1,39}", nome):
        erro(400, "Use só letras, sem número nem símbolo. Ex.: Marlene")
    return nome


@app.get("/api/canais/{canal}/nomes_liberados")
def ver_nomes_liberados(canal: str):
    """Nomes que este canal nunca bipa (ex.: o próprio criador, amigos das cenas encenadas)."""
    c = _canal_da_serie(config.carregar(), canal)
    return {"nomes": [n for n in c.get("nomes_liberados") or [] if isinstance(n, str)]}


@app.post("/api/canais/{canal}/nomes_liberados")
def liberar_nome(canal: str, d: dict = Body(...)):
    """{nome} -> canais[i].nomes_liberados ("Liberar sempre este nome neste canal"). Endereço, telefone, CPF e
    placa continuam sempre bipados: só nome de pessoa pode ser liberado."""
    nome = _nome_ok(d.get("nome") if isinstance(d, dict) else None)
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = _canal_da_serie(cfg, canal)
        lista = [n for n in c.get("nomes_liberados") or [] if isinstance(n, str)]
        from .heuristica import norm
        if norm(nome) not in {norm(n) for n in lista}:
            lista.append(nome)
        c["nomes_liberados"] = lista[-300:]
        config.salvar(cfg)
    return {"nomes": c["nomes_liberados"]}


@app.delete("/api/canais/{canal}/nomes_liberados")
def tirar_nome_liberado(canal: str, nome: str):
    from .heuristica import norm
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = _canal_da_serie(cfg, canal)
        c["nomes_liberados"] = [n for n in c.get("nomes_liberados") or [] if isinstance(n, str) and norm(n) != norm(nome)]
        config.salvar(cfg)
    return {"nomes": c["nomes_liberados"]}


@app.get("/api/canais/{canal}/serie")
def ver_serie(canal: str):
    return _serie_para_ui(config.carregar(), canal)


@app.put("/api/canais/{canal}/serie")
def salvar_serie(canal: str, d: dict = Body(...)):
    """Série do canal: {ligado, tipo: dia|episodio|livre, texto, n, comeco, valor_total, acumulado}. Os valores
    por dia ("Quanto você fez hoje?") ficam como estão."""
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = _canal_da_serie(cfg, canal)
        sel = dict(c.get("selo_serie") or {})
        if "ligado" in d:
            sel["ligado"] = config._booleano(d.get("ligado"), False)
        if d.get("tipo") in _TIPOS_SERIE:
            sel["tipo"] = d["tipo"]
        if "texto" in d:
            sel["texto"] = str(d.get("texto") or "")[:60]
        if "n" in d:
            sel["n"] = int(_numero(d.get("n"), 1, 1, 100000))
        if "comeco" in d:
            sel["comeco"] = str(d.get("comeco") or "") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("comeco") or "")) else ""
        if "valor_total" in d:
            sel["valor_total"] = round(_numero(d.get("valor_total")), 2)
        if "acumulado" in d:
            sel["acumulado"] = round(_numero(d.get("acumulado"), 0, -1e9), 2)
        _n_da_serie(sel)
        c["selo_serie"] = sel
        config.salvar(cfg)
    return _serie_para_ui(config.carregar(), canal)


@app.post("/api/canais/{canal}/faturamento")
def salvar_faturamento(canal: str, d: dict = Body(...)):
    """"Quanto você fez hoje?" da tela Hoje: {valor, data?: AAAA-MM-DD}. Gravar de novo no mesmo dia corrige o valor
    (o acumulado da meta soma só a diferença)."""
    import datetime as _dt
    if not isinstance(d.get("valor"), (int, float, str)) or _numero(d.get("valor"), -1, -1) < 0:
        erro(400, "Valor inválido.")
    valor = round(_numero(d.get("valor"), 0, 0, 1e9), 2)
    data = str(d.get("data") or _dt.date.today().isoformat())
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
        erro(400, "Data inválida.")
    from . import desafio
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = _canal_da_serie(cfg, canal)
        # 1.7.3: o valor vai para o desafio do canal (que grava o selo_serie equivalente junto)
        desafio.gravar(c, desafio.anotar(desafio.do_canal(cfg, canal), valor, data, time.time()))
        config.salvar(cfg)
    _atualizar_pendencias_serie(canal, data)
    cfg = config.carregar()
    return dict(_serie_para_ui(cfg, canal), desafio=desafio.para_ui(desafio.do_canal(cfg, canal)))


def _atualizar_pendencias_serie(canal: str, data: str) -> None:
    """Valor do dia anotado: os lotes que perguntavam por ele ("Quanto o Danilo fez em 13/12?") param de perguntar
    na hora (sem esperar o próximo render). Recalcula pelo pipeline (serie_do_lote, sem congelar o selo); se der
    errado, só tira a pergunta. Nunca falha o salvamento do faturamento."""
    try:
        pastas = [x for x in config.LOTES.iterdir() if x.is_dir()]
    except OSError:
        return
    for pasta in pastas:
        lote = pasta.name
        try:
            dados = pipeline.ler(lote, "lote.json", {}) or {}
            pend = dados.get("serie_faturamento_pendente")
            if not isinstance(pend, dict) or pend.get("data") != data or pend.get("canal") != canal:
                continue
            try:                     # (gravar_lote já usa a trava do lote.json)
                pipeline.serie_do_lote(lote, congelar=False)
            except Exception:  # noqa: BLE001
                dados = pipeline.ler(lote, "lote.json", {}) or {}
                dados["serie_faturamento_pendente"] = None
                pipeline.gravar_lote(lote, dados)
        except Exception:  # noqa: BLE001
            continue


@app.post("/api/referencias")
async def criar_referencia(request: Request):
    d = await request.json()
    from .links_seguros import limpar_links
    brutos = [l.strip() for l in d.get("links") or [] if isinstance(l, str) and l.strip()]
    if not brutos:
        erro(400, "Cole pelo menos um link de canal ou vídeo.")
    links = limpar_links(brutos)
    if len(links) != len(dict.fromkeys(brutos)):
        erro(400, "Cada link precisa começar com http:// ou https:// (ex.: https://youtube.com/@canal).")
    canal = d.get("canal") or canais_mod.canal_padrao(config.carregar())
    rid = referencias.criar((d.get("nome") or "Referência").strip(), links, canal, str(d.get("tema") or ""))
    referencias.iniciar_em_segundo_plano(rid)
    return {"id": rid}


def _ref(rid: str) -> dict:
    r = next((r for r in referencias.listar() if r["id"] == rid), None)
    if not r:
        erro(404, "Referência não encontrada.")
    return r


@app.put("/api/referencias/{rid}")
async def editar_referencia(rid: str, request: Request):
    r = _ref(rid)
    d = await request.json()
    if "guia" in d and d["guia"] != r.get("guia"):
        r["guia_editado"] = True               # "Analisar de novo" guarda este texto antes de trocar
    for k in ("guia", "ativa", "nome"):
        if k in d:
            r[k] = d[k]
    referencias.salvar(r)
    return _ref_para_ui(_ref(rid))


@app.post("/api/referencias/{rid}/analisar", status_code=202)
def analisar_referencia(rid: str):
    _ref(rid)
    _precisa_claude()
    referencias._status(rid, "na_fila", "Na fila para assistir aos vídeos")
    referencias.iniciar_em_segundo_plano(rid)
    return {"ok": True}


@app.delete("/api/referencias/{rid}")
def apagar_referencia(rid: str):
    _ref(rid)
    if rid in referencias.na_fila() and referencias._trabalhador_vivo():
        erro(409, "Essa referência está sendo analisada. Espere terminar para apagar.")
    shutil.rmtree(referencias.PASTA / rid, ignore_errors=True)
    return {"ok": True}


# ---------------------------------------------------------------- app: saúde, sinal da janela, atualização
@app.get("/api/saude")
async def saude():          # no loop principal: responde mesmo com as outras rotas ocupadas
    return {"app": "estudio-de-cortes", "versao": VERSAO}


@app.get("/api/eventos")
def eventos(depois: float = 0):
    """Novidades para o sininho: mudanças de etapa dos lotes, downloads prontos, erros."""
    return pipeline.eventos(depois)


_fechou = {"quando": 0.0}


@app.post("/api/sinal")
def sinal(fechando: bool = False):
    """A página manda isto a cada 20 s, e com ?fechando=true quando a janela fecha. Sem sinal e sem trabalho,
    o app fecha sozinho (ver inicio.py)."""
    if fechando:
        _fechou["quando"] = time.time()
    else:
        marcar_sinal()
    return {"ok": True}


def marcar_sinal() -> None:
    global _ultimo_sinal
    _ultimo_sinal = time.time()
    _fechou["quando"] = 0.0


def ultimo_sinal() -> float:
    return _ultimo_sinal


def pagina_fechou() -> bool:
    return _fechou["quando"] > _ultimo_sinal - 1


def manter_aberto() -> bool:
    """Trabalho em andamento ou lote esperando a fila da noite (1.6.1): a janela fechou, mas o app fica."""
    try:
        return trabalho_ativo() or fila.tem_pendentes() or posts_marcados()
    except Exception:
        return trabalho_ativo()


def posts_marcados() -> bool:
    """1.8.4: há post agendado no Instagram (só sai com o app aberto)."""
    try:
        from .redes import postagens
        return postagens.tem_marcado()
    except Exception:
        return False


def trabalho_ativo() -> bool:
    """Tem lote analisando/renderizando, prévia, download ou referência em andamento?"""
    try:
        from . import contas_sites
        from .redes import postagens
        return contas_sites.entrando() or postagens.ocupada() or bool(atividade().get("trabalhos"))
    except Exception:
        return False


@app.get("/api/atualizacao")
def ver_atualizacao(forcar: bool = False):
    return atualizacao.verificar(forcar)


@app.post("/api/sair")
def sair_do_app():
    """Botão "Fechar o app" (não depende do ícone perto do relógio). Para também a fila das referências."""
    try:
        d = json.loads(referencias.TRAVA_FILA.read_text(encoding="utf-8"))
        if referencias._trabalhador_vivo():
            import psutil
            psutil.Process(int(d["pid"])).kill()
    except Exception:
        pass

    def _fechar():
        global fechar_janela
        fechar_janela = True
        if ao_encerrar is not None:
            ao_encerrar()
        else:                      # aberto pelo .bat antigo (sem inicio.py): encerra o processo
            os._exit(0)
    threading.Timer(0.8, _fechar).start()
    return {"ok": True}


@app.put("/api/atualizacao/chave")
def salvar_chave_github(d: dict = Body(...)):
    """Chave de leitura do GitHub (para o repositório privado). Nunca é devolvida pela API nem vai para log."""
    valor = str(d.get("chave") or "").strip()
    if valor and not re.fullmatch(r"(github_pat_|ghp_)[A-Za-z0-9_]{20,255}", valor):
        erro(400, "Isso não parece uma chave do GitHub (ela começa com github_pat_). Copie de novo, inteira.")
    if valor:
        ok, msg, da_chave = atualizacao.testar_chave(valor)
        if not ok and da_chave:
            erro(400, msg)                       # a chave que já estava guardada continua como estava
        try:
            atualizacao.salvar_chave(valor)      # funcionou (ou não deu para testar agora, sem internet)
        except RuntimeError as e:                # 1.7.2: ErroSegredos (o Windows não deixou guardar protegido)
            erro(500, str(e))
        r = atualizacao.verificar(forcar=True)
        if not ok:
            r["erro"] = msg + " A chave foi guardada; o app testa de novo depois."
        return r
    try:
        atualizacao.salvar_chave("")
    except RuntimeError as e:
        erro(500, str(e))
    return atualizacao.verificar(forcar=True)


@app.post("/api/atualizacao/instalar")
async def instalar_atualizacao(request: Request):
    """1.6.2: nunca troca o programa no meio de um vídeo, análise ou da fila da noite. Ocupado: 409 com
    pode_esperar; {quando_terminar: true} = "Atualizar quando terminar" (o app espera e atualiza sozinho)."""
    from . import pc_api
    try:
        corpo = await request.json()
    except Exception:
        corpo = {}
    if ao_encerrar is None:
        erro(409, "Para atualizar por aqui, abra o app pelo atalho Destaq (ou rode o instalar.bat).")
    motivo = pc_api.ocupado_para_atualizar()
    if motivo:
        if (corpo or {}).get("quando_terminar"):
            pc_api.esperar_e_atualizar(_atualizar_quando_livre)
            return {"esperando": True, "motivo": motivo}
        raise HTTPException(status_code=409, detail={"mensagem": motivo + " Atualizar quando terminar?",
                                                     "pode_esperar": True})
    # 1.6.3: _atualizar_agora espera a volta da fila da noite terminar (até 60 s): fora do laço do servidor, para
    # a tela (e as outras requisições) não congelarem nesse tempo
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_atualizar_agora)


def _atualizar_agora() -> dict:
    from . import pc_api
    if not fila.parar_vigia():                       # 1.6.2: a fila da noite não dispara nada no meio da troca
        # 1.6.3: a volta da fila em andamento não terminou em 60 s (abrindo um render, por exemplo): é trabalho
        # rodando. Ela volta a valer (a mesma thread; nada de criar uma segunda) e a troca fica para depois.
        fila.iniciar_vigia()
        raise HTTPException(status_code=409, detail={
            "mensagem": "A fila da noite está começando um trabalho agora. Atualizar quando terminar?",
            "pode_esperar": True})
    # 1.6.3: confere de novo depois de parar a fila: um disparo dela (ou um render pedido na tela) pode ter começado
    # entre a primeira conferência e a parada; trocar o programa agora quebraria esse trabalho
    motivo = pc_api.ocupado_para_atualizar()
    if motivo:
        fila.iniciar_vigia()
        raise HTTPException(status_code=409, detail={"mensagem": motivo + " Atualizar quando terminar?",
                                                     "pode_esperar": True})
    try:
        r = atualizacao.iniciar(PORTA)
    except RuntimeError as e:
        fila.iniciar_vigia()
        erro(400, str(e))
    except Exception:                                # qualquer outra falha: a fila da noite volta a valer
        fila.iniciar_vigia()
        raise
    threading.Timer(1.5, ao_encerrar).start()        # fecha o app; o atualizador troca os arquivos e reabre
    return r


def _atualizar_quando_livre() -> dict:
    """"Atualizar quando terminar": se, na hora de trocar, algo começou de novo (a conferência depois de parar a
    fila), volta a esperar em vez de desistir. O Timer deixa a espera anterior terminar antes de armar a nova."""
    from . import pc_api
    try:
        return _atualizar_agora()
    except HTTPException as e:
        if e.status_code == 409 and isinstance(e.detail, dict) and e.detail.get("pode_esperar"):
            threading.Timer(2.0, pc_api.esperar_e_atualizar, args=(_atualizar_quando_livre,)).start()
        raise


# ---------------------------------------------------------------- previsão do tempo (tela Hoje)
@app.get("/api/clima")
def clima_hoje():
    """Previsão resumida da cidade de Configurações › Canal. Sem cidade: cidade=None (a tela convida a escolher).
    Sem internet: o último cache com desatualizado=True; sem cache: 503 com mensagem amigável (nunca 500)."""
    from . import clima
    cidade = clima.cidade_da_config(config.carregar())
    if not cidade:
        return clima.sem_cidade()
    try:
        return clima.previsao(cidade)
    except clima.SemPrevisao as e:
        erro(503, str(e))


@app.get("/api/clima/cidades")
def clima_cidades(q: str = ""):
    """Sugestões para o campo "Cidade para a previsão do tempo" (cidades do Brasil primeiro)."""
    from . import clima
    try:
        return clima.buscar_cidades(q)
    except clima.SemPrevisao as e:
        erro(503, str(e))


# ---------------------------------------------------------------- interface web
@app.get("/api/{resto:path}")
def api_inexistente(resto: str):
    erro(404, "Rota da API não encontrada.")


if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{resto:path}")
    def spa(resto: str):
        alvo = (WEB / resto).resolve()
        if resto and WEB.resolve() in alvo.parents and alvo.is_file():
            return FileResponse(alvo)
        from . import pagina_tela
        return pagina_tela.responder(WEB / "index.html")      # já com a cor e o fundo escolhidos (sem piscar ao abrir)


def _migrar_segredos():
    from . import segredos
    r = segredos.migrar()
    if r.get("migrados") or r.get("erro"):
        # só os NOMES do que migrou, nunca o valor (stdout vai para dados/app.log)
        print(f"Chaves protegidas: migrou {r.get('migrados')}"
              f"{'; erro: ' + str(r['erro']) if r.get('erro') else ''}", flush=True)


ESPERA_MIGRAR_ATUALIZANDO = 180     # s: depois de uma atualização, só migra as chaves quando a versão nova firmou


def preparar_inicio(atualizando: bool = False):
    """O que roda ao abrir o app (por main() ou pelo inicio.py). `atualizando`: aberto pelo atualizador (o
    inicio.py tira CORTES_ATUALIZANDO do ambiente logo no começo, então avisa por aqui)."""
    # 1.7.2: chaves em texto puro -> arquivo protegido. Logo depois de uma atualização espera 3 min: se a versão nova
    # não abrir, o atualizador volta para a anterior, que ainda lê o texto puro (a chave não some na volta).
    if atualizando or os.environ.get("CORTES_ATUALIZANDO"):
        tm = threading.Timer(ESPERA_MIGRAR_ATUALIZANDO,
                             lambda: threading.Thread(target=_migrar_segredos, daemon=True).start())
        tm.daemon = True
        tm.start()
    else:
        threading.Thread(target=_migrar_segredos, daemon=True).start()
    try:
        referencias.semear()
        referencias.retomar_fila()
    except Exception:
        pass
    try:                                    # sobras de envios/exportações/gravações interrompidas (> 1 h)
        from . import memes
        memes.limpar_sobras()
        transcrever.limpar_travas()
        from . import efeitos_prontos
        efeitos_prontos.limpar_sobras()
    except Exception:
        pass
    try:                                    # 1.7.4: cache de placas de versões antigas (ex.: v8) e sobras sem uso
        from . import placas as _placas
        threading.Thread(target=_placas.limpar_caches_antigos, daemon=True).start()
        from . import contas_sites as _contas
        threading.Thread(target=_contas.limpar_sobras, daemon=True).start()       # 1.8.3: login interrompido não deixa sessão no disco
    except Exception:
        pass
    try:                                    # 1.8.4: posts agendados no Instagram (retoma o que a queda interrompeu)
        from .redes import api as _redes_api, copia_envio, postagens
        postagens.iniciar(_redes_api.marcar_postado)
        copia_envio.limpar()
    except Exception:
        pass
    try:
        fila.iniciar_vigia()                # 1.6.1 (L4): fila da noite (confere a cada 20 s)
    except Exception:
        pass
    for t, alvo in ((60, _limpeza_periodica), (20, _atualizar_baixador_diario)):
        tm = threading.Timer(t, lambda a=alvo: threading.Thread(target=a, daemon=True).start())
        tm.daemon = True
        tm.start()


def main():
    import uvicorn
    config.garantir_pastas()
    preparar_inicio()
    url = f"http://127.0.0.1:{PORTA}"
    if "--sem-janela" not in sys.argv:
        threading.Timer(1.5, abrir_janela, args=(url,)).start()
    print(f"Destaq rodando em {url} (deixe esta janela aberta)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=PORTA, log_level="warning")


if __name__ == "__main__":
    main()
