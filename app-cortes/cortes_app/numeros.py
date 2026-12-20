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


# FONTE ÚNICA (legendas.py importa): palavra logo depois do número que diz que ele NÃO é dinheiro
UNIDADES_NAO_DINHEIRO = {"hora", "horas", "h", "km", "kms", "quilometro", "quilometros", "minuto", "minutos", "min",
                         "dia", "dias", "corrida", "corridas", "viagem", "viagens", "vez", "vezes", "ano", "anos",
                         "mes", "meses", "semana", "semanas", "segundo", "segundos", "metro", "metros", "litro",
                         "litros", "pessoa", "pessoas", "passageiro", "passageiros", "por", "porcento", "graus",
                         "quilos", "kg", "km/h", "voltas", "pontos", "gols", "anos", "vidas", "fases", "inscritos",
                         "seguidores", "views", "likes", "mil/h"}
# hora logo depois ("onze E MEIA", "dez e quinze DA MANHÃ", "duas HORAS", "EM PONTO") ou antes ("SÃO onze", "ÀS dez")
HORA_DEPOIS = re.compile(r"^(e meia|e quinze|e trinta|e pouco|horas?|h|da (manha|tarde|noite|madrugada)|"
                         r"de (manha|tarde|noite)|em ponto)\b")
HORA_ANTES = {"sao", "as", "meiodia", "meianoite", "ate", "desde"}
ANO_ANTES = {"em", "no", "desde"}


# verbo de valor logo antes do número ("chegamos mil e oito", "deu 340", "paguei trinta")
VERBO_VALOR = {"chegamos", "fechamos", "fechei", "deu", "fiz", "faturei", "ganhei", "paguei", "gastei", "custou",
               "cobrou", "cobra", "custa", "recebi", "lucrei", "faturamos", "ganhamos", "tirei", "tiramos", "faturou",
               "ganhou", "pagou", "gastou", "rendeu"}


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
    """(valor, ordem) de um token numérico (palavra ou algarismo), ou None. "R$50" vale 50."""
    if t.startswith("r$") and len(t) > 2:
        t = t[2:]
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
            if t != "mil" and usado is None:
                break                            # "a milhão", "no milhão": gíria (só vira número com número antes)
            if usado is not None and toks[j - 1] in MULT and MULT[toks[j - 1]] >= MULT[t]:
                break                            # "mil mil": repetição, não 1 milhão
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


def _toks(palavras: list) -> list:
    return [_n(w[2] if isinstance(w, (list, tuple)) else w) for w in palavras]


def _contexto_hora(toks: list, i0: int, i1: int) -> bool:
    antes = toks[i0 - 1] if i0 > 0 else ""
    if antes in ("sao", "as", "meiodia", "meianoite") or (antes == "e" and i0 > 1 and toks[i0 - 2] in ("meiodia",)):
        return True
    return bool(HORA_DEPOIS.match(" ".join(toks[i1 + 1:i1 + 3])))


# o que vem antes de "de/do" e faz o número ser VALOR ("conta de dois mil", "multa de dois mil e vinte")
_SUBST_VALOR = {"conta", "corrida", "multa", "viagem", "gasto", "salario", "aluguel", "parcela", "prestacao", "boleto",
                "fatura", "faturamento", "lucro", "gorjeta", "preco", "valor", "divida", "meta", "total", "pix",
                "transferencia", "deposito", "saque", "conserto", "pneu", "oleo", "revisao", "semana", "mes", "dia"}
_CONTEXTO_ANO = {"carro", "modelo", "ano", "moto", "placa", "ipva", "licenciamento", "fabricacao", "versao", "safra",
                 "nasci", "nasceu", "formei", "casei"}
# palavra de valor por perto: vence o ano ("a meta de dois mil e quinhentos", "fechei o mês com dois mil e cinquenta",
# "comprei um celular de dois mil", "no total deu…")
_VALOR_PERTO = {"meta", "fechei", "fechamos", "fechou", "comprei", "comprou", "paguei", "pagou", "faturei", "faturamos",
                "ganhei", "ganhamos", "gastei", "deu", "custou", "custa", "total", "resultado", "conta", "preco", "valor",
                "lucro", "salario", "aluguel", "multa", "parcela"}


