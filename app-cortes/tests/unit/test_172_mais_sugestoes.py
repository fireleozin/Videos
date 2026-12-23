"""1.7.2 (G8) — "Mais sugestões por lote", opção do canal: desligada por padrão (o canal do Danilo continua 5 + 2),
ligada vai até 20 sugestões no total. Com o Claude, ele mesmo escreve as extras (e o custo estimado sobe); sem IA, o
próprio app completa. As extras ficam fora da fila e sem prévia ("Outras ideias", recolhidas na revisão)."""
import copy
import random

import pytest

from cortes_app import canais, config, heuristica, pipeline, selecionar


def test_padrao_desligado_e_danilo_continua_5_mais_2(app_isolado):
    cfg = config.carregar()
    lt = canais.lote(cfg, "danilo")
    assert lt["mais_sugestoes"] is False and lt["cortes"] == 5 and lt["reserva"] == 2
    aplicado = canais.aplicar(dict(cfg), "danilo")
    assert aplicado["cortes_por_lote"] == 5 and aplicado["cortes_reserva"] == 2
    assert aplicado["sugestoes_total"] == 15 and aplicado["sugestoes_extras_ia"] == 0      # como sempre foi


@pytest.mark.parametrize("lt,esperado", [
    ({"cortes": 5, "reserva": 2, "mais_sugestoes": True, "sugestoes_total": 20}, (20, 13)),
    ({"cortes": 5, "reserva": 2, "mais_sugestoes": True, "sugestoes_total": 12}, (12, 5)),
    ({"cortes": 5, "reserva": 2, "mais_sugestoes": True, "sugestoes_total": 99}, (20, 13)),
    ({"cortes": 18, "reserva": 4, "mais_sugestoes": True, "sugestoes_total": 20}, (22, 0)),
    ({"cortes": 8, "reserva": 2, "mais_sugestoes": False, "sugestoes_total": 20}, (15, 0)),
])
def test_conta_das_sugestoes(lt, esperado):
    assert canais.sugestoes(lt) == esperado


def test_api_do_canal_valida_e_guarda(cliente):
    r = cliente.put("/api/canais/danilo", json={"lote": {"mais_sugestoes": True, "sugestoes_total": 50}})
    assert r.status_code == 200, r.text
    lt = canais.lote(config.carregar(), "danilo")
    assert lt["mais_sugestoes"] is True and lt["sugestoes_total"] == 20 and lt["cortes"] == 5
    cliente.put("/api/canais/danilo", json={"lote": {"mais_sugestoes": False}})
    assert canais.lote(config.carregar(), "danilo")["mais_sugestoes"] is False


def test_custo_estimado_sobe_com_mais_sugestoes(cliente):
    sem = cliente.get("/api/custo_ia?minutos=36&canal=danilo").json()
    assert sem["n_cortes"] == 7 and sem["extras_ia"] == 0
    com = cliente.get("/api/custo_ia?minutos=36&canal=danilo&mais_sugestoes=1").json()
    assert com["n_cortes"] == 20 and com["extras_ia"] == 13
    for a, b in zip(sem["modelos"], com["modelos"]):
        assert b["usd"] > a["usd"] and b["tokens_saida"] > a["tokens_saida"]
    # o que está salvo no canal vale quando a tela não simula nada
    cliente.put("/api/canais/danilo", json={"lote": {"mais_sugestoes": True, "sugestoes_total": 12}})
    assert cliente.get("/api/custo_ia?minutos=36&canal=danilo").json()["extras_ia"] == 5
    assert cliente.get("/api/custo_ia?minutos=36&canal=danilo&cortes=8").json()["extras_ia"] == 2
    assert cliente.get("/api/custo_ia?minutos=36&canal=nao_existe").status_code == 400


def test_pedido_ao_claude_inclui_as_extras(app_isolado, monkeypatch):
    pedidos = []

    def falso(cfg, sistema, pedido, schema, max_tokens=16000):
        pedidos.append((pedido, max_tokens))
        return {"cortes": []}
    monkeypatch.setattr(selecionar, "chamar_claude", falso)
    vids = [{"id": "V1", "nome": "a.mp4", "vertical": False,
             "transcricao": {"palavras": [[0, 0.4, "oi.", 0.9]], "segmentos": [], "duracao": 5}}]
    base = dict(config.carregar(), cortes_por_lote=5, cortes_reserva=2, cortes_longos=0)
    for extras in (0, 13):
        with pytest.raises(RuntimeError):            # resposta falsa sem cortes: só o pedido importa
            selecionar.escolher(copy.deepcopy(vids), dict(base, sugestoes_extras_ia=extras), "")
    (p0, t0), _, (p13, t13), _ = pedidos                 # 1.8.1: sem corte nenhum, pede uma vez mais
    assert "Escolha até 7 cortes" in p0 and "extras" not in p0.split("\n")[0] and t0 == 16000
    assert "Escolha até 20 cortes" in p13 and "mais 13 sugestões extras" in p13 and t13 > t0


