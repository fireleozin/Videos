"""VoiceStudio DENTRO do app, sem o VoiceStudio de verdade: zip conferido, instalação (com a placa caindo para o
processador), motor ligado escondido (um servidor falso), desligado por ociosidade, órfão fechado e chave escondida."""
import io
import json
import sys
import time
import zipfile
from pathlib import Path

import pytest

from cortes_app import voz_voicestudio as vs
from cortes_app import voz_voicestudio_local as vsl

SERVIDOR = r'''
import json, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
porta = int(sys.argv[sys.argv.index("--port") + 1])
t0 = time.time()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _r(self, st, obj):
        b = json.dumps(obj).encode(); self.send_response(st); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/health":
            return self._r(503, {"status": "starting"}) if time.time() - t0 < 0.6 else self._r(200, {"status": "ok", "device": "cpu"})
        if self.path == "/elevenlabs/v1/voices":
            return self._r(200, {"voices": [{"voice_id": "default", "name": "Padrão"}]})
        if self.path == "/models":
            return self._r(200, {"models": [{"repo_id": "k2-fsa/OmniVoice", "name": "OmniVoice", "installed": True},
                                            {"repo_id": "openbmb/VoxCPM2", "name": "VoxCPM2", "installed": False,
                                             "license": "Apache-2.0"}]})
        self._r(404, {})
    def do_POST(self):
        self._r(200, {"ok": True})
HTTPServer(("127.0.0.1", porta), H).serve_forever()
'''


def _zip(tmp_path: Path, nome="VoiceStudio-0.6.1", extra=None, pyproject='name = "omnivoice"') -> Path:
    arq = tmp_path / "vs.zip"
    with zipfile.ZipFile(arq, "w") as z:
        z.writestr(f"{nome}/pyproject.toml", f"[project]\n{pyproject}\n")
        z.writestr(f"{nome}/uv.lock", 'name = "torch"\nname = "nvidia-cublas-cu12"\nname = "nvidia-ml-py"\n')
        z.writestr(f"{nome}/backend/main.py", "app = None\n")
        for n, c in (extra or {}).items():
            z.writestr(n, c)
    return arq


@pytest.fixture
def falso(app_isolado, tmp_path, monkeypatch):
    script = tmp_path / "uvicorn_falso.py"
    script.write_text(SERVIDOR, encoding="utf-8")
    # o "uv run uvicorn main:app" vira um servidor falso (o nome "uvicorn main:app" fica na linha de comando)
    monkeypatch.setattr(vsl, "_comando", lambda porta: [sys.executable, str(script), "uvicorn", "main:app",
                                                         "--port", str(porta)])
    monkeypatch.setattr(vsl, "_uv", lambda: "uv")
    vsl._proc.update(p=None, porta=None, saude=None, iniciando=False, erro=None)
    yield script
    vsl.parar()


def test_zip_conferido(app_isolado, tmp_path):
    destino = app_isolado.dados / "fonte"
    vsl.conferir_zip(_zip(tmp_path), destino)
    assert (destino / "backend" / "main.py").exists() and (destino / "uv.lock").exists()
    with pytest.raises(vsl.ErroGerenciado, match="caminho suspeito"):
        vsl.conferir_zip(_zip(tmp_path, extra={"VoiceStudio-0.6.1/../../fora.txt": "x"}), destino)
    with pytest.raises(vsl.ErroGerenciado, match="não parece o VoiceStudio"):
        vsl.conferir_zip(_zip(tmp_path, pyproject='name = "outra-coisa"'), destino)
    ruim = tmp_path / "ruim.zip"
    ruim.write_bytes(b"isso nao e zip")
    with pytest.raises(vsl.ErroGerenciado, match="estragado"):
        vsl.conferir_zip(ruim, destino)


def test_download_so_do_github_oficial(app_isolado, monkeypatch, tmp_path):
    class Resp(io.BytesIO):
        def geturl(self):
            return "https://site-estranho.example/voicestudio.zip"
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
    monkeypatch.setattr(vsl.urllib.request, "urlopen", lambda req, timeout=0: Resp(b"PK"))
    with pytest.raises(vsl.ErroGerenciado, match="não é o GitHub oficial"):
        vsl._baixar_fonte(tmp_path / "x.zip")
    assert vsl.URL_FONTE.startswith("https://codeload.github.com/debpalash/VoiceStudio/zip/refs/tags/")


