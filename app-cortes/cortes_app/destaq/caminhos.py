"""Não entender não é beco: até 3 saídas prontas, as mais perto do que a pessoa disse.

Cada saída é um pedido que o próprio intérprete entende, com as ações prontas e já aceitas pelo núcleo ou um botão do
painel certo. Uma boa vale mais que três fracas: sem nada perto, fica só a mensagem de sempre. Python puro, sem rede."""
from __future__ import annotations

import re

from . import ancoras as A
from . import conferencia as C
from . import modo as M
from . import ops as O
from . import vocabulario as V

LIMITE = 3
_SO_LIGA = V.ENCHE | V.ARTIGO | V.PRONOME | V.FALAR | {"quando", "parte", "hora", "momento", "for", "que", "tava",
        "esse",
                                                       "essa", "dele", "dela", "muito", "todo", "toda", "aqui", "video"}
_ATRAPALHA = set("atrapalhando atrapalha cobrindo tampando tapando frente incomodando incomoda".split())
_PAINEIS = {"musica": ("musica", "Escolher uma música"), "texto": ("texto", "Escrever na tela"),
            "pausa": ("pausas", "Acelerar as pausas"), "palavra": ("palavra", "Tocar na palavra"),
            "voz": ("voz_alta", "Aumentar a minha voz"), "video": ("sugerir", "Sugerir pra mim"),
            "rosto": ("mover_imagem", "Mover a imagem"), "borrao": ("borrar", "Marcar no vídeo"),
            "imagem": ("enviar", "Enviar um arquivo"), "meme": ("enviar", "Enviar um arquivo")}


def _parente(a: str, b: str) -> bool:
    """"engasgo" e "engasguei", "bate" e "bati": o mesmo começo."""
    n = max(4 if min(len(a), len(b)) > 4 else 3, min(len(a), len(b)) - 2)
    return a[:n] == b[:n] and abs(len(a) - len(b)) < 5


def falas_perto(ctx: dict, dito: str) -> list:
    """Frases do vídeo que dizem quase aquilo de outro jeito ("bate no muro" -> "bati no muro")."""
    ws = [w for w in V.norma_frase(dito) if w not in _SO_LIGA and len(w) > 3]
    if not ws:
        return []
    achou = {}
    for v, _f, ind in A._falas(ctx):
        for w in ind.ws:
            t = V.norma(w[2])
            if len(t) > 3 and t not in _SO_LIGA and any(_parente(t, x) for x in ws):
                f = A.frase_em(ctx, v, float(w[0]))
                if f and A.para_final(ctx, v, f["inicio"]) is not None:
                    n, _x = achou.get((v, f["inicio"]), (set(), f))
                    achou[(v, f["inicio"])] = (n | {x for x in ws if _parente(t, x)}, f)
    boas = sorted(achou.values(), key=lambda x: -len(x[0]))
    return [f for n, f in boas if len(n) == len(boas[0][0])][:2]


class _Saidas:
    def __init__(self, ctx: dict):
        self.ctx, self.lista, self.vistas = ctx, [], set()

    def por(self, frase: str, item: str = "", fala: str = "", lugar: bool = False, escrito: str = "") -> bool:
        """Interpreta `frase` (com `item` escolhido na tela); se dá operações que o núcleo aceita, vira uma saída."""
        from . import interprete as I
        if len(self.lista) >= LIMITE:
            return False
        r = I._interpretar(frase, {**self.ctx, "selecionado": item} if item else self.ctx)
        ops = r["ops"] if r["tipo"] in ("aplicado", "confirmar") else r["opcoes"][0]["ops"] if (
            r["tipo"] == "escolher" and r["opcoes"]) else []
        if not ops or any(O.validar(o, self.ctx["projeto"])[1] for o in ops) or not O.executar(
                self.ctx["projeto"], ops, "chat")["inversas"]:
            return False
        if item and any(o.get("id") != item for o in ops) or lugar and any(o.get("inicio") is None for o in ops) or (
                escrito and any(o.get("texto", escrito) != escrito for o in ops)):
            return False
        rotulo = C._lista(ops, self.ctx) + (f', quando você fala "{fala}"' if fala else "")
        if rotulo in self.vistas:
            return False
        self.vistas.add(rotulo)
        o = ops[0]
        self.lista.append({
            "id": f"o{len(self.lista) + 1}", "rotulo": rotulo[:1].upper() + rotulo[1:], "ops": ops,
            **{c: o.get(c) for c in ("video", "inicio", "fim")},
            "final": A.para_final(self.ctx, o["video"], float(o["inicio"])) if o.get("video") and o.get(
                "inicio") is not None else None, "antes": "", "achado": "", "depois": "", "url": None, "midia": None})
        return True


