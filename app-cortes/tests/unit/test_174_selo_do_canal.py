"""1.7.4 (crítico visual): o selo do canal sem foto mostrava a inicial num círculo ROXO, fora da paleta que a dona pediu."""
import colorsys

from PIL import Image

from cortes_app import telafinal


def test_selo_sem_foto_usa_o_coral_da_marca(app_isolado, tmp_path):
    png = telafinal.gerar_identidade({"identidade": {"nome": "Receitas da Ana", "arroba": "@receitas"}}, tmp_path / "selo.png")
    img = Image.open(png).convert("RGBA")
    assert img.getpixel((20, 48))[:3] == telafinal.CORAL == (255, 90, 54)      # dentro do círculo, longe da letra
    for _, (r, g, b, a) in img.getcolors(1 << 20):
        h, s, _v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        assert a < 40 or s < 0.25 or not 0.62 <= h <= 0.85, (r, g, b)          # nenhum azul arroxeado nem roxo
