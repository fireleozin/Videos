"""Conferência de volta do chat: segura a resposta que não bate com a frase e deixa passar a que bate.

`ERRADOS` e `CERTOS` são pares (contexto, frase, operações) escritos à mão, sem olhar o intérprete: 25 erros plausíveis
em cada uma das 8 regras, e 150 pedidos certos variados, muitos do jeito que a voz dita (sem aspas nem pontuação)."""
import copy
import json
import time

import pytest

import destaq_medidor as M
from cortes_app.destaq import conferencia as C
from cortes_app.destaq import ops as O

CTX = json.loads((M.DADOS / "contextos.json").read_text(encoding="utf-8"))
NOMES = {"m": "motorista", "p": "podcast", "r": "receita", "j": "jogos", "v": "vlog"}


# ------------------------------------------------------------------ jeito curto de escrever operações
def _em(op, v, s, d, **k):
    return [{"op": op, "video": v, "inicio": s, "_d": d, **k}]                 # v None = na agulha


def T(texto, v=None, s=None, d=2.5, **k):
    return _em("texto.inserir", v, s, d, texto=texto, **{"estilo": "contorno", **k})


def E(tipo, v=None, s=None, d=None, **k):
    return _em("efeito.inserir", v, s, d or O.EFEITOS[tipo]["dur"], tipo=tipo, **k)


def S(nome, v=None, s=None, d=2.0, **k):
    return _em("midia.inserir", v, s, d, origem="meme", ref="tst_x1", midia="som", nome=nome, **k)


def J(nome, v=None, s=None, **k):
    return _em("midia.inserir", v, s, 1.5, origem="emoji", ref=nome, midia="imagem", nome=nome, **k)


def L(chave, valor):
    return [{"op": "regra.definir", "chave": "legenda." + chave, "valor": valor}]


def AP(*ids):
    return [{"op": "item.apagar", "id": i} for i in ids]


def MT(i, **k):
    return [{"op": "texto.mudar", "id": i, **k}]


def ME(i, **k):
    return [{"op": "efeito.mudar", "id": i, **k}]


def MM(i, **k):
    return [{"op": "midia.mudar", "id": i, **k}]


def MV(i, v, a, b):
    return [{"op": "item.mover", "id": i, "video": v, "inicio": a, "fim": b}]


def MU(**k):
    return [{"op": "musica.mudar", "id": "m1", **k}]


SEM_MUSICA = [{"op": "musica.apagar", "id": "m1"}]


def CO(v, a, b):
    return [{"op": "trecho.cortar", "video": v, "inicio": a, "fim": b}]


def VO(v, a, b, db):
    return [{"op": "volume.definir", "video": v, "inicio": a, "fim": b, "ganho_db": db}]


def ES(v, a, b, ligado=True):
    return [{"op": "legenda.esconder", "video": v, "inicio": a, "fim": b, "ligado": ligado}]


def RI(v, a, b, texto):
    return [{"op": "fala.riscar", "video": v, "inicio": a, "fim": b, "texto": texto}]


def TR(de, para, **k):
    return [{"op": "legenda.trocar", "de": de, "para": para, **(k or {"todas": True})}]


def PA(jeito, **k):
    return [{"op": "pausas.definir", "jeito": jeito, **k}]


def montar(c, frase, ops, muda=None, tipo="aplicado"):
    ctx = M.montar_ctx(CTX[NOMES[c]], muda)
    prontas = []
    for o in copy.deepcopy(ops):
        if "_d" in o:
            if o["video"] is None:
                o["video"], o["inicio"] = ctx["agulha"]["video"], ctx["agulha"]["s"]
            o["fim"] = round(o["inicio"] + o.pop("_d"), 3)
        prontas.append(o)
    r = {"tipo": tipo, "resumo": "Pronto.", "ops": prontas, "ir_para": None, "opcoes": [], "todas": False, "pergunta": "",
         "guardado": None, "botoes": [], "regra": None, "partes": []}
    return frase, r, ctx