def _eh_ano(toks: list, i0: int, valor: float, i1: int | None = None) -> bool:
    """Ano, não dinheiro (um ano nunca leva ponto de milhar):
    - "em/no/desde/de/do" logo antes de 1950–2099, sem moeda logo depois e sem verbo de valor/substantivo de valor
      colado antes da preposição ("ganhei muito dinheiro em dois mil e vinte" é ano; "uma conta de dois mil" é valor);
    - contexto de carro/data por perto ("o carro é dois mil e quinze", "IPVA de dois mil e vinte e quatro");
    - "ano" logo depois.
    Verbo de valor colado no número ("faturei dois mil e cinquenta", "paguei dois mil e cem") é valor."""
    if not (1950 <= valor <= 2099) or valor != int(valor):
        return False
    antes = toks[i0 - 1] if i0 > 0 else ""
    antes2 = toks[i0 - 2] if i0 > 1 else ""
    depois = toks[i1 + 1] if i1 is not None and i1 + 1 < len(toks) else ""
    if MOEDA.match(depois) or antes in VERBO_VALOR:
        return False
    if antes not in ("em", "no", "desde", "ate") and set(toks[max(0, i0 - 6):i0]) & _VALOR_PERTO \
            and not (set(toks[max(0, i0 - 3):i0]) & {"carro", "modelo", "moto", "placa", "ipva", "licenciamento"}):
        return False                   # valor por perto ("meta de", "fechei … com", "comprei … de"): é dinheiro
    if depois in ("ano", "anos") or toks[max(0, i0 - 2):i0] == ["ano", "de"]:
        return True
    if set(toks[max(0, i0 - 5):i0]) & _CONTEXTO_ANO:
        return True
    if antes in ("em", "no", "desde", "ate"):
        return antes2 not in VERBO_VALOR
    if antes in ("de", "do"):
        return antes2 not in _SUBST_VALOR and antes2 not in VERBO_VALOR
    return False


_VALOR_JANELA = {"meta", "comprei", "comprou", "comprar"}   # "a meta de dois mil e quinhentos", "comprei um celular de…"


def eh_dinheiro(palavras: list, i0: int, i1: int, valor: float | None = None) -> bool:
    """As palavras i0..i1 (um número) são um valor em dinheiro? Moeda logo depois ("trinta reais") ou "R$" antes:
    sim. Unidade depois ("duzentos quilômetros", "vinte e cinco corridas", "quarenta minutos", "cem por cento"),
    hora ("onze e meia", "são dez", "da manhã") ou ano ("em dois mil e vinte e seis"): não. Sem nenhum dos dois,
    vale o contexto: verbo de valor até 3 palavras antes ("deu", "paguei", "chegamos") ou palavra de dinheiro até
    25 s antes, e só a partir de 10. Fonte única para a legenda e o pop-up."""
    toks = _toks(palavras)
    if not (0 <= i0 <= i1 < len(toks)):
        return False
    prox = toks[i1 + 1] if i1 + 1 < len(toks) else ""
    if MOEDA.match(prox) or toks[i0].startswith("r$") or (i0 > 0 and toks[i0 - 1] == "r$"):
        return True
    if prox in UNIDADES_NAO_DINHEIRO or _contexto_hora(toks, i0, i1):
        return False
    if valor is None:
        ns = numeros_no_texto(toks[i0:i1 + 1], dinheiro=True)
        valor = ns[0].valor if ns else 0.0
    if valor < 10 or _eh_ano(toks, i0, valor, i1):
        return False
    if set(toks[max(0, i0 - 6):i0]) & (VERBO_VALOR | _VALOR_JANELA):  # "fechei o mês de novembro com dois mil…"
        return True
    try:
        t0 = float(palavras[i0][0])
        ctx = " ".join(str(w[2]) for w in palavras if t0 - 25 <= float(w[0]) <= t0 + 2)
    except (TypeError, ValueError, IndexError):
        ctx = " ".join(str(w) for w in palavras[max(0, i0 - 20):i1 + 3])
    return bool(CONTEXTO_DINHEIRO.search(ctx))


