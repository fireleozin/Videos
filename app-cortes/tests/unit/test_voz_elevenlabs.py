"""ElevenLabs (tela Voz): chave mascarada e nunca vazada, erros em português, login OAuth (PKCE) e MCP falsos.
Nenhum teste fala com a ElevenLabs de verdade: `_http` é trocado por um servidor falso."""
import base64
import hashlib
import json
import urllib.parse

import pytest

from cortes_app import voz_elevenlabs as el

CHAVE = "sk_" + "a1b2c3d4e5" * 4 + "ffff9999"


class Falso:
    """Servidor falso da ElevenLabs: guarda cada pedido e responde pelo roteiro."""

    def __init__(self):
        self.pedidos = []
        self.rotas = {}

    def __call__(self, metodo, url, headers=None, corpo=None, timeout=60):
        self.pedidos.append({"metodo": metodo, "url": url, "headers": dict(headers or {}), "corpo": corpo})
        for (m, trecho), resp in self.rotas.items():
            if m == metodo and trecho in url:
                r = resp(url, headers or {}, corpo) if callable(resp) else resp
                st, hd, dados = r
                return st, hd, dados if isinstance(dados, bytes) else json.dumps(dados).encode()
        return 404, {}, b'{"detail": {"status": "not_found", "message": "rota falsa"}}'


@pytest.fixture
def falso(app_isolado, monkeypatch):
    f = Falso()
    monkeypatch.setattr(el, "_http", f)
    monkeypatch.setattr(el, "CLIENT_ID_URL", "https://exemplo.invalido/elevenlabs-client.json")
    el._pkce.clear()
    el._mcp_sessao.clear()
    monkeypatch.setattr(el.time, "sleep", lambda s: None)
    return f


def test_mascara_e_estado_sem_chave(falso):
    assert el.mascarar("") == ""
    assert el.mascarar(CHAVE) == "sk_…9999"
    assert CHAVE not in el.mascarar(CHAVE)
    est = el.salvar_chave(f"  {CHAVE}  ")
    assert est["tem_chave"] and est["chave_mascarada"] == "sk_…9999"
    assert CHAVE not in json.dumps(est)
    # fica fora do config.json (nada de chave em /api/config nem no diagnóstico)
    from cortes_app import config
    assert CHAVE not in (config.CONFIG_FILE.read_text(encoding="utf-8") if config.CONFIG_FILE.exists() else "")
    assert not el.remover_chave()["tem_chave"]


def test_chave_invalida_recusada(falso):
    with pytest.raises(el.ErroEleven):
        el.salvar_chave("")
    with pytest.raises(el.ErroEleven):
        el.salvar_chave("minha chave com espaço")


def test_testar_chave_le_saldo_e_manda_header(falso):
    el.salvar_chave(CHAVE)
    falso.rotas[("GET", "/v1/user/subscription")] = (200, {}, {
        "tier": "starter", "character_count": 1200, "character_limit": 30000,
        "can_use_instant_voice_cloning": True, "next_character_count_reset_unix": 1767225600})
    r = el.testar_chave()
    assert r["ok"] and r["chave_ok"] is True
    assert r["conta"]["restantes"] == 28800 and r["conta"]["pode_clonar"]
    assert falso.pedidos[-1]["headers"]["xi-api-key"] == CHAVE
    assert CHAVE not in json.dumps(r)


@pytest.mark.parametrize("status,corpo,codigo", [
    (401, {"detail": {"status": "invalid_api_key", "message": "Invalid API key"}}, "chave_invalida"),
    (401, {"detail": {"status": "quota_exceeded", "message": "This request exceeds your quota"}}, "sem_creditos"),
    (403, {"detail": {"status": "can_not_use_instant_voice_cloning", "message": "upgrade"}}, "plano"),
    (400, {"detail": {"status": "voice_limit_reached", "message": "limit"}}, "limite_vozes"),
    (401, {"detail": {"status": "missing_permissions", "message": "needs voices_write"}}, "permissao"),
    (429, {"detail": {"status": "too_many_concurrent_requests", "message": "x"}}, "ocupado"),
    (500, b"erro", "servidor"),
])
def test_erros_em_portugues(status, corpo, codigo):
    dados = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
    e = el.explicar(status, dados)
    assert e.codigo == codigo
    assert str(e) and "ElevenLabs" in str(e) or codigo in ("ocupado",)


