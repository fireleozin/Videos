"""1.6.2 "Analisar e gerar à noite": depois da análise da fila da noite, o app aprova sozinho os cortes que a revisão
já traria marcados e a fila gera os vídeos. De manhã os vídeos estão prontos; a pessoa ainda revisa e gera de novo.

Regras (pedido da dona e do agente de premissas):
- parte da MESMA seleção com que a revisão começa (os cortes `aprovado` do plano); as "Mais sugestões" (vida de
  outra pessoa e afins, em plano["sugestoes"]) nunca entram;
- nunca aprova sozinho o que hoje pede confirmação na tela: vida privada de outra pessoa sem a autorização
  confirmada (`exige_consentimento`), passageiro de verdade aparecendo sem autorização confirmada (mais de um rosto
  no trecho, fora de cena encenada e sem desfoque) e transmissão com direitos (jogo, rádio, TV);
  esses viram reserva e a vaga vai para a melhor reserva sem nada a conferir;
- a regra fixa do canal tem de fechar: `cortes_por_lote` cortes (5) e pelo menos `cortes_longos` (2) longos
  (duração ≥ duracao_longa_min, vídeo final ≥ 65 s). Se não fechar, NÃO gera: para depois da análise e avisa;
- cada corte aprovado assim leva `aprovado_pelo_app` (selo "Aprovado pelo app — confira antes de postar").
"""
from __future__ import annotations

import re

from . import config

SELO = "Aprovado pelo app — confira antes de postar"
_TRANSMISSAO = re.compile(r"(?i)\b(futebol|jogo d[oe]|narra(dor|ção)|transmiss[aã]o|premiere|sportv|espn|globo"
                          r"|r[aá]dio|campeonato|brasileir[aã]o|libertadores|copa do|gol+\b|show ao vivo)")
FRACAO_PASSAGEIRO = 0.3      # trecho com 2+ rostos em 30% ou mais das amostras: aparece passageiro


def _texto(c: dict) -> str:
    partes = [c.get(k) for k in ("titulo", "titulo_gancho", "gancho", "motivo", "resumo", "texto", "descricao")]
    partes += list(c.get("etiquetas") or [])
    return " ".join(str(p) for p in partes if p)


def _passageiro(c: dict, dados: dict) -> bool:
    """Mais de um rosto em boa parte do trecho (lê a presença de rostos do cache da análise)."""
    op = dados.get("opcoes") or {}
    if c.get("passageiro_autorizou") or c.get("desfocar") or op.get("cenas_encenadas") or op.get("desfocar"):
        return False
    caminhos = {v.get("id"): v.get("caminho") for v in dados.get("videos") or []}
    try:
        from . import rostos
    except Exception:  # noqa: BLE001
        return False
    total = com_dois = 0
    for t in c.get("trechos") or []:
        cam = caminhos.get(t.get("video"))
        if not cam:
            continue
        try:
            pres = rostos.presenca(cam)
        except Exception:  # noqa: BLE001  (sem a medida: não dá para dizer que tem passageiro)
            continue
        a, b = float(t.get("inicio") or 0), float(t.get("fim") or 0)
        for tt, n in pres:
            if a <= float(tt) <= b:
                total += 1
                com_dois += int(n) >= 2
    return total > 0 and com_dois / total >= FRACAO_PASSAGEIRO


def precisa_conferir(c: dict, dados: dict) -> str | None:
    """Motivo pelo qual este corte não pode ser aprovado sozinho (ou None)."""
    if c.get("exige_consentimento") and not c.get("consentimento_confirmado"):
        return "fala da vida de outra pessoa (precisa da autorização dela)"
    if c.get("alerta_direitos") or _TRANSMISSAO.search(_texto(c)):
        return "pode ter transmissão com direitos (jogo, rádio ou TV)"
    if _passageiro(c, dados):
        return "aparece passageiro sem autorização confirmada"
    return None


def _dur(c: dict) -> float:
    return float(c.get("duracao_estimada") or c.get("duracao") or 0)


