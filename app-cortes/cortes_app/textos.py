"""Textos sem IA: gancho (≤ 42 caracteres; fora do canal de motorista, a fala cortada acaba em "…"), ganchos alternativos, descrição do post, hashtags,
nomes de capítulo e emojis de reação — por moldes ("frames").

Os moldes valem para QUALQUER canal (vlog em PT-BR: meta, resultado do dia, desabafo, pergunta ao público, lugar,
erro). Os que só fazem sentido para um tema (ex.: "motorista": corrida, dinâmico, categoria do app, abastecer) só
entram quando o tema do canal/lote está ativo (`tema`), nunca num canal genérico.

Como funciona: (1) extrai "slots" do trecho (valor em R$, km, horas, minutos, lugar, KM médio, categoria);
(2) detecta o tipo de história; (3) preenche moldes escritos à mão em PT-BR natural; (4) se nenhum molde casar,
usa a frase mais forte do próprio trecho, limpa de vícios ("mano", "rapaziada", "tá ligado").
"""
import re

LIMITE = 42


def fim_de_frase(palavra) -> bool:
    """A palavra fecha a frase? "." "!" "?" fecham; reticências ("..." ou "…") NÃO: são fala que ficou no ar
    ("Cento e...")."""
    t = str(palavra or "").rstrip().rstrip("\"'»”)")
    if t.endswith(("...", "…")):
        return False
    return t.endswith((".", "!", "?"))


# frames que só existem com o tema "motorista" (no canal genérico não entram)
FRAMES_TEMA = {"motorista": {"corrida_valor", "dinamico_parado", "dinamico_sobe", "categoria", "km_dia", "abastecer",
                             "passageiro_dinheiro"}}
FRAMES_DE_TEMA = set().union(*FRAMES_TEMA.values())

