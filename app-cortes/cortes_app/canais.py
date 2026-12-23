"""1.7.2: o app é NEUTRO e cada canal guarda o que é dele (decisão da dona em 20/12, auditoria AUDITORIA_GENERICO.md).

Antes, muita coisa do canal do Danilo vinha do código (config.PADRAO, `cid == "danilo"`, regras.md do instalador).
Agora tudo isso mora DENTRO do canal (config.json › canais[i]) e o código só tem padrões neutros, por TIPO de canal:

    canais[i] = {
      id, nome, tipo,                          # tipo: vlog | motorista | podcast (games/receitas/fitness: depois)
      bipe_palavrao, desfocar_placas, hora_algarismo, giria_transcricao, atraso_narracao_s, ocultar_nomes,
      lote: {cortes, longos, duracao_longa_min, horarios, reserva, mais_sugestoes, sugestoes_total},
      identidade: {nome, arroba, marca_dagua, tela_final},
      estilo_legenda, estilo_gancho,           # padrão da legenda e do gancho enquanto a pessoa não escolhe
      hashtags, hashtags_filtrar_plataformas, nomes_liberados, selo_serie / meta,
    }
    (+ por canal, nos dicionários de sempre: hotwords[id], temas[id], jeito_de_falar[id], aparencia_canais[id])
    regras: dados/canais/<id>/regras.md

MIGRAÇÃO (`migrar`, chamada pelo config.carregar uma vez por PC): numa config que já existia (PC da dona e do
Danilo), grava em cada canal existente o valor que ele TINHA na 1.7.1, inclusive o que vinha implícito do código
(LEGADO). Idempotente e nunca troca o que já está gravado. O teste de ouro (tests/unit/test_172_canais_neutros.py)
confere que o canal do Danilo sai igual depois da migração.
"""
import copy
import re
import shutil

from . import config

VERSAO_CANAIS = 1

HORARIOS_PADRAO = ["09:00", "12:00", "15:00", "18:00", "21:00"]

# ---------------------------------------------------------------- tipos de canal (só definem PADRÕES editáveis)
# "recursos" diz o que a interface mostra (roteiro de gravação, privacidade de passageiro e placas, layouts,
# pop-ups com rótulo de corrida, faixa de pico de corrida no clima). Games/receitas/fitness: desenho pronto,
# "disponivel": False até ganharem o que falta (layout câmera + jogo, unidades, "não exigir rosto").
TIPOS = {
    "vlog": {
        "nome": "Vlog / dia a dia", "disponivel": True,
        "descricao": "Você grava o seu dia, conta histórias e fala para a câmera.",
        "padroes": {"tema": "generico", "ocultar_nomes": True,
                    "lote": {"cortes": 5, "longos": 0, "duracao_longa_min": 66.0, "horarios": HORARIOS_PADRAO}},
        "recursos": {"motorista": False, "duas_pessoas": False, "gravacao": "vlog"},
    },
    "motorista": {
        "nome": "Motorista de app", "disponivel": True,
        "descricao": "Vlog dentro do carro: corridas, passageiros, estrada, quanto rendeu o dia.",
        # placa de carro sempre desfocada no canal de motorista (regra do projeto, como no canal do Danilo). O
        # desfoque de rostos de passageiros NÃO vem ligado: no Danilo ele é escolhido por vídeo (as novelinhas
        # encenadas ficam sem desfoque), e continua sendo a opção geral "desfocar_padrao" + a escolha no Estúdio
        # 1.7.2: regra do canal de motorista (como no Danilo): pelo menos 2 cortes com mais de 1 minuto (>= 66 s, a
        # monetização do TikTok). Só vale para canal sem regras do lote gravadas (o Danilo migrado tem as dele).
        "padroes": {"tema": "motorista", "ocultar_nomes": True, "desfocar_placas": True,
                    "lote": {"cortes": 5, "longos": 2, "duracao_longa_min": 66.0, "horarios": HORARIOS_PADRAO}},
        "recursos": {"motorista": True, "duas_pessoas": True, "gravacao": "motorista"},
    },
    "podcast": {
        "nome": "Podcast / entrevista", "disponivel": True,
        "descricao": "Cortes de conversa entre duas ou mais pessoas (o seu podcast ou o de outra pessoa).",
        # 1.7.2: "Mais sugestões por lote" já ligado (conversa longa rende muita ideia; o texto da tela diz "bom para
        # podcast e live"). O enquadramento "Duas pessoas" é o padrão do Estúdio para este tipo.
        "padroes": {"tema": "generico", "ocultar_nomes": False,
                    "lote": {"cortes": 8, "longos": 0, "duracao_longa_min": 66.0, "horarios": HORARIOS_PADRAO,
                             "mais_sugestoes": True}},
        "recursos": {"motorista": False, "duas_pessoas": True, "gravacao": ""},
    },
    # desenho preparado (ainda não aparecem na tela)
    "games": {"nome": "Games / live", "disponivel": False, "descricao": "Gameplay e cortes de live.",
              "padroes": {"tema": "generico", "ocultar_nomes": False}, "recursos": {"gravacao": ""}},
    "receitas": {"nome": "Receitas", "disponivel": False, "descricao": "Cozinha: mãos, bancada e o resultado.",
                 "padroes": {"tema": "generico", "ocultar_nomes": True}, "recursos": {"gravacao": "vlog"}},
    "fitness": {"nome": "Fitness", "disponivel": False, "descricao": "Treino, academia e desafio.",
                "padroes": {"tema": "generico", "ocultar_nomes": True}, "recursos": {"gravacao": "vlog"}},
}
TIPO_PADRAO = "vlog"
RECURSOS_PADRAO = {"motorista": False, "duas_pessoas": False, "gravacao": "vlog"}

