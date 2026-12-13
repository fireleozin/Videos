"""Gera o arquivo de legendas .ass (título-gancho, legendas e marca d'água) e o .srt do YouTube.

Vertical (cortes): legenda grande palavra a palavra, a palavra falada muda de cor (sem mudar de tamanho,
para a linha não "dançar"). Horizontal (edição completa): legenda comum de frase, discreta, em 2 linhas.
"""
import re
from functools import lru_cache

from PIL import ImageFont

from . import config

FONTE = "Inter Black"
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


@lru_cache(maxsize=8)
def _fonte_pil(tam: int):
    try:
        return ImageFont.truetype(str(config.FONTES / "Inter-Black.otf"), tam)
    except OSError:
        return ImageFont.load_default()


def _quebrar_titulo(texto: str, tam: int, larg_max: float) -> list:
    """Quebra o gancho em linhas de largura parecida (nada de uma palavra sozinha na última linha)."""
    f = _fonte_pil(tam)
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


def _palavras_prontas(palavras: list, censura: dict) -> list:
    pal = []
    for a, b, p, seg in _juntar_hifens(palavras):
        p = censurar(p, censura)
        pal.append({"t": a, "fim": b, "raw": p, "w": _limpar(p), "seg": seg})
    for i, wd in enumerate(pal):
        if i + 1 < len(pal):
            wd["fim"] = max(min(wd["fim"], pal[i + 1]["t"]), wd["t"] + 0.06)
    return pal


def gerar_ass(palavras: list, total: float, titulo: str, ap: dict, modo: str, censura: dict, caminho: str,
              largura: int = 1080, altura: int = 1920, mostrar_legendas: bool = True,
              fim_legendas: float | None = None) -> None:
    """palavras: [(inicio, fim, palavra, indice_do_trecho)] já no tempo do vídeo final.
    ap: aparência (config.aparencia). fim_legendas: nada de legenda depois disso (tela final)."""
    W, H = largura, altura
    vertical = H > W
    tit, leg = ap["titulo"], ap["legenda"]
    escala_leg = leg.get("tamanho_pct", 100) / 100
    escala_tit = tit.get("tamanho_pct", 100) / 100
    fim_legendas = total if fim_legendas is None else fim_legendas
    pal = [w for w in _palavras_prontas(palavras, censura) if w["t"] < fim_legendas]
    for w in pal:
        w["fim"] = min(w["fim"], fim_legendas)

    if vertical:
        y_titulo = 960 if modo == "duplo" else int(H * tit.get("pos_y_pct", 17) / 100)
        y_leg = 1190 if modo == "duplo" else int(H * leg.get("pos_y_pct", 68) / 100)
        tam_leg, tam_tit = int(88 * escala_leg), int(72 * escala_tit)
    else:
        y_titulo = 150
        tam_leg, tam_tit = int(46 * escala_leg), int(60 * escala_tit)

    contorno = 8 if leg.get("contorno", True) else 0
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

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    marca = ap.get("marca_dagua", {})
    if marca.get("mostrar") and marca.get("texto"):
        txt = _esc(marca["texto"].upper())
        if vertical:   # meio da tela, abaixo do rosto e acima da legenda: fora das barras do app
            ev.append(f"Dialogue: 0,{_ts(0)},{_ts(total)},Marca,,0,0,0,,{{\\an5\\pos({W // 2},{int(H * 0.765)})}}{txt}")
        else:          # canto inferior direito, discreta
            ev.append(f"Dialogue: 0,{_ts(0)},{_ts(total)},Marca,,0,0,0,,"
                      f"{{\\an3\\pos({W - 40},{H - 30})\\fs28\\alpha&HA6&}}{txt}")

    if titulo and tit.get("mostrar", True):
        dur_tit = min(duracao_titulo([(w["t"], w["fim"], w["raw"], w["seg"]) for w in pal]), fim_legendas)
        larg_max = W * tit.get("largura_max_pct", 86) / 100 - 2 * 0.45 * tam_tit
        linhas = _quebrar_titulo(titulo.upper(), tam_tit, larg_max)
        if len(linhas) > 2 and vertical:          # gancho comprido: fonte um pouco menor em vez de 3 linhas
            tam_tit = int(tam_tit * 0.84)
            larg_max = W * tit.get("largura_max_pct", 86) / 100 - 2 * 0.45 * tam_tit
            linhas = _quebrar_titulo(titulo.upper(), tam_tit, larg_max)
        if linhas:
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
                          f"{{\\an5\\pos({cx:.0f},{y:.0f}){borda}{anim}{fade}}}{_esc(l)}")

    if mostrar_legendas and vertical:
        blocos = _blocos(pal, max_pal=int(leg.get("max_palavras", 3)), max_chars=16 if escala_leg >= 0.95 else 20)
        for bi, bl in enumerate(blocos):
            prox = blocos[bi + 1][0]["t"] if bi + 1 < len(blocos) else fim_legendas
            fim_bloco = prox if prox - bl[-1]["fim"] < 0.6 else min(bl[-1]["fim"] + 0.35, prox)
            for k, wd in enumerate(bl):
                fim_w = bl[k + 1]["t"] if k + 1 < len(bl) else fim_bloco
                if fim_w <= wd["t"]:
                    continue
                partes = [f"{{\\c&H{destaque}&}}{x['w']}{{\\c&H{branco}&}}" if j == k else x["w"]
                          for j, x in enumerate(bl)]
                pop = "\\fscx90\\fscy90\\t(0,90,\\fscx100\\fscy100)" if k == 0 else ""
                ev.append(f"Dialogue: 1,{_ts(wd['t'])},{_ts(fim_w)},Leg,,0,0,0,,"
                          f"{{\\an5\\pos({W // 2},{y_leg}){pop}}}{' '.join(partes)}")
    elif mostrar_legendas:
        for bi, bl in enumerate(_frases(pal)):
            ini, fim = bl[0]["t"], bl[-1]["fim"] + 0.3
            frases = _frases(pal)
            if bi + 1 < len(frases):
                fim = min(fim, frases[bi + 1][0]["t"])
            texto = _esc(" ".join(x["raw"] for x in bl))
            ev.append(f"Dialogue: 1,{_ts(ini)},{_ts(fim)},Frase,,0,0,0,,{_duas_linhas(texto)}")

    with open(caminho, "w", encoding="utf-8") as f:
        f.write(cab + "\n".join(ev) + "\n")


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
