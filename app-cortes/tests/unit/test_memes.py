"""memes (sem FFmpeg): link morto x falha passageira, fila de downloads (corrida, edição durante o download),
arquivo preso no Windows, limpeza de sobras/lixeira e o estado.json (backup, cópias estragadas)."""
import os
import threading
import time
from pathlib import Path

import pytest

from cortes_app import memes

MORTOS = {
    "ERROR: [youtube] abc: Video unavailable. This video has been removed by the uploader": True,
    "ERROR: [youtube] abc: Private video. Sign in if you've been granted access to this video": True,
    "ERROR: [youtube] abc: Video unavailable. This video is no longer available because the YouTube account "
    "associated with this video has been terminated.": True,
    "ERROR: [youtube] abc: This video is unavailable": True,
    "ERROR: [youtube] dQw4w9WgXcQ: Video unavailable": True,
    "ERROR: [youtube] abc: This video has been removed for violating YouTube's Terms of Service": True,
    "ERROR: [youtube] abc: Video unavailable. This video contains content from SME, who has blocked it on "
    "copyright grounds": True,
    "ERROR: [generic] Unable to download webpage: HTTP Error 404: Not Found": True,
    "ERROR: [generic] Unable to download webpage: HTTP Error 410: Gone": True,
    "ERROR: [youtube] abc: Private video. Sign in if you've been granted access to this video. Use "
    "--cookies-from-browser or --cookies for the authentication.": True,
    "ERROR: [youtube] abc: Video unavailable. Este vídeo não está mais disponível porque a conta do YouTube "
    "associada a ele foi encerrada.": True,
    "ERROR: [youtube] abc: Vídeo indisponível. Este vídeo é privado.": True,
    "ERROR: unable to download video data: HTTP Error 404: Not Found": False,
    "ERROR: unable to download video data: HTTP Error 503: Service Unavailable": False,
    "ERROR: [youtube] abc: Video unavailable. This content isn't available, try again later.": False,
    "ERROR: [youtube] abc: The read operation timed out": False,
    "ERROR: unable to download webpage: HTTP Error 429: Too Many Requests": False,
    "ERROR: unable to download video data: HTTP Error 500: Internal Server Error": False,
    "ERROR: [youtube] abc: Requested format is not available. Use --list-formats": False,
    "ERROR: [youtube] abc: The channel is not currently live": False,
    "ERROR: [youtube] abc: This live event will begin in a few moments.": False,
    "ERROR: [instagram] abc: Requested content is not available, rate-limit reached or login required": False,
    "tempo esgotado": False,
}


@pytest.mark.parametrize("texto,morto", list(MORTOS.items()), ids=[t[:50] for t in MORTOS])
def test_link_morto(texto, morto):
    assert memes._link_morto(texto) is morto


@pytest.fixture
def mem(app_isolado, monkeypatch):
    monkeypatch.setattr(memes, "_tentativas_login", lambda *a: [[]])
    return app_isolado


def esperar_fila(lim=15):
    t0 = time.time()
    while memes.estado_fila()["ativa"] and time.time() - t0 < lim:
        time.sleep(0.05)
    return not memes.estado_fila()["ativa"]


@pytest.mark.parametrize("msg,motivo", [
    ("ERROR: unable to download video data: HTTP Error 503: Service Unavailable", "outro"),
    ("ERROR: unable to download video data: HTTP Error 404: Not Found", "outro"),
    ("ERROR: [youtube] abc: Video unavailable. This video is no longer available because the YouTube account "
     "associated with this video has been terminated.", "morto"),
    ("ERROR: [youtube] abc: Sign in to confirm you're not a bot", "login"),
])
def test_baixar_trecho_motivos(mem, monkeypatch, tmp_path, msg, motivo):
    monkeypatch.setattr(memes, "_rodar_yt", lambda args, timeout=240: (1, msg))
    with pytest.raises(memes.ErroDownload) as e:
        memes.baixar_trecho("https://youtu.be/abcdefghijk", 0, 3, "som", tmp_path)
    assert e.value.motivo == motivo


