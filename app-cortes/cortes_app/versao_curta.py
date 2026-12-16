"""Destino e limite de duração (1.6.1, item D1 do plano; pedido de 15/12).

O Instagram não recomenda para quem não segue Reels de mais de 3 minutos, e o YouTube Shorts também para em 3 min. No
Estúdio a Edição completa ganha o "Destino":
- "youtube": vídeo longo, sem limite (o de sempre);
- "curto": Reels, TikTok e Shorts, até 2min59 (179 s);
- "os_dois": a versão longa (…_youtube.mp4) e a curta (…_reels.mp4) no mesmo lote.

A versão curta tira pedaços INTEIROS (frases ou cenas), começando pelo mais fraco, até caber em 179 s (alvo ~170-178 s).
Nunca acelera a fala nem enche linguiça. Fraco = bordão repetido e enchimento ("tome-lhe", "vamo que vamo" em
sequência, "é isso mesmo", "rapaziada" sozinho), silêncio longo, cena parada/escura sem fala, conversa sem número nem
emoção, e o que vem depois do resultado antes da despedida. Protegido: a abertura (~10 s), frase com valor (R$, km,
horas, meta), o resultado e a despedida, ponte de "Parte"/promessa, e o momento forte na câmera (risada, reação).
A referência é o encurtamento feito à mão do vlog do dia 14 (4:02 -> 2:52).

Vídeo e narração são cortados JUNTOS: na narração ("já montado", "bruto", "misto") saem pedaços da linha do tempo final
(recortar_plano), na Edição completa saem trechos. Legenda, bipe, placas e música seguem a linha do tempo nova (o render
é o mesmo; a música é colocada de novo do começo ao fim, nunca picada). O render da narração continua pedaço por pedaço
(memória baixa: nada de vários trims da mesma entrada num filtro só).

Estado no item da edição (`plano.edicao`): `destino` e `versao_curta = {limite, total_longo, total_curto, removidos:
[{id, ini, fim, texto, motivo, devolvido}], aviso}`. Os tempos são do vídeo final da versão longa.
"""
from __future__ import annotations

import re
import unicodedata

LIMITE = 179.0          # 2min59
ALVO_MIN = 170.0
ABERTURA = 10.0         # a abertura (gancho) nunca sai
DESTINOS = ("youtube", "curto", "os_dois")
NOMES = {"youtube": "YouTube (vídeo longo)", "curto": "Reels, TikTok e Shorts (até 2:59)",
         "os_dois": "Os dois (longo e curto)"}

_ENCHIMENTO = re.compile(
    r"\b(tome|toma|tomem|lhe|vamo|vamos|bora|que|e|isso|mesmo|rapaziada|moleque|mano|ne|beleza|ue|o|ah|la|ai|olha|"
    r"pa|ta|tipo|entao|agora|de|novo|mais|uma|vez|um|aqui|ali|hein|ei|eita|opa|so|gente|cara|ja|foi)\b")
_BORDAO = re.compile(r"(tome?\s*-?\s*lhe|tome de novo|toma de novo|vamo que vamo|bora que bora|e isso mesmo|"
                     r"e isso ai|rapaziada|vamo na sequencia|tome mais|toma toma)")
_VALOR = re.compile(r"(r\$|\d|\breais\b|\bconto\b|\bmil\b|\bkm\b|\bquilometr|\bhoras?\b|\bmeta\b|\bfaturei|"
                    r"\bfaturamento\b|\bfizemos\b|\bfiz\b|\bganhei\b|\blucro\b|\bviagens\b|\bcorridas\b)")
_EMOCAO = re.compile(r"(kkk|haha|que delicia|caramba|nossa|meu deus|absurdo|socorro|caraca|putz|sujou|chover)")
_PONTE = re.compile(r"(\bparte\b|no proximo|amanha tem|continua|fica ate o fim|ja ja)")
_DESPEDIDA = re.compile(r"(amanha tem mais|ate amanha|bora dormir|valeu|tchau|fui|e isso pessoal)")


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9$ ]+", " ", t.replace("r$", "r$ ")).strip()


