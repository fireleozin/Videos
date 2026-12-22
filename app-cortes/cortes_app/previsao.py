"""G7: previsão de tempo aprendida com as últimas execuções NESTE PC.

Cada vez que um lote troca de etapa, o tempo gasto na etapa que terminou entra em dados/tempos.jsonl junto com os
minutos de vídeo do lote. A previsão de uma etapa = mediana dos "segundos por minuto de vídeo" das últimas 8 vezes
dessa etapa (mesmo modo do lote quando houver). Sem histórico (PC novo), volta para a estimativa pelo ritmo.
"""
import json
import statistics
import time

from . import config

ARQ = "tempos.jsonl"
MAX_LINHAS = 600
ULTIMAS = 8
# ordem das etapas de cada fase (o que ainda falta depois da etapa atual)
ANALISE = ["baixando", "transcrevendo", "escolhendo", "criticando", "previas"]
RENDER = ["renderizando"]
_MEDIDAS = set(ANALISE + RENDER)
# 1.4.1: procurar as placas (ligado no canal do Danilo) soma ao render. Enquanto o histórico deste PC não tiver
# renders com placas, entra esta conta (segundos por minuto de vídeo): o simples lê 2 quadros/s; o melhor, a cada 5.
PLACAS_CV_S_POR_MIN = 12.0
PLACAS_LEITURA_S_POR_MIN = 4.0


def _arq():
    return config.DADOS / ARQ


def minutos_do_lote(dados: dict) -> float:
    total = sum(float(v.get("duracao") or 0) for v in dados.get("videos") or [])
    return round(total / 60.0, 2)