def test_privado_com_dica_de_cookies_e_morto_sem_tentar_login(mem, monkeypatch, tmp_path):
    tent = []
    monkeypatch.setattr(memes, "_tentativas_login", lambda *a: [[], ["--cookies-from-browser", "edge"]])
    monkeypatch.setattr(memes, "_rodar_yt", lambda args, timeout=240: tent.append(1) or (
        1, "ERROR: [youtube] abc: Private video. Sign in if you've been granted access to this video. Use "
           "--cookies-from-browser or --cookies for the authentication."))
    with pytest.raises(memes.ErroDownload) as e:
        memes.baixar_trecho("https://youtu.be/abcdefghijk", 0, 2, "som", tmp_path)
    assert e.value.motivo == "morto" and len(tent) == 1


def test_503_nao_troca_o_link(mem, monkeypatch):
    monkeypatch.setattr(memes, "_rodar_yt", lambda args, timeout=240: (
        1, "ERROR: unable to download video data: HTTP Error 503: Service Unavailable"))
    buscou = []
    monkeypatch.setattr(memes, "buscar_substituto", lambda b, excluir="": buscou.append(b) or {
        "url": "https://www.youtube.com/watch?v=OUTRO12345", "titulo": "x", "duracao": 3})
    m = memes.novo_por_link({"url": "https://www.youtube.com/watch?v=abcdefghijk", "tipo": "som", "nome": "teste"})
    memes._mudar(m["id"], busca="teste meme")
    assert esperar_fila(20)
    e = memes._ler_estado()["memes"][m["id"]]
    assert not buscou and not e.get("trocado") and e["url"].endswith("abcdefghijk")
    assert "internet" in (e.get("erro") or "")


def test_timeout_do_ytdlp_mata_a_arvore(mem, yt_falso, tmp_path):
    psutil = pytest.importorskip("psutil")
    marca = tmp_path / "filho.pid"
    yt_falso("import subprocess, sys, time\n"
             "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
             f"open({str(marca)!r}, 'w').write(str(p.pid))\n"
             "time.sleep(60)\n")
    t0 = time.time()
    cod, txt = memes._rodar_yt(["--", "https://www.youtube.com/watch?v=abcdefghijk"], timeout=3)
    time.sleep(0.5)
    pid = int(marca.read_text()) if marca.exists() else 0
    vivo = bool(pid) and psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    assert txt == "tempo esgotado" and time.time() - t0 < 15
    assert pid and not vivo, "o processo filho (ffmpeg) também morre"


# ---------------------------------------------------------------- fila
def test_thread_da_fila_termina_e_recomeca(mem, monkeypatch):
    feitos = []
    monkeypatch.setattr(memes, "processar", lambda mid: feitos.append(mid) or True)
    memes.enfileirar(["a1"])
    t0 = time.time()
    while (memes._thread is not None or memes.estado_fila()["ativa"]) and time.time() - t0 < 5:
        time.sleep(0.05)
    assert feitos == ["a1"] and memes._thread is None
    memes.enfileirar(["a2"])
    t0 = time.time()
    while "a2" not in feitos and time.time() - t0 < 5:
        time.sleep(0.05)
    assert "a2" in feitos


