"""1.6.3: opção do canal "Hora e números em algarismo" pela API (/api/canais/{canal}/opcoes)."""
from cortes_app import pipeline


def test_opcao_hora_algarismo_pela_api(cliente):
    r = cliente.get("/api/canais/danilo/opcoes")
    assert r.status_code == 200
    # 1.7.2: ligado porque está GRAVADO no canal do Danilo (migração); o padrão de canal novo é desligado
    assert r.json()["opcoes"]["hora_algarismo"] is True and r.json()["padroes"]["hora_algarismo"] is False
    r = cliente.put("/api/canais/danilo/opcoes", json={"hora_algarismo": False})
    assert r.status_code == 200 and r.json()["opcoes"]["hora_algarismo"] is False
    assert pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})["hora_algarismo"] is False
    assert cliente.put("/api/canais/danilo/opcoes", json={"hora_algarismo": "sim"}).status_code == 400
    r = cliente.put("/api/canais/danilo/opcoes", json={"hora_algarismo": True})
    assert pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})["hora_algarismo"] is True
