"""Acervo do Destaq Cut: acha meme, som, efeito pronto, animação ou emoji pelo que a pessoa escreveu.

buscar("risadinha") casa nome, etiqueta e sinônimos (sem acento, no plural, no diminutivo, com gíria e erro de
digitação) em cinco fontes: memes da biblioteca, efeitos prontos, sons do app, animações e emojis. O que foi recusado
("fora") nunca aparece. caminho(origem, ref) devolve o arquivo com segurança (a rota do núcleo usa).

Python puro no topo: memes, efeitos_prontos, animacoes e config só são importados dentro das funções.
"""
from __future__ import annotations

import re
import unicodedata

ORIGENS = ("meme", "pronto", "som", "animacao", "emoji")
MIDIAS = ("video", "imagem", "som")
EXT_MIDIA = {".wav", ".m4a", ".mp3", ".aac", ".ogg", ".opus", ".flac", ".webm", ".mp4", ".mov", ".mkv", ".png", ".jpg",
             ".jpeg", ".webp", ".gif"}             # o que "arquivo" aceita de dentro da pasta do projeto
ROTA = "/api/destaq/acervo/{}/{}/arquivo"
SONS_APP = {"pop": ("Pop", 0.09), "ding": ("Ding (sininho)", 1.1), "whoosh": ("Whoosh (vuuush)", 0.45)}
EMOJIS = {"carro": "Carro", "caveira": "Caveira", "cem": "Cem pontos", "chorando_de_rir": "Chorando de rir",
          "choro": "Choro", "coracao": "Coração", "dinheiro": "Dinheiro", "fogo": "Fogo", "olhos": "Olhos",
          "palmas": "Palmas", "pare": "Pare", "pensando": "Pensando", "raiva": "Raiva", "risada": "Risada",
          "susto": "Susto", "vergonha": "Vergonha"}

