"""Conversa em volta dos pedidos do chat: resposta falada a um cartão aberto, qual pedido desfazer e perguntas do app.

Nada aqui mexe no vídeo: só diz qual opção ou qual pedido a pessoa apontou. Python puro."""
from __future__ import annotations

import re

from . import vocabulario as V

NUMEROS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8,
           "nove": 9, "dez": 10}
_SIM = set("sim s ss pode isso ok okay okey manda beleza blz bora vai claro confirma confirmo confirmar confirmado "
           "fechou "
           "certo certeza positivo quero faz fazer perfeito exato aplica aplicar aceito aceita uhum aham simbora "
           "demorou "
           "joia show bele isto".split())
_NAO = set("nao n nn nenhum nenhuma cancela cancelar esquece deixa nada negativo nops".split())
_ENFEITE = set("por favor pfv pf mano mn cara vei ai entao viu ta to la com ser mesmo ver sim o a e eh esse essa ja "
               "agora "
               "isso acho bala delas deles dessas desses obrigado obrigada valeu moco querido querida ne tudo bem pra "
               "mim que assim quieto melhor quero "
               "mais "
               "precisa la ha essa eu tambem".split())
_FRACO = {"isso", "quero", "certo", "vai", "faz", "ta"}

# verbo da resposta -> operações que ele confirma ("pode cortar" num cartão de corte)
_VERBO_DA_OP = {
    "cortar": ("trecho.cortar", "fala.riscar", "pausas."), "tirar": ("apagar", "trecho.cortar", "fala.riscar",
                                                                     "legenda."),
    "por": ("inserir",), "escrever": ("texto.inserir",), "deixar": ("mudar", "definir"),
                "acelerar": ("efeito.", "pausas."),
    "riscar": ("fala.riscar",), "devolver": ("devolver",), "mutar": ("volume.",)}


def palavras(texto) -> list:
    return [w for w in (V.norma(x) for x in re.sub(r"[,.;!?…]+", " ", str(texto or "")).split()) if w]


def _tempo(texto: str) -> float | None:
    m = re.search(r"(?<!\d)(?:(\d+):)?(\d{1,2}):(\d{2})(?!\d)", texto)
    if m:
        return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return None


def _do_verbo(w: str, ops: list) -> bool:
    return any(c in str(o.get("op")) for c in _VERBO_DA_OP.get(V.ACAO.get(w, ""), ()) for o in ops)


def _palavras_da_opcao(o: dict) -> set:
    tudo = " ".join(str(o.get(c) or "") for c in ("rotulo", "antes", "achado", "depois"))
    for x in o.get("ops") or []:
        tudo += " " + " ".join(str(x.get(c) or "") for c in ("nome", "texto", "estilo", "jeito"))
    return set(palavras(tudo))


