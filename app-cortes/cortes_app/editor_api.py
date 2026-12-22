"""Rotas do editor do corte (1.6.0): onda do áudio para arrastar início/fim, quadro grande para desenhar o desfoque,
efeitos prontos disponíveis, vistas da GoPro do lote, procura de placas e "Meus trechos" (corte feito à mão).

As edições em si (`edicoes`, `desfoques`, `placas_auto`, `placas_ignoradas`, `passageiro_autorizou`) são campos do
corte e vão no PUT /api/lotes/{id}/plano de sempre; aqui ficam só as rotas que precisam do motor."""
from __future__ import annotations

import hashlib
import os
import re
import threading
import time
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import FileResponse

from . import canais, config, editor_render, midia, pausas, pipeline, transcrever

router = APIRouter(prefix="/api")

MAX_VIDEOS_MANUAL = 5
MAX_TRECHOS_MANUAL = 20
CURTO_MIN = 14.0
MAX_PROCURA_PLACAS_S = 240.0


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _lote(lote: str) -> Path:
    if not re.fullmatch(r"[\w\-]+", lote or "") or not (config.LOTES / lote / "lote.json").exists():
        _erro(404, "Lote não encontrado.")
    return config.LOTES / lote


def _videos(lote: str) -> dict:
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    return {v["id"]: v for v in dados.get("videos", []) if isinstance(v, dict) and v.get("id")}


def _caminho(lote: str, video: str) -> str:
    v = _videos(lote).get(video)
    if not v or not Path(v.get("caminho") or "").exists():
        _erro(404, "Vídeo não encontrado (o original pode ter sido apagado pela limpeza do disco).")
    return v["caminho"]


def _ocupado(lote: str) -> None:
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote está sendo processado agora. Espere terminar para editar.")


def _transcricao(lote: str, video: str) -> dict:
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    try:
        return transcrever.em_cache(_caminho(lote, video), pipeline.cfg_do_lote(dados)) or {}
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001
        return {}


# ------------------------------------------------------------------ E1: onda do áudio de uma janela
@router.get("/lotes/{lote}/onda/{video}")
def onda(lote: str, video: str, ini: float = 0.0, fim: float = 30.0, barras: int = 300):
    """Volume (0-1) de [ini, fim] do vídeo de origem, para as alças de início/fim, e as palavras da janela."""
    _lote(lote)
    src = _caminho(lote, video)
    import numpy as np   # noqa: PLC0415
    dur = midia.info_duracao(src) if hasattr(midia, "info_duracao") else midia.info(src).duracao
    ini, fim = max(0.0, float(ini)), min(float(fim), float(dur or fim))
    if fim - ini < 0.5:
        _erro(400, "Janela de tempo inválida.")
    barras = max(20, min(int(barras), 1200))
    db = pausas.energia(src)
    if len(db):
        lo, hi = np.percentile(db, 5), np.percentile(db, 99.5)
        i0, i1 = int(ini / pausas.PASSO), max(int(fim / pausas.PASSO), int(ini / pausas.PASSO) + 1)
        fatia = db[i0:i1]
        partes = np.array_split(fatia, barras) if len(fatia) >= barras else [fatia[int(k * len(fatia) / barras):
                                                                                  int(k * len(fatia) / barras) + 1]
                                                                            for k in range(barras)]
        vals = np.array([float(np.max(p)) if len(p) else float(lo) for p in partes])
        norm = np.clip((vals - lo) / max(hi - lo, 1e-6), 0, 1)
    else:
        norm = np.zeros(barras)
    tr = _transcricao(lote, video)
    palavras = [[round(float(w[0]), 2), round(float(w[1]), 2), str(w[2]).strip()] for w in tr.get("palavras", [])
                if ini - 0.5 <= float(w[0]) <= fim + 0.5]
    return {"ini": round(ini, 2), "fim": round(fim, 2), "duracao_video": round(float(dur or 0), 2),
            "barras": [round(float(x), 3) for x in norm], "palavras": palavras}


