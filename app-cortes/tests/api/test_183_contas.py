"""1.8.3 "Entrar nas suas contas": o login por uma janela do app, com um navegador de verdade e um site de mentira (quando há Chromium)."""
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from cortes_app import config, contas_sites, memes, pipeline, segredos

BISCOITOS = [{"name": "sessionid", "value": "abc", "domain": ".instagram.com", "path": "/", "secure": True, "httpOnly": True, "expires": 4102444800.5},
             {"name": "ds_user_id", "value": "7", "domain": ".instagram.com", "path": "/", "secure": True, "expires": -1},
             {"name": "SID", "value": "gmail", "domain": ".google.com", "path": "/"}, {"name": "x", "value": "a\tb", "domain": "instagram.com", "path": "/"},
             {"name": "y", "value": "1", "domain": "falsoinstagram.com", "path": "/"}]


@pytest.fixture
def contas(app_isolado):
    contas_sites._entrando.clear()
    contas_sites._ultimo.clear()
    yield contas_sites
    contas_sites._entrando.clear()


def _guardar(site="instagram"):
    segredos.definir(contas_sites.SEGREDO, {site: {"segredo_cookies": contas_sites._netscape(contas_sites._do_site(BISCOITOS, site)) if site == "instagram"
                                                   else "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tLOGIN_INFO\tA\n.youtube.com\tTRUE\t/\tTRUE\t0\tSAPISID\tB\n",
                                                   "desde": 1.0}})


def test_so_os_cookies_do_site_e_no_formato_do_baixador(contas):
    assert contas._entrou(BISCOITOS, "instagram") and not contas._entrou(BISCOITOS[1:], "instagram") and not contas._entrou(BISCOITOS, "youtube")
    texto = contas._netscape(contas._do_site(BISCOITOS, "instagram"))
    assert "google" not in texto and "falso" not in texto and "a\tb" not in texto
    assert "#HttpOnly_.instagram.com\tTRUE\t/\tTRUE\t4102444800\tsessionid\tabc" in texto and "\t0\tds_user_id\t7" in texto
    from yt_dlp.cookies import YoutubeDLCookieJar
    arq = config.DADOS / "c.txt"
    arq.write_text(texto, encoding="utf-8")
    jar = YoutubeDLCookieJar(str(arq))
    jar.load()
    assert {c.name for c in jar} == {"sessionid", "ds_user_id"}


@pytest.mark.parametrize("link, site", [("https://youtu.be/x", "youtube"), ("https://m.youtube.com/watch?v=x", "youtube"), ("https://www.instagram.com/reel/x/", "instagram"),
                                        ("https://falsoyoutube.com/x", None), ("https://youtube.com.golpe.net/x", None), ("https://x.com/?u=youtube.com", None),
                                        ("https://youtube.com@golpe.net/", None), ("", None)])
def test_a_conta_so_vai_para_o_site_dela(contas, link, site):
    _guardar("youtube")
    segredos.atualizar(contas.SEGREDO, lambda d: {**d, "instagram": {"segredo_cookies": "x", "desde": 1}})
    assert contas.site_do_link(link) == site
    logins = pipeline._logins_ytdlp({}, link)
    assert logins[0] == [] and logins[1:] == ([["--cookies", f"conta:{site}"]] if site else [])


def test_arquivo_de_cookies_so_existe_enquanto_baixa_e_guarda_o_renovado(contas):
    _guardar("youtube")
    vistos = []
    with contas.com_conta(["-J", "--cookies", "conta:youtube", "--", "https://youtu.be/x"]) as args:
        arq = Path(args[2])
        vistos.append(arq)
        assert arq.is_file() and "LOGIN_INFO" in arq.read_text() and args[-1] == "https://youtu.be/x"
        arq.write_text(arq.read_text().replace("\tA\n", "\tNOVO\n"))
    assert not vistos[0].exists() and "\tNOVO\n" in segredos.ler(contas.SEGREDO)["youtube"]["segredo_cookies"]
    with contas.com_conta(["--cookies", "conta:youtube", "--", "https://youtu.be/x"]) as args:
        Path(args[1]).write_text("# vazio\n")                    # o site derrubou a sessão: não troca o que está guardado por nada
    assert "NOVO" in segredos.ler(contas.SEGREDO)["youtube"]["segredo_cookies"]
    with pytest.raises(ZeroDivisionError), contas.com_conta(["--cookies", "conta:youtube", "--", "https://youtu.be/x"]) as args:
        vistos.append(Path(args[1]))
        1 / 0
    assert not vistos[-1].exists()
    with contas.com_conta(["-J", "--", "conta:youtube"]) as args:       # depois do "--" é link, nunca conta
        assert args == ["-J", "--", "conta:youtube"]


