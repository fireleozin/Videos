"""Capítulos automáticos do vídeo longo do YouTube (1.6.2, R2). Sem IA.

Regras do YouTube (se não der para cumprir, o app não põe capítulo nenhum e avisa):
- o primeiro capítulo começa em 0:00;
- no mínimo 3 capítulos;
- cada capítulo com 10 s ou mais.

De onde vêm: os capítulos do roteiro (nome de cada grupo de cenas, que já vem do arco do dia e do gerador de
textos), com os tempos reais do vídeo final (inicios_trechos, gravados no render) ou, antes de gerar, a estimativa
da tela. Sem nomes no roteiro (narração por cima, por exemplo), cada vídeo gravado vira um capítulo. O título sai
das palavras do próprio criador (textos.capitulo: "A meta do dia", "Corrida pro aeroporto") ou do começo da fala,
nunca "Trecho 2". Palavrão no título sai mascarado (C*RALHO), como na legenda.

A pessoa ajusta na revisão (item["capitulos_ajustes"] = {"ligado": bool, "nomes": {chave: título},
"removidos": [chave]}); a chave é o título automático, que não muda de um render para outro.
Nunca para o destino "curto" (a versão curta não tem capítulos).
"""
from __future__ import annotations

import re

MIN_DUR = 10.0        # YouTube: cada capítulo com pelo menos 10 s
MIN_CAPS = 3          # YouTube: pelo menos 3 capítulos
MAX_TITULO = 40
AVISO_POUCOS = ("Não deu para montar 3 capítulos de 10 s ou mais (regra do YouTube): o vídeo vai sem capítulos "
                "na descrição.")


