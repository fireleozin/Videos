"""O relógio do Destaq Cut: origem (video, s) -> montado -> final. Python puro (vai rodar também no celular).

É a ÚNICA conta de tempo do projeto: a tela imita (web/src/lib/destaq/edl.ts, conferida pelos mesmos casos em
tests/dados/destaq/tempo.json) e o render usa esta aqui (renderizar._trechos_manter e editor_render.pos_processar).

A conta é toda em QUADROS inteiros; segundo só na entrada e na saída:
- quadro(v) = round(v * fps), com meio para o par (o round do Python; no JavaScript, Math.round não serve);
- dentro de um trecho, o quadro é contado a partir do começo dele: quadro(s - inicio);
- sobra com menos de MINIMO_S (2 quadros a 30, 4 a 60) entre dois cortes sai junto com eles;
- passada com velocidade v e n quadros vira max(1, round(n / v)) quadros.

Ordem: trechos -> tira riscos e pausas cortadas -> põe os quadros parados -> (montado) -> velocidade escolhida ->
pausa acelerada no que sobrou -> replay -> (final).
"""
from __future__ import annotations

import math

MINIMO_S = 0.06              # sobra menor que isso não fica
PAUSA_DEPOIS = 0.15          # s de silêncio que ficam depois da fala...
PAUSA_ANTES = 0.20           # ...e antes da próxima
PAUSA_MINIMA = 0.7           # s: silêncio menor que isso não é pausa (padrão de "minimo_s")
PAUSA_ACELERAR_MIN = 0.3     # s: o miolo da pausa precisa ter isso para valer a pena acelerar
VEL_FAIXA = (0.25, 16.0)     # velocidade escolhida
VEL_PAUSA = (1.25, 16.0)     # velocidade das pausas
VEL_REPLAY = (0.5, 1.0)
VEL_COM_SOM = 4.0            # acima disso, sem som
PARADO_FAIXA = (0.3, 10.0)   # s de quadro parado que acrescenta tempo
REPLAY_FAIXA = (0.3, 6.0)
REPLAY_VEZES = 4             # no máximo
VEL_DUR_MIN = 0.1            # s de vídeo montado para uma velocidade valer
RAMPA_PASSO_S = 0.2          # rampa: 3 degraus de até 0,2 s na entrada e 3 na saída
RAMPA_MIN_S = 0.1
JEITOS = ("manter", "acelerar", "cortar")


def _f(v, padrao=None):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return padrao
    return x if math.isfinite(x) else padrao


def _seg(n: int, fps: int) -> float:
    return round(n / fps, 6)


def quadro(v: float, fps: int) -> int:
    """Segundos -> quadros, meio para o par."""
    return round(v * fps)


def quadros_minimos(fps: int) -> int:
    return max(2, math.ceil(MINIMO_S * fps - 1e-9))


def fim_real(w) -> float:
    """Fim plausível da palavra: o Whisper às vezes a estica por cima do silêncio (mesma regra de pausas._fim_real)."""
    return min(w[1], w[0] + max(0.5, 0.09 * len(str(w[2]))))


def _ligados(lista, video=None) -> list:
    """[(ini, fim, item)] ligados e válidos, em ordem."""
    out = []
    for x in lista if isinstance(lista, list) else []:
        if not isinstance(x, dict) or x.get("ligado") is False or (video is not None and x.get("video") != video):
            continue
        a, b = _f(x.get("inicio")), _f(x.get("fim"))
        if a is not None and b is not None and b > a:
            out.append((a, b, x))
    return sorted(out, key=lambda t: (t[0], t[1]))


def _itens(corte: dict) -> list:
    v = corte.get("edicoes") if corte.get("edicoes") is not None else corte.get("itens")
    return [e for e in v if isinstance(e, dict) and e.get("ligado") is not False] if isinstance(v, list) else []


