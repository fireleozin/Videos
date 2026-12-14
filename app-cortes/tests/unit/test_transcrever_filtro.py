"""transcrever: filtro de alucinação do Whisper, energia local do trecho, opções extras e o laço da transcrição
(com um modelo falso, sem Whisper de verdade)."""
from types import SimpleNamespace

import numpy as np
import pytest

from cortes_app import transcrever as T

inv = T._inventado


@pytest.mark.parametrize("texto,ns,lp,pw,cr,energia,esperado", [
    ("Legendas pela comunidade Amara.org", 0.1, -0.2, 0.9, 1.2, None, True),
    ("Obrigado por assistir!", 0.5, -0.8, 0.4, 1.3, None, True),
    ("Obrigado por assistir!", 0.05, -0.2, 0.92, 1.2, None, False),     # fim do vlog, dito de verdade
    ("Tchau, tchau.", 0.47, -0.63, 0.3, 1.0, None, True),
    ("Tchau, tchau.", 0.47, -0.63, 0.62, 1.0, None, False),             # despedida real com ruído do carro
    ("Obrigado.", 0.47, -0.63, 0.7, 1.0, None, False),                  # passageiro descendo
    ("Obrigado.", 0.47, -0.63, 0.3, 1.0, 2.0, True),                    # incerto E quase só ruído
    ("Obrigado.", 0.47, -0.63, 0.7, 1.0, 2.0, False),                   # seguro em trecho fraco
    ("Obrigado.", 0.47, -0.63, 0.3, 1.0, 4.8, False),                   # incerto mas com voz (fala de carro)
    ("Obrigado.", 0.23, -0.6, 0.85, 1.0, 4.8, False),                   # caso do crítico
    ("Obrigado.", 0.7, -0.3, 0.9, 1.0, None, False),                    # no_speech alto, palavras seguras
    ("qualquer coisa", 0.7, -1.2, 0.3, 1.0, 1.0, True),
    ("qualquer coisa", 0.7, -1.2, 0.3, 1.0, 6.0, False),
    ("Do jeito que a pessoa falou.", 0.05, -0.3, 0.9, 1.2, None, False),  # fala real = pedaço do prompt
    ("E a pessoa falou", 0.05, -0.3, 0.9, 1.2, None, False),
    ("O jeito que a pessoa falou", 0.05, -0.3, 0.9, 1.2, None, False),
    ("Legenda por favor, coloca legenda aí", 0.05, -0.3, 0.9, 1.2, None, False),
    ("Tradução por conta dela", 0.05, -0.3, 0.9, 1.2, None, False),
    ("Legendado por Fulano de Tal", 0.05, -0.3, 0.9, 1.2, None, True),
    ("Tchau tchau, valeu, boa viagem!", 0.5, -0.9, 0.5, 1.2, None, False),
    ("qualquer coisa", 0.7, -1.2, 0.3, 1.2, None, True),
    ("qualquer coisa", 0.7, -1.2, 0.8, 1.2, None, False),
    ("tô, tá, pra, pro, cê, memo", 0.1, -0.3, 0.9, 1.0, None, True),     # repete o prompt
    ("Tá, pra, pro", 0.1, -0.5, 0.8, 1.0, None, False),
    ("tá bom, pra onde?", 0.1, -0.3, 0.9, 1.0, None, False),
    ("Inscreva-se no canal", 0.02, -0.15, 0.95, 1.1, None, False),
    ("Obrigado.", 0.35, -0.4, 0.85, 1.0, None, False),
    ("Obrigado.", 0.1, -0.7, 0.7, 1.0, None, False),
    ("Obrigada, boa noite!", 0.4, -0.8, 0.5, 1.0, None, False),
    ("Muito obrigado!", 0.05, -0.2, 0.95, 1.0, None, False),
    ("...", 0.9, -1.5, None, 1.0, None, True),
    ("Ê!", 0.1, -0.2, 0.9, 1.0, None, False),
    ("Hã?", 0.1, -0.2, 0.9, 1.0, None, False),
    ("Ótimo", 0.1, -0.2, 0.9, 1.0, None, False),
    ("Né", 0.1, -0.2, 0.9, 1.0, None, False),
])
def test_inventado(texto, ns, lp, pw, cr, energia, esperado):
    assert inv(texto, ns, lp, pw, cr, energia_db=energia) is esperado


def test_normalizar_tira_acento_e_pontuacao():
    assert T._normalizar("Ê!") == "e" and T._normalizar("Hã?") == "ha"
    assert T._normalizar("  Olá,   MUNDO!! ") == "ola mundo"


def test_energia_local_por_trecho():
    rng = np.random.default_rng(1)
    sr = 16000
    a = (rng.standard_normal(60 * sr) * 0.002).astype(np.float32)                    # fundo baixo
    a[40 * sr:60 * sr] = (rng.standard_normal(20 * sr) * 0.05).astype(np.float32)    # motor forte
    t = np.arange(sr) / sr
    a[10 * sr:11 * sr] += (0.02 * np.sin(2 * np.pi * 150 * t)).astype(np.float32)     # fala baixa no calmo
    a[50 * sr:51 * sr] += (0.15 * np.sin(2 * np.pi * 150 * t)).astype(np.float32)     # fala no motor forte
    db, _fundo = T._energias(a)
    e1, e2, e3 = (T._energia_segmento(db, 10, 11), T._energia_segmento(db, 50, 51), T._energia_segmento(db, 45, 46))
    assert e1 > 3 and e2 > 3 and e3 < 3
    assert db.dtype == np.float32 and len(db) == 60 * 20