def test_corrida_enfileirar_quando_a_thread_termina(mem, monkeypatch):
    """enfileirar no instante exato em que a thread decidiu terminar (soltando a trava): o meme não fica preso."""
    feitos = []
    monkeypatch.setattr(memes, "processar", lambda mid: feitos.append(mid) or True)

    class TravaGancho:
        def __init__(self):
            self.t = threading.Lock()
            self.disparar = False

        def __enter__(self):
            self.t.acquire()

        def __exit__(self, *a):
            self.t.release()
            if self.disparar and threading.current_thread().name == "memes-downloads":
                self.disparar = False
                h = threading.Thread(target=memes.enfileirar, args=(["corrida"],))
                h.start()
                h.join()

    g = TravaGancho()
    monkeypatch.setattr(memes, "_trava_fila", g)
    orig_wait = memes._acordar.wait
    estado = {"feito": False}

    def wait(timeout=None):
        r = orig_wait(timeout)
        if not r and not estado["feito"]:
            estado["feito"] = True
            g.disparar = True
        return r
    monkeypatch.setattr(memes._acordar, "wait", wait)
    memes.enfileirar(["b1"])
    t0 = time.time()
    while "corrida" not in feitos and time.time() - t0 < 5:
        time.sleep(0.05)
    assert "corrida" in feitos, f"meme preso na fila ({list(memes._fila)})"


@pytest.fixture
def download_falso(mem, monkeypatch):
    chamadas = []

    def bt(url, ini, fim, tipo, destino):
        chamadas.append((ini, fim))
        time.sleep(1.0)
        p = destino / "bruto.m4a"
        p.write_bytes(b"x")
        return p

    def pad(entrada, saida, tipo, inicio, dur):
        Path(saida).write_bytes(b"pronto")
        return {"duracao": dur, "tipo": tipo}
    monkeypatch.setattr(memes, "baixar_trecho", bt)
    monkeypatch.setattr(memes, "padronizar", pad)
    return chamadas


def test_editar_durante_o_download_refaz(download_falso):
    m = memes.novo_por_link({"url": "https://youtu.be/abcdefgh", "tipo": "som", "inicio": 0, "fim": 3, "nome": "ed"})
    time.sleep(0.4)
    memes.editar(m["id"], {"inicio": 1, "fim": 4})
    time.sleep(0.2)
    f = memes.estado_fila()
    assert f["erros"] == 0 and f["total"] == 1, f"progresso durante o refazer: {f}"
    assert esperar_fila()
    b = memes._base(m["id"])
    assert download_falso == [(0.0, 3.0), (1.0, 4.0)]
    assert b.get("arquivo") and not b.get("erro") and b["inicio"] == 1.0


# ---------------------------------------------------------------- arquivo preso no Windows
def test_trocar_preso(mem, monkeypatch, tmp_path):
    real = os.replace
    n = {"n": 0}

    def preso_2x(a, b):
        if n["n"] < 2:
            n["n"] += 1
            raise PermissionError(32, "O arquivo já está sendo usado por outro processo")
        return real(a, b)
    x, y = tmp_path / "x.txt", tmp_path / "y.txt"
    x.write_text("1")
    monkeypatch.setattr(memes.os, "replace", preso_2x)
    memes._trocar(x, y)
    assert y.exists() and not x.exists() and n["n"] == 2
    monkeypatch.setattr(memes.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError(32, "em uso")))
    x.write_text("1")
    with pytest.raises(memes.ArquivoPreso) as e:
        memes._trocar(x, y)
    assert "Windows" in str(e.value) and "tente de novo" in str(e.value)


# ---------------------------------------------------------------- sobras, lixeira e estado.json
def _meme_com_arquivo(mid="p_meme0"):
    memes.pasta_arquivos().mkdir(parents=True, exist_ok=True)
    (memes.pasta_arquivos() / f"{mid}.m4a").write_bytes(b"x")
    memes._mudar(mid, proprio=True, origem="link", nome=mid, url="https://x.y/z", tipo="som", inicio=0, fim=2,
                 status="aprovado", arquivo=f"{mid}.m4a")
    return memes.pasta_arquivos() / f"{mid}.m4a"