def converter_palavras(palavras: list, dinheiro: bool | None = None, so_extenso: bool = True,
                       hora_algarismo: bool = False) -> list:
    """Para a legenda: [(i0, i1, texto)] — trocar as palavras i0..i1 (índices em `palavras` [[ini, fim, palavra...]])
    pelo número em algarismos. Só onde havia número por extenso (so_extenso) e com 2+ palavras, ou valor >= 10.
    dinheiro None = decide por `eh_dinheiro`. "cem por cento" → "100%"; ano → "2026" (sem ponto); hora ("onze e
    meia", "às dez") fica por extenso.
    hora_algarismo (opção do canal, 1.6.3): a hora vira "11:30"/"10h" e 2 a 9 viram algarismo quando contam alguma
    coisa ("três corridas" → "3 corridas"); veja `_horas_algarismo` e `_pequeno_conta`."""
    toks = _toks(palavras)
    out, usados = [], set()
    leitura = toks
    if hora_algarismo:
        for i0, i1, txt in _horas_algarismo(palavras, toks):
            out.append((i0, i1, txt))
            usados.update(range(i0, i1 + 1))
        # a hora já trocada não entra na leitura dos números ("às dez. Três corridas" não vira "13")
        leitura = ["" if k in usados else t for k, t in enumerate(toks)]
    sem_centavos = numeros_no_texto(leitura, dinheiro=False)
    for n in numeros_no_texto(leitura, dinheiro=True if dinheiro is None else dinheiro):
        if usados & set(range(n.i0, n.i1 + 1)):
            continue
        prox = toks[n.i1 + 1] if n.i1 + 1 < len(toks) else ""
        # "cem por cento" / "50 porcento" → "100%"
        if toks[n.i1 + 1:n.i1 + 3] == ["por", "cento"] or prox == "porcento":
            fim = n.i1 + (2 if prox == "por" else 1)
            base = next((x for x in sem_centavos if x.i0 == n.i0), n)
            out.append((n.i0, fim, formatar(base.valor) + "%"))
            usados.update(range(n.i0, fim + 1))
            continue
        if _contexto_hora(toks, n.i0, n.i1) and not (hora_algarismo and (prox in _HORA_PALAVRA or _contavel(prox))):
            continue                             # hora: fica por extenso ("onze e meia"); com a opção, "doze horas"
            #                                      sem relógio é duração e vira "12 horas"; "as duas corridas", 2
        eh_d = eh_dinheiro(palavras, n.i0, n.i1, n.valor) if dinheiro is None else dinheiro
        partes = [n] if (eh_d or not n.centavos) else \
            [x for x in sem_centavos if x.i0 >= n.i0 and x.i1 <= n.i1]      # sem dinheiro: "1.008" e "69"
        for x in partes:
            ws = palavras[x.i0:x.i1 + 1]
            if so_extenso and all(re.fullmatch(r"(r\$)?\d+", _n(w[2]) or "") for w in ws):
                continue
            if x.i1 == x.i0 and x.valor < 10 and not (hora_algarismo and _pequeno_conta(palavras, toks, x.i0)):
                continue                     # "dois", "três": fica por extenso (com a opção, "três corridas": 3)
            if not eh_d and _eh_ano(toks, x.i0, x.valor, x.i1):
                out.append((x.i0, x.i1, str(int(x.valor))))          # "dois mil e vinte e seis" → "2026"
                continue
            ja_tem_rs = x.i0 > 0 and toks[x.i0 - 1] == "r$"            # "R$ 50 e vinte e cinco": o "R$" já está lá
            out.append((x.i0, x.i1, formatar(x.valor, eh_d and not MOEDA.match(prox) and not ja_tem_rs, x.aprox)))
    if hora_algarismo:
        # "dois ou três corridas" / "duas a três horas": o primeiro acompanha o segundo ("2 ou 3 corridas")
        inicios = {a for a, b, _ in out}
        for k, t in enumerate(toks):
            if t in _PEQUENOS and t != "zero" and k not in inicios and k not in usados and k + 2 < len(toks) \
                    and toks[k + 1] in ("ou", "a") and k + 2 in inicios and toks[k + 2] in _PEQUENOS \
                    and not _tem_pont(palavras, k) and not re.fullmatch(r"\d+", t):
                out.append((k, k, str(UNID[t])))
        out.sort()
    return out


