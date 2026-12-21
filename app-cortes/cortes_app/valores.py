"""P2 e P3 (1.4.1): os valores em R$ que o app ouviu.

P2 — "Conferir os valores antes de gerar": a revisão lista os pop-ups de dinheiro de cada corte (o que o app ouviu e
quando aparece) com "Corrigir" e "Tirar". As escolhas ficam em `Corte.dinheiro_ajustes: [{video, tempo, acao:
"tirar"|"corrigir", texto?, ouvido}]` (tempo do vídeo ORIGINAL, como os selos) e o render obedece (`aplicar_render`).

P3 — "O app ouviu R$ X no fechamento. Usar?": o valor dito no fechamento do dia (perto de "fechamento", "resultado",
"fechei", "deu"…), para o cartão da meta oferecer com um clique.

Só usa transcrições que já estão no cache: nunca começa a transcrever um vídeo por causa da tela.
"""
import re
import time

from . import config

_FECHO = re.compile(r"(?i)fechamento|fechei|fechou|fechamos|resultado|faturei|faturamento|\bdeu\b|\bfiz\b|"
                    r"conseguimos|consegui|bati a meta|no total|\btotal\b|terminei|encerr")
_cache_p3: dict = {}


def _palavras(lote: str, video: str, cfg: dict, dados: dict) -> list | None:
    from . import transcrever
    v = next((x for x in dados.get("videos") or [] if x.get("id") == video), None)
    if not v or not v.get("caminho"):
        return None
    try:
        tr = transcrever.em_cache(v["caminho"], cfg)
    except Exception:  # noqa: BLE001
        tr = None
    return (tr or {}).get("palavras") if tr else None