def registrar_troca(lote: str, antes: dict, nova_etapa: str) -> None:
    """Chamado por pipeline.status() quando a etapa muda. Nunca levanta erro."""
    try:
        etapa = antes.get("etapa")
        desde = antes.get("desde")
        if etapa not in _MEDIDAS or not desde or nova_etapa == "erro":
            return
        dur = time.time() - float(desde)
        if dur < 1 or dur > 12 * 3600:
            return
        from . import pipeline
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        minutos = minutos_do_lote(dados)
        if minutos <= 0.05:
            return
        n_itens = None
        if etapa == "renderizando":
            plano = pipeline.ler(lote, "plano.json") or {}
            itens = [plano["edicao"]] if plano.get("modo") == "edicao" else plano.get("cortes", [])
            n_itens = sum(1 for c in itens if c.get("aprovado"))
        linha = {"quando": time.time(), "etapa": etapa, "segundos": round(dur, 1), "minutos_video": minutos,
                 "modo": dados.get("modo", "cortes"), "avaliador": dados.get("avaliador") or "",
                 "itens": n_itens}
        if etapa == "renderizando":
            linha["placas"] = placas_ligadas(dados)
        arq = _arq()
        with open(arq, "a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
        if arq.stat().st_size > 200_000:
            linhas = arq.read_text(encoding="utf-8").splitlines()[-MAX_LINHAS:]
            config.gravar_atomico(arq, "\n".join(linhas) + "\n")
    except Exception:  # noqa: BLE001
        pass


def historico() -> list:
    try:
        linhas = _arq().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in linhas:
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("etapa") in _MEDIDAS:
            out.append(d)
    return out


def taxa(etapa: str, modo: str = "cortes", hist: list | None = None) -> dict | None:
    """{s_por_min, n} da etapa (segundos por minuto de vídeo), ou None sem histórico."""
    hist = historico() if hist is None else hist
    do_modo = [h for h in hist if h["etapa"] == etapa and h.get("modo", "cortes") == modo]
    base = do_modo if len(do_modo) >= 2 else [h for h in hist if h["etapa"] == etapa]
    base = base[-ULTIMAS:]
    if not base:
        return None
    vals = [float(h["segundos"]) / max(float(h["minutos_video"]), 0.1) for h in base]
    return {"s_por_min": round(statistics.median(vals), 2), "n": len(vals)}


def placas_ligadas(dados: dict) -> bool:
    """O lote vai procurar placas? A escolha feita no lote vence a do canal, como no render (pipeline.cfg_do_lote)."""
    escolha = (dados.get("opcoes") or {}).get("desfocar_placas") if isinstance(dados.get("opcoes"), dict) else None
    if isinstance(escolha, bool):
        return escolha
    try:
        from . import canal_opcoes
        from . import canais
        cfg = config.carregar()
        return bool(canal_opcoes.valor(cfg, canais.canal_do_lote(dados, cfg), "desfocar_placas"))
    except Exception:  # noqa: BLE001
        return False


def placas_s_por_min() -> float:
    """Segundos por minuto de vídeo para procurar as placas (detector em uso neste PC)."""
    try:
        from . import placas, placas_ia
        if placas.detector_em_uso() != "cv":
            spm = placas_ia.estado().get("segundos_por_minuto")
            if spm:
                return float(spm) + PLACAS_LEITURA_S_POR_MIN
    except Exception:  # noqa: BLE001
        pass
    return PLACAS_CV_S_POR_MIN


def _placas_aprendidas(hist: list) -> bool:
    return sum(1 for h in hist if h.get("etapa") == "renderizando" and h.get("placas")) >= 2


def estimar(minutos: float, modo: str = "cortes", placas: bool = False) -> dict:
    """Previsão antes de começar: {etapas: [{etapa, segundos, n}], analise_s, render_s, aprendido: bool}.
    placas: o lote vai procurar placas (soma a etapa "placas" ao render, até o histórico aprender)."""
    hist = historico()
    etapas, analise, render = [], 0.0, 0.0
    for e in ANALISE + RENDER:
        t = taxa(e, modo, hist)
        if not t:
            continue
        s = t["s_por_min"] * max(minutos, 0.1)
        etapas.append({"etapa": e, "segundos": int(round(s)), "n": t["n"]})
        if e in RENDER:
            render += s
        else:
            analise += s
    aprendido = bool(etapas)
    if placas and not _placas_aprendidas(hist):
        s = placas_s_por_min() * max(minutos, 0.1)
        etapas.append({"etapa": "placas", "segundos": int(round(s)), "n": 0})
        render += s
    return {"etapas": etapas, "analise_s": int(analise) if etapas else None,
            "render_s": int(render) if any(x["etapa"] in RENDER + ["placas"] for x in etapas) else None,
            "aprendido": aprendido, "execucoes": len(hist), "minutos": minutos}


def eta(lote: str, st: dict, ritmo_s: int | None) -> int | None:
    """Tempo que falta (s) para a fase atual terminar: etapa atual pelo aprendido (descontando o que já passou)
    + as etapas seguintes da mesma fase. Misturado com a estimativa pelo ritmo quando o progresso já é alto."""
    try:
        etapa = st.get("etapa")
        fase = RENDER if etapa == "renderizando" else ANALISE if etapa in ANALISE else None
        if not fase:
            return ritmo_s
        from . import pipeline
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        minutos = minutos_do_lote(dados)
        if minutos <= 0.05:
            return ritmo_s
        hist = historico()
        modo = dados.get("modo", "cortes")
        t_atual = taxa(etapa, modo, hist)
        if not t_atual:
            return ritmo_s
        passou = time.time() - float(st.get("desde") or st.get("inicio") or time.time())
        resto = max(t_atual["s_por_min"] * minutos - passou, 10.0)
        offline = dados.get("avaliador") == "heuristica" or (dados.get("opcoes") or {}).get("avaliador") == "heuristica"
        for e in fase[fase.index(etapa) + 1:]:
            if e == "criticando" and offline:
                continue
            t = taxa(e, modo, hist)
            if t:
                resto += t["s_por_min"] * minutos
        if etapa == "renderizando" and placas_ligadas(dados) and not _placas_aprendidas(hist):
            resto += placas_s_por_min() * minutos * max(0.0, 1.0 - float(st.get("progresso") or 0))
        if ritmo_s is not None and float(st.get("progresso") or 0) > 0.6:
            resto = 0.5 * resto + 0.5 * ritmo_s
        return int(resto)
    except Exception:  # noqa: BLE001
        return ritmo_s


# ---------------------------------------------------------------- 1.6.2: "Os dois" e a fila da noite
CURTA_S = 179.0              # a versão curta tem até 2:59
RENDER_SEM_HISTORICO_S_POR_MIN_SAIDA = 60.0   # sem histórico: ~1 min de render por minuto de vídeo pronto (RX 6600)
HORA_LIMITE_FILA = 7         # a fila precisa terminar antes das 7h (o PC volta a ser usado)


def extra_os_dois(render_s: float | None, minutos_saida: float) -> int:
    """Segundos a mais para gerar também a versão curta de "Os dois": o render cresce com o vídeo PRONTO, então é a
    fração 2:59 / duração da longa do render medido (sem histórico, ~1 min por minuto de vídeo pronto)."""
    curta_min = CURTA_S / 60.0
    if render_s and minutos_saida > 0:
        return int(round(float(render_s) * min(1.0, curta_min / max(minutos_saida, curta_min))))
    return int(round(RENDER_SEM_HISTORICO_S_POR_MIN_SAIDA * curta_min))


def estimar_lote(lote: str, etapa: str, gerar_depois: bool = False) -> dict:
    """{segundos, aprendido} para a etapa da fila (analisar, + gerar se "Analisar e gerar"; ou renderizar)."""
    from . import pipeline
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    plano = pipeline.ler(lote, "plano.json") or {}
    minutos = minutos_do_lote(dados)
    modo = dados.get("modo", "cortes")
    est = estimar(minutos, modo, placas=placas_ligadas(dados))
    seg = 0.0
    if etapa == "analisar":
        seg += est["analise_s"] if est["analise_s"] is not None else minutos * 60 * 0.15   # ~9 min por hora de vídeo
    if etapa == "renderizar" or gerar_depois:
        if est["render_s"] is not None:
            seg += est["render_s"]
        else:
            saida = minutos if modo == "edicao" else min(minutos, 5 * 1.2)
            seg += RENDER_SEM_HISTORICO_S_POR_MIN_SAIDA * max(saida, 0.5)
        ed = plano.get("edicao") if plano.get("modo") == "edicao" else None
        if ed and ed.get("destino") == "os_dois":
            seg += extra_os_dois(est["render_s"], float(ed.get("duracao_estimada") or minutos * 60) / 60.0)
    return {"segundos": int(round(seg)), "aprendido": bool(est["aprendido"])}


def fila(itens: list, inicio, limite_h: int = HORA_LIMITE_FILA) -> dict:
    """Quando a fila da noite termina: {termina: "04:10", segundos, cabe: bool, limite: "07:00", aprendido, por_lote}.
    `itens` = [{lote, etapa, gerar_depois?}] na ordem; `inicio` = datetime do começo (agora, se já começou)."""
    from datetime import timedelta
    total, aprendido, por_lote = 0, True, []
    for it in itens:
        try:
            e = estimar_lote(str(it.get("lote")), str(it.get("etapa")), bool(it.get("gerar_depois")))
        except Exception:  # noqa: BLE001
            e = {"segundos": 0, "aprendido": False}
        total += e["segundos"]
        aprendido = aprendido and e["aprendido"]
        por_lote.append({"lote": it.get("lote"), "segundos": e["segundos"],
                         "termina": (inicio + timedelta(seconds=total)).strftime("%H:%M")})
    fim = inicio + timedelta(seconds=total)
    lim = inicio.replace(hour=limite_h, minute=0, second=0, microsecond=0)
    if lim <= inicio:
        lim += timedelta(days=1)
    return {"termina": fim.strftime("%H:%M"), "segundos": total, "cabe": fim <= lim,
            "limite": f"{limite_h:02d}:00", "aprendido": aprendido and bool(itens), "por_lote": por_lote}
