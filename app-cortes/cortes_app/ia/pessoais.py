"""Acha dado pessoal num texto em português falado ou escrito: telefone, CPF, RG, cartão, CEP, placa, endereço,
nome dito pela voz do aplicativo, e-mail, @, link, caminho do PC, nome de arquivo e chave.

`achar(texto)` devolve [(começo, fim, tipo)] nas posições do texto recebido. Tudo é linear no tamanho do texto: as
expressões têm repetição limitada, e os números são lidos em "peças" (um grupo de algarismos, ou um número por extenso),
juntados e comparados com o jeito de cada documento. O difícil é NÃO achar demais: dinheiro, hora, placar, receita,
quilometragem e ano têm cara de documento, então cada forma fraca só vale com uma pista por perto ("meu zap é…").
"""
from __future__ import annotations

import re
import unicodedata

# ------------------------------------------------------------------ texto normalizado, com o caminho de volta
_TRACOS = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"), "-")


def normal(texto: str) -> tuple:
    """(texto NFKC, sem letra invisível e com traço e espaço comuns; posição de cada letra no original)."""
    if texto.isascii():
        return texto, None
    out, pos, i, n = [], [], 0, len(texto)
    while i < n:
        j = i + 1
        while j < n and unicodedata.combining(texto[j]):
            j += 1
        c = texto[i:j]
        if unicodedata.category(c[0]) != "Cf":
            for x in unicodedata.normalize("NFKC", c).translate(_TRACOS):
                out.append(" " if x.isspace() and x != "\n" else x)
                pos.append(i)
        i = j
    pos.append(n)
    return "".join(out), pos


def _base(t: str) -> str:
    """Minúsculo e sem acento, com o MESMO tamanho."""
    if t.isascii():
        return t.lower()
    out = []
    for c in t:
        if ord(c) > 127:
            c = unicodedata.normalize("NFD", c)[0]
        b = c.lower()
        out.append(b if len(b) == 1 else c)
    return "".join(out)


# ------------------------------------------------------------------ chave, caminho, arquivo, link
_EXT = (r"(?:mp4|mov|mkv|avi|mp3|wav|m4a|3ga|amr|jpe?g|png|webm|webp|lrv|thm|heic|hevc|gif|pdf|docx?|xlsx?|txt|json|"
        r"csv|zip)")
_SEG = r"[^\\/:*?\"<>|\n]"                                # letra que cabe num nome de pasta (com espaço)
_CHAVE = re.compile(r"(?<![\w-])(?:sk-[\w-]{8,300}|sk_\w{12,300}|gsk_\w{8,300}|AIza[\w-]{10,300}|gh[pousr]_\w{10,300}|"
                    r"github_pat_\w{8,300}|eyJ[\w-]{8,2000}(?:\.[\w-]{2,2000}){1,2}|"
                    r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}(?!\w))")
_RAIZ_PC = (r"(?:(?<![A-Za-z])[A-Za-z]:[\\/]{1,2}(?=\w[^\\/\s]?\w)|\\\\(?=[\w.-]{2,}\\)|file:/{2,3}|%[A-Z]{4,20}%[\\/]|"
            r"(?<!\w)(?:Users|Usu[áa]rios|AppData|Documents|Downloads|Desktop)\\|"
            r"(?<![\w/.])/(?:home|Users|mnt|media|storage|sdcard)/)")
_CAMINHO = re.compile(rf"{_RAIZ_PC}(?:{_SEG}{{1,80}}[\\/]){{0,20}}(?:{_SEG}{{1,80}}?\.{_EXT}(?!\w)|[^\\/\s:*?\"<>|"
        rf"]{{0,120}})", re.I)
_ARQUIVO = re.compile(rf"(?<![\w.])"
                      rf"(?:[A-ZÀ-Ý][\w-]{{0,30}}[ _](?:d[aeo]s?[ _])?){{0,5}}[\w-]{{1,80}}\.(?i:{_EXT})(?!\w)")
_TLD = (r"(?:com|net|org|gov|edu|br|info|biz|shop|store|site|online|link|xyz|bet|dev|club|live|vip|top|pro|blog|page|"
        r"website|digital|icu|click|gg|ly|pt|us|eu|uk)")