# ------------------------------------------------------------------ números falados ("mil e oito", "trezentos")
UNID = {"zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
        "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13, "catorze": 14, "quatorze": 14,
        "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19}
DEZ = {"vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70, "oitenta": 80,
       "noventa": 90}
CEM = {"cem": 100, "cento": 100, "duzentos": 200, "trezentos": 300, "quatrocentos": 400, "quinhentos": 500,
       "seiscentos": 600, "setecentos": 700, "oitocentos": 800, "novecentos": 900}


def numeros_falados(texto: str) -> list:
    """Converte sequências como 'mil e oito e sessenta e nove' em [1008, 69] (regra: a ordem de grandeza só
    pode cair; 'oito' seguido de 'sessenta' fecha o número — é assim que se fala reais e centavos)."""
    toks = re.findall(r"[a-zà-ú]+|\d+", texto.lower())
    out, atual, ultima, ativo = [], 0, 10 ** 9, False
    for t in toks + ["#"]:
        if t == "e" and ativo:
            continue
        v = ordem = None
        if t in UNID:
            v, ordem = UNID[t], 1
        elif t in DEZ:
            v, ordem = DEZ[t], 10
        elif t in CEM:
            v, ordem = CEM[t], 100
        if t == "mil" and ativo:
            atual, ultima = max(atual, 1) * 1000, 1000
            continue
        if t == "mil":
            atual, ultima, ativo = 1000, 1000, True
            continue
        if v is not None and ordem < ultima:
            atual += v
            ultima, ativo = ordem, True
            continue
        if ativo:
            out.append(atual)
        atual, ultima, ativo = 0, 10 ** 9, False
        if v is not None:                       # recomeça com esta palavra
            atual, ultima, ativo = v, ordem, True
    return out


def _num(s: str) -> float:
    s = s.replace(".", "").replace(",", ".") if re.search(r"\d\.\d{3}", s) else s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _brl(v: float) -> str:
    return f"R$ {int(v + 1e-9):,}".replace(",", ".")           # R$ 1.008,69 → "R$ 1.008" (nunca arredonda para cima)


# Lista GENÉRICA (o repositório é público: nada de bairro ou cidade de quem usa o app). Os lugares do canal entram por
# `LUGARES_CANAL`, que a seleção preenche a cada lote com as palavras do canal (hotwords) que forem nome de lugar.
LUGARES = ["São Paulo", "Rio de Janeiro", "Belo Horizonte", "Brasília", "Curitiba", "Porto Alegre", "Salvador",
           "Recife", "Fortaleza", "Goiânia", "Manaus", "Belém", "Florianópolis", "Campinas", "Santos", "Guarulhos",
           "aeroporto", "rodoviária", "shopping", "praia", "interior"]
LUGARES_CANAL: list = []


def slots(texto: str) -> dict:
    t = texto.replace("R $", "R$")
    s = {}
    valores = []
    for m in re.finditer(r"(?:R\$ ?)(\d[\d.,]*)", t):
        valores.append(_num(m.group(1)))
    for m in re.finditer(r"(\d[\d.,]*)\s*(?:e (?:cacetada|poucos?|pouco|uns|tantos)\s*)?(?:reais|conto|mangos|mangotes)", t, re.I):
        valores.append(_num(m.group(1)))
    for m in re.finditer(r"(\d+)\s*mil\b", t, re.I):
        valores.append(_num(m.group(1)) * 1000)
    if re.search(r"fatur|chegamos|fechamento|ganhei|reais|conto|deu|fiz|fechei|resultado", t, re.I):
        from . import numeros                       # "mil e oito e sessenta e nove" → 1008,69
        toks = re.findall(r"R\$|[\wÀ-ú$]+", t)
        unidade = re.compile(r"^(quil[ôo]metros?|km|kms|horas?|minutos?|metros?|litros?|anos?|dias?|por|vezes)$", re.I)
        falados = [n.valor for n in numeros.numeros_no_texto(toks, dinheiro=True) if n.valor >= 100
                   and not (n.i1 + 1 < len(toks) and unidade.match(toks[n.i1 + 1]))
                   and not all(x.isdigit() for x in toks[n.i0:n.i1 + 1])]      # algarismo já entra acima
        valores += [v for v in falados if v not in valores][:2]
    s["valores"] = [v for v in valores if 5 <= v <= 50000]
    kms = [_num(m.group(1)) for m in re.finditer(r"(\d[\d.,]*)\s*(?:quil[ôo]metros|km\b)", t, re.I)]
    s["km"] = max(kms) if kms else None
    km_med = re.search(r"\bKM\b[^0-9]{0,20}(\d,\d{1,2})", t)
    s["km_medio"] = km_med.group(1) if km_med else None
    h = re.findall(r"(\d{1,2}) ?h(?:oras)? (?:na|da) rua", t, re.I)
    s["horas"] = int(h[-1]) if h else None
    mi = re.search(r"(\d+) minutos", t, re.I)
    s["minutos"] = int(mi.group(1)) if mi else None
    s["lugar"] = next((l for l in list(LUGARES_CANAL) + LUGARES if re.search(rf"\b{re.escape(l)}\b", t)), None)
    s["categoria"] = next((c for c in ("Black", "Comfort", "X") if re.search(rf"\b{c}\b", t)), None)
    return s


# ------------------------------------------------------------------ tipos de história e moldes
def _tem(t, *ps):
    return any(re.search(p, t, re.I) for p in ps)


def _perto(t, p1, p2, dist=70):
    """p1 e p2 aparecem a até `dist` caracteres um do outro (mesma ideia, não o trecho todo)."""
    for m in re.finditer(p1, t, re.I):
        if re.search(p2, t[max(0, m.start() - dist): m.end() + dist], re.I):
            return True
    return False


def frame(texto: str, s: dict, tema: str | None = "motorista") -> str:
    """Tipo de história do trecho. Frames de tema (FRAMES_TEMA) só valem com aquele tema ativo."""
    f = _frame(texto, s, tema)
    if f in FRAMES_DE_TEMA and f not in FRAMES_TEMA.get(tema or "", set()):
        return ""
    return f


def _frame_neutro(t: str, s: dict) -> str:
    """Canal que não é de motorista: frames genéricos (sem corrida/dinâmico/categoria do app)."""
    v = s["valores"]
    # 1.7.4: só quando a pergunta é mesmo sobre um valor ("chuta aí quanto eu ganhei"), não qualquer "chuta aí"
    if _tem(t, r"quanto (será que |vocês acham que |você acha que )?eu (ganhei|fatur)") or (
            _perto(t, r"chut(a|e) a[íi]|qual (que )?é o chute", r"\bquanto\b", 60) and _tem(t, r"\breais\b|r\$|\bganh")):
        return "publico_faturamento"
    if _tem(t, r"fechamento", r"faturamento", r"\bfaturei\b", r"resultado do dia") and v:
        return "fechamento"
    if _tem(t, r"n[ãa]o é f[áa]cil", r"\bquebrado\b", r"cansa[çc]o") and (s["horas"] or v):
        return "desabafo"
    if _tem(t, r"vim parar", r"olha onde eu") and (s["lugar"] or s["km"]):
        return "lugar"
    if _tem(t, r"\bmeta\b"):
        return "meta"
    if _tem(t, r"\berrei\b"):
        return "erro"
    return ""


def _frame_solto_motorista(t: str, s: dict) -> str:
    """Capítulo SEM nome do roteiro no canal de motorista (`capitulo` com solto=True). São as regras gerais da 1.7.3
    copiadas palavra por palavra: os capítulos desse canal não podem mudar. O que evoluir nos outros canais vai em
    _frame_neutro, nunca aqui."""
    if _tem(t, r"chut(a|e) a[íi]", r"qual (que )?é o chute", r"quanto (será que|vocês acham que) eu (ganhei|fatur)"):
        return "publico_faturamento"
    if _tem(t, r"fechamento", r"faturamento", r"\bfaturei\b", r"resultado do dia") and s["valores"]:
        return "fechamento"
    if _tem(t, r"n[ãa]o é f[áa]cil", r"\bquebrado\b", r"cansa[çc]o") and (s["horas"] or s["valores"]):
        return "desabafo"
    if _tem(t, r"vim parar", r"olha onde eu") and (s["lugar"] or s["km"]):
        return "lugar"
    if _tem(t, r"\bmeta\b"):
        return "meta"
    if _tem(t, r"\berrei\b"):
        return "erro"
    return ""


def _frame(texto: str, s: dict, tema: str | None) -> str:
    if tema != "motorista":
        return _frame_neutro(texto, s)
    t = texto
    v = s["valores"]
    if _tem(t, r"chut(a|e) a[íi]", r"qual (que )?é o chute", r"quanto será que eu fatur"):
        return "publico_faturamento"
    if _perto(t, r"veio uma (viagem|corrida)|tocou uma|peguei uma viagem", r"\d+ ?(e \w+ )?(reais|conto)", 120) and v:
        return "corrida_valor"
    if s["km"] and s["km"] >= 150 and _tem(t, r"em um dia|rodamos|rodei"):
        return "km_dia"
    if _tem(t, r"fechamento", r"faturamento", r"\bfaturei\b") and (v or s["km_medio"]):
        return "fechamento"
    if _perto(t, r"din[âa]mico", r"n[ãa]o toca|\b(t[ôo]|estou|fiquei|tava) parado", 90):
        return "dinamico_parado"
    if _tem(t, r"n[ãa]o é f[áa]cil", r"coluna chora", r"\bquebrado\b", r"cansa[çc]o") and (s["horas"] or s["km"] or v):
        return "desabafo"
    if _tem(t, r"vim parar", r"olha onde eu") and (s["lugar"] or s["km"]):
        return "lugar"
    if _tem(t, r"dobr\w* (a|da) meta"):
        return "meta"
    if _perto(t, r"din[âa]mico", r"subi(u|ndo)|aument|melhorando|violento|a milh[ãa]o|olha o que eu falei", 60):
        return "dinamico_sobe"
    if s["categoria"] in ("X", "Comfort") and _tem(t, r"pagando"):
        return "categoria"
    if _tem(t, r"\bmeta\b"):
        return "meta"
    if s["km"] and s["km"] >= 150 and _tem(t, r"em um dia|rodamos|rodei"):
        return "km_dia"
    if _tem(t, r"\berrei\b"):
        return "erro"
    if re.search(r"ganhava (\d+) mil.{0,40}?(\d+) mil", t, re.I):
        return "passageiro_dinheiro"
    if _tem(t, r"abastec", r"etanol", r"gasolina", r"\bposto\b"):
        return "abastecer"
    return ""


# 1.7.4: a frase que fez o tipo de história aparecer (canal que não é de motorista)
_GATILHO = {"fechamento": re.compile(r"fechamento|faturamento|\bfaturei\b|resultado do dia", re.I),
            "publico_faturamento": re.compile(r"\bquanto\b", re.I), "meta": re.compile(r"\bmeta\b", re.I),
            "desabafo": re.compile(r"n[ãa]o é f[áa]cil|\bquebrado\b|cansa[çc]o", re.I),
            "lugar": re.compile(r"\bvim parar|olha onde eu", re.I), "erro": re.compile(r"\berrei\b", re.I)}
_MESES = r"janeiro|fevereiro|mar[çc]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro"
_DE_HOJE = re.compile(r"\bhoje\b(?! em dia)|\b(?:d|n|ness|nest|dess|dest)[oe] dia\b(?! \d)", re.I)
_OUTRO_PRAZO = re.compile(rf"\b(?:m[êe]s|meses|anos?|anual|mensal|semanas?|semanal|semestre|trimestre|bimestre|{_MESES}|"
                          r"at[ée] o (?:fim|final|dia|natal))\b", re.I)


def _frase_do_tipo(f: str, texto: str) -> str:
    """A frase da fala que disparou o tipo de história `f`; das várias, a que fala de hoje."""
    fs = [x for x in re.split(r"(?<=[.!?…])\s+", texto) if f in _GATILHO and _GATILHO[f].search(x)]
    return next((x for x in fs if do_dia(x)), fs[0] if fs else "")


def do_dia(frase: str) -> bool:
    """A frase fala mesmo do dia de hoje? "No ano passado eu faturei", "no total do mês" e "juntar até dezembro" não são
    "o resultado do dia" nem "a meta do dia"."""
    return bool(_DE_HOJE.search(frase)) and not _OUTRO_PRAZO.search(frase)


def _moldes_neutros(f: str, s: dict, texto: str) -> list:
    """1.7.4: ganchos de quem NÃO é motorista de app. Só repetem o que a pessoa disse, na frase em que ela disse: o
    valor, o lugar e "do dia" vêm todos da mesma frase (_frase_do_tipo). Sem isso não há molde, só a fala."""
    fr = _frase_do_tipo(f, texto)
    sf = slots(fr)
    V = _brl(max(sf["valores"])) if sf["valores"] else None
    KM, LUG, hoje = f"{int(sf['km'])} km" if sf["km"] else None, sf["lugar"], do_dia(fr)
    m = {
        "fechamento": [f"O resultado do dia: {V}" if V and hoje else None],
        "publico_faturamento": ["Quanto você acha que deu?"],
        "desabafo": ["No vídeo parece fácil. Na vida real não" if _tem(fr, r"v[íi]deo parece (?:f[áa]cil|simples)") else None],
        "lugar": (["Olha onde eu vim parar",
                   f"Vim parar em {LUG}, a {KM} de casa" if LUG and KM and _tem(fr, r"\bde casa\b") else None]
                  if _tem(fr, r"\bvim parar") else []),
        "meta": [f"Meta do dia: {V}. Será que dá?" if V and hoje else None,
                 "Hoje eu vou dobrar a meta" if hoje and _tem(fr, r"\bvou dobrar") else None,
                 "Será que eu bato a meta hoje?" if hoje else None],
    }.get(f, [])
    return [x for x in m if x and len(x) <= LIMITE]


def _moldes(f: str, s: dict, texto: str, tema: str | None = "motorista") -> list:
    if tema != "motorista":
        return _moldes_neutros(f, s, texto)
    v = s["valores"]
    V = _brl(max(v)) if v else None
    KM = f"{int(s['km'])} km" if s["km"] else None
    H, M, LUG = s["horas"], s["minutos"], s["lugar"]
    m = {
        "corrida_valor": [f"Tocou uma corrida de {V} pra {KM}" if KM else None,
                          f"{V} numa corrida só: aceitei na hora",
                          f"{KM} por {V}: valeu a pena?" if KM else None,
                          f"Corrida de {V} pra {LUG}" if LUG else None],
        "fechamento": [f"Quanto eu faturei em {H} horas de Uber" if H else None,
                       f"Fechamento do dia: {V} no app" if V else None,
                       f"Meu KM fechou em R$ {s['km_medio']}: é bom?" if s["km_medio"] else None,
                       f"{H} horas na rua: quanto eu ganhei?" if H else None,
                       "Quanto ganha um motorista de app por dia"],
        "publico_faturamento": [f"Rodei {KM}: chuta quanto eu faturei" if KM else None,
                                "Quanto você acha que eu faturei hoje?",
                                f"{KM} rodados num dia. Quanto deu?" if KM else None],
        "dinamico_parado": [f"{M} minutos parado e não toca nada" if M else None,
                            "Dinâmico alto e não toca nada",
                            "Uber, cadê as corridas?",
                            f"Mais de {M} min parado esperando corrida" if M else None],
        "dinamico_sobe": ["O dinâmico subiu do nada",
                          "Olha o que eu falei do dinâmico",
                          "Corrida curta pra pegar o dinâmico" if _tem(texto, r"corrid\w+ (ruim|pequena)") else None,
                          "Esperei e o dinâmico explodiu"],
        "desabafo": [f"{H} horas na rua não é fácil" if H else None,
                     "O lado do Uber que ninguém mostra",
                     "No vídeo parece fácil. Na vida real não" if _tem(texto, r"parece") else None,
                     f"Rodei {KM} e o corpo sentiu" if KM else None],
        "lugar": ["Olha onde a corrida me trouxe",
                  f"Vim parar em {LUG}, a {KM} de casa" if LUG and KM else None,
                  f"Fui parar em {LUG} com uma corrida" if LUG else None,
                  f"Uma corrida e eu tô a {KM} de casa" if KM else None],
        "categoria": ["O X tá pagando igual o Comfort?", "Uber X ou Comfort: tá pagando igual",
                      "Tem algo estranho nos preços do Uber"],
        "meta": [f"Meta do dia: {V}. Será que dá?" if V else None,
                 "Hoje eu vou dobrar a meta" if _tem(texto, r"dobr") else None,
                 "Será que eu bato a meta hoje?"],
        "km_dia": [f"Rodei {KM} em um dia só", f"{KM} num dia de Uber", "Rodamos com força hoje"],
        "erro": ["Errei o caminho no meio da corrida", "Errei o caminho com passageiro"],
        "passageiro_dinheiro": [(lambda m: f"Ele ganhava {m.group(1)} mil e foi pra {m.group(2)} mil" if m else None)(
                                    re.search(r"ganhava (\d+) mil.{0,40}?(\d+) mil", texto, re.I)),
                                "O passageiro me contou a história dele"],
        "abastecer": (["Quanto eu gasto de combustível por dia"] if v else []) + ["Parada pra abastecer no meio do dia"],
    }.get(f, [])
    return [x for x in m if x and len(x) <= LIMITE]


# ------------------------------------------------------------------ fallback: a frase mais forte, limpa
VICIOS = re.compile(r"\b(rapaziada|galera|mano|moleque|molecote|velho|parça|tá ligado|né|tá\?|aí|ó|cara|tipo|"
                    r"entendeu|certo\?)\b[,!?]?", re.I)
# 1.7.4: fora do canal de motorista a palavra só sai quando é MULETA. VICIOS tira em qualquer lugar e quebrava a frase:
# "O cara da loja" virava "O da loja"; "os olhos da cara, mas", "os olhos da mas"; "esse tipo de bolo", "esse de bolo"
_MULETA = r"(?:rapaziada|galera|gente|pessoal|mano|moleque|molecote|velho|parça|cara|tipo|aí)"
VICIOS_NEUTRO = re.compile(
    rf"^(?:{_MULETA}\s*[,!?]\s*)+|^(?:mano|cara)\s+(?=(?:eu|olha|não|você|isso|a gente)\b)|"   # "Mano, olha isso"
    rf",\s*{_MULETA}\s*(?=[,.!?]|$)|"                                     # "que lindo, cara!", "olha, mano, que lindo"
    r",?\s*\bné\b\??|,\s*(?:tá|certo|entendeu|tá ligado)\s*\?|"          # "ficou bom, né?"
    r"\btipo assim\b,?|\bó\b,?|(?<!por )(?<!até )\baí\b(?=\s+\w)", re.I)    # "chuta aí quanto" (não "está aí!")
# "Fala galera, hoje eu vou…" → "Hoje eu vou…" ("Fala sério, que absurdo" fica)
_SAUDACAO = re.compile(r"^(?:(?:bom dia|boa (?:tarde|noite)|oi+(?: oi+)*|ol[áa]|e a[íi]|fala|salve(?: salve)*|al[ôo](?: al[ôo])*)"
                       r"(?:\s*,?\s*(?:(?:minha |meu |meus |minhas )?(?:gente|galer(?:a|inha)|pessoal|rapaziada|turma|povo|fam[íi]lia|"
                       r"amig[oa]s|amores|menin[oa]s|time|na[çc][ãa]o|tropa|mulherada|queridos|queridas|brasil))"
                       r"(?: (?:d[oa]|aqui do) (?:canal|youtube|tiktok|insta(?:gram)?|brasil|internet))?\b\s*[,!.]*|\s*[,!]+)\s*)+(?=\w)",
                       re.I)
# o resto do cumprimento ("Beleza? Chegou o celular novo!" → "Chegou o celular novo!")
_TUDO_BEM = re.compile(r"^(?:(?:tudo (?:bem|bom|certo|joia)|beleza)(?: (?:com voc[êe]s?|por a[íi]|gente|pessoal|galera))?"
                       r"\s*[?!.,]+\s*)+(?=\w)", re.I)
# só cumprimento: não é título, gancho nem nome de capítulo
CUMPRIMENTO = re.compile(r"^(?:tudo (?:bem|bom|certo|joia)|beleza|voltei|cheguei|como (?:é que )?(?:voc[êe]s? )?(?:est[ãa]o|"
                         r"t[ãa]o|vai|v[ãa]o))\b.{0,20}$|^(?:bom dia|boa (?:tarde|noite)|oi+|ol[áa]|e a[íi]|fala|salve)\b.{0,14}$|"
                         r"bem[- ]vind", re.I)
# começo que sai do título; "Que vista linda!" fica inteiro
_COMECO_NEUTRO = re.compile(r"^(?:(?:e aí|e|ou|mas|então|porque|opa)[, ]+|(?:bom|no (?:final|fim)(?: das contas)?|enfim|"
                            r"na verdade|por outro lado|sinceramente),\s*|que\s+(?=(?:eu|a gente|ele|ela|eles|elas|você|"
                            r"vocês|o|a|os|as|um|uma|não|já|só|se|isso|esse|essa)\b))+", re.I)
_FRACO_FIM_EXTRA = {"minha", "minhas", "sua", "suas", "seu", "seus", "nossas", "nossos", "dele", "dela"}
_FRACO_FIM = {"pelo", "pela", "de", "da", "do", "das", "dos", "que", "a", "o", "e", "com", "pra", "para", "no", "na",
              "em", "um", "uma", "os", "as", "se", "eu", "mas", "ou", "por", "aí", "tá", "é", "nem", "nosso", "meu"}


# palavras que só fazem sentido com o que vem depois: título cortado não pode terminar nelas
_PENDURA_CORTE = {"tão", "tao", "muito", "mais", "menos", "bem", "meio", "bastante", "super", "nem", "não", "nao",
                  "quase", "tipo", "pelo", "pela", "onde", "quando", "porque", "como", "qual", "quem", "aqui", "ali"}


# 1.7.4: o que não pode ficar no fim de uma frase CORTADA (canal que não é de motorista)
_PENDURA_NEUTRO = _FRACO_FIM | _PENDURA_CORTE | _FRACO_FIM_EXTRA | set(
    "sobre até sem entre contra desde sob após durante cada todo toda todos todas outro outra outros outras esse essa esses "
    "essas este esta estes estas aquele aquela nesse nessa neste nesta desse dessa deste desta num numa ao à às aos pro pros "
    "pras nos nas pelos pelas uns umas algum alguma nenhum nenhuma qualquer me te lhe já só também ainda nunca sempre novo "
    "nova primeiro primeira último última próximo próxima melhor maior pior menor quanto quantos quantas cujo então ele ela "
    "naquele naquela naqueles naquelas daquele daquela daqueles daquelas aqueles aquelas nesses nessas desses dessas vários "
    "várias alguns algumas muitos muitas poucos poucas tantos tantas mesma certos certas "
    "eles elas você vocês nós meus tanto tanta uma gente depois antes dentro fora perto longe".split())
_NUMERO = re.compile(r"^(?:r?\$?\d[\d.,]*|mil|milh[ãa]o|milh[õo]es|bilh[ãa]o|bilh[õo]es|"
                     + "|".join(sorted(k for k in {**UNID, **DEZ, **CEM} if k not in {"um", "uma"})) + r")$", re.I)
# verbo no fim pede o que vem depois ("a gente vai jogar", "hoje o carro vale", "um cachorro que engoliu | uma meia"), a não
# ser o verbo cheio antes de um complemento de lugar ou de tempo ("a corrente quebrou | no meio do nada")
_VERBO_AUX = re.compile(
    r"^(?:vou|vai|vamos|v[ãa]o|vem|vim|quer|quero|queria|tem|t[êe]m|tenho|tinha|tinham|teve|tive|houve|h[áa]|faz|fazia|fez|"
    r"pode|podia|posso|deve|devia|precisa|precisam|preciso|fala|falam|diz|dizem|disse|acha|acham|acho|sabe|sabia|sei|deixa|"
    r"deixam|leva|levam|fica|ficam|custa|custam|parece|usa|mostra|pega|bota|coloca|traz|trouxe|chama|chamam|era|eram|foi|"
    r"foram|é|s[ãa]o|t[áa]|t[ãa]o|t[ôo]|est[áa]|est[ãa]o|estou|estava|tava|sou|fui|seria|teria|daria|poderia|merece|merecia|"
    r"existe|ia|iam|vale|valem|vira|sobe|bebe|d[áa]|d[ãa]o|passa|paga|pagam|cabe|cai|sai|chega|come[çc]a|continua|rende|dura|"
    r"demora|esquece|aguenta|promete|resolve|gosta|gostam|parecia|pareciam|pareceu|parecem|queriam|podiam|deviam|sabiam|faziam|"
    r"diziam|dizia|vinha|vinham|conseguia|conseguiam|existia|fiz|fosse|ver|ser|ter|dar|ir|pôr|ler)$", re.I)
_VERBO_CHEIO = re.compile(
    r"^(?!(?:rei|lei|frei|museu|pneu|europeu|judeu|mulher|colher|lugar|celular|popular|familiar|particular|jantar|a[çc][úu]car|"
    r"azar|altar|escolar|poder|prazer|lazer|lindo|comando|bando|quando|aqui|ali|p[êe]nalti|v[ôo]lei|biqu[íi]ni|l[íi]der|"
    r"hamb[úu]rguer|rep[óo]rter|z[íi]per|interesse|estresse)$)(?:deu|viu|veio|vi|li|comi|\w{2,}[aei]ssem?|"
    r"\w{2,}(?:ei|ou|eu|iu|ando|endo|indo|ar|er|ir|ava|avam|aram|eram|iram)|\w{3,}[bcdfglmnprstvz]i)$", re.I)
# presente: só é verbo se antes não vier o que pede um substantivo ("a gente conta" x "a conta")
_PRESENTE = set("""abre fecha mora trabalha ganha gasta compra vende come dorme corre anda ama odeia joga treina estuda ensina aprende
    escreve lê ouve vê entende sente pensa lembra conhece entra volta senta limpa lava cozinha mexe mistura bate corta frita assa serve
    quebra estraga funciona mata morre nasce cresce muda acaba termina tira põe segura empurra puxa chora ri grita canta dança viaja
    dirige pede responde pergunta conta cobra recebe atende ajuda acorda aparece cansa olha vem escuta imagina repara espera acredita
    moro trabalho ganho gasto compro vendo durmo corro ando falo gosto amo odeio jogo treino estudo ensino aprendo escrevo leio ouço
    vejo entendo sinto penso lembro esqueço conheço entro volto sento limpo lavo cozinho digo peço acordo uso pago levo fico saio
    moram trabalham ganham gastam compram vendem comem dormem correm jogam entendem sentem pensam conhecem entram voltam pedem perguntam
    cobram recebem aparecem abrem morrem crescem faço acredito chego consigo mostro coloco preparo junto queria insiste permite
    significa importa preocupa organiza explica ensaia combina salva muda melhora piora evita troca monta planta colhe costura pinta
    vire siga pegue coloque deixe faça use bata corte misture veja olhe tome passe espere abra feche compre peça borrifa""".split())
# "eu organizo", "ele flutua", "me preocupa": depois de quem faz a ação vem o verbo
_QUEM_FAZ = set("eu você vocês cê ele ela eles elas gente quem ninguém me te se não nunca".split())
_COM_FLEXAO = re.compile(r"\w{3,}(?:a|e|o|am|em)$", re.I)
_NAO_E_VERBO = set("hoje ontem agora quase ainda mesmo mesma sozinho sozinha junto todo toda tudo cedo tarde nada isso esse essa este "
                   "aquele aquela como quando onde porque sobre para antes depois dentro fora perto longe claro".split()) | _PENDURA_NEUTRO
_ANTES_DE_NOME = set("o a os as um uma de do da dos das no na nos nas em com por pelo pela meu minha seu sua nosso nossa esse essa este "
                     "esta aquele aquela cada outro outra toda todo ao à sem primeiro primeira pra para mais muito muita".split())
_SEM_FLEXAO = re.compile(r"(?:[aei]r|ndo)$", re.I)               # "abrir", "doendo": sozinho não fecha a frase
_SUBORDINA = re.compile(r"^(?:que|quem|onde|quando|enquanto|se|como|porque)$", re.I)
_ADVERBIO = re.compile(r"^(?:j[áa]|n[ãa]o|nunca|s[óo]|ainda|tamb[ée]m|sempre|quase|nem|me|te|se|lhe)$", re.I)
# "faz o bolo | murchar", "deixa a pele | brilhar": quem murcha é o bolo
_FAZ_FAZER = re.compile(r"\s(?:faz|fez|fazia|faço|fiz|deixa|deixou|deixei|manda|mandou|mandei|vi|viu|ouvi|ouviu)(?:\s[^\s,;]+){1,3}$", re.I)
# "deixa | pra amanhã", "é | porque eu quis": aqui a emenda faz parte da ideia ("daria | para quem está começando" não)
_PEDE_EMENDA = set("é era eram são foi foram tá tão está estão tava estava vou vai vamos vão ia quer quero deixa deixar deixo dá "
                   "serve olha leva levou demora falta precisa preciso pediu pedi pedia disse falou falei contou contei mandou "
                   "mandei entregou entreguei emprestou emprestei mostrou mostrei".split())
_COMPLEMENTO = set("no na nos nas em com por pelo pela ao à aos às até depois antes quando durante desde sem".split())
_RUMO_CURTO = set("fora dentro cima baixo trás frente lá cá mim".split())          # "essa porta abria | para fora"
_LUGARZINHO = {"aqui", "ali", "fora", "dentro", "longe", "perto"}                    # "ele deixou o carro fora | e entrou"
_EMENDAS = re.compile(r"\s(e|mas|porque|pois|para|pra|quando|enquanto)\s", re.I)


# "Agora eu vou falar | com vocês sobre…": cortada aí, a frase não diz nada
_SO_ANUNCIO = re.compile(r"^(?:(?:agora|hoje|aqui|aí|então|depois|primeiro)\s+)*(?:(?:eu|a gente|n[óo]s)\s+)?(?:s[óo]\s+|j[áa]\s+)?"
                         r"(?:vou|vai|vamos|quero|queria|preciso|posso|vim|resolvi)\s+(?:(?:te|lhes?|me|voltar a|come[çc]ar a)\s+)?"
                         r"(?:falar|contar|dizer|mostrar|explicar|ensinar|fazer|conversar|come[çc]ar)$", re.I)


def _so_palavra(w: str) -> str:
    return w.lower().strip(",.?!…;:\"'()")


def _e_verbo(w: str) -> bool:
    p = _so_palavra(w)
    return bool(_VERBO_AUX.match(p) or _VERBO_CHEIO.match(p))


def _verbos(ws: list) -> list:
    """Os verbos de um pedaço de frase, em minúsculas."""
    ps = [_so_palavra(w) for w in ws]
    return [p for k, p in enumerate(ps) if p != "da" and (
        _e_verbo(p) or (p in _PRESENTE and (not k or ps[k - 1] not in _ANTES_DE_NOME))
        or (k and ps[k - 1] in _QUEM_FAZ and _COM_FLEXAO.match(p) and p not in _NAO_E_VERBO))]


def _fechada(ws: list) -> bool:
    """A frase tem o verbo dela, fora os das orações com "que", "quando", "se"? "O cara que me vendeu sumiu" tem; "A primeira
    coisa que eu faço" e "Depois que eu parei de fumar" ainda esperam o resto."""
    liga = [k for k, w in enumerate(ws) if _SUBORDINA.match(_so_palavra(w))]
    conjugados = [p for p in _verbos(ws) if not _SEM_FLEXAO.search(p) or p == "quer"]
    return bool(_verbos(ws[:liga[0]] if liga else ws)) or len(conjugados) > len(liga)


def _pendurada(w: str, seguinte: str) -> bool:
    """A palavra `w`, no fim de uma frase cortada antes de `seguinte`, deixa a ideia no ar?"""
    p = _so_palavra(w)
    return (p in _PENDURA_NEUTRO or bool(_VERBO_AUX.match(p))
            or (bool(_VERBO_CHEIO.match(p)) and _so_palavra(seguinte) not in _COMPLEMENTO)
            or (w[:1].isupper() and not w.isupper() and seguinte[:1].isupper()))       # "Gran | Turismo"


_ORACAO = re.compile(r"[,;](?=\s)|\s(?:que|e|mas|porque|se|quando|onde|como)(?=\s)", re.I)


def _aparar(ps: list, depois: list) -> list:
    """Frase cortada no meio (`ps`, antes das palavras `depois`) sem o que ficou no ar: preposição, número partido
    ("cento | e oitenta"), verbo sem o que ele pede e a oração que perdeu o verbo ("…que o cara | ia pagar", "não é possível
    que isso | custou", "a parte que quase todo mundo | erra")."""
    ps, depois = list(ps), list(depois)
    # quem faz a ação ficou e a ação foi embora?
    verbo = bool(_verbos([w for w in depois[:4] if not _ADVERBIO.match(_so_palavra(w))][:1]))
    if _SEM_FLEXAO.search(_so_palavra((depois or [""])[0])) and (m := _FAZ_FAZER.search(" ".join(ps))):
        antes = " ".join(ps)[:m.start()].split()
        ps, depois = antes, ps[len(antes):] + depois
    while ps:
        ultima, junto = _so_palavra(ps[-1]), [_so_palavra(w) for w in ps[-2:]]
        if (_pendurada(ps[-1], (depois or [""])[0]) or _NUMERO.match(ultima) or junto == ["todo", "mundo"]
                or (ultima.endswith("mente") and len(junto) == 2 and _VERBO_AUX.match(junto[0]))):      # "era justamente | a"
            # tirou o "que": o verbo que faltava era dessa parte ("uma formação que | não funciona"), não do resto
            verbo = (verbo or (_e_verbo(ps[-1]) and ultima != "da")) and not _SUBORDINA.match(ultima)
            depois.insert(0, ps.pop())
            continue
        t = " ".join(ps)
        liga = max(_ORACAO.finditer(t), key=lambda m: m.start(), default=None)
        k = liga.start() if liga else 0
        # depois de "que", "quando", "e"… tem de haver um verbo; no resto, só se um verbo acabou de sair
        if _verbos(t[k:].split()) or not (verbo or (liga and liga.group(0).strip(" ,;"))) or re.search(r"\bolha$", t[:k], re.I):
            break
        ps = t[:k].rstrip(" ,;").split()
        depois = t[k:].lstrip(" ,;").split() + depois
    return ps


def _sem_gritar(t: str) -> str:
    """Fala que veio toda em maiúsculas ("HOJE EU VOU FAZER PÃO") em letra normal; sigla no meio da frase fica."""
    letras = [c for c in t if c.isalpha()]
    if len(t.split()) >= 3 and len(letras) >= 8 and sum(c.isupper() for c in letras) >= 0.9 * len(letras):
        return _maiuscula(t.lower())
    return t


# "Ficou muito bom esse bolo, né?" é afirmação: o "?" era da muleta e sai com ela ("Será que ficou bom, né?" pergunta mesmo)
_MULETA_NO_FIM = re.compile(r"(?:,?\s*\bné|,\s*(?:tá|certo|entendeu|tá ligado))\s*(?:,?\s*(?:gente|galera|pessoal|cara|mano|meninas))?"
                            r"\s*\?\s*$", re.I)
# "Bom dia meninas lindas do meu coração, hoje…", "Oi, minha gente bonita, …", "Fala galera que curte carro, …"
_SAUDACAO_LONGA = re.compile(r"^(?:bom dia|boa (?:tarde|noite)|oi+|ol[áa]|e a[íi]|fala|salve)\s*,?\s*(?:minhas? |meus? )?(?:gente|galera|"
                             r"pessoal|turma|povo|fam[íi]lia|amig[oa]s|menin[oa]s|mulherada)\s([^,.!?;:]{1,30})[,!.]\s*(?=\w)", re.I)
_JA_E_CONVERSA = re.compile(r"\b(?:eu|a gente|hoje|ontem|agora|voc[êe]s?|esse|essa|isso|n[ãa]o)\b", re.I)


def _sem_muleta_no_fim(f: str) -> str:
    pergunta = re.match(r"(?:e\s+|mas\s+)?(?:ser[áa]|quem|qua(?:l|is|nto|nta|ntos|ntas)|onde|cad[êe]|como|por ?qu[eê])\b", f, re.I)
    return _MULETA_NO_FIM.sub("?" if pergunta else ".", f)


def _sem_saudacao_longa(f: str) -> str:
    """Tira o cumprimento com enfeite. "Fala galera hoje eu comprei um carro, olha" (sem vírgula) já é o assunto: fica."""
    m = _SAUDACAO_LONGA.match(f)
    meio = m.group(1) if m else ""
    if not m or (not meio.lower().startswith("que ") and (_JA_E_CONVERSA.search(meio) or _verbos(meio.split()))):
        return f
    return f[m.end():]


def _recortar(f: str, limite: int = LIMITE) -> tuple:
    """(texto, situação) da fala virando título num canal que não é de motorista. Situação: "inteira" (coube),
    "parte" (parou numa vírgula ou antes de "mas", "porque", "e"), "cortada" (parou no meio, mas ainda faz sentido: acaba em
    reticências, que contam no limite) e "quebrada" (não dá para cortar sem deixar a ideia no ar)."""
    f = _sem_saudacao_longa(_sem_muleta_no_fim(" ".join(f.split())))
    normal = _sem_gritar(f)
    if normal != f or f[:1].islower():            # veio sem maiúscula nenhuma: devolve a do lugar ("são paulo")
        for l in LUGARES:
            normal = re.sub(rf"\b{l.lower()}\b", l, normal)
    f = normal
    completa = fim_de_frase(f)                    # "A prova está aí!", "Quem fez fui eu!": o fim não está pendurado
    f = _TUDO_BEM.sub("", _SAUDACAO.sub("", re.sub(r"\bdeus\b", "Deus", f)))
    f = re.sub(r",?\s*\b(?:né|tá|certo|entendeu|tá ligado)\s*\?\s+(?=[A-ZÀ-Ý])", ". ", f)      # "é a calda, tá? Uma xícara"
    f = _SAUDACAO.sub("", VICIOS_NEUTRO.sub("", f).lstrip(" ,"))                               # "Pessoal, bom dia, hoje…"
    f = re.sub(r"\s+([,?!.])", r"\1", re.sub(r"\s{2,}", " ", f)).strip(" ,.;:-")
    f = re.sub(r",\s*,", ",", _COMECO_NEUTRO.sub("", f).strip(" ,"))
    if limite == LIMITE and LIMITE < len(f) <= LIMITE + 4:
        limite = len(f)                           # até ~46 letras quando isso completa a frase
    if len(f) <= limite:
        ps = f.split()
        while ps and not completa and _so_palavra(ps[-1]) in _FRACO_FIM:
            ps.pop()
        ultima = _so_palavra(ps[-1]) if ps else ""
        # "O meu vizinho chama" (nem com ponto: o que vinha depois era o nome dele)
        no_ar = ultima == "chama" or (not completa and bool(_VERBO_AUX.match(ultima)))
        t = _maiuscula(" ".join(ps).strip(" ,;:-"))
        if no_ar or len(ps) == len(f.split()):
            return t, "quebrada" if no_ar else "inteira"
        return t.rstrip(".… ") + "…", "cortada"
    c = f[:limite + 1].rsplit(" ", 1)[0]
    if re.match(r"[,;:?!.](?:\s|$)", f[limite:]) and not c.endswith(f[limite]):      # a frase parava bem ali
        c = f[:limite]
    fins = [m.start() for m in re.finditer(r"[,?!;:.](?=\s|$)", f[:len(c) + 1]) if m.start() >= 18]
    if fins:                                      # fim de uma frase, senão a última vírgula (se sobrar texto bom)
        fim = max([k for k in fins if f[k] in ".?!"] or fins)
        t = f[:fim + (f[fim] in "?!")]
        if not _so_palavra(t.split()[-1]) in _FRACO_FIM:
            return _maiuscula(t.strip(" ,;:-")), "parte"
    vem = (f[len(c):].split() or [""])[0]         # "…jogou o prato na parede | e foi embora": também parou bem ali
    for m in reversed(list(_EMENDAS.finditer(f"{c} {vem} "))[-12:]):
        antes, depois = f[:m.start()].split(), f[m.end():].split() or [""]
        if m.start() < max(15, 0.4 * len(c)) or not antes:
            break
        if m.group(1).lower() == "e" and _NUMERO.match(_so_palavra(antes[-1])) and _NUMERO.match(_so_palavra(depois[0])):
            continue                              # "cento | e oitenta": é um número só
        if m.group(1).lower() == "e" and _so_palavra(depois[0]) in ("mais", "menos"):       # "o mais burro | e mais genial"
            continue
        ultima = _so_palavra(antes[-1])
        if not _fechada(antes):                   # "Eu fiz as contas | e" fecha; "A coisa que eu faço | quando" não
            continue
        if ultima in _PENDURA_NEUTRO - _LUGARZINHO | _PEDE_EMENDA or re.search(r"\w{2}[aei]ndo$", ultima) or (
                m.group(1).lower() in ("para", "pra") and (re.search(r"\w{2}[aei]r$", ultima)        # "mostrar | pra vocês a"
                                                           or _so_palavra(depois[0]) in _RUMO_CURTO)):
            continue
        return _maiuscula(" ".join(antes).strip(" ,;:-")), "parte"
    c = f[:limite].rsplit(" ", 1)[0]              # 1 letra a menos: as reticências também contam
    t = " ".join(_aparar(c.split(), f[len(c):].split()[:8])).strip(" ,;:-…")
    if len(t.split()) >= 3 and len(t) >= 15 and not _SO_ANUNCIO.match(t):
        return _maiuscula(t) + "…", "cortada"
    ps = c.split()
    while ps and _so_palavra(ps[-1]) in _FRACO_FIM | _PENDURA_CORTE | _FRACO_FIM_EXTRA:
        ps.pop()
    return _maiuscula(" ".join(ps).strip(" ,;:-")), "quebrada"


_ESPANTO = re.compile(r"^\W*(?:(?:ai|oh?|nossa|caramba|caraca|gente|que isso|meu(?: pai)?|deus|senhora?|do c[ée]u|misericórdia|jesus|"
                      r"cristo|pelo amor de)\b\W*)+$", re.I)


def repetida(t: str) -> bool:
    """Só a mesma coisa de novo ("Olha isso, olha isso!") ou só o espanto ("Meu Deus do céu!"): não diz nada como título,
    descrição nem capítulo."""
    return len({_so_palavra(w) for w in t.split()}) < 3 or bool(_ESPANTO.match(t))


def frase_dita(t: str) -> str:
    """A frase inteira como foi dita, para a descrição de um canal que não é de motorista: sem cumprimento, muleta e
    conjunção do começo, com a primeira letra maiúscula e o ponto final de volta."""
    t = _sem_muleta_no_fim(t.strip())
    g = _recortar(t, 9999)[0]
    fim = re.search(r"[.!?…]+\s*$", t)
    return g + (fim.group(0).strip()[:3] if fim and g and g[-1].isalnum() else "")


def limpar(f: str, limite: int = LIMITE, minusculas: bool = True, neutro: bool = False) -> str:
    """A fala virando título: sem muleta, sem conjunção no começo, cortada em palavra inteira até `limite` letras.
    neutro: canal que não é de motorista (_recortar: as maiúsculas da fala ficam como vieram), sem as reticências do corte."""
    if neutro:
        return _recortar(f, limite)[0].rstrip("…")
    if minusculas:                 # "nosso KM Isso" -> "isso"
        f = re.sub(r"(?<=[a-zà-ú,]) ([A-ZÀ-Ú])(?=[a-zà-ú])", lambda m: " " + m.group(1).lower(), f)
    for l in LUGARES:
        f = re.sub(rf"\b{l.lower()}\b", l, f)
    f = VICIOS.sub("", f)
    f = re.sub(r"\s+([,?!.])", r"\1", re.sub(r"\s{2,}", " ", f)).strip(" ,.;:-")
    f = re.sub(r"^(e|ou|mas|então|bom|opa|e aí|porque|que)[, ]+", "", f, flags=re.I).strip(" ,")
    f = re.sub(r",\s*,", ",", f)
    if limite == LIMITE and LIMITE < len(f) <= LIMITE + 4:
        limite = len(f)                           # até ~46 letras quando isso completa a frase
    cortado = len(f) > limite
    if cortado:
        f = f[:limite + 1].rsplit(" ", 1)[0]
        # cortou no meio da ideia: volta para a última vírgula/pergunta (se sobrar texto bom), senão tira o que
        # ficou pendurado ("…uma corrida tão")
        m = max(f.rfind(","), f.rfind("?"), f.rfind("!"), f.rfind(";"))
        if m >= 18:
            f = f[:m + (1 if f[m] in "?!" else 0)]
    ps = f.split()
    while ps and ps[-1].lower().strip(",.?!") in (
            _FRACO_FIM | (_PENDURA_CORTE | _FRACO_FIM_EXTRA if cortado else set())):
        ps.pop()
    f = " ".join(ps).strip(" ,;:-")
    return f[:1].upper() + f[1:] if f else f


def _pontos_frase(fr: dict, g: str) -> float:
    novidade = 1.5 if re.search(r"\b(nova|novo|come[çc]a|primeira vez|amanh[ãa]|novidade|mudan[çc]a|jornada)\b",
                                fr["texto"], re.I) else 0
    return (fr["pos"] - fr["neg"] + (1 if re.search(r"\d", g) else 0) + (1 if "?" in fr["texto"] else 0) + novidade)


def _frase_forte(c: dict, neutro: bool = False) -> list:
    if neutro:
        return _fortes_neutro(c)
    out = []
    for fr in c["frases"]:
        if fr["gps"]:
            continue
        g = limpar(fr["texto"])
        if len(g) < 12:
            continue
        cabe = len(limpar(fr["texto"], 999)) <= LIMITE + 4
        out.append((_pontos_frase(fr, g) + (1.5 if cabe else 0), g))
    out.sort(key=lambda x: -x[0])
    return [g for _, g in out]


# "No meu primeiro ano de empresa eu faturei 2 milhões de reais" não cabe; de "eu" em diante cabe e diz tudo
_DEPOIS_DO_EU = re.compile(r"^(?:n[oa]s?|em|com|de|depois|antes|ontem|hoje|agora|amanh[ãa]|por|para|pra)\b[^,.;:!?]{2,40}?\s"
                           r"(?=(?:eu|a gente|n[óo]s)\s)", re.I)
_PESO_CORTE = {"inteira": 2.5, "parte": 1.0, "cortada": -1.5}


def _fortes_neutro(c: dict) -> list:
    """Ganchos tirados da fala num canal que não é de motorista, do melhor para o pior: a frase que cabe INTEIRA vale mais;
    a que só caberia quebrada fica de fora. Sem repetidas, sem conversa com quem assiste ("deixa nos comentários") e com
    as que podem ter o nome de alguém ("duvida", heuristica.nivel_publico) por último."""
    out, vistos = [], set()
    for n, fr in enumerate(c["frases"]):
        t = fr["texto"]
        if fr["gps"] or _FORA_EDICAO.search(t):
            continue
        g, corte = _recortar(t)
        if corte in ("cortada", "quebrada") and (m := _DEPOIS_DO_EU.match(t)):
            g2, corte2 = _recortar(t[m.end():])
            if corte2 in ("inteira", "parte"):
                g, corte = g2, "parte"
        if corte == "quebrada" or len(g) < 12 or repetida(g) or CUMPRIMENTO.search(g):
            continue
        out.append((bool(fr.get("duvida")), -_pontos_frase(fr, g) - _PESO_CORTE[corte], n, g))
    return [g for *_, g in sorted(out) if not (g.lower().rstrip("!?.… ") in vistos or vistos.add(g.lower().rstrip("!?.… ")))]


# ------------------------------------------------------------------ descrição e hashtags
DESC = {
    "corrida_valor": "TOCOU UMA CORRIDA DE {V}{PRA} E EU NEM PENSEI DUAS VEZES. VOCÊ ACEITARIA?",
    "fechamento": "FECHAMENTO DO DIA: {H_TXT}{V_TXT}. VALEU A PENA OU NÃO?",
    "publico_faturamento": "{KM_TXT} RODADOS HOJE. CHUTA AÍ NOS COMENTÁRIOS QUANTO EU FATUREI",
    "dinamico_parado": "O APP TODO VERMELHO DE DINÂMICO E NÃO TOCA NADA. ISSO JÁ ACONTECEU COM VOCÊ?",
    "dinamico_sobe": "ESPEREI NO LUGAR CERTO E O DINÂMICO SUBIU. ESTRATÉGIA É TUDO",
    "desabafo": "{H_TXT}NA RUA. NO VÍDEO PARECE FÁCIL, MAS NÃO É",
    "lugar": "UMA CORRIDA E OLHA ONDE EU VIM PARAR{LUG_TXT}",
    "categoria": "O X TÁ PAGANDO IGUAL O COMFORT EM ALGUMAS CORRIDAS. VOCÊS TAMBÉM PERCEBERAM?",
    "meta": "A META DE HOJE TÁ DADA. SERÁ QUE EU CONSIGO?",
    "km_dia": "{KM_TXT} EM UM DIA SÓ. RODAMOS COM FORÇA",
    "erro": "ERREI O CAMINHO NO MEIO DA CORRIDA KKKKK",
    "passageiro_dinheiro": "O PASSAGEIRO ME CONTOU UMA HISTÓRIA DE SUPERAÇÃO",
    "abastecer": "QUANTO UM MOTORISTA DE APP GASTA DE COMBUSTÍVEL NUM DIA",
}
TAGS = {
    "corrida_valor": "#corridalonga #uber", "fechamento": "#faturamento #quantoganhaumuber",
    "publico_faturamento": "#faturamento #desafio", "dinamico_parado": "#dinamico #uber",
    "dinamico_sobe": "#dinamico #dicasdemotorista", "desabafo": "#vidademotorista #rotina",
    "lugar": "#viagem #corridalonga", "categoria": "#uberx #ubercomfort", "meta": "#meta #uber",
    "km_dia": "#vidademotorista #estrada", "erro": "#humor #perrengue", "abastecer": "#combustivel #etanol",
}


# 1.7.4: fora do canal de motorista a descrição é a própria fala, em letra normal (frase_dita). Só a pergunta ao público
# tem molde, porque quem pergunta "chuta quanto eu ganhei" quer mesmo o palpite nos comentários
DESC_GENERICO = {"publico_faturamento": "Chuta aí nos comentários quanto deu"}


# descrição de reserva (sempre pronta para postar: nunca um pedaço de frase)
DESC_RESERVA = {
    "dinamico_sobe": ["CORRIDA CURTA PRA SAIR DO LUGAR E PEGAR O DINÂMICO DEPOIS. ESTRATÉGIA É TUDO",
                      "O DINÂMICO SUBIU E EU ESTAVA NO LUGAR CERTO"],
    "dinamico_parado": ["DINÂMICO ALTO E O APP NÃO TOCA. ISSO JÁ ACONTECEU COM VOCÊ?"],
    "abastecer": ["PARADA PRA ABASTECER NO MEIO DO DIA. QUANTO VOCÊ GASTA POR SEMANA?"],
    "corrida_valor": ["VOCÊ ACEITARIA ESSA CORRIDA?"],
    "categoria": ["VOCÊS TAMBÉM PERCEBERAM ISSO NAS CORRIDAS?"],
}
PERGUNTAS_GENERICAS = ["E VOCÊ, JÁ PASSOU POR ISSO? CONTA AQUI NOS COMENTÁRIOS", "O QUE VOCÊ FARIA NO MEU LUGAR?",
                       "COMENTA AÍ O QUE VOCÊ ACHOU", "MANDA PRA QUEM PRECISA VER ISSO"]
# 1.7.4: as mesmas, sem gritar, nos canais que não são de motorista
PERGUNTAS_NEUTRAS = ["E você, já passou por isso? Conta aqui nos comentários", "O que você faria no meu lugar?",
                     "Comenta aí o que você achou", "Manda pra quem precisa ver isso",
                     "Marca alguém que precisa ver isso", "Salva pra ver de novo depois", "Deixa a sua opinião aqui embaixo",
                     "Compartilha com quem vai entender", "O que passou pela sua cabeça vendo isso?",
                     "Faz sentido pra você? Responde aqui embaixo", "Escreve a primeira coisa que você pensou",
                     "Você concorda? Quero ler a sua opinião", "Assiste até o fim e me diz o que achou",
                     "Quem você chamaria pra ver isso?", "Quer ver mais vídeos assim? Comenta aqui",
                     "Qual parte você mais gostou?"]
# o corte fala da vida de outra pessoa (uma doença, uma perda): nada de "qual parte você mais gostou?"
DESC_HISTORIA = ["Manda pra quem precisa ouvir essa história", "Já viveu algo parecido? Conta aqui nos comentários",
                 "Deixa uma palavra de carinho nos comentários", "Compartilha com quem está passando por isso",
                 "O que você diria pra quem está vivendo isso?", "Se essa história tocou você, manda pra alguém",
                 "Conta a sua história aqui embaixo", "Salva pra ouvir de novo quando precisar",
                 "Ouve com calma e me conta o que sentiu", "Quem precisa ouvir isso hoje?",
                 "Escreve aqui uma mensagem de força", "Essa história merece chegar em mais gente"]


def descricoes_reserva(f: str, tema: str | None = "motorista") -> list:
    """Descrições prontas (molde do tipo de história do tema + perguntas genéricas), na ordem de preferência."""
    return DESC_RESERVA.get(f, []) + PERGUNTAS_GENERICAS if tema == "motorista" else list(PERGUNTAS_NEUTRAS)


def descricao(f: str, s: dict, humor: bool, tema: str | None = "motorista", texto_ctx: str = "") -> str:
    if tema != "motorista":                    # 1.7.4: sem molde com valor nem "do dia", sem maiúsculas e sem KKKKK
        return DESC_GENERICO.get(f, "")
    v = s["valores"]
    rep = {"V": _brl(max(v)) if v else "VALOR ALTO", "PRA": f" PRA {s['lugar'].upper()}" if s["lugar"] else "",
           "H_TXT": f"{s['horas']} HORAS " if s["horas"] else "", "V_TXT": f"E {_brl(max(v))} NO APP" if v else "",
           "KM_TXT": f"{int(s['km'])} KM" if s["km"] else "MUITOS KM",
           "LUG_TXT": f": {s['lugar'].upper()}" if s["lugar"] else ""}
    d = DESC.get(f)
    if f == "dinamico_sobe" and texto_ctx and re.search(r"corrid\w* (curta|pequen|ruim)", texto_ctx, re.I):
        d = DESC_RESERVA["dinamico_sobe"][0]
    if f == "abastecer" and not v:             # "quanto gasta" só quando ele fala o valor
        d = "PARADA PRA ABASTECER NO MEIO DO DIA"
    if not d:
        return ""
    d = re.sub(r"\{(\w+)\}", lambda m: rep[m.group(1)], d).replace("  ", " ").strip()
    if humor and not d.endswith("KKKKK"):
        d += " KKKKK"
    return d


def hashtags(f: str, s: dict, base: str = "", tema: str | None = "motorista") -> str:
    """Hashtags: as do canal (config "hashtags") + as do tipo de história (só as do tema ativo)."""
    extra = TAGS.get(f, "").split() if tema == "motorista" else []
    tags = (base or "").split() + extra
    if s.get("lugar") and s["lugar"] != "aeroporto":
        tags.append("#" + re.sub(r"\W", "", s["lugar"].lower().replace("ã", "a").replace("é", "e")))
    vistos, out = set(), []
    for t in tags:
        if t.lower() not in vistos:
            vistos.add(t.lower())
            out.append(t)
    return " ".join(out[:6])          # TikTok/Reels: 3-6 tags rendem mais que 15


GANCHO_RUIM = re.compile(r"^(enquanto|porque|pois|que|quando|se|embora|como|caso|apesar|já que|mesmo que)\b|"
                         r"esse foi o v[íi]deo|deixa (seu|o) like|se inscreve|at[ée] o pr[óo]ximo|tamo junto", re.I)


# 1.7.4: quando nenhuma frase do corte pode aparecer escrita (heuristica.nivel_publico) ou nenhuma serve. Vários, para
# dois cortes do mesmo lote não saírem com o mesmo (reserva_livre)
GANCHOS_RESERVA = ["Olha no que deu", "Assiste até o final", "Presta atenção nessa parte", "Não pula essa parte",
                   "Escuta só isso aqui", "Repara nesse momento", "Fica até o fim que vale a pena", "Espera só pra ver",
                   "Vem ver essa parte comigo", "Olha com atenção", "Para tudo e olha isso", "Não perde o final",
                   "Esse pedaço merece atenção", "Vê se você percebe também", "Um minuto que vale a pena",
                   "Tem que ver até o fim", "Olha só esse momento", "Assiste com calma", "Olha essa parte aqui",
                   "Guarda esse vídeo"]
GANCHO_RESERVA = GANCHOS_RESERVA[0]
# o corte fala da vida de outra pessoa: nem "ele" (pode ser ela, ou a própria mãe), nem o que foi contado
HISTORIAS_RESERVA = ["Uma história que merece ser ouvida", "Escuta essa história até o final",
                     "Essa história fica com a gente", "Uma história de verdade", "Tem história que precisa ser contada",
                     "Isso aconteceu de verdade", "Só quem viveu sabe como é", "Uma história pra ouvir com calma",
                     "Nem tudo na vida é fácil de contar", "Toda pessoa carrega uma história", "Para um minuto e escuta isso",
                     "Um pedaço da vida real", "Vale a pena ouvir até o fim", "Uma história pra pensar",
                     "Essa eu precisava dividir com vocês", "A vida muda de um dia pro outro",
                     "Ninguém imagina o que o outro passa", "Uma conversa que precisava acontecer",
                     "Respira fundo e escuta essa", "Tem coisa que a gente não esquece"]


def descricao_livre(usadas: set, historia: bool = False) -> str:
    """A primeira descrição pronta que o lote ainda não usou (`usadas` como heuristica.norm). `historia`: o corte fala da vida
    de outra pessoa. Com todas usadas, repete a mais antiga: nunca um "(2)" nem um pedaço colado no gancho."""
    from .heuristica import norm
    todas = DESC_HISTORIA if historia else PERGUNTAS_NEUTRAS
    return next((d for d in todas if norm(d) not in usadas), todas[len(usadas) % len(todas)])


def reserva_livre(usados: set, reservas: list | None = None) -> str:
    """O primeiro texto de reserva que o lote ainda não usou (`usados` em minúsculas). Só com todos usados vem um "(2)"."""
    todos = reservas or GANCHOS_RESERVA
    k = 1
    while True:
        for r in todos:
            t = r if k == 1 else f"{r} ({k})"
            if t.lower() not in usados:
                return t
        k += 1


def _descricao_inteira(c: dict, f: str, tema: str | None, humor: bool) -> str:
    """Descrição sem molde: a frase mais forte do corte se ela for COMPLETA (termina em . ! ?), senão a descrição
    de reserva do tipo de história ou uma pergunta genérica. Nunca um pedaço de frase."""
    neutro = tema != "motorista"
    for fr in sorted([x for x in c.get("frases") or [] if not x.get("gps") and not x.get("lixo")],
                     key=lambda x: (bool(neutro and x.get("duvida")), -(x.get("pos", 0) - x.get("neg", 0)))):
        if fim_de_frase(fr["texto"]) and len(fr["texto"].split()) >= 6:
            if neutro:                         # como foi dita: sem gritar e sem KKKKK
                d = frase_dita(fr["texto"])
                if 15 <= len(d) <= 160 and len({_so_palavra(w) for w in d.split()}) >= 4 and not GANCHO_RUIM.search(d) and not CUMPRIMENTO.search(d):
                    return d
                continue
            d = limpar(fr["texto"], 110).upper()
            if len(d) >= 15 and not GANCHO_RUIM.search(d):
                return d + (" KKKKK" if humor else "")
    return descricoes_reserva(f, tema)[0]


def gerar(c: dict, base_tags: str = "", tema: str | None = "motorista") -> dict:
    texto = c["texto"]
    s = slots(texto)
    f = frame(texto, s, tema)
    neutro = tema != "motorista"
    if neutro and s["lugar"] and not re.search(rf"\b(?:em|n[oa]|pr[ao]|para|de|d[oa]|até|por|pela|pelo|(?:cheg|volt|bem[- ]vind)\w* a|"
                                               rf"(?:fui|foi|vou|vai|vamos|ir) a) {re.escape(s['lugar'])}\b", texto, re.I):
        s = dict(s, lugar=None)                # "A Brasília eu vendi" (o carro), "todos os santos": não vira hashtag
    opcoes = _moldes(f, s, texto, tema) if f else []
    fortes = _frase_forte(c, neutro)
    if neutro and f:                           # 1.7.4: a frase que a pessoa disse vale mais que o molde
        opcoes = list(dict.fromkeys([g for g in fortes if _GATILHO[f].search(g)][:1] + opcoes))
    opcoes += [g for g in fortes if g not in opcoes]
    opcoes = opcoes or [GANCHO_RESERVA if neutro else limpar(texto)]
    # gancho nunca começa com oração subordinada ("Enquanto…", "Porque…") nem é fórmula de encerramento
    boas = [o for o in opcoes if not GANCHO_RUIM.search(o)]
    opcoes = boas or ([GANCHO_RESERVA] if neutro else opcoes)
    humor = bool(c.get("risada", 0) >= 0.3 or c["lex"].get("humor"))
    return {"gancho": opcoes[0], "alternativos": opcoes[1:3], "extras": opcoes[3:6], "frame": f, "slots": s,
            "descricao": descricao(f, s, humor, tema, texto) or _descricao_inteira(c, f, tema, humor),
            "hashtags": hashtags(f, s, base_tags, tema)}


# ------------------------------------------------------------------ títulos e descrição da edição completa (YouTube)
# canal de motorista de app: os de sempre
EDICAO_MOTORISTA = {
    "titulos": ["Um dia inteiro como motorista de aplicativo", "O que acontece dentro do meu carro",
                "Mais um dia rodando de aplicativo"],
    "descricao": "Mais um dia na rotina de motorista de aplicativo: corridas, histórias e perrengues."}
# 1.7.4: nos outros canais o título sai da FALA (edicao_da_fala); isto é só a reserva, quando não há frase boa
EDICAO_RESERVA = {"titulos": ["Do começo ao fim", "Tudo o que aconteceu", "O vídeo completo"],
                  "descricao": "Assista até o fim e conta nos comentários o que você achou."}
LIMITE_TITULO_EDICAO = 70          # o YouTube mostra ~70 letras do título na lista
_CHAMADA_EDICAO = "Conta nos comentários o que você achou."

# a frase em que a pessoa diz sobre o que é o vídeo ("vou ensinar vocês a fazer um bolo" → "Como fazer um bolo")
_A_QUEM = r"(?:(?:pra|para|a)?\s*(?:voc[êe]s?|a gente)\s+)?"
_VERBO = r"(?P<o>\w{2,}(?:ar|er|ir|[pP][oô]r)\s+\S.*)"
_ENSINA = re.compile(r"\b(?:vou|vamos|vim|quero|resolvi)\s+(?:(?:te|lhes?|vos)\s+)?(?:"
                     rf"(?:ensinar|aprender)\s+{_A_QUEM}(?:a|como)|(?:mostrar|explicar)\s+{_A_QUEM}como)"
                     rf"\s+(?:se\s+)?{_VERBO}", re.I)
_SOBRE = re.compile(r"\b(?:(?P<papo>conversa|papo|epis[óo]dio)|assunto|v[íi]deo|tema|(?:vou|vamos|quero)(?: \w+)? falar)"
                    r"(?:\s+(?:de|hoje|é|vai|ser|um|pouco|aqui|com|voc[êe]s?))*\s+sobre\s+"
                    r"(?!(?:isso|ele|ela|eles|elas|tudo|que)\b)(?P<o>\S.*)", re.I)
_RECEITA = re.compile(r"\b(?P<o>(?:receita|passo a passo)\s+d[eoa]s?\s+\S.*?)(?=\s+(?:é|foi|que|fica|ficou|t[áa]|"
                      r"est[áa]|do jeito|e eu|a gente|para|pra)\b|[.,;:!?]|$)", re.I)
_PLANO = re.compile(r"^(?:hoje|agora)\b.*\b(?:vou|vamos|a gente vai|meta|dia de|desafio|primeira vez)\b|"
                    r"\b(?:desafio|minha meta)\b", re.I)
# conversa com quem assiste e abertura: não é título nem descrição
_FORA_EDICAO = re.compile(r"bem[- ]vind|coment[áa]rio|se inscrev|\blike\b|sininho|pr[óo]ximo v[íi]deo|pr[óo]xima vez|"
                          r"segue (o|a|l[áa])|compartilh|me segu|link na|voltando ao|^\W*(?:ent[ãa]o,? )?vamos come[çc]ar\b", re.I)


# "Ela custou 90 reais": sozinha, ninguém sabe do que é
_SOLTA = re.compile(r"(?:el[ea]s?|isso|aquil[oa]|del[ea]s?|nel[ea]s?|também|depois)\b", re.I)


def _maiuscula(t: str) -> str:
    return t[:1].upper() + t[1:] if t else t


# "Eu nunca vou ensinar vocês a roubar", "minha mãe não me passou a receita": o contrário do que o título diria
_NEGADO = re.compile(r"\b(?:n[ãa]o|nunca|jamais|nem|ningu[ée]m)\s+(?:[^\s,.;:!?]+\s+){0,4}$", re.I)


def _titulo_do_assunto(texto: str) -> str:
    """Título tirado da frase em que a pessoa anuncia o assunto, ou "" (não achou)."""
    texto = _sem_gritar(texto)
    for rx, molde in ((_ENSINA, "Como {}"), (_RECEITA, "{}"), (_SOBRE, "{}")):
        m = rx.search(texto)
        if not m or _NEGADO.search(texto[:m.start()]):
            continue
        o = m.group("o") if rx is not _SOBRE else re.split(r"[,;:.!?](?:\s|$)", m.group("o"))[0] + "."
        o, corte = _recortar(o, LIMITE_TITULO_EDICAO - 5)
        if corte != "quebrada" and len(o.split()) >= 2 and len(o) >= 10:
            t = _maiuscula(molde.format(o[:1].lower() + o[1:] if molde != "{}" else o))
            if rx is _SOBRE and m.group("papo") and len(t) <= 40 and corte != "cortada":      # "Começar do zero" sozinho é curto demais
                t += ": a conversa completa"
            return t
    return ""


def edicao_da_fala(frases: list) -> dict:
    """{"titulos": [3], "descricao"} da edição completa sem IA, tirados da própria fala: o assunto anunciado
    ("Como fazer um bolo de cenoura") e as frases completas mais fortes. `frases`: as do vídeo que podem aparecer
    escritas (heuristica já tirou GPS, oração, palavrão, dado pessoal e nome de terceiro), em ordem de exibição, no
    formato de heuristica.frases. Sem frase boa: EDICAO_RESERVA (textos neutros)."""
    titulos, assunto_txt, cands = [], "", []
    for n, fr in enumerate(frases):
        t = " ".join(str(fr.get("texto") or "").split())
        t = _maiuscula(re.sub(r"^que isso[,!.]?\s+", "", t, flags=re.I))      # "Que isso, eu não acredito" (só a reação)
        if len(t.split()) < 4 or t.endswith(("...", "…")):
            continue
        inteira, duvida = fim_de_frase(t), bool(fr.get("duvida"))
        if not titulos and n < 40 and not duvida:
            a = _titulo_do_assunto(t)
            if a:
                titulos.append(a)
                assunto_txt = t if inteira and not duvida and len(t) <= 160 and not _FORA_EDICAO.search(t) else ""
                continue
        if _FORA_EDICAO.search(t):
            continue
        g, corte = _recortar(t, LIMITE_TITULO_EDICAO)
        if corte == "quebrada" or len(g) < 15 or repetida(g) or GANCHO_RUIM.search(g) or CUMPRIMENTO.search(g):
            continue
        cabe = inteira and (corte == "inteira" or len(_recortar(t, 999)[0]) <= LIMITE_TITULO_EDICAO + 4)
        pontos = (fr.get("pos", 0) - fr.get("neg", 0) + 1.0 * bool(re.search(r"\d", g)) + 1.5 * ("?" in t) + 1.0 * ("!" in t)
                  + 2.5 * cabe + 2.0 * bool(_PLANO.search(t)) + (1.0 if 25 <= len(g) <= 60 else 0.0)
                  - 4.0 * bool(_SOLTA.match(g)) - 1.5 * (corte == "cortada"))
        cands.append((duvida, -pontos, n, g, frase_dita(t) if inteira and 20 <= len(t) <= 160 else ""))
    fortes = [c for c in sorted(cands) if -c[1] >= 1.5]        # a dúvida (pode ter nome de gente) fica por último
    vistos = {t.lower() for t in titulos}
    for _, _, _, g, _ in fortes:
        if len(titulos) >= 3:
            break
        if g.lower() not in vistos:
            vistos.add(g.lower())
            titulos.append(g)
    # descrição: o assunto e até 2 frases fortes COMPLETAS (nunca pedaço de frase), na ordem do vídeo. Ela vai para o
    # YouTube sem ninguém escolher: a frase em dúvida só entra se não houver nenhuma outra
    certas = [c for c in fortes if not c[0]] or fortes
    frases_desc = sorted([c for c in certas if c[4] and not c[4].endswith("?") and not _SOLTA.match(c[3])]
                         [:4 if assunto_txt else 3], key=lambda c: c[2])
    corpo = ([frase_dita(assunto_txt)] if assunto_txt else []) + [c[4] for c in frases_desc if c[3] != (titulos or [""])[0]][:2]
    corpo = [t for k, t in enumerate(corpo) if not repetida(t) and t not in corpo[:k]]
    if not titulos:
        return {"titulos": list(EDICAO_RESERVA["titulos"]), "descricao": EDICAO_RESERVA["descricao"]}
    titulos += [t for t in EDICAO_RESERVA["titulos"] if t.lower() not in vistos][:3 - len(titulos)]
    return {"titulos": titulos[:3],
            "descricao": " ".join(corpo + [_CHAMADA_EDICAO]) if corpo else EDICAO_RESERVA["descricao"]}


# ------------------------------------------------------------------ capítulos do vídeo longo (YouTube)
CAP = {"corrida_valor": "Corrida de {V}{PRA}", "fechamento": "Fechamento do dia", "publico_faturamento": "Quanto faturei?",
       "dinamico_parado": "Parado esperando corrida", "dinamico_sobe": "O dinâmico subiu", "desabafo": "{H}h na rua",
       "lugar": "Chegando em {LUG}", "categoria": "X pagando igual Comfort", "meta": "A meta do dia",
       "km_dia": "{KM} rodados", "erro": "Errei o caminho", "abastecer": "Parada no posto",
       "passageiro_dinheiro": "Papo com o passageiro"}
# 1.7.4: canal que não é de motorista. Só os tipos que dizem mesmo do que é a parte ("Errei o caminho" saía numa receita
# por causa de um "eu errei" no meio); nos outros o nome vem da fala (heuristica_v1._nome_capitulo, capitulos._da_fala)
CAP_GENERICO = {"fechamento": ("O resultado do dia", do_dia), "meta": ("A meta do dia", do_dia),
                "lugar": ("Olha onde eu vim parar", lambda fr: _tem(fr, r"\bvim parar"))}


def capitulo(texto: str, posicao: str = "", tema: str | None = "motorista", solto: bool = False) -> str:
    """Nome de capítulo ≤ 32 caracteres. posicao: 'primeiro' | 'ultimo' | ''.
    solto: grupo que chegou sem nome do roteiro (capitulos.montar). No canal motorista ele sempre foi lido pelas regras
    gerais da 1.7.3 (sem corrida/dinâmico) e continua assim: _frame_solto_motorista."""
    if re.search(r"bem[- ]vind|iniciando|come[çc]ando", texto, re.I) and posicao == "primeiro":
        return "Começando o dia" if tema == "motorista" else "Abertura"
    if re.search(r"deixa (seu|o) like|se inscreve|pr[óo]ximo v[íi]deo", texto, re.I):
        return "Encerramento"
    s = slots(texto)
    if tema != "motorista":
        f = frame(texto, s, tema)
        nome, dito = CAP_GENERICO.get(f, ("", None))
        return nome if nome and dito(_frase_do_tipo(f, texto)) else ""
    f = _frame_solto_motorista(texto, s) if solto else frame(texto, s, tema)
    if f in CAP:
        rep = {"V": _brl(max(s["valores"])) if s["valores"] else "", "PRA": f" pra {s['lugar']}" if s["lugar"] else "",
               "H": str(s["horas"] or ""), "LUG": s["lugar"] or "", "KM": f"{int(s['km'])} km" if s["km"] else ""}
        nome = re.sub(r"\{(\w+)\}", lambda m: rep[m.group(1)], CAP[f]).strip()
        if len(nome) >= 6 and "{" not in nome and not nome.startswith(("h ", "Corrida de pra")):
            return nome[:32]
    return ""


# ------------------------------------------------------------------ emojis de reação (regras + tempo)
EMO_REGRAS = [   # (prioridade, emoji, padrão) — prioridade maior ganha quando dois caem perto
    (9, "susto", r"(voc[êe]|c[êe]) é louco|\bcaraca\b|\bcaramba\b|o que é isso|n[ãa]o é poss[íi]vel|\bmeu deus\b(?! (seja|me|aben))"),
    (8, "olhos", r"olha (isso|onde|lá|como|o dinâmico)|t[áa] vendo"),
    (8, "dinheiro", r"\d[\d.,]* ?(e (cacetada|poucos?) )?(reais|mangotes|conto)|R\$ ?\d|\bmil e \w+ e \w+"),
    (8.5, "raiva", r"n[ãa]o toca nada|vai tomar banho|puta que pariu"),
    (7, "choro", r"n[ãa]o é f[áa]cil|coluna chora|\bquebrado\b|cansa[çc]o bateu"),
    (6, "fogo", r"a milh[ãa]o|dobro da meta|\bbombando\b|violento|\bchama!"),
    (6, "pensando", r"quanto será|qual (que )?é o chute|chuta a[íi]|será que"),
    (5, "vergonha", r"\berrei\b|\besqueci\b"),
    (5, "carro", r"\d+ ?quil[ôo]metros|\d+ ?km\b"),
    (4, "palmas", r"\bconseguimos\b|bati a meta|gra[çc]as a deus"),
]


EMO_REGRAS.sort(key=lambda r: -r[0])


def emojis(c: dict, inicio_min: float = 3.0, distancia: float = 4.0, maximo: int = 3,
           tema: str | None = "motorista") -> list:
    """Regras: risada detectada (CED/YAMNet) > surpresa > dinheiro > ...; o emoji entra no FIM da frase que o
    disparou (a reação vem depois da fala), nunca nos 3 primeiros segundos (o gancho está na tela), no mínimo
    4 s entre um e outro, no máximo 1 a cada 15 s e 3 por corte, e nunca o mesmo duas vezes seguidas."""
    a, b = c["a"], c["b"]
    cand = []
    for t, sc in c.get("risadas_t", []):
        cand.append((10, round(t, 2), "chorando_de_rir" if sc >= 0.5 else "risada"))
    for fr in c["frases"]:
        if fr["gps"]:
            continue
        for prio, nome, pad in EMO_REGRAS:
            if nome == "carro" and tema != "motorista":        # "5 km de trilha" não ganha um carro na tela
                continue
            if re.search(pad, fr["texto"], re.I):
                cand.append((prio, round(min(fr["fim"] + 0.1, b - 0.5), 2), nome))
                break
    teto = min(maximo, max(1, int((b - a) / 15)))
    out = []
    for prio, t, nome in sorted(cand, key=lambda x: (-x[0], x[1])):
        if t - a < inicio_min or len(out) >= teto:
            continue
        if any(abs(t - e["tempo"]) < distancia for e in out):
            continue
        out.append({"video": c["video"], "tempo": t, "emoji": nome})
    out.sort(key=lambda e: e["tempo"])
    for k in range(1, len(out)):                       # nunca o mesmo emoji duas vezes seguidas
        if out[k]["emoji"] == out[k - 1]["emoji"]:
            out[k]["emoji"] = "cem" if out[k]["emoji"] != "cem" else "fogo"
    return out