# Opções do canal (antes: (Danilo, outros) por id). Padrão neutro; cada canal liga o seu.
OPCOES_PADRAO = {"bipe_palavrao": False, "desfocar_placas": False, "atraso_narracao_s": 0.3,
                 "giria_transcricao": False, "hora_algarismo": False, "ocultar_nomes": True}
LOTE_PADRAO = {"cortes": 5, "longos": 0, "duracao_longa_min": 66.0, "horarios": HORARIOS_PADRAO, "reserva": 2,
               "mais_sugestoes": False, "sugestoes_total": 20}
# 1.7.2 (G8) "Mais sugestões por lote": desligado = como sempre foi (cortes + reservas; as "Outras ideias" da revisão
# vêm do modo sem IA até 15 no total). Ligado = até `sugestoes_total` (máx. 20) no total; com o Claude, ele mesmo
# sugere as extras (com notas e motivo), e o custo estimado do lote sobe junto. Revisar mais de 20 ninguém revisa.
SUGESTOES_MAX = 20
SUGESTOES_DESLIGADO = 15
IDENTIDADE_PADRAO = {"nome": "", "arroba": "", "marca_dagua": "", "tela_final": False}

MODELO_REGRAS = """# Regras do canal {nome}

(O Claude segue isto ao escolher e editar os cortes deste canal. Escreva como se explicasse para um editor novo.)

## Sobre o canal
- Quem fala, sobre o quê, para que público.

## O que vale corte
- Ex.: histórias com começo, meio e fim; reações; opiniões fortes; dicas úteis.

## O que evitar
- Ex.: dados pessoais de outras pessoas; trechos parados; cortar antes do desfecho.

## Estilo do gancho
- Ex.: começar direto no momento forte, sem "fala, galera".
"""

