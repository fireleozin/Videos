"""O "quando" do chat: lê o momento que a pessoa disse e acha o tempo de verdade.

Duas metades. `ler(toks, ctx)` transforma as palavras em "quando" (fala, tempo, aqui, começo, de X até Y…), sem tempo
nenhum. `resolver(ancora, ctx)` acha os segundos: sai da fala transcrita, do tempo dito pela pessoa (relógio FINAL,
convertido para a origem com `ctx["tempo"]`) ou da agulha. Ninguém escreve segundos de cabeça. Python puro.

Ocorrência da fala = ordem em que ela aparece no vídeo final; o que foi cortado ou riscado não conta."""
from __future__ import annotations

import math

from .. import busca_fala, numeros
from . import vocabulario as V

PAUSA_FRASE = 0.8
FRASE_MAX = 15.0        # fala sem pausa nenhuma: a "frase" da agulha não passa disso
ISSO_S = 3.0


# ------------------------------------------------------------------ relógios (seção 3 do contrato)
def tempo_simples(proj: dict) -> dict:
    """Relógio montado só com os trechos e os riscos (sem velocidade nem replay), para quando `ctx["tempo"]` falta."""
    montagem, em = [], 0.0
    for t in proj.get("trechos") or []:
        a, fim = float(t["inicio"]), float(t["fim"])
        riscos = sorted((float(r["inicio"]), float(r["fim"])) for r in proj.get("riscos") or []
                        if r.get("video") == t["video"] and r.get("ligado", True))
        partes = []
        for r0, r1 in riscos:
            if r1 <= a or r0 >= fim:
                continue
            if r0 > a:
                partes.append((a, r0))
            a = max(a, r1)
        if a < fim:
            partes.append((a, fim))
        for p0, p1 in partes:
            montagem.append({"trecho": t.get("id"), "video": t["video"], "ini": p0, "fim": p1, "em": round(em, 3)})
            em += p1 - p0
    em = round(em, 3)
    return {"fps": 30, "montagem": montagem, "passadas": [{"de": 0.0, "ate": em, "vel": 1.0, "em": 0.0}],
            "total_montado": em, "total_final": em}


def relogio(ctx: dict) -> dict:
    t = ctx.get("tempo")
    return t if isinstance(t, dict) and t.get("montagem") else tempo_simples(ctx.get("projeto") or {})


def _dura(p: dict) -> float:
    return float(p["parado"]) if p.get("parado") else float(p["fim"]) - float(p["ini"])


def _passadas(tempo: dict) -> list:
    tot = float(tempo.get("total_montado") or 0) or sum(_dura(p) for p in tempo["montagem"])
    return tempo.get("passadas") or [{"de": 0.0, "ate": tot, "vel": 1.0, "em": 0.0}]


def total(ctx: dict) -> float:
    t = relogio(ctx)
    return float(t.get("total_final") or max((p["em"] + (p["ate"] - p["de"]) / (p.get("vel") or 1.0)
                                              for p in _passadas(t)),
                                             default=0.0))


def para_final(ctx: dict, video: str, s: float) -> float | None:
    """Origem -> final. None = esse instante foi cortado."""
    t = relogio(ctx)
    m = next((float(p["em"]) + float(s) - float(p["ini"]) for p in t["montagem"]
              if p["video"] == video and float(p["ini"]) - 1e-6 <= s < float(p["fim"])), None)
    if m is None:
        return None
    for p in _passadas(t):
        if p["de"] - 1e-6 <= m < p["ate"] + 1e-6:
            return round(p["em"] + (m - p["de"]) / (p.get("vel") or 1.0), 3)
    return None


def _montado(tempo: dict, final: float) -> float | None:
    ps = _passadas(tempo)
    for p in ps:
        if p["em"] - 1e-6 <= final < p["em"] + (p["ate"] - p["de"]) / (p.get("vel") or 1.0) - 1e-6:
            return p["de"] + (final - p["em"]) * (p.get("vel") or 1.0)
    return ps[-1]["ate"] if ps and final >= 0 else None


def para_origem(ctx: dict, final: float) -> dict | None:
    """Final -> {"video","s","trecho"}. Além do fim do vídeo = None."""
    t = relogio(ctx)
    if final < 0 or final > total(ctx) + 0.05 or not t["montagem"]:
        return None
    m = _montado(t, final)
    for p in t["montagem"]:
        if float(p["em"]) - 1e-6 <= m < float(p["em"]) + _dura(p) - 1e-6:
            s = float(p["ini"]) if p.get("parado") else min(float(p["fim"]), float(p["ini"]) + m - float(p["em"]))
            return {"video": p["video"], "s": round(max(0.0, s), 3), "trecho": p.get("trecho")}
    u = t["montagem"][-1]
    return {"video": u["video"], "s": round(float(u["fim"]), 3), "trecho": u.get("trecho")}


def faixa(ctx: dict, a: float, b: float) -> list:
    """Pedaço [a, b] do vídeo FINAL -> [{"video","inicio","fim"}] na origem. Buraco que já estava cortado não separa."""
    t = relogio(ctx)
    a, b = max(0.0, a), min(b, total(ctx))
    ma, mb = _montado(t, a), _montado(t, b)
    if ma is None or mb is None or b - a < 0.02:
        return []
    ma, mb = min(ma, mb), max(ma, mb)
    ps = [(p["video"], float(p["ini"]), float(p["fim"]), float(p["em"]), _dura(p)) for p in t["montagem"]
          if not p.get("parado")]
    out = []
    for v, ini, fim, em, d in ps:
        x, y = max(ma, em), min(mb, em + d)
        if y - x < 0.02:
            continue
        x, y = round(ini + x - em, 3), round(ini + y - em, 3)
        u = out[-1] if out else None
        if u and u["video"] == v and u["fim"] <= x + 1e-6 and not any(
                q[0] == v and q[1] < x - 0.02 and q[2] > u["fim"] + 0.02 for q in ps):
            u["fim"] = y
        else:
            out.append({"video": v, "inicio": x, "fim": y})
    return out


# ------------------------------------------------------------------ fala
class _Indice:
    """Fala de um vídeo já dobrada (números juntos), pronta para procurar várias vezes."""

    def __init__(self, palavras: list):
        self.fonte, self.frases = palavras, None
        self.dob, self.ws = busca_fala._tokens_da_fala(palavras)
        self.toks = frozenset(t for t, _a, _b in self.dob)
        self.crus = [(busca_fala._tok(str(w[2]).strip()), k) for k, w in enumerate(self.ws)]
        self.onde_cru: dict = {}
        for k, (t, _k) in enumerate(self.crus):
            self.onde_cru.setdefault(t, []).append(k)
        self.onde: dict = {}
        for k, (t, _a, _b) in enumerate(self.dob):
            self.onde.setdefault(t, []).append(k)

    def achar(self, q: list) -> list:
        n = len(q)
        if not q or n > len(self.dob):
            return []
        if n == 1:
            ks = sorted(k for t, onde in self.onde.items() if busca_fala._bate(t, q[0], True) for k in onde)
        else:
            ks = [k for k in self.onde.get(q[0], []) if k + n <= len(self.dob) and all(
                busca_fala._bate(self.dob[k + j][0], q[j], j == n - 1) for j in range(1, n))]
        return [(self.dob[k][1], self.dob[k + n - 1][2]) for k in ks]

    def achar_cru(self, q: list) -> list:
        """Palavra por palavra, sem juntar número: "milhão mas" dentro de "um milhão mas"."""
        return [(k, k + len(q) - 1) for k in self.onde_cru.get(q[0], []) if k + len(q) <= len(self.crus) and
                all(busca_fala._bate(self.crus[k + j][0], q[j], j == len(q) - 1)
                    for j in range(1, len(q)))] if q else []


_GUARDADO: list = []        # últimos índices montados (a fala de 90 min não é dobrada de novo a cada pedido)


def _indice(palavras: list) -> _Indice:
    for i in list(_GUARDADO):
        if i[0] is palavras and i[1] == len(palavras) and i[2] == (palavras[-1] if palavras else None):
            return i[3]
    novo = _Indice(palavras)
    _GUARDADO.append((palavras, len(palavras), palavras[-1] if palavras else None, novo))
    del _GUARDADO[:-12]
    return novo


def _falas(ctx: dict) -> list:
    """[(video, dados da fala, índice)] na ordem do projeto."""
    out = []
    for v in (ctx.get("projeto") or {}).get("videos") or []:
        f = (ctx.get("falas") or {}).get(v["id"]) or {}
        out.append((v["id"], f, _indice(f.get("palavras") or [])))
    return out


