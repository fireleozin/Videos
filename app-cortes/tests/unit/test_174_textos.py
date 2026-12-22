"""1.7.4 — textos sem IA (gancho, títulos, descrição, capítulos) e a fala que fica no vídeo.

Todas as falas, nomes e números são inventados. O que cada parte prova está no nome do teste."""
import time

import pytest

import roteiros_neutros
from cortes_app import capitulos, comentario, editor_api, heuristica, heuristica_v1, pausas, selecionar, textos

CANAL = "papo"


def _cfg(tipo: str = "vlog", **canal) -> dict:
    return {"canal": CANAL, "canais": [{"id": CANAL, "nome": "Papo na varanda", "tipo": tipo, **canal}]}


# ================================================================== capítulos do canal do Danilo: iguais aos da 1.7.3
# saída da 1.7.3 publicada (commit 6987fd2) para gravações curtas que chegam sem nome de capítulo (narração, 4 vídeos)
OURO_SOLTOS_173 = [
    (["Bom dia, rapaziada, começando mais um dia.", "A meta de hoje é 400 reais.",
      "Vou mostrar quanto eu faturei hoje, deu 412 reais.", "Tamo junto, até amanhã."],
     ["Começando o dia", "A meta do dia", "Fechamento do dia", "Tamo junto, até amanhã"]),
    (["Agora eu vou mostrar quanto eu ganhei hoje.", "Quanto você acha que eu ganhei?",
      "Quanto será que eu faturei hoje?", "Chuta aí."],
     ["Agora eu vou mostrar quanto", "Quanto você acha que eu", "Quanto faturei?", "Quanto faturei? (2)"]),
    (["Olha onde eu vim parar, em Campinas.", "Não é fácil, 12 horas na rua por 300 reais.", "Errei o caminho de novo.",
      "Qual é o chute de vocês?"],
     ["Chegando em Campinas", "12h na rua", "Errei o caminho", "Quanto faturei?"])]


@pytest.mark.parametrize("falas,esperado", OURO_SOLTOS_173)
def test_ouro_capitulos_sem_nome_do_canal_de_motorista(falas, esperado):
    trs = {f"V{n}": roteiros_neutros.transcricao([f]) for n, f in enumerate(falas, 1)}
    item = {"trechos": [{"video": v, "inicio": 0.0, "fim": 20.0} for v in trs], "duracao": 80, "duracao_estimada": 80}
    assert [c["titulo"] for c in capitulos.montar(item, trs, _cfg("motorista"))["lista"]] == esperado


# ================================================================== voz do GPS num canal que não é de motorista
VOZ_DO_GPS = [
    "Em 300 metros, vire à direita na Rua Augusta.", "Siga para o sul na Avenida Brasil.", "Continue por 12 quilômetros.",
    "Continue em frente por 5 quilômetros.", "Use as duas faixas da direita para pegar a saída 20 para a BR-116.",
    "Na rotatória, pegue a segunda saída.", "Mantenha-se à esquerda.", "Mantenha a direita na bifurcação.",
    "Pegue a rampa de acesso para a BR-101.", "O seu destino está à direita.", "O destino estará à sua direita.",
    "Você chegou ao seu destino.", "Radar de velocidade à frente.", "Radar reportado à frente.",
    "Polícia reportada à frente.", "Perigo reportado à frente.", "Você está na rota mais rápida, apesar do trânsito.",
    "Vire levemente à direita.", "Em 800 metros, saia à direita.", "Em 2 quilômetros, pegue a saída 45.",
    "Há um congestionamento de 15 minutos à frente.", "Vire à esquerda", "Siga em frente", "Rota recalculada",
    "Em 300 metros, vire à direita na Avenida Paulista", "Faça o retorno assim que possível.", "Depois, vire à esquerda.",
    "Vire à direita e depois vire à esquerda.", "Em 1,5 km, vire à direita na Av. Brasil.",
    "Siga na direção norte na Rua XV de Novembro.", "Na próxima rotatória, pegue a primeira saída.",
    "Vire à direita e, em seguida, vire à esquerda.", "Em 400 metros, siga em frente na rotatória.",
    "Mantenha-se na faixa da esquerda.", "Retorne assim que possível.", "Atenção, radar de velocidade à frente.",
    "Lembre-se de usar o cinto de segurança."]
FALA_DE_GENTE = [
    "A gente chegou ao destino depois de 21 dias na estrada!",
    "Depois de 21 dias na estrada a gente chegou ao destino, eu não acredito!",
    "O ônibus chegou ao destino com três horas de atraso.", "Finalmente a encomenda chegou ao seu destino.",
    "Siga em frente, não desista dos seus sonhos.", "Seu destino está nas mãos de Deus.",
    "Seu destino fica mais claro quando você para de fugir.", "Faça o retorno com o médico em 30 dias.",
    "Faça um retorno por semana nos primeiros meses.", "Pegue a saída mais difícil, é nela que você cresce.",
    "Vire à direita na padaria e a loja é a terceira, não tem erro nenhum.", "Continue na via sacra, minha gente.",
    "Vire à esquerda agora, vira, vira, isso!", "Vire a massa e deixe mais dez minutos.",
    "Siga a receita direitinho que dá certo.",
    "Agora vire o volante todo para a direita e solte a embreagem devagar.",
    "A gente chegou ao destino e a casa é melhor do que nas fotos.", "Continue mexendo até engrossar.",
    "Entre e fique à vontade.", "Siga em frente!", "Siga para o norte da ilha que lá é mais vazio.",
    "Mantenha a direita da massa sempre molhada.", "Você está na rota mais rápida pro sucesso.",
    "Lembre-se de usar o cinto que eu te dei.", "Siga na estrada da vida com fé."]


def _gps(texto: str) -> list:
    return [f["gps"] for f in heuristica.frases(roteiros_neutros.transcricao([texto]), tema=None, neutro=True)]


