"""Modo sem IA (v2): escolha dos momentos e textos sem IA paga.

Mudanças em relação à v1:
- Unidade de corte = FRASE montada das palavras do Whisper (não o segmento, que às vezes junta 28 s numa linha só).
- Voz do GPS/app vira FRONTEIRA e é tirada dos trechos (o corte pode pular a voz do GPS: vários "trechos").
- Pontuação por sinais: léxico do vlog de motorista (dinheiro, km, dinâmico, Uber/99, surpresa, desabafo,
  pergunta ao público, resultado), estrutura de história (gancho no começo -> desfecho no fim), ênfase de voz,
  ritmo de fala, eventos sonoros (risada/grito do CED/YAMNet, se houver), rosto na câmera, confiança do Whisper.
- Penaliza: abertura/encerramento ("deixa seu like"), cortesias com passageiro ("bom dia, tudo bom", "obrigado"),
  oração, enrolação repetida ("vamos que vamos"), começar no meio da frase, terminar antes do desfecho.
Mesma saída do Claude (selecionar.escolher).
"""
import re

import numpy as np

from . import pausas, textos

# ---------------------------------------------------------------- voz do GPS / app (Waze, Google Maps, Uber)
GPS = re.compile(
    r"(\bvirem? (à|a|na)\b|\bvire\b|\bsiga\b|\bem \d+ ?(metros|m)\b|desembarque d|embarque d|corrida para o local|"
    r"rota recalculada|recalculando|seu destino|dirija(-se)? |pegue a saída|mantenha-se|na rotatória|chegou ao|"
    r"faça (um )?retorno|cinto de segurança|lembre-se de|continue (na|pela|em)\b|radar (reportado|à frente)|"
    r"local de partida)", re.I)

