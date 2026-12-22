"""transcrever: cache por vídeo (versões antigas continuam valendo), hotwords por canal, e a trava que garante UM
Whisper por vídeo (threads, outro processo, dono morto, trava órfã, roubo). O Whisper é sempre falso aqui."""
import hashlib
import json
import os
import subprocess
import sys
import threading
import time

import pytest

from cortes_app import config, transcrever as T

APP = str(T.__file__).rsplit(os.sep + "cortes_app", 1)[0]
CFG = {"whisper_modelo": "small"}


def _res(texto):
    return {"duracao": 60, "segmentos": [{"ini": 0, "fim": 1, "texto": texto}], "palavras": []}


@pytest.fixture
def tr(app_isolado, monkeypatch, tmp_path):
    """Vídeo falso (bytes) + Whisper falso que conta as chamadas e demora `dorme` s."""
    vid = tmp_path / "video.mp4"
    vid.write_bytes(b"x" * 1000)
    estado = {"chamadas": [], "dorme": 0.3, "texto": "NOVA"}

    def falso(*a, **k):
        estado["chamadas"].append(threading.current_thread().name)
        time.sleep(estado["dorme"])
        return _res(estado["texto"])
    monkeypatch.setattr(T, "_transcrever_agora", falso)
    monkeypatch.setattr(T, "suporta_hotwords", lambda: True)
    config.CACHE.mkdir(parents=True, exist_ok=True)
    estado["vid"] = vid

    def grava(versao, texto, hw=""):
        arq = config.CACHE / f"{T._chave_cache(str(vid), 'small', versao, hw)}.json"
        arq.write_text(json.dumps(_res(texto)))
        return arq
    estado["grava"] = grava
    return estado


def test_chave_igual_a_do_codigo_antigo(tr):
    v = tr["vid"]
    st = v.stat()
    base = f"video.mp4|{st.st_size}|{int(st.st_mtime)}|small"
    assert T._chave_cache(str(v), "small", "coloquial2") == hashlib.sha1(f"{base}|coloquial2".encode()).hexdigest()[:16]
    assert T._chave_cache(str(v), "small", "") == hashlib.sha1(base.encode()).hexdigest()[:16]


def test_versoes_antigas_do_cache(tr):
    v = str(tr["vid"])
    a1 = tr["grava"]("coloquial1", "V1")
    assert T.transcrever(v, CFG)["segmentos"][0]["texto"] == "V1" and not tr["chamadas"]
    a0 = tr["grava"]("", "V0")
    a1.unlink()
    assert T.transcrever(v, CFG)["segmentos"][0]["texto"] == "V0" and not tr["chamadas"]
    a1 = tr["grava"]("coloquial1", "V1")
    a2 = tr["grava"]("coloquial2", "V2")
    assert T.transcrever(v, CFG)["segmentos"][0]["texto"] == "V2", "usa a mais nova"
    atual = config.CACHE / f"{T._chave_cache(v, 'small')}.json"
    atual.write_text('{"duracao": 60, "segm')                      # gravação interrompida
    assert T.transcrever(v, CFG)["segmentos"][0]["texto"] == "V2" and not tr["chamadas"], "estragado: cai no antigo"
    atual.unlink()
    for a in (a0, a1, a2):
        a.unlink()
    assert T.transcrever(v, CFG)["segmentos"][0]["texto"] == "NOVA" and len(tr["chamadas"]) == 1
    assert json.loads(atual.read_text())["segmentos"][0]["texto"] == "NOVA", "gravou na chave da versão atual"


