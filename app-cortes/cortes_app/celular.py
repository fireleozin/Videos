"""H3: mandar um vídeo pronto para o celular pelo Wi-Fi de casa (QR code).

Segurança:
- O app principal continua só em 127.0.0.1. Para o celular, sobe um servidor PEQUENO à parte, ligado ao IP do PC na
  rede de casa, que só existe enquanto a janela do QR está aberta (a tela manda "ainda aberta" a cada 15 s; sem
  sinal por 45 s, ou depois de 15 minutos, o link expira e o servidor para sozinho).
- Ele só serve UM arquivo por link, num endereço com um código aleatório (secrets.token_urlsafe), e só responde a
  aparelhos da rede local (IP privado: 192.168.x.x, 10.x.x.x, 172.16-31.x.x). Qualquer outro caminho = 404.
- No Windows, na 1ª vez, o Firewall pergunta se o Python pode usar a rede: marque só "Redes privadas".
"""
import html
import ipaddress
import os
import re
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

PORTA = int(os.environ.get("CORTES_PORTA_CELULAR", "8767"))
SEM_SINAL_S = 45
VALIDADE_S = 15 * 60

_links: dict = {}          # token -> {arquivo, nome, criado, sinal, expira, baixou}
_trava = threading.Lock()
_srv: dict = {"servidor": None, "thread": None, "ip": None, "porta": None}


class ErroCelular(Exception):
    pass


def _privado(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a.version == 4 and a.is_private and not a.is_loopback and not a.is_link_local


def ip_da_rede() -> str | None:
    """IP do PC na rede de casa (IPv4 privado). Prefere o da rota padrão; senão o 1º privado das placas de rede."""
    candidatos = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.168.0.1", 9))        # UDP não manda nada: só escolhe a placa de rede da rota
            candidatos.append(s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    try:
        import psutil
        for nome, ends in psutil.net_if_addrs().items():
            if re.search(r"(?i)vmware|virtualbox|vethernet|hyper-v|docker|wsl|loopback", nome):
                continue
            for e in ends:
                if e.family == socket.AF_INET:
                    candidatos.append(e.address)
    except Exception:  # noqa: BLE001
        pass
    for ip in candidatos:
        if _privado(ip):
            return ip
    return None


def _limpar_expirados(agora: float | None = None) -> None:
    agora = agora or time.time()
    with _trava:
        for tok in list(_links):
            ln = _links[tok]
            if agora > ln["expira"] or agora - ln["sinal"] > SEM_SINAL_S:
                _links.pop(tok, None)
        vazio = not _links
    if vazio:
        _parar()


def _parar() -> None:
    srv = _srv.get("servidor")
    if srv is None:
        return
    _srv.update(servidor=None, ip=None, porta=None)
    threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()


class _Pedido(BaseHTTPRequestHandler):
    server_version = "EstudioDeCortes"
    sys_version = ""

    def log_message(self, *a):          # sem log no console
        pass

    def _nao(self, codigo=404, texto="Link expirado. Abra o QR de novo no app do PC."):
        corpo = (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                 f"<body style='font-family:sans-serif;background:#16181d;color:#eee;padding:24px'>"
                 f"<h3>{html.escape(texto)}</h3></body>").encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def _link(self):
        if not _privado(self.client_address[0]):
            return None, None
        m = re.fullmatch(r"/v/([A-Za-z0-9_\-]{16,64})(/arquivo)?", self.path.split("?")[0])
        if not m:
            return None, None
        _limpar_expirados()
        with _trava:
            ln = _links.get(m.group(1))
        return ln, bool(m.group(2))

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):  # noqa: N802
        ln, arquivo = self._link()
        if not ln:
            return self._nao()
        if not arquivo:
            nome = html.escape(ln["nome"])
            corpo = (
                "<!doctype html><html lang=pt-BR><meta charset=utf-8>"
                "<meta name=viewport content='width=device-width,initial-scale=1'>"
                "<title>Vídeo do Estúdio de Cortes</title>"
                "<body style='margin:0;font-family:system-ui,sans-serif;background:#16181d;color:#f2f2f2'>"
                "<div style='padding:18px;max-width:520px;margin:auto'>"
                f"<h2 style='font-size:18px;margin:6px 0 12px'>{nome}</h2>"
                f"<video src='{quote(self.path.split('?')[0])}/arquivo' controls playsinline preload=metadata "
                "style='width:100%;max-height:62vh;background:#000;border-radius:12px'></video>"
                f"<a href='{quote(self.path.split('?')[0])}/arquivo?baixar=1' download='{nome}' "
                "style='display:block;margin-top:16px;padding:16px;border-radius:12px;background:#ffd34d;color:#111;"
                "text-align:center;font-weight:700;text-decoration:none;font-size:17px'>Baixar o vídeo</a>"
                "<p style='color:#aaa;font-size:14px;line-height:1.5'>Android: o vídeo vai para a pasta Downloads "
                "(abra pela Galeria ou pelo app da rede). iPhone: toque e segure o vídeo, ou use Compartilhar › "
                "Salvar vídeo. O link só funciona enquanto o QR estiver aberto no PC.</p></div></body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)
            return
        caminho = Path(ln["arquivo"])
        try:
            tam = caminho.stat().st_size
        except OSError:
            return self._nao(404, "O vídeo não está mais no PC.")
        ini, fim = 0, tam - 1
        faixa = self.headers.get("Range") or ""
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", faixa.strip())
        parcial = False
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                ini = int(m.group(1))
                fim = int(m.group(2)) if m.group(2) else tam - 1
            else:
                ini = max(0, tam - int(m.group(2)))
            fim = min(fim, tam - 1)
            if ini > fim:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{tam}")
                self.end_headers()
                return
            parcial = True
        self.send_response(206 if parcial else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fim - ini + 1))
        self.send_header("Cache-Control", "no-store")
        if "baixar=1" in self.path:
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(ln['nome'])}")
        if parcial:
            self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with _trava:
            ln["baixou"] = True
        try:
            with open(caminho, "rb") as f:
                f.seek(ini)
                falta = fim - ini + 1
                while falta > 0:
                    b = f.read(min(256 * 1024, falta))
                    if not b:
                        break
                    self.wfile.write(b)
                    falta -= len(b)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass


