"""1.8.3: "Entrar nas suas contas" com o Edge de verdade e um site de mentira: a janela abre, a pessoa fecha (ou clica em "Já entrei"), e o login
fica guardado pela DPAPI, sem sobrar navegador nem perfil."""
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from cortes_app import config, contas_sites, janela, segredos

pytestmark = [pytest.mark.windows, pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")]


@pytest.fixture
def site(app_isolado, monkeypatch):
    visitas = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            visitas.append(self.path)
            self.send_response(200)
            self.send_header("Set-Cookie", "sessionid=segredo123; Max-Age=99999; HttpOnly; Path=/")
            self.send_header("Set-Cookie", "ds_user_id=42; Max-Age=99999; Path=/")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<title>Site de mentira</title>oi".encode())

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setitem(contas_sites.SITES, "instagram",
                        {**contas_sites.SITES["instagram"], "dominio": "localhost", "url": f"http://localhost:{srv.server_port}/"})
    yield visitas
    contas_sites.cancelar()
    srv.shutdown()


def _esperar(cond, ate=60.0):
    fim = time.time() + ate
    while time.time() < fim:
        r = cond()
        if r:
            return r
        time.sleep(0.3)
    return None


def test_acha_o_edge_deste_windows():
    """Todo Windows 10/11 tem Edge. Pular aqui escondeu um defeito: o login nunca acharia o navegador."""
    assert any(p.lower().endswith("msedge.exe") for p in contas_sites._navegadores())


@pytest.mark.parametrize("jeito", ["fechar", "ja_entrei"])
def test_login_no_edge_de_verdade(site, jeito):
    contas_sites.entrar("instagram")
    base = config.DADOS / "entrar_contas"

    def janelas():
        return [h for p in base.glob("*") for h, _t in janela.janelas_dos_processos(janela.navegadores_do_perfil(p))]
    abertas = _esperar(lambda: site and janelas())
    assert abertas, ("a janela de login não apareceu", site, contas_sites.estado())
    time.sleep(1.5)
    if jeito == "fechar":
        for h in janelas():
            janela._pedir_para_fechar(h)
    else:
        contas_sites.pronto()
    assert _esperar(lambda: not contas_sites.entrando(), 90), "o app não percebeu que o login terminou"
    s = next(s for s in contas_sites.estado()["sites"] if s["id"] == "instagram")
    assert s["conectada"], s
    guardado = segredos.ler(contas_sites.SEGREDO)["instagram"]["segredo_cookies"]
    assert "segredo123" in guardado and "segredo123" not in segredos.arquivo().read_text(encoding="utf-8", errors="replace")
    assert not list(base.glob("*")), "o perfil com a sessão ficou no disco"


def test_cancelar_fecha_a_janela(site):
    contas_sites.entrar("instagram")
    base = config.DADOS / "entrar_contas"
    assert _esperar(lambda: site and any(janela.navegadores_do_perfil(p) for p in base.glob("*")))
    contas_sites.cancelar()
    assert _esperar(lambda: not contas_sites.entrando(), 30)
    assert not list(base.glob("*")) and not contas_sites.estado()["sites"][1]["conectada"]


def test_acha_o_chrome_deste_windows():
    """1.8.1: "abrir a ElevenLabs no Chrome" nunca achava o Chrome instalado para todos (nome da variável em maiúsculas)."""
    from pathlib import Path
    if not any(Path(rf"C:\{p}\Google\Chrome\Application\chrome.exe").is_file() for p in ("Program Files", "Program Files (x86)")):
        pytest.skip("esta máquina não tem Chrome")
    assert janela._chrome(janela._env_do_windows())
