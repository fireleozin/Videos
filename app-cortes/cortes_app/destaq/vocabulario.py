"""Vocabulário do chat do Destaq Cut: palavras, gírias, erros de digitação e de ditado, cores, tamanhos e tipos.

Aqui não há regra de frase inteira: só o significado de cada palavra. Quem junta as palavras é o `interprete.py`; quem
acha o momento é o `ancoras.py`. A correção de digitação vale só para palavra de COMANDO: texto entre aspas e fala
procurada guardam a grafia da pessoa (cada pedaço tem `orig`, como veio, e `c`, o corrigido). Python puro."""
from __future__ import annotations

import re
import unicodedata


def norma(t) -> str:
    """Minúscula, sem acento, só letra, número e os sinais que importam ("Você," -> "voce")."""
    t = unicodedata.normalize("NFKD", str(t).lower())
    return re.sub(r"[^a-z0-9$@#%]", "", "".join(c for c in t if not unicodedata.combining(c)))


def norma_sp(t) -> str:
    """Como `norma`, com os espaços."""
    return " ".join(norma_frase(t))


def norma_frase(t) -> list:
    return [norma(w) for w in str(t or "").split()]


# ------------------------------------------------------------------ verbos (ação)
def _formas(inf: str) -> tuple:
    """(jeitos de pedir, jeitos de contar o que já aconteceu) de um verbo regular em -ar."""
    r = inf[:-2]
    m = r[:-1] + {"c": "qu", "g": "gu"}.get(r[-1], r[-1])
    pede = [r + x for x in ("a", "ar", "asse", "aria", "am")] + [m + x for x in ("e", "em", "es")]
    return pede, [m + "ei"] + [r + x for x in ("ou", "ei", "aram", "ado", "ada", "ados", "adas", "ava", "amos", "ando")]


_REGULARES = {
    "por": "colocar botar adicionar tacar socar enfiar encaixar lascar aplicar acrescentar lancar usar ativar ligar "
           "criar soltar mandar tocar jogar plantar tascar",
    "escrever": "digitar grafar",
    "tirar": "tirar apagar deletar eliminar retirar arrancar limpar desligar desativar descartar zerar",
    "cortar": "cortar recortar cropar decepar aparar",
    "riscar": "riscar",
    "deixar": "deixar mudar trocar alterar modificar ajustar transformar virar ficar configurar arrumar passar pintar",
    "corrigir": "consertar",
    "aumentar": "aumentar levantar ampliar esticar alongar prolongar reforcar",
    "diminuir": "abaixar baixar encurtar atenuar",
    "devolver": "voltar restaurar recuperar retornar resgatar",
    "acelerar": "acelerar apressar avancar",
    "lento": "desacelerar",
    "congelar": "congelar pausar travar freezar paralisar",
    "tremer": "chacoalhar balancar vibrar",
    "aproximar": "aproximar zoomar focar",
    "repetir": "reprisar",
    "copiar": "copiar duplicar clonar",
    "mutar": "mutar silenciar calar",
    "borrar": "borrar desfocar embacar censurar tampar pixelar mascarar ocultar blurar",
    "mostrar": "mostrar visualizar desborrar desembacar destampar liberar revelar",
    "dividir": "separar rachar splitar quebrar fatiar",
    "mover": "arrastar empurrar puxar levar atrasar adiantar deslocar posicionar",
    "destacar": "destacar realcar",
    "desfazer": "cancelar desmanchar anular",
    "gerar": "gerar exportar renderizar finalizar salvar concluir processar",
    "publicar": "publicar postar",
    "juntar": "juntar emendar mesclar",
    "clarear": "clarear iluminar",
    "manter": "segurar conservar preservar",
    "imitar": "imitar dublar",
    "centralizar": "centralizar alinhar",
}
_IRREGULARES = {
    "por": "poe ponha poem ponho pusesse insere inserir insira mete meter inclui incluir inclua "
           "aparece aparecer apareca surge surgir entra entrar boto coloco poen",
    "escrever": "escreve escrever escreva escrevesse escrevo",
    "tirar": "suprime suprimir suprima remove remover remova exclui excluir exclua some sumir suma",
    "deixar": "prefiro prefiria faz fazer faca converte converter converta",
    "corrigir": "corrige corrigir corrija",
    "aumentar": "sobe subir suba cresce crescer cresca estende estender estenda",
    "diminuir": "diminui diminuir diminua reduz reduzir reduza encolhe encolher encolha desce descer desca",
    "devolver": "devolve devolver devolva traz trazer traga",
    "tremer": "treme tremer trema sacode sacudir sacuda",
    "repetir": "repete repetir repita",
    "borrar": "esconde esconder esconda cobre cobrir cubra",
    "mostrar": "exibe exibir exiba",
    "dividir": "divide dividir divida partir",
    "mover": "move mover mova",
    "desfazer": "desfaz desfazer desfaca desfaze reverte reverter reverta",
    "refazer": "refaz refazer refaca",
    "gerar": "produz produzir produza",
    "sugerir": "sugere sugerir sugira",
    "juntar": "une unir una",
    "clarear": "escurece escurecer escureca clareia clareie",
    "manter": "mantem manter mantenha",
    "traduzir": "traduz traduzir traduza",
    "ver": "ver assistir assiste confere conferir",
}
_PASSADOS = {"escrever": "escreveu escrevi escreveram escrito", "por": "pos pus", "tirar": "removeu sumiu excluiu",
             "deixar": "fez fiz", "desfazer": "desfez desfiz", "corrigir": "corrigiu"}