def _tempo(s: float) -> str:
    s = int(max(0.0, s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _mapa_censura(cfg: dict | None) -> dict:
    try:
        from . import config
        from .narracao import PALAVROES_EXTRA
        return {**(config.PADRAO.get("censura") or {}), **PALAVROES_EXTRA, **((cfg or {}).get("censura") or {})}
    except Exception:  # noqa: BLE001
        return {}


def _mascarar(texto: str, cfg: dict | None) -> str:
    from . import legendas
    mapa = _mapa_censura(cfg)
    return " ".join(legendas.censurar(p, mapa) for p in str(texto).split())


def limpar_titulo(texto: str) -> str:
    """Título de uma linha (sem quebra, sem tempo no começo, que confundiria o YouTube), até 40 caracteres."""
    t = " ".join(str(texto or "").replace("\r", " ").replace("\n", " ").split())
    t = re.sub(r"^\(?\d{1,2}(:\d{2}){1,2}\)?\s*[-–:]?\s*", "", t)   # "1:23 Nome" vira "Nome"
    t = t.strip(" -–:·")
    if len(t) > MAX_TITULO:
        t = t[:MAX_TITULO].rsplit(" ", 1)[0].rstrip(",.;:") or t[:MAX_TITULO]
    return t


def _da_fala(texto: str) -> str:
    """Começo da fala virando título curto ("Bora pro aeroporto"): primeira frase, até ~5 palavras."""
    t = " ".join(str(texto or "").split())
    if not t:
        return ""
    frase = re.split(r"(?<=[.!?…])\s", t)[0]
    palavras = [p for p in re.split(r"\s+", frase) if p]
    # muletas do começo ("então", "é", "tipo", "mano") não viram título
    while palavras and re.sub(r"[^\wÀ-ú]", "", palavras[0]).lower() in {
            "então", "entao", "é", "e", "tipo", "mano", "né", "ne", "aí", "ai", "bom", "ó", "olha", "cara", "galera",
            "pessoal", "ah", "eh", "hum", "uh", "tá", "ta", "beleza", "pois", "bem"}:
        palavras.pop(0)
    curto = " ".join(palavras[:5]).rstrip(",.;:!?…")
    if len(re.sub(r"[^\wÀ-ú]", "", curto)) < 4:
        return ""
    return curto[:1].upper() + curto[1:]


def _texto_trecho(t: dict, trs: dict | None) -> str:
    segs = ((trs or {}).get(t.get("video")) or {}).get("segmentos") or []
    try:
        a, b = float(t["inicio"]), float(t["fim"])
    except (KeyError, TypeError, ValueError):
        return ""
    return " ".join(str(s.get("texto", "")) for s in segs if s.get("fim", 0) > a + 0.2 and s.get("ini", 0) < b)


def inicios_estimados(item: dict) -> list:
    """Começo de cada trecho no vídeo final, antes do render (o mesmo cálculo da tela: já sem as pausas)."""
    trechos = item.get("trechos") or []
    bruto = sum(max(0.0, float(t.get("fim", 0)) - float(t.get("inicio", 0))) for t in trechos)
    try:
        fator = float(item.get("duracao_estimada") or 0) / float(item.get("duracao") or 0)
    except (TypeError, ValueError, ZeroDivisionError):
        fator = 1.0
    fator = fator if 0.2 < fator <= 1.5 else 1.0
    out, acc = [], 0.0
    for t in trechos:
        out.append(round(acc, 2))
        acc += max(0.0, float(t.get("fim", 0)) - float(t.get("inicio", 0))) * fator
    return out if bruto > 0 else []


def _grupos(trechos: list, inicios: list) -> list:
    """[(nome, [índices])] consecutivos. Sem nomes suficientes no roteiro: um grupo por vídeo gravado."""
    n = min(len(trechos), len(inicios))

    def por(chave):
        gs = []
        for i in range(n):
            k = chave(trechos[i])
            if gs and gs[-1][0] == k:
                gs[-1][1].append(i)
            else:
                gs.append((k, [i]))
        return gs
    nomeados = por(lambda t: str(t.get("capitulo") or "").strip())
    if sum(1 for k, _ in nomeados if k) >= MIN_CAPS:
        return nomeados
    por_video = por(lambda t: str(t.get("video") or ""))
    return [("", ids) for _k, ids in por_video] if len(por_video) > len(nomeados) else nomeados


def montar(item: dict, trs: dict | None = None, cfg: dict | None = None, duracao: float | None = None,
           tema: str | None = None) -> dict:
    """{"ligado", "real", "lista": [{chave, t, titulo, auto, removido, curto}], "validos": [{t, titulo}],
    "aviso"}. validos = o que vai na descrição (vazio quando desligado ou fora das regras do YouTube)."""
    from . import canais, heuristica, textos
    if tema is None and (cfg or {}).get("canal"):       # 1.7.4: "Quanto faturei?", "Errei o caminho" são do motorista
        tema = canais.tema(cfg, cfg["canal"])
    neutro = tema != "motorista" and bool((cfg or {}).get("canal"))

    lote = {}

    def da_fala(texto):
        """1.7.4: fora do canal de motorista, a parte mais forte do que pode ser público (sem endereço, telefone, nome…)."""
        if not neutro:
            return _da_fala(texto)
        if not lote:
            lote.update(heuristica.contexto_do_lote(list((trs or {}).values()), cfg))
        return heuristica.capitulo_da_fala([{"texto": f} for f in re.split(r"(?<=[.!?…])\s+", texto)],
                                           lambda s: heuristica.nivel_publico(s["texto"], cfg, lote))
    trechos = item.get("trechos") or []
    reais = item.get("inicios_trechos")
    real = isinstance(reais, list) and len(reais) == len(trechos) and bool(trechos)
    inicios = [float(x) for x in reais] if real else inicios_estimados(item)
    if duracao is None:
        duracao = float(item.get("duracao_final") or 0) if real else 0.0
    if not duracao and inicios:
        ult = trechos[min(len(trechos), len(inicios)) - 1]
        fator = 1.0 if real else ((item.get("duracao_estimada") or 0) / (item.get("duracao") or 1) or 1.0)
        duracao = inicios[-1] + max(0.0, float(ult.get("fim", 0)) - float(ult.get("inicio", 0))) * fator
    aj = item.get("capitulos_ajustes") if isinstance(item.get("capitulos_ajustes"), dict) else {}
    ligado = aj.get("ligado", True) is not False
    nomes = aj.get("nomes") if isinstance(aj.get("nomes"), dict) else {}
    removidos = set(str(x) for x in (aj.get("removidos") or []))

    # 1) grupos e títulos automáticos (palavras do criador; nunca "Trecho 2")
    caps, usados = [], {}
    grupos = _grupos(trechos, inicios)
    for gi, (nome, ids) in enumerate(grupos):
        texto = " ".join(_texto_trecho(trechos[i], trs) for i in ids)
        titulo = limpar_titulo(nome)
        if not titulo:
            pos = "primeiro" if gi == 0 else ("ultimo" if gi == len(grupos) - 1 else "")
            try:
                titulo = textos.capitulo(texto, pos, tema=tema, solto=True) if texto else ""
            except Exception:  # noqa: BLE001
                titulo = ""
            titulo = limpar_titulo(titulo or da_fala(texto)) or ("Começo" if gi == 0 else (
                f"Parte {gi + 1}" if neutro and texto else "Sem fala"))
        titulo = limpar_titulo(_mascarar(titulo, cfg))
        base, k = titulo, 2
        while titulo.lower() in usados:           # dois iguais: "Na estrada (2)" (o YouTube aceita, a pessoa entende)
            titulo = limpar_titulo(f"{base[:MAX_TITULO - 4]} ({k})")
            k += 1
        usados[titulo.lower()] = True
        caps.append({"chave": titulo, "t": round(float(inicios[ids[0]]), 2), "auto": titulo})
    if caps:
        caps[0]["t"] = 0.0
    # 2) capítulo de menos de 10 s se junta ao anterior (o primeiro, ao seguinte, que passa a começar em 0:00)
    juntos = []
    for c in caps:
        if juntos and c["t"] - juntos[-1]["t"] < MIN_DUR:
            juntos.pop()                           # o curto some: o anterior continua até este
            if not juntos:
                c = dict(c, t=0.0)
        juntos.append(c)
    while len(juntos) > 1 and duracao and duracao - juntos[-1]["t"] < MIN_DUR:
        juntos.pop()                               # o último ficou curto: some no anterior
    # 3) ajustes da pessoa (renomear, tirar)
    lista = []
    for c in juntos:
        novo = limpar_titulo(_mascarar(nomes.get(c["chave"], ""), cfg)) if nomes.get(c["chave"]) else ""
        lista.append({"chave": c["chave"], "t": c["t"], "auto": c["auto"], "titulo": novo or c["auto"],
                      "removido": c["chave"] in removidos})
    ficam = [dict(t=c["t"], titulo=c["titulo"]) for c in lista if not c["removido"]]
    if ficam:
        ficam[0]["t"] = 0.0                        # tirou o primeiro: o seguinte começa em 0:00
    ok = (len(ficam) >= MIN_CAPS and all(b["t"] - a["t"] >= MIN_DUR for a, b in zip(ficam, ficam[1:]))
          and (not duracao or duracao - ficam[-1]["t"] >= MIN_DUR))
    aviso = None
    if not trechos:
        aviso = "Este vídeo não tem cenas para virar capítulos."
    elif not ok:
        aviso = AVISO_POUCOS if len(ficam) < MIN_CAPS else (
            "Algum capítulo ficou com menos de 10 s (regra do YouTube): o vídeo vai sem capítulos na descrição.")
    validos = ficam if ok and ligado else []
    return {"ligado": ligado, "real": real, "lista": lista, "validos": validos, "aviso": aviso,
            "texto": texto_descricao(ficam) if ok else "", "duracao": round(float(duracao or 0), 2)}


def texto_descricao(validos: list) -> str:
    return "\n".join(f"{_tempo(c['t'])} {c['titulo']}" for c in validos)


_LINHA_CAP = re.compile(r"^\d{1,2}:\d{2}(:\d{2})?\s+\S")


def sem_capitulos(descricao: str) -> str:
    """A descrição sem um bloco de capítulos que já esteja no fim (para não pôr duas vezes)."""
    linhas = str(descricao or "").rstrip().split("\n")
    k = len(linhas)
    while k > 0 and _LINHA_CAP.match(linhas[k - 1].strip()):
        k -= 1
    if len(linhas) - k >= MIN_CAPS:
        linhas = linhas[:k]
    return "\n".join(linhas).rstrip()


def descricao_com_capitulos(descricao: str, validos: list) -> str:
    base = sem_capitulos(descricao)
    if not validos:
        return base
    return f"{base}\n\n{texto_descricao(validos)}".strip()
