"""1.6.1 (D1): destino da edição e a versão curta pela API (calcular, devolver, tirar, refazer)."""
from conftest import gravar_transcricao
from cortes_app import pipeline


def _lote_edicao(lote_sintetico, transcricao_falsa):
    lt = lote_sintetico(nome="ed_curta", modo="edicao", dur=30.0)
    # 9 cenas de 30 s do mesmo vídeo (o "roteiro" estimado passa de 4 min)
    falas = ["olha nós aí bom dia", "toma toma de novo vamo que vamo", "faturei 300 reais hoje", "rapaziada é isso mesmo",
             "fui no posto e voltei", "tome-lhe tome-lhe", "deu 86 km rodado", "vamo na sequência tome mais um", "amanhã tem mais"]
    pal = [[i * 3.0 + k * 0.3, i * 3.0 + k * 0.3 + 0.25, w, 0.9] for i, f in enumerate(falas) for k, w in enumerate(f.split())]
    gravar_transcricao(lt.videos["V1"], {"duracao": 30.0, "segmentos": [], "palavras": pal})
    trechos = [{"video": "V1", "inicio": i * 3.0, "fim": i * 3.0 + 3.0, "capitulo": "A"} for i in range(9)]
    pipeline.gravar(lt.id, "plano.json", {"modo": "edicao", "edicao": {
        "id": "E1", "titulo": "T", "titulos": ["T"], "descricao": "", "formato": "vertical", "legendas": True,
        "tirar_pausas": True, "modo": "auto", "trechos": trechos, "duracao": 27.0, "duracao_estimada": 270.0}})
    return lt


def test_destino_e_devolver(cliente, lote_sintetico, transcricao_falsa):
    lt = _lote_edicao(lote_sintetico, transcricao_falsa)
    url = f"/api/lotes/{lt.id}/versao_curta"
    d = cliente.get(url).json()
    assert d["destino"] == "youtube" and d["versao_curta"] is None
    assert cliente.put(url, json={"destino": "tiktok"}).status_code == 400
    d = cliente.put(url, json={"destino": "os_dois"}).json()
    vc = d["versao_curta"]
    assert d["destino"] == "os_dois" and vc["total_longo"] == 270.0 and vc["total_curto"] <= 179
    textos = " ".join(r["texto"] for r in vc["removidos"])
    assert "300" not in textos and "amanhã" not in textos and "olha" not in textos
    rid = vc["removidos"][0]["id"]
    d2 = cliente.put(url, json={"devolver": rid}).json()["versao_curta"]
    assert d2["total_curto"] > vc["total_curto"] and next(r for r in d2["removidos"] if r["id"] == rid)["devolvido"]
    if d2["total_curto"] > 179:
        assert d2["aviso"]
    d3 = cliente.put(url, json={"tirar": rid}).json()["versao_curta"]
    assert d3["total_curto"] == vc["total_curto"]
    assert cliente.put(url, json={"tirar": "T0"}).status_code == 400          # a abertura não sai
    # salvar o plano pela tela não desfaz a versão curta (campo do servidor)
    plano = cliente.get(f"/api/lotes/{lt.id}").json()["plano"]
    plano["edicao"].pop("versao_curta", None)
    plano["edicao"]["destino"] = "youtube"
    assert cliente.put(f"/api/lotes/{lt.id}/plano", json=plano).status_code == 200
    salvo = pipeline.ler(lt.id, "plano.json")["edicao"]
    assert salvo["destino"] == "os_dois" and salvo["versao_curta"]["total_curto"] <= 179


def test_destino_so_na_edicao_e_youtube_nao_grava(cliente, video_sintetico, monkeypatch):
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a: 0)
    v = video_sintetico("em_pe", dur=3.0)
    for modo, destino, fica in (("edicao", "youtube", None), ("edicao", "curto", "curto"), ("cortes", "curto", None)):
        r = cliente.post("/api/lotes", json={"modo": modo, "caminhos": [str(v)], "opcoes": {"destino": destino}})
        assert r.status_code == 200
        assert pipeline.ler(r.json()["id"], "lote.json")["opcoes"].get("destino") == fica
    r = cliente.post("/api/lotes", json={"modo": "edicao", "caminhos": [str(v)], "opcoes": {"destino": "xyz"}})
    assert r.status_code == 400
    assert cliente.get("/api/lotes/nao_existe/versao_curta").status_code == 404


def test_os_dois_aparece_duas_vezes_em_prontos(cliente, lote_sintetico, transcricao_falsa):
    """"Os dois": a longa (YouTube) e a curta (Reels/TikTok/Shorts) entram em Prontos e na biblioteca, cada uma com as
    suas redes; marcar "Reels" na curta não marca o YouTube da longa."""
    from cortes_app import config
    lt = _lote_edicao(lote_sintetico, transcricao_falsa)
    url = f"/api/lotes/{lt.id}/versao_curta"
    cliente.put(url, json={"destino": "os_dois"})
    pasta = config.LOTES / lt.id / "prontos"
    pasta.mkdir(parents=True, exist_ok=True)
    longo, curto = pasta / "T_youtube.mp4", pasta / "T_reels.mp4"
    longo.write_bytes(b"x" * 10)
    curto.write_bytes(b"y" * 10)
    plano = pipeline.ler(lt.id, "plano.json")
    plano["edicao"].update(arquivo=str(longo), duracao_final=270.0, arquivo_curto=str(curto), duracao_curta=172.0)
    pipeline.gravar(lt.id, "plano.json", plano)
    cfg = config.carregar()
    redes_l, redes_c = cfg.get("redes_edicao") or [], cfg.get("redes_cortes") or []
    prontos = cliente.get(f"/api/lotes/{lt.id}").json()["prontos"]
    assert [p["versao"] for p in prontos] == ["longa", "curta"]
    assert prontos[0]["duracao"] == 270.0 and prontos[1]["duracao"] == 172.0 and "T_reels.mp4" in prontos[1]["url"]
    assert set(prontos[0]["postado_em"]) == set(redes_l) and set(prontos[1]["postado_em"]) == set(redes_c)
    assert cliente.put(f"/api/cortes/{lt.id}/E1", json={"postado_em": {redes_c[0]: True}}).status_code == 200
    bib = [c for c in cliente.get("/api/cortes").json() if c["lote"] == lt.id]
    longa, curta = (next(c for c in bib if c.get("versao") == v) for v in ("longa", "curta"))
    assert curta["postado_em"][redes_c[0]] is True and not any(longa["postado_em"].values())
    # "Não vou postar" por versão: tirar a curta da fila não tira a longa (e o dado antigo "descartado" continua valendo)
    assert cliente.put(f"/api/cortes/{lt.id}/E1", json={"descartado": True, "versao": "curta"}).status_code == 200
    prontos = cliente.get(f"/api/lotes/{lt.id}").json()["prontos"]
    assert [p["descartado"] for p in prontos] == [False, True]
    plano = pipeline.ler(lt.id, "plano.json")
    plano["edicao"].pop("descartado_curta")
    plano["edicao"]["descartado"] = True
    pipeline.gravar(lt.id, "plano.json", plano)
    assert [p["descartado"] for p in cliente.get(f"/api/lotes/{lt.id}").json()["prontos"]] == [True, True]