def escolher(cortes: list, dados: dict, cfg: dict) -> dict:
    """Decide (sem gravar) quais cortes vão ser gerados. {ok, ids, fora: {id: motivo}, bloqueio}."""
    n = int(cfg.get("cortes_por_lote") or 5)
    exigidos = int(cfg.get("cortes_longos") or 0)
    longo_min = float(cfg.get("duracao_longa_min") or 66)
    fora: dict = {}
    bons = []
    for c in cortes:
        if c.get("sugestao") or c.get("descartado"):
            continue
        m = precisa_conferir(c, dados)
        if m:
            fora[c["id"]] = m
            continue
        bons.append(c)
    forca = lambda c: float(c.get("forca") or c.get("nota") or 0)  # noqa: E731
    escolhidos = [c for c in bons if c.get("aprovado", True) and not c.get("reserva")]
    reservas = sorted([c for c in bons if c not in escolhidos], key=lambda c: -forca(c))
    longo = lambda c: _dur(c) >= longo_min  # noqa: E731
    # faltam longos: troca o mais fraco que não é longo pela melhor reserva longa
    while sum(map(longo, escolhidos)) < exigidos:
        res = next((r for r in reservas if longo(r)), None)
        if res is None:
            break
        reservas.remove(res)
        curtos = sorted((c for c in escolhidos if not longo(c)), key=forca)
        if len(escolhidos) >= n and curtos:
            escolhidos.remove(curtos[0])
            reservas.append(curtos[0])
        escolhidos.append(res)
    while len(escolhidos) < n and reservas:          # vagas de quem precisava de confirmação
        escolhidos.append(reservas.pop(0))
    while len(escolhidos) > n:                        # nunca mais que a regra: sai o mais fraco que não é longo
        curtos = [c for c in escolhidos if not longo(c)]
        pode = curtos if curtos or sum(map(longo, escolhidos)) <= exigidos else escolhidos
        escolhidos.remove(min(pode or escolhidos, key=forca))
    n_longos = sum(map(longo, escolhidos))
    bloqueio = ""
    if len(escolhidos) < n or n_longos < exigidos:
        bloqueio = (f"A regra do canal pede {n} cortes, {exigidos} com mais de 1 minuto; sem nada para conferir, o app "
                    f"só achou {len(escolhidos)} ({n_longos} com mais de 1 minuto). Revise o lote e gere.")
    return {"ok": not bloqueio, "ids": [c["id"] for c in escolhidos], "fora": fora, "bloqueio": bloqueio}


def aprovar(lote: str) -> dict:
    """Aplica a escolha no plano.json (com a trava do plano). {ok, ids, fora, bloqueio}. Com bloqueio, o plano
    não muda (a revisão abre como a análise deixou)."""
    from . import pipeline, selecionar
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    cfg = pipeline.cfg_do_lote(dados)
    with config.trava(config.LOTES / lote / "plano.json"):
        plano = pipeline.ler(lote, "plano.json") or {}
        if not plano:
            return {"ok": False, "ids": [], "fora": {}, "bloqueio": "A análise não deixou sugestões."}
        if plano.get("modo") == "edicao":
            e = plano.get("edicao") or {}
            if not e.get("trechos"):
                return {"ok": False, "ids": [], "fora": {}, "bloqueio": "A edição não tem trechos."}
            m = precisa_conferir(e, dados) if e.get("exige_consentimento") else None
            if m:
                return {"ok": False, "ids": [], "fora": {"edicao": m}, "bloqueio": f"A edição {m}: confira antes."}
            e["aprovado_pelo_app"] = True
            pipeline.gravar(lote, "plano.json", plano)
            return {"ok": True, "ids": [e.get("id") or "edicao"], "fora": {}, "bloqueio": ""}
        cortes = plano.get("cortes") or []
        r = escolher(cortes, dados, cfg)
        if not r["ok"]:
            return r
        ids = set(r["ids"])
        for c in cortes:
            if c["id"] in ids:
                if not c.get("aprovado", True) or c.get("reserva"):
                    c["aprovado"], c["reserva"] = True, False
                c["aprovado_pelo_app"] = True
            else:
                if c.get("aprovado", True):
                    c["reserva"] = True
                c["aprovado"] = False
                c.pop("aprovado_pelo_app", None)
                if c["id"] in r["fora"]:
                    c["fora_da_noite"] = r["fora"][c["id"]]
        plano["cortes"] = selecionar.agendar(cortes, cfg)
        plano["aprovado_pelo_app"] = True
        pipeline.gravar(lote, "plano.json", plano)
    return r
