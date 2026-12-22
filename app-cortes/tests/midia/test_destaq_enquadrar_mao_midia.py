"""Enquadramento à mão em vídeo de verdade: base, janela e vídeo final mostram o mesmo recorte, com a placa borrada."""
import numpy as np
import pytest

import test_destaq_base_midia as M
from cortes_app.destaq import base as B, janela as J
from test_destaq_base_midia import pronto, video  # noqa: F401  (fixtures)

pytestmark = pytest.mark.midia
PARTE = {"id": "q1", "video": "V1", "inicio": 3.0, "fim": 7.0, "modo": "livre", "x_pct": 70, "y_pct": 50, "escala": 1}
X0, X1 = 1040, 1646                             # o recorte pedido na PARTE, em pixels da filmagem


def test_recorte_a_mao_igual_na_base_na_janela_e_no_final(pronto, video, tmp_path):  # noqa: F811
    cfg = dict(pronto, limpar_audio=False)
    c = M.corte(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 10}], enquadramento={"V1": {"modo": "auto", "partes": [PARTE]}})
    c["base"] = M.analisado(video, cfg, c)
    base = M.quadros(B.fazer_pedaco(video, "V1", 0, 10, c, cfg, tmp_path / "b.mp4")["arquivo"])
    fim = M.quadros(M.final(video, cfg, c, tmp_path), 540, 960)
    jan = M.quadros(J.renderizar_janela(c, {"V1": video}, {"V1": M.PALAVRAS}, cfg, 2, 8, None, tmp_path / "j.mp4"))
    assert len(base) == len(fim) == 300 and len(jan) == 180
    inteiro = M.quadros(video)[91]
    certo = M.recorte(M.cv2.resize(inteiro[:, X0:X1], (540, 960), interpolation=M.cv2.INTER_AREA))      # a mesma régua, recortada aqui
    for nome, qs, zero in (("base", base, 0), ("final", fim, 0), ("janela", jan, 60)):
        for q in (91, 150, 208):
            x0, x1 = M.recorte(qs[q - zero])
            assert (x0, x1) == pytest.approx(certo, abs=0.004), (nome, q)
        for q in (88, 211):                        # um passo fora da parte, o recorte segue o rosto de novo
            x0, x1 = M.recorte(qs[q - zero])
            assert (x0 + x1) / 2 == pytest.approx(M.rosto_x(q / 30), abs=0.03), (nome, q)
    assert max(np.abs(a.astype(int) - b).mean() for a, b in zip(base[::15], fim[::15])) < 4


def test_sem_base_o_final_analisa_so_o_que_precisa(pronto, video, tmp_path, monkeypatch):  # noqa: F811
    """Vídeo "cinema" com um pedaço "livre": nada a analisar. Deitado com zoom de 2x no canto de cima: sai o canto."""
    cfg = dict(pronto, limpar_audio=False, desfocar_placas=False)
    M.proibir_analise(monkeypatch)
    c = M.corte(formato="horizontal", modo="cinema", trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 6}],
                enquadramento={"V1": {"partes": [dict(PARTE, x_pct=0, y_pct=0, escala=2)]}})
    qs = M.quadros(M.final(video, cfg, c, tmp_path), 960, 540)
    assert M.numero(qs[80]) == 80
    # as 5 primeiras barras do contador agora ocupam o quadro todo
    faixa = qs[120][10:30].mean(axis=(0, 2))
    assert [int(faixa[int(960 * (k + 0.5) / 5)] > 125) for k in range(5)] == [120 >> k & 1 for k in range(5)]
    assert not c["relatorio_render"]["avisos"], c["relatorio_render"]["avisos"]


def test_pedaco_no_rosto_num_video_de_cena_toda(pronto, video, tmp_path):  # noqa: F811
    cfg = dict(pronto, limpar_audio=False, desfocar_placas=False)
    c = M.corte(modo="cinema", trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 9}],
                enquadramento={"V1": {"modo": "cinema", "partes": [dict(PARTE, modo="rosto")]}})
    qs = M.quadros(M.final(video, cfg, c, tmp_path), 540, 960)
    x0, x1 = M.recorte(qs[150])
    assert (x0 + x1) / 2 == pytest.approx(M.rosto_x(5.0), abs=0.05) and x1 - x0 < 0.4
    nitidez = [np.abs(np.diff(qs[k][100:200].astype(int), axis=1)).mean() for k in (60, 150)]
    assert nitidez[0] < 0.3 * nitidez[1], nitidez             # fora da parte, a cena toda com o fundo desfocado
