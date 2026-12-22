"""Modo sem IA (offline): escolhe momentos pelos sinais do próprio vídeo.

Sinais usados: risadas/reações (som alto sem fala), picos de volume na fala (ênfase), densidade de fala,
palavras e expressões típicas de momento forte, perguntas/exclamações. Voz do GPS ("vire à direita")
é ignorada. Pior que o Claude, mas funciona sem internet e sem limite de uso.
"""
import re
from itertools import groupby

import numpy as np

from . import pausas, textos

FORTES = ["kkk", "haha", "caramba", "nossa", "meu deus", "mano", "olha", "acredita", "sério", "doido", "maluco",
          "rapaz", "socorro", "pelo amor", "que isso", "o que é isso", "cara", "velho", "absurdo", "inacreditável",
          "golpe", "polícia", "batida", "bateu", "acidente", "briga", "chorando", "ex", "namorad", "dinâmico",
          "cancelou", "cancelar", "avaliação", "gorjeta", "vomit", "bêbad", "bebad", "dormiu", "esqueceu", "perdeu",
          "nunca", "primeira vez", "pior", "melhor", "louco", "surreal", "imagina", "juro", "verdade", "mentira"]
GPS = re.compile(r"(vire à|vire a |siga |em \d+ metros|desembarque d|embarque d|corrida para o local|"
                 r"rota recalculada|seu destino|pegue a saída|mantenha-se|na rotatória|chegou ao)", re.I)


def _texto_janela(segs: list) -> str:
    return " ".join(s["texto"] for s in segs)


def _pontos_palavras(texto: str) -> int:
    t = texto.lower()
    return sum(t.count(k) for k in FORTES) + texto.count("?") + texto.count("!")


def _segmentos_uteis(tr: dict, neutro: bool = False) -> list:
    """Segmentos com fala, sem a voz do GPS. neutro (canal que não é de motorista): sai só a FRASE do GPS
    (heuristica.palavras_de_gps); o segmento que mistura GPS e fala fica com a fala. "desde" e "ate" dizem onde a voz do
    GPS acaba e começa, para a cena não passar por cima dela."""
    segs = [s for s in tr["segmentos"] if s["texto"].strip()]
    if not neutro:
        return [s for s in segs if not GPS.search(s["texto"])]
    from .heuristica import palavras_de_gps
    pal, gps = tr.get("palavras") or [], palavras_de_gps(tr)
    if not gps:
        return segs
    out, k = [], 0
    for s in segs:
        while k < len(pal) and pal[k][0] < s["ini"] - 0.05:
            k += 1
        dentro = []
        while k < len(pal) and pal[k][0] < s["fim"]:
            dentro.append(k)
            k += 1
        if not gps.intersection(dentro):
            out.append(dict(s))
            continue
        for ehgps, grupo in groupby(dentro, key=lambda x: x in gps):
            g = list(grupo)
            if not ehgps:
                out.append({**s, "ini": pal[g[0]][0], "fim": pausas._fim_real(pal[g[-1]]),
                            "texto": " ".join(str(pal[x][2]).strip() for x in g)})
    voz = [(pal[x][0], pausas._fim_real(pal[x])) for x in sorted(gps)]
    for s in out:
        s["desde"] = max((b for a, b in voz if a < s["ini"]), default=0.0)
        s["ate"] = min((a for a, b in voz if a >= s["fim"] - 0.05), default=float("inf"))
    return out


def _janelas(segs: list, dur_min: float, dur_max: float) -> list:
    out = []
    for i in range(len(segs)):
        j = i
        while j < len(segs) and segs[j]["fim"] - segs[i]["ini"] <= dur_max:
            if segs[j]["fim"] - segs[i]["ini"] >= dur_min:
                out.append((i, j))
            j += 1
    return out


_CONECTIVOS = re.compile(r"^(e|ou|mas|aí|então|ou melhor|bom|opa|tipo|né|porque|que|daí|e aí)[, ]+", re.I)
_FINAIS_FRACOS = {"pelo", "pela", "de", "da", "do", "das", "dos", "que", "a", "o", "e", "com", "pra", "para", "no",
                  "na", "em", "um", "uma", "os", "as", "se", "eu", "mas", "ou", "por", "aí", "tá", "é"}


def _limpar_gancho(f: str, limite: int = 42) -> str:
    f = f.strip(" ,.;:-")
    while True:
        novo = _CONECTIVOS.sub("", f)
        if novo == f:
            break
        f = novo
    if len(f) > limite:
        f = f[:limite].rsplit(" ", 1)[0]
    palavras = f.split()
    while palavras and palavras[-1].lower().strip(",.") in _FINAIS_FRACOS:   # não termina em "pelo", "de"...
        palavras.pop()
    f = " ".join(palavras).strip(" ,;:-")
    return f[:1].upper() + f[1:] if f else f


