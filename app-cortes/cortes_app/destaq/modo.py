"""Leitura do chat ANTES de procurar ação: o que é texto da pessoa e de que JEITO a frase foi dita.

1. `proteger`: o texto que é para escrever ("escreve aqui: apaga a música") vira um pedaço entre aspas, que ninguém lê
   como comando.
2. `negar`: todo jeito de dizer que não ("nunca", "evita", "deixa de", "corta não") vira um "não" na frente do verbo.
3. `retratou` / `classificar`: a pessoa voltou atrás? É ordem, dúvida, condição, pergunta ou conversa para depois?

Só palavras e posições; quem decide o que fazer é o `interprete.py`. Python puro."""
from __future__ import annotations

import re

from . import vocabulario as V

ORDEM, EDUCADO, DUVIDA, CONDICAO, PERGUNTA, HISTORICO, DEPOIS = (
    "ordem", "educado", "duvida", "condicao", "pergunta", "historico", "depois")
_ESCRITA = {"escrito", "escrita", "dizendo", "escrevendo"}
_NOME_TEXTO = {"texto", "titulo", "frase", "letreiro", "mensagem", "dizeres", "escrita", "textinho"}


_APARENCIA = {"em", "com", "bem", "letra", "letras", "grande", "grandes", "pequeno", "pequena", "pequenas", "gigante",
              "enorme",
              "cor", "maiuscula", "maiusculo", "ai", "la", "assim", "no", "topo", "meio", "canto", "embaixo",
              "centro", "de", "negrito"}


def _acao(t) -> str:
    return V.ACAO.get(t.c, "") if t.k == "pal" else ""


def _inf(t) -> bool:
    return bool(_acao(t)) and t.n[-1:] == "r"


def forte(toks: list, i: int) -> bool:
    """Em `i` começa outro pedido: verbo de comando com um alvo que o app conhece logo depois?"""
    if i >= len(toks) or not _acao(toks[i]):
        return False
    for t in toks[i + 1:i + 6]:
        if t.k == "pont" and t.c != ",":
            return False
        if t.c in V.OBJETO or t.c in V.REACAO or t.k in ("tempo", "aspas"):
            return True
    return False


# ------------------------------------------------------------------ 1. o texto da pessoa
def inicio_do_texto(toks: list) -> tuple | None:
    """(primeiro pedaço do texto, veio depois de dois pontos?) quando a frase manda escrever e o texto não tem aspas."""
    grito = V.gritos(toks)
    if any(t.k == "aspas" for t in toks):
        return None
    for i, t in enumerate(toks[:-1]):
        antes = toks[:i]
        if t.k == "pont" and ":" in t.orig and i + 1 not in grito:
            pede = any(_acao(x) == "escrever" or x.c in _NOME_TEXTO | _ESCRITA for x in antes) or [
                x.c for x in antes] in (["legenda"], ["a", "legenda"]) or any(_acao(x) == "por"
                                                                      for x in antes) and not any(
                x.c in V.OBJETO for x in antes)
            if pede and not any(_acao(x) in ("tirar", "cortar", "deixar") for x in antes):
                return i + 1, True
    for i, t in enumerate(toks[:-1]):
        if i in grito:
            return None
        antes, prox = {_acao(x) for x in toks[:i]}, toks[i + 1]
        pula = i + 1
        while pula < len(toks) - 1 and pula not in grito and (toks[pula].c in _APARENCIA or toks[pula].c in V.CORES):
            pula += 1                                      # "escreve em letra grande tira o pé"
        if _acao(t) == "escrever" and pula > i + 1 and _acao(toks[pula]):
            return pula, False
        cola = t.c in _ESCRITA or t.c in ("frase", "mensagem") and i and toks[i - 1].c in ("a", "uma") and (
            {"por", "escrever"} & antes) or _acao(t) == "escrever"
        if cola and not {"tirar", "cortar", "deixar", "corrigir"} & antes and i + 1 not in grito and (
                _acao(prox) and prox.c not in ("mais", "da", "dah") or prox.c in ("nao", "nunca")):
            return i + 1, False                            # "bota escrito tira o olho", "escreve não corta"
    return None