# ---------------------------------------------------------------------------------------------------------------
# 1.6.3: opção do canal "Hora e números em algarismo" (`hora_algarismo`, aprovada em 20/12). Desligada, nada aqui
# roda e a legenda sai como antes. Ligada:
#   - hora vira algarismo: "às onze e meia" → "às 11:30", "às dez" → "às 10h", "dez e quinze" → "10:15",
#     "são dez horas" → "são 10h", "duas da manhã" → "2h da manhã", "meio-dia e meia" → "12:30";
#     "meio-dia" e "meia-noite" sozinhos ficam por extenso (é como se escreve);
#   - hora sem nada que diga que é relógio é DURAÇÃO: "rodei dez horas" → "10 horas", "duas horas" → "2 horas";
#   - 2 a 9 viram algarismo quando contam alguma coisa ("três corridas" → "3 corridas", "dois cara" → "2 cara");
#     "um/uma" (artigo), número solto ("foram dois"), "nós dois", "de dois em dois" e expressões ("aos quatro
#     ventos") ficam por extenso. Na dúvida, fica por extenso.
# ---------------------------------------------------------------------------------------------------------------

_PONT_FIM = re.compile(r"[.,;:!?…]+[\"')\]”’»]*$")
# "pelas dez" e "às dez" são relógio; "as"/"são" (sem crase) precisam de mais uma pista ("horas", "e meia");
# "das" precisa de pista forte ("das dez da manhã", "das dez às duas")
_MARCA_FORTE = {"às", "à", "pelas", "pras"}
_MARCA_MEDIA = {"as", "sao"}
_MARCA_FRACA = {"das"}
_PERIODO = {"manha", "tarde", "noite", "madrugada"}
_HORA_PALAVRA = {"hora", "horas", "h"}
# conta alguma coisa (singular de gíria incluído: "três corrida", "dois cara", "duas vez")
_CONTAVEIS = (UNIDADES_NAO_DINHEIRO - {"por", "porcento", "h", "mil/h"}) | {
    "cara", "caras", "mina", "minas", "mano", "manos", "carro", "carros", "moto", "motos", "app", "apps", "pneu",
    "pneus", "multa", "multas", "pedido", "pedidos", "cliente", "clientes", "amigo", "amigos", "amiga", "amigas",
    "filho", "filhos", "filha", "filhas", "irmao", "irmaos", "video", "videos", "corte", "cortes", "parada",
    "paradas", "noite", "noites", "real", "conto", "pila", "pau", "mes", "km", "hora", "horas", "kg"}
# termina em "s" mas não é coisa contada (artigo, pronome, advérbio) ou é expressão feita ("aos quatro ventos")
_NAO_PLURAL = {"os", "as", "dos", "das", "nos", "nas", "pelos", "pelas", "aos", "mas", "mais", "menos", "depois",
               "antes", "pois", "apenas", "jamais", "demais", "atras", "tras", "ambos", "ambas", "todos", "todas",
               "alguns", "algumas", "outros", "outras", "eles", "elas", "esses", "essas", "estes", "estas", "aqueles",
               "aquelas", "nossos", "nossas", "meus", "minhas", "seus", "suas", "teus", "tuas", "voces", "vcs",
               "deles", "delas", "quais", "tais", "mesmos", "mesmas", "proprios", "proprias", "dedos", "palmos",
               "cantos", "ventos", "patas", "pes", "simples", "lapis", "onibus", "gas", "tres", "seis", "dois",
               "duas"}
_PEQUENOS = {"zero", "dois", "duas", "tres", "quatro", "cinco", "seis", "sete", "oito", "nove"}


