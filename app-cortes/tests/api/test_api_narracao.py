"""Rotas da narração e do tipo do vídeo (1.4.1): criar lote com narração (conferida), ver/ajustar na revisão, a
sugestão do tipo no Estúdio e corpos estranhos (nunca 500)."""
import json
import subprocess

import pytest

from cortes_app import config, narracao, pipeline
from conftest import FFMPEG


def _m4a(caminho, dur=6):
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=600:d={dur}",
                    "-c:a", "aac", str(caminho)], check=True, capture_output=True, timeout=60)
    return caminho


@pytest.fixture
def lote_ed(lote_sintetico):
    lt = lote_sintetico(nome="ed1", modo="edicao", dur=12.0)
    pipeline.gravar(lt.id, "plano.json", {"modo": "edicao", "edicao": {
        "id": "E1", "titulo": "T", "titulos": ["T"], "descricao": "", "formato": "vertical", "legendas": True,
        "tirar_pausas": True, "modo": "auto", "trechos": [{"video": "V1", "inicio": 0.3, "fim": 5.0, "capitulo": "A"},
                                                          {"video": "V1", "inicio": 7.0, "fim": 11.0, "capitulo": "A"}]}})
    return lt


def test_criar_lote_com_narracao_conferida(cliente, video_sintetico, tmp_path):
    v = video_sintetico("em_pe", dur=4.0)
    base = {"modo": "edicao", "formato": "vertical", "caminhos": [str(v)], "opcoes": {"acesso_claude": "offline"}}
    r = cliente.post("/api/lotes", json={**base, "opcoes": {"tipo_video": "montado", "acesso_claude": "offline"}})
    assert r.status_code == 400 and "narração" in r.json()["detail"]
    r = cliente.post("/api/lotes", json={**base, "opcoes": {"tipo_video": "montado", "narracao": str(tmp_path / "x.m4a")}})
    assert r.status_code == 400 and "Não encontrei" in r.json()["detail"]
    r = cliente.post("/api/lotes", json={**base, "opcoes": {"tipo_video": "abc", "narracao": "x"}})
    assert r.status_code == 400
    txt = tmp_path / "nota.txt"
    txt.write_text("oi", encoding="utf-8")
    r = cliente.post("/api/lotes", json={**base, "opcoes": {"tipo_video": "bruto", "narracao": str(txt)}})
    assert r.status_code == 400


def test_criar_lote_conversa_nao_grava_opcoes_novas(cliente, video_sintetico, monkeypatch):
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a: 0)
    v = video_sintetico("em_pe", dur=4.0)
    r = cliente.post("/api/lotes", json={"modo": "edicao", "formato": "vertical", "caminhos": [str(v)],
                                         "opcoes": {"acesso_claude": "offline"}})
    assert r.status_code == 200
    op = pipeline.ler(r.json()["id"], "lote.json")["opcoes"]
    assert "tipo_video" not in op and "narracao" not in op


def test_ver_e_trocar_o_tipo(cliente, lote_ed):
    r = cliente.get(f"/api/lotes/{lote_ed.id}/narracao")
    assert r.status_code == 200
    d = r.json()
    assert d["ativo"] is False and d["tipo"] == "conversa" and d["edicao"] is True
    r = cliente.put(f"/api/lotes/{lote_ed.id}/narracao", json={"tipo": "montado"})
    assert r.status_code == 400 and "sem narração" in r.json()["detail"]
    r = cliente.put(f"/api/lotes/{lote_ed.id}/narracao", json={"tipo": "vlog"})
    assert r.status_code == 200 and r.json()["tipo"] == "vlog"
    plano = pipeline.ler(lote_ed.id, "plano.json")
    assert plano["edicao"]["tipo_video"] == "vlog" and plano["edicao"]["trechos_fala"]
    r = cliente.put(f"/api/lotes/{lote_ed.id}/narracao", json={"tipo": "conversa"})
    plano = pipeline.ler(lote_ed.id, "plano.json")
    assert plano["edicao"]["trechos"] == plano["edicao"]["trechos_fala"]


