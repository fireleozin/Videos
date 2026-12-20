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


def test_exportacao_com_o_filtro_do_render_e_ssim(app_isolado, tmp_path, monkeypatch):
    """1.6.3: a exportação do teste usa o grafo do render (1080x1920) e o SSIM é medido contra o mesmo filtro sem
    compressão. A "placa" aqui é um libx264 mais fraco (não há placa neste PC), no modo PC leve (metade dos núcleos)."""
    from cortes_app import leve, midia
    monkeypatch.setenv(leve.ENV, "1")
    monkeypatch.setattr(midia, "encoders_disponiveis", lambda: {"h264_nvenc", "libx264"})
    monkeypatch.setattr(midia, "_encoder_funciona", lambda n: True)
    orig = midia.args_encoder
    monkeypatch.setattr(midia, "args_encoder", lambda e: ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "30"]
                        if e == "h264_nvenc" else orig(e))
    r = placa_video.testar_aqui(tmp_path / "pv.json", segundos=2.0, largura=640, altura=360)
    exp = r["exportacao"]
    assert exp["gpu"] == "ok" and exp["filtro"] == "render_cinema_1080x1920" and exp["pc_leve"] is True
    assert exp["ssim_cpu"] > 0.95 and 0.8 < exp["ssim_gpu"] <= exp["ssim_cpu"]
    assert "Exportar os vídeos pela placa de vídeo" in r["resumo"]["detalhe_exportacao"]
    assert not list((app_isolado.dados / "tmp").glob("teste_placa_*"))
