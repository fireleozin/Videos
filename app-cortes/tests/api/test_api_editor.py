"""Rotas do editor do corte (1.6.0): onda, quadro, efeitos, vistas da GoPro, placas e "Meus trechos"."""
import pytest

from cortes_app import pipeline


@pytest.fixture
def sem_previa_de_verdade(monkeypatch):
    chamadas = []
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a: chamadas.append(a) or 123)
    return chamadas


def test_onda_da_janela(cliente, lote_sintetico):
    l = lote_sintetico(dur=6.0)
    r = cliente.get(f"/api/lotes/{l.id}/onda/V1?ini=1&fim=4&barras=60")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ini"] == 1.0 and d["fim"] == 4.0 and len(d["barras"]) == 60
    assert all(0 <= x <= 1 for x in d["barras"])
    assert d["palavras"] and all(0.5 <= w[0] <= 4.5 for w in d["palavras"])
    assert cliente.get(f"/api/lotes/{l.id}/onda/V9?ini=1&fim=4").status_code == 404
    assert cliente.get(f"/api/lotes/{l.id}/onda/V1?ini=3&fim=3.2").status_code == 400
    assert cliente.get("/api/lotes/nao_existe/onda/V1").status_code == 404


def test_quadro_para_desenhar(cliente, lote_sintetico):
    l = lote_sintetico(dur=6.0)
    r = cliente.get(f"/api/lotes/{l.id}/quadro?video=V1&t=2&largura=960")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and len(r.content) > 1000


def test_efeitos_disponiveis(cliente):
    d = cliente.get("/api/editor/efeitos").json()
    assert isinstance(d["efeitos"], list) and "baixados" in d


def test_vistas_da_gopro(cliente, lote_sintetico):
    l = lote_sintetico(dur=6.0)
    d = cliente.get(f"/api/lotes/{l.id}/vistas").json()
    assert d["vistas"] == {} and d["videos_horizontais"] == ["V1"]
    r = cliente.put(f"/api/lotes/{l.id}/vistas", json={"estrada": {"video": "V1", "tempo": 2, "x": 0.3, "y": 0,
                                                                   "w": 0.32, "h": 1}})
    assert r.status_code == 200, r.text
    dados = pipeline.ler(l.id, "lote.json")
    assert dados["vistas_gopro"]["estrada"]["caminho"] == l.videos["V1"]
    assert pipeline.cfg_do_lote(dados)["vistas_gopro"]["estrada"]["w"] == 0.32
    assert "caminho" not in cliente.get(f"/api/lotes/{l.id}/vistas").json()["vistas"]["estrada"]   # não vai à tela
    assert cliente.put(f"/api/lotes/{l.id}/vistas", json={"interior": {"video": "V9", "tempo": 1, "x": 0, "y": 0,
                                                                       "w": 0.3, "h": 1}}).status_code == 400
    assert cliente.put(f"/api/lotes/{l.id}/vistas", json={"interior": {"video": "V1", "tempo": 1, "x": 2, "y": 0,
                                                                       "w": 0.3, "h": 1}}).status_code == 400
    assert cliente.put(f"/api/lotes/{l.id}/vistas", json={"estrada": None}).status_code == 200
    assert pipeline.ler(l.id, "lote.json")["vistas_gopro"] == {}


