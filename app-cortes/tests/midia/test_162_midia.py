"""1.6.2: barra de progresso no render final, capa sem legenda num quadro forte e "Som original mais baixo" na
narração com música (-14 LUFS mantido)."""
import copy
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG
from cortes_app import capa, narracao, pipeline

from test_narracao_midia import NARR, VIDEO_FALA, _rms, lote_narracao  # noqa: F401  (fixture reaproveitada)
from test_render_sintetico import cena, conferir, renderizar  # noqa: F401


def _ff(args):
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y"] + args, check=True, capture_output=True, timeout=180)


def _faixa(arq, t, y0, h):
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t:.2f}", "-i", str(arq), "-frames:v", "1",
                        "-vf", f"crop=iw:{h}:0:{y0}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, timeout=60, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(h, -1, 3)


def _amarelo(px) -> np.ndarray:
    return (px[..., 0] > 190) & (px[..., 1] > 150) & (px[..., 2] < 90)


def test_barra_de_progresso_enche_embaixo(cena):  # noqa: F811
    V, T, cfg, tmp = cena
    cfg = copy.deepcopy(cfg)
    cfg["aparencia"]["barra_progresso"] = {"mostrar": True, "so_longos": False}
    c, saida, dur = renderizar((V, T, cfg, tmp), "em_pe", previa=False)
    conferir(saida, dur, previa=False)
    cedo, tarde = _faixa(saida, dur * 0.25, 1906, 12), _faixa(saida, dur * 0.8, 1906, 12)
    f1, f2 = _amarelo(cedo[6]).mean(), _amarelo(tarde[6]).mean()
    assert 0.1 < f1 < 0.4 and 0.65 < f2 < 0.95, (f1, f2)          # enche da esquerda para a direita
    acima = _faixa(saida, dur * 0.25, 1880, 12)[6]                  # o trilho escurece o resto da borda
    assert int(cedo[6][-5].astype(int).sum()) < 0.75 * int(acima[-5].astype(int).sum())


def test_barra_desligada_por_padrao(cena):  # noqa: F811
    c, saida, dur = renderizar(cena, "em_pe", previa=False)
    borda, acima = _faixa(saida, dur * 0.25, 1906, 12)[6], _faixa(saida, dur * 0.25, 1880, 12)[6]
    assert abs(int(borda[-5].astype(int).sum()) - int(acima[-5].astype(int).sum())) < 60   # sem trilho escuro


def test_capa_escolhe_quadro_claro_e_nitido_sem_legenda(tmp_path):
    v = tmp_path / "metade preta.mp4"       # 0-6 s preto (câmera tapada), 6-12 s imagem nítida com som
    _ff(["-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=6", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=6",
         "-f", "lavfi", "-i", "sine=f=300:d=12", "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
         "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(v)])
    item = {"trechos": [{"video": "V1", "inicio": 0, "fim": 12}]}
    esc = capa.escolher(item, {"V1": str(v)}, n=6)
    assert esc and esc["t"] > 6.0, esc
    jpg = tmp_path / "capa.jpg"
    assert capa.gravar(str(v), esc["t"], jpg, vertical=True, cx=esc.get("cx"))
    r = subprocess.run([FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(jpg)], capture_output=True, text=True, timeout=30)
    w, h = (int(x) for x in r.stdout.strip().split(","))
    assert w == 540 and abs(h / w - 16 / 9) < 0.02                 # 9:16, recortado do deitado
    assert capa.escolher({"trechos": []}, {"V1": str(v)}) is None


@pytest.mark.parametrize("ligado", [True])
def test_som_original_mais_baixo_com_musica(lote_narracao, tmp_path, ligado):  # noqa: F811
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR, nome="mais_baixo")
    mus = tmp_path / "faixa.m4a"
    _ff(["-f", "lavfi", "-i", "sine=f=3000:d=5", "-c:a", "aac", str(mus)])
    cfg = dict(pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")), musica_edicao=True, musica_arquivo=str(mus),
               musica_pasta="", musica_lu_abaixo_voz=14)
    niveis = {}
    for op in (False, ligado):
        narracao.ajustar(lote, {"original_mais_baixo": op}, cfg)
        saida = tmp_path / f"mb_{op}.mp4"
        trab = tmp_path / f"trab_mb_{op}"
        narracao.renderizar(lote, item, cfg, trab, saida)
        niveis[op] = _rms(saida, 6.8, 1.0, 220)                   # vão sem narração: o som original (220 Hz)
        rel = item["relatorio_render"]
        assert rel["lufs"] is not None and -15.0 <= rel["lufs"] <= -13.0, rel["lufs"]
        assert rel["pico_dbtp"] is None or rel["pico_dbtp"] <= -1.0
        assert ("volume=-4.0dB[amb0]" in (trab / "final.txt").read_text(encoding="utf-8")) == op
    assert narracao.para_tela(lote, cfg)["original_mais_baixo"] is True
    assert niveis[False] - niveis[True] > 1.5, niveis             # mais baixo (o loudnorm final recupera parte)