# ---------------------------------------------------------------- léxico (peso, padrão)
L = lambda *ps: re.compile("|".join(ps), re.I)
LEX = {
    "dinheiro": (2.0, L(r"\breais\b", r"r\$ ?\d", r"\bconto\b", r"\bmangos?\b", r"mangotes?", r"\bgrana\b", r"\bfatur",
                       r"\bganh(ei|ou|ar|ava|ando|o)\b", r"\bpag(ando|ou|a|ar) (mal|bem|igual|pouco|muito)", r"\blucro\b",
                       r"\bgorjeta", r"\bdinheiro\b", r"\bgastei\b", r"\btaxa\b", r"\btarifa")),
    "numero": (0.8, L(r"\b\d+([.,]\d+)?\b", r"\bmil\b", r"\bcem\b|\bcento\b|\bduzent|\btrezent|\bquatrocent|\bquinhent")),
    "distancia": (1.0, L(r"quil[ôo]metros?", r"\bkm\b", r"\bkm\s*\d", r"\brodamos\b|\brodei\b|\brodando\b")),
    "app": (0.6, L(r"\buber\b", r"\b99\b", r"\bblack\b", r"\bcomfort\b", r"\bdin[âa]mico", r"\bcorrida", r"\bviagem\b",
                  r"\bpassageir", r"\bcancel", r"\bavalia", r"\bnota\b", r"\bmeta\b", r"\bmapa\b", r"\btocou\b|\btoca\b",
                  r"\bcombust[íi]vel\b", r"\bgasolina\b|\betanol\b")),
    "surpresa": (2.2, L(r"(você|cê|tu) é louco", r"\bcê louco", r"\bcaraca\b", r"\bcaramba\b", r"\bnossa\b",
                       r"n[ãa]o é poss[íi]vel", r"olha (isso|onde|o que|como|lá|o dinâmico|aí)", r"\bacredita\b",
                       r"o que é isso", r"que isso", r"\bsocorro\b", r"mano do céu", r"\bsurreal\b", r"\bdo nada\b",
                       r"\bviolento\b", r"a milh[ãa]o", r"\bchama!", r"\bmeu deus\b(?! (seja|me|aben))")),
    "desabafo": (1.8, L(r"n[ãa]o é f[áa]cil", r"\bcansa[çc]o\b", r"\bquebrado\b", r"coluna chora", r"\bcomplicado\b",
                       r"\bpauleira\b", r"\bcorreria\b", r"\bperrengue", r"n[ãa]o toca nada", r"\bparado\b",
                       r"\bp\*?rra\b|\bporra\b", r"puta que pariu", r"\bc\*?ralho\b|\bcaralho\b", r"vai tomar banho",
                       r"\bloucura\b", r"\bno osso\b")),
    "publico": (2.0, L(r"\bchut(a|e) a[íi]", r"qual (que )?é o chute", r"\bcomenta", r"coment[áa]rio",
                      r"o que (vocês|cê|você) acha", r"\bquanto (será|vocês acham|você acha)", r"\bme fala\b",
                      r"\bvocê sabia\b", r"\bimagina\b")),
    "resultado": (1.6, L(r"\bfechamento\b", r"\bresultado\b", r"\bdeu\b \d|\bdeu \w+ reais", r"\bchegamos\b", r"\bconseguimos\b",
                        r"\bbat(i|eu|er) a meta", r"\bdobr(o|ar) (da|a) meta", r"\bno final\b", r"\btotal\b",
                        r"\bfaturamento\b", r"olha o que eu falei", r"t[áa] vendo")),
    "historia": (1.4, L(r"\bveio uma (viagem|corrida)", r"\bpeguei (uma|outra)", r"\berrei\b", r"\besqueci\b", r"\bperdi\b",
                       r"\bmulta\b", r"\bpol[íi]cia\b", r"\bbriga\b", r"\bgolpe\b", r"\bb[êe]bad", r"\bvomit",
                       r"\bele falou\b|\bela falou\b", r"\bme pediu\b", r"\bprimeira vez\b", r"\bnunca\b",
                       r"olha onde eu vim parar", r"\bvim parar\b")),
    "humor": (2.5, L(r"\bk{3,}", r"\b(ha){2,}", r"\brs{2,}\b", r"\bkkk")),
}
RUIM = {   # penalidades (peso negativo)
    "abertura_encerramento": (3.0, L(r"seja(m)? (muito )?bem[- ]vind", r"mais um v[íi]deo do canal", r"deixa (seu|o) like",
                                     r"se inscreve", r"at[ée] o pr[óo]ximo v[íi]deo", r"\btamo junto\b", r"ativa o sininho",
                                     r"\bfortalecida\b")),
    "cortesia": (1.6, L(r"bom dia,? tudo bom", r"boa (tarde|noite),? tudo bom", r"\bobrigad[oa]\b", r"tenha um[a]? [óo]tim",
                        r"\btchau\b", r"bom servi[çc]o", r"\bvoc[êe] tamb[ée]m\b", r"\bcertinho\b")),
    "oracao": (2.5, L(r"deus aben[çc]oe", r"me proteja", r"te pe[çc]o", r"\bpai\b.*\bguie|\bme guie\b", r"\bsatan", r"\bdiabo\b")),
    "enrolacao": (0.4, L(r"vamos que vamos", r"bora que bora", r"\bbora,? bora", r"\bt[áa] ligado\b", r"\bentendeu\?")),
}
CONECTIVO_INICIO = re.compile(r"^(e|ou|mas|que|porque|pra|para|de|do|da|com|então|tipo|né|daí|se|nem|no|na)\b", re.I)
FINAL_FRACO = re.compile(r"\b(o|a|de|do|da|que|e|com|pra|para|no|na|um|uma|se|eu|mas|por|tipo|aí|é)[,]?$", re.I)


def _lex(texto: str, tabela: dict) -> dict:
    return {k: len(p.findall(texto)) for k, (w, p) in tabela.items()}


def _pontos_lex(c: dict, tabela: dict, teto: int = 4) -> float:
    return sum(tabela[k][0] * min(n, teto) for k, n in c.items())


