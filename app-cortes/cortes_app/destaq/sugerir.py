"""Destaq Cut: "Sugerir pra mim". Lê a fala do projeto e devolve operações prontas, uma ideia por linha.

Python puro: só `numeros` e `privacidade` (também puros). O volume da voz (ctx["energia"]) é opcional; sem ele, as
ideias saem só do texto. Os gatilhos seguem os de `efeitos.py`, com três diferenças: não precisam do numpy, aguentam
90 minutos de fala e são mais exigentes (cada ideia vira uma linha que alguém vai ler: na dúvida, não sugere).

Como escolhe: junta candidatos com peso, sorteia nada (mesma entrada = mesma saída) e vai pondo o mais forte de cada
pedaço de 5 min, respeitando distância, teto e o que a pessoa já pôs ou recusou. Nunca corta.
"""
import hashlib
import math
import re
import unicodedata

from .. import numeros, privacidade

PASSO_DB = 0.05            # um valor de volume a cada 50 ms (o mesmo de pausas.PASSO)
TETO = 30                  # nunca mais que isso, nem em 90 min: revisar 30 linhas já leva uns 4 min
BLOCO_S = 300.0            # as ideias se espalham: cada 5 min tem a sua cota
INICIO_S = {"zoom": 3.0, "texto": 3.0, "meme": 6.5, "comentario": 6.5}     # o gancho fica livre
FIM_S = 2.0
ENTRE_S = 6.0              # entre o começo de duas ideias quaisquer
MESMO_S = {"zoom": 20.0, "texto": 15.0, "meme": 45.0, "comentario": 60.0}
JANELA_S, POR_JANELA = 30.0, 3
FOLGA_S = 1.5              # distância do que a pessoa pôs à mão
RECUSADO_S = 3.0           # distância do que ela já tirou
LONGO_S = 10.0             # item maior que isso (o @ no canto) só impede outro do mesmo tipo
DUR = {"zoom": 1.7, "texto": 2.5, "comentario": 2.2}
PESSOAL = "pessoal"

# o que combina com cada tipo de canal; "" = canal vazio ou desconhecido (neutro)
PERFIS = {
    "": {"meme"},
    "vlog": {"meme", "comentario"},
    "motorista": {"meme", "comentario", "corrida"},
    "games": {"meme", "comentario"},
    "podcast": set(), "receitas": set(), "fitness": set(),
}

# ------------------------------------------------------------------ gatilhos
# (frase, tipo). Só o que quase sempre é reação de verdade.
REACOES = {
    "choque": ["caraca", "caramba", "meu deus", "meu deus do ceu", "eita", "nossa senhora", "mano do ceu",
               "gente do ceu", "ce e louco",
               "voce e louco", "ce ta louco", "voce ta louco", "nao acredito", "inacreditavel",
               "surreal", "pelo amor de deus", "que susto", "olha isso"],
    "fail": ["deu ruim", "deu tudo errado", "errei", "errei tudo", "vacilei", "fiz besteira", "ferrou", "putz",
             "me ferrei", "travou tudo"],
    "vergonha": ["que vergonha", "passei vergonha", "que mico", "paguei mico"],
    "raiva": ["que raiva", "que odio", "nao aguento mais", "palhacada"],
    "vitoria": ["bati a meta", "batemos a meta", "consegui", "conseguimos", "deu certo", "ganhei", "ganhamos"],
}
# estas só valem sozinhas na frase ("consegui!", nunca "consegui dormir")
SOZINHAS = {"consegui", "conseguimos", "deu certo", "ganhei", "ganhamos", "errei", "olha isso"}
SO_ZOOM = {"olha isso"}
VOCATIVO = {"mano", "cara", "gente", "galera", "familia", "velho", "moleque"}
NEGA = {"nao", "nunca", "se", "quase", "sem", "nem", "quando"}
MOTIVO = {"choque": "reagiu com surpresa", "fail": "contou que deu errado", "vergonha": "passou vergonha",
          "raiva": "ficou com raiva", "vitoria": "comemorou"}
MOLDES = {
    "choque": ["Sério isso?", "Como assim?"], "fail": ["Quem nunca?", "Acontece..."],
    "vergonha": ["Quem nunca?", "Faz parte"], "raiva": ["Paciência..."], "vitoria": ["Mereceu!", "Isso aí!"],
    "corrida": ["Compensou?", "E aí, compensa?"],
}
# assunto sério por perto: nada de brincadeira (meme, comentário) nem de zoom na reação
SERIO = re.compile(r"^(falec\w+|velorio|enterro|enterrei|luto|cancer|tumor|suicid\w+|depressao|estupr\w+|"
                   r"abus(o|ou|ada|ado)|uti|quimio\w*|hospital|internad[oa]|aborto|"
                   r"acidente|assalt\w+|sequestr\w+|violencia|agredid\w+)$")
PARENTE = {"pai", "mae", "avo", "irmao", "irma", "filho", "filha", "tio", "tia", "primo", "prima", "amigo", "amiga",
           "marido", "esposa", "mulher", "cachorro", "cachorra", "sogro", "sogra", "vo", "emprego", "bebe"}
