"""1.6.2: capítulos do YouTube (regras: 0:00 primeiro, 3+, 10 s cada), barra de progresso e previsões."""
from datetime import datetime

import pytest

from cortes_app import barra_progresso, capitulos, previsao

pytestmark = pytest.mark.rapido


def _item(caps, durs, reais=True, **kw):
    trechos, inicios, acc = [], [], 0.0
    for nome, d in zip(caps, durs):
        trechos.append({"video": "V1", "inicio": acc, "fim": acc + d, "capitulo": nome})
        inicios.append(acc)
        acc += d
    it = {"trechos": trechos, "duracao_final": acc, **kw}
    if reais:
        it["inicios_trechos"] = inicios
    return it


def test_regras_do_youtube():
    r = capitulos.montar(_item(["A meta do dia", "Corrida pro aeroporto", "Corrida pro aeroporto", "Fechamento: R$ 412"],
                               [40, 30, 30, 50]))
    assert [c["t"] for c in r["validos"]] == [0.0, 40.0, 100.0]
    assert [c["titulo"] for c in r["validos"]] == ["A meta do dia", "Corrida pro aeroporto", "Fechamento: R$ 412"]
    assert r["texto"].splitlines()[0] == "0:00 A meta do dia" and r["aviso"] is None and r["real"]


def test_capitulo_curto_junta_no_anterior_e_poucos_nao_vao():
    r = capitulos.montar(_item(["Abertura", "Rápido", "Meio", "Fim"], [30, 5, 40, 40]))
    assert [c["titulo"] for c in r["validos"]] == ["Abertura", "Meio", "Fim"]
    assert all(b["t"] - a["t"] >= 10 for a, b in zip(r["validos"], r["validos"][1:]))
    r2 = capitulos.montar(_item(["A", "B", "C"], [30, 30, 6]))          # o último ficou com 6 s
    assert r2["validos"] == [] and r2["aviso"]
    r3 = capitulos.montar(_item(["Só um"], [300]))
    assert r3["validos"] == [] and "3 capítulos" in r3["aviso"]


def test_sem_nomes_usa_um_por_video_e_a_fala_nunca_trecho():
    it = {"trechos": [{"video": "V1", "inicio": 0, "fim": 60}, {"video": "V2", "inicio": 0, "fim": 60},
                      {"video": "V3", "inicio": 0, "fim": 60}], "inicios_trechos": [0, 60, 120], "duracao_final": 180}
    trs = {"V1": {"segmentos": [{"ini": 1, "fim": 4, "texto": "Então, bora pro aeroporto agora."}]},
           "V2": {"segmentos": [{"ini": 1, "fim": 4, "texto": "Que porra de trânsito é esse."}]},
           "V3": {"segmentos": []}}
    r = capitulos.montar(it, trs)
    tit = [c["titulo"] for c in r["validos"]]
    assert len(tit) == 3 and tit[0].startswith("Bora pro aeroporto")
    assert "porra" not in tit[1].lower() and "p*rra" in tit[1].lower()      # palavrão mascarado como na legenda
    assert not any(t.lower().startswith("trecho") for t in tit)


def test_ajustes_renomear_tirar_desligar():
    it = _item(["A meta do dia", "Corrida", "Posto", "Fechamento"], [40, 40, 40, 40])
    it["capitulos_ajustes"] = {"nomes": {"Corrida": "Corrida pro aeroporto\n2:00 extra"}, "removidos": ["A meta do dia"]}
    r = capitulos.montar(it)
    assert [(c["t"], c["titulo"]) for c in r["validos"]] == [(0.0, "Corrida pro aeroporto 2:00 extra"), (80.0, "Posto"),
                                                            (120.0, "Fechamento")]
    it["capitulos_ajustes"]["ligado"] = False
    assert capitulos.montar(it)["validos"] == []


def test_descricao_nao_duplica_capitulos():
    v = [{"t": 0, "titulo": "A"}, {"t": 60, "titulo": "B"}, {"t": 125, "titulo": "C"}]
    d1 = capitulos.descricao_com_capitulos("Vlog do dia", v)
    assert d1 == "Vlog do dia\n\n0:00 A\n1:00 B\n2:05 C"
    assert capitulos.descricao_com_capitulos(d1, v[:2] + [{"t": 3700, "titulo": "D"}]).endswith("1:01:40 D")
    assert capitulos.descricao_com_capitulos(d1, []) == "Vlog do dia"


def test_estimativa_antes_de_gerar():
    it = _item(["A", "B", "C"], [60, 60, 60], reais=False, duracao=180, duracao_estimada=150)
    r = capitulos.montar(it)
    assert not r["real"] and [c["t"] for c in r["validos"]] == [0.0, 50.0, 100.0]


def test_barra_progresso_opcoes_e_filtro():
    assert not barra_progresso.vale({}, 80)                               # desligada por padrão
    ap = {"barra_progresso": {"mostrar": True}}
    assert not barra_progresso.vale(ap, 40) and barra_progresso.vale(ap, 65)
    assert barra_progresso.vale({"barra_progresso": {"mostrar": True, "so_longos": False}}, 40)
    assert not barra_progresso.vale(ap, 80, vertical=False)               # vídeo longo do YouTube: não
    o = barra_progresso.opcoes({"barra_progresso": {"mostrar": True, "cor": "vermelho", "posicao": "lado"}})
    assert o["cor"] == "#F5C518" and o["posicao"] == "baixo"
    f = ["[x]null[vleg]"]
    assert barra_progresso.aplicar(f, ap, 70, 1080, 1920, 30, "[vleg]")
    assert f[0] == "[x]null[bantes]" and f[-1].endswith("[vleg]") and "y=1904" in f[-1] and "1080x16" in f[1]
    f2 = ["[x]null[vleg]"]
    assert barra_progresso.aplicar(f2, {"barra_progresso": {"mostrar": True, "posicao": "topo"}}, 70, 720, 1280, 30, "[vleg]")
    assert "y=0" in f2[-1] and "720x10" in f2[1]


def test_previsao_os_dois_e_fila(monkeypatch):
    assert previsao.extra_os_dois(600, 12) == 149          # 2:59 de 12 min do render medido
    assert previsao.extra_os_dois(None, 12) == 179         # sem histórico: ~1 min por minuto pronto
    monkeypatch.setattr(previsao, "estimar_lote", lambda lote, etapa, g=False: {"segundos": 3600 if lote == "a" else 5400,
                                                                                  "aprendido": True})
    ini = datetime(2026, 12, 17, 1, 0)
    r = previsao.fila([{"lote": "a", "etapa": "analisar"}, {"lote": "b", "etapa": "renderizar"}], ini)
    assert r["termina"] == "03:30" and r["cabe"] and r["por_lote"][0]["termina"] == "02:00"
    r2 = previsao.fila([{"lote": "b", "etapa": "renderizar"}] * 5, ini)
    assert not r2["cabe"] and r2["limite"] == "07:00"
