"""1.7.2: rotas dos canais — criar (com o tipo), renomear e editar (tipo, regras do lote, identidade), escolher o
canal padrão e apagar (com confirmação na tela; nunca apaga lotes: eles passam para o canal escolhido; nunca apaga o
último canal). Ver cortes_app/canais.py."""
import copy
import json
import re
import time

from fastapi import APIRouter, Body, HTTPException

from . import canais, config

router = APIRouter(prefix="/api")

_HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _nome(v) -> str:
    nome = " ".join(str(v or "").split())[:60]
    if not nome:
        _erro(400, "Dê um nome ao canal.")
    return nome


def _tipo(v) -> str:
    t = str(v or canais.TIPO_PADRAO)
    if t not in canais.TIPOS or not canais.TIPOS[t].get("disponivel"):
        _erro(400, "Tipo de canal desconhecido.")
    return t


def _lote(v: dict, atual: dict) -> dict:
    if not isinstance(v, dict):
        _erro(400, "Regras do lote inválidas.")
    out = dict(atual)

    def inteiro(k, a, b):
        try:
            n = int(float(v[k]))
        except (TypeError, ValueError):
            _erro(400, f"Valor inválido para {k}.")
        return min(max(n, a), b)
    if "cortes" in v:
        out["cortes"] = inteiro("cortes", 1, 20)
    if "longos" in v:
        out["longos"] = inteiro("longos", 0, 20)
    if "reserva" in v:
        out["reserva"] = inteiro("reserva", 0, 10)
    if "mais_sugestoes" in v:
        out["mais_sugestoes"] = config._booleano(v["mais_sugestoes"], False)
    if "sugestoes_total" in v:
        out["sugestoes_total"] = inteiro("sugestoes_total", 8, canais.SUGESTOES_MAX)
    if "duracao_longa_min" in v:
        try:
            x = float(v["duracao_longa_min"])
        except (TypeError, ValueError):
            _erro(400, "Valor inválido para duracao_longa_min.")
        out["duracao_longa_min"] = min(max(x if x == x else 66.0, 60.0), 180.0)
    if "horarios" in v:
        hs = v["horarios"] if isinstance(v["horarios"], list) else []
        if any(not isinstance(h, str) or not _HORA.match(h) for h in hs):
            _erro(400, "Horário inválido (use HH:MM).")
        out["horarios"] = sorted(dict.fromkeys(hs))[:12]
    out["longos"] = min(int(out["longos"]), int(out["cortes"]))
    return out


def _identidade(v: dict, atual: dict) -> dict:
    if not isinstance(v, dict):
        _erro(400, "Identidade inválida.")
    out = dict(atual)
    for k, lim in (("nome", 40), ("arroba", 40), ("marca_dagua", 40)):
        if k in v:
            out[k] = " ".join(str(v[k] or "").split())[:lim]
    if "tela_final" in v:
        out["tela_final"] = config._booleano(v["tela_final"], False)
    return out


def _resposta(cfg: dict) -> dict:
    return {"canais": [canais.para_ui(cfg, c["id"]) for c in canais.lista(cfg)], "padrao": canais.canal_padrao(cfg),
            "tipos": [{"id": k, "nome": t["nome"], "descricao": t["descricao"]} for k, t in canais.TIPOS.items()
                      if t.get("disponivel")]}


@router.post("/canais")
def criar(d: dict = Body(...)):
    """{nome, tipo?} -> canal novo NEUTRO: regras próprias (modelo), sem referências, opções pelo tipo."""
    nome = _nome(d.get("nome"))
    t = _tipo(d.get("tipo"))
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["canais"] = copy.deepcopy(canais.lista(cfg))
        cid = canais.novo_id(cfg, nome)
        cfg["canais"].append({"id": cid, "nome": nome, "tipo": t, "identidade": dict(canais.IDENTIDADE_PADRAO)})
        if d.get("padrao") is True:
            _trocar_padrao(cfg, cid)
        config.salvar(cfg)
    arq = config.regras_do_canal(cid)
    if not arq.exists():
        config.gravar_atomico(arq, canais.MODELO_REGRAS.format(nome=nome))
    return dict(canais.para_ui(config.carregar(), cid))


def _espelhar_padrao(cfg: dict) -> None:
    """Os campos gerais do lote (horários, cortes por lote...) acompanham o canal padrão: telas que ainda leem o geral
    (tela Hoje, custo estimado) mostram os números dele."""
    lt = canais.lote(cfg, canais.canal_padrao(cfg))
    cfg.update(cortes_por_lote=int(lt["cortes"]), cortes_longos=int(lt["longos"]),
               duracao_longa_min=float(lt["duracao_longa_min"]), horarios=list(lt["horarios"]))


def _trocar_padrao(cfg: dict, novo: str) -> None:
    """O estilo "geral" é do canal padrão: antes de trocar, cada outro canal que seguia o geral ganha uma cópia
    dele (o vídeo de nenhum canal muda só por trocar o padrão)."""
    antigo = canais.canal_padrao(cfg)
    if novo == antigo:
        return
    geral = cfg.get("aparencia")
    if isinstance(geral, dict) and geral:
        por = cfg.get("aparencia_canais") if isinstance(cfg.get("aparencia_canais"), dict) else {}
        for c in canais.lista(cfg):
            if c["id"] != novo and not (isinstance(por.get(c["id"]), dict) and por.get(c["id"])):
                por[c["id"]] = copy.deepcopy(geral)
        cfg["aparencia_canais"] = por
        proprio = por.pop(novo, None)          # o novo padrão passa a usar o geral: leva o estilo próprio para lá
        if isinstance(proprio, dict) and proprio:
            cfg["aparencia"] = proprio
    if not cfg.get("canal_legado"):
        cfg["canal_legado"] = antigo           # lotes antigos sem canal continuam do canal de antes
    cfg["canal_padrao"] = novo
    _espelhar_padrao(cfg)