@pytest.mark.parametrize("texto", VOZ_DO_GPS)
def test_voz_do_gps_nunca_vira_fala(texto):
    assert _gps(texto) == [True]


@pytest.mark.parametrize("texto", FALA_DE_GENTE)
def test_fala_que_lembra_o_gps_fica_no_video(texto):
    assert not any(_gps(texto))


def _segmento_so(frases: list, pausa: float = 0.0) -> dict:
    """Um segmento só do Whisper com várias frases coladas (é assim que ele costuma devolver)."""
    pal, t = [], 0.4
    for f in frases:
        for w in f.split():
            pal.append([round(t, 2), round(t + 0.33, 2), w, 0.95])
            t += 0.37
        t += pausa
    return {"palavras": pal, "segmentos": [{"ini": 0.4, "fim": round(t, 2), "texto": " ".join(frases)}], "duracao": t + 1}


def test_segmento_com_gps_e_fala_perde_so_a_frase_do_gps():
    tr = _segmento_so(["Olha essa vista, que coisa linda!", "Em 300 metros, vire à direita na Rua Augusta.",
                       "A gente chegou ao destino, eu não acredito!"])
    fs = heuristica.frases(tr, tema=None, neutro=True)
    assert [(f["texto"], f["gps"]) for f in fs] == [
        ("Olha essa vista, que coisa linda!", False), ("Em 300 metros, vire à direita na Rua Augusta.", True),
        ("A gente chegou ao destino, eu não acredito!", False)]
    # os cortes feitos com IA usam a mesma regra (o corte não começa nem avança para a voz do GPS)
    idx = selecionar._palavras_gps({"id": "V1", "transcricao": tr, "_neutro": True})
    assert sorted(idx) == list(range(fs[1]["w0"], fs[1]["w1"] + 1))


def test_edicao_fica_com_a_chegada_e_pula_a_voz_do_gps():
    """O trecho emocionante da viagem sumia inteiro por causa de "chegou ao destino"."""
    tr = _segmento_so(["Hoje é o último dia da viagem.", "Em 300 metros, vire à direita na Rua Augusta.",
                       "Depois de 21 dias na estrada a gente chegou ao destino, eu não acredito!", "Eu tô chorando aqui."])
    v = {"id": "V1", "transcricao": tr, "duracao": tr["duracao"], "_neutro": True}
    cenas = heuristica_v1.escolher_edicao([v], {})["cenas"]
    gps = selecionar._palavras_gps(v)
    for k, w in enumerate(tr["palavras"]):
        ficou = any(c["inicio"] <= w[0] and w[1] <= c["fim"] + 0.01 for c in cenas)
        assert ficou is (k not in gps), (w, cenas)
    assert not [c for c in cenas for k in gps if c["inicio"] < tr["palavras"][k][1] - 0.01
                and c["fim"] > tr["palavras"][k][0] + 0.01]


# ================================================================== o que um canal neutro escreve (título, gancho, descrição)
def _plano(falas: list, duracao_min: float = 1800.0) -> tuple:
    """(cortes + sugestões, edição) do modo sem IA para gravações com estas falas."""
    cfg = _cfg()
    saida = []
    for minimo in (duracao_min, 0.0):
        vids = roteiros_neutros.videos(falas, minimo)
        heuristica.marcar_neutros(vids, cfg)
        saida.append(vids)
    extras: list = []
    cortes = heuristica.escolher(saida[0], cfg, extras) + extras
    return cortes, heuristica.escolher_edicao(saida[1], cfg)


def _publico(cortes: list, ed: dict) -> list:
    return [t for c in cortes for t in (c["titulo_gancho"], *c["ganchos_alternativos"], c["descricao"])] + \
        [*ed["titulos"], ed["descricao"]] + [c["capitulo"] for c in ed["cenas"]]


@pytest.fixture(autouse=True)
def _sem_midia(monkeypatch):
    """As falas são inventadas: não há arquivo de vídeo para medir o volume."""
    monkeypatch.setattr(pausas, "energia", lambda *a, **k: None)
    monkeypatch.setattr(pausas, "fala_vad", lambda *a, **k: [])


# ---- nome de gente: certo nunca, duvidoso só se não houver outra frase, assunto do vídeo pode
NOME_CERTO = [
    "Claudionei nunca pagou uma hora extra pra ninguém.", "Kauany bebeu demais e caiu dentro da piscina de roupa.",
    "Ontem Wanderlei apareceu aqui em casa sem avisar.", "Ontem eu fui no aniversário da Kauany e foi um desastre.",
    "Wanderlei Aparecido da Silva.", "O Edinelson consertou tudo.", "A mãe da Rutileia chorou.", "Seu Antenor chegou cedo.",
    "O Paulinho caiu da cadeira!", "Sheila pediu a conta e sumiu.", "O padre Antenor brigou com o noivo.",
    "Cleiton caiu da escada."]
NOME_TALVEZ = ["O Neymar voltou a treinar com bola hoje.", "O Fusca pegou de primeira.", "Hoje Tainara ganhou o prêmio.",
               "Tainara, conta essa história pra gente.", "Mostra o seu Galaxy pra eles.", "Tainara e Dorival pediram desculpa no portão.",
               "claudionei nunca pagou uma hora extra pra ninguém"]
NAO_E_NOME = [
    "Paguei 45 reais nessa pipoca!", "Paguei foi caro demais.", "Sete anos naquela empresa, sete anos!",
    "Ninguém pagou a conta.", "Chegamos, olha isso!", "Total, total.", "Olha onde eu vim parar, no meio do deserto do Atacama!",
    "A gente almoçou no Epcot e a conta deu 90 dólares!", "Custou 300 reais entre 2023 2024.",
    "Esse celular é de 2019 e custou 1200 reais.", "O WhatsApp é 100% de graça.", "O número da casa é um mistério.", "em março eu mudei de casa e gastei 600 reais"]
