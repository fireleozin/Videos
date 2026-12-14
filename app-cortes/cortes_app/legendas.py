"""Gera o arquivo de legendas .ass (título-gancho, legendas e marca d'água) e o .srt do YouTube.

Vertical (cortes): legenda grande palavra a palavra, a palavra falada muda de cor (sem mudar de tamanho,
para a linha não "dançar"). Horizontal (edição completa): legenda comum de frase, discreta, em 2 linhas.
"""
import math
import re
import unicodedata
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
    m = re.match(r"^([^\wÀ-ú]*)([\wÀ-ú-]+)(.*)$", palavra)
    if not m:
        return palavra
    pre, nucleo, pos = m.groups()
    rep = (mapa or {}).get(nucleo.lower())
    if rep:
        nucleo = rep.capitalize() if nucleo[0].isupper() else rep
    return pre + nucleo + pos


def _limpar(p: str) -> str:
    return _esc(re.sub(r"[.,;:]+$", "", p.upper()))


def _blocos(palavras: list, max_pal=3, max_chars=16, pausa=0.45) -> list:
    blocos, cur = [], []
    for wd in palavras:
        if cur:
            prev = cur[-1]
            tam = sum(len(x["w"]) + 1 for x in cur) + len(wd["w"])
            if (len(cur) >= max_pal or tam > max_chars or wd["t"] - prev["fim"] > pausa
                    or re.search(r"[.?!]$", prev["raw"]) or (prev["raw"].endswith(",") and len(cur) >= 2)
                    or wd["seg"] != prev["seg"]):
                blocos.append(cur)
                cur = []
        cur.append(wd)
    if cur:
        blocos.append(cur)
    return blocos


def _frases(palavras: list, max_chars=84, pausa=0.8) -> list:
    """Agrupa palavras em legendas de frase (até 2 linhas de ~42 caracteres)."""
    blocos, cur = [], []
    for wd in palavras:
        if cur:
            prev = cur[-1]
            tam = sum(len(x["raw"]) + 1 for x in cur) + len(wd["raw"])
            if (tam > max_chars or wd["t"] - prev["fim"] > pausa or wd["seg"] != prev["seg"]
                    or (re.search(r"[.?!]$", prev["raw"]) and tam > 30)):
                blocos.append(cur)
                cur = []
        cur.append(wd)
    if cur:
        blocos.append(cur)
    return blocos


def _duas_linhas(texto: str, max_linha=42) -> str:
    if len(texto) <= max_linha:
        return texto
    meio = len(texto) // 2
    espacos = [i for i, c in enumerate(texto) if c == " "]
    if not espacos:
        return texto
    corte = min(espacos, key=lambda i: abs(i - meio))
    return texto[:corte] + "\\N" + texto[corte + 1:]


@lru_cache(maxsize=16)
def _fonte_pil(tam: int, arquivo: str = "Inter-Black.otf"):
    """Fonte do Pillow do MESMO tamanho visual que o libass desenha. O libass trata o Fontsize como
    ascendente + descendente (no Inter, 1,211 em) e o Pillow como em: sem a correção, tudo medido aqui
    sai ~21% maior que o texto na tela (caixas largas demais e linhas quebradas antes da hora)."""
    try:
        ref = ImageFont.truetype(str(config.FONTES / arquivo), 1000)
        a, d = ref.getmetrics()
        return ImageFont.truetype(str(config.FONTES / arquivo), max(1, round(tam * 1000 / max(a + d, 1))))
    except OSError:
        return ImageFont.load_default()


def _largura(f, texto: str, espaco_letra: float = 0.0) -> float:
    """Largura do texto como o libass desenha (Spacing soma pixels depois de cada letra)."""
    return f.getlength(texto) + espaco_letra * len(texto)


def _claro(hex_rgb: str) -> bool:
    h = ((hex_rgb or "#FFFFFF").lstrip("#") + "FFFFFF")[:6]
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55


def _quebrar_titulo(texto: str, tam: int, larg_max: float, arquivo: str = "Inter-Black.otf") -> list:
    """Quebra o gancho em linhas de largura parecida (nada de uma palavra sozinha na última linha)."""
    f = _fonte_pil(tam, arquivo)
    palavras = texto.split()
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
        for p in par.split():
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
COR_GANCHO = "#FFC72C"          # amarelo dos estilos novos do gancho (mockups aprovados)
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
        colar = p[:1] in ("-", "$", ",", ".", "%") and len(p) > 1 or (
            out and re.fullmatch(r"\d[\d.,]*", p) and re.search(r"(R\$|\d[.,])$", out[-1][2]))
        if out and colar and out[-1][3] == seg:
            a0, _, p0, _ = out[-1]
            out[-1] = (a0, b, p0 + p, seg)
        elif p:
            out.append((a, b, p, seg))
    return out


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


