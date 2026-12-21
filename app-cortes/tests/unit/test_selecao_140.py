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
    "Meu salário de estagiário é pouco, por isso eu rodo de Uber.",
    "Eu pago o aluguel com o Uber.",
])
def test_financas_do_proprio_criador_nao_pedem_consentimento(frase):
    assert not H.vida_de_terceiro([frase])


@pytest.mark.parametrize("frase", [
    "o cara ganhava 2 mil, passou pra ganhar quase 8 mil",
    "ela tá devendo o aluguel faz três meses",
    "o passageiro me contou que é aposentado e ganha pouco",
    "o marido dela foi demitido semana passada",
    "Meu amigo tá desempregado e devendo o aluguel.",
    "A minha mãe tá doente, gente.",
    "Meu pai foi demitido ontem.",
    "O passageiro falou do divórcio dele e do salário.",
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
    ("ganhei muito dinheiro em dois mil e vinte", "2020"),
    ("o carro é dois mil e quinze", "2015"),
    ("paguei o IPVA de dois mil e vinte e quatro", "2024"),
    ("fiz dois mil e cem essa semana", "R$ 2.100"),
    ("a meta de dois mil e quinhentos", "R$ 2.500"),                     # meta é sempre dinheiro
    ("fechei o mês de novembro com dois mil e cinquenta", "R$ 2.050"),   # verbo de valor 6 palavras antes
    ("comprei um celular de dois mil", "R$ 2.000"),                      # "comprei" é valor, não contexto de ano
    ("comprei o carro dois mil e dezoito", "2018"),                      # ...mas "carro" colado ainda é ano
    ("nasci em mil novecentos e noventa", "1990"),
    ("o modelo dois mil e vinte e dois", "2022"),
    ("no ano de dois mil e dez", "2010"),
    ("desde dois mil e dezenove eu rodo", "2019"),
])
def test_ano_x_dinheiro(frase, esperado):
    assert [x[2] for x in N.converter_palavras(_pal(frase))] == [esperado]


def test_ganhei_valor_e_ano_na_mesma_frase():
    assert [x[2] for x in N.converter_palavras(_pal("ganhei dois mil e quarenta em dois mil e vinte e cinco"))] \
        == ["R$ 2.040", "2025"]


def test_longo_rebaixado_so_entra_por_falta_e_com_aviso_certo():
    from cortes_app import selecionar as S
    def c(id_, forca, longo=False, reb=False):
        return {"id": id_, "forca": forca, "longo": longo, "aprovado": True,
                "avisos": ["Rebaixado para a reserva: o final não fechou."] if reb else []}
    cortes = [c("L1", 90, True, True), c("L2", 85, True), c("L3", 60, True), c("A", 70), c("B", 50)]
    S.separar_reservas(cortes, {"cortes_por_lote": 5, "cortes_longos": 2})
    por = {x["id"]: x for x in cortes}
    assert not por["L2"]["reserva"] and not por["L3"]["reserva"]          # longos limpos ganham a vaga
    assert not por["L1"]["reserva"]                                       # entra só porque faltou corte
    assert por["L1"]["avisos"] == ["Ficou na fila por falta de outro corte; confira o final: o final não fechou."]
    cortes = [c("L1", 90, True, True), c("L2", 85, True), c("L3", 60, True), c("A", 70), c("B", 50), c("X", 40)]
    S.separar_reservas(cortes, {"cortes_por_lote": 5, "cortes_longos": 2})
    por = {x["id"]: x for x in cortes}
    assert por["L1"]["reserva"] and por["L1"]["avisos"][0].startswith("Rebaixado para a reserva")


def test_hashtags_por_canal_e_padrao_antigo():
    from cortes_app import canais
    cfg = {"canal": "danilo", "canal_padrao": "danilo", "canais": [{"id": "danilo"}, {"id": "jogos"}],
           "hashtags": "#motoristadeaplicativo #uber #99pop #humor #fyp"}
    canais.migrar(cfg)              # 1.7.2: a lista global antiga foi para o canal padrão na migração
    novo = H.hashtags_do_canal(cfg)
    assert "#99pop" not in novo and "#humor" not in novo and "#uber" in novo     # padrão antigo → padrão novo
    assert H.hashtags_do_canal(dict(cfg, canal="jogos")) == ""                   # outro canal: sem as de motorista
    assert "#uber" not in H.hashtags_do_canal(dict(cfg, _texto_lote="hoje eu rodei na 99"))   # padrão: não dita sai
    editado = {"canal": "danilo", "canais": [{"id": "danilo", "hashtags": "#minha #lista #99pop"}]}
    assert H.hashtags_do_canal(editado) == "#minha #lista #99pop"                # lista editada nunca é trocada
    assert H.hashtags_do_canal(dict(editado, _texto_lote="hoje só Uber")) == "#minha #lista #99pop"   # editada: intacta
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


def test_vocabulario_nao_mistura_lotes():
    def v(caminho, frases):
        pal, t = [], 0.0
        for fr in frases:
            for w in fr.split():
                pal.append([t, t + 0.3, w, 0.6]); t += 0.4
        return {"caminho": caminho, "transcricao": {"palavras": pal, "segmentos": []}}
    H._vocabulario.__dict__.pop("cache", None)
    assert "roletar" in H._vocabulario({"V1": v("a.mp4", ["vou roletar", "bora roletar"])})
    assert "xyzbla" in H._vocabulario({"V1": v("b.mp4", ["xyzbla aqui", "xyzbla de novo"])})


def test_nome_liberado_de_varias_palavras():
    v = {"id": "V1", "transcricao": {"palavras": [[0, .4, "pegar", .9], [.4, .8, "a", .9], [.8, 1.2, "Ana", .9],
                                                   [1.2, 1.6, "Paula", .9], [1.6, 2.0, "agora", .9]],
                                      "segmentos": [{"ini": 0, "fim": 2, "texto": "pegar a Ana Paula agora"}],
                                      "duracao": 2.0}}
    c = {"trechos": [{"video": "V1", "inicio": 0, "fim": 2}]}
    H._ocultar(c, {"V1": v}, {"canal": "c1", "canais": [{"id": "c1", "nomes_liberados": ["Ana Paula"]}]})
    assert not [o for o in c["ocultar"] if o["acao"] == "bipar"]
