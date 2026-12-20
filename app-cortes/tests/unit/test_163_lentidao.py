"""1.6.3 (A5) Detector de lentidão do FFmpeg.

Caso real (Danilo): a montagem andava tão devagar que o vigia de "120 s parado" nunca disparava; só o teto
(120 s + 20x a duração) encerrava, depois de ~2 h, duas vezes. Agora, depois de 5 min de aquecimento, o vigia projeta
quando o ffmpeg termina no ritmo atual (a melhor entre a janela de 5 min e a do último minuto) e só encerra (como trava,
midia.Lento, que entra na memória de travas do render) se a projeção passar do teto. Um começo lento que volta ao
normal não é encerrado. Tudo com relógio falso, conferindo a cada 2 s como a thread de verdade."""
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


def _vigia(relogio, vmin=rend.VELOCIDADE_MIN, aquec=300.0, parado=120.0, dur=None, teto="auto"):
    if teto == "auto":
        teto = rend._tempo_limite(dur) if dur else None
    return midia.Vigia([], parado=parado, teto=teto, velocidade_min=vmin, aquecimento=aquec, iniciar=False,
                       duracao=dur)


def _andar(v, relogio, segundos: float, vel: float, passo: float = 0.5, checar: float = 2.0) -> str:
    """Avança o relógio `segundos`, com o ffmpeg informando progresso a `vel` x do tempo real a cada `passo` s e o
    vigia conferindo a cada `checar` s (como a thread real). Devolve o primeiro motivo de encerrar ("" = seguiu)."""
    prox = relogio.t + checar
    fim = relogio.t + segundos
    while relogio.t < fim - 1e-9:
        relogio.t += passo
        v.progresso(v.processado + vel * passo)
        if relogio.t >= prox - 1e-9:
            prox += checar
            motivo = v.checar()
            if motivo:
                return motivo
    return ""


def _decorrido(v, relogio) -> float:
    return relogio.t - v._t0


# ---------------------------------------------------------------- o vigia (com duração e teto)
def test_caso_do_danilo_para_logo_depois_do_aquecimento(relogio):
    """Edição completa de 5 min a 0,01x: antes só o teto (120 + 20x300 = 6120 s, 1h42) parava."""
    v = _vigia(relogio, dur=300.0)
    motivo = _andar(v, relogio, 7000, 0.01)
    assert "lento demais" in motivo and v.lento
    assert midia.AQUECIMENTO_LENTO <= _decorrido(v, relogio) <= midia.AQUECIMENTO_LENTO + 2.5
    assert "0.010x" in v.detalhe, "os números ficam no detalhe (log), não na tela"


def test_comeco_lento_seguido_de_normal_nao_encerra(relogio):
    """Antivírus/HD acordando/outra análise: 4 min quase parado, depois o ritmo normal de um PC fraco (0,15x).
    Aos 300 s a janela de 5 min ainda é quase toda o começo lento; a do último minuto já mostra o ritmo bom."""
    dur = 300.0
    v = _vigia(relogio, dur=dur)
    assert _andar(v, relogio, 240, 0.002) == ""
    motivo = _andar(v, relogio, 3000, 0.15)
    assert motivo == "", motivo
    assert v.processado >= dur - 1


def test_comeco_quase_parado_por_5_min_inteiros_seguido_de_normal(relogio):
    """O pior começo que ainda deve passar: 280 s a 0,001x e depois 0,2x (o teto dá folga de sobra)."""
    v = _vigia(relogio, dur=300.0)
    assert _andar(v, relogio, 280, 0.001) == ""
    assert _andar(v, relogio, 1600, 0.2) == ""


def test_rapido_o_bastante_segue(relogio):
    v = _vigia(relogio, dur=1800.0)               # meia hora de vídeo a 0,06x: termina em ~8h20 < teto (10h)
    assert _andar(v, relogio, 3600, 0.06) == ""