ACAO: dict = {}        # palavra -> ação (jeito de pedir)
PASSADO: dict = {}     # palavra -> ação (já aconteceu: "cortou", "escreveu")
for _a, _l in _REGULARES.items():
    for _v in _l.split():
        _p, _q = _formas(_v)
        for _w in _p:
            ACAO.setdefault(_w, _a)
        for _w in _q:
            PASSADO.setdefault(_w, _a)
for _tab, _de in ((ACAO, _IRREGULARES), (PASSADO, _PASSADOS)):
    for _a, _l in _de.items():
        for _w in _l.split():
            _tab[_w] = _a
for _i, _a in (("aproxim", "aproximar"), ("trem", "tremer"), ("congel", "congelar"), ("aceler", "acelerar")):
    ACAO.update({_i + _g: _a for _g in ("ando", "endo")})                     # "vai aproximando"
ACAO.update(dah="por", render="gerar", renderizacao="gerar")
for _w in ("soca", "limpe", "passes", "toques", "ligues", "leve", "leves", "fatia", "passe", "desfoque", "censura",
           "pinta", "cales", "cale", "destaque", "travem"):
    ACAO.pop(_w, None)

FALAR = set("falo fala falar falei falou falando fale falarem falam falamos falava digo diz dizer disser disse "
            "dizendo diga "
            "dissesse falasse menciono menciona mencionar mencionei cito cita citar citei solto soltei grito grita "
            "gritar "
            "gritei gritou pergunto pergunta perguntar perguntei perguntou comento comentar comentei comentou xingo "
            "xingar xinguei respondo responde responder respondi respondeu pronuncio pronunciar contar contei explico "
            "explicar expliquei reclamo reclamar reclamei agradeco agradecer".split())

# ------------------------------------------------------------------ coisas (objeto)
_OBJ = {
    "legenda": "legenda legendas legendinha legendinhas subtitulo subtitulos caption captions letra letras letrinha "
               "letrinhas",
    "texto": "texto textos textinho letreiro letreiros escrito escritos escrita frase frases frasezinha dizeres",
    "titulo": "titulo titulos titulozinho",
    "emoji": "emoji emojis emoticon figurinha figurinhas sticker stickers",
    "meme": "meme memes clipe clip gif gifs memezinho",
    "imagem": "imagem imagens foto fotos figura print",
    "som": "som sons barulho barulhos barulhinho sonzinho audio audios sonoro sonoplastia sfx",
    "musica": "musica musicas musiquinha musical trilha trilhas beat batida cancao bgm soundtrack instrumental "
              "sertanejo funk phonk rap trap rock pagode eletronica lofi forro samba piseiro reggae gospel",
    "placa": "placa placas",
    "palavrao": "palavrao palavroes xingar xingamento xingamentos",
    "bipe": "bipe bip bipes apito apitos pi pii piii piiii piip censura",
    "borrao": "borrao borroes blur desfoque borrado borrada borradas embacado embacada",
    "rosto": "rosto rostos cara face carinha rostinho",
    "fundo": "fundo background",
    "pausa": "pausa pausas silencio silencios respiro respiros pausinha pausinhas vazio vazios",
    "velocidade": "acelerado acelerada velocidade timelapse",
    "volume": "volume",
    "voz": "voz vozes",
    "formato": "formato proporcao vertical horizontal deitado deitada",
    "zoom": "zoom zooms close closes zoomzinho aproximacao",
    "tremor": "tremor terremoto tremida tremidinha shake tremedeira tremendo chacoalhando balancando",
    "congelar": "congelamento freeze congelada congelado",
    "replay": "replay replays",
    "transicao": "transicao transicoes",
    "raiva": "raiva odio",
    "lento": "lenta lento superlenta superlento slow slowmotion slowmo",
    "video": "video videos videozinho filmagem gravacao",
    "projeto": "projeto edicao",
    "dinheiro": "dinheiro grana valor valores preco precos cifrao r$ real reais dindin bufunfa money quantia quantias",
    "hora": "hora horas horario horarios",
    "numero": "numero numeros algarismo algarismos numeral",
    "corte": "corte cortes",
    "efeito": "efeito efeitos",
    "dado": "endereco enderecos telefone cpf cnpj cep rg email whatsapp zap",
    "cor": "cor cores",
    "palavra": "palavra palavras palavrinha",
    "arroba": "arroba @",
}
OBJETO = {w: o for o, l in _OBJ.items() for w in l.split()}

# etiqueta do acervo pela palavra que a pessoa usa (o `buscar_acervo` manda; isto só ajuda a reconhecer o pedido)
REACAO = {w: e for e, l in {
    "risada": "risada risadas risadinha riso risos gargalhada gargalhadas",
    "choque": "susto sustos choque impacto boom vineboom surpresa espanto explosao tcham tchan",
    "palmas": "palmas palma aplauso aplausos", "vitoria": "vitoria torcida comemoracao fogos confete",
    "fail": "fail buzina buzinada derrota falha", "suspense": "suspense tensao misterio",
    "vergonha": "vergonha grilo grilos cringe", "confusao": "confusao duvida interrogacao",
    "dinheiro": "caixa registradora moeda moedas cash plim caching", "tambor": "tambor tambores bateria",
    "som": "pop ding whoosh sirene sino trovao tiro corneta assobio miado latido",
    "emoji": "foguinho fogo coracao caveira choro"}.items() for w in l.split()}