# ---------------------------------------------------------------- o que a 1.7.1 tinha no CÓDIGO (só para migrar)
# Nunca usado em canal novo: só para gravar no canal antigo o valor que ele já tinha (PCs da dona e do Danilo).
LEGADO = {
    "canais": [{"id": "danilo", "nome": "Danilo (motorista de app)"}],
    "canal_padrao": "danilo",
    "hashtags": "#motoristadeaplicativo #uber #metafinanceira #rotinademotorista",
    "jeito_de_falar": {"danilo": "mesmo = memo"},
    "hotwords": {"danilo": "Comfort, Black, X, dinâmico, 99, Uber, Mercedes"},
    "temas": {"danilo": "motorista"},
    "estilo_legenda": {"danilo": "branca"},
    "estilo_gancho": {"danilo": "palavra_destaque"},
    # opções: (canal "danilo", os outros)
    "opcoes": {"bipe_palavrao": (True, False), "desfocar_placas": (True, False), "atraso_narracao_s": (0.3, 0.3),
               "giria_transcricao": (True, False), "hora_algarismo": (True, False), "ocultar_nomes": (True, True)},
    "lote": {"cortes_por_lote": 5, "cortes_longos": 2, "duracao_longa_min": 66.0, "horarios": HORARIOS_PADRAO,
             "cortes_reserva": 2},
    "identidade": {"nome_canal": "SEU CANAL", "arroba": "@seucanal", "marca_dagua": "SEU CANAL",
                   "usar_tela_final": False},
}
# listas de hashtags que o app trazia (o filtro "tira #uber se ninguém falou uber" só vale nelas)
HASHTAGS_ANTIGAS = {"#motoristadeaplicativo #uber #99pop #humor #fyp", LEGADO["hashtags"]}


def _norm_tags(t) -> str:
    return " ".join(str(t or "").lower().split())


# ---------------------------------------------------------------- leitura
_ID = re.compile(r"[a-z0-9_]{1,40}")
_HORA = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def lista(cfg: dict) -> list:
    """Canais válidos (id texto). Um id numérico ou estranho num config.json mexido à mão é ignorado."""
    canais_ = cfg.get("canais")
    if not isinstance(canais_, list):
        return []
    return [c for c in canais_ if isinstance(c, dict) and isinstance(c.get("id"), str) and c.get("id")]


def horarios_validos(v) -> list | None:
    """Lista de "HH:MM" válida (sem repetir, em ordem), ou None se `v` não for isso (ex.: "18:00" solto, que
    viraria a lista de caracteres)."""
    if not isinstance(v, list) or any(not isinstance(h, str) or not _HORA.fullmatch(h.strip()) for h in v):
        return None
    return sorted(dict.fromkeys(h.strip() for h in v))


def canal(cfg: dict, cid) -> dict | None:
    return next((c for c in lista(cfg) if c.get("id") == cid), None)


def canal_padrao(cfg: dict) -> str:
    """O canal padrão configurado (se ele ainda existe); senão o primeiro canal; "" sem canais."""
    ids = [c["id"] for c in lista(cfg)]
    p = cfg.get("canal_padrao")
    if p in ids:
        return p
    return ids[0] if ids else (p or "")


def canal_legado(cfg: dict) -> str:
    """Dono dos lotes e referências antigos, gravados antes de existir o campo "canal" (no PC da dona e do Danilo:
    o canal do Danilo). Em instalação nova não há nada antigo: o canal padrão."""
    leg = cfg.get("canal_legado")
    return leg if leg and canal(cfg, leg) is not None else canal_padrao(cfg)


def canal_do_lote(dados: dict | None, cfg: dict) -> str:
    """Canal do lote. Lote sem canal (antigo) ou de um canal que não existe mais (apagado enquanto o lote rodava):
    o canal legado (no PC novo, o padrão). Nunca devolve um id que não está na lista."""
    cid = str((dados or {}).get("canal") or "")
    return cid if cid and canal(cfg, cid) is not None else canal_legado(cfg)


def canal_da_ref(ref: dict | None, cfg: dict) -> str:
    """Canal da referência. Sem canal (antiga): o legado. De um canal APAGADO: continua desse canal de propósito
    (referência de um canal nunca vale para outro; ela só fica guardada)."""
    return str((ref or {}).get("canal") or "") or canal_legado(cfg)


def tipo(cfg: dict, cid) -> str:
    t = (canal(cfg, cid) or {}).get("tipo")
    return t if t in TIPOS else TIPO_PADRAO


def recursos(cfg: dict, cid) -> dict:
    return dict(RECURSOS_PADRAO, **TIPOS[tipo(cfg, cid)].get("recursos", {}))


def eh_motorista(cfg: dict, cid=None) -> bool:
    cid = cid or cfg.get("canal") or cfg.get("canal_atual") or canal_padrao(cfg)
    return bool(recursos(cfg, cid).get("motorista"))