def ouvindo(ctx: dict) -> bool:
    return any((f or {}).get("estado") == "ouvindo" for f in (ctx.get("falas") or {}).values())


def tem_fala(ctx: dict) -> bool:
    return any((f or {}).get("palavras") for f in (ctx.get("falas") or {}).values())


def palavras_ditas(ctx: dict) -> frozenset:
    """Tudo o que foi dito: palavra que está aqui não é erro de digitação de um comando."""
    return frozenset().union(*(i.toks for _v, _f, i in _falas(ctx))) if ctx.get("falas") else frozenset()


def _junta(ws: list) -> str:
    return " ".join(str(w[2]).strip() for w in ws)


def _lugar(ctx: dict, video: str, ws: list, i0: int, i1: int) -> dict:
    ini, fim = round(float(ws[i0][0]), 3), round(float(ws[i1][1]), 3)
    return {"video": video, "inicio": ini, "fim": fim, "final": para_final(ctx, video, ini),
            "antes": _junta(ws[max(0, i0 - 7):i0]), "achado": _junta(ws[i0:i1 + 1]),
            "depois": _junta(ws[i1 + 1:i1 + 9])}


def ditas(ctx: dict, texto: str, video: str | None = None, cortadas: bool = False) -> list:
    """Todas as vezes em que `texto` é dito, na ordem do vídeo final. `cortadas`: só as que já saíram do vídeo."""
    q = busca_fala.preparar_consulta(texto)
    cru = [t for t in (busca_fala._tok(w) for w in texto.split()) if t]
    out = []
    for v, _f, ind in _falas(ctx):
        if video and v != video:
            continue
        for i0, i1 in ind.achar(q) or ind.achar_cru(cru):
            o = _lugar(ctx, v, ind.ws, i0, i1)
            if (o["final"] is None) == cortadas:
                out.append(o)
    return sorted(out, key=lambda o: (o["final"] or 0.0, o["inicio"]))


def cenas(ctx: dict, texto: str) -> list:
    """Momentos da fala que lembram a cena descrita ("quando o passageiro dorme" -> "o passageiro dormiu"): as palavras
    que importam, pelo começo delas, perto umas das outras. É palpite: quem chama confirma com a pessoa."""
    raiz = [t[:max(4, len(t) - 3)] for t in (V.norma(p) for p in texto.split())
            if len(t) >= 4 and t not in V.ENCHE and t not in V.PRONOME]
    out = []
    if not raiz:
        return []
    for v, _f, ind in _falas(ctx):
        k = 0
        while k < len(ind.dob):
            if any(ind.dob[k][0].startswith(r) for r in raiz):
                jan = ind.dob[k:k + 8]
                if all(any(t.startswith(r) for t, _a, _b in jan) for r in raiz):
                    ini = max(j for j in range(len(jan)) if all(any(t.startswith(r) for t, _a, _b in jan[j:])
                                                                for r in raiz))
                    k, jan = k + ini, jan[ini:]            # o pedaço mais curto que tem todas
                    ult = max(j for j, (t, _a, _b) in enumerate(jan) if any(t.startswith(r) for r in raiz))
                    o = _lugar(ctx, v, ind.ws, jan[0][1], jan[ult][2])
                    if o["final"] is not None:
                        out.append(o)
                    k += ult
            k += 1
    return sorted(out, key=lambda o: o["final"])


def parecidas(ctx: dict, texto: str) -> list:
    """Ninguém disse exatamente isso: procura o que soa quase igual ("mercedez") ou diz quase o mesmo ("que tá saindo de
    casa" -> "tô saindo de casa"). É palpite: quem chama confirma com a pessoa."""
    toks = [t for t in (V.norma(w) for w in texto.split()) if t]
    if len(toks) == 1 and len(toks[0]) >= 5:
        perto = {t for _v, _f, i in _falas(ctx) for t in i.toks if abs(len(t) - len(toks[0])) <= 1
                 and V.distancia(t, toks[0], 1) <= 1}
        return [o for t in sorted(perto) for o in ditas(ctx, t)]
    fortes = [t for t in toks if len(t) >= 4 and t not in V.ENCHE and t not in V.PRONOME]
    return cenas(ctx, texto) if len(fortes) >= 2 else []


def frases(palavras: list) -> list:
    """[{"ini","fim","palavras"}]: ÚNICO divisor de frases do app (chat e tela cortam no mesmo lugar). A frase acaba na
    pontuação ou numa pausa; sem nenhuma das duas, a que passa de FRASE_MAX divide na maior folga entre as palavras."""
    ws = sorted((w for w in palavras or [] if isinstance(w, (list, tuple)) and len(w) >= 3), key=lambda w: float(w[0]))
    fila, a, out = [], 0, []
    for k in range(len(ws)):
        if busca_fala._fim_de_frase(ws, k):
            fila.append((a, k + 1))
            a = k + 1
    fila.reverse()
    while fila:
        a, b = fila.pop()
        ini, fim = float(ws[a][0]), max(float(w[1]) for w in ws[a:b])
        if fim - ini > FRASE_MAX and b - a > 1:
            meio = (ini + fim) / 2                         # empate de folga: a mais perto do meio
            k = max(range(a + 1, b), key=lambda j: (round(float(ws[j][0]) - float(ws[j - 1][1]), 2),
                                                    -abs(float(ws[j][0]) - meio)))
            fila += [(k, b), (a, k)]
            continue
        out.append({"ini": round(ini, 3), "fim": round(fim, 3), "palavras": ws[a:b]})
    return out


def frase_em(ctx: dict, video: str, s: float) -> dict | None:
    """Frase dita naquele instante: {"video","inicio","fim","texto"}. None = ninguém fala ali."""
    ind = next((i for v, _f, i in _falas(ctx) if v == video), None)
    if ind is None:
        return None
    if ind.frases is None:
        ind.frases = frases(ind.ws)
    f = next((f for f in ind.frases if f["ini"] - 0.35 <= s <= f["fim"] + 0.35
              and any(float(w[0]) - 0.35 <= s <= float(w[1]) + 0.35 for w in f["palavras"])), None)
    return {"video": video, "inicio": f["ini"], "fim": f["fim"], "texto": _junta(f["palavras"])} if f else None


# ------------------------------------------------------------------ achar o tempo
def agulha(ctx: dict) -> dict | None:
    """Onde o player está. Se o instante foi cortado, o ponto que está na tela (pelo relógio final)."""
    a = ctx.get("agulha") or {}
    videos = {v["id"]: float(v.get("dur") or 0) for v in (ctx.get("projeto") or {}).get("videos") or []}
    if a.get("video") in videos and a.get("s") is not None:
        s = min(max(0.0, float(a["s"])), videos[a["video"]])
        return {"video": a["video"], "s": round(s, 3)}
    o = para_origem(ctx, float(a.get("final") or 0.0))
    return {"video": o["video"], "s": o["s"]} if o else None


def item(ctx: dict, i) -> dict | None:
    return next((x for x in (ctx.get("projeto") or {}).get("itens") or [] if x.get("id") == i), None) if i else None


def isso(ctx: dict) -> dict | None:
    """"Isso", "essa parte": item escolhido, senão a frase da agulha, senão 3 s a partir dela."""
    x = item(ctx, ctx.get("selecionado"))
    if x and float(x.get("fim") or 0) > float(x.get("inicio") or 0):
        return {"video": x["video"], "inicio": float(x["inicio"]), "fim": float(x["fim"]), "item": x["id"], "texto": ""}
    a = agulha(ctx)
    if not a:
        return None
    f = frase_em(ctx, a["video"], a["s"])
    if f:
        return f
    return {**janela(ctx, a["video"], a["s"], ISSO_S), "texto": ""}


def janela(ctx: dict, video: str, s: float, dur: float) -> dict:
    """{"video","inicio","fim"}: `dur` segundos do vídeo FINAL a partir dali, sem sair do vídeo de origem."""
    v = next((x for x in ctx["projeto"]["videos"] if x["id"] == video), {})
    total_v = float(v.get("dur") or s + dur)
    ini = min(max(0.0, s), max(0.0, total_v - min(dur, total_v)))
    f = para_final(ctx, video, ini)
    o = para_origem(ctx, f + dur) if f is not None and f + dur <= total(ctx) else None
    fim = o["s"] if o and o["video"] == video and ini < o["s"] <= ini + 20 * dur else ini + dur
    return {"video": video, "inicio": round(ini, 3), "fim": round(max(ini + 0.05, min(fim, total_v)), 3)}


