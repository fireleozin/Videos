"""VoiceStudio (app grátis à parte, API local compatível com ElevenLabs): conexão falsa, chave mascarada e o aviso de
licença (o modelo padrão dele, OmniVoice, é só para uso NÃO comercial)."""
import json

import pytest

from cortes_app import voz_elevenlabs as el
from cortes_app import voz_voicestudio as vs

CHAVE = "vsk_" + "9f8e7d6c5b" * 3


class Falso:
    def __init__(self):
        self.pedidos = []
        self.vozes = [{"voice_id": "default", "name": "Padrão", "category": "premade"}]

    def __call__(self, metodo, url, headers=None, corpo=None, timeout=60):
        self.pedidos.append({"metodo": metodo, "url": url, "headers": dict(headers or {}), "corpo": corpo})
        if url.endswith("/elevenlabs/v1/models"):
            return 200, {}, json.dumps([
                {"model_id": "eleven_multilingual_v2", "name": "Eleven Multilingual v2"},
                {"model_id": "omnivoice", "name": "VoiceStudio (OmniVoice)"},
                {"model_id": "voxcpm2", "name": "VoxCPM2"},
                {"model_id": "motor-novo", "name": "Motor Novo", "license": "Apache-2.0"},
                {"model_id": "misterioso", "name": "Misterioso"},
            ]).encode()
        if url.endswith("/elevenlabs/v1/voices") and metodo == "GET":
            return 200, {}, json.dumps({"voices": self.vozes}).encode()
        if url.endswith("/elevenlabs/v1/voices/add"):
            self.vozes.append({"voice_id": "vs123", "name": "Danilo", "category": "cloned"})
            return 200, {}, b'{"voice_id": "vs123"}'
        if "/elevenlabs/v1/text-to-speech/" in url:
            return 200, {"content-type": "audio/mpeg"}, b"ID3" + b"\0" * 999
        return 404, {}, b'{"detail": {"status": "not_found", "message": "rota falsa"}}'


@pytest.fixture
def falso(app_isolado, monkeypatch):
    f = Falso()
    monkeypatch.setattr(vs, "_http", f)
    return f


def test_estado_padrao_e_chave_mascarada(falso):
    e = vs.estado()
    assert e["url"] == "http://127.0.0.1:3900" and not e["configurado"] and e["local"]
    assert "NÃO comercial" in e["aviso_padrao"] and e["pagina_download"].startswith("https://github.com/debpalash/VoiceStudio")
    e = vs.configurar("http://127.0.0.1:3900/", CHAVE)
    assert e["configurado"] and e["tem_chave"] and e["chave_mascarada"] == el.mascarar(CHAVE) == "vsk…6c5b"
    assert CHAVE not in json.dumps(e)
    assert CHAVE not in el._sem_segredos(f"erro {CHAVE}")       # a chave some de qualquer mensagem
    assert not vs.configurar(chave="")["tem_chave"]
    with pytest.raises(vs.ErroVS):
        vs.configurar("ftp://outro")


def test_testar_lista_motores_com_licenca(falso):
    vs.configurar("http://127.0.0.1:3900", CHAVE)
    r = vs.testar()
    assert r["ok"] is True and falso.pedidos[0]["headers"]["xi-api-key"] == CHAVE
    m = {x["id"]: x for x in r["motores"]}
    assert m["omnivoice"]["comercial"] is False and "não comercial" in m["omnivoice"]["licenca"]
    assert m["voxcpm2"]["comercial"] is True
    assert m["motor-novo"]["comercial"] is True and m["motor-novo"]["licenca"] == "Apache-2.0"     # a da API vale
    assert m["misterioso"]["comercial"] is None and m["eleven_multilingual_v2"]["comercial"] is None
    assert [v["voice_id"] for v in r["vozes"]] == ["default"]


def test_licenca_tabela():
    assert vs.licenca("omnivoice-gguf")["comercial"] is False
    assert vs.licenca("cosyvoice3")["comercial"] is True
    assert vs.licenca("x", {"license": "CC-BY-NC-4.0"})["comercial"] is False
    assert vs.licenca("eleven_v3")["comercial"] is None


def test_fechado_explica(app_isolado, monkeypatch):
    def recusa(*a, **k):
        raise el.ErroEleven("sem conexão", 503, "sem_internet")
    monkeypatch.setattr(vs, "_http", recusa)
    with pytest.raises(vs.ErroVS) as ei:
        vs.testar()
    assert ei.value.status == 503 and "Abra o app VoiceStudio" in str(ei.value)
    assert vs.estado()["ok"] is False


def test_clonar_e_falar(falso, tmp_path):
    vs.configurar("http://127.0.0.1:3900")
    ref = tmp_path / "ref.wav"
    ref.write_bytes(b"RIFF" + b"\0" * 300)
    assert vs.clonar("Danilo", ref) == "vs123"
    assert b'name="files"; filename="ref.wav"' in falso.pedidos[-1]["corpo"]
    assert "xi-api-key" not in falso.pedidos[-1]["headers"]           # no mesmo PC não precisa de chave
    assert vs.falar("vs123", "Oi", "voxcpm2", 1.1, 42).startswith(b"ID3")
    corpo = json.loads(falso.pedidos[-1]["corpo"])
    assert corpo["model_id"] == "voxcpm2" and corpo["language_code"] == "pt" and corpo["seed"] == 42
    assert corpo["voice_settings"]["speed"] == 1.1
