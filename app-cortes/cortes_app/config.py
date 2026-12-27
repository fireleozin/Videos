"""Configurações do app de cortes (salvas em dados/config.json)."""
import copy
import json
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DADOS = BASE / "dados"
LOTES = DADOS / "lotes"
CACHE = DADOS / "cache"
MODELOS = DADOS / "modelos"
FONTES = BASE / "fontes"
MARCA = BASE / "marca"
EMOJIS = BASE / "emojis"
EMOJIS_ANIMADOS = EMOJIS / "animados"   # Fluent Emoji animados (MIT), baixados pelo instalador (fora do git)
SFX = BASE / "sfx"                       # efeitos sonoros gerados pelo próprio app (sem licença de terceiros)
REGRAS = BASE / "regras.md"
CONFIG_FILE = DADOS / "config.json"

PADRAO = {
    "postar_instagram": False,                 # 1.8.3: postar pela API da Meta (pede Página do Facebook e PC ligado na hora); guardado, sem botão
    # Claude (escolha dos momentos). Sem chave aqui, o SDK usa ANTHROPIC_API_KEY
    # ou o login feito com `ant auth login`.
    # 1.7.2: instalação nova começa "Sem IA" (IA paga é um plus); quem já usava sem ter escolhido continua na
    # assinatura (carregar() põe "assinatura" na config existente que não tem a chave)
    "acesso_claude": "offline",            # assinatura (Claude Code no PC) | api (chave) | offline (sem IA)
    "claude_code_caminho": "",             # vazio = procura em <pasta do app>\\ferramentas\\claude e no PATH
    "ultima_pasta": "",                    # onde a janela "Escolher pasta" abre
    "ultima_pasta_videos": "",             # onde a janela "Escolher vídeos" abre (1.8.1)
    "pasta_downloads": "",                 # onde a aba "Baixar mídia" salva ("" = pasta do app, com limpeza)
    "anthropic_api_key": "",               # 1.7.2: só na memória; no disco fica no arquivo protegido (segredos.py)
    "modelo_claude": "claude-opus-5-5",   # melhor qualidade; "claude-sonnet-5-5" equilíbrio; "claude-haiku-5-5" econômico
    "esforco": "medium",
    "limite_mensal_usd": 0,                # chave da API: teto de gasto por mês (0 = sem teto); ao bater, usa o modo sem IA
    # Transcrição
    "whisper_modelo": "large-v3-turbo",   # "small" é mais rápido, menos preciso
    "whisper_threads": 0,                  # 0 = automático
    # 1.6.1: PC leve (prioridade baixa, metade dos núcleos, uma tarefa por vez) e cópia leve 720p para analisar
    "pc_leve": False,
    "copia_leve": True,
    "fila_noite_hora": "01:00",            # "Processar à noite": hora em que a fila começa (com o app aberto)
    # 1.6.2: placa de vídeo no detector de placas (DirectML; desligado até a pessoa testar e ligar) e a sugestão
    # do modo PC leve (aparece uma vez só: "ligou", "agora_nao" ou "" = ainda não mostrou)
    "usar_placa_video": False,
    "pc_leve_sugerido": "",
    # Lote. 1.7.2: as regras do lote são POR CANAL (canais[i].lote, padrão pelo tipo do canal); estes globais só
    # valem como reserva (canal desconhecido) e para migrar a config antiga
    "cortes_por_lote": 5,
    "cortes_longos": 2,                    # quantos devem passar de 1 min (monetização)
    "cortes_reserva": 2,                   # sugestões extras que ficam de reserva na revisão
    "duracao_longa_min": 66.0,             # conteúdo mínimo do corte longo (vídeo final ≥ 65 s para monetizar)
    "horarios": ["09:00", "12:00", "15:00", "18:00", "21:00"],
    "redes_cortes": ["tiktok", "reels", "shorts", "facebook"],   # onde cada corte é postado
    "redes_edicao": ["youtube"],
    # Identidade: 1.7.2 é POR CANAL (canais[i].identidade). Estes globais só valem como reserva/migração.
    # 1.7.4: nascem vazios (antes, "SEU CANAL" e "@seucanal" apareciam na tela como se fossem a resposta da pessoa)
    "nome_canal": "",
    "arroba": "",
    "marca_dagua": "",
    "hashtags": "",                        # 1.7.2: hashtags são por canal (canais[i].hashtags); o global ficou vazio
    # Cidade da previsão do tempo e do relógio da tela Hoje: {nome, admin1, latitude, longitude, timezone}.
    # SEM padrão de propósito: o repositório é público e uma cidade aqui diria onde o motorista mora.
    "cidade_clima": None,
    "cor_destaque": "#FFE14D",            # cor da palavra ativa na legenda
    "usar_tela_final": False,              # tela "gostou do corte? curte/segue": 1.7.2 por canal (identidade.tela_final)
    # Edição
    "desfocar_padrao": False,              # desfoque dos rostos de outras pessoas (passageiros, convidados)
    "placas_ia": True,                     # usar o detector de placas melhor quando ele estiver baixado (opcional, AGPL)
    "desfocar_placas": False,              # 1.6: procura placas de carro e borra (o corte pode ligar/desligar; confira na prévia)
    "tirar_pausas": True,                  # cortes secos nos silêncios (mantém risadas/reações)
    "pausa_max_cortes": 0.6,               # silêncio máximo mantido nos cortes (s)
    "pausa_max_edicao": 0.9,               # silêncio máximo mantido na edição completa (s)
    "duracao_edicao_min": 8,               # edição completa: alvo em minutos
    "duracao_edicao_max": 15,
    "limpar_audio": True,
    "ocultar_dados_pessoais": True,        # endereço/telefone/nome de outras pessoas ditos na fala: ••• e sem som
                                           # (os nomes, por canal: canais[i].ocultar_nomes)
    "legendas_edicao": True,               # legendas também no vídeo longo
    "critico_editorial": True,             # Claude revisa as sugestões antes da revisão humana
    "critico_visual": True,                # Claude confere os quadros do vídeo final
    "zoom_cortes": True,                   # zoom alternado nos cortes secos (tira a cara de "pulo")
    "emojis": False,                       # memes: emojis de reação (só se fizer sentido / referência usar)
    "limpeza_ativa": True,                 # apaga sozinho os originais baixados/juntados de lotes prontos
    "limpeza_dias": 3,                     # ... depois de tantos dias (os vídeos prontos nunca são apagados)
    # Canais: cada um tem as SUAS regras, referências e opções. Referência de um canal nunca vale para outro.
    # 1.7.2: instalação nova começa NEUTRA, com um canal "Meu canal" (o tipo e o nome a pessoa escolhe). O canal de
    # um PC antigo é migrado com tudo o que tinha (canais.migrar). Ver cortes_app/canais.py.
    "canais": [{"id": "meu_canal", "nome": "Meu canal", "tipo": "vlog"}],
    "canal_padrao": "meu_canal",
    # "versao_canais" NÃO fica no PADRAO de propósito: só é gravado ao criar a config nova (carregar) ou quando a
    # migração termina inteira (canais.migrar). Senão uma leitura que falhou ou uma migração pela metade seria
    # salva como "já migrada" e o canal antigo se perderia.
    "cookies_navegador": "",               # "", "edge", "chrome" ou "firefox": login usado quando o site pede (YouTube/Instagram)
    "cookies_arquivo": "",                 # alternativa: arquivo cookies.txt exportado do navegador
    "tema_interface": "brasa",             # faixa | painel | grafite | brasa (cores da interface). 1.7.1: o padrão
                                           # de instalação nova é o Brasa (coral da marca); quem já usava fica no Faixa
    "fundo_interface": "escuro",           # escuro | claro | windows (acompanha o Windows). Todo mundo começa no escuro
    # efeitos de edição
    "popup_dinheiro": True,                # pop-up "R$ 300!" quando ele fala um valor em reais (+ "ding" se o SFX estiver ligado)
    "zoom_enfase": True,                   # zoom suave de ênfase em valores, "cê é louco", "caraca" e risadas (máx. 1 a cada 5 s)
    "emoji_animado": True,                 # usa o Fluent Emoji animado quando estiver baixado (senão, o emoji parado)
    "legenda_estilo": "",                  # estilo da legenda dos cortes (ESTILOS_LEGENDA); "" = o padrão do canal
    "sfx_cortes": True,                    # efeitos sonoros discretos nos cortes: pop no emoji, ding no valor, whoosh na troca de cena
    "sfx_edicao": False,                   # ... e na edição completa
    "chicote_cortes": True,                # cortes: transição "chicote" (0,2 s) só quando muda o vídeo ou a hora; senão corte seco
    "transicao_capitulos": True,           # edição completa: mergulho no preto (0,4 s) entre capítulos
    "jcut_edicao": True,                   # edição completa: o som da cena seguinte entra 0,3 s antes da imagem (quando ela começa falando)
    "musica_cortes": False,                # música de fundo nos cortes (o mais seguro é escolher o som no app da rede)
    "musica_edicao": False,                # música de fundo na edição completa (YouTube)
    "musica_arquivo": "",                  # música escolhida (arquivo de áudio)
    "musica_pasta": "",                    # ou uma pasta: o app sorteia uma faixa por vídeo
    "musica_lu_abaixo_voz": 18,            # quanto a música fica abaixo da voz enquanto ele fala (LU); sobe 8 dB nas pausas longas
    "encoder": "auto",                     # auto | h264_amf | libx264
    "fps_saida": "auto",                   # auto | 30 | 60
    # "Jeito de falar" de cada canal: trocas aplicadas nas legendas para ficarem como a pessoa fala
    # (a transcrição tende a escrever no português padrão). Uma por linha: "mesmo = memo".
    "jeito_de_falar": {},
    # Hotwords do Whisper por canal: lista CURTA (até ~20) de palavras que a transcrição costuma errar. Só valem em
    # vídeos transcritos depois de mudar (os já transcritos não mudam). Uma lista por canal, nunca misturada.
    "hotwords": {},                        # sem cidades nem nomes: o repositório é público
    # Tema de cada canal para a seleção sem IA: "auto" (detecta pela fala), "motorista" ou "generico". Sem valor
    # aqui, vale o do TIPO do canal (canais.tema). O léxico de um tema só pesa no canal desse tema.
    "temas": {},
    "esticar_enfase": True,                # "Chama!" gritado e arrastado vira "CHAAAMA!" na legenda
    # 1.4.0 (valem para qualquer canal)
    "ocultar_som": "bipe",                 # dado pessoal marcado no corte (campo "ocultar"): "bipe" (1 kHz suave) ou "silencio"
    "cold_open": True,                     # corte com "abrir_com" e "cold_open": o trecho forte abre o vídeo (2-3 s)
    # Selo da série (ex.: "DIA 12 · META 30K: R$ 8.400" ou "EP 5"): cada canal liga e define o seu em
    # canais[i]["selo_serie"]; este é só o padrão (desligado). Marcadores no texto: {n}, {acumulado}, {total}, {falta}.
    "selo_serie": {"ligado": False, "texto": "DIA {n}", "n": 1, "acumulado": 0, "valor_total": 0},
    "censura": {
        "caralho": "c*ralho", "porra": "p*rra", "puta": "p*ta", "foda": "f*da",
        "fodeu": "f*deu", "fudeu": "f*deu", "fudido": "f*dido", "fode": "f*de",
        "merda": "m*rda", "cu": "c*", "buceta": "b*ceta", "viado": "v*ado",
    },
}


