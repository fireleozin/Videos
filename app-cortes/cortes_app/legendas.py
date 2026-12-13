"""Gera o arquivo de legendas .ass (título-gancho, legendas palavra a palavra e marca d'água)."""
import re

FONTE = "Inter Black"


def _ts(t: float) -> str:
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _cor_ass(hex_rgb: str) -> str:
    h = hex_rgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{b}{g}{r}&".upper()


def censurar(palavra: str, mapa: dict) -> str:
    m = re.match(r"^([^\wÀ-ú]*)([\wÀ-ú-]+)(.*)$", palavra)
    if not m:
        return palavra
    pre, nucleo, pos = m.groups()
    rep = mapa.get(nucleo.lower())
    if rep:
        nucleo = rep.capitalize() if nucleo[0].isupper() else rep
    return pre + nucleo + pos


def _limpar(p: str) -> str:
    return re.sub(r"[.,;:]+$", "", p.upper())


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


def gerar_ass(palavras: list, total: float, titulo: str, marca: str, modo: str,
              cor_destaque: str, censura: dict, caminho: str, dur_titulo: float = 3.2,
              largura: int = 1080, altura: int = 1920, mostrar_legendas: bool = True) -> None:
    """palavras: [(inicio, fim, palavra, indice_do_trecho)] já no tempo do corte."""
    W, H = largura, altura
    if H > W:   # vertical
        y_titulo, y_leg = (960, 1190) if modo == "duplo" else (330, 1390)
        tam_leg, tam_tit, tam_marca = 88, 72, 54
    else:       # horizontal (YouTube): legenda embaixo, menor
        y_titulo, y_leg = 140, H - 150
        tam_leg, tam_tit, tam_marca = 70, 64, 40
    pal = []
    for a, b, p, seg in sorted(palavras):
        p = censurar(p, censura)
        pal.append({"t": a, "fim": b, "raw": p, "w": _limpar(p), "seg": seg})
    for i, wd in enumerate(pal):
        if i + 1 < len(pal):
            wd["fim"] = max(min(wd["fim"], pal[i + 1]["t"]), wd["t"] + 0.06)

    destaque = _cor_ass(cor_destaque)
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Leg,{FONTE},{tam_leg},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,1,0,1,7,4,5,40,40,0,1
Style: Tit,{FONTE},{tam_tit},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,1,0,3,18,0,5,60,60,0,1
Style: Marca,{FONTE},{tam_marca},&H9CFFFFFF,&H9CFFFFFF,&HC8000000,&HFF000000,-1,-1,0,0,100,100,4,0,1,2,0,8,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    if marca:
        ev.append(f"Dialogue: 0,{_ts(0)},{_ts(total + 1)},Marca,,0,0,0,,{{\\an8\\pos({W // 2},34)}}{marca.upper()}")
    if titulo:
        t = titulo.upper().replace("\n", "\\N")
        ev.append(f"Dialogue: 5,{_ts(0)},{_ts(dur_titulo)},Tit,,0,0,0,,"
                  f"{{\\an5\\pos({W // 2},{y_titulo})\\3c&H000000&\\fscx80\\fscy80"
                  f"\\t(0,120,\\fscx104\\fscy104)\\t(120,220,\\fscx100\\fscy100)\\fad(0,250)}}{t}")
    blocos = _blocos(pal) if mostrar_legendas else []
    for bi, bl in enumerate(blocos):
        prox = blocos[bi + 1][0]["t"] if bi + 1 < len(blocos) else total
        fim_bloco = prox if prox - bl[-1]["fim"] < 0.6 else min(bl[-1]["fim"] + 0.35, prox)
        for k, wd in enumerate(bl):
            fim_w = bl[k + 1]["t"] if k + 1 < len(bl) else fim_bloco
            if fim_w <= wd["t"]:
                continue
            partes = [f"{{\\c{destaque}\\fscx112\\fscy112}}{x['w']}{{\\c&HFFFFFF&\\fscx100\\fscy100}}"
                      if j == k else x["w"] for j, x in enumerate(bl)]
            pop = "\\fscx90\\fscy90\\t(0,80,\\fscx100\\fscy100)" if k == 0 else ""
            ev.append(f"Dialogue: 1,{_ts(wd['t'])},{_ts(fim_w)},Leg,,0,0,0,,"
                      f"{{\\an5\\pos({W // 2},{y_leg}){pop}}}{' '.join(partes)}")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(cab + "\n".join(ev) + "\n")