def _gancho(segs: list) -> tuple:
    """Frase mais forte da janela para o texto na tela (+2 alternativas)."""
    frases = []
    for s in segs:
        for f in re.split(r"(?<=[.?!])\s+", s["texto"].strip()):
            g = _limpar_gancho(f)
            if len(g) < 12:
                continue
            pontos = _pontos_palavras(g) + (1 if "?" in f or "!" in f else 0)
            pontos += 2 if re.search(r"\d|reais|mil\b|km|quilômetro", g, re.I) else 0   # número chama atenção
            pontos -= 1 if len(f) > 60 else 0
            frases.append((pontos, g))
    frases.sort(key=lambda x: -x[0])
    vistos, curtas = set(), []
    for _, g in frases:
        if g.lower() not in vistos:
            vistos.add(g.lower())
            curtas.append(g)
    if not curtas:
        curtas = [_limpar_gancho(segs[0]["texto"])]
    return curtas[0], curtas[1:3]


def _avaliar(v: dict, segs: list, db, nivel: float, reac: list) -> dict:
    a, b = segs[0]["ini"], segs[-1]["fim"]
    dur = max(b - a, 1.0)
    texto = _texto_janela(segs)
    n_pal = len(texto.split())
    densidade = n_pal / dur                               # palavras por segundo (2,5 = conversa animada)
    risos = sum(min(y, b + 2) - max(x, a) for x, y in reac if y > a and x < b + 2)
    enfase = 0.0
    if db is not None and len(db):
        trecho = db[int(a / pausas.PASSO): int(b / pausas.PASSO) + 1]
        if len(trecho):
            enfase = float(np.percentile(trecho, 95)) - nivel
    pal = _pontos_palavras(texto)
    inicio = _pontos_palavras(segs[0]["texto"]) + ("?" in segs[0]["texto"]) * 2
    n_gancho = int(min(100, 45 + 12 * inicio + 3 * max(enfase, 0)))
    n_emocao = int(min(100, 35 + 18 * risos + 4 * max(enfase, 0) + 4 * pal))
    n_arco = int(min(100, 40 + 10 * min(len(segs), 5) + (15 if risos else 0)))
    n_auto = int(min(100, 50 + 8 * min(densidade, 3) + (10 if segs[-1]["texto"].strip().endswith((".", "!", "?")) else 0)))
    etiquetas = []
    if risos >= 0.8:
        etiquetas.append("Risadas · pico de áudio")
    elif enfase >= 12:
        etiquetas.append("Pico de áudio")
    if pal >= 4:
        etiquetas.append("Palavras-chave · ênfase")
    if densidade >= 2.4:
        etiquetas.append("Densidade de fala")
    pontos = 0.35 * n_gancho + 0.25 * n_arco + 0.25 * n_emocao + 0.15 * n_auto
    frac = None
    if v.get("rostos"):
        from . import rostos
        frac = rostos.fracao_com_rosto(v["rostos"], a, b)
    if frac is not None:          # quem fala aparecendo na câmera vale muito mais
        pontos *= 0.55 + 0.45 * frac
        if frac < 0.3:
            etiquetas.append("Pouco rosto na câmera")
    return {"a": a, "b": b, "notas": (n_gancho, n_arco, n_emocao, n_auto), "etiquetas": etiquetas[:3] or ["Conversa"],
            "pontos": pontos, "texto": texto,
            "risos": [(x, y) for x, y in reac if y > a and x < b + 2]}