def _ponto(ctx: dict, video: str, s: float, final: float | None = None) -> dict:
    return {"video": video, "inicio": round(s, 3), "fim": round(s, 3),
            "final": para_final(ctx, video, s) if final is None else round(final, 3), "antes": "", "achado": "",
            "depois": ""}


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _filtra(lista, vale) -> list:
    """A própria lista quando está toda certa (o índice da fala é guardado por ela); senão, só o que presta."""
    if not isinstance(lista, list):
        return []
    return lista if all(vale(x) for x in lista) else [x for x in lista if vale(x)]


def _palavra_boa(w) -> bool:
    return isinstance(w, (list, tuple)) and len(w) >= 3 and _num(w[0]) and _num(w[1]) and isinstance(w[2], str)


def limpo(ctx) -> dict:
    """O contexto sem dado de tipo errado (projeto pela metade, palavra sem tempo, item vazio): nada disso derruba."""
    ctx = ctx if isinstance(ctx, dict) else {}
    p = ctx.get("projeto") if isinstance(ctx.get("projeto"), dict) else {}
    videos = _filtra(p.get("videos"), lambda v: isinstance(v, dict) and isinstance(v.get("id"), str)
                     and _num(v.get("dur")))
    ids = {v["id"] for v in videos}

    def pedaco(x):
        return isinstance(x, dict) and isinstance(x.get("video"),
            str) and x["video"] in ids and _num(x.get("inicio")) and _num(x.get("fim"))
    novo = {**p, "videos": videos, "trechos": _filtra(p.get("trechos"), lambda x: pedaco(x)
                                                      and isinstance(x.get("id"), str)),
            "itens": _filtra(p.get("itens"), lambda x: pedaco(x) and isinstance(x.get("id"), str) and isinstance(
                x.get("tipo"), str))}
    for c in ("musicas", "riscos", "volumes", "desfoques", "placas_ignoradas", "regras"):
        if c in p:
            novo[c] = _filtra(p[c], lambda x: isinstance(x, dict) and isinstance(x.get("id"), str) and (
                c != "riscos" or pedaco(x)))
    novo["pedidos"] = _filtra(p.get("pedidos"), lambda x: isinstance(x, dict) and _num(x.get("n")) and all(
        isinstance(x.get(c) or [], list) and all(isinstance(o, dict) for o in x.get(c) or []) for c in ("ops",
                                                                      "inversas")))
    for c, listas in (("pausas", ("excecoes",)), ("legenda", ("trocas", "esconder"))):
        x = p.get(c) if isinstance(p.get(c), dict) else {}
        if c in p:
            novo[c] = {**x, **{k: _filtra(x[k], lambda y: isinstance(y, dict) and isinstance(y.get("id"), str))
                               for k in listas if k in x}}
    if "prox" in p:
        novo["prox"] = {k: v for k, v in p["prox"].items() if _num(v)} if isinstance(p["prox"], dict) else {}
    tempo = ctx.get("tempo")
    if not (isinstance(tempo, dict) and isinstance(tempo.get("montagem"), list) and all(
            isinstance(x, dict) for x in tempo["montagem"])):
        tempo = None
    falas = {}
    for v, f in (ctx.get("falas") if isinstance(ctx.get("falas"), dict) else {}).items():
        if isinstance(f, dict):
            falas[v] = {**f, "palavras": _filtra(f.get("palavras"), _palavra_boa)}
    ag = ctx.get("agulha")
    ag = {c: x for c, x in ag.items() if c == "video" or _num(x)} if isinstance(ag, dict) else {}
    busca, ia = ctx.get("buscar_acervo"), ctx.get("ia")
    return {**ctx, "projeto": novo, "falas": falas, "agulha": ag or None, "buscar_acervo": busca if callable(busca)
            else None,
            "tempo": tempo,
            "ia": ia if isinstance(ia, dict) else {},
            **{c: ctx.get(c) if isinstance(ctx.get(c), str) else None for c in ("selecionado", "ultimo")}}


def resolver(ancora: dict, ctx: dict) -> list:
    """[{"video","inicio","fim","final","antes","achado","depois"}] em segundos de origem; vazia = não achou.

    Ponto (tempo, agulha, começo, fim) devolve `fim == inicio`. Fala sem `ocorrencia` devolve todas; `-1` é a última."""
    if not isinstance(ancora, dict) or not isinstance((ctx or {}).get("projeto"), dict):
        return []
    em = ancora.get("em")
    if em == "tempo" and not _num(ancora.get("t")) or em == "origem" and not _num(ancora.get("s")
                                                                      or 0.0) or em == "fala" and (
            not isinstance(ancora.get("texto"), str) or ancora.get("ocorrencia") not in (None, "todas") and not _num(
                ancora["ocorrencia"])):
        return []
    if em == "fala":
        achou = ditas(ctx, str(ancora.get("texto") or ""), ancora.get("video"))
        n = ancora.get("ocorrencia")
        if n in (None, "todas") or isinstance(n, bool):
            return achou
        n = int(n)
        return achou[n - 1:n] if n > 0 else (achou[n:][:1] if len(achou) >= -n else [])
    if em == "tempo":
        o = para_origem(ctx, float(ancora.get("t") or 0.0))
        return [_ponto(ctx, o["video"], o["s"], float(ancora["t"]))] if o else []
    if em == "agulha":
        a = agulha(ctx)
        return [_ponto(ctx, a["video"], a["s"])] if a else []
    if em in ("inicio", "fim"):
        t = 0.0 if em == "inicio" else total(ctx)
        o = para_origem(ctx, t)
        return [_ponto(ctx, o["video"], o["s"], t)] if o else []
    if em == "item":
        x = item(ctx, ancora.get("id"))
        return [_ponto(ctx, x["video"], float(x["fim" if ancora.get("borda") == "fim" else "inicio"]))] if x else []
    if em == "selecao":
        i = isso(ctx)
        return [{**_ponto(ctx, i["video"], i["inicio"]), "fim": i["fim"], "achado": i.get("texto") or ""}] if i else []
    if em == "origem":
        if any(v["id"] == ancora.get("video") for v in ctx["projeto"].get("videos") or []):
            return [_ponto(ctx, ancora["video"], float(ancora.get("s") or 0.0))]
    return []


# ------------------------------------------------------------------ ler o "quando" da frase
_COMECO = set("comeco inicio abertura intro introducao".split())
_FIM = set("fim final finalzinho encerramento encerra".split())
_ESSE = set("esse essa este esta dessa desse desta deste nessa nesse nesta neste essas esses aquela aquele".split())
_PEDACO = set("parte pedaco trecho cena frase fala bloco enrolacao cenas partes besteira".split())
_MOMENTO = set("momento hora instante ponto segundo parte pedaco trecho cena lugar minuto altura "
               "frase vez vezes".split())
_LIGA = set("a ao aos as ate".split())
_PREP = set("de do da dos das desde entre no na nos nas em aos ao as pelos pra pro para com a o os la tipo".split())


# verbos que também contam o que aparece na imagem
_DE_CENA = {"aparece", "aparecer", "entra", "entrar", "sobe", "desce", "surge", "some", "volta", "passa", "sai"}


