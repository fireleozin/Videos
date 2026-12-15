"""Clonar voz com o modelo DE VERDADE (vários GB): só roda com CORTES_VOZ_PYTHON apontando para o Python de um
ambiente com o modelo instalado (ex.: dados/voz/motor/chatterbox/venv/Scripts/python.exe) e CORTES_VOZ_MOTOR
(chatterbox | qwen3). A referência é uma voz sintética do próprio FFmpeg (flite): nunca gravação de gente real."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PY = os.environ.get("CORTES_VOZ_PYTHON")
MOTOR = os.environ.get("CORTES_VOZ_MOTOR", "chatterbox")

pytestmark = pytest.mark.skipif(not PY or not Path(PY).exists(),
                                reason="sem modelo de voz instalado (defina CORTES_VOZ_PYTHON)")


def test_gera_fala_com_o_modelo(tmp_path):
    ref = tmp_path / "referencia.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "flite=text='hello my friend. today I drove all day and made some money. tomorrow I will work again'"
                    ":voice=slt", "-ar", "24000", "-ac", "1", str(ref)], check=True)
    pedido = tmp_path / "pedido.json"
    pedido.write_text(json.dumps({"motor": MOTOR, "acao": "gerar", "referencia": str(ref),
                                  "ref_texto": "hello my friend. today I drove all day and made some money.",
                                  "partes": ["Fala rapaziada, hoje fiz trezentos reais."], "saida": str(tmp_path)}),
                      encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "cortes_app" / "voz_motor.py"
    r = subprocess.run([PY, str(script), str(pedido)], capture_output=True, timeout=3600)
    saida = r.stdout.decode("utf-8", "replace")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-2000:]
    assert "FIM" in saida and (tmp_path / "parte_000.wav").stat().st_size > 20000