# ------------------------------------------------------------------ H5/E4: quadro grande para desenhar
@router.get("/lotes/{lote}/quadro")
def quadro(lote: str, video: str, t: float = 1.0, largura: int = 960):
    _lote(lote)
    src = _caminho(lote, video)
    largura = 640 if largura <= 640 else 960 if largura <= 960 else 1280
    pasta = config.CACHE / "quadros"
    pasta.mkdir(parents=True, exist_ok=True)
    chave = hashlib.sha1(f"{src}|{os.path.getmtime(src)}|{float(t):.1f}|{largura}".encode()).hexdigest()[:16]
    arq = pasta / f"{chave}.jpg"
    if not arq.exists():
        inf = midia.info(src)
        tt = min(max(float(t), 0.0), max(inf.duracao - 0.3, 0.0))
        try:
            midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{tt:.2f}", "-i", src, "-frames:v", "1",
                         "-vf", f"{midia.filtro_sdr(inf)}scale={largura}:-2", "-q:v", "4", str(arq)], timeout=60)
        except Exception:  # noqa: BLE001
            _erro(404, "Não deu para tirar o quadro deste momento.")
    return FileResponse(arq, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


# ------------------------------------------------------------------ E2: efeitos prontos que dá para usar
@router.get("/editor/efeitos")
def efeitos_disponiveis():
    itens = editor_render.listar_prontos()
    return {"efeitos": itens, "baixados": sum(1 for x in itens if x["baixado"])}


# ------------------------------------------------------------------ E4: vistas da GoPro do lote
def _vistas_ui(lote: str, dados: dict) -> dict:
    vs = dados.get("vistas_gopro") if isinstance(dados.get("vistas_gopro"), dict) else {}
    out = {}
    for nome in editor_render.VISTAS:
        v = vs.get(nome)
        if isinstance(v, dict):
            out[nome] = {k: v.get(k) for k in ("video", "tempo", "x", "y", "w", "h", "de_outro_lote")}
    return out


@router.get("/lotes/{lote}/vistas")
def ver_vistas(lote: str):
    _lote(lote)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    horizontais = [v["id"] for v in dados.get("videos", []) if not v.get("vertical")]
    return {"vistas": _vistas_ui(lote, dados), "videos_horizontais": horizontais,
            "origem": dados.get("vistas_origem")}      # 1.4.1: {de: "ultima_vez", camera} quando vieram de outro lote


@router.put("/lotes/{lote}/vistas")
def salvar_vistas(lote: str, d: dict = Body(...)):
    """{estrada?: {video, tempo, x, y, w, h}|null, interior?: ...}: o recorte (fração do quadro) de cada vista."""
    _lote(lote)
    _ocupado(lote)
    vids = _videos(lote)
    with config.trava(config.LOTES / lote / "lote.json"):
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        atual = dict(dados.get("vistas_gopro") or {})
        for nome in editor_render.VISTAS:
            if nome not in d:
                continue
            v = d[nome]
            if v is None:
                atual.pop(nome, None)
                continue
            if not isinstance(v, dict) or v.get("video") not in vids:
                _erro(400, "Vistas da GoPro: escolha um vídeo do lote.")
            try:
                x, y, w, h, t = (float(v[k]) for k in ("x", "y", "w", "h", "tempo"))
            except (KeyError, TypeError, ValueError):
                _erro(400, "Vistas da GoPro: recorte inválido.")
            if not (0 <= x < 1 and 0 <= y < 1 and 0.02 < w <= 1.0001 and 0.05 < h <= 1.0001 and t >= 0):
                _erro(400, "Vistas da GoPro: recorte fora do quadro.")
            atual[nome] = {"video": v["video"], "caminho": vids[v["video"]].get("caminho", ""), "tempo": round(t, 2),
                           "x": round(x, 4), "y": round(y, 4), "w": round(min(w, 1 - x), 4),
                           "h": round(min(h, 1 - y), 4)}
        dados["vistas_gopro"] = atual
        dados.pop("vistas_origem", None)
        pipeline.gravar(lote, "lote.json", dados)
    try:                      # 1.4.1: lembradas para os próximos lotes do mesmo canal e da mesma câmera
        from . import vistas_canal
        vistas_canal.lembrar(canais.canal_do_lote(dados, config.carregar()), dados, atual)
    except Exception:  # noqa: BLE001
        pass
    return {"vistas": _vistas_ui(lote, dados)}


# ------------------------------------------------------------------ P14: procurar placas no corte
_procura = {"chave": None, "estado": None, "progresso": 0.0, "placas": [], "segundos_lidos": 0.0, "detector": None,
            "erro": None, "inicio": 0.0}
_trava_procura = threading.Lock()


def _estado_procura(lote: str, item: str) -> dict:
    if _procura["chave"] != (lote, item):
        return {"estado": None, "progresso": 0.0, "placas": [], "segundos_lidos": 0.0, "detector": None, "erro": None}
    return {k: _procura[k] for k in ("estado", "progresso", "placas", "segundos_lidos", "detector", "erro")}


def _procurar(lote: str, item: str, trechos: list) -> None:
    """Roda numa thread (uma procura por vez no app todo: é pesada para o processador)."""
    from . import placas   # noqa: PLC0415
    total = sum(max(0.0, float(b) - float(a)) for _, _, a, b in trechos) or 1.0
    feito = 0.0
    try:
        achadas = []
        for vid, src, a, b in trechos:
            placas.AO_LER = lambda f, base=feito, d=b - a: _procura.update(progresso=min((base + f * d) / total, 0.99))
            for p in placas.placas_do_trecho(src, a, b):
                achadas.append(dict(p, video=vid))
            feito += b - a
            _procura.update(progresso=min(feito / total, 0.99))
        achadas.sort(key=lambda p: (-p["nota"], p["inicio"]))
        _procura.update(estado="pronto", progresso=1.0, placas=achadas[:40], detector=placas.detector_em_uso())
    except Exception as e:  # noqa: BLE001
        _procura.update(estado="erro", erro=f"Não deu para procurar placas: {e}")
    finally:
        placas.AO_LER = None


@router.post("/lotes/{lote}/placas/{item}", status_code=202)
def procurar_placas(lote: str, item: str):
    """Começa a procura de placas nos trechos do corte (em segundo plano). Acompanhe com o GET da mesma rota:
    {estado: "procurando"|"pronto"|"erro"|null, progresso, placas: [{video, inicio, fim, t, x, y, w, h, nota}],
    segundos_lidos, detector, erro}. Clicar de novo enquanto procura não começa outra."""
    _lote(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote está gerando vídeos ou prévias agora. Procure as placas quando terminar.")
    plano = pipeline.ler(lote, "plano.json") or {}
    c = pipeline._item(plano, item)
    if c is None:
        _erro(404, "Corte não encontrado.")
    trechos, lido = [], 0.0
    for t in c.get("trechos") or []:
        if lido >= MAX_PROCURA_PLACAS_S:
            break
        try:
            src = _caminho(lote, t["video"])
            a, b = float(t["inicio"]), min(float(t["fim"]), float(t["inicio"]) + MAX_PROCURA_PLACAS_S - lido)
        except (HTTPException, KeyError, TypeError, ValueError):
            continue
        if b > a:
            trechos.append((t["video"], src, a, b))
            lido += b - a
    with _trava_procura:
        if _procura["estado"] == "procurando":
            if _procura["chave"] == (lote, item):
                return _estado_procura(lote, item)            # duplo clique: a mesma procura continua
            _erro(409, "Já tem uma procura de placas rodando em outro corte. Espere terminar.")
        _procura.update(chave=(lote, item), estado="procurando", progresso=0.0, placas=[], erro=None,
                        segundos_lidos=round(lido, 1), detector=None, inicio=time.time())
    threading.Thread(target=_procurar, args=(lote, item, trechos), daemon=True, name="procurar-placas").start()
    return _estado_procura(lote, item)


@router.get("/lotes/{lote}/placas/{item}")
def ver_procura_placas(lote: str, item: str):
    _lote(lote)
    return _estado_procura(lote, item)


# ------------------------------------------------------------------ P14+: detector de placas melhor (opcional, AGPL)
@router.get("/placas_ia")
def ver_placas_ia():
    from . import placas_ia   # noqa: PLC0415
    return placas_ia.estado()


@router.post("/placas_ia/baixar", status_code=202)
def baixar_placas_ia(d: dict = Body(default={})):
    """{variante?: "s"|"n", aceito: true}: baixa em segundo plano depois do aviso da licença (AGPL-3.0) aceito."""
    from . import placas_ia   # noqa: PLC0415
    if d.get("aceito") is not True:
        _erro(400, placas_ia.AVISO_LICENCA)
    v = d.get("variante") or placas_ia.PADRAO
    if v not in placas_ia.VARIANTES:
        _erro(400, "Escolha o detector rápido ou o caprichado.")
    try:
        placas_ia.baixar_em_segundo_plano(v, True)
    except ValueError as e:
        _erro(409, str(e))
    return placas_ia.estado()


@router.put("/placas_ia")
def ligar_placas_ia(d: dict = Body(...)):
    from . import placas_ia   # noqa: PLC0415
    cfg = config.carregar()
    cfg["placas_ia"] = bool(d.get("ligado"))
    config.salvar(cfg)
    return placas_ia.estado(cfg)


@router.delete("/placas_ia")
def apagar_placas_ia():
    from . import placas_ia   # noqa: PLC0415
    placas_ia.remover()
    return placas_ia.estado()


# ------------------------------------------------------------------ G1: Meus trechos (corte feito à mão)
def _gancho_sem_ia(texto: str, cfg: dict) -> str:
    from . import canais, heuristica, textos   # noqa: PLC0415
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto) if len(f.strip()) >= 12]
    if not canais.eh_motorista(cfg, cfg.get("canal")):
        # 1.7.4: endereço, telefone, nome de outra pessoa e voz do GPS não viram título, nem a frase cortada no ar. Quem
        # pode ser nome de alguém ("O Neymar…", nível 1) só entra se não houver outra frase
        niveis = [(f, heuristica.nivel_publico(f, cfg, palavrao=True)) for f in frases if not heuristica.GPS_NEUTRO.match(f)]
        for nivel in (2, 1):
            for g, corte in (textos._recortar(f) for f, n in niveis if n == nivel):
                if corte != "quebrada" and len(g) >= 12 and not textos.CUMPRIMENTO.search(g):
                    return g
        return "Meu corte"
    for f in frases[:4]:
        try:
            g = textos.limpar(f)
        except Exception:  # noqa: BLE001
            g = f[:44]
        if len(g) >= 12:
            return g
    return "Meu corte"