# ---------------------------------------------------------------- frases
def frases(tr: dict, gap: float = 1.0, max_dur: float = 14.0) -> list:
    """Frases a partir das palavras: quebra em pausa >= gap ou pontuação final seguida de pausa.
    Marca as frases da voz do GPS (pelo segmento do Whisper em que caem)."""
    pal = tr.get("palavras") or []
    segs_gps = [(s["ini"], s["fim"]) for s in tr.get("segmentos", []) if GPS.search(s["texto"])]
    out, cur = [], []

    def fecha():
        if cur:
            ini, fim = cur[0][0], pausas._fim_real(cur[-1])
            txt = " ".join(str(w[2]) for w in cur).strip()
            meio = (ini + fim) / 2
            gps = any(x - 0.3 <= meio <= y + 0.3 for x, y in segs_gps) or bool(GPS.search(txt))
            probs = [w[3] for w in cur if len(w) > 3]
            out.append({"ini": ini, "fim": fim, "texto": txt, "gps": gps, "n": len(cur),
                        "conf": float(np.mean(probs)) if probs else 1.0})
            cur.clear()

    for k, w in enumerate(pal):
        if cur:
            pausa = w[0] - pausas._fim_real(cur[-1])
            fim_frase = str(cur[-1][2]).endswith((".", "?", "!"))
            if pausa >= gap or (fim_frase and pausa >= 0.25) or (w[0] - cur[0][0] > max_dur and pausa >= 0.15):
                fecha()
        cur.append(w)
    fecha()
    # frase de 1-2 palavras sem pontuação final ("403", "Rapaziada,") gruda na seguinte: não é começo de corte
    juntas = []
    for f in out:
        if juntas and juntas[-1]["n"] <= 2 and not juntas[-1]["gps"] and not f["gps"] \
                and f["ini"] - juntas[-1]["fim"] < 1.6 and not juntas[-1]["texto"].endswith((".", "?", "!")):
            p = juntas[-1]
            p.update(fim=f["fim"], texto=p["texto"] + " " + f["texto"], conf=(p["conf"] * p["n"] + f["conf"] * f["n"]) / (p["n"] + f["n"]),
                     n=p["n"] + f["n"])
        else:
            juntas.append(f)
    out = juntas
    for f in out:
        f["lex"] = _lex(f["texto"], LEX)
        f["ruim"] = _lex(f["texto"], RUIM)
        f["pos"] = _pontos_lex(f["lex"], LEX, 2)
        f["neg"] = _pontos_lex(f["ruim"], RUIM, 2)
    return out


# ---------------------------------------------------------------- sinais de áudio opcionais
def _evento(v: dict, a: float, b: float, grupo: str) -> float:
    """Maior score do grupo (risada/grito) do CED/YAMNet entre a e b+2 s. 0 sem dado."""
    ev = v.get("eventos_som") or {}
    t, s = ev.get("t"), ev.get(grupo)
    if not t or not s:
        return 0.0
    t, s = np.asarray(t), np.asarray(s)
    m = (t >= a) & (t <= b + 2)
    return float(s[m].max()) if m.any() else 0.0