ERRADOS = {
    "verbo": [
        ("m", "depois eu tiro essa música", SEM_MUSICA),
        ("m", "não tira a música", SEM_MUSICA),
        ("m", "e se eu tirar a música", SEM_MUSICA),
        ("m", "você acha que fica bom tirar a música", SEM_MUSICA),
        ("m", "ontem eu apaguei o texto dia 12", AP("i1")),
        ("m", "essa música tá horrível", SEM_MUSICA),
        ("r", "mais pra frente eu corto o começo", CO("V1", 0, 5)),
        ("j", "não apaga o vitória", AP("i3")),
        ("j", "nem pensa em cortar de 1:00 a 1:10", CO("V1", 60, 70)),
        ("j", "será que vale a pena cortar de 1:00 a 1:10", CO("V1", 60, 70)),
        ("v", "tira nada não deixa o texto chegamos", AP("i1")),
        ("v", "amanhã eu boto um zoom aqui", E("zoom")),
        ("v", "ainda não decidi se tiro o zoom", AP("i3")),
        ("p", "nunca corta a parte do prejuízo", CO("V1", 543.7, 547)),
        ("p", "eu já tinha colocado um texto escrito marina", T("marina")),
        ("p", "como que eu faço pra tirar a legenda", L("ligada", False)),
        ("m", "copia o texto meta batida pra cá", AP("i4")),
        ("m", "gostei do zoom", AP("i2")),
        ("r", "por que a música tá baixa", MU(volume="medio")),
        ("r", "se ficar ruim a gente tira as palmas", AP("i3")),
        ("j", "tava pensando em botar um zoom aqui", E("zoom")),
        ("j", "aumenta o texto vitória", AP("i3")),
        ("v", "deixa a música quieta não mexe nela", SEM_MUSICA),
        ("v", "quase cortei de 0:10 a 0:15", CO("V1", 10, 15)),
        ("m", "apaga o texto dia 12", MT("i1", tamanho=120)),
    ],
    "objeto": [
        ("m", "tira a música", AP("i2")),
        ("m", "aumenta o texto dia 12", L("tamanho", 120)),
        ("m", "deixa a legenda amarela", MT("i4", cor="#FFD400")),
        ("m", "tira o zoom", AP("i3")),
        ("m", "tira o texto", AP("i4"), {"ultimo": None}),
        ("m", "apaga ele", AP("i1"), {"selecionado": "i4", "ultimo": "i1"}),
        ("m", "abaixa a risada", MU(volume="baixo")),
        ("r", "abaixa a música", MM("i3", volume_db=-4)),
        ("r", "aumenta a legenda", MT("i1", tamanho=120)),
        ("r", "bota uma transição aqui", E("zoom")),
        ("r", "coloca palmas aqui", E("tremor")),
        ("j", "tira o zoom", AP("i2")),
        ("j", "aumenta a buzina", MT("i3", tamanho=120)),
        ("j", "treme a tela aqui", E("zoom")),
        ("j", "deixa ele azul", MT("i3", cor="#3FA9FF"), {"selecionado": "i1", "ultimo": "i3"}),
        ("j", "congela a imagem aqui", E("tremor")),
        ("j", "bota um som de susto aqui", T("susto")),
        ("v", "tira o texto chegamos", AP("i3")),
        ("v", "tira a gargalhada", SEM_MUSICA),
        ("v", "deixa o texto chegamos vermelho", L("cor", "#FF4040")),
        ("v", "câmera lenta aqui", E("congelar")),
        ("p", "deixa o texto marina maior", MT("i2", tamanho=120)),
        ("p", "apaga o texto existe planilha", AP("i1")),
        ("p", "legenda com fundo", MT("i1", estilo="tarja")),
        ("p", "bota um replay aqui", E("congelar")),
    ],
    "sobra": [
        ("m", "deixa a legenda amarela com contorno preto", L("cor", "#FFD400")),
        ("m", "bota um texto grandona escrito bora aqui", T("bora")),
        ("m", "escreve bora trabalhar em vermelho aqui", T("bora trabalhar")),
        ("m", "escreve bora trabalhar aqui no canto direito", T("bora trabalhar")),
        ("m", "bota a risada do chaves aqui", S("Risada solta")),
        ("m", "zoom de 3 segundos aqui", E("zoom")),
        ("m", "legenda amarela e piscando", L("cor", "#FFD400")),
        ("m", "legenda maior com sombra", L("tamanho", 120)),
        ("r", "escreve pão quentinho aqui com letra cursiva", T("pão quentinho")),
        ("r", "acelera 8x de 1:30 a 1:40", E("velocidade", "V2", 6, 10, velocidade=2)),
        ("r", "bota um emoji de fogo girando aqui", J("fogo")),
        ("r", "legenda embaixo com fundo preto", L("altura", 80)),
        ("r", "bota palmas aqui bem baixinho", S("Palmas")),
        ("r", "coloca o texto pão caseiro em negrito", T("pão caseiro")),
        ("j", "zoom bem forte aqui", E("zoom")),
        ("j", "legenda verde neon tremendo", L("cor", "#3EE58A")),
        ("j", "bota um som de susto aqui com eco", S("Susto")),
        ("j", "treme a tela aqui por 2 segundos", E("tremor")),
        ("j", "aumenta o vitória e coloca borda branca", MT("i3", tamanho=120)),
        ("v", "deixa o texto chegamos azul e gigante", MT("i1", cor="#3FA9FF")),
        ("v", "escreve que vista aqui embaixo", T("que vista")),
        ("v", "bota replay 3 vezes aqui", E("replay")),
        ("p", "escreve obrigado em amarelo aqui em cima", T("obrigado", cor="#FFD400")),
        ("p", "legenda com 2 palavras por vez", L("palavras_por_vez", 3)),
        ("p", "zoom aqui no rosto da marina girando", E("zoom")),
    ],
    "momento": [
        ("m", "bota um zoom no refrão", E("zoom")),
        ("m", "escreve cansado quando eu chegar em casa", T("cansado")),
        ("m", "treme a tela na freada", E("tremor")),
        ("m", "bota risada na hora do assalto", S("Risada solta")),
        ("m", "escreve partiu em 2:00", T("partiu", "V1", 80)),
        ("m", "escreve partiu no começo", T("partiu")),
        ("m", "corta de 1:00 a 1:10", CO("V1", 100, 110)),
        ("m", "corta de 1:00 a 1:10", CO("V1", 60, 65)),
        ("m", "zoom quando eu falo caraca o calor", E("zoom", "V1", 151.9)),
        ("r", "bota um zoom quando o pão sai do forno", E("zoom")),
        ("r", "escreve olha isso no final", T("olha isso")),
        ("r", "congela na hora da farinha caindo", E("congelar")),
        ("r", "bota palmas quando ficar pronto", S("Palmas")),
        ("j", "treme quando a granada explode", E("tremor")),
        ("j", "bota um susto na segunda vez que eu falo matei", S("Susto", "V1", 123.6)),
        ("j", "zoom na batalha final", E("zoom")),
        ("j", "escreve gg no fim", T("gg")),
        ("j", "muta de 3:00 a 3:05", VO("V1", 200, 205, -60)),
        ("v", "bota suspense quando o garçom chega", S("Suspense")),
        ("v", "escreve socorro na gaivota", T("socorro")),
        ("v", "zoom na placa da pousada", E("zoom")),
        ("v", "escreve dia dois no meio da viagem", T("dia dois")),
        ("p", "zoom no milagre", E("zoom")),
        ("p", "bota palmas quando ela fala da família", S("Palmas")),
        ("p", "treme a tela em 10:00", E("tremor", "V1", 700)),
    ],
    "texto": [
        ("m", "escreve bolo da tia cida aqui", T("bolo")),
        ("m", "escreve rodrigo e cida aqui", T("rodrigo")),
        ("m", "escreve meta batida aqui mano", T("meta batida aqui mano")),
        ("m", "bota escrito corre de sexta por favor", T("corre de sexta por favor")),
        ("m", "escreve dia de luta dia de glória", T("dia de luta")),
        ("m", "bota um texto aqui dizendo hoje rendeu", T("dizendo hoje rendeu")),
        ("m", "escreve em cima bora trabalhar", T("em cima bora trabalhar")),
        ("m", "troca tres sentos por trezentos e cinquenta na legenda", TR("tres sentos", "trezentos")),
        ("r", "escreve farinha sal e fermento aqui", T("farinha")),
        ("r", "coloca o título pão da vovó maria", T("maria")),
        ("r", "escreve 180 graus por 40 minutos aqui", T("180 graus")),
        ("r", "escreve cortar em fatias finas aqui", T("fatias finas")),
        ("r", "muda o texto pão caseiro pra pão da roça quentinho", MT("i1", texto="pão da roça")),
        ("j", "escreve quase morri de susto aqui", T("quase morri")),
        ("j", "escreve vem com o pai aqui", T("vem")),
        ("j", "bota o texto vitória suada em amarelo aqui", T("vitória suada em amarelo", cor="#FFD400")),
        ("j", "troca tuca por tuka da silva na legenda", TR("tuca", "tuka")),
        ("j", "escreve GG IZI aqui", T("GG")),
        ("v", "escreve praia com a bia aqui", T("praia")),
        ("v", "escreve sol mar e cerveja aqui", T("sol mar")),
        ("v", "bota aqui o texto melhor viagem da vida", T("melhor viagem")),
        ("v", 'escreve "bom dia praia" aqui', T("bom dia")),
        ("p", "escreve contrato é contrato em 10:00", T("contrato", "V1", 600)),
        ("p", "coloca escrito não tenha medo aqui", T("medo")),
        ("p", "escreve caio e marina aqui", T("caio e marina aqui")),
    ],
    "sentido": [
        ("m", "a legenda tá muito em cima", L("altura", 58)),
        ("m", "a legenda tá minúscula", L("tamanho", 80)),
        ("m", "o texto meta batida tá exagerado de grande", MT("i4", tamanho=130)),
        ("m", "abaixa a música", MU(volume="alto")),
        ("m", "a música tá baixa demais", MU(volume="baixo")),
        ("m", "sobe a legenda", L("altura", 80)),
        ("m", "a legenda tá grande demais", L("tamanho", 130)),
        ("m", "a risada tá muito alta", MM("i3", volume_db=4)),
        ("r", "tá rápido demais", ME("i2", velocidade=3.0)),
        ("r", "não dá pra ouvir a música", MU(volume="baixo", ajuste=-20)),
        ("r", "a legenda ficou pequena", L("tamanho", 80)),
        ("r", "acelera mais", ME("i2", velocidade=1.5)),
        ("r", "diminui o texto pão caseiro", MT("i1", tamanho=120)),
        ("j", "a buzina tá estourando de alta", MM("i1", volume_db=4)),
        ("j", "o texto vitória tá pequeno", MT("i3", tamanho=80)),
        ("j", "não dá pra ler a legenda de tão pequena", L("tamanho", 80)),
        ("j", "zoom mais fraco", ME("i4", intensidade="forte")),
        ("j", "a legenda tá muito embaixo", L("altura", 80)),
        ("v", "a música tá altíssima", MU(volume="alto", ajuste=20)),
        ("v", "aumenta a música", MU(volume="medio")),
        ("v", "aumenta o som de 1:00 a 1:10", VO("V1", 60, 70, -10)),
        ("v", "desce a legenda", L("altura", 58)),
        ("p", "o texto marina tá enorme", MT("i1", tamanho=130)),
        ("p", "diminui a legenda", L("tamanho", 120)),
        ("p", "a voz tá baixinha de 5:00 a 5:10", VO("V1", 300, 310, -10)),
    ],
    "quantidade": [
        ("m", "tira a música e aumenta a legenda", SEM_MUSICA),
        ("m", "apaga todos os textos", AP("i1")),
        ("m", "apaga os dois textos", AP("i4")),
        ("m", "bota um zoom e treme a tela aqui", E("zoom")),
        ("m", "tira a música e a risada", SEM_MUSICA),
        ("m", "deixa a legenda maior e mais pra cima", L("tamanho", 120)),
        ("m", "toda vez que eu falo caraca bota um zoom", E("zoom", "V1", 151.9)),
        ("m", "legenda amarela e os valores em verde", L("cor", "#FFD400")),
        ("r", "tira a música e as palmas", AP("i3")),
        ("r", "sempre que eu falar olha isso dá um zoom", E("zoom", "V5", 5.2)),
        ("r", "congela aqui e escreve olha o ponto", E("congelar")),
        ("r", "aumenta a legenda depois tira a música", L("tamanho", 120)),
        ("j", "corta de 1:00 a 1:05 e de 2:00 a 2:05", CO("V1", 60, 65)),
        ("j", "tira o zoom e o tremor", AP("i4")),
        ("j", "em todas as vezes que eu falo matei bota um susto", S("Susto", "V1", 123.6)),
        ("j", "aumenta o vitória e deixa vermelho", MT("i3", tamanho=120)),
        ("j", "bota susto e zoom aqui", S("Susto")),
        ("v", "muta de 0:10 a 0:15 e corta de 0:20 a 0:25", VO("V1", 10, 15, -60)),
        ("v", "deixa a legenda azul e menor", L("cor", "#3FA9FF")),
        ("v", "tira tudo que é efeito e também a música", AP("i3")),
        ("v", "apaga o chegamos e a gargalhada", AP("i1")),
        ("p", "apaga os textos", AP("i2")),
        ("p", "muda os dois textos pra amarelo", MT("i1", cor="#FFD400")),
        ("p", "legenda sem caixa alta e com fundo", L("fundo", True)),
        ("p", "bota um zoom aqui e outro em 10:00", E("zoom")),
    ],
    "nulo": [
        ("r", "abaixa a música", MU(volume="baixo")),
        ("r", "acelera as pausas", PA("acelerar", velocidade=3.0)),
        ("m", "deixa as pausas como estão", PA("manter")),
        ("m", "música no volume médio", MU(volume="medio")),
        ("v", "música mais alta", MU(volume="alto")),
        ("v", "acelera as pausas em 2x", PA("acelerar", velocidade=2.0)),
        ("m", "deixa o texto meta batida verde", MT("i4", cor="#3EE58A")),
        ("j", "deixa o vitória amarelo", MT("i3", cor="#FFD400")),
        ("p", "deixa o texto marina com tarja", MT("i1", estilo="tarja")),
        ("m", "bota o texto dia 12 no alto", MT("i1", pos={"modo": "alta"})),
        ("j", "zoom médio", ME("i4", intensidade="media")),
        ("r", "deixa a velocidade em 2x", ME("i2", velocidade=2.0)),
        ("j", "deixa a buzina no volume normal", MM("i1", volume_db=0)),
        ("m", "muda o texto dia 12 pra dia 12", MT("i1", texto="DIA 12")),
        ("v", "deixa o texto chegamos no topo", MT("i1", pos={"modo": "alta"})),
        ("p", "muda o texto pra existe planilha", MT("i2", texto="EXISTE PLANILHA")),
        ("j", "deixa o vídeo deitado", [{"op": "formato.definir", "formato": "horizontal"}]),
        ("p", "deixa o vídeo na horizontal", [{"op": "formato.definir", "formato": "horizontal"}]),
        ("m", "deixa o vídeo em pé", [{"op": "formato.definir", "formato": "vertical"}]),
        ("m", "volta o som de 1:00 a 1:10", VO("V1", 60, 70, 0)),
        ("j", "mostra a legenda de 1:00 a 1:10", ES("V1", 60, 70, False)),
        ("p", "deixa as pausas normais", PA("manter")),
        ("m", "liga o zoom", [{"op": "item.ligar", "id": "i2", "ligado": True}]),
        ("v", "liga a música", [{"op": "item.ligar", "id": "m1", "ligado": True}]),
        ("j", "deixa o tremor médio", ME("i2", intensidade="media")),
    ],
}