_TLD_AMBIGUA = r"(?:me|co|tv|io|app|ai|to|is|so|la|fm|cc|ws|in|it|es|de|ar)"      # também são fim de palavra colada
_LINK = re.compile(rf"(?<!\w)h(?:tt|xx)ps?:\S{{1,500}}|(?<!\w)(?:javascript|data|vbscript):\S{{1,200}}|"
        rf"(?<!\w)www\.\S{{1,300}}|"
                   rf"(?<![\w.@-])(?:[\w-]{{1,63}}\.){{1,6}}{_TLD}(?:\.br)?(?![\w-])(?:/\S{{0,300}})?|"
                   rf"(?<![\w.@-])(?:[\w-]{{1,63}}\.){{1,6}}{_TLD_AMBIGUA}/\S{{0,300}}|"
                   rf"(?<!\w)[\w-]{{2,63}}\s\.\s(?:com|net|org|br|shop)(?=\s\.\sbr|\s*[.,;!?]|\s*$)(?:\s\.\sbr)?|"
                   r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])", re.I)
_ACESSE = re.compile(rf"\b(?:acess[ea]\w*|entr[ae]m?|clica|clique|site|link|segue|visit\w+)\b.{{0,20}}?\b"
                     rf"((?:[\w-]{{1,63}}\.){{1,6}}{_TLD_AMBIGUA})(?!\w)", re.I)
_EMAIL = re.compile(r"[\w.+-]{1,64}\s?@\s?[\w-]{1,63}(?:\s?\.\s?[\w-]{2,20}){1,4}(?!\w)|(?<![\w@])@(?!todos\b|"
        r"everyone\b)[\w][\w.]{0,40}", re.I)
_LIGA = r"(?:\s+(?:ponto|underline|underscore|traco|hifen|anderlaine)\s+[a-z0-9]{1,30}|\.[a-z]{2,10})"
_ARROBA = re.compile(rf"(?<!\w)(?:[a-z0-9._-]{{1,40}}{_LIGA}{{0,4}}\s+)?arroba[.,]?\s+(?!d[aeo]s?\b|por\b|custa|e\b|"
        rf"esta\b|ta\b)"
                     rf"[a-z0-9_-]{{2,40}}{_LIGA}{{0,4}}")
_PONTO_COM = re.compile(r"(?<!\w)(?!(?:no|ao|do|um|o|esse|este|outro|meu|cada|ponto|de|num|naquele|nesse|neste|seu|e|"
        r"a|os)\s)"
                        r"([a-z0-9-]{2,40}(?:\s+ponto\s+[a-z0-9-]{2,30})?)\s+ponto\s+(?:com|net|org|shop|br)"
                        r"(?:\s+ponto\s+br)?(?!\w)(?!\s+(?:ele|ela|eles|elas|o|a|os|as|um|uma|meu|minha|seu|sua|"
                        r"voces?|vc|ess[ea]|"
                        r"est[ea]|certeza|atraso|tod[oa]s?|muit[oa]s?|mais|gente|isso|aquel[ea]|dois|duas|cuidado|"
                        r"calma)\b)")

# ------------------------------------------------------------------ números: peças
_UN = {"zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "meia": 6,
       "sete": 7, "oito": 8, "nove": 9}
_DEZ = {"dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14, "quinze": 15, "dezesseis": 16,
        "dezessete": 17, "dezoito": 18, "dezenove": 19}
_DEZENA = {"vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70, "oitenta": 80,
           "noventa": 90}
_CENTENA = {"cem": 100, "cento": 100, "duzentos": 200, "trezentos": 300, "quatrocentos": 400, "quinhentos": 500,
            "seiscentos": 600, "setecentos": 700, "oitocentos": 800, "novecentos": 900}
_FICHA_NUM = re.compile(r"\d+|[a-z]+|[^\sa-z\d]")
_RESPIRO = {"ne", "ta", "ai", "hein", "tipo", "eh", "e", "ha", "hum", "entao", "depois", "traco"}
_DDD = {int(x) for x in (
    "11 12 13 14 15 16 17 18 19 21 22 24 27 28 31 32 33 34 35 37 38 41 42 43 44 45 46 47 48 49 51 53 "
                         "54 55 61 62 63 64 65 66 67 68 69 71 73 74 75 77 79 81 82 83 84 85 86 87 88 89 91 92 "
                         "93 94 95 96 "
                         "97 98 99").split()}