DADO_PESSOAL = ["O telefone é 11 9", "8765 4321, pode chamar.", "O número é onze, nove, oito sete meia cinco.",
                "Número 1450, bem no centro.", "Fica na Rua Marechal Deodoro.", "Manda pix para fulano@exemplo.com hoje.",
                "Pode ligar no 3456-7890.", "A senha era o ano que eu nasci.", "Minha filha estuda na Escola Santos Dumont.",
                "Manda e-mail para doces arroba gmail ponto com.", "Me chama no 11 98765.4321."]


def test_niveis_do_que_pode_ser_escrito():
    cfg = _cfg()
    assert [t for t in NOME_CERTO + DADO_PESSOAL if heuristica.nivel_publico(t, cfg) != 0] == []
    assert [t for t in NOME_TALVEZ if heuristica.nivel_publico(t, cfg) != (2 if "seu Galaxy" in t else 1)] == []
    assert [t for t in NAO_E_NOME if heuristica.nivel_publico(t, cfg) != 2] == []


CHEFE = ["Eu pedi demissão hoje e vou contar tudo pra vocês.", "Claudionei nunca pagou uma hora extra pra ninguém.",
         "Sete anos naquela empresa, sete anos!", "Eu levantei, peguei a minha bolsa e fui embora.",
         "Agora eu vou abrir o meu próprio salão e eu tô morrendo de medo.", "Quem já passou por isso sabe como é."]
AMIGA = ["Ontem eu fui no aniversário da Kauany e foi um desastre.", "Kauany bebeu demais e caiu dentro da piscina de roupa.",
         "Todo mundo achou que era brincadeira, mas ela não sabe nadar!", "Eu pulei de sapato e tudo pra ajudar.",
         "No final a gente riu, mas foi um susto enorme.", "Ela pediu pra ninguém postar nada."]


@pytest.mark.parametrize("falas,nome", [(CHEFE, "claudionei"), (AMIGA, "kauany")])
def test_nome_sem_artigo_nao_vira_titulo_nem_descricao(falas, nome):
    cortes, ed = _plano([falas])
    assert cortes
    assert not [t for t in _publico(cortes, ed) if nome in t.lower()]
    assert ed["titulos"][0] != textos.EDICAO_RESERVA["titulos"][0]           # e o título continua saindo da fala


def test_nome_em_duvida_fica_por_ultimo_e_nunca_na_descricao():
    falas = ["Tainara abriu a porta e já começou a gritaria!", "Todo mundo da rua saiu pra ver, foi uma vergonha!",
             "Eu fiquei quieta atrás da cortina.", "No fim eles fizeram as pazes no portão.",
             "Eu ri tanto que quase apanhei junto.", "Amanhã tem festa lá e eu vou."]
    cortes, ed = _plano([falas])
    assert "Tainara" not in cortes[0]["titulo_gancho"] + cortes[0]["descricao"] + ed["titulos"][0] + ed["descricao"]


def test_assunto_do_canal_nao_e_tratado_como_pessoa():
    """Canal de futebol: quase toda frase é "O Neymar…". Saía "Olha no que deu" em todos os cortes."""
    jogo = [["O Neymar voltou a treinar com bola hoje.", "O Endrick entrou e em cinco minutos mudou o jogo!",
             "O Neymar quer a camisa dez de volta.", "O Ancelotti não gostou nada da entrevista.",
             "O Neymar merece ser titular, isso não se discute.", "O Raphinha falou que o grupo tá fechado."],
            ["O Messi fez três gols ontem, três!", "O Mbappé não marcou e a imprensa caiu em cima.",
             "O Haaland quebrou mais um recorde absurdo.", "O Guardiola inventou de novo e perdeu de novo.",
             "O Memphis tá jogando muita bola, tem que respeitar.", "O Garro voltou e o time mudou de cara."]]
    cortes, ed = _plano(jogo)
    ganchos = [c["titulo_gancho"] for c in cortes]
    assert len(ganchos) >= 2 and len(set(ganchos)) == len(ganchos)
    assert not set(ganchos) & set(textos.GANCHOS_RESERVA) and all(c["ganchos_alternativos"] for c in cortes)
    assert ed["titulos"][0] not in textos.EDICAO_RESERVA["titulos"]
    lote = heuristica.contexto_do_lote([roteiros_neutros.transcricao(g) for g in jogo], _cfg())
    assert "neymar" in lote["assuntos"] and heuristica.nivel_publico(jogo[0][0], _cfg(), lote) == 2


@pytest.mark.parametrize("fala,gancho", [
    ("O Neymar voltou a treinar com bola hoje.", "O Neymar voltou a treinar com bola hoje"),
    ("O Neymar voltou a treinar. Que susto que a torcida levou!", "Que susto que a torcida levou!"),
    ("Em 300 metros, vire à direita. Olha que vista linda!", "Olha que vista linda!"),
    ("Agora eu vou falar com vocês sobre uma coisa que me incomoda muito. Eu odeio fila!", "Eu odeio fila!"),
    ("Claudionei nunca pagou uma hora extra pra ninguém.", "Meu corte")])
def test_corte_feito_a_mao_segue_as_mesmas_regras(fala, gancho):
    assert editor_api._gancho_sem_ia(fala, _cfg()) == gancho


def test_quem_foi_apresentado_como_pessoa_nao_vira_assunto():
    falas = ["A minha amiga Tainara chegou.", "A Tainara trouxe um bolo.", "A Tainara contou uma piada.", "A Tainara riu."]
    lote = heuristica.contexto_do_lote([roteiros_neutros.transcricao(falas)], _cfg())
    assert "tainara" in lote["nomes"] and "tainara" not in lote["assuntos"]
    assert [heuristica.nivel_publico(f, _cfg(), lote) for f in falas] == [0, 0, 0, 0]


