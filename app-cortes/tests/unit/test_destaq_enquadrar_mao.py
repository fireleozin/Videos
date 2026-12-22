"""O enquadramento à mão (contrato 8.5): partes por cima do que está gravado, sem olhar o vídeo."""
import pytest
from cortes_app import editor_render, renderizar
from cortes_app.destaq import base as B, legenda_projeto as LP
from types import SimpleNamespace

INF = SimpleNamespace(largura=1920, altura=1080, vertical=False, duracao=60.0)
CFG = {"desfocar_placas": False}


def gravado(modo="auto", formato="vertical", w=1920, h=1080, trocas=()):
    am = [] if modo == "cinema" or formato == "horizontal" else [[round(k * 0.2, 3), [[0.4, 0.4, 0.1]]] for k in range(300)]
    return B._decidir({"versao": B.VERSAO, "video": "V1", "tam": 500, "dur": 60.0, "w": w, "h": h, "formato": formato, "modo": modo,
                       "cobre": [[0, 60.0]], "amostras": am, "trocas": list(trocas)})


def corte(*partes, enq=None, modo=None, formato="vertical"):
    e = {"partes": [dict({"id": f"q{k}", "video": "V1"}, **p) for k, p in enumerate(partes)], **({"modo": modo} if modo else {})}
    return {"formato": formato, "manter_tudo": True, "enquadramento": {"V1": e}, "base": {"V1": {"enquadramento": enq}} if enq else {}}


def livre(a=None, b=None, x=50, y=50, e=1):
    return {**({"inicio": a, "fim": b} if a is not None else {}), "modo": "livre", "x_pct": x, "y_pct": y, "escala": e}


def vistos(c, a=0.0, b=60.0):
    return [(round(x, 2), round(y, 2), lay, bool(am.gravado["plano"].get("vista"))) for x, y, lay, am in
            B.planos_gravados(c, "V1", None, a, b, B.modo_do_video(c, "V1"))]


def test_livre_por_cima_do_automatico():
    enq = gravado()
    assert vistos(corte(enq=enq)) == [(0, 60, "rosto", False)]
    c = corte(livre(10, 20, 70, 40, 2), enq=enq)
    assert vistos(c) == [(0, 10, "rosto", False), (10, 20, "cinema", True), (20, 60, "rosto", False)]
    assert vistos(c, 12, 15) == [(0, 3, "cinema", True)]
    v = B._enq(c, "V1")["decisoes"][1]["vista"]
    assert v["h"] == 0.5 and v["x"] + v["w"] / 2 == pytest.approx(0.7, abs=1e-4) and v["y"] + v["h"] / 2 == pytest.approx(0.4, abs=1e-4)
    w, h, x, y = editor_render.retangulo_vista(v, INF, 1080, 1920)
    assert h == 540 and abs(w / h - 9 / 16) < 0.01 and abs(x + w / 2 - 1344) < 3
    # o gravado não muda, e a parte de baixo continua a mesma decisão (mesmo recorte no mesmo instante)
    assert enq == gravado() and "a_mao" not in enq


@pytest.mark.parametrize("formato,w,h", [("horizontal", 1920, 1080), ("vertical", 1080, 1920), ("horizontal", 1080, 1920)])
def test_livre_em_qualquer_formato_sem_nada_gravado(formato, w, h, monkeypatch, tmp_path):
    a = tmp_path / "v.mp4"
    a.write_bytes(b"x")
    monkeypatch.setattr(B, "_info", lambda c: SimpleNamespace(largura=w, altura=h, duracao=60.0))
    c = corte(livre(None, None, 50, 50, 3), formato=formato)
    (x, y, lay, am), = B.planos_gravados(c, "V1", str(a), 5, 30, "auto")
    W, H = renderizar.TAMANHOS[formato]
    cw, ch, _, _ = editor_render.retangulo_vista(am.gravado["plano"]["vista"], SimpleNamespace(largura=w, altura=h), W, H)
    assert (lay, y) == ("cinema", 25) and abs(cw / ch - W / H) < 0.02 and max(cw / w, ch / h) == pytest.approx(1 / 3, abs=0.01)
    assert "livre" in B.vista_do_plano(am)["vista"]
    f = renderizar._filtro_layout(0, "cinema", SimpleNamespace(largura=w, altura=h, vertical=h > w), W, H, "", "", 0, 0,
                                  vista=B.vista_do_plano(am)["vista"])
    assert f.startswith(f"[s0]crop={cw}:{ch}:")


def test_beirada_escala_e_parte_estragada():
    v = B._vista_livre((0.0, 1.0, 1.0), 1920, 1080, "vertical")
    assert v["x"] == 0 and v["y"] == 0 and v["h"] == 1
    c = corte({"inicio": 5, "fim": 4, "modo": "livre"}, {"modo": "girar"}, dict(livre(1, 5), escala="x", x_pct=None), dict(livre(6, 9), escala=99))
    assert [(p["de"], p["vista"]) for p in B.partes_a_mao(c, "V1")] == [(1, (0.5, 0.5, 1.0)), (6, (0.5, 0.5, 4.0))]
    for ruim in (None, [], {"V1": None}, {"V1": {"partes": "x"}}, {"V1": {"partes": [None]}}):
        assert B.partes_a_mao({"enquadramento": ruim}, "V1") == []