CERTOS = [
    ("m", "tira a música", SEM_MUSICA), ("m", "pode tirar essa música por favor", SEM_MUSICA),
    ("m", "não quero mais essa música", SEM_MUSICA), ("m", "dá pra tirar a música", SEM_MUSICA),
    ("m", "tira essa música que tá chata demais", SEM_MUSICA), ("m", "vídeo sem música", SEM_MUSICA),
    ("m", "abaixa um pouco a música mano", MU(volume="baixo")), ("m", "a música tá alta demais", MU(volume="baixo")),
    ("m", "a música tá baixa", MU(volume="alto")), ("m", "aumenta a música aí", MU(volume="alto")),
    ("m", "não dá pra ouvir a música", MU(volume="alto")), ("m", "sobe o volume da música", MU(volume="alto")),
    ("m", "escreve META BATIDA", T("META BATIDA")), ("m", "escreve bora trabalhar aqui", T("bora trabalhar")),
    ("m", "escreve bolo da tia cida", T("bolo da tia cida")), ("m", "escreve rodrigo e cida aqui", T("rodrigo e cida")),
    ("m", "bota um texto escrito hoje rendeu", T("hoje rendeu")),
    ("m", "coloca aí na tela partiu aeroporto agora", T("partiu aeroporto")),
    ("m", "escreve bora em amarelo", T("bora", cor="#FFD400")),
    ("m", "escreve bora bem grande e amarelo aqui", T("bora", cor="#FFD400", tamanho=150)),
    ("m", "escreve hora do café quando eu falo parei no posto", T("hora do café", "V1", 285.1)),
    ("m", "quando eu falar trezentos conto escreve R$ 300", T("R$ 300", "V2", 5.5, estilo="dinheiro")),
    ("m", "escreve chegou patrão embaixo quando eu falo acorda aí", T("chegou patrão", "V2", 156.1, pos={"modo": "baixa"})),
    ("m", "título corre de sexta no começo", T("corre de sexta", "V1", 0.0)),
    ("m", "no final escreve valeu família", T("valeu família", "V3", 263.0)),
    ("m", "em 2:00 escreve partiu", T("partiu", "V1", 120.0)),
    ("m", "aos dois minutos bota um zoom", E("zoom", "V1", 120.0)),
    ("m", "zoom aqui", E("zoom")), ("m", "dá um zoom", E("zoom")), ("m", "mete um zoom na minha cara", E("zoom")),
    ("m", "zoom bem forte aqui pra dar impacto", E("zoom", intensidade="forte")),
    ("m", "zoom de 3 segundos aqui", E("zoom", d=3.0)), ("m", "treme a tela na freada", E("tremor", "V1", 212.6)),
    ("m", "dá uma tremida quando eu falo quase bati", E("tremor", "V1", 159.1)),
    ("m", "câmera lenta de 2:30 a 2:35", E("velocidade", "V1", 150.0, 5.0, velocidade=0.5)),
    ("m", "acelera 4x de 3:00 a 3:20 que tá parado", E("velocidade", "V1", 180.0, 20.0, velocidade=4.0)),
    ("m", "bota uma risada quando ele fala que eu ri demais", S("Risada solta", "V2", 161.6)),
    ("m", "som de caixa registradora no pix", S("Caixa registradora", "V1", 412.3)),
    ("m", "bota um susto aqui", S("Susto")), ("m", "emoji de fogo aqui", J("fogo")),
    ("m", "corta de 1:00 a 1:10", CO("V1", 60, 70)), ("m", "corta do um minuto até um minuto e dez", CO("V1", 60, 70)),
    ("m", "tira os primeiros 5 segundos", CO("V1", 0, 5)), ("m", "corta isso", CO("V1", 285.1, 287.6)),
    ("m", "corta essa parte que ficou ruim", CO("V1", 285.1, 287.6)),
    ("m", "corta de 1:00 a 1:05 e de 2:00 a 2:05", CO("V1", 60, 65) + CO("V1", 120, 125)),
    ("m", "legenda amarela", L("cor", "#FFD400")), ("m", "deixa a legenda maior", L("tamanho", 120)),
    ("m", "a legenda tá minúscula", L("tamanho", 120)), ("m", "a legenda tá muito em cima", L("altura", 78)),
    ("m", "não tô conseguindo ler a legenda aumenta ela", L("tamanho", 120)),
    ("m", "sobe um pouco a legenda que tá tampando a boca", L("altura", 63)),
    ("m", "legenda maior e mais pra cima", L("tamanho", 120) + L("altura", 58)),
    ("m", "os valores em verde", L("dinheiro", {"cor": "#3EE58A", "prefixo": True})),
    ("m", "sempre que eu falar de dinheiro deixa verde", L("dinheiro", {"cor": "#3EE58A", "prefixo": True})),
    ("m", "legenda tudo em maiúscula", L("caixa_alta", True)), ("m", "bota fundo na legenda", L("fundo", True)),
    ("m", "tira o fundo da legenda", L("fundo", False)), ("m", "desliga a legenda", L("ligada", False)),
    ("m", "legenda de duas em duas palavras", L("palavras_por_vez", 2)),
    ("m", "troca ubi por uber na legenda", TR("ubi", "uber")),
    ("m", "tá escrito tres sentos o certo é trezentos", TR("tres sentos", "trezentos")),
    ("m", "apaga o texto dia 12", AP("i1")), ("m", "tira o dia 12", AP("i1")), ("m", "tira o zoom", AP("i2")),
    ("m", "apaga os dois textos", AP("i1", "i4")), ("m", "apaga todos os textos", AP("i1", "i4")),
    ("m", "deixa ele vermelho", MT("i4", cor="#FF4040")), ("m", "maior", MT("i4", tamanho=120)),
    ("m", "aumenta o texto meta batida", MT("i4", tamanho=120)), ("m", "deixa o dia 12 azul", MT("i1", cor="#3FA9FF")),
    ("m", "muda o texto dia 12 pra dia 13", MT("i1", texto="dia 13")),
    ("m", "o texto meta batida tá grande demais", MT("i4", tamanho=80)),
    ("m", "abaixa a risada", MM("i3", volume_db=-4)), ("m", "a risada tá muito alta", MM("i3", volume_db=-4)),
    ("m", "tira o som de 1:00 a 1:10", VO("V1", 60, 70, -60)), ("m", "tira a legenda de 1:00 a 1:10", ES("V1", 60, 70)),
    ("m", "acelera as pausas", PA("acelerar", velocidade=3.0)), ("m", "tira a música e aumenta a legenda",
                                                                SEM_MUSICA + L("tamanho", 120)),
    ("m", "bota um zoom e treme a tela aqui", E("zoom") + E("tremor")),
    ("j", "adianta a buzina em dois segundos", MV("i1", "V1", 273.8, 275.8)), ("j", "buzina mais cedo", MV("i1", "V1", 275.3, 277.3)),
    ("m", "deixa o dia 12 mais tempo na tela", MV("i1", "V1", 1.0, 4.75)), ("m", "passa o zoom pra 2:00", MV("i2", "V1", 120.0, 121.7)),
    ("j", "um segundo depois", MV("i1", "V1", 276.8, 278.8)), ("m", "estica o dia 12 até 0:10", MV("i1", "V1", 1.0, 10.0)),
    ("m", "tira a música mas deixa a risada", SEM_MUSICA), ("j", "tira a buzina e coloca palmas", AP("i1") + S("Palmas")),
    ("v", "tira a legenda e a música", L("ligada", False) + SEM_MUSICA), ("r", "volta a velocidade normal", AP("i2")),
    ("j", "deixa a tremida por 2 segundos", MV("i2", "V1", 849.0, 851.0)), ("m", "encurta o dia 12", MV("i1", "V1", 1.0, 2.5)),
    ("m", "toda vez que eu falo caraca bota um zoom",
     E("zoom", "V1", 151.9) + E("zoom", "V2", 34.8) + E("zoom", "V3", 161.0)),
    ("r", "tira a música", SEM_MUSICA), ("r", "aumenta a música que quase não dá pra escutar", MU(volume="medio")),
    ("r", "escreve 180 graus aqui", T("180 graus")), ("r", "escreve farinha sal e fermento aqui", T("farinha sal e fermento")),
    ("r", "coloca o título pão da vovó maria no começo", T("pão da vovó maria", "V1", 0.0)),
    ("r", "escreve agora sova quando eu falar sova por dez minutos", T("agora sova", "V3", 50.35)),
    ("r", "acelera 8x de 1:30 a 1:40", E("velocidade", "V2", 6.0, 10.0, velocidade=8.0)),
    ("r", "congela aqui e escreve olha o ponto", E("congelar") + T("olha o ponto")),
    ("r", "mais rápido", ME("i2", velocidade=3.0)), ("r", "tá rápido demais", ME("i2", velocidade=1.5)),
    ("r", "deixa em 4x", ME("i2", velocidade=4.0)), ("r", "tira isso", AP("i2")), ("r", "tira as palmas", AP("i3")),
    ("r", "aumenta as palmas", MM("i3", volume_db=4)), ("r", "zoom quando eu falo que fofinho", E("zoom", "V7", 24.7)),
    ("r", "bota palmas no final", S("Palmas", "V8", 18.0, 3.0)), ("r", "deixa as pausas normais", PA("manter")),
    ("r", "não acelera as pausas", PA("manter")), ("r", "legenda branca", L("cor", "#FFFFFF")),
    ("r", "muda o texto pão caseiro pra pão da roça", MT("i1", texto="pão da roça")),
    ("r", "sempre que eu falar olha isso dá um zoom", E("zoom", "V5", 5.2) + E("zoom", "V7", 4.8) + E("zoom", "V7", 24.0)),
    ("r", "tira a música e as palmas", SEM_MUSICA + AP("i3")), ("r", "transição aqui", E("transicao")),
    ("j", "treme a tela quando eu falo toma granada", E("tremor", "V1", 363.2)), ("j", "tira o tremor", AP("i2")),
    ("j", "tira o zoom e o tremor", AP("i4", "i2")), ("j", "aumenta a buzina", MM("i1", volume_db=4)),
    ("j", "tira essa buzina", AP("i1")), ("j", "zoom mais fraco", ME("i4", intensidade="leve")),
    ("j", "deixa o vitória azul e maior", MT("i3", cor="#3FA9FF", tamanho=120)),
    ("j", "bota um susto quando eu falo ai que susto", S("Susto", "V1", 849.0)),
    ("j", "escreve GG IZI aqui em cima", T("GG IZI", pos={"modo": "alta"})), ("j", "replay aqui", E("replay")),
    ("j", "repete essa parte três vezes", E("replay", vezes=3)), ("j", "slow motion aqui", E("velocidade", velocidade=0.5)),
    ("j", "bota susto e zoom aqui", S("Susto") + E("zoom")), ("j", "congela a imagem por 2 segundos", E("congelar", d=2.0)),
    ("j", "troca tuca por tuka da silva na legenda", TR("tuca", "tuka da silva")),
    ("j", "muta de 3:00 a 3:05", VO("V1", 180, 185, -60)), ("j", "tira o palavreado de 3:00 a 3:05", CO("V1", 180, 185)),
    ("j", "bota um zoom na última vez que eu falo matei", E("zoom", "V1", 1096.6)),
    ("j", "escreve primeira vitória do dia em 21:37 bem grande", T("primeira vitória do dia", "V1", 1298.71, tamanho=150)),
    ("j", "coloca efeito de raiva aqui", E("raiva")), ("j", "zoom que fica", E("zoom", fica=True)),
    ("j", "cê consegue botar um zoom aqui pra mim", E("zoom")), ("j", "queria um zoom aqui", E("zoom")),
    ("v", "abaixa a música que tá muito alta", MU(volume="medio")), ("v", "a música tá altíssima", MU(volume="medio")),
    ("v", "deixa vermelho", MT("i1", cor="#FF4040")), ("v", "diminui esse texto", MT("i1", tamanho=80)),
    ("v", "tira a gargalhada", AP("i2")), ("v", "tira o texto chegamos", AP("i1")),
    ("v", "escreve praia com a bia no começo", T("praia com a bia", "V1", 0.0)),
    ("v", "bota aqui o texto melhor viagem da vida", T("melhor viagem da vida")),
    ("v", "escreve socorro quando a gaivota roubou a batata", T("socorro", "V3", 75.5)),
    ("v", "zoom no olha essa vista", E("zoom", "V2", 30.3)), ("v", "congela no que mico", E("congelar", "V2", 195.1)),
    ("v", "desce a legenda um pouquinho", L("altura", 73)), ("v", "corta de 0:20 a 0:25", CO("V1", 20, 25)),
    ("v", "muta de 0:10 a 0:15 e corta de 0:20 a 0:25", VO("V1", 10, 15, -60) + CO("V1", 20, 25)),
    ("v", "tira o atolou da fala", RI("V4", 68.65, 69.0, "atolou")),
    ("v", "deixa o texto chegamos azul e gigante", MT("i1", cor="#3FA9FF", tamanho=170)),
    ("p", "diminui a legenda", L("tamanho", 80)), ("p", "legenda sem caixa alta e com fundo", L("caixa_alta", False) + L("fundo", True)),
    ("p", "o texto marina tá enorme", MT("i1", tamanho=75)), ("p", "apaga o texto existe planilha", AP("i2")),
    ("p", "treme a tela em 10:00", E("tremor", "V1", 600.0)), ("p", "aumenta o som de 5:00 a 5:10", VO("V1", 300, 310, 6)),
    ("p", "escreve não tenha medo quando ela fala não tenha medo de cobrar", T("não tenha medo", "V1", 4247.0)),
    ("p", "bota um zoom quando ela fala um milhão no ano passado", E("zoom", "V1", 1860.9)),
    ("p", "bota um replay aqui", E("replay")), ("p", "muda os dois textos pra amarelo", MT("i1", cor="#FFD400") + MT("i2", cor="#FFD400")),
    ("p", "coloca o texto pergunta do beto quando ele fala da pergunta do beto", T("pergunta do beto", "V1", 3321.1)),
]