PERDA = {"perdi", "perdeu", "perdemos", "morreu", "morrer", "morte"}
SERIO_S = 30.0
# "!" de cumprimento ou de chamada não é ênfase
SOCIAL = {"dia", "tarde", "noite", "valeu", "obrigado", "obrigada", "tchau", "falou", "inscreve", "like", "link",
          "beijo", "galera", "pessoal", "oi", "ola", "bemvindos", "comenta", "salve", "familia"}
FORNO = {"forno", "assar", "assa", "assando", "preaquecer", "preaquecido", "temperatura"}
PREPARO = FORNO | {"geladeira", "descansar", "descansando", "cozinhar", "cozinhando", "sova", "sovar", "fogo", "ferver"}
MOEDA = re.compile(r"^(reais|real|contos?|pilas?|mangos?|mangotes?|pratas|paus?)$")
RODANDO = re.compile(r"^(rua|rod(ei|ando|ar)|trabalh\w+|dirigi\w*|online|ligado|corre)$")


# ------------------------------------------------------------------ utilidades
_CACHE: dict = {}


def _n(p) -> str:
    """Sem acento, minúscula, só letras, números e $ (com memória: a fala repete muito)."""
    p = str(p)
    v = _CACHE.get(p)
    if v is None:
        t = unicodedata.normalize("NFKD", p.lower())
        v = re.sub(r"[^a-z0-9$]", "", "".join(c for c in t if not unicodedata.combining(c)))
        if len(_CACHE) > 50000:
            _CACHE.clear()
        _CACHE[p] = v
    return v


def _f(v, padrao: float = 0.0) -> float:
    try:
        x = float(v)
        return x if math.isfinite(x) else padrao
    except (TypeError, ValueError):
        return padrao


def _sorteio(semente: str, n: int) -> int:
    return int(hashlib.sha1(semente.encode("utf-8")).hexdigest()[:8], 16) % max(1, n)


def _parou(ctx: dict) -> bool:
    c = ctx.get("cancelar")
    c = getattr(c, "is_set", c)
    return bool(callable(c) and c())


def tipo_do_canal(proj: dict, cfg: dict, opcoes: dict | None = None) -> str:
    """Tipo do canal DESTE projeto. Canal vazio, apagado ou desconhecido é neutro (nunca herda o canal padrão)."""
    cid = proj.get("canal") or ""
    canais = (cfg or {}).get("canais")
    achado = next((c for c in canais if isinstance(c, dict) and c.get("id") == cid), None) \
        if cid and isinstance(canais, list) else None
    t = (achado or {}).get("tipo") or ((opcoes or {}).get("tipo") if cid else "") or ""
    return t if t in PERFIS else ""


def teto(segundos: float) -> int:
    """Quantas ideias no máximo: 4 em 1 min, 9 em 5, 13 em 10, 22 em 30 e 30 de uma hora em diante (raiz do tempo)."""
    return min(TETO, max(1, round(4 * math.sqrt(max(segundos, 0.0) / 60.0)))) if segundos >= 8 else 0


# ------------------------------------------------------------------ o que ficou no vídeo
class _Mapa:
    """Pedaços que ficaram (sem cortes nem palavras riscadas) e onde cada instante cai no vídeo montado."""

    def __init__(self, proj: dict):
        durs = {v["id"]: _f(v.get("dur")) for v in proj.get("videos") or [] if not v.get("sumiu")}
        riscos: dict = {}
        for r in proj.get("riscos") or []:
            if r.get("ligado", True):
                riscos.setdefault(r.get("video"), []).append((_f(r.get("inicio")), _f(r.get("fim"))))
        self.pedacos: dict = {}        # video -> [[ini, fim, começo no montado]]
        self.total, ultimo = 0.0, None
        for t in proj.get("trechos") or []:
            vid = t.get("video")
            if vid not in durs:
                continue
            a, fim = max(0.0, _f(t.get("inicio"))), min(_f(t.get("fim")), durs[vid] or _f(t.get("fim")))
            for r0, r1 in sorted(riscos.get(vid, [])) + [(fim, fim)]:
                b = min(max(r0, a), fim)
                if b - a > 0.02:
                    if ultimo and ultimo[0] == vid and abs(ultimo[1][1] - a) < 0.02:
                        ultimo[1][1] = b                       # só dividido, sem cortar: é um pedaço só
                    else:
                        ultimo = (vid, [a, b, self.total])
                        self.pedacos.setdefault(vid, []).append(ultimo[1])
                    self.total += b - a
                a = max(a, min(r1, fim))

    def onde(self, vid: str, t: float) -> list:
        """Segundos do vídeo montado em que este instante aparece (mais de um se foi copiado; vazio se foi cortado)."""
        return [em + t - a for a, b, em in self.pedacos.get(vid, ()) if a <= t < b]

    def sobra(self, vid: str, t: float) -> float:
        """Quanto dá para ir em frente a partir de t sem passar por um corte."""
        return min((b - t for a, b, _ in self.pedacos.get(vid, ()) if a <= t < b), default=0.0)