# Um assunto por linha: como a pessoa fala, etiquetas das bibliotecas que servem, o que já vem no app e o assunto
# vizinho (só quando falta o próprio). A chave é a etiqueta devolvida; as dez primeiras são as dos memes.
ASSUNTOS = {
    "risada": {"fala": ["risada", "risadinha", "riso", "rir", "rindo", "gargalhada", "gargalhando", "engraçado",
                        "kkk", "haha", "rs", "comédia", "zoeira", "zoação", "piada", "hilário", "morrendo de rir",
                        "laugh"],
               "etiquetas": ["risada", "comedia"], "app": [("emoji", "chorando_de_rir"), ("emoji", "risada")]},
    "choque": {"fala": ["choque", "chocado", "susto", "assustado", "assustador", "espanto", "surpresa", "uau", "wow",
                        "caraca", "caramba", "eita", "nossa", "nossa senhora", "explosão", "explodir", "meu deus",
                        "omg", "que isso", "boom", "impacto", "soco", "porrada", "pancada", "batida forte", "bum",
                        "queixo caído"],
               "etiquetas": ["choque", "impacto", "surpresa", "revelacao"],
               "app": [("emoji", "susto"), ("som", "whoosh")]},
    "fail": {"fala": ["fail", "erro", "errou", "errei", "errado", "queda", "caiu", "cair", "caindo", "tombo",
                      "fracasso", "deu ruim", "vacilo", "vacilou", "mancada", "burrada", "perdeu", "triste",
                      "trombone", "se ferrou", "se fudeu", "fudeu", "ferrou", "lascou", "se lascou", "que burro",
                      "derrota", "decepção"],
             "etiquetas": ["fail", "erro", "queda"], "app": [("emoji", "caveira")], "vizinho": "vergonha"},
    "vergonha": {"fala": ["vergonha", "vergonhoso", "vergonha alheia", "mico", "constrangedor", "constrangimento",
                          "climão", "clima chato", "sem graça", "silêncio", "awkward", "cringe"],
                 "etiquetas": ["vergonha", "silencio"], "app": [("emoji", "vergonha"), ("emoji", "olhos")],
                 "vizinho": "fail"},
    "grilo": {"fala": ["grilo", "cri cri", "cricket"], "etiquetas": ["silencio"],
              "app": [("emoji", "vergonha"), ("emoji", "olhos")], "vizinho": "vergonha"},
    "dinheiro": {"fala": ["dinheiro", "grana", "pix", "cash", "moeda", "caixa registradora", "registradora", "nota",
                          "bufunfa", "din din", "faturamento", "faturou", "lucro", "cha ching", "ka ching", "rico",
                          "reais", "money", "pagamento", "gorjeta", "tutu", "verdinha"],
                 "etiquetas": ["dinheiro", "cash", "moeda"], "app": [("emoji", "dinheiro"), ("som", "ding")],
                 "vizinho": "vitoria"},
    "vitoria": {"fala": ["vitória", "venceu", "ganhou", "ganhei", "conseguiu", "consegui", "bateu a meta", "meta",
                         "sucesso", "comemoração", "comemorando", "celebração", "festa", "parabéns", "torcida",
                         "tadá", "tcharam", "gol", "campeão", "mandou bem", "deu certo", "corneta", "airhorn",
                         "fogos de artifício"],
                "etiquetas": ["vitoria", "celebracao", "sucesso", "torcida", "meta", "acerto", "fogos"],
                "app": [("emoji", "palmas"), ("som", "ding"), ("emoji", "cem")]},
    "confusao": {"fala": ["confusão", "confuso", "não entendi", "como assim", "hã", "huh", "ué", "oxe", "perdido",
                          "bugou", "travou", "dúvida"],
                 "etiquetas": ["confusao"], "app": [("emoji", "pensando"), ("emoji", "olhos")]},
    "suspense": {"fala": ["suspense", "tensão", "tenso", "tan tan tan", "mistério", "misterioso", "dramático",
                          "drama", "medo", "terror", "to be continued", "continua", "dun dun", "expectativa", "rufar",
                          "tambor"],
                 "etiquetas": ["suspense", "gancho"], "app": [("emoji", "olhos"), ("som", "whoosh")]},
    "raiva": {"fala": ["raiva", "bravo", "puto", "irritado", "nervoso", "ódio", "estressado", "pistola", "bolado",
                       "furioso", "emotional damage", "xingando"],
              "etiquetas": ["raiva"], "app": [("emoji", "raiva")]},
    "tchau": {"fala": ["tchau", "tchauzinho", "adeus", "até mais", "falou valeu", "fui", "despedida", "bye",
                       "até logo", "vazei"],
              "etiquetas": ["tchau"], "app": []},
    "aplauso": {"fala": ["aplauso", "aplaudindo", "palmas", "palma", "plateia", "bate palma"],
                "etiquetas": ["aplauso"], "app": [("emoji", "palmas")], "vizinho": "vitoria"},
    "transicao": {"fala": ["transição", "whoosh", "swoosh", "vush", "vuuush", "vento", "chicote"],
                  "etiquetas": ["whoosh", "transicao"], "app": [("som", "whoosh")]},
    "ideia": {"fala": ["ideia", "ding", "sino", "campainha", "plim", "blim", "notificação", "acertou", "certo"],
              "etiquetas": ["ding", "ideia", "acerto"], "app": [("som", "ding")]},
    "texto": {"fala": ["pop", "ploc", "clique", "click", "mouse", "estalo", "bolha"],
              "etiquetas": ["pop", "clique", "texto"], "app": [("som", "pop")]},
    "glitch": {"fala": ["glitch", "chiado", "tv velha", "vhs", "interferência", "defeito na tela", "robô", "hacker"],
               "etiquetas": ["glitch", "vhs", "tecnologia"], "app": []},
    "fogo": {"fala": ["fogo", "chama", "incêndio", "pegando fogo", "queimando", "brabo", "hype"],
             "etiquetas": ["fogo", "hype"], "app": [("emoji", "fogo")]},
    "foto": {"fala": ["foto", "fotografia", "câmera", "obturador", "flash", "print", "selfie"],
             "etiquetas": ["foto", "print"], "app": []},
    "carro": {"fala": ["carro", "trânsito", "uber", "volante", "farol"],
              "etiquetas": ["carro", "transito"], "app": [("emoji", "carro")]},
    "buzina": {"fala": ["buzina", "buzinada", "buzinando", "bibi", "fonfom"], "etiquetas": ["transito"],
               "app": [("emoji", "carro")]},
    "pulo": {"fala": ["boing", "pulo", "pular", "pulando", "mola", "desenho animado"], "etiquetas": ["pulo", "comedia"],
             "app": [("som", "pop")]},
    "clima": {"fala": ["fumaça", "névoa", "neblina", "poeira", "partícula", "brilho", "faísca", "bokeh", "luzes"],
              "etiquetas": ["fumaca", "poeira", "particulas", "brilho", "faisca", "bokeh", "clima"], "app": []},
    "contagem": {"fala": ["contagem", "contagem regressiva", "contador", "cronômetro", "relógio", "timer"],
                 "etiquetas": ["contador"], "app": []},
    "choro": {"fala": ["choro", "chorando", "chorar", "tristeza", "lágrima", "violino"], "etiquetas": [],
              "app": [("emoji", "choro")], "vizinho": "fail"},
    "amor": {"fala": ["amor", "coração", "apaixonado", "beijo", "amei", "carinho"], "etiquetas": [],
             "app": [("emoji", "coracao")]},
    "morte": {"fala": ["morri", "morreu", "morto", "caveira", "esqueleto"], "etiquetas": [],
              "app": [("emoji", "caveira")], "vizinho": "fail"},
    "atencao": {"fala": ["olho", "olha isso", "olhando", "atenção", "de olho"], "etiquetas": [],
                "app": [("emoji", "olhos")]},
    "pare": {"fala": ["pare", "para tudo", "stop", "proibido", "alto lá"], "etiquetas": ["pausa"],
             "app": [("emoji", "pare")]},
    "cem": {"fala": ["cem", "100", "nota dez", "perfeito", "top demais"], "etiquetas": [], "app": [("emoji", "cem")]},
}
# Animações do app: nomes que a pessoa usa além do nome do catálogo.
FALA_ANIMACAO = {"contador_rs": ["contador de dinheiro", "valor subindo", "dinheiro subindo", "contando dinheiro"],
                 "seta": ["seta", "flecha", "apontando"], "circulo": ["círculo", "bolinha", "rodinha", "destacar"],
                 "curte_segue": ["curte", "curtir", "segue", "seguir", "like", "me segue", "deixa o like"],
                 "sininho": ["sininho", "ativa o sininho", "notificações"],
                 "moldura_rec": ["rec", "gravando", "moldura", "câmera gravando", "filmadora"]}