def _subir(ip: str) -> int:
    if _srv.get("servidor") is not None and _srv.get("ip") == ip:
        return _srv["porta"]
    _parar()
    ultimo = None
    for porta in (PORTA, PORTA + 1, PORTA + 2, 0):
        try:
            srv = ThreadingHTTPServer((ip, porta), _Pedido)
            break
        except OSError as e:
            ultimo = e
    else:
        raise ErroCelular(f"Não consegui abrir a porta para o celular ({ultimo}).")
    srv.daemon_threads = True
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True)
    t.start()
    _srv.update(servidor=srv, thread=t, ip=ip, porta=srv.server_address[1])
    threading.Thread(target=_vigia, daemon=True).start()
    return _srv["porta"]


def _vigia() -> None:
    while _srv.get("servidor") is not None:
        time.sleep(5)
        _limpar_expirados()


def qr_svg(texto: str) -> str | None:
    try:
        import segno
    except ImportError:
        return None
    import io
    buf = io.StringIO()
    segno.make(texto, error="m").save(buf, kind="svg", scale=8, border=2, dark="#111111", light="#ffffff",
                                      xmldecl=False, svgns=True)
    return buf.getvalue()


def abrir(arquivo: str, nome: str) -> dict:
    """Cria o link temporário para `arquivo` e devolve {token, url, qr_svg, expira_em, ip}."""
    p = Path(arquivo)
    if not p.exists():
        raise ErroCelular("O vídeo não está mais no PC.")
    ip = ip_da_rede()
    if not ip:
        raise ErroCelular("O PC não está numa rede Wi-Fi/cabo de casa (sem IP de rede local). Conecte o PC e o "
                          "celular na mesma rede e tente de novo.")
    porta = _subir(ip)
    tok = secrets.token_urlsafe(18)
    agora = time.time()
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", nome or p.name).strip() or p.name
    if not nome.lower().endswith(p.suffix.lower()):
        nome += p.suffix.lower()
    with _trava:
        _links[tok] = {"arquivo": str(p), "nome": nome, "criado": agora, "sinal": agora,
                       "expira": agora + VALIDADE_S, "baixou": False}
    url = f"http://{ip}:{porta}/v/{tok}"
    return {"token": tok, "url": url, "qr_svg": qr_svg(url), "expira_em": agora + VALIDADE_S, "ip": ip,
            "porta": porta}


def manter(token: str) -> dict | None:
    _limpar_expirados()
    with _trava:
        ln = _links.get(token)
        if not ln:
            return None
        ln["sinal"] = time.time()
        return {"ativo": True, "expira_em": ln["expira"], "baixou": ln["baixou"]}


def fechar(token: str) -> None:
    with _trava:
        _links.pop(token, None)
    _limpar_expirados()


def ativo() -> bool:
    return _srv.get("servidor") is not None


def nome_seguro(texto: str) -> str:
    return unquote(texto)