class _Fala:
    """Palavras de um vídeo, prontas para procurar."""

    def __init__(self, palavras: list, ate: float, mapa: _Mapa, vid: str):
        ws = []
        for w in palavras or []:
            try:
                a, b = float(w[0]), float(w[1])
            except (TypeError, ValueError, IndexError):
                continue
            if b >= a >= 0 and b <= ate and len(w) > 2 and str(w[2]).strip():
                ws.append((a, b, str(w[2]).strip(), _f(w[3], 1.0) if len(w) > 3 else 1.0))
        ws.sort(key=lambda w: (w[0], w[1]))
        # palavra cortada ou riscada nem entra: "não" + "consegui" riscado não pode virar comemoração
        ps = sorted((a, b) for a, b, _ in mapa.pedacos.get(vid, ()))
        k, vivas = 0, []
        for w in ws:
            while k < len(ps) and ps[k][1] <= w[0]:
                k += 1
            if any(a <= w[0] < b for a, b in ps[k:k + 1]):
                vivas.append(w)
        self.ws = ws = vivas
        self.toks = [_n(w[2]) for w in ws]
        n = len(ws)
        # começo e fim de frase: pontuação ou silêncio
        self.fecha = [i + 1 >= n or ws[i][2][-1] in ".!?…" or ws[i + 1][0] - self.fim(i) > 0.5 for i in range(n)]
        self.frase, k = [], 0
        for i in range(n):
            self.frase.append(k)
            k += self.fecha[i]
        self.sensivel = privacidade.trechos_sensiveis([list(w[:3]) for w in ws]) if ws else []
        i = 0
        while i < n:                    # telefone ou documento ditado número a número
            j = i
            while j < n and (self.toks[j] in numeros.UNID or self.toks[j].isdigit() or self.toks[j] in numeros.DEZ):
                j += 1
            if j - i >= 6:
                self.sensivel.append((ws[i][0] - 0.05, ws[j - 1][1] + 0.05, PESSOAL))
            i = max(j, i + 1)
        self.serio = [ws[i][0] for i in range(n) if SERIO.match(self.toks[i])
                      or (self.toks[i] in PERDA and PARENTE & set(self.toks[max(0, i - 3):i + 4]))]

    def fim(self, i: int) -> float:
        """Fim plausível da palavra (o Whisper às vezes a estica por cima do silêncio)."""
        a, b, p, _ = self.ws[i]
        return min(b, a + max(0.5, 0.09 * len(p)))

    def privado(self, a: float, b: float) -> bool:
        return any(x < b and a < y for x, y, _ in self.sensivel)

    def eh_serio(self, t: float) -> bool:
        return any(abs(t - x) < SERIO_S for x in self.serio)

    def perto(self, i: int, antes: int, depois: int) -> set:
        return set(self.toks[max(0, i - antes):i + depois + 1])


# ------------------------------------------------------------------ dinheiro e outros números
_DEC = re.compile(r"^(?:R\$)?(\d{1,3}(?:\.\d{3})+|\d{1,6}),(\d{1,2})$", re.I)
_LIMPO = re.compile(r"^(?:R\$)?\d{1,3}(?:\.\d{3})*$|^(?:R\$)?\d{1,7}$|^R\$$", re.I)


def _num_toks(f: _Fala) -> list:
    """Palavras para o leitor de números. "11:30", "50%", "2x" e "8,50" não podem virar 1130, 50, 2 e 850."""
    out = []
    for w, t in zip(f.ws, f.toks):
        cru = w[2].strip("\"'()[]“”.,;:!?…")
        out.append(t if not any(c.isdigit() for c in cru) or _LIMPO.match(cru) else "#")
    return out


def _valor_curto(v: float, aprox: bool) -> str:
    if v >= 1_000_000 and v % 100_000 == 0:
        m = f"{v / 1_000_000:g}".replace(".", ",")
        return f"R$ {m} {'milhão' if v < 2_000_000 else 'milhões'}"
    return numeros.formatar(v, True, aprox)