MEDIDA = re.compile(r"[\s,]*(?:reais|real|contos?|pila|paus?|mil|milh(?:ao|oes)|dolares|centavos?|pontos?|km|"
        r"quilometros?|quilos?|"
                    r"kg|gramas?|g|ml|litros?|graus|min|minutos?|segundos?|horas?|h|dias?|mes(?:es)?|anos?|metros?|m|"
                    r"vezes|"
                    r"views?|visualizacoes|inscritos|seguidores|curtidas|pessoas|caras|carros|corridas|viagens|lugares|"
                    r"por\s+(?:hora|mes|dia|semana|cento)|%|x)(?![a-z])")
_PISTA = re.compile(r"\b(?:lig[ao]u?|ligue\w*|ligar|telefon\w*|fone|celular|zap\w*|whats\w*|(?:meu|seu|dele|dela|"
        r"o) numero|"
                    r"numero (?:e|dele|dela|do|da)|contato|chama no|anota|cpf|cnpj|rg|pix|cartao)\b")
_DINHEIRO_ANTES = re.compile(r"(?:\$|\b(?:ganh\w+|fatur\w+|fiz|fez|fazer|rodei|rodou|gast\w+|saldo|deu|dar|cust\w+|"
        r"pag\w+|vale|meta|"
                             r"de|sao))\W{0,3}(?:(?:uns|quase|mais de)\s+)?$")


class _Peca:
    __slots__ = ("a", "b", "d", "falada", "meia", "sep")

    def __init__(self, a, b, d, falada, meia, sep):
        self.a, self.b, self.d, self.falada, self.meia, self.sep = a, b, d, falada, meia, sep


def _ler_falado(toks: list, i: int) -> tuple | None:
    """(algarismos, próxima ficha, tem "meia") do número por extenso que começa em i."""
    def pal(k):
        return toks[k][0] if k < len(toks) else ""

    def menor_que_mil(k):
        w = pal(k)
        if w in _CENTENA:
            v, k = _CENTENA[w], k + 1
            depois = pal(k + 1)
            if pal(k) == "e" and (depois in _DEZENA or depois in _DEZ or depois in _UN and depois != "meia"):
                r = menor_que_mil(k + 1)
                return v + r[0], r[1], False
            return v, k, False
        if w in _DEZENA:
            if pal(k + 1) == "e" and _UN.get(pal(k + 2)) and pal(k + 2) != "meia":
                return _DEZENA[w] + _UN[pal(k + 2)], k + 3, False
            return _DEZENA[w], k + 1, False
        if w in _DEZ:
            return _DEZ[w], k + 1, False
        return (_UN[w], k + 1, w == "meia") if w in _UN else None
    r = menor_que_mil(i)
    if r is None:
        return None
    v, k, meia = r
    if pal(k) == "mil" and v and not meia:
        k += 1
        j = k + 1 if pal(k) == "e" else k
        if pal(j) in _CENTENA or j > k and (pal(j) in _DEZENA or pal(j) in _DEZ or pal(j) in _UN):
            r = menor_que_mil(j)
            return str(v * 1000 + r[0]), r[1], False
        return str(v * 1000), k, False
    return str(v), k, meia


def _corridas(b: str) -> list:
    """Listas de peças seguidas. Hora (18:30), data e fração (12/03) interrompem; vírgula, ponto, traço e "né" não."""
    toks = [(m.group(), m.start(), m.end()) for m in _FICHA_NUM.finditer(b)]
    out, atual, i, sep = [], [], 0, ""

    def fecha():
        nonlocal atual, sep
        if atual:
            out.append(atual)
        atual, sep = [], ""
    while i < len(toks):
        w, a, f = toks[i]
        if w.isdigit() and w.isascii():
            # algarismo colado em letra ("v2", "18h30", "1d23") não é peça
            if (a and b[a - 1].isalpha()) or (f < len(b) and b[f].isalpha()):
                fecha()
            else:
                atual.append(_Peca(a, f, w, False, False, sep or " "))
                sep = ""
            i += 1
            continue
        r = _ler_falado(toks, i) if w.isalpha() else None
        if r and not (r[2] and i and toks[i - 1][0] == "e"):        # "sete e meia" é hora
            atual.append(_Peca(a, toks[r[1] - 1][2], r[0], True, r[2], sep or " "))
            sep, i = "", r[1]
            continue
        if atual and w in _RESPIRO and atual[-1].falada and not sep.strip(".,- "):
            sep += "~"
        elif atual and w in ".,-()_•·;+" and len(sep) < 6:
            sep += w
        else:
            fecha()
        i += 1
    fecha()
    return out