def tema(cfg: dict, cid) -> str:
    """Tema do léxico sem IA: o escolhido à mão (temas[id]) ou o do tipo do canal."""
    temas = cfg.get("temas") if isinstance(cfg.get("temas"), dict) else {}
    if temas.get(cid):
        return str(temas[cid])
    return TIPOS[tipo(cfg, cid)]["padroes"].get("tema", "generico")


def padrao_do_tipo(t: str, chave: str):
    return TIPOS.get(t, TIPOS[TIPO_PADRAO])["padroes"].get(chave, OPCOES_PADRAO.get(chave))


def lote(cfg: dict, cid) -> dict:
    """Regras do lote do canal: {cortes, longos, duracao_longa_min, horarios, reserva}."""
    base = dict(LOTE_PADRAO, **TIPOS[tipo(cfg, cid)]["padroes"].get("lote", {}))
    proprio = (canal(cfg, cid) or {}).get("lote")
    if isinstance(proprio, dict):
        for k, v in proprio.items():
            if k in base and v is not None:
                base[k] = v
    hs = horarios_validos(base.get("horarios"))
    base["horarios"] = hs if hs is not None else list(HORARIOS_PADRAO)
    return base


def sugestoes(lt: dict) -> tuple:
    """(total de sugestões do lote, quantas extras o Claude sugere além de cortes + reservas)."""
    base = int(lt.get("cortes") or 5) + int(lt.get("reserva") or 0)
    if not lt.get("mais_sugestoes"):
        return max(SUGESTOES_DESLIGADO, base), 0
    try:
        total = int(lt.get("sugestoes_total") or SUGESTOES_MAX)
    except (TypeError, ValueError):
        total = SUGESTOES_MAX
    total = max(base, min(total, SUGESTOES_MAX))
    return total, max(0, total - base)


def identidade(cfg: dict, cid) -> dict:
    """Nome e @ que aparecem no vídeo, marca d'água e tela final DO CANAL (P6)."""
    c = canal(cfg, cid) or {}
    ident = c.get("identidade")
    if isinstance(ident, dict):
        return dict(IDENTIDADE_PADRAO, **{k: ident[k] for k in IDENTIDADE_PADRAO if k in ident})
    # canal ainda sem identidade própria (o "Meu canal" de fábrica): a global de antes, sem o provisório do app
    return sem_provisorio({"nome": str(cfg.get("nome_canal") or ""), "arroba": str(cfg.get("arroba") or ""),
                           "marca_dagua": str(cfg.get("marca_dagua") or ""), "tela_final": bool(cfg.get("usar_tela_final"))})


def sem_provisorio(ident: dict) -> dict:
    """1.7.4: a identidade com vazio no lugar de "SEU CANAL" e "@seucanal" (o provisório que o app punha sozinho). É
    como ela vai para a tela; o que está gravado num canal antigo não muda."""
    return dict(ident, nome="" if config.nome_provisorio(ident["nome"]) else ident["nome"],
                arroba="" if config.arroba_provisoria(ident["arroba"]) else ident["arroba"],
                marca_dagua="" if config.nome_provisorio(ident["marca_dagua"]) else ident["marca_dagua"])


def marca_propria(cfg: dict, cid) -> str:
    """Texto da marca d'água escrito para ESTE canal ("" = nenhum, ou o provisório)."""
    return sem_provisorio(identidade(cfg, cid))["marca_dagua"]


def identidade_do_nome(nome: str, atual: dict | None = None) -> dict:
    """1.7.4: o nome que a pessoa deu ao canal vira o nome no vídeo e o texto da marca d'água, se ela ainda não escolheu
    outros. O @ fica vazio: o app não sabe qual é. (Os dois só aparecem no vídeo se forem ligados.)"""
    ident = sem_provisorio(dict(IDENTIDADE_PADRAO, **(atual or {})))
    return dict(ident, nome=ident["nome"] or _nome_curto(nome), marca_dagua=ident["marca_dagua"] or _nome_curto(nome))


def _nome_curto(nome: str) -> str:
    """O nome do canal em até 40 letras, sem palavra pela metade (o limite do nome no vídeo e da marca d'água)."""
    return nome if len(nome) <= 40 else (nome[:41].rsplit(" ", 1)[0] or nome)[:40]


