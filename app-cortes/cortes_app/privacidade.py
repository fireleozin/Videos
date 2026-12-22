"""Dados pessoais na fala (grátis, offline): endereço, telefone, CPF, placa, CEP e nome de passageiro dito pela voz
do app de corrida ("desembarque de Fulano"). O app esconde na legenda (•••) e silencia no áudio.

`tem_contato` é para o que fica escrito e público (título, descrição, capítulo): além do celular, barra telefone fixo
e e-mail. Esses dois não ganham bipe: num título, o engano só troca a frase por outra; no áudio, cortaria a fala.
"""
import re

PADROES = {
    # nome da rua em palavras com inicial maiúscula (ex.: "rua Horácio de Carvalho, 160") seguido do número
    "endereço": re.compile(r"\b(?i:rua|avenida|av\.?|travessa|alameda|estrada|rodovia|praça)\s+"
                           r"(?:[A-ZÁ-Ú][\wÀ-ú]+|d[aeo]s?)(?:\s+(?:[A-ZÁ-Ú][\wÀ-ú]+|d[aeo]s?)){0,4},?\s*(?:n[º°o]?\s*)?\d{1,5}\b"),
    "telefone": re.compile(r"\b(\(?\d{2}\)?\s?)?9\d{4}[-\s]?\d{4}\b"),
    "cpf": re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"),
    "placa": re.compile(r"\b[A-Z]{3}[-\s]?\d[A-Z0-9]\d{2}\b"),
    "cep": re.compile(r"\b\d{5}-\d{3}\b"),
    "nome": re.compile(r"\b(?:[Ee]mbarque|[Dd]esembarque|[Bb]uscar|[Pp]assageir[oa])\s+(?:de|do|da)?\s*"
                       r"([A-ZÁ-Ú][a-zá-ú]+(?:\s+[A-ZÁ-Ú][a-zá-ú]+)?)"),
}

# 1.7.4: celular com o 9 separado ("11 9 8765-4321", "9 8765 4321") ou com pontos ("11 98765.4321"). O jeito junto
# ("98765-4321") continua em PADROES, igual ao de antes
_DDD = r"\(?[1-9][1-9]\)?[\s.-]?"
_ANTES, _DEPOIS = r"(?<![\w.,:/-])", r"(?!\w|[.,:/-]\d)"
_CELULAR = re.compile(rf"{_ANTES}(?P<ddd>{_DDD})?9(?:[\s.-](?P<a>\d{{4}})[-\s.]?(?P<b>\d{{4}})|\d{{4}}\.\d{{4}}){_DEPOIS}")
_FIXO = re.compile(rf"{_ANTES}(?P<ddd>{_DDD})?(?P<a>[2-5]\d{{3}})(?P<sep>[-\s.])(?P<b>\d{{4}}){_DEPOIS}")
_EMAIL = re.compile(r"[\w.+-]{1,64}\s?@\s?[\w-]{1,64}(?:\.[\w-]{1,30})*\.(?:com|net|org|br|edu|gov|io|me)\b|"
                    r"\barroba\s[\w-]{1,64}\s?(?:\.|\bponto\b)\s?(?:com|net|org|br)\b", re.I)
# número que não é telefone: preço antes, unidade depois ou número de pedido ("faça o pedido no 9 8765…" É telefone)
_DINHEIRO = re.compile(r"(?:R\$|US\$|€)\s?$")
_UNIDADE = re.compile(r"\s?(?:%|(?:reais|real|mil|milh(?:ão|ões)|km|quil[ôo]\w*|metros?|kg|gramas?|litros?|ml|pessoas|horas?|"
                      r"minutos|segundos|pontos|passos|calorias|vezes|seguidores|inscritos|visualiza\w+)\b)", re.I)
_PEDIDO = re.compile(r"\b(?:pedido|protocolo|encomenda|comanda|senha|c[óo]digo|ordem|nota|rastreio|processo)"
                     r"(?:\s+(?:de|do|da|o|a|n[úu]mero|n[º°.]|pedido|compra|servi[çc]o|fiscal|é|era|foi)|\s*[#:])*\s*#?$", re.I)
_CONTATO = re.compile(r"\b(?:telefone|fone|fixo|celular|whats\w*|zap|contato|lig(?:a|ar|ue|uem)|cham(?:a|ar|e|em))\b[^.!?]{0,25}$",
                      re.I)
_ANO = re.compile(r"(?:19|20)\d\d")


def _telefone(m: re.Match, texto: str) -> bool:
    """Os números achados são telefone, e não preço, quilometragem, ano ou número de pedido?"""
    antes = texto[max(0, m.start() - 45):m.start()]
    if _DINHEIRO.search(antes) or _PEDIDO.search(antes) or _UNIDADE.match(texto, m.end()):
        return False
    ddd, a, b = m.group("ddd") or "", m.group("a"), m.group("b")
    if not a or "(" in ddd or _CONTATO.search(antes) or (ddd and m.re is _CELULAR):
        return True
    # sem DDD: dois anos ("9 2024 2025", "2024-2025") ou dois números redondos ("9 1500 2000", "2000-3000") não são
    return not (_ANO.fullmatch(a) and _ANO.fullmatch(b)) and not (a.endswith("00") and b.endswith("00"))


def _celulares_separados(texto: str) -> list:
    return [m for m in _CELULAR.finditer(texto) if _telefone(m, texto)]


def tem_contato(texto: str) -> bool:
    """Tem celular, telefone fixo ou e-mail? Para o que será escrito e público (título, descrição, capítulo)."""
    texto = " ".join(str(texto or "").split())
    if PADROES["telefone"].search(texto) or _celulares_separados(texto) or _EMAIL.search(texto):
        return True
    for m in _FIXO.finditer(texto):
        # "3456 7890" separado por espaço só conta com o DDD entre parênteses ou depois de "telefone", "liga"…
        if (m.group("sep") == "-" or "(" in (m.group("ddd") or "")
                or _CONTATO.search(texto[max(0, m.start() - 45):m.start()])) and _telefone(m, texto):
            return True
    return False


def trechos_sensiveis(palavras: list) -> list:
    """[(ini, fim, tipo)] no tempo do vídeo, a partir das palavras da transcrição [[ini, fim, palavra, prob]]."""
    if not palavras:
        return []
    texto, posicoes = "", []
    for i, w in enumerate(palavras):
        if texto:
            texto += " "
        posicoes.append((len(texto), len(texto) + len(str(w[2])), i))
        texto += str(w[2])
    out = []
    achados = [(tipo, m) for tipo, padrao in PADROES.items() for m in padrao.finditer(texto)]
    for tipo, m in achados + [("telefone", m) for m in _celulares_separados(texto)]:
        a, b = (m.start(1), m.end(1)) if tipo == "nome" else (m.start(), m.end())
        idx = [i for ini, fim, i in posicoes if ini < b and fim > a]
        if idx:
            out.append((float(palavras[idx[0]][0]) - 0.05, float(palavras[idx[-1]][1]) + 0.05, tipo))
    out.sort()
    juntos = []
    for t in out:
        if juntos and t[0] <= juntos[-1][1]:
            juntos[-1] = (juntos[-1][0], max(juntos[-1][1], t[1]), juntos[-1][2])
        else:
            juntos.append(t)
    return juntos


def dentro(t: float, trechos: list) -> bool:
    return any(a <= t < b for a, b, _ in trechos)
