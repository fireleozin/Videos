"""Crítico de qualidade do vídeo final: checagens técnicas + avaliação visual pelo Claude."""
import base64
import re
import subprocess
import tempfile
from pathlib import Path

from . import config, midia
from .selecionar import chamar_claude

SCHEMA_VISUAL = {
    "type": "object", "additionalProperties": False, "required": ["nota", "aprovado", "problemas"],
    "properties": {"nota": {"type": "integer"}, "aprovado": {"type": "boolean"},
                   "problemas": {"type": "array", "items": {"type": "string"}}},
}

CRITICO_VISUAL = """Você é o crítico de qualidade visual de vídeos para TikTok/Reels/Shorts/YouTube.
Você recebe um mosaico de quadros tirados ao longo do vídeo final, em ordem (esquerda->direita, cima->baixo).
Avalie com rigor e aponte só problemas reais e visíveis:
- rosto cortado pela borda ou enquadramento que perde a pessoa que fala;
- legenda ou texto em cima do rosto, ilegível, cortado na borda ou fora da área segura
  (nos verticais, a faixa de baixo e a direita ficam cobertas pelos botões do app);
- quadro preto, congelado, muito escuro ou borrado sem motivo;
- marca d'água ou texto atrapalhando;
- estética geral: o vídeo parece profissional e agradável de assistir?
"nota" 0-100; "aprovado" = pode publicar sem retoque; "problemas" = frases curtas e acionáveis (pode ser vazio)."""


def checagens_tecnicas(arq: str, duracao_esperada: float | None = None, ignorar_final: float = 0.0) -> list:
    """Problemas objetivos: tela preta, silêncio longo, duração fora do esperado.
    ignorar_final: segundos do fim que não entram (a tela final é silenciosa de propósito)."""
    problemas = []
    real = midia.info(arq).duracao
    limite = ["-t", f"{max(real - ignorar_final, 1):.2f}"] if ignorar_final else []
    r = subprocess.run([midia.FFMPEG, "-v", "info"] + limite + ["-i", arq, "-vf", "blackdetect=d=0.7:pix_th=0.08",
                        "-af", "silencedetect=n=-45dB:d=2.5", "-f", "null", "-"],
                       capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log = r.stderr.decode("utf-8", "replace")
    pretos = re.findall(r"black_start:([\d.]+)", log)
    if pretos:
        problemas.append(f"Tela preta em {len(pretos)} ponto(s) (ex.: {float(pretos[0]):.1f}s)")
    silencios = re.findall(r"silence_start: ([\d.]+)", log)
    if silencios:
        problemas.append(f"Silêncio longo em {len(silencios)} ponto(s) (ex.: {float(silencios[0]):.1f}s)")
    if duracao_esperada:
        if abs(real - duracao_esperada) > 1.5:
            problemas.append(f"Duração {real:.0f}s diferente do esperado ({duracao_esperada:.0f}s)")
    return problemas


def avaliar_visual(arq: str, cfg: dict, ignorar_final: float = 2.0) -> dict:
    inf = midia.info(arq)
    util = max(inf.duracao - ignorar_final, 1.0)
    vertical = inf.altura > inf.largura
    larg = 216 if vertical else 384
    pasta_tmp = config.DADOS / "tmp"            # Regra 0: temporários na pasta do app (D:), nunca no TEMP do C:
    pasta_tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(pasta_tmp)) as tmp:
        mosaico = Path(tmp) / "mosaico.jpg"
        midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-i", arq, "-t", f"{util:.2f}",
                     "-vf", f"fps=8/{util:.2f},scale={larg}:-2,tile=4x2", "-frames:v", "1", "-q:v", "3", str(mosaico)])
        img = base64.standard_b64encode(mosaico.read_bytes()).decode()
    pedido = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img}},
              {"type": "text", "text": f"Vídeo {'vertical 9:16' if vertical else 'horizontal 16:9'}, "
                                       f"{inf.duracao:.0f}s. Avalie."}]
    return chamar_claude(dict(cfg, esforco="medium"), CRITICO_VISUAL, pedido, SCHEMA_VISUAL, max_tokens=4000)


def avaliar(arq: str, cfg: dict, duracao_esperada: float | None = None, ignorar_final: float = 0.0) -> dict:
    res = {"tecnico": checagens_tecnicas(arq, duracao_esperada, ignorar_final)}
    if cfg.get("critico_visual", True) and cfg.get("acesso_claude", "assinatura") != "offline":
        try:
            res["visual"] = avaliar_visual(arq, cfg, ignorar_final or 0.5)
        except Exception as e:   # a crítica nunca impede a entrega
            res["visual"] = {"nota": None, "aprovado": None, "problemas": [f"Crítico visual indisponível: {e}"]}
    return res
