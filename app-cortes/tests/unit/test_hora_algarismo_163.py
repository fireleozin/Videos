"""1.6.3: opção do canal "Hora e números em algarismo" (aprovada pela dona em 20/12; pedido do Danilo ao CapCut).

Sem mídia: só listas de palavras faladas, do jeito que o Danilo fala.
"""
import re

import pytest

from cortes_app import canal_opcoes, legendas, narracao, numeros


def _fala(frase: str, passo: float = 0.3):
    return [(i * passo, i * passo + passo - 0.02, w, 0) for i, w in enumerate(frase.split())]


def _leg(frase: str, ligada: bool = True) -> str:
    return " ".join(w["w"] for w in legendas._palavras_prontas(_fala(frase), {}, hora_algarismo=ligada))


# ------------------------------------------------------------------ hora do relógio
@pytest.mark.parametrize("frase,esperado", [
    ("às onze e meia", "ÀS 11:30"),
    ("às dez", "ÀS 10H"),
    ("às dez horas", "ÀS 10H"),
    ("são dez horas", "SÃO 10H"),
    ("dez e quinze", "10:15"),
    ("às sete e quarenta e cinco", "ÀS 7:45"),
    ("às duas da tarde", "ÀS 2H DA TARDE"),
    ("cheguei em casa umas duas da manhã", "CHEGUEI EM CASA UMAS 2H DA MANHÃ"),
    ("duas horas da manhã", "2H DA MANHÃ"),
    ("tô rodando desde as seis da manhã", "TÔ RODANDO DESDE AS 6H DA MANHÃ"),
    ("até as dez da noite", "ATÉ AS 10H DA NOITE"),
    ("às onze e meia da noite", "ÀS 11:30 DA NOITE"),
    ("às dez e quinze da manhã", "ÀS 10:15 DA MANHÃ"),
    ("saí de casa cinco e meia", "SAÍ DE CASA 5:30"),
    ("dez e meia", "10:30"),
    ("são duas e meia", "SÃO 2:30"),
    ("à uma", "À 1H"),
    ("à uma hora", "À 1H"),
    ("uma e meia", "1:30"),
    ("pelas dez", "PELAS 10H"),
    ("lá pras dez", "LÁ PRAS 10H"),
    ("dez em ponto", "10H EM PONTO"),
    ("às dez e pouco", "ÀS 10H E POUCO"),
    ("das dez às duas", "DAS 10H ÀS 2H"),
    ("às vinte e duas", "ÀS 22H"),
    ("às vinte e uma e meia", "ÀS 21:30"),
    ("meio-dia e meia", "12:30"),
    ("meia-noite e quinze", "00:15"),
    ("às 10", "ÀS 10H"),                            # o Whisper já escreveu o algarismo: só ganha o "h"
    ("Às onze e meia, peguei duas corridas.", "ÀS 11:30 PEGUEI 2 CORRIDAS"),
    ("às dez. Três corridas", "ÀS 10H 3 CORRIDAS"),  # o fim da frase separa a hora do número seguinte
])
def test_hora_do_relogio(frase, esperado):
    assert _leg(frase) == esperado


@pytest.mark.parametrize("frase,esperado", [
    ("meio-dia", "MEIO-DIA"),                       # como se escreve; "12h" ficaria estranho
    ("meia-noite", "MEIA-NOITE"),
    ("meia hora", "MEIA HORA"),
    ("uma hora", "UMA HORA"),                       # "um/uma" nunca vira algarismo sozinho
    ("quinze pras dez", "15 PRAS 10"),              # "9h45" falado ao contrário: fica como sempre ficou
    ("às vezes eu rodo", "ÀS VEZES EU RODO"),
    ("são duas", "SÃO DUAS"),                       # "quantas? são duas": sem pista de relógio
    ("as duas", "AS DUAS"),
    ("fiz duas de manhã e três de tarde", "FIZ DUAS DE MANHÃ E TRÊS DE TARDE"),   # corridas, não hora
    ("dois e cinco", "DOIS E CINCO"),
])
def test_hora_na_duvida_fica_por_extenso(frase, esperado):
    assert _leg(frase) == esperado