def escolher(videos: list, cfg: dict) -> list:
    """Mesmo formato de saída do Claude (selecionar.escolher)."""
    n = int(cfg.get("cortes_por_lote", 5)) + int(cfg.get("cortes_reserva", 2))
    n_longos = int(cfg.get("cortes_longos", 2))
    minimo_longo = float(cfg.get("duracao_longa_min", 64))
    pmax = float(cfg.get("pausa_max_cortes", 0.6))
    cands = []
    for v in videos:
        segs = _segmentos_uteis(v["transcricao"])
        if len(segs) < 2:
            continue
        try:
            db = pausas.energia(v["caminho"])
        except Exception:
            db = None
        idx = [int(w[0] / pausas.PASSO) for w in v["transcricao"]["palavras"]]
        nivel = float(np.median(db[[i for i in idx if i < len(db)]])) if db is not None and len(db) and idx else -30.0
        reac = v.get("reacoes", [])
        palavras = v["transcricao"]["palavras"]
        vad = pausas.fala_vad(v["caminho"])
        for longo, (dmin, dmax) in ((False, (22, 70)), (True, (minimo_longo, 130))):
            for i, j in _janelas(segs, dmin, dmax):
                a, b = segs[i]["ini"], segs[j]["fim"]
                # duração que sobra depois de tirar as pausas (é o que conta para o +1 min)
                liquida = sum(y - x for x, y in pausas.intervalos(a, b, palavras, db, pmax, vad=vad))
                if longo and liquida < minimo_longo + 1:
                    continue
                if not longo and not (20 <= liquida <= 55):
                    continue
                ws = [w for w in palavras if a <= w[0] < b]
                fala = sum(pausas._fim_real(w) - w[0] for w in ws)
                if fala / max(b - a, 1) < 0.45:      # mais silêncio/barulho que fala: não é corte
                    continue
                av = _avaliar(v, segs[i:j + 1], db, nivel, reac)
                # fala mal transcrita (conversa longe do microfone, barulho): o gancho e a legenda saem errados
                probs = [w[3] for w in ws if len(w) > 3]
                confianca = float(np.mean(probs)) if probs else 1.0
                if confianca < 0.6:
                    av["pontos"] *= 0.6
                    av["etiquetas"].append("Áudio difícil")
                av.update(video=v["id"], longo=longo, segs=segs[i:j + 1], liquida=round(liquida, 1))
                cands.append(av)
    escolhidos = []

    def livre(c):   # sem sobrepor e com 20 s de distância de outro corte do mesmo vídeo (nada de repetir cena)
        return all(c["video"] != e["video"] or c["b"] + 20 <= e["a"] or c["a"] >= e["b"] + 20 for e in escolhidos)

    for c in sorted([c for c in cands if c["longo"]], key=lambda c: -c["pontos"]):
        if sum(e["longo"] for e in escolhidos) >= n_longos:
            break
        if livre(c):
            escolhidos.append(c)
    for c in sorted([c for c in cands if not c["longo"]], key=lambda c: -c["pontos"]):
        if len(escolhidos) >= n:
            break
        if livre(c):
            escolhidos.append(c)

    # notas relativas ao próprio material: o melhor momento do dia fica perto de 95, o mediano perto de 60
    todos = sorted(c["pontos"] for c in cands) or [0]
    base, topo = todos[len(todos) // 2], todos[-1]
    for c in escolhidos:
        alvo = 55 + 40 * (c["pontos"] - base) / max(topo - base, 1e-6)     # mediano do dia ≈ 55, melhor ≈ 95
        fator = max(alvo, 30) / max(c["pontos"], 1)
        c["notas"] = tuple(int(min(100, max(0, x * fator))) for x in c["notas"])

    cortes = []
    for c in escolhidos:
        gancho, alternativos = _gancho(c["segs"])
        fim = c["b"]
        for x, y in c["risos"]:          # deixa a risada do fim terminar (no máximo 3 s a mais)
            if x <= fim + 1.5:
                fim = min(max(fim, y + 0.3), c["b"] + 3)
        proximos = [e["a"] for e in escolhidos if e["video"] == c["video"] and e["a"] >= c["b"]]
        if proximos:                     # sem invadir o próximo corte do mesmo vídeo
            fim = min(fim, min(proximos) - 0.3)
        frases = re.split(r"(?<=[.?!])\s+", c["texto"])
        emojis = [{"video": c["video"], "tempo": round((x + y) / 2, 2), "emoji": "risada"}
                  for x, y in c["risos"] if x - c["a"] > 3][:2]
        cortes.append({
            "titulo_gancho": gancho, "ganchos_alternativos": alternativos,
            "descricao": "", "motivo": "Escolhido no modo sem IA: " + ", ".join(c["etiquetas"]).lower(),
            "nota_gancho": c["notas"][0], "nota_arco": c["notas"][1], "nota_emocao": c["notas"][2],
            "nota_autonomia": c["notas"][3], "longo": c["longo"], "etiquetas": c["etiquetas"], "emojis": emojis,
            "trechos": [{"video": c["video"], "inicio": round(max(c["a"] - 0.2, 0), 2), "fim": round(fim, 2)}],
        })
    for c in cortes:
        c["forca"] = round(0.35 * c["nota_gancho"] + 0.25 * c["nota_arco"]
                           + 0.25 * c["nota_emocao"] + 0.15 * c["nota_autonomia"])
    return cortes


def _nome_capitulo(segs: list) -> str:
    """Nome curto e limpo para o capítulo: a primeira frase forte e curta, cortada em palavra inteira."""
    melhor = ""
    for s in segs[:6]:
        for f in re.split(r"(?<=[.?!,])\s+", s["texto"].strip()):
            f = re.sub(r"^(e |mas |aí |então |bom,? |opa,? |galera,? |rapaziada,? |mano,? )+", "", f.strip(), flags=re.I)
            f = f.strip(" ,.;:!?-")
            if 8 <= len(f) <= 32 and _pontos_palavras(f) >= _pontos_palavras(melhor):
                melhor = f if _pontos_palavras(f) or not melhor else melhor
    if not melhor:
        txt = re.sub(r"\s+", " ", " ".join(s["texto"] for s in segs[:2])).strip()
        melhor = txt[:32].rsplit(" ", 1)[0].strip(" ,.;:!?-") if len(txt) > 32 else txt
    return melhor[:1].upper() + melhor[1:]


def escolher_edicao(videos: list, cfg: dict, nome=None) -> dict:
    """Roteiro simples em ordem: todas as falas (sem GPS), com respiros de cenas sem fala entre os vídeos. Títulos e
    descrição: a reserva neutra (heuristica.escolher_edicao põe os do canal: os de motorista ou os tirados da fala).
    `nome(vídeo, segmentos)`: nome do capítulo nos canais que não são de motorista (heuristica.nome_de_capitulo)."""
    cenas = []
    for n, v in enumerate(videos, 1):
        segs = _segmentos_uteis(v["transcricao"], bool(v.get("_neutro")))
        cap = f"Parte {n}"
        if not segs:          # vídeo sem fala: só um respiro
            dur = float(v["transcricao"].get("duracao") or v.get("duracao") or 0)
            if dur > 4:
                cenas.append({"video": v["id"], "inicio": round(dur / 2 - 1.5, 2), "fim": round(dur / 2 + 1.5, 2), "capitulo": cap})
            continue
        cap = (nome(v, segs) if nome else _nome_capitulo(segs)) or cap
        pedacos = [[segs[0], segs[0]]]          # [primeiro, último] segmento de cada cena
        for s in segs[1:]:
            ult = pedacos[-1][1]
            if s["ini"] - ult["fim"] <= 2.5 and s["ini"] <= ult.get("ate", s["ini"]):
                pedacos[-1][1] = s
            else:
                pedacos.append([s, s])
        for a, b in pedacos:
            cenas.append({"video": v["id"], "inicio": round(max(a["ini"] - 0.2, a.get("desde", 0)), 2),
                          "fim": round(min(b["fim"] + 0.4, b.get("ate", b["fim"] + 0.4)), 2), "capitulo": cap})
    # junta capítulos curtos com o seguinte (o YouTube pede capítulos de 10 s+; muitos capítulos cansam)
    blocos = []
    for c in cenas:
        if blocos and blocos[-1]["cap"] == c["capitulo"]:
            blocos[-1]["cenas"].append(c)
        else:
            blocos.append({"cap": c["capitulo"], "cenas": [c]})
    juntos = []
    for b in blocos:
        dur = sum(x["fim"] - x["inicio"] for x in b["cenas"])
        if juntos and (juntos[-1]["dur"] < 75 or dur < 20):
            juntos[-1]["cenas"] += b["cenas"]
            juntos[-1]["dur"] += dur
        else:
            juntos.append({"cap": b["cap"], "cenas": list(b["cenas"]), "dur": dur})
    for j in juntos:
        for c in j["cenas"]:
            c["capitulo"] = j["cap"]

    # mantém a duração dentro do alvo: tira as cenas menos interessantes (sem mudar a ordem)
    alvo = float(cfg.get("duracao_edicao_max", 15)) * 60
    texto_cena = {}
    for v in videos:
        for s in v["transcricao"]["segmentos"]:
            texto_cena.setdefault(v["id"], []).append(s)

    def interesse(c):
        txt = " ".join(s["texto"] for s in texto_cena.get(c["video"], []) if c["inicio"] <= s["ini"] < c["fim"])
        return (_pontos_palavras(txt) + 1) / max(c["fim"] - c["inicio"], 1) ** 0.5

    while cenas and sum(c["fim"] - c["inicio"] for c in cenas) > alvo * 1.1 and len(cenas) > 3:
        cenas.remove(min(cenas, key=interesse))
    meio = cenas[len(cenas) // 2] if cenas else None
    return {"titulos": list(textos.EDICAO_RESERVA["titulos"]), "descricao": textos.EDICAO_RESERVA["descricao"],
            "momento_thumbnail": {"video": meio["video"], "inicio": meio["inicio"], "fim": meio["inicio"] + 1} if meio else None,
            "cenas": cenas}