CORES = {"verde": "#3EE58A", "amarelo": "#FFD400", "vermelho": "#FF4040", "branco": "#FFFFFF", "azul": "#3FA9FF",
         "laranja": "#FF8A1F", "rosa": "#FF6FB5", "preto": "#111111", "dourado": "#F2C14E", "cinza": "#B8BDC4",
         "ciano": "#33E1ED", "roxo": "#9B5DE5", "lilas": "#C8A2F0", "marrom": "#8B5A2B", "bege": "#E8D8B8",
         "pink": "#FF4FA0", "prata": "#C9CED6", "turquesa": "#2ED3C6"}
NOME_COR = {v: k for k, v in CORES.items()}
for _w, _h in list(CORES.items()):
    if _w.endswith("o") and _w != "ciano":
        CORES[_w[:-1] + "a"], CORES[_w[:-1] + "as"], CORES[_w + "s"] = _h, _h, _h
CORES.update(azuis=CORES["azul"], verdes=CORES["verde"], amarelinho=CORES["amarelo"], amarelinha=CORES["amarelo"],
             verdinho=CORES["verde"], verdinha=CORES["verde"], azulzinho=CORES["azul"], vermelhinho=CORES["vermelho"],
             branquinho=CORES["branco"], branquinha=CORES["branco"], rosinha=CORES["rosa"], cinzas=CORES["cinza"])
AMOSTRAS = (("Verde", "#3EE58A"), ("Amarelo", "#FFD400"), ("Vermelho", "#FF4040"), ("Azul", "#3FA9FF"),
            ("Branco", "#FFFFFF"), ("Laranja", "#FF8A1F"))

MAIOR = set("maior maiores maiorzinha maiorzinho".split())
MENOR = set("menor menores menorzinha menorzinho".split())
GRANDE = {"grande": 130, "grandes": 130, "grandona": 150, "grandao": 150, "gigante": 170, "enorme": 170,
          "gigantes": 170,
          "gigantesco": 170, "gigantesca": 170, "minusculo": 60,
          "imensa": 170, "imenso": 170, "pequeno": 75, "pequena": 75, "pequenas": 75, "pequenos": 75,
          "pequenininha": 60,
          "pequenininho": 60, "miudinha": 60, "normal": 100}
FORTE = set("forte fortes fortao pesado pesada violento intenso intensa agressivo monstro brabo braba "
            "bruto absurdo".split())
LEVE = set("leve leves levinho suave suaves sutil fraco fraca fraquinho fraquinha discreto discreta suavemente".split())
POUCO = set("pouco pouquinho poquinho tiquinho cadinho tico pouca pouquinha bocadinho tantinho".split())
MUITO = set("muito bem bastante demais super mega".split())
ORDINAIS = {"primeiro": 1, "primeira": 1, "1o": 1, "1a": 1, "segundo": 2, "segunda": 2, "2o": 2, "2a": 2, "terceiro": 3,
            "terceira": 3, "3o": 3, "3a": 3, "quarto": 4, "quarta": 4, "4o": 4, "4a": 4, "quinto": 5, "quinta": 5,
            "sexto": 6, "sexta": 6, "setimo": 7, "setima": 7, "oitavo": 8, "oitava": 8, "nono": 9, "decimo": 10,
            "ultimo": -1, "ultima": -1, "penultimo": -2, "penultima": -2, "nona": 9, "decima": 10, "vigesimo": 20,
            "vigesima": 20, "trigesimo": 30, "trigesima": 30,
            "quadragesimo": 40, "quadragesima": 40, "quinquagesimo": 50, "quinquagesima": 50, "antepenultimo": -3,
                        "antepenultima": -3,
            **{f"{k}{g}": k for k in range(1, 61) for g in "oa"}}
ORDINAL = (r"(?:(?:primeir|segund|terceir|quart|quint|sext|s[eé]tim|oitav|non|d[eé]cim|vig[eé]sim|trig[eé]sim|"
           r"quadrag[eé]sim|quinquag[eé]sim|"
           r"[uú]ltim|pen[uú]ltim|antepen[uú]ltim)[oa]|\d{1,2} ?[ªº°]|\d{1,2}[oa](?= (?:fala|frase|v[ií]deo|texto)))")


def ordinal(w: str) -> int:
    """"décima" 10, "7ª" 7, "penúltimo" -2. 0 = não é ordinal."""
    return ORDINAIS.get(norma(re.sub(r"[ °]", lambda m: "o" if m.group(0) == "°" else "", w)), 0)


def ordinais_juntos(frase: str) -> str:
    """"décima segunda fala" -> "12ª fala", fora das aspas."""
    def troca(m):
        return f"{ORDINAIS[norma(m.group(1))] + ORDINAIS[norma(m.group(2))]}{'ª' if m.group(2)[-1] in 'aA' else 'º'}"
    junta = r"(?i)\b((?:d[eé]c|vig[eé]s|trig[eé]s|quadrag[eé]s|quinquag[eé]s)im[oa])[ -]" \
            r"(primeir[oa]|segund[oa]|terceir[oa]|quart[oa]|quint[oa]|" \
            r"sext[oa]|s[eé]tim[oa]|oitav[oa]|non[oa])\b"
    return "".join(x if k % 2 else re.sub(junta, troca, x) for k, x in enumerate(re.split(r"(\"[^\"]*\")", frase)))