def _qual_opcao(ws: list, texto: str, resposta: dict) -> str | None:
    ops = [o for o in resposta.get("opcoes") or [] if isinstance(o, dict) and o.get("id")]
    if not ops:
        return None
    ids, n = [o["id"] for o in ops], len(ops)
    frase = " ".join(ws)
    igual = [o["id"] for o in ops if palavras(o.get("rotulo")) == palavras(texto)]
    if len(igual) == 1:
        return igual[0]
    # "apaga os dois", "tira todos", "pode ser os três": o verbo na frente não escolhe nada
    sem_verbo = list(ws)
    while len(sem_verbo) > 1 and (sem_verbo[0] in V.ACAO or sem_verbo[0] in ("pode", "quero", "sim", "isso", "e")):
        sem_verbo.pop(0)
    curta = re.sub(r" (mesmo|entao|ai|por favor|textos?|sons|zooms?|videos?|itens)$", "", " ".join(sem_verbo))
    if re.fullmatch(r"(em |nas |as |os |nos )*(todas?|todos|tudo|ambas|ambos)( os| as)?( elas| eles)?", curta):
        return "todas" if resposta.get("todas") else None
    conta = re.fullmatch(r"(em |nas |nos |tod[oa]s )*(as|os|nas|nos|ambos|ambas) (duas|dois|tres|quatro|cinco)", curta)
    if conta:                                              # "os dois" de três: qual fica de fora? Pergunta de novo
        return "todas" if NUMEROS[conta.group(3)] == n and resposta.get("todas") else None
    m = re.fullmatch(r"(so |somente )?[oa] (?:de|do) (baixo|cima)", " ".join(sem_verbo))
    if m:                                                  # na lista; se os dois estão juntos na tela, pergunta de novo
        ts = sorted(o["final"] for o in ops if isinstance(o.get("final"), (int, float))) or sorted(
            t for t in (_tempo(str(o.get("rotulo") or "").split(" ·")[0]) for o in ops) if t is not None)
        if len(ts) == n and all(b - a > 5 for a, b in zip(ts, ts[1:])):
            return ids[-1 if m.group(2) == "baixo" else 0]
        return None
    t = _tempo(texto)
    if t is not None:
        perto = [o["id"] for o in ops if isinstance(o.get("final"), (int, float)) and abs(o["final"] - t) < 1.01]
        return perto[0] if len(perto) == 1 else None
    cores = {V.CORES[w] for w in ws if w in V.CORES}       # "deixa branca mesmo"
    da_cor = [o["id"] for o in ops if o.get("cor") in cores]
    if len(cores) == len(da_cor) == 1 and all(w in V.CORES or w in V.ENCHE or w in _ENFEITE or w in (
            "deixa", "bota", "poe", "coloca", "usa", "cor") for w in ws):
        return da_cor[0]
    # não é escolha: nada muda sem a pessoa dizer qual
    if frase in ("qualquer uma", "qualquer um", "tanto faz"):
        return None
    lig = {"so", "somente", "o", "a", "os", "as", "do", "da", "de", "opcao", "numero", "na", "no", "ser", "foi",
                "que", "tem", "fala",
           "aquele", "aquela", "um", "uma", "vez", "essa", "esse", "em", "com", "pra", "eh"} | _ENFEITE
    if resposta.get("tipo") == "baixar":                   # "pode baixar" com várias: não diz qual
        lig |= {"baixa", "baixar", "baixe", "download"}
    cont = [w for w in ws if w not in lig and w not in _SIM and not _do_verbo(w,
                                                                      [x for o in ops for x in o.get("ops") or []])]
    if n == 3 and cont == ["meio"]:
        return ids[1]
    if len(cont) == 1 or not cont and len(ws) == 1:
        w = cont[0] if cont else ws[0]
        if ws[0] in ("as", "os") and w in NUMEROS:         # "as duas" de três: qual das duas não entra?
            return None
        k = V.ORDINAIS.get(w) or (int(w) if w.isdigit() else NUMEROS.get(w))
        if k:
            return ids[k - 1 if k > 0 else k] if abs(k) <= n else None
    if not cont:
        return None
    casam = [o["id"] for o in ops if all(w in _palavras_da_opcao(o) for w in cont)]
    return casam[0] if len(casam) == 1 else None


_ASSIM = re.compile(r"(nao |entao |ah )*(deixa|pode deixar|deixar) (\w+ ){0,3}(assim|assim mesmo|como "
        "(ta|esta|tava|estava|era)|do jeito que "
                    r"(ta|esta|tava|estava|era)|quiet[oa]|em paz)")
_LARGA = re.compile(r"(ah |entao |melhor |nao |pode |ta |nem )*(deixa\w*|esquece|larga mao|cancela\w*|(nao|nem|n) "
        "(precisa|quero)|"
                    r"(precisa|quero) nao)( (pra la|pra depois|quieto|baixo|assim|assim mesmo|como "
                            "(ta|esta|tava|estava)|do jeito que "
                    r"(ta|esta|tava|estava)|isso|ai|entao|mais|mano|nao|nada|la|por "
                            "favor|(mexer|tirar|cortar|fazer|botar|colocar|"
                    r"mudar|por)( nada| isso| mais)?))*")


_RECUSA = re.compile(r"(ah |entao |melhor |prefiro |acho que |nao |hum )*((nao|n|nem) (quero|precisa|preciso)\b.*|"
                     r"(deixa |fica |melhor |prefiro |quero |pode ser |pode deixar )*sem( .*)?|"
                     r"deixa (pra la|quieto|assim|isso|como).*|esquece.*|nao (deixa|mantem|pode deixar|fica com) "
                             ".*|melhor nao.*|precisa nao.*|quero nao.*)")
# o que enche a recusa sem pedir nada: "deixa, …", "ah não, …", "…, valeu", "…, tá bom assim"
_SO_ENCHE = re.compile(
        r"((ah|ai|entao|nao|n|nem|deixa|ta|bom|valeu|obrigad[oa]|brigad[oa]|mano|cara|olha|sabe|hum|eh|e|pensando|bem|"
                       r"melhor|assim|mesmo|por|enquanto|agora|quer|dizer|ok|beleza|blz|tudo|certo|otimo|mais|ja|"
                       r"desisto|desisti|cancela|pode|deixar|isso|de|boa|gostei|sim|vlw|legal|la|pra|depois|vejo) ?)+")