def proteger(toks: list, frase: str, ler, descascar) -> list:
    """Troca o texto que a pessoa mandou escrever por um pedaço entre aspas. `ler(toks)` acha os "quandos"."""
    achou = inicio_do_texto(toks)
    if not achou:
        return toks
    a, dois_pontos = achou
    b = len(toks)
    for k in range(a + 1, len(toks)):                      # o texto acaba onde começa outro pedido
        t = toks[k]
        if t.k == "pont" and (t.c in ("\n", ";") or not dois_pontos and t.c in (".", "!", "?")):
            b = k
            break
        if t.c in ("e", ",", ".") and forte(toks, k + 1 + (toks[k + 1].c == "e" if k + 1 < len(toks) else 0)) and (
                not dois_pontos or t.c == "."):
            b = k
            break
    sub = toks[a:b]
    spans = [(s["i"], s["j"]) for s in ler(sub) if s["i"] and _explicito(sub, s)]
    if len(spans) > 1:                                     # "corta essa AGORA aqui": o momento é só o último
        spans = [x for x in spans if sub[x[0]].c != "agora" or x == spans[-1]]
    y = len(sub)
    if dois_pontos:                                        # só sai do fim o momento dito com todas as letras
        while spans and spans[-1][1] == y:
            y = spans.pop()[0]
    else:
        y = descascar([(t.c or "«").replace(" ", "") for t in sub], spans)[1]
    while y > 1 and sub[y - 1].k == "pont":
        y -= 1
    if y < 1:
        return toks
    ini, fim = sub[0].ini, sub[y - 1].fim
    return toks[:a] + [V.Tok(frase[ini:fim], "", "", ini, fim, "aspas")] + toks[a + y:]


def _explicito(sub: list, s: dict) -> bool:
    """O momento foi dito com todas as letras ("quando eu falar X", "em 1:20", "aqui", "no começo")?"""
    q = s["q"]
    if q["tipo"] != "ponto":
        return False
    return q["ancora"]["em"] in ("tempo", "agulha", "inicio", "fim", "origem") or not q.get("nome")


# ------------------------------------------------------------------ 2. jeitos de dizer não
def _nao(t) -> "V.Tok":
    return V.Tok("não", "nao", "nao", t.ini, t.ini, "pal")


_JAMAIS = {("jeito", "nenhum"), ("maneira", "nenhuma"), ("forma", "alguma"), ("forma", "nenhuma"),
           ("hipotese", "alguma"), ("hipotese", "nenhuma"), ("maneira", "alguma")}


_JEITO_DE_FALAR = (("me", "faz", "um", "favor"), ("faz", "um", "favor"), ("faz", "favor"), ("se", "liga"),
                   ("olha", "so"), ("presta", "atencao"), ("quer", "dizer"), ("pensando", "bem"),
                   ("deixa", "eu", "te", "falar"), ("deixa", "eu", "falar"), ("deixa", "eu", "te", "explicar"),
                   ("deixa", "eu", "explicar"), ("deixa", "eu", "ver"), ("vou", "te", "falar"), ("o", "seguinte"),
                   ("eh", "o", "seguinte"), ("e", "o", "seguinte"), ("fala", "serio"))
_REJEITA = {"gostei", "gosto", "curti", "curto", "gostando", "curtindo", "aguento", "suporto", "gostou"}


