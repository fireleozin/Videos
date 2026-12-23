"""1.7.7: partes de "Só juntar os vídeos" que não precisam gerar vídeo."""
import json

import pytest

from cortes_app import config, narracao, pipeline, videos_api


def test_roteiro_vazio_diz_o_que_fazer(app_isolado, monkeypatch):
    lid = "2026-12-22_225739"
    (config.LOTES / lid).mkdir(parents=True)
    (config.LOTES / lid / "lote.json").write_text(json.dumps({"id": lid, "modo": "edicao", "canal": "danilo", "videos": []}), encoding="utf-8")
    (config.LOTES / lid / "plano.json").write_text(json.dumps({"modo": "edicao", "edicao": {"id": "E1", "trechos": []}}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="Só juntar os vídeos"):
        pipeline.renderizar(lid)
    assert pipeline.ler(lid, "plano.json")["edicao"]["erro_render"]      # a tela de erro mostra "Ajustar e gerar de novo"


def test_tipo_aceito_sem_narracao():
    op = narracao.opcoes_validas({"tipo_video": "juntar", "narracao": "x.m4a"})
    assert op == {"tipo_video": "juntar"} and narracao.tipo_do_lote({"opcoes": op}) == "juntar"


def test_lista_de_videos_diz_a_hora_da_gravacao(tmp_path, monkeypatch):
    (tmp_path / "a.mp4").write_bytes(b"x")
    monkeypatch.setattr(videos_api, "_medidas", lambda *a: (3.0, False))
    monkeypatch.setattr(pipeline, "hora_gravacao", lambda c: "2026-12-22T08:10:00")
    assert videos_api.pasta_videos(str(tmp_path))[0]["gravado_em"] == "2026-12-22T08:10:00"