_RECUSA_MAIS = re.compile(
        r"(ah |ai |entao |acho |eu |que |mano |cara |olha |pensando bem |na verdade |bem |agora |hoje |"
                          r"por enquanto |ja |deixa |mas |nao |tambem )*"
                          r"((nao|n|nem) (quero|queria|precisa\w*|preciso|carece|vou querer|vai precisar|faz "
                                  r"falta)\b.*|"
                          r"(deixa |fica |melhor |prefiro |quero |vai |pode ser |pode deixar |e )*sem( .*)?|"
                          r"(deixa|larga) (pra la|quieto|mao|de mao|pra depois|em "
                                  r"paz)\b.*|(esquece|desisto|desisti|cancela)\b.*|"
                          r"(melhor|precisa|quero|preciso) (que )?nao\b.*|dispenso\b.*|"
                          r"(nenhum|nenhuma|nada)( \w+)?|nada de .*|nao faz (questao|nada)\b.*|"
                          r"(deixa|larga|esquece) (\w+ ){1,4}(pra la|de lado|quiet[oa]|em paz)|"
                          r"nao "
                                  r"(tir\w+|bot\w+|coloc\w+|poe|ponha|mex\w+|cort\w+|escrev\w+|mud\w+|troc\w+|apag\w+|adicion\w+)\b"
                          r"(?!.*\d) .*|(?!(ok|sim|pode|ta|isso|bom|beleza|claro) nao$)"
                          r"(?!.*\b(aqui|ali|ai|ess[ae]|est[ae]|\d+|primeir[oa]|segund[oa]|terceir[oa]|ultim[oa])\b)"
                          r"(\w+ ){1,5}nao)|(?!.*\b(?<!acho )que\b)(\w+ ){1,4}(nao|nem) "
                                  r"(quero|precisa|preciso|carece|faz falta)\b.*")
_CORTA_FRASE = re.compile(r"[,.;!…]+|\s+(?:mas|s[oó] que|por[eé]m)\s+", re.I)


def nega_a_pergunta(texto: str) -> bool:
    """"não bota", "ok não" com uma PERGUNTA aberta: fecha. Num cartão, "não corta" pode ser "não, corta"."""
    return "?" not in texto and not re.search(r"[\"“]", texto) and not texto.strip(" .!").isupper() and bool(
                re.fullmatch(
        r"(ok )?nao( (tira|bota|coloca|poe|mexe|corta|escreve|muda|troca|apaga))?", " ".join(_partes(texto))))


def _tem_ordem(parte: str) -> bool:
    """O pedaço manda fazer outra coisa? "e tira a música" manda; "não precisa botar música" não."""
    return any(w in V.ACAO and w not in ("deixa", "deixar") for w in re.findall(r" e (?=(\w+))", parte))


def _partes(texto: str) -> list:
    texto = re.sub(r"(?i)^\s*(n[aã]o),\s*(?=(deixa|mant[eé]m|fica com)\b)", r"\1 ", texto)      # "não, deixa os textos"
    return [p for p in (" ".join(V.norma_frase(x)) for x in _CORTA_FRASE.split(texto)) if p]


# "já tem música", "aqui já botei": a pessoa explica por que não precisa
_JA = re.compile(r"(?!.*\b(quando|onde|hora)\b).*\bja "
        r"(tem|tinha|esta|ta|chega|basta|bot\w+|coloq\w+|pus|fiz|escrevi|vi|foi|era|deu)\b.*")


def _e_recusa(p: str) -> bool:
    return p == "deixa" or bool(_RECUSA.fullmatch(p) or _RECUSA_MAIS.fullmatch(p) or _JA.fullmatch(p))


def _e_fala(texto: str) -> bool:
    """Pergunta, texto entre aspas ou em maiúsculas não são recusa."""
    return "?" not in texto and not re.search(r"[\"“]", texto) and not texto.strip(" .!").isupper()


def tem_recusa(texto: str) -> bool:
    """Alguma parte da frase recusa? ("deixa, …", "não precisa", "sem música", "já tem", "esquece isso e …")"""
    return _e_fala(texto) and any(map(_e_recusa, _partes(texto)))


# o que sobra depois da recusa e ainda escolhe alguma coisa: "não, a segunda", "não quero esse, quero o DEPOIS"
_AINDA_ESCOLHE = re.compile(
        r".*\b(\d+|primeir[oa]|segund[oa]|terceir[oa]|quart[oa]|ultim[oa]|outr[oa]|tod[oa]s|" + "|".join(
    sorted(map(re.escape, V.CORES))) + r")\b.*|(eu )?(quero|prefiro) .+")


def ordem_depois(texto: str) -> str:
    """O pedido novo que vem DEPOIS da recusa, com verbo e coisa claros: "esquece isso e bota um zoom em 1:20"."""
    if not tem_recusa(texto):
        return ""
    ini, recusou = 0, False
    for m in list(re.finditer(r"[,.;!…]+(?!\d)|\s+(?:mas|s[oó] que|por[eé]m|e|ent[aã]o)\s+", texto, re.I)) + [None]:
        parte = texto[ini:m.start() if m else len(texto)]
        ws = [w for w in V.norma_frase(parte) if w not in ("e", "entao", "agora", "ai", "so", "mas")]
        if recusou and pedido_inteiro(re.sub(r"(?i)^(\s*(e|ent[aã]o|agora|a[ií]|s[oó]|mas)\s+)+", "", parte)):
            return re.sub(r"(?i)^(\s*(e|ent[aã]o|mas|a[ií])\s+)+", "", texto[ini:]).strip()
        recusou = recusou or bool(ws) and (_e_recusa(" ".join(ws)) or ws[0] in ("nao", "deixa", "esquece"))
        ini = m.end() if m else ini
    return ""