# Palavras que só dizem o tipo de coisa pedida; as outras não dizem nada para a busca.
PEDE_MIDIA = {"som": ["som", "barulho", "áudio", "barulhinho", "efeito sonoro", "ruído"],
              "imagem": ["imagem", "foto", "figurinha", "figura", "sticker", "emoji", "emote"],
              "video": ["vídeo", "clipe", "gif"]}
VAZIAS = set("a o as os um uma uns umas de da do das dos com sem que e em no na nos nas pra para por pro meu "
             "minha aquele aquela aquilo esse essa isso este esta tipo bem mais muito ai aqui ali la quando eu "
             "ele ela bota botar poe pôr coloca colocar insere inserir adiciona taca manda quero queria algum "
             "alguma meme cara carinha mano mana mlk velho veio vei galera gente pfv favor memes efeito efeitos "
             "sonoro reacao tocar toca toque me se the of sound".split())


# Erro de digitação só é adivinhado para estas: com a lista toda, "cadeira" virava caveira e "caminho", carinho.
CORRIGIVEIS = ("risada gargalhada susto surpresa choque impacto vergonha constrangedor dinheiro registradora "
               "fracasso vitória parabéns comemoração torcida confusão suspense mistério aplauso palmas transição "
               "whoosh swoosh vush explosão buzina campainha").split()
ETIQUETA_FRACA = {"noite"}            # cenário do vídeo, não o assunto: "noite" trazia luzes de carro
NAO_DIMINUTIVO = set("carinho caminho vizinho vizinha sozinho sozinha ninho golfinho galinha cozinha farinha rainha "
                     "campainha sardinha bainha marinha adivinha espinho moinho pinho focinho".split())


# ---------------------------------------------------------------- palavras
def _palavras(txt) -> list:
    """Minúsculas, sem acento nem pontuação, uma a uma."""
    t = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", t)


