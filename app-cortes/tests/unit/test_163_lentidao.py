"""1.6.3 (A5) Detector de lentidão do FFmpeg.

Caso real (Danilo): a montagem andava tão devagar que o vigia de "120 s parado" nunca disparava; só o teto
(120 s + 20x a duração) encerrava, depois de ~2 h, duas vezes. Agora, depois de 5 min de aquecimento, o ffmpeg que
anda abaixo de renderizar.VELOCIDADE_MIN (x do tempo real) é encerrado como trava (midia.Lento) e entra na memória
de travas do render. Tudo com relógio falso."""
import os
import stat
import sys
import time

import pytest

from cortes_app import midia
from cortes_app import renderizar as rend


class Relogio:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def relogio(monkeypatch):
    r = Relogio()
    monkeypatch.setattr(midia, "_agora", r)
    return r


def _vigia(relogio, vmin=0.05, aquec=300.0, parado=120.0, teto=None):
    return midia.Vigia([], parado=parado, teto=teto, velocidade_min=vmin, aquecimento=aquec, iniciar=False)


def _andar(v, relogio, segundos: float, vel: float, passo: float = 1.0):
    """Avança o relógio `segundos`, com o ffmpeg informando progresso a `vel` x do tempo real a cada `passo` s."""
    for _ in range(int(segundos / passo)):
        relogio.t += passo
        v.progresso(v.processado + vel * passo)


# ---------------------------------------------------------------- o vigia
def test_lento_so_depois_do_aquecimento(relogio):
    v = _vigia(relogio)
    _andar(v, relogio, 299, 0.01)
    assert v.checar() == "" and not v.lento, "antes de 5 min não mede a velocidade"
    _andar(v, relogio, 2, 0.01)
    motivo = v.checar()
    assert "lento demais" in motivo and v.lento


def test_rapido_o_bastante_segue(relogio):
    v = _vigia(relogio)
    _andar(v, relogio, 3600, 0.06)                # uma hora a 0,06x (mínimo 0,05x): segue
    assert v.checar() == ""


def test_comeco_lento_e_depois_normal_nao_e_lento(relogio):
    """Abrir o 4K e pular até o trecho pode levar minutos sem quase nada sair: a média geral fica baixa, mas os
    últimos 5 min já andam bem. Só encerra se as duas estiverem abaixo."""
    v = _vigia(relogio)
    _andar(v, relogio, 280, 0.001)
    _andar(v, relogio, 300, 0.08)
    geral, janela = v.velocidade(relogio.t)
    assert geral < 0.05 < janela
    assert v.checar() == ""


def test_queda_no_meio_pega_quando_a_media_tambem_cai(relogio):
    v = _vigia(relogio)
    _andar(v, relogio, 600, 0.2)                  # 10 min bem
    _andar(v, relogio, 600, 0.001)                # e de repente quase parado (mas ainda andando)
    assert v.checar() == "", "a média geral ainda está acima: espera"
    _andar(v, relogio, 1800, 0.001)
    assert "lento demais" in v.checar()


def test_parado_continua_valendo(relogio):
    v = _vigia(relogio)
    _andar(v, relogio, 60, 1.0)
    relogio.t += 121
    assert "sem avançar" in v.checar() and not v.lento


def test_sem_velocidade_min_nunca_acusa_lentidao(relogio):
    v = _vigia(relogio, vmin=None)
    _andar(v, relogio, 7200, 0.0001)
    assert v.checar() == ""


def test_caso_do_danilo_para_em_minutos_e_nao_em_horas(relogio):
    """Edição completa de 5 min a 0,01x: antes só o teto (120 + 20x300 = 6120 s, 1h42) parava; agora para logo
    depois do aquecimento."""
    dur = 300.0
    v = _vigia(relogio, vmin=rend.VELOCIDADE_MIN, teto=rend._tempo_limite(dur))
    gasto = 0
    while not v.checar():
        _andar(v, relogio, 2, 0.01, passo=2)
        gasto += 2
    assert v.lento and gasto <= midia.AQUECIMENTO_LENTO + 4 and gasto < rend._tempo_limite(dur) / 10


# ---------------------------------------------------------------- midia.rodar com um "ffmpeg" de mentira
FALSO = r'''import sys, time
passo, total, vel = float(sys.argv[-3]), float(sys.argv[-2]), float(sys.argv[-1])
t = 0.0
fim = time.monotonic() + total
while time.monotonic() < fim:
    t += vel * passo
    print(f"out_time_us={int(t * 1e6)}", flush=True)
    print("progress=continue", flush=True)
    time.sleep(passo)
print("progress=end", flush=True)
'''