_SEM_COISA = V.ENCHE | V.PRONOME | V.ARTIGO | {"nada", "nao", "nem", "isso", "isto", "assim", "aqui", "ali", "la",
        "ai", "quieto",
                                              "mesmo", "agora", "qualquer", "coisa", "algo", "dele", "dela", "deles"}


def pedido_inteiro(texto: str) -> bool:
    """Verbo de ação na frente e uma coisa própria depois ("bota um zoom", "tira a música"). "tira ela", "deixa" não."""
    ws = V.norma_frase(texto)
    while ws and ws[0] not in V.ACAO and ws[0] in V.ENCHE | {"quero", "queria", "pode"}:
        ws.pop(0)
    if not ws or ws[0] not in V.ACAO:
        return False
    coisas = [w for w in ws[1:] if w not in _SEM_COISA]
    # "deixa a legenda amarela" muda; "deixa a legenda" não
    if V.ACAO[ws[0]] == "deixar" and ws[0].startswith("deix"):
        return len(coisas) > 1 or bool(coisas) and bool(set(ws) & {"mais", "menos", "sem"})
    return bool(coisas or re.search(r"[A-ZÀ-Ú]{2}|[\"“]", texto))              # "escreve OI"


def recusa(texto: str) -> bool:
    """A resposta só recusa, sem outro pedido claro: "deixa, não precisa de música", "não precisa, já tem som ali"."""
    if not tem_recusa(texto) or ordem_depois(texto):
        return False
    return not any(_AINDA_ESCOLHE.fullmatch(p) for p in _partes(texto) if not _e_recusa(p)) and not any(
        map(_tem_ordem, _partes(texto)))


_DE_RECUSAR = _SEM_COISA | set(V.OBJETO) | set(V.ACAO) | set(
    "sem precisa preciso quero queria quer querer vou vai deixa esquece desisti desisto cancela melhor pensando bem "
            "verdade "
    "obrigado obrigada valeu dispenso questao faz ja tem mais mim acho carece nenhum nenhuma quieto pra bom otimo "
            "hoje texto "
    "ideia historia botei coloquei pus fiz escrevi "
    "mexer mexe disso nisso dessa desse titulos textos frase titulo lado paz mao larga cima enquanto tava gostei "
            "hum faz falta".split())


def pede_texto(resposta) -> bool:
    """A pergunta aberta é "O que eu escrevo?"?"""
    g = resposta.get("guardado") if isinstance(resposta, dict) else None
    return bool(re.match(r"(escreve|titulo) (meu @ )?…|troca o texto pra …", str((g or {}).get("frase") or "")))


# recusa clara em qualquer pergunta ou cartão: deixar a coisa como está, mudar de ideia ou pular
_RABO_FICA = (r"( (ai|aqui|la|assim|quieto|quieta|mesmo|sim|sem|inteiro|inteira|todo|toda|em paz|entao|ficar|no "
        "video|onde (ta|esta)|no lugar|por enquanto|"
              r"(como|do jeito que) (ta|esta|tava|estava)))*")
_COISA_FICA = (r"(el[ea]s?|iss?[oa]|tudo|o que (ta|tem|esta)|(o|a|os|as|ess[ea]s?|est[ea]s?|aquel[ea]) \w+"
               r"( d[aeo]l[ea]| d[eoa] (la|\w+))?)")
_CLARA = re.compile(
    r"(e |eu |entao |melhor |acho |que |bem |ainda |mas |prefiro |vou |pode |quero |vamos |so )*"
    r"((deix(a|ar|e|o)|mant(em|er|enha|enho)|segura|conserva)( " + _COISA_FICA + r")?" + _RABO_FICA + r"|"
    r"(" + _COISA_FICA + r" )?(tem que |vai |pode |precisa |deve |ainda )?(fica\w*|fique\w*|continu\w+|permanece)( "
            "" + _COISA_FICA
    + r")?" + _RABO_FICA + r"|"
    r"(eu )?(mudei|mudo|troquei) de ideia.*|repensei.*|me arrependi.*|(pula|pular|passa|passo|proxima)( "
            "(essa|esse|isso|essa (parte|"
    r"pergunta)))?|(depois|outra hora|mais tarde)( (eu )?(vejo|penso|decido|resolvo|faco|escolho|digo))?|"
    r"(ainda |eu )*(vou|deixa eu|preciso|quero|to|estou|tenho que) (pensa\w*|ver|decidi\w*|resolver)( "
            "(melhor|depois|nisso|isso|um pouco|"
    r"ainda|com calma|antes))*|(nao|nem) (decidi|resolvi|pensei|escolhi)( (ainda|nisso|direito))*|"
    r"para|volta|chega|sei la|nao sei( (ainda|direito|nao|bem))+|nem sei( .*)?|(eu )?(me )?esqueci( "
            ".*)?|(ta|esta|ficou) (bom|otimo|certo|legal)( (assim|"
    r"mesmo|do jeito que (ta|esta)|como (ta|esta)))+|(depois|mais tarde) (eu )?(penso|vejo|decido)( nisso| isso)?|"
    r"fica pra (depois|proxima|outra hora)|deixa (pra depois|sem)( \w+)?|"
    r"nao "
            "(corta|tira|apaga|mexe|muda|troca|bota|poe|coloca|baixa|escreve|remove|aplica|faz|faca|acelera|muta|precisa|quero|tire|corte)"
    r"( (nao|mais|nada|ainda|" + _COISA_FICA + r"))*)")


