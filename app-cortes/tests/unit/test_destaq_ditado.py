"""Microfone do chat (contrato 1.1, §9.5): modelo quente, memória devolvida, sinal "ditando" e textos. Modelo falso."""
import ast
import os
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from cortes_app import config, ditado, midia, transcrever

CFG = {"whisper_modelo": "grande", "whisper_threads": 0}
GB = 1024 ** 3


class Falso:
    """Anota as escutas e se o sinal existia na hora em que as frases foram ouvidas."""
    def __init__(self, nome="grande", texto="corta o começo"):
        self.nome, self.texto, self.pedidos, self.sinal = nome, texto, [], []

    def transcribe(self, som, **op):
        self.pedidos.append((som, op))

        def frases():
            self.sinal.append(ditado.ditando())
            if isinstance(self.texto, Exception):
                raise self.texto
            yield SimpleNamespace(text=self.texto)
        return frases(), SimpleNamespace(duration=5.0)


@pytest.fixture
def pc(app_isolado, monkeypatch):
    """PC de mentira: 8 GB livres, modelo que "carrega" em 0,1 s. `pc.criados` conta as cargas."""
    p = SimpleNamespace(livre=8 * GB, criados=[], demora=0.1, erro=None, texto="corta o começo", velhos=[])

    def criar(nome, threads):
        time.sleep(p.demora)
        if p.erro:
            raise p.erro
        p.criados.append(Falso(nome, p.texto))
        return p.criados[-1]

    def de_sempre(nome, threads):
        p.velhos.append(Falso(nome, p.texto))
        return p.velhos[-1]
    monkeypatch.setattr(ditado, "_q", ditado._Quente())
    monkeypatch.setattr(ditado, "_criar", criar)
    monkeypatch.setattr(ditado, "memoria_livre", lambda: p.livre)
    monkeypatch.setattr(transcrever, "_carregar_modelo", de_sempre)
    monkeypatch.setattr(transcrever, "_modelo", None)
    monkeypatch.setattr(transcrever, "_modelo_nome", None)
    monkeypatch.setattr(midia, "audio_16k", lambda c, *a: np.zeros(5 * 16000, dtype="float32"))
    monkeypatch.setattr(config, "carregar", lambda: dict(CFG))
    return p


def _ate(cond, s=3.0):
    fim = time.monotonic() + s
    while not cond() and time.monotonic() < fim:
        time.sleep(0.01)
    assert cond()


def test_aquecer_volta_na_hora_e_carrega_uma_vez_so(pc):
    assert ditado.estado(CFG) == "frio"
    saidas, inicio = [], threading.Barrier(8)

    def pedir():
        inicio.wait()
        t = time.monotonic()
        saidas.append((ditado.aquecer(CFG), time.monotonic() - t))
    fios = [threading.Thread(target=pedir) for _ in range(8)]
    pc.demora = 0.5
    [f.start() for f in fios], [f.join() for f in fios]
    assert {s for s, _ in saidas} == {"preparando"} and max(t for _, t in saidas) < 0.4
    assert ditado.estado(CFG) == "preparando"
    _ate(lambda: ditado.estado(CFG) == "pronto")
    assert ditado.aquecer(CFG) == "pronto" and len(pc.criados) == 1


@pytest.mark.parametrize("livre", [3.9 * GB, None])
def test_sem_memoria_nao_aquece_mas_ouve(pc, livre):
    pc.livre = livre
    assert ditado.aquecer(CFG) == "frio" and ditado.estado(CFG) == "frio"
    time.sleep(0.2)
    assert not pc.criados
    assert ditado.ditar_no_chat(b"x") == {"texto": "corta o começo", "aviso": ""}
    assert len(pc.criados) == 1


def test_quem_fala_durante_a_carga_espera_e_reaproveita(pc):
    pc.demora = 0.4
    ditado.aquecer(CFG)
    assert ditado.ditar_no_chat(b"x")["texto"] == "corta o começo"
    ditado.ditar_no_chat(b"x")
    assert len(pc.criados) == 1 and len(pc.criados[0].pedidos) == 2 and not pc.velhos