def _raiz(p: str) -> str:
    """Tira plural, diminutivo, aumentativo e a vogal do fim: risadas, risadinha e risadona viram "risad". Palavra curta
    fica com a vogal ("cara", "caro" e "carro" são coisas diferentes) e "carinho", "galinha"... não são diminutivos."""
    if re.fullmatch(r"(k{2,}|(ha){2,}h?|(he){2,}h?|rs(rs)*)", p):
        return "kkk"
    p = re.sub(r"([rs])\1{2,}", r"\1\1", p)                  # "errrou" -> errou
    p = re.sub(r"(.)\1{2,}", r"\1", p)                       # "riiisada", "vuuush"
    if len(p) > 4 and p.endswith("oes"):
        p = p[:-3] + "ao"
    elif len(p) > 3 and p.endswith("s") and not p.endswith("ss"):
        p = p[:-1]
    p = "erro" if p == "error" else p                        # "windows error"
    if p in NAO_DIMINUTIVO:
        return p
    for fim in ("zinho", "zinha"):
        if p.endswith(fim) and len(p) - 5 >= 3:
            base = p[:-5]
            return base[:-1] + "m" if base.endswith("n") else _vogal(base)          # sonzinho -> som
    if p.endswith(("inho", "inha")) and len(p) >= 6:
        base = p[:-4]
        base = base[:-2] + {"gu": "g", "qu": "c"}[base[-2:]] if base[-2:] in ("gu", "qu") else base   # foguinho -> fogo
        return _vogal(base + p[-1])
    for fim in ("zao", "ona", "ao"):
        if p.endswith(fim) and len(p) - len(fim) >= 4:
            return p[:-len(fim)]
    return _vogal(p)


def _vogal(p: str) -> str:
    return p[:-1] if len(p) > 5 and p[-1] in "aeo" else p


def _raizes(txt) -> tuple:
    return tuple(_raiz(p) for p in _palavras(txt))


def _uma_letra(a: str, b: str) -> bool:
    """As duas começam igual e diferem em uma letra (outra, faltando, sobrando) ou em duas vizinhas trocadas?"""
    if a[0] != b[0] or abs(len(a) - len(b)) > 1:
        return False
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:] \
        or (a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])


def _tem(frase: tuple, dentro: tuple) -> bool:
    n = len(frase)
    return bool(n) and any(dentro[i:i + n] == frase for i in range(len(dentro) - n + 1))


_FALAS = {a: [_raizes(f) for f in d["fala"]] for a, d in ASSUNTOS.items()}
_VAZIAS = {_raiz(p) for v in VAZIAS for p in _palavras(v)} | VAZIAS
_PEDE = {m: [_raizes(f) for f in fs] for m, fs in PEDE_MIDIA.items()}
_CONHECIDAS = sorted({r for p in CORRIGIVEIS for r in _raizes(p)})


def _entender(texto: str) -> dict:
    """{"chaves": raízes que importam, "toda": a frase em raízes, "assuntos": [do mais certo ao menos],
    "pede": midia}."""
    toda = _raizes(texto)
    pede = next((m for m, fs in _PEDE.items() if any(_tem(f, toda) for f in fs)), None)
    tipo = {r for fs in _PEDE.values() for f in fs for r in f}
    chaves = [r for r in toda if r not in _VAZIAS and r not in tipo] or [r for r in toda if r not in _VAZIAS]

    def achar(raizes: tuple) -> list:
        nota = {}
        for a, falas in _FALAS.items():
            acertos = [(len(f), -raizes.index(f[0])) for f in falas if _tem(f, raizes)]
            if acertos:                                      # frase mais longa; empate: o que foi dito primeiro
                nota[a] = max(acertos)
        return sorted(nota, key=lambda a: nota[a], reverse=True)

    so_tipo = not [r for r in toda if r not in _VAZIAS and r not in tipo]
    assuntos = achar(tuple(toda) if so_tipo else tuple(r for r in toda if r not in tipo))
    if not assuntos:                                         # erro de digitação: "rizada", "dinhero"
        assuntos = achar(tuple(next((c for c in _CONHECIDAS if len(r) >= 5 and _uma_letra(r, c)), r) for r in toda))
    return {"chaves": chaves, "toda": toda, "assuntos": assuntos, "pede": pede}