# ------------------------------------------------------------------ duração ("horas" sem relógio)
@pytest.mark.parametrize("frase,esperado", [
    ("dez horas", "10 HORAS"),
    ("rodei dez horas hoje", "RODEI 10 HORAS HOJE"),
    ("rodei umas oito horas", "RODEI UMAS 8 HORAS"),
    ("duas horas", "2 HORAS"),
    ("umas duas horas", "UMAS 2 HORAS"),
    ("duas horas e meia", "2 HORAS E MEIA"),
    ("faturei trezentos e cinquenta reais em dez horas", "FATUREI 350 REAIS EM 10 HORAS"),
    ("duas a três horas", "2 A 3 HORAS"),
])
def test_duracao(frase, esperado):
    assert _leg(frase) == esperado


# ------------------------------------------------------------------ números pequenos que contam algo
@pytest.mark.parametrize("frase,esperado", [
    ("três corridas", "3 CORRIDAS"),
    ("bora que hoje tem três corrida", "BORA QUE HOJE TEM 3 CORRIDA"),     # gíria no singular
    ("fiz sete viagens", "FIZ 7 VIAGENS"),
    ("dois cara", "2 CARA"),
    ("três mano no carro", "3 MANO NO CARRO"),
    ("duas vez", "2 VEZ"),
    ("dois passageiro", "2 PASSAGEIRO"),
    ("quatro dia", "4 DIA"),
    ("fiquei duas semanas parado", "FIQUEI 2 SEMANAS PARADO"),
    ("uns três minutos", "UNS 3 MINUTOS"),
    ("seis meses", "6 MESES"),
    ("nove anos", "9 ANOS"),
    ("quatro passageiras novas", "4 PASSAGEIRAS NOVAS"),
    ("os dois caras", "OS 2 CARAS"),
    ("as duas corridas", "AS 2 CORRIDAS"),
    ("são duas corridas", "SÃO 2 CORRIDAS"),
    ("dois ou três corridas", "2 OU 3 CORRIDAS"),
    ("uma ou duas corridas", "UMA OU 2 CORRIDAS"),
    ("zero km", "0 KM"),
    ("o cara pagou cinco conto", "O CARA PAGOU 5 CONTO"),
    ("deu uns dois pila", "DEU UNS 2 PILA"),
])
def test_numeros_pequenos_que_contam(frase, esperado):
    assert _leg(frase) == esperado


@pytest.mark.parametrize("frase", [
    "um cara", "uma vez", "nenhum passageiro", "de dois em dois", "nós dois fomos", "nós dois", "foram dois",
    "fiz duas", "dois", "o dois", "dia dois eu rodei", "top três", "cê é dois", "segunda corrida", "do zero",
    "dois e meio", "aos quatro ventos", "dois dedos de prosa", "vamos dois", "primeira corrida do dia",
])
def test_numeros_pequenos_que_nao_mudam(frase):
    assert _leg(frase) == _leg(frase, ligada=False) == frase.upper()


# ------------------------------------------------------------------ dinheiro continua igual (verde, R$)
def test_dinheiro_continua_verde():
    pal = legendas._palavras_prontas(_fala("o cara pagou cinco reais"), {}, hora_algarismo=True)
    assert [w["w"] for w in pal] == ["O", "CARA", "PAGOU", "5", "REAIS"]
    assert pal[3]["dinheiro"] and pal[4]["dinheiro"]
    pal = legendas._palavras_prontas(_fala("chegamos mil e oito e sessenta e nove reais"), {}, hora_algarismo=True)
    assert [w["w"] for w in pal] == ["CHEGAMOS", "1.008,69", "REAIS"] and pal[1]["dinheiro"]
    assert _leg("trezentos reais") == "300 REAIS"
    assert _leg("cem por cento") == "100%"
    assert _leg("em dois mil e vinte e seis") == "EM 2026"
    # hora nunca leva R$ nem fica verde
    pal = legendas._palavras_prontas(_fala("ganhei dinheiro às onze e meia"), {}, hora_algarismo=True)
    assert pal[-1]["w"] == "11:30" and not pal[-1]["dinheiro"]


# ------------------------------------------------------------------ tempos por palavra
def test_hora_junta_ocupa_o_tempo_das_palavras():
    fala = [(1.0, 1.2, "às", 0), (1.2, 1.5, "onze", 0), (1.5, 1.6, "e", 0), (1.6, 2.0, "meia", 0),
            (2.0, 2.3, "fechei", 0)]
    pal = legendas._palavras_prontas(fala, {}, hora_algarismo=True)
    assert [(w["w"], w["t"]) for w in pal] == [("ÀS", 1.0), ("11:30", 1.2), ("FECHEI", 2.0)]
    assert pal[1]["fim"] == pytest.approx(2.0)                 # do começo de "onze" ao fim de "meia"