def recusa_clara(texto: str) -> bool:
    """"não, essa parte fica", "deixa ele", "mudei de ideia", "pula", "vou pensar": fecha qualquer pergunta."""
    if not _e_fala(texto) or re.search(r"\d", texto) or ordem_depois(texto):
        return False
    clara, nao = False, bool(re.match(r"(?i)\s*n[aã]o\b", texto))
    for p in _partes(re.sub(
                r"(?i)^\s*(n[aã]o|ah|hum|xi|ih|vish|vixe|eita|puts|poxa|pensando bem|na "
                        r"verdade|ali[aá]s|opa|pera|calma|bom|olha)\s*[,.]\s*", "",
                        texto)):
        p = re.sub(r"^((ah|hum|xi|ih|vish|vixe|eita|puts|poxa|olha|mano|cara|pensando bem|na verdade|eh|nao nao) )+",
                "", p)
        if any(w in V.ORDINAIS or w in V.CORES for w in p.split()) or _tem_ordem(p):
            return False
        if _CLARA.fullmatch(p) or _e_recusa(p):
            clara = True
        elif _TA_BOM.match("ah " + p):
            clara = clara or nao                           # "não, tá bom assim"
        elif not _SO_ENCHE.fullmatch(p):
            return False
    return clara


def recusa_o_texto(texto: str) -> bool:
    """Com "O que eu escrevo?" aberta: só recusa ("não precisa de texto", "deixa, já tem o do sítio"), ou pode ser o
    próprio texto ("não para", "sem medo")?"""
    ps = _partes(texto)
    if not _e_fala(texto) or not ps or re.match(r"nao para\b", ps[0]):
        return False
    if any(_CLARA.fullmatch(p) and not re.match(r"nao (?!sei)|(quero|vou|eu quero) ver", p) for p in ps):
        return True                                        # "mudei de ideia", "pula", "deixa ele"
    if re.fullmatch(r"(ta|esta|ficou) (bom|otimo|certo|legal)( (assim|mesmo|ja|do jeito que (ta|esta)|como "
            "(ta|esta)))+", ps[0]):
        return True                                        # "tá bom assim"
    if ps[0] in ("nao", "nao nao") and len(ps) > 1 and _TA_BOM.match("ah " + ps[1]):
        return True                                        # "não, tá bom assim"
    if any(_JA.fullmatch(p) and (re.match(r"nao |nem |deixa |esquece ", p) or set(p.split()) & set(
                V.OBJETO)) for p in ps):
        return True                                        # "deixa já tem o do sítio", "opa, já tinha texto"
    if any(_e_recusa(p) and all(w in _DE_RECUSAR for w in p.split()) for p in ps):
        return True
    return ps[0] in ("deixa", "esquece", "desisti", "cancela", "melhor nao", "nao precisa", "nem precisa",
                "nao quero") or all(
        w in _DE_RECUSAR for p in ps for w in p.split())


def larga(texto: str) -> bool:
    """"deixa", "nem precisa", "não quero mais", "deixa como tá": a pessoa desistiu da pergunta. Não é pedido nenhum."""
    n = re.sub(r" (ta|esta|ficou|tava) (bom|otimo|legal|certo|show|boa)( assim)?$", "", " ".join(V.norma_frase(texto)))
    if n in ("melhor sem", "deixa sem", "fica sem"):
        return True
    return _e_fala(texto) and n != "pode deixar" and bool(
        _LARGA.fullmatch(n) or _ASSIM.fullmatch(n))


_GESTO = re.compile("[👍👌✅👎❌][\U0001F3FB-\U0001F3FF\uFE0F]?")


# "não, o flash tá bom": gostou do que já tem
_TA_BOM = re.compile(
        r"(nao|nem|deixa|ah) .*\b(gostei|serve|(ta|esta|ficou) (\w+ "
                r")?(bom|boa|otim[oa]|cert[oa]|legal|lind[oa]))\b(?! mas)")


