"""Clonar voz (tela Voz) com um "modelo" falso: perfil com consentimento, geração na fila, registro, aviso de IA.
O modelo de verdade (vários GB) fica nos testes lentos. A "voz" aqui é um tom gerado pelo FFmpeg: nada de gente real."""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from cortes_app import config, voz_clone as vc

FALSO = '''
import json, os, shutil, subprocess, sys
p = json.load(open(sys.argv[1], encoding="utf-8"))
if os.environ.get("VOZ_TESTE_MORRER") and p["acao"] == "gerar":
    import signal; os.kill(os.getpid(), signal.SIGKILL)     # como o sistema fechando o processo sem memória
if os.environ.get("VOZ_TESTE_PEDIDO"):
    shutil.copy(sys.argv[1], os.environ["VOZ_TESTE_PEDIDO"])
if p["acao"] == "baixar":
    print("FIM {}", flush=True); sys.exit(0)
assert p["acao"] == "exemplo" or p["referencia"].endswith("referencia.wav")
for i, t in enumerate(p["partes"]):
    arq = f"{p['saida']}/parte_{i:03d}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={200 + 40 * i}:d=0.8", "-ar", "24000",
                    arq], check=True)
    print("PRONTO", arq, 0.1, flush=True)
    print("PROG", i + 1, len(p["partes"]), flush=True)
print("FIM {}", flush=True)
'''


def _gravacao(tmp_path: Path, dur: float = 12.0) -> Path:
    arq = tmp_path / "gravacao.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=180:d={dur}", "-af", "volume=0.5",
                    "-c:a", "aac", str(arq)], check=True)
    return arq


@pytest.fixture
def motor_falso(app_isolado, tmp_path, monkeypatch):
    script = tmp_path / "motor_falso.py"
    script.write_text(FALSO, encoding="utf-8")
    monkeypatch.setattr(vc, "MOTOR_SCRIPT", script)
    monkeypatch.setattr(vc, "_python_motor", lambda motor: Path(sys.executable))
    monkeypatch.setattr(vc, "_ram_livre_gb", lambda: 32.0)
    monkeypatch.setattr(vc, "_transcrever_ref", lambda pid: vc.editar_perfil(pid, {"ref_texto": "texto da gravação"}))
    for m in ("chatterbox", "voxcpm2"):                  # os dois "instalados"
        vc.pasta_motor(m).mkdir(parents=True, exist_ok=True)
        vc._marca_pronto(m).write_text("{}", encoding="utf-8")
    vc._tarefas.clear()
    vc._fila.clear()
    return script


def _esperar(tid: str, teto: float = 60.0) -> dict:
    t0 = time.time()
    while time.time() - t0 < teto:
        t = next(x for x in vc.tarefas() if x["id"] == tid)
        if t["estado"] in ("pronto", "erro", "cancelado"):
            return t
        time.sleep(0.1)
    raise AssertionError("a geração não terminou")


def test_sem_consentimento_nao_cria_perfil(motor_falso, tmp_path):
    arq = _gravacao(tmp_path)
    with pytest.raises(vc.ErroVoz) as ei:
        vc.criar_perfil("Danilo", arq, consentimento=False)
    assert ei.value.status == 403 and "autorização" in str(ei.value)
    assert vc.perfis() == []
    assert not arq.exists()                           # a gravação enviada não fica para trás


def test_gravacao_curta_recusada(motor_falso, tmp_path):
    with pytest.raises(vc.ErroVoz):
        vc.criar_perfil("Danilo", _gravacao(tmp_path, 3.0), consentimento=True)


def test_perfil_gerar_registro_e_aviso(motor_falso, tmp_path, lote_sintetico):
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path, 40.0), consentimento=True)
    assert p["consentimento"]["marcado"] and p["consentimento"]["texto"] == vc.CONSENTIMENTO
    assert 6.0 <= p["duracao"] <= 30.5                 # corta em 30 s
    ref = vc.referencia(p["id"])
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(ref)],
                                     capture_output=True).stdout)["streams"][0]
    assert info["sample_rate"] == "24000" and info["channels"] == 1
    lote = lote_sintetico("lv", modo="edicao")
    lote_id = lote if isinstance(lote, str) else getattr(lote, "id", "lv")
    t = vc.gerar({"perfil": p["id"], "texto": "Fala rapaziada! Hoje rodei oitenta e seis quilômetros. Bora que bora.",
                  "provedor": "local", "motor": "chatterbox", "formato": "m4a", "velocidade": 1.1,
                  "destino": f"lote:{lote_id}"})
    assert t["estado"] in ("na_fila", "gerando")
    fim = _esperar(t["id"])
    assert fim["estado"] == "pronto", fim["erro"]
    arq = Path(fim["arquivo"])
    assert arq.exists() and arq.suffix == ".m4a" and arq.parent == config.LOTES / lote_id / "voz_ia"
    assert fim["duracao"] > 0.5
    reg = vc.registro()
    assert reg[0]["acao"] == "gerado" and "Fala rapaziada" in reg[0]["texto"] and reg[0]["perfil"] == p["id"]
    assert any(r["acao"] == "perfil_criado" for r in reg)
    # aviso de IA na descrição sugerida do lote (uma vez só)
    d = vc.descricao_com_aviso("Dia de corrida", lote_id)
    assert d.endswith(vc.AVISO_DESCRICAO) and "gerado/alterado por IA" in d
    assert vc.descricao_com_aviso(d, lote_id) == d
    assert vc.descricao_com_aviso("Outro", "lote_que_nao_usa") == "Outro"
    # só serve arquivo gerado pelo app
    assert vc.caminho_permitido(str(arq)) == arq
    with pytest.raises(vc.ErroVoz):
        vc.caminho_permitido(str(config.CONFIG_FILE))
    r = vc.usar_como_narracao(str(arq))
    assert r["ok"] and "Narração por cima" in r["como"]


