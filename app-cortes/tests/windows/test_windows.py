"""Só no Windows (windows-latest no GitHub Actions e o PC da usuária): arquivo preso DE VERDADE (aberto por outro
handle), processo vivo/morto sem psutil (ctypes), não dormir no meio do trabalho, janelas de console escondidas e
caminhos com letra de disco, espaço e acento."""
import os
import subprocess
import sys
import threading
import time

import pytest

from cortes_app import config, memes, midia, transcrever as T

pytestmark = pytest.mark.skipif(os.name != "nt", reason="só no Windows")


def _segurar(caminho, segundos):
    """Abre o arquivo e segura por `segundos` (como o player da tela ou o antivírus)."""
    f = open(caminho, "rb")

    def soltar():
        time.sleep(segundos)
        f.close()
    th = threading.Thread(target=soltar, daemon=True)
    th.start()
    return th


def test_trocar_com_arquivo_aberto_espera_e_consegue(app_isolado, tmp_path):
    x, y = tmp_path / "novo.m4a", tmp_path / "meme.m4a"
    x.write_bytes(b"novo")
    y.write_bytes(b"velho")
    th = _segurar(y, 0.6)
    memes._trocar(x, y)
    th.join()
    assert y.read_bytes() == b"novo" and not x.exists()


def test_trocar_com_arquivo_sempre_aberto_da_erro_amigavel(app_isolado, tmp_path):
    x, y = tmp_path / "novo.m4a", tmp_path / "meme.m4a"
    x.write_bytes(b"novo")
    y.write_bytes(b"velho")
    with open(y, "rb"):
        with pytest.raises(memes.ArquivoPreso) as e:
            memes._trocar(x, y)
    assert "Windows" in str(e.value)
    assert x.exists() and y.read_bytes() == b"velho"


def test_gravar_atomico_com_leitor_aberto(app_isolado, tmp_path):
    alvo = tmp_path / "config.json"
    alvo.write_text("{}", encoding="utf-8")
    th = _segurar(alvo, 0.5)
    config.gravar_atomico(alvo, '{"ok": true}')
    th.join()
    assert alvo.read_text(encoding="utf-8") == '{"ok": true}'
    assert not list(tmp_path.glob("*.tmp"))


def test_processo_vivo_sem_psutil(monkeypatch):
    import builtins
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    orig = builtins.__import__

    def sem_psutil(n, *a, **k):
        if n == "psutil":
            raise ImportError("sem psutil")
        return orig(n, *a, **k)
    monkeypatch.setattr(builtins, "__import__", sem_psutil)
    assert T._processo_vivo(os.getpid(), None) is True
    assert T._processo_vivo(p.pid, None) in (False, None)


def test_manter_acordado():
    assert midia.manter_acordado() is True


def test_console_escondido():
    assert midia._FLAGS == subprocess.CREATE_NO_WINDOW and memes._FLAGS == subprocess.CREATE_NO_WINDOW


def test_caminho_com_letra_espaco_e_acento(video_sintetico, tmp_path):
    pasta = tmp_path / "Vídeos do Dia" / "ação ç [1]"
    v = video_sintetico("deitado", nome="GH010580.MP4", pasta=pasta, dur=1.0)
    assert len(str(v)) > 3 and str(v)[1] == ":"
    assert midia.info(str(v)).largura == 640
    assert len(midia.audio_16k(str(v))) > 8000


def test_temp_dos_testes_fora_do_temp_do_windows():
    """Regra 0: os testes não escrevem no TEMP do usuário (C:)."""
    import tempfile
    assert "AppData" not in os.environ["TEMP"] and "AppData" not in tempfile.gettempdir()


def test_timeout_do_ytdlp_mata_a_arvore_com_taskkill(app_isolado, yt_falso, tmp_path):
    psutil = pytest.importorskip("psutil")
    marca = tmp_path / "filho.pid"
    yt_falso("import subprocess, sys, time\n"
             "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
             f"open({str(marca)!r}, 'w').write(str(p.pid))\n"
             "time.sleep(60)\n")
    # com o "--" (a trava dos links recusa a chamada sem ele antes de abrir qualquer programa)
    cod, txt = memes._rodar_yt(["--", "https://exemplo.com/x"], timeout=10)
    time.sleep(1.0)
    pid = int(marca.read_text()) if marca.exists() else 0
    assert txt == "tempo esgotado" and pid and not psutil.pid_exists(pid)


def test_limpeza_com_arquivo_aberto_apaga_o_resto_e_nao_quebra(app_isolado):
    """Lote vencido com um dos originais aberto no player: some o que dá, a conta é só do que saiu e, com o arquivo
    solto, a próxima limpeza termina."""
    import json as _json

    from cortes_app import limpeza, pipeline
    pasta = config.LOTES / "lote_preso"
    juntos = pasta / "entrada" / "GoPro ação"
    juntos.mkdir(parents=True)
    livre, preso = juntos / "a livre.mp4", juntos / "b preso.mp4"
    livre.write_bytes(b"x" * 7000)
    preso.write_bytes(b"x" * 9000)
    (juntos / "c livre.mp4").write_bytes(b"x" * 500)
    (pasta / "lote.json").write_text(_json.dumps({"id": "lote_preso", "nome": "Preso", "arquivos": [], "videos": [
        {"id": "V1", "nome": preso.name, "caminho": str(preso)}]}), encoding="utf-8")
    (pasta / "status.json").write_text(_json.dumps({"etapa": "pronto", "progresso": 1,
                                                    "atualizado": time.time() - 90 * 86400}), encoding="utf-8")
    cfg = dict(config.PADRAO, limpeza_dias=7)
    with open(preso, "rb"):
        r = limpeza.executar(cfg=cfg)
        assert preso.exists() and [x.name for x in juntos.iterdir()] == [preso.name] and r["bytes"] == 7500
        assert not pipeline.ler("lote_preso", "lote.json").get("originais_apagados")      # o vídeo do lote está lá
    assert limpeza.executar(cfg=cfg)["bytes"] == 9000 and not juntos.exists()
    assert pipeline.ler("lote_preso", "lote.json").get("originais_apagados") is True


def test_segredos_dpapi_de_verdade(app_isolado):
    """1.7.2: o arquivo protegido usa a DPAPI do usuário (com a entropia do app) e lê de volta."""
    import json as _json

    from cortes_app import segredos
    segredos.definir(segredos.ANTHROPIC, "sk-" + "ant-teste-dpapi-1234567890")
    env = _json.loads(segredos.arquivo().read_text(encoding="utf-8"))
    assert env["modo"] == segredos.MODO_DPAPI and "teste-dpapi" not in segredos.arquivo().read_text(encoding="utf-8")
    segredos._cache.update(chave=None, dados=None)
    assert segredos.ler(segredos.ANTHROPIC).endswith("1234567890")
    # sem a entropia do app, a DPAPI não abre
    blob = __import__("base64").b64decode(env["dados"])
    original = segredos.ENTROPIA
    try:
        segredos.ENTROPIA = b"outra"
        with pytest.raises(segredos.ErroSegredos):
            segredos._dpapi("CryptUnprotectData", blob)
    finally:
        segredos.ENTROPIA = original