def responder_pendencia(resposta: dict, texto: str, ctx: dict | None = None) -> dict | None:
    """A resposta a um cartão aberto. Recusa que não escolheu nada nem pediu outra coisa sempre fecha."""
    if isinstance(resposta, dict) and isinstance(texto, str) and re.fullmatch(
            r"(desfaz|desfazer|desfaca|cancela|cancelar)( (isso|ai|esse|essa|por favor|mano|entao))*",
            " ".join(V.norma_frase(texto))):               # com cartão aberto, "desfaz" fecha o cartão
        volta = any(isinstance(b, dict) and b.get("id") == "desfazer" for b in resposta.get("botoes") or [])
        return {"opcao": "aplicar" if volta and V.norma(texto).startswith("desf") else "nao"}
    r = _responder(resposta, texto)
    if r is None and isinstance(resposta, dict) and isinstance(texto, str) and len(texto) <= 200 and not pede_texto(
            resposta) and (tem_recusa(texto) or _TA_BOM.match(" ".join(V.norma_frase(texto)))) and not ordem_depois(
                        texto):
        return {"opcao": "nao"}
    return r


def _responder(resposta: dict, texto: str) -> dict | None:
    """O que a pessoa respondeu a um cartão aberto: {"opcao": "aplicar" | "nao" | "todas" | "o1"…}. None = não é
    resposta a este cartão (pedido novo, ou não dá para ter certeza). "pode?" pergunta, não confirma."""
    if not isinstance(resposta, dict) or not isinstance(texto, str) or len(texto) > 200:
        return None
    resposta = {**resposta, **{c: [o for o in x if isinstance(o, dict)] if isinstance(x, list) else [] for c, x in (
        ("ops", resposta.get("ops")), ("opcoes", resposta.get("opcoes")))}}
    resposta["opcoes"] = [{**o, "ops": [x for x in o.get("ops") or [] if isinstance(x, dict)] if isinstance(
        o.get("ops") or [], list) else []} for o in resposta["opcoes"]]
    texto = _GESTO.sub(lambda m: " sim " if m.group()[0] in "👍👌✅" else " nao ", texto)
    if not pede_texto(resposta) and not re.search(r"[a-zà-ÿ\"“]", texto):
        texto = texto.lower()                              # tudo em maiúsculas é a mesma resposta
    ws, tipo = palavras(texto), resposta.get("tipo")
    if pede_texto(resposta) and not _e_fala(texto):        # "O que eu escrevo?" "\"não quero\"": é o texto
        return None
    escreve = pede_texto(resposta)
    fica = str((resposta.get("guardado") or {}).get("frase") or "") if isinstance(resposta.get("guardado"),
                dict) else ""
    # "O que fica no vídeo?" "essa parte fica": aí é a resposta
    if recusa_clara(texto) and not fica.startswith("deixa só") and (not escreve or recusa_o_texto(texto)):
        return {"opcao": "nao"}
    if (larga(texto) or recusa(texto)) and (not escreve or recusa_o_texto(
                texto)) or tipo == "completar" and nega_a_pergunta(texto) or " ".join(V.norma_frase(
                texto)) == "pode deixar":
        return {"opcao": "nao"}
    if re.fullmatch(r"(nao (era|eh|e|foi|quero) (bem )?(isso|esse|essa|assim)( nao)?|errado|ta errado|nada a ver|"
                    r"nao era isso que eu (queria|pedi))", " ".join(ws)) and tipo in (
            "confirmar", "escolher", "baixar"):
        return {"opcao": "nao"}
    if tipo == "confirmar" and re.fullmatch(r"(sim )?(pode )?(aplicar|aplica|faco assim|faz assim|faz isso|faca isso|"
                                            r"pode fazer|assim mesmo|pode ser)", " ".join(ws)):
        return {"opcao": "aplicar"}
    if not ws or "?" in texto:
        return None
    if all(w in _NAO | _ENFEITE for w in ws) and (ws[0] in _NAO or ws[:2] == ["melhor", "nao"] or set(ws) & (
            _NAO - {"nada", "deixa"}) or ws[-1] == "deixa"):
        return {"opcao": "nao"}
    nega = ws[0] in ("nao", "n")
    if nega and not re.match(r"\s*\w+\s*[,.;!]", texto):  # "não todas", "não o segundo": não diz o que quer
        return None
    contido = ws[1:] if nega else ws                       # "não, o segundo": o que vale é o segundo
    if tipo in ("nao_sei", "nao_achei") and resposta["opcoes"] and contido is ws and _tempo(texto) is None:
        op = _qual_opcao(ws, texto, resposta)              # "a primeira" das saídas prontas
        return {"opcao": op} if op else None
    if tipo == "escolher" or tipo == "baixar" and len(resposta.get("opcoes") or []) > 1:
        op = _qual_opcao(contido, texto, resposta)
        return {"opcao": op} if op else None
    if tipo in ("confirmar", "baixar") and contido is ws:
        ops = list(resposta.get("ops") or []) + [x for o in resposta.get("opcoes") or [] if isinstance(o, dict)
                                                 for x in o.get("ops") or []]
        verbos = [w for w in ws if w in V.ACAO and w not in _SIM and _do_verbo(w, ops) or tipo == "baixar" and w in (
            "baixa", "baixar", "baixe")]
        resto = [w for w in ws if w not in _SIM and w not in _ENFEITE and w not in verbos]
        diz = [w for w in ws if w in _SIM and not (w == "isso" and verbos)] + [
            w for w in ws[:1] if w == "ta" and ws[1:] in ([], ["bom"])]
        resto = [w for w in resto if w != "bom" or not diz]
        if not resto and (diz and len(ws) < 6 or verbos and len(ws) == 1):
            return {"opcao": "aplicar" if tipo == "confirmar" or not resposta.get("opcoes") else resposta[
                "opcoes"][0].get("id")}
    return None


