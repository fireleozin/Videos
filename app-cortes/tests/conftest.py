"""Bateria fixa de testes do Estúdio de Cortes (G4).

Rodar a partir de app-cortes/:
    pytest -m "rapido or api or midia" -q        o que roda no CI a cada push (Linux) e na versão (Windows)
    pytest -m lento -q                            Whisper "tiny" de verdade e render final (precisa do modelo)
    pytest -m windows -q                          só no Windows (arquivo preso de verdade, pastas com acento etc.)

Marcadores (pyproject.toml): rapido (unit/), api (api/), midia (midia/, precisa do FFmpeg), lento (lento/),
windows (windows/), rede (internet de verdade: NUNCA roda no CI; só com CORTES_TESTE_REDE=1).

Regra 0: nada no C: do PC da usuária. Os temporários dos testes ficam em app-cortes/dados/tmp_testes (no D:),
nunca no TEMP do Windows, e nenhum teste usa a pasta dados/ de verdade do app (fixture app_isolado).
Nenhum teste usa mídia real nem dados pessoais: os vídeos são gerados pelo FFmpeg (lavfi) na hora.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

APP = Path(__file__).resolve().parent.parent
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

# ---------------------------------------------------------------- pastas da sessão (antes de importar o app)
RAIZ = Path(os.environ.get("CORTES_TESTE_TMP") or (APP / "dados" / "tmp_testes")).resolve()
SESSAO = RAIZ / f"sessao_{os.getpid()}"
if RAIZ.is_dir():                              # sobras de uma execução interrompida (mais de 6 h)
    for _velha in RAIZ.iterdir():
        try:
            if time.time() - _velha.stat().st_mtime > 6 * 3600:
                shutil.rmtree(_velha, ignore_errors=True)
        except OSError:
            pass
shutil.rmtree(SESSAO, ignore_errors=True)
(SESSAO / "dados" / "tmp").mkdir(parents=True, exist_ok=True)
for _v in ("TMP", "TEMP", "TMPDIR"):          # subprocessos (ffmpeg, yt-dlp falso) também gravam aqui
    os.environ[_v] = str(SESSAO / "dados" / "tmp")
import tempfile  # noqa: E402
tempfile.tempdir = str(SESSAO / "dados" / "tmp")
os.environ.setdefault("PYTHONUTF8", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

from cortes_app import config  # noqa: E402

# o servidor grava o TEMP em config.DADOS/tmp na importação: aponta para a sessão ANTES de qualquer teste importá-lo
config.DADOS = SESSAO / "dados"
config.LOTES = config.DADOS / "lotes"
config.CACHE = config.DADOS / "cache"
config.MODELOS = config.DADOS / "modelos"
config.MARCA = config.DADOS / "marca"
config.CONFIG_FILE = config.DADOS / "config.json"
if config.REGRAS.exists():
    shutil.copy2(config.REGRAS, SESSAO / "regras.md")
config.REGRAS = SESSAO / "regras.md"

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
WINDOWS = os.name == "nt"
PASTAS_MARCADOR = {"unit": "rapido", "api": "api", "midia": "midia", "lento": "lento", "windows": "windows"}


# ---------------------------------------------------------------- configuração do pytest
@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    if not config.option.basetemp:
        config.option.basetemp = str(RAIZ / f"pytest_{os.getpid()}")


def pytest_unconfigure(config):
    shutil.rmtree(SESSAO, ignore_errors=True)
    bt = Path(str(config.option.basetemp or ""))
    if bt.name.startswith("pytest_") and bt.parent == RAIZ:
        shutil.rmtree(bt, ignore_errors=True)


def pytest_collection_modifyitems(config, items):
    rede = os.environ.get("CORTES_TESTE_REDE") == "1"
    for item in items:
        try:
            partes = Path(str(item.path)).resolve().relative_to(APP / "tests").parts
        except ValueError:
            partes = ()
        marcador = PASTAS_MARCADOR.get(partes[0]) if len(partes) > 1 else None
        if marcador and not item.get_closest_marker(marcador):
            item.add_marker(getattr(pytest.mark, marcador))
        if item.get_closest_marker("rede") and not rede:
            item.add_marker(pytest.mark.skip(reason="usa a internet de verdade (CORTES_TESTE_REDE=1 para rodar)"))
        if item.get_closest_marker("windows") and not WINDOWS:
            item.add_marker(pytest.mark.skip(reason="só no Windows"))
        if (item.get_closest_marker("midia") or item.get_closest_marker("lento")) and not (FFMPEG and FFPROBE):
            item.add_marker(pytest.mark.skip(reason="FFmpeg/ffprobe não encontrados no PATH"))


# ---------------------------------------------------------------- sem internet nos testes
_connect_orig = socket.socket.connect
_connect_ex_orig = socket.socket.connect_ex


def _local(endereco) -> bool:
    if not isinstance(endereco, tuple):          # socket de arquivo (AF_UNIX)
        return True
    host = str(endereco[0])
    return host in ("127.0.0.1", "::1", "localhost", "0.0.0.0") or host.startswith("127.")


@pytest.fixture(autouse=True)
def rede_bloqueada(request, monkeypatch):
    """Nenhum teste fala com a internet (só 127.0.0.1), a não ser os marcados com `rede`."""
    if request.node.get_closest_marker("rede"):
        yield
        return

    def connect(self, endereco):
        if not _local(endereco):
            raise ConnectionRefusedError(f"teste sem internet: conexão para {endereco!r} bloqueada")
        return _connect_orig(self, endereco)

    def connect_ex(self, endereco):
        if not _local(endereco):
            return 111
        return _connect_ex_orig(self, endereco)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    yield


# ---------------------------------------------------------------- app isolado
CONFIG_PC_ANTIGO = {"canais": [{"id": "danilo", "nome": "Danilo (motorista de app)"}], "canal_padrao": "danilo"}


@pytest.fixture
def app_isolado(tmp_path, monkeypatch):
    """Pastas do app (dados, lotes, cache, marca, config.json, memes, clima, referências) num tmp só deste teste.
    Também zera o estado em memória do clima e acelera a fila de memes (que termina sozinha no fim do teste)."""
    from cortes_app import atualizacao, clima, memes, referencias

    d = tmp_path / "dados"
    (d / "tmp").mkdir(parents=True)
    ns = SimpleNamespace(dados=d, lotes=d / "lotes", cache=d / "cache", marca=d / "marca",
                         config_file=d / "config.json", modelos=d / "modelos", raiz=tmp_path)
    monkeypatch.setattr(config, "DADOS", d)
    monkeypatch.setattr(config, "LOTES", ns.lotes)
    monkeypatch.setattr(config, "CACHE", ns.cache)
    monkeypatch.setattr(config, "MODELOS", ns.modelos)
    monkeypatch.setattr(config, "MARCA", ns.marca)
    monkeypatch.setattr(config, "CONFIG_FILE", ns.config_file)
    regras = tmp_path / "regras.md"                 # o PUT /api/regras nunca mexe no regras.md de verdade
    if config.REGRAS.exists():
        shutil.copy2(config.REGRAS, regras)
    monkeypatch.setattr(config, "REGRAS", regras)
    monkeypatch.setattr(clima, "CACHE", d / "clima.json")
    monkeypatch.setattr(referencias, "PASTA", d / "referencias")
    monkeypatch.setattr(atualizacao, "ARQ_RESULTADO", d / "ultima_atualizacao.json")
    if "cortes_app.servidor" in sys.modules:
        srv = sys.modules["cortes_app.servidor"]
        monkeypatch.setattr(srv, "_TMP", d / "tmp")
        monkeypatch.setattr(srv, "_DL_ARQ", d / "downloads" / "downloads.json")
    clima._ultima_falha.clear()
    clima._cidades_memoria.clear()
    clima._cidades_falha[0] = 0.0
    monkeypatch.setattr(memes, "ESPERA_FILA", 0.2)
    monkeypatch.setattr(memes, "PAUSA", 0.0)
    from cortes_app import transcrever

    def sem_whisper(nome, threads):
        raise RuntimeError("teste sem Whisper de verdade: grave a transcrição no cache (lote_sintetico) "
                           "ou use os testes lentos")
    monkeypatch.setattr(transcrever, "_carregar_modelo", sem_whisper)
    config.garantir_pastas()
    # 1.7.2: a bateria antiga roda como o PC da dona/do Danilo depois da atualização (config antiga com o canal
    # "danilo", migrada na 1ª leitura), para provar que nada mudou para eles. Instalação nova (neutra): os testes
    # apagam este config.json (ver test_172_canais_neutros.py, fixture "limpo").
    ns.config_file.write_text(json.dumps(CONFIG_PC_ANTIGO, ensure_ascii=False), encoding="utf-8")
    yield ns
    memes.parar_fila()
    memes._acordar.set()
    t0 = time.time()
    while memes.estado_fila()["ativa"] or (memes._thread is not None and memes._thread.is_alive()):
        if time.time() - t0 > 15:
            break
        time.sleep(0.05)
    clima._ultima_falha.clear()
    clima._cidades_memoria.clear()
    clima._cidades_falha[0] = 0.0


@pytest.fixture
def cliente(app_isolado):
    """TestClient do servidor (como a interface: 127.0.0.1 e Origin do próprio app)."""
    from fastapi.testclient import TestClient
    from cortes_app import servidor
    with TestClient(servidor.app, base_url="http://127.0.0.1:8765",
                    headers={"Origin": "http://127.0.0.1:8765"}) as c:
        yield c


# ---------------------------------------------------------------- vídeos sintéticos (FFmpeg lavfi)
_TIPOS = {
    # tipo: (args de entrada, args de saída)
    "deitado": (["-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d={d}", "-f", "lavfi", "-i", "sine=f=220:d={d}"],
                ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]),
    "em_pe": (["-f", "lavfi", "-i", "testsrc2=s=360x640:r=30:d={d}", "-f", "lavfi", "-i", "sine=f=300:d={d}"],
              ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]),
    "sem_audio": (["-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d={d}"],
                  ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]),
    "preto": (["-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d={d}", "-f", "lavfi", "-i", "sine=f=440:d={d}"],
              ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]),
    "fps60": (["-f", "lavfi", "-i", "testsrc2=s=640x360:r=60:d={d}", "-f", "lavfi", "-i", "sine=f=250:d={d}"],
              ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]),
    # a cor vai também no quadro (setparams): do FFmpeg 8 em diante, -color_trc na saída não vale para quadro sem etiqueta
    "hevc10_pq": (["-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d={d},setparams=color_primaries=bt2020:"
                   "color_trc=smpte2084:colorspace=bt2020nc", "-f", "lavfi", "-i", "sine=f=330:d={d}"],
                  ["-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=error",
                   "-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc", "smpte2084",
                   "-colorspace", "bt2020nc", "-tag:v", "hvc1", "-c:a", "aac", "-shortest"]),
    # 1.6.1 (H1d): celular em HDR de verdade (cena SDR convertida para HLG/PQ BT.2020 10 bits pelo zscale): fundo azul
    # (cor saturada: o "lavado" aparece na saturação) com um quadrado de testsrc2 andando no topo (movimento)
    "hlg": (["-f", "lavfi", "-i", "color=c=0x2060C0:s=640x360:r=30:d={d}", "-f", "lavfi",
             "-i", "testsrc2=s=120x90:r=30:d={d}", "-f", "lavfi", "-i", "sine=f=330:d={d}"],
            ["-filter_complex", "[0:v][1:v]overlay=x='mod(t*150,520)':y=0:shortest=1,zscale=tin=bt709:min=bt709:"
             "pin=bt709:rin=tv:t=arib-std-b67:p=bt2020:m=bt2020nc:r=tv:npl=203,format=yuv420p10le[v]",
             "-map", "[v]", "-map", "2:a", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=error",
             "-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67",
             "-colorspace", "bt2020nc", "-tag:v", "hvc1", "-c:a", "aac", "-shortest"]),
    "pq": (["-f", "lavfi", "-i", "color=c=0x2060C0:s=640x360:r=30:d={d}", "-f", "lavfi",
            "-i", "testsrc2=s=120x90:r=30:d={d}", "-f", "lavfi", "-i", "sine=f=330:d={d}"],
           ["-filter_complex", "[0:v][1:v]overlay=x='mod(t*150,520)':y=0:shortest=1,zscale=tin=bt709:min=bt709:"
            "pin=bt709:rin=tv:t=smpte2084:p=bt2020:m=bt2020nc:r=tv:npl=203,format=yuv420p10le[v]",
            "-map", "[v]", "-map", "2:a", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=error",
            "-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc", "smpte2084",
            "-colorspace", "bt2020nc", "-tag:v", "hvc1", "-c:a", "aac", "-shortest"]),
    "fala": (["-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d={d}", "-f", "lavfi",
              "-i", "flite=text='hello my friend. today I made three hundred on the road. what a day. "
                    "the traffic was crazy but the passengers were nice. tomorrow I will work again. "
                    "thank you for the ride, see you soon':voice=slt"],
             ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
              "-af", "aloop=loop=-1:size=96000,aresample=44100", "-t", "{d}"]),     # a fala se repete até o fim
}


def _ff(args, **kw):
    return subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y"] + args, check=True, capture_output=True,
                          timeout=180, **kw)


def ffprobe_json(caminho) -> dict:
    r = subprocess.run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                        str(caminho)], capture_output=True, check=True, timeout=60)
    return json.loads(r.stdout)


@pytest.fixture(scope="session")
def _videos_base():
    pasta = SESSAO / "videos_base"
    pasta.mkdir(parents=True, exist_ok=True)
    return {"pasta": pasta, "feitos": {}, "trava": threading.Lock()}


@pytest.fixture
def video_sintetico(_videos_base, tmp_path):
    """Fábrica: video_sintetico(tipo="deitado", nome=None, pasta=None, dur=4.0) -> Path.

    Tipos: deitado (16:9), em_pe (9:16), sem_audio, preto, fps60, hevc10_pq (HEVC 10 bits BT.2020 PQ = celular em
    HDR), rotacao90 (deitado com rotação 90° = celular em pé), fala (voz sintética do flite, para o Whisper).
    nome pode ser "GH010580.MP4"; pasta pode ter espaço e acento. O vídeo base é gerado uma vez por sessão e
    copiado para cada pedido (rápido)."""
    if not FFMPEG:
        pytest.skip("FFmpeg não encontrado")

    def fazer(tipo: str = "deitado", nome: str | None = None, pasta: Path | None = None, dur: float = 4.0) -> Path:
        chave = (tipo, float(dur))
        with _videos_base["trava"]:
            base = _videos_base["feitos"].get(chave)
            if base is None or not base.exists():
                base = _videos_base["pasta"] / f"{tipo}_{dur:g}.mp4"
                try:
                    if tipo == "rotacao90":
                        plano = fazer_base("deitado", dur)
                        try:
                            _ff(["-display_rotation", "90", "-i", str(plano), "-c", "copy", str(base)])
                        except subprocess.CalledProcessError:      # FFmpeg < 6
                            _ff(["-i", str(plano), "-c", "copy", "-metadata:s:v:0", "rotate=90", str(base)])
                    else:
                        base = fazer_base(tipo, dur)
                except subprocess.CalledProcessError as e:
                    pytest.skip(f"este FFmpeg não gera o vídeo '{tipo}': {e.stderr.decode(errors='replace')[-200:]}")
                _videos_base["feitos"][chave] = base
        destino = Path(pasta) if pasta else tmp_path / "videos"
        destino.mkdir(parents=True, exist_ok=True)
        alvo = destino / (nome or f"{tipo}.mp4")
        shutil.copy2(base, alvo)
        return alvo

    def fazer_base(tipo, dur):
        entrada, saida = _TIPOS[tipo]
        arq = _videos_base["pasta"] / f"{tipo}_{dur:g}.mp4"
        if not arq.exists():
            _ff([a.replace("{d}", f"{dur:g}") for a in entrada] + [a.replace("{d}", f"{dur:g}") for a in saida]
                + [str(arq)])
        return arq

    return fazer


# ---------------------------------------------------------------- transcrição falsa (sem Whisper)
def _palavras(ini, fim, n, txt="palavra"):
    p, t, d = [], ini, (fim - ini) / max(n, 1)
    for k in range(n):
        p.append([round(t, 2), round(t + d * 0.9, 2), f"{txt}{k}" + ("!" if k % 4 == 3 else ""), 0.9])
        t += d
    return p


@pytest.fixture
def transcricao_falsa():
    """Fábrica: transcricao_falsa(ini, fim, n_palavras, txt="palavra", duracao=0) -> dict no formato do Whisper
    do app ({duracao, segmentos:[{ini,fim,texto}], palavras:[[ini,fim,palavra,prob]]}). n=0 = vídeo sem fala."""
    def fazer(ini: float = 0.5, fim: float = 3.5, n: int = 8, txt: str = "palavra", duracao: float = 0.0) -> dict:
        pals = _palavras(ini, fim, n, txt) if n else []
        segs = [{"ini": pals[0][0], "fim": pals[-1][1], "texto": " ".join(w[2] for w in pals)}] if pals else []
        return {"duracao": duracao, "segmentos": segs, "palavras": pals}
    return fazer


def gravar_transcricao(caminho, tr: dict, modelo: str | None = None) -> None:
    """Põe a transcrição no cache do app (como se o Whisper já tivesse ouvido o vídeo)."""
    from cortes_app import transcrever
    modelo = modelo or config.carregar().get("whisper_modelo", "large-v3-turbo")
    config.CACHE.mkdir(parents=True, exist_ok=True)
    arq = config.CACHE / f"{transcrever._chave_cache(str(caminho), modelo)}.json"
    arq.write_text(json.dumps(tr, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- lote sintético
@pytest.fixture
def lote_sintetico(app_isolado, video_sintetico, transcricao_falsa):
    """Fábrica: lote_sintetico(nome="l1", n_videos=1, modo="cortes", cortes=None, tipo="deitado") ->
    SimpleNamespace(id, pasta, videos={V1: caminho}, transcricoes={V1: ...}). Grava lote.json, plano.json e status."""
    from cortes_app import pipeline

    def fazer(nome: str = "l1", n_videos: int = 1, modo: str = "cortes", cortes: list | None = None,
              tipo: str = "deitado", dur: float = 6.0):
        pasta = config.LOTES / nome
        (pasta / "entrada").mkdir(parents=True, exist_ok=True)
        (pasta / "prontos").mkdir(exist_ok=True)
        videos, trs = {}, {}
        for i in range(1, n_videos + 1):
            vid = f"V{i}"
            videos[vid] = str(video_sintetico(tipo, nome=f"GH01058{i}.MP4", pasta=pasta / "entrada", dur=dur))
            trs[vid] = transcricao_falsa(0.3, dur - 0.5, 12, duracao=dur)
            gravar_transcricao(videos[vid], trs[vid])
        dados = {"id": nome, "nome": "Lote de teste", "criado": time.time(), "modo": modo, "canal": "danilo",
                 "formato": "vertical", "opcoes": {"acesso_claude": "offline"}, "links": [], "arquivos": [],
                 "videos": [{"id": v, "nome": Path(c).name, "caminho": c, "duracao": dur} for v, c in videos.items()]}
        pipeline.gravar(nome, "lote.json", dados)
        if cortes is None:
            cortes = [{"id": f"C{k}", "aprovado": True, "titulo_gancho": f"Corte {k}",
                       "trechos": [{"video": "V1", "inicio": 0.0, "fim": min(dur, 4.0)}]} for k in range(1, 6)]
        pipeline.gravar(nome, "plano.json", {"modo": modo, "cortes": cortes})
        pipeline.status(nome, "revisao", 1.0, "Pronto para revisar")
        return SimpleNamespace(id=nome, pasta=pasta, videos=videos, transcricoes=trs, dados=dados)
    return fazer


# ---------------------------------------------------------------- yt-dlp e rede falsos
@pytest.fixture
def yt_falso(tmp_path, monkeypatch):
    """Fábrica: yt_falso(codigo_python) -> pasta com um pacote `yt_dlp` falso no PYTHONPATH (o app chama
    `python -m yt_dlp`). O código recebe sys.argv como o yt-dlp de verdade."""
    def fazer(codigo: str) -> Path:
        raiz = tmp_path / "yt_falso"
        (raiz / "yt_dlp").mkdir(parents=True, exist_ok=True)
        (raiz / "yt_dlp" / "__init__.py").write_text("", encoding="utf-8")
        (raiz / "yt_dlp" / "__main__.py").write_text(codigo, encoding="utf-8")
        antigo = os.environ.get("PYTHONPATH")
        monkeypatch.setenv("PYTHONPATH", str(raiz) + (os.pathsep + antigo if antigo else ""))
        return raiz
    return fazer


class RedeFalsa:
    """Substitui o `baixar(url, params)` do clima: responde com dados fixos, falha como sem internet ou demora."""

    def __init__(self):
        self.pedidos = []
        self.modo = "ok"            # ok | sem_rede | lento | estranho
        self.respostas = {}         # trecho da url -> dict
        self.demora = 0.0

    def __call__(self, url, params):
        import urllib.error
        self.pedidos.append((url, dict(params)))
        if self.demora:
            time.sleep(self.demora)
        if self.modo == "sem_rede":
            raise urllib.error.URLError("getaddrinfo failed (teste)")
        if self.modo == "estranho":
            return {"latitude": 1}
        for trecho, resp in self.respostas.items():
            if trecho in url:
                return json.loads(json.dumps(resp))
        raise urllib.error.URLError(f"rota falsa não configurada: {url}")


@pytest.fixture
def rede_falsa():
    return RedeFalsa()


# ---------------------------------------------------------------- servidor de verdade (uvicorn numa thread)
def porta_livre() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture
def servidor_real(app_isolado):
    """Sobe o servidor do app (uvicorn) numa porta livre de 127.0.0.1. Devolve SimpleNamespace(url, porta, app)."""
    import uvicorn
    from cortes_app import servidor
    porta = porta_livre()
    srv = uvicorn.Server(uvicorn.Config(servidor.app, host="127.0.0.1", port=porta, log_level="error",
                                        lifespan="off"))
    th = threading.Thread(target=srv.run, name="uvicorn-teste", daemon=True)
    th.start()
    t0 = time.time()
    while not srv.started:
        if time.time() - t0 > 20 or not th.is_alive():
            pytest.fail("o servidor de teste não subiu")
        time.sleep(0.05)
    yield SimpleNamespace(url=f"http://127.0.0.1:{porta}", porta=porta, app=servidor.app, servidor=srv)
    srv.should_exit = True
    th.join(10)


# ---------------------------------------------------------------- modelo Whisper tiny (lentos)
def pasta_modelos_teste() -> Path:
    """Onde fica o Whisper "tiny" dos testes lentos: CORTES_TESTE_MODELOS (CI: cache do GitHub) ou
    app-cortes/dados/modelos_teste (no PC: no D:, junto do app)."""
    return Path(os.environ.get("CORTES_TESTE_MODELOS") or (APP / "dados" / "modelos_teste"))
