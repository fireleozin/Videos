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
    """{nome, tipo?} -> canal novo NEUTRO: regras próprias (modelo), sem referências, opções pelo tipo. 1.7.4: o nome vai
    para o nome no vídeo e a marca d'água, e os nomes liberados do canal padrão (o da própria pessoa) já vêm junto."""
    nome = _nome(d.get("nome"))
    t = _tipo(d.get("tipo"))
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["canais"] = copy.deepcopy(canais.lista(cfg))
        cid = canais.novo_id(cfg, nome)
        do_padrao = (canais.canal(cfg, canais.canal_padrao(cfg)) or {}).get("nomes_liberados") or []
        cfg["canais"].append({"id": cid, "nome": nome, "tipo": t, "identidade": canais.identidade_do_nome(nome),
                              "nomes_liberados": [n for n in do_padrao if isinstance(n, str)]})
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


def _geral_do_canal(cfg: dict, cid: str) -> dict:
    """Cópia do estilo geral com a marca d'água do canal (config.aparencia já mostrava a dele por cima do geral)."""
    geral = copy.deepcopy(cfg["aparencia"])
    marca = canais.marca_propria(cfg, cid)
    if marca:
        geral["marca_dagua"] = dict(geral["marca_dagua"] if isinstance(geral.get("marca_dagua"), dict) else {}, texto=marca)
    return geral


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
                por[c["id"]] = copy.deepcopy(geral) if c["id"] == antigo else _geral_do_canal(cfg, c["id"])
        cfg["aparencia_canais"] = por
        proprio = por.pop(novo, None)          # o novo padrão passa a usar o geral: leva o estilo próprio para lá
        cfg["aparencia"] = proprio if isinstance(proprio, dict) and proprio else _geral_do_canal(cfg, novo)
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
                n_lotes=len(_lotes_do_canal(cfg, cid)), serie_ligada=bool(config.selo_serie(cfg, cid).get("ligado")),
                ocupado=_lotes_ocupados(cfg, cid))


@router.put("/canais/{cid}")
def editar(cid: str, d: dict = Body(...)):
    """{nome?, tipo?, lote?, identidade?} -> canais[i]. O nome novo vai também para o nome no vídeo e a marca d'água que
    ainda eram o nome antigo (canais.renomear). O tipo novo só muda os padrões (o que o canal já escolheu
    fica); o tema da seleção sem IA passa a seguir o tipo."""
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        cfg["canais"] = copy.deepcopy(canais.lista(cfg))
        c = canais.canal(cfg, cid)
        if c is None:
            _erro(404, "Canal não encontrado.")
        if "nome" in d:
            canais.renomear(cfg, cid, _nome(d["nome"]))
            (config.DADOS / "tela_final_sobreposicao.png").unlink(missing_ok=True)   # refaz com o nome novo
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


def _lotes_ocupados(cfg: dict, cid: str) -> str:
    """Mensagem (para o 409) se o canal tem lote analisando/gerando agora ou esperando na fila da noite; "" se não.
    Apagar no meio faria o lote terminar com as regras e o estilo de um canal que não existe mais."""
    from . import fila, pipeline
    rodando, na_fila = [], []
    nomes_fila = {str(it.get("lote")) for it in fila._ler().get("itens") or [] if isinstance(it, dict)}
    for lote in _lotes_do_canal(cfg, cid):
        st = pipeline.ler(lote, "status.json", {}) or {}
        if st.get("etapa") in pipeline.ETAPAS_ATIVAS and pipeline.processo_vivo(st.get("pid"), st.get("pid_criado")):
            rodando.append(lote)
        elif lote in nomes_fila:
            na_fila.append(lote)
    if rodando:
        return (f"Este canal tem {len(rodando)} lote(s) sendo processado(s) agora. Espere terminar (ou pare o lote) "
                "e apague depois.")
    if na_fila:
        return (f"Este canal tem {len(na_fila)} lote(s) na fila da noite. Tire da fila (tela Hoje ou Lotes) e "
                "apague depois.")
    return ""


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
        ocupados = _lotes_ocupados(cfg, cid)
        if ocupados:
            _erro(409, ocupados)
        legado = canais.canal_legado(cfg)
        movidos = 0
        for lote in _lotes_do_canal(cfg, cid):
            try:
                pipeline.trocar_canal_do_lote(lote, destino)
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
            if isinstance(cfg.get("aparencia"), dict) and cfg["aparencia"]:
                cfg["aparencia"] = _geral_do_canal(cfg, destino)     # a marca d'água do canal apagado não fica
            cfg["canal_padrao"] = destino
            _espelhar_padrao(cfg)
        if legado == cid:
            cfg["canal_legado"] = destino
        cfg.setdefault("canais_apagados_em", {})[cid] = int(time.time())
        config.salvar(cfg)
        return dict(_resposta(cfg), lotes_movidos=movidos, destino=destino)


