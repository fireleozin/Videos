"""1.6.3: quem tem o FFmpeg "master" (N-xxxxx) passa para o estável 8.1; o estável não é baixado de novo."""
import os
import stat
import zipfile

import pytest

from cortes_app import instalador

pytestmark = pytest.mark.skipif(os.name == "nt", reason="usa scripts de shell no lugar do ffmpeg.exe")


def _exe(caminho, versao):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(f"#!/bin/sh\necho 'ffmpeg version {versao} Copyright'\n")
    caminho.chmod(caminho.stat().st_mode | stat.S_IEXEC)


def _zip_falso(versao):
    def baixar(url, destino, nome, mostrar=True):
        destino.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destino, "w") as z:
            info = zipfile.ZipInfo("ffmpeg-n8.1-latest-win64-gpl-8.1/bin/ffmpeg.exe")
            info.external_attr = 0o755 << 16
            z.writestr(info, f"#!/bin/sh\necho 'ffmpeg version {versao} Copyright'\n")
        return destino
    return baixar


def _versao(exe):
    import subprocess
    return subprocess.run([str(exe)], capture_output=True, text=True).stdout


def test_master_vira_estavel(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    monkeypatch.setattr(instalador, "_baixar", _zip_falso("n8.1.4"))
    instalador.ffmpeg(tmp_path)
    os.chmod(exe, 0o755)
    assert "n8.1.4" in _versao(exe)
    assert not (tmp_path / "ferramentas" / "ffmpeg_antigo").exists()
    assert not (tmp_path / "ferramentas" / "ffmpeg_novo").exists()


def test_estavel_nao_baixa_de_novo(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "n8.1.4")
    monkeypatch.setattr(instalador, "_baixar", lambda *a, **k: pytest.fail("não devia baixar"))
    instalador.ffmpeg(tmp_path)
    assert "n8.1.4" in _versao(exe)


def test_pacote_errado_mantem_o_antigo(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    monkeypatch.setattr(instalador, "_baixar", _zip_falso("N-999-gabc"))   # veio outro master: não troca
    with pytest.raises(RuntimeError):
        instalador.ffmpeg(tmp_path)
    assert "N-130073" in _versao(exe)
