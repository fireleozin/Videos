"""Achados da 2ª rodada do crítico que dá para provar sem vídeo."""


import pytest

from cortes_app import editor_render, renderizar
from cortes_app.destaq import base as B, janela as J, midia_imagem as MI, tempo as T


def item(**k):
    return dict({"id": "i", "tipo": "midia", "video": "V1", "inicio": 1, "fim": 3, "origem": "arquivo", "ref": "x", "midia": "som",
                 "volume_db": 0, "ligado": True, "nome": "recado"}, **k)


def test_todo_som_da_pessoa_que_ninguem_ouviu_fica_mudo_e_avisa(monkeypatch, tmp_path):
    from cortes_app.destaq import acervo, midia_item
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: tmp_path)
    monkeypatch.setattr(midia_item, "_tem_audio", lambda c: True)

    def passa(e, falas=None):
        av = []
        r = MI.som_protegido({"edicoes": [e]}, {}, av, falas)
        assert bool(av) != bool(r["edicoes"])
        return bool(r["edicoes"])
    assert not passa(item()) and not passa(item(midia="video")) and passa(item(som_protegido=True))
    assert passa(item(origem="meme", ref="yt_1"))                                          # o acervo do app não é gravação da pessoa
    narra = item(id="n1", origem="gravacao", papel="narracao", linha=2.0, dur=3)
    assert not passa(narra) and not passa(narra, {"V1": []}) and passa(narra, {"n1": []}) and passa(dict(narra, som_protegido=True))


@pytest.mark.parametrize("v", [1.0, 1.5, 1.25, 2, 0.7, 3.3, 16])
@pytest.mark.parametrize("m", [18000, 18001, 26711, 54000])
def test_janela_nao_monta_a_passada_inteira(v, m):
    """10 s pedidos no meio de uma passada comprida: entra só o que está perto, e cada quadro mostra o mesmo do vídeo final."""
    n = max(1, round(m / v))
    calc = {"fps": 30, "passadas": [(0, m, v, n, "velocidade")]}
    f0 = n // 2
    f1 = min(f0 + 300, n)
    (p,), sobra = J._passadas(calc, f0, f1)
    x, y, _, q, _, fase = p
    assert q >= sobra + f1 - f0 and (y - x) <= (f1 - f0 + 22) * v + 4 or q == n
    f, mm, nn = fase or (0.0, y - x, q)
    for k in range(f1 - f0):                                     # em quadros da filmagem: a mesma conta do vídeo final
        assert x + f + (sobra + k) * mm / nn == pytest.approx((f0 + k) * m / n, abs=1e-6)
        assert x + f + (sobra + k) * mm / nn <= y + 1e-6
    assert 0 <= f < 1 and (v != 1.0 or y - x == q)


def test_congelar_depois_de_um_corte_para_no_quadro_que_ficou():
    c = {"trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 12}], "riscos": [{"id": "r", "video": "V1", "inicio": 5, "fim": 7, "ligado": True}],
         "edicoes": [{"id": "c", "tipo": "congelar", "video": "V1", "inicio": 7.0, "fim": 8.0, "acrescenta": True, "ligado": True}]}
    calc = T.calcular(c, {}, {"V1": {"dur": 12.0}}, 30)
    ps = J._pedacos(calc, 0, calc["total"])
    k = next(k for k, p in enumerate(ps) if p[3])
    assert round(ps[k][1] * 30) == round((ps[k - 1][1] + ps[k - 1][2] / 30) * 30) - 1 == 149
    # sem corte antes, continua sendo o quadro logo antes do ponto
    ps = J._pedacos(calc := T.calcular(dict(c, riscos=[]), {}, {"V1": {"dur": 12.0}}, 30), 0, calc["total"])
    assert round(next(p for p in ps if p[3])[1] * 30) == 209


def test_o_final_recusa_video_que_ninguem_ouviu(monkeypatch):
    class I:
        tem_audio, duracao = True, 9.0
    c = {"trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 9}]}
    ts = [dict(c["trechos"][0], _oi=0)]
    for falta in ({}, {"V1": {}}, {"V1": None}):
        with pytest.raises(RuntimeError, match="ouvindo"):
            renderizar._trechos_manter(c, ts, {"V1": "x"}, falta, {"V1": I}, 30)


def test_borrao_estragado_avisa(monkeypatch):
    monkeypatch.setattr(editor_render, "_AVISOS", [])
    bom = {"id": "a", "video": "V1", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2}
    editor_render.avisar_desfoque_estragado({"desfoques": [bom, dict(bom, ligado=False, x=None)]})
    assert editor_render._AVISOS == []
    editor_render.avisar_desfoque_estragado({"desfoques": [bom, dict(bom, x=None), dict(bom, w="0,2")]})
    assert "2 borrões" in editor_render._AVISOS[0]


@pytest.mark.parametrize("oc,novos", [({"inicio": 0.0, "fim": 40.0}, 1), ({"inicio": 0.9, "fim": 1.6}, 0)])
def test_so_cobre_o_palavrao_o_item_que_vai_bipar(oc, novos):
    c = {"trechos": [{"video": "V1", "inicio": 0, "fim": 60}], "_plano_versao": 2,
         "ocultar": [dict(oc, video="V1", motivo="palavrao", acao="bipar", texto="x")]}
    assert editor_render.garantir_palavroes(c, {"V1": {"palavras": [[1.0, 1.4, "caralho", 0.9]]}}, {"bipe_palavrao": True}) == novos


def test_provisorio_de_outro_pedido_igual_nao_e_apagado(tmp_path):
    um = B._parcial(tmp_path / "a.mp4")
    um.write_bytes(b"x")
    dois = B._parcial(tmp_path / "a.mp4")
    assert um != dois and um.exists()
    morto = tmp_path / "a.99999999-ab.parcial.mp4"
    morto.write_bytes(b"x")
    B._parcial(tmp_path / "a.mp4")
    assert not morto.exists()


def test_fala_ja_convertida_nao_abre_o_ffmpeg(monkeypatch):
    from cortes_app.destaq import base
    monkeypatch.setattr(base, "atrasos", lambda c: pytest.fail("mediu o arquivo"))
    falas = {"relogio": "arquivo", "palavras": [[1.0, 1.4, "oi", 0.9]]}
    assert base.falas_no_relogio("x.mp4", falas) is falas and base.falas_no_relogio("x.mp4", []) == []