def _avaliar(v: dict, fs: list, db, nivel: float, ritmo_base: float) -> dict:
    uteis = [f for f in fs if not f["gps"]]
    a, b = uteis[0]["ini"], uteis[-1]["fim"]
    dur = max(b - a, 1.0)
    texto = " ".join(f["texto"] for f in uteis)
    lex = _lex(texto, LEX)
    ruim = _lex(texto, RUIM)
    teto = max(4, int(dur / 12))                      # o teto por categoria cresce com a duração (longo não é punido 2x)
    pos = _pontos_lex(lex, LEX, teto)
    neg = _pontos_lex(ruim, RUIM, teto)
    n_pal = sum(f["n"] for f in uteis)
    fala = sum(f["fim"] - f["ini"] for f in uteis)
    ritmo = n_pal / max(fala, 1)                           # palavras por segundo falado
    cobertura = sum(1 for f in uteis if f["pos"] >= 1.5) / len(uteis)   # quantas frases "seguram" o interesse

    # gancho: as frases dos ~6 primeiros segundos; desfecho: as dos ~6 últimos
    ini2 = [f for f in uteis if f["ini"] < a + 6] or uteis[:1]
    g = sum(f["pos"] - f["neg"] for f in ini2) + 1.5 * any("?" in f["texto"] for f in ini2)
    if CONECTIVO_INICIO.match(uteis[0]["texto"]):
        g -= 2.0                                            # começa no meio do raciocínio
    if uteis[0]["ruim"]["cortesia"] or uteis[0]["ruim"]["abertura_encerramento"]:
        g -= 3.0
    fim2 = [f for f in uteis if f["fim"] > b - 6] or uteis[-1:]
    d = sum(f["lex"]["resultado"] * 1.5 + f["lex"]["surpresa"] + f["lex"]["dinheiro"] * 0.8 + f["lex"]["humor"] * 2
            + f["lex"]["desabafo"] * 0.8 for f in fim2)
    d += 1.0 if uteis[-1]["texto"].endswith(("!", "?", ".")) else 0
    d -= 1.5 if FINAL_FRACO.search(uteis[-1]["texto"]) else 0
    # arco: tem gancho E desfecho E algo no meio (setup -> payoff)
    meio = [f for f in uteis if f not in ini2 and f not in fim2]
    arco = min(g, 6) * 0.5 + min(d, 6) * 0.5 + (2.0 if meio and sum(f["pos"] for f in meio) >= 3 else 0)

    enfase = 0.0
    if db is not None and len(db):
        trecho = db[int(a / pausas.PASSO): int(b / pausas.PASSO) + 1]
        if len(trecho):
            enfase = float(np.percentile(trecho, 95)) - nivel
    risada = max(_evento(v, a, b, "risada"), 0)
    grito = max(_evento(v, a, b, "grito"), 0)
    tom = 0.0
    if v.get("tom_fn"):
        tom = v["tom_fn"](a, b)

    # fronteiras naturais: começa depois de silêncio/começo do arquivo e termina antes de silêncio/fim do arquivo
    todas = v.get("_fs", [])
    k0 = todas.index(fs[0]) if fs[0] in todas else 0
    k1 = todas.index(fs[-1]) if fs[-1] in todas else len(todas) - 1
    antes = fs[0]["ini"] - todas[k0 - 1]["fim"] if k0 > 0 else 99
    depois = todas[k1 + 1]["ini"] - fs[-1]["fim"] if k1 + 1 < len(todas) else 99
    fronteira = (2.0 if antes >= 2.0 or k0 == 0 else 0) + (1.5 if depois >= 2.0 or k1 == len(todas) - 1 else 0)
    # começa/termina no meio da frase (o Whisper quebrou "403 | quilômetros, quanto será...")
    if k0 > 0 and antes < 1.0 and not todas[k0 - 1]["texto"].endswith((".", "?", "!")):
        g -= 2.5
    if k1 + 1 < len(todas) and depois < 1.0 and not fs[-1]["texto"].endswith((".", "?", "!")) \
            and todas[k1 + 1]["texto"][:1].islower():
        d -= 2.0
    if dur >= 60:
        fronteira *= 2            # corte longo precisa se sustentar sozinho: começo e fim de assunto pesam mais
    intensidade = pos / max(dur, 10) ** 0.5               # sinais por raiz da duração: corte longo não ganha só por ser longo
    pontos = (2.2 * min(g, 8) + 1.6 * min(max(d, -3), 6) + 1.2 * arco + 6.0 * intensidade + 5.0 * cobertura
              - 0.9 * neg + 0.25 * max(min(enfase, 20), 0) + 1.5 * max(min(tom, 2), 0)
              + 1.5 * fronteira + 12 * risada + 6 * grito + 1.5 * max(min(ritmo - ritmo_base, 1.0), -1.0))
    frac = None
    if v.get("rostos"):
        from . import rostos
        frac = rostos.fracao_com_rosto(v["rostos"], a, b)
    if frac is not None:
        pontos *= 0.8 + 0.2 * frac     # GoPro no painel: o desabafo vale mesmo sem rosto
    conf = float(np.mean([f["conf"] for f in uteis]))
    if conf < 0.7:                                     # conversa longe do microfone: gancho e legenda saem errados
        pontos *= 0.5
    etiquetas = []
    if risada >= 0.3:
        etiquetas.append("Risadas · pico de áudio")
    for k, nome in (("dinheiro", "Dinheiro · valores"), ("surpresa", "Reação de surpresa"), ("desabafo", "Desabafo"),
                    ("publico", "Pergunta ao público"), ("resultado", "Desfecho com resultado"), ("historia", "História de corrida")):
        if lex[k] >= (2 if k in ("dinheiro", "resultado") else 1):
            etiquetas.append(nome)
    if frac is not None and frac < 0.3:
        etiquetas.append("Pouco rosto na câmera")
    if conf < 0.7:
        etiquetas.append("Áudio difícil")
    notas = (int(np.clip(45 + 6 * g, 0, 100)), int(np.clip(40 + 7 * arco, 0, 100)),
             int(np.clip(35 + 5 * pos / max(dur / 30, 1) + 40 * risada + 2 * max(enfase, 0), 0, 100)),
             int(np.clip(55 + 8 * d - 10 * (CONECTIVO_INICIO.match(uteis[0]["texto"]) is not None), 0, 100)))
    ev = v.get("eventos_som") or {}
    risadas_t = [(t, sc) for t, sc in zip(ev.get("t", []), ev.get("risada", [])) if a + 1 <= t <= b and sc >= 0.3]
    return {"a": a, "b": b, "pontos": pontos, "risadas_t": risadas_t, "texto": texto, "frases": fs, "lex": lex, "etiquetas": etiquetas[:3] or ["Conversa"],
            "notas": notas, "conf": conf, "risada": risada, "frac": frac}