def test_erro_nunca_mostra_a_chave(falso):
    el.salvar_chave(CHAVE)
    falso.rotas[("POST", "/v1/text-to-speech/")] = (422, {}, {"detail": [{"msg": f"bad key {CHAVE}"}]})
    with pytest.raises(el.ErroEleven) as ei:
        el.falar_com_chave("abcdef123456", "Oi")
    assert CHAVE not in str(ei.value)
    assert "[oculto]" in str(ei.value) or "[chave-elevenlabs]" in str(ei.value)


def test_clonar_e_falar_com_chave(falso, tmp_path):
    el.salvar_chave(CHAVE)
    ref = tmp_path / "ref.wav"
    ref.write_bytes(b"RIFF" + b"\0" * 400)
    falso.rotas[("POST", "/v1/voices/add")] = (200, {}, {"voice_id": "Voz123abc", "requires_verification": False})
    falso.rotas[("POST", "/v1/text-to-speech/Voz123abc")] = (200, {"content-type": "audio/mpeg"}, b"ID3" + b"\1" * 999)
    assert el.clonar_com_chave("Danilo", ref) == "Voz123abc"
    pedido = falso.pedidos[-1]
    assert b'name="files"; filename="ref.wav"' in pedido["corpo"]
    assert pedido["headers"]["Content-Type"].startswith("multipart/form-data; boundary=")
    audio = el.falar_com_chave("Voz123abc", "Fala rapaziada!", velocidade=1.5)
    assert audio.startswith(b"ID3")
    corpo = json.loads(falso.pedidos[-1]["corpo"])
    assert corpo["model_id"] == "eleven_multilingual_v2" and corpo["voice_settings"]["speed"] == 1.2


def test_estimativa_de_creditos():
    e = el.estimar("a" * 1500)
    assert e == {"caracteres": 1500, "creditos": 1500, "confirmar": True, "modelo": "eleven_multilingual_v2"}
    assert not el.estimar("oi")["confirmar"]


def _mcp(falso, ferramentas=("creative_list_voices", "creative_generate_speech", "creative_get_flow_run_status")):
    def responder(url, headers, corpo):
        assert headers["Authorization"] == "Bearer TOKEN-ACESSO-123456"
        msg = json.loads(corpo)
        m = msg["method"]
        if m == "initialize":
            return 200, {"mcp-session-id": "sess-1", "content-type": "application/json"}, {
                "jsonrpc": "2.0", "id": msg["id"], "result": {"protocolVersion": "2025-06-18"}}
        assert headers.get("Mcp-Session-Id") == "sess-1"
        if m == "notifications/initialized":
            return 202, {}, b""
        if m == "tools/list":    # resposta em SSE, como o servidor real pode mandar
            sse = "event: message\ndata: " + json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": {
                "tools": [{"name": n} for n in ferramentas]}}) + "\n\n"
            return 200, {"content-type": "text/event-stream"}, sse.encode()
        nome, args = msg["params"]["name"], msg["params"]["arguments"]
        if nome == "creative_generate_speech":
            assert args["voice_id"] == "Voz123abc" and args["generations_count"] == 1
            res = {"flow_id": "f1", "session_ids": ["s1"], "poll_after_seconds": 2}
        elif nome == "creative_get_flow_run_status":
            res = {"all_completed": True, "has_failures": False,
                   "generation_links": [{"url": "https://arquivos.exemplo.invalido/fala.mp3"}],
                   "canvas_url": "https://elevenlabs.io/app/flows/f1"}
        else:
            res = {"voices": [{"voice_id": "Voz123abc", "name": "Danilo", "category": "cloned"}]}
        return 200, {"content-type": "application/json"}, {"jsonrpc": "2.0", "id": msg["id"], "result": {
            "content": [{"type": "text", "text": json.dumps(res)}]}}
    falso.rotas[("POST", "/v1/mcp")] = responder
    falso.rotas[("GET", "arquivos.exemplo.invalido")] = (200, {}, b"ID3" + b"\2" * 999)


