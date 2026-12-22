"""Gera o arquivo de legendas .ass (título-gancho, legendas e marca d'água) e o .srt do YouTube.

Vertical (cortes): legenda grande palavra a palavra, a palavra falada muda de cor (sem mudar de tamanho,
para a linha não "dançar"). Horizontal (edição completa): legenda comum de frase, discreta, em 2 linhas.
"""
import math
import re
import unicodedata
from bisect import bisect_left, bisect_right
from functools import lru_cache

from PIL import ImageFont

from . import config

FONTE = "Inter Black"
FONTE_BOLD = "Inter"
FONTE_FRASE = "Inter"   # Inter Bold (família "Inter", negrito)


def _ts(t: float) -> str:
    t = max(t, 0)
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _ts_srt(t: float) -> str:
    ms = int(round(max(t, 0) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def _cor_ass(hex_rgb: str, alpha: int = 0) -> str:
    h = (hex_rgb or "#FFFFFF").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    h = (h + "FFFFFF")[:6]
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def _cor_tag(hex_rgb: str) -> str:
    return _cor_ass(hex_rgb)[4:]   # BBGGRR sem alpha, para \c&H..&


def _esc(texto: str) -> str:
    """Neutraliza caracteres especiais do formato ASS (chaves e barra invertida)."""
    return texto.replace("\\", "/").replace("{", "(").replace("}", ")")


_TAGS_ASS = re.compile(r"\{[^}]*\}|\\[A-Za-z]+[\d.]*")
# emoji e pictogramas: a fonte (Inter) não tem e o libass desenha "tofu" (quadradinho)
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF\U0000FE00-\U0000FE0F"
                    "\U0000200D\U000020E3\U0001F1E6-\U0001F1FF]")


def texto_tela(texto) -> str:
    """Texto livre (gancho, comentário) pronto para a tela: sem tags ASS ("{\\b1}", "\\N"), sem emoji e com
    quebras de linha/tabs viradas espaço simples (quebra crua quebra a medição e vira linha solta no libass)."""
    t = _TAGS_ASS.sub(" ", str(texto or ""))
    t = _EMOJI.sub("", t)
    return " ".join(t.split())


def censurar(palavra: str, mapa: dict) -> str:
    """Troca a palavra pela do mapa (censura e "jeito de falar"). Com hífen, cada parte também ("FODA-SE" -> "F*da-se")."""
    m = re.match(r"^([^\wÀ-ú]*)([\wÀ-ú-]+)(.*)$", palavra)
    if not m:
        return palavra
    pre, nucleo, pos = m.groups()
    mapa = mapa or {}

    def troca(parte: str) -> str:
        rep = mapa.get(parte.lower())
        if not rep or not parte:
            return parte
        return rep.capitalize() if parte[0].isupper() else rep
    novo = troca(nucleo)
    if novo == nucleo and "-" in nucleo:
        novo = "-".join(troca(x) for x in nucleo.split("-"))
    return pre + novo + pos


def _limpar(p: str) -> str:
    return _esc(re.sub(r"[.,;:]+$", "", p.upper()))


def _par_inseparavel(prev: dict, wd: dict) -> bool:
    """"R$" + valor e número + unidade ("10 MINUTOS", "143 KM") ficam no mesmo bloco da legenda."""
    a, b = str(prev.get("w", "")), str(wd.get("w", ""))
    return bool((re.fullmatch(r"R\$", a) and re.match(r"\d", b))
                or (re.search(r"\d[\d.,]*\+?$", a) and re.sub(r"[^\wÀ-ú%]", "", b).upper() in _UNIDADES_JUNTAS))


# fim de frase: . ! ? … (também com aspas/parêntese depois: "você." ou "você.\"")
_FIM_FRASE = re.compile(r"[.?!…]+[\"')\]”’»]*$")
_SO_PONTUACAO = re.compile(r"[.,;:!?…]+")
PAUSA_BLOCO = 0.3          # 1.6.2: pausa maior que isso começa outro bloco (antes 0,45 s juntava frases diferentes)


def _blocos(palavras: list, max_pal=3, max_chars=16, pausa=PAUSA_BLOCO) -> list:
    """Blocos da legenda palavra por palavra: nunca juntam o fim de uma frase com o começo da outra (. ! ? …), nem
    palavras separadas por pausa maior que `pausa` (1.6.2: "por você." + "Obrigado" virava "VOCÊ OBRIGADO")."""
    blocos, cur = [], []
    for wd in palavras:
        if cur:
            prev = cur[-1]
            tam = sum(len(x["w"]) + 1 for x in cur) + len(wd["w"])
            if _par_inseparavel(prev, wd) and wd["t"] - prev["fim"] <= max(pausa, 0.45) and wd["seg"] == prev["seg"]:
                cur.append(wd)
                continue
            if (len(cur) >= max_pal or tam > max_chars or wd["t"] - prev["fim"] > pausa
                    or _FIM_FRASE.search(str(prev["raw"]).strip()) or (prev["raw"].endswith(",") and len(cur) >= 2)
                    or wd["seg"] != prev["seg"]):
                blocos.append(cur)
                cur = []
        cur.append(wd)
    if cur:
        blocos.append(cur)
    return blocos


_NUM_EXTENSO = re.compile(r"\d[\d.,]*|um|uma|dois|duas|tr[êe]s|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|quatorze|catorze|"
                          r"quinze|dezesseis|dezessete|dezoito|dezenove|vinte|trinta|quarenta|cinquenta|sessenta|setenta|"
                          r"oitenta|noventa|cem|cento|\w+entos|mil|milh[ãa]o|milh[õo]es|meia", re.I)
_LIGACAO = re.compile(r"a|o|as|os|um|uma|de|d[aeo]s?|n[ao]s?|em|com|por|para|pr[ao]s?|que|e|se|meu|minha|seu|sua|ao|à|às|aos|não|mais|muito",
                      re.I)


def _dividir_frase(bl: list, max_chars: int) -> list:
    """Frase comprida demais para uma legenda, dividida perto do meio e, se der, numa vírgula: nunca sobra uma palavra
    sozinha ("…do zero depois dos 40" / "anos.") nem se separa o número da unidade."""
    ate = [0]
    for x in bl:
        ate.append(ate[-1] + len(x["raw"]) + 1)
    total = ate[-1] - 1
    if total <= max_chars or len(bl) < 4:
        return [bl]
    n = -(-total // max_chars)                       # quantas legendas são precisas
    alvo = total * (n // 2) / n
    so = [re.sub(r"[^\wÀ-ú,.]", "", x["raw"]) for x in bl]

    def custo(k):                                    # quanto custa cortar antes da palavra k
        esq, dir_ = ate[k] - 1, total - ate[k]
        c = abs(esq - alvo) / max_chars
        c += 2.0 * (esq > max_chars * (n // 2)) + 2.0 * (dir_ > max_chars * (n - n // 2))
        if so[k - 1].endswith(","):
            c -= 0.25
        elif _LIGACAO.fullmatch(so[k - 1]):          # "…de" / "carro": a ligação fica com a palavra dela
            c += 0.12
        if _NUM_EXTENSO.fullmatch(so[k - 1].rstrip(".")) or so[k - 1].endswith("$"):
            c += 1.0                                 # "40" / "anos", "dois" / "mil", "R$" / "50"
        return c
    k = min(range(2, len(bl) - 1), key=custo)
    return _dividir_frase(bl[:k], max_chars) + _dividir_frase(bl[k:], max_chars)


def _frases(palavras: list, max_chars=84, pausa=0.8, equilibrar: bool = False) -> list:
    """Agrupa palavras em legendas de frase (até 2 linhas de ~42 caracteres). `equilibrar` (1.7.4, canais que não são de
    motorista): a frase que não cabe é dividida perto do meio (_dividir_frase), não na última palavra que coube."""
    blocos, cur = [], []
    for wd in palavras:
        if cur:
            prev = cur[-1]
            tam = sum(len(x["raw"]) + 1 for x in cur) + len(wd["raw"])
            if ((tam > max_chars and not equilibrar) or wd["t"] - prev["fim"] > pausa or wd["seg"] != prev["seg"]
                    or (re.search(r"[.?!]$", prev["raw"]) and tam > 30)):
                blocos.append(cur)
                cur = []
        cur.append(wd)
    if cur:
        blocos.append(cur)
    return [p for bl in blocos for p in _dividir_frase(bl, max_chars)] if equilibrar else blocos


def _duas_linhas(texto: str, max_linha=42) -> str:
    if len(texto) <= max_linha:
        return texto
    meio = len(texto) // 2
    espacos = [i for i, c in enumerate(texto) if c == " "]
    if not espacos:
        return texto
    corte = min(espacos, key=lambda i: abs(i - meio))
    return texto[:corte] + "\\N" + texto[corte + 1:]


# nome da família que o libass procura -> arquivo em fontes/ (para medir o texto do mesmo jeito que ele desenha)
FONTES_ARQ = {
    "Inter Black": "Inter-Black.otf", "Inter": "Inter-Bold.otf", "Anton": "Anton-Regular.ttf",
    "Bebas Neue": "BebasNeue-Regular.ttf", "Bangers": "Bangers-Regular.ttf",
    "Montserrat Black": "Montserrat-Black.ttf", "Montserrat ExtraBold": "Montserrat-ExtraBold.ttf",
    "Poppins Black": "Poppins-Black.ttf", "Poppins ExtraBold": "Poppins-ExtraBold.ttf",
    "Poppins SemiBold": "Poppins-SemiBold.ttf",
    "TikTok Sans 36pt ExtraBold": "TikTokSans-ExtraBold.ttf", "TikTok Sans 36pt SemiBold": "TikTokSans-SemiBold.ttf",
    "Instrument Serif": "InstrumentSerif-Italic.ttf",
}


def _razao_win_bruta(caminho) -> float:
    """(usWinAscent + usWinDescent) / unitsPerEm lidos direto das tabelas OS/2 e head (sem fontTools)."""
    import struct
    with open(caminho, "rb") as fh:
        dados = fh.read()
    n = struct.unpack_from(">H", dados, 4)[0]
    tabs = {}
    for i in range(n):
        tag, _, off, _ = struct.unpack_from(">4sIII", dados, 12 + 16 * i)
        tabs[tag] = off
    upm = struct.unpack_from(">H", dados, tabs[b"head"] + 18)[0]
    asc, desc = struct.unpack_from(">HH", dados, tabs[b"OS/2"] + 74)
    return (asc + desc) / upm


@lru_cache(maxsize=32)
def _razao_win(arquivo: str) -> float:
    """Altura (em em) que o libass usa como Fontsize: OS/2 usWinAscent + usWinDescent (não o hhea que o Pillow
    usa). No Inter os dois batem (1,21); no Poppins (1,76 x 1,40), Bangers (1,76 x 1,06), Anton (1,73 x 1,51) e
    Montserrat (1,56 x 1,22) o hhea mede o texto até 65% maior do que ele sai na tela."""
    caminho = config.FONTES / arquivo
    try:
        from fontTools.ttLib import TTFont
        t = TTFont(str(caminho), lazy=True)
        try:
            o = t["OS/2"]
            r = (o.usWinAscent + o.usWinDescent) / t["head"].unitsPerEm
        finally:
            t.close()
        if r > 0:
            return r
    except Exception:            # sem fontTools (instalação antiga) ou tabela estranha: lê na mão
        pass
    try:
        r = _razao_win_bruta(caminho)
        if r > 0:
            return r
    except Exception:
        pass
    ref = ImageFont.truetype(str(caminho), 1000)   # último recurso: as métricas do Pillow
    a, d = ref.getmetrics()
    return max(a + d, 1) / 1000


@lru_cache(maxsize=64)
def _fonte_pil(tam: int, arquivo: str = "Inter-Black.otf"):
    """Fonte do Pillow do MESMO tamanho visual que o libass desenha. O libass trata o Fontsize como a altura
    usWinAscent + usWinDescent da fonte (no Inter, 1,21 em) e o Pillow como em: sem a correção, tudo medido aqui
    sai maior que o texto na tela (caixas largas demais e linhas quebradas antes da hora). O Inter continua com
    a conta de sempre (ascendente + descendente do Pillow, que nele dá o mesmo)."""
    try:
        if arquivo.startswith("Inter-"):
            ref = ImageFont.truetype(str(config.FONTES / arquivo), 1000)
            a, d = ref.getmetrics()
            return ImageFont.truetype(str(config.FONTES / arquivo), max(1, round(tam * 1000 / max(a + d, 1))))
        return ImageFont.truetype(str(config.FONTES / arquivo), max(1, round(tam / _razao_win(arquivo))))
    except OSError:
        return ImageFont.load_default()


def _largura(f, texto: str, espaco_letra: float = 0.0) -> float:
    """Largura do texto como o libass desenha (Spacing soma pixels depois de cada letra)."""
    return _comprimento(f, texto) + espaco_letra * len(texto)


@lru_cache(maxsize=32768)
def _comprimento(f, texto: str) -> float:      # as fontes vêm de _fonte_pil (guardadas), então a chave é estável
    return f.getlength(texto)


class _Amostras(list):
    """Rostos no tempo, em ordem, com a lista dos tempos para achar um pedaço sem percorrer o vídeo inteiro."""

    def __init__(self, lista):
        super().__init__(lista)
        self.tempos = [x[0] for x in self]


def _amostras(rostos_tempo) -> list:
    lista = rostos_tempo or []
    return _Amostras(lista) if all(a[0] <= b[0] for a, b in zip(lista, lista[1:])) else lista


def _no_tempo(rostos_tempo: list, t0: float, t1: float) -> list:
    """As amostras com t0 <= t <= t1."""
    ts = getattr(rostos_tempo, "tempos", None)
    if ts is None:
        return [x for x in rostos_tempo or [] if t0 <= x[0] <= t1]
    return rostos_tempo[bisect_left(ts, t0):bisect_right(ts, t1)]


def _claro(hex_rgb: str) -> bool:
    h = ((hex_rgb or "#FFFFFF").lstrip("#") + "FFFFFF")[:6]
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55


_UNIDADES_JUNTAS = {"KM", "REAIS", "REAL", "MIL", "HORAS", "HORA", "H", "CORRIDAS", "MINUTOS", "MIN", "DIAS", "CONTO",
                    "CONTOS", "PILA", "%", "POR CENTO", "CENTAVOS", "VIAGENS", "QUILÔMETROS", "QUILOMETROS"}


def _tokens_inseparaveis(texto: str) -> list:
    """Palavras do texto, com moeda + valor ("R$ 500.") e número + unidade ("143 KM", "30 MIL") num token só:
    a quebra de linha nunca separa os dois."""
    out = []
    for p in texto.split():
        if out:
            ant = out[-1]
            nucleo = re.sub(r"[^\wÀ-ú%]", "", p).upper()
            if (re.fullmatch(r"R\$", ant) and re.match(r"\d", p)) or \
                    (re.search(r"\d[\d.,]*$", ant) and nucleo in _UNIDADES_JUNTAS):
                out[-1] = f"{ant} {p}"
                continue
        out.append(p)
    return out


def _quebrar_titulo(texto: str, tam: int, larg_max: float, arquivo: str = "Inter-Black.otf") -> list:
    """Quebra o gancho em linhas de largura parecida (nada de uma palavra sozinha na última linha). "R$ 500" e
    "143 KM" nunca ficam em linhas diferentes."""
    f = _fonte_pil(tam, arquivo)
    palavras = _tokens_inseparaveis(texto)
    total = f.getlength(texto)
    n_linhas = max(1, int(-(-total // larg_max)))      # quantas linhas são necessárias
    if n_linhas > 1 and len(palavras) > 1:
        alvo = total / n_linhas
        linhas, atual = [], ""
        for p in palavras:
            teste = f"{atual} {p}".strip()
            if atual and (f.getlength(teste) > larg_max or
                          (len(linhas) < n_linhas - 1 and f.getlength(teste) > alvo * 1.08)):
                linhas.append(atual)
                atual = p
            else:
                atual = teste
        if atual:
            linhas.append(atual)
        if all(f.getlength(l) <= larg_max for l in linhas):
            return linhas[:4]
    linhas = []
    for par in texto.split("\n"):
        atual = ""
        for p in _tokens_inseparaveis(par):
            teste = f"{atual} {p}".strip()
            if atual and f.getlength(teste) > larg_max:
                linhas.append(atual)
                atual = p
            else:
                atual = teste
        if atual:
            linhas.append(atual)
    return linhas[:4]


def _ret_arredondado(x0, y0, x1, y1, r) -> str:
    """Desenho ASS (\\p1) de um retângulo de cantos arredondados."""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    k = r * 0.45
    pts = (f"m {x0 + r:.0f} {y0:.0f} l {x1 - r:.0f} {y0:.0f} "
           f"b {x1 - k:.0f} {y0:.0f} {x1:.0f} {y0 + k:.0f} {x1:.0f} {y0 + r:.0f} "
           f"l {x1:.0f} {y1 - r:.0f} b {x1:.0f} {y1 - k:.0f} {x1 - k:.0f} {y1:.0f} {x1 - r:.0f} {y1:.0f} "
           f"l {x0 + r:.0f} {y1:.0f} b {x0 + k:.0f} {y1:.0f} {x0:.0f} {y1 - k:.0f} {x0:.0f} {y1 - r:.0f} "
           f"l {x0:.0f} {y0 + r:.0f} b {x0:.0f} {y0 + k:.0f} {x0 + k:.0f} {y0:.0f} {x0 + r:.0f} {y0:.0f}")
    return pts


ESTILOS_GANCHO = ["atual", "palavra_destaque", "fita", "pergunta", "contorno_gigante", "noticia"]
COR_GANCHO = "#FFE14D"          # o amarelo do guia de estilo (o mesmo da legenda)
_ANIM_GANCHO = "\\fscx85\\fscy85\\t(0,140,\\fscx103\\fscy103)\\t(140,240,\\fscx100\\fscy100)\\fad(0,250)"
_UNIDADES_GANCHO = {"KM", "REAIS", "REAL", "MIL", "HORAS", "H", "CORRIDAS", "MINUTOS", "DIAS", "CONTO", "PILA"}


def _gancho_atual(titulo: str, tit: dict, W: int, H: int, y_titulo: int, tam_tit: int, dur_tit: float, modo: str,
                  vertical: bool, ocupado: list) -> tuple:
    """O gancho de sempre: caixa colorida de cantos arredondados com o texto em Inter Black. (eventos, tit_ate)."""
    ev, tit_ate = [], 0.0
    larg_max = W * tit.get("largura_max_pct", 86) / 100 - 2 * 0.45 * tam_tit
    linhas = _quebrar_titulo(titulo.upper(), tam_tit, larg_max)
    if len(linhas) > 2 and vertical:          # gancho comprido: fonte um pouco menor em vez de 3 linhas
        tam_tit = int(tam_tit * 0.84)
        larg_max = W * tit.get("largura_max_pct", 86) / 100 - 2 * 0.45 * tam_tit
        linhas = _quebrar_titulo(titulo.upper(), tam_tit, larg_max)
    if not linhas:
        return ev, tit_ate
    # 1.7.4 (crítico): uma palavra só, mais larga que a caixa ("Contrarrevolucionariamente", "kkkkkkkk…"), saía cortada dos
    # dois lados: a letra diminui até a linha mais larga caber (como _linhas_cabendo nos outros estilos)
    while tam_tit > 16 and max(_fonte_pil(tam_tit).getlength(l) for l in linhas) > larg_max:
        tam_tit = max(int(tam_tit * 0.92), 16)
        larg_max = W * tit.get("largura_max_pct", 86) / 100 - 2 * 0.45 * tam_tit
        linhas = _quebrar_titulo(titulo.upper(), tam_tit, larg_max)
    f = _fonte_pil(tam_tit)
    alt_linha = int(tam_tit * 1.18 * tit.get("espacamento_pct", 100) / 100)
    larg = max(f.getlength(l) for l in linhas)
    pad_x, pad_y = 0.45 * tam_tit, 0.32 * tam_tit
    cx = W * tit.get("pos_x_pct", 50) / 100
    alt_total = alt_linha * len(linhas)
    if vertical and modo != "duplo":       # a caixa nunca entra na faixa das abas do TikTok/Reels (topo)
        y_titulo = max(y_titulo, int(230 + alt_total / 2 + pad_y))
    x0, x1 = cx - larg / 2 - pad_x, cx + larg / 2 + pad_x
    y0, y1 = y_titulo - alt_total / 2 - pad_y, y_titulo + alt_total / 2 + pad_y
    ocupado.append((y0, y1, 0.0, dur_tit))
    tit_ate = dur_tit
    anim = "\\fscx85\\fscy85\\t(0,140,\\fscx103\\fscy103)\\t(140,240,\\fscx100\\fscy100)"
    fade = "\\fad(0,250)"
    fundo = tit.get("fundo", {})
    if fundo.get("mostrar", True):
        alpha = int(round(255 * (1 - fundo.get("opacidade_pct", 100) / 100)))
        ev.append(f"Dialogue: 4,{_ts(0)},{_ts(dur_tit)},Caixa,,0,0,0,,"
                  f"{{\\an5\\pos({cx:.0f},{y_titulo})\\c&H{_cor_tag(fundo.get('cor', '#FFE14D'))}&"
                  f"\\1a&H{alpha:02X}&\\bord0\\shad0{anim}{fade}\\p1}}"
                  f"{_ret_arredondado(0, 0, x1 - x0, y1 - y0, tam_tit * 0.38)}")
        borda = ""
    else:
        borda = "\\bord6\\3c&H000000&"
    for n, l in enumerate(linhas):
        y = y_titulo - alt_total / 2 + alt_linha * (n + 0.5) + tam_tit * 0.04
        ev.append(f"Dialogue: 5,{_ts(0)},{_ts(dur_tit)},Tit,,0,0,0,,"
                  f"{{\\an5\\pos({cx:.0f},{y:.0f})\\fs{tam_tit}{borda}{anim}{fade}}}{_esc(l)}")
    return ev, tit_ate


def palavra_destaque_gancho(texto: str) -> tuple:
    """(início, fim) em índices de palavra do trecho mais forte do gancho, com a lógica de ênfase das legendas:
    número ou R$ primeiro ("R$ 340", "143 KM" ficam juntos), depois as palavras fortes, depois exclamação; sem
    nenhuma, a palavra mais longa que não seja muleta. (-1, -1) se o texto estiver vazio."""
    toks = texto.split()
    if not toks:
        return -1, -1
    pal = [{"raw": t, "w": t} for t in toks]
    _marcar_enfase(pal)
    niveis = [p["enfase"] for p in pal]
    if max(niveis) > 0:
        k = max(range(len(toks)), key=lambda j: (niveis[j], -j))
    else:
        k = max(range(len(toks)), key=lambda j: (len(re.sub(r"[^\wÀ-ú]", "", toks[j]))
                                                  if _sem_acento(toks[j].lower()) not in _MULETAS else 0, -j))
    a, b = k, k
    if niveis[k] == 3:
        if k > 0 and re.fullmatch(r"R\$", toks[k - 1].upper()):
            a = k - 1
        if k + 1 < len(toks) and re.sub(r"[^\wÀ-ú]", "", toks[k + 1]).upper() in _UNIDADES_GANCHO:
            b = k + 1
        if toks[k].upper() == "R$" and k + 1 < len(toks):
            b = k + 1
    return a, b


def _linhas_cabendo(texto: str, tam: int, larg_max: float, arquivo: str, max_linhas: int = 2,
                    minimo: int = 40) -> tuple:
    """(linhas, tamanho): diminui a letra até o texto caber em `max_linhas` linhas da largura máxima."""
    while True:
        linhas = _quebrar_titulo(texto, tam, larg_max, arquivo)
        f = _fonte_pil(tam, arquivo)
        if (len(linhas) <= max_linhas and all(f.getlength(l) <= larg_max for l in linhas)) or tam <= minimo:
            return linhas[:max_linhas] if len(linhas) > max_linhas else linhas, tam
        tam = int(tam * 0.92)


def _texto_com_destaque(linhas: list, faixa: tuple, cor_base: str, cor_dest: str) -> list:
    """Cada linha com a(s) palavra(s) do destaque em outra cor (tags \\c do ASS)."""
    out, k = [], 0
    for l in linhas:
        partes = []
        for w in l.split():
            if faixa[0] <= k <= faixa[1]:
                partes.append(f"{{\\c&H{_cor_tag(cor_dest)}&}}{_esc(w)}{{\\c&H{_cor_tag(cor_base)}&}}")
            else:
                partes.append(_esc(w))
            k += 1
        out.append(" ".join(partes))
    return out


def _gancho_estilo(estilo: str, titulo: str, tit: dict, W: int, H: int, y_titulo: int, dur: float, modo: str,
                   cor_destaque: str) -> tuple:
    """Os estilos novos do gancho (mockups aprovados em 14/12), na posição do gancho (19% da altura), com a mesma
    regra de largura (86%) e no máximo 2 linhas. Devolve (eventos, y0, y1) da área ocupada."""
    T = f"{_ts(0)},{_ts(dur)}"
    cx = W * tit.get("pos_x_pct", 50) / 100
    larg_max = W * tit.get("largura_max_pct", 86) / 100
    esc_t = tit.get("tamanho_pct", 100) / 100
    ev = []
    texto_up = titulo.upper()

    def y_seguro(alt_total):              # nunca na faixa das abas do app (230 px no topo)
        return y_titulo if modo == "duplo" else max(y_titulo, int(230 + alt_total / 2 + 10))

    if estilo == "palavra_destaque":       # Anton gigante, branco com contorno preto, a palavra forte em amarelo
        linhas, fs = _linhas_cabendo(texto_up, int(150 * esc_t), larg_max, "Anton-Regular.ttf", 2, 70)
        alt_l = fs * 0.98
        alt_total = alt_l * len(linhas)
        yc = y_seguro(alt_total + 20)
        faixa = palavra_destaque_gancho(" ".join(linhas))
        txt = _texto_com_destaque(linhas, faixa, "#FFFFFF", COR_GANCHO)
        for n, l in enumerate(txt):
            y = yc - alt_total / 2 + alt_l * (n + 0.5)
            ev.append(f"Dialogue: 5,{T},A,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fs{fs}\\c&HFFFFFF&\\bord8"
                      f"\\3c&H000000&\\shad4\\4c&H000000&{_ANIM_GANCHO}}}{l}")
        return ev, yc - alt_total / 2 - 12, yc + alt_total / 2 + 12

    if estilo == "contorno_gigante":       # Anton enorme, 1ª linha maior, contorno grosso
        linhas, fs = _linhas_cabendo(texto_up, int(230 * esc_t), larg_max, "Anton-Regular.ttf", 2, 80)
        if len(linhas) == 2:               # 2ª linha 74% da 1ª (cabe mais texto nela)
            fs2 = int(fs * 0.74)
            l1 = linhas[0]
            resto = texto_up[len(l1):].strip()
            f2 = _fonte_pil(fs2, "Anton-Regular.ttf")
            if f2.getlength(resto) > larg_max:
                linhas, fs = _linhas_cabendo(texto_up, fs, larg_max, "Anton-Regular.ttf", 2, 80)
                fs2 = fs
            else:
                linhas = [l1, resto]
        else:
            fs2 = fs
        tams = [fs, fs2][:len(linhas)]
        alts = [t * 0.95 for t in tams]
        alt_total = sum(alts)
        yc = y_seguro(alt_total + 24)
        y = yc - alt_total / 2
        for l, t_, a_ in zip(linhas, tams, alts):
            ev.append(f"Dialogue: 5,{T},A,,0,0,0,,{{\\an5\\pos({cx:.0f},{y + a_ / 2:.0f})\\fs{t_}\\c&HFFFFFF&"
                      f"\\bord12\\3c&H000000&\\shad0{_ANIM_GANCHO}}}{_esc(l)}")
            y += a_
        return ev, yc - alt_total / 2 - 14, yc + alt_total / 2 + 14

    if estilo == "fita":                   # faixas inclinadas: preta (1ª linha) e amarela (2ª), Bebas Neue
        linhas, fs = _linhas_cabendo(texto_up, int(124 * esc_t), larg_max - 60, "BebasNeue-Regular.ttf", 2, 60)
        if len(linhas) == 2:
            fs2 = int(fs * 0.71)
            f2 = _fonte_pil(fs2, "BebasNeue-Regular.ttf")
            if f2.getlength(linhas[1]) > larg_max - 60:
                fs2 = fs
        else:
            fs2 = fs
        f1 = _fonte_pil(fs, "BebasNeue-Regular.ttf")
        h1 = fs * 1.21
        w1 = min(f1.getlength(linhas[0]) + 0.55 * fs, W * 0.94)
        alt_total = h1 + (fs2 * 1.09 + 0.2 * fs if len(linhas) == 2 else 0)
        yc = y_seguro(alt_total + 40)
        y1c = yc - alt_total / 2 + h1 / 2
        ev.append(f"Dialogue: 4,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{y1c:.0f})\\frz3\\c&H000000&\\bord0"
                  f"\\shad0{_ANIM_GANCHO}\\p1}}{_ret_arredondado(0, 0, w1, h1, 0)}")
        ev.append(f"Dialogue: 5,{T},B,,0,0,0,,{{\\an5\\pos({cx:.0f},{y1c:.0f})\\frz3\\fs{fs}\\c&HFFFFFF&\\fsp3"
                  f"{_ANIM_GANCHO}}}{_esc(linhas[0])}")
        if len(linhas) == 2:
            f2 = _fonte_pil(fs2, "BebasNeue-Regular.ttf")
            h2 = fs2 * 1.09
            w2 = min(f2.getlength(linhas[1]) + 0.55 * fs2, W * 0.94)
            y2c = y1c + h1 / 2 + 0.2 * fs + h2 / 2
            x2 = cx + 20
            ev.append(f"Dialogue: 4,{T},Caixa,,0,0,0,,{{\\an5\\pos({x2:.0f},{y2c:.0f})\\frz3"
                      f"\\c&H{_cor_tag(COR_GANCHO)}&\\bord0\\shad0{_ANIM_GANCHO}\\p1}}"
                      f"{_ret_arredondado(0, 0, w2, h2, 0)}")
            ev.append(f"Dialogue: 5,{T},B,,0,0,0,,{{\\an5\\pos({x2:.0f},{y2c:.0f})\\frz3\\fs{fs2}\\c&H000000&"
                      f"\\fsp2{_ANIM_GANCHO}}}{_esc(linhas[1])}")
        return ev, yc - alt_total / 2 - 30, yc + alt_total / 2 + 30

    if estilo == "pergunta":               # caixa branca arredondada, texto escuro como a pessoa escreveu
        fs0 = int(60 * esc_t)
        linhas, fs = _linhas_cabendo(titulo, fs0, larg_max - 1.4 * fs0, "Inter-Black.otf", 2, 40)
        f = _fonte_pil(fs)
        alt_l = fs * 1.2
        alt_total = alt_l * len(linhas)
        pad_x, pad_y = 0.67 * fs, 0.45 * fs
        bw = max(f.getlength(l) for l in linhas) + 2 * pad_x
        bh = alt_total + 2 * pad_y
        yc = y_seguro(bh)
        ev.append(f"Dialogue: 4,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{yc:.0f})\\c&HFFFFFF&\\bord0\\shad0"
                  f"{_ANIM_GANCHO}\\p1}}{_ret_arredondado(0, 0, bw, bh, 0.67 * fs)}")
        for n, l in enumerate(linhas):
            y = yc - alt_total / 2 + alt_l * (n + 0.5) + fs * 0.04
            ev.append(f"Dialogue: 5,{T},Tit,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fs{fs}\\c&H141414&"
                      f"{_ANIM_GANCHO}}}{_esc(l)}")
        return ev, yc - bh / 2, yc + bh / 2

    if estilo == "noticia":                # rótulo vermelho ("URGENTE") + tarja escura, 2ª linha em amarelo
        rotulo = texto_tela(tit.get("rotulo_noticia") or "URGENTE").upper()[:18] or "URGENTE"
        fs0 = int(62 * esc_t)
        linhas, fs = _linhas_cabendo(texto_up, fs0, min(larg_max, 940) - 1.2 * fs0, "Inter-Black.otf", 2, 40)
        f = _fonte_pil(fs)
        alt_l = fs * 1.05
        alt_total = alt_l * len(linhas)
        bw = max(940.0 * W / 1080, max(f.getlength(l) for l in linhas) + 1.2 * fs)
        bw = min(bw, W * 0.94)
        bh = alt_total + 0.75 * fs
        fr = 44
        fl = _fonte_pil(fr)
        rw, rh = fl.getlength(rotulo) + 4 * len(rotulo) + 2 * 0.9 * fr, 74
        total_h = rh + 10 + bh
        yc = y_seguro(total_h)
        yr = yc - total_h / 2 + rh / 2
        yb = yr + rh / 2 + 10 + bh / 2
        ev.append(f"Dialogue: 4,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{yr:.0f})\\c&H2D23E5&\\bord0\\shad0"
                  f"{_ANIM_GANCHO}\\p1}}{_ret_arredondado(0, 0, rw, rh, 10)}")
        ev.append(f"Dialogue: 5,{T},Tit,,0,0,0,,{{\\an5\\pos({cx:.0f},{yr + 2:.0f})\\fs{fr}\\c&HFFFFFF&\\fsp4"
                  f"{_ANIM_GANCHO}}}{_esc(rotulo)}")
        ev.append(f"Dialogue: 4,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{yb:.0f})\\c&H101010&\\alpha&H20&"
                  f"\\bord0\\shad0{_ANIM_GANCHO}\\p1}}{_ret_arredondado(0, 0, bw, bh, 18)}")
        cores = ["FFFFFF", _cor_tag(COR_GANCHO)]
        for n, l in enumerate(linhas):
            y = yb - alt_total / 2 + alt_l * (n + 0.5) + fs * 0.04
            ev.append(f"Dialogue: 5,{T},Tit,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fs{fs}"
                      f"\\c&H{cores[min(n, 1)]}&{_ANIM_GANCHO}}}{_esc(l)}")
        return ev, yc - total_h / 2, yc + total_h / 2
    return None, 0, 0


# faixas do rosto medidas no vídeo final (YuNet, lote do Danilo): com (cx, cy, meia_altura) das amostras, os olhos
# ficam entre cy - 0,42 e cy - 0,16 meia-altura e a boca entre cy + 0,35 e cy + 0,84 (a amostra atrasa um pouco)
OLHOS_ACIMA = 0.50              # topo da faixa olhos-boca (sobrancelha, com folga), em meia-altura acima do centro
BOCA_ABAIXO = 0.75              # fim da faixa (boca, com folga)
TESTA_ACIMA = 0.85              # a legenda evita também a testa (zona testa-boca do guia)


def _faixa_rosto(r, H: float, acima: float, abaixo: float) -> tuple:
    """(y0, y1) em px de uma faixa do rosto r = (cx, cy, meia_altura) normalizado."""
    fh = max(float(r[2]), 0.05) * H
    return float(r[1]) * H - acima * fh, float(r[1]) * H + abaixo * fh


def _x_rosto(r, W: float, H: float) -> tuple:
    fh = max(float(r[2]), 0.05) * H
    return float(r[0]) * W - fh / 1.25, float(r[0]) * W + fh / 1.25


GANCHO_SOBRANCELHA = 0.80       # topo protegido para o gancho: olhos (~0,3) + 0,5 x olhos-boca (~0,75) acima do centro
GANCHO_FOLGA = 20               # px a mais acima da sobrancelha (aro de cima dos óculos)
OLHOS_LINHA = 0.10              # abaixo disso (centro + 0,10 meia-altura) já passou dos olhos


def _gancho_fora_do_rosto(fazer, ev_g, y0, y1, rostos_tempo, dur, W, H, y_lim):
    """Regra do gancho com rosto em close (todos os estilos): os olhos, as sobrancelhas e o aro dos óculos são
    protegidos em TODO o tempo do gancho (a maior extensão das amostras). O gancho fica EM CIMA se terminar antes da
    sobrancelha (pode cobrir boné e cabelo), sempre com a letra de 100%. Se não couber, desce (abaixo da boca; se
    não houver espaço, o mais baixo possível, sempre abaixo dos olhos) e a legenda some enquanto ele está na tela.
    Na dúvida, desce. Amostra rara (rosto mexendo): vale a mais perto (até 2 s depois do gancho).
    Devolve (eventos, y0, y1, esconder_legenda)."""
    def rostos_ate(limite):
        out = []
        for t, lst in rostos_tempo:
            if t > limite:
                continue
            for r in lst:
                x0, x1 = _x_rosto(r, W, H)
                if x0 < W * 0.93 and W * 0.07 < x1:
                    out.append(r)
        return out
    rs = rostos_ate(dur + 0.05) or rostos_ate(dur + 2.0)
    if not rs:
        return ev_g, y0, y1, False
    folga = GANCHO_FOLGA * H / 1920
    sobrancelha = min(_faixa_rosto(r, H, GANCHO_SOBRANCELHA, 0)[0] for r in rs) - folga

    def quase_max(vals):         # a maior, sem 1 amostra solta em 10 (troca de plano, detecção errada)
        vals = sorted(vals)
        return vals[-1 - min(len(vals) // 10, 3)] if len(vals) >= 5 else vals[-1]
    abaixo_olhos = quase_max([_faixa_rosto(r, H, 0, OLHOS_LINHA)[1] for r in rs]) + folga
    boca = quase_max([_faixa_rosto(r, H, 0, BOCA_ABAIXO)[1] for r in rs])
    if y1 <= sobrancelha or y0 >= abaixo_olhos and y0 >= boca:
        return ev_g, y0, y1, False                      # já está fora dos olhos
    # em cima: a posição mais alta que o estilo aceita (abaixo das abas do app); cabe se terminar antes da sobrancelha
    ev_c, c0, c1 = fazer(int(230 * H / 1920), 1.0)
    if ev_c and c1 <= sobrancelha:
        return ev_c, c0, c1, False
    # embaixo: abaixo da boca; sem espaço, o mais baixo possível (o texto nunca passa de y_lim), mas abaixo dos olhos
    alt = y1 - y0
    yc = min(boca + 16 + alt / 2, y_lim - alt / 2)
    if yc - alt / 2 >= abaixo_olhos:
        ev_b, b0, b1 = fazer(int(round(yc)), 1.0)
        if ev_b and b0 >= abaixo_olhos - 2 and b1 <= y_lim + 2:
            return ev_b, b0, b1, True
    return ev_g, y0, y1, False


def duracao_titulo(palavras: list, minimo=3.5, maximo=6.0) -> float:
    """O gancho fica na tela até o fim da primeira frase (entre 3,5 e 6 s)."""
    for i, (a, b, p, _) in enumerate(palavras):
        if b < minimo:
            continue
        prox = palavras[i + 1][0] if i + 1 < len(palavras) else None
        if re.search(r"[.?!]$", p) or (prox is not None and prox - b > 0.6):
            return min(max(b + 0.2, minimo), maximo)
    return minimo


def _juntar_hifens(palavras: list) -> list:
    """O Whisper às vezes separa 'bem-vindos' em 'bem' + '-vindos' e 'R$8,00' em 'R' '$8' ',00': junta de volta."""
    out = []
    for a, b, p, seg in sorted(palavras):
        p = p.strip()
        # algarismo depois de "R$" ou de um número que termina em "," / "." ("R$8," + "00"), só se vier colado
        # na fala: "6h47," + "12" (pausa de 0,3 s, outra frase) não vira "6h47,12"
        # pontuação solta ("." "?" "…" de outro motor de transcrição) vai para a palavra de antes: sem isso a quebra
        # de frase da legenda não acontecia ("VOCÊ OBRIGADO", 1.6.2)
        colar = p[:1] in ("-", "$", ",", ".", "%") and len(p) > 1 or bool(out and _SO_PONTUACAO.fullmatch(p)) or (
            out and re.fullmatch(r"\d[\d.,]*", p) and (re.search(r"R\$$", out[-1][2]) or (
                re.fullmatch(r"(R\$\s?)?\d[\d.]*[.,]", out[-1][2]) and a - out[-1][1] <= 0.12)))
        if out and colar and out[-1][3] == seg:
            a0, _, p0, _ = out[-1]
            out[-1] = (a0, b, p0 + p, seg)
        elif p:
            out.append((a, b, p, seg))
    # "R$340" (junto pelo Whisper ou pela colagem acima) vira "R$ 340", como se escreve
    return [(a, b, re.sub(r"R\$(?=\d)", "R$ ", p), seg) for a, b, p, seg in out]


# palavra de baixa confiança do Whisper (guia, regra 10: palavra duvidosa não aparece na legenda; o áudio fica)
LIMIAR_DUVIDOSA = 0.45          # abaixo disso some, se não for palavra comum do português
LIMIAR_INEXISTENTE = 0.80       # palavra que não existe no português ("ruchada" 0,79, "moiado" 0,56) some abaixo disso
# calibrado no lote do Danilo: gíria com probabilidade alta fica (milão 0,71 é comum; parça 0,93; voltita 0,91)


@lru_cache(maxsize=4096)
def _frequencia_pt(palavra: str):
    """Frequência da palavra no português (escala Zipf do wordfreq: 0 = não existe, 3 = comum, 6 = muito comum).
    None se o wordfreq não estiver instalado."""
    try:
        from wordfreq import zipf_frequency
    except Exception:
        return None
    try:
        return zipf_frequency(palavra, "pt")
    except Exception:
        return None


@lru_cache(maxsize=32)
def _protegidas(hot: str, jeito: str) -> frozenset:
    out = set()
    for item in re.split(r"[,;\n=]+", f"{hot},{jeito}"):
        for w in item.split():
            n = _sem_acento(re.sub(r"[^\wÀ-ú]", "", w).lower())
            if n:
                out.add(n)
    return frozenset(out)


def _palavrao(texto: str, cfg: dict) -> bool:
    """Palavrão: a mesma lista da seleção (heuristica.PALAVRAO) e as palavras da censura do app (cfg["censura"])."""
    t = str(texto)
    try:
        from . import heuristica
        if heuristica.PALAVRAO.search(t):
            return True
    except Exception:          # sem a seleção à mão: fica só a lista da censura
        pass
    nuc = _sem_acento(re.sub(r"[^\wÀ-ú*]", "", t).lower())
    censura = cfg.get("censura") if isinstance(cfg.get("censura"), dict) else config.PADRAO.get("censura") or {}
    return any(nuc == _sem_acento(str(k).lower()) or nuc == _sem_acento(str(v).lower()) for k, v in censura.items())


def palavra_duvidosa(w, cfg: dict | None = None) -> bool:
    """A palavra da transcrição ([ini, fim, palavra, probabilidade]) fica fora da legenda? Some quando o Whisper
    não tem certeza: probabilidade abaixo de LIMIAR_DUVIDOSA numa palavra pouco comum, ou abaixo de
    LIMIAR_INEXISTENTE numa palavra que não existe no português. Nunca some (com ou sem o wordfreq instalado):
    número (algarismo ou por extenso), moeda ("mangotes"), palavra curta (até 2 letras), hotword e "jeito de falar"
    do canal e palavrão (ele é censurado, não escondido)."""
    try:
        prob = float(w[3])
        texto = str(w[2])
    except (TypeError, ValueError, IndexError):
        return False
    if not prob == prob or prob >= LIMIAR_INEXISTENTE:
        return False
    baixa = re.sub(r"[^\wÀ-ú]", "", texto).lower()
    nuc = _sem_acento(baixa)
    if len(nuc) < 3 or re.search(r"\d", texto) or texto.strip() == "•••":
        return False
    try:
        from . import numeros
        if numeros._valor_token(nuc) is not None or nuc in numeros.MULT or numeros.MOEDA.match(nuc) \
                or nuc in numeros.VAGOS:
            return False
    except Exception:
        pass
    cfg = cfg or {}
    canal = cfg.get("canal") or cfg.get("canal_atual") or cfg.get("canal_padrao") or ""
    hot = (cfg.get("hotwords") or {}).get(canal, "") if isinstance(cfg.get("hotwords"), dict) else ""
    jeito = (cfg.get("jeito_de_falar") or {}).get(canal, "") if isinstance(cfg.get("jeito_de_falar"), dict) else ""
    if isinstance(hot, (list, tuple)):
        hot = ",".join(map(str, hot))
    if isinstance(jeito, (list, tuple)):
        jeito = "\n".join(map(str, jeito))
    if nuc in _protegidas(str(hot or ""), str(jeito or "")):
        return False
    if _palavrao(texto, cfg):        # palavrão é censurado ("c*ralho"), nunca escondido calado
        return False
    freq = _frequencia_pt(baixa)
    if freq is None:                 # sem o wordfreq: só a probabilidade, e só em palavra comprida
        return prob < LIMIAR_DUVIDOSA - 0.05 and len(nuc) >= 5
    if prob < LIMIAR_DUVIDOSA and freq < 3.0:
        return True
    return freq == 0 and len(nuc) >= 4


_MOEDA_LEG = {"reais", "real", "conto", "contos", "mango", "mangos", "mangote", "mangotes", "pila", "pilas", "pau",
              "paus", "r$", "centavo", "centavos"}


_HORA_DEPOIS = re.compile(r"^(e meia|e quinze|e trinta|e pouco|horas?|h|da (manha|tarde|noite|madrugada)|"
                         r"de (manha|tarde|noite)|em ponto)\b")


def _nao_dinheiro_depois(palavras: list, i1: int, unidades: set) -> bool:
    """O que vem depois do número diz que ele não é dinheiro: unidade ("horas", "km") ou hora ("e meia",
    "da manhã", "em ponto")."""
    seguinte = " ".join(_sem_acento(re.sub(r"[^\wÀ-ú$ ]", "", str(w[2])).lower()).strip()
                        for w in palavras[i1 + 1:i1 + 3])
    prox = seguinte.split(" ")[0] if seguinte else ""
    return prox in unidades or bool(_HORA_DEPOIS.match(seguinte))


def _numeros_por_extenso(palavras: list, hora_algarismo: bool = False, pequenos: bool | None = None, aceita=None) -> list:
    """"mil e oito e sessenta e nove reais" vira uma palavra só, "1.008,69", com o início da 1ª palavra e o fim da
    última (numeros.converter_palavras decide o que é número e o que é dinheiro). Só junta palavras do mesmo trecho.
    Entrada e saída: [(ini, fim, palavra, trecho)]. hora_algarismo: opção do canal (1.6.3) "Hora e números em
    algarismo": "onze e meia" vira "11:30" com o tempo das três palavras, "três corridas" vira "3 corridas".
    pequenos e aceita(txt, i0, i1): regras da legenda por projeto (ver _numeros_do_projeto)."""
    try:
        from . import numeros
        trocas = numeros.converter_palavras(palavras, hora_algarismo=hora_algarismo, pequenos=pequenos)
    except Exception:          # o módulo de números é um extra: sem ele, a legenda fica por extenso
        return palavras
    # numeros.py é a fonte única ("é dinheiro?" e a lista de unidades); getattr: versão antiga sem o helper
    unidades = set(getattr(numeros, "UNIDADES_NAO_DINHEIRO", None) or ())
    eh_dinheiro = getattr(numeros, "eh_dinheiro", None)
    out, i = [], 0
    trocas = {i0: (i1, txt) for i0, i1, txt in trocas if 0 <= i0 <= i1 < len(palavras)}
    while i < len(palavras):
        if i in trocas and all(w[3] == palavras[i][3] for w in palavras[i:trocas[i][0] + 1]):
            i1, txt = trocas[i]
            if txt.startswith("R$ "):
                # hora ("onze e meia", "da manhã"), unidade ("11 horas") ou ano nunca levam "R$"
                tirar = _nao_dinheiro_depois(palavras, i1, unidades)
                if not tirar and callable(eh_dinheiro):
                    try:
                        tirar = not eh_dinheiro(palavras, i, i1)
                    except Exception:
                        pass
                if tirar:
                    txt = txt[3:]
            if aceita and not aceita(txt, i, i1):
                out += palavras[i:i1 + 1]
                i = i1 + 1
                continue
            pont = re.search(r"[.,;:!?…]+$", str(palavras[i1][2]).strip())
            out.append((palavras[i][0], palavras[i1][1], txt + (pont.group(0) if pont else ""), palavras[i][3]))
            i = i1 + 1
        else:
            out.append(palavras[i])
            i += 1
    return out


def _numeros_do_projeto(juntas: list, hora_algarismo: bool, regras: dict) -> tuple:
    """Hora, números e dinheiro como o projeto do Destaq Cut pediu: regras = {"hora", "numeros": "algarismo"|"extenso"|
    None (o do canal), "prefixo": True = "trezentos reais" e "300 reais" saem "R$ 300"}.
    Devolve (palavras, {(ini, fim)} das que são dinheiro mesmo escritas por extenso)."""
    from . import numeros
    hora, num, prefixo = regras.get("hora"), regras.get("numeros"), bool(regras.get("prefixo"))
    h_alg = hora_algarismo if hora is None else hora == "algarismo"
    grana = set()

    def aceita(txt, i0, i1):
        if num != "extenso" or re.fullmatch(r"\d{1,2}(h|:\d\d)", txt):
            return True
        moeda = i1 + 1 < len(juntas) and numeros._n(juntas[i1 + 1][2]) in _MOEDA_LEG
        if not (moeda or txt.startswith("R$ ")):
            return False
        if not prefixo:
            grana.update((w[0], w[1]) for w in juntas[i0:i1 + 1 + bool(moeda)])
        return prefixo
    out = _numeros_por_extenso(juntas, h_alg, bool(num) or hora_algarismo, aceita)
    if prefixo:
        out = numeros.prefixar_dinheiro(out)
    if hora == "extenso" or num == "extenso":
        novas = []
        for k, (a, b, p, seg) in enumerate(out):
            if prefixo and p.startswith("R$ "):
                novas.append((a, b, p, seg))
                continue
            prox = str(out[k + 1][2]) if k + 1 < len(out) else ""
            q = numeros.palavra_por_extenso(p, prox, hora == "extenso", num == "extenso")
            partes = [(x, y, w, seg) for x, y, w in _espalhar([(a, b)], q.split())] if q != p else [(a, b, p, seg)]
            if q != p and (p.startswith("R$") or numeros._n(prox) in _MOEDA_LEG):
                grana.update((x[0], x[1]) for x in partes)
                grana.update((w[0], w[1]) for w in out[k + 1:k + 2] if numeros._n(w[2]) in _MOEDA_LEG)
            novas += partes
        out = novas
    return out, grana


ESTICAR_ENFASE = True      # renderizar.py liga/desliga conforme a configuração
_VOGAIS = "aeiouáéíóúâêôãõà"


def esticar(palavra: str, duracao: float) -> str:
    """Palavra gritada e arrastada ("Chama!" durando 1,5 s) vira "Chaaaama!" na legenda: repete a vogal tônica.
    Só com exclamação (a transcrição marca assim a fala gritada) e duração bem acima do normal, porque a duração
    sozinha engana (o Whisper às vezes estica a palavra por cima de um silêncio)."""
    m = re.match(r"^([^\wÀ-ú]*)([A-Za-zÀ-ú]+)(.*)$", palavra)
    if not m or "!" not in m.group(3):
        return palavra
    pre, nucleo, pos = m.groups()
    if re.match(r"^[aeiouAEIOU][aeiouAEIOU]", nucleo):     # "Uau!", "Oi!": ditongo no começo, deixa como está
        return palavra
    esperado = 0.09 * len(nucleo) + 0.2
    if len(nucleo) < 2 or duracao < max(0.8, 2.0 * esperado):
        return palavra
    low = nucleo.lower()
    # "qu"/"gu" antes de e/i: o u não é vogal ("aqui", "guerra")
    vogal = [ch in _VOGAIS and not (ch == "u" and i > 0 and low[i - 1] in "qg" and i + 1 < len(low)
                                    and low[i + 1] in "eiéí") for i, ch in enumerate(low)]
    grupos = [i for i in range(len(low)) if vogal[i] and (i == 0 or not vogal[i - 1])]   # início de cada grupo
    if not grupos:
        return palavra
    # 3 sílabas ou mais ("Dinâmico!", "Socorro!"): a vogal esticada no lugar errado fica pior que nada
    if len(grupos) >= 3:
        return palavra
    acento = next((i for i, ch in enumerate(low) if ch in "áéíóúâêôãõ"), None)
    # sem acento e terminada em consoante (fora s/m): a regra diria oxítona, mas é quase sempre palavra
    # estrangeira ("Uber!" viraria "Ubeeeer!"); na dúvida, não estica
    if acento is None and len(grupos) > 1 and not low[-1] in _VOGAIS and not re.search(r"([aeo]s|[ae]m|ens)$", low):
        return palavra
    if acento is not None:
        tonica = acento
    elif re.search(r"([aeo]s?|[ae]m|ens)$", low) and len(grupos) > 1:
        tonica = grupos[-2]                       # paroxítona: "CHAma", "VIde"
    else:
        tonica = grupos[-1]                       # oxítona: "faLAR", "aQUI"
    extra = min(4, round((duracao - esperado) / 0.2), 13 - len(nucleo))   # cabe na tela (lateral do TikTok)
    if extra < 2:
        return palavra
    # ditongo nasal ("ão", "ãe", "õe"): quem estica é a 2ª vogal ("NÃOOOO!", nunca "NÃÃÃÃO!")
    if low[tonica] in "ãõ" and tonica + 1 < len(low) and low[tonica + 1] in "oe":
        tonica += 1
        extra = max(2, extra - 1)
    elif low[tonica] in "áéíóúâêôàãõ":   # repete sem acento: "PÔOOO!", "JÁAAA!" (acento repetido fica estranho)
        extra = max(2, extra - 1)
    letra = _sem_acento(nucleo[tonica])
    letra = letra.upper() if nucleo.isupper() else letra.lower()
    return pre + nucleo[:tonica + 1] + letra * extra + nucleo[tonica + 1:] + pos


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


# palavras que merecem cor na legenda "Ênfase" (além de números, valores e exclamações)
_FORTES = {"nunca", "nada", "tudo", "muito", "absurdo", "absurda", "louco", "louca", "caraca", "caramba", "meta",
           "dinheiro", "faturei", "faturamento", "lucro", "prejuizo", "prejuízo", "sorte", "socorro", "dinamico",
           "dinâmico", "corridona", "mil", "reais", "horas", "km", "quilometros", "quilômetros", "investir", "investi",
           "maior", "melhor", "pior", "recorde", "inacreditavel", "inacreditável", "surreal", "vomitaram",
           "brabo", "bizarro", "zero", "dobro", "metade", "sozinho", "primeira", "ultima", "última"}


# muletas: com "!" no fim continuam sem destaque ("MANO!", "NÉ!", "PÔ!"): o grito é da frase, não da palavra
_MULETAS = {"mano", "vei", "veio", "ne", "cara", "tipo", "ai", "e", "po", "mds", "nossa", "pow", "uai", "oxe"}


def _marcar_enfase(pal: list) -> None:
    """Marca em cada palavra o quanto ela é "forte" (wd["enfase"]: 0 a 3), para o estilo Ênfase colorir só a
    mais forte do bloco: 3 = número/valor ("R$ 300", "143"), 2 = palavra da lista acima, 1 = exclamação ou
    palavra esticada ("Chaaaama!"), 0 = comum. Muleta ("mano", "né", "pô"...) com "!" não conta."""
    for wd in pal:
        raw = str(wd["raw"])
        nucleo = re.sub(r"[^\wÀ-ú$]", "", raw).lower()
        # "MAAANO!" e "PÔOOO!" (esticadas) também são muleta: tira acento e letra repetida antes de comparar
        base = re.sub(r"(.)\1+", r"\1", _sem_acento(nucleo))
        if re.search(r"\d|R\$", raw):
            nivel = 3
        elif nucleo in _FORTES:
            nivel = 2
        elif base in _MULETAS:
            nivel = 0
        elif raw.rstrip().endswith("!") or re.search(r"([aeiouáéíóú])\1\1", nucleo):
            nivel = 1
        else:
            nivel = 0
        wd["enfase"] = nivel


def _palavras_prontas(palavras: list, censura: dict, esticar_enfase: bool = False,
                      hora_algarismo: bool = False, regras: dict | None = None) -> list:
    pal, disfarce, grana = [], {}, set()
    juntas = _juntar_hifens(palavras)
    antes, n_antes = {(x[0], x[1]) for x in juntas}, len(juntas)
    if regras:
        juntas, grana = _numeros_do_projeto(juntas, hora_algarismo, regras)
    else:
        juntas = _numeros_por_extenso(juntas, hora_algarismo=hora_algarismo)
    unidas = set()                    # índices (em pal) dos números que juntaram várias palavras faladas
    for a, b, p, seg in juntas:
        p = texto_tela(p)             # "\n", tag ASS ou emoji vindo do Whisper
        if not p:
            continue
        if p not in disfarce:         # a mesma palavra se repete muito: a conta é feita uma vez
            disfarce[p] = mascarar_palavrao(censurar(p, censura), {"censura": censura})   # tudo o que bipa sai disfarçado
        p = disfarce[p]
        if esticar_enfase:          # só nas legendas de palavras na tela (nunca no .srt nem na legenda de frase)
            p = esticar(p, b - a)
        # sem as regras do projeto, a conta de sempre: a legenda dos cortes de hoje não muda
        if ((a, b) not in antes if regras else len(juntas) != n_antes) and re.search(r"\d", p) and b - a > 0.6:
            unidas.add(len(pal))
        pal.append({"t": a, "fim": b, "raw": p, "w": _limpar(p), "seg": seg})
        if (a, b) in grana:
            pal[-1]["grana"] = True
    for i, wd in enumerate(pal):
        # valor em reais: "R$ 340", "340 reais" (o número e a moeda) — fica verde nos estilos com destaque
        nuc = _sem_acento(re.sub(r"[^\wÀ-ú$]", "", wd["raw"]).lower())
        prox = _sem_acento(re.sub(r"[^\wÀ-ú$]", "", pal[i + 1]["raw"]).lower()) if i + 1 < len(pal) else ""
        ant = pal[i - 1] if i else None
        wd["dinheiro"] = bool(re.match(r"R\$", wd["raw"]) or (re.search(r"\d", wd["raw"]) and prox in _MOEDA_LEG)
                              or (nuc in _MOEDA_LEG and ant is not None and re.search(r"\d", ant["raw"])) or wd.get("grana"))
    for i, wd in enumerate(pal):
        # o Whisper às vezes "estica" a palavra por cima do silêncio (até 8 s): limita ao tamanho plausível
        # (o número por extenso que virou algarismo dura o tempo de ser dito: "mil e oito e sessenta e nove")
        if i not in unidas:
            wd["fim"] = min(wd["fim"], wd["t"] + max(0.6, 0.09 * len(wd["raw"]) + 0.2))
        if i + 1 < len(pal):
            wd["fim"] = max(min(wd["fim"], pal[i + 1]["t"]), wd["t"] + 0.06)
    return pal


def gerar_ass(palavras: list, total: float, titulo: str, ap: dict, modo: str, censura: dict, caminho: str,
              largura: int = 1080, altura: int = 1920, mostrar_legendas: bool = True,
              fim_legendas: float | None = None, popups: list | None = None, comentarios: list | None = None,
              outras_vozes: list | None = None, rostos_tempo: list | None = None, planos: list | None = None,
              selos: list | None = None, selo_serie: str = "", duvidosas: list | None = None,
              evitar: list | None = None, emojis_legenda: list | None = None, selo_parte: str = "",
              hora_algarismo: bool = False, textos: list | None = None, esconder: list | None = None,
              esticar: bool | None = None, motorista: bool = True) -> list:
    """palavras: [(inicio, fim, palavra, indice_do_trecho)] já no tempo do vídeo final.
    ap: aparência (config.aparencia). fim_legendas: nada de legenda depois disso (tela final).
    popups: [{"t", "texto", "rostos": [(cx, cy, meia_altura)] normalizados no quadro final}] (pop-up "R$ 300!").
    planos: inícios dos planos no vídeo final, [t] ou [(t, layout)] (layout rosto | cinema | duplo | vertical):
    a legenda tem UMA altura por plano. selos: [(t, texto)] selos de horário (canto de cima, 2 s).
    selo_serie: texto do selo da série ("DIA 12 · META 30K: R$ 8.400"), 3 s logo depois do gancho.
    duvidosas: [(ini, fim)] palavras de baixa confiança: não aparecem (se era a principal do bloco, o bloco some).
    evitar: [t] inícios de outros elementos (meme): selo e comentário não entram no mesmo segundo.
    emojis_legenda: lista que recebe os emojis da palavra-chave (modificador "emoji" da legenda, desenhados pelo
    renderizar com o overlay do FFmpeg): [{t, fim, nome, x, y, lado}] em px deste vídeo (largura x altura).
    hora_algarismo: opção do canal "Hora e números em algarismo" (1.6.3): "às 11:30", "3 corridas".
    Destaq Cut: textos = textos na tela (destaq/textos.preparar; cada um recebe "caixa", onde ficou); esconder =
    [(t0, t1)] sem legenda; esticar = a opção do ESTICAR_ENFASE só desta vez; ap["legenda"]["_projeto"] = as chaves que o
    projeto escolheu (liga as regras de hora, números, dinheiro, caixa alta, fundo e a legenda colorida em 16:9).
    motorista: canal de motorista (1.7.4: nos outros, "5 km" e "corrida" não ganham o emoji de carro, e a frase
    comprida da legenda 16:9 é dividida perto do meio).
    Devolve os pop-ups que entraram: [(tempo, texto)]."""
    W, H = largura, altura
    vertical = H > W
    tit, leg = ap["titulo"], ap["legenda"]
    escala_leg = leg.get("tamanho_pct", 100) / 100
    escala_tit = tit.get("tamanho_pct", 100) / 100
    fim_legendas = total if fim_legendas is None else fim_legendas
    if total > 1.0:          # a legenda sai ~0,15 s antes do último quadro (não "congela" no fim do vídeo)
        fim_legendas = min(fim_legendas, total - 0.15)
    proj = leg.get("_projeto")
    rostos_tempo = _amostras(rostos_tempo)
    esticar = ESTICAR_ENFASE if esticar is None else esticar
    pal = [w for w in _palavras_prontas(palavras, censura, esticar_enfase=esticar and altura > largura,
                                        hora_algarismo=hora_algarismo, regras=_regras_numeros(leg))
           if w["t"] < fim_legendas]
    if esconder:
        pal = _sem_as_escondidas(pal, esconder)
    _marcar_enfase(pal)
    for wd in pal:                       # fala de outra voz (passageira): legenda rosa
        wd["outra"] = any(a <= wd["t"] < b for a, b in outras_vozes or [])
    for w in pal:
        w["fim"] = min(w["fim"], fim_legendas)
        w["duvidosa"] = any(a <= w["t"] < b for a, b in duvidosas or [])

    if vertical:
        y_titulo = 960 if modo == "duplo" else int(H * tit.get("pos_y_pct", 17) / 100)
        y_leg = int(H * leg.get("pos_y_pct", 68) / 100)     # tela dividida: a altura é decidida por plano
        if proj and "pos_y_pct" in proj:                    # altura pedida no projeto: nunca embaixo dos botões do app
            y_leg = int(min(max(y_leg, (Y_MIN_LEGENDA + 55) * H / 1920), (Y_MAX_LEGENDA - 55) * H / 1920))
        tam_leg, tam_tit = int(88 * escala_leg), int(72 * escala_tit)
        if proj and "max_palavras" in proj:                 # mais palavras por vez: letra um pouco menor
            tam_leg = int(tam_leg * _menor_por_palavras(int(leg.get("max_palavras", 3))))
    else:
        y_titulo = 150
        tam_leg, tam_tit = int(46 * escala_leg), int(60 * escala_tit)

    contorno = 8 if leg.get("contorno", True) else 0
    tam_pop = 96 if vertical else 64
    cor_leg = _cor_ass(leg.get("cor", "#FFFFFF"))
    destaque = _cor_tag(leg.get("cor_destaque", "#FFE14D"))
    branco = _cor_tag(leg.get("cor", "#FFFFFF"))
    # Destaq Cut: a legenda ao vivo da tela mostra as mesmas cores do vídeo pronto (BT.709)
    matriz = "\nYCbCr Matrix: TV.709" if leg.get("_projeto") is not None else ""
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes{matriz}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Leg,{FONTE},{tam_leg},{cor_leg},{cor_leg},&H00000000,&H8C000000,-1,0,0,0,100,100,1,0,1,{contorno},5,5,40,40,0,1
Style: Frase,{FONTE_FRASE},{tam_leg},&H00FFFFFF,&H00FFFFFF,&H64000000,&H64000000,-1,0,0,0,100,100,0,0,3,10,0,2,160,160,70,1
Style: Tit,{FONTE},{tam_tit},{_cor_ass(tit.get('cor', '#111111'))},&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: Caixa,{FONTE},20,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Marca,{FONTE},38,&HC0FFFFFF,&HC0FFFFFF,&HD0000000,&HFF000000,-1,0,0,0,100,100,3,0,1,2,0,5,0,0,0,1
Style: Kar,{FONTE},{tam_leg},{_cor_ass(leg.get("cor_destaque", "#FFE14D"))},{cor_leg},&H00000000,&H8C000000,-1,0,0,0,100,100,1,0,1,{contorno},5,5,40,40,0,1
Style: Pop,{FONTE},{tam_pop},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,0,4,5,0,0,0,1
Style: A,Anton,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1
Style: B,Bebas Neue,120,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,0,0,5,60,60,0,1
Style: Nova,{FONTE},{tam_leg},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    livres, ceder = [], None             # textos postos à mão: a legenda é que desvia deles
    if textos:
        from .destaq import textos as _tx
        livres = _tx.por_livres(textos, W, H)
    sair = list(esconder or [])          # [(t0, t1)] em que a legenda some
    if livres:
        def ceder(blocos, ys, meia, larg_fn):
            faixa = (Y_MIN_LEGENDA * H / 1920, Y_MAX_LEGENDA * H / 1920) if vertical else (30, H - 30)
            ys, some = _tx.desviar_legenda(blocos, ys, meia, larg_fn, faixa, livres, ocupado, rostos_tempo, W, H,
                                           fim_legendas)
            sair.extend(some)
            return ys
    ocupado = []          # (y0, y1, t0, t1) em pixels: onde o pop-up de dinheiro não pode entrar
    marca = ap.get("marca_dagua", {})
    if marca.get("mostrar") and marca.get("texto"):
        txt = _esc(marca["texto"].upper())
        if vertical:   # meio da tela, abaixo do rosto e acima da legenda: fora das barras do app
            ev.append(f"Dialogue: 0,{_ts(0)},{_ts(total)},Marca,,0,0,0,,{{\\an5\\pos({W // 2},{int(H * 0.765)})}}{txt}")
        else:          # canto inferior direito, discreta
            ev.append(f"Dialogue: 0,{_ts(0)},{_ts(total)},Marca,,0,0,0,,"
                      f"{{\\an3\\pos({W - 40},{H - 30})\\fs28\\alpha&HA6&}}{txt}")

    titulo = texto_tela(titulo)
    tit_ate = 0.0                        # até quando o gancho fica na tela (só se for desenhado de verdade)
    legenda_depois_de = 0.0              # gancho que precisou descer (close): a legenda só entra depois dele
    if titulo and tit.get("mostrar", True):
        dur_tit = min(duracao_titulo([(w["t"], w["fim"], w["raw"], w["seg"]) for w in pal]), fim_legendas)
        estilo_g = tit.get("estilo") if tit.get("estilo") in ESTILOS_GANCHO else "atual"

        def fazer_gancho(y_t, fator=1.0):
            """(eventos, y0, y1) do gancho centrado em y_t, com a letra multiplicada por `fator`."""
            tit_x = dict(tit, tamanho_pct=tit.get("tamanho_pct", 100) * fator)
            if vertical and estilo_g != "atual":
                try:
                    ev_x, a0, a1 = _gancho_estilo(estilo_g, titulo, tit_x, W, H, y_t, dur_tit, modo,
                                                  leg.get("cor_destaque", "#FFE14D"))
                    if ev_x:
                        return ev_x, a0, a1
                except Exception:      # estilo com problema: o gancho de sempre
                    pass
            oc_x = []
            ev_x, _ = _gancho_atual(titulo, tit, W, H, y_t, max(20, int(tam_tit * fator)), dur_tit, modo, vertical,
                                    oc_x)
            return (ev_x, oc_x[0][0], oc_x[0][1]) if oc_x else (ev_x, 0.0, 0.0)

        ev_g, y0, y1 = fazer_gancho(y_titulo)
        if vertical and modo != "duplo" and rostos_tempo and ev_g:
            try:          # o rosto é o efeito: o gancho nunca fica nos olhos (sobe; se não couber, desce)
                ev_g, y0, y1, esconder = _gancho_fora_do_rosto(fazer_gancho, ev_g, y0, y1, rostos_tempo, dur_tit, W,
                                                               H, Y_MAX_LEGENDA * H / 1920)
                if esconder:
                    legenda_depois_de = dur_tit
            except Exception:
                pass
        if ev_g:
            ev += ev_g
            ocupado.append((y0, y1, 0.0, dur_tit))
            tit_ate = dur_tit

    # "PARTE 1" / "PARTE 2" (história em 2 partes): nos primeiros ~2,5 s, logo abaixo do gancho, fora dos olhos
    if selo_parte:
        try:
            ev += _selo_parte(selo_parte, tit_ate, W, H, fim_legendas, ocupado, rostos_tempo or [])
        except Exception:      # enfeite nunca derruba o vídeo
            pass

    # selos (horário e série): decididos antes dos comentários/pop-ups, que desviam da faixa deles
    inicios_outros = [float(p["t"]) for p in popups or [] if isinstance(p, dict) and _num_ok(p.get("t"))]
    inicios_outros += [float(c[0]) for c in comentarios or [] if c and _num_ok(c[0])]
    inicios_outros += [float(x) for x in evitar or [] if _num_ok(x)]
    try:
        ev += _selos(selos or [], selo_serie, tit_ate, W, H, fim_legendas, ocupado, inicios_outros)
    except Exception:          # enfeite nunca derruba o vídeo
        pass

    estilo_leg = leg.get("estilo") or "padrao"
    ancoras_emoji = []                   # (t, fim, x, y_topo, grupo, vizinhas) da palavra-chave de cada bloco
    n_antes_leg = len(ocupado)
    ini_ev_leg = len(ev)
    pal_leg = [w for w in pal if w["t"] >= legenda_depois_de - 1e-6] if legenda_depois_de else pal
    if proj is not None and leg.get("fundo") is False and estilo_leg == "caixa":
        estilo_leg = "padrao"            # "sem fundo": a caixa é o próprio estilo
    if mostrar_legendas and vertical and estilo_leg in ESTILOS_NOVOS:
        try:
            ev_l, faixas, ancoras_emoji = _legenda_nova(estilo_leg, pal_leg, leg, W, H, y_leg, escala_leg, branco,
                                                        leg.get("cor_destaque", "#FFE14D"), fim_legendas,
                                                        rostos_tempo, ocupado, planos, modo, ceder)
            ev += ev_l
            ocupado += faixas
            if estilo_leg == "conversa":     # os balões sobem e descem sozinhos: não desviam do texto, saem da frente
                sair += [(max(a, x[4]), min(b, x[5])) for y0, y1, a, b in faixas for x in livres
                         if a < x[5] and x[4] < b and y0 < x[3] and x[1] < y1]
        except Exception:      # estilo novo com problema: a legenda de sempre (nunca um vídeo sem legenda)
            ancoras_emoji = []
            estilo_leg = "padrao"
    if mostrar_legendas and vertical and estilo_leg not in ESTILOS_NOVOS:
        n_pal, letras = int(leg.get("max_palavras", 3)), 16 if escala_leg >= 0.95 else 20
        if proj and "max_palavras" in proj and n_pal > 3:       # mais palavras por vez (a letra já diminuiu)
            letras = 7 * n_pal
        if proj and leg.get("caixa_alta") is False:
            _caixa_de_frase(pal_leg)
            for wd in pal_leg:
                wd["w"] = _txt_palavra(wd, False)
        blocos = _blocos(pal_leg, max_pal=n_pal, max_chars=letras)
        blocos = _sem_duvidosas(blocos)
        blocos = _caber_largura(blocos, tam_leg, LARG_MAX_BLOCO * W / 1080)
        try:
            ys = _y_blocos(blocos, rostos_tempo or [], W, H, y_leg, tam_leg, ocupado, planos, modo)
        except Exception:      # desviar do rosto é um extra: nunca derruba a legenda
            ys = None
        try:                   # o rosto que passa pela legenda no meio do plano (chicote, câmera mexendo)
            f_leg = _fonte_pil(tam_leg)
            blocos, ys = _blocos_por_tempo(blocos, ys or [y_leg] * len(blocos), rostos_tempo or [], W, H, y_leg,
                                           tam_leg * 0.62, lambda bl: _largura(f_leg, " ".join(x["w"] for x in bl), 1),
                                           Y_MAX_LEGENDA * H / 1920 - tam_leg * 0.62, ocupado)
        except Exception:
            pass
        f_leg = _fonte_pil(tam_leg)
        larg_bl = lambda bl: _largura(f_leg, " ".join(x["w"] for x in bl), 1)       # noqa: E731
        if ceder:
            ys = ceder(blocos, ys or [y_leg] * len(blocos), lambda bl: tam_leg * 0.62, larg_bl)
        if proj and leg.get("fundo") and estilo_leg != "caixa":
            ev += _fundos(blocos, ys or [y_leg] * len(blocos), larg_bl, tam_leg * 0.62, W, fim_legendas)
        ev += _legenda_palavras(blocos, estilo_leg, W, y_leg, tam_leg, contorno, destaque, branco,
                                leg.get("cor_destaque", "#FFE14D"), fim_legendas, ys, leg.get("cor_dinheiro"))
        meia = tam_leg * 0.75
        for bi, bl in enumerate(blocos):              # a faixa de cada bloco (na altura do plano dele)
            yb = ys[bi] if ys and bi < len(ys) else y_leg
            ocupado.append((yb - meia, yb + meia, bl[0]["t"], bl[-1]["fim"] + 0.4))
        if leg.get("emoji") and emojis_legenda is not None:
            try:
                ancoras_emoji = _ancoras_classicas(pal_leg, blocos, ys, W, y_leg, tam_leg, fim_legendas)
            except Exception:
                ancoras_emoji = []
    n_depois_leg = len(ocupado)
    if mostrar_legendas and not vertical and proj is not None:
        ev_l, faixas = _legenda_deitada(pal, leg, W, H, tam_leg, fim_legendas, ceder, [t for x in livres for t in x[4:]],
                                       equilibrar=not motorista)
        ev += ev_l
        ocupado += faixas
        n_depois_leg = len(ocupado)
    elif mostrar_legendas and not vertical:
        frases = _frases([w for w in pal if not w["duvidosa"]], equilibrar=not motorista)
        for bi, bl in enumerate(frases):
            ini, fim = bl[0]["t"], bl[-1]["fim"] + 0.6
            if bi + 1 < len(frases):
                fim = min(fim, frases[bi + 1][0]["t"])
            texto = _esc(" ".join(x["raw"] for x in bl))
            ev.append(f"Dialogue: 1,{_ts(ini)},{_ts(fim)},Frase,,0,0,0,,{_duas_linhas(texto)}")
        ocupado.append((H - 70 - 2.6 * tam_leg, H, 0.0, fim_legendas))
    if textos:
        sair += _tx.por_automaticos(textos, W, H, ocupado, rostos_tempo)
    if sair and len(ev) > ini_ev_leg:
        from .destaq.textos import esconder as _esconder
        ev[ini_ev_leg:] = _esconder(ev[ini_ev_leg:], sair)
    if textos:
        ocupado += [(t["_ret"][1], t["_ret"][3], t["t0"], t["t1"]) for t in textos if t.get("_ret")]

    # comentários na tela (narrador reagindo: "Abriu a porta do motorista?"): entram ANTES dos pop-ups e ficam
    # no "ocupado", para o pop-up nunca cair em cima deles
    # pop-ups que vão entrar de fato: nada com o gancho na tela, nem passando para a tela final
    estilo_pop = (ap.get("memes") or {}).get("estilo_popup", "classico")
    d_pop = dur_popup(estilo_pop)
    pops = []
    for p in popups or []:
        try:
            if math.isfinite(float(p["t"])) and float(p["t"]) >= tit_ate and float(p["t"]) + d_pop <= fim_legendas:
                pops.append(p)
        except (TypeError, ValueError, KeyError):
            continue
    pops.sort(key=lambda p: float(p["t"]))
    for c in comentarios or []:
        try:
            tm, texto = float(c[0]), texto_tela(c[1])
            rostos_c = list(c[2]) if len(c) > 2 and c[2] else []
            if not math.isfinite(tm) or tm < 0 or not texto:
                continue
            dur_c = duracao_comentario(texto)
            # um de cada vez: comentário que dividiria a tela com um pop-up (que entra de verdade) fica de fora
            if any(float(p["t"]) < tm + dur_c + 0.4 and tm < float(p["t"]) + d_pop + 0.4 for p in pops):
                continue
            if any(abs(tm - float(x)) < 1.0 for x in evitar or [] if _num_ok(x)):   # nunca 2 novidades no mesmo segundo
                continue
            ev += _comentario(tm, texto, rostos_c, W, H, tam_leg, ocupado, fim_legendas)
        except Exception:             # enfeite nunca derruba o vídeo
            continue

    usados = []
    if pops:
        if vertical:   # selo/identidade do canal (desenhado pelo renderizar) fica em 76,5% da altura
            ocupado.append((H * 0.765 - 45, H * 0.765 + 45, 0.0, total))
        for p in pops:
            try:
                desenho = _popup(p, W, H, tam_pop, ocupado, estilo_pop, ocupado[n_antes_leg:n_depois_leg],
                                 leg.get("cor_dinheiro") or COR_VERDE)
                if desenho:                   # sem lugar livre (rosto, selo, gancho): o pop-up não entra
                    if p.get("_legenda_cede"):     # dinheiro: a legenda sai do lugar enquanto ele está na tela
                        ev = _legenda_cede(ev, *p["_legenda_cede"])
                    ev += desenho
                    usados.append((p["t"], p["texto"]))
            except Exception:         # enfeite nunca derruba o vídeo
                continue

    if leg.get("emoji") and emojis_legenda is not None and ancoras_emoji:
        try:
            outros = ocupado[:n_antes_leg] + ocupado[n_depois_leg:]
            inicios = [float(c[0]) for c in comentarios or [] if c and _num_ok(c[0])]
            inicios += [float(x) for x in evitar or [] if _num_ok(x)]
            # nunca junto do pop-up (que já mostra o valor) nem começando no mesmo segundo que ele
            bloqueios = [(float(t) - 1.0, float(t) + d_pop + 0.4) for t, _ in usados]
            emojis_legenda += _emojis_chave(ancoras_emoji, W, H, rostos_tempo or [], outros, tit_ate, fim_legendas,
                                            inicios, bloqueios, motorista)
        except Exception:     # enfeite nunca derruba o vídeo
            pass

    if textos:                    # por cima de tudo
        ev += _tx.eventos(textos, W, H, leg.get("cor_dinheiro") or COR_VERDE, leg.get("cor_destaque", "#FFE14D"))
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(cab + "\n".join(ev) + "\n")
    return usados


# ---------------------------------------------------------------- legenda por projeto (Destaq Cut)
def _regras_numeros(leg: dict) -> dict | None:
    """As regras de número do projeto para _palavras_prontas; None = nenhuma (a legenda de sempre)."""
    if leg.get("_projeto") is None:       # corte automático: só o "R$" na frente, se a pessoa disse "sempre" (contrato 7.3)
        return {"hora": None, "numeros": None, "prefixo": True} if leg.get("prefixo_dinheiro") is True else None
    r = {"hora": leg.get("hora"), "numeros": leg.get("numeros"), "prefixo": leg.get("prefixo_dinheiro") is True}
    return r if any(r.values()) else None


def _menor_por_palavras(n: int) -> float:
    return {4: 0.88, 5: 0.8, 6: 0.72}.get(min(n, 6), 1.0)


def _sem_as_escondidas(pal: list, esconder: list) -> list:
    """Tira as palavras ditas dentro das faixas escondidas; a legenda não junta o antes com o depois delas."""
    out, corte = [], 0
    for wd in pal:
        meio = (wd["t"] + wd["fim"]) / 2
        if any(a <= meio < b for a, b in esconder):
            corte += 1
            continue
        out.append(dict(wd, seg=(wd["seg"], corte)))
    return out


def _fundos(blocos: list, ys: list, larg_fn, meia: float, W: int, fim_legendas: float) -> list:
    """Caixa escura atrás de cada bloco da legenda (regra "fundo")."""
    ev = []
    for bi, bl in enumerate(blocos):
        prox = blocos[bi + 1][0]["t"] if bi + 1 < len(blocos) else fim_legendas
        fim = prox if prox - bl[-1]["fim"] < 0.6 else min(bl[-1]["fim"] + 0.35, prox)
        if fim > bl[0]["t"]:
            ev.append(_fundo(bl[0]["t"], fim, W / 2, ys[bi], larg_fn(bl) + 0.7 * meia, 2.15 * meia))
    return ev


def _fundo(t0: float, t1: float, cx: float, cy: float, bw: float, bh: float) -> str:
    return (f"Dialogue: 0,{_ts(t0)},{_ts(t1)},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{cy:.0f})\\c&H000000&\\1a&H59&\\bord0\\shad0"
            f"\\p1}}{_ret_arredondado(0, 0, bw, bh, min(bh * 0.22, 26))}")


def _em_linhas(ps: list, larg_max: float, medir) -> list:
    """As palavras numa linha ou, se não couber, em duas de largura parecida."""
    if medir(ps) <= larg_max or len(ps) < 2:
        return [ps]
    cortes = [c for c in range(1, len(ps)) if not _par_inseparavel(ps[c - 1], ps[c])] or [len(ps) // 2]
    c = min(cortes, key=lambda c: max(medir(ps[:c]), medir(ps[c:])))
    return [ps[:c], ps[c:]]


def _legenda_deitada(pal: list, leg: dict, W: int, H: int, tam: int, fim_legendas: float, ceder, trocas: list,
                     equilibrar: bool = False) -> tuple:
    """A legenda de frase do 16:9 num projeto do Destaq Cut: obedece cor, tamanho, altura, fundo, caixa alta, palavras por
    vez, destaque (só se o projeto escolheu a cor dele) e o verde do dinheiro. trocas = instantes em que um texto posto à mão entra ou sai:
    a frase pode mudar de altura ali. Devolve (eventos, faixas ocupadas)."""
    proj = leg.get("_projeto") or ()
    maiusc, fundo = leg.get("caixa_alta") is True, leg.get("fundo") is not False
    por_vez = int(leg.get("max_palavras", 3)) if "max_palavras" in proj else 0
    destaca = "cor_destaque" in proj
    pal = [w for w in pal if not w["duvidosa"]]
    if destaca:
        _marcar_chave(pal)
    for wd in pal:
        wd["tela"] = _esc(wd["raw"].upper() if maiusc else wd["raw"])
    f, esp = _fonte_pil(tam, "Inter-Bold.otf"), 0.0
    larg_max = 0.62 * W if tam <= 46 else 0.84 * W
    alt = tam * 1.12

    def medir(ps):
        return _largura(f, " ".join(x["tela"] for x in ps), esp)
    frases = []
    for fr in _frases(pal, max_chars=84 if por_vez == 0 else 10 ** 6, equilibrar=equilibrar and not por_vez):
        cur = []
        for wd in fr:
            cheio = por_vez and len(cur) >= por_vez and not _par_inseparavel(cur[-1], wd)
            if cur and (cheio or any(medir(x) > larg_max for x in _em_linhas(cur + [wd], larg_max, medir))):
                frases.append(cur)
                cur = []
            cur.append(wd)
        if cur:
            frases.append(cur)
    linhas = [_em_linhas(fr, larg_max, medir) for fr in frases]
    meia = {id(fr): alt * len(li) / 2 + 0.22 * tam for fr, li in zip(frases, linhas)}
    larg = {id(fr): max(medir(x) for x in li) + 0.8 * tam for fr, li in zip(frases, linhas)}
    vezes, ys = [], []           # [(frase, linhas, ini, fim)]: a frase dividida pela entrada ou saída de um texto repete
    for bi, (fr, li) in enumerate(zip(frases, linhas)):
        ini, fim = fr[0]["t"], min(fr[-1]["fim"] + 0.6, fim_legendas)
        if bi + 1 < len(frases):
            fim = min(fim, frases[bi + 1][0]["t"])
        if fim <= ini:
            continue
        m = meia[id(fr)]
        # sem altura escolhida, o pé da legenda fica no lugar de sempre (60 px da borda de baixo)
        y = H * leg.get("pos_y_pct", 90) / 100 if "pos_y_pct" in proj else H - 60 - m
        pontos = [ini] + sorted(t for t in set(trocas) if ini + 0.3 < t < fim - 0.3) + [fim]
        for a, b in zip(pontos, pontos[1:]):
            vezes.append((fr, li, a, b))
            ys.append(int(min(max(y, 30 + m), H - 30 - m)))
    if ceder:
        blocos = [[{"t": a, "fim": b - 0.6, "de": id(fr)}] for fr, _, a, b in vezes]
        ys = ceder(blocos, ys, lambda bl: meia[bl[0]["de"]], lambda bl: larg[bl[0]["de"]])
    verde, branco = _cor_tag(leg.get("cor_dinheiro") or COR_VERDE), _cor_tag(leg.get("cor", "#FFFFFF"))
    dest = _cor_tag(leg.get("cor_destaque", "#FFE14D"))
    borda = "\\bord0\\shad0" if fundo else f"\\bord{tam * 0.075:.1f}\\3c&H000000&\\shad{tam * 0.05:.1f}\\4c&H000000&\\4a&H70&"

    def cor(x):
        return verde if x.get("dinheiro") else dest if destaca and x.get("chave") else branco
    ev, faixas = [], []
    for (fr, li, ini, fim), y in zip(vezes, ys):
        m = meia[id(fr)]
        if fundo:
            ev.append(_fundo(ini, fim, W / 2, y, larg[id(fr)], 2 * m))
        partes, atual = [], None
        for n, x in enumerate(li):
            palavras_l = []
            for wd in x:
                c = cor(wd)
                palavras_l.append((f"{{\\c&H{c}&}}" if c != atual else "") + wd["tela"])
                atual = c
            partes.append(" ".join(palavras_l))
        for n, x in enumerate(partes):          # uma linha por evento: a distância entre elas é a daqui, não a da fonte
            yl = y + alt * (n - (len(partes) - 1) / 2)
            inicio = "" if x.startswith("{\\c") else f"\\c&H{cor(li[n][0])}&"
            ev.append(_ev(1, ini, fim, f"{{\\an5\\pos({W // 2},{yl:.0f})\\fn{FONTE_FRASE}\\b1\\fs{tam}{borda}{inicio}}}{x}"))
        faixas.append((y - m, y + m, ini, fim))
    return ev, faixas


def _num_ok(v) -> bool:
    try:
        return not isinstance(v, bool) and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


LARG_MAX_BLOCO = 800        # largura máxima de um bloco da legenda (px num vídeo de 1080 de largura)
MUDA_LEGENDA_MIN = 2.5      # a legenda muda de altura no máximo 1 vez por plano e com 2,5 s ou mais entre mudanças


def _sem_duvidosas(blocos: list) -> list:
    """Palavra de baixa confiança não aparece; se ela era a principal do bloco (a de maior ênfase), o bloco some."""
    out = []
    for bl in blocos:
        if not any(x.get("duvidosa") for x in bl):
            out.append(bl)
            continue
        niveis = [int(x.get("enfase") or 0) for x in bl]
        principal = max(range(len(bl)), key=lambda j: (niveis[j], -j))
        if bl[principal].get("duvidosa") and (niveis[principal] > 0 or len(bl) == 1):
            continue
        resto = [x for x in bl if not x.get("duvidosa")]
        if resto:
            out.append(resto)
    return out


def _caber_largura(blocos: list, tam: int, larg_max: float) -> list:
    """Divide o bloco que passaria de `larg_max` px (ex.: 16 letras largas a 88 px dão ~840 px)."""
    f = _fonte_pil(tam)
    out = []
    for bl in blocos:
        cur = []
        for wd in bl:
            if cur and _largura(f, " ".join(x["w"] for x in cur + [wd]), 1) > larg_max:
                out.append(cur)
                cur = []
            cur.append(wd)
        if cur:
            out.append(cur)
    return out


def _y_blocos(blocos: list, rostos_tempo: list, W: int, H: int, y_leg: int, tam: int, ocupado: list | None = None,
              planos: list | None = None, modo: str = "", meia: float | None = None, larg_fn=None,
              y_max: float | None = None) -> list:
    """Altura de cada bloco da legenda: UMA por plano (entre duas trocas de plano), para a legenda não pular.
    planos: [t] ou [(t, layout)]. Recorte do rosto: junta as zonas dos olhos (testa até a boca) de todos os rostos do
    plano; se elas cruzarem a faixa da legenda por 0,6 s ou mais, a legenda do plano inteiro desce para abaixo da
    boca (folga de 1/4 da altura do rosto, no máximo até 76% da altura) ou, se não couber, sobe para acima da
    cabeça (fora do gancho). Tela dividida: a legenda fica na emenda (y = metade) se não tocar a boca do rosto de
    cima nem a testa do de baixo; senão, na posição normal. Entre duas mudanças de altura, pelo menos 2,5 s.
    Estilos com outra fonte/altura passam a meia altura do bloco (meia), a medida da largura (larg_fn) e o y mais
    baixo permitido para o centro (y_max; o padrão é 76% da altura)."""
    f = _fonte_pil(tam)
    if meia is None:
        meia = tam * 0.62              # altura da letra + contorno, para cada lado do centro
    if y_max is None:
        y_max = 0.76 * H
    lista = []
    for x in planos or []:
        t, lay = (x[0], x[1]) if isinstance(x, (tuple, list)) else (x, None)
        if _num_ok(t):
            lista.append((float(t), lay or modo))
    lista.sort(key=lambda c: c[0])
    if not lista or lista[0][0] > 1e-6:
        lista.insert(0, (0.0, lista[0][1] if lista else modo))
    cortes, layouts = [c[0] for c in lista], [c[1] for c in lista]
    passo = 0.2                        # espaçamento das amostras de rosto (renderizar._rostos_no_tempo)

    def plano_de(t):
        k = 0
        for j, c in enumerate(cortes):
            if c <= t + 1e-6:
                k = j
        return k

    def livre_ocupado(y, t0, t1):
        return not any(ta < t1 and t0 < tb and y - meia < b and a < y + meia for a, b, ta, tb in ocupado or [])

    grupos: dict = {}
    for bi, bl in enumerate(blocos):
        grupos.setdefault(plano_de(bl[0]["t"]), []).append(bi)
    ys = [y_leg] * len(blocos)
    y_ant, t_mudou = y_leg, -1e9
    for k in sorted(grupos):
        idx = grupos[k]
        t0 = cortes[k] if k < len(cortes) else 0.0
        t1 = cortes[k + 1] if k + 1 < len(cortes) else float("inf")
        t0 = min(t0, blocos[idx[0]][0]["t"])
        t1 = max(min(t1, blocos[idx[-1]][-1]["fim"] + 0.3), blocos[idx[-1]][-1]["fim"])
        amostras = _no_tempo(rostos_tempo, t0 - 0.1, t1 + 0.1)
        y_plano = y_leg
        if layouts[k] == "duplo":
            seam = H / 2
            # boca do rosto de cima (zona até a boca) e testa do de baixo
            bate = any(seam - meia < z[3] and z[2] < seam + meia
                       for _, lst in amostras for z in zonas_rosto(lst, W, H))
            if not bate and livre_ocupado(seam, t0, t1):
                y_plano = int(seam)
        else:
            larg = max(larg_fn(blocos[b]) if larg_fn else _largura(f, " ".join(x["w"] for x in blocos[b]), 1)
                       for b in idx)
            x0, x1 = W / 2 - larg / 2 - 10, W / 2 + larg / 2 + 10
            zonas, alturas, tempo_bate = [], [], 0.0
            for t, lst in amostras:
                bateu = False
                for r, z in zip(lst, zonas_rosto(lst, W, H)):
                    if not (z[0] < x1 and x0 < z[1]):
                        continue
                    zonas.append(z)
                    alturas.append(2 * max(r[2], 0.05) * H)
                    if y_leg - meia < z[3] and z[2] < y_leg + meia:
                        bateu = True
                tempo_bate += passo if bateu else 0.0
            if tempo_bate >= 0.6 - 1e-6:   # cruzou só de passagem: fica onde a pessoa escolheu
                topo, base = min(z[2] for z in zonas), max(z[3] for z in zonas)
                alt_rosto = max(alturas) if alturas else 0.1 * H

                def livre(y):
                    if any(y - meia < zy1 and zy0 < y + meia for _, _, zy0, zy1 in zonas):
                        return False
                    return livre_ocupado(y, t0, t1)

                baixo = base + 0.25 * alt_rosto + meia          # prefere descer (abaixo da boca)
                cima = topo - meia - 12
                for y in (baixo, cima):
                    if 0.16 * H <= y <= y_max and livre(y):
                        y_plano = int(round(y))
                        break
        if y_plano != y_ant:
            if blocos[idx[0]][0]["t"] - t_mudou < MUDA_LEGENDA_MIN:   # mudou há pouco: fica onde estava
                y_plano = y_ant
            else:
                t_mudou = blocos[idx[0]][0]["t"]
        for b in idx:
            ys[b] = y_plano
        y_ant = y_plano
    return ys


SEGURA_MIN = 0.5            # a legenda que mudou de altura por causa do rosto fica pelo menos 0,5 s no lugar novo
PASSAGEM_ROSTO = 0.5        # rosto que fica menos que isso na faixa da legenda é passagem: ela não sai do lugar


def _y_por_tempo(blocos: list, ys: list, rostos_tempo: list, W: int, H: int, y_padrao: float, meia: float, larg_fn,
                 y_max: float, ocupado: list | None = None, ext_fn=None) -> list:
    """Altura de cada bloco olhando o rosto AMOSTRA POR AMOSTRA durante o bloco (a do plano, de _y_blocos, é o ponto de
    partida). O rosto que cruza a faixa da legenda (testa até a boca, com folga) no meio do plano faz o bloco ir para
    a altura livre mais perto (acima ou abaixo dele); sem lugar livre, o bloco some (o áudio continua). Bloco sem
    nenhum rosto nas amostras (estrada, painel) volta à altura padrão. Para não "piscar", a altura nova dura pelo
    menos SEGURA_MIN. ext_fn(bloco) = (px acima do y, px abaixo do y) do texto; sem ela, `meia` para os dois lados.
    y_max = o centro mais baixo permitido para um bloco de `meia` (o texto nunca passa de Y_MAX_LEGENDA). None =
    escondido."""
    margem = 12 * H / 1920
    topo_min, base_max = Y_MIN_LEGENDA * H / 1920, y_max + meia
    passo = 12 * H / 1920

    def fim_tela(bi):              # até quando o bloco fica na tela (o mesmo fim_bloco dos desenhos)
        bl = blocos[bi]
        if bi + 1 < len(blocos):
            prox = blocos[bi + 1][0]["t"]
            return prox if prox - bl[-1]["fim"] < 0.6 else min(bl[-1]["fim"] + 0.35, prox)
        return bl[-1]["fim"] + 0.35

    def faixas_do(bl, t1):
        t0 = bl[0]["t"]
        larg = larg_fn(bl)
        bx0, bx1 = W / 2 - larg / 2 - 10, W / 2 + larg / 2 + 10
        amostras = _no_tempo(rostos_tempo, t0 - 0.1, t1 + 0.1)
        fx = [(t,) + _faixa_rosto(r, H, TESTA_ACIMA, BOCA_ABAIXO) for t, lst in amostras for r in lst
              if _x_rosto(r, W, H)[0] < bx1 and bx0 < _x_rosto(r, W, H)[1]]
        return [lst for _, lst in amostras], fx

    def livre(y, fx, t0, t1, a, b, tolera=0):
        """Livre do rosto e do que já está na tela. tolera = quantas amostras de rosto podem passar pela faixa (a
        legenda só sai do lugar dela se o rosto ficar ali 0,5 s ou mais: menos que isso é passagem)."""
        if y - a < topo_min - 0.5 or y + b > base_max + 0.5:
            return False
        if len({t for t, f0, f1 in fx if f0 < y + b and y - a < f1}) > tolera:
            return False
        # longe do gancho/selo (12% da altura): legenda logo embaixo do gancho parece um 2º gancho empilhado
        return not any(ta < t1 and t0 < tb and y - a < z1 + folga_oc and z0 - folga_oc < y + b
                       for z0, z1, ta, tb in ocupado or [])

    folga_oc = 0.12 * H
    passagem = max(int(round(PASSAGEM_ROSTO / 0.2)) - 1, 0)    # amostras de 0,2 s que ainda contam como passagem
    out, info = [], []
    ult_conflito = -1e9            # fim do último bloco que precisou sair do lugar
    for bi, bl in enumerate(blocos):
        y = ys[bi] if bi < len(ys) and ys[bi] is not None else y_padrao
        a, b = ext_fn(bl) if ext_fn else (meia, meia)
        t0, t1 = bl[0]["t"], fim_tela(bi)
        amostras, fx = faixas_do(bl, t1)
        info.append((fx, t0, t1, a, b))
        ant = out[-1] if out else None             # a altura do bloco anterior, se servir (a legenda não "treme")
        if amostras and not any(amostras):          # sem rosto nenhum: altura padrão (nada para desviar)
            out.append(y_padrao if livre(y_padrao, [], t0, t1, a, b) else y)
            continue
        if livre(y, fx, t0, t1, a, b, passagem):
            # histerese: acabou de sair do lugar por causa do rosto; só volta depois de 0,5 s livre
            if ant is not None and ant != y and t0 - ult_conflito < PASSAGEM_ROSTO and livre(ant, fx, t0, t1, a, b):
                out.append(ant)
            else:
                out.append(y)
            continue
        ult_conflito = t1
        if ant is not None and ant != y and livre(ant, fx, t0, t1, a, b):
            out.append(ant)
            continue
        cands = {y_padrao}
        if fx:
            cands |= {max(f1 for _, _, f1 in fx) + margem + a, min(f0 for _, f0, _ in fx) - margem - b}
        k = topo_min + a
        while k <= base_max - b:                     # e qualquer altura livre (de 12 em 12 px)
            cands.add(k)
            k += passo
        cands = sorted(cands, key=lambda c: abs(c - y))
        out.append(next((int(round(c)) for c in cands if livre(c, fx, t0, t1, a, b)), None))
    # sem "pisca" (histerese): um trecho curto (< 1 s) numa altura entre dois trechos em outra altura fica com a
    # altura de um dos vizinhos, se ali estiver livre durante o trecho todo (embaixo -> em cima -> embaixo em 1,6 s
    # vira uma altura só)
    for _ in range(3):
        mudou = False
        trechos, i = [], 0
        while i < len(out):
            j = i
            while j + 1 < len(out) and out[j + 1] == out[i]:
                j += 1
            trechos.append((i, j))
            i = j + 1
        for n in range(1, len(trechos) - 1):
            i, j = trechos[n]
            if out[i] is None or info[j][2] - info[i][1] >= 2 * PASSAGEM_ROSTO:
                continue
            for viz in (out[trechos[n - 1][0]], out[trechos[n + 1][0]]):
                if viz is not None and viz != out[i] and all(
                        livre(viz, info[k][0], info[k][1], info[k][2], info[k][3], info[k][4]) for k in range(i, j + 1)):
                    for k in range(i, j + 1):
                        out[k] = viz
                    mudou = True
                    break
            else:
                # os dois vizinhos na MESMA altura "fora do lugar" e o trecho do meio volta para o lugar de sempre:
                # procura uma altura livre para os três trechos juntos (sobe e desce uma vez só)
                a_, b_ = trechos[n - 1][0], trechos[n + 1][1]
                v0, v1 = out[a_], out[b_]
                if v0 is None or v1 is None or v0 == out[i] or v1 == out[i]:
                    continue
                alvo = (v0 + v1) / 2
                k_ = topo_min + max(info[k][3] for k in range(a_, b_ + 1))
                cands = []
                while k_ <= base_max - max(info[k][4] for k in range(a_, b_ + 1)):
                    cands.append(k_)
                    k_ += passo
                for c in sorted(cands, key=lambda c: abs(c - alvo)):
                    if abs(c - alvo) > 0.2 * H:
                        break
                    if all(livre(c, info[k][0], info[k][1], info[k][2], info[k][3], info[k][4])
                           for k in range(a_, b_ + 1)):
                        for k in range(a_, b_ + 1):
                            out[k] = int(round(c))
                        mudou = True
                        break
                if mudou:
                    break
        if not mudou:
            break
    return out


def _sem_escondidos(blocos: list, ys: list) -> tuple:
    """Tira os blocos escondidos (y None) de _y_por_tempo."""
    pares = [(bl, y) for bl, y in zip(blocos, ys) if y is not None]
    return [b for b, _ in pares], [y for _, y in pares]


def _blocos_por_tempo(blocos: list, ys: list, *args, ext_compacto=None, compactos: set | None = None,
                      **kw) -> tuple:
    """_y_por_tempo + o que fazer com o bloco que ficaria escondido (ou iria para longe, a mais de 20% da altura):
    1) estilo alto (empilhado): primeiro a versão compacta, 1 linha de até 3 palavras (ext_compacto; os blocos que
    usam ficam em `compactos`, pelo id da 1ª palavra); 2) dividir o bloco em 2 (e de novo, se preciso): o rosto que passa só por
    uma parte dele mexe só naquela parte, e o pedaço menor cabe perto do lugar de sempre. Só então esconde.
    Devolve (blocos, ys) sem os escondidos."""
    H = args[2]                  # args: rostos_tempo, W, H, y_padrao, meia, larg_fn, y_max, ocupado
    compactos = compactos if compactos is not None else set()
    ext_normal = kw.pop("ext_fn", None)
    if ext_compacto is not None:
        def ext_mix(bl):
            if id(bl[0]) in compactos:
                return ext_compacto(bl)
            return ext_normal(bl) if ext_normal else None
        kw["ext_fn"] = ext_mix if ext_normal else (lambda bl: ext_compacto(bl) if id(bl[0]) in compactos
                                                   else (args[4], args[4]))
    elif ext_normal is not None:
        kw["ext_fn"] = ext_normal

    def ruim(bl, y0, y1):          # escondido, ou mandado para longe (o bloco menor cabe perto do lugar dele)
        return y1 is None or (len(bl) > 1 and abs(y1 - y0) > 0.2 * H)
    ys2 = _y_por_tempo(blocos, ys, *args, **kw)
    if ext_compacto is not None and any(ruim(bl, y0, y1) for bl, y0, y1 in zip(blocos, ys, ys2)):
        # a versão compacta é 1 linha de até 3 palavras (letra grande, legível): o bloco alto vira pedaços
        nb, ny = [], []
        for bl, y0, y1 in zip(blocos, ys, ys2):
            if not ruim(bl, y0, y1):
                nb.append(bl)
                ny.append(y0)
                continue
            cur = []
            for wd in bl:
                if cur and len(cur) >= 3 and not _par_inseparavel(cur[-1], wd):
                    nb.append(cur)
                    ny.append(y0)
                    compactos.add(id(cur[0]))
                    cur = []
                cur.append(wd)
            if cur:
                nb.append(cur)
                ny.append(y0)
                compactos.add(id(cur[0]))
        blocos, ys = nb, ny
        ys2 = _y_por_tempo(blocos, ys, *args, **kw)
    for _ in range(2):
        if not any(ruim(bl, y0, y1) and len(bl) > 1 for bl, y0, y1 in zip(blocos, ys, ys2)):
            break
        nb, ny = [], []
        for bl, y0, y1 in zip(blocos, ys, ys2):
            if ruim(bl, y0, y1) and len(bl) > 1:
                # corta no meio, mas nunca entre "R$" e o valor nem entre o número e a unidade
                cortes = [m for m in range(1, len(bl)) if not _par_inseparavel(bl[m - 1], bl[m])]
                if not cortes:
                    nb.append(bl)
                    ny.append(y0)
                    continue
                m = min(cortes, key=lambda c: abs(c - len(bl) / 2))
                nb += [bl[:m], bl[m:]]
                ny += [y0, y0]
                if id(bl[0]) in compactos:
                    compactos.add(id(bl[m]))
            else:
                nb.append(bl)
                ny.append(y0)
        blocos, ys = nb, ny
        ys2 = _y_por_tempo(blocos, ys, *args, **kw)
    return _sem_escondidos(blocos, ys2)


SELO_X, SELO_Y, SELO_TAM, SELO_RAIO = 60, 270, 46, 18   # 46 px: legível no celular (crítico: 44-48)
SELO_DUR, SELO_SERIE_DUR = 2.0, 3.0


def _pilula(t0: float, t1: float, texto: str, W: int, H: int, x: float, y: float, tam: int, centro: bool) -> list:
    """Pílula preta a 60% com texto branco Inter Bold: entra em 150 ms, sai em 200 ms."""
    f = _fonte_pil(tam, "Inter-Bold.otf")
    larg = _largura(f, texto)
    pad_x, alt = 0.6 * tam, 1.5 * tam
    bw = larg + 2 * pad_x
    x0 = x - bw / 2 if centro else x
    T = f"{_ts(t0)},{_ts(t1)}"
    fad = "\\fad(150,200)"
    return [f"Dialogue: 10,{T},Caixa,,0,0,0,,{{\\an7\\pos({x0:.0f},{y - alt / 2:.0f})\\c&H000000&\\alpha&H66&"
            f"\\bord0\\shad0{fad}\\p1}}{_ret_arredondado(0, 0, bw, alt, SELO_RAIO)}",
            f"Dialogue: 11,{T},Pop,,0,0,0,,{{\\an4\\pos({x0 + pad_x:.0f},{y:.0f})\\fn{FONTE_BOLD}\\b1\\fs{tam}"
            f"\\c&HFFFFFF&\\bord0\\shad0{fad}}}{_esc(texto)}"]


SELO_PARTE_INI, SELO_PARTE_FIM = 0.2, 2.7


def _tam_que_cabe(texto: str, tam: int, largura_max: float) -> int:
    """1.7.4 (crítico): tamanho da letra para a pílula (texto + folga 0,6 da letra de cada lado) caber em
    `largura_max`. Igual à prévia do Desafio (PilulaVideo encolhe a pílula inteira): selo longo (até 40 letras)
    passava da largura do vídeo de 1080 px. Nunca aumenta; piso de 40% (o texto já vem limitado a 40 letras)."""
    f = _fonte_pil(tam, "Inter-Bold.otf")
    bw = _largura(f, texto) + 1.2 * tam
    if bw <= largura_max or bw <= 0:
        return tam
    return max(int(tam * largura_max / bw), int(tam * 0.4), 1)


def _selo_parte(texto: str, tit_ate: float, W: int, H: int, fim: float, ocupado: list, rostos_tempo: list) -> list:
    """Selo "PARTE 1" da história em 2 partes: a mesma pílula do selo de horário (46 px), de 0,2 a 2,7 s. O gancho está
    na tela nesse tempo: o selo fica logo ABAIXO da caixa dele (nunca por cima), à esquerda; se ali cobrir os olhos de
    alguém, vai para a direita. Sem gancho: na altura do selo de horário (y=270). Registra a faixa no ocupado."""
    texto = texto_tela(texto)[:20].strip()
    t0, t1 = SELO_PARTE_INI, min(SELO_PARTE_FIM, fim)
    if not texto or t1 - t0 < 0.8:
        return []
    vertical = H > W
    tam = SELO_TAM if vertical else 34
    alt = 1.5 * tam
    f = _fonte_pil(tam, "Inter-Bold.otf")
    bw = _largura(f, texto) + 1.2 * tam
    y = SELO_Y if vertical else 70
    caixas_tit = [b for a, b, ta, tb in ocupado if ta <= 0.0 and tit_ate > 0 and abs(tb - tit_ate) < 1e-6]
    if caixas_tit:
        y = max(y, max(caixas_tit) + 24 + alt / 2)
    zonas = [z for t, lst in rostos_tempo if t0 - 0.2 <= t <= t1 + 0.2 for z in zonas_rosto(lst, W, H)]
    margem = SELO_X if vertical else 40

    def cobre(x0):
        return sum(max(0.0, min(x0 + bw, zx1) - max(x0, zx0)) * max(0.0, min(y + alt / 2, zy1) - max(y - alt / 2, zy0))
                   for zx0, zx1, zy0, zy1 in zonas)
    x0 = min((margem, W - margem - bw), key=cobre)       # min() fica com a esquerda no empate
    ocupado.append((y - alt / 2, y + alt / 2, t0, t1))
    return _pilula(t0, t1, texto, W, H, x0, y, tam, False)


def _selos(selos: list, serie: str, tit_ate: float, W: int, H: int, fim: float, ocupado: list,
           inicios_outros: list) -> list:
    """Selo da série (centro do topo, 3 s logo depois que o gancho sai) e selos de horário (canto de cima à esquerda,
    x=60, y=270, 2 s). Nunca junto com o gancho, um selo por vez, nunca acima de y=230 (abas do app) e nunca
    começando no mesmo segundo que outro elemento novo (pop-up, comentário, meme)."""
    vertical = H > W
    y = SELO_Y if vertical else 70
    tam = SELO_TAM if vertical else 34
    alt = 1.5 * tam
    ev, usados = [], []        # usados: (t0, t1) dos selos já postos

    def livre(t0, dur):
        return (t0 >= tit_ate - 1e-6 and t0 + dur <= fim
                and all(t0 + dur + 0.3 <= a or t0 >= b + 0.3 for a, b in usados)
                and all(abs(t0 - o) >= 1.0 for o in inicios_outros))

    def achar(t0, dur):
        t = max(t0, tit_ate)
        for _ in range(40):                       # empurra para a frente (até ~8 s) até achar lugar
            if livre(t, dur):
                return t
            t += 0.2
        return None

    serie = texto_tela(serie)[:40].strip()
    if serie:
        t = achar(tit_ate + 0.05 if tit_ate > 0 else 0.6, SELO_SERIE_DUR)
        if t is not None:
            tam_s = SELO_TAM if vertical else 34     # mesmo tamanho, fonte e alinhamento do selo de horário
            x_s = SELO_X if vertical else 40
            tam_s = _tam_que_cabe(serie, tam_s, W - 2 * x_s)     # 1.7.4: selo longo encolhe (como a prévia)
            ev += _pilula(t, t + SELO_SERIE_DUR, serie, W, H, x_s, y, tam_s, False)
            usados.append((t, t + SELO_SERIE_DUR))
            ocupado.append((y - 1.5 * tam_s / 2, y + 1.5 * tam_s / 2, t, t + SELO_SERIE_DUR))
    for tm, texto in sorted(selos, key=lambda x: x[0]):
        texto = texto_tela(texto)[:32].strip()
        if not texto or not _num_ok(tm):
            continue
        t = achar(float(tm), SELO_DUR)
        if t is None:
            continue
        x_h = SELO_X if vertical else 40
        tam_h = _tam_que_cabe(texto, tam, W - 2 * x_h)
        ev += _pilula(t, t + SELO_DUR, texto, W, H, x_h, y, tam_h, False)
        usados.append((t, t + SELO_DUR))
        ocupado.append((y - 1.5 * tam_h / 2, y + 1.5 * tam_h / 2, t, t + SELO_DUR))
    return ev


def _legenda_palavras(blocos: list, estilo: str, W: int, y_leg: int, tam: int, contorno: int, destaque: str,
                      branco: str, destaque_hex: str, fim_legendas: float, ys: list | None = None,
                      cor_dinheiro: str | None = None) -> list:
    """Legenda palavra a palavra (vertical). Estilos:
    padrao  - a palavra falada muda de cor (a linha não "dança")
    caixa   - caixa arredondada colorida atrás da palavra falada (estilo Submagic)
    karaoke - a cor "enche" a palavra da esquerda para a direita no tempo da fala
    pulo    - a palavra falada muda de cor e cresce 110% -> 100% (estilo CapCut)
    enfase  - tudo branco; só a palavra mais forte do bloco fica colorida
    Cor por quem fala: CADA palavra dita por outra voz (passageira) fica rosa, com contorno escuro garantido;
    o destaque dela (palavra falada / palavra forte) é um rosa claro e saturado, nunca o amarelo do motorista."""
    ev = []
    f = _fonte_pil(tam)
    esp = 1   # Spacing do estilo Leg
    larg_esp = _largura(f, " ", esp)
    texto_caixa = "111111" if _claro(destaque_hex) else "FFFFFF"
    bord_rosa = f"\\3c&H000000&\\bord{max(contorno, 6)}"     # rosa sem contorno some no escuro do carro

    verde = _cor_tag(cor_dinheiro or COR_VERDE)

    def grana(x_):         # o projeto escolheu a cor do dinheiro: vale em todos os estilos
        return bool(cor_dinheiro and x_.get("dinheiro") and not x_.get("outra"))

    def cor(x_):           # cor normal da palavra (sem destaque)
        if grana(x_):
            return f"\\c&H{verde}&\\bord{contorno}"
        return f"\\c&H{COR_OUTRA_VOZ}&{bord_rosa}" if x_.get("outra") else f"\\c&H{branco}&\\bord{contorno}"

    def cor_dest(x_):      # cor da palavra em destaque
        if grana(x_):
            return f"\\c&H{verde}&\\bord{contorno}"
        return (f"\\c&H{COR_OUTRA_DESTAQUE}&{bord_rosa}" if x_.get("outra")
                else f"\\c&H{destaque}&\\bord{contorno}")

    for bi, bl in enumerate(blocos):
        y = ys[bi] if ys and bi < len(ys) else y_leg
        prox = blocos[bi + 1][0]["t"] if bi + 1 < len(blocos) else fim_legendas
        fim_bloco = prox if prox - bl[-1]["fim"] < 0.6 else min(bl[-1]["fim"] + 0.35, prox)
        if estilo == "karaoke":
            partes, t0 = [], bl[0]["t"]
            for k, wd in enumerate(bl):
                fim_w = bl[k + 1]["t"] if k + 1 < len(bl) else wd["fim"]
                gap = int(round((wd["t"] - t0) * 100))
                if gap > 0:
                    partes.append(f"{{\\k{gap}}}")
                # \2c = antes de encher (cor normal), \1c = depois (destaque), por palavra
                if wd.get("outra"):
                    tags = f"\\2c&H{COR_OUTRA_VOZ}&\\1c&H{COR_OUTRA_DESTAQUE}&{bord_rosa}"
                else:
                    tags = f"\\2c&H{verde if grana(wd) else branco}&\\1c&H{verde if grana(wd) else destaque}&\\bord{contorno}"
                partes.append(f"{{{tags}\\kf{max(int(round((fim_w - wd['t']) * 100)), 1)}}}{wd['w']} ")
                t0 = max(fim_w, wd["t"])
            if fim_bloco > bl[0]["t"]:
                ev.append(f"Dialogue: 1,{_ts(bl[0]['t'])},{_ts(fim_bloco)},Kar,,0,0,0,,{{\\an5\\pos({W // 2},{y})"
                          f"\\fscx90\\fscy90\\t(0,90,\\fscx100\\fscy100)}}{''.join(partes).strip()}")
            continue
        larguras = [_largura(f, x["w"], esp) for x in bl]
        total = sum(larguras) + larg_esp * (len(bl) - 1)
        x = W / 2 - total / 2
        centros = []
        for lw in larguras:
            centros.append(x + lw / 2)
            x += lw + larg_esp
        # Ênfase: a palavra mais forte do bloco (número > palavra forte > exclamação); empate: a primeira
        niveis = [int(x_.get("enfase") or 0) for x_ in bl]
        forte = max(range(len(bl)), key=lambda j: (niveis[j], -j)) if any(niveis) else None
        for k, wd in enumerate(bl):
            fim_w = bl[k + 1]["t"] if k + 1 < len(bl) else fim_bloco
            if fim_w <= wd["t"]:
                continue
            ini, fim = _ts(wd["t"]), _ts(fim_w)
            dur_ms = int((fim_w - wd["t"]) * 1000)
            pop = "\\fscx90\\fscy90\\t(0,90,\\fscx100\\fscy100)" if k == 0 else ""
            cab = f"{{\\an5\\pos({W // 2},{y}){pop}}}"
            if estilo == "pulo":
                # linha com a palavra ativa invisível no lugar dela + a palavra ativa por cima, crescendo
                partes = [f"{{{cor(x_)}\\alpha&HFF&}}{x_['w']}{{\\alpha&H00&}}" if j == k else f"{{{cor(x_)}}}{x_['w']}"
                          for j, x_ in enumerate(bl)]
                ev.append(f"Dialogue: 1,{ini},{fim},Leg,,0,0,0,,{cab}{' '.join(partes)}")
                ev.append(f"Dialogue: 2,{ini},{fim},Leg,,0,0,0,,{{\\an5\\pos({centros[k]:.0f},{y}){cor_dest(wd)}"
                          f"\\fscx110\\fscy110\\t(0,{max(min(120, dur_ms), 1)},\\fscx100\\fscy100)}}{wd['w']}")
            elif estilo == "caixa":
                pad_x, pad_y = tam * 0.2, tam * 0.12
                bw, bh = larguras[k] + 2 * pad_x, tam * 0.62 + 2 * pad_y
                cor_caixa = COR_OUTRA_VOZ if wd.get("outra") else destaque
                ev.append(f"Dialogue: 0,{ini},{fim},Caixa,,0,0,0,,{{\\an5\\pos({centros[k]:.0f},{y})"
                          f"\\c&H{cor_caixa}&\\bord0\\shad0\\fscx92\\fscy92\\t(0,{max(min(80, dur_ms), 1)},"
                          f"\\fscx100\\fscy100)\\p1}}{_ret_arredondado(0, 0, bw, bh, tam * 0.2)}")
                partes = [f"{{\\c&H{'FFFFFF' if wd.get('outra') else texto_caixa}&\\bord0\\shad0}}{x_['w']}"
                          f"{{\\shad5}}" if j == k else f"{{{cor(x_)}}}{x_['w']}" for j, x_ in enumerate(bl)]
                ev.append(f"Dialogue: 1,{ini},{fim},Leg,,0,0,0,,{cab}{' '.join(partes)}")
            elif estilo == "enfase":   # tudo branco; só a palavra forte do bloco fica colorida (e cresce ao ser dita)
                partes = []
                for j, x_ in enumerate(bl):
                    if j == forte:
                        # valor em reais: verde (guia de estilo: verde = dinheiro/resultado)
                        cd = (f"\\c&H{verde}&\\bord{contorno}"
                              if x_.get("dinheiro") and not x_.get("outra") else cor_dest(x_))
                        if j == k:     # cresce ao ser dita e volta à escala da linha (sem matar o "pulinho")
                            volta = pop or "\\fscx100\\fscy100"
                            partes.append(f"{{{cd}\\fscx112\\fscy112\\t(0,140,\\fscx100\\fscy100)}}"
                                          f"{x_['w']}{{{volta}}}")
                        else:
                            partes.append(f"{{{cd}}}{x_['w']}")
                    else:
                        partes.append(f"{{{cor(x_)}}}{x_['w']}")
                ev.append(f"Dialogue: 1,{ini},{fim},Leg,,0,0,0,,{cab}{' '.join(partes)}")
            else:   # padrao
                partes = [f"{{{cor_dest(x_)}}}{x_['w']}" if j == k else f"{{{cor(x_)}}}{x_['w']}"
                          for j, x_ in enumerate(bl)]
                ev.append(f"Dialogue: 1,{ini},{fim},Leg,,0,0,0,,{cab}{' '.join(partes)}")
    return ev


# ---------------------------------------------------------------- estilos novos da legenda (14/12)
# Pesquisa e prévias aprovadas em 14/12 (explosão, uma palavra, minimalista, revelar, marca-texto, empilhado, neon,
# editorial e conversa). Cada estilo tem fonte própria (OFL, em fontes/), mas segue as regras de sempre: bloco de
# no máximo LARG_MAX_BLOCO px (a letra encolhe se uma palavra sozinha passar), uma altura por plano desviando do
# rosto (_y_blocos), nada abaixo de Y_MAX_LEGENDA (botões e descrição do app), palavra duvidosa fora, "•••" do
# dado oculto, contorno ou sombra escura (legível em céu claro e no carro à noite) e a cor da outra voz.

# fonte, tamanho base (Fontsize do libass), máx. de palavras, máx. de letras, linhas, espaço entre letras, largura
_NOVOS = {
    "explosao": ("Bangers", 238, 2, 11, 1, 2, 740),
    "uma_palavra": ("Montserrat Black", 210, 1, 99, 1, 0, 700),
    "minimalista": ("TikTok Sans 36pt ExtraBold", 86, 5, 24, 1, 0, 800),
    "revelar": ("Poppins ExtraBold", 118, 8, 32, 2, 3, 800),
    "marca_texto": ("Poppins Black", 130, 3, 16, 1, 4, 780),
    "empilhado": ("Anton", 100, 8, 40, 3, 0, 790),
    "neon": ("TikTok Sans 36pt ExtraBold", 106, 3, 16, 1, 0, 780),
    "editorial": ("Inter", 80, 5, 22, 1, 0, 800),
    "conversa": ("Poppins SemiBold", 116, 9, 40, 2, 0, 740),
    # 1.4.1: "Só letra branca" (narração gravada à parte e quem não quer tarja): branca, contorno fino e sombra suave
    # (15/12, depois do vlog do dia 14: maior e em caixa alta, até 3 palavras, cada uma só quando é dita)
    "branca": ("Montserrat ExtraBold", 92, 3, 17, 1, 1, 920),
}
BRANCA_CONTORNO = 3.8           # contorno preto opaco: segura o branco no asfalto, na parede clara e no céu
BRANCA_SOMBRA = 4               # sombra um pouco mais forte (separa a letra do fundo claro)
BRANCA_CONTORNO_ALFA = "00"     # contorno sem transparência (antes 31%: o branco sumia no fundo claro)
BRANCA_SOMBRA_ALFA = "70"
BRANCA_Y_PCT = 71.9             # base da linha a ~72% da altura (MarginV 540 num vídeo de 1920; acima dos botões)
ESTILOS_NOVOS = tuple(_NOVOS)
_RAPIDOS = {"explosao", "uma_palavra", "marca_texto", "neon"}     # 1 a 3 palavras (máx. da Aparência)
Y_MAX_LEGENDA = 1440            # abaixo disso ficam a descrição e os botões do TikTok/Reels (vídeo de 1920)
Y_MIN_LEGENDA = 240             # acima disso, as abas do app
COR_VERDE = "#3EE58A"           # dinheiro/resultado (guia de estilo)
EMOJI_INTERVALO = 4.0           # no máximo 1 emoji de palavra-chave a cada 4 s (guia: 1 a cada 3-5 s)
EMOJI_LADO = 150                # px num vídeo de 1080 de largura

# palavras que nunca são a "palavra-chave" de uma frase (quando ela não tem número nem palavra forte, a chave é a
# última palavra que sobra: no humor, a graça costuma estar no fim — "ela jurou que eu era o EX dela")
_VAZIAS = {
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos", "e", "é", "em", "no", "na", "nos",
    "nas", "num", "numa", "que", "eu", "ele", "ela", "eles", "elas", "dele", "dela", "deles", "delas", "me", "te", "se",
    "lhe", "mim", "ti", "meu", "minha", "meus", "minhas", "seu", "sua", "seus", "suas", "pra", "pro", "pras", "pros",
    "para", "por", "pelo", "pela", "com", "sem", "mas", "ou", "então", "entao", "aí", "lá", "la", "aqui", "ali", "isso",
    "isto", "esse", "essa", "este", "esta", "aquele", "aquela", "aquilo", "foi", "era", "tá", "ta", "tava", "to", "tô",
    "vai", "vou", "ser", "ter", "tem", "já", "ja", "não", "nao", "sim", "só", "so", "também", "tambem", "mais",
    "quando", "como", "onde", "porque", "você", "voce", "cê", "ce", "vc", "nós", "gente", "coisa", "assim", "daí",
    "dai", "ao", "à", "aos", "tudo", "bem", "agora", "hoje", "ontem", "lo", "la", "le", "deu", "fui", "fez", "faz",
}

# emoji (PNG Noto em emojis/) por palavra; a 1ª regra que casar com a palavra-chave (ou a vizinha) vale
_EMOJI_REGRAS = [
    (r"r\$|reais|real|conto|contos|pila|grana|dinheiro|faturei|faturamento|fatura|faturou|lucro|lucrei|ganhei|pix|"
     r"salario|investir|investi|investimento|investimentos|guardei|poupar|mil", "dinheiro"),
    (r"carro|uber|corrida|corridas|corridona|km|quilometros|gasolina|volante|estrada|transito|dinamico", "carro"),
    (r"k{3,}|(ha){2,}h?|(rs){2,}|risada|rindo|engracado|zoeira|palhacada", "chorando_de_rir"),
    (r"absurdo|absurda|surreal|inacreditavel|bizarro|caraca|caramba|socorro|chocado|chocada|mentira", "susto"),
    (r"recorde|melhor|maior|brabo|braba|meta|incrivel|sucesso", "fogo"),
    (r"pior|prejuizo|perdi|triste|chorei|chorar", "choro"),
    (r"nunca|zero|morri|morto|acabou|falido|falida", "caveira"),
    (r"vergonha|vexame|mico|micao", "vergonha"),
    (r"raiva|odio|irritado|irritada|estressado|estressada", "raiva"),
    (r"amo|amor|apaixonado|apaixonada|linda|lindo|namorada|namorado", "coracao"),
    (r"parabens|consegui|conquista|conquistei|vitoria|venci", "palmas"),
    (r"olha|olhei|viu|vi|reparou", "olhos"),
    (r"para|pare|chega|calma", "pare"),
    (r"sera|pensei|pensando|duvida", "pensando"),
]


def _nucleo(raw) -> str:
    return _sem_acento(re.sub(r"[^\wÀ-ú$]", "", str(raw)).lower())


def _marcar_chave(pal: list) -> None:
    """Uma palavra-chave por frase (wd["chave"] = True; "R$ 340" e "11 HORAS" ficam juntos): o número/valor ou a
    palavra forte (mesma régua do estilo Ênfase); sem nenhum, a última exclamação; sem exclamação, a última palavra
    que não seja muleta nem palavra vazia. Frase = até ponto final, pausa de 0,7 s, troca de trecho ou 14 palavras."""
    frases, cur = [], []
    for wd in pal:
        wd["chave"] = False
        if cur and (len(cur) >= 14 or wd["t"] - cur[-1]["fim"] > 0.7 or wd["seg"] != cur[-1]["seg"]
                    or re.search(r"[.?!]$", cur[-1]["raw"])):
            frases.append(cur)
            cur = []
        cur.append(wd)
    if cur:
        frases.append(cur)
    for fr in frases:
        cand = [j for j, x in enumerate(fr) if not x.get("duvidosa") and x["w"] != "•••"]
        if not cand:
            continue
        niveis = {j: int(fr[j].get("enfase") or 0) for j in cand}
        if max(niveis.values()) >= 2:
            k = max(cand, key=lambda j: (niveis[j], -j))
        elif any(niveis[j] == 1 for j in cand):
            k = max(j for j in cand if niveis[j] == 1)
        else:
            conteudo = [j for j in cand if _nucleo(fr[j]["raw"]) not in _VAZIAS
                        and re.sub(r"(.)\1+", r"\1", _nucleo(fr[j]["raw"])) not in _MULETAS
                        and len(_nucleo(fr[j]["raw"])) >= 2]
            if not conteudo:
                continue
            k = conteudo[-1]
        a, b = k, k
        if niveis[k] == 3:            # "R$ 340", "143 KM", "11 HORAS": o número e a unidade juntos
            if k > 0 and fr[k - 1]["w"] == "R$":
                a = k - 1
            if k + 1 < len(fr) and re.sub(r"[^\wÀ-ú]", "", fr[k + 1]["w"]) in _UNIDADES_GANCHO:
                b = k + 1
            if fr[k]["w"] == "R$" and k + 1 < len(fr):
                b = k + 1
        for j in range(a, b + 1):
            fr[j]["chave"] = True


# 1.7.4: "5 km" de trilha e "corrida de rua" só ganham o emoji de carro no canal de motorista; "carro", "estrada" e
# "gasolina" ganham em qualquer canal
_SO_DE_CARRO_NO_MOTORISTA = re.compile(r"corrida|corridas|corridona|km|quilometros|dinamico")


def _emoji_da_chave(grupo: list, vizinhas: list, motorista: bool = True) -> str | None:
    """Nome do emoji (arquivo em emojis/) para a palavra-chave, ou None se nenhuma regra casar (melhor sem emoji
    do que um emoji sem motivo). Número sem unidade conhecida: só com R$/reais/mil por perto vira dinheiro."""
    if any(x.get("dinheiro") for x in grupo):
        return "dinheiro"
    palavras = [_nucleo(x["raw"]) for x in grupo]
    perto = [_nucleo(x["raw"]) for x in vizinhas]
    if not motorista:
        palavras = [p for p in palavras if not _SO_DE_CARRO_NO_MOTORISTA.fullmatch(p)]
        perto = [p for p in perto if not _SO_DE_CARRO_NO_MOTORISTA.fullmatch(p)]
    for rx, nome in _EMOJI_REGRAS:
        if any(re.fullmatch(rx, p) for p in palavras if p):
            return nome
    if any(re.search(r"\d", p) for p in palavras):
        for rx, nome in _EMOJI_REGRAS[:2]:
            if any(re.fullmatch(rx, p) for p in perto if p):
                return nome
        if any(p in ("100", "cem") or p.endswith("%") for p in palavras):
            return "cem"
    return None


def _txt_palavra(wd: dict, maiusc: bool) -> str:
    """Texto da palavra na tela: MAIÚSCULO (o de sempre) ou em caixa de frase ("Hoje eu fiz"), sem a pontuação do
    fim."""
    if maiusc or wd["w"] == "•••":
        return wd["w"]
    raw = wd.get("frase") or wd["raw"]
    t = re.sub(r"[.,;:]+$", "", raw) or raw
    return _esc(t)


def _caixa_de_frase(pal: list) -> None:
    """wd["frase"]: a palavra em caixa de frase. O Whisper põe maiúscula no começo de cada trecho dele ("Eu", "Mano"
    no meio da frase): só a 1ª palavra da frase (depois de . ? ! ou do começo) fica maiúscula; palavra comum do
    português vira minúscula; nome próprio ("Sorocaba", "Uber") e sigla ("PIX") ficam como vieram."""
    inicio = True
    for wd in pal:
        raw = str(wd["raw"])
        letras = re.sub(r"[^A-Za-zÀ-ú]", "", raw)
        if inicio:
            novo = raw[:1].upper() + raw[1:] if raw[:1].isalpha() else raw
        elif letras and letras[:1].isupper() and not (len(letras) >= 2 and letras.isupper()):
            minus = raw.lower()
            base = re.sub(r"[^\wÀ-ú]", "", minus)
            freq = _frequencia_pt(base)
            comum = (base in _VAZIAS or base in _MULETAS or _sem_acento(base) in _MULETAS
                     or (freq is not None and freq >= 4.0))
            novo = minus if comum else raw
        else:
            novo = raw
        wd["frase"] = novo
        inicio = bool(re.search(r"[.?!…]$", raw.strip()))


class _Est:
    """O que os desenhos dos estilos novos precisam saber (cores, tamanho, fonte)."""

    def __init__(self, estilo, W, H, escala, branco, destaque_hex, leg=None):
        self.estilo = estilo
        fonte, tam, self.max_pal, self.max_chars, self.linhas, self.esp, larg = _NOVOS[estilo]
        self.fonte, self.arq = fonte, FONTES_ARQ[fonte]
        self.tam = max(20, int(tam * escala))
        self.W, self.H = W, H
        self.larg_max = larg * W / 1080
        self.branco = branco                                   # tag BGR (cor da legenda)
        self.dest_hex = destaque_hex
        self.dest = _cor_tag(destaque_hex)
        cor_d, proj = (leg or {}).get("cor_dinheiro"), (leg or {}).get("_projeto") or ()
        self.verde = _cor_tag(cor_d or COR_VERDE)
        self.grana = bool(cor_d)                               # o projeto escolheu a cor: vale também na palavra comum
        self.maiusc = estilo not in ("minimalista", "editorial", "conversa")
        if proj and isinstance(leg.get("caixa_alta"), bool):
            self.maiusc = leg["caixa_alta"]
        # editorial já tem caixa, conversa é balão e o empilhado é alinhado à esquerda, com 3 tamanhos
        self.fundo = bool(proj and leg.get("fundo") is True) and estilo not in ("editorial", "conversa", "empilhado")
        self.por_vez = int(leg.get("max_palavras", 3)) if "max_palavras" in proj else 0      # 0 = o do estilo
        if self.por_vez > self.max_pal and self.linhas == 1:
            if self.por_vez > 3 and self.max_pal <= 3:         # mais palavras numa linha só: letra um pouco menor
                self.tam = max(20, int(self.tam * _menor_por_palavras(self.por_vez)))
            self.max_pal, self.max_chars = self.por_vez, max(self.max_chars, 7 * self.por_vez)
        elif self.por_vez:
            self.max_pal = min(self.max_pal, self.por_vez)

    def base(self, wd):
        if self.grana and wd.get("dinheiro") and not wd.get("outra"):
            return self.verde
        return COR_OUTRA_VOZ if wd.get("outra") else self.branco

    def destaque(self, wd):
        return COR_OUTRA_DESTAQUE if wd.get("outra") else self.dest

    def valor(self, wd):
        """Cor da palavra em destaque: verde se for valor em reais (guia: verde = dinheiro), senão a de destaque."""
        return COR_OUTRA_DESTAQUE if wd.get("outra") else self.verde if wd.get("dinheiro") else self.dest

    def texto(self, wd):
        return _txt_palavra(wd, self.maiusc)

    def fonte_pil(self, tam=None):
        return _fonte_pil(int(tam or self.tam), self.arq)

    def largura(self, palavras, tam=None):
        """Largura da linha (lista de palavras) como o libass desenha."""
        if self.estilo == "editorial":
            return _larg_editorial(palavras, tam or self.tam)
        txt = " ".join(self.texto(x) for x in palavras)
        return _largura(self.fonte_pil(tam), txt, self.esp)


def _larg_editorial(palavras, tam):
    f, fs = _fonte_pil(tam, "Inter-Bold.otf"), _fonte_pil(int(tam * 1.73), FONTES_ARQ["Instrument Serif"])
    total = 0.0
    for j, x in enumerate(palavras):
        t = _txt_palavra(x, False)
        total += _largura(fs if x.get("chave") else f, t)
        if j:
            total += _largura(f, " ")
    return total


def _quebra_2(est: _Est, bl: list, tam: int) -> list:
    """Uma linha se couber; senão, 2 linhas de largura parecida (a 2ª nunca com uma palavra só, se der)."""
    if est.largura(bl, tam) <= est.larg_max or len(bl) < 2:
        return [bl]
    melhor = None
    for c in range(1, len(bl)):
        d = max(est.largura(bl[:c], tam), est.largura(bl[c:], tam))
        if melhor is None or d < melhor[0]:
            melhor = (d, c)
    return [bl[:melhor[1]], bl[melhor[1]:]]


def _blocos_novos(pal: list, est: _Est, max_pal_ap: int) -> list:
    """Blocos do estilo: o mesmo corte por pausa/pontuação/trecho de sempre, com o tamanho do estilo, sem palavras
    duvidosas e sem passar da largura máxima (em 2 linhas, no "revelar")."""
    max_pal = min(est.max_pal, max(1, max_pal_ap)) if est.estilo in _RAPIDOS else est.max_pal
    if est.estilo == "uma_palavra" and est.por_vez < 2:       # uma palavra por vez, mas "R$" fica junto do número
        bls = []
        for wd in pal:
            if bls and bls[-1][-1]["w"] == "R$" and len(bls[-1]) == 1 and re.match(r"\d", wd["w"]):
                bls[-1].append(wd)
            else:
                bls.append([wd])
    else:
        bls = _blocos(pal, max_pal=max_pal, max_chars=est.max_chars)
    bls = _sem_duvidosas(bls)
    out = []
    for bl in bls:
        cur = []
        for wd in bl:
            teste = cur + [wd]
            if est.linhas == 2 and est.estilo != "conversa":
                cabe = all(est.largura(l) <= est.larg_max for l in _quebra_2(est, teste, est.tam)) and \
                    len(_quebra_2(est, teste, est.tam)) <= 2
            elif est.estilo == "empilhado":
                cabe = True               # cada linha encolhe sozinha (o empilhado tem 3 linhas de tamanhos diferentes)
            else:
                cabe = est.largura(teste) <= est.larg_max
            if cur and not cabe:
                out.append(cur)
                cur = []
            cur.append(wd)
        if cur:
            out.append(cur)
    return out


def _tam_bloco(est: _Est, bl: list) -> int:
    """Encolhe a letra do bloco que, mesmo sozinho, passa da largura máxima (palavra única comprida)."""
    if est.estilo in ("empilhado", "conversa"):
        return est.tam
    tam = est.tam
    for _ in range(40):
        linhas = _quebra_2(est, bl, tam) if est.linhas == 2 else [bl]
        larg = max(est.largura(l, tam) for l in linhas)
        if larg <= est.larg_max or tam <= 20:
            return tam
        tam = max(20, min(tam - 1, int(tam * est.larg_max / larg)))
    return tam


def _intervalos(bl: list, fim_bloco: float) -> list:
    """[(k, ini, fim)]: k = palavra falada naquele trecho do bloco."""
    out = []
    for k, wd in enumerate(bl):
        f = bl[k + 1]["t"] if k + 1 < len(bl) else fim_bloco
        if f > wd["t"]:
            out.append((k, wd["t"], f))
    return out


def _centros(est: _Est, palavras: list, tam: int, cx: float) -> list:
    """[(x0, x1)] de cada palavra numa linha centrada em cx."""
    f = est.fonte_pil(tam)
    e = _largura(f, " ", est.esp)
    ls = [_largura(f, est.texto(x), est.esp) for x in palavras]
    x = cx - (sum(ls) + e * (len(ls) - 1)) / 2
    out = []
    for lw in ls:
        out.append((x, x + lw))
        x += lw + e
    return out


def _ev(camada, a, b, txt) -> str:
    return f"Dialogue: {camada},{_ts(a)},{_ts(b)},Nova,,0,0,0,,{txt}"


def _faixa_chave(bl: list):
    """(primeira, última) posição da palavra-chave no bloco, ou None."""
    idx = [j for j, x in enumerate(bl) if x.get("chave")]
    return (idx[0], idx[-1]) if idx else None


def _r_explosao(est, bl, y, tam, fim_b, bi):
    cx = est.W // 2
    giros = [-4, 3, -2, 4, -3, 2]
    ev = []
    for k, a, b in _intervalos(bl, fim_b):
        pop = ("\\fscx40\\fscy40\\t(0,90,\\fscx118\\fscy118)\\t(90,170,\\fscx94\\fscy94)"
               "\\t(170,230,\\fscx100\\fscy100)") if k == 0 else ""
        partes = []
        for j, x in enumerate(bl):
            c = est.valor(x) if (j == k or x.get("chave") or int(x.get("enfase") or 0) >= 3) else est.base(x)
            partes.append(f"{{\\c&H{c}&}}{est.texto(x)}")
        ev.append(_ev(1, a, b, f"{{\\an5\\pos({cx},{y})\\fn{est.fonte}\\fs{tam}\\fsp{est.esp}\\bord10\\3c&H000000&"
                               f"\\shad7\\4c&H000000&\\4a&H00&\\frz{giros[bi % len(giros)]}{pop}}}" + " ".join(partes)))
    return ev


def _r_uma_palavra(est, bl, y, tam, fim_b, bi):
    cx = est.W // 2
    forte = max(int(x.get("enfase") or 0) for x in bl)
    chave = any(x.get("chave") for x in bl)
    outra = any(x.get("outra") for x in bl)
    if outra:
        c = COR_OUTRA_DESTAQUE if (forte >= 2 or chave) else COR_OUTRA_VOZ
    else:
        c = est.verde if any(x.get("dinheiro") for x in bl) else est.dest if (forte >= 2 or chave) else est.branco
    fs = int(tam * (1.12 if forte >= 3 and est.largura(bl, int(tam * 1.12)) <= est.larg_max else 1.0))
    txt = " ".join(est.texto(x) for x in bl)
    if fim_b <= bl[0]["t"]:
        return []
    return [_ev(1, bl[0]["t"], fim_b, f"{{\\an5\\pos({cx},{y})\\fn{est.fonte}\\fs{fs}\\c&H{c}&\\bord9\\3c&H000000&"
                                       f"\\shad0\\fscx125\\fscy125\\t(0,90,\\fscx100\\fscy100)}}{txt}")]


def _r_minimalista(est, bl, y, tam, fim_b, bi):
    cx = est.W // 2
    ev = []
    for k, a, b in _intervalos(bl, fim_b):
        def linha(sombra):
            partes = []
            for j, x in enumerate(bl):
                c = "" if sombra else f"\\c&H{est.base(x)}&"
                if j < k:
                    partes.append(f"{{{c}\\1a&H{'40' if sombra else '00'}&}}{est.texto(x)}")
                elif j == k:
                    a0, a1 = ("D0", "40") if sombra else ("90", "00")
                    partes.append(f"{{{c}\\1a&H{a0}&\\t(0,120,\\1a&H{a1}&)}}{est.texto(x)}")
                else:
                    partes.append(f"{{{c}\\1a&H{'C0' if sombra else '70'}&}}{est.texto(x)}")
            return " ".join(partes)
        ent = "\\fad(80,0)" if k == 0 else ""
        # sombra suave (escura e larga): segura o branco sem contorno no céu claro
        ev.append(_ev(0, a, b, f"{{\\an5\\pos({cx},{y + 5})\\fn{est.fonte}\\fs{tam}\\c&H000000&\\3c&H000000&"
                               f"\\bord5\\3a&H40&\\shad0\\blur9{ent}}}" + linha(True)))
        ev.append(_ev(1, a, b, f"{{\\an5\\pos({cx},{y})\\fn{est.fonte}\\fs{tam}\\bord0\\shad0{ent}}}" + linha(False)))
    return ev


def _r_branca(est, bl, y, tam, fim_b, bi):
    """Só letra branca, grande, sem caixa nem tarja; contorno fino e sombra suave. Cada palavra aparece só quando é
    dita: as próximas já ocupam o lugar, invisíveis (a linha não anda)."""
    ev = []
    cab = (f"{{\\an5\\pos({est.W // 2},{y})\\fn{est.fonte}\\fs{tam}\\c&HFFFFFF&\\3c&H000000&\\3a&H{BRANCA_CONTORNO_ALFA}&"
           f"\\4c&H000000&\\4a&H{BRANCA_SOMBRA_ALFA}&\\bord{BRANCA_CONTORNO}\\shad{BRANCA_SOMBRA}\\fsp1}}")
    # cada palavra com a cor dela: branca; valor em reais em verde (guia: verde = dinheiro); outra voz, a do app
    textos = [f"{{\\c&H{est.valor(x) if x.get('dinheiro') else est.base(x)}&}}" + re.sub(r"[,.;:]+$", "", est.texto(x))
              for x in bl]
    for k, a, b in _intervalos(bl, fim_b):
        futuras = " ".join(textos[k + 1:])
        ev.append(_ev(0, a, b, cab + " ".join(textos[:k + 1]) + (" {\\alpha&HFF&}" + futuras if futuras else "")))
    return ev


def _r_revelar(est, bl, y, tam, fim_b, bi):
    """Palavras surgem quando ditas. O bloco é ancorado pela LINHA DE CIMA (a 1ª linha fica sempre no mesmo lugar;
    a 2ª, quando existe, entra embaixo, nunca empurra a de cima para o queixo) e cada linha mostra só o que já foi
    dito, centrado (nada de palavra sozinha deslocada pelo espaço das que ainda não vieram)."""
    cx = est.W // 2
    linhas = _quebra_2(est, bl, tam)
    n1 = len(linhas[0])
    topo = y - est.tam                     # o bloco reserva 2 linhas (y é o centro delas)
    ev = []
    for k, a, b in _intervalos(bl, fim_b):
        partes = ["", ""]
        for j, x in enumerate(bl[:k + 1]):
            if j < k:
                c = est.verde if x.get("dinheiro") and not x.get("outra") else est.base(x)   # o valor fica verde
                s_ = f"{{\\alpha&H00&\\blur0\\c&H{c}&}}{est.texto(x)}"
            else:            # entra: transparente -> opaca, desfocada -> nítida, na cor de destaque
                s_ = f"{{\\alpha&HFF&\\blur6\\c&H{est.valor(x)}&\\t(0,130,\\alpha&H00&\\blur0)}}{est.texto(x)}"
            li = 0 if j < n1 or len(linhas) == 1 else 1
            partes[li] = f"{partes[li]} {s_}" if partes[li] else s_
        txt = partes[0] + (f"\\N{partes[1]}" if partes[1] else "")
        ev.append(_ev(1, a, b, f"{{\\an8\\pos({cx},{topo:.0f})\\fn{est.fonte}\\fs{tam}\\fsp{est.esp}\\bord6"
                               f"\\3c&H000000&\\shad3\\4c&H000000&\\4a&H60&\\q2}}{txt}"))
    return ev


def _r_marca_texto(est, bl, y, tam, fim_b, bi):
    cx = est.W // 2
    faixa = _faixa_chave(bl)
    pos = _centros(est, bl, tam, cx)
    dinheiro = bool(faixa) and any(x.get("dinheiro") for x in bl[faixa[0]:faixa[1] + 1])
    texto_faixa = "111111" if (dinheiro or _claro(est.dest_hex)) else "FFFFFF"
    ev = []
    for k, a, b in _intervalos(bl, fim_b):
        partes = []
        for j, x in enumerate(bl):
            if faixa and faixa[0] <= j <= faixa[1] and k >= faixa[0]:
                ct = "111111" if x.get("outra") else texto_faixa
                partes.append(f"{{\\c&H{ct}&\\bord0\\shad0}}{est.texto(x)}{{\\bord6\\shad3}}")
            else:
                partes.append(f"{{\\c&H{est.base(x)}&}}{est.texto(x)}")
        ent = "\\fscx92\\fscy92\\t(0,90,\\fscx100\\fscy100)" if k == 0 else ""
        ev.append(_ev(2, a, b, f"{{\\an5\\pos({cx},{y})\\fn{est.fonte}\\fs{tam}\\fsp{est.esp}\\bord6\\3c&H000000&"
                               f"\\shad3\\4c&H000000&\\4a&H60&{ent}}}" + " ".join(partes)))
    if faixa and fim_b > bl[faixa[0]]["t"]:
        x0, x1 = pos[faixa[0]][0], pos[faixa[1]][1]
        pad = tam * 0.14
        bx0, bx1 = x0 - pad, x1 + pad
        by0, by1 = y - tam * 0.40, y + tam * 0.42
        cor_f = COR_OUTRA_VOZ if bl[faixa[0]].get("outra") else est.verde if dinheiro else est.dest
        desenho = _ret_arredondado(0, 0, bx1 - bx0, by1 - by0, tam * 0.08)
        # a faixa "pinta" da esquerda para a direita em 200 ms quando a palavra-chave é dita
        ev.append(_ev(1, bl[faixa[0]]["t"], fim_b,
                      f"{{\\an7\\pos({bx0:.0f},{by0:.0f})\\org({(bx0 + bx1) / 2:.0f},{y})\\frz-2\\c&H{cor_f}&"
                      f"\\bord0\\shad0\\clip({bx0 - 10:.0f},{by0 - 20:.0f},{bx0 - 9:.0f},{by1 + 20:.0f})"
                      f"\\t(0,200,\\clip({bx0 - 10:.0f},{by0 - 20:.0f},{bx1 + 10:.0f},{by1 + 20:.0f}))\\p1}}{desenho}"))
    return ev


_EMP_X = 100                    # o empilhado é alinhado à esquerda (x=100 a 890: fora dos botões à direita)
_EMP_GRANDE = 2.3               # a palavra-chave tem 2,3x o tamanho das linhas pequenas
_EMP_ALT = 0.9                  # altura de cada linha em Fontsize (Anton)


def _partes_empilhado(bl):
    faixa = _faixa_chave(bl)
    if not faixa:                 # o bloco não tem a chave da frase: a palavra mais forte dele (ou a última)
        niveis = [int(x.get("enfase") or 0) for x in bl]
        k = max(range(len(bl)), key=lambda j: (niveis[j], j if not any(niveis) else -j))
        faixa = (k, k)
    return [bl[:faixa[0]], bl[faixa[0]:faixa[1] + 1], bl[faixa[1] + 1:]]


def _tams_empilhado(est, grupos):
    tams = []
    for n, g in enumerate(grupos):
        t = int(est.tam * (_EMP_GRANDE if n == 1 else 1.0))
        for _ in range(40):
            larg = est.largura(g, t) if g else 0
            if larg <= est.larg_max or t <= 20:
                break
            t = max(20, min(t - 1, int(t * est.larg_max / larg)))
        tams.append(t)
    return tams


def _r_empilhado(est, bl, y, tam, fim_b, bi):
    grupos = _partes_empilhado(bl)
    tams = _tams_empilhado(est, grupos)
    alts = [t * _EMP_ALT if g else 0 for t, g in zip(tams, grupos)]
    yy = y - sum(alts) / 2
    x = _EMP_X * est.W / 1080
    ev = []
    for n, (g, t, hgt) in enumerate(zip(grupos, tams, alts)):
        if not g:
            continue
        yc = yy + hgt / 2
        yy += hgt
        grande = n == 1
        a = g[0]["t"]
        if fim_b <= a:
            continue
        partes = []
        for k, p in enumerate(g):    # as palavras da linha surgem quando ditas
            if grande:
                c = (COR_OUTRA_DESTAQUE if p.get("outra") else
                     est.verde if any(q.get("dinheiro") for q in g) else est.dest)
            else:
                c = est.base(p)
            if k == 0:
                partes.append(f"{{\\c&H{c}&}}{est.texto(p)}")
            else:
                dt = int((p["t"] - a) * 1000)
                partes.append(f"{{\\c&H{c}&\\alpha&HFF&\\t({dt},{dt + 60},\\alpha&H00&)}}{est.texto(p)}")
        anim = (f"\\pos({x:.0f},{yc:.0f})\\fscx70\\fscy70\\t(0,110,\\fscx106\\fscy106)\\t(110,190,\\fscx100\\fscy100)"
                if grande else f"\\move({x - 60:.0f},{yc:.0f},{x:.0f},{yc:.0f},0,140)\\fad(100,0)")
        ev.append(_ev(1, a, fim_b, f"{{\\an4{anim}\\fn{est.fonte}\\fs{t}\\bord{7 if grande else 5}\\3c&H000000&"
                                   f"\\shad5\\4c&H000000&\\4a&H40&}}" + " ".join(partes)))
    return ev


def _tam_empilhado_linha(est, bl) -> int:
    """Letra do empilhado compacto (1 linha, palavra-chave 1,4x maior), cabendo na largura máxima."""
    fs = int(est.tam * 1.15)
    for _ in range(40):
        g = _partes_empilhado(bl)
        larg = sum(est.largura(x, fs) for x in (g[0], g[2]) if x) + est.largura(g[1], int(fs * 1.4)) + \
            _largura(est.fonte_pil(fs), " ") * (sum(1 for x in g if x) - 1)
        if larg <= est.larg_max or fs <= 30:
            return fs
        fs = max(30, min(fs - 2, int(fs * est.larg_max / larg)))
    return fs


def _r_empilhado_linha(est, bl, y, tam, fim_b, bi):
    """Empilhado compacto (no close, quando as 3 linhas não cabem fora do rosto): a frase numa linha só, centrada, a
    palavra-chave 1,4x maior e colorida, as palavras surgindo quando ditas."""
    fs = _tam_empilhado_linha(est, bl)
    grupos = _partes_empilhado(bl)
    chave = {id(x) for x in grupos[1]}
    cor_chave = (COR_OUTRA_DESTAQUE if grupos[1] and grupos[1][0].get("outra") else
                 est.verde if any(q.get("dinheiro") for q in grupos[1]) else est.dest)
    a = bl[0]["t"]
    if fim_b <= a:
        return []
    partes = []
    for k, p in enumerate(bl):
        grande = id(p) in chave
        tam_p = int(fs * 1.4) if grande else fs
        c = cor_chave if grande else est.base(p)
        dt = int((p["t"] - a) * 1000)
        ap = "" if k == 0 else f"\\alpha&HFF&\\t({dt},{dt + 60},\\alpha&H00&)"
        partes.append(f"{{\\fs{tam_p}\\c&H{c}&{ap}}}{est.texto(p)}")
    return [_ev(1, a, fim_b, f"{{\\an5\\pos({est.W // 2},{y})\\fn{est.fonte}\\bord6\\3c&H000000&\\shad4\\4c&H000000&"
                             f"\\4a&H40&\\fscx85\\fscy85\\t(0,110,\\fscx100\\fscy100)}}" + " ".join(partes))]


def _r_neon(est, bl, y, tam, fim_b, bi):
    cx = est.W // 2
    ciano, rosa = _cor_tag("#22E3FF"), _cor_tag("#FF3EA5")
    ev = []
    for k, a, b in _intervalos(bl, fim_b):
        def linha(cor_borda, cor_fill):
            ps = []
            for j, x in enumerate(bl):
                c3 = (rosa if j == k else ciano) if cor_borda else "000000"
                c1 = f"\\c&H{COR_OUTRA_DESTAQUE if x.get('outra') else est.verde if est.grana and x.get('dinheiro') else 'FFFFFF'}&" if cor_fill else ""
                ps.append(f"{{\\3c&H{c3}&{c1}}}{est.texto(x)}")
            return " ".join(ps)
        ent = "\\fad(60,0)" if k == 0 else ""
        base = f"\\an5\\pos({cx},{y})\\fn{est.fonte}\\fs{tam}\\shad0{ent}"
        # fundo escuro difuso (o neon some no céu claro sem ele), brilho colorido e a letra branca por cima
        ev.append(_ev(0, a, b, f"{{{base}\\1a&HFF&\\bord8\\3a&H70&\\blur14}}" + linha(False, False)))
        ev.append(_ev(1, a, b, f"{{{base}\\1a&HFF&\\bord9\\blur11}}" + linha(True, False)))
        ev.append(_ev(2, a, b, f"{{{base}\\bord2.5\\blur1.2}}" + linha(True, True)))
    return ev


def _r_editorial(est, bl, y, tam, fim_b, bi):
    cx = est.W // 2
    fn_s, fs_s = "Instrument Serif", int(tam * 1.73)
    creme = _cor_tag("#FFE7A3")
    a = bl[0]["t"]
    if fim_b <= a:
        return []

    def linha(sombra):
        ps = []
        for x in bl:
            if x.get("chave"):
                c = "000000" if sombra else (COR_OUTRA_DESTAQUE if x.get("outra") else
                                             est.verde if x.get("dinheiro") else creme)
                dt = int((x["t"] - a) * 1000)
                ps.append(f"{{\\fn{fn_s}\\i1\\fs{fs_s}\\c&H{c}&\\alpha&HFF&\\t({dt},{dt + 160},"
                          f"\\alpha&H{'40' if sombra else '00'}&)}}{est.texto(x)}{{\\fn{est.fonte}\\i0\\fs{tam}}}")
            else:
                c = "000000" if sombra else est.base(x)
                ps.append(f"{{\\c&H{c}&\\alpha&H{'40' if sombra else '00'}&}}{est.texto(x)}")
        return " ".join(ps)
    # caixa escura translúcida (cantos 0,36x) atrás da frase + sombra larga + contorno fino: o branco fino do Inter
    # não some na jaqueta bege nem no céu claro
    lb = est.largura(bl, tam) + tam * 0.9
    hb = tam * (1.73 if any(x.get("chave") for x in bl) else 1.2) + tam * 0.3
    caixa = _ev(0, a, fim_b, f"{{\\an5\\pos({cx},{y + tam * 0.06:.0f})\\c&H000000&\\alpha&H78&\\bord0\\shad0"
                             f"\\blur6\\fad(150,0)\\p1}}{_ret_arredondado(0, 0, lb, hb, tam * 0.36)}")
    return [caixa, _ev(0, a, fim_b, f"{{\\an5\\pos({cx},{y + 5})\\fn{est.fonte}\\fs{tam}\\bord7\\3c&H000000&\\3a&H30&"
                             f"\\shad0\\blur12\\fad(150,0)}}" + linha(True)),
            _ev(1, a, fim_b, f"{{\\an5\\pos({cx},{y})\\fn{est.fonte}\\fs{tam}\\bord2\\3c&H000000&\\shad0"
                             f"\\fad(150,0)}}" + linha(False))]


_DESENHOS = {"explosao": _r_explosao, "uma_palavra": _r_uma_palavra, "minimalista": _r_minimalista,
             "revelar": _r_revelar, "marca_texto": _r_marca_texto, "empilhado": _r_empilhado, "neon": _r_neon,
             "editorial": _r_editorial, "branca": _r_branca}


def _meia_altura(est: _Est) -> float:
    """Metade da altura do bloco do estilo (letra + contorno/sombra), para desviar do rosto e da área dos botões."""
    if est.estilo == "empilhado":
        return est.tam * _EMP_ALT * (2 + _EMP_GRANDE) / 2 + 8
    if est.estilo == "conversa":         # balão de 2 linhas (o rabinho passa 20 px embaixo)
        return (est.tam * 2 + 44) / 2 + 12
    if est.estilo == "revelar":
        return est.tam * est.linhas / 2 + 8
    if est.estilo == "editorial":
        return est.tam * 1.73 * 0.55 + 8
    # pela altura real da letra (o Fontsize do libass inclui o espaço de acento e descendente da fonte: em Bangers e
    # Montserrat a letra é bem menor que o Fontsize): metade do "em" x 0,9 (maiúsculas) + contorno/sombra
    em = est.tam / _razao_win(est.arq)
    if est.estilo == "uma_palavra":
        return em * 1.12 * 0.45 + 20
    return em * 0.45 + 20


def _ancora_chave(est: _Est, bl: list, y: float, tam: int):
    """(x, y_topo) da palavra-chave do bloco, para o emoji ficar logo acima dela. None se o estilo não tem lugar."""
    faixa = _faixa_chave(bl)
    if not faixa:
        return None
    W = est.W
    if est.estilo == "empilhado":     # ao lado da palavra gigante, se couber antes dos botões (x <= 900)
        grupos = _partes_empilhado(bl)
        tams = _tams_empilhado(est, grupos)
        alts = [t * _EMP_ALT if g else 0 for t, g in zip(tams, grupos)]
        yc = y - sum(alts) / 2 + alts[0] + alts[1] / 2
        xf = _EMP_X * W / 1080 + est.largura(grupos[1], tams[1]) + 30 + EMOJI_LADO / 2
        return (xf, yc + EMOJI_LADO / 2 + 10) if xf + EMOJI_LADO / 2 <= 890 * W / 1080 else None
    if est.estilo == "revelar":
        linhas = _quebra_2(est, bl, tam)
        n1 = len(linhas[0])
        li = 0 if faixa[0] < n1 else 1
        palavras = linhas[li]
        ini = faixa[0] - (n1 if li else 0)
        fim = min(faixa[1] - (n1 if li else 0), len(palavras) - 1)
        pos = _centros(est, palavras, tam, W / 2)
        topo = y - est.tam                         # acima do bloco todo (ancorado pela linha de cima)
        return ((pos[ini][0] + pos[fim][1]) / 2, topo + tam * 0.12)
    if est.estilo == "editorial":
        return (W / 2, y - tam * 1.73 * 0.42)
    pos = _centros(est, bl, tam, W / 2)
    return ((pos[faixa[0]][0] + pos[faixa[1]][1]) / 2, y - tam * 0.42)


def _balao(est: _Est, texto: str, lado: str, x_borda: float, y_base: float):
    """Desenho e texto de um balão de conversa. lado: "dir" (Danilo, branco) ou "esq" (outra voz, rosa).
    y_base = borda de baixo do balão (o rabinho passa 20 px dela). Devolve (desenho, linhas, bw, bh, x0, px, py)."""
    linhas, atual = [], ""
    f = est.fonte_pil()
    for p in texto.split():
        t = f"{atual} {p}".strip()
        if atual and _largura(f, t) > est.larg_max:
            linhas.append(atual)
            atual = p
        else:
            atual = t
    if atual:
        linhas.append(atual)
    linhas = linhas[:3]
    lw = max(_largura(f, l) for l in linhas)
    px, py = 40, 22
    bw, bh = lw + 2 * px, est.tam * len(linhas) + 2 * py
    x0 = x_borda - bw if lado == "dir" else x_borda
    d = _ret_arredondado(0, 0, bw, bh, 44)
    if lado == "dir":
        d += f" m {bw - 70:.0f} {bh - 1:.0f} l {bw + 6:.0f} {bh + 20:.0f} l {bw - 26:.0f} {bh - 1:.0f}"
    else:
        d += f" m 70 {bh - 1:.0f} l -6 {bh + 20:.0f} l 26 {bh - 1:.0f}"
    return d, linhas, bw, bh, x0, px, py


def _frases_conversa(pal: list, est: _Est) -> list:
    """Uma frase por balão: corta no ponto final, na pausa de 0,6 s, na troca de quem fala e no tamanho do balão."""
    out, cur = [], []
    for wd in pal:
        if cur:
            prev = cur[-1]
            tam = sum(len(x["raw"]) + 1 for x in cur) + len(wd["raw"])
            if (len(cur) >= est.max_pal or tam > est.max_chars or wd["t"] - prev["fim"] > 0.6
                    or bool(wd.get("outra")) != bool(prev.get("outra")) or wd["seg"] != prev["seg"]
                    or re.search(r"[.?!]$", prev["raw"])):
                out.append(cur)
                cur = []
        cur.append(wd)
    if cur:
        out.append(cur)
    return _sem_duvidosas(out)


def _conversa(pal, est, ys_fn, rostos_tempo, fim_legendas, ocupado):
    """Balões de chat, um por frase: o Danilo à direita (branco), a outra voz à esquerda (rosa). O balão novo entra
    embaixo (na altura da legenda) e o anterior sobe; no máximo 2 na tela, e o de cima só fica se não cobrir o rosto."""
    W, H = est.W, est.H
    frases = _frases_conversa(pal, est)
    if not frases:
        return [], []
    ys = ys_fn(frases)
    ev, faixas = [], []
    info = []
    for i, fr in enumerate(frases):
        prox = frases[i + 1][0]["t"] if i + 1 < len(frases) else fim_legendas
        fim = prox if prox - fr[-1]["fim"] < 0.6 else min(fr[-1]["fim"] + 0.6, prox)
        texto = " ".join(_txt_palavra(x, False) for x in fr)
        lado = "esq" if fr[0].get("outra") else "dir"
        x_borda = (890 if lado == "dir" else 70) * W / 1080
        d, linhas, bw, bh, x0, px, py = _balao(est, texto, lado, x_borda, 0)
        yc = ys[i] if i < len(ys) else ys[-1]
        y_base = min(yc + bh / 2, Y_MAX_LEGENDA * H / 1920 - 24)
        info.append(dict(ini=fr[0]["t"], fim=fim, d=d, linhas=linhas, bw=bw, bh=bh, x0=x0, px=px, py=py,
                         lado=lado, y_base=y_base))
    zonas_t = [(t, zonas_rosto(lst, W, H)) for t, lst in rostos_tempo or []]

    def cobre_rosto(x0, x1, y0, y1, t0, t1):
        return any(t0 - 0.1 <= t <= t1 + 0.1 and x0 < zx1 and zx0 < x1 and y0 < zy1 and zy0 < y1
                   for t, zs in zonas_t for zx0, zx1, zy0, zy1 in zs)

    def desenhar(b, t0, t1, y_base, y_de=None, entra=False):
        if t1 <= t0:
            return
        y0 = y_base - b["bh"]
        org = f"\\org({b['x0'] + (b['bw'] if b['lado'] == 'dir' else 0):.0f},{y_base:.0f})"
        pop = "\\fscx70\\fscy70\\t(0,110,\\fscx104\\fscy104)\\t(110,180,\\fscx100\\fscy100)" if entra else ""
        fundo = "FFFFFF" if b["lado"] == "dir" else _cor_tag("#FF5FB4")
        cor_txt = "111111" if b["lado"] == "dir" else "FFFFFF"
        if y_de is not None:          # sobe junto quando o balão novo entra (150 ms)
            dy = y_de - y_base
            p_caixa = f"\\move({b['x0']:.0f},{y0 + dy:.0f},{b['x0']:.0f},{y0:.0f},0,150)"
            p_txt = f"\\move({b['x0'] + b['px']:.0f},{y0 + dy + b['py']:.0f},{b['x0'] + b['px']:.0f},{y0 + b['py']:.0f},0,150)"
        else:
            p_caixa = f"\\pos({b['x0']:.0f},{y0:.0f})"
            p_txt = f"\\pos({b['x0'] + b['px']:.0f},{y0 + b['py']:.0f})"
        ev.append(_ev(0, t0, t1, f"{{\\an7{p_caixa}{org}\\c&H{fundo}&\\bord0\\shad6\\4c&H000000&\\4a&HA0&{pop}\\p1}}"
                                 f"{b['d']}"))
        ev.append(_ev(1, t0, t1, f"{{\\an7{p_txt}{org}\\fn{est.fonte}\\fs{est.tam}\\c&H{cor_txt}&\\bord0\\shad0\\q2"
                                 f"{pop}}}" + "\\N".join(linhas_ for linhas_ in b["linhas"])))
        faixas.append((y0, y_base + 20, t0, t1))

    for i, b in enumerate(info):
        nova = info[i + 1] if i + 1 < len(info) else None
        # sozinho (embaixo) até o próximo entrar
        t_ate = nova["ini"] if nova and nova["ini"] < b["fim"] + 1.5 else b["fim"]
        desenhar(b, b["ini"], t_ate, b["y_base"], entra=True)
        if nova and nova["ini"] < b["fim"] + 1.5:
            # sobe e fica enquanto o novo estiver na tela (até o 3º entrar): no máximo 2 balões
            y_cima = nova["y_base"] - nova["bh"] - 34
            t1 = info[i + 2]["ini"] if i + 2 < len(info) else nova["fim"]
            t1 = min(t1, nova["fim"])
            y0 = y_cima - b["bh"]
            if y0 >= Y_MIN_LEGENDA * H / 1920 and not cobre_rosto(b["x0"], b["x0"] + b["bw"], y0, y_cima,
                                                                    nova["ini"], t1):
                desenhar(b, nova["ini"], t1, y_cima, y_de=b["y_base"])
    return ev, faixas


def _legenda_nova(estilo, pal, leg, W, H, y_leg, escala, branco, destaque_hex, fim_legendas, rostos_tempo,
                  ocupado, planos, modo, ceder=None):
    """Legenda dos estilos novos. Devolve (eventos, faixas ocupadas [(y0, y1, t0, t1)], âncoras do emoji
    [(t, fim, x, y_topo, grupo, vizinhas)])."""
    est = _Est(estilo, W, H, escala, branco, destaque_hex, leg)
    _marcar_chave(pal)
    _caixa_de_frase(pal)
    meia = _meia_altura(est)
    y_max = Y_MAX_LEGENDA * H / 1920 - meia
    y_base = int(min(y_leg, y_max))

    def ys_de(blocos):
        try:
            ys = _y_blocos(blocos, rostos_tempo or [], W, H, y_base, est.tam, ocupado, planos, modo, meia=meia,
                           larg_fn=lambda bl: min(est.largura(bl), est.larg_max), y_max=y_max)
        except Exception:      # desviar do rosto é um extra: nunca derruba a legenda
            ys = None
        ys = ys or [y_base] * len(blocos)
        return [int(min(max(y, Y_MIN_LEGENDA * H / 1920 + meia), y_max)) for y in ys]

    if estilo == "conversa":
        ev, faixas = _conversa(pal, est, ys_de, rostos_tempo, fim_legendas, ocupado)
        return ev, faixas, []
    blocos = _blocos_novos(pal, est, int(leg.get("max_palavras", 3)))
    ys = ys_de(blocos)
    compactos = set()              # blocos do empilhado desenhados em 1 linha (id da 1ª palavra)
    try:                   # o rosto que passa pela legenda no meio do plano: sobe, desce ou esconde o bloco
        ext = None
        if estilo == "revelar":            # ancorado pela linha de cima: o texto ocupa só as linhas que tem
            def ext(bl):
                n = len(_quebra_2(est, bl, _tam_bloco(est, bl)))
                return est.tam + 8, (n - 1) * est.tam + 8
        ext_c = None
        if estilo == "empilhado":          # alto (3 linhas): no close, primeiro a versão compacta, em 1 linha
            def ext_c(bl):
                fs = _tam_empilhado_linha(est, bl)
                return fs * 0.8 + 8, fs * 0.8 + 8
        blocos, ys = _blocos_por_tempo(blocos, ys, rostos_tempo or [], W, H, y_base, meia,
                                       lambda bl: min(est.largura(bl), est.larg_max), y_max, ocupado, ext_fn=ext,
                                       ext_compacto=ext_c, compactos=compactos)
    except Exception:
        pass
    if ceder:
        ys = ceder(blocos, ys, lambda bl: meia, lambda bl: min(est.largura(bl), est.larg_max))
    ev, faixas, ancoras = [], [], []
    if est.fundo:
        ev += _fundos(blocos, ys, lambda bl: (1.12 if estilo == "uma_palavra" else 1.0) * max(est.largura(x, _tam_bloco(est, bl)) for x in (
            _quebra_2(est, bl, _tam_bloco(est, bl)) if est.linhas == 2 else [bl])), meia, W, fim_legendas)
    desenho = _DESENHOS[estilo]
    for bi, bl in enumerate(blocos):
        y = ys[bi]
        prox = blocos[bi + 1][0]["t"] if bi + 1 < len(blocos) else fim_legendas
        fim_b = prox if prox - bl[-1]["fim"] < 0.6 else min(bl[-1]["fim"] + 0.35, prox)
        tam = _tam_bloco(est, bl)
        if estilo == "empilhado" and id(bl[0]) in compactos:
            ev += _r_empilhado_linha(est, bl, y, tam, fim_b, bi)
        else:
            ev += desenho(est, bl, y, tam, fim_b, bi)
        faixas.append((y - meia, y + meia, bl[0]["t"], bl[-1]["fim"] + 0.4))
        faixa = _faixa_chave(bl)
        if faixa:
            try:
                anc = _ancora_chave(est, bl, y, tam)
            except Exception:
                anc = None
            if anc:
                grupo = bl[faixa[0]:faixa[1] + 1]
                viz = bl[max(0, faixa[0] - 1):faixa[0]] + bl[faixa[1] + 1:faixa[1] + 2]
                if estilo == "empilhado":       # a âncora já fica ao lado da palavra gigante
                    lados = None
                else:
                    linhas = _quebra_2(est, bl, tam) if est.linhas == 2 else [bl]
                    lb = max(est.largura(l, tam) for l in linhas)
                    lados = (W / 2 - lb / 2, W / 2 + lb / 2, y)
                ancoras.append((bl[faixa[0]]["t"], fim_b, anc[0], anc[1], grupo, viz, lados))
    return ev, faixas, ancoras


def _ancoras_classicas(pal, blocos, ys, W, y_leg, tam, fim_legendas) -> list:
    """Âncoras do emoji nos 5 estilos de sempre (Inter Black centrado, Spacing 1)."""
    _marcar_chave(pal)
    f = _fonte_pil(tam)
    e = _largura(f, " ", 1)
    out = []
    for bi, bl in enumerate(blocos):
        faixa = _faixa_chave(bl)
        if not faixa:
            continue
        y = ys[bi] if ys and bi < len(ys) else y_leg
        ls = [_largura(f, x["w"], 1) for x in bl]
        x = W / 2 - (sum(ls) + e * (len(ls) - 1)) / 2
        x0 = x + sum(ls[:faixa[0]]) + e * faixa[0]
        x1 = x + sum(ls[:faixa[1] + 1]) + e * faixa[1]
        prox = blocos[bi + 1][0]["t"] if bi + 1 < len(blocos) else fim_legendas
        fim_b = prox if prox - bl[-1]["fim"] < 0.6 else min(bl[-1]["fim"] + 0.35, prox)
        bx = W / 2 - (sum(ls) + e * (len(ls) - 1)) / 2
        out.append((bl[faixa[0]]["t"], fim_b, (x0 + x1) / 2, y - tam * 0.42, bl[faixa[0]:faixa[1] + 1],
                    bl[max(0, faixa[0] - 1):faixa[0]] + bl[faixa[1] + 1:faixa[1] + 2], (bx, W - bx, y)))
    return out


def _emojis_chave(ancoras: list, W: int, H: int, rostos_tempo: list, ocupado_outros: list, tit_ate: float,
                  fim_legendas: float, inicios_outros: list, bloqueios: list | None = None,
                  motorista: bool = True) -> list:
    """Emoji acima da palavra-chave (modificador "emoji" da legenda): no máximo 1 a cada EMOJI_INTERVALO s, nunca
    com o gancho na tela nem nos 2 s finais, nunca no mesmo segundo de outro elemento novo (pop-up, comentário,
    meme), nunca cobrindo o rosto (testa até a boca) nem fora da área segura. [{t, fim, nome, x, y, lado}] em px."""
    lado = EMOJI_LADO * W / 1080
    zonas_t = [(t, zonas_rosto(lst, W, H)) for t, lst in rostos_tempo or []]
    out, ult = [], -1e9
    for t, fim_b, x, y_topo, grupo, viz, lados in sorted(ancoras, key=lambda a: a[0]):
        nome = _emoji_da_chave(grupo, viz, motorista)
        if not nome or not (config.EMOJIS / f"{nome}.png").is_file():
            continue
        if t < max(2.5, tit_ate) or t - ult < EMOJI_INTERVALO:
            continue
        fim = min(t + 1.4, fim_b, fim_legendas - 2.0)    # sai junto com o bloco da palavra (nunca fica "órfão")
        if fim - t < 0.5:                 # bloco curto demais ou já nos 2 s finais: sem emoji
            continue
        if any(abs(t - o) < 1.0 for o in inicios_outros) or any(a0 < fim and t < a1 for a0, a1 in bloqueios or []):
            continue
        x_min, x_max = 60 * W / 1080 + lado / 2, 900 * W / 1080 - lado / 2
        # 1º ao lado da linha, na altura da legenda (direita, depois esquerda: no close o rosto ocupa o espaço de
        # cima); depois acima da palavra-chave
        cands = []
        if lados:
            bx0, bx1, yc = lados
            cands += [(bx1 + 34 + lado / 2, yc), (bx0 - 34 - lado / 2, yc)]   # folga do contorno
        cands.append((min(max(x, x_min), x_max), y_topo - 12 - lado / 2))

        def serve(cx, cy):
            x0, x1, y0, y1 = cx - lado / 2, cx + lado / 2, cy - lado / 2, cy + lado / 2
            if not (x_min - 1 <= cx <= x_max + 1) or y0 < 230 * H / 1920 or y1 > Y_MAX_LEGENDA * H / 1920:
                return False
            if any(t - 0.1 <= tz <= fim + 0.1 and x0 < zx1 and zx0 < x1 and y0 < zy1 and zy0 < y1
                   for tz, zs in zonas_t for zx0, zx1, zy0, zy1 in zs):
                return False
            return not any(ta < fim and t < tb and y0 < b and a < y1 for a, b, ta, tb in ocupado_outros)
        lugar = next((c for c in cands if serve(*c)), None)
        if lugar is None:
            continue
        out.append({"t": round(t, 3), "fim": round(fim, 3), "nome": nome, "x": int(lugar[0]), "y": int(lugar[1]),
                    "lado": int(lado)})
        ult = t
    return out


def duracao_comentario(texto: str) -> float:
    """Tempo de leitura do comentário na tela: 0,35 s + 65 ms por letra, entre 1,8 e 3 s."""
    return min(max(1.8, 0.35 + 0.065 * len(texto)), 3.0)


def _comentario(tm: float, texto: str, rostos: list, W: int, H: int, tam_leg: int, ocupado: list,
                fim_legendas: float) -> list:
    """Comentário do narrador: texto branco numa caixa escura translúcida de cantos arredondados (a mesma
    linguagem do pop-up "card"; sem emoji, que o libass não desenha). Fica entre o rosto e a legenda; se não
    couber ali com folga do rosto, vai para cima da cabeça ou outro lugar livre. Registra a caixa no ocupado."""
    texto = texto_tela(texto)
    texto = re.sub(r"[^\w\sÀ-ú.,!?…:;'\"()$%/+-]", "", texto).strip()     # tira emoji/símbolo (vira "tofu")
    if not texto or not math.isfinite(tm):
        return []
    dur = duracao_comentario(texto)
    t1 = tm + dur
    if t1 > fim_legendas:
        return []
    vertical = H > W
    fs = 64 if vertical else 46
    larg_max = W * (0.74 if vertical else 0.5)
    while True:      # palavra única comprida: diminui a letra até caber (mínimo 40), depois quebra no meio
        linhas = _quebrar_titulo(texto, fs, larg_max)[:2]     # quebra por palavra primeiro (até 2 linhas)
        f = _fonte_pil(fs, "Inter-Bold.otf")
        if not linhas or max(_largura(f, l) for l in linhas) <= larg_max or fs <= 40:
            break
        fs -= 4
    if linhas and max(_largura(f, l) for l in linhas) > larg_max:
        cortadas = []
        for l in linhas:
            while _largura(f, l) > larg_max and len(l) > 4:
                n = len(l)
                while n > 4 and _largura(f, l[:n] + "-") > larg_max:
                    n -= 1
                cortadas.append(l[:n] + "-")
                l = l[n:]
            cortadas.append(l)
        linhas = cortadas[:2]
    if not linhas:
        return []
    pad_x, pad_y = fs * 0.55, fs * 0.38
    alt_linha = fs * 1.16
    bw = max(_largura(f, l) for l in linhas) + 2 * pad_x
    bh = alt_linha * len(linhas) + 2 * pad_y
    folga = 1.2 * tam_leg                     # distância mínima do rosto (testa até a boca)
    zonas = [(x0 - folga * 0.5, x1 + folga * 0.5, y0 - folga, y1 + folga) for x0, x1, y0, y1 in zonas_rosto(rostos, W, H)]

    def conflitos(cx, cy):
        x0, x1, y0, y1 = cx - bw / 2, cx + bw / 2, cy - bh / 2, cy + bh / 2
        n = 0
        for a, b, ta, tb in ocupado:
            if ta < t1 and tm < tb and y0 < b + 16 and a - 16 < y1:
                n += 10                           # gancho, legenda, pop-up: nunca por cima
        for zx0, zx1, zy0, zy1 in zonas:
            if x0 < zx1 and zx0 < x1 and y0 < zy1 and zy0 < y1:
                n += 1
        return n

    if vertical and not rostos:   # cena sem rosto (layout cinema: painel, tela do celular, estrada): no alto,
        # longe do meio da imagem, onde está o que ele mostra (o gancho já saiu; se não, o ocupado empurra)
        ys = [0.30, 0.26, 0.34, 0.22, 0.38, 0.56]
        cand = [(W / 2, H * y) for y in ys if H * y - bh / 2 >= 230]
    elif vertical:   # entre o rosto e a legenda primeiro; depois acima da cabeça (nunca na faixa das abas, ~230 px)
        ys = [0.56, 0.52, 0.60, 0.48, 0.44, 0.40, 0.36, 0.32, 0.28, 0.24]
        cand = [(W / 2, H * y) for y in ys if H * y - bh / 2 >= 230]
    else:
        cand = [(W / 2, H * y) for y in (0.30, 0.22, 0.55)]
    cx, cy = min(cand, key=lambda c: conflitos(*c))   # min() fica com o primeiro (o preferido) no empate
    ocupado.append((cy - bh / 2, cy + bh / 2, tm, t1))
    T = f"{_ts(tm)},{_ts(t1)}"
    entra = "\\fscx80\\fscy80\\t(0,120,\\fscx104\\fscy104)\\t(120,200,\\fscx100\\fscy100)\\fad(0,200)"
    ev = [f"Dialogue: 7,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{cy + fs * 0.08:.0f})\\c&H000000&\\alpha&H90&"
          f"\\blur{fs * 0.2:.0f}\\bord0\\shad0{entra}\\p1}}{_ret_arredondado(0, 0, bw, bh, fs * 0.42)}",
          f"Dialogue: 8,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{cy:.0f})\\c&H141615&\\alpha&H38&"
          f"\\bord2\\3c&HFFFFFF&\\3a&HD0&\\shad0{entra}\\p1}}{_ret_arredondado(0, 0, bw, bh, fs * 0.42)}"]
    for n, l in enumerate(linhas):
        y = cy - alt_linha * len(linhas) / 2 + alt_linha * (n + 0.5) + fs * 0.04
        ev.append(f"Dialogue: 9,{T},Pop,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fn{FONTE_BOLD}\\b1\\fs{fs}"
                  f"\\c&HFFFFFF&\\bord0\\shad0{entra}}}{_esc(l)}")
    return ev


def zonas_rosto(rostos: list, W: int, H: int) -> list:
    """Retângulos (x0, x1, y0, y1 em pixels) que um elemento por cima não deve cobrir: da testa até a boca
    (os olhos e a expressão). rostos: [(cx, cy, meia_altura)] normalizados (meia altura em fração da altura)."""
    out = []
    for rx, ry, rh in rostos:
        fh = max(rh, 0.05) * H
        fw = fh / 1.25          # rosto ~1,25x mais alto que largo
        out.append((rx * W - fw, rx * W + fw, ry * H - 0.65 * fh, ry * H + 0.45 * fh))
    return out


DUR_POPUP = 1.4
DUR_POPUP_CARD = 1.8               # o card tem rótulo + valor: precisa de mais tempo de leitura


def dur_popup(estilo: str) -> float:
    return DUR_POPUP_CARD if estilo == "card" else DUR_POPUP
COR_POPUP = "#19C463"
COR_OUTRA_VOZ = "B45FFF"           # rosa (formato ASS BGR: FF5FB4 em RGB)
COR_OUTRA_DESTAQUE = "D2A0FF"      # destaque da outra voz: rosa claro e vivo (FFA0D2 em RGB), no lugar do amarelo


def _TAM_ROTULO_CARD(tam: int) -> int:    # noqa: N802
    """Rótulo do card ("FATUREI HOJE"): 40% do valor (antes 33%, ilegível no celular)."""
    return int(tam * 1.15 * 0.40)


ESTILOS_POPUP = ["classico", "etiqueta", "card", "neon", "adesivo", "balao", "contorno", "vidro"]


def _medidas_popup(estilo: str, texto: str, rotulo: str, tam: int) -> tuple:
    """(largura, altura) da caixa de cada estilo, para achar um lugar livre na tela."""
    if estilo == "card":
        fv, fr = _fonte_pil(int(tam * 1.15)), _fonte_pil(_TAM_ROTULO_CARD(tam), "Inter-Bold.otf")
        w = max(_largura(fv, texto), _largura(fr, rotulo, tam * 0.04) if rotulo else 0) + tam * 1.1
        return w, tam * (2.45 if rotulo else 1.75)
    if estilo == "neon":
        return _largura(_fonte_pil(int(tam * 1.55)), texto) + tam * 0.6, tam * 1.9
    if estilo == "contorno":
        return _largura(_fonte_pil(int(tam * 1.35)), texto) + tam * 0.6, tam * 1.7
    if estilo == "etiqueta":
        return _largura(_fonte_pil(int(tam * 0.95)), texto) + tam * 1.2, tam * 1.45
    if estilo == "adesivo":
        return _largura(_fonte_pil(int(tam * 1.0)), texto) + tam * 1.0, tam * 1.65
    if estilo == "balao":
        return _largura(_fonte_pil(int(tam * 0.95)), texto) + tam * 1.1, tam * 1.95
    if estilo == "vidro":
        return _largura(_fonte_pil(int(tam * 0.85)), texto) + tam * 1.3, tam * 1.35
    return _largura(_fonte_pil(tam), texto) + tam * 0.75, tam * 1.4                 # clássico


def _desenho_popup(estilo: str, texto: str, rotulo: str, cx: float, cy: float, bw: float, bh: float,
                   tam: int, t: float, t1: float, excl: str = "!", verde: str = COR_VERDE) -> list:
    """Eventos ASS do pop-up no estilo escolhido (todos entram com estouro e saem em fade)."""
    T = f"{_ts(t)},{_ts(t1)}"
    pos = f"\\an5\\pos({cx:.0f},{cy:.0f})"
    estouro = "\\fscx0\\fscy0\\t(0,140,\\fscx118\\fscy118)\\t(140,240,\\fscx100\\fscy100)\\fad(0,200)"
    caixa = lambda camada, extra, w, h, r, dx=0, dy=0: (                                      # noqa: E731
        f"Dialogue: {camada},{T},Caixa,,0,0,0,,{{\\an5\\pos({cx + dx:.0f},{cy + dy:.0f}){extra}{estouro}\\p1}}"
        f"{_ret_arredondado(0, 0, w, h, r)}")
    txt = lambda camada, extra, conteudo, dx=0, dy=0: (                                       # noqa: E731
        f"Dialogue: {camada},{T},Pop,,0,0,0,,{{\\an5\\pos({cx + dx:.0f},{cy + dy:.0f}){extra}{estouro}}}{conteudo}")
    cor = lambda h: f"&H{_cor_tag(h)}&"                                                         # noqa: E731
    if estilo == "etiqueta":
        return [caixa(5, "\\frz-3\\c&H000000&\\alpha&H70&\\blur6\\bord0\\shad0", bw, bh, bh / 2, tam * 0.08, tam * 0.1),
                caixa(6, f"\\frz-3\\c{cor('#2BE07A')}\\bord0\\shad0", bw, bh, bh / 2),
                txt(7, f"\\frz-3\\fs{int(tam * 0.95)}\\c{cor('#05301A')}\\bord0\\shad0", texto)]
    if estilo == "card":
        # sombra forte + borda verde (60%): o card escuro não some no fundo escuro do carro à noite
        ev = [caixa(4, "\\c&H000000&\\alpha&H30&\\blur16\\bord0\\shad0", bw, bh, tam * 0.36, tam * 0.05, tam * 0.14),
              caixa(6, f"\\c{cor('#141615')}\\bord2\\3c{cor(verde)}\\3a&H66&\\shad0", bw, bh, tam * 0.36)]
        if rotulo:
            ev.append(txt(7, f"\\fn{FONTE_BOLD}\\b1\\fs{_TAM_ROTULO_CARD(tam)}\\fsp{tam * 0.04:.1f}\\c{cor('#C4CAC7')}"
                             f"\\bord0\\shad0", rotulo, dy=-bh * 0.235))
        ev.append(txt(7, f"\\fs{int(tam * 1.15)}\\c{cor(verde)}\\bord0\\shad0", texto, dy=bh * 0.15 if rotulo else 0))
        return ev
    if estilo == "neon":
        f = int(tam * 1.55)
        return [txt(6, f"\\fs{f}\\c{cor('#3BFF8C')}\\bord{tam * 0.14:.0f}\\3c{cor('#3BFF8C')}\\blur{tam * 0.18:.0f}\\alpha&H70&\\shad0", texto),
                txt(7, f"\\fs{f}\\c{cor('#EFFFF4')}\\bord{tam * 0.07:.0f}\\3c{cor('#13A851')}\\shad0", texto)]
    if estilo == "adesivo":
        return [caixa(5, "\\frz-6\\c&H000000&\\bord0\\shad0", bw, bh, tam * 0.3, tam * 0.1, tam * 0.12),
                caixa(6, f"\\frz-6\\c{cor('#FFC72C')}\\bord{tam * 0.06:.0f}\\3c&H000000&\\shad0", bw, bh, tam * 0.3),
                txt(7, f"\\frz-6\\fs{int(tam * 1.0)}\\c&H000000&\\bord0\\shad0", texto + excl)]
    if estilo == "balao":       # balão de fala branco com a "pontinha" embaixo
        ponta = (f"m {bw * 0.30:.0f} {bh * 0.78:.0f} l {bw * 0.22:.0f} {bh:.0f} l {bw * 0.44:.0f} {bh * 0.78:.0f}")
        return [caixa(5, "\\c&H000000&\\alpha&H70&\\blur8\\bord0\\shad0", bw, bh * 0.8, tam * 0.4, tam * 0.06, tam * 0.1),
                f"Dialogue: 6,{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{cy:.0f})\\c&HFFFFFF&\\bord0\\shad0{estouro}\\p1}}"
                f"{_ret_arredondado(0, 0, bw, bh * 0.8, tam * 0.4)} {ponta}",
                txt(7, f"\\fs{int(tam * 0.95)}\\c&H141414&\\bord0\\shad0", texto, dy=-bh * 0.1)]
    if estilo == "contorno":    # sem caixa: letras brancas grossas com contorno preto (cara de TikTok)
        return [txt(7, f"\\fs{int(tam * 1.35)}\\c&HFFFFFF&\\bord{tam * 0.11:.0f}\\3c&H000000&\\shad{tam * 0.05:.0f}\\4c&H000000&\\frz-3", texto)]
    if estilo == "vidro":       # pílula escura translúcida, discreta
        return [caixa(6, "\\c&H101010&\\alpha&H40&\\bord2\\3c&HFFFFFF&\\3a&HC0&\\shad0", bw, bh, bh / 2),
                txt(7, f"\\fs{int(tam * 0.85)}\\c&HFFFFFF&\\bord0\\shad0", texto)]
    # clássico (o de antes): caixa verde girada
    return [caixa(6, f"\\frz-4\\c&H{_cor_tag(COR_POPUP)}&\\bord0\\shad0", bw, bh, tam * 0.3),
            txt(7, "\\frz-4", texto + excl)]


def _popup(p: dict, W: int, H: int, tam: int, ocupado: list, estilo: str = "classico",
           legenda: list | None = None, verde: str = COR_VERDE) -> list:
    """Pop-up de um número falado ("R$ 300", "143 km") no estilo escolhido em Aparência. Entra com estouro e
    sai em fade. A posição evita o rosto (não cobre os olhos), o gancho, a legenda e o selo do canal.
    Sem lugar livre: 1) a versão menor (80%), também logo acima da cabeça e logo abaixo do queixo; 2) só para
    DINHEIRO (o valor na hora em que ele fala é o centro do canal): a legenda cede o lugar enquanto o pop-up está
    na tela (legenda = as faixas dela no "ocupado"; o valor já está no pop-up) e só a faixa olhos-boca do rosto é
    proibida. Nesse caso p["_legenda_cede"] = (t0, t1, y0, y1) diz de onde a legenda sai. Sem lugar: []."""
    estilo = estilo if estilo in ESTILOS_POPUP else "classico"
    t = p["t"]
    base = str(p["texto"]).upper()
    base = re.sub(r"(?<=\d)H(?=\d{2}$)|(?<=\d )H$", "h", base)     # horas: "11h27" e "11 h" (H maiúsculo parece sigla)
    if estilo == "etiqueta" and p.get("ganho") and p.get("tipo", "dinheiro") == "dinheiro":
        base = "+" + base
    if (estilo == "card" and p.get("tipo", "dinheiro") == "dinheiro" and "," not in base and "/" not in base
            and "+" not in base):          # "R$ 340+" (340 e poucos) nunca vira "R$ 340+,00"
        base += ",00"
    texto, rotulo = _esc(base), _esc(str(p.get("rotulo") or "").upper())
    excl = "!" if p.get("tipo", "dinheiro") == "dinheiro" and estilo in ("classico", "adesivo") else ""
    t1 = t + dur_popup(estilo)
    vertical = H > W
    rostos = p.get("rostos") or []
    dinheiro = p.get("tipo", "dinheiro") == "dinheiro"
    legenda = legenda or []

    def zonas(tam_, so_olhos):
        out = []
        for (x0, x1, y0, y1), (rx, ry, rh) in zip(zonas_rosto(rostos, W, H), rostos):
            if so_olhos:        # só a faixa dos olhos até a boca (a testa e o boné podem ficar por baixo)
                fh = max(rh, 0.05) * H
                out.append((x0, x1, ry * H - 0.30 * fh, y1))
            else:               # da testa à boca, com respiro acima da testa
                out.append((x0, x1, y0 - tam_ * 0.35, y1))
        return out

    def tentar(tam_, ocup, so_olhos):
        bw, bh = _medidas_popup(estilo, texto + excl, rotulo, tam_)
        zs = zonas(tam_, so_olhos)

        def conflito(cx, cy):
            x0, x1, y0, y1 = cx - bw / 2, cx + bw / 2, cy - bh / 2, cy + bh / 2
            if x0 < 0 or x1 > W:
                return True
            if any(ta < t1 and t < tb and y0 < b and a < y1 for a, b, ta, tb in ocup):
                return True
            return any(x0 < zx1 and zx0 < x1 and y0 < zy1 and zy0 < y1 for zx0, zx1, zy0, zy1 in zs)

        if vertical and not rostos:
            # plano sem rosto (câmera no painel, na tela do celular, na estrada): o meio da imagem é a PROVA (o
            # "403,5 km" do painel). O card fica só na faixa de cima (até 25% da altura)
            topo = 230 + bh / 2 + 6
            xs = [0.5, max(0.5 * bw / W + 0.04, 0.27), min(1 - 0.5 * bw / W - 0.04, 0.73)]
            ys = [y for y in (0.25, 0.21, 0.17, 0.14) if H * y >= topo and H * y + bh / 2 <= 0.27 * H]
            cand = [(W * x, H * y) for y in ys for x in xs]
        elif vertical:   # acima da cabeça (no peito parece "edição automática"); centro primeiro, depois os lados
            topo = 230 + bh / 2 + 6                 # nunca na faixa das abas do app
            ys = [y for y in (0.30, 0.25, 0.21, 0.17) if H * y >= topo] or [topo / H]
            xs = [0.5, max(0.5 * bw / W + 0.04, 0.27), min(1 - 0.5 * bw / W - 0.04, 0.73)]
            cand = [(W * x, H * y) for y in ys for x in xs]
            if zs:     # logo acima da cabeça e logo abaixo do queixo de quem está na tela
                cima = min(z[2] for z in zs) - bh / 2 - 10
                baixo = max(z[3] for z in zs) + bh / 2 + 16
                cand += [(W * x, y) for y in (cima, baixo) if topo <= y <= 0.74 * H for x in xs]
            # rosto grande ocupando o alto (GoPro perto do rosto): abaixo do queixo, acima da legenda e dos botões
            cand += [(W * x, H * y) for y in (0.56, 0.50, 0.62) for x in xs]
        else:
            cand = [(W * x, H * y) for x, y in ((0.78, 0.2), (0.22, 0.2), (0.5, 0.17), (0.78, 0.55), (0.22, 0.55))]
        livre = [c for c in cand if not conflito(*c)]
        return (livre[0], bw, bh) if livre else None

    achado, tam_usado, cede = None, tam, False
    for tam_ in (tam, int(tam * 0.8)):                      # 1) normal; versão menor (80%)
        achado = tentar(tam_, ocupado, False)
        if achado:
            tam_usado = tam_
            break
    if not achado and dinheiro and legenda:                 # 2) dinheiro: a legenda cede o lugar
        sem_leg = [o for o in ocupado if o not in legenda]
        for tam_ in (tam, int(tam * 0.8)):
            achado = tentar(tam_, sem_leg, True)
            if achado:
                tam_usado, cede = tam_, True
                break
    if not achado:
        # nada livre: sem pop-up (km, horas). Ele nunca cobre a faixa olhos-boca nem outro elemento (selo, gancho,
        # comentário); o valor continua na legenda
        return []
    (cx, cy), bw, bh = achado
    if cede:
        p["_legenda_cede"] = (t, t1, cy - bh / 2, cy + bh / 2)
    ocupado.append((cy - bh / 2, cy + bh / 2, t, t1))
    return _desenho_popup(estilo, texto, rotulo, cx, cy, bw, bh, tam_usado, t, t1, excl, verde)


ESTILOS_LINHA_LEGENDA = ("Leg", "Kar", "Nova")


def _legenda_cede(ev: list, t0: float, t1: float, y0: float, y1: float, margem: float = 60.0) -> list:
    """Tira a legenda da faixa [y0, y1] (± margem) entre t0 e t1 (o pop-up de dinheiro está ali e já mostra o
    valor): o evento que começa antes termina em t0; o que termina depois começa em t1; o de dentro some."""
    def seg(ts):
        h, m, x = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(x)
    out = []
    for ln in ev:
        c = ln.split(",", 9)
        if not ln.startswith("Dialogue:") or len(c) < 10:
            out.append(ln)
            continue
        camada, estilo_l = c[0].split(":")[1].strip(), c[3].strip()
        e_legenda = estilo_l in ESTILOS_LINHA_LEGENDA or (estilo_l == "Caixa" and camada == "0")
        m = re.search(r"\\pos\([-\d.]+,([-\d.]+)\)", c[9])
        if not e_legenda or not m:
            out.append(ln)
            continue
        y = float(m.group(1))
        try:
            a, b = seg(c[1]), seg(c[2])
        except ValueError:
            out.append(ln)
            continue
        if b <= t0 or a >= t1 or not (y0 - margem <= y <= y1 + margem):
            out.append(ln)
            continue
        if a < t0 - 0.05:
            out.append(",".join(c[:2] + [_ts(t0)] + c[3:]))
        if b > t1 + 0.05:
            out.append(",".join(c[:1] + [_ts(t1)] + c[2:]))
    return out


def gerar_srt(palavras: list, censura: dict, caminho: str, hora_algarismo: bool = False, regras: dict | None = None,
               motorista: bool = True) -> None:
    """Legenda .srt (frases) para enviar ao YouTube: ajuda na busca e na acessibilidade. As mesmas frases da tela."""
    pal = _palavras_prontas(palavras, censura, hora_algarismo=hora_algarismo, regras=regras)
    frases = _frases(pal, equilibrar=not motorista)
    linhas = []
    for i, bl in enumerate(frases, 1):
        fim = bl[-1]["fim"] + 0.3
        if i < len(frases):
            fim = min(fim, frases[i][0]["t"])
        texto = _duas_linhas(" ".join(x["raw"] for x in bl)).replace("\\N", "\n")
        linhas.append(f"{i}\n{_ts_srt(bl[0]['t'])} --> {_ts_srt(fim)}\n{texto}\n")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas))


# ---------------------------------------------------------------- 1.6.2 (E1): aba "Legenda" do editor do corte
# A pessoa troca o texto de uma frase da legenda SÓ daquele vídeo. A troca fica no item do plano
# (`legenda_trocas`), no tempo do VÍDEO DE ORIGEM (como os trechos e os efeitos), e nunca mexe na transcrição: o
# render (cortes, edição completa, versão curta e a fala na câmera da narração) aplica na hora de montar a legenda.
VERSOES_TROCA = ("ambas", "longa", "curta")
MAX_TROCAS = 400
MAX_TEXTO_TROCA = 300
QUEBRA_LINHA_PAUSA = 0.6        # a linha da aba "Legenda" começa outra na pausa de 0,6 s ou no fim de frase
QUEBRA_LINHA_CHARS = 64


def _f(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def trocas_validas(lista) -> list:
    """`legenda_trocas` limpo: [{id, video, inicio, fim, texto, versao, original}] (o resto é ignorado)."""
    out = []
    for t in lista if isinstance(lista, list) else []:
        if not isinstance(t, dict) or not isinstance(t.get("video"), str) or not t["video"]:
            continue
        a, b = _f(t.get("inicio")), _f(t.get("fim"))
        if a is None or b is None or a < 0 or b <= a:
            continue
        texto = t["texto"] if "texto" in t else t.get("para")         # o projeto do Destaq Cut guarda "de" e "para"
        texto = texto_tela(str(texto or ""))[:MAX_TEXTO_TROCA]
        versao = t.get("versao") if t.get("versao") in VERSOES_TROCA else "ambas"
        out.append({"id": str(t.get("id") or f"{t['video']}@{a:.2f}")[:40], "video": t["video"], "inicio": round(a, 3),
                    "fim": round(b, 3), "texto": texto, "versao": versao,
                    "original": texto_tela(str(t.get("original") or ""))[:MAX_TEXTO_TROCA]})
        if len(out) >= MAX_TROCAS:
            break
    return out


# palavrões que a legenda sempre disfarça, além da censura do app e das gírias da narração (crítico visual, 1.6.2)
PALAVROES_LEGENDA = {"cacete": "c*cete", "fdp": "f*p", "pqp": "p*p", "vsf": "v*f", "bosta": "b*sta",
                     "arrombado": "arr*mbado", "arrombada": "arr*mbada", "cuzao": "c*zão", "cuzão": "c*zão",
                     "putaria": "p*taria", "foda": "f*da", "fodase": "f*dase"}


def _mapa_palavroes(cfg: dict | None) -> dict:
    """Palavrão -> mascarado (a lista da censura do app, as gírias da narração, como "carai", e PALAVROES_LEGENDA). Só
    leitura: o mesmo mapa é reaproveitado enquanto a censura não mudar."""
    return _mapa_guardado(_chave_censura(cfg), tuple((config.PADRAO.get("censura") or {}).items()))[0]


def _chave_censura(cfg: dict | None) -> tuple:
    cen = (cfg or {}).get("censura")   # só as entradas de palavrão (as trocas do "jeito de falar" não têm "*")
    return tuple((str(k).lower(), str(v)) for k, v in cen.items() if "*" in str(v)) if isinstance(cen, dict) else ()


@lru_cache(maxsize=16)
def _mapa_guardado(censura: tuple, padrao: tuple) -> tuple:
    """(mapa, palavrões sem acento)"""
    mapa = dict(PALAVROES_LEGENDA)
    mapa.update(padrao)
    try:
        from .narracao import PALAVROES_EXTRA
        mapa.update(PALAVROES_EXTRA)
    except Exception:
        pass
    mapa.update(censura)
    return mapa, frozenset(_sem_acento(k) for k in mapa)


def _mascara_generica(palavra: str) -> str:
    """"Krlh" -> "K*lh": a 2ª letra da palavra (de cada parte com hífen que for palavrão) vira "*"."""
    m = re.match(r"^([^\wÀ-ú]*)([\wÀ-ú-]+)(.*)$", palavra)
    if not m:
        return palavra
    pre, nucleo, pos = m.groups()
    partes = nucleo.split("-")
    alvo = next((i for i, x in enumerate(partes) if len(x) >= 2 and e_palavrao(x)), 0)
    x = partes[alvo]
    if len(x) >= 2:
        partes[alvo] = x[0] + "*" + x[2:]
    return pre + "-".join(partes) + pos


def mascarar_palavrao(palavra: str, cfg: dict | None = None) -> str:
    """"caralho," -> "c*ralho," (como a legenda do app mostra os palavrões). Tudo o que ganha bipe (e_palavrao, a
    mesma regra do bipe) sai disfarçado: sem máscara na lista, a 2ª letra vira "*". Já mascarada fica como está."""
    p = str(palavra)
    if "*" in p:
        return p
    out = censurar(p, _mapa_palavroes(cfg))
    if out != p:
        return out
    return _mascara_generica(p) if e_palavrao(p, cfg) else p


def e_palavrao(palavra: str, cfg: dict | None = None) -> bool:
    """A palavra é palavrão (a mesma regra do bipe da seleção, quando dá; senão a lista da censura)?"""
    try:
        from .narracao import e_palavrao as _e
        if _e(str(palavra), cfg or {}):
            return True
    except Exception:
        pass
    nuc = _sem_acento(re.sub(r"[^\wÀ-ú]", "", str(palavra)).lower())
    return bool(nuc) and nuc in _mapa_guardado(_chave_censura(cfg), tuple((config.PADRAO.get("censura") or {}).items()))[1]


def _cobre(t: dict, w) -> bool:
    """A palavra (pelo começo dela) está na faixa da troca?"""
    w0 = _f(w[0])
    return w0 is not None and t["inicio"] - 0.005 <= w0 < t["fim"]


DUR_MIN_PALAVRA = 0.12       # palavra trocada nunca pisca na tela (sem passar por cima das vizinhas)


def _espalhar(falas: list, novas: list) -> list:
    """Divide a fala [(ini, fim)] (só os pedaços em que alguém fala) entre as palavras `novas`, pelo tamanho (letras)
    de cada uma. Nenhuma começa numa pausa."""
    falas = [(a, b) for a, b in falas if b > a]
    if not novas:
        return []
    if not falas:
        return []
    total = sum(b - a for a, b in falas) or 1e-6
    pesos = [len(re.sub(r"[^\wÀ-ú$%]", "", p)) + 1 for p in novas]
    soma = float(sum(pesos))

    def no_tempo(x):              # posição 0..total na fala -> segundo do vídeo
        for a, b in falas:
            if x <= b - a + 1e-9:
                return a + x
            x -= b - a
        return falas[-1][1]
    out, acc = [], 0.0
    for p, peso in zip(novas, pesos):
        x0, acc = acc, acc + total * peso / soma
        a = no_tempo(x0 + 1e-6)
        b = no_tempo(acc)
        bloco = next(((fa, fb) for fa, fb in falas if fa - 1e-6 <= a <= fb + 1e-6), (a, b))
        b = min(b, bloco[1]) if b > a else a
        out.append([a, b, p])
    return out


def _juntar_falas(tempos: list) -> list:
    """[(ini, fim)] das palavras de origem -> pedaços de fala sem sobrepor (o Whisper sobrepõe vizinhas)."""
    falas = []
    for a, b in sorted(tempos):
        if falas and a < falas[-1][1]:
            falas[-1] = (falas[-1][0], max(falas[-1][1], b))
        else:
            falas.append((a, b))
    return falas


def _norm_alinhar(p: str) -> str:
    return _sem_acento(re.sub(r"[^\wÀ-ú]", "", str(p)).lower())


def distribuir_tempo(originais: list, texto: str, ini: float | None = None, fim: float | None = None) -> list:
    """O tempo de cada palavra nova da frase trocada: [(ini, fim, palavra)].
    As palavras novas são alinhadas às de origem (sem acento nem pontuação, difflib): a que ficou igual mantém o
    tempo dela; só os pedaços trocados se dividem, DENTRO do tempo das palavras que eles trocaram (pelo tamanho de
    cada palavra, nunca numa pausa); palavra a mais entra no tempo da vizinha de antes (ou da de depois). Cada
    palavra fica com pelo menos DUR_MIN_PALAVRA, sem passar por cima das vizinhas."""
    from difflib import SequenceMatcher
    novas = str(texto or "").split()
    if not novas:
        return []
    orig = []
    for w in originais:
        a, b = _f(w[0]), _f(w[1])
        if a is not None:
            orig.append([a, max(a + 0.05, b if b is not None else a + 0.3), str(w[2]) if len(w) > 2 else ""])
    orig.sort(key=lambda x: x[0])
    for k, o in enumerate(orig):    # o fim que o Whisper estica por cima da próxima palavra não conta
        o[1] = min(o[1], o[0] + max(0.6, 0.09 * len(o[2]) + 0.2))
        if k + 1 < len(orig) and orig[k + 1][0] > o[0]:
            o[1] = min(o[1], orig[k + 1][0])
        o[1] = max(o[1], o[0] + 0.05)
    if not orig:                    # a fala mudou (transcrição refeita): a faixa da troca inteira
        a = ini if ini is not None else 0.0
        b = fim if fim is not None and fim > a else a + 0.4 * len(novas)
        res = _espalhar([(a, b)], novas)
    else:
        sm = SequenceMatcher(None, [_norm_alinhar(o[2]) for o in orig], [_norm_alinhar(p) for p in novas],
                             autojunk=False)
        # grupos [i1, i2, j1, j2]: palavras de origem orig[i1:i2] -> novas[j1:j2]
        grupos = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                grupos += [[i1 + k, i1 + k + 1, j1 + k, j1 + k + 1] for k in range(i2 - i1)]
            elif tag == "replace":
                grupos.append([i1, i2, j1, j2])
            elif tag == "insert":
                if grupos:                       # divide o tempo da palavra de antes
                    grupos[-1][3] = j2
                else:
                    grupos.append([0, 0, j1, j2])    # junta com a primeira de depois (abaixo)
            # delete: a palavra tirada some; o tempo dela fica vazio
        if grupos and grupos[0][0] == grupos[0][1]:     # palavra a mais no começo
            if len(grupos) > 1:
                g0 = grupos.pop(0)
                grupos[0][2] = g0[2]
            else:
                grupos[0][1] = len(orig)
        res = []
        for i1, i2, j1, j2 in grupos:
            if j2 <= j1:
                continue
            if i2 - i1 == j2 - j1:          # troca palavra por palavra: cada nova no tempo da que ela trocou
                res += [[orig[i1 + k][0], orig[i1 + k][1], novas[j1 + k]] for k in range(j2 - j1)]
            else:
                res += _espalhar(_juntar_falas([(o[0], o[1]) for o in orig[i1:i2]]), novas[j1:j2])
        if len(res) < len(novas):           # segurança: nada pode sumir
            res = _espalhar(_juntar_falas([(o[0], o[1]) for o in orig]), novas)
    # duração mínima, sem passar por cima das vizinhas
    for k, r in enumerate(res):
        prox = res[k + 1][0] if k + 1 < len(res) else None
        ant = res[k - 1][1] if k else None
        if r[1] - r[0] < DUR_MIN_PALAVRA:
            r[1] = r[0] + DUR_MIN_PALAVRA if prox is None else max(r[1], min(r[0] + DUR_MIN_PALAVRA, prox))
        if r[1] - r[0] < DUR_MIN_PALAVRA:
            r[0] = max(r[1] - DUR_MIN_PALAVRA, ant if ant is not None else r[1] - DUR_MIN_PALAVRA, 0.0)
        r[1] = max(r[1], r[0] + 0.05)
    return [(round(a, 3), round(b, 3), p) for a, b, p in res]


def trocas_em_todas(trocas) -> list:
    """As trocas "em todas" do projeto ({"de", "para", "todas": true}, em qualquer vídeo): [([palavras], para)], as mais
    compridas primeiro."""
    out = []
    for t in trocas if isinstance(trocas, list) else []:
        if not isinstance(t, dict) or t.get("todas") is not True or t.get("ligado") is False:
            continue
        de = [x for x in (_norm_alinhar(p) for p in str(t.get("de") or t.get("original") or "").split()) if x]
        para = texto_tela(str(t.get("para") if t.get("para") is not None else t.get("texto") or ""))[:MAX_TEXTO_TROCA]
        if de:
            out.append((de, para))
    return sorted(out, key=lambda x: -len(x[0]))


def _trocas_de_numero(palavras: list, normas: list, todas: list) -> dict:
    """A pessoa pede pelo que lê na legenda ("300", "R$ 300", "300 reais") e na fala está "trezentos": {índice: (palavras
    faladas, para)} dos números com o mesmo valor."""
    pedidos = []
    for de, para in todas:
        rs = de[0] in ("r", "rs", "r$")
        de = de[1:] if rs else de
        m = re.fullmatch(r"(?:r\$?)?(\d+)", de[0]) if de else None
        if m:
            pedidos.append((int(m.group(1)), de[1:], para, rs or de[0].startswith("r")))
    if not pedidos:
        return {}
    from . import numeros
    out = {}
    for n in numeros.numeros_no_texto(numeros._toks(palavras), dinheiro=False):
        for valor, resto, para, rs in pedidos:
            j = n.i1 + 1
            if n.valor != valor or normas[j:j + len(resto)] != resto:
                continue
            j += len(resto)
            if rs and not resto and j < len(normas) and normas[j] in numeros.MOEDA_PREFIXO:
                j += 1                                     # "R$ 300" na tela era "trezentos reais" na fala
            if not any(_FIM_FRASE.search(str(w[2])) for w in palavras[n.i0:j - 1]):
                out.setdefault(n.i0, (normas[n.i0:j], para))
    return out


def _trocar_todas(palavras: list, todas: list, cfg: dict | None) -> list:
    """Troca cada vez que a pessoa fala aquilo (sem olhar acento, maiúscula nem pontuação). A pontuação do fim e a
    maiúscula do começo ficam. O que está escondido (•••) ou com bipe continua assim: é decidido pelo tempo da fala."""
    normas = [_norm_alinhar(w[2]) for w in palavras]
    por_primeira: dict = {}
    for de, para in todas:
        por_primeira.setdefault(de[0], []).append((de, para))
    faladas = _trocas_de_numero(palavras, normas, todas)
    out, i = [], 0
    while i < len(palavras):
        achou = next(((de, para) for de, para in por_primeira.get(normas[i], ()) if normas[i:i + len(de)] == de
                      and not any(_FIM_FRASE.search(str(w[2])) for w in palavras[i:i + len(de) - 1])), None) or faladas.get(i)
        if not achou:
            out.append(palavras[i])
            i += 1
            continue
        de, para = achou
        ws = palavras[i:i + len(de)]
        i += len(de)
        if not para:
            continue
        pont = re.search(r"[.,;:!?…]*$", str(ws[-1][2]).strip()).group(0)
        if pont and not re.search(r"[.,;:!?…]$", para):
            para += pont
        if str(ws[0][2]).strip()[:1].isupper():
            para = para[:1].upper() + para[1:]
        out += [[a, b, mascarar_palavrao(p, cfg), 1.0] for a, b, p in distribuir_tempo(ws, para)]
    return out


def aplicar_trocas(palavras: list, trocas, video: str, curta: bool = False, cfg: dict | None = None) -> list:
    """Palavras da transcrição do vídeo `video` ([ini, fim, palavra, prob], tempo de origem) com as trocas da aba
    "Legenda" aplicadas (a palavra trocada leva um 5º campo "troca"). `curta`: é a versão curta ("os dois" da edição); a troca com versao "longa" não vale nela, e
    a "curta" só vale nela. Palavrão escrito pela pessoa sai mascarado (C*RALHO); a palavra trocada tem
    probabilidade 1 (nunca some como "duvidosa"). Sem troca para o vídeo, devolve a mesma lista."""
    todas = trocas_em_todas(trocas)
    if todas:                    # Destaq Cut; a troca de um lugar só (abaixo) manda na de todos
        trocas = [t for t in trocas if not (isinstance(t, dict) and t.get("todas") is True)]
        locais = [t for t in trocas_validas(trocas) if t["video"] == video]
        livres, presas = [], []
        for w in palavras or []:
            (presas if any(_cobre(t, w) for t in locais) else livres).append(w)
        palavras = sorted(_trocar_todas(livres, todas, cfg) + presas, key=lambda w: (_f(w[0]) or 0.0))
    ts = [t for t in trocas_validas(trocas) if t["video"] == video
          and (t["versao"] == "ambas" or (t["versao"] == "curta") == bool(curta))]
    if not ts:
        return palavras
    usados, novas = set(), []
    for t in sorted(ts, key=lambda x: x["inicio"]):
        idx = [i for i, w in enumerate(palavras or []) if i not in usados and _cobre(t, w)]
        usados.update(idx)
        for a, b, p in distribuir_tempo([palavras[i] for i in idx], t["texto"], t["inicio"], t["fim"]):
            novas.append([a, b, mascarar_palavrao(p, cfg), 1.0, "troca"])
    resto = [w for i, w in enumerate(palavras or []) if i not in usados]
    return sorted(resto + novas, key=lambda w: (_f(w[0]) or 0.0))


def _texto_legenda(palavra: str, cfg: dict | None) -> str:
    """Como a palavra sai na legenda (sem a caixa alta): trocas do "jeito de falar" e palavrão mascarado."""
    cen = (cfg or {}).get("censura")
    p = censurar(texto_tela(palavra), cen if isinstance(cen, dict) else {})
    return mascarar_palavrao(p, cfg)


def _bipado(ocultar, video: str, a: float, b: float) -> bool:
    for x in ocultar if isinstance(ocultar, list) else []:
        try:
            if isinstance(x, dict) and x.get("acao", "bipar") == "bipar" and x.get("video") in (None, video) \
                    and float(x["inicio"]) < b and float(x["fim"]) > a:
                return True
        except (KeyError, TypeError, ValueError):
            continue
    return False


def linhas_da_fala(trechos: list, transcricoes: dict, trocas=None, cfg: dict | None = None, ocultar=None,
                   curta: bool = False) -> list:
    """As frases da legenda do corte, para a aba "Legenda": uma por frase falada (fim de frase, pausa de 0,6 s ou
    ~64 letras), no tempo de origem e no tempo do corte (trechos em sequência, como o player do editor).
    [{id, video, trecho, inicio, fim, t_corte, original, texto|None, troca|None, versao, palavras: [{t, fim, w}],
      novas: [{t, fim, w}], bipe, palavroes_sem_bipe: [{t, fim, w}]}]"""
    ts = trocas_validas(trocas)
    linhas, t0 = [], 0.0
    for k, tr in enumerate(trechos or []):
        vid = tr.get("video") if isinstance(tr, dict) else None
        a, b = (_f(tr.get("inicio")), _f(tr.get("fim"))) if isinstance(tr, dict) else (None, None)
        if not vid or a is None or b is None or b <= a:
            continue
        ws = sorted((w for w in (transcricoes.get(vid) or {}).get("palavras") or []
                     if _f(w[0]) is not None and a - 0.05 <= float(w[0]) < b and texto_tela(str(w[2]))),
                    key=lambda w: float(w[0]))
        ts_v = [t for t in ts if t["video"] == vid and t["inicio"] < b and t["fim"] > a]
        grupos, cur, cur_troca = [], [], None
        for i, w in enumerate(ws):
            dono = next((t for t in ts_v if _cobre(t, w)), None)
            if cur:
                prev = cur[-1]
                quebra = (dono is not cur_troca) or (dono is None and (
                    float(w[0]) - min(float(prev[1]), float(prev[0]) + 1.5) > QUEBRA_LINHA_PAUSA
                    or _FIM_FRASE.search(str(prev[2]).strip())
                    or sum(len(str(x[2])) + 1 for x in cur) + len(str(w[2])) > QUEBRA_LINHA_CHARS))
                if quebra:
                    grupos.append((cur, cur_troca))
                    cur = []
            cur.append(w)
            cur_troca = dono
        if cur:
            grupos.append((cur, cur_troca))
        # troca cuja fala sumiu (transcrição refeita): continua na lista, para dar para voltar ao original
        for t in ts_v:
            if not any(g[1] is t for g in grupos):
                grupos.append(([], t))
        grupos.sort(key=lambda g: g[1]["inicio"] if not g[0] else float(g[0][0][0]))
        for gi, (ws_g, troca) in enumerate(grupos):
            if troca:
                ini, fim = troca["inicio"], troca["fim"]
            else:
                ini = float(ws_g[0][0])
                ult = ws_g[-1]
                fim = float(ult[1]) if _f(ult[1]) is not None else float(ult[0]) + 0.3
                prox = next((float(w[0]) for w in ws if float(w[0]) > float(ult[0]) + 1e-6), None)
                if prox is not None and prox < fim:      # o Whisper estica a palavra por cima da próxima
                    fim = prox - 0.001
                fim = max(fim, float(ult[0]) + 0.01)
            original = " ".join(_texto_legenda(str(w[2]), cfg) for w in ws_g).strip()
            if troca:
                novas = [(x, y, mascarar_palavrao(p, cfg)) for x, y, p in distribuir_tempo(ws_g, troca["texto"], ini, fim)]
            else:
                novas = [(float(w[0]), float(w[1]), _texto_legenda(str(w[2]), cfg)) for w in ws_g]
            sem_bipe = []
            if troca:
                for (x, y, p), cru in zip(novas, troca["texto"].split()):
                    if e_palavrao(cru, cfg) and not _bipado(ocultar, vid, x - 0.05, y + 0.05):
                        sem_bipe.append({"t": round(x, 2), "fim": round(y, 2), "w": p})
            linhas.append({
                "id": troca["id"] if troca else f"{vid}@{ini:.2f}", "video": vid, "trecho": k,
                "inicio": round(ini, 3), "fim": round(fim, 3),
                "t_corte": round(t0 + min(max(ini - a, 0.0), b - a), 2),
                "original": original or (troca["original"] if troca else ""),
                "texto": troca["texto"] if troca else None, "troca": troca["id"] if troca else None,
                "versao": troca["versao"] if troca else "ambas",
                "palavras": [{"t": round(float(w[0]), 2), "fim": round(float(w[1]), 2), "w": _texto_legenda(str(w[2]), cfg)}
                             for w in ws_g],
                "novas": [{"t": round(x, 2), "fim": round(y, 2), "w": p} for x, y, p in novas],
                "bipe": _bipado(ocultar, vid, ini, fim), "palavroes_sem_bipe": sem_bipe,
                "sumiu": bool(troca and not ws_g)})
        t0 += b - a
    return linhas
