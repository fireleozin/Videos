"""V2 (1.6.1): rotas do Visual C++ da Microsoft na tela Voz (só instala com a confirmação; fora do Windows, nada)."""
from cortes_app import vcredist


def test_estado_e_confirmacao(cliente, monkeypatch):
    monkeypatch.setattr(vcredist, "_windows", lambda: False)
    r = cliente.get("/api/voz/vcredist")
    assert r.status_code == 200
    e = r.json()
    assert e["falta"] is False and e["windows"] is False and e["tamanho_mb"] == 25 and "C:" in e["explicacao"]
    assert "vcredist" in cliente.get("/api/voz").json()
    assert cliente.post("/api/voz/vcredist/instalar", json={}).status_code == 400          # sem confirmar
    assert cliente.post("/api/voz/vcredist/instalar", json={"confirmo": "sim"}).status_code == 400
    r = cliente.post("/api/voz/vcredist/instalar", json={"confirmo": True})
    assert r.status_code == 200 and r.json()["rodando"] is False


def test_instalar_motor_sem_o_componente_responde_428(cliente, monkeypatch):
    monkeypatch.setattr(vcredist, "_windows", lambda: True)
    monkeypatch.setattr(vcredist, "_dlls_faltando", lambda: ["msvcp140.dll"])
    monkeypatch.setattr(vcredist, "_registro", lambda: None)
    r = cliente.post("/api/voz/motor/chatterbox/instalar")
    assert r.status_code == 428 and "Visual C++" in r.text
    r = cliente.post("/api/voz/voicestudio/app/instalar", json={"gpu": False})
    assert r.status_code == 428
    assert cliente.get("/api/voz/vcredist").json()["faltando"] == ["msvcp140.dll"]