# palavras de ligação e enfeite: sozinhas não pedem nada
ENCHE = set("""
der puder ai la entao tipo mano vei velho parca brother bro ne blz beleza ok okay
porfavor favor gentileza obrigado obrigada
valeu vlw ta tah so assim ei oi ola po pow poxa rapaz moco chefe amigo parceiro bicho tambem ja mesmo logo uai opa aff
hein sabe entendeu certo tranquilo kk rs daquele daquela aquele aquela aquilo um uma uns umas o a os as eu me mim meu
minha meus minhas voce gente de do da dos das no na nos nas em num numa pra pro para pras pros com e que quero queria
quer queremos gostaria preciso precisa precisava pode poderia podia consegue conseguiria tem teria como dar dah vai
vou ir seria sera se ao aos esse essa este esta esses essas ele ela eles elas mais ali ainda ser eh foi era tava
estava ah hum negocio parada troco bagulho treco nele nela dele dela mas porque pq qual alguma algum bom boa legal top
massa daora maneiro ajuda bora fala por pela pelo tudo hoje depois jeito kkk kkkk kkkkk haha hahaha hahahaha rsrs
entendi possivel necessario seguinte iae eae""".split())

# ------------------------------------------------------------------ abreviação, gíria de digitação e de ditado
_ABREV = {
    "quando": "qnd qdo qd quano cuando qndo quandu quado qnado qaundo qando qunado qndu",
          "nao": "n naum nn noa nau nem",
    "voce": "vc ce vcs voces oce", "que": "q ke qe", "depois": "dps dpois dp depos dpos despois dispois",
    "tambem": "tb tbm tmb tambm tbem", "porfavor": "pfv pfvr pf pls plis", "aqui": "aki aq aqi akii aquii aquie",
    "tudo": "td", "todos": "tds", "mesmo": "msm", "muito": "mt mto mta mtu", "comeco": "comesso cmc comecinho",
    "video": "vd vdo videu vidio", "legenda": "lgnd leg legend", "legendas": "lgnds", "texto": "txt tx",
    "musica": "msc musga msca musika", "segundos": "seg segs sec secs s segundinhos", "minutos": "min mins minutinhos",
    "agora": "agr agra", "bota": "bt bta bouta", "coloca": "clc colaca culoca coloka", "deixa": "dxa dexa deicha",
    "deixar": "dexar", "poe": "poin", "zoom": "zom zum zoon zoomm zun zumm", "oque": "oq oke", "porque": "pq",
    "escreve": "iscreve escrev", "tira": "tirra", "volta": "vorta", "cima": "sima", "aumenta": "omenta almenta",
    "congela": "conjela", "acelera": "asselera", "risada": "rizada", "hoje": "hj", "slow": "islow isloul",
    "meme": "mene memi", "replay": "ripley riplay replei", "emoji": "emogi imoji", "whoosh": "wush uosh",
    "velocidade": "veloc", "pequena": "miuda miudinha", "pequeno": "miudo miudinho", "minha": "mha mnh",
          "falar": "flar falr faalr falra", "falo": "flo", "efeito": "efeitu",
    "horario": "orario", "hora": "hr hrs", "todavez": "tdvez", "mais": "maiss +", "sempre": "smp smpr",
          "ninguem": "ngm nguem ngem", "alguem": "alg algm", "falando": "fln", "vermelho": "vermeio vermeho",
}
ABREV = {w: c for c, l in _ABREV.items() for w in l.split()}