NOME_SEM_ARTIGO = [
    "Paulo gastou todo o nosso dinheiro em aposta, foram 12 mil reais!", "O meu primo Paulo caiu da escada.",
    "PAULO GASTOU TODO O NOSSO DINHEIRO!", "paulo gastou todo o nosso dinheiro em aposta", "Marco sumiu com o dinheiro da festa.",
    "Eu fui pra São Paulo com Paulo e ele sumiu.", "Eu briguei com Alana na frente de todo mundo!",
    "Eu nunca mais empresto dinheiro pra Alícia.", "Todo mundo viu Augusto beijando a prima dela.", "A gente foi sem Tainara mesmo."]
LUGAR_MARCA_E_FE = [
    "Eu fui pra São Paulo de ônibus e gastei 90 reais!", "são paulo é a cidade mais cara que eu já conheci", "SÃO PAULO É CARA DEMAIS, GENTE!",
    "A gente saiu por São Paulo e se perdeu.", "Eu mudei pra Santa Catarina em 2019 e nunca mais voltei!",
    "Eu nasci em São José dos Campos e nunca vi neve.", "Eu fui pra João Pessoa de carro e valeu cada parada!", "Março foi o pior mês da loja.", "Eu acho que Deus tem um plano pra cada um.",
    "Eu rodei a Bahia e Minas em 20 dias!", "Esse bolo com Nutella custa 12 reais pra fazer.", "Eu troquei Honda por Yamaha e me arrependi.",
    "Eu fui pra Itacaré com 200 reais no bolso!", "O problema é que Quando eu cheguei já tinha acabado.", "Eu passei no Enem e chorei muito."]


def test_nome_sem_artigo_so_aparece_se_nao_houver_outra_frase():
    """"São Paulo" na lista de lugares liberava todo Paulo; e "com Alana", "pra Alícia" não acendiam nenhuma dúvida."""
    cfg = _cfg()
    assert [t for t in NOME_SEM_ARTIGO if heuristica.nivel_publico(t, cfg) == 2] == []
    assert [heuristica.nivel_publico(t, cfg) for t in NOME_SEM_ARTIGO[:3]] == [0, 0, 0]
    assert [t for t in LUGAR_MARCA_E_FE if heuristica.nivel_publico(t, cfg) != 2] == []


def test_canal_do_proprio_paulo_pode_escrever_paulo():
    fala = "Paulo gastou 300 reais nesse forno!"
    for cfg in (_cfg(nome="Paulo na cozinha"), _cfg(nomes_liberados=["Paulo"]), _cfg(nomes_liberados=["Paulo Ricardo"])):
        assert heuristica.nivel_publico(fala, cfg) == 2, cfg
    assert heuristica.nivel_publico(fala, _cfg(nome="Receitas de São Paulo")) == 0


VIZINHA = ["A Kethlen do apartamento de cima não deixa ninguém dormir.", "Ontem a Kethlen jogou água na minha roupa limpa!",
           "Eu já falei com o síndico umas dez vezes.", "O síndico multou a Kethlen em 300 reais e ela riu.",
           "Agora eu tô procurando outro lugar pra morar, eu desisto.", "Três anos nesse prédio e eu nunca vi nada igual!"]


def test_vizinha_que_aparece_na_historia_inteira_nao_e_assunto():
    """Dita em 3 frases, virava "assunto do vídeo" e saía no gancho, nos títulos, na descrição e no capítulo."""
    lote = heuristica.contexto_do_lote([roteiros_neutros.transcricao(VIZINHA)], _cfg())
    assert "kethlen" not in lote["assuntos"]
    cortes, ed = _plano([VIZINHA])
    assert cortes and "kethlen" not in " ".join(
        [c["titulo_gancho"] + c["descricao"] for c in cortes] + ed["titulos"] + [ed["descricao"]] + [c["capitulo"] for c in ed["cenas"]]).lower()


def test_reservas_sem_numero_e_sem_pergunta_colada():
    usados: set = set()
    for lista in (None, textos.HISTORIAS_RESERVA):
        saiu = []
        for _ in range(20):
            saiu.append(textos.reserva_livre(usados, lista))
            usados.add(saiu[-1].lower())
        assert len(set(saiu)) == 20 and not [t for t in saiu if "(" in t] and max(map(len, saiu)) <= textos.LIMITE
    # família contando uma doença em 7 gravações: saía "Uma história que merece ser ouvida (2): você já passou por isso?"
    frases = ["A minha mãe descobriu o câncer em março, no exame de rotina.", "Ela perdeu o cabelo em três semanas e eu chorei escondida.",
              "O remédio dela custava 4 mil reais por mês, gente.", "A minha tia vendeu o carro pra pagar a cirurgia dela.",
              "Ela tá devendo três meses de aluguel até hoje.", "O marido dela foi embora no meio do tratamento, acredita?",
              "O salário dela não dava nem pro ônibus do hospital.", "Meu pai teve depressão e parou de sair do quarto."]
    cortes, _ = _plano([frases[k:] + frases[:k] + frases for k in range(7)])
    assert sum(bool(c.get("exige_consentimento")) for c in cortes) > 4          # mais que as 4 frases de antes
    textos_ = [t for c in cortes for t in (c["titulo_gancho"], c["descricao"])]
    assert not [t for t in textos_ if "(2)" in t or ": você já passou por isso?" in t]
    for campo in ("titulo_gancho", "descricao"):
        assert len({c[campo] for c in cortes}) == len(cortes)


