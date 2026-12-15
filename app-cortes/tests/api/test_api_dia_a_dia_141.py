"""1.4.1 (rotas): diagnóstico, exportar com progresso, comentário/resultado do post, vídeo para o celular (QR),
pacote do canal ida e volta, estoque, valores em R$, disco, estilo por canal e "Refazer com outro pedido"."""
import io
import json
import time
import urllib.request
import zipfile

from cortes_app import celular, config, pipeline, transcrever


def porta_livre() -> int:
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def gravar_transcricao(caminho, tr: dict) -> None:
    """(cópia do helper do conftest: importar o conftest de novo refaria as pastas da sessão)"""
    modelo = config.carregar().get("whisper_modelo", "large-v3-turbo")
    config.CACHE.mkdir(parents=True, exist_ok=True)
    (config.CACHE / f"{transcrever._chave_cache(str(caminho), modelo)}.json").write_text(json.dumps(tr), encoding="utf-8")


def _com_pronto(lote_sintetico, nome="l1", n=2, **extra):
    l = lote_sintetico(nome)
    plano = pipeline.ler(l.id, "plano.json")
    for k, c in enumerate(plano["cortes"][:n]):
        arq = l.pasta / "prontos" / f"{c['id']}.mp4"
        arq.write_bytes(b"\0\0\0\x18ftypmp42" + bytes(range(256)) * (40 + k))
        c.update(arquivo=str(arq), duracao_final=40, horario=["18:00", "21:00"][k % 2], **extra)
    pipeline.gravar(l.id, "plano.json", plano)
    return l, plano


def test_diagnostico_e_relato(cliente):
    cfg = config.carregar()
    cfg["anthropic_api_key"] = "sk-" + "ant-api03-SEGREDOSEGREDOSEGREDO"
    config.salvar(cfg)
    d = cliente.get("/api/diagnostico").json()
    assert "Versão" in d["texto"] and "SEGREDO" not in d["texto"]
    r = cliente.post("/api/diagnostico/relato", json={"descricao": "travou"}).json()
    assert r["nome"].startswith("relato_") and "travou" in r["texto"]


def test_exportar_com_progresso(cliente, lote_sintetico, tmp_path):
    l, _ = _com_pronto(lote_sintetico)
    destino = tmp_path / "pendrive"
    r = cliente.post("/api/exportar", json={"itens": [{"lote": l.id, "item": "C1"}, {"lote": l.id, "item": "C2"},
                                                      {"lote": l.id, "item": "C5"}], "destino": str(destino)})
    assert r.status_code == 200, r.text
    tid = r.json()["id"]
    for _ in range(100):
        e = cliente.get(f"/api/exportar/{tid}").json()
        if e["estado"] != "copiando":
            break
        time.sleep(0.05)
    assert e["estado"] == "pronto" and e["total"] == 2 and e["progresso"] == 1.0
    mp4 = sorted(destino.glob("*.mp4"))
    assert len(mp4) == 2 and all(p.with_suffix(".txt").exists() for p in mp4)
    # de novo: não duplica (mesmo nome e tamanho)
    tid = cliente.post("/api/exportar", json={"itens": [{"lote": l.id, "item": "C1"}], "destino": str(destino)}).json()["id"]
    for _ in range(100):
        e = cliente.get(f"/api/exportar/{tid}").json()
        if e["estado"] != "copiando":
            break
        time.sleep(0.05)
    assert e["pulados"] == 1 and len(list(destino.glob("*.mp4"))) == 2
    assert cliente.post("/api/exportar", json={"itens": [], "destino": str(destino)}).status_code == 400
    assert cliente.post("/api/exportar", json={"itens": [{"lote": l.id, "item": "C1"}], "destino": "relativo"}).status_code == 400
    assert cliente.post("/api/exportar", json={"itens": [{"lote": l.id, "item": "C1"}],
                                               "destino": str(config.LOTES)}).status_code == 400