def renomear(cfg: dict, cid, nome: str) -> None:
    """Troca o nome do canal. O nome no vídeo e a marca d'água vão junto quando são o nome antigo ou estão vazios (quem
    corrigia "Viagens da Lulia" publicava com o nome errado); o texto que a pessoa escreveu fica como está."""
    c = canal(cfg, cid)
    antigo, c["nome"] = str(c.get("nome") or ""), nome
    if nome == antigo:
        return

    def novo(texto) -> str:
        texto = str(texto or "")
        return _nome_curto(nome) if config.nome_provisorio(texto) or texto.strip() in (antigo, _nome_curto(antigo)) else texto
    ident = identidade(cfg, cid)
    c["identidade"] = dict(ident, nome=novo(ident["nome"]), marca_dagua=novo(ident["marca_dagua"]))
    # o Estilo dos vídeos do canal (o do canal padrão é o geral) guarda uma cópia do texto da marca d'água
    por = cfg.get("aparencia_canais") if isinstance(cfg.get("aparencia_canais"), dict) else {}
    estilo = por.get(cid) or (cfg.get("aparencia") if cid == canal_padrao(cfg) else None)
    if isinstance(estilo, dict) and isinstance(estilo.get("marca_dagua"), dict) and "texto" in estilo["marca_dagua"]:
        estilo["marca_dagua"]["texto"] = novo(estilo["marca_dagua"]["texto"])


def estilo_padrao(cfg: dict, cid) -> tuple:
    """(estilo da legenda, estilo do gancho) que valem enquanto a pessoa não escolhe no Estilo dos vídeos."""
    c = canal(cfg, cid) or {}
    leg = c.get("estilo_legenda") if c.get("estilo_legenda") in config.ESTILOS_LEGENDA else "padrao"
    gan = c.get("estilo_gancho") if c.get("estilo_gancho") in config.ESTILOS_GANCHO else "atual"
    return leg, gan


def aplicar(cfg: dict, cid) -> dict:
    """Põe no cfg (cópia do chamador) o que é do canal: regras do lote e identidade. As opções (bipe, placas...)
    ficam com canal_opcoes.aplicar."""
    lt = lote(cfg, cid)
    cfg["cortes_por_lote"] = int(lt["cortes"])
    cfg["cortes_longos"] = int(lt["longos"])
    cfg["duracao_longa_min"] = float(lt["duracao_longa_min"])
    cfg["horarios"] = list(lt["horarios"])
    cfg["cortes_reserva"] = int(lt["reserva"])
    cfg["sugestoes_total"], cfg["sugestoes_extras_ia"] = sugestoes(lt)
    ident = identidade(cfg, cid)
    cfg["nome_canal"], cfg["arroba"] = ident["nome"], ident["arroba"]
    cfg["marca_dagua"], cfg["usar_tela_final"] = ident["marca_dagua"], bool(ident["tela_final"])
    cfg["tipo_canal"] = tipo(cfg, cid)
    return cfg


def regras_texto(cid: str, nome: str = "", cfg: dict | None = None) -> str:
    """Regras do canal (arquivo dele); canal que nunca salvou: o modelo neutro. Reforço da migração: o canal
    legado (no PC antigo, o do Danilo) cuja cópia do regras.md ainda não deu certo continua lendo o regras.md do
    app, que era o dele na 1.7.1 (nunca o modelo vazio)."""
    arq = config.regras_do_canal(cid)
    if arq.exists():
        return arq.read_text(encoding="utf-8-sig")
    try:
        cfg = cfg if cfg is not None else config.carregar()
        if cfg.get("canal_legado") == cid and config.REGRAS.exists():
            return config.REGRAS.read_text(encoding="utf-8-sig")
    except OSError:
        pass
    return MODELO_REGRAS.format(nome=nome or cid)


