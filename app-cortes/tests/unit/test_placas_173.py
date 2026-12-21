"""1.7.3: regras puras do desfoque de placas (sem FFmpeg): pontas da trilha, tamanho da placa, juntar_areas por
janela de tempo e áreas com o tempo trocado."""
import pytest

from cortes_app import editor_render as er, placas


def _dets(t0, n, passo=0.133, x=0.4, vx=0.0, w=0.1):
    return [{"t": round(t0 + k * passo, 3), "x": x + vx * k * passo, "y": 0.6, "w": w, "h": 0.04, "nota": 0.95}
            for k in range(n)]


def test_trilha_perto_do_inicio_do_trecho_borra_desde_ele():
    tr = placas.trilhas(_dets(3.0, 6), cortes=(0.0,))
    assert min(t["inicio"] for t in tr) == 0.0
    longe = placas.trilhas(_dets(9.0, 6), cortes=(0.0,))
    assert min(t["inicio"] for t in longe) == pytest.approx(9.0 - placas.ANTES)


def test_seguir_estende_a_trilha_para_tras_e_para_frente():
    chamadas = []

    def seguir(tr):
        chamadas.append(len(tr))
        antes = [dict(tr[0], t=round(tr[0]["t"] - 0.133 * k, 3), seguida=True) for k in range(20, 0, -1)]
        return antes + tr
    tr = placas.trilhas(_dets(10.0, 6), seguir=seguir)
    assert chamadas == [6]
    assert min(t["inicio"] for t in tr) == pytest.approx(10.0 - 20 * 0.133 - placas.ANTES, abs=0.01)


def test_ponta_parada_cresce_para_o_lado_do_movimento():
    """Placa andando para a direita: depois da última detecção a caixa cobre também o lado para onde ela ia."""
    tr = placas.trilhas(_dets(5.0, 10, vx=0.05))
    ult = max(tr, key=lambda t: t["fim"])
    parada = [t for t in tr if t["inicio"] < 5.0][0]
    caixa = 0.1 * (1 + 2 * placas.FOLGA_CV[0])
    assert ult["w"] > caixa + 0.03                            # mais larga para a frente
    assert parada["w"] > caixa + 0.03 and parada["x"] < 0.4 - 0.032 - 0.03   # e, antes da 1ª, para trás


def test_caixa_curta_cresce_ate_o_tamanho_da_placa():
    """O detector achou só parte das letras numa leitura: a caixa cresce a diferença para os dois lados."""
    ds = _dets(5.0, 7)
    ds[3]["w"] = 0.06
    tr = placas.trilhas(ds)
    curta = [t for t in tr if t["inicio"] == pytest.approx(ds[2]["t"]) or t["inicio"] == pytest.approx(ds[3]["t"])]
    for t in curta:
        assert t["x"] <= 0.4 - 0.1 * placas.FOLGA_CV[0] + 1e-6
        assert t["x"] + t["w"] >= 0.5 + 0.1 * placas.FOLGA_CV[0] - 1e-6


def test_juntar_areas_tempo_trocado_e_invalido():
    areas = [{"x": 0.1, "y": 0.1, "w": 0.1, "h": 0.1, "t0": 5.0, "t1": 3.0},
             {"x": 0.5, "y": 0.5, "w": 0.1, "h": 0.1, "t0": "x", "t1": 2.0}]
    juntas, forcou = er.juntar_areas(areas)
    assert not forcou and len(juntas) == 1
    assert juntas[0]["t0"] == 3.0 and juntas[0]["t1"] == 5.0
    f = er.filtro_borrar({"borrar": [dict(areas[0])], "inf": _Inf()}, 0)
    assert "between(t,3.000,5.000)" in f


class _Inf:
    largura, altura, fps = 1280, 720, 30.0


def test_limite_vale_por_janela_de_tempo():
    """10 min com 1 placa a cada 2 s (~300 placas): cada janela de 60 s cabe no limite sem juntar placas diferentes;
    antes o limite era do trecho inteiro e virava pedaços do tamanho da tela."""
    areas = []
    for k in range(300):
        for j in range(8):
            t = k * 2.0 + j * 0.15
            areas.append({"x": (k % 9) * 0.1, "y": 0.6 + (k % 3) * 0.1, "w": 0.06, "h": 0.03, "t0": t,
                          "t1": t + 0.2, "placa": True, "trilha": k})
    juntas, forcou = er.juntar_areas(areas)
    assert not forcou                                         # ~30 placas por minuto: cabe sem aumentar nada
    assert max(p["w"] * p["h"] for p in juntas) < 0.01
    assert er.contar_placas(juntas) == 300
    for v in er._por_janela(juntas, er.JANELA_LIMITE).values():
        assert len(v) <= er.MAX_AREAS_TRECHO
    # numa janela só com mais que o limite, só ela aumenta os pedaços
    densas = [{"x": (k % 20) / 20, "y": 0.5, "w": 0.04, "h": 0.04, "t0": 120 + k * 0.2, "t1": 120 + k * 0.2 + 0.1,
               "placa": True, "trilha": 1000 + k} for k in range(250)]
    juntas2, forcou2 = er.juntar_areas(areas + densas)
    assert forcou2
    fora = [p for p in juntas2 if p["t1"] < 115 or p["t0"] > 185]
    assert max(p["w"] * p["h"] for p in fora) < 0.01         # as outras janelas não mudaram


def test_sem_pasta_muitos_pedacos_volta_ao_limite_do_trecho():
    areas = [{"x": (k % 20) / 20, "y": 0.5, "w": 0.04, "h": 0.04, "t0": k * 0.5, "t1": k * 0.5 + 0.3,
              "placa": True, "trilhas": [k]} for k in range(400)]
    f = er.filtro_borrar({"borrar": areas, "inf": _Inf()}, 0)
    assert "movie=" not in f and f.count("overlay=") <= er.MAX_AREAS_TRECHO