class Leitor:
    """Lê o "quando" nos pedaços da frase. Cada achado é {"i","j","q"}: posições e o quando, ainda sem segundos."""

    def __init__(self, toks: list, ctx: dict):
        self.t, self.ctx, self.n, self.grito = toks, ctx, len(toks), V.gritos(toks)
        self.sabe: dict = {}                               # texto -> alguém disse isso?

    def c(self, i: int) -> str:
        return self.t[i].c if 0 <= i < self.n else ""

    def k(self, i: int) -> str:
        return self.t[i].k if 0 <= i < self.n else ""

    # ---------------- números e tempo
    def num(self, i: int):
        """(valor, próximo) de um número em algarismo ou por extenso."""
        if self.k(i) == "num":
            try:
                return float(self.c(i).replace(",", ".")), i + 1
            except ValueError:
                return None
        if self.k(i) != "pal":
            return None
        r = numeros._ler([t.n if t.k == "pal" else "|" for t in self.t[i:i + 8]], 0)
        return (float(r[0]), i + r[1] + 1) if r and not r[2] else None

    def tempo(self, i: int, solto: bool = False):
        """(segundos, próximo, jeito) — jeito: "mss", "min", "seg" ou "" (número sem unidade, só com `solto`)."""
        if self.k(i) == "tempo":
            p = [int(x) for x in _numeros_de(self.c(i))]
            s = sum(v * 60 ** (len(p) - 1 - k) for k, v in enumerate(p))
            j = i + 1
            return float(s), j + (self.c(j) in V.UNID_S), "mss"
        if self.c(i) in ("minuto", "minutos") or (self.c(i) in V.UNID_S and self.num(i + 1)):
            r = self.num(i + 1)
            if not r:
                return None
            if self.c(i) in V.UNID_S:
                return r[0], r[1], "seg"
            s, j = r[0] * 60, r[1]
            r2 = self.num(j + 1) if self.c(j) == "e" else self.num(j)
            if r2 and r2[0] < 60 and self.c(r2[1]) not in V.UNID_M and self.c(j) != "a":
                return s + r2[0], r2[1] + (self.c(r2[1]) in V.UNID_S), "mss"
            return s, j, "min"
        if self.c(i) == "meio" and self.c(i + 1) in V.UNID_S:
            return 0.5, i + 2, "seg"
        if self.c(i) == "meio" and self.c(i + 1) in V.UNID_M:
            return 30.0, i + 2, "min"
        if self.c(i) == "meia" and self.c(i + 1) == "hora":
            return 1800.0, i + 2, "min"
        r = self.num(i)
        if not r:
            return None
        v, j = r
        if self.c(j) in V.UNID_M:
            s, j = v * 60, j + 1
            if self.c(j) == "e" and self.c(j + 1) in ("meio", "meia"):
                return s + 30, j + 2, "min"
            r2 = self.num(j + 1) if self.c(j) == "e" else self.num(j)
            if r2 and r2[0] < 60 and (self.c(r2[1]) in V.UNID_S or self.c(j) == "e"):
                return s + r2[0], r2[1] + (self.c(r2[1]) in V.UNID_S), "mss"
            return s, j, "min"
        if self.c(j) in V.UNID_S:
            return v, j + 1, "seg"
        if not solto or self.c(i) in ("um", "uma") and self.c(j) != "e":
            return None
        txt = self.c(i)
        if self.k(i) == "num" and len(txt) >= 4 and txt[-3] in ".," and int(txt[-2:]) < 60:         # "1.23"
            return int(float(txt[:-3])) * 60.0 + int(txt[-2:]), j, "mss"
        if self.c(j) == "e" and self.c(j + 1) in ("meio", "meia") and self.c(j + 2) not in V.UNID_M | V.UNID_S:
            return v + 0.5, j + 2, ""                      # "do minuto dois ao dois e meio"
        r2 = self.num(j + 1) if self.c(j) == "e" else self.num(j) if self.k(j) == "num" and self.k(i) == "num" else None
        if r2 and v < 60 and 0 < r2[0] < 60 and v == int(v) and (self.c(j) == "e" or r2[0] >= 10):   # "2 e 10", "2 10"
            return v * 60 + r2[0], r2[1] + (self.c(r2[1]) in V.UNID_S), "mss"
        return v, j, ""

    # ---------------- fala
    def _falar(self, i: int):
        if self.c(i - 1) == "que" and self.c(i - 2) in ("texto", "frase", "titulo", "letreiro") and self.c(i - 3) in (
                "um", "uma"):                              # "um texto que fala X": X é para escrever
            return None
        """Se em `i` começa "[eu/ele/a gente…] falo", o índice depois do verbo; senão None."""
        j = i
        while j < min(self.n, i + 5):
            c = self.c(j)
            if c in ("ninguem", "nao"):                    # "quando ninguém fala" é silêncio, não uma fala
                return None
            if c in V.FALAR and not (c in ("fala", "falas") and self.c(j - 1) in ("a", "na", "da", "minha", "as")):
                return j + 1
            if c in ("aparece", "aparecer", "sai", "sair", "ouvir", "toca", "tocar") and (
                    self.c(j + 1) in ("a", "o") and self.c(j + 2) in ("palavra", "frase") or self.k(j + 1) == "aspas"):
                return j + 1
            if self.k(j) != "pal" or (c in V.ACAO and c != "for"):
                return None
            j += 1
        return None

    def conteudo(self, i: int):
        """(texto procurado, próximo). O fim é o que casa com a fala; senão, a primeira palavra de comando ou pausa."""
        a = i
        while self.c(i) in ("assim", "que", "tipo", "isso", ":", "sobre", "algo", "alguma", "coisa") and i < self.n:
            i += 1
        j = i
        while self.c(j) in ("a", "o", "de", "da", "do", "essa", "as") and j < i + 2:
            j += 1
        if self.c(j) in ("palavra", "frase", "expressao", "nome", "numero") and self.k(j + 1) in ("pal", "aspas",
                                                                      "num", "grana"):
            i = j + 1
        if self.k(i) == "aspas":
            return self.t[i].orig, i + 1
        if self.c(i) == "ate" or i >= self.n:
            return "", max(a, i)
        fins, j = [], i
        while j < self.n and j - i < 14:
            c = self.c(j)
            if self.k(j) in ("pont", "aspas", "emoji") or j in self.grito and j > i and j - 1 not in self.grito:
                break
            if j > i and c in ("ate", "e", "depois", "mas") and self._para_aqui(j) or c in V.ACAO:
                fins.append(j)
            j += 1
        fins.append(j)
        if fins[0] == i and not self._dita(i, fins[-1]) and not any(self._dita(i, f) for f in fins[1:]):
            if len(fins) == 1 or fins[1] == fins[-1]:      # "quando eu falar corta de 1:10…": faltou dizer a fala
                return "", i
        for f in reversed(fins):                       # a mais comprida que alguém disse mesmo
            if f > i and self._dita(i, f):
                return self._texto(i, f), f
        f = next(x for x in fins if x > i)
        for g in range(f - 1, i, -1):                  # "…falar bora uma risada": "bora" foi dito, o resto é pedido
            if self._dita(i, g) and (g - i > 1 or self.c(i) not in V.ENCHE or self.c(i) == "bora") \
                    and self._tem_comando(g, f):
                return self._texto(i, g), g
        while f - 1 > i and self.c(f - 1) in V.ENCHE:
            f -= 1
        return self._texto(i, f), f

    def _para_aqui(self, j: int) -> bool:
        """"e", "depois", "até": é ligação para outro pedido (e não parte da fala)?"""
        if self.c(j) == "ate":
            return self.ponto(j + 1) is not None or self._falar(j + 1) is not None or self.c(j + 1) in (
                "quando", "onde", "a", "o", "eu")
        k = j + 1
        while self.c(k) in ("depois", "tambem", "ai", "ja", "entao", "da", "dah"):
            k += 1
        return self.c(k) in V.ACAO or self.c(k) in ("sem", "zoom")

    def _tem_comando(self, a: int, b: int) -> bool:
        return any(self.t[k].k != "pal" or (self.c(k) in V.COMANDOS and self.c(k) not in ("parte", "vez")) or
                   self.c(k) in ("so", "vez", "bem") for k in range(a, b)) or all(self.c(k) in V.ENCHE
                                                                      for k in range(a, b))

    def _texto(self, a: int, b: int) -> str:
        """Texto como a pessoa escreveu, sem a preposição da frente ("da Mercedes" -> "Mercedes")."""
        while b - a > 1 and self.c(a) in ("de", "da", "do", "em", "na", "no", "o", "a", "dos", "das", "os", "as", "um",
                                          "uma") \
                and not self._foi_dito(a, b):
            a += 1
        return " ".join(t.orig for t in self.t[a:b])

    def _dita(self, a: int, b: int) -> bool:
        while True:
            if self._foi_dito(a, b):
                return True
            if b - a > 1 and self.c(a) in ("de", "da", "do", "em", "na", "no", "o", "a", "dos", "das", "os", "as",
                                           "um", "uma"):
                a += 1
                continue
            return False

    def _foi_dito(self, a: int, b: int) -> bool:
        t = " ".join(t.orig for t in self.t[a:b])
        if t not in self.sabe:
            self.sabe[t] = ditas_existe(self.ctx, t)
        return self.sabe[t]

    # ---------------- um ponto só
    def ponto(self, i: int, solto: bool = False, fala: bool = True):
        """(âncora, próximo) de um ponto do vídeo a partir de `i` (sem a preposição da frente)."""
        while self.c(i) in ("o", "a", "os", "as", "no", "na", "la", "ali", "do", "da", "ao", "bem", "mais", "ou",
                            "menos") \
                and i < self.n:
            i += 1
        c = self.c(i)
        if c in ("aqui", "agora", "daqui") or (c in _ESSE and self.c(i + 1) in ("momento", "hora", "instante",
                                                                      "ponto")):
            return {"em": "agulha"}, i + (1 if c in ("aqui", "agora", "daqui") else 2)
        if c == "onde" and self.c(i + 1) in ("eu", "a", "ta", "esta", "parei", "parou") and self.c(i + 2) in (
                "parei", "to", "estou", "agulha", "parou", "cursor", "a", "o") or c in ("agulha", "cursor"):
            return {"em": "agulha"}, i + (1 if c in ("agulha", "cursor") else 3)
        if c in _COMECO | _FIM:
            em, j = ("inicio" if c in _COMECO else "fim"), i + 1
            v = self.video(j)
            if v:
                d = next(float(x["dur"]) for x in self.ctx["projeto"]["videos"] if x["id"] == v[0])
                return {"em": "origem", "video": v[0], "s": 0.0 if em == "inicio" else d, "borda": em}, v[1]
            if self.c(j) in ("do", "da", "de") and self.c(j + 1) in ("video", "tudo", "filme", "edicao", "projeto"):
                j += 2
            return {"em": em}, j
        r = self.tempo(i, solto)
        if r:
            v = self.video(r[1])
            if v:
                return {"em": "origem", "video": v[0], "s": r[0]}, v[1]
            return {"em": "tempo", "t": r[0], "jeito": r[2]}, r[1]
        if not fala:
            return None
        for b in range(min(self.n, i + 10), i + 1,
                       -1):        # "a partir de valeu falou": frase dita, com duas palavras ou mais
            if all(self.k(x) in ("pal", "num", "grana") for x in range(i,
                                                                      b)) and self.c(i) not in _MOMENTO | {"quando",
                                                                      "onde", "eu"} and \
                    self._foi_dito(i, b):
                return {"em": "fala", "texto": self._texto(i, b)}, b
        oc, j = None, i
        if self.c(j) in V.ORDINAIS and self.c(j + 1) in ("vez", "vezes"):
            oc, j = V.ORDINAIS[self.c(j)], j + 2
        while self.c(j) in _MOMENTO | {"em", "que", "quando", "onde", "assim", "a", "o",
                                       "logo"} and j < i + 6 and j < self.n:
            j += 1
        f = self._falar(j)
        if f is not None:
            txt, f2 = self.conteudo(f)
            a = {"em": "fala", "texto": txt}
            if oc:
                a["ocorrencia"] = oc
            return a, f2
        if self.k(i) == "aspas":
            return {"em": "fala", "texto": self.t[i].orig}, i + 1
        if j > i and self.k(j) == "pal" and self.c(j) in ("do", "da", "de"):
            j += 1
        for b in range(min(self.n, j + 4), j, -1):
            if self.k(j) == "pal" and self.c(j) not in V.COMANDOS and self.c(j) not in V.ENCHE and self._dita(j, b):
                return {"em": "fala", "texto": self._texto(j, b)}, b
        return None

    def video(self, i: int):
        """(id, próximo) de "[do] vídeo 2", "[do] segundo vídeo"."""
        ids = [v["id"] for v in (self.ctx.get("projeto") or {}).get("videos") or []]
        j = i
        while self.c(j) in ("de", "do", "no", "o", "da", "em", "pro", "ao"):
            j += 1
        if self.c(j) in ("video", "clipe", "arquivo"):
            r = self.num(j + 1)
            if r and self.k(j + 1) == "num" or r and self.c(j + 1) not in ("um", "uma"):
                n, j = int(r[0]), r[1]
            elif self.c(j + 1) in V.ORDINAIS:
                n, j = V.ORDINAIS[self.c(j + 1)], j + 2
            else:
                return None
        elif self.c(j) in V.ORDINAIS and self.c(j + 1) in ("video", "clipe", "arquivo"):
            n, j = V.ORDINAIS[self.c(j)], j + 2
        else:
            return None
        if n == 0 or abs(n) > len(ids):
            return None
        return ids[n - 1 if n > 0 else n], j

    # ---------------- a frase toda
    def ler(self) -> list:
        out, i = [], 0
        while i < self.n:
            r = self._em(i)
            if r and r[1] > i:
                if self.c(i - 1) in ("pra", "para", "pro") and r[0]["tipo"] == "ponto":
                    r[0]["destino"] = True                 # "passa o zoom pra quando eu falar X"
                out.append({"i": i, "j": r[1], "q": r[0]})
                i = r[1]
            else:
                i += 1
        return out

    def _em(self, i: int):
        if self.k(i) in ("pont", "aspas", "emoji", "grana", "hex", "arroba") or i in self.grito:
            return None
        if self.c(i) in ("so", "somente", "bem", "la", "logo") and (self._faixa(i + 1) or self._contagem(i + 1)):
            return None
        for f in (self._faixa, self._contagem, self._quando, self._deitico, self._solto):
            r = f(i)
            if r:
                return r
        return None

    def _faixa(self, i: int):
        """De X até Y; do X em diante; tudo antes/depois de X; até X."""
        c, p = self.c(i), i
        if c == "tudo" and self.c(i + 1) in ("antes", "depois", "ate", "que") or c in ("antes", "depois") and i and \
                self.c(i - 1) == "tudo":
            j = i + (c == "tudo")
            if self.c(j) == "que":
                j += 1 + (self.c(j + 1) in ("vem", "tem", "ta", "vier", "esta"))
            if self.c(j) in ("antes", "depois", "ate"):
                lado = self.c(j)
                a = self.ponto(j + 1 + (self.c(j + 1) in ("de", "do", "da", "disso", "que")), True)
                if a and self._forte(a[0]):
                    if lado == "depois":
                        return {"tipo": "faixa", "de": {**a[0], "borda": "fim"}, "ate": {"em": "fim"}}, a[1]
                    return {"tipo": "faixa", "de": {"em": "inicio"}, "ate": a[0]}, a[1]
        if c == "ate":
            a = self.ponto(i + 1, True)
            if a and self._forte(a[0]) and self.c(i - 1) not in V.FALAR:
                return {"tipo": "faixa", "de": {"em": "inicio"}, "ate": a[0], "aberta": True}, a[1]
            return None
        if c == "a" and self.c(i + 1) == "partir":
            p = i + 2
        if self.c(p) in ("de", "do", "da", "dos", "das", "desde", "entre", "disso"):
            p += 1
        if self.c(p) == "quando" and p > i:
            p += 1
        a = self.ponto(p, True, fala=p > i or self.c(i) in ("a", "o", "quando", "onde") or self.k(i) == "aspas")
        if not a or a[1] <= i:
            return None
        j = a[1]
        aberta = c == "a" and self.c(i + 1) == "partir"
        if p == i and a[0].get("jeito") in ("seg", "min") and self.c(j) in ("pra", "para", "em"):
            return None                                    # "um segundo pra frente" é deslocar, não "daí em diante"
        if self.c(j) == "em" and self.c(j + 1) == "diante" or self.c(j) in ("pra", "para",
                                                                      "por") and self.c(j + 1) == "frente":
            return ({"tipo": "faixa", "de": a[0], "ate": {"em": "fim"}}, j + 2) if self._forte(a[0]) else None
        if self.c(j) in ("pra", "para") and self.c(j + 1) == "tras" and self._forte(a[0]):
            return {"tipo": "faixa", "de": {"em": "inicio"}, "ate": a[0]}, j + 2
        if self.c(j) == "," and self.c(j + 1) == "ate":
            j += 1
        liga = self.c(j)
        if (
            a[0]["em"] == "tempo"
            and self.k(j) == "tempo"
            and self.k(j - 1) == "tempo"
            and any(V.ACAO.get(t.c) in ("cortar", "tirar") for t in self.t)
        ):
            b = self.tempo(j)                              # "recorta 0:30 0:40"
            return {"tipo": "faixa", "de": a[0], "ate": {"em": "tempo", "t": b[0], "jeito": b[2]}}, b[1]
        if liga in _LIGA or liga == "-" or liga == "e" and c == "entre" or liga in ("pra", "para") and p > i:
            q = j + 1
            if self.c(q) in ("o", "a", "os", "as", "ao") and liga == "ate":
                q += 1
            b = self.ponto(q, True, fala=liga in ("ate", "e", "a", "ao"))
            if b and (self._forte(a[0]) or self._forte(b[0]) or p > i or liga == "ate"):
                if a[0]["em"] == "tempo" and b[0]["em"] == "tempo":
                    if not p > i and not (a[0]["jeito"] and b[0]["jeito"]):
                        return None
                    self._acertar(a[0], b[0])
                elif a[0].get("jeito") == "" and p == i:
                    return None
                return {"tipo": "faixa", "de": a[0], "ate": b[0]}, b[1]
        if aberta and self._forte(a[0]):
            return {"tipo": "faixa", "de": a[0], "ate": {"em": "fim"}}, a[1]
        return None

    @staticmethod
    def _forte(a: dict) -> bool:
        return a["em"] != "tempo" or bool(a.get("jeito"))

    @staticmethod
    def _acertar(a: dict, b: dict) -> None:
        """Unidade que faltou num dos lados: "de 10 a 20 segundos", "do minuto 2 ao 3", "de 2:10 a 40"."""
        for x, y in ((a, b), (b, a)):
            if x["jeito"] == "" and y["jeito"]:
                if y["jeito"] == "min":
                    x["t"] *= 60
                elif y["jeito"] == "mss" and x is b and x["t"] < 60:
                    base = a["t"] - a["t"] % 60
                    x["t"] += base if base + x["t"] > a["t"] else base + 60
                x["jeito"] = "seg"

    def _contagem(self, i: int):
        """"os primeiros 10 segundos", "5 segundos finais", "3 segundos antes do final", "por 4 segundos"."""
        c, j = self.c(i), i
        if c in ("os", "nos", "dos", "aos", "o", "do", "no", "as", "a", "na", "da"):
            j += 1
        for pal, lado in (("primeiros", "ini"), ("primeiro", "ini"), ("ultimos", "fim"), ("ultimo", "fim"),
                          ("proximos", "daqui"), ("proximas", "daqui"), ("primeira", "ini"), ("ultima", "fim"),
                          ("primeiras", "ini"), ("ultimas", "fim")):
            if self.c(j) == pal:
                r = self.tempo(j + 1) or (self.c(j + 1) in V.UNID_M and pal in ("primeiro", "ultimo")
                                          and (60.0, j + 2, "min")) or \
                    (self.c(j + 1) == "hora" and pal in ("primeira", "ultima") and (3600.0, j + 2, "min"))
                if r:
                    return self._pedaco_de(lado, r[0]), r[1]
                if self.c(j + 1) in ("segundos", "minutos"):
                    return {"tipo": "faixa", "de": {"em": "inicio" if lado == "ini" else "agulha" if lado == "daqui"
                                                    else "fim"},
                            "ate": None, "lado": lado}, j + 2
        k = j
        if self.c(k) in ("por", "durante", "uns", "umas", "em", "com", "de", "nos") and j == i:
            k += 1 + (self.c(k + 1) in ("uns", "umas", "mais", "so"))
        if self.c(k) in ("tipo", "cerca"):
            k += 1 + (self.c(k + 1) == "de")
        r0 = self.num(k)
        if r0 and self.c(r0[1]) in ("primeiros", "ultimos", "proximos") and self.c(r0[1] + 1) in V.UNID_S | V.UNID_M:
            s = r0[0] * (60 if self.c(r0[1] + 1) in V.UNID_M else 1)
            return self._pedaco_de({"primeiros": "ini", "ultimos": "fim"}.get(self.c(r0[1]), "daqui"), s), r0[1] + 2
        if self.c(i) == "pelos" or self.c(i) == "la" and self.c(i + 1) == "pelos":
            k = i + 1 + (self.c(i) == "la")                # "lá pelos 2 minutos"
        r = self.tempo(k)
        if not r or r[2] == "mss" and self.k(k) == "tempo" and self.c(r[1]) not in ("antes", "depois"):
            return None
        s, j = r[0], r[1]
        if self.c(j) in ("iniciais", "finais"):
            return self._pedaco_de("ini" if self.c(j) == "iniciais" else "fim", s), j + 1
        if self.c(j) in ("do", "no") and self.c(j + 1) in _COMECO | _FIM and c not in ("aos",):
            return self._pedaco_de("ini" if self.c(j + 1) in _COMECO else "fim", s), j + 2
        if self.c(j) in ("antes", "depois", "atras", "frente") or self.c(j) in ("pra", "para") and \
                self.c(j + 1) in ("frente", "tras"):
            sinal = -1.0 if self.c(j) in ("antes", "atras") or self.c(j + 1) == "tras" else 1.0
            j2 = j + 1 + (self.c(j) in ("pra", "para"))
            if self.c(j2) in ("de", "do", "da", "que", "disso", "daqui"):
                a = self.ponto(j2 + (self.c(j2) != "daqui"), False)
                if a:
                    return {"tipo": "ponto", "ancora": a[0], "desloca": sinal * s}, a[1]
            return {"tipo": "desloca", "s": sinal * s}, j2
        if self.c(j) == "a" and self.c(j + 1) == "partir":
            a = self.ponto(j + 2 + (self.c(j + 2) in ("de", "do", "da")))
            if a:
                return {"tipo": "ponto", "ancora": a[0], "dura": s}, a[1]
        if self.c(i) == "com" and self.c(j) == "de" and self.c(j + 1) == "video" and any(
                V.ACAO.get(t.c) in ("por", "escrever", "aproximar", "tremer", "congelar") for t in self.t):
            # "com 3 minutos de vídeo escreve X"
            return {"tipo": "ponto", "ancora": {"em": "tempo", "t": s}}, j + 2
        ponto = self.c(i) in ("aos", "nos", "no", "em", "com", "pelos",
                              "la") and self.c(j) != "de" or self.c(k) in ("minuto",
                                                                      "segundo")
        if ponto and not (self.c(i) == "com" and self.c(j) in ("de", "")):
            return {"tipo": "ponto", "ancora": {"em": "tempo", "t": s}}, j
        if self.c(j) == "de" and self.c(j + 1) in ("video", "duracao", "tela"):
            return ({"tipo": "tamanho_total", "s": s}, j + 2) if self.c(j + 1) == "video" else ({"tipo": "dura",
                                                                      "s": s}, j + 2)
        return {"tipo": "dura", "s": s}, j

    @staticmethod
    def _pedaco_de(lado: str, s: float) -> dict:
        if lado == "ini":
            return {"tipo": "faixa", "de": {"em": "inicio"}, "ate": {"em": "inicio", "mais": s}}
        if lado == "fim":
            return {"tipo": "faixa", "de": {"em": "fim", "mais": -s}, "ate": {"em": "fim"}}
        return {"tipo": "faixa", "de": {"em": "agulha"}, "ate": {"em": "agulha", "mais": s}}

    def _quando(self, i: int):
        """"quando eu falar X", "na hora que ele diz X", "toda vez que…", "antes de eu falar X", "quando ele cai"."""
        if self.c(i) in ("hora", "minuto", "segundo") and self.c(i - 1) in ("uma", "meia", "um", "meio") or \
                self.c(i) == "enquanto" and self.c(i - 1) == "por":
            return None                                    # "descansar uma hora quando eu falar X", "por enquanto não"
        j, oc, desloca, lado = i, None, None, ""
        while self.c(j) in ("bem", "logo", "assim", "so", "somente", "exatamente", "ate", "um", "pouco",
                            "pouquinho") and j < i + 4:
            j += 1
        c = self.c(j)
        if c in ("antes", "depois"):
            lado = c
            j += 1
            if self.c(j) in ("de", "que", "do", "da"):
                j += 1
            elif self.c(j) not in V.PRONOME:
                if j - 1 > i and self.c(j) not in ("disso",):
                    return {"tipo": "desloca", "s": -0.5 if lado == "antes" else 0.5}, j
                return None
            if self.c(j) == "quando":
                j += 1
            f = self._falar(j)
            if f is None:
                a = self.ponto(j, False)
                if not a or a[0]["em"] == "fala" and self.c(j) in V.ACAO:
                    return None
                return {"tipo": "ponto", "ancora": a[0], "lado": lado}, a[1]
            txt, f2 = self.conteudo(f)
            return {"tipo": "ponto", "ancora": {"em": "fala", "texto": txt}, "lado": lado}, f2
        k = j
        if self.c(k) in ("em", "no", "na", "nas", "nos", "da", "a", "o", "do", "as", "pela"):
            k += 1
        if self.c(k) in ("todavez", "sempre") and self.c(k + 1) in ("que", "quando"):
            oc, k = "todas", k + 2
        elif self.c(k) in ("toda", "todas", "cada", "todo", "todos", "qualquer"):
            m = k + 1
            while self.c(m) in ("as", "os", "santa", "a", "o"):
                m += 1
            if self.c(m) in ("vez", "vezes", "hora", "momento", "lugar", "momentos", "lugares", "canto"):
                oc, k = "todas", m + 1
                k += self.c(k) in ("em",)
                if self.c(k) not in ("que", "quando", "onde") and self._falar(k) is None:
                    return None                            # "3 palavras de cada vez"
                k += self.c(k) in ("que", "quando", "onde")
            elif self.c(k) in ("todo", "todos", "cada", "todas", "toda") and (self.k(m) == "aspas" or self.k(m) == "pal"
                                                                              and self.c(m) not in V.COMANDOS):
                for b in range(min(self.n, m + 3), m, -1):
                    if self.k(m) == "aspas" or self._dita(m, b):
                        b = m + 1 if self.k(m) == "aspas" else b
                        return {"tipo": "ponto", "ancora": {"em": "fala", "texto": self._texto(m, b),
                                                            "ocorrencia": "todas"}}, b
                return None
            else:
                return None
        elif self.c(k) in V.ORDINAIS and self.c(k + 1) in ("vez", "vezes"):
            oc, k = V.ORDINAIS[self.c(k)], k + 2
            if self.c(k) in ("que", "em", "q"):
                k += 1 + (self.c(k + 1) == "que")
            elif self._falar(k) is None:
                return {"tipo": "ocorrencia", "n": oc}, k
        elif self.c(k) in V.ORDINAIS and k > j and any(self._dita(k + 1, b)
                                                       for b in range(min(self.n, k + 8), k + 2, -1)):
            b = next(b for b in range(min(self.n, k + 8), k + 2, -1)
                     if self._dita(k + 1, b))      # "no último olha isso"
            return {"tipo": "ponto", "ancora": {"em": "fala", "texto": self._texto(k + 1, b),
                                                "ocorrencia": V.ORDINAIS[self.c(k)]}}, b
        elif self.c(k) in V.ORDINAIS and (self.k(k + 1) == "aspas" or self.k(k + 1) == "pal" and k > j and
                                          self.c(k + 1) not in V.COMANDOS and self._dita(k + 1, k + 2)):
            return {"tipo": "ponto", "ancora": {"em": "fala", "texto": self.t[k + 1].orig,
                                                "ocorrencia": V.ORDINAIS[self.c(k)]}}, k + 2
        elif self.c(k) == "todas" or self.c(k) in ("cada",):
            return None
        elif self.c(k) in ("quando", "onde", "enquanto", "conforme"):
            if self.c(k) == "onde" and self.c(k + 1) in ("ta", "tem", "esta", "tava", "aparece",
                                                         "saiu") or self.c(k + 1) in ("achar", "precisar", "der"):
                return None
            oc = "todas" if self.c(k - 1) == "sempre" else None
            k += 1
            if self.c(k) == "for":
                k += 1
        elif self.c(k) in _MOMENTO and (k > j or self.c(j) in _MOMENTO):
            m = k + 1
            if self.c(m) in ("exato", "exata", "certo", "certa"):
                m += 1
            if self.c(m) in ("que", "onde", "quando") or self.c(m) == "em" and self.c(m + 1) == "que":
                k = m + 1 + (self.c(m) == "em")
            elif self.c(m) in ("do", "da", "de", "dos", "das") and self.c(m + 1) in V.LUGAR_TELA:
                return None                                # "na parte de cima" é lugar na tela
            elif self.c(m) in ("do", "da", "de", "dos", "das") and self.c(k) != "vez" and self.k(m + 1) in ("pal",
                                                                      "aspas"):
                return self._nome(m + 1, True)
            elif self._falar(m) is not None and self.c(m) in V.PRONOME:
                k = m
            else:
                return None
        elif self.c(k) in ("palavra", "frase") and k > j and self.k(k + 1) in ("aspas", "pal") and self._dita(k + 1,
                                                                      k + 2):
            txt, f = self.conteudo(k + 1)
            return ({"tipo": "ponto", "ancora": {"em": "fala", "texto": txt}}, f) if txt else None
        elif self.c(k) == "que" and self._falar(k + 1) is not None and self.conteudo(self._falar(k + 1))[0]:
            k += 1
        elif self.c(j) == "se" and self._falar(j + 1) is not None:
            k = j + 1
        else:
            return None
        f = self._falar(k)
        if f is not None:
            txt, f2 = self.conteudo(f)
            a = {"em": "fala", "texto": txt}
            if oc is not None:
                a["ocorrencia"] = oc
            return {"tipo": "ponto", "ancora": a, **({"desloca": desloca} if desloca else {})}, f2
        if self.c(k) in ("chega", "chegar", "chegou", "der", "tiver", "bater", "for", "chegando", "da") and k < self.n:
            m = k + 1 + (self.c(k + 1) in ("no", "na", "em", "nos", "aos"))
            a = self.ponto(m, True)
            if a and a[0].get("jeito") != "":
                return {"tipo": "ponto", "ancora": a[0]}, a[1]
        return self._cena(k, oc)

    def _verbo_da_cena(self, k: int) -> int:
        """"quando [ela] tira o celular": o primeiro verbo depois de quem faz é da cena, nunca uma ordem."""
        b = k
        if self.c(b) in V.PRONOME or self.c(b) == "a" and self.c(b + 1) == "gente":
            b += 1 + (self.c(b) == "a")
        elif self.c(b) in V.ARTIGO | {"meu", "minha", "esse", "essa", "aquele", "aquela"}:
            b += 1
            while self.k(b) == "pal" and self.c(b) not in V.ACAO and b < k + 5:
                b += 1
            if self.c(b) not in V.ACAO or self._alvo_do_app(b):
                return k
        # sem dizer quem: "quando tira o cinto", "quando corta a fila"
        else:
            return k + 1 if self.c(k) in V.ACAO and self.k(k + 1) == "pal" and not self._alvo_do_app(k) else k
        while self.c(b) in ("me", "nao", "se", "ta", "so", "vai", "te", "ja", "nos", "lhe", "fui", "vou", "foi", "ia",
                            "tava",
                            "comeco", "tento", "quero", "consigo", "to"):
            b += 1
        return b + 1 if self.c(b) in V.ACAO else k

    def _alvo_do_app(self, k: int) -> bool:
        for x in range(k + 1, min(self.n, k + 5)):
            if self.c(x) in V.OBJETO or self.c(x) in V.REACAO or self.k(x) in ("tempo", "aspas", "grana"):
                return True
            if self.c(x) in V.ACAO or self.k(x) == "pont":
                break
        return False

    def _cena(self, k: int, oc):
        """Cena descrita ("quando ele cai"): guarda a descrição; o resto da frase começa no próximo verbo de comando."""
        b = b0 = self._verbo_da_cena(k)
        pediu = any(self.c(x) in V.ACAO or self.c(x) in V.OBJETO or self.c(x) in V.REACAO for x in range(k - 1))
        while b < self.n and b - k < 10 and self.k(b) not in ("pont", "aspas", "emoji", "tempo") and not (
                b > k and self.c(b) in ("aqui", "agora")):
            if self.c(b) in V.ACAO and b > k and (b0 > k or self.c(b) not in _DE_CENA):
                break
            if self.c(b) in ("e", "depois") and self._para_aqui(b):
                # "zoom quando ele entra e tira o celular": celular não é do app, então ainda é a cena
                outra = any(self.c(x) in V.ACAO for x in range(b + 2, self.n))
                if not (pediu or outra) or V.ACAO.get(self.c(b + 1)) not in ("tirar", "cortar", "deixar", "mover") or \
                        self._alvo_do_app(b + 1) or any(self.c(x) in ("isso", "tudo", "de") for x in (b + 2, b + 3)):
                    break
                b += 1
            b += 1
        if b == k:
            return {"tipo": "ponto", "ancora": {"em": "fala", "texto": ""}}, k
        a = {"em": "cena", "texto": " ".join(t.orig for t in self.t[k:b])}
        if oc:
            a["ocorrencia"] = oc
        return {"tipo": "ponto", "ancora": a}, b

    def _nome(self, m: int, claro: bool):
        """"na hora do pix", "no bora": palavra que alguém disse; se ninguém disse e a frase é clara, vira cena."""
        if self.k(m) == "aspas":
            return {"tipo": "ponto", "ancora": {"em": "fala", "texto": self.t[m].orig}}, m + 1
        for b in range(min(self.n, m + 10), m + 1, -1):        # "no me fechou do nada": a fala mais comprida que casar
            if self.c(m) in ("cara", "rosto", "tela", "minha",
                             "meu") and V.OBJETO.get(self.c(m + (self.c(m) in ("minha", "meu")))) == "rosto":
                break                                      # "zoom na cara dele" é lugar, não fala
            if all(self.k(x) in ("pal", "num", "grana") for x in range(m, b)) and self._foi_dito(m, b) \
                    and any(self.c(x) not in V.ENCHE | V.LUGAR_TELA | {"fim", "final", "comeco"}
                            for x in range(m, b)) and self.c(m) not in V.LUGAR_TELA:
                return {"tipo": "ponto", "ancora": {"em": "fala", "texto": self._texto(m, b)}, "nome": True}, b
        while self.c(m) in ("meu", "minha", "a", "o", "do", "da", "tal", "seu", "sua"):
            m += 1
        if (
            self.k(m) != "pal"
            or self.c(m) in V.ACAO
            or self.c(m) in V.LUGAR_TELA
            or self.c(m) in V.ENCHE
            and self.c(m) != "bora"
        ):
            return None
        if self.c(m) in V.COMANDOS and not claro:
            return None
        for b in range(min(self.n, m + 4), m, -1):
            if self.k(b - 1) == "pal" and self.c(b - 1) not in V.ENCHE | V.COMANDOS or b == m + 1:
                if self._dita(m, b):
                    return {"tipo": "ponto", "ancora": {"em": "fala", "texto": self._texto(m, b)}, "nome": True}, b
        b = m + 1
        while b < self.n and b < m + 5 and self.k(b) == "pal" and self.c(b) not in V.ACAO and self.c(b) != "e":
            b += 1
        return {"tipo": "ponto", "ancora": {"em": "cena", "texto": " ".join(t.orig for t in self.t[m:b])},
                "fraca": not claro}, (b if claro else m + 1)

    def _deitico(self, i: int):
        c = self.c(i)
        if c in ("disso", "isso", "isto", "disto", "nisso", "nisto"):
            return {"tipo": "isso"}, i + 1
        if c in ("pra", "para") and self.t[i + 1:] and self.t[i + 1].n == "ca":
            return {"tipo": "ponto", "ancora": {"em": "agulha"}, "destino": True}, i + 2
        if c in _ESSE and (i + 1 >= self.n or self.k(i + 1) == "pont"
                           or self.c(i + 1) in ("ai", "daqui", "aqui", "e", "pra", "para", "porfavor")):
            return {"tipo": "isso"}, i + 1 + (self.c(i + 1) in ("ai", "daqui", "aqui"))
        j = i + (c in ("em", "de", "a", "toda", "so"))
        if self.c(j) in _ESSE or self.c(j) in ("nessa", "nesse"):
            m = j + 1 + (self.c(j + 1) in ("mesma", "mesmo", "exato", "outra"))
            aquele = self.c(j).startswith("aquel")
            if self.c(m) in ("momento", "hora", "instante", "ponto", "segundo", "minuto") and not aquele:
                return {"tipo": "ponto", "ancora": {"em": "agulha"}}, m + 1
            if self.c(m) in _PEDACO:
                b = m + 1 + (self.c(m + 1) in ("toda", "inteira", "todo", "aqui", "ai"))
                if self.c(b) in ("que", "onde", "em") and self._falar(b + 1 + (self.c(b + 1) == "que")) is not None:
                    txt, f = self.conteudo(self._falar(b + 1 + (self.c(b + 1) == "que")))
                    return {"tipo": "ponto", "ancora": {"em": "fala", "texto": txt}, "parte": True}, f
                return {"tipo": "isso", "aquele": aquele, "palavra": self.c(m)}, b
        if c in ("aqui", "agora") and self.c(i + 1) not in ("mesmo_",):
            return {"tipo": "ponto", "ancora": {"em": "agulha"}}, i + 1 + (self.c(i + 1) == "mesmo")
        if c == "onde":
            a = self.ponto(i)
            if a and a[0]["em"] == "agulha":
                return {"tipo": "ponto", "ancora": a[0]}, a[1]
        return None

    def _solto(self, i: int):
        """Começo, fim, vídeo todo, tempo com preposição, vídeo 2, "no bora"."""
        c, j = self.c(i), i
        if c in ("durante", "em", "no", "o", "por", "pelo", "ao", "do", "pro", "na", "a"):
            j += 1
            j += self.c(j) in ("o", "a", "longo", "todo") and c != "o"
        if self.c(j) in ("video", "tempo", "filme", "projeto", "edicao") and self.c(j + 1) in ("todo", "inteiro",
                                                                      "completo", "toda",
                                                                                              "inteira") \
                or self.c(j) in ("todo", "inteiro") and self.c(j + 1) in ("o", "video", "tempo") and self.c(
                    j + 2) not in ("audio", "som", "texto", "zoom", "corte"):
            b = j + 2 + (self.c(j + 1) == "o")
            return {"tipo": "todo"}, b
        if self.c(j) in ("todos", "tudo") and self.c(j + 1) == "os" and self.c(j + 2) == "videos":
            return {"tipo": "todo", "sempre": True}, j + 3
        j = i
        while self.c(j) in ("logo", "bem", "la", "so", "somente") and j < i + 3:
            j += 1
        j2 = j + (self.c(j) in _PREP)
        if self.c(j2) == "cara" and self.c(j) == "de" and j > i:
            return {"tipo": "ponto", "ancora": {"em": "inicio"}}, j2 + 1
        if j2 > j or c in _COMECO | _FIM:
            if self.c(j2) in _COMECO | _FIM:
                a = self.ponto(j2)
                sem_prep = self.c(j) in ("o", "a", "os") or j2 == j
                return {"tipo": "ponto", "ancora": a[0], "nome": self.c(j2), "artigo": sem_prep,
                        "destino": self.c(j) in ("pro", "pra", "para", "ao")}, a[1]
        if c in ("abre", "comeca", "inicia", "fecha", "termina", "encerra") and self.c(i + 1) == "com":
            return {"tipo": "ponto", "ancora": {"em": "inicio" if c in ("abre", "comeca", "inicia") else "fim"}}, i + 2
        v = self.video(i)
        if v:
            return {"tipo": "video", "video": v[0]}, v[1]
        solto = self.c(j) in ("em", "no", "aos", "pra", "pro", "para") and j2 > j
        r = self.tempo(j2, solto) if self.c(j) != "de" or self.k(j2) == "tempo" else None
        if r and r[2]:
            a = {"em": "tempo", "t": r[0]}
            v = self.video(r[1])
            if v:
                a, r = {"em": "origem", "video": v[0], "s": r[0]}, (0, v[1])
            return {"tipo": "ponto", "ancora": a, "prep": j2 > j, "destino": self.c(j) in ("pra", "pro", "para")}, r[1]
        efeito = i and V.OBJETO.get(self.c(i - 1)) in ("replay", "zoom", "tremor", "lento", "transicao")
        if self.c(j) in ("do", "da") and efeito and self.k(j + 1) in ("pal",
                                                                      "aspas"):          # "replay do matei na faca"
            r = self._nome(j + 1, False)
            return r if r and r[0]["ancora"]["em"] == "fala" else None
        if self.c(j) in ("no", "na", "nos", "nas") and self.k(j + 1) in ("pal", "aspas"):
            return self._nome(j + 1, False)
        return None


def _numeros_de(t: str) -> list:
    out, a = [], ""
    for ch in t + " ":
        if ch.isdigit():
            a += ch
        elif a:
            out.append(a)
            a = ""
    return out


def ditas_existe(ctx: dict, texto: str) -> bool:
    q = busca_fala.preparar_consulta(texto)
    cru = [t for t in (busca_fala._tok(w) for w in texto.split()) if t]
    return bool(q) and any(i.achar(q) or i.achar_cru(cru) for _v, _f, i in _falas(ctx))


def ler(toks: list, ctx: dict) -> list:
    """[{"i","j","q"}]: os "quandos" da frase, na ordem."""
    return Leitor(toks, ctx).ler()