def _logar(falso):
    falso.rotas[("POST", "/v1/oauth/token")] = (200, {}, {"access_token": "TOKEN-ACESSO-123456",
                                                          "refresh_token": "TOKEN-RENOVA-654321", "expires_in": 3600})
    url = el.url_login("http://127.0.0.1:8765/api/voz/elevenlabs/retorno")
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    el.concluir_login("CODIGO", q["state"])
    return q


def test_login_pkce_e_geracao_pelo_mcp(falso):
    q = _logar(falso)
    assert q["code_challenge_method"] == "S256" and q["client_id"] == el.CLIENT_ID_URL
    assert q["redirect_uri"].endswith("/api/voz/elevenlabs/retorno") and "text_to_speech" in q["scope"]
    troca = dict(urllib.parse.parse_qsl(falso.pedidos[-1]["corpo"].decode()))
    desafio = base64.urlsafe_b64encode(hashlib.sha256(troca["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    assert desafio == q["code_challenge"]            # o verificador bate com o desafio (PKCE)
    est = el.estado()
    assert est["logado"] and "TOKEN" not in json.dumps(est)
    _mcp(falso)
    assert el.vozes_da_conta() == [{"voice_id": "Voz123abc", "nome": "Danilo", "tipo": "cloned"}]
    assert el.falar_com_login("Voz123abc", "Fala rapaziada").startswith(b"ID3")


def test_state_desconhecido_recusado(falso):
    with pytest.raises(el.ErroEleven) as ei:
        el.concluir_login("CODIGO", "inventado")
    assert ei.value.codigo == "state"


def test_sem_ferramenta_de_clonar_pede_a_chave(falso, tmp_path):
    _logar(falso)
    _mcp(falso)
    assert "creative_generate_speech" in el.ferramentas_mcp()
    assert el.estado()["mcp_clona"] is False
    ref = tmp_path / "r.wav"
    ref.write_bytes(b"RIFF" + b"\0" * 100)
    with pytest.raises(el.ErroEleven) as ei:
        el.clonar_com_login("Danilo", ref)
    assert ei.value.codigo == "precisa_chave" and "chave de API" in str(ei.value)


def test_token_renova_sozinho_e_sair_revoga(falso, monkeypatch):
    _logar(falso)
    d = el._ler()
    d["oauth"]["expira"] = 0
    el._gravar(d)
    falso.rotas[("POST", "/v1/oauth/token")] = (200, {}, {"access_token": "TOKEN-NOVO-999999", "expires_in": 3600})
    assert el._token() == "TOKEN-NOVO-999999"
    assert el._ler()["oauth"]["refresh_token"] == "TOKEN-RENOVA-654321"    # mantém o de renovar
    falso.rotas[("POST", "/v1/oauth/revoke")] = (200, {}, {})
    assert not el.sair()["logado"]
    assert any("/v1/oauth/revoke" in p["url"] for p in falso.pedidos)
    assert "oauth" not in el._ler()


def test_sem_segredos_tira_chave_e_tokens(falso):
    el.salvar_chave(CHAVE)
    _logar(falso)
    texto = f"erro com {CHAVE} e Bearer TOKEN-ACESSO-123456 e TOKEN-RENOVA-654321"
    limpo = el._sem_segredos(texto)
    assert CHAVE not in limpo and "TOKEN-ACESSO-123456" not in limpo and "TOKEN-RENOVA-654321" not in limpo


def test_diagnostico_esconde_chave_elevenlabs():
    from cortes_app import diagnostico
    assert CHAVE not in diagnostico.redigir(f"x {CHAVE} y")