def fraqueza(texto: str, vistos: set, depois_do_resultado: bool, imagem_ruim: float = 0.0,
             silencio: bool = False) -> tuple:
    """(nota de fraqueza 0-10, motivo legível, protegido). Quanto maior, mais cedo sai."""
    n = _norm(texto)
    pal = n.split()
    if silencio:
        return 9.0, "silêncio longo", False
    if not pal:
        return 6.0 + 2 * imagem_ruim, "cena sem fala", False
    if _VALOR.search(n):
        return 0.0, "tem valor (R$, km, horas, meta)", True
    if _PONTE.search(n) or _DESPEDIDA.search(n):
        return 0.0, "ponte/despedida", True
    enche = sum(1 for w in pal if _ENCHIMENTO.fullmatch(w)) / len(pal)
    bordoes = len(_BORDAO.findall(n))
    gramas = {" ".join(pal[i:i + 3]) for i in range(max(len(pal) - 2, 1))}
    repetido = len(gramas & vistos) / max(len(gramas), 1)
    nota = 4.0 * enche + 1.8 * min(bordoes, 3) + 3.0 * repetido + 2.0 * imagem_ruim
    motivo = []
    if bordoes:
        motivo.append("bordão repetido")
    if enche >= 0.5:
        motivo.append("enchimento")
    if repetido >= 0.3:
        motivo.append("repete o que já foi dito")
    if _EMOCAO.search(n):
        nota -= 2.0
    if depois_do_resultado:
        nota += 2.5
        motivo.append("depois do resultado")
    if imagem_ruim >= 0.5:
        motivo.append("imagem parada/escura")
    if len(pal) <= 3 and not _EMOCAO.search(n):
        nota += 1.0
    if not motivo:
        motivo.append("conversa sem número nem emoção")
    return round(nota, 3), ", ".join(motivo), False


def escolher(pedacos: list, total: float, limite: float = LIMITE, alvo_min: float = ALVO_MIN) -> list:
    """Quais pedaços tirar. pedacos: [{id, ini, fim, texto, silencio?, imagem_ruim?, forte?}] em ordem, no tempo do
    vídeo final (frases ou cenas). Devolve a lista dos que saem (com `motivo`), sempre a mesma para a mesma entrada.
    Nunca tira a abertura, a última frase nem os protegidos; para quando o total fica <= limite (tenta ficar no
    alvo: entre alvo_min e limite)."""
    if total <= limite:
        return []
    ordem = sorted(pedacos, key=lambda p: (float(p["ini"]), str(p["id"])))
    ultimo_valor = max((float(p["ini"]) for p in ordem if _VALOR.search(_norm(p.get("texto", "")))), default=-1.0)
    falados = [p for p in ordem if _norm(p.get("texto", "")) and not p.get("silencio")]
    ultima_fala = falados[-1]["id"] if falados else None
    vistos: set = set()
    cands = []
    for p in ordem:
        n = _norm(p.get("texto", ""))
        pal = n.split()
        dur = float(p["fim"]) - float(p["ini"])
        nota, motivo, prot = fraqueza(p.get("texto", ""), vistos,
                                      depois_do_resultado=ultimo_valor >= 0 and float(p["ini"]) > ultimo_valor,
                                      imagem_ruim=float(p.get("imagem_ruim") or 0.0), silencio=bool(p.get("silencio")))
        vistos |= {" ".join(pal[i:i + 3]) for i in range(max(len(pal) - 2, 1))}
        if float(p["ini"]) < ABERTURA or p["id"] == ultima_fala or p.get("forte") or prot or dur <= 0.05:
            continue
        cands.append((nota, p, motivo))
    # mais fraco primeiro; empate: o que vem depois (o começo segura quem assiste), depois o id
    cands.sort(key=lambda c: (-c[0], -float(c[1]["ini"]), str(c[1]["id"])))
    fora, atual = [], float(total)
    for nota, p, motivo in cands:
        if atual <= limite:
            break
        dur = float(p["fim"]) - float(p["ini"])
        if atual - dur < alvo_min:
            # passaria muito do alvo: só se não houver outro que caiba no alvo
            melhor = next((c for c in cands if c[1] not in [x[1] for x in fora] and c[1] is not p
                           and alvo_min <= atual - (float(c[1]["fim"]) - float(c[1]["ini"])) <= limite), None)
            if melhor is not None:
                continue
        fora.append((nota, p, motivo))
        atual -= dur
    if atual > limite:          # o alvo não fechou: completa com os que tinham sido pulados (os mais fracos)
        for nota, p, motivo in cands:
            if atual <= limite:
                break
            if any(p is x[1] for x in fora):
                continue
            fora.append((nota, p, motivo))
            atual -= float(p["fim"]) - float(p["ini"])
    return [dict(p, motivo=motivo, nota=nota) for nota, p, motivo in sorted(fora, key=lambda x: float(x[1]["ini"]))]


