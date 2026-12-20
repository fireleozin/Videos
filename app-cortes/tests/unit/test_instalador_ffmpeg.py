"""FFmpeg do instalador.
1.6.3: quem tem o "master" (N-xxxxx) passa para o estável 8.1; um 8.1 (qualquer build) não é baixado de novo; o
pacote é EXATO (tag datada do FFmpeg-Builds + SHA-256) e o que não bate é apagado sem ser aberto."""
import hashlib
import io
import os
import re
import stat
import urllib.error
import zipfile

import pytest

from cortes_app import instalador

pytestmark = pytest.mark.skipif(os.name == "nt", reason="usa scripts de shell no lugar do ffmpeg.exe")


def _exe(caminho, versao):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(f"#!/bin/sh\necho 'ffmpeg version {versao} Copyright'\n")
    caminho.chmod(caminho.stat().st_mode | stat.S_IEXEC)


def _zip_bytes(versao, nomes=("ffmpeg.exe", "ffprobe.exe", "ffplay.exe")):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nome in nomes:
            info = zipfile.ZipInfo(f"ffmpeg-n8.1.4-43-gfc652537fd-win64-gpl-8.1/bin/{nome}")
            info.external_attr = 0o755 << 16
            z.writestr(info, f"#!/bin/sh\necho 'ffmpeg version {versao} Copyright'\n")
    return buf.getvalue()


def _site(monkeypatch, respostas):
    """respostas: url -> bytes do zip, ou um código HTTP (int). Devolve a lista de urls pedidas."""
    pedidas = []

    def baixar(url, destino, nome, mostrar=True):
        pedidas.append(url)
        r = respostas[url]
        if isinstance(r, int):
            raise urllib.error.HTTPError(url, r, "erro", {}, None)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(r)
        return destino
    monkeypatch.setattr(instalador, "_baixar", baixar)
    return pedidas


def _fixar(monkeypatch, *pacotes):
    """pacotes: (url, bytes que o pacote certo tem)."""
    monkeypatch.setattr(instalador, "FFMPEG_PACOTES",
                        tuple((u, hashlib.sha256(b).hexdigest()) for u, b in pacotes))


def _versao(exe):
    import subprocess
    return subprocess.run([str(exe)], capture_output=True, text=True).stdout


def test_master_vira_estavel(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    z = _zip_bytes("n8.1.4-43-gfc652537fd-20261220")
    _fixar(monkeypatch, ("u1", z))
    _site(monkeypatch, {"u1": z})
    instalador.ffmpeg(tmp_path)
    assert "n8.1.4" in _versao(exe)
    assert (exe.parent / "ffprobe.exe").exists()
    assert not (exe.parent / "ffplay.exe").exists()          # o app não usa: não ocupa 170 MB
    assert not (tmp_path / "ferramentas" / "ffmpeg_antigo").exists()
    assert not (tmp_path / "ferramentas" / "ffmpeg_novo").exists()
    assert not (tmp_path / "tmp" / "ffmpeg.zip").exists()


@pytest.mark.parametrize("versao", ["n8.1.4", "n8.1.3-1018-g945159fc5b-20261130", "8.1.2", "n7.1.1"])
def test_versao_de_lancamento_nao_baixa_de_novo(tmp_path, monkeypatch, versao):
    """Um 8.1 diferente do fixado (ou outro lançamento) fica: só o master é trocado."""
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, versao)
    monkeypatch.setattr(instalador, "_baixar", lambda *a, **k: pytest.fail("não devia baixar"))
    instalador.ffmpeg(tmp_path)
    assert versao in _versao(exe)


def test_ffmpeg_que_nao_abre_nao_e_trocado(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"MZ nao roda aqui")
    monkeypatch.setattr(instalador, "_baixar", lambda *a, **k: pytest.fail("não devia baixar"))
    instalador.ffmpeg(tmp_path)