# Aparência dos vídeos (título-gancho, legenda, identidade, marca d'água). Posições em % da altura do vídeo.
APARENCIA = {
    "estilo": "padrao",
    "titulo": {"mostrar": True, "fonte": "Inter Black", "cor": "#111111", "tamanho_pct": 100,
               "largura_max_pct": 86, "fundo": {"mostrar": True, "cor": "#FFE14D", "opacidade_pct": 100},
               "espacamento_pct": 100, "pos_x_pct": 50, "pos_y_pct": 19,
               # estilo do gancho: atual | palavra_destaque | fita | pergunta | contorno_gigante | noticia.
               # "" = o padrão do canal (canais.estilo_padrao; sem padrão próprio, "atual")
               "estilo": "", "rotulo_noticia": "URGENTE"},
    "legenda": {"fonte": "Inter Black", "cor": "#FFFFFF", "cor_destaque": "#FFE14D", "tamanho_pct": 100,
                "contorno": True, "pos_y_pct": 68, "max_palavras": 3,
                # estilo da legenda (ESTILOS_LEGENDA). "" = o padrão do canal (canais.estilo_padrao; sem padrão
                # próprio, "padrao"). emoji: PNG acima da palavra-chave (no máximo 1 a cada 4 s), em qualquer estilo
                "estilo": "", "emoji": False},
    "identidade": {"mostrar": False, "nome": "", "arroba": "", "avatar_url": None},
    "marca_dagua": {"mostrar": False, "texto": ""},   # opcional (desligada por padrão)
    # 1.6.2 (R4): barra fina que enche durante o vídeo. Desligada por padrão; embaixo ou no topo, na cor escolhida
    # (padrão: o amarelo do app); "so_longos" = só nos cortes de 65 s ou mais (os que monetizam no TikTok)
    "barra_progresso": {"mostrar": False, "posicao": "baixo", "cor": "#F5C518", "so_longos": True},
    "memes": {"emojis": False, "zoom": True, "popup_dinheiro": True, "zoom_enfase": True, "emoji_animado": True,
              "estilo_popup": "card", "popup_numeros": True,   # card do app: combina com o pilar da meta
              "comentarios": True,                             # comentários do "narrador" na tela (com o Claude)
              "cor_por_voz": False,                             # legenda de outra cor quando outra voz fala (passageiro)
              "punch_in": True,                                 # zoom de ênfase no pico da voz (entrada rápida)
              "auto": False,                                    # memes automáticos da biblioteca (aprovados), 1 por corte
              "comentarios_auto": False,                        # comentário do narrador sem IA (moldes), 1 por corte
              "abertura_forte": False},                         # abertura forte (cold open) quando o corte não diz
}
ESTILOS_LEGENDA = ["padrao", "caixa", "karaoke", "pulo", "enfase",
                   # estilos novos (pesquisa e prévias aprovadas em 14/12)
                   "explosao", "uma_palavra", "minimalista", "revelar", "marca_texto", "empilhado", "neon",
                   "editorial", "conversa",
                   "branca"]                      # 1.4.1: só letra branca (padrão da legenda da narração)