def _limpar(toks: list) -> list:
    """Tira o que é só jeito de falar: "me faz um favor", "não esquece de", "não gostei da música, tira"."""
    out, i, n = [], 0, len(toks)

    def c(k):
        return toks[k].n if 0 <= k < n and toks[k].k == "pal" and toks[k].orig[-1:].islower() else ""
    while i < n:
        if c(i) == "aqui" and c(i - 1) in ("vendo", "olhando", "assistindo", "pensando"):
            i += 1
            continue
        if i == 0 and c(0) in ("agora", "entao", "ai", "dai", "olha", "bom") and n > 2 and (_acao(toks[1]) or c(1) in (
                "eu", "quero", "vamos", "nao", "pode")) or c(i) == "na" and c(i + 1) == "verdade":
            i += 1 + (c(i) == "na")                        # "agora acelera…": é começo de conversa, não é "aqui"
            i += i < n and toks[i].k == "pont"
            continue
        if (i == 0 or i == 1 and c(0) in ("ai", "ah", "eh", "ih", "opa")) and c(i) in ("nao",
                "n") and i + 2 < n and toks[i + 1].k == "pont" and toks[i + 1].c in (",", ".") and (
                _acao(toks[i + 2]) or c(i + 2) in ("sem", "o", "a", "em", "quero")):
            i += 2                                         # "não, volta o som": responde ao que veio antes
            continue
        idioma = next((x for x in _JEITO_DE_FALAR if tuple(c(i + j) for j in range(len(x))) == x), None)
        if idioma:
            i += len(idioma)
        elif c(i) == "nao" and c(i + 1) in ("deixa", "deixe", "esquece", "esqueca") and c(i + 2) == "de" and i + 3 < n \
                and _inf(toks[i + 3]):                     # "não deixa de cortar" é para cortar
            i += 3
        elif c(i) == "nao" and (c(i + 1) in _REJEITA or c(i + 1) in ("to", "estou") and c(i + 2) in _REJEITA) and any(
                _acao(t) in ("tirar", "cortar") for t in toks[:i] + toks[i + 2:]):
            i += 2 + (c(i + 1) in ("to", "estou"))
            i += c(i) in ("mais", "muito")
        else:
            if c(i) in ("e", "nao") and c(i + (c(i) == "e")) == "nao" and out:
                k = i + 1 + (c(i) == "e")                  # "vermelho e não amarelo", "embaixo, não em cima"
                k += c(k) in ("o", "a", "em", "no", "na", "de")
                if k < n - 1 and toks[k + 1].k == "pont" and c(i) == "nao" and (toks[k].c in V.CORES
                                                                      or toks[k].c in V.GRANDE
                                                                               or toks[k].c in V.LUGAR_TELA):
                    i = k + 2                              # "embaixo, não em cima, o texto X"
                    out = out[:-1] if out[-1].k == "pont" else out
                    continue
                if k == n - 1 and (toks[k].c in V.CORES or toks[k].c in V.GRANDE or toks[k].c in V.LUGAR_TELA):
                    break
            v = next((k for k in range(i + 1, min(n, i + 5)) if _acao(toks[k])), 0) if c(i) == "nao" else 0
            if v and c(i + 1) in ("e", "eh") and v + 1 < n and toks[v + 1].k == "pont" and c(v + 2) in ("e", "eh",
                                                                      "mas"):
                i = v + 2                                  # "não é pra tirar, é pra aumentar"
                continue
            out.append(toks[i])
            i += 1
    return out


def negar(toks: list) -> list:
    if any(t.k == "pal" and t.orig.islower() for t in toks) and not all(t.k == "aspas" for t in toks):
        toks = _limpar(toks) or toks
    out, i, n, grito = [], 0, len(toks), V.gritos(toks)

    def c(k):
        return toks[k].n if 0 <= k < n and toks[k].k == "pal" else ""
    while i < n:
        t = toks[i]
        if t.k != "pal" or i in grito:
            out.append(t)
            i += 1
            continue
        if i == 0 and n > 1 and t.n in ("ah", "eh", "oh", "hum", "ih", "ixi", "aham", "opa") and t.orig != "é" or \
                t.n == "eu" and c(i - 1) == "que" and c(i - 2) in ("sera", "acha") or t.n == "claro" and (
                c(i - 1) == "ah" or i + 1 < n and toks[i + 1].c == ",") and i < 2 or t.n == "ne" and i == n - 1 and c(
                i - 1) not in ("o", "os", "a", "palavra", "de", "tira", "corta"):
            # "ah, corta…", "será que eu corto", "ah claro, …", "… né": só jeito de falar
            i += 1
            continue
        perto = next((k for k in range(i + 1, min(n, i + 5)) if _acao(toks[k])), None)
        if perto and (t.n in ("nunca", "jamais", "ninguem", "evita", "evite", "evitar", "proibido", "proibida")
                      or t.n == "nem" and perto == i + 1):
            out.append(_nao(t))
            i += 1
        elif t.n in ("deixa", "deixe", "para", "pare", "nada") and c(i + 1) == "de" and i + 2 < n and _inf(toks[i + 2]):
            out.append(_nao(t))                            # "deixa de cortar", "para de cortar", "nada de cortar"
            i += 2
        elif t.n in ("de", "sob", "em") and (c(i + 1), c(i + 2)) in _JAMAIS:
            out.append(_nao(t))
            i += 3
        elif t.n in ("vez", "inves") and c(i + 1) == "de" and i + 2 < n and _inf(toks[i + 2]) and any(
                _acao(x) for x in toks[i + 3:]):
            if out and out[-1].c in ("em", "ao"):          # "em vez de cortar de 1:00 a 1:10, acelera"
                out.pop()
            i += 3
        elif _acao(t) and c(i + 1) == "nao" and (i + 2 >= n or toks[i + 2].k == "pont" or c(i + 2) in (
                "a", "o", "os", "as", "isso", "essa", "esse", "viu", "ta", "hein", "por", "deixa")):
            out += [_nao(t), t]                            # "corta não", "tira não a música"
            i += 2
        else:
            out.append(t)
            i += 1
    return out