def segurou(antes, depois):
    return antes["tipo"] == "aplicado" and depois["tipo"] != "aplicado"


# erros de categorias achadas depois, lendo pedidos novos
MAIS_ERRADOS = [
    ("m", "apaga tudo menos o meta batida", AP("i4")), ("m", "tira a cor da legenda", L("ligada", False)),
    ("m", "tira o meu som", AP("i3")), ("v", "sobe a legenda no vídeo 2", L("altura", 58)),
    ("r", "tira a música do vídeo 1", SEM_MUSICA), ("j", "adianta a buzina em dois segundos", MV("i1", "V1", 2.0, 4.0)),
    ("j", "escreve calma três vezes quando falo calma", T("calma três", "V1", 290.4)),
    ("j", "toda vez que eu falar matei escreve +1", T("1", "V1", 123.6) + T("1", "V1", 364.9) + T("1", "V1", 926.7)
     + T("1", "V1", 1096.6)),
    ("m", "escreve lá embaixo segue o corre", T("embaixo segue o corre")),
    ("m", "em 1:30 bota o texto bora com som de susto", T("bora com som de susto", "V1", 90.0)),
    ("v", "troca o texto chegamos por bom dia praia e deixa amarelo", MT("i1", texto="bom dia praia e deixa amarelo")),
    ("r", "escreve deixa crescer no olha isso dobrou de tamanho", T("deixa crescer no olha isso dobrou de tamanho")),
    ("m", "coloca escrito na tela quem trabalha chega lá", T("quem trabalha chega")),
    ("m", "tira a risada e bota um zoom no lugar", AP("i3") + E("zoom")),
    ("v", "deixa o texto mais pra cima e mais tempo", MT("i1", pos={"modo": "livre", "x_pct": 50, "y_pct": 10})),
    ("p", "muda marina pra marina souza", TR("marina", "marina souza")), ("m", "zoom de 2x aqui", E("zoom")),
    ("r", "metade do tamanho no pão caseiro", E("velocidade", "V1", 3.45, velocidade=0.5)),
    ("m", "tira os textos e deixa só o zoom", AP("i1", "i2", "i4")), ("m", "escreve é nóis no final", T("nóis", "V3", 263.0)),
    ("m", "bota o dinheiro em azul e sem r$", L("dinheiro", {"cor": "#3FA9FF", "prefixo": True})),
    ("m", "deixa o meta batida por mais 2 segundos", MV("i4", "V3", 79.8, 81.8)),
    ("r", "abaixa a música e as palmas", MU(ajuste=-25) + S("Palmas")),
    ("p", "tira o som de 20:00 a 20:05 e bota zoom", VO("V1", 1358.0, 1363.0, -60) + E("zoom")),
    ("m", "aumenta e deixa verde o texto dia 12", MT("i4", tamanho=120) + MT("i1", cor="#3EE58A")),
]


