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


def test_sobras_de_um_fechamento_no_meio_saem_ao_abrir(contas, monkeypatch):
    perfil, arq = config.DADOS / "entrar_contas" / "velho", config.DADOS / "contas_tmp" / "conta_x.txt"
    for p in (perfil, arq.parent):
        p.mkdir(parents=True)
    (perfil / "Cookies").write_text("x")
    arq.write_text("sessionid")
    novo = perfil.parent / "agora"
    novo.mkdir()
    os.utime(perfil, (1, 1))
    os.utime(arq, (1, 1))
    monkeypatch.setattr(contas, "_ABRIU", time.time() - 60)
    contas.limpar_sobras()
    assert not perfil.exists() and not arq.exists() and novo.exists(), "o login que acabou de começar não é sobra"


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
    contas.anotar_uso(["--cookies", "conta:instagram", "--", "x"], 1, "ERROR: [Instagram] login required")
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


def _guardado(site="youtube"):
    return segredos.ler(contas_sites.SEGREDO)[site]


def test_so_a_culpa_da_conta_pede_para_entrar_de_novo(contas):
    """Crítico: vídeo privado derrubava uma conta boa, e o selo nunca saía."""
    _guardar("youtube")
    com = ["--cookies", "conta:youtube", "--", "https://youtu.be/x"]
    for texto in ("ERROR: Private video. Sign in if you've been granted access", "ERROR: HTTP Error 429 rate-limit", "ERROR: Video unavailable"):
        contas.anotar_uso(com, 1, texto)
        assert not _guardado().get("recusada")
    contas.anotar_uso(["--", "https://youtu.be/x"], 1, "Sign in to confirm you're not a bot")         # rodou sem a conta
    assert not _guardado().get("recusada") and "está conectada" in contas.dica("https://youtu.be/x", {}, "not a bot")
    contas.anotar_uso(com, 1, "ERROR: Sign in to confirm you're not a bot")
    assert _guardado()["recusada"] and "Entre de novo" in contas.dica("https://youtu.be/x", {}, "not a bot")
    contas.anotar_uso(com, 0, "")
    assert not _guardado()["recusada"]
    assert "não tem acesso" in contas.dica("https://youtu.be/x", {}, "ERROR: Private video")


def test_nunca_guarda_o_login_de_outro_site_nem_desfaz_a_troca_de_conta(contas):
    """Crítico: --cookies-from-browser junto despejava o navegador inteiro no arquivo; e um download antigo trazia a conta velha de volta."""
    _guardar("youtube")
    pedido = ["--cookies", "conta:youtube", "--", "https://youtu.be/x"]
    with contas.com_conta(pedido) as args:
        Path(args[1]).write_text(Path(args[1]).read_text().replace("\tA\n", "\tA2\n") + "#HttpOnly_.banco.com.br\tTRUE\t/\tTRUE\t0\tsid\tDINHEIRO\n")
    assert "\tA2\n" in _guardado()["segredo_cookies"] and "banco" not in _guardado()["segredo_cookies"]
    with contas.com_conta(pedido) as args:
        contas.sair("youtube")
        segredos.definir(contas.SEGREDO, {"youtube": {"segredo_cookies": "CONTA B", "desde": 2}})
        Path(args[1]).write_text(Path(args[1]).read_text().replace("\tA2\n", "\tA3\n"))
    assert _guardado()["segredo_cookies"] == "CONTA B"
    with contas.com_conta(pedido):
        contas.sair("youtube")
    assert "youtube" not in segredos.ler(contas.SEGREDO, {})


def test_referencias_nunca_junta_a_conta_com_o_login_do_navegador(contas, monkeypatch):
    from cortes_app import referencias
    _guardar("youtube")
    config.salvar(dict(config.carregar(), cookies_navegador="firefox"))
    vistos = []
    monkeypatch.setattr(referencias.subprocess, "run", lambda a, **k: vistos.append(a) or subprocess.CompletedProcess(a, 1, b"", b"Sign in to confirm you're not a bot"))
    referencias._yt(["-J", "--", "https://www.youtube.com/@x"])
    assert len(vistos) == 2 and "--cookies-from-browser" in vistos[0] and "--cookies" not in vistos[0]
    assert "--cookies" in vistos[1] and "--cookies-from-browser" not in vistos[1]


def test_arquivo_preso_nao_estraga_o_download_pronto(contas, monkeypatch):
    _guardar("youtube")
    monkeypatch.setattr(contas.time, "sleep", lambda s: None)
    monkeypatch.setattr(segredos, "_apagar_texto_puro", lambda p: (_ for _ in ()).throw(PermissionError("preso")))
    with contas.com_conta(["--cookies", "conta:youtube", "--", "https://youtu.be/x"]):
        pass


def test_diagnostico_esconde_cada_cookie(contas):
    segredos.definir(contas.SEGREDO, {"youtube": {"segredo_cookies": "# N\n.youtube.com\tTRUE\t/\tTRUE\t0\tLOGIN_INFO\tvalor-bem-comprido-123\n"}})
    assert "valor-bem-comprido-123" in segredos.valores_para_redigir()