def _cpf_ok(d: str) -> bool:
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for n in (9, 10):
        r = sum(int(d[k]) * (n + 1 - k) for k in range(n)) * 10 % 11 % 10
        if r != int(d[n]):
            return False
    return True


def _luhn(d: str) -> bool:
    s = 0
    for k, c in enumerate(reversed(d)):
        v = int(c) * (1 + k % 2)
        s += v - 9 if v > 9 else v
    return s % 10 == 0


def _tel(d: str) -> str:
    """"cel11", "fixo10", "cel9", "fixo8" ou "" (sem o 55 e o 0 da frente)."""
    if len(d) in (12, 13) and d.startswith("55"):
        d = d[2:]
    if len(d) in (11, 12) and d.startswith("0") and not d.startswith("00"):
        d = d[1:]
    if len(d) >= 10 and int(d[:2]) not in _DDD:
        return ""
    if len(d) == 11:
        return "cel11" if d[2] == "9" else ""
    if len(d) == 10:
        return "fixo10" if d[2] in "2345" else ""
    if len(d) == 9:
        return "cel9" if d[0] == "9" else ""
    return "fixo8" if len(d) == 8 and d[0] in "23456789" else ""


def _contagem(d: str) -> bool:
    """"1 2 3 4…", "9 8 7…" ou um pedaço que se repete: contar, cantar, testar o microfone."""
    passos = {int(y) - int(x) for x, y in zip(d, d[1:])}
    return passos in ({1}, {-1}, {0}) or any(d == (d[:k] * len(d))[:len(d)] for k in range(1, len(d) // 2 + 1))


def _redondo(g: str) -> bool:
    return len(g) >= 2 and g.endswith("0" if len(g) <= 3 else "00")


def _ano(g: str) -> bool:
    return len(g) == 4 and g[:2] in ("19", "20")


def _classe(ps: list, antes: str, depois: str) -> str:
    """Tipo do documento que estas peças juntas formam, ou ""."""
    d, tam = "".join(p.d for p in ps), [len(p.d) for p in ps]
    if not 8 <= len(d) <= 16:
        return ""
    seps, pista = [p.sep for p in ps[1:]], bool(_PISTA.search(antes[-45:]))
    medida = bool(MEDIDA.match(depois))
    if any(p.falada for p in ps):
        return _classe_falada(ps, d, tam, pista, medida)
    quantia = not pista and (medida or bool(_DINHEIRO_ANTES.search(antes[-24:])))
    tel, traco = _tel(d), bool(seps) and "-" in seps[-1]
    if re.fullmatch(r"0[38]00\d{6,7}", d):
        return "telefone"
    if len(ps) == 1:
        return _classe_junto(d, tel, pista, quantia, antes)
    grupos = [p.d for p in ps]
    if tam == [4, 4, 4, 4]:
        return "" if all(map(_ano, grupos)) or all(map(_redondo, grupos)) or quantia and not _luhn(d) else "cartão"
    if tam == [3, 3, 3, 2]:
        return "cpf" if _cpf_ok(d) or pista or traco or seps[:2] == [".", "."] else ""
    if tam in ([5, 3], [2, 3, 3]) and traco and (len(tam) == 2 or seps[0] == "."):
        redondo = _redondo(grupos[-2]) and _redondo(grupos[-1])
        return "" if quantia or redondo and "cep" not in antes[-12:] else "cep"
    if tel and tam in ([2, 5, 4], [3, 5, 4], [2, 9], [3, 9], [2, 1, 4, 4], [2, 1, 8], [2, 2, 5, 4],
                       [2, 4, 4], [3, 4, 4],
                       [2, 8], [5, 4], [1, 4, 4], [1, 8], [4, 4], [2, 5, 2, 2]):
        return "telefone" if _telefone_escrito(tel, grupos, traco, pista, medida, quantia) else ""
    if set(tam) == {1}:
        parece = pista or (tel in ("cel11", "cel9") or _cpf_ok(d)) and not _contagem(d)
        return "telefone" if parece else ""
    if set(tam) <= {1, 2} and len(ps) >= 5 and len(d) <= 12 and int(d[:2]) in _DDD and d[2] == "9":
        return "telefone" if pista or not quantia and sum(_redondo(g) for g in grupos) < 3 else ""
    return ""


def _classe_junto(d: str, tel: str, pista: bool, quantia: bool, antes: str) -> str:
    """Um grupo só de algarismos, sem separador."""
    if len(d) == 8:
        return "cep" if d[0] == "0" or "cep" in antes[-12:] else "telefone" if pista and tel else ""
    if quantia and not (len(d) in (15, 16) and _luhn(d)):
        return ""
    if len(d) == 11:
        return "telefone" if tel else "cpf"
    if len(d) == 14:
        return "cnpj"
    if len(d) in (15, 16):
        return "cartão"
    return "telefone" if tel in ("cel9", "cel11") or tel and pista else ""


def _telefone_escrito(tel: str, g: list, traco: bool, pista: bool, medida: bool, quantia: bool) -> bool:
    if pista:
        return True
    a, b = g[-2], g[-1]
    faixa = _redondo(a) and (_redondo(b) or _ano(b)) or _ano(a) and _ano(b)       # "2500-3000", "95000 2024"
    if tel == "cel11":
        return traco and not faixa or not quantia and not faixa
    if faixa or quantia:
        return False
    if tel == "cel9":
        return traco or not _ano(b)
    return tel == "fixo10" or traco                       # "8765 4321" sem traço nem pista: pode ser qualquer coisa


def _classe_falada(ps: list, d: str, tam: list, pista: bool, medida: bool) -> str:
    tel, soltos, meia = _tel(d), set(tam) == {1}, any(p.meia for p in ps)
    com_ddd = set(tam[1:]) == {1} and int(d[:2]) in _DDD
    if meia and (soltos or tel == "cel11" or com_ddd) and len(d) <= 13:       # quem diz "meia" está ditando um número
        return "telefone"
    if pista and (tel or soltos or len(d) == 11) and not medida and not (_contagem(d) and not soltos):
        return "cpf" if len(d) == 11 and not tel else "telefone"
    redondas = sum(1 for p in ps if len(p.d) == 2 and p.d[1] == "0")
    if len(ps) >= 4 and redondas < 3 and not (soltos and _contagem(d)):
        if tel == "cel11" or len(d) == 12 and int(d[:2]) in _DDD and d[2] == "9" and set(tam) <= {1, 2}:
            return "telefone"
    if len(d) == 11 and (_cpf_ok(d) or soltos and not _contagem(d)):
        return "cpf"
    if soltos and not medida:
        if len(d) == 8 and d[0] == "0":
            return "cep"
        if tel == "cel9" and not _contagem(d):
            return "telefone"
    return ""


def _numeros(b: str) -> list:
    out = []
    for ps in _corridas(b):
        i = 0
        while i < len(ps):
            achou, soma = None, 0
            for j in range(i, min(len(ps), i + 16)):
                soma += len(ps[j].d)
                if soma > 16:
                    break
                if soma < 8:
                    continue
                tipo = _classe(ps[i:j + 1], b[max(0, ps[i].a - 48):ps[i].a], b[ps[j].b:ps[j].b + 24])
                if tipo:
                    achou = (j, tipo)
            if achou:
                j, tipo = achou
                out.append((ps[i].a - (1 if ps[i].a and b[ps[i].a - 1] in "(+" else 0), ps[j].b, tipo))
                i = j + 1
            else:
                i += 1
    return out


_OUTROS_NUM = re.compile(r"(?<!\d)\d{2}[. ]?\d{3}[. ]?\d{3}\s?/\s?\d{4}\s?-?\s?\d{2}(?!\d)|"
        r"(?<![\d.])\d{1,2}\.\d{3}\.\d{3}-[\dx](?![\w])|"
                         r"\brg\b\D{0,12}\d{1,2}[. ]?\d{3}[. ]?\d{3}[- ]?[\dx](?!\w)|"
                         r"\bnasc\w{0,8}\s(?:(?:em|no|dia)\s){0,3}\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}")

# ------------------------------------------------------------------ placa
_PLACA = re.compile(r"(?<![A-Za-zÀ-ÿ\d])([A-Za-z]{3})([-\s.•·*]{0,3})(\d)(\s?)([A-Ja-j]|"
        r"\d)(\s?)(\d)\s?(\d)(?![A-Za-zÀ-ÿ\d])")
_SOLETRADA = re.compile(r"(?<!\w)([A-Za-z])[\s,.-]{1,3}"
                        r"([A-Za-z])[\s,.-]{1,3}([A-Za-z])[\s,.-]{1,3}\d[\s,.-]{1,3}(?:[A-Ja-j]|\d)"
                        r"[\s,.-]{1,3}\d[\s,.-]{1,3}\d(?!\w)")
_PALAVRA3 = set("""
    fiz deu tem vai com sem sao por pra pro uma uns dos das nos nas mas bom bem sim nao sei vou foi era ser ter ver
    dia mes ano mil gol bmw byd fox ram jac gti gts gtr amg suv hrv crv wrv xrv fit kia gwm mit uno cbr cbx xre nxr
    mac nba nfl fps gta eua top ceo ctg iof pix oba enem inss ipva usb led cep cpf rio sul lei gas kit fui ela ele
    num seu sua meu jan fev mar abr mai jun jul ago set out nov dez paz luz sol ate ali aqui lol ufc cod ps5 aro rpm
    wps cbn fm sob faz sai pai mae tio tia bar bus van gnv etc dvd hdr iso wav gps app par pos pre sub via vez vem
    tao tal que""".split())
_LETRA_FALADA = {**{x: 1 for x in
                    "be ce efe ge aga jota ka eme ene pe erre dablio xis ipsilon alfa bravo charlie delta foxtrot "
                    "golf juliet kilo lima mike november oscar papa quebec romeo sierra tango uniform victor "
                    "whisky yankee "
                    "zulu cedilha b c d f g h j k l m n p q r s t v w x y z".split()},
                 **{x: 0 for x in "a e i o u de ele esse te ve ze que eco hotel india".split()}}


def _placas(n: str, b: str) -> list:
    out = []
    for m in _PLACA.finditer(n):
        letras, sep, d1, _, meio, _, d2, d3 = m.groups()
        num, comum = d1 + meio + d2 + d3, _base(letras) in _PALAVRA3
        pista = "placa" in b[max(0, m.start() - 24):m.start()]
        maiuscula, colada = letras.isupper(), not sep.strip(" ") and not sep or "-" in sep or "•" in sep or "·" in sep
        inteira = " " not in m.group(0)[len(letras) + len(sep):]
        if meio.isalpha():                                # Mercosul: letra no meio é forte. "das 1h30" é hora
            ok = pista or (colada or maiuscula) and not (meio in "hH" and " " in sep) and not comum or (
                "." in sep and maiuscula)
        else:
            ok = pista or not (_ano(num) or num.endswith("00") and not colada) and not comum and (
                colada and inteira or maiuscula and not MEDIDA.match(b[m.end():m.end() + 20])
                and not re.match(r"\W*[A-ZÀ-Ý]{2,}", n[m.end():m.end() + 12]))
        if ok:
            out.append((m.start(), m.end(), "placa"))
    for m in _SOLETRADA.finditer(n):
        if "".join(m.groups()).isupper() or "placa" in b[max(0, m.start() - 24):m.start()]:
            out.append((m.start(), m.end(), "placa"))
    toks = [(t.group(), t.start(), t.end()) for t in re.finditer(r"\w+", b)]
    for i in range(len(toks) - 6):
        t = [x[0] for x in toks[i:i + 7]]
        if t[0] not in _LETRA_FALADA or t[1] not in _LETRA_FALADA or t[2] not in _LETRA_FALADA:
            continue
        if all(x in _UN or x.isdigit() and len(x) == 1 for x in (t[3], t[5], t[6])) and (
                t[4] in _LETRA_FALADA or t[4] in _UN or t[4].isdigit() and len(t[4]) == 1):
            if any(_LETRA_FALADA[x] for x in t[:3]) or "placa" in b[max(0, toks[i][1] - 24):toks[i][1]]:
                out.append((toks[i][1], toks[i + 6][2], "placa"))
    return out


# ------------------------------------------------------------------ endereço
_VIA = r"(?:rua|avenida|av\.?|travessa|alameda|estrada|rodovia|praca)"
_RUA = re.compile(rf"(?<!\w)({_VIA}|"
        rf"r\.)\s+((?:\d{{1,2}}\s+de\s+)?[a-z][a-z'-]{{0,20}}(?:\s+[a-z][a-z'-]{{0,20}}){{0,5}}?)"
                  rf"(\s*[,.]?\s+(?:n(?:umero|[o°º.]{{1,2}})?\s*)?|\s*,\s*)(\d{{1,5}}(?!\d)|(?={{FALADO}}))".replace(
                      "{FALADO}", r"(?:" + "|".join([*_CENTENA, *_DEZENA, *_DEZ]) + r")\b"))
_COMPLEMENTO = re.compile(r"(?:,?\s*(?:apto?\.?|apartamento|bloco|torre|sala)\s*\w{1,5}(?!\w))+")
_DEPOIS_DO_NUMERO = re.compile(r"\s*(?:$|[.,;!?)]|(?:pode|vem|ap|apto|apartamento|bloco|casa|perto|em|no|na|ali|ai|"
        r"la|bairro|fundos|"
                               r"esquina|do lado|agora|viu|ta|por favor|proximo|jardim|vila|centro|que|mas|depois|"
                               r"e)\b)")
_TITULO_DE_RUA = re.compile(r"(?:d[aeo]s?|sao|santa|santo|doutor|dr|professora?|coronel|padre|general|dom|dona|"
        r"presidente|marechal|"
                            r"capitao|barao|\d)\b")
_MORA = re.compile(r"\b(?:mor[oa]|morava|endereco|minha casa|casa (?:dele|dela|e)|mora ali)\b")
_CAPS = re.compile(rf"(?<!\w)(?i:{_VIA}|"
        rf"pra[çc]a)\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ý][\w'-]{{1,20}}(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ý][\w'-]{{1,20}}){{0,4}}")


def _enderecos(n: str, b: str) -> list:
    out = []
    for m in _RUA.finditer(b):
        fim, marca = m.end(), m.group(3)
        if m.group(1) == "r." and n[m.start()] != "R":
            continue
        numero = m.group(4)
        if not numero:                                    # "cento e vinte"
            toks = [(t.group(), t.start(), t.end()) for t in _FICHA_NUM.finditer(b[m.end():m.end() + 60])]
            r = _ler_falado(toks, 0)
            if not r:
                continue
            numero, fim = r[0], m.end() + toks[r[1] - 1][2]
        resto = b[fim:fim + 40]
        if MEDIDA.match(resto) or resto.startswith((":", "/")):
            continue
        dito, ponto = "n" in marca or "," in marca or "º" in marca, "." in marca and "n" not in marca
        nome = n[m.start(2):m.end(2)]
        if re.search(r"\bkm\b", nome, re.I):               # "rodovia Tal km 48"
            continue
        proprio = any(p[:1].isupper() for p in nome.split())
        mora = bool(_MORA.search(b[max(0, m.start() - 30):m.start()]))
        if not dito:
            if _ano(numero) or len(numero) < 2 and not mora:
                continue
            if (ponto or not proprio) and not _DEPOIS_DO_NUMERO.match(resto):
                continue
            if not proprio and not mora and not _TITULO_DE_RUA.match(b[m.start(2):m.end(2)]):
                continue
        c = _COMPLEMENTO.match(b, fim)
        out.append((m.start(), c.end() if c else fim, "endereço"))
    for m in _CAPS.finditer(n):                           # rua sem número só é endereço quando alguém mora nela
        if _MORA.search(b[max(0, m.start() - 30):m.start()]):
            out.append((m.start(), m.end(), "endereço"))
    return out


# ------------------------------------------------------------------ nome dito pela voz do aplicativo
NOMES = set("""
    adriana adriano aguinaldo alan alessandra alessandro alex alexandra alexandre alexsandro alice aline alisson
    amanda ana anderson andre andrea andreia andressa angela angelica antonia antonio aparecida ariane arthur artur
    augusto barbara beatriz benedito bento bernardo bianca bia brenda breno bruna bruno caio camila carla carlos
    carolina caroline cassia catarina cecilia celia celso cesar cicero clara claudia claudio cleber cleiton
    cristiane cristiano cristina daiane daniel daniela daniele danilo davi david debora denilson denis denise diego
    diogo douglas edilson edson eduarda eduardo elaine eliana eliane elias elisangela elton emanuel emerson emilly
    enzo erica erick erika ester eva everton fabiana fabiano fabio fabricio felipe fernanda fernando flavia flavio
    francisca francisco gabriel gabriela gabrielly geovana geraldo gilberto gilson giovana giovanna gisele giselle
    gustavo guilherme heitor helena henrique hugo igor ingrid iris isabel isabela isabella isadora ivan ivone izabel
    jackson jacqueline jair janaina jaqueline jean jefferson jessica joana joao joaquim jonas jonathan jorge jose
    josefa josiane juliana juliano julio juliane julia jussara karen karina katia kauan kelly kevin laercio lais
    larissa laura leandro leonardo leticia lilian livia lorena luan luana lucas lucia luciana luciano lucimara luis
    luisa luiz luiza lurdes manuela marcela marcelo marcia marcio marcos maria mariana marina mario marisa marlene
    marta mateus matheus mauricio mauro mayara melissa michel michele miguel milena milton miriam monica murilo
    natalia nathalia nelson nicolas nicole nilton olivia orlando oscar osvaldo otavio pablo pamela patricia paula
    paulo pedro priscila rafael rafaela raimunda raimundo ramon raquel raul rebeca regina reginaldo renan renata
    renato ricardo rita roberta roberto robson rodrigo roger rogerio romario ronaldo rosa rosana rosangela roseli
    rosilene ruan ruth sabrina samara samuel sandra sandro sara sarah sebastiao sergio severino sidnei silvana
    silvia silvio simone solange sofia sonia sophia stefany suelen sueli suzana taina tais tamires tania tatiana
    tatiane thais thayna thiago tiago theo tereza ulisses vagner valdir valentina valeria valmir vanderlei vanessa
    vera vicente victor vinicius vitor vitoria vivian viviane wagner walter wanderson wellington wesley william
    willian yago yan yasmin yuri zeca ze fulano fulana beltrano beltrana ciclano""".split())
_CHEGADA = re.compile(r"(?<!\w)((?:des)?embar(?:que|car|cando)|passageir[oa]|buscar|buscando)\s+(?:(d[aeo])\s+)?"
                      r"([a-z][a-z'-]{1,20}(?:\s+[a-z][a-z'-]{1,20}){0,3})(?!\w)")
_NAO_NOME = {"de", "da", "do", "agora", "aqui", "ali", "em", "no", "na", "e", "as", "a", "o", "que", "pode", "ja",
             "imediato", "rapido", "passageiro", "passageira", "passageiros", "pra", "para", "por", "com",
             "la", "ai", "uber", "hoje", "chegou"}


def _nomes(n: str, b: str) -> list:
    out = []
    for m in _CHEGADA.finditer(b):
        voz = "embar" in m.group(1)
        pals = [(t.start() + m.start(3), t.end() + m.start(3)) for t in re.finditer(r"\S+", m.group(3))]
        a, f = pals[0]
        w = b[a:f]
        maiuscula = n[a].isupper()
        conhecido = w.split("-")[0] in NOMES
        if w in _NAO_NOME or not (conhecido or voz and maiuscula and (m.group(2) or not n[a:f].isupper())):
            continue
        for x, y in pals[1:]:                             # sobrenomes: maiúscula, ou outro nome conhecido
            p = b[x:y]
            liga = p in ("da", "de", "do", "dos", "das")
            if liga or p in _NAO_NOME or not (n[x].isupper() or p in NOMES):
                if not (liga and n[y + 1:y + 2].isupper()):
                    break
            f = y
        out.append((a, f, "nome"))
    return out


# ------------------------------------------------------------------ tudo junto
_FIXOS = (("chave", _CHAVE), ("caminho", _CAMINHO), ("arquivo", _ARQUIVO), ("link", _LINK), ("link", _EMAIL))
_BASICOS = (("link", _ARROBA), ("link", _PONTO_COM), ("documento", _OUTROS_NUM))


def achar(texto: str) -> list:
    """[(começo, fim, tipo)] sem sobreposição, em ordem, nas posições de `texto`."""
    if not texto or len(texto) < 3:
        return []
    n, pos = normal(texto)
    b = _base(n)
    out = [(*m.span(), tipo) for tipo, rx in _FIXOS for m in rx.finditer(n)]
    out += [(*m.span(), tipo) for tipo, rx in _BASICOS for m in rx.finditer(b)]
    out += [(*m.span(1), "link") for m in _ACESSE.finditer(n)]
    out += _numeros(b) + _placas(n, b) + _enderecos(n, b) + _nomes(n, b)
    juntos = []
    for a, f, tipo in sorted(out, key=lambda x: (x[0], -x[1])):
        while f > a and n[f - 1] in " \n.,;":             # o ponto final da frase fica
            f -= 1
        if f <= a:
            continue
        if juntos and a < juntos[-1][1]:
            juntos[-1] = (juntos[-1][0], max(f, juntos[-1][1]), juntos[-1][2])
        else:
            juntos.append((a, f, tipo))
    return juntos if pos is None else [(pos[a], pos[f], tipo) for a, f, tipo in juntos]