# ---------------------------------------------------------------- itens das cinco fontes, no mesmo formato
def _ficha(origem, ref, nome, midia, dur, url, etiquetas=(), baixado=True, status="aprovado", proprio=False,
           **mais) -> dict:
    return dict({"origem": origem, "ref": ref, "nome": nome, "midia": midia, "dur": dur, "url": url,
                 "etiquetas": list(etiquetas), "baixado": baixado, "status": status, "proprio": proprio}, **mais)


def _dos_memes() -> list:
    from .. import memes
    try:
        lista = memes.biblioteca()["memes"]
    except memes.ArquivoPreso:                               # Windows segurando o arquivo: sem memes desta vez
        return []
    return [_ficha("meme", m["id"], m["nome"], m["tipo"], m["duracao"] or (1.5 if m["tipo"] == "imagem" else None),
                   m["arquivo_url"], m["tags"], m["baixado"], m["status"], m["proprio"], titulo=m.get("titulo") or "",
                   destaque=bool(m.get("em_alta") or m.get("classico")), baixando=m.get("baixando")) for m in lista]


def _dos_prontos() -> list:
    from .. import efeitos_prontos
    out = []
    for i in efeitos_prontos.itens():
        midia = "som" if i["categoria"] == "sons" else "video"
        if midia == "video" and i["baixado"]:
            arq = efeitos_prontos.caminho_arquivo(i["id"])
            midia = "imagem" if arq and arq.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") else "video"
        out.append(_ficha("pronto", i["id"], i["nome"], midia, i["duracao"], i["arquivo_url"], i["etiquetas"],
                          i["baixado"], i["status"], i["proprio"], modo=i["modo"], fundo=i["fundo"],
                          categoria=i["categoria"], baixando=i["baixando"]))
    return out


def _do_app() -> list:
    from .. import animacoes
    out = [_ficha("som", r, nome, "som", dur, ROTA.format("som", r)) for r, (nome, dur) in SONS_APP.items()]
    out += [_ficha("emoji", r, nome, "imagem", 1.5, ROTA.format("emoji", r)) for r, nome in EMOJIS.items()]
    out += [_ficha("animacao", a["id"], a["nome"], "video", a["dur"] or 3.0, ROTA.format("animacao", a["id"]))
            for a in animacoes.CATALOGO]
    return out


def _todos() -> list:
    out = []
    for fonte in (_dos_memes, _dos_prontos, _do_app):
        try:
            out += fonte()
        except Exception:  # noqa: BLE001  (uma biblioteca com problema não derruba a busca das outras)
            continue
    return out


# ---------------------------------------------------------------- busca
def _nota(x: dict, p: dict) -> float:
    """Quanto o item combina com o pedido (0 = nada): nome, etiqueta, sinônimo e assunto vizinho, nessa ordem."""
    nome, titulo = _raizes(x["nome"]), _raizes(x.get("titulo"))
    if x["origem"] == "animacao":
        falas = [_raizes(f) for f in FALA_ANIMACAO.get(x["ref"], [])]
        if any(_tem(f, p["toda"]) for f in falas):
            return 95.0
    chaves = p["chaves"]
    if not chaves:
        return 0.0
    parte = sum(1 for c in chaves if c in nome) / len(chaves)
    nota = 0.0
    if parte == 1:
        nota = 100.0 + (6 if nome == tuple(chaves) else 0)
    elif titulo and all(c in titulo for c in chaves):
        nota = 75.0
    etqs = [_raizes(e) for e in x["etiquetas"]]
    if any(e[:1] and e[0] in chaves and e[0] not in ETIQUETA_FRACA for e in etqs):
        nota = max(nota, 80.0)
    for k, assunto in enumerate(p["assuntos"]):
        d = ASSUNTOS[assunto]
        desce = min(k, 3) * 6
        no_nome = any(len(f[0]) >= 4 and _tem(f, nome) for f in _FALAS[assunto] if f)
        if no_nome:
            nota = max(nota, 55.0 - desce)
        for j, e in enumerate(d["etiquetas"]):
            if _raizes(e) in etqs:
                nota = max(nota, 70.0 - min(j, 4) * 3 - desce + 6 * no_nome)
                break
        viz = d.get("vizinho")
        if viz and any(_raizes(e) in etqs for e in ASSUNTOS[viz]["etiquetas"]):
            nota = max(nota, 15.0 - desce / 3)
    # só parte do nome bate ("buzina de caminhão" x "Buzina de erro"): sozinho não vale, só desempata quem já serve
    return nota + 10 * parte if 0 < nota < 90 else nota