def test_queda_duradoura_no_meio_encerra_bem_antes_do_teto(relogio):
    dur = 600.0
    teto = rend._tempo_limite(dur)                 # 12120 s
    v = _vigia(relogio, dur=dur)
    assert _andar(v, relogio, 600, 0.3) == ""     # 10 min bem (180 s de vídeo feitos)
    motivo = _andar(v, relogio, teto, 0.005)      # e de repente quase parado (mas ainda andando)
    assert "lento demais" in motivo and v.lento
    assert _decorrido(v, relogio) < 600 + midia.AQUECIMENTO_LENTO + 10, "pega em ~5 min depois da queda"
    assert _decorrido(v, relogio) < teto / 5


def test_queda_curta_no_meio_nao_encerra(relogio):
    """Um trecho pesado (ou o PC ocupado) por 2 min no meio: a janela do último minuto volta logo."""
    v = _vigia(relogio, dur=600.0)
    assert _andar(v, relogio, 400, 0.3) == ""
    assert _andar(v, relogio, 120, 0.01) == ""
    assert _andar(v, relogio, 3000, 0.3) == ""


def test_lento_mas_dentro_do_teto_segue(relogio):
    """0,05x num vídeo de 60 s: termina em ~20 min, abaixo do teto (120 + 1200 s): não há o que economizar."""
    v = _vigia(relogio, dur=60.0)
    assert _andar(v, relogio, 1250, 0.05) == ""


def test_parado_continua_valendo(relogio):
    v = _vigia(relogio, dur=300.0)
    _andar(v, relogio, 60, 1.0)
    relogio.t += 121
    assert "sem avançar" in v.checar() and not v.lento


def test_sem_velocidade_min_nunca_acusa_lentidao(relogio):
    v = _vigia(relogio, vmin=None, dur=300.0, teto=None)
    assert _andar(v, relogio, 7200, 0.0001) == ""


# ---------------------------------------------------------------- sem duração: só a janela, depois de 2x aquecimento
def test_sem_duracao_so_julga_depois_de_2x_aquecimento(relogio):
    v = _vigia(relogio, vmin=0.05)
    motivo = _andar(v, relogio, 3000, 0.01)
    assert "lento demais" in motivo
    assert 2 * midia.AQUECIMENTO_LENTO <= _decorrido(v, relogio) <= 2 * midia.AQUECIMENTO_LENTO + 2.5


def test_sem_duracao_comeco_lento_e_depois_normal_nao_e_lento(relogio):
    v = _vigia(relogio, vmin=0.05)
    assert _andar(v, relogio, 500, 0.001) == ""
    assert _andar(v, relogio, 3000, 0.08) == ""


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


# ---------------------------------------------------------------- 1.6.3: na tela, linguagem de leigo
def test_lentidao_na_tela_sem_numeros_tecnicos():
    from cortes_app import pipeline
    e = midia.Lento("Tempo esgotado: ffmpeg.exe estava lento demais (0.031x do tempo real; 9 de 300 s em 300 s; "
                    "terminaria em ~9800 s, teto 6120 s) (ffmpeg.exe)")
    txt = pipeline.texto_falha(e)
    assert "travou" in txt and "devagar demais" in txt                  # o front reconhece "trav"
    assert "0.031" not in txt and "x do tempo real" not in txt and "Tempo esgotado" not in txt
    assert pipeline._foi_trava(e)
    parado = pipeline.texto_falha(midia.Travou("Tempo esgotado: ffmpeg ficou 120 s sem avançar (ffmpeg)"))
    assert "travou" in parado and "120 s" not in parado
    assert pipeline.texto_falha(RuntimeError("Falha qualquer\ndetalhe")) == "Falha qualquer"
    motivo = pipeline._motivo_falha({"trechos": []}, {}, e)
    assert "travou" in motivo and "0.031" not in motivo


def test_nome_do_item_na_tela():
    from cortes_app import pipeline
    assert pipeline.nome_item({"id": "C3", "horario": "18:00"}) == "o corte das 18:00"
    assert pipeline.nome_item({"id": "E1"}, edicao=True) == "o vídeo"
    assert pipeline.nome_item({"id": "C2", "titulo_gancho": "Passageiro sumiu"}) == "o corte “Passageiro sumiu”"
    assert pipeline.nomes_itens([{"horario": "12:00"}, {"horario": "21:00"}]) == "os cortes das 12:00 e 21:00"