@pytest.mark.parametrize("frase, recusa, diz", [
    ("ERROR: [Instagram] x: The webpage request was redirected to the login page. Use --cookies", True, "Entre de novo"),
    ("ERROR: [Instagram] x: This content is only available for registered users who follow this account. Use --cookies", False, "não segue"),
    ("ERROR: [Instagram] x: Instagram sent an empty media response. Check if this post is accessible", False, "entre de novo na conta"),
    ("ERROR: [youtube] x: Sign in to confirm your age. This video may be inappropriate", False, "limite de idade"),
    ("[download] Destination: private_party.mp4\nERROR: [youtube] x: Sign in to confirm you're not a bot", True, "Entre de novo")])
def test_as_frases_de_verdade_do_baixador(contas, frase, recusa, diz):
    """Crítico, 2ª rodada: o Instagram não diz "login required", e a idade não confirmada derrubava uma conta boa."""
    _guardar("youtube")
    segredos.atualizar(contas.SEGREDO, lambda d: {**d, "instagram": {"segredo_cookies": "x", "desde": 1}})
    site, link = ("instagram", "https://www.instagram.com/reel/x/") if "Instagram" in frase else ("youtube", "https://youtu.be/x")
    contas.anotar_uso(["--cookies", f"conta:{site}", "--", link], 1, frase)
    assert bool(_guardado(site).get("recusada")) is recusa and diz in contas.dica(link, {}, frase)
    assert any(k in frase.lower() for k in pipeline._PEDE_LOGIN), "o erro oferece entrar e tentar de novo"


@pytest.mark.parametrize("falha, abriu, aviso", [("abrir", ["edge", "chrome"], None), ("conferir", ["edge"], "conferir")])
def test_so_passa_para_o_chrome_se_o_edge_nao_abriu(contas, monkeypatch, falha, abriu, aviso):
    vistos, pronto = [], threading.Event()
    pronto.set()

    def login(site, exe, parar, pronto_):
        vistos.append(exe)
        assert not pronto_.is_set() and not contas._entrando.get("conferindo")
        if exe == "edge":
            if falha == "conferir":
                contas._entrando["conferindo"] = True
            raise contas.ErroConta(f"Não consegui {falha} o login.")
    monkeypatch.setattr(contas, "_login", login)
    contas._entrando["site"] = "youtube"
    contas._acompanhar("youtube", ["edge", "chrome"], threading.Event(), pronto)
    assert vistos == abriu and (aviso is None) == ("youtube" not in contas._ultimo)


class _Proc:
    def __init__(self, saiu=0):
        self.saiu = saiu

    def poll(self):
        return self.saiu


def _passos(monkeypatch, contas, pids, janelas=None):
    """`pids`/`janelas`: o que o Windows mostraria a cada olhada."""
    from cortes_app import janela
    pids, janelas = list(pids), list(janelas or [])
    monkeypatch.setattr(janela, "navegadores_do_perfil", lambda p: {1} if (pids.pop(0) if len(pids) > 1 else pids[0]) else set())
    monkeypatch.setattr(janela, "janelas_dos_processos", lambda p: [(1, "x")] if p and not janelas or janelas and (janelas.pop(0) if len(janelas) > 1 else janelas[0]) else [])
    if janelas:
        monkeypatch.setattr(contas.os, "name", "nt")
    parar = threading.Event()
    monkeypatch.setattr(parar, "wait", lambda t: parar.is_set())
    return parar


def test_espera_a_janela_certa(contas, monkeypatch, tmp_path):
    """Crítico: o msedge.exe pode devolver na hora com a janela em outro processo, ou continuar por trás depois de fechada."""
    pronto, tmp_path = threading.Event(), tmp_path / "perfil"
    tmp_path.mkdir()
    olhadas = [0, 0, 1, 1, 1, 0]
    parar = _passos(monkeypatch, contas, olhadas)
    voltas = []
    monkeypatch.setattr(parar, "wait", lambda t: voltas.append(1) or False)
    assert contas._esperar_login(_Proc(), tmp_path, parar, pronto) == "fechou" and len(voltas) == 6     # abriu noutro processo e só depois fechou
    parar = _passos(monkeypatch, contas, [1])
    pronto.set()
    assert contas._esperar_login(_Proc(None), tmp_path, parar, pronto) == "fechou"                      # "Já entrei"
    pronto.clear()
    parar.set()
    assert contas._esperar_login(_Proc(None), tmp_path, parar, pronto) == "cancelou"
    monkeypatch.setattr(contas, "PRAZO_S", 0.0)
    assert contas._esperar_login(_Proc(None), tmp_path, _passos(monkeypatch, contas, [1]), pronto) == "prazo"
    monkeypatch.setattr(contas, "ESPERA_JANELA_S", 0.0)
    assert contas._esperar_login(_Proc(), tmp_path, _passos(monkeypatch, contas, [0]), pronto) == "nada"


def test_acha_o_navegador_com_os_nomes_em_maiusculas_do_windows(contas, tmp_path):
    exe = tmp_path / "Microsoft/Edge/Application/msedge.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    for nome in ("PROGRAMFILES(X86)", "ProgramFiles(x86)"):
        assert contas._achar_navegadores({nome: str(tmp_path)}) == [str(exe)]


def test_edge_que_continua_por_tras(contas, monkeypatch, tmp_path):
    parar = _passos(monkeypatch, contas, [1], [0, 0, 1, 1, 0, 0, 0, 0])
    assert contas._esperar_login(_Proc(None), tmp_path, parar, threading.Event()) == "fechou"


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
        return subprocess.Popen([exe, f"--user-data-dir={perfil}", "--headless=new", "--no-sandbox", "--disable-gpu", "--timeout=2500",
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