def _regra_pausas(corte: dict) -> dict:
    r = corte.get("pausas_regra") if corte.get("pausas_regra") is not None else corte.get("pausas")
    r = r if isinstance(r, dict) else {}
    jeito = r.get("jeito") if r.get("jeito") in JEITOS else "manter"
    return {"jeito": jeito, "velocidade": min(max(_f(r.get("velocidade"), 3.0), VEL_PAUSA[0]), VEL_PAUSA[1]),
            "minimo_s": max(_f(r.get("minimo_s"), PAUSA_MINIMA), 0.4),
            "excecoes": [e for e in r.get("excecoes") or [] if isinstance(e, dict) and e.get("jeito") in JEITOS]}


# ------------------------------------------------------------------ riscos e pausas (na origem)
def faixa_do_risco(r: dict) -> tuple:
    """Pedaço que sai de verdade: a emenda no ponto mais quieto (gravada por pausas.gravar_emendas) ou, sem ela, as
    bordas da palavra."""
    a, b = float(r["inicio"]), float(r["fim"])
    e = r.get("emenda")
    if isinstance(e, (list, tuple)) and len(e) == 2:
        x, y = _f(e[0]), _f(e[1])
        if x is not None and y is not None and x < y and abs(x - a) <= 0.4 and abs(y - b) <= 0.4:
            return x, y
    return a, b


def achar_pausas(palavras: list, dur: float, minimo_s: float = PAUSA_MINIMA) -> list:
    """Miolo das pausas do vídeo [(ini, fim)], já com a folga perto das falas. Só pelas palavras. Vídeo com menos de 3
    palavras é cena sem fala (estrada): não tem pausa."""
    ws = sorted((w for w in palavras or [] if _f(w[0]) is not None and _f(w[1]) is not None), key=lambda w: w[0])
    if len(ws) < 3:
        return []
    out, fim_fala = [], None
    for w in ws + [None]:
        ini = float(w[0]) if w else float(dur)
        a = 0.0 if fim_fala is None else fim_fala
        if ini - a >= minimo_s:
            x = a if fim_fala is None else a + PAUSA_DEPOIS
            y = ini - PAUSA_ANTES if w else ini
            if y > x:
                out.append((round(x, 3), round(y, 3)))
        if w:
            fim_fala = max(fim_fala or 0.0, float(fim_real(w)))
    return out


def jeito_da_pausa(regra: dict, video: str, x: float, y: float) -> str:
    """A exceção (a última que cobre metade ou mais da menor das duas faixas) ganha da regra do projeto."""
    jeito = regra["jeito"]
    for e in regra["excecoes"]:
        a, b = _f(e.get("inicio")), _f(e.get("fim"))
        if e.get("video") != video or a is None or b is None or b <= a:
            continue
        if min(b, y) - max(a, x) >= 0.5 * min(b - a, y - x):
            jeito = e["jeito"]
    return jeito


def _pausas_por_jeito(corte: dict, falas: dict, infos: dict) -> dict:
    regra = _regra_pausas(corte)
    out = {"cortar": {}, "acelerar": {}, "velocidade": regra["velocidade"]}
    if regra["jeito"] == "manter" and not regra["excecoes"]:
        return out
    for v in {t.get("video") for t in corte.get("trechos") or [] if isinstance(t, dict)}:
        info = infos.get(v) or {}
        dur = _f(info.get("dur"), 0.0)
        dur = min(dur, max(_f(info.get("ouvido"), dur), 0.0))      # ainda ouvindo: o que falta ouvir não é silêncio
        for x, y in achar_pausas((falas or {}).get(v) or [], dur, regra["minimo_s"]):
            j = jeito_da_pausa(regra, v, x, y)
            if j != "manter":
                out[j].setdefault(v, []).append((x, y))
    return out


# ------------------------------------------------------------------ montagem (em quadros)
def _subtrair(rel: list, s0: int, s1: int, minimo: int) -> list:
    out = []
    for x, y in rel:
        if s1 <= x or s0 >= y or s1 <= s0:
            out.append((x, y))
            continue
        out += [(a, b) for a, b in ((x, min(y, s0)), (max(x, s1), y)) if b - a >= minimo]
    return out