_VOLTA_ATRAS = re.compile(
    r"^(nao |mas |ah |ops |opa |pera |perai |espera |alias |melhor |na verdade )*"
    r"(mentira|brincadeira|brinks|zoeira|melhor nao|mudei de ideia|esquece|esquecer|deixa (pra la|quieto|assim|baixo)|"
    r"nao precisa|nao faz|cancela|deixa|(nao|pera|perai|espera|calma)(?= $))( |$)")
_DA_VOLTA = {"nao", "isso", "mais", "viu", "ta", "melhor", "tudo", "faz", "deixa", "como", "assim", "quieto", "la",
             "nada",
             "mentira", "brincadeira", "brinks", "zoeira", "mudei", "ideia", "esquece", "pra", "precisa", "cancela",
             "ops",
             "pera", "perai", "espera", "calma", "alias", "verdade", "na", "baixo"} | V.ENCHE


def _antes_nao(toks: list, k: int) -> bool:
    a, b = (toks[k - 1] if k else None), (toks[k - 2] if k > 1 else None)
    return bool(a and (a.c == "nao" or a.k != "pont" and b and b.c == "nao"))


def retratou(toks: list) -> bool:
    """"corta de 1:00 a 1:10, mentira, não corta": pediu e voltou atrás na mesma frase."""
    toks = [t for t in toks if t.k != "aspas"]
    verbos = [(k, _acao(t), _antes_nao(toks, k)) for k, t in enumerate(toks) if _acao(t)]
    if len(verbos) > 1 and verbos[-1][2] and any(a == verbos[-1][1] and not neg for _k, a, neg in verbos[:-1]) and sum(
            t.k == "pal" for t in toks[verbos[-1][0]:]) < 4:
        return True                                        # "tira a música… pensando bem, não tira"
    for i in range(1, len(toks)):
        if toks[i].k != "pal" or not any(_acao(t) for t in toks[:i]):
            continue
        if toks[i].n not in ("mentira", "brincadeira", "brinks", "zoeira", "mudei") and toks[i - 1].k != "pont":
            continue
        cauda = [t for t in toks[i:] if t.k != "pont"]
        if _VOLTA_ATRAS.match(" ".join(t.n for t in cauda) + " ") and all(
                t.n in _DA_VOLTA or t.c in _DA_VOLTA or _acao(t) and k and cauda[k - 1].c == "nao"
                for k, t in enumerate(cauda)):
            return True
    return False


# ------------------------------------------------------------------ 3. de que jeito foi dito
_PERG = re.compile(r"^(e |ai |mas |entao |ei |oi )*(como|o ?que acontece|por ?que|quem(?! "
                   r"sabe)|quant[oa]s?|onde fica) ")
_COND = re.compile(r"(^| )(se|caso|antes de) ")
_SE_EDUCADO = re.compile(r"(^| )(ve|veja|olha|confere) se |(^| )se (der|puder|possivel|for possivel|quiser|nao "
                         r"for|conseguir|achar|tiver como|eu falar) ")
_DUV = re.compile(
    r"(^| )(sera|talvez|quem sabe|de repente|acho que|acho melhor|to pensando|tava pensando|estava pensando|pensei|"
    r"pensando|nao sei|e se|era pra|vale a pena|que tal|(voce |ce |vc )?acha (que|melhor|bom)|(voce|ce|vc) "
    r"acha|devia|deveria|na duvida|fosse voce|"
    r"(falou|falaram|disse|disseram|pediu|pediram|mandou|mandaram|sugeriu) (pra|para|que)|pra ver) ")
_SERIA = re.compile(r"(^| )(seria|ficaria|fica) (\w+ )?(bom|legal|melhor|interessante|massa|ruim)( |$)")
# "pode…?", "consegue…?", "dá pra…?": ordem disfarçada de pergunta
_EDUCADO = re.compile(r"(^| )(pode|podem|posso|podemos|podia|daria pra|da pra|tem como|consegue|conseguiria|poderia) ")
_CENA_DEPOIS = re.compile(r"^(eu |a gente )?(mandar|pedir|quiser|precisar|disser|terminar|acabar tudo)( |$)|"
                          r"(ficar|tiver|estiver) pront[oa]")
_DEPOIS = re.compile(r"^((depois|outra hora|ja ja) (eu|a gente|nois)|amanha|mais tarde|um dia|outro dia|semana que "
                     r"vem) ")
_VAI_SER = re.compile(r"(^| )(vou|ia|quero|queria|pretendo|penso) .*(depois|mais tarde|amanha|outra hora|outro dia) $")