@pytest.mark.parametrize("tipo,um,dois", [
    ("vlog", "Parte 1 · a parte 2 sai às 21h · O bolo caiu.", "Parte 2 · a parte 1 está no perfil · E deu certo."),
    ("motorista", "PARTE 1 · A PARTE 2 SAI ÀS 21H · O bolo caiu.", "PARTE 2 · A PARTE 1 ESTÁ NO PERFIL · E deu certo.")])
def test_corte_em_partes_em_letra_normal_so_fora_do_canal_de_motorista(tipo, um, dois):
    cfg = dict(_cfg(tipo), horarios=["18:00", "21:00"])
    cortes = [{"id": f"C{n}", "titulo_gancho": "x", "descricao": d, "forca": 50 + n, "aprovado": True, "parte": {"n": n, "de": 2, "grupo": "g"}}
              for n, d in ((1, "O bolo caiu."), (2, "E deu certo."))]
    for _ in range(3):                                          # refeito a cada agendamento, sem acumular
        cortes = sorted(selecionar.agendar(cortes, cfg), key=lambda c: c["id"])
        selecionar.anunciar_partes(cortes, cfg)
    assert [c["descricao"] for c in cortes] == [um, dois]
    # lote que a versão anterior deixou em maiúsculas: troca o recado, não soma outro
    cortes[0]["descricao"] = "PARTE 1 · A PARTE 2 SAI ÀS 18H · O bolo caiu."
    assert selecionar.anunciar_partes(cortes, cfg)[0]["descricao"] == um
    cortes[1]["horario"] = "09:00"
    assert ("às 9h" if tipo == "vlog" else "ÀS 09H") in selecionar.anunciar_partes(cortes, cfg)[0]["descricao"]
    cortes[1]["horario"] = ""
    assert ("sai hoje" if tipo == "vlog" else "SAI HOJE") in selecionar.anunciar_partes(cortes, cfg)[0]["descricao"]


def test_reserva_nunca_se_repete_no_lote():
    usados: set = set()
    for _ in range(30):
        usados.add(textos.reserva_livre(usados).lower())
    assert len(usados) == 30
    # a mesma frase o vídeo inteiro: um corte fica com ela, o outro não repete
    cortes, _ = _plano([["Ficou muito bom esse bolo de chocolate!"] * 12] * 2)
    ganchos = [c["titulo_gancho"] for c in cortes]
    assert len(ganchos) >= 2 and len(set(ganchos)) == len(ganchos)
    assert not [c for c in cortes if c["titulo_gancho"] in c["ganchos_alternativos"]]


# ---- não afirmar o que a pessoa não disse
def _gerar(*falas: str) -> dict:
    fs = [{"texto": t, "gps": False, "pos": 1.0, "neg": 0.0} for t in falas]
    return textos.gerar({"texto": " ".join(falas), "lex": {"humor": True}, "risada": 0.9, "frases": fs}, "", None)


def _tudo(g: dict) -> str:
    return " | ".join([g["gancho"], *g["alternativos"], *g["extras"], g["descricao"]])


@pytest.mark.parametrize("fala", [
    "No ano passado eu faturei 65 mil reais como MEI.", "No total do mês eu faturei 48 mil reais, foi o nosso recorde.",
    "A minha meta é juntar 10 mil reais até dezembro.", "A minha meta é perder 20 quilos até o casamento da minha irmã.",
    "A minha meta é passar em medicina na federal.", "Hoje faz um ano que eu bati a meta de 20 mil reais.",
    "Nessa semana eu faturei 900 reais."])
def test_do_dia_so_quando_a_pessoa_falou_do_dia(fala):
    g = _gerar(fala, "Muita gente acha que é fácil, mas não é.")
    assert "do dia" not in _tudo(g).lower() and "hoje?" not in _tudo(g).lower(), g
    assert textos.capitulo(fala, "", None) == ""


def test_do_dia_quando_foi_dito():
    g = _gerar("Hoje eu faturei 900 reais só em corte e barba.", "O aluguel do salão é 2 mil reais.")
    assert g["gancho"].startswith("Hoje eu faturei 900 reais")               # a fala vem antes do molde…
    assert "O resultado do dia: R$ 900" in g["alternativos"]                 # …e o valor é o da mesma frase
    assert textos.capitulo("Hoje a meta da loja é vender 3 mil reais.", "", None) == "A meta do dia"
    assert textos.capitulo("Fechamento do dia, deu 300 reais.", "", None) == "O resultado do dia"


def test_corte_da_vida_de_outra_pessoa_nao_diz_ele():
    falas = ["Hoje ela tocou o sino e acabou o tratamento!", "Foram seis meses e a gente não dormia.",
             "A minha mãe teve câncer no ano passado.", "Eu nunca chorei tanto na minha vida.",
             "A enfermeira chorou junto com a gente.", "Ela pediu um pastel de feira para comemorar."]
    cortes, _ = _plano([falas])
    privados = [c for c in cortes if c.get("exige_consentimento")]
    assert privados
    for c in privados:
        assert c["titulo_gancho"] in textos.HISTORIAS_RESERVA and "história dele" not in c["titulo_gancho"]
        assert not c["descricao"].isupper()
        assert comentario.sugerir(c, "", "s1") == "Já passou por algo parecido? Conta aqui embaixo 👇"