def test_hotwords_nao_vazam_entre_canais(tr):
    v = str(tr["vid"])
    cfg_a = {**CFG, "canal": "a", "hotwords": {"a": "Comfort", "b": "Black"}}
    cfg_b = {**CFG, "canal": "b", "hotwords": {"a": "Comfort", "b": "Black"}}
    tr["texto"] = "DO_A"
    assert T.transcrever(v, cfg_a)["segmentos"][0]["texto"] == "DO_A"
    tr["texto"] = "DO_B"
    assert T.transcrever(v, cfg_b)["segmentos"][0]["texto"] == "DO_B", "canal B não lê a transcrição do canal A"
    assert len(tr["chamadas"]) == 2
    assert T.transcrever(v, cfg_a)["segmentos"][0]["texto"] == "DO_A" and len(tr["chamadas"]) == 2
    assert T.em_cache(v, CFG) is not None, "sem canal: aceita a variante com hotwords (índice)"


def test_gravar_cache_falha_devolve_mesmo_assim(tr, monkeypatch):
    def preso(*a, **k):
        raise PermissionError(13, "WinError 32")
    monkeypatch.setattr(config, "gravar_atomico", preso)
    r = T.transcrever(str(tr["vid"]), CFG)
    assert r["segmentos"][0]["texto"] == "NOVA"
    assert not list(config.CACHE.glob("*.transcrevendo")), "soltou a trava"