def test_meus_trechos_cria_corte_com_acabamento(cliente, lote_sintetico, sem_previa_de_verdade):
    l = lote_sintetico(n_videos=2, dur=8.0, cortes=[{"id": "C1", "aprovado": True, "titulo_gancho": "Um",
                                                     "horario": "09:00", "trechos": [{"video": "V1", "inicio": 0,
                                                                                      "fim": 4}]}])
    r = cliente.post(f"/api/lotes/{l.id}/meus_trechos", json={
        "trechos": [{"video": "V1", "inicio": 0.5, "fim": 7.5}, {"video": "V2", "inicio": 0.5, "fim": 7.8}],
        "titulo_gancho": "A novelinha do dia"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["id"] == "C2" and d["horario"] == "12:00"
    plano = pipeline.ler(l.id, "plano.json")
    c = next(x for x in plano["cortes"] if x["id"] == "C2")
    assert c["manual"] and c["sugerido_por"] == "manual" and c["aprovado"] and c["titulo_gancho"] == "A novelinha do dia"
    assert c["duracao"] == pytest.approx(14.3, abs=0.05) and c["duracao_estimada"] > 0
    assert c["previa_estado"] == "gerando" and sem_previa_de_verdade == [("previa", l.id, "C2")]
    assert "ocultar" in c                                    # o mesmo "o que esconder" dos outros cortes
    # o PUT da revisão mantém o que é do motor (sugerido_por) e o que é da pessoa (edições)
    lote = cliente.get(f"/api/lotes/{l.id}").json()
    p = lote["plano"]
    alvo = next(x for x in p["cortes"] if x["id"] == "C2")
    alvo["edicoes"] = [{"id": "e1", "tipo": "zoom", "video": "V1", "inicio": 2, "fim": 2.8, "intensidade": "leve"}]
    alvo["desfoques"] = [{"id": "d1", "video": "V1", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1, "motivo": "placa"}]
    alvo["sugerido_por"] = "claude"
    assert cliente.put(f"/api/lotes/{l.id}/plano", json=p).status_code == 200
    c = next(x for x in pipeline.ler(l.id, "plano.json")["cortes"] if x["id"] == "C2")
    assert c["sugerido_por"] == "manual" and c["edicoes"][0]["tipo"] == "zoom" and c["desfoques"][0]["motivo"] == "placa"


def test_meus_trechos_curto_avisa_e_valida(cliente, lote_sintetico, sem_previa_de_verdade):
    cortes = [{"id": f"C{k}", "aprovado": True, "titulo_gancho": f"Corte {k}", "horario": h,
               "trechos": [{"video": "V1", "inicio": 0.0, "fim": 4.0}]}
              for k, h in enumerate(["09:00", "12:00", "15:00", "18:00", "21:00"], 1)]
    l = lote_sintetico(dur=6.0, cortes=cortes)
    r = cliente.post(f"/api/lotes/{l.id}/meus_trechos", json={"trechos": [{"video": "V1", "inicio": 1, "fim": 4}],
                                                              "previa": False})
    assert r.status_code == 200
    d = r.json()
    assert any("14 s" in a for a in d["avisos"]) and any("horários" in a for a in d["avisos"])
    c = next(x for x in pipeline.ler(l.id, "plano.json")["cortes"] if x["id"] == d["id"])
    assert c["titulo_gancho"] and c.get("previa_estado") != "gerando" and not sem_previa_de_verdade
    url = f"/api/lotes/{l.id}/meus_trechos"
    assert cliente.post(url, json={"trechos": []}).status_code == 400
    assert cliente.post(url, json={"trechos": [{"video": "V7", "inicio": 0, "fim": 3}]}).status_code == 400
    assert cliente.post(url, json={"trechos": [{"video": "V1", "inicio": 2, "fim": 2.2}]}).status_code == 400
    assert cliente.post(url, json={"trechos": [{"video": "V1", "inicio": "x"}]}).status_code == 400
    assert cliente.post(url, json={"trechos": [{"video": "V1", "inicio": 0, "fim": 1}] * 21}).status_code == 400
    pipeline.status(l.id, "renderizando", 0.3, "…")
    assert cliente.post(url, json={"trechos": [{"video": "V1", "inicio": 0, "fim": 3}]}).status_code == 409


def test_meus_trechos_no_maximo_5_videos(cliente, lote_sintetico, sem_previa_de_verdade):
    l = lote_sintetico(n_videos=6, dur=3.0)
    trechos = [{"video": f"V{k}", "inicio": 0, "fim": 2.5} for k in range(1, 7)]
    r = cliente.post(f"/api/lotes/{l.id}/meus_trechos", json={"trechos": trechos})
    assert r.status_code == 400 and "5 vídeos" in r.json()["detail"]
    assert cliente.post(f"/api/lotes/{l.id}/meus_trechos", json={"trechos": trechos[:5], "previa": False}).status_code == 200


def _esperar_procura(cliente, url, limite=60.0):
    import time
    t0 = time.time()
    while time.time() - t0 < limite:
        d = cliente.get(url).json()
        if d["estado"] != "procurando":
            return d
        time.sleep(0.1)
    raise AssertionError("a procura de placas não terminou")


def test_procurar_placas_no_corte(cliente, lote_sintetico):
    l = lote_sintetico(dur=6.0)
    url = f"/api/lotes/{l.id}/placas/C1"
    assert cliente.get(url).json()["estado"] is None
    r = cliente.post(url)
    assert r.status_code == 202, r.text
    assert r.json()["estado"] in ("procurando", "pronto")
    d = _esperar_procura(cliente, url)
    assert d["estado"] == "pronto" and d["placas"] == [] and d["segundos_lidos"] == 4.0 and d["progresso"] == 1.0
    assert d["detector"] == "cv"                                       # testsrc2 não tem placa
    assert cliente.post(f"/api/lotes/{l.id}/placas/C99").status_code == 404


def test_procura_de_placas_em_segundo_plano_uma_por_vez(cliente, lote_sintetico, monkeypatch):
    import threading
    from cortes_app import placas
    l = lote_sintetico(dur=6.0)
    solta = threading.Event()
    chamadas = []

    def lenta(src, a, b, *x, **k):
        chamadas.append((a, b))
        if placas.AO_LER:
            placas.AO_LER(0.5)
        solta.wait(10)
        return [{"inicio": a, "fim": b, "t": a + 1, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.04, "nota": 0.9, "n": 3}]
    monkeypatch.setattr(placas, "placas_do_trecho", lenta)
    url = f"/api/lotes/{l.id}/placas/C1"
    assert cliente.post(url).status_code == 202
    assert cliente.post(url).json()["estado"] == "procurando"           # duplo clique: a mesma procura
    assert cliente.post(f"/api/lotes/{l.id}/placas/C2").status_code == 409   # outra procura: espera
    d = cliente.get(url).json()
    assert d["estado"] == "procurando" and 0 < d["progresso"] < 1
    solta.set()
    d = _esperar_procura(cliente, url)
    assert d["estado"] == "pronto" and len(d["placas"]) == 1 and d["placas"][0]["video"] == "V1"
    assert len(chamadas) == 1                                           # o segundo clique não rodou de novo
    assert placas.AO_LER is None
    # lote gerando vídeos: não procura (o processador é do render)
    pipeline.status(l.id, "renderizando", 0.2, "…")
    assert cliente.post(url).status_code == 409
