"""Seleção 1.4.0: vida privada de terceiro × finanças do próprio criador, ano × dinheiro, hashtags por canal e
nomes liberados do canal."""
import pytest

from cortes_app import heuristica as H, numeros as N

pytestmark = pytest.mark.rapido


@pytest.mark.parametrize("frase", [
    "meu salário de estagiário na Mercedes é dois mil e com o Uber eu pago o aluguel",
    "esse mês eu tô devendo o cartão, minha dívida tá alta",
    "eu ganhava dois mil, hoje eu faço cinco no Uber",
    "a gente paga o aluguel com a grana das corridas",
])
def test_financas_do_proprio_criador_nao_pedem_consentimento(frase):
    assert not H.vida_de_terceiro([frase])


@pytest.mark.parametrize("frase", [
    "o cara ganhava 2 mil, passou pra ganhar quase 8 mil",
    "ela tá devendo o aluguel faz três meses",
    "o passageiro me contou que é aposentado e ganha pouco",
    "o marido dela foi demitido semana passada",
])
def test_vida_de_terceiro_pede_consentimento(frase):
    assert H.vida_de_terceiro([frase])


def _pal(t):
    return [[i * 0.4, i * 0.4 + 0.3, w, 0.9] for i, w in enumerate(t.split())]


@pytest.mark.parametrize("frase, esperado", [
    ("essa semana eu faturei dois mil e cinquenta", "R$ 2.050"),
    ("paguei dois mil e cem no conserto", "R$ 2.100"),
    ("fechei a semana com mil novecentos e oitenta", "R$ 1.980"),
    ("em dois mil e vinte eu comecei", "2020"),
    ("tô com cem por cento de bateria", "100%"),
    ("rodei duzentos quilômetros", "200"),
])
def test_ano_x_dinheiro(frase, esperado):
    assert [x[2] for x in N.converter_palavras(_pal(frase))] == [esperado]


def test_hashtags_por_canal_e_padrao_antigo():
    cfg = {"canal": "danilo", "canal_padrao": "danilo", "canais": [{"id": "danilo"}, {"id": "jogos"}],
           "hashtags": "#motoristadeaplicativo #uber #99pop #humor #fyp"}
    novo = H.hashtags_do_canal(cfg)
    assert "#99pop" not in novo and "#humor" not in novo and "#uber" in novo     # padrão antigo → padrão novo
    assert H.hashtags_do_canal(dict(cfg, canal="jogos")) == ""                   # outro canal: sem as de motorista
    editado = dict(cfg, hashtags="#minha #lista #99pop")
    assert H.hashtags_do_canal(editado) == "#minha #lista #99pop"                # lista editada nunca é trocada
    assert "#99pop" not in H.hashtags_do_canal(dict(editado, _texto_lote="hoje só Uber"))   # plataforma não dita
    migrado = dict(cfg, canais=[{"id": "danilo", "hashtags": "#a"}, {"id": "jogos"}])
    assert H.hashtags_do_canal(migrado) == "#a" and H.hashtags_do_canal(dict(migrado, canal="jogos")) == ""


def test_nome_liberado_e_cena_encenada_nao_bipam():
    v = {"id": "V1", "transcricao": {"palavras": [[0, .4, "vou", .9], [.4, .8, "pegar", .9], [.8, 1.2, "a", .9],
                                                   [1.2, 1.6, "Ana", .9], [1.6, 2.0, "agora", .9]],
                                      "segmentos": [{"ini": 0, "fim": 2, "texto": "vou pegar a Ana agora"}],
                                      "duracao": 2.0}}
    cfg = {"canal": "c1", "canais": [{"id": "c1"}]}
    assert H._nomes_terceiros(v, cfg) == {"ana"}
    assert H._nomes_terceiros(v, dict(cfg, canais=[{"id": "c1", "nomes_liberados": ["Ana"]}])) == set()
    c = {"trechos": [{"video": "V1", "inicio": 0, "fim": 2}]}
    H._ocultar(c, {"V1": v}, dict(cfg, cenas_encenadas=True))
    assert not [o for o in c["ocultar"] if o["motivo"] == "nome"]
