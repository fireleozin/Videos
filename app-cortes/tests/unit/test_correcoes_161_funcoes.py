"""1.6.1 (crítico de funções): -filter_complex_threads no PC leve, 404 do text-to-speech do VoiceStudio = voz sumiu
(o app recria), apagar perfil sem ligar o VoiceStudio de dentro do app, remover o VoiceStudio limpa as vozes dos
perfis e o download do Visual C++ não deixa o .parcial para trás."""
import json
import os

import pytest

from cortes_app import leve, vcredist
from cortes_app import voz_voicestudio as vs


def test_filter_complex_threads(app_isolado, monkeypatch):
    monkeypatch.setenv(leve.ENV, "1")
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    a = leve.args_ffmpeg(["ffmpeg", "-i", "a.mp4", "-filter_complex", "[0:v]scale=2:2[v]", "-map", "[v]", "b.mp4"])
    assert a[1:5] == ["-filter_threads", "4", "-filter_complex_threads", "4"]
    b = leve.args_ffmpeg(["ffmpeg", "-i", "a.mp4", "-filter_complex_script", "f.txt", "b.mp4"])
    assert "-filter_complex_threads" in b
    assert "-filter_complex_threads" not in leve.args_ffmpeg(["ffmpeg", "-i", "a.mp4", "-vf", "scale=2:2", "b.mp4"])
    monkeypatch.setenv(leve.ENV_NOITE, "1")                  # à noite: sem limite nenhum
    c = ["ffmpeg", "-i", "a.mp4", "-filter_complex", "x", "b.mp4"]
    assert leve.args_ffmpeg(c) == c


def test_404_no_text_to_speech_e_voz_sumida(app_isolado, monkeypatch):
    monkeypatch.setattr(vs, "_http", lambda *a, **k: (404, {}, b'{"detail": "Not Found"}'))
    vs.configurar("http://127.0.0.1:3900")
    with pytest.raises(vs.ErroVS) as e:
        vs.falar("sumiu", "Oi", "voxcpm2", 1.0, 7)
    assert e.value.status == 404                     # voz_clone._gerar_uma recria a voz com esse 404


def test_apagar_voz_nao_liga_o_gerenciado(app_isolado, monkeypatch):
    from cortes_app import voz_voicestudio_local as local
    monkeypatch.setattr(vs, "_cfg", lambda: {"gerenciado": True})
    monkeypatch.setattr(local, "estado", lambda: {"ligado": False})
    monkeypatch.setattr(local, "garantir", lambda *a, **k: pytest.fail("não pode ligar o VoiceStudio para apagar"))
    assert vs.apagar_voz("vs123") is False


def test_remover_limpa_vozes_dos_perfis(app_isolado, monkeypatch):
    from cortes_app import voz_clone, voz_voicestudio_local as local
    for pid, extra in (("perfil1", {"voicestudio_voice_id": "vs1"}), ("perfil2", {})):
        arq = voz_clone._arq_perfil(pid)
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps({"id": pid, "nome": pid, **extra}), encoding="utf-8")
    monkeypatch.setattr(local, "parar", lambda: None)
    monkeypatch.setattr(vs, "_cfg", lambda: {"gerenciado": True})
    monkeypatch.setattr(vs, "esquecer", lambda: {})
    monkeypatch.setattr(local, "estado", lambda: {})
    local.remover()
    assert "voicestudio_voice_id" not in voz_clone._ler_perfil("perfil1")
    assert voz_clone._ler_perfil("perfil2")["nome"] == "perfil2"


class _Resp:
    def __init__(self, tamanho):
        self.resto = tamanho

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def geturl(self):
        return "https://download.visualstudio.microsoft.com/x/vc_redist.x64.exe"

    def read(self, n):
        n = min(n, self.resto)
        self.resto -= n
        return b"\0" * n


@pytest.mark.parametrize("tamanho", [vcredist.MAX_BYTES + (3 << 20), 1000])
def test_baixar_vcredist_apaga_parcial(app_isolado, monkeypatch, tamanho):
    monkeypatch.setattr(vcredist.urllib.request, "urlopen", lambda *a, **k: _Resp(tamanho))
    destino = vcredist._pasta_tmp() / "vc_redist.x64.exe"
    with pytest.raises(RuntimeError):
        vcredist._baixar(destino)
    assert not destino.exists() and not destino.with_name(destino.name + ".parcial").exists()
