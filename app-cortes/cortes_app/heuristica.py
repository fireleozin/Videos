"""Modo sem IA (v2.1, app 1.4.0): escolha dos momentos e textos sem IA paga. Vale para QUALQUER canal.

Tudo aqui é genérico (vlog/fala em PT-BR). O que é de um tema (ex.: "motorista": corrida, dinâmico, km) fica em
TEMAS e só pesa quando o tema do canal está ativo (config "temas": {canal: "motorista" | "generico" | "auto"};
"auto" detecta pela própria fala do lote). Num canal genérico o peso do tema é zero.

Unidade de corte = FRASE montada das palavras do Whisper. Fronteiras e lixo (nunca entram no corte): voz de GPS/app,
cortesia isolada com terceiros ("boa noite", "obrigado, tchau"), oração. Sinais (todos relativos ao próprio
arquivo): léxico, estrutura (gancho → desfecho), energia da fala (volume + tom + ritmo), som alto sem fala
(reação), risada/grito (pausas.eventos_som), rosto na câmera, confiança do Whisper.

Depois da escolha (`finalizar`, vale também para os cortes do Claude): poda de retakes e muletas, campo `ocultar`
(o que o render bipa/mascara), sugestão de cold open (`abrir_com`, desligada) e selos de horário no arco do dia.
Formatos dos campos novos: docs/API.md, seção "Plano (modo cortes)".
"""
import re
import unicodedata
from datetime import datetime, timedelta

import numpy as np

from . import pausas, textos

fim_de_frase = textos.fim_de_frase
VERSAO_PLANO = 2


