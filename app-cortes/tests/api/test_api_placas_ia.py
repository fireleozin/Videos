"""Detector de placas melhor: troca automática no placas.py (com o cache) e as rotas. Sem o modelo de verdade."""
from cortes_app import config, placas, placas_ia


def test_placas_do_trecho_usa_o_melhor_quando_ligado(app_isolado, monkeypatch, video_sintetico):
    v = str(video_sintetico("deitado", dur=3.0))
    chamadas = []
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "ia-n")
    monkeypatch.setattr(placas, "detectar_ia", lambda c, a, b, inf=None: (chamadas.append((a, b)) or (
        [{"t": 1.0, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.03, "nota": 0.9}], 30.0)))
    tr = placas.placas_do_trecho(v, 0.0, 3.0)
    assert tr and {t["trilha"] for t in tr} == {0} and tr[0]["fonte"] == "ia" and chamadas == [(0.0, 3.0)]
    assert placas.placas_do_trecho(v, 0.0, 3.0) == tr and len(chamadas) == 1          # cache por vídeo/trecho

    def quebra(*a, **k):
        raise RuntimeError("modelo estragado")
    monkeypatch.setattr(placas, "detectar_ia", quebra)
    assert placas.placas_do_trecho(v, 0.5, 2.5) == []             # cai no simples (testsrc não tem placa)
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    assert placas.placas_do_trecho(v, 0.0, 3.0) == []             # o simples tem o cache dele


def test_rotas(cliente, monkeypatch):
    d = cliente.get("/api/placas_ia").json()
    assert d["instalado"] is None and d["licenca"] == "AGPL-3.0"
    assert cliente.post("/api/placas_ia/baixar", json={"variante": "s"}).status_code == 400      # sem aceitar
    feitos = []
    monkeypatch.setattr(placas_ia, "baixar_em_segundo_plano", lambda v, a: feitos.append((v, a)))
    assert cliente.post("/api/placas_ia/baixar", json={"variante": "n", "aceito": True}).status_code == 202
    assert feitos == [("n", True)]
    assert cliente.post("/api/placas_ia/baixar", json={"variante": "x", "aceito": True}).status_code == 400
    assert cliente.put("/api/placas_ia", json={"ligado": False}).status_code == 200
    assert config.carregar()["placas_ia"] is False
    assert cliente.delete("/api/placas_ia").status_code == 200