def test_modelo_dos_videos_ja_carregado_serve(pc, monkeypatch):
    pc.livre = 0
    monkeypatch.setattr(transcrever, "_modelo", Falso())
    monkeypatch.setattr(transcrever, "_modelo_nome", "grande")
    assert ditado.aquecer(CFG) == "pronto"
    ditado.ditar_no_chat(b"x")
    assert len(transcrever._modelo.pedidos) == 1 and not pc.criados


def test_modelo_que_nao_esta_no_pc_so_vai_pelo_caminho_de_sempre_na_hora_de_usar(pc):
    pc.erro = FileNotFoundError("não baixado")
    ditado.aquecer(CFG)
    _ate(lambda: ditado.estado(CFG) == "frio")
    assert not pc.velhos                                   # abrir o projeto não baixa nada
    assert ditado.ditar_no_chat(b"x")["texto"] == "corta o começo" and len(pc.velhos) == 1
    assert ditado.estado(CFG) == "frio"


def test_trocar_o_modelo_nas_configuracoes(pc):
    ditado.aquecer(CFG)
    _ate(lambda: ditado.estado(CFG) == "pronto")
    outro = dict(CFG, whisper_modelo="small")
    assert ditado.estado(outro) == "frio" and ditado.aquecer(outro) == "preparando"
    _ate(lambda: ditado.estado(outro) == "pronto")
    assert [m.nome for m in pc.criados] == ["grande", "small"] and ditado.estado(CFG) == "frio"


def test_devolve_a_memoria_parado_mas_nunca_no_meio(pc, monkeypatch):
    assert ditado.PARADO_S == 600
    monkeypatch.setattr(ditado, "PARADO_S", 0.3)
    with ditado._usar(CFG):
        time.sleep(0.7)
        assert ditado.estado(CFG) == "pronto"
    _ate(lambda: ditado.estado(CFG) == "frio")
    assert ditado._q.modelo is None and ditado._q.vigia is None
    ditado.aquecer(CFG)                                    # e volta a carregar, com vigia nova
    _ate(lambda: ditado.estado(CFG) == "pronto")
    _ate(lambda: ditado.estado(CFG) == "frio")
    assert len(pc.criados) == 2


@pytest.mark.parametrize("texto", ["corta o começo", RuntimeError("quebrou")])
def test_sinal_existe_ao_ouvir_e_some_mesmo_com_erro(pc, texto):
    pc.texto = texto
    if isinstance(texto, Exception):
        with pytest.raises(ditado.ErroDitado, match="Não consegui ouvir"):
            ditado.ditar_no_chat(b"x")
    else:
        ditado.ditar_no_chat(b"x")
    assert pc.criados[0].sinal == [True]
    assert not ditado.ditando() and not list((config.DADOS / "tmp").iterdir())


def test_sinal_e_renovado_e_velho_nao_vale(app_isolado, monkeypatch):
    monkeypatch.setattr(ditado, "TOQUE_S", 0.05)
    arq = config.DADOS / "tmp" / "ditando"
    with ditado._passar_na_frente():
        for idade in (21, -21):                            # -21: o relógio do PC voltou
            os.utime(arq, (time.time() - idade,) * 2)
            _ate(ditado.ditando)
        monkeypatch.setattr(ditado, "_sinal", lambda: arq)
        with ditado._passar_na_frente():
            pass
        assert arq.exists()                                # a outra gravação ainda está ouvindo
    assert not arq.exists()
    arq.write_text("1", encoding="ascii")
    os.utime(arq, (time.time() - 21,) * 2)
    assert not ditado.ditando()
    os.utime(arq, (time.time() - 19,) * 2)
    assert ditado.ditando()


