"""Música e ritmo (1.5.0), sem FFmpeg: encaixe na batida (±120 ms), batidas com a música em loop, escolha da
música por lote/corte (cfg_do_corte) e o aviso de risco por canal."""
import numpy as np
import pytest

from cortes_app import musica_yt, ritmo

pytestmark = pytest.mark.rapido

GRADE = [0.5 * k for k in range(1, 200)]          # 120 BPM, batida a cada 0,5 s


def test_na_batida_so_dentro_da_janela():
    assert ritmo.na_batida(1.43, GRADE) == 1.5
    assert ritmo.na_batida(1.62, GRADE) == 1.5
    assert ritmo.na_batida(1.25, GRADE) == 1.25            # longe (250 ms) de qualquer batida: fica onde está
    assert ritmo.na_batida(1.37, GRADE) == 1.37            # 130 ms: fora dos ±120 ms
    assert ritmo.na_batida(3.0, []) == 3.0


def test_batidas_no_video_repetem_com_a_musica_em_loop():
    info = {"batidas": [0.2, 1.2, 2.2], "duracao": 3.0}
    # cada volta entra na transição do fim da anterior (1.6.2: transição de 0,4 s, período de 2,6 s)
    got = ritmo.batidas_no_video(info, 7.0)
    assert got == pytest.approx([0.2, 1.2, 2.2, 2.8, 3.8, 4.8, 5.4, 6.4, 7.4, 8.0])
    assert ritmo.batidas_no_video({"batidas": [], "duracao": 3}, 10) == []


def test_fim_de_cena_vai_para_a_batida_sem_cortar_fala():
    # cena começa em 10,0 no vídeo final; fica 2,93 s -> troca em 12,93; batida em 13,0 (70 ms depois)
    rel = [(0.0, 1.5), (1.8, 3.23)]
    novo = ritmo.encaixar_fim_cena(rel, 10.0, 4.0, GRADE, 30, fim_fala=3.0)
    assert novo[:-1] == rel[:-1]
    fim = 10.0 + sum(y - x for x, y in novo)
    assert abs(fim - 13.0) < 1 / 30 + 1e-6
    # encurtar cortaria a fala (fala vai até 3,2): não mexe
    rel2 = [(0.0, 3.31)]                                     # troca em 13,31; batida 13,5 está longe (190 ms)
    assert ritmo.encaixar_fim_cena(rel2, 10.0, 4.0, GRADE, 30, fim_fala=3.2) == rel2
    rel3 = [(0.0, 3.08)]                                     # troca em 13,08 -> 13,0 tiraria 80 ms
    assert ritmo.encaixar_fim_cena(rel3, 10.0, 4.0, GRADE, 30, fim_fala=3.05) == rel3
    assert ritmo.encaixar_fim_cena(rel3, 10.0, 4.0, GRADE, 30, fim_fala=2.6)[-1][1] == pytest.approx(3.0, abs=0.02)
    # alongar além do trecho original não pode (o que vem depois no original não é desta cena)
    rel4 = [(0.0, 2.9)]
    assert ritmo.encaixar_fim_cena(rel4, 10.0, 2.92, GRADE, 30, fim_fala=2.5) == rel4


def test_zoom_e_popup_na_batida():
    cands = [(4.93, 2, 0, 1.93), (6.25, 1.5, 1, 0.25)]
    out = ritmo.encaixar_enfases(cands, GRADE)
    assert out[0][0] == 5.0 and out[0][3] == pytest.approx(2.0) and out[0][1:3] == (2, 0)
    assert out[1] == cands[1]
    pops = ritmo.encaixar_popups([{"t": 8.1, "texto": "R$ 300"}, {"t": 2.08, "texto": "12 km"}], GRADE)
    assert [p["t"] for p in pops] == [2.0, 8.0] and pops[1]["texto"] == "R$ 300"


def test_grade_so_com_ritmo_ligado_e_musica(monkeypatch):
    monkeypatch.setattr(ritmo, "analisar", lambda a: {"bpm": 120.0, "batidas": [0.5, 1.0, 1.5, 2.0], "duracao": 2.0,
                                                      "confianca": 0.9})
    assert ritmo.grade_do_render({"musica_ritmo": False}, "x.mp3") is None
    assert ritmo.grade_do_render({"musica_ritmo": True}, None) is None
    assert ritmo.grade_do_render({"musica_ritmo": True}, "x.mp3", 3.0)[:6] == pytest.approx([0.5, 1.0, 1.5, 2.1, 2.6, 3.1])
    monkeypatch.setattr(ritmo, "analisar", lambda a: {"bpm": 90.0, "batidas": [0.5], "duracao": 9.0,
                                                      "confianca": 0.05})
    assert ritmo.grade_do_render({"musica_ritmo": True}, "x.mp3") is None      # sem batida clara: nada muda