def valor_numero(texto: str) -> float | None:
    """"R$ 1.008,69" -> 1008.69; "R$ 2 mil" -> 2000; "R$ 340+" -> 340; "/km" -> None (não é faturamento)."""
    t = str(texto or "")
    if "/km" in t:
        return None
    m = re.search(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?", t)
    if not m:
        return None
    n = float(m.group(1).replace(".", "") + ("." + m.group(2) if m.group(2) else ""))
    if re.search(r"\bmil\b", t):
        n *= 1000
    return n


def do_corte(lote: str, item: str) -> dict:
    """{itens: [{video, tempo, t_no_corte, ouvido, texto, frase, acao}], sem_transcricao: bool}."""
    from . import efeitos, pipeline
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    plano = pipeline.ler(lote, "plano.json") or {}
    c = pipeline._item(plano, item) if plano else None
    if c is None:
        raise LookupError("Corte não encontrado.")
    cfg = pipeline.cfg_do_lote(dados)
    ajustes = [a for a in c.get("dinheiro_ajustes") or [] if isinstance(a, dict)]
    out, falta, offset = [], False, 0.0
    for t in c.get("trechos") or []:
        ini, fim = float(t.get("inicio", 0)), float(t.get("fim", 0))
        pal = _palavras(lote, str(t.get("video")), cfg, dados)
        if pal is None:
            falta = True
            offset += fim - ini
            continue
        ws = [w for w in pal if ini <= float(w[0]) < fim]
        for tp, texto in efeitos.achar_dinheiro(ws, espaco=15.0):
            perto = " ".join(str(w[2]) for w in ws if tp - 4 <= float(w[0]) <= tp + 3)
            aj = next((a for a in ajustes if a.get("video") == t.get("video")
                       and abs(float(a.get("tempo", -99)) - float(tp)) < 1.0), None)
            out.append({"video": t.get("video"), "tempo": round(float(tp), 2),
                        "t_no_corte": round(offset + float(tp) - ini, 1), "ouvido": texto, "frase": perto.strip(),
                        "acao": (aj or {}).get("acao") or "manter",
                        "texto": (aj or {}).get("texto") if (aj or {}).get("acao") == "corrigir" else texto})
        offset += fim - ini
    return {"itens": out, "sem_transcricao": falta}


def limpar_ajustes(lista) -> list:
    """Ajustes vindos da tela: só os campos conhecidos; texto corrigido no formato "R$ 1.234,56"."""
    out = []
    for a in lista if isinstance(lista, list) else []:
        if not isinstance(a, dict) or a.get("acao") not in ("tirar", "corrigir"):
            continue
        try:
            tempo = round(float(a.get("tempo")), 2)
        except (TypeError, ValueError):
            continue
        item = {"video": str(a.get("video") or "")[:8], "tempo": tempo, "acao": a["acao"],
                "ouvido": str(a.get("ouvido") or "")[:30]}
        if a["acao"] == "corrigir":
            n = valor_numero(str(a.get("texto") or ""))
            if n is None or n <= 0 or n > 10_000_000:
                continue
            inteiro = f"{int(n):,}".replace(",", ".")
            cent = round((n - int(n)) * 100)
            item["texto"] = f"R$ {inteiro}" + (f",{cent:02d}" if cent else "")
        out.append(item)
    return out[:40]


def tempo_final(info_trechos: list, video: str, tempo: float) -> float | None:
    """Tempo do vídeo original -> tempo no vídeo final (mesma conta dos selos do render)."""
    from . import pausas
    for info in info_trechos:
        if info.get("cold"):
            continue
        if info.get("video") == video and info["orig_a"] - 0.3 <= tempo < info["orig_a"] + info["d"] + 0.3:
            ints = [(x + info["orig_a"], y + info["orig_a"]) for x, y in info["ints"]]
            if not ints:
                continue
            r = pausas.mapear(min(max(tempo, ints[0][0]), ints[-1][1] - 1e-3), ints)
            if r is None:
                r = next((pausas.mapear(x, ints) for x, _ in ints if x >= tempo), None)
            if r is not None:
                return info["offset"] + r
    return None


def aplicar_render(achados: list, corte: dict, info_trechos: list) -> list:
    """Filtro dos pop-ups do render: `achados` = [(t_final, texto, ...resto, tipo)] (tipo no fim). Tira os marcados
    "tirar" e troca o texto dos "corrigir". Sem ajustes, devolve igual. Nunca levanta erro."""
    ajustes = [a for a in corte.get("dinheiro_ajustes") or [] if isinstance(a, dict)]
    if not ajustes:
        return achados
    try:
        alvos = []
        for a in ajustes:
            tf = tempo_final(info_trechos, str(a.get("video")), float(a.get("tempo")))
            if tf is not None:
                alvos.append((tf, a))
        out = []
        for x in achados:
            if x[-1] != "dinheiro":
                out.append(x)
                continue
            aj = next((a for tf, a in alvos if abs(tf - x[0]) < 1.2), None)
            if aj is None:
                out.append(x)
            elif aj.get("acao") == "corrigir" and aj.get("texto"):
                out.append((x[0], aj["texto"], *x[2:]))
            # "tirar": não entra
        return out
    except Exception:  # noqa: BLE001
        return achados


def ouvido_no_fechamento(canal: str, data: str | None = None) -> dict | None:
    """P3: {valor, texto, lote, data, frase} do lote mais recente do canal (gravado em `data`, se dada) em que ele
    diz um valor perto de "fechamento/resultado/fechei/deu". None se não houver."""
    from . import efeitos, pipeline
    if not config.LOTES.exists():
        return None
    from . import canais
    cfg = config.carregar()
    lotes = []
    for p in config.LOTES.glob("*/lote.json"):
        dados = pipeline.ler(p.parent.name, "lote.json", {}) or {}
        if canais.canal_do_lote(dados, cfg) != canal:
            continue
        dia = dados.get("dia") or dados.get("data_gravacao") or time.strftime(
            "%Y-%m-%d", time.localtime(dados.get("criado", 0)))
        if data and dia != data:
            continue
        lotes.append((dados.get("criado", 0), p.parent.name, dados, dia))
    for _, lote, dados, dia in sorted(lotes, reverse=True)[:4]:
        chave = (lote, (config.LOTES / lote / "lote.json").stat().st_mtime)
        if chave in _cache_p3:
            r = _cache_p3[chave]
            if r:
                return r
            continue
        cfg = pipeline.cfg_do_lote(dados)
        melhor = None
        videos = dados.get("videos") or []
        for ordem, v in enumerate(videos):
            pal = _palavras(lote, v.get("id"), cfg, dados) or []
            if not pal:
                continue
            for tp, texto in efeitos.achar_dinheiro(pal, espaco=15.0):
                antes = " ".join(str(w[2]) for w in pal if tp - 20 <= float(w[0]) <= tp + 1)
                n = valor_numero(texto)
                if n is None or n < 20 or not _FECHO.search(antes):
                    continue
                # o mais tarde no dia (último vídeo, último momento) é o fechamento
                k = (ordem, float(tp))
                if melhor is None or k > melhor[0]:
                    frase = " ".join(str(w[2]) for w in pal if tp - 6 <= float(w[0]) <= tp + 2)
                    melhor = (k, {"valor": round(n, 2), "texto": texto, "lote": lote, "data": dia,
                                  "frase": frase.strip()[:160]})
        r = melhor[1] if melhor else None
        _cache_p3[chave] = r
        if r:
            return r
    return None
