"""Números falados em PT-BR → algarismos (para detectar valores, pop-up de dinheiro e legendas).

"quatrocentos e quatro" → 404; "mil e oito e sessenta e nove" (com contexto de dinheiro) → 1008,69 (reais e
centavos: depois de "oito", "sessenta" não pode continuar o número, então começa os centavos); "trezentos e
cacetada" → 300 (+); mistura de algarismo e palavra ("2 mil", "1 milhão"); gagueira ("mil e e oito",
"quatrocentos e / quatrocentos e quatro") não vira dois números.

Uso:
    numeros_no_texto("chegamos mil e oito e sessenta e nove", dinheiro=True) → [Numero(valor=1008.69, ...)]
    converter_palavras(palavras) → [(i0, i1, "R$ 1.008,69")] para trocar as palavras i0..i1 da legenda.
"""
import re
import unicodedata
from dataclasses import dataclass

UNID = {"zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
        "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13, "catorze": 14, "quatorze": 14,
        "quinze": 15, "dezesseis": 16, "dezasseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19}
DEZ = {"vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70, "oitenta": 80,
       "noventa": 90}
CEM = {"cem": 100, "cento": 100, "duzentos": 200, "duzentas": 200, "trezentos": 300, "trezentas": 300,
       "quatrocentos": 400, "quatrocentas": 400, "quinhentos": 500, "quinhentas": 500, "seiscentos": 600,
       "seiscentas": 600, "setecentos": 700, "setecentas": 700, "oitocentos": 800, "oitocentas": 800,
       "novecentos": 900, "novecentas": 900}
MULT = {"mil": 1000, "milhao": 1_000_000, "milhoes": 1_000_000}      # ("milão" é gíria de "mil": não converte)
VAGOS = {"cacetada", "pouco", "poucos", "tantos", "uns", "quebrado", "bolinha"}      # "trezentos e cacetada"
MOEDA = re.compile(r"^(reais|real|conto|contos|mango|mangos|mangotes|pila|pilas|paus?|r\$)$")
CONTEXTO_DINHEIRO = re.compile(r"r\$|\breais\b|\bfatur|\bganhei\b|\bganhou\b|\bdinheiro\b|\bconto\b|\bmangotes?\b|"
                               r"\bgrana\b|\bresultado\b|\bfechamento\b|\blucro\b|\bpaguei\b|\bgastei\b|\bsal[aá]rio\b",
                               re.I)


# verbo de valor logo antes do número ("chegamos mil e oito", "deu 340", "paguei trinta")
VERBO_VALOR = {"chegamos", "fechamos", "fechei", "deu", "fiz", "faturei", "ganhei", "paguei", "gastei", "custou",
               "cobrou", "cobra", "custa", "recebi", "lucrei"}


def _n(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9$]", "", t)


@dataclass
class Numero:
    valor: float
    i0: int              # índice do primeiro token
    i1: int              # índice do último token (inclusive)
    aprox: bool = False  # "e cacetada", "e poucos"
    centavos: bool = False


def _valor_token(t: str):
    """(valor, ordem) de um token numérico (palavra ou algarismo), ou None."""
    if t in UNID:
        return UNID[t], 1
    if t in DEZ:
        return DEZ[t], 10
    if t in CEM:
        return CEM[t], 100
    if re.fullmatch(r"\d{1,9}", t):
        v = int(t)
        return v, (1 if v < 10 else 10 if v < 100 else 100 if v < 1000 else 1000)
    return None


def _ler(toks: list, i: int):
    """Lê o maior número que começa em toks[i]. (valor, último índice usado, aprox) ou None."""
    total, atual, ultima, j, usado, aprox = 0, 0, 10 ** 12, i, None, False
    while j < len(toks):
        t = toks[j]
        if t == "e" and usado is not None:
            # "e" só continua se vier mais número (ou "cacetada") depois; "e e" (gagueira) vale como um "e"
            k = j + 1
            while k < len(toks) and toks[k] == "e":
                k += 1
            if k < len(toks) and toks[k] in VAGOS:
                aprox, usado, j = True, k, k + 1
                break
            if k < len(toks) and _valor_token(toks[k]) is not None:
                vt = _valor_token(toks[k])
                if vt[1] >= ultima:              # "oito e sessenta": a ordem subiu, então acabou o número
                    break
                j = k
                continue
            break
        if t in MULT:
            atual = max(atual, 1) if (atual or usado is None) else atual
            total += max(atual, 1) * MULT[t]
            atual, ultima, usado = 0, MULT[t], j
            j += 1
            continue
        vt = _valor_token(t)
        if vt is None:
            break
        v, ordem = vt
        if usado is not None and ordem >= ultima and not (j > 0 and toks[j - 1] in MULT):
            break                                # "quatrocentos quatrocentos": outro número
        if usado is not None and toks[j - 1] in MULT and ordem >= ultima:
            break
        atual += v
        ultima, usado = ordem, j
        j += 1
    if usado is None:
        return None
    return total + atual, usado, aprox


def numeros_no_texto(texto_ou_tokens, dinheiro: bool | None = None) -> list:
    """Números do texto (ou da lista de tokens), na ordem. Com dinheiro (True, ou None + contexto de dinheiro no
    próprio texto), "X e Y" com Y < 100 logo depois de um número em reais vira centavos: "mil e oito e sessenta e
    nove" → 1008,69. Repetição de gagueira ("quatrocentos e quatrocentos e quatro") fica só a última, completa."""
    if isinstance(texto_ou_tokens, str):
        toks = [_n(t) for t in re.findall(r"R\$|[\wÀ-ú$]+", texto_ou_tokens)]
        if dinheiro is None:
            dinheiro = bool(CONTEXTO_DINHEIRO.search(texto_ou_tokens))
    else:
        toks = [_n(t) for t in texto_ou_tokens]
    out, i = [], 0
    while i < len(toks):
        r = _ler(toks, i)
        if not r:
            i += 1
            continue
        v, j, aprox = r
        if j == i and toks[i] in ("um", "uma"):        # artigo ("uma viagem", "um KM"), não número
            i += 1
            continue
        n = Numero(float(v), i, j, aprox)
        # gagueira: "quatrocentos e" + "quatrocentos e quatro" → o 2º começa igual e vai além: fica o 2º
        if out and out[-1].i1 >= i - 2 and toks[out[-1].i0] == toks[i] and n.valor >= out[-1].valor \
                and not out[-1].centavos:
            out.pop()
        # centavos: "<reais> e <número < 100>" logo depois, quando a ordem subiu ("oito" → "sessenta") ou com vírgula
        ant = out[-1] if out else None
        if dinheiro and ant and not ant.centavos and not ant.aprox and not aprox and ant.valor >= 1 \
                and ant.valor == int(ant.valor) and v < 100 \
                and (toks[ant.i1 + 1:i] == ["e"] or ant.i1 == i - 1) and \
                (_valor_token(toks[i])[1] >= (_valor_token(toks[ant.i1]) or (0, 1))[1] or ant.i1 == i - 1):
            out.pop()
            n = Numero(ant.valor + v / 100, ant.i0, j, False, True)
        out.append(n)
        i = j + 1
    return out


def formatar(valor: float, dinheiro: bool = False, aprox: bool = False) -> str:
    """1008.69 → "R$ 1.008,69" (dinheiro) ou "1.008,69"; 404 → "404"; aprox → "R$ 300+"."""
    inteiro = int(valor)
    cent = int(round((valor - inteiro) * 100))
    txt = f"{inteiro:,}".replace(",", ".")
    if cent:
        txt += f",{cent:02d}"
    if dinheiro:
        txt = "R$ " + txt
    return txt + ("+" if aprox else "")


def converter_palavras(palavras: list, dinheiro: bool | None = None, so_extenso: bool = True) -> list:
    """Para a legenda: [(i0, i1, texto)] — trocar as palavras i0..i1 (índices em `palavras` [[ini, fim, palavra...]])
    pelo número em algarismos. Só onde havia número por extenso (so_extenso) e com 2+ palavras, ou valor >= 10.
    dinheiro None = decide pelo contexto (moeda logo depois ou palavra de dinheiro até 25 s antes)."""
    toks = [_n(w[2]) for w in palavras]
    sem_centavos = numeros_no_texto(toks, dinheiro=False)
    out = []
    for n in numeros_no_texto(toks, dinheiro=True if dinheiro is None else dinheiro):
        prox = toks[n.i1 + 1] if n.i1 + 1 < len(toks) else ""
        if dinheiro is None:
            t0 = float(palavras[n.i0][0])
            ctx = " ".join(str(w[2]) for w in palavras if t0 - 25 <= float(w[0]) <= t0 + 2)
            antes = set(toks[max(0, n.i0 - 3):n.i0])
            eh_dinheiro = bool(MOEDA.match(prox)) or (n.valor >= 10 and (bool(CONTEXTO_DINHEIRO.search(ctx))
                                                                       or bool(antes & VERBO_VALOR)))
        else:
            eh_dinheiro = dinheiro
        partes = [n] if (eh_dinheiro or not n.centavos) else \
            [x for x in sem_centavos if x.i0 >= n.i0 and x.i1 <= n.i1]      # sem dinheiro: "1.008" e "69"
        for x in partes:
            ws = palavras[x.i0:x.i1 + 1]
            if so_extenso and all(re.fullmatch(r"\d+", _n(w[2]) or "") for w in ws):
                continue
            if x.i1 == x.i0 and x.valor < 10:
                continue                     # "dois", "três": fica por extenso
            out.append((x.i0, x.i1, formatar(x.valor, eh_dinheiro and not MOEDA.match(prox), x.aprox)))
    return out