def test_andamento_de_um_envelope_sintetico():
    env = np.zeros(int(60 / ritmo.QUADRO), np.float32)
    per = 60 / 100 / ritmo.QUADRO
    for k in range(int(len(env) / per)):
        env[int(round(k * per))] = 1.0
    bpm, conf = ritmo.andamento(env)
    assert abs(bpm - 100) < 2 and conf > 0.5


def test_cfg_do_corte(app_isolado, tmp_path):
    livres = musica_yt.pasta("livres")
    (livres / "minha faixa.mp3").write_bytes(b"x" * 2000)
    fid = musica_yt._id_livre("minha faixa.mp3")
    base = {"musica_cortes": False, "musica_edicao": False, "musica_arquivo": "", "musica_pasta": "D:/m",
            "musica_lu_abaixo_voz": 18}
    assert musica_yt.cfg_do_corte(base, {}, {}) is base                 # sem escolha: igual a antes
    c = musica_yt.cfg_do_corte(base, {}, {"musica": {"modo": "faixa", "faixa": fid, "ritmo": True,
                                                     "volume": "baixo"}})
    assert c["musica_cortes"] and c["musica_edicao"] and c["musica_arquivo"].endswith("minha faixa.mp3")
    assert c["musica_pasta"] == "" and c["musica_ritmo"] is True and c["musica_lu_abaixo_voz"] == 22
    sem = musica_yt.cfg_do_corte(dict(base, musica_cortes=True), {"musica": {"modo": "nenhuma"}},
                                 {"musica": {"modo": "faixa", "faixa": fid}})
    assert not sem["musica_cortes"] and not sem["musica_edicao"]
    so_corte = musica_yt.cfg_do_corte(base, {"musica": {"modo": "faixa", "faixa": fid}}, None)
    assert so_corte["musica_cortes"] and so_corte["musica_ritmo"] is False
    apagada = musica_yt.cfg_do_corte(base, {}, {"musica": {"modo": "faixa", "faixa": "lv_naoexiste00"}})
    assert not apagada["musica_cortes"] and apagada["musica_faltando"] == "lv_naoexiste00"
    cfg_lote = musica_yt.cfg_do_corte(dict(base, musica_cortes=True), {}, {"musica": {"modo": "config", "ritmo": True}})
    assert cfg_lote["musica_cortes"] and cfg_lote["musica_pasta"] == "D:/m" and cfg_lote["musica_ritmo"]


def test_aviso_por_canal(app_isolado):
    assert not musica_yt.aviso_aceito("danilo")
    musica_yt.aceitar_aviso("danilo")
    assert musica_yt.aviso_aceito("danilo") and not musica_yt.aviso_aceito("outro")


def test_ids_e_pastas_dentro_do_app(app_isolado):
    from cortes_app import config
    assert musica_yt.pasta("youtube").parent == config.DADOS / "musicas"
    for ruim in ("../x", "yt_", "yt_a/../../b", "lv_..", "", "zz_abcdef"):
        assert not musica_yt.id_valido(ruim)
    assert musica_yt.id_valido("yt_dQw4w9WgXcQ")


# ---------------------------------------------------------------- 1.6.2: laço curto e na batida
def test_laco_162_transicao_curta_e_fallback():
    from cortes_app import efeitos
    assert efeitos.XFADE_LOOP == 0.4
    assert efeitos.periodo_loop(30.0) == 30.0 - 0.4
    assert efeitos.periodo_loop(30.0, [1.0, 2.0]) == 30.0 - 0.4          # poucas batidas: transição fixa
    assert efeitos.batidas_para_laco({"bpm": None, "batidas": [1, 2, 3]}) is None
    assert efeitos.batidas_para_laco({"bpm": 120, "confianca": 0.05, "batidas": list(range(20))}) is None
    bat = [0.25 + 0.5 * k for k in range(59)]                             # 120 BPM, faixa de 29,9 s
    assert efeitos.batidas_para_laco({"bpm": 120, "confianca": 0.6, "batidas": bat}) == bat
    per = efeitos.periodo_loop(29.9, bat)
    assert abs(per - 29.0) < 1e-6                                          # múltiplo da batida, transição cabe
    # só batidas no começo (resto sem bateria): alinhar jogaria fora a música -> fixa
    assert efeitos.periodo_loop(29.9, [0.5 * k for k in range(1, 12)]) == 29.9 - 0.4


def test_laco_162_ritmo_usa_o_mesmo_periodo():
    bat = [0.25 + 0.5 * k for k in range(59)]
    info = {"bpm": 120, "confianca": 0.6, "batidas": bat, "duracao": 29.9}
    grade = ritmo.batidas_no_video(info, 100.0)
    d = np.diff(grade)
    assert np.all(np.abs(d - 0.5) < 1e-6)                                 # a grade não quebra na emenda