def _corte(i, forca, reserva=False, aprovado=True):
    return {"id": f"C{i}", "forca": forca, "reserva": reserva, "aprovado": aprovado and not reserva, "horario": "",
            "trechos": [{"video": "V1", "inicio": i * 10.0, "fim": i * 10.0 + 8}], "titulo_gancho": f"Corte {i}"}


def test_extras_do_claude_viram_outras_ideias_sem_previa():
    cortes = [_corte(i, 90 - i) for i in range(1, 6)] + [_corte(i, 60 + i, reserva=True) for i in range(6, 12)]
    cfg = {"sugestoes_extras_ia": 4, "cortes_reserva": 2}
    extras = pipeline._extras_do_claude(cortes, cfg)
    assert len(cortes) == 7 and sum(1 for c in cortes if c["reserva"]) == 2
    # as 2 reservas que ficam são as mais fortes; as outras viram sugestões S1.., em ordem de força
    assert sorted(c["forca"] for c in cortes if c["reserva"]) == [70, 71]
    assert [c["id"] for c in extras] == ["S1", "S2", "S3", "S4"] and [c["forca"] for c in extras] == [69, 68, 67, 66]
    assert all(c["sugestao"] and not c["aprovado"] and not c["reserva"] and c["horario"] == "" for c in extras)
    # desligado: nada muda
    cortes2 = [_corte(i, 50, reserva=i > 5) for i in range(1, 10)]
    assert pipeline._extras_do_claude(cortes2, {"sugestoes_extras_ia": 0, "cortes_reserva": 2}) == []
    assert len(cortes2) == 9


def _material(n=8):
    rnd = random.Random(7)
    suj = ["o passageiro", "a moça", "meu amigo", "o motorista", "a senhora", "o cara", "minha mãe", "o vizinho",
           "a cliente", "o chefe"]
    ver = ["falou", "gritou", "contou", "pediu", "reclamou", "lembrou", "jurou", "perguntou", "riu", "chorou"]
    obj = ["da corrida", "do trânsito", "da gasolina", "do jogo", "da festa", "do aeroporto", "da chuva", "do dinheiro",
           "da viagem", "do pneu"]
    fim = ["e eu não acreditei!", "kkkk que história.", "e foi demais mesmo.", "caraca mano.", "no fim deu tudo certo.",
           "e ficou bravo."]
    out = []
    for v in range(n):
        pal, segs, t = [], [], 0.0
        for k in range(70):
            f = (f"{rnd.choice(suj)} {rnd.choice(ver)} {rnd.choice(obj)} lá em "
                 f"{''.join(rnd.choice('bcdfglmnprstv') + rnd.choice('aeiou') for _ in range(3))} {rnd.choice(fim)}")
            ini = t
            for w in f.split():
                pal.append([round(t, 2), round(t + 0.35, 2), w, 0.95])
                t += 0.42
            segs.append({"ini": round(ini, 2), "fim": round(t - 0.07, 2), "texto": f})
            t += 0.9
            if k % 6 == 5:
                t += 3
        tr = {"palavras": pal, "segmentos": segs, "duracao": round(t + 1, 2)}
        out.append({"id": f"V{v + 1}", "nome": f"GH01000{v}.MP4", "caminho": f"V{v}.mp4", "duracao": tr["duracao"],
                    "vertical": False, "transcricao": tr, "reacoes": [], "rostos": []})
    return out


def test_sem_ia_completa_ate_o_total_do_canal(app_isolado):
    cfg = dict(config.carregar(), cortes_por_lote=5, cortes_reserva=2, cortes_longos=0, sugestoes_total=20)
    sug: list = []
    cortes = heuristica.escolher(_material(), cfg, sug)
    assert 15 < len(cortes) + len(sug) <= 20          # passa das 15 de antes, nunca das 20