def test_instalar_cpu_e_placa_que_falha(falso, tmp_path, monkeypatch):
    comandos = []

    def rodar(args, etapa, ini, fim, teto, env):
        comandos.append((list(map(str, args)), env))
        if "windows_rocm" in " ".join(map(str, args)):
            raise RuntimeError("ROCm não achou a placa")
    monkeypatch.setattr(vsl, "_rodar", rodar)
    monkeypatch.setattr(vsl, "_baixar_fonte", lambda destino: (destino.write_bytes(_zip(tmp_path).read_bytes()), "abc")[1])
    monkeypatch.setattr(vsl, "_windows", lambda: True)
    monkeypatch.setattr(vsl.shutil, "disk_usage", lambda p: type("D", (), {"free": 50e9})())
    vsl.instalar(gpu=True)
    t0 = time.time()
    while vsl._inst["rodando"] and time.time() - t0 < 20:
        time.sleep(0.05)
    e = vsl.estado()
    assert e["instalado"] and e["gpu"] is False and "processador" in e["instalacao"]["erro"]
    rocm, ultimo = comandos[0][0], comandos[-1][0]
    assert "--no-install-package" in rocm and "nvidia-cublas-cu12" in rocm and "nvidia-ml-py" not in rocm
    assert comandos[0][1]["OMNIVOICE_TORCH_VARIANT"] == "rocm"
    assert ultimo[:5] == ["uv", "sync", "--locked", "--no-group", "cuda"] and ultimo[-2:] == ["--group", "cpu"]
    env = comandos[-1][1]                                   # Regra 0: tudo dentro de dados/voz/voicestudio
    for k in ("UV_PROJECT_ENVIRONMENT", "HF_HOME", "TEMP", "OMNIVOICE_DATA_DIR"):
        assert env[k].startswith(str(vsl.pasta())), k
    assert vs.estado()["gerenciado"] is True
    assert not any("scripts/setup.py" in " ".join(c) for c, _ in comandos)   # nada de VC++ no C:


def test_sem_espaco_recusa(app_isolado, monkeypatch):
    monkeypatch.setattr(vsl.shutil, "disk_usage", lambda p: type("D", (), {"free": 2e9})())
    monkeypatch.setattr(vsl, "_uv", lambda: "uv")
    with pytest.raises(vsl.ErroGerenciado) as ei:
        vsl.instalar()
    assert ei.value.status == 507 and "2,0 GB" in str(ei.value)


def _instalado():
    (vsl._fonte() / "backend").mkdir(parents=True, exist_ok=True)
    (vsl._fonte() / "backend" / "main.py").write_text("")
    vsl._marca().write_text("{}")
    vs._salvar_cfg({"gerenciado": True, "url": vs.URL_PADRAO})


def test_liga_escondido_usa_e_desliga(falso):
    _instalado()
    vozes = vs.vozes()                                     # liga sozinho no 1º pedido
    assert vozes == [{"voice_id": "default", "nome": "Padrão", "tipo": None}]
    e = vsl.estado()
    assert e["ligado"] and e["porta"] and e["dispositivo"] == "cpu"
    c = vs._cfg()
    assert c["gerenciado"] and len(c["chave"]) >= 32 and c["url"].endswith(str(e["porta"]))
    assert c["chave"] not in json.dumps(vs.estado()) and c["chave"] not in json.dumps(e)
    assert vsl._arq_pid().exists()
    cat = {m["repo_id"]: m for m in vs.catalogo()}
    assert cat["k2-fsa/OmniVoice"]["comercial"] is False and cat["openbmb/VoxCPM2"]["comercial"] is True
    pid = vsl._proc["p"].pid
    vsl.parar()
    assert not vsl.estado()["ligado"] and not vsl._arq_pid().exists()
    import psutil
    assert not psutil.pid_exists(pid) or psutil.Process(pid).status() == psutil.STATUS_ZOMBIE


def test_desliga_quando_fica_parado(falso, monkeypatch):
    _instalado()
    monkeypatch.setattr(vsl, "OCIOSO_S", 0.5)
    monkeypatch.setattr(vsl, "VIGIA_S", 0.2)
    vsl._vigia_th["t"] = None
    vsl.garantir()
    t0 = time.time()
    while vsl.estado()["ligado"] and time.time() - t0 < 10:
        time.sleep(0.1)
    assert not vsl.estado()["ligado"]


def test_dois_apagando_o_mesmo_arquivo_no_windows(falso, monkeypatch):
    from pathlib import Path
    _instalado()
    vsl._arq_pid().write_text(json.dumps({"pid": 999999999, "porta": 1, "inicio": 0}))
    monkeypatch.setattr(Path, "unlink", lambda self, missing_ok=False: (_ for _ in ()).throw(PermissionError(5, "Acesso negado")))
    assert vsl.estado()["ligado"] is False          # antes: a tela da voz recebia o erro


def test_fecha_orfao_da_sessao_anterior(falso):
    import subprocess
    _instalado()
    p = subprocess.Popen(vsl._comando(vsl._porta_livre()), start_new_session=True)
    vsl._arq_pid().write_text(json.dumps({"pid": p.pid, "porta": 1, "inicio": time.time()}))
    vsl.limpar_orfao()
    p.wait(timeout=10)
    assert p.returncode is not None and not vsl._arq_pid().exists()
