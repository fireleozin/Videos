"""1.6.2 (G1): o teste da placa de vídeo de ponta a ponta com o FFmpeg (vídeo sintético gerado na hora, pequeno).
Neste PC de teste não há placa: o processador é medido, a placa sai como "indisponível" e o resumo é simples."""
import json

from cortes_app import placa_video


def test_clipe_sintetico_e_teste_completo(app_isolado, tmp_path):
    saida = tmp_path / "placa_video.json"
    r = placa_video.testar_aqui(saida, segundos=2.0, largura=640, altura=360)
    assert saida.exists() and json.loads(saida.read_text(encoding="utf-8"))["resumo"]["frase"]
    exp = r["exportacao"]
    assert exp.get("cpu_s", 0) > 0 and exp.get("cpu_fps", 0) > 0
    assert exp["gpu"] in ("indisponivel", "ok", "erro")
    assert r["detector"].get("pulado") == "sem_detector"                   # sem o modelo baixado
    assert "Error" not in r["resumo"]["frase"]
    txt = placa_video.relatorio_texto(r)
    assert "Exportação:" in txt and "Processador:" in txt
    assert not list((app_isolado.dados / "tmp").glob("teste_placa_*"))    # o vídeo de teste foi apagado


def test_gerar_clipe(tmp_path):
    arq = placa_video.gerar_clipe(tmp_path / "c.mp4", 1.0, 320, 180)
    assert arq.stat().st_size > 1000
    q = placa_video._quadros(arq, 5)
    assert len(q) == 5 and q[0].shape == (180, 320, 3)