# ------------------------------------------------------------------ qual pedido desfazer
_DO_NOME = {"corte": ("trecho.cortar", "fala.riscar", "trecho.aparar"), "musica": ("musica.",),
            "legenda": ("legenda.", "regra.definir"), "pausa": ("pausa",), "volume": ("volume.",),
            "som": ("volume.", "midia."),
            "formato": ("formato.",), "texto": ("texto.",), "titulo": ("texto.",), "meme": ("midia.",),
            "emoji": ("midia.",),
            "imagem": ("midia.",), "dinheiro": ("regra.definir",)}
_DO_EFEITO = {"zoom", "tremor", "congelar", "replay", "transicao", "raiva", "velocidade", "lento", "continua"}


TIROU = ("item.apagar", "musica.apagar", "trecho.cortar", "fala.riscar")


def valendo(proj: dict) -> list:
    """Pedidos que estão no vídeo agora, do mais velho para o mais novo."""
    return [p for p in proj.get("pedidos") or [] if isinstance(p, dict) and p.get("n") is not None
            and p.get("estado", "aplicado") == "aplicado" and p.get("ligado", True)]


def _fala_de(ped: dict, objs: list, soltas: list, itens: dict) -> bool:
    ops = [o for o in ped.get("ops") or [] if isinstance(o, dict)]
    escrito = set(palavras(f"{ped.get('resumo') or ''} {ped.get('frase') or ''}"))
    for o in objs:
        if o in _DO_EFEITO:
            alvo = "velocidade" if o == "lento" else o
            if not any(x.get("tipo") == alvo or itens.get(x.get("id")) == alvo for x in ops) and not any(
                    V.OBJETO.get(w) == o for w in escrito):
                return False
        elif not any(str(x.get("op")).startswith(c) for x in ops for c in _DO_NOME.get(o, ())) and not any(
                V.OBJETO.get(w) == o for w in escrito):
            return False
    return all(w in escrito or any(V.REACAO.get(w) and V.REACAO.get(w) == V.REACAO.get(x) for x in escrito)
               for w in soltas)


def achar_pedido(proj: dict, objs: list, soltas: list, so_apagou: bool = False) -> dict | None:
    """O pedido mais novo que fala daquilo ("desfaz o corte", "não gostei da palminha")."""
    itens = {x.get("id"): x.get("tipo") for x in proj.get("itens") or [] if isinstance(x, dict)}
    for ped in reversed(valendo(proj)):
        if so_apagou and not any(str(o.get("op")) in TIROU for o in ped.get("ops") or []):
            continue
        if _fala_de(ped, objs, soltas, itens):
            return ped
    return None


def pedidos_de(proj: dict, objs: list, soltas: list) -> list:
    """Todos os pedidos valendo que falam de TUDO o que a pessoa citou, do mais novo ao mais velho."""
    itens = {x.get("id"): x.get("tipo") for x in proj.get("itens") or [] if isinstance(x, dict)}
    out = []
    for ped in reversed(valendo(proj)):
        ditas = set(V.norma_frase(f"{ped.get('frase') or ''} {ped.get('resumo') or ''}"))
        ops = [o for o in ped.get("ops") or [] if isinstance(o, dict)]
        chaves = " ".join(str(o.get("chave") or "") for o in ops)
        ditas |= {n for n, t in (("cor", r"\.cor$|dinheiro"), ("tamanho", "tamanho"), ("altura", "altura"), (
            "lugar", "altura")) if re.search(t, chaves)} | {c for o in ops for c in ("cor", "tamanho") if o.get(c)}
        if all(o in ditas or o != "cor" and _fala_de(ped, [o], [], itens) for o in objs) and all(
                any(w[:5] == d[:5] for d in ditas) for w in soltas):
            out.append(ped)
    return out


