"""Rotas dos capítulos do vídeo longo do YouTube (1.6.2, R2). Lógica em capitulos.py; aqui só a validação e o HTTP."""
import re

from fastapi import APIRouter, Body, HTTPException

from . import capitulos, config, pipeline

router = APIRouter(prefix="/api")


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _lote(lote: str) -> str:
    if not re.fullmatch(r"[\w\-]+", lote or "") or not (config.LOTES / lote / "lote.json").exists():
        _erro(404, "Lote não encontrado.")
    return lote


def _trs(dados: dict, cfg: dict) -> dict:
    """Transcrições já feitas (só do cache: nunca transcreve aqui)."""
    from . import transcrever
    out = {}
    for v in dados.get("videos") or []:
        try:
            out[v["id"]] = transcrever.em_cache(v["caminho"], cfg) or {}
        except Exception:  # noqa: BLE001
            out[v["id"]] = {}
    return out


def _para_tela(lote: str, item: dict, dados: dict, cfg: dict) -> dict:
    destino = item.get("destino") or "youtube"
    if item.get("versao_curta") is None:
        destino = "youtube"
    r = capitulos.montar(item, _trs(dados, cfg), cfg)
    r["destino"] = destino
    r["sem_capitulos_no_destino"] = destino == "curto"   # a versão curta não tem capítulos
    r["regras"] = "O primeiro em 0:00, pelo menos 3 capítulos e cada um com 10 s ou mais."
    return r


def _atualizar_descricao(lote: str, item: dict, dados: dict, cfg: dict) -> None:
    """Vídeo já gerado: a descrição final (e a agenda) passam a ter os capítulos ajustados, sem gerar de novo."""
    if not item.get("descricao_final") or (item.get("destino") == "curto" and item.get("versao_curta") is not None):
        return
    from .voz_clone import descricao_com_aviso
    r = capitulos.montar(item, _trs(dados, cfg), cfg)
    item["descricao_final"] = descricao_com_aviso(
        capitulos.descricao_com_capitulos(item.get("descricao", ""), r["validos"]), lote)
    item["capitulos_aviso"] = r["aviso"] if r["ligado"] else None


@router.get("/lotes/{lote}/capitulos")
def ver(lote: str):
    _lote(lote)
    plano = pipeline.ler(lote, "plano.json") or {}
    if plano.get("modo") != "edicao":
        _erro(400, "Só a edição completa tem capítulos.")
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    return _para_tela(lote, plano["edicao"], dados, pipeline.cfg_do_lote(dados))


@router.put("/lotes/{lote}/capitulos")
def mudar(lote: str, d: dict = Body(...)):
    """{ligado?: bool, renomear?: {chave, titulo}, remover?: chave, devolver?: chave, restaurar?: true}.
    Título vazio volta ao automático; restaurar volta tudo ao automático (continua ligado/desligado)."""
    _lote(lote)
    if pipeline.status_real(lote).get("etapa") in pipeline.ETAPAS_ATIVAS:
        _erro(409, "O lote está sendo processado agora. Espere terminar.")
    d = d if isinstance(d, dict) else {}
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    cfg = pipeline.cfg_do_lote(dados)
    trs = _trs(dados, cfg)          # com a fala, como a tela recebeu: sem ela o nome automático (a chave) é outro
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json") or {}
        if plano.get("modo") != "edicao":
            _erro(400, "Só a edição completa tem capítulos.")
        item = plano["edicao"]
        aj = item.get("capitulos_ajustes") if isinstance(item.get("capitulos_ajustes"), dict) else {}
        aj = {"ligado": aj.get("ligado", True) is not False, "nomes": dict(aj.get("nomes") or {}),
              "removidos": [str(x) for x in (aj.get("removidos") or [])]}
        chaves = {c["chave"] for c in capitulos.montar(item, trs, cfg)["lista"]} | set(aj["nomes"]) | set(aj["removidos"])
        if "ligado" in d:
            if not isinstance(d["ligado"], bool):
                _erro(400, "ligado tem que ser verdadeiro ou falso.")
            aj["ligado"] = d["ligado"]
        if d.get("restaurar"):
            aj["nomes"], aj["removidos"] = {}, []
        ren = d.get("renomear")
        if ren is not None:
            if not isinstance(ren, dict) or not isinstance(ren.get("chave"), str) or not isinstance(ren.get("titulo", ""), str):
                _erro(400, "Para renomear, mande {chave, titulo}.")
            titulo = capitulos.limpar_titulo(ren.get("titulo", ""))
            if ren["chave"] not in chaves:
                _erro(404, "Capítulo não encontrado. Atualize a tela.")
            if titulo and titulo != ren["chave"]:
                aj["nomes"][ren["chave"]] = titulo
            else:
                aj["nomes"].pop(ren["chave"], None)
        for campo in ("remover", "devolver"):
            ch = d.get(campo)
            if ch is None:
                continue
            if not isinstance(ch, str) or ch not in chaves:
                _erro(404, "Capítulo não encontrado. Atualize a tela.")
            if campo == "remover" and ch not in aj["removidos"]:
                aj["removidos"].append(ch)
            elif campo == "devolver":
                aj["removidos"] = [x for x in aj["removidos"] if x != ch]
        item["capitulos_ajustes"] = aj
        _atualizar_descricao(lote, item, dados, cfg)
        pipeline.gravar(lote, "plano.json", plano)
    if item.get("descricao_final"):
        try:
            pipeline._agenda(lote, cfg)        # a agenda (descrição para postar) acompanha
        except Exception:  # noqa: BLE001
            pass
    return _para_tela(lote, item, dados, cfg)
