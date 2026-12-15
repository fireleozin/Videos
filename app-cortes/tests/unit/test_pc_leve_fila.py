"""1.6.1 (L3 e L4): modo PC leve (núcleos, prioridade, uma tarefa por vez) e fila da noite (janela, persistência,
um de cada vez, cancelar e começar agora). Sem FFmpeg e sem processos de verdade."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime

import pytest

from cortes_app import config, fila, leve, pipeline


@pytest.fixture
def leve_on(app_isolado, monkeypatch):
    monkeypatch.setenv(leve.ENV, "1")
    monkeypatch.setattr(os, "cpu_count", lambda: 12)
    return app_isolado


# ---------------------------------------------------------------- L3
def test_args_ffmpeg_metade_dos_nucleos(leve_on):
    a = ["ffmpeg", "-v", "error", "-ss", "1", "-i", "C:/Vídeos com espaço/a.mp4", "-c:v", "libx264", "saida.mp4"]
    b = leve.args_ffmpeg(a)
    assert b[:3] == ["ffmpeg", "-filter_threads", "6"]
    assert b[-3:] == ["-threads", "6", "saida.mp4"]
    i = b.index("-i")
    assert b[i - 2:i] == ["-threads", "6"] and b[i + 1] == "C:/Vídeos com espaço/a.mp4"
    assert leve.args_ffmpeg(["ffprobe", "-i", "x"]) == ["ffprobe", "-i", "x"]           # só o ffmpeg
    assert leve.args_ffmpeg(["ffmpeg", "-hide_banner", "-filters"]) == ["ffmpeg", "-hide_banner", "-filters"]
    ja = ["ffmpeg", "-i", "a", "-threads", "2", "b"]
    assert leve.args_ffmpeg(ja) == ja                                                   # quem escolheu, fica


def test_desligado_nao_muda_nada(app_isolado, monkeypatch):
    monkeypatch.delenv(leve.ENV, raising=False)
    a = ["ffmpeg", "-i", "a", "b"]
    assert not leve.ligado() and leve.args_ffmpeg(a) == a
    assert leve.threads_whisper(0) == 0 and leve.flags_criacao() == 0
    assert leve.env_filho({})[leve.ENV] == "0"
    cfg = config.carregar()
    cfg["pc_leve"] = True
    config.salvar(cfg)
    assert leve.ligado() and leve.env_filho({})[leve.ENV] == "1"


def test_whisper_e_flags(leve_on):
    assert leve.threads_whisper(0) == 6 and leve.threads_whisper(3) == 3          # escolha da pessoa vale
    if os.name == "nt":
        assert leve.flags_criacao() == leve.BELOW_NORMAL
    else:
        assert leve.flags_criacao() == 0                                           # Linux usa nice


def test_prioridade_baixa_no_processo_filho(leve_on, tmp_path):
    """O processo de fundo baixa a própria prioridade (nice no Linux) e os filhos herdam."""
    cod = ("import os, sys; sys.path.insert(0, sys.argv[1]); from cortes_app import leve; "
           "leve.baixar_prioridade(); import psutil; print(psutil.Process().nice())")
    r = subprocess.run([sys.executable, "-c", cod, str(config.BASE)], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, CORTES_PC_LEVE="1"))
    assert r.returncode == 0, r.stderr
    if os.name == "nt":
        import psutil
        assert int(r.stdout.strip()) in (psutil.BELOW_NORMAL_PRIORITY_CLASS, psutil.IDLE_PRIORITY_CLASS)
    else:
        assert int(r.stdout.strip()) >= leve.NICE_LEVE


def test_uma_tarefa_por_vez_entre_processos(leve_on):
    """Com a vez presa por outro processo, a tarefa espera (e avisa); quando ele termina, segue."""
    cod = ("import sys, time; sys.path.insert(0, sys.argv[1]); from cortes_app import config, leve; "
           "from pathlib import Path; config.DADOS = Path(sys.argv[2]); "
           "cm = leve.vez(); cm.__enter__(); print('preso', flush=True); time.sleep(float(sys.argv[3]))")
    outro = subprocess.Popen([sys.executable, "-c", cod, str(config.BASE), str(config.DADOS), "2.5"],
                             stdout=subprocess.PIPE, text=True, env=dict(os.environ, CORTES_PC_LEVE="1"))
    try:
        assert outro.stdout.readline().strip() == "preso"
        assert leve.ocupado()
        avisos = []
        t0 = time.monotonic()
        with leve.vez(lambda: avisos.append(1), intervalo=0.1, avisar_a_cada=0.5) as esperou:
            dt = time.monotonic() - t0
        assert esperou and avisos and dt >= 1.0
        assert not leve.ocupado()
    finally:
        outro.kill()
        outro.wait()


def test_vez_desligada_nao_espera(app_isolado, monkeypatch):
    monkeypatch.setenv(leve.ENV, "0")
    with leve.vez() as esperou:
        assert esperou is False


def test_placas_recomenda_rapido(leve_on):
    from cortes_app import placas_ia
    assert placas_ia.estado()["padrao"] == "n"


# ---------------------------------------------------------------- L4
def _lote(nome="noite", etapa="revisao"):
    lote = pipeline.criar_lote([], [], nome, "cortes", "vertical", None, {})
    pipeline.gravar(lote, "plano.json", {"modo": "cortes", "cortes": [
        {"id": "C1", "aprovado": True, "horario": "18:00", "trechos": [{"video": "V1", "inicio": 0, "fim": 70}],
         "duracao_estimada": 70.0}]})
    pipeline.status(lote, etapa, 0.0, "x")
    return lote


def test_janela_da_noite():
    h = "01:00"
    assert fila.na_janela(datetime(2026, 12, 16, 1, 0), h)
    assert fila.na_janela(datetime(2026, 12, 16, 6, 59), h)
    assert not fila.na_janela(datetime(2026, 12, 16, 7, 0), h)
    assert not fila.na_janela(datetime(2026, 12, 15, 23, 0), h)
    assert fila.na_janela(datetime(2026, 12, 16, 0, 30), "23:00")                       # passa da meia-noite
    assert fila.texto_inicio(datetime(2026, 12, 15, 22, 0), h) == "amanhã à 01:00"
    assert fila.texto_inicio(datetime(2026, 12, 16, 0, 10), h) == "hoje à 01:00"
    assert fila.texto_inicio(datetime(2026, 12, 15, 9, 0), "23:30") == "hoje às 23:30"


def test_hora_invalida_volta_para_01(app_isolado):
    for h in ("25:00", "abc", "", None, "1:5"):
        assert fila.hora({"fila_noite_hora": h}) == "01:00"
    assert fila.hora({"fila_noite_hora": "2:30"}) == "02:30"


def test_agendar_processar_um_de_cada_vez(app_isolado, monkeypatch):
    disparos = []
    vivos = set()

    def iniciar(etapa, lote, *extra, noite=False):
        assert noite                                     # a fila da noite roda sem o limite de núcleos
        disparos.append((etapa, lote, extra))
        vivos.add(1000 + len(disparos))
        return 1000 + len(disparos)
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", iniciar)
    monkeypatch.setattr(pipeline, "processo_vivo", lambda pid, criado=None: pid in vivos)
    monkeypatch.setattr(pipeline, "_criado", lambda pid: 1.0)
    a, b = _lote("a"), _lote("b", "na_fila")
    fila.agendar(a, "renderizar", ["C1", "C3"])
    fila.agendar(b, "analisar")
    assert pipeline.ler(b, "status.json")["etapa"] == "agendado"
    assert pipeline.ler(a, "status.json")["etapa"] == "revisao"           # render na fila: o lote fica como está
    # persistido em dados/ (sobrevive a reiniciar o app)
    salvo = json.loads((config.DADOS / "fila_noite.json").read_text(encoding="utf-8"))
    assert [i["lote"] for i in salvo["itens"]] == [a, b]
    assert fila.processar(datetime(2026, 12, 15, 20, 0)) is None and not disparos     # fora da hora
    assert fila.processar(datetime(2026, 12, 16, 1, 5)) == a
    assert disparos == [("renderizar", a, ("C1", "C3"))]
    assert fila.processar(datetime(2026, 12, 16, 1, 6)) is None           # o primeiro ainda está rodando
    vivos.clear()
    assert fila.processar(datetime(2026, 12, 16, 1, 30)) == b
    assert disparos[-1] == ("analisar", b, ())
    assert pipeline.ler(b, "status.json")["etapa"] == "na_fila"
    assert not fila.tem_pendentes()


def test_espera_trabalho_manual(app_isolado, monkeypatch):
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a, **k: 4242)
    a, ocupado = _lote("a"), _lote("ocupado")
    pipeline.status(ocupado, "renderizando", 0.3, "gerando")
    fila.agendar(a, "renderizar")
    # o status do "ocupado" tem o pid deste processo (vivo): a fila espera
    assert fila.processar(datetime(2026, 12, 16, 2, 0)) is None
    pipeline.status(ocupado, "pronto", 1.0, "ok")
    assert fila.processar(datetime(2026, 12, 16, 2, 0)) == a


def test_cancelar_e_comecar_agora(app_isolado, monkeypatch):
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a, **k: 4343)
    a, b = _lote("a"), _lote("b", "na_fila")
    fila.agendar(b, "analisar")
    assert fila.cancelar(b)
    st = pipeline.ler(b, "status.json")
    assert st["etapa"] == "parado" and not st["erro"] and "Analisar agora" in st["mensagem"]   # neutro, sem erro
    pipeline.status(a, "revisao", 0.0, "Esperando você")
    fila.agendar(a, "analisar")                    # analisar de novo à noite um lote em revisão
    assert fila.cancelar(a) and pipeline.ler(a, "status.json")["etapa"] == "revisao"   # volta como estava
    fila.agendar(a, "renderizar")
    assert fila.comecar_agora(a) == 4343 and not fila.tem_pendentes()
    assert pipeline.ler(a, "status.json")["etapa"] == "renderizando"
    assert not fila.cancelar(a)


def test_lote_apagado_sai_da_fila(app_isolado, monkeypatch):
    import shutil
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a, **k: 1)
    a = _lote("a")
    fila.agendar(a, "renderizar")
    shutil.rmtree(config.LOTES / a)
    assert fila.processar(datetime(2026, 12, 16, 1, 0)) is None and not fila.tem_pendentes()


def test_arquivo_estragado_nao_derruba(app_isolado):
    (config.DADOS / "fila_noite.json").write_text("{nada", encoding="utf-8")
    assert fila.para_tela()["itens"] == [] and fila.processar(datetime(2026, 12, 16, 1, 0)) is None


def test_processo_de_fundo_leva_a_escolha(app_isolado, monkeypatch):
    """iniciar_em_segundo_plano passa CORTES_PC_LEVE (e, no Windows, a prioridade baixa) ao processo de fundo."""
    visto = {}

    class Falso:
        pid = 4321

        def __init__(self, args, **kw):
            visto.update(kw, args=args)
    monkeypatch.delenv(leve.ENV, raising=False)
    monkeypatch.setattr(pipeline.subprocess, "Popen", Falso)
    lote = _lote("env")
    cfg = config.carregar()
    cfg["pc_leve"] = True
    config.salvar(cfg)
    assert pipeline.iniciar_em_segundo_plano("renderizar", lote) == 4321
    assert visto["env"][leve.ENV] == "1" and visto["args"][-2:] == ["renderizar", lote]
    if os.name == "nt":
        assert visto["creationflags"] & leve.BELOW_NORMAL
    cfg["pc_leve"] = False
    config.salvar(cfg)
    pipeline.iniciar_em_segundo_plano("analisar", lote)
    assert visto["env"][leve.ENV] == "0"


def test_fila_da_noite_sem_limite_de_nucleos(leve_on, monkeypatch):
    """PC leve à noite (fila da noite): prioridade baixa continua, mas sem o limite de metade dos núcleos."""
    a = ["ffmpeg", "-i", "a.mp4", "b.mp4"]
    assert leve.args_ffmpeg(a) != a and leve.threads_whisper(0) == 6
    monkeypatch.setenv(leve.ENV_NOITE, "1")
    assert leve.args_ffmpeg(a) == a and leve.threads_whisper(0) == 0
    assert leve.ligado() and leve.flags_criacao() == (leve.BELOW_NORMAL if os.name == "nt" else 0)


def test_disparo_da_noite_marca_o_processo(app_isolado, monkeypatch):
    visto = {}

    class Falso:
        pid = 99

        def __init__(self, args, **kw):
            visto.update(kw)
    monkeypatch.setattr(pipeline.subprocess, "Popen", Falso)
    monkeypatch.setenv(leve.ENV_NOITE, "1")              # o servidor nunca passa adiante sem querer
    lote = _lote("noite_env")
    pipeline.iniciar_em_segundo_plano("analisar", lote)
    assert leve.ENV_NOITE not in visto["env"]
    pipeline.iniciar_em_segundo_plano("analisar", lote, noite=True)
    assert visto["env"][leve.ENV_NOITE] == "1"
    fila.agendar(lote, "renderizar")
    assert fila.comecar_agora(lote) == 99 and leve.ENV_NOITE not in visto["env"]     # "Começar agora": dia


def test_mensagem_dll_simples():
    from cortes_app import vcredist
    m = vcredist.mensagem_dll(ImportError("DLL load failed while importing _ext: O módulo especificado não foi encontrado."),
                              "ouvir os vídeos (transcrição)")
    assert m and "Instalar" in m and "transcrição" in m
    assert vcredist.mensagem_dll(ValueError("outra coisa"), "x") is None