# ---- cumprimento não sobra pela metade na descrição
ABERTURAS_DESC = {
    "Bom dia gente, hoje eu vou ensinar vocês a fazer pão caseiro.": "Hoje eu vou ensinar vocês a fazer pão caseiro.",
    "Bom dia, bom dia! Olha onde a gente acordou hoje.": "Olha onde a gente acordou hoje.",
    "E aí galera, hoje é dia de treinar costas!": "Hoje é dia de treinar costas!",
    "E aí galera, beleza? Chegou o celular novo!": "Chegou o celular novo!",
    "Olá meninas, hoje eu trouxe uma bolsa de crochê.": "Hoje eu trouxe uma bolsa de crochê.",
    "Bom, eu achei que ficou lindo demais.": "Eu achei que ficou lindo demais.",
    "Bom demais esse pão, olha isso!": "Bom demais esse pão, olha isso!",
    "E aí, tudo certo? Hoje tem mudança.": "Hoje tem mudança.",
    "Olá pessoal do canal, hoje eu trouxe um tapete.": "Hoje eu trouxe um tapete.",
    "Oi oi gente, cheguei com novidade!": "Cheguei com novidade!",
    "Pessoal, bom dia, hoje é dia de feira.": "Hoje é dia de feira.",
    "Bom dia pra quem acordou às quatro da manhã.": "Bom dia pra quem acordou às quatro da manhã.",
    "Aí eu fui lá e comprei 30 pães de uma vez só!": "Eu fui lá e comprei 30 pães de uma vez só!",
    "A primeira coisa é a calda, tá? Uma xícara de açúcar na panela.": "A primeira coisa é a calda. Uma xícara de açúcar na panela."}


@pytest.mark.parametrize("fala,esperado", ABERTURAS_DESC.items())
def test_descricao_da_edicao_sem_cumprimento_pela_metade(fala, esperado):
    resto = ["Isso aqui rende uns quatro pães grandes.", "O segredo é não ter pressa com o fermento."]
    fs = heuristica.frases(roteiros_neutros.transcricao([fala, *resto]), tema=None, neutro=True)
    assert textos.frase_dita(fala) == esperado
    d = textos.edicao_da_fala(fs)["descricao"]
    assert not d.startswith(("Dia", "Aí ", "Beleza")) and "!." not in d and d[0].isupper(), d
    assert "Tudo." not in d and "Do canal" not in d, d


# ---- gancho não acaba no ar nem parte um número
GANCHO_INTEIRO = {
    "Agora eu vou falar com vocês sobre remédio, que muita gente tem medo.": "Agora eu vou falar com vocês sobre remédio",
    "No meu primeiro ano de empresa eu faturei 2 milhões de reais.": "Eu faturei 2 milhões de reais",
    "Eu comprei essa casa por cento e oitenta e cinco mil reais em dois mil e dezenove.": "Eu comprei essa casa…",
    "Na final eu peguei um cara que era 10 quilos mais pesado.": "Na final eu peguei um cara…",
    "Serviço de 80 reais que o cara ia pagar 600 na concessionária.": "",
    "O iPhone custa 9 mil e o Galaxy custa 8 mil e quinhentos.": "O iPhone custa 9 mil",
    "No terceiro dia a corrente quebrou no meio do nada mesmo.": "No terceiro dia a corrente quebrou…",
    "Hoje chegou um cachorro que engoliu uma meia inteira de lã!": "Hoje chegou um cachorro…",
    "Eu nunca soube o nome dela, mas eu nunca esqueci o que ela fez.": "Eu nunca soube o nome dela",
    "Hoje a gente vai conhecer a Disney de Orlando pela primeira vez!": "Hoje a gente vai conhecer a Disney…",
    "Quanto tempo você acha que leva pra aprender inglês sozinho em casa?": "",
    "O problema é que eu não sabia que tinha que declarar o imposto.": "",
    "Me fala nos comentários a sua cena favorita!": "",
    "Agora eu vou falar com vocês sobre uma coisa que me incomoda muito nessa cidade.": "",
    "O meu vizinho chama.": "", "Olha isso, olha isso, olha isso!": "", "Meu Deus do céu, gente!": "",
    "Meu Deus do céu, que bolo lindo!": "Meu Deus do céu, que bolo lindo!",
    # cortada no meio: as reticências dizem que continua, e nunca depois de "que isso", "naquela", "todo mundo", "parecia"
    "Olha esse brilho, não é possível que isso custou 12 reais!": "Olha esse brilho, não é possível…",
    "Imagina se eu tivesse parado naquela semana em que deu tudo errado?": "Imagina se eu tivesse parado…",
    "Agora vem a parte que quase todo mundo erra na hora de assar.": "Agora vem a parte…",
    "Foi dizer não para um contrato que parecia perfeito no papel.": "Foi dizer não para um contrato…",
    "Você sabia que abrir o forno faz o bolo murchar na hora?": "Você sabia que abrir o forno…",
    "Ninguém contou para o noivo que o bolo tinha caído no caminho.": "Ninguém contou para o noivo…",
    "Aquela foi a primeira vez que a minha mãe viu neve de perto.": "Aquela foi a primeira vez…",
    "Depois que eu parei de tomar refrigerante a minha pele mudou.": "Depois que eu parei de tomar refrigerante…",
    "A diferença entre o pincel barato e o caro aparece só no acabamento.": "A diferença entre o pincel barato…",
    "Eu jurava que essa porta abria para fora e empurrei com toda força.": "Eu jurava que essa porta abria para fora",
    "Fechamento do dia: pernas doendo e coração cheio de novo, gente.": "",
    "Ninguém acreditava que aquele cachorro velhinho ia ganhar uma família.": "",
    # a ideia fechou antes do corte: sem reticências
    "Meu tio levantou, jogou o prato na parede e foi embora.": "Meu tio levantou, jogou o prato na parede",
    "A costureira cobrou trinta reais e deixou o vestido parecendo novo.": "A costureira cobrou trinta reais",
    "Muita gente reprova porque fica nervosa e acelera demais.": "Muita gente reprova porque fica nervosa"}


@pytest.mark.parametrize("fala,gancho", GANCHO_INTEIRO.items())
def test_gancho_nao_fica_pela_metade(fala, gancho):
    fr = {"texto": fala, "gps": False, "pos": 0.0, "neg": 0.0}
    assert textos._fortes_neutro({"frases": [fr]}) == ([gancho] if gancho else [])


