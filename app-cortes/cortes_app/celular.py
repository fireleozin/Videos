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
from urllib.parse import quote

PORTA = int(os.environ.get("CORTES_PORTA_CELULAR", "8767"))
SEM_SINAL_S = 45
VALIDADE_S = 15 * 60
VALIDADE_DIA_S = 60 * 60        # 1.8.3: baixar os vídeos do dia e programar um por um leva mais que 15 min

_links: dict = {}          # token -> {arquivo, nome, criado, sinal, expira, baixou} ou {itens: [...], dia} (o dia todo)
_trava = threading.Lock()
# subir/parar o servidor é atômico (_trava_srv) e cada servidor tem uma geração: o vigia de um servidor antigo nunca
# para um servidor novo, e ninguém para o servidor enquanto existe link (a checagem de "vazio" é refeita dentro da trava)
_trava_srv = threading.RLock()
_srv: dict = {"servidor": None, "thread": None, "ip": None, "porta": None, "geracao": 0}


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
            if agora > ln["expira"] or agora - ln["sinal"] > ln.get("sem_sinal", SEM_SINAL_S):
                _links.pop(tok, None)
        vazio = not _links
    if vazio:
        _parar(so_se_vazio=True)


def _parar(so_se_vazio: bool = False, geracao: int | None = None) -> None:
    with _trava_srv:
        if so_se_vazio:
            with _trava:
                if _links:              # um link novo chegou nesse meio tempo: o servidor fica
                    return
        if geracao is not None and geracao != _srv["geracao"]:
            return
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
        m = re.fullmatch(r"/v/([A-Za-z0-9_\-]{16,64})(?:/(\d{1,3}))?(/arquivo)?", self.path.split("?")[0])
        if not m:
            return None, None
        _limpar_expirados()
        with _trava:
            ln = _links.get(m.group(1))
        if ln and ln.get("itens") is not None:          # link do dia: /v/<token>/<n>/arquivo
            if m.group(2) is None:
                return (ln if not m.group(3) else None), False
            k = int(m.group(2))
            if not m.group(3) or k >= len(ln["itens"]):
                return None, None
            return dict(ln["itens"][k], _pai=ln), True
        if m.group(2) is not None:
            return None, None
        return ln, bool(m.group(3))

    def _pagina_dia(self, ln):
        corpo = pagina_dia(ln, quote(self.path.split("?")[0].rstrip("/"))).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):  # noqa: N802
        ln, arquivo = self._link()
        if not ln:
            return self._nao()
        if not arquivo and ln.get("itens") is not None:
            return self._pagina_dia(ln)
        if not arquivo:
            nome = html.escape(ln["nome"])
            corpo = (
                "<!doctype html><html lang=pt-BR><meta charset=utf-8>"
                "<meta name=viewport content='width=device-width,initial-scale=1'>"
                "<title>Vídeo do Destaq</title>"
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
            (ln.get("_pai") or ln)["baixou"] = True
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
    with _trava_srv:
        if _srv.get("servidor") is not None and _srv.get("ip") == ip:
            return _srv["porta"]
        velho = _srv.get("servidor")
        if velho is not None:            # outro IP (trocou de rede): o antigo para
            _srv.update(servidor=None, ip=None, porta=None)
            threading.Thread(target=lambda: (velho.shutdown(), velho.server_close()), daemon=True).start()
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
        _srv["geracao"] += 1
        _srv.update(servidor=srv, thread=t, ip=ip, porta=srv.server_address[1])
        threading.Thread(target=_vigia, args=(_srv["geracao"],), daemon=True).start()
        return _srv["porta"]


def _vigia(geracao: int, intervalo: float = 5.0) -> None:
    """Vigia DESTE servidor: some quando ele é trocado por outro (geração nova) e nunca para o novo."""
    while True:
        time.sleep(intervalo)
        with _trava_srv:
            if _srv.get("servidor") is None or _srv["geracao"] != geracao:
                return
        _limpar_expirados()


def qr_svg(texto: str) -> str | None:
    try:
        import segno
    except ImportError:
        return None
    import io
    buf = io.BytesIO()
    segno.make(texto, error="m").save(buf, kind="svg", scale=8, border=2, dark="#111111", light="#ffffff",
                                      xmldecl=False, svgns=True)
    return buf.getvalue().decode("utf-8")


def abrir(arquivo: str, nome: str) -> dict:
    """Cria o link temporário para `arquivo` e devolve {token, url, qr_svg, expira_em, ip}."""
    p = Path(arquivo)
    if not p.exists():
        raise ErroCelular("O vídeo não está mais no PC.")
    ip = ip_da_rede()
    if not ip:
        raise ErroCelular("O PC não está numa rede Wi-Fi/cabo de casa (sem IP de rede local). Conecte o PC e o "
                          "celular na mesma rede e tente de novo.")
    tok = secrets.token_urlsafe(18)
    agora = time.time()
    nome = _nome_arquivo(nome, p)
    with _trava:                 # o link existe ANTES de subir o servidor: o vigia nunca o acha vazio no meio
        _links[tok] = {"arquivo": str(p), "nome": nome, "criado": agora, "sinal": agora,
                       "expira": agora + VALIDADE_S, "baixou": False}
    try:
        porta = _subir(ip)
    except ErroCelular:
        with _trava:
            _links.pop(tok, None)
        raise
    url = f"http://{ip}:{porta}/v/{tok}"
    return {"token": tok, "url": url, "qr_svg": qr_svg(url), "expira_em": agora + VALIDADE_S, "ip": ip,
            "porta": porta}


def _nome_arquivo(nome: str, p: Path) -> str:
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", nome or p.name).strip() or p.name
    if not nome.lower().endswith(p.suffix.lower()):
        nome += p.suffix.lower()
    return nome


def abrir_dia(itens: list, dia: str) -> dict:
    """Um link (e um QR) para TODOS os vídeos prontos do dia. itens: [{arquivo, titulo, descricao, hashtags,
    comentario, horario}]. Mesmas regras do link de um vídeo (rede de casa, expira). Devolve {token, url, qr_svg,
    expira, expira_em, ip, porta, itens: [{titulo, descricao, hashtags, comentario, horario, video_url}]}."""
    validos = [dict(x) for x in itens if x.get("arquivo") and Path(x["arquivo"]).exists()]
    if not validos:
        raise ErroCelular("Nenhum vídeo pronto nesse dia.")
    ip = ip_da_rede()
    if not ip:
        raise ErroCelular("O PC não está numa rede Wi-Fi/cabo de casa (sem IP de rede local). Conecte o PC e o "
                          "celular na mesma rede e tente de novo.")
    tok = secrets.token_urlsafe(18)
    agora = time.time()
    for x in validos:
        x["nome"] = _nome_arquivo(f"{(x.get('horario') or '').replace(':', 'h')} {x.get('titulo') or 'video'}"[:70],
                                  Path(x["arquivo"]))
    with _trava:
        _links[tok] = {"itens": validos, "dia": dia, "criado": agora, "sinal": agora,
                       "expira": agora + VALIDADE_DIA_S, "baixou": False,
                       "sem_sinal": 150}        # janela minimizada: o navegador só avisa cerca de uma vez por minuto
    try:
        porta = _subir(ip)
    except ErroCelular:
        with _trava:
            _links.pop(tok, None)
        raise
    url = f"http://{ip}:{porta}/v/{tok}"
    return {"token": tok, "url": url, "qr_svg": qr_svg(url), "expira": agora + VALIDADE_DIA_S,
            "expira_em": agora + VALIDADE_DIA_S, "ip": ip, "porta": porta,
            "itens": [{k: x.get(k, "") for k in ("titulo", "descricao", "hashtags", "comentario", "horario", "versao", "lote", "item_id")}
                      | {"falta": list(x.get("falta") or [])}
                      | {"aprovado_pelo_app": bool(x.get("aprovado_pelo_app"))}
                      | {"video_url": f"{url}/{k}/arquivo"} for k, x in enumerate(validos)]}


# 1.6.2: vídeo que a fila "Analisar e gerar à noite" aprovou sozinha (o Danilo posta por esta página)
SELO_APP = ("<div style='display:inline-block;margin:0 0 10px;padding:4px 10px;border-radius:999px;background:#3a3016;"
            "color:#ffd34d;font-size:13px;font-weight:600'>Aprovado pelo app — confira antes de postar</div>")


def _dia_por_extenso(dia: str) -> str:
    import datetime as _dt
    try:
        d = _dt.date.fromisoformat(dia)
    except ValueError:
        return dia
    return f"{('segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo')[d.weekday()]}, {d:%d/%m}"


def pagina_dia(ln: dict, base: str) -> str:
    """Página do celular com os vídeos do dia: cada um com "Baixar" e "Copiar" para os textos."""
    blocos, quando = [], _dia_por_extenso(str(ln.get("dia") or ""))
    for k, x in enumerate(ln["itens"]):
        textos = []
        tudo = "\n\n".join(v for v in (str(x.get(c) or "").strip() for c in ("titulo", "descricao", "hashtags")) if v)
        if tudo:                                    # Instagram e TikTok têm um campo só: um toque copia tudo
            textos.append(f"<textarea id='t{k}_tudo' readonly aria-label='Texto completo' style='position:absolute;left:-9999px'>{html.escape(tudo)}</textarea>"
                          f"<button onclick=\"copiar('t{k}_tudo',this)\" style='width:100%;margin-top:10px;padding:14px;border-radius:12px;"
                          "border:1px solid #4a5160;background:#2d3340;color:#fff;font-size:16px;font-weight:600'>Copiar tudo</button>")
        for rot, chave in (("Legenda do post", "descricao"), ("Hashtags", "hashtags"), ("Comentário para fixar", "comentario")):
            v = str(x.get(chave) or "").strip()
            if not v:
                continue
            tid = f"t{k}_{chave}"
            textos.append(
                f"<div style='margin-top:10px'><div style='color:#aaa;font-size:13px'>{rot}</div>"
                f"<textarea id='{tid}' readonly rows=3 style='width:100%;box-sizing:border-box;background:#22252c;"
                f"color:#eee;border:1px solid #333;border-radius:8px;padding:8px;font-size:14px'>{html.escape(v)}"
                f"</textarea><button onclick=\"copiar('{tid}',this)\" style='margin-top:4px;padding:10px 14px;"
                "border-radius:10px;border:0;background:#2d3340;color:#fff;font-size:15px'>Copiar</button></div>")
        blocos.append(
            "<div style='background:#1d2027;border-radius:14px;padding:14px;margin:14px 0'>"
            f"<div style='color:#ffd34d;font-weight:700'>{html.escape(quando)} {html.escape(str(x.get('horario') or ''))}</div>"
            + {"curta": "<div style='color:#aaa;font-size:13px'>Versão curta: Reels, TikTok e Shorts</div>",
               "longa": "<div style='color:#aaa;font-size:13px'>Vídeo longo: YouTube</div>"}.get(x.get("versao") or "", "") +
            f"<div style='font-size:17px;font-weight:600;margin:4px 0 10px'>{html.escape(str(x.get('titulo') or ''))}</div>"
            + (SELO_APP if x.get("aprovado_pelo_app") else "") +
            f"<a href='{base}/{k}/arquivo?baixar=1' download='{html.escape(x['nome'])}' style='display:block;"
            "padding:14px;border-radius:12px;background:#ffd34d;color:#111;text-align:center;font-weight:700;"
            "text-decoration:none'>Baixar o vídeo</a>" + "".join(textos) + "</div>")
    return ("<!doctype html><html lang=pt-BR><meta charset=utf-8><meta name=viewport content='width=device-width,"
            "initial-scale=1'><title>Vídeos do dia</title><body style='margin:0;font-family:system-ui,sans-serif;"
            "background:#16181d;color:#f2f2f2'><div style='padding:16px;max-width:560px;margin:auto'>"
            f"<h2 style='font-size:19px'>Vídeos de {html.escape(_dia_por_extenso(str(ln.get('dia') or '')))}</h2>"
            "<p style='color:#aaa;font-size:14px'><b style='color:#fff'>Baixe todos agora</b>, com o QR aberto no PC. Depois deixe esta página aberta para copiar os textos.</p>"
            "<details open style='background:#1d2027;border-radius:14px;padding:12px 14px;font-size:14px;line-height:1.5;color:#ccc'>"
            "<summary style='color:#fff;font-weight:600'>Deixar tudo agendado no Instagram</summary>1. Toque em “Copiar tudo” no vídeo da vez.<br>"
            "2. No Instagram, crie o Reel com o vídeo baixado e cole o texto.<br>3. Procure “Configurações avançadas” e “Programar”, e escolha o dia e o "
            "horário que aparecem em amarelo aqui (se já passaram, use o dia seguinte).<br>Ele sai na hora certa mesmo com o PC e o celular longe. Precisa de conta profissional.</details>"
            + "".join(blocos) +
            "</div><script>function copiar(id,b){var t=document.getElementById(id);t.select();"
            "t.setSelectionRange(0,99999);var ok=false;try{ok=document.execCommand('copy')}catch(e){}"
            "if(!ok&&navigator.clipboard){navigator.clipboard.writeText(t.value);ok=true}"
            "var r=b.dataset.r||(b.dataset.r=b.textContent);b.textContent=ok?'Copiado!':'Segure e copie';setTimeout(function(){b.textContent=r},1800)}"
            "</script></body></html>")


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