# ---------------------------------------------------------------- id de canal novo
def novo_id(cfg: dict, nome: str) -> str:
    """id a partir do nome que nunca colide com um canal existente, um canal apagado, uma pasta de dados ou uma
    chave por canal que tenha sobrado (bug: um canal novo chamado "Danilo" herdava tudo do canal do Danilo)."""
    import unicodedata
    t = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")[:30] or "canal"
    usados = {c["id"] for c in lista(cfg)} | set(cfg.get("canais_apagados") or [])
    for k in ("hotwords", "temas", "jeito_de_falar", "aparencia_canais"):
        if isinstance(cfg.get(k), dict):
            usados |= set(cfg[k])
    if cfg.get("canal_legado"):
        usados.add(cfg["canal_legado"])

    def livre(x: str) -> bool:
        return x not in usados and not (config.DADOS / "canais" / x).exists()
    cid, n = base, 2
    while not livre(cid):
        cid, n = f"{base}_{n}", n + 1
    return cid


# ---------------------------------------------------------------- migração da 1.7.1 → 1.7.2
def _opcao_antiga(arq: dict, cid: str, chave: str):
    c = next((x for x in arq.get("canais") or [] if isinstance(x, dict) and x.get("id") == cid), {}) or {}
    if chave in c:
        v = c[chave]
        if chave == "atraso_narracao_s":
            try:
                x = float(v)
                if x == x:
                    return round(max(-3.0, min(3.0, x)), 2)
            except (TypeError, ValueError):
                pass
        elif isinstance(v, bool):
            return v
    danilo, outros = LEGADO["opcoes"][chave]
    if cid == "danilo":
        return danilo
    if chave == "desfocar_placas" and arq.get("desfocar_placas") is True:
        return True
    return outros


def migrar(arq: dict) -> bool:
    """Grava no canal o que antes vinha do código. `arq` = o config.json lido do disco (sem o PADRAO por cima).
    Só roda em config que já existia e ainda não migrou. Nunca troca o que já está gravado. True = mudou."""
    if not isinstance(arq, dict) or config._versao_canais(arq) >= VERSAO_CANAIS:
        return False
    if not isinstance(arq.get("canais"), list) or not lista(arq):
        arq["canais"] = copy.deepcopy(LEGADO["canais"])          # PC antigo: a lista vinha do código
    if not arq.get("canal_padrao") or canal(arq, arq.get("canal_padrao")) is None:
        arq["canal_padrao"] = LEGADO["canal_padrao"] if canal(arq, "danilo") else lista(arq)[0]["id"]
    ids = [c["id"] for c in lista(arq)]
    tem_danilo = "danilo" in ids
    # dicionários por canal que vinham do PADRAO quando a chave não estava no arquivo
    for k in ("jeito_de_falar", "hotwords", "temas"):
        if k not in arq:
            arq[k] = {cid: v for cid, v in LEGADO[k].items() if cid in ids}
    temas = arq["temas"] if isinstance(arq.get("temas"), dict) else {}
    if not arq.get("canal_legado"):
        arq["canal_legado"] = "danilo" if tem_danilo else arq["canal_padrao"]
    # hashtags: a lista global valia só para o canal padrão (e só enquanto nenhum canal tinha a sua)
    if not any("hashtags" in c for c in lista(arq)):
        tags = str(arq.get("hashtags", LEGADO["hashtags"]) or "").strip()
        if _norm_tags(tags) in {"#motoristadeaplicativo #uber #99pop #humor #fyp"}:
            tags = LEGADO["hashtags"]
        dono = canal(arq, arq["canal_padrao"])
        if dono is not None:
            dono["hashtags"] = tags
            if _norm_tags(tags) in {_norm_tags(x) for x in HASHTAGS_ANTIGAS}:
                dono["hashtags_filtrar_plataformas"] = True
    global_selo = arq.get("selo_serie") if isinstance(arq.get("selo_serie"), dict) else None
    falhou = False
    for c in lista(arq):
        cid = c["id"]
        if c.get("tipo") not in TIPOS:
            c["tipo"] = _tipo_migrado(cid, temas.get(cid))
        for k in LEGADO["opcoes"]:
            if k not in c or (k != "atraso_narracao_s" and not isinstance(c.get(k), bool)):
                c[k] = _opcao_antiga(arq, cid, k)
        if not isinstance(c.get("lote"), dict):
            lg = LEGADO["lote"]
            hs = horarios_validos(arq.get("horarios", lg["horarios"]))
            c["lote"] = {"cortes": _int_ou(arq.get("cortes_por_lote"), lg["cortes_por_lote"], 1, 20),
                         "longos": _int_ou(arq.get("cortes_longos"), lg["cortes_longos"], 0, 20),
                         "duracao_longa_min": _float_ou(arq.get("duracao_longa_min"), lg["duracao_longa_min"]),
                         "horarios": hs if hs is not None else list(lg["horarios"]),
                         "reserva": _int_ou(arq.get("cortes_reserva"), lg["cortes_reserva"], 0, 10)}
        if not isinstance(c.get("identidade"), dict):
            li = LEGADO["identidade"]
            c["identidade"] = {"nome": str(arq.get("nome_canal", li["nome_canal"]) or ""),
                               "arroba": str(arq.get("arroba", li["arroba"]) or ""),
                               "marca_dagua": str(arq.get("marca_dagua", li["marca_dagua"]) or ""),
                               "tela_final": bool(arq.get("usar_tela_final", li["usar_tela_final"]))}
        if "estilo_legenda" not in c:
            c["estilo_legenda"] = LEGADO["estilo_legenda"].get(cid, "padrao")
        if "estilo_gancho" not in c:
            c["estilo_gancho"] = LEGADO["estilo_gancho"].get(cid, "atual")
        if global_selo and not isinstance(c.get("selo_serie"), dict):
            c["selo_serie"] = config.selo_serie(dict(config.PADRAO, **arq), cid)
        # regras: o canal do Danilo lia o regras.md principal do app; os outros, o próprio (vazio se faltava)
        destino = config.regras_do_canal(cid)
        try:
            if not destino.exists():
                destino.parent.mkdir(parents=True, exist_ok=True)
                if cid == "danilo":
                    if config.REGRAS.exists():
                        shutil.copy2(config.REGRAS, destino)
                    else:
                        config.gravar_atomico(destino, "")
                else:
                    config.gravar_atomico(destino, "")
        except OSError:
            falhou = True                      # segue com os outros canais; a versão NÃO é gravada
    if falhou:
        # migração pela metade: o que já mudou fica no `arq` (em memória e, se alguma tela salvar, no disco), mas
        # sem "versao_canais" a próxima leitura tenta copiar as regras de novo (tudo aqui é idempotente)
        return False
    arq["versao_canais"] = VERSAO_CANAIS
    return True


