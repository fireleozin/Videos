"""1.6.2 (bloqueio do agente de premissas): a capa sai do ORIGINAL, que não tem os desfoques do render. Uma placa (ou
área borrada, ou passageiro) nunca pode aparecer legível no .jpg nem na miniatura do YouTube."""
import numpy as np

from cortes_app import capa, config, pipeline, placas

from test_placa_versao_curta import _placa_no_quadro, _video_com_placa


def _ler_jpg(arq):
    import cv2
    return cv2.imread(str(arq))


def test_capa_nunca_mostra_placa(app_isolado, monkeypatch, tmp_path):
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    pasta = config.LOTES / "capa_placa"
    pasta.mkdir(parents=True, exist_ok=True)
    v = str(_video_com_placa(pasta / "celular.mp4"))          # placa inteira de ~3,5 s até o fim (8 s)
    item = {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 8.0}], "momento_thumbnail":
            {"video": "V1", "inicio": 5.0, "fim": 6.0}}       # o roteiro até sugere o momento com a placa
    for desfocar in (True, False):
        cfg = {"desfocar_placas": desfocar}
        if desfocar:                                           # o render borra ali: momento fora
            assert capa.dentro_de_desfoque(item, cfg, "V1", v, 5.5)
        assert capa._tem_placa(capa._quadro(v, 5.5))           # e o próprio quadro acusa a placa
        esc = capa.escolher(item, {"V1": v}, n=8, cfg=cfg)
        if esc is None:
            continue                                           # nenhum seguro: o pipeline usa o vídeo pronto
        assert esc["t"] < 3.0, esc
        jpg = tmp_path / f"capa_{desfocar}.jpg"
        assert capa.gravar(v, esc["t"], jpg, vertical=False, largura=None)
        assert _placa_no_quadro(_ler_jpg(jpg)) is None


def test_miniatura_sem_momento_seguro_usa_o_video_pronto(app_isolado, tmp_path, monkeypatch):
    """Sem capa segura, a miniatura do YouTube vem do vídeo PRONTO (borrado), nunca do momento cru do original."""
    import subprocess
    from conftest import FFMPEG
    pronto = tmp_path / "pronto.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x123456:s=320x180:r=30:d=4",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(pronto)], check=True,
                   capture_output=True, timeout=60)
    original = tmp_path / "original.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=320x180:r=30:d=4",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(original)], check=True,
                   capture_output=True, timeout=60)
    c = {"momento_thumbnail": {"video": "V1", "inicio": 1, "fim": 2}, "duracao_final": 4.0, "formato": "horizontal"}
    saida = tmp_path / "mini.jpg"
    pipeline._thumbnail(c, {"V1": str(original)}, saida, pronto)
    img = _ler_jpg(saida)
    assert img is not None and float(np.mean(img)) < 150        # azul escuro do pronto, não o branco do original