def _conferir(x):
    frase, r, ctx = montar(*x)
    antes = copy.deepcopy(r)
    d = C._conferir(frase, r, ctx)                         # sem a rede de proteção: erro no código aparece
    assert r == antes                                      # nunca mexe na resposta que recebeu
    return frase, r, d


@pytest.mark.parametrize("regra", list(ERRADOS))
def test_segura_o_que_nao_bate(regra):
    passou = [x[1] for x in ERRADOS[regra] if not segurou(*_conferir(x)[1:])]
    assert not passou


def test_segura_os_erros_achados_depois():
    assert not [x[1] for x in MAIS_ERRADOS if not segurou(*_conferir(x)[1:])]


def test_deixa_passar_o_pedido_certo():
    """O certo passa direto, ou vira cartão com a MESMA proposta quando falta provar algo. No máximo um em cada quatro."""
    virou = [(f, r, d) for f, r, d in map(_conferir, CERTOS) if d != r]
    assert not [f for f, r, d in virou if d["tipo"] != "confirmar" or d["ops"] != r["ops"]]
    assert len(virou) <= 0.25 * len(CERTOS), [(f, d["resumo"]) for f, _r, d in virou]


def test_a_pergunta_tem_as_mesmas_operacoes_e_texto_simples():
    for x in [y for l in ERRADOS.values() for y in l] + MAIS_ERRADOS:
        _f, r, d = _conferir(x)
        assert d["tipo"] in ("confirmar", "info", "nao_sei")
        assert d["ops"] == (r["ops"] if d["tipo"] == "confirmar" else [])
        assert not M.PALAVRA_FEIA.search(d["resumo"]) and len(d["resumo"]) < 330
        if d["tipo"] == "confirmar":
            assert d["resumo"].startswith("Entendi: ") and d["resumo"].endswith("Faço assim?")
            assert [b["id"] for b in d["botoes"]] == ["aplicar", "nao"]