def test_texto_dividido_em_frases():
    txt = "Fala rapaziada! " + "Hoje o dia foi bom, rodei bastante, peguei corrida boa, " * 8 + "Fim."
    ps = vc.partes(txt)
    assert len(ps) >= 2 and all(len(x) <= 241 for x in ps)
    assert " ".join(ps).replace("  ", " ").startswith("Fala rapaziada!")


def test_modelo_nao_instalado_explica(app_isolado, tmp_path, monkeypatch):
    monkeypatch.setattr(vc, "_transcrever_ref", lambda pid: None)
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path), consentimento=True)
    with pytest.raises(vc.ErroVoz) as ei:
        vc.gerar({"perfil": p["id"], "texto": "Oi", "provedor": "local", "motor": "voxcpm2"})
    assert ei.value.status == 409 and "não está instalado" in str(ei.value)


def test_apagar_perfil_mantem_registro(motor_falso, tmp_path):
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path), consentimento=True)
    assert vc.apagar_perfil(p["id"])["ok"]
    assert vc.perfis() == []
    assert any(r["acao"] == "perfil_apagado" for r in vc.registro())


def test_escolhe_o_modelo_e_confere_com_whisper(motor_falso, tmp_path, monkeypatch):
    """VoxCPM2: vai frase por frase e com o texto da referência; o Whisper "ouviu" palavra pulada → aviso."""
    pedido = tmp_path / "pedido_visto.json"
    monkeypatch.setenv("VOZ_TESTE_PEDIDO", str(pedido))
    monkeypatch.setattr(vc, "_transcrever_saida",
                        lambda arq: "Fala rapaziada, hoje eu rodei 86 km. A meta era R$ 200, então bora que amanhã tem mais.")
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path), consentimento=True)
    t0 = time.time()
    while vc._ler_perfil(p["id"]).get("transcrevendo") and time.time() - t0 < 10:   # transcrição em 2º plano
        time.sleep(0.05)
    texto = "Fala rapaziada! Hoje rodei oitenta e seis quilômetros. A meta era duzentos, então bora que bora, que amanhã tem mais."
    t = _esperar(vc.gerar({"perfil": p["id"], "texto": texto, "provedor": "local", "motor": "voxcpm2",
                           "formato": "wav", "velocidade": 1.0, "destino": "downloads", "semente": 42})["id"])
    assert t["estado"] == "pronto", t["erro"]
    visto = json.loads(pedido.read_text(encoding="utf-8"))
    assert visto["motor"] == "voxcpm2" and visto["semente"] == 42 and visto["ref_texto"] == "texto da gravação"
    assert visto["partes"] == ["Fala rapaziada! Hoje rodei oitenta e seis quilômetros.",
                               "A meta era duzentos, então bora que bora, que amanhã tem mais."]
    c = t["conferencia"]
    assert c["aviso"] and c["faltou"] == ["bora que"] and c["sobrou"] == ["eu"]
    assert vc.registro()[0]["erro_texto"] == c["wer"]
    # Chatterbox: blocos grandes (o texto inteiro num bloco só) e fala certa = sem aviso
    monkeypatch.setattr(vc, "_transcrever_saida", lambda arq: texto)
    t2 = _esperar(vc.gerar({"perfil": p["id"], "texto": texto, "provedor": "local", "motor": "chatterbox",
                            "formato": "m4a", "velocidade": 1.0, "destino": "downloads"})["id"])
    assert json.loads(pedido.read_text(encoding="utf-8"))["partes"] == [texto]
    assert t2["conferencia"]["aviso"] is False and t2["conferencia"]["wer"] == 0


def test_sem_whisper_a_fala_sai_sem_conferencia(motor_falso, tmp_path, monkeypatch):
    def quebra(arq):
        raise RuntimeError("sem Whisper")
    monkeypatch.setattr(vc, "_transcrever_saida", quebra)
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path), consentimento=True)
    t = _esperar(vc.gerar({"perfil": p["id"], "texto": "Oi, tudo bem?", "provedor": "local", "motor": "chatterbox",
                           "formato": "wav", "velocidade": 1.0, "destino": "downloads"})["id"])
    assert t["estado"] == "pronto" and t["conferencia"] is None


