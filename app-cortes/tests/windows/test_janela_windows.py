"""No Windows de verdade, com o Edge: a janela antiga do Destaq fecha, a nova fica e a página de fora (YouTube, TikTok) não é tocada."""
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

pytestmark = [pytest.mark.windows, pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")]


class _Pagina(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        titulo = "YouTube Studio" if "fora" in self.path else "Destaq"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(f"<title>{titulo}</title><p>{titulo}</p>".encode())

    def log_message(self, *a):
        pass


def _esperar(cond, s=60):
    fim = time.time() + s
    while time.time() < fim:
        if cond():
            return True
        time.sleep(0.5)
    return False


def test_so_a_janela_antiga_fecha(tmp_path, monkeypatch):
    from cortes_app import config, janela
    monkeypatch.setattr(config, "DADOS", tmp_path / "dados")
    srv = HTTPServer(("127.0.0.1", 0), _Pagina)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}/"
    try:
        janela.abrir_janela(url)
        assert _esperar(lambda: len(janela.janelas_do_app()) == 1), "a primeira janela não apareceu"
        velha = janela.janelas_do_app()[0]
        do_app = janela.TITULO_DO_APP
        monkeypatch.setattr(janela, "TITULO_DO_APP", re.compile("YouTube Studio"))
        janela.abrir_janela(url + "fora")
        assert _esperar(lambda: len(janela.janelas_do_app()) == 1), "a página de fora não apareceu"
        fora = janela.janelas_do_app()
        monkeypatch.setattr(janela, "TITULO_DO_APP", do_app)
        assert janela.trocar_janela(url) == 1
        assert _esperar(lambda: velha not in janela.janelas_do_app(), 20), "a antiga continuou aberta"
        assert len(janela.janelas_do_app()) == 1                      # ficou a nova
        monkeypatch.setattr(janela, "TITULO_DO_APP", re.compile("YouTube Studio"))
        assert janela.janelas_do_app() == fora                        # a de fora não fechou
        monkeypatch.setattr(janela, "TITULO_DO_APP", do_app)
        assert janela.fechar_todas() == 1                             # "Fechar o app": a janela sai junto
        assert _esperar(lambda: not janela.janelas_do_app(), 20), "a janela ficou aberta depois de Fechar"
        monkeypatch.setattr(janela, "TITULO_DO_APP", re.compile("YouTube Studio"))
        assert janela.janelas_do_app() == fora
    finally:
        for pid in janela._navegadores_do_app():
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
        srv.shutdown()
