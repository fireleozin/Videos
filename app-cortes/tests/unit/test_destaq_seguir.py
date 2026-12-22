"""Borrão à mão que anda (contrato §8.6), sem vídeo: a trilha no render e o desenho dela na prévia."""
import math

import numpy as np
import pytest

from cortes_app import editor_render as E
from cortes_app.destaq import base as B, janela as J

TRILHA = [[2.0, 0.1, 0.2, 0.1, 0.05], [3.0, 0.3, 0.2, 0.1, 0.05], [4.0, 0.3, 0.4, 0.2, 0.1]]


def desfoque(**k):
    return {"id": "d1", "video": "V1", "inicio": 1.0, "fim": 6.0, "x": 0.5, "y": 0.5, "w": 0.1, "h": 0.1, "motivo": "placa", **k}


def areas(a, b, *ds, **corte):
    return E.areas_borrar({"manter_tudo": True, "desfoques": list(ds), **corte}, {}, "V1", "x.mp4", None, a, b)


def em(lista, t):
    """A caixa que cobre tudo o que está borrado em `t`."""
    v = [p for p in lista if p["t0"] - 1e-9 <= t <= p["t1"] + 1e-9]
    return (min(p["x"] for p in v), min(p["y"] for p in v), max(p["x"] + p["w"] for p in v), max(p["y"] + p["h"] for p in v)) if v else None


# ---------------------------------------------------------------- render
def test_sem_trilha_nada_muda():
    d = E.normalizar_desfoques([desfoque()])[0]
    assert "trilha" not in d
    assert areas(0.0, 10.0, desfoque()) == [{"x": 0.5, "y": 0.5, "w": 0.1, "h": 0.1, "t0": 1.0, "t1": 6.0}]


@pytest.mark.parametrize("ruim", [[], None, "x", 7, [[1, 2]], [[1, "a", 0, 0.1, 0.1]], [[1, float("nan"), 0, 0.1, 0.1]], [None], {"a": 1},
                                  [[1, 0.2, 0.2, 0, 0]], [[1, 1.4, 0.2, 0.1, 0.1]]])
def test_trilha_estragada_vira_caixa_parada(ruim):
    assert areas(0.0, 10.0, desfoque(trilha=ruim)) == areas(0.0, 10.0, desfoque())


def test_ponto_ruim_no_meio_nao_tira_a_trilha():
    boa = areas(0.0, 10.0, desfoque(trilha=TRILHA))
    assert areas(0.0, 10.0, desfoque(trilha=[TRILHA[2], [9, None, 0, 0, 0], TRILHA[0], TRILHA[1]])) == boa


def test_entre_dois_pontos_cobre_os_dois_e_as_pontas_param():
    r = areas(0.0, 10.0, desfoque(trilha=TRILHA))
    assert em(r, 0.9) is None and em(r, 6.1) is None
    assert em(r, 1.2) == pytest.approx((0.1, 0.2, 0.2, 0.25))            # antes do primeiro
    assert em(r, 2.5) == pytest.approx((0.1, 0.2, 0.4, 0.25))
    assert em(r, 3.5) == pytest.approx((0.3, 0.2, 0.5, 0.5))
    assert em(r, 5.9) == pytest.approx((0.3, 0.4, 0.5, 0.5))             # depois do último
    assert all(x["t1"] == y["t0"] for x, y in zip(r, r[1:]))             # sem buraco


def test_trecho_cortado_e_copia():
    """O relógio é o do trecho: cortar no meio, ou repetir o pedaço, dá a mesma caixa no mesmo instante da filmagem."""
    todo = areas(0.0, 10.0, desfoque(trilha=TRILHA))
    for a, b in ((2.3, 3.7), (3.0, 3.2), (4.5, 9.0), (0.0, 1.5)):
        r = areas(a, b, desfoque(trilha=TRILHA))
        assert min(p["t0"] for p in r) >= 0 and max(p["t1"] for p in r) <= b - a + 1e-9
        for t in np.linspace(a + 0.01, b - 0.01, 23):
            if all(abs(t - k) > 0.005 for k in (1, 2, 3, 4, 6)):
                assert em(r, t - a) == (pytest.approx(em(todo, t)) if em(todo, t) else None)
    assert areas(6.5, 9.0, desfoque(trilha=TRILHA)) == []


def test_sem_inicio_e_fim_vale_o_trecho_todo():
    r = areas(0.0, 10.0, desfoque(trilha=TRILHA, inicio=None, fim=None))
    assert (r[0]["t0"], r[-1]["t1"]) == (0.0, 10.0)