def test_ajustes_da_narracao(cliente, lote_ed, tmp_path):
    n = _m4a(tmp_path / "narr.m4a", 10)
    cfg = config.carregar()
    pal = [[2.0, 2.4, "faturamos", 0.9], [2.4, 2.8, "duzentos", 0.9], [7.0, 7.5, "mercedes", 0.9]]
    narracao._arq_cache_narracao(str(n), cfg).write_text(json.dumps({"duracao": 10, "segmentos": [], "palavras": pal}))
    est = narracao._novo_estado("montado", str(n), {"tipo": "montado", "motivo": "teste"})
    est["ancoras"] = [{"id": "A1", "n": 2.0, "v": 1.5, "ajuste": 0.0, "ativa": True, "auto": True, "nota": 3, "fala": "faturamos", "cena": "x"}]
    est["ancoras_tipo"] = "montado"
    narracao.gravar_estado(lote_ed.id, est)
    url = f"/api/lotes/{lote_ed.id}/narracao"
    d = cliente.get(url).json()
    assert d["ativo"] and d["tipo"] == "montado" and d["ancoras"][0]["id"] == "A1"
    d = cliente.put(url, json={"ancoras": [{"id": "A1", "ajuste": 99}], "volume_original_db": -500, "desloc": "abc",
                               "estranho": 1}).json()
    assert d["ancoras"][0]["ajuste"] == narracao.AJUSTE_MAX and d["volume_original_db"] == narracao.VOLUME_MIN
    assert d["desloc"] == 0.0
    d = cliente.put(url, json={"nova_ancora": {"n": 7.0, "v": 6.5}}).json()
    assert any(a["id"].startswith("M") for a in d["ancoras"])
    mid = next(a["id"] for a in d["ancoras"] if a["id"].startswith("M"))
    d = cliente.put(url, json={"apagar_ancora": mid}).json()
    assert not any(a["id"] == mid for a in d["ancoras"])
    assert cliente.put(url, json={"nova_ancora": {"n": "x"}}).status_code == 400
    plano = pipeline.ler(lote_ed.id, "plano.json")
    assert plano["edicao"]["narracao"] is True and plano["edicao"]["tirar_pausas"] is False


def test_corpos_estranhos_e_lote_que_nao_existe(cliente, lote_ed):
    assert cliente.get("/api/lotes/..%2F..%2Fetc/narracao").status_code == 404
    assert cliente.get("/api/lotes/nao_existe/narracao").status_code == 404
    for corpo in ({"tipo": 5}, {"ancoras": "x"}, {"ancoras": [{"id": None}]}, {"tipo": None}):
        assert cliente.put(f"/api/lotes/{lote_ed.id}/narracao", json=corpo).status_code in (200, 400)


def test_sugerir_tipo_no_estudio(cliente, video_sintetico, tmp_path):
    v = video_sintetico("em_pe", dur=6.0)
    d = cliente.post("/api/narracao/sugerir", json={"caminhos": [str(v)]}).json()
    assert d["tipo"] == "conversa" and d["motivo"]
    n = _m4a(tmp_path / "n.m4a", 6)
    d = cliente.post("/api/narracao/sugerir", json={"caminhos": [str(v)], "narracao": str(n)}).json()
    assert d["tipo"] == "montado" and "montado" in d["motivo"]
    assert cliente.post("/api/narracao/sugerir", json={"caminhos": [str(v)], "narracao": "C:/nada.m4a"}).status_code == 400
    r = cliente.get("/api/narracao/arquivo", params={"caminho": str(n)})
    assert r.status_code == 200 and r.json()["nome"] == "n.m4a"
    assert cliente.get("/api/narracao/arquivo", params={"caminho": "relativo.m4a"}).status_code == 400
    assert cliente.get("/api/narracao/audios_baixados").json() == []