def test_comentario_e_resultado_do_post(cliente, lote_sintetico):
    l, _ = _com_pronto(lote_sintetico, postado=True)
    bib = cliente.get("/api/cortes").json()
    assert bib and all(x["comentario_fixar"] for x in bib) and bib[0]["comentario_editado"] is False
    r = cliente.put(f"/api/cortes/{l.id}/C1/comentario", json={"texto": "Chuta aí  👇"}).json()
    assert r == {"comentario_fixar": "Chuta aí 👇", "comentario_editado": True}
    assert cliente.put(f"/api/cortes/{l.id}/C1/comentario", json={"texto": ""}).json()["comentario_editado"] is False
    # resultado: lembrete depois de 2 dias
    dados = pipeline.ler(l.id, "lote.json")
    dados["postar_em"] = time.strftime("%Y-%m-%d", time.localtime(time.time() - 3 * 86400))
    pipeline.gravar(l.id, "lote.json", dados)
    pend = cliente.get("/api/resultados/pendentes").json()
    assert {p["item_id"] for p in pend} == {"C1", "C2"}
    r = cliente.put(f"/api/cortes/{l.id}/C1/resultado", json={"views": "12.500", "curtidas": 800})
    assert r.status_code == 200 and r.json()["resultado_post"]["views"] == 12500
    assert {p["item_id"] for p in cliente.get("/api/resultados/pendentes").json()} == {"C2"}
    assert cliente.put(f"/api/cortes/{l.id}/C2/resultado", json={}).status_code == 400
    assert cliente.put(f"/api/cortes/{l.id}/C2/resultado", json={"views": "muito"}).status_code == 400
    # por rede: soma
    cliente.put(f"/api/cortes/{l.id}/C2/resultado", json={"views": 100, "rede": "tiktok"})
    r = cliente.put(f"/api/cortes/{l.id}/C2/resultado", json={"views": 50, "rede": "reels"}).json()["resultado_post"]
    assert r["views"] == 150 and r["redes"] == ["reels", "tiktok"]