def _valores(f: _Fala, corrida: bool) -> list:
    """[(i, "R$ 300", valor)] só quando a moeda foi dita. No canal de motorista vale também "deu 340", "sobrou 350"."""
    toks, ws, out = _num_toks(f), f.ws, []
    ns = numeros.numeros_no_texto(toks, dinheiro=False)
    achados = [(n.i0, n.i1, n.valor, n.aprox) for n in ns]
    for i, w in enumerate(ws):
        m = _DEC.match(w[2].strip("\"'()[]“”.;:!?…").rstrip(","))
        if m:
            achados.append((i, i, int(m[1].replace(".", "")) + int(m[2].ljust(2, "0")) / 100, False))
    achados.sort()
    pular = -1
    for k, (i0, i1, v, aprox) in enumerate(achados):
        if i0 <= pular or f.frase[i0] != f.frase[i1]:
            continue
        d = i1 + 1
        if v >= 1_000_000 and toks[d:d + 1] == ["de"]:
            d += 1
        junto = d < len(toks) and f.frase[d] == f.frase[i1]
        certo = (junto and bool(MOEDA.match(toks[d]))) or toks[i0].startswith("r$") or (i0 > 0 and toks[i0 - 1] == "r$")
        prox = achados[k + 1] if k + 1 < len(achados) else None
        if certo and junto and prox and toks[d + 1:prox[0]] == ["e"] and prox[2] < 100 and v == int(v) \
                and (f.fecha[prox[1]] or toks[prox[1] + 1:prox[1] + 2] == ["centavos"]):
            v, pular = v + prox[2] / 100, prox[1]              # "cinco reais e cinquenta"
        if not certo and corrida and v >= 10 and i0 > 0:
            unidade = toks[i1 + 1] if i1 + 1 < len(toks) and f.frase[i1 + 1] == f.frase[i1] else ""
            certo = (toks[i0 - 1] in numeros.VERBO_VALOR | {"sobrou"} and not unidade.endswith("s")
                     and unidade not in numeros.UNIDADES_NAO_DINHEIRO | {"e", "a", "ou", "por", "da", "de"}
                     and numeros.eh_dinheiro(ws[max(0, i0 - 40):i1 + 6], i0 - max(0, i0 - 40), i1 - max(0, i0 - 40), v))
        if not certo or v < 1 or v > 1e9 or min(w[3] for w in ws[i0:i1 + 1]) < 0.5:
            continue
        antes = toks[max(0, i0 - 2):i0]
        if antes[-1:] in (["cada"], ["por"]) or "nem" in antes or "entre" in antes:
            continue                                           # "de cada cem reais", "nem por mil reais"
        txt = _valor_curto(v, aprox)
        if antes[-1:] == ["de"] and antes[0] in ("menos", "mais"):
            txt = f"{antes[0]} de {txt}".upper()
        elif {"km", "quilometro"} & set(toks[d + 1:d + 4]) and v < 20 and corrida:
            txt += "/km"                                       # "dois reais o quilômetro"
        out.append((i0, txt, v))
    # dois valores colados ("era 300, deu 340 reais"): fica o último, que costuma ser o desfecho
    return [x for k, x in enumerate(out) if k + 1 >= len(out) or ws[out[k + 1][0]][0] - ws[x[0]][0] >= 4.0]


def _medidas(f: _Fala, corrida: bool) -> list:
    """[(i, texto, motivo)]: distância, horas e corridas (canal de motorista); forno e preparo (qualquer um)."""
    out, toks = [], _num_toks(f)
    for x in numeros.numeros_no_texto(toks, dinheiro=False):
        i0, i1, v = x.i0, x.i1, int(x.valor)
        d = i1 + 1
        if x.valor != v or x.aprox or d >= len(toks) or f.frase[d] != f.frase[i0]:
            continue
        un, antes = toks[d], (toks[i0 - 1] if i0 else "")
        if min(w[3] for w in f.ws[i0:i1 + 1]) < 0.5 or toks[d + 1:d + 2] == ["atras"]:
            continue
        if corrida and un in ("km", "kms", "quilometro", "quilometros") and 10 <= v <= 2000 \
                and antes not in ("a", "de", "por"):
            out.append((i0, f"{v} KM", "falou a distância"))
        elif corrida and un in ("corridas", "viagens") and 5 <= v <= 80:
            out.append((i0, f"{v} {un.upper()}", "falou quantas corridas"))
        elif corrida and un == "horas" and 3 <= v <= 24 and antes not in ("as", "sao", "das", "ate", "pelas", "umas") \
                and toks[d + 1:d + 2] != ["da"] and any(RODANDO.match(t) for t in f.perto(i0, 6, 8)):
            out.append((i0, f"{v} HORAS", "falou quanto tempo rodou"))
        elif un in ("graus", "grau") and 100 <= v <= 300 and FORNO & f.perto(i0, 12, 8):
            out.append((i0, f"{v} °C", "falou a temperatura do forno"))
        elif un in ("minutos", "horas") and 1 <= v <= 240 and PREPARO & f.perto(i0, 5, 5):
            out.append((i0, f"{v} {'MIN' if un == 'minutos' else 'HORAS'}", "falou o tempo de preparo"))
    return out


# ------------------------------------------------------------------ reações, voz e pausas
def _tabela() -> dict:
    out: dict = {}
    for tipo, frases in REACOES.items():
        for fr in frases:
            p = fr.split()
            out.setdefault(p[0], []).append((p, fr, tipo))
    for v in out.values():
        v.sort(key=lambda x: -len(x[0]))
    return out


_TABELA = _tabela()


def _reacoes(f: _Fala) -> list:
    """[(i0, i1, tipo, frase)] das falas que são reação. Pergunta, negação e "não acredito em..." não contam."""
    out, i, toks = [], 0, f.toks
    while i < len(toks):
        achou = next((x for x in _TABELA.get(toks[i], ()) if toks[i:i + len(x[0])] == x[0]), None)
        j = i + len(achou[0]) - 1 if achou else i
        if achou and f.frase[i] == f.frase[j]:
            _, fr, tipo = achou
            ini = i
            while ini > 0 and f.frase[ini - 1] == f.frase[i]:
                ini -= 1
            resto = []
            for k in range(j + 1, min(j + 4, len(toks))):
                if f.frase[k] != f.frase[j]:
                    break
                resto.append(toks[k])
            depois = resto[0] if resto else ""
            fim = next((k for k in range(j, len(toks)) if f.fecha[k]), j)
            serve = not (NEGA & set(toks[max(ini, i - 3):i])) and not f.ws[fim][2].endswith("?")
            if fr == "nao acredito" and depois in ("em", "no", "na", "nisso", "nesse", "nessa", "muito", "nele"):
                serve = False
            if fr in SOZINHAS and depois and depois != toks[i] and depois not in VOCATIVO:
                serve = False
            if serve:
                out.append((i, j, tipo, fr))
            i = j + 1
        else:
            i += 1
    return out


