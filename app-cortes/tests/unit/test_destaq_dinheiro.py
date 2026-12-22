"""achar_dinheiro com "R$" escrito, sem contar o mesmo valor duas vezes e sem mudar o que já era achado."""
import pytest

from cortes_app import efeitos

# Frases sem "R$" e o que o código da versão 82f0b42 achava nelas: nada pode mudar.
DE_ANTES = [
    ("ganhei 300 reais hoje", [(0.4, "R$ 300")]),
    ("deu 1.200 reais", [(0.4, "R$ 1.200")]),
    ("foi 80 conto", [(0.4, "R$ 80")]),
    ("100 pau", [(0.0, "R$ 100")]),
    ("2 mil reais", [(0.0, "R$ 2 mil")]),
    ("2 mil", []),
    ("8,50 reais de troco", [(0.0, "R$ 8,50")]),
    ("custa 340 e poucos reais", [(0.4, "R$ 340+")]),
    ("trezentos e quarenta reais", [(0.0, "R$ 340")]),
    ("mil e oito e sessenta e nove reais", [(0.0, "R$ 1.008,69")]),
    ("ganhei 50 reais e depois 80 reais", [(2.0, "R$ 80")]),
    ("50 reais agora . . . . . . . . . . . 80 reais", [(0.0, "R$ 50"), (5.6, "R$ 80")]),
    ("faço 2 reais o quilômetro", [(0.4, "R$ 2/km")]),
    ("143 km rodados", []),
    ("12 corridas em 14 horas", []),
    ("meta de 30 mil reais no ano", [(0.8, "R$ 30 mil")]),
    ("cinquenta conto", [(0.0, "R$ 50")]),
    ("0 reais", []),
    ("200.000 reais", []),
    ("dois milhões de reais", [(0.0, "R$ 2.000.000")]),
    ("30 reais e cinquenta", [(1.2, "R$ 50")]),
    ("são 11:30 da manhã", []),
    ("gastei 1.008,69 reais", [(0.4, "R$ 1.008,69")]),
    ("8, 50 reais", [(0.0, "R$ 8,50")]),
    ("trezentos pila", [(0.0, "R$ 300")]),
    ("ganhei 340 seguidores", []),
]


def _achar(frase, confianca=False):
    """Cada palavra dura 0,3 s, uma a cada 0,4 s. confianca: o 4º campo muda de palavra para palavra, como na
    transcrição crua."""
    pal = [(i * 0.4, i * 0.4 + 0.3, p, 0.9 - 0.01 * i if confianca else 1) for i, p in enumerate(frase.split("|"))]
    return [(round(t, 1), x) for t, x in efeitos.achar_dinheiro(pal)]


@pytest.mark.parametrize("frase,antes", DE_ANTES)
@pytest.mark.parametrize("confianca", [False, True])
def test_sem_cifrao_igual_a_antes(frase, antes, confianca):
    if not confianca or ", " not in frase:                     # "8, 50" em confianças diferentes nunca foi colado
        assert _achar(frase.replace(" ", "|"), confianca) == antes


@pytest.mark.parametrize("confianca", [False, True])
@pytest.mark.parametrize("frase,quer", [
    ("R$50", [(0.0, "R$ 50")]), ("R$ 50", [(0.0, "R$ 50")]), ("ganhei|R$|50|hoje", [(0.4, "R$ 50")]),
    ("R|$50", [(0.0, "R$ 50")]), ("R|$|50", [(0.0, "R$ 50")]), ("fiz|R$ 300,", [(0.4, "R$ 300")]),
    ("R$ 50|reais", [(0.0, "R$ 50")]), ("R$|50|reais", [(0.0, "R$ 50")]), ("R$50,00", [(0.0, "R$ 50")]),
    ("R$ 1.008,69", [(0.0, "R$ 1.008,69")]), ("R$|1.008|,69", [(0.0, "R$ 1.008,69")]),
    ("R$|1.008,69|reais", [(0.0, "R$ 1.008,69")]), ("R$|2|mil", [(0.0, "R$ 2.000")]),
    ("R$ 2|mil|reais", [(0.0, "R$ 2.000")]), ("R$ 2,5|mil", [(0.0, "R$ 2,50 mil")]),
    ("R$ 2|milhões", [(0.0, "R$ 2.000.000")]), ("R$ 3|o|km", [(0.0, "R$ 3/km")]), ("R$ 100|pau", [(0.0, "R$ 100")]),
    ("R$ 0", []), ("R$", []), ("R$|mano", []),
    ("R$ 50|e|R$ 80", [(0.8, "R$ 80")]),                       # menos de 4 s: fica o mais recente, nunca "50,80"
    ("R$ 50|a|b|c|d|e|f|g|h|i|j|k|R$ 80", [(0.0, "R$ 50"), (4.8, "R$ 80")])])
def test_com_cifrao(frase, quer, confianca):
    assert _achar(frase, confianca) == quer


def test_cada_valor_uma_vez_mesmo_sem_a_regra_dos_4_segundos():
    for frase in ("R$ 50|reais", "R$|1.008,69|reais", "R$|2|mil|reais", "R$|50"):
        pal = [(i * 0.4, i * 0.4 + 0.3, p, 1) for i, p in enumerate(frase.split("|"))]
        assert len(efeitos.achar_dinheiro(pal, espaco=0.0)) == 1, frase
