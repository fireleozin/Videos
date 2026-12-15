"""Rotas /api/voz: a chave da ElevenLabs nunca volta para a tela, o perfil exige consentimento, login OAuth falso."""
import json
import urllib.parse

import pytest

from cortes_app import voz_elevenlabs as el

CHAVE = "sk_" + "0f1e2d3c4b" * 4 + "beef1234"


@pytest.fixture
def http_falso(monkeypatch):
    pedidos = []

    def falso(metodo, url, headers=None, corpo=None, timeout=60):
        pedidos.append((metodo, url))
        if "/v1/user/subscription" in url:
            if (headers or {}).get("xi-api-key") != CHAVE:
                return 401, {}, b'{"detail": {"status": "invalid_api_key", "message": "Invalid API key"}}'
            return 200, {}, json.dumps({"tier": "creator", "character_count": 10, "character_limit": 100000,
                                        "can_use_instant_voice_cloning": True}).encode()
        if "/v1/oauth/token" in url:
            return 200, {}, b'{"access_token": "TOKEN-DE-TESTE-ABCDEF", "refresh_token": "R-TESTE-123456", "expires_in": 3600}'
        if "/v1/mcp" in url:
            msg = json.loads(corpo)
            if msg["method"] == "tools/list":
                return 200, {"content-type": "application/json"}, json.dumps(
                    {"jsonrpc": "2.0", "id": msg["id"], "result": {"tools": [{"name": "creative_generate_speech"}]}}).encode()
            return 200, {"content-type": "application/json", "mcp-session-id": "s"}, json.dumps(
                {"jsonrpc": "2.0", "id": msg.get("id"), "result": {}}).encode()
        return 404, {}, b"{}"
    monkeypatch.setattr(el, "_http", falso)
    monkeypatch.setattr(el, "CLIENT_ID_URL", "https://exemplo.invalido/cliente.json")
    el._pkce.clear()
    el._mcp_sessao.clear()
    return pedidos


def test_tela_voz_carrega(cliente):
    r = cliente.get("/api/voz")
    assert r.status_code == 200
    d = r.json()
    assert d["consentimento"].startswith("Esta voz é minha")
    assert "gerado/alterado por IA" in d["aviso_descricao"]
    motores = {m["id"]: m for m in d["motor"]["motores"]}
    assert set(motores) == {"chatterbox", "voxcpm2"}            # os dois que a dona escolheu; Qwen3 fora
    for m in motores.values():
        assert ("MIT" in m["licenca"] or "Apache" in m["licenca"]) and m["monetizado"] is True
        assert m["descricao"] and m["velocidade"] and m["tamanho_gb"] > m["baixar_gb"] > 0
        # sem áudio no repositório: o exemplo só existe depois de instalar (gerado no PC, com a voz do modelo)
        assert m["exemplo_url"] is None and m["exemplo_estado"] is None
        assert cliente.get(f"/api/voz/exemplo/{m['id']}").status_code == 404
        r = cliente.post(f"/api/voz/exemplo/{m['id']}")
        assert r.status_code == 409 and "depois de instalar" in r.json()["detail"]
    assert motores["voxcpm2"]["ram_gb"] == 8 and motores["chatterbox"]["ram_gb"] is None
    assert cliente.get("/api/voz/exemplo/qwen3").status_code == 404
    assert d["elevenlabs"]["tem_chave"] is False


def test_chave_mascarada_e_nunca_devolvida(cliente, http_falso):
    r = cliente.put("/api/voz/elevenlabs/chave", json={"chave": CHAVE})
    assert r.status_code == 200 and r.json()["chave_mascarada"] == "sk_…1234"
    for rota in ("/api/voz", "/api/voz/elevenlabs", "/api/config", "/api/sistema"):
        assert CHAVE not in cliente.get(rota).text, rota
    t = cliente.post("/api/voz/elevenlabs/testar")
    assert t.status_code == 200 and t.json()["conta"]["restantes"] == 99990
    assert CHAVE not in t.text
    diag = cliente.get("/api/diagnostico")
    if diag.status_code == 200:
        assert CHAVE not in diag.text
    assert cliente.delete("/api/voz/elevenlabs/chave").json()["tem_chave"] is False