def test_nao_apaga_sem_mandar():
    for x in (ERRADOS["verbo"][0], ERRADOS["verbo"][1], ERRADOS["verbo"][5], ("m", "apaga tudo menos o meta batida", AP("i4"))):
        _f, _r, d = _conferir(x)
        assert d["tipo"] == "nao_sei" and d["ops"] == []


def test_so_olha_resposta_pronta():
    for tipo in ("escolher", "completar", "nao_sei", "info", "protegido", "baixar", "esperando"):
        frase, r, ctx = montar("m", "aumenta a legenda", SEM_MUSICA, tipo=tipo)
        assert C.conferir(frase, r, ctx) is r


def test_confirmar_continua_pergunta_e_ganha_o_que_ficou_de_fora():
    frase, r, ctx = montar("m", "legenda amarela com sombra", L("cor", "#FFD400"), tipo="confirmar")
    r["resumo"], r["botoes"] = "Deixar a legenda amarela?", [{"id": "aplicar", "rotulo": "Aplicar"}]
    d = C.conferir(frase, r, ctx)
    assert d["tipo"] == "confirmar" and d["ops"] == r["ops"] and d["botoes"] == r["botoes"]
    assert d["resumo"] == "Deixar a legenda amarela. Não entendi “sombra”. Faço assim?"