def _palavras_prontas(palavras: list, censura: dict, esticar_enfase: bool = False) -> list:
    pal = []
    for a, b, p, seg in _juntar_hifens(palavras):
        p = texto_tela(p)             # "\n", tag ASS ou emoji vindo do Whisper
        if not p:
            continue
        p = censurar(p, censura)
        if esticar_enfase:          # só nas legendas de palavras na tela (nunca no .srt nem na legenda de frase)
            p = esticar(p, b - a)
        pal.append({"t": a, "fim": b, "raw": p, "w": _limpar(p), "seg": seg})
    for i, wd in enumerate(pal):
        # o Whisper às vezes "estica" a palavra por cima do silêncio (até 8 s): limita ao tamanho plausível
        wd["fim"] = min(wd["fim"], wd["t"] + max(0.6, 0.09 * len(wd["raw"]) + 0.2))
        if i + 1 < len(pal):
            wd["fim"] = max(min(wd["fim"], pal[i + 1]["t"]), wd["t"] + 0.06)
    return pal


def gerar_ass(palavras: list, total: float, titulo: str, ap: dict, modo: str, censura: dict, caminho: str,
              largura: int = 1080, altura: int = 1920, mostrar_legendas: bool = True,
              fim_legendas: float | None = None, popups: list | None = None, comentarios: list | None = None,
              outras_vozes: list | None = None, rostos_tempo: list | None = None, planos: list | None = None,
              selos: list | None = None, selo_serie: str = "", duvidosas: list | None = None,
              evitar: list | None = None) -> list:
    """palavras: [(inicio, fim, palavra, indice_do_trecho)] já no tempo do vídeo final.
    ap: aparência (config.aparencia). fim_legendas: nada de legenda depois disso (tela final).
    popups: [{"t", "texto", "rostos": [(cx, cy, meia_altura)] normalizados no quadro final}] (pop-up "R$ 300!").
    planos: inícios dos planos no vídeo final, [t] ou [(t, layout)] (layout rosto | cinema | duplo | vertical):
    a legenda tem UMA altura por plano. selos: [(t, texto)] selos de horário (canto de cima, 2 s).
    selo_serie: texto do selo da série ("DIA 12 · META 30K: R$ 8.400"), 3 s logo depois do gancho.
    duvidosas: [(ini, fim)] palavras de baixa confiança: não aparecem (se era a principal do bloco, o bloco some).
    evitar: [t] inícios de outros elementos (meme): selo e comentário não entram no mesmo segundo.
    Devolve os pop-ups que entraram: [(tempo, texto)]."""
    W, H = largura, altura
    vertical = H > W
    tit, leg = ap["titulo"], ap["legenda"]
    escala_leg = leg.get("tamanho_pct", 100) / 100
    escala_tit = tit.get("tamanho_pct", 100) / 100
    fim_legendas = total if fim_legendas is None else fim_legendas
    if total > 1.0:          # a legenda sai ~0,15 s antes do último quadro (não "congela" no fim do vídeo)
        fim_legendas = min(fim_legendas, total - 0.15)
    pal = [w for w in _palavras_prontas(palavras, censura, esticar_enfase=ESTICAR_ENFASE and altura > largura)
           if w["t"] < fim_legendas]
    _marcar_enfase(pal)
    for wd in pal:                       # fala de outra voz (passageira): legenda rosa
        wd["outra"] = any(a <= wd["t"] < b for a, b in outras_vozes or [])
    for w in pal:
        w["fim"] = min(w["fim"], fim_legendas)
        w["duvidosa"] = any(a <= w["t"] < b for a, b in duvidosas or [])

    if vertical:
        y_titulo = 960 if modo == "duplo" else int(H * tit.get("pos_y_pct", 17) / 100)
        y_leg = int(H * leg.get("pos_y_pct", 68) / 100)     # tela dividida: a altura é decidida por plano
        tam_leg, tam_tit = int(88 * escala_leg), int(72 * escala_tit)
    else:
        y_titulo = 150
        tam_leg, tam_tit = int(46 * escala_leg), int(60 * escala_tit)

    contorno = 8 if leg.get("contorno", True) else 0
    tam_pop = 96 if vertical else 64
    cor_leg = _cor_ass(leg.get("cor", "#FFFFFF"))
    destaque = _cor_tag(leg.get("cor_destaque", "#FFE14D"))
    branco = _cor_tag(leg.get("cor", "#FFFFFF"))
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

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

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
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
    if titulo and tit.get("mostrar", True):
        dur_tit = min(duracao_titulo([(w["t"], w["fim"], w["raw"], w["seg"]) for w in pal]), fim_legendas)
        estilo_g = tit.get("estilo") if tit.get("estilo") in ESTILOS_GANCHO else "atual"
        if vertical and estilo_g != "atual":
            try:
                ev_g, y0, y1 = _gancho_estilo(estilo_g, titulo, tit, W, H, y_titulo, dur_tit, modo,
                                              leg.get("cor_destaque", "#FFE14D"))
            except Exception:          # estilo com problema: o gancho de sempre
                ev_g = None
            if ev_g:
                ev += ev_g
                ocupado.append((y0, y1, 0.0, dur_tit))
                tit_ate = dur_tit
                estilo_g = None
            else:
                estilo_g = "atual"
        if estilo_g:                           # "atual" (e o 16:9, que só tem esse)
            ev_g, tit_ate = _gancho_atual(titulo, tit, W, H, y_titulo, tam_tit, dur_tit, modo, vertical, ocupado)
            ev += ev_g

    # selos (horário e série): decididos antes dos comentários/pop-ups, que desviam da faixa deles
    inicios_outros = [float(p["t"]) for p in popups or [] if isinstance(p, dict) and _num_ok(p.get("t"))]
    inicios_outros += [float(c[0]) for c in comentarios or [] if c and _num_ok(c[0])]
    inicios_outros += [float(x) for x in evitar or [] if _num_ok(x)]
    try:
        ev += _selos(selos or [], selo_serie, tit_ate, W, H, fim_legendas, ocupado, inicios_outros)
    except Exception:          # enfeite nunca derruba o vídeo
        pass

    if mostrar_legendas and vertical:
        blocos = _blocos(pal, max_pal=int(leg.get("max_palavras", 3)), max_chars=16 if escala_leg >= 0.95 else 20)
        blocos = _sem_duvidosas(blocos)
        blocos = _caber_largura(blocos, tam_leg, LARG_MAX_BLOCO * W / 1080)
        try:
            ys = _y_blocos(blocos, rostos_tempo or [], W, H, y_leg, tam_leg, ocupado, planos, modo)
        except Exception:      # desviar do rosto é um extra: nunca derruba a legenda
            ys = None
        ev += _legenda_palavras(blocos, leg.get("estilo", "padrao"), W, y_leg, tam_leg, contorno, destaque, branco,
                                leg.get("cor_destaque", "#FFE14D"), fim_legendas, ys)
        meia = tam_leg * 0.75
        for bi, bl in enumerate(blocos):              # a faixa de cada bloco (na altura do plano dele)
            yb = ys[bi] if ys and bi < len(ys) else y_leg
            ocupado.append((yb - meia, yb + meia, bl[0]["t"], bl[-1]["fim"] + 0.4))
    elif mostrar_legendas:
        for bi, bl in enumerate(_frases([w for w in pal if not w["duvidosa"]])):
            ini, fim = bl[0]["t"], bl[-1]["fim"] + 0.6
            frases = _frases([w for w in pal if not w["duvidosa"]])
            if bi + 1 < len(frases):
                fim = min(fim, frases[bi + 1][0]["t"])
            texto = _esc(" ".join(x["raw"] for x in bl))
            ev.append(f"Dialogue: 1,{_ts(ini)},{_ts(fim)},Frase,,0,0,0,,{_duas_linhas(texto)}")
        ocupado.append((H - 70 - 2.6 * tam_leg, H, 0.0, fim_legendas))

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
                ev += _popup(p, W, H, tam_pop, ocupado, estilo_pop)
                usados.append((p["t"], p["texto"]))
            except Exception:         # enfeite nunca derruba o vídeo
                continue

    with open(caminho, "w", encoding="utf-8") as f:
        f.write(cab + "\n".join(ev) + "\n")
    return usados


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
              planos: list | None = None, modo: str = "") -> list:
    """Altura de cada bloco da legenda: UMA por plano (entre duas trocas de plano), para a legenda não pular.
    planos: [t] ou [(t, layout)]. Recorte do rosto: junta as zonas dos olhos (testa até a boca) de todos os rostos do
    plano; se elas cruzarem a faixa da legenda por 0,6 s ou mais, a legenda do plano inteiro desce para abaixo da
    boca (folga de 1/4 da altura do rosto, no máximo até 76% da altura) ou, se não couber, sobe para acima da
    cabeça (fora do gancho). Tela dividida: a legenda fica na emenda (y = metade) se não tocar a boca do rosto de
    cima nem a testa do de baixo; senão, na posição normal. Entre duas mudanças de altura, pelo menos 2,5 s."""
    f = _fonte_pil(tam)
    meia = tam * 0.62                  # altura da letra + contorno, para cada lado do centro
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
        amostras = [(t, lst) for t, lst in rostos_tempo if t0 - 0.1 <= t <= t1 + 0.1]
        y_plano = y_leg
        if layouts[k] == "duplo":
            seam = H / 2
            # boca do rosto de cima (zona até a boca) e testa do de baixo
            bate = any(seam - meia < z[3] and z[2] < seam + meia
                       for _, lst in amostras for z in zonas_rosto(lst, W, H))
            if not bate and livre_ocupado(seam, t0, t1):
                y_plano = int(seam)
        else:
            larg = max(_largura(f, " ".join(x["w"] for x in blocos[b]), 1) for b in idx)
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
                    if 0.16 * H <= y <= 0.76 * H and livre(y):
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