def test_celular_qr_so_na_rede_e_expira(cliente, lote_sintetico, monkeypatch):
    l, _ = _com_pronto(lote_sintetico)
    monkeypatch.setattr(celular, "ip_da_rede", lambda: "127.0.0.1")
    monkeypatch.setattr(celular, "_privado", lambda ip: ip == "127.0.0.1")      # no teste, o "celular" é este PC
    monkeypatch.setattr(celular, "PORTA", porta_livre())
    r = cliente.post("/api/celular", json={"lote": l.id, "item": "C1"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["url"].startswith("http://127.0.0.1:") and len(d["token"]) >= 20
    assert d["qr_svg"] is None or d["qr_svg"].lstrip().startswith("<svg")
    pagina = urllib.request.urlopen(d["url"], timeout=5).read().decode("utf-8")
    assert "Baixar o vídeo" in pagina
    req = urllib.request.Request(d["url"] + "/arquivo", headers={"Range": "bytes=0-9"})
    resp = urllib.request.urlopen(req, timeout=5)
    assert resp.status == 206 and len(resp.read()) == 10
    # outro caminho / token errado = 404
    base = d["url"].rsplit("/v/", 1)[0]
    for caminho in ("/", "/v/tokenerradotokenerrado", "/api/sistema"):
        try:
            urllib.request.urlopen(base + caminho, timeout=5)
            assert False, caminho
        except urllib.error.HTTPError as e:
            assert e.code == 404
    assert cliente.post(f"/api/celular/{d['token']}/manter").json()["baixou"] is True
    cliente.delete(f"/api/celular/{d['token']}")
    assert cliente.post(f"/api/celular/{d['token']}/manter").status_code == 410
    assert not celular.ativo()            # sem link aberto, o servidor da rede para


def test_celular_expira_sem_sinal(monkeypatch, tmp_path):
    arq = tmp_path / "a.mp4"
    arq.write_bytes(b"0" * 10)
    monkeypatch.setattr(celular, "ip_da_rede", lambda: "127.0.0.1")
    monkeypatch.setattr(celular, "PORTA", porta_livre())
    d = celular.abrir(str(arq), "a")
    celular._links[d["token"]]["sinal"] -= celular.SEM_SINAL_S + 1
    assert celular.manter(d["token"]) is None and not celular.ativo()


def test_pacote_do_canal_ida_e_volta(cliente, app_isolado):
    cliente.put("/api/canais/danilo/serie", json={"ligado": True, "valor_total": 30000, "acumulado": 1000})
    cliente.post("/api/canais/danilo/faturamento", json={"valor": 300, "data": "2026-12-10"})
    cliente.put("/api/canais/danilo/hashtags", json={"hashtags": "#meta #uber"})
    cliente.put("/api/regras", json={"texto": "# Regras do Danilo\n- teste"})
    cfg = config.carregar()
    cfg["anthropic_api_key"] = "sk-" + "ant-NAO-PODE-SAIR-123456789"
    cfg["hotwords"] = {"danilo": "Comfort, Mercedes"}
    config.salvar(cfg)
    r = cliente.get("/api/canais/danilo/pacote")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    conteudo = r.content
    assert b"NAO-PODE-SAIR" not in conteudo
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        assert "pacote.json" in z.namelist() and "regras.md" in z.namelist()
        js = z.read("pacote.json").decode("utf-8")
        assert "sk-ant" not in js and "anthropic_api_key" not in js
    # "outro PC": a série tem um dia a mais e um dia diferente
    cliente.post("/api/canais/danilo/faturamento", json={"valor": 250, "data": "2026-12-10"})   # diferente do pacote
    cliente.post("/api/canais/danilo/faturamento", json={"valor": 100, "data": "2026-12-11"})
    cliente.put("/api/regras", json={"texto": "outra coisa"})
    res = cliente.post("/api/canais/pacote/conferir", files={"arquivo": ("p.zip", conteudo, "application/zip")}).json()
    assert res["canal"] == "danilo" and res["existe"] and res["dias_diferentes"] == ["2026-12-10"]
    res = cliente.post("/api/canais/pacote/importar", files={"arquivo": ("p.zip", conteudo, "application/zip")}).json()
    # 1.4.1 (15/12): no mesmo dia vale o valor anotado por ÚLTIMO (o 250 deste PC é mais novo que o 300 do pacote)
    assert res["regras"] and res["dias_atualizados"] == 0
    s = cliente.get("/api/canais/danilo/serie").json()
    assert s["dias"] == {"2026-12-10": 250, "2026-12-11": 100} and s["acumulado"] == 1350
    assert "Regras do Danilo" in cliente.get("/api/regras").json()["texto"]
    assert cliente.post("/api/canais/pacote/importar", files={"arquivo": ("p.zip", b"xx", "application/zip")}).status_code == 400


def test_estoque_e_disco(cliente, lote_sintetico):
    l, _ = _com_pronto(lote_sintetico)
    dados = pipeline.ler(l.id, "lote.json")
    dados["postar_em"] = "2026-12-01"
    pipeline.gravar(l.id, "lote.json", dados)
    r = cliente.get("/api/agenda/estoque?hoje=2026-12-15&agora=08:00").json()
    assert len(r["sobras"]) == 2 and len(r["mudancas"]) == 2
    assert cliente.post("/api/agenda/estoque", json={"mudancas": r["mudancas"]}).json()["movidos"] == 2
    dias = {x["dia"] for x in cliente.get("/api/cortes").json()}
    assert dias == {"2026-12-15"}
    d = cliente.get("/api/disco").json()
    assert "dias_restantes" in d and isinstance(d["copias"], list)
    assert cliente.post("/api/disco/apagar_copias", json={"lotes": []}).status_code == 400


def test_valores_do_corte_e_ouvido_no_fechamento(cliente, lote_sintetico):
    l = lote_sintetico("l2")
    tr = {"duracao": 6, "segmentos": [{"ini": 0.3, "fim": 5, "texto": "fechei com 412 reais hoje"}],
          "palavras": [[0.3, 0.6, "fechei", .9], [0.6, 0.9, "com", .9], [1.0, 1.4, "412", .9], [1.4, 1.8, "reais", .9],
                       [1.9, 2.2, "hoje", .9]]}
    gravar_transcricao(l.videos["V1"], tr)
    r = cliente.get(f"/api/lotes/{l.id}/valores/C1").json()
    assert r["itens"] and r["itens"][0]["ouvido"] == "R$ 412" and r["itens"][0]["acao"] == "manter"
    o = cliente.get("/api/canais/danilo/valor_ouvido").json()["ouvido"]
    assert o and o["valor"] == 412 and o["lote"] == l.id


def test_estilo_por_canal(cliente):
    cliente.post("/api/canais", json={"nome": "Outro"})
    geral = cliente.get("/api/aparencia").json()
    ap = cliente.get("/api/aparencia?canal=outro").json()
    assert ap["canal"] == "outro" and ap["estilo_proprio"] is False
    ap["legenda"]["cor"] = "#FF0000"
    ap.pop("canal"); ap.pop("estilo_proprio")
    r = cliente.put("/api/aparencia?canal=outro", json=ap).json()
    assert r["legenda"]["cor"] == "#FF0000" and r["estilo_proprio"] is True and r["estilo_geral"] is False
    assert cliente.get("/api/aparencia?canal=danilo").json()["legenda"]["cor"] == geral["legenda"]["cor"]
    assert cliente.delete("/api/aparencia?canal=outro").json()["estilo_proprio"] is False
    assert cliente.get("/api/aparencia?canal=naoexiste").status_code in (400, 404)


def test_refazer_com_outro_pedido(cliente, lote_sintetico, monkeypatch):
    l = lote_sintetico("l3")
    chamado = []
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda tarefa, lote: chamado.append((tarefa, lote)) or 0)
    r = cliente.post(f"/api/lotes/{l.id}/refazer_pedido", json={"pedido": "=== mais engraçado ===" + "x" * 900})
    assert r.status_code == 202 and chamado == [("analisar", l.id)]
    op = pipeline.ler(l.id, "lote.json")["opcoes"]
    assert "===" not in op["pedido"] and len(op["pedido"]) <= 601 and op["acesso_claude"] == "offline"


def test_previsao_rota(cliente):
    r = cliente.get("/api/previsao?minutos=36").json()
    assert r["aprendido"] is False and r["minutos"] == 36


def test_transcrever_pedido_ditado(cliente, monkeypatch):
    """Microfone do pedido: o áudio vai para dados/tmp, é transcrito no PC (aqui, transcritor falso) e apagado."""
    from cortes_app import ditado
    vistos = []

    def falso(caminho, cfg=None):
        vistos.append(caminho)
        assert caminho.exists() and caminho.parent == config.DADOS / "tmp"
        return "  quero um corte só da história do brinco  "
    monkeypatch.setattr(ditado, "transcrever_arquivo", falso)
    r = cliente.post("/api/transcrever_pedido", files={"arquivo": ("pedido.webm", b"\x1aE\xdf\xa3" + b"0" * 2000, "audio/webm")})
    assert r.status_code == 200, r.text
    assert r.json() == {"texto": "quero um corte só da história do brinco"}
    assert vistos and not vistos[0].exists()                         # temporário apagado
    assert cliente.post("/api/transcrever_pedido", files={"arquivo": ("p.webm", b"", "audio/webm")}).status_code == 400
    monkeypatch.setattr(ditado, "transcrever_arquivo", lambda c, cfg=None: "")
    assert cliente.post("/api/transcrever_pedido", files={"arquivo": ("p.webm", b"x" * 900, "audio/webm")}).status_code == 422

    def quebra(c, cfg=None):
        raise RuntimeError("modelo")
    monkeypatch.setattr(ditado, "transcrever_arquivo", quebra)
    r = cliente.post("/api/transcrever_pedido", files={"arquivo": ("p.webm", b"x" * 900, "audio/webm")})
    assert r.status_code == 400 and "digite" in r.json()["detail"]
    assert not list((config.DADOS / "tmp").glob("pedido_*"))


def test_pedido_salvo_no_lote(cliente, monkeypatch, tmp_path):
    """opcoes.pedido gravado limpo no lote.json ao criar o lote."""
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda tarefa, lote: 0)
    arq = tmp_path / "v.mp4"
    arq.write_bytes(b"0")
    r = cliente.post("/api/lotes", json={"modo": "cortes", "caminhos": [str(arq)],
                                         "opcoes": {"pedido": "foque nas corridas da noite\x00 ==="}})
    assert r.status_code == 200, r.text
    op = pipeline.ler(r.json()["id"], "lote.json")["opcoes"]
    assert op["pedido"] == "foque nas corridas da noite"
    assert pipeline.cfg_do_lote(pipeline.ler(r.json()["id"], "lote.json"))["pedido"] == "foque nas corridas da noite"