# 1.7.2: o padrão do estilo da legenda e do gancho é do CANAL (canais[i].estilo_legenda / estilo_gancho, ver
# canais.estilo_padrao). O canal do Danilo foi migrado com "branca" e "palavra_destaque".
ESTILOS_GANCHO = ["atual", "palavra_destaque", "fita", "pergunta", "contorno_gigante", "noticia"]

ESTILOS = [
    {"id": "padrao", "nome": "Padrão", "cores": ["#FFE14D", "#111111"]},
    {"id": "neon", "nome": "Neon", "cores": ["#FF3C78", "#00E5FF"]},
    {"id": "minimal", "nome": "Minimal", "cores": ["#FFFFFF", "#1A1A1A"]},
    # 1.7.3 (decisão da dona em 21/12): o "Podcast" saiu do roxo e usa o coral da marca. Quem já usava o roxo foi
    # migrado para "Podcast roxo" (mesmas cores de antes; ver _migrar_podcast_roxo)
    {"id": "podcast", "nome": "Podcast", "cores": ["#FF5A36", "#FFFFFF"]},
    {"id": "gamer", "nome": "Gamer", "cores": ["#39FF14", "#0B0B0B"]},
    {"id": "podcast_roxo", "nome": "Podcast roxo", "cores": ["#7C5CFF", "#FFFFFF"]},
]
_ESTILO_DADOS = {
    "padrao": {"titulo": {"cor": "#111111", "fundo": {"mostrar": True, "cor": "#FFE14D", "opacidade_pct": 100}},
               "legenda": {"cor": "#FFFFFF", "cor_destaque": "#FFE14D", "contorno": True}},
    "neon": {"titulo": {"cor": "#FFFFFF", "fundo": {"mostrar": True, "cor": "#FF3C78", "opacidade_pct": 100}},
             "legenda": {"cor": "#FFFFFF", "cor_destaque": "#00E5FF", "contorno": True}},
    "minimal": {"titulo": {"cor": "#111111", "fundo": {"mostrar": True, "cor": "#FFFFFF", "opacidade_pct": 92}},
                "legenda": {"cor": "#FFFFFF", "cor_destaque": "#FFFFFF", "contorno": True, "max_palavras": 4}},
    "podcast": {"titulo": {"cor": "#1A0A05", "fundo": {"mostrar": True, "cor": "#FF5A36", "opacidade_pct": 100}},
                "legenda": {"cor": "#FFFFFF", "cor_destaque": "#FFB547", "contorno": True, "max_palavras": 4}},
    "podcast_roxo": {"titulo": {"cor": "#FFFFFF", "fundo": {"mostrar": True, "cor": "#7C5CFF", "opacidade_pct": 100}},
                     "legenda": {"cor": "#FFFFFF", "cor_destaque": "#B9A8FF", "contorno": True, "max_palavras": 4}},
    "gamer": {"titulo": {"cor": "#0B0B0B", "fundo": {"mostrar": True, "cor": "#39FF14", "opacidade_pct": 100}},
              "legenda": {"cor": "#FFFFFF", "cor_destaque": "#39FF14", "contorno": True}},
}