def test_rosto_anda_com_o_borrao_de_rosto():
    assert all(p["rosto"] for p in areas(0.0, 10.0, desfoque(trilha=TRILHA, motivo="rosto")))
    assert not any("rosto" in p for p in areas(0.0, 10.0, desfoque(trilha=TRILHA)))


def test_muitos_desfoques_no_projeto_nao_somem():
    ds = [desfoque(id=f"d{k}", x=k / 100) for k in range(30)]
    assert len(areas(0.0, 10.0, *ds)) == 30
    assert len(areas(0.0, 10.0, *ds, manter_tudo=False)) == 30                  # nos cortes de hoje também: o limite de 12 saiu
    assert J._tem_desfoque({"desfoques": [desfoque(inicio=0, fim=1)] * 20 + [desfoque(inicio=50, fim=60)]}, "V1", 52, 53)


def test_trilhas_juntas_com_placas_passam_pelo_limite():
    """Muitos pedaços vão para a máscara, sem misturar com as trilhas das placas (números) nem estourar."""
    longa = [[k / 10, 0.2 + 0.1 * math.sin(k), 0.3, 0.1, 0.05] for k in range(400)]
    r = areas(0.0, 40.0, desfoque(trilha=longa, inicio=0, fim=40), desfoque(trilha=longa, inicio=0, fim=40, x=0.7))
    juntas, _ = E.juntar_areas(r + [{"x": 0.1, "y": 0.1, "w": 0.1, "h": 0.1, "t0": 1, "t1": 2, "placa": True, "trilhas": [7]}], limite=20)
    assert len(juntas) <= 20
    assert all(any(p["t0"] <= t <= p["t1"] for p in juntas) for t in np.linspace(0, 40, 200))


# ---------------------------------------------------------------- prévia
DEITADO, EM_PE = {"dur": 30.0, "fps": 30, "w": 1920, "h": 1080, "tem_audio": True}, {"dur": 30.0, "fps": 30, "w": 1080, "h": 1920, "tem_audio": True}


def enq(layout, modo="auto", formato="vertical", **k):
    c = [[t / 5, round(0.5 + 0.45 * math.sin(t / 9), 4)] for t in range(75, 126)]
    lados = {"rosto": {"meio": c}, "duplo": {"esq": [[15.0, 0.28], [20.0, 0.33]], "dir": [[15.0, 0.7]]}}
    return {"enquadramento": {"versao": 1, "formato": formato, "modo": modo, "dur": 30.0, "w": 1920, "h": 1080, "amostras": [], "trocas": [],
                              "cobre": [[0, 30]], "decisoes": [
                                  {"de": 0.0, "ate": 15.0, "layout": "cinema"},
                                  {"de": 15.0, "ate": 25.0, "layout": layout, "alt": 0.8 if layout == "rosto" else None, "fixo": False,
                                   "rosto_min": 0.0, "abertos": [[18.0, 19.0]], "olhos": {"meio": 0.4, "esq": 0.4, "dir": 0.4},
                                   "centros": lados.get(layout, {})}, {"de": 25.0, "ate": 30.0, "layout": "cinema"}], **k}}


def interpolar(quadros, t):
    a = [p for p in quadros if p[0] <= t][-1]
    b = [p for p in quadros if p[0] >= t][0]
    f = 0 if b[0] == a[0] else (t - a[0]) / (b[0] - a[0])
    return [x + (y - x) * f for x, y in zip(a[1:], b[1:])]


CASOS = {
    "em_pe": ({}, EM_PE, "vertical"), "deitado": ({}, DEITADO, "horizontal"), "em_pe_no_deitado": ({}, EM_PE, "horizontal"),
    "cinema": ({"enquadramento": {"modo": "cinema"}}, DEITADO, "vertical"), "rosto": (enq("rosto"), DEITADO, "vertical"),
    "duplo": (enq("duplo"), DEITADO, "vertical")}