def _frases_variadas() -> list:
    """Todas as falas inventadas dos testes, e cada uma sem as primeiras palavras (começos e tamanhos diferentes)."""
    base = [f for t in roteiros_neutros.FALAS.values() for v in t for f in v] + list(GANCHO_INTEIRO) + list(ABERTURAS_DESC) + FALA_DE_GENTE
    return [" ".join(f.split()[k:]) for f in base for k in range(0, 4) if len(f.split()) > k + 3]


@pytest.mark.parametrize("limite", [30, textos.LIMITE, textos.LIMITE_TITULO_EDICAO])
def test_frase_cortada_acaba_em_reticencias_e_cabe_no_limite(limite):
    """O corte no meio da ideia é o único que leva "…", e elas contam no tamanho (o gancho é a letra grande do vídeo)."""
    vistas = {"cortada": 0, "parte": 0, "inteira": 0}
    for f in _frases_variadas():
        g, situacao = textos._recortar(f, limite)
        if situacao == "quebrada":
            continue
        vistas[situacao] += 1
        assert g.endswith("…") is (situacao == "cortada") and "……" not in g and ".…" not in g, (f, g)
        assert len(g) <= (limite if situacao == "cortada" else limite + 4), (f, g)
        if situacao == "cortada":
            ps = [textos._so_palavra(w) for w in g.split()]
            assert ps[-1] not in {"naquela", "naquele", "parecia", "que", "de", "e", "a", "o"} and ps[-2:] not in (
                ["que", "isso"], ["todo", "mundo"]), (f, g)
            ultima = max((k for k, p in enumerate(ps) if p == "que"), default=None)
            assert ultima is None or textos._verbos(ps[ultima + 1:]) or "olha" in ps, (f, g)
    assert min(vistas.values()) > 10, vistas


def test_reticencias_ficam_no_gancho_e_nao_no_capitulo():
    fala = "Hoje a gente vai arrumar o quarto do bebê que chega em março."
    assert _gerar(fala)["gancho"].endswith("…")
    assert "…" not in heuristica.nome_de_capitulo([fala]) and textos.limpar(fala, neutro=True)[-1] != "…"
    # a fala que já veio com reticências do Whisper não ganha outras
    assert textos._recortar("Eu fui lá na loja e...")[0] == "Eu fui lá na loja…"


# ---- "né?", "tá?", "entendeu?" no fim: a frase é afirmação, e o "?" era da muleta
FIM_COM_MULETA = {
    "Rende doze pedaços e custa menos de dez reais, tá?": "Rende doze pedaços e custa menos de dez reais.",
    "É uma receita da minha avó, né?": "É uma receita da minha avó.",
    "Ele nunca me pagou os 500 reais, entendeu?": "Ele nunca me pagou os 500 reais.",
    "Ficou muito bom esse bolo, né gente?": "Ficou muito bom esse bolo.",
    "A massa não pode ficar mole, certo, pessoal?": "A massa não pode ficar mole.",
    "Você acha que ficou bom?": "Você acha que ficou bom?", "Quanto você acha que eu gastei?": "Quanto você acha que eu gastei?",
    "Será que ficou bom, né?": "Será que ficou bom?", "Vai dar certo?": "Vai dar certo?",
    "Será que deu certo?": "Será que deu certo?", "O forno está ligado?": "O forno está ligado?"}


@pytest.mark.parametrize("fala,esperado", FIM_COM_MULETA.items())
def test_muleta_no_fim_nao_vira_pergunta(fala, esperado):
    assert textos.frase_dita(fala) == esperado


# ---- cumprimento com enfeite sai inteiro; sem a vírgula, o assunto fica
CUMPRIMENTO_LONGO = {
    "Oi, minha gente bonita, hoje eu vou fazer um bolo de fubá.": "Hoje eu vou fazer um bolo de fubá.",
    "Bom dia meninas lindas do meu coração, hoje tem novidade.": "Hoje tem novidade.",
    "Fala galera que curte carro, hoje tem Fusca.": "Hoje tem Fusca.",
    "Fala galera hoje eu comprei um carro, olha que lindo.": "Hoje eu comprei um carro, olha que lindo.",
    "E aí galera eu gastei tudo na feira, e valeu a pena.": "Eu gastei tudo na feira, e valeu a pena.",
    "Fala sério, que absurdo essa fila.": "Fala sério, que absurdo essa fila."}


@pytest.mark.parametrize("fala,esperado", CUMPRIMENTO_LONGO.items())
def test_cumprimento_comprido_sai_sem_levar_o_assunto(fala, esperado):
    assert textos.frase_dita(fala) == esperado


def test_frase_que_cabe_inteira_ganha_da_cortada_e_nao_repete():
    g = _gerar("Eu contei tudo o que aconteceu naquela viagem de três meses pela Bolívia.", "Eu perdi o passaporte na fronteira!",
               "Eu perdi o passaporte na fronteira!")
    assert g["gancho"] == "Eu perdi o passaporte na fronteira!" and g["gancho"] not in g["alternativos"]


def test_frase_que_so_se_repete_nao_vira_titulo_nem_descricao():
    falas = ["Olha isso, olha isso, olha isso, olha isso!", "Eu ganhei a final no último segundo.",
             "O cara jogou o controle na parede, que raiva!", "Eu treinei seis meses para esse dia.",
             "Foram oito horas por dia nesse jogo.", "Minha mãe gritou mais do que eu!", "Ganhei 500 reais e um troféu."]
    cortes, ed = _plano([falas])
    assert cortes and not [t for t in _publico(cortes, ed) if t.lower().startswith("olha isso, olha isso")]


def test_espanto_sozinho_nao_vira_capitulo():
    assert heuristica.nome_de_capitulo(["Escuta esse ronco, meu Deus do céu!"]) == "Escuta esse ronco"


