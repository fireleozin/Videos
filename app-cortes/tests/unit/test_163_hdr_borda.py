"""1.6.3 (crítico visual), rápido (sem FFmpeg): o peak do hable pelo pico medido do HDR e a rampa do alfa do desfoque
só na folga (a caixa inteira com alfa 1)."""
import re
from types import SimpleNamespace

import pytest

from cortes_app import editor_render as er
from cortes_app import midia


# ---------------------------------------------------------------- HDR: peak pelo pico medido
def test_peak_por_pico():
    assert midia.peak_por_pico(None) == midia.PEAK_PADRAO            # sem medida: o calibrado
    assert midia.peak_por_pico(4.9) == midia.PEAK_PADRAO             # HLG com altas luzes (celular): o calibrado
    assert midia.peak_por_pico(midia.PICO_CALIBRADO) == midia.PEAK_PADRAO
    assert midia.peak_por_pico(1.0) == pytest.approx(1.2)            # BT.2408: branco de referência quase branco
    assert midia.peak_por_pico(0.4) == midia.PEAK_PADRAO             # cena escura (noite sem farol): o calibrado, sem salto
    # sem salto entre vídeos parecidos: cresce sempre, devagar
    vals = [midia.peak_por_pico(1.0 + k * 0.05) for k in range(0, 31)]
    assert all(b >= a for a, b in zip(vals, vals[1:]))
    assert max(b / a for a, b in zip(vals, vals[1:])) < 1.15


def test_filtro_sdr_sem_medida_e_o_calibrado(monkeypatch):
    monkeypatch.setattr(midia, "tem_zscale", lambda: True)
    inf = midia.InfoVideo("nao_existe.mp4", 3.0, 1920, 1080, 30.0, True, "arib-std-b67", 10)
    f = midia.filtro_sdr(inf)
    assert "tonemap=hable:desat=0," in f and "peak=" not in f


def test_filtro_sdr_com_pico_baixo_usa_peak(monkeypatch):
    monkeypatch.setattr(midia, "tem_zscale", lambda: True)
    monkeypatch.setattr(midia, "pico_hdr", lambda inf: 0.99)
    inf = midia.InfoVideo("x.mp4", 3.0, 1920, 1080, 30.0, True, "smpte2084", 10)
    assert "tonemap=hable:desat=0:peak=1.2,zscale=t=bt709" in midia.filtro_sdr(inf)


# ---------------------------------------------------------------- desfoque: alfa 1 na caixa inteira
def _alfa(expr: str, X: int, Y: int, Wm: int, Hm: int) -> float:
    py = expr.replace("min(", "min(").replace("W-1-X", f"{Wm}-1-{X}").replace("H-1-Y", f"{Hm}-1-{Y}")
    py = re.sub(r"\bX\b", str(X), py)
    py = re.sub(r"\bY\b", str(Y), py)
    return max(0.0, min(1.0, eval(py)))  # noqa: S307  (expressão nossa, só números)


@pytest.mark.parametrize("caixa", [(100, 100, 160, 60), (500, 300, 400, 200), (0, 500, 200, 80),
                                   (1100, 640, 180, 80), (700, 60, 60, 30), (1, 1, 1278, 718)])
def test_alfa_e_1_na_caixa_e_a_rampa_fica_na_folga(caixa):
    W, H = 1280, 720
    x, y, w, h = caixa
    f = er.filtro_borrar({"borrar": [{"x": x / W, "y": y / H, "w": w / W, "h": h / H, "t0": None, "t1": None}],
                          "inf": SimpleNamespace(largura=W, altura=H)}, 0)
    m = re.search(r"crop=(\d+):(\d+):(\d+):(\d+),scale=\d+:\d+:flags=area,(?:gblur=sigma=[\d.]+:threads=1,)?"
                  r"(?:scale=(\d+):(\d+):flags=bicubic,format=yuva420p,geq=.*?a='255\*clip\((.*?),0,1\)',)?"
                  r"scale=(\d+):(\d+):flags=bicubic", f)
    assert m, f
    w2, h2, x0, y0 = (int(v) for v in m.group(1, 2, 3, 4))
    if m.group(7) is None:                          # sem rampa nenhuma (caixa colada nas bordas do quadro)
        return
    mw, mh, expr = int(m.group(5)), int(m.group(6)), m.group(7)
    # pixel médio que a ampliação bicúbica lê para o 1º/último pixel da caixa (com os vizinhos): tudo com alfa 1
    sx, sy = mw / w2, mh / h2
    for X in range(mw):
        for Y in range(mh):
            fx0, fx1 = (X - 2 + 0.5) / sx - 0.5, (X + 2 + 0.5) / sx - 0.5      # pixels cheios que este influencia
            fy0, fy1 = (Y - 2 + 0.5) / sy - 0.5, (Y + 2 + 0.5) / sy - 0.5
            influencia_caixa = fx1 >= x - x0 and fx0 <= x + w - 1 - x0 and fy1 >= y - y0 and fy0 <= y + h - 1 - y0
            if influencia_caixa:
                assert _alfa(expr, X, Y, mw, mh) == 1.0, (X, Y)
    # a rampa existe e começa do zero na borda externa (lado que não encosta no quadro)
    assert any(_alfa(expr, X, 0 if y0 > 0 else mh // 2, mw, mh) < 0.5 for X in range(mw)) or \
        any(_alfa(expr, 0 if x0 > 0 else mw // 2, Y, mw, mh) < 0.5 for Y in range(mh))
    # na borda do quadro não há rampa
    if x0 == 0:
        assert _alfa(expr, 0, mh // 2, mw, mh) == 1.0
    if y0 + h2 >= H - 1:
        assert _alfa(expr, mw // 2, mh - 1, mw, mh) == 1.0