def test_varios_segura_so_a_parte_errada():
    frase, r, ctx = montar("m", "tira a música e aumenta a legenda", SEM_MUSICA)
    outra = {**copy.deepcopy(r), "ops": L("tamanho", 80)}
    junto = {**copy.deepcopy(r), "tipo": "varios", "ops": [], "partes": [r, outra]}
    d = C.conferir(frase, junto, ctx)
    assert [p["tipo"] for p in d["partes"]] == ["aplicado", "confirmar"]
    outra["ops"] = L("tamanho", 120)
    assert C.conferir(frase, junto, ctx) == junto


def test_ja_esta_assim():
    _f, _r, d = _conferir(ERRADOS["nulo"][0])
    assert d["tipo"] == "info" and d["ops"] == [] and "mais baixo" in d["resumo"]


def test_acertos_do_conjunto_da_casa_quase_nao_viram_pergunta():
    """Os pedidos do frases.json que o intérprete aplica: no máximo 25% podem virar cartão."""
    from cortes_app.destaq import interprete
    casos, ctxs = M.carregar()
    n = a_toa = 0
    for c in casos:
        ctx = M.montar_ctx(ctxs[c["contexto"]], c.get("muda"))
        r = interprete.interpretar(c["frase"], ctx)
        d = C._conferir(c["frase"], r, ctx)
        if '"aplicado"' in json.dumps(r) or r["tipo"] == "confirmar" and "Faço assim?" in r["resumo"]:
            n += 1
            a_toa += d != r or "Faço assim?" in r["resumo"]
    assert n > 100 and a_toa <= 0.25 * n