def _tipo_migrado(cid: str, tema_antigo) -> str:
    """Tipo do canal de um PC antigo. O canal "danilo" é sempre Motorista (era o canal de motorista do app, qualquer
    que fosse o tema escolhido). Tema "motorista" = Motorista. Tema "auto" (detectar pela fala) só conta como
    Motorista no canal "danilo": num outro canal ele não diz nada sobre o conteúdo (podia ser cortes de live), e o
    tema "auto" continua valendo na seleção sem IA de qualquer jeito (temas[id] não muda). O resto: Vlog."""
    if cid == "danilo" or tema_antigo == "motorista":
        return "motorista"
    return TIPO_PADRAO


def _int_ou(v, padrao: int, a: int, b: int) -> int:
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return padrao
    return min(max(n, a), b)


def _float_ou(v, padrao: float) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return padrao
    return x if x == x and 30.0 <= x <= 600.0 else padrao


def para_ui(cfg: dict, cid: str) -> dict:
    """O canal como a tela usa: nome, tipo (e o que ele mostra), regras do lote, identidade e estilo padrão."""
    c = canal(cfg, cid) or {"id": cid, "nome": cid}
    t = tipo(cfg, cid)
    leg, gan = estilo_padrao(cfg, cid)
    return {"id": cid, "nome": str(c.get("nome") or cid), "tipo": t, "tipo_nome": TIPOS[t]["nome"],
            "recursos": recursos(cfg, cid), "lote": lote(cfg, cid), "identidade": sem_provisorio(identidade(cfg, cid)),
            "estilo_legenda": leg, "estilo_gancho": gan, "padrao": cid == canal_padrao(cfg)}
