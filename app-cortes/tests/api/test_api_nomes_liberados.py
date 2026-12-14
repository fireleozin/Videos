"""Nomes liberados por canal ("Liberar sempre este nome neste canal")."""
import pytest

from cortes_app import config

pytestmark = pytest.mark.api


def test_liberar_listar_e_tirar_nome(cliente):
    canal = config.carregar()["canais"][0]["id"]
    assert cliente.get(f"/api/canais/{canal}/nomes_liberados").json() == {"nomes": []}
    r = cliente.post(f"/api/canais/{canal}/nomes_liberados", json={"nome": "  Renan  "})
    assert r.status_code == 200 and r.json()["nomes"] == ["Renan"]
    cliente.post(f"/api/canais/{canal}/nomes_liberados", json={"nome": "renan"})          # sem duplicar
    assert cliente.get(f"/api/canais/{canal}/nomes_liberados").json()["nomes"] == ["Renan"]
    assert next(c for c in config.carregar()["canais"] if c["id"] == canal)["nomes_liberados"] == ["Renan"]
    assert cliente.delete(f"/api/canais/{canal}/nomes_liberados", params={"nome": "RENAN"}).json()["nomes"] == []


@pytest.mark.parametrize("corpo", [{"nome": ""}, {"nome": "Rua X, 123"}, {"nome": "<script>"}, {}, {"nome": 5}])
def test_nome_invalido_da_400(cliente, corpo):
    canal = config.carregar()["canais"][0]["id"]
    assert cliente.post(f"/api/canais/{canal}/nomes_liberados", json=corpo).status_code == 400


def test_canal_inexistente_da_404(cliente):
    assert cliente.post("/api/canais/nao_existe/nomes_liberados", json={"nome": "Ana"}).status_code == 404
