"""1.7.4: falas FICTÍCIAS de canais que não são de motorista (receita, podcast e vlog), para o teste-guarda
(test_174_guarda_neutro.py). Nada de mídia real nem de dados pessoais: só texto inventado, sem nenhuma palavra de
motorista de app (assim, qualquer uma que apareça num título, descrição ou capítulo veio do APP, não da fala).

As falas passam de propósito pelos gatilhos dos moldes sem IA: "chuta aí quanto", "fechamento", "não é fácil", "vim
parar", "meta", "errei", "rende 12 porções", "caixinha de creme de leite", "deixa de reserva", "5 km"."""

RECEITA = [[
    "Hoje eu vou ensinar vocês a fazer um bolo de cenoura fofinho com cobertura de chocolate.",
    "Seja bem-vindo à minha cozinha, essa receita é da minha família.",
    "Você vai precisar de três cenouras médias, quatro ovos e meia xícara de óleo.",
    "Bate tudo no liquidificador por 3 minutos até ficar bem lisinho.",
    "Olha isso, a cor da massa já fica linda demais!",
    "O segredo que ninguém conta é peneirar a farinha duas vezes.",
    "Eu errei essa receita umas dez vezes antes de descobrir esse detalhe.",
    "Agora mistura devagar com a colher, sem bater, senão o bolo fica duro.",
    "Deixa uma parte da farinha de reserva para enfarinhar a forma.",
    "Essa massa rende 12 porções bem generosas.",
    "Gastei só 18 reais em tudo, muito mais barato que comprar pronto.",
    "Leva ao forno por 40 minutos e não abre a porta antes da hora!",
    "Você sabia que abrir o forno faz o bolo murchar na hora?",
    "Enquanto isso a gente faz a cobertura com uma caixinha de creme de leite.",
    "Meu Deus, olha como ficou brilhante essa calda de chocolate!",
], [
    "Chegou a hora da verdade, vamos desenformar juntos.",
    "Caraca, saiu inteirinho, eu não acredito!",
    "Olha esse resultado, gente, o bolo ficou muito alto e molhadinho.",
    "Não é fácil acertar o ponto, mas com esse truque dá certo toda vez.",
    "Provei agora e está maravilhoso, juro para vocês.",
    "Se você fizer em casa, me conta aqui nos comentários como ficou.",
    "Da próxima vez eu vou mostrar o recheio de brigadeiro que todo mundo pede.",
    "Minha avó sempre dizia que bolo bom é bolo dividido com a família.",
    "Guardei um pedaço para o café da tarde e o resto sumiu em dez minutos!",
    "No final valeu a pena cada minuto na cozinha.",
]]

PODCAST = [[
    "Bem-vindos a mais um episódio, hoje a conversa é sobre começar do zero.",
    "Eu larguei tudo com 30 anos para estudar música, e todo mundo achou loucura.",
    "Qual foi o momento em que você pensou em desistir de verdade?",
    "Foi no segundo ano, quando eu fiquei três meses sem conseguir tocar nada.",
    "Eu nunca contei isso em público, mas eu vendi o meu primeiro violão para pagar o aluguel.",
    "Caramba, e como foi comprar outro depois?",
    "Eu juntei dinheiro dando aula para criança, foram oito meses guardando cada centavo.",
    "Não é fácil recomeçar quando todo mundo da sua idade já está encaminhado.",
    "Chuta aí quanto eu ganhei no meu primeiro show?",
    "Sei lá, uns 500 reais?",
    "Ganhei 40 reais e um sanduíche, e foi o dia mais feliz da minha vida!",
    "Que isso, eu não acredito que você voltou para casa rindo.",
    "O erro que eu mais vejo é a pessoa esperar ficar pronta para começar.",
    "Ninguém fica pronto, você começa mal e melhora no caminho.",
    "Eu errei muito nas primeiras gravações, e ainda bem que errei.",
    "Imagina se eu tivesse parado naquela semana em que deu tudo errado?",
], [
    "Voltando ao assunto, qual foi a melhor decisão que você tomou?",
    "Foi dizer não para um contrato que parecia perfeito no papel.",
    "O contrato pagava bem, mas eu perdia o direito de escolher as minhas músicas.",
    "Meu Deus, quase todo mundo teria assinado sem ler!",
    "Eu li três vezes e senti que tinha alguma coisa estranha ali.",
    "Hoje eu olho para trás e vejo que aquele não mudou a minha vida inteira.",
    "Qual conselho você daria para quem está começando agora?",
    "Mostra o que você faz antes de achar que está bom o suficiente.",
    "A vergonha passa rápido, o arrependimento de não tentar fica para sempre.",
    "Essa frase é muito forte, eu vou anotar para mim.",
    "No final das contas, o resultado vem para quem continua.",
]]

