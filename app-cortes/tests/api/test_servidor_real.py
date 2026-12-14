"""Servidor de verdade (uvicorn numa porta livre de 127.0.0.1), por socket: envio grande com content-length e
"chunked" é recusado logo (sem encher o TEMP), envio pequeno com nome acentuado chega à rota (400 amigável para o
que não é mídia, nunca 500), host desconhecido é recusado e vários pedidos ao mesmo tempo são atendidos."""
import json
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest

from cortes_app import memes_api


def _get(url, **headers):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_saude_e_host(servidor_real):
    st, corpo = _get(f"{servidor_real.url}/api/saude")
    assert st == 200 and json.loads(corpo)["app"] == "estudio-de-cortes"
    st, _ = _get(f"{servidor_real.url}/api/saude", Host="site-malicioso.com")
    assert st == 400, "outro nome de host (DNS rebinding) é recusado"


def _enviar(porta, tam, chunked, nome="Vídeo do passageiro (1).mp4", tempo=30):
    b = "----WebKitFormBoundaryABC"
    head = (f"--{b}\r\nContent-Disposition: form-data; name=\"nome\"\r\n\r\nRisada ção\r\n"
            f"--{b}\r\nContent-Disposition: form-data; name=\"arquivo\"; filename=\"{nome}\"\r\n"
            f"Content-Type: video/mp4\r\n\r\n").encode("utf-8")
    tail = f"\r\n--{b}--\r\n".encode()
    s = socket.create_connection(("127.0.0.1", porta))
    s.settimeout(tempo)
    h = (f"POST /api/memes/upload HTTP/1.1\r\nHost: 127.0.0.1:{porta}\r\nOrigin: http://127.0.0.1:{porta}\r\n"
         f"Content-Type: multipart/form-data; boundary={b}\r\n")
    h += "Transfer-Encoding: chunked\r\n\r\n" if chunked else f"Content-Length: {len(head) + tam + len(tail)}\r\n\r\n"
    s.sendall(h.encode())

    resp = bytearray()

    def ler():               # lê a resposta enquanto envia: no Windows o RST do servidor apaga o que não foi lido
        try:
            while b"\r\n\r\n" not in resp:
                c = s.recv(4096)
                if not c:
                    return
                resp.extend(c)
        except OSError:
            pass
    leitor = threading.Thread(target=ler, daemon=True)
    leitor.start()

    def manda(d):
        s.sendall((f"{len(d):x}\r\n".encode() + d + b"\r\n") if chunked else d)
    enviado = 0
    t0 = time.time()
    try:
        manda(head)
        bloco = b"\1" * (1 << 20)
        while enviado < tam and not resp:
            manda(bloco)
            enviado += len(bloco)
        if not resp:
            manda(tail)
            if chunked:
                s.sendall(b"0\r\n\r\n")
    except OSError:
        pass                                    # o servidor cortou a conexão: é o esperado para envio grande
    leitor.join(tempo)
    s.close()
    resp = bytes(resp)
    linha = resp.decode(errors="replace").split("\r\n")[0]
    return linha, enviado, time.time() - t0


@pytest.mark.parametrize("chunked", [False, True], ids=["content-length", "chunked"])
def test_envio_grande_recusado_rapido(servidor_real, monkeypatch, chunked):
    monkeypatch.setattr(memes_api, "LIMITE_UPLOAD", 1 << 20)
    linha, enviado, dt = _enviar(servidor_real.porta, 60 << 20, chunked)
    assert " 413 " in linha + " ", f"resposta: {linha!r} depois de {enviado >> 20} MB"
    assert dt < 25


def test_envio_pequeno_estragado_responde_400(servidor_real, monkeypatch):
    monkeypatch.setattr(memes_api, "LIMITE_UPLOAD", 1 << 20)
    linha, _, _ = _enviar(servidor_real.porta, 200 * 1024, chunked=True)
    assert " 400 " in linha + " ", linha            # bytes 0x01 não são áudio: erro amigável, nunca 500


def test_pedidos_ao_mesmo_tempo(servidor_real):
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda _: _get(f"{servidor_real.url}/api/config")[0], range(16)))
    assert res == [200] * 16
