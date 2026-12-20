"""Nomes de anexo seguros para o Windows e regras de tipo/tamanho do "Relatar problema"."""
import pytest

from cortes_app import diagnostico as dg


@pytest.mark.parametrize("entrada,saida", [
    ("..\\..\\x.png", "x.png"), ("../../etc/y.PNG", "y.png"), ("CON.png", "_CON.png"), ("nul.txt", "_nul.txt"),
    ("com1.tar.zip", "_com1.tar.zip"), ("LPT9.log", "_LPT9.log"), ("a<b>:c?.webp", "a_b__c_.webp"),
    ("print .png", "print.png"), ("relato. ", "relato"), ("C:\\Users\\Fulana\\Desktop\\tela.jpg", "tela.jpg"),
    ("", "anexo"), ("\x00\x01.png", "anexo.png"),
])
def test_nome_seguro(entrada, saida):
    assert dg.nome_seguro(entrada) == saida


def test_nome_longo_mantem_extensao():
    n = dg.nome_seguro("x" * 300 + ".jpeg")
    assert len(n) <= 80 and n.endswith(".jpeg")


def test_tipos_e_limites():
    assert dg.tipo_anexo("a.PNG") == "imagem" and dg.tipo_anexo("a.3ga") == "arquivo"
    for proibido in ("a.exe", "a.bat", "a.ps1", "a.js", "a"):
        with pytest.raises(dg.ErroRelato):
            dg.tipo_anexo(proibido)
    dg.validar_anexos([("a.png", dg.LIMITE_IMAGEM), ("b.mp4", dg.LIMITE_OUTRO)])
    with pytest.raises(dg.ErroRelato, match="10 MB"):
        dg.validar_anexos([("a.png", dg.LIMITE_IMAGEM + 1)])
    with pytest.raises(dg.ErroRelato, match="25 MB"):
        dg.validar_anexos([("a.mov", dg.LIMITE_OUTRO + 1)])
    with pytest.raises(dg.ErroRelato, match="60 MB"):
        dg.validar_anexos([("a.mp4", dg.LIMITE_OUTRO)] * 3)
    with pytest.raises(dg.ErroRelato, match="6 anexos"):
        dg.validar_anexos([("a.png", 1)] * 7)


def test_pasta_do_relato_so_dentro_de_relatos():
    assert dg.pasta_do_relato("..") is None
    assert dg.pasta_do_relato("relato_20260101_000000/..") is None
    assert dg.pasta_do_relato("relato_99999999_999999") is None