VLOG = [[
    "Acordei às cinco da manhã para ver o nascer do sol na montanha.",
    "Hoje a minha meta é subir a trilha inteira sem parar.",
    "São 5 km de subida, e eu não treino faz uns dois meses.",
    "Olha onde eu vim parar, dá para ver a praia inteira daqui de cima!",
    "Caraca, esse lugar é muito mais bonito do que nas fotos.",
    "Estou quebrado, não é fácil subir com essa mochila pesada.",
    "Quase desisti no meio, minhas pernas não respondiam mais.",
    "Aí apareceu um cachorro do nada e subiu a trilha inteira comigo!",
    "Eu nunca vou esquecer desse companheiro de quatro patas.",
    "Gastei 25 reais no café da manhã e valeu cada centavo.",
    "Será que eu consigo chegar no topo antes das oito?",
    "Vou mostrar para vocês o resultado lá em cima.",
], [
    "Conseguimos, 5 km depois a gente chegou no topo!",
    "Meu Deus, que vista, eu fiquei uns minutos sem falar nada.",
    "O cachorro deitou do meu lado como se fosse dono da montanha.",
    "Foram 3 horas de caminhada e eu faria tudo de novo amanhã.",
    "Aprendi que o corpo aguenta muito mais do que a cabeça imagina.",
    "Na descida eu escorreguei e caí sentado na lama, que vergonha!",
    "Todo mundo riu, inclusive eu, porque não tinha outro jeito.",
    "Chegando em casa eu tomei o melhor banho da minha vida.",
    "Fechamento do dia: pernas doendo e coração cheio.",
    "Se você está pensando em começar, começa com uma trilha pequena.",
]]

FALAS = {"receita": RECEITA, "podcast": PODCAST, "vlog": VLOG}


def transcricao(frases: list, vezes: int = 1, pausa: float = 0.7) -> dict:
    """Transcrição no formato do Whisper do app (palavras e segmentos), ~2,7 palavras por segundo."""
    pal, segs, t = [], [], 0.4
    for f in frases * vezes:
        ini = t
        for w in f.split():
            pal.append([round(t, 2), round(t + 0.33, 2), w, 0.95])
            t += 0.37
        segs.append({"ini": round(ini, 2), "fim": round(t - 0.04, 2), "texto": f})
        t += pausa
    return {"palavras": pal, "segmentos": segs, "duracao": round(t + 0.5, 2)}


def videos(tema, duracao_min: float = 0.0) -> list:
    """Os vídeos do lote (como o pipeline entrega à seleção), um por gravação do roteiro, no mesmo dia. tema: nome de um
    roteiro de FALAS ou as próprias gravações ([[frase, …], …])."""
    falas, tema = (FALAS[tema], tema) if isinstance(tema, str) else (tema, "teste")
    out = []
    for n, frases in enumerate(falas, 1):
        tr = transcricao(frases)
        out.append({"id": f"V{n}", "nome": f"video_{n}.mp4", "caminho": f"/nao/existe/{tema}_{n}.mp4",
                    "duracao": max(tr["duracao"], duracao_min), "vertical": False, "transcricao": tr, "reacoes": [],
                    "rostos": [], "gravado_em": f"2026-12-10T{8 + n:02d}:00:00", "transcricao_chave": None,
                    "hilights": []})
    return out


def com_sinais(vids: list) -> list:
    """Os mesmos vídeos com o que vem da imagem e do som: sem rosto no começo de cada gravação (e de novo no meio),
    risadas, uma marca de HiLight e "marca essa" falado no fim."""
    for v in vids:
        tr, fim = v["transcricao"], v["transcricao"]["duracao"]
        v["rostos"] = [(float(t), 0 if t < 12 or 40 <= t < 60 else 1) for t in range(int(fim) + 1)]
        meio = [s["fim"] + 0.1 for s in tr["segmentos"][3::4]]
        v["reacoes"] = [[t, t + 1.4] for t in meio]
        v["eventos_som"] = {"t": [round(t, 2) for t in meio], "risada": [0.9] * len(meio), "grito": [0.1] * len(meio)}
        v["tom_fn"] = None                     # com os dois, a seleção não tenta medir o som do arquivo (que não existe)
        v["hilights"] = [round(fim * 0.4, 2)]
        t = fim + 0.5
        for w in ("Marca", "essa!"):
            tr["palavras"].append([round(t, 2), round(t + 0.3, 2), w, 0.95])
            t += 0.35
        tr["segmentos"].append({"ini": round(fim + 0.5, 2), "fim": round(t, 2), "texto": "Marca essa!"})
        tr["duracao"] = round(t + 1.0, 2)
    return vids


def fala(tema: str) -> str:
    return " ".join(f for v in FALAS[tema] for f in v)