def _montar(corte: dict, falas: dict, infos: dict, fps: int) -> tuple:
    """(trechos, pausas): trechos = [{k, id, video, a, b, partes}] com partes ("video", q0, q1) e ("parado", q, n), em
    quadros contados do começo do trecho."""
    minimo = quadros_minimos(fps)
    pausas = _pausas_por_jeito(corte, falas, infos)
    trechos, cortados = [], {}
    for k, t in enumerate(corte.get("trechos") or []):
        if not isinstance(t, dict) or t.get("video") not in infos:
            continue
        ini, fim = _f(t.get("inicio")), _f(t.get("fim"))
        dur = _f((infos[t["video"]] or {}).get("dur"), 0.0)
        if ini is None or fim is None:
            continue
        a = max(0.0, ini)
        b = min(fim, dur) if dur else fim
        n = quadro(b - a, fps)
        if b <= a or n < minimo:
            continue
        rel = [(0, n)]
        if t["video"] not in cortados:                 # os mesmos em todo trecho do vídeo
            cortados[t["video"]] = [faixa_do_risco(r) for _, _, r in _ligados(corte.get("riscos"), t["video"])] \
                + pausas["cortar"].get(t["video"], [])
        for x, y in cortados[t["video"]]:
            if y > a and x < b:
                rel = _subtrair(rel, quadro(max(x - a, 0.0), fps), quadro(min(y - a, b - a), fps), minimo)
        if rel:
            trechos.append({"k": k, "id": str(t.get("id") or f"t{k + 1}"), "video": t["video"], "a": a, "b": b,
                            "partes": [("video", x, y) for x, y in rel]})
    for e in _itens(corte):
        _parar(trechos, e, fps, minimo)
    return trechos, pausas


def _parar(trechos: list, e: dict, fps: int, minimo: int) -> None:
    """Põe o quadro parado do item (congelar com "acrescenta" ou "to be continued") dentro do trecho dele."""
    tipo = e.get("tipo")
    if not (tipo == "congelar" and e.get("acrescenta") is True or tipo == "continua" and e.get("acrescenta") is not False):
        return
    s, fim = _f(e.get("inicio")), _f(e.get("fim"))
    if s is None:
        return
    d = (fim - s) if fim is not None and fim > s else (3.0 if tipo == "continua" else 1.0)
    n = quadro(min(max(d, PARADO_FAIXA[0]), PARADO_FAIXA[1]), fps)
    meus = [t for t in trechos if t["video"] == e.get("video") and e.get("trecho") in (None, t["id"])]
    for no_fim in (False, True):          # primeiro quem contém o instante; senão, quem termina nele
        for t in meus:
            f = quadro(s - t["a"], fps)
            for j, (que, x, y) in enumerate(t["partes"]):
                if que != "video" or not (f == y if no_fim else x <= f < y):
                    continue
                if no_fim and any(p[0] == "video" for p in t["partes"][j + 1:]):
                    continue
                f = x if f - x < minimo else y if y - f < minimo else f      # nunca deixa lasca
                novo = [("video", a, b) for a, b in ((x, f), (f, y)) if b > a]
                novo.insert(1 if f > x else 0, ("parado", f, n))
                t["partes"][j:j + 1] = novo
                return


def _linha(trechos: list) -> list:
    """Partes na linha do montado: [(trecho, que, q0, q1, em)]; no parado, q1 = quantos quadros."""
    out, em = [], 0
    for t in trechos:
        for que, x, y in t["partes"]:
            out.append((t, que, x, y, em))
            em += y if que == "parado" else y - x
    return out


# ------------------------------------------------------------------ passadas (em quadros do montado)
def _juntar(faixas: list) -> list:
    out = []
    for x, y in sorted(faixas):
        if out and x <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], y))
        elif y > x:
            out.append((x, y))
    return out