def _janelas(fs: list, dmin: float, dmax: float, gap_max: float = 8.0) -> list:
    """(i, j) de frases consecutivas, começando e terminando em frase que não é GPS, sem buraco > gap_max."""
    out = []
    for i in range(len(fs)):
        if fs[i]["gps"]:
            continue
        for j in range(i, len(fs)):
            if j > i and fs[j]["ini"] - fs[j - 1]["fim"] > gap_max:
                break
            d = fs[j]["fim"] - fs[i]["ini"]
            if d > dmax:
                break
            if d >= dmin and not fs[j]["gps"]:
                out.append((i, j))
    return out


def _trechos(video: str, fs: list, a: float, b: float) -> list:
    """Intervalos do corte pulando a voz do GPS (o resto das pausas o pausas.intervalos já tira)."""
    gps = [(f["ini"] - 0.15, f["fim"] + 0.2) for f in fs if f["gps"] and a < f["ini"] < b]
    out, ini = [], a
    for x, y in gps:
        if x - ini > 0.5:
            out.append({"video": video, "inicio": round(max(ini, 0), 2), "fim": round(x, 2)})
        ini = y
    if b - ini > 0.5:
        out.append({"video": video, "inicio": round(max(ini, 0), 2), "fim": round(b, 2)})
    return out