@pytest.mark.parametrize("fala,vira", [("A Brasília eu vendi e me arrependo até hoje.", False), ("Eu fui a Santos de moto.", True),
                                       ("O trânsito em Campinas tava parado.", True)])
def test_lugar_so_vira_hashtag_quando_e_lugar(fala, vira):
    assert bool(_gerar(fala)["hashtags"]) is vira


def test_frases_coladas_pelo_whisper_viram_frases_de_verdade():
    """O Whisper costuma devolver três frases num segmento só, sem pausa: o título atravessava o ponto e um nome numa
    frase derrubava as outras duas."""
    falas = ["Eu devia 23 mil reais no cartão e não contava pra ninguém.", "Cortei tudo, vendi a televisão, vendi o sofá.",
             "Em dezoito meses eu paguei a última parcela.", "Claudionei nunca acreditou em mim.",
             "Eu comi um pastel na feira e chorei.", "Se eu consegui, você também consegue."]
    cfg, tr = _cfg(), _segmento_so(falas, pausa=0.05)
    v = {"id": "V1", "transcricao": tr, "_neutro": True}
    fs = [dict(f, video="V1") for f in heuristica.frases(tr, tema=None, neutro=True)]
    assert len(fs) < len(falas)                             # estão mesmo coladas
    soltas = heuristica._publicaveis(fs, lambda f: v, heuristica._nivel_no_lote([v], cfg))
    assert [f["texto"] for f in soltas] == [t for t in falas if "Claudionei" not in t]
    ed = textos.edicao_da_fala(soltas)
    assert ed["titulos"][0] == "Eu devia 23 mil reais no cartão e não contava pra ninguém" and ed["titulos"][2] in " ".join(falas)
    assert not [t for t in ed["titulos"] if ". " in t]


# ---- título do assunto
@pytest.mark.parametrize("fala,titulo", [
    ("HOJE EU VOU ENSINAR VOCÊS A FAZER BOLO DE CENOURA.", "Como fazer bolo de cenoura"),
    ("Eu nunca vou ensinar vocês a roubar no jogo.", ""), ("Não vou explicar como abrir a porta, porque é óbvio.", ""),
    ("Minha mãe não me passou a receita da lasanha até hoje.", ""),
    ("Hoje eu vou mostrar como fazer o IPVA sair de graça.", "Como fazer o IPVA sair de graça"),
    ("Não é difícil, hoje eu vou ensinar vocês a fazer pão caseiro.", "Como fazer pão caseiro")])
def test_titulo_do_assunto_sem_grito_e_sem_inverter_o_sentido(fala, titulo):
    assert textos._titulo_do_assunto(fala) == titulo


# ---- descrição do post: como foi dita, sem gritar e sem KKKKK; a do canal do Danilo não muda
def test_descricao_do_post_em_letra_normal_so_fora_do_canal_de_motorista():
    fala = "Paguei 32 reais no queijo da feira e valeu cada centavo."
    c = {"texto": fala, "lex": {"humor": True}, "risada": 0.9,
         "frases": [{"texto": fala, "gps": False, "pos": 3.0, "neg": 0.0}]}
    assert textos.gerar(c, "", None)["descricao"] == fala
    assert textos.gerar(c, "", "motorista")["descricao"] == fala.rstrip(".").upper() + " KKKKK"
    assert not [d for f in ("", "meta", "fechamento", "lugar") for d in textos.descricoes_reserva(f, None) if d.isupper()]
    assert textos.descricoes_reserva("", "motorista") == [
        "E VOCÊ, JÁ PASSOU POR ISSO? CONTA AQUI NOS COMENTÁRIOS", "O QUE VOCÊ FARIA NO MEU LUGAR?",
        "COMENTA AÍ O QUE VOCÊ ACHOU", "MANDA PRA QUEM PRECISA VER ISSO"]
    cortes, _ = _plano([CHEFE, AMIGA])
    assert cortes and not [c["descricao"] for c in cortes if "KKK" in c["descricao"] or c["descricao"].isupper()]


# ---- fala sem ponto (o Whisper às vezes devolve 20 mil letras corridas): nada pode travar
def test_nenhuma_expressao_explode_com_20_mil_letras():
    casos = ["hoje eu fui no mercado " * 900, "a " * 10000, "Ana " * 5000, "O Fulano " * 2300, "1 " * 10000, "né, " * 5000,
             "tá? " * 5000, "bom dia, " * 2300, "zero " * 4000, "não vou " * 2500, "que o cara " * 2000, "a.b" * 6600,
             "vou falar com você sobre " * 850, "receita de " * 1900, "moro na rua " * 1700, "HOJE EU FUI " * 1700,
             "Em 300 metros, vire à direita na " + "a " * 9900, "com Alana " * 2000, "fui pra Ana " * 1700, "São Paulo " * 2000,
             "bom dia meninas " + "a " * 9900, "que isso custou " * 1300, "faz o bolo " * 1900 + "murchar"]
    cfg = _cfg()
    for t in casos:
        ini = time.process_time()
        textos._recortar(t)
        textos.frase_dita(t)
        textos._titulo_do_assunto(t)
        heuristica.nivel_publico(t, cfg)
        heuristica.GPS_NEUTRO.match(t)
        heuristica.nome_de_capitulo([t])
        assert time.process_time() - ini < 3.0, t[:30]


def test_pergunta_de_verdade_continua_pergunta_sem_a_muleta():
    from cortes_app import textos
    for f, certo in (("Quem fez isso, né gente?", "Quem fez isso?"), ("Por que ele fez isso, né?", "Por que ele fez isso?"),
                     ("Qual é o segredo, tá ligado?", "Qual é o segredo?"), ("Custa menos de dez reais, tá?", "Custa menos de dez reais.")):
        assert textos._sem_muleta_no_fim(f) == certo
