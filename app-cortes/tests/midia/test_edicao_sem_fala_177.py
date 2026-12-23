"""1.7.7: Edição completa só com clipes curtos sem fala (relato do Danilo, 22/12, 29 vídeos): o plano saía vazio e quebrava ao gerar."""
import json
import subprocess

import pytest

from cortes_app import config, midia, pipeline, renderizar

pytestmark = pytest.mark.midia


def _lote(tmp_path, monkeypatch, durs, som=True):
    arqs = []
    for k, d in enumerate(durs):
        a = tmp_path / f"c{k}.mp4"
        subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=320x180:r=30:d={d}",
                        *(["-f", "lavfi", "-i", f"sine=f=200:d={d}"] if som else []), "-pix_fmt", "yuv420p", str(a)], check=True)
        arqs.append(a)
    lid = "2026-12-22_225739"
    (config.LOTES / lid).mkdir(parents=True)
    videos = [{"id": f"V{i + 1}", "nome": a.name, "caminho": str(a), "duracao": d, "rostos": [], "reacoes": [],
               "transcricao": {"duracao": d, "segmentos": [], "palavras": []}} for i, (a, d) in enumerate(zip(arqs, durs))]
    dados = {"id": lid, "modo": "edicao", "canal": "danilo", "arquivos": [str(a) for a in arqs], "opcoes": {}, "formato": "horizontal",
             "videos": [{k: v[k] for k in ("id", "nome", "caminho", "duracao")} for v in videos]}
    (config.LOTES / lid / "lote.json").write_text(json.dumps(dados), encoding="utf-8")
    monkeypatch.setattr(pipeline, "_previa_e_marcar", lambda *a, **k: None)
    cfg = pipeline.cfg_do_lote(dados)
    pipeline._analisar_edicao(lid, dados, videos, dict(cfg, acesso_claude="offline"), "")
    return lid, videos, cfg, json.loads((config.LOTES / lid / "plano.json").read_text(encoding="utf-8"))["edicao"]


def test_clipes_curtos_sem_fala_viram_video(app_isolado, tmp_path, monkeypatch):
    lid, videos, cfg, e = _lote(tmp_path, monkeypatch, [2.0, 3.0, 2.5, 3.5])
    assert [t["video"] for t in e["trechos"]] == ["V1", "V2", "V3", "V4"]            # todos, na ordem
    assert "Narração por cima" in json.dumps(pipeline.ler(lid, "status.json"), ensure_ascii=False)
    saida = tmp_path / "s.mp4"
    renderizar.renderizar_corte(e, {v["id"]: v["caminho"] for v in videos}, {v["id"]: v["transcricao"] for v in videos}, cfg, tmp_path / "t", saida)
    assert abs(midia.info(str(saida)).duracao - 11.0) < 1.5


def test_muitos_clipes_nao_passam_do_tamanho(monkeypatch):
    vs = [{"id": f"V{i}", "caminho": "x", "duracao": 30.0, "transcricao": {"duracao": 30.0}} for i in range(60)]
    cenas = pipeline._cenas_sem_fala(vs, {"duracao_edicao_max": 3})
    assert len(cenas) == 60 and sum(c["fim"] - c["inicio"] for c in cenas) <= 181


def test_arquivos_vazios_avisam_na_analise(app_isolado, tmp_path, monkeypatch):
    with pytest.raises(RuntimeError, match="menos de 1 segundo"):
        _lote(tmp_path, monkeypatch, [0.4, 0.3])