def escolher(videos: list, cfg: dict) -> list:
    n = int(cfg.get("cortes_por_lote", 5)) + int(cfg.get("cortes_reserva", 2))
    n_longos = int(cfg.get("cortes_longos", 2))
    minimo_longo = float(cfg.get("duracao_longa_min", 66))
    pmax = float(cfg.get("pausa_max_cortes", 0.6))
    cands = []
    for v in videos:
        fs = frases(v["transcricao"])
        v["_fs"] = fs
        if sum(1 for f in fs if not f["gps"]) < 2:
            continue
        try:
            db = pausas.energia(v["caminho"])
        except Exception:
            db = None
        palavras = v["transcricao"]["palavras"]
        idx = [int(w[0] / pausas.PASSO) for w in palavras]
        nivel = float(np.median(db[[i for i in idx if i < len(db)]])) if db is not None and len(db) and idx else -30.0
        vad = pausas.fala_vad(v["caminho"])
        uteis = [f for f in fs if not f["gps"]]
        ritmo_base = sum(f["n"] for f in uteis) / max(sum(f["fim"] - f["ini"] for f in uteis), 1)
        for longo, (dmin, dmax) in ((False, (14, 75)), (True, (minimo_longo, 150))):
            for i, j in _janelas(fs, dmin, dmax):
                a, b = fs[i]["ini"], fs[j]["fim"]
                trechos = _trechos(v["id"], fs[i:j + 1], a, b)
                liquida = sum(y - x for t in trechos
                              for x, y in pausas.intervalos(t["inicio"], t["fim"], palavras, db, pmax, vad=vad))
                if longo and liquida < minimo_longo + 1:
                    continue
                if not longo and not (14 <= liquida <= 62):
                    continue
                av = _avaliar(v, fs[i:j + 1], db, nivel, ritmo_base)
                if longo:
                    av["pontos"] *= 1.0       # o longo já paga o preço da diluição na intensidade
                av.update(video=v["id"], longo=longo, liquida=round(liquida, 1), trechos=trechos, dur_video=v.get("duracao") or 0)
                cands.append(av)
    escolhidos = []

    def livre(c):
        mesmo = [e for e in escolhidos if e["video"] == c["video"]]
        teto = 1 if (c["dur_video"] or 0) < 300 else 2        # vídeo curto da GoPro = 1 assunto: 1 corte
        if len(mesmo) >= teto:
            return False
        return all(c["b"] + 20 <= e["a"] or c["a"] >= e["b"] + 20 for e in mesmo)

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

    todos = sorted(c["pontos"] for c in cands) or [0]
    base, topo = todos[len(todos) // 2], todos[-1]
    cortes, usados = [], set()
    for c in escolhidos:
        forca = int(np.clip(55 + 40 * (c["pontos"] - base) / max(topo - base, 1e-6), 30, 99))
        tx = textos.gerar(c)
        opcoes = [tx["gancho"]] + tx["alternativos"] + tx.get("extras", [])
        livres = [o for o in opcoes if o.lower() not in usados] or opcoes     # dois cortes nunca com o mesmo gancho
        tx["gancho"], tx["alternativos"] = livres[0], [o for o in livres[1:3]]
        usados.add(tx["gancho"].lower())
        cortes.append({
            "titulo_gancho": tx["gancho"], "ganchos_alternativos": tx["alternativos"],
            "descricao": tx["descricao"], "hashtags": tx["hashtags"],
            "motivo": "Escolhido no modo sem IA: " + ", ".join(c["etiquetas"]).lower(),
            "nota_gancho": c["notas"][0], "nota_arco": c["notas"][1], "nota_emocao": c["notas"][2],
            "nota_autonomia": c["notas"][3], "longo": c["longo"], "etiquetas": c["etiquetas"],
            "emojis": textos.emojis(c), "trechos": c["trechos"], "forca": forca,
            "_pontos": round(c["pontos"], 1), "_liquida": c["liquida"],
        })
    return cortes


def escolher_edicao(videos: list, cfg: dict) -> dict:
    """Roteiro da edição completa sem IA: o da v1, com nomes de capítulo do gerador de textos."""
    from .heuristica_v1 import escolher_edicao as _v1
    ed = _v1(videos, cfg)
    por_video = {v["id"]: v for v in videos}
    nomes, ultimo, n = {}, None, 0
    for c in ed["cenas"]:
        if c["capitulo"] != ultimo:
            ultimo, n = c["capitulo"], n + 1
            v = por_video.get(c["video"])
            texto = " ".join(s["texto"] for s in (v or {}).get("transcricao", {}).get("segmentos", [])
                             if c["inicio"] - 1 <= s["ini"] < c["fim"] + 30)
            try:
                novo = textos.capitulo(texto)
            except Exception:
                novo = ""
            nomes[ultimo] = novo or ultimo
    usados = {}
    for c in ed["cenas"]:
        nome = nomes.get(c["capitulo"], c["capitulo"])
        usados.setdefault(nome, c["capitulo"])
        if usados[nome] != c["capitulo"]:      # dois capítulos com o mesmo nome: mantém o original
            nome = c["capitulo"]
        c["capitulo"] = nome
    return ed