# palavras comuns que NÃO são erro de digitação de um comando (senão "conta" viraria "corta")
COMUNS = set("""
lenda lendas
borda bordas beira beirada cida cidinha exagerado exagerada exagero tapa tapas afasta afastar afaste colada colado
comentario comentarios comentou repente gostar gostaria gostava gostou miuda miudo miudas
miudos miudinha miudinho prefiro prefere preferia preferir
enxergo enxerga enxergar custa custaria caras cadeira cadeiras quintal fogao morte mortes morto morta pobre pobres mole
soube lendo parando seguindo lavar lavando lavou cinto cintos mirar mirando brinco brincos prego pregos ferro ferros
conta contas porta portas certa certo torta carta curta curto corda corre correr corrida corridas corro carro carros
caro casa casas caso coisa coisas cola colar copo corpo cone rota nota notas bola bolo boca bode voto volto coro cota
gente gosto gosta gostei posto postos ponto pontos pronto pronta porto prato peso pesa pedra pedro perto parto parte
partes pasta passe passeio passageiro passageira passageiros massa missa mesa meta metas metade moto motor motorista
morto mora mola tela telas tema temas teto teste tese tiro tipo tirei topo toco tocou tonto ligeiro lugar luz lado
lados lida linda lindo lista litro livre livro limite linha linhas falta falha faixa facil ficha filho filha filme
fila fina fino foi foco fora forca forma forno fogo fome fonte freio freada frio frente fruta fui furo fecha fechei
festa feito feita feira feio gravo grava gravar gravei grupo ruido chiado eco vento gasto gasolina ganho ganha ganhei
ganhar garagem homem irmao irma joelho jogo jogos janela junto juntos justo leite ler lixo loja longo longe louco
louca lucro manha mao maos mar marca marcar marido mato medo meio meia melhor melhora menos mercado mercedes mes meses
meu mundo mulher muita muitas muitos nada nem noite nome nomes nossa nosso nova novo nunca olha olhar onde ontem outra
outras outro outros ovo ovos pai pais pao pagar pagamento pago papo pare parou parado parada paro pego pega peguei
pena pensa penso pessoa pessoas pista pix pneu poder ponte porem pouco praia prata presente presta primo prova puta
puto quase quem quente quilo rapido rapida rapidinho rede reto rio roda rua ruim roupa sabado saco sai saida sair sala
saldo salvo santa santo segue seguir sei semana sente serio shopping sinal sobra sobre sol sono sorte suco sua suas
subiu tarde taxa tava tempo tenho ter terra teu teve time trabalho trabalhar transito trem tres turma uber ubi unha
uva vaca vamos vamo vaza veio vejo vem vender venda vez vezes viagem vida vidro vila vim vinha viu vista viva vivo voo
dia dias dica dieta doce doze dor dorme dormir dormiu dono duas dura durar duro cai caiu cair cabe cabelo cafe cama
camera caminho campo canal canto cantar capa casal cedo cena cenas cenoura centro chega chegar chegou cheio cheia
chuva cidade cliente clima comeu come comer comida comigo compra comprar comum confia convidado convidada corno costa
creme cru cuida culpa custa custo alem algo alguem alto alta altos ama amanha amor andar anda andei ano anos antes ar
area areia arma arte assunto atras aula aviao avo azar baixo baixinho banco banho bar barato barco barra barriga base
bate bater bateu batendo beber bebe beijo besta bife boas bons bonito braco brasil briga brinca brincar buraco busca
cachorro ingrediente ingredientes ingles espanhol lingua dinamico dinamica profissional viral chato chata engracado
engracada triste feliz parecido igual estilo estilos padrao qualidade resolucao tamanho tamanhos direita esquerda
rodape lateral calmo calma animada animado eletronica funk sertanejo rock rap pagode tiktok youtube instagram reels
shorts kwai facebook gopro celular galera pessoal povo nego irado agulha cursor pizza teclado granada banheiro escada
ladra gaivota chinelo mala pousada pedagio peixe batata farinha acucar sal fermento gema colher pano manteiga
casquinha painel volante tanque lucros guardar guardado familia fecho fechado aberto abre abrir reta retas resto resta
sobrou soa vela veja viram virou ligou ligado ligada deu dei deram dado dados delas deles dessa desse deste desta
disso disto nessa nesse nesta neste nisso nisto daqui dali daquilo naquela naquele naquilo pelas pelos entre sem ate
desde durante enquanto proximo proxima proximos proximas seguinte anterior anteriores contra tanto tanta tao quanto
quanta alguns algumas mil cem milhao zero dois quatro cinco seis sete oito nove dez onze vinte trinta quarenta
cinquenta sessenta setenta oitenta noventa cento duzentos trezentos quinhentos inteiro inteira completo completa total
direto direta certinho certinha errado errada erros erro devagar depressa sozinho sozinha conto contos barao pila
pilas mango paus pau pedi pedido pedidos pediu saber sabia acho achei achou acha achar creio parece capricha melhorar
melhore estraga estragou enrolacao enrolando bagunca besteira chatice errei errou erra trata trato trava trado cortina
cartao voltar costas apego alegre toalha mostra bolsa balde barba canta pinta pinte pinto ponta manda mandou carga
vale valeu carne corvo tremor tempero vermes verdade verdura brava bravo grande grosso grossa parceira primeira minuto
olho olhos chora chorei pulo pula puxou jogou deixou cada quieto quinto none alvo auto altura passo escolha escolher
escolhe processo reserva extra limpo nenhum acima troca conversa falso falsa preso presa risco junta publico rotas
geral ativo ativa enviar envia envie fixar fixa curte curtir curti fase tenta tentar mexe mexer mexeu promessa seguro
segura limitar atraso exige exigir curva comecou comeca onda medio insere pular podem mestre contar contam oracao
coracao soma somar fraco clara claro vende vendo vendeu show perde perder perdeu volta voltas mede medir salve salva
seja sejam toma tomar tomou seguida devolveu quantas cantos entende entender entendi encerrar vazio novos novas
silencioso projetos vieram carai caralho porra merda bosta foda usos bruto grave gravou retorno digita digito classe
sido causa causou matar mata matei morre morreu robo valer leva levou leia direito beta calor comece fiquei mostro
apareceu aparecia faria fazia fazem somem lentos leem defeito trilho confuso gesto cobra multa atende tomara queria
estima morta partiu envelope reel real figura balanco branch gira girar rico justa telefones moca raso suja formado
formada crescente pensado fatia baixas serve servir serviu sirva cheguei acabou acabei acaba termino terminou termina
pulou peito desceu desci maio piano crime surgiu ninguem youtuber modo modos inicia aproximacao rapidao depressinha
ligeirinho dure trouxe faco fazemos portao anual viria escrevem mostrou assistir assista nobre viajar viaja viajei
buzina buzinou bati batido atropelou freou frear passando passei passar passou paguei dirigir dirige dirigindo rodar
rodou rodei estrada marginal avenida bairro aeroporto hospital padaria restaurante lanche pastel coxinha pinga copa
gato gata cachorra avos tio tia sogra patrao chefe colega aluno escola janta jantar sextou feriado natal ferias dormi
acordei acordou sonho cansado cansada nervoso nervosa calado calada sorriso sorrir sorriu chorou choramos rir riu ri
rimos coragem fe deus graca gracas benca tamo to estou estamos somos era eram foram fomos vira virada certeza mentira
segredo truque barulhento lotado vazia quebrou quebrado consertar oficina pneus oleo farol placar gol jogador quadra
estadio torneio campeao campeonato venci vencer venceu perdi fechou abri abriu cobrar cobrou cobrei pagou pagaram devo
deve devia rampa subida descida ladeira morro exibir editar edito editado editor cima dela dele nele nela neles nelas
sozinhos ambos varios varias diversos tantos poucos poucas menores imagina imagine lembra lembrei lembrar esqueci
esqueceu esquecer combinado combina combinar parecer pareceu surpreso saindo saiu entrei entrou sede agua cerveja
vinho refri coca lasanha sorvete chocolate queijo presunto alho cebola tomate salada frango""".split())

