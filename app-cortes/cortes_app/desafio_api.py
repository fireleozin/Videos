"""1.7.3 — rotas do Desafio do canal (Configurações › Canal › Desafio e cartão da tela Hoje)."""
from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException

from . import canais, config, desafio

router = APIRouter(prefix="/api")

# campos que a tela pode mudar (dias, dias_em, ciclos e espelho só mudam pelas rotas próprias)
_EDITAVEIS = ("ligado", "tipo", "nome", "texto", "vale_para", "comeco", "total_dias", "n", "avancar", "alvo",
              "inicial", "unidade", "unidade_lado", "casas", "registro", "sentido", "prazo", "pergunta",
              "pedir_na_revisao", "ouvir_no_video", "feito")


def _erro(status: int, msg: str):
    raise HTTPException(status_code=status, detail=msg)


def _canal(cfg: dict, cid: str) -> dict:
    c = canais.canal(cfg, cid)
    if c is None:
        _erro(404, "Canal não encontrado.")
    return c


def _ui(cfg: dict, cid: str) -> dict:
    return dict(desafio.para_ui(desafio.do_canal(cfg, cid)), canal=cid, nome_canal=str(_canal(cfg, cid).get("nome") or cid),
                tipo_canal=canais.tipo(cfg, cid))


@router.get("/canais/{cid}/desafio")
def ver(cid: str):
    return _ui(config.carregar(), cid)


@router.put("/canais/{cid}/desafio")
def salvar(cid: str, d: dict = Body(...)):
    """Muda os campos enviados (o resto fica). Tipo trocado com o texto ainda no padrão do tipo antigo: o texto vira o
    padrão do tipo novo."""
    if not isinstance(d, dict):
        _erro(400, "Dados inválidos.")
    if "tipo" in d and d["tipo"] not in desafio.TIPOS:
        _erro(400, "Tipo de desafio desconhecido.")
    for k in ("comeco", "prazo"):
        if d.get(k) and not desafio._data(d.get(k)):
            _erro(400, "Data inválida.")
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = _canal(cfg, cid)
        atual = desafio.do_canal(cfg, cid)
        novo = dict(atual)
        for k in _EDITAVEIS:
            if k in d:
                novo[k] = d[k]
        padroes = {desafio.texto_padrao(t, lado) for t in desafio.TIPOS for lado in ("antes", "depois")}
        if ("tipo" in d or "unidade_lado" in d) and "texto" not in d and atual["texto"] in padroes:
            novo["texto"] = desafio.texto_padrao(novo.get("tipo"), novo.get("unidade_lado"))
        if novo.get("registro") == "valor_atual" and atual["registro"] != "valor_atual" and "feito" not in d:
            novo["feito"] = novo.get("inicial") or 0
        # meta trocou de unidade ou de jeito de anotar (R$ somado -> seguidores atuais): os valores anotados não valem
        # para a meta nova (8.400 R$ não vira 8.400 seguidores). Com dias anotados, ficam guardados em "Ciclos
        # anteriores"; o feito volta para o valor no começo (valor atual) ou 0 (soma). A tela manda o objeto inteiro,
        # então um "feito" igual ao de antes é o valor velho que veio junto, não um número digitado para a meta nova
        n = desafio.normalizar(novo)
        if (atual["tipo"] == "meta" and n["tipo"] == "meta"
                and (n["unidade"] != atual["unidade"] or n["registro"] != atual["registro"])):
            if atual["dias"]:
                fechado = desafio.novo_ciclo(atual, {"comeco": desafio.hoje().isoformat()})
                novo["ciclos_anteriores"] = fechado["ciclos_anteriores"]
                novo["dias"], novo["dias_em"] = {}, {}
            try:
                veio_velho = "feito" not in d or float(d["feito"] or 0) == float(atual.get("feito") or 0)
            except (TypeError, ValueError):
                veio_velho = True
            if veio_velho:
                novo["feito"] = (n.get("inicial") or 0) if n["registro"] == "valor_atual" else 0
        desafio.gravar(c, novo)
        config.salvar(cfg)
    return _ui(config.carregar(), cid)


@router.post("/canais/{cid}/desafio/novo_ciclo")
def novo_ciclo(cid: str, d: dict = Body(default={})):
    """"Começar novo ciclo": guarda o resultado do ciclo que terminou e zera o feito/dia (só quando a pessoa pede)."""
    for k in ("comeco", "prazo"):
        if (d or {}).get(k) and not desafio._data(d.get(k)):
            _erro(400, "Data inválida.")
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = _canal(cfg, cid)
        atual = desafio.do_canal(cfg, cid)
        if atual["tipo"] not in ("dias", "meta"):
            _erro(400, "Este tipo de desafio não tem ciclo.")
        desafio.gravar(c, desafio.novo_ciclo(atual, d or {}))
        config.salvar(cfg)
    return _ui(config.carregar(), cid)


@router.get("/desafios")
def ativos():
    """Desafios ligados que a tela Hoje mostra (dias e meta; episódio e texto fixo não têm o que anotar)."""
    cfg = config.carregar()
    out = []
    padrao = canais.canal_padrao(cfg)
    for c in canais.lista(cfg):
        try:
            d = desafio.do_canal(cfg, c["id"])
        except Exception:  # noqa: BLE001
            continue
        if d["ligado"] and d["tipo"] in ("dias", "meta"):
            out.append(_ui(cfg, c["id"]))
    out.sort(key=lambda x: x["canal"] != padrao)
    return {"desafios": out}
