"""1.6.1 (D1): versão curta (até 2min59) — o que sai primeiro, o que nunca sai, devolver/tirar e o corte da linha do
tempo da narração (imagem e narração juntas)."""
import pytest

from cortes_app import versao_curta as vc


def _ped():
    """~4 min de frases: abertura, enrolação com bordões, valores, silêncio e despedida."""
    textos = [
        "olha nós aí acordando cedo pra rodar",                       # abertura (0-10 s): nunca sai
        "pentear a barba perfuminho é um charme né",
        "toma toma de novo toma mais uma vez e toma bora que bora",
        "infelizmente é isso mesmo rapaziada é isso mesmo",
        "saímos da Mercedes e já aceitamos a corrida",
        "consegui vender dois brincos mais 70 reais na conta",        # valor: fica
        "tome-lhe tome-lhe de novo vamo que vamo",
        "",                                                          # silêncio longo
        "e o tempo tava ficando curto será que ia chover",
        "vamo na sequência tome mais um vídeo tome-lhe",
        "rodamos 86 km em 5 horas e fizemos 270 reais",               # resultado: fica
        "e agora é isso bora que bora vamo fazer o inglês hello teacher",   # depois do resultado
        "bora dormir que amanhã tem mais",                           # despedida: fica
    ]
    out, t = [], 0.0
    for k, tx in enumerate(textos):
        d = 10.0 if k == 0 else 19.0
        out.append({"id": f"F{k}", "ini": t, "fim": t + d, "texto": tx, **({"silencio": True} if not tx else {})})
        t += d
    return out, t


def test_escolhe_os_fracos_e_protege_abertura_valores_e_fechamento():
    ped, total = _ped()
    assert total > 179
    fora = vc.escolher(ped, total)
    ids = {f["id"] for f in fora}
    curto = total - sum(f["fim"] - f["ini"] for f in fora)
    assert vc.ALVO_MIN - 20 <= curto <= vc.LIMITE                   # cabe (sem passar muito do alvo)
    assert not ids & {"F0", "F5", "F10", "F12"}                     # abertura, valores, resultado e despedida
    assert "F7" in ids                                               # o silêncio longo sai primeiro
    assert len(ids & {"F2", "F3", "F6", "F9"}) >= 2                  # depois os bordões repetidos
    assert all(f["motivo"] for f in fora)
    assert vc.escolher(ped, total) == fora                           # sempre a mesma escolha


def test_ja_cabe_nao_tira_nada():
    ped = [{"id": "F0", "ini": 0, "fim": 60, "texto": "oi"}, {"id": "F1", "ini": 60, "fim": 170, "texto": "toma toma"}]
    assert vc.escolher(ped, 170.0) == []


def test_devolver_avisa_e_sugere_outro():
    ped, total = _ped()
    est = vc.montar_estado(ped, total)
    assert est["total_curto"] <= vc.LIMITE and est["aviso"] is None
    maior = max(est["removidos"], key=lambda r: r["fim"] - r["ini"])
    est2 = vc.mudar(est, devolver=maior["id"])
    assert est2["total_curto"] == pytest.approx(est["total_curto"] + maior["fim"] - maior["ini"])
    if est2["total_curto"] > vc.LIMITE:
        assert est2["aviso"] and "2:59" in est2["aviso"] and est2.get("sugestao")
    est3 = vc.mudar(est2, tirar=maior["id"])                          # tirar de novo
    assert est3["total_curto"] == pytest.approx(est["total_curto"]) and not est3["aviso"]
    with pytest.raises(ValueError):
        vc.mudar(est, tirar="F0")                                     # a abertura não sai
    # recalcular mantém o que a pessoa devolveu
    est4 = vc.montar_estado(ped, total, est2)
    assert next(r for r in est4["removidos"] if r["id"] == maior["id"])["devolvido"]


def test_recortar_plano_tira_imagem_e_narracao_juntas():
    p = {"segmentos": [{"v_ini": 0.0, "v_fim": 100.0, "fator": 1.0, "o_ini": 0.0, "o_fim": 100.0, "fala": False},
                       {"v_ini": 100.0, "v_fim": 150.0, "fator": 1.25, "o_ini": 100.0, "o_fim": 162.5, "fala": False}],
         "pecas": [{"n_ini": 0.5, "n_fim": 160.0, "o_ini": 0.5}], "duracao": 162.5, "fala_camera": []}
    novo = vc.recortar_plano(p, [(20.0, 30.0), (110.0, 120.0)])
    assert novo["duracao"] == pytest.approx(142.5)
    segs = novo["segmentos"]
    for a, b in zip(segs, segs[1:]):
        assert a["o_fim"] == pytest.approx(b["o_ini"], abs=0.01)     # sem buraco
    # a imagem de v=35 (o=35 no longo) cai em o=25 no curto, e a narração de n=35 também (sincronia)
    s = next(s for s in segs if s["v_ini"] <= 35 < s["v_fim"])
    o_img = s["o_ini"] + (35 - s["v_ini"]) * s["fator"]
    pc = next(pc for pc in novo["pecas"] if pc["n_ini"] <= 35 < pc["n_fim"])
    assert o_img == pytest.approx(pc["o_ini"] + 35 - pc["n_ini"]) == pytest.approx(25.0)
    assert not any(pc["n_ini"] < 29.9 and pc["n_fim"] > 20.1 for pc in novo["pecas"])   # narração cortada junto
    assert p["duracao"] == 162.5                                    # o plano longo não muda


def test_spans_juntam_e_devolvido_fica():
    est = {"removidos": [{"id": "a", "ini": 10, "fim": 20}, {"id": "b", "ini": 20, "fim": 25},
                         {"id": "c", "ini": 40, "fim": 50, "devolvido": True}]}
    assert vc.spans_ativos(est) == [(10.0, 25.0)]


def test_edicao_tira_cenas_inteiras():
    item = {"trechos": [{"video": "V1", "inicio": i * 30.0, "fim": i * 30.0 + 30.0, **({"sem_fala": True} if i == 3 else {})}
                        for i in range(9)], "duracao_estimada": 270.0}
    falas = ["olha nós aí bom dia", "toma toma de novo vamo que vamo", "faturei 300 reais hoje",
             "", "rapaziada é isso mesmo", "fui no posto", "tome-lhe tome-lhe", "deu 86 km", "amanhã tem mais"]
    trs = {"V1": {"palavras": [[i * 30.0 + 1 + k * 0.4, i * 30.0 + 1.3 + k * 0.4, w, 0.9]
                               for i, f in enumerate(falas) for k, w in enumerate(f.split())]}}
    ped, total = vc.pedacos_da_edicao(item, trs)
    assert total == 270.0 and len(ped) == 9
    est = vc.montar_estado(ped, total)
    curto = vc.item_curto(item, est)
    assert len(curto["trechos"]) < 9 and est["total_curto"] <= vc.LIMITE
    falas_curto = {falas[int(r["id"][1:])] for r in est["removidos"]}
    assert "faturei 300 reais hoje" not in falas_curto and "amanhã tem mais" not in falas_curto


def test_destino_sugerido():
    assert vc.destino_sugerido("montado", 240) == "curto"
    assert vc.destino_sugerido("montado", 900) == "youtube"
    assert vc.destino_sugerido("conversa", 120) == "youtube"
