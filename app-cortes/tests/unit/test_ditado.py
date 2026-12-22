"""O "Pedido para este vídeo" falado: o som chega ao modelo já lido pelo FFmpeg do app, sem passar pelo PyAV."""
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from cortes_app import ditado, midia, transcrever


def test_o_modelo_recebe_o_som_e_nao_o_arquivo(monkeypatch, tmp_path):
    arq = tmp_path / "pedido.wav"
    subprocess.run([midia.FFMPEG, "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=2", str(arq)], check=True)
    visto = {}

    def transcribe(som, **k):
        visto["som"] = som
        return [SimpleNamespace(text=" corta a parte do posto ")], SimpleNamespace(duration=2.0)
    monkeypatch.setattr(transcrever, "_carregar_modelo", lambda *a, **k: SimpleNamespace(transcribe=transcribe))
    assert ditado.transcrever_bytes(arq.read_bytes(), ".wav") == "corta a parte do posto"
    assert isinstance(visto["som"], np.ndarray) and visto["som"].dtype == np.float32 and abs(len(visto["som"]) - 32000) < 400


def test_a_biblioteca_que_quebra_o_ditado_fica_de_fora():
    req = (Path(__file__).resolve().parents[2] / "requirements.txt").read_text(encoding="utf-8")
    assert "\nav<19" in req
