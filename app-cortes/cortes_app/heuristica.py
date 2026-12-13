"""Modo sem IA (offline): escolhe momentos pelos sinais do próprio vídeo.

Sinais usados: risadas/reações (som alto sem fala), picos de volume na fala (ênfase), densidade de fala,
palavras e expressões típicas de momento forte, perguntas/exclamações. Voz do GPS ("vire à direita")
é ignorada. Pior que o Claude, mas funciona sem internet e sem limite de uso.
"""
import re

import numpy as np

from . import pausas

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


def _segmentos_uteis(tr: dict) -> list:
    return [s for s in tr["segmentos"] if s["texto"].strip() and not GPS.search(s["texto"])]


def _janelas(segs: list, dur_min: float, dur_max: float) -> list:
    out = []
    for i in range(len(segs)):
        j = i
        while j < len(segs) and segs[j]["fim"] - segs[i]["ini"] <= dur_max:
            if segs[j]["fim"] - segs[i]["ini"] >= dur_min:
                out.append((i, j))
            j += 1
    return out


def _gancho(segs: list) -> tuple:
    """Frase mais forte da janela para o texto na tela (+2 alternativas)."""
    frases = []
    for s in segs:
        for f in re.split(r"(?<=[.?!])\s+", s["texto"].strip()):
            f = f.strip(" ,.")
            if 12 <= len(f) <= 70:
                frases.append((_pontos_palavras(f) + (1 if "?" in f or "!" in f else 0), f))
    frases.sort(key=lambda x: (-x[0], len(x[1]) > 42))

    def encurtar(f):   # corta em palavra inteira, sem reticências nem vírgula pendurada
        if len(f) <= 42:
            return f
        return f[:42].rsplit(" ", 1)[0].rstrip(" ,;:-")
    curtas = [encurtar(f) for _, f in frases]
    if not curtas:
        curtas = [segs[0]["texto"].strip()[:40]]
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
    n = int(cfg.get("cortes_por_lote", 5))
    n_longos = int(cfg.get("cortes_longos", 2))
    minimo_longo = float(cfg.get("duracao_longa_min", 64)) + 4   # folga: as pausas saem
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
        for longo, (dmin, dmax) in ((False, (22, 55)), (True, (minimo_longo, 95))):
            for i, j in _janelas(segs, dmin, dmax):
                av = _avaliar(v, segs[i:j + 1], db, nivel, reac)
                av.update(video=v["id"], longo=longo, segs=segs[i:j + 1])
                cands.append(av)
    escolhidos = []

    def livre(c):
        return all(c["video"] != e["video"] or c["b"] <= e["a"] or c["a"] >= e["b"] for e in escolhidos)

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
        for x, y in c["risos"]:          # deixa a risada do fim terminar
            if x <= fim + 1.5:
                fim = max(fim, y + 0.3)
        proximos = [e["a"] for e in escolhidos if e["video"] == c["video"] and e["a"] >= c["b"]]
        if proximos:                     # sem invadir o próximo corte do mesmo vídeo
            fim = min(fim, min(proximos) - 0.3)
        frases = re.split(r"(?<=[.?!])\s+", c["texto"])
        emojis = [{"video": c["video"], "tempo": round((x + y) / 2, 2), "emoji": "risada"}
                  for x, y in c["risos"] if x - c["a"] > 3][:2]
        cortes.append({
            "titulo_gancho": gancho, "ganchos_alternativos": alternativos,
            "descricao": " ".join(frases[:2])[:220], "motivo": "Escolhido no modo sem IA: " + ", ".join(c["etiquetas"]).lower(),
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


def escolher_edicao(videos: list, cfg: dict) -> dict:
    """Roteiro simples em ordem: todas as falas (sem GPS), com respiros de estrada entre os vídeos."""
    cenas = []
    for n, v in enumerate(videos, 1):
        segs = _segmentos_uteis(v["transcricao"])
        cap = f"Parte {n}"
        if not segs:          # vídeo sem fala: só um respiro de estrada
            dur = float(v["transcricao"].get("duracao") or v.get("duracao") or 0)
            if dur > 4:
                cenas.append({"video": v["id"], "inicio": round(dur / 2 - 1.5, 2), "fim": round(dur / 2 + 1.5, 2), "capitulo": cap})
            continue
        cap = _nome_capitulo(segs) or cap
        ini, fim = segs[0]["ini"], segs[0]["fim"]
        for s in segs[1:]:
            if s["ini"] - fim <= 2.5:
                fim = s["fim"]
            else:
                cenas.append({"video": v["id"], "inicio": round(max(ini - 0.2, 0), 2), "fim": round(fim + 0.4, 2), "capitulo": cap})
                ini, fim = s["ini"], s["fim"]
        cenas.append({"video": v["id"], "inicio": round(max(ini - 0.2, 0), 2), "fim": round(fim + 0.4, 2), "capitulo": cap})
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
    return {"titulos": ["Um dia inteiro como motorista de aplicativo", "O que acontece dentro do meu carro",
                        "Mais um dia rodando de aplicativo"],
            "descricao": "Mais um dia na rotina de motorista de aplicativo: corridas, histórias e perrengues.",
            "momento_thumbnail": {"video": meio["video"], "inicio": meio["inicio"], "fim": meio["inicio"] + 1} if meio else None,
            "cenas": cenas}