# ---------------------------------------------------------------- boas-vindas (1.7.2, premissa f)
def _primeira_abertura(cfg: dict) -> bool:
    """Instalação nova, ainda sem lote nenhum e só com o "Meu canal" de fábrica, intocado. PC antigo (sem
    versao_instalada), quem já respondeu/pulou ou quem importou um pacote nunca vê."""
    if cfg.get("boas_vindas") or not cfg.get("versao_instalada") or cfg.get("_config_ilegivel"):
        return False
    ls = canais.lista(cfg)
    fab = config.PADRAO["canais"][0]
    if len(ls) != 1 or ls[0]["id"] != fab["id"] or str(ls[0].get("nome") or "") != fab["nome"]:
        return False
    return not (config.LOTES.exists() and any(config.LOTES.glob("*/lote.json")))


@router.get("/boas-vindas")
def boas_vindas():
    cfg = config.carregar()
    return {"mostrar": _primeira_abertura(cfg), "canal": canais.canal_padrao(cfg),
            "tipos": [{"id": k, "nome": t["nome"], "descricao": t["descricao"]} for k, t in canais.TIPOS.items()
                      if t.get("disponivel")]}


@router.post("/boas-vindas")
def responder_boas_vindas(d: dict = Body(...)):
    """{nome_canal, tipo, seu_nome?} -> dá nome e tipo ao canal de fábrica (o nome vai também para o nome no vídeo e a
    marca d'água) e libera o nome da pessoa no bipe de nomes (senão o próprio nome sai com bipe). {pular: true} -> não
    pergunta mais."""
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        if d.get("pular") is True:
            cfg["boas_vindas"] = "pulada"
            config.salvar(cfg)
            return {"ok": True}
        nome = _nome(d.get("nome_canal"))
        t = _tipo(d.get("tipo"))
        seu = " ".join(str(d.get("seu_nome") or "").split())[:60]
        cfg["canais"] = copy.deepcopy(canais.lista(cfg))
        cid = canais.canal_padrao(cfg)
        c = canais.canal(cfg, cid)
        if c is None:
            _erro(409, "Não achei o canal para configurar. Use Configurações › Canal.")
        c["nome"] = nome
        c["identidade"] = canais.identidade_do_nome(nome, canais.identidade(cfg, cid))
        if t != c.get("tipo"):
            c["tipo"] = t
            temas = dict(cfg.get("temas") or {})
            temas.pop(cid, None)
            cfg["temas"] = temas
        if seu:
            nomes = [n for n in c.get("nomes_liberados") or [] if isinstance(n, str)]
            novos = [seu] + ([seu.split()[0]] if len(seu.split()) > 1 else [])
            c["nomes_liberados"] = list(dict.fromkeys([*nomes, *novos]))[:300]
        cfg["boas_vindas"] = "feita"
        config.salvar(cfg)
        return canais.para_ui(cfg, cid)
