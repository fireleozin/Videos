"""Gera as amostras de pop-up da tela Estilo dos vídeos (web/public/popups/neutro/*.jpg) com o MESMO desenho do motor
(legendas._desenho_popup + libass), para canal que não é de motorista: sem rótulo de corrida e sem "+" de ganho.

    python scripts/gerar_amostras_popup.py          (precisa do FFmpeg com libass; rode dentro de app-cortes/)

As de motorista ficam em web/public/popups/*.jpg e não são tocadas (só o fundo liso delas é reaproveitado). Só saem as
amostras que mudam no canal neutro: Cartão e Etiqueta. Nada de mídia real: o fundo é um degradê."""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
from cortes_app import efeitos, legendas, midia  # noqa: E402

L, A, K = 390, 180, 3           # tamanho da amostra e quanto maior é desenhada (depois reduz: borda lisa)
PASTA = APP / "web" / "public" / "popups"
FALA = [[0.0, 0.3, "deu", 0.9], [0.4, 0.7, "340", 0.9], [0.8, 1.1, "reais", 0.9]]


def fundo() -> Image.Image:
    """O degradê das amostras: o da "vidro" (o menor pop-up), com o meio refeito pela média dos lados."""
    im = np.asarray(Image.open(PASTA / "vidro.jpg").convert("RGB"), dtype=np.float64)
    x0, x1, y0, y1 = 86, 304, 38, 134                      # onde está o pop-up (e a sombra dele)
    fx = np.linspace(0, 1, x1 - x0)[None, :, None]
    fy = np.linspace(0, 1, y1 - y0)[:, None, None]
    lados = im[y0:y1, x0 - 1][:, None] * (1 - fx) + im[y0:y1, x1][:, None] * fx
    pontas = im[y0 - 1, x0:x1][None] * (1 - fy) + im[y1, x0:x1][None] * fy
    im[y0:y1, x0:x1] = (lados + pontas) / 2
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).resize((L * K, A * K), Image.LANCZOS)


def amostra(estilo: str, saida: Path) -> None:
    W, H, tam = L * K, A * K, 144
    rotulo, ganho = efeitos.rotulo_dinheiro(FALA, 0.4, motorista=False)
    texto = efeitos.achar_dinheiro(FALA)[0][1]
    if estilo == "etiqueta" and ganho:
        texto = "+" + texto
    if estilo == "card":
        texto += ",00"
    bw, bh = legendas._medidas_popup(estilo, texto, rotulo, tam)
    ev = legendas._desenho_popup(estilo, texto, rotulo, W / 2, H / 2, bw, bh, tam, 0.0, 1.8, "")
    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2",
           "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
           "MarginR, MarginV, Encoding",
           f"Style: Pop,{legendas.FONTE},{tam},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1",
           f"Style: Caixa,{legendas.FONTE},{tam},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1",
           "", "[Events]",
           "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text", *ev]
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "p.ass").write_text("\n".join(ass), encoding="utf-8")
        fundo().save(t / "f.png")
        subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-loop", "1", "-t", "1.5", "-r", "30", "-i", "f.png",
                        "-vf", f"ass=p.ass:fontsdir={(APP / 'fontes').as_posix()}", "-ss", "0.8", "-frames:v", "1", "o.png"],
                       cwd=t, check=True)
        saida.parent.mkdir(parents=True, exist_ok=True)
        Image.open(t / "o.png").convert("RGB").resize((L, A), Image.LANCZOS).save(saida, quality=88, optimize=True)


if __name__ == "__main__":
    for e in ("card", "etiqueta"):
        amostra(e, PASTA / "neutro" / f"{e}.jpg")
        print(PASTA / "neutro" / f"{e}.jpg")