def _crus(palavras: list) -> list:
    """Palavra como foi escrita (minúscula, com acento, sem pontuação): "Às," → "às"."""
    out = []
    for w in palavras:
        p = str(w[2] if isinstance(w, (list, tuple)) else w).lower()
        out.append(re.sub(r"[^\wà-ú$]", "", p))
    return out


def _tem_pont(palavras: list, i: int) -> bool:
    w = palavras[i]
    return bool(_PONT_FIM.search(str(w[2] if isinstance(w, (list, tuple)) else w).strip()))


def _contavel(t: str) -> bool:
    """A palavra depois do número é o que está sendo contado? ("corridas", "horas", "reais", "caras")"""
    if not t or t in _NAO_PLURAL or _valor_token(t) is not None or t in MULT:
        return False
    if t in _CONTAVEIS or MOEDA.match(t):
        return True
    # plural de substantivo/adjetivo ("passageiras", "novas"); "-mos" é verbo ("vamos", "fomos")
    return len(t) >= 4 and t.endswith("s") and not t.endswith("mos")


def _ler_hora(toks: list, i: int):
    """(hora 0–23, último índice) de "dez", "vinte e duas", "10"; ou None."""
    t = toks[i] if i < len(toks) else ""
    if t == "vinte":
        if toks[i + 1:i + 2] == ["e"] and i + 2 < len(toks) and toks[i + 2] in ("um", "uma", "dois", "duas", "tres"):
            return 20 + UNID[toks[i + 2]], i + 2
        return 20, i
    if t in UNID and UNID[t] <= 19:
        return UNID[t], i
    if re.fullmatch(r"\d{1,2}", t) and int(t) <= 23:
        return int(t), i
    return None


def _ler_minuto(toks: list, k: int):
    """(minuto 1–59, último índice) de "meia", "quinze", "quarenta e cinco", "05"; ou None."""
    t = toks[k] if k < len(toks) else ""
    if t == "meia":
        return 30, k
    if t in ("vinte", "trinta", "quarenta", "cinquenta"):
        if toks[k + 1:k + 2] == ["e"] and k + 2 < len(toks) and toks[k + 2] in UNID and 1 <= UNID[toks[k + 2]] <= 9:
            return DEZ[t] + UNID[toks[k + 2]], k + 2
        return DEZ[t], k
    if t in UNID and 2 <= UNID[t] <= 19:
        return UNID[t], k
    if re.fullmatch(r"\d{1,2}", t) and 1 <= int(t) <= 59:
        return int(t), k
    return None