def mesclar(base: dict, extra: dict) -> dict:
    """Mescla dicionários aninhados (extra por cima de base) sem alterar os originais."""
    out = dict(base)
    for k, v in (extra or {}).items():
        out[k] = mesclar(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def _migrar_podcast_roxo(cfg: dict) -> bool:
    """1.7.3: aparência salva com o estilo pronto "podcast" (que era roxo) passa a se chamar "podcast_roxo". As cores
    ficam gravadas na própria aparência, então o vídeo continua idêntico; só o nome do estilo marcado muda (o
    "Podcast" novo é coral). True = mudou."""
    mudou = False
    salvas = [cfg.get("aparencia")]
    if isinstance(cfg.get("aparencia_canais"), dict):
        salvas += list(cfg["aparencia_canais"].values())
    for ap in salvas:
        if isinstance(ap, dict) and ap.get("estilo") == "podcast":
            ap["estilo"] = "podcast_roxo"
            mudou = True
    return mudou


def estilo(id_estilo: str) -> dict:
    """Aparência completa de um estilo pronto."""
    return mesclar(APARENCIA, dict(_ESTILO_DADOS.get(id_estilo, {}), estilo=id_estilo))


def _booleano(v, padrao: bool) -> bool:
    """Liga/desliga vindo da tela ou de um config.json antigo: "false", "não", 0... viram False de verdade."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return padrao if v != v else bool(v)              # NaN: usa o padrão
    if isinstance(v, str):
        t = v.strip().lower()
        if t in ("true", "1", "sim", "s", "yes", "y", "on", "ligado", "ligada", "verdadeiro"):
            return True
        if t in ("false", "0", "nao", "não", "n", "no", "off", "desligado", "desligada", "falso", ""):
            return False
    return padrao


# Faixas aceitas (as mesmas dos controles da tela, com um pouco de folga). Fora disso, fica no limite.
_FAIXAS = {
    "tamanho_pct": (40, 200), "espacamento_pct": (50, 200), "largura_max_pct": (20, 100),
    "opacidade_pct": (0, 100), "pos_x_pct": (0, 100), "pos_y_pct": (0, 100), "max_palavras": (1, 6),
}
_FAIXA_PCT = (0, 100)           # qualquer outro *_pct


def _conforme_padrao(valor, padrao, chave: str = ""):
    """Ajusta `valor` ao TIPO do padrão, recursivamente: booleano vira booleano, bloco que devia ser dicionário e não
    é volta ao padrão, número inválido volta ao padrão, número inteiro é arredondado e cada número fica na sua faixa
    (_FAIXAS). Chaves que o padrão não conhece ficam como vieram."""
    import copy
    if isinstance(padrao, dict):
        if not isinstance(valor, dict):
            return copy.deepcopy(padrao)
        out = dict(valor)
        for k, p in padrao.items():
            out[k] = _conforme_padrao(valor[k], p, k) if k in valor else copy.deepcopy(p)
        return out
    if isinstance(padrao, bool):
        return _booleano(valor, padrao)
    if isinstance(padrao, (int, float)):
        n = None
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            n = float(valor)
        elif isinstance(valor, str):
            try:
                n = float(valor.strip().replace(",", "."))
            except ValueError:
                n = None
        if n is None or n != n or n in (float("inf"), float("-inf")):
            return padrao
        faixa = _FAIXAS.get(chave) or (_FAIXA_PCT if chave.endswith("_pct") else None)
        if faixa:
            n = min(max(n, faixa[0]), faixa[1])
        return int(round(n)) if isinstance(padrao, int) else n
    if isinstance(padrao, str):
        return valor if isinstance(valor, str) else padrao
    return valor                                         # padrão None (ex.: avatar_url): fica como veio


def aparencia_salva(cfg: dict, canal: str | None = None) -> dict:
    """P12 (1.4.1): estilo dos vídeos POR CANAL. O canal que ainda não salvou o próprio estilo usa o estilo geral
    (`aparencia`), que é o de antes da 1.4.1: assim, na migração, todo canal continua com o estilo atual."""
    canal = canal or cfg.get("canal_atual") or cfg.get("canal_padrao") or ""
    por_canal = cfg.get("aparencia_canais") if isinstance(cfg.get("aparencia_canais"), dict) else {}
    propria = por_canal.get(canal)
    if isinstance(propria, dict) and propria:
        return propria
    geral = cfg.get("aparencia")
    return geral if isinstance(geral, dict) else {}


def aparencia(cfg: dict) -> dict:
    salva = aparencia_salva(cfg)
    ap = _conforme_padrao(salva if isinstance(salva, dict) else {}, APARENCIA)   # cópia ajustada aos tipos do padrão
    # campos antigos da configuração continuam valendo enquanto a aparência não for salva
    canal = cfg.get("canal_atual") or cfg.get("canal_padrao") or ""
    from . import canais as _canais
    if not salva:
        ap["legenda"]["cor_destaque"] = cfg.get("cor_destaque", ap["legenda"]["cor_destaque"])
        ap["marca_dagua"]["texto"] = _canais.identidade(cfg, canal)["marca_dagua"]
        ap["memes"].update({"emojis": _booleano(cfg.get("emojis"), False),
                            "zoom": _booleano(cfg.get("zoom_cortes", True), True),
                            "popup_dinheiro": _booleano(cfg.get("popup_dinheiro", True), True),
                            "zoom_enfase": _booleano(cfg.get("zoom_enfase", True), True),
                            "emoji_animado": _booleano(cfg.get("emoji_animado", True), True)})
        ap["legenda"]["estilo"] = cfg.get("legenda_estilo", "")
    elif canal != _canais.canal_padrao(cfg) and salva is cfg.get("aparencia"):
        # canal que segue o estilo geral (o do canal padrão): a marca d'água é a dele, nunca o nome de outro canal
        ap["marca_dagua"]["texto"] = _canais.marca_propria(cfg, canal) or ap["marca_dagua"]["texto"]
    leg_padrao, gancho_padrao = _canais.estilo_padrao(cfg, canal)
    if ap["legenda"].get("estilo") not in ESTILOS_LEGENDA:   # "" ou desconhecido: o padrão do canal do lote
        ap["legenda"]["estilo"] = leg_padrao
    if ap["titulo"].get("estilo") not in ESTILOS_GANCHO:     # "" ou desconhecido: o padrão do canal do lote
        ap["titulo"]["estilo"] = gancho_padrao
    ident = _canais.identidade(cfg, canal)
    _identidade_do_canal(ap["identidade"], dict(cfg, nome_canal=ident["nome"], arroba=ident["arroba"]))
    return ap


# Mesma regra da tela (web/src/components/PreviaCelular.tsx, ehProvisorio):
#   nome vazio ou /^seu canal$/i (sem espaços nas pontas); @ vazio ou /^@?seucanal$/i
def nome_provisorio(nome) -> bool:
    """Nome do canal ainda é o provisório do app ("SEU CANAL") ou está vazio."""
    t = str(nome or "").strip()
    return not t or t.casefold() == "seu canal"


def arroba_provisoria(arroba) -> bool:
    """@ ainda é o provisório ("@seucanal", com ou sem o @) ou está vazio."""
    t = str(arroba or "").strip()
    return not t or t.casefold() in ("seucanal", "@seucanal")


def identidade_provisoria(nome, arroba) -> bool:
    """Igual ao ehProvisorio da tela: basta o nome OU o @ ser provisório/vazio."""
    return nome_provisorio(nome) or arroba_provisoria(arroba)


def _identidade_do_canal(ident: dict, cfg: dict) -> None:
    """Nome e @ vêm SEMPRE de Configurações › Canal (nome_canal/arroba). Os gravados dentro da aparência (Estilo
    salvo na 1.2.2) só valem como reserva quando Configurações está vazio/provisório (normalmente o carregar() já
    migrou). Com nome OU @ provisório/vazio (a mesma regra da tela), a identidade NÃO vai para o vídeo."""
    def escolher(do_canal, da_aparencia, provisorio):
        do_canal, da_aparencia = str(do_canal or "").strip(), str(da_aparencia or "").strip()
        if not provisorio(do_canal) or provisorio(da_aparencia):
            return do_canal                     # Configurações manda (inclusive o provisório, se não há outro)
        return da_aparencia                     # migração: Configurações vazio/provisório e a aparência tem o real

    nome = escolher(cfg.get("nome_canal"), ident.get("nome"), nome_provisorio)
    arroba = escolher(cfg.get("arroba"), ident.get("arroba"), arroba_provisoria)
    ident["nome"], ident["arroba"] = nome, arroba
    if identidade_provisoria(nome, arroba):
        ident["mostrar"] = False


def selo_serie(cfg: dict, canal: str | None = None) -> dict:
    """Selo da série do canal: o do canal (canais[i]["selo_serie"], ou o formato antigo "meta" =
    {valor_total, acumulado, dia_n, ligado}) por cima do padrão. Sempre com "ligado" booleano."""
    base = dict(PADRAO["selo_serie"])
    geral = cfg.get("selo_serie")
    if isinstance(geral, dict):
        base.update(geral)
    canal = canal or cfg.get("canal_atual") or cfg.get("canal_padrao")
    for c in cfg.get("canais") or []:
        if isinstance(c, dict) and c.get("id") == canal:
            meta = c.get("meta")
            if isinstance(meta, dict):        # formato do pedido de 13/12 (série da meta)
                base.update({"ligado": meta.get("ligado", False), "n": meta.get("dia_n", base["n"]),
                             "acumulado": meta.get("acumulado", 0), "valor_total": meta.get("valor_total", 0)})
                if "texto" in meta:
                    base["texto"] = meta["texto"]
                elif "texto" not in (c.get("selo_serie") or {}):
                    base["texto"] = "DIA {n} · META {total_curto}: R$ {acumulado}"
            if isinstance(c.get("selo_serie"), dict):
                base.update(c["selo_serie"])
    base["ligado"] = _booleano(base.get("ligado"), False)
    return base


def regras_do_canal(canal: str | None) -> Path:
    """Arquivo de regras do canal: sempre dados/canais/<id>/regras.md (1.7.2: nenhum canal usa mais o regras.md do
    app; o do Danilo foi copiado para a pasta dele na migração). Sem canal: o do canal padrão."""
    import re as _re
    if not canal:
        from . import canais as _canais
        canal = _canais.canal_padrao(carregar())
    if not canal or not _re.fullmatch(r"[a-z0-9_]{1,40}", str(canal)):
        return DADOS / "canais" / "_invalido" / "regras.md"
    return DADOS / "canais" / canal / "regras.md"


class ConfigIlegivel(OSError):
    """O config.json existe mas não pôde ser lido (arquivo preso pelo antivírus, JSON quebrado). Gravar agora
    trocaria as configurações e os canais da pessoa pelos padrões: salvar() recusa."""


MSG_ILEGIVEL = ("Não consegui ler o arquivo de configurações (dados\\config.json) e, para não apagar os seus canais, "
                "nada foi salvo. Feche e abra o Destaq; se continuar, o antivírus pode estar segurando o arquivo.")


def _log_erro(msg: str) -> None:
    import sys
    print(f"[ERRO config] {msg}", file=sys.stderr, flush=True)


def _versao_canais(arq: dict) -> int:
    try:
        return int(arq.get("versao_canais") or 0)
    except (TypeError, ValueError):
        return 0


def _ler_arquivo_config():
    """(dict lido, motivo do erro). Espera mais quando o arquivo está preso (OSError, ~2 s) do que quando o JSON
    está quebrado (não melhora esperando). Lê com utf-8-sig: um BOM (Bloco de Notas) não pode virar "ilegível"."""
    erro = ""
    for tentativa in range(9):
        try:
            arq = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
            if not isinstance(arq, dict):
                return None, "o conteúdo não é uma configuração"
            return arq, ""
        except json.JSONDecodeError as e:
            erro = f"JSON inválido ({e})"
            if tentativa >= 2:
                break
        except (OSError, UnicodeDecodeError) as e:
            erro = f"{type(e).__name__}: {e}"
            if isinstance(e, FileNotFoundError):
                return {}, "sumiu"
        time.sleep(min(0.05 * (tentativa + 1), 0.4))
    return None, erro


def carregar() -> dict:
    # cópia funda: quem mexe na lista de canais (ex.: importar pacote num PC novo) nunca pode mudar o PADRAO
    cfg = copy.deepcopy(PADRAO)
    arq, motivo = (_ler_arquivo_config() if CONFIG_FILE.exists() else ({}, "sumiu"))
    if motivo == "sumiu":
        cfg["versao_canais"] = _versao_canais_atual()        # instalação nova: já nasce no formato novo
        cfg["estilo_podcast_migrado"] = True                 # 1.7.3: "podcast" aqui já é o coral
        cfg["versao_instalada"] = _versao_app()              # 1.7.2: Novidades só desta versão em diante
        cfg["anthropic_api_key"] = _chave_atual(cfg.get("anthropic_api_key"))
        return cfg
    if arq is None:
        # nunca devolve os padrões como se fossem a config da pessoa: marca e o salvar() recusa gravar
        _log_erro(f"config.json ilegível ({motivo}); nada será gravado até ele ser lido")
        cfg["_config_ilegivel"] = True
        cfg["anthropic_api_key"] = _chave_atual("")
        return cfg
    if "tema_interface" not in arq:
        arq["tema_interface"] = "faixa"         # 1.7.1: quem já usava sem ter escolhido continua no Faixa
    if "acesso_claude" not in arq:
        arq["acesso_claude"] = "assinatura"     # 1.7.2: só instalação NOVA começa "Sem IA"
    from . import canais as _canais
    migrou = False
    if _versao_canais(arq) < _canais.VERSAO_CANAIS:
        original = copy.deepcopy(arq)
        try:
            _migrar_identidade(arq)         # nome/@ da aparência (1.2.2) antes de ir para dentro dos canais
            migrou = _canais.migrar(arq)    # 1.7.2: o canal guarda o que era do código
        except Exception as e:  # noqa: BLE001 — config estranha nunca derruba o app
            _log_erro(f"migração dos canais falhou ({type(e).__name__}: {e}); config mantida como estava")
            arq = original
            cfg.update(arq)
            cfg["_config_ilegivel"] = True  # sem migrar, gravar por cima poderia perder o canal antigo
            cfg["anthropic_api_key"] = _chave_atual(cfg.get("anthropic_api_key"))
            return cfg
    cfg.update(arq)
    try:                                    # 1.7.3: selo_serie/meta antigo vira o "Desafio do canal" (uma vez)
        from . import desafio as _desafio
        migrou = _desafio.migrar_cfg(cfg) | migrou
    except Exception as e:  # noqa: BLE001 — sem migrar, o desafio é lido do formato antigo na hora
        _log_erro(f"migração do desafio falhou ({type(e).__name__}: {e})")
    try:
        if not arq.get("estilo_podcast_migrado"):        # uma vez só: depois, "podcast" salvo é o coral novo
            _migrar_podcast_roxo(cfg)
            cfg["estilo_podcast_migrado"] = True
            migrou = True
    except Exception as e:  # noqa: BLE001
        _log_erro(f"migração do estilo Podcast falhou ({type(e).__name__}: {e})")
    if _migrar_identidade(cfg) | migrou:
        try:
            salvar(dict(cfg, anthropic_api_key=_chave_atual(cfg.get("anthropic_api_key"))))
        except OSError:
            pass                      # tenta de novo na próxima leitura; a aparência já usa como reserva
    # 1.7.2: a chave da API fica no arquivo protegido (segredos.py). Enquanto a migração não rodou (ou falhou),
    # a do config.json em texto puro continua valendo.
    cfg["anthropic_api_key"] = _chave_atual(cfg.get("anthropic_api_key"))
    return cfg


def _versao_app() -> str:
    try:
        from . import atualizacao
        return str(atualizacao.instalada().get("versao") or "")
    except Exception:  # noqa: BLE001
        return ""


def _versao_canais_atual() -> int:
    from . import canais as _canais
    return _canais.VERSAO_CANAIS


def _chave_atual(legado) -> str:
    """A chave da API que vale agora: a antiga em texto puro (migração pendente) ou a do arquivo protegido."""
    legado = str(legado or "").strip()
    if legado:
        return legado
    from . import segredos
    return str(segredos.ler_ou_vazio(segredos.ANTHROPIC, "") or "").strip()


def _chave_legada_no_disco() -> str:
    try:
        bruto = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return ""
    return str(bruto.get("anthropic_api_key") or "").strip() if isinstance(bruto, dict) else ""


def remover_chave() -> None:
    """Apaga a chave da API (arquivo protegido e qualquer resto em texto puro)."""
    from . import segredos
    segredos.definir(segredos.ANTHROPIC, None)
    remover_chave_legada()


def remover_chave_legada() -> None:
    """Tira a chave em texto puro do config.json (depois que ela foi conferida no arquivo protegido)."""
    with trava(CONFIG_FILE):
        try:
            bruto = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return
        if isinstance(bruto, dict) and "anthropic_api_key" in bruto:
            bruto.pop("anthropic_api_key", None)
            gravar_atomico(CONFIG_FILE, json.dumps(bruto, ensure_ascii=False, indent=2))


def _migrar_identidade(cfg: dict) -> bool:
    """1.2.2 -> 1.3: quem salvou o Estilo com o nome/@ dentro da aparência e ficou com Configurações vazio ou com o
    provisório passa a ter esse nome/@ em Configurações › Canal (o lugar único deles). Feito uma vez: depois de
    copiar, o nome/@ saem da aparência (a tela nova já grava vazio ali). Devolve True se mudou algo."""
    ap = cfg.get("aparencia")
    ident = ap.get("identidade") if isinstance(ap, dict) else None
    if not isinstance(ident, dict):
        return False
    mudou = False
    for campo_cfg, campo_ap, provisorio in (("nome_canal", "nome", nome_provisorio),
                                            ("arroba", "arroba", arroba_provisoria)):
        antigo = str(ident.get(campo_ap) or "").strip()
        if not antigo:
            continue
        if provisorio(cfg.get(campo_cfg)) and not provisorio(antigo):
            cfg[campo_cfg] = antigo
        ident[campo_ap] = ""                 # Configurações é a fonte daqui em diante
        mudou = True
    return mudou


def gravar_atomico(caminho: Path, texto: str) -> None:
    """Grava via arquivo temporário + troca. No Windows a troca falha se outro processo estiver lendo
    o arquivo naquele instante (antivírus, a própria interface): tenta de novo algumas vezes."""
    import os
    import time
    caminho.parent.mkdir(parents=True, exist_ok=True)
    import uuid
    tmp = caminho.with_name(f"{caminho.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(texto, encoding="utf-8")
        # ~3 s no total (espera crescente): antivírus e indexador do Windows às vezes seguram o arquivo um pouco
        for tentativa in range(25):
            try:
                os.replace(tmp, caminho)
                return
            except PermissionError:
                if tentativa == 24:
                    raise
                time.sleep(min(0.02 * (tentativa + 1), 0.25))
    except BaseException:
        try:                                  # nunca deixa o .tmp para trás (disco cheio, arquivo preso, ...)
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def trocar_cache(novo: Path, destino: Path, esperar_s: float = 3.0) -> None:
    """Põe no lugar um arquivo de cache recém-feito. No Windows a troca dá "acesso negado" enquanto alguém lê o que já está lá
    (a tela tocando a prévia, outro pedido igual que terminou antes): tenta por uns segundos e, se o de lá serve (mesmo nome =
    mesmo conteúdo), fica com ele."""
    import os
    import time
    fim = time.monotonic() + esperar_s
    while True:
        try:
            os.replace(novo, destino)
            return
        except PermissionError:
            if time.monotonic() >= fim:
                if destino.is_file() and destino.stat().st_size > 0:
                    novo.unlink(missing_ok=True)
                    return
                raise
            time.sleep(0.1)


_TRAVAS = threading.local()       # .donas: {arquivo .trava: quantas vezes ESTA linha de execução já entrou nela}


class trava:
    """Trava simples entre processos (arquivo .trava criado de forma exclusiva). Use para ler-alterar-gravar
    o plano.json sem que o servidor e os processos de fundo apaguem as mudanças um do outro.
    1.7.4: quem já está com a trava pode pedir a mesma de novo (gravar_lote dentro de um "with trava" do lote): antes a
    de dentro esperava os 15 s pela de fora e seguia sem trava."""

    def __init__(self, caminho: Path, espera: float = 15.0, velha: float = 30.0):
        self.arq = Path(str(caminho) + ".trava")
        self.espera, self.velha = espera, velha
        self.aninhada = False

    def __enter__(self):
        import os
        import time
        donas = _TRAVAS.__dict__.setdefault("donas", {})
        self._chave = os.path.normcase(os.path.abspath(str(self.arq)))
        if donas.get(self._chave):
            donas[self._chave] += 1
            self.aninhada = self.minha = True
            return self
        self.arq.parent.mkdir(parents=True, exist_ok=True)
        limite = time.time() + self.espera
        while True:
            try:
                import uuid
                self.token = uuid.uuid4().hex
                fd = os.open(str(self.arq), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, self.token.encode())
                os.close(fd)
                self.minha = True
                donas[self._chave] = 1
                return self
            except (FileExistsError, PermissionError):   # PermissionError: Windows apagando o arquivo agora
                try:
                    if time.time() - self.arq.stat().st_mtime > self.velha:   # sobrou de um processo que morreu
                        self.arq.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.time() > limite:
                    self.minha = False
                    return self          # não trava o app para sempre: segue sem a trava
                time.sleep(0.03)

    def __exit__(self, *a):
        if not getattr(self, "minha", False):
            return                        # não apaga a trava de outro processo
        donas = _TRAVAS.__dict__.setdefault("donas", {})
        if self.aninhada:
            donas[self._chave] = max(donas.get(self._chave, 1) - 1, 0)
            return                        # quem solta é a de fora
        donas.pop(self._chave, None)
        try:
            if self.arq.read_text() == self.token:
                self.arq.unlink(missing_ok=True)
        except OSError:
            pass


def salvar(cfg: dict) -> None:
    """Grava a configuração. 1.7.2: a chave da API NUNCA vai para o config.json: se mudou, vai para o arquivo
    protegido (segredos.py); enquanto a migração estiver pendente, a antiga em texto puro fica como estava."""
    d = dict(cfg)
    if d.pop("_config_ilegivel", False):
        _log_erro("salvar recusado: a config do disco não foi lida (gravar agora apagaria os canais)")
        raise ConfigIlegivel(MSG_ILEGIVEL)
    nova = d.pop("anthropic_api_key", None)
    legado = _chave_legada_no_disco()
    nova = str(nova or "").strip()
    # vazio aqui NUNCA apaga a chave guardada (um cfg montado sem ela não pode sumir com a chave da pessoa);
    # remover é com remover_chave()
    if nova and nova != _chave_atual(legado):
        from . import segredos
        segredos.definir(segredos.ANTHROPIC, nova)                 # levanta ErroSegredos se o Windows recusar
        legado = ""                                                # a chave antiga em texto puro sai junto
    if legado:
        d["anthropic_api_key"] = legado
    gravar_atomico(CONFIG_FILE, json.dumps(d, ensure_ascii=False, indent=2))


def garantir_pastas() -> None:
    for p in (DADOS, LOTES, CACHE, MODELOS, MARCA, DADOS / "downloads", DADOS / "uploads"):
        p.mkdir(parents=True, exist_ok=True)
