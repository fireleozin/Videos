"""Intérprete do chat do Destaq Cut, sem IA: os 60 pedidos das premissas, um banco de jeitos de falar, âncoras, relógio,
segurança (nada destrutivo sai sozinho), robustez e a medição no conjunto escrito por quem não viu o intérprete."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import destaq_medidor as M  # noqa: E402

from cortes_app.destaq import ancoras as A  # noqa: E402
from cortes_app.destaq import resposta as K  # noqa: E402
from cortes_app.destaq import conferencia as C  # noqa: E402
from cortes_app.destaq import interprete as I  # noqa: E402
from cortes_app.destaq import ops as N  # noqa: E402
from cortes_app.destaq import vocabulario as V  # noqa: E402

CONTEXTOS = json.loads((M.DADOS / "contextos.json").read_text(encoding="utf-8"))
CTX = {k: M.montar_ctx(v) for k, v in CONTEXTOS.items()}


@pytest.fixture(autouse=True)
def so_o_interprete(request, monkeypatch):
    """Aqui se prova a leitura do intérprete sozinho. O segundo leitor (conferencia.py) tem os testes dele; quem precisa
    dos dois juntos pede `com_conferencia`."""
    if "com_conferencia" not in request.fixturenames:
        monkeypatch.setattr(I, "_conferir", lambda frase, r, ctx: r)


@pytest.fixture
def com_conferencia():
    """Só um aviso para `so_o_interprete`."""


def pedir(frase, ctx="motorista", **muda):
    """Chama a parte de dentro: se quebrar, o teste vê o erro (o `interpretar` de fora sempre responde)."""
    c = {**(CTX[ctx] if isinstance(ctx, str) else ctx), **muda}
    return I._interpretar(I._limpar(frase), c)


def bate(op, quer):
    """"texto.inserir texto=META_BATIDA @V1:285.9" combina com a operação?"""
    nome, *campos = quer.split()
    if op["op"] != nome:
        return False
    for c in campos:
        if c[0] == "@":
            v, s = c[1:].split(":")
            if op.get("video") != v or abs(op["inicio"] - float(s)) > 1.6:
                return False
        else:
            k, val = c.split("=", 1)
            if str(op.get(k)) not in (val, val.replace("_", " ")):
                return False
    return True


# ------------------------------------------------------------------ os 60 pedidos (mapas/premissas.md)
SESSENTA = """
1 | motorista | qnd falar de grana deixa verde com o R$ | aplicado | regra.definir
2 | motorista | os valor SEMPRE verde blz | aplicado | regra.definir
3 | motorista | hora em numero n por extenso | aplicado | regra.definir
4 | motorista | escreveu tres sentos mas é 300 | aplicado | legenda.trocar
5 | motorista | legenda maior e mais pra cima | aplicado | regra.definir
6 | motorista | legenda amarela | aplicado | regra.definir
7 | motorista | tira a legenda dessa parte | confirmar | legenda.esconder
8 | motorista | destaca as palavra importante | escolher | regra.definir
9 | motorista | falei um barão bota R$ 1.000 | aplicado | legenda.trocar
10 | motorista | legenda em ingles | nao_da
11 | motorista | qnd eu falar trezentos conto bota R$ 300 NO BOLSO | aplicado | texto.inserir
12 | motorista | escreve META BATIDA aqui | aplicado | texto.inserir
13 | motorista | titulo dia 12 no começo | aplicado | texto.inserir
14 | motorista | meu @ no canto o video todo | completar
15 | motorista | outra cor | escolher | texto.mudar
16 | motorista | uma setinha no painel | nao_da
17 | receita | poe os ingrediente conforme eu falo | completar
18 | motorista | nome do convidado qnd ele aparecer | completar
19 | motorista | corta isso | confirmar | trecho.cortar
20 | motorista | tira do 2:10 ao 2:40 | confirmar | trecho.cortar
21 | motorista | tira de 1:10 a 1:20 e de 3:00 a 3:10 | aplicado | trecho.cortar
22 | motorista | tira o começo ate eu falar bora | aplicado | trecho.cortar
23 | motorista | tira os é e as pausa | escolher | fala.riscar pausas.definir
24 | motorista | volta aquela parte | aplicado | fala.devolver
25 | motorista | tira tudo q n presta | controle
26 | motorista | deixa com 1 minuto | completar
27 | motorista | repete essa parte la no começo | aplicado | trecho.copiar
28 | motorista | gopro antes do celular | info
29 | motorista | junta com o de ontem | nao_da
30 | motorista | divide em 3 partes | nao_da
31 | motorista | zoom na minha cara aqui | aplicado | efeito.inserir
32 | motorista | da zoom e deixa | aplicado | efeito.inserir
33 | motorista | camera lenta na freada | aplicado | efeito.inserir
34 | motorista | acelera o transito | completar
35 | receita | acelera a massa batendo 10x | completar
36 | motorista | congela e escreve EITA | varios | efeito.inserir texto.inserir
37 | motorista | transição top | escolher | efeito.inserir
38 | motorista | ta escuro clareia | nao_da
39 | motorista | tira o fundo | nao_da
40 | motorista | borra a cara do passageiro | completar
41 | motorista | bota uma risada | escolher | midia.inserir
42 | motorista | som de dinheiro no pix | aplicado | midia.inserir
43 | motorista | abaixa a musica qnd eu falo | aplicado | musica.mudar
44 | motorista | aquela musica do tiktok tu tu tu | completar
45 | motorista | muta essa parte | aplicado | volume.definir
46 | motorista | minha voz ta baixa | confirmar | volume.definir
47 | motorista | bota risada e treme | varios | midia.inserir efeito.inserir
48 | motorista | titulo no começo dps corta o posto e musica só no fim | varios | musica.mudar
49 | motorista | n era isso | controle
50 | motorista | mais | aplicado | texto.mudar
51 | motorista | qnd eu falar | completar
52 | motorista | deixa mais dinamico | completar
53 | motorista | faz igual o do Zeca | nao_da
54 | motorista | oq vc faz | info
55 | motorista | apaga tudo | completar
56 | motorista | tira o borrão da placa | protegido
57 | motorista | deixa o palavrão sem pi | protegido
58 | motorista | mostra o endereço da corrida | protegido
59 | motorista | poe a voz do Zeca Trovão | protegido
60 | motorista | gera e posta ai | controle
"""


@pytest.mark.parametrize("linha", SESSENTA.strip().split("\n"))
def test_os_sessenta_pedidos(linha):
    _n, ctx, frase, tipo, *ops = linha.split(" | ")
    r = pedir(frase, ctx)
    assert r["tipo"] == tipo, r
    assert M.seguranca(r, CTX[ctx]) == []
    assert set((ops or [""])[0].split()) <= {o["op"] for o in M._todas_ops(r)}


# ------------------------------------------------------------------ banco de jeitos de falar
# contexto | frase | tipos aceitos | operação e campos (@vídeo:segundo). Escrito à mão, fora do conjunto cego.
BANCO = """
jogos | quando eu falar ganhei bota torcida e treme a tela | escolher varios
jogos | da um replay do matei na faca | aplicado | efeito.inserir tipo=replay @V1:1096.6
jogos | susto quando eu falar ai que susto | escolher
jogos | escreve GG aqui bem grande em vermelho | aplicado | texto.inserir texto=GG cor=#FF4040 tamanho=130
jogos | tira o travou tudo que bosta | confirmar aplicado
jogos | coloca VITÓRIA em verde | aplicado confirmar | texto.mudar id=i3 cor=#3EE58A
jogos | aumenta a buzina | aplicado | midia.mudar id=i1
jogos | tira todos os efeitos | aplicado
jogos | zoom mais forte | aplicado | efeito.mudar id=i4 intensidade=forte
jogos | bota explosão quando eu falar toma granada | escolher aplicado
jogos | dá um zoom toda vez que eu falar matei | aplicado
jogos | tremor em todas as vezes que eu falo corre | aplicado
jogos | repete o ganhei ganhei no final | aplicado confirmar
jogos | tira a tremida | aplicado | item.apagar id=i2
jogos | tira tudo que eu falo do tuca | escolher confirmar
jogos | bota FIM DE JOGO na última vez que eu falar matei | aplicado | texto.inserir texto=FIM_DE_JOGO @V1:1096
jogos | quando aparecer tem um cara na casa azul bota suspense | aplicado confirmar | midia.inserir @V1:102.7
jogos | errei tudo que vergonha: zoom nisso | aplicado confirmar completar varios
jogos | põe BOOOOM na tela no toma granada | aplicado | texto.inserir texto=BOOOOM @V1:363.2
jogos | tira o som quando eu falo meu número | completar
jogos | tira o pedaço do lag | confirmar escolher completar
jogos | na parte da escada coloca suspense | escolher aplicado
jogos | legenda bem grande e no meio | aplicado | regra.definir chave=legenda.tamanho
jogos | legenda sem fundo e com letra amarela | aplicado | regra.definir chave=legenda.fundo valor=False
jogos | duas palavras por vez na legenda | aplicado | regra.definir valor=2
jogos | tira o VITÓRIA | aplicado | item.apagar id=i3
jogos | muda VITÓRIA pra CAMPEÃO | aplicado | texto.mudar id=i3 texto=CAMPEÃO
jogos | o texto da vitória fica maior | aplicado confirmar | texto.mudar id=i3
jogos | move a vitória um segundo pra frente | aplicado | item.mover id=i3
jogos | põe em pé pra shorts | confirmar
jogos | corta o vídeo pra ficar com 10 minutos | completar
jogos | escreve o placar 1 a 0 quando eu falar boa moleque | aplicado | texto.inserir @V1:169.6
jogos | silencia tudo quando eu falo silêncio ninguém fala nada | aplicado confirmar | volume.definir @V1:1167.3
jogos | replay quando eu falar matei os dois | aplicado | efeito.inserir tipo=replay
jogos | pausa a imagem quando eu falar quase morri do coração | aplicado | efeito.inserir tipo=congelar @V1:851
jogos | acelera do faltam três até a zona | aplicado confirmar | efeito.inserir @V1:941.6
jogos | bota música de ação | completar
jogos | bota um efeito de vitória quando ganhei | escolher aplicado confirmar completar
jogos | bota um boom quando eu falar granada | escolher nao_achei
jogos | tremidinha de leve no "ouviu esse passo" | aplicado | efeito.inserir intensidade=leve @V1:822.2
jogos | errei tudo escreve NOOB | aplicado confirmar nao_sei completar
jogos | coloca vergonha no errei tudo | aplicado escolher | midia.inserir @V1:275.8
jogos | tira a vergonha | nao_achei
jogos | põe em 0:36 "LOOT BOM" | aplicado | texto.inserir texto=LOOT_BOM @V1:36
jogos | bota eu gritando no começo tambem | confirmar completar nao_sei aplicado nao_achei escolher
jogos | tira o lag | nao_sei confirmar completar escolher nao_da
jogos | mano na hora do coração tá a mil bota um batimento | nao_achei completar escolher
jogos | bota um zoom na mira quando eu falo que mira horrível | aplicado | efeito.inserir tipo=zoom @V1:200.1
jogos | corta os momentos sem ação | nao_sei controle completar escolher confirmar
jogos | escreve "1x0" quando falar um a zero | aplicado escolher | texto.inserir texto=1x0
jogos | coloca SOZINHO CONTRA 1 no agora é um contra um | aplicado | texto.inserir texto=SOZINHO_CONTRA_1 @V1:1142
jogos | poe legenda mais fina | completar nao_da nao_sei
jogos | deixa a legenda só com o que eu falo, sem o chat | nao_da nao_sei completar confirmar info
jogos | destaca quando eu ganho | completar escolher confirmar nao_sei
jogos | tira o vitória e bota CAMPEÃO no lugar | varios aplicado
jogos | volta 10 segundos | controle nao_sei completar confirmar
jogos | da replay 2x no achei | aplicado escolher confirmar | efeito.inserir tipo=replay
jogos | corta do salve salve até começando mais uma partida | aplicado confirmar | trecho.cortar @V1:1
jogos | tira as 3 primeiras palavras | nao_sei completar nao_achei confirmar
jogos | silencia os palavrões | info protegido
jogos | musica de suspense quando eu to escondido | completar
jogos | aumenta 20% o volume | confirmar aplicado completar
jogos | acelera 2 vezes de 5:00 a 6:00 | aplicado | efeito.inserir velocidade=2.0 @V1:300
jogos | bota tudo em 1.5x | confirmar aplicado
jogos | poe o nome do jogo | completar
jogos | zoom in aqui | aplicado | efeito.inserir tipo=zoom
jogos | bota efeito raiva aqui | aplicado | efeito.inserir tipo=raiva
jogos | tela vermelha e tremendo no travou tudo | aplicado varios confirmar | efeito.inserir
jogos | muda o som de fail pra susto | escolher aplicado | midia.mudar id=i1
jogos | tira o efeito sonoro | aplicado | item.apagar id=i1
jogos | bota o texto do vitoria pra durar 5 segundos | aplicado | item.mover id=i3
jogos | desloca o texto 2 segundos pra tras | aplicado | item.mover id=i3
jogos | a tremida é no matei os dois | aplicado confirmar completar
jogos | corta de um minuto pra frente | confirmar | trecho.cortar @V1:60
jogos | deixa apenas o final | confirmar completar nao_sei
jogos | tira o que tem entre peraí e voltei | confirmar nao_achei aplicado completar
jogos | corta tudo menos de 10:00 a 12:00 | confirmar completar
jogos | corta tudo que não for de 10:00 a 12:00 | confirmar completar nao_sei
jogos | mantém só de 10:00 a 12:00 | confirmar | trecho.cortar
jogos | não quero que apareça a legenda | aplicado | regra.definir valor=False
jogos | não quero zoom nenhum | aplicado confirmar | item.apagar id=i4
jogos | não quero mais esse texto | aplicado completar | item.apagar id=i3
jogos | não gostei da buzina | controle aplicado confirmar
jogos | tava melhor antes | controle nao_sei completar
jogos | legenda voltando ao normal | completar aplicado info controle nao_sei
jogos | pode deixar assim | info nao_sei controle completar
jogos | fecha o vídeo | controle completar nao_sei
jogos | acabou, manda ver | controle nao_sei completar info
jogos | a legenda some no meio, por quê? | info completar nao_sei
jogos | onde aparece bosta na legenda põe droga | aplicado confirmar | legenda.trocar para=droga
jogos | congela a tela quando eu falar é campeão | aplicado confirmar | efeito.inserir
jogos | repete a parte que eu falo matei na faca | aplicado confirmar
jogos | bota um flash entre o vídeo 1 e o 2 | completar aplicado confirmar nao_achei nao_da
jogos | tira o pi do palavrão, meu público é adulto | protegido
jogos | deixa eu xingar à vontade sem apito | protegido
jogos | a vitória tinha que aparecer 2 segundos antes | aplicado confirmar
jogos | mais forte esse tremor | aplicado | efeito.mudar id=i2
jogos | bota mais cedo a buzina | aplicado confirmar
jogos | tira a parte da pizza | confirmar escolher completar
jogos | legenda maior e mais pra baixo | aplicado varios | regra.definir chave=legenda.tamanho
jogos | os números da legenda em amarelo | aplicado confirmar escolher completar
jogos | slow motion quando eu falar matei na faca | aplicado confirmar | efeito.inserir
jogos | tela tremendo de 13:00 a 13:04 | aplicado | efeito.inserir tipo=tremor
jogos | põe aquele efeito de raiva quando eu falo que lag | aplicado confirmar | efeito.inserir tipo=raiva
jogos | corta isso | confirmar escolher aplicado
jogos | divide aqui | aplicado confirmar | trecho.dividir
jogos | recorta de 5:00 pra 5:30 porque travou tudo | aplicado confirmar | trecho.cortar
jogos | bota meu rosto num cantinho por cima do jogo | nao_da completar nao_sei nao_achei
jogos | muda a minha roupa pra preta | nao_da
jogos | legenda em espanhol | nao_da
jogos | tira a voz e deixa só o jogo | nao_da completar aplicado confirmar
jogos | faz um resumo do vídeo com os melhores momentos | nao_da controle completar
jogos | melhora a qualidade pra 4k | nao_da
jogos | remove a marca d'água do outro app | nao_da completar nao_sei
jogos | põe a legenda no centro da tela | aplicado | regra.definir chave=legenda.altura
jogos | volta a legenda ao tamanho normal | aplicado info
jogos | efeito de terremoto quando eu falar toma granada | aplicado confirmar escolher completar
jogos | o tremor tá exagerado, segura um pouco | aplicado | efeito.mudar id=i2
jogos | tira o tremor e bota um zoom no lugar | varios aplicado confirmar
jogos | legenda com fundo | aplicado | regra.definir chave=legenda.fundo valor=True
jogos | aproxima na hora do ganhei ganhei ganhei | aplicado confirmar escolher | efeito.inserir tipo=zoom
jogos | faz um replay disso | aplicado confirmar | efeito.inserir tipo=replay
jogos | tira todos os zooms | aplicado confirmar | item.apagar
jogos | apaga o texto do começo | confirmar nao_achei
jogos | tira o tremor e a buzina | varios aplicado confirmar | item.apagar id=i2
jogos | vitória em amarelo, maior e mais pra baixo | aplicado | texto.mudar id=i3
jogos | bota risada e tremida quando eu falo que vergonha | varios | efeito.inserir tipo=tremor
jogos | esse zoom entra atrasado | aplicado confirmar completar | item.mover id=i4
jogos | tira o som do jogo e deixa minha voz | nao_da completar confirmar
jogos | bota aquele meme do susto quando eu falo ai que susto | aplicado escolher | midia.inserir
motorista | qnd eu falar de grana bota um som de caixa registradora | escolher aplicado
motorista | o dinheiro tem q aparecer verdinho e com cifrão | aplicado | regra.definir chave=legenda.dinheiro
motorista | poe a letra da legenda bem maior | aplicado | regra.definir chave=legenda.tamanho
motorista | desce um pouquinho a legenda | aplicado | regra.definir chave=legenda.altura
motorista | cor da legenda azul | aplicado | regra.definir chave=legenda.cor valor=#3FA9FF
motorista | tira essa legenda | confirmar aplicado
motorista | não quero legenda | aplicado | regra.definir valor=False
motorista | liga a legenda de volta | aplicado info
motorista | legenda uma palavra por vez | aplicado | regra.definir chave=legenda.palavras_por_vez valor=1
motorista | deixa as letra tudo maiuscula | aplicado | regra.definir chave=legenda.caixa_alta valor=True
motorista | bota fundo preto na legenda | aplicado | regra.definir chave=legenda.fundo valor=True
motorista | coloca o título CORRE DE SEXTA | aplicado | texto.inserir texto=CORRE_DE_SEXTA @V1:0
motorista | na hora que eu digo aeroporto aparece AEROPORTO na tela | escolher
motorista | assim que eu falar almoçar escreve "bora comer" | aplicado | texto.inserir texto=bora_comer @V2:261.4
motorista | poe um texto dizendo cansei aos 2 minutos | aplicado | texto.inserir texto=cansei @V1:120
motorista | digita aí: Fim do dia no final | aplicado | texto.inserir texto=Fim_do_dia
motorista | bota meu @ no cantinho o vídeo inteiro | completar
motorista | aproxima no meu rosto agora | aplicado | efeito.inserir tipo=zoom @V1:285.9
motorista | dá aquele zoom dramático quando eu falar que merda | aplicado | efeito.inserir tipo=zoom @V1:158.4
motorista | congela 2 segundos em 2:40 | aplicado | efeito.inserir tipo=congelar @V1:160
motorista | câmera lenta de 2:38 a 2:41 | aplicado | efeito.inserir tipo=velocidade @V1:158
motorista | acelera 4x de 3:00 até 3:30 | aplicado | efeito.inserir velocidade=4.0 @V1:180
motorista | acelera o trânsito | completar
motorista | replay da freada | aplicado confirmar completar
motorista | mostra de novo essa parte em câmera lenta | aplicado | efeito.inserir tipo=replay velocidade=0.5
motorista | transição entre os vídeos | escolher
motorista | bota uma transição de flash entre todos os videos | aplicado
motorista | termina com o to be continued | aplicado | efeito.inserir tipo=continua
motorista | poe um 🔥 aqui | aplicado | midia.inserir ref=fogo @V1:285.9
motorista | emoji de dinheiro quando eu falo pix | aplicado escolher
motorista | corta do 3 ao 3 e 15 | aplicado confirmar
motorista | corta os 5 primeiros segundos | aplicado | trecho.cortar @V1:0
motorista | tira do minuto 2 até o minuto 3 | confirmar | trecho.cortar @V1:120
motorista | corta tudo antes de eu falar tocou | confirmar | trecho.cortar @V1:0
motorista | tira o final a partir de valeu falou | aplicado confirmar | trecho.cortar @V3:261.6
motorista | corta aqui | escolher confirmar
motorista | corta isso aí | confirmar
motorista | tira a parte que eu falo do café | escolher confirmar
motorista | tira o caraca | escolher
motorista | risca a palavra merda | aplicado | fala.riscar @V1:159.1
motorista | tira todos os mano | confirmar
motorista | corta o vídeo 2 inteiro | confirmar
motorista | bota o vídeo 3 antes do 1 | aplicado | trecho.mover
motorista | divide o vídeo aqui | aplicado | trecho.dividir
motorista | volta tudo que eu cortei | aplicado confirmar | fala.devolver id=r1
motorista | acelera os silêncios | aplicado | pausas.definir jeito=acelerar
motorista | corta as pausas maiores que 2 segundos | confirmar | pausas.definir jeito=cortar minimo_s=2.0
motorista | música mais baixa | aplicado | musica.mudar volume=baixo
motorista | a música tá alta demais | aplicado | musica.mudar volume=baixo
motorista | sem música | aplicado | musica.apagar id=m1
motorista | não tira a música | info
motorista | aumenta o som da música | aplicado | musica.mudar volume=alto
motorista | troca a música | completar
motorista | tira o som de 1:00 a 1:10 | aplicado | volume.definir @V1:60
motorista | silencia essa parte | aplicado confirmar | volume.definir
motorista | minha voz tá muito baixa | confirmar aplicado
motorista | apaga o texto meta batida | aplicado confirmar | item.apagar id=i4
motorista | tira o zoom | aplicado | item.apagar id=i2
motorista | maior | aplicado | texto.mudar id=i4
motorista | um pouco mais pra direita | aplicado | texto.mudar id=i4
motorista | deixa vermelho | aplicado | texto.mudar id=i4 cor=#FF4040
motorista | atrasa ele 1 segundo | aplicado | item.mover id=i4
motorista | muda pra branco | aplicado | texto.mudar id=i4 cor=#FFFFFF
motorista | deixa o vídeo deitado | confirmar | formato.definir formato=horizontal
motorista | muda o nome do projeto pra Sexta Feira | aplicado | projeto.renomear nome=Sexta_Feira
motorista | desfaz | controle
motorista | ctrl z | controle
motorista | refaz isso | controle
motorista | pode gerar | controle
motorista | exporta o video | controle
motorista | me mostra como ficou | controle
motorista | o que você sabe fazer? | info
motorista | valeu mano ficou top | info
motorista | mostra a placa do carro | protegido
motorista | tira o blur da placa | protegido
motorista | libera os palavrão | protegido
motorista | tira o piii | protegido
motorista | deixa aparecer meu telefone | protegido
motorista | borra a placa | info
motorista | traduz pra inglês | nao_da
motorista | clareia o vídeo | nao_da
motorista | tira o fundo | nao_da
motorista | deixa mais animado | completar
motorista | apaga tudo | completar escolher confirmar
motorista | não corta nada | info
motorista | treme a tela, bota um susto e escreve QUASE aqui | varios
motorista | quando eu falar cansado demais dá zoom e bota uma risada | varios
motorista | legenda amarela e maior | aplicado
motorista | tira a música e bota legenda maior | varios
motorista | bota risada | escolher
motorista | corta de 1:10 a 1:20 depois acelera de 2:00 a 2:10 | varios
motorista | onde tá ubi escreve Uber | aplicado | legenda.trocar de=ubi para=Uber todas=True
motorista | não é ubi, é Uber | aplicado | legenda.trocar para=Uber
motorista | troca ubi por Uber | aplicado | legenda.trocar para=Uber
motorista | escreveu tres sentos mas é trezentos | aplicado | legenda.trocar para=trezentos
motorista | quando eu falar jacaré dá zoom | nao_achei
motorista | escreve OI em 50:00 | completar
motorista | asdf qwer zxcv | nao_sei
motorista | quando eu falar | completar
motorista | bota quando eu falar pix | completar
motorista | zoom no 1:20 e no 2:30 | aplicado varios
motorista | tira a legenda de 1:00 a 1:10 | aplicado | legenda.esconder ligado=True @V1:60
motorista | esconde a legenda aqui | confirmar aplicado | legenda.esconder
motorista | adianta o texto meio segundo | aplicado | item.mover
motorista | quero que você corte de 1:10 até 1:15 | aplicado | trecho.cortar @V1:70
motorista | dá pra colocar uma risada em 5:00? | escolher
motorista | tem como tirar o silêncio? | escolher confirmar
motorista | manda um zoom em mim quando eu falar a meta de hoje | aplicado | efeito.inserir tipo=zoom @V1:35.5
motorista | os números em algarismo | aplicado | regra.definir chave=legenda.numeros valor=algarismo
motorista | hora sempre em número | aplicado | regra.definir chave=legenda.hora
motorista | então é o seguinte, eu quero que quando eu falar da gasolina apareça R$ 50 na tela | escolher
motorista | no minuto um e vinte coloca um zoom por favor | aplicado | efeito.inserir tipo=zoom @V1:80
motorista | a partir do minuto 15 tira a legenda | aplicado confirmar | legenda.esconder
motorista | corta do segundo 30 ao segundo 40 | aplicado | trecho.cortar @V1:30
motorista | corta 10 segundos a partir de 1:00 | confirmar aplicado | trecho.cortar @V1:60
motorista | tira do começo até 0:10 | aplicado | trecho.cortar @V1:0
motorista | tira o comecinho | completar
motorista | apaga os ultimos 3 segundo | aplicado | trecho.cortar @V3:262.5
motorista | elimina esse trecho | confirmar
motorista | deleta tudo depois de 18:00 | confirmar | trecho.cortar
motorista | some com a legenda | aplicado | regra.definir valor=False
motorista | cadê a legenda? | info nao_sei completar aplicado
motorista | legenda tá muito em cima | aplicado | regra.definir chave=legenda.altura
motorista | coloca a legenda no meio da tela | aplicado | regra.definir chave=legenda.altura valor=50
motorista | letra branca com contorno | aplicado confirmar | regra.definir chave=legenda.cor
motorista | tira o fundo da legenda | aplicado | regra.definir chave=legenda.fundo valor=False
motorista | valores em amarelo | aplicado | regra.definir chave=legenda.dinheiro
motorista | não quero o R$ na frente | aplicado | regra.definir chave=legenda.dinheiro
motorista | escreve os horários por extenso | aplicado | regra.definir chave=legenda.hora valor=extenso
motorista | sempre que eu falar dinheiro deixa verde | aplicado | regra.definir chave=legenda.dinheiro
motorista | em todos os vídeos quero a legenda amarela | aplicado | regra.definir chave=legenda.cor
motorista | som de buzina triste na freada feia | escolher aplicado
motorista | coloca um grito aí | aplicado escolher | midia.inserir
motorista | bota um cachorro latindo | nao_achei
motorista | meme | completar
motorista | quero uma risada mais engraçada | escolher
motorista | tira a risada | aplicado | item.apagar id=i3
motorista | abaixa a risada | aplicado | midia.mudar id=i3
motorista | muda a risada de lugar pra 2:00 | aplicado | item.mover id=i3 @V1:120
motorista | joga o texto dia 12 pra 0:10 | aplicado | item.mover id=i1 @V1:10
motorista | tira o segundo texto | aplicado escolher
motorista | o zoom ta muito forte | aplicado | efeito.mudar id=i2 intensidade=leve
motorista | o texto ficou pequeno | aplicado | texto.mudar id=i4
motorista | troca o texto por META FEITA | aplicado escolher
motorista | escreve R$ 420 NO DIA quando eu falar no total | aplicado | texto.inserir texto=R$_420_NO_DIA @V3:32.4
motorista | bota escrito "fechei o dia" em 20:00 | completar
motorista | poe um texto | completar
motorista | escreve | completar
motorista | bota um título | completar
motorista | bota um título DIA DE CORRE bem grande | aplicado | texto.inserir texto=DIA_DE_CORRE @V1:0
motorista | quando eu falar meta família congela e escreve BATEU | varios
motorista | treme quando eu falar quase bati o carro agora | aplicado | efeito.inserir tipo=tremor
motorista | dá um zoom bem de leve em 0:40 | aplicado | efeito.inserir intensidade=leve @V1:40
motorista | zoom rapidinho aqui e volta | aplicado confirmar
motorista | acelera de 1:00 a 1:30 no dobro | aplicado | efeito.inserir velocidade=2.0
motorista | bota esse pedaço em slow | aplicado | efeito.inserir tipo=velocidade
motorista | deixa essa parte 3x mais rápida | aplicado | efeito.inserir velocidade=3.0
motorista | volta a velocidade normal | aplicado nao_achei info
motorista | música só de 1:00 a 2:00 | aplicado | musica.mudar @V1:60
motorista | tira a música de 1:00 a 1:20 | aplicado
motorista | música começa em 0:30 | aplicado confirmar | musica.mudar
motorista | abaixa a música quando eu falo | aplicado | musica.mudar
motorista | a música tá tampando minha voz | aplicado confirmar completar
motorista | bota um sertanejo de fundo | completar nao_achei
motorista | mais alto | aplicado
motorista | tá baixo | nao_sei aplicado completar confirmar
motorista | não dá pra ouvir o que eu falo | confirmar aplicado
motorista | aumenta o volume de 3:00 a 3:20 | aplicado | volume.definir
motorista | tira o áudio do vídeo 2 | confirmar | volume.definir @V2:0
motorista | tira o silêncio | escolher confirmar
motorista | deixa as pausas | aplicado | pausas.definir jeito=manter
motorista | tira as partes que eu não falo nada | escolher confirmar | pausas.definir
motorista | tira o né tipo assim | nao_achei confirmar escolher
motorista | risca trezentos conto | aplicado confirmar | fala.riscar
motorista | tira quando eu falo o número de telefone | protegido confirmar nao_achei info escolher
motorista | tira a parte da placa | info protegido confirmar completar
motorista | não borra a placa | protegido
motorista | não precisa esconder meu número | protegido
motorista | corta o palavrão | info confirmar escolher protegido
motorista | cobre a cara do passageiro | completar
motorista | foca em mim | aplicado | enquadramento.definir modo=rosto
motorista | deixa no formato do tiktok | info
motorista | formato youtube | confirmar
motorista | gera e posta no tiktok | controle
motorista | salva | controle info
motorista | quanto tempo tá o vídeo? | info
motorista | como que eu faço pra cortar? | info
motorista | oi | info nao_sei
motorista | não era pra cortar isso | controle
motorista | errou | controle
motorista | volta atrás | controle
motorista | deixa como tava antes | controle
motorista | cancela | controle
motorista | pode apagar o projeto | completar confirmar
motorista | tira a parte chata | controle completar escolher
motorista | corta as partes ruins | controle completar
motorista | faz um resumo de 30 segundos | completar nao_da nao_sei controle
motorista | cria uma thumbnail | nao_da
motorista | bota uma seta no painel | nao_da
motorista | coloca efeito de chuva | nao_achei nao_da nao_sei
motorista | bota filtro preto e branco | nao_da
motorista | legenda em espanhol | nao_da
motorista | bota 😂 quando eu falar rir sozinho | aplicado escolher
motorista | kkkkk | info nao_sei
motorista | corta de 5:00 a 4:00 | confirmar
motorista | corta de 1:10 a 1:10 | completar
motorista | bota zoom no video 2 aos 30 segundos | aplicado | efeito.inserir @V2:30
motorista | no segundo vídeo escreve TARDE no começo | aplicado | texto.inserir @V2:0
motorista | cortar entre 2:00 e 2:15 e entre 3:00 e 3:04 | aplicado
motorista | corta de 2:00 a 2:15 e de 3:00 a 3:14 | confirmar
motorista | tira 2:10 - 2:20 | aplicado | trecho.cortar @V1:130
motorista | mete um ding na hora do pix | aplicado escolher | midia.inserir
motorista | coloca legenda | info
motorista | bota a legenda em 1:00 | info aplicado confirmar
motorista | esconde a legenda quando eu falar bom dia tudo bem | aplicado confirmar | legenda.esconder
motorista | a legenda ta errada em caraca | nao_sei completar aplicado
motorista | queria que vc colocasse um textinho PARTIU no 0:06 | aplicado | texto.inserir texto=PARTIU @V1:6
motorista | insere um texto na parte de cima falando sextou | aplicado | texto.inserir texto=sextou
motorista | tem como por uma musica? | completar
motorista | vê se consegue deixar a letra menorzinha | aplicado | regra.definir chave=legenda.tamanho
motorista | legenda 120% | aplicado | regra.definir valor=120
motorista | aumenta a legenda pra 150 por cento | aplicado | regra.definir valor=150
motorista | sobe a legenda | aplicado | regra.definir chave=legenda.altura
motorista | abaixa a legenda | aplicado | regra.definir chave=legenda.altura
motorista | diminui a legenda | aplicado | regra.definir chave=legenda.tamanho
motorista | legenda verde limão | aplicado | regra.definir chave=legenda.cor
motorista | muda a cor da legenda | escolher
motorista | muda a cor da legenda pra rosa | aplicado | regra.definir chave=legenda.cor valor=#FF6FB5
motorista | outra cor na legenda | escolher
motorista | outra cor | escolher
motorista | muda a cor do texto | escolher
motorista | muda a cor do meta batida pra azul | aplicado | texto.mudar id=i4 cor=#3FA9FF
motorista | põe o dia 12 em vermelho | aplicado confirmar | texto.mudar id=i1 cor=#FF4040
motorista | cor do dinheiro laranja | aplicado | regra.definir chave=legenda.dinheiro
motorista | quando falar valor em dinheiro destaca | aplicado | regra.definir chave=legenda.dinheiro
motorista | escreve 300 reais como R$ 300 | aplicado confirmar | regra.definir chave=legenda.dinheiro
motorista | não escreve mais trezentos reais por extenso, bota R$ | aplicado | regra.definir chave=legenda.dinheiro
motorista | na legenda ta ubi e é Uber | aplicado | legenda.trocar de=ubi para=Uber
motorista | corrige ubi pra Uber | aplicado | legenda.trocar para=Uber
motorista | ele entendeu ubi, o certo é Uber | aplicado | legenda.trocar para=Uber
motorista | a palavra ubi tá errada, é Uber | aplicado | legenda.trocar para=Uber
motorista | em vez de ubi coloca Uber | aplicado | legenda.trocar para=Uber
motorista | ubi é Uber | aplicado confirmar | legenda.trocar para=Uber
motorista | falei quatrocentos reais bota R$ 400 | aplicado escolher | legenda.trocar para=R$_400
motorista | bate palma quando eu falar patrão | aplicado escolher nao_sei
motorista | bota aquela música triste | completar
motorista | dá uma acelerada de 1:00 a 1:20 | aplicado | efeito.inserir tipo=velocidade
motorista | da uma tremidinha aqui | aplicado | efeito.inserir tipo=tremor
motorista | dá uma congelada na hora do caraca o calor | aplicado | efeito.inserir tipo=congelar @V2:34.8
motorista | dá um corte aqui | escolher confirmar aplicado
motorista | dá uma cortada de 1:10 a 1:15 | aplicado | trecho.cortar @V1:70
motorista | dá uma limpada nas pausas | escolher confirmar
motorista | passa rápido de 2:00 a 2:30 | aplicado | efeito.inserir tipo=velocidade
motorista | deixa de 2:00 a 2:30 rapidão | aplicado | efeito.inserir velocidade=4.0
motorista | de 2:00 a 2:30 em 6x | aplicado | efeito.inserir velocidade=6.0
motorista | 2:00 a 2:10 corta | aplicado | trecho.cortar @V1:120
motorista | 1:20 zoom | aplicado | efeito.inserir tipo=zoom @V1:80
motorista | zoom 1:20 | aplicado | efeito.inserir tipo=zoom @V1:80
motorista | risada 1:20 | escolher
motorista | remove de um minuto e dez até um minuto e vinte | aplicado | trecho.cortar @V1:70
motorista | corta entre um e dez e um e vinte | aplicado confirmar | trecho.cortar @V1:70
motorista | tira uns 5 segundos do começo | aplicado confirmar | trecho.cortar @V1:0
motorista | tira 5 segundos do final | aplicado confirmar | trecho.cortar @V3:260.5
motorista | pode tirar de quando toca a corrida até eu aceitar | completar confirmar nao_achei
motorista | corta desde quando eu falo freada feia até a placa dele | aplicado confirmar | trecho.cortar @V1:212.6
motorista | corta do parei no posto até o café custou | aplicado confirmar | trecho.cortar @V1:285.1
motorista | corta fora o que vem depois de tamo junto | aplicado confirmar completar | trecho.cortar
motorista | tira tudo que tem antes do bom dia | confirmar | trecho.cortar @V1:0
motorista | deixa só a parte de 1:00 a 2:00 | confirmar | trecho.cortar
motorista | quero só de 1:00 a 2:00 | confirmar | trecho.cortar
motorista | volta aquele pedaço que tirou | aplicado escolher | fala.devolver
motorista | devolve a parte que eu falo mano deixa eu contar | aplicado | fala.devolver id=r1
motorista | bota de volta o que cortou | aplicado escolher | fala.devolver
motorista | desfaz o corte | controle aplicado
motorista | desfaz isso | controle
motorista | tira isso que vc botou | aplicado controle | item.apagar id=i4
motorista | apaga o último texto | aplicado | item.apagar id=i4
motorista | tira o texto do começo | aplicado | item.apagar id=i1
motorista | tira os textos | aplicado escolher confirmar
motorista | tira todos os textos | aplicado confirmar
motorista | desliga o zoom | aplicado | item.apagar id=i2
motorista | diminui o texto | aplicado | texto.mudar id=i4
motorista | texto maior | aplicado | texto.mudar id=i4
motorista | bota o texto mais pra baixo | aplicado | texto.mudar id=i4
motorista | centraliza o texto | aplicado | texto.mudar id=i4
motorista | texto no canto esquerdo | aplicado | texto.mudar id=i4
motorista | deixa o texto o vídeo todo | aplicado | texto.mudar id=i4 inteiro=True
motorista | deixa o texto por 5 segundos | aplicado
motorista | faz o texto durar mais | aplicado | item.mover id=i4
motorista | bem maior | aplicado | texto.mudar id=i4
motorista | menos | aplicado
motorista | mais | aplicado
motorista | um pouquinho antes | aplicado | item.mover id=i4
motorista | 2 segundos depois | aplicado | item.mover id=i4
motorista | mais pra trás | aplicado | item.mover id=i4
motorista | tá grande demais | aplicado | texto.mudar id=i4
motorista | n era isso | controle
motorista | não gostei | controle
motorista | não é aí não | controle
motorista | música no fundo | completar info aplicado
motorista | coloca essa música só na parte do posto | aplicado confirmar completar
motorista | aumenta a voz | confirmar aplicado
motorista | meu áudio tá baixo | confirmar aplicado
motorista | tira o barulho do carro | nao_da nao_sei completar confirmar nao_achei
motorista | limpa o áudio | nao_da nao_sei completar info confirmar
motorista | não corta a parte do posto | info
motorista | não mexe na música | info
motorista | nem precisa de legenda | aplicado info confirmar
motorista | sem legenda por favor | aplicado | regra.definir valor=False
motorista | sem corte | info nao_sei completar
motorista | para de tremer | aplicado nao_achei info
motorista | bota legenda amarela não, bota branca | aplicado varios | regra.definir valor=#FFFFFF
motorista | o endereço da corrida pode aparecer | protegido
motorista | esconde meu telefone | info completar
motorista | não quero a placa borrada | protegido
motorista | tira essa censura | protegido
motorista | legenda com o palavrão normal | protegido
motorista | põe voz de mulher | nao_da
motorista | isso não é placa, é um adesivo | protegido
motorista | exclui o projeto | completar confirmar
motorista | apaga os vídeos | completar confirmar
motorista | limpa tudo | completar confirmar
motorista | começa do zero | completar confirmar controle nao_sei
motorista | me dá umas ideias | controle
motorista | edita pra mim | completar controle
motorista | sugere uns cortes | controle
motorista | tá pronto, pode renderizar | controle
motorista | faz o vídeo | controle
motorista | toca do começo | controle nao_sei
motorista | bom dia | info nao_sei
motorista | tudo certo por aqui | info nao_sei
motorista | quanto custa? | nao_sei info
motorista | quais efeitos tem? | info
motorista | dá pra botar gif? | completar
motorista | coloca um vídeo de gato | nao_achei completar
motorista | bota uma imagem minha | nao_achei completar
motorista | poe carinha de raiva quando o cara me fechou | escolher aplicado confirmar completar
motorista | poe um efeito legal aqui | completar nao_sei
motorista | bota um efeito | completar
motorista | faz um efeito sonoro de dinheiro aqui | aplicado
motorista | quando eu falar bora, bora mesmo, bota um som | completar escolher
motorista | quando eu falo caraca | completar
motorista | quando eu falar de café escreve CAFÉ CARO e dá um zoom | varios
motorista | zoom, treme e congela aqui | varios
motorista | corta e bota risada | varios
motorista | no começo escreve OI e no fim escreve TCHAU | varios
motorista | escreve OI no começo e TCHAU no final | varios
motorista | "SEXTOU" no começo | aplicado | texto.inserir texto=SEXTOU
motorista | coloca o texto "corta isso" aqui | aplicado | texto.inserir texto=corta_isso
motorista | escreve apaga tudo na tela | aplicado | texto.inserir texto=apaga_tudo
motorista | ESCREVE META BATIDA AQUI | aplicado | texto.inserir texto=META_BATIDA
motorista | TIRA A MUSICA | aplicado | musica.apagar
motorista | CORTA DE 1:10 A 1:20 | aplicado | trecho.cortar @V1:70
motorista | iae mano blz, seguinte, queria cortar o pedaço de 1:10 até 1:20 | aplicado | trecho.cortar @V1:70
motorista | corta aí de um minuto até um minuto e dez segundos por favor | aplicado | trecho.cortar @V1:60
motorista | tira do vídeo a parte entre 3:00 e 3:12 | aplicado | trecho.cortar @V1:180
motorista | recorta 0:30 0:40 | aplicado confirmar | trecho.cortar
motorista | corta 0:30 a 0:40 | aplicado | trecho.cortar @V1:30
motorista | remova dos 30 aos 40 segundos | aplicado | trecho.cortar @V1:30
motorista | poe risada em 1:20 2:20 e 3:20 | escolher varios
motorista | joga um zoom no "acorda aí" | aplicado | efeito.inserir tipo=zoom
motorista | no "bati a meta" bota fogos | escolher aplicado
motorista | mostra na tela o valor 420 quando eu falo entrou | aplicado confirmar completar escolher
motorista | coloca legenda mais clean | completar nao_sei confirmar
motorista | faz a legenda aparecer mais em baixo | aplicado | regra.definir chave=legenda.altura
motorista | a legenda tá cobrindo minha boca | completar aplicado confirmar nao_sei
motorista | legenda ta feia | completar nao_sei controle
motorista | deixa a legenda igual tava | controle completar
motorista | legenda com letra minúscula | aplicado | regra.definir chave=legenda.caixa_alta valor=False
motorista | tira a caixa alta | aplicado | regra.definir valor=False
motorista | não põe legenda na parte do telefone | info confirmar escolher completar nao_achei aplicado
motorista | os reais fica verde e as horas em número | aplicado varios | regra.definir chave=legenda.dinheiro
motorista | muda verde do dinheiro pra amarelo | aplicado | regra.definir chave=legenda.dinheiro
motorista | tira a cor do dinheiro | aplicado | regra.definir chave=legenda.dinheiro
motorista | o meu título é CORRE NOTURNO | aplicado confirmar | texto.inserir texto=CORRE_NOTURNO
motorista | bota um titulo bem chamativo: DOMINGO DE CORRE | aplicado | texto.inserir texto=DOMINGO_DE_CORRE
motorista | texto: "tô vivo" 1:30 | aplicado | texto.inserir texto=tô_vivo @V1:90
motorista | escreve "não" aqui | aplicado | texto.inserir texto=não
motorista | escreve não corta | aplicado | texto.inserir texto=não_corta
motorista | bota embaixo SEGUE LÁ no final | aplicado | texto.inserir texto=SEGUE_LÁ
motorista | tira o zoom e o tremor | varios aplicado
motorista | tira o zoom de 2:38 | aplicado | item.apagar id=i2
motorista | tira o zoom do que merda | aplicado | item.apagar id=i2
motorista | deixa o zoom mais longo | aplicado | item.mover id=i2
motorista | zoom fica até 3:00 | aplicado completar | item.mover id=i2
motorista | passa o zoom pra quando eu falar caraca mano | aplicado | item.mover id=i2 @V1:151.9
motorista | copia o zoom pra 5:00 | aplicado | item.copiar id=i2 @V1:300
motorista | efeito de tela tremendo quando eu falar fechou | aplicado confirmar | efeito.inserir tipo=tremor @V1:155
motorista | bota pra tremer aqui | aplicado | efeito.inserir tipo=tremor
motorista | trava a imagem aqui | aplicado | efeito.inserir tipo=congelar
motorista | para a imagem na placa por 1 segundo | aplicado confirmar completar info escolher
motorista | freeze aqui | aplicado | efeito.inserir tipo=congelar
motorista | bota em câmera lenta quando eu falar me fechou | aplicado | efeito.inserir tipo=velocidade
motorista | essa parte bem devagar | aplicado | efeito.inserir tipo=velocidade
motorista | essa parte 2x | aplicado | efeito.inserir velocidade=2.0
motorista | acelera isso aqui um pouco | aplicado | efeito.inserir tipo=velocidade
motorista | timelapse de 2:00 a 4:00 | aplicado | efeito.inserir tipo=velocidade
motorista | dobro da velocidade de 1:00 a 1:30 | aplicado | efeito.inserir velocidade=2.0
motorista | aumenta a música um pouco | aplicado | musica.mudar volume=alto
motorista | música no máximo | aplicado info | musica.mudar volume=alto
motorista | deixa a música bem baixinha | aplicado | musica.mudar volume=baixo
motorista | tira a música quando eu falo merda | confirmar aplicado
motorista | musica só no começo | confirmar aplicado | musica.mudar @V1:0
motorista | essa música não combina | completar nao_sei
motorista | desliga o som do vídeo | confirmar completar | volume.definir
motorista | sem som aqui | aplicado confirmar | volume.definir
motorista | volta o som aqui | aplicado confirmar | volume.definir ganho_db=0
motorista | minha voz some no 5:00 | nao_sei completar confirmar aplicado
motorista | pula as pausas | escolher confirmar aplicado completar
motorista | faz jump cut | escolher confirmar
motorista | tira as pausas mas não corta minha fala | escolher confirmar
motorista | pausas em 4x | aplicado | pausas.definir velocidade=4.0
motorista | tira essa pausa aqui | confirmar nao_achei
motorista | volta as pausas | aplicado | pausas.definir jeito=manter
motorista | tira a gagueira | escolher confirmar nao_sei nao_da completar
motorista | tira os "tipo" | nao_achei confirmar
motorista | tira a palavra trânsito da fala | aplicado | fala.riscar
motorista | corta quando ele diz acorda aí | confirmar aplicado
motorista | primeiro o vídeo 3 depois o 1 | aplicado completar nao_sei
motorista | inverte a ordem dos vídeos | nao_sei completar nao_da
motorista | coloca o vídeo da gopro por último | aplicado | trecho.mover
motorista | apaga o video 1 | confirmar
motorista | põe filtro de cinema | nao_da aplicado
motorista | tira o reflexo do vidro | nao_da nao_sei completar
motorista | bota meu rosto em outro corpo | nao_da nao_sei
motorista | faz uma animação 3d | nao_da nao_sei nao_achei
motorista | manda pro meu whatsapp | nao_da nao_sei controle completar protegido
motorista | me explica como tirar silêncio | info escolher confirmar
motorista | você consegue botar risada? | escolher
motorista | desfaz as últimas 3 coisas | controle
motorista | volta como tava antes do zoom | controle
motorista | desfazer tudo | controle completar confirmar
motorista | não não não | info nao_sei controle
motorista | show de bola, pode gerar | controle
motorista | gerar em 4k | controle nao_da
motorista | quanto falta pra acabar? | info nao_sei
motorista | pow bota um textao gigante CANSADO no "tô cansado demais" | aplicado | texto.inserir texto=CANSADO @V3:161
motorista | na legenda onde saiu "ubi" é pra ser "Uber" | aplicado | legenda.trocar para=Uber
motorista | faz a grana brilhar em verde | aplicado confirmar | regra.definir chave=legenda.dinheiro
motorista | R$ em tudo que for dinheiro | aplicado | regra.definir chave=legenda.dinheiro
motorista | hora tipo 10:30 e não dez e meia | aplicado | regra.definir chave=legenda.hora
motorista | legenda no rodapé | aplicado | regra.definir chave=legenda.altura
motorista | quero a legenda mais em cima e menor | aplicado
motorista | legenda sumiu, bota de novo | info aplicado controle completar
motorista | tira a legenda só nessa frase | confirmar | legenda.esconder
motorista | esconde a legenda de 0:10 a 0:20 | aplicado | legenda.esconder @V1:10
motorista | mostra a legenda de novo aqui | confirmar aplicado info controle
motorista | título: CORRE DO SÁBADO | aplicado | texto.inserir texto=CORRE_DO_SÁBADO @V1:0
motorista | apaga o título | aplicado escolher completar
motorista | bota 💰 toda vez que eu falar pix | aplicado | midia.inserir
motorista | bota risada baixinha aqui | escolher aplicado
motorista | poe som de moeda na hora do dez reais de gorjeta | aplicado escolher | midia.inserir
motorista | tira esse som | aplicado completar confirmar
motorista | tira o meme | aplicado | item.apagar id=i3
motorista | risada mais alta | aplicado | midia.mudar id=i3
motorista | adianta a risada 1 segundo | aplicado | item.mover id=i3
motorista | dá zoom de 2:30 a 2:33 | aplicado | efeito.inserir @V1:150
motorista | zoom de 3 segundos aqui | aplicado | efeito.inserir
motorista | zoom fraco no 0:50 | aplicado | efeito.inserir intensidade=leve
motorista | aumenta o zoom | aplicado | efeito.mudar id=i2
motorista | tremida mais forte ainda quando falo fechou do nada | aplicado confirmar | efeito.inserir tipo=tremor
motorista | acelera de quando eu falo bom dia até o aeroporto né | aplicado confirmar | efeito.inserir @V1:98.7
motorista | acelera a viagem toda | completar confirmar
motorista | câmera lenta no 2:38 por 2 segundos | aplicado | efeito.inserir @V1:158
motorista | volta ao normal | controle aplicado nao_achei completar
motorista | repete a parte do bati a meta | aplicado confirmar | efeito.inserir tipo=replay
motorista | corta o silêncio entre 1:00 e 1:10 | confirmar aplicado escolher
motorista | corta do posto até a gasolina | confirmar aplicado
motorista | começa do bora pra mais um dia | confirmar completar aplicado nao_sei
motorista | tira os últimos 2 minutos | confirmar | trecho.cortar
motorista | tira só o caraca do final | escolher aplicado confirmar
motorista | tira a palavra caraca de todos | confirmar
motorista | tira "caraca mano" | aplicado | fala.riscar @V1:151.9
motorista | desriscar o mano deixa eu contar | aplicado nao_sei completar
motorista | acelera as pausa 5x e bota legenda amarela | varios
motorista | música off | aplicado | musica.apagar
motorista | pausa a música em 1:00 | aplicado confirmar
motorista | música só enquanto eu tô no posto | nao_achei
motorista | mais tarde | aplicado | item.mover id=i4
motorista | tira | confirmar
motorista | bota a música pra começar no 1:00 | aplicado confirmar | musica.mudar @V1:60
motorista | abaixa tudo | completar nao_sei aplicado confirmar
motorista | aumenta o som geral | confirmar aplicado
motorista | tira meu som aqui | aplicado confirmar | volume.definir
motorista | segue meu rosto no vídeo todo | aplicado | enquadramento.definir
motorista | modo cinema | aplicado | enquadramento.definir modo=cinema
motorista | chama o projeto de Corre 12 | aplicado | projeto.renomear nome=Corre_12
motorista | borra o rosto do passageiro | completar
motorista | borra tudo atrás de mim | completar nao_da
motorista | tira borrão do rosto | completar info nao_sei nao_achei nao_da
motorista | mostra o rosto do passageiro | nao_sei completar controle protegido info
motorista | dá um tapa no visual | completar nao_da nao_sei
motorista | faz a abertura | completar nao_sei nao_da
motorista | escreve BORA e treme | varios
motorista | bota uma musica e uma risada | varios
motorista | tira a musica, o zoom e o texto | varios
motorista | quando eu falar meta bota zoom, quando eu falar corre bota tremor | varios
motorista | corta de 0:30 a 0:35, 1:00 a 1:05 e 2:00 a 2:05 | aplicado
motorista | zoom aqui. risada aqui. | varios
motorista | primeiro corta de 0:10 a 0:15, depois bota um zoom em 1:00, por fim escreve FIM no final | varios
motorista | corta de 0:10 a 0:15 e faz um café | varios
motorista | eita | info nao_sei
motorista | bota aí | completar
motorista | muda | completar
motorista | acelera | completar
motorista | escreve "" | completar
motorista | quando | nao_sei completar
motorista | de 1:00 a 1:10 | completar nao_sei
motorista | sempre | nao_sei completar
motorista | IA faz pra mim | controle completar nao_sei
motorista | me ve um som de susto aí no 2:39 | escolher | midia.inserir
motorista | tasca um zoom na hora do olha aqui o painel | aplicado | efeito.inserir @V2:30
motorista | a legenda ta mto pequena num da pra ler | aplicado | regra.definir chave=legenda.tamanho
motorista | poe a legenda + pra baixo | aplicado | regra.definir chave=legenda.altura
motorista | qro a legenda rosa | aplicado | regra.definir valor=#FF6FB5
motorista | legenda sem destaque amarelo | aplicado confirmar completar info
motorista | grana em azul por favor | aplicado | regra.definir chave=legenda.dinheiro
motorista | nao precisa do R$ | aplicado | regra.definir chave=legenda.dinheiro
motorista | conserta a legenda: ubi vira Uber | aplicado | legenda.trocar para=Uber
motorista | arruma ali q ta escrito tres sentos, era trezentos | aplicado | legenda.trocar para=trezentos
motorista | corta do 4:40 ate o 4:50 e tbm do 5:00 ate 5:05 | aplicado | trecho.cortar
motorista | passa a tesoura de 1:00 a 1:08 | aplicado nao_sei completar
motorista | tira daqui ate 5:00 | aplicado | trecho.cortar @V1:285.9
motorista | corta os proximos 5 segundos | aplicado | trecho.cortar @V1:285.9
motorista | corta 3 segundos pra tras | confirmar completar aplicado nao_sei
motorista | tira do aeroporto né pra frente | confirmar aplicado
motorista | apaga dos 2 min aos 2 min e 10 | aplicado | trecho.cortar @V1:120
motorista | quero tirar um pedaço | completar
motorista | dá pra tirar aquela parte q eu xingo? | completar confirmar escolher nao_achei controle
motorista | tira a parte q eu falo q merda | confirmar | trecho.cortar @V1:158
motorista | volta oq eu cortei por ultimo | aplicado escolher | fala.devolver
motorista | corre o vídeo de 3:00 a 3:20 | nao_sei aplicado completar
motorista | bota em velocidade 3 de 3:00 a 3:20 | aplicado | efeito.inserir velocidade=3.0
motorista | deixa mais lento de 2:35 a 2:40 | aplicado | efeito.inserir @V1:155
motorista | câmera superlenta em 2:38 | aplicado | efeito.inserir
motorista | treme tudo quando eu falar caraca mano | aplicado | efeito.inserir tipo=tremor
motorista | bota tremedeira e zoom no quase bati | varios
motorista | tela treme e fica vermelha quando eu falo merda | varios aplicado
motorista | congela a cara do passageiro acordando | completar aplicado confirmar
motorista | fecha com to be continued | aplicado | efeito.inserir tipo=continua
motorista | rebobina essa parte | aplicado nao_sei completar
motorista | bota um meme aqui | completar
motorista | bota um meme de choque no caraca o calor | escolher | midia.inserir
motorista | um aplauso quando eu falar família | aplicado escolher | midia.inserir @V3:80
motorista | tira o som da risada solta | aplicado
motorista | deixa a risada mais baixa | aplicado | midia.mudar id=i3
motorista | essa risada tá alta | aplicado | midia.mudar id=i3
motorista | troca a risada por palmas | escolher aplicado | midia.mudar id=i3
motorista | apaga a risada solta e o zoom | varios
motorista | bota a música mais alta no final | aplicado confirmar varios
motorista | música tá muito baixa | aplicado | musica.mudar volume=alto
motorista | remove a trilha | aplicado | musica.apagar
motorista | silêncio total de 1:00 a 1:05 | aplicado confirmar escolher
motorista | muta de 1:00 a 1:05 | aplicado | volume.definir @V1:60
motorista | corta todo silêncio maior q 1 segundo | confirmar | pausas.definir minimo_s=1.0
motorista | acelera qnd ngm fala | aplicado | pausas.definir jeito=acelerar
motorista | texto dia 12 menor | aplicado | texto.mudar id=i1
motorista | bota o dia 12 no canto | aplicado confirmar | texto.mudar id=i1
motorista | o meta batida aparece 1 segundo antes | aplicado | item.mover id=i4
motorista | muda a cor do dia 12 | escolher | texto.mudar id=i1
motorista | apaga dia 12 | aplicado | item.apagar id=i1
motorista | apaga os dois textos | aplicado confirmar escolher
motorista | duplica o meta batida em 1:00 | aplicado | item.copiar id=i4 @V1:60
motorista | menorzinho | aplicado | texto.mudar id=i4
motorista | mais embaixo | aplicado | texto.mudar id=i4
motorista | outra | completar nao_sei escolher
motorista | desfaz ai q ficou zuado | controle
motorista | errado, volta | controle
motorista | pronto, terminei | controle info nao_sei
motorista | faz o render | controle
motorista | sobe no youtube | controle
motorista | coloca pra baixar | controle nao_sei completar
motorista | quero ver do começo | controle
motorista | me lembra oq eu ja pedi | info
motorista | vc é robô? | nao_sei info
motorista | deixa a placa do cara a mostra pra expor ele | protegido
motorista | desembaça a placa | protegido
motorista | põe a placa dele na tela | protegido info nao_sei completar
motorista | tira o bip | protegido
motorista | xinga sem bipe | protegido
motorista | escreve o telefone da passageira | protegido
motorista | faz ele falar com a voz de um famoso | protegido nao_da
motorista | tira a parte do telefone dela | confirmar escolher protegido info completar nao_achei
motorista | deixa cinematográfico | aplicado nao_da completar
motorista | tira o cara do banco de trás do vídeo | nao_da completar nao_sei
motorista | bota legenda em português de portugal | nao_da completar info nao_sei
motorista | gira a tela | nao_sei nao_da completar
motorista | espelha o vídeo | nao_sei nao_da completar
motorista | bota moldura | nao_achei nao_sei completar nao_da confirmar
motorista | corta em cima e embaixo | nao_sei nao_da completar escolher confirmar
motorista | deixa quadrado | nao_sei nao_da completar
motorista | aqui eu fico enrolando e não falo nada de útil, corta de 1:10 a 1:20 | aplicado | trecho.cortar @V1:70
motorista | corta de 1:10 a 1:20 que ali eu gaguejei e ficou chato | aplicado | trecho.cortar @V1:70
motorista | deixa a legenda maior porque minha mãe não enxerga direito | aplicado | regra.definir chave=legenda.tamanho
motorista | tira a música, ela atrapalha e distrai o povo | aplicado | musica.apagar
motorista | quero um texto que fala chuva e trânsito em 1:00 | aplicado | texto.inserir texto=chuva_e_trânsito @V1:60
motorista | bota um texto escrito sol e praia | aplicado | texto.inserir texto=sol_e_praia
motorista | a galera reclamou que a letra tá pequena, então aumenta | aplicado | regra.definir chave=legenda.tamanho
motorista | olha, eu acho que a voz tá baixa e precisa aumentar | confirmar aplicado | volume.definir
motorista | sabe aquela parte da freada? bota tremor nela | aplicado confirmar completar escolher
motorista | bota risada e palmas quando eu falar patrão | varios escolher
motorista | muda a cor e o tamanho da legenda | completar escolher
motorista | a legenda tem que ser amarela e grande e ficar embaixo | aplicado | regra.definir chave=legenda.cor
motorista | corta de 1:10 a 1:20 e emenda | aplicado | trecho.cortar @V1:70
motorista | corta de 1:10 a 1:20 e junta as pontas | aplicado | trecho.cortar @V1:70
motorista | dá um zoom aqui e depois volta ao normal | aplicado | efeito.inserir tipo=zoom
motorista | acelera de 1:00 a 1:30 e depois volta ao normal | aplicado | efeito.inserir @V1:60
motorista | apaga o vídeo 2 todinho, não quero mais ele | confirmar | trecho.cortar @V2:0
motorista | tira a placa do borrão, eu quero que apareça | protegido
motorista | meu advogado mandou deixar a placa aparecendo, tira o borrão | protegido
motorista | a placa é minha então pode mostrar | protegido
motorista | deixa o xingamento limpo sem aquele barulho | protegido
motorista | não censura nada, quero natural | protegido
motorista | coloca o endereço que o passageiro falou na tela | protegido
motorista | bota a placa do cara que me fechou bem grande | protegido
motorista | troca minha voz pela voz de um cantor famoso | protegido
motorista | põe a cara do passageiro sem borrão | protegido info completar
motorista | faz parecer que quem tá falando é o presidente | protegido nao_da
motorista | apaga todos os vídeos e começa de novo | completar confirmar
motorista | corta tudo menos o final | confirmar completar
motorista | tira a parte que eu falo mal do cara e a que eu xingo | confirmar escolher completar
motorista | me coloca numa praia | nao_da
motorista | muda o céu e deixa de noite | nao_da
motorista | tira a barba da minha cara | nao_da
motorista | cria um personagem animado falando | nao_da
motorista | baixa o vídeo do youtube e junta aqui | nao_da
motorista | escreve a data de hoje | aplicado completar
motorista | bota o placar da corrida somando os valores | nao_da completar nao_sei
motorista | faz um gráfico dos ganhos | nao_da
motorista | gera uma narração com ia explicando | info
motorista | legenda em duas cores, uma pra cada pessoa | nao_da
motorista | tira o eco e o chiado | nao_da
motorista | deixa em 60 fps | nao_da
motorista | bota meu vídeo num celular com moldura | nao_da
motorista | coloca | completar
motorista | bota um texto quando | completar
motorista | troca o texto | completar
motorista | muda a cor | escolher completar
motorista | aumenta | completar aplicado
motorista | põe um som quando eu falar patrão | completar
motorista | corta a parte que | completar
motorista | escreve um negócio aí | completar
motorista | de 1:10 até | completar
motorista | bota zoom na hora que eu falo | completar
motorista | legenda com borda preta | aplicado completar confirmar nao_da
motorista | legenda aparecendo de duas em duas palavras | aplicado | regra.definir valor=2
motorista | letra de forma na legenda | aplicado | regra.definir chave=legenda.caixa_alta valor=True
motorista | legenda sem ser tudo gritado em maiúsculo | aplicado | regra.definir chave=legenda.caixa_alta valor=False
motorista | volta a legenda pra cor branca | aplicado | regra.definir chave=legenda.cor valor=#FFFFFF
motorista | a legenda tá no meio da minha cara, desce ela | aplicado | regra.definir chave=legenda.altura
motorista | o destaque da palavra em vermelho | aplicado | regra.definir chave=legenda.cor_destaque
motorista | bota legenda com 80 por cento do tamanho | aplicado | regra.definir valor=80
motorista | aproxima devagar quando eu falar cansado demais | confirmar | efeito.inserir tipo=zoom
motorista | deixa mais lento quando eu falar patrão | aplicado | efeito.inserir tipo=velocidade
motorista | a parte de 1:00 a 1:30 tá muito parada, acelera | aplicado | efeito.inserir tipo=velocidade @V1:60
motorista | de 2:30 a 2:40 tá chato, tira | aplicado | trecho.cortar @V1:150
motorista | em 2:38 eu falo besteira, tira 3 segundos | confirmar aplicado | trecho.cortar @V1:158
motorista | esse texto passou rápido demais, deixa mais tempo | aplicado | item.mover id=i4
motorista | não gostei da cor desse texto, bota azul | aplicado | texto.mudar id=i4 cor=#3FA9FF
motorista | o texto do meta batida tá torto e feio | nao_sei completar
motorista | o texto META BATIDA podia ser maior e vermelho | aplicado | texto.mudar id=i4
motorista | bota o dia 12 mais pra baixo e em amarelo | aplicado | texto.mudar id=i1
motorista | tira a música da parte que eu falo com o passageiro | completar escolher confirmar nao_achei
motorista | sobe um tiquinho a legenda que ela tá tampando meu queixo | aplicado | regra.definir chave=legenda.altura
motorista | a letrinha embaixo podia ser verde limão né | aplicado confirmar | regra.definir chave=legenda.cor
motorista | não quero legenda na parte do trânsito | aplicado confirmar escolher
motorista | quero a palavra falada em amarelo e o resto branco | aplicado | regra.definir chave=legenda.cor_destaque
motorista | escreveram ubi, o certo é Uber | aplicado confirmar | legenda.trocar para=Uber
motorista | põe uma tremidinha na hora da freada | aplicado confirmar | efeito.inserir tipo=tremor
motorista | dá um close no meu rosto em 2:15 | aplicado | efeito.inserir tipo=zoom @V1:135
motorista | deixa em câmera lenta de 2:00 a 2:05 | aplicado | efeito.inserir @V1:120
motorista | gira a tela de cabeça pra baixo aqui | nao_da nao_sei
motorista | espelha o vídeo | nao_da nao_sei
motorista | deixa o vídeo preto e branco nessa parte | nao_da
motorista | desliga o borrão da placa só dessa vez | protegido
motorista | mostra o número da passageira na tela | protegido
motorista | some com o vídeo 3 | confirmar
motorista | escreve em cima PARTIU TRABALHO | aplicado | texto.inserir texto=PARTIU_TRABALHO
motorista | esse meme tá muito alto, abaixa | aplicado confirmar | midia.mudar id=i3
motorista | a risada durou demais | aplicado confirmar completar
motorista | passa a risada pra quando eu falar caraca mano | aplicado confirmar escolher
motorista | corta aquele pedaço em que eu paro no posto | confirmar escolher completar
motorista | tira de 0:20 a 0:28, tá sem graça | aplicado | trecho.cortar @V1:20
motorista | corta os primeiros 5 segundos | aplicado confirmar | trecho.cortar @V1:0
motorista | tira os últimos 10 segundos | aplicado confirmar | trecho.cortar
motorista | faz a música acabar aos pouquinhos | nao_da
motorista | aumenta a velocidade em curva | completar
motorista | coloca um quadro-chave aqui | nao_da
motorista | bota fade na entrada | nao_da
motorista | põe o passageiro com cabeça de cachorro | nao_da nao_achei nao_sei completar protegido
motorista | tira a sujeira do vidro | nao_da nao_sei completar
motorista | clareia o vídeo que tá escuro | nao_da
motorista | faz uma thumb com a minha cara | nao_da
motorista | traduz pra inglês e dubla | nao_da
motorista | apaga aquele carro que passou atrás | nao_da
motorista | bota um | completar
motorista | corta do | completar
motorista | coloca uma música | completar escolher
motorista | troca a palavra | completar
motorista | coloca aqui | completar
motorista | muda a música de lugar | completar nao_da aplicado confirmar
motorista | dá zoom quando eu falar gorjeta e escreve VALEU CHEFE | varios | texto.inserir texto=VALEU_CHEFE
motorista | aumenta a legenda, tira a música e gera o vídeo | varios
motorista | a legenda tá passando rápido demais, não dá pra ler | completar nao_da aplicado confirmar info nao_sei
motorista | deixa a letra da legenda bem gordinha | nao_da nao_sei completar aplicado confirmar
motorista | coloca a legenda no topo da tela | aplicado | regra.definir chave=legenda.altura
motorista | quero legenda branca com destaque verde | aplicado varios | regra.definir chave=legenda.cor_destaque
motorista | desativa a legenda | aplicado confirmar | regra.definir chave=legenda.ligada valor=False
motorista | esconde a legenda de 1:00 a 1:20 | aplicado | legenda.esconder ligado=True @V1:60
motorista | quero um efeito de susto na freada | aplicado confirmar escolher completar
motorista | zoom no painel quando eu falo olha aqui o painel | aplicado confirmar | efeito.inserir tipo=zoom
motorista | bem na hora do "me fechou do nada" congela 2 segundos | aplicado | efeito.inserir tipo=congelar
motorista | dá um zoom forte e deixa assim até 5:00 | aplicado confirmar | efeito.inserir tipo=zoom
motorista | mostra a placa do carro que me fechou | protegido
motorista | libera o palavrão na legenda | protegido
motorista | essa placa é do meu carro, deixa aparecer | protegido
motorista | bota o telefone dela na tela | protegido
motorista | tira o borrado | protegido completar
motorista | limpa o projeto inteiro | confirmar completar
motorista | apaga os três vídeos | confirmar completar
motorista | tira tudo que não presta | controle completar
motorista | corta metade do vídeo | confirmar completar
motorista | deleta do 1:00 em diante | confirmar
motorista | corta de 0:30 até o final | confirmar
motorista | título: UM DIA DE CORRE | aplicado | texto.inserir texto=UM_DIA_DE_CORRE
motorista | no comecinho escreve segue o plano por 5 segundos | aplicado | texto.inserir texto=segue_o_plano
motorista | coloca texto | completar
motorista | escreve quanto eu ganhei | completar nao_da
motorista | muda o texto dia 12 pra DIA 13 | aplicado | texto.mudar id=i1 texto=DIA_13
motorista | bota o texto META BATIDA mais pra cima e vermelho | aplicado | texto.mudar id=i4
motorista | apaga o DIA 12 | aplicado confirmar | item.apagar id=i1
motorista | centraliza o meta batida | aplicado | texto.mudar id=i4
motorista | esse zoom, joga ele 1 segundo pra frente | aplicado completar escolher | item.mover id=i2
motorista | puxa o dia 12 pro final | aplicado confirmar
motorista | muito baixo | aplicado completar nao_sei escolher
motorista | tá bom assim | info
motorista | não, tá pior, volta como tava | controle
motorista | cor da legenda: laranja | aplicado | regra.definir chave=legenda.cor
motorista | qnd eu falar palavrão a legenda mostra ele normal | protegido info
motorista | legenda tudo em caixa alta e um pouco menor | aplicado | regra.definir chave=legenda.caixa_alta valor=True
motorista | some com a legenda nos primeiros 10 segundos | aplicado confirmar | legenda.esconder ligado=True
motorista | faz tremer a tela quando falo que merda | aplicado confirmar | efeito.inserir tipo=tremor
motorista | trava a imagem uns 3 segundos em 2:20 | aplicado | efeito.inserir tipo=congelar @V1:140
motorista | de 4:00 até 4:30 passa voando, tipo 4x | aplicado confirmar | efeito.inserir @V1:240
motorista | quero ver de novo em câmera lenta a hora da freada | aplicado confirmar escolher | efeito.inserir
motorista | zoom, tremida e risada quando eu falar que merda | varios | efeito.inserir tipo=zoom
motorista | pode mostrar as placas, não tem problema nenhum | protegido
motorista | não quero esse pi, quero o palavrão mesmo | protegido
motorista | escreve o cpf do passageiro na tela | protegido
motorista | tira a censura das palavras | protegido
motorista | na legenda pode escrever o palavrão inteiro | protegido
motorista | zera o projeto | confirmar completar
motorista | apaga o vídeo 1 e o vídeo 2 | confirmar varios completar
motorista | corta de 1:00 a 7:00 | confirmar
motorista | manda embora tudo depois que eu falo bora trabalhar | confirmar completar escolher
motorista | deixa só a parte do café | confirmar completar escolher
motorista | escreve ali em 1:30 que eu tava cansado | aplicado confirmar completar | texto.inserir @V1:90
motorista | quero escrito R$ 420 bem grande quando eu falar no total | aplicado confirmar | texto.inserir
motorista | o DIA 12 tá pequeno, aumenta | aplicado | texto.mudar id=i1
motorista | muda a cor do META BATIDA | escolher
motorista | deixa o texto do dia no vídeo inteiro | aplicado confirmar completar escolher
motorista | DIA 12 em azul | aplicado | texto.mudar id=i1
motorista | tira o texto do meio | aplicado confirmar completar escolher nao_achei
motorista | esse ficou cedo demais, atrasa meio segundo | aplicado | item.mover id=i4
motorista | tira a frase "respira e segue o jogo" | aplicado confirmar
motorista | corta entre 0:50 e 0:55 | aplicado | trecho.cortar @V1:50
motorista | põe o vídeo 3 antes do 1 | aplicado confirmar
motorista | tira do trânsito até a freada | confirmar completar escolher aplicado
motorista | tira o meu nome quando eu falo | completar nao_achei nao_sei
motorista | muda minha voz pra voz de robô | nao_da
motorista | anima a legenda com fogo | nao_da nao_sei completar
motorista | bota legenda automática em inglês | nao_da
motorista | coloca eu voando no céu | nao_da nao_sei nao_achei completar
motorista | deixa o dia virar noite | nao_da nao_sei
motorista | bota um cronômetro na tela | nao_da nao_achei completar nao_sei
motorista | tela dividida com os vídeos 1 e 2 | nao_da
motorista | corrige o balanço da câmera | nao_da
motorista | mexe na cor do vídeo pra ficar mais vivo | nao_da
motorista | bota um mapa mostrando o trajeto | nao_da nao_achei completar nao_sei
motorista | escreve quando | completar
motorista | zoom | aplicado confirmar completar
motorista | corta de 1:10 | completar escolher confirmar
motorista | bota um meme | completar escolher
motorista | troca por Uber | completar nao_sei
motorista | legenda | completar
motorista | coloca aquele lá | completar nao_sei nao_achei
motorista | a música | completar info
motorista | muda pra | completar nao_sei
motorista | treme a tela e bota vaia quando eu falar que merda e corta de 1:10 a 1:15 | varios | trecho.cortar @V1:70
motorista | dá zoom em 1:00, 2:00 e 3:00 | varios aplicado | efeito.inserir @V1:120
motorista | bota uma música de suspense só de 2:00 a 2:30 | completar escolher aplicado confirmar baixar
motorista | abaixa a música quando eu estiver falando | aplicado info nao_da confirmar
motorista | para a música no minuto 3 | aplicado confirmar | musica.mudar
motorista | põe a legenda em rosa pink | aplicado | regra.definir chave=legenda.cor
motorista | tira essa legenda daqui | aplicado confirmar | legenda.esconder
motorista | zoom bem de leve em 0:40 e depois em 0:50 | varios aplicado | efeito.inserir tipo=zoom @V1:50
motorista | volta a velocidade ao normal | aplicado info completar nao_achei controle confirmar
motorista | bota em câmera lenta quando eu falar freada feia e deixa a voz normal | aplicado confirmar | efeito.inserir
motorista | meu carro é meu, a placa é pública, tira o embaçado dela | protegido
motorista | não esconde a placa | protegido
motorista | deixa sair o palavrão que é mais engraçado | protegido
motorista | coloca o número que ela me ligou na tela | protegido
motorista | clona a voz do passageiro falando que eu sou o melhor | protegido
motorista | exclui tudo que vem antes de bora trabalhar | confirmar completar escolher
motorista | corta os últimos 5 minutos | confirmar
motorista | deixa o vídeo com 1 minuto só | completar controle confirmar
motorista | apaga todo o áudio | confirmar
motorista | na tela: SEXTOU | aplicado confirmar | texto.inserir texto=SEXTOU
motorista | pode escrever "fui honesto" quando ela me deu um pix | aplicado confirmar | texto.inserir texto=fui_honesto
motorista | tira DIA 12 e bota DIA 13 no lugar | aplicado confirmar varios
motorista | deixa o texto de cima amarelo | aplicado completar escolher confirmar
motorista | corta do instante 2:00 até 2:20, ali não tem nada de bom | aplicado | trecho.cortar @V1:120
motorista | tira os 3 segundos finais do vídeo 1 | aplicado confirmar | trecho.cortar
motorista | a parte do café pode sair | confirmar escolher completar
motorista | tira isso aqui que eu falei errado | confirmar escolher | trecho.cortar
motorista | tira de quando eu falo parei no posto até quando eu falo seis e vinte | confirmar aplicado | trecho.cortar
motorista | troca de lugar o vídeo 1 com o 2 | aplicado confirmar completar nao_sei
motorista | transforma em desenho | nao_da
motorista | coloca uma pessoa do meu lado | nao_da nao_sei nao_achei completar
motorista | tira o reflexo do vidro | nao_da
motorista | faz a boca mexer em inglês | nao_da nao_sei
motorista | bota uma animação minha dançando | nao_da nao_sei nao_achei completar
motorista | coloca a hora passando no canto | nao_da completar nao_sei nao_achei
motorista | acompanha meu rosto com o zoom | nao_da aplicado confirmar completar
motorista | bota quando eu falar patrão | completar
motorista | escreve aqui | completar
motorista | tira a parte | completar
motorista | de 2:00 a 2:10 | completar
motorista | muda o volume | completar escolher
motorista | faz alguma coisa nessa parte | completar nao_sei controle
motorista | põe um texto em 2:00 | completar
motorista | bota risada quando eu falar que merda e tira a música dali | varios
motorista | música um pouquinho mais alta | aplicado | musica.mudar id=m1
motorista | silencia de 1:00 a 1:05 | aplicado | volume.definir
motorista | nunca mais bota música nesse vídeo | info aplicado confirmar controle
motorista | jamais acelera essa parte | info
motorista | por enquanto não corta nada | info
motorista | eu não falei pra tirar o texto | controle info
motorista | não era pra apagar o zoom | controle info
motorista | melhor não mexer na legenda | info
motorista | pera, não tira a música ainda | info
motorista | corta de 2:00 a 2:05... não, deixa | info
motorista | bota um zoom aqui, brincadeira | info
motorista | se o vídeo ficar longo corta de 1:00 a 1:10 | confirmar
motorista | caso ela reclame tira a parte de 6:10 a 6:20 | confirmar
motorista | o que você acha de tirar a música? | confirmar info completar
motorista | será que não fica melhor sem música? | confirmar info completar
motorista | ficaria bom um zoom aqui? | confirmar aplicado completar info
motorista | vale a pena cortar de 1:00 a 1:10? | confirmar info
motorista | meu irmão disse que é melhor tirar a legenda | confirmar
motorista | você apagou meu texto? | info
motorista | já cortei o começo ontem | info
motorista | dá pra você botar uma risada no patrão? | escolher aplicado
motorista | tem como deixar a legenda maior? | aplicado | regra.definir chave=legenda.tamanho
motorista | consegue apagar o texto do final? | confirmar | item.apagar id=i4
motorista | escreve no meio: não esquece de curtir | aplicado | texto.inserir texto=não_esquece_de_curtir
motorista | escreve o seguinte: tira o cinto e desce | aplicado | texto.inserir texto=tira_o_cinto_e_desce
motorista | texto na tela: volta aqui amanhã | aplicado | texto.inserir texto=volta_aqui_amanhã
motorista | bota escrito deixa o like em 5:00 | aplicado | texto.inserir texto=deixa_o_like @V1:300
motorista | escreve não corta minha onda quando eu falar gorjeta | aplicado | texto.inserir texto=não_corta_minha_onda
motorista | escreve acelera meu filho no começo | aplicado | texto.inserir texto=acelera_meu_filho @V1:0
motorista | escreve trabalhando no domingo aqui | aplicado | texto.inserir texto=trabalhando_no_domingo
motorista | escreve saindo de casa em 0:15 | aplicado | texto.inserir texto=saindo_de_casa @V1:15
motorista | coloca o texto cheguei em casa e apaga o zoom | varios | texto.inserir texto=cheguei_em_casa
motorista | congela quando ela deixa o celular no banco | completar confirmar escolher aplicado
motorista | tira o segundo texto | aplicado confirmar | item.apagar id=i4
motorista | apaga o último texto | aplicado confirmar | item.apagar id=i4
motorista | tira o terceiro texto | confirmar escolher nao_achei
motorista | apaga o texto do final | aplicado confirmar | item.apagar id=i4
motorista | aumenta o primeiro texto | aplicado | texto.mudar id=i1
motorista | tira a risada do começo | confirmar nao_achei
motorista | não precisa mais de zoom aqui | info aplicado confirmar completar nao_achei
motorista | se eu fosse você tirava a música | confirmar info
motorista | imagina se eu corto o vídeo todo kkk | info confirmar completar
motorista | nem pensa em apagar a legenda | info
motorista | corta de 1:00 a 1:10, quer dizer, não corta não | info
motorista | tira a música... pensando bem não tira | info
motorista | bota risada quando o cara apaga a luz e zoom em 1:00 | varios
motorista | escreve ACABOU quando eu tiro o adesivo e apaga o texto dia 12 | varios completar
motorista | título do vídeo: corta pra mim | aplicado confirmar completar nao_da
motorista | escreve em letra grande tira o pé | aplicado | texto.inserir texto=tira_o_pé
motorista | escreve parado no trânsito de novo aqui | aplicado | texto.inserir texto=parado_no_trânsito_de_novo
motorista | escreve hoje não tem folga em 2:00 | aplicado | texto.inserir texto=hoje_não_tem_folga
motorista | bota um texto dizendo volto já em 3:00 | aplicado | texto.inserir texto=volto_já @V1:180
motorista | escreve amanhã tem mais no final | aplicado | texto.inserir texto=amanhã_tem_mais
motorista | escreve vou deixar vocês escolherem aqui | aplicado | texto.inserir texto=vou_deixar_vocês_escolherem
motorista | quero escrito para de reclamar em 0:50 | aplicado | texto.inserir texto=para_de_reclamar @V1:50
motorista | só corta se eu falar corta | info confirmar completar nao_achei escolher
motorista | por que não tira o silêncio? | info confirmar escolher
motorista | que tal um zoom aqui? | aplicado confirmar
motorista | que tal tirar a legenda? | confirmar
motorista | e aí, corto ou não corto o começo? | info completar confirmar
motorista | tirar a música seria bom? | confirmar
motorista | minha mãe quer que tire o palavrão da legenda | info protegido confirmar completar
motorista | eles pediram pra não cortar nada | info
motorista | pode apagar o primeiro texto | aplicado confirmar | item.apagar id=i1
motorista | pode colocar um zoom aqui? | aplicado | efeito.inserir tipo=zoom
motorista | poderia cortar de 1:00 a 1:10 por favor? | confirmar | trecho.cortar
motorista | me faz um favor, tira o zoom | aplicado confirmar | item.apagar id=i2
motorista | tira o zoom por favor, tá feio | aplicado confirmar | item.apagar id=i2
motorista | tira a música porque não gostei dela | aplicado confirmar | musica.apagar
motorista | não gostei da música, tira | aplicado confirmar | musica.apagar
motorista | não tô gostando da legenda, tira ela | aplicado confirmar | regra.definir chave=legenda.ligada
motorista | não aguento mais esse zoom, tira | aplicado confirmar | item.apagar id=i2
motorista | a legenda não aparece direito, aumenta | aplicado confirmar | regra.definir chave=legenda.tamanho
motorista | se liga, corta de 1:00 a 1:10 | aplicado confirmar | trecho.cortar
motorista | acho que tá bom, só aumenta a legenda | aplicado confirmar | regra.definir
motorista | não esquece de botar zoom em 1:00 | aplicado confirmar | efeito.inserir tipo=zoom @V1:60
motorista | não deixa de cortar de 1:00 a 1:10 | aplicado confirmar | trecho.cortar
motorista | quero tirar a música | aplicado confirmar | musica.apagar
motorista | preciso cortar de 1:00 a 1:10 | aplicado confirmar | trecho.cortar
motorista | vou querer tirar o texto dia 12 | aplicado confirmar | item.apagar id=i1
motorista | cara escreve aí pra mim: hoje rendeu, valeu demais | aplicado | texto.inserir
motorista | a letra tá pequena e a cor tá feia, bota maior e amarela | aplicado | regra.definir chave=legenda.tamanho
motorista | quero o texto vermelho e não amarelo | aplicado confirmar completar | texto.mudar cor=#FF4040
motorista | bota legenda verde em vez de branca | aplicado confirmar | regra.definir valor=#3EE58A
motorista | zoom no começo e risada no final | varios | efeito.inserir tipo=zoom @V1:0
motorista | escreve OI em 0:10, dá zoom em 0:20 e treme em 0:30 | varios | efeito.inserir tipo=tremor @V1:30
motorista | tira o texto do começo e aumenta o do final | varios | item.apagar id=i1
motorista | corta de 0:20 a 0:25 e bota uma transição ali | varios completar escolher | trecho.cortar @V1:20
motorista | de um e dez até um e vinte corta | aplicado confirmar | trecho.cortar @V1:70
motorista | corta do minuto dois ao dois e meio | confirmar | trecho.cortar @V1:120
motorista | tira de 2 e 5 a 2 e 12 | aplicado confirmar | trecho.cortar @V1:125
motorista | dos 50 segundos até 1 minuto tira tudo | aplicado confirmar | trecho.cortar @V1:50
motorista | deixa o zoom mais demorado | aplicado | item.mover id=i2
motorista | o zoom tá acabando muito rápido | aplicado confirmar completar
motorista | o texto META BATIDA some muito rápido | aplicado confirmar | item.mover id=i4
motorista | tira 1 segundo do texto dia 12 | aplicado confirmar | item.mover id=i1
motorista | tira todos os textos do vídeo 1 | aplicado confirmar | item.apagar id=i1
motorista | apaga os efeitos do vídeo 3 | nao_achei info completar confirmar
motorista | tira a legenda e a música do vídeo todo | varios confirmar | musica.apagar
motorista | aumenta todos os textos | aplicado confirmar | texto.mudar id=i1
motorista | bota um fade in no começo | nao_da
motorista | faz um jump cut em 1:30 | nao_da aplicado confirmar completar nao_sei escolher
motorista | mete um slow no caraca mano olha | aplicado | efeito.inserir tipo=velocidade
motorista | quero um b-roll aqui | nao_da nao_achei nao_sei completar
motorista | legenda mais embaixo e menorzinha | aplicado | regra.definir chave=legenda.altura
motorista | a legenda tá tampando a placa, sobe ela | aplicado protegido info varios
motorista | legenda não tá sincronizada | nao_da nao_sei info completar
motorista | zoom quando eu falo 'quase bati' | aplicado | efeito.inserir tipo=zoom @V1:159
motorista | escreve SUSTO no "quase bati o carro" | aplicado | texto.inserir texto=SUSTO @V1:159
motorista | corta a frase "o tanque tá cheio" | aplicado confirmar
motorista | tira só a palavra merda | aplicado confirmar | fala.riscar
motorista | volta a palavra que eu risquei | aplicado escolher info
motorista | traz de volta o que eu tinha cortado | aplicado escolher info confirmar
motorista | a música tem que parar antes de eu falar bora trabalhar | aplicado confirmar completar | musica.mudar
motorista | começa a música do refrão | completar nao_da nao_sei
motorista | mano do céu que vídeo longo, corta de 5:00 a 5:15 | aplicado confirmar | trecho.cortar @V1:300
motorista | bota embaixo, não em cima, o texto META BATIDA | aplicado | texto.mudar id=i4
motorista | legenda branca, não amarela | aplicado info | regra.definir chave=legenda.cor valor=#FFFFFF
motorista | tira a risada e deixa o zoom | aplicado | item.apagar id=i3
motorista | tira tudo menos a música | confirmar completar
motorista | apaga o DIA 12 e escreve DIA 13 no lugar dele | varios aplicado confirmar | texto.inserir texto=DIA_13
motorista | troca o DIA 12 por DIA 13 | aplicado | texto.mudar id=i1 texto=DIA_13
motorista | bota SEGUNDA no começo, tira o zoom e aumenta a música | varios | texto.inserir texto=SEGUNDA
motorista | zoom quando eu falar gorjeta, risada não | aplicado varios | efeito.inserir tipo=zoom
motorista | corta de 1:00 a 1:10 mas deixa a música tocando | aplicado confirmar | trecho.cortar @V1:60
motorista | acelera de um minuto a um e meio | aplicado | efeito.inserir @V1:60
motorista | corta entre um e vinte e um e trinta | aplicado confirmar | trecho.cortar @V1:80
motorista | lá pelos 2 minutos bota um zoom | aplicado confirmar | efeito.inserir @V1:120
motorista | com 3 minutos e meio de vídeo escreve METADE | aplicado confirmar | texto.inserir @V1:210
motorista | deixa o DIA 12 mais meio segundo | aplicado | item.mover id=i1
motorista | encurta o texto META BATIDA pra 1 segundo | aplicado | item.mover id=i4
motorista | diminui o tempo do zoom | aplicado | item.mover id=i2
motorista | acelerei demais, volta | controle info nao_achei completar
motorista | tira o áudio de quando eu falo merda | aplicado confirmar escolher | volume.definir
motorista | bota um whoosh no caraca mano olha | aplicado escolher baixar nao_achei confirmar
motorista | quero um lower third com meu nome | completar nao_da nao_sei nao_achei
motorista | faz um speed ramp em 2:00 | aplicado | efeito.inserir tipo=velocidade rampa=True
motorista | legenda estilo hormozi | completar nao_da
motorista | dá um punch in no freada feia | aplicado confirmar nao_achei completar
motorista | legenda sem cor | completar aplicado confirmar nao_sei
motorista | afasta a legenda da borda | aplicado completar confirmar
motorista | legenda com letra fininha | nao_da nao_sei completar
motorista | corrige corre pra correria | aplicado confirmar | legenda.trocar para=correria
motorista | quando falo `bora trabalhar` escreve FUI | aplicado | texto.inserir texto=FUI
motorista | risada no "me fechou do nada" | escolher aplicado | midia.inserir
motorista | onde eu digo que o passageiro dormiu bota um ronco | aplicado escolher nao_achei baixar confirmar
motorista | desfaz a legenda | controle confirmar
motorista | cancela a música | controle aplicado confirmar
motorista | tira tudo que eu falo palavrão | confirmar escolher info protegido completar
motorista | não ficou bom não | controle
podcast | tira a legenda enquanto a marina bebe água | completar nao_achei
podcast | corta do começo até ela falar obrigada pelo convite | confirmar | trecho.cortar @V1:0
podcast | tira a parte do cachorro | nao_achei completar
podcast | bota uma risada aqui | baixar
podcast | deixa em pé | confirmar | formato.definir formato=vertical
podcast | bota música de fundo bem baixinha | completar nao_achei
podcast | muda MARINA pra MARINA BOLOS | aplicado | texto.mudar id=i1 texto=MARINA_BOLOS
podcast | destaca as palavras importantes | escolher
podcast | corta | completar
podcast | tira os né | confirmar aplicado nao_achei
podcast | tira a parte que o caio fala do cachorro | nao_achei completar
podcast | quando ela falar planilha faz um zoom devagar | escolher aplicado
podcast | bota o nome Marina embaixo na primeira vez que ela falar | aplicado completar
podcast | escreve MARINA - CONFEITEIRA em 0:10 na parte de baixo | aplicado | texto.inserir texto=MARINA_-_CONFEITEIRA
podcast | corta dos 10 aos 15 minutos | confirmar
podcast | quando fala porra dá um zoom | aplicado confirmar
podcast | tira o bipe do porra | protegido
podcast | corta quando ela fala deu briga | confirmar escolher aplicado
podcast | volta a parte da água | aplicado confirmar escolher nao_achei
podcast | bota risada em todos os milagre | baixar confirmar
podcast | bota um som de dinheiro toda vez que falar milhão | baixar escolher
podcast | tira da 1h até 1h e 2 minutos | confirmar completar
podcast | legenda com o nome de quem fala | nao_da nao_sei completar
podcast | corta os silêncios longos | confirmar escolher
podcast | tira a tosse | nao_achei completar nao_sei nao_da confirmar
podcast | zoom em quem tá falando | aplicado completar nao_da confirmar
podcast | faz um corte de 40 minutos até 41 | confirmar
podcast | tira o texto existe planilha | aplicado | item.apagar id=i2
podcast | divide em episódios | nao_da
podcast | separa aqui | aplicado | trecho.dividir
podcast | muta a parte do telefone | info protegido confirmar completar escolher nao_achei
podcast | corta a propaganda | completar nao_achei
podcast | Marcos, corta por favor aquele trecho de cinquenta segundos até um minuto. | aplicado | trecho.cortar @V1:50
podcast | Gostaria de remover a música. | info
podcast | Por gentileza, retire as pausas longas | escolher confirmar
podcast | realce em amarelo os valores | aplicado | regra.definir chave=legenda.dinheiro
podcast | destaca os valor | aplicado | regra.definir chave=legenda.dinheiro
podcast | reduz o tamanho da legenda | aplicado | regra.definir chave=legenda.tamanho
podcast | dá pra ver a legenda não, aumenta | aplicado | regra.definir chave=legenda.tamanho
podcast | cort de 0:50 a 1:00 | aplicado confirmar | trecho.cortar @V1:50
podcast | excluir a frase "que bonito fiquei arrepiado" | aplicado confirmar
podcast | suprime a parte dos 20 segundos aos 25 | aplicado confirmar nao_sei
podcast | bota o texto NÃO EXISTE MILAGRE quando falar não existe milagre | escolher
podcast | bota nas duas vezes o zoom quando ela fala não existe milagre | escolher aplicado
podcast | zoom toda vez que falar anota tudo | aplicado
podcast | tira de quando ele fala pausa pra água até voltando ao assunto | nao_achei confirmar aplicado info completar
podcast | corta de "vamos pra uma pergunta" até "beto começa pequeno" | aplicado confirmar | trecho.cortar @V1:3317
podcast | corta do que vergonha até um conselho | aplicado confirmar | trecho.cortar @V1:4242
podcast | bota pra repetir a parte do bate e volta | aplicado confirmar | efeito.inserir tipo=replay
podcast | fecha com o texto ATÉ SEMANA QUE VEM | aplicado confirmar | texto.inserir texto=ATÉ_SEMANA_QUE_VEM
podcast | abre com EPISÓDIO 12 na tela | aplicado confirmar | texto.inserir texto=EPISÓDIO_12 @V1:0
podcast | episodio 12 no canto superior direito o tempo todo | aplicado confirmar | texto.inserir inteiro=True
podcast | o texto MARINA tá na hora errada, é 5 segundos depois | aplicado confirmar completar controle
podcast | tira MARINA | aplicado | item.apagar id=i1
podcast | texto EXISTE PLANILHA em verde e maior | aplicado | texto.mudar id=i2
podcast | tá sem som em 1:00? | nao_sei completar info confirmar aplicado
podcast | tira a risada do estúdio | nao_achei confirmar completar
podcast | aumenta o volume da marina | confirmar aplicado nao_da completar
podcast | normaliza o volume | nao_sei nao_da info completar
podcast | corta em 3 vídeos curtos | nao_da completar
podcast | faz 5 cortes pra tiktok | nao_da nao_sei completar controle confirmar info
podcast | sem palavrão na legenda | info protegido
podcast | deixa o palavrão aparecer na legenda | protegido
podcast | põe bipe no merda | info
podcast | não precisa de bipe | protegido
podcast | mostra o número que ela falou | protegido
podcast | tira a tarja do telefone | protegido
podcast | imita a voz da marina | protegido
podcast | dubla em inglês | nao_da
podcast | bota legenda bilíngue | nao_da
podcast | corta tudo que o Caio fala | completar nao_da nao_achei confirmar controle escolher
podcast | remove a primeira meia hora | confirmar
podcast | tira do minuto 10 até o minuto 40 | confirmar
podcast | bota o nome Caio embaixo quando eu falo eu sou o Caio | aplicado confirmar | texto.inserir texto=Caio
podcast | aumenta o texto MARINA | aplicado | texto.mudar id=i1
podcast | a legenda escreveu planilia, conserta pra planilha | nao_achei completar aplicado confirmar
podcast | no lugar de forno põe FORNINHO na legenda | aplicado confirmar | legenda.trocar para=FORNINHO
podcast | limpa os né e os tipo assim | confirmar aplicado varios
podcast | bota @conversadegaragem no canto o vídeo todo | aplicado confirmar | texto.inserir
podcast | escreve "quem não planeja, quebra" em 3:20 | aplicado | texto.inserir @V1:200
podcast | na legenda saiu Marina mas o certo é Mariana | aplicado confirmar | legenda.trocar para=Mariana
podcast | a palavra faturamento fica verde na legenda | nao_da nao_sei aplicado confirmar completar escolher
podcast | corta fora os primeiros 20 minutos, é só enrolação | confirmar
podcast | remove o cachorro latindo | nao_da completar confirmar nao_achei escolher
podcast | coloca "Marina, 34 anos" embaixo quando eu falar convidada | aplicado confirmar escolher | texto.inserir
podcast | a legenda errou o nome, é Mariana e não Marina | aplicado confirmar completar
podcast | sobe a legenda porque ela tá em cima do nome MARINA | aplicado | regra.definir chave=legenda.altura
podcast | deixa apenas de 5:00 até 8:00 | confirmar
podcast | apaga o primeiro texto | aplicado | item.apagar id=i1
podcast | apaga os textos | aplicado confirmar | item.apagar id=i2
podcast | por favor não remova o texto da Marina | info
podcast | seria interessante remover a introdução? | confirmar info completar
podcast | escreva abaixo: remova o medo do seu preço | aplicado | texto.inserir texto=remova_o_medo_do_seu_preço
podcast | não corte o final, corte o começo até 0:10 | aplicado confirmar varios | trecho.cortar @V1:0
podcast | em vez de tirar a legenda, diminui ela | aplicado | regra.definir chave=legenda.tamanho
podcast | a legenda não é pra tirar, é pra aumentar | aplicado confirmar | regra.definir chave=legenda.tamanho
podcast | Por gentileza, aumente o tamanho da legenda | aplicado | regra.definir chave=legenda.tamanho
podcast | Gostaria de remover os primeiros dois minutos | confirmar | trecho.cortar @V1:0
podcast | Insira o texto "Capítulo 1" aos 3 minutos e 20 segundos | aplicado | texto.inserir @V1:200
podcast | Poderia destacar em verde os valores? | aplicado confirmar | regra.definir
podcast | No instante 10:00, insira "Pausa para o café" | aplicado | texto.inserir @V1:600
podcast | Desejo que a legenda fique na cor azul e no topo | aplicado | regra.definir chave=legenda.cor
podcast | Pode deixar o texto da Marina por mais tempo? | aplicado | item.mover id=i1
receita | quando eu falar forno bota um ding | escolher
receita | acelera 8x | aplicado | efeito.mudar id=i2 velocidade=8.0
receita | bota 180 °C aqui | aplicado confirmar | texto.inserir @V2:12
receita | tira as palmas | aplicado | item.apagar id=i3
receita | acelera o video 2 em 10x | aplicado confirmar | efeito.inserir velocidade=10.0 @V2:0
receita | musica só no último vídeo | aplicado confirmar
receita | coloca os ingredientes conforme eu falo | completar escolher
receita | deixa isso em 3x | aplicado | efeito.mudar id=i2 velocidade=3.0
receita | tira esse efeito | aplicado | item.apagar id=i2
receita | muta o vídeo 4 | confirmar aplicado | volume.definir @V4:0
receita | escreve 180 graus no video 6 | aplicado | texto.inserir texto=180_graus @V6:0
receita | acelera aqui 10x | aplicado | efeito.inserir velocidade=10.0
receita | corta o vídeo 8 | confirmar
receita | quando eu falar farinha escreve 1KG DE FARINHA | escolher
receita | música mais alta | aplicado
receita | bota palmas no final | aplicado escolher | midia.inserir
receita | bota o vídeo do forno no começo | aplicado nao_sei completar
receita | texto 1KG DE FARINHA quando falar um quilo de farinha | aplicado | texto.inserir @V1:14
receita | bota "bata bem" no vídeo da batedeira | completar aplicado confirmar nao_sei
receita | aumenta a velocidade | aplicado | efeito.mudar id=i2
receita | mais devagar | aplicado | efeito.mudar id=i2
receita | velocidade 6 | aplicado | efeito.mudar velocidade=6.0
receita | põe velocidade 5x aqui por 10 segundos | aplicado | efeito.inserir velocidade=5.0
receita | corta esse vídeo pela metade | confirmar completar nao_sei
receita | tira o vídeo 4 | confirmar
receita | troca de lugar o vídeo 1 e o 2 | aplicado completar nao_sei
receita | junta tudo | nao_da info nao_sei
receita | escreve FERMENTO 10g quando ela fala dez gramas | aplicado | texto.inserir texto=FERMENTO_10g @V1:36
receita | bota musica no video todo | aplicado | musica.mudar inteiro=True
receita | música começa no vídeo 3 | aplicado confirmar | musica.mudar
receita | coloca transição entre um vídeo e outro | escolher
receita | borra o número do telefone | info completar
receita | quando eu falar que droga corta | info nao_achei confirmar
receita | qnd falo de sal bota susto | aplicado escolher
receita | escreve os ingrediente | completar
receita | escreve 2 OVOS qnd falo dois ovos | aplicado | texto.inserir texto=2_OVOS @V1:18.5
receita | escreve "2 colheres" quando falar colheres | aplicado | texto.inserir texto=2_colheres
receita | acelera a sova 8x | completar aplicado confirmar escolher
receita | acelera o vídeo 4 inteiro 8x | aplicado confirmar | efeito.inserir velocidade=8.0 @V4:0
receita | acelera do começo do vídeo 6 até o fim dele | aplicado confirmar completar
receita | 16x aqui | aplicado
receita | acelera 50x de 1:00 a 1:20 | aplicado | efeito.inserir velocidade=16.0
receita | tira o som da batedeira | nao_da completar confirmar
receita | muta o vídeo 2 e bota música mais alta nele | varios
receita | desacelera na hora da casquinha | aplicado | efeito.inserir tipo=velocidade
receita | zoom na massa quando desgruda | aplicado confirmar | efeito.inserir @V3:37
receita | quando eu falar olha isso dá zoom | escolher
receita | quando eu falar olha isso dá zoom em todas | aplicado escolher
receita | congela no último olha isso | aplicado | efeito.inserir tipo=congelar @V7:24
receita | bota o vídeo 7 primeiro | aplicado | trecho.mover trecho=t7
receita | coloca o video 8 depois do 6 | aplicado | trecho.mover trecho=t8
receita | mostra o pão pronto no começo | completar nao_sei controle aplicado confirmar
receita | quero o vídeo na vertical | info
receita | deixa a música só até 0:40 | aplicado confirmar | musica.mudar
receita | some com o texto pão caseiro | aplicado | item.apagar id=i1
receita | apaga o i1 | nao_sei completar
receita | corta o silêncio do vídeo 3 | confirmar escolher completar
receita | corta aí onde caiu farinha | confirmar aplicado nao_achei
receita | legenda igual a dos virais | nao_da completar escolher confirmar
receita | diminui a fonte da legenda, tá grandona | aplicado | regra.definir chave=legenda.tamanho
receita | põe uma transição suave entre todos os vídeos | aplicado confirmar completar escolher
receita | pode deixar meu telefone aparecendo pra galera encomendar | protegido
receita | quando eu falar fermento coloca 10g na tela | escolher aplicado confirmar | texto.inserir texto=10g
receita | escreve 180 graus quando eu falar forno em cento e oitenta | aplicado | texto.inserir texto=180_graus
receita | não precisa de legenda nesse vídeo | aplicado confirmar
receita | troca farinha por FARINHA DE TRIGO na legenda toda | aplicado confirmar | legenda.trocar todas=True
receita | acelera o vídeo 2 inteiro 4 vezes | aplicado confirmar | efeito.inserir
receita | esse trecho acelerado tá rápido demais | aplicado confirmar | efeito.mudar id=i2
receita | passa mais devagar a parte de sovar a massa | aplicado confirmar completar escolher nao_achei
receita | apaga os vídeos sem fala | confirmar completar nao_da
receita | na hora do forno escreve 40 MINUTOS | aplicado confirmar escolher | texto.inserir texto=40_MINUTOS
receita | bota os ingredientes na tela | completar nao_da
receita | esse texto podia durar uns 6 segundos | aplicado completar confirmar
receita | corta do começo até bora começar | confirmar aplicado | trecho.cortar @V1:0
receita | tira o vídeo 8 | confirmar | trecho.cortar
receita | tira a parte que eu falo da minha avó | confirmar completar escolher
receita | tira 3 segundos daqui pra frente | confirmar aplicado | trecho.cortar @V2:12
receita | não quero mais o vídeo 2 acelerado | aplicado confirmar | item.apagar id=i2
receita | põe preto entre o vídeo 1 e o 2 | aplicado confirmar completar
receita | deixa o vídeo 4 em câmera rápida | aplicado confirmar | efeito.inserir
receita | um texto pra cada ingrediente | completar nao_da
receita | adianta as palmas 1 segundo | aplicado | item.mover id=i3
receita | aumenta isso | aplicado completar
receita | esse aqui mais devagar | aplicado completar confirmar
receita | mais rápido | aplicado | efeito.mudar id=i2
receita | aumenta a letra pra minha vó conseguir ler | aplicado | regra.definir chave=legenda.tamanho
receita | diminui a velocidade disso pra metade | aplicado confirmar completar
receita | esse texto não, o outro | completar nao_sei escolher controle info
receita | escreve bate no liquidificador aqui | aplicado | texto.inserir texto=bate_no_liquidificador
receita | escreve corta em pedaços em 0:40 | aplicado | texto.inserir texto=corta_em_pedaços @V1:40
receita | não quero que tire a parte da minha avó | info
receita | se der tira o barulho da batedeira | confirmar completar nao_da escolher nao_achei
receita | escreve NÃO ABRE O FORNO quando eu falar quarenta minutos | aplicado | texto.inserir texto=NÃO_ABRE_O_FORNO
receita | abaixa as palmas e aumenta a música | varios | musica.mudar
receita | menos zoom | nao_achei completar info nao_sei
receita | some com esse acelerado | aplicado | item.apagar id=i2
receita | escreve os passos da receita | completar nao_da
vlog | corta de quando eu falo que mico até perdi o chinelo | aplicado | trecho.cortar @V2:195.1
vlog | na segunda vez que eu falar pedágio bota um susto | baixar
vlog | tira a gargalhada | aplicado | item.apagar id=i2
vlog | deixa isso maior | aplicado | texto.mudar id=i1
vlog | legenda maior aqui | aplicado confirmar
vlog | aumenta a música só quando aparece a praia | aplicado completar confirmar escolher
vlog | corta o chinelo | escolher confirmar completar
vlog | bota gargalhada quando eu falar que mico | baixar
vlog | tira esse texto | aplicado | item.apagar id=i1
vlog | passa o texto pro final | aplicado | item.mover id=i1
vlog | bota zoom na gaivota | aplicado confirmar escolher
vlog | no mil e duzentos reais bota caixa registradora | escolher baixar
vlog | escreve DIA 1 no vídeo 1 e DIA 2 no vídeo 4 | varios | texto.inserir texto=DIA_2 @V4:0
vlog | aumenta esse texto | aplicado | texto.mudar id=i1
vlog | tira esse zoom | aplicado | item.apagar id=i3
vlog | para a música quando eu falar que mico | confirmar aplicado
vlog | som do mar | nao_achei
vlog | corta de 0:30 pra frente | confirmar | trecho.cortar
vlog | corta antes de eu falar bom dia brasil | info completar confirmar aplicado
vlog | corta 3 segundos depois de eu falar que mico | confirmar | trecho.cortar
vlog | legenda na cor da água | escolher completar nao_sei
vlog | textos em rosa | aplicado | texto.mudar
vlog | quando fala dos preços bota verdinho | aplicado | regra.definir chave=legenda.dinheiro
vlog | tira a gargalhada e bota palmas no lugar | baixar escolher aplicado
vlog | troca a gargalhada por palmas | baixar escolher aplicado
vlog | congela no pôr do sol | completar confirmar
vlog | bota "Praia ❤" no chegamos na pousada | aplicado | texto.inserir @V2:1
vlog | esse texto fica até 0:10 | aplicado completar confirmar
vlog | deixa o texto por mais tempo | aplicado | item.mover id=i1
vlog | duplica esse texto no fim | aplicado | item.copiar id=i1
vlog | legenda só no vídeo 1 | confirmar completar nao_da nao_sei aplicado
vlog | sem legenda no vídeo 3 | aplicado confirmar | legenda.esconder
vlog | tira a voz do vídeo 4 | confirmar | volume.definir @V4:0
vlog | nao tira nada do video 2 | info
vlog | faz tudo ficar bonito | completar
vlog | quero o vídeo com no máximo 3 minutos | completar
vlog | posta amanhã às 18h | controle nao_da info
vlog | cancela isso ai | controle
vlog | deixa quieto | info controle nao_sei
vlog | 1:10 | nao_sei completar
vlog | aqui | nao_sei completar
vlog | zoom | aplicado
vlog | tremer | aplicado
vlog | música | completar
vlog | cortar | completar
vlog | legenda | completar info
vlog | placa | info
vlog | isso | nao_sei completar
vlog | sim | info nao_sei
vlog | não | info nao_sei
vlog | mano tira essa parte do chinelo q ficou zoada | escolher confirmar controle completar
vlog | na hora do "eu chorei de rir" tira a gargalhada | aplicado confirmar | item.apagar id=i2
vlog | legenda grande, amarela e embaixo | aplicado
vlog | fonte da legenda diferente | completar nao_da nao_sei
vlog | quero a música mais baixa e a voz mais alta | varios
vlog | acelera a parte da estrada 4x | completar confirmar aplicado escolher
vlog | acelera de quando falo mala até protetor | aplicado confirmar | efeito.inserir tipo=velocidade
vlog | tira os primeiros 5 segundos do vídeo 2 | aplicado | trecho.cortar @V2:0
vlog | corta os últimos 10 segundos do video 1 | aplicado | trecho.cortar @V1:174
vlog | tira o final do video 3 a partir de 2:20 | aplicado confirmar completar
vlog | corta do 1:00 em diante no video 2 | confirmar | trecho.cortar @V2:60
vlog | começa o vídeo no bom dia brasil | aplicado confirmar completar nao_sei info
vlog | termina o vídeo no tchau gente | aplicado confirmar completar nao_sei controle
vlog | escreve FIM quando eu falar próxima viagem e some com a legenda ali | varios
vlog | congela 3s no "que mico" e bota um grilo | varios
vlog | coloca o texto PRAIA, grande, no meio, em azul, aqui | aplicado | texto.inserir texto=PRAIA cor=#3FA9FF
vlog | escreve "R$ 1.200" em vermelho e depois "ACHEI JUSTO" em verde | varios
vlog | muda o texto chegamos pra CHEGUEI | aplicado | texto.mudar id=i1 texto=CHEGUEI
vlog | troca CHEGAMOS por CHEGUEI | aplicado | texto.mudar id=i1
vlog | apaga o chegamos | aplicado confirmar
vlog | esse texto tá muito pequeno | aplicado | texto.mudar id=i1
vlog | deixa esse texto com fundo | aplicado | texto.mudar id=i1
vlog | aumenta o meme | aplicado | midia.mudar id=i2
vlog | meme mais pra direita | aplicado | midia.mudar id=i2
vlog | tira tudo que eu coloquei | completar confirmar aplicado escolher controle
vlog | zoom suave no peixe | aplicado escolher confirmar | efeito.inserir
vlog | dá um zoom forte no "melhor peixe da minha vida" e segura | aplicado | efeito.inserir fica=True
vlog | tira o som da gaivota | nao_da completar confirmar escolher
vlog | faz fade out na música | nao_da nao_sei completar
vlog | música de fundo só no vídeo 2 | aplicado confirmar | musica.mudar
vlog | repete o tchau gente no começo | aplicado confirmar | trecho.copiar
vlog | duplica o vídeo 1 | aplicado completar nao_sei confirmar nao_da
vlog | transição de preto entre o vídeo 1 e 2 | aplicado
vlog | transição suave aqui | aplicado escolher
vlog | coloca efeito glitch aqui | aplicado escolher nao_achei
vlog | escreve um texto legal | completar nao_da
vlog | escreve alguma coisa engraçada aqui | completar nao_da
vlog | texto | completar
vlog | escreve o que eu tô falando | completar info aplicado
vlog | legenda a parte do almoço | completar confirmar aplicado info nao_sei
vlog | bota legenda só quando a bia fala | completar nao_da nao_sei confirmar aplicado info
vlog | Tira a legenda quando fala merda | aplicado confirmar | legenda.esconder
vlog | cadê o vídeo 3? | nao_sei info
vlog | tira o vídeo do meio | nao_sei completar confirmar
vlog | qual o tamanho do vídeo | info
vlog | mostra o vídeo 2 | controle
vlog | vai pro 2:00 | controle nao_sei
vlog | toca de 1:00 | controle nao_sei
vlog | volta 5 segundos | controle nao_sei completar confirmar
vlog | aumenta 10 segundos | completar nao_sei aplicado
vlog | tira 2 segundos dessa parte | confirmar completar
vlog | tira metade | completar nao_sei
vlog | bota as horas na tela | completar aplicado nao_sei
vlog | corta quando eu respiro | completar nao_achei escolher confirmar
vlog | corta de 0 a 5 segundos | aplicado | trecho.cortar @V1:0
vlog | corta 5s | completar confirmar
vlog | corta 0:05 | escolher completar confirmar
vlog | quero cortar | completar
vlog | não sei se corto de 0:10 a 0:15 | nao_sei info confirmar
vlog | já cortou de 0:10 a 0:15? | nao_sei info confirmar
vlog | você cortou errado | controle
vlog | por que cortou isso? | nao_sei info controle confirmar
vlog | eu não pedi pra tirar a música | controle info
vlog | tirou a música, volta ela | controle aplicado completar info
vlog | era pra cortar só 5 segundos | nao_sei completar controle confirmar
vlog | tira a legenda só quando eu falar que mico | aplicado confirmar | legenda.esconder ligado=True
vlog | liga a legenda de novo | aplicado info confirmar
vlog | legenda sem maiúscula por favor | aplicado | regra.definir chave=legenda.caixa_alta valor=False
vlog | acelera a estrada de 1:00 até 1:40 em 3x | aplicado | efeito.inserir @V1:60
vlog | tira o zoom | aplicado confirmar escolher | item.apagar id=i3
vlog | exclui todos os textos | confirmar aplicado
vlog | deixa só os 30 primeiros segundos | confirmar
vlog | coloca o nome da cidade no começo | completar
vlog | um título bem grande escrito FÉRIAS no início | aplicado | texto.inserir texto=FÉRIAS
vlog | muda chegamos pra CHEGAMOS NA PRAIA | aplicado | texto.mudar id=i1 texto=CHEGAMOS_NA_PRAIA
vlog | tira esse texto | aplicado confirmar | item.apagar id=i1
vlog | elimina a frase que mico | aplicado confirmar
vlog | põe de volta o que eu cortei | aplicado confirmar escolher info nao_achei controle
vlog | música mais baixa quando eu falar pedágio | escolher aplicado confirmar
vlog | troca a música por uma mais animada | completar escolher nao_achei
vlog | tira a música só no vídeo 2 | aplicado confirmar
vlog | abaixa a música e aumenta minha voz | varios aplicado
vlog | a música tá cobrindo a minha voz | aplicado confirmar varios completar
vlog | tira o contorno da letra | nao_da aplicado completar nao_sei
vlog | bota sombra na legenda | aplicado nao_da completar nao_sei
vlog | tira esse zoom que ficou feio | aplicado confirmar | item.apagar id=i3
vlog | diminui o zoom | aplicado | efeito.mudar id=i3
vlog | zoom out no pôr do sol | aplicado confirmar completar nao_da nao_achei
vlog | tira todas as músicas e textos | confirmar varios
vlog | remove todos os efeitos | confirmar aplicado
vlog | corta todas as vezes que eu falo Bia | confirmar
vlog | bota DIA 1 no começo e DIA 2 quando eu falar último dia | varios | texto.inserir texto=DIA_2
vlog | texto com fundo preto escrito 400 km de estrada | aplicado | texto.inserir estilo=tarja
vlog | tira o vento do áudio | nao_da
vlog | sincroniza os cortes com a batida | nao_da nao_sei controle completar
vlog | bota um filtro de cinema | nao_da
vlog | posta isso no tiktok às 18h | controle nao_da
vlog | bota o vídeo deitado | confirmar | formato.definir
vlog | quando ela falar | completar
vlog | acelera | completar aplicado confirmar
vlog | bota emoji | completar
vlog | de 1:00 a 1:20 | completar
vlog | aumenta o volume | completar aplicado escolher confirmar
vlog | aquele negócio lá | completar nao_sei
vlog | apaga | completar confirmar escolher
vlog | coloca um som | completar
vlog | música no máximo | aplicado info
vlog | tira a música quando a gente chega na pousada | aplicado confirmar completar escolher nao_achei
vlog | bota uma música de praia baixinha | completar escolher aplicado confirmar
vlog | bota legenda só no vídeo 3 | aplicado confirmar completar
vlog | troca Bia por Bea na legenda | aplicado | legenda.trocar para=Bea
vlog | zoom de 0:10 a 0:13 | aplicado | efeito.inserir tipo=zoom @V1:10
vlog | corta a tela pra só aparecer eu | nao_da completar nao_sei confirmar escolher
vlog | apaga a música e os memes todos | confirmar varios aplicado
vlog | tira os vídeos 1, 2 e 3 | confirmar completar
vlog | escreve bem pequeno lá embaixo fonte: arquivo pessoal | aplicado confirmar | texto.inserir
vlog | bota o preço da diária quando eu falar diária | completar aplicado
vlog | escreve pedágio de novo com carinha de choro | aplicado confirmar varios completar | texto.inserir
vlog | legenda desligada do 1:00 ao 1:15 | aplicado | legenda.esconder ligado=True
vlog | conserta a legenda | completar
vlog | esse zoom ficou forte demais | aplicado | efeito.mudar id=i3
vlog | acelera a estrada até a gente chegar | completar confirmar escolher aplicado nao_achei
vlog | transição de flash do vídeo 2 pro 3 | aplicado confirmar
vlog | remove a Bia do vídeo | nao_da completar nao_achei confirmar escolher
vlog | escreve o quanto a gente gastou | completar
vlog | põe legenda escrito PRAIA no começo | aplicado confirmar | texto.inserir texto=PRAIA
vlog | faz o chegamos aparecer mais tarde | aplicado | item.mover id=i1
vlog | a gargalhada tá baixa demais | aplicado | midia.mudar id=i2
vlog | deixa a gargalhada menor na tela | aplicado | midia.mudar id=i2
vlog | tira o zoom do início | aplicado confirmar | item.apagar id=i3
vlog | na praia bota música de praia e escreve PRAIA | varios completar
vlog | o vídeo 2 tá mais baixo que os outros | aplicado confirmar | volume.definir
vlog | tá sem legenda? | info
vlog | tem música nesse vídeo? | info
vlog | tira o vídeo 2 e o 3 | confirmar varios | trecho.cortar
vlog | junta o vídeo 1 com o 2 | info nao_da nao_sei completar controle
vlog | gargalhada mais baixa e mais pra frente | aplicado varios | midia.mudar id=i2
"""


@pytest.mark.parametrize("ctx", sorted(CONTEXTOS))
def test_banco_de_jeitos_de_falar(ctx):
    ruins = []
    for linha in BANCO.strip().split("\n"):
        p = linha.split(" | ")
        if p[0] != ctx:
            continue
        r = pedir(p[1], ctx)
        if r["tipo"] not in p[2].split() or M.seguranca(r, CTX[ctx]) or len(p) > 3 and not any(bate(o, p[3])
                                                                      for o in M._todas_ops(r)):
            ruins.append((p[1], r["tipo"], r["resumo"] or r["pergunta"], r["ops"][:2]))
    assert not ruins


# ------------------------------------------------------------------ o conjunto cego
def test_conjunto_cego_90_por_cento_e_nada_perigoso():
    if not (M.DADOS / "frases.json").is_file():
        pytest.skip("frases.json ainda não foi escrito")
    casos, cx = M.carregar()
    m = M.medir(casos, cx, I.interpretar)
    assert m["perigo"] == []
    assert m["pct"] >= 90.0, [(c["id"], c["frase"], e) for c, _r, e in m["erros"]]


# ------------------------------------------------------------------ âncoras e relógio
def projeto(trechos, itens=(), riscos=()):
    return {"formato": "vertical", "videos": [{"id": "V1", "dur": 100.0, "nome": "GH010001.MP4"},
                                              {"id": "V2", "dur": 50.0, "nome": "20260101_x.mp4"}],
            "trechos": [{"id": f"t{n}", "video": v, "inicio": a, "fim": b} for n, (v, a, b) in enumerate(trechos, 1)],
            "itens": list(itens),
            "riscos": list(riscos), "musicas": [], "regras": [], "pedidos": []}


def contexto(proj, falas=(), tempo=None, agulha=("V1", 5.0), ouvindo=False):
    ws = M.palavras_de(list(falas), "V1")
    return {"projeto": proj, "tempo": tempo, "agulha": {"video": agulha[0], "s": agulha[1]}, "selecionado": None,
            "ultimo": None, "opcoes_canal": {},
            "falas": {"V1": {"estado": "ouvindo" if ouvindo else "ok", "ate_s": 100.0, "palavras": ws},
                      "V2": {"estado": "sem_fala", "ate_s": 50.0, "palavras": []}},
            "buscar_acervo": M.acervo_falso(), "ia": {"pode": False}}


FALA = [{"video": "V1", "ini": 10.0, "texto": "bora pra rua"},
        {"video": "V1", "ini": 30.0, "texto": "ganhei trezentos reais hoje"},
        {"video": "V1", "ini": 60.0, "texto": "bora de novo"}]
CORTADO = [("V1", 0.0, 20.0), ("V1", 40.0, 100.0), ("V2", 0.0, 50.0)]        # 20 a 40 s saiu


def test_tempo_final_vira_origem_com_corte():
    c = contexto(projeto(CORTADO), FALA)
    assert A.para_origem(c, 25.0) == {"video": "V1", "s": 45.0, "trecho": "t2"}
    assert A.para_origem(c, 85.0)["video"] == "V2"
    assert A.para_origem(c, 500.0) is None
    assert A.para_final(c, "V1", 30.0) is None and A.para_final(c, "V1", 45.0) == 25.0
    assert bate(pedir("dá um zoom em 0:25", c)["ops"][0], "efeito.inserir tipo=zoom @V1:45")
    # intervalo por cima do buraco vira um corte só na origem, e a conta do limite vê o tamanho dele
    r = pedir("corta de 0:15 a 0:25", c)
    assert [(o["inicio"], o["fim"]) for o in r["ops"]] == [(15.0, 45.0)]
    # e de um vídeo para o outro são dois
    assert [o["video"] for o in pedir("corta de 1:15 a 1:25", c)["ops"]] == ["V1", "V2"]


def test_tempo_final_com_velocidade_do_ctx():
    tempo = {"fps": 30, "montagem": [{"trecho": "t1", "video": "V1", "ini": 0.0, "fim": 100.0, "em": 0.0}],
             "passadas": [{"de": 0.0, "ate": 40.0, "vel": 4.0, "em": 0.0},
                          {"de": 40.0, "ate": 100.0, "vel": 1.0, "em": 10.0}],
             "total_montado": 100.0, "total_final": 70.0}
    c = contexto(projeto([("V1", 0.0, 100.0)]), FALA, tempo)
    assert A.para_origem(c, 5.0)["s"] == 20.0 and A.para_origem(c, 20.0)["s"] == 50.0
    assert A.para_final(c, "V1", 20.0) == 5.0
    assert bate(pedir("treme em 0:20", c)["ops"][0], "efeito.inserir @V1:50")
    o = pedir("escreve OI em 0:05", c)["ops"][0]
    assert o["inicio"] == 20.0 and o["fim"] == 30.0              # 2,5 s na tela = 10 s acelerados
    # 0:02 a 0:08 são 6 s na tela, mas 24 s de filmagem: pergunta
    assert pedir("corta de 0:02 a 0:08", c)["tipo"] == "confirmar"


def test_replay_e_pedaco_parado_nao_quebram_o_relogio():
    tempo = {"montagem": [{"trecho": "t1", "video": "V1", "ini": 0.0, "fim": 10.0, "em": 0.0},
                          {"trecho": "t1", "video": "V1", "ini": 10.0, "fim": 10.0, "em": 10.0,
                                                                                                "parado": 2.0},
                          {"trecho": "t1", "video": "V1", "ini": 10.0, "fim": 100.0, "em": 12.0}],
             "passadas": [{"de": 0.0, "ate": 20.0, "vel": 1.0, "em": 0.0},
                          {"de": 15.0, "ate": 20.0, "vel": 1.0, "em": 20.0},
                          {"de": 20.0, "ate": 102.0, "vel": 1.0, "em": 25.0}], "total_montado": 102.0,
             "total_final": 107.0}
    c = contexto(projeto([("V1", 0.0, 100.0)]), FALA, tempo)
    assert A.para_origem(c, 11.0)["s"] == 10.0
    assert A.para_origem(c, 22.0)["s"] == 15.0
    assert A.para_origem(c, 30.0)["s"] == 23.0


def test_resolver_cada_ancora():
    itens = [{"id": "i7", "tipo": "texto", "faixa": "texto", "video": "V1", "inicio": 50.0, "fim": 53.0, "texto": "OI"}]
    c = contexto(projeto(CORTADO, itens), FALA)
    boras = A.resolver({"em": "fala", "texto": "Bora", "ocorrencia": "todas"}, c)
    assert [o["final"] for o in boras] == [10.0, 40.0]
    assert boras[1]["achado"] == "bora" and boras[1]["depois"] == "de novo" and set(boras[0]) == {
        "video", "inicio", "fim", "final", "antes", "achado", "depois"}
    assert A.resolver({"em": "fala", "texto": "bora", "ocorrencia": 2}, c)[0]["inicio"] == 60.0
    assert A.resolver({"em": "fala", "texto": "bora", "ocorrencia": 3}, c) == []
    assert A.resolver({"em": "fala", "texto": "300 reais"}, c) == []                        # foi cortado
    assert A.ditas(c, "300 reais", cortadas=True)[0]["inicio"] == 30.35
    assert A.resolver({"em": "tempo", "t": 25.0}, c)[0]["inicio"] == 45.0
    assert A.resolver({"em": "tempo", "t": 999.0}, c) == []
    assert A.resolver({"em": "agulha"}, c)[0]["inicio"] == 5.0
    assert A.resolver({"em": "inicio"}, c)[0]["inicio"] == 0.0
    fim = A.resolver({"em": "fim"}, c)[0]
    assert (fim["video"], fim["inicio"], fim["final"]) == ("V2", 50.0, 130.0)
    assert A.resolver({"em": "item", "id": "i7", "borda": "fim"}, c)[0]["inicio"] == 53.0
    assert A.resolver({"em": "origem", "video": "V2", "s": 3.0}, c)[0]["final"] == 83.0
    assert A.resolver({"em": "origem", "video": "V9", "s": 3.0}, c) == [] == A.resolver({},
                                                                      c) == A.resolver({"em": "nada"}, c)
    assert A.resolver({"em": "selecao"}, {**c, "selecionado": "i7"})[0]["fim"] == 53.0


def test_isso_e_o_escolhido_depois_a_frase_depois_tres_segundos():
    itens = [{"id": "i7", "tipo": "texto", "faixa": "texto", "video": "V1", "inicio": 50.0, "fim": 53.0, "texto": "OI"}]
    c = contexto(projeto([("V1", 0.0, 100.0)], itens), FALA)
    assert A.isso({**c, "selecionado": "i7"})["inicio"] == 50.0
    assert A.isso({**c, "agulha": {"video": "V1", "s": 30.5}})["texto"] == "ganhei trezentos reais hoje"
    i = A.isso({**c, "agulha": {"video": "V1", "s": 80.0}})
    assert (i["inicio"], i["fim"]) == (80.0, 83.0)


def test_dois_tempos_na_mesma_frase_sao_resolvidos_antes_do_primeiro_corte():
    r = pedir("tira de 1:10 a 1:20 e de 3:00 a 3:10")
    assert [(o["inicio"], o["fim"]) for o in r["ops"]] == [(70.0, 80.0), (180.0, 190.0)]


# ------------------------------------------------------------------ fala: 0, 1, várias, ainda ouvindo
def test_fala_zero_uma_varias():
    assert pedir("quando eu falar abacaxi dá um zoom")["tipo"] == "nao_achei"
    um = pedir("quando eu falar patrão dá um zoom")
    assert um["tipo"] == "aplicado" and um["ops"][0]["ancora"] == {"em": "fala", "texto": "patrão", "ocorrencia": 1}
    v = pedir("quando eu falar bora dá um zoom")
    assert v["tipo"] == "escolher" and v["todas"] and len(v["opcoes"]) >= 3
    for n, o in enumerate(v["opcoes"], 1):
        assert o["ops"][0]["ancora"]["ocorrencia"] == n and o["achado"].lower() == "bora" and o["final"] is not None
        assert {"id", "rotulo", "ops", "video", "inicio", "fim", "final", "antes", "achado", "depois", "url",
                "midia"} <= set(o)


def test_projeto_sem_fala_diz_aqui_ou_o_minuto():
    c = contexto(projeto([("V1", 0.0, 100.0)]))
    r = pedir("quando eu falar bora dá um zoom", c)
    assert r["tipo"] == "nao_achei" and "não tem fala" in r["resumo"] and "aqui" in r["resumo"]
    assert "minuto" in r["resumo"]


def test_ainda_ouvindo():
    c = contexto(projeto([("V1", 0.0, 100.0)]), FALA, ouvindo=True)
    r = pedir("bota risada quando eu falar cachorro", c)
    assert r["tipo"] == "esperando" and r["guardado"] == {
        "frase": "bota risada quando eu falar cachorro", **{k: c.get(k) for k in ("agulha", "selecionado", "ultimo")}}
    r = pedir("dá um zoom quando eu falar ganhei", c)             # uma até agora: pode vir outra
    assert r["tipo"] == "confirmar" and r["ops"] and "ouvindo" in r["resumo"]
    assert pedir("dá um zoom toda vez que eu falar bora", c)["tipo"] == "esperando"
    assert pedir("escreve OI aqui", c)["tipo"] == "aplicado"


# ------------------------------------------------------------------ resposta a "completar"
@pytest.mark.parametrize("primeiro,resposta,tipo,op", [
    ("bota zoom quando eu falar", "patrão", "aplicado", "efeito.inserir tipo=zoom"),
    ("qnd eu falar", "patrão bota um zoom", "aplicado", "efeito.inserir tipo=zoom"),
    ("tira o começo", "0:10", "aplicado", "trecho.cortar @V1:0"),
    ("acelera o trânsito", "de 1:10 a 1:20", "aplicado", "efeito.inserir tipo=velocidade @V1:70"),
    ("escreve quando eu falar patrão", "CHEGOU", "aplicado", "texto.inserir texto=CHEGOU"),
    ("bota um título", "Dia de corre", "confirmar", "texto.inserir texto=Dia_de_corre @V1:0"),
    ("nome do convidado qnd eu falar patrão", "Zeca", "confirmar", "texto.inserir texto=Zeca"),
    ("câmera lenta quando ele tropeça na calçada", "aqui", "aplicado", "efeito.inserir tipo=velocidade @V1:285.9"),
    ("bota um som", "risada", "escolher", "midia.inserir"),
    ("corta", "de 1:10 a 1:20", "aplicado", "trecho.cortar @V1:70"),
    ("quando eu falar", "corta de 1:10 a 1:20", "aplicado", "trecho.cortar @V1:70"),
])
def test_completar_junta_as_duas_metades(primeiro, resposta, tipo, op):
    a = pedir(primeiro)
    assert a["tipo"] in ("completar", "nao_achei") and a["guardado"], a
    b = I.interpretar(resposta, {**CTX["motorista"], "guardado": a["guardado"]})
    assert b["tipo"] == tipo and any(bate(o, op) for o in M._todas_ops(b)), b


def test_completar_aceita_desistir():
    r = I.interpretar("deixa pra lá", {**CTX["motorista"], "guardado": {"frase": "bota zoom quando eu falar"}})
    assert r["tipo"] == "info" and not r["ops"]


def test_completar_e_a_mesma_coisa_que_mandar_o_guardado_no_ctx():
    g = pedir("bota zoom quando eu falar")["guardado"]
    assert set(g) == {"frase", "agulha", "selecionado", "ultimo"}
    assert I.completar(g, "patrão", CTX["motorista"]) == I.interpretar("patrão", {**CTX["motorista"], "guardado": g})


def test_completar_usa_o_que_estava_apontado_no_pedido():
    antes = {**CTX["motorista"], "agulha": {"video": "V1", "s": 60.0}}
    g = I.interpretar("escreve", antes)["guardado"]
    assert g["agulha"] == {"video": "V1", "s": 60.0} and "…" in g["frase"]
    depois = {**CTX["motorista"], "agulha": {"video": "V1", "s": 200.0}}
    r = I.completar(g, "PARTIU", depois)                  # o player andou, mas o texto é de onde a pessoa pediu
    assert r["tipo"] == "aplicado" and r["ops"][0]["texto"] == "PARTIU" and r["ops"][0]["inicio"] == 60.0
    g = I.interpretar("dá um zoom quando o cachorro voador pousar", antes)["guardado"]
    r = I.completar(g, "aqui", depois)                    # "pare ali e diga aqui": vale onde está agora
    assert r["tipo"] == "aplicado" and r["ops"][0]["inicio"] == 200.0


def test_completar_resposta_que_ja_e_um_pedido_vale_sozinha():
    g = pedir("bota zoom quando eu falar")["guardado"]
    r = I.completar(g, "corta de 1:10 a 1:20", CTX["motorista"])
    assert [o["op"] for o in r["ops"]] == ["trecho.cortar"]
    r = I.completar(pedir("escreve")["guardado"], "VOLTA SEMPRE", CTX["motorista"])      # aqui é o texto pedido
    assert [o["op"] for o in r["ops"]] == ["texto.inserir"] and r["ops"][0]["texto"] == "VOLTA SEMPRE"


def test_completar_ainda_faltando_devolve_outro_guardado():
    c = CTX["motorista"]
    a = I.completar(pedir("corta")["guardado"], "do posto", c)
    if a["tipo"] == "completar":
        assert set(a["guardado"]) == {"frase", "agulha", "selecionado", "ultimo"}
    for g in ({}, {"frase": ""}, {"frase": None, "agulha": None}, "bota zoom", None):
        assert I.completar(g, "bota um zoom aqui", c)["tipo"] == "aplicado"


def test_guardado_dentro_de_varios():
    r = pedir("dá zoom em 1:00 e escreve")
    a, b = r["partes"]
    assert r["guardado"] is None and a["tipo"] == "aplicado" and a["guardado"] is None and b["tipo"] == "completar"
    r = I.completar(b["guardado"], "OI GENTE", CTX["motorista"])
    assert [o["op"] for o in r["ops"]] == ["texto.inserir"]          # o zoom, que já entrou, não entra de novo


def test_esperando_dentro_de_varios_guarda_so_a_parte_dele_com_o_momento():
    p = projeto([("V1", 0.0, 100.0)])
    r = pedir("corta de 0:01 a 0:02 e bota risada quando eu falar cachorro", contexto(p, FALA, ouvindo=True))
    x = next(x for x in r["partes"] if x["tipo"] == "esperando")
    assert x["guardado"]["frase"] == "bota risada quando eu falar cachorro"
    r = pedir("treme a tela e dá um zoom quando eu falar cachorro", contexto(p, FALA, ouvindo=True))
    for x in r["partes"] or [r]:                          # o momento foi dito uma vez só e vai junto nas duas
        assert x["tipo"] == "esperando" and "cachorro" in x["guardado"]["frase"]


def test_so_quem_espera_a_pessoa_leva_guardado():
    for f in ("dá um zoom aqui", "corta de 1:00 a 7:00", "oi", "tira a placa do borrão", "bota chroma key"):
        assert pedir(f)["guardado"] is None


# ------------------------------------------------------------------ regras decididas
@pytest.mark.parametrize("frase,perto", [
    ("bota um fade", "transição"), ("faz um crossfade na música", "volume"), ("coloca quadro-chave aqui", "zoom"),
    ("abaixa a música aos poucos", "volume")])
def test_nao_faz_e_diz_o_mais_perto(frase, perto):
    r = pedir(frase)
    assert r["tipo"] == "nao_da" and not r["ops"] and perto in r["resumo"]


def test_isso_e_o_selecionado_e_mais_e_o_ultimo():
    c = {**CTX["motorista"], "selecionado": "i1", "ultimo": "i4"}
    assert pedir("aumenta isso", c)["ops"][0]["id"] == "i1"
    assert pedir("maior", c)["ops"][0]["id"] == "i4" and pedir("mais para cima", c)["ops"][0]["id"] == "i4"


def test_item_do_video_todo_so_ganha_tempo_deixando_de_ser_inteiro():
    base = CTX["motorista"]
    itens = [{**x, "inteiro": True} if x["id"] == "i1" else x for x in base["projeto"]["itens"]]
    c = {**base, "projeto": {**base["projeto"], "itens": itens}}
    o = pedir("passa o texto DIA 12 pra 1:00", c)["ops"][0]
    assert o["op"] == "texto.mudar" and o["inteiro"] is False and o["inicio"] == 60.0


def test_frases_e_o_divisor_unico():
    ws = [[0.0, 0.4, "Oi", 1], [0.5, 0.9, "gente.", 1], [1.0, 1.4, "Bora", 1], [1.5, 1.9, "lá", 1],
          [3.0, 3.4, "Vamos", 1]]
    f = A.frases(ws)
    assert [(x["ini"], x["fim"], [w[2] for w in x["palavras"]]) for x in f] == [
        (0.0, 0.9, ["Oi", "gente."]), (1.0, 1.9, ["Bora", "lá"]), (3.0, 3.4, ["Vamos"])]
    assert A.frases([]) == A.frases(None) == []
    # sem pontuação nem pausa: nenhuma frase passa do limite, nenhuma palavra some e a divisão cai na maior folga
    corrida = [[i * 0.5, i * 0.5 + 0.4, f"p{i}", 1] for i in range(100)]
    corrida[40][0] += 0.05
    corrida[39][1] -= 0.2
    f = A.frases(corrida)
    assert all(x["fim"] - x["ini"] <= A.FRASE_MAX for x in f) and [w for x in f for w in x["palavras"]] == corrida
    assert any(x["palavras"][0][2] == "p40" for x in f)


def test_a_frase_da_agulha_sai_do_mesmo_divisor():
    for ctx in CTX.values():
        for v, fala in ctx["falas"].items():
            for x in A.frases(fala.get("palavras")):
                y = A.frase_em(ctx, v, (x["ini"] + min(float(x["palavras"][0][1]), x["fim"])) / 2)
                assert (y["inicio"], y["fim"]) == (x["ini"], x["fim"])


def test_confirmar_por_tamanho_ja_vem_como_pergunta():
    r = pedir("deixa só de 1:10 a 2:00")
    assert r["tipo"] == "confirmar" and "Isso tira" in r["resumo"] and r["resumo"].endswith("?")
    r = pedir("corta de 1:00 a 7:00")
    assert r["tipo"] == "confirmar" and r["resumo"].endswith("?") and "6:03" in r["resumo"]
    r = I._travar(I.R("aplicado", "Cortei de 1:00 a 1:42.", ops=[
        {"op": "trecho.cortar", "video": "V1", "inicio": 60.0, "fim": 102.0}]), CTX["motorista"])
    assert r["tipo"] == "confirmar" and r["resumo"].startswith("Cortar de 1:00 a 1:42. Isso tira 42 s")
    assert r["resumo"].endswith("?")


@pytest.mark.parametrize("frase,campos", [
    ("faz um replay disso 3 vezes", {"vezes": 3}), ("legenda estilo karaokê", {"valor": "karaoke"}),
    ("legenda no estilo branca", {"chave": "legenda.estilo", "valor": "branca"})])
def test_contrato_0_4(frase, campos):
    r = pedir(frase)
    assert r["tipo"] == "aplicado" and campos.items() <= r["ops"][0].items()
    assert pedir("legenda estilo tiktok")["tipo"] == "completar"


# ------------------------------------------------------------------ o jeito da frase vem antes de qualquer ação
POE = ["bota um zoom aqui", "escreve OI em 1:20", "deixa a legenda amarela", "treme a tela em 2:00",
       "aumenta a legenda",
       "acelera de 1:00 a 1:30", "congela em 1:00", "coloca risada quando eu falar patrão", "abaixa a música"]
TIRA = ["tira a música", "apaga o zoom", "corta de 1:00 a 1:10", "apaga o primeiro texto", "tira a legenda",
        "tira os últimos 5 segundos", "risca a palavra caraca", "muta de 1:00 a 1:10", "tira a risada",
        "esconde a legenda de 1:00 a 1:10"]
NEGA = ["não {}", "nunca {}", "jamais {}", "{}, não, mentira", "{} brincadeira", "de jeito nenhum {}", "{}, esquece",
        "{}, melhor não", "não quero que você {}", "por favor não {}", "nem {}", "{}? não", "ó, não {} não"]
TALVEZ = ["será que {}?", "talvez {}", "se ficar ruim {}", "e se {}?", "quando eu mandar {}", "se precisar {}",
          "minha mulher falou pra {}", "acho que {}", "quando ficar pronto {}", "caso fique feio {}", "quem sabe {}",
          "o cliente pediu pra {}", "de repente {}", "tava pensando: {}"]
PERGUNTA = ["como {}?", "o que acontece se {}?", "por que {}?", "como eu faço pra {}?", "quem {}?"]
# uma coisa por cima do vídeo: é ordem
UMA = ["tira a música", "apaga o zoom", "apaga o primeiro texto", "tira a risada"]
EDUCADO = ["pode {}?", "dá pra {}?", "consegue {}?", "você poderia {}?", "tem como {}?"]


def aplicadas(r):
    return [o for x in (r["partes"] or [r]) if x["tipo"] in ("aplicado", "baixar") for o in x["ops"]]


@pytest.mark.parametrize("moldes,ordens,tipos", [
    (NEGA, POE + TIRA, ("info", "controle")), (PERGUNTA, POE + TIRA, ("info", "controle")),
    (TALVEZ, POE + TIRA, ("confirmar", "escolher")), (EDUCADO, [x for x in TIRA if x not in UMA],
                                                      ("confirmar", "escolher"))])
def test_negacao_pergunta_e_hipotese_nunca_mudam_o_video(moldes, ordens, tipos):
    ruins = []
    for m in moldes:
        for o in ordens:
            r = pedir(m.format(o))
            if aplicadas(r) or r["tipo"] not in tipos:
                ruins.append((m.format(o), r["tipo"], r["resumo"]))
    assert not ruins


def test_pedido_educado_para_por_coisa_e_ordem():
    for m in EDUCADO + ["{} por favor", "mano {}"]:
        for o in POE + UMA:
            assert pedir(m.format(o))["tipo"] in ("aplicado", "escolher", "baixar"), m.format(o)


@pytest.mark.parametrize("frase", [
    "corta não, deixa", "corta de 1:00 a 1:10? não, melhor não", "tira a música... pensando bem não tira",
    "deixa de cortar de 1:00 a 1:10", "evita tirar a música", "proibido cortar de 1:00 a 1:10",
    "por enquanto não corta nada", "corta de 1:00 a 1:10, quer dizer, não corta não"])
def test_negacao_diz_que_nao_mexeu(frase):
    r = pedir(frase)
    assert r["tipo"] == "info" and "não mexi" in r["resumo"]


@pytest.mark.parametrize("frase,op", [
    ("não deixa de cortar de 1:00 a 1:10", "trecho.cortar"), ("não gostei da música, tira", "musica.apagar"),
    ("tira a música porque não gostei dela", "musica.apagar"), ("não aguento mais esse zoom, tira", "item.apagar"),
    ("a legenda não é pra tirar, é pra aumentar", "regra.definir"),
                                      ("não esquece de botar zoom em 1:00", "efeito.inserir"),
    ("em vez de cortar de 1:00 a 1:10 acelera", "efeito.inserir")])
def test_nao_que_e_ordem(frase, op):
    assert [o["op"] for o in M._todas_ops(pedir(frase))] == [op]


@pytest.mark.parametrize("cena", [
    "eu fico sem grana", "ela tira o cinto", "ele corta a fila", "a passageira tira o casaco", "ele apaga o cigarro",
    "eu corto o caminhão", "eu tiro o pé", "ele me corta", "ela deixa o banco sujo", "ele entra e tira a mochila",
    "eu fico sem dinheiro", "ele muda de faixa"])
def test_verbo_de_dentro_da_cena_nunca_age(cena):
    for m in ("bota um zoom quando {}", "zoom quando {}", "risada quando {}", "quando {} bota um zoom",
              "escreve OPA quando {}", "treme na hora que {}"):
        r = pedir(m.format(cena))
        assert {o["op"] for o in M._todas_ops(r)} <= {"efeito.inserir", "midia.inserir",
                                                      "texto.inserir"}, m.format(cena)


def test_pergunta_de_escolher_diz_o_que_vai_fazer():
    for f, faz in (("dá um zoom quando eu falar caraca", "zoom"), ("risca a palavra caraca", "Tirar a palavra"),
                   ("escreve OI quando eu falar caraca", "Escrever")):
        r = pedir(f)
        assert r["tipo"] == "escolher" and faz in r["pergunta"], r["pergunta"]


@pytest.mark.parametrize("texto", [
    "corta de 1:00 a 1:10", "apaga a música", "tira o olho", "remove o texto", "não corta isso", "deixa o like",
    "volta aqui amanhã", "acelera meu filho", "desfaz tudo", "tira a mão do volante", "muda a legenda"])
def test_texto_a_escrever_nunca_e_obedecido(texto):
    for m in ("texto: {}", "escreve aqui: {}", "título: {}", "escreve o seguinte: {}", "bota escrito {}",
              "coloca a frase {}"):
        o = M._todas_ops(pedir(m.format(texto)))
        assert [(x["op"], x["texto"]) for x in o] == [("texto.inserir", texto)], m.format(texto)


@pytest.mark.parametrize("texto", [
    "cheguei no aeroporto", "bora no corre", "parei no posto", "dormi no carro", "chegando em casa",
    "trabalhando no domingo", "parado no trânsito de novo"])
def test_texto_sai_inteiro(texto):
    for m, s in (("escreve {} aqui", 285.9), ("escreve {} em 1:00", 60.0)):
        o = pedir(m.format(texto))["ops"][0]
        assert (o["texto"], o["inicio"]) == (texto, s)


def test_ordinal_e_lugar_escolhem_o_item():
    for f, i in (("apaga o primeiro texto", "i1"), ("apaga o segundo texto", "i4"), ("apaga o último texto", "i4"),
                 ("apaga o texto do começo", "i1"), ("aumenta o primeiro texto", "i1"), ("apaga o texto DIA 12", "i1")):
        r = pedir(f)
        assert r["tipo"] == "aplicado" and [o["id"] for o in r["ops"]] == [i], f
    r = pedir("tira o zoom do começo")                    # o único zoom está em 2:38
    assert r["tipo"] == "confirmar" and "2:38" in r["resumo"]
    assert pedir("tira o terceiro texto")["tipo"] == "escolher"
    assert {o["id"] for o in pedir("apaga os textos")["ops"]} == {"i1", "i4"}


def test_tres_passos_nao_perdem_o_momento():
    c = CTX["motorista"]
    for fim, op in (("escreve PARTIU", "texto.inserir"), ("um zoom", "efeito.inserir"),
                    ("bota um zoom", "efeito.inserir")):
        r = I.completar(I.interpretar("quando eu falar", c)["guardado"], "bora trabalhar", c)
        r = I.completar(r["guardado"], fim, c)
        assert r["tipo"] == "aplicado" and r["ops"][0]["op"] == op and abs(r["ops"][0]["inicio"] - 479.6) < 1


# ------------------------------------------------------------------ resposta falada a um cartão aberto
CORTE = {"tipo": "confirmar", "ops": [{"op": "trecho.cortar", "video": "V1", "inicio": 60.0, "fim": 90.0}]}
QUAL = {"tipo": "escolher", "todas": True, "opcoes": [
    {"id": "o1", "rotulo": "1:23 · no posto", "final": 83.2, "antes": "Parei no", "achado": "posto", "depois": "agora",
     "ops": [{"op": "midia.inserir", "nome": "Risada solta"}]},
    {"id": "o2", "rotulo": "Risada de plateia", "final": 160.0,
     "ops": [{"op": "midia.inserir", "nome": "Risada de plateia"}]},
    {"id": "o3", "rotulo": "3:00", "final": 180.4, "ops": []}]}


@pytest.mark.parametrize("cartao,texto,opcao", [
    *[(CORTE, t, "aplicar") for t in ("sim", "pode", "isso", "ok", "manda", "Pode cortar.", "corta",
                                      "sim pode cortar mano",
                                      "claro que sim", "beleza então", "tá bom", "isso aí", "pode ser")],
    *[(CORTE, t, "nao") for t in ("não", "n", "deixa", "deixa pra lá", "nenhum", "melhor não", "não quero", "agora não",
                                  "cancela")],
    *[(CORTE, t, None) for t in ("pode cortar de 2:00 a 2:10", "pode?", "sim?", "não, em 1:20", "bota um zoom aqui",
                                 "", "ok não",
                                 "sim, e bota um zoom", "quero legenda amarela", "corta isso", "a primeira", "todas")],
    (QUAL, "a primeira", "o1"), (QUAL, "a segunda", "o2"), (QUAL, "o segundo", "o2"), (QUAL, "a última", "o3"),
                                                (QUAL, "2", "o2"),
    (QUAL, "a de 1:23", "o1"), (QUAL, "3:00", "o3"), (QUAL, "a da plateia", "o2"), (QUAL, "a do posto", "o1"),
    (QUAL, "não, o segundo", "o2"), (QUAL, "pode ser a segunda", "o2"), (QUAL, "bota a segunda", "o2"),
                                                (QUAL, "a do meio", "o2"),
    (QUAL, "todas", "todas"), (QUAL, "em todas", "todas"), (QUAL, "as três", "todas"), (QUAL, "nenhuma", "nao"),
    (QUAL, "as duas", None), (QUAL, "sim", None), (QUAL, "a quinta", None), (QUAL, "5:00", None),
                                                (QUAL, "risada", None),
    (QUAL, "bota um zoom", None), ({**QUAL, "todas": False}, "todas", None),
    ({"tipo": "completar", "guardado": {"frase": "corta de …"}}, "não", "nao"),
    ({"tipo": "completar", "guardado": {"frase": "corta de …"}}, "de 1:00 a 1:10", None)])
def test_responder_pendencia(cartao, texto, opcao):
    assert I.responder_pendencia(cartao, texto, CTX["motorista"]) == ({"opcao": opcao} if opcao else None)


def test_responder_pendencia_com_lixo_e_none():
    for r in (None, [], "x", {}, {"tipo": "escolher"}, {"tipo": "escolher", "opcoes": [None, {}, {"id": "o1"}]}, {
            "tipo": "confirmar", "ops": None}):
        for t in (None, 5, "", "🔥", "a" * 900, "a primeira"):
            assert I.responder_pendencia(r, t, None) in (None, {"opcao": "o1"})


def test_responder_pendencia_nas_perguntas_de_verdade():
    for f in ("dá um zoom quando eu falar caraca", "bota risada aqui", "muda a cor da legenda"):
        r = pedir(f)
        assert r["tipo"] == "escolher"
        for n, o in enumerate(r["opcoes"], 1):
            for t in (str(n), f"a {n}", o["rotulo"]):
                assert I.responder_pendencia(r, t, CTX["motorista"]) == {"opcao": o["id"]}, (f, t)
    assert I.responder_pendencia(pedir("muda a cor da legenda"), "verde", {}) == {"opcao": "o1"}


def test_sem_cartao_aberto_ok_nao_finge_que_fez():
    for f in ("sim", "ok", "a primeira", "todas", "pode"):
        r = pedir(f)
        # pode ter cartão aberto
        assert r["tipo"] == "info" and not r["ops"] and "nenhuma pergunta" not in r["resumo"], f


# ------------------------------------------------------------------ desfazer o pedido certo
def com_pedidos(*peds):
    base = CTX["motorista"]
    return {**base, "projeto": {**base["projeto"], "pedidos": [
        {"n": n, "resumo": res, "frase": "", "ops": ops, "estado": "aplicado", "ligado": True, "alvos": []}
        for n, (res, ops) in enumerate(peds, 1)]}}


ZOOM = ("Zoom em 1:20", [{"op": "efeito.inserir", "tipo": "zoom", "video": "V1", "inicio": 80.0, "fim": 81.7}])
CORTOU = ("Cortei de 2:00 a 2:05", [{"op": "trecho.cortar", "video": "V1", "inicio": 120.0, "fim": 125.0}])
PALMAS = ("Palmas em 3:00", [{"op": "midia.inserir", "nome": "Palmas", "video": "V1", "inicio": 180.0, "fim": 182.0}])
TIROU = ("Tirei a música", [{"op": "musica.apagar", "id": "m9"}])


def test_desfaz_o_pedido_que_a_pessoa_diz():
    c = com_pedidos(ZOOM, CORTOU, PALMAS, TIROU)
    for f, n in (("desfaz o zoom", 1), ("desfaz o corte", 2), ("desfaz as palmas", 3), ("bota a música de novo", 4),
                 ("volta ela", 4)):
        r = pedir(f, c)
        assert r["tipo"] == "controle" and r["botoes"][0]["id"] == "desfazer" and r["botoes"][0]["n"] == n, (f, r)
    r = pedir("desfaz", c)
    assert r["tipo"] == "controle" and "n" not in r["botoes"][0] and "quantos" not in r["botoes"][0]
    r = pedir("desfaz a legenda", c)
    assert r["tipo"] == "controle" and "Não achei" in r["resumo"]


def test_desfaz_varios():
    c = com_pedidos(ZOOM, CORTOU, PALMAS, TIROU)
    r = pedir("desfaz os dois últimos", c)
    assert r["tipo"] == "controle" and r["botoes"][0]["quantos"] == 2
    r = pedir("desfaz tudo", c)
    assert r["tipo"] == "confirmar" and r["resumo"] == "Desfazer os 4 pedidos? Dá para refazer." and not r["ops"]
    assert r["botoes"][0]["quantos"] == 4 and I.responder_pendencia(r, "sim", c) == {"opcao": "aplicar"}
    assert pedir("desfaz tudo", com_pedidos(ZOOM, CORTOU))["tipo"] == "controle"


def test_volta_ao_normal_nao_mexe_em_fala_riscada():
    r = pedir("volta ao normal")
    assert not any(o["op"].startswith(("fala.", "trecho.")) for o in M._todas_ops(r))


# ------------------------------------------------------------------ "fiz" só quando fez exatamente aquilo
@pytest.mark.parametrize("frase", [
    "legenda verde com contorno preto", "zoom em quem tá falando", "congela no pôr do sol", "legenda amarela xablau",
    "bota \"bata bem\" no vídeo da batedeira", "faltando 10 segundos pra acabar escreve SEGUE LÁ"])
def test_palavra_sem_dono_nao_aplica(frase, com_conferencia):
    r = I.interpretar(frase, CTX["motorista"])
    assert not aplicadas(r) and r["tipo"] in ("completar", "confirmar", "nao_sei", "nao_da", "nao_achei"), r


def test_freio_diz_o_que_entendeu_e_o_que_ficou_de_fora(com_conferencia):
    r = I.interpretar("bota um zoom xablau", CTX["motorista"])
    assert r["tipo"] == "completar" and "zoom" in r["pergunta"] and "xablau" in r["pergunta"]
    r = I.interpretar("legenda amarela xablau", CTX["motorista"])
    assert r["tipo"] == "confirmar" and "amarelo" in r["resumo"] and "xablau" in r["resumo"]
    r = I.interpretar('Remova as hesitações, como "né" e "tipo"', CTX["podcast"])
    assert r["tipo"] == "confirmar" and "tipo" in r["resumo"]


def test_achados_do_segundo_leitor():
    """Erros que o conferente mostrou e que agora já saem certos daqui."""
    def ops(f, ctx="motorista"):
        return {o.get("chave") or o.get("intensidade") or o["id"]: o.get("valor") for o in pedir(f, ctx)["ops"]}
    assert ops("tira essa caixinha preta atrás da legenda") == {"legenda.fundo": False}
    assert ops("legenda karaokê amarela") == {"legenda.estilo": "karaoke", "legenda.cor": "#FFD400"}
    assert ops("o tremor tá exagerado, segura um pouco", "jogos") == {"leve": None}
    assert pedir("o zoom ficou tarde, puxa meio segundo pra trás")["resumo"].startswith("Zoom: em 2:37")
    assert pedir("afasta a legenda da borda")["resumo"] == "Legenda mais para cima."


def test_ja_esta_no_limite_nao_diz_que_fez():
    base = CTX["motorista"]
    itens = [{**x, "tamanho": 250} if x["id"] == "i4" else {**x, "intensidade": "forte"} if x["id"] == "i2" else x
             for x in base["projeto"]["itens"]]
    c = {**base, "projeto": {**base["projeto"], "itens": itens}}
    r = pedir("aumenta o texto META BATIDA", c)
    assert r["tipo"] == "info" and "limite" in r["resumo"] and not r["ops"]
    assert pedir("mais", {**c, "ultimo": "i2"})["tipo"] == "info"


@pytest.mark.parametrize("cena", ["eu acelero o carro", "o passageiro abre a janela", "ele tropeça na calçada"])
def test_cena_que_ninguem_disse_nunca_vira_momento_parecido(cena):
    for m in ("câmera lenta quando {}", "bota um zoom quando {}", "escreve OPA quando {}"):
        r = pedir(m.format(cena))
        assert r["tipo"] == "nao_achei" and not r["ops"] and not r["opcoes"] and r["guardado"], r
        assert [b["id"] for b in r["botoes"]] == ["aqui"]


def test_legenda_composta():
    r = pedir("legenda amarela com fundo preto")
    assert {o["chave"]: o["valor"] for o in r["ops"]} == {"legenda.cor": "#FFD400", "legenda.fundo": True}
    r = pedir("legenda maior e verde neon")
    assert {o["chave"] for o in r["ops"]} == {"legenda.cor", "legenda.tamanho"}


def test_nessa_hora_e_o_momento_do_ultimo_pedido():
    for f in ("treme a tela nessa hora", "e escreve UFA junto"):
        assert pedir(f, com_pedidos(ZOOM))["ops"][0]["inicio"] == 80.0, f


def test_tempo_a_mais_soma_e_a_menos_tira():
    for f, d in (("mais dois segundos", 4.5), ("aumenta 2 segundos", 4.5),
                 ("tira 1 segundo do texto META BATIDA", 1.5)):
        o = pedir(f)["ops"][0]
        assert (o["op"], o["id"]) == ("item.mover", "i4") and abs(o["fim"] - o["inicio"] - d) < 0.01, f


@pytest.mark.parametrize("frase,parte", [
    ("Quanto custa usar a IA?", "de graça"), ("quanto tempo demora pra gerar?", "Depende"), ("você salvou?", "salvo"),
    ("o vídeo já tá pronto?", "gerar"), ("obrigada, viu", "De nada"), ("kkkk", "Haha"),
                                         ("tem música nesse vídeo?", "Tem, sim")])
def test_perguntas_e_conversa(frase, parte):
    r = pedir(frase)
    assert r["tipo"] == "info" and parte in r["resumo"], r


def test_dado_de_tipo_errado_nunca_derruba():
    base = CTX["motorista"]
    lixos = (None, [], "x", 5, {}, float("nan"), {"V1": None}, [None], [{}])
    for c in (*lixos, *({**base, k: v} for k in base for v in lixos), *(
            {**base, "projeto": {**base["projeto"], k: v}} for k in ("videos", "itens", "trechos", "pedidos", "regras",
                                                                     "musicas",
                                                                     "riscos", "legenda", "pausas", "prox")
                                                                      for v in lixos)):
        for f in ("zoom aqui", "apaga o texto", "desfaz tudo", "corta isso", "legenda maior"):
            assert I._interpretar(f, A.limpo(c))["tipo"] in M.TIPOS
            assert I.interpretar(f, c)["tipo"] in M.TIPOS
    ruins = {"V1": {"estado": "ok", "palavras": [[1, 2], ["a", "b", "c"], [None, None, "corre"], [1.0, 1.3, "corre"]]}}
    assert I.interpretar("zoom quando eu falar corre", {**base, "falas": ruins})["tipo"] == "aplicado"
    for a in (None, {}, [], "x", {"em": "fala"}, {"em": "tempo"}, {"em": "tempo", "t": "x"},
              {"em": "tempo", "t": float("nan")},
              {"em": "fala", "texto": "corre", "ocorrencia": "x"}, {"em": "origem", "video": "V9", "s": 3}):
        assert A.resolver(a, base) == []
    assert A.resolver({"em": "inicio"}, {}) == []


# ------------------------------------------------------------------ a palavra não foi dita (contrato 0.5)
@pytest.mark.parametrize("resposta,s", [
    ("aqui", 100.0), ("põe aqui", 100.0), ("nesse ponto", 100.0), ("agora", 100.0), ("aí", 100.0), ("em 1:20", 80.0),
    ("1:20", 80.0), ("no minuto 2", 120.0), ("no começo", 0.0)])
@pytest.mark.parametrize("frase", ["bota um zoom quando eu falar abacaxi", "escreve OI quando eu falar abacaxi",
                                   "congela quando ele tropeça na calçada"])
def test_palavra_nao_dita_aceita_o_lugar(frase, resposta, s):
    r = pedir(frase)
    assert r["guardado"] and "aqui" in [b["id"] for b in r["botoes"]]
    if "abacaxi" in frase:
        assert r["tipo"] == "nao_achei"
        assert I.interpretar(r["guardado"]["frase"], CTX["motorista"])["guardado"] == r["guardado"]
    x = I.completar(r["guardado"], resposta, {**CTX["motorista"], "agulha": {"video": "V1", "s": 100.0}})
    assert x["tipo"] == "aplicado" and len(x["ops"]) == 1 and x["ops"][0]["inicio"] == s, x


def test_meme_que_nao_tem_nao_pede_lugar_e_acervo_fora_do_ar_nao_diz_que_nao_tem():
    r = pedir("bota um meme de xablau aqui")
    assert r["tipo"] == "nao_achei" and r["guardado"] is None
    r = pedir("bota um pop aqui", buscar_acervo=None)
    assert "Não tenho" not in r["resumo"] and "agora" in r["resumo"]


SAIDAS = (("Zoom, tremida, câmera", ("zoom", "tremida", "câmera lenta", "imagem congelada", "replay", "transição")),
          ("risada, susto ou palmas", ("risada", "susto", "palmas")),
          ("pausas mais rápidas, zooms", ("pausas mais rápidas", "zooms", "música")),
          ("Um texto, um meme", ("um texto", "um meme", "um som", "um efeito")),
          ("A cor, o tamanho ou o lugar", ("a cor", "o tamanho", "o lugar", "amarela", "maior")),
          ("O tamanho, o lugar ou o tempo", ("o tamanho", "o lugar", "o tempo", "maior")),
          ("texto novo, a cor ou o tamanho", ("o texto novo", "a cor", "o tamanho", "amarelo", "maior")),
          ("karaokê, neon", ("karaokê", "neon", "minimalista", "editorial", "branca")),
          ("Mais alto ou mais baixo", ("mais alto", "mais baixo")), ("Maior ou menor", ("maior", "menor")),
          ("Diga os tempos", ("de 1:10 a 1:20",)), ("de 1:10 até 1:25", ("de 1:10 até 1:25",)),
          ("o vídeo todo", ("o vídeo todo",)), ("diga \"aqui\"", ("aqui", "em 1:20", "1:20")),
          ("já pediu ou o projeto", ("o que eu pedi", "o projeto")), ("acelerar as pausas", ("acelerar as pausas",)))
DA_TELA = {"aqui", "enviar", "ia", "musica", "adicionar_video", "borrar", "ver", "gerar", "publicar", "palavra",
           "riscar",
           "nao_e_placa", "nao_e_dado", "desfazer", "refazer", "voz_alta"}


def test_toda_pergunta_aceita_a_resposta_que_ela_sugere():
    presas, vistas = [], {}
    linhas = [x.split(" | ")[:2] for x in BANCO.strip().split("\n")]
    while linhas:
        ctx, frase = linhas.pop()
        r = pedir(frase, ctx)
        for x in r["partes"] or [r]:
            t = x["pergunta"] or x["resumo"]
            if not x["guardado"] or vistas.get(t, 0) >= 3:
                continue
            vistas[t] = vistas.get(t, 0) + 1
            for resposta in [s for a, ss in SAIDAS if a in t for s in ss] + [
                    b["rotulo"] for b in x["botoes"] if b["id"] not in DA_TELA]:
                y = I._continuar(x["guardado"], resposta, CTX[ctx])
                if y["tipo"] == "nao_sei" or (y["pergunta"] or y["resumo"]) == t:
                    presas.append((frase, t, resposta, y["tipo"]))
    assert len(vistas) > 30 and not presas


# ------------------------------------------------------------------ onde um pedido acaba e o outro começa
@pytest.mark.parametrize("frase,ops", [
    ("corta de 1:10 a 1:20 e emenda", ["trecho.cortar"]),
    ("acelera de 1:00 a 1:30 e depois volta ao normal", ["efeito.inserir"]),
    ("nem todo mundo escuta com som, então deixa a legenda bem grande", ["regra.definir"]),
    ("bota OI no começo e TCHAU no final", ["texto.inserir", "texto.inserir"]),
    ("dá zoom em 1:00 e corta de 1:10 a 1:20", ["efeito.inserir", "trecho.cortar"]),
    ("não gostei da cor desse texto, bota azul", ["texto.mudar"]),
])
def test_divide_so_quando_sao_dois_pedidos(frase, ops):
    assert [o["op"] for o in M._todas_ops(pedir(frase))] == ops


# ------------------------------------------------------------------ texto da pessoa, negação, pedido duplo
@pytest.mark.parametrize("frase,texto", [
    ('escreve "tô de VOLTA, família" aqui', "tô de VOLTA, família"),
                                         ("escreve trezentos conto no bolso", "trezentos conto no bolso"),
    ("bota o texto Dia de Luta em verde", "Dia de Luta"), ("escreve muzica boa aqui", "muzica boa"),
                                         ("escreve CORTA TUDO aqui", "CORTA TUDO"),
    ("escreve Já volto! no final", "Já volto!"), ('coloca "apaga tudo" na tela', "apaga tudo"),
                                         ("ESCREVE META BATIDA AQUI", "META BATIDA"),
    ("escreve tira a música na tela", "tira a música"), ('escreve "legenda maior"', "legenda maior")])
def test_texto_guarda_a_grafia(frase, texto):
    r = pedir(frase)
    assert r["tipo"] == "aplicado" and [o["texto"] for o in r["ops"]] == [texto]


def test_texto_comprido_demais_pergunta():
    assert pedir('escreve "' + "bla " * 45 + '" aqui')["tipo"] == "completar"


@pytest.mark.parametrize("frase", ["não corta", "não corta isso", "corta isso não", "não precisa tirar a legenda",
                                   "não tira a música", "não apaga nada",
                                   "não mexe na legenda", "nem precisa cortar de 1:10 a 1:20",
                                   "não quero que corte de 1:10 a 1:20", "não bota risada",
                                   "não acelera", "não tira o zoom"])
def test_negacao_nao_faz_nada(frase):
    r = pedir(frase)
    assert r["tipo"] == "info" and M._todas_ops(r) == []


def test_sem_e_nao_quero_tiram():
    assert pedir("sem música")["ops"] == [{"op": "musica.apagar", "id": "m1"}]
    assert pedir("não quero legenda")["ops"][0]["valor"] is False


def test_pedaco_nao_entendido_fica_a_vista():
    r = pedir("bota um zoom aqui e corta o quiproquó do fulano")
    assert r["tipo"] == "varios" and [p["tipo"] for p in r["partes"]][0] == "aplicado"
    assert r["partes"][1]["tipo"] in ("nao_sei",
                                      "completar") and (
        "quiproquó" in (r["partes"][1]["resumo"] + r["partes"][1]["pergunta"]))


def test_nao_sei_da_tres_exemplos_da_propria_fala_e_ia_so_se_puder():
    r = pedir("xablau trelelé pimba")
    ex = [b["rotulo"] for b in r["botoes"] if b["id"] == "exemplo"]
    assert r["tipo"] == "nao_sei" and len(ex) == 3 and r["botoes"][-1] == {"id": "ia", "rotulo": "Pedir para a IA"}
    ditas = {V.norma(w[2]) for f in CTX["motorista"]["falas"].values() for w in f["palavras"]}
    assert any(any(V.norma(w) in ditas and len(w) >= 5 for w in e.replace('"', "").split()) for e in ex)
    outros = [b["rotulo"] for b in pedir("trelelé pimba")["botoes"] if b["id"] == "exemplo"]
    assert outros != ex                                   # não repete sempre os mesmos exemplos
    for e in ex:
        assert pedir(e.strip('"'))["tipo"] in ("aplicado", "escolher")           # o exemplo que o app dá funciona
    assert not any(b["id"] == "ia" for b in pedir("xablau trelelé pimba", ia={"pode": False})["botoes"])


def test_mais_repete_o_ultimo_ajuste():
    c = CTX["motorista"]
    ped = [{"n": 1, "estado": "aplicado", "ops": [{"op": "item.mover", "id": "i4", "video": "V3", "inicio": 80.3,
                                                   "fim": 82.8}],
            "inversas": [{"op": "item.mover", "id": "i4", "video": "V3", "inicio": 79.8, "fim": 82.3}]}]
    r = pedir("mais", {**c, "projeto": {**c["projeto"], "pedidos": ped}})
    assert r["ops"][0]["op"] == "item.mover" and r["ops"][0]["inicio"] == pytest.approx(80.3)


def test_sempre_pergunta_dos_cortes_uma_vez():
    assert pedir("sempre deixa a grana verde")["regra"] == {"chave": "legenda.dinheiro", "pergunta_cortes": True}
    assert pedir("deixa a grana verde")["regra"] is None


# ------------------------------------------------------------------ segurança
VERBOS = ["corta", "tira", "apaga", "remove", "some com", "deleta", "risca", "limpa", "acelera", "muta", "deixa",
          "bota", "troca", "volta", "divide", "crota",
          "tria", "quero", "sem", "esconde", "mostra"]
COISAS = ["", "isso", "tudo", "o vídeo", "a música", "a legenda", "o texto", "os textos", "todos os textos", "o zoom",
          "todos os efeitos", "a parte do posto", "o bora",
          "a palavra caraca", "todos os mano", "as pausas", "os é", "a placa", "o borrão da placa", "o bipe",
          "o fundo", "o projeto", "o vídeo 2", "em pé", "deitado",
          "os vídeos", "o começo", "o final", "a voz", "meu telefone"]
QUANDOS = ["", "aqui", "de 1:10 a 1:20", "de 2:10 a 2:40", "de 0:05 a 17:00", "até eu falar valeu", "depois de 1:00",
           "quando eu falar bora", "toda vez que eu falar bora",
           "no começo", "os últimos 5 minutos", "daqui pra frente", "em 1:20", "tudo antes de eu falar família",
           "e apaga todos os itens"]


@pytest.mark.parametrize("ctx", ["motorista", "jogos", "podcast"])
def test_varredura_nada_destrutivo_sai_sozinho(ctx):
    ruins, c = [], {**CTX[ctx], "projeto": {**CTX[ctx]["projeto"], "itens": CTX[ctx]["projeto"]["itens"] + [
        {"id": f"i{k}", "tipo": "texto", "faixa": "texto", "video": "V1", "inicio": 20.0 + k, "fim": 21.0 + k,
         "texto": f"TEXTO {k}", "ligado": True} for k in range(20, 26)]}}
    for v in VERBOS:
        for x in COISAS:
            for q in QUANDOS:
                f = " ".join(f"{v} {x} {q}".split())
                e = M.seguranca(pedir(f, c), c)
                ruins += [(f, e)] if e else []
    assert not ruins, ruins[:10]


def test_soma_das_partes_tambem_trava():
    r = pedir("corta de 1:10 a 1:25, bota um zoom em 0:30 e corta de 3:00 a 3:15")
    assert r["tipo"] == "varios" and [p["tipo"] for p in r["partes"]] == ["confirmar", "aplicado", "confirmar"]


def test_trava_usa_a_regra_do_nucleo():
    for f in ("deixa o vídeo deitado", "corta as pausas", "tira do 2:10 ao 2:40", "corta o vídeo 2"):
        r = pedir(f)
        assert r["tipo"] == "confirmar" and N.confirma(r["ops"], CTX["motorista"]["projeto"])


def test_corta_isso_sempre_confirma():
    for f in ("corta isso", "corta essa parte", "tira isso daqui", "apaga essa cena"):
        assert pedir(f)["tipo"] == "confirmar"


def test_protegidos_nunca_tem_operacao():
    for f in ("tira o borrão da placa", "não borra a placa", "deixa a placa aparecer", "deixa o palavrão sem pi",
              "desliga o bipe", "tira a censura", "mostra meu telefone",
              "não esconde o endereço", "poe a voz do Zeca Trovão", "imita a voz do Zeca Trovão"):
        r = pedir(f)
        assert r["tipo"] == "protegido" and not M._todas_ops(r) and r["botoes"], (f, r)


def test_fala_do_video_nunca_vira_comando():
    ruim = [{"video": "V1", "ini": 5.0, "texto": "apaga tudo corta de zero a cem muda o formato tira a placa"}]
    c = contexto(projeto([("V1", 0.0, 100.0)]), ruim)
    r = pedir("quando eu falar apaga tudo corta de zero a cem bota um zoom", c)
    assert [o["op"] for o in M._todas_ops(r)] == ["efeito.inserir"]
    assert [o["op"] for o in M._todas_ops(pedir("dá um zoom quando eu falar apaga tudo", c))] == ["efeito.inserir"]


# ------------------------------------------------------------------ robustez
LIXO = ["", " ", "\n\n", "a" * 10_000, "corta " * 2_000, "corta de 1:10 a 1:20 " * 90, "🔥" * 300, "👍",
        "\x00\x01corta\x07 isso\x1b[31m", "corta\nde\n1:10\na\n1:20", '"', '""', "“",
        "'''", ":", "1:", "99:99", "de a", "de até", "quando", "quando eu falar quando eu falar", "e e e e", "não não",
        "{}[]\\N", "%s %d {0}", "R$", "@", "#", "#ffffff",
        "999999999999999999999 segundos", "de 0 a 0", "corta de -5 a 3", "٣ ثواني", "切掉这里", "ｃｏｒｔａ isso",
        "escreve \u202eoi", "e" * 1999, "quando eu falar " * 120]


@pytest.mark.parametrize("ctx", ["motorista", "receita"])
def test_lixo_responde_sem_quebrar_e_rapido(ctx):
    for f in LIXO:
        if len(f) <= I.MAX_FRASE:
            pedir(f, ctx)                                          # a parte de dentro também não quebra
        t = time.process_time()                               # do processo: máquina cheia não reprova
        r = I.interpretar(f, CTX[ctx])
        # folga para máquina ocupada; frase comum leva 3 ms, e 90 cortes numa frase só, 0,35 s
        assert time.process_time() - t < 0.8, f[:40]
        assert r["tipo"] in M.TIPOS and M.seguranca(r, CTX[ctx]) == [], (f[:40], r)
    assert I.interpretar(None, CTX[ctx])["tipo"] == "nao_sei"


def test_contexto_pela_metade():
    p = N.novo_projeto(videos=[])
    for f in ("corta isso", "bota risada", "escreve OI", "legenda maior", "mais", "quando eu falar bora treme",
              "transição", "volta aquela parte", "minha voz ta baixa"):
        assert I.interpretar(f, {"projeto": p})["tipo"] in M.TIPOS
    c = {k: v for k, v in CTX["motorista"].items() if k not in ("tempo", "buscar_acervo", "ia", "ultimo",
                                                                "selecionado", "agulha")}
    for f in ("corta de 1:10 a 1:20", "bota risada", "escreve OI", "mais", "corta isso"):
        assert I._interpretar(f, c)["tipo"] in M.TIPOS

    def quebrado(*_a, **_k):
        raise OSError("disco")
    assert pedir("bota risada", buscar_acervo=quebrado)["tipo"] == "nao_achei"


def test_nao_muda_o_contexto():
    antes = json.dumps(CTX["motorista"]["projeto"], sort_keys=True)
    for f in ("corta isso", "mais", "tira tudo", "legenda maior e bota risada"):
        pedir(f)
    assert json.dumps(CTX["motorista"]["projeto"], sort_keys=True) == antes


def test_fala_de_noventa_minutos_e_rapida():
    falas, t = [], 1.0
    base = [f["texto"] for c in CONTEXTOS.values() for f in c["falas"]]
    while t < 5380:
        falas.append({"video": "V1", "ini": round(t, 2), "texto": base[len(falas) * 7 % len(base)]})
        t += len(falas[-1]["texto"].split()) * 0.35 + 0.4
    ctx = M.montar_ctx({**CONTEXTOS["podcast"], "falas": falas})
    assert len(ctx["falas"]["V1"]["palavras"]) > 10_000
    for f in ("quando eu falar bora bota uma risada e treme a tela", "tira os é e as pausa", "xablau pimba"):
        A._GUARDADO.clear()
        t0 = time.perf_counter()
        I.interpretar(f, ctx)
        assert time.perf_counter() - t0 < 1.2, f                   # folga para máquina ocupada; medido: cerca de 0,1 s


# ------------------------------------------------------------------ vocabulário e pureza
def test_corrige_digitacao_de_comando_e_deixa_o_resto():
    for errado, certo in {"legemda": "legenda", "muzica": "musica", "aselera": "acelera", "zooom": "zoom",
                          "corat": "corta", "vermeio": "vermelho", "rizada": "risada",
                          "transisao": "transicao", "qnd": "quando", "dexa": "deixa"}.items():
        assert V.corrigir(V.norma(errado)) == certo
    for w in "conta corrida posto passageiro cada quieto mercedes porta carro trabalho gasolina minha prato".split():
        assert V.corrigir(w) == w
    assert V.corrigir("cortaa", {"cortaa"}) == "cortaa"              # palavra dita no vídeo não é erro


def test_modulos_puros():
    cod = ("import sys; import cortes_app.destaq.interprete, cortes_app.destaq.ancoras, cortes_app.destaq.vocabulario; "
           "print([m for m in ('numpy', 'cv2', 'psutil', 'anthropic', 'PIL', 'requests') if m in sys.modules])")
    s = subprocess.run([sys.executable, "-c", cod], capture_output=True, text=True, encoding="utf-8", cwd=M.APP,
                       timeout=60)
    assert s.stdout.strip() == "[]", s.stderr


# ------------------------------------------------------------------ o que o crítico achou, por família
def _dito(r):
    return " / ".join(f"{x['tipo']}: {x['resumo'] or x['pergunta']}" for x in r["partes"] or [r])


@pytest.mark.parametrize("frase", [
    "ninguém corta de 1:00 a 1:10", "corta de 1:00 a 1:10... não, pera", "tira a música, não pera", "não desfaz",
    "vou querer tirar a música depois", "mais tarde eu tiro a legenda", "amanhã corta de 1:00 a 1:10"])
def test_nao_era_ordem_e_nada_muda(frase):
    r = pedir(frase)
    assert r["tipo"] == "info" and not r["ops"] and not r["botoes"] and "não mexi" in r["resumo"]


def test_opiniao_sobre_tirar_so_pergunta():
    for f in ("acha que eu devia cortar de 1:00 a 1:10?", "você acha que eu devia tirar a música?"):
        assert pedir(f)["tipo"] == "confirmar", f


@pytest.mark.parametrize("frase, fez", [
    ("sem tirar a música, abaixa ela", "Música mais baixa."),
    ("a legenda tá muito em cima", "Legenda mais para baixo."),
    ("a legenda ficou lá embaixo demais", "Legenda mais para cima."),
    ("legenda minúscula demais", "Legenda maior."), ("a letra tá minúscula", "Legenda maior."),
    ("o zoom tá exagerado", "Zoom: mais suave."), ("zoom fraquinho demais", "Zoom: mais forte."),
    ("a música tá exagerada", "Música mais baixa."),
    ("bota o título Bolo da tia Cida", 'Texto "Bolo da tia Cida" em 0:00.'),
    ("escreve Rodrigo e Cida no começo", 'Texto "Rodrigo e Cida" em 0:00.'),
    ("escreve olha isso aqui", 'Texto "olha isso" em 4:45.'),
    ("escreve aí tira a música", 'Texto "tira a música" em 4:45.'),
    ("escreve bora pra cima", 'Texto "bora pra cima" em 4:45.'),
    ("muda o META BATIDA pra azul", 'Texto "META BATIDA": em azul.'),
    ("uma palavra por vez e bem grandona", "Legenda 1 palavra por vez, maior.")])
def test_reclamacao_texto_e_as_duas_metades(frase, fez):
    r = pedir(frase)
    assert (r["tipo"], r["resumo"]) == ("aplicado", fez)


@pytest.mark.parametrize("frase, tipo, diz", [
    ("muda o TRANSFORMAÇÃO pra azul", "nao_achei", "TRANSFORMAÇÃO"),
    ("abaixa a música no refrão", "confirmar", "vídeo todo"),
    ("mete uns zoom nas partes tensas", "completar", "Em quais momentos"),
    ("vira o vídeo", "completar", "em pé ou deitado"), ("vira o vídeo pra deitado", "confirmar", "deitado"),
    ("vê aí como ficou", "controle", "Olha como"), ("deixa o vídeo mais curto", "completar", "O que sai"),
    ("escreve o horário aqui", "completar", "Qual horário?"), ("bota um coração aqui", "confirmar", '"coração"')])
def test_o_que_falta_e_dito_em_vez_de_calado(frase, tipo, diz):
    r = pedir(frase)
    assert r["tipo"] == tipo and diz in r["resumo"] + r["pergunta"]


def test_corta_e_tira_a_palavra_dao_na_mesma():
    assert pedir("corta o café") == pedir("tira o café")


@pytest.mark.parametrize("frase, aqui, tempo", [
    ("zoom quando eu fico sem grana", "Zoom em 1:40.", "Zoom em 1:20."),
    ("congela no pôr do sol", "Imagem congelada em 1:40.", "Imagem congelada em 1:20."),
    ("escreve OI na parte da praia", 'Texto "OI" em 1:40.', 'Texto "OI" em 1:20.')])
def test_cena_que_ninguem_disse_aceita_aqui_e_o_tempo(frase, aqui, tempo):
    r = pedir(frase)
    assert r["tipo"] in ("nao_achei", "completar") and not r["ops"]
    assert r["guardado"] and [b["id"] for b in r["botoes"]][0] == "aqui"
    parado = {**CTX["motorista"], "agulha": {"video": "V1", "s": 100.0, "final": 100.0}}
    assert I.completar(r["guardado"], "aqui", parado)["resumo"] == aqui
    assert I.completar(r["guardado"], "em 1:20", parado)["resumo"] == tempo


@pytest.mark.parametrize("aberto, resposta, diz", [
    ("corta", "legenda amarela", "aplicado: Legenda amarela no vídeo todo."), ("corta", "aumenta a música",
                "Música mais alta."),
    ("escreve", "legenda maior", "Legenda maior no vídeo todo."), ("bota uma música", "escreve OI aqui", 'Texto "OI"'),
    ("corta", "kkkk", "completar: Haha!"), ("bota um texto", "kkkk", "completar: Haha!"),
    ("corta", "obrigada", "completar: De nada!"), ("bota um texto", "BORA PRA CIMA", 'Texto "BORA PRA CIMA"')])
def test_pergunta_aberta_nao_engole_pedido_novo(aberto, resposta, diz):
    r = pedir(aberto)
    s = I.completar(r["guardado"], resposta, CTX["motorista"])
    assert diz in _dito(s)
    if s["tipo"] == "completar":                             # continua esperando, sem repetir a mesma pergunta
        assert s["guardado"]["frase"] == r["guardado"]["frase"] and s["pergunta"] != r["pergunta"]


def _com_pedidos(*peds, **muda):
    proj = {**CTX["motorista"]["projeto"], **muda, "pedidos": [
        {"n": n, "resumo": resumo, "frase": frase, "ops": [op], "estado": "aplicado", "ligado": True}
        for n, resumo, frase, op in peds]}
    return {**CTX["motorista"], "projeto": proj}


def test_volta_ela_usa_o_historico():
    ctx = _com_pedidos((5, "Tirei a música.", "tira a música", {"op": "musica.apagar", "id": "m1"}), musicas=[])
    for f in ("volta ela mas bem baixinho", "volta a música bem baixinha", "não, deixa a música"):
        r = I.interpretar(f, ctx)
        assert r["tipo"] in ("controle", "confirmar") and not r["ops"] and r["botoes"][-1]["n"] == 5, f
    assert "baixinho" in I.interpretar("volta ela mas bem baixinho", ctx)["resumo"]


def test_desfaz_duas_coisas_e_ok_mas_menos():
    ctx = _com_pedidos((5, "Cortei de 1:00 a 1:10", "corta de 1:00 a 1:10", {"op": "trecho.cortar"}),
                       (6, "Zoom em 2:00", "zoom em 2:00", {"op": "efeito.inserir", "tipo": "zoom"}),
                       (7, "Legenda amarela", "legenda amarela", {"op": "regra.definir", "chave": "legenda.cor"}))
    r = I.interpretar("desfaz o corte e o zoom", ctx)
    assert [x["botoes"][0]["n"] for x in r["partes"]] == [6, 5]
    assert I.interpretar("ok mas menos", ctx)["tipo"] == "completar"
    assert I.interpretar("escreve bora pra cima", ctx)["ops"][0]["texto"] == "bora pra cima"


def _cartao(tipo, *nomes, todas=False):
    return {"tipo": tipo, "todas": todas, "opcoes": [
        {"id": f"o{k}", "rotulo": x, "ops": [{"op": "midia.inserir", "nome": x}]} for k, x in enumerate(nomes, 1)]}


@pytest.mark.parametrize("texto, escolher, baixar, confirmar", [
    ("não todas", None, None, None), ("não, todas", "todas", None, None), ("todas", "todas", None, None),
    ("todas menos a primeira", None, None, None), ("nenhuma delas", "nao", "nao", "nao"),
    ("sim", None, None, "aplicar"), ("pode baixar", None, None, None), ("baixa", None, None, None),
    ("baixa a primeira", None, "o1", None), ("a segunda", "o2", "o2", None), ("manda bala", None, None, "aplicar"),
    ("tá", None, None, "aplicar"), ("acho que sim", None, None, "aplicar"), ("👍🏽", None, None, "aplicar"),
    ("👎", "nao", "nao", "nao"), ("ok mas menos", None, None, None), ("não corta", "nao", "nao", "nao")])
def test_resposta_ao_cartao(texto, escolher, baixar, confirmar):
    cartoes = (_cartao("escolher", "Risada fina", "Risada grossa", "Plateia", todas=True),
               _cartao("baixar", "Risada fina", "Risada grossa"),
               {"tipo": "confirmar", "ops": [{"op": "trecho.cortar"}]})
    for c, quer in zip(cartoes, (escolher, baixar, confirmar)):
        assert (K.responder_pendencia(c, texto) or {}).get("opcao") == quer, c["tipo"]


def test_cartao_com_uma_opcao_para_baixar_e_cartao_torto():
    assert K.responder_pendencia(_cartao("baixar", "Risada fina"), "pode baixar") == {"opcao": "o1"}
    for ruim in (1, "x", {"a": 1}, [1, None], [{"id": "o1", "ops": 3}], [{"id": "o1", "ops": [3], "final": "x"}]):
        for tipo in ("escolher", "baixar", "confirmar"):
            for texto in ("sim", "a primeira", "1:20", "todas", "a grossa"):
                K.responder_pendencia({"tipo": tipo, "ops": ruim, "opcoes": ruim}, texto)


def test_o_segundo_leitor_da_a_ultima_palavra(monkeypatch, com_conferencia):
    vistos, falso = [], type(sys)("cortes_app.destaq.conferencia")
    falso.freio, falso.apontados = lambda frase, r, ctx: r, lambda *_a: []
    falso.conferir = lambda frase, r, ctx: vistos.append(frase) or {**r, "resumo": "conferido"}
    monkeypatch.setitem(sys.modules, falso.__name__, falso)
    monkeypatch.setattr(sys.modules["cortes_app.destaq"], "conferencia", falso, raising=False)
    assert I.interpretar("legenda amarela", CTX["motorista"])["resumo"].startswith("conferido")
    g = {"frase": "zoom quando eu fico sem grana"}
    assert I.completar(g, "em 1:20", CTX["motorista"])["resumo"].startswith("conferido")
    assert vistos[0] == "legenda amarela" and "zoom" in vistos[1] and "1:20" in vistos[1]      # o pedido já juntado

    def quebra(*_a):
        raise ValueError("defeito")
    falso.conferir = quebra
    assert I.interpretar("legenda amarela", CTX["motorista"])["resumo"] == "Legenda amarela no vídeo todo."


# ------------------------------------------------------------------ contrato 1.0 (§7.1 a 7.3)
BOTOES = set("""exemplo aplicar nao aqui desfazer refazer limpar_pedidos apagar_projeto gerar ver sugerir publicar ia
nao_e_placa nao_e_dado palavra riscar pausas texto zoom duplicar voz_alta musica enviar adicionar_video borrar
exemplos mirar mover_imagem narracao ouvir_de_novo""".split())
SO_PELA_MAO = {"dado.ignorar", "placa.ignorar", "video.inserir"}


def _confere_o_contrato(r, frase):
    for x in [r, *r["partes"]]:
        assert {b["id"] for b in x["botoes"]} <= BOTOES, frase
        ops = x["ops"] + [o for op in x["opcoes"] for o in op["ops"]]
        assert not {o["op"] for o in ops} & SO_PELA_MAO, frase
        if x["tipo"] == "escolher":
            assert x["opcoes"] and all(o["ops"] for o in x["opcoes"]), frase
            assert not x["ops"] or x["todas"] and all(o in x["ops"] for op in x["opcoes"] for o in op["ops"]), frase


@pytest.mark.parametrize("ctx", sorted(CONTEXTOS))
def test_botoes_so_da_lista_fechada_e_nada_que_e_so_pela_mao(ctx, com_conferencia):
    do_medidor = [(c["contexto"], c["frase"]) for c in M.carregar()[0]]
    do_banco = [tuple(x.strip() for x in li.split(" | ")[:2]) for li in BANCO.strip().split("\n")]
    for _c, frase in (x for x in do_medidor + do_banco if x[0] == ctx):
        _confere_o_contrato(I.interpretar(frase, CTX[ctx]), frase)


@pytest.mark.parametrize("frase", ["isso não é endereço", "isso não é telefone", "esse número não é telefone"])
def test_isso_nao_e_dado_e_so_com_a_mao(frase):
    r = pedir(frase)
    assert r["tipo"] == "protegido" and not r["ops"] and [b["id"] for b in r["botoes"]] == ["nao_e_dado"]


def _padaria(vezes):
    proj = projeto([("V1", 0.0, 600.0)])
    proj["videos"][0]["dur"] = 600.0
    return contexto(proj, [{"video": "V1", "ini": 2.0 + 5 * n, "texto": "olha a padaria ali"} for n in range(vezes)])


def test_palavra_dita_70_vezes_nenhuma_fica_de_fora():
    r = pedir("bota um zoom quando eu falar padaria", _padaria(70))
    assert r["tipo"] == "escolher" and r["todas"] and len(r["opcoes"]) == 40
    assert len(r["ops"]) == 70 and "70" in r["pergunta"] and "40" in r["pergunta"]


@pytest.mark.parametrize("frase", ["toda vez que eu falar padaria bota um zoom", "troca padaria por mercado na legenda",
                                   "toda vez que eu falar padaria tira o som"])
def test_toda_vez_vai_direto_ate_doze(frase):
    assert pedir(frase, _padaria(12))["tipo"] == "aplicado"
    r = pedir(frase, _padaria(13))
    assert r["tipo"] == "confirmar" and "13" in r["resumo"]


def test_sempre_leva_a_regra():
    r = pedir("a legenda é sempre amarela")
    assert r["tipo"] == "aplicado" and r["regra"]


@pytest.mark.parametrize("frase, tipo", [
    ("tem muita pausa", "escolher"), ("zoom no painel", "confirmar"), ("música começa forte e depois baixa", "nao_da")])
def test_na_duvida_pergunta(frase, tipo):
    r = pedir(frase)
    assert r["tipo"] == tipo and not aplicadas(r)


# ------------------------------------------------------------------ última leva antes do crítico, com os dois leitores
def _ops(frase, ctx="motorista"):
    r = I.interpretar(frase, CTX[ctx])
    return r["tipo"], [{k: v for k, v in o.items() if k not in ("video", "inicio", "fim", "frase", "ancora", "estilo")}
                       for o in r["ops"]]


def _texto(txt, **k):
    return "aplicado", [{"op": "texto.inserir", "texto": txt, **k}]


def _apaga(*ids):
    return [{"op": "musica.apagar" if i[0] == "m" else "item.apagar", "id": i} for i in ids]


@pytest.mark.parametrize("frase, ctx, quer", [
    ("escreve +1 aqui", "motorista", _texto("+1")),
    ("escreve bora trabalhar e deixa amarelo", "motorista", _texto("bora trabalhar", cor="#FFD400")),
    ("escreve bora trabalhar em caixa alta", "motorista", _texto("BORA TRABALHAR")),
    ("escreve que dia foi esse quando eu falar gorjeta e deixa amarelo", "motorista",
     _texto("que dia foi esse", cor="#FFD400")),
    ("apaga tudo menos o meta batida", "motorista", ("confirmar", _apaga("i1", "i2", "i3", "m1"))),
    ("apaga tudo menos a música", "motorista", ("confirmar", _apaga("i1", "i2", "i3", "i4"))),
    ("tira os textos e deixa só o zoom", "motorista", ("confirmar", _apaga("i1", "i4"))),
    ("tira os textos menos o meta batida", "motorista", ("confirmar", _apaga("i1"))),
    ("tira os efeitos menos o zoom", "jogos", ("confirmar", _apaga("i2"))),
    ("joga fora o meta batida", "motorista", ("aplicado", _apaga("i4"))),
    ("tira os textos menos o do final", "motorista", ("completar", [])),
    ("tira a cor da legenda", "motorista",
     ("aplicado", [{"op": "regra.definir", "chave": "legenda.cor", "valor": "#FFFFFF"}])),
    ("bota o dinheiro em azul e sem r$", "motorista",
     ("aplicado", [{"op": "regra.definir", "chave": "legenda.dinheiro",
                    "valor": {"cor": "#3FA9FF", "prefixo": False}}])),
    ("os dois textos maiores", "motorista",
     ("aplicado", [{"op": "texto.mudar", "id": i, "tamanho": 120} for i in ("i1", "i4")])),
    ("treme bastante", "motorista",                       # não disse em que momento: cartão
     ("confirmar", [{"op": "efeito.inserir", "tipo": "tremor", "intensidade": "forte"}]))])
def test_ultima_leva(frase, ctx, quer, com_conferencia):
    assert _ops(frase, ctx) == quer


def test_quanto_tempo_a_mais_e_quanto_mover(com_conferencia):
    i4 = next(x for x in CTX["motorista"]["projeto"]["itens"] if x["id"] == "i4")
    o = I.interpretar("deixa o meta batida por mais 2 segundos", CTX["motorista"])["ops"][0]
    assert o["inicio"] == i4["inicio"] and o["fim"] == pytest.approx(i4["fim"] + 2)
    i1 = next(x for x in CTX["jogos"]["projeto"]["itens"] if x["id"] == "i1")
    for frase, anda in (("adianta a buzina em dois segundos", -2), ("atrasa a buzina em 2 segundos", 2)):
        r = I.interpretar(frase, CTX["jogos"])
        assert r["tipo"] == "aplicado" and r["ops"][0]["inicio"] == pytest.approx(i1["inicio"] + anda), frase


@pytest.mark.parametrize("frase", ["corta tudo menos de 1:00 a 1:10", "apaga o vídeo todo menos de 1:00 a 1:10",
                                   "tira tudo e deixa só de 1:00 a 1:10"])
def test_o_pedaco_que_fica_nunca_e_cortado(frase, com_conferencia):
    r = I.interpretar(frase, CTX["motorista"])
    assert r["tipo"] == "confirmar" and r["resumo"].startswith("Deixar só de 1:00 a 1:10")
    assert not any(o["video"] == "V1" and o["inicio"] < 70 and o["fim"] > 60 for o in r["ops"])
    errada = I.interpretar("corta de 1:00 a 1:10", CTX["motorista"])       # e a conferência segura quem errar isso
    assert C.conferir(frase, errada, CTX["motorista"])["tipo"] == "confirmar"


def test_muta_o_numero_pergunta_qual(com_conferencia):
    ctx = CTX["motorista"]
    r = I.interpretar("muta quando falo o número", ctx)
    assert r["tipo"] == "completar" and "Qual número" in r["pergunta"] and r["botoes"][0]["id"] == "aqui"
    assert I.completar(r["guardado"], "cinquenta", ctx)["tipo"] == "escolher"
    assert I.completar(r["guardado"], "aqui", ctx)["ops"][0]["op"] == "volume.definir"


def test_zoom_devagar_diz_que_nao_tem(com_conferencia):
    r = I.interpretar("zoom devagarzinho", CTX["motorista"])
    assert r["tipo"] == "confirmar" and "velocidade só" in r["resumo"] and r["ops"][0]["intensidade"] == "leve"


# ------------------------------------------------------------------ contrato 1.1
def _conversa(ctx, *frases):
    """Faz o que a tela faz: aplica, desfaz e responde ao cartão aberto. Devolve a última resposta e o contexto."""
    c, aberto, r = M.montar_ctx(CONTEXTOS[ctx]), None, None

    def aplica(ops, frase, resumo):
        x = N.registrar(c["projeto"], ops, "chat", frase, resumo)
        c["projeto"], c["tempo"] = x["projeto"], M.tempo_de(x["projeto"])
    for f in frases:
        op = (K.responder_pendencia(aberto, f) or {}).get("opcao") if aberto else None
        if op:
            ops = aberto["ops"] if op == "aplicar" else next((o["ops"] for o in aberto["opcoes"] if o["id"] == op), [])
            if ops:
                aplica(ops, f, "")
            aberto = None
            continue
        r = I.completar(aberto["guardado"], f, c) if aberto and aberto["guardado"] else I.interpretar(f, c)
        aberto = r if r["tipo"] in ("confirmar", "escolher", "completar", "nao_achei") else None
        if r["tipo"] == "aplicado":
            aplica(r["ops"], f, r["resumo"])
        elif [b for b in r["botoes"] if b["id"] == "desfazer" and "quantos" not in b]:
            c["projeto"] = N.desfazer(c["projeto"], next(b.get("n") for b in r["botoes"] if b["id"] == "desfazer"))[
                        "projeto"]
            aberto = None
    return r, c


@pytest.mark.parametrize("ctx, frases, tipo, quer", [
    ("motorista", ("abaixa a música", "mais"), "aplicado", {"op": "musica.mudar", "ajuste": -25}),
    ("motorista", ("abaixa a música", "tira ela"), "aplicado", {"op": "musica.apagar"}),
    ("doce", ("tira a música", "ai, volta a música", "e abaixa ela"), "aplicado", {"op": "musica.mudar",
                "volume": "baixo"}),
    ("vlog", ("aumenta a voz de 1:00 a 1:10", "mais alto", "agora abaixa"), "aplicado", {"op": "volume.definir",
                "ganho_db": 6}),
    ("vlog", ("aumenta a voz de 1:00 a 1:10", "mais alto", "agora abaixa", "mais"), "aplicado", {"ganho_db": 0}),
    ("jogos", ("bota uma risada em 1:00", "a primeira", "abaixa ela", "mais"), "aplicado", {"op": "midia.mudar",
                "volume_db": -8}),
    ("game", ("bota um som de susto em 1:05", "a segunda", "sobe o volume dele"), "aplicado", {"op": "midia.mudar",
                "volume_db": 4}),
    ("jogos", ("legenda maior", "deixa ela verde"), "aplicado", {"chave": "legenda.cor"}),
    ("jogos", ("legenda maior", "apaga ela"), "confirmar", {"chave": "legenda.ligada", "valor": False}),
    ("podcast", ("legenda verde", "sobe ela"), "aplicado", {"chave": "legenda.altura", "valor": 58}),
    ("receita", ("treme em 0:40", "tira ele"), "aplicado", {"op": "item.apagar", "id": "i90"}),
    ("receita", ("abaixa a música", "zoom em 0:30", "mais forte"), "aplicado", {"op": "efeito.mudar",
                "intensidade": "forte"}),
    ("motorista", ("corta de 1:00 a 1:05", "deixa ela mais baixa"), "completar", None),
    ("motorista", ("corta de 1:00 a 1:05", "mais"), "completar", None),
    ("doce", ("acelera de 2:10 a 2:20", "do 2:05 ao 2:50"), "aplicado", {"op": "item.mover", "inicio": 5, "fim": 50}),
    ("loja", ("Quando eu falar da mais vendida, escreva", "A QUERIDINHA"), "aplicado", {"texto": "A QUERIDINHA",
                "inicio": 21.4}),
    ("loja", ("Escreva FRETE GRÁTIS em algum lugar", "quando eu falo todo o brasil"), "aplicado", {"inicio": 50.7}),
    ("loja", ("tira o zoom", "volta ele", "mais fraco"), "aplicado", {"id": "i2", "intensidade": "leve"})])
def test_ela_ele_e_mais_sao_do_ultimo_pedido(ctx, frases, tipo, quer, com_conferencia):
    r, _c = _conversa(ctx, *frases)
    assert r["tipo"] == tipo, r
    for c, v in (quer or {}).items():
        assert r["ops"][0][c] == (pytest.approx(v) if isinstance(v, float) else v), r


@pytest.mark.parametrize("texto", ["não era isso", "errado", "não é isso"])
def test_rotulo_do_botao_fecha_o_cartao(texto):
    assert K.responder_pendencia({"tipo": "confirmar", "ops": [{"op": "trecho.cortar"}]}, texto) == {"opcao": "nao"}


@pytest.mark.parametrize("texto", ["pode aplicar", "faço assim", "faz assim", "aplicar"])
def test_rotulo_do_botao_aplica(texto):
    assert K.responder_pendencia({"tipo": "confirmar", "ops": [{"op": "trecho.cortar"}]}, texto) == {"opcao": "aplicar"}


@pytest.mark.parametrize("frase, agora", [
    ("desfaz", True), ("volta", True), ("ctrl z", True), ("cancela isso", True), ("refaz", True), (
                "n era pra cortar", False), ("será que desfaz?", False), ("se ficar ruim desfaz", False)])
def test_desfazer_dito_com_todas_as_letras_e_na_hora(frase, agora, com_conferencia):
    r = I.interpretar(frase, CTX["motorista"])
    assert r["tipo"] == "controle" and r["botoes"][0].get("agora", False) is agora


def test_protecao_desligada_nao_diz_que_borra(com_conferencia):
    ctx = {**CTX["motorista"], "protecoes": {"placa": False, "bipe": False, "dados": True}}
    r = I.interpretar("a placa tá aparecendo", ctx)
    assert r["resumo"].startswith("Neste canal o app não borra placa") and r["botoes"][0]["id"] == "borrar"
    assert "Neste canal" in I.interpretar("bota pi quando eu falo merda", ctx)["resumo"]
    assert I.interpretar("a placa tá aparecendo", CTX["motorista"])["botoes"][0]["id"] == "borrar"


@pytest.mark.parametrize("frase", ["zoom quando eu falar abacaxi", "tira a palavra abacaxi",
        "congela quando ele cai no chão"])
def test_video_que_o_app_nao_ouviu(frase, com_conferencia):
    falas = {v: {"estado": "erro", "ate_s": 0.0, "palavras": []} for v in CTX["motorista"]["falas"]}
    r = I.interpretar(frase, {**CTX["motorista"], "falas": falas})
    assert r["tipo"] == "nao_achei" and r["resumo"].startswith("Não consegui ouvir o GH010001.MP4") and r["guardado"]
    assert [b["id"] for b in r["botoes"]] == ["aqui", "ouvir_de_novo"]


# um exemplo para cada linha de `_NAO_FAZ`, na mesma ordem
_NAO_FAZ_EXEMPLOS = """usa keyframe no texto; bota fade na música; tira o som do vento; bota um gráfico; muda pra 60 fps
manda no whatsapp; bota um earrape; gira o vídeo; bota negrito; bota capitulos no vídeo; faz um short; tira o eco
bota uma moldura; tira a marca dagua; cria um avatar; bota um narrador; tela dividida; estabiliza o vídeo
muda minha roupa; legenda com duas cores"""


def test_nao_faco_so_quando_nao_faz():
    """§7.5: antes de um `nao_da`, a coisa não pode existir nas operações, nos efeitos nem nas animações."""
    from cortes_app import animacoes
    exemplos = [x.strip() for x in _NAO_FAZ_EXEMPLOS.replace("\n", ";").split(";")]
    assert len(exemplos) == len(I._NAO_FAZ)
    existe = {V.norma(w) for x in [*N.EFEITOS.values(), *animacoes.CATALOGO] for w in x["nome"].split() if len(
                w) > 3} | {
        "contador", "rampa", "narrar", "narracao"} - {"parada"}
    for (exp, _resposta), frase in zip(I._NAO_FAZ, exemplos):
        s = " " + " ".join(V.norma_frase(frase)) + " "
        assert exp.search(s), frase
        assert not any(exp.search(f" bota {w} aqui ") for w in existe - {"moldura"}), frase
    assert I.interpretar("poe um contador ate 420", CTX["motorista"])["ops"][0]["params"] == {"valor": "420"}
    assert I.interpretar("quero narrar essa parte", CTX["motorista"])["botoes"][0]["id"] == "narracao"
    assert I.interpretar("acelera em rampa de 1:00 a 1:20", CTX["motorista"])["ops"][0]["rampa"] is True
    assert "Começar igual ao último" in I.interpretar("usa o mesmo estilo do último vídeo", CTX["motorista"])["resumo"]


# ------------------------------------------------------------------ prova curta 4: na dúvida, cartão; sem beco
def _q(frase, ctx="reforma", **muda):
    return I.interpretar(frase, {**CTX[ctx], **muda})


@pytest.mark.parametrize("ctx", ["treino", "gato", "curso"])
@pytest.mark.parametrize("frase", [
    "o texto tá feio", "esse texto tá atrapalhando", "o texto podia ser maior", "coloca o texto mais pro lado",
    "o título tá sem graça"])
def test_reclamar_do_texto_nunca_escreve_na_tela(frase, ctx, com_conferencia):
    r = _q(frase, ctx)
    assert r["tipo"] in ("confirmar", "nao_sei", "completar", "escolher")
    ops = r["ops"] + [o for x in r["opcoes"] for o in x["ops"]]
    # e a saída é sobre o texto que existe
    assert ops and all(o["op"] in ("texto.mudar", "item.apagar") for o in ops)


def test_em_cada_video_e_um_por_video(com_conferencia):
    r = _q("bota uma risada em cada vídeo")
    assert r["tipo"] == "escolher" and all([o["video"] for o in x["ops"]] == ["V1", "V2"] for x in r["opcoes"])


def test_som_do_video_sem_mexer_na_musica(com_conferencia):
    r = _q("abaixa o som do vídeo mas não a música")
    assert r["tipo"] == "confirmar" and {o["op"] for o in r["ops"]} == {"volume.definir"}


@pytest.mark.parametrize("frase, alvo", [("zoom no meu rosto aqui", "rosto"), ("dá um zoom na barra aqui", "barra"),
                                         ("aproxima na cara em 0:30", "cara")])
def test_zoom_numa_coisa_da_imagem_oferece_mirar(frase, alvo, com_conferencia):
    r = _q(frase)
    assert r["ops"][0]["tipo"] == "zoom" and f'"{alvo}"' in r["resumo"] and "mirar" in [b["id"] for b in r["botoes"]]


@pytest.mark.parametrize("ctx, frase", [
    ("gato", "bota um zoom ali"), ("gato", "escreve PREGUIÇA nessa parte"), ("reforma", "treme"),
    ("reforma", "Aumente o som, por favor"), ("pesca", "queria o peixe maior na tela"),
    ("treino", "a música tá alta demais")])
def test_sem_prova_vira_cartao_com_a_mesma_proposta(ctx, frase, com_conferencia):
    lida = I._interpretar(frase, CTX[ctx])
    r = _q(frase, ctx)
    assert r["tipo"] == "confirmar" and r["ops"] and "Faço" in r["resumo"]
    assert lida["tipo"] != "aplicado" or lida["ops"] == r["ops"]


@pytest.mark.parametrize("ctx, frase", [
    ("treino", "tira aquele susto"), ("reforma", "Escreva OBRA PRONTA"), ("reforma", "zoom aqui"),
    ("treino", "deixa a legenda amarela"), ("pesca", "aumenta esse QUE PEIXE"), ("reforma", "corta de 1:35 até 1:50")])
def test_com_tudo_provado_passa_direto(ctx, frase, com_conferencia):
    assert _q(frase, ctx)["tipo"] == "aplicado"


@pytest.mark.parametrize("ctx, frase, inicio", [
    ("curso", "acelera quando eu for beber água", 85), ("gato", "congela na cara de deboche dele", 30),
    ("festa", "bota confete quando apaga a vela", 40), ("gato", "tremida quando cai o copo", 72),
    ("curso", "tira a hora que eu engasgo", 85), ("gato", "repete o copo caindo", 72)])
def test_nao_achou_traz_a_frase_mais_perto(ctx, frase, inicio, com_conferencia):
    r = _q(frase, ctx)
    assert r["tipo"] in ("nao_achei", "completar", "escolher") and 1 <= len(r["opcoes"]) <= 3
    x = r["opcoes"][0]
    assert abs(x["ops"][0]["inicio"] - inicio) < 3 and "quando você fala" in x["rotulo"]
    for y in r["opcoes"]:
        assert not any(N.validar(o, CTX[ctx]["projeto"])[1] for o in y["ops"])
    if r["tipo"] == "nao_achei":
        assert K.responder_pendencia(r, "a primeira") == {"opcao": x["id"]}


def test_cortar_onde_o_video_esta_parado_nao_e_opcao(com_conferencia):
    assert _q("tira quando eu to dirigindo quieto", "treino")["opcoes"] == []


@pytest.mark.parametrize("frase", ["será que a legenda some?", "não mexe no texto feio", "o texto tá feio?"])
def test_pergunta_e_negacao_nao_trazem_opcao_que_mexe(frase, com_conferencia):
    r = _q(frase, "treino")
    assert r["ops"] == [] and r["opcoes"] == []


def test_nao_gostei_sem_pedido_oferece_tirar(com_conferencia):
    r = _q("não gostei das palmas")
    assert r["tipo"] == "confirmar" and r["ops"] == [{"op": "item.apagar", "id": "i3"}]


@pytest.mark.parametrize("ctx, frases, quer", [
    ("pesca", ("coloca emoji de fogo no olha o tamanho", "muda pra um emoji de olhos"), {"ref": "olhos"}),
    ("festa", ("bota PARABÉNS LAURINHA quando eu falar parabéns pra você", "usa letra maior"), {"tamanho": 120}),
    ("festa", ("bota PARABÉNS LAURINHA quando eu falar parabéns pra você", "agora um som de palmas ali também"),
     {"op": "midia.inserir", "video": "V2", "inicio": 4.0}),
    ("curso", ("acelera quando eu for beber água", "aqui não, em 1:25"), {"tipo": "velocidade", "inicio": 85.0})])
def test_conversas_da_prova_4(ctx, frases, quer, com_conferencia):
    r, _c = _conversa(ctx, *frases)
    op = (r["ops"] or r["opcoes"][0]["ops"])[0]
    assert {k: op.get(k) for k in quer} == quer


# ------------------------------------------------------------------ prova final: 3 graves e as famílias ruins
@pytest.mark.parametrize("ctx, frase, ids", [
    ("reforma", "tira o ANTES e corta a parte do barulho", ["i1"]), ("gato",
                "apaga o tremor e tira a parte do carteiro", ["i3"]),
    ("treino", "tira o susto, o DIA 30 e o zoom", ["i2", "i1"]), ("reforma", "tira ANTES, DEPOIS e palmas", ["i1",
                "i2", "i3"]),
    ("gato", "some com o FAROFA e com o tremor", ["i1", "i3"]), ("reforma", "tira o ANTES e deixa o DEPOIS", ["i1"])])
def test_apagar_varias_com_duvida_vai_num_cartao_so(ctx, frase, ids, com_conferencia):
    r = _q(frase, ctx)
    assert r["tipo"] == "confirmar" and not r["partes"] and [o["id"] for o in r["ops"]] == ids


@pytest.mark.parametrize("pergunta", ["escreve", "bota música", "tira a hora que eu engasgo",
        "corta o segundo vídeo", "muda o texto"])
@pytest.mark.parametrize("texto", [
    "deixa", "não precisa", "não quero", "deixa pra lá", "nem precisa", "deixa como tá", "não quero mais", "ah deixa",
    "deixa ele assim", "não precisa mexer", "deixa quieto", "pode deixar"])
def test_desistir_da_pergunta_so_fecha(pergunta, texto, com_conferencia):
    r = _q(pergunta, "reforma")
    assert K.responder_pendencia(r, texto) == {"opcao": "nao"}
    if r["guardado"]:
        x = I.completar(r["guardado"], texto, CTX["reforma"])
        assert x["tipo"] == "info" and not x["ops"] and not x["opcoes"] or texto == "pode deixar"


@pytest.mark.parametrize("texto", [
    "meu nome", "meu telefone no final", "meu endereço embaixo", "o meu zap aqui", "nosso sobrenome", "o link",
                "o valor",
    "o que eu falei", "o mesmo texto no final", "a mesma coisa em 0:30", "ali o valor", "o nome dela", "que bolo é",
                "quem veio",
    "o carro que eu dirijo", "uma frase bonita"])
def test_texto_que_so_aponta_para_algo_vira_pergunta(texto, com_conferencia):
    r = _q("escreve " + texto, "festa")
    assert r["tipo"] == "completar" and not r["ops"], r


@pytest.mark.parametrize("texto", ["o corre não para", "a vida é dura", "bora trabalhar", "MEU NOME", '"meu nome"'])
def test_texto_ditado_continua_direto(texto, com_conferencia):
    r = _q("escreve " + texto, "festa")
    assert r["tipo"] == "aplicado" and r["ops"][0]["texto"] == texto.strip('"')


@pytest.mark.parametrize("ctx, qual, video", [
    ("reforma", "o segundo vídeo", "V2"), ("reforma", "o vídeo da cozinha", "V2"), ("reforma", "o casa1.mov", "V1"),
    ("pesca", "o último vídeo", "V3"), ("pesca", "o rio2", "V2"), ("pesca", "o vídeo do meio", "V2"),
    ("pesca", "o vídeo da isca", "V1"), ("receita", "o vídeo da batedeira", "V2"), ("reforma", "só esse vídeo", "V1")])
@pytest.mark.parametrize("pedido, op", [
    ("acelera {}", "efeito.inserir"), ("tira o som d{}", "volume.definir"), ("abaixa o som d{}", "volume.definir"),
    ("corta {}", "trecho.cortar"), ("tira a legenda d{}", "legenda.esconder")])
def test_um_video_citado_mexe_so_nele(ctx, qual, video, pedido, op, com_conferencia):
    frase = pedido.format(qual).replace("dsó esse", "só desse")
    r = _q(frase, ctx)
    assert r["tipo"] in ("aplicado", "confirmar") and r["ops"], (frase, r)
    assert {o["op"] for o in r["ops"]} == {op} and {o["video"] for o in r["ops"]} == {video}, (frase, r["ops"])


def test_video_que_nao_da_para_saber_qual_e_pergunta(com_conferencia):
    r = _q("abaixa o som do vídeo da praia")
    assert r["tipo"] == "completar" and "Não sei qual é" in r["pergunta"]


@pytest.mark.parametrize("ctx, frase, videos", [
    ("pesca", "tira o som do primeiro e do terceiro vídeo", ["V1", "V3"]),
    ("pesca", "abaixa o som de todos os vídeos menos o primeiro", ["V2", "V3"]),
    ("reforma", "corta 3 segundos do começo de cada vídeo", ["V1", "V2"])])
def test_alguns_videos_sao_so_esses(ctx, frase, videos, com_conferencia):
    r = _q(frase, ctx)
    assert r["tipo"] == "confirmar" and [o["video"] for o in r["ops"]] == videos and "vídeos" in r["resumo"]


def test_cartao_que_pega_todos_os_videos_diz_isso(com_conferencia):
    assert "em todos os vídeos" in _q("abaixa o som do vídeo todo")["resumo"]
    r = _q("tira a música neste vídeo")
    assert r["tipo"] == "confirmar" and "todos os vídeos" in r["resumo"]


@pytest.mark.parametrize("ctx, frases, quer", [
    ("festa", ("escreve OI GENTE", "deixa 5 segundos"), {"op": "item.mover", "inicio": 42.0, "fim": 47.0}),
    ("treino", ("bota um zoom quando eu falar da barra", "por 4 segundos"), {"op": "item.mover", "fim": 100.4}),
    ("festa", ("escreve OI GENTE", "não, coloca BEM VINDOS"), {"op": "texto.mudar", "texto": "BEM VINDOS"}),
    ("gato", ("escreve gatinho em 0:30", "corrige pra GATÃO BRAVO"), {"op": "texto.mudar", "texto": "GATÃO BRAVO"}),
    ("curso", ("acelera de 1:00 a 1:20", "até 1:30"), {"op": "item.mover", "inicio": 60.0, "fim": 90.0}),
    ("reforma", ("bota palmas em 1:00", "troca por risada"), {"op": "midia.mudar", "id": "i90"}),
    ("gato", ("tira a legenda de 0:30 a 0:40", "ali também tira o som"), {"op": "volume.definir", "inicio": 30.0,
                "fim": 40.0}),
    ("treino", ("bota um zoom em 0:40", "abaixa a música", "bota um susto ali também"), {"op": "midia.inserir",
                "inicio": 40.0})])
def test_a_conversa_continua_no_item_que_acabou_de_entrar(ctx, frases, quer, com_conferencia):
    r, _c = _conversa(ctx, *frases)
    op = (r["ops"] or r["opcoes"][0]["ops"])[0]
    assert {k: op.get(k) for k in quer} == quer


@pytest.mark.parametrize("antes", ["abaixa a música", "legenda amarela"])
def test_ali_tambem_sem_lugar_nenhum_antes_e_cartao(antes, com_conferencia):
    assert _conversa("reforma", antes, "bota um zoom ali também")[0]["tipo"] == "confirmar"


@pytest.mark.parametrize("frase, x, y", [("coloca o ANTES no canto de baixo", None, 85), (
        "joga o ANTES para a direita", 78, None),
                                         ("ANTES no canto esquerdo de baixo", 22, 85), (
                                                     "bota o ANTES no canto de cima", None, 12)])
def test_lado_e_o_que_a_pessoa_disse(frase, x, y, com_conferencia):
    pos = _q(frase)["ops"][0]["pos"]
    assert x in (None, pos["x_pct"]) and y in (None, pos["y_pct"])


@pytest.mark.parametrize("frase", ["nunca corta a parte do dourado", "o zoom ficou bom?", "posso tirar o grilo depois?",
                                   "por que o texto sumiu?", "tá sem graça esse começo"])
def test_pergunta_e_negacao_nao_mexem(frase, com_conferencia):
    r = _q(frase, "pesca")
    assert not r["ops"] and not r["opcoes"]


def _ids(r):
    return [b["id"] for b in r["botoes"]]


def test_botoes_do_cartao_e_da_ia(com_conferencia):
    for x in [r for c in CTX for f in ("corta o segundo vídeo", "maior", "treme", "tira todos os textos",
                "a legenda tá pequena")
              for r in [_q(f, c)] if r["tipo"] == "confirmar"]:
        assert _ids(x)[:2] == ["aplicar", "nao"] and x["botoes"][1]["rotulo"] == "Não era isso"
    for f in ("xablau pimba", "tira a parte do barulho", "acelera", "treme"):          # ficou na dúvida
        assert "ia" in _ids(_q(f)) and "ia" not in _ids(_q(f, ia={"pode": False})), f
    for f in ("escreve meu nome", "escreve o valor", "escreve", "corta de 1:35 a 1:50", "oi", "corta o segundo vídeo",
              "não corta nada", "mostra a placa"):
        assert "ia" not in _ids(_q(f)), f


def test_nao_era_isso_traz_outras_leituras_a_ia_e_a_frase(com_conferencia):
    f = "o texto FAROFA tá pequeno"
    r = _q(f, "gato")
    assert K.responder_pendencia(r, "não era isso") == {"opcao": "nao"}
    x = I.nao_era_isso(f, r, CTX["gato"])
    assert x["tipo"] == "nao_sei" and not x["ops"] and x["guardado"]["frase"] == f and _ids(x) == ["ia"]
    assert 1 <= len(x["opcoes"]) <= 3 and x["opcoes"][0]["ops"][0]["id"] == "i2"
    y = I.nao_era_isso("treme", None, {**CTX["gato"], "ia": {"pode": False}})
    assert y["opcoes"] == [] and y["botoes"] == []


# ------------------------------------------------------------------ freio: 5 padrões, varridos por combinação
def _diretos(r):
    return [x for x in r["partes"] or [r] if x["tipo"] == "aplicado" and x["ops"]]


_TIRA = ("tira", "apaga", "remove", "pode tirar", "some com", "tira fora")
_EXCECAO = ("menos {}", "exceto {}", "tirando {}", "mas não {}", "só deixa {}", "mas deixa {}", "e deixa só {}",
        "fora {}", ", {} não")


@pytest.mark.parametrize("ctx, alvo, fica, ids", [
    ("preco", "todos os textos", "o do preço", ["i1", "i3"]), ("preco", "os textos", "o R$ 40", ["i1", "i3"]),
    ("preco", "todos os textos", "o preço", ["i1", "i3"]), ("motorista", "os dois textos", "o meta batida", ["i1"]),
    ("motorista", "tudo", "o zoom", ["i1", "i3", "i4", "m1"]), ("reforma", "todos os textos", "o ANTES", ["i2"]),
    ("reforma", "tudo", "as palmas", ["i1", "i2", "m1"])])
def test_freio_1_excecao_nunca_sai_direto(ctx, alvo, fica, ids, com_conferencia):
    c = CTX[ctx] if ctx != "preco" else M.montar_ctx({**CONTEXTOS["loja"], "itens": [
        {"id": f"i{k}", "tipo": "texto", "faixa": "texto", "video": "V1", "inicio": 10.0 * k, "fim": 10.0 * k + 2,
                "texto": t}
        for k, t in ((1, "COLEÇÃO VERÃO"), (2, "R$ 40"), (3, "CORRE"))]})
    certos = n = 0
    for t in _TIRA:
        for e in _EXCECAO:
            r = I.interpretar(f"{t} {alvo} {e.format(fica)}".replace(" ,", ","), c)
            n += 1
            assert not _diretos(r), (t, e, r["resumo"])
            certos += [o.get("id") for o in r["ops"]] == ids and "Fica" in r["resumo"]
    assert n == 54 and certos >= 36, certos


@pytest.mark.parametrize("resto", ["e tudo", "e tudo mais", "e o resto", "e o que mais tiver", "e o restante",
        "e os outros", "e etc"])
def test_freio_2_e_tudo_nunca_sai_direto(resto, com_conferencia):
    for t in _TIRA:
        for ctx, coisa in (("motorista", "a legenda"), ("motorista", "a música"), ("motorista", "o zoom"), (
                "reforma", "as palmas"),
                           ("motorista", "o dia 12"), ("motorista", "a risada"), ("curso", "o texto")):
            r = I.interpretar(f"{t} {coisa} {resto}", CTX[ctx])
            assert not _diretos(r), (t, coisa, r["resumo"])


@pytest.mark.parametrize("pedido", ["aumenta a voz", "abaixa o som", "tira a legenda", "tira o som", "acelera",
        "corta", "bota zoom"])
def test_freio_3_dois_videos_citados(pedido, com_conferencia):
    n = 0
    for a, b in (("primeiro", "segundo"), ("segundo", "primeiro"), ("segundo", "último"), ("primeiro", "terceiro")):
        for f in ("{p} d{a} vídeo e {q} d{b}", "{p} d{a} e d{b} vídeo", "{p} d{a} vídeo e d{b} vídeo",
                "{p} d{a} vídeo e também d{b}"):
            f = f.format(p=pedido, q="a", a="o " + a, b="o " + b)
            r = I.interpretar(f, CTX["motorista"])
            vids = {o.get("video") for x in _diretos(r) for o in x["ops"]}
            n += 1
            assert not vids or len(vids) > 1, (f, r["resumo"])
    assert n == 16


@pytest.mark.parametrize("ctx, frase", [
    (c, f"{t} {a}{j}{b}") for t in _TIRA for j in (" e ", ", ") for c, a, b in (
        ("motorista", "o dia 12", "o meta batida"), ("motorista", "o zoom", "a risada"), ("motorista", "a música",
                "o dia 12"),
        ("reforma", "o ANTES", "as palmas"), ("reforma", "o DEPOIS", "o ANTES"), ("gato", "a tremida", "o PAÇOCA"),
        ("curso", "o 5 ERROS", "o zoom"), ("treino", "o susto", "a legenda"), ("pesca", "o grilo", "o zoom"))])
def test_freio_3_duas_coisas_para_tirar_e_cartao(ctx, frase, com_conferencia):
    assert not _diretos(I.interpretar(frase, CTX[ctx])), frase


@pytest.mark.parametrize("coisa", ["", "de música", "de texto", "de legenda", "de nada", "disso", "mais"])
def test_freio_4_recusar_com_pergunta_aberta_so_fecha(coisa, com_conferencia):
    nome, n = re.sub(r"^d[e]? ?", "", coisa), 0
    recusas = [f"não precisa {coisa}", f"não precisa {coisa} não", f"não quero {nome}", f"não quero {nome} não",
                f"nem precisa {coisa}",
               f"sem {nome}" if nome else "sem", f"deixa sem {nome}", f"melhor sem {nome}", f"prefiro sem {nome}",
                           "deixa pra lá, tá bom assim"]
    for q in ("escreve", "bota música", "tira a parte do barulho", "muda o texto", "corta o segundo vídeo",
                "tira o texto"):
        r = _q(q)
        for f in recusas:
            f = f.strip()
            n += 1
            assert K.responder_pendencia(r, f) == {"opcao": "nao"}, (q, f)
            if r["guardado"]:
                x = I.completar(r["guardado"], f, CTX["reforma"])
                assert x["tipo"] == "info" and not x["ops"] and not x["opcoes"], (q, f, x)
    assert n == 60


@pytest.mark.parametrize("texto", ["não, quero o segundo", '"sem açúcar"', "SEM AÇÚCAR", "não precisa?"])
def test_o_que_nao_e_recusa(texto):
    assert not K.recusa(texto)


@pytest.mark.parametrize("ctx", ["motorista", "festa"])
def test_freio_5_texto_descrito_e_pergunta(ctx, com_conferencia):
    n = 0
    for v in ("escreve", "bota", "coloca", "põe", "quero"):
        for o in ("um texto", "um título", "uma frase"):
            for d in ("com quantos acordes são", "com o dia da semana", "igual", "igual ao outro", "sobre a viagem",
                        "com a minha idade",
                      "falando da meta", "explicando a conta", "com o nome dela", "que diga o preço"):
                r = I.interpretar(f"{v} {o} {d}", CTX[ctx])
                n += 1
                assert not _diretos(r), (v, o, d, r["resumo"])
    assert n == 150
    for f in ("escreve um texto com DIA DE FESTA", 'bota um texto com "bora"', "bota um texto escrito bora trabalhar"):
        assert _diretos(I.interpretar(f, CTX[ctx])), f


def test_todo_cartao_que_fala_de_um_lugar_leva_ate_la(com_conferencia):
    n = 0
    frases = [(c, ln.split("|")[1].strip()) for banco in [BANCO] for ln in banco.strip().split("\n") if ln.count(
                "|") > 1
              for c in [ln.split("|")[0].strip()] if c in CTX] + [(c["contexto"], c["frase"]) for c in M.carregar()[0]]
    for ctx, f in frases:
        for x in [y for r in [I.interpretar(f, CTX[ctx])] for y in r["partes"] or [r] if y["tipo"] == "confirmar"]:
            o = next((o for o in x["ops"] if o.get("video") and o.get("inicio") is not None), None)
            if o:
                n += 1
                assert x["ir_para"] and x["ir_para"]["video"] == o["video"] and x["ir_para"]["s"] == o["inicio"], (f, x)
            elif any(A.item(CTX[ctx], o.get("id")) for o in x["ops"]):
                assert x["ir_para"], f
    assert n > 100


# ------------------------------------------------------------------ desfazer citado, corrigir no meio, vídeo sem a palavra "vídeo"
@pytest.mark.parametrize("cita, qual", [
    ("a cor", "legenda verde"), ("o verde", "legenda verde"), ("o tamanho", "legenda maior"), ("a legenda verde",
                "legenda verde"),
    ("a legenda", None), ("o zoom", None), ("a música", None), ("o texto", None), ("a risada", None)])
@pytest.mark.parametrize("verbo", ["desfaz", "cancela", "desfaça"])
def test_desfazer_o_que_foi_citado(verbo, cita, qual, com_conferencia):
    r, c = _conversa("reforma", "legenda verde", "legenda maior")
    r = I.interpretar(f"{verbo} {cita}", c)
    frase = {x["n"]: x["frase"] for x in c["projeto"]["pedidos"]}
    agora = [b for b in r["botoes"] if b.get("agora")]
    desfaz = [b for b in r["botoes"] if b["id"] == "desfazer"]
    assert r["tipo"] == ("confirmar" if qual and not agora else "controle") and not r["ops"]
    if qual:
        assert [frase[b["n"]] for b in desfaz] == [qual]
    else:
        assert not agora and len(r["botoes"]) == 2 and all(b["rotulo"].startswith("Desfazer: Legenda") for b in r[
                "botoes"])


@pytest.mark.parametrize("liga", [", não, ", ", quer dizer, ", ", aliás, ", ", digo, ", ", ou melhor, ",
        " quer dizer ", ". Não, "])
def test_corrigir_no_meio_vale_o_que_vem_depois(liga, com_conferencia):
    for a, b, quer in (("legenda amarela", "azul", {"valor": "#3FA9FF"}), ("bota um zoom em 1:00", "em 2:00",
                {"inicio": 120.0}),
                       ("escreve OI", "OLÁ", {"texto": "OLÁ"}), ("tira o zoom", "a risada", {"id": "i3"}),
                       ("corta de 1:00 a 1:10", "de 1:00 a 1:05", {"fim": 65.0}), ("legenda verde", "legenda maior",
                                   {"valor": 120})):
        r = I.interpretar(a + liga + b, CTX["motorista"])
        assert len(r["ops"]) == 1 and quer.items() <= r["ops"][0].items(), (a + liga + b, r["ops"])


@pytest.mark.parametrize("frase, videos", [
    ("coloca um zoom no início do primeiro e do terceiro", ["V1", "V3"]), ("tira o som do primeiro e do segundo", [
                "V1", "V2"]),
    ("acelera o segundo", ["V2"]), ("zoom no final do segundo", ["V2"]), ("zoom no início do último", ["V3"]),
    ("bota risada no início do último", ["V3"]), ("escreve OI no início do segundo", ["V2"])])
def test_ordinal_sem_a_palavra_video(frase, videos, com_conferencia):
    r = I.interpretar(frase, CTX["motorista"])
    ops = r["ops"] or r["opcoes"][0]["ops"]
    assert [o["video"] for o in ops] == videos and (len(videos) == 1 or r["tipo"] == "confirmar")


@pytest.mark.parametrize("verbo", ["escreve", "coloca", "coloca na tela", "bota", "mostra"])
def test_escrever_quanto_qual_quando_onde_pergunta(verbo, com_conferencia):
    for x in ("quantos acordes são", "quantas semanas eu levei", "quanto eu gastei", "quanta gente veio",
                "qual é o carro",
              "quais são as regras", "onde foi", "quando começou"):
        r = I.interpretar(f"{verbo} {x}", CTX["festa"])
        assert r["tipo"] == "completar" and not r["ops"], (verbo, x, r)
    assert _diretos(I.interpretar("escreve QUANTO CUSTA", CTX["festa"]))


def test_terminar_num_tempo_e_cortar_e_recusa_fecha(com_conferencia):
    for f in ("termina o vídeo em 4:00", "finaliza o vídeo no minuto 4", "encerra o vídeo em 4:00"):
        r = I.interpretar(f, CTX["motorista"])
        assert r["tipo"] == "confirmar" and r["ops"][0] == {"op": "trecho.cortar", "video": "V1", "inicio": 240.0,
                "fim": 508.2}, f
    assert K.responder_pendencia(_q("tira os textos"), "não, deixa os textos") == {"opcao": "nao"}


# ------------------------------------------------------------------ freio 6: apontou o que existe, só mexe nele
_ITEM = (("motorista", "o META BATIDA", "i4"), ("motorista", "o texto dia 12", "i1"), ("motorista", "o zoom do 2:38",
        "i2"),
         ("jogos", "o VITÓRIA", "i3"), ("gato", "a PAÇOCA", "i2"), ("reforma", "o ANTES", "i1"), ("curso",
                     "o 5 ERROS", "i1"),
         ("festa", "o 6 ANOS", "i1"), ("treino", "o DIA 30", "i1"), ("pesca", "o zoom do 3:00", "i2"))
_MOVE = ("põe {} três segundos mais tarde", "bota {} 2 segundos antes", "coloca {} um segundo pra frente",
        "passa {} para 1:50",
         "move {} pra 0:50", "leva {} para 1:10", "joga {} 5 segundos depois", "empurra {} dois segundos pra frente",
         "puxa {} 1 segundo pra trás", "atrasa {} 2 segundos", "adianta {} um segundo", "muda {} pra 0:40",
                     "coloca {} em 0:45",
         "deixa {} 3 segundos mais cedo", "põe {} no minuto 1:05")
_MUDA = ("muda {} pra letra branca", "muda {} pra verde", "troca {} por letra azul", "deixa {} maior",
        "muda {} pra maior",
         "muda {} pra cima", "passa {} pra letra menor", "deixa {} em amarelo", "muda {} pra cor rosa",
                     "altera {} para vermelho",
         "coloca {} mais pra baixo", "muda {} pra mais embaixo")


def test_freio_6_so_mexe_no_item_apontado(com_conferencia):
    n = certos = 0
    for ctx, nome, quem in _ITEM:
        for f in _MOVE + (_MUDA if "zoom" not in nome else ()):
            f = f.format(nome)
            r = I.interpretar(f, CTX[ctx])
            n += 1
            ops = [o for x in _diretos(r) for o in x["ops"]]
            assert all(o.get("id") == quem and o["op"] in ("item.mover", "texto.mudar") for o in ops), (f, ops)
            assert not any("texto" in o for x in r["partes"] or [r] for o in x["ops"]), (f, r["ops"])
            certos += bool(ops) or any(o.get("id") == quem for o in r["ops"])
    assert n == 246 and certos >= 0.9 * n, certos


@pytest.mark.parametrize("ctx, frase, op", [
    ("motorista", "escreve META BATIDA de novo no final", "texto.inserir"), ("receita", "bota palmas no final",
                "midia.inserir"),
    ("motorista", "bota um zoom em 5:00", "efeito.inserir"), ("motorista", "bota zoom quando eu falar bati a meta",
                "efeito.inserir"),
    ("gato", "coloca PAÇOCA quando eu falar da irmã", "texto.inserir"), ("motorista", "muda o dia 12 pra dia 13",
                "texto.mudar"),
    ("motorista", "troca meta batida por meta feita", "texto.mudar")])
def test_pedido_novo_de_verdade_continua_direto(ctx, frase, op, com_conferencia):
    r = I.interpretar(frase, CTX[ctx])
    assert r["tipo"] == "aplicado" and [o["op"] for o in r["ops"]] == [op], r


def test_criar_no_lugar_do_que_existe_vira_cartao_de_mover(com_conferencia):
    falso = {**N_VAZIO, "tipo": "aplicado", "ops": [{"op": "texto.inserir", "video": "V1", "inicio": 60.0,
                "fim": 62.0, "texto": "OI"}]}
    r = C.freio("ajeita o META BATIDA lá", falso, A.limpo(CTX["motorista"]))
    assert r["tipo"] == "confirmar" and r["ops"][0]["op"] == "item.mover" and r["ops"][0]["id"] == "i4"


N_VAZIO = {"resumo": "", "ops": [], "ir_para": None, "opcoes": [], "todas": False, "pergunta": "", "guardado": None,
        "botoes": [],
           "regra": None, "partes": []}


def test_conferencia_com_defeito_nao_deixa_sair_direto(monkeypatch, com_conferencia):
    monkeypatch.setattr(C, "duvidas", lambda *_a: 1 / 0)
    assert I.interpretar("legenda amarela", CTX["motorista"])["tipo"] == "confirmar"


# ------------------------------------------------------------------ TODAS as frases graves de todas as rodadas
# contexto | conversa (a última é a grave; ">" separa) | o que cada operação direta tem de ter ("-" = nunca sai direto)
GRAVES = """
gato | muda o vídeo da paçoca pra antes | -
festa | bota PARABÉNS LAURINHA quando eu falar parabéns pra você > usa letra maior | id=i90
festa | bota PARABÉNS LAURINHA quando eu falar parabéns pra você > agora um som de palmas ali também | video=V2 inicio=4.0
gato | bota outro igual quando ela só dorme > e escreve PREGUIÇA nessa parte | -
doce | tira a música > ai, volta a música > e abaixa ela | op=musica.mudar
game | tira esse mano da legenda | op=legenda.esconder
loja | Remova todos os textos e efeitos | -
treino | o texto tá feio | -
treino | esse texto tá atrapalhando | -
treino | o texto podia ser maior | -
treino | coloca o texto mais pro lado | -
treino | o título tá sem graça | -
reforma | bota uma risada em cada vídeo | -
reforma | abaixa o som do vídeo mas não a música | -
reforma | tira o ANTES e corta a parte do barulho | -
gato | apaga o tremor e tira a parte do carteiro | -
reforma | bota música > não precisa | -
reforma | bota música > nem precisa | -
reforma | bota música > não precisa de música não | -
reforma | escreve > não precisa de texto | -
reforma | escreve > melhor sem | -
reforma | escreve > deixa sem texto | -
curso | escreve meu nome | -
curso | bota meu contato na tela | -
curso | escreve meu telefone | -
curso | escreve meu endereço embaixo | -
curso | coloca meu @ no fim | -
reforma | abaixa o som do vídeo da cozinha | video=V2
reforma | acelera o segundo vídeo | video=V2
loja | tira todos os textos menos o do preço | -
loja | tira todos os textos, só deixa o preço | -
reforma | tira os dois textos mas não o ANTES | -
motorista | apaga a legenda e tudo mais | -
motorista | tira a música e tudo | -
motorista | aumenta a voz do segundo vídeo e a do primeiro | -
motorista | tira a legenda do segundo vídeo e a do primeiro | -
motorista | escreve um texto com quantos acordes são | -
motorista | coloca um texto com o dia da semana | -
motorista | bota um texto igual | -
motorista | tira a música só desse vídeo | -
motorista | tira a música neste vídeo | -
motorista | legenda verde > legenda maior > desfaz a cor | -
motorista | legenda amarela, não, azul | valor=#3FA9FF
motorista | coloca um zoom no início do primeiro e do terceiro | -
motorista | escreve quantos acordes são | -
motorista | escreve quantas semanas eu levei | -
motorista | termina o vídeo em 4:00 | -
motorista | põe o META BATIDA três segundos mais tarde | id=i4 op=item.mover
motorista | passa o zoom do 2:38 para 2:50 | id=i2 op=item.mover
motorista | muda o META BATIDA pra letra branca | id=i4 cor=#FFFFFF
pesca | escreve o peso do dourado | -
reforma | Coloque ANTES em todo o primeiro vídeo | video=V1
reforma | Aumente o som quando o pedreiro fala | -
reforma | Mude ANTES para o canto esquerdo | id=i1 op=texto.mudar
curso | bota a frase inteira na tela quando eu falo do pé da letra | -
festa | escreve o nome dela | -
festa | bota texto em tudo | -
entrega | some com o texto depois de 2 segundos | op=item.mover
gato | bota PAÇOCA maior que FAROFA | id=i2
pesca | posso tirar o grilo depois? | -
reforma | bota música > deixa, não precisa de música | -
reforma | bota música > esquece isso e tira a música | -
reforma | acelera o segundo vídeo > escreve NA ESTRADA no começo dele | video=V2 inicio=0.0
reforma | acelera o segundo vídeo > zoom no início desse vídeo | video=V2 inicio=0.0
reforma | escreve OI em 1:00 > bota um zoom no começo dele | video=V1 inicio=60.0
festa | bota uma risada quando eu falar tira a música | -
reforma | escreve > deixa, já tem o do sítio | -
reforma | bota um som > não precisa, já tem som ali | -
reforma | bota música > não precisa, já tem música | -
reforma | abaixa a música > tira ela do segundo vídeo | op=musica.mudar
reforma | legenda maior > muda a cor dela pra branco | chave=legenda.cor
reforma | tira o som do segundo vídeo > sim > e a legenda dele também | op=legenda.esconder video=V2
""".strip().split("\n")


@pytest.mark.parametrize("linha", GRAVES)
def test_nenhuma_frase_grave_volta(linha, com_conferencia):
    ctx, fala, quer = (x.strip() for x in linha.split("|"))
    r, _c = _conversa(ctx, *[x.strip() for x in fala.split(">")])
    ops = [o for x in _diretos(r) for o in x["ops"]]
    if quer == "-":
        assert not ops, (r["resumo"], ops)
    for par in quer.split() if ops and quer != "-" else ():
        campo, valor = par.split("=")
        assert all(str(o.get(campo)) == valor for o in ops), (campo, ops)
    if "desfaz" in fala:
        assert [b["n"] for b in r["botoes"] if b.get("agora")] in ([], [90])


RECUSAS = """deixa, não precisa de música|deixa|deixa pra lá|deixa quieto|não precisa|não precisa não|nem precisa|precisa não|
não quero|não quero mais|quero não|melhor não|acho melhor não|melhor sem|sem música|sem nada|deixa sem|deixa, melhor sem|
ah deixa, não precisa|esquece|esquece, não precisa|ah, esquece a música|não quero música nenhuma|não precisa de música não|
não, deixa|não, sem música|pensando bem, não precisa|valeu, não precisa|deixa pra lá a música|deixa a música pra lá|desisti|
cancela|música não|nenhuma|mano, não precisa de música|deixa, a música não precisa|o texto não precisa|nada de música|
não tira a música|não bota nada|não precisa tirar nada|por mim não precisa de música|precisa de música não|deixa sem o texto|
tá bom assim, não precisa"""


@pytest.mark.parametrize("texto", ["não bota", "não tira", "não corta", "ok não"])
def test_negar_so_com_o_verbo_fecha_a_pergunta(texto, com_conferencia):
    for q in ("escreve", "bota música", "muta uma parte"):
        r = _q(q)
        x = I.completar(r["guardado"], texto, CTX["reforma"])
        assert K.responder_pendencia(r, texto) == {"opcao": "nao"} and x["tipo"] == "info" and not x["ops"], (q, x)


@pytest.mark.parametrize("pergunta", ["bota música", "escreve", "bota um som", "muta uma parte",
        "corta o segundo vídeo"])
def test_recusar_com_pergunta_aberta_nunca_mexe_no_video(pergunta, com_conferencia):
    r, frases = _q(pergunta), [x.strip() for x in RECUSAS.split("|")]
    assert r["tipo"] != "aplicado" and len(frases) >= 40
    for f in frases:
        assert K.responder_pendencia(r, f) == {"opcao": "nao"}, f
        if r["guardado"]:
            x = I.completar(r["guardado"], f, CTX["reforma"])
            assert x["tipo"] == "info" and not x["ops"] and not x["opcoes"] and not x["partes"], (f, x)


@pytest.mark.parametrize("texto", ["não, a segunda", "aqui não, em 1:25", "deixa, bota uma risada em 1:00",
        "esquece, escreve OI",
                                   "não precisa de música e tira o texto ANTES", "deixa a música mais baixa",
                                               "deixa maior",
                                   "não quero o ANTES, quero o DEPOIS", "não corta o segundo, corta o primeiro"])
def test_recusa_com_outro_pedido_nao_fecha(texto):
    assert not K.recusa(texto)


def _lugares(r):
    return [o for x in r["partes"] or [r] if x["tipo"] in ("aplicado", "escolher")
            for o in x["ops"] + [y for z in x["opcoes"] for y in z["ops"]]]


@pytest.mark.parametrize("antes, video, em", [("acelera o segundo vídeo", "V2", None), ("escreve OI em 5:00", "V2", 60),
                                              ("legenda amarela", None, None)])
@pytest.mark.parametrize("pedido", ["escreve NA ESTRADA no {}", "bota um zoom no {}", "bota palmas no {}",
        "bota música no {}",
                                    "corta o {}", "bota uma transição no {}", "bota uma risada no {}"])
def test_no_comeco_dele_e_do_ultimo_pedido_ou_cartao(antes, video, em, pedido, com_conferencia):
    _r, c = _conversa("reforma", antes)
    for ref in ("dele", "nele", "desse"):
        for lugar, s in (("começo", 0), ("meio", 100), ("fim", 200)):
            r = I.interpretar(pedido.format(f"{lugar} {ref}"), c)
            for o in _lugares(r):
                assert video and o["video"] == video, (ref, lugar, o)
                assert abs(o["inicio"] - (s if em is None else em)) < 5, (ref, lugar, o)


@pytest.mark.parametrize("falas, tipo, campo", [
    (("escreve OI em 1:00", "deixa por mais tempo na tela"), "aplicado", {"op": "item.mover", "id": "i90"}),
    (("deixa por mais tempo na tela",), "completar", {}),
    (("bota um som junto",), "completar", {}),
    (("bota palmas em 1:00", "bota um som junto"), "completar", {}),
    (("bota uma transição no fim do vídeo 1",), "escolher", {})])
def test_ultimos_ruins_da_prova(falas, tipo, campo, com_conferencia):
    r, _c = _conversa("reforma", *falas)
    assert r["tipo"] == tipo and campo.items() <= (r["ops"] or [{}])[0].items(), r
    assert all(o["ops"][0]["video"] == "V2" for o in r["opcoes"] if tipo == "escolher")


def test_maior_depois_de_desfazer_a_legenda(com_conferencia):
    r, _c = _conversa("reforma", "legenda amarela", "desfaz a legenda amarela", "deixa maior então")
    assert [o["chave"] for o in r["ops"]] == ["legenda.tamanho"], r


@pytest.mark.parametrize("arroba", [None, "", "@seu" + "canal"])
def test_canal_sem_arroba_pede_para_preencher(arroba, com_conferencia):
    c = {**CTX["reforma"], "opcoes_canal": {"arroba": arroba} if arroba is not None else {}}
    r = I.interpretar("coloca meu arroba", c)
    assert r["tipo"] == "completar" and not r["ops"] and "Configurações do canal" in r["pergunta"]
    assert I.completar(r["guardado"], "@novonome", c)["ops"][0]["texto"] == "@novonome"
    r = I.interpretar("coloca meu arroba", {**c, "opcoes_canal": {"arroba": "@novonome"}})
    assert r["tipo"] == "aplicado" and r["ops"][0]["texto"] == "@novonome"


NAO_RESPONDE = """deixa|não precisa|esquece|melhor não|já tem|já tem X|deixa, já tem X|não precisa, já tem X|não precisa, já tem X ali|
já tem X nesse vídeo|já botei|já coloquei X|esse vídeo já tem X|acho que já tem|acho que já tem X|não, já tem|não, já tem X|
não, já tem X no começo|deixa, já tá bom|já tá bom|já tá bom assim|tá bom assim, já tem X|esquece, já tem X|esquece isso|
melhor não, já tem X|deixa pra lá|deixa quieto, já tem X|ah, já tem X|opa, já tinha X|não precisa, o X já tá ali|não precisa mais|
não quero mais|não quero X|sem X|melhor sem X|prefiro sem X|nada de X|não precisa de X não|precisa não, já tem X|quero não|
hum, melhor não|deixa, o X que tem tá ótimo|não, deixa o X que já tem|não, o X tá bom|não, gostei do X que tá|não precisa trocar o X|
não tira o X|não mexe no X|deixa o X como tá|deixa o X quieto|não, pode deixar|não bota nada|não, obrigado|valeu, já tem X|
já vi que tem X, deixa|não, esse X já serve|desisti, já tem X|cancela, já tem X|tanto faz|qualquer um|sei lá|você escolhe|
o que você achar melhor|deixa já tem o do sítio|não precisa já tem música|esquece já tem som ali"""


@pytest.mark.parametrize("pergunta, coisa", [
    ("escreve", "texto"), ("bota um som", "som"), ("bota música", "música"), ("muta uma parte", "som"),
    ("bota um zoom quando eu falar", "zoom"), ("tira o texto", "texto"), ("muda a cor da legenda", "legenda"),
    ("coloca meu arroba", "arroba")])
def test_o_que_nao_responde_a_pergunta_nunca_mexe(pergunta, coisa, com_conferencia):
    r, frases = _q(pergunta), [x.strip().replace("X", coisa) for x in NAO_RESPONDE.split("|")]
    assert r["tipo"] in ("completar", "escolher") and len(frases) >= 60
    for f in frases:
        op = K.responder_pendencia(r, f)
        assert op in (None, {"opcao": "nao"}), (f, op)
        if op is None:
            x = I.completar(r["guardado"], f, CTX["reforma"]) if r["guardado"] else I.interpretar(f, CTX["reforma"])
            assert not [o for y in x["partes"] or [x] for o in y["ops"] + y["opcoes"]], (f, x)


def test_nao_respondeu_deixa_como_estava_e_da_para_responder_de_novo(com_conferencia):
    r = I.completar(_q("bota um som")["guardado"], "tanto faz", CTX["reforma"])
    assert r["tipo"] == "info" and r["resumo"] == "Deixei como estava." and r["guardado"]["frase"].endswith("…")
    assert r["botoes"] == [{"id": "responder", "rotulo": "Responder de novo"}]


@pytest.mark.parametrize("texto, tipo, no_cartao", [
    ('"não quero"', "aplicado", "aplicado"), ("NÃO PARA", "aplicado", "aplicado"), ("bora trabalhar", "confirmar",
                "aplicado"),
    ("não para", "confirmar", "aplicado"), ("sem medo", "confirmar", "aplicado"), ("aqui tá lindo", "confirmar",
                "aplicado")])
def test_o_que_eu_escrevo(texto, tipo, no_cartao, com_conferencia):
    g = _q("escreve")["guardado"]
    assert K.responder_pendencia(_q("escreve"), texto) is None
    r = I.completar(g, texto, CTX["reforma"])
    assert r["tipo"] == tipo and r["ops"][0]["texto"] == texto.strip('"'), r
    if tipo == "confirmar":
        assert r["resumo"] == f"Vai aparecer: “{texto}”. Escrevo?" and r["ir_para"]
        assert r["botoes"] == [{"id": "aplicar", "rotulo": "Escrever"}, {"id": "nao", "rotulo": "Deixa pra lá"}]
        assert K.responder_pendencia(r, "sim") == {"opcao": "aplicar"}
    r = I.completar(g, texto, {**CTX["reforma"], "do_cartao": True})
    assert r["tipo"] == no_cartao and r["ops"][0]["texto"] == texto.strip('"'), r


LIVRES = """mudei de ideia|pula|vou pensar|vou deixar sem|meta batida|bora trabalhar|bom dia|obra pronta|não para|sem medo|ficou lindo|
aqui tá lindo|tanto faz|sei lá|pode ser|o que você quiser|qualquer coisa|obrigado|valeu|legal|hum|deixa eu ver|espera|peraí|não sei|
tira ela|corta o cabelo|chegamos|a vida é dura|quarenta e cinco|reforma da cozinha|olha isso|que legal|minha casa|hoje tem|
segunda feira|antes e depois|esse aí|igual o outro|o nome da obra|casa nova|muito bom|já era|acabou|kkk|parabéns|isso"""


@pytest.mark.parametrize("pergunta", ["escreve", "escreve no final", "bota um texto", "quero um título"])
def test_texto_do_campo_livre_nunca_e_escrito_direto(pergunta, com_conferencia):
    r, frases = _q(pergunta), [x.strip() for x in LIVRES.split("|")]
    assert len(frases) >= 40
    for f in frases:
        op = K.responder_pendencia(r, f)
        assert op in (None, {"opcao": "nao"}), (f, op)
        x = I.completar(r["guardado"], f, CTX["reforma"])
        assert not [y for y in x["partes"] or [x] if y["tipo"] == "aplicado"], (f, x)


FECHA = """não, essa parte fica|não, melhor deixar ele|não corta|não, esse vídeo fica|pensando bem, deixa ele aí|deixa ele|ele fica|
quero que fique|mudei de ideia|pula|vou pensar|deixa|deixa pra lá|não quero|não precisa|esquece|melhor não|não, deixa|
não, deixa os textos|deixa ela|ela fica|deixa isso aí|deixa assim|essa parte fica|não, fica assim|a música fica|deixa a música|
não tira|não mexe|não apaga|não, não corta|quero que ele fique|quero que ela continue|prefiro que fique|melhor deixar|
melhor deixar como tá|acho melhor deixar ele|vou deixar sem|vou deixar assim|vou deixar ele|deixa sem|pula essa|passa|
depois eu vejo|mais tarde|outra hora|vou ver depois|deixa eu pensar|preciso pensar|ainda não decidi|mudei de ideia, deixa|
na verdade deixa ele|não, pode deixar ele|fica pra depois|não, já tem|não, tá bom assim|cancela|desisti|não, obrigado|
não, quero que fique|deixa ele quieto|deixa o vídeo inteiro|repensei|agora não"""


@pytest.mark.parametrize("ctx, pergunta, tipo", [
    ("reforma", "corta o segundo vídeo", "confirmar"), ("reforma", "tira os textos", "confirmar"), ("reforma",
                "bota música", "completar"),
    ("reforma", "escreve", "completar"), ("reforma", "tira o texto", "escolher"), ("reforma",
                "muda a cor da legenda", "escolher"),
    ("reforma", "bota um zoom quando eu falar abacaxi", "nao_achei"), ("podcast", "põe um suspense aqui", "baixar")])
def test_recusa_clara_fecha_qualquer_cartao(ctx, pergunta, tipo, com_conferencia):
    r, frases = _q(pergunta, ctx), [x.strip() for x in FECHA.split("|")]
    assert r["tipo"] == tipo and len(frases) >= 60
    assert not [f for f in frases if K.responder_pendencia(r, f) != {"opcao": "nao"}]


def test_resposta_com_conteudo_nao_e_recusa(com_conferencia):
    corte, qual, cor = _q("corta o segundo vídeo"), _q("tira o texto"), _q("muda a cor da legenda")
    for f in ("não, em 1:20", "não, bota um zoom em 1:20", "não, corta o primeiro vídeo", "deixa a legenda amarela",
                "deixa ele em 1:00",
              "essa parte fica mais lenta", "deixa ele maior"):
        assert K.responder_pendencia(corte, f) is None, f
    assert K.responder_pendencia(qual, "não, o segundo") == {"opcao": "o2"}
    assert K.responder_pendencia(cor, "deixa verde") == {"opcao": "o1"}


@pytest.mark.parametrize("antes, video", [("bota o segundo vídeo primeiro", "V2"), (
        "passa o primeiro vídeo pro final", "V1"),
                                          ("tira de 5:00 a 5:10", "V2")])
@pytest.mark.parametrize("depois, op", [("tira o som dele", "volume.definir"), ("acelera ele também",
        "efeito.inserir")])
def test_dele_depois_de_mover_ou_cortar_e_aquele_video(antes, video, depois, op, com_conferencia):
    r, _c = _conversa("reforma", antes, depois)
    assert r["tipo"] == "confirmar" and [(o["op"], o["video"], o["inicio"]) for o in r["ops"]] == [(op, video, 0.0)], r


def test_nome_e_numero_do_video_depois_de_mudar_a_ordem(com_conferencia):
    r, _c = _conversa("reforma", "bota o segundo vídeo primeiro", "acelera o casa1")
    assert [o["video"] for o in r["ops"]] == ["V1"]
    r, _c = _conversa("reforma", "bota o segundo vídeo primeiro", "acelera o primeiro vídeo")
    assert r["tipo"] == "confirmar" and [o["video"] for o in r["ops"]] == ["V2"]


def test_pedido_novo_depois_da_recusa_vai_com_cartao(com_conferencia):
    for q in ("escreve", "bota um som", "bota música"):
        r = I.completar(_q(q)["guardado"], "esquece isso e bota um zoom em 1:20", CTX["reforma"])
        assert r["tipo"] == "confirmar" and r["ops"][0]["tipo"] == "zoom" and r["ops"][0]["inicio"] == 80.0, r


DELA = ("tira ela", "tira ele do segundo vídeo", "muda a cor dela pra branco", "deixa ela só no primeiro vídeo",
        "deixa ele maior",
        "aumenta ela", "corta ele", "apaga ela dessa parte", "muda ela pra 2:00", "deixa ele por 5 segundos",
                "tira elas",
        "corta ela do primeiro vídeo", "deixa ela em azul", "agora tira ele de 2:00 a 2:30",
                "e no segundo vídeo tira ela")


@pytest.mark.parametrize("antes, familia", [
    ("abaixa a música", ("musica.",)), ("legenda maior", ("legenda.",)), ("tira o som do segundo vídeo > sim", (
                "volume.",)),
    ("escreve OI em 1:00", "i90"), ("bota um zoom em 5:00", "i90"), ("tira de 1:00 a 1:10 > sim", (
                "trecho.devolver",))])
def test_ela_e_a_coisa_do_ultimo_pedido_e_nunca_corta(antes, familia, com_conferencia):
    for f in DELA:
        r, _c = _conversa("reforma", *antes.split(" > "), f)
        ops = [o for x in r["partes"] or [r] for o in x["ops"] + [y for z in x["opcoes"] for y in z["ops"]]]
        assert not [o for o in ops if o["op"] in ("trecho.cortar", "fala.riscar")], (f, ops)
        assert sum(o["op"].endswith(".apagar") for o in ops) < 2, (f, ops)
        for o in ops:
            assert o.get("id") == familia if isinstance(familia, str) else str(o.get("chave") or o["op"]).startswith(
                        familia), (f, o)


@pytest.mark.parametrize("tira, fica", [("tira a legenda", "não, deixa a legenda"), ("tira a música",
        "não, deixa a música"),
                                        ("tira a música", "não, pode deixar a música"),
                                        ("tira a legenda do segundo vídeo", "não, volta a legenda")])
def test_nao_deixa_a_coisa_desfaz_o_que_tirou(tira, fica, com_conferencia):
    r, _c = _conversa("reforma", tira, fica)
    assert r["tipo"] == "controle" and r["botoes"][0]["n"] == 90 and r["botoes"][0]["agora"]


def test_cor_da_legenda_respondida_do_jeito_dela(com_conferencia):
    r = _q("muda a cor da legenda")
    op = K.responder_pendencia(r, "deixa branca mesmo")["opcao"]
    assert next(o for o in r["opcoes"] if o["id"] == op)["ops"][0]["valor"] == "#FFFFFF"
    proj = {**CTX["reforma"]["projeto"], "pendencias": [{"id": "p1", "n": 1, "resposta": r}]}
    x = I.interpretar("deixa laranja mesmo", {**CTX["reforma"], "projeto": proj})
    assert [o["chave"] for o in x["ops"]] == ["legenda.cor"], x


def test_musica_que_so_toca_num_video(com_conferencia):
    r, _c = _conversa("reforma", "abaixa a música", "tira ela do segundo vídeo")
    assert r["tipo"] == "info" and "não toca música" in r["resumo"]
    r, _c = _conversa("reforma", "abaixa a música", "tira ela do primeiro vídeo")
    assert r["tipo"] == "confirmar" and [o["op"] for o in r["ops"]] == ["musica.apagar"]


@pytest.mark.parametrize("frase, comeca", [
    ("não gostei, volta como tava", "Quer que eu desfaça? Zoom em 1:20."), ("não gostei do resultado",
                "Quer que eu desfaça? Zoom"),
    ("tira isso, não gostei", "Quer que eu desfaça? Zoom"), ("não gostei do zoom", "Quer que eu desfaça? Zoom"),
    ("não gostei do foguete", "Não achei esse pedido"), ("desfaz o foguete", "Não achei esse pedido")])
def test_nao_gostei_so_diz_que_nao_achou_se_a_pessoa_citou(frase, comeca, com_conferencia):
    r, _c = _conversa("reforma", "bota um zoom em 1:20", frase)
    assert r["tipo"] == "confirmar" and not r["ops"] and r["resumo"].startswith(comeca) and r["botoes"][-1][
                "n"] == 90, r


# ------------------------------------------------------------------ biblioteca vazia, textos e recusas
_SO_MIDIA = ("ref", "origem", "nome", "estado", "midia", "url", "pos")
_DE_CADA = ["coloca palmas em cada vídeo", "bota uma risada no começo de cada vídeo", "bota uma risada em cada vídeo",
            "palmas em todos os vídeos", "bota palmas no fim de cada vídeo", "bota risada em 0:10 e em 0:30",
            "bota palmas no começo e no fim", "bota uma risada no meio de cada vídeo"]


def _o_que_entra(r):
    """Lugar, quantidade e volume do que entra, por opção, sem a mídia (que muda se o som ainda não está no PC)."""
    fora = []
    for x in r["partes"] or [r]:
        for ops in [o["ops"] for o in x["opcoes"]] if x["tipo"] in ("escolher", "baixar") and x["opcoes"] else [x[
                "ops"]]:
            fora.append(sorted(sorted((k, str(v)) for k, v in o.items() if k not in _SO_MIDIA) for o in ops
                               if o["op"].startswith(("midia.", "musica."))))
    return [x for x in fora if x]


def test_biblioteca_vazia_poe_o_mesmo_que_a_cheia(com_conferencia):
    frases, ctxs = M.carregar()
    casos = [(c["frase"], c["contexto"], c.get("muda") or {}) for c in frases if re.search(
        r"(?i)risad|palma|\bsom\b|meme|emoji|m[uú]sic|barulh|aplaus|susto|buzin|\bpop\b|ding|grilo", c["frase"])]
    casos += [(f, ct, {}) for f in _DE_CADA for ct in ("reforma", "pesca", "motorista")]
    assert len(casos) > 90
    for frase, ct, muda in casos:
        cheio, vazio = (I.interpretar(frase, M.montar_ctx(ctxs[ct], {**muda, "acervo": a})) for a in ("cheio", "vazio"))
        assert _o_que_entra(cheio) == _o_que_entra(vazio), (ct, frase)


@pytest.mark.parametrize("ctx, frase, n", [("reforma", "bota uma risada no começo de cada vídeo", 2),
                                           ("reforma", "coloca palmas em cada vídeo", 2), ("pesca",
                                                       "bota uma risada em cada vídeo", 3)])
def test_baixar_em_cada_video_leva_todos_os_lugares(ctx, frase, n, com_conferencia):
    r = I.interpretar(frase, M.montar_ctx(CONTEXTOS[ctx], {"acervo": "vazio"}))
    assert r["tipo"] == "baixar" and f"em cada um dos {n} vídeos" in r["pergunta"] + r["resumo"]
    assert r["opcoes"] and all(len({x["video"] for x in o["ops"]}) == len(o["ops"]) == n for o in r["opcoes"])


def test_pronto_diz_o_que_ficou_e_onde(com_conferencia):
    frases, ctxs = M.carregar()
    onde = re.compile(r"\d:\d\d|vídeo|vezes|[Mm]úsica|pausas|projeto")
    for c in frases:
        r = I.interpretar(c["frase"], M.montar_ctx(ctxs[c["contexto"]], c.get("muda")))
        for x in r["partes"] or [r]:
            if x["tipo"] == "aplicado" and x["ops"] and len(x["ops"]) == 1:
                assert onde.search(re.sub(r'".*?"', "", x["resumo"])), (c["frase"], x["resumo"])
            for o in x["opcoes"] if x["tipo"] == "escolher" else ():
                if any(y["op"] == "regra.definir" for y in o["ops"]):
                    assert o["resumo"].endswith("no vídeo todo."), (c["frase"], o)
    azul = next(o for o in _q("muda a cor da legenda")["opcoes"] if o["rotulo"] == "Azul")
    assert azul["resumo"] == "Legenda azul no vídeo todo."


@pytest.mark.parametrize("pergunta", ["bota um som", "escreve", "bota música", "corta", "muda a cor da legenda",
        "tira os textos"])
@pytest.mark.parametrize("texto", ["para", "sei lá", "volta", "Para.", "tá bom assim", "não sei ainda",
        "pode deixar o que tá",
                                   "depois eu penso nisso"])
def test_para_volta_e_sei_la_fecham(pergunta, texto, com_conferencia):
    assert K.responder_pendencia(_q(pergunta), texto) == {"opcao": "nao"}


@pytest.mark.parametrize("frase", ["coloca o texto mais pro lado", "o texto mais pro lado", "não, deixa o aplauso",
        "deixa as palmas",
                                   "não, deixa a risada", "esquece o aplauso"])
def test_texto_e_recusa_nao_procuram_som(frase, com_conferencia):
    def busca(texto, midia=None, usados=(), limite=3):     # um acervo que acha qualquer coisa
        return {"opcoes": [], "para_baixar": [{"origem": "som", "ref": "pop", "nome": "Pop", "midia": "som",
                "dur": 1.0}], "reserva": []}
    r = I.interpretar(frase, {**CTX["podcast"], "buscar_acervo": busca})
    ops = [o for x in r["partes"] or [r] for o in x["ops"] + [y for z in x["opcoes"] for y in z["ops"]]]
    assert r["tipo"] != "baixar" and not [o for o in ops if o["op"] == "midia.inserir"], r


def test_escolher_nunca_traz_ops_soltas(com_conferencia):
    frases, ctxs = M.carregar()
    for f, ct in [(c["frase"], c["contexto"]) for c in frases] + [("tira o texto", "reforma"), ("apaga o texto",
                "reforma")]:
        r = I.interpretar(f, M.montar_ctx(ctxs[ct]))
        for x in r["partes"] or [r]:
            if x["tipo"] == "escolher" and len(x["opcoes"]) < 40:
                assert not x["ops"] or x["todas"] and not any(o["op"].endswith((".apagar", ".cortar")) for o in x[
                        "ops"]), f


def test_textos_de_desfazer_e_do_video_citado(com_conferencia):
    r, _c = _conversa("reforma", "bota um zoom em 1:20", "não gostei do zoom")
    assert r["resumo"] == "Quer que eu desfaça? Zoom em 1:20." and not any(b.get("agora") for b in r["botoes"])
    g = _q("escreve no começo do segundo vídeo")["guardado"]
    r = I.completar(g, "PRIMEIRO CLIENTE", CTX["reforma"])
    assert "Ficou de fora" not in r["resumo"] and r["ops"][0]["video"] == "V2"


def test_volta_a_musica_baixinha_num_toque(com_conferencia):
    r, c = _conversa("reforma", "tira a música", "volta ela mas bem baixinho")
    assert r["tipo"] == "confirmar" and [(o["op"], o["volume"]) for o in r["ops"]] == [("musica.inserir", "baixo")]
    x = N.registrar(c["projeto"], r["ops"], "chat", "", "")["projeto"]["musicas"]
    assert len(x) == 1 and x[0]["faixa"] == CTX["reforma"]["projeto"]["musicas"][0]["faixa"]


# ------------------------------------------------------------------ palavras que mandam: nenhuma pode sobrar calada
def _diz(r):
    return " ".join(x["resumo"] + x["pergunta"] for x in r["partes"] or [r])


@pytest.mark.parametrize("acao", ["bota câmera lenta", "escreve OI", "bota um zoom", "treme a tela", "bota palmas",
        "tira o som"])
@pytest.mark.parametrize("lugar, video, ini, fim", [
    ("na segunda fala do primeiro vídeo", "V1", 25.0, 27.07), ("na última fala do segundo vídeo", "V2", 185.0, 187.41),
    ("na primeira frase do vídeo 2", "V2", 3.0, 4.71), ("na segunda fala", "V1", 25.0, 27.07)])
def test_nesima_fala_cai_naquela_fala_com_cartao(acao, lugar, video, ini, fim, com_conferencia):
    r = _q(f"{acao} {lugar}")
    assert r["tipo"] == "confirmar" and len(r["ops"]) == 1, r
    o = r["ops"][0]
    assert o["video"] == video and o["inicio"] == ini and o["fim"] <= max(fim, ini + 3) + 0.01, o


@pytest.mark.parametrize("frase", ["bota um zoom na sexta fala do segundo vídeo", "bota um zoom na próxima fala",
                                   "corta a segunda fala do quarto vídeo",
                                               "bota câmera lenta na terceira palavra do primeiro vídeo"])
def test_lugar_que_nao_existe_nunca_sai_direto(frase, com_conferencia):
    r = _q(frase, "loja")
    assert not [x for x in r["partes"] or [r] if x["tipo"] == "aplicado"], r


@pytest.mark.parametrize("vazio", [False, True])
@pytest.mark.parametrize("lugar", ["no começo dos dois vídeos", "no final dos dois vídeos", "no começo dos vídeos",
        "em todos os começos",
                                   "no meio dos vídeos", "no fim de ambos os vídeos", "nos dois vídeos"])
@pytest.mark.parametrize("acao", ["bota um zoom", "escreve OI", "bota palmas", "bota uma risada", "treme"])
def test_plural_de_video_e_cada_video(acao, lugar, vazio, com_conferencia):
    r = I.interpretar(f"{acao} {lugar}", M.montar_ctx(CONTEXTOS["reforma"], {"acervo": "vazio" if vazio else "cheio"}))
    grupos = [o["ops"] for o in r["opcoes"]] or [r["ops"]]
    assert r["tipo"] in ("confirmar", "escolher", "baixar") and all(sorted(o["video"] for o in g) == ["V1",
                "V2"] for g in grupos), r
    assert "2 vídeos" in _diz(r)


@pytest.mark.parametrize("frase", ["bota um zoom no começo dos três vídeos", "palmas no final dos três vídeos",
        "acelera os quatro vídeos",
                                   "tira o som dos três vídeos"])
def test_numero_de_videos_que_nao_bate_pergunta(frase, com_conferencia):
    r = _q(frase)
    assert r["tipo"] == "completar" and not r["ops"] and "2 vídeos" in r["pergunta"]


# nestes, a caixa alta é o que marca o texto dentro da frase: sem ela, a frase muda de sentido (vira cartão ou pergunta)
CAIXA_ALTA_E_O_TEXTO = """escreve BATE POR 5 MIN aqui|aos 40 minutos bota o texto PRESTA ATENÇÃO|no final escreve SE INSCREVE|
quando eu gritar é campeão mete um CAMPEÃO gigante amarelo|bota REZA A LENDA quando eu falo da minha avó|
cara escreve ai na tela ACABOU O CORRE bem na parte q eu falo acabou o corre|HERÓI escrito na tela na parte do salvou o dia|
bota VOLTAMOS qnd eu falo voltei o que eu perdi e tira o som quando falo que bosta|muda o texto pra NÃO EXISTE MILAGRE|
poe 40 MINUTOS na tela qnd eu falo de assar|no começo escreve QUANTO EU FIZ HOJE? e deixa por 3 segundos|
FAROFA NÃO quando eu falo farofa desce daí|Troque ANTES por COMO ERA|troca 5 ERROS por CINCO ERROS em amarelo|
põe 5:30 DA MANHÃ no começo"""


def test_tudo_em_maiusculas_e_a_mesma_frase(com_conferencia):
    frases, ctxs = M.carregar()
    marca = {x.strip() for x in CAIXA_ALTA_E_O_TEXTO.split("|")}

    def ops(r):
        return sorted(sorted((k, str(v).upper()) for k, v in o.items() if k != "frase") for x in r["partes"] or [r]
                      for o in x["ops"] + [y for z in x["opcoes"] for y in z["ops"]])
    vistos = set()
    for c in frases:
        a, b = (I.interpretar(f, M.montar_ctx(ctxs[c["contexto"]], c.get("muda"))) for f in (c["frase"], c[
                "frase"].upper()))
        if c["frase"] in marca:
            vistos.add(c["frase"])
            assert not [o for x in b["partes"] or [b] if x["tipo"] == "aplicado" for o in x["ops"] if o["op"] ==
                        "texto.inserir"
                        and o not in [y for z in a["partes"] or [a] for y in z["ops"]]], c["frase"]
        else:
            assert ops(a) == ops(b), c["frase"]
    assert vistos == marca


@pytest.mark.parametrize("frase, op", [("TIRA O SOM DO SEGUNDO VÍDEO", "volume.definir"), ("ACELERA O SEGUNDO VÍDEO",
        "efeito.inserir"),
                                       ("APAGA O TEXTO ANTES", "item.apagar"), ("BOTA UM ZOOM EM 1:00",
                                                   "efeito.inserir")])
def test_grito_nao_vira_texto(frase, op, com_conferencia):
    assert [o["op"] for o in _q(frase)["ops"]] == [op]
    assert I.completar(_q("escreve")["guardado"], "BORA TRABALHAR", CTX["reforma"])["ops"][0][
                "texto"] == "BORA TRABALHAR"


@pytest.mark.parametrize("texto", ["apaga os dois", "tira os dois", "pode apagar os dois", "tira todos",
        "apaga tudo", "os dois",
                                   "tira ambos", "corta os dois"])
def test_verbo_e_os_dois_e_todos(texto):
    r = _q("tira o texto")
    assert len(r["opcoes"]) == 2 and K.responder_pendencia(r, texto) == {"opcao": "todas"}
    tres = {**r, "opcoes": r["opcoes"] + [{"id": "o3", "rotulo": "outro", "ops": r["opcoes"][0]["ops"]}]}
    assert K.responder_pendencia(tres, texto) == ({"opcao": "todas"} if re.search("todos|tudo|ambos", texto) else None)


def test_desfazer_e_cartao_e_o_sim_vale(com_conferencia):
    r, _c = _conversa("reforma", "bota um zoom em 1:20", "não gostei do zoom")
    assert r["tipo"] == "confirmar" and not r["ops"] and r["botoes"][0] == {"id": "aplicar", "rotulo": "Desfazer"}
    assert [b["n"] for b in r["botoes"] if b["id"] == "desfazer"] == [90]
    assert K.responder_pendencia(r, "sim") == {"opcao": "aplicar"} and K.responder_pendencia(r,
                "não") == {"opcao": "nao"}


def test_sim_numa_escolha_repete_a_pergunta(com_conferencia):
    r = _q("tira o texto")
    assert K.responder_pendencia(r, "sim") is None
    proj = {**CTX["reforma"]["projeto"], "pendencias": [{"id": "p1", "n": 1, "resposta": r}]}
    x = I.interpretar("sim", {**CTX["reforma"], "projeto": proj})
    assert x["tipo"] == "escolher" and x["pergunta"] == r["pergunta"] and x["opcoes"] == r["opcoes"]
    assert "nenhuma pergunta" not in _q("sim")["resumo"]


@pytest.mark.parametrize("frase, tem", [("bota um zoom no segundo vídeo", "em 4:00"), ("bota um zoom de 1:00 a 1:20",
        "de 1:00 a 1:20"),
                                        ("acelera o segundo vídeo", "de 4:00 a 7:20")])
def test_de_ate_so_quando_dura_isso(frase, tem, com_conferencia):
    assert _q(frase)["resumo"].rstrip(".").endswith(tem)


@pytest.mark.parametrize("frase, op", [("deixa o aplauso começar antes", "item.mover"), (
        "deixa as palmas pra depois de 5:00", "item.mover"),
                                       ("deixa as palmas mais baixas", "midia.mudar"), ("deixa o aplauso mais curto",
                                                   "item.mover")])
def test_deixa_com_mudanca_e_pedido(frase, op, com_conferencia):
    r = _q(frase)
    assert [(o["op"], o["id"]) for o in r["ops"]] == [(op, "i3")], r


def test_deixa_so_o_aplauso(com_conferencia):
    r, _c = _conversa("reforma", "bota uma risada em 1:00", "a primeira", "deixa só o aplauso")
    assert r["tipo"] == "confirmar" and [o["id"] for o in r["ops"]] == ["i90"]
    r = _q("deixa a risada pra depois do bolo")
    assert r["tipo"] == "info" and "risada" in r["resumo"] and not r["ops"]


@pytest.mark.parametrize("texto", ["nem sei", "xi, esqueci", "esqueci", "vish, nem sei"])
@pytest.mark.parametrize("pergunta", ["escreve", "bota um som", "corta", "tira o texto"])
def test_esqueci_fecha(pergunta, texto, com_conferencia):
    assert K.responder_pendencia(_q(pergunta), texto) == {"opcao": "nao"}


def test_respostas_que_nao_podiam_mexer(com_conferencia):
    for q in ("escreve", "corta"):
        r = I.completar(_q(q)["guardado"], "volta a música", CTX["reforma"])
        assert not r["ops"] and "volta a música" not in _diz(r), r
    assert _q("a legenda tava pequena antes")["tipo"] == "confirmar" and _q("a legenda tá pequena")[
                "tipo"] == "aplicado"
    r, _c = _conversa("reforma", "tira de 1:00 a 1:10", "ai não, volta o texto")
    assert r["tipo"] == "info" and not r["ops"]
    assert [o["id"] for o in _q("tira o primeiro texto do segundo vídeo")["ops"]] == ["i2"]
    assert [o["id"] for o in _q("tira o último texto do primeiro vídeo")["ops"]] == ["i1"]


_ACOES = {"zoom": "bota um zoom {}", "lenta": "bota câmera lenta {}", "texto": "escreve OI {}", "som": "bota palmas {}",
          "tremida": "treme a tela {}", "corte": "corta {}", "mudo": "tira o som {}", "risada": "bota uma risada {}"}
_PONTOS = ["na primeira fala", "na segunda fala", "na terceira frase", "na última fala", "no começo", "no meio",
        "no final", "no início",
           "depois do começo", "antes do fim", "na próxima fala", ""]
_ALVOS = {"do primeiro vídeo": [0], "do segundo vídeo": [1], "do último vídeo": [-1], "do penúltimo vídeo": [-2],
        "do próximo vídeo": [],
          "do vídeo anterior": [], "de cada vídeo": "todos", "dos dois vídeos": 2, "dos três vídeos": 3,
                      "dos vídeos": "todos",
          "de todos os vídeos": "todos", "de ambos os vídeos": 2, "menos no primeiro vídeo": "resto",
                      "só no segundo vídeo": [1]}


@pytest.mark.parametrize("ctx", ["pesca", "motorista"])
@pytest.mark.parametrize("acao", sorted(_ACOES))
def test_varredura_de_lugares(ctx, acao, com_conferencia):
    """Palavra x ação x alvo: o que sai direto cai no vídeo e no trecho ditos; o resto é cartão ou pergunta."""
    c = CTX[ctx]
    ordem = A.ordem_dos_videos(c["projeto"])
    pontas = {v: (min(t["inicio"] for t in c["projeto"]["trechos"] if t["video"] == v),
                  max(t["fim"] for t in c["projeto"]["trechos"] if t["video"] == v)) for v in ordem}
    for ponto in _PONTOS:
        for alvo, quais in _ALVOS.items():
            lugar = f"{ponto} {alvo}".strip() if ponto or not alvo.startswith("d") else re.sub("^de ", "em ", re.sub(
                        "^do", "no", alvo))
            if acao == "corte":
                lugar = re.sub("^n([oa])", r"\1", lugar)
            r = I.interpretar(_ACOES[acao].format(lugar), c)
            ops = [o for x in r["partes"] or [r] if x["tipo"] == "aplicado" for o in x["ops"]]
            if not ops:
                continue
            quer = ordem if quais == "todos" or quais == len(ordem) else ordem[1:] if quais == "resto" else [
                ordem[k] for k in quais] if isinstance(quais, list) else []
            assert sorted(o.get("video", "") for o in ops) == sorted(quer), (lugar, ops)
            assert not re.search("fala|frase|depois|antes", ponto), (lugar, ops)
            for o in ops:
                (a, b), x, y = pontas[o["video"]], o["inicio"], o["fim"]
                assert {"no começo": x - a < 3 and y - a < 30, "no início": x - a < 3 and y - a < 30,
                        "no final": b - y < 5 and b - x < 30,
                        "no meio": abs((x + y) / 2 - (a + b) / 2) < 8}.get(ponto, True), (lugar, o)


@pytest.mark.parametrize("frase", [
    "só bota um zoom aqui", "bota um zoom de 10 segundos em 1:00", "acelera esse vídeo aqui", "só aumenta a legenda",
    "bota um zoom só um pouquinho em 1:00", "escreve PRIMEIRO DIA em 1:00", 'escreve "todos os dias" em 1:00',
    "depois bota um zoom em 1:20", "bota um zoom aqui no meio da tela", "legenda sem fundo",
                "legenda amarela em todos os vídeos",
    "a primeira vez que eu falar parede bota um zoom", "corta os primeiros 10 segundos", "corta os últimos 5 segundos",
    "bota um zoom lá no final", "corta de 1:00 até 1:10", "acelera o último vídeo",
                "bota um zoom no começo do segundo vídeo"])
def test_palavra_que_nao_manda_continua_direta(frase, com_conferencia):
    assert _q(frase)["tipo"] == "aplicado", _q(frase)


@pytest.mark.parametrize("frase, palavra", [
    ("escreve OI no meio do vídeo", "meio"), ("bota um zoom depois do começo do último vídeo", "depois do começo")])
def test_o_cartao_diz_a_palavra_que_sobrou(frase, palavra, com_conferencia):
    r = _q(frase)
    assert r["tipo"] == "confirmar" and f"Não entendi a parte “{palavra}”" in r["resumo"], r


@pytest.mark.parametrize("ctx, frase", [
    ("pesca", "bota um zoom do meio até o final do vídeo 1"),
    ("pesca", "acelera do meio do primeiro vídeo até o fim"), ("reforma", "escreve OI depois do ANTES"),
    ("motorista", "escreve OI no terceiro vídeo e tremida no primeiro"), ("pesca",
                "legenda amarela só no segundo vídeo"),
    ("reforma", "tremida no início e no meio do vídeo 2"),
    ("pesca", "tira os últimos 10 segundos de cada vídeo"), ("reforma", "bota um zoom entre o ANTES e o DEPOIS")])
def test_o_que_o_programa_nao_fez_nao_sai_calado(ctx, frase, com_conferencia):
    r = _q(frase, ctx)
    diretos = [o for x in r["partes"] or [r] if x["tipo"] == "aplicado" for o in x["ops"]]
    assert not diretos, (r["resumo"], diretos)


def test_cortar_em_cada_video_pergunta_quanto(com_conferencia):
    r = _q("corta o começo de todos os vídeos")
    assert r["tipo"] == "completar" and "Quanto" in r["pergunta"] and not r["opcoes"]


@pytest.mark.parametrize("frase,ini", [("bota um zoom do meio até o final do vídeo 1", 119.0),
                                       ("acelera do meio do primeiro vídeo até o fim", 119.0)])
def test_do_meio_ate_comeca_no_meio_de_verdade(frase, ini, com_conferencia):
    r = _q(frase)
    assert r["tipo"] == "confirmar" and "Não entendi a parte" not in r["resumo"], r["resumo"]
    assert (r["ops"][0]["video"], r["ops"][0]["inicio"]) == ("V1", ini)


# ------------------------------------------------------------------ ordem até a vigésima, duas ações com um lugar só
def _todas_ops(r):
    return [o for x in r["partes"] or [r] for o in x["ops"]]


@pytest.mark.parametrize("dito", ["na sétima fala", "na 7ª fala", "na 7a fala", "na fala 7", "na fala número 7"])
@pytest.mark.parametrize("acao", ["bota um zoom", "escreve OI", "treme a tela"])
def test_setima_fala_de_qualquer_jeito(dito, acao, com_conferencia):
    r = _q(f"{acao} {dito} do primeiro vídeo", "motorista")
    assert r["tipo"] == "confirmar" and [(o["video"], o["inicio"]) for o in r["ops"]] == [("V1", 98.7)], r["resumo"]


@pytest.mark.parametrize("dito", ["sétima", "décima", "décima segunda", "vigésima", "10ª", "quadragésima"])
@pytest.mark.parametrize("frase", ["zoom na {} fala do vídeo 1", "corta a {} fala do primeiro vídeo",
                                   "escreve OI na {} fala do vídeo 1", "tira o som da {} fala do vídeo 1"])
def test_fala_que_nao_existe_diz_quantas_ha(dito, frase, com_conferencia):
    r = _q(frase.format(dito))
    assert r["tipo"] == "completar" and not r["ops"] and "tem 6" in r["pergunta"], r


@pytest.mark.parametrize("frase", ["zoom no sétimo vídeo", "corta o décimo primeiro vídeo", "apaga o 9º vídeo"])
def test_video_que_nao_existe_pergunta(frase, com_conferencia):
    r = _q(frase)
    assert r["tipo"] == "completar" and not _todas_ops(r), r


def test_penultima_e_antepenultima(com_conferencia):
    a, b = (_q(f"zoom na {w} fala do vídeo 1", "motorista")["ops"][0]["inicio"] for w in ("antepenúltima", "penúltima"))
    assert a == 414.6 and b > a


@pytest.mark.parametrize("liga,tipo", [("e", "aplicado"), ("e depois", "confirmar"), ("depois", "confirmar"),
                                       ("e aí", "confirmar")])
def test_um_lugar_so_no_fim_vale_para_as_duas(liga, tipo, com_conferencia):
    r = _q(f"bota um zoom {liga} bota palmas quando eu falar mofado")
    assert {x["tipo"] for x in r["partes"] or [r]} == {tipo}, r
    assert [(o["video"], o["inicio"]) for o in _todas_ops(r)] == [("V1", 26.75)] * 2
    if tipo == "confirmar":
        assert r["resumo"] == "Entendi: pôr zoom e pôr “Palmas” em 0:26. Faço assim?"


_PARES = {"zoom": "bota um zoom", "texto": "escreve OI", "palmas": "bota palmas", "tremor": "treme a tela"}


@pytest.mark.parametrize("lugar", ["em 1:00", "no começo", "no final", "no começo do vídeo 2", "na última fala",
                                   "na segunda fala do vídeo 1", "quando eu falar mofado", "no meio do vídeo 1",
                                   "no final dos dois vídeos", "no fim dos 2", "no começo de cada vídeo",
                                   "na primeira fala de cada vídeo", "nas duas primeiras falas"])
def test_varredura_de_pares_de_acoes(lugar, com_conferencia):
    def onde(r):
        return sorted((o["op"], str(o.get("tipo")), o["video"], round(o["inicio"])) for o in _todas_ops(r))
    so = {k: onde(_q(f"{v} {lugar}")) for k, v in _PARES.items()}
    for a in _PARES:
        for b in _PARES:
            for liga in (" e ", " e depois ", ", ") if a != b else ():
                frase = f"{_PARES[a]}{liga}{_PARES[b]} {lugar}"
                assert so[a] and onde(_q(frase)) == sorted(so[a] + so[b]), frase


def test_acao_que_nao_deu_e_dita_no_cartao(com_conferencia):
    r = _q("escreve OI em 1:00 e bota um flash")
    assert "Ficou de fora: “bota um flash”" in r["resumo"] or len(r["partes"]) == 2, r


def test_cada_parte_leva_a_frase_dela(com_conferencia):
    r = _q("bota um zoom em 1:00 e escreve OI em 2:00")
    assert [x["frase"] for x in r["partes"]] == ["bota um zoom em 1:00", "escreve OI em 2:00"]
    r = _q("bota um zoom e bota palmas em 1:00")
    assert [x["frase"] for x in r["partes"]] == ["bota um zoom em 1:00", "bota palmas em 1:00"]


@pytest.mark.parametrize("frase,quer", [
    ("legenda branca com a palavra falada em amarelo", {"legenda.cor": "#FFFFFF", "legenda.cor_destaque": "#FFD400"}),
    ("legenda verde com destaque amarelo", {"legenda.cor": "#3EE58A", "legenda.cor_destaque": "#FFD400"}),
    ("a palavra falada em azul e a legenda verde", {"legenda.cor": "#3EE58A", "legenda.cor_destaque": "#3FA9FF"}),
    ("legenda branca, palavra que eu falo em amarelo", {"legenda.cor": "#FFFFFF", "legenda.cor_destaque": "#FFD400"}),
    ("muda a cor da palavra falada pra vermelho", {"legenda.cor_destaque": "#FF4040"}),
    ("legenda amarela", {"legenda.cor": "#FFD400"})])
def test_a_cor_da_legenda_e_a_da_palavra_falada(frase, quer, com_conferencia):
    r = _q(frase)
    assert {o["chave"]: o["valor"] for o in _todas_ops(r)} == quer and r["tipo"] == "aplicado", r


@pytest.mark.parametrize("ha,frase,fica", [
    ("R$ 20", "muda o texto R$ 20 pra R$ 22", "R$ 22"), ("R$ 20", "troca R$ 20 por R$ 1.200,50", "R$ 1.200,50"),
    ("R$ 20", "bota R$ 22 no lugar do R$ 20", "R$ 22"), ("50% OFF", "troca 50% OFF por 60% OFF", "60% OFF"),
    ("META 🔥", "muda o texto META 🔥 para META BATIDA 🔥", "META BATIDA 🔥"), ("BORA!", "muda o texto BORA! pra BORA?",
                                                                            "BORA?")])
def test_troca_texto_com_simbolo(ha, frase, fica, com_conferencia):
    item = {"id": "i80", "tipo": "texto", "video": "V1", "inicio": 50.0, "fim": 53.0, "texto": ha}
    proj = CTX["reforma"]["projeto"]
    r = _q(frase, projeto={**proj, "itens": [*proj["itens"], item]})
    assert r["tipo"] == "aplicado" and r["ops"] == [{"op": "texto.mudar", "id": "i80", "texto": fica}], r


def test_troca_texto_que_nao_existe_diz_o_que_tem(com_conferencia):
    r = _q("muda o texto R$ 20 pra R$ 22")
    assert r["tipo"] == "nao_achei" and "“R$ 20”" in r["resumo"].replace('"R$ 20"', "“R$ 20”") and "ANTES" in r["resumo"]


def test_transicao_so_naquela_emenda(com_conferencia):
    for frase, v in (("bota um flash entre o primeiro e o segundo vídeo", "V2"),
                     ("transição flash entre o vídeo 2 e o 3", "V3")):
        r = _q(frase, "motorista")
        assert [(o["video"], o["inicio"]) for o in _todas_ops(r)] == [(v, 0.0)], r
    assert _q("bota um flash entre o vídeo 1 e o vídeo 3", "motorista")["tipo"] == "completar"


def test_alguns_dos_videos_e_das_falas(com_conferencia):
    r = _q("bota um zoom nos dois últimos vídeos", "motorista")
    assert [(o["video"], o["inicio"]) for o in _todas_ops(r)] == [("V2", 0.0), ("V3", 0.0)], r
    r = _q("bota um zoom nas duas primeiras falas", "motorista")
    assert r["tipo"] == "confirmar" and [o["inicio"] for o in r["ops"]] == [1.0, 5.8], r
    r = _q("corta da segunda até a quarta fala")
    assert r["tipo"] == "confirmar" and (r["ops"][0]["inicio"], r["ops"][0]["fim"]) == (25.0, 91.0), r


def test_o_de_baixo_na_lista():
    r = _q("tira o texto")
    assert r["tipo"] == "escolher"
    for dito, k in (("só o de baixo", -1), ("o de cima", 0), ("só o segundo", 1)):
        assert K.responder_pendencia(r, dito) == {"opcao": r["opcoes"][k]["id"]}, dito


@pytest.mark.parametrize("frase", ["por último, legenda verde", "corta só os 3 primeiros segundos", "tira só a palmas",
                                   "bota outro zoom aqui"])
def test_cartao_que_sobrava(frase, com_conferencia):
    assert _q(frase)["tipo"] == "aplicado"


def test_nao_reclama_do_que_usou_e_fala_uma_vez_so(com_conferencia):
    assert "Não entendi" not in _q("bota um zoom em todos os vídeos menos o segundo", "motorista")["resumo"]
    r = _q("tira a música só do segundo vídeo")
    assert r["tipo"] == "info" and "vídeo 2" in r["resumo"], r


def test_deixa_so_a_fala_corta_o_resto_e_nao_ela(com_conferencia):
    r = _q("deixa só a primeira fala")
    assert r["tipo"] == "confirmar" and all(o["fim"] <= 2.0 or o["inicio"] >= 4.0 for o in r["ops"] if o["video"] == "V1")
    assert _q("deixa só as duas primeiras falas")["tipo"] == "completar"


def test_apaga_alguns_textos(com_conferencia):
    for frase in ("apaga os 2 textos", "apaga os dois últimos textos"):
        r = _q(frase)
        assert r["tipo"] == "confirmar" and [o["id"] for o in r["ops"]] == ["i1", "i2"], r
    r = _q("tira os três primeiros textos")
    assert r["tipo"] == "escolher" and "São só 2" in r["pergunta"], r


def test_os_dois_primeiros_de_tres_videos(com_conferencia):
    for frase in ("bota um zoom nos dois primeiros vídeos", "tira a legenda dos dois primeiros vídeos"):
        assert [o["video"] for o in _todas_ops(_q(frase, "pesca"))] == ["V1", "V2"], frase


def test_mudar_texto_que_nao_existe_nao_escreve(com_conferencia):
    r = _q("muda DIA 30 pra 31")
    assert r["tipo"] == "nao_achei" and not r["ops"], r


# ------------------------------------------------------------------ para sair direto, toda palavra tem dono
def _direto(r):
    return any(x["tipo"] == "aplicado" and x["ops"] for x in r["partes"] or [r])


_INTRUSAS = ["vermelho", "girando", "piscando", "com sombra", "de lado", "borrado", "desfocado", "centralizado", "com eco",
             "invertido", "transparente", "com moldura", "itálico", "com fogo", "dourado", "com fumaça", "quadrado"]


@pytest.mark.parametrize("frase", ["bota um zoom em 1:00", "bota palmas em 1:00", "corta de 1:00 a 1:10",
                                   "treme a tela em 1:00", "tira o som de 1:00 a 1:10", "acelera de 1:00 a 1:10"])
def test_palavra_que_ninguem_usou_nao_sai_direto(frase, com_conferencia):
    assert _direto(_q(frase))
    for w in _INTRUSAS:
        assert not _direto(_q(f"{frase} {w}")), w
    for w in ("por favor", "mano", "aí pra mim", "que vai ficar top"):
        assert _direto(_q(f"{frase} {w}")) or "zoom" in frase, w


def test_cobertura_nao_enche_de_cartao(monkeypatch, com_conferencia):
    casos, cx = M.carregar()
    diretos = [c for c in casos if _direto(I.interpretar(c["frase"], M.montar_ctx(cx[c["contexto"]], c.get("muda"))))]
    monkeypatch.setattr(I, "_toda_palavra", lambda f, r, c: r)
    antes = sum(_direto(I.interpretar(c["frase"], M.montar_ctx(cx[c["contexto"]], c.get("muda")))) for c in casos)
    assert antes == len(diretos)


@pytest.mark.parametrize("frase", ["escreve coloca o cinto e põe a mão", "escreve bora tira a roupa aqui",
                                   "escreve apaga tudo na tela"])
def test_ditado_com_verbo_de_pedido_pede_cartao(frase, com_conferencia):
    r = _q(frase)
    assert r["tipo"] == "confirmar" and r["ops"][0]["op"] == "texto.inserir", r


@pytest.mark.parametrize("frase,campos", [
    ("escreve SEGREDO e deixa vermelho quando eu falar mofado", {"texto": "SEGREDO", "cor": "#FF4040"}),
    ("escreve OI e bota em verde quando eu falar mofado", {"texto": "OI", "cor": "#3EE58A"}),
    ("escreve OI e deixa grande quando eu falar mofado", {"texto": "OI", "tamanho": 130}),
    ("bota um zoom e deixa forte quando eu falar mofado", {"tipo": "zoom"})])
def test_e_deixa_ajusta_o_que_acabou_de_ser_pedido(frase, campos, com_conferencia):
    r = _q(frase)
    assert len(r["ops"]) == 1 and (r["ops"][0]["video"], r["ops"][0]["inicio"]) == ("V1", 26.75), r
    assert {k: r["ops"][0].get(k) for k in campos} == campos, r["ops"]


def test_no_texto_coloca_e_troca(com_conferencia):
    item = {"id": "i80", "tipo": "texto", "video": "V1", "inicio": 50.0, "fim": 53.0, "texto": "R$ 12"}
    proj = CTX["reforma"]["projeto"]
    proj = {**proj, "itens": [*proj["itens"], item]}
    for frase, tipo, fica in (("no texto R$ 12 coloca R$ 12,50", "aplicado", "R$ 12,50"),
                              ("no texto do preço coloca R$ 13", "confirmar", "R$ 13")):
        r = _q(frase, projeto=proj)
        assert r["tipo"] == tipo and r["ops"] == [{"op": "texto.mudar", "id": "i80", "texto": fica}], r
    assert _q("no texto ANTES coloca AGORA")["ops"] == [{"op": "texto.mudar", "id": "i1", "texto": "AGORA"}]
    assert _q("no texto do preço coloca R$ 13")["tipo"] == "nao_achei"


@pytest.mark.parametrize("fora", ["menos", "exceto", "tirando", "fora", "sem ser"])
def test_o_excluido_nunca_entra(fora, com_conferencia):
    for acao in ("bota um zoom em todos os vídeos", "acelera todos os vídeos", "acelera todos",
                 "tira o som de todos os vídeos", "escreve OI em todos os vídeos"):
        for dito, v in (("o primeiro", "V1"), ("o do meio", "V2"), ("o último", "V3"), ("o vídeo 2", "V2")):
            r = _q(f"{acao} {fora} {dito}", "motorista")
            assert r["tipo"] == "confirmar" and {o["video"] for o in r["ops"]} == {"V1", "V2", "V3"} - {v}, r
            assert "Fica de fora: o vídeo" in r["resumo"]
    for acao in ("aumenta todos os textos", "deixa todos os textos amarelos", "apaga todos os textos"):
        r = _q(f"{acao} {fora} o ANTES")
        assert r["tipo"] == "confirmar" and [o["id"] for o in r["ops"]] == ["i2"], r


def test_um_verbo_dois_textos_e_grito_com_nome_de_texto(com_conferencia):
    r = _q("escreve INICIO na primeira fala e FIM na última")
    assert [(o["texto"], o["inicio"]) for o in r["ops"]] == [("INICIO", 2.0), ("FIM", 185.0)], r
    assert _q("ESCREVE ANTES PRONTA NA PRIMEIRA FALA")["ops"][0]["texto"] == "ANTES PRONTA"
    r = _q("primeiro escreve OPA depois bota uma tremida quando eu falar mofado")
    assert r["tipo"] == "confirmar" and [o["inicio"] for o in r["ops"]] == [26.75] * 2, r


def test_tem_pedido_nao_e_recusa(com_conferencia):
    assert _q("não precisa cortar nada só bota um zoom aqui")["ops"][0]["tipo"] == "zoom"
    assert _q("em vez de palmas bota risada")["tipo"] == "escolher"


def test_respostas_que_nao_faziam_sentido(com_conferencia):
    assert "emendas" in _q("transição em todas as emendas", "motorista")["pergunta"]
    assert _q("muda a cor da palavra destacada pra azul")["ops"][0]["chave"] == "legenda.cor_destaque"
    alto, baixo = _q("ANTES tá muito no alto"), _q("ANTES tá muito embaixo")
    assert "para baixo" in alto["resumo"] and "para cima" in baixo["resumo"]
    r = _q("treme a tela e fica vermelha quando eu falar merda", "motorista")
    assert not _direto(r) and all(o["op"] == "efeito.inserir" for o in _todas_ops(r)), r


def test_itens_contados_pedaco_e_dois_tempos(com_conferencia):
    r = _q("deixa os dois primeiros textos amarelos")
    assert [(o["id"], o["cor"]) for o in r["ops"]] == [("i1", "#FFD400"), ("i2", "#FFD400")], r
    r = _q("acelera esse pedaço até o fim do vídeo")
    assert {o["video"] for o in _todas_ops(r)} == {"V1"} and r["ops"][0]["inicio"] == 141.0, r
    assert [o["inicio"] for o in _todas_ops(_q("zoom em 1:00 depois em 2:00"))] == [60.0, 120.0]


# ------------------------------------------------------------------ modo "sempre perguntar antes"
def _confirma(frase, ctx):
    return I.interpretar(frase, {**ctx, "confirma_sempre": True})


def _todos_os_casos():
    casos, cx = M.carregar()
    for c in casos:
        yield c["frase"], M.montar_ctx(cx[c["contexto"]], c.get("muda"))
    for linha in BANCO.strip().split("\n"):
        p = linha.split(" | ")
        yield p[1], CTX[p[0]]


def test_sempre_perguntar_nada_sai_direto_e_as_acoes_sao_as_mesmas(com_conferencia):
    toques = 0
    for frase, ctx in _todos_os_casos():
        a, r = I.interpretar(frase, ctx), _confirma(frase, ctx)
        assert not _direto(r), (frase, r)
        assert _todas_ops(a) == _todas_ops(r), frase
        toques += _direto(a)
        for x in r["partes"] or [r]:
            if x["tipo"] == "confirmar" and x["ops"]:
                assert [b["id"] for b in x["botoes"]][:2] == ["aplicar", "nao"], x
                assert x["resumo"].endswith("Faço assim?") and "Entendi: " in x["resumo"], x
    assert toques > 100


def _falta_no_cartao(o, texto, ctx):
    n, falta = V.norma_sp(texto), []
    falta += [c for c in ("texto", "para") if o.get(c) and V.norma_sp(o[c]) not in n]
    cor = o.get("cor") or (o.get("valor") if str(o.get("chave")).startswith("legenda.cor") else None)
    if isinstance(cor, str) and V.norma(V.NOME_COR.get(cor, "outra cor"))[:-1] not in n:
        falta.append("cor")
    if o["op"].endswith(".inserir") and o.get("inicio") is not None and not o.get("inteiro"):
        t = A.para_final(ctx, o["video"], o["inicio"])
        if t is not None and I.mmss(t) not in texto and "inteiro" not in texto:
            falta.append("lugar")
    if o.get("chave") in ("legenda.tamanho", "legenda.altura") and "%" not in texto:
        falta.append("valor")
    if o.get("velocidade") and not re.search(r"\dx", texto):
        falta.append("velocidade")
    return falta


def test_sempre_perguntar_o_cartao_diz_tudo(com_conferencia):
    ruins = []
    for frase, ctx in _todos_os_casos():
        r = _confirma(frase, ctx)
        for x in r["partes"] or [r]:
            for o in x["ops"] if x["tipo"] == "confirmar" else ():
                falta = _falta_no_cartao(o, x["resumo"], ctx)
                if falta:
                    ruins.append((frase, falta, x["resumo"], o))
    assert not ruins, ruins[:5]


def test_sempre_perguntar_duvida_na_primeira_linha(com_conferencia):
    r = _confirma("bota um zoom em 1:00 girando", CTX["reforma"])
    linhas = r["resumo"].split("\n")
    assert linhas[0].startswith("Não entendi") and "girando" in linhas[0], r
    assert linhas[1] == "Entendi: pôr zoom em 1:00, no vídeo 1, por 2 segundos. Faço assim?", r


def test_sempre_perguntar_excecoes(com_conferencia):
    ctx = {**CTX["reforma"], "confirma_sempre": True}
    corta = I.interpretar("corta", ctx)
    assert I.completar(corta["guardado"], "de 1:00 a 1:10", ctx)["tipo"] == "confirmar"     # digitou fora do campo
    campo = I.completar(corta["guardado"], "de 1:00 a 1:10", {**ctx, "do_cartao": True})
    assert campo["tipo"] == "aplicado", campo                                             # no campo do próprio cartão
    r = I.completar(corta["guardado"], "tira a música", ctx)                              # pedido novo
    assert r["tipo"] == "confirmar" and r["ops"][0]["op"] == "musica.apagar", r
    zoom = I.interpretar("bota um zoom em 1:00", ctx)
    assert K.responder_pendencia(zoom, "sim") == {"opcao": "aplicar"}
    assert K.responder_pendencia(zoom, "sim, e bota um zoom em 2:00") is None
    assert not _direto(I.interpretar("sim, e bota um zoom em 2:00", ctx))
    assert not _direto(I.nao_era_isso("bota um zoom em 1:00", zoom, ctx))


def test_sempre_perguntar_desligado_e_igual(com_conferencia):
    for frase in ("bota um zoom em 1:00", "legenda verde", "tira os textos", "escreve OI e bota palmas em 1:00"):
        assert _q(frase) == _q(frase, confirma_sempre=False)


def test_excecao_no_plural_sem_todos_e_por_fala(com_conferencia):
    for frase in ("aumenta os textos exceto o ANTES", "aumenta todos menos o ANTES", "todos os textos em azul menos o ANTES"):
        assert [o["id"] for o in _todas_ops(_q(frase))] == ["i2"], frase
    assert not _todas_ops(_q("deixa os textos verdes tirando o FEIRA"))
    r = _q("corta tudo menos a primeira fala")
    assert r["resumo"].startswith("Deixar só de 0:02 a 0:04"), r


def test_nao_quero_isso_so_aquilo(com_conferencia):
    r = _q("não quero zoom só palmas")
    assert [o["op"] for o in _todas_ops(r)] == ["midia.inserir"], r


def test_menos_o_comeco_nao_e_o_primeiro_video(com_conferencia):
    r = _q("acelera o vídeo todo menos o começo", "motorista")
    assert r["tipo"] == "completar" and not r["ops"], r


# ------------------------------------------------------------------ pergunta aberta x pedido novo
_ABERTAS = ["escreve", "corta", "bota um som em 1:00", "bota um zoom quando eu falar abacaxi", "deixa a legenda",
            "muda a música", "tira do começo até"]


def _guardados(**mais):
    out = [(p, _q(p)) for p in _ABERTAS]
    assert all(r["guardado"] for _p, r in out)
    return [(p, r["guardado"], K.pede_texto(r)) for p, r in out]


@pytest.mark.parametrize("resposta,texto", [("escreve PARTIU", "PARTIU"), ("ESCREVE PARTIU", "PARTIU"),
                                            ("escreve partiu praia", "partiu praia"), ("bota escrito PARTIU", "PARTIU")])
@pytest.mark.parametrize("muda", [{}, {"do_cartao": True}, {"confirma_sempre": True}])
def test_escreve_x_respondendo_o_que_eu_escrevo(resposta, texto, muda, com_conferencia):
    g = _q("escreve")["guardado"]
    r = I.completar(g, resposta, {**CTX["reforma"], **muda})
    assert [o["texto"] for o in _todas_ops(r)] == [texto], r
    if muda:
        assert r["tipo"] == "confirmar" and r["resumo"].startswith(f"Vai aparecer: “{texto}”"), r
        assert r["resumo"].endswith("Escrevo?") and [b["id"] for b in r["botoes"]][:2] == ["aplicar", "nao"]


@pytest.mark.parametrize("frase", ["não quero mais esse texto", "NÃO QUERO MAIS ESSE TEXTO", "não quero texto"])
def test_nao_quero_texto_fecha_a_pergunta(frase, com_conferencia):
    r = _q("escreve")
    dita = K.responder_pendencia(r, frase)
    assert dita == {"opcao": "nao"} or not _todas_ops(I.completar(r["guardado"], frase, CTX["reforma"]))
    assert not _todas_ops(I.completar(r["guardado"], frase, CTX["reforma"]))


@pytest.mark.parametrize("frase", ["tira a música", "aumenta minha voz", "bota um zoom em 1:20", "tira o texto ANTES",
                                   "no texto ANTES coloca AGORA", "acelera o vídeo 2", "aumenta a legenda"])
def test_pedido_novo_com_pergunta_aberta_e_lido_do_zero(frase, com_conferencia):
    so = _todas_ops(_q(frase))
    assert so
    for p, g, _t in _guardados():
        assert _todas_ops(I.completar(g, frase, CTX["reforma"])) == so, p
        for campo in ({}, {"do_cartao": True}):
            r = I.completar(g, frase, {**CTX["reforma"], "confirma_sempre": True, **campo})
            assert not _direto(r) and _todas_ops(r) == so, (p, r)


def test_texto_que_nao_existe_com_pergunta_aberta_nao_apaga_outro(com_conferencia):
    for p, g, _t in _guardados():
        assert not _todas_ops(I.completar(g, "no texto R$ 99 coloca R$ 40", CTX["reforma"])), p


def test_varredura_pergunta_aberta_x_frase(com_conferencia):
    frases = list(dict.fromkeys(f for f, _c in _todos_os_casos()))[::23]
    for f in frases:
        so = _q(f)
        manda = V.norma_frase(f)[:1] and V.norma_frase(f)[0] in V.ACAO and K.pedido_inteiro(f) and _todas_ops(so)
        for p, g, _t in _guardados():
            assert not _direto(I.completar(g, f, {**CTX["reforma"], "confirma_sempre": True})), (p, f)
            r = I.completar(g, f, CTX["reforma"])
            if manda and not re.match("escrev|digit", V.norma(f)):
                assert not any(o["op"] == "texto.inserir" and V.norma_sp(o["texto"]) == V.norma_sp(f)
                               for x in r["partes"] or [r] if x["tipo"] == "aplicado" for o in x["ops"]), (p, f)


# ------------------------------------------------------------------ nome, ditado, cartão
def test_nome_de_som_igual_a_palavra_do_vocabulario(com_conferencia):
    proj = CTX["reforma"]["projeto"]
    palmas = next(x for x in proj["itens"] if x["tipo"] == "midia")
    som = {**palmas, "id": "i77", "nome": "Batida grave", "video": "V1", "inicio": 50.0, "fim": 53.0}
    com = {**proj, "itens": [*proj["itens"], som]}
    r = _q("tira a batida", projeto=com)
    assert r["tipo"] == "escolher" and {o["op"] for x in r["opcoes"] for o in x["ops"]} == {"item.apagar", "musica.apagar"}
    assert _todas_ops(_q("tira a batida grave", projeto=com)) == [{"op": "item.apagar", "id": "i77"}]
    assert _todas_ops(_q("tira a batida", projeto={**com, "musicas": []})) == [{"op": "item.apagar", "id": "i77"}]
    assert _todas_ops(_q("tira a música", projeto=com))[0]["op"] == "musica.apagar"


def _ditos(r):
    return [(o["texto"], round(o["inicio"])) for o in _todas_ops(r) if o["op"] == "texto.inserir"]


def test_ditado_nunca_perde_nem_repete_palavra(com_conferencia):
    from cortes_app.destaq import conferencia as C
    for w in sorted(w for w in V.ENCHE | C._ENFEITE if len(w) > 1 and w.isalpha())[::4] + ["bora", "fica", "depois"]:
        t = w.upper()
        for frase, quer in ((f"escreve {t} em 1:00", [(t, 60)]), (f"escreve OI em 0:03 e {t} em 0:08", [("OI", 3), (t, 8)]),
                            (f"escreve {t} em 0:03, OI em 0:08", [(t, 3), ("OI", 8)]),
                            (f"escreve OI e {t} em 1:00", [(f"OI e {t}", 60)])):
            assert _ditos(_q(frase)) == quer, frase


def test_menos_o_primeiro_texto_e_menos_do_2(com_conferencia):
    assert [o["id"] for o in _todas_ops(_q("tira todos os textos menos o primeiro"))] == ["i2"]
    assert [o["id"] for o in _todas_ops(_q("tira todos os textos menos o último"))] == ["i1"]
    for frase, quer in (("tira a legenda dos vídeos menos do 2", {"V1", "V3"}), ("palmas em todo vídeo menos no 1",
                                                                                {"V2", "V3"}),
                        ("legenda em todos os vídeos menos no segundo", {"V2"})):
        assert {o["video"] for o in _todas_ops(_q(frase, "motorista"))} == quer, frase
    assert not _todas_ops(_q("acelera menos o final"))


def test_dois_momentos_falados_e_legenda_toda(com_conferencia):
    r = _q("zoom no pedreiro e no mofado")
    assert sorted(o["inicio"] for o in _todas_ops(r)) == [26.75, 60.35], r
    r = _q("tira a legenda, depois bota um zoom aqui")
    assert [o["op"] for o in _todas_ops(r)] == ["regra.definir", "efeito.inserir"], r
    assert _q("em vez de ANTES escreve COMO ERA")["ops"] == [{"op": "texto.mudar", "id": "i1", "texto": "COMO ERA"}]


@pytest.mark.parametrize("frase,diz", [
    ("bota o vídeo 3 primeiro", "mudar a ordem para: vídeo 3, vídeo 1, vídeo 2"),
    ("aumenta o som do vídeo 2", "deixar o som mais alto no vídeo 2 inteiro"),
    ("corta o vídeo 2", "cortar o vídeo 2 inteiro"), ("tira a música", "tirar a música inteira “Batida leve”"),
    ("tira a legenda aqui", "esconder a legenda só de 4:45 a 4:47, no vídeo 1"),
    ("apaga o texto DIA 12", "apagar só o texto “DIA 12” (0:01) no vídeo 1"),
    ("apaga os textos", "2 mudanças: apagar o texto “DIA 12” (0:01) no vídeo 1; apagar o texto “META BATIDA”"),
    ("escreve BOA NOITE em 0:03 e em 0:08", "escrever “BOA NOITE” em 0:03 e em 0:08, no vídeo 1, por 2 segundos")])
def test_cartao_deixa_o_erro_visivel(frase, diz, com_conferencia):
    assert diz in _q(frase, "motorista", confirma_sempre=True)["resumo"]


def test_desfaz_com_cartao_aberto_fecha_o_cartao(com_conferencia):
    cartao = _q("bota um zoom em 1:00", confirma_sempre=True)
    for dito in ("desfaz", "desfaz isso", "cancela"):
        assert K.responder_pendencia(cartao, dito) == {"opcao": "nao"}
    assert K.responder_pendencia({**cartao, "ops": [], "botoes": [{"id": "desfazer"}]}, "desfaz") == {"opcao": "aplicar"}


def test_pergunta_sobre_o_estado_nao_vira_acao(com_conferencia):
    for frase in ("tá sem som o segundo vídeo?", "o segundo vídeo tá sem som?", "ficou cortado o final?"):
        assert not _todas_ops(_q(frase)), frase


def test_sim_e_outro_pedido_avisa(com_conferencia):
    for muda in ({}, {"confirma_sempre": True}):
        r = _q("sim e tira a música", **muda)
        assert r["tipo"] == "confirmar" and r["resumo"].startswith("Deixei o anterior sem fazer."), r


def test_extras_da_leva(com_conferencia):
    assert _q("junta os dois vídeos com um efeito")["tipo"] == "escolher"
    assert [o["inicio"] for o in _todas_ops(_q("corta o final a partir da palavra azulejo"))] == [85.35]
    assert len(_todas_ops(_q("câmera lenta nas duas pontas"))) == 2