def _refs(usados) -> set:
    """Aceita refs soltas, "origem/ref", (origem, ref) ou os próprios itens do projeto."""
    out = set()
    for u in usados or ():
        if isinstance(u, dict):
            u = u.get("ref")
        elif isinstance(u, (tuple, list)):
            u = u[-1] if u else ""
        out.add(str(u or "").split("/")[-1])
    return out


def _publico(x: dict, com_ganho: bool = True) -> dict:
    d = {k: x[k] for k in ("origem", "ref", "nome", "midia", "dur", "url")}
    if com_ganho:
        from . import midia_item
        d["ganho_db"] = midia_item.ganho_item(x)
    return d


TUDO_MAX = 60


def _publicos(itens: list) -> list:
    """Vários itens com o ganho. Som ainda não medido custa um ffmpeg: medem-se alguns ao mesmo tempo."""
    if len(itens) < 2:
        return [_publico(x) for x in itens]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as fila:
        return list(fila.map(_publico, itens))


def _neste_pc(midia: str | None, usados: set) -> list:
    itens = [x for x in _todos() if x["baixado"] and x["status"] != "fora"
             and (midia not in MIDIAS or x["midia"] == midia)]
    itens.sort(key=lambda x: (x["ref"] in usados, x["origem"] not in ("meme", "pronto"), not x["proprio"],
                              x["status"] != "aprovado"))
    return _publicos(itens[:TUDO_MAX])


def buscar(texto: str, midia: str | None = None, usados=(), limite: int = 3) -> dict:
    """{"q", "etiqueta", "opcoes": prontas para usar, "para_baixar": combinam mas não estão neste PC, "reserva": o que
    já vem no app sobre o assunto, "enviar": true}. midia: "som" | "video" | "imagem" (None = o que o texto pedir, ou
    tudo). usados: o que o projeto já tem (desce na lista). O que foi recusado nunca aparece.
    Texto vazio: até TUDO_MAX itens que já estão neste PC, os da pessoa e os aprovados primeiro."""
    if not _palavras(texto):
        return dict(q=str(texto or ""), etiqueta=None, opcoes=_neste_pc(midia, _refs(usados)), para_baixar=[],
                    reserva=[], enviar=True)
    p = _entender(texto)
    quer = midia if midia in MIDIAS else p["pede"]
    usados, limite = _refs(usados), max(int(limite), 0)
    quer_app = bool(set(p["toda"]) & {_raiz("emoji"), _raiz("emote"), _raiz("figurinha")}) or quer == "imagem"
    prontas, baixar, do_app = [], [], {}
    for ordem, x in enumerate(_todos()):
        if x["status"] == "fora" or (quer and x["midia"] != quer):
            continue
        if x["origem"] in ("som", "emoji"):
            do_app[(x["origem"], x["ref"])] = x
        nota = _nota(x, p)
        if x["origem"] == "emoji" and not quer_app:          # emoji só é resposta quando pediram; senão, é a reserva
            continue
        if x["origem"] == "som" and nota < 100:
            continue
        if x["origem"] == "emoji" and nota < 100:            # "figurinha de risada": vale o assunto também
            temas = [r for a in p["assuntos"] for o, r in ASSUNTOS[a]["app"] if o == "emoji"]
            nota = 60.0 - temas.index(x["ref"]) if x["ref"] in temas else 0.0
        if nota <= 0:
            continue
        nota += (8 if x["proprio"] else 0) + (5 if x["status"] == "aprovado" else 0) + (1 if x.get("destaque") else 0)
        nota -= 40 if x["ref"] in usados else 0
        (prontas if x["baixado"] else baixar).append((-nota, ordem, x))
    prontas.sort(key=lambda n: n[:2])
    baixar.sort(key=lambda n: n[:2])
    opcoes = _publicos([x for _, _, x in prontas[:limite]])
    ja = {(o["origem"], o["ref"]) for o in opcoes}
    reserva = []
    for a in p["assuntos"][:2]:
        for chave in ASSUNTOS[a]["app"]:
            if chave in do_app and chave not in ja and len(reserva) < limite:
                ja.add(chave)
                reserva.append(_publico(do_app[chave]))
    return {"q": str(texto or ""), "etiqueta": p["assuntos"][0] if p["assuntos"] else None, "opcoes": opcoes,
            "para_baixar": [_publico(x, com_ganho=False) for _, _, x in baixar[:limite]], "reserva": reserva,
            "enviar": True}