SELO_X, SELO_Y, SELO_TAM, SELO_RAIO = 60, 270, 40, 18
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
            tam_s = 42 if vertical else 34
            ev += _pilula(t, t + SELO_SERIE_DUR, serie, W, H, W / 2, y, tam_s, True)
            usados.append((t, t + SELO_SERIE_DUR))
            ocupado.append((y - 1.5 * tam_s / 2, y + 1.5 * tam_s / 2, t, t + SELO_SERIE_DUR))
    for tm, texto in sorted(selos, key=lambda x: x[0]):
        texto = texto_tela(texto)[:32].strip()
        if not texto or not _num_ok(tm):
            continue
        t = achar(float(tm), SELO_DUR)
        if t is None:
            continue
        ev += _pilula(t, t + SELO_DUR, texto, W, H, SELO_X if vertical else 40, y, tam, False)
        usados.append((t, t + SELO_DUR))
        ocupado.append((y - alt / 2, y + alt / 2, t, t + SELO_DUR))
    return ev


def _legenda_palavras(blocos: list, estilo: str, W: int, y_leg: int, tam: int, contorno: int, destaque: str,
                      branco: str, destaque_hex: str, fim_legendas: float, ys: list | None = None) -> list:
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

    def cor(x_):           # cor normal da palavra (sem destaque)
        return f"\\c&H{COR_OUTRA_VOZ}&{bord_rosa}" if x_.get("outra") else f"\\c&H{branco}&\\bord{contorno}"

    def cor_dest(x_):      # cor da palavra em destaque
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
                    tags = f"\\2c&H{branco}&\\1c&H{destaque}&\\bord{contorno}"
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
                        if j == k:     # cresce ao ser dita e volta à escala da linha (sem matar o "pulinho")
                            volta = pop or "\\fscx100\\fscy100"
                            partes.append(f"{{{cor_dest(x_)}\\fscx112\\fscy112\\t(0,140,\\fscx100\\fscy100)}}"
                                          f"{x_['w']}{{{volta}}}")
                        else:
                            partes.append(f"{{{cor_dest(x_)}}}{x_['w']}")
                    else:
                        partes.append(f"{{{cor(x_)}}}{x_['w']}")
                ev.append(f"Dialogue: 1,{ini},{fim},Leg,,0,0,0,,{cab}{' '.join(partes)}")
            else:   # padrao
                partes = [f"{{{cor_dest(x_)}}}{x_['w']}" if j == k else f"{{{cor(x_)}}}{x_['w']}"
                          for j, x_ in enumerate(bl)]
                ev.append(f"Dialogue: 1,{ini},{fim},Leg,,0,0,0,,{cab}{' '.join(partes)}")
    return ev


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
                   tam: int, t: float, t1: float, excl: str = "!") -> list:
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
              caixa(6, f"\\c{cor('#141615')}\\bord2\\3c{cor('#3EE58A')}\\3a&H66&\\shad0", bw, bh, tam * 0.36)]
        if rotulo:
            ev.append(txt(7, f"\\fn{FONTE_BOLD}\\b1\\fs{_TAM_ROTULO_CARD(tam)}\\fsp{tam * 0.04:.1f}\\c{cor('#C4CAC7')}"
                             f"\\bord0\\shad0", rotulo, dy=-bh * 0.235))
        ev.append(txt(7, f"\\fs{int(tam * 1.15)}\\c{cor('#3EE58A')}\\bord0\\shad0", texto, dy=bh * 0.15 if rotulo else 0))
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