def _do_momento(x: dict, ctx: dict, s: _Saidas) -> None:
    """Faltou só o lugar: as frases que dizem quase aquilo, e onde o vídeo está parado."""
    from . import interprete as I
    frase = str((x.get("guardado") or {}).get("frase") or "")
    if len({V.REACAO[t.c] for t in V.pedacos(frase) if t.c in V.REACAO}) > 1:
        return                                             # "bota palmas e risada": uma só seria meia resposta
    if not frase or "…" in frase:
        return
    m = re.search(r'texto "([^"]+)"', x["pergunta"])
    escrito = m.group(1) if m else ""
    toks, spans = I._ler(frase, ctx)
    ditos = [q["ancora"].get("texto") or "" for q in (y["q"] for y in spans) if q["tipo"] == "ponto" and q[
                "ancora"].get(
        "em") in ("fala", "cena")] or [I._montar(frase, ctx)[0].resto()]
    for f in falas_perto(ctx, " ".join(ditos)):
        t = re.sub(r"[\"“”]", "", f["texto"])
        s.por(I._trocar_lugar(frase, f'quando eu falar "{t}"', ctx) or f'{_nua(frase, ditos)} quando eu falar "{t}"',
              fala=t, lugar=True, escrito=escrito)
    if not I._montar(frase, ctx)[0].tira:                  # cortar onde o vídeo está parado seria um chute
        s.por(I._trocar_lugar(frase, "aqui", ctx) or f"{_nua(frase, ditos)} aqui", lugar=True, escrito=escrito)


def _nua(frase: str, ditos: list) -> str:
    """O pedido sem o pedaço que não deu para achar."""
    for d in ditos:
        for w in d.split():
            frase = re.sub(rf"(?i)\b(?:n[oa]s?|d[aeo]s?|em|com)?\s*{re.escape(w)}\b", " ", frase, count=1)
    return " ".join(frase.split())


def _jeitos(ws: list) -> list:
    """Do que a pessoa disse, o que é jeito: cor, tamanho, lado."""
    out = [w for w in ws if w in V.CORES][:1]
    s = " " + " ".join(ws) + " "
    s = " " + " ".join(ws) + " "
    out += [j for r, j in ((r" (sumindo|some|sumiu|rapido|pouco tempo) ", "mais tempo"),
                           (r" (cedo|antes da hora|adiantad[oa]) ", "um pouco depois"),
                           (r" (tarde|atrasad[oa]) ", "um pouco antes")) if re.search(r, s)][:1]
    out += ["maior"] if set(ws) & (V.MAIOR | {"grande", "cresce", "aumenta"}) else ["menor"] if set(ws) & (
        V.MENOR | {"discreta", "discreto", "pequeno", "diminui"}) else []
    out += ["mais para cima"] if re.search(r" (cima|sobe|alto|topo) ", s) else ["mais para baixo"] if re.search(
        r" (baixo|desce|embaixo) ", s) else []
    return out + (["mais forte"] if set(ws) & V.FORTE else ["mais fraco"] if set(ws) & V.LEVE else [])


def _da_coisa(frase: str, ctx: dict, s: _Saidas) -> list:
    """Não deu para entender, mas a frase nomeia uma coisa: o que se faz com ela. Devolve os botões de painel."""
    from . import interprete as I
    p = I._montar(frase, ctx)[0]
    ws = [t.c for t in p.t if t.k == "pal"]
    tira, jeito = p.tira, _jeitos(ws)
    itens = ctx["projeto"].get("itens") or []
    objs = list(dict.fromkeys([o for o in p.objs if o not in ("cor", "corte", "projeto", "numero")] + (
        ["meme"] if p.reacao else [])))
    textos = [x for x in itens if x["tipo"] == "texto"]
    ag = ctx.get("agulha") or {}
    aqui = [x for x in textos if x["video"] == ag.get("video") and float(x["inicio"]) - 1 <= float(
        ag.get("s") or 0) <= float(x["fim"]) + 1]
    dele = next((x for x in textos if set(V.norma_frase(x.get("texto"))) & {w for w in ws if len(w) > 3}),
                None) or next(
        (x for x in textos if x["id"] == ctx.get("ultimo")), None) or (aqui[0] if len(aqui) == 1 else textos[0]
                if len(textos) == 1 else None)
    if textos and ("titulo" in objs or "texto" in objs or dele and not objs and jeito):
        jt = ["apaga isso"] if tira else ["apaga isso", "mais para baixo", "mais para cima"] if set(
                ws) & _ATRAPALHA else [
            j if "tempo" in j or "pouco" in j else "deixa " + j for j in jeito] or (["mais para a esquerda",
                        "mais para a direita"] if "lado" in ws else [
                "deixa maior", "deixa amarelo", "texto com fundo"])
        for x, j in [(dele, j) for j in jt] if dele else [(x, jt[0]) for x in textos[:LIMITE]]:
            s.por(j, x["id"])
    if "legenda" in objs:
        for f in ("esconde a legenda aqui", "tira a legenda") if tira else [
                f"legenda {j}" for j in jeito or ("maior", "mais para cima", "mais para baixo")]:
            s.por(f)
    if "musica" in objs and ctx["projeto"].get("musicas"):
        for f in ("tira a música",) if tira else ("abaixa a música", "aumenta a música"):
            s.por(f)
    for o, f, vf in (("zoom", "zoom aqui", "zoom"), ("tremor", "treme aqui", "tremor"), ("congelar", "congela aqui",
                "congelar"),
                     ("lento", "câmera lenta aqui", "velocidade"), ("velocidade", "acelera o vídeo todo", "velocidade"),
                     ("replay", "replay aqui", "replay")):
        if o in objs:
            if any(x["tipo"] == vf for x in itens) and (tira or jeito):
                s.por(f"tira o {o}" if tira else f"{o} {jeito[0]}")
            elif not tira:
                s.por(f)
    if p.reacao and not tira:
        s.por(f"bota {p.reacao[0]} aqui")
    if set(objs) & {"som", "voz", "volume"}:
        for f in ("tira o som aqui",) if tira or p.acao("mutar") else ("aumenta a minha voz no vídeo todo",):
            s.por(f)
    if (tira or p.acao("cortar")) and not s.lista:
        for f in falas_perto(ctx, p.resto()):
            t = re.sub(r"[\"“”]", "", f["texto"])
            s.por(f'corta a parte que eu falo "{t}"')
        s.por("corta isso")
    vira = {"titulo": "texto", "som": "voz", "volume": "voz", "emoji": "imagem", "lento": "pausa"}
    botoes = [_PAINEIS[k] for k in dict.fromkeys(vira.get(o, o) for o in objs) if k in _PAINEIS]
    if not objs and not s.lista:
        botoes = [_PAINEIS["texto"], ("zoom", "Dar zoom aqui")] if p.verbo in ("por", "escrever") else [
            ("riscar", "Tirar palavras da fala")] if tira else []
    return botoes[:2]


