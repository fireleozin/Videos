"""Conferência da fala gerada (Whisper): números por extenso x algarismos, R$, km, palavra pulada/acrescentada."""
from cortes_app import voz_clone as vc

TEXTO = ("Fala rapaziada! Hoje rodei oitenta e seis quilômetros em cinco horas e fiz trezentos e quarenta reais. "
         "A meta era duzentos, então bora que bora, que amanhã tem mais.")


def test_mesma_fala_com_algarismos_nao_avisa():
    c = vc.comparar_fala(TEXTO, "Fala rapaziada, hoje rodei 86 km em 5 horas e fiz R$ 340,00. A meta era 200, "
                                "então bora que bora, que amanhã tem mais.")
    assert c["wer"] == 0 and not c["aviso"] and c["faltou"] == [] and c["sobrou"] == []


def test_palavra_pulada_e_acrescentada_avisa():
    c = vc.comparar_fala(TEXTO, "Fala rapaziada, hoje eu rodei 86km em 5 horas e fiz R$340,00, a meta era R$200,00, "
                                "então bora que amanhã tem mais.")
    assert c["aviso"] and c["faltou"] == ["bora que"] and c["sobrou"] == ["eu"]


def test_uma_palavra_trocada_nao_avisa():
    c = vc.comparar_fala(TEXTO, "Fala rapaziada, hoje rodei 86 quilômetros em 5 horas e fiz 340 reais. A meta era 200, "
                                "então bora que bora que amanhã dei mais.")
    assert not c["aviso"] and c["faltou"] == ["tem"] and c["sobrou"] == ["dei"]


def test_frase_por_frase_so_no_voxcpm2():
    assert vc.MOTORES["voxcpm2"]["por_frase"] and not vc.MOTORES["chatterbox"]["por_frase"]
    assert vc.partes(TEXTO, 200, juntar=False) == [
        "Fala rapaziada! Hoje rodei oitenta e seis quilômetros em cinco horas e fiz trezentos e quarenta reais.",
        "A meta era duzentos, então bora que bora, que amanhã tem mais."]
    assert vc.partes(TEXTO) == [TEXTO]
    assert "qwen3" not in vc.MOTORES