def norm(t) -> str:
    """minúsculas, sem acento, sem aspas curvas nem pontuação (para comparar falas)."""
    t = unicodedata.normalize("NFKD", str(t or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[“”„\"'’‘`´]", "", t)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


# ---------------------------------------------------------------- voz do GPS / app de navegação ou de corrida
GPS = re.compile(
    r"(\bvirem? (à|a|na)\b|\bvire\b|\bsiga\b|\bem \d+ ?(metros|m)\b|desembarque d|embarque d|corrida para o local|"
    r"rota recalculada|recalculando|seu destino|\bdirija(-se)?\b|pegue a saída|mantenha-se|na rotatória|chegou ao|"
    r"voc[êe] chegou|faça (um )?retorno|cinto de segurança|usar o cinto|lembre-se de|continue (na|pela|em)\b|"
    r"radar (reportado|à frente)|local de partida|entre (à|a) (direita|esquerda)|saída \d)", re.I)
# palavras que nunca podem aparecer na legenda final (voz de GPS/app por baixo da fala, oração)
PROIBIDAS_LEGENDA = re.compile(r"^(vire|virem|siga|dirija|dirija-se|cinto|satan[aá]s|satanas)$", re.I)
# 1.7.4: as duas regras acima são de quem grava com o GPS falando o dia todo (canal de motorista). Numa receita, num
# passeio ou numa conversa, "vire a massa", "siga a receita" e "cinto" são fala de verdade e sumiam do corte, da edição
# e da legenda. Ali só é voz de GPS a frase que é INTEIRA uma ordem de navegação ("Em 300 metros, vire à direita."):
# "Siga em frente, não desista" e "a gente chegou ao destino, eu não acredito!" ficam, e um segmento do Whisper com as
# duas coisas perde só a parte do GPS (palavras_de_gps). O vídeo leva a marca v["_neutro"] (marcar_neutros).
_VIA = r"(?:rua|avenida|av\.?|rodovia|estrada|via|marginal|alameda|br|sp|rj|mg)\b"
_LADO = r"(?:à|a)\s+(?:sua\s+)?(?:direita|esquerda)"
_DISTANCIA = r"[\w,.]+\s*(?:metros|m|quil[ôo]metros?|km)\b"
_ORDEM_GPS = rf"""(?:
   (?:vire|virem|saia|entre|mantenha(?:-se)?|curva)\s+(?:levemente\s+|suave\s+|acentuada\s+)?{_LADO}
      (?:\s+(?:na|no|em|para|pela|pelo)\s+[\w.\- ]{{1,50}})?
 | (?:na\s+(?:pr[óo]xima\s+)?rotat[óo]ria,?\s*)?pegue\s+(?:a|o)\s+(?:\w+\s+)?(?:sa[íi]da(?:\s+(?:\d+|para|à|em\s+dire[çc][ãa]o)[^.!?]{{0,60}})?
      |rampa\s+de\s+acesso[^.!?]{{0,60}})
 | use\s+(?:a|as)\s+(?:\w+\s+)?faixas?\s+da\s+(?:direita|esquerda)[^.!?]{{0,70}}
 | siga\s+(?:em\s+frente(?:\s+por\s+{_DISTANCIA}|\s+na\s+rotat[óo]ria)?
      |(?:para\s+o|na\s+dire[çc][ãa]o|em\s+dire[çc][ãa]o\s+ao)\s+(?:norte|sul|leste|oeste|nordeste|noroeste|sudeste|sudoeste)
         (?:\s+(?:na|pela|em)\s+[\w.\- ]{{1,50}})?
      |(?:na|pela|por)\s+{_VIA}(?!\s+da\s+vida)[\w.\- ]{{0,60}})
 | continue\s+(?:em\s+frente(?:\s+por\s+{_DISTANCIA})?|por\s+{_DISTANCIA}[\w.\- ]{{0,40}}|(?:na|pela|em)\s+{_VIA}[\w.\- ]{{0,50}})
 | fa[çc]a\s+(?:um\s+|o\s+)?retorno(?:\s+(?:assim|logo)\s+que\s+poss[íi]vel|\s+quando\s+poss[íi]vel)?
 | (?:voc[êe]\s+)?chegou\s+ao\s+(?:seu\s+)?destino
 | (?:o\s+)?(?:seu\s+)?destino\s+(?:est[áa]|estar[áa]|fica)\s+{_LADO}
 | (?:radar|pol[íi]cia|perigo|acidente|objeto|buraco|ve[íi]culo)\b[\w ]{{0,30}}\s+(?:à\s+frente|reportad[oa][\w ]{{0,20}})
 | mantenha-se\s+na\s+faixa\s+da\s+(?:direita|esquerda)
 | retorne\s+(?:assim\s+que|quando)\s+poss[íi]vel
 | rota\s+recalculada | recalculando(?:\s+(?:a\s+)?rota)?
 | voc[êe]\s+est[áa]\s+na\s+rota\s+mais\s+r[áa]pida(?:,?\s+(?:apesar|e\s+deve|com)\b[^.!?]{{0,60}})?
 | h[áa]\s+(?:um\s+|uma\s+)?(?:congestionamento|lentid[ãa]o)\s+de\s+[^.!?]{{1,20}}\s+à\s+frente
 | mantenha\s+a\s+(?:direita|esquerda)(?:\s+(?:na|no|para)\s+[\w.\- ]{{1,40}})?
 | lembre-se\s+de\s+(?:usar|colocar|p[ôo]r)\s+o\s+cinto(?:\s+de\s+seguran[çc]a)?
 )"""
GPS_NEUTRO = re.compile(rf"""^\s*(?:(?:em|daqui\s+a)\s+{_DISTANCIA},?\s*)?(?:(?:depois|ent[ãa]o|em\s+seguida|aten[çc][ãa]o|cuidado),?\s*)?
 {_ORDEM_GPS}(?:,?\s+(?:e,?\s+)?(?:depois|em\s+seguida|logo\s+depois),?\s+{_ORDEM_GPS})?\s*\.?\s*$""", re.I | re.X)
_ABREVIA = re.compile(r"^(?:av|al|r|rod|est|p[çc]a?|dra?|sra?|km|n)\.$", re.I)      # "na Av. Brasil": não acaba a frase
PROIBIDAS_NEUTRO = re.compile(r"^(satan[aá]s|satanas)$", re.I)


def marcar_neutros(videos: list, cfg: dict) -> list:
    """Põe v["_neutro"] nos vídeos de um lote que não é de canal de motorista (sem a marca: regras de sempre)."""
    from . import canais
    neutro = not canais.eh_motorista(cfg or {}, (cfg or {}).get("canal"))
    for v in videos:
        v["_neutro"] = neutro
    return videos

# ---------------------------------------------------------------- lixo: cortesia isolada e oração
CORTESIA_NUCLEO = re.compile(r"\b(obrigad[oa]|tchau|valeu|bom dia|boa tarde|boa noite|tudo bom|tudo bem|tenha um|"
                             r"bom servi[çc]o|voc[êe] tamb[ée]m|at[ée] mais|boa viagem|de nada|por favor|"
                             r"com licen[çc]a|pode ir)\b", re.I)
CORTESIA_PAL = set(norm("muito obrigado obrigada tchau valeu bom boa dia tarde noite tudo bem tenha um uma ótimo ótima "
                        "viu certinho serviço você também até mais de nada por favor opa oi olá pode ir agora e aí né "
                        "sim beleza show isso tá ok com licença viagem senhor senhora moço moça amigo amiga").split())
ORACAO_FORTE = re.compile(r"deus aben[çc]o|me proteja|te pe[çc]o|te imploro|me guie|\bam[ée]m\b|pai nosso|"
                          r"ave maria|em nome de jesus|senhor (jesus|deus)|\bsatan|nossa senhora (me|nos)", re.I)
ORACAO_VIZINHA = re.compile(r"\bpai\b|\bdeus\b|\bsenhor\b|aben[çc]|prote[jg]|\bguie\b|nada aconte[çc]a|\bmeu guia\b",
                            re.I)

# ---------------------------------------------------------------- léxico genérico (peso, padrão)
L = lambda *ps: re.compile("|".join(ps), re.I)
LEX = {
    "dinheiro": (2.0, L(r"\breais\b", r"r\$ ?\d", r"\bconto\b", r"\bmangos?\b", r"mangotes?", r"\bgrana\b", r"\bfatur",
                       r"\bganh(ei|ou|ar|ava|ando|o)\b", r"\bpag(ando|ou|a|ar) (mal|bem|igual|pouco|muito)", r"\blucro\b",
                       r"\bgorjeta", r"\bdinheiro\b", r"\bgastei\b", r"\bpaguei\b", r"\bcustou\b", r"\bsal[áa]rio\b",
                       r"\btaxa\b")),
    "numero": (0.8, L(r"\b\d+([.,]\d+)?\b", r"\bmil\b", r"\bcem\b|\bcento\b|\bduzent|\btrezent|\bquatrocent|\bquinhent")),
    "surpresa": (2.2, L(r"(você|cê|tu) é louco", r"\bcê louco", r"\bcaraca\b", r"\bcaramba\b", r"\bnossa\b",
                       r"n[ãa]o é poss[íi]vel", r"olha (isso|onde|o que|como|lá|aí)", r"\bacredita\b", r"n[ãa]o acredit",
                       r"o que é isso", r"que isso", r"\bsocorro\b", r"mano do céu", r"\bsurreal\b", r"\bdo nada\b",
                       r"\bviolento\b", r"a milh[ãa]o", r"\bchama!", r"\bmeu deus\b(?! (seja|me|aben))")),
    "desabafo": (1.8, L(r"n[ãa]o é f[áa]cil", r"\bcansa[çc]o\b", r"\bquebrado\b", r"coluna chora", r"\bcomplicado\b",
                       r"\bpauleira\b", r"\bcorreria\b", r"\bperrengue", r"\bparado\b",
                       r"\bp\*?rra\b|\bporra\b", r"puta que pariu", r"\bc\*?ralho\b|\bcaralho\b", r"vai tomar banho",
                       r"\bloucura\b", r"\bno osso\b")),
    "publico": (2.0, L(r"\bchut(a|e) a[íi]", r"qual (que )?é o chute", r"\bcomenta", r"coment[áa]rio",
                      r"o que (vocês|cê|você) acha", r"\bquanto (será|vocês acham|você acha)", r"\bme fala\b",
                      r"\bvocê sabia\b", r"\bimagina\b")),
    "resultado": (1.6, L(r"\bfechamento\b", r"\bresultado\b", r"\bdeu\b \d|\bdeu \w+ reais", r"\bchegamos\b", r"\bconseguimos\b",
                        r"\bbat(i|eu|er) a meta", r"\bdobr(o|ar) (da|a) meta", r"\bno final\b", r"\btotal\b",
                        r"\bfaturamento\b", r"olha o que eu falei", r"t[áa] vendo")),
    "historia": (1.4, L(r"\berrei\b", r"\besqueci\b", r"\bperdi\b", r"\bmulta\b", r"\bpol[íi]cia\b", r"\bbriga\b",
                       r"\bgolpe\b", r"\bb[êe]bad", r"\bvomit", r"\bele falou\b|\bela falou\b", r"\bme pediu\b",
                       r"\bprimeira vez\b", r"\bnunca\b", r"olha onde eu vim parar", r"\bvim parar\b")),
    "humor": (2.5, L(r"\bk{3,}", r"\b(ha){2,}", r"\brs{2,}\b", r"\bkkk")),
    # P4 (1.4.1): finanças pessoais (pilar "meta financeira"/investimentos); vale para qualquer canal
    "financas": (1.6, L(r"\binvest(i|imos|ir|indo|imento|imentos|e)\b", r"\bcdb\b", r"\btesouro( direto| selic)?\b",
                        r"\bcaixinha\b", r"\brend(eu|endo|imento|e)\b", r"\breserva( de emerg[êe]ncia)?\b",
                        r"\bguardei\b", r"\bpoupan[çc]a\b", r"\bjuntei\b", r"\baplic(ei|ar|a[çc][ãa]o)\b")),
}
# léxico de tema: só pesa com o tema ativo no canal
TEMAS = {
    "motorista": {
        "app": (0.6, L(r"\buber\b", r"\b99\b", r"\bblack\b", r"\bcomfort\b", r"\bdin[âa]mico", r"\bcorrida", r"\bviagem\b",
                      r"\bpassageir", r"\bcancel", r"\bavalia", r"\bnota\b", r"\bmeta\b", r"\bmapa\b", r"\btocou\b|\btoca\b",
                      r"\bcombust[íi]vel\b", r"\bgasolina\b|\betanol\b", r"\btarifa")),
        "distancia": (1.0, L(r"quil[ôo]metros?", r"\bkm\b", r"\bkm\s*\d", r"\brodamos\b|\brodei\b|\brodando\b")),
        "corrida": (1.4, L(r"\bveio uma (viagem|corrida)", r"\bpeguei (uma|outra) (viagem|corrida)", r"\btocou uma\b",
                           r"n[ãa]o toca nada")),
        # P4 (1.4.1): o estágio do Danilo na Mercedes (só pesa no tema motorista)
        "estagio": (1.2, L(r"\bmercedes\b", r"\best[áa]gio\b", r"\bestagi[áa]ri[oa]\b")),
    },
}
RUIM = {   # penalidades (peso negativo)
    "abertura_encerramento": (3.0, L(r"seja(m)? (muito )?bem[- ]vind", r"mais um v[íi]deo do canal", r"deixa (seu|o) like",
                                     r"se inscreve", r"at[ée] o pr[óo]ximo v[íi]deo", r"\btamo junto\b", r"ativa o sininho",
                                     r"\bfortalecida\b")),
    "cortesia": (1.6, L(r"bom dia,? tudo bom", r"boa (tarde|noite),? tudo bom", r"\bobrigad[oa]\b", r"tenha um[a]? [óo]tim",
                        r"\btchau\b", r"bom servi[çc]o", r"\bvoc[êe] tamb[ée]m\b", r"\bcertinho\b")),
    "oracao": (2.5, L(r"deus aben[çc]oe", r"me proteja", r"te pe[çc]o", r"\bpai\b.*\bguie|\bme guie\b", r"\bsatan", r"\bdiabo\b")),
    "enrolacao": (0.4, L(r"vamos que vamos", r"bora que bora", r"\bbora,? bora", r"\bt[áa] ligado\b", r"\bentendeu\?")),
}
CONECTIVO_INICIO = re.compile(r"^(e|ou|mas|que|porque|pra|para|de|do|da|com|então|tipo|né|daí|se|nem|no|na)\b", re.I)
FINAL_FRACO = re.compile(r"\b(o|a|de|do|da|que|e|com|pra|para|no|na|um|uma|se|eu|mas|por|tipo|aí|é|ou|nosso|meu)[,]?$",
                         re.I)
# gancho dos 3 primeiros segundos
G_SURPRESA = re.compile(r"(voc[êe]|c[êe]|tu) (é|e) louco|\bc[êe] louco|\bcaraca\b|\bcaramba\b|\bmeu deus\b|"
                        r"n[ãa]o acredit|olha (isso|isto|s[óo]|o que|onde|l[áa]|aqui|como)|\bsocorro\b|que isso|"
                        r"n[ãa]o é poss[íi]vel|\bchama!", re.I)
G_EMOCAO = re.compile(r"vai tomar banho|puta que pariu|n[ãa]o aguento|que raiva|\babsurdo\b|\bna moral\b|"
                      r"n[ãa]o toca nada|\bsocorro\b|\bperrengue\b|\bque [óo]dio\b", re.I)
# cumprimento/encerramento de abertura que o corte pula ("Fala rapaziada,", "É isso aí galera,", "Bom, rapaziada,")
ABERTURA = re.compile(r"^(?:(?:fala|oi|ol[áa]|opa|salve|e a[íi]|bom dia|boa tarde|boa noite|é isso a[íi]|bom|então)"
                      r"[,!.]?\s+)+(?:(?:rapaziada|galera|gente|pessoal|mo[çc]ada|turma|fam[íi]lia|meu povo|mano)[,!.]?\s+)?"
                      r"(?:é isso a[íi][,!.]?\s+)?", re.I)
G_SEGUNDA_PESSOA = re.compile(r"^(rapaziada|galera|gente|pessoal|mo[çc]ada|turma|fam[íi]lia|meu povo|olha|[óo]|ei)\b|"
                              r"\b(voc[êe]s?|c[êe]|tu)\b", re.I)
VOCATIVO = {"rapaziada", "galera", "gente", "pessoal", "mocada", "turma", "familia", "mano", "cara", "meu", "povo"}
G_CUMPRIMENTO = re.compile(r"^(fala|oi|ol[áa]|opa|e a[íi]|salve|bom dia|boa tarde|boa noite)\b", re.I)
G_CONTEXTO = re.compile(r"deixa eu (te |vos |lhes )?(contar|falar|explicar|mostrar)|como eu (falei|disse)|igual eu falei|"
                        r"continuando|voltando (aqui|ao)|\bbom,? (então|basicamente)|\bent[ãa]o,? (é|tipo)\b", re.I)
# arco do dia (genérico): anúncio de meta/plano/pergunta → resultado
SETUP = re.compile(r"qual (que )?é a met|\bmet(a|inha|azinha)\b|\bobjetivo\b|o plano (é|de hoje)|hoje (eu )?vou\b|"
                   r"vamos ver se|ser[áa] que (d[áa]|eu consigo|vai)|quanto (ser[áa]|voc[êe]s acham)|chut(a|e) a[íi]|"
                   r"qual (que )?é o chute|\bdesafio\b|vou trazer o resultado|depois eu (mostro|conto|falo)|"
                   r"chegando l[áa] eu mostro", re.I)
PAYOFF = re.compile(r"\bresultado\b|\bconseguimos\b|\bconsegui\b|\bbat(i|emos|eu) a meta|\bchegamos\b|\bdeu \d|"
                    r"\bfechamento\b|\bno final\b|\btotal\b|dobr\w* (a|da) meta|valeu a pena|miss[ãa]o cumprida|"
                    r"\bfaturamento\b|\bfaturei\b", re.I)
# vida privada de terceiro (passageiro, convidado): salário, aposentadoria, aluguel, dívida, doença, separação...
PRIVADO = re.compile(r"\bsal[áa]rio\b|\baposentad|\baluguel\b|\bd[íi]vida|\bdevendo\b|\bdoen[çc]a|\bdoente\b|"
                     r"\bc[âa]ncer\b|\bsepara[çr]|\bdiv[óo]rcio|\btrai[uç]|\bpres[oa]\b|\bcadeia\b|\bdemitid|"
                     r"\bdesempregad|\bganhava\b|\bimposto\b|\bpens[ãa]o\b|\bherança\b", re.I)
FECHAMENTO_DIA = re.compile(r"\bfechamento\b|\bencerramento\b|resumo do dia|balan[çc]o do dia|\bfim do dia\b|"
                            r"final do dia|terminamos o dia|acabou o dia|\bmais um dia\b", re.I)
PALAVRAS_VAZIAS = set(norm("a o e é de do da dos das que eu tu ele ela nos nós a gente um uma uns umas no na nos nas em pra "
                           "pro para por com se mas ou aí ai né tá ta ó então tipo mano rapaziada galera isso esse essa "
                           "aqui lá la já ja não nao sim vai vou foi tem ter muito mais menos bem só so meu minha nosso "
                           "nossa seu sua também tambem quando como onde porque pq ser estar tô to vamos bora cara "
                           "certo hoje agora ainda").split())


def _lex(texto: str, tabela: dict) -> dict:
    return {k: len(p.findall(texto)) for k, (w, p) in tabela.items()}


def _pontos_lex(c: dict, tabela: dict, teto: int = 4) -> float:
    return sum(tabela[k][0] * min(n, teto) for k, n in c.items() if k in tabela)


# 1.7.4: "essa massa rende 12 porções", "deixa de reserva", "caixinha de creme de leite" e "apliquei a massa" não são
# investimento. Fora do tema motorista (onde "a meta financeira" é o assunto), finanças só com a expressão inteira.
FINANCAS_NEUTRO = (1.6, L(r"\binvest(i|imos|ir|indo|imento|imentos)\b", r"\bcdb\b", r"\btesouro (direto|selic)\b",
                          r"\brenda (fixa|extra|passiva)\b", r"\breserva de emerg[êe]ncia\b", r"\bpoupan[çc]a\b",
                          r"\bjuntei \S+ (reais|mil)\b|\bjuntei (dinheiro|grana)\b"))


def tabela_lex(tema: str | None) -> dict:
    """Léxico genérico + o do tema ativo (se houver)."""
    if tema != "motorista":
        return {**LEX, "financas": FINANCAS_NEUTRO, **TEMAS.get(tema or "", {})}
    return {**LEX, **TEMAS.get(tema or "", {})}


def teto_por_video(duracao: float) -> int:
    """Quantos cortes um arquivo pode dar: vídeo curto (< 5 min) = 1 assunto = 1 corte; depois, 1 a cada ~6 min
    (uma gravação de 1 h dá até 10). O espaçamento de 20 s entre cortes do mesmo arquivo continua."""
    d = float(duracao or 0)
    return 1 if d < 300 else max(2, int(d // 360) + 1)


def teto_folgado(duracao: float, a_cada: float = 55.0) -> int:
    """1.8.2 (pedido da dona: 4 min e meio deram 1 corte só): o teto de cima é para um vídeo não tomar o lote de vários. Quando falta corte
    para o lote, e nas "Outras sugestões", cabe 1 a cada `a_cada` s (mais, se a pessoa pediu cortes compridos)."""
    return max(teto_por_video(duracao), int(float(duracao or 0) // a_cada))


# palavras que SÓ quem trabalha com app de corrida fala (o "auto" só liga o tema com elas; "meta", "corrida",
# "viagem", "mapa", "nota", "black", "toca" aparecem em qualquer canal: jogo, culinária, vlog)
TEMA_EXCLUSIVO = {
    "motorista": re.compile(r"\bpassageir[oa]s?\b|\buber\b|\b99 ?pop\b|\bdin[âa]mico\b|\bkm rodad|\bquil[ôo]metros rodados|"
                            r"\bcorrida (do|da|no|na) (app|aplicativo|uber|99)\b|\bmotorista de (app|aplicativo)\b|"
                            r"\bcomfort\b|\buber ?x\b|\bembarque\b|\bdesembarque\b|\btaxa do app", re.I),
}


def tema_do_lote(videos: list, cfg: dict) -> str | None:
    """Tema do canal: config "temas" {canal: nome|"generico"|"auto"}. Canal sem tema configurado = GENÉRICO.
    "auto": liga o tema só com palavras exclusivas dele (TEMA_EXCLUSIVO), 6+ vezes e em 0,4%+ das palavras.
    None = canal genérico (títulos, descrições e hashtags nunca falam de motorista)."""
    canal = cfg.get("canal") or ""
    from . import canais
    escolhido = str(canais.tema(cfg, canal) if canal else "generico")   # 1.7.2: sem escolha, o do tipo do canal
    if escolhido in TEMAS:
        return escolhido
    if escolhido != "auto":
        return None
    texto = " ".join(s["texto"] for v in videos for s in (v.get("transcricao") or {}).get("segmentos", []))
    n = max(len(texto.split()), 1)
    melhor, hits = None, 0
    for nome, rx in TEMA_EXCLUSIVO.items():
        h = len(rx.findall(texto))
        if h > hits:
            melhor, hits = nome, h
    return melhor if hits >= 6 and hits / n >= 0.004 else None


PLATAFORMAS = {"#uber": r"\buber\b", "#99pop": r"\b99\b|noventa e nove|\b99 ?pop", "#99": r"\b99\b|noventa e nove",
               "#indrive": r"in ?drive", "#cabify": r"cabify", "#ifood": r"ifood|i food", "#rappi": r"rappi"}


# listas padrão das versões anteriores (se a config ainda tem uma delas, ninguém editou: vale o padrão novo)
HASHTAGS_PADRAO_ANTIGOS = {"#motoristadeaplicativo #uber #99pop #humor #fyp"}


def hashtags_do_canal(cfg: dict) -> str:
    """Hashtags do canal do lote: `canais[i].hashtags` (por canal; canal sem o campo = sem hashtags fixas, o gerador
    põe só as do conteúdo). 1.7.2: a lista global antiga foi gravada no canal padrão na migração (canais.migrar);
    `hashtags_filtrar_plataformas` (só na lista que o app trazia) tira "#uber"/"#99pop" quando ninguém falou."""
    from . import canais
    canal = cfg.get("canal") or canais.canal_padrao(cfg)
    c = canais.canal(cfg, canal) or {}
    tags = str(c.get("hashtags") or "").strip() if isinstance(c.get("hashtags"), str) else ""
    texto = cfg.get("_texto_lote")
    if texto is not None and c.get("hashtags_filtrar_plataformas") is True \
            and canais._norm_tags(tags) in {canais._norm_tags(x) for x in canais.HASHTAGS_ANTIGAS}:
        tags = " ".join(t for t in tags.split() if not (t.lower() in PLATAFORMAS
                                                        and not re.search(PLATAFORMAS[t.lower()], texto, re.I)))
    return tags


# ---------------------------------------------------------------- frases
def _inicios_segmento(tr: dict) -> set:
    """Índices das palavras que começam um segmento do Whisper (boa pista de começo de frase)."""
    pal, marcas, k = tr.get("palavras") or [], set(), 0
    for s in tr.get("segmentos", []):
        toks = s["texto"].split()
        if not toks:
            continue
        alvo = norm(toks[0])
        perto = [(abs(pal[m][0] - s["ini"]), m) for m in range(k, min(k + 80, len(pal)))
                 if abs(pal[m][0] - s["ini"]) <= 2.5 and norm(pal[m][2]) == alvo]
        if perto:
            m = min(perto)[1]
            marcas.add(m)
            k = m + 1
    return marcas


def palavras_de_gps(tr: dict, gap: float = 1.0) -> set:
    """Índices das palavras ditas pela voz de navegação num canal que não é de motorista: cada frase (até o ponto, uma
    pausa grande ou o fim do segmento do Whisper) é GPS ou não é, inteira (GPS_NEUTRO)."""
    pal = tr.get("palavras") or []
    inicios, out, cur = _inicios_segmento(tr), set(), []
    for k in range(len(pal) + 1):
        if cur and (k == len(pal) or k in inicios or pal[k][0] - pausas._fim_real(pal[cur[-1]]) >= gap
                    or (fim_de_frase(pal[cur[-1]][2]) and not _ABREVIA.match(str(pal[cur[-1]][2]).strip()))):
            if GPS_NEUTRO.match(" ".join(str(pal[x][2]).strip() for x in cur)):
                out.update(cur)
            cur = []
        cur.append(k)
    return out


def frases(tr: dict, gap: float = 1.0, max_dur: float = 14.0, tema: str | None = "motorista",
           neutro: bool = False) -> list:
    """Frases a partir das palavras: quebra em pausa >= gap, em pontuação final seguida de pausa (reticências não
    contam) ou no começo de um segmento do Whisper. Marca o lixo: voz do GPS/app ("gps"), oração, cortesia isolada.
    Cada frase: {ini, fim, texto, gps, lixo, n, conf, w0, w1 (índices das palavras)}. neutro: palavras_de_gps."""
    pal = tr.get("palavras") or []
    segs_gps = [] if neutro else [(s["ini"], s["fim"]) for s in tr.get("segmentos", []) if GPS.search(s["texto"])]
    de_gps = palavras_de_gps(tr, gap) if neutro else set()
    inicios = _inicios_segmento(tr)
    out, cur = [], []

    def fecha():
        if cur:
            ini, fim = pal[cur[0]][0], pausas._fim_real(pal[cur[-1]])
            txt = " ".join(str(pal[k][2]) for k in cur).strip()
            meio = (ini + fim) / 2
            gps = cur[0] in de_gps if neutro else any(x < meio < y for x, y in segs_gps) or bool(GPS.search(txt))
            probs = [pal[k][3] for k in cur if len(pal[k]) > 3]
            out.append({"ini": ini, "fim": fim, "texto": txt, "gps": gps, "n": len(cur), "w0": cur[0], "w1": cur[-1],
                        "conf": float(np.mean(probs)) if probs else 1.0})
            cur.clear()

    for k, w in enumerate(pal):
        if cur:
            ult = pal[cur[-1]]
            pausa = w[0] - pausas._fim_real(ult)
            if (pausa >= gap or (k in de_gps) != (cur[-1] in de_gps) or (fim_de_frase(ult[2]) and pausa >= 0.25) or (k in inicios and (pausa >= 0.12 or str(w[2])[:1].isupper()))
                    or (w[0] - pal[cur[0]][0] > max_dur and pausa >= 0.15)):
                fecha()
        cur.append(k)
    fecha()
    # frase de 1-2 palavras sem pontuação final ("403", "Rapaziada,") gruda na seguinte: não é começo de corte
    juntas = []
    for f in out:
        if juntas and juntas[-1]["n"] <= 2 and not juntas[-1]["gps"] and not f["gps"] \
                and f["ini"] - juntas[-1]["fim"] < 1.6 and not fim_de_frase(juntas[-1]["texto"]):
            p = juntas[-1]
            p.update(fim=f["fim"], texto=p["texto"] + " " + f["texto"], w1=f["w1"],
                     conf=(p["conf"] * p["n"] + f["conf"] * f["n"]) / (p["n"] + f["n"]), n=p["n"] + f["n"])
        else:
            juntas.append(f)
    out = juntas
    tab = tabela_lex(tema)
    for f in out:
        f["lex"] = _lex(f["texto"], tab)
        f["ruim"] = _lex(f["texto"], RUIM)
        f["pos"] = _pontos_lex(f["lex"], tab, 2)
        f["neg"] = _pontos_lex(f["ruim"], RUIM, 2)
        f["lixo"] = "gps" if f["gps"] else ""
        if not f["lixo"] and ORACAO_FORTE.search(f["texto"]):
            f["lixo"] = "oracao"
        if not f["lixo"] and CORTESIA_NUCLEO.search(f["texto"]):
            toks = norm(f["texto"]).split()
            if toks and len(toks) <= 12 and sum(t in CORTESIA_PAL for t in toks) / len(toks) >= 0.75:
                f["lixo"] = "cortesia"
    # oração em bloco: as frases vizinhas ("Te peço, pai", "que nada aconteça") também são reza
    for _ in range(3):
        for k, f in enumerate(out):
            if f["lixo"] or not ORACAO_VIZINHA.search(f["texto"]):
                continue
            viz = [out[x] for x in (k - 1, k + 1) if 0 <= x < len(out)]
            if any(v["lixo"] == "oracao" and abs(v["ini"] - f["ini"]) < 25 and
                   (v["fim"] < f["ini"] + 0.1 and f["ini"] - v["fim"] < 3 or f["fim"] < v["ini"] + 0.1 and
                    v["ini"] - f["fim"] < 3) for v in viz):
                f["lixo"] = "oracao"
    return out


def _fora(f: dict) -> bool:
    """Frase que nunca entra num corte (GPS/app, oração, cortesia isolada)."""
    return bool(f.get("gps") or f.get("lixo"))


# ---------------------------------------------------------------- sinais (preparados no pipeline)
def preparar_sinais(v: dict, db=None) -> dict:
    """Preenche no dicionário do vídeo os sinais que a heurística usa (todos relativos ao próprio arquivo):
    - "reacoes": [(ini, fim)] som alto sem fala;
    - "eventos_som": {"t", "risada", "grito"} (pausas.eventos_som);
    - "tons": [(ini, fim, Hz)] por frase do Whisper (vozes.tons, em cache) e "tom_base" (mediana do arquivo);
    - "tom_fn"(a, b): tom médio da fala entre a e b em semitons acima da mediana do arquivo (None sem dado).
    Nada aqui é obrigatório: o que falhar fica vazio e a heurística segue sem."""
    tr = v.get("transcricao") or {}
    if db is None:
        try:
            db = pausas.energia(v["caminho"])
        except Exception:  # noqa: BLE001
            db = None
    if v.get("reacoes") is None:
        v["reacoes"] = pausas.reacoes(tr.get("palavras") or [], db) if db is not None else []
    try:
        v["eventos_som"] = pausas.eventos_som(tr.get("palavras") or [], db, v.get("reacoes"))
    except Exception:  # noqa: BLE001
        v["eventos_som"] = {}
    v.setdefault("tons", [])
    if not v["tons"] and tr.get("segmentos"):
        try:
            from . import vozes
            ts = vozes.tons(v["caminho"], tr["segmentos"])
            v["tons"] = [(float(s["ini"]), float(s["fim"]), float(t)) for s, t in zip(tr["segmentos"], ts) if t]
        except Exception:  # noqa: BLE001
            v["tons"] = []
    hz = [t for _, _, t in v["tons"]]
    v["tom_base"] = float(np.median(hz)) if len(hz) >= 3 else None
    v["tom_fn"] = _fn_tom(v["tons"], v["tom_base"])
    return v


def _fn_tom(tons: list, base: float | None):
    if not tons or not base:
        return None
    limite = base * 1.45          # acima disso é outra voz (vozes.LIMIAR): não conta como "ele animado"

    def tom(a: float, b: float):
        pesos, vals = [], []
        for x, y, hz in tons:
            sob = min(b, y) - max(a, x)
            if sob > 0.2 and hz <= limite:
                pesos.append(sob)
                vals.append(12 * np.log2(hz / base))
        return float(np.average(vals, weights=pesos)) if vals else None
    return tom


def _energias(v: dict, fs: list, db, nivel: float, ritmo_base: float) -> None:
    """f["energia"]: quanto a frase está acima do jeito normal de falar do PRÓPRIO arquivo (volume, tom, ritmo).
    ~0 = normal; 1 = bem animado; negativo = mais baixo/lento que o normal."""
    tomf = v.get("tom_fn")
    for f in fs:
        z = []
        if db is not None and len(db):
            tre = db[int(f["ini"] / pausas.PASSO): int(f["fim"] / pausas.PASSO) + 1]
            if len(tre):
                z.append((float(np.percentile(tre, 90)) - nivel) / 4.0)
        if tomf:
            t = tomf(f["ini"], f["fim"])
            if t is not None:
                z.append(t / 2.5)
                f["tom"] = round(t, 2)
        dur = max(f["fim"] - f["ini"], 0.5)
        if f["n"] >= 3:
            z.append((f["n"] / dur - ritmo_base) / 1.2)
        f["energia"] = float(np.clip(np.mean(z), -2, 3)) if z else 0.0


def _evento(v: dict, a: float, b: float, grupo: str) -> float:
    """Maior score do grupo (risada/grito) entre a e b+2 s. 0 sem dado."""
    ev = v.get("eventos_som") or {}
    t, s = ev.get("t"), ev.get(grupo)
    if not t or not s:
        return 0.0
    t, s = np.asarray(t), np.asarray(s)
    m = (t >= a) & (t <= b + 2)
    return float(s[m].max()) if m.any() else 0.0


def _rosto_em(v: dict, t: float):
    pres = v.get("rostos") or []
    perto = [(abs(x - t), n) for x, n in pres if abs(x - t) <= 1.0]
    return min(perto)[1] if perto else None


# ---------------------------------------------------------------- gancho dos 3 primeiros segundos
def gancho_3s(v: dict, fs: list, a: float | None = None) -> tuple:
    """(pontos, motivos) do começo do corte: pergunta, exclamação, número/R$, reação de surpresa ("você é louco"),
    2ª pessoa ("rapaziada", "olha", "você"), fala começando em até 0,3 s, rosto no 1º quadro; perde ponto se começa
    com conectivo, cumprimento, frase de contexto ("deixa eu te contar") ou lixo."""
    uteis = [f for f in fs if not _fora(f)] or fs
    a = uteis[0]["ini"] if a is None else a
    prim = [f for f in uteis if f["ini"] < a + 3.0] or uteis[:1]
    txt = " ".join(f["texto"] for f in prim)
    t0 = uteis[0]["texto"]
    pulado = ABERTURA.match(t0)
    if pulado and len(t0[pulado.end():].split()) >= 3:      # o corte vai pular o cumprimento: avalia o que vem depois
        t0 = t0[pulado.end():]
        txt = t0 + " " + " ".join(f["texto"] for f in prim[1:] if f["ini"] < a + 4.5)
    pts, mot = 0.0, []
    if "?" in txt:
        pts += 2.0
        mot.append("pergunta")
    if "!" in txt:
        pts += 1.5
        mot.append("exclamação")
    if re.search(r"\d|r\$|\breais\b|\bmil\b", txt, re.I):
        pts += 1.5
        mot.append("número")
    if G_SURPRESA.search(txt):
        pts += 3.0
        mot.append("reação")
    elif G_EMOCAO.search(txt):
        pts += 2.5
        mot.append("desabafo forte")
    if VIRADA.search(txt):
        pts += 2.0
        mot.append("virada")
    if G_SEGUNDA_PESSOA.search(txt):
        pts += 1.5
        mot.append("fala com quem assiste")
    if prim[0]["ini"] - a <= 0.3:
        pts += 0.5
    r = _rosto_em(v, a + 0.2)
    if r is not None:
        pts += 1.0 if r else -1.0
        if r:
            mot.append("rosto no 1º quadro")
    pts += 1.0 * float(np.clip(prim[0].get("energia", 0), 0, 2))
    if CONECTIVO_INICIO.match(t0):
        pts -= 2.5
    if G_CUMPRIMENTO.match(t0):
        pts -= 2.0
    if G_CONTEXTO.search(t0):
        pts -= 2.5
    if uteis[0]["ruim"].get("cortesia") or uteis[0]["ruim"].get("abertura_encerramento"):
        pts -= 3.0
    return pts, mot


def _eh_gancho(v: dict, f: dict) -> bool:
    """A frase sozinha é uma frase-gancho forte (pode puxar o início do corte para ela)?"""
    if _fora(f) or G_CONTEXTO.search(f["texto"]) or CONECTIVO_INICIO.match(f["texto"]):
        return False
    t = f["texto"]
    return bool(G_SURPRESA.search(t)) or ("?" in t and G_SEGUNDA_PESSOA.search(t) is not None) or \
        (("!" in t or "?" in t) and f.get("energia", 0) >= 0.8)


# ---------------------------------------------------------------- avaliação de uma janela
def _avaliar(v: dict, fs: list, db, nivel: float, ritmo_base: float, tab: dict | None = None) -> dict:
    tab = tab or LEX
    uteis = [f for f in fs if not _fora(f)]
    a, b = uteis[0]["ini"], uteis[-1]["fim"]
    dur = max(b - a, 1.0)
    texto = " ".join(f["texto"] for f in uteis)
    lex = _lex(texto, tab)
    ruim = _lex(texto, RUIM)
    teto = max(4, int(dur / 12))                      # o teto por categoria cresce com a duração (longo não é punido 2x)
    pos = _pontos_lex(lex, tab, teto)
    neg = _pontos_lex(ruim, RUIM, teto)
    n_pal = sum(f["n"] for f in uteis)
    fala = sum(f["fim"] - f["ini"] for f in uteis)
    ritmo = n_pal / max(fala, 1)                           # palavras por segundo falado
    cobertura = sum(1 for f in uteis if f["pos"] >= 1.5) / len(uteis)   # quantas frases "seguram" o interesse

    # gancho: o dos 3 primeiros segundos + o léxico dos ~6 primeiros; desfecho: as frases dos ~6 últimos
    ini2 = [f for f in uteis if f["ini"] < a + 6] or uteis[:1]
    g3, motivos_gancho = gancho_3s(v, uteis, a)
    g = 0.5 * min(sum(f["pos"] - f["neg"] for f in ini2), 6) + g3
    fim2 = [f for f in uteis if f["fim"] > b - 6] or uteis[-1:]
    d = sum(f["lex"].get("resultado", 0) * 1.5 + f["lex"].get("surpresa", 0) + f["lex"].get("dinheiro", 0) * 0.8
            + f["lex"].get("humor", 0) * 2 + f["lex"].get("desabafo", 0) * 0.8 for f in fim2)
    ult = uteis[-1]["texto"]
    d += 1.0 if fim_de_frase(ult.split()[-1] if ult.split() else "") else 0
    if FINAL_FRACO.search(ult.rstrip(".…")) or ult.rstrip().endswith(("...", "…")):
        d -= 2.0                                     # termina pendurado ("...cento e...")
    # arco: tem gancho E desfecho E algo no meio (setup -> payoff)
    meio = [f for f in uteis if f not in ini2 and f not in fim2]
    arco = min(g, 6) * 0.5 + min(d, 6) * 0.5 + (2.0 if meio and sum(f["pos"] for f in meio) >= 3 else 0)

    enfase = 0.0
    if db is not None and len(db):
        trecho = db[int(a / pausas.PASSO): int(b / pausas.PASSO) + 1]
        if len(trecho):
            enfase = float(np.percentile(trecho, 95)) - nivel
    risada = _evento(v, a, b, "risada")
    grito = _evento(v, a, b, "grito")
    energia = sorted((f.get("energia", 0.0) for f in uteis), reverse=True)
    energia_topo = float(np.mean(energia[:3])) if energia else 0.0
    tons = [f["tom"] for f in uteis if f.get("tom") is not None]
    tom = float(np.percentile(tons, 75)) / 2.5 if tons else 0.0
    reac = [(x, y) for x, y in v.get("reacoes") or [] if a <= x <= b + 1.5]
    if any(b - 0.3 <= x <= b + 1.5 for x, _ in reac):
        d += 1.5                                     # termina e vem a reação (risada, grito): desfecho forte

    # fronteiras naturais: começa depois de silêncio/começo do arquivo e termina antes de silêncio/fim do arquivo
    todas = v.get("_fs", [])
    k0 = todas.index(fs[0]) if fs[0] in todas else 0
    k1 = todas.index(fs[-1]) if fs[-1] in todas else len(todas) - 1
    antes = fs[0]["ini"] - todas[k0 - 1]["fim"] if k0 > 0 else 99
    depois = todas[k1 + 1]["ini"] - fs[-1]["fim"] if k1 + 1 < len(todas) else 99
    fronteira = (2.0 if antes >= 2.0 or k0 == 0 else 0) + (1.5 if depois >= 2.0 or k1 == len(todas) - 1 else 0)
    # começa/termina no meio da frase (o Whisper quebrou "403 | quilômetros, quanto será...")
    if k0 > 0 and antes < 1.0 and not fim_de_frase(todas[k0 - 1]["texto"]) and not _fora(todas[k0 - 1]):
        g -= 2.5
    if k1 + 1 < len(todas) and depois < 1.0 and not fim_de_frase(fs[-1]["texto"]) \
            and todas[k1 + 1]["texto"][:1].islower():
        d -= 2.0
    elif k1 + 1 < len(todas) and depois < 0.3 and not fim_de_frase(fs[-1]["texto"]):
        d -= 2.5                       # a fala segue colada (muitas vezes por baixo da voz do GPS): ideia sem fim
    ult_util = uteis[-1]
    if any(_fora(f) and f.get("gps") and f["ini"] - ult_util["fim"] < 0.3 and f["ini"] > ult_util["ini"]
           for f in todas[k1 + 1:k1 + 3] + [x for x in fs if x["ini"] > ult_util["ini"]]):
        d -= 2.0                       # termina encostado no GPS: o fim da frase fica por baixo da voz do app
    if dur >= 60:
        fronteira *= 2            # corte longo precisa se sustentar sozinho: começo e fim de assunto pesam mais
    # linguiça: longo que só chega a 1 min com fala de logística (sem sinal e sem energia) perde ponto
    fraca = sum(f["fim"] - f["ini"] for f in uteis if f["pos"] < 1.0 and f.get("energia", 0.0) < 0.3) / max(fala, 1)
    intensidade = pos / max(dur, 10) ** 0.5               # sinais por raiz da duração: corte longo não ganha só por ser longo
    pontos = (2.2 * min(g, 9) + 1.6 * min(max(d, -3), 6) + 1.2 * arco + 6.0 * intensidade + 5.0 * cobertura
              - 0.9 * neg + 0.2 * max(min(enfase, 15), 0) + 1.5 * max(min(tom, 2), 0) + 2.5 * max(min(energia_topo, 2), 0)
              + 1.5 * fronteira + 6 * risada + 4 * grito + 2.5 * min(len(reac), 2)
              + 1.5 * max(min(ritmo - ritmo_base, 1.0), -1.0))
    if dur >= 60:
        pontos -= 25.0 * max(0.0, fraca - 0.35)
    if PERGUNTA_RESULTADO.search(texto):
        pontos += 6.0                      # regra 0: a pergunta do resultado antes da revelação prende quem assiste
    from . import marcas                   # H4 (1.4.1): HiLight da GoPro / "marca essa" falado = bônus pequeno
    bonus_marca, rotulo_marca = marcas.bonus(v, a, b)
    pontos += bonus_marca
    frac = None
    if v.get("rostos"):
        from . import rostos
        frac = rostos.fracao_com_rosto(v["rostos"], a, b)
    if frac is not None:
        pontos *= 0.8 + 0.2 * frac     # câmera no painel/estrada: o desabafo vale mesmo sem rosto
    conf = float(np.mean([f["conf"] for f in uteis]))
    if conf < 0.7:                                     # conversa longe do microfone: gancho e legenda saem errados
        pontos *= 0.5
    etiquetas = [rotulo_marca] if rotulo_marca else []
    if risada >= 0.4:
        etiquetas.append("Risadas · pico de áudio")
    elif reac:
        etiquetas.append("Reação · som alto")
    for k, nome in (("dinheiro", "Dinheiro · valores"), ("surpresa", "Reação de surpresa"), ("desabafo", "Desabafo"),
                    ("publico", "Pergunta ao público"), ("resultado", "Desfecho com resultado"), ("historia", "História"),
                    ("corrida", "História de corrida"), ("financas", "Finanças · investimento"),
                    ("estagio", "Estágio")):
        if lex.get(k, 0) >= (2 if k in ("dinheiro", "resultado") else 1):
            etiquetas.append(nome)
    if frac is not None and frac < 0.3:
        etiquetas.append("Pouco rosto na câmera")
    if conf < 0.7:
        etiquetas.append("Áudio difícil")
    notas = (int(np.clip(40 + 7 * g3, 0, 100)), int(np.clip(40 + 7 * arco, 0, 100)),
             int(np.clip(35 + 5 * pos / max(dur / 30, 1) + 30 * risada + 8 * max(energia_topo, 0) + 2 * max(enfase, 0),
                         0, 100)),
             int(np.clip(55 + 8 * d - 10 * (CONECTIVO_INICIO.match(uteis[0]["texto"]) is not None), 0, 100)))
    ev = v.get("eventos_som") or {}
    risadas_t = [(t, sc) for t, sc in zip(ev.get("t", []), ev.get("risada", [])) if a + 1 <= t <= b and sc >= 0.4]
    return {"a": a, "b": b, "pontos": pontos, "risadas_t": risadas_t, "texto": texto, "frases": fs, "lex": lex,
            "etiquetas": etiquetas[:3] or ["Conversa"], "notas": notas, "conf": conf, "risada": risada, "frac": frac,
            "gancho_motivos": motivos_gancho, "g3": g3, "g": g, "fraca": round(fraca, 2)}


def _colada(fs: list, k: int) -> bool:
    """A frase k continua a anterior (o Whisper quebrou no meio: "...estamos fazendo | que está subindo")?"""
    if k <= 0 or _fora(fs[k - 1]):
        return False
    return fs[k]["ini"] - fs[k - 1]["fim"] < 3.0 and not fim_de_frase(fs[k - 1]["texto"]) \
        and fs[k]["texto"][:1].islower()


def _janelas(fs: list, dmin: float, dmax: float, gap_max: float = 8.0) -> list:
    """(i, j) de frases consecutivas, começando e terminando em frase que entra no corte, sem buraco > gap_max,
    sem começar nem terminar no meio de uma frase."""
    out = []
    for i in range(len(fs)):
        if _fora(fs[i]) or _colada(fs, i):
            continue
        for j in range(i, len(fs)):
            if j > i and fs[j]["ini"] - fs[j - 1]["fim"] > gap_max:
                break
            d = fs[j]["fim"] - fs[i]["ini"]
            if d > dmax:
                break
            if d >= dmin and not _fora(fs[j]) and not (j + 1 < len(fs) and _colada(fs, j + 1)):
                out.append((i, j))
    return out


def _trechos(v: dict, fs: list, a: float, b: float) -> list:
    """Intervalos do corte pulando GPS/app, oração e cortesia isolada (o resto das pausas o pausas.intervalos tira).
    Se uma reação (risada, grito) vem colada no fim da fala, o fim estica até ela acabar (no máximo 3 s)."""
    video = v["id"]
    for x, y in v.get("reacoes") or []:
        if b - 0.3 <= x <= b + 1.0:
            b = min(y + 0.2, b + 3.0)
    fora = [(f["ini"] - 0.15, f["fim"] + 0.2) for f in fs if _fora(f) and a < f["ini"] < b]
    out, ini = [], a
    for x, y in fora:
        if x - ini > 0.5:
            out.append({"video": video, "inicio": round(max(ini, 0), 2), "fim": round(x, 2)})
        ini = max(ini, y)
    if b - ini > 0.5:
        out.append({"video": video, "inicio": round(max(ini, 0), 2), "fim": round(b, 2)})
    return out


def _liquida(v: dict, trechos: list, pmax: float) -> float:
    palavras = v["transcricao"]["palavras"]
    return sum(y - x for t in trechos if t["video"] == v["id"]
               for x, y in pausas.intervalos(t["inicio"], t["fim"], palavras, v.get("_db"), pmax, vad=v.get("_vad")))


# ---------------------------------------------------------------- horário de gravação (arco do dia, selos)
_HORA_UNID = {"uma": 1, "um": 1, "duas": 2, "dois": 2, "tres": 3, "três": 3, "quatro": 4, "cinco": 5, "seis": 6,
              "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "meio-dia": 12, "meio dia": 12,
              "meia-noite": 0}
_HORA_FALADA = re.compile(
    r"\b(?:agora (?:são|é|e)|agora|são|é|e)\s+(?:umas?\s+|tipo\s+)?"
    r"(?P<h>\d{1,2}|uma|duas|tr[êe]s|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|meio-dia|meio dia|meia-noite)"
    r"(?:\s*h\s*(?P<m1>\d{2})|\s+e\s+(?P<m2>\d{1,2}|meia|quinze|vinte|trinta|quarenta)|\s+horas?)?"
    r"(?:\s+(?:da|de)\s+(?P<p>manh[ãa]|tarde|noite))?", re.I)
_MIN = {"meia": 30, "quinze": 15, "vinte": 20, "trinta": 30, "quarenta": 40}


# hora dita x preço/duração: "a corrida é 12 e 40", "rodei 8h30", "fiquei 10h20 online" não são a hora do relógio
_NAO_HORA = re.compile(r"\bpor corrida\b|r\$|\breais\b|\bconto\b|\bkm\b|quil[ôo]metr|\brodei\b|\brodamos\b|\bfiquei\b|\btrabalhei\b|"
                       r"\bonline\b|\bde app\b|\bdurou\b|\bdura\b|\bpor hora\b|\bem \d+ ?h", re.I)
_DINHEIRO_PERTO = re.compile(r"r\$|\breais\b|\bconto\b|\bpre[çc]o\b|\bcust|\bcobr|\bpag|\bvalor\b|\btarifa\b|"
                             r"\bcorrida\b|\bviagem\b|\bkm\b|\bganhei\b|\bfatur", re.I)


def _horas_faladas(tr: dict) -> list:
    """[(t_no_video, minutos_do_dia, periodo, id_segmento)] das horas ditas no presente ("agora são 8h44", "4h57",
    "são seis e 17 da manhã"). Ignora passado ("eu saí 6h47"), preço ("a corrida é 12 e 40") e duração ("rodei
    8h30", "fiquei 10h20 online"). Cada hora conta uma vez por segmento (as duas formas de achar não duplicam)."""
    out = []
    for n_seg, s in enumerate(tr.get("segmentos", [])):
        txt = s["texto"]
        achados, usados = [], []

        def livre(a, b):
            return all(b <= x or a >= y for x, y in usados)

        for m in _HORA_FALADA.finditer(txt):
            if not (m.group("m1") or m.group("m2") or m.group("p") or re.search(r"hora", m.group(0), re.I)):
                continue
            if not re.search(r"agora|são|é", txt[max(0, m.start() - 12): m.start() + 12], re.I):
                continue
            h = m.group("h").lower()
            h = int(h) if h.isdigit() else _HORA_UNID.get(h)
            mm = m.group("m1") or m.group("m2") or "0"
            mm = int(mm) if mm.isdigit() else _MIN.get(mm.lower(), 0)
            sem_horas = bool(m.group("m2")) and not re.search(r"hora|h\b", m.group(0), re.I) and not m.group("p")
            achados.append((m.start(), m.end(), h, mm, (m.group("p") or "").lower(), sem_horas))
        for m in re.finditer(r"\b(\d{1,2})h(\d{2})\b", txt):                     # "4h57" solto
            achados.append((m.start(), m.end(), int(m.group(1)), int(m.group(2)), "", False))
        for a, b, h, mm, per, sem_horas in sorted(achados, key=lambda x: (x[0], -x[1])):
            if not livre(a, b):
                continue                       # a mesma hora achada pelas duas formas: conta uma vez
            usados.append((a, b))
            antes = txt[max(0, a - 30): a].lower()
            perto = txt[max(0, a - 30): b + 25]
            if re.search(r"sa[íi]|cheguei|comecei|come[çc]ou|desde|at[ée]|\beram?\b|\bfoi\b|\btava\b|\bestava\b|"
                         r"\bdeu\b|\bvai ser\b|\bmarcad", antes):
                continue                        # passado/futuro ("eram 8h44", "foi às 9") não é a hora de agora
            com_agora = bool(re.search(r"\b(agora|são)\s+(?:umas?\s+|tipo\s+)?$", txt[max(0, a - 16):a], re.I)
                             or re.match(r"\s*(agora|são)\b", txt[a:b], re.I))
            perto_dep = txt[a:b + 25] if com_agora else perto      # "agora são 7 e 15, a corrida deu…": vale
            if _NAO_HORA.search(txt[a:b + 12] if com_agora else perto) or \
                    (sem_horas and not com_agora and _DINHEIRO_PERTO.search(perto_dep)):
                continue
            # "X e Y" sem "horas"/período só vale com "são"/"agora" logo antes ("a meta é 3 e 50", "o placar é 2 e 1")
            if sem_horas and not com_agora:
                continue
            if re.search(r"\b(meta|placar|pre[çc]o|litro|nota|gols?|valor)\b", txt[max(0, a - 25):a], re.I):
                continue
            if h is None or h > 23 or mm > 59:
                continue
            if per.startswith(("tarde", "noite")) and h < 12:
                h += 12
            out.append((s["ini"], h * 60 + mm, per or None, n_seg))
    return out


def _camera(nome: str) -> str:
    """Grupo de relógio: cada câmera tem o seu (GoPro × celular). GH/GX/GOPR = GoPro; o resto = outra câmera."""
    n = str(nome or "").upper()
    return "gopro" if re.match(r"^(G[HXOP]\d|GOPR)", n) else "outra"


AJUSTE_MAX_MIN = 180     # relógio da câmera mais de 3 h longe da fala: não corrige, desliga os selos e avisa


def horas_do_lote(videos: list) -> dict:
    """Confere a hora de cada câmera com as horas ditas na fala e preenche em cada vídeo "hora_ini" (datetime da 1ª
    imagem, corrigida quando dá) e "hora_confiavel". A GoPro grava a hora local como se fosse UTC e o relógio dela
    pode estar errado; cada câmera (GoPro × celular) tem o próprio ajuste.
    A hora só é confiável quando 2+ horas ditas em segmentos DIFERENTES batem entre si (±5 min). Ajuste acima de
    3 h (relógio errado, fuso, ±12 h ambíguo) deixa a hora como incerta: os selos ficam desligados e vai aviso."""
    difs: dict = {}
    for i, v in enumerate(videos):
        cam = v.get("gravado_em")
        if not cam:
            continue
        try:
            t0 = datetime.fromisoformat(str(cam)[:19])
        except ValueError:
            continue
        v["_t0"] = t0
        grupo = _camera(v.get("nome", ""))
        for t, minutos, per, n_seg in _horas_faladas(v.get("transcricao") or {}):
            momento = t0 + timedelta(seconds=float(t))
            cam_min = momento.hour * 60 + momento.minute + momento.second / 60
            opcoes = [minutos] if per or minutos >= 13 * 60 else [minutos, minutos + 720]
            ds = [((cam_min - x + 720) % 1440) - 720 for x in opcoes]
            d = min(ds, key=abs)
            ambigua = len(ds) == 2 and abs(abs(ds[0]) - abs(ds[1])) < 60      # 8h44 da manhã ou da noite? não dá
            difs.setdefault(grupo, []).append((d, (i, n_seg), ambigua))
    cameras, avisos = {}, []
    for grupo, lista in difs.items():
        r = {"confiavel": False, "ajuste_min": 0.0, "n_horas_faladas": len(lista)}
        segs = {chave for _, chave, _ in lista}
        if len(segs) >= 2:
            med = float(np.median([d for d, _, _ in lista]))
            perto = [(d, k) for d, k, amb in lista if abs(d - med) <= 5 and not amb]
            if len({k for _, k in perto}) >= 2 and len(perto) >= max(2, int(0.6 * len(lista) + 0.5)):
                ajuste = round(float(np.mean([d for d, _ in perto])), 1)
                if abs(ajuste) > AJUSTE_MAX_MIN:
                    avisos.append(f"O relógio da {'GoPro' if grupo == 'gopro' else 'câmera'} está várias horas "
                                  "longe das horas ditas na fala (relógio errado ou fuso): os selos de horário "
                                  "ficaram desligados. Acerte o relógio da câmera.")
                else:
                    r.update(confiavel=True, ajuste_min=ajuste)
        cameras[grupo] = r
    for v in videos:
        t0 = v.pop("_t0", None)
        r = cameras.get(_camera(v.get("nome", "")), {})
        v["hora_ini"] = (t0 - timedelta(minutes=r.get("ajuste_min", 0.0))) if t0 else None
        v["hora_confiavel"] = bool(t0 and r.get("confiavel"))
    principal = cameras.get("gopro") or cameras.get("outra") or {"confiavel": False, "ajuste_min": 0.0,
                                                                     "n_horas_faladas": 0}
    resumo = dict(principal, cameras=cameras)
    if avisos:
        resumo["aviso"] = " ".join(avisos)
    elif not any(r.get("confiavel") for r in cameras.values()):
        resumo["aviso"] = ("A hora da câmera não foi confirmada por 2 horas ditas na fala: os selos de horário "
                           "ficaram desligados.")
    return resumo


def _chave_gopro(nome: str):
    """GH010580 / GH020580: ordena pelo número do arquivo e depois pelo capítulo."""
    m = re.match(r"^G[HXOP]?(\d{2})(\d{4})", str(nome).upper())
    return (int(m.group(2)), int(m.group(1))) if m else None


def ordem_cronologica(videos: list) -> list:
    """Vídeos na ordem em que foram gravados: hora de gravação; sem ela, a numeração da GoPro (arquivo, capítulo);
    sem nenhum dos dois, a ordem do lote."""
    def chave(iv):
        i, v = iv
        h = v.get("hora_ini")
        g = _chave_gopro(v.get("nome", ""))
        return (0, h.timestamp(), i) if h else ((1, g[0], g[1]) if g else (2, i, 0))
    return [v for _, v in sorted(enumerate(videos), key=chave)]


# ---------------------------------------------------------------- arco do dia (vários vídeos)
def _peca(v: dict, fs: list, k: int, dmin: float = 6.0, dmax: float = 30.0) -> tuple | None:
    """Bloco de frases completas em volta da frase k (recua até o começo da frase, avança até fechar a ideia)."""
    if _fora(fs[k]):
        return None
    i = k
    for _ in range(2):                  # recua só se a frase continua a anterior (começou no meio)
        if not _colada(fs, i):
            break
        i -= 1
    j = k
    while j + 1 < len(fs) and not _fora(fs[j + 1]) and fs[j + 1]["ini"] - fs[j]["fim"] <= 2.5 \
            and fs[j + 1]["fim"] - fs[i]["ini"] <= dmax:
        if fs[j]["fim"] - fs[i]["ini"] >= dmin and fim_de_frase(fs[j]["texto"]):
            break
        j += 1
    while j > k and (FINAL_FRACO.search(fs[j]["texto"].rstrip(".…")) or fs[j]["texto"].rstrip().endswith(("...", "…"))):
        j -= 1
    if fs[j]["fim"] - fs[i]["ini"] < 3.0:
        return None
    return i, j


VIRADA = re.compile(r"dobr\w* (a |da )?meta|agora vai|vai ter jeito|vamos? pra cima|bater a meta|vou bater|"
                    r"virar o jogo|\brecuper|vai ficar bom|agora sim|vai melhorar|vai dar certo", re.I)
CANSACO = re.compile(r"\bquebrad|\bcansa[çc]o|\bcansad|n[ãa]o é f[áa]cil|coluna chora|\bexaust|\bacabado\b|"
                     r"\bpauleira\b|\bcorreria\b|\bno osso\b", re.I)
FECHO = re.compile(r"fica a reflex|\breflex[ãa]o\b|a mesma cena|sai de casa .{0,40}volta|mais um dia|"
                   r"gra[çc]as a deus conseguimos|at[ée] amanh[ãa]|miss[ãa]o cumprida|valeu a pena|terminamos|"
                   r"fim do dia|e é isso\b", re.I)


VIRADA_FORTE = re.compile(r"dobr\w* (a |da |o )?(meta|dobro)|dobro da meta|bater a meta|vou bater|agora vai", re.I)


def _rotulo_fala(texto: str, padrao) -> str:
    ms = list(padrao.finditer(texto))
    if not ms:
        return ""
    r = ms[-1].group(0).strip(" !?,.").upper()
    return r if 4 <= len(r) <= 16 else ""


def _rotulo_selo(texto: str, papel: str) -> str:
    """Rótulo curto do selo (≤ 16 caracteres), para entender a ordem do dia sem som: META, R$ 340, 391 KM..."""
    sl = textos.slots(texto)
    if papel == "setup":
        return "META" if re.search(r"\bmet", texto, re.I) else "PERGUNTA" if "?" in texto else "PLANO"
    if papel == "payoff":
        return "RESULTADO"                 # sem o valor: o selo aparece antes dele falar e entregaria a revelação
    if papel == "fecho":
        return ""                                   # o fecho mostra só a hora
    if papel == "virada":
        return _rotulo_fala(texto, VIRADA) or ("META" if re.search(r"\bmet", texto, re.I) else "")
    if sl["valores"]:
        return textos._brl(max(sl["valores"]))
    if sl["km"]:
        return f"{int(sl['km'])} KM"
    if papel == "cansaco":
        return _rotulo_fala(texto, CANSACO)
    if re.search(r"\bmet", texto, re.I):
        return "META"
    for chave in ("desabafo", "surpresa", "resultado"):          # palavra forte dita no trecho
        for m in LEX[chave][1].finditer(texto):
            r = m.group(0).strip(" !?,.").upper()
            if 4 <= len(r) <= 16 and not re.search(r"P\*?RRA|C\*?RALHO|PUTA", r):
                return r
    return ""                                                    # sem rótulo forte: o selo mostra só a hora


def _arcos(videos: list, cfg: dict, tab: dict, pmax: float) -> list:
    """Cortes longos que juntam setup (meta, plano, pergunta) e payoff (resultado) de vídeos diferentes DO MESMO DIA,
    em ordem cronológica, com selos de horário. Cada trecho é uma frase completa (sem linguiça)."""
    alvo_min = float(cfg.get("duracao_longa_min", 66))
    crono = [v for v in ordem_cronologica(videos) if v.get("_fs")]
    if len(crono) < 2:
        return []
    dias = {}
    for v in crono:
        dia = v["hora_ini"].date() if v.get("hora_ini") else "sem_data"
        dias.setdefault(dia, []).append(v)
    out = []
    for dia, vs in dias.items():
        if len(vs) < 2:
            continue
        setups, payoffs, meios = [], [], []
        ultimo = max(len(vs) - 1, 1)
        for ordem, v in enumerate(vs):
            fs = v["_fs"]
            for k, f in enumerate(fs):
                if _fora(f):
                    continue
                t = f["texto"]
                nums = f["lex"].get("numero", 0)
                if SETUP.search(t):
                    # o anúncio vale mais cedo no dia, com meta/pergunta
                    setups.append((ordem, v, k, f["pos"] + 2 * ("?" in t) + 3 * bool(re.search(r"\bmet", t, re.I))
                                   - 4 * ordem / ultimo))
                if PAYOFF.search(t) and (nums or f["lex"].get("dinheiro")) \
                        and not re.search(r"quanto (ser[áa]|voc[êe]s acham)|chut(a|e) a[íi]|qual (que )?é o chute", t, re.I):
                    payoffs.append((ordem, v, k, f["pos"] + 2 * f["lex"].get("dinheiro", 0) + 1.5 * min(nums, 3)
                                    + 3 * bool(re.search(r"chegamos|bat\w+ a meta|dobr|conseguimos|resultado|fatur",
                                                         t, re.I)) + 6 * ordem / ultimo
                                    + 4 * bool(textos.slots(t)["valores"] or [x for x in textos.numeros_falados(t)
                                                                               if x >= 100])))
                if SETUP.search(t) or re.search(r"\bmet|\bdobr|\bconsegu|\bresultado", t, re.I):
                    # recheio: só o que fala do mesmo assunto (a meta, o progresso, a expectativa do resultado)
                    meios.append((ordem, v, k, f["pos"] + 1.5 * max(f.get("energia", 0), 0)
                                  + 2 * bool(re.search(r"\bmet|quanto ser|chut", t, re.I))))
        if not setups or not payoffs:
            continue
        cedo = [x for x in setups if x[0] <= 0.5 * ultimo] or setups
        s_ord, s_v, s_k, s_p = max(cedo, key=lambda x: (x[3], -x[0]))
        # o anúncio começa na 1ª frase de setup logo antes (até 20 s): "Qual é a meta de hoje?" antes de "500 reais"
        for o, v2, k2, _ in sorted(setups, key=lambda x: x[2]):
            if v2 is s_v and k2 < s_k and 0 <= s_v["_fs"][s_k]["ini"] - s_v["_fs"][k2]["ini"] <= 20:
                s_k = k2
                break
        cand_pay = [p for p in payoffs if p[0] > s_ord]
        tarde = [p for p in cand_pay if p[0] >= 0.6 * ultimo]      # o resultado do dia vem no fim do dia
        cand_pay = tarde or cand_pay
        if not cand_pay:
            continue
        p_ord, p_v, p_k, p_p = max(cand_pay, key=lambda x: (x[3], x[0]))
        try:
            c = _arco_papeis(vs, s_ord, s_v, s_k, s_p, p_ord, p_v, p_k, p_p, tab, pmax, alvo_min)
        except Exception:  # noqa: BLE001
            c = None
        if c:
            out.append(c)
        for sem in [None] + sorted({m[1]["id"] for m in meios if s_ord < m[0] < p_ord})[:6]:
            c = _montar_arco(dia, s_ord, s_v, s_k, s_p, p_ord, p_v, p_k, p_p,
                             [m for m in meios if m[1]["id"] != sem], tab, pmax, alvo_min)
            if c and not any(x["trechos"] == c["trechos"] for x in out):
                out.append(c)
    return out


def _inicio_clausula(v: dict, f: dict, padrao) -> float | None:
    """Começo da oração da frase onde está o padrão ("aí o negócio vai ficar bom, aí a gente vai dobrar a meta" →
    "a gente vai dobrar a meta"): volta da palavra do padrão até depois da última vírgula. None = a frase toda."""
    P = v["transcricao"]["palavras"]
    txt, pos = "", []
    for k in range(f["w0"], f["w1"] + 1):
        pos.append((len(txt), k))
        txt += str(P[k][2]) + " "
    ms = list(padrao.finditer(txt))
    if not ms:
        return None
    m = ms[-1]
    k = max(kk for pp, kk in pos if pp <= m.start())
    while k > f["w0"] and not str(P[k - 1][2]).rstrip().endswith((",", ".", "!", "?")):
        k -= 1
    if k > f["w0"] and norm(P[k][2]) in ("e", "ai", "entao", "mas"):      # não começa em "aí…"
        k += 1
    return None if k == f["w0"] else P[k][0] - 0.12


def _fecha(fs: list, k: int, extra: int = 2) -> int:
    """Índice da frase onde a ideia que começa em k termina (frase completa, nunca pendurada em "…ou")."""
    j = k
    while extra > 0 and j + 1 < len(fs) and not _fora(fs[j + 1]) and fs[j + 1]["ini"] - fs[j]["fim"] < 1.0 and (
            not fim_de_frase(fs[j]["texto"]) and (_colada(fs, j + 1) or FINAL_FRACO.search(fs[j]["texto"].rstrip(".…")))):
        j += 1
        extra -= 1
    return j


def _arco_papeis(vs, s_ord, s_v, s_k, s_p, p_ord, p_v, p_k, p_p, tab, pmax, alvo_min):
    """Arco do dia em papéis, todos genéricos: META/PLANO (setup) → VIRADA ("vou dobrar a meta", "agora vai") →
    CANSAÇO/DIFICULDADE com número ("tô quebrado… 391 km em um dia") → [desabafo/expectativa, se faltar tempo] →
    REVELAÇÃO curta (só a frase do valor) → FECHO (reflexão/encerramento no fim do dia). Alvo 75 a 85 s."""
    ALVO_MIN, ALVO_MAX = max(alvo_min, 75.0), 85.0

    def liq(p):
        return _liquida(p["v"], _trechos_peca(p), pmax)

    pecas = []
    ij = _peca(s_v, s_v["_fs"], s_k, dmin=12, dmax=24)
    if not ij:
        return None
    pecas.append({"ordem": s_ord, "v": s_v, "i": ij[0], "j": _fecha(s_v["_fs"], ij[1]), "papel": "setup"})

    def melhor(papel, padrao, de, ate, extra=None, n_max=2, forte=None):
        cand = []
        for ordem, v in enumerate(vs):
            if not de < ordem < ate:
                continue
            tem_extra = extra is not None and any(not _fora(f) and extra(f) for f in v["_fs"])
            for k, f in enumerate(v["_fs"]):
                # um "beat" do arco é curto (≤ 9 s): frase longa de conta/logística não serve
                if not _fora(f) and padrao.search(f["texto"]) and f["fim"] - f["ini"] <= 9.0:
                    n_pad = len(padrao.findall(f["texto"]))
                    cand.append((2.0 * n_pad + 1.5 * max(f.get("energia", 0), 0) + 2 * ("!" in f["texto"])
                                 + 0.3 * f["pos"] + 4 * bool(forte and forte.search(f["texto"])) + 3 * tem_extra,
                                 ordem, v, k))
        if not cand:
            return []
        _, ordem, v, _ = max(cand, key=lambda x: x[0])
        escolha = sorted([c for c in cand if c[2] is v], key=lambda x: -x[0])[:1]
        if extra is not None:                    # 2ª frase do mesmo vídeo (ex.: o número do cansaço)
            outras = [(f["pos"], ordem, v, k) for k, f in enumerate(v["_fs"]) if not _fora(f) and extra(f)
                      and f["fim"] - f["ini"] <= 9.0
                      and all(abs(v["_fs"][k]["ini"] - v["_fs"][e[3]]["ini"]) > 4 for e in escolha)]
            escolha += sorted(outras, key=lambda x: -x[0])[:n_max - 1]
        else:
            escolha += [c for c in sorted([c for c in cand if c[2] is v], key=lambda x: -x[0])[1:n_max]
                        if abs(v["_fs"][c[3]]["ini"] - v["_fs"][escolha[0][3]]["ini"]) > 4]
        out = []
        for _, o, vv, k in sorted(escolha, key=lambda x: x[3]):
            if any(p["i"] <= k <= p["j"] for p in out):
                continue                         # já está dentro do pedaço anterior
            fs_v = vv["_fs"]
            i0 = k
            while i0 > 0 and not _fora(fs_v[i0 - 1]) and padrao.search(fs_v[i0 - 1]["texto"]) \
                    and fs_v[i0]["ini"] - fs_v[i0 - 1]["fim"] < 1.0 and fs_v[i0 - 1]["fim"] - fs_v[i0 - 1]["ini"] <= 9:
                i0 -= 1                          # frases vizinhas do mesmo assunto entram juntas
            j0 = _fecha(fs_v, k)
            while j0 + 1 < len(fs_v) and not _fora(fs_v[j0 + 1]) and fs_v[j0 + 1]["ini"] - fs_v[j0]["fim"] < 1.0 \
                    and (padrao.search(fs_v[j0 + 1]["texto"]) or (fs_v[j0 + 1]["fim"] - fs_v[j0 + 1]["ini"] <= 2.5
                                                                  and G_SURPRESA.search(fs_v[j0 + 1]["texto"]))):
                j0 += 1                          # e uma exclamação curta colada fecha o beat ("Você é louco")
            f = fs_v[i0]
            out.append({"ordem": o, "v": vv, "i": i0, "j": j0, "papel": papel,
                        "a_ini": _inicio_clausula(vv, f, forte if forte and forte.search(f["texto"]) else padrao)
                        if i0 == k else None})
        return out

    virada = melhor("virada", VIRADA, s_ord, p_ord, forte=re.compile(r"dobr\w* (a |da |o )?(meta|dobro)|dobro da meta|"
                                                                      r"bater a meta|vou bater", re.I))
    pecas += virada
    depois = max([p["ordem"] for p in virada] or [s_ord])
    numero = lambda f: f["lex"].get("numero", 0) and re.search(r"quil[ôo]metr|\bkm\b|horas|em um dia|rodamos|rodei",
                                                               f["texto"], re.I)
    cansaco = melhor("cansaco", CANSACO, depois - 1 if not virada else depois, p_ord, extra=numero,
                     forte=re.compile(r"\bquebrad|\bcansa[çc]o|\bcansad|\bexaust|\bacabado\b", re.I))
    pecas += cansaco
    # revelação: só a frase do valor (a conta fica de fora)
    f_pay = p_v["_fs"][p_k]
    a_pay = None
    P = p_v["transcricao"]["palavras"]
    if norm(P[f_pay["w0"]][2]) in ("e", "ai", "entao", "mas") and f_pay["w1"] > f_pay["w0"]:
        a_pay = P[f_pay["w0"] + 1][0] - 0.12
    pecas.append({"ordem": p_ord, "v": p_v, "i": p_k, "j": p_k, "papel": "payoff", "a_ini": a_pay})
    # fecho: reflexão/encerramento nos últimos vídeos do dia, depois do resultado
    fecho = []
    for ordem in range(len(vs) - 1, p_ord, -1):
        v = vs[ordem]
        ks = [k for k, f in enumerate(v["_fs"]) if not _fora(f) and FECHO.search(f["texto"])
              and not f["ruim"].get("abertura_encerramento")]
        if ks:
            ij = _peca(v, v["_fs"], ks[0], dmin=4, dmax=14)
            if ij:
                fecho = [{"ordem": ordem, "v": v, "i": ij[0], "j": ij[1], "papel": "fecho"}]
            break
        if len(vs) - ordem >= 3:
            break
    pecas += fecho
    total = sum(liq(p) for p in pecas)
    # faltou tempo: desabafo/expectativa antes da revelação (nunca depois), do mais forte ao mais fraco
    if total < ALVO_MIN:
        extras = []
        for ordem, v in enumerate(vs):
            if not depois <= ordem <= p_ord:
                continue
            for k, f in enumerate(v["_fs"]):
                if _fora(f) or any(p["v"] is v and p["i"] <= k <= p["j"] for p in pecas):
                    continue
                if v is p_v and k >= p_k:
                    continue
                if (f["lex"].get("desabafo", 0) and f["pos"] >= 2) or re.search(r"quanto ser|chut(a|e) a[íi]",
                                                                                   f["texto"], re.I):
                    # desabafo e expectativa valem mais que conta ("183 reais eu gastei...")
                    # o desabafo vem antes da revelação: vale mais que a expectativa ("quanto será que deu?")
                    extras.append((5.0 * bool(CANSACO.search(f["texto"])) + 2.0 * min(f["lex"].get("desabafo", 0), 3)
                                   + 1.5 * min(f["lex"].get("publico", 0), 2)
                                   + 1.5 * max(f.get("energia", 0), 0) - 1.5 * f["lex"].get("dinheiro", 0),
                                   ordem, v, k))
        for _, ordem, v, k in sorted(extras, key=lambda x: -x[0]):
            if total >= ALVO_MIN:
                break
            ij = _peca(v, v["_fs"], k, dmin=6, dmax=16)
            if not ij or any(p["v"] is v and not (ij[1] < p["i"] or ij[0] > p["j"]) for p in pecas):
                continue
            nova = {"ordem": ordem, "v": v, "i": ij[0], "j": ij[1], "papel": "meio"}
            d = liq(nova)
            if total + d > ALVO_MAX:
                continue
            pecas.append(nova)
            total += d
    # passou de 85 s: sai o recheio mais longo (nunca meta, revelação ou fecho)
    while total > ALVO_MAX:
        opcionais = [p for p in pecas if p["papel"] in ("meio", "virada", "cansaco")]
        if not opcionais:
            break

        def descartavel(p):            # sai antes: recheio sem desabafo, depois o mais longo
            txt = " ".join(f["texto"] for f in p["v"]["_fs"][p["i"]:p["j"] + 1])
            return (p["papel"] == "meio" and not CANSACO.search(txt), p["papel"] != "virada", liq(p))
        maior = max(opcionais, key=descartavel)
        if total - liq(maior) < alvo_min:
            break
        pecas.remove(maior)
        total -= liq(maior)
    if not (alvo_min <= total <= 100) or len({p["papel"] for p in pecas}) < 3:
        return None
    papeis = {p["papel"] for p in pecas}
    bonus = 3.0 * len(papeis & {"virada", "cansaco", "fecho"}) + 2.0      # história completa do dia
    c = _finalizar_arco(pecas, s_p, p_p, tab, pmax, total, bonus)
    c["arco_papeis"] = True
    return c


def _montar_arco(dia, s_ord, s_v, s_k, s_p, p_ord, p_v, p_k, p_p, meios, tab, pmax, alvo_min):
    if True:
        pecas = []
        for ordem, v, k, papel in ((s_ord, s_v, s_k, "setup"), (p_ord, p_v, p_k, "payoff")):
            ij = _peca(v, v["_fs"], k, dmin=12 if papel == "setup" else 14, dmax=30 if papel == "setup" else 34)
            if ij:
                pecas.append({"ordem": ordem, "v": v, "i": ij[0], "j": ij[1], "papel": papel})
        if len(pecas) < 2:
            return None

        def total():
            return sum(_liquida(p["v"], _trechos(p["v"], p["v"]["_fs"][p["i"]:p["j"] + 1], p["v"]["_fs"][p["i"]]["ini"],
                                                 p["v"]["_fs"][p["j"]]["fim"]), pmax) for p in pecas)
        # recheio: momentos fortes ENTRE o setup e o payoff (outros vídeos), até chegar a ~65-90 s
        usados = {(p["v"]["id"], p["i"]) for p in pecas}
        for ordem, v, k, _ in sorted([m for m in meios if s_ord < m[0] < p_ord], key=lambda m: -m[3]):
            if total() >= alvo_min + 4 or sum(p["papel"] == "meio" for p in pecas) >= 3:
                break
            if any(p["v"] is v for p in pecas):
                continue
            ij = _peca(v, v["_fs"], k, dmin=6, dmax=18)
            if not ij or (v["id"], ij[0]) in usados:
                continue
            pecas.append({"ordem": ordem, "v": v, "i": ij[0], "j": ij[1], "papel": "meio"})
            usados.add((v["id"], ij[0]))
            if total() > 90:
                pecas.pop()
        liq = total()
        if liq < alvo_min or liq > 100:
            return None
        c = _finalizar_arco(pecas, s_p, p_p, tab, pmax, liq)
        if c:
            c["pontos"] -= 4.0               # montagem antiga: termina na conta, sem virada/cansaço/fecho
        return c


def _trechos_peca(p: dict) -> list:
    """Trechos de um pedaço do arco JÁ com o ajuste fino às palavras (o mesmo que o corte final recebe): assim a
    duração medida aqui é a que o corte vai ter."""
    if "_ts" in p:
        return p["_ts"]
    v, fs = p["v"], p["v"]["_fs"]
    parte = fs[p["i"]:p["j"] + 1]
    a = p.get("a_ini") if p.get("a_ini") is not None else parte[0]["ini"]
    ts = _trechos(v, parte, a, parte[-1]["fim"])
    try:
        from .selecionar import ajustar_as_palavras
        ts = ajustar_as_palavras(ts, [v]) or ts
    except Exception:  # noqa: BLE001
        pass
    p["_ts"] = ts
    return ts


def _finalizar_arco(pecas: list, s_p: float, p_p: float, tab: dict, pmax: float, liq: float,
                    bonus: float = 0.0) -> dict:
    if True:
        pecas.sort(key=lambda p: (p["ordem"], p["i"]))
        trechos, selos, avs, t_acc = [], [], [], 0.0
        confiavel = all(p["v"].get("hora_confiavel") for p in pecas)
        for p in pecas:
            v, fs = p["v"], p["v"]["_fs"]
            parte = fs[p["i"]:p["j"] + 1]
            ts = _trechos_peca(p)
            if not ts:
                continue
            av = _avaliar(v, parte, v.get("_db"), v["_nivel"], v["_ritmo"], tab)
            avs.append(av)
            texto = " ".join(f["texto"] for f in parte)
            rot = _rotulo_selo(texto, p["papel"])
            hora = (v["hora_ini"] + timedelta(seconds=ts[0]["inicio"])) if v.get("hora_ini") else None
            if selos and selos[-1]["video"] == v["id"]:
                trechos += ts
                t_acc += sum(t["fim"] - t["inicio"] for t in ts)
                continue
            selos.append({"t": round(t_acc, 2), "trecho": len(trechos), "video": v["id"], "inicio": ts[0]["inicio"],
                          "tempo": ts[0]["inicio"],
                          "texto": (f"{hora:%H:%M} · {rot}" if rot else f"{hora:%H:%M}") if hora else rot,
                          "papel": p["papel"]})
            trechos += ts
            t_acc += sum(t["fim"] - t["inicio"] for t in ts)
        g = avs[0]
        # o arco tem setup e payoff conferidos (a estrutura mais forte que existe): vale o melhor pedaço + o elo
        # (os pedaços depois do 1º não precisam ser gancho: não perdem ponto por começar com "e…")
        pts = [avs[0]["pontos"]] + [x["pontos"] + 2.2 * max(0.0, 4.0 - x["g"]) for x in avs[1:]]
        pontos = 0.45 * max(pts) + 0.3 * pts[-1] + 0.25 * float(np.mean(pts)) + 8.0 + bonus \
            + 1.0 * min(s_p, 4) + 1.0 * min(p_p, 4)
        texto = " ".join(x["texto"] for x in avs)
        meta = textos.slots(" ".join(f["texto"] for f in pecas[0]["v"]["_fs"][pecas[0]["i"]:pecas[0]["j"] + 1]))
        pay = [p for p in pecas if p["papel"] == "payoff"]
        res = textos.slots(" ".join(f["texto"] for f in pay[0]["v"]["_fs"][pay[0]["i"]:pay[0]["j"] + 1]))["valores"] \
            if pay else []
        c = dict(avs[0], pontos=pontos, texto=texto, meta_valor=max(meta["valores"]) if meta["valores"] else None,
                 resultado_valor=max(res) if res else None, papeis=[p["papel"] for p in pecas], frases=[f for x in avs for f in x["frases"]], longo=True,
                 video=pecas[0]["v"]["id"], liquida=round(liq, 1), trechos=trechos, dur_video=999, arco=True,
                 a=avs[0]["a"], b=avs[0]["b"], selos=selos, selos_ligado=confiavel,
                 lex={k: sum(x["lex"].get(k, 0) for x in avs) for k in tab},
                 etiquetas=["Arco do dia · meta → resultado"] + [e for e in avs[-1]["etiquetas"] if e != "Conversa"][:2],
                 notas=(avs[0]["notas"][0], min(100, avs[-1]["notas"][1] + 10), max(x["notas"][2] for x in avs),
                        avs[-1]["notas"][3]))
        if not confiavel:
            c["aviso_selos"] = (videos_resumo.get("aviso") if (videos_resumo := pecas[0]["v"].get("_horas_resumo"))
                                else None) or ("Hora da câmera não confirmada pela fala: os selos de horário ficaram "
                                               "desligados. Confira antes de ligar.")
        return c


# ---------------------------------------------------------------- história em 2 partes (vídeos seguidos)
CHEGADA = re.compile(r"\bchegamos\b|\bcheguei\b|olha onde|vim parar|\bchegando\b|\bestamos aqui\b|\bt[ôo] aqui\b", re.I)
PROMESSA = re.compile(r"chegando l[áa]|vou (te |vos )?mostrar|eu mostro|depois eu (conto|mostro|falo)|vou contar|"
                      r"(?i:bora|vamos|t[ôo] indo|indo) (?i:pra|pro|para) [A-ZÁ-Ú][\wÀ-ú]+|vou trazer o resultado")
PREVISAO = re.compile(r"vai melhorar|vai subir|vai dar certo|vai ficar bom|vai virar|voc[êe]s? v[ãa]o ver|"
                      r"daqui a pouco (melhora|sobe|toca)", re.I)
CALLBACK = re.compile(r"olha o que eu falei|eu n[ãa]o falei|falei que ia|como eu disse|n[ãa]o disse", re.I)
_NAO_ASSUNTO = set(norm("Olha Bora Vamos Mano Rapaziada Galera Então Agora Hoje Aqui Isso Você Vocês Caraca Opa "
                        "Chama Cara Moleque Tipo Porque Mas Aí Gente Pessoal Bom Tá Né Eu Ele Ela Ah").split())


def _assunto_comum(t1: str, t2: str) -> set:
    """Assunto em comum de verdade entre dois textos: nome próprio/lugar dito nos dois (com maiúscula) ou o mesmo
    número/valor. Duas palavras comuns iguais não bastam."""
    def proprios(t):
        return {norm(m) for m in re.findall(r"\b[A-ZÁ-Ú][a-zà-ú]{3,}", t) if norm(m) not in _NAO_ASSUNTO
                and norm(m) not in PALAVRAS_VAZIAS} | {norm(l) for l in textos.LUGARES if re.search(rf"\b{l}\b", t, re.I)}

    def nums(t):
        return {int(x) for x in re.findall(r"\b(\d{2,})\b", t)} | {int(v) for v in textos.slots(t)["valores"]}
    return (proprios(t1) & proprios(t2)) | {str(n) for n in nums(t1) & nums(t2)}


def _historias_2_partes(videos: list, cfg: dict, tab: dict, pmax: float) -> list:
    """Longo com uma história contada em 2 vídeos seguidos do mesmo dia: a parte 1 promete/começa ("veio uma viagem
    de R$ 340… chegando lá eu mostro", "bora pra praia") e a parte 2, logo no começo do vídeo seguinte, chega/
    revela ("chegamos… olha onde eu vim parar"), com um assunto em comum (lugar, valor). Cada parte é frase completa."""
    minimo = float(cfg.get("duracao_longa_min", 66))
    crono = [v for v in ordem_cronologica(videos) if v.get("_fs")]
    out = []
    for n, va in enumerate(crono):
        for vb in crono[n + 1:n + 3]:                      # o seguinte (ou com 1 vídeo no meio)
            ha, hb = va.get("hora_ini"), vb.get("hora_ini")
            if ha and hb and (ha.date() != hb.date() or (hb - ha).total_seconds() > 4 * 3600):
                continue
            fa = [f for f in va["_fs"] if not _fora(f)]
            fb = [f for f in vb["_fs"] if not _fora(f) and f["ini"] < 30]
            if len(fa) < 2 or not fb or not any(CHEGADA.search(f["texto"]) for f in fb[:4]):
                continue
            ta = " ".join(f["texto"] for f in fa)
            tb = " ".join(f["texto"] for f in fb)
            if not _assunto_comum(ta, tb) or not PROMESSA.search(ta):
                continue
            # parte 1: do gancho até ~60 s; parte 2: do começo até ~20-30 s
            i0 = next((k for k, f in enumerate(va["_fs"]) if not _fora(f) and f["ini"] < 12 and _eh_gancho(va, f)), None)
            if i0 is None:
                i0 = next(k for k, f in enumerate(va["_fs"]) if not _fora(f))
            ate = [k for k, f in enumerate(va["_fs"]) if k >= i0 and not _fora(f) and f["fim"] - va["_fs"][i0]["ini"] <= 62]
            fortes = [k for k in ate if (fim_de_frase(va["_fs"][k]["texto"]) or "!" in va["_fs"][k]["texto"]
                                         or G_SURPRESA.search(va["_fs"][k]["texto"]))
                      and va["_fs"][k]["fim"] - va["_fs"][i0]["ini"] >= 30]
            j0 = max(fortes) if fortes else (max(ate) if ate else i0)      # fecha na última frase forte
            k0 = next(k for k, f in enumerate(vb["_fs"]) if not _fora(f))
            k1 = k0
            while k1 + 1 < len(vb["_fs"]) and not _fora(vb["_fs"][k1 + 1]) and \
                    vb["_fs"][k1 + 1]["fim"] - vb["_fs"][k0]["ini"] <= 32:
                k1 += 1
            pecas = [{"ordem": 0, "v": va, "i": i0, "j": j0, "papel": "parte1"},
                     {"ordem": 1, "v": vb, "i": k0, "j": k1, "papel": "parte2"}]
            liq = sum(_liquida(p["v"], _trechos_peca(p), pmax) for p in pecas)
            if not (minimo + 1 <= liq <= 92):
                continue
            avs = [_avaliar(p["v"], p["v"]["_fs"][p["i"]:p["j"] + 1], p["v"].get("_db"), p["v"]["_nivel"],
                            p["v"]["_ritmo"], tab) for p in pecas]
            trechos = [t for p in pecas for t in _trechos_peca(p)]
            pontos = 0.6 * avs[0]["pontos"] + 0.4 * (avs[1]["pontos"] + 2.2 * max(0.0, 4.0 - avs[1]["g"])) + 6.0
            out.append(dict(avs[0], pontos=pontos, texto=" ".join(x["texto"] for x in avs), texto_titulo=avs[0]["texto"],
                            frases=[f for x in avs for f in x["frases"]], longo=True, video=va["id"],
                            liquida=round(liq, 1), trechos=trechos, historia_2_partes=True,
                            lex={k: sum(x["lex"].get(k, 0) for x in avs) for k in tab},
                            etiquetas=[e for e in avs[0]["etiquetas"] if e != "Conversa"][:2] or ["História"]))
    return out


# ---------------------------------------------------------------- diversidade
def _tokens(texto: str) -> set:
    return {t for t in norm(texto).split() if (len(t) >= 4 or t.isdigit()) and t not in PALAVRAS_VAZIAS}


# tipos de história que são o MESMO assunto para quem assiste (3 cortes de dinâmico num dia cansam)
GRUPO_ASSUNTO = {"dinamico_sobe": "dinamico", "dinamico_parado": "dinamico", "categoria": "dinamico",
                 "corrida_valor": "valor", "km_dia": "valor"}
# pergunta do resultado ANTES da revelação ("quanto será que eu faturei? chuta aí"): regra 0 do canal, não é fechamento
PERGUNTA_RESULTADO = re.compile(r"quanto (ser[áa] que )?(eu )?(fatur|ganh|fiz|deu)|chut(a|e) a[íi]|qual (que )?é o chute",
                                re.I)


_PARENTE = (r"amig[oa]s?|m[ãa]e|pai|irm[ãa]o?s?|filh[oa]s?|esposa|marido|mulher|namorad[oa]|noiv[oa]|ti[oa]s?|"
            r"prim[oa]s?|av[óô]s?|sogr[oa]|cunhad[oa]|vizinh[oa]|colega|chefe|patr[ãa]o|parceir[oa]|conhecid[oa]|"
            r"passageir[oa]|cliente|sobrinh[oa]|enteado|padrasto|madrasta|genro|nora|ex")
# primeira pessoa = "eu + verbo" ou "meu/minha + coisa das MINHAS finanças" (nunca "meu amigo", "minha mãe")
PRIMEIRA_PESSOA = re.compile(r"\b(eu (pago|devo|ganho|ganhava|recebo|tenho|tive|fiz|faço|juntei|guardo|invisto|quero|"
                             r"vou|tô|estou|t[áa]va|fiquei|rodo)|a gente (paga|deve|ganha|t[áa])|"
                             r"(meu|minha|meus|minhas) (sal[áa]rio|aluguel|conta|contas|d[íi]vida|d[íi]vidas|carro|"
                             r"gasolina|meta|faturamento|cart[ãa]o|parcela|financiamento|investimento|reserva|"
                             r"est[áa]gio|trabalho|corrida|dinheiro|grana|ganho|lucro|gasto|boleto|imposto))\b", re.I)
TERCEIRO = re.compile(r"\b(ele|ela|o cara|a mulher|o marido|a esposa|o filho|a filha|seu filho|sua filha|dele|dela|"
                      r"o menino|a menina|o moleque|o passageiro|a passageira|o senhor|a senhora|o tio|a tia|"
                      r"(meu|minha|meus|minhas|o|a|um|uma|seu|sua) (" + _PARENTE + r"))\b", re.I)


def vida_de_terceiro(frases_txt: list) -> bool:
    """O corte fala da vida privada de OUTRA pessoa (salário, aposentadoria, aluguel, dívida, doença…)? O assunto tem
    de estar ligado a uma terceira pessoa NA MESMA FRASE ("o cara ganhava 2 mil", "ela tá devendo o aluguel"). As
    finanças da própria pessoa ("meu salário de estagiário", "eu pago o aluguel com o Uber") nunca contam."""
    for t in frases_txt:
        if not PRIVADO.search(t):
            continue
        if TERCEIRO.search(t):              # "meu amigo tá desempregado", "a minha mãe tá doente": de outra pessoa
            return True
        if PRIMEIRA_PESSOA.search(t):
            continue
    return False


def _perfil(c: dict, tema: str | None, fim_do_dia: float) -> None:
    s = textos.slots(c["texto"])
    c["_frame"] = textos.frame(c["texto"], s, tema)
    c["_tok"] = _tokens(c["texto"])
    c["_grupo"] = GRUPO_ASSUNTO.get(c["_frame"], c["_frame"])
    if c.get("arco"):                    # o arco é o resumo do dia: não conta como "mais um" de nenhum assunto
        c["_frame"], c["_grupo"] = "arco_do_dia", "arco_do_dia"
    tardio = c.get("_t_dia") is not None and c["_t_dia"] >= fim_do_dia
    c["_fechamento"] = bool(c.get("arco") or FECHAMENTO_DIA.search(c["texto"]) or c["_frame"] == "fechamento"
                            or (tardio and c["lex"].get("resultado", 0) >= 1 and c["lex"].get("dinheiro", 0) >= 1))
    if PERGUNTA_RESULTADO.search(c["texto"]) and not c.get("arco") and not re.search(r"\bfechamento\b", c["texto"], re.I):
        c["_fechamento"] = False         # a pergunta antes da revelação prepara o fechamento; não é ele
        c["_pergunta_resultado"] = True
    c["_pilar"] = next((e for e in c.get("etiquetas", []) if e not in ("Pouco rosto na câmera", "Áudio difícil")),
                       "Conversa")
    c["_privado"] = vida_de_terceiro([f["texto"] for f in c.get("frases") or []] or [c["texto"]]) \
        and not c.get("arco")


def _parecido(c: dict, e: dict) -> float:
    a, b = c["_tok"], e["_tok"]
    return len(a & b) / max(min(len(a), len(b)), 1)


# ---------------------------------------------------------------- escolha
def escolher(videos: list, cfg: dict, sugestoes: list | None = None, ocupados: list | None = None) -> list:
    """Os n + reservas cortes do lote. Se `sugestoes` (lista) for passada, recebe até sugestoes_total - n (15, ou até 20 com
    "Mais sugestões" ligado no canal) candidatos a mais, em
    ordem, para a tela "Outras sugestões". `ocupados` = cortes que já estão no lote (os do Claude): só acha em volta deles."""
    n_post = int(cfg.get("cortes_por_lote", 5))
    n = n_post + int(cfg.get("cortes_reserva", 2))
    n_longos = int(cfg.get("cortes_longos", 2))
    minimo_longo = float(cfg.get("duracao_longa_min", 66))
    pmax = float(cfg.get("pausa_max_cortes", 0.6))
    tema = tema_do_lote(videos, cfg)
    # 1.7.4: que frase pode virar gancho/descrição (o palavrão dos cortes segue como sempre: só os dados e nomes saem)
    publico = None if tema == "motorista" else _nivel_no_lote(videos, cfg, palavrao=True)
    tab = tabela_lex(tema)
    # lugares do canal (para títulos e hashtags): as hotwords do canal que começam com maiúscula e não são marca/app
    hw = ((cfg.get("hotwords") or {}) if isinstance(cfg.get("hotwords"), dict) else {}).get(cfg.get("canal") or "", "")
    textos.LUGARES_CANAL[:] = [x.strip() for x in re.split(r"[,;\n]+", str(hw)) if len(x.strip()) >= 4
                               and x.strip()[:1].isupper() and norm(x) not in NAO_NOME and not re.search(r"\d", x)
                               and norm(x) not in {"comfort", "black", "uber", "mercedes"}]
    cands = []
    for v in videos:
        fs = frases(v["transcricao"], tema=tema, neutro=bool(v.get("_neutro")))
        v["_fs"] = fs
        if publico:
            for f in fs:
                f["video"] = v["id"]
        if not any(not _fora(f) for f in fs):
            continue
        if v.get("_db") is None:
            try:
                v["_db"] = pausas.energia(v["caminho"])
            except Exception:  # noqa: BLE001
                v["_db"] = None
        db = v["_db"]
        if "eventos_som" not in v or "tom_fn" not in v:
            try:
                preparar_sinais(v, db)
            except Exception:  # noqa: BLE001
                pass
        palavras = v["transcricao"]["palavras"]
        idx = [int(w[0] / pausas.PASSO) for w in palavras]
        nivel = float(np.median(db[[i for i in idx if i < len(db)]])) if db is not None and len(db) and idx else -30.0
        try:
            v["_vad"] = pausas.fala_vad(v["caminho"])
        except Exception:  # noqa: BLE001  (arquivo sumiu, cache quebrado: segue sem VAD, como a energia)
            v["_vad"] = []
        uteis = [f for f in fs if not _fora(f)]
        ritmo_base = sum(f["n"] for f in uteis) / max(sum(f["fim"] - f["ini"] for f in uteis), 1)
        v["_nivel"], v["_ritmo"] = nivel, ritmo_base
        _energias(v, fs, db, nivel, ritmo_base)
        if len(uteis) < 2:
            continue                       # uma frase só: não vira corte sozinho (mas pode ser o fecho do arco)
        for longo, (dmin, dmax) in ((False, (14, 75)), (True, (minimo_longo, 125))):
            for i, j in _janelas(fs, dmin, dmax):
                a, b = fs[i]["ini"], fs[j]["fim"]
                trechos = _trechos(v, fs[i:j + 1], a, b)
                liquida = _liquida(v, trechos, pmax)
                if longo and not (minimo_longo + 1 <= liquida <= 100):
                    continue
                if not longo and not (14 <= liquida <= 62):
                    continue
                av = _avaliar(v, fs[i:j + 1], db, nivel, ritmo_base, tab)
                if not longo and liquida < 15:     # curto demais: perde para alternativa de nota parecida
                    av["pontos"] -= 3.0 * (15 - liquida) + 2.0
                if longo and liquida > 90:      # alvo 65-90 s líquidos; até ~100 s só para fechar a frase
                    av["pontos"] -= 0.6 * (liquida - 90)
                av.update(video=v["id"], longo=longo, liquida=round(liquida, 1), trechos=trechos,
                          dur_video=v.get("duracao") or 0)
                cands.append(av)
    resumo_horas = horas_do_lote(videos)
    for v in videos:
        v["_horas_resumo"] = resumo_horas
    try:
        cands += _arcos(videos, cfg, tab, pmax)
    except Exception:  # noqa: BLE001  (o arco é um extra: nunca derruba a escolha)
        pass
    try:
        cands += _historias_2_partes(videos, cfg, tab, pmax)
    except Exception:  # noqa: BLE001
        pass
    # momento do dia de cada candidato (para "fechamento do dia")
    por_id = {v["id"]: v for v in videos}
    tempos = [v["hora_ini"].timestamp() for v in videos if v.get("hora_ini")]
    if tempos:
        t_min, t_max = min(tempos), max(tempos)
        fim_do_dia = t_min + 0.8 * (t_max - t_min)
    else:
        fim_do_dia = float("inf")
    for c in cands:
        v = por_id.get(c["video"])
        c["_t_dia"] = v["hora_ini"].timestamp() + c["a"] if v and v.get("hora_ini") else None
        _perfil(c, tema, fim_do_dia)

    folga = {"teto": teto_por_video}
    dur_alvo = float(cfg.get("duracao_alvo") or 0)       # 1.8.2: "Duração de cada corte" escolhida no Estúdio

    def do_lote(dur):
        return teto_folgado(dur, max(40.0, dur_alvo * 1.3) if dur_alvo else 55.0)
    if ocupados:
        folga["teto"] = do_lote
        cands = [c for c in cands if not any(x["video"] == t["video"] and x["inicio"] < t["fim"] + 5 and t["inicio"] < x["fim"] + 5
                                             for o in ocupados for x in o.get("trechos") or [] for t in c["trechos"])]

    def livre(c, escolhidos):
        vao = 20 if folga["teto"] is teto_por_video else 3
        for t in c["trechos"]:
            mesmo = [e for e in escolhidos if any(x["video"] == t["video"] for x in e["trechos"])]
            v = por_id.get(t["video"]) or {}
            teto = folga["teto"](v.get("duracao") or 0)        # proporcional: 1 corte a cada ~6 min (ver teto_folgado)
            if len(mesmo) >= teto:
                return False
            for e in mesmo:
                for x in e["trechos"]:
                    if x["video"] == t["video"] and not (t["fim"] + vao <= x["inicio"] or t["inicio"] >= x["fim"] + vao):
                        return False
        return True

    def ajustado(c, escolhidos, rigor):
        p = c["pontos"]
        # longe da duração pedida perde feio, mas ainda entra se não houver outro (no fim: nota negativa x 0,6 premiaria o repetido)
        longe = 3.0 * max(0.0, abs(c["liquida"] - dur_alvo) - 0.12 * dur_alvo) if dur_alvo else 0.0
        if rigor >= 1:
            mesmo_frame = sum(1 for e in escolhidos if c["_frame"] and e["_frame"] == c["_frame"])
            p *= (0.6 if rigor >= 2 else 0.8) ** mesmo_frame
            mesmo_grupo = sum(1 for e in escolhidos if c["_grupo"] and e["_grupo"] == c["_grupo"]
                              and e["_frame"] != c["_frame"])
            p *= (0.75 if rigor >= 2 else 0.9) ** mesmo_grupo
            mesmo_pilar = sum(1 for e in escolhidos if e["_pilar"] == c["_pilar"])
            if mesmo_pilar >= 2:
                p *= 0.85
        return p - longe

    def pode(c, escolhidos, rigor):
        if c.get("_privado"):
            return False                        # vida privada de terceiro: nunca entra sozinho (só em sugestões)
        if not livre(c, escolhidos):
            return False
        if c["_fechamento"] and any(e["_fechamento"] for e in escolhidos):   # no máximo 1 "fechamento do dia"
            if rigor >= 1:
                return False
        if rigor >= 2 and c["_frame"] and any(e["_frame"] == c["_frame"] and e["video"] == c["video"]
                                              for e in escolhidos):
            return False                       # mesmo vídeo, mesmo tipo de história: é o mesmo assunto
        lim = {2: 0.35, 1: 0.5}.get(rigor)
        if lim and any(_parecido(c, e) > lim for e in escolhidos):
            return False
        return True

    def montar(rigor, total, ja=()):
        esc = list(ja)
        for quer_longo, alvo in ((True, n_longos), (False, total)):
            while (sum(e["longo"] for e in esc) < alvo) if quer_longo else (len(esc) < alvo):
                opc = [c for c in cands if (c["longo"] == quer_longo or (dur_alvo >= 66 and not quer_longo)) and c not in esc and pode(c, esc, rigor)]
                if not opc:
                    break
                esc.append(max(opc, key=lambda c: ajustado(c, esc, rigor)))
        return esc

    def marcar_partes(esc):
        """Dois cortes escolhidos que contam a mesma história: "Parte 1/2" e "Parte 2/2". Vale para vídeos seguidos
        (promessa → chegada, com assunto em comum de verdade) e para o mesmo vídeo (previsão "vai melhorar" →
        cobrança "olha o que eu falei", a 2ª depois da 1ª)."""
        crono_ids = [v["id"] for v in ordem_cronologica(videos)]
        grupo = 0
        for c1 in esc:
            for c2 in esc:
                if c1 is c2 or c1.get("_parte") or c2.get("_parte") or c1.get("arco") or c2.get("arco") \
                        or c1.get("historia_2_partes") or c2.get("historia_2_partes"):
                    continue
                v1, v2 = c1["trechos"][-1]["video"], c2["trechos"][0]["video"]
                if v1 not in crono_ids or v2 not in crono_ids:
                    continue
                dist = crono_ids.index(v2) - crono_ids.index(v1)
                par = False
                if 0 < dist <= 2:
                    par = bool(CHEGADA.search(" ".join(f["texto"] for f in c2["frases"][:3]))
                               and PROMESSA.search(c1["texto"]) and _assunto_comum(c1["texto"], c2["texto"]))
                if not par and 0 <= dist <= 2 and (dist > 0 or c2["trechos"][0]["inicio"] > c1["trechos"][-1]["fim"]):
                    par = bool(PREVISAO.search(c1["texto"]) and CALLBACK.search(c2["texto"]))
                if par:
                    grupo += 1
                    c1["_parte"], c2["_parte"] = (1, 2, f"P{grupo}"), (2, 2, f"P{grupo}")

    escolhidos = []
    for rigor in (2, 1, 0):     # se a diversidade impedir 5 cortes com 2 longos, afrouxa a diversidade (só ela)
        escolhidos = montar(rigor, n)
        if len(escolhidos) >= min(n_post, len(cands)) and sum(e["longo"] for e in escolhidos) >= \
                min(n_longos, sum(c["longo"] for c in cands)):
            break
    if len(escolhidos) < n_post:             # pouco vídeo: completa sem mexer no que já foi escolhido, ainda sem repetir assunto
        folga["teto"] = do_lote
        for rigor in (2, 1):
            escolhidos = montar(rigor, n_post, escolhidos)
    folga["teto"] = lambda dur: do_lote(dur) + teto_folgado(dur, 40.0)      # "Outras sugestões": a pessoa é que escolhe
    extras = []
    if sugestoes is not None:
        alvo_total = max(int(cfg.get("sugestoes_total") or 15), n)     # 1.7.2: "Mais sugestões" do canal (até 20)
        while len(escolhidos) + len(extras) < alvo_total:
            opc = [c for c in cands if c not in escolhidos and c not in extras and
                   (pode(c, escolhidos + extras, 1) or (c.get("_privado") and livre(c, escolhidos + extras)))]
            if not opc:
                break
            extras.append(max(opc, key=lambda c: ajustado(c, escolhidos + extras, 1)))
        _garantir_marcas(videos, cands, escolhidos, extras)

    todos = sorted(c["pontos"] for c in cands) or [0]
    base, topo = todos[len(todos) // 2], todos[-1]
    usados, descricoes, titulos = set(), set(), set()
    tags = hashtags_do_canal(dict(cfg, _texto_lote=" ".join(s["texto"] for v in videos
                                                            for s in (v.get("transcricao") or {}).get("segmentos", []))))

    def para_corte(c):
        forca = int(np.clip(55 + 40 * (c["pontos"] - base) / max(topo - base, 1e-6), 30, 99))
        pub = c            # o que pode aparecer escrito (sem endereço, telefone, nome de outra pessoa…)
        if publico:
            pub = dict(c, frases=_publicaveis(c["frases"], lambda f: por_id[f["video"]], publico))
        tx = textos.gerar(dict(pub, texto=c.get("texto_titulo") or c["texto"]), tags, tema)
        opcoes = [tx["gancho"]] + tx["alternativos"] + tx.get("extras", [])
        if c.get("arco"):          # arco do dia: o gancho é a meta, sem entregar o resultado
            mv, rv = c.get("meta_valor"), c.get("resultado_valor")
            pergunta = ("Dobrei?" if mv and rv and rv >= 2 * mv else "Bati?" if mv and rv and rv >= mv else "Deu?")
            proprios = ([f"A meta era {textos._brl(mv)}. {pergunta}", f"Meta do dia: {textos._brl(mv)}. Olha no que deu"]
                        if mv else []) + ["Do começo ao fim do dia: bati a meta?", "Meu dia inteiro em 1 minuto"]
            tx["descricao"] = "DO COMEÇO AO FIM DO DIA: A META, O CAMINHO E O RESULTADO. VALEU A PENA?"
            if tema != "motorista":
                tx["descricao"] = "Do começo ao fim do dia: a meta, o caminho e o resultado. Valeu a pena?"
                if not textos.do_dia(textos._frase_do_tipo("meta", c["texto"])):
                    # 1.7.4: receita, passeio, conversa: teve plano e resultado, mas ninguém falou em meta DO DIA
                    # ("a minha meta é juntar 10 mil até dezembro" também não é)
                    proprios = ["Do começo ao fim em 1 minuto"]
                    c["etiquetas"] = [e.replace("meta → resultado", "plano → resultado") for e in c["etiquetas"]]
                    tx["descricao"] = "Do começo ao fim: o plano, o caminho e o resultado. Valeu a pena?"
            opcoes = [o for o in proprios if len(o) <= textos.LIMITE] + opcoes
        if c.get("_privado"):      # vida de outra pessoa: título neutro até ter a autorização (sem salário etc.)
            opcoes = ["O passageiro me contou a história dele", "Uma conversa que eu não esperava"]
            tx["descricao"] = "UMA CONVERSA QUE EU NÃO ESPERAVA"
            if tema != "motorista":            # 1.7.4: a filha que conta a doença da mãe não é "ele me contou"
                opcoes = [textos.reserva_livre(usados, textos.HISTORIAS_RESERVA)]
                tx["descricao"] = textos.descricao_livre(descricoes | titulos, historia=True)
        livres = [o for o in opcoes if o.lower() not in usados]               # dois cortes nunca com o mesmo gancho
        livres = livres or (opcoes if tema == "motorista" else [textos.reserva_livre(usados)])
        tx["gancho"], tx["alternativos"] = livres[0], [o for o in livres[1:3]]
        usados.add(tx["gancho"].lower())
        # descrição nunca igual ao título nem à de outro corte
        desc = tx["descricao"]
        if (norm(desc) == norm(tx["gancho"]) or norm(desc) in descricoes or norm(desc) in titulos
                or textos.GANCHO_RUIM.search(desc)) and (tema == "motorista" or not c.get("_privado")):
            # de uma FRASE COMPLETA do corte (nunca de um gancho cortado em 42 letras)
            inteiras = [d for d in textos.DESC_RESERVA.get(c.get("_frame") or "", []) if tema == "motorista"
                        and norm(d) not in descricoes and norm(d) not in titulos]
            for f in sorted([f for f in pub.get("frases", []) if not _fora(f) and not f.get("duvida")],
                            key=lambda f: -(f["pos"] - f["neg"])):
                if not (fim_de_frase(f["texto"]) and f["n"] >= 6 and f["pos"] >= 2):   # frase completa e forte
                    continue
                d = textos.limpar(f["texto"], 999).upper() if tema == "motorista" else textos.frase_dita(f["texto"])
                if tema != "motorista" and textos.repetida(d):          # "Olha isso, olha isso, olha isso!"
                    continue
                if 15 <= len(d) <= 110 and norm(d) not in descricoes and norm(d) not in titulos \
                        and norm(d) != norm(tx["gancho"]) and not textos.GANCHO_RUIM.search(d):
                    inteiras.append(d)
            inteiras += [d for d in textos.descricoes_reserva(c.get("_frame") or "", tema)
                         if norm(d) not in descricoes and norm(d) not in titulos]
            desc = inteiras[0] if inteiras else desc
            if norm(desc) == norm(tx["gancho"]) or norm(desc) in descricoes:
                gancho_desc = (tx["gancho"] + ": você já passou por isso?").upper()
                if tema != "motorista":        # 1.7.4: "Escuta só isso aqui: você já passou por isso?" não é frase de gente
                    gancho_desc = textos.descricao_livre(descricoes | titulos | {norm(tx["gancho"])})
                desc = gancho_desc if not c.get("arco") else desc
        descricoes.add(norm(desc))
        titulos.add(norm(tx["gancho"]))
        tx["descricao"] = desc
        humor = bool(c.get("risada", 0) >= 0.4 or c["lex"].get("humor"))
        if c.get("arco") or not humor or c.get("_frame") == "desabafo":
            tx["hashtags"] = " ".join(t for t in tx["hashtags"].split() if t.lower() != "#humor")
        motivo = "Escolhido no modo sem IA: " + ", ".join(c["etiquetas"]).lower()
        if c.get("gancho_motivos"):
            motivo += "; começo com " + ", ".join(c["gancho_motivos"][:3])
        corte = {
            "titulo_gancho": tx["gancho"], "ganchos_alternativos": tx["alternativos"],
            "descricao": tx["descricao"], "hashtags": tx["hashtags"], "motivo": motivo,
            "nota_gancho": c["notas"][0], "nota_arco": c["notas"][1], "nota_emocao": c["notas"][2],
            "nota_autonomia": c["notas"][3], "longo": c["longo"], "etiquetas": c["etiquetas"],
            "emojis": textos.emojis(c, tema=tema) if not c.get("arco") else [], "trechos": c["trechos"], "forca": forca,
            "sugerido_por": "heuristica", "tipo_historia": c.get("_frame") or "",
            "_pontos": round(c["pontos"], 1), "_liquida": c["liquida"],
        }
        if publico and not c.get("arco") and not c.get("_privado"):      # sai em _textos_do_que_ficou (nunca vai ao disco)
            corte["_de_onde"] = {"frases": pub["frases"], "lex": c["lex"], "risada": c.get("risada", 0), "tema": tema}
        if c.get("_marcado"):
            corte["marcado_pelo_criador"] = dict(c["_marcado"])
            corte["etiquetas"] = (["Você marcou este momento"] + [e for e in corte["etiquetas"]
                                                                  if not e.startswith("Marcado")])[:3]
        if c.get("_pergunta_resultado"):
            corte["pergunta_resultado"] = True        # (agendar: vai antes da revelação no mesmo dia)
        if c.get("_privado"):
            corte["exige_consentimento"] = True
            corte["motivo"] = ("Precisa de autorização: fala da vida privada de outra pessoa (salário, aposentadoria, "
                               "aluguel...). " + corte["motivo"])
        if c.get("historia_2_partes"):
            corte["etiquetas"] = (["História em 2 partes"] + corte["etiquetas"])[:3]
        if c.get("_parte"):
            corte["parte"] = {"n": c["_parte"][0], "de": c["_parte"][1], "grupo": c["_parte"][2]}
            corte["etiquetas"] = ([f"Parte {c['_parte'][0]}/{c['_parte'][1]}"] + corte["etiquetas"])[:3]
        if c.get("arco"):
            corte.update(selos=c["selos"], selos_ligado=bool(c.get("selos_ligado")), arco_do_dia=True)
            if c.get("aviso_selos"):
                corte["aviso_selos"] = c["aviso_selos"]
        return corte

    marcar_partes(escolhidos)
    cortes = [para_corte(c) for c in escolhidos]
    if sugestoes is not None:
        sugestoes.extend(para_corte(c) for c in extras)
    for v in videos:
        v["_horas"] = resumo_horas
    return cortes


def _hora_da_marca(v: dict, t: float) -> str | None:
    """Hora do relógio da marca ("14:32"), pela hora da 1ª imagem do vídeo; None se não souber."""
    import datetime as _dt
    try:
        return (_dt.datetime.fromisoformat(str(v.get("gravado_em"))) + _dt.timedelta(seconds=float(t))).strftime("%H:%M")
    except (TypeError, ValueError):
        return None


def _garantir_marcas(videos: list, cands: list, escolhidos: list, extras: list) -> None:
    """H4 garantido (1.4.1): toda marca do criador (HiLight da GoPro ou "marca essa" falado) que não está em nenhum
    corte vira pelo menos uma sugestão visível em "Mais sugestões", com `_marcado` = {tempo, hora, tipo}."""
    from . import marcas

    def cobre(c, vid, t, tipo):
        folga_a, folga_b = (2.0, 8.0) if tipo == "hilight" else (5.0, 5.0)
        return any(tr.get("video") == vid and float(tr["inicio"]) - folga_a <= t <= float(tr["fim"]) + folga_b
                   for tr in c.get("trechos") or [])
    for v in videos:
        try:
            m = v.get("_marcas") or marcas.do_video(v)
        except Exception:  # noqa: BLE001
            continue
        for t, tipo in [(float(x), "hilight") for x in m.get("hilight") or []] + \
                [(float(x), "falado") for x in m.get("falado") or []]:
            if any(cobre(c, v["id"], t, tipo) for c in escolhidos):
                continue
            marca = {"tempo": round(t, 2), "hora": _hora_da_marca(v, t), "tipo": tipo}
            ja = next((c for c in extras if cobre(c, v["id"], t, tipo)), None)
            if ja is not None:
                ja.setdefault("_marcado", marca)
                continue
            opc = [c for c in cands if c not in escolhidos and c not in extras and cobre(c, v["id"], t, tipo)]
            if not opc:          # nenhum candidato em volta: o mais perto no mesmo vídeo (até 30 s)
                perto = [(min(abs(float(tr["inicio"]) - t), abs(float(tr["fim"]) - t)), c) for c in cands
                         if c not in escolhidos and c not in extras for tr in c.get("trechos") or []
                         if tr.get("video") == v["id"]]
                opc = [c for d, c in sorted(perto, key=lambda x: x[0]) if d <= 30][:1]
            if opc:
                melhor = max(opc, key=lambda c: c.get("pontos", 0))
                melhor["_marcado"] = marca
                extras.append(melhor)


# ---------------------------------------------------------------- pós-escolha (vale também para os cortes do Claude)
def _fs_video(v: dict, tema=None) -> list:
    if v.get("_fs") is None:
        v["_fs"] = frases(v["transcricao"], tema=tema, neutro=bool(v.get("_neutro")))
    return v["_fs"]


def _puxar_inicio(c: dict, por_id: dict) -> None:
    """Ajusta o começo do 1º trecho: (1) se há uma frase-gancho forte até 5 s antes, começa nela; (2) tira o
    vocativo solto do começo ("Rapaziada, você é louco?" → "Você é louco?") quando o resto da frase é o gancho;
    (3) não começa sem rosto se o rosto aparece até 2 s depois (pulando só fala fraca)."""
    if not c.get("trechos"):
        return
    t = c["trechos"][0]
    v = por_id.get(t["video"])
    if not v or not v["transcricao"].get("palavras"):
        return
    fs = _fs_video(v)
    P = v["transcricao"]["palavras"]
    a = float(t["inicio"])
    k = next((n for n, f in enumerate(fs) if f["fim"] > a + 0.05), None)
    if k is None:
        return
    # (1) frase-gancho logo antes
    for m in range(k - 1, -1, -1):
        f = fs[m]
        if a - f["ini"] > 5.0 or _fora(f):
            break
        if _eh_gancho(v, f) and not _eh_gancho(v, fs[k]):
            a, k = f["ini"] - 0.12, m
            c.setdefault("ajustes_inicio", []).append("puxado para a frase-gancho")
            break
    # (0) encerramento/abertura do vídeo no começo do corte ("esse foi o vídeo, deixa seu like, até o próximo"): pula
    pulou = False
    while k < len(fs) - 1 and (fs[k]["ruim"].get("abertura_encerramento") or ENCERRAMENTO_VIDEO.search(fs[k]["texto"])) \
            and float(t["fim"]) - fs[k + 1]["ini"] >= 12:
        k += 1
        pulou = True
    if pulou:
        a = fs[k]["ini"] - 0.12
        c.setdefault("ajustes_inicio", []).append("sem o encerramento do vídeo")
    # (1b) frase-gancho no MEIO do trecho (5 a 35 s depois do começo), bem mais forte que o começo: o corte começa
    # nela (o que vem antes só entra se for indispensável; num curto, não é). Só em corte curto: o longo precisa
    # do contexto e do tempo.
    def forte(f):          # frase-gancho de verdade: reação, pergunta a quem assiste ou virada ("vou dobrar a meta")
        return _eh_gancho(v, f) or bool(G_SURPRESA.search(f["texto"])) or bool(VIRADA_FORTE.search(f["texto"])) \
            or bool(PERGUNTA_RESULTADO.search(f["texto"]))

    if not c.get("longo"):
        atual = gancho_3s(v, fs[k:], a)[0]
        comeco_forte = forte(fs[k])
        melhor_k, melhor_g = None, None
        for m in range(k + 1, len(fs)):
            f = fs[m]
            if f["ini"] - a > 35 or f["ini"] >= float(t["fim"]) - 12:
                break
            if f["ini"] - a < 2.5 or _fora(f):
                continue
            g_m = gancho_3s(v, fs[m:], f["ini"])[0] + (3.0 if forte(f) else 0.0)   # gancho de verdade vale mais
            # bem mais forte que o começo, ou um gancho de verdade quando o começo não é
            if (g_m >= atual + 3.0 or (forte(f) and not comeco_forte and g_m >= atual)) and \
                    (melhor_g is None or g_m > melhor_g):
                melhor_k, melhor_g = m, g_m
        if melhor_k is not None:
            f = fs[melhor_k]
            ini_cl = (_inicio_clausula(v, f, re.compile(r"\b\d+ ?(quil[ôo]metros|km|reais|horas)\b", re.I))
                      if PERGUNTA_RESULTADO.search(f["texto"]) else None) \
                or _inicio_clausula(v, f, VIRADA) or _inicio_clausula(v, f, G_SURPRESA)
            novo_a = ini_cl if ini_cl is not None else f["ini"] - 0.12
            # mede do começo DE VERDADE (a oração do gancho), com folga: o acabamento do fim ainda tira o rabo
            resto = dict(c, trechos=[dict(t, inicio=novo_a)] + list(c["trechos"][1:]))
            if _net(resto, por_id, {}) < CURTO_MIN + 3.0:
                melhor_k = None                    # começando no gancho ficaria curto demais: mantém o começo
        if melhor_k is not None:
            a, k = novo_a, melhor_k
            c.setdefault("ajustes_inicio", []).append("começa na frase-gancho do meio")
    # (2) vocativo solto no começo
    w0 = fs[k]["w0"]
    if a <= P[w0][0] + 0.05 and w0 + 1 <= fs[k]["w1"] and norm(P[w0][2]) in VOCATIVO and str(P[w0][2]).endswith(","):
        resto = " ".join(str(P[x][2]) for x in range(w0 + 1, fs[k]["w1"] + 1))
        if G_SURPRESA.search(resto) or "?" in resto:
            a = P[w0 + 1][0] - 0.12
            c.setdefault("ajustes_inicio", []).append("sem o vocativo solto")
    if v.get("rostos") and _rosto_em(v, a + 0.2) == 0 and not any(
            n for x, n in v["rostos"] if a <= x <= a + 3):
        c.setdefault("avisos", []).append("Começa sem ninguém na câmera (só " + (
            "paisagem ou objetos" if v.get("_neutro") else "o painel/estrada") + " nos primeiros segundos).")
    # (2b) cumprimento de abertura ("Fala rapaziada,", "É isso aí galera,"): começa no que vem depois
    w0 = next((x for x in range(fs[k]["w0"], fs[k]["w1"] + 1) if P[x][0] >= a - 0.05), fs[k]["w0"])
    resto = " ".join(str(P[x][2]) for x in range(w0, fs[k]["w1"] + 1))
    m = ABERTURA.match(resto)
    if m and m.end() > 0 and len(resto[m.end():].split()) >= 3:
        n_pal = len(resto[:m.end()].split())
        a = P[w0 + n_pal][0] - 0.12
        c.setdefault("ajustes_inicio", []).append("sem o cumprimento de abertura")
    # (3) rosto logo depois
    if v.get("rostos") and _rosto_em(v, a + 0.2) == 0:
        for m in range(k, min(k + 3, len(fs))):
            f = fs[m]
            if f["ini"] - a > 2.0:
                break
            if m > k and _rosto_em(v, f["ini"] + 0.2) and not _eh_gancho(v, fs[k]):
                a = f["ini"] - 0.12
                c.setdefault("ajustes_inicio", []).append("começa com rosto na câmera")
                break
    a = round(max(0.0, a), 2)
    if abs(a - float(t["inicio"])) > 0.01 and a < float(t["fim"]) - 1.0:
        t["inicio"] = a


MULETAS = {"e", "eh", "ah", "ahn", "ha", "hum", "hmm", "um", "entao", "tipo"}
MAX_PODAS = 6


def _eh_numero(w, prox=None) -> bool:
    """Palavra de número. "um/uma" só é número com contexto numérico ("um mil", "uma e meia"), não como artigo
    ("veio uma viagem")."""
    nw = norm(w[2])
    if nw in ("um", "uma"):
        return prox is not None and norm(prox[2]) in ("mil", "milhao", "e", "hora", "horas", "real", "reais")
    return bool(re.search(r"\d", str(w[2]))) or nw in textos.UNID or nw in textos.DEZ or nw in textos.CEM \
        or nw in ("mil", "milhao", "cento")


def _numeros_cobertos(A: list, B: list) -> bool:
    """Todo número que sai (A) aparece no que fica (B): a poda nunca perde um número."""
    na = [norm(w[2]) for k, w in enumerate(A) if _eh_numero(w, A[k + 1] if k + 1 < len(A) else None)]
    nb = [norm(w[2]) for k, w in enumerate(B) if _eh_numero(w, B[k + 1] if k + 1 < len(B) else None)]
    for x in na:
        if x not in nb:
            return False
        nb.remove(x)
    return True


MULETA_PALAVRA = {"mano", "tá", "né", "cara", "velho", "rapaziada", "galera", "moleque", "aí", "ó"}
REPETE_CURTA = {"pra", "para", "mim", "eu", "que", "de", "a", "o", "um", "uma", "é", "tá", "né", "ele", "ela", "lá",
                "aqui", "isso", "esse", "essa", "tipo"}


def _retakes_e_muletas(v: dict, a: float, b: float) -> list:
    """[(ini, fim, motivo, texto)] a tirar de dentro de [a, b]. Fica sempre a ÚLTIMA versão, a completa:
    - repetição: a mesma sequência de 3+ palavras (ou 2 palavras de conteúdo) de novo em até 12 s ("cai pra lá /
      cai pra lá", "olha onde eu vim parar" duas vezes): sai a primeira ocorrência (só as palavras repetidas);
    - retake: um pedaço que começa igual (2+ palavras) e é refeito em até 6 s com 60%+ das mesmas palavras, o
      primeiro pela metade ("E eu sei que ele vai / E eu sei que ele vai melhorar");
    - gagueira de número ("quatrocentos e / quatrocentos e quatro") e palavra dobrada ("mil e e oito");
    - muleta: "é…", "hã", "então…" sozinho com pausa dos dois lados e mais de 0,4 s.
    Travas: nunca perde número (o que sai tem de estar no que fica), nunca tira "mano" nem nada dentro de risada."""
    todas = v["transcricao"]["palavras"]
    k0 = next((k for k, w in enumerate(todas) if a - 0.05 <= w[0]), len(todas))
    P = [w for w in todas[k0:] if w[0] < b]
    N = [re.sub(r"[^\wà-ú]+", "", str(w[2]).lower()) for w in P]      # com acento: "é" não é "e"
    if "_ini_seg" not in v:
        v["_ini_seg"] = _inicios_segmento(v["transcricao"])
    seg = {k - k0 for k in v["_ini_seg"] if k >= k0}
    reac = list(v.get("reacoes") or [])
    out, i = [], 0

    def conteudo(tokens):
        return sum(1 for t in tokens if norm(t) not in PALAVRAS_VAZIAS and len(t) >= 3)

    def fronteira_antes(k):
        if k == 0 or k in seg or P[k][0] - pausas._fim_real(P[k - 1]) >= 0.25 or str(P[k - 1][2]).rstrip()[-1:] in ",.!?;":
            return True
        # marcador de discurso logo antes ("É, isso mesmo, bora roletar…", "quer dizer", "ou seja")
        antes = " ".join(N[max(0, k - 3):k])
        return bool(re.search(r"(isso mesmo|quer dizer|ou seja|tipo assim|é isso)$", antes))

    def fronteira_depois(k):          # depois da palavra k
        return k + 1 >= len(P) or P[k + 1][0] - pausas._fim_real(P[k]) >= 0.25 or str(P[k][2]).rstrip()[-1:] in ",.!?;"

    protegido = set()                 # a versão que fica (não pode sair depois)

    while i < len(P) - 1:
        achou = False
        # 1) repetição exata (até 12 s)
        for j in range(i + 1, len(P)):
            if P[j][0] - P[i][0] > 12.0:
                break
            m = 0
            while i + m < j and j + m < len(P) and N[i + m] == N[j + m] and N[i + m]:
                m += 1
            curta_colada = (m == 2 and j == i + m and str(P[i + 1][2]).rstrip().endswith(",")
                            and all(x in REPETE_CURTA for x in N[i:i + 2]))        # "pra mim, pra mim ver"
            if not (m >= 3 and conteudo(N[i:i + m]) >= 1) and not (m == 2 and conteudo(N[i:i + 2]) == 2) \
                    and not curta_colada:
                continue
            if "mano" in N[i:i + m] and m <= 2:
                continue
            if any(k in protegido for k in range(i, i + m)):
                break
            # o pedaço repetido é um bloco solto (fronteira antes e depois), nos dois lugares: "gosto de abastecer"
            # dentro de "Não gosto de abastecer em qualquer lugar" não é repetição
            longa = conteudo(N[i:i + m]) >= 4          # 4+ palavras de conteúdo repetidas: dispensa a fronteira
            # "…bora roletar em Sorocaba hoje / É, isso mesmo, bora roletar…": o marcador entre as duas é a emenda
            marcador = 0 < j - (i + m) <= 4 and re.search(r"(isso mesmo|quer dizer|ou seja|é isso|né)$",
                                                          " ".join(N[i + m:j]).strip(" ,"))
            if not longa and not marcador and not (fronteira_antes(i) and (j == i + m or fronteira_depois(i + m - 1))
                                                   and fronteira_antes(j)):
                continue
            A, B = P[i:i + m], P[j:j + m]
            if any(_eh_numero(w, A[k + 1] if k + 1 < len(A) else None) for k, w in enumerate(A)) and j != i + m:
                continue                       # número repetido mais adiante é a conta, não gagueira: fica
            if not _numeros_cobertos(A, B):
                break
            # o bloco todo: muleta colada depois ("…uma viagem, mano,") e o começo falso antes do mesmo jeito
            # ("veio mano, veio uma viagem, mano" sai inteiro; não sobra "veio mano / mano")
            i_ini, i_fim = i, i + m
            while i_fim < j and N[i_fim] in MULETA_PALAVRA:
                i_fim += 1
            for back in (2, 3):
                if i - back >= 0 and N[i - back] == N[i] and all(N[x] in MULETA_PALAVRA for x in range(i - back + 1, i)) \
                        and not any(x in protegido for x in range(i - back, i)):
                    i_ini = i - back
                    break
            x0 = P[i_ini][0] - 0.03
            x1 = (P[j][0] - 0.1) if (j <= i_fim or marcador) else \
                min(pausas._fim_real(P[i_fim - 1]) + 0.08, P[i_fim][0] - 0.05)
            if x1 - x0 >= 0.3:
                out.append((round(x0, 2), round(x1, 2), "repeticao", " ".join(str(w[2]) for w in P[i_ini:i_fim])))
                protegido.update(range(j, j + m))
                i, achou = max(i + m, i_fim), True
            break
        if achou:
            continue
        # 2) retake: começa igual e é refeito (até 6 s), a 1ª pela metade
        for j in range(i + 2, min(i + 13, len(P))):
            if P[j][0] - P[i][0] > 6.0:
                break
            A, B = N[i:j], N[j:j + (j - i) + 2]
            if not A or len(B) < 2 or A[:2] != B[:2] or "mano" in A[:1]:
                continue
            iguais, pos = 0, 0
            for x in A:                             # palavras de A que aparecem em B na mesma ordem
                if x in B[pos:]:
                    pos = B.index(x, pos) + 1
                    iguais += 1
            if iguais / len(A) < 0.6:
                continue
            if any(str(w[2]).rstrip().endswith((",", ";", ".", "!", "?")) for w in P[i:j]):
                continue                           # a primeira tem frase completa dentro: não é retake
            m = j                                  # a 2ª versão (até pausa de 0,6 s / fim de frase) vai além da 1ª
            while m + 1 < len(P) and P[m + 1][0] - pausas._fim_real(P[m]) < 0.6 and not fim_de_frase(P[m][2]):
                m += 1
            if m - j + 1 <= len(A):
                continue
            if not _numeros_cobertos(P[i:j], P[j:m + 1]):
                continue                           # nunca perde número ("quatrocentos e / quatrocentos e quatro" ok)
            x0, x1 = P[i][0] - 0.03, P[j][0] - 0.1
            if x1 - x0 >= 0.3:
                out.append((round(x0, 2), round(x1, 2), "retake", " ".join(str(w[2]) for w in P[i:j])))
                protegido.update(range(j, m + 1))
                i, achou = j, True
            break
        if not achou:
            # 3) palavra dobrada ("e e", "a a", "eu eu"): sai a primeira
            if i + 1 < len(P) and N[i] == N[i + 1] and N[i] in ("e", "a", "o", "de", "pra", "eu", "que", "um", "nem",
                                                                 "não", "mas", "se", "com") \
                    and pausas._fim_real(P[i]) - P[i][0] >= 0.15 and P[i + 1][0] - P[i][0] < 3.0:
                out.append((round(P[i][0] - 0.02, 2), round(P[i + 1][0] - 0.05, 2), "gagueira", str(P[i][2])))
            i += 1
    for k, w in enumerate(P):
        nw = norm(w[2])                 # aqui sem acento: "é…" é muleta
        if nw not in MULETAS:
            continue
        txt = str(w[2]).rstrip()
        dur = pausas._fim_real(w) - w[0]
        antes = w[0] - pausas._fim_real(P[k - 1]) if k > 0 else 9
        depois = P[k + 1][0] - pausas._fim_real(w) if k + 1 < len(P) else 9
        reticencias = txt.endswith(("...", "…"))
        if nw in ("e", "entao", "tipo", "um") and not (reticencias and dur >= 0.4):
            continue
        if dur >= 0.4 and antes >= 0.25 and depois >= 0.25 and (reticencias or nw in ("eh", "ah", "ahn", "hum", "hmm", "ha")
                                                                or txt.lower().startswith("é")):
            out.append((round(w[0] - 0.05, 2), round(pausas._fim_real(w) + 0.05, 2), "muleta", txt))
    out = [x for x in out if not any(x[0] < ry and x[1] > rx for rx, ry in reac)]
    return sorted(out)


def _podar(c: dict, por_id: dict, cfg: dict) -> None:
    """Tira retakes e muletas dividindo os trechos. Limites: no máximo MAX_PODAS por corte, 1 emenda a cada 1,5 s
    e 6 a cada 10 s; longo nunca fica abaixo do mínimo. Guarda `trechos_antes_da_poda` e `podas` (para desfazer)."""
    pmax = float(cfg.get("pausa_max_cortes", 0.6))
    minimo = float(cfg.get("duracao_longa_min", 66)) - 1
    remover = []
    for t in c["trechos"]:
        v = por_id.get(t["video"])
        if v and v["transcricao"].get("palavras"):
            remover += [(t["video"],) + r for r in _retakes_e_muletas(v, float(t["inicio"]), float(t["fim"]))]
    # promessa que o corte não cumpre ("Chegando lá eu mostro o valor", e o corte só mostra a chegada): sai
    frases_corte = []
    for t in c["trechos"]:
        v = por_id.get(t["video"])
        if v:
            frases_corte += [(t["video"], f) for f in _fs_video(v)
                             if f["ini"] >= float(t["inicio"]) - 0.1 and f["fim"] <= float(t["fim"]) + 0.3]
    ponte = (c.get("parte") or {}).get("n") == 1           # Parte 1 de um par: a promessa leva à Parte 2
    for n_f, (vid, f) in enumerate(frases_corte):
        if ponte or n_f == 0 or not PROMESSA_MOSTRAR.search(f["texto"]):
            continue
        depois = " ".join(x["texto"] for _, x in frases_corte[n_f + 1:])
        if not (PAYOFF.search(depois) and textos.slots(depois)["valores"]):
            remover.append((vid, round(f["ini"] - 0.05, 2), round(f["fim"] + 0.1, 2), "promessa", f["texto"]))
    if not remover:
        return
    # emendas: as bordas dos trechos que já existem + as podas aceitas (tempo aproximado do corte)
    aceitas, emendas = [], []
    acc = 0.0
    bordas = []
    for t in c["trechos"]:
        bordas.append((t["video"], float(t["inicio"]), acc))
        acc += float(t["fim"]) - float(t["inicio"])

    def tempo_no_corte(vid, x):
        base = [(ini, ac) for vv, ini, ac in bordas if vv == vid and ini <= x]
        return max(base)[1] + (x - max(base)[0]) if base else None

    emendas = [ac for _, _, ac in bordas[1:]]
    for r in sorted(remover, key=lambda r: ({"retake": 0, "promessa": 1, "repeticao": 2, "gagueira": 3}.get(r[3], 4),
                                            r[1])):
        tc = tempo_no_corte(r[0], r[1])
        if tc is None or len(aceitas) >= MAX_PODAS:
            continue
        if any(abs(tc - e) < 1.5 for e in emendas):
            continue
        if sum(1 for e in emendas if abs(tc - e) < 5) >= 6:
            continue
        aceitas.append(r)
        emendas.append(tc)
    if not aceitas:
        return

    def aplicar(lista):
        novos = []
        for t in c["trechos"]:
            pedacos = [(float(t["inicio"]), float(t["fim"]))]
            for vid, x, y, _, _ in lista:
                if vid != t["video"]:
                    continue
                prox = []
                for p0, p1 in pedacos:
                    if y <= p0 or x >= p1:
                        prox.append((p0, p1))
                        continue
                    if x - p0 >= 0.3:
                        prox.append((p0, x))
                    if p1 - y >= 0.3:
                        prox.append((y, p1))
                pedacos = prox
            novos += [dict(t, inicio=round(p0, 2), fim=round(p1, 2)) for p0, p1 in pedacos]
        return novos

    novos = aplicar(aceitas)
    if not c.get("longo"):           # curto: a poda nunca o deixa abaixo do mínimo (devolve as podas, da última)
        while aceitas and _net(dict(c, trechos=novos), por_id, cfg) < CURTO_MIN - 0.5 <= _net(c, por_id, cfg):
            aceitas.pop()
            novos = aplicar(aceitas)
        if not aceitas:
            return
    if c.get("longo"):
        while aceitas:
            liq = sum(_liquida(por_id[t["video"]], [t], pmax) for t in novos if t["video"] in por_id)
            if liq >= minimo:
                break
            aceitas.pop()                   # longo abaixo do mínimo: devolve as podas, da última para a primeira
            novos = aplicar(aceitas)
        if not aceitas:
            return
    c["trechos_antes_da_poda"] = [dict(t) for t in c["trechos"]]
    c["trechos"] = novos
    c["podas"] = [{"video": vid, "inicio": x, "fim": y, "motivo": m, "texto": txt} for vid, x, y, m, txt in aceitas]


# nomes de terceiros ditos na fala ("pegar o Mário", "cancela, Renan", "o passageiro se chama Ana")
# nomes de terceiros ditos na fala: "pegar a ana", "cancela, Renan", "o passageiro se chama joão", "Ô Renan",
# "o Mário entrou". O contexto não depende de maiúscula; o nome vale se vier com maiúscula OU estiver entre os nomes
# mais comuns do Brasil (NOMES_COMUNS). Na dúvida, bipa.
_N = r"([A-Za-zÀ-ú][a-zà-ú]{1,})"          # 2+ letras: apelido curto ("Zé") também
NOME_CTX = [re.compile(p, re.I) for p in (
    r"\b(?:passageir[oa]|cliente)\s+(?:se chama\s+|chamad[oa]\s+|é\s+o\s+|é\s+a\s+|d[oa]\s+)?" + _N,
    r"\b(?:se chama|chamad[oa]|o nome del[ea] é|nome dela é|nome dele é)\s+" + _N,
    r"\b(?:pegar|buscar|levar|deixar|esperar|pegando|buscando|levando|deixei|peguei|busquei|levei)\s+"
    r"(?:o|a|a dona|o seu|o senhor|a senhora|seu|dona)\s+" + _N,
    r"\b(?:cancela|cancele|espera|aguarda|calma|valeu|obrigad[oa])[,!]?\s+" + _N,
    r"\b(?:o|a|seu|dona)\s+" + _N + r"\s+(?:entrou|desceu|embarcou|desembarcou|chegou|saiu|cancelou|mandou|pediu)\b",
)]
VOCATIVO_NOME = re.compile(r"(?:^|[\s,.!?])[ôÔ]h?,?\s+" + _N)        # "Ô Renan" (o "ó" de "olha" não conta)
NOMES_COMUNS = set(norm(
    "ze ju lu bia gabi rafa nanda dani mari ninha tonho chico maria jose ana joao antonio francisco carlos paulo pedro lucas luiz marcos luis gabriel rafael daniel marcelo "
    "bruno eduardo felipe raimundo rodrigo manoel mateus andre fernando fabio leonardo gustavo guilherme leandro tiago "
    "anderson ricardo marcio jorge sebastiao alexandre roberto edson diego vitor sergio claudio matheus thiago geraldo "
    "adriano luciano julio renato alex vinicius rogerio samuel ronaldo mario flavio douglas igor davi manuel jeferson "
    "cicero victor miguel robson mauricio danilo henrique caio reginaldo joaquim benedito gilberto marco alan nelson "
    "cristiano elias wellington severino david wagner raul jonas renan murilo arthur artur heitor enzo bernardo lorenzo "
    "theo nicolas samuel benicio joaquim otavio emanuel yuri kaique kaua ruan wesley washington ailton everton erick "
    "breno junior cleber valdir valter wilson nilton milton hugo otavio silvio luan italo jonathan jean nathan "
    "antonia adriana juliana marcia fernanda patricia aline sandra camila amanda bruna jessica leticia julia luciana "
    "vanessa mariana gabriela vera vitoria larissa claudia beatriz rita luana sonia renata eliane josefa simone natalia "
    "cristiane carla debora rosangela jaqueline rosana daniela aparecida marlene terezinha raimunda andreia fabiana "
    "lucia raquel angela rafaela joana luzia elaine daiane regina carolina tatiana sara isabela silvia priscila thais "
    "alice laura helena valentina sophia sofia manuela isadora lara giovanna giovana lorena livia cecilia heloisa "
    "yasmin emanuelly melissa nicole lavinia esther ester rebeca agatha catarina eduarda milena kelly karina keila "
    "michele michelle viviane solange tania vania marta edna neide celia ines irene ivone joice kátia katia lais "
    "leila lilian lidiane monica nadia paula pamela rose roseli roberta rosa sueli tereza valeria vilma zilda "
    "denise eliana flavia gisele ingrid jacqueline jussara luciene marisa noemi odete priscilla quiteria samara "
    "sabrina selma silvana sirlene suelen tamires taina talita tatiane vivian anna bianca caroline elisa"
).split()) - set(norm("vitoria rosa clara graça gloria luz paz cecilia esther").split())   # também são palavras comuns
NAO_NOME = set(norm("Deus Uber Black Comfort Waze Google Maps São Paulo Brasil Jesus Pai Senhor Você Vocês Mano "
                    "Rapaziada Galera Corrida Viagem Gente Moça Moço Amigo Amiga Mãe Filho Filha Tio Tia Esse Essa "
                    "Isso Aqui Lá Ali Hoje Agora Mesmo Outra Outro Primeira Segunda Volta Rua Avenida "
                    "Janeiro Fevereiro Março Abril Maio Junho Julho Agosto Setembro Outubro Novembro Dezembro").split())
LIMITE_PROB = 0.25       # palavra abaixo disso (e com 4+ letras) é "duvidosa": vira ••• na legenda; o áudio fica
COMUNS_CURTAS = set(norm("tá ta é e né ne aí ai eu a o os as de do da dos das que pra pro pro mano cara isso esse essa "
                         "ele ela eles elas não nao sim vai vou foi tem tô to um uma no na nos nas em com se mas ou já "
                         "lá aqui ali só meu minha seu sua nós gente você vocês cê ó olha então tipo bom bem mais muito "
                         "agora hoje assim ainda nada tudo vamos bora como para está estão estou estamos pode deixa "
                         "fazer faz tinha ter ser onde quando porque depois antes aquele aquela isto").split())
MARGEM_BIP = 0.25        # s em volta das palavras bipadas


def _frases_liberadas(cfg: dict) -> list:
    """Nomes liberados do canal como listas de palavras ("Ana Paula" → ["ana", "paula"])."""
    out = []
    for c in cfg.get("canais") or []:
        if isinstance(c, dict) and c.get("id") == cfg.get("canal"):
            out += [norm(n).split() for n in c.get("nomes_liberados") or [] if isinstance(n, str) and norm(n)]
    return out


def _dentro_de_liberada(P: list, w, liberadas: list) -> bool:
    """A palavra w faz parte de uma ocorrência de um nome liberado de várias palavras ("Ana Paula", "dona Cida")?"""
    if not liberadas:
        return False
    try:
        k = next(i for i, x in enumerate(P) if x is w)
    except StopIteration:
        return False
    toks = [norm(x[2]) for x in P[max(0, k - 4):k + 5]]
    pos = min(k, 4)
    for frase in liberadas:
        n = len(frase)
        for ini in range(max(0, pos - n + 1), pos + 1):
            if toks[ini:ini + n] == frase:
                return True
    return False


def _excluidos_nome(cfg: dict) -> set:
    """O que nunca é tratado como nome de terceiro: lugares, hotwords do canal, o próprio canal/criador."""
    hw = ((cfg.get("hotwords") or {}) if isinstance(cfg.get("hotwords"), dict) else {}).get(cfg.get("canal") or "", "")
    proprios = [cfg.get("canal") or "", cfg.get("nome_canal") or ""] + [str(c.get("nome", "")) for c in
                                                                       cfg.get("canais") or [] if isinstance(c, dict)
                                                                       and c.get("id") == cfg.get("canal")]
    out = NAO_NOME | {norm(x) for x in textos.LUGARES} | {norm(x) for x in re.split(r"[,;\n]+", str(hw))}
    for c in cfg.get("canais") or []:            # "Liberar sempre este nome neste canal"
        if isinstance(c, dict) and c.get("id") == cfg.get("canal"):
            out |= {norm(n) for n in c.get("nomes_liberados") or [] if isinstance(n, str) and len(norm(n).split()) == 1}
    for p in proprios:
        out |= {t for t in norm(re.sub(r"\(.*?\)", "", p)).split() if len(t) >= 3}
    return out - {""}


def _nomes_terceiros(v: dict, cfg: dict) -> set:
    """Nomes de terceiros ditos no vídeo (normalizados). O nome dito com contexto (pegar a X, X entrou, cancela X,
    Ô X, se chama X) vale se tiver maiúscula ou for um nome comum; um nome comum com maiúscula no meio da frase,
    mesmo sem contexto, também vale (na dúvida, bipa)."""
    tr = v["transcricao"]
    pal = tr.get("palavras") or []
    texto = " ".join(str(w[2]) for w in pal)
    excl = _excluidos_nome(cfg)

    def vale(nome: str) -> bool:
        n = norm(nome)
        if len(n) < 3 and n not in NOMES_COMUNS:
            return False                   # 2 letras só se for apelido conhecido ("Zé")
        return n not in excl and (nome[:1].isupper() or n in NOMES_COMUNS)

    nomes = set()
    for k, p in enumerate(NOME_CTX + [VOCATIVO_NOME]):
        for m in p.finditer(texto):
            # "valeu, Renan" / "cancela, Renan": aqui o nome tem de ser um nome comum ("Valeu. Troquei ideia" não é)
            if vale(m.group(1)) and (p is not NOME_CTX[3] or norm(m.group(1)) in NOMES_COMUNS):
                nomes.add(norm(m.group(1)))
    inicios = _inicios_segmento(tr)
    for k, w in enumerate(pal):                     # nome comum com maiúscula no meio da frase
        bruto = re.sub(r"[^\wÀ-ú]", "", str(w[2]))
        n = norm(bruto)
        if n in NOMES_COMUNS and n not in excl and bruto[:1].isupper() and k not in inicios \
                and k > 0 and not fim_de_frase(pal[k - 1][2]):
            nomes.add(n)
    return nomes


def _bloco_legenda(P: list, w: list, cfg: dict) -> int:
    """Índice aproximado do bloco de legenda da palavra: grupos de `max_palavras` palavras (Estilo › Legenda),
    recomeçando a cada pausa de 0,6 s (é como a legenda palavra a palavra quebra)."""
    try:
        from . import config
        n = int(config.aparencia(cfg)["legenda"].get("max_palavras", 3)) or 3
    except Exception:  # noqa: BLE001
        n = 3
    bloco, cont = 0, 0
    for k, x in enumerate(P):
        if k and x[0] - P[k - 1][1] >= 0.6:
            bloco, cont = bloco + 1, 0
        elif cont >= n:
            bloco, cont = bloco + 1, 0
        if x is w:
            return bloco
        cont += 1
    return bloco


def _vocabulario(por_id: dict) -> set:
    """Palavras que a pessoa repete no lote (2+ vezes, com probabilidade média >= 0,5): são o jeito dela falar
    ("roletar", "moiado"), não erro do Whisper. Nunca são duvidosas."""
    chave = tuple(sorted((str(v.get("caminho") or k), str((v.get("transcricao") or {}).get("_chave") or ""),
                          len((v.get("transcricao") or {}).get("palavras") or []),
                          id(v.get("transcricao"))) for k, v in por_id.items()))   # nunca mistura lotes
    cache = _vocabulario.__dict__.setdefault("cache", {})
    if chave in cache:
        return cache[chave]
    cont: dict = {}
    for v in por_id.values():
        for w in (v.get("transcricao") or {}).get("palavras") or []:
            n = norm(w[2])
            if len(n) >= 4:
                a = cont.setdefault(n, [0, 0.0])
                a[0] += 1
                a[1] += float(w[3]) if len(w) > 3 else 1.0
    vocab = {n for n, (k, soma) in cont.items() if k >= 2 and soma / k >= 0.5}
    if len(cache) > 8:
        cache.clear()
    cache[chave] = vocab
    return vocab


def _duvidosa(w, cfg: dict, vocab: set) -> bool:
    """Palavra duvidosa do Whisper (legendas.palavra_duvidosa), decidida na SELEÇÃO para aparecer na revisão. Nunca
    duvidosa: hotword e "jeito de falar" do canal (a própria função já protege), vocabulário que a pessoa repete
    no lote e palavrão (com ou sem o wordfreq instalado, o palavrão nunca some calado: ele é censurado, não
    escondido)."""
    try:
        n = norm(w[2])
        if n in vocab or PALAVRAO.search(str(w[2])) or n in {norm(k) for k in (cfg.get("censura") or {})}:
            return False
        from . import legendas
        return bool(legendas.palavra_duvidosa(w, cfg))
    except Exception:  # noqa: BLE001
        return False


def _ocultar(c: dict, por_id: dict, cfg: dict) -> None:
    """Campo `ocultar` do corte: tudo o que o render tem de bipar ou tirar/mascarar na legenda (lista também para a
    revisão mostrar). Item: {video, inicio, fim, motivo, acao, texto[, prob]} no tempo do vídeo original.
    acao "bipar": silencia/bipa o áudio e põe ••• na legenda (endereço, telefone, CPF, placa, CEP, nome de terceiro);
    acao "mascarar": ••• na legenda, áudio normal (palavra duvidosa do Whisper, prob < 0,5);
    acao "sem_legenda": o áudio fica, mas a palavra nunca aparece na legenda (voz do GPS/app, oração, cortesia ou palavra duvidosa do Whisper
    por baixo da fala)."""
    from . import privacidade
    itens = []
    vocab = _vocabulario(por_id)
    for t in c.get("trechos", []):
        v = por_id.get(t["video"])
        if not v:
            continue
        P = v["transcricao"].get("palavras") or []
        a, b = float(t["inicio"]), float(t["fim"])
        dur_v = float(v["transcricao"].get("duracao") or 0) or max([b] + [float(w[1]) for w in P])

        def margem(x, y):            # ±MARGEM_BIP, sem sair do vídeo
            return round(max(0.0, x - MARGEM_BIP), 2), round(min(dur_v, y + MARGEM_BIP), 2)
        dentro = [w for w in P if w[1] > a and w[0] < b]
        for x, y, tipo in privacidade.trechos_sensiveis(P):
            if y > a and x < b:
                x0, y0 = margem(x, y)
                itens.append({"video": t["video"], "inicio": x0, "fim": y0,
                              "motivo": tipo, "acao": "bipar",
                              "texto": " ".join(str(w[2]) for w in P if w[0] >= x - 0.01 and w[1] <= y + 0.01)})
        # cena encenada (opção do lote): os "personagens" são conhecidos e o nome não é bipado. Endereço, telefone,
        # CPF e placa continuam sempre bipados (vêm de privacidade.trechos_sensiveis, acima)
        # cena encenada ou canal que não esconde nomes (ex.: podcast, o nome do convidado): só endereço e telefone
        nomes = set() if cfg.get("cenas_encenadas") or cfg.get("ocultar_nomes") is False else _nomes_terceiros(v, cfg)
        fs = _fs_video(v)
        liberadas = _frases_liberadas(cfg)
        bipe_palavrao = bool(cfg.get("bipe_palavrao"))
        for w in dentro:
            nw = norm(w[2])
            if bipe_palavrao:              # 1.4.1: palavrão com bipe (opção do canal; a legenda mostra C*RALHO)
                from .narracao import e_palavrao
                if e_palavrao(str(w[2]), cfg):
                    itens.append({"video": t["video"], "inicio": round(max(0.0, w[0] - 0.04), 2),
                                  "fim": round(w[1] + 0.04, 2), "motivo": "palavrao", "acao": "bipar",
                                  "texto": str(w[2])})
                    continue
            if nomes and nw in nomes and not _dentro_de_liberada(P, w, liberadas):
                x0, y0 = margem(w[0], w[1])
                itens.append({"video": t["video"], "inicio": x0, "fim": y0,
                              "motivo": "nome", "acao": "bipar", "texto": str(w[2])})
                continue
            meio = (w[0] + w[1]) / 2
            fr = next((f for f in fs if f["ini"] - 0.05 <= meio <= f["fim"] + 0.05), None)
            if (fr is not None and _fora(fr)) or (PROIBIDAS_NEUTRO if v.get("_neutro") else PROIBIDAS_LEGENDA).match(nw):
                itens.append({"video": t["video"], "inicio": round(w[0], 2), "fim": round(w[1], 2),
                              "motivo": (fr["lixo"] if fr is not None and fr.get("lixo") else "gps"), "acao": "sem_legenda",
                              "texto": str(w[2])})
                continue
            if len(w) > 3 and float(w[3]) < LIMITE_PROB and len(re.sub(r"[^a-z]", "", nw)) >= 4 \
                    and nw not in COMUNS_CURTAS and nw not in vocab:
                itens.append({"video": t["video"], "inicio": round(w[0], 2), "fim": round(w[1], 2),
                              "motivo": "baixa_confianca", "acao": "mascarar", "texto": str(w[2]),
                              "prob": round(float(w[3]), 2), "_bloco": _bloco_legenda(P, w, cfg)})
                continue
            if _duvidosa(w, cfg, vocab):
                # o Whisper não tem certeza ("ruchada"): fora da legenda (o áudio fica), e a revisão mostra e libera
                itens.append({"video": t["video"], "inicio": round(w[0], 2), "fim": round(w[1], 2),
                              "motivo": "palavra_duvidosa", "acao": "sem_legenda", "texto": str(w[2]),
                              "prob": round(float(w[3]), 2) if len(w) > 3 else None})
    # no máximo 1 ••• por bloco de legenda: com mais de 2, tira a máscara das mais prováveis
    blocos: dict = {}
    for x in itens:
        if x.get("acao") == "mascarar":
            blocos.setdefault((x["video"], x["_bloco"]), []).append(x)
    for grupo in blocos.values():
        if len(grupo) > 2:
            for x in sorted(grupo, key=lambda x: x["prob"])[1:]:
                itens.remove(x)
    for x in itens:
        x.pop("_bloco", None)
    # 1.6.2 (E1): bipe posto à mão na aba "Legenda" (palavrão escrito numa troca) fica, mesmo refazendo a lista
    for x in c.get("ocultar") or []:
        if isinstance(x, dict) and x.get("manual") and isinstance(x.get("video"), str) \
                and any(t.get("video") == x["video"] for t in c.get("trechos", [])):
            try:
                itens.append({**x, "inicio": float(x["inicio"]), "fim": float(x["fim"])})
            except (KeyError, TypeError, ValueError):
                continue
    itens.sort(key=lambda x: (x["video"], x["inicio"]))
    vistos, out = set(), []
    for x in itens:
        chave = (x["video"], x["inicio"], x["acao"])
        if chave not in vistos:
            vistos.add(chave)
            out.append(x)
    c["ocultar"] = out


def _abrir_com(c: dict, por_id: dict) -> None:
    """Sugestão de cold open (`abrir_com`): se a frase mais forte do corte está depois dos 5 s, um trecho de 1,2 a
    3,5 s dela (frase completa ou até a vírgula/pergunta) para mostrar no começo. Não usa o desfecho de surpresa
    (número/resultado no último terço). Fica DESLIGADO por padrão (`abrir_com_ligado: false`)."""
    c["abrir_com"] = None
    c.setdefault("abrir_com_ligado", False)
    if c.get("arco_do_dia"):            # o arco conta o dia em ordem: abrir com o fim quebraria a história
        return
    acc, melhor = 0.0, None
    total = sum(float(t["fim"]) - float(t["inicio"]) for t in c.get("trechos", []))
    for t in c.get("trechos", []):
        v = por_id.get(t["video"])
        if not v:
            acc += float(t["fim"]) - float(t["inicio"])
            continue
        P = v["transcricao"].get("palavras") or []
        for f in _fs_video(v):
            if _fora(f) or f["ini"] < float(t["inicio"]) or f["fim"] > float(t["fim"]) + 0.3:
                continue
            tc = acc + f["ini"] - float(t["inicio"])
            if tc < 5.0:
                continue
            revela = bool(f["lex"].get("numero") or f["lex"].get("resultado")) and tc > total * 0.66
            if revela or tc > total * 0.8:          # não entrega o desfecho
                continue
            forca = f["pos"] - f["neg"] + 1.5 * max(f.get("energia", 0), 0) + (3 if G_SURPRESA.search(f["texto"]) else 0) \
                + (1 if re.search(r"[!?]", f["texto"]) else 0)
            # pedaço de 1,2-3,5 s: a frase inteira, ou até a primeira vírgula/pergunta/exclamação
            ws = P[f["w0"]:f["w1"] + 1]
            fim_k = None
            for k, w in enumerate(ws):
                d = pausas._fim_real(w) - ws[0][0]
                if d > 3.5:
                    break
                if d >= 1.2 and (k == len(ws) - 1 or str(w[2]).rstrip().endswith((",", "?", "!", "."))):
                    fim_k = k
                    if k == len(ws) - 1 or fim_de_frase(w[2]):
                        break
            if fim_k is None:
                continue
            if melhor is None or forca > melhor[0]:
                melhor = (forca, {"video": t["video"], "inicio": round(ws[0][0] - 0.12, 2),
                                  "fim": round(pausas._fim_real(ws[fim_k]) + 0.25, 2),
                                  "texto": " ".join(str(w[2]) for w in ws[:fim_k + 1]), "t_no_corte": round(tc, 1)})
        acc += float(t["fim"]) - float(t["inicio"])
    abertura = 0.0
    t0 = (c.get("trechos") or [{}])[0]
    v0 = por_id.get(t0.get("video"))
    if v0:
        prim = [f for f in _fs_video(v0) if not _fora(f) and float(t0["inicio"]) - 0.2 <= f["ini"] < float(t0["inicio"]) + 3]
        if prim:
            f = prim[0]
            abertura = f["pos"] - f["neg"] + 1.5 * max(f.get("energia", 0), 0) + (3 if G_SURPRESA.search(f["texto"]) else 0)
    if melhor and melhor[0] >= 4.0 and melhor[0] >= abertura + 2.0:
        c["abrir_com"] = dict(melhor[1], motivo="Frase mais forte do corte aparece depois dos 5 s")


ENCERRAMENTO_VIDEO = re.compile(r"esse foi o v[íi]deo|deixa (seu|o) like|se inscreve|at[ée] o pr[óo]ximo v[íi]deo|"
                                r"\btamo junto\b|ativa o sininho|\bfortalecida\b", re.I)
MULETA_FRASE = re.compile(r"^(e |então |bom,? )?(vamos que vamos|bora que bora|bora|vamos|é isso( aí)?|t[áa] ligado|entendeu|"
                          r"beleza|enfim|então é isso|vambora|vamo)[\s.!?,]*$", re.I)


def _palavras_trecho(v: dict, t: dict) -> list:
    return [w for w in v["transcricao"].get("palavras") or [] if float(t["inicio"]) - 0.05 <= w[0] < float(t["fim"])]


def _fim_completo(c: dict, por_id: dict, cfg: dict) -> None:
    """O corte termina numa frase completa e forte:
    1) pedaço final que é só muleta ("Vamos que vamos.") sai;
    2) fim em conectivo ou com a fala seguindo colada ("…atravessar a cidade | com uma corrida ruim") recua para a
       última frase fechada do trecho ("…com o dinâmico a milhão, entendeu?");
    3) rabo fraco: orações finais sem nenhum sinal ("mano, está um frio, e vamos que vamos") e frases de transição
       depois do clímax ("Bom, mas vamos aí. Eu vou dar uma…") saem, fechando na frase forte.
    Nunca deixa o longo abaixo do mínimo nem o curto abaixo de CURTO_MIN s líquidos: se o fim limpo não couber, tenta
    estender até a próxima frase completa; se nem assim, o corte é rebaixado (vai para a reserva)."""
    trs = c.get("trechos") or []
    minimo = float(cfg.get("duracao_longa_min", 66)) if c.get("longo") else CURTO_MIN
    total = sum(float(t["fim"]) - float(t["inicio"]) for t in trs)
    liq0 = _net(c, por_id, cfg)
    razao = (liq0 / total) if liq0 and total else 1.0          # líquido / bruto (as pausas saem depois)

    def recuar_inicio(precisa_bruto: float) -> bool:
        """Ganha tempo no COMEÇO (frase/oração completa anterior, até 6 s, nunca GPS, muleta ou encerramento) para o
        fim limpo caber no mínimo."""
        nonlocal total
        t0 = trs[0]
        v0 = por_id.get(t0["video"])
        if not v0 or c.get("arco_do_dia") or c.get("_recuou"):
            return False                   # no máximo um recuo por corte
        if any("gancho" in a for a in c.get("ajustes_inicio") or []):
            return False                   # nunca antes da frase-gancho que o começo escolheu
        P0 = v0["transcricao"]["palavras"]
        a0 = float(t0["inicio"])
        if "_ini_seg" not in v0:
            v0["_ini_seg"] = _inicios_segmento(v0["transcricao"])
        idx = [k for k, w in enumerate(P0) if a0 - 6.0 <= w[0] < a0 - 0.3]
        for k in reversed(idx):
            w = P0[k]
            ant = P0[k - 1] if k > 0 else None
            # começo de frase de verdade: começo de segmento com maiúscula ou depois de pontuação (pausa sozinha
            # engana: o Whisper às vezes estica as palavras)
            inicio_frase = ant is None or str(ant[2]).rstrip()[-1:] in ",.!?" or \
                (k in v0["_ini_seg"] and str(w[2])[:1].isupper())
            if not inicio_frase:
                continue
            fr = next((f for f in _fs_video(v0) if f["ini"] - 0.05 <= w[0] <= f["fim"]), None)
            if fr is not None and (_fora(fr) or MULETA_FRASE.match(fr["texto"]) or ENCERRAMENTO_VIDEO.search(fr["texto"])):
                return False
            if a0 - w[0] >= precisa_bruto:
                t0["inicio"] = round(w[0] - 0.12, 2)
                c["_recuou"] = True
                total += a0 - float(t0["inicio"])
                c.setdefault("ajustes_inicio", []).append("começa uma frase antes para caber o fim limpo")
                return True
        return False

    def pode_tirar(seg):
        if (total - seg) * razao >= minimo:
            return True
        if c.get("longo"):
            return False
        return recuar_inicio(minimo / max(razao, 0.5) - (total - seg) + 0.5)
    while len(trs) > 1:                                   # (1)
        t = trs[-1]
        v = por_id.get(t["video"])
        txt = " ".join(str(w[2]) for w in _palavras_trecho(v, t)) if v else ""
        if v and MULETA_FRASE.match(txt.strip()):
            if pode_tirar(float(t["fim"]) - float(t["inicio"])):
                total -= float(t["fim"]) - float(t["inicio"])
                trs.pop()
                c.setdefault("ajustes_inicio", []).append("sem muleta solta no fim")
                continue
            c["_rebaixar"] = "termina numa muleta solta e sem ela ficaria curto demais"
        break
    t = trs[-1] if trs else None
    v = por_id.get(t["video"]) if t else None
    if not v:
        return
    P = v["transcricao"]["palavras"]
    fs = [f for f in _fs_video(v) if f["ini"] >= float(t["inicio"]) - 0.1 and f["ini"] < float(t["fim"]) - 0.1]
    if not fs:
        return
    todas = _fs_video(v)

    def fim_em(k_palavra):
        prox = P[k_palavra + 1][0] - 0.08 if k_palavra + 1 < len(P) else float(v["transcricao"].get("duracao") or 9e9)
        return round(min(pausas._fim_real(P[k_palavra]) + 0.5, prox), 2)

    ult = fs[-1]
    k_ult = todas.index(ult) if ult in todas else -1
    seguinte = todas[k_ult + 1] if 0 <= k_ult < len(todas) - 1 else None
    colada = seguinte is not None and seguinte["ini"] - ult["fim"] < 0.3 and not fim_de_frase(ult["texto"])
    pendurada = bool(FINAL_FRACO.search(ult["texto"].rstrip(".…"))) or ult["texto"].rstrip().endswith(("...", "…")) \
        or (ult["n"] <= 3 and not fim_de_frase(ult["texto"]) and not G_SURPRESA.search(ult["texto"])
            and not re.search(r"[!?]", ult["texto"]))            # fragmento solto no fim ("Fazer essa")
    if (colada or pendurada) and not c.get("longo"):
        # o fim limpo não cabe no mínimo? estende até a próxima frase completa (sem silêncio nem muleta)
        alvos_cabem = [f for f in fs[:-1] if (fim_de_frase(f["texto"]) or f["n"] >= 4) and pode_tirar(
            float(t["fim"]) - fim_em(f["w1"]))]
        if not alvos_cabem and 0 <= k_ult:
            extra = 0.0
            for f in todas[k_ult + 1:k_ult + 5]:
                if _fora(f) or f["ini"] - todas[todas.index(f) - 1]["fim"] > 1.5 or MULETA_FRASE.match(f["texto"]):
                    break
                extra = f["fim"] - ult["fim"]
                if extra > 12:
                    break
                k_f = todas.index(f)
                seg_f = todas[k_f + 1] if k_f + 1 < len(todas) else None
                if seg_f is not None and _fora(seg_f) and seg_f["ini"] - f["fim"] < 0.3:
                    break                      # encostada na voz do GPS: o fim da frase fica por baixo dela
                if fim_de_frase(f["texto"]) or (f["n"] >= 4 and not FINAL_FRACO.search(f["texto"].rstrip(".…"))):
                    t["fim"] = fim_em(f["w1"])
                    c.setdefault("ajustes_inicio", []).append("estende até a frase completa")
                    return
            c["_rebaixar"] = "termina no meio da ideia e não dá para fechar a frase sem ficar curto"
    if (colada or pendurada) and len(fs) >= 2:            # (2)
        # frase fechada; sem pontuação (Whisper às vezes não põe), frase longa que não termina pendurada
        alvos = [f for f in fs[:-1] if fim_de_frase(f["texto"]) or
                 (f["n"] >= 4 and not FINAL_FRACO.search(f["texto"].rstrip(".…")) and not _colada(todas, todas.index(f) + 1)
                  if f in todas and todas.index(f) + 1 < len(todas) else False)]
        for f in reversed(alvos):                     # a mais tardia que ainda deixa o corte com duração
            novo = fim_em(f["w1"])
            if novo > float(t["inicio"]) + 3 and pode_tirar(float(t["fim"]) - novo):
                total -= float(t["fim"]) - novo
                t["fim"] = novo
                c.setdefault("ajustes_inicio", []).append("fecha na última frase completa")
                break
        fs = [f for f in fs if f["fim"] <= float(t["fim"]) + 0.1]
    if not fs:
        return
    # (2b) encerramento do vídeo no fim ("tamo junto, até o próximo vídeo, e é nóis"): fecha antes dele
    enc = [n for n, f in enumerate(fs) if ENCERRAMENTO_VIDEO.search(f["texto"])]
    if enc and enc[0] > 0:
        novo = fim_em(fs[enc[0] - 1]["w1"])
        if novo > float(t["inicio"]) + 3 and pode_tirar(float(t["fim"]) - novo):
            total -= float(t["fim"]) - novo
            t["fim"] = novo
            fs = fs[:enc[0]]
            c.setdefault("ajustes_inicio", []).append("sem o encerramento do vídeo no fim")
        elif not (novo > float(t["inicio"]) + 3 and float(t["fim"]) == novo):
            c.setdefault("_rebaixar", "termina no encerramento do vídeo e sem ele ficaria curto demais")
    # (3a) frases de transição depois do clímax (até 6 s no fim)
    fortes = [f for f in fs if G_SURPRESA.search(f["texto"]) or re.search(r"[!?]", f["texto"]) or f["pos"] >= 2.5]
    if fortes and fortes[-1] is not fs[-1]:
        resto = fs[fs.index(fortes[-1]) + 1:]
        if resto and resto[-1]["fim"] - resto[0]["ini"] <= 6.5 and all(f["pos"] < 1.0 and not re.search(r"[!?]", f["texto"])
                                                                       for f in resto):
            novo = fim_em(fortes[-1]["w1"])
            if pode_tirar(float(t["fim"]) - novo):
                total -= float(t["fim"]) - novo
                t["fim"] = novo
                c.setdefault("ajustes_inicio", []).append("fecha na frase forte")
                fs = fs[:fs.index(fortes[-1]) + 1]
    # (3b) orações finais sem sinal na última frase ("…da realidade, mano, está um frio, e vamos que vamos.")
    f = fs[-1]
    ws = list(range(f["w0"], min(f["w1"], len(P) - 1) + 1))
    cortes_virgula = [k for k in ws[:-1] if str(P[k][2]).rstrip().endswith(",")]
    corte = None
    for k in reversed(cortes_virgula):
        rabo = " ".join(str(P[x][2]) for x in range(k + 1, ws[-1] + 1))
        if len(rabo.split()) <= 8 and not _lex(rabo, LEX).get("surpresa") and _pontos_lex(_lex(rabo, LEX), LEX) == 0 \
                and not re.search(r"[!?]", rabo):
            corte = k
        else:
            break
    if corte is not None and corte > f["w0"]:
        novo = fim_em(corte)
        if novo < float(t["fim"]) - 0.3:
            if pode_tirar(float(t["fim"]) - novo):
                t["fim"] = novo
                c.setdefault("ajustes_inicio", []).append("sem o rabo fraco no fim")
            elif MULETA_FRASE.search(" ".join(str(P[x][2]) for x in range(corte + 1, ws[-1] + 1)).split(",")[-1].strip()):
                c.setdefault("_rebaixar", "termina num rabo de muleta e sem ele ficaria curto demais")


CURTO_MIN = 14.0          # s líquidos (depois das pausas): curto nunca fica abaixo disso nos acabamentos


def _net(c: dict, por_id: dict, cfg: dict) -> float:
    """Duração líquida estimada do corte (depois de tirar as pausas), como na seleção."""
    pmax = float(cfg.get("pausa_max_cortes", 0.6))
    total = 0.0
    for t in c.get("trechos") or []:
        v = por_id.get(t["video"])
        try:
            total += _liquida(v, [t], pmax) if v and v.get("transcricao", {}).get("palavras") else \
                float(t["fim"]) - float(t["inicio"])
        except Exception:  # noqa: BLE001
            total += float(t["fim"]) - float(t["inicio"])
    return total


PROMESSA_MOSTRAR = re.compile(r"chegando l[áa] eu mostro|eu (te |vos )?mostro|depois eu (mostro|conto|falo)|"
                              r"vou trazer o resultado|vou (te |vos )?mostrar", re.I)


PALAVRAO = re.compile(r"\b(p\*?rra|porra|c\*?ralho|caralho|puta|merda|foda|fdp|cacete)\b", re.I)


def _sem_palavrao_no_fim(c: dict, por_id: dict) -> None:
    """O corte não termina em palavrão solto ("Porra menor!", "Vambora, porra!"): a frase curta (até 3 palavras)
    com palavrão no fim sai, e o corte fecha na frase anterior."""
    if not c.get("trechos"):
        return
    t = c["trechos"][-1]
    v = por_id.get(t["video"])
    if not v:
        return
    fs = [f for f in _fs_video(v) if f["ini"] >= float(t["inicio"]) - 0.05 and f["ini"] < float(t["fim"])]
    tirou = False
    while len(fs) >= 2 and fs[-1]["n"] <= 3 and PALAVRAO.search(fs[-1]["texto"]):
        fs.pop()
        tirou = True
    if tirou:
        P = v["transcricao"]["palavras"]
        prox = fs[-1]["w1"] + 1
        fim = fs[-1]["fim"] + 0.5
        if prox < len(P):
            fim = min(fim, P[prox][0] - 0.08)
        if fim - float(t["inicio"]) >= 1.0:
            t["fim"] = round(fim, 2)
            c.setdefault("ajustes_inicio", []).append("sem palavrão solto no fim")


def _refazer_selos(c: dict) -> None:
    """Depois do ajuste fino e da poda os trechos mudam: cada selo volta a apontar para o 1º trecho do seu vídeo
    a partir do seu tempo (`trecho` = índice, `t` = início desse trecho na soma bruta dos trechos)."""
    if not c.get("selos"):
        return
    acc, inicios = 0.0, []
    for t in c["trechos"]:
        inicios.append(acc)
        acc += float(t["fim"]) - float(t["inicio"])
    novos = []
    for s in c["selos"]:
        k = next((i for i, t in enumerate(c["trechos"]) if t["video"] == s["video"]
                  and float(t["fim"]) > float(s["inicio"]) + 0.5), None)
        if k is None:
            continue
        ini = float(c["trechos"][k]["inicio"])
        novos.append(dict(s, trecho=k, t=round(inicios[k], 2), inicio=ini, tempo=ini))
    c["selos"] = novos


def _textos_do_que_ficou(c: dict, por_id: dict, outros: list) -> None:
    """1.7.4 (crítico visual): o gancho, os alternativos e a descrição sem IA são escritos ANTES do acabamento. Quando ele
    adianta o começo (ou fecha antes o fim), a frase de onde o texto saiu pode ir embora: "PAGUEI 1250 REAIS NA BATEDEIRA"
    num vídeo que não fala mais de batedeira. O que o corte ainda diz fica; o resto é refeito com as frases que ficaram.
    Só nos canais que não são de motorista (o de motorista segue igual)."""
    base = c.pop("_de_onde", None)
    if not base:
        return
    partes = list(c.get("trechos") or []) + ([c["abrir_com"]] if isinstance(c.get("abrir_com"), dict) else [])

    def ficou(f):
        dura = sum(max(0.0, min(f["fim"], float(t["fim"])) - max(f["ini"], float(t["inicio"]))) for t in partes
                   if t.get("video") == f["video"])
        return dura >= 0.8 * (f["fim"] - f["ini"])          # uma gagueira tirada do meio não conta
    frases_ = [f for f in base["frases"] if ficou(f)]
    if len(frases_) == len(base["frases"]):
        return
    fala = " ".join(str(w[2]) for t in partes for w in por_id[t["video"]]["transcricao"]["palavras"]
                    if float(t["inicio"]) - 0.05 <= w[0] < float(t["fim"]))
    ditas = set(norm(fala).split())
    novo = textos.gerar(dict(base, frases=frases_, texto=fala), tema=base["tema"])
    novas = [novo["gancho"], *novo["alternativos"], *novo.get("extras", [])]
    prontas = {norm(x) for x in textos.GANCHOS_RESERVA + textos.descricoes_reserva("", base["tema"]) + novas + [novo["descricao"]]}

    def vale(texto):
        ps = [p for p in norm(texto).split() if p not in PALAVRAS_VAZIAS]
        return norm(texto) in prontas or bool(ps) and all(p in ditas for p in ps)
    ganchos = {norm(o.get("titulo_gancho")) for o in outros if o is not c}
    descs = {norm(o.get("descricao")) for o in outros if o is not c}
    if not vale(c["titulo_gancho"]):
        c["titulo_gancho"] = next((g for g in novas if norm(g) not in ganchos), None) \
            or textos.reserva_livre({str(o.get("titulo_gancho") or "").lower() for o in outros if o is not c})
    gancho = norm(c["titulo_gancho"])
    alts = [g for g in c.get("ganchos_alternativos") or [] if vale(g)]
    c["ganchos_alternativos"] = [g for k, g in enumerate(alts + novas) if norm(g) != gancho and norm(g) not in ganchos
                                 and norm(g) not in {norm(x) for x in (alts + novas)[:k]}][:2]
    if not vale(c["descricao"]) or norm(c["descricao"]) == gancho:
        # a do molde, depois as frases completas do corte, da mais forte para a mais fraca, e só então a pergunta pronta
        opcoes, prontas_, resto = [novo["descricao"]], textos.descricoes_reserva("", base["tema"]), frases_
        for _ in frases_:
            d = textos._descricao_inteira(dict(base, frases=resto), "", base["tema"], False)
            if d in prontas_:
                break
            opcoes.append(d)
            resto = [f for f in resto if norm(f["texto"]) != norm(d)]
        opcoes = [d for d in opcoes if d not in prontas_] + prontas_
        c["descricao"] = next((d for d in opcoes if norm(d) != gancho and norm(d) not in descs), opcoes[-1])


def finalizar(cortes: list, videos: list, cfg: dict, puxar_inicio: bool = True, outros: list | None = None) -> list:
    """Depois de ajustar_as_palavras: começo do corte (gancho/rosto), poda de retakes e muletas, `ocultar` e
    `abrir_com`. Vale para os cortes da heurística e do Claude. Nunca derruba o lote (erro num corte: segue).
    `outros`: os demais cortes do lote, para nenhum texto refeito sair igual ao de outro corte."""
    por_id = {v["id"]: v for v in videos}
    for c in cortes:
        try:
            if puxar_inicio:
                _puxar_inicio(c, por_id)
            _sem_palavrao_no_fim(c, por_id)
            _fim_completo(c, por_id, cfg)
            if not c.get("trechos_antes_da_poda"):
                _podar(c, por_id, cfg)
            if not c.get("longo") and _net(c, por_id, cfg) < CURTO_MIN - 0.5:
                c.setdefault("_rebaixar", f"ficou com menos de {CURTO_MIN:.0f} s depois do acabamento")
            _ocultar(c, por_id, cfg)
            _abrir_com(c, por_id)
            _refazer_selos(c)
            _textos_do_que_ficou(c, por_id, cortes + list(outros or []))
            c.pop("_recuou", None)
            motivo_rebaixar = c.pop("_rebaixar", None)
            if motivo_rebaixar:             # vai para a reserva de verdade (separar_reservas); o próximo sobe
                c["rebaixado"] = True
                c["forca"] = max(30, int(c.get("forca", 60)) - 20)
                c.setdefault("avisos", []).append("Rebaixado para a reserva: " + motivo_rebaixar + ".")
        except Exception as e:  # noqa: BLE001
            c.pop("_de_onde", None)
            c.setdefault("avisos", []).append(f"Ajuste automático falhou: {e}")
    return cortes


# 1.7.4: título, descrição e capítulo são públicos e ficam para sempre. Na dúvida (rua com o número dito por extenso, "o
# meu telefone é…"), a frase não serve, mesmo quando a privacidade não teve certeza do dado
_RUA = r"rua|avenida|av|travessa|alameda|pra[çc]a|apartamento|apto|bloco|condom[íi]nio"
_ALGARISMO = r"(?:zero|um|dois|tr[êe]s|quatro|cinco|seis|meia|sete|oito|nove|onze)"
_PESSOAL_NO_TITULO = re.compile(
    rf"\b(?:{_RUA})\b.{{0,60}}?(?:\d|\bn[úu]mero\b)|\b(?:rodovia|estrada)\b.{{0,60}}?\bkm \d|"
    rf"\bmor(?:o|a|am|amos)\b.{{0,40}}?\b(?:{_RUA}|rodovia|estrada)\b|"
    r"\bendere[çc]o\b|\bcep\b|\b(?:meu|minha) (?:telefone|celular|whats\w*|zap|n[úu]mero|cpf|rg|pix|senha|placa)\b|"
    r"\b(?:telefone|whats\w*|zap|n[úu]mero)(?: d\w+)?\s+é\s+(?:o\s+)?(?:\(?\d\d\)?(?!\d|\s?%|\s+(?:reais|mil|anos))|(?:zero|dois|tr[êe]s|"
    r"quatro|cinco|seis|sete|oito|nove|onze|vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa)\b)|"
    rf"\b(?!(?:19|20)\d\d )\d{{4}}[-. ]\d{{4}}\b|[\w.]{{2,64}}@\w|\bsenha (?:é|era|foi)\b|^\W*n[úu]mero \d+\s*,|"
    rf"\b{_ALGARISMO}\b(?:[\s,.-]{{1,3}}{_ALGARISMO}\b){{4}}|"
    rf"\bfica (?:na|no) (?:{_RUA}) (?-i:[A-ZÀ-Ý])|"
    r"\b(?:filh[oa]|net[oa]|sobrinh[oa])s?\b.{0,30}?\b(?:escola|col[ée]gio|creche)\s+(?-i:[A-ZÀ-Ý])", re.I)

# ---- nome de gente. Três respostas para cada palavra com maiúscula: é nome (a frase nunca aparece escrita), pode ser
# (a frase só aparece se não houver outra) e não é. Ver nivel_publico.
_NOME = r"([A-ZÀ-Ý][a-zà-ÿ][A-Za-zÀ-ÿ]+)"
_SOBRENOMES = (r"(?:Silva|Santos|Sou[sz]a|Oliveira|Pereira|Lima|Ferreira|Alves|Rodrigues|Gomes|Ribeiro|Martins|Carvalho|"
               r"Almeida|Lopes|Soares|Fernandes|Vieira|Barbosa|Rocha|Dias|Nunes|Marques|Machado|Mendes|Freitas|Cardoso|Ramos|"
               r"Gonçalves|Teixeira|Moreira|Correi?a|Ara[úu]jo|Nascimento|Mat+os|Moura|Cavalcant[ei]|Borges|Andrade)")
# "dona Cida", "meu primo Wanderlei", "a mãe da Jucimara", "Josicleide Ferreira": certo que é nome
_GENTE_CERTA = [re.compile(p) for p in (
    r"\b(?:[Dd]ona|[Dd]outora?|[Mm]arido|[Ee]sposa|[Nn]ora|[Gg]enro|[Pp]adrinho|[Mm]adrinha|[Cc]olega|[Cc]hefe|"
    r"[Pp]atr(?:ão|oa)|[Pp]adre|[Pp]astora?|[Pp]rofessora?|[Pp]rofe|[Ii]rm(?:ã|ão)|(?:[Aa]mig|[Pp]rim|[Tt]i|[Vv]izinh|[Nn]amorad|[Nn]oiv|[Cc]unhad|[Ss]ogr|[Ss]obrinh|"
    r"[Aa]filhad|[Ff]ilh)[oa]) " + _NOME,
    r"(?:^|[.!?,;:] |\b(?:[Aa]í|[Ee]|[Qq]ue|[Mm]as|[Qq]uando|[Oo]ntem|[Hh]oje) )[Ss]eu " + _NOME,      # "Seu Ariovaldo"
    r"\b(?:[Mm]ãe|[Pp]ai|[Ff]ilh[oa]s?|[Mm]arido|[Mm]ulher|[Nn]amorad[oa]|[Ii]rm(?:ã|ão)) d[aoe] " + _NOME,
    r"\b" + _NOME + r"(?: (?:d[aeo]s? )?[A-ZÀ-Ý][a-zà-ÿ]+)?(?= (?:d[aeo]s? )?" + _SOBRENOMES + r"\b)")]
# jeito de nome brasileiro ("Fulaneide", "Kauany", "Edinelson", "Jucimara", "Ariovaldo"): vale sem contexto nenhum
_FORMA_DE_NOME = re.compile(
    r"^(?:\w{2,}(?:[lnr]eide|cleia|cleusa|neusa|ilene|islene|arlene|uciene|islaine|[lrsc]iane|yane|ciele|iely|[aeio]ny|"
    r"[nrv]ald[ao]|[nc]ild[ao]|gildo|[aeiy]l[st]on|erson|erton|(?:[cdglnrs]i|lu|l)mara|[cmsz]iel|quiel|[fmn]ael|ndira|miro|"
    r"ssandr[ao])|\w*(?:il|ed|os|is|ci|si|de|ld)mar|[wv]anderle[iy]|s[hi]+rle[iy]|claud(?:in|ion)e[iy]|claudionor|sidne[iy]|"
    r"r[ua]dine[iy]|volne[iy]|edne[iy]|valdine[iy]|kevin|dandara|bryan|brayan|r[iy]an|gael|ravi|ma[ti]t[êe]|cida|dirce|"
    r"iracema|jurema|zuleica|ademir|moacir|jair|oswaldo|osvaldo|valmir|waldir|djalma|lourdes|f[áa]tima|genival|lindalva|"
    r"dalva|neusa|ivete|elza|vilson|kau[ãa]|cau[ãa])$", re.I)
# comuns que faltam em NOMES_COMUNS (aquela lista também decide o bipe, inclusive no canal de motorista: não mexer lá)
_MAIS_NOMES = set(norm(
    "Luiza Luisa Isabella Isabelle Bárbara Sarah Francisca Sheila Elisângela Rosimeire Rosemary Raissa Rayssa Nathalia Nathália "
    "Giulia Giulianna Rayane Stefany Stephanie Jennifer Cíntia Cynthia Maisa Mirela Marina Marilene Marlene Edilene Ivana Ivanilda "
    "Jaque Duda Tati Carol Lurdes Maicon Cleiton Clayton Jefferson Fabrício Rubens Sandro Saulo Túlio Ivan Abner Marlon Denis "
    "Denilson Vagner Wallace Welington Nando Beto Zeca Guto Toninho Marcão Paulão Carlão Zezinho Betinho").split())
_SEM_FORMA = {"natalia", "sony", "germany", "company", "harmony", "israel"}
# "Claudionei nunca pagou": com cara de verbo ("Paguei"), mas verbo não vem antes de outro verbo
_NOME_EM_EI = re.compile(r"^\W*([A-ZÀ-Ý][a-zà-ÿ]{2,}ei) (?:(?:nunca|não|já|só|também|ainda|quase|sempre) )?\w{2,}(?:ou|eu|iu)\b")
# "O Neymar", "A Dandara": pode ser gente, pode ser o assunto do vídeo (jogador, carro, personagem, aplicativo)
_VERBO_DE_ALGUEM = (r"(?:(?:nunca|não|já|só|também|ainda|quase|sempre|nem) )?(?:(?:me|te|se|nos|lhe) )?"
                    r"(?:\w{2,}(?:ou|eu|iu)|foi|é|era|tá|tava|está|estava|vai|veio|tem|tinha|fez|faz|disse|quis|quer|trouxe|sabe|"
                    r"pode|\w{3,}ava)\b")
_GENTE_TALVEZ = [re.compile(p) for p in (
    r"\b(?:[AaOo]|[Ss]eu) " + _NOME,
    r"^\W*" + _NOME + r"(?= e [A-ZÀ-Ý][a-zà-ÿ]{2})",          # "Tainara e Uélinton pediram desculpa"
    r"\b(?:[Oo]ntem|[Hh]oje|[Aa]manhã|[Aa]í|[Ee]ntão|[Dd]epois|[Qq]uando|[Qq]ue|[Ee]|[Mm]as|[Pp]orque|[Ss]e|[Aa]gora|"
    r"[Ee]nquanto) " + _NOME + r"(?= " + _VERBO_DE_ALGUEM + ")",
    r"\b(?:[Aa]nivers[áa]rio|[Cc]asa|[Cc]asamento|[Ff]esta|[Vv]ida|[Nn]ome|[Hh]ist[óo]ria) d[aoe] " + _NOME)]
# "Eu briguei com Alana", "pra Alícia", "eu vi Augusto beijando": nome sem artigo (no Nordeste é o normal)
_GENTE_SEM_ARTIGO = re.compile(
    r"\b(?:com|sem|contra|sobre|entre|pra|para|por|que|e|vi|viu|chama|chamar|chamou|chamei|chamado|chamada|falei|disse|pedi|"
    r"mandei|contei|conheci|encontrei|beijei|namorei) " + _NOME)
# "Eu fui pra Itacaré", "a passagem de ônibus pra Sobral": é para onde se vai
_RUMO = re.compile(r"\b(?:fui|foi|fomos|vou|vai|vamos|ir|indo|viaj\w+|mud(?:ei|ou|ar|amos)|passagem|voo|"
                   r"[ôo]nibus|estrada|trem|caminho|excurs[ãa]o)(?: de [^\W\d_]+)? (?:pra|para|por) $", re.I)
# "São Paulo", "Santa Catarina", "São José dos Campos": o nome aí é do lugar (ou do santo). Solto, é gente: "Paulo gastou tudo"
_LUGAR_DE_SANTO = re.compile(
    r"\b(?:[Ss][ãa]o|S\.) ?Paulo\b|\bs[ãa]o paulo\b|\bS[ÃA]O PAULO\b|\bSanto (?:André|Ant[ôo]nio|Amaro)\b|\bJoão Pessoa\b|\bBento Gonçalves\b|"
    r"\bSão (?:Jos[ée]|Lu[íi]s|Jo[ãa]o|Bernardo|Caetano|Carlos|Gonçalo|Vicente|Sebastião|Pedro|Francisco|Jorge|Miguel|Gabriel|Mateus)\b|"
    r"\bSanta (?:Catarina|Maria|Rita|Luzia|Cec[íi]lia|Teresa|Helena|Isabel|B[áa]rbara)\b")
_MARCO_GENTE = re.compile(r"\bMarco\b(?! (?:Zero|Civil))")        # "Março" (o mês) tem cedilha
# a 1ª palavra da frase sempre vem com maiúscula: só conta se alguém estiver sendo chamado ("Thor, foi você?") ou for quem
# faz a ação ("Kevin chegou"), e não for palavra comum
_GENTE_NO_COMECO = re.compile(r"^\W*" + _NOME + r"(?=,.{0,60}?\b(?:[Vv]ocê|[Cc]ê|[Tt]e|[Tt]u|[Cc]onta|[Vv]em|[Ff]ala|[Cc]alma|"
                              r"[Dd]esculpa|[Cc]omo é que)\b| " + _VERBO_DE_ALGUEM + ")")
_COMECOS_COMUNS = set(norm(
    "Ontem Hoje Amanhã Agora Aí Então Depois Antes Quando Quem Que Qual Quais Quanto Quanta Como Onde Porque Mas Ou "
    "Até Aqui Ali Lá Assim Logo Cada Todo Toda Todos Todas Muito Muita Muitos Muitas Pouco Pouca Tanto Tanta Mais "
    "Menos Um Uma Uns Umas Dois Duas Três Quatro Cinco Seis Sete Oito Nove Dez Cem Mil Primeiro Primeira Segundo "
    "Terceiro Último Última Ninguém Alguém Tudo Nada Isso Isto Aquilo Esse Essa Esses Essas Este Esta Aquele Aquela "
    "Ele Ela Eles Elas Você Vocês Nós Gente Pessoal Galera Povo Também Já Nunca Sempre Só Não Sim Nem Talvez Quase "
    "Meu Minha Meus Minhas Seu Sua Seus Suas Nosso Nossa Deus Jesus Senhor Mãe Pai Vó Vô Filho Filha Tio Tia Amor "
    "Bebê Cara Mano Velho Moço Moça Amigo Amiga Caraca Caramba Olha Beleza Pronto Pronta Certo Sério Verdade Claro "
    "Calma Total Bom Boa Bem Enfim Gol Dinheiro Comida Café Casa Carro Tempo Vida Trabalho Treino Cachorro Gato "
    "Homem Mulher Criança Menino Menina Metade Dia Noite Semana Mês Ano Coisa Parte Resultado Rapaz Salve Fala Vem "
    "Vai Espera Imagina Escuta Repara Acredita Desculpa Obrigado Obrigada Diferente Impressionante Interessante "
    "Sorte Azar Medo Saudade Chuva Sol Calor Frio").split())
_CARA_DE_VERBO = re.compile(r"(?:mos|ndo|ei|ou|eu|iu|ui|ar|er|ir|mente|ção|ções|dade)$", re.I)
# com artigo e maiúscula, mas não é gente: lugar, passeio, data, marca, time e jogo ("A Torre Eiffel", "O YouTube")
_NAO_E_GENTE = set(norm(
    "Bradesco Canva Sazon Corolla Caixa Banco "
    "Bahia Paraná Pará Ceará Piauí Acre Amapá Amazonas Amazônia Maranhão Tocantins Paraíba Rio Nordeste Norte Sul Sudeste "
    "Centro Argentina Colômbia Bolívia Venezuela Chile Peru Uruguai Paraguai México Canadá Itália França Alemanha Espanha "
    "Inglaterra Grécia Suíça Europa Ásia África América Japão China Índia Terra Lua Sol "
    "Chapada Serra Praia Lagoa Lago Ilha Pantanal Torre Cristo Ponte Museu Parque Vila Cachoeira Igreja Catedral Basílica "
    "Estádio Mercado Feira Festa Festival Shopping Hotel Pousada Restaurante Padaria Teatro Morro Pico Monte Vale Baía Cabo "
    "Porto Costa Rota Trilha Palácio Castelo Muralha Estátua Cidade Zona Santa Santo Nossa Universidade Faculdade Escola "
    "Natal Páscoa Carnaval Réveillon Copa Olimpíada Olimpíadas Mundial Brasileirão Libertadores Black Dia Ano "
    "Disney Netflix Amazon Shopee YouTube Instagram TikTok WhatsApp Facebook Twitter Google Apple Samsung Galaxy Globo "
    "Nubank Pix Spotify Uno ChatGPT Claude Windows Android PlayStation Xbox Nintendo Minecraft Fortnite Roblox Free "
    "Corinthians Palmeiras Flamengo Fluminense Botafogo Vasco Grêmio Cruzeiro Atlético Athletico Internacional Seleção "
    "Bíblia Internet Polícia Governo Senhora Mamãe Papai Vovó Vovô Israel "
    # sem artigo ("com Nutella", "pra Minas", "e Honda"): estados, capitais, países, comida, carro, loja
    "Minas Goiás Rondônia Roraima Alagoas Sergipe Pernambuco Maceió Aracaju Teresina Cuiabá Macapá Palmas "
    "Gramado Paraty Búzios Maragogi Jericoacoara Orlando Miami Paris Londres Lisboa Roma Madri Tóquio Dubai Portugal "
    "Estados Unidos Rússia Coreia Austrália Irlanda Holanda Turquia Egito Marrocos Cuba "
    "Nutella Nescau Toddy Oreo Danoninho Bombril Ninho Guaraná Coca Cola Pepsi Fanta Heineken Havaianas Tupperware "
    "Fiat Ford Chevrolet Volkswagen Honda Toyota Hyundai Renault Nissan Jeep Yamaha Suzuki Kawasaki "
    "Nike Adidas Puma Shein Mercado Livre Magalu Havan Ikea Xiaomi Motorola iPhone Telegram Twitch Excel Photoshop "
    "Enem Inglês Português Espanhol Bluetooth Wi Fi Papai Noel Halloween").split()) \
    | {w for lugar in textos.LUGARES for w in norm(lugar).split()}




def _e_nome(w: str) -> bool:
    """A palavra (com maiúscula) é nome de gente sem precisar de contexto: comum, diminutivo de um comum ("Paulinha") ou
    com jeito de nome (_FORMA_DE_NOME)."""
    n = norm(w)
    if n in NOMES_COMUNS or n in _MAIS_NOMES or (_FORMA_DE_NOME.match(w) and n not in _SEM_FORMA):
        return True
    raiz = re.sub(r"z?inh[oa]s?$", "", n)
    return raiz != n and any(raiz + fim in NOMES_COMUNS for fim in ("", "o", "a", "e"))


def _proprios_do_canal(cfg: dict) -> set:
    """As palavras que a pessoa liberou: o nome do canal, os nomes liberados e as palavras do canal (sem as listas do app)."""
    hw = ((cfg.get("hotwords") or {}) if isinstance(cfg.get("hotwords"), dict) else {}).get(cfg.get("canal") or "", "")
    nomes = [str(c.get("nome", "")) for c in cfg.get("canais") or [] if isinstance(c, dict) and c.get("id") == cfg.get("canal")]
    nomes += [str(cfg.get("canal") or ""), str(cfg.get("nome_canal") or ""), str(hw)]
    return {t for n in nomes for t in norm(_LUGAR_DE_SANTO.sub(" ", n)).split()} | {t for fr in _frases_liberadas(cfg) for t in fr}


def _liberados_no_titulo(cfg: dict) -> set:
    return _excluidos_nome(cfg) | _NAO_E_GENTE | {t for fr in _frases_liberadas(cfg) for t in fr}


def contexto_do_lote(transcricoes: list, cfg: dict) -> dict:
    """O que o lote inteiro diz sobre as palavras com maiúscula: `nomes` (gente, com certeza, em qualquer vídeo dele),
    `assuntos` (aparece em 3 frases ou mais e ninguém tratou como gente, num lote cheio de nomes: é o assunto do vídeo, como
    o Neymar num canal de futebol) e `comuns` (palavras que também apareceram em minúscula, então não são nome)."""
    livre = cfg.get("cenas_encenadas") or cfg.get("ocultar_nomes") is False
    nomes, ditos, vezes, comuns, n_falas = set(), set(), {}, set(), 0
    for tr in transcricoes:
        falas = [t for f in frases(tr, tema=None, neutro=True) for t in re.split(r"(?<=[.!?…])\s+", f["texto"])]
        if not livre:
            nomes |= _nomes_terceiros({"transcricao": tr}, cfg)
        n_falas += len(falas)
        for t in falas:
            if not livre:
                ditos |= {norm(m.group(1)) for rx in _GENTE_CERTA for m in rx.finditer(t)}
            comuns |= {norm(w) for w in re.findall(r"\b[a-zà-ÿ]{3,}\b", t)}
            for w in {norm(m.group(1)) for m in re.finditer(r"(?<=\s)" + _NOME, t)}:
                vezes[w] = vezes.get(w, 0) + 1
    nomes |= ditos - comuns - _liberados_no_titulo(cfg)          # "Pai do Céu" não proíbe a palavra "céu" no lote inteiro
    # poucos nomes diferentes: quem se repete é a pessoa da história ("a Kethlen do apartamento de cima"), não o assunto.
    # Canal de futebol, de anime ou de fofoca de famoso fala de muitos
    outros = set(vezes) - nomes - comuns - _COMECOS_COMUNS - _liberados_no_titulo(cfg)
    assuntos = {w for w, n in vezes.items() if n >= 3} - nomes if len(outros) >= max(4, 0.04 * n_falas) else set()
    return {"nomes": nomes, "comuns": comuns, "assuntos": assuntos}


def nivel_publico(texto: str, cfg: dict, lote: dict | None = None, palavrao: bool = False) -> int:
    """A frase pode virar título, gancho, descrição ou capítulo no modo sem IA (canal que não é de motorista)?
    0 = nunca: dado pessoal, a vida de outra pessoa, palavrão (a não ser com `palavrao`) e, com "Esconder nomes" ligado,
        nome de gente (os comuns, os ditos com contexto, "dona Cida", e os que têm cara de nome, "Fulaneide").
    1 = na dúvida: tem uma palavra que pode ser nome ("O Endrick", "Kevin chegou"). Só serve se não houver outra.
    2 = pode. `lote`: contexto_do_lote (quem já é nome certo no lote e o que é só o assunto dele).
    É mais desconfiada que o bipe (_nomes_terceiros), que só conhece os nomes comuns e os ditos com contexto."""
    from . import privacidade
    lote = lote or {}
    if (not palavrao and PALAVRAO.search(texto)) or _PESSOAL_NO_TITULO.search(texto) or vida_de_terceiro([texto]) \
            or privacidade.tem_contato(texto) \
            or privacidade.trechos_sensiveis([[k, k, w] for k, w in enumerate(texto.split())]):
        return 0
    if cfg.get("cenas_encenadas") or cfg.get("ocultar_nomes") is False:
        return 2
    liberados = _liberados_no_titulo(cfg)
    texto = _LUGAR_DE_SANTO.sub(lambda m: next((f("Brasília") for f in (str.lower, str.upper) if f(m.group(0)) == m.group(0)),
                                               "Brasília"), texto)
    # "paulo" e "marco" só estão na lista por causa de "São Paulo" e de "março"
    liberados = liberados - (({"paulo"} | ({"marco"} if _MARCO_GENTE.search(texto) else set())) - _proprios_do_canal(cfg))
    altas = [w for w in re.findall(r"[^\W\d_]+", texto) if w[:1].isupper()]
    certos = {norm(w) for w in altas if _e_nome(w)}
    certos |= {norm(m.group(1)) for rx in _GENTE_CERTA for m in rx.finditer(texto)}
    comeco = _GENTE_NO_COMECO.match(texto)
    primeira = norm(comeco.group(1)) if comeco else ""
    if m := _NOME_EM_EI.match(texto):
        certos.add(norm(m.group(1)))
    if certos - liberados or (lote.get("nomes") or set()) & set(norm(texto).split()):
        return 0
    livres = liberados | (lote.get("assuntos") or set())
    talvez = {norm(m.group(1)) for rx in _GENTE_TALVEZ for m in rx.finditer(texto)}
    talvez |= {norm(m.group(1)) for m in _GENTE_SEM_ARTIGO.finditer(texto)
               if not _RUMO.search(texto[max(0, m.start(1) - 40):m.start(1)])} - _COMECOS_COMUNS - (lote.get("comuns") or set())
    if primeira and primeira not in _COMECOS_COMUNS | (lote.get("comuns") or set()) and not _CARA_DE_VERBO.search(primeira) \
            and not PALAVRAO.search(primeira):
        talvez.add(primeira)
    if len(texto.split()) >= 4 and texto.islower():       # o Whisper devolveu sem maiúscula nenhuma: "claudionei nunca pagou"
        talvez |= {norm(w) for w in re.findall(r"[^\W\d_]{4,}", texto) if _e_nome(w)} - {"marco"}          # (o mês)
    if len(altas) >= 2 and all(w[:1].isupper() or w in {"da", "de", "do", "das", "dos"} for w in
                               re.findall(r"[^\W\d_]+", texto)) and not texto.isupper():
        talvez |= {norm(w) for w in altas}       # "Wanderlei Aparecido da Silva": só o nome, sozinho
    return 1 if talvez - livres else 2


def frase_publica(texto: str, cfg: dict, palavrao: bool = False) -> bool:
    """A frase pode aparecer escrita sem nenhuma dúvida (nivel_publico)."""
    return nivel_publico(texto, cfg, palavrao=palavrao) == 2


def _nivel_no_lote(videos: list, cfg: dict, palavrao: bool = False):
    """Função (vídeo, início, fim, texto) -> nivel_publico com o contexto do lote e o que a privacidade achou naquele
    momento do vídeo (o endereço pode estar partido em duas frases)."""
    from . import privacidade
    lote, sensiveis = contexto_do_lote([v["transcricao"] for v in videos], cfg), {}

    def nivel(v: dict, ini: float, fim: float, texto: str) -> int:
        if v["id"] not in sensiveis:
            sensiveis[v["id"]] = privacidade.trechos_sensiveis(v["transcricao"].get("palavras") or [])
        if any(a < fim and ini < b for a, b, _ in sensiveis[v["id"]]):
            return 0
        return nivel_publico(texto, cfg, lote, palavrao)
    return nivel


def _sentencas(f: dict, pal: list) -> list:
    """A frase comprida que o Whisper colou ("O bolo cresceu demais. Eu passei duas horas limpando. Que raiva!") nas frases
    de verdade, cada uma com a nota dela. Colada, o título atravessava o ponto e um nome numa derrubava todas."""
    if len(f["texto"]) <= textos.LIMITE_TITULO_EDICAO or f.get("w1", len(pal)) >= len(pal):
        return [f]
    pontos = [k for k in range(f["w0"], f["w1"]) if fim_de_frase(pal[k][2]) and not _ABREVIA.match(str(pal[k][2]).strip())]
    if not pontos:
        return [f]
    out, a, tab = [], f["w0"], tabela_lex(None)
    for b in pontos + [f["w1"]]:
        t = " ".join(str(pal[k][2]) for k in range(a, b + 1)).strip()
        out.append(dict(f, texto=t, ini=pal[a][0], fim=pausas._fim_real(pal[b]), w0=a, w1=b, n=b - a + 1,
                        pos=_pontos_lex(_lex(t, tab), tab, 2), neg=_pontos_lex(_lex(t, RUIM), RUIM, 2)))
        a = b + 1
    return out


def _publicaveis(frases_: list, v_de, nivel) -> list:
    """As frases que podem aparecer escritas (uma por uma, _sentencas); as que podem ter o nome de alguém vão marcadas
    ("duvida") e só entram quando não houver outra (textos). `v_de(frase)`: o vídeo dela; `nivel`: _nivel_no_lote."""
    out = []
    for f0 in frases_:
        v = v_de(f0)
        for f in _sentencas(f0, v["transcricao"].get("palavras") or []):
            n = nivel(v, f["ini"], f["fim"], f["texto"])
            if n:
                out.append(f if n == 2 else dict(f, duvida=True))
    return out


def capitulo_da_fala(falas: list, nivel) -> str:
    """nome_de_capitulo com o que pode ser público; a frase em dúvida (nível 1) só se nenhuma outra der nome. `falas`:
    segmentos ({"texto"…}) e `nivel(segmento)`."""
    niveis = [(t, nivel(dict(s, texto=t))) for s in falas for t in re.split(r"(?<=[.!?…])\s+", s["texto"].strip())]
    return nome_de_capitulo([t for t, n in niveis if n == 2]) or nome_de_capitulo([t for t, n in niveis if n == 1])


def nome_de_capitulo(falas: list, limite: int = 40) -> str:
    """Nome de capítulo tirado das primeiras frases (canal que não é de motorista): o assunto anunciado ("Como fazer um
    bolo de cenoura", "Hoje a gente vai arrumar o quarto"), senão o pedaço INTEIRO mais forte, com 3+ palavras ("A cor da
    massa já fica linda demais"), senão o começo da primeira que não é cumprimento."""
    def curto(t):
        """O nome, ou "" quando só daria para cortar deixando a ideia no ar."""
        g, corte = textos._recortar(t, limite)
        return "" if corte == "quebrada" else g.rstrip("!.,;:… ")          # nome curto de lista: sem as reticências

    tab = tabela_lex(None)
    melhor, nota, plano, comeco = "", 0.0, "", ""
    for fala in falas[:8]:
        assunto = curto(textos._titulo_do_assunto(fala).split(": a conversa")[0])
        if assunto:
            return assunto
        for k, pedaco in enumerate(re.split(r"(?<=[.?!,;…])\s+", fala.strip())):
            g = textos.limpar(pedaco, 999, neutro=True)
            if k and re.match(r"(?:de|d[aoe]s?|com|sem|por|em|n[oa]s?|pra|para|até|e|ou|nem|que)\b", pedaco, re.I):
                continue                         # pedaço depois da vírgula que não anda sozinho ("de 600 reais")
            if len(g.split()) < 3 or textos.repetida(g) or pedaco.rstrip().endswith(("...", "…")) or textos.CUMPRIMENTO.search(g) \
                    or textos.GANCHO_RUIM.search(g) or textos._FORA_EDICAO.search(g) or textos._SOLTA.match(g):
                continue
            c = curto(g)
            if not c:
                continue
            comeco = comeco or c
            if not plano and textos._PLANO.search(g) and not re.search(r"(?:ar|er|ir)$", c):   # não "Hoje eu vou fazer"
                plano = c
            pontos = (1.0 + _pontos_lex(_lex(g, tab), tab, 2) - _pontos_lex(_lex(g, RUIM), RUIM, 2) + 1.0 * (k == 0)
                      + 0.5 * bool(re.search(r"[?!]|\d", pedaco)) + 0.5 * (len(g) >= 15))
            if len(g) <= limite and pontos > nota:
                melhor, nota = c, pontos
    return plano or melhor or comeco


def _textos_da_edicao(cenas: list, videos: list, nivel) -> dict:
    """1.7.4: título e descrição da edição completa sem IA num canal que não é de motorista, tirados da fala que ficou
    no vídeo (sem GPS, oração, cortesia e o que `nivel` não deixa ser público)."""
    por_id = {v["id"]: v for v in videos}
    cache, boas = {}, []
    for c in cenas:
        v = por_id.get(c["video"])
        if v is None:
            continue
        if v["id"] not in cache:
            cache[v["id"]] = frases(v["transcricao"], tema=None, neutro=bool(v.get("_neutro")))
        boas += _publicaveis([f for f in cache[v["id"]] if float(c["inicio"]) - 0.5 <= f["ini"] < float(c["fim"])
                              and not _fora(f) and f["conf"] >= 0.6], lambda f, v=v: v, nivel)
    return textos.edicao_da_fala(boas)


def escolher_edicao(videos: list, cfg: dict) -> dict:
    """Roteiro da edição completa sem IA: o da v1, com títulos, descrição e nomes de capítulo do gerador de textos."""
    from .heuristica_v1 import escolher_edicao as _v1
    tema = tema_do_lote(videos, cfg)
    nivel = None if tema == "motorista" else _nivel_no_lote(videos, cfg)
    ed = _v1(videos, cfg, nivel and (lambda v, segs: capitulo_da_fala(
        segs, lambda s: nivel(v, s["ini"], s["fim"], s["texto"]))))
    if tema == "motorista":
        ed.update(titulos=list(textos.EDICAO_MOTORISTA["titulos"]), descricao=textos.EDICAO_MOTORISTA["descricao"])
    else:
        try:
            ed.update(_textos_da_edicao(ed["cenas"], videos, nivel))
        except Exception:  # noqa: BLE001  (título é sugestão: na dúvida fica a reserva neutra)
            pass
    por_video = {v["id"]: v for v in videos}
    nomes, ultimo, n = {}, None, 0
    for c in ed["cenas"]:
        if c["capitulo"] != ultimo:
            ultimo, n = c["capitulo"], n + 1
            v = por_video.get(c["video"])
            texto = " ".join(s["texto"] for s in (v or {}).get("transcricao", {}).get("segmentos", [])
                             if c["inicio"] - 1 <= s["ini"] < c["fim"] + 30)
            try:
                novo = textos.capitulo(texto, tema=tema)
            except Exception:
                novo = ""
            nomes[ultimo] = novo or ultimo
    usados = {}
    for c in ed["cenas"]:
        nome = nomes.get(c["capitulo"], c["capitulo"])
        usados.setdefault(nome, c["capitulo"])
        if usados[nome] != c["capitulo"]:      # dois capítulos com o mesmo nome: mantém o original
            nome = c["capitulo"]
        c["capitulo"] = nome
    return ed
