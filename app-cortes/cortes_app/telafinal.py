"""Tela final (curte + segue). Usa marca/tela_final.png se existir; senão gera uma a partir da configuração."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config

W, H = 1080, 1920


def _fonte(tam: int, italico: bool = False):
    nome = "Inter-BlackItalic.otf" if italico else "Inter-Black.otf"
    return ImageFont.truetype(str(config.FONTES / nome), tam)


def _texto_centro(d, y, texto, fonte, cor, contorno=0, cor_contorno=(20, 6, 40)):
    larg = d.textlength(texto, font=fonte)
    d.text(((W - larg) / 2, y), texto, font=fonte, fill=cor,
           stroke_width=contorno, stroke_fill=cor_contorno)


def caminho_tela_final(cfg: dict) -> Path:
    custom = config.MARCA / "tela_final.png"
    if custom.exists():
        return custom
    gerada = config.DADOS / "tela_final_gerada.png"
    gerar(cfg, gerada)
    return gerada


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