# ---------------------------------------------------------------- um item: ficha e arquivo
def info(origem: str, ref: str) -> dict | None:
    """Ficha de um item: {origem, ref, nome, midia, dur, url, ganho_db, etiquetas, baixado, status, estado...}; None se
    não existe. estado: "pronto" | "esperando" (baixando) | "falta" (não está neste PC) | "fora" (recusado)."""
    origem, ref = str(origem or ""), str(ref or "")
    if origem not in ORIGENS or not re.fullmatch(r"[A-Za-z0-9_\-]{1,64}", ref):
        return None
    fonte = {"meme": _dos_memes, "pronto": _dos_prontos}.get(origem, _do_app)
    x = next((i for i in fonte() if i["origem"] == origem and i["ref"] == ref), None)
    if x is None:
        return None
    estado = ("fora" if x["status"] == "fora" else "pronto" if x["baixado"]
              else "esperando" if x.get("baixando") else "falta")
    return dict(x, **_publico(x, com_ganho=estado == "pronto"), estado=estado)


def _do_projeto(ref: str, projeto):
    """Arquivo de mídia dentro da pasta do projeto, ou None. `ref` pode ter subpasta ("gravacoes/fala.wav")."""
    from pathlib import Path
    if (not projeto or not 0 < len(ref) <= 200 or {"", ".."} & set(ref.split("/"))
            or re.search(r'[\\:*?"<>|\x00-\x1f]', ref) or Path(ref).suffix.lower() not in EXT_MIDIA):
        return None
    try:
        base = Path(projeto).resolve()
        arq = (base / ref).resolve()
        arq.relative_to(base)
        return arq if arq.is_file() else None
    except (OSError, ValueError):
        return None


def caminho(origem: str, ref: str, projeto=None):
    """Path do arquivo de {origem}/{ref}, ou None (não existe, não foi baixado ou foi recusado). `ref` é só um nome:
    com barra, dois pontos ou ".." nem é procurado, e o arquivo tem de estar dentro da pasta da própria biblioteca.
    animacao: a prévia em vídeo (gerada na primeira vez; pode levar alguns segundos).
    "arquivo" (gravação, foto que a pessoa mandou): só com `projeto`, a pasta do projeto, e só mídia dentro dela."""
    origem, ref = str(origem or ""), str(ref or "")
    if origem == "arquivo":
        return _do_projeto(ref, projeto)
    if origem not in ORIGENS or not re.fullmatch(r"[A-Za-z0-9_\-]{1,64}", ref):
        return None
    from .. import config
    try:
        if origem == "som":
            from .. import sfx
            arq, base = (sfx.caminho(ref) if ref in SONS_APP else None), config.SFX
        elif origem == "emoji":
            arq, base = (config.EMOJIS / f"{ref}.png" if ref in EMOJIS else None), config.EMOJIS
        elif origem == "animacao":
            from .. import animacoes
            arq, base = (animacoes.previa(ref) if ref in animacoes.POR_ID else None), config.CACHE
        elif origem == "meme":
            from .. import memes
            m = memes.um(ref)
            arq = memes.caminho_arquivo(ref) if m and m["status"] != "fora" else None
            base = memes.pasta_arquivos()
        else:
            from .. import efeitos_prontos
            i = efeitos_prontos.usavel(ref)
            arq, base = (efeitos_prontos.caminho_arquivo(ref) if i else None), efeitos_prontos.pasta_arquivos()
        if arq is None or not arq.is_file():
            return None
        arq.resolve().relative_to(base.resolve())
        return arq
    except Exception:  # noqa: BLE001  (arquivo preso, link para fora da pasta, prévia que falhou: não tem arquivo)
        return None
