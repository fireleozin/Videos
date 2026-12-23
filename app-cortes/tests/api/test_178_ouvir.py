"""1.7.8: ouvir no app o áudio baixado; só áudio da lista, e em pedaços (para avançar e voltar)."""
import pytest


@pytest.fixture
def baixados(app_isolado, tmp_path):
    from cortes_app import servidor
    for k, audio in (("a1", True), ("v1", False)):
        arq = tmp_path / f"{k}.mp3"
        arq.write_bytes(bytes(range(200)))
        servidor._dl_estado[k] = {"id": k, "url": "https://x", "pasta": "", "titulo": k, "estado": "pronto", "arquivo": str(arq), "criado": 1.0,
                                  "audio": audio}
    yield
    for k in ("a1", "v1"):
        servidor._dl_estado.pop(k, None)


def test_ouvir(cliente, baixados):
    r = cliente.get("/api/downloads/a1/audio", headers={"Range": "bytes=50-59"})
    assert r.status_code == 206 and r.content == bytes(range(50, 60)) and r.headers["content-type"] == "audio/mpeg"
    assert cliente.get("/api/downloads/v1/audio").status_code == 404
    assert cliente.get("/api/downloads/nada/audio").status_code == 404