@router.post("/lotes/{lote}/meus_trechos")
def criar_corte_manual(lote: str, d: dict = Body(...)):
    """{trechos: [{video, inicio, fim}], titulo_gancho?, tirar_pausas?, previa?: true} → corte novo no lote, com o
    mesmo acabamento dos outros (legenda, bipes e "o que esconder", horário, prévia). Até 5 vídeos e 20 trechos."""
    _lote(lote)
    _ocupado(lote)
    vids = _videos(lote)
    brutos = d.get("trechos")
    if not isinstance(brutos, list) or not brutos:
        _erro(400, "Marque pelo menos um trecho.")
    if len(brutos) > MAX_TRECHOS_MANUAL:
        _erro(400, f"São no máximo {MAX_TRECHOS_MANUAL} trechos por corte.")
    trechos = []
    for t in brutos:
        try:
            v, a, b = t["video"], round(float(t["inicio"]), 2), round(float(t["fim"]), 2)
        except (KeyError, TypeError, ValueError):
            _erro(400, "Trecho inválido.")
        if v not in vids:
            _erro(400, "Um dos trechos é de um vídeo que não está no lote.")
        dur = float(vids[v].get("duracao") or 0)
        if a < 0 or b - a < 0.5 or (dur and a >= dur):
            _erro(400, "Cada trecho precisa ter pelo menos meio segundo, dentro do vídeo.")
        trechos.append({"video": v, "inicio": a, "fim": min(b, dur) if dur else b})
    if len({t["video"] for t in trechos}) > MAX_VIDEOS_MANUAL:
        _erro(400, f"Um corte junta no máximo {MAX_VIDEOS_MANUAL} vídeos.")
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    cfg = pipeline.cfg_do_lote(dados)
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json")
        if not plano or plano.get("modo") != "cortes":
            _erro(400, "“Meus trechos” é para lotes de cortes.")
        maior = max([int(m.group(1)) for c in plano.get("cortes", []) + list(plano.get("sugestoes") or [])
                     if (m := re.fullmatch(r"C(\d+)", str(c.get("id", ""))))] or [0])
        cid = f"C{maior + 1}"
        texto = []
        for t in trechos:
            tr = _transcricao(lote, t["video"])
            texto += [str(w[2]).strip() for w in tr.get("palavras", []) if t["inicio"] <= float(w[0]) < t["fim"]]
        texto = " ".join(texto)
        gancho = str(d.get("titulo_gancho") or "").strip()[:120] or _gancho_sem_ia(texto, cfg)
        usados = {c.get("horario") for c in plano.get("cortes", []) if c.get("aprovado")}
        horario = next((h for h in cfg.get("horarios") or [] if h not in usados), "")
        encenada = bool(cfg.get("cenas_encenadas"))
        c = {"id": cid, "aprovado": True, "reserva": False, "titulo_gancho": gancho, "ganchos_alternativos": [],
             "descricao": str(d.get("descricao") or "").strip()[:2000], "motivo": "Corte feito à mão em “Meus trechos”.",
             "forca": 70, "nota_gancho": 70, "nota_arco": 70, "nota_emocao": 70, "nota_autonomia": 70,
             "longo": False, "horario": horario, "modo": "auto",
             "desfocar": False if encenada else bool(cfg.get("desfocar_padrao", False)),
             "tirar_pausas": bool(d.get("tirar_pausas", True)), "formato": "vertical", "trechos": trechos,
             "etiquetas": ["Feito à mão"], "critica": None, "manual": True, "sugerido_por": "manual",
             "sugestao_original": {"titulo_gancho": gancho, "forca": 70, "trechos": [dict(t) for t in trechos],
                                   "aprovado": True, "reserva": False}, "criado_em": time.time()}
        plano.setdefault("cortes", []).append(c)
        plano = pipeline.recalcular(lote, plano)
        novo = pipeline._item(plano, cid) or c
        minimo = float(cfg.get("duracao_longa_min", 66))
        novo["longo"] = float(novo.get("duracao_estimada") or 0) >= minimo
        avisos = []
        if float(novo.get("duracao_estimada") or 0) < CURTO_MIN:
            avisos.append(f"Ficou com {float(novo.get('duracao_estimada') or 0):.0f} s depois de tirar as pausas: "
                          f"abaixo de {CURTO_MIN:.0f} s, curto demais para as redes. Marque mais um pedaço.")
        if not horario:
            avisos.append("Todos os horários do dia já têm corte: escolha um horário para este (ou troque com outro).")
        # (os avisos voltam só na resposta: a revisão recalcula o "curto demais" na hora, conforme a pessoa ajusta)
        previa = d.get("previa", True) is not False
        if previa:
            novo["previa_estado"] = "gerando"
            novo["previa_desde"] = time.time()
        pipeline.gravar(lote, "plano.json", plano)
    if previa:
        try:
            pipeline.iniciar_em_segundo_plano("previa", lote, cid)
        except Exception:  # noqa: BLE001  (sem prévia agora: o botão "Atualizar prévia" continua lá)
            with config.trava(config.LOTES / lote / "plano.json"):
                p2 = pipeline.ler(lote, "plano.json") or {}
                x = pipeline._item(p2, cid)
                if x:
                    x["previa_estado"] = None
                    pipeline.gravar(lote, "plano.json", p2)
    return {"id": cid, "duracao_estimada": novo.get("duracao_estimada"), "avisos": avisos, "horario": horario}