def total_curto(total: float, removidos: list) -> float:
    return round(float(total) - sum(float(r["fim"]) - float(r["ini"]) for r in removidos if not r.get("devolvido")),
                 2)


def montar_estado(pedacos: list, total: float, anterior: dict | None = None) -> dict:
    """versao_curta do item: a escolha automática; o que a pessoa já devolveu continua devolvido."""
    devolvidos = {str(r["id"]) for r in (anterior or {}).get("removidos") or [] if r.get("devolvido")}
    fora = escolher(pedacos, total)
    removidos = [{"id": str(p["id"]), "ini": round(float(p["ini"]), 2), "fim": round(float(p["fim"]), 2),
                  "texto": str(p.get("texto") or "")[:160], "motivo": p["motivo"], "devolvido": str(p["id"]) in devolvidos}
                 for p in fora]
    est = {"limite": LIMITE, "total_longo": round(float(total), 2), "removidos": removidos}
    est["total_curto"] = total_curto(total, removidos)
    est["aviso"] = aviso(est)
    est["pedacos"] = [{"id": str(p["id"]), "ini": round(float(p["ini"]), 2), "fim": round(float(p["fim"]), 2),
                       "texto": str(p.get("texto") or "")[:160]} for p in pedacos]
    return est


def aviso(est: dict) -> str | None:
    t = float(est.get("total_curto") or 0)
    if t > LIMITE:
        return (f"Com o que você devolveu, a versão curta tem {_mmss(t)}: passa de 2:59 e o Instagram não recomenda "
                "para quem não segue. Tire outro pedaço.")
    return None


def _mmss(t: float) -> str:
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


def mudar(est: dict, devolver: str | None = None, tirar: str | None = None) -> dict:
    """Devolver/tirar de novo um pedaço da lista (a lista só tem o que o app tirou ou o que a pessoa tirou à mão)."""
    est = dict(est)
    rem = [dict(r) for r in est.get("removidos") or []]
    if devolver is not None:
        for r in rem:
            if r["id"] == str(devolver):
                r["devolvido"] = True
    if tirar is not None:
        achou = False
        for r in rem:
            if r["id"] == str(tirar):
                r["devolvido"] = False
                achou = True
        if not achou:
            p = next((p for p in est.get("pedacos") or [] if p["id"] == str(tirar)), None)
            if p is None:
                raise ValueError("Pedaço não encontrado.")
            if float(p["ini"]) < ABERTURA:
                raise ValueError("A abertura (os primeiros segundos) não pode sair.")
            rem.append(dict(p, motivo="tirado por você", devolvido=False))
            rem.sort(key=lambda r: r["ini"])
    est["removidos"] = rem
    est["total_curto"] = total_curto(est["total_longo"], rem)
    est["aviso"] = aviso(est)
    if est["aviso"]:          # sugere o próximo mais fraco que resolveria
        ja = {r["id"] for r in rem if not r.get("devolvido")}
        sobra = [p for p in est.get("pedacos") or [] if p["id"] not in ja and float(p["ini"]) >= ABERTURA
                 and est["total_curto"] - (float(p["fim"]) - float(p["ini"])) <= LIMITE]
        if sobra:
            nota = {p["id"]: fraqueza(p.get("texto", ""), set(), False)[0] for p in sobra}
            s = max(sobra, key=lambda p: (nota[p["id"]], -float(p["ini"])))
            if not fraqueza(s.get("texto", ""), set(), False)[2]:
                est["sugestao"] = {"id": s["id"], "texto": s["texto"], "ini": s["ini"], "fim": s["fim"]}
    else:
        est.pop("sugestao", None)
    return est


def spans_ativos(est: dict | None) -> list:
    """[(ini, fim)] do que sai na versão curta (o devolvido fica), em ordem e juntos quando encostam."""
    out = []
    for r in sorted((r for r in (est or {}).get("removidos") or [] if not r.get("devolvido")),
                    key=lambda r: float(r["ini"])):
        a, b = float(r["ini"]), float(r["fim"])
        if out and a <= out[-1][1] + 1e-6:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


# ---------------------------------------------------------------- narração: cortar a linha do tempo final
def _sem(a: float, b: float, spans: list) -> list:
    """Partes de [a, b] fora dos spans."""
    partes, cur = [], a
    for x, y in spans:
        if y <= cur or x >= b:
            continue
        if x > cur:
            partes.append((cur, x))
        cur = max(cur, y)
    if cur < b:
        partes.append((cur, b))
    return [(x, y) for x, y in partes if y - x > 0.02]


