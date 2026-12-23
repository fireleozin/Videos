"""1.8.1: cartões em vídeo comprido e o Claude que responde sem nenhum corte."""
import pytest

from cortes_app import efeitos, selecionar


def _valores(tempos):
    return [p for t in tempos for p in ((t, t + 0.4, "300"), (t + 0.5, t + 0.9, "reais"))]


def test_varios_valores_nao_somem_um_atras_do_outro():
    c = efeitos.cartoes_da_fala(_valores(range(5, 300, 10)), {}, False)
    ts = [x["t"] for x in c]
    assert 18 <= len(ts) <= 21 and ts[0] == 5                                   # antes: 1 só, o último do vídeo
    assert all(sum(a <= t < a + 30 for t in ts) <= 2 for a in ts)
    assert [x["t"] for x in efeitos.cartoes_da_fala(_valores([20, 32]), {}, False)] == [20, 32]
    assert [x["t"] for x in efeitos.cartoes_da_fala(_valores([20, 22]), {}, False)] == [22]      # na mesma frase, o desfecho
    assert efeitos.cartoes_da_fala(_valores([5]), {"popup_dinheiro": False}, False) == []


VIDEOS = [{"id": "V1", "nome": "a.mp4", "transcricao": {"duracao": 98.0, "palavras": [[1.0, 1.4, "oi", 0.9]], "segmentos": []}}]
BOM = {"cortes": [{"titulo_gancho": "x", "trechos": [{"video": "V1", "inicio": 1, "fim": 60}]}]}


@pytest.mark.parametrize("respostas, vezes, certo", [([BOM], 1, True), ([{"cortes": []}, BOM], 2, True), ([{"cortes": []}] * 2, 2, False),
                                                     ([{"cortes": [{"trechos": [{"video": "a.mp4", "inicio": 1, "fim": 9}]}]}, BOM], 2, True)])
def test_sem_corte_pede_uma_vez_mais(monkeypatch, respostas, vezes, certo):
    pedidos, fila = [], list(respostas)
    monkeypatch.setattr(selecionar, "chamar_claude", lambda cfg, sis, pedido, schema, **k: pedidos.append(pedido) or fila.pop(0))
    monkeypatch.setattr(selecionar, "_transcricoes", lambda *a: "T")
    monkeypatch.setattr(selecionar, "conferir_fala_chave", lambda *a: None)
    if certo:
        assert len(selecionar.escolher(VIDEOS, {}, "")) == 1
    else:
        with pytest.raises(selecionar.SemCorte):
            selecionar.escolher(VIDEOS, {}, "")
    assert len(pedidos) == vezes and ("pelo menos 1" in pedidos[-1]) == (vezes == 2)
