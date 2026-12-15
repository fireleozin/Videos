"""1.6.1 (M1): volume da música em 3 níveis + ajuste fino em % (a mesma escolha vale para a narração por cima)."""
import pytest

from cortes_app import efeitos, musica_yt

pytestmark = pytest.mark.rapido


def test_nivel_e_ajuste_fino_vem_da_escolha_do_lote():
    cfg = {"musica_edicao": True, "musica_lu_abaixo_voz": 18}
    novo = musica_yt.cfg_do_corte(cfg, {}, {"musica": {"modo": "config", "volume": "alto", "ajuste": 30}})
    assert novo["musica_lu_abaixo_voz"] == musica_yt.VOLUMES["alto"] and novo["musica_ajuste_pct"] == 30
    assert musica_yt.cfg_do_corte(cfg, {}, {"musica": {"modo": "config", "ajuste": 900}})["musica_ajuste_pct"] == 100
    assert musica_yt.cfg_do_corte(cfg, {}, {"musica": {"modo": "config", "ajuste": "x"}})["musica_ajuste_pct"] == 0
    assert musica_yt.cfg_do_corte(cfg, {}, None) is cfg                     # sem escolha: como antes


def test_ajuste_em_db():
    assert efeitos.ajuste_musica_db({}) == 0.0
    assert abs(efeitos.ajuste_musica_db({"musica_ajuste_pct": 30}) - 2.279) < 0.01
    assert abs(efeitos.ajuste_musica_db({"musica_ajuste_pct": 100}) - 6.02) < 0.01
    assert abs(efeitos.ajuste_musica_db({"musica_ajuste_pct": -90}) + 6.02) < 0.01  # limite: -50%