def test_voxcpm2_sem_memoria_explica(motor_falso, tmp_path, monkeypatch):
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path), consentimento=True)
    monkeypatch.setattr(vc, "_ram_livre_gb", lambda: 4.2)
    try:
        vc.gerar({"perfil": p["id"], "texto": "Oi", "provedor": "local", "motor": "voxcpm2"})
        raise AssertionError("devia recusar")
    except vc.ErroVoz as e:
        assert e.status == 507 and "4,2 GB" in str(e) and "Chatterbox" in str(e)


def test_exemplo_gerado_no_pc_depois_de_instalar(motor_falso):
    assert vc.exemplo("voxcpm2") is None
    assert vc.gerar_exemplo("voxcpm2") == {"estado": "gerando"}
    t0 = time.time()
    while vc.estado_exemplo("voxcpm2") == "gerando" and time.time() - t0 < 30:
        time.sleep(0.1)
    assert vc.estado_exemplo("voxcpm2") is None
    arq = vc.exemplo("voxcpm2")
    assert arq and arq.parent == config.DADOS / "voz" / "exemplos" and arq.stat().st_size > 1000
    m = next(x for x in vc.estado_motores()["motores"] if x["id"] == "voxcpm2")
    assert m["exemplo_url"] == "/api/voz/exemplo/voxcpm2"
    vc.remover_motor("voxcpm2")
    assert vc.exemplo("voxcpm2") is None


def test_modelo_morto_pelo_sistema_explica_memoria(motor_falso, tmp_path, monkeypatch):
    if sys.platform == "win32":
        return                                           # SIGKILL não existe no Windows (lá o código de saída é outro)
    monkeypatch.setenv("VOZ_TESTE_MORRER", "1")
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path), consentimento=True)
    t = _esperar(vc.gerar({"perfil": p["id"], "texto": "Oi, tudo bem?", "provedor": "local", "motor": "chatterbox",
                           "formato": "wav", "velocidade": 1.0, "destino": "downloads"})["id"])
    assert t["estado"] == "erro" and "falta de memória" in t["erro"]


def test_voicestudio_pede_confirmacao_de_licenca_e_registra(motor_falso, tmp_path, monkeypatch):
    """VoiceStudio (API local falsa): modelo não comercial só gera com confirmação; a fala passa pela mesma conferência
    do Whisper e o registro guarda o aviso de licença."""
    from cortes_app import voz_voicestudio as vs
    pedidos = []

    def falso(metodo, url, headers=None, corpo=None, timeout=60):
        pedidos.append(url)
        if url.endswith("/v1/voices/add"):
            return 200, {}, b'{"voice_id": "vs123"}'
        if "/v1/text-to-speech/vs123" in url:
            mp3 = tmp_path / "fala.mp3"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=1.2", str(mp3)], check=True)
            return 200, {}, mp3.read_bytes()
        return 404, {}, b"{}"
    monkeypatch.setattr(vs, "_http", falso)
    monkeypatch.setattr(vc, "_transcrever_saida", lambda arq: "Oi, tudo bem?")
    p = vc.criar_perfil("Danilo", _gravacao(tmp_path), consentimento=True)
    base = {"perfil": p["id"], "texto": "Oi, tudo bem?", "provedor": "voicestudio", "formato": "wav",
            "velocidade": 1.0, "destino": "downloads"}
    with pytest.raises(vc.ErroVoz) as ei:
        vc.gerar(dict(base, motor_vs="omnivoice"))
    assert "Conecte o VoiceStudio" in str(ei.value)
    vs.configurar("http://127.0.0.1:3900")
    with pytest.raises(vc.ErroVoz) as ei:
        vc.gerar(dict(base, motor_vs="omnivoice"))
    assert ei.value.status == 428 and "NÃO comercial" in str(ei.value)
    with pytest.raises(vc.ErroVoz) as ei:                      # licença desconhecida também pede confirmação
        vc.gerar(dict(base, motor_vs="misterioso"))
    assert ei.value.status == 428 and "Não sei a licença" in str(ei.value)
    t = _esperar(vc.gerar(dict(base, motor_vs="omnivoice", ciente_licenca=True))["id"])
    assert t["estado"] == "pronto", t["erro"]
    assert t["motor"] == "omnivoice" and t["licenca"]["comercial"] is False and "monetizado" in t["licenca"]["aviso"]
    assert t["conferencia"]["wer"] == 0
    reg = vc.registro()[0]
    assert reg["provedor"] == "voicestudio" and "monetizado" in reg["aviso_licenca"]
    assert vc._ler_perfil(p["id"])["voicestudio_voice_id"] == "vs123"
    assert any(u.endswith("/v1/voices/add") for u in pedidos)
    # modelo com licença comercial: sem confirmação e sem aviso; a voz já criada é reaproveitada
    pedidos.clear()
    t2 = _esperar(vc.gerar(dict(base, motor_vs="voxcpm2"))["id"])
    assert t2["estado"] == "pronto" and t2["licenca"]["aviso"] is None
    assert not any(u.endswith("/v1/voices/add") for u in pedidos)