PRONOME = set("eu ele ela eles elas voce nos nois agente gente alguem mim".split())
LUGAR_TELA = set("""
canto cantinho cima baixo embaixo topo meio centro esquerda direita alto rodape lateral tela imagem inteira grande
pequeno pequena maior menor""".split())
ARTIGO = set("o a os as um uma uns umas".split())
UNID_S = set("segundo segundos segundinho".split())
UNID_M = set("minuto minutos minutinho".split())
MARCAS = set("""
antes depois ate desde entre durante quando onde momento comeco inicio final finalzinho abertura encerramento parte
pedaco trecho cena vez inteiro inteira todo toda sempre primeiros primeiras ultimos ultimas proximos proximas segundos
minutos segundo minuto isso esse essa aqui agora sem mais menos pouco pouquinho rapido devagar frente atras baixo
embaixo esquerda direita canto meio maiusculo maiuscula maiusculas minusculo minuscula minusculas caixa extenso
prefixo passageiro ingles camera todas todos nenhuma seta nome baixinho mudo tarja contorno sombra encerra alto alta
baixa cima tras longo longa curto curta perto longe rapida lento tela letra estilo dura demora vezes dobro metade
resto maximo minimo talo""".split())
EMOJI_NOME = {}
for _n, _l in {"risada": "😂🤣😆😹", "fogo": "🔥", "dinheiro": "💰💸🤑💵", "coracao": "❤😍", "palmas": "👏", "susto": "😱😨",
               "caveira": "💀☠", "raiva": "😡🤬😠", "carro": "🚗🚘", "choro": "😭😢", "olhos": "👀", "pensando": "🤔",
               "cem": "💯", "pare": "🛑✋", "vergonha": "🙈😳"}.items():
    EMOJI_NOME.update(dict.fromkeys(_l, _n))


# ------------------------------------------------------------------ correção de digitação
def som_de(w: str) -> str:
    """Chave pelo som: "muzica" e "musica", "asselera" e "acelera" caem na mesma; letra repetida conta uma vez."""
    w = re.sub(r"(.)\1+", r"\1", w)
    for a, b in (("ch", "x"), ("sh", "x"), ("ph", "f"), ("qu", "k"), ("lh", "li"), ("nh", "ni"), ("h", "")):
        w = w.replace(a, b)
    w = re.sub(r"[cg](?=[ei])", lambda m: "s" if m.group(0) == "c" else "j", w)
    w = w.translate(str.maketrans({"c": "k", "q": "k", "z": "s", "y": "i", "w": "u"}))
    w = re.sub(r"l(?=[bcdfgjkmnpqrstvx]|$)", "u", re.sub(r"(.)\1+", r"\1", w))              # "auta" e "alta"
    return re.sub(r"m(?=[bcdfgjklnpqrstvx])", "n", w)


COMANDOS = {w for tab in (ACAO, OBJETO, REACAO, CORES, MARCAS, MAIOR, MENOR, GRANDE, ORDINAIS, FORTE, LEVE) for w in tab
            if w.isalpha() and len(w) > 2}
CONHECIDAS = COMANDOS | set(PASSADO) | FALAR | ENCHE | COMUNS | PRONOME | set(ABREV.values())


def _sem_uma(w: str) -> set:
    return {w[:i] + w[i + 1:] for i in range(len(w))}


# comandos mais usados ganham o empate ("botaa" -> "bota", não "bote")
_PESO = {w: k for k, w in enumerate(
    "corta tira bota coloca escreve deixa legenda musica texto titulo zoom risada acelera congela treme desfaz volta "
    "apaga "
    "muta aumenta abaixa placa verde amarelo vermelho branco azul maior menor pausas transicao "
    "comeco final aqui".split())}