def test_chave_errada_explicada(cliente, http_falso):
    cliente.put("/api/voz/elevenlabs/chave", json={"chave": "sk_" + "9" * 40})
    r = cliente.post("/api/voz/elevenlabs/testar")
    assert r.status_code == 401 and "recusou a chave" in r.json()["detail"]
    assert cliente.get("/api/voz/elevenlabs").json()["chave_ok"] is False


def test_perfil_sem_consentimento_recusado(cliente):
    r = cliente.post("/api/voz/perfis", files={"arquivo": ("voz.wav", b"RIFF" + b"\0" * 2000, "audio/wav")},
                     data={"nome": "Danilo", "consentimento": "false"})
    assert r.status_code == 403 and "autorização" in r.json()["detail"]
    assert cliente.get("/api/voz/perfis").json() == []


def test_gerar_sem_perfil(cliente):
    r = cliente.post("/api/voz/gerar", json={"perfil": "naoexiste1", "texto": "Oi"})
    assert r.status_code == 404


def test_arquivo_fora_do_registro_recusado(cliente, app_isolado):
    r = cliente.get("/api/voz/arquivo", params={"caminho": str(app_isolado.config_file)})
    assert r.status_code == 404


def test_login_oauth_volta_para_o_app(cliente, http_falso):
    url = cliente.post("/api/voz/elevenlabs/entrar").json()["url"]
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    assert url.startswith(el.AUTORIZAR_URL) and q["code_challenge_method"] == "S256"
    r = cliente.get("/api/voz/elevenlabs/retorno", params={"code": "C", "state": q["state"]})
    assert r.status_code == 200 and "conectada" in r.text and "TOKEN" not in r.text
    est = cliente.get("/api/voz/elevenlabs").json()
    assert est["logado"] and est["mcp_clona"] is False
    assert "TOKEN-DE-TESTE" not in json.dumps(est)
    ruim = cliente.get("/api/voz/elevenlabs/retorno", params={"code": "C", "state": "outro"})
    assert ruim.status_code == 400
    assert cliente.post("/api/voz/elevenlabs/sair").json()["logado"] is False


def test_login_cancelado(cliente):
    r = cliente.get("/api/voz/elevenlabs/retorno", params={"error": "access_denied"})
    assert r.status_code == 400 and "cancelou" in r.text


def test_voicestudio_chave_nunca_volta(cliente, monkeypatch):
    from cortes_app import voz_voicestudio as vs
    chave = "chave-do-voicestudio-123456"
    monkeypatch.setattr(vs, "_http", lambda *a, **k: (200, {}, b'{"voices": [], "models": []}'))
    r = cliente.put("/api/voz/voicestudio", json={"url": "http://127.0.0.1:3900", "chave": chave, "motor": "voxcpm2"})
    assert r.status_code == 200 and r.json()["tem_chave"] and r.json()["motor"] == "voxcpm2"
    for rota in ("/api/voz", "/api/voz/voicestudio", "/api/config"):
        assert chave not in cliente.get(rota).text, rota
    t = cliente.post("/api/voz/voicestudio/testar")
    assert t.status_code == 200 and t.json()["ok"] is True and chave not in t.text
    assert cliente.get("/api/voz").json()["voicestudio"]["configurado"] is True
    assert cliente.put("/api/voz/voicestudio", json={"url": "nada"}).status_code == 400
    assert cliente.delete("/api/voz/voicestudio").json()["configurado"] is False


def test_voicestudio_dentro_do_app_rotas(cliente):
    d = cliente.get("/api/voz").json()["voicestudio_app"]
    assert d["instalado"] is False and d["ligado"] is False and d["tag"].startswith("v")
    r = cliente.post("/api/voz/voicestudio/app/ligar")
    assert r.status_code == 409 and "Instalar VoiceStudio" in r.json()["detail"]
    assert cliente.post("/api/voz/voicestudio/app/desligar").json()["ligado"] is False
