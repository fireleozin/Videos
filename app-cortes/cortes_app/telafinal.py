"""Tela final (curte + segue). Usa marca/tela_final.png se existir; senão gera uma a partir da configuração."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import canais, config

W, H = 1080, 1920
CORAL = (255, 90, 54)          # #ff5a36, a cor da marca do app (LogoDestaq.tsx)
GRAFITE = (21, 21, 23)         # #151517, o fundo do ícone do app


def _fonte(tam: int, italico: bool = False):
    nome = "Inter-BlackItalic.otf" if italico else "Inter-Black.otf"
    return ImageFont.truetype(str(config.FONTES / nome), tam)


def _texto_centro(d, y, texto, fonte, cor, contorno=0, cor_contorno=(20, 6, 40)):
    larg = d.textlength(texto, font=fonte)
    d.text(((W - larg) / 2, y), texto, font=fonte, fill=cor,
           stroke_width=contorno, stroke_fill=cor_contorno)


def caminho_tela_final(cfg: dict) -> tuple:
    """(arquivo, sobreposicao). Com marca/tela_final.png, usa a imagem inteira da usuária (sobreposicao=False).
    Sem ela, gera só os elementos (transparente) para ficarem por cima do último quadro desfocado."""
    custom = config.MARCA / "tela_final.png"
    if custom.exists():
        return custom, False
    gerada = config.DADOS / "tela_final_sobreposicao.png"
    gerar_sobreposicao(cfg, gerada)
    return gerada, True


def _avatar(r: int):
    av = next((p for p in (config.MARCA / "avatar.png", config.MARCA / "avatar.jpg") if p.exists()), None)
    if not av:
        return None
    a = Image.open(av).convert("RGBA")
    lado = min(a.size)
    a = a.crop(((a.width - lado) // 2, (a.height - lado) // 2,
                (a.width + lado) // 2, (a.height + lado) // 2)).resize((2 * r, 2 * r), Image.LANCZOS)
    m = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(m).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
    a.putalpha(m)
    return a


def _botoes(img, d, y_base: int, destaque=(255, 60, 120), escuro=(26, 5, 51)):
    for i, (rotulo, fundo, cor_txt) in enumerate([("CURTE", destaque, (255, 255, 255)),
                                                   ("SEGUE", (255, 255, 255), escuro)]):
        y0 = y_base + i * 170
        sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sombra).rounded_rectangle([262, y0 + 14, 818, y0 + 154], radius=70, fill=(0, 0, 0, 120))
        img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(14)))
        d.rounded_rectangle([250, y0, 830, y0 + 140], radius=70, fill=fundo)
        f = _fonte(62)
        larg = d.textlength(rotulo, font=f)
        d.text(((W - larg) / 2 + 30, y0 + 32), rotulo, font=f, fill=cor_txt)
        ix, iy = int((W - larg) / 2 - 48), y0 + 70
        if rotulo == "CURTE":
            d.ellipse([ix - 30, iy - 28, ix, iy + 2], fill=cor_txt)
            d.ellipse([ix - 2, iy - 28, ix + 28, iy + 2], fill=cor_txt)
            d.polygon([(ix - 30, iy - 9), (ix + 28, iy - 9), (ix - 1, iy + 28)], fill=cor_txt)
        else:
            d.rectangle([ix - 30, iy - 7, ix + 30, iy + 7], fill=destaque)
            d.rectangle([ix - 7, iy - 30, ix + 7, iy + 30], fill=destaque)


def _nome_no_circulo(d, nome: str, cx: int, cy: int, r: int) -> None:
    """1.7.4: o nome do canal agora vem preenchido, e um nome comprido saía cortado ("RECEITAS DA") ou por cima da borda
    ("MARINA"). Aqui ele quebra em até 4 linhas, na maior letra em que todas cabem dentro do círculo."""
    for tam in range(100, 13, -2):
        f, linhas = _fonte(tam, True), []
        for w in nome.split():
            junto = f"{linhas[-1]} {w}" if linhas else w
            if linhas and d.textlength(junto, font=f) <= 1.7 * r:
                linhas[-1] = junto
            else:
                linhas.append(w)
        passo, topo = tam * 1.12, cy - len(linhas) * tam * 0.56
        longe = [max(abs(topo + i * passo - cy), abs(topo + (i + 1) * passo - cy)) for i in range(len(linhas))]
        if len(linhas) <= 4 and all(y < r - 26 and d.textlength(t, font=f) / 2 <= ((r - 26) ** 2 - y * y) ** 0.5
                                    for t, y in zip(linhas, longe)):
            break
    for i, t in enumerate(linhas):
        d.text((cx, topo + (i + 0.5) * passo), t, font=f, fill=(255, 255, 255), anchor="mm")


def gerar_sobreposicao(cfg: dict, saida: Path) -> Path:
    """Elementos da tela final em PNG transparente: avatar, chamada, botões e @. Fora do canal de motorista, nas cores da
    marca (grafite e coral)."""
    motorista = canais.eh_motorista(cfg, cfg.get("canal"))
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy, r = W // 2, 600, 190
    av = _avatar(r)
    if av is not None:
        img.alpha_composite(av, (cx - r, cy - r))
    else:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(25, 10, 50, 255) if motorista else GRAFITE + (255,))
        nome = (cfg.get("nome_canal") or "").upper()
        if not motorista:
            _nome_no_circulo(d, nome, cx, cy, r)
        else:
            nome = nome[:12]
            f = _fonte(100 if len(nome) <= 6 else 58, True)
            larg = d.textlength(nome, font=f)
            d.text((cx - larg / 2, cy - (60 if len(nome) <= 6 else 36)), nome, font=f, fill=(255, 255, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255), width=9)
    contorno = (20, 6, 40) if motorista else GRAFITE
    _texto_centro(d, 840, "GOSTOU DO CORTE?", _fonte(88, True), (255, 255, 255), 8, contorno)
    _botoes(img, d, 990, *(() if motorista else (CORAL, GRAFITE)))
    _texto_centro(d, 1360, cfg.get("arroba") or "", _fonte(68), (255, 255, 255), 6, contorno)
    saida.parent.mkdir(parents=True, exist_ok=True)
    img.save(saida)
    return saida


def gerar_identidade(ap: dict, saida: Path, largura: int = 1080) -> Path | None:
    """Selo do canal (avatar redondo + nome + @) em PNG transparente, para aparecer no vídeo."""
    ident = ap.get("identidade", {})
    nome, arroba = (ident.get("nome") or "").strip(), (ident.get("arroba") or "").strip()
    if not (nome or arroba):
        return None
    r = 38
    f1, f2 = _fonte(38), ImageFont.truetype(str(config.FONTES / "Inter-Bold.otf"), 30)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    larg_txt = max(tmp.textlength(nome, font=f1), tmp.textlength(arroba, font=f2))
    w, h = int(2 * r + 28 + larg_txt + 34), 2 * r + 20
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=(0, 0, 0, 150))
    av = _avatar(r)
    if av is not None:
        img.alpha_composite(av, (10, 10))
    else:
        d.ellipse([10, 10, 10 + 2 * r, 10 + 2 * r], fill=CORAL + (255,))      # 1.7.4: sem foto, a cor da marca (era roxo)
        ini = (nome or arroba.lstrip("@"))[:1].upper()
        fi = _fonte(40)
        d.text((10 + r - d.textlength(ini, font=fi) / 2, 10 + r - 26), ini, font=fi, fill=(255, 255, 255))
    x = 2 * r + 30
    d.text((x, 12 if arroba else 26), nome, font=f1, fill=(255, 255, 255))
    if arroba:
        d.text((x, 54), arroba, font=f2, fill=(220, 220, 220))
    saida.parent.mkdir(parents=True, exist_ok=True)
    img.save(saida)
    return saida


def gerar(cfg: dict, saida: Path) -> Path:
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    # fundo em degradê (noite -> pôr do sol)
    topo, meio, base = (12, 6, 38), (70, 20, 95), (255, 110, 80)
    for y in range(H):
        f = y / H
        if f < 0.6:
            k = f / 0.6
            c = tuple(int(topo[i] + (meio[i] - topo[i]) * k) for i in range(3))
        else:
            k = (f - 0.6) / 0.4
            c = tuple(int(meio[i] + (base[i] - meio[i]) * k) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)

    # avatar do canal (marca/avatar.png ou .jpg), recortado em círculo
    cx, cy, r = W // 2, 560, 230
    av = next((p for p in (config.MARCA / "avatar.png", config.MARCA / "avatar.jpg") if p.exists()), None)
    brilho = Image.new("L", (W, H), 0)
    ImageDraw.Draw(brilho).ellipse([cx - r - 30, cy - r - 30, cx + r + 30, cy + r + 30], fill=200)
    img.paste((255, 80, 200), mask=brilho.filter(ImageFilter.GaussianBlur(28)))
    d = ImageDraw.Draw(img)
    if av:
        a = Image.open(av).convert("RGB")
        lado = min(a.size)
        a = a.crop(((a.width - lado) // 2, (a.height - lado) // 2,
                    (a.width + lado) // 2, (a.height + lado) // 2)).resize((2 * r, 2 * r))
        m = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(m).ellipse([0, 0, 2 * r, 2 * r], fill=255)
        img.paste(a, (cx - r, cy - r), m)
    else:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(25, 10, 50))
        nome = (cfg.get("nome_canal") or "").upper()
        f = _fonte(110 if len(nome) <= 6 else 70, True)
        larg = d.textlength(nome, font=f)
        d.text((cx - larg / 2, cy - 60), nome, font=f, fill=(255, 255, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255), width=10)
    d.ellipse([cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14], outline=(255, 80, 200), width=8)

    _texto_centro(d, 860, "GOSTOU DO CORTE?", _fonte(92, True), (255, 255, 255), 8)
    # botões empilhados no centro (fora da área coberta pelos botões do TikTok/Reels)
    for i, (rotulo, fundo, cor_txt) in enumerate([("CURTE", (255, 60, 120), (255, 255, 255)),
                                                   ("SEGUE", (255, 255, 255), (26, 5, 51))]):
        y0 = 1010 + i * 180
        d.rounded_rectangle([250, y0, 830, y0 + 150], radius=75, fill=fundo)
        f = _fonte(66)
        larg = d.textlength(rotulo, font=f)
        d.text(((W - larg) / 2 + 30, y0 + 34), rotulo, font=f, fill=cor_txt)
        icone_x, icone_y = int((W - larg) / 2 - 50), y0 + 75
        if rotulo == "CURTE":
            d.ellipse([icone_x - 32, icone_y - 30, icone_x, icone_y + 2], fill=cor_txt)
            d.ellipse([icone_x - 2, icone_y - 30, icone_x + 30, icone_y + 2], fill=cor_txt)
            d.polygon([(icone_x - 32, icone_y - 10), (icone_x + 30, icone_y - 10), (icone_x - 1, icone_y + 30)], fill=cor_txt)
        else:
            d.rectangle([icone_x - 32, icone_y - 7, icone_x + 32, icone_y + 7], fill=(255, 60, 120))
            d.rectangle([icone_x - 7, icone_y - 32, icone_x + 7, icone_y + 32], fill=(255, 60, 120))
    _texto_centro(d, 1400, cfg.get("arroba") or "", _fonte(72), (255, 255, 255), 6)
    _texto_centro(d, 1500, "CORTE NOVO TODO DIA", _fonte(44), (255, 224, 243), 5)
    saida.parent.mkdir(parents=True, exist_ok=True)
    img.save(saida)
    return saida
