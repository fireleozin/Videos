"""O relógio do Destaq Cut (cortes_app/destaq/tempo.py): casos compartilhados com a tela e uma segunda conta, ingênua,
quadro a quadro, que não usa nada do tempo.py."""
import ast
import json
import math
import sys
from pathlib import Path

import pytest

from cortes_app import pausas
from cortes_app.destaq import tempo as T

CASOS = json.loads((Path(__file__).parents[1] / "dados" / "destaq" / "tempo.json").read_text(encoding="utf-8"))
IDS = [c["nome"] for c in CASOS]


def quase(a, b):
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(quase(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(quase(x, y) for x, y in zip(a, b))
    return a == pytest.approx(b, abs=2e-6) if isinstance(a, float) or isinstance(b, float) else a == b


def test_casos_suficientes():
    assert len(CASOS) >= 25 and {c["fps"] for c in CASOS} == {30, 60}
    assert len(set(IDS)) == len(IDS)


@pytest.mark.parametrize("c", CASOS, ids=IDS)
def test_caso(c):
    t = T.montar_tempo(c["corte"], c["falas"], c["infos"], c["fps"])
    assert quase({k: t[k] for k in c["esperado"]}, c["esperado"])
    for p in c["pontos"]:
        m = T.para_montado(t, p["video"], p["s"], p.get("trecho"))
        assert quase(m, p["montado"])
        if m is not None:
            f = T.para_final(t, m)
            assert quase(f, p["final"])
            volta = T.para_origem(t, f)
            assert volta["video"] == p["video"] and volta["s"] == pytest.approx(p["s"], abs=1e-4)
    for p in c["volta"]:
        assert quase({"final": p["final"], **T.para_origem(t, p["final"])}, p)


def test_volta_passa_pelos_casos_dificeis():
    por_nome = {c["nome"]: c for c in CASOS}
    tres = por_nome["replay três vezes"]["volta"]
    assert sum(9 <= p["s"] <= 11 for p in tres) >= 3                                 # a cena repetida, em cada vez
    assert any(5 <= p["s"] <= 9.1 for p in por_nome["velocidade 16x não divide certo"]["volta"])
    assert any(p["s"] == pytest.approx(5.5) for p in por_nome["congelar que acrescenta tempo"]["volta"])
    assert all(c["volta"][-1]["final"] == pytest.approx(c["esperado"]["total_final"]) for c in CASOS if c["volta"])


@pytest.mark.parametrize("c", CASOS, ids=IDS)
def test_segunda_conta_quadro_a_quadro(c):
    """Monta o vídeo como uma LISTA de quadros [(trecho, instante de origem)] e compara o total e cada quadro."""
    fps, corte = c["fps"], c["corte"]
    regra = corte.get("pausas_regra") or {}
    lista = []
    for t in corte["trechos"]:
        a, b = max(0.0, t["inicio"]), min(t["fim"], c["infos"][t["video"]]["dur"])
        fica = [True] * round((b - a) * fps)
        cortes = [r.get("emenda") or [r["inicio"], r["fim"]] for r in corte.get("riscos") or []
                  if r["ligado"] and r["video"] == t["video"]]
        exc = [e for e in regra.get("excecoes") or [] if e["video"] == t["video"]]
        info = c["infos"][t["video"]]
        for x, y in T.achar_pausas(c["falas"].get(t["video"]) or [], info.get("ouvido", info["dur"]), 0.7):
            jeito = next((e["jeito"] for e in exc if abs(e["inicio"] - x) < 0.01), regra.get("jeito"))
            if jeito == "cortar":
                cortes.append([x, y])
        for x, y in cortes:
            if y > a and x < b:
                for q in range(round(max(x - a, 0) * fps), round(min(y - a, b - a) * fps)):
                    fica[q] = False
        q = 0
        while q < len(fica):                                  # lasca de menos de 0,06 s entre dois cortes
            fim = q
            while fim < len(fica) and fica[fim]:
                fim += 1
            if 0 < fim - q < math.ceil(0.06 * fps - 1e-9):
                fica[q:fim] = [False] * (fim - q)
            q = fim + 1
        lista += [(t["id"], round(a + k / fps, 6)) for k, f in enumerate(fica) if f]
    tempo = T.montar_tempo(corte, c["falas"], c["infos"], fps)
    parado = sum(round(p["parado"] * fps) for p in tempo["montagem"] if p.get("parado"))
    assert round(tempo["total_montado"] * fps) == len(lista) + parado
    meus = [(p["trecho"], round(p["ini"] + k / fps, 6)) for p in tempo["montagem"] if not p.get("parado")
            for k in range(round((p["fim"] - p["ini"]) * fps))]
    assert len(meus) == len(lista) and all(x[0] == y[0] and abs(x[1] - y[1]) < 1e-5 for x, y in zip(meus, lista))


@pytest.mark.parametrize("c", CASOS, ids=IDS)
def test_linha_sem_buraco_e_na_grade(c):
    t, fps = T.montar_tempo(c["corte"], c["falas"], c["infos"], c["fps"]), c["fps"]
    em = 0.0
    for p in t["montagem"]:
        assert p["em"] == pytest.approx(em, abs=1e-5)
        em += p.get("parado") or p["fim"] - p["ini"]
        assert em * fps == pytest.approx(round(em * fps), abs=1e-3)
    assert t["total_montado"] == pytest.approx(em, abs=1e-5)
    ate = f = 0.0
    fins = [p["em"] for p in t["passadas"][1:]] + [t["total_final"]]
    for p, fim in zip(t["passadas"], fins):
        assert p["em"] == pytest.approx(f, abs=1e-5) and p["ate"] > p["de"]
        n = round((p["ate"] - p["de"]) * fps)
        assert round((fim - p["em"]) * fps) == max(1, round(n / p["vel"]))
        if p["de"] >= ate - 1e-6:                      # passada comum: começa onde a anterior parou
            assert p["de"] == pytest.approx(ate, abs=1e-5)
            ate = p["ate"]
        else:                                          # replay: volta e termina onde estava
            assert p["ate"] == pytest.approx(ate, abs=1e-5)
        f = fim
    assert ate == pytest.approx(t["total_montado"], abs=1e-5)


def test_exemplo_do_contrato():
    corte = {"trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 5.5}], "riscos": [{"video": "V1", "inicio": 3.0, "fim": 3.8}],
             "edicoes": [{"tipo": "velocidade", "video": "V1", "inicio": 4.0, "fim": 5.5, "velocidade": 3}]}
    t = T.montar_tempo(corte, {}, {"V1": {"dur": 508.2}})
    assert t["passadas"] == [{"de": 0.0, "ate": 3.2, "vel": 1.0, "em": 0.0}, {"de": 3.2, "ate": 4.7, "vel": 3.0, "em": 3.2}]
    assert (t["total_montado"], t["total_final"]) == (4.7, 3.7)
    # o próprio projeto (itens/pausas) dá a mesma conta que o item compilado (edicoes/pausas_regra)
    projeto = {"trechos": corte["trechos"], "riscos": corte["riscos"], "itens": corte["edicoes"], "pausas": {"jeito": "manter"}}
    assert T.montar_tempo(projeto, {}, {"V1": {"dur": 508.2}}) == t


def test_lixo_nao_derruba():
    corte = {"trechos": [{"video": "V1", "inicio": 0, "fim": 5}, None, {"video": "V9", "inicio": 0, "fim": 1}, {"video": "V1"}],
             "riscos": [None, {"video": "V1"}, {"video": "V1", "inicio": 4, "fim": 3}], "itens": [None, {"tipo": "velocidade"}],
             "pausas": {"jeito": "x", "velocidade": "muito", "excecoes": [None, {"jeito": "cortar"}]}}
    assert T.montar_tempo(corte, {"V1": None}, {"V1": {"dur": 9}})["total_final"] == 5.0


def test_palavras_na_emenda():
    ints, riscos = [(0.0, 2.95), (3.85, 6.0)], [(3.0, 3.8)]
    assert T.palavra_no_trecho([3.0, 3.8, "caraca", 1], ints, riscos) is None
    ini, fim = T.palavra_no_trecho([3.8, 4.3, "mano", 1], ints, riscos)      # perdeu a pontinha: continua na legenda
    assert (ini, fim) == (pytest.approx(2.95), pytest.approx(3.4))
    # partida pela agulha: aparece em um lado só
    w = [2.4, 2.9, "reais", 1]
    lados = [T.palavra_no_trecho(w, [(0.0, 2.6)], []), T.palavra_no_trecho(w, [(2.6, 6.0)], [])]
    assert lados[0] is None and lados[1] == (0.0, pytest.approx(0.3))


def test_fim_real_igual_ao_do_motor():
    for w in ([1.0, 1.3, "oi"], [1.0, 9.0, "hoje"], [0.0, 3.0, "extraordinariamente"]):
        assert T.fim_real(w) == pausas._fim_real(w)


def test_fatiar_nao_perde_quadro():
    rel = [(0, 90), (114, 300), (310, 312)]
    for limites in ([0, 89, 200, 320], [0, 1, 113, 115, 311, 320], [0, 100, 320], [0, 320]):
        fatias = T.fatiar(rel, limites, 30)
        assert sum(y - x for _, _, f in fatias for x, y in f) == 278
        assert all(y - x >= 2 for _, _, f in fatias for x, y in f)


def test_tempo_e_python_puro():
    arvore = ast.parse(Path(T.__file__).read_text(encoding="utf-8"))
    for no in ast.walk(arvore):
        nomes = [a.name for a in no.names] if isinstance(no, ast.Import) else [no.module] if isinstance(no, ast.ImportFrom) else []
        assert all(n.split(".")[0] in sys.stdlib_module_names for n in nomes)


def test_o_que_ainda_nao_foi_ouvido_nao_e_silencio():
    por_nome = {c["nome"]: c for c in CASOS}
    for nome in ("ainda ouvindo, pausas cortadas", "ainda ouvindo, pausas aceleradas"):
        fim = por_nome[nome]["pontos"][-2:]                            # 14 e 20 s: depois do que foi ouvido, tudo fica, a 1x
        assert None not in [p["final"] for p in fim] and fim[1]["final"] - fim[0]["final"] == pytest.approx(6, abs=0.04)
    c = por_nome["ainda ouvindo, pausas cortadas"]
    sem = {"V1": {k: v for k, v in c["infos"]["V1"].items() if k != "ouvido"}}
    assert T.montar_tempo(c["corte"], c["falas"], sem, 30)["total_final"] < c["esperado"]["total_final"] - 6
    assert T.montar_tempo(c["corte"], c["falas"], {"V1": {**sem["V1"], "ouvido": 99}}, 30) == T.montar_tempo(c["corte"], c["falas"], sem, 30)