_POR_SOM: dict = {}
_POR_FALTA: dict = {}
_RAROS = """
tacar socar enfiar encaixar lascar lancar plantar tascar grafar cropar decepar atenuar resgatar paralisar freezar
vibrar zoomar reprisar clonar calar pixelar mascarar ocultar blurar desborrar destampar liberar revelar rachar splitar
fatiar deslocar desmanchar anular processar concluir mesclar imitar centralizar alinhar conservar zerar eliminar
retornar reforcar apressar deletar descartar soltar mandar configurar transformar pintar virar passar usar criar jogar
tocar ligar""".split()
# só se corrige PARA palavra de comando comum: ir para verbo raro ("cada" -> "cala") atrapalha mais que ajuda
_BASE = {w for a, l in _REGULARES.items() for x in l.split() if x not in _RAROS for w in (x[:-1], x)} | {
    w for l in _IRREGULARES.values() for w in l.split() if w not in ("suma", "some", "una", "une", "unir", "meter",
                                                                     "surge", "trema", "cresca", "ver",
                                                                     "ponho", "poem", "poen", "boto", "coloco",
                                                                     "entra", "entrar", "partir")} | {
    w for tab in (OBJETO, REACAO, CORES, MARCAS, MAIOR, MENOR, GRANDE, ORDINAIS) for w in tab} - set(
    "face close closes caption captions beat plim cash bool boom gif gifs print pink prata indin sino tiro pop miado "
    "latido fogos choque real reais "
    "raiva preta pretas rosas roxa roxas lilas bege branca_ nono sexto setimo oitavo resto fundo valor valores toda "
    "todo".split())
for _w in sorted(_BASE & COMANDOS, key=lambda w: (_PESO.get(w, 99), len(w), w)):
    if len(_w) >= 4:
        _POR_SOM.setdefault(som_de(_w), _w)
        for _d in _sem_uma(_w) | {_w}:
            _POR_FALTA.setdefault(_d, []).append(_w)