def test_limpar_sobras(mem):
    usado = _meme_com_arquivo()
    tmpd = memes.pasta() / "tmp"
    tmpd.mkdir(parents=True, exist_ok=True)
    memes.pasta_originais().mkdir(parents=True, exist_ok=True)
    velho = time.time() - 7200
    sobras = [tmpd / "envio_abc.mp4", tmpd / "exportar_abc.zip", memes.pasta() / "estado.abc123.parcial",
              memes.pasta_arquivos() / "p_x.parcial.m4a"]
    for p in sobras:
        p.write_text("x")
        os.utime(p, (velho, velho))
    (tmpd / "p_trab").mkdir()
    (tmpd / "p_trab" / "bruto.m4a").write_text("x")
    os.utime(tmpd / "p_trab", (velho, velho))
    novo = tmpd / "envio_novo.mp4"
    novo.write_text("x")
    orfao = memes.pasta_arquivos() / "p_orfao.m4a"
    orfao.write_text("x")
    os.utime(orfao, (velho, velho))
    orfao2 = memes.pasta_originais() / "p_orfao.wav"
    orfao2.write_text("x")
    os.utime(orfao2, (velho, velho))
    os.utime(usado, (velho, velho))
    n = memes.limpar_sobras()
    assert not orfao.exists() and any(p.name.endswith("_p_orfao.m4a") for p in memes.pasta_lixeira().iterdir())
    assert orfao2.exists(), "originais/ (o que a usuária enviou) nunca é mexido automaticamente"
    assert usado.exists() and novo.exists() and memes._arq_estado().exists()
    assert n - 1 == 5 and not any(p.exists() for p in sobras) and not (tmpd / "p_trab").exists()


def test_lixeira_prazos_e_limite_de_orfaos(mem):
    _meme_com_arquivo()
    o45 = memes.pasta_arquivos() / "p_antigo45.mp4"
    o45.write_text("x")
    os.utime(o45, (time.time() - 45 * 86400,) * 2)
    memes.limpar_sobras()
    assert any(p.name.endswith("_p_antigo45.mp4") for p in memes.pasta_lixeira().iterdir()), \
        "órfão antigo fica na lixeira (o prazo conta da entrada nela)"
    lx = memes.pasta_lixeira() / "20200101-000000_velho.m4a"
    lx.write_text("x")
    os.utime(lx, (time.time() - 31 * 86400,) * 2)
    memes.limpar_sobras()
    assert not lx.exists() and any(memes.pasta_lixeira().iterdir())
    velho = time.time() - 7200
    falsos = []
    for i in range(30):
        f = memes.pasta_arquivos() / f"p_semdono{i}.m4a"
        f.write_text("x")
        os.utime(f, (velho, velho))
        falsos.append(f)
    memes.limpar_sobras()
    assert all(f.exists() for f in falsos), "mais de 20% sem dono: a limpeza é pulada"


def test_estado_leitura_presa_uma_vez(mem, monkeypatch):
    _meme_com_arquivo("p_meme0")
    _meme_com_arquivo("p_meme1")
    n_antes = len(memes._ler_estado()["memes"])
    orig = Path.read_text
    falhou = {"n": 0}

    def rt(self, *a, **k):
        if self.name == "estado.json" and not falhou["n"]:
            falhou["n"] = 1
            raise PermissionError(13, "WinError 32")
        return orig(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", rt)
    memes._mudar("p_meme0", tags=["risada"])
    monkeypatch.setattr(Path, "read_text", orig)
    assert len(memes._ler_estado()["memes"]) == n_antes
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: (_ for _ in ()).throw(PermissionError(13, "x"))
                        if self.name == "estado.json" else orig(self, *a, **k))
    with pytest.raises(memes.ArquivoPreso):
        memes._mudar("p_meme0", tags=["choque"])
    monkeypatch.setattr(Path, "read_text", orig)
    assert len(memes._ler_estado()["memes"]) == n_antes
    assert memes._arq_bak().exists() and memes._validar_estado(memes._arq_bak().read_text())


