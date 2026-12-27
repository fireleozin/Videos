"""Postar no Instagram, contra uma Meta de mentira que cai nos piores momentos. A conta que importa: quantas vezes o vídeo saiu."""
import json
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from cortes_app import segredos
from cortes_app.redes import base, contas, copia_envio, meta, postagens

CHAVE = "EAA" + "chave" * 6
PAGINA = "EAA" + "pagina" * 6


class Meta:
    """O bastante da Meta: containers, envio, publicação e lista de posts. `cair`: em que pedido a resposta some."""

    def __init__(self):
        self.containers, self.posts, self.cair, self.vistos, self.erro = {}, [], set(), [], None
        self.permissoes, self.vence = list(meta.PRECISA), 0
        self.paginas = [{"id": "10", "name": "Página", "access_token": PAGINA, "instagram_business_account": {"id": "77", "username": "canal"}}]
        dono = self

        class H(BaseHTTPRequestHandler):
            def _responder(self):
                u = urlparse(self.path)
                n = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(n) if n else b""
                dono.vistos.append((self.command, self.path, self.headers.get("Authorization")))
                q = {k: v[0] for k, v in parse_qs(u.query if self.command == "GET" else corpo.decode("latin-1") if n < 9999 else "").items()}
                partes = u.path.strip("/").split("/")
                codigo, d, some = dono.tratar(self.command, partes, q, corpo, self.headers)
                if some:
                    self.connection.close()
                    return
                b = json.dumps(d).encode()
                self.send_response(codigo)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            do_GET = do_POST = _responder

            def log_message(self, *a):
                pass
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.handle_error = lambda *a: None
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_port}"

    def tratar(self, metodo, partes, q, corpo, cab):
        if self.erro:
            return 400, {"error": {"code": self.erro, "message": "segredo " + PAGINA}}, False
        fim = partes[-1]
        if partes[0] == "ig-api-upload":
            self.containers[fim]["bytes"] = len(corpo)
            return 200, {"success": len(corpo) == int(cab["file_size"])}, "envio" in self.cair
        if fim == "permissions":
            return 200, {"data": [{"permission": p, "status": "granted"} for p in self.permissoes]}, False
        if fim == "accounts":
            return 200, {"data": self.paginas}, False
        if fim == "debug_token":
            return 200, {"data": {"expires_at": self.vence}}, False
        if fim == "media" and metodo == "POST":
            i = f"c{len(self.containers) + 1}"
            self.containers[i] = {"legenda": q["caption"], "status": "FINISHED"}
            return 200, {"id": i}, False
        if fim == "media":
            return 200, {"data": self.posts}, False
        if fim == "media_publish":
            if "antes" in self.cair:
                return 0, {}, True
            c = self.containers[q["creation_id"]]
            assert c["status"] == "FINISHED" and c.get("bytes"), "publicou um container que não estava pronto"
            c["status"] = "PUBLISHED"
            self.posts.insert(0, {"id": f"post{len(self.posts) + 1}", "caption": c["legenda"], "permalink": "https://www.instagram.com/reel/x/",
                                  "timestamp": datetime.fromtimestamp(base.agora(), timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")})
            return 200, {"id": self.posts[0]["id"]}, "depois" in self.cair
        if fim in self.containers:
            return 200, {"status_code": self.containers[fim]["status"]}, "status" in self.cair
        return 200, {"permalink": "https://www.instagram.com/reel/x/"}, False


@pytest.fixture
def rede(app_isolado, monkeypatch, tmp_path):
    m = Meta()
    m.agora = time.time()
    monkeypatch.setattr(base, "agora", lambda: m.agora)
    monkeypatch.setattr(meta, "GRAPH", m.url)
    monkeypatch.setattr(meta, "ENVIO", m.url)
    m.video = tmp_path / "C1.mp4"
    m.video.write_bytes(b"v" * 3_000_000)
    monkeypatch.setattr(copia_envio, "preparar", lambda arq: (Path(arq), {}))
    m.avisos = []
    monkeypatch.setattr(postagens, "_ao_publicar", m.avisos.append)
    contas.olhar_chave("c1", CHAVE)
    contas.escolher("c1", "77")
    yield m
    m.srv.shutdown()


def _aprovar(m, em=0.0, item="C1", legenda="Meu corte #a", **k):
    return postagens.aprovar("c1", "lote1", item, k.get("versao", "unica"), str(k.get("video", m.video)), "Meu corte", legenda, m.agora + em if em else 0)


def _um(ident):
    return next(i for i in postagens.listar() if i["id"] == ident)


def _girar(m, ident, ate=("publicado", "parado", "duvida", "cancelado"), voltas=80, passo=70):
    for _ in range(voltas):
        postagens.rodada()
        if _um(ident)["estado"] in ate:
            break
        m.agora += passo
    return _um(ident)


def test_posta_uma_vez_na_hora_e_marca(rede):
    i = _aprovar(rede, em=3 * 3600)
    postagens.rodada()
    assert _um(i["id"])["estado"] == "aguardando" and not rede.containers, "cedo demais para preparar"
    rede.agora += 2.5 * 3600
    for _ in range(4):
        postagens.rodada()
        rede.agora += 20
    assert _um(i["id"])["estado"] == "pronto" and not rede.posts, "pronto, mas ainda não é a hora"
    rede.agora += 1800
    fim = _girar(rede, i["id"])
    assert fim["estado"] == "publicado" and fim["url"] and len(rede.posts) == 1 and rede.containers["c1"]["bytes"] == 3_000_000
    assert [a["item_id"] for a in rede.avisos] == ["C1"]
    for _ in range(5):
        rede.agora += 9999
        postagens.rodada()
    assert len(rede.posts) == 1
    with pytest.raises(base.ErroRede, match="já saiu"):
        _aprovar(rede)


def test_resposta_perdida_depois_de_postar_nao_posta_de_novo(rede):
    i = _aprovar(rede)
    rede.cair = {"depois"}
    fim = _girar(rede, i["id"])
    assert fim["estado"] == "publicado" and fim["url"] and len(rede.posts) == 1 and len(rede.avisos) == 1


def test_internet_caiu_antes_de_postar_posta_quando_volta(rede):
    i = _aprovar(rede)
    rede.cair = {"antes"}
    for _ in range(9):
        postagens.rodada()
        rede.agora += 130
    assert not rede.posts
    rede.cair = set()
    assert _girar(rede, i["id"])["estado"] == "publicado" and len(rede.posts) == 1


@pytest.mark.parametrize("saiu", [True, False])
def test_queda_de_luz_no_passo_sem_volta(rede, monkeypatch, saiu):
    """O app morre exatamente no publicar. Ao abrir, a fila diz "publicando": ele pergunta, não repete."""
    i = _aprovar(rede)
    de_verdade = meta.publicar

    def morre(*a):
        if saiu:
            de_verdade(*a)
        raise KeyboardInterrupt
    monkeypatch.setattr(meta, "publicar", morre)
    with pytest.raises(KeyboardInterrupt):
        _girar(rede, i["id"])
    assert _um(i["id"])["estado"] == "publicando" and len(rede.posts) == int(saiu)
    monkeypatch.setattr(meta, "publicar", de_verdade)
    assert _girar(rede, i["id"])["estado"] == "publicado" and len(rede.posts) == 1


def test_queda_entre_as_duas_copias_da_fila(rede, monkeypatch):
    i = _aprovar(rede)
    while _um(i["id"])["estado"] != "pronto":
        postagens.rodada()
        rede.agora += 20
    vezes, uma = [], base._gravar_uma

    def cai(caminho, texto):
        vezes.append(caminho)
        if len(vezes) == 2:
            raise KeyboardInterrupt
        uma(caminho, texto)
    monkeypatch.setattr(base, "_gravar_uma", cai)
    with pytest.raises(KeyboardInterrupt):
        postagens.rodada()
    assert not rede.posts, "só publica depois das duas cópias gravadas"
    monkeypatch.setattr(base, "_gravar_uma", uma)
    postagens._arq().write_text("{estragado", encoding="utf-8")
    assert _girar(rede, i["id"])["estado"] == "publicado" and len(rede.posts) == 1


def test_fila_estragada_para_tudo_em_vez_de_esquecer(rede):
    _aprovar(rede)
    for p in base.pasta().glob("postagens*.json"):
        p.write_text("", encoding="utf-8")
    with pytest.raises(base.ErroRede, match="não abriu"):
        postagens.rodada()
    with pytest.raises(base.ErroRede):
        _aprovar(rede)
    assert not rede.posts and not postagens.ocupada()


def test_rede_que_nao_sabe_dizer_vira_pergunta_para_a_pessoa(rede):
    i = _aprovar(rede)
    rede.cair = {"antes", "status"}
    while _um(i["id"])["estado"] != "processando":
        postagens.rodada()
    rede.cair = {"antes"}
    while _um(i["id"])["estado"] != "publicando":
        postagens.rodada()
        rede.agora += 20
    rede.containers["c1"]["status"] = "EXPIRED"
    assert _girar(rede, i["id"])["estado"] == "duvida"
    with pytest.raises(base.ErroRede):
        postagens.tentar_de_novo(i["id"])
    with pytest.raises(base.ErroRede):
        _aprovar(rede)
    rede.cair = set()
    assert postagens.responder(i["id"], False)["estado"] == "parado"
    postagens.tentar_de_novo(i["id"])
    assert _girar(rede, i["id"])["estado"] == "publicado" and len(rede.posts) == 1


def test_envio_interrompido_recomeca_e_cancelar_no_meio(rede):
    i = _aprovar(rede)
    rede.cair = {"envio"}
    postagens.rodada()
    assert _um(i["id"])["estado"] == "aguardando" and _um(i["id"])["tentativas"] == 1
    rede.cair = set()
    j = _aprovar(rede, item="C2")
    postagens.cancelar(j["id"])
    assert _girar(rede, i["id"])["estado"] == "publicado" and [p["caption"] for p in rede.posts] == ["Meu corte #a"]
    with pytest.raises(base.ErroRede, match="Não dá mais"):
        postagens.cancelar(i["id"])
    _aprovar(rede, item="C2")                       # cancelado pode ser aprovado de novo


def test_cancelar_enquanto_o_arquivo_sobe(rede, monkeypatch):
    i = _aprovar(rede)
    enviar = meta.enviar

    def com_cancelamento(envio, chave, arq, progresso=None, parar=None):
        postagens.cancelar(i["id"])
        enviar(envio, chave, arq, progresso, parar)
    monkeypatch.setattr(meta, "enviar", com_cancelamento)
    postagens.rodada()
    assert _um(i["id"])["estado"] == "cancelado"
    rede.agora += 5000
    postagens.rodada()
    assert not rede.posts


def test_video_trocado_depois_de_aprovado_nao_sai(rede):
    i = _aprovar(rede)
    rede.video.write_bytes(b"outro" * 9)
    fim = _girar(rede, i["id"])
    assert fim["estado"] == "parado" and "mudou" in fim["erro"] and not rede.containers


def test_pc_desligado_na_hora_pergunta_antes_de_postar_tarde(rede):
    i = _aprovar(rede, em=3600)
    rede.agora += 6 * 3600
    fim = _girar(rede, i["id"])
    assert fim["estado"] == "parado" and "Passou da hora" in fim["erro"] and not rede.posts
    postagens.tentar_de_novo(i["id"])
    assert _girar(rede, i["id"])["estado"] == "publicado"


def test_trocar_de_conta_nao_posta_na_outra(rede):
    i = _aprovar(rede)
    rede.paginas[0]["instagram_business_account"] = {"id": "88", "username": "outra"}
    contas.olhar_chave("c1", CHAVE)
    contas.escolher("c1", "88")
    assert _girar(rede, i["id"])["estado"] == "parado" and not rede.posts


def test_dois_videos_com_o_mesmo_texto(rede):
    a, b = _aprovar(rede), _aprovar(rede, item="C2")
    assert _girar(rede, a["id"])["estado"] == "publicado"
    rede.cair = {"antes"}
    for _ in range(3):
        postagens.rodada()
        rede.agora += 30
    rede.cair = set()
    assert _girar(rede, b["id"])["estado"] == "publicado" and len(rede.posts) == 2, "o post do primeiro não vale como o do segundo"


def test_chave_recusada_pede_para_conectar_e_nada_vaza(rede):
    i = _aprovar(rede)
    rede.erro = 190
    fim = _girar(rede, i["id"])
    assert fim["estado"] == "parado" and "Conecte a conta de novo" in fim["erro"] and contas.estado("c1")["recusada"]
    tudo = json.dumps([postagens.listar(), contas.estado("c1")]) + "".join(p.read_text(encoding="utf-8") for p in base.pasta().glob("*.json"))
    assert PAGINA not in tudo and CHAVE not in tudo and PAGINA in segredos.valores_para_redigir()
    assert all(CHAVE not in c and (PAGINA not in c or "debug_token" in c) for _m, c, _a in rede.vistos), "a chave nunca vai no endereço"


def test_chave_colada_diz_o_que_falta(rede):
    rede.permissoes = ["pages_show_list", "instagram_basic"]
    with pytest.raises(base.ErroRede, match="instagram_content_publish"):
        contas.olhar_chave("c1", CHAVE)
    rede.permissoes = list(meta.PRECISA)
    rede.vence = int(rede.agora) + 3600
    with pytest.raises(base.ErroRede, match="Estender token"):
        contas.olhar_chave("c1", CHAVE)
    rede.paginas = [{"id": "1", "name": "P", "access_token": "x"}]
    with pytest.raises(base.ErroRede, match="nenhum Instagram profissional"):
        contas.olhar_chave("c1", CHAVE)
    rede.paginas = []
    with pytest.raises(base.ErroRede, match="nenhuma Página"):
        contas.olhar_chave("c1", CHAVE)


def test_texto_e_hora_que_o_instagram_recusaria(rede):
    for legenda in ("x" * 2201, "#a " * 31, "@a " * 21):
        with pytest.raises(base.ErroRede):
            _aprovar(rede, legenda=legenda)
    with pytest.raises(base.ErroRede, match="já passou"):
        _aprovar(rede, em=-3600)


# ---------------------------------------------------------------- rotas e o resto do app
@pytest.fixture
def cliente(rede, monkeypatch):
    from fastapi.testclient import TestClient

    from cortes_app import canais, config, servidor
    from cortes_app.redes import api
    config.salvar(dict(config.carregar(), postar_instagram=True))
    canal = canais.canal_do_lote({}, config.carregar())
    contas.olhar_chave(canal, CHAVE)
    contas.escolher(canal, "77")
    pasta = config.LOTES / "l1"
    pasta.mkdir(parents=True)
    rede.video = pasta / "C1.mp4"
    rede.video.write_bytes(b"v" * 3_000_000)
    (pasta / "lote.json").write_text(json.dumps({"modo": "cortes", "criado": 1}), encoding="utf-8")
    (pasta / "plano.json").write_text(json.dumps({"cortes": [{"id": "C1", "titulo": "Meu corte", "arquivo": str(rede.video)}]}), encoding="utf-8")
    monkeypatch.setattr(postagens, "_ao_publicar", api.marcar_postado)
    c = TestClient(servidor.app, base_url="http://127.0.0.1:8765")
    return c


def test_da_tela_ate_marcar_como_postado(rede, cliente):
    pedido = {"lote": "l1", "item_id": "C1", "legenda": "oi", "conta": "77"}
    assert cliente.post("/api/redes/instagram/postagens", json={**pedido, "conta": "outra"}).status_code == 409
    r = cliente.post("/api/redes/instagram/postagens", json=pedido)
    assert r.status_code == 200, r.text
    assert cliente.post("/api/redes/instagram/postagens", json=pedido).status_code == 400, "não entra duas vezes"
    _girar(rede, r.json()["id"])
    d = cliente.get("/api/redes/instagram").json()
    assert d["postagens"][0]["estado"] == "publicado" and next(iter(d["contas"].values()))["usuario"] == "canal"
    assert str(rede.video) not in json.dumps(d) and PAGINA not in json.dumps(d)
    corte = next(c for c in cliente.get("/api/cortes").json() if c["item_id"] == "C1")
    assert corte["postado_em"].get("reels") is True


def test_rotas_de_conta_e_de_resposta(rede, cliente):
    r = cliente.post("/api/redes/instagram/chave", json={"chave": CHAVE})
    assert r.json()["contas"][0]["usuario"] == "canal" and PAGINA not in r.text
    assert cliente.post("/api/redes/instagram/chave", json={"chave": ""}).status_code == 400
    i = cliente.post("/api/redes/instagram/postagens", json={"lote": "l1", "item_id": "C1", "legenda": "oi", "conta": "77", "quando": "2099-01-01T10:00"})
    assert i.status_code == 400
    amanha = datetime.fromtimestamp(rede.agora + 86400).strftime("%Y-%m-%dT%H:%M")
    i = cliente.post("/api/redes/instagram/postagens", json={"lote": "l1", "item_id": "C1", "legenda": "oi", "conta": "77", "quando": amanha}).json()
    assert cliente.post(f"/api/redes/instagram/postagens/{i['id']}/responder", json={"saiu": "false"}).status_code == 400
    assert cliente.post(f"/api/redes/instagram/postagens/{i['id']}/cancelar").status_code == 200
    assert cliente.delete("/api/redes/instagram/conta").status_code == 200 and list(cliente.get("/api/redes/instagram").json()["contas"]) == ["c1"]


@pytest.mark.parametrize("marca", [{"postado_em": {"reels": True}}, {"postado": True}, {"descartado": True}])
def test_marcar_a_mao_tira_da_fila_para_nao_sair_duas_vezes(rede, cliente, marca):
    """Premissas: ele posta pelo celular na rua um vídeo que estava agendado no PC."""
    i = cliente.post("/api/redes/instagram/postagens", json={"lote": "l1", "item_id": "C1", "legenda": "oi", "conta": "77"}).json()
    r = cliente.put("/api/cortes/l1/C1", json=marca)
    assert r.json()["agendamento"] == "cancelado"
    assert _girar(rede, i["id"])["estado"] == ("cancelado" if "descartado" in marca else "publicado") and not rede.posts
    pedido = {"lote": "l1", "item_id": "C1", "legenda": "oi", "conta": "77"}
    assert cliente.post("/api/redes/instagram/postagens", json=pedido).status_code == 409, "tela velha aberta não aprova vídeo já postado"
    cliente.put("/api/cortes/l1/C1", json={k: ({"reels": False} if k == "postado_em" else False) for k in marca})
    assert cliente.post("/api/redes/instagram/postagens", json=pedido).status_code == 200, "desmarcou: pode de novo"
    assert cliente.put("/api/cortes/l1/C1", json={"titulo": "x"}).json() == {"ok": True}


def test_pc_so_fica_acordado_perto_dos_posts(rede):
    assert not postagens.segurar_acordado()
    i = _aprovar(rede, em=40 * 3600)
    assert not postagens.segurar_acordado()
    rede.agora += 30 * 3600
    assert postagens.segurar_acordado()
    postagens.cancelar(i["id"])
    assert not postagens.segurar_acordado()


def test_diagnostico_esconde_os_acessos_das_redes():
    from cortes_app import diagnostico
    x = "Zz9" * 8
    for t in (f"EAA{x}", f"ya29.{x}", f"1//0{x}", f"GOCSPX-{x}", f"act.{x}", f"Authorization: OAuth {x}", f"Authorization: Bearer {x}",
              f'"access_token": "{x}"', f"token_pagina={x}"):
        assert x not in diagnostico.redigir(t), t
    assert diagnostico.redigir("O corte saiu com 45 segundos") == "O corte saiu com 45 segundos"


# ---------------------------------------------------------------- o que o crítico quebrou
@pytest.mark.parametrize("cod", [4, -1, 200, 9])
def test_meta_publica_e_responde_erro_nao_sai_duas_vezes(rede, cod):
    orig, n = rede.tratar, []

    def tratar(metodo, partes, q, corpo, cab):
        if partes[-1] == "media_publish":
            n.append(1)
            if rede.containers[q["creation_id"]]["status"] == "FINISHED":
                orig(metodo, partes, q, corpo, cab)
            return 400, {"error": {"code": cod}}, False
        return orig(metodo, partes, q, corpo, cab)
    rede.tratar = tratar
    i = _aprovar(rede)
    assert _girar(rede, i["id"])["estado"] == "publicado" and len(rede.posts) == 1 and len(n) == 1


def test_recusa_de_verdade_para_com_o_motivo_e_limite_espera(rede):
    """A rede confirma que NÃO saiu: recusa vira parado; limite espera uma hora e tenta o mesmo envio."""
    orig, cod = rede.tratar, [100]

    def tratar(metodo, partes, q, corpo, cab):
        if partes[-1] == "media_publish" and cod[0]:
            return 400, {"error": {"code": cod[0], "error_user_msg": "Texto proibido"}}, False
        return orig(metodo, partes, q, corpo, cab)
    rede.tratar = tratar
    i = _aprovar(rede)
    fim = _girar(rede, i["id"])
    assert fim["estado"] == "parado" and "Texto proibido" in fim["erro"] and not rede.posts
    cod[0] = 4
    j = _aprovar(rede, item="C2")
    for _ in range(14):
        postagens.rodada()
        rede.agora += 130
    assert _um(j["id"])["estado"] == "pronto" and "esperar" in _um(j["id"])["erro"]
    cod[0] = 0
    assert _girar(rede, j["id"])["estado"] == "publicado" and len(rede.posts) == 1


def _ate_publicando(rede):
    i = _aprovar(rede)
    rede.cair = {"antes"}
    while _um(i["id"])["estado"] != "publicando":
        postagens.rodada()
        rede.agora += 20
    rede.cair = set()
    rede.agora += 100
    return i


def test_chaves_presas_ou_erro_estranho_nao_matam_a_fila(rede, monkeypatch):
    i = _ate_publicando(rede)
    ler = segredos.ler

    def preso(*a, **k):
        raise segredos.ErroArquivoPreso("preso")
    monkeypatch.setattr(segredos, "ler", preso)
    postagens.rodada()
    assert _um(i["id"])["estado"] == "publicando"
    monkeypatch.setattr(segredos, "ler", ler)
    voltas = []
    monkeypatch.setattr(postagens, "rodada", lambda: voltas.append(1) or (_ for _ in ()).throw(ValueError("estranho")))
    monkeypatch.setattr(postagens, "_thread", None)
    monkeypatch.setattr(postagens._parar, "wait", lambda t: time.sleep(0.01))
    monkeypatch.setattr(postagens._acorda, "wait", lambda t: time.sleep(0.01))
    postagens.iniciar()
    time.sleep(0.4)
    assert postagens._thread.is_alive() and len(voltas) > 2
    postagens.parar()
    postagens._thread.join(5)
    postagens._parar.clear()


def test_post_da_conta_antiga_nao_estraga_a_nova(rede):
    i = _aprovar(rede)
    rede.paginas[0]["instagram_business_account"] = {"id": "88", "username": "outra"}
    contas.olhar_chave("c1", CHAVE)
    contas.escolher("c1", "88")
    assert _girar(rede, i["id"])["estado"] == "parado" and not contas.estado("c1")["recusada"]
    _aprovar(rede, item="C9")


def test_fechar_a_janela_nao_encerra_com_post_marcado(rede, cliente):
    from cortes_app import servidor
    assert not servidor.manter_aberto()
    i = _aprovar(rede, em=40 * 3600)
    assert servidor.manter_aberto() and servidor.posts_marcados() and not servidor.trabalho_ativo()
    postagens.cancelar(i["id"])
    assert not servidor.manter_aberto()


def test_duvida_marcada_a_mao_e_desmarcada_volta_a_ser_duvida(rede, cliente):
    i = cliente.post("/api/redes/instagram/postagens", json={"lote": "l1", "item_id": "C1", "legenda": "oi", "conta": "77"}).json()
    postagens._mexer(i["id"], estado="duvida")
    cliente.put("/api/cortes/l1/C1", json={"postado_em": {"reels": True}})
    assert _um(i["id"])["estado"] == "publicado"
    cliente.put("/api/cortes/l1/C1", json={"postado_em": {"reels": False}})
    assert _um(i["id"])["estado"] == "duvida"


def test_nao_vou_postar_vale_so_para_aquela_versao(rede):
    a, b = _aprovar(rede, versao="curta"), _aprovar(rede, versao="unica")
    postagens.resolvido_a_mao("lote1", "C1", False, "unica")
    assert (_um(a["id"])["estado"], _um(b["id"])["estado"]) == ("aguardando", "cancelado")
    c = _aprovar(rede, versao="unica")
    postagens.resolvido_a_mao("lote1", "C1", True)
    assert {_um(a["id"])["estado"], _um(c["id"])["estado"]} == {"publicado"}


def test_fila_ilegivel_nao_deixa_dizer_que_marcou(rede, cliente, monkeypatch):
    cliente.post("/api/redes/instagram/postagens", json={"lote": "l1", "item_id": "C1", "legenda": "oi", "conta": "77"})
    monkeypatch.setattr(base, "ler_firme", lambda *a: (_ for _ in ()).throw(base.ErroRede("não abriu")))
    assert cliente.put("/api/cortes/l1/C1", json={"postado_em": {"reels": True}}).status_code == 503
    assert cliente.get("/api/redes/instagram").status_code == 400, "a tela mostra o erro"
    assert cliente.put("/api/cortes/l1/C1", json={"titulo": "x"}).status_code == 200


def test_outro_post_com_o_mesmo_texto_vira_duvida_e_nao_certeza(rede):
    i = _ate_publicando(rede)
    rede.posts.append({"id": "outro", "caption": "Meu corte #a", "permalink": "u",
                       "timestamp": datetime.fromtimestamp(rede.agora, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")})
    assert _girar(rede, i["id"])["estado"] == "duvida"


def test_relogio_do_pc_que_volta_nao_congela_a_fila(rede):
    i = _ate_publicando(rede)
    postagens._mexer(i["id"], proxima_em=rede.agora + 120)
    rede.agora -= 30 * 86400
    postagens.rodada()
    assert _um(i["id"])["perguntas"] == 1


def test_dois_processos_nao_publicam_o_mesmo(rede, monkeypatch):
    i = _aprovar(rede)
    while _um(i["id"])["estado"] != "pronto":
        postagens.rodada()
        rede.agora += 20
    velho = next(dict(x) for x in postagens._ler()["itens"])
    postagens.rodada()
    postagens._passo(velho)                                  # o outro processo tinha lido "pronto" antes
    assert len(rede.posts) == 1 and _um(i["id"])["estado"] == "publicado"
    trava = Path(str(postagens._arq()) + ".trava")
    trava.write_text("de outro processo")
    monkeypatch.setattr("cortes_app.config.trava.__init__.__defaults__", (0.1, 30.0))
    with pytest.raises(base.ErroRede, match="ocupada"):
        postagens._mexer(i["id"], estado="parado")


@pytest.mark.parametrize("saiu, fim", [(True, "publicado"), (False, "cancelado")])
def test_marcou_a_mao_enquanto_o_app_conferia(rede, saiu, fim):
    """Crítico, 2ª rodada: o app confirmava que o DELE não saiu e publicava por cima do que a pessoa já tinha postado."""
    i = _ate_publicando(rede)
    assert postagens.resolvido_a_mao("lote1", "C1", saiu) == "tarde"
    assert _girar(rede, i["id"])["estado"] == fim and not rede.posts
    rede.agora += 9999
    postagens.rodada()
    assert not rede.posts


def test_marcou_a_mao_e_a_rede_nao_sabe(rede):
    i = _ate_publicando(rede)
    postagens.resolvido_a_mao("lote1", "C1", True)
    rede.containers["c1"]["status"] = "EXPIRED"
    fim = _girar(rede, i["id"], ate=("publicado", "duvida", "parado"))
    assert fim["estado"] == "publicado" and fim["a_mao"]
    postagens.desmarcado_a_mao("lote1", "C1")
    assert _um(i["id"])["estado"] == "duvida"


def test_falta_de_resposta_nao_conta_como_confirmacao(rede):
    i = _ate_publicando(rede)
    rede.cair = {"antes", "status"}
    for _ in range(4):
        postagens.rodada()
        rede.agora += 130
    rede.cair = {"antes"}
    postagens.rodada()
    assert _um(i["id"])["estado"] == "publicando"
