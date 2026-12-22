"""Bipe na narração gravada do projeto (destaq/bipe_narracao.py)."""
import subprocess

import numpy as np
import pytest

from cortes_app import midia
from cortes_app.destaq import bipe_narracao as B

FALA = [[0.5, 0.9, "que", 1], [1.0, 1.5, "caralho", 1], [2.0, 2.4, "mano", 1]]


def test_so_palavrao_e_so_com_o_bipe_ligado():
    assert B.faixas(FALA, {"bipe_palavrao": True}) == [(0.98, 1.52)]
    assert B.faixas(FALA, {}) == [] and B.faixas([], {"bipe_palavrao": True}) == []


@pytest.mark.parametrize("ext", [".wav", ".m4a"])
def test_voz_some_e_o_bipe_entra(app_isolado, tmp_path, ext):
    pasta = tmp_path / "gravação é minha"
    pasta.mkdir()
    voz, novo = pasta / "voz.wav", pasta / f"protegida{ext}"
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:r=44100:d=3", "-af", "volume=6dB", str(voz)], check=True)
    B.bipar(voz, [(0.98, 1.52)], novo)
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(novo), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True,
                         check=True).stdout
    x = np.frombuffer(cru, np.float32)
    assert len(x) / 48000 == pytest.approx(3.0, abs=0.05)

    def nivel(a, b, f):
        t = x[int(a * 48000):int(b * 48000)]
        return 2 * abs(np.mean(t * np.exp(-2j * np.pi * f * np.arange(len(t)) / 48000)))
    assert nivel(1.0, 1.5, 220) < 0.002 and nivel(1.0, 1.5, 1000) > 0.08
    assert nivel(0.2, 0.9, 220) > 0.2 and nivel(1.6, 2.8, 1000) < 0.002
    assert sorted(p.name for p in pasta.iterdir()) == sorted(["voz.wav", novo.name])


def test_sem_faixa_ou_arquivo_ruim_da_erro_sem_deixar_sobra(app_isolado, tmp_path):
    with pytest.raises(ValueError):
        B.bipar(tmp_path / "x.wav", [], tmp_path / "y.wav")
    (tmp_path / "ruim.wav").write_bytes(b"nada")
    with pytest.raises(Exception):
        B.bipar(tmp_path / "ruim.wav", [(0, 1)], tmp_path / "y.wav")
    assert [p.name for p in tmp_path.glob("y*")] == []


def test_dado_pessoal_sai_com_bipe_mesmo_com_o_bipe_de_palavrao_desligado():
    ws = [[k * 0.5, k * 0.5 + 0.4, p, 1] for k, p in enumerate("me liga no 11 98765-4321 mano".split())]
    fx = B.faixas(ws, {"bipe_palavrao": False})
    assert len(fx) == 1 and fx[0][0] <= 1.5 and fx[0][1] >= 2.4 and fx[0][1] < 2.6