def test_estado_estragado_usa_bak_e_guarda_copias(mem):
    for i in range(3):
        _meme_com_arquivo(f"p_meme{i}")
    memes._mudar("p_meme1", tags=["risada"])
    n_antes = len(memes._ler_estado()["memes"])
    bom = memes._arq_estado().read_text()
    memes._arq_estado().write_text(bom[: len(bom) // 2])            # queda de energia no meio da gravação
    est = memes._ler_estado()
    assert len(est["memes"]) >= n_antes - 1 and list(memes.pasta().glob("estado.corrompido.*.json"))
    for k in range(8):
        (memes.pasta() / f"estado.corrompido.2026010{k}-000000.json").write_text(f"lixo{k}")
    memes._arq_estado().write_text(bom[: len(bom) // 3])
    memes._ler_estado()
    cops = sorted(p.name for p in memes.pasta().glob("estado.corrompido.*.json"))
    assert len(cops) == 5 and "estado.corrompido.20260100-000000.json" not in cops


def test_estado_estragado_sem_bak_nao_grava_por_cima(mem):
    usado = _meme_com_arquivo()
    memes._arq_estado().write_text("{")
    memes._arq_bak().unlink(missing_ok=True)
    with pytest.raises(memes.EstadoEstragado) as e:
        memes._mudar("p_meme0", tags=["x"])
    assert "estragou" in str(e.value)
    assert memes._arq_estado().read_text() == "{"
    assert memes.aprovados() == [], "o render não cai: lista vazia"
    memes.limpar_sobras()
    assert usado.exists(), "limpeza com estado estragado não mexe nos arquivos"


def test_estado_vazio_queda_de_energia(mem):
    _meme_com_arquivo("p_meme0")
    _meme_com_arquivo("p_meme1")
    memes._mudar("p_meme1", tags=["risada"])
    memes._arq_estado().write_text("")
    assert len(memes._ler_estado()["memes"]) >= 1


def test_exportar_apaga_zip_pela_metade(mem, monkeypatch, tmp_path):
    import zipfile
    _meme_com_arquivo()
    monkeypatch.setattr(zipfile.ZipFile, "write", lambda self, *a, **k: (_ for _ in ()).throw(ValueError("x")))
    d = tmp_path / "z.zip"
    with pytest.raises(ValueError):
        memes.exportar(d)
    assert not d.exists()


def test_salvar_upload_limite_por_bloco(mem):
    import asyncio
    from fastapi import HTTPException
    from cortes_app import memes_api

    class Falso:
        filename, size = "x.mp4", None

        def __init__(self):
            self.lidos = 0

        async def read(self, n):
            self.lidos += 1
            return b"x" * (512 * 1024) if self.lidos < 100 else b""

        async def close(self):
            pass
    fa = Falso()
    with pytest.raises(HTTPException) as e:
        asyncio.run(memes_api._salvar_upload(fa, 1024 * 1024, ".mp4"))
    assert e.value.status_code == 413 and fa.lidos == 3
    assert not list((memes.pasta() / "tmp").glob("envio_*"))


@pytest.mark.parametrize("mid,ok", [("p_abc", True), ("abc-1_2", True), ("../x", False), ("a.b", False),
                                    ("", False), ("x" * 65, False), ("a\\b", False)])
def test_id_valido(mid, ok):
    assert memes.id_valido(mid) is ok


def test_validar_trecho():
    memes.validar_trecho(0, 3)
    for ini, fim in ((3, 2), (0, memes.MAX_TRECHO + 1)):
        with pytest.raises(ValueError):
            memes.validar_trecho(ini, fim)


def test_lista_do_repositorio_so_tem_links():
    """O GitHub é público: a lista traz só links, trechos e etiquetas (nada de arquivo de mídia)."""
    import json
    lista = json.loads((Path(memes.__file__).resolve().parent.parent / "memes" / "lista.json").read_text("utf-8"))
    assert lista["memes"]
    for m in lista["memes"]:
        assert m["url"].startswith("https://") and m["tipo"] in memes.TIPOS
        assert set(m.get("tags") or []) <= set(memes.ETIQUETAS)
    pasta = Path(memes.__file__).resolve().parent.parent / "memes"
    assert not [p for p in pasta.rglob("*") if p.suffix.lower() in {".mp4", ".m4a", ".mp3", ".png", ".jpg", ".wav"}]