def distancia(a: str, b: str, teto: int = 2) -> int:
    """Distância de edição contando troca de letras vizinhas como um erro só; para de contar no teto."""
    if abs(len(a) - len(b)) > teto:
        return teto + 1
    ant2, ant = [], list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        atual = [i]
        for j, y in enumerate(b, 1):
            v = min(ant[j] + 1, atual[j - 1] + 1, ant[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                v = min(v, ant2[j - 2] + 1)
            atual.append(v)
        if min(atual) > teto:
            return teto + 1
        ant2, ant = ant, atual
    return ant[-1]


def corrigir(w: str, nao_mexer=frozenset()) -> str:
    """Palavra digitada -> palavra de comando mais perto. O que já é palavra conhecida ou está em `nao_mexer`, fica."""
    if w in ABREV:
        return ABREV[w]
    if w in CONHECIDAS or w in nao_mexer or len(w) < 4 or not w.isalpha():
        return w
    for t in (re.sub(r"(.)\1+", r"\1", w), re.sub(r"(.)\1{2,}", r"\1\1", w)):      # "legendaaa", "zoooom"
        if t in CONHECIDAS or t in ABREV:
            return ABREV.get(t, t)
    raiz = re.sub(r"(z?inh[oa]s?|z?ao|z?ona)$", "", w)     # "zoomzão", "textinho", "palminha"
    raiz = next((r for r in (raiz, raiz + "o", raiz + "a", raiz + "as") if r in OBJETO or r in REACAO), "") \
        if raiz != w and len(raiz) > 2 else ""
    if raiz:
        return raiz
    if len(w) > 18:
        return w
    s = _POR_SOM.get(som_de(w))
    if s:
        return s
    cand = dict.fromkeys(_POR_FALTA.get(w, []))
    for d in _sem_uma(w):
        cand.update(dict.fromkeys(_POR_FALTA.get(d, [])))
    melhor, nota = w, 99.0
    for c in cand:
        teto = 2 if min(len(w), len(c)) >= 8 else 1
        d = distancia(w, c, teto)
        if d > teto or (len(w) == 4 and w[0] != c[0]):
            continue
        n = d + (0.3 if w[0] != c[0] else 0.0) + _PESO.get(c, 99) / 1000.0
        if n < nota:
            melhor, nota = c, n
    return melhor


# ------------------------------------------------------------------ quebrar a frase em pedaços
class Tok:
    """Um pedaço da frase: `orig` como veio, `n` normalizado, `c` corrigido, `k` tipo (pal, num, tempo...)."""
    __slots__ = ("orig", "n", "c", "ini", "fim", "k")

    def __init__(self, orig, n, c, ini, fim, k):
        self.orig, self.n, self.c, self.ini, self.fim, self.k = orig, n, c, ini, fim, k

    def __repr__(self):
        return f"{self.c or self.orig}/{self.k}"


_PEDACO = re.compile(
    r"[“\"«”](?P<asp>[^\"”»“«\n]{1,300})[”\"»“]|(?<!\w)['‘](?P<asp1>[^'’\n]{1,300})['’](?!\w)"
    r"|(?P<tempo>(?<!\d)\d{1,3}(?::[0-5]\d){1,2}(?!\d))"
    r"|(?P<tempo2>(?<!\d)\d{1,3} ?(?:minutos?|min|m) ?(?:e )?[0-5]?\d ?(?:segundos|segs?|s)?\b)"
    r"|(?P<hex>#[0-9a-fA-F]{6}\b)|(?P<arr>@[\w.]*)"
    r"|(?P<grana>[Rr]\$\s?\d[\d.,]*\d|[Rr]\$\s?\d|[Rr]\$)"
    r"|(?P<num>\d+(?:[.,]\d+)*(?:\s?%|[xX]\b|[ªº]|[oa]\b)?)|(?P<pal>[^\W\d_]+(?:[-'’][^\W\d_]+)*)"
    r"|(?P<pont>[,.;:!?…\n]+|\s[-–—]\s|[-–—])|(?P<emo>[^\w\s])")


def gritos(toks: list) -> frozenset:
    """Posições escritas em MAIÚSCULA numa frase que tem minúscula: é o texto que a pessoa quer na tela, não comando.
    Uma palavra só, e conhecida ("SEMPRE", "LEGENDA"), é ênfase, a não ser logo depois de "escreve"."""
    letras = [t for t in toks if t.k == "pal"]
    if not any(t.orig.islower() for t in letras):
        return frozenset()
    out, k = set(), 0

    def cheia(t):
        o = "".join(c for c in t.orig if c.isalpha())
        return t.k == "pal" and len(o) > 1 and o.isupper()
    while k < len(toks):
        if not cheia(toks[k]):
            k += 1
            continue
        a = b = k
        while a > 0 and (toks[a - 1].k in ("num", "grana") and toks[a - 1].n != "r$"
                         or toks[a - 1].orig in ("A", "O", "E", "É", "À")):
            a -= 1
        while b + 1 < len(toks) and (cheia(toks[b + 1]) or toks[b + 1].orig in ("A", "O", "E", "É", "À")
                                     or toks[b + 1].k in ("num", "grana") or
                                     toks[b + 1].k == "pont" and b + 2 < len(toks) and cheia(toks[b + 2])):
            b += 1
        # "FERMENTO 10g"
        if toks[b].k == "num" and b + 1 < len(toks) and toks[b + 1].k == "pal" and toks[b + 1].ini == toks[b].fim:
            b += 1
        w = toks[k].n
        if b > a or not (w in COMANDOS or w in ENCHE or w in ABREV) or a and ACAO.get(toks[a - 1].c) == "escrever":
            out |= set(range(a, b + 1))
        k = b + 1
    return frozenset(out)


def pedacos(frase: str, nao_mexer=frozenset()) -> list:
    """Frase -> [Tok]. Texto entre aspas vira um pedaço só, que nunca é corrigido nem lido como comando."""
    out = []
    for m in _PEDACO.finditer(frase):
        k, o = m.lastgroup, m.group(0)
        a, b = m.span()
        if k in ("asp", "asp1"):
            out.append(Tok(m.group(k).strip(), "", "", a, b, "aspas"))
        elif k == "pont":
            t = "\n" if "\n" in o else ("-" if o.strip() in ("-", "–", "—") else o.strip()[0])
            out.append(Tok(o, t, t, a, b, "pont"))
        elif k == "emo":
            if o in EMOJI_NOME:
                out.append(Tok(o, EMOJI_NOME[o], EMOJI_NOME[o], a, b, "emoji"))
        elif k == "pal":
            n = norma(o)
            if n:
                nome = bool(out) and o[0].isupper() and not o.isupper() and n not in ABREV        # "tia Cida" é nome
                c = {"é": "eh", "dá": "dah", "dê": "dah"}.get(o.lower()) or (n if nome else corrigir(n, nao_mexer))
                out.append(Tok(o, n, c, a, b, "pal"))
        else:
            n = re.sub(r"\s", "", o.lower())
            tipo = {"tempo": "tempo", "tempo2": "tempo", "hex": "hex", "arr": "arroba", "grana": "grana"}.get(k, "num")
            out.append(Tok(o, n, n, a, b, tipo))
    for i in gritos(out):                    # o texto da pessoa não é corrigido
        if out[i].k == "pal":
            out[i].c = out[i].n
    for i, t in enumerate(out):              # "da um zoom" é verbo; "da corrida" não; "dá pra…" só pede licença
        prox = out[i + 1].c if i + 1 < len(out) else ""
        if t.k == "pal" and t.c in ("da", "dah", "dar"):
            t.c = "pode" if prox in ("pra", "para", "pro") else "dah" if prox in _DEPOIS_DE_DAR or t.c != "da" else "da"
            alvo = out[i + 2] if i + 2 < len(out) else None
        elif t.c in ("faz", "faca", "fazer") and prox in ("um",
                                                          "uns") and i + 2 < len(out) and out[i + 2].c in ("corte",
                                                                      "cortes"):
            t.c = "corta"
        elif t.c == "sair" and i and out[i - 1].c in ("pode", "podia", "podem", "deve", "devia"):     # "isso pode sair"
            t.c = "tirar"
        elif t.c[:3] == "jog" and t.c in ACAO and any(x.c == "fora" for x in out[i + 1:i + 5]):    # "joga isso fora"
            t.c = "tira"
            next(x for x in out[i + 1:i + 5] if x.c == "fora").c = "porfavor"
        if t.k == "pal" and t.c == "dah":
            if prox in ("um", "uma") and alvo:      # "dá uma acelerada", "dá um corte" = acelera, corta
                if alvo.c == "corte":
                    t.c = "corta"
                elif alvo.n.endswith("ada") and alvo.n[:-2] in ACAO:
                    t.c, alvo.c = "pode", alvo.n[:-2]
    return out


_DEPOIS_DE_DAR = set("um uma uns umas zoom close replay play tremida tremor mais stop fade".split())