def _antes(t: float, spans: list) -> float:
    """Quanto da linha do tempo saiu antes do instante t."""
    return sum(max(0.0, min(y, t) - x) for x, y in spans if x < t)


def recortar_plano(p: dict, spans: list) -> dict:
    """Plano da narração (segmentos/pecas no tempo final) sem os pedaços `spans` (tempo final da versão longa).
    Imagem e narração saem juntas: a sincronia continua. Devolve um plano novo (o original não muda)."""
    if not spans:
        return p
    segs, pecas = [], []
    for s in p["segmentos"]:
        for x, y in _sem(s["o_ini"], s["o_fim"], spans):
            f = s["fator"]
            v0 = s["v_ini"] + (x - s["o_ini"]) / f
            v1 = s["v_ini"] + (y - s["o_ini"]) / f
            o0 = x - _antes(x, spans)
            segs.append({**s, "v_ini": round(v0, 3), "v_fim": round(v1, 3), "o_ini": round(o0, 3),
                         "o_fim": round(o0 + (y - x), 3)})
    for pc in p["pecas"]:
        d = pc["n_fim"] - pc["n_ini"]
        for x, y in _sem(pc["o_ini"], pc["o_ini"] + d, spans):
            n0 = pc["n_ini"] + (x - pc["o_ini"])
            pecas.append({"n_ini": round(n0, 3), "n_fim": round(n0 + (y - x), 3),
                          "o_ini": round(x - _antes(x, spans), 3)})
    fala = [[round(x - _antes(x, spans), 3), round(y - _antes(x, spans), 3)]
            for a, b in p.get("fala_camera") or [] for x, y in _sem(a, b, spans)]
    novo = dict(p, segmentos=segs, pecas=pecas, fala_camera=fala,
                duracao=round(p["duracao"] - sum(y - x for x, y in spans if x < p["duracao"]), 3))
    novo["cortes_curta"] = list(spans)
    return novo


def pedacos_da_narracao(p: dict, narr: dict, est: dict, ctx: dict | None = None) -> list:
    """Frases da narração no tempo final (cada uma até o começo da próxima) + silêncios longos sem narração."""
    from . import narracao
    pal_n = narr.get("palavras") or []
    frs = narracao.frases(pal_n)
    marcos = []
    for k, fr in enumerate(frs):
        o = narracao._n_para_saida(fr["ini"], p["pecas"])
        if o is not None:
            marcos.append((o, fr["texto"], k))
    marcos.sort()
    out = []
    total = float(p["duracao"])
    bons = (ctx or {}).get("bons")
    for i, (o, texto, k) in enumerate(marcos):
        fim = marcos[i + 1][0] if i + 1 < len(marcos) else total
        ini = 0.0 if i == 0 else o
        fala_fim = None
        fr = frs[k]
        of = narracao._n_para_saida(fr["fim"], p["pecas"])
        if of is not None:
            fala_fim = of
        # o silêncio depois da frase (mais de 1,5 s até a próxima) vira um pedaço à parte (sai primeiro)
        if fala_fim is not None and fim - fala_fim > 1.5 and i + 1 < len(marcos):
            out.append({"id": f"F{k}", "ini": ini, "fim": fala_fim + 0.4, "texto": texto})
            out.append({"id": f"S{k}", "ini": fala_fim + 0.4, "fim": fim - 0.2, "texto": "", "silencio": True})
        else:
            out.append({"id": f"F{k}", "ini": ini, "fim": fim, "texto": texto})
    out = _juntar_curtos(out)
    fala_cam = p.get("fala_camera") or []
    for x in out:
        if bons is not None:
            ruim = _imagem_ruim(x, p, bons)
            if ruim:
                x["imagem_ruim"] = ruim
        if any(a < x["fim"] and b > x["ini"] for a, b in fala_cam):    # fala na câmera (Misto): fica
            x["forte"] = True
    return [x for x in out if x["fim"] - x["ini"] > 0.1]


def _juntar_curtos(ped: list, minimo: float = 2.5) -> list:
    """Frase curtinha ("pá,", "toma,") vai junto com a anterior: o corte sai em blocos de frase, não picado."""
    out = []
    for x in ped:
        curto = not x.get("silencio") and x["fim"] - x["ini"] < minimo
        if out and curto and not out[-1].get("silencio") and abs(out[-1]["fim"] - x["ini"]) < 0.05:
            out[-1] = dict(out[-1], fim=x["fim"], texto=(out[-1]["texto"] + " " + x["texto"]).strip())
        else:
            out.append(dict(x))
    return out