def _sem_o_que_sobrou(frase: str, ctx: dict, s: _Saidas) -> None:
    """O mesmo pedido sem as palavras que ninguém entendeu."""
    from . import interprete as I
    sobra = set(V.norma_frase(I._montar(frase, ctx)[0].resto()))
    curta = " ".join(w for w in frase.split() if not set(V.norma_frase(w)) & sobra)
    if sobra and curta != frase and len(curta.split()) > 1:
        s.por(curta)


def abrir(frase: str, r: dict, ctx: dict) -> dict:
    """Põe as saídas em cada parte que não entendeu, ou que só não sabe onde."""
    nega = re.search(r"(?i)\b(n[aã]o|nunca|sem|jamais|se|ser[aá])\b(?! gra[cç]a)", frase) or M.classificar(
        *_lida(frase, ctx)) in (M.PERGUNTA, M.HISTORICO, M.CONDICAO)
    for x in r["partes"] or [r]:
        aqui = any(b.get("id") == "aqui" for b in x["botoes"]) or x[
                "tipo"] == "completar" and "De onde até onde" in x["pergunta"]
        if x["opcoes"] or not (x["tipo"] in ("nao_sei", "nao_achei") or x["tipo"] == "completar" and aqui):
            continue
        s, paineis = _Saidas(ctx), []
        if aqui:
            _do_momento(x, ctx, s)
        elif not nega and not re.search(r"\?\s*$", frase) and x["tipo"] == "nao_sei":
            _sem_o_que_sobrou(frase, ctx, s)
            paineis = _da_coisa(frase, ctx, s)
        x["opcoes"] = s.lista
        if paineis or s.lista and x["tipo"] == "nao_sei":  # o caminho certo no lugar dos exemplos soltos
            fica = [b for b in x["botoes"] if b["id"] != "exemplo"]
            x["botoes"] = [{"id": i, "rotulo": t} for i, t in paineis if i not in {b["id"] for b in fica}] + fica
    return r


def sem_lugar(frase: str, r: dict, ctx: dict) -> dict:
    """"repete o copo caindo": sem momento e com palavra sobrando, onde o vídeo está parado é chute. Se alguma frase
    chega perto, a pessoa escolhe entre ela e o lugar parado."""
    from . import interprete as I
    ag, o = ctx.get("agulha") or {}, (r["ops"] or [{}])[0]
    if r["tipo"] != "confirmar" or "Não entendi “" not in r["resumo"] or len(r["ops"]) != 1 or not str(o.get(
            "op")).endswith(".inserir") or o.get("video") != ag.get("video") or abs(float(o.get("inicio") or 0) - float(
            ag.get("s") or 0)) > 2.5:
        return r
    p = I._montar(frase, ctx)[0]
    resto, s = p.resto(), _Saidas(ctx)
    if p.tem_quando or not resto:
        return r
    for f in falas_perto(ctx, resto):
        t = re.sub(r"[\"“”]", "", f["texto"])
        s.por(f'{_nua(frase, [resto])} quando eu falar "{t}"', fala=t, lugar=True)
    if not s.lista:
        return r
    s.por(f"{_nua(frase, [resto])} aqui", lugar=True)
    return {**r, "tipo": "escolher", "resumo": "", "pergunta": f"Em que momento? Ninguém fala “{resto}” desse jeito.",
            "ops": [], "opcoes": s.lista, "botoes": [], "ir_para": None}


def _lida(frase: str, ctx: dict) -> tuple:
    from . import interprete as I
    return I._ler(frase, ctx)
