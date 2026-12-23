"""1.8.2 (prints da dona): "Duração de cada corte" não chegava ao motor, e um vídeo de 4 min e meio dava 1 ou 2 cortes."""
import copy

import pytest

from cortes_app import canais, config, heuristica, pipeline, selecionar

TEMAS = ["a obra da ponte caiu ontem e ninguém avisou o prefeito da cidade", "comprei um tênis caro e ele rasgou no primeiro dia de chuva",
         "meu cachorro comeu o bolo inteiro da festa da minha irmã", "ganhei trezentos reais numa aposta com o vizinho do terceiro andar",
         "o mecânico cobrou o dobro e ainda esqueceu a chave dentro do motor", "a moça do mercado achou minha carteira e devolveu tudo"]


def _video(minutos=4.5):
    palavras, segs, t, k = [], [], 1.0, 0
    while t < minutos * 60 - 8:
        frase = (TEMAS[int(t // 45) % len(TEMAS)] + f" de verdade {k}!").split()
        ini = t
        for w in frase:
            palavras.append([round(t, 2), round(t + 0.32, 2), w, 0.95])
            t += 0.36
        segs.append({"ini": round(ini, 2), "fim": round(t, 2), "texto": " ".join(frase)})
        t += 0.5
        k += 1
    return [{"id": "V1", "nome": "a.mp4", "caminho": "/nao/existe.mp4", "duracao": minutos * 60, "_neutro": True, "vertical": False,
             "transcricao": {"duracao": minutos * 60, "palavras": palavras, "segmentos": segs}}]


def _cfg(**k):
    return {**copy.deepcopy(config.PADRAO), "cortes_por_lote": 5, "cortes_reserva": 2, "cortes_longos": 0, **k}


def test_video_de_4_minutos_e_meio_da_opcoes():
    cortes = heuristica.escolher(_video(), _cfg())
    assert len(cortes) >= 4
    faixas = sorted((c["trechos"][0]["inicio"], c["trechos"][-1]["fim"]) for c in cortes)
    assert all(b[0] >= a[1] for a, b in zip(faixas, faixas[1:])), "nenhum repete pedaço do outro"


def test_lote_com_varios_videos_continua_um_por_arquivo():
    videos = []
    for n in range(7):
        v = copy.deepcopy(_video(2.0)[0])
        v["id"] = f"V{n + 1}"
        for w in v["transcricao"]["palavras"]:
            w[2] = f"{w[2]}{'abcdefg'[n]}" if len(w[2]) > 3 else w[2]
        videos.append(v)
    cortes = heuristica.escolher(videos, _cfg())
    assert max(sum(c["trechos"][0]["video"] == v["id"] for c in cortes) for v in videos) == 1


@pytest.mark.parametrize("alvo", [30, 45, 90])
def test_duracao_pedida_manda(alvo):
    cortes = heuristica.escolher(_video(), _cfg(duracao_alvo=float(alvo)))
    assert cortes and abs(cortes[0]["_liquida"] - alvo) <= 0.2 * alvo, [c["_liquida"] for c in cortes]


def test_procura_so_no_que_o_claude_deixou():
    ocupado = [{"trechos": [{"video": "V1", "inicio": 100.0, "fim": 200.0}]}]
    cortes = heuristica.escolher(_video(), _cfg(), ocupados=ocupado)
    assert cortes and all(t["fim"] <= 100 or t["inicio"] >= 200 for c in cortes for t in c["trechos"])


@pytest.mark.parametrize("pedida, alvo, longos", [(90, 90.0, 2), (30, 30.0, 0), (None, None, 2), ("x", None, 2), (5000, None, 2)])
def test_a_opcao_do_estudio_chega_ao_motor(app_isolado, pedida, alvo, longos, monkeypatch):
    monkeypatch.setattr(canais, "aplicar", lambda cfg, c: cfg.update(cortes_longos=2, cortes_por_lote=5))
    cfg = pipeline.cfg_do_lote({"opcoes": {"duracao_alvo_s": pedida}})
    assert cfg.get("duracao_alvo") == alvo and cfg["cortes_longos"] == longos


def test_pedido_ao_claude(monkeypatch):
    pedidos = []
    monkeypatch.setattr(selecionar, "chamar_claude", lambda cfg, sis, pedido, schema, **k: pedidos.append(pedido) or {
        "cortes": [{"trechos": [{"video": "V1", "inicio": 1, "fim": 60}]}]})
    monkeypatch.setattr(selecionar, "conferir_fala_chave", lambda *a: None)
    selecionar.escolher(_video(), _cfg(duracao_alvo=90.0), "")
    assert "cerca de 90 s" in pedidos[0] and "entre 76 e 108 s" in pedidos[0] and "por volta de 2 " in pedidos[0]
    selecionar.escolher(_video(), _cfg(), "")
    assert "DURAÇÃO PEDIDA" not in pedidos[1] and "por volta de 3 " in pedidos[1] and "vídeo INTEIRO" in pedidos[1]
    selecionar.escolher(_video(40.0), _cfg(), "")
    assert "vídeo INTEIRO" not in pedidos[2]