@pytest.mark.parametrize("nome", CASOS)
def test_quadros_sao_a_ida_da_volta(nome):
    """O que a tela desenha, levado de volta à filmagem por _para_a_origem, é a caixa do borrão (erro de até 1%)."""
    base, info, formato = CASOS[nome]
    trilha = [[12 + k / 4, 0.3 + 0.008 * k, 0.35 + 0.002 * k, 0.12, 0.2] for k in range(52)]
    d = desfoque(trilha=trilha, inicio=11.0, fim=26.0)
    qs = B.quadros_do_desfoque(base, d, info, formato)
    assert qs[0][0] == 11.0 and qs[-1][0] == pytest.approx(26.0, abs=0.0021) and [p[0] for p in qs] == sorted(p[0] for p in qs)
    caixas, vistos = B.caixas_do_desfoque(E.normalizar_desfoques([d])[0], 0, 30), 0
    for t in np.linspace(11.02, 25.98, 700):
        if any(abs(t - k) < 0.04 for k in (15, 18, 19, 25)) or any(abs(t - p[0]) < 0.002 for p in trilha):
            continue
        x, y, w, h = interpolar(qs, t)
        assert min(x, y) >= 0 and x + w <= 1.0001 and y + h <= 1.0001
        cx = next(c for a, b, c in caixas if a <= t <= b)
        # a verdade: os cantos da caixa levados pelo inverso da volta, em cada metade possível
        alvos = []
        for metade in (0.25, 0.75):
            p0, p1 = (B._para_a_origem(base, t, v, v, info, formato, True, metade) for v in (0.0, 1.0))
            f0, f1 = (0.0, 1.0) if nome != "duplo" or not 15 <= t < 25 or 18 <= t < 19 else (0.0, 0.5) if metade < 0.5 else (0.5, 1.0)
            r = [min(max((c - p0[k % 2]) / (p1[k % 2] - p0[k % 2]), (0.0, f0)[k % 2]), (1.0, f1)[k % 2])
                 for k, c in enumerate((cx[0], cx[1], cx[0] + cx[2], cx[1] + cx[3]))]
            alvos.append((r[0], r[1], r[2] - r[0], r[3] - r[1]))
        certo = max(alvos, key=lambda r: r[2] * r[3])
        certo = next(r for r in alvos if r[2] * r[3] >= certo[2] * certo[3] / 1.03)          # empate: a metade de cima
        if certo[2] <= 0.02:               # entrando ou saindo pela borda: um quadro de diferença
            assert w <= 0.04
            continue
        vistos += 1
        assert abs(x - certo[0]) < 0.01 and abs(y - certo[1]) < 0.01 and abs(x + w - certo[0] - certo[2]) < 0.01 \
            and abs(y + h - certo[1] - certo[3]) < 0.01, (t, (x, y, w, h), certo)
    assert vistos > 100


def test_fora_do_recorte_e_caixa_zero():
    d = desfoque(x=0.95, y=0.4, w=0.03, h=0.1, inicio=20.0, fim=20.5)
    qs = B.quadros_do_desfoque(enq("rosto", dur=30.0), d, DEITADO, "vertical")
    assert qs and all(p[3] == p[4] == 0 for p in qs)


def test_sem_enquadramento_gravado_nao_inventa():
    assert B.quadros_do_desfoque({}, desfoque(), DEITADO, "vertical") == []
    assert B.quadros_do_desfoque(None, desfoque(), EM_PE, "vertical")
    assert B.quadros_do_desfoque({}, desfoque(ligado=False), EM_PE, "vertical") == []
    assert B.quadros_do_desfoque({}, desfoque(inicio=40, fim=50), EM_PE, "vertical") == []


def test_caixa_parada_de_uma_hora_e_barata():
    n = 18000
    e = enq("rosto")
    e["enquadramento"]["decisoes"] = [{"de": 60.0 * k, "ate": 60.0 * (k + 1), "layout": "rosto", "alt": None, "olhos": {}, "abertos": [], "centros": {
        "meio": [[60.0 * k + j / 5, 0.5 + 0.2 * math.sin(j / 40)] for j in range(300)]}} for k in range(n // 300)]
    import time
    t = time.perf_counter()
    qs = B.quadros_do_desfoque(e, desfoque(inicio=0, fim=3600), dict(DEITADO, dur=3600.0), "vertical")
    assert time.perf_counter() - t < 4.0 and 2 < len(qs) < 40000


# ---------------------------------------------------------------- a trilha
def test_enxugar_nao_perde_cobertura():
    pts = [(k / 30, 0.2 + 0.1 * math.sin(k / 11), 0.3 + 0.0004 * k, 0.35 + 0.1 * math.sin(k / 11) + 0.0003 * k, 0.4 + 0.0004 * k) for k in range(300)]
    r = B._enxugar_trilha(pts)
    assert len(r) < 120 and r[0] == pts[0] and r[-1] == pts[-1]
    for p in pts:
        a, b = [q for q in r if q[0] <= p[0]][-1], [q for q in r if q[0] >= p[0]][0]
        assert min(a[1], b[1]) <= p[1] + 1e-6 and min(a[2], b[2]) <= p[2] + 1e-6
        assert max(a[3], b[3]) >= p[3] - 1e-6 and max(a[4], b[4]) >= p[4] - 1e-6