@pytest.fixture
def ffmpeg_falso(tmp_path):
    script = tmp_path / "falso.py"
    script.write_text(FALSO, encoding="utf-8")
    exe = tmp_path / "ffmpeg_falso"
    exe.write_text(f"#!/bin/sh\nexec {sys.executable} {script} \"$@\"\n", encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    return str(exe)


@pytest.fixture
def relogio_rapido(monkeypatch):
    """1 s de verdade = 200 s no relógio do vigia (o vigia confere a cada 2 s de verdade = 400 s falsos)."""
    t0 = time.monotonic()
    monkeypatch.setattr(midia, "_agora", lambda: t0 + (time.monotonic() - t0) * 200.0)


@pytest.mark.skipif(os.name == "nt", reason="ffmpeg de mentira em shell")
def test_rodar_levanta_lento(ffmpeg_falso, relogio_rapido):
    # anda 0,05 s de vídeo a cada 0,1 s de verdade = 0,05 s a cada 20 s falsos: 0,0025x
    t0 = time.monotonic()
    with pytest.raises(midia.Lento, match="lento demais"):
        midia.rodar([ffmpeg_falso, "0.1", "20", "0.5"], parado=120.0, velocidade_min=0.02)
    assert time.monotonic() - t0 < 10


@pytest.mark.skipif(os.name == "nt", reason="ffmpeg de mentira em shell")
def test_rodar_sem_minimo_termina(ffmpeg_falso, relogio_rapido):
    midia.rodar([ffmpeg_falso, "0.1", "3", "0.5"], parado=120.0)          # mesmo lento, sem mínimo: termina


@pytest.mark.skipif(os.name == "nt", reason="ffmpeg de mentira em shell")
def test_rodar_gravando_o_final_nao_e_lento(ffmpeg_falso, relogio_rapido):
    """Perto do fim (+faststart) o ffmpeg para de informar progresso: nem "parado" nem lentidão valem."""
    # 0,0025x (seria lento), mas o tempo processado chega a duracao - 1,5 s logo no começo: não encerra
    midia.rodar([ffmpeg_falso, "0.1", "3", "0.5"], parado=120.0, duracao=1.6, velocidade_min=0.02)


# ---------------------------------------------------------------- memória de travas do render
@pytest.fixture
def travas(monkeypatch):
    monkeypatch.setattr(rend, "_aviso", lambda msg: None)
    rend.zerar_travas()
    rend._travas_do_item({})
    yield
    rend.zerar_travas()


def _bloco(k: int) -> list:
    return [midia.FFMPEG, "-y", "-hwaccel", "auto", "-i", "v.mp4", "-/filter_complex",
            f"filtro_bloco{k}.txt", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"bloco{k}.mkv"]


def test_executar_passa_o_minimo_e_lento_conta_como_trava(travas, monkeypatch, tmp_path):
    vistos = []

    def rodar(args, **kw):
        vistos.append(kw)
        raise midia.Lento("Tempo esgotado: ffmpeg estava lento demais (0.004x do tempo real)")
    monkeypatch.setattr(midia, "rodar", rodar)
    erros = []
    for k in range(6):
        try:
            rend._executar(_bloco(k), tmp_path, "intermediario", 300.0)
        except RuntimeError as e:
            erros.append(e)
    assert all(kw["velocidade_min"] == rend.VELOCIDADE_MIN and kw["parado"] == rend.PARADO_MAX for kw in vistos)
    assert len(vistos) == 2, "placa + processador; os outros blocos nem rodam (memória de travas)"
    assert rend._TRAVAS["placa"] == 1 and rend._TRAVAS["por_tipo"]["intermediario"] == 2
    msg = str(erros[0])
    assert "devagar demais" in msg and "modo seguro" in msg and "travou" in msg
    assert isinstance(erros[0].__cause__, midia.Lento)
    assert rend._motivo_curto(midia.Lento("x")) == "lento demais"


def test_lento_na_placa_e_o_processador_salva(travas, monkeypatch, tmp_path):
    def rodar(args, **kw):
        if "-hwaccel" in args:
            raise midia.Lento("Tempo esgotado: ffmpeg estava lento demais")
    monkeypatch.setattr(midia, "rodar", rodar)
    res = rend._executar(_bloco(0), tmp_path, "intermediario", 60.0)
    assert res["queda"] == "lento demais" and rend._TRAVAS["placa"] == 1


def test_proximo_video_nao_herda_a_mensagem_de_lentidao(travas, monkeypatch, tmp_path):
    def lento(args, **kw):
        raise midia.Lento("lento demais")

    def parado(args, **kw):
        raise midia.Travou("Tempo esgotado: ffmpeg ficou 120 s sem avançar")
    monkeypatch.setattr(midia, "rodar", lento)
    with pytest.raises(RuntimeError, match="devagar demais"):
        rend._executar(_bloco(0), tmp_path, "intermediario", 60.0)
    rend._travas_do_item({})
    monkeypatch.setattr(midia, "rodar", parado)
    with pytest.raises(RuntimeError) as e:
        rend._executar(_bloco(1), tmp_path, "intermediario", 60.0)
    assert "devagar" not in str(e.value) and "travou" in str(e.value)


def test_pipeline_reconhece_lentidao_como_trava():
    from cortes_app import pipeline
    try:
        try:
            raise midia.Lento("Tempo esgotado: lento demais")
        except midia.Lento as e:
            raise RuntimeError("A montagem do vídeo travou: andava devagar demais") from e
    except RuntimeError as e:
        assert pipeline._foi_trava(e)