def test_converter_palavras_devolve_indices():
    toks = "às onze e meia peguei três corridas".split()
    assert numeros.converter_palavras(toks, hora_algarismo=True) == [(1, 3, "11:30"), (5, 5, "3")]
    assert numeros.converter_palavras(toks) == []              # desligada: como antes


# ------------------------------------------------------------------ desligada = exatamente como antes
@pytest.mark.parametrize("frase", [
    "às onze e meia", "às dez", "rodei doze horas", "três corridas", "duas da manhã", "fiz trinta reais hoje",
    "chegamos mil e oito e sessenta e nove reais", "cinco reais",
])
def test_desligada_nao_muda_nada(frase):
    antes = " ".join(w["w"] for w in legendas._palavras_prontas(_fala(frase), {}))
    assert _leg(frase, ligada=False) == antes


def test_desligada_hora_fica_por_extenso():
    assert _leg("às onze e meia", ligada=False) == "ÀS ONZE E MEIA"
    assert _leg("três corridas", ligada=False) == "TRÊS CORRIDAS"
    assert _leg("cinco reais", ligada=False) == "CINCO REAIS"


# ------------------------------------------------------------------ gerar_ass / .srt / narração
def test_gerar_ass_e_srt_respeitam_a_opcao(tmp_path):
    from cortes_app import config
    ap = config.aparencia({})
    fala = _fala("às onze e meia peguei três corridas")
    legendas.gerar_ass(fala, 4.0, "", ap, "rosto", {}, str(tmp_path / "on.ass"), 1080, 1920, hora_algarismo=True)
    legendas.gerar_ass(fala, 4.0, "", ap, "rosto", {}, str(tmp_path / "off.ass"), 1080, 1920)
    on, off = (tmp_path / "on.ass").read_text(encoding="utf-8"), (tmp_path / "off.ass").read_text(encoding="utf-8")
    assert "11:30" in on and re.search(r"\b3\b", on) and "11:30" not in off and "ONZE" in off
    legendas.gerar_srt(fala, {}, str(tmp_path / "on.srt"), hora_algarismo=True)
    assert "11:30" in (tmp_path / "on.srt").read_text(encoding="utf-8")


def test_narracao_respeita_a_opcao(tmp_path):
    fala = [(0.0, 0.3, "às"), (0.3, 0.6, "onze"), (0.6, 0.7, "e"), (0.7, 1.0, "meia"), (1.2, 1.5, "fiz"),
            (1.5, 1.8, "cinco"), (1.8, 2.1, "reais")]
    on, off = tmp_path / "on.ass", tmp_path / "off.ass"
    narracao.ass_narracao(fala, 1080, 1920, {}, on, 10.0, hora_algarismo=True)
    narracao.ass_narracao(fala, 1080, 1920, {}, off, 10.0)
    t_on, t_off = on.read_text(encoding="utf-8"), off.read_text(encoding="utf-8")
    assert "11:30" in t_on and "ONZE" not in t_on
    verde = legendas._cor_tag(legendas.COR_VERDE)
    assert f"{{\\1c&H{verde}&}}5{{\\1c&HFFFFFF&}}" in t_on                  # valor em reais verde
    assert "ONZE" in t_off and "11:30" not in t_off and verde not in t_off      # desligada: como antes
    # a palavra "11:30" fica na tela do começo de "onze" até a próxima palavra
    assert any(ln.startswith("Dialogue: 0,0:00:00.30,") and "11:30" in ln for ln in t_on.splitlines())


# ------------------------------------------------------------------ opção do canal
def test_opcao_do_canal_padrao():
    from cortes_app import canais
    cfg = {"canais": [{"id": "danilo"}, {"id": "novo"}]}
    canais.migrar(cfg)              # 1.7.2: PC antigo migrado (o canal do Danilo guarda o que era dele)
    assert canal_opcoes.valor(cfg, "danilo", "hora_algarismo") is True
    assert canal_opcoes.valor(cfg, "novo", "hora_algarismo") is False
    cfg["canais"][0]["hora_algarismo"] = False
    assert canal_opcoes.aplicar({**cfg}, "danilo")["hora_algarismo"] is False
    cfg["canais"][1]["hora_algarismo"] = True
    assert canal_opcoes.aplicar({**cfg}, "novo")["hora_algarismo"] is True