def _imagem_ruim(x: dict, p: dict, bons: list) -> float:
    """Fração do pedaço com imagem parada/escura (pelas cenas do vídeo)."""
    tot, ruim = 0.0, 0.0
    for s in p["segmentos"]:
        a, b = max(x["ini"], s["o_ini"]), min(x["fim"], s["o_fim"])
        if b <= a:
            continue
        v0 = s["v_ini"] + (a - s["o_ini"]) / s["fator"]
        v1 = s["v_ini"] + (b - s["o_ini"]) / s["fator"]
        bom = sum(max(0.0, min(v1, y) - max(v0, z)) for z, y in bons)
        tot += v1 - v0
        ruim += max(0.0, (v1 - v0) - bom)
    return round(ruim / tot, 2) if tot > 0 else 0.0


# ---------------------------------------------------------------- edição completa: tirar cenas inteiras
def pedacos_da_edicao(item: dict, trs: dict) -> tuple:
    """(pedaços, total estimado): cada trecho da edição vira um pedaço no tempo estimado do vídeo final (já sem as
    pausas, na mesma proporção do roteiro)."""
    trechos = item.get("trechos") or []
    bruto = sum(float(t["fim"]) - float(t["inicio"]) for t in trechos) or 1.0
    total = float(item.get("duracao_estimada") or bruto)
    fator = total / bruto
    out, o = [], 0.0
    for k, t in enumerate(trechos):
        d = (float(t["fim"]) - float(t["inicio"])) * fator
        pal = [str(w[2]) for w in (trs.get(t.get("video")) or {}).get("palavras") or []
               if float(t["inicio"]) <= float(w[0]) < float(t["fim"])]
        out.append({"id": f"T{k}", "ini": round(o, 2), "fim": round(o + d, 2), "texto": " ".join(pal),
                    **({"imagem_ruim": 0.5} if t.get("sem_fala") else {})})
        o += d
    return out, round(total, 2)


def item_curto(item: dict, est: dict) -> dict:
    """Cópia do item da edição sem os trechos tirados (para o render normal)."""
    fora = {int(r["id"][1:]) for r in est.get("removidos") or [] if not r.get("devolvido") and r["id"].startswith("T")}
    novo = dict(item)
    novo["trechos"] = [t for k, t in enumerate(item.get("trechos") or []) if k not in fora]
    novo["_render_curto"] = True        # 1.6.2: a troca de legenda "só na longa" não vale aqui
    return novo


def para_vertical(item: dict) -> dict:
    """1.6.1: a versão curta (Reels, TikTok e Shorts) de uma edição 16:9 sai em pé (1080x1920) com o enquadramento
    "Automático" dos cortes (segue o rosto) e a legenda montada para 9:16. A versão longa não muda."""
    if item.get("formato") != "horizontal":
        return item
    return dict(item, formato="vertical", modo="auto")


# ---------------------------------------------------------------- o item da edição (lote)
def calcular(lote: str, item: dict, cfg: dict) -> dict:
    """Calcula (ou refaz) a versao_curta do item da edição, só com o que já está em cache (nada é ouvido de novo).
    Devolve o item (o mesmo dict, alterado)."""
    from . import narracao, pipeline, transcrever
    if item.get("destino") not in ("curto", "os_dois"):
        item.pop("versao_curta", None)
        return item
    anterior = item.get("versao_curta")
    if narracao.ativa(lote):
        est = narracao.ler_estado(lote)
        narr = narracao.narracao_em_cache(est["arquivo"], cfg)
        if narr is None:
            return item
        ctx = narracao._contexto(lote, cfg)
        narracao.atualizar_ancoras_auto(est, ctx, narr)
        p = narracao.planejar(est, ctx, narr)
        ped, total = pedacos_da_narracao(p, narr, est, ctx), float(p["duracao"])
    else:
        dados = pipeline.ler(lote, "lote.json") or {}
        trs = {}
        for v in dados.get("videos") or []:
            try:
                trs[v["id"]] = transcrever.em_cache(v["caminho"], cfg) or {}
            except Exception:  # noqa: BLE001
                trs[v["id"]] = {}
        ped, total = pedacos_da_edicao(item, trs)
    item["versao_curta"] = montar_estado(ped, total, anterior)
    return item


def destino_sugerido(tipo: str | None, duracao_s: float | None) -> str:
    """Narração "já montado" com vídeo de até 6 min: sugere a versão curta; o resto, YouTube (longo)."""
    if tipo == "montado" and duracao_s and duracao_s <= 360:
        return "curto"
    return "youtube"