def quantos(frase: str) -> int:
    """"os dois últimos", "as duas", "os últimos 3 pedidos" -> 2, 2, 3; 0 = não disse."""
    m = re.search(r" (?:(?:os|as) )?(?:ultim[oa]s )?(\d{1,2}|duas|dois|tres|quatro|cinco|seis|sete|oito|nove|dez)"
                  r"(?: ultim[oa]s| pedidos| coisas| vezes| mudancas)? $", " " + frase.strip() + " ")
    return (NUMEROS.get(m.group(1)) or int(m.group(1))) if m else 0


# ------------------------------------------------------------------ perguntas sobre o app e conversa
_SOBRE = [(re.compile(a), b) for a, b in (
    (r" (quanto custa|e pago|eh pago|de graca|paga|pagar|custa) ",
     "Conversar aqui é de graça e não usa IA. Só quando você pede para a IA é que pode ter custo, e o app "
     "avisa antes."),
    (r" (quanto tempo|demora|falta quanto|quanto falta) ",
     "Depende do tamanho do vídeo e do seu PC. O andamento aparece na tela enquanto o vídeo é gerado."),
    (r" (salvou|salva|salvo|salvar|perder|perdi) ", "Tudo o que você faz fica salvo sozinho neste PC."),
    (r" (ta|esta|ficou|ja) (\w+ )?pronto ", "O vídeo só fica pronto depois de gerar. Quando quiser, diga \"gera o "
                                            "vídeo\"."),
    (r" (robo|humano|pessoa de verdade|quem (eh|e) voce|seu nome) ",
     "Sou o chat do app: entendo pedidos de edição, sem inteligência artificial. Diga o que você quer mudar."),
    (r" (ouvindo|escutando|ta ai|ta vivo) ", "Estou aqui. O que você quer mudar no vídeo?"),
    (r" (apaga|apagar|estraga|mexe) (o |no )?(meu )?(video )?original ",
     "Os seus vídeos originais nunca são mexidos. Tudo dá para desfazer."),
    (r" (celular|whats\w*) .*(video|mandar|passar|colocar) | (passar|mandar|trazer) .* celular ",
     "Use o botão de trazer vídeo do celular, na lista de vídeos."))]
_PERGUNTA_DO_APP = re.compile(r"\?|^ (quanto|onde|como|voce|vc|ce|sera|isso|qual|ja|o video|ta) ")


def pergunta_mesmo(frase: str) -> bool:
    """Começa perguntando do app ("quanto custa…", "você salvou…"), mesmo que tenha um verbo de comando no meio."""
    return bool(re.match(r"(mas |e |ei )?(quanto|onde|voce|vc|ce) ", " ".join(palavras(frase)) + " "))


def sobre_o_app(frase: str) -> str:
    """Resposta para "quanto custa?", "já tá pronto?", "você salvou?"; "" = não é pergunta sobre o app."""
    f = " " + " ".join(palavras(frase)) + " "
    if not (_PERGUNTA_DO_APP.search(f) or "?" in frase):
        return ""
    return next((r for x, r in _SOBRE if x.search(f)), "")


RISO, DE_NADA, OI, NADA_ABERTO = (
    "Haha! O que mais você quer mudar?", "De nada! Se quiser mudar mais alguma coisa, é só pedir.",
    "Oi! O que você quer mudar no vídeo?", "Certo. Diga o que você quer mudar.")


_OBRIGADO = {"obrigado", "obrigada", "obg", "valeu", "vlw", "brigado", "brigada", "agradecido", "agradecida"}


def papo(frase: str) -> str:
    """"kkkk", "obrigada, viu", "oi": resposta curta. "" = não é só conversa."""
    ws = [w for w in palavras(frase) if w not in ("viu", "mano", "ai", "tudo", "bem", "muito", "cara", "moco",
                                                  "querido",
                                                 "demais", "de", "a", "o", "bom", "boa", "dia", "tarde", "noite",
                                                  "voce")]
    todas = palavras(frase)
    if not todas:
        return ""
    if todas[0] in _OBRIGADO and len(todas) < 8 and not any(w in V.ACAO and w not in ("ficou", "ta") for w in todas):
        return DE_NADA                                     # "brigada, ficou lindo"
    if re.fullmatch(r"(k{2,}|(ha|he|hi|hue|rs)+h?|rsrs|lol|kk+)", todas[0]) and len(todas) < 3:
        return RISO
    if ws and all(w in _OBRIGADO for w in ws):
        return DE_NADA
    if all(w in ("oi", "ola", "opa", "eae", "eai", "salve") for w in ws) and (ws or todas[0] in ("bom", "boa")):
        return OI
    if len(todas) <= 3 and all(w in _SIM | _NAO | _ENFEITE | {"todas", "todos"} or w in V.ORDINAIS for w in todas) and (
            set(todas) & (_SIM | _NAO | {"todas", "todos"} | set(V.ORDINAIS)) - {"deixa", "faz", "vai", "manda",
                                                                      "cancela",
                                                                               "cancelar", "isso", "nada"}):
        return NADA_ABERTO
    return ""
