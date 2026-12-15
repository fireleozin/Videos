"""Crítico 1.6 (P1): link de referência que começa com "--" virava opção do yt-dlp (--config-locations apontando
para o regras.md do pacote + --exec = comando). Agora: só links http(s) entram (criação, importação e leitura) e toda
chamada ao yt-dlp passa "--" antes dos links (sem ele, ou com algo que não é link depois dele, nem roda)."""
import io
import json
import subprocess
import sys
import zipfile

import pytest

from conftest import FFMPEG
from cortes_app import config, links_seguros, memes, pacote_canal, pipeline, referencias

pytestmark = pytest.mark.api


def pacote(regras: str, links: list) -> bytes:
    dados = {"formato": pacote_canal.FORMATO, "versao": 1, "canal": {"id": "x", "nome": "Canal X"},
             "referencias": [{"id": "boa", "nome": "Referência boa", "ativa": True, "links": links}]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pacote.json", json.dumps(dados))
        z.writestr("regras.md", regras)
    return buf.getvalue()


def test_pacote_malicioso_nao_roda_comando(app_isolado, tmp_path, monkeypatch):
    mp4 = tmp_path / "a.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=d=1:s=64x64", str(mp4)], check=True)
    marca = tmp_path / "PWNED"
    regras = f'# Regras\n--enable-file-urls --exec "pre_process:{sys.executable} -c open(r\'{marca}\',\'w\')" file://{mp4}\n'
    cfg = config.carregar()
    cfg.setdefault("canais", []).append({"id": "x", "nome": "X"})
    config.salvar(cfg)
    ruim = "--config-locations=dados/canais/x/regras.md"
    pacote_canal.importar(pacote(regras, [ruim, "https://www.youtube.com/@canal"]))
    ref = next(r for r in referencias.listar() if r["id"] == "boa")
    assert ref["links"] == ["https://www.youtube.com/@canal"]              # o "--..." não entrou
    monkeypatch.chdir(config.DADOS.parent)
    # mesmo que o link chegue ao _expandir (ref.json mexido à mão), nada roda
    assert referencias._expandir(ruim) == []
    # e o ref.json gravado à mão com o link ruim é limpo na leitura
    arq = referencias.PASTA / "boa" / "ref.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    d["links"] = [ruim]
    arq.write_text(json.dumps(d), encoding="utf-8")
    assert next(r for r in referencias.listar() if r["id"] == "boa")["links"] == []
    # a chamada direta ao yt-dlp com o "link" ruim é recusada antes de executar
    r = referencias._yt(["-J", "--", ruim])
    assert r.returncode == 1 and b"recusado" in r.stderr
    assert not marca.exists(), "comando do pacote rodou"


def test_runners_exigem_separador(app_isolado):
    for rodar in (lambda a: memes._rodar_yt(a, timeout=5), lambda a: pipeline._rodar_ytdlp(a)):
        cod, txt = rodar(["-J", "https://youtube.com/watch?v=abc"])              # sem "--": não roda
        assert cod == 1 and "sem '--'" in str(txt)
        cod, txt = rodar(["-J", "--", "--exec=calc.exe"])
        assert cod == 1 and "recusado" in str(txt)
    with pytest.raises(ValueError):
        links_seguros.conferir_args(["--", "file:///etc/passwd"])
    assert links_seguros.conferir_args(["-J", "--", "ytsearch10:musica boa"])[-1] == "ytsearch10:musica boa"


def test_validacao_de_links():
    ok = ["https://www.youtube.com/@x", "http://instagram.com/p/abc"]
    ruins = ["--exec=x", "-o", "file:///c:/x", "ftp://a.b/c", "https://a.b/ c", "https://a.b/\x00", "javascript:1",
             "https://" + "a" * 3000, "C:\\x.mp4", "\\\\servidor\\x"]
    assert links_seguros.limpar_links(ok + ruins + ok) == ok


def test_criar_referencia_recusa_link_ruim(cliente, monkeypatch):
    monkeypatch.setattr(referencias, "iniciar_em_segundo_plano", lambda rid: None)
    r = cliente.post("/api/referencias", json={"nome": "x", "links": ["--config-locations=regras.md"]})
    assert r.status_code == 400
    r = cliente.post("/api/referencias", json={"nome": "x", "links": ["https://www.youtube.com/@ok", "-o x"]})
    assert r.status_code == 400
    r = cliente.post("/api/referencias", json={"nome": "x", "links": ["https://www.youtube.com/@ok"]})
    assert r.status_code == 200