def test_tres_threads_um_whisper(tr):
    tr["dorme"] = 1.0
    res = []
    ths = [threading.Thread(target=lambda: res.append(T.transcrever(str(tr["vid"]), CFG)), name=f"t{i}")
           for i in range(3)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(30)
    assert len(tr["chamadas"]) == 1 and len(res) == 3
    assert all(x["segmentos"][0]["texto"] == "NOVA" for x in res)
    assert not list(config.CACHE.glob("*.transcrevendo"))


def test_threads_e_outro_processo_um_whisper(tr, tmp_path):
    tr["dorme"] = 2.0
    marca = tmp_path / "chamadas_outro.txt"
    script = f"""
import sys, time, json
sys.path.insert(0, {APP!r})
from pathlib import Path
from cortes_app import config, transcrever as T
config.CACHE = Path({str(config.CACHE)!r})
T.suporta_hotwords = lambda: True
def falso(*a, **k):
    open({str(marca)!r}, 'a').write('x')
    time.sleep(2)
    return {{"duracao": 60, "segmentos": [{{"ini": 0, "fim": 1, "texto": "NOVA"}}], "palavras": []}}
T._transcrever_agora = falso
print(json.dumps(T.transcrever({str(tr["vid"])!r}, {{"whisper_modelo": "small"}})))
"""
    proc = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE)
    res = []
    ths = [threading.Thread(target=lambda: res.append(T.transcrever(str(tr["vid"]), CFG))) for _ in range(3)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(60)
    saida = proc.communicate(timeout=60)[0].decode()
    outro = len(marca.read_text()) if marca.exists() else 0
    assert len(tr["chamadas"]) + outro == 1, f"aqui {len(tr['chamadas'])}, outro processo {outro}"
    assert len(res) == 3 and '"NOVA"' in saida


def _trava(tr):
    return config.CACHE / f"{T._chave_cache(str(tr['vid']), 'small')}.transcrevendo"


def test_trava_abandonada_e_tomada(tr, monkeypatch):
    monkeypatch.setattr(T, "_TOQUE", 0.2)
    monkeypatch.setattr(T, "_VELHA", 2.0)
    trava = _trava(tr)
    trava.write_text("99999 abc")
    os.utime(trava, (time.time() - 100,) * 2)
    t0 = time.time()
    assert T.transcrever(str(tr["vid"]), CFG)["segmentos"][0]["texto"] == "NOVA"
    assert len(tr["chamadas"]) == 1 and time.time() - t0 < 10


def test_trava_viva_nao_e_roubada(tr, monkeypatch):
    monkeypatch.setattr(T, "_TOQUE", 0.2)
    monkeypatch.setattr(T, "_VELHA", 2.0)
    trava = _trava(tr)
    trava.write_text(f"{os.getppid()} vivo")         # um processo que existe de verdade (no Windows não há o pid 1)
    parar = threading.Event()

    def dono():
        while not parar.wait(0.1):
            os.utime(trava, None)
    th = threading.Thread(target=dono)
    th.start()
    fim = []
    tw = threading.Thread(target=lambda: fim.append(T.transcrever(str(tr["vid"]), CFG)))
    try:
        tw.start()
        time.sleep(2.5)
        assert not tr["chamadas"] and tw.is_alive(), "o segundo pedido espera"
        arq = config.CACHE / f"{T._chave_cache(str(tr['vid']), 'small')}.json"
        arq.write_text(json.dumps(_res("DO_DONO")))
    finally:
        parar.set()
        th.join()
        trava.unlink(missing_ok=True)
    tw.join(15)
    assert fim and fim[0]["segmentos"][0]["texto"] == "DO_DONO" and not tr["chamadas"]


def test_limpar_travas(tr):
    assert T.limpar_travas(0) == 0
    rb = config.CACHE / "x.transcrevendo.roubo"
    rb.write_text("1")
    os.utime(rb, (time.time() - 7200,) * 2)
    assert T.limpar_travas() == 1 and not rb.exists()
    trava = _trava(tr)
    trava.write_text("x")
    os.utime(trava, (time.time() - 7200,) * 2)
    assert T.limpar_travas() == 1 and not trava.exists()


def test_dono_morto_tomado_na_hora(tr, monkeypatch):
    monkeypatch.setattr(T, "_TOQUE", 5.0)
    monkeypatch.setattr(T, "_VELHA", 60.0)
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    _trava(tr).write_text(f"{p.pid} tokmorto -")
    t0 = time.time()
    T.transcrever(str(tr["vid"]), CFG)
    assert len(tr["chamadas"]) == 1 and time.time() - t0 < 6


def test_processo_vivo():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    assert T._processo_vivo(os.getpid(), T._MEU_INICIO) is True
    assert T._processo_vivo(p.pid, None) is False
    assert T._processo_vivo(os.getpid(), (T._MEU_INICIO or 0) + 1000) is False, "pid reaproveitado = morto"
    assert T._processo_vivo(0, None) is None


@pytest.mark.skipif(os.name == "nt", reason="sem psutil o Windows usa ctypes (testado em tests/windows)")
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
    assert T._processo_vivo(os.getpid(), None) is True and T._processo_vivo(p.pid, None) is False


def test_aviso_de_espera_e_dono_que_morre(tr, monkeypatch):
    monkeypatch.setattr(T, "_TOQUE", 5.0)
    monkeypatch.setattr(T, "_VELHA", 60.0)
    avisos = []
    viva = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        _trava(tr).write_text(f"{viva.pid} tokvivo -")

        def prog(p, aviso=None):
            if aviso:
                avisos.append(aviso)
        tw = threading.Thread(target=lambda: T.transcrever(str(tr["vid"]), CFG, progresso=prog))
        tw.start()
        time.sleep(1.5)
        assert avisos == [T._ESPERA_AVISO]
        assert tw.is_alive(), "dono vivo: continua esperando"
    finally:
        viva.kill()
        viva.wait()
    tw.join(15)
    assert not tw.is_alive() and len(tr["chamadas"]) == 1, "dono morreu: quem esperava assume"


def test_progresso_sem_parametro_aviso_nao_quebra():
    T._avisar_espera(lambda p: None)           # assinatura antiga: não recebe o aviso e não quebra
    T._avisar_espera(None)


def test_trava_orfa_do_proprio_processo(tr, monkeypatch):
    from pathlib import Path
    trava = _trava(tr)
    orig_unlink = Path.unlink

    def unlink(self, missing_ok=False):
        if self.suffix == ".transcrevendo":
            raise PermissionError(13, "x")
        return orig_unlink(self, missing_ok=missing_ok)
    monkeypatch.setattr(Path, "unlink", unlink)

    def caiu(*a, **k):
        raise RuntimeError("caiu")
    monkeypatch.setattr(T, "_transcrever_agora", caiu)
    with pytest.raises(RuntimeError):
        T.transcrever(str(tr["vid"]), CFG)
    monkeypatch.setattr(Path, "unlink", orig_unlink)
    assert trava.exists(), "(cenário) a trava ficou para trás"
    monkeypatch.setattr(T, "_transcrever_agora", lambda *a, **k: _res("NOVA"))
    t0 = time.time()
    T.transcrever(str(tr["vid"]), CFG)
    assert time.time() - t0 < 5, "trava órfã do próprio processo é tomada na hora"


def test_roubo_orfao_sem_laco_ocupado(tr, monkeypatch):
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    trava = _trava(tr)
    trava.write_text("999999 tok 1.0")
    trava.with_name(trava.name + ".roubo").write_text(f"{p.pid}")
    voltas = {"n": 0}
    orig = T._abandonada

    def conta(*a):
        voltas["n"] += 1
        return orig(*a)
    monkeypatch.setattr(T, "_abandonada", conta)
    t0 = time.time()
    T.transcrever(str(tr["vid"]), CFG)
    assert time.time() - t0 < 3 and voltas["n"] < 20


def test_dono_vivo_parado_exige_30s_sem_toque(tr):
    viva = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        trava = _trava(tr)
        trava.write_text(f"{viva.pid} tokx -")
        os.utime(trava, (time.time() - 10000,) * 2)
        susp = {}
        assert not T._abandonada(trava, susp)
        susp["desde"] -= 20
        assert not T._abandonada(trava, susp)
        susp["desde"] -= 11
        assert T._abandonada(trava, susp)
    finally:
        viva.kill()
        viva.wait()


@pytest.mark.parametrize("conteudo", ["", "lixo", "0 tok 1", "999999 tok", "999999 tok 123.0"])
def test_travas_estranhas_nao_travam(tr, monkeypatch, conteudo):
    monkeypatch.setattr(T, "_VELHA", 1.0)
    monkeypatch.setattr(T, "_TOQUE", 0.2)
    trava = _trava(tr)
    trava.write_text(conteudo)
    os.utime(trava, (time.time() - 50,) * 2)
    t0 = time.time()
    T.transcrever(str(tr["vid"]), CFG)
    assert time.time() - t0 < 10 and len(tr["chamadas"]) == 1


def test_dono_morto_com_cinco_esperando_so_um_transcreve(tr, tmp_path):
    """O dono da trava morre (kill) com 5 processos esperando: só UM deles transcreve, os outros usam o cache."""
    script = tmp_path / "trava_proc.py"
    script.write_text(f"""
import os, sys, time
sys.path.insert(0, {APP!r})
from pathlib import Path
from cortes_app import config, transcrever as T
config.CACHE = Path(sys.argv[1])
T._VELHA, T._TOQUE = 2.0, 0.2
T.suporta_hotwords = lambda: False
dorme, nome = float(sys.argv[3]), sys.argv[4]
def falso(*a, **k):
    print(nome, "TRANSCREVENDO", flush=True)
    time.sleep(dorme)
    return {{"duracao": 1, "segmentos": [{{"ini": 0, "fim": 1, "texto": nome}}], "palavras": []}}
T._transcrever_agora = falso
r = T.transcrever(sys.argv[2], {{"whisper_modelo": "small"}})
print(nome, "RESULTADO", r["segmentos"][0]["texto"], flush=True)
""", encoding="utf-8")
    base = [sys.executable, str(script), str(config.CACHE), str(tr["vid"])]
    dono = subprocess.Popen(base + ["30", "A"], stdout=subprocess.PIPE, text=True)
    t0 = time.time()
    while not list(config.CACHE.glob("*.transcrevendo")) and time.time() - t0 < 20:
        time.sleep(0.1)
    ws = [subprocess.Popen(base + ["1", f"W{i}"], stdout=subprocess.PIPE, text=True) for i in range(5)]
    time.sleep(0.5)
    dono.kill()
    dono.wait()
    saidas = [w.communicate(timeout=60)[0] for w in ws]
    assert sum(s.count("TRANSCREVENDO") for s in saidas) == 1, saidas
    assert all("RESULTADO" in s for s in saidas), saidas