def test_instalacao_nova(tmp_path, monkeypatch):
    z = _zip_bytes("n8.1.4-43-gfc652537fd-20261220")
    _fixar(monkeypatch, ("u1", z))
    _site(monkeypatch, {"u1": z})
    instalador.ffmpeg(tmp_path)
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    assert "n8.1.4" in _versao(exe)
    assert not (tmp_path / "ferramentas" / "ffmpeg_novo").exists()


def test_sha_errado_apaga_e_avisa_sem_mexer_no_antigo(tmp_path, monkeypatch, capsys):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    certo, adulterado = _zip_bytes("n8.1.4"), _zip_bytes("n8.1.4 mexido")
    _fixar(monkeypatch, ("u1", certo))
    _site(monkeypatch, {"u1": adulterado})
    with pytest.raises(RuntimeError, match="diferente do esperado"):
        instalador.ffmpeg(tmp_path)
    assert "N-130073" in _versao(exe)
    assert not (tmp_path / "tmp" / "ffmpeg.zip").exists()        # apagado, nunca aberto
    assert not (tmp_path / "ferramentas" / "ffmpeg_novo").exists()
    assert "apagado" in capsys.readouterr().out


def test_sha_errado_tenta_o_proximo_endereco(tmp_path, monkeypatch):
    z1, z2 = _zip_bytes("n8.1.4-43"), _zip_bytes("n8.1.3-1018")
    _fixar(monkeypatch, ("u1", z1), ("u2", z2))
    pedidas = _site(monkeypatch, {"u1": b"lixo de download cortado", "u2": z2})
    instalador.ffmpeg(tmp_path)
    assert pedidas == ["u1", "u2"]
    assert "n8.1.3-1018" in _versao(tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe")


def test_build_diario_apagado_do_site_usa_o_do_fim_do_mes(tmp_path, monkeypatch):
    z2 = _zip_bytes("n8.1.3-1018")
    _fixar(monkeypatch, ("u1", b"qualquer"), ("u2", z2))
    pedidas = _site(monkeypatch, {"u1": 404, "u2": z2})
    instalador.ffmpeg(tmp_path)
    assert pedidas == ["u1", "u2"]


def test_todos_fora_do_ar_mensagem_clara(tmp_path, monkeypatch):
    _fixar(monkeypatch, ("u1", b"a"), ("u2", b"b"))
    _site(monkeypatch, {"u1": 404, "u2": 404})
    with pytest.raises(RuntimeError, match="saiu do site"):
        instalador.ffmpeg(tmp_path)


def test_outro_erro_de_internet_nao_pula_para_o_proximo(tmp_path, monkeypatch):
    _fixar(monkeypatch, ("u1", b"a"), ("u2", b"b"))
    pedidas = _site(monkeypatch, {"u1": 503, "u2": b"b"})
    with pytest.raises(urllib.error.HTTPError):
        instalador.ffmpeg(tmp_path)
    assert pedidas == ["u1"]


def test_pacote_sem_ffprobe_mantem_o_antigo(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    z = _zip_bytes("n8.1.4", nomes=("ffmpeg.exe",))
    _fixar(monkeypatch, ("u1", z))
    _site(monkeypatch, {"u1": z})
    with pytest.raises(RuntimeError, match="ffprobe"):
        instalador.ffmpeg(tmp_path)
    assert "N-130073" in _versao(exe)


def test_pacote_master_fixado_por_engano_mantem_o_antigo(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    z = _zip_bytes("N-999-gabc")
    _fixar(monkeypatch, ("u1", z))
    _site(monkeypatch, {"u1": z})
    with pytest.raises(RuntimeError):
        instalador.ffmpeg(tmp_path)
    assert "N-130073" in _versao(exe)


def test_pacotes_fixados_sao_exatos():
    """Tag datada (nunca "latest"), ramo 8.1 e SHA-256 completo em cada endereço."""
    assert len(instalador.FFMPEG_PACOTES) >= 1
    for url, sha in instalador.FFMPEG_PACOTES:
        assert re.fullmatch(r"https://github\.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/"
                            r"autobuild-\d{4}-\d\d-\d\d-\d\d-\d\d/ffmpeg-n8\.1\.\d+-\d+-g[0-9a-f]+-win64-gpl-8\.1\.zip",
                            url), url
        assert re.fullmatch(r"[0-9a-f]{64}", sha)
    assert "latest" not in instalador.FFMPEG_ZIP


# ---------------------------------------------------------------- 1.6.3: antivírus segurando a pasta
def _antivirus(monkeypatch, falhas: int, erro=PermissionError):
    """As `falhas` primeiras renomeações de pasta levantam `erro` (o Defender examinando o ffmpeg.exe novo)."""
    from pathlib import Path
    real = Path.replace
    conta = {"n": 0}

    def replace(self, alvo):
        conta["n"] += 1
        if conta["n"] <= falhas:
            raise erro(13, "Acesso negado", str(self))
        return real(self, alvo)
    monkeypatch.setattr(Path, "replace", replace)
    monkeypatch.setattr(instalador, "MOVER_ESPERA", 0.0)
    return conta


def test_antivirus_segurando_por_uns_segundos_a_troca_espera_e_funciona(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    z = _zip_bytes("n8.1.4-43-gfc652537fd")
    _fixar(monkeypatch, ("u1", z))
    _site(monkeypatch, {"u1": z})
    conta = _antivirus(monkeypatch, 4)
    instalador.ffmpeg(tmp_path)
    assert "n8.1.4" in _versao(exe)
    assert conta["n"] >= 6
    assert not (tmp_path / "ferramentas" / "ffmpeg_antigo").exists()
    assert not (tmp_path / "ferramentas" / "ffmpeg_novo").exists()


def test_antivirus_que_nao_solta_mantem_o_antigo(tmp_path, monkeypatch):
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    _exe(exe, "N-130073-g2a475454f8")
    z = _zip_bytes("n8.1.4-43-gfc652537fd")
    _fixar(monkeypatch, ("u1", z))
    _site(monkeypatch, {"u1": z})
    _antivirus(monkeypatch, 10, OSError)          # as 10 tentativas da primeira troca falham
    with pytest.raises(OSError):
        instalador.ffmpeg(tmp_path)
    assert "N-130073" in _versao(exe), "o antigo continua no lugar"


def test_troca_interrompida_restaura_o_antigo_em_vez_de_apagar(tmp_path, monkeypatch):
    """PC desligou entre "ffmpeg -> ffmpeg_antigo" e "ffmpeg_novo -> ffmpeg": a pasta alvo ficou sem ffmpeg.exe."""
    velho = tmp_path / "ferramentas" / "ffmpeg_antigo" / "bin" / "ffmpeg.exe"
    _exe(velho, "n8.1.3-1018-g945159fc5b")
    (tmp_path / "ferramentas" / "ffmpeg").mkdir(parents=True)
    pedidas = _site(monkeypatch, {})
    instalador.ffmpeg(tmp_path)
    exe = tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe"
    assert "n8.1.3" in _versao(exe) and pedidas == [], "restaurou o 8.1 sem baixar nada"
    assert not (tmp_path / "ferramentas" / "ffmpeg_antigo").exists()


def test_troca_interrompida_com_master_restaura_e_troca(tmp_path, monkeypatch):
    velho = tmp_path / "ferramentas" / "ffmpeg_antigo" / "bin" / "ffmpeg.exe"
    _exe(velho, "N-130073-g2a475454f8")
    z = _zip_bytes("n8.1.4-43-gfc652537fd")
    _fixar(monkeypatch, ("u1", z))
    _site(monkeypatch, {"u1": z})
    instalador.ffmpeg(tmp_path)
    assert "n8.1.4" in _versao(tmp_path / "ferramentas" / "ffmpeg" / "bin" / "ffmpeg.exe")