def test_sobras_de_um_fechamento_no_meio_saem_ao_abrir(contas):
    perfil, arq = config.DADOS / "entrar_contas" / "velho", config.DADOS / "contas_tmp" / "conta_x.txt"
    for p in (perfil, arq.parent):
        p.mkdir(parents=True)
    (perfil / "Cookies").write_text("x")
    arq.write_text("sessionid")
    contas.limpar_sobras()
    assert not perfil.exists() and not arq.exists()


def test_os_dois_baixadores_trocam_a_conta_pelo_arquivo(contas, monkeypatch):
    _guardar("youtube")
    pegos = []
    monkeypatch.setattr(pipeline, "_rodar_ytdlp_pronto", lambda a, *r: pegos.append(a) or (0, []))
    monkeypatch.setattr(memes, "_rodar_yt_pronto", lambda a, t: pegos.append(a) or (0, ""))
    for rodar in (pipeline._rodar_ytdlp, memes._rodar_yt):
        rodar(["--cookies", "conta:youtube", "--", "https://youtu.be/x"])
    assert len(pegos) == 2 and not any("conta:" in x for a in pegos for x in a)


def test_api_nunca_devolve_o_login(contas, cliente):
    _guardar()
    r = cliente.get("/api/contas")
    assert r.status_code == 200 and "abc" not in r.text and "cookie" not in r.text.lower()
    insta = next(s for s in r.json()["sites"] if s["id"] == "instagram")
    assert insta["conectada"] and insta["desde"] == 1.0 and not insta["recusada"]
    contas.marcar_recusada("https://www.instagram.com/reel/x/")
    contas.marcar_recusada("https://exemplo.com/")
    assert next(s for s in cliente.get("/api/contas").json()["sites"] if s["id"] == "instagram")["recusada"]
    assert cliente.delete("/api/contas/instagram").json()["sites"][1]["conectada"] is False
    assert cliente.post("/api/contas/facebook/entrar").status_code == 404 and cliente.delete("/api/contas/xx").status_code == 404


def test_sem_navegador_e_janela_ja_aberta(contas, monkeypatch):
    monkeypatch.setattr(contas, "_navegadores", lambda: [])
    with pytest.raises(contas.ErroConta, match="Edge nem o Google Chrome"):
        contas.entrar("youtube")
    monkeypatch.setattr(contas, "_navegadores", lambda: ["x"])
    contas._entrando["site"] = "youtube"
    with pytest.raises(contas.ErroConta, match="já está aberta"):
        contas.entrar("instagram")


CHROMIUM = next((str(p) for p in (Path("/opt/pw-browsers/chromium"), *Path("/opt/pw-browsers").glob("chromium-*/chrome-linux*/chrome")) if p.is_file()), None)


@pytest.mark.skipif(not CHROMIUM or sys.platform == "win32", reason="precisa do Chromium de teste")
@pytest.mark.parametrize("entra", [True, False])
def test_login_de_ponta_a_ponta(contas, monkeypatch, entra):
    """A pessoa entra e fecha a janela (aqui, um Chromium sem tela que visita o site de mentira e sai): fica guardado, cifrado e sem perfil."""
    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if entra:
                self.send_header("Set-Cookie", "sessionid=segredo123; Max-Age=99999; HttpOnly; Path=/")
            self.send_header("Set-Cookie", "ds_user_id=42; Max-Age=99999; Path=/")
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<p>oi</p>")

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setitem(contas.SITES, "instagram", {**contas.SITES["instagram"], "dominio": "localhost", "url": f"http://localhost:{srv.server_port}/"})
    monkeypatch.setenv("CORTES_NAVEGADOR_TESTE", CHROMIUM)
    monkeypatch.setenv("TMPDIR", "/tmp")                   # o Chromium do Linux não aceita caminho temporário longo
    monkeypatch.setenv("CORTES_NAVEGADOR_ARGS_TESTE", json.dumps(["--no-sandbox", "--disable-gpu"]))
    abrir = contas._abrir

    def janela(exe, perfil, url):
        if url is None:
            return abrir(exe, perfil, None)
        return subprocess.Popen([exe, f"--user-data-dir={perfil}", "--headless=new", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--timeout=2500",
                                 "--dump-dom", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "no_proxy": "*"})
    monkeypatch.setattr(contas, "_abrir", janela)
    try:
        assert next(s for s in contas.entrar("instagram")["sites"] if s["id"] == "instagram")["entrando"]
        fim = time.time() + 50
        while contas._entrando and time.time() < fim:
            time.sleep(0.2)
    finally:
        srv.shutdown()
    s = next(s for s in contas.estado()["sites"] if s["id"] == "instagram")
    assert s["conectada"] is entra and not s["entrando"], s
    assert entra or "antes de terminar" in s["aviso"]
    if entra:
        assert "segredo123" in segredos.ler(contas.SEGREDO)["instagram"]["segredo_cookies"]
    assert not list((config.DADOS / "entrar_contas").glob("*")), "o perfil com a sessão não fica no disco"