def _exclamacoes(f: _Fala) -> list:
    """Frases curtas terminadas em "!", fora cumprimento e chamada para o canal."""
    out, ini = [], 0
    for i in range(len(f.ws)):
        if f.fecha[i]:
            if f.ws[i][2].endswith("!") and 2 <= i - ini + 1 <= 6 and not SOCIAL & set(f.toks[ini:i + 1]):
                out.append(ini)
            ini = i + 1
    return out


def _picos(f: _Fala, db) -> list:
    """[(i, peso)] das palavras ditas bem mais alto que as vizinhas (5 s para cada lado); mesma regra de
    efeitos.picos_de_voz, sem numpy e sem comparar todas com todas."""
    try:
        db = [float(x) for x in (db.tolist() if hasattr(db, "tolist") else db or [])]
    except (TypeError, ValueError):
        return []
    if not db or len(f.ws) < 4:
        return []
    nv = []
    for a, b, _, _ in f.ws:
        i0 = int(a / PASSO_DB)
        nv.append(max(db[i0:max(int(min(b, a + 0.35) / PASSO_DB) + 1, i0 + 1)], default=None))
    out, j0, j1 = [], 0, 0
    for k, (a, _, _, _) in enumerate(f.ws):
        while f.ws[j0][0] < a - 5.0:
            j0 += 1
        while j1 < len(f.ws) and f.ws[j1][0] <= a + 5.0:
            j1 += 1
        if nv[k] is None or not math.isfinite(nv[k]) or len(f.toks[k]) < 3:
            continue
        viz = sorted(x for j, x in enumerate(nv[j0:j1], j0) if j != k and x is not None and math.isfinite(x))
        if len(viz) >= 3:
            acima = nv[k] - (viz[(len(viz) - 1) // 2] + viz[len(viz) // 2]) / 2
            if acima >= 3.0:
                out.append((k, 2.0 if acima >= 6.0 else 1.5))
    return out


def _pausas(falas: dict, minimo: float, vel: float) -> str | None:
    """Motivo para acelerar as pausas, ou None. Vídeo com muito silêncio comprido (mão na massa, paisagem) não: ali o
    silêncio é a cena."""
    n, soma, mudo, falado = 0, 0.0, 0.0, 0.0
    for f in falas.values():
        for i in range(len(f.ws) - 1):
            vao = f.ws[i + 1][0] - f.fim(i)
            if not f.junto[i]:
                continue
            falado += f.ws[i + 1][0] - f.ws[i][0]
            if vao > 8.0:
                mudo += vao
            elif vao >= minimo:
                n, soma = n + 1, soma + vao
    ganho = soma * (1 - 1 / max(vel, 1.0))
    if n < 6 or falado <= 0 or n / (falado / 60.0) < 3 or ganho < 5 or mudo > 0.2 * falado:
        return None
    quanto = f"{round(ganho)} segundos" if ganho < 90 else f"{round(ganho / 60)} minutos"
    return f"achei {n} pausas na fala; passando rápido, o vídeo fica uns {quanto} menor"


# ------------------------------------------------------------------ candidatos
def _candidatos(vid: str, f: _Fala, db, perfil: set, longo: bool) -> list:
    """[{k, peso, video, ini, fim, motivo, ...}]. k: zoom | texto | meme | comentario."""
    out = []

    def por(k, peso, t, motivo, **extra):
        out.append({"k": k, "peso": peso, "video": vid, "ini": t, "motivo": motivo, **extra})

    corrida = "corrida" in perfil
    for i, txt, v in _valores(f, corrida):
        t, peso = f.ws[i][0], 3.0 if v >= 50 else 2.7 if v >= 10 else 2.3
        por("texto", peso, t, "falou de dinheiro", texto=txt, estilo="dinheiro")
        if corrida and any(x in ("corrida", "viagem", "tocou", "aceitei") and abs(w[0] - t) < 5
                           for w, x in zip(f.ws[max(0, i - 12):i + 10], f.toks[max(0, i - 12):i + 10])):
            por("comentario", 1.9, t + 1.2, "falou quanto pagou a corrida", molde="corrida")
    for i, txt, motivo in _medidas(f, corrida):
        por("texto", 2.4, f.ws[i][0], motivo, texto=txt, estilo="contorno")
    for i, j, tipo, fr in _reacoes(f):
        t, fim = f.ws[i][0], f.fim(j)
        if f.eh_serio(t):
            continue
        por("zoom", 2.2, t - 0.1, MOTIVO[tipo])
        # brincadeira só quando a reação fecha a frase ("não acredito."); "caraca, tô cansado" pede no máximo o zoom
        solta = f.fecha[j] or (j + 1 < len(f.ws) and f.toks[j + 1] in VOCATIVO and f.fecha[j + 1])
        if fr in SO_ZOOM or not solta:
            continue
        if "meme" in perfil:
            vao = f.ws[j + 1][0] - fim if j + 1 < len(f.ws) else 0.0
            por("meme", 2.6 if vao >= 0.6 else 2.3, fim + 0.05, MOTIVO[tipo], etiqueta=tipo, vao=vao)
        if "comentario" in perfil:
            por("comentario", 2.25, fim + 0.25, MOTIVO[tipo], molde=tipo)
    for i, peso in _picos(f, db):
        por("zoom", peso, f.ws[i][0] - 0.1, "falou mais alto")
    if not longo:                       # em vídeo comprido, só ideia forte
        for i in _exclamacoes(f):
            if not f.eh_serio(f.ws[i][0]):
                por("zoom", 1.0, f.ws[i][0] - 0.1, "falou com empolgação")
    return [c for c in out if not f.privado(c["ini"], c["ini"] + 1.0)]


# ------------------------------------------------------------------ o que já existe ou foi recusado
TROCA_TEMPO = {"velocidade", "congelar", "replay", "raiva", "continua", "transicao"}


def _tipo_do_item(i: dict) -> str:
    if i.get("tipo") == "zoom":
        return "zoom"
    if i.get("tipo") == "midia" or i.get("faixa") == "midia":
        return "meme"
    if i.get("tipo") == "texto" or i.get("faixa") == "texto":
        return "comentario" if i.get("texto") in {m for ms in MOLDES.values() for m in ms} else "texto"
    return "efeito"


class _Ocupado:
    """Tudo o que uma ideia nova precisa respeitar. As regras só apertam conforme entram ideias; por isso rodar de novo
    com as ideias já no projeto não acrescenta nada."""

    def __init__(self, proj: dict, mapa: _Mapa, limite: int):
        self.mapa, self.limite = mapa, limite
        self.fixos, self.recusados, self.mudos, self.sem_legenda = [], [], [], []
        self.postos, self.textos, self.refs = [], set(), set()       # postos: [(k, [posições])]
        self.contagem = {"zoom": 0, "texto": 0, "meme": 0, "comentario": 0}
        self.blocos: dict = {}
        blocos = max(1, math.ceil(mapa.total / BLOCO_S))
        self.cota = math.ceil(limite / blocos) + (blocos < 6)      # vídeo comprido: cota justa, para chegar ao fim
        for i in proj.get("itens") or []:
            k, a = _tipo_do_item(i), _f(i.get("inicio"))
            b = max(_f(i.get("fim"), a), a)
            self.fixos.append((i.get("video"), a, b, k, str(i.get("tipo") or "")))
            self._lembrar(i)
            pos = mapa.onde(i.get("video"), a)
            if pos and b - a <= LONGO_S:
                self.postos.append((k, pos))
            if i.get("por") == "sugestao":
                self._contar(k, pos)
        for p in proj.get("pedidos") or []:
            for o in p.get("ops") or []:
                if isinstance(o, dict) and "sugestao" in (p.get("por"), o.get("por")) and o.get("inicio") is not None:
                    self.recusados.append((o.get("video"), _f(o["inicio"])))      # está no projeto ou foi tirada
                    self._lembrar(o)
        for v in proj.get("volumes") or []:
            if _f(v.get("ganho_db")) <= -40:
                self.mudos.append((v.get("video"), _f(v.get("inicio")), _f(v.get("fim"))))
        for v in (proj.get("legenda") or {}).get("esconder") or []:
            if v.get("ligado", True):
                self.sem_legenda.append((v.get("video"), _f(v.get("inicio")), _f(v.get("fim"))))

    def _lembrar(self, x: dict):
        if x.get("texto"):
            self.textos.add(_n(x["texto"]))
        if x.get("ref"):
            self.refs.add(str(x["ref"]))

    def _contar(self, k: str, pos: list):
        self.contagem[k] = self.contagem.get(k, 0) + 1
        if pos:
            b = int(pos[0] // BLOCO_S)
            self.blocos[b] = self.blocos.get(b, 0) + 1

    def cheio(self) -> bool:
        return sum(self.contagem.values()) >= self.limite

    def cabe(self, c: dict, pos: list) -> bool:
        k, vid, a, b = c["k"], c["video"], c["ini"], c["fim"]
        maximo = {"zoom": math.ceil(self.limite * 0.5), "texto": math.ceil(self.limite * 0.5),
                  "meme": min(6, max(1, self.limite // 4)), "comentario": min(4, max(1, self.limite // 5))}[k]
        if self.cheio() or self.contagem[k] >= maximo or self.blocos.get(int(pos[0] // BLOCO_S), 0) >= self.cota:
            return False
        if min(pos) < INICIO_S[k] or max(pos) + (b - a) > self.mapa.total - FIM_S:
            return False
        for v, x, y, kx, tipo in self.fixos:
            if v == vid and x - FOLGA_S < b and a < y + FOLGA_S:
                longo = y - x > LONGO_S and tipo not in TROCA_TEMPO
                if not longo or kx == k or {kx, k} == {"texto", "comentario"}:
                    return False
        if any(v == vid and abs(a - t) < RECUSADO_S for v, t in self.recusados):
            return False
        if any(v == vid and x < b and a < y for v, x, y in self.mudos + (self.sem_legenda if k == "texto" else [])):
            return False
        perto = []
        for kx, ps in self.postos:
            dist = min(abs(p - q) for p in pos for q in ps)
            igual = kx == k or {kx, k} == {"texto", "comentario"}
            if dist < (MESMO_S["texto"] if igual and kx != k else MESMO_S[k] if igual else ENTRE_S):
                return False
            if dist < JANELA_S:
                perto += ps
        for p in pos:
            todos = sorted(set(perto) | {p})
            if any(sum(1 for y in todos if x <= y < x + JANELA_S) > POR_JANELA for x in todos if x <= p):
                return False
        return True

    def por(self, c: dict, pos: list):
        self.postos.append((c["k"], pos))
        self._contar(c["k"], pos)
        self._lembrar(c)


# ------------------------------------------------------------------ memes e textos prontos
class _Acervo:
    """Memes que JÁ estão neste PC, uma busca por assunto. Sem acervo (ou com erro nele), não sugere meme."""

    def __init__(self, buscar):
        self.buscar, self.memoria = buscar if callable(buscar) else None, {}

    def achar(self, etiqueta: str, vao: float, usados: set) -> dict | None:
        """Com pausa depois da fala, serve som ou imagem; sem pausa, só som curtinho (não tapa a fala seguinte)."""
        if self.buscar is None:
            return None
        if etiqueta not in self.memoria:
            try:
                r = self.buscar(etiqueta, None, tuple(sorted(usados)), 12) or {}
                self.memoria[etiqueta] = [
                    o for o in r.get("opcoes") or [] if isinstance(o, dict) and o.get("ref")
                    and o.get("origem") == "meme" and o.get("midia") in ("som", "video", "imagem")]
            except Exception:  # noqa: BLE001  (o acervo é um extra)
                self.memoria[etiqueta] = []
        for o in self.memoria[etiqueta]:
            dur = _f(o.get("dur")) or (1.5 if o["midia"] == "imagem" else 0.0)
            if str(o["ref"]) in usados or dur <= 0:
                continue
            if vao >= 0.6 and (o["midia"] == "som" or vao >= 1.2):
                return dict(o, dur=min(dur, vao + 0.8, 3.0))
            if o["midia"] == "som" and dur <= 2.0:
                return dict(o, dur=dur)
        return None


def _completar(c: dict, oc: _Ocupado, acervo: _Acervo, mapa: _Mapa, semente: str, vao_vale: bool) -> bool:
    """Acerta o fim, o texto e o arquivo da ideia. False = não serve."""
    k = c["k"]
    dur = DUR.get(k, 0.0)
    if k == "meme":
        o = acervo.achar(c["etiqueta"], c["vao"] if vao_vale else 0.0, oc.refs)
        if not o:
            return False
        c.update(origem=o["origem"], ref=str(o["ref"]), midia=o["midia"], nome=str(o.get("nome") or ""))
        dur = o["dur"]
    elif k == "comentario":
        livres = [m for m in MOLDES[c["molde"]] if _n(m) not in oc.textos]
        if not livres:
            return False
        c["texto"] = livres[_sorteio(f"{semente}|{c['molde']}", len(livres))]
        c["estilo"] = "tarja"
    elif k == "texto" and _n(c["texto"]) in oc.textos:
        return False                                          # o mesmo valor de novo cansa
    c["ini"] = round(c["ini"], 2)
    dur = min(dur, mapa.sobra(c["video"], c["ini"]))
    c["fim"] = math.floor((c["ini"] + dur) * 100 + 1e-6) / 100
    return c["fim"] - c["ini"] >= (0.3 if k == "meme" else 1.2)


def _operacao(c: dict, grupo: str) -> dict:
    k = c["k"]
    op = {"op": {"zoom": "efeito.inserir", "meme": "midia.inserir"}.get(k, "texto.inserir"),
          "video": c["video"], "inicio": c["ini"], "fim": c["fim"]}
    if k == "zoom":
        op.update(tipo="zoom", intensidade="suave", fica=False)
    elif k == "meme":
        op.update({x: c[x] for x in ("origem", "ref", "midia", "nome")}, pos={"modo": "auto"})
    else:
        op.update(texto=c["texto"], estilo=c["estilo"], pos={"modo": "alta"}, animacao="pop")
    return {**op, "por": "sugestao", "motivo": c["motivo"], "grupo": grupo}


# ------------------------------------------------------------------ o que o app chama
def _ler_falas(ctx: dict, mapa: _Mapa) -> dict:
    out = {}
    for vid, d in (ctx.get("falas") or {}).items():
        if vid not in mapa.pedacos or not isinstance(d, dict) or not d.get("palavras"):
            continue
        ate = _f(d.get("ate_s"), 0.0) - 3.0 if d.get("estado") == "ouvindo" else math.inf  # a ponta ainda muda
        f = _Fala(d["palavras"], ate, mapa, vid)
        # vizinhas sem corte no meio (para não contar como pausa o que já foi tirado)
        f.junto = [mapa.sobra(vid, f.ws[i][0]) > f.ws[i + 1][0] - f.ws[i][0] for i in range(len(f.ws) - 1)]
        out[vid] = f
    return out


def sugerir(ctx: dict, cfg: dict | None = None) -> list:
    """Ideias prontas para o projeto: [operação + por, motivo, grupo], com as pausas primeiro e o resto na ordem do
    vídeo. ctx é o do intérprete, com "energia" {video: dB a cada 50 ms}, "buscar_acervo" e "cancelar" opcionais."""
    proj = ctx.get("projeto") or {}
    mapa = _Mapa(proj)
    limite = teto(mapa.total)
    if not limite or _parou(ctx):
        return []
    falas = _ler_falas(ctx, mapa)
    perfil = PERFIS[tipo_do_canal(proj, cfg or {}, ctx.get("opcoes_canal"))]
    grupo = f"sg{int(_f((proj.get('prox') or {}).get('n'), 1))}"

    pausas, regra = proj.get("pausas") or {}, None
    jeito = pausas.get("jeito") or "manter"
    mexeu = any(isinstance(o, dict) and o.get("op") == "pausas.definir"
                for p in proj.get("pedidos") or [] for o in p.get("ops") or [])
    ouvindo = any((d or {}).get("estado") == "ouvindo" for d in (ctx.get("falas") or {}).values())
    if jeito == "manter" and not mexeu and not ouvindo:
        vel, minimo = max(_f(pausas.get("velocidade"), 3.0), 1.5), _f(pausas.get("minimo_s"), 0.7) or 0.7
        motivo = _pausas(falas, minimo, vel)
        if motivo:
            regra = {"op": "pausas.definir", "jeito": "acelerar", "velocidade": vel, "minimo_s": minimo,
                     "por": "sugestao", "motivo": motivo, "grupo": grupo}

    cands = []
    for vid in sorted(falas):
        if _parou(ctx):
            return []
        cands += _candidatos(vid, falas[vid], (ctx.get("energia") or {}).get(vid), perfil, mapa.total > 900)
    # o mais forte de cada 5 min primeiro, depois o segundo de cada um...: as ideias não se juntam no começo
    blocos: dict = {}
    for c in cands:
        c["ini"] = max(0.0, c["ini"])
        c["pos"] = mapa.onde(c["video"], c["ini"]) or mapa.onde(c["video"], c["ini"] + 0.1)
        if c["pos"]:
            blocos.setdefault(int(c["pos"][0] // BLOCO_S), []).append(c)
    fila = []
    for b in sorted(blocos):
        ordenado = sorted(blocos[b], key=lambda c: (-c["peso"], c["pos"][0], c["k"]))
        # empate de peso: os blocos se alternam pelo vídeo inteiro (o teto não pode acabar antes do fim do vídeo)
        fila += [(n, -c["peso"], b * 0.618034 % 1.0, b, c) for n, c in enumerate(ordenado)]
    fila.sort(key=lambda x: x[:4])

    oc, acervo = _Ocupado(proj, mapa, limite), _Acervo(ctx.get("buscar_acervo"))
    vao_vale, escolhidas = jeito == "manter" and regra is None, []
    for n, (_, _, _, _, c) in enumerate(fila):
        if oc.cheio() or (n % 200 == 0 and _parou(ctx)):
            break
        if not mapa.onde(c["video"], round(c["ini"], 2)):
            c["ini"] += 0.1                                    # a folga de antes da palavra caiu num corte
        if not _completar(c, oc, acervo, mapa, str(proj.get("id") or ""), vao_vale):
            continue
        pos = mapa.onde(c["video"], c["ini"])
        if pos and oc.cabe(c, pos):
            oc.por(c, pos)
            escolhidas.append((pos[0], c))
    if _parou(ctx):
        return []
    escolhidas.sort(key=lambda x: x[0])
    return ([regra] if regra else []) + [_operacao(c, grupo) for _, c in escolhidas]


def resumo(ops: list, ctx: dict) -> str:
    """Uma frase curta para o chat."""
    n = len(ops or [])
    falas = [d for d in ((ctx or {}).get("falas") or {}).values() if isinstance(d, dict)]
    ouvindo = any(d.get("estado") == "ouvindo" for d in falas)
    resto = " Ainda estou ouvindo o resto; depois peça de novo." if ouvindo else ""
    if n:
        frase = "Coloquei 1 ideia. Tire se não gostar." if n == 1 else f"Coloquei {n} ideias. Tire as que não gostar."
        return frase + resto
    if ouvindo:
        return "Ainda estou ouvindo o vídeo. Peça de novo daqui a pouco."
    if not any(d.get("palavras") for d in falas):
        return "Não achei fala neste vídeo, então não coloquei nada. Diga o que você quer, por exemplo: \"zoom aqui\"."
    itens = ((ctx or {}).get("projeto") or {}).get("itens") or []
    if any(i.get("por") == "sugestao" for i in itens):
        return "Não tenho mais ideias para este vídeo. As que eu coloquei continuam aí."
    return "Não achei um momento que pedisse algo a mais. Diga o que você quer que eu faço."
