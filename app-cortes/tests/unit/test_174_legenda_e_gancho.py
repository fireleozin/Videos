"""1.7.4 (crítico visual): a legenda da Edição 16:9 deixava a última palavra sozinha ("…do zero depois dos 40" / "anos.")
e o gancho de canal novo cortava dos dois lados uma palavra muito comprida. Falas inventadas."""
import re

import pytest

from cortes_app import config, legendas as L


def _palavras(texto: str) -> list:
    out, t = [], 0.3
    for w in texto.split():
        out.append((round(t, 2), round(t + 0.3, 2), w, 0))
        t += 0.36
    return out


def _legendas_169(tmp_path, texto: str, motorista: bool) -> list:
    arq = tmp_path / "l.ass"
    ap = config.aparencia(config.carregar())
    L.gerar_ass(_palavras(texto), 60.0, "", ap, "cinema", {}, str(arq), largura=1920, altura=1080, motorista=motorista)
    linhas = [x.split(",", 9)[9] for x in arq.read_text(encoding="utf-8").splitlines() if x.startswith("Dialogue") and ",Frase," in x]
    return [x.replace("\\N", " ") for x in linhas]


FRASES = [
    "Hoje a conversa aqui em casa é sobre como a gente pode começar tudo de novo do zero depois dos 40 anos. "
    "Eu larguei tudo com 30 anos para estudar música, e todo mundo achou loucura.",
    "Ela disse que a gente ia precisar de mais ou menos uns dois mil e quinhentos reais para arrumar o telhado inteiro.",
    "A gente foi andando sem parar porque o caminho era muito mais comprido do que parecia no mapa e ninguém avisou que "
    "tinha uma subida enorme no final com vento contra e chuva fina o tempo todo na cara de quem estava na frente",
    "O curso inteiro com o material e as aulas de reforço custou para a minha família naquele ano exatamente 900 reais."]
_NUMERO = re.compile(r"(?:\d[\d.,]*|dois|mil|quinhentos)$", re.I)


@pytest.mark.parametrize("texto", FRASES)
def test_frase_comprida_nao_deixa_palavra_sozinha_nem_separa_o_numero(app_isolado, tmp_path, texto):
    partes = _legendas_169(tmp_path, texto, motorista=False)
    assert " ".join(partes) == texto.replace("dois mil e quinhentos", "2.500")       # nada some nem muda de ordem
    assert len(partes) >= 2
    for p in partes:
        assert len(p) <= 84, p
        assert len(p.split()) >= 3, partes
        assert not _NUMERO.search(p), partes              # "40" / "anos", "900" / "reais"


def test_frase_que_cabe_fica_inteira_e_o_corte_prefere_a_virgula(app_isolado, tmp_path):
    curta = "O contrato pagava bem, mas eu perdia o direito de escolher as minhas músicas."
    assert _legendas_169(tmp_path, curta, motorista=False) == [curta]
    longa = "Eu passei a manhã inteira procurando a chave do portão, e ela estava no bolso da mesma calça que eu usava."
    assert _legendas_169(tmp_path, longa, motorista=False)[0].endswith("portão,")


def test_canal_de_motorista_continua_com_as_legendas_de_sempre(app_isolado, tmp_path):
    """O canal do Danilo sai igual à 1.7.3: a frase enche a legenda até a última palavra que cabe."""
    partes = _legendas_169(tmp_path, FRASES[0], motorista=True)
    assert partes == ["Hoje a conversa aqui em casa é sobre como a gente pode começar tudo de novo do zero",
                      "depois dos 40 anos. Eu larguei tudo com 30 anos para estudar música, e todo mundo",
                      "achou loucura."]


@pytest.mark.parametrize("titulo", ["Contrarrevolucionariamente ele respondeu", "Anticonstitucionalissimamente falando",
                                    "K" * 42, "Olha que otorrinolaringologista", "Pneumoultramicroscopicossilicovulcanoconiót"])
@pytest.mark.parametrize("largura,altura", [(1080, 1920), (720, 1280), (1920, 1080)])
def test_gancho_com_palavra_enorme_cabe_na_tela(app_isolado, tmp_path, titulo, largura, altura):
    arq = tmp_path / "g.ass"
    ap = config.mesclar(config.aparencia(config.carregar()), {"titulo": {"estilo": "atual"}})
    L.gerar_ass([], 4.0, titulo, ap, "cinema", {}, str(arq), largura=largura, altura=altura, mostrar_legendas=False)
    linhas = [x for x in arq.read_text(encoding="utf-8").splitlines() if x.startswith("Dialogue") and ",Tit," in x]
    assert linhas and "".join(re.sub(r"\{.*?\}", "", x.split(",", 9)[9]) for x in linhas).replace(" ", "") == \
        titulo.upper().replace(" ", "")
    for x in linhas:
        corpo = x.split(",", 9)[9]
        tam = int(re.search(r"\\fs(\d+)", corpo).group(1))
        larg = L._fonte_pil(tam).getlength(re.sub(r"\{.*?\}", "", corpo)) + 0.9 * tam      # com a folga da caixa
        assert larg <= 0.87 * largura, (tam, larg)