def _faixas_no_montado(linha: list, video: str, ini: float, fim: float, fps: int, trecho=None, todas=False) -> list:
    """Onde o pedaço [ini, fim] da origem aparece no montado, em quadros. Cada instante vale só na PRIMEIRA vez que
    aparece (ou só no trecho pedido); todas=True: em todas as cópias."""
    out, coberto = [], []
    for t, que, x, y, em in linha:
        if que != "video" or t["video"] != video or trecho not in (None, t["id"]):
            continue
        if t["a"] + (y + 1) / fps < ini or t["a"] + (x - 1) / fps > fim:           # longe: nem arredonda
            continue
        q0, q1 = max(x, quadro(ini - t["a"], fps)), min(y, quadro(fim - t["a"], fps))
        if q1 <= q0:
            continue
        novos = [(q0, q1)]
        if not todas:
            for c0, c1 in coberto:
                novos = _subtrair(novos, quadro(c0 - t["a"], fps), quadro(c1 - t["a"], fps), 1)
            coberto.append((t["a"] + q0 / fps, t["a"] + q1 / fps))
        out += [(em + a - x, em + b - x) for a, b in novos]
    return _juntar(out)


def _com_rampa(x: int, y: int, v: float, fps: int) -> list:
    """A velocidade entra e sai em três degraus (média geométrica), se couber."""
    passo = min(quadro(RAMPA_PASSO_S, fps), (y - x) // 9)
    if passo < quadro(RAMPA_MIN_S, fps):
        return [(x, y, v)]
    degraus = [round(v ** (j / 4), 4) for j in (1, 2, 3)]
    out = [(x + j * passo, x + (j + 1) * passo, degraus[j]) for j in range(3)]
    out.append((x + 3 * passo, y - 3 * passo, v))
    return out + [(y - (3 - j) * passo, y - (2 - j) * passo, degraus[2 - j]) for j in range(3)]


def _passadas(corte: dict, linha: list, pausas: dict, total: int, fps: int) -> list:
    """[(de, ate, vel, quadros no final, que)] com que = normal | velocidade | pausa | replay."""
    escolhidas, replays = [], []
    for e in _itens(corte):
        ini, fim = _f(e.get("inicio")), _f(e.get("fim"))
        if e.get("tipo") not in ("velocidade", "replay") or ini is None or fim is None or fim <= ini:
            continue
        fx = _faixas_no_montado(linha, e.get("video"), ini, fim, fps, e.get("trecho"))
        if e["tipo"] == "replay":
            if fx and fx[0][1] - fx[0][0] >= quadro(REPLAY_FAIXA[0], fps):
                x, y = fx[0]
                x = max(x, y - quadro(REPLAY_FAIXA[1], fps))
                vezes = min(max(int(_f(e.get("vezes"), 1)), 1), REPLAY_VEZES)
                replays += [(x, y, min(max(_f(e.get("velocidade"), 0.7), VEL_REPLAY[0]), VEL_REPLAY[1]))] * vezes
            continue
        v = min(max(_f(e.get("velocidade"), 0.5), VEL_FAIXA[0]), VEL_FAIXA[1])
        if abs(v - 1.0) >= 0.02:
            escolhidas += [(x, y, v, e.get("rampa") is True) for x, y in fx]
    faixas, ate = [], 0
    for x, y, v, rampa in sorted(escolhidas):         # uma por cima da outra: a de antes manda
        x = max(x, ate)
        if y - x >= max(quadro(VEL_DUR_MIN, fps), 1):
            faixas += [(a, b, s, "velocidade") for a, b, s in (_com_rampa(x, y, v, fps) if rampa else [(x, y, v)])]
            ate = y
    ocupado = [(x, y) for x, y, _, _ in faixas]
    for video, lista in pausas["acelerar"].items():
        for p0, p1 in lista:
            fx = _faixas_no_montado(linha, video, p0, p1, fps, todas=True)
            for o0, o1 in ocupado:
                fx = _subtrair(fx, o0, o1, 1)
            faixas += [(x, y, pausas["velocidade"], "pausa") for x, y in fx if y - x >= quadro(PAUSA_ACELERAR_MIN, fps)]
    pontos = sorted({0, total} | {p for x, y, _, _ in faixas for p in (x, y)} | {y for _, y, _ in replays})
    out = []
    for x, y in zip(pontos, pontos[1:]):
        v, que = next(((s, q) for a, b, s, q in faixas if a <= x and y <= b), (1.0, "normal"))
        out.append((x, y, v, max(1, round((y - x) / v)), que))
        out += [(a, b, s, max(1, round((b - a) / s)), "replay") for a, b, s in replays if b == y]
    return out


def calcular(corte: dict, falas: dict, infos: dict, fps: int = 30) -> dict:
    """Tudo em quadros, para o render: {"trechos", "linha", "passadas", "total"}."""
    trechos, pausas = _montar(corte, falas or {}, infos or {}, fps)
    linha = _linha(trechos)
    total = sum(y if que == "parado" else y - x for _, que, x, y, _ in linha)
    return {"fps": fps, "trechos": trechos, "linha": linha, "total": total,
            "passadas": _passadas(corte, linha, pausas, total, fps) if total else []}


# ------------------------------------------------------------------ contrato (em segundos)
def montar_tempo(corte: dict, falas: dict, infos: dict, fps: int = 30) -> dict:
    """{"fps","montagem","passadas","total_montado","total_final"} (docs/destaq_cut/CONTRATO.md, seção 3). `corte` é o
    item do plano (edicoes, pausas_regra) ou o próprio projeto (itens, pausas)."""
    c = calcular(corte, falas, infos, fps)
    montagem, passadas, em = [], [], 0
    for t, que, x, y, onde in c["linha"]:
        p = {"trecho": t["id"], "video": t["video"], "ini": round(t["a"] + x / fps, 6),
             "fim": round(t["a"] + (x if que == "parado" else y) / fps, 6), "em": _seg(onde, fps)}
        if que == "parado":
            p["parado"] = _seg(y, fps)
        montagem.append(p)
    for x, y, v, n, _ in c["passadas"]:
        passadas.append({"de": _seg(x, fps), "ate": _seg(y, fps), "vel": v, "em": _seg(em, fps)})
        em += n
    return {"fps": fps, "montagem": montagem, "passadas": passadas, "total_montado": _seg(c["total"], fps),
            "total_final": _seg(em, fps)}


EPS = 1e-6


def para_montado(tempo: dict, video: str, s: float, trecho: str | None = None) -> float | None:
    """Instante da origem -> montado (a primeira vez que aparece, ou no trecho pedido). None = foi cortado."""
    m = tempo["montagem"]
    for k, p in enumerate(m):
        if p.get("parado") or p["video"] != video or trecho not in (None, p["trecho"]):
            continue
        if p["ini"] - EPS <= s < p["fim"] - EPS or (k == len(m) - 1 and abs(s - p["fim"]) <= EPS):
            return round(p["em"] + max(s - p["ini"], 0.0), 6)
    return None


def _passadas_com_fim(tempo: dict) -> list:
    ps = tempo["passadas"]
    fins = [p["em"] for p in ps[1:]] + [tempo["total_final"]]
    return list(zip(ps, fins))


def para_final(tempo: dict, montado: float) -> float:
    """Montado -> final (fora do replay: a repetição não conta). Emenda pertence à passada seguinte."""
    alto, ultimo = 0.0, 0.0
    for p, fim in _passadas_com_fim(tempo):
        if p["de"] < alto - EPS:
            continue                                   # replay: volta no tempo
        alto = p["ate"]
        if montado < p["ate"] - EPS:
            r = max(montado - p["de"], 0.0) / (p["ate"] - p["de"])
            return round(p["em"] + r * (fim - p["em"]), 6)
        ultimo = fim
    return round(ultimo, 6)


def para_origem(tempo: dict, final: float) -> dict | None:
    """Final -> {"video","s","trecho"}. No quadro parado, o instante dele; fora do vídeo, None."""
    if not tempo["passadas"] or not -EPS <= final <= tempo["total_final"] + EPS:
        return None
    m = None
    for p, fim in _passadas_com_fim(tempo):
        if final < fim - EPS or fim >= tempo["total_final"] - EPS:
            r = min(max(final - p["em"], 0.0) / (fim - p["em"]), 1.0)
            m = p["de"] + r * (p["ate"] - p["de"])
            break
    if m is None:
        return None
    for k, p in enumerate(tempo["montagem"]):
        d = p.get("parado") or p["fim"] - p["ini"]
        if m < p["em"] + d - EPS or k == len(tempo["montagem"]) - 1:
            s = p["ini"] if p.get("parado") else p["ini"] + min(max(m - p["em"], 0.0), d)
            return {"video": p["video"], "s": round(s, 6), "trecho": p["trecho"]}
    return None


# ------------------------------------------------------------------ para o render
def trechos_do_render(calc: dict) -> list:
    """Os trechos como o render monta: [{k, a, b, rel, congela, cont}], um a mais depois de cada quadro parado. `rel` =
    [(q0, q1)] em quadros a partir de `a`; `congela` = quadros parados no fim."""
    fps, out = calc["fps"], []
    minimo = quadros_minimos(fps)
    for t in calc["trechos"]:
        grupos, atual = [], []
        for que, x, y in t["partes"]:
            if que == "video":
                atual.append((x, y))
            elif atual:
                grupos.append([atual, y])
                atual = []
            elif grupos:                               # dois parados seguidos
                grupos[-1][1] += y
            else:                                      # parado antes da primeira imagem: ela aparece e já para
                grupos.append([[(x, x + minimo)], y - minimo])
        if atual:
            grupos.append([atual, 0])
        for j, (rel, congela) in enumerate(grupos):
            # sem quadro parado no trecho, `a` e `b` são exatamente os do trecho
            q0 = 0 if j == 0 else rel[0][0]
            b = t["b"] if j == len(grupos) - 1 else t["a"] + rel[-1][1] / fps
            out.append({"k": t["k"], "a": t["a"] + q0 / fps, "b": b, "rel": [(x - q0, y - q0) for x, y in rel],
                        "congela": congela, "cont": j > 0})
    return out


def fatiar(rel: list, limites: list, fps: int) -> list:
    """Divide `rel` (quadros) nas trocas de câmera sem criar lasca nem perder quadro: [(q0, q1, rel da fatia, a partir de
    q0)]. `limites` = quadros das trocas, com as duas pontas."""
    minimo, cortes = quadros_minimos(fps), [limites[0]]
    for c in limites[1:-1]:
        for x, y in rel:
            if x < c < y:
                c = x if c - x < minimo else y if y - c < minimo else c
        if c > cortes[-1] and not any(max(x, cortes[-1]) < min(y, c) and min(y, c) - max(x, cortes[-1]) < minimo
                                      for x, y in rel):
            cortes.append(c)
    cortes.append(limites[-1])
    out = []
    for c0, c1 in zip(cortes, cortes[1:]):
        fatia = [(max(x, c0) - c0, min(y, c1) - c0) for x, y in rel if min(y, c1) > max(x, c0)]
        if fatia:
            out.append((c0, c1, fatia))
    return out


def palavra_no_trecho(w, ints: list, riscos: list) -> tuple | None:
    """(ini, fim) da palavra na legenda, relativos ao começo do trecho montado, ou None se ela saiu. Quem decide é o MEIO
    da palavra: assim a riscada some, a vizinha que perdeu a pontinha na emenda fica, e a palavra partida pela agulha
    aparece uma vez só. `ints` = [(ini, fim)] na origem; `riscos` = [(ini, fim)] das palavras riscadas."""
    a, b = float(w[0]), float(w[1])
    meio = (a + max(float(fim_real(w)), a)) / 2
    if any(x <= meio < y for x, y in riscos) or not any(x <= meio < y for x, y in ints):
        return None
    ini = fim = None
    acc = 0.0
    for x, y in ints:
        p0, p1 = max(a, x), min(max(b, meio + 1e-3), y)
        if p1 > p0:
            ini = acc + p0 - x if ini is None else ini
            fim = acc + p1 - x
        acc += y - x
    return (ini, max(fim, ini + 0.1)) if ini is not None else None


def riscos_do_video(corte: dict, video: str) -> list:
    return [(a, b) for a, b, _ in _ligados(corte.get("riscos"), video)]