# ------------------------------------------------------------------ 1.6.2 (E1): aba "Legenda" do editor
MAX_TRECHOS_LEGENDA = 400


@router.post("/lotes/{lote}/legenda")
def linhas_legenda(lote: str, d: dict = Body(...)):
    """{trechos: [{video, inicio, fim}], legenda_trocas?: [...], ocultar?: [...], curta?: bool} -> {linhas: [...]}.
    As frases da legenda com o tempo de cada palavra, a troca (se houver) e os palavrões escritos que ainda não têm
    bipe. Só lê (não grava nada): as trocas são salvas no item, pelo PUT /plano de sempre. Funciona sem IA."""
    from . import legendas   # noqa: PLC0415
    _lote(lote)
    trechos = d.get("trechos")
    if not isinstance(trechos, list) or not trechos:
        _erro(400, "Este corte não tem trechos.")
    if len(trechos) > MAX_TRECHOS_LEGENDA:
        _erro(400, "Trechos demais.")
    vids = _videos(lote)
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    cfg = pipeline.cfg_do_lote(dados)
    trs = {}
    for t in trechos:
        v = t.get("video") if isinstance(t, dict) else None
        if v in vids and v not in trs:
            try:
                trs[v] = transcrever.em_cache(vids[v].get("caminho") or "", cfg) or {}
            except Exception:  # noqa: BLE001  (vídeo apagado ou sem transcrição: fica sem frases)
                trs[v] = {}
    linhas = legendas.linhas_da_fala(trechos, trs, d.get("legenda_trocas"), cfg, d.get("ocultar"),
                                     curta=bool(d.get("curta")))
    return {"linhas": linhas, "sem_transcricao": not any((x or {}).get("palavras") for x in trs.values()),
            "canal": canais.canal_do_lote(dados, config.carregar())}   # o "jeito de falar" que a aba grava é DESTE canal


# ------------------------------------------------------------------ 1.6.2 (R3): buscar uma palavra na fala
@router.get("/busca_fala")
def buscar_fala(q: str = "", lote: str = "", limite: int = 200):
    """Procura a palavra/frase na fala (transcrições do cache), sem acento, sem maiúscula e com número escrito de
    qualquer jeito ("trinta mil" = "30 mil" = "30.000"). `lote`: um lote, vários separados por vírgula, ou vazio =
    todos. -> {q, resultados: [{lote, video, video_n, nome, inicio, fim, antes, achado, depois, frase_ini,
    frase_fim, cortes}], total, mais}"""
    from . import busca_fala   # noqa: PLC0415
    if len(q.strip()) < 2:
        _erro(400, "Escreva pelo menos 2 letras.")
    if len(q) > 120:
        _erro(400, "Busca comprida demais.")
    ids = [x for x in (s.strip() for s in lote.split(",")) if x] if lote else None
    for x in ids or []:
        _lote(x)
    return busca_fala.buscar(q, ids, limite=max(1, min(int(limite), 500)))
