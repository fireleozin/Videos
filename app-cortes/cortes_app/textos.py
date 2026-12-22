"""Textos sem IA: gancho (≤ 42 caracteres, sem reticências), ganchos alternativos, descrição do post, hashtags,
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


def _frame(texto: str, s: dict, tema: str | None) -> str:
    t = texto
    v = s["valores"]
    if tema != "motorista":          # canal genérico: frames genéricos (sem corrida/dinâmico/categoria do app)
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


def _moldes_neutros(f: str, s: dict, texto: str) -> list:
    """1.7.4: ganchos de quem NÃO é motorista de app. Antes vários saíam dos moldes de corrida com um remendo ("Fui
    parar em X com uma corrida", "Fechamento do dia: R$ 300 no app"). Aqui só entra o que vale para qualquer canal e o
    que a própria pessoa disse (valor, distância, lugar)."""
    v = s["valores"]
    V = _brl(max(v)) if v else None
    KM = f"{int(s['km'])} km" if s["km"] else None
    LUG = s["lugar"]
    m = {
        "fechamento": [f"O resultado do dia: {V}" if V else None, "O resultado do dia"],
        "publico_faturamento": ["Quanto você acha que deu?"],
        "desabafo": ["O lado que ninguém mostra",
                     "No vídeo parece fácil. Na vida real não" if _tem(texto, r"parece") else None,
                     f"{KM} e o corpo sentiu" if KM else None],
        "lugar": ["Olha onde eu vim parar",
                  f"Vim parar em {LUG}, a {KM} de casa" if LUG and KM else None,
                  f"Fui parar em {LUG}" if LUG else None],
        "meta": [f"Meta do dia: {V}. Será que dá?" if V else None,
                 "Hoje eu vou dobrar a meta" if _tem(texto, r"dobr") else None,
                 "Será que eu bato a meta hoje?"],
        "erro": ["Errei feio aqui", "Deu ruim: eu errei"],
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
_SAUDACAO = re.compile(r"^(?:(?:bom dia|boa (?:tarde|noite)|oi+|ol[áa]|e a[íi]|fala|salve|al[ôo])(?:\s*,?\s*(?:gente|galera|"
                       r"pessoal|rapaziada|turma|povo|fam[íi]lia|meu povo|meus amigos)\b\s*[,!.]*|\s*[,!]+)\s*)+(?=\w)", re.I)
# só cumprimento: não é título, gancho nem nome de capítulo
CUMPRIMENTO = re.compile(r"^(?:tudo (?:bem|bom|certo|joia)|beleza|voltei|cheguei|como (?:é que )?(?:voc[êe]s? )?(?:est[ãa]o|"
                         r"t[ãa]o|vai|v[ãa]o))\b.{0,20}$|^(?:bom dia|boa (?:tarde|noite)|oi+|ol[áa]|e a[íi]|fala|salve)\b.{0,14}$|"
                         r"bem[- ]vind", re.I)
# começo que sai do título; "Que vista linda!" fica inteiro
_COMECO_NEUTRO = re.compile(r"^(?:(?:e aí|e|ou|mas|então|porque|opa)[, ]+|(?:bom|no (?:final|fim)(?: das contas)?|enfim|"
                            r"na verdade|por outro lado|sinceramente),\s*|que\s+(?=(?:eu|a gente|ele|ela|eles|elas|você|"
                            r"vocês|o|a|os|as|um|uma|não|já|só|se|isso|esse|essa)\b))+", re.I)
# frase longa cortada: para antes da emenda ("O voo atrasou 4 horas e eu perdi" → "O voo atrasou 4 horas")
_EMENDA = re.compile(r"^(.{15,})\s(?:e|mas|porque|pois|para|pra|quando|enquanto)\s.*$", re.I)
_FRACO_FIM_EXTRA = {"minha", "minhas", "sua", "suas", "seu", "seus", "nossas", "nossos", "dele", "dela"}
_FRACO_FIM = {"pelo", "pela", "de", "da", "do", "das", "dos", "que", "a", "o", "e", "com", "pra", "para", "no", "na",
              "em", "um", "uma", "os", "as", "se", "eu", "mas", "ou", "por", "aí", "tá", "é", "nem", "nosso", "meu"}


# palavras que só fazem sentido com o que vem depois: título cortado não pode terminar nelas
_PENDURA_CORTE = {"tão", "tao", "muito", "mais", "menos", "bem", "meio", "bastante", "super", "nem", "não", "nao",
                  "quase", "tipo", "pelo", "pela", "onde", "quando", "porque", "como", "qual", "quem", "aqui", "ali"}


def limpar(f: str, limite: int = LIMITE, minusculas: bool = True, neutro: bool = False) -> str:
    """A fala virando título: sem muleta, sem conjunção no começo, cortada em palavra inteira até `limite` letras.
    neutro: canal que não é de motorista (VICIOS_NEUTRO)."""
    if minusculas:                 # "nosso KM Isso" -> "isso"
        f = re.sub(r"(?<=[a-zà-ú,]) ([A-ZÀ-Ú])(?=[a-zà-ú])", lambda m: " " + m.group(1).lower(), f)
    for l in LUGARES:
        f = re.sub(rf"\b{l.lower()}\b", l, f)
    completa = neutro and fim_de_frase(f)         # "A prova está aí!", "Quem fez fui eu!": o fim não está pendurado
    if neutro:
        f = _SAUDACAO.sub("", re.sub(r"\bdeus\b", "Deus", f))
    f = (VICIOS_NEUTRO if neutro else VICIOS).sub("", f)
    f = re.sub(r"\s+([,?!.])", r"\1", re.sub(r"\s{2,}", " ", f)).strip(" ,.;:-")
    f = (_COMECO_NEUTRO.sub("", f) if neutro else
         re.sub(r"^(e|ou|mas|então|bom|opa|e aí|porque|que)[, ]+", "", f, flags=re.I)).strip(" ,")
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
        elif neutro and (em := _EMENDA.match(f)) and len(em.group(1)) >= 0.4 * len(f):
            f = em.group(1)
    ps = f.split()
    while ps and (cortado or not completa) and ps[-1].lower().strip(",.?!") in (
            _FRACO_FIM | (_PENDURA_CORTE | _FRACO_FIM_EXTRA if cortado else set())):
        ps.pop()
    f = " ".join(ps).strip(" ,;:-")
    return f[:1].upper() + f[1:] if f else f


def _frase_forte(c: dict, neutro: bool = False) -> list:
    out = []
    for fr in c["frases"]:
        if fr["gps"]:
            continue
        g = limpar(fr["texto"], neutro=neutro)
        if len(g) < 12 or (neutro and CUMPRIMENTO.search(g)):
            continue
        cabe = len(limpar(fr["texto"], 999, neutro=neutro)) <= LIMITE + 4
        novidade = 1.5 if re.search(r"\b(nova|novo|come[çc]a|primeira vez|amanh[ãa]|novidade|mudan[çc]a|jornada)\b",
                                    fr["texto"], re.I) else 0
        out.append((fr["pos"] - fr["neg"] + (1 if re.search(r"\d", g) else 0) + (1 if "?" in fr["texto"] else 0)
                    + (1.5 if cabe else 0) + novidade, g))
    out.sort(key=lambda x: -x[0])
    return [g for _, g in out]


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


DESC_GENERICO = {
    "fechamento": "RESULTADO DO DIA: {H_TXT}{V_TXT}. VALEU A PENA OU NÃO?",
    "publico_faturamento": "CHUTA AÍ NOS COMENTÁRIOS QUANTO DEU",
    "desabafo": "{H_TXT}NA LUTA. NO VÍDEO PARECE FÁCIL, MAS NÃO É",
    "lugar": "OLHA ONDE EU VIM PARAR{LUG_TXT}",
    "meta": "A META DE HOJE TÁ DADA. SERÁ QUE EU CONSIGO?",
}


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


def descricoes_reserva(f: str, tema: str | None = "motorista") -> list:
    """Descrições prontas (molde do tipo de história do tema + perguntas genéricas), na ordem de preferência."""
    return (DESC_RESERVA.get(f, []) if tema == "motorista" else []) + PERGUNTAS_GENERICAS


def descricao(f: str, s: dict, humor: bool, tema: str | None = "motorista", texto_ctx: str = "") -> str:
    v = s["valores"]
    rep = {"V": _brl(max(v)) if v else "VALOR ALTO", "PRA": f" PRA {s['lugar'].upper()}" if s["lugar"] else "",
           "H_TXT": f"{s['horas']} HORAS " if s["horas"] else "", "V_TXT": f"E {_brl(max(v))} NO APP" if v else "",
           "KM_TXT": f"{int(s['km'])} KM" if s["km"] else "MUITOS KM",
           "LUG_TXT": f": {s['lugar'].upper()}" if s["lugar"] else ""}
    if tema != "motorista":                    # 1.7.4: "E R$ 300 NO APP" é do motorista; aqui, só o valor
        rep["V_TXT"] = f"{'E ' if s['horas'] else ''}{_brl(max(v))}" if v else ""
    d = DESC.get(f) if tema == "motorista" else DESC_GENERICO.get(f)
    if f == "dinamico_sobe" and tema == "motorista" and texto_ctx and re.search(r"corrid\w* (curta|pequen|ruim)", texto_ctx,
                                                                                  re.I):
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


GANCHO_RESERVA = "Olha no que deu"      # 1.7.4: nenhuma frase do corte pode aparecer escrita (heuristica.frase_publica)


def _descricao_inteira(c: dict, f: str, tema: str | None, humor: bool) -> str:
    """Descrição sem molde: a frase mais forte do corte se ela for COMPLETA (termina em . ! ?), senão a descrição
    de reserva do tipo de história ou uma pergunta genérica. Nunca um pedaço de frase."""
    for fr in sorted([x for x in c.get("frases") or [] if not x.get("gps") and not x.get("lixo")],
                     key=lambda x: -(x.get("pos", 0) - x.get("neg", 0))):
        if fim_de_frase(fr["texto"]) and len(fr["texto"].split()) >= 6:
            d = limpar(fr["texto"], 110, neutro=tema != "motorista").upper()
            if len(d) >= 15 and not GANCHO_RUIM.search(d) and not (tema != "motorista" and CUMPRIMENTO.search(d)):
                return d + (" KKKKK" if humor else "")
    return descricoes_reserva(f, tema)[0]


_FALA_ANTES = {"publico_faturamento": re.compile(r"\bquanto\b", re.I), "erro": re.compile(r"\berrei\b", re.I)}


def gerar(c: dict, base_tags: str = "", tema: str | None = "motorista") -> dict:
    texto = c["texto"]
    s = slots(texto)
    f = frame(texto, s, tema)
    opcoes = _moldes(f, s, texto, tema) if f else []
    fortes = _frase_forte(c, tema != "motorista")
    if tema != "motorista" and f in _FALA_ANTES:       # 1.7.4: a frase que a pessoa disse vale mais que o molde
        opcoes = [g for g in fortes if _FALA_ANTES[f].search(g)][:1] + opcoes
    opcoes += [g for g in fortes if g not in opcoes]
    opcoes = opcoes or [c.get("gancho_reserva") or limpar(texto, neutro=tema != "motorista")]
    # gancho nunca começa com oração subordinada ("Enquanto…", "Porque…") nem é fórmula de encerramento
    boas = [o for o in opcoes if not GANCHO_RUIM.search(o)]
    opcoes = boas or opcoes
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
                    r"(?:\s+(?:de|hoje|é|vai|ser|um|pouco|aqui))*\s+sobre\s+"
                    r"(?!(?:isso|ele|ela|eles|elas|tudo|que)\b)(?P<o>\S.*)", re.I)
_RECEITA = re.compile(r"\b(?P<o>(?:receita|passo a passo)\s+d[eoa]s?\s+\S.*?)(?=\s+(?:é|foi|que|fica|ficou|t[áa]|"
                      r"est[áa]|do jeito|e eu|a gente|para|pra)\b|[.,;:!?]|$)", re.I)
_PLANO = re.compile(r"^(?:hoje|agora)\b.*\b(?:vou|vamos|a gente vai|meta|dia de|desafio|primeira vez)\b|"
                    r"\b(?:desafio|minha meta)\b", re.I)
# conversa com quem assiste e abertura: não é título nem descrição
_FORA_EDICAO = re.compile(r"bem[- ]vind|coment[áa]rio|se inscrev|\blike\b|sininho|pr[óo]ximo v[íi]deo|pr[óo]xima vez|"
                          r"segue (o|a|l[áa])|compartilh|me segu|link na|voltando ao", re.I)


# "Ela custou 90 reais": sozinha, ninguém sabe do que é
_SOLTA = re.compile(r"(?:el[ea]s?|isso|aquil[oa]|del[ea]s?|nel[ea]s?|também|depois)\b", re.I)


def _maiuscula(t: str) -> str:
    return t[:1].upper() + t[1:] if t else t


def _titulo_do_assunto(texto: str) -> str:
    """Título tirado da frase em que a pessoa anuncia o assunto, ou "" (não achou)."""
    for rx, molde in ((_ENSINA, "Como {}"), (_RECEITA, "{}"), (_SOBRE, "{}")):
        m = rx.search(texto)
        if not m:
            continue
        o = limpar(m.group("o"), LIMITE_TITULO_EDICAO - 5, minusculas=False, neutro=True)
        if len(o.split()) >= 2 and len(o) >= 10:
            t = _maiuscula(molde.format(o[:1].lower() + o[1:] if molde != "{}" else o))
            if rx is _SOBRE and m.group("papo") and len(t) <= 40:      # "Começar do zero" sozinho é curto demais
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
        inteira = fim_de_frase(t)
        if not titulos and n < 40:
            a = _titulo_do_assunto(t)
            if a:
                titulos.append(a)
                assunto_txt = t if inteira and len(t) <= 160 and not _FORA_EDICAO.search(t) else ""
                continue
        if _FORA_EDICAO.search(t):
            continue
        g = limpar(t, LIMITE_TITULO_EDICAO, minusculas=False, neutro=True)
        if len(g) < 15 or GANCHO_RUIM.search(g) or CUMPRIMENTO.search(g):
            continue
        cabe = inteira and len(limpar(t, 999, minusculas=False, neutro=True)) <= LIMITE_TITULO_EDICAO + 4
        pontos = (fr.get("pos", 0) - fr.get("neg", 0) + 1.0 * bool(re.search(r"\d", g)) + 1.5 * ("?" in t) + 1.0 * ("!" in t)
                  + 2.5 * cabe + 2.0 * bool(_PLANO.search(t)) + (1.0 if 25 <= len(g) <= 60 else 0.0)
                  - 4.0 * bool(_SOLTA.match(g)))
        cands.append((pontos, n, g, t if inteira and 20 <= len(t) <= 160 else ""))
    fortes = sorted(cands, key=lambda c: (-c[0], c[1]))
    vistos = {t.lower() for t in titulos}
    for c in fortes:
        if len(titulos) >= 3 or c[0] < 1.5:
            break
        if c[2].lower() not in vistos:
            vistos.add(c[2].lower())
            titulos.append(c[2])
    # descrição: o assunto e até 2 frases fortes COMPLETAS (nunca pedaço de frase), na ordem do vídeo
    frases_desc = sorted([c for c in fortes if c[3] and c[0] >= 1.5 and not c[3].endswith("?")
                          and not _SOLTA.match(c[2])][:4 if assunto_txt else 3],
                         key=lambda c: c[1])
    corpo = ([assunto_txt] if assunto_txt else []) + [c[3] for c in frases_desc if c[2] != (titulos or [""])[0]][:2]
    corpo = [_maiuscula(re.sub(r"^(?:e|mas|aí|então|bom|opa)[, ]+", "", t, flags=re.I)) for t in corpo]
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
CAP_GENERICO = {"fechamento": "O resultado do dia", "lugar": "Olha onde eu vim parar", "meta": "A meta do dia"}


def capitulo(texto: str, posicao: str = "", tema: str | None = "motorista", solto: bool = False) -> str:
    """Nome de capítulo ≤ 32 caracteres. posicao: 'primeiro' | 'ultimo' | ''.
    solto: grupo que chegou sem nome do roteiro (capitulos.montar). No canal motorista ele sempre foi lido pelas regras
    gerais (sem corrida/dinâmico) e continua assim, para os capítulos desse canal não mudarem."""
    if re.search(r"bem[- ]vind|iniciando|come[çc]ando", texto, re.I) and posicao == "primeiro":
        return "Começando o dia" if tema == "motorista" else "Abertura"
    if re.search(r"deixa (seu|o) like|se inscreve|pr[óo]ximo v[íi]deo", texto, re.I):
        return "Encerramento"
    s = slots(texto)
    f = frame(texto, s, None if solto else tema)
    if tema != "motorista":
        return CAP_GENERICO.get(f, "")
    if solto and _tem(texto, r"chut(a|e) a[íi]", r"qual (que )?é o chute"):
        f = "publico_faturamento"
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
