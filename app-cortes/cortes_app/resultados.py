"""H2: resultado de cada post (views, curtidas, comentários) anotado ~2 dias depois de postar.

Guardado no próprio item do plano (`resultado_post`), para ir junto com o lote. Serve de base para a reprise, o horário
aprendido e o F1 (aprender com o resultado). A tela Hoje lembra dos posts com 2 dias ou mais sem resultado.
"""
import time
from datetime import datetime

from . import config

ESPERA_H = 48                    # lembrar depois de 2 dias
JANELA_DIAS = 21                 # depois de 3 semanas, para de lembrar
CAMPOS = ("views", "curtidas", "comentarios", "compartilhamentos")


def _int(v):
    if v is None or v == "":
        return None
    try:
        n = int(round(float(str(v).replace(".", "").replace(",", "."))))
    except (TypeError, ValueError):
        raise ValueError("Use só números (ex.: 12500).")
    if n < 0 or n > 10_000_000_000:
        raise ValueError("Número fora do esperado.")
    return n


def limpar(d: dict) -> dict:
    out = {k: _int(d.get(k)) for k in CAMPOS}
    if all(v is None for v in out.values()):
        raise ValueError("Preencha pelo menos as visualizações.")
    rede = str(d.get("rede") or "").strip().lower()[:20]
    if rede:
        out["rede"] = rede
    out["anotado_em"] = time.time()
    return out


def salvar(lote: str, item: str, d: dict) -> dict:
    from . import pipeline
    res = limpar(d)
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json")
        alvo = pipeline._item(plano, item) if plano else None
        if alvo is None:
            raise LookupError("Vídeo não encontrado.")
        por_rede = alvo.get("resultados_rede") if isinstance(alvo.get("resultados_rede"), dict) else {}
        if res.get("rede"):
            por_rede[res["rede"]] = res
            alvo["resultados_rede"] = por_rede
            soma = {k: sum((x.get(k) or 0) for x in por_rede.values()) for k in CAMPOS}
            alvo["resultado_post"] = dict(soma, anotado_em=res["anotado_em"], redes=sorted(por_rede))
        else:
            alvo["resultado_post"] = res
        pipeline.gravar(lote, "plano.json", plano)
    return alvo["resultado_post"]


def _quando_postou() -> dict:
    """(lote, corte) -> 1º momento em que foi marcado postado (registro de decisões)."""
    from . import pipeline
    out = {}
    try:
        for d in pipeline.ler_decisoes():
            if d.get("evento") == "postado" and (d.get("estado") == "postado" or d.get("postado")):
                k = (d.get("lote"), d.get("corte"))
                if k not in out:
                    out[k] = float(d.get("quando") or 0)
    except Exception:  # noqa: BLE001
        pass
    return out


def _quando_pelo_dia(dia: str, horario: str) -> float | None:
    try:
        return datetime.strptime(f"{dia} {horario or '12:00'}", "%Y-%m-%d %H:%M").timestamp()
    except ValueError:
        return None


def pendentes(agora: float | None = None, itens: list | None = None) -> list:
    """Posts com 2+ dias sem resultado: [{lote, item_id, titulo, postado_ha_dias, miniatura_url}].
    `itens` = a lista da biblioteca (GET /api/cortes); sem ela, lê do disco."""
    agora = agora or time.time()
    quando = _quando_postou()
    out = []
    for c in itens or []:
        postou = c.get("postado") or any((c.get("postado_em") or {}).values())
        if not postou or c.get("resultado_post"):
            continue
        t = quando.get((c.get("lote"), c.get("item_id"))) or _quando_pelo_dia(c.get("dia", ""), c.get("horario", ""))
        if not t:
            continue
        horas = (agora - t) / 3600
        if ESPERA_H <= horas <= JANELA_DIAS * 24:
            out.append({"lote": c["lote"], "item_id": c["item_id"], "titulo": c.get("titulo", ""),
                        "miniatura_url": c.get("miniatura_url"), "postado_ha_dias": int(horas // 24)})
    out.sort(key=lambda x: -x["postado_ha_dias"])
    return out