def _horas_algarismo(palavras: list, toks: list) -> list:
    """[(i0, i1, "11:30")] das horas do relógio (as palavras de depois, "da manhã", "em ponto", ficam)."""
    crus = _crus(palavras)
    n = len(toks)
    out, i = [], 0

    def pont(k):                     # não atravessa fim de frase/vírgula
        return _tem_pont(palavras, k)

    while i < n:
        t = toks[i]
        # "meio-dia e meia" / "meia-noite e quinze" → "12:30" / "00:15"; sozinhos ficam por extenso
        base = {"meiodia": 12, "meianoite": 0}.get(t)
        fim_base = i
        if base is None and t in ("meio", "meia") and i + 1 < n and toks[i + 1] in ("dia", "noite") and not pont(i):
            base, fim_base = (12 if toks[i + 1] == "dia" else 0), i + 1
        if base is not None:
            if fim_base + 2 < n and toks[fim_base + 1] == "e" and not pont(fim_base) and not pont(fim_base + 1):
                m = _ler_minuto(toks, fim_base + 2)
                if m and not (m[1] + 1 < n and _contavel(toks[m[1] + 1])):
                    out.append((i, m[1], f"{base:02d}:{m[0]:02d}" if base == 0 else f"{base}:{m[0]:02d}"))
                    i = m[1] + 1
                    continue
            i = fim_base + 1
            continue
        h = _ler_hora(toks, i)
        antes = toks[i - 1] if i > 0 else ""
        antes_cru = crus[i - 1] if i > 0 else ""
        # parte de um número maior ("cento e duas", "mil e dez"): não é hora
        if h is None or (i > 0 and (_valor_token(antes) is not None or antes in MULT)) or \
                (antes == "e" and i > 1 and (_valor_token(toks[i - 2]) is not None or toks[i - 2] in MULT)):
            i += 1
            continue
        if i > 0 and pont(i - 1):
            antes, antes_cru = "", ""
        hv, j = h
        if antes in ("pra", "pras", "para") and i > 1 and _valor_token(toks[i - 2]) is not None:
            i += 1                       # "quinze pras dez" (9h45): fica como sempre ficou
            continue
        forte = antes_cru in _MARCA_FORTE
        media = antes in _MARCA_MEDIA and not forte
        fraca = antes in _MARCA_FRACA
        marca = forte or media or fraca
        fim = j
        horas_idx = None
        if not pont(fim) and fim + 1 < n and toks[fim + 1] in _HORA_PALAVRA:
            horas_idx = fim = fim + 1
        minuto, e_pouco = None, False
        if not pont(fim) and fim + 2 < n and toks[fim + 1] == "e" and not pont(fim + 1):
            if toks[fim + 2] == "pouco":
                e_pouco = True
            else:
                m = _ler_minuto(toks, fim + 2)
                if m:
                    minuto, fim = m[0], m[1]
                    if horas_idx is not None and fim + 1 < n and toks[fim + 1] in ("minuto", "minutos") \
                            and not pont(fim):
                        fim += 1
        prox = toks[fim + 1] if fim + 1 < n and not pont(fim) else ""
        prox2 = toks[fim + 2] if fim + 2 < n and prox and not pont(fim + 1) else ""
        periodo_da = prox in ("da",) and prox2 in _PERIODO
        periodo_de = prox == "de" and prox2 in ("manha", "tarde", "noite")
        em_ponto = prox == "em" and prox2 == "ponto"
        ate_outra = prox in ("as",) and crus[fim + 1] == "às" and fim + 2 < n and _ler_hora(toks, fim + 2) is not None
        conta = _contavel(prox) and horas_idx is None and not periodo_da
        relogio = False
        if conta or MOEDA.match(prox or "-") or hv > 23:
            relogio = False
        elif minuto is not None:
            if minuto == 30 and toks[fim] == "meia":
                relogio = horas_idx is None or marca               # "duas horas e meia" sem marca: duração
            elif horas_idx is not None:
                relogio = marca                                     # "às dez horas e trinta (minutos)"
            else:
                # "dez e quinze" não é número nenhum (25 seria "vinte e cinco"): é hora mesmo sem marca;
                # "vinte e cinco" e "dois e cinco" só com marca
                cardinal_possivel = toks[i] == "vinte" or minuto < 10
                relogio = marca or periodo_da or not cardinal_possivel
        elif horas_idx is not None:
            relogio = forte or media or periodo_da or (fraca and (periodo_da or em_ponto))
        else:
            relogio = forte or periodo_da or em_ponto or (media and (periodo_de or e_pouco or ate_outra)) or \
                (fraca and ate_outra)
        if not relogio:
            i += 1
            continue
        txt = f"{hv}:{minuto:02d}" if minuto is not None else f"{hv}h"
        out.append((i, fim, txt))
        i = fim + 1
    return out


def _pequeno_conta(palavras: list, toks: list, i: int) -> bool:
    """O número 0–9 de uma palavra só (toks[i]) conta alguma coisa ("três corridas", "duas horas", "cinco reais")?
    "zero" só com unidade/moeda ("zero km"). "nós dois", "de dois em dois", número solto: não."""
    t = toks[i]
    if t not in _PEQUENOS or _tem_pont(palavras, i) or i + 1 >= len(toks):
        return False
    prox = toks[i + 1]
    if i > 0 and _crus(palavras[i - 1:i]) == ["nós"]:
        return False
    if t == "zero":
        return prox in UNIDADES_NAO_DINHEIRO or bool(MOEDA.match(prox))
    return _contavel(prox)