def sem_a_condicao(toks: list, frase: str) -> str:
    """"se eu não gostar, tira a música" -> "tira a música"; "" se o "se" não abre a frase."""
    if not toks or toks[0].c not in ("se", "caso") and not (toks[0].c in ("e", "mas", "ai") and toks[1:2]
                                                            and toks[1].c == "se"):
        return ""
    k = next((k for k, t in enumerate(toks) if k > 1 and (_acao(t) or t.k == "pal" and t.c in V.PASSADO
                                                          and t.n.endswith("ava"))
              and not _antes_nao(toks, k) and toks[k - 1].c not in ("eu", "gente")), None)
    if k is None:
        return ""
    a = next((j for j in range(k - 1, 1, -1) if toks[j].k == "pont"), None)
    resto = frase[toks[a + 1 if a else k].ini:]
    if not _acao(toks[k]):                                 # "se eu fosse você tirava a música"
        inf = next((w for w, x in V.ACAO.items() if x == V.PASSADO[toks[k].c] and w[:3] == toks[k].c[:3]), "")
        resto = inf + frase[toks[k].fim:]
    return resto if resto.strip() != frase.strip() else ""


def cena_depois(spans: list) -> dict | None:
    """"quando eu mandar", "quando ficar pronto": não é um momento do vídeo, é uma condição."""
    return next((s for s in spans if (s["q"].get("ancora") or {}).get("em") == "cena" and _CENA_DEPOIS.search(
        " ".join(V.norma(w) for w in s["q"]["ancora"]["texto"].split()))), None)


def classificar(toks: list, spans: list) -> str:
    """O jeito da frase inteira. Vale a parte mais incerta: errar para o lado de perguntar não estraga nada."""
    ancoras = [(s, s["q"].get("ancora") or {}) for s in spans]
    dentro = {k for s, a in ancoras if a.get("em") in ("fala", "cena") for k in range(s["i"], s["j"])} | V.gritos(toks)
    partes: list = [[[], ""]]
    for k, t in enumerate(toks):
        if t.k == "pont" and t.c in (",", ".", ";", "?", "!", "\n"):
            partes[-1][1] = t.c
            partes.append([[], ""])
        elif k not in dentro and t.k != "aspas":
            partes[-1][0].append(t)
    partes = [(p, f) for p, f in partes if p]
    if re.search(r"(^| )o ?que (acontece|aconteceria) ", " ".join(t.n for t in toks) + " "):
        return PERGUNTA
    if len(partes) == 1 and re.match(r"(ontem |quase |ja |outro dia )+(eu |a gente )?\w+ ", " ".join(
            t.n for t in partes[0][0]) + " ") and any(t.k == "pal" and t.c in V.PASSADO
                                                      for t in partes[0][0][:4]) and not any(
            _acao(t) for t in partes[0][0]):
        return DEPOIS                                      # "quase apaguei o texto": só está contando
    jeitos, espera = [], False
    if len(partes) == 1 and len(partes[0][0]) > 3 and _DEPOIS.match(" ".join(t.n or "." for t in partes[0][0]) + " "):
        return DEPOIS                                      # "mais tarde eu tiro a legenda"
    for p, fim in partes:
        s = " ".join(t.n or "." for t in p) + " "
        v = next((k for k, t in enumerate(p) if _acao(t) and not (k and p[k - 1].c in ("o", "a", "um", "uma"))), None)
        cond = bool(_COND.search(s)) and not _SE_EDUCADO.search(s)
        if v is None:
            espera = espera or cond                        # "se ficar ruim, corta…": vale para o verbo que vem
            if len(partes) == 1 and "errad" not in s and any(t.k == "pal" and t.c in V.PASSADO for t in p) and re.match(
                    r"(e |mas )?(voce|ce|quem|por ?que) ", s):
                return HISTORICO
            continue
        antes = " ".join(t.n or "." for t in p[:v]) + " "
        if _PERG.match(antes):
            jeitos.append(PERGUNTA)
        elif _DEPOIS.match(antes) or _VAI_SER.search(s):
            jeitos.append(DEPOIS)
        elif (_DUV.search(antes) or _SERIA.search(s)) and not (_EDUCADO.search(antes)
                                                               and re.search(r"(^| )sera que ", antes)):
            jeitos.append(DUVIDA)
        elif not (espera or cond) and _EDUCADO.search(antes):
            jeitos.append(EDUCADO)                         # inclusive "será que dá pra botar um zoom?"; "?" sozinho não
        else:
            jeitos.append(CONDICAO if espera or cond else ORDEM)
    for x in (CONDICAO, DUVIDA, EDUCADO):
        if x in jeitos:
            return x
    return jeitos[0] if len(set(jeitos)) == 1 else ORDEM