def _popup(p: dict, W: int, H: int, tam: int, ocupado: list, estilo: str = "classico") -> list:
    """Pop-up de um número falado ("R$ 300", "143 km") no estilo escolhido em Aparência. Entra com estouro e
    sai em fade. A posição evita o rosto (não cobre os olhos), o gancho, a legenda e o selo do canal."""
    estilo = estilo if estilo in ESTILOS_POPUP else "classico"
    t = p["t"]
    base = str(p["texto"]).upper()
    base = re.sub(r"(?<=\d)H(?=\d{2}$)|(?<=\d )H$", "h", base)     # horas: "11h27" e "11 h" (H maiúsculo parece sigla)
    if estilo == "etiqueta" and p.get("ganho") and p.get("tipo", "dinheiro") == "dinheiro":
        base = "+" + base
    if estilo == "card" and p.get("tipo", "dinheiro") == "dinheiro" and "," not in base and "/" not in base:
        base += ",00"
    texto, rotulo = _esc(base), _esc(str(p.get("rotulo") or "").upper())
    excl = "!" if p.get("tipo", "dinheiro") == "dinheiro" and estilo in ("classico", "adesivo") else ""
    bw, bh = _medidas_popup(estilo, texto + excl, rotulo, tam)
    t1 = t + dur_popup(estilo)
    vertical = H > W
    rostos = p.get("rostos") or []
    folga = tam * 0.35                 # respiro acima da testa (o card "colado" no rosto parece erro)
    zonas = [(x0, x1, y0 - folga, y1) for x0, x1, y0, y1 in zonas_rosto(rostos, W, H)]

    def bate_ocupado(cx, cy):
        y0, y1 = cy - bh / 2, cy + bh / 2
        return any(ta < t1 and t < tb and y0 < b and a < y1 for a, b, ta, tb in ocupado)

    def conflito(cx, cy):
        x0, x1, y0, y1 = cx - bw / 2, cx + bw / 2, cy - bh / 2, cy + bh / 2
        if bate_ocupado(cx, cy):
            return True
        for zx0, zx1, zy0, zy1 in zonas:
            if x0 < zx1 and zx0 < x1 and y0 < zy1 and zy0 < y1:
                return True
        return False

    # nada abaixo de ~80% na vertical: ali ficam a descrição e os botões do TikTok/Reels
    if vertical:   # sempre acima da cabeça (no peito parece "edição automática")
        cand = [(W / 2, H * y) for y in (0.30, 0.25, 0.21)]
    else:
        cand = [(W * x, H * y) for x, y in ((0.78, 0.2), (0.22, 0.2), (0.5, 0.17), (0.78, 0.55), (0.22, 0.55))]
    livre = [c for c in cand if not conflito(*c)]
    if livre:
        cx, cy = livre[0]
    else:   # nada livre: o mais longe possível dos olhos (sem cobrir gancho, legenda nem comentário, se der)
        cx, cy = max([c for c in cand if not bate_ocupado(*c)] or cand, key=lambda c: min([abs(c[1] / H - (r[1] - 0.2 * r[2])) + abs(c[0] / W - r[0])
                                              for r in rostos] or [1]))
    ocupado.append((cy - bh / 2, cy + bh / 2, t, t1))
    return _desenho_popup(estilo, texto, rotulo, cx, cy, bw, bh, tam, t, t1, excl)


def gerar_srt(palavras: list, censura: dict, caminho: str) -> None:
    """Legenda .srt (frases) para enviar ao YouTube: ajuda na busca e na acessibilidade."""
    pal = _palavras_prontas(palavras, censura)
    frases = _frases(pal)
    linhas = []
    for i, bl in enumerate(frases, 1):
        fim = bl[-1]["fim"] + 0.3
        if i < len(frases):
            fim = min(fim, frases[i][0]["t"])
        texto = _duas_linhas(" ".join(x["raw"] for x in bl)).replace("\\N", "\n")
        linhas.append(f"{i}\n{_ts_srt(bl[0]['t'])} --> {_ts_srt(fim)}\n{texto}\n")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas))