def test_escuta_travada_para_de_renovar(app_isolado, monkeypatch):
    monkeypatch.setattr(ditado, "TOQUE_S", 0.02)
    monkeypatch.setattr(ditado, "MAXIMO_S", 0.1)
    with ditado._passar_na_frente():
        time.sleep(0.4)
        os.utime(config.DADOS / "tmp" / "ditando", (time.time() - 30,) * 2)
        time.sleep(0.2)
        assert not ditado.ditando()


def test_sinal_que_nao_grava_nao_atrapalha(pc, monkeypatch):
    monkeypatch.setattr(ditado, "_sinal", lambda: config.DADOS / "config.json" / "ditando")
    (config.DADOS / "config.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(ditado.time, "sleep", lambda s: None)
    pc.demora = 0
    assert ditado.ditar_no_chat(b"x")["texto"] == "corta o começo"


def test_textos_e_gravacao_longa(pc, monkeypatch):
    pc.texto = "  "
    assert ditado.ditar_no_chat(b"x") == {"texto": "", "aviso": "Não ouvi nada. Fale mais perto e tente de novo."}
    assert ditado.TEXTOS["preparando"] == "Preparando o microfone…"
    assert ditado.TEXTOS["bloqueado"] == ("O microfone está bloqueado. Clique no cadeado ao lado do endereço e permita.")
    assert ditado.TEXTOS["sem_microfone"] == "Não achei um microfone neste PC."
    monkeypatch.setattr(midia, "audio_16k", lambda c, *a: np.zeros(80 * 16000, dtype="float32"))
    with pytest.raises(ditado.ErroDitado, match="passou de 1 minuto"):
        ditado.ditar_no_chat(b"x")


def test_ditado_do_lote_continua_igual(pc):
    """O lote entrega o som (lido pelo FFmpeg, 1.7.4) ao modelo dos vídeos, com as opções de sempre, sem sinal e sem
    modelo à parte."""
    assert ditado.transcrever_bytes(b"x") == "corta o começo"
    (som, op), = pc.velhos[0].pedidos
    assert isinstance(som, np.ndarray) and som.dtype == np.float32 and not pc.criados and pc.velhos[0].sinal == [False]
    assert op == dict(language="pt", vad_filter=True, beam_size=1, condition_on_previous_text=False)
    ditado.ditar_no_chat(b"x")
    ditado.transcrever_bytes(b"x")                         # depois do chat, o lote segue no caminho dele
    assert len(pc.velhos) == 2 and not ditado._NO_CHAT.get()


def test_ditado_do_lote_com_o_leitor_de_som_novo(pc, monkeypatch):
    """PyAV 19 + faster-whisper 1.2: abrir pelo caminho dá TypeError. O app lê o som ele mesmo."""
    class Quebrado(Falso):
        def transcribe(self, som, **op):
            if isinstance(som, str):
                raise TypeError("open() got an unexpected keyword argument 'metadata_errors'")
            return super().transcribe(som, **op)
    monkeypatch.setattr(transcrever, "_carregar_modelo", lambda n, t: Quebrado())
    assert ditado.transcrever_bytes(b"x") == "corta o começo"


@pytest.mark.parametrize("fala, fica", [(0, 1500), (500, 1500), (1101, 1502), (1500, 1900), (2800, 3000), (3000, 3000)])
def test_tira_so_o_silencio_de_enchimento(fala, fica):
    f = np.zeros((1, 128, 3000), dtype="float32")
    f[..., :fala] = 0.5
    r = ditado._encurtar(f)
    assert r.shape == (1, 128, fica) and np.count_nonzero(r) == np.count_nonzero(f)


def test_memoria_livre_de_verdade():
    livre = ditado.memoria_livre()
    assert livre is not None and 50 * 1024 ** 2 < livre < 4096 * GB


def test_nada_pesado_no_topo():
    arvore = ast.parse(open(ditado.__file__, encoding="utf-8").read())
    topo = {getattr(n, "module", None) or n.names[0].name for n in arvore.body
            if isinstance(n, (ast.Import, ast.ImportFrom))}
    assert not topo & {"psutil", "numpy", "faster_whisper", "ctranslate2"}