def test_energia_bordas():
    assert T._energias(np.zeros(100, np.float32)) == (None, None)
    assert T._energia_segmento(None, 0, 1) is None
    db, _ = T._energias(np.zeros(16000 * 2, np.float32))
    assert T._energia_segmento(db, 100, 101) is None, "trecho além do fim do áudio"


class _W:
    def __init__(self, a, b, w, p):
        self.start, self.end, self.word, self.probability = a, b, w, p


class ModeloFalso:
    def transcribe(self, audio, language=None, word_timestamps=None, vad_filter=None, beam_size=None,
                   condition_on_previous_text=None, initial_prompt=None, vad_parameters=None,
                   hallucination_silence_threshold=None, hotwords=None):
        self.hst, self.hotwords = hallucination_silence_threshold, hotwords
        segs = [SimpleNamespace(start=0, end=2, text=" Olha o trânsito hoje", no_speech_prob=0.01,
                                avg_logprob=-0.2, compression_ratio=1.1,
                                words=[_W(0, .5, " Olha", .9), _W(.5, 1, " o", .9), _W(1, 2, " trânsito", .9)]),
                SimpleNamespace(start=10, end=12, text=" Legendas pela comunidade Amara.org", no_speech_prob=0.3,
                                avg_logprob=-0.4, compression_ratio=1.1, words=[_W(10, 12, " Legendas", .5)]),
                SimpleNamespace(start=20, end=21, text=" Tchau, tchau!", no_speech_prob=0.5, avg_logprob=-0.9,
                                compression_ratio=1.0, words=[_W(20, 20.5, " Tchau,", .3), _W(20.5, 21, " tchau!", .3)])]
        return iter(segs), None


class ModeloVelho:
    def transcribe(self, audio, language=None, word_timestamps=None, vad_filter=None, beam_size=None,
                   condition_on_previous_text=None, initial_prompt=None, vad_parameters=None):
        return iter([]), None


def test_transcrever_agora_tira_inventados(monkeypatch, tmp_path):
    mf = ModeloFalso()
    monkeypatch.setattr(T, "_carregar_modelo", lambda n, t: mf)
    monkeypatch.setattr(T.midia, "info", lambda c: SimpleNamespace(tem_audio=True, duracao=60.0))
    monkeypatch.setattr(T.midia, "audio_16k", lambda c: None)
    progresso = []
    r = T._transcrever_agora(str(tmp_path / "v.mp4"), {"whisper_modelo": "small"}, "small",
                             lambda p: progresso.append(p))
    assert [s["texto"] for s in r["segmentos"]] == ["Olha o trânsito hoje"]
    assert [w[2] for w in r["palavras"]] == ["Olha", "o", "trânsito"]
    assert mf.hst is None, "hallucination_silence_threshold desligado por padrão"
    assert progresso and max(progresso) <= 1.0


def test_transcrever_agora_sem_audio(monkeypatch, tmp_path):
    monkeypatch.setattr(T.midia, "info", lambda c: SimpleNamespace(tem_audio=False, duracao=12.0))
    monkeypatch.setattr(T, "_carregar_modelo", lambda n, t: pytest.fail("não devia carregar o Whisper"))
    r = T._transcrever_agora(str(tmp_path / "v.mp4"), {}, "small")
    assert r == {"duracao": 12.0, "segmentos": [], "palavras": []}


def test_opcoes_extra(monkeypatch):
    assert T._opcoes_extra(ModeloFalso()) == {}
    monkeypatch.setattr(T, "SILENCIO_ALUCINACAO", 2.0)
    assert T._opcoes_extra(ModeloFalso()) == {"hallucination_silence_threshold": 2.0}
    assert T._opcoes_extra(ModeloVelho()) == {}, "versão antiga do faster-whisper: segue sem a opção"
    assert T._opcoes_extra(ModeloFalso(), "Comfort, Black") == {"hallucination_silence_threshold": 2.0,
                                                                "hotwords": "Comfort, Black"}
    assert "hotwords" not in T._opcoes_extra(ModeloVelho(), "Comfort")


def test_hotwords_por_canal():
    cfg = {"canal": "a", "hotwords": {"a": "Comfort, Black,, comfort ;\nX", "b": "Outra"}}
    assert T.hotwords(cfg) == "Comfort, Black, X"
    assert T.hotwords({"hotwords": {"a": "Comfort"}}) == "", "sem canal: sem hotwords"
    assert T.hotwords({"canal": "b", "hotwords": {"a": "Comfort"}}) == ""
    longa = {"canal": "a", "hotwords": {"a": ", ".join(f"palavra{i}" for i in range(50))}}
    hw = T.hotwords(longa)
    assert len(hw.split(", ")) <= T.HOTWORDS_MAX and len(hw) <= T.HOTWORDS_MAX_CHARS