def test_outros_modos_por_pedaco_e_o_que_falta_analisar():
    c = corte({"inicio": 10, "fim": 20, "modo": "cinema"}, enq=gravado())
    assert vistos(c) == [(0, 10, "rosto", False), (10, 20, "cinema", False), (20, 60, "rosto", False)]
    (_, _, _, am) = B.planos_gravados(c, "V1", None, 10, 20, "auto")[0]
    assert B.cinema_da_pessoa(am, False) and B.vista_do_plano(am) == {"vista": None}
    # vídeo todo em cinema com um pedaço "rosto": precisa de análise com rostos, e diz qual
    c = corte({"inicio": 10, "fim": 20, "modo": "rosto"}, enq=gravado("cinema"), modo="cinema")
    assert B.modo_para_olhar(c, "V1") == "auto" and B.planos_gravados(c, "V1", None, 0, 60, "cinema") is None
    c["base"]["V1"]["enquadramento"] = gravado("auto")
    assert vistos(c) == [(0, 10, "cinema", False), (10, 20, "rosto", False), (20, 60, "cinema", False)]
    assert B.modo_para_olhar(corte(livre(1, 2), modo="cinema"), "V1") == "cinema"


def test_divisa_perto_da_troca_de_camera_nao_deixa_lasca():
    enq = gravado(trocas=(30.0,))
    enq["decisoes"] = [dict(enq["decisoes"][0], ate=30.0), dict(enq["decisoes"][0], de=30.0)]
    ds = B._enq(corte(livre(10, 29.95), enq=enq), "V1")["decisoes"]
    assert [(d["de"], d["ate"]) for d in ds] == [(0, 10), (10, 30.0), (30.0, 60)]


def test_assinatura_so_muda_no_pedaco_mexido():
    enq = gravado()
    a, b, c = corte(enq=enq), corte(livre(10, 20), enq=enq), corte(livre(10, 20, 60), enq=enq)

    def s(x, de, ate):
        return B.assinatura("V1", de, ate, x, CFG)
    assert s(a, 30, 60) == s(b, 30, 60) and s(a, 0, 30) != s(b, 0, 30) != s(c, 0, 30)
    sem = {"formato": "vertical", "base": {"V1": {"enquadramento": enq}}}
    assert s(sem, 0, 30) == s(a, 0, 30)                                            # sem partes, a chave de antes


def test_legenda_segue_o_recorte_a_mao():
    c = corte(livre(10, 20, 40, 40, 2), enq=gravado())
    e = B._enq(c, "V1", legenda=True)
    dentro = [r for t, r in e["rostos"] if 10 <= t < 20]
    assert len(dentro) > 40 and all(r[0][0] == pytest.approx(0.5, abs=0.02) and r[0][1] == pytest.approx(0.5, abs=0.02) for r in dentro)
    assert [t for t, _ in e["planos"]] == [0, 10, 20]
    fora = [x for x in e["rostos"] if not 10 <= x[0] < 20]
    assert fora == [x for x in gravado()["rostos"] if not 10 <= x[0] < 20]
    c = corte(livre(10, 20), {"inicio": 30, "fim": 40, "modo": "duplo"}, enq=gravado())
    pecas = [{"video": "V1", "ints": [(0.0, 60.0)], "offset": 0.0, "cont": False}]
    planos, _, exato = LP.planos_e_rostos(c, pecas, {})
    assert exato and [t for t, _ in planos][-1] >= 40
    assert LP.planos_e_rostos(corte({"inicio": 1, "fim": 9, "modo": "rosto"}, modo="cinema"), pecas, {})[2] is False


def test_ida_e_volta_do_ponto_no_recorte_a_mao():
    c = corte(livre(10, 20, 70, 40, 2), enq=gravado())
    b = B.com_a_mao(c, "V1")
    info = {"w": 1920, "h": 1080}
    assert B._para_a_origem(b, 15.0, 0.5, 0.5, info, "vertical") == pytest.approx((0.7, 0.4), abs=0.003)
    a = B.area_na_origem(b, 15.0, {"x": 0, "y": 0, "w": 1, "h": 1}, info, "vertical")
    assert a["h"] == pytest.approx(0.5, abs=0.003)


def test_borrao_na_previa_segue_o_recorte_a_mao():
    c = corte(livre(10, 20, 70, 40, 2), enq=gravado())
    d = {"id": "d", "video": "V1", "inicio": 12, "fim": 25, "x": 0.68, "y": 0.35, "w": 0.04, "h": 0.1, "motivo": "placa"}
    qs = B.quadros_do_desfoque(B.com_a_mao(c, "V1"), d, {"w": 1920, "h": 1080, "dur": 60.0}, "vertical")
    dentro = [q for q in qs if q[0] < 19.9]
    assert dentro and all(q[1] + q[3] / 2 == pytest.approx(0.5, abs=0.01) and q[2] + q[4] / 2 == pytest.approx(0.5, abs=0.01)
                          and q[4] == pytest.approx(0.2, abs=0.01) for q in dentro)
    assert all(q[3] == 0 for q in qs if q[0] > 20.01)                   # no recorte do rosto (0,4) ela não aparece