@router.put("/canais/padrao")
def escolher_padrao(d: dict = Body(...)):
    """{id} -> canal padrão (o que abre no Estúdio e nas telas por canal)."""
    cid = str(d.get("id") or "")
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        if canais.canal(cfg, cid) is None:
            _erro(404, "Canal não encontrado.")
        _trocar_padrao(cfg, cid)
        config.salvar(cfg)
        return _resposta(cfg)


@router.get("/canais/{cid}/detalhes")
def detalhes(cid: str):
    cfg = config.carregar()
    if canais.canal(cfg, cid) is None:
        _erro(404, "Canal não encontrado.")
    from . import canal_opcoes
    return dict(canais.para_ui(cfg, cid), opcoes=canal_opcoes.todas(cfg, cid),
                n_lotes=len(_lotes_do_canal(cfg, cid)))


@router.put("/canais/{cid}")
def editar(cid: str, d: dict = Body(...)):
    """{nome?, tipo?, lote?, identidade?} -> canais[i]. O tipo novo só muda os padrões (o que o canal já escolheu
    fica); o tema da seleção sem IA passa a seguir o tipo."""
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["canais"] = copy.deepcopy(canais.lista(cfg))
        c = canais.canal(cfg, cid)
        if c is None:
            _erro(404, "Canal não encontrado.")
        if "nome" in d:
            c["nome"] = _nome(d["nome"])
        if "tipo" in d:
            t = _tipo(d["tipo"])
            if t != c.get("tipo"):
                c["tipo"] = t
                temas = dict(cfg.get("temas") or {})
                temas.pop(cid, None)
                cfg["temas"] = temas
        if "lote" in d:
            c["lote"] = _lote(d["lote"], canais.lote(cfg, cid))
            if cid == canais.canal_padrao(cfg):
                _espelhar_padrao(cfg)
        if "identidade" in d:
            c["identidade"] = _identidade(d["identidade"], canais.identidade(cfg, cid))
            (config.DADOS / "tela_final_sobreposicao.png").unlink(missing_ok=True)   # refaz com o nome/@ novos
        config.salvar(cfg)
        return canais.para_ui(cfg, cid)


def _lotes_do_canal(cfg: dict, cid: str) -> list:
    out = []
    if not config.LOTES.exists():
        return out
    for arq in sorted(config.LOTES.glob("*/lote.json")):
        try:
            dados = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(dados, dict) and canais.canal_do_lote(dados, cfg) == cid:
            out.append(arq.parent.name)
    return out


@router.delete("/canais/{cid}")
def apagar(cid: str, destino: str = ""):
    """Apaga o canal da lista. Os lotes dele passam para `destino` (padrão: o canal padrão, ou outro se o apagado
    for o padrão); nada de vídeo é apagado. As referências dele ficam guardadas, mas não valem para outro canal. As
    regras ficam na pasta dele (dados/canais/<id>), e o id nunca é reaproveitado por um canal novo."""
    from . import pipeline, referencias
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        lista = canais.lista(cfg)
        if canais.canal(cfg, cid) is None:
            _erro(404, "Canal não encontrado.")
        if len(lista) <= 1:
            _erro(409, "Este é o único canal: crie outro antes de apagar este.")
        outros = [c["id"] for c in lista if c["id"] != cid]
        padrao = canais.canal_padrao(cfg)
        destino = destino or (padrao if padrao != cid else outros[0])
        if destino == cid or destino not in outros:
            _erro(400, "Escolha para qual canal vão os lotes deste canal.")
        legado = canais.canal_legado(cfg)
        movidos = 0
        for lote in _lotes_do_canal(cfg, cid):
            try:
                dados = pipeline.ler(lote, "lote.json", {}) or {}
                dados["canal"] = destino
                pipeline.gravar_lote(lote, dados)
                movidos += 1
            except Exception:  # noqa: BLE001
                continue
        if legado == cid:              # referências antigas sem canal continuam do canal apagado (não vão para outro)
            for r in referencias.listar():
                if not r.get("canal"):
                    r["canal"] = cid
                    referencias.salvar(r)
        cfg["canais"] = [copy.deepcopy(c) for c in lista if c["id"] != cid]
        cfg["canais_apagados"] = sorted(set(cfg.get("canais_apagados") or []) | {cid})
        for k in ("hotwords", "temas", "jeito_de_falar", "aparencia_canais"):
            if isinstance(cfg.get(k), dict) and cid in cfg[k]:
                cfg[k] = {a: b for a, b in cfg[k].items() if a != cid}
        if padrao == cid:
            cfg["canal_padrao"] = destino
            _espelhar_padrao(cfg)
        if legado == cid:
            cfg["canal_legado"] = destino
        cfg.setdefault("canais_apagados_em", {})[cid] = int(time.time())
        config.salvar(cfg)
        return dict(_resposta(cfg), lotes_movidos=movidos, destino=destino)