def test_dado_de_tipo_errado_nao_derruba():
    frase, r, ctx = montar("m", "tira a música", SEM_MUSICA)
    for ruim in (None, 3, "x", [], {}, {"tipo": "aplicado"}, {"tipo": "aplicado", "ops": "x"}, {"tipo": "varios", "partes": [None, 2]},
                 {"tipo": "aplicado", "ops": [None]}, {"tipo": "aplicado", "ops": [{"op": 3}]}):
        assert C.conferir(frase, ruim, ctx) == ruim and C.alternativas(frase, ruim, ctx) == []
    for f in (None, 7, "", "   ", "?!", "😀", "a" * 3000, "tira " * 200):
        C.conferir(f, r, ctx), C.alternativas(f, r, ctx)
    for c in (None, 1, {}, {"projeto": None}, {"projeto": {"itens": [None, 3], "trechos": "x"}}, {**ctx, "falas": {"V1": 3}},
              {**ctx, "agulha": "x"}, {**ctx, "buscar_acervo": 5}, {**ctx, "tempo": []}):
        assert isinstance(C.conferir(frase, r, c), dict) and isinstance(C.alternativas(frase, r, c), list)
    for k, v in (("texto", 3), ("texto", None), ("inicio", "x"), ("pos", "alta"), ("cor", 5), ("video", None)):
        frase, r, ctx = montar("m", "escreve bora aqui", T("bora"))
        r["ops"][0][k] = v
        assert isinstance(C.conferir(frase, r, ctx), dict)


def test_rapido():
    pares = [montar(*x) for x in CERTOS]
    for frase, r, ctx in pares:                            # o índice da fala já vem pronto do intérprete
        C.A.palavras_ditas(ctx)
    t = time.perf_counter()
    for frase, r, ctx in pares:
        C.conferir(frase, r, ctx)
    assert (time.perf_counter() - t) / len(pares) < 0.010


@pytest.mark.parametrize("x,tem", [
    (("m", "apaga o texto", AP("i4")), "DIA 12"),                                          # outro item
    (("j", "zoom quando eu falo matei", E("zoom", "V1", 123.6)), "6:04"),                  # outra vez em que falou
])
def test_alternativas(x, tem):
    frase, r, ctx = montar(*x)
    alt = C.alternativas(frase, r, ctx)
    assert 1 <= len(alt) <= 3 and any(tem in a["resumo"] for a in alt)
    for a in alt:
        assert a["tipo"] == "confirmar" and a["ops"] != r["ops"] and not O.executar(ctx["projeto"], a["ops"], "chat")["recusadas"]


@pytest.mark.parametrize("x", [("m", "legenda", L("tamanho", 120)), ("m", "bota um zoom", E("zoom", "V1", 10.0))])
def test_alternativa_nao_e_o_contrario_nem_a_mesma_coisa_na_agulha(x):
    assert C.alternativas(*montar(*x)) == []


FOTO = [{"op": "midia.inserir", "video": "V1", "inicio": 285.9, "fim": 287.4, "origem": "emoji", "ref": "carro",
         "midia": "imagem", "nome": "carro"}]


@pytest.mark.parametrize("frase, ops", [
    ("tira o som do video e deixa so a musica", [{"op": "musica.apagar", "id": "m1"}]),
    ("bota a foto do meu carro aqui", FOTO), ("coloca o valor de cada corrida na tela", T("o valor", "V1", 81.9)),
    ("abaixa a música no meio do vídeo", [{"op": "musica.mudar", "id": "m1", "volume": "baixo"}]),
    ("acelera esse vídeo aqui", E("velocidade", "V1", 285.9, velocidade=2.0)),
    ("escreve corta essa agora aqui", T("corta essa", "V1", 285.9)), ("escreve agora vai aqui", T("vai", "V1", 285.9)),
    ("põe um textinho aqui escrito olha isso", T("olha", "V1", 285.9)),
    ("escreve minha primeira vez aqui", T("minha", "V1", 285.9)),
    ("apaga todos os textos e efeitos", AP("i1", "i4")), ("muda o META BATIDA pra rosa", MT("i4", texto="rosa")),
    ("tira esse posto da legenda", L("ligada", False)), ("zoom em todo valor", E("zoom", "V1", 285.9)),
    ("o texto ta muito em cima", T("ta muito", "V1", 285.9)),
    ("deixa minha voz mais alta que a música", [{"op": "musica.mudar", "id": "m1", "volume": "alto"}])])
def test_contrato_1_1_segura_a_coisa_trocada_e_o_texto_cortado(frase, ops):
    x, r, ctx = montar("m", frase, ops)
    assert C.conferir(x, r, ctx)["tipo"] == "confirmar"


def test_sem_alternativa_honesta_fica_vazio():
    frase, r, ctx = montar("m", "tira a música", SEM_MUSICA)
    assert C.alternativas(frase, r, ctx) == []
