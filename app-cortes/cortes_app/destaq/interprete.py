"""Intérprete do chat do Destaq Cut, SEM IA: frase digitada ou ditada -> resposta da seção 7 do contrato.

Caminho: limpa a frase, corrige digitação só do que é comando, lê o "quando" (`ancoras.ler`), separa os pedidos e, para
cada um, acha AÇÃO, COISA, DETALHES e QUANDO. Só então escolhe a operação. Os segundos vêm sempre de `ancoras.resolver`,
do tempo que a pessoa disse ou da agulha. A fala do vídeo só é procurada, nunca obedecida.

Decisões que valem a pena saber:
- Fala achada UMA vez com o app ainda ouvindo: `confirmar` (as `ops` prontas), porque ela pode aparecer de novo adiante.
- `ctx["guardado"]` (opcional): o pedido que ficou pela metade. A resposta entra no lugar do "…" que houver nele; sem
  "…", vai para o fim. Se a resposta sozinha já é um pedido completo, ela vale sozinha.
- `_travar` é a última porta: nada destrutivo grande sai como `aplicado`, venha de onde vier.
Python puro, sem rede e sem IA."""
from __future__ import annotations

import re

from . import ancoras as A
from . import resposta as K
from . import modo as M
from . import ops as N
from . import vocabulario as V

LIMITE_CORTE = N.CORTE_GRANDE          # soma de corte que ainda vai sem perguntar
MAX_FRASE = 2000             # letras; mais que isso não é um pedido
MAX_ITENS = N.APAGAR_MUITOS                # apagar mais que isso pergunta
MAX_TODAS = 12               # pôr em mais lugares que isso pergunta
MAX_OPCOES = 40
VERDE = "#3EE58A"
DUR = {"texto": 2.5, **{k: float(v["dur"]) for k, v in N.EFEITOS.items()}}
NOME = {"texto": "Texto", "zoom": "Zoom", "tremor": "Tremida", "congelar": "Imagem congelada",
        "velocidade": "Velocidade",
        "replay": "Replay", "transicao": "Transição", "raiva": "Efeito de raiva", "continua": "\"To be continued\"",
        "midia": "Meme"}


# ------------------------------------------------------------------ resposta
def R(tipo: str, resumo: str = "", **k) -> dict:
    r = {"tipo": tipo, "resumo": resumo, "ops": [], "ir_para": None, "opcoes": [], "todas": False, "pergunta": "",
         "guardado": None, "botoes": [], "regra": None, "partes": []}
    r.update(k)
    if r["ir_para"] is None:
        o = next((o for o in r["ops"] if o.get("video") and o.get("inicio") is not None), None)
        r["ir_para"] = {"video": o["video"], "s": o["inicio"]} if o else None
    return r


def _bt(i: str, rotulo: str) -> dict:
    return {"id": i, "rotulo": rotulo}


def _pode_ia(ctx: dict) -> list:
    return [_bt("ia", "Pedir para a IA")] if (ctx.get("ia") or {}).get("pode") else []


def mmss(s) -> str:
    s = int(max(0.0, float(s or 0)) + 0.001)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _q(texto, n: int = 60) -> str:
    t = " ".join(str(texto).replace('"', "'").split())
    return f'"{t[:n].rstrip()}…"' if len(t) > n else f'"{t}"'


def _seg(s: float) -> str:
    s = max(1, int(s + 0.5))
    return f"{s} segundo" + ("s" if s > 1 else "") if s < 60 else f"{mmss(s)} de vídeo"


def _num(v: float) -> str:
    return f"{v:g}".replace(".", ",")


# ------------------------------------------------------------------ um pedido
_SEP = set("e depois tambem ai entao mas dai".split())
_JUNTOS = set("dinheiro hora numero palavra rosto cor video fundo volume projeto borrao dado voz "
              "velocidade lento".split())
_SOZINHAS = {"tremer", "congelar", "gerar", "refazer", "desfazer", "sugerir", "publicar"}
_GRUPO_TEXTO = {"texto", "titulo"}
_MULETAS = {"eh", "ne", "tipo", "ahn", "hum", "ah", "aham", "hein", "han", "uhn", "eee", "ehh", "hmm"}
_NOMES = set("pausa pausas corte cortes passa mostra volta passe monta toque salva passagem foco junta".split())


_SEM_ISSO = {"isso", "nada", "ele", "ela", "maiuscula", "maiusculas", "maiusculo", "parar", "pausa", "corte", "cor",
             "verde",
             "amarelo", "contorno", "sombra", "tarja", "destaque", "cifrao"}


# "treme a tela nessa hora", "escreve UFA junto": no mesmo momento do último pedido
_NAQUELA_HORA = re.compile(r" (ness[ae] (mesm[ao] )?(hora|momento|parte)|junto|no mesmo (momento|lugar|ponto)|na "
                           r"mesma hora|ali( "
                           r"mesmo)?) $")


def _ultimo_momento(ctx: dict) -> dict | None:
    """Onde foi o último pedido que tem lugar (música e legenda não têm: olha o de antes)."""
    for ped in K.valendo(ctx["projeto"])[:-4:-1]:
        x = N.ponto(ped, ctx["projeto"])
        if x:
            return x if A.para_final(ctx, x["video"], x["s"]) is not None else None
        if any(not str(o.get("op")).startswith(("musica.", "regra.", "legenda.")) for o in ped.get("ops") or []):
            return None
    return None


class Pedido:
    """Um pedido só: os pedaços, o quando, as ações e as coisas de que ele fala."""

    def __init__(self, toks: list, spans: list, ctx: dict, frase: str, bruta: str = "", ant: "Pedido | None" = None):
        self.t, self.spans, self.ctx, self.frase, self.ant = toks, spans, ctx, frase, ant
        self.bruta, self.lig, self.negado, self.tema, self.sem_fazer = bruta or frase, set(), "", "", set()
        self.corrige, self.mais_objs, self.emprestado = False, [], ""      # emprestado: o "quando" dito no vizinho
        self.citado = self._itens_citados(toks)
        dentro = {k for s in spans for k in range(s["i"], s["j"])}
        self.livre = [k for k in range(len(toks)) if k not in dentro]
        self.tudo = " " + " ".join(t.c for t in toks if t.k != "pont") + " "
        self._palavras([k for k in self.livre if toks[k].k != "pont"])
        self.herdou = False
        if ant and ant.verbo and not self.verbo and (self.fortes() - {"video"} or ant.verbo in ("escrever", "por") and (
                self.grito or self.spans or any(t.k == "aspas" for t in toks))) and not (
                " so " in self.tudo and ant.verbo in ("tirar", "cortar")):
            self.verbo, self.herdou = ant.verbo, True
        self._quando()

    def _itens_citados(self, toks: list) -> list:
        """Itens de texto que a frase chama pelo que está escrito neles ("apaga o meta batida"): [(item, posições)]."""
        ps = [k for k, t in enumerate(toks) if t.k in ("pal", "num", "grana")]
        kv = next((k for k in ps if toks[k].c in V.ACAO), None)
        verbo = V.ACAO[toks[kv].c] if kv is not None else ""
        destino = any(s["q"].get("destino") for s in self.spans)
        sobre = re.search(r" (o|esse|do) (texto|titulo) (do|da|de) ", " " + " ".join(t.c for t in toks) +
                          " ")      # "bota o texto do vitória pra durar 5 s"
        if (verbo == "escrever" or not verbo and self.spans or not ps or verbo == "por" and not sobre
                and self.spans and not destino and not (kv and toks[0].c in ("o", "esse", "a"))):
            return []
        out = []
        for x in self.ctx["projeto"].get("itens") or []:
            alvo = [V.norma(w) for w in str(x.get("texto") or "").split()] if x.get("tipo") == "texto" else []
            for a in range(len(ps) - len(alvo) + 1 if alvo else 0):
                pos = ps[a:a + len(alvo)]
                if [toks[k].n for k in pos] == alvo and (len(alvo) > 1 or toks[pos[0]].orig.isupper() or a
                                                         and toks[ps[a - 1]].c in ("texto", "titulo", "escrito") or a
                                                         and sobre or
                                                                 a and verbo not in ("por", "")
                                                         and toks[ps[a - 1]].c in ("o", "a", "do", "da", "esse")
                                                         or not a and not verbo and len(ps) > len(alvo) and toks[
                                                             ps[len(alvo)]].c in ("em", "maior", "menor", "mais")):
                    out.append((x, set(pos)))
                    break
        return out

    def _palavras(self, ks: list) -> None:
        """(Re)lê ações e coisas só destas posições da frase."""
        t = self.t
        self.ks = ks
        self.grito = V.gritos(t)
        nomes = set().union(*(pos for _x, pos in self.citado)) if self.citado else set()
        ks = [k for k in ks if k not in self.grito and k not in nomes]
        self.lidos = ks
        for a, b in zip(ks, ks[1:]):                       # "sem acelerar", "sem cortar nada": é para NÃO fazer
            if t[a].c == "sem" and V.ACAO.get(t[b].c) and t[b].c.endswith("r"):
                self.sem_fazer.add(V.ACAO[t[b].c])
                ks = [k for k in ks if k not in (a, b)]
        self.w = [t[k].c for k in ks if t[k].c]
        self.S = " " + " ".join(self.w) + " "
        self.P = set(self.w)
        self.acoes = [(k, V.ACAO[t[k].c]) for k in ks if t[k].k == "pal" and t[k].c in V.ACAO and not self._e_nome(k)
                      and not (k and t[k - 1].c in ("eu", "gente"))
                      and not (t[k].c in ("some", "sai") and any(x.c in V.OBJETO or x.c in V.REACAO or x.orig.isupper()
                                                                 # "o texto some rápido"
                                                                 for x in t[max(0, k - 3):k]))]
        self.objs = [V.OBJETO[t[k].c] for k in ks if t[k].c in V.OBJETO and t[k].k in ("pal", "grana", "arroba") and
                     not (t[k].c == "pausa" and any(k == x for x, _a in self.acoes))]
        if (self.grito or any(x.k == "aspas" for x in t)) and not any(x.c.startswith("legend") for x in t):
            self.objs = [o for o in self.objs if o != "legenda"]          # "põe OI, letra vermelha": a letra é do texto
        self.objs += self.mais_objs
        if re.search(r" (fim|final|comeco|resto) d[ae] (frase|fala) ", self.tudo):          # "até o final da frase"
            self.objs = [o for o in self.objs if o != "texto"]
        if any(a in ("aproximar", "tremer", "congelar") for _k, a in self.acoes):      # "treme a imagem": é o vídeo
            self.objs = [o for o in self.objs if o != "imagem"]
        if "congelar" in self.objs:                        # "imagem congelada"
            self.objs = [o for o in self.objs if o != "imagem"]
        self.reacao = [t[k].c for k in ks if t[k].c in V.REACAO and t[k].k == "pal" and not (
            t[k].c == "caixa" and k + 1 < len(t) and t[k + 1].c in ("alta", "baixa", "preta"))]
        self.verbo = self.acoes[0][1] if self.acoes else ("tirar" if self.sem_coisa() else "")

    def _e_nome(self, k: int) -> bool:
        """"o corte", "a volta": palavra que parece verbo, mas vem depois de artigo."""
        a = self.t[k - 1].c if k else ""
        return self.t[k].c in _NOMES and a in ("o", "um", "esse", "do", "no", "os", "nesse", "desse", "meu", "uma",
                                               "ultimo", "da", "na", "as", "a", "das", "nas", "essa", "dessa", "nessa",
                                               "sem")

    def _quando(self) -> None:
        qs = [s["q"] for s in self.spans]

        def um(tipo, campo=None):
            q = next((q for q in qs if q["tipo"] == tipo), None)
            return q[campo] if q and campo else q
        self.faixas = [q for q in qs if q["tipo"] == "faixa"]
        pontos = [q for q in qs if q["tipo"] == "ponto"]
        self.fracos = [q for q in pontos if q.get("fraca")]
        firmes = [q for q in pontos if not q.get("fraca")]
        # entre dois momentos vale o que dá para achar: fala e tempo ganham de "aqui", que ganha de cena descrita
        nota = {"fala": 0, "tempo": 0, "origem": 0, "inicio": 1, "fim": 1, "agulha": 2, "cena": 3}
        firmes.sort(key=lambda q: 4 if q["ancora"].get("texto") == "" else 3.5 if q.get("nome")
                    else nota.get(q["ancora"]["em"], 2))
        self.ponto = dict(firmes[0]) if firmes else None
        tempos = [q for q in firmes if q["ancora"]["em"] == "tempo" and not q.get("destino")]
        self.pontos = [dict(q) for q in tempos] if len(tempos) > 1 else []        # "risada em 1:20, 2:20 e 3:20"
        self.dura, self.desloca = um("dura", "s"), um("desloca", "s")
        self.isso, self.video = um("isso"), um("video", "video")
        self.todo, self.total_s = um("todo") is not None, um("tamanho_total", "s")
        oc = um("ocorrencia", "n")
        if self.video:                                     # "no vídeo 2 aos 30 segundos": o tempo é daquele vídeo
            dur = next(float(v["dur"]) for v in self.ctx["projeto"]["videos"] if v["id"] == self.video)

            def no_video(a):
                if a["em"] == "tempo":
                    return {"em": "origem", "video": self.video, "s": min(dur, a["t"])}
                if a["em"] in ("inicio", "fim"):
                    return {"em": "origem", "video": self.video, "s": 0.0 if a["em"] == "inicio" else dur,
                            "borda": a["em"], **({"mais": a["mais"]} if "mais" in a else {})}
                return {**a, "video": self.video} if a["em"] == "fala" else a
            if self.ponto:
                self.ponto["ancora"] = no_video(self.ponto["ancora"])
            self.faixas = [{**q, "de": no_video(q["de"]), "ate": q["ate"] and no_video(q["ate"])} for q in self.faixas]
        junto = _NAQUELA_HORA.search(self.tudo) or bool(K.valendo(self.ctx["projeto"])) and re.search(
            r" (ali|tambem|nessa (parte|hora)|nesse (pedaco|momento|ponto)|dessa parte|desse pedaco) ",
                        self.tudo) or self.frase.lower().startswith(("e ", "também ",
                                                                      "tb ")) and not self.ant
        dali = self.isso and "essa" not in self.tudo.replace("nessa", "").replace("dessa", "") and not self.isso.get(
                "palavra")
        if junto and not self.faixas and not self.video and (not self.ponto or self.em() == "agulha") and (
                not self.isso or dali and K.valendo(self.ctx["projeto"]) and not self.ctx.get("selecionado")):
            u = _ultimo_momento(self.ctx)
            if u:
                self.isso = None
                self.ponto = {"ancora": {"em": "origem", **u}}
                o = next((o for o in K.valendo(self.ctx["projeto"])[-1].get("ops") or [] if o.get("video") == u[
                        "video"] and o.get(
                    "fim") is not None and o.get("inicio") is not None), None)
                if o and o["fim"] - o["inicio"] > 3 and self.acao("mutar", "acelerar", "lento", "aumentar",
                        "diminuir", "tirar") and (
                        # "ali também tira o som": o mesmo pedaço inteiro
                        self.objs or self.acao("acelerar", "lento", "mutar")):
                    self.ponto = None
                    self.faixas = [{"tipo": "faixa", "de": {"em": "origem", "video": o["video"], "s": o["inicio"]},
                                    "ate": {"em": "origem", "video": o["video"], "s": o["fim"]}}]
        if self.isso and self.isso_so_conta():
            self.ponto = None
        if self.ponto and self.ponto.get("dura") and not self.dura:
            self.dura = self.ponto["dura"]
        if oc and self.ponto and self.ponto["ancora"]["em"] == "fala":
            self.ponto["ancora"] = {**self.ponto["ancora"], "ocorrencia": oc}
        if self.ponto and self.desloca and not self.ponto.get("desloca"):
            self.ponto["desloca"] = self.desloca
        self.varios = False                                # "os dois textos": mais de um item, e não o vídeo todo
        self.sempre = bool(re.search(r" (sempre|todavez|todas? (as )?vez(es)?|todos? (os )?(meus )?videos|daqui pra "
                                     r"frente|"
                                     r"de agora em diante|a partir de agora|padrao) ", self.tudo))

    def isso_so_conta(self) -> bool:
        """"tira isso que eu falei errado": "errado" não foi dito no vídeo; quem manda é o "isso"."""
        a = (self.ponto or {}).get("ancora") or {}
        return a.get("em") == "fala" and bool(a["texto"]) and not A.ditas(self.ctx, a["texto"])

    def sem_coisa(self) -> bool:
        """"sem legenda", "sem o fundo" tira; "sem querer", "sem grana" só conta."""
        return any(self.t[k].c == "sem" and not (
            k + 1 < len(self.t) and V.ACAO.get(self.t[k + 1].c)) and any(
                x.c in V.OBJETO and V.OBJETO[x.c] != "dinheiro" or x.c in V.REACAO
                                                or x.k in (
            "aspas", "emoji") or x.c in _SEM_ISSO for x in self.t[k + 1:k + 6]) for k in self.lidos)

    def fortes(self) -> set:
        return set(self.objs) | ({"som"} if self.reacao else set())

    def tem(self, *nomes) -> bool:
        return any(n in self.objs for n in nomes)

    def acao(self, *nomes) -> bool:
        return any(a in nomes for _k, a in self.acoes) or self.verbo in nomes

    def re(self, padrao: str) -> bool:
        return bool(re.search(padrao, self.S))

    @property
    def tira(self) -> bool:
        return self.acao("tirar", "cortar") or self.sem_coisa()

    @property
    def tem_quando(self) -> bool:
        return bool(self.faixas or self.ponto or self.isso or self.todo or self.video)

    def em(self) -> str:
        return self.ponto["ancora"]["em"] if self.ponto else ""

    def cor(self) -> str | None:
        for k in self.lidos:
            t = self.t[k]
            if t.k == "hex":
                return t.n.upper()
            if t.k == "pal" and t.c in V.CORES:
                return V.CORES[t.c]
        return None

    def resto(self, *fora) -> str:
        """O que sobrou de palavra que não é comando nem enfeite, como a pessoa escreveu."""
        sai = V.ENCHE | set(fora)
        return " ".join(t.orig for t in (self.t[k] for k in self.lidos) if t.k in ("grana", "aspas") or t.k == "num"
                        and not t.c.endswith("x") or t.k == "pal" and not (
            t.c in sai or t.c in V.ACAO or t.c in V.OBJETO or t.c in V.CORES))

    def outro(self, frase: str) -> "Pedido":
        """Um pedido novo, montado com palavras do app (para reaproveitar um caminho)."""
        return _montar(frase, {**self.ctx})[0]

    def so_quando(self) -> str:
        return " ".join([self.bruta[self.t[s["i"]].ini:self.t[s["j"] - 1].fim] for s in self.spans] + (
            [self.emprestado] if self.emprestado else []))

    @property
    def guarda(self) -> str:
        """A frase deste pedido, com o momento que veio do vizinho: é o que se guarda para terminar depois."""
        return f"{self.frase} {self.emprestado}".strip()


# ------------------------------------------------------------------ separar os pedidos da frase
_CONTA = {"eu", "gente", "galera", "pessoal", "povo", "sabe", "acho", "tava", "ta", "tao", "esta", "ficou", "estava",
          "reclamou", "falou",
          "disse", "nois", "ele", "ela", "eles"}


def _conta_historia(toks: list) -> bool:
    """"meu primo falou que…", "aqui eu quase bati": conta alguma coisa, não pede."""
    return any(t.c in _CONTA or t.c in V.PASSADO for t in toks if t.k == "pal")


_NAO_GRUDA = set("mais menos bem muito tao meio que pra para a de nao eu me vai pode sem quero ver o um do no com so "
                 "ela ele em tambem queria ao uma e da ja "
                 "deixa deixar faz fazer deixe as os uns umas minha meu essa esse cada".split())


class Separador:
    """Acha onde acaba um pedido e começa outro ("e", "depois", vírgula… ou nada, no ditado)."""

    def __init__(self, toks, spans):
        self.t, self.em_span, self.grito = toks, {}, V.gritos(toks)
        for s in spans:
            for k in range(s["i"], s["j"]):
                self.em_span[k] = s

    def _pula(self, k: int) -> int:
        while k < len(self.t) and k not in self.em_span and (self.t[k].k == "pont" or self.t[k].c in _SEP | {
                "nao", "me", "ja", "pode", "quero", "queria", "vai", "porfavor", "so", "que"}):
            k += 1
        return k

    def _acao(self, k: int):
        if k >= len(self.t) or self.t[k].k != "pal" or k in self.em_span or k in self.grito:
            return None
        if k and self.t[k - 1].c in ("eu", "gente"):         # "eu corto", "a gente muda": conta, não pede
            return None
        return V.ACAO.get(self.t[k].c)

    def forte(self, k: int) -> bool:
        """O que vem é um pedido inteiro (verbo com alvo), e não um pedaço do texto que a pessoa mandou escrever?"""
        a = self._acao(k)
        if not a:
            return False
        if a in _SOZINHAS:
            return True
        for x in range(k + 1, min(len(self.t), k + 8)):
            t = self.t[x]
            if x in self.em_span or x in self.grito or t.k in ("aspas", "grana") or (
                    t.c in V.OBJETO or t.c in V.REACAO or t.c == "tudo"):
                return True
            if t.k == "pont":
                break
        return False

    def _coisa(self, k: int):
        while k < len(self.t) and self.t[k].c in ("o", "a", "os", "as", "um", "uma", "mais", "outro", "outra", "so"):
            k += 1
        if k >= len(self.t) or k in self.em_span or self.t[k].k != "pal" or k in self.grito:
            return None
        c = self.t[k].c
        return V.OBJETO.get(c) or ("som" if c in V.REACAO else None)

    def _tem_pedido(self, a: int, b: int) -> bool:
        return any(k not in self.em_span and self.t[k].k != "pont" and self.t[k].c not in V.ENCHE - {"tudo"}
                   for k in range(a, b))

    def proprio(self, a: int, i: int) -> bool:
        """Este lado é um pedido por si só? Tem ação, ou dá nome a uma coisa sem estar contando uma história."""
        fora = [x for x in range(a, i) if x not in self.em_span]
        if any(self._acao(x) for x in fora):
            return True
        coisa = any(self.t[x].k == "pal" and (self.t[x].c in V.OBJETO or self.t[x].c in V.REACAO) for x in fora) or any(
            x in self.grito or self.t[x].k == "aspas" for x in fora)
        return coisa and not _conta_historia([self.t[x] for x in fora])

    def corta(self, a: int, i: int, k: int) -> bool:
        """Divide em `k` o pedido que começou em `a`? Só quando os DOIS lados têm ação própria, ou quando o da esquerda
        é história e o da direita se vira sozinho (`_montar` descarta a história). De `i` até `k` está a ligação."""
        if k >= len(self.t) or not self._tem_pedido(a, i):
            return False
        lig, esq = {self.t[x].c for x in range(i, k)}, [x for x in range(a, i) if x not in self.em_span]
        verbos = [x for x in range(a, i) if self._acao(x)]
        antes = {V.OBJETO.get(self.t[x].c) or ("som" if self.t[x].c in V.REACAO else None) for x in esq
                 if self.t[x].k == "pal"} - {None}
        texto = any(self._acao(x) == "escrever" for x in verbos) or bool(verbos) and bool(antes & _GRUPO_TEXTO)
        dito = any(x in self.grito or self.t[x].k == "aspas" or len(self.t[x].orig) > 1 and _grita(self.t[x])
                   and k in self.grito for x in range(a, i))
        com_quando = any(x in self.em_span for x in range(a, i))
        if verbos and dito and (self.t[k].k == "aspas" or k in self.grito and k - 1 not in self.grito and com_quando):
            return True                                         # "escreve OI no começo e TCHAU no final"
        f = self._pula(self.em_span[k]["j"]) if k in self.em_span else k      # "… e em 1:20 treme"
        ac = self._acao(f)
        if ac:
            dep = [t.c for t in self.t[f + 1:f + 6] if t.k != "pont"]
            sozinha = f == k and all(x in self.em_span or self.t[x].c in V.ENCHE | {"normal"}
                                     for x in range(f + 1, len(self.t)) if self.t[x].k != "pont")
            if not verbos and set(dep) & {"ele", "ela", "eles", "elas"} or ac == "deixar" and dep[:1] == ["so"] and any(
                    self._acao(x) in ("tirar", "cortar") for x in verbos):
                return False                                    # "esse zoom, joga ele…", "tira a voz e deixa só o jogo"
            if "resto" in dep[:4] or "fundo" in antes and "atras" in dep or "voz" in antes and dep[:1] in (["ela"],
                                                                      ["ele"]):
                return False                                    # "… e joga o resto fora", "tira o fundo e bota X atrás"
            if sozinha and ac in ("deixar", "manter"):
                return False                                    # "dá zoom e deixa"
            # história: "a letra tá pequena, então aumenta"
            if sozinha and not verbos and ac in ("tirar", "cortar") and antes:
                return False                                    # "não gostei da música, tira"
            if not verbos and lig & {"entao", "dai"} or not self.proprio(a, i):
                return self.forte(f)
            return not (texto and (not self.forte(f) or k in self.grito))
        if k in self.em_span:
            return False
        j = next((x for x in range(k, len(self.t)) if x in self.em_span), None)
        if (verbos or self.proprio(a, i)) and i - 1 in self.em_span and lig <= {"e", ","} and j and (
                j > k and self.em_span[j]["j"] >= len(self.t) - 1 and self._tem_pedido(k, j)):
            # "risada no começo e palmas no final": o verbo é o mesmo
            return True
        sem = self.t[k].c == "sem"
        coisa = self._coisa(k + 1 if sem else k)
        if not coisa or not self.proprio(a, i):
            return bool(lig & {".", "\n", ";", "!", "?"}) and self._tem_pedido(k, len(self.t)) and not texto
        if sem:
            return True
        dep = " " + " ".join(t.c for t in self.t[k:k + 6]) + " "
        detalhe = re.search(r" (mais|menos|bem) (alt|baix|rapid|lent)| (alt|baix)[ao] | extenso | r\$ ", dep) or any(
            w in V.CORES or V.OBJETO.get(w) == "numero" for w in dep.split()[1:])
        if coisa in _JUNTOS:                                    # "música mais baixa e a voz mais alta"
            grupo = {"hora", "numero", "dinheiro"}
            feito = any(self.t[x].c in V.CORES or self.t[x].c == "extenso" for x in esq)
            return bool(detalhe) and coisa not in antes and coisa in grupo | {"voz", "volume",
                                                                      "video"} and not texto and (
                feito or coisa not in grupo or not antes & grupo)
        if coisa in antes or dito and self.t[k].c in ("letra",
                                                      "letras") or texto and not com_quando and not lig & {"depois",
                                                                      "\n", ".", ";"}:
            return False
        return not (coisa == "pausa" and any(self.t[x].c in _MULETAS for x in range(a, i)))

    def _grudado(self, a: int, i: int) -> bool:
        """"bota risada treme a tela": dois pedidos sem ligação nenhuma."""
        # infinitivo não começa pedido
        if not self.forte(i) or self.t[i - 1].c in _NAO_GRUDA or self.t[i].c.endswith(("r", "ando", "endo")):
            return False
        verbos = [x for x in range(a, i) if self._acao(x)]
        if not verbos:
            return False
        v = verbos[0]
        if any(self._acao(x) == "escrever" for x in verbos):
            return any(x in self.grito or self.t[x].k == "aspas" for x in range(v, i))
        return self._acao(v) in _SOZINHAS or any(x in self.em_span or self._coisa(x) for x in range(v + 1, i))

    def separar(self) -> list:
        """[(início, fim)] de cada pedido."""
        out, a, i, n = [], 0, 0, len(self.t)
        while i < n:
            if i in self.em_span:
                i = self.em_span[i]["j"]
                continue
            t = self.t[i]
            if t.k == "pont" or t.c in _SEP and i not in self.grito:
                k = self._pula(i)
                if k > i and self.corta(a, i, k):
                    out.append((a, i))
                    a = next((x for x in range(i, k) if self.t[x].c == "nao"), k)
                    i = k + (1 if self._acao(k) else 0)
                    continue
                i = max(k, i + 1)
                continue
            if i > a and self._grudado(a, i):
                out.append((a, i))
                a = i
            i += 1
        return [(x, y) for x, y in out + [(a, n)] if y > x]


# ------------------------------------------------------------------ do "quando" para os segundos
def _valores(ctx: dict) -> list:
    """Momentos em que alguém diz um valor ("trezentos reais")."""
    return sorted((o for m in ("reais", "conto", "contos", "pila", "mango") for o in A.ditas(ctx, m)),
                  key=lambda o: o["final"])


_APARECE = {"aparece", "aparecer", "aparecem", "sai", "sair", "surge", "surgir", "toca", "tocar"}


def _momentos(q: dict, ctx: dict) -> tuple:
    """(estado, [ocorrências]): ok | varias | todas | duvida | falta | esperando | nao_achei | cena | fora."""
    a = q["ancora"]
    if a["em"] == "fala":
        if not a["texto"]:
            return "falta", []
        base = A.resolver({k: v for k, v in a.items() if k != "ocorrencia"}, ctx)
        if not base and re.fullmatch(r"grana|dinheiro|valor|valores|precos?", V.norma(a["texto"])):
            base = _valores(ctx)
        base = [{**o, "n": n} for n, o in enumerate(base, 1)]
        if not base and not A.ouvindo(ctx) and not A.ditas(ctx, a["texto"], cortadas=True):
            quase = A.parecidas(ctx, a["texto"])
            if quase:
                return ("duvida" if len(quase) == 1 else "varias"), quase
        oc, ouvindo = a.get("ocorrencia"), A.ouvindo(ctx)
        if not base:
            return ("esperando" if ouvindo else "nao_achei"), []
        if oc == "todas":
            return ("esperando" if ouvindo else "todas"), base
        if oc:
            achou = base[oc - 1:oc] if oc > 0 else base[oc:][:1]
            if not achou or oc < 0 and ouvindo:
                return ("esperando" if ouvindo else "nao_achei"), []
            return "ok", achou
        return ("varias" if len(base) > 1 else "duvida" if ouvindo else "ok"), base
    if a["em"] == "cena":
        ps = a["texto"].split()                            # "quando aparecer <a fala, igualzinha>"
        dita = next((" ".join(ps[k:]) for k in range(1, min(3, len(ps) - 1)) if (
            len(ps) - k > 2 or V.norma(ps[k - 1]) in _APARECE) and A.ditas(ctx, " ".join(ps[k:]))), None)
        if dita:
            return _momentos({"ancora": {**a, "em": "fala", "texto": dita}}, ctx)
        while ps and V.norma(ps[0]) in ("eu", "ele", "ela", "eles", "voce", "gente", "a"):
            ps = ps[1:]                                    # "quando eu ganhei": a palavra dita foi "ganhei"
        nua = " ".join(ps)
        if nua != a["texto"] and len(nua) > 4 and A.ditas(ctx, nua):
            return _momentos({"ancora": {**a, "texto": nua}}, ctx)
        # ninguém disse isso: não chuta um momento parecido, pergunta onde é
        achou = [{**o, "n": n} for n, o in enumerate(A.ditas(ctx, a["texto"]), 1)]
        return (("esperando" if A.ouvindo(ctx) else "cena") if not achou else "duvida" if len(achou) == 1
                else "varias"), achou
    achou = A.resolver(a, ctx)
    return ("ok" if achou else "fora"), achou


def _desviar(o: dict, q: dict, ctx: dict, dur: float) -> dict:
    """Ocorrência -> onde o item começa, com "antes", "depois" e "2 segundos antes"."""
    ini = o["fim"] if q.get("lado") == "depois" and o["fim"] > o["inicio"] else o["inicio"]
    f = A.para_final(ctx, o["video"], ini)
    f = o["final"] if f is None else f
    d = float(q.get("desloca") or 0.0) - (dur if q.get("lado") == "antes" and not q.get("desloca") else 0.0)
    if q["ancora"]["em"] == "fim":
        d -= dur
    if d and f is not None:
        x = A.para_origem(ctx, min(max(0.0, f + d), A.total(ctx)))
        if x:
            return {**o, "video": x["video"], "inicio": x["s"], "final": max(0.0, f + d)}
    if q["ancora"].get("borda") == "fim":
        ini = max(0.0, ini - dur)
        f = A.para_final(ctx, o["video"], ini)
    return {**o, "inicio": ini, "final": f}


def _ponta(a: dict, ctx: dict, depois_de: float | None = None) -> tuple:
    """(final, estado) de uma ponta do intervalo. Na segunda ponta vale a primeira fala depois da primeira ponta."""
    if a["em"] in ("fala", "cena"):
        est, occ = _momentos({"ancora": a}, ctx)
        if not occ:
            return None, est
        if depois_de is not None:
            occ = [o for o in occ if o["final"] > depois_de + 0.05]
            if not occ:
                return None, "esperando" if A.ouvindo(ctx) else "nao_achei"
            est = "duvida" if a["em"] == "cena" else "ok"
        else:
            est = "duvida" if len(occ) > 1 or est == "duvida" else "ok"
        o = occ[0]
        if a.get("borda") == "fim":
            return A.para_final(ctx, o["video"], max(o["inicio"], o["fim"] - 0.01)), est
        return o["final"], est
    occ = A.resolver(a, ctx)
    if not occ:
        return (A.total(ctx), "duvida") if a["em"] == "tempo" and depois_de is not None else (None, "fora")
    f = occ[0]["final"]
    if a.get("borda") == "fim":
        f = A.para_final(ctx, occ[0]["video"], max(0.0, occ[0]["inicio"] - 0.01))
    if f is None:
        return None, "fora"
    return min(max(0.0, f + float(a.get("mais") or 0.0)), A.total(ctx)), "ok"


def _intervalo(q: dict, ctx: dict) -> tuple:
    """(estado, a, b) no relógio final."""
    if q.get("ate") is None:
        return "falta", None, None
    a, ea = _ponta(q["de"], ctx)
    if a is None:
        return ea, None, None
    b, eb = _ponta(q["ate"], ctx, a if q["ate"]["em"] in ("fala", "cena", "tempo") else None)
    if b is None:
        return eb, None, None
    if b < a:
        a, b, ea = b, a, "duvida"
    if b - a < 0.05:
        return "fora", None, None
    fraco = any(x.get("jeito") == "" for x in (q["de"], q["ate"]))
    return ("duvida" if "duvida" in (ea, eb) or fraco else "ok"), a, b


def _onde(p: Pedido) -> list:
    """[(estado, a, b, pedaços na origem)] dos intervalos do pedido. "Isso" e "o vídeo todo" também são intervalos."""
    ctx = p.ctx
    out = [(e, a, b, A.faixa(ctx, a, b) if a is not None else []) for e, a, b in (_intervalo(q, ctx) for q in p.faixas)]
    if out:
        return out
    if p.video and not p.ponto:
        d = next(float(x["dur"]) for x in ctx["projeto"]["videos"] if x["id"] == p.video)
        f = next((A.para_final(ctx, p.video, x["ini"]) for x in A.relogio(ctx)["montagem"] if x["video"] == p.video),
                 0.0) or 0.0
        return [("ok", f, f + d, [{"video": p.video, "inicio": 0.0, "fim": d}])]
    if p.isso:
        i = A.isso(ctx)
        f = A.para_final(ctx, i["video"], i["inicio"]) if i else None
        if f is not None:
            return [("ok", f, f + i["fim"] - i["inicio"], [{**{k: i[k] for k in ("video", "inicio", "fim")},
                                                            "texto": i.get("texto") or ""}])]
    if p.todo:
        return [("ok", 0.0, A.total(ctx), A.faixa(ctx, 0.0, A.total(ctx)))]
    return []


def _ruim(onde: list) -> str | None:
    return next((x[0] for x in onde if x[0] not in ("ok", "duvida")), None)


def _sem_momento(est: str, p: Pedido, a: dict | None = None) -> dict:
    """Resposta para quando o momento não saiu: falta dizer, ainda ouvindo, ninguém falou, passou do fim."""
    if a is None and p.faixas:
        a = next((x for q in p.faixas for x in (q["de"], q["ate"] or {}) if x.get("em") in ("fala", "cena") and
                  (not x.get("texto") or not A.ditas(p.ctx, x["texto"]))), {})
    a = a if a is not None else (p.ponto or {}).get("ancora") or {}
    txt = _q(a.get("texto") or "isso")
    if p.tira and re.match(r"palavrao|xingamento", V.norma(a.get("texto"))):
        return R("info", "O palavrão já sai com o bipe. Para tirar do vídeo, diga qual é a palavra.")
    if est == "falta":
        return R("completar", pergunta="Quando você falar o quê?" if a.get("em") == "fala"
                 else "Até onde? Diga o tempo ou uma fala.",
                 guardado=p.guarda)
    if est == "esperando":
        return R("esperando", f"Ainda estou ouvindo o vídeo. Quando aparecer {txt}, eu faço.", guardado=p.guarda)
    aqui = [_bt("aqui", "Usar onde o vídeo está parado")]
    if est == "cena" and A.ditas(p.ctx, a.get("texto") or "", cortadas=True):
        return R("nao_achei", f"{txt} só aparece num pedaço que você já tirou do vídeo. Pare em outro momento e diga "
                 "\"aqui\", ou me diga o minuto.", botoes=aqui, guardado=p.guarda)
    if est == "cena":
        return R("nao_achei",
                 f"Ninguém fala {txt} neste vídeo, então não sei em que momento é. "
                 "Pare o vídeo ali e diga \"aqui\", ou me diga o tempo.",
                 guardado=p.guarda, botoes=aqui)
    if est == "nao_achei" and re.fullmatch(r"(tudo |algo |alguma coisa "
                                           r")?(errad[oa]|besteira|bobagem|mal|coisa errada)", V.norma_sp(
            a.get("texto"))):                              # "tira o que eu falei errado": só a pessoa sabe onde foi
        return R("completar", pergunta="Não tenho como saber onde foi o erro. O que é falado ali, ou de que tempo até "
                                       "que "
                 "tempo?", guardado="corta de …")
    if est == "nao_achei" and p.faixas and not a.get("texto"):
        return R("completar", pergunta="O fim dessa parte vem antes do começo. De onde até onde é?",
                 guardado=f"{p.t[p.acoes[0][0]].orig if p.acoes else 'corta'} de …")
    if est == "nao_achei" and p.tira and A.tem_fala(p.ctx) and len((a.get("texto") or "").split()) > 3 and not A.ditas(
            p.ctx, a["texto"], cortadas=True):             # conta com outras palavras o que se passa ali
        return R("completar", pergunta=f"Não ouvi {txt} com essas palavras. De onde até onde vai essa parte?",
                 guardado="corta de …", botoes=aqui)
    if est == "nao_achei":
        if not A.tem_fala(p.ctx):
            return R("nao_achei", "Este vídeo não tem fala. Pare no momento e diga \"aqui\", ou me diga o minuto.",
                     botoes=aqui, guardado=p.guarda)
        if A.ditas(p.ctx, a.get("texto") or "", cortadas=True):
            return R("nao_achei",
                     f"{txt} só aparece num pedaço que você já tirou do vídeo. Pare em outro momento e diga "
                     "\"aqui\", ou me diga o minuto.", botoes=aqui, guardado=p.guarda)
        vezes = " tantas vezes" if isinstance(a.get("ocorrencia"), int) and A.ditas(p.ctx, a.get("texto") or "") else ""
        return R("nao_achei",
                 f"Não ouvi {txt}{vezes} neste vídeo. Pare no momento e diga \"aqui\", ou me diga o minuto.",
                 botoes=aqui, guardado=p.guarda)
    return R("completar",
             pergunta=f"Esse tempo não existe no vídeo, que tem {mmss(A.total(p.ctx))}. Qual é o momento?",
             guardado=p.guarda)


def _opcao(n: int, o: dict, ops: list, **k) -> dict:
    fala = " ".join(x for x in (" ".join((o.get("antes") or "").split()[-4:]), o.get("achado"),
                                " ".join((o.get("depois") or "").split()[:4])) if x)
    x = {"id": f"o{n}", "rotulo": f"{mmss(o.get('final'))} · {_q(fala, 90)}" if fala else mmss(o.get("final")),
         "ops": ops,
         **{c: o.get(c) for c in ("video", "inicio", "fim", "final")},
         **{c: o.get(c) or "" for c in ("antes", "achado", "depois")},
         "url": None, "midia": None}
    x.update(k)
    return x


def _o_que_faz(ops: list) -> str:
    """O que vai acontecer, para a pergunta nunca esconder a ação: "Cortar o vídeo", "Pôr zoom"."""
    o = ops[0] if ops else {"op": ""}
    n = o["op"]
    if n == "efeito.inserir":
        return "Pôr " + NOME.get(o["tipo"], "o efeito").lower()
    if n == "midia.inserir":
        return "Pôr " + _q(o.get("nome") or "isso")
    return {"texto.inserir": "Escrever " + _q(o.get("texto") or ""), "trecho.cortar": "Cortar o vídeo",
            "fala.riscar": "Tirar a palavra", "legenda.esconder": "Esconder a legenda" if o.get("ligado", True)
            else "Mostrar a legenda", "legenda.trocar": f"Trocar por {_q(o.get('para') or '')}",
            "volume.definir": "Tirar o som" if o.get("ganho_db", 0) < -40 else "Mudar o som",
            "trecho.dividir": "Dividir o vídeo", "musica.mudar": "Mudar a música"}.get(n, "Mexer")


def _em_qual(pergunta: str, lista: list, opcao, todas: bool = True) -> dict:
    """"Em qual?": até 40 opções. `ops` leva as de TODAS as vezes, para "Em todas" não deixar nenhuma de fora."""
    tudo = [opcao(n, x) for n, x in enumerate(lista, 1)]
    if len(tudo) > MAX_OPCOES:
        pergunta += f" São {len(tudo)} ao todo; aqui estão as {MAX_OPCOES} primeiras."
    ops: list = []
    for o in (o for x in tudo for o in x["ops"]) if todas else ():
        if o not in ops:                                   # duas vezes na mesma frase dão a mesma operação
            ops.append(o)
    return R("escolher", pergunta=pergunta, todas=todas, ops=ops, opcoes=tudo[:MAX_OPCOES])


def _escolha(q: dict, occ: list, fazer, todas: bool = True) -> dict:
    """Pergunta em qual das vezes; cada opção já leva as operações prontas."""
    faz = _o_que_faz(fazer(occ[0]))
    perg = f"Achei {len(occ)} momentos parecidos. {faz} em qual?" if q["ancora"]["em"] == "cena" else \
        f"{_q(q['ancora']['texto'])} aparece {len(occ)} vezes. {faz} em qual?"
    return _em_qual(perg, occ, lambda n, o: _opcao(n, o, fazer(o)), todas)


def _ancora(q: dict, o: dict) -> dict:
    """Âncora para gravar no item, só quando o momento veio da fala."""
    if q["ancora"]["em"] == "fala" and o.get("n") and not q.get("desloca"):
        return {"ancora": {"em": "fala", "texto": q["ancora"]["texto"], "ocorrencia": o["n"]}}
    return {}


def _colocar(p: Pedido, fazer, oque: str, dur: float, padrao: str = "agulha", faixa_max: float = 0.0,
             inteiro: bool = False) -> dict:
    """Põe alguma coisa no momento do pedido. `fazer({"video","inicio","fim"}, {"ancora"?}) -> [ops]`."""
    ctx, dur = p.ctx, p.dura or dur
    if inteiro and p.todo and not (p.faixas or p.video):
        return R("aplicado", f"{oque} no vídeo todo.", ops=fazer({}, {"inteiro": True}))
    onde = _onde(p) if p.faixas or not p.ponto else []
    if onde:
        if _ruim(onde):
            return _sem_momento(_ruim(onde), p)
        ops = []
        for x in (x for o in onde for x in o[3]):
            y = {k: x[k] for k in ("video", "inicio", "fim")}
            ops += fazer(A.janela(ctx, y["video"], y["inicio"], dur) if faixa_max
                         and y["fim"] - y["inicio"] > faixa_max else y, {})
        txt = f"{oque} no vídeo todo." if p.todo else f"{oque} de {mmss(onde[0][1])} a {mmss(onde[0][2])}."
        return R("confirmar" if any(x[0] == "duvida" for x in onde) else "aplicado", txt, ops=ops)
    if len(p.pontos) > 1:
        ops, certos = [], []
        for q in p.pontos:
            est, occ = _momentos(q, ctx)
            if est != "ok":
                return _sem_momento(est, p, q["ancora"])
            d = _desviar(occ[0], q, ctx, dur)
            ops += fazer(A.janela(ctx, d["video"], d["inicio"], dur), {})
            certos.append(mmss(d["final"]))
        return R("aplicado", f"{oque} em {', '.join(certos[:-1])} e {certos[-1]}.", ops=ops)
    q = p.ponto or next((q for q in p.fracos if q["ancora"]["em"] == "fala"), None)
    if not q and p.fracos and not (p.tem("zoom", "texto", "titulo", "arroba") or p.acao("aproximar", "escrever")):
        # "congela no pôr do sol": ninguém disse; pergunta em vez de pôr aqui
        q = p.fracos[0]
    q = q or {"ancora": {"em": padrao}}
    est, occ = _momentos(q, ctx)
    if est not in ("ok", "varias", "todas", "duvida"):
        return _sem_momento(est, p, q["ancora"])

    def em(o):
        d = _desviar(o, q, ctx, dur)
        return fazer(A.janela(ctx, d["video"], d["inicio"], dur), _ancora(q, o))
    if est == "varias":
        return _escolha(q, occ, em)
    ops, t0 = [x for o in occ for x in em(o)], mmss(_desviar(occ[0], q, ctx, dur)["final"])
    if est == "todas" and len(occ) > 1:
        return R("aplicado" if len(occ) <= MAX_TODAS else "confirmar",
                 f"{oque} nas {len(occ)} vezes de {_q(q['ancora']['texto'])}{'.' if len(occ) <= MAX_TODAS else '?'}",
                 ops=ops)
    if est == "duvida":
        o = occ[0]
        ditos = " ".join(x for x in (o["antes"], o["achado"], o["depois"]) if x)
        return R("confirmar", f"{oque} em {t0}, onde dizem {_q(ditos)}?" + (" Ainda estou ouvindo o resto."
                                                                      if A.ouvindo(ctx) else ""), ops=ops)
    return R("aplicado", f"{oque} em {t0}.", ops=ops)


# ------------------------------------------------------------------ detalhes
_QUEIXA = re.compile(r" (ta|esta|ficou|tava|estao|tao|achei|saiu|estava|eh|parece)( "
                     r"(muito|meio|bem|tao|um|pouco|mais|ainda|demais|quase))* "
                     r"(la )?(alt|baix|pequen|minuscul|grande|gigante|enorme|fort|frac|rapid|lent|devagar|estourad|"
                     r"exagerad|long|curt|"
                     r"em cima|embaixo|em baixo|no topo)")
_SOBE = set("subida subidinha sobe subir suba levanta levantar levante".split())
_DESCE = set("descida descidinha desce descer desca abaixa abaixar abaixe baixa baixar baixe".split())


def _reclama(p: Pedido) -> bool:
    """"a legenda tá muito grande": a pessoa quer o contrário."""
    return bool(_QUEIXA.search(p.S) or {a for _k, a in p.acoes} <= {"manter"} and re.search(
        r" (muito|tao|bem) (la |pra |para )?(em cima|embaixo|em baixo|cima|baixo) |(em cima|embaixo|em baixo) "
        r"demais|exagerad| (muito|tao) "
        r"(pequen|grande|miud|alt|baix|rapid|lent)| (pequen|grand|alt|baix|rapid|lent|minuscul|frac|fraq|fort)\w* "
        r"demais ",
                                                                 p.S)) and not p.P & {"maior", "menor"}


def _quanto(p: Pedido, pouco: float, normal: float, muito: float) -> float:
    if p.P & V.POUCO or p.P & V.LEVE and not p.tem("zoom"):
        return pouco
    return muito if p.P & {"bem", "muito", "bastante", "demais", "super"} and not _reclama(p) else normal


def _intensidade(p: Pedido) -> str | None:
    if p.P & V.FORTE or p.re(r" (bem|muito|mais) (perto|grande)|gigante| maior "):
        return "forte"
    return "leve" if p.P & V.LEVE or p.re(r" (pouquinho|pouco|devagarinho|levinho) ") else None


def _tamanho(p: Pedido):
    """("rel", +1/-1) ou ("abs", %) do tamanho pedido; None se a frase não fala de tamanho."""
    m = re.search(r" (\d{2,3})(%| por cento)? ", p.S)
    if m and m.group(2) and int(m.group(1)) <= 100 and p.acao("aumentar", "diminuir") and p.re(r" em \d"):
        return "abs", 100 + int(m.group(1)) * (-1 if p.acao("diminuir") else 1)          # "aumenta em 20 por cento"
    if m and (m.group(2) or p.re(r" tamanho ")) and 20 <= int(m.group(1)) <= 300:
        return "abs", int(m.group(1))
    gr = next((V.GRANDE[w] for w in p.w if w in V.GRANDE), None)
    if _reclama(p) and p.re(r" (ta|ficou|esta|bem|muito) (muito )?minuscul| minuscul\w+ demais "):
        return "rel", 1
    if gr and gr != 100 and _reclama(p):
        return "rel", -1 if gr > 100 else 1
    if p.P & V.MAIOR or p.P & set("aumenta aumentar aumente amplia cresce "
                                  "crescer estica".split()) or p.re(r" mais grande"):
        return "rel", 1
    if p.P & V.MENOR or p.P & set("diminui diminuir diminua encolhe reduz "
                                  "reduzir reduza".split()) or p.re(r" mais pequen"):
        return "rel", -1
    return ("abs", gr) if gr else None


def _vertical(p: Pedido) -> tuple | None:
    """("rel", -1 sobe / +1 desce), ("abs", "alta|media|baixa") ou None."""
    if _reclama(p) and p.re(r" (alt|baix)[ao] | (em cima|embaixo|em baixo|no topo|cima) "):       # "tá muito em cima"
        return "rel", 1 if p.re(r" alt[ao] | (em cima|no topo|cima) ") else -1
    if p.re(r" (afasta|afastar|descola|desgruda) .*(borda|beira|beirada|rodape|fim da tela) "):
        return "rel", -1
    if p.re(r" (pra|para|p) cima | mais (em |a )?cima | mais (alta|alto|acima) | pouco "
            r"(acima|em cima) ") or p.P & _SOBE:
        return "rel", -1
    if p.re(r" (pra|para) baixo | mais (em ?baixo|baixa|baixo|abaixo) | pouco (abaixo|embaixo) ") or p.P & _DESCE:
        return "rel", 1
    if p.re(r" (em cima|no topo|no alto|parte (de cima|superior)|topo|canto (\w+ )?((de|em) cima|superior)) "):
        return "abs", "alta"
    if p.re(r" ((no|ao|bem no) (meio|centro)|centraliz\w+) "):
        return "abs", "media"
    if p.re(r" (embaixo|em baixo|rodape|parte (de baixo|inferior)|canto (\w+ )?((de|em) baixo|embaixo|inferior)) "):
        return "abs", "baixa"
    return None


def _pos(p: Pedido) -> dict | None:
    """Lugar na tela: alta, média, baixa ou um canto."""
    v, esq, dire, canto = _vertical(p), p.re(r" esquerd[ao] "), p.re(r" direit[ao] "), p.re(r" (cantinho|canto) ")
    if canto or esq or dire:
        x = 22 if esq else 78
        if not canto and v is None:
            return {"modo": "livre", "x_pct": x, "y_pct": 50}
        return {"modo": "livre", "x_pct": x, "y_pct": 85 if v and v[1] in ("baixa", 1) else 12}
    return {"modo": v[1]} if v and v[0] == "abs" else None


def _vezes(p: Pedido) -> float | None:
    """Velocidade dita: "10x", "duas vezes", "o dobro", "metade", "velocidade 4"."""
    le = A.Leitor(p.t, p.ctx)
    for k in p.ks:
        t = p.t[k]
        if t.k == "num" and t.c.endswith("x"):
            return float(t.c[:-1].replace(",", "."))
        r = le.num(k) if t.k in ("num", "pal") else None
        if r and r[1] < len(p.t) and p.t[r[1]].c in ("vezes", "x"):
            return r[0]
    if p.P & {"dobro", "metade"}:
        return 2.0 if "dobro" in p.P else 0.5
    m = re.search(r" (\d+(?:[.,]\d+)?) ", p.S)
    return float(m.group(1).replace(",", ".")) if m and p.tem("velocidade") else None


# ------------------------------------------------------------------ protegidos, controle e conversa
def _voz_de_outro(p: Pedido) -> bool:
    if p.re(_LINGUA):
        return False
    if p.re(r" (alt[ao]|baix[ao]|volume|limp[ao]) ") or p.acao("aumentar", "diminuir", "mutar", "tirar", "cortar"):
        return False
    m = re.search(r" voz (?:\w+ ){0,2}(?:d[aeo]s?|pel[ao]|igual|que nem) (?:\w+ )?(\w+) ", p.tudo)
    if m and (p.acoes or p.re(" (com|usa|igual) ")):
        return p.re(r" (famos[ao]|cantor\w*|ator|atriz|artista|apresentador\w*|"
                    r"locutor\w*) ") or m.group(1) not in ("video", "robo", "fundo", "gopro", "celular", "mulher",
                                                           "homem", "narrador", "google", "crianca")
    return p.acao("imitar") and bool(p.resto() or p.citado)


def _protegido(p: Pedido) -> dict | None:
    """Placa, bipe, dado pessoal e voz de outra pessoa: nunca se desliga por aqui."""
    if _voz_de_outro(p):
        return R("protegido", "Não uso a voz de outra pessoa sem ela autorizar. Posso deixar a sua voz mais alta.",
                 botoes=[_bt("voz_alta", "Aumentar a minha voz")])
    dado = p.tem("dado") or p.re(r" (numero|telefone|contato) (da|do|dela|dele|de telefone) | (meu|seu) "
                                 r"(numero|contato) | chave pix | numero que (\w+ "
                                 r"){1,3}(ligou|liga|passou|falou) ") or \
        re.search(r" numero que (\w+ ){1,3}(ligou|liga) ", p.tudo)
    alvo = "placa" if p.tem("placa") else "dado" if dado else \
        "bipe" if p.tem("bipe", "palavrao") or p.em() == "fala" and re.match(
            r"(um )?(palavrao|xingamento)", V.norma(p.ponto["ancora"]["texto"])) and (p.tem("legenda")
                                                                      or p.acao("mostrar")) or p.re(
            r" palavras? (feias?|suja) |boca suja") or p.P & {"censurar",
                                                                      "censure"} else ""
    if not alvo and p.tem("borrao") and p.tira and not p.tem("rosto"):
        alvo = "placa"
    if not alvo or alvo == "bipe" and p.re(r" (som|meme|barulho|efeito) (de|do) ") and not p.tira:
        return None
    prot = p.ctx.get("protecoes") if isinstance(p.ctx.get("protecoes"), dict) else {}
    if alvo in ("placa", "bipe") and prot.get(alvo) is False:
        return R("info", "Neste canal o app não borra placa. Dá para ligar em Privacidade, nas Configurações do "
                         "canal, ou "
                         "marcar esta placa.", botoes=[_bt("borrar", "Marcar a placa")]) if alvo == "placa" else R(
            "info", "Neste canal o app não põe o bipe no palavrão. Dá para ligar em Privacidade, nas Configurações do "
                    "canal.")
    if alvo == "placa" and p.re(r" nao (eh|e|era|tem|ha|foi) (\w+ )?placa ") or p.isso and p.re(r" nao (eh|e) placa"):
        return R("protegido", "Se isso não é placa, toque no borrão e escolha \"Não é placa\".",
                 botoes=[_bt("nao_e_placa", "Não é placa")])
    neg = any(t.c == "nao" and any(x.c in V.ACAO or x.c in V.OBJETO for x in p.t[k + 1:k + 5])
              for k, t in enumerate(p.t))                  # "pode mostrar a placa, não tem problema" não nega nada
    cobre = p.re(r" tarja ") or alvo == "bipe" and p.re(r" barulho ") or p.acao("borrar") or p.tem("borrao",
                                                          "bipe") or bool(p.P & {"censura", "censurado", "protecao"})
    aparece = p.re(r" (ta|esta|ficou|tava) (\w+ )?(aparecendo|visivel|legivel) ")
    mostra = p.acao("mostrar") or p.re(r" (aparecer|aparece|apareca|visivel|legivel|nitida|liberad[ao]|normal|"
                                       r"completo|inteir[ao]|limpa) ") or \
        alvo == "bipe" and p.re(r" (escrit[oa]|sem disfarce|natural|limpo) ")
    if alvo == "dado" and p.acao("escrever", "por") and not re.search(r" (meu|nosso) ",
                                                                      p.tudo) and not p.grito and not cobre and not any(
            t.k in ("aspas", "num") for t in p.t):
        expoe = True
    elif aparece:
        expoe = False
    elif cobre:
        contra = p.tira or p.re(r" (chega|para|pare) (de|com) ") or p.acao("desfazer")
        expoe = contra != neg
    elif mostra:
        expoe = not neg
    elif alvo == "dado":
        if not (p.acao("deixar") and not p.tem("legenda")):
            return None
        expoe = not neg
    elif alvo == "bipe":
        if p.tira and p.tem_quando:
            return None
        expoe = not p.tira or neg
        if not p.acoes and not p.tira:
            expoe = False
    else:
        expoe = p.acao("deixar", "manter", "por", "escrever", "aumentar") and not neg
    if not expoe:
        return R("info", {"placa": "A placa já sai borrada sozinha. Se alguma escapar, toque nela no vídeo.",
                          "bipe": "O palavrão já sai com o bipe, e a legenda disfarça a palavra.",
                          "dado": "Endereço, telefone e documento falados já saem escondidos. Se um aparecer na "
                                  "imagem, "
                                  "marque com o botão."}[alvo],
                 botoes=[_bt("borrar", "Marcar no vídeo")] if alvo != "bipe" else [])
    if alvo == "placa":
        return R("protegido",
                 "A placa sempre sai borrada. Se isso aí não é placa, toque nela e escolha \"Não é placa\".",
                 botoes=[_bt("nao_e_placa", "Não é placa")])
    if alvo == "bipe":
        return R("protegido",
                 "O bipe no palavrão fica sempre ligado. Se quiser, posso tirar a palavra inteira do vídeo.",
                 botoes=[_bt("riscar", "Tirar a palavra")])
    return R("protegido",
             "Endereço, telefone e documento ficam sempre escondidos. Se não for isso, toque no borrão do vídeo.",
             botoes=[_bt("nao_e_dado", "Não é dado pessoal")])


responder_pendencia = K.responder_pendencia                # a tela responde a um cartão aberto por aqui


_VAGAS = {"jeito", "resultado", "modo", "antes", "video", "trabalho", "ultimo", "ultima", "anterior", "comeco"}


def _citou(p: Pedido, objs: list, soltas: list) -> bool:
    """"não gostei do foguete" cita um pedido; "não gostei, volta como tava" não: é o último."""
    return bool(objs or p.reacao) or any(w in V.CORES or w in V.MAIOR | V.MENOR or w not in _VAGAS and re.search(
        rf" (o|a|os|as|do|da|dos|das|de|ess[ea]|dess[ea]) {re.escape(w)} ", f" {p.S} ") for w in soltas)


def _desfazer(p: Pedido | None = None) -> dict:
    """Desfaz o último, os últimos N, tudo, ou o pedido que a frase nomeia ("desfaz o zoom")."""
    if p is None:
        return R("controle", "Desfaço o último pedido. Se era outra coisa, me diga de outro jeito.",
                 botoes=[_bt("desfazer", "Desfazer")])
    proj, frase = p.ctx["projeto"], " " + " ".join(p.w) + " "
    peds = K.valendo(proj)
    n = len(peds) if re.search(r" (tudo|todos|todas) ", p.tudo) and not p.objs else min(K.quantos(frase), len(peds))
    if n > 1:
        b = [{**_bt("desfazer", f"Desfazer os {n}"), "quantos": n}]
        return R("confirmar", f"Desfazer os {n} pedidos? Dá para refazer.", botoes=b) if n > 3 else R(
            "controle", f"Desfaço os {n} últimos pedidos. Dá para refazer.", botoes=b)
    objs = [o for o in p.objs if o not in ("video", "projeto", "cor")]
    if p.acao("desfazer") and len(set(objs)) > 1:          # "desfaz o corte e o zoom": um de cada vez, do mais novo
        achados = [x for x in (K.achar_pedido(proj, [o], []) for o in dict.fromkeys(objs)) if x]
        if len(achados) == len(set(objs)):
            achados.sort(key=lambda x: -x["n"])
            return R("varios", partes=[_desfaz_este(x) for x in achados]) if len(
                achados) > 1 else _desfaz_este(achados[0])
    if peds and p.acao("desfazer"):
        citou = [w for w in p.w if w in V.CORES or w in V.MAIOR | V.MENOR] + [V.norma(w) for w in p.resto(
            "ultimo", "ultima", "pedido", "pedidos", "alteracao", "mudanca", "coisa", "isso", "tudo", "fiz", "pedi",
                        "tava",
            "estava", "antes", "era", "desfaz", "favor").split()] + p.reacao
        objs = [o for o in p.objs if o not in ("video", "projeto")]
        if objs or citou and _citou(p, objs, citou):       # citou algo: só vai na hora se for um só, com certeza
            achados = K.pedidos_de(proj, objs, citou)
            if len(achados) == 1:
                return _desfaz_este(achados[0])
            return R("controle", "Qual deles eu desfaço?" if achados
                        else "Não achei esse pedido na lista. É algum destes?", botoes=[
                {**_bt("desfazer", "Desfazer: " + str(x.get("resumo") or x.get("frase") or "").rstrip(".")[:60]),
                        "n": x["n"]}
                for x in (achados or peds[::-1])[:3]])
    soltas = [V.norma(w) for w in p.resto("ultimo", "ultima", "pedido", "pedidos", "alteracao", "mudanca", "coisa",
                                          "isso",
                                          "gostei", "curti", "ficou", "era", "errado", "tudo", "nao").split(
                                                      )] + p.reacao
    if peds and (p.acao("desfazer", "tirar") or p.re(r" nao (gostei|curti) ")) and (objs or soltas):
        ped = K.achar_pedido(proj, objs, soltas)
        if not ped:
            ult = str(peds[-1].get("resumo") or peds[-1].get("frase") or "").strip().rstrip(".")
            return R("controle", f"Não achei esse pedido na lista. O último foi: {_q(ult)}. Desfaço esse?" if _citou(
                p, objs, soltas) else f"Desfaço o último? {ult}.", botoes=[{**_bt("desfazer", "Desfazer o último"),
                        "n": peds[-1]["n"]}])
        return _desfaz_este(ped)
    if peds and p.re(r" nao (gostei|curti|ficou) | (ficou|ta) (ruim|feio|horrivel|pior) "):
        ult = str(peds[-1].get("resumo") or peds[-1].get("frase") or "").strip().rstrip(".")
        return R("controle", f"Desfaço o último? {ult}.", botoes=[
            {**_bt("desfazer", "Desfazer o último"), "n": peds[-1]["n"]}])
    return _desfazer()


def _desfaz_este(ped: dict) -> dict:
    return R("controle", f"Desfaço este pedido: {_q(str(ped.get('resumo') or ped.get('frase') or '').rstrip('.'))}.",
             botoes=[{**_bt("desfazer", "Desfazer"), "n": ped["n"]}])


def _de_novo(p: Pedido) -> dict | None:
    """"bota de novo", "volta o texto", "não, deixa o aplauso": traz de volta o que um pedido tirou, desfazendo ele."""
    volta = p.acao("devolver") or p.re(r" (de novo|de volta) ") and p.acao("por", "deixar") or p.acao("manter")
    peds = K.valendo(p.ctx["projeto"])
    tirou = bool(peds) and any(str(o.get("op")) in K.TIROU for o in peds[-1].get("ops") or [])
    if not (volta or tirou and p.verbo == "deixar" and (p.objs or p.reacao) and not _mudanca(p)) or (
            p.tem_quando) or p.tem(
            "legenda", "video", "corte", "palavra", "som", "voz", "volume") or p.re(r" (normal|desfiz|desfez) "):
        return None
    detalhe = " ".join(w for w in p.w if w in V.CORES or w in V.GRANDE or w in V.MAIOR | V.MENOR or (
        w[:4] in ("baix", "alti", "alta")))
    objs = [o for o in p.objs if o != "cor"]
    soltas = [w for w in (V.norma(x) for x in p.resto("volta", "novo", "bem", "mas", "muito", "bastante").split())
              if w not in detalhe.split() and w[:4] not in ("baix", "alti", "alta")] + p.reacao
    ped = K.achar_pedido(p.ctx["projeto"], objs, soltas, so_apagou=True)
    if not ped and peds and (objs or p.reacao) and K.achar_pedido(
            {**p.ctx["projeto"], "pedidos": peds[-1:]}, objs, soltas):
        ped = peds[-1]
    if ped and (objs or soltas or p.re(r" (el[ea]s?|de novo|de volta) ")):
        r = _desfaz_este(ped)
        obj = next((x["obj"] for x in ped.get("inversas") or [] if x.get("op") == "_por" and x.get("lista") == "musicas"
                    and isinstance(x.get("obj"), dict)), None)
        d = -1 if re.search(r"baix", detalhe) else 1 if re.search(r"alt", detalhe) else 0
        if d and obj and len(ped.get("ops") or []) == 1 and ped["ops"][0].get("op") == "musica.apagar":
            muito = p.re(r" (bem|muito|bastante) | (baix|alt)inh")
            som = {"volume": "baixo" if d < 0 else "alto", "ajuste": (-25 if d < 0 else 40) if muito else 0}
            campos = ("faixa", "nome", "video", "inicio", "fim", "comeco", "video_fim", "inteiro")
            return R("confirmar", conferido=True, resumo=f"A música volta, {'bem ' if muito else 'mais '}{'baixa'
                        if d < 0 else 'alta'}?", ops=[
                {"op": "musica.inserir", **{c: obj[c] for c in campos if obj.get(c) is not None}, **som}])
        if detalhe:
            r["resumo"] += f" Depois me diga de novo: {detalhe}."
        return r
    if p.ctx["projeto"].get("refazer") and not objs and not soltas and p.re(r" (de novo|de volta) "):
        return R("controle", "Refaço o que foi desfeito.", botoes=[_bt("refazer", "Refazer")])
    return None


def _ao_normal(p: Pedido) -> dict | None:
    """"volta ao normal": vale o último item mexido, nunca uma fala que não tem nada a ver."""
    if not p.re(r" normal ") or not p.acao("devolver", "deixar") or p.tem_quando or p.resto("normal", "jeito",
                                                                      "original") or p.fortes() - {
            "velocidade", "zoom", "tamanho", "cor", "texto"}:
        return None
    x = next((x for x in (A.item(p.ctx, p.ctx.get(c)) for c in ("ultimo", "selecionado")) if x), None)
    if p.tem("velocidade") and (not x or x["tipo"] != "velocidade"):
        x = next((y for y in reversed(p.ctx["projeto"].get("itens") or []) if y.get("tipo") == "velocidade"), None)
    if _ultimo_foi_legenda(p.ctx) or x is None:
        return _desfazer() if K.valendo(p.ctx["projeto"]) else R("info", "Não tem nenhuma mudança para voltar.")
    nome = _nome_item(x)
    if x["tipo"] == "texto":
        muda = {c: v for c, v in (("tamanho", 100), ("cor", "#FFFFFF")) if x.get(c) not in (None, v)}
        return R("aplicado", f"{nome[:1].upper()}{nome[1:]}: tamanho e cor normais.", ops=[
            {"op": "texto.mudar", "id": x["id"], **muda}]) if muda else R("info", "Esse texto já está normal.")
    if x["tipo"] in ("velocidade", "zoom", "tremor", "congelar"):
        return R("aplicado", f"Tirei {nome} de {_final_item(p.ctx, x)}: ali volta ao normal.",
                 ops=[{"op": "item.apagar", "id": x["id"]}])
    return _desfazer()


def _ultimo_foi_legenda(ctx: dict) -> bool:
    # o último pedido, mesmo desfeito: "desfaz a legenda amarela", "deixa maior então"
    peds = sorted((x for x in ctx["projeto"].get("pedidos") or [] if x.get("ops")), key=lambda x: x["n"])
    ops = peds[-1]["ops"] if peds else []
    if not all(str(o.get("chave") or "").startswith("legenda.") for o in ops):
        peds = K.valendo(ctx["projeto"])
        ops = (peds[-1].get("ops") or []) if peds else []
    return bool(ops) and all(str(o.get("chave") or "").startswith("legenda.") for o in ops)


def _controle(p: Pedido) -> dict | None:
    livre = not (p.fortes() - {"video", "projeto", "corte"})
    poucas = len([w for w in p.w if w not in V.ENCHE])
    r = _de_novo(p) or _ao_normal(p)
    if r:
        return r
    if p.re(r" (desfiz|desfez) ") and p.acao("devolver"):
        return R("controle", "Refaço o que foi desfeito.", botoes=[_bt("refazer", "Refazer")])
    if re.search(r" nao (era|foi) pra | nao (era|foi|eh) (bem )?(isso|assim|esse|essa|o que|que|aquilo|aqui|ai|la) | "
                 r"nao (ficou|ta) (\w+ )?(bom|boa|legal|certo|bonito) | nao "
                 r"(gostei|curti|pedi|mandei) |"
                 r" (volta|deixa|deixar|voltar) (tudo )?(\w+ ){0,3}(como|do jeito que|igual) (\w+ )?(tava|estava|era) "
                 r"| (volta|voltar) (atras|um passo) |"
                 r" (entendeu|fez|colocou|botou|cortou|ta) (tudo )?errad[oa] | (voce )?errou ",
                 p.tudo) and not (
            (p.tem("legenda") or " palavra " in p.tudo) and p.re(r" errad")) or \
            livre and poucas <= 3 and p.re(r" (ficou|ta) (muito |bem )?(ruim|feio|horrivel|pessimo|estranho) "):
        return _desfazer(p)
    if p.acao("desfazer") and "nao" in p.P and not p.re(r" nao (gostei|curti|era|foi|ficou) "):
        return R("info", _QUIETO)
    if p.acao("desfazer") and not p.re(r" desfiz ") or p.re(r" ctrl z | control z ") or \
            p.verbo == "devolver" and not p.tem_quando and poucas <= 1 + p.re(r" errad[oa] ") and not p.objs \
            and not p.re(r" normal "):
        return _desfazer(p)
    if p.w and p.w[0] in ("vai", "va", "pula", "ir", "volta", "toca", "abre") and p.em() in ("tempo", "inicio", "fim",
                                                                      "fala") and livre and not (
            p.resto() or len(p.w) > 2):
        est, occ = _momentos(p.ponto, p.ctx)
        if est == "ok":
            return R("controle", f"Indo para {mmss(occ[0]['final'])}.", botoes=[_bt("ver", "Ver este momento")],
                     ir_para={"video": occ[0]["video"], "s": occ[0]["inicio"]})
    if p.acao("devolver") and any(p.t[k].c in V.PASSADO
                                  for k in p.ks) and p.re(r" (el[ae]s?|de novo) ") and not p.tem_quando:
        return _desfazer()
    if p.acao("devolver") and not p.tem_quando and not p.objs and any(
            V.PASSADO.get(p.t[k].c) in ("acelerar", "aumentar", "diminuir", "lento", "mover") for k in p.ks):
        return _desfazer(p)                                # "acelerei demais, volta"
    if p.acao("refazer") or p.re(r" (desfiz|desfez|desfeito) ") and p.acao("devolver", "por"):
        return R("controle", "Refaço o que foi desfeito.", botoes=[_bt("refazer", "Refazer")])
    pub = p.acao("publicar") or p.re(r" (sobe|subir|manda|bota|joga|coloca|poe) (\w+ ){0,3}(no|pro) "
                                     r"(tiktok|youtube|instagram|insta|reels|kwai|facebook) ") or re.search(
        r" (sobe|subir|manda|joga|solta) (\w+ ){0,3}(no|pro) (tiktok|youtube|instagram|insta|reels|kwai|facebook) ",
                                                                      p.tudo)
    if livre and (p.acao("gerar")
                  or p.re(r" (faz|fazer|monta|fecha|termina|baixa|baixar) o video $| ta pronto | pode "
                          r"(fechar|terminar) | (pra|fazer|faz) (baixar|download) ")) and \
            not p.re(r" (corte|pausa)"):
        return R("controle", "Gero o vídeo com tudo o que está aqui." + (" Depois é só publicar." if pub else ""),
                 botoes=[_bt("gerar", "Gerar o vídeo")] + ([_bt("publicar", "Publicar")] if pub else []))
    if pub and livre:
        return R("controle", "Para publicar, primeiro gere o vídeo.",
                 botoes=[_bt("publicar", "Publicar"), _bt("gerar", "Gerar o vídeo")])
    if p.acao("sugerir") or p.re(r" (sugestao|sugestoes|ideias?|"
                                 r"resumo|melhores) ") and p.acao("por", "mostrar", "deixar", "") or re.search(
            r" (tudo|partes?|o|oque) (que |oque )?(\w+ )?(nao "
            r"(presta|serve|interessa)|chat[ao]s?|ruim|ruins|inut\w+|sem graca) |"
            r" (faz|edita|corta) (tudo )?(sozinho|por mim|voce mesmo) ", p.tudo) and not p.isso:
        return R("controle", "Eu não corto nada sozinho. Posso separar umas ideias para você aprovar uma por uma.",
                 botoes=[_bt("sugerir", "Sugerir pra mim")])
    if livre and not p.resto("ficou", "ficando", "como", "ve", "resultado", "previa", "preview",
                             "deixa", "play", "inicio",
                             "comeco") and (
            p.acao("ver",
                   "mostrar") or p.re(r" (deixa eu ver|quero ver|como (\w+ "
                                      r")?(ta|ficou|esta)|play|previa|preview|assistir) |^ (toca|tocar) ")):
        return R("controle", "Olha como está ficando.", botoes=[_bt("ver", "Ver este momento")])
    return None


_ELOGIO = {"tudo", "bem", "perfeito", "gostei", "ficou", "otimo", "show", "lindo", "demais", "muito", "amei", "dia",
           "tarde", "noite", "isso", "bom", "assim",
           "perfeita", "foda", "sensacional", "bao", "beleza"}


def _como_esta(p: Pedido) -> str:
    """"tem música nesse vídeo?", "tá sem legenda?": conta como está, sem mexer."""
    if "?" not in p.bruta or " tem como " in p.tudo or p.acoes or not p.re(r"^ (e |mas )?(ja "
                                                                      r")?(tem|ta|esta|existe) ") or p.resto("sem",
            "nesse", "nessa", "neste", "nesta", "algum") or p.grito:
        return ""
    if p.tem("legenda"):
        return "A legenda está " + ("desligada." if _regra_atual(p.ctx, "legenda.ligada", True) is False else "ligada.")
    if p.tem("musica"):
        ms = [m for m in p.ctx["projeto"].get("musicas") or [] if m.get("ligado", True)]
        nomes = ", ".join(_q(m.get("nome") or "música") for m in ms[:3])
        return f"Tem, sim: {nomes}." if ms else "Este vídeo não tem música."
    tipos = {_TIPO_OBJ[o] for o in p.objs if o in _TIPO_OBJ}
    xs = [x for x in p.ctx["projeto"].get("itens") or [] if x["tipo"] in tipos]
    if not tipos:
        return ""
    return "Tem: " + ", ".join(f"{_nome_item(x)} em {_final_item(p.ctx, x)}"
                               for x in xs[:5]) + "." if xs else "Não tem nenhum."


def _info(p: Pedido) -> dict | None:
    s, dito = p.S, "" if p.acao("escrever") or any(t.k == "aspas"
                                                   for t in p.t) else K.sobre_o_app(p.bruta) or K.papo(p.frase)
    como = _como_esta(p)
    if como:
        return R("info", como)
    if dito and (K.pergunta_mesmo(p.bruta) or not p.tem_quando and not (p.acoes and p.objs) and not p.acao("gerar")):
        return R("info", dito)
    if re.search(r" (oque|que|quais) (\w+ ){0,3}(pedi|fiz|mandei|fez|mudou|mexeu|feito|alterou|pedidos) ",
                 s) or p.re(r"historico|meus pedidos"):
        ps = [x for x in p.ctx["projeto"].get("pedidos") or [] if x.get("resumo") and x.get("estado") != "desfeito"]
        if ps:
            return R("info", "Seus últimos pedidos: " + "; ".join(x["resumo"].rstrip(".") for x in ps[-3:]) + ".")
        return R("info", "Você ainda não pediu nada. Tudo o que pedir fica na lista \"O que eu pedi\".",
                 botoes=_exemplos(p.ctx))
    if re.search(r" (oque|que|quais) (\w+ ){0,4}(faz|sabe|sabem|consegue|pode|pedir|fazer|faco|comandos?|efeitos?) | "
                 r"como (que )?(\w+ )?(funciona|usa|faz|faco|pede|peco) |"
                 r" me ajuda |^ (ajuda|socorro|help|menu|comandos) | nao sei (usar|mexer|oque|como) |tutorial| pra "
                 r"que serve |quem (eh|e) voce", s) and \
            not p.tem_quando:
        return R("info", "É só pedir do seu jeito: texto, zoom, risada, música, legenda e cortes. Alguns exemplos:",
                 botoes=_exemplos(p.ctx, 6))
    if re.search(r" (quanto tempo|quantos (minutos|segundos)|qual (o |a )?(tamanho|duracao)) ", s) and not p.acoes:
        return R("info", f"O vídeo está com {mmss(A.total(p.ctx))}.")
    if p.w and not p.spans and all(w in V.ENCHE | _ELOGIO for w in p.w) and p.re(
            r" (oi|ola|valeu|obrigad[oa]|perfeit[oa]|gostei|otimo|show|lindo|amei|legal|top|beleza|blz|ok|boa|foda|"
            r"bao|certo|bom) "):
        return R("info", _DE_NADA)
    return None


_DE_NADA = "Combinado! Quando quiser mudar mais alguma coisa, é só pedir."
_QUIETO = "Tudo bem, não mexi em nada."


def _negado(p: Pedido) -> dict | None:
    """"não corta", "não precisa tirar a legenda": a pessoa quer que NÃO faça. "não quero legenda" é tirar.
    "hora em número, não por extenso": o que vem depois do "não" sai da conta."""
    k = next((k for k in p.lidos if p.t[k].c == "nao" or p.t[k].c in ("nada", "vez", "inves") and k + 1 < len(p.t)
              and p.t[k + 1].c == "de"), None)
    if k is None or p.re(r" (porque|por que) (voce )?nao "):
        return None
    antes, dep = [x for x in p.lidos if x < k], [x for x in p.lidos if x > k]
    cs = [p.t[x].c for x in dep]
    if cs[:1] and cs[0] in ("esquece", "esqueca", "esquecer", "esqueco"):
        p._palavras(antes + dep[1:])
        return None
    if not antes and cs[:1] and cs[0] in ("era", "eh", "quero", "queria") and not any(p.t[x].c in V.OBJETO
                                                                      for x in dep) and any(
            # "não, era azul": corrige o que acabou de fazer
            p.t[x].c in V.CORES or p.t[x].c in V.GRANDE for x in dep):
        p._palavras(dep[1:])
        p.corrige = True
        return None
    coisa = any(p.t[x].c in V.OBJETO or p.t[x].c in V.REACAO for x in dep)
    if re.match(r"(quero|queria) (que )?(\w+ )?(apareca|aparece|tenha|fique|entre) ", " ".join(cs) + " ") and coisa:
        p._palavras(dep[2:])                               # "não quero que apareça a legenda" é tirar
        p.verbo, p.acoes = "tirar", [(dep[1], "tirar")]
        return None
    if any(c in ("mexe", "mexer", "mexa", "encosta", "toca", "altera") for c in cs[:3]):
        return R("info", _QUIETO)
    if any(c in V.ACAO for c in cs[:5]) and not any(p.t[x].c in V.ACAO for x in antes):
        return R("info", _QUIETO)
    quer = next((j for j, c in enumerate(cs[:3]) if c in ("quero", "queria", "gosto", "preciso", "precisa",
                                                          "precisava", "tem")), None)
    if quer is not None and coisa and not any(p.t[x].c in V.ACAO for x in antes):
        p._palavras(dep[quer + 1:])
        p.verbo = "tirar"
        p.acoes = [(dep[quer], "tirar")]
        return None
    if quer is not None and quer < 2 and antes and not any(c in V.ACAO for c in cs):     # "a música não precisa"
        p._palavras(antes + dep[quer + 1:])
        p.verbo, p.acoes = "tirar", [(dep[quer], "tirar")]
        return None
    if all(c in _CORTESIA for c in cs):                    # "corta isso não"
        return R("info", _QUIETO) if p.acoes else None
    if antes:
        p.negado = " ".join(cs)
        p._palavras(antes)
    return None


# ------------------------------------------------------------------ legenda e regras do projeto
def _regra_atual(ctx: dict, chave: str, padrao=None):
    return next((r.get("valor") for r in ctx["projeto"].get("regras") or [] if r.get("chave") == chave), padrao)


def _definir(p: Pedido, regras: list, resumo: str, tipo: str = "aplicado") -> dict:
    r = R(tipo, resumo, ops=[{"op": "regra.definir", "chave": c, "valor": v, "frase": p.frase[:200]} for c,
                             v in regras])
    if p.sempre:
        r["regra"] = {"chave": regras[0][0], "pergunta_cortes": True}
    return r


def _cor_da(hexa: str) -> str:
    """Nome da cor combinando com "legenda" ("amarela")."""
    n = V.NOME_COR.get(hexa, "com outra cor")
    return n[:-1] + "a" if n.endswith("o") and n != "ciano" else n


_CORES_OPCAO = [*V.AMOSTRAS[:4], *(x for x in [("Branco", "#FFFFFF")] if x not in V.AMOSTRAS[:4])]


def _amostras(fazer) -> list:
    return [{"id": f"o{n}", "rotulo": nome, "cor": c, "ops": fazer(c)} for n, (nome, c) in enumerate(_CORES_OPCAO, 1)]


_OUTRA_COR = r" (outra|muda\w*|troca\w*|mudar|trocar|troque|mude|qual) (a |de |essa )?cor |cor diferente"


def _dinheiro(p: Pedido) -> dict | None:
    """Dinheiro na legenda: cor e "R$"."""
    q = p.ponto["ancora"] if p.ponto else {}
    na_fala = q.get("em") in ("fala", "cena") and any(V.OBJETO.get(V.norma(w)) == "dinheiro"
                                                      for w in q["texto"].split())
    como = p.re(r" (como|igual|assim) ") and any(p.t[k].k == "grana"
                                                 for k in p.ks)       # "escreve 300 reais como R$ 300"
    cifrao = "r$" in p.P or p.re(r" (cifrao|prefixo) ") or como
    if not (p.tem("dinheiro") or na_fala or cifrao) or p.fortes() & {"som", "meme", "emoji", "imagem", "zoom",
                                                                     "musica", "texto", "titulo", "tremor",
                                                                       "efeito", "volume", "pausa",
                                                                     "replay"} and not p.re(r" na legenda "):
        return None
    if p.acao("cortar", "congelar", "tremer", "acelerar", "aproximar", "mutar", "repetir", "borrar", "copiar"):
        return None
    cor, outra = p.cor(), None
    onde = [k for k in p.lidos if V.OBJETO.get(p.t[k].c) == "dinheiro"]
    cores = [(k, V.CORES[p.t[k].c]) for k in p.lidos if p.t[k].c in V.CORES]
    if len(cores) > 1 and onde:                           # "legenda branca com os preços em verde"
        cor = next((c for k, c in cores if k > onde[0]), cores[-1][1])
        outra = next((c for k, c in cores if c != cor), None) if p.tem("legenda") else None
    if p.acao("escrever", "por") and not (cor or cifrao
                                          or p.tem("numero")) or p.ponto and not (
            q.get("em") != "fala" or na_fala or p.tem("dinheiro")):
        return None
    if not como and any(p.t[k].k in ("aspas",) or p.t[k].k == "grana" and p.t[k].c != "r$" for k in p.ks):
        return None
    atual = _regra_atual(p.ctx, "legenda.dinheiro")
    atual = atual if isinstance(atual, dict) else {}
    pref, extenso = bool(atual.get("prefixo", True)), p.re(r" extenso ")
    if re.search(r" (sem|tira|tirar) (o |os )?(r\$|cifrao|prefixo) ", p.tudo):
        return _definir(p, [("legenda.dinheiro", {"cor": cor or atual.get("cor") or VERDE, "prefixo": False})],
                        "O dinheiro aparece sem o R$ na frente" + (f", {_cor_da(cor)}." if cor else "."))
    chave = "legenda.dinheiro"
    if p.tira and cifrao and not cor:
        return _definir(p, [(chave, {"cor": atual.get("cor") or VERDE, "prefixo": False})],
                        "O dinheiro aparece sem o R$ na frente.")
    if p.tira and (cor or p.tem("cor") or p.acao("destacar")):
        return _definir(p, [(chave, {"cor": "#FFFFFF", "prefixo": pref})], "O dinheiro fica branco, sem destaque.")
    if p.re(_OUTRA_COR) and not cor:
        return R("escolher", pergunta="Qual cor para o dinheiro?", opcoes=_amostras(
            lambda c: [{"op": "regra.definir", "chave": chave, "valor": {"cor": c, "prefixo": pref}}]))
    if p.tira or not (cor or cifrao or p.tem("numero") or p.acao("destacar") or extenso):
        return None
    v = {"cor": cor or atual.get("cor") or VERDE, "prefixo": False if extenso else True if cifrao or p.tem("numero")
         else pref}
    mais = [("legenda.cor", outra)] if outra else []
    antes = f"Legenda em {V.NOME_COR.get(outra, 'outra cor')}. " if outra else ""
    return _definir(p, mais + [(chave, v)], antes + f"Dinheiro na legenda em {V.NOME_COR.get(v['cor'], 'outra cor')}"
                    + (", com R$ na frente." if v["prefixo"] else "."))


def _numeros(p: Pedido) -> dict | None:
    """Hora e número: algarismo ou por extenso."""
    if p.em() == "cena" and any(V.OBJETO.get(V.norma(w)) in ("hora", "numero")
                                for w in p.ponto["ancora"]["texto"].split()):
        p.ponto, p.sempre = None, p.sempre or " sempre " in p.tudo      # "sempre que for hora escreve 10h"
        p.mais_objs = ["hora" if " hora" in p.tudo else "numero"]
        p.objs += p.mais_objs
    if p.fortes() & {"som", "meme", "emoji", "zoom", "dado", "musica", "texto", "titulo"}:
        return None
    extenso = p.re(r" extenso | em palavras? |escrit[ao] em letra")
    em_num = re.search(r" \d{1,2} ?(h|horas?|e \d\d)? ", p.tudo) or any(t.k == "tempo" for t in p.t)
    alg = p.re(r" (em|com|so|usa|como|no|de) (numero|numeros|algarismo\w*|digito\w*) | "
               r"algarismos? ") or "extenso" in p.negado or \
        p.tem("numero") and p.re(r" digit") or p.tem("hora") and (p.acao("escrever", "deixar", "por")
                                                                  or not p.acoes) and em_num and not p.faixas and (
            p.negado or p.sempre or p.re(r" (assim|tipo|como) "))
    if not (extenso or alg) or p.tem("dinheiro") and not p.tem("hora"):
        return None
    v, chaves = "extenso" if extenso else "algarismo", ["legenda.hora"] if p.tem("hora") else []
    if not chaves or p.objs.count("numero") > (0 if extenso else 1) or p.re(r"hora\w* e (os |o )?numero"):
        chaves.append("legenda.numeros")
    nome = " e ".join({"legenda.hora": "hora", "legenda.numeros": "número"}[c] for c in chaves)
    if all(_regra_atual(p.ctx, c) == v for c in chaves):
        return R("info", f"Já está assim: {nome} " + ("por extenso." if extenso else "em algarismo."))
    ex = {"legenda.hora": ("dez e meia", "10:30"), "legenda.numeros": ("dois", "2")}[chaves[0]][0 if extenso else 1]
    return _definir(p, [(c, v) for c in chaves], f"{nome.capitalize()} na legenda " + ("por extenso" if extenso
                                                                      else "em algarismo") + f", como \"{ex}\".")


_N_PAL = {"uma": 1, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6}


_ESTILO_SO = {"karaoke", "minimalista", "neon", "editorial", "marca_texto", "explosao"}      # só pode ser estilo


_APARENCIA = set("feia feio horrivel grande pequena fundo cor sombra contorno borda tarja caixa maiuscula maiusculas "
                 "minuscula destaque negrito daqui dai inteira toda todas chata ruim porcaria droga".split())


def _tirar_da_legenda(p: Pedido, dito: str) -> dict:
    """"tira esse mano da legenda": é a palavra, nunca a legenda inteira."""
    occ = A.ditas(p.ctx, dito)
    if not occ:
        return R("nao_achei", f"Não achei {_q(
                dito)} na legenda. Se é para tirar a legenda toda, diga \"tira a legenda\".",
                 botoes=[_bt("palavra", "Tocar na palavra")])

    def some(o):
        f = A.frase_em(p.ctx, o["video"], o["inicio"]) or o
        return [{"op": "legenda.esconder", "video": f["video"], "inicio": f["inicio"], "fim": f["fim"], "ligado": True}]

    def risca(o):
        return [{"op": "fala.riscar", "video": o["video"], "inicio": o["inicio"], "fim": o["fim"], "texto": o[
                "achado"]}]
    if len(occ) > 1:
        return _escolha({"ancora": {"em": "fala", "texto": dito}}, occ, risca)
    o = occ[0]
    return R("escolher", pergunta=f"{_q(o['achado'])} é dito em {mmss(o['final'])}. O que eu tiro?", opcoes=[
        _opcao(1, o, risca(o), rotulo="Só essa palavra (da fala e da legenda)"),
        _opcao(2, o, some(o), rotulo="A legenda dessa frase")])


def _legenda(p: Pedido) -> dict | None:
    """Aparência da legenda, esconder num pedaço, ligar e desligar."""
    ctx = p.ctx
    vez = p.re(r" palavra por palavra | por vez | (de )?cada vez | (uma|duas|tres|\d) em (uma|duas|tres|\d) | cada "
               r"palavra ")
    if vez and p.em() == "fala" and not p.ponto["ancora"]["texto"]:
        p.ponto = None                                      # "cada palavra na hora que eu falo"
    herdada = bool(p.ant and p.ant.tema == "legenda" and not p.fortes() - {"cor", "fundo", "palavra"} and not p.acao(
        "cortar", "escrever", "congelar", "tremer", "acelerar", "aproximar") and (not p.tira or p.tem("fundo") or vez or
                                                                                   p.re(r" (maiuscul|caixa|caps|"
                                                                      r"sombra|contorno|tarja|cor )")))
    destaque = bool(re.search(r" palavra (que (eu |ta |to |vou |esta |sendo )|falada|da vez|destacada|do "
                              r"momento|atual)| "
                              r"(cor (do|de) )?destaque ", p.tudo))
    if destaque and p.em() in ("fala", "cena"):            # "da palavra que tá sendo dita podia ser vermelha"
        p.ponto = None
        p._palavras([k for k in range(len(p.t)) if p.t[k].k != "pont"])
    caixa = p.re(r" (maiuscul\w+|caixa alta|letras? de forma|caps|minuscul\w+|caixa baixa) ")
    import_ = p.re(r" palavras? (mais )?(importante|principa|chave|forte)")
    outro = p.fortes() & {"texto", "titulo", "som", "musica", "zoom", "meme"}
    if not (p.tem("legenda") or herdada or (destaque or vez or caixa or import_) and not outro):
        return None
    if import_:
        return R("escolher", pergunta="O que eu destaco na legenda?", opcoes=[
            {"id": "o1", "rotulo": "Valores em dinheiro", "ops": [{"op": "regra.definir", "chave": "legenda.dinheiro",
                                                                    "valor": {"cor": p.cor() or VERDE,
                                                                      "prefixo": True}}]},
            {"id": "o2", "rotulo": "A palavra que está sendo falada",
             "ops": [{"op": "regra.definir", "chave": "legenda.cor_destaque", "valor": p.cor() or "#FFD400"}]}])
    if p.tem("legenda") and (p.re(r" (sumiu|cade|desapareceu|apagou|nao (\w+ )?aparece\w*) ") or p.re(
            r" some ") and p.re(r" (por ?que|porque|as vezes|sozinha|no meio) ")):
        if _regra_atual(ctx, "legenda.ligada", True) is False:
            return _definir(p, [("legenda.ligada", True)], "Legenda ligada no vídeo todo.")
        return R("info",
                 "A legenda está ligada no vídeo todo. Se sumiu num ponto, pare ali e diga \"mostra a legenda aqui\".")
    m = re.search(r" (?:tira|tirar|tire|remove|remover|apaga|apagar|corta|some com) "
                  r"(?:(?:o|a|os|as|esse|essa|aquele|aquela"
                  r"|palavra|frase|nome|um) )*(.+?) d[aeo] legendas? ", " " + " ".join(t.n for t in p.t if t.k in (
                      "pal", "num", "grana", "aspas")) + " ")
    if m and not re.search(r"caixinh?a|fundo|tarja|sombra|contorno|borda|destaque|\bcor\b", m.group(1)) and not all(
            w in V.OBJETO or w in V.CORES or w in _APARENCIA or w in ("a", "o", "as", "os", "essa", "de")
                     for w in m.group(1).split()):
        return _tirar_da_legenda(p, m.group(1))
    esconde = p.acao("tirar", "cortar", "borrar",
                     "mutar") or p.re(r" sem (a |as |essa |nenhuma "
                                      r")?(legenda|legendas|letra|letras) | desligad[ao] ") or herdada and p.tira
    pedaco = p.faixas or p.isso or p.ponto or p.video
    aparencia = p.cor() or p.tem("cor") or _tamanho(p) or caixa or vez or p.tem("fundo") or p.re(
        r" (sombra|contorno|tarja|borda|"
                                                                      r"caixa(?! alta| baixa)) ") or _vertical(p)
    if (esconde or p.acao("devolver", "por", "mostrar", "deixar")) and pedaco and not aparencia:
        return _esconder_legenda(p, esconde)
    if esconde and not aparencia and "daqui" in p.P:
        p.isso = {"tipo": "isso"}
        return _esconder_legenda(p, True)
    if esconde and not aparencia:
        sobra = p.resto("sem", "por", "favor", "quero", "queria", *_APARENCIA, "toda", "todas", "video", "atrapalha",
                "atrapalhando")
        if sobra and p.acao("tirar", "cortar", "borrar"):  # desligar tudo, só com "tira a legenda" e mais nada
            return _tirar_da_legenda(p, sobra) if A.ditas(ctx, sobra) else R(
                "confirmar", f"Tirar a legenda do vídeo todo? Não entendi {_q(sobra)}.",
                ops=[{"op": "regra.definir", "chave": "legenda.ligada", "valor": False, "frase": p.frase}])
        if _regra_atual(ctx, "legenda.ligada") is False:
            return R("info", "A legenda já está desligada.")
        return _definir(p, [("legenda.ligada", False)], "Tirei a legenda do vídeo todo.")
    estilo = next((x for x in N.ESTILOS_LEGENDA if f" {x.replace('_', ' ')} " in p.tudo and (
        x in _ESTILO_SO and not (p.cor() and x == "neon") or p.re(r" estilo "))), None)
    if estilo:
        cor = [("legenda.cor", p.cor())] if p.cor() else []
        return _definir(p, [("legenda.estilo", estilo), *cor], "Legenda no estilo "
                        f"{_q(estilo.replace('_', ' ').replace('oke', 'okê'))}"
                        f"{', ' + _cor_da(p.cor()) if cor else ''}.")
    r = _aparencia_legenda(p, destaque, vez, caixa)
    if r and r["ops"] and not p.sempre and (p.faixas or p.isso or p.ponto and p.em() != "agulha"):
        r["tipo"], r["resumo"] = "confirmar", ("Isso muda a legenda no vídeo todo, "
                                               "não só ali. ") + r["resumo"].rstrip(".") + "?"
    if r:
        return r
    if p.re(r" (estilo|igual|parecid[ao]|que nem) "):
        return R("completar", pergunta="Qual estilo de legenda? Por exemplo: karaokê, neon, minimalista, editorial ou "
                                       "branca.",
                 guardado="legenda estilo …")
    if p.tem("legenda") and (p.acao("por", "mostrar", "devolver")
                             or p.re(r" (ligad[ao]|liga|ligar|ligue) ")) and not p.resto("novo", "volta"):
        if _regra_atual(ctx, "legenda.ligada", True) is not False and not p.acao("devolver"):
            return R("info", "A legenda já está ligada no vídeo todo.")
        return _definir(p, [("legenda.ligada", True)], "Legenda ligada no vídeo todo.")
    if p.tem("legenda") and p.re(r" (errad[ao]s?|erro|erros) "):
        return R("completar", pergunta="Qual palavra está errada, e como é o certo?", guardado="troca …")
    if p.tem("legenda") and (p.acao("deixar", "por") or not p.acoes) and not p.resto() and not p.tem_quando:
        return R("completar", pergunta="Mudar o que na legenda? A cor, o tamanho ou o lugar?", guardado="legenda …")
    return None


def _aparencia_legenda(p: Pedido, destaque: bool, vez: bool, caixa: bool) -> dict | None:
    ctx, regras, dito, cor = p.ctx, [], [], p.cor()
    if p.tem("fundo") or p.re(r" (tarja|caixa(?! alta| baixa)|fundinho) "):
        regras.append(("legenda.fundo", not p.tira))
        dito.append("sem fundo" if p.tira else "com fundo")
        m = re.search(r" (?:fundo|tarja|caixa|fundinho) (?:\w+ )?(?:" + _COR + ") ", p.S)
        if m:                    # "amarela com fundo preto": preto é do fundo
            outras = [w for w in re.sub(re.escape(m.group(0)), " ", p.S).split() if w in V.CORES]
            cor = V.CORES[outras[0]] if outras else None
    ws = p.S.split()
    k = next((k for k, w in enumerate(ws) if w in ("palavra", "destaque")), 0) if destaque else 0
    antes, depois = [V.CORES[w] for w in ws[:k] if w in V.CORES], [V.CORES[w] for w in ws[k:] if w in V.CORES]
    if len(antes) == len(depois) == 1 and not p.tira and not regras:
        # "legenda branca com a palavra falada em amarelo": são duas cores, uma de cada
        regras += [("legenda.cor", antes[0]), ("legenda.cor_destaque", depois[0])]
        dito.append(f"{_cor_da(antes[0])}, com a palavra falada em {V.NOME_COR.get(depois[0], 'outra cor')}")
    elif cor or p.tira and p.tem("cor"):                   # "tira a cor": volta ao branco
        cor = "#FFFFFF" if p.tira else cor
        regras.append(("legenda.cor_destaque" if destaque else "legenda.cor", cor))
        dito.append("com destaque " + V.NOME_COR.get(cor, "de outra cor") if destaque else _cor_da(cor))
    elif p.re(_OUTRA_COR):
        ch = "legenda.cor_destaque" if destaque else "legenda.cor"
        return R("escolher", pergunta="Qual cor?", opcoes=_amostras(lambda c: [{"op": "regra.definir", "chave": ch,
                                                                      "valor": c}]))
    if caixa and not (_reclama(p) and p.re(r" (ta|ficou|esta|bem|muito) minuscul| minuscul\w+ demais ")):
        alta = p.re(r" (maiuscul\w+|caixa alta|letras? de forma|caps) ") and not p.tira
        regras.append(("legenda.caixa_alta", alta))
        dito.append("em maiúscula" if alta else "em minúscula")
    if vez:
        m = re.search(r" (\d|uma|duas|tres|quatro|cinco|seis) (?:palavras? |(?:\w+ )?(?:por|de cada) vez|em )", p.S)
        n = min(6, max(1, _N_PAL.get(m.group(1)) or int(m.group(1)) if m else 1))
        regras.append(("legenda.palavras_por_vez", n))
        dito.append(f"{n} palavra{'s' if n > 1 else ''} por vez")
    vert, tam = _vertical(p), None if vez and not p.P & (set(V.GRANDE) | V.MAIOR | V.MENOR) else _tamanho(p)
    if tam and tam[0] == "abs" and tam[1] == 100 and "normal" in p.P and regras:
        tam = None
    if tam:
        atual = float(_regra_atual(ctx, "legenda.tamanho", 100) or 100)
        v = int(min(200, max(40, tam[1] if tam[0] == "abs" else atual + tam[1] * _quanto(p, 10, 20, 40))))
        if v == atual and tam[0] == "rel" and not regras:
            return R("info", "A legenda já está no " + ("maior" if tam[1] > 0 else "menor") + " tamanho.")
        regras.append(("legenda.tamanho", v))
        dito.append("maior" if v > atual else "menor" if v < atual else "no tamanho normal")
    if vert:
        atual = float(_regra_atual(ctx, "legenda.altura", 68) or 68)
        v = {"alta": 25, "media": 50, "baixa": 75}[vert[1]] if vert[0] == "abs" else atual + vert[1] * _quanto(p, 5,
                                                                      10, 18)
        v = int(min(75, max(12, v)))
        regras.append(("legenda.altura", v))
        dito.append("mais para cima" if v < atual else "mais para baixo" if v > atual else "no mesmo lugar")
    return _definir(p, regras, "Legenda " + ", ".join(dito) + ".") if regras else None


def _esconder_legenda(p: Pedido, tira: bool) -> dict:
    ctx, onde = p.ctx, _onde(p) if p.faixas or not p.ponto else []
    oque = "Sem legenda" if tira else "Com legenda"

    def fazer(o):
        f = o if o["fim"] - o["inicio"] > 1.5 else A.frase_em(ctx, o["video"], o["inicio"]) or A.janela(ctx,
                                                                      o["video"], o["inicio"], p.dura or 3.0)
        return [{"op": "legenda.esconder", "video": f["video"], "inicio": f["inicio"], "fim": f["fim"], "ligado": tira}]
    if not onde and p.ponto:
        if p.em() in ("inicio", "fim"):
            r = _colocar(p, lambda o, _x: [{"op": "legenda.esconder", **o, "ligado": tira}], oque, 5.0)
            return {**r, "tipo": "confirmar", "resumo": r["resumo"].rstrip(".") + "?"} if r["ops"] else r
        est, occ = _momentos(p.ponto, ctx)
        if not occ:
            return _sem_momento(est, p)
        if est == "varias":
            return _escolha(p.ponto, occ, fazer)
        certo = est in ("ok", "todas") and p.em() != "agulha" and len(occ) <= MAX_TODAS
        lugar = f"na frase de {mmss(occ[0]['final'])}" if len(occ) == 1 else f"nas {len(occ)} frases"
        return R("aplicado" if certo else "confirmar", f"{oque} {lugar}" + ("." if certo
                                                                      else "?"),
                 ops=[x for o in occ for x in fazer(o)])
    if _ruim(onde) or not onde:
        return _sem_momento(_ruim(onde) or "fora", p)
    ops = [{"op": "legenda.esconder", "video": x["video"], "inicio": x["inicio"], "fim": x["fim"], "ligado": tira}
           for o in onde for x in o[3]]
    de_a = f"de {mmss(onde[0][1])} a {mmss(onde[0][2])}"
    if p.isso and not p.faixas:
        t = onde[0][3][0].get("texto")
        return R("confirmar", f"{oque} nesta parte: {_q(t) if t else de_a}?", ops=ops)
    return R("aplicado" if all(x[0] == "ok" for x in onde) else "confirmar", f"{oque} {de_a}.", ops=ops)


# ------------------------------------------------------------------ trocar palavra na legenda
_ENTRE = {"mas", "eh", "era", "certo", "correto", "verdade", "devia", "deveria", "ser", "na", "o", "e", "bota",
          "escreve", "coloca", "troca", "por",
          "pra", "que", "falei", "eu", "disse", "poe", "a", "pro", "ce", "para", "corrige", "muda", "arruma",
          "conserta"}


def _entre(p: Pedido, a: int, b: int) -> str:
    """Texto original entre dois pedaços, sem artigo de ligação nem pontuação nas pontas."""
    t, sai = p.t, {"palavra", "que", "legenda", "ali", "assim", "la", "escrito", "como", "ta", "escrita", "de"}
    while a < b and (t[a].k == "pont" or t[a].k == "pal" and t[a].c in sai):
        a += 1
    while a < b - 1 and t[a].k == "pal" and t[a].c in ("a", "o") and (t[a + 1].k == "aspas" or t[a + 1].c == "palavra"):
        a += 1
    while b > a and (t[b - 1].k == "pont" or t[b - 1].k == "pal" and t[b - 1].c in (
            "legenda", "errado", "na", "da", "ta", "porfavor", "ai", "que", "mano", "blz", "la", "e", "em")):
        b -= 1
    return "" if b <= a else t[a].orig.strip() if b - a == 1 else p.bruta[t[a].ini:t[b - 1].fim].strip()


_CAUDA = re.compile(r"(?i)[\s,.;]*\b(?:(?:(?:n[ao]|em|d[ao]|pel[ao])\s+)?(?:legendas?|tudo|todas?|todos|v[ií]deo|"
                    r"projeto)(?:\s+(?:tod[ao]|inteir[ao]|as vezes|os lugares|lugar))?|"
                    r"sempre|pfv|por favor|ai|aí|com\s+[a-zçA-Z])$")


def _sem_cauda(t: str) -> str:
    """"receita na legenda toda" -> "receita"; "Tuka com k" -> "Tuka"."""
    while True:
        m = _CAUDA.search(t)
        if not m or m.start() == 0:
            return t
        t = t[:m.start()].rstrip(" ,.;")


def _trocar(p: Pedido) -> dict | None:
    """"escreveu X mas é Y", "troca X por Y", "onde tá X escreve Y", "falei X bota Y", "não é X, é Y"."""
    t, n, c = p.t, len(p.t), [x.c if x.k == "pal" else "" for x in p.t]

    def acha(conj, de=0):
        return next((k for k in range(de, n) if c[k] in conj), None)
    if any(x in ("hora", "horas", "numeros", "valores", "dinheiro") for x in c) and any(
            x in ("numero", "numeros", "algarismo", "algarismos", "extenso") for x in c[2:]) and not p.citado:
        # "muda a hora pra número": é o jeito de escrever, não uma palavra
        return None
    if len(p.citado) == 1 and not p.tem_quando:            # "muda o texto CHEGAMOS pra CHEGUEI"
        x, pos = p.citado[0]
        k = max(pos) + 1
        novo = _sem_cauda(_entre(p, k + 1, n)) if k + 1 < n and c[k] in ("por", "pra", "para", "pro", "eh",
                                                                      "vira") else ""
        if novo and len(novo) <= 160 and not (_e_cor(novo)
                                              or c[k + 1] in V.LUGAR_TELA | {"mais", "menos", "frente", "tras",
                                                                      "durar", "ficar",
                                                                      "aparecer"}):
            novo, tinta = _gritado(p.bruta, novo, x.get("texto") or "")
            return R("aplicado", f"Texto trocado para {_q(novo)}.",
                     ops=[{"op": "texto.mudar", "id": x["id"], "texto": novo, **tinta}],
                     ir_para={"video": x["video"], "s": x["inicio"]})
    x = A.item(p.ctx, p.ctx.get("ultimo"))
    m = re.match(r"(?i)(?:troca|muda|troque|mude|corrige) (?:pra|para|por) (\d+) (\w+)$", p.frase.strip(" .!"))
    if m and x and x["tipo"] == "texto":                   # "troca pra 15 minutos" no texto "… 10 MINUTOS"
        novo = re.sub(rf"(?i)\b\d+(?= {re.escape(m.group(2))}\b)", m.group(1), str(x.get("texto") or ""))
        ok = novo != x.get("texto")
        novo = novo if ok else f"{m.group(1)} {m.group(2)}"
        return R("aplicado" if ok else "confirmar", f"Texto trocado para {_q(novo)}." if ok else
                 f"Trocar o texto {_q(x['texto'])} por {_q(novo)}?", ops=[{"op": "texto.mudar", "id": x["id"],
                             "texto": novo}])
    de = para = ""
    uma = False
    ta = next((k for k in range(1, n) if c[k] == "ta" and c[k - 1] in ("legenda", "escrito", "onde")
               or c[k] == "escrito" and c[k - 1] == "ta"), None)
    v = next((k for k in range(ta + 2, n) if c[k] in ("troca", "bota", "coloca", "escreve", "poe", "muda", "deixa",
                                                      "corrige")), None) if ta else None
    if v and not any(x in V.CORES or x in V.GRANDE or x in V.MUITO for x in c[ta + 1:v]):
        # "na legenda tá Bia, troca por Bya" (mas não "tá pequena e amarela, deixa branca")
        f = v + 1 + (c[v + 1:v + 2] in (["por"], ["pra"], ["para"]))
        de, para = _entre(p, ta + 1, v), _entre(p, f, n)
    nl = next((k for k in range(1, n - 3) if c[k] in ("na", "da") and c[k + 1] == "legenda"
               and V.ACAO.get(c[k + 2]) in ("deixar", "por", "escrever")), None)
    if not de and nl and not any(x in V.ACAO for x in c[:nl]):   # "loot na legenda deixa LUTE"
        de, para = _entre(p, 0, nl), _entre(p, nl + 3, n)
        if not A.ditas(p.ctx, de) or p.fortes() - {"legenda", "palavra"}:
            de = para = ""
    vez = next((k for k in range(1, n - 3) if c[k] in ("vez", "inves", "lugar") and c[k + 1] in ("de", "do", "da")),
               None)
    if not de and vez:                                     # "em vez de ubi coloca Uber"
        v = next((k for k in range(vez + 3, n) if V.ACAO.get(c[k]) in ("por", "escrever", "deixar")), None)
        if v:
            de, para = _entre(p, vez + 2, v), _entre(p, v + 1, n)
            if not A.ditas(p.ctx, de):
                de = para = ""
    troca = None if de else acha({"troca", "trocar", "troque", "substitui", "substituir", "substitua", "corrige",
                                  "corrigir", "corrija", "muda", "mudar", "mude",
                  "conserta", "arruma", "consertar"})
    por = acha({"por", "pra", "para", "pro"}, troca + 2) if troca is not None else None
    if por and por < n - 1:
        ini = troca + 1 + (c[troca + 1] in ("o", "a") and por - troca > 2)
        nomes = {V.OBJETO.get(c[k]) for k in range(ini, por)}
        if t[ini].k == "aspas" or not nomes & {"legenda", "musica", "cor", "formato", "texto", "titulo", "video",
                                               "velocidade", "projeto", "zoom",
                                               "volume", "voz", "fundo", "som", "meme", "emoji", "efeito", "imagem",
                                               "transicao"} and c[ini] not in V.REACAO or (
                por - ini > 1 and "palavra" in nomes):
            de, para = _entre(p, ini, por), _entre(p, por + 1, n)
            if t[ini].k != "aspas" and V.corrigir(V.norma(de)) in V.COMANDOS and not A.ditas(p.ctx,
                                                                      de) and not p.citado:
                de = ""
    if p.citado and _e_cor(para):
        return None                                        # "muda o COLEÇÃO VERÃO pra rosa": é a cor
    onde = acha({"onde"})
    if not de and onde is not None and not p.tem("legenda", "palavra") and not any(x in V.ACAO for x in c[onde + 3:]):
        onde = None
    if not de and onde is not None and c[onde + 1:onde + 2] and c[onde + 1] in ("ta", "tem", "esta", "aparece", "diz",
                                                                      "tava", "saiu", "ficou",
                                                                                "escreveu", "apareceu"):
        v = next((k for k in range(onde + 3, n) if c[k] in V.ACAO or c[k] in ("eh", "era")), None)
        if v:
            f = v + 1
            while f < n and c[f] in ("por", "pra", "para", "a", "palavra"):
                f += 1
            de, para = _entre(p, onde + 2, v), _entre(p, f, n)
        elif onde + 2 < n:
            return R("completar", pergunta=f"E como deve ficar {_q(_entre(p, onde + 2, n))}?", guardado=p.guarda +
                     " escreve …")
    esc = acha({"escreveu", "escrito", "escreveram", "transcreveu", "saiu", "apareceu", "botou", "colocou", "entendeu",
                "escrita"})
    if not de and esc is not None and esc + 2 < n + 1:
        m = next((k for k in range(esc + 2, n) if c[k] in ("mas", "eh", "era", "certo", "correto", "verdade", "devia",
                                                           "deveria") or
                  t[k].k == "pont" and k + 1 < n and (c[k + 1] in _ENTRE) or c[k] in ("e", "em") and c[k + 1:k + 2] and
                  c[k + 1] in ("eh", "era", "vez") or V.ACAO.get(c[k]) in ("escrever", "por", "corrigir")), None)
        if m:
            f = m
            while f < n and (t[f].k == "pont" or c[f] in _ENTRE | {"em", "vez", "de"}):
                f += 1
            de, para = _entre(p, esc + 1, m - (c[m] in ("certo", "correto") and c[m - 1] == "o")), _entre(p, f, n)
    nao = acha({"nao"})
    if not de and nao is not None and not any(V.ACAO.get(x, "corrigir") != "corrigir" for x in c):
        if nao + 3 < n and c[nao + 1] in ("eh", "e", "era"):
            m = next((k for k in range(nao + 3, n) if c[k] in ("eh", "era") or c[k] == "e" and t[k - 1].k == "pont"),
                     None)
            if m:
                de, para = _entre(p, nao + 2, m), _entre(p, m + 1, n)
        elif "eh" in c[:nao] and nao + 1 < n:
            de, para = _entre(p, nao + 1, n), _entre(p, c.index("eh") + 1, nao)
    falei = acha({"falei", "disse"})
    if not de and falei is not None and not p.ponto:
        v = next((k for k in range(falei + 2, n) if V.ACAO.get(c[k]) in ("por", "escrever", "deixar")), None)
        if v:
            de, para, uma = _entre(p, falei + 1, v), _entre(p, v + 1, n), True
    m = next((k for k in range(1, n - 1) if c[k] in ("eh", "certo") or c[k] == "vira" and p.tem("legenda", "palavra")),
             None)
    if not de and m and c[m] == "vira":                    # "conserta a legenda: ubi vira Uber"
        x = re.sub(r"(?i)^.*(legenda|palavra)\W+", "", _entre(p, 0, m))
        if x and A.ditas(p.ctx, x):
            de, para = x, _entre(p, m + 1, n)
    if not de and m and nao is None and (not p.ponto or " palavra " in p.tudo) and not any(V.ACAO.get(x,
                                                                      "corrigir") != "corrigir"
                                                                      for x in c):   # "a palavra ubi tá errada, é Uber"
        x, y = _entre(p, 0, m), _entre(p, m + 1, n)
        x = re.sub(r"(?i)^(na legenda |(est[aá]|t[aá]) |(a )?palavra |escrito )+|[\s,]+(que )?((est[aá]|t[aá]) "
                   r"errad[ao]|errad[ao]|o|e)$", "", re.sub(r"[\s,]+o$", "", x)).strip(" ,")
        if any(V.OBJETO.get(V.norma(w)) in ("placa", "bipe", "dado", "rosto") for w in x.split()):
            return None
        if x and y and len(x.split()) <= 4 and len(y.split()) <= 4 and A.ditas(p.ctx,
                                                                      x) and V.norma(x) not in V.ENCHE | set(V.OBJETO):
            certo = p.tem("legenda", "palavra") or p.re(r" errad[ao] ")
            r = _trocar_legenda(p, x, _sem_cauda(y), False)
            return r if certo or r["tipo"] != "aplicado" else {**r, "tipo": "confirmar",
                                                               "resumo":
                    f"Trocar {_q(x)} por {_q(_sem_cauda(y))} na legenda?"}
    errada = next((k for k in range(1, n - 1) if c[k - 1] == "palavra" and t[k].k == "aspas"), None)
    if not de and errada and not p.acoes and p.re(r" errad[ao] "):
        return R("completar", pergunta=f"E como deve ficar {_q(t[errada].orig)}?",
                 guardado=f"troca a palavra {t[errada].orig} por …")
    if not de and not para and p.tem("palavra") and (troca is not None
                                                     or p.acao("corrigir")) and not p.tem_quando and not p.resto():
        return R("completar", pergunta="Qual palavra, e como ela deve ficar?", guardado="troca …")
    para = re.sub(r"(?i)^(?:(?:é|era|eh) )?(?:pra |para )?(?:ser |escrever |ficar )", "",
                  _sem_cauda(para)).strip(" \"“”'")
    if not de or not para or len(para) > 60 or len(de) > 60:
        return None
    if any(V.OBJETO.get(V.norma(w)) in ("placa", "bipe", "dado", "rosto") for w in de.split()) and not p.tem(
            "legenda", "palavra"):
        return None
    if V.OBJETO.get(V.norma(de)) in ("placa", "bipe", "dado", "rosto") and not p.tem("legenda", "palavra"):
        return None
    if troca is not None and not A.ditas(p.ctx, de) and not (p.tem("legenda", "palavra")
                                                             or any(x.k == "aspas" for x in t)
                                                             or A.ouvindo(p.ctx)) and not any(
            V.norma(x.get("texto")) == V.norma(de) for x in p.ctx["projeto"].get("itens") or []):
        return None                                       # "troca o céu por um pôr do sol" não é da legenda
    return _trocar_legenda(p, de, para, uma)


def _gritado(bruta: str, novo: str, velho: str = "") -> tuple:
    """"por COMO ERA", "por CINCO ERROS em amarelo": (o texto em MAIÚSCULAS inteiro, a cor pedida)."""
    if re.fullmatch(r"\d+", novo) and len(re.findall(r"\d+", velho)) == 1 and not velho.strip().isdigit():
        return re.sub(r"\d+", novo, velho), {}             # "muda DIA 30 pra 31"
    m = re.search(r" (?:pra|para|por|pro) ([^a-zà-ü]*[A-ZÀ-Ü]{2}[^a-zà-ü]*?)(?: (?:em|de) (" + _COR + r"))?$", bruta)
    return (m.group(1).strip(), {"cor": V.CORES[V.norma(m.group(2))]} if m.group(2) else {}) if m else (novo, {})


def _trocar_legenda(p: Pedido, de: str, para: str, uma: bool) -> dict:
    ctx, occ = p.ctx, A.ditas(p.ctx, de)
    if len(de.split()) == 1 and de.isalpha():              # "tira" não é "Tirando"
        occ = [o for o in occ if V.norma(o["achado"]) == V.norma(de)]
    ti = next((x for x in ctx["projeto"].get("itens") or [] if x.get("tipo") == "texto"
               and V.norma(x.get("texto")) == V.norma(de)), None)
    if ti and (not occ or de == ti["texto"] or para.isupper() and ti["texto"].isupper()):
        para, tinta = _gritado(p.bruta, para, ti["texto"])
        return R("aplicado", f"Texto trocado para {_q(para)}.",
                 ops=[{"op": "texto.mudar", "id": ti["id"], "texto": para, **tinta}])
    if not occ:
        if A.ouvindo(ctx):
            return R("esperando", f"Ainda estou ouvindo. Quando aparecer {_q(de)}, eu troco por {_q(para)}.",
                     guardado=p.guarda)
        return R("nao_achei", f"Não achei {_q(de)} na legenda. Toque na palavra errada e escreva o certo.",
                 botoes=[_bt("palavra", "Tocar na palavra")])

    def fazer(o):
        return [{"op": "legenda.trocar", "video": o["video"], "inicio": o["inicio"], "fim": o["fim"],
                 "de": re.sub(r"[.,;:!?…]+$", "", o["achado"]),
                 "para": para}]
    if len(occ) == 1:
        return R("aplicado", f"Na legenda de {mmss(occ[0]['final'])}, {_q(de)} virou {_q(para)}.", ops=fazer(occ[0]))
    if uma:
        return _escolha({"ancora": {"em": "fala", "texto": de}}, occ, fazer)
    muitas = len(occ) > MAX_TODAS
    return R("confirmar" if muitas else "aplicado", f"{'Trocar' if muitas else 'Troquei'} {_q(de)} por {_q(para)} nas "
             f"{len(occ)} vezes da legenda{'?' if muitas else '.'}", ops=[
                 {"op": "legenda.trocar", "de": de, "para": para, "todas": True}])


# ------------------------------------------------------------------ texto na tela
_CORTESIA = set("ai porfavor blz beleza mano ta ok ne valeu la tambem vlw obrigado parca irmao so ali entao gentileza "
                "favor pow po".split())
_LUGAR = r"((la|bem|mais|ali) )?((no|em|na|pro|pra|ao|a|de|do) )*(cima|baixo|embaixo|topo|meio|centro|canto|cantinho|" \
    r"alto|rodape|esquerda|direita|" \
         r"esquerdo|direito|superior|inferior)( (da|do|de) (tela|video|cima|baixo))?"
_COR, _TAM = "|".join(sorted(V.CORES)), "|".join(sorted(set(V.GRANDE) | V.MAIOR | V.MENOR))
_FRENTE = [re.compile(r"^(?:" + x + r")(?= |$)") for x in (
    r"(ai|la|assim|entao|tambem|pra mim|aqui|so|de novo)",
                                                           r"((o|a|um|uma|esse|essa|outro|meu|minha|os) "
                                                           r")?(texto|textinho|titulo|frase|letreiro|escrito|"
    r"palavra|mensagem|dizeres)( (que diz|dizendo|escrito|falando|com|de|assim|que fala|na tela|do video|o seguinte))*",
    r"em (ingles|espanhol|portugues)", r"(na|em|no|pela|da) "
                                       r"(tela|video|cima|baixo)( toda)?", r"(piscando|pulando|tremendo|animado)",
                                                           r"na parte (de|da) (cima|baixo|tela)",
    r"(escrito|dizendo|falando|o seguinte|que diz|que fala|eh|vai ser|sera|valor)", r"(de|em|na cor) (" + _COR + ")",
                                                           "(bem )?(" + _TAM + ")",
    r"(no|num|la no) (canto|cantinho|topo|meio|centro|rodape)( (da tela|direito|esquerdo|de cima|de baixo))*")]
_ATRAS = [re.compile(r"(?:^| )(?:" + x + r")$") for x in (
    r"(e|,) (deixa|deixar|faz|fica|poe|bota) ((ele|ela|tudo|isso|em|de|na|no|a|o|cor|letra|letras|bem) )*("
    + _COR + "|" + _TAM + r"|maiuscul\w+|caixa alta|negrito)( (claro|escuro|forte))?",
    r"(na|em|pela|da|no) (tela|video|imagem)( toda)?", _LUGAR,
                                                          r"((com|em|de|na|bem|letras?|cor|a|todo|toda|"
                                                          r"escrito) )*(" + _COR + r")( (claro|escuro|forte))?",
    r"((com|em|de|bem|muito|letras?|fonte|na|a|texto) )*(" + _TAM + r"|maiusculas?|minusculas?|caixa alta|negrito)",
    r"((tudo|todo|toda|escrito|letras?|com|em|tudo em) )*(maiuscul\w+|caixa alta)",
    r"(com|sem|e|em) (\w+ )?(fundo|tarja|contorno|sombra|animacao|destaque)( (" + _COR + r"))?",
                                                          r"(piscando|pulando|tremendo|animado)",
                                                          r"(e|em|com|bem|de|na|que|pra)")]


def _descasca(cs: list, spans: list) -> tuple:
    """(a, b): tira das pontas do texto as palavras de comando, de lugar, de cor e o "quando"."""
    a, b, fim, ini = 0, len(cs), {j: i for i, j in spans}, dict(spans)
    while a < b:
        if fim.get(b, -1) >= a:
            b = fim[b]
        elif ini.get(a, b + 1) <= b:
            a = ini[a]
        elif cs[b - 1] in _CORTESIA and b - a > 1 and not (b == len(cs) - 1 and cs[b] == "aqui" and (
                cs[b - 1] in ("la", "ai", "ali"))) or cs[b - 1] in (",", ".", ":", ";", "\n", "-"):
            b -= 1
        elif cs[a] in (",", ".", ":", ";", "\n", "-"):
            a += 1
        else:
            s = " ".join(cs[a:b])
            m = next((m for m in (x.match(s) for x in _FRENTE) if m), None)
            if m:
                a += len(m.group(0).split())
                continue
            m = next((m for m in (x.search(s) for x in _ATRAS) if m), None)
            if not m:
                break
            b -= len(m.group(0).split())
    if b == a + 1 and cs[b:b + 2] in (["pra", "cima"], ["pra", "frente"]) and cs[a] in ("bora", "vamos", "simbora"):
        b += 2                                             # "bora pra cima" é o texto
    return a, max(a, b)


def _grita(t) -> bool:
    o = re.sub(r"[^\w]", "", t.orig)
    return bool(o) and (t.k in ("num", "grana", "aspas", "tempo", "arroba") or o.isupper()
                        and (len(o) > 1 or o in "AOEÉÀ"))


def _conteudo_texto(p: Pedido, de: int) -> tuple:
    """(texto como a pessoa escreveu, posições usadas) a partir do pedaço `de`."""
    t = p.t
    asp = next((k for k in p.ks if t[k].k == "aspas"), None)
    if asp is not None:
        return t[asp].orig, {asp}
    dois = next((k for k in range(de, len(t) - 1) if t[k].k == "pont" and ":" in t[k].orig), None)
    if dois is not None and not any(k in p.grito for k in range(de, dois)):      # "bem chamativo: DOMINGO DE CORRE"
        de = dois + 1
    diz = next((k for k in range(de, len(t) - 1) if t[k].c in ("escrito", "escrita", "dizendo") and k not in p.grito),
               de)
    if diz - de < 7 and all(t[k].c in V.ENCHE | set(V.CORES) | set(V.GRANDE) | set(V.OBJETO) | V.LUGAR_TELA
                            for k in range(de, diz)):      # "um letreiro amarelo dizendo X": o texto é só o X
        de = diz
    # o texto da pessoa não é corrigido: "Cida" não vira "cima"
    cs = [(x.c if x.c in ("eh", "dah", "nao") or x.n in V.ABREV else x.n or "«").replace(" ", "") for x in t[de:]]
    spans = [(s["i"] - de, s["j"] - de) for s in p.spans if s["i"] >= de
             and not (s["q"].get("fraca") and s["q"]["ancora"]["em"] == "cena")
             and not (s["q"].get("artigo") and s is not p.spans[-1])
             # "olha ISSO", "minha PRIMEIRA VEZ", "AGORA vai": é texto, não é o momento
             and not (s["q"]["tipo"] == "isso" and t[s["i"]].c in ("isso", "isto"))
             and not (s["q"]["tipo"] == "ocorrencia" and (s["j"] >= len(t) or t[s["j"]].c not in ("que", "em")))
             and not (t[s["i"]].c == "agora" and (s["i"] == de or any(x["i"] > s["i"] for x in p.spans)))]
    letras = [x for x in t if x.k == "pal" and len(x.orig) > 1]
    toda = all(x.orig.isupper() for x in letras)
    a, b = _descasca(cs, spans)
    if not toda:                                 # texto em MAIÚSCULA: vai até a última maiúscula seguida
        a2 = next((k for k in range(len(cs)) if t[de + k].k in ("pal", "grana") and _grita(t[de + k])
                   and len(t[de + k].orig) > 1), None)
        while a2 and _grita(t[de + a2 - 1]):
            a2 -= 1
        if a2 is not None and (p.verbo != "escrever" and de + a2 in p.grito or a2 <= a
                               or all(c in V.ARTIGO for c in cs[a:a2])
                               or _descasca(cs[:a2], [s for s in spans if s[1] <= a2])[1] <= _descasca(cs[:a2],
                                                                      [s for s in spans if s[1] <= a2])[0]):
            x = a2
            while x < len(cs) and (_grita(t[de + x]) or de + x in p.grito or t[de + x].k == "pont" and x + 1 < len(cs)
                                   and _grita(t[de + x + 1])):
                x += 1
            if any(len(y.orig) > 1 and y.orig.isupper() for y in t[de + a2:de + x] if y.k == "pal"):
                a, b = a2, x
    if b <= a and p.verbo == "escrever" and not p.grito and cs[:1] and cs[0] not in (
            "em", "de", "com", "na", "no", "bem", "letra", "maior", "menor", "grande"):
        fora = {k for i, j in spans for k in range(i, j)}  # "escreve verde e amarelo aqui": a cor é o texto
        ks = [k for k in range(len(cs)) if k not in fora and t[de + k].k != "pont"]
        while ks and cs[ks[0]] in ("ai", "aqui", "la", "assim", "isso", "um", "uma"):
            ks.pop(0)
        if ks and any(cs[k] not in V.ENCHE and V.OBJETO.get(cs[k]) not in _GRUPO_TEXTO for k in ks):
            a, b = ks[0], ks[-1] + 1
    if a < b < len(cs) and cs[b - 1] in ("do", "da", "dos", "das") and cs[b] in V.CORES:
        b += 1                                             # "o peso do dourado": aqui dourado não é a cor
    if b <= a:
        return "", set()
    m = re.match(r"\s?[!?…]+", p.bruta[t[de + b - 1].fim:])
    ini = t[de + a].ini
    if re.match(r"[+-]\d", p.bruta[ini - 1:ini + 1]) and p.bruta[ini - 2:ini - 1] in ("", " "):
        ini -= 1                                           # "+1"
    return p.bruta[ini:t[de + b - 1].fim + (m.end() if m else 0)].strip().strip(",;:"), set(range(de + a,
                                                                      de + b))


def _gatilho_texto(p: Pedido) -> int | None:
    """De onde começa o texto a escrever, ou None se o pedido não é de texto."""
    if p.citado or not p.acoes and _reclama(p):
        return None
    esc = next((k for k, a in p.acoes if a == "escrever"), None)
    if esc is not None:
        return esc + 1
    nome = next((k for k in p.ks if p.t[k].c and V.OBJETO.get(p.t[k].c) in _GRUPO_TEXTO or p.verbo == "por" and p.t[
        k].c == "nome" and k + 1 < len(p.t) and p.t[k + 1].orig[:1].isupper()), None)     # "bota o nome Caio embaixo"
    if nome is not None and p.verbo == "deixar" and not p.grito and not any(t.k == "aspas"
                                                                      for t in p.t) and not re.search(
            r" (muda|mude|mudar|troca|troque|trocar|altera) .*(pra|para|por|pro) ", p.tudo):
        return None                                        # "faz o texto durar mais" mexe no texto que já existe
    if nome is not None and p.t[nome - 1].c in ("o", "esse", "este", "do", "no", "nesse",
                "desse") and nome and not p.grito and (
            not any(t.k == "aspas" for t in p.t)) and any(x["tipo"] == "texto" for x in p.ctx["projeto"].get(
                        "itens") or []) and (
            p.verbo not in ("por", "escrever") or re.match(
                r"(mais|menos|bem|um pouco|em|no|na|pro|pra|para|la|embaixo|de|mei[oa]|maior|menor)\b",
                " ".join(t.c for t in p.t[nome + 1:]) or "mais")) and not re.search(
                    r" (dizendo|escrito|escreve) ", p.tudo):
        # "o texto tá feio", "coloca o texto mais pro lado": o que existe
        return None
    if nome is not None and not p.acoes and p.t[min(nome + 1, len(p.t) - 1)].c == "nao":
        return None                                        # "esse texto não, o outro"
    if nome is not None:
        return nome + 1 if p.verbo in ("por", "deixar", "", "escrever") else None
    if p.herdou and p.ks and (p.verbo == "escrever" or p.verbo == "por" and not p.bruta.isupper() and all(
            p.t[k].orig.isupper() or p.t[k].k != "pal" for k in p.ks) and any(p.t[k].k == "pal" for k in p.ks)):
        return 0                                           # "bota OI no começo e TCHAU no final"
    if p.verbo == "mostrar" and p.re(r" na tela ") and p.resto():
        return p.acoes[0][0] + 1
    if p.verbo in ("por", "deixar") and p.acoes and not p.fortes() - {"dinheiro", "numero", "hora", "palavra", "video"}:
        gritadas = [k for k in p.ks if p.t[k].k == "pal" and p.t[k].orig.isupper() and len(p.t[k].orig) > 1]
        toda = all(x.orig.isupper() for x in p.t if x.k == "pal" and len(x.orig) > 1)
        if any(p.t[k].k == "aspas" or p.t[k].k == "grana" and p.t[k].c != "r$"
               for k in p.ks) or gritadas and not toda or p.re(
                r" (na|pela) tela ") and not p.re(r" (bota|coloca|poe|quero) (um|uma|aquel[ea]) "):
            return p.acoes[0][0] + 1
    if not p.acoes and not p.verbo and not p.fortes() - {"dinheiro", "numero"} and p.ks and not (
            p.re(r" (quer\w+|gostaria|podia|poderia) ") and not p.grito) and (
            p.grito & set(p.ks) or p.re(r" na tela ") or p.tem_quando and p.t[p.ks[0]].k in ("num", "grana", "aspas")
                                                                      and not p.t[p.ks[0]].c.endswith("x")):
        return 0                                           # "180 graus aqui na tela"
    return None


_VAGO = re.compile(r"((um|uma|algum|alguma|qualquer|outr[oa]|aquel[ea]) "
                   r")?(texto|frase|titulo|negocio|coisa|parada|bagulho|"
                   r"treco|trem|algo)( (bem|bonit[ao]|legal|engracad[ao]|criativ[ao]|chamativ[ao]|bo[am]|bom|top|ai|"
                   r"aqui|la|qualquer))*|(bem "
                   r")?(bonito|legal|engracado|criativo|chamativo|bom|top|qualquer)|(isso|isto|aquilo)( "
                           "ai)?|(pra|para|em|de) cada .*|em tudo( .*)?|em todo .*|por tudo|na tela|cada "
                                   "" r"\w+|(inteir|tod|complet)[oa]")


_COM_ACENTO = {"horario": "horário", "preco": "preço", "titulo": "título", "receita": "receita", "numero": "número",
              "endereco": "endereço"}


def _falta_dizer(txt: str) -> str:
    """"nome do convidado" não é o texto: é o que falta a pessoa dizer."""
    m = re.fullmatch(r"(?:o |a |um |uma |os |as "
                     r")?(nome|nomes|passos|dicas|lista|modo de "
                     r"preparo|regras|horario|preco|data|lugar|local|cidade|idade|arroba|resultado|receita|"
                     r"ingredientes?)(?: "
                     r"(?:do|da|de|dos|das|na|no) .+| del[ea]s?)?",
                     " ".join(V.norma(w) for w in txt.split())) or re.fullmatch(
        r"(?:o |a |os |as "
                ")?(quantidade|peso|valor|total|placar|numero|endereco|telefone|modelo|medida|ganho|faturamento|km)s?"
        r"(?: (?:do|da|dos|das|de) [^\d]+| del[ea]s?)?", " ".join(V.norma(w) for w in txt.split()))
    if re.match(r"(?i)(o )?quant[oa]s? (eu|a gente|ele|ela|que|foi|deu) ", txt) and not txt.isupper():
        return "valor"                                     # "escreve quanto eu ganhei"
    return m.group(1) if m and not txt.isupper() else ""


def _texto_claro(p: Pedido) -> dict | None:
    """Texto dito com todas as letras (aspas, MAIÚSCULA, "escreve X"): vem antes, para ele não virar comando."""
    de = _gatilho_texto(p)
    escreve = bool(p.acoes) and p.acoes[0][1] == "escrever"
    if de is None or p.tira and not escreve or p.tem("legenda") and not p.grito or p.tem("musica") and not (p.grito
                                                                      or escreve):
        return None
    if "nao" in p.P and escreve and any(p.t[k].c == "nao"
                                        for k in range(p.acoes[0][0])) or (
            p.tem("dinheiro") and p.re(r" (como|igual|assim) ")):
        return None
    if not (p.grito & set(p.ks) or any(p.t[k].k in ("aspas", "grana") and p.t[k].c != "r$" for k in p.ks) or
            p.acoes and p.acoes[0][1] == "escrever"):
        return None
    _txt, usados = _conteudo_texto(p, de)
    if not usados or _numeros(p) or p.re(r" nome (do|da) (projeto|video) "):
        return None
    fora = _sem_usados(p, usados)
    solto = not (usados & p.grito or any(p.t[k].k == "aspas" for k in usados))
    alheio = solto and re.search(r"^ ((o|a|os) )?(telefone|numero|contato|endereco|cpf|placa|documento) "
                                 r"(d[aeo]s?|del[ae]s?|que) ",
                                 " " + " ".join(p.t[k].c for k in sorted(usados)) + " ")
    r = _protegido(p if alheio else fora) if fora.objs or alheio else None
    return r if r and r["tipo"] == "protegido" else _texto(p)


def _texto(p: Pedido) -> dict | None:
    if p.tem("arroba") or any(p.t[k].k == "arroba" for k in p.ks) or p.re(r" meu insta(gram)? "):
        r = _arroba(p)
        if r:
            return r
    if p.verbo == "deixar" and p.grito and not p.citado and not p.fortes() - {"texto", "titulo"} and (
            p.cor() or _tamanho(p) or _vertical(p)) and not p.re(r" (escrito|escrita|dizendo) "):
        dele = " ".join(p.t[k].orig for k in sorted(p.grito))
        return R("nao_achei", f"Não tem um texto {_q(dele)} neste vídeo.")     # "muda o TRANSFORMAÇÃO pra azul"
    de, titulo = _gatilho_texto(p), p.tem("titulo")
    if de is None or p.tira and not (p.acoes
                                     and p.acoes[0][1] == "escrever") or (
            p.re(r" (ele|ela|eles|elas) ") and not p.grito and not (p.acoes and p.acoes[0][1] == "escrever")):
        return None
    if re.fullmatch(r" escrev\w+ (isso |ele )?(de novo|novamente|outra vez) ", p.tudo):
        x = next((o for q in reversed(K.valendo(p.ctx["projeto"])) for o in q.get("ops") or [] if o.get("op") ==
                "texto.inserir"),
                 None)
        return R("completar", pergunta="O que eu escrevo?" + (f" O último foi {_q(x['texto'])}." if x and x.get(
                "texto") else ""),
                 guardado="escreve … " + p.so_quando())
    if p.re(r" (inventa|inventar|cria|pensa|bola) (\w+ ){0,3}(titulo|frase|texto) "):
        return R("nao_da", "Inventar texto eu não consigo sozinho. Me diga o que escrever.", botoes=_pode_ia(p.ctx))
    txt, usados = _conteudo_texto(p, de)
    if not txt:
        antes = [k for k in p.ks if k < de and (p.t[k].k in ("aspas", "grana") or p.t[k].orig.isupper()
                                                and len(p.t[k].orig) > 2)]
        if antes and not all(x.orig.isupper() for x in p.t if x.k == "pal"):
            txt, usados = p.bruta[p.t[antes[0]].ini:p.t[antes[-1]].fim].strip("\"“”' "), set(antes)
    comeca = "titulo … " if titulo else "escreve … "
    lado = re.match(r"(d[aeo]|n[ao]|ao|em|pra|perto|em cima|embaixo) "
                    r"(lado|frente|cima|baixo|perto|direita|esquerda)\b", V.norma_sp(
        txt))
    if lado and not titulo and p.verbo == "por" and not usados & p.grito:
        return R("completar", pergunta="Onde fica o texto: em cima, no meio, embaixo, num canto? Se quiser, arraste "
                                       "ele no "
                                       "vídeo.", guardado="deixa o texto …")
    if not V.norma(txt):
        if _mudanca(p) or p.acao("mover",
                                 "copiar") or p.re(_OUTRA_COR) or p.acoes and p.acoes[0][1] == "deixar" and not titulo:
            return None
        return R("completar", pergunta="Qual é o título?" if titulo else "O que eu escrevo?",
                 guardado=comeca + p.so_quando())
    dita = any(p.t[k].k == "aspas" for k in usados) or usados & p.grito
    claro = dita or any(
        p.t[k].k in ("grana", "num", "arroba") or p.t[k].orig.isupper() and len(p.t[
                k].orig) > 1 for k in usados) or p.herdou or p.bruta[:1] == '"' or re.search(
        r" (escrev\w+|escrit[ao]|dizendo|diz|texto|textinho|titulo|letreiro|frase|palavra|nome|fala|dizeres|mensagem) ",
        " " + " ".join(p.t[k].c for k in range(min(usados))) + " ")
    if not claro and re.fullmatch(
                r"(alguma coisa|algo|uma coisa|um negocio|((o|a) )?(meu|minha|seu|sua|nosso|nossa) \w+)", V.norma_sp(
                        txt)):
        dele = "o texto" if V.norma(txt.split()[0]) in ("alguma", "algo", "uma", "um") else _q(txt)
        return R("completar", pergunta=f"Qual é {dele}? Escreva do jeito que é para aparecer.",
                 guardado=comeca + p.so_quando())
    if not claro and re.search(r" (cada|todo|toda|todos|todas) ", p.tudo):
        return R("completar", pergunta="O que eu escrevo, e em que momento? Diga um de cada vez.", guardado="escreve …")
    if not dita and not re.search(r":(?!\d)", p.bruta) and not (usados & p.grito) and (not (re.match(
            r"(?i)(meu|minha|noss[oa]|sua?|seu) ", txt) and p.re(r" (frase|texto|palavra) ")) and _refere(txt)
                and not _falta_dizer(txt) or p.re(
            r" (uma|um|a|aquela) (frase|texto|coisa|mensagem) "
                    r"(bonit|legal|engracad|motivac|del[ea]|boa?|curt|diferente)\w* ")):
        return R("completar", pergunta="O que eu escrevo? Diga com as palavras certas.",
                guardado=comeca + p.so_quando(),
                 botoes=_pode_ia(p.ctx))
    if not dita and _VAGO.fullmatch(" ".join(V.norma(w) for w in txt.split())):
        return R("completar", pergunta="Pode ser qualquer texto, mas quem escolhe é você. O que eu escrevo?",
                 guardado=comeca + p.so_quando(), botoes=_pode_ia(p.ctx))
    falta = _falta_dizer(txt)
    if falta == "nome" and usados and max(usados) + 2 < len(p.t) and p.t[max(usados) + 1].c == ",":
        k = max(usados) + 2                                # "o nome da convidada, Marina Lopes, quando…"
        j = k
        while j < len(p.t) and p.t[j].k == "pal" and p.t[j].orig[:1].isupper():
            j += 1
        if j > k:
            txt, usados, falta = p.bruta[p.t[k].ini:p.t[j - 1].fim], set(range(k, j)), ""
    if falta and not dita:
        return R("completar", pergunta="Quais ingredientes? Me diga um por vez." if falta.startswith("ingr")
                 else f"Qual {_COM_ACENTO.get(falta, falta)}?", guardado=comeca + p.so_quando())
    if p.acoes and p.acoes[0][1] == "deixar" and p.t[p.acoes[0][0]].c[:3] in ("tro", "mud", "alt") and any(
            x.c in ("pra", "para", "por", "pro") for x in p.t[de:min(usados) + 1]):
        novo = re.sub(r"(?i)^(pra|para|por|pro)\s+", "", txt)
        novo, tinta = _gritado(p.bruta, novo)
        if _e_cor(novo):
            return None                                    # "muda o COLEÇÃO VERÃO pra rosa": é a cor
        dele = " ".join(p.t[k].orig for k in sorted(p.grito) if k < min(usados))
        if dele and not p.citado:
            return R("nao_achei", f"Não tem um texto {_q(dele)} neste vídeo.")
        alvo = _escolher_item(p, [x for x in p.ctx["projeto"].get("itens") or [] if x["tipo"] == "texto"])
        if len(alvo) > 1:
            return _qual(p, alvo, lambda x: [{"op": "texto.mudar", "id": x["id"], "texto": novo, **tinta}],
                         "Qual texto eu troco?")
        if alvo:
            return R("aplicado", f"Texto trocado para {_q(novo)}.",
                     ops=[{"op": "texto.mudar", "id": alvo[0]["id"], "texto": novo, **tinta}],
                     ir_para={"video": alvo[0]["video"], "s": alvo[0]["inicio"]})
        txt = novo
    if len(txt) > 160:
        return R("completar", pergunta="Esse texto passou de 160 letras e não cabe na tela. Como fica mais curto?",
                 guardado=comeca + p.so_quando())
    fora = _sem_usados(p, usados)
    if fora.re(r" (algum|qualquer) (lugar|momento|canto|parte|ponto) ") and not p.tem_quando:
        return R("completar", pergunta=f"Em que momento eu ponho {_q(
                txt)}? Pare ali e diga \"aqui\", ou me diga o tempo.",
                 guardado=f'{comeca.replace("…", chr(34) + txt + chr(34))}', botoes=[_bt("aqui",
                             "Usar onde o vídeo está parado")])
    if fora.re(r" (maiuscul\w+|caixa alta) "):
        txt = txt.upper()
    cor, pos, tam, tarja = fora.cor(), _pos(fora), _tamanho(fora), fora.re(r" (tarja|fundo) ")
    campos = {"texto": txt, "estilo": "tarja" if tarja else "dinheiro" if re.match(r"\s*R\$", txt, re.I)
              and cor in (None, VERDE) else "contorno"}
    if cor and not (tarja and fora.re(r" (tarja|fundo) (\w+ )?(pret|branc)")):
        campos["cor"] = cor
    if pos:
        campos["pos"] = pos
    if tam:
        campos["tamanho"] = int(max(40, min(250, tam[1] if tam[0] == "abs" else 100 + 30 * tam[1])))
    r = _colocar(p, lambda o, x: [{"op": "texto.inserir", **o, **campos, **x}], f"Texto {_q(txt)}", DUR["texto"],
                 "inicio" if titulo else "agulha",
                 inteiro=True)
    if not claro and r["tipo"] == "aplicado":              # "coloca X na tela": X pode ser uma coisa, e não o texto
        r["tipo"], r["resumo"] = "confirmar", f"Escrever o t{r['resumo'][1:].rstrip('.')}?"
    return r


def _sem_usados(p: Pedido, usados: set) -> Pedido:
    """O mesmo pedido sem o texto a escrever: cor, lugar e tamanho saem só do que sobrou."""
    q = Pedido(p.t, p.spans, p.ctx, p.frase, p.bruta)
    q._palavras([k for k in q.ks if k not in usados])
    return q


def _arroba(p: Pedido) -> dict | None:
    k = next((k for k in p.ks if p.t[k].k == "arroba" and len(p.t[k].orig) > 1), None)
    txt = p.t[k].orig if k is not None and len(p.t[k].orig) > 1 else ""
    if p.tira or p.acao("publicar"):
        return None
    txt = txt or str((p.ctx.get("opcoes_canal") or {}).get("arroba") or "")
    from ..config import arroba_provisoria                 # quem já usava o app pode ter o provisório gravado
    if len(V.norma(txt)) < 2 or arroba_provisoria(txt):
        return R("completar", pergunta="Este canal ainda não tem @. Preencha nas Configurações do canal, ou me diga "
                                       "agora: qual é o seu @?", guardado="escreve meu @ … " + ("no canto " if p.re(
                                                   r" cant")
                                                                      else "") + p.so_quando())
    campos = {"texto": "@" + txt.lstrip("@"), "estilo": "contorno", **({"pos": _pos(p)} if _pos(p) else {}),
              **({"cor": p.cor()} if p.cor() else {})}
    return _colocar(p, lambda o, x: [{"op": "texto.inserir", **o, **campos, **x}], f"Texto {_q(campos['texto'])}",
                    DUR["texto"], inteiro=True)


# ------------------------------------------------------------------ itens que já existem
_TIPO_OBJ = {"texto": "texto", "titulo": "texto", "zoom": "zoom", "tremor": "tremor", "congelar": "congelar",
             "replay": "replay", "arroba": "texto",
             "transicao": "transicao", "raiva": "raiva", "velocidade": "velocidade", "lento": "velocidade",
             "meme": "midia", "emoji": "midia",
             "imagem": "midia"}
_NOME_TIPO = {"texto": "texto na tela", "zoom": "zoom", "tremor": "tremida", "midia": "meme ou som",
              "velocidade": "mudança de velocidade",
              "transicao": "transição", "replay": "replay", "congelar": "imagem congelada", "raiva": "efeito de raiva"}


def _nome_item(x: dict) -> str:
    if x["tipo"] == "texto":
        return f"texto {_q(x.get('texto') or '', 30)}"
    return _q(x.get("nome") or "meme", 30) if x["tipo"] == "midia" else NOME.get(x["tipo"], "item").lower()


def _final_item(ctx: dict, x: dict) -> str:
    return mmss(A.para_final(ctx, x["video"], float(x["inicio"])) or 0)


def _candidatos(p: Pedido) -> tuple:
    """(itens que combinam com o pedido, a frase dá nome a um tipo?)."""
    if p.citado:
        return [x for x, _pos in p.citado], True
    itens = list(p.ctx["projeto"].get("itens") or [])
    tipos = {_TIPO_OBJ[o] for o in p.objs if o in _TIPO_OBJ}
    if p.acao("aproximar"):
        tipos.add("zoom")
    if p.re(r" efeitos? (sonoro|de som) "):
        return [x for x in itens if x["tipo"] == "midia" and x.get("midia") == "som"], True
    if p.re(r" (acelerad|aceleracao|velocidade)"):
        tipos.add("velocidade")
    if "efeito" in p.objs and not p.reacao and (not tipos or " efeitos " in p.tudo and not p.re(r" efeitos? de ")):
        tipos |= {"zoom", "tremor", "congelar", "replay", "transicao", "raiva", "velocidade", "continua"}
    pal = {V.norma(w) for k in p.ks for w in p.t[k].orig.split()}
    etiqs = {V.REACAO[w] for w in p.reacao}
    por_nome = []
    for x in itens:
        nome = [V.norma(w) for w in str((x.get("texto") if x["tipo"] == "texto" else x.get("nome")) or "").split()]
        fortes = {w for w in nome if len(w) > 2 and w not in V.ENCHE}
        if x["tipo"] == "midia" and (etiqs & {V.REACAO.get(w) for w in nome} or fortes & pal - V.COMANDOS) or \
                x["tipo"] == "texto" and fortes and fortes <= pal:
            por_nome.append(x)
    if not por_nome and p.tem("texto", "titulo") and not p.acao("escrever"):       # "o texto da meta": parte do nome
        por_nome = [x for x in itens if x["tipo"] == "texto" and any(
            len(w) > 2 and w not in V.ENCHE and w in pal for w in V.norma_frase(x.get("texto")))]
    if por_nome:
        return por_nome, True
    if etiqs:
        return [], True
    if p.tem("som") and not tipos and p.P & {"som", "sons", "sonoro", "sonzinho"}:
        return [x for x in itens if x["tipo"] == "midia" and x.get("midia") == "som"], True
    sons = p.P & {"sons", "memes"}                         # "todos os textos e sons": cada família citada entra
    return [x for x in itens if x["tipo"] in tipos or sons and x["tipo"] == "midia" and (
        "memes" in sons or x.get("midia") == "som")], bool(tipos)


PERTO_DA_PONTA = 30.0      # "o zoom do começo" está nos primeiros 30 segundos


def _ordinal(p: Pedido) -> int:
    """1 para "o primeiro texto", -1 para "o último zoom" (e não "o último que você botou"); 0 = não disse."""
    for k, t in enumerate(p.t[:-1]):
        a = next((x for x in p.t[k + 1:k + 3] if x.c not in ("de",)), None)
        if t.k == "pal" and t.c in V.ORDINAIS and a and (a.c in V.OBJETO or a.c in V.REACAO) and k and p.t[
                k - 1].c not in ("em",):
            return V.ORDINAIS[t.c]
    return 0


def _escolher_item(p: Pedido, cand: list) -> list:
    """Dos candidatos, qual é: pelo momento dito, pelo último mexido ou o escolhido ("isso"); senão, todos."""
    ctx = p.ctx
    if not cand:
        return cand
    varios = p.todo or p.re(r" (todos|todas) ") or not _ordinal(p) and any(
        t.k == "pal" and t.n[-1:] == "s" and t.c in V.OBJETO and V.OBJETO[t.c] in _TIPO_OBJ
        and (p.t[k - 1].c in ("os", "as", "esses", "essas") or K.NUMEROS.get(p.t[k - 1].c, 1) == len(cand) and k > 1
             # "apaga os textos"
             and p.t[k - 2].c in ("os", "as", "esses", "essas")) for k, t in enumerate(p.t) if k)
    if varios:
        p.varios = p.todo or not (p.video or p.faixas or p.ponto)
        if p.varios:
            return cand
    n = _ordinal(p)
    if n and p.video:                                      # "o primeiro texto do segundo vídeo"
        cand = [x for x in cand if x["video"] == p.video]
    if n:                                                  # "o primeiro texto", "o último zoom": na ordem do vídeo
        ordem = sorted(cand, key=lambda x: A.para_final(ctx, x["video"], float(x["inicio"])) or 0.0)
        return [ordem[n - 1 if n > 0 else n]] if abs(n) <= len(ordem) else []
    if p.tem("titulo") and not p.ponto and not p.isso and len(cand) > 1:
        ult = next((x for x in cand if x["id"] == ctx.get("ultimo") and _ultimo_alvo(ctx) == ("item", x["id"])), None)
        cedo = [ult] if ult else [x for x in sorted(cand, key=lambda y: A.para_final(
            ctx, y["video"], float(y["inicio"])) or 0.0) if (A.para_final(ctx, x["video"], float(x["inicio"]))
                        or 0.0) <= PERTO_DA_PONTA]
        if cedo:                                           # o título é o texto que está no começo
            return cedo[:1]
    if p.ponto and p.em() in ("inicio", "fim") and not p.ponto.get("destino") and p.tira:
        a, b = (0.0, PERTO_DA_PONTA) if p.em() == "inicio" else (A.total(ctx) - PERTO_DA_PONTA, A.total(ctx))
        return [x for x in cand if a <= (A.para_final(ctx, x["video"], float(x["inicio"])) or 0.0) <= b]
    if len(cand) == 1 and not (p.tira and (p.video or p.faixas or p.ponto)):
        return cand
    onde = _onde(p) if p.faixas or p.video or p.isso and not ctx.get("selecionado") else []
    if not onde and p.ponto and not p.ponto.get("destino"):
        _e, occ = _momentos(p.ponto, ctx)
        onde = [("ok", o["final"] - 1.5, o["final"] + 1.5, []) for o in occ if o.get("final") is not None]
    if onde:
        perto = []
        for x in cand:
            f = A.para_final(ctx, x["video"], float(x["inicio"]))
            if f is not None and any(a is not None and f < b and f + float(x["fim"]) - float(x["inicio"]) > a for _e,
                                     a, b, _p in onde):
                perto.append(x)
        if len(perto) > 1 and varios:                      # "todos os textos do vídeo 1"
            p.varios = True
        if perto or p.tira and not p.isso:                 # disse onde e não tem ali: quem chama pergunta
            return perto
    x = next((x for q in (("selecionado", "ultimo") if p.isso else ("ultimo", "selecionado")) for x in cand
              if x["id"] == ctx.get(q)), None)
    return [x] if x else cand


def _tirar_item(p: Pedido) -> dict | None:
    """"tira o zoom", "apaga esse texto", "tira a risada"."""
    if p.P & {"frase", "frases"} and not p.citado and not p.isso:         # "tira a primeira frase" é da fala
        return None
    if not p.tira or not p.citado and p.tem("legenda", "pausa", "placa", "palavrao", "musica", "voz",
                                            "palavra") or any(p.t[k].k == "aspas" for k in p.ks) and p.re(r" frase "):
        return None
    ctx = p.ctx
    if p.tem("som") and not p.reacao and (p.isso or p.faixas or p.todo or p.em() in (
            "fala", "tempo", "cena", "origem") or p.video
                                          or p.re(r" (som|audio) (do|de|desse|da|original|ambiente)")):
        return None
    if p.tem("som") and not p.reacao and " sem " in p.S and not p.acao("tirar"):
        return None                                        # "deixa sem som" é calar o vídeo
    cand, tem = _candidatos(p)
    if p.tem("som") and not p.reacao and p.em() == "agulha":    # "sem som aqui": só é o som posto se houver um ali
        a = A.agulha(ctx)
        cand = [x for x in cand if x["video"] == a["video"]
                and float(x["inicio"]) - 0.5 <= a["s"] <= float(x["fim"]) + 0.5]
        if not cand:
            return None
    if not tem and p.re(r" (ultimo|ultima) | (que )?(voce )?(botou|colocou|pos|botei|coloquei) "):
        cand, tem = [x for x in [A.item(ctx, ctx.get("ultimo"))] if x], True
    if not tem:
        ele = p.re(r" (ele|ela) ") and not p.tem_quando
        x = A.item(ctx, ctx.get("selecionado")) or (A.item(ctx, ctx.get("ultimo")) if ele else None)
        if ele and x and not p.resto():
            return _apagar(p, [x])
        return _apagar(p,
                       [x]) if x and p.isso and not (
            p.isso.get("palavra") or p.verbo != "tirar" or p.resto()) else None
    if not cand:
        n = next((_NOME_TIPO[_TIPO_OBJ[o]] for o in p.objs if o in _TIPO_OBJ), "isso")
        return R("nao_achei", f"Não tem {n} para tirar neste vídeo.")
    if p.dura and not p.tem_quando and len(cand) and p.verbo in ("tirar", "cortar"):       # "tira 1 segundo do texto"
        x = _escolher_item(p, cand)[0]
        d = max(0.3, float(x["fim"]) - float(x["inicio"]) - p.dura)
        return R("aplicado", f"{_nome_item(x)[:1].upper()}{_nome_item(x)[1:]}: agora dura {_seg(d)}.", ops=[
            {"op": "item.mover", "id": x["id"], **A.janela(ctx, x["video"], float(x["inicio"]), d)}])
    sel = _escolher_item(p, cand)
    if not sel:                                            # disse qual e não tem: nunca apaga outro no lugar
        if len(cand) == 1 or not _ordinal(p):
            x = (min if p.em() == "inicio" else max)(cand, key=lambda x: A.para_final(ctx, x["video"], float(
                x["inicio"])) or 0.0)
            return R("confirmar", f"{'Só achei' if len(cand) == 1 else 'O mais perto é'} {_nome_item(x)} em "
                     f"{_final_item(ctx, x)}. Tirar esse?",
                     ops=[{"op": "item.apagar", "id": x["id"]}], ir_para={"video": x["video"], "s": x["inicio"]})
        return _qual(p, cand, lambda y: [{"op": "item.apagar", "id": y["id"]}], "Não achei esse. Qual eu tiro?")
    if len(sel) > 1 and not (p.todo or p.varios or p.re(r" (todos|todas|tudo) ")):
        return _qual(p, sel, lambda x: [{"op": "item.apagar", "id": x["id"]}], "Qual eu tiro?")
    return _apagar(p, sel)


_MENOS = re.compile(r" (menos|exceto|fora|tirando|salvo|(e )?(deixa|deixar|deixando|fica|ficar) (so|somente|apenas)|"
                    r"(e )?so (deixa|deixar|fica)) ")


def _tirar_menos(frase: str, toks: list, ctx: dict) -> dict | None:
    """"apaga tudo menos o meta batida", "tira os textos e deixa só o zoom": o que fica nunca entra na lista."""
    cs = [(t.c or ".").replace(" ", "") for t in toks]
    m = _MENOS.search(" " + " ".join(cs) + " ")
    if not m or m.end() > len(" ".join(cs)):
        return None
    k = len((" " + " ".join(cs))[:m.start()].split())
    j = k + len(m.group(0).split())
    if not 0 < k < j < len(toks) or any(t.k in ("num", "tempo") for t in toks[j:j + 1]):
        return None                                        # "menos 2 segundos"
    esq = Pedido(*_ler(frase[:toks[k].ini].strip(" ,"), ctx), ctx, frase[:toks[k].ini].strip(" ,"))
    dire = frase[toks[j].ini:]
    muitos = {"tudo", "todos", "todas", "todo", "toda", "resto", "os", "as"} & set(cs[:k])
    tudo = bool({"tudo", "todo", "toda", "resto"} & set(cs[:k])) and not esq.fortes() - {"video", "corte"}
    marcado = bool(esq.faixas or esq.ponto or esq.isso)
    if not esq.tira or not (muitos or marcado and "fora" not in m.group(0)):       # "joga fora o zoom" é só tirar
        return None
    if marcado:
        return R("completar", pergunta="O que eu tiro? Diga de que tempo até que tempo, ou o nome do que sai.",
                 guardado="tira …")
    if (Pedido(*_ler(dire, ctx), ctx, dire).tem_quando) and (tudo or not esq.fortes() - {"video", "corte"}):
        # "corta tudo menos de 1:00 a 1:10": fica só esse pedaço. Nunca corta o que era para ficar
        r = _so_o_pedaco(_montar("deixa só " + dire, ctx)[0])
        return r or R("completar", pergunta="O que fica no vídeo? Diga de que tempo até que tempo.",
                      guardado="deixa só …")
    cand = list(ctx["projeto"].get("itens") or []) if tudo else _candidatos(esq)[0]
    if not cand:
        return None
    fica, resto_fica = set(), set()
    for pedaco in re.split(r",| e ", dire):
        q = Pedido(*_ler(pedaco.strip(), ctx), ctx, pedaco.strip())
        achou = set() if q.tem_quando else {x["id"] for x in _candidatos(q)[0]}
        fica |= achou
        resto_fica |= set(q.objs) & {"musica", "legenda", "voz", "video"}
        if not achou and not set(q.objs) & {"musica", "legenda", "voz", "video"} and (
                tudo or q.tem_quando or not q.objs):
            return R("completar", guardado="tira …", pergunta=f"Não achei {_q(pedaco.strip())} para deixar. O que eu "
                     "tiro? Diga uma coisa de cada vez: os textos, os efeitos, os sons ou a música.")
    sai = [x for x in cand if x["id"] not in fica]
    ms = [x for x in ctx["projeto"].get("musicas") or [] if x.get("id")] if tudo and "musica" not in resto_fica else []
    if not sai and not ms:
        return R("info", "Não tem mais nada para tirar além disso. Não mexi em nada.")
    if not tudo:
        return _apagar(esq, sai)
    nomes = [_nome_item(x) for x in sai] + ["a música"] * bool(ms)
    lista = ", ".join(nomes[:-1]) + " e " + nomes[-1] if len(nomes) > 1 else nomes[0]
    return R("confirmar", f"Tirar {lista}? Fica {dire.strip(' .!?')}. O vídeo e a legenda não mudam.",
             ops=[{"op": "item.apagar", "id": x["id"]} for x in sai] + [{"op": "musica.apagar", "id": x["id"]}
                                                                         for x in ms])


def _apagar(p: Pedido, itens: list) -> dict:
    ops, x = [{"op": "item.apagar", "id": x["id"]} for x in itens], itens[0]
    ir = {"video": x["video"], "s": x["inicio"]}
    if len(itens) > MAX_ITENS:
        return R("confirmar", f"Tirar {len(itens)} coisas de uma vez?", ops=ops, ir_para=ir)
    return R("aplicado", "Tirei " + ", ".join(f"{_nome_item(i)} de {_final_item(p.ctx, i)}" for i in itens) + ".",
             ops=ops, ir_para=ir)


def _qual(p: Pedido, itens: list, fazer, pergunta: str) -> dict:
    return _em_qual(pergunta, itens, lambda n, x: _opcao(
        n, {**x, "final": A.para_final(p.ctx, x["video"], float(x["inicio"]))}, fazer(x),
        rotulo=f"{_final_item(p.ctx, x)} · {_nome_item(x)}"))


def _no_tempo(p: Pedido) -> float | None:
    """Quanto mover, em segundos do vídeo final: "mais pra frente", "um pouquinho antes", "atrasa 2 segundos"."""
    muito = bool(p.P & {"bem", "muito", "bastante"})
    if p.desloca is not None:
        return p.desloca * (4 if abs(p.desloca) == 0.5 and muito else 1)
    lado = 0
    if p.re(r" (pra|para) (a )?frente | mais tarde | mais pro (fim|final) | mais a frente | (mais|pouco|pouquinho) "
            r"depois ") or p.P & {"atrasa", "atrasar", "atrase"}:
        lado = 1
    chega = re.search(r" (entra\w*|comec\w*|chega\w*|aparece\w*|ta|ficou|veio|saiu) (\w+ "
                      r")?(atrasad[ao]|tarde|adiantad[ao]|cedo)( demais)? ", p.S)
    if chega and not p.re(r" mais (cedo|tarde) "):         # "esse zoom entra atrasado": é para vir antes
        lado = -1 if chega.group(3)[:3] in ("atr", "tar") else 1
    elif p.re(r" (pra|para) (a )?tras | mais cedo | mais pro (comeco|inicio) | "
            r"(mais|pouco|pouquinho) antes ") or p.P & {"adianta", "adiantar", "adiante"}:
        lado = -1
    return lado * (p.dura or _quanto(p, 0.5, 0.5, 2.0)) if lado else None


def _mudanca(p: Pedido) -> bool:
    return bool(p.cor() or p.todo or p.re(r" (tarja|fundo) ") or _tamanho(p) or _vertical(p) or _pos(p)
                or _no_tempo(p) is not None or p.dura or _intensidade(p) or
                p.re(r" mais (rapid\w+|devagar|lent[ao]|long[ao]|curt[ao]|tempo|comprid[ao]) |demora|demorou| "
                     r"(pouco|pouquinho) tempo | prolong| "
                     r"(some|acab\w+|sai) (\w+ )?(rapid\w+|logo|cedo) | (some|acab\w+|sai) (\w+ "
                     r")?(rapid\w+|logo|cedo) | "
                     r"dur(a|ar|e|ou) "))


_ESCALA = ["leve", "media", "forte"]


def _mudar(p: Pedido, x: dict) -> tuple:
    """`_mudar_um`, mais a regra do item que está no vídeo todo: para ele ganhar um tempo, deixa de ser "inteiro"."""
    ops, dito = _mudar_um(p, x)
    if ops and ops[0]["op"] == "item.mover" and not p.ponto and not p.dura and x["tipo"] in ("texto", "midia"):
        # "mais baixa e mais pra frente"
        campos, tb = {"texto": _mudar_texto, "midia": _mudar_midia}[x["tipo"]](p, x)
        if campos and (p.re(r" e mais | e (maior|menor) ") or p.cor()):
            ops, dito = ops + [{"op": f"{x['tipo']}.mudar", "id": x["id"], **campos}], f"{dito}, {', '.join(tb)}"
    if x.get("inteiro") and any(o["op"].startswith("item.") for o in ops):
        if ops[0]["op"] == "item.copiar" or not (p.tem_quando or p.dura):
            return [], ""
        ops = [{**ops[0], "op": f"{x['tipo']}.mudar", "inteiro": False}]
    return ops, dito


def _mudar_um(p: Pedido, x: dict) -> tuple:
    """(ops, o que mudou) para o item `x`; ([], "") se o pedido não serve para esse tipo de item."""
    ctx, tipo, dur0 = p.ctx, x["tipo"], float(x["fim"]) - float(x["inicio"])
    if p.todo and tipo in ("texto", "midia") and not (p.faixas or p.video):
        return [{"op": f"{tipo}.mudar", "id": x["id"], "inteiro": True}], "no vídeo todo"
    # "o zoom do pneu mais forte"
    if p.ponto and p.verbo in ("mover", "deixar", "por", "copiar", "devolver") and not (
            p.ponto.get("nome") and (_intensidade(p) or _tamanho(p) or p.cor())):
        est, occ = _momentos(p.ponto, ctx)
        if est != "ok" or tipo == "transicao":
            return [], ""
        d = _desviar(occ[0], p.ponto, ctx, dur0)
        j = A.janela(ctx, d["video"], d["inicio"], dur0)
        if p.acao("copiar"):
            return [{"op": "item.copiar", "id": x["id"], "video": j["video"],
                     "inicio": j["inicio"]}], f"copiado para {mmss(d['final'])}"
        return [{"op": "item.mover", "id": x["id"], **j}], f"foi para {mmss(d['final'])}"
    if p.faixas and p.faixas[0].get("aberta") and tipo != "transicao":        # "esse texto fica até 0:10"
        _e, _a, b = _intervalo(p.faixas[0], ctx)
        o = A.para_origem(ctx, b) if b is not None else None
        if o and o["video"] == x["video"] and o["s"] > float(x["inicio"]) + 0.3:
            return [{"op": "item.mover", "id": x["id"], "video": x["video"], "inicio": float(x["inicio"]),
                     "fim": o["s"]}], f"fica até {mmss(b)}"
    des = _no_tempo(p)
    if des is not None:
        f = A.para_final(ctx, x["video"], float(x["inicio"]))
        o = A.para_origem(ctx, max(0.0, min(A.total(ctx), f + des))) if f is not None else None
        return ([{"op": "item.mover", "id": x["id"], **A.janela(ctx, o["video"], o["s"], dur0)}],
                f"em {mmss(f + des)}, um pouco " + (
            "depois" if des > 0 else "antes")) if o else ([], "")
    # "aumenta 2 segundos"
    if p.dura and p.acao("aumentar", "diminuir") and not _pos(p) and not p.cor() and not p.acao("manter"):
        dur = max(0.3, dur0 + p.dura * (-1 if p.acao("diminuir") else 1))
        return [{"op": "item.mover", "id": x["id"], **A.janela(ctx, x["video"], float(x["inicio"]), dur)}], \
            f"agora dura {_seg(dur)}"
    if not p.dura and p.re(r" (tempo|duracao) ") and p.acao("aumentar", "diminuir"):       # "diminui o tempo do zoom"
        dur = dur0 * (0.6 if p.acao("diminuir") else 1.5)
        return [{"op": "item.mover", "id": x["id"], **A.janela(ctx, x["video"], float(x["inicio"]), dur)}], \
            f"agora dura {_seg(dur)}"
    campos, dito = {"texto": _mudar_texto, "midia": _mudar_midia, "velocidade": _mudar_veloc}.get(tipo,
                                                                      _mudar_forca)(p, x)
    if campos:
        return [{"op": {"texto": "texto.mudar", "midia": "midia.mudar"}.get(tipo, "efeito.mudar"), "id": x["id"],
                 **campos}], ", ".join(dito)
    if re.search(r" ate o (fim|final) d[ae] (frase|fala) ", p.tudo):
        f = A.frase_em(ctx, x["video"], float(x["inicio"]))
        if f:
            return [{"op": "item.mover", "id": x["id"], "video": x["video"], "inicio": float(x["inicio"]),
                     "fim": f["fim"]}], "fica até o fim da frase"
    if p.dura and (p.re(r" (mais|menos) | (pouco|pouca) tempo ") or " por mais " in p.tudo) or (
            p.dura and p.acao("aumentar", "diminuir")):
        dur = max(0.3, dur0 + p.dura * (-1 if p.re(r" menos ") or p.acao("diminuir") else 1))
    else:
        dur = 0.0
    dur = dur or p.dura or dur0 * (1.5
                            if p.re(r" mais (long[ao]|tempo|comprid[ao]|demorad[ao]) | (pouco|pouquinho) tempo | "
                                    r"prolong| (some|acab\w+|sai) (\w+ )?(rapid\w+|logo|cedo) |demora mais| "
                                    r"dur(a|ar|e) mais | "
                                    r"(estica|alonga|estende) ") else
                            0.6 if p.re(r" mais curt[ao] |menos tempo| encurta |mais rapidinh| (durou|demorou) "
                                        r"(demais|muito) ") else 1.0)
    if abs(dur - dur0) < 0.05:
        return [], ""
    return [{"op": "item.mover", "id": x["id"], **A.janela(ctx, x["video"], float(x["inicio"]),
                                                           dur)}], f"agora dura {_seg(dur)}"


def _nome_pos(pos: dict) -> str:
    """O lugar da imagem em palavras: "embaixo", "em cima à direita"."""
    if pos.get("modo") != "livre":
        return {"alta": "em cima", "media": "no meio da imagem", "baixa": "embaixo"}.get(pos.get("modo"),
                "no lugar automático")
    x, y = float(pos.get("x_pct", 50)), float(pos.get("y_pct", 50))
    partes = ["em cima" if y < 36 else "embaixo" if y > 64 else "", "à esquerda" if x < 36 else "à direita"
                if x > 64 else ""]
    return " ".join(w for w in partes if w) or "no meio da imagem"


def _mudar_texto(p: Pedido, x: dict) -> tuple:
    campos, dito, cor, tam, vert, pos = {}, [], p.cor(), _tamanho(p), _vertical(p), _pos(p)
    at = float(x.get("tamanho") or 100)
    if p.re(r" (tarja|fundo) ") and not p.tira:
        campos["estilo"] = "tarja"
        dito.append("com fundo")
    if cor:
        campos["cor"] = cor
        dito.append(f"em {V.NOME_COR.get(cor, 'outra cor')}")
    if tam:
        campos["tamanho"] = int(min(250, max(40, tam[1] if tam[0] == "abs" else at + tam[1] * _quanto(p, 10, 20, 50))))
        dito.append("maior" if campos["tamanho"] > at or campos["tamanho"] == at and (tam[1] > 0 if tam[0] == "rel" else
                                                                      tam[1] > 100) else "menor")
    if pos:
        campos["pos"] = pos
        dito.append(_nome_pos(pos))
    elif vert:
        ordem, onde = ["alta", "media", "baixa"], (x.get("pos") or {})
        if onde.get("modo") in ordem:
            novo = ordem[min(2, max(0, ordem.index(onde["modo"]) + vert[1]))]
            campos["pos"] = {"modo": novo} if novo != onde["modo"] else {"modo": "livre", "x_pct": 50, "y_pct": 10
                                                                      if vert[1] < 0 else 90}
        else:
            campos["pos"] = {"modo": "livre", "x_pct": onde.get("x_pct", 50),
                             "y_pct": min(92, max(8, float(onde.get("y_pct", 50)) + 12 * vert[1]))}
        dito.append("mais para cima" if vert[1] < 0 else "mais para baixo")
    return campos, dito


def _mudar_forca(p: Pedido, x: dict) -> tuple:
    if x["tipo"] not in ("zoom", "tremor", "raiva"):
        return {}, []
    it, tam = "forte" if p.re(r" exagerad") else _intensidade(p), _tamanho(p)
    at = _ESCALA.index(x["intensidade"]) if x.get("intensidade") in _ESCALA else 1
    novo = None
    if _reclama(p) and (it or tam):
        novo = at + (1 if it == "leve" or tam and tam[1] == 1 else -1)
    elif tam and tam[0] == "rel" or p.re(r" (mais|menos) (\w+ )?(fort|perto|longe|lev|suav|frac|pesad|intens)|^ "
                                         r"(mais|menos) ") or p.acao("aumentar", "diminuir"):
        sobe = not (tam and tam[1] == -1 or it == "leve" or p.acao("diminuir"))
        novo = at + (1 if sobe != p.re(r" (menos|mais longe) ") else -1)
    elif it:
        novo = _ESCALA.index(it)
    if novo is not None:
        n = _ESCALA[min(2, max(0, novo))]
        return {"intensidade": n}, [{"leve": "mais suave", "media": "força média", "forte": "mais forte"}[n]]
    if x["tipo"] == "zoom" and (p.acao("manter") or p.re(r" (fica|parado|sem voltar) ")):
        return {"fica": True}, ["parado no lugar"]
    return {}, []


def _mudar_veloc(p: Pedido, x: dict) -> tuple:
    v, at = _vezes(p), float(x.get("velocidade") or 1.0)
    mais, menos = p.acao("acelerar",
                         "aumentar") or p.re(r" mais (rapid|acelerad)") or p.S.startswith(" mais "), p.acao("lento",
                                                                      "diminuir") or p.re(
        r" (mais (devagar|lent)|menos) ?")
    if _reclama(p):
        mais, menos = p.re(r" (lent|devagar)"), p.re(r" rapid")
    if v is None and (mais or menos):
        v = at / 1.5 if menos else at * 1.5
    if not v:
        return {}, []
    v = round(min(16.0, max(0.25, v)), 2)
    return {"velocidade": v}, [f"em {_num(v)}x"]


def _mudar_midia(p: Pedido, x: dict) -> tuple:
    som, tam, d = x.get("midia") == "som", _tamanho(p), _direcao_som(p)
    if som and not d and tam:
        d = 1 if tam[1] in (1,) or tam[1] >= 100 else -1
    if not som and p.re(r" (mais )?(pra|para) (cima|baixo) "):
        d = 0
    if d:
        db = max(-24, min(12, float(x.get("volume_db") or 0) + d * _quanto(p, 2, 4, 8)))
        return {"volume_db": db}, ["mais alto" if d > 0 else "mais baixo"]
    if som:
        return {}, []
    if tam:
        l0 = float((x.get("pos") or {}).get("larg_pct") or 40)
        l1 = min(95.0, max(10.0, l0 * (1.3 if tam[1] == 1 or tam[1] > 100 else 0.75)))
        return {"pos": {**(x.get("pos") or {"modo": "auto"}), "larg_pct": round(l1, 1)}}, ["maior" if l1 > l0
                                                                      else "menor"]
    pos, vert = _pos(p), _vertical(p)
    pos = pos or ({"modo": "alta" if vert[1] < 0 else "baixa"} if vert else None)
    return ({"pos": pos}, [_nome_pos(pos)]) if pos else ({}, [])


def _so_mais(p: Pedido) -> bool:
    return bool(p.P & {"mais", "menos"}) and all(w in V.ENCHE | V.POUCO | {"mais", "menos", "muito", "bem"}
                                                 for w in p.w) and not p.tem_quando and not p.dura


def _mudar_item(p: Pedido) -> dict | None:
    """Muda um item que existe: o que a frase nomeia, o escolhido ("isso") ou o último mexido ("mais", "maior")."""
    ctx, (cand, nomeou) = p.ctx, _candidatos(p)
    if p.dura and p.acao("deixar") and p.tem("video") or not nomeou and p.dura and p.verbo in ("deixar", "") and not (
            p.isso or p.corrige or p.re(r" (ele|ela|mais|menos|dura|durar) ")):
        return None                                        # "deixa com 1 minuto" fala do vídeo, não de um item
    if any(a in ("congelar", "tremer", "aproximar", "repetir") for _k, a in p.acoes) and (
            p.faixas or not p.re(r" (mais|menos) ")):
        return None
    if not nomeou and p.tem("video") and (p.acao("aumentar", "diminuir") or p.re(r" (curt|long|comprid)")):
        return None                                        # "reduza o vídeo pela metade" não é do último texto
    if p.verbo == "por" and p.re(r" (um|uma|outr[oa]) (\w+ )?(zoom|texto|titulo|meme|som|efeito|emoji|imagem|replay) "):
        return None                                        # "dá um zoom e deixa até 5:00" é um zoom novo
    este = re.search(r" (esse|essa|este|desse|dessa|ultimo|ultima) (\w+ "
                     r")?(texto|titulo|meme|som|zoom|efeito|emoji|imagem|figurinha|frase) ", p.tudo)
    outra_cor, so_mais = p.re(_OUTRA_COR) and not p.cor(), _so_mais(p)
    if not (_mudanca(p) or nomeou and p.faixas and p.faixas[0].get("aberta") and p.acao("deixar", "manter")
            and not p.acao("por", "aproximar")
            or _reclama(p) and p.re(r" (rapid|lent|devagar|fort|frac|alt|"
                                    r"baix|exagerad)") or outra_cor or so_mais or p.ponto
            and p.acao("mover", "copiar") or p.ponto and p.ponto.get("destino") or
            nomeou and (p.acao("acelerar", "lento", "aumentar", "diminuir") or _vezes(p))):
        return None
    if nomeou:
        ajuste = p.re(r" (mais|menos|maior|menor) ")
        novo = p.acao("por") and not (p.acao("mover", "deixar", "aumentar", "diminuir") or p.re(
            r" mais (cedo|tarde) | (pra|para) (tras|frente) ") or ajuste
                                      and p.re(r" (o|a|os|as|meu|minha) \w+ (\w+ )?(mais|menos|maior|menor) ")) \
            or not p.acoes and not _reclama(p) and not ajuste and not p.re(r" (durou|demorou) ") and (p.tem_quando
                                                                      or not p.tem("texto", "titulo"))
        novo = novo and not este and not p.citado
        if not cand and p.tem_quando:
            return None
        if not cand and not p.acoes and ajuste:            # "menos zoom" num vídeo sem zoom
            return R("nao_achei", "Não achei isso no vídeo para mudar. Quer colocar um novo? Me diga onde.")
        if not cand or novo and not (p.ponto and p.ponto.get("destino")):
            return None if novo or p.acao("deixar", "aumentar", "acelerar", "lento",
                                          "aproximar") and not p.re(r" (mais|menos|maior|menor) ") else R(
                "nao_achei", "Não achei isso no vídeo para mudar. Quer colocar um novo? Me diga onde.")
        alvo = _escolher_item(p, cand)
    else:
        if p.fortes() - {"cor", "video", "corte", "volume", "som", "velocidade"} or p.resto(*V.LUGAR_TELA, *V.POUCO,
                                                                      *V.MUITO, *V.FORTE, *V.LEVE, *V.MAIOR, *V.MENOR,
                                                                                            *V.GRANDE, "frente",
                                                                      "tras", "antes", "tempo", "rapido", "devagar",
                                                                      "tarde",
                                                                                            "cedo", "alta", "baixo",
                                                                      "baixa", "outra", "outro", "perto", "longe",
                                                                      "menos",
                                                                                            "longo", "curto",
                                                                      "depressa", "dura", "vezes", "dobro", "metade",
                                                                      "diferente",
                                                                                            "ficou", "caixinha",
                                                                      "tarja", "comeco", "fim", "final", "inicio",
                                                                      "era", "demora", "meio", "segundo", "tamanho",
                                                                      "lugar", "posicao", "parte", "inferior",
                                                       "superior", "alto",
                                                                      "cima", "embaixo"):
            return None
        ids = ("selecionado", "ultimo") if p.isso else ("ultimo", "selecionado")
        # "o zoom ficou tarde, puxa pra trás": é do zoom que a frase falava
        falado = p.ant and not p.ant.acoes and not p.isso and _escolher_item(p.ant, _candidatos(p.ant)[0])
        alvo = falado or [x for x in (A.item(ctx, ctx.get(i)) for i in ids)
                if x] + list(reversed(ctx["projeto"].get("itens") or []))
        if p.acao("acelerar", "lento"):
            alvo = [x for x in alvo[:1] if x["tipo"] == "velocidade"]
            if not alvo:
                return None
        alvo = [x for x in alvo if x["tipo"] == "texto"] if outra_cor else alvo if so_mais else [x for x in alvo
                                                                      if _mudar(p, x)[0]]
        alvo = alvo[:1]
    if not alvo:
        return R("completar", pergunta="Mudar o quê? Diga o texto, o meme ou o efeito.",
                 guardado=p.guarda) if not nomeou else None
    x = alvo[0]
    if outra_cor:
        if x["tipo"] != "texto":
            return R("nao_da", "Só mudo a cor de texto e de legenda.")
        return R("escolher", pergunta=f"Qual cor para o {_nome_item(x)}?",
                 opcoes=_amostras(lambda c: [{"op": "texto.mudar", "id": x["id"], "cor": c}]))
    if so_mais:
        return _mais(p, x)
    if len(alvo) > 1 and len(alvo) != len(p.citado) and not (p.todo or p.varios or p.re(r" (todos|todas) ")):
        return _qual(p, alvo, lambda y: _mudar(p, y)[0], "Qual deles?") if _mudar(p, x)[0] else None
    feitos = [_mudar(p, y) for y in alvo]
    ops = [o for f, _d in feitos for o in f]
    if not ops:
        if not (nomeou and p.tem_quando):
            return None
        alvo = "o texto " + str(x.get("texto")) if x["tipo"] == "texto" else "isso"
        if p.faixas and p.faixas[0].get("aberta"):
            return R("completar",
                     pergunta=f"{_nome_item(x)[:1].upper()}{_nome_item(x)[1:]} começa em {_final_item(ctx, x)}. "
                     "Até que tempo fica?", guardado=f"deixa {alvo} até …")
        return R("completar", pergunta=f"O que eu mudo em {_nome_item(x)}? O tamanho, o lugar ou o tempo?",
                 guardado=f"deixa {alvo} …")
    nome = _nome_item(x)
    return R("aplicado", f"{nome[0].upper() + nome[1:]}: {feitos[0][1]}.", ops=ops,
             ir_para={"video": x["video"], "s": ops[0].get("inicio", x["inicio"])})


def _mais(p: Pedido, x: dict) -> dict:
    """"mais" sozinho: repete o último ajuste; sem ajuste antes, aumenta o que o item tem de principal."""
    dito = {"texto": "maior", "zoom": "mais forte", "tremor": "mais forte", "raiva": "mais forte",
            "velocidade": "mais rapido", "midia": "mais alto"}.get(
        x["tipo"], "mais longo")
    ped = next((d for d in reversed(p.ctx["projeto"].get("pedidos") or []) if d.get("estado") != "desfeito"
                and d.get("ops")), {})
    ult, inv = (ped.get("ops") or [{}])[0], (ped.get("inversas") or [{}])[0]
    inv = {**inv, **{c.get("c"): c.get("para") for c in inv.get("campos") or [] if isinstance(c, dict)}}
    if ult.get("op") == "item.mover" and ult.get("id") == x["id"] and inv.get("inicio") is not None:
        dito = "mais pra frente" if ult["inicio"] >= inv["inicio"] else "mais pra tras"
    elif ult.get("id") == x["id"] and str(ult.get("op")).endswith(".mudar"):       # segue para o mesmo lado de antes
        for c, sobe, desce in (("volume_db", "mais alto", "mais baixo"), ("tamanho", "maior", "menor"),
                               ("velocidade", "mais rapido", "mais devagar"), ("intensidade", "mais forte",
                                           "mais fraco")):
            if c in ult and c in inv and ult[c] != inv[c]:
                v, w = (_ESCALA.index(y) if y in _ESCALA else 1 for y in (ult[c], inv[c])) if c == "intensidade" else (
                    float(ult[c] or 0), float(inv[c] if inv[c] is not None else 100 if c == "tamanho" else 0))
                dito = sobe if v > w else desce
    elif ult.get("op") == "regra.definir" and ult.get("chave") in ("legenda.tamanho", "legenda.altura"):
        tam = ult["chave"] == "legenda.tamanho"
        antes = inv.get("valor") if isinstance(inv.get("valor"), (int, float)) else 100 if tam else 68
        sobe = float(ult["valor"]) > antes
        dito = "legenda " + (("maior" if sobe else "menor") if tam else "mais pra baixo" if sobe else "mais pra cima")
    if "menos" in p.P:
        for a, b in (("maior", "menor"), ("forte", "leve"), ("rapido", "devagar"), ("alto", "baixo"),
                     ("frente", "tras"), ("longo", "curto"), ("fraco", "forte"), ("baixo", "alto"), ("menor", "maior")):
            if a in dito:
                dito = dito.replace(a, b)
                break
    q = _montar(dito, {**p.ctx, "ultimo": x["id"], "projeto": {**p.ctx["projeto"], "pedidos": []}})[0]
    r = _legenda(q) if dito.startswith("legenda") else _mudar_item(q)
    return r or R("completar", pergunta="Mais o quê? Maior, mais forte ou mais para frente?", guardado="deixa …")


# ------------------------------------------------------------------ efeitos
def _qual_efeito(p: Pedido) -> str | None:
    if p.re(r" to ?be ?continue|tu bi contin| continua no proximo | tela de continua "):
        return "continua"
    if p.P & {"glitch", "flash", "fade"} and not p.tem("musica",
                                                       "som") or p.tem("transicao") or p.re(
            r" passagem (de cena|legal|entre)"):
        return "transicao"
    if p.tem("raiva") and not p.tem("som", "meme", "emoji", "imagem"):
        return "raiva"
    if p.tem("zoom") or p.acao("aproximar") or p.re(r" (chega|chegar|chegue|vai) (\w+ )?perto | mais de perto "):
        return "zoom"
    if p.tem("tremor") or p.acao("tremer"):
        return "tremor"
    if p.re(r" camera (rapida|acelerada) "):
        return "velocidade"
    if p.tem("congelar") or p.acao("congelar") or p.re(r" (para|pare|parar) a (imagem|tela|cena) "):
        return "congelar"
    if p.tem("replay") or p.acao("repetir") or p.re(r" (passa|mostra|toca) (\w+ )?de novo "):
        return "replay"
    if p.tem("lento", "velocidade") or p.acao("acelerar", "lento") or p.re(
            r" (mais|bem|muito) (rapid[ao]|devagar|depressa) |time ?lapse|avanco rapido| devagar | rapidao | "
            r"(deixa|bota|poe|coloca|passa) (\w+ )?rapid[ao] ") or _vezes(p):
        return "velocidade"
    return None


def _efeito(p: Pedido) -> dict | None:
    tipo = _qual_efeito(p)
    if not tipo or p.tira:
        return None
    if p.S.startswith(" menos ") and not p.acoes:
        return R("nao_achei", "Não achei isso no vídeo para diminuir.")
    if tipo in ("velocidade", "transicao"):
        return (_velocidade if tipo == "velocidade" else _transicao)(p)
    campos, dur = {}, DUR[tipo]
    fica = tipo == "zoom" and (p.acao("manter")
                               or p.re(r"(zoom|perto|rosto|cara|mim|aqui|que|e) (\w+ "
                                       r")?(deixa|fica|parado|permanece|fique|deixar|ficar) | (fixo|sem voltar) "))
    if tipo == "zoom" and p.re(r" zoom (out|pra (fora|tras)) | (afasta|afastar) "):
        r = _tirar_item(p.outro("tira o zoom " + p.so_quando()))
        return r if r and r["ops"] else R("nao_da", "Só faço zoom para perto. Se já houver um zoom, posso tirar.")
    if tipo in ("zoom", "tremor", "raiva") and _intensidade(p):
        campos["intensidade"] = _intensidade(p)
    elif tipo in ("zoom", "tremor", "raiva") and re.search(
            r" (bastante|muito|demais|pra valer|pra caramba|pra caraca) "
            r"(?!(devagar|rapid|curt|long|lent|pouc|suav|lev))", p.S):
        campos["intensidade"] = "forte"
    calmo = tipo == "zoom" and p.re(r" (devagar\w*|lento|lenta|lentinho|lentamente|aos poucos) ")
    if calmo:
        campos["intensidade"] = "leve"
    if tipo == "zoom" and not p.dura and not p.faixas and p.re(r" rapid(o|inho|ao) "):
        dur = 0.8
    if tipo == "congelar" and p.re(r" sem (perder|comer) "):
        campos["acrescenta"] = True
    if tipo == "replay":
        if any(s["q"]["tipo"] == "ponto" and s["q"]["ancora"]["em"] in ("inicio", "fim") for s in p.spans):
            r = _copiar_trecho(p)
            if r:
                return r
        if p.re(r" (lenta|lento|slow|devagar) "):
            campos["velocidade"] = 0.5
        m = re.search(r" (duas|tres|quatro|[1-4])x? (vezes|x) | ([1-4])x ", p.S)
        if m:
            campos["vezes"] = _N_PAL.get(m.group(1)) or int(m.group(1) or m.group(3))
        if not p.tem_quando:
            p.isso = {"tipo": "isso"}
    if tipo == "congelar" and p.isso:                      # "congela isso": congela onde o vídeo está, não a frase toda
        p.isso, p.ponto = None, {"ancora": {"em": "agulha"}}

    a = A.agulha(p.ctx)
    if a and p.faixas and p.faixas[0].get("aberta") and p.faixas[0]["de"]["em"] == "inicio" and (
            _ponta(p.faixas[0]["ate"], p.ctx)[0] or 0) > (A.para_final(p.ctx, a["video"], a["s"]) or 0) + 1:
        # "dá zoom e deixa até 5:00": começa onde está parado
        p.faixas[0] = {**p.faixas[0], "de": {"em": "agulha"}}

    def fazer(o, x):
        longo = tipo == "zoom" and p.faixas and o["fim"] - o["inicio"] > N.EFEITOS["zoom"]["max"]
        if fica or longo:                                  # "dá zoom e deixa": sem fim, o zoom segura
            campos["fica"] = True
            if not (p.faixas or p.isso or p.dura):
                o = {k: v for k, v in o.items() if k != "fim"}
        return [{"op": "efeito.inserir", "tipo": tipo, **o, **campos, **x}]
    lim = 0.0 if fica or tipo == "zoom" and p.faixas else float(N.EFEITOS[tipo]["max"])
    r = _colocar(p, fazer, NOME[tipo] + (" que fica" if fica else ""), dur, "fim" if tipo == "continua"
                    else "agulha", faixa_max=lim)
    coisa = next((q["ancora"]["texto"] for q in p.fracos if q["ancora"].get("texto")), "") if tipo == "zoom" and (
        not p.tem_quando or p.em() == "agulha") else ""
    m = re.search(r" n[oa] (?:meu |minha |seu |sua )?(rosto|cara|boca|olho|mao|barra|painel|celular|placa) ", p.tudo)
    if tipo == "zoom" and not coisa and m and (not p.ponto or not p.ponto.get("nome")):
        coisa = {"mao": "mão"}.get(m.group(1), m.group(1))
    coisa = re.sub(r"(?i)\s+(aqui|agora|a[ií]|nesse|nessa|tamb[eé]m).*$", "", coisa)
    if coisa and r["tipo"] == "aplicado" and not calmo:    # "zoom no painel": o painel está na imagem
        r["resumo"] = f"{r['resumo'].rstrip('.')}, no meio da imagem. Para centrar em {_q(coisa)}, toque em Mirar."
        r["botoes"] = [_bt("mirar", "Mirar")]
    if calmo and r["tipo"] == "aplicado":
        r["tipo"], r["resumo"] = "confirmar", "O zoom tem uma velocidade só, não dá para fazer devagar. Ponho um " \
            f"{r['resumo'][:1].lower()}{r['resumo'][1:].rstrip('.').replace('oom', 'oom suave', 1)}?"
    if r["tipo"] == "aplicado" and tipo == "zoom" and p.ponto and p.ponto.get("nome") and (
            p.em() == "fala" and not re.search(r" (hora|momento|quando|parte) ", p.tudo)):
        # "zoom no painel": pode ser a coisa na tela, e não a hora em que ela é falada
        r["tipo"] = "confirmar"
        r["resumo"] = f"{r['resumo'].rstrip('.')}, quando você fala {_q(p.ponto['ancora']['texto'])}?"
    return r


def _velocidade(p: Pedido) -> dict | None:
    ctx = p.ctx
    lento = p.tem("lento") or p.acao("lento") or p.re(r" devagar ") and not p.re(r" menos devagar ")
    if _reclama(p) and not p.acoes:
        lento = p.re(r" (rapid|depressa)")
    if p.re(r" (rampa|ramp|ramping|curva) ") and not p.tem_quando:
        return R("completar", pergunta="De onde até onde? Por exemplo: de 1:10 até 1:25.",
                 guardado=p.guarda + (" em rampa" if "rampa" not in p.guarda else ""))
    if p.re(r" (velocidade normal|normal de novo) "):
        return _tirar_item(p.outro("tira a velocidade " + p.so_quando()))
    dita = _vezes(p)
    v = dita if dita is not None else (0.25 if p.re(r" (bem|muito|super) (devagar|lent)|super ?(slow|lent)")
                                       else 0.5) if lento else \
        4.0 if p.re(r" (bem|muito|super) (rapid|acelerad)|time ?lapse| rapidao ") else 2.0
    if dita is None and p.P & V.POUCO:                     # "acelera tudo um pouco"
        v = 0.75 if lento else 1.25
    v = 1.0 / v if lento and v > 1 else v
    aviso = "" if 0.25 <= v <= 16 else f" (o {'máximo é 16x' if v > 16 else 'mínimo é 0,25x'})"
    v = round(min(16.0, max(0.25, v)), 2)
    if abs(v - 1) < 0.02:
        return R("info", "1x é a velocidade normal.")
    resto = p.resto("camera", "velocidade", "vezes", "rapido", "rapida", "devagar", "mais", "dobro", "metade",
                    *V.MUITO, *V.POUCO)
    ids = ("selecionado",) if p.isso else () if p.tem_quando else ("ultimo", "selecionado")
    it = next((x for x in (A.item(ctx, ctx.get(i)) for i in ids) if x and x["tipo"] == "velocidade"), None)
    if it and (dita or p.isso or p.re(r" (mais|menos) ") or p.acao("aumentar", "diminuir")) and (not resto or dita
                                                                      and resto.isdigit()) and not p.tem("video"):
        v = v if dita else _mudar_veloc(p, it)[0].get("velocidade", v)
        return R("aplicado", f"Velocidade em {_num(v)}x{aviso}.",
                 ops=[{"op": "efeito.mudar", "id": it["id"], "velocidade": v}],
                 ir_para={"video": it["video"], "s": it["inicio"]})
    suave = {"rampa": True} if p.re(
        r" (suave|aos poucos|gradual\w*|rampa|ramp|ramping|curva) |velocidade variavel") else {}

    def fazer(o, x):
        return [{"op": "efeito.inserir", "tipo": "velocidade", "velocidade": v, **suave, **o, **x}]
    nome = f"Câmera lenta, {_num(v)}x{aviso}" if v < 1 else f"Acelerado, {_num(v)}x{aviso}"
    falado = any(q["ancora"]["em"] == "fala" for q in p.fracos)
    if not p.tem_quando and not falado:
        if (p.tem("video") or p.re(r" tudo ")) and not resto:
            p.todo = True
            r = _colocar(p, fazer, nome, 3.0)
            return {**r, "tipo": "confirmar", "resumo": r["resumo"].rstrip(".") + "?"}
        if p.fracos and lento:
            return _sem_momento("cena", p, p.fracos[0]["ancora"])
        return R("completar", pergunta="De onde até onde? Por exemplo: de 1:10 até 1:25.", guardado=p.guarda)
    if p.em() == "agulha" and not (p.dura or p.faixas):
        a = A.agulha(ctx)
        f = A.frase_em(ctx, a["video"], a["s"]) if a else None
        p.dura = max(DUR["velocidade"], f["fim"] - a["s"]) if f else DUR["velocidade"]
    return _colocar(p, fazer, nome, DUR["velocidade"])


_TRANS = {"flash": "flash clarao luz", "preto": "preto preta escuro escurecendo black fade escurecendo", "zoom": "zoom",
          "desfoque": "desfoque blur borrada embacada",
          "glitch": "glitch bug chiado falha"}


def _transicao(p: Pedido) -> dict:
    ctx, ps = p.ctx, A.relogio(p.ctx)["montagem"]
    nome = next((e for e, l in _TRANS.items() if p.P & set(l.split())), None)
    juntas = [f for f in (A.para_final(ctx, b["video"], float(b["ini"])) for a, b in zip(ps, ps[1:])
                          if a.get("trecho") != b.get("trecho")) if f is not None]
    if p.todo or p.re(r" (todos|todas|cada|entre|tudo) "):
        alvos = juntas
    else:
        q = p.ponto or next((q for q in p.fracos if q["ancora"]["em"] == "fala"), None) or {"ancora": {"em": "agulha"}}
        onde = _onde(p) if not p.ponto else []
        est, occ = ("ok", [{"final": onde[0][1]}]) if onde and onde[0][1] is not None else _momentos(q, ctx)
        if not occ:
            return _sem_momento(est, p, q["ancora"])
        f = occ[0]["final"]
        if f is None and occ[0].get("video"):              # "no fim do vídeo 1": o último instante dele
            f = A.para_final(ctx, occ[0]["video"], max(0.0, float(occ[0].get("s") or occ[0].get("inicio") or 0) - 0.05))
        f = f or 0.0
        if p.tem_quando and f > A.total(ctx) - 0.6:
            return R("completar",
                        pergunta="Aí o vídeo já acabou: a transição vai entre dois pedaços. Em que outro ponto "
                                           "eu ponho?", guardado="põe uma transição …")
        perto = min(juntas, key=lambda x: abs(x - f)) if juntas else None
        alvos = [perto if perto is not None and (abs(perto - f) < 3.0 or not p.tem_quando) else f]
    if not alvos:
        return R("nao_da", "Transição vai entre dois pedaços, e o vídeo ainda é um só. Corte ou divida primeiro.")

    def fazer(e):
        os_ = [A.para_origem(ctx, f) or A.para_origem(ctx, 0.0) for f in alvos]
        return [{"op": "efeito.inserir", "tipo": "transicao", **A.janela(ctx, o["video"], o["s"], DUR["transicao"]),
                 "estilo": e} for o in os_]
    onde = f"em {mmss(alvos[0])}" if len(alvos) == 1 else f"nas {len(alvos)} emendas"
    if nome:
        return R("aplicado", f"Transição {_q(nome)} {onde}.", ops=fazer(nome))
    return R("escolher", pergunta=f"Qual transição {onde}?", opcoes=[
        {"id": f"o{n}", "rotulo": r, "ops": fazer(e)} for n, (e,
                                                              r) in enumerate((("flash", "Flash"), ("zoom", "Zoom"),
                                                                      ("preto", "Escurecer")), 1)])


# ------------------------------------------------------------------ memes, sons e emojis
_FORA_BUSCA = set("som sons barulho barulhinho sonoro audio meme memes emoji emojis imagem figurinha efeito efeitos "
                  "clipe gif foto video engracado engracada "
                  "legal qualquer vez aleatorio aleatoria".split()) | V.FORTE | V.LEVE | V.LUGAR_TELA


def _midia(p: Pedido, certo: bool = True) -> dict | None:
    """"bota uma risada", "som de dinheiro no pix", "um emoji de fogo": procura no acervo."""
    ctx, busca = p.ctx, p.ctx.get("buscar_acervo")
    if p.tem("texto", "titulo", "legenda", "palavra") and not p.reacao and not p.tem("som", "meme", "emoji", "imagem"):
        return None                                        # "coloca o texto mais pro lado" não é busca de som
    if re.fullmatch(r"((nao|ah|opa|pera|e|entao|pode|melhor) )*(deix\w+|mant\w+|esquec\w+) (o|a|os|as|ess[ea]s?) \w+"
                    r"( (quiet[oa]s?|ai|la|assim|mesmo|como (ta|tava|esta|estava)|em paz|sim|no lugar))*", " ".join(
                                p.S.split())) and (
            p.reacao or p.tem("som", "meme", "emoji")):
        return R("info", _QUIETO)                          # "não, deixa o aplauso": é para ficar, sem mudança pedida
    emoji = any(p.t[k].k == "emoji" for k in p.ks)
    nome = p.tem("som", "meme", "emoji",
                 "imagem") or bool(p.reacao) or emoji or p.tem("efeito") and p.re(r" efeito (sonoro|de|do) ") and not (
        _qual_efeito(p) and not p.re(" sonoro "))
    if p.acoes and p.acoes[0][1] in ("mover", "aumentar", "diminuir", "copiar", "devolver"):
        return None
    if certo and not nome or p.tem("legenda") or p.tira or p.acao("mutar", "borrar", "congelar",
                                              "tremer") and not p.reacao and not p.tem("som", "meme"):
        return None
    midia = "som" if p.tem("som") else "imagem" if emoji or p.tem("emoji",
                                                                  "imagem") else "video" if p.re(
        r" (video|clipe|gif) (de|do|da) ") else None
    q = [t for t in (p.t[k] for k in p.ks) if t.k in ("aspas", "emoji") or t.k == "pal" and (t.c in V.REACAO or not (
        t.c in V.ENCHE or t.c in _FORA_BUSCA or t.c in V.ACAO or t.c in V.CORES))]
    termo = " ".join(t.c if t.k == "emoji" or t.c in V.REACAO or t.c in V.OBJETO else t.orig for t in q).strip()
    if not termo:
        oque = {"som": "som", "imagem": "emoji", "video": "clipe"}.get(midia, "meme")
        return R("completar", pergunta=f"Qual {oque}? Por exemplo: risada, susto ou palmas.",
                 guardado=f"bota {oque} de … " + p.so_quando())
    if p.verbo in ("deixar", "mover") and p.reacao and re.search(r" (deix|mud|pass|lev|jog)\w+ (so )?(o|a|os|as) ",
                p.S) and not p.re(r" (uma?|outr[oa]) "):
        return R("info", f"Não achei {_q(p.reacao[0])} no vídeo para mudar. Para pôr, diga \"bota {p.reacao[
                0]}\" e o momento.")
    usados = [x.get("ref") for x in ctx["projeto"].get("itens") or [] if x.get("tipo") == "midia"]

    if busca is None:
        return R("nao_achei",
                 f"Não deu para procurar {_q(termo)} agora. Tente de novo daqui a pouco, ou envie um arquivo seu.",
                 botoes=[_bt("enviar", "Enviar um arquivo")])

    def procurar(m):
        try:
            return busca(termo, m, usados) or {}
        except Exception:  # noqa: BLE001  (acervo com problema não pode derrubar o chat)
            return {}
    a = procurar(midia)
    if midia == "imagem" and not (a.get("opcoes") or a.get("para_baixar") or a.get("reserva")):
        a = procurar(None)
    if not (a.get("opcoes") or a.get("para_baixar")
            or a.get("reserva")) and p.reacao and V.REACAO[p.reacao[0]] not in ("som", "emoji"):
        nome_dito, termo = termo, V.REACAO[p.reacao[0]]       # "explosão" não tem: procura pela família ("choque")
        a, termo = procurar(midia), nome_dito
    tem, baixar, reserva = a.get("opcoes") or [], a.get("para_baixar") or [], a.get("reserva") or []
    if not (tem or baixar or reserva):
        return R("nao_achei", f"Não tenho {_q(termo)} nos memes e sons. Você pode enviar um arquivo seu.",
                 botoes=[_bt("enviar", "Enviar um arquivo")]) if certo else None

    def montar(x, espera=False):
        campos = {"origem": x["origem"], "ref": x["ref"], "midia": x["midia"], "nome": (x.get("nome") or termo)[:80],
                  **({"pos": _pos(p) or {"modo": "auto"}} if x.get("midia") != "som" else {}),
                  **({"estado": "esperando"} if espera else {})}
        return _colocar(p, lambda o, e: [{"op": "midia.inserir", **o, **campos, **e}], _q(x.get("nome") or termo),
                        float(x.get("dur") or 2.0), inteiro=True)
    lista, espera = tem or baixar, not tem and bool(baixar)
    if emoji and not p.acoes and not p.tem_quando and all(p.t[k].k == "emoji"
                                                          for k in p.ks):     # só o emoji: pode ser só um riso
        r = montar((reserva or lista)[0])
        return {**r, "tipo": "confirmar", "resumo": f"Colocar o emoji {r['resumo'].rstrip('.')}?"}
    if not lista:
        r = montar(reserva[0])
        if r["tipo"] == "aplicado":
            r["tipo"], r["resumo"] = "confirmar", f"Não achei {_q(termo)}. "\
                f"Serve o emoji {r['resumo'].rstrip('.')}?" if V.norma(
                termo) != V.norma(reserva[0].get("nome")) else f"Pôr o emoji {r['resumo'].rstrip('.')}?"
            r["resumo"] = r["resumo"].replace("coracao", "coração")
        return r
    r = montar(lista[0], espera)
    if r["tipo"] not in ("aplicado", "confirmar"):
        return r
    onde = r["resumo"][len(_q(lista[0].get("nome") or termo)):].strip(" .?")
    if len(lista) == 1 or p.re(r" (qualquer|aleatori[oa]|tanto faz) "):
        if espera:
            r["tipo"] = "baixar"
            r["resumo"] = f"{_q(lista[0].get('nome') or termo)} ainda não está neste PC. Baixo e coloco {onde}."
            r["opcoes"] = [_op_midia(1, lista[0], r)]
        return r
    opcoes = [_op_midia(n, x, montar(x, espera)) for n, x in enumerate(lista[:3], 1)]
    return R("baixar" if espera else "escolher", pergunta=f"Ainda não está neste PC. Qual eu baixo e coloco {onde}?"
             if espera else f"Qual delas {onde}?",
             opcoes=opcoes, ir_para=r["ir_para"])


def _trocar_midia(p: Pedido) -> dict | None:
    """"troca esse som por outro": outras opções da mesma etiqueta, no mesmo lugar."""
    if not p.re(r" (troca|trocar|troque|muda|mudar|outro|outra) ") or not p.tem("som", "meme", "emoji",
                                                                      "imagem") and not p.reacao or p.tem("musica",
                                                                      "cor"):
        return None
    alvo = _escolher_item(p, [x for x in _candidatos(p)[0] if x["tipo"] == "midia"])
    if not alvo or not (p.re(r" (outro|outra) ") or p.isso or p.re(r" (por|pra) ")):
        return None
    x, busca = alvo[0], p.ctx.get("buscar_acervo")
    m = re.search(r" (?:por|pra|pro|para) (?:o |a |um |uma )?(emoji|som|meme|imagem|figurinha)? ?(?:d[aeo] )?(\w+) "
            "$", p.tudo)
    dito = m.group(2) if m and m.group(2) not in ("outro", "outra", "emoji", "som", "meme", "imagem") else ""
    novo = [w for w in p.reacao if V.REACAO[w] not in {V.REACAO.get(V.norma(y)) for y in str(x.get("nome")).split()}]
    try:
        a = busca(novo[-1] if novo else dito or x.get("nome") or "", {"som": "som", "emoji": "imagem"}.get(
            m.group(1) if m else "", "som" if x.get("midia") == "som" else None),
                  [x.get("ref")]) or {}
    except Exception:  # noqa: BLE001
        a = {}
    tem = [o for o in (a.get("opcoes") or []) if o["ref"] != x.get("ref")][:3]
    baixar = [] if tem else [o for o in (a.get("para_baixar") or []) if o["ref"] != x.get("ref")][:3]
    if not (tem or baixar):
        return R("completar", pergunta=f"Trocar {_nome_item(x)} por qual? Por exemplo: risada, susto ou palmas.",
                 guardado="bota um som de …")

    def fazer(o):
        return [{"op": "midia.mudar", "id": x["id"], "origem": o["origem"], "ref": o["ref"], "midia": o["midia"],
                 "nome": (o.get("nome") or "")[:80],
                 "estado": "esperando" if baixar else "pronto"}]
    return R("baixar" if baixar else "escolher", pergunta=f"Trocar {_nome_item(x)} por qual?", opcoes=[
        {**_opcao(n, x, fazer(o)), "rotulo": o.get("nome") or "", "url": o.get("url") or None, "midia": o.get("midia")}
                                                                      for n, o in enumerate(tem or baixar, 1)])


def _op_midia(n: int, x: dict, r: dict) -> dict:
    o = r["ops"][0] if r["ops"] else {}
    return {**_opcao(n, {k: o.get(k) for k in ("video", "inicio", "fim")}, r["ops"]), "rotulo": x.get("nome") or "",
            "url": x.get("url") or None, "midia": x.get("midia")}


# ------------------------------------------------------------------ música, volume e pausas
_NIVEIS = ["baixo", "medio", "alto"]


def _direcao_som(p: Pedido) -> int:
    """+1 mais alto, -1 mais baixo, 0 a frase não fala disso."""
    if p.re(r" nao (da|dah|to|consigo|pode) (\w+ )?(ouvir|escutar|ouvindo|escutando) "):
        return 1
    if _reclama(p):
        return -1 if p.re(r" (alt[ao]|estourad[ao]|exagerad[ao]|"
                          r"fort[ea]s?) ") else 1 if p.re(r" (baix\w+|frac[ao]) ") else 0
    if p.re(r" (abaixa\w*|baixa|baixar|baixe|diminu\w+|reduz\w*|desce|baixinh[ao]|menos volume) | mais "
            r"(baix[ao]|leve|frac[ao]) ") or p.acao("diminuir"):
        return -1
    if p.re(r" no (minimo|minimo volume) "):
        return -1
    if p.re(r" mais (alt[ao]|forte|volume) | no (maximo|talo) ") or p.acao("aumentar"):
        return 1
    return (1 if p.re(r" alt[ao] ") else -1 if p.re(r" baix[ao] ") else 0) if p.acao("deixar", "por") else 0


def _musica(p: Pedido) -> dict | None:
    d = _direcao_som(p)
    if not (p.tem("musica") or p.ant and p.ant.tema == "musica" and not p.fortes() - {"volume"}
            and d) or p.tem("legenda", "titulo"):
        return None
    ctx = p.ctx
    ms = ctx["projeto"].get("musicas") or []
    ligadas = [m for m in ms if m.get("ligado", True)]
    falando = p.em() == "fala" and not p.ponto["ancora"]["texto"]      # "quando eu falo" = enquanto a pessoa fala
    if falando:
        p.ponto = None

    def qual(perg):
        return R("completar", pergunta=perg, guardado="bota a música …", botoes=[_bt("musica", "Escolher uma música")])
    if (p.tira or p.acao("mutar") or p.re(r" off ")) and not d:
        if not ligadas:
            return R("info", "Este vídeo não tem música.")
        if p.faixas or p.isso or p.ponto:
            return _musica_sem_pedaco(p, ligadas)
        feitas = [{"op": "musica.apagar", "id": m["id"]} for m in ligadas]
        return R("aplicado", "Tirei a música.", ops=feitas) if len(feitas) <= MAX_ITENS else R("confirmar",
                                                                      f"Tirar as {len(feitas)} músicas?", ops=feitas)
    if d and not (p.acao("por") and (not ligadas or p.re(r" (uma|outra) (\w+ )?musica "))):
        if not ligadas:
            return R("nao_achei", "O vídeo ainda não tem música.", botoes=[_bt("musica", "Escolher uma música")])
        feitas = [{"op": "musica.mudar", "id": m["id"], **c} for m, c in ((m, _nivel(m, d, p)) for m in ligadas) if c]
        if not feitas:
            return R("info", "A música já está no máximo." if d > 0
                     else "A música já está no mínimo. Se quiser, posso tirar.")
        if p.faixas or p.isso or p.ponto or p.video or p.fracos or re.search(
                r" n[oa] (meio|metade|parte|trecho|pedaco|refrao|segund[oa]|terceir[oa]) ", p.tudo):
            return R("confirmar", f"O volume da música muda no vídeo todo, não só ali. Deixo mais "
                     f"{'alta' if d > 0 else 'baixa'} em tudo?", ops=feitas)
        return R("aplicado",
                 f"Música mais {'alta' if d > 0 else 'baixa'}." + (" Ela já abaixa sozinha quando alguém fala."
                                                                   if falando else ""), ops=feitas)
    if p.re(r" (outra|muda|troca|trocar|mudar|troque) (a |de |essa )?musica |musica diferente"):
        return qual("Qual música você quer no lugar?")
    if ligadas and p.todo and not p.resto():
        return R("aplicado", "Música no vídeo todo.", ops=[{"op": "musica.mudar", "id": ligadas[0]["id"],
                                                            "inteiro": True}])
    if ligadas and not p.resto("comeca", "comecar", "comeco", "fim", "final") and (p.faixas or p.video
                                                                      or p.em() in ("inicio", "fim", "tempo", "fala",
                                                                                      "cena")):
        so = re.search(r" (so|somente|apenas) ", p.tudo)
        # "põe uma musiquinha no terceiro vídeo": soma, não troca
        if p.verbo == "por" and not so and not p.re(r" comec"):
            return qual("Qual música eu ponho ali? As outras ficam onde estão.")
        return _musica_no_pedaco(p, ligadas)
    desligadas = [m for m in ms if not m.get("ligado", True)]
    if desligadas and p.acao("devolver", "por"):
        return R("aplicado", "A música voltou.", ops=[{"op": "item.ligar", "id": m["id"], "ligado": True}
                                                      for m in desligadas])
    if p.acao("por", "deixar", "devolver", "escrever") or not p.acoes:
        return qual("Qual música? Posso abrir a busca para você ouvir e escolher.")
    return None


def _nivel(m: dict, d: int, p: Pedido) -> dict:
    """Próximo degrau do volume: baixo, médio, alto; passando deles, o ajuste fino. {} = já está no limite."""
    k, aj = _NIVEIS.index(m.get("volume")) if m.get("volume") in _NIVEIS else 1, int(m.get("ajuste") or 0)
    if aj and (aj > 0) != (d > 0):
        return {"ajuste": 0}
    if 0 <= k + d <= 2:
        return {"volume": _NIVEIS[min(2, max(0, k + d * (2 if p.P & {"bem", "muito", "bastante", "maximo", "minimo",
                                                                     "talo"} and not _reclama(p) else 1)))]}
    prox = next((x for x in ([40, 100] if d > 0 else [-25, -50]) if abs(x) > abs(aj)), None)
    return {"ajuste": prox} if prox is not None else {}


def _musica_no_pedaco(p: Pedido, ms: list) -> dict:
    """"música só no fim", "música de 1:10 a 2:00": muda onde a música toca."""
    ctx, tot, do_video = p.ctx, A.total(p.ctx), None
    if p.faixas:
        est, a, b = _intervalo(p.faixas[0], ctx)
        if a is None:
            return _sem_momento(est, p)
    elif p.video:
        est, a, b, do_video = _onde(p)[0]
    else:
        est, occ = _momentos(p.ponto, ctx)
        if not occ:
            return _sem_momento(est, p)
        a, b = {"inicio": (0.0, min(20.0, tot)), "fim": (max(0.0, tot - 20.0), tot)}.get(p.em()) or (occ[0]["final"],
                                                                      tot)
        est = "ok" if est == "ok" and p.em() in ("tempo", "fala") else "duvida"
    ped = do_video or A.faixa(ctx, a, b)
    if not ped:
        return _sem_momento("fora", p)
    x, u = ped[0], ped[-1]
    campos = {"video": x["video"], "inicio": x["inicio"], "fim": u["fim"], "inteiro": False,
              **({"video_fim": u["video"]} if u["video"] != x["video"] else {})}
    return R("confirmar" if est == "duvida" else "aplicado",
             f"Música só de {mmss(a)} a {mmss(b)}" + ("?" if est == "duvida" else "."),
             ops=[{"op": "musica.mudar", "id": ms[0]["id"], **campos}])


def _musica_sem_pedaco(p: Pedido, ms: list) -> dict:
    """"tira a música dessa parte": encurta a música ou parte em duas."""
    if any(m.get("inteiro") or m.get("video_fim") not in (None, m.get("video")) for m in ms):
        return R("nao_da",
                 "Essa música toca em mais de um vídeo. Diga onde ela deve tocar, por exemplo: música de 1:00 a 2:00.")
    ctx, onde = p.ctx, _onde(p) if p.faixas or not p.ponto else []
    if not onde and p.ponto:
        est, occ = _momentos(p.ponto, ctx)
        if not occ:
            return _sem_momento(est, p)

        def pedaco(o):
            d = _desviar(o, p.ponto, ctx, 5.0)
            return (A.frase_em(ctx, d["video"], d["inicio"]) if p.em() in ("fala", "agulha", "cena")
                    else None) or A.janela(ctx, d["video"], d["inicio"], p.dura or 5.0)
        if est == "varias":
            return _escolha(p.ponto, occ, lambda o: _fatiar_musica(ms, pedaco(o)))
        o = pedaco(occ[0])
        t = A.para_final(ctx, o["video"], o["inicio"]) or 0.0
        onde = [("duvida", t, t + o["fim"] - o["inicio"], [o])]
    if not onde or _ruim(onde):
        return _sem_momento(_ruim(onde) or "fora", p)
    feitas = _fatiar_musica(ms, onde[0][3][0])
    if not feitas:
        return R("info", "Nessa parte não toca música.")
    duv = bool(p.isso) or onde[0][0] == "duvida"
    return R("confirmar" if duv else "aplicado", f"Sem música de {mmss(onde[0][1])} a {mmss(onde[0][2])}" + ("?" if duv
                                                                      else "."), ops=feitas)


def _fatiar_musica(ms: list, x: dict) -> list:
    """Operações que tiram a música só do pedaço `x`."""
    feitas = []
    for m in ms:
        a, b, c = float(m.get("inicio") or 0), float(m.get("fim") or 0), float(m.get("comeco") or 0)
        if m.get("video") != x["video"] or x["fim"] <= a or x["inicio"] >= b:
            continue
        depois = {"inicio": x["fim"], "comeco": round(c + x["fim"] - a, 2)}
        if x["inicio"] <= a + 0.1 and x["fim"] >= b - 0.1:
            feitas.append({"op": "musica.apagar", "id": m["id"]})
        elif x["inicio"] <= a + 0.1:
            feitas.append({"op": "musica.mudar", "id": m["id"], **depois})
        else:
            feitas.append({"op": "musica.mudar", "id": m["id"], "fim": x["inicio"]})
            if x["fim"] < b - 0.1:
                feitas.append({"op": "musica.inserir", "faixa": m.get("faixa"), "nome": m.get("nome") or "",
                               "video": x["video"], "fim": b, **depois,
                               "volume": m.get("volume") or "medio", "ajuste": m.get("ajuste") or 0})
    return feitas


def _volume(p: Pedido) -> dict | None:
    """Som do próprio vídeo: mudo num pedaço, minha voz mais alta."""
    ctx, d, som = p.ctx, _direcao_som(p), p.tem("som", "voz", "volume")
    volta = p.acao("devolver") and som
    mudo = not volta and (p.acao("mutar") or p.re(r" mudo ") or som and p.tira)
    if p.reacao or p.tem("musica", "legenda", "meme", "emoji") or not (mudo or volta or d
                                                                      and (som or p.video and _reclama(p)
                                                                      or p.re(r" (ouvir|escutar|ouvindo|escutando) "))):
        return None
    if p.tem("som") and not mudo and not volta and _candidatos(p)[0] and not p.tem("volume",
                                                                      "voz") and not p.re(
            r" (som|audio) (do|da|de|meu|original) "):
        return None
    db = -60 if mudo else 0 if volta else d * (3 if p.P & V.POUCO else 9 if p.P & {"bem", "muito", "bastante"}
                                               and not _reclama(p) else 6)
    x = A.item(ctx, ctx.get("ultimo"))
    if d and x and x["tipo"] == "midia" and re.search(r" (del[ea]|del[ea]s) ", p.tudo) and not p.tem("voz"):
        # "sobe o volume dele": da risada
        return _mudar_item(p.outro("deixa ele mais " + ("alto" if d > 0 else "baixo")))
    oque = "Sem som" if mudo else "Som de volta" if volta else ("Voz" if p.tem("voz") else "Som") + (" mais alt"
                                                                      if d > 0 else " mais baix") + ("a"
                                                                      if p.tem("voz") else "o")

    def fazer(o):
        o = o if o["fim"] - o["inicio"] > 0.01 else {**o, **A.janela(ctx, o["video"], o["inicio"], p.dura or 3.0)}
        return [{"op": "volume.definir", "video": o["video"], "inicio": o["inicio"], "fim": o["fim"], "ganho_db": db}]
    tipo_dito = mudo and not any(t.k == "aspas" for t in p.t) and re.search(
        r" (o|a|os|as|meu|minha|seu|esse|essa) "
        r"(numero|telefone|endereco|preco|valor|nome|cpf|placa|senha)\b", " " + " ".join(
            t.n for t in p.t if t.k == "pal") + " ") if p.em() in ("fala", "cena") else None
    if tipo_dito:                                          # "muta quando falo o número": não é a palavra "número"
        x = {"numero": "número", "endereco": "endereço", "preco": "preço"}.get(tipo_dito.group(2), tipo_dito.group(2))
        return R("completar", pergunta=f"Qual {x}? Escreva como foi falado, ou pare ali e diga \"aqui\".",
                 guardado="tira o som quando eu falar …", botoes=[_bt("aqui", "Usar onde o vídeo está parado")])
    if p.em() == "agulha" and not (p.faixas or p.dura):
        p.ponto, p.isso = None, p.isso or {"tipo": "isso"}
    if p.ponto and not p.faixas:
        est, occ = _momentos(p.ponto, ctx)
        if not occ:
            return _sem_momento(est, p)
        if est == "varias":
            return _escolha(p.ponto, occ, fazer)
        lugar = f"nas {len(occ)} vezes de {_q(p.ponto['ancora']['texto'])}" if est == "todas" and len(
            occ) > 1 else f"em {mmss(occ[0]['final'])}"
        return R("confirmar" if est == "duvida" or len(occ) > MAX_TODAS else "aplicado", f"{oque} {lugar}.",
                 ops=[x for o in occ for x in fazer(o)])
    onde = _onde(p)
    if _ruim(onde):
        return _sem_momento(_ruim(onde), p)
    if onde and not p.todo:
        duv = p.video and mudo or any(x[0] == "duvida" for x in onde)
        return R("confirmar" if duv else "aplicado", f"{oque} de {mmss(onde[0][1])} a {mmss(onde[0][2])}" + ("?" if duv
                                                                      else "."),
                 ops=[y for o in onde for x in o[3] for y in fazer(x)])
    dito = p.resto("som", "audio")
    if mudo and dito and A.ditas(ctx, dito):               # "muta o interfone": onde alguém fala do interfone
        occ = A.ditas(ctx, dito)

        def frase(o):
            return fazer(A.frase_em(ctx, o["video"], o["inicio"]) or o)
        if len(occ) > 1:
            return _escolha({"ancora": {"em": "fala", "texto": dito}}, occ, frase)
        return R("confirmar", f"Tirar o som na frase de {mmss(occ[0]['final'])}, onde dizem {_q(dito)}?",
                 ops=frase(occ[0]))
    if mudo and not p.todo and not (p.tem("video", "voz") or p.re(r" todo | (som|audio) (original|ambiente)")):
        return R("completar", pergunta="Tirar o som de qual parte? Diga o tempo ou \"o "
                                       "vídeo todo\".", guardado=p.guarda)
    return R("confirmar", f"{oque} no vídeo todo?", ops=[y for x in A.faixa(ctx, 0.0, A.total(ctx)) for y in fazer(x)])


def _pausas(p: Pedido) -> dict | None:
    if p.re(r" (muita|tanta|cada) pausa ") and not p.acoes[1:] and not p.tem_quando:
        return _pausas(p.outro("as pausas"))               # "tem muita pausa": não é para pausar a imagem
    parado = re.search(r" (parte|momento|pedaco|hora)s? (\w+ )?(parad|sem (fala|ninguem|voz)|quiet|calad|mud|em "
                       r"silencio|vazi)| ninguem (fala|falando|ta falando) | nao (fala|falo) nada |buraco|"
                  r" (fico|fica|ficar|fiquei|to|tou) (quieto|calad|parad|sem falar|em silencio)|espacos? "
                  r"(vazio|sem)|jump ?cut| (fico|ficar) enrolad", p.S if p.em() == "fala"
                       and len(p.ponto["ancora"]["texto"].split()) > 1 else p.tudo)
    if not (p.tem("pausa") or parado) or p.video and p.acao("acelerar") or p.tem("musica") or p.reacao or p.tem("som",
                                                                      "texto",
                                                                      "titulo") or _qual_efeito(p) not in (None,
                                                                      "velocidade", "congelar"):
        return None
    # "tira os é e as pausa": as duas coisas numa pergunta só
    if p.P & _MULETAS - {"tipo"} and p.tira and p.tem("pausa"):
        r = _riscar(Pedido([x for x in p.t if x.c not in ("pausa", "pausas")], [], p.ctx, p.frase, p.bruta))
        jeitos = [{"op": "pausas.definir", "jeito": "acelerar", "velocidade": 3.0},
                  {"op": "pausas.definir", "jeito": "cortar"}]
        riscos = (r["ops"] if r and r["tipo"] in ("confirmar", "aplicado") else [])
        t = f"Tiro {len(riscos)} \"é\" e " if riscos else "Não ouvi essas palavrinhas. "
        return R("escolher", pergunta=t + ("o que faço com as pausas?" if riscos else "O que faço com as pausas?"),
                 opcoes=[
            {"id": f"o{n}", "rotulo": x, "ops": riscos + [j]} for n,
                         (x, j) in enumerate(zip(("Acelerar as pausas", "Cortar as pausas"), jeitos), 1)])
    if parado and p.em() in ("cena", "fala"):
        p.ponto = None
    ctx, v = p.ctx, _vezes(p)
    tira = p.acao("tirar", "cortar", "diminuir") if parado or p.acoes else p.tira
    tira = tira or p.re(r" jump ?cut")
    ac = p.acao("acelerar") or p.re(r" (rapid[ao]s?|acelerad[ao]s?|voando|correndo|ligeiro) ") or bool(v)
    manter = not tira and not ac and p.acao("manter", "devolver",
                                            "deixar") or p.re(r" nao (\w+ )?(tira|corta|mexe|acelera)")
    campos = {"minimo_s": min(10.0,
                              max(0.3, p.dura))} if p.dura and re.search(r"mais de|maior(es)? que|acima de|pass\w+ de",
                                                                      p.tudo) else {}
    if (p.isso or p.em() in ("agulha", "tempo")
        or p.re(r" (essa|esse|dessa|nessa|desse) (pausa|silencio) ")) and not p.sempre:
        return _uma_pausa(p, "manter" if manter else "acelerar" if ac else "cortar")
    acelerar = {"op": "pausas.definir", "jeito": "acelerar", "velocidade": min(8.0, max(1.5, v or 3.0)), **campos}
    cortar = {"op": "pausas.definir", "jeito": "cortar", **campos}
    if manter:
        return R("aplicado", "As pausas ficam como estão no vídeo.", ops=[{"op": "pausas.definir", "jeito": "manter"}])
    if ac and not tira:
        return R("aplicado", f"As pausas passam em {_num(acelerar['velocidade'])}x" + (" (o máximo)." if v and v > 8
                                                                      else "."), ops=[acelerar])
    vaos = [float(b[0]) - float(a[1]) for f in (ctx.get("falas") or {}).values() for a,
            b in zip(f.get("palavras") or [], (f.get("palavras") or [])[1:])]
    vaos = [x for x in vaos if x >= campos.get("minimo_s", 0.7)]
    quanto = f"São {len(vaos)} pausas. " if vaos else ""
    if p.acoes and p.acoes[0][1] == "cortar" and not p.P & _MULETAS:
        return R("confirmar", f"{quanto}Cortar todas?", ops=[cortar])
    return R("escolher", pergunta=f"{quanto}O que eu faço com elas?", opcoes=[
        {"id": "o1", "rotulo": "Acelerar as pausas", "ops": [acelerar]}, {"id": "o2", "rotulo": "Cortar as pausas",
                                                                      "ops": [cortar]}])


def _silencios(p: Pedido) -> dict | None:
    """"não corta os silêncios": manter as pausas é um pedido de verdade, não um "deixa quieto"."""
    if "nao" in p.P and p.tem("pausa") and not p.video and p.acao("cortar", "tirar", "acelerar", "deixar",
                                                                  "por") and not p.tem_quando:
        return R("aplicado", "As pausas ficam como estão no vídeo.", ops=[{"op": "pausas.definir", "jeito": "manter"}])
    return None


def _uma_pausa(p: Pedido, jeito: str) -> dict:
    """A pausa onde a agulha (ou o tempo dito) está."""
    ctx = p.ctx
    est, occ = _momentos(p.ponto if p.em() == "tempo" else {"ancora": {"em": "agulha"}}, ctx)
    if not occ:
        return _sem_momento(est, p)
    v, s = occ[0]["video"], occ[0]["inicio"]
    ws = (ctx["falas"].get(v) or {}).get("palavras") or []
    ini = max((float(w[1]) for w in ws if float(w[1]) <= s + 0.3), default=0.0)
    fim = min((float(w[0]) for w in ws if float(w[0]) >= max(s - 0.3, ini)), default=None)
    if fim is None or fim - ini < 0.3:
        return R("nao_achei", "Não tem pausa nesse ponto. Pare o vídeo em cima dela e peça de novo.")
    t = {"manter": "Essa pausa fica como está.", "acelerar": "Essa pausa passa rápido.",
         "cortar": f"Tirar a pausa de {_seg(fim - ini)} em {mmss(occ[0]['final'])}?"}[jeito]
    return R("confirmar" if jeito == "cortar" else "aplicado", t,
             ops=[{"op": "pausa.mudar", "video": v, "inicio": round(ini, 3), "fim": round(fim, 3), "jeito": jeito}])


# ------------------------------------------------------------------ cortar, devolver, dividir, copiar, riscar
def _soma(ops: list) -> float:
    return sum(float(o["fim"]) - float(o["inicio"]) for o in ops if o["op"] in ("trecho.cortar", "fala.riscar"))


def _corte(x: dict) -> dict:
    return {"op": "trecho.cortar", "video": x["video"], "inicio": x["inicio"], "fim": x["fim"]}


def _apagar_tudo() -> dict:
    return R("completar",
             pergunta="Apagar o quê: o que você já pediu ou o projeto inteiro? Os seus vídeos nunca são apagados.",
             guardado="apaga …",
             botoes=[_bt("limpar_pedidos", "O que eu pedi"), _bt("apagar_projeto", "O projeto")])


def _so_o_pedaco(p: Pedido) -> dict | None:
    """"deixa só de 1:10 a 2:00": corta todo o resto (sempre pergunta)."""
    if len(p.faixas) != 1 or not (p.re(r" (so|somente|apenas) ") and p.verbo in ("deixar", "manter", "por", "")
                                  or p.acao("manter")) or p.fortes() - {"video", "corte"}:
        return None
    est, a, b = _intervalo(p.faixas[0], p.ctx)
    if a is None:
        return _sem_momento(est, p)
    ops = [_corte(x) for ini, fim in ((0.0, a), (b, A.total(p.ctx))) for x in A.faixa(p.ctx, ini, fim)]
    return R("confirmar", f"Deixar só de {mmss(a)} a {mmss(b)} e cortar o resto?", ops=ops) if ops else R("info",
                                                                      "O vídeo já é só esse pedaço.")


def _cortar(p: Pedido) -> dict | None:
    r = _so_o_pedaco(p)
    if r:
        return r
    if p.tira and p.t[-1].c == "ate" and p.em() in ("tempo", "inicio", "origem", "agulha"):
        return R("completar", pergunta="Cortar até onde? Diga o tempo ou uma fala.", guardado=p.guarda)
    if not p.tira or p.fortes() - {"video", "corte", "hora", "numero", "palavra", "texto", "projeto", "dinheiro",
                                   "arroba"}:
        return None
    onde = _onde(p) if p.faixas or not p.ponto else []
    if p.todo and not p.faixas and not re.search(r" (palavra|frase) ", p.tudo):
        return _apagar_tudo()
    if p.faixas or p.video and not p.ponto:
        if _ruim(onde):
            return _sem_momento(_ruim(onde), p)
        ops = [_corte(x) for o in onde for x in o[3]]
        if not ops:
            return _sem_momento("fora", p)
        s, onde_t = _soma(ops), " e ".join(f"de {mmss(a)} a {mmss(b)}" for _e, a, b, _p in onde)
        if s > LIMITE_CORTE or p.video and not p.faixas or any(x[0] == "duvida" for x in onde):
            return R("confirmar", f"Cortar {onde_t} ({_seg(s)})?", ops=ops)
        return R("aplicado", f"Cortei {onde_t}.", ops=ops)
    riscar = _riscar(p)
    if riscar:
        return riscar
    if p.em() in ("fala", "cena"):
        return _cortar_fala(p)
    if p.em() in ("inicio", "fim"):
        ini = p.em() == "inicio"
        if p.dura:
            p.faixas = [A.Leitor._pedaco_de("ini" if ini else "fim", p.dura)]
            return _cortar(p)
        return R("completar", pergunta="Tirar do começo até onde?" if ini else "Tirar de onde até o fim?",
                 guardado="tira do começo até …" if ini else "tira de … até o fim")
    if p.isso and onde:
        x = onde[0][3][0]
        t = _q(x["texto"]) if x.get("texto") else f"de {mmss(onde[0][1])} a {mmss(onde[0][2])}"
        return R("confirmar", f"Cortar {t} ({_seg(x['fim'] - x['inicio'])})?", ops=[_corte(x)])
    if p.ponto and not p.resto():
        return _cortar_aqui(p)
    if p.re(r" (tudo|video|projeto) ") and not p.resto():
        return _apagar_tudo()
    if p.w and p.w[-1] in ("do", "da", "de", "que", "onde", "no", "na"):
        return R("completar", pergunta="Tirar qual parte? Diga o que é falado ali, ou os tempos.", guardado=p.guarda +
                 " …")
    if p.re(r" (hesita\w+|vicios?|muletas?|cacoetes?) "):
        return R("completar", pergunta="Quais palavras eu tiro da fala? Por exemplo: né, tipo ou então.",
                 guardado="tira a palavra …")
    if p.resto():
        return R("completar", pergunta=f"Não achei {_q(p.resto())} na fala. De onde até onde eu corto? Diga os tempos.",
                 guardado="corta de …")
    x = A.item(p.ctx, p.ctx.get("ultimo"))
    if x and p.verbo == "tirar" and len(p.w) == 1:         # só "tira", logo depois de pôr uma coisa
        return R("confirmar", f"Tirar {_nome_item(x)} de {_final_item(p.ctx, x)}?", ops=[
            {"op": "item.apagar", "id": x["id"]}])
    return R("completar", pergunta="Cortar de onde até onde?", guardado="corta de …")


def _cortar_aqui(p: Pedido) -> dict:
    """"corta aqui": tirar a frase daquele ponto ou só dividir? Mostra os dois."""
    ctx = p.ctx
    est, occ = _momentos(p.ponto, ctx)
    if not occ:
        return _sem_momento(est, p)
    o = _desviar(occ[0], p.ponto, ctx, 0.0)
    if p.dura:
        return R("confirmar", f"Cortar {_seg(p.dura)} a partir de {mmss(o['final'])}?",
                 ops=[_corte(A.janela(ctx, o["video"], o["inicio"], p.dura))])
    f = A.frase_em(ctx, o["video"], o["inicio"])
    j = f or A.janela(ctx, o["video"], o["inicio"], A.ISSO_S)
    ops = [_opcao(1, {**o, **j}, [_corte(j)], rotulo=f"Tirar {_q(f['texto']) if f else 'os próximos 3 segundos'}")]
    d = _op_dividir(ctx, o)
    return R("escolher", pergunta=f"O que eu corto em {mmss(o['final'])}?",
             opcoes=ops + ([_opcao(2, o, [d], rotulo="Só dividir o vídeo aqui")] if d else []))


def _cortar_fala(p: Pedido) -> dict:
    """"tira a parte que eu falo do posto": a frase em que aquilo é dito, sempre com confirmação."""
    ctx = p.ctx
    est, occ = _momentos(p.ponto, ctx)
    if not occ:
        return _sem_momento(est, p)
    a = p.ponto["ancora"]
    if a["em"] == "fala" and a.get("ocorrencia") == "todas" and len(a["texto"].split()) < 3 and not re.search(
            r" (vez|vezes|parte|partes|frase|frases|fal\w+|lugar|momento)s? ", p.tudo):       # "tira todos os né"
        return R("confirmar", f"Tirar {_vezes_que(occ)} aparece {_q(a['texto'])}?", ops=[
            {"op": "fala.riscar", "video": o["video"], "inicio": o["inicio"], "fim": o["fim"], "texto": o["achado"]}
            for o in occ])

    def fazer(o):
        return [_corte(A.frase_em(ctx, o["video"], o["inicio"]) or o)]
    if est == "varias":
        return _escolha(p.ponto, occ, fazer)
    ops = [x for o in occ for x in fazer(o)]
    if len(occ) > 1:
        return R("confirmar", f"Cortar as {len(occ)} frases em que aparece {_q(p.ponto['ancora']['texto'])}?", ops=ops)
    f = A.frase_em(ctx, occ[0]["video"], occ[0]["inicio"]) or {}
    return R("confirmar", f"Cortar {_q(f.get('texto') or occ[0]['achado'])} em {mmss(occ[0]['final'])}?", ops=ops)


def _vazia(c: str) -> bool:
    return c in V.ENCHE - {"bora", "mano", "fala", "tipo", "po", "opa", "ne", "eh", "hum", "ah"} or c in (
        "todos", "todas", "cada", "palavra", "palavras", "frase", "sempre", "sem", "corte", "parte", "pedaco",
                                                                      "trecho", "cena")


def _vezes_que(occ: list) -> str:
    return "a vez em que" if len(occ) == 1 else f"as {len(occ)} vezes em que"


def _riscar(p: Pedido) -> dict | None:
    """Tira só a palavra ou a frase dita: "tira a palavra tipo", "risca o caraca", "tira os né"."""
    if not (p.tira or p.acao("riscar")) or p.faixas or p.fortes() - {"palavra", "texto", "dinheiro", "numero", "hora",
                                                                     "corte", "video"}:
        return None
    ctx, t = p.ctx, p.t
    asp = next((t[k] for k in p.ks if t[k].k == "aspas"), None)
    ks = [k for k in p.ks if t[k].k in ("pal", "num", "grana") and k not in [x for x, _a in p.acoes[:1]]]
    muleta = [k for k in ks if t[k].c in _MULETAS - {"tipo"} or t[k].c == "tipo" and p.re(r" (os|o|palavra) tipo ")]
    todas = p.sempre or p.re(r" (todos|todas|cada|os) ")
    while ks and _vazia(t[ks[0]].c):
        ks = ks[1:]
    while len(ks) > 1 and t[ks[-1]].c in V.ENCHE | {"video", "legenda", "fala"} - _MULETAS:
        ks = ks[:-1]
    if p.em() == "fala" and p.ponto["ancora"]["texto"] and re.search(r" (palavra|frase) ", p.tudo) and not asp:
        falas = [p.ponto["ancora"]["texto"]]
    elif muleta and not asp:
        falas = ["é" if t[k].c == "eh" else t[k].orig for k in muleta]
    elif asp or ks:
        falas = [asp.orig if asp else " ".join(t[k].orig for k in ks)]
    elif p.em() == "fala" and p.ponto["ancora"]["texto"] and re.search(r" (palavra|frase) ", p.tudo):
        falas = [p.ponto["ancora"]["texto"]]
    else:
        return None
    todas_asp = [t[k].orig for k in p.ks if t[k].k == "aspas"]
    if len(todas_asp) > 1:                                 # 'tira o "né" e o "tipo"'
        falas, todas = todas_asp, True
    claro = asp is not None or bool(muleta) or bool(re.search(r" (palavra|frase) ",
                                                              p.tudo)) or bool(p.acoes) and p.acoes[0][1] == "riscar"
    occ = [o for fala in falas for o in A.ditas(ctx, fala) if len(V.norma(fala)) > 5
           or V.norma(o["achado"]) == V.norma(fala)]
    # o "é" de enrolação não pode levar junto o "e" que liga as frases
    if muleta and not asp:
        occ = [o for o in occ if o["achado"].lower().strip(" .,;!?…") not in ("e", "a")]
    fala = falas[0]
    if not occ:
        if not claro:
            return None
        if A.ouvindo(ctx):
            return R("esperando", f"Ainda estou ouvindo o vídeo. Quando aparecer {_q(fala)}, eu mostro.",
                     guardado=p.guarda)
        return R("nao_achei", f"{_q(fala)} só aparece num pedaço que você já tirou do vídeo." if A.ditas(
            ctx, fala, cortadas=True) else f"Não ouvi {_q(fala)} neste vídeo.")

    def fazer(o):
        return [{"op": "fala.riscar", "video": o["video"], "inicio": o["inicio"], "fim": o["fim"],
                 "texto": o["achado"]}]
    if p.em() == "agulha" and len(occ) > 1:
        a = A.agulha(ctx)
        occ = [o for o in occ if o["video"] == a["video"] and abs(o["inicio"] - a["s"]) < 6][:1] or occ
    if len(occ) == 1 and len(falas) == 1:
        certo = claro and not A.ouvindo(ctx)
        return R("aplicado" if certo else "confirmar", ("Tirei " if certo
                                                        else "Tirar ") +
                 f"{_q(occ[0]['achado'])} da fala em {mmss(occ[0]['final'])}" +
                 ("." if certo else "?"), ops=fazer(occ[0]))
    if todas or muleta:
        quais = " ou ".join(_q(x) for x in dict.fromkeys(falas))
        return R("confirmar", f"Tirar {_vezes_que(occ)} aparece {quais}?",
                 ops=[x for o in occ for x in fazer(o)])
    return _escolha({"ancora": {"em": "fala", "texto": fala}}, occ, fazer)


def _buracos(ctx: dict) -> list:
    """O que já saiu do vídeo: [{"video","inicio","fim","id"?,"texto"?}] (com id = palavra riscada)."""
    pr, out = ctx["projeto"], []
    for v in pr.get("videos") or []:
        t = 0.0
        for x in sorted((x for x in pr.get("trechos") or [] if x["video"] == v["id"] and not x.get("copia")),
                        key=lambda x: x["inicio"]):
            if x["inicio"] > t + 0.1:
                out.append({"video": v["id"], "inicio": t, "fim": float(x["inicio"])})
            t = max(t, float(x["fim"]))
        if t < float(v["dur"]) - 0.1:
            out.append({"video": v["id"], "inicio": t, "fim": float(v["dur"])})
    return out + [{"video": r["video"], "inicio": float(r["inicio"]), "fim": float(r["fim"]), "id": r["id"],
                   "texto": r.get("texto") or ""}
                  for r in pr.get("riscos") or [] if r.get("ligado", True)]


def _devolver(p: Pedido) -> dict | None:
    if not p.acao("devolver") or p.fortes() - {"video", "corte", "palavra", "texto"}:
        return None
    ctx, bs = p.ctx, _buracos(p.ctx)
    if not (p.tem_quando or p.tem("corte", "palavra", "texto", "video") or p.resto()
            or p.re(r" (tudo|cortou|cortei|tirou|tirei|risquei|riscou|apaguei|apagou) ")):
        return None
    if p.tem("texto") and not p.tem("corte", "video", "palavra") and not p.tem_quando:
        return R("info", "Nenhum texto foi apagado agora há pouco, então não tem texto para voltar.")
    if not bs:
        return R("info", "Nada foi cortado ainda, então não tem o que voltar.")

    def fazer(b):
        return [{"op": "fala.devolver", "id": b["id"]}] if b.get("id") else [{"op": "trecho.devolver",
                                                                      "video": b["video"], "inicio": b["inicio"],
                                                                      "fim": b["fim"]}]

    def em(b):
        prox = next((x for x in A.relogio(ctx)["montagem"] if x["video"] == b["video"]
                     and x["ini"] >= b["fim"] - 0.01), None)
        return A.para_final(ctx, prox["video"], prox["ini"]) if prox else A.total(ctx)

    def feito(b, tipo="aplicado"):
        t = _q(b["texto"]) if b.get("texto") else f"o pedaço de {_seg(b['fim'] - b['inicio'])}"
        return R(tipo, f"{'Voltou' if tipo == 'aplicado' else 'Voltar'} {t} em {mmss(em(b))}" + ("."
                                                                      if tipo == "aplicado" else "?"), ops=fazer(b),
                 ir_para={"video": b["video"], "s": b["inicio"]})
    if p.ponto and re.search(r"\b(risquei|cortei|tirei|apaguei|removi|tinha "
                             r"(cortado|tirado|apagado|riscado))\b", V.norma_sp(
            p.ponto["ancora"].get("texto"))):
        p.ponto = None                                     # "a palavra que eu risquei": é da lista do que saiu
    fala = p.ponto["ancora"].get("texto") if p.ponto else p.resto("cortou", "cortei", "tirou", "tirei", "risquei",
                                                                  "riscou", "apaguei", "apagou", "riscado", "riscada",
                                                                  "cortado", "parte", "pedaco", "ultimo", "ultima")
    if fala:
        cort = A.ditas(ctx, fala, cortadas=True)
        bs2 = [b for b in bs if any(o["video"] == b["video"] and b["inicio"] - 0.1 <= o["inicio"] < b["fim"] + 0.1
                                    for o in cort)]
        if p.ponto and not bs2:
            return R("nao_achei", f"{_q(fala)} não está em nenhum pedaço que você tirou.")
        bs = bs2 or bs
    elif p.faixas or p.em() in ("tempo", "inicio", "fim"):
        a = p.faixas[0]["de"] if p.faixas else p.ponto["ancora"]
        f = a["t"] if a["em"] == "tempo" else 0.0 if a["em"] == "inicio" else A.total(ctx)
        return feito(min(bs, key=lambda b: min(abs(em(b) - f), abs(b["inicio"] - f))), "confirmar")
    if p.re(r" (risquei|riscou|riscad[ao]) "):
        bs = [b for b in bs if b.get("id")] or bs
    if p.re(r" (tudo|todos|todas) "):
        return R("confirmar" if len(bs) > MAX_ITENS else "aplicado", "Voltou tudo o que tinha saído.",
                 ops=[x for b in bs for x in fazer(b)])
    ult = next((o for ped in reversed(ctx["projeto"].get("pedidos") or []) if ped.get("estado") == "aplicado"
                for o in ped.get("ops") or []
                if o.get("op") in ("trecho.cortar", "fala.riscar")), None)
    if ult and len(bs) > 1:
        bs = [b for b in bs if b["video"] == ult.get("video")
              and abs(b["inicio"] - float(ult.get("inicio") or 0)) < 0.6] or bs
    if len(bs) == 1:
        return feito(bs[0])
    return _em_qual("Qual pedaço volta?", bs, lambda n, b: _opcao(
        n, {**b, "final": em(b)}, fazer(b),
        rotulo=f"{mmss(em(b))} · " + (_q(b["texto"]) if b.get("texto") else _seg(b["fim"] - b["inicio"]))))


def _op_dividir(ctx: dict, o: dict) -> dict | None:
    t = next((t for t in ctx["projeto"].get("trechos") or [] if t["video"] == o["video"]
              and t["inicio"] + 0.1 < o["inicio"] < t["fim"] - 0.1), None)
    return {"op": "trecho.dividir", "trecho": t["id"], "em": round(o["inicio"], 3)} if t else None


def _dividir(p: Pedido) -> dict | None:
    if not p.acao("dividir"):
        return None
    if p.re(r" (partes|videos|episodios|pedacos|varios|varias) ") or not p.ponto and p.re(r" em (\d+|duas|dois|tres|"
                                                                      r"quatro|cinco) "):
        return R("nao_da",
                 "Ainda não separo o projeto em vários vídeos. Posso dividir num ponto: pare ali e diga \"divide "
                 "aqui\".",
                 botoes=[_bt("duplicar", "Fazer uma cópia do projeto")])
    q = p.ponto or {"ancora": {"em": "agulha"}}
    est, occ = _momentos(q, p.ctx)
    if not occ:
        return _sem_momento(est, p)
    if est == "varias":
        return _escolha(q, occ, lambda o: [d for d in [_op_dividir(p.ctx, o)] if d], False)
    d = _op_dividir(p.ctx, occ[0])
    if not d:
        return R("info", "O vídeo já está dividido nesse ponto.")
    return R("aplicado" if est == "ok" else "confirmar", f"Dividi o vídeo em {mmss(occ[0]['final'])}.", ops=[d],
             ir_para={"video": occ[0]["video"], "s": occ[0]["inicio"]})


def _copiar_trecho(p: Pedido) -> dict | None:
    """"repete essa parte lá no começo": copia o pedaço para o começo ou para o fim."""
    ctx, pontos = p.ctx, [s["q"] for s in p.spans if s["q"]["tipo"] == "ponto"]
    dest = next((q["ancora"]["em"] for q in reversed(pontos) if q["ancora"]["em"] in ("inicio", "fim")), None)
    if not dest:
        return None
    outro = next((q for q in pontos if q["ancora"]["em"] in ("fala", "cena")), None)
    if outro and not (p.isso or p.faixas):
        est, occ = _momentos(outro, ctx)
        if not occ:
            return _sem_momento(est, p, outro["ancora"])
        onde = [("duvida", occ[0]["final"], None, [A.frase_em(ctx, occ[0]["video"], occ[0]["inicio"]) or occ[0]])]
    else:
        p.isso, p.ponto = p.isso or {"tipo": "isso"}, None
        onde = _onde(p)
        if not onde or _ruim(onde):
            return _sem_momento(_ruim(onde) or "fora", p)
    ts, duv = ctx["projeto"].get("trechos") or [], onde[0][0] == "duvida"
    ops = [{"op": "trecho.copiar", "video": x["video"], "inicio": x["inicio"], "fim": x["fim"], "antes_de": ts[0]["id"]
            if dest == "inicio" and ts else None}
           for x in onde[0][3]]
    return R("confirmar" if duv else "aplicado",
             f"O pedaço de {mmss(onde[0][1])} aparece também no {'começo' if dest == 'inicio' else 'fim'}" + ("?"
                                                                      if duv else "."), ops=ops)


_QUEM = r"(?:video|clipe|gopro|celular|camera)"


def _ordem(p: Pedido) -> dict | None:
    """"gopro antes do celular", "o segundo vídeo primeiro": muda a ordem dos vídeos."""
    ctx, vs, s = p.ctx, p.ctx["projeto"].get("videos") or [], p.tudo
    if len(vs) < 2 or p.fortes() - {"video"} or p.tira:
        return None
    ordem = A.ordem_dos_videos(ctx["projeto"])             # "o segundo" é o segundo de agora
    vs = sorted(vs, key=lambda v: ordem.index(v["id"]) if v["id"] in ordem else len(ordem))

    def quais(texto):
        toks = V.pedacos(texto)
        le = A.Leitor(toks, ctx)
        v = next((v for v in (le.video(k) for k in range(len(toks))) if v), None)
        if v:
            return [v[0]]
        padrao = r"(?i)g[hxop]\w*\d" if re.search(r"gopro|camera",
                                                  texto) else (
            r"(?i)(\d{8}|vid|img|pxl)[_-]?" if "celular" in texto else None)
        return [v["id"] for v in vs if padrao and re.match(padrao, v["nome"])]
    m = re.search(r"(.*?) (antes|depois) (?:do|da|de) (.+)", s)
    if m and re.search(_QUEM, m.group(1)):
        q, lado = quais(m.group(1)), m.group(2)
        alvo = quais(m.group(3)) or quais("video " + m.group(3))
    else:
        m = re.search(r"((?:\w+ )?" + _QUEM +
                      r"(?: \w+)?) (?:\w+ ){0,3}?(primeiro|comeco|inicio|ultimo|fim|final|frente) ", s)
        if not m or not p.acao("por", "deixar", "mover", "devolver") and p.acoes or m.group(1).split()[0] in ("comeco",
                                                                      "fim", "final", "inicio"):
            return None
        q, lado = quais(s[:m.start(2)]), "antes" if m.group(2) in ("primeiro", "comeco", "inicio",
                                                                   "frente") else "depois"
        alvo = [vs[0]["id"]] if lado == "antes" else [vs[-1]["id"]]
    alvo = [a for a in alvo if a not in q]
    if not q or not alvo:
        return None
    ts = ctx["projeto"]["trechos"]
    if lado == "antes":
        ref = next((t["id"] for t in ts if t["video"] in alvo), None)
    else:
        ult = max((k for k, t in enumerate(ts) if t["video"] in alvo), default=-1)
        ref = next((t["id"] for t in ts[ult + 1:] if t["video"] not in q), None)
    ops = [{"op": "trecho.mover", "trecho": t["id"], "antes_de": ref} for t in ts if t["video"] in q]
    nomes = [next(k for k, v in enumerate(vs, 1) if v["id"] == x[0]) for x in (q, alvo)]
    if ops and all(N.validar(o, ctx["projeto"])[1] for o in ops):
        return R("info", "Os vídeos já estão nessa ordem.")
    return R("aplicado", f"O vídeo {nomes[0]} agora vem {lado} do vídeo {nomes[1]}.", ops=ops) if ops else None


# ------------------------------------------------------------------ formato, nome e o que não dá
def _projeto(p: Pedido) -> dict | None:
    s = p.tudo
    emp = bool(re.search(r" (em pe|vertical|de pe|9:16|formato (de |do |pra "
                         r")?(tiktok|reels|shorts|celular|stor\w+)|(pra|pro|para) (o "
                         r")?(tiktok|reels|shorts|stor\w+)) ", s))
    deit = bool(re.search(r" (deitad[ao]|horizontal|16:9|widescreen|formato (de |do |pra )?youtube|(pra|pro|para) (o "
                          r")?youtube) ", s))
    if (emp or deit) and not p.fortes() - {"formato", "video", "projeto"} and not p.acao("publicar",
                                                                      "gerar") and not p.tira:
        f, nome = ("vertical", "em pé (9:16)") if emp else ("horizontal", "deitado (16:9)")
        if p.ctx["projeto"].get("formato") == f:
            return R("info", f"O vídeo já está {nome}.")
        return R("confirmar", f"Mudar o vídeo inteiro para {nome}?", ops=[{"op": "formato.definir", "formato": f}])
    if p.re(r" nome (do |da |desse |deste )?(projeto|video|edicao) | "
            r"(chama|renomeia|renomear|chamar|nomeia|renomeie) ") and not p.tem("texto", "titulo"):
        k = next((k for k in reversed(range(len(p.t))) if p.t[k].k == "pal"
                  and p.t[k].c in ("pra", "para", "de", "por", "como", "projeto", "video", "edicao")), None)
        nome = next((t.orig for t in p.t if t.k == "aspas"), "") or (p.bruta[p.t[k + 1].ini:p.t[-1].fim].strip(" .,")
                                                                     if k is not None and k + 1 < len(p.t) else "")
        if nome:
            return R("aplicado", f"O projeto agora se chama {_q(nome)}.",
                     ops=[{"op": "projeto.renomear", "nome": nome[:80]}])
        return R("completar", pergunta="Qual é o nome do projeto?", guardado="muda o nome do projeto para …")
    modo = "duplo" if p.re(r" tela dividida |dois rostos| (as duas|os dois) (\w+ )?(na tela|pessoas) |enquadramento "
                           r"duplo") else \
        "cinema" if p.re(r" (modo|faixas?|barras?|estilo) (de |do )?(cinema|pretas?) |cinematografic| sem cortar os "
                         r"lados ") else \
        "rosto" if p.re(r" (segue|seguir|siga|acompanha\w*|centraliza\w*|enquadra\w*|foca\w*) (\w+ "
                        r"){0,3}(rosto|cara|mim|eu) | (rosto|cara) (sempre )?no (centro|meio) ") else \
        "auto" if p.re(r" enquadramento (auto\w*|normal|padrao) ") else None
    if modo and not p.tem("zoom", "legenda", "texto") and not (modo == "rosto" and p.ponto):
        a, vs = A.agulha(p.ctx) or {}, [v["id"] for v in p.ctx["projeto"]["videos"]]
        vs = [p.video] if p.video else vs if p.todo or p.re(r" todos ") else [a.get("video") or vs[0]]
        nome = {"duplo": "com a tela dividida", "cinema": "inteira, com faixas", "rosto": "seguindo o rosto",
                "auto": "no automático"}[modo]
        onde = [x for o in _onde(p) for x in o[3]] if p.isso or p.faixas else []
        if onde:                                           # "centraliza meu rosto nesse pedaço": só ali
            return R("aplicado", f"Imagem {nome}, de {mmss(_onde(p)[0][1])} a {mmss(_onde(p)[-1][2])}.", ops=[
                {"op": "enquadramento.definir", "video": x["video"], "modo": modo, "inicio": x["inicio"], "fim": x[
                        "fim"]}
                for x in onde])
        return R("aplicado", f"Imagem {nome}.", ops=[{"op": "enquadramento.definir", "video": x, "modo": modo}
                                                     for x in vs])
    return None


_LINGUA = (r" (ingles|espanhol|frances|english|italiano|japones|chines|alemao|coreano) |traduz|traducao|outra "
           r"(lingua|idioma)|outro idioma|bilingue")
_LUZ = (r" (escur[ao]|brilho|contraste|saturacao|filtros?|preto e branco|nitidez|estabiliza\w*|colorid[ao]|cor do "
        r"video|exposicao|claridade|hdr|4k|clar[ao]|luz|iluminacao) ")


def _nao_da(p: Pedido) -> dict | None:
    texto = p.tem("legenda", "texto", "titulo")
    if p.re(_LINGUA) and not (p.acao("escrever") and p.resto()):
        return R("nao_da", "Ainda não traduzo a legenda. Posso escrever uma frase na tela na língua que você quiser.",
                 botoes=[_bt("texto", "Escrever na tela")])
    if p.re(r" (seta|setinha|flecha|circulo|bolinha|desenh\w+|quadrado em volta) "):
        return _seta(p) or R("nao_da", "Ainda não desenho seta nem círculo. Posso dar um zoom nesse ponto.",
                             botoes=[_bt("zoom", "Dar zoom aqui")])
    if p.tem("fundo") and not texto and not (p.ant and p.ant.tema == "legenda") and not p.tem("som", "musica",
                "voz") and not p.re(r" de fundo ") and (p.tira
                                                                      or p.acao("deixar", "borrar",
                                                                      "por")) or p.re(
            r"chroma|green ?screen| tela verde "):
        return R("nao_da", "Ainda não tiro nem troco o fundo. Posso dar um zoom para o fundo aparecer menos.",
                 botoes=[_bt("zoom", "Dar zoom aqui")])
    if not p.citado and (p.acao("clarear") or p.re(_LUZ)
        or p.re(r" melhora (a )?(imagem|qualidade) ")) and not texto and not p.tem("transicao", "dinheiro", "som",
                                                                      "musica"):
        return R("nao_da", "Ainda não mexo na luz nem na cor da imagem. Posso fazer zoom, texto, legenda e cortes.",
                 botoes=_pode_ia(p.ctx))
    if p.tem("borrao") and p.tem("rosto") and p.tira:
        return R("completar", pergunta="Toque no borrão que é para tirar.", botoes=[_bt("borrar", "Tocar no vídeo")])
    if p.acao("borrar") and not texto or p.tem("borrao") and p.tem("rosto") and not p.tira:
        return R("completar", pergunta="Toque no vídeo em cima do que é para borrar.", guardado=p.guarda,
                 botoes=[_bt("borrar", "Tocar no vídeo")])
    if p.re(r" (barulho|barulhos|ruido|chiado|vento|eco) ") and p.tira or p.re(r" (limpa|limpar|melhora|melhorar) (o "
                                                                      r"|a |meu |minha )?(som|audio|voz) "):
        return R("nao_da",
                 "O app já limpa a voz sozinho, mas não tira um barulho só. Posso tirar o som de uma parte: diga de "
                 "onde até onde.")
    if p.acao("juntar") or p.re(r" (video|projeto|vlog|parte|o) de (ontem|anteontem|semana|outro dia) "):
        return R("nao_da", "Não junto com outro projeto. Traga os vídeos de lá para este e eu ponho na ordem.",
                 botoes=[_bt("adicionar_video", "Trazer vídeo")])
    if p.re(r" (outr[oa]|mais um|mais uma) (\w+ )?igual ") and not A.item(p.ctx, p.ctx.get("ultimo")):
        return R("completar", pergunta="Outro igual a qual? Diga o que é: o zoom, o texto, o som.")
    if p.re(r" (outr[oa]|mais um|mais uma) (\w+ )?igual ") and p.ponto:
        x = A.item(p.ctx, p.ctx.get("ultimo"))
        est, occ = _momentos(p.ponto, p.ctx)
        if x and occ:
            return R("aplicado" if est == "ok" else "confirmar",
                     f"Copiei {_nome_item(x)} para {mmss(occ[0]['final'])}.", ops=[
                {"op": "item.copiar", "id": x["id"], "video": occ[0]["video"], "inicio": occ[0]["inicio"]}])
    if p.re(r" (igual|parecido|que nem|(no|do) estilo) ") and not texto and p.resto("igual", "parecido", "estilo",
                                                                      "nem"):
        return R("nao_da",
                 "Copiar o jeito de outro canal eu não faço sozinho. Diga o que você gosta nele: zoom, texto, música?",
                 botoes=_pode_ia(p.ctx))
    if p.re(r" voz (de|do) (robo|mulher|homem|crianca|google) | (muda\w*|afina|engrossa) (a )?(minha )?voz "):
        return R("nao_da", "Ainda não mudo a voz. Posso deixar a sua mais alta.",
                 botoes=[_bt("voz_alta", "Aumentar a minha voz")])
    if p.re(r" (capa|thumbnail|thumb|miniatura|hashtags?|descricao) "):
        return R("nao_da", "Capa, título do post e descrição aparecem depois que o vídeo é gerado.",
                 botoes=[_bt("gerar", "Gerar o vídeo")])
    return None


# o que o app sabidamente não faz, e o mais perto disso que ele faz
_NAO_FAZ = [(re.compile(x), y) for x, y in (
    (r" (keyframes?|quadros?[ -]?chaves?) ", "Não uso quadro-chave. Posso dar zoom, mudar a velocidade ou pôr uma "
                                             "transição."),
    (r" (cross ?fade|fade|fading|esmaec\w+|dissolv\w+) "
     r"|(som|musica|volume|audio|voz|baix\w+|aument\w+|sum\w+|some|acab\w+) (\w+ )"
     r"{0,3}(aos (poucos|pouquinhos?)|gradual\w*)",
     "Não faço aparecer nem sumir aos poucos. Posso pôr uma transição entre duas partes ou mudar o volume."),
    (r" (tira|tirar|abaixa|baixa|diminui|remove|limpa) (o |a )?(som|barulho|audio|ruido) d[aeo]s? "
     r"(jogo|motor|rua|vento|"
     r"batedeira|vizinho|cachorro|ventilador|chuva) ", "Não separo um som do outro. Posso tirar ou baixar o som "
                                                       "inteiro de "
     "uma parte: diga de onde até onde."),
    (r" (graficos?|tabelas?|planilhas?|cronometros?|barra de progresso) ",
     "Não monto gráfico, tabela nem cronômetro. Posso escrever os números na tela."),
    (r" (fps|quadros por segundo|hdr) ", "Não mudo os quadros por segundo. Posso acelerar ou deixar lento."),
    (r" (whats\w*|zap|email|telegram) ", "Não mando para outro aplicativo. Depois de gerar, o vídeo fica no seu PC."),
    (r" (earrape|rgb) |vine? ?boom nao", "Esse efeito eu não tenho. Posso pôr um som, um meme, tremida ou zoom."),
    (r" (gira|girar|gire|espelha|espelhar|inverte|inverter|roda|rodar) (\w+ "
     r"){0,2}(ele|ela|isso|video|imagem|texto|tela|"
     r"meme|foto) ", "Não giro nem espelho. Posso mudar o tamanho e o lugar."),
    (r"^(?!.*(grand|pequen|maior|menor|aument|diminu)).* "
     r"(fonte|negrito|italico|sublinhado) ", "Não mudo a fonte. Posso mudar a cor, o tamanho, o lugar e pôr em "
                                             "maiúscula."),
    (r" capitulos? ", "Não ponho capítulos no vídeo. Posso escrever um título em cada parte."),
    (r" (crie|criar|cria|faz|faca|gera|gere) (\w+ )?(um |uns "
     r")?(corte|cortes|short|shorts|reels?) ", "Vídeos curtos saem no modo Cortes "
     "do app. Aqui eu edito este vídeo inteiro."),
    (r" (eco|chiado|estourad[oa]|abafad[oa]|ruido) ", "O app já limpa a voz sozinho, mas não tira eco nem chiado "
                                                      "forte. Posso "
     "mudar o volume ou tirar o som de uma parte."),
    (r" molduras? ", "Não ponho moldura. Posso mudar o formato do vídeo ou pôr uma imagem por cima."),
    (r" (tira|tirar|apaga|apagar|remove|remover|some|limpa) (\w+ ){0,3}(reflexo|manchas?|sujeira|marca dagua|logo) ",
     "Não apago coisas de dentro da imagem. Posso cortar essa parte, dar um zoom ou borrar com um toque."),
    (r" (personage\w+|avatar|deepfake|3d) | desenho animado ", "Não crio personagem. Posso pôr um meme ou uma imagem."),
    (r" (narrador|dubl\w+) ", "Não crio outra voz. Você pode gravar a sua por cima do vídeo."),
    (r" (divid\w+ a tela|tela (dividida|partida)|lado a lado|picture in picture|pip) ",
     "Não mostro dois vídeos ao mesmo tempo. Posso pôr uma imagem por cima ou trocar de um para o outro."),
    (r" (estabiliz\w+|(balanco|tremor|tremida|tremedeira) d[ao] (camera|gopro|mao|celular|imagem)) ",
     "Não tiro o balanço da câmera. Posso cortar essa parte ou dar um zoom."),
    (r" (faz|faca|fazer) (parecer|de conta) | (barba|cabelo|roupa|camisa|camiseta|pele|espinhas?|rugas?|olheiras?|"
     r"maquiagem|dentes?) | me (coloca|bota|poe|poem|deixa) (num|numa|dentro|mais (magr|bonit|jove|fort|alt))",
     "Não mudo a sua aparência nem o lugar. Posso pôr texto, meme, zoom e música."),
    (r" legendas? .*( (duas|tres|varias) cores | cada (um|pessoa|passageir\w+) )",
     "A legenda tem uma cor para todo mundo. Posso mudar a cor dela ou a da palavra que está sendo falada."),
)]


def _impossivel(p: Pedido) -> dict | None:
    """O que o app não faz: responde na hora, com o mais parecido que ele faz."""
    if not p.grito and not p.tem("transicao") and not any(t.k == "aspas" for t in p.t):
        r = next((y for x, y in _NAO_FAZ if x.search(p.S)), None)
        if r:
            return R("nao_da", r)
    coisa = p.re(r" (homem|mulher|cara|moco|moca|pessoa|pessoas|gente|carro|poste|passageir[ao]|crianca|cachorro|ceu|"
                 r"objeto|sombra|reflexo|barulho de fundo) ")
    if p.tira and not p.faixas and coisa and (re.search(r" (passou|passando|apareceu|aparece|atras|do lado|da "
                                                        r"imagem|do fundo|no fundo) ", p.tudo)):
        return R("nao_da",
                 "Não consigo apagar uma pessoa ou coisa da imagem. Posso cortar essa parte ou borrar com um toque.",
                 botoes=[_bt("borrar", "Tocar no vídeo")])
    if p.re(r" (troca|trocar|muda) (o |a )?(ceu|fundo|cenario|rosto|cara) "):
        return R("nao_da", "Ainda não troco coisas da imagem. Posso pôr texto, meme, zoom e música.")
    return None


def _vago_certo(p: Pedido) -> dict | None:
    """"bota meme nos momentos certos": escolher o momento é trabalho de sugestão, não de adivinhação."""
    if p.re(r" ingredientes? ") and p.acoes and p.verbo in ("por", "escrever") and not p.grito:
        return R("completar",
                 pergunta="Um por um fica melhor. Por exemplo: quando eu falar farinha, escreve 1 KG DE FARINHA.",
                 guardado=None)
    if p.acao("por", "aproximar", "tremer") and not (p.tem_quando or p.grito) and re.search(
            r" (algum|alguns|algumas|uns|umas|varios|varias|n?as) (\w+ )?(\w+ "
            r")?(partes|momentos|horas|lugares|cenas) ", p.tudo):
        return R("completar", pergunta="Em quais momentos? Diga um de cada vez, ou eu sugiro alguns para você aprovar.",
                 guardado=p.guarda, botoes=[_bt("sugerir", "Sugerir pra mim")])
    if re.search(r" (momento|hora|parte|lugar)s? (\w+ "
                 r")?(cert[ao]s?|engracad[ao]s?|bo[am]s?|bons|legais|importantes?|ideal|ideais) | (onde|quando) (voce "
                 r")?(achar|precisar|combinar|der|quiser|couber|ficar bom) ",
                 p.tudo) and not p.isso:
        return R("completar", pergunta="Quais momentos? Posso sugerir alguns para você aprovar um por um.",
                 guardado=p.guarda,
                 botoes=[_bt("sugerir", "Sugerir pra mim")] + _pode_ia(p.ctx))
    return None


def _seta(p: Pedido) -> dict | None:
    """Seta e círculo só existem se o acervo tiver a animação."""
    try:
        achou = (p.ctx["buscar_acervo"]("seta" if p.re(r" (seta|setinha|flecha) ") else "circulo", "imagem")
                 or {}).get("opcoes") or []
    except Exception:  # noqa: BLE001
        return None
    x = next((o for o in achou if o.get("origem") == "animacao"), None)
    return _colocar(p, lambda o, e: [{"op": "midia.inserir", **o, "origem": x["origem"], "ref": x["ref"],
                                      "midia": x["midia"], "nome": x.get("nome") or "",
                                      "pos": _pos(p) or {"modo": "media"}, **e}], _q(x.get("nome") or "Seta"),
                    float(x.get("dur") or 2.0)) if x else None


def _vago(p: Pedido) -> dict | None:
    if p.objs == ["efeito"] and p.acao("por", "deixar") or p.w == ["efeito"]:
        return R("completar",
                 pergunta="Qual efeito? Zoom, tremida, câmera lenta, imagem congelada, replay ou transição.",
                 guardado="bota … " + p.so_quando())
    alvo, tot = p.total_s or p.dura, A.total(p.ctx)
    if not alvo and not p.fortes() - {"video", "projeto"} and (p.re(r" (long[ao]|comprid[ao]|enorme|grande) ")
                                                               and p.re(r" (ta|muito|ficou|menos) ") and (
            p.tem("video") or p.re(r" (encurta|diminui|reduz|longo|comprido) "))
                                                               or p.re(r" (encurta|encurtar|resume|resumir|"
                                                                      r"mais curto) ")) and not p.tem_quando and not (
            p.ctx.get("selecionado")):
        return R("completar",
                 pergunta=f"O vídeo tem {mmss(tot)}. O que sai? "
                 "Posso acelerar as pausas ou sugerir partes para você aprovar.",
                 guardado="corta de …",
                 botoes=[_bt("sugerir", "Sugerir pra mim"), _bt("pausas", "Acelerar as pausas")])
    if p.total_s or alvo and p.verbo in ("deixar", "diminuir", "") and not p.fortes() - {"video",
                                                                      "projeto"} and not p.resto("menos", "maximo",
                                                                      "caber"):
        if tot <= alvo:
            return R("info", f"O vídeo já está com {mmss(tot)}.")
        return R("completar",
                 pergunta=f"O vídeo tem {mmss(tot)}. Para chegar em {mmss(alvo)}, o que sai? "
                 "Posso sugerir partes para você aprovar.",
                 guardado="corta de …",
                 botoes=[_bt("sugerir", "Sugerir pra mim"), _bt("pausas", "Acelerar as pausas")])
    if not p.fortes() - {"video", "projeto", "corte"} and p.re(
            r" dinamic| mais "
            r"(animad|viral|profissional|legal|bonit|interessante|divertid|engracad|top|massa|chamativ|curt|bom)| "
            r"(melhora\w*|melhor|capricha|turbina|edita|arruma) |"
            r" (deixa|faz|fica) (\w+ "
            r"){0,3}(top|bom|foda|bonit[ao]|brabo|legal|massa|bala|insano|show|irado|viral|profissional|engracad[ao]|"
            r"divertid[ao]) | (um|uma) (tapa|trato|talento|up) "):
        return R("completar", pergunta="Por onde eu começo? Diga: pausas mais rápidas, zooms ou música.", guardado="…",
                 botoes=[
            _bt("pausas", "Acelerar as pausas"), _bt("sugerir", "Sugerir pra mim"),
                         _bt("musica", "Escolher uma música")] + _pode_ia(p.ctx))
    return None


# ------------------------------------------------------------------ não entendi
_SEM_GRACA = V.CONHECIDAS - V.COMUNS


def _exemplos(ctx: dict, n: int = 3, vez: int = 0) -> list:
    """Exemplos com palavras ditas no próprio vídeo; sem fala, com "aqui" e tempo."""
    boas: dict = {}
    for v, _f, ind in A._falas(ctx):
        for w in ind.ws:
            t = V.norma(w[2])
            if len(t) >= 5 and t.isalpha() and t not in _SEM_GRACA and t not in boas and len(ind.onde.get(t,
                                                                      [])) == 1 and \
                    not re.search(r"^(merd|porr|cara?lh|put|bost)|(ndo|mente|ram|ava)$", t) and A.para_final(ctx, v,
                                                                      float(w[0])) is not None:
                boas[t] = re.sub(r"[^\w-]", "", str(w[2])).lower()
            if len(boas) >= 40:
                break
    pega = list(boas.values())
    pega = pega[::max(1, len(pega) // 6)][:6]
    out = [m.format(w) for m, w in zip(("quando eu falar {}, dá um zoom", "bota uma risada quando eu falar {}",
                                        "quando eu falar {}, escreve OLHA ISSO",
                                        "treme a tela quando eu falar {}", "congela quando eu falar {}"), pega)]
    fixos = ["escreve DIA 1 no começo", "dá um zoom aqui", "legenda maior e amarela", "corta de 0:05 a 0:10",
             "acelera as pausas", "bota uma risada aqui"]
    if vez and n <= 3:                                     # cada frase não entendida mostra outros exemplos
        out = (out[vez % max(1, len(out)):] + out[:vez % max(1, len(out))])[:1]
        fixos = fixos[vez % len(fixos):] + fixos[:vez % len(fixos)]
    return [_bt("exemplo", f'"{x}"') for x in ((out[:3] + fixos[3:4] + fixos[2:3] + fixos[4:]) if n > 3
                                               else out + fixos)[:n]]


_NAO_ENTENDI = ("Não entendi {}. Tente de um destes jeitos:", "Essa eu não peguei: {}. Dá para pedir assim:",
                "Não sei fazer {}, ou não entendi. O que eu entendo é assim:")


_NOME_OBJ = {"legenda": "a legenda", "texto": "um texto", "titulo": "o título", "zoom": "um zoom", "musica": "a música",
             "som": "um som", "meme": "um meme", "emoji": "um emoji", "imagem": "uma imagem", "tremor": "uma tremida",
             "lento": "câmera lenta", "velocidade": "a velocidade", "congelar": "congelar a imagem",
             "replay": "um replay",
             "transicao": "uma transição", "corte": "um corte", "pausa": "as pausas", "volume": "o volume",
             "voz": "a sua voz",
             "video": "o vídeo", "cor": "a cor", "dinheiro": "os valores em dinheiro", "formato": "o formato"}
_NOME_ACAO = {"por": "colocar", "tirar": "tirar", "cortar": "cortar", "deixar": "mudar", "aumentar": "aumentar",
              "diminuir": "diminuir", "acelerar": "acelerar", "lento": "deixar mais lento", "mover": "mudar de lugar",
              "devolver": "trazer de volta", "copiar": "copiar", "corrigir": "corrigir", "escrever": "escrever"}


def _entendi_ate(p: Pedido) -> str:
    """"Entendi que é sobre a legenda, mas não entendi "fininha".": diz o que travou."""
    coisa = next((_NOME_OBJ[o] for o in p.objs if o in _NOME_OBJ), "")
    acao, resto = _NOME_ACAO.get(p.verbo, "") if p.acoes else "", p.resto()
    if not coisa and not acao:
        return ""
    sei = f"Entendi que é para {acao} {coisa}".rstrip() if acao else f"Entendi que é sobre {coisa}"
    return f"{sei}, mas não entendi {_q(resto)}. Diga de outro jeito, por exemplo:" if resto else \
        f"{sei}, mas não o que fazer. Diga, por exemplo:"


def _nao_sei(ctx: dict, frase: str = "", motivo: str = "") -> dict:
    vez = len(frase)
    return R("nao_sei", motivo or (_NAO_ENTENDI[vez % 3].format(_q(frase, 70)) if re.search(r"\w", frase) else
                                   "O que você quer mudar no vídeo? Por exemplo:"),
             botoes=_exemplos(ctx, 3, vez) + _pode_ia(ctx))


# ------------------------------------------------------------------ juntar tudo
_ORDEM = (_trocar, _texto_claro, _protegido, _info, _impossivel, _dividir, _controle, _silencios, _negado, _devolver,
          _vago_certo, _ordem, _projeto, _nao_da, _pausas, _musica, _numeros, _dinheiro, _legenda, _texto,
          _tirar_item, _trocar_midia, _volume, _cortar, _mudar_item, _midia, _efeito, _riscar, _vago)


_COMENTARIO = V.FORTE | V.LEVE | V.MAIOR | V.MENOR | V.MUITO | V.POUCO | V.LUGAR_TELA | set(V.GRANDE) | _ELOGIO | set(
    """
ruim feio feia horrivel pessimo estranho estranha chato chata rapido rapida lento lenta devagar demorado
demorada enrolado enrolada grandona melhor pior legal ficou ficando frente tras antes atras acima abaixo tempo
vez vezes camera tamanho lugar comeco inicio fim final outro outra novo nova assim igual normal rolando tocando
devia deveria exagerada dizendo falando falada escrito durou durar acabando acaba comeca comecar cada
aparecendo forma cento limao bebe
rapidinho rapidao devagarinho devagarzinho dessa desse nesse nessa deste desta neste nesta errada errado errou
saiu falei vendo bate segue motion modo off qro fonte posso querer desejo saber nenhum nenhuma tal acha vale
pena inferior superior tinha podem podia poder exagerado graca instante brilhar bem chamativo geral colada
gritando piscando dois duas dramatico dos dali mimi gritado muita nada tudo pessoal projeto gostei curti nao e
sem sim mesmo cedo tarde atrasado atrasada demais acho achei
""".split())


def _sem_dono(p: Pedido, r: dict) -> str:
    """O que sobrou da frase e não é detalhe, elogio nem o que o resumo já diz."""
    frase = re.split(r"(?i) (?:porque|pq|pois|sen[aã]o) ", p.resto())[0].split()
    dito = set(V.norma_frase(" ".join(str(v) for o in r["ops"] for v in o.values() if isinstance(v, str)) + r[
                "resumo"]))
    fora = {*V.COMANDOS, *_COMENTARIO, *V.PASSADO, *V.ENCHE}
    return " ".join(w for w in frase if len(w) > 2 and V.norma(w) not in fora and not any(
        V.norma(w)[:5] == d[:5] for d in dito))


def _sem_lugar_certo(p: Pedido, r: dict) -> dict:
    """"congela no pôr do sol": caiu no lugar padrão e sobrou palavra. O momento era ela; pergunta onde é.
    (O resto da conferência é do segundo leitor: `conferencia.py`.)"""
    if r["tipo"] != "aplicado" or not r["ops"] or not r["ops"][0]["op"].endswith(".inserir") or (
            p.tem_quando or p.pontos or p.faixas):
        return r
    sobra = _sem_dono(p, r)
    if not sobra:
        return r
    fez = re.sub(r" (em|de) \d+:\d\d.*$", "", _virar_pergunta(r["resumo"]).replace(". Faço isso?", ""))
    return R("completar", pergunta=f"Entendi que é {fez[:1].lower()}{fez[1:]}, mas não entendi {_q(sobra)}. Em que "
             "momento eu ponho? Pare ali e diga \"aqui\", ou me diga o tempo.", guardado=p.guarda,
             botoes=[_bt("aqui", "Usar onde o vídeo está parado")])


def _um(p: Pedido) -> dict | None:
    """Resposta de um pedido só. None = era só conversa ("blz", "mano")."""
    if p.sem_fazer and not p.acoes:         # "sem cortar nada, …"
        return None
    if not p.w and not p.spans or p.w and not p.spans and p.ant and all(w in V.ENCHE for w in p.w):
        return None
    if all(w in V.ENCHE for w in p.w) and p.em() == "fala" and not p.faixas and not p.grito:
        a = p.ponto["ancora"]
        if not a["texto"]:
            return _sem_momento("falta", p)
        return R("completar", pergunta=f"O que eu faço quando você falar {_q(a['texto'])}?", guardado=p.guarda + " …")
    if p.ant and p.ant.tira and p.verbo in ("deixar",
                                            "manter") and p.objs and not p.grito and not p.tem_quando and not (
            _mudanca(p) or _direcao_som(p) or p.resto("tocando", "rolando", "quieto", "quieta")):
        return None                                        # "tira a risada e deixa o zoom"
    for f in _ORDEM:
        r = f(p)
        if r:
            return _sem_lugar_certo(p, r)
    resto = p.resto()
    if p.verbo == "por" and not p.objs and not p.grito and not resto.replace("verdade", "").strip(
                ) and p.tem_quando and (
            _acabou_de_entrar(p.ctx)) and A.item(p.ctx, p.ctx.get("ultimo")):
        r = _mudar_item(p.outro("move ele " + p.so_quando()))      # "na verdade, coloque no segundo vídeo"
        if r and r["ops"]:
            return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])}
    if not resto and not p.objs and p.acoes and p.verbo in ("por", "deixar", "escrever") and not p.grito:
        return R("completar", pergunta="Colocar o quê? Um texto, um meme, um som ou um efeito?" if p.verbo == "por"
                 else "Mudar o quê?",
                 guardado=f"{p.t[p.acoes[0][0]].orig} … {p.so_quando()}")
    if resto and p.acoes and p.verbo == "por":
        r = _midia(p, False) if len(resto.split()) <= 3 else None
        if r:
            return r
        k = p.acoes[0][0] + 1
        if re.match(r"(um|uma|aquel[ea]) ", " ".join(x.c for x in p.t[k:]) + " ") and len(resto.split()) <= 4:
            return R("nao_achei", f"Não tenho {_q(resto)} nos memes e sons. Você pode enviar um arquivo seu.",
                     botoes=[_bt("enviar", "Enviar um arquivo")] + _pode_ia(p.ctx))
        txt = _conteudo_texto(p, k)[0]
        if txt and len(txt) <= 160 and p.tem_quando and not _falta_dizer(txt) and not re.match(
                r"(um|uma|aquel[ea]|algum|alguma|algo|esse|essa|o|a) ",
                                                                     " ".join(x.c for x in p.t[k:]) + " "):
            r = _colocar(p, lambda o, x: [{"op": "texto.inserir", **o, "texto": txt, "estilo": "contorno", **x}],
                         f"Escrever {_q(txt)}", DUR["texto"])
            return {**r, "tipo": "confirmar", "resumo": r["resumo"].rstrip(".") + "?"} if r["tipo"] == "aplicado" else r
    if p.em() == "fala" and not p.ponto["ancora"]["texto"]:
        return _sem_momento("falta", p)
    falta = _falta_dizer(_conteudo_texto(p, p.acoes[0][0] + 1 if p.acoes else 0)[0]) if p.verbo in ("",
                                                                      "por") and set(p.objs) <= {"dinheiro"} else ""
    if falta:
        return R("completar", pergunta=f"Qual {_COM_ACENTO.get(falta, falta)}?", guardado="escreve … " + p.so_quando())
    if resto and not p.acoes and not p.objs and p.tem_quando and (p.todo or _pos(p)
                                                                  or p.em() in ("inicio",
                                                                      "fim")):     # "episódio 12 no canto o tempo todo"
        txt = _conteudo_texto(p, 0)[0]
        if txt and len(txt) <= 160:
            campos = {"texto": txt, "estilo": "contorno", **({"pos": _pos(p)} if _pos(p) else {})}
            r = _colocar(p, lambda o, x: [{"op": "texto.inserir", **o, **campos, **x}], f"Escrever {_q(txt)}",
                         DUR["texto"], inteiro=True)
            return {**r, "tipo": "confirmar", "resumo": r["resumo"].rstrip(".") + "?"} if r["tipo"] == "aplicado" else r
    if (not resto or p.w == ["ate"]) and not p.grito:      # deu para entender uma parte: pergunta só o que falta
        if p.acoes and p.objs or p.verbo == "deixar" and p.tem_quando:
            if p.tem("legenda") and p.acao("corrigir"):
                return R("completar", pergunta="Qual palavra está errada, e como é o certo?", guardado="troca …")
            if p.objs == ["video"] and p.t[p.acoes[0][0]].c[:3] == "vir":
                return R("completar", pergunta="Deixo o vídeo em pé ou deitado?", guardado="deixa o vídeo …")
            return R("completar", guardado=p.guarda + " …", pergunta="Mais alto ou mais baixo?" if p.tem(
                "volume", "som", "musica", "voz")
                     else "Como você quer que fique? Diga o texto novo, a cor ou o tamanho.")
        if p.tem_quando and p.em() != "agulha" and not p.acoes and not p.objs:
            if p.t[-1].c == "ate":
                return R("completar", pergunta="Até onde? Diga o tempo ou uma fala.", guardado=p.guarda)
            return R("completar", pergunta="O que eu faço nesse momento?", guardado="… " + p.guarda)
    if p.acao("destacar") and (resto or p.em() == "fala"):
        fala = p.ponto["ancora"]["texto"] if p.em() == "fala" else resto
        occ = A.ditas(p.ctx, fala)
        if occ and len(fala) <= 160:
            o = occ[0]
            return R("confirmar", f"Não destaco a frase na legenda. Escrevo {_q(fala)} na tela em {mmss(o['final'])}?",
                     ops=[
                {"op": "texto.inserir", "video": o["video"], "inicio": o["inicio"],
                 "fim": max(o["fim"], o["inicio"] + 1.5),
                 "texto": fala, "estilo": "contorno"}])
    if p.tira and re.search(r" (os|as) (dois|duas) $", p.tudo):          # "exclua os dois": os dois últimos mexidos
        ids = list(dict.fromkeys(i for d in reversed(K.valendo(p.ctx["projeto"])) for i in d.get("alvos") or []
                                 if A.item(p.ctx, i)))[:2]
        if len(ids) == 2:
            nomes = " e ".join(f"{_nome_item(A.item(p.ctx, i))} de {_final_item(p.ctx, A.item(p.ctx, i))}" for i in ids)
            return R("confirmar", f"Tirar {nomes}?", ops=[{"op": "item.apagar", "id": i} for i in ids])
    return _nao_sei(p.ctx, p.frase, _entendi_ate(p))


def _citar(toks: list, frase: str, ctx: dict) -> list:
    """"tira a frase bota isso numa camiseta": o que vem depois de "a frase" e foi dito no vídeo vale como citação."""
    for i, t in enumerate(toks[:-1]):
        if t.c in ("frase", "palavra") and i and toks[i - 1].c in ("a", "essa", "da") and toks[i + 1].k == "pal":
            for j in range(min(len(toks), i + 13), i + 1, -1):
                if all(x.k in ("pal", "num", "grana") for x in toks[i + 1:j]) and toks[j - 1].c not in ("ta", "eh",
                                                                      "e", "que", "na", "no", "da", "de") and \
                        A.ditas_existe(ctx, frase[toks[i + 1].ini:toks[j - 1].fim]) and (
                        j > i + 2 or toks[i + 1].c not in V.ENCHE - {"tipo", "mano", "bora", "ne", "eh"}):
                    a, b = toks[i + 1].ini, toks[j - 1].fim
                    return toks[:i + 1] + [V.Tok(frase[a:b], "", "", a, b, "aspas")] + toks[j:]
    return toks


def _ler(frase: str, ctx: dict) -> tuple:
    """(pedaços, momentos): primeiro o texto da pessoa sai do caminho, depois os "nãos", e só então os momentos."""
    toks = M.proteger(V.pedacos(frase, A.palavras_ditas(ctx)), frase, lambda t: A.ler(t, ctx), _descasca)
    toks = _citar(M.negar(toks), frase, ctx)
    return toks, _sem_lugar_do_texto(toks, A.ler(toks, ctx))


def _sem_lugar_do_texto(toks: list, spans: list) -> list:
    """"escreve cheguei no aeroporto aqui": "no aeroporto" é parte do texto, mesmo que alguém fale "aeroporto"."""
    esc = next((k for k, t in enumerate(toks) if t.k == "pal" and V.ACAO.get(t.c) == "escrever"), None)
    if esc is None or V.gritos(toks) or any(t.k == "aspas" for t in toks):
        return spans
    # "escreve olha isso aqui"
    spans = [s for s in spans if not (s["q"]["tipo"] == "isso" and s["i"] > esc + 1)]
    return [s for s in spans if not (s["i"] > esc + 1 and s["q"].get("nome") and toks[s["i"]].c in (
        "no", "na", "nos", "nas", "em") and s["q"].get("ancora", {}).get("em") in ("fala", "cena") and (
        s["q"]["ancora"]["em"] == "cena" or len(s["q"]["ancora"]["texto"].split()) < 2))]


def _montar(frase: str, ctx: dict) -> list:
    """Frase -> [Pedido], já com o "quando" repartido entre eles."""
    toks, spans = _ler(frase, ctx)
    sep, peds, ate = Separador(toks, spans), [], 0
    for a, b in sep.separar():
        while a < b and toks[a].k == "pont":
            a += 1
        while b > a and b - 1 not in sep.em_span and (toks[b - 1].k == "pont" or toks[b - 1].c in ("e", "depois")
                                                      and toks[b - 1].orig.islower()):
            b -= 1
        if b <= a:
            continue
        sub = [{"i": s["i"] - a, "j": s["j"] - a, "q": s["q"]} for s in spans if a <= s["i"] and s["j"] <= b]
        p = Pedido(toks[a:b], sub, ctx, frase[toks[a].ini:toks[b - 1].fim], frase, peds[-1] if peds else None)
        p.lig, ate = {t.c for t in toks[ate:a]}, b
        p.tema = "legenda" if p.tem("legenda") else "musica" if p.tem("musica") else next(
            (o for o in p.objs if o not in ("cor", "video")), "") or (p.ant.tema if p.ant and not p.fortes() else "")
        if peds and p.acoes and not peds[-1].acoes and (p.lig & {"entao", "dai"}
                                                        or _conta_historia(peds[-1].t)) and not (
                _reclama(peds[-1]) and peds[-1].fortes()) or peds and p.acoes and peds[-1].re(
                r" nao (gostei|curti) ") and not peds[-1].acoes:
            _herdar_historia(peds.pop(), p)
        peds.append(p)
    _repartir(peds)
    return peds or [Pedido([], [], ctx, frase)]


def _herdar_historia(h: Pedido, p: Pedido) -> None:
    """"quando eu falo X eu tomo um susto, treme a tela nessa hora": da história só interessa o momento."""
    if (h.ponto or h.faixas or h.isso) and (not p.tem_quando or p.em() == "agulha" and re.search(
            r" (ali|ness[ae]|nel[ae]|nisso|dess[ae]) ", p.tudo)):
        p.ponto, p.faixas, p.isso, p.emprestado = h.ponto, h.faixas, h.isso, h.so_quando()


def _pontual(p: Pedido) -> bool:
    """Pedido que acontece num momento (e por isso pode pegar o momento do vizinho)?"""
    return not p.tem("legenda", "musica", "pausa", "formato") and (not p.tem("dinheiro") or p.tem("som") or bool(
        p.reacao)) and bool(p.acoes or p.objs or p.reacao) and (
        p.verbo in ("por", "escrever", "congelar", "tremer", "aproximar", "repetir", "lento",
                    "") or p.verbo == "deixar" and bool(_qual_efeito(p)))


def _repartir(peds: list) -> None:
    """"congela e escreve EITA quando eu falar X": o momento dito uma vez vale para os pedidos vizinhos."""
    pares = list(zip(peds, peds[1:]))
    for a, b in pares:
        if a.ponto and a.ponto["ancora"].get("texto") != "" and a.em() not in ("inicio",
                                                                      "fim") and not b.tem_quando and \
                _pontual(a) and _pontual(b) and \
                not b.lig & {"depois", ".", ";", "\n"}:
            b.ponto, b.emprestado = dict(a.ponto), a.so_quando()
    for a, b in reversed(pares):
        if b.ponto and b.em() not in ("inicio",
                                      "fim") and not a.tem_quando and \
                _pontual(a) and _pontual(b) and not a.tem("titulo") and \
                not b.lig & {"depois", ".", ";", "\n"}:
            a.ponto, a.emprestado = dict(b.ponto), b.so_quando()


_DESTROI = {"trecho.cortar", "fala.riscar", "item.apagar", "formato.definir", "placa.ignorar", "pausas.definir",
            "trecho.aparar", "velocidade"}


def _apaga_algo(o: dict) -> bool:
    """Operação que tira, cala ou esconde alguma coisa."""
    n = o["op"]
    return n in ("trecho.cortar", "trecho.aparar", "fala.riscar", "item.apagar", "musica.apagar", "pausas.definir",
                 "formato.definir") or n == "volume.definir" and o.get("ganho_db", 0) < -40 or \
        n == "legenda.esconder" and o.get("ligado", True) or n == "item.ligar" and not o.get("ligado") or \
        n == "musica.mudar" and ("fim" in o or "inicio" in o) or \
        n == "regra.definir" and o.get("chave") == "legenda.ligada" and o.get("valor") is False


def _virar_pergunta(texto: str) -> str:
    """"Tirei a música." -> "Tirar a música?"."""
    t = re.sub(r"^(Cort|Tir|Troqu)ei\b", lambda m: {"Troqu": "Troc"}.get(m.group(1), m.group(1)) + "ar", texto)
    return t.rstrip(" .?") + ("?" if t != texto else ". Faço isso?")


_SEM_REGRA = object()


def _ja_esta(o: dict, ctx: dict) -> bool:
    """A operação deixaria tudo como já está? (texto no maior tamanho, zoom já forte, música já baixa)"""
    n, proj = o["op"], ctx["projeto"]
    if n == "regra.definir":
        return _regra_atual(ctx, o["chave"], _SEM_REGRA) == o.get("valor")
    if n == "item.mover" or n.endswith(".mudar") and "id" in o:
        x = next((x for x in (proj.get("itens") or []) + (proj.get("musicas") or []) if x.get("id") == o["id"]), None)
        novo = {c: v for c, v in o.items() if c not in ("op", "id")}
        return bool(x and novo) and all(
            x.get(c) == v or isinstance(v, float) and isinstance(x.get(c), (int, float)) and abs(x[c] - v) < 0.02
            for c, v in novo.items())
    return False


def _nada_mudou(resumo: str) -> str:
    dito = resumo.rstrip(".").split(": ")[-1]
    m = re.search(r"\b(maior|menor|mais [\w ]+)", dito)
    if "lugar" in dito:
        return "Já está nesse lugar."
    if m:
        return f"Já está no limite: não dá para deixar {m.group(1)}."
    return f"Já está assim ({dito[:1].lower()}{dito[1:]})."


def _travar(r: dict, ctx: dict, jeito: str = M.ORDEM) -> dict:
    """Última porta. Operação que o núcleo recusa não sai daqui, e o que ele mandaria perguntar (somando as partes)
    nunca sai aplicado sozinho."""

    folhas = r["partes"] if r["tipo"] == "varios" else [r]
    for x in folhas:                                       # "fiz" só quando muda alguma coisa mesmo
        if x["tipo"] == "aplicado" and x["ops"] and all(_ja_esta(o, ctx) for o in x["ops"]):
            x.update(R("info", _nada_mudou(x["resumo"])))
    for x in folhas if jeito != M.ORDEM else []:           # dúvida, pergunta ou condição nunca entra sozinha
        if x["tipo"] in ("aplicado", "baixar") and x["ops"] and (
                jeito in (M.CONDICAO, M.DUVIDA) or any(_apaga_algo(o) for o in x["ops"]) and not (
                    len(x["ops"]) == 1 and x["ops"][0]["op"] in ("item.apagar", "musica.apagar"))):
            x["tipo"], x["resumo"] = "confirmar", _virar_pergunta(x["resumo"])
    for x in folhas:
        motivo = next((m for m in (N.validar(o, ctx["projeto"])[1] for o in x["ops"]) if m), None)
        if motivo and x["tipo"] in ("aplicado", "confirmar", "baixar"):
            x.update(R("completar", pergunta=f"{motivo} Pode dizer de outro jeito?", guardado=None))
        elif x["tipo"] == "confirmar" and x["ops"] and not re.search(r"\(.*(segundo|minuto|de vídeo)", x["resumo"]):
            perg = N.confirma(x["ops"], ctx["projeto"]) or ""
            if perg.startswith("Isso tira"):               # toda pergunta de corte grande diz o tamanho
                x["resumo"] = f"{x['resumo'].rstrip('.?')}. {perg}"
    feitas = [x for x in folhas if x["tipo"] in ("aplicado", "baixar") and x["ops"]]
    ops = [o for x in feitas for o in x["ops"]]
    muitos = any(sum(o["op"] == n for o in ops) > MAX_ITENS for n in ("item.apagar", "fala.riscar"))
    if ops and (muitos or {o["op"] for o in ops} & _DESTROI and (_soma(ops) > LIMITE_CORTE
                                                                 or N.confirma(ops, ctx["projeto"]))):
        for x in feitas:
            # "Cortar de 0:30 a 1:12. Isso tira 42 s do vídeo. Posso cortar?"
            if {o["op"] for o in x["ops"]} & _DESTROI:
                perg = N.confirma(x["ops"], ctx["projeto"]) or N.confirma(ops, ctx["projeto"]) or (
                    f"Isso tira {_seg(_soma(ops))} do vídeo. Posso cortar?" if _soma(ops) else "Posso fazer?")
                x["tipo"] = "confirmar"
                x["resumo"] = re.sub(r"^(Cort|Tir)ei\b", r"\1ar", x["resumo"]).rstrip(".?") + ". " + perg
    return r


def _juntar(rs: list) -> dict:
    """Uma resposta para a frase toda; dois ajustes da legenda na mesma frase são um pedido só."""
    out: list = []
    # "a placa é minha, tira o borrão dela": a recusa responde tudo
    if any(r["tipo"] == "protegido" for r in rs):
        rs = [r for r in rs if r["tipo"] not in ("info", "nao_sei")]
    for r in [r for r in rs if r["resumo"] not in (_QUIETO, _DE_NADA, K.OI, K.RISO, K.DE_NADA)] or rs[:1]:
        u = out[-1] if out else None
        if u and u["tipo"] == r["tipo"] == "nao_da" and u["resumo"] != r["resumo"]:
            u["resumo"] += " " + r["resumo"]
        elif u and u["tipo"] == r["tipo"] == "aplicado" and u["ops"] and r["ops"] and all(o["op"] == "regra.definir"
                                                                      for o in u["ops"] + r["ops"]):
            chaves = {o["chave"] for o in r["ops"]}
            u["ops"] = [o for o in u["ops"] if o["chave"] not in chaves] + r["ops"]
            u["regra"] = u["regra"] or r["regra"]
            u["resumo"] += " " + r["resumo"] if r["resumo"] != u["resumo"] else ""
        elif r["tipo"] in ("nao_da", "nao_sei", "nao_achei", "info",
                           "protegido") and any(all(x[c] == r[c] for c in ("tipo", "resumo", "pergunta")) for x in out):
            continue                                      # a mesma resposta não se repete
        elif u and {u["tipo"], r["tipo"]} == {"nao_da", "nao_sei"}:      # "muda o céu e deixa de noite": um "não dá" só
            out[-1] = u if u["tipo"] == "nao_da" else r
        elif u and u["tipo"] == r["tipo"] == "controle":
            u["botoes"] += [b for b in r["botoes"] if b["id"] not in {x["id"] for x in u["botoes"]}]
        else:
            out.append(r)
    if len(out) == 1:
        return out[0]
    return R("varios", partes=out, ir_para=next((r["ir_para"] for r in out if r["ir_para"]), None))


def _contar(r: dict) -> dict:
    """Resumo da resposta de vários pedidos, depois da trava: quantos entraram e quantos esperam a pessoa."""
    if r["tipo"] == "varios":
        t, n = len(r["partes"]), sum(x["tipo"] in ("aplicado", "info", "controle") for x in r["partes"])
        f = t - n
        r["resumo"] = f"São {t} pedidos" + (
            ": tudo certo."
            if not f
            else (
                f": {n} pronto{'s' if n > 1 else ''}, {f} precisa{'m' if f > 1 else ''} de você."
                if n
                else ". Preciso da sua resposta em cada um."
            )
        )
    return r


def _limpar(frase) -> str:
    """Sem caractere de controle nem espaço invisível; quebra de linha continua separando pedidos."""
    t = "".join(c if c == "\n" or c.isprintable() else " " for c in str(frase or "").replace("\r",
                                                                      "\n").replace("\u200b", ""))
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", t)).strip()


def _so_troca(p: Pedido) -> bool:
    """Este pedaço, sozinho, já é um pedido que não tem a ver com trocar palavra?"""
    return bool(p.fortes() - {"legenda", "palavra", "texto"} or p.tem_quando and " palavra " not in p.tudo
                or p.acao("cortar", "tirar", "congelar", "tremer", "acelerar", "gerar") or " palavra " not in p.tudo
                and _trocar(p))


# "corta isso e emenda", "acelera e depois volta ao normal": o rabo só diz o que já acontece
_RABO = re.compile(r"(?i)(?:[\s,.;]+(?:e|depois|a[ií]|da[ií]|j[aá]))+\s+(?:emend\w+|junt\w+|col[ae]|grud\w+|volt\w+|"
                   r"retorn\w+)"
                   r"(?:\s+(?:as?|os?|ao|tudo|depois|pontas?|partes?|peda[cç]os?|resto|normal|lados?|"
                   r"velocidade))*[\s.!]*$|"
                   r"[\s,.;]+(?:e\s+)?(?:re)?come[cç]\w+\s+(?:tudo\s+)?d[eo]\s+(?:novo|zero)[\s.!]*$|"
                   r"[\s,.;]+(?:e\s+)?deixa\w*\s+(?:[ao]\s+)?(?:voz|som|[aá]udio|resto|v[ií]deo)\s+(?:normal|"
                   r"igual)[\s.!]*$")


def _pergunta(p: Pedido, jeito: str) -> dict | None:
    """"como eu apago o texto?", "por que você cortou?": explica; perguntar nunca faz nada."""
    if p.acao("gerar", "publicar", "ver", "sugerir", "desfazer"):
        return None
    r = _info(p)
    if r:
        return r
    if jeito == M.HISTORICO or p.re(r" (quem|por ?que) "):
        return _info(p.outro("o que eu pedi"))
    k = p.acoes[0][0] if p.acoes else None
    ex = p.bruta[p.t[k].ini:].strip(" ?.!") if k is not None and not p.re(r" quant[oa]s? ") else ""
    return R("info", "Não mexi em nada." + (f" Se quiser fazer, é só pedir: {_q(ex)}." if ex else "")
             + " Tudo o que você pede dá para desfazer.")


_EM_TANTO = re.compile(r"(?i)\b((?:adiant|atras[ae]|antecip|aument|diminu|encurt|estic|along|empurr|pux)\w*\b[^,.;]*?) "
                       r"(em|por|uns|umas) ((?:\d+|um|uma|dois|duas|tr[eê]s|quatro|cinco|seis|sete|oito|nove|dez|meio)"
                       r"(?: segundos?| seg| s)\b)")


def _ultimo_alvo(ctx: dict) -> tuple | None:
    """Em que o último pedido mexeu: ("item", id), ("musica", None), ("volume", op), ("corte", op), ("legenda", None)"""
    peds = sorted((x for x in ctx["projeto"].get("pedidos") or [] if x.get("ops")), key=lambda x: x["n"])
    if not peds:
        return None
    ult = peds[-1]
    if ult not in K.valendo(ctx["projeto"]) and all(str(o.get("chave") or o.get("op")).startswith(
                "legenda.") for o in ult[
            "ops"]):
        return "legenda", None                             # "desfaz a legenda amarela", "deixa maior então"
    if ult not in K.valendo(ctx["projeto"]):               # foi desfeito: vale se isso trouxe a coisa de volta
        if any(str(o.get("op")) in ("musica.apagar", "musica.mudar") for o in ult["ops"]):
            return "musica", None
        volta = next((o.get("id") for o in ult["ops"] if o.get("op") == "item.apagar" and A.item(ctx, o.get("id"))),
                None)
        if volta:
            return "item", volta
        valendo = K.valendo(ctx["projeto"])
        if not valendo or not valendo[-1].get("ops"):
            return None
        ult = valendo[-1]
    o = ult["ops"][-1]
    nome = str(o.get("op"))
    return ("musica", None) if nome.startswith("musica.") else ("volume", o) if nome == "volume.definir" else (
        "corte", o) if nome in ("trecho.cortar", "fala.riscar") else ("legenda", None) if str(
        o.get("chave") or nome).startswith("legenda.") else ("item", o.get("id") or next((x for x in reversed(ult.get(
                "alvos") or []) if isinstance(x, str) and A.item(ctx, x)), None))


def _no_mesmo_som(p: Pedido, alvo: tuple) -> dict | None:
    """"abaixa ela", "mais alto", "mais" depois de mexer na música ou no som de um pedaço."""
    d = _direcao_som(p)
    ult = K.valendo(p.ctx["projeto"])
    antes = next((o for o in reversed((ult[-1].get("ops") if ult else None) or []) if str(o.get("op")).startswith(
        ("musica.", "volume."))), {})
    if not d and _so_mais(p):
        outro = next((o for q in reversed(ult[:-1]) for o in q.get("ops") or [] if o.get("op") == "volume.definir" and (
            o.get("video"), o.get("inicio")) == (antes.get("video"), antes.get("inicio"))), {})
        g = antes["ganho_db"] - float(outro.get("ganho_db") or 0) if antes.get("ganho_db") is not None else (
            _NIVEIS.index(antes["volume"]) - 1 if antes.get("volume") in _NIVEIS else 0)
        d = (1 if g > 0 else -1 if g < 0 else 0) * (-1 if "menos" in p.P else 1)
    if alvo[0] == "musica":
        if d:
            return _musica(p.outro("aumenta a música" if d > 0 else "abaixa a música"))
        return _musica(p.outro("tira a música")) if p.tira else None
    o = alvo[1]
    if not d or float(o.get("ganho_db") or 0) <= -50:
        return None
    ops = [{**{k: v for k, v in x.items() if k in ("op", "video", "inicio", "fim")}, "ganho_db": max(-30, min(12, float(
        x.get("ganho_db") or 0) + 6 * d))} for x in ult[-1]["ops"] if x.get("op") == "volume.definir"]
    return R("aplicado", f"Som ainda mais {'alto' if d > 0 else 'baixo'} no mesmo lugar.", ops=ops) if ops else None


def _com_caminhos(frase: str, r: dict, ctx: dict, qual: str = "abrir") -> dict:
    try:
        from . import caminhos
        return getattr(caminhos, qual)(frase, r, ctx)
    except Exception:  # noqa: BLE001  (sem saída pronta, fica a mensagem de sempre)
        return r


def _dois_nomeados(frase: str, ctx: dict) -> list:
    """"tira o ANTES, o susto e a música": as operações de cada coisa, se TODAS existem com esse nome e uma vez só."""
    m = re.match(r"(?i)(?:tira|tire|apaga|apague|remove|remova|retire|retira|exclui|some com) (.+(?:,| e ).+)$",
                frase.strip(" .!"))
    ops, itens = [], ctx["projeto"].get("itens") or []
    for parte in re.split(r",| e ", m.group(1)) if m else []:
        w = re.sub(r"^(?:com )?(o|a|os|as|ess[ea]|aquel[ea]|tirar?|apagar?)( (texto|som|meme|efeito) (?=\w))? ", "",
                V.norma_sp(parte) + " ").strip()
        tipo = _TIPO_OBJ.get(V.OBJETO.get(w, ""), "")
        acho = [x for x in itens if w and w in (V.norma_sp(x.get("texto") or ""), V.norma_sp(x.get("nome") or "")) or (
            len(w) > 3 and w in V.norma_sp(x.get("nome") or "").split())] or [
            x for x in itens if tipo and x["tipo"] == tipo]
        if w == "musica" and len(ctx["projeto"].get("musicas") or []) == 1:
            ops.append({"op": "musica.apagar", "id": ctx["projeto"]["musicas"][0]["id"]})
        elif len(acho) == 1:
            ops.append({"op": "item.apagar", "id": acho[0]["id"]})
        else:
            return []
    return ops if len({o["id"] for o in ops}) == len(ops) > 1 else []


def _freio(frase: str, r: dict, ctx: dict) -> dict:
    from . import conferencia
    return conferencia.freio(frase, r, ctx)


def _apagar_junto(frase: str, r: dict, ctx: dict) -> dict:
    """Frase de apagar várias coisas em que uma parte virou pergunta: nada sai sozinho, vai tudo num cartão só."""
    dois = _dois_nomeados(frase, ctx)
    m = re.match(r"(?i)((?:tira|tire|apaga|remove|remova|retira) .+?),? (?:e|mas) (?:deixa|mant[eé]m) ([^,]+)$", frase)
    fica = _dois_nomeados(f"{m.group(1)} e {m.group(2)}", ctx) if m else []
    if len(fica) > 1 and [o["id"] for x in r["partes"] or [r] for o in x["ops"]] != [o["id"] for o in fica[:-1]]:
        dois = fica[:-1]
    if dois and (len([o for x in r["partes"] or [r] for o in x["ops"]]) != len(dois) or r["tipo"] == "escolher"):
        from . import conferencia
        return R("confirmar", f"Entendi: {conferencia._lista(dois, ctx)}. "
                 "Faço assim?", ops=dois)
    boas = [x for x in r["partes"] if x["tipo"] in ("aplicado", "confirmar") and x["ops"]]
    ruins = [x for x in r["partes"] if x not in boas]
    pede = [x for x in ruins if x["tipo"] in ("completar", "escolher", "nao_achei", "nao_sei", "baixar")]
    if not any(x["tipo"] == "aplicado" and any(_apaga_algo(o) for o in x["ops"]) for x in boas) or not (
            pede or any(x["tipo"] == "confirmar" for x in boas)):
        return r
    if any(V.ACAO[t.c] not in ("tirar", "cortar", "mutar", "esconder", "apagar") for t in V.pedacos(
            frase, A.palavras_ditas(ctx)) if t.c in V.ACAO):
        return r
    ops, falta = [o for x in boas for o in x["ops"]], pede[0] if pede else None
    from . import conferencia
    if not falta:
        return R("confirmar", f"Entendi: {conferencia._lista(ops, ctx)}. Faço assim?", ops=ops)
    nao = re.split(r"(?<=[.?]) ", falta["resumo"] or falta["pergunta"])[0].rstrip(".:?")
    return R("confirmar", f"Entendi: {conferencia._lista(ops, ctx)}. O resto eu não resolvi ({nao[:1].lower()}{nao[
                1:]}). "
             "Tiro só isso?", ops=ops)


# pergunta clara de um dado que só a pessoa sabe: a IA não ajuda
_SO_ELA = re.compile(
        r"Qual (é|são) |Quais ingredientes|Qual [\wçãéêíóú]+\?|O que eu escrevo\?( O último|$)|Toque no|Tudo bem, "
                "sem pressa")


def _onde_mexe(ops: list, ctx: dict) -> dict | None:
    """O começo da mudança, no vídeo de origem: a tela leva a pessoa até lá antes do Aplicar."""
    for o in ops:
        t = next((t for t in ctx["projeto"].get("trechos") or [] if t["id"] == o.get("trecho")), None)
        x = o if o.get("video") and o.get("inicio") is not None else A.item(ctx, o.get("id")) or t or {}
        if x.get("video") and x.get("inicio") is not None:
            return {"video": x["video"], "s": x["inicio"]}
    return None


def _botoes(frase: str, r: dict, ctx: dict) -> dict:
    """Cartão tem Aplicar e Não era isso; onde o app ficou na dúvida, tem a IA; e diz quando pega todos os vídeos."""
    varios = len({t["video"] for t in ctx["projeto"].get("trechos") or []}) > 1
    for x in r["partes"] or [r]:
        tipo, dito = x["tipo"], x["resumo"] + x["pergunta"]
        if tipo == "confirmar":
            x["ir_para"] = x["ir_para"] or _onde_mexe(x["ops"], ctx)
            x["botoes"] = [_bt("aplicar", "Aplicar"), _bt("nao", "Não era isso")] + [
                b for b in x["botoes"] if b["id"] not in ("aplicar", "nao")]
            vs = {o["video"] for o in x["ops"] if o.get("video") and o["op"] != "item.mover"}
            if varios:
                # já pega todos: o aviso antigo confundia
                if "em cada um dos" in x["resumo"] or re.match(r"Fazer isso em \d vídeo", x["resumo"]):
                    x["resumo"] = re.sub(r" (Não ficou no vídeo todo|Não sei se esse vai no mesmo lugar)\.", "", x[
                                "resumo"])
                for a, b in (("no vídeo todo", "em todos os vídeos"), ("do vídeo todo", "de todos os vídeos"),
                             ("para o vídeo todo", "para todos os vídeos")):
                    x["resumo"] = x["resumo"].replace(a, b)
            if len(vs) > 1 and not re.search(r"vídeos|emendas", x["resumo"]):
                x["resumo"] += f" Isso mexe em {len(vs)} vídeos."
        quer = tipo in ("nao_sei", "nao_achei") or tipo == "completar" and not _SO_ELA.match(x["pergunta"]) or (
            tipo == "confirmar" and re.search(r"Entendi: |Não (sei|entendi|achei)|O resto eu",
                        dito)) or tipo == "nao_da" and (
            bool(_montar(frase, ctx)[0].resto())) or tipo == "info" and dito.startswith(_QUIETO[:20]) and not (
            K.larga(frase) or re.search(r"(?i)\b(n[aã]o|nem|nada|nunca|sem)\b", frase))
        if quer and not any(b["id"] in ("ia", "ouvir_de_novo") for b in x["botoes"]):
            x["botoes"] = x["botoes"] + _pode_ia(ctx)
    return r


def nao_era_isso(frase: str, resposta: dict, ctx: dict) -> dict:
    """A pessoa tocou "Não era isso" num cartão: até 3 outras leituras prontas e o botão da IA. A frase original
    segue no `guardado`, para a IA receber."""
    from . import conferencia
    ctx = A.limpo(ctx)
    outras, vistas = [], set()
    for x in conferencia.alternativas(frase, resposta if isinstance(resposta, dict) else {}, ctx):
        o = x["ops"][0]
        if x["resumo"] not in vistas:
            vistas.add(x["resumo"])
            outras.append({"id": f"o{len(outras) + 1}", "rotulo": x["resumo"].rstrip("?"), "ops": x["ops"],
                        "video": o.get("video"),
                           "inicio": o.get("inicio"), "fim": o.get("fim"), "final": None, "antes": "", "achado": "",
                                       "depois": "",
                           "url": None, "midia": None})
    return R("nao_sei", "Tudo bem, não mexi em nada. " + ("Era uma destas?" if outras
                else "Diga de outro jeito o que você quer."),
             opcoes=outras[:3], botoes=_pode_ia(ctx), guardado={"frase": str(frase or "").strip(), **{
                 c: ctx.get(c) for c in ("agulha", "selecionado", "ultimo")}})


def _pergunta_se_desfaz(r: dict, ctx: dict) -> dict:
    """Enquanto falta tocar no botão é cartão: "Quer que eu desfaça? Zoom em 1:20.". O "sim" vale como o toque:
    `confirmar` sem `ops`, com o botão `desfazer` junto (o servidor executa o `desfazer`)."""
    peds = K.valendo(ctx["projeto"])
    for x in r["partes"] or [r]:
        b = x["botoes"][0] if x["tipo"] == "controle" and len(x["botoes"]) == 1 else {}
        if b.get("id") != "desfazer" or b.get("agora") or "quantos" in b or not peds:
            continue
        m = re.match(r'Desfaço este pedido: "(.*?)"\.( .*)?$', x["resumo"])
        if m:
            x["resumo"] = f"Quer que eu desfaça? {m.group(1)}.{m.group(2) or ''}"
        elif x["resumo"].startswith("Desfaço o último"):
            x["resumo"] = f"Quer que eu desfaça? {str(peds[-1].get('resumo') or peds[-1].get('frase') or '').strip(
                        ).rstrip('.')}."
        x.update(tipo="confirmar", ops=[], botoes=[_bt("aplicar", "Desfazer"), _bt("nao", "Deixa como está"), {
            **_bt("desfazer", "Desfazer"), "n": b.get("n") or peds[-1]["n"]}])
    return r


def _dito_da_opcao(ops: list, ctx: dict) -> str:
    """O que dizer depois do toque na cor: "Legenda azul no vídeo todo.", e não só o nome da regra."""
    o = ops[0] if len(ops) == 1 else {}
    ch, v = str(o.get("chave") or o.get("op")), o.get("valor") or o.get("cor")
    if ch == "legenda.cor":
        return f"Legenda {_cor_da(v)} no vídeo todo."
    if ch == "legenda.cor_destaque":
        return f"Legenda com destaque {V.NOME_COR.get(v, 'de outra cor')} no vídeo todo."
    if ch == "legenda.dinheiro" and isinstance(v, dict):
        return f"Dinheiro na legenda em {V.NOME_COR.get(v.get('cor'), 'outra cor')}" + (
            ", com R$ na frente," if v.get("prefixo") else "") + " no vídeo todo."
    x = A.item(ctx, o.get("id")) if ch == "texto.mudar" and o.get("cor") else None
    t = x and A.para_final(ctx, x["video"], float(x["inicio"]))
    cor = V.NOME_COR.get(v, "outra cor")
    return "" if t is None else f'Texto "{N._curto(x.get("texto") or "", 40)}" ({mmss(t)}): em {cor}.'


def _so_o_que_vale(r: dict, ctx: dict) -> dict:
    """Cartão de escolher só tem `ops` quando dá para fazer todas, e nunca quando apagam: "aplicar" pegaria tudo."""
    for x in r["partes"] or [r]:
        for y in x["opcoes"] if x["tipo"] == "escolher" else ():
            dito = _dito_da_opcao(y.get("ops") or [], ctx)
            if dito and not y.get("resumo"):
                y["resumo"] = dito
        # palavra dita 70 vezes mostra 40 opções: aí "em todas" precisa das ops
        inteiras = len(x["ops"]) <= sum(len(y.get("ops") or []) for y in x["opcoes"])
        if x["tipo"] == "escolher" and (not x["todas"] or inteiras and any(_apaga_algo(o) for o in x["ops"])):
            x["ops"] = []
    return r


def _diz_onde(r: dict, ctx: dict) -> dict:
    """O "Pronto" diz o que ficou e onde: "Legenda amarela no vídeo todo.", "Texto "ANTES" (0:25): maior."."""
    for x in r["partes"] or [r]:
        # "de 0:00 a 2:00" só quando dura isso
        m = re.search(r" de (\d+):(\d\d)(?::(\d\d))? a (\d+):(\d\d)(?::(\d\d))?(?=[.?]|$)", x["resumo"])
        novos = [o for o in x["ops"] if o.get("fim") is not None and o.get("inicio") is not None and str(o[
                "op"]).endswith(".inserir")]
        if m and len(novos) == len(x["ops"]) == 1:
            g = [int(v) if v else None for v in m.groups()]
            a, b = (h * 3600 + mi * 60 + s if s is not None else h * 60 + mi for h, mi, s in (g[:3], g[3:]))
            if float(novos[0]["fim"]) - float(novos[0]["inicio"]) < 0.6 * (b - a):
                x["resumo"] = f"{x['resumo'][:m.start()]} em {mmss(a)}{x['resumo'][m.end():]}"
        ops, dito = x["ops"], x["resumo"]
        if x["tipo"] != "aplicado" or not ops or re.search(r"\d:\d\d", re.sub(r'".*?"', "", dito)):
            continue
        if all(o["op"] == "enquadramento.definir" for o in ops):
            ordem, vs = A.ordem_dos_videos(ctx["projeto"]), {o.get("video") for o in ops}
            um = len(vs) == 1 < len(ordem) and vs <= set(ordem)
            x["resumo"] = dito.rstrip(".") + (f" no vídeo {ordem.index(min(vs)) + 1}." if um else " no vídeo todo.")
        elif all(str(o.get("chave")).startswith("legenda.") for o in ops) and not re.search(r"vídeo", dito):
            x["resumo"] = dito.rstrip(".") + " no vídeo todo."
        elif len(ops) == 1 and re.match(r"(texto|midia|efeito|item)\.(mudar|mover)$", str(ops[0].get("op"))):
            it, m = A.item(ctx, ops[0].get("id")), re.match(r'((?:Texto )?".*?"|[A-ZÀ-Ú][\wçãáéíóú ]*)(?=:)', dito)
            t = it and A.para_final(ctx, it["video"], float(it["inicio"]))
            if t is not None and re.match(r'Texto trocado para ".*"\.$', dito):
                x["resumo"] = f"{dito.rstrip('.')} em {mmss(t)}."
            elif m and t is not None:
                x["resumo"] = f"{m.group(1)} ({mmss(t)}){dito[m.end():]}"
    return r


def _agora(frase: str, r: dict) -> dict:
    """"desfaz", "volta", "ctrl z" com todas as letras: o app desfaz na hora. Quem só dá a entender ganha o botão."""
    n = " " + " ".join(V.norma_frase(frase)) + " "
    if re.search(r" (desfaz\w*|desfaca|(?:volta|voltar)(?= $| (?:isso|atras|um|como|do jeito|tudo|o "
            r"que|pf|por|ai|la) )|refaz\w*|refaca|(ctrl|control) z|cancela (isso|o "
                 r"ultimo|esse)) ", n) and (
            "?" not in frase and not re.search(r" (se|sera|caso|talvez|acho) ", n)) and (
            not re.search(r" (nao|n) (gost|curt|era|foi|quer|ficou|desfaz)", n)):
        for x in r["partes"] or [r]:
            if x["tipo"] == "controle" and not x["resumo"].startswith("Não achei") and len(x["botoes"]) == 1:
                x["botoes"] = [{**b, "agora": True} if b["id"] in ("desfazer", "refazer") and "quantos" not in b else b
                               for b in x["botoes"]]
    return r


def _sem_ouvir(r: dict, ctx: dict, frase: str) -> dict:
    """Vídeo em que a fala deu erro não é vídeo sem fala: nunca "ouvi tudo e não achei"."""
    ruins = [v for v, f in ctx["falas"].items() if (f or {}).get("estado") == "erro"]
    for x in (r["partes"] or [r]) if ruins else ():
        if re.match(r"Não ouvi|Ninguém fala|Este vídeo não tem fala|Não achei .+ na (fala|legenda)", x["resumo"] or x[
                "pergunta"]):
            nome = next((v.get("nome") for v in ctx["projeto"]["videos"] if v["id"] == ruins[0]), None) or "vídeo"
            x.update({"tipo": "nao_achei", "pergunta": "", "ops": [], "opcoes": [], "guardado": x["guardado"] or frase,
                      "resumo": f"Não consegui ouvir o {nome}, então não sei onde você fala isso.",
                      "botoes": [_bt("aqui", "Usar onde o vídeo está parado"), _bt("ouvir_de_novo", "Ouvir de novo")]})
    return r


def _acabou_de_entrar(ctx: dict) -> bool:
    peds = K.valendo(ctx["projeto"])
    return bool(peds) and any(str(o.get("op")).endswith(".inserir") for o in peds[-1].get("ops") or [])


_ESTE_VIDEO = re.compile(r"(?i)\b(acelera\w*|(?:deixa|bota|p[oõ]e) .{0,12}?(?:lent\w+|r[aá]pid\w+))(.*?) "
                         r"(ess?[ea]|est[ea]) "
                         r"v[ií]deo( aqui)?\b")
# do jeito que a pessoa fala -> do jeito que o resto do arquivo já entende
_JEITOS = [(re.compile(a, re.I), b) for a, b in (
    (r"^(?:deixa|bota|pinta|p[oõ]e|coloca) (?:o |a )?(\w+) (?:de |em )?(" + _COR + r") e (?:o |a )?(\w+) (?:de |em "
            ")?(" + _COR
     + r")$", r"deixa \1 \2 e deixa \3 \4"),
    (r"^deixa .+ mais alt[oa] (?:do )?que a m[uú]sica$", "abaixa a música"),
    (r"^(?:corta|tira|apaga|remove) (?:tudo |o que (?:vem|tem) |o come[cç]o )?antes de (\d.*)$",
                r"corta do começo até \1"),
    (r"^(?:corta|tira|apaga|remove) (?:tudo |o que (?:vem|tem) |o final |o fim )?depois de (\d.*)$",
                r"corta de \1 até o final"),
    (r"^(?:corta|tira|apaga|remove) (?:tudo |o que (?:vem|tem) |o come[cç]o )?antes (?:d[aeo]s? |que eu fal\w+ "
            "(?:d[aeo]s? )?)"
     r"(?:eu |a gente )?(?:fal\w+ )?(\D+)$", r"corta do começo até quando eu falar \1"),
    (r"^(?:corta|tira|apaga|remove) (?:tudo |o que (?:vem|tem) |o final |o fim )?depois (?:d[aeo]s? |que eu fal\w+ "
            "(?:d[aeo]s? "
     r")?)(?:eu |a gente )?(?:fal\w+ )?(\D+)$", r"termina quando eu falar \1"),
    (r"^(?:termina|acaba|encerra|finaliza)\w*(?: o v[ií]deo)? n[oa] (?!final|fim|come|meio|minuto|segundo)(\D+)$",
     r"termina quando eu falar \1"),
    (r"^(?:para|pare|parar|acaba|termina) a m[uú]sica (?:n[oa] |quando (?:eu |a gente )?fal\w+ "
            ")(?!come|in[ií]|vid|víd)(.+)$",
     r"música só até o \1"),
    (r"^(aument\w+|sobe|suba|abaix\w+|diminu\w+) o som (?=quando|na hora|na parte|n[oa] momento)", r"\1 o volume "),
    (r"^(?:mud\w+|pass\w+|lev\w+|jog\w+|troc\w+) (.+?) (?:para|pra|pro) (?:o |a "
            r")?((?:canto|lado|topo|rodap[eé]|meio|centro|direita|esquerda)\b.*)$",
     r"coloca \1 no \2"),
    (r"^(?:bota|coloca|p[oõ]e) (?:um |uma )?(?:texto|t[ií]tulo|frase|letreiro)\b(.*?) falando (?:que (?=eu |ele "
            "|ela |a |o |n[aã]o |t[oôaá] ))?"
     r"((?!.*\b(?:quando|aqui|no come[cç]o|no final)\b).+)$", r'escreve "\2"\1'),
    (r"^(?:abaix\w+|diminu\w+) tudo,? (?:menos|exceto) (?:a )?(?:minha )?voz$", "abaixa a música"),
    (r"^menos m[uú]sica$", "abaixa a música"), (r"^sil[eê]ncio (?=n[oa] |quando )", "tira o som "),
    (r"^(?:bota|coloca|p[oõ]e|deixa) escrito (?=\w)", "escreve "), (r"^nunca (?=\w)", "não "),
    (r"^(?:tem|t[aá] com) (?:muita )?m[uú]sica demais$", "a música tá muito alta"),
    (r"^a legenda (?:n[aã]o (?:aparece|t[aá] aparecendo)|sumiu)$", "cadê a legenda?"),
    (r"^quase (?=n[aã]o d[aá] )", ""), (r"^((?:a |o ).+?) n[aã]o (?:t[aá]|est[aá]) (muito .+|.+ demais)\?$",
                r"\1 tá \2"),
    (r" e (?:quero )?(?:a )?(?:minha )?voz mais alta$", " e aumenta a voz"),
    (r" e (?:quero )?(?:a )?(?:minha )?voz mais baixa$", " e abaixa a voz"),
    (r"^(?:deixa |fica |quero |bota )?sem (?:nenhum )?(texto|t[ií]tulo|zoom|meme|efeito|emoji)s?(?: nenhum)?$",
                r"tira todos os \1s"),
    (r"^(?:termin|acab|encerr|finaliz|fech)\w+ o v[ií]deo (?:em|n[oa]|aos?) (?:minuto )?(\d+:\d\d)$",
                r"corta de \1 até o final"),
    (r"^(?:termin|acab|encerr|finaliz|fech)\w+ o v[ií]deo (?:em|n[oa]|aos?) (?:minuto )?(\d+)(?: minutos?)?$",
     r"corta de \1:00 até o final"),
    (r"\bnos dois v[ií]deos$", "em cada vídeo"), (r"\btodo o (v[ií]deo \d)", r"o \1"),
    (r"^((?:tira|apaga|remov|corta)\w* .+?),? (?:e )?n[aã]o [oa]s? [^,]+$", r"\1"),
    (r"\bo (?:som|[aá]udio|volume) (?:em|n?d?e|de) (?:cada|todos os) v[ií]deos?$", "o volume do vídeo todo"),
    (r"^(tira\w*|corta\w*|apaga\w*|remov\w+) (.+?) e (a|aquela) parte ", r"\1 \2 e \1 \3 parte "),
    (r"^(tira\w*|corta\w*|apaga\w*|remov\w+) (a parte .+?) e ([oa] (?:texto|zoom|t[ií]tulo) )", r"\1 \2 e \1 \3"),
    (r"^(aument\w+|sobe|abaix\w+|diminu\w+|baix\w+) o (?:som|[aá]udio|barulho) d?n?o v[ií]deo (\d+)$",
                r"\1 o volume do vídeo \2"),
    (r" que (?:t[aá]|est[aá]|ficou) (?:em cima|embaixo|na frente|por cima|atr[aá]s) d[aeo]s? (?!v[ií]deo).+$", ""),
    (r"^(?:some com|tira|apaga) (o .+) depois de (\d+|um|dois|tr[eê]s|quatro|cinco) segundos?$",
                r"deixa \1 com \2 segundos"),
    (r"^((?:bota|deixa|p[oõ]e|coloca) .+? (?:maior|menor)) (?:do )?que .+$", r"\1"),
    (r"^(?:quero|bota|p[oõ]e|coloca) (.+) (?:em|n[oa]) (.+?) (?:em vez|ao inv[eé]s) d[aeo]s? .+$",
                r"move \1 para o \2"),
    (r"^((?:o|a) .+?) n[aã]o (?:tem gra[cç]a|presta|serve|deu certo|ficou \w+)[, ]+(?:pode )?(tira|corta|apaga)\w*$",
                r"\2 \1"),
    (r"^(?:come[cç]a|inicia)\w*(?: o v[ií]deo)? (?:pel[oa]|quando (?:eu |ele |ela )?fal\w+ (?:d[aeo] "
            r")?)(?!com|in[ií])(\D+)$",
     r"corta do começo até quando eu falar \1"),
    (r" em todas as falas (?:de|com) (.+)$", r" toda vez que eu falar \1"), (r"\bemoji chorando\b", "emoji de choro"),
    (r"^([oa]) (.+?) (?:deve|devia|podia|tem que|precisa) sumir (?:antes|mais cedo|mais r[aá]pido)$",
     r"diminui o tempo d\1 \2"),
    (r"^some com (?!.*(?:legenda|m[uú]sica|som))(.+?) quando (?:eu |ele |ela )?fal\w+ (?:d[aeo] )?(.+)$",
                r"deixa \1 até o \2"),
    (r"(?<!\d )\baos (\d\d) segundos\b", r"em 0:\1"), (r"\b[oa]s dois nomes\b", "os dois textos"),
    (r"\b(?:em|n?o) todo o (v[ií]deo \d)", r"no \1"), (r"\b(n?o v[ií]deo \d+) (?:todo|inteiro)\b", r"\1"),
    (r"\b(n?o (?:primeiro|segundo|terceiro|quarto|quinto|[uú]ltimo) v[ií]deo) (?:todo|inteiro)\b", r"\1"),
    (r"^(?:tira|tire) ([oa] .+?) (?:daqui |da[ií] |dali )?e (?:bota|p[oõ]e|coloca)(?: el[ea])? (?:em|n[oa]) "
            r"(\d.*|come[cç]o|final|fim)$",
     r"move \1 para \2"),
    (r"^d[aá] (?:um |mais )?destaque (n[oa]s? )", r"dá um zoom \1"),
    (r"^(?:faz|deixa) a legenda (?:n[aã]o cobrir|sem cobrir|parar de cobrir|n[aã]o tampar|sem tampar) .*$",
     "legenda mais para baixo"),
    (r"^(?:perfeito|[oó]timo|excelente|maravilha|show|beleza)[,.!]+ (?=\w)", ""),
    (r"^passa (?:bem |mais )*r[aá]pido (?=d[eo] |entre |at[eé] )", "acelera "),
    (r"[, ]+(?:que|porque|pq) (?:ficou|t[aá]|est[aá]) (?:muito |bem |meio "
     r")?(?:ruim|feio|feia|chato|chata|horr[ií]vel|p[eé]ssimo)$",
     ""),
    (r"^tira\w* (?:o|a) ([^,]+?) e (?:bota|p[oõ]e|coloca) (?:um |uma |o |a )?(.+?) no lugar(?: del[ea])?$",
                r"troca o \1 por \2"),
    (r"^(legenda) (?:com )?(?:no m[aá]ximo |s[oó] |at[eé] )(\w+) palavras?(?: por vez)?$",
                r"\1 com \2 palavras por vez"),
    (r"^(?:coloca|bota|p[oõ]e|mostra) (?:a|as) horas? na tela (.*?),? (?:tipo|ex|assim|exemplo):? (\S+)$",
                r'escreve "\2" \1'),
    (r"\bpassando (r[aá]pido|devagar)\b", r"mais \1"), (r"\b(?:esse|este) ([uú]ltimo|primeiro|segundo|terceiro) v",
                r"o \1 v"),
    (r"\bos nomes(?: d[aeo]s? \w+)? ((?:em|de) \w+)$", r"todos os textos \1"),
    (r"^(?:bota|p[oõ]e|coloca) (todos os textos .*)$", r"deixa \1"),
    (r"\bsom de (?:quem )?err(?:ou|o)\b", "som de fail"), (r"\bpassagem(?: de cena)? escurecendo\b", "transição preto"),
    (r"^deixa eu (?:ouvir|escutar|ver|assistir) (?:como|o que) .*$", "mostra como ficou"),
    (r"(,? e? ?)mas n[aã]o (?:a |na |mexe na )?m[uú]sica$", ""),
    (r"\b[oa] (?:som|[aá]udio) d[eo]s*[aeo]* v[ií]deo todo\b", "o volume do vídeo todo"),
    (r"\b(?:faz |bota |p[oõ]e )?(?:um )?speed ?ramp\w*", "acelera em rampa"),
    (r"^(a )?m[uú]sica (t[aá]|est[aá]) estourando", "a música tá muito alta"),
    (r"^(?:a )?legenda (?:t[aá]|est[aá]) (?:cobrindo|tampando|tapando|em cima d\w+|na frente d\w+) [^,.;]+[,.;] "
     r"*(?:ent[aã]o )?"
     r"(?:colo[cq]\w+|bot\w+|p[oõ]\w+|deix\w+) *(?:ela )?((?:mais|pra|para|um "
     r"pouco|l[aá]|no|em) .+)$", r"deixa a legenda \1"),
    (r"^(?:a )?legenda (?:t[aá]|est[aá]|ficou) [^,.;]+[,.;] *(?:deixa|bota|coloca|p[oõ]e) "
     r"(?:ela )?(?=\w+$)", "deixa a legenda "),
    (r"^(?:n|n[aã]o) (?:gostei|curti) d(?:a|o|esse|essa) ([^,.;]+)[,.;] *(?:e )?troca\w*.*$", r"outra \1"),
    (r"^(?:coloca|bota|p[oõ]e|mostra) (r\$ ?\d[\d.,]*|\d[\d.,]* reais)\b(?! de volta)", r"escreve \1"),
    (r"^(?:acelera|passa (?:bem |mais )*r[aá]pido) .*(?:sem falar|ningu[eé]m fala|n[aã]o falo "
     r"nada|(?:calad|quiet)[oa])$",
     "acelera as pausas"),
    (r"^(?:deixa|bota|quero) (?:o|esse|este) (.*?v[ií]deo.*?) ?mais r[aá]pido$", r"acelera o \1"),
    (r"^(?:bota|p[oõ]e|colo[cq]\w+|ponha) (?:o|esse|este) (texto|t[ií]tulo) ((?:em|de) (?:"
     + "|".join(sorted(V.CORES)) + r")(?: \w+)?)$", r"deixa o \1 \2"),
    (r"^(?:bota|p[oõ]e|coloca) (?:o|esse|este) (texto|t[ií]tulo) (embaixo|em baixo|em cima|no meio|no topo|no "
     r"canto.*|l[aá] .+)$",
     r"deixa o \1 \2"),
    (r"\bem (?:todo|cada) valor\b|\bem todos os valores\b", "toda vez que eu falar de dinheiro"),
    (r"^(?:deixa|mant[eé]m) d[eo] (\S+) (?:pra|para) (?:a )?frente$", r"deixa só de \1 até o fim"),
    (r"^mostra (s[oó] .+?),? e (?:o )?resto (?:apaga|tira|corta|remove)$", r"deixa \1"),
    (r"^(?:come[cç]a|comece)(?: o v[ií]deo)? (?:com|quando) (?:eu |a gente )?(?:falando|falo|falar|digo|dizendo) (.+)$",
     r"corta do começo até eu falar \1"))]


def _e_cor(txt: str) -> bool:
    ws = V.norma_frase(txt)
    return bool(ws) and ws[0] in V.CORES and all(w in V.CORES or w in ("claro", "escuro", "forte", "neon",
                "bem") for w in ws
                                                 ) and not txt.isupper()


_POSICAO = {w: k for w, k in V.ORDINAIS.items() if w[-1] == "o"}
_NAO_E_QUAL = {"comeco", "inicio", "fim", "final", "meio", "metade", "youtube", "tiktok", "instagram", "insta",
        "canal", "danilo",
               "celular", "gopro", "camera", "projeto", "todo", "gente", "musica", "tela", "frente", "lado", "dia",
                           "live",
               "vlog", "corrida", "semana"}


_REFERE = re.compile(
        r"(o )?passo a passo|(o|a|os|as) (que|mesm[oa]s?) .*|(o|a|os|as) \w+( "
                "(del[ea]s?|todos?|todas?|complet[oa]))?|(aquil?[oe]?|aquel[ea]) .*|"
                     r"(quem|onde|quando|quanto|qual|como) .*|que \w+ (e|eh|era|foi)|(o|a) "
                             "(nome|titulo|preco|valor|tamanho|cor) d.*|(meu|minha|seu|sua|nosso|nossa)s? "
                                     ".*|(d[aeo]s?|del[ea]s?) .*|del[ea]s?")


def _refere(txt: str) -> bool:
    """"o que eu falei", "o link", "nosso sobrenome", "quem veio": aponta para uma coisa, não é o texto ditado."""
    n = re.sub(r"^((ali|aqui|la|ai|com|escrito|dizendo) )+", "", V.norma_sp(txt))
    return not re.search(r"\d|[A-ZÀ-Ú]{2}", txt) and (len(n.split()) <= 4 and bool(_REFERE.fullmatch(n)) or bool(
                re.match(
        r"(o|a|os|as) \w+ que (eu|ele|ela|a gente|voce|nos) ", n)))


_TROCA_IDEIA = re.compile(
        r"(?i)^(.+?)(?:,? (?:quer dizer|ali[aá]s|ou melhor|melhor dizendo|minto|corrigindo)[,:]? |[,.] "
                "?(?:n[aã]o(?:,? n[aã]o)?|"
                          r"digo|ops|perd[aã]o|opa)[,:] ?)(.+)$")
_PEDACOS = (r"(?i)\b(?:" + _COR + r")\b", r"(?i)(?:\b(?:em|de|do|aos?) )?\d+:\d\d(?: (?:a|at[eé]|ao) \d+:\d\d)?",
            r"\b[A-ZÀ-Ú]{2}[A-ZÀ-Ú !?]*", r"\b\d+\b",
            r"(?i)\b(?:o|a|os|as|um|uma|n[oa]s?|d[oa]s?|em) (?:(?!\b(?:o|a|os|as|um|uma|n[oa]s?|d[oa]s?|em) ).)+$")


def _corrigida(frase: str) -> str:
    """"legenda amarela, não, azul", "escreve OI, digo, OLÁ": vale o que vem depois."""
    m = None if re.search(r"[\"“]", frase) else _TROCA_IDEIA.match(frase)
    if not m or K.recusa(m.group(2)) or re.match(r"(?i)(espera|pera|calma|deixa|esquece|para|n[aã]o)\b", m.group(2)):
        return frase
    antes, novo = m.group(1).strip(" ,"), m.group(2).strip(" ,")
    ws = V.norma_frase(novo)
    if ws and (ws[0] in V.ACAO or V.OBJETO.get(ws[0]) and len(ws) > 1):
        return _corrigida(novo)                            # um pedido inteiro: o primeiro não vale mais
    # cor por cor, tempo por tempo, texto por texto, número, coisa
    for k, tipo in enumerate(_PEDACOS):
        velhos = list(re.finditer(tipo, antes))
        if velhos and re.match(tipo, novo):
            v = velhos[-1]
            prep = re.match(r"(?i)(em|de|do|aos?) ", v.group(0)) if k == 1 and not re.match(r"(?i)(em|de|do|aos?) ",
                        novo) else None
            return _corrigida(antes[:v.start()] + (prep.group(0) if prep else "") + novo + antes[v.end():])
    return _corrigida(re.sub(r"\S+$", "", antes) + novo)


def _qual_video(frase: str, ctx: dict) -> tuple:
    """O único lugar que descobre de que vídeo a pessoa fala: "o segundo vídeo", "o vídeo da cozinha", "casa2.mov" viram
    "o vídeo 2", que o resto do arquivo já entende. Devolve (frase, o que ela disse e não deu para saber qual é)."""
    vs = {v["id"]: V.norma_sp(re.sub(r"\.\w{2,4}$", "", str(v.get("nome") or ""))) for v in ctx["projeto"].get(
                "videos") or []}
    ordem = list(dict.fromkeys(t["video"] for t in ctx["projeto"].get("trechos") or [])) or list(vs)
    n = V.norma_sp(frase)
    if len(ordem) < 2 or re.search(r" (estilo|igual|mesmo|parecido) ", f" {n} ") or re.search(
                r"(?<! [dn]o) (antes|depois|primeiro|ultimo|comeco|inicio|final|fim)$", " " + n) and re.match(
            r"(muda|passa|bota|coloca|poe|leva|joga|troca|inverte|poem|move|coloque|mude|quero|deixa)\w* ",
                        n) or re.search(
            r"\b(escrev\w+|escrito|t[ií]tulo|texto)\b(?!.*[A-ZÀ-Ú]{2})(?!.*[\"“])", frase) or " ordem " in f" {n} ":
        return frase, ""
    m = re.search(r"(?i)\bs[oó] (d|n)?(?:ess?[ea]|est[ea]) v[ií]deo(?: aqui)?\b|\b(d|n)?(?:ess?[ea]|est[ea]) "
            r"v[ií]deo(?: aqui)? s[oó]\b", frase)
    a = A.agulha(ctx)
    if m and a and a["video"] in ordem:                    # "só desse vídeo": o que está na tela
        return f"{frase[:m.start()]}{(m.group(1) or m.group(2) or '').lower()}o vídeo {ordem.index(a[
                'video']) + 1}{frase[m.end():]}", ""
    if "video" not in n and not re.search(r" (cor|letra|tamanho|maior|menor|textos?|zooms|efeitos|pedidos?|sons) ",
                f" {n} "):
        nome = "(" + V.ORDINAL + r")(?= e |,|$)"
        # "no início do primeiro e do terceiro"
        frase = re.sub(r"(?i)\b([dn]o) " + nome, r"\1 \2 vídeo", frase)
        frase = re.sub(r"(?i)^(aceler\w+|mut\w+|silenci\w+) o " + nome, r"\1 o \2 vídeo", frase)
        frase = re.sub(r"(?i)(?<=vídeo e )(?:o )?" + nome, r"o \1 vídeo", frase)
        if frase.count(" vídeo") > 1:
            def numero(m):
                k = V.ordinal(m.group(1))
                return f"vídeo {k if k > 0 else len(ordem) + 1 + k}"
            return re.sub(r"(?i)(?<![\w])(" + V.ORDINAL + ") vídeo", numero, frase), ""
    for v in sorted(ordem, key=lambda x: -len(vs.get(x, ""))):                       # pelo nome do arquivo
        cru = re.sub(r"\.\w{2,4}$", "", next((str(x.get("nome")) for x in ctx["projeto"]["videos"] if x["id"] == v),
                ""))
        partes = [re.escape(x) for x in re.findall(r"[^\W\d_]+|\d+", cru)]
        m = re.search(r"(?i)\b(?:(?P<d>[dn]?)[oa] )?(?:(?P<w>v[ií]deo|arquivo) (?:d[aeo] )?)?" + r"[ _.-]?".join(partes)
                      + r"(?:\.\w{2,4})?(?!\w)", frase) if partes and len(cru) > 1 and (
                          len(partes) > 1 or re.search(r"\d", cru)) else None
        if m and not cru.isdigit():
            return f"{frase[:m.start()]}{m.group('d') or ''}o vídeo {ordem.index(v) + 1}{frase[m.end():]}", ""
    m = re.search(r"(?i)\b(" + V.ORDINAL + r") v[ií]deo\b", frase) or re.search(
        r"(?i)\bv[ií]deo do (meio)\b", frase)
    if m:
        k = V.ordinal(m.group(1)) or ((len(ordem) + 1) // 2 if len(ordem) % 2 else 0)
        if not k or abs(k) > len(ordem):
            return frase, m.group(0)
        return f"{frase[:m.start()]}vídeo {k if k > 0 else len(ordem) + 1 + k}{frase[m.end():]}", ""
    m = re.search(r"(?i)\b(v[ií]deo) (?:d[ao]s? |em que (?:eu |ele |ela )?fal\w+ (?:d[aeo]s? )?|que (?:eu |ele |ela "
            r")?fal\w+ (?:d[aeo]s? )?)"
                  r"([^\W\d]{3,})(?! \d)", frase)
    if not m or V.norma(m.group(2)) in _NAO_E_QUAL or re.search(r"(?i) todo\b|\binteiro\b", frase):
        return frase, ""
    w = V.norma(m.group(2))
    achou = {v for v in ordem if w in vs.get(v, "").split() or w in re.findall(r"[a-z]+", vs.get(v, ""))} or {
        o["video"] for o in A.ditas(ctx, m.group(2))}
    if len(achou) != 1:
        return frase, m.group(0)
    return f"{frase[:m.start()]}vídeo {ordem.index(next(iter(achou))) + 1}{frase[m.end():]}", ""


def _fala_citada(frase: str) -> str:
    """"bota uma risada quando eu falar tira a música": "tira a música" é o que ela disse, não um pedido."""
    m = re.match(r"(?i)(.+? (?:quando|na hora que|na parte que|assim que|onde) (?:eu |ele |ela |a gente |voc[eê] )?"
                 r"(?:fal\w+|dig\w+|diss\w+|diz|dizer) (?:que )?)([^\"“”,]+)$", frase)
    if not m or " até " in m.group(2) or not any(w in V.ACAO for w in V.norma_frase(m.group(1))):
        return frase
    ws = V.norma_frase(m.group(2))
    return f'{m.group(1)}"{m.group(2).strip(" .!")}"' if len(ws) > 1 and (
        ws[0] in V.ACAO or ws[0] in ("parte", "melhor", "pior")) else frase


def _do_ultimo(frase: str, ctx: dict) -> str:
    """Logo depois de pôr um item, "deixa 5 segundos", "troca por OLÁ", "passa pra 1:00" são dele: diz por extenso."""
    alvo = _ultimo_alvo(ctx)
    x = A.item(ctx, alvo[1]) if alvo and alvo[0] == "item" else None
    if not x:
        return frase
    ele = r"(?:el[ea] |isso |esse |essa )?"
    m = re.match(r"(?i)(?:n[aã]o,? )?(?:(?:deixa|bota|quero|faz|coloca|p[oõ]e|fica|dura|durar|aparece|mant[eé]m) "
            "" + ele + r")?(?:s[oó] |com |por |"
                 r"de |uns |durar |durando |na tela "
                         r")*(\d+(?:[.,]\d+)?|um|uma|dois|tr[eê]s|quatro|cinco|seis|sete|oito|dez) segundos?"
                 r"(?: s[oó]| na tela| ent[aã]o)*$", frase)
    mm = re.match(r"(?i)(?:deixa " + ele + r"|bota |fica )?(?:com )?(?:mais|menos|uns) "
            r"(\d+|um|dois|tr[eê]s|quatro|cinco) segundos?(?: a mais)?$", frase)
    if mm and x.get("fim") is not None:
        k = float(K.NUMEROS.get(V.norma(mm.group(1)), 0) or mm.group(1)) * (-1 if " menos " in f" {V.norma_sp(
                frase)}" else 1)
        novo = float(x["fim"]) - float(x["inicio"]) + k
        return f"ele dura {max(1, round(novo))} segundos"
    if m:
        return f"ele dura {m.group(1)} segundos"
    m = re.match(r"(?i)(?:muda (?:" + ele + r")?de lugar,? )?(?:e "
            ")?(?:muda|passa|leva|joga|move|p[oõ]e|bota|coloca) " + ele + r"(?:para|pra|pro|em|no) "
                 r"(\d+:\d\d)$", frase)
    if m:
        return f"passa ele para {m.group(1)}"
    if x["tipo"] == "texto":
        m = re.match(r"(?:[Nn][aã]o|[Nn]a verdade|[Oo]ps|[Aa]li[aá]s|[Cc]orrig\w+|[Mm]uda|[Tt]roca|[Oo] texto "
                "(?:[eé]|era)|[Oo] certo (?:[eé]|era)|"
                     r"[EeÉé]ra|[EeÉé]|[Ee]screve de outro jeito)[,:]?(?: "
                             "(?:[eé]|era|coloca|bota|escreve|p[oõ]e|pra|para|por|[eé] pra ser|"
                     r"isso|ele|el[ea] por|o texto|o texto pra|o texto por))*[,:]? ((?=.*[A-ZÀ-Ú]{2})[^a-zà-ú]+)$",
                                 frase)
        if m:
            return f"troca por {m.group(1)}"
    m = re.match(r"[Tt]roca (?:ele |ela |esse |essa |isso )?(?:por|pra) (?!.*[A-ZÀ-Ú]{2})(.+)$", frase)
    return f"troca o {x['nome']} por {m.group(1)}" if m and x["tipo"] == "midia" and x.get("nome") else frase


_PONTA = r"(come[cç](?:o|inho)|in[ií]cio|meio|metade|fim|final|finalzinho)"
_SOLTO = r"(?=$|[,.!]| (?:e|tamb[eé]m|aqui|com|por|bota|escreve|coloca|p[oõ]e)\b)"
_DELE = re.compile(r"(?:\b(no|na|do|da|pro|pra|ao|o|a) )?\b" + _PONTA + r" (?:d|n)"
                   r"(?:el[ea]|(ess[ea]|est[ea]|iss?o)(?: (v[ií]deo)|" + _SOLTO + r"))\b")
_NELE = re.compile(r"\b([nd])(?:el[ea]|(?:ess[ea]|est[ea])" + _SOLTO + r")\b")
_ORDINAL = re.compile(
        r"(?i)\b(" + V.ORDINAL + r" v[ií]deo|v[ií]deo \d+)\b")


def _do_que_fala(ctx: dict) -> tuple | None:
    """De que é o "dele": ("video", id) ou ("item", item) do último pedido. None = não dá para ter certeza."""
    peds = sorted((x for x in ctx["projeto"].get("pedidos") or [] if x.get("ops")), key=lambda x: x["n"])
    if not peds or peds[-1] not in K.valendo(ctx["projeto"]):
        return None
    ops, trechos = peds[-1]["ops"], ctx["projeto"].get("trechos") or []
    alvo = _ultimo_alvo(ctx)
    x = A.item(ctx, alvo[1]) if alvo and alvo[0] == "item" else None
    vids = {o.get("video") or next((t["video"] for t in trechos if t["id"] == o.get("trecho")),
                None) for o in ops} - {None}
    if len(vids) == 1 and all(str(o.get("op")).startswith("trecho.") for o in ops):
        return "video", next(iter(vids))                   # mudou de lugar ou perdeu um pedaço: é o vídeo
    if len(vids) == 1 and not any(str(o.get("op")).startswith("musica.") for o in ops):
        v = next(iter(vids))
        a, b = (f([t[c] for t in trechos if t["video"] == v] or [0.0]) for f, c in ((min, "inicio"), (max, "fim")))
        ini, fim = min(float(o.get("inicio") or 0) for o in ops), max(float(o.get("fim") or 0) for o in ops)
        if fim - ini > 0.9 * (b - a) > 0 or not x and _ORDINAL.search(str(peds[-1].get("frase") or "")):
            return "video", v
    return ("item", x) if x and len(ops) == 1 and x.get("inicio") is not None else None


def _dele(frase: str, ctx: dict) -> str:
    """"no começo dele", "no fim desse vídeo", "nele": diz por extenso o vídeo ou o tempo do que o último pedido mexeu.
    O que não dá para saber fica como está, e `_ninguem_sabe` faz virar cartão."""
    m = _DELE.search(frase)
    ele = m or _NELE.search(frase)
    if not ele or frase[:ele.start()].count('"') % 2 or re.search(r"(?i)\b(fal[aeo]\w*|diss\w+|dig[ao])\b", frase[
            :ele.start()]):
        return frase
    ordem = list(dict.fromkeys(t["video"] for t in ctx["projeto"].get("trechos") or []))
    dito, agulha = _ORDINAL.search(frase[:ele.start()]), A.agulha(ctx)
    qual = ("dito", dito.group(1)) if dito else None if re.search(r" e \w+", frase[:ele.start()]) and not re.match(
        r"(?i)e ", frase) else _do_que_fala(ctx)
    if m and m.group(4) and not dito:                      # "desse vídeo": o do pedido; sem pedido, o da tela
        v = qual[1] if qual and qual[0] == "video" else qual[1]["video"] if qual else agulha and agulha["video"]
        qual = ("video", v) if v else None
    elif m and m.group(3) and ctx.get("selecionado") and A.item(ctx, ctx["selecionado"]):
        qual = "item", A.item(ctx, ctx["selecionado"])
    if not qual or qual[0] == "video" and qual[1] not in ordem:
        return frase
    if qual[0] == "item":
        x = qual[1]
        if not m or x.get("inicio") is None or V.norma(m.group(1) or "") in ("do", "da", "o", "a", ""):
            return frase                                   # "corta o final dele": mexe no próprio item
        fim = float(x.get("fim") or x["inicio"])
        s = {"c": float(x["inicio"]), "i": float(x["inicio"]), "f": max(float(x["inicio"]), fim - 0.3)}.get(
            m.group(2)[0].lower(), (float(x["inicio"]) + fim) / 2)
        t = A.para_final(ctx, x["video"], s)
        return frase if t is None else f"{frase[:m.start()]}em {mmss(t)}{frase[m.end():]}"
    if len(ordem) < 2:
        nome = "vídeo"
    else:
        nome = qual[1] if qual[0] == "dito" else f"vídeo {ordem.index(qual[1]) + 1}"
    if m:
        ponta = "começo" if m.group(2)[0].lower() in "ci" else "fim" if m.group(2)[0].lower() == "f" else "meio"
        antes = f"{m.group(1)} " if m.group(1) else ""
        return f"{frase[:m.start()]}{antes}{ponta} do {nome}{frase[m.end():]}"
    return f"{frase[:ele.start()]}{ele.group(1)}o {nome}{frase[ele.end():]}"


def _ninguem_sabe(dita: str, lida: str, r: dict, ctx: dict) -> dict:
    """Sobrou um "no começo dele" que não se sabe de quem é, ou "desse vídeo" não é o da tela: vira cartão."""
    m, agulha = _DELE.search(dita), A.agulha(ctx)
    qual = _do_que_fala(ctx) if m and m.group(4) and not _ORDINAL.search(dita) else None
    outro = qual and agulha and (qual[1] if qual[0] == "video" else qual[1]["video"]) != agulha["video"]
    if not outro and not _DELE.search(lida):
        return r
    from . import conferencia
    m = _DELE.search(lida)
    if m and r["tipo"] == "escolher":                      # não adianta escolher a risada sem saber onde ela entra
        return _guardar(R("completar", pergunta=f"Não sei de qual vídeo você fala em {_q(m.group(0).strip())}. Diga o "
                                                "vídeo ou o tempo.", guardado=f"{lida[:m.start()]}…"), lida, ctx)
    partes = [conferencia.so_cartao(x, ctx) for x in r["partes"]]
    return {**r, "partes": partes} if partes else conferencia.so_cartao(r, ctx)


_DA_COISA = r"(cor|tamanho|letra|fundo|altura|fonte|estilo|lugar|posi[cç][aã]o|volume|velocidade|dura[cç][aã]o)"


def _pronome(frase: str) -> "re.Match | None":
    """"tira ela", "deixa só ele no começo", "a cor dela": o pronome é a coisa. "a parte que ela fala" não é.
    Vale só quando a frase não diz antes, com nome, de que coisa fala."""
    for m in re.finditer(r"(?i)\b(d?)(el[ea]s?)\b", frase):
        antes = V.norma_frase(re.sub(r"(?i)\b(s[oó]|mais|com|tamb[eé]m|j[aá]|bem)\s*$", "", frase[:m.start()].rstrip()))
        if frase[:m.start()].count('"') % 2 or any(V.OBJETO.get(w, "") not in (
                "", "cor", "fundo", "volume", "velocidade", "corte", "video")
                                                   for w in antes):
            continue
        if m.group(1) and re.search(r"(?i)\b" + _DA_COISA + r" $", frase[:m.start()]):
            return m
        if not m.group(1) and (not antes or set(antes) <= {"e", "agora", "nao", "quero"} or antes[-1] in V.ACAO
                or antes[
                -1] in ("quero", "some")) and not re.match(
                        r"(?i) (fal|diz|diss|dig|cont|grit|ri\b|cai|cheg|aparec|t[aá] )", frase[
                    m.end():]):
            return m
    return None


def _familia(ctx: dict) -> tuple:
    """De que coisa foi o último pedido: ("musica", None), ("legenda", None), ("som", None), ("corte", None),
    ("item", item) ou ("", None)."""
    peds = sorted((x for x in ctx["projeto"].get("pedidos") or [] if x.get("ops")), key=lambda x: x["n"])
    ops = peds[-1]["ops"] if peds else []
    nomes = {"musica" if str(o.get("op")).startswith("musica.") else "legenda" if str(o.get("chave") or o.get(
        "op")).startswith("legenda.") else "som" if o.get("op") == "volume.definir" else "corte" if o.get("op") ==
                "fala.riscar" or str(o.get(
            "op")).startswith("trecho.") else "item" for o in ops}
    if len(nomes) != 1:
        return "", None
    nome, alvo = next(iter(nomes)), _ultimo_alvo(ctx)
    if nome != "item":
        return nome, None
    x = A.item(ctx, alvo[1]) if alvo and alvo[0] == "item" else None
    return ("item", x) if x else ("", None)


def _da_coisa(frase: str, ctx: dict) -> str:
    """Logo depois de mexer na música ou na legenda, "ela" é a música ou a legenda: diz por extenso."""
    # "tira o som do segundo vídeo", "e a legenda dele também": o mesmo que o pedido de antes fez
    m = re.match(r"(?i)(?:e |agora )*((?:o|a|os|as) \w+(?: na tela)? (?:del[ea]|d[eo]ss[ea]|d[oa] .+?)) "
            "tamb[eé]m[.!]*$", frase)
    ult = K.valendo(ctx["projeto"])
    if m and ult and ult[-1].get("ops") and all(_apaga_algo(o) or float(o.get("ganho_db") or 0) <= -50 for o in ult[
                -1]["ops"]):
        return f"tira {m.group(1)}"
    m = re.search(r"(?i)\b(aceler\w+|desaceler\w+|mut[ae]\w*|silenci\w+) (el[ea])\b", frase)
    qual = _do_que_fala(ctx) if m else None
    ordem = list(dict.fromkeys(t["video"] for t in ctx["projeto"].get("trechos") or []))
    if qual and qual[0] == "video" and qual[1] in ordem and len(ordem) > 1:
        frase = f"{frase[:m.start(2)]}o vídeo {ordem.index(qual[1]) + 1}{frase[m.end():]}"
        return re.sub(r"(?i) tamb[eé]m$", "", frase)
    m, nome = _pronome(frase), {"musica": "a música", "legenda": "a legenda"}.get(_familia(ctx)[0])
    return f"{frase[:m.start()]}{m.group(1)}{nome}{frase[m.end():]}" if m and nome else frase


def _so_na_coisa(dita: str, r: dict, ctx: dict) -> dict:
    """"Ela" só mexe na coisa do último pedido. Cortar o vídeo e apagar duas coisas nunca nascem de "ela"."""
    m = _pronome(dita)
    ops = [o for x in r["partes"] or [r] for o in x["ops"] + [y for z in x["opcoes"] for y in z["ops"]]]
    if not m or not ops:
        return r
    nome, x = _familia(ctx)
    serve = {"musica": ("musica.", "item.ligar"), "legenda": ("legenda.",), "som": ("volume.",), "corte": (
                "trecho.devolver",)}

    def dela(o):
        op = str(o.get("chave") or o.get("op"))
        if nome == "item":
            return o.get("id") == x["id"] or op.endswith(".inserir") and (o.get("tipo") or op.split(".")[0]) == x[
                        "tipo"]
        if nome == "corte" and re.search(r"(?i)\b(aceler|desaceler|mut[ae]|silenci)", dita):
            return op.startswith("volume.") or o.get("tipo") == "velocidade"
        return not nome or op.startswith(serve[nome])
    apaga = [o for o in ops if str(o.get("op")).endswith(".apagar")] if any(y["ops"] for y in r["partes"] or [
                r]) else []
    if nome == "legenda" and r["tipo"] == "aplicado" and any(o.get("chave") == "legenda.ligada" and not o.get(
            "valor") for o in ops):                        # "apaga ela": a legenda do vídeo todo
        return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])}
    if not nome and any(isinstance(y, dict) for y in ctx["projeto"].get("pendencias") or []):
        # o pedido de antes ainda espera resposta: "ele" pode ser aquele
        r = _so_propor(r, ctx)
    if all(map(dela, ops)) and len(apaga) < 2 and not any(o.get("op") in ("trecho.cortar", "fala.riscar") for o in ops):
        return r
    coisa = {"musica": "da música", "legenda": "da legenda", "som": "do som", "corte": "do corte"}.get(nome) or (
        "d" + _nome_item(x) if x and re.match(r"[oa] ", _nome_item(x)) else "")
    return R("completar", pergunta=f"Você fala {coisa}? Diga o que eu faço, com o nome da coisa." if coisa else
             f"Não sei de que coisa é {_q(m.group(0))}. Diga o nome: a música, a legenda, o texto…", guardado={
                 "frase": "…", **{c: ctx.get(c) for c in ("agulha", "selecionado", "ultimo")}})


def _deixa_o_que_tirou(frase: str, ctx: dict) -> dict | None:
    """"tira a legenda", "não, deixa a legenda": era para ficar. Desfaz o pedido que tirou."""
    m = re.match(r"(?i)(?:n[aã]o|ah|opa|pera|calma|ops)(?: n[aã]o)?[, ]+(?:pode |melhor |vou "
            ")?(?:deixar?|mant[eé]m|volta|"
            "quero) (?:s[oó] )?(?:o|a|os|as) "
                 r"(\w+)(?: mesmo| a[ií]| l[aá]| sim| como (?:tava|estava)| do jeito que (?:tava|estava))*[.!]*$",
                             frase)
    ult = K.valendo(ctx["projeto"])
    if not m or not ult or not ult[-1].get("ops"):
        return None
    obj, ops = V.OBJETO.get(V.norma(m.group(1)), ""), ult[-1]["ops"]
    tirou = {"musica" if o["op"] == "musica.apagar" else "legenda" if o["op"] == "legenda.esconder" and o.get(
                "ligado", True) or o.get(
        "chave") == "legenda.ligada" and not o.get("valor") else "som" if o["op"] == "volume.definir" and float(o.get(
            "ganho_db") or 0) <= -50 else "" for o in ops}
    if tirou != {obj} or not obj:
        return None
    return R("controle", f"Desfaço este pedido: {_q(str(ult[-1].get('resumo') or ult[-1].get('frase') or '').rstrip(
                '.'))}.",
             botoes=[{**_bt("desfazer", "Desfazer"), "n": ult[-1]["n"], "agora": True}])


def _mais_tempo(frase: str, ctx: dict) -> dict | None:
    """"deixa por mais tempo na tela": o item que acabou de entrar dura mais."""
    m = re.match(r"(?i)(?:e |agora )?(?:deixa |fica |quero |mant[eé]m |aparece |segura )?(?:por |com |durar )?"
                 r"(?:um pouco |bem )?(mais|menos) tempo(?: na tela| no v[ií]deo| a[ií])?(?: ent[aã]o)?$",
                             frase.strip(" .!"))
    if not m:
        return None
    alvo = _ultimo_alvo(ctx)
    x = A.item(ctx, alvo[1]) if alvo and alvo[0] == "item" else None
    if not x and (A.item(ctx, ctx.get("selecionado")) or A.item(ctx, ctx.get("ultimo"))):
        return None
    if not x or x.get("tipo") == "velocidade":
        return R("completar", pergunta="O que fica mais tempo na tela? Por exemplo: o texto, o zoom ou o meme.")
    return _interpretar(f"deixa ele {m.group(1).lower()} tempo na tela", {**ctx, "ultimo": x["id"]})


def _deixa_so(frase: str, ctx: dict) -> dict | None:
    """"deixa só o aplauso": saem os outros sons e memes, com cartão. Se é o único, não tem o que tirar."""
    m = re.match(r"(?i)(?:e |agora |n[aã]o,? )?deixa (?:s[oó]|somente|apenas) (?:o|a|os|as) (\w+)[.!]*$", frase)
    w = V.norma(m.group(1)) if m else ""
    if not w or V.OBJETO.get(w) or not V.REACAO.get(w):
        return None
    itens = [x for x in ctx["projeto"].get("itens") or [] if x["tipo"] == "midia"]
    fica = [x for x in itens if V.REACAO[w] in {V.REACAO.get(y) for y in V.norma_frase(x.get("nome") or "")}]
    if not fica:
        return R("info", f"Não tem {_q(m.group(1))} no vídeo. Não mexi em nada.")
    sai = [x for x in itens if x not in fica]
    if not sai:
        return R("info", f"{_nome_item(fica[0])[:1].upper()}{_nome_item(fica[0])[
                1:]} já é o único som ou meme do vídeo.")
    return R("confirmar", f"Deixar só {_nome_item(fica[0])} e tirar {len(sai)} {'outro som ou meme' if len(sai) ==
                1 else 'outros'}?",
             ops=[{"op": "item.apagar", "id": x["id"]} for x in sai])


def _quais_dois(frase: str, ctx: dict) -> dict | None:
    """"apaga os dois" sem dizer de quê: pergunta, em vez de procurar "dois" na fala."""
    m = re.match(r"(?i)(?:pode |e |agora )*(\w+) ((?:todos? |todas? )?(?:os |as "
            ")?(?:dois|duas|tr[eê]s|ambos|ambas|todos|todas))"
                 r"(?: ent[aã]o| a[ií]| mesmo)*[.!]*$", frase)
    if not m or V.ACAO.get(V.norma(m.group(1))) not in ("tirar", "cortar", "deixar", "mutar", "aumentar", "diminuir",
                "mover"):
        return None
    return R("completar", pergunta=f"{m.group(2)[:1].upper()}{m.group(2)[
                1:]} o quê? Diga o nome: os textos, os zooms, os sons…",
             guardado=f"{m.group(1)} …")


def _sim_na_escolha(frase: str, ctx: dict) -> dict | None:
    """"sim" com uma escolha aberta não escolhe nada: mostra a mesma pergunta de novo."""
    abertas = [x["resposta"] for x in ctx["projeto"].get("pendencias") or [] if isinstance(x, dict) and isinstance(
        x.get("resposta"), dict)]
    if not abertas or abertas[-1].get("tipo") not in ("escolher", "baixar", "completar") or not re.fullmatch(
            r"(sim|ok|okay|pode|isso|claro|beleza|quero|pode ser|t[aá]|t[aá] bom|manda|bora|aham|uhum)( sim| mano| "
                    r"a[ií])*|(tira |apaga )?(s[oó] )?[oa]s? d[eao] (baixo|cima|lado|meio|esquerda|direita)",
            frase.strip(" .!").lower()):
        return None
    return {**R(abertas[-1]["tipo"]), **{k: v for k, v in abertas[-1].items() if k in R("")}}


def _ate_onde(frase: str, ctx: dict) -> dict | None:
    """"deixa até o final", "some em 1:30", "até 1:30": onde acaba o item que acabou de entrar."""
    alvo = _ultimo_alvo(ctx)
    x = A.item(ctx, alvo[1]) if alvo and alvo[0] == "item" else None
    m = re.match(r"(?i)(?:deixa |fica |vai |estica )?(?:el[ea] )?(?:at[eé]|(?:some|acaba|termina|sai) (?:em|no|aos?)) "
                 r"(?:(\d+):(\d\d)|o? ?(final|fim)(?: do v[ií]deo)?)$", frase)
    if not x or not m or x.get("inicio") is None:
        return None
    t = float(m.group(1)) * 60 + float(m.group(2)) if m.group(1) else A.total(ctx)
    p = A.faixa(ctx, t - 0.1, t)
    if not p or p[0]["video"] != x["video"] or p[0]["fim"] <= float(x["inicio"]) + 0.2:
        return R("completar", pergunta=f"{_nome_item(x)[:1].upper()}{_nome_item(x)[
                1:]} não chega até lá, porque o vídeo muda. "
                 "Até que tempo ele fica?", guardado="ele fica até …")
    return R("aplicado", f"{_nome_item(x)[:1].upper()}{_nome_item(x)[1:]}: fica até {mmss(t)}.", ops=[
        {"op": "item.mover", "id": x["id"], "video": x["video"], "inicio": x["inicio"], "fim": round(p[0]["fim"], 2)}])


_DO_VIDEO_N = r"(?: (?:d[oa]|n[oa]|em) v[ií]deo (\d+)| d[eo]l[ea]\b)?"
_NESIMA = re.compile(r"(?i)(?<!\w)(?:(?:([nd])?(?:a|as)|em) )?(?:(" + V.ORDINAL + r") (?:fala|frase)\b|(?:fala|frase) "
                     r"(?:n[uú]mero |n[º°.] ?)?(\d{1,2})(?=$|[,.!]| (?:e|do|da|no|na|em) ))" + _DO_VIDEO_N)


def _nesima_fala(frase: str, ctx: dict) -> tuple:
    """"na segunda fala do vídeo 1", "na fala 7": (o trecho da frase, a fala, quantas falas há ali). A fala é False se
    não existe; o trecho é None se a frase não conta fala nenhuma."""
    m = _NESIMA.search(frase)
    if not m or frase[:m.start()].count('"') % 2 or re.search(r"FALA|FRASE", m.group(0)):
        return None, None, 0                               # "escreve PRIMEIRA FALA aqui": é o texto
    ordem, k = A.ordem_dos_videos(ctx["projeto"]), V.ordinal(m.group(2)) if m.group(2) else int(m.group(3))
    dele = re.search(r"(?i) d[eo]l[ea]$", m.group(0))
    qual = _do_que_fala(ctx) if dele else None
    if m.group(4) and not 0 < int(m.group(4)) <= len(ordem) or dele and qual is None:
        return m, False, 0
    vs = [ordem[int(m.group(4)) - 1]] if m.group(4) else [qual[1] if qual[0] == "video" else qual[1][
        "video"]] if qual else ordem
    fs = [f for v in vs for f in A.frases_do_video(ctx, v)]
    return m, fs[k - 1 if k > 0 else k] if k and abs(k) <= len(fs) else False, len(fs)


_FAIXA_FALAS = re.compile(
        r"(?i)\b(d[ae]|desde a|a partir da|entre a) (" + V.ORDINAL + r")(?: fala| frase)? (?:(at[eé])(?: a)?|"
                          r"a|à|e a|e) (" + V.ORDINAL + r") (?:fala|frase)\b" + _DO_VIDEO_N)


def _faixa_de_falas(frase: str, ctx: dict) -> dict | None:
    """"corta da segunda até a quarta fala": do começo de uma ao fim da outra; "entre" é só o que há no meio."""
    m = _FAIXA_FALAS.search(frase)
    entre = m and V.norma(m.group(1)).startswith("entre")
    if not m or not entre and re.search(r"(?i) e (?:a )?" + V.ORDINAL + r" (?:fala|frase)", m.group(0)):
        return None
    dele = re.search(r"(?i)( (?:d[oa]|n[oa]|em) v[ií]deo \d+| d[eo]l[ea])?$", m.group(0)).group(0)
    (_m, x, tem), (_n, y, _t) = (_nesima_fala(f"a {w} fala{dele}", ctx) for w in m.group(2, 4))
    if not x or not y or x["final"] is None or y["final"] is None or y["final"] <= x["final"]:
        return R("completar", pergunta=f"Não achei essas duas falas{f' (são {tem} ao todo)' if tem
                else ''}. De que tempo "
                 "até que tempo?", guardado=f"{frase[:m.start()]}…{frase[m.end():]}")

    def acaba(f):
        return A.para_final(ctx, f["video"], max(f["inicio"], f["fim"] - 0.05)) or f["final"]
    a, b = (acaba(x), y["final"]) if entre else (x["final"], acaba(y))
    if b - a < 1:
        return R("completar", pergunta="Essas duas falas são coladas uma na outra. De que tempo até que tempo?",
                 guardado=f"{frase[:m.start()]}…{frase[m.end():]}")
    r = _interpretar(f"{frase[:m.start()].rstrip()} de {mmss(a)} a {mmss(b)}{frase[m.end():]}", ctx)
    if not r["ops"] or r["partes"]:
        return r
    from . import conferencia
    return {**R("confirmar", f"Entendi: {conferencia._lista(r['ops'], ctx)}, entre {_q(N._curto(x['texto'], 40))} e "
                             f"{_q(N._curto(y['texto'], 40))}. Faço assim?", ops=r["ops"]), "conferido": True}


def _na_fala(frase: str, ctx: dict) -> dict | None:
    """Faz o pedido em cima da fala contada ("a última fala do segundo vídeo"), sempre com cartão que mostra qual é."""
    frase = _qual_video(frase, ctx)[0]
    m, f, tem = _nesima_fala(frase, ctx)
    if m is None:
        return None
    r = _faixa_de_falas(frase, ctx)
    if r:
        return r
    dito = re.sub(r"(?i)^([nd])?(as?|em) ", "", m.group(0))
    if not f or f["final"] is None:
        quem = "ele" if m.group(4) or re.search(r" d[eo]l[ea]$", m.group(0)) else "a montagem"
        return R("completar", pergunta=f"Não achei a {dito}{f' ({quem} tem {tem})' if tem
                else ''}. Diga o tempo, ou uma "
                 "palavra que é dita ali.", guardado=f"{frase[:m.start()]}…{frase[m.end():]}")
    a, b = f["final"], A.para_final(ctx, f["video"], max(f["inicio"], f["fim"] - 0.05)) or f["final"]
    perto = re.search(r"(?i)\b(antes|depois|at[eé]|desde|a partir)$", frase[:m.start()].rstrip())
    if perto:                                              # "depois da segunda fala": o tempo onde ela acaba
        p = V.norma(perto.group(1))
        liga = "de " if p in ("antes", "depois", "a partir") else ""
        r = _interpretar(f"{frase[:m.start()].rstrip()} {liga}{mmss(b if p in ('depois', 'ate') else a)}"
                         f"{frase[m.end():]}", ctx)
        if not r["ops"] or r["partes"]:
            return r
        from . import conferencia
        return {**R("confirmar", f"Entendi: {conferencia._lista(r['ops'], ctx)}. A {dito} é "
                                 f"{_q(N._curto(f['texto'], 60))}, em {mmss(a)}. Faço assim?", ops=r["ops"]),
                "conferido": True}
    r = _um(_montar(f"{frase[:m.start()].strip()} de {mmss(a)} a {mmss(max(b, a + 1))}{frase[m.end():]}".strip(),
                ctx)[0])
    if not r or not any(x["ops"] or x["opcoes"] for x in r["partes"] or [r]):
        return r
    if re.search(r"(?i)\b(?:deix|fic|mant|qu(?:er|ero))\w* (?:s[oó]|somente|apenas)\b", frase[:m.start()]) or sum(
            o["op"] == "trecho.cortar" for o in r["ops"]) > 1:      # "deixa só a primeira fala": o corte é do resto
        return {**R("confirmar", f"{r['resumo'].rstrip('?. ')}? A {dito} é {_q(N._curto(f['texto'], 60))}.",
                    ops=r["ops"]), "conferido": True} if r["ops"] else r
    curto = 3.0                                            # zoom, texto e som duram o de sempre; o resto, a fala toda

    def acerta(o):
        if o.get("video") is None or o.get("inicio") is None or o["op"].startswith(("musica.", "trecho.mover")):
            return o
        fim = f["fim"] if o["op"] in ("trecho.cortar", "volume.definir", "legenda.esconder") or o.get("tipo") in (
            "velocidade", "lento") else min(max(f["fim"], f["inicio"] + 1.0), f["inicio"] + curto)
        return {**o, "video": f["video"], "inicio": round(f["inicio"], 2), "fim": round(fim, 2)}
    folhas = [{**x, "ops": [acerta(o) for o in x["ops"]], "opcoes": [
        {**y, "ops": [acerta(o) for o in y["ops"]]} for y in x["opcoes"]]} for x in r["partes"] or [r]]
    onde = f"em {mmss(a)}, em {_q(N._curto(f['texto'], 60))}"
    from . import conferencia
    folhas = [x if x["opcoes"] or not x["ops"] else {**R("confirmar", f"Entendi: {conferencia._lista(x['ops'],
                ctx)}, na {dito} "
                                                        f"({_q(N._curto(f['texto'], 60))}). Faço assim?", ops=x["ops"])}
              for x in folhas]
    for x in folhas:
        if x["opcoes"]:
            x["pergunta"] = f"{re.split(r' em [0-9]| de [0-9]', x['pergunta'])[0].rstrip('?')} {onde}?"
    return {**(R("varios", r["resumo"], partes=folhas) if r["partes"] else folhas[0]), "conferido": True}


# ------------------------------------------------------------------ uma frase, vários pedidos ou vários alvos
_NUM = r"(?:dois|duas|tr[eê]s|quatro|cinco|seis|sete|oito|nove|dez|\d{1,2})"
_VIDEOS_N = re.compile(
        r"(?i)\b(n|d|em |de )?(?:[oa]s )?(?:(" + _NUM + r") (primeir|[uú]ltim)os|(primeir|[uú]ltim)os (" +
                       _NUM + r")) v[ií]deos\b")
_FALAS_N = re.compile(r"(?i)(?<!\w)(n|d)?as (?:(" + _NUM + r") (primeir|[uú]ltim)as|(primeir|[uú]ltim)as (" + _NUM +
                      r")) (?:falas|frases)\b" + _DO_VIDEO_N)
_FALAS_LISTA = re.compile(r"(?i)(?<!\w)(n|d)?as (?:falas|frases) (\d{1,2}(?:(?:, ?| e )\d{1,2})+)" + _DO_VIDEO_N)
_FALA_DE_CADA = re.compile(
        r"(?i)((?<!\w)(?:[nd]?a )?(?:" + V.ORDINAL + r") (?:fala|frase)) d(?:e|os|e todos os|e ambos os)"
                           r"(?: cada(?: um dos)?| " + _NUM + r")?(?: v[ií]deos?)")
_CADA_VIDEO = re.compile(r"(?i)\b(?:cada|todos os|ambos os|ambos|[nd]?os " + _NUM + r") v[ií]deos?\b")
_FALAS_E = re.compile(r"(?i)(?<!\w)([nd]?a) (" + V.ORDINAL + r")(?: fala| frase)? e (?:[nd]?a )?(" + V.ORDINAL +
                      r") ((?:fala|frase)s?)\b" + _DO_VIDEO_N)
_LUGAR_NO_FIM = re.compile(
    r"(?i) (?:bem |s[oó] |l[aá] |logo )?(?:(?:em|aos?|de|perto de|depois de|antes de|no minuto) "
            r"\d+(?::\d|\s(?:min|seg)).*|"
    r"(?:aqui|agora|ali|nessa hora|nesse momento)\b.*|(?:n|d)?[oa]s? (?:come[cç]|in[ií]cio|fi(?:m|n(?!an))).*|"
    r"n[oa]s? (?:meio|metade) d.*|(?:quando|na hora|na parte|no momento|assim que|toda vez|cada vez|sempre que) .+|"
    r"(?:em|[nd][oa]s?) (?:(?:cada|todos os|todas as|ambos "
            "os|ambos|" + _NUM + "|" + V.ORDINAL + r"|primeir\w+|[uú]ltim\w+) )*"
    r"(?:v[ií]deos?|falas?|frases?)\b.*|(?:antes|depois) d[aoe]s? .+)$")
_EMENDA = re.compile(
        r"(?i)(?:\s*[,;]\s*(?:e )?|\s+e\s+)(?:(?-i:depois|tamb[eé]m|a[ií]|da[ií]|ent[aã]o|em seguida)[, ]+)*"
                     r"(?=\w)|\s+(?-i:depois|em seguida)\s+(?=\w)")
_SO_AQUI = {"por", "escrever", "congelar", "tremer", "aproximar", "repetir", "lento", "acelerar", "mutar"}
_DE_POR = {"zoom", "tremor", "replay", "congelar", "transicao", "raiva", "lento", "efeito", "texto", "titulo", "meme",
           "som", "emoji", "velocidade", "imagem"}


def _acao_de(pedaco: str) -> tuple:
    """(verbo, coisas) de um pedaço de frase: ("por", {"zoom"}). ("", set()) = não é um pedido."""
    ws = [V.norma(w) for w in re.findall(r"[^\W_]+", re.sub(r'"[^"]*"', "¤", _LUGAR_NO_FIM.sub("", " " + pedaco)))]
    while ws and ws[0] in ("e", "ai", "depois", "tambem", "agora", "entao", "ja", "so", "mais", "um", "uma", "outro",
                           "outra", "o", "a"):
        ws.pop(0)
    verbo = V.ACAO.get(ws[0], "") if ws else ""
    dita = verbo == "escrever" or bool({"texto", "titulo"} & {V.OBJETO.get(w) for w in ws})
    coisas = {"texto"} if dita and verbo in ("por", "escrever", "") else {V.OBJETO.get(w) or (
        "midia" if V.REACAO.get(w) else "transicao" if w in ("flash", "fade") else "") for w in ws} - {""}
    return verbo, coisas


_GRITO = r"(?:[A-ZÀ-Ú\d$@#][A-ZÀ-Ú\d!?$%.,'’-]*)"
_DITADO = re.compile(
        r"((?:^|\s)(?:[Ee]screv|[Dd]igit)\w*(?: a[ií]| na tela| o texto| assim)* )(" + _GRITO + "(?: " + _GRITO +
                     r")*(?: e " + _GRITO + "(?: " + _GRITO + r")*)*)(?=$|[,.;]| [a-zà-ú])")


def _ditado_entre_aspas(frase: str) -> str:
    """Depois de "escreve", o que está em MAIÚSCULAS é o texto inteiro: "BORA", "VALEU e TCHAU" não são conversa."""
    def aspas(m):
        t = m.group(2)
        partes = t.split(" e ")
        if not re.search(r"[A-ZÀ-Ú]{2}", t) or len(partes) == 1 and not set(V.norma_frase(t)) & V.ENCHE:
            return m.group(0)
        return f'{m.group(1)}"{t}"'
    return frase if '"' in frase or not re.search(r"[a-zà-ú]", frase) else _DITADO.sub(aspas, frase)


def _pedacos_de(frase: str) -> list:
    """"bota um zoom e depois uma risada quando eu falar X" -> ["bota um zoom", "bota uma risada quando eu falar X"].
    Só divide onde começa outro pedido; [] = é um pedido só."""
    fora = [(m.start(), m.end()) for m in re.finditer(r'"[^"]*"', frase)]
    out, ate = [], 0
    for m in _EMENDA.finditer(frase):
        if any(a < m.start() < b for a, b in fora) or m.start() < ate:
            continue
        resto, antes = frase[m.end():], frase[ate:m.start()]
        w = V.norma((re.match(r"[^\W_]+", resto) or [""])[0])
        nome = re.match(r"(?i)(?:(?:mais )?uma?|outr[oa]) ([^\W_]+)|([^\W_]+)", resto)
        w2 = V.norma((nome.group(1) or nome.group(2)) if nome else "")
        va, ca = _acao_de(antes)
        if not va and not (ca and not out) or not ca and va not in _SO_AQUI | {"cortar"}:
            continue
        # "e FICA em 0:08"
        outro = va == "escrever" and re.match(r"[A-ZÀ-Ú]{2}", resto) and re.search(r"[a-zà-ú]", resto)
        if w in V.ACAO and w not in V.OBJETO and not outro:
            vb, cb = _acao_de(resto)
            if not cb and vb not in _SO_AQUI | {"cortar", "acelerar"}:
                continue
            out.append(antes)
        elif va == "escrever" and re.match(r'(?:"[^"]+"|[A-ZÀ-Ú\d][A-ZÀ-Ú\d!?$%.,]+(?: [A-ZÀ-Ú\d!?$%.,]+)*) '
                                           r"(?:n[oa]s?|em|quando|aqui|aos?) ", resto) and _LUGAR_NO_FIM.search(antes):
            out.append(antes)                              # "escreve INICIO na primeira fala e FIM na última"
            frase = f"{frase[:m.end()]}escreve {resto}"
        elif re.match(r"(?i)[oa]s? ([^\W_]+)", resto) and va == "tirar" and (x := V.norma(resto.split()[1])) and (
                V.OBJETO.get(x) or V.REACAO.get(x)):       # "tira o som da última fala e a música"
            out.append(antes)
            frase = f"{frase[:m.end()]}tira {resto}"
        elif (V.OBJETO.get(w2) in _DE_POR - {"efeito", "velocidade"} or V.REACAO.get(w2) or w2 in ("flash",
                "fade")) and (
                va in ("por", "") and "texto" not in ca or va == "escrever" and nome.group(1) and re.search(
                    r'"|\b[A-ZÀ-Ú]{2}', antes)):
            out.append(antes)
            frase = f"{frase[:m.end()]}{'bota ' if va else ''}{resto}"
        else:
            continue
        ate = m.end()
    return [x.strip(" ,.;") for x in [*out, frase[ate:]]] if out else []


def _quantia(w: str) -> int:
    return int(w) if w.isdigit() else K.NUMEROS.get(V.norma(w), 0)


# "zoom no pedágio e na onda": dois momentos, os dois ditos no vídeo
_DUAS_PONTAS = re.compile(
        r"(?i)(.+?) (no (?:come[cç]o|in[ií]cio)) e (?:tamb[eé]m )?(?:no )?(final|fim)(?: do v[ií]deo)?$")
_DOIS_DITOS = re.compile(
        r"(?i)(.+?) (n[oa]|quando (?:eu |ele |ela )?fal\w+) ([^\W\d_]+(?: [^\W\d_]+)?) e (?:tamb[eé]m )?"
                         r"(n[oa]|quando (?:eu |ele |ela )?fal\w+) ([^\W\d_]+(?: [^\W\d_]+)?)$")


def _um_por_um(frase: str, ctx: dict) -> tuple:
    """Vários alvos numa frase viram uma frase por alvo: "nos dois últimos vídeos", "nas duas primeiras falas", "a
    primeira fala de cada vídeo". Devolve (frases, pergunta se a conta não fecha)."""
    ordem = A.ordem_dos_videos(ctx["projeto"])
    if '"' in frase and re.search(r'"[^"]*(v[ií]deo|fala|frase)', frase):
        return [frase], ""
    frase = re.sub(r"(?i)\b((?:come[cç]o|in[ií]cio|fim|final|meio) d[oa]s (?:dois|tr[eê]s|quatro|[2-9]))(?=$|[,.!]| "
            "e )",
                   r"\1 vídeos", frase)                    # "no fim dos 2"
    m = _VIDEOS_N.search(frase)
    if m and not re.search(r"(?i)\b(entre|ordem|junt\w+|invert\w+|troc\w+|lado a lado)\b", frase):
        n, fim = _quantia(m.group(2) or m.group(5)), V.norma(m.group(3) or m.group(4)) == "ultim"
        if n > len(ordem):
            return [], f"Você tem {len(ordem)} vídeo{'s' if len(ordem) > 1 else ''}, e não {n}. Em qual eu faço?"
        ks = range(len(ordem) - n + 1, len(ordem) + 1) if fim else range(1, n + 1)
        liga = {"n": "no", "em": "no", "d": "do", "de": "do"}.get((m.group(1) or "").strip().lower(), "o")
        return [f"{frase[:m.start()]}{liga} vídeo {k}{frase[m.end():]}" for k in ks], ""
    if re.search(r"(?i)\b(?:deix|fic|mant)\w* (?:s[oó]|somente|apenas) ", frase) and re.search(
            r"(?i)\b(falas|frases)\b", frase) and not re.search(r"(?i)\b(e|,) (bot|escrev|coloc|p[oõ]e)", frase):
        return [], "Deixar só isso corta todo o resto. De que tempo até que tempo eu deixo?"
    m = _FALAS_N.search(frase)
    if m:
        n, fim = _quantia(m.group(2) or m.group(5)), V.norma(m.group(3) or m.group(4)) == "ultim"
        dele = m.group(0)[re.search(r"(?i)(?:falas|frases)\b", m.group(0)).end():]
        nomes = {-1: "última", -2: "penúltima", -3: "antepenúltima", 1: "primeira", 2: "segunda", 3: "terceira"}
        if fim:
            tem = _nesima_fala(f"a primeira fala{dele}", ctx)[2]
            ks = [k - tem - 1 if k - tem - 1 >= -3 else k for k in range(tem - n + 1, tem + 1)]
        else:
            ks = list(range(1, n + 1))
        if n > 6 or n < 1:
            return [], "São muitas falas de uma vez. Diga de que tempo até que tempo."
        return [f"{frase[:m.start()]}{(m.group(1) or '').lower()}a {nomes.get(k, f'{k}ª')} fala{dele}{frase[m.end():]}"
                for k in ks], ""
    m = _FALAS_LISTA.search(frase)
    if m:                                                  # "corta as falas 2 e 3"
        dele = re.search(r"(?i)( (?:d[oa]|n[oa]|em) v[ií]deo \d+| d[eo]l[ea])?$", m.group(0)).group(0)
        return [f"{frase[:m.start()]}{(m.group(1) or '').lower()}a fala {k}{dele}{frase[m.end():]}" for k in re.findall(
            r"\d+", m.group(2))], ""
    fala = r"[nd]?a (?:" + V.ORDINAL + r" (?:fala|frase)|(?:fala|frase) \d+)(?: d[oa] v[ií]deo \d+| d[oa] " + (
        V.ORDINAL + r" v[ií]deo)?")
    hora = (r"(?:em|aos) \d+(?::\d\d|(?: e \d+)? (?:min|seg)\w*)|"
            r"n[oa] (?:come[cç]o|in[ií]cio|fi(?:m|nal))(?: do v[ií]deo)?|aqui")
    m = re.match(rf"(?i)(.+?) ({fala}) e (?:tamb[eé]m )?({hora})$", frase) or re.match(
        rf"(?i)(.+?) ({hora}) e (?:tamb[eé]m )?({fala})$", frase)
    if m:                                                  # "em 1:00 e na última fala"
        return [f"{m.group(1)} {m.group(2)}", f"{m.group(1)} {m.group(3)}"], ""
    m = re.match(rf"(?i)(.+?) ({hora})[ ,]+(?:e )?(?:depois|da[ií]|a[ií]) (?:outr[oa] )?({hora})$", frase)
    if m:                                                  # "zoom em 1:00 depois em 2:00"
        return [f"{m.group(1)} {m.group(2)}", f"{m.group(1)} {m.group(3)}"], ""
    m = _DUAS_PONTAS.match(frase)
    if m:
        return [f"{m.group(1)} {m.group(2)}", f"{m.group(1)} no {m.group(3)}"], ""
    m = _DOIS_DITOS.match(frase)
    if m and all(A.ditas(ctx, w) and V.norma(w) not in ("comeco", "inicio", "fim", "final", "meio") for w in m.group(
                3, 5)):
        return [f"{m.group(1)} {m.group(2)} {m.group(3)}", f"{m.group(1)} {m.group(4)} {m.group(5)}"], ""
    m = _FALA_DE_CADA.search(frase)
    if m and len(ordem) > 1:
        return [f"{frase[:m.start()]}{m.group(1)} do vídeo {k}{frase[m.end():]}" for k in range(1, len(ordem) + 1)], ""
    m = _FALAS_E.search(frase)
    if m and not re.search(r"(?i)\bentre $", frase[:m.start()]):
        dele = m.group(0)[re.search(r"(?i)(?:fala|frase)s?(?=$| d| n| em)", m.group(0)).end():] if m.group(5) else ""
        return [f"{frase[:m.start()]}{m.group(1)} {x} fala{dele}{frase[m.end():]}" for x in m.group(2, 3)], ""
    return [frase], ""


_ENTRE_VIDEOS = re.compile(
        r"(?i)\bentre (?:os? )?(?:(v[ií]deos?) )?(" + V.ORDINAL + r"|\d{1,2}) (?:(v[ií]deo) )?e (?:o )?"
                           r"(?:(v[ií]deo) )?(" + V.ORDINAL + r"|\d{1,2})(?: (v[ií]deo))?(?![\w:])")


_MENOS_ESTE = re.compile(
    r"(?i)[ ,]+(?:menos|exceto|tirando|fora|sem ser|a n[aã]o ser|salvo|com exce[cç][aã]o d[aeo]s?|poupando) "
            "(.+?)[.!]*$")
_TODOS_OS = re.compile(
        r"(?i)\b(em |n|d|de )?(?:tudo|tod[oa]s?|cada)(?: os| as| um dos| uma das)?(?: ([^\W\d_]+))?( .+)?$")


def _excluidos(dito: str, ctx: dict) -> tuple:
    """O que "menos o segundo", "tirando o do meio", "exceto o ANTES" deixa de fora: (vídeos, itens)."""
    from . import conferencia
    ordem, limpo = A.ordem_dos_videos(ctx["projeto"]), re.sub(r"(?i)^(?:em |de |[nd])?[oa]s? ", "", dito.strip(' "'))
    if re.search(r"(?i)\b(falas?|frases?|parte|peda[cç]o|m[uú]sica|legenda)\b|\d:\d|\d (?:seg|min)", limpo):
        return [], set()
    itens = {x[0] for x in conferencia._coisas(ctx) if len(x[2]) > 1 and V.norma_sp(x[2]) == V.norma_sp(
        re.sub(r"(?i)^(?:texto|t[ií]tulo|som|meme) ", "", limpo))}
    if itens:
        return [], itens
    m = re.fullmatch(r"(?i)(?:v[ií]deo )?(?:do |de )(meio|come[cç]o|in[ií]cio|fim|final)", limpo)
    if m:
        k = {"m": (len(ordem) + 1) // 2 if len(ordem) % 2 else 0, "c": 1, "i": 1, "f": len(ordem)}[V.norma(m.group(
                1))[0]]
        return ([ordem[k - 1]], set()) if k else ([], set())
    m = _VIDEOS_N.search(f"os {limpo}" if not limpo.startswith("os ") else limpo) or re.fullmatch(
        r"(?i)()?(" + _NUM + r") (primeir|[uú]ltim)os", limpo)
    if m:
        n = _quantia(m.group(2) or m.group(5))
        fim = V.norma(m.group(3) or m.group(4)) == "ultim"
        return (ordem[-n:] if fim else ordem[:n]) if n < len(ordem) else [], set()
    ks = [int(limpo)] if limpo.isdigit() else [int(k) for k in re.findall(r"(?i)v[ií]deos? (\d+)", limpo)] + [
        V.ordinal(w) for w in re.findall(r"(?i)(?<!\w)(" + V.ORDINAL + r")(?!\w)", limpo)]
    vs = [ordem[k - 1 if k > 0 else k] for k in ks if k and -len(ordem) <= k <= len(ordem)]
    if not vs and re.search(r"(?i)v[ií]deo", limpo):
        k = re.search(r"(?i)v[ií]deo (\d+)", _qual_video(f"acelera o {limpo}", ctx)[0])
        vs = [ordem[int(k.group(1)) - 1]] if k and 0 < int(k.group(1)) <= len(ordem) else []
    return vs, set()


def _um_so(w: str) -> str:
    """"amarelos" -> "amarelo", "maiores" -> "maior"."""
    return re.sub(r"(?i)\b(maior|menor)es\b", r"\1", re.sub(r"(?i)\b([^\W\d_]{3,}[aoe])s\b", r"\1", w))


def _em_cada_item(verbo: str, itens: list, resto: str, ctx: dict) -> list | None:
    """Faz o pedido em cada item, um por um. None = em algum deles a leitura mexeu noutra coisa."""
    rs = []
    for x in itens:
        i = A.item(ctx, x[0])
        nome = f"o texto {x[2]}" if x[1] == "texto" else f"{_nome_item(i).split(' ')[0]} {x[2]}" if x[2] else (
            f"{_nome_item(i)} de {_final_item(ctx, i)}")
        r = _interpretar_tudo(re.sub(r"\s+", " ", f"{verbo} {nome} {_um_so(resto)}").strip(), {
            **ctx, "selecionado": x[0], "ultimo": x[0]})
        if r["partes"] or r["tipo"] not in ("aplicado", "confirmar") or not r["ops"] or any(
                o.get("id") != x[0] for o in r["ops"]):
            return None
        rs.append(r)
    return rs


def _num_cartao(rs: list, ctx: dict, fim: str = "") -> dict:
    from . import conferencia
    r = _tudo_junto([conferencia.so_cartao(x, ctx) for x in rs], ctx)
    if r["tipo"] == "confirmar" and fim:
        r["resumo"] = re.sub(r"( Faço assim\?)", lambda m: fim + m.group(1), r["resumo"], count=1)
    return r


def _todos_menos(frase: str, ctx: dict) -> dict | None:
    """"acelera todos os vídeos menos o do meio", "aumenta todos os textos exceto o FEIRA": faz nos outros, um por um, e
    diz o que ficou de fora. O excluído nunca entra na proposta."""
    from . import conferencia
    m = _MENOS_ESTE.search(frase)
    k = m and re.fullmatch(r"(?i)[oa] (come[cç]o|in[ií]cio|fim|final|finalzinho)(?: d(?:o|ele) ?(?:v[ií]deo)?)?",
                m.group(1))
    if k and re.match(r"(?i)(acelera|mut|silenci|tira o som|abaixa o som|aumenta o som)\w*( o v[ií]deo| tudo| o som"
                      r"| de tudo| do v[ií]deo| todo| inteiro)*$", frase[:m.start()]):
        ponta = "começo" if V.norma(k.group(1))[0] in "ci" else "final"
        return _guardar(R("completar", pergunta=f"O {ponta} fica como está. De que tempo até que tempo eu faço isso?",
                          guardado=f"{frase[:m.start()]} de …"), frase, ctx)
    if m and re.match(r"(?i)(cort|tir|apag|remov)\w* tudo$", frase[:m.start()]) and re.search(
            r"(?i)\b(fala|frase)\b", m.group(1)):
        return _interpretar_tudo(f"deixa só {m.group(1)}", ctx)       # "corta tudo menos a primeira fala"
    if m and not re.search(r"(?i)\b(tud|tod|cada)", frase[:m.start()]):
        nome = r"(?=(v[ií]deos|textos|t[ií]tulos|zooms|sons|memes|tremidas|risadas)\b)"
        antes = re.sub(r"(?i)\b(n|d)?[oa]s " + nome, lambda k: {
            "n": "em ", "d": "de "}.get((k.group(1) or "").lower(), "") + "todos os ", frase[:m.start()], count=1)
        frase = antes + frase[m.start():]
        m = _MENOS_ESTE.search(frase)
    t = _TODOS_OS.search(frase[:m.start()]) if m and frase[:m.start()].count('"') % 2 == 0 else None
    if not t:
        return None
    obj, resto = V.OBJETO.get(V.norma(t.group(2) or ""), ""), (t.group(3) or "").strip()
    if t.group(2) and not obj:
        obj, resto = "", f"{t.group(2)} {resto}".strip()
    verbo, liga = frase[:t.start()].strip(), (t.group(1) or "").strip().lower()
    if verbo and not _acao_de(verbo)[0] and _acao_de(verbo)[1] & {"midia", "zoom", "tremor", "transicao"}:
        verbo = f"bota {verbo}"                            # "palmas em todo vídeo menos no 1"
    if re.fullmatch(r"(?i)(?:(?:bot\w+|coloc\w+|deix\w+|quero|p[oõ]e) )?(?:a )?legenda", verbo) and obj == "video":
        vids, _i = _excluidos(m.group(1), ctx)             # "legenda em todos os vídeos menos no segundo": some só nele
        if len(vids) == 1:
            k = A.ordem_dos_videos(ctx["projeto"]).index(vids[0]) + 1
            return _so_propor(_interpretar_tudo(f"tira a legenda do vídeo {k}", ctx), ctx)
    vids, itens = _excluidos(m.group(1), ctx)
    acao = _acao_de(verbo)
    do_tipo = conferencia._tipos([V.norma(t.group(2) or "")]) - {"video", "legenda", "musica"}
    if do_tipo and not itens:                              # "todos os textos menos o primeiro": o primeiro TEXTO
        vids, itens = [], {x[0] for x in conferencia._quais(re.sub(r"(?i)^[oa]s? ", "", m.group(1)), [
            x for x in conferencia._coisas(ctx) if x[1] in do_tipo])}
        if acao[0] in ("tirar", "cortar") and itens:
            return None
    ordem = A.ordem_dos_videos(ctx["projeto"])
    if obj in ("video", "") and vids and verbo:
        fica = [v for v in ordem if v not in vids]
        liga = {"n": "no", "em": "no", "d": "do", "de": "do"}.get(liga, "o")
        rs = [_interpretar_tudo(re.sub(r"\s+", " ", f"{verbo} {liga} vídeo {ordem.index(v) + 1} {resto}").strip(), ctx)
              for v in fica]
        if rs and all(not r["partes"] and r["tipo"] in ("aplicado", "confirmar") and r["ops"] and {
                o.get("video") for o in r["ops"]} == {v} for r, v in zip(rs, fica)):
            fora = " e ".join(f"o vídeo {ordem.index(v) + 1}" for v in vids)
            return _num_cartao(rs, ctx, f" Fica de fora: {fora}.")
        if all(r["tipo"] == "escolher" for r in rs):
            return None
    tipos = conferencia._tipos([V.norma(t.group(2) or "")]) - {"video", "legenda", "musica"}
    if itens and not obj and not tipos:
        tipos = {x[1] for x in conferencia._coisas(ctx) if x[0] in itens}      # "aumenta todos menos o ANTES"
    verbo = verbo or ("deixa" if tipos and resto else "")
    if tipos and itens and acao[0] not in ("tirar", "cortar") and verbo:
        todos = [x for x in conferencia._coisas(ctx) if x[1] in tipos]
        fica = [x for x in todos if x[0] not in itens]
        if not fica and todos:
            return _so_diz("Só tem esse, e você disse para deixar. Não mexi em nada.")
        rs = _em_cada_item(verbo, fica, resto, ctx) if fica else None
        if rs:
            fora = conferencia._dizer([x for x in todos if x[0] in itens], ctx)
            return _num_cartao(rs, ctx, f" Fica de fora: {fora}.")
    if tipos and acao[0] in ("tirar", "cortar") and itens or not (vids or itens) and acao[0] in ("tirar",
                "cortar") and (
            obj != "video"):
        return None                                        # apagar com exceção já tem o cartão "Fica: …"
    if not (vids or itens or obj == "video" or tipos):
        return None
    return _guardar(R("completar", pergunta=f"Não sei fazer em todos menos {_q(m.group(
                1))} de uma vez. Diga em qual eu "
                                            "faço, um de cada vez.", guardado=f"{verbo} …"), frase, ctx)


def _so_diz(texto: str) -> dict:
    return R("info", texto)


def _nada_do_excluido(frase: str, r: dict, ctx: dict) -> dict:
    """Última porta da exceção: o que a pessoa mandou deixar nunca aparece na proposta."""
    m = _MENOS_ESTE.search(frase)
    if not m or frase[:m.start()].count('"') % 2 or not re.search(
            r"(?i)\b(tud|tod|cada\b|[oa]s )", frase[:m.start()]):
        return r
    vids, itens = _excluidos(m.group(1), ctx)
    ops = [o for x in r["partes"] or [r] for o in x["ops"] + [y for z in x["opcoes"] for y in z.get("ops") or []]]
    ponta = re.fullmatch(r"(?i)(?:n?[oa] )?(come[cç]o|in[ií]cio|fim|final|meio)(?: d(?:o|ele|esse) ?(?:v[ií]deo)?)?",
                         m.group(1))
    if ponta:                                              # "acelera tudo menos o começo" e pegou justo o começo
        ts = [t for o in ops if o.get("inicio") is not None for t in [A.para_final(
            ctx, o.get("video"), float(o["inicio"]))] if t is not None]
        n = V.norma(ponta.group(1))[0]
        if ts and (n in "ci" and min(ts) < 1 or n == "f" and max(ts) > A.total(ctx) - 8 or n == "m"):
            return _guardar(R("completar", pergunta=f"Você disse para deixar {_q(m.group(
                        1))} de fora. De que tempo até "
                                                    "que tempo eu faço?", guardado=f"{frase[:m.start()]} …"), frase,
                                                                ctx)
    if not any(o.get("id") in itens or o.get("video") in vids and not o.get("id") for o in ops):
        return r
    return _guardar(R("completar", pergunta=f"Você disse para deixar {_q(m.group(
                1))} de fora, e eu não sei separar isso. "
                                            "Em qual eu faço? Diga um de cada vez.", guardado="…"), frase, ctx)


def _poe_de_volta(frase: str, ctx: dict) -> dict | None:
    """"tira a legenda", "põe de novo": desfaz o que acabou de tirar."""
    if not re.fullmatch(r"(?i)(?:n[aã]o,? |opa,? |ah,? |melhor )?(?:p[oõ]e|bota|coloca|volta|deixa)(?: el[ea]s?| "
            "isso)? "
                        r"(?:de novo|de volta|outra vez|como (?:tava|estava))[.!]*", frase.strip()):
        return None
    ult = K.valendo(ctx["projeto"])
    if not ult or not ult[-1].get("ops") or not all(_apaga_algo(o) or o.get("op") == "musica.apagar"
                                                    for o in ult[-1]["ops"]):
        return None
    return R("controle", f"Desfaço este pedido: {_q(str(ult[-1].get('resumo') or ult[-1].get('frase') or '').rstrip(
                '.'))}.",
             botoes=[{**_bt("desfazer", "Desfazer"), "n": ult[-1]["n"], "agora": True}])


def _ate_o_fim_deste(frase: str, ctx: dict) -> str:
    """"acelera esse pedaço até o fim do vídeo": de onde está parado até o fim DESTE vídeo."""
    m = re.search(r"(?i)\b(?:ess[ea]|est[ea]|d?aqui)(?: (?:peda[cç]o|parte|trecho))?(?: aqui)? at[eé] o (?:fim|final)"
                  r"(?: d(?:o|esse|este) v[ií]deo)?$", frase)
    a = A.agulha(ctx) if m and not frase[:m.start()].count('"') % 2 else None
    if not a or len(A.ordem_dos_videos(ctx["projeto"])) < 2 or not re.search(r"(?i)v[ií]deo$", frase):
        return frase
    x = A.para_final(ctx, a["video"], a["s"])
    y = [t for t in (A.para_final(ctx, k["video"], k["fim"] - 0.05) for k in ctx["projeto"]["trechos"]
                     if k["video"] == a["video"]) if t is not None]
    antes = re.sub(r"(?i) (?:de|n[oa]|d[oa]|a partir)$", "", frase[:m.start()].rstrip())
    return f"{antes} de {mmss(x)} a {mmss(max(y))}" if x is not None and y and max(y) - x > 1 else frase


_TIPO_PELO_NOME = set(
        "musica musicas texto textos titulo titulos legenda legendas zoom zooms som sons video videos meme memes "
                      "efeito efeitos emoji imagem tremida replay transicao volume voz".split())


def _nome_igual_a_palavra(frase: str, ctx: dict) -> dict | None:
    """"tira a batida" com um som "Batida grave" no vídeo: o nome do item vale mais que a palavra "batida" (música). Se
    também há música, pergunta qual."""
    m = re.match(r"(?i)((?:[^\W\d_]+)) (?:s[oó] )?([oa]) (.+?)[.!]*$", frase.strip())
    dito = V.norma_frase(m.group(3)) if m else []
    if not dito or V.ACAO.get(V.norma(m.group(1))) not in ("tirar", "diminuir", "aumentar", "mutar", "mover", "riscar"):
        return None
    tipo = V.OBJETO.get(dito[0], "")
    if dito[0] in _TIPO_PELO_NOME and len(dito) == 1 or not tipo or len(dito) > 5:
        return None
    itens = [x for x in ctx["projeto"].get("itens") or [] if x.get("tipo") in ("texto", "midia") and V.norma_frase(str(
        x.get("texto") or x.get("nome") or ""))[:len(dito)] == dito]
    if not itens or tipo in ("texto", "titulo") and all(x["tipo"] == "texto" for x in itens):
        return None

    def faz(x):
        return _interpretar(f"{m.group(1)} isso", {**ctx, "selecionado": x["id"], "ultimo": x["id"]})
    rs = [(x, faz(x)) for x in itens]
    rs = [(x, r if r["ops"] and all(o.get("id") == x["id"] for o in r["ops"]) else R("aplicado", "", ops=[
        {"op": "item.apagar", "id": x["id"]}] if V.ACAO[V.norma(m.group(1))] == "tirar" else [])) for x, r in rs]
    rs = [(x, r) for x, r in rs if r["ops"]]
    inteiro = [k for k in rs if V.norma_frase(str(k[0].get("texto") or k[0].get("nome"))) == dito]
    if not rs:
        return None
    outra = _interpretar(f"{m.group(1)} a música", ctx) if tipo == "musica" and ctx["projeto"].get("musicas") else None
    if inteiro and len(inteiro) == 1:
        rs, outra = inteiro, None
    if len(rs) == 1 and not (outra and outra["ops"]):
        x = rs[0][0]
        return R("aplicado" if len(dito) > 1 or not outra else "confirmar", (rs[0][1]["resumo"] or
                 f"Tirei {_nome_item(x)} de {_final_item(ctx, x)}."), ops=rs[0][1]["ops"])
    ops = [{"id": f"o{k}", "rotulo": f"{_final_item(ctx, x)} · {_nome_item(x)}", "ops": r["ops"]} for k, (x,
                r) in enumerate(
        rs, 1)]
    if outra and outra["ops"]:
        nome = str((ctx["projeto"]["musicas"][0]).get("nome") or "")
        ops.append({"id": f"o{len(ops) + 1}", "rotulo": f"a música{' ' + _q(nome) if nome else ''}", "ops": outra[
                "ops"]})
    return R("escolher", pergunta=f"Qual {_q(m.group(3))}?", opcoes=ops)


_ESTADO = re.compile(r"(?i)^(?:ser[aá] que )?(?:.*? )?(?:t[aá]|est[aá]|t[aã]o|est[aã]o|ficou|ficaram|tem)\b.*\?\s*$")


def _so_perguntou(frase: str, r: dict) -> dict:
    """"tá sem som o segundo vídeo?" pergunta como está: não vira ação."""
    if not _ESTADO.match(frase) or not any(x["ops"] for x in r["partes"] or [r]) or any(
            V.ACAO.get(w) and w not in ("ta", "ficou", "corta", "volta") and not re.search(r"[ai]d[oa]s?$|ou$", w)
            for w in V.norma_frase(frase)) or re.search(
                r"(?i)\b(como|d[aá] (?:pra|para)|pode|poderia|consegue|que tal|e "
                        r"se|quero|queria|muito|demais|pouco)\b", frase):
        return r
    return R("info", "Isso eu não sei responder, e não mexi em nada. Toque no vídeo para ver como está. Para mudar, "
            "peça: "
             "\"tira o som do vídeo 2\", por exemplo.")


def _em_vez_de(frase: str, ctx: dict) -> str:
    """"em vez de palmas bota risada": tem pedido, não é recusa. Só põe a risada; as palmas ficam se já estavam."""
    m = re.match(r"(?i)(?:em vez|ao inv[eé]s|no lugar) d[aeo]s? (.+?),? "
                 r"((?:bot|coloc|p[oõ]e|quero|usa|escrev|deix)\w*) (.+)$",
                frase)
    dito = V.norma_sp(re.sub(r"(?i)^(?:o )?(?:texto|t[ií]tulo) ", "", m.group(1))) if m else ""
    if dito and any(x.get("tipo") == "texto" and V.norma_sp(x.get("texto") or "-") == dito for x in ctx["projeto"].get(
            "itens") or []):                               # "em vez de NOITE 5 escreve NOITE DE CHUVA": troca o texto
        return f"no texto {re.sub(r'(?i)^(?:o )?(?:texto|título) ', '', m.group(1))} coloca {m.group(3)}"
    w = V.norma_frase(m.group(1))[-1:] if m else []
    if not w or not (V.REACAO.get(w[0]) or V.OBJETO.get(w[0]) in ("zoom", "tremor", "transicao", "replay", "meme",
                "som")) or (
            not (V.REACAO.get(V.norma_frase(m.group(3))[-1]) or _acao_de(m.group(2) + " " + m.group(3))[1])):
        return frase
    if any(x.get("tipo") == "midia" and V.REACAO.get(V.norma(str(x.get("nome") or "").split(" ")[0])) == V.REACAO.get(
            w[0]) and V.REACAO.get(w[0]) for x in ctx["projeto"].get("itens") or []) and V.REACAO.get(
                V.norma_frase(m.group(3))[-1]) and not _LUGAR_NO_FIM.search(frase):
        return f"troca {m.group(1)} por {re.sub(r'(?i)^(uma?|o|a|as|os) ', '', m.group(3))}"
    return f"{m.group(2)} {m.group(3)}"


def _reclama_do_lugar(frase: str, ctx: dict) -> str:
    """"DIA 1 tá muito no alto" pede para descer; "tá muito embaixo", para subir."""
    m = re.match(r"(?i)(?:o )?(?:texto |t[ií]tulo )?(.+?) (?:t[aá]|est[aá]|ficou) "
            "(?:(?:muito|mt|mto|bem|meio|t[aã]o|demais) )*"
                 r"(?:(?:n[oa]|em|l[aá] em|pra|para) )?(alto|alta|cima|topo|baixo|embaixo|baixa)(?: demais)?[.!]*$",
                             frase)
    if not m or not any(y.get("tipo") == "texto" and V.norma_sp(y.get("texto") or "-") == V.norma_sp(m.group(1))
                        for y in ctx["projeto"].get("itens") or []):
        return frase
    return f"{'desce' if V.norma(m.group(2)) in ('alto', 'alta', 'cima', 'topo') else 'sobe'} o texto {m.group(1)}"


_ITENS_COM = re.compile(r"(?i)^((?:[^\W\d_]+ )?)(?:tod[oa]s )?[oa]s (" + _NUM + r")(?: (primeir|[uú]ltim)[oa]s)? "
                        r"(texto|t[ií]tulo|som|son|zoom|tremida|risada|meme)(?:s|n)?(?: (.+?))?[.!]*$")
_ITENS_N = re.compile(r"(?i)^(?:tir|apag|remov|delet|exclu|limp)\w* (?:fora )?os? (" + _NUM +
                      r")(?: (primeir|[uú]ltim)os)? ([^\W_]+)[.!]*$")


def _alguns_itens(frase: str, ctx: dict) -> dict | None:
    """"apaga os dois últimos textos": conta na ordem do vídeo e mostra quais são. Se não há tantos, pergunta."""
    from . import conferencia
    m = _ITENS_COM.match(frase)
    v = V.ACAO.get(V.norma(m.group(1) or ""), "" if not (m.group(1) or "").strip() else "?") if m else "?"
    if v not in ("tirar", "cortar", "?", "por", "escrever") and (v or m.group(5)):
        # "abaixa os dois sons", "os dois primeiros textos em amarelo"
        nome = V.norma(m.group(4))
        tipos = conferencia._tipos(["som" if nome == "son" else nome])
        tem, n = [x for x in conferencia._coisas(ctx) if x[1] in tipos and x[1] != "musica"], _quantia(m.group(2))
        if tem and (n > len(tem) or n < len(tem) and not m.group(3)):
            return _guardar(R("completar", pergunta=f"{'São' if len(tem) > 1 else 'É'} {len(tem)} no vídeo, e não {n}: "
                              f"{conferencia._dizer(tem, ctx)}. Em qual eu mexo?", guardado=f"{m.group(1)} … {m.group(
                                          5) or ''}"),
                            frase, ctx)
        fica = tem[-n:] if m.group(3) and V.norma(m.group(3)) == "ultim" else tem[:n]
        rs = _em_cada_item(m.group(1).strip() or "deixa", fica, m.group(5) or "", ctx) if fica else None
        # "os dois textos maiores": são todos
        if rs and not m.group(3) and all(r["tipo"] == "aplicado" for r in rs):
            return R("aplicado", " ".join(r["resumo"] for r in rs), ops=[o for r in rs for o in r["ops"]])
        return _num_cartao(rs, ctx) if rs else None
    m = _ITENS_N.match(frase)
    tipos = conferencia._tipos([V.norma(m.group(3))]) - {"video", "legenda", "musica"} if m else set()
    if not tipos:
        return None
    tem, n = [x for x in conferencia._coisas(ctx) if x[1] in tipos], _quantia(m.group(1))
    if not tem or n == len(tem) == 0:
        return None
    if n > len(tem) or n < len(tem) and not m.group(2):
        return R("escolher", pergunta=f"{'São' if len(tem) > 1 else 'É'} só {len(tem)}. Qual eu tiro?" if n > len(
            tem) else f"São {len(tem)}. Qual eu tiro primeiro?", opcoes=[
                {"id": f"o{k}", "rotulo": f"{_final_item(ctx, A.item(ctx, x[0]))} · " + re.sub(
                    r"^[oa] ", "", _nome_item(A.item(ctx, x[0]))),
                 "ops": [x[3]]} for k, x in enumerate(tem, 1)])
    fica = tem[-n:] if m.group(2) and V.norma(m.group(2)) == "ultim" else tem[:n]
    return R("confirmar", f"Entendi: {' e '.join(conferencia.descrever(x[3], ctx) for x in fica)}. Faço assim?",
             ops=[x[3] for x in fica])


_AJUSTE = re.compile(
    r"(?i)^(.+?),? e (?:a[ií] |depois |j[aá] |tamb[eé]m )?(?:deix\w+|fa[zç]\w*|p[oõ]e|bot[ae]|coloc\w+|fic\w+|quero)"
    r"(?: el[ea]| isso)?(?: ser| ficar)? ((?:(?:bem|mais|muito|um pouco|em|com|de|cor|na cor|letra) )*)([^\W\d_]+)( "
            ".+)?$")


def _ajuste_do_mesmo(frase: str) -> str:
    """"escreve OI e deixa vermelho quando eu falar X": o ajuste é do que acabou de ser pedido; o lugar vale para tudo.
    Vira um pedido só: "escreve OI em vermelho quando eu falar X"."""
    m = _AJUSTE.match(frase)
    if not m or '"' in m.group(3) or m.group(1).count('"') % 2:
        return frase
    antes, como, w, resto = m.group(1), m.group(2), V.norma(m.group(3)), m.group(4) or ""
    mais = ""
    k = re.match(r"(?i)(?:,| e)(?: deix\w+| bem| mais| em)* ([^\W\d_]+)(?=$| )", resto)
    if k and (V.norma(k.group(1)) in V.CORES or V.norma(k.group(1)) in V.GRANDE or V.norma(k.group(1)) in V.MAIOR):
        mais, resto = f" {'em ' if V.norma(k.group(1)) in V.CORES else ''}{k.group(1)}", resto[k.end():]
    cor, jeito = w in V.CORES, w in V.GRANDE or w in V.MAIOR or w in V.MENOR or w in V.FORTE or w in V.LEVE or w in (
        "alto", "baixo", "devagar", "rapido", "embaixo", "cima")
    verbo, coisas = _acao_de(antes)
    verbo = verbo or next((V.ACAO[x] for x in V.norma_frase(antes) if x in V.ACAO), "")
    if not (cor or jeito) or verbo not in ("por", "escrever", "tremer", "aproximar", "lento", "congelar",
                "acelerar") or (
            coisas & {"legenda", "musica"} or len(_pedacos_de(antes)) > 1) or resto and not _LUGAR_NO_FIM.fullmatch(
                        resto):
        return frase
    aqui = _LUGAR_NO_FIM.search(antes)
    lugar = resto or (aqui.group(0) if aqui else "")
    base = antes[:aqui.start()] if aqui else antes
    como = f"em {m.group(3)}" if cor else f"{como}{m.group(3)}"
    return f"{base} {como}{mais}{lugar}"


_NO_TEXTO = re.compile(
        r"(?i)^(?:e |agora |l[aá] )?(?:n[oa]|em) (texto |t[ií]tulo )?(.+?),? (?:coloc\w+|bot[ae]\w*|p[oõ]e|"
                       r"escrev\w+|mud\w+ (?:pra|para)|troc\w+ (?:por|pra|para)|deix\w+) (.+)$")


def _no_texto(frase: str, ctx: dict) -> dict | None:
    """"no texto R$ 12 coloca R$ 12,50", "no texto do preço coloca R$ 13": troca o texto que já existe."""
    m = _NO_TEXTO.match(frase.strip())
    if not m:
        return None
    from . import conferencia
    dito, para = m.group(2).strip(' "“”'), m.group(3).strip(' "“”.')
    textos = [x for x in conferencia._coisas(ctx) if x[1] == "texto" and x[2]]
    iguais = [x for x in textos if re.sub(r"\s+", " ", x[2]).strip().lower() == dito.lower()]
    if not m.group(1) and not iguais or not re.search(r"[A-ZÀ-Ú]{2}|\d|\"", m.group(3)) or _e_cor(para) or re.search(
            r"(?i)^(mais|menos|bem|em|um|uma|o|a|no|na) ", para):
        return None
    aqui = _LUGAR_NO_FIM.search(" " + para)
    if aqui and not para.isupper():                        # "no texto X coloca Y em 1:00" pede mais de uma coisa
        return None
    achou = iguais or ([] if re.search(r"\d|[A-ZÀ-Ú]{2}", dito) else conferencia._quais(re.sub(
        r"(?i)^(que (?:diz|fala|tem)|d[oae]s?|com) ", "", dito), textos))
    if not achou:
        return R("nao_achei", f"Não achei o texto {_q(dito)}." + (
            f" Os textos deste vídeo são: {', '.join(_q(x[2]) for x in textos[:4])}." if textos else
            " Este vídeo ainda não tem texto na tela."))
    ops = [{"op": "texto.mudar", "id": x[0], "texto": para} for x in achou]
    if len(ops) > 1:
        return R("escolher", pergunta="Qual texto eu mudo?", opcoes=[
            {"id": f"o{k}", "rotulo": f"{_final_item(ctx, A.item(ctx, x[0]))} · texto {_q(x[2])}", "ops": [o]}
            for k, (x, o) in enumerate(zip(achou, ops), 1)])
    return R("aplicado", f"Texto trocado para {_q(para)}.", ops=ops) if iguais else R(
        "confirmar", f"Trocar o texto {_q(achou[0][2])} por {_q(para)}?", ops=ops)


def _sem_abertura(frase: str) -> str:
    """"por último, legenda verde", "bota outro zoom aqui", "tira a música só do segundo vídeo": sem o enfeite."""
    m = re.match(r"(?i)(?:e )?(?:por (?:[uú]ltimo|fim)|(?:pra|para) (?:terminar|finalizar|fechar)|finalmente)(,)? "
            "(.+)$",
                 frase)
    if m and (_LUGAR_NO_FIM.search(m.group(2)) or not _acao_de(m.group(2))[1] <= _DE_POR) and (
            _acao_de(m.group(2)) != ("", set())):
        frase = m.group(2)
    frase = re.sub(r"(?i)\bn(?:as|os) (?:duas |dois )(?:pontas|extremos)\b", "no começo e no final", frase)
    frase = re.sub(r"(?i)\ba partir (?:da|de) (?:palavra|frase|parte) (?=\w)", "a partir de ", frase)
    if re.match(r"(?i)(junt|emend|lig)\w* (?:os|as) .*v[ií]deos.* com (?:um |uma )?(?:efeito|transi[cç][aã]o)", frase):
        frase = "bota uma transição entre todos os vídeos"
    frase = re.sub(r"(?i)^([^\W\d_]+) s[oó] (?=o (?:" + V.ORDINAL + r") e o (?:" + V.ORDINAL + r") v[ií]deo)",
                r"\1 ", frase)
    m = re.match(r"(?i)primeiro,? (?=([^\W\d_]+) )", frase)
    if m and V.norma(m.group(1)) in V.ACAO:                # "primeiro escreve OPA depois bota…"
        frase = frase[m.end():]
    m = re.match(r"(?i)(?:n[aã]o|nem) (?:precisa|quero|tem que|[eé] pra|vai) .+?[, ]+(?:s[oó]|somente|apenas) "
                 r"(([^\W\d_]+)(?: .+)?)$", frase)
    if m and V.norma(m.group(2)) not in V.ACAO and _acao_de(m.group(1))[1] and _acao_de(m.group(1))[1] <= _DE_POR | {
            "midia"}:                                      # "não quero zoom só palmas"
        frase, m = f"bota {m.group(1)}", None
    if m and V.norma(m.group(2)) in V.ACAO and _acao_de(m.group(1))[1] and not re.search(r"(?i)\bdeixa", m.group(2)):
        frase = m.group(1)                                 # "não precisa cortar nada só bota um zoom aqui"
    frase = re.sub(r"(?i)\b(transi[cç][oõaã]\w*.*?|flash|fade) (?:em|n[ao]s) (?:tod[ao]s |cada )?(?:as |os )?"
                   r"(?:emendas?|cortes?|junç[oõ]es|trocas? de v[ií]deos?)\b", r"\1 entre todos os vídeos", frase)
    frase = re.sub(r"(?i)(?<!transição )\b(?:uma? )?(flash|fade) entre todos os vídeos",
                   r"transição \1 entre todos os vídeos", frase)
    m = re.match(r"(?i)((?:bot|coloc|p[oõ]e|quero|faz|d[aá])\w*) outr([oa]) (.+)$", frase)
    if m and _LUGAR_NO_FIM.search(m.group(3)) and _acao_de(m.group(3))[1] & (_DE_POR | {"midia"}):
        frase = f"{m.group(1)} mais um{'a' if m.group(2) in 'aA' else ''} {m.group(3)}"
    frase = re.sub(r"(?i)\bpalavra (?:que |q )(?:(?:eu|ele|ela|a gente|voc[eê]|vc) "
            ")?(?:(?:t[aá]|est[aá]|t[oô]|estou|for|vou) )?"
                   r"(?:sendo )?(?:fal(?:o|a|ei|ar|ada|ando)|dit[ao]|dizendo|digo)(?= (?:em |de |fic\w+ )?(?:" + _COR +
                   r")\b)", "palavra falada", frase)
    frase = re.sub(r"(?i)^(?:muda|troca|mude|troque) a cor da (palavra (?:falada|destacada|em destaque|da vez)) "
            "(?:pra|para|por) ",
                   r"deixa a \1 em ",
                frase)
    return re.sub(r"(?i)\b((?:tir|apag|remov)\w* a m[uú]sica) s[oó] (?=d|n)", r"\1 ", frase)


def _entre_videos(frase: str, ctx: dict) -> tuple:
    """"entre o primeiro e o segundo vídeo" é uma emenda só. Devolve (frase, pergunta se eles não são vizinhos)."""
    m = _ENTRE_VIDEOS.search(frase)
    if not m or not any(m.group(g) for g in (1, 3, 4, 6)) or not re.search(
            r"(?i)transi[cç]|flash|fade|escurec|efeito|\bcorte seco|\bescrev|\btexto|\bzoom|\btrem|\bris[ao]|\bpalmas",
            frase[:m.start()] + frase[m.end():]):
        return frase, ""
    total = len(A.ordem_dos_videos(ctx["projeto"]))
    ks = sorted(k if k > 0 else total + 1 + k for k in (int(w) if w.isdigit() else V.ordinal(w) for w in m.group(2, 5)))
    if ks[0] < 1 or ks[1] > total:
        return frase, f"Você tem {total} vídeo{'s' if total > 1 else ''}. Entre quais dois eu ponho a transição?"
    if ks[1] - ks[0] != 1:
        return frase, f"O vídeo {ks[0]} e o vídeo {ks[1]} não ficam um do lado do outro. Entre quais dois eu ponho?"
    antes = frase[:m.start()]
    if not re.search(r"(?i)transi[cç]|escrev|texto", antes):
        antes = re.sub(r"(?i)\b(?:uma? )?(flash|fade)\b", r"uma transição \1", antes, count=1)
    return f"{antes}no começo do vídeo {ks[1]}{frase[m.end():]}", ""


_MUDA_TEXTO = (
    re.compile(r"(?i)^(?:e |agora |ent[aã]o )?(?:mud|troc|troqu|corrig|corrij|alter|substitu|consert|arrum|edit)\w* "
            "(?:o |a |"
               r"esse |essa )?(?P<t>(?:texto|t[ií]tulo|escrito|letreiro) )?(?:que (?:diz|t[aá] escrito) |escrito "
                       "|de |do |"
               r"o )?(?P<de>.+?) (?:pra|para|por|pro) (?:ficar |o texto )?(?P<para>.+)$"),
    re.compile(r"(?i)^(?:o )?(?P<t>texto|t[ií]tulo) (?P<de>.+?) (?:[eé]|vira|agora [eé]|era (?:pra|para) ser|tem "
            "que ser) "
               r"(?P<para>.+)$"),
    re.compile(r"(?i)^(?:bot|coloc|p[oõ]e|escrev)\w* (?P<para>.+?) no lugar d[oae] (?P<t>texto |t[ií]tulo "
            ")?(?P<de>.+)$"))


def _muda_texto(frase: str, ctx: dict) -> dict | None:
    """"muda o texto R$ 20 pra R$ 22": texto com número, $, %, vírgula, ponto ou emoji é comparado letra por letra."""
    textos = [x for x in ctx["projeto"].get("itens") or [] if x.get("tipo") == "texto" and x.get("texto")]

    def limpo(t):
        return re.sub(r"\s+", " ", str(t)).strip(' "“”').lower()
    m = _MUDA_TEXTO[0].match(frase.strip())
    if m and re.search(r"[A-ZÀ-Ú]{2}", m.group("de")) and m.group("de").isupper() and not A.ditas(
            ctx, m.group("de")) and not any(V.norma_sp(m.group("de")) in V.norma_sp(x["texto"]) or V.norma_sp(
                x["texto"]) in V.norma_sp(m.group("de")) for x in textos):
        tem = ", ".join(_q(str(x["texto"])) for x in textos[:4])     # "muda DIA 30 pra 31" sem esse texto: não escreve
        return {**R("nao_achei", f"Não achei o texto {_q(m.group('de'))}." + (
            f" Os textos deste vídeo são: {tem}." if tem else " Este vídeo ainda não tem texto na tela.")),
            "conferido": "tudo"}
    for forma in _MUDA_TEXTO:
        m = forma.match(frase.strip())
        de, para = (m.group("de").strip(' "“”'), m.group("para").strip(' "“”')) if m else ("", "")
        para = re.sub(r"(?<=[^\W\d])\.$", "", para)
        if not para or len(para) > 160 or not re.search(r"[^\w\s\"“”'-]|\d", de + para) or re.match(
                r"(?i)(\d+:\d\d|(?:o |a )?(?:come[cç]o|fim|final|meio|lado|canto|frente|cima|baixo|tr[aá]s)\b|mais "
                        "|menos |"
                r"\d+ (?:seg|min)|\d+%$)", para) and not re.match(r"(?i)\d.*(%|\d:\d|seg|min)", de) or _e_cor(para):
            continue
        if re.search(r"[a-zà-ÿ]", re.sub(r"(?i)r\$", "", para)) and not re.search(r'["“]', m.group("para")):
            continue                                       # "… por CINCO ERROS em amarelo", "… pra letra branca"
        if re.fullmatch(r"\d+", para) and re.search(r"[^\W\d_]", de):
            continue                                       # "muda DIA 30 pra 31": só o número muda
        alvos = [x for x in textos if limpo(x["texto"]) == limpo(de)]
        pedaco = [] if alvos or not re.search(r"\d|[^\w\s]", de) else [x for x in textos if re.search(
            r"(?<!\w)" + re.escape(limpo(de)) + r"(?![\w]|[.,]\d)", limpo(x["texto"]))]
        if alvos or pedaco:
            def novo(x):
                return para if alvos else re.sub(r"(?i)(?<!\w)" + re.escape(de) + r"(?![\w]|[.,]\d)",
                        lambda _m: para, re.sub(
                    r"\s+", " ", str(x["texto"])))
            ops = [{"op": "texto.mudar", "id": x["id"], "texto": novo(x)} for x in alvos or pedaco]
            if len(ops) > 1:
                return {**R("escolher", pergunta="Qual texto eu mudo?", opcoes=[
                    {"id": f"o{k}", "rotulo": f"{_final_item(ctx, x)} · texto {_q(x['texto'])}", "ops": [o]}
                    for k, (x, o) in enumerate(zip(alvos or pedaco, ops), 1)]), "conferido": "tudo"}
            x = (alvos or pedaco)[0]
            return {**(R("aplicado", f"Texto trocado para {_q(para)}.", ops=ops) if alvos else R(
                "confirmar", f"Trocar o texto {_q(x['texto'])} por {_q(ops[0]['texto'])}?", ops=ops)),
                "ir_para": {"video": x["video"], "s": x["inicio"]}, "conferido": "tudo"}
        if (m.group("t") or forma is _MUDA_TEXTO[2]) and re.search(r"[^\w\s\"“”'-]", de) and not re.search(
                r"(?i)\b(cor|tamanho|lugar)\b", de):
            tem = ", ".join(_q(str(x["texto"])) for x in textos[:4])
            return {**R("nao_achei", f"Não achei o texto {_q(de)}." + (f" Os textos deste vídeo são: {tem}." if tem else
                        " Este vídeo ainda não tem texto na tela.")), "conferido": "tudo"}
    return None


_FEITO_POR = {
    "zoom": lambda o: o.get("tipo") == "zoom", "tremor": lambda o: o.get("tipo") == "tremor",
    "replay": lambda o: o.get("tipo") == "replay", "congelar": lambda o: o.get("tipo") == "congelar",
    "transicao": lambda o: o.get("tipo") in ("transicao", "zoom"), "raiva": lambda o: o.get("tipo") == "raiva",
    "lento": lambda o: o.get("tipo") == "velocidade", "texto": lambda o: o["op"].startswith("texto."),
    "titulo": lambda o: o["op"].startswith("texto."), "midia": lambda o: o["op"].startswith("midia."),
    "legenda": lambda o: "legenda" in o["op"] + str(o.get("chave")), "musica": lambda o: o["op"].startswith("musica.")}
_VERBO_POR = {"escrever": "texto", "congelar": "congelar", "tremer": "tremor", "aproximar": "zoom", "lento": "lento",
              "acelerar": "lento"}


def _diz_o_que_faltou(frase: str, r: dict, ctx: dict) -> dict:
    """Conta as ações da frase: a que não virou operação nem pergunta é dita no cartão. Nada some calado."""
    peds = _pedacos_de(frase)
    folhas = r["partes"] or [r]
    if len(peds) < 2 or not any(x["ops"] or x["opcoes"] for x in folhas):
        return r
    if len(folhas) == len(peds) and any(map(_LUGAR_NO_FIM.search, peds)):
        for p, x in zip(peds, folhas):                     # "treme no segundo vídeo e bota palmas": palmas onde?
            if x["tipo"] == "aplicado" and not _LUGAR_NO_FIM.search(p) and any(
                    o["op"].endswith(".inserir") and not o["op"].startswith("musica.") for o in x[
                                "ops"]) and _acao_de(p)[
                    0] in ("por", "escrever", "tremer", "aproximar", "congelar", "lento", "acelerar", ""):
                from . import conferencia
                x.update(R("confirmar", f"Entendi: {conferencia._lista(x['ops'], ctx)}. Não sei se esse vai no mesmo "
                           "lugar. Faço assim?", ops=x["ops"], ir_para=x["ir_para"]))
                x["botoes"] = _botoes(p, dict(x), ctx)["botoes"]
    for k, x in enumerate(folhas[1:], 1):                  # "treme a tela e fica vermelha" não mexe no texto de antes
        if x["tipo"] == "aplicado" and any(o["op"].endswith(".inserir") for y in folhas[:k] for o in y["ops"]) and any(
                o["op"] in ("item.mover", "item.apagar", "texto.mudar", "efeito.mudar", "midia.mudar") and not set(
                    V.norma_frase(str((A.item(ctx, o.get("id")) or {}).get("texto") or (A.item(ctx, o.get("id"))
                                or {}).get(
                        "nome") or ""))) & set(V.norma_frase(frase)) and not re.search(
                            r"(?i)\b(texto|t[ií]tulo|zoom|som|risada|meme|tremida|efeito)\b", str(x.get("frase")
                                        or frase))
                for o in x["ops"]):
            from . import conferencia
            x.update(conferencia.so_cartao(x, ctx))
    ops = [o for x in folhas for o in x["ops"] + [y for z in x["opcoes"] for y in z.get("ops") or []]]
    falta = []
    for p in peds:
        v, c = _acao_de(p)
        if v not in ("", "por", "deixar", *_VERBO_POR):
            continue
        quer = [_VERBO_POR[v]] if v in _VERBO_POR else [k for k in c if k in _FEITO_POR]
        if len(quer) == 1 and not any(_FEITO_POR[quer[0]](o) for o in ops) and not any(
                o["op"].endswith((".mudar", ".mover", ".apagar")) for o in ops):
            falta.append(p)
    outras = sum(not (x["ops"] or x["opcoes"]) for x in folhas)
    if len(falta) <= outras or any(f"“{p}”" in x["resumo"] for x in folhas for p in falta):
        return r
    nota = " Ficou de fora: " + " e ".join(f"“{p}”" for p in falta) + "."
    from . import conferencia
    x = next(x for x in folhas if x["ops"] or x["opcoes"])
    if x["tipo"] == "aplicado":
        x.update(conferencia.so_cartao(x, ctx))
    c = "pergunta" if x["pergunta"] else "resumo"
    x[c] = re.sub(r"( Faço (?:só )?(?:assim|isso)\?)?$", lambda m: nota + (m.group(0) or ""), x[c], count=1)
    return r


def _varios_de_uma_vez(frase: str, ctx: dict) -> dict | None:
    """Duas ações e um lugar só no fim: o lugar vale para as duas. Vários alvos: um de cada. Cada pedido é lido
    sozinho, pelo caminho de sempre, e tudo sai junto; o que não deu aparece no lugar dele."""
    if re.search(r"(?i)\b(fala|frase)\b", frase):          # "corta a última fala e bota um zoom na primeira"
        frase = re.sub(r"(?i)( e .*\b[nd]a (?:" + V.ORDINAL + r"))$", r"\1 fala", frase)
    peds = _pedacos_de(frase)
    if len(peds) > 4:
        return None
    conta = any(x.search(frase) for x in (_FALAS_LISTA, _NESIMA, _VIDEOS_N, _FALAS_N, _FALA_DE_CADA, _FALAS_E))
    lugar = [_LUGAR_NO_FIM.search(p) for p in peds]
    conta = conta or len(peds) > 1 and sum(p.startswith("escreve ") for p in peds) > len(re.findall(
        r"(?i)\bescreve ", frase))                         # "escreve A em 0:03 e B em 0:08": um verbo para os dois
    conta = conta or bool(peds) and bool(_CADA_VIDEO.search(frase))
    feitos = [_acao_de(p) for p in peds]
    conta = conta or bool(_DOIS_DITOS.match(frase) or not peds and _DUAS_PONTAS.match(frase))
    toda = [v == "tirar" and c == {"legenda"} and not la for (v, c), la in zip(feitos, lugar)]
    solta = any(toda) or any(c == {"transicao"} for _v, c in feitos[1:]) and any("legenda" in c for _v, c in feitos)
    fala = any(x.search(frase) for x in (_NESIMA, _FALAS_N, _FALAS_LISTA))
    cala = [v == "tirar" and bool(c) and c <= ({"som", "volume", "legenda"} if fala else {"som", "volume"})
            for v, c in feitos]
    aqui = [(v in _SO_AQUI or x) and (x or not c & {"legenda", "musica", "pausa", "formato", "voz"}) for (v, c),
                x in zip(feitos, cala)]
    dividiu = False
    if peds and lugar[-1] and aqui[-1] and not any(lugar[:-1]) and any(aqui[:-1]):
        peds = [p + lugar[-1].group(0) if q and not la else p for p, q, la in zip(peds, aqui, lugar)]
        dividiu = True
    elif peds and (conta or any(cala) and not lugar[cala.index(True)] and "legenda" not in feitos[cala.index(True)][
            1]) and any(lugar):                    # "escreve OI na última fala e bota um zoom": ali também
        for k in range(1, len(peds)):
            if not lugar[k] and lugar[k - 1] and aqui[k]:
                lugar[k], peds[k] = lugar[k - 1], peds[k] + lugar[k - 1].group(0)
        conta = conta or any(cala)
    conta = conta or bool(re.search(r"(?i)\d:\d\d[ ,]+(?:e )?(?:depois|da[ií]|a[ií]) (?:outr[oa] )?em \d+:\d\d$",
                frase))
    if not dividiu and not conta and not solta and not re.search(
                r"(?i) d[oa]s (dois|tr[eê]s|quatro|[2-9])(?=$|[,.!]| e )", frase):
        return None
    todas = []
    for p in peds or [frase]:
        fs, falta = _um_por_um(p, ctx)
        if falta:
            return _guardar(R("completar", pergunta=falta, guardado=f"{frase} …"), frase, ctx)
        todas += fs
    if todas == [frase]:
        return None
    rs = []
    for f in todas:
        r = _interpretar_tudo(f, ctx)
        rs += [{**x, "frase": x.get("frase") or f} for x in r["partes"]] or [{**r, "frase": f}]
    if any(cala) or dividiu and re.search(r"(?i)\b(depois|em seguida|a[ií]|da[ií])\b", " ".join(
            frase[m.start():m.end()] for m in _EMENDA.finditer(frase))):
        from . import conferencia                          # "e depois": pode ser um atrás do outro; o cartão diz onde
        rs = [{**conferencia.so_cartao(x, ctx), "frase": x["frase"]} for x in rs]
    return _tudo_junto(rs, ctx)


def _tudo_junto(rs: list, ctx: dict) -> dict:
    """Junta as respostas: tudo pronto, vai direto; se um pede cartão, um cartão só com tudo o que vai acontecer."""
    from . import conferencia
    if all(x["tipo"] in ("aplicado", "confirmar") and x["ops"] for x in rs) and any(
            x["tipo"] == "confirmar" for x in rs):
        ops = [o for x in rs for o in x["ops"]]
        notas = list(dict.fromkeys(n for x in rs for n in re.findall(
            r"((?:Não|Isso vale|Você|Pode ser|Pensei|Entrou|Ficou) [^.?]*(?:“[^”]*”)?[^.?]*\.)", x["resumo"])))
        ditos = dict.fromkeys(y for x in rs for y in re.findall(r"(, na [^,(]*(?:fala|frase)[^(]*\([^)]*\))", x[
                "resumo"]))
        fala = "".join(ditos)
        nomes = list(dict.fromkeys(conferencia.descrever(o, ctx) for o in ops))
        hora = [re.search(r" (?:em|de) \d+:\d\d(?: a \d+:\d\d)?$", n) for n in nomes]
        if len(nomes) > 1 and all(hora) and len({h.group(0) for h in hora}) == 1:
            nomes = [n[:h.start()] for n, h in zip(nomes, hora)]      # "pôr zoom e pôr “Risada” em 0:42"
            fala = hora[0].group(0) + fala
        if len(nomes) > 8:
            nomes = [*nomes[:7], f"mais {len(nomes) - 7} mudanças"]
        lista = nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]
        return _botoes("", R("confirmar", f"Entendi: {lista}{fala}.{''.join(' ' + n for n in notas[:2])} Faço assim?",
                             ops=ops), ctx)
    return _contar(_juntar(rs))


def _meio_do_video(frase: str, ctx: dict) -> str:
    """"no meio do vídeo 2" é um momento, não o vídeo inteiro: vira o tempo."""
    ordem = A.ordem_dos_videos(ctx["projeto"])

    def tempo(k):
        ts = [x for t in ctx["projeto"].get("trechos") or [] if k is None or t["video"] == ordem[k] for x in (
            A.para_final(ctx, t["video"], t["inicio"]), A.para_final(ctx, t["video"], t["fim"] - 0.05))
                        if x is not None]
        return mmss((min(ts) + max(ts)) / 2) if ts else ""
    for x, novo in ((r"(?:do|desde o|a partir do) meio(?: do v[ií]deo(?: (\d+))?)?(?= (?:at[eé]|ao?)\b)", "de {}"),
                    (r"at[eé] (?:o|a) (?:meio|metade)(?: do v[ií]deo(?: (\d+))?)?(?=$|[ ,.!])", "até {}")):
        m = re.search(r"(?i)\b" + x, frase)               # "do meio até o fim", "até o meio do vídeo 1"
        dono = m and (m.group(1) or next(iter(re.findall(       # "do meio até o final do vídeo 1": o meio é dele
            r"(?i)^ at[eé] o (?:fim|final) do v[ií]deo (\d+)", frase[m.end():])), None))
        k = int(dono) - 1 if dono else None
        if m and frase[:m.start()].count('"') % 2 == 0 and (k is None or 0 <= k < len(ordem)) and tempo(k):
            frase = f"{frase[:m.start()]}{novo.format(tempo(k))}{frase[m.end():]}"
    m = re.search(r"(?i)\b(?:bem )?n[oa] (?:meio|metade) do v[ií]deo (\d+)\b", frase)
    if not m or not 0 < int(m.group(1)) <= len(ordem) or frase[:m.start()].count('"') % 2:
        return frase
    ts = [x for t in ctx["projeto"]["trechos"] if t["video"] == ordem[int(m.group(1)) - 1] for x in (
        A.para_final(ctx, t["video"], t["inicio"]), A.para_final(ctx, t["video"], t["fim"] - 0.05)) if x is not None]
    return f"{frase[:m.start()]}em {mmss((min(ts) + max(ts)) / 2)}{frase[m.end():]}" if ts else frase


_NUM_VIDEOS = r"(?:(dois|duas|tr[eê]s|quatro|cinco|seis|sete|oito|nove|dez|\d+) )?"
_PLURAL = re.compile(r"(?i)\b([ndp]?r?o) (come[cç]o|comecinho|in[ií]cio|meio|final|finalzinho|fim) (?:d|n|em |de )?"
                     r"(?:(?:todos )?os |ambos os |ambos |todos )" + _NUM_VIDEOS + r"v[ií]deos\b")
_PLURAL_SO = re.compile(r"(?i)\b(n|d|em |de )?(?:os|ambos os|ambos|todos os) " + _NUM_VIDEOS + r"v[ií]deos\b")
_COMECOS = re.compile(
        r"(?i)\b(?:n|em )(?:todos )?os (come[cç]os|in[ií]cios|meios|finais|fins)\b(?: d[oe]s? (?:v[ií]deos?|cada "
                "v[ií]deo))?")


def _cada_um(frase: str, ctx: dict) -> tuple:
    """Plural de vídeos é "cada vídeo": (frase, número dito que não bate com o que há)."""
    total = len(A.ordem_dos_videos(ctx["projeto"]))
    if '"' in frase or re.search(r"(?i)\b(entre|ordem|lado a lado|junt\w+|invert\w+|divid\w+|separ\w+)\b", frase):
        return frase, 0
    m = _COMECOS.search(frase)
    if m:
        w = {"c": "começo", "i": "começo", "m": "meio", "f": "final"}[V.norma(m.group(1))[0]]
        return f"{frase[:m.start()]}no {w} de cada vídeo{frase[m.end():]}", 0
    m = _PLURAL.search(frase)
    so = None if m else _PLURAL_SO.search(frase)
    x = m or so
    if not x:
        return frase, 0
    dito = x.group(3 if m else 2)
    num = int(dito) if (dito or "").isdigit() else K.NUMEROS.get(V.norma(dito or ""), 0)
    num = num or (2 if re.search(r"(?i)\bambos\b", x.group(0)) else 0)
    if num and num != total:
        return frase, num
    if m:
        return f"{frase[:m.start()]}no {m.group(2).lower()} de cada vídeo{frase[m.end():]}", 0
    pre = (so.group(1) or "").strip().lower()
    novo = {"n": "em todos os vídeos", "em": "em todos os vídeos", "d": "de todos os vídeos",
                "de": "de todos os vídeos"}.get(
        pre, "todos os vídeos")
    return f"{frase[:so.start()]}{novo}{frase[so.end():]}", 0


def _de_outro_jeito(frase: str, ctx: dict) -> str:
    frase = _cada_um(frase, ctx)[0]
    frase = _dele(_do_ultimo(_da_coisa(_fala_citada(frase), ctx), ctx), ctx)
    # "bota palmas junto": no mesmo lugar do pedido de antes
    frase = re.sub(r"(?i)^((?:bot|coloc|p[oõ]e|toc|solt)\w* .+?)(?: ali| a[ií])? junt[oa](?: tamb[eé]m)?$",
                r"\1 ali", frase)
    m = re.match(r"(?i)(tira|tire|apaga|apague|remove|remova|corta) ((?:o|a|os|as) [^,]+(?:, ?(?:o|a|os|as) "
            "[^,]+)+)$", frase)
    # "apaga o texto, o zoom e a torcida"
    if m and not re.search(r"\d:\d|\d+ (?:seg|min)| (?:de|em|at[eé]) \d", frase):
        frase = " e ".join(f"{m.group(1)} {x.strip()}" for x in re.split(r",| e (?=(?:o|a|os|as) )", m.group(2)))
    vs, a = ctx["projeto"].get("videos") or [], A.agulha(ctx)
    m = _ESTE_VIDEO.search(frase)
    if m and a and not re.search(r"\d", frase):            # "acelera esse vídeo aqui": o vídeo em que ela está
        ordem = list(dict.fromkeys(t["video"] for t in ctx["projeto"].get("trechos") or [])) or [v["id"] for v in vs]
        qual = f"o vídeo {ordem.index(a['video']) + 1}" if len(ordem) > 1 and a["video"] in ordem else "o vídeo todo"
        frase = f"{frase[:m.start()]}{m.group(1)}{m.group(2)} {qual}{frase[m.end():]}"
    frase = _qual_video(frase, ctx)[0]
    frase = _meio_do_video(frase, ctx)
    m = re.search(r"(?i) n[oa] (" + _COR + r")(?= e |$)", frase)
    if m and A.ditas(ctx, m.group(1)):                     # "no dourado", e dourado é dito: é o momento, não a cor
        frase = f"{frase[:m.start()]} quando eu falar {m.group(1)}{frase[m.end():]}"
    for x, y in _JEITOS:
        frase = x.sub(y, frase, count=1)
    m = re.match(r"([A-ZÀ-Ú0-9 !?$%.]{3,}?) ((?:quando|na hora|no come[cç]o|no final|aqui)\b.*)$", frase)
    if m and re.search(r"[A-ZÀ-Ú]{2}", m.group(1)):        # "FAROFA NÃO quando eu falo farofa desce daí"
        frase = f'escreve "{m.group(1)}" {m.group(2)}'
    ja = next((y["texto"] for y in ctx["projeto"].get("itens") or [] if y["tipo"] == "texto" and len(
        y.get("texto") or "") > 1 and f" {V.norma_sp(y['texto'])} " in f" {V.norma_sp(frase)} "), "")
    m = re.match(r"(?i)(?:deixa|bota|coloca|p[oõ]e|quero) (?:[oa] )?(.+?) e (?:[oa] )?(.+?) "
            "(maior(?:es)?|menor(?:es)?|(?:em |de )?(?:"
                 + _COR + r")|embaixo|em cima|no meio|mais .+|com fundo)$", frase) if ja else None
    if m and all(any(V.norma_sp(y.get("texto") or "-") == V.norma_sp(g) for y in ctx["projeto"][
                "itens"]) for g in m.group(1, 2)):
        como = re.sub("(maior|menor)es$", r"\1", m.group(3))   # "deixa o dia 12 e o meta batida em azul"
        return f"deixa {m.group(1)} {como} e deixa {m.group(2)} {como}"
    m = re.match(r"(?i)(?:escreve|bota|coloca|p[oõ]e) (.+?) no lugar d[aeo] (.+)$", frase) if ja else None
    if m and V.norma_sp(m.group(2)) == V.norma_sp(ja):     # "escreve X no lugar do 6 ANOS"
        frase = f"troca {ja} por {m.group(1)}"
    if ja and re.search(r"(?i)\be com (?:um )?fundo$", frase):
        frase = re.sub(r"(?i)\be com (?:um )?fundo$", f"e deixa o texto {ja} com fundo", frase)
    m = re.match(r"(?:[Pp][oõ]e|[Bb]ota|[Cc]oloca|[Ee]screv[ea]) (\d{1,2}:\d\d [A-ZÀ-Ú]{2}[A-ZÀ-Ú ]*)(?= |$)", frase)
    if m:                                                  # "põe 5:30 DA MANHÃ no começo": a hora é o texto
        frase = f'escreve "{m.group(1).strip()}" {frase[m.end():].strip()}'
    alvo = _ultimo_alvo(ctx)
    x = A.item(ctx, alvo[1]) if alvo and alvo[0] == "item" else None
    if x and x["tipo"] == "texto" and not re.search(r"(?i)legenda|texto|t[ií]tulo|escrev", frase):
        # logo depois de pôr um texto, "letra maior" e "com fundo escuro" são dele
        frase = re.sub(r"(?i)^(?:usa|usar|bota|p[oõ]e|deixa|coloca|com)?\s*(?:uma |a |as )?letras? ",
                "deixa o texto ", frase)
        if re.search(r"(?i)\b(?:com|de|p[oõ]e|bota) (?:um )?fundo\b", frase):
            frase = "deixa o texto com fundo"
    # "deixa o aplauso pra depois do bolo", "começar antes", "mais baixas": é mudar o que já está lá
    frase = re.sub(r"(?i)\b(mais|menos) (baix|alt)[ao]s\b", r"\1 \2o", frase)
    frase = re.sub(r"(?i)^(?:e |agora )?deixa ((?:o|a|os|as) \w+) (?:s[oó] )?(?:pra|para) (?=(?:antes|depois) d)",
                r"muda \1 para ", frase)
    frase = re.sub(r"(?i)^(?:e |agora )?deixa ((?:o|a|os|as) \w+) (?:come[cç]ar|entrar|tocar|aparecer|vir) (?:um "
            "pouco )?(antes|depois)$",
                   lambda m: f"{'adianta' if m.group(2).lower() == 'antes' else 'atrasa'} {m.group(1)}", frase)
    m = re.search(r"(?i) o nome d[aeo]s? \w+ (\S+)$", frase)    # "bota o nome da receita rosa": o título que já existe
    if m and V.norma(m.group(1)) in V.CORES and any(x["tipo"] == "texto" for x in ctx["projeto"].get("itens") or []):
        frase = f"deixa o título {m.group(1)}"
    if re.match(r"(?i)(troca|troque|inverte|inverta|muda|mude)\w* a ordem d[eo]s v[ií]deos?$", frase) and len(vs) == 2:
        frase = "bota o segundo vídeo primeiro"
    return frase


def _ficar_so(ctx: dict, a: float, b: float, oque: str) -> dict:
    ops = [_corte(x) for ini, fim in ((0.0, a), (b, A.total(ctx))) if fim - ini > 0.05 for x in A.faixa(ctx, ini, fim)]
    return R("confirmar", f"{oque} e cortar o resto?", ops=ops) if ops else R("info", "O vídeo já é só esse pedaço.")


def _frase_falada(ctx: dict, dito: str) -> dict | None:
    """A única frase que tem todas as palavras de peso de "o barulho da obra", "que eu falo de dinheiro"."""
    fora = V.ENCHE | V.PRONOME | V.ARTIGO | {"falo", "falei", "peco", "digo", "conto", "parte", "momento", "hora",
                "falando",
                                             "falar", "que", "em", "quando"}
    ws = [w for w in V.norma_frase(dito) if w not in fora and len(w) > 3]
    if not ws:
        return None
    achou = {}
    for o in A.ditas(ctx, ws[-1]) + (A.ditas(ctx, ws[0]) if len(ws) > 1 else []):
        f = A.frase_em(ctx, o["video"], o["inicio"])
        if f and all(w in set(V.norma_frase(f["texto"])) for w in ws):
            achou[(f["video"], f["inicio"])] = f
    return next(iter(achou.values())) if len(achou) == 1 else None


def _fim_do_video(ctx: dict, dito: str) -> dict:
    """"termina o vídeo quando eu falo tamo junto": corta o que vem depois da última vez."""
    occ = A.ditas(ctx, dito)
    if not occ:
        return _fim_do_video(ctx, dito[4:]) if dito.lower().startswith("que ") else R(
            "nao_achei", f"Não ouvi {_q(dito)} neste vídeo. Diga em que tempo ele termina.")
    f = A.frase_em(ctx, occ[-1]["video"], occ[-1]["inicio"]) or occ[-1]
    b = A.para_final(ctx, f["video"], f["fim"] - 0.01) or occ[-1]["final"]
    ops = [_corte(x) for x in A.faixa(ctx, b + 0.3, A.total(ctx))]
    return R("confirmar", f"Terminar o vídeo em {mmss(b)} e cortar o que vem depois?", ops=ops) if ops else R(
        "info", "O vídeo já termina aí.")


def _so_fica(dire: str, ctx: dict) -> dict:
    p = _montar("deixa só " + dire, ctx)[0]
    r = _so_o_pedaco(p)
    if r:
        return r
    if p.video:
        onde = _onde(p)
        if onde and not _ruim(onde):
            return _ficar_so(ctx, onde[0][1], onde[-1][2], f"Deixar só de {mmss(onde[0][1])} a {mmss(onde[-1][2])}")
    f = _frase_falada(ctx, dire)
    t = A.para_final(ctx, f["video"], f["inicio"]) if f else None
    if t is not None:
        return _ficar_so(ctx, t, t + f["fim"] - f["inicio"], f"Deixar só {_q(f['texto'])}")
    return R("completar", pergunta="O que fica no vídeo? Diga de que tempo até que tempo.", guardado="deixa só …")


_MOVER = "Isso é na mão: toque no botão e arraste a imagem até ficar como você quer."
_NOTA_ESTILO = "Isso se escolhe ao criar: Novo projeto › Começar igual ao último."
_DUAS_IMAGENS = "Não mostro dois vídeos ao mesmo tempo. Posso pôr uma imagem por cima ou trocar de um para o outro."
_PRONTAS = [(re.compile(a), t, b, bt) for a, t, b, bt in (
    (r" (usa|usar|poe|bota|faz|deixa|quero) .*(mesmo|igual) .*(ultimo|outro|anterior) (video|projeto) ", "nao_da",
     _NOTA_ESTILO, ()),
    (r" (puxa|puxar|empurra|arrasta|move|mover|joga) .*(video|imagem|camera|quadro) "
     r".*(esquerda|direita|lado|cima|baixo) |"
     r" (preench\w+|ocupa\w*|encher|enche) (a |toda a )?tela |(video|imagem|quadro) .*(cortad[oa]|descentraliz\w+)"
     r"|(carro|rosto|cara|pessoa) (ta|esta|ficou) cortad[oa]", "info", _MOVER, (("mover_imagem", "Mover a imagem"),)),
    (r" (grava|gravar|narra|narrar|narracao) (\w+ )*(voz|narracao|parte|video|aqui|por cima) | quero narrar | "
     r"narracao |"
     r" (narrar|narra) ", "info", "Dá para gravar a sua voz por cima do vídeo. Toque no botão para começar.",
     (("narracao", "Gravar narração"),)),
    (r" (separa|separar|extrai|extrair) .*(audio|som|voz) ", "nao_da",
     "Não separo o som do vídeo. Posso tirar o som, baixar ou aumentar.", ()),
    (r" (som|barulho|ruido) d[aeo]s? "
     r"(carro|motor|rua|vento|jogo|vizinho|cachorro|ventilador|chuva|transito) ", "nao_da",
     "Não separo um som do outro. Posso tirar ou baixar o som inteiro de uma parte: diga de onde até onde.", ()),
    (r" (essa cena|esse video|video|cena) .*(por cima|em cima) (d[ao] outr[oa]|e )|(esse|este) video (bem "
     r")?(pequen\w+|menor)"
     r"|mostra .* enquanto eu falo ", "nao_da", _DUAS_IMAGENS, ()),
    (r" quadrado $", "nao_da", "O vídeo fica em pé (9:16) ou deitado (16:9). Quadrado eu não faço.", ()),
    (r"^ (em )?4 ?k $| (em|resolucao) 4 ?k ", "nao_da",
     "A qualidade do vídeo pronto se escolhe na hora de gerar.", (("gerar", "Gerar o vídeo"),)),
    (r" de cabeca (pra|para) baixo ", "nao_da", "Não giro o vídeo. Posso mudar o tamanho e o lugar da imagem.", ()),
    (r" (copia|copiar|duplica|duplicar) (esse |este |o |meu )?projeto ", "nao_da",
     "Copiar o projeto é na lista de projetos, na tela de início do Destaq Cut.", ()),
    (r" (corte|cortes|short|reels) (pro|para o|pra|para) (tiktok|reels|youtube|instagram|shorts) ", "nao_da",
     "Vídeos curtos saem no modo Cortes do app. Aqui eu edito este vídeo inteiro.", ()),
    (r" (manda|mandar|passa|envia|joga) .*(pro|para o|no) (meu )?celular ", "nao_da",
     "Depois de gerar, o vídeo fica no seu PC. De lá você passa para o celular.", (("gerar", "Gerar o vídeo"),)),
    (r" legendas? .*(atrasad[ao]|adiantad[ao]|fora de (hora|tempo|sincronia)) ", "nao_da",
     "A legenda segue a hora de cada palavra que eu ouvi, e isso eu não ajusto por aqui. Se uma palavra saiu errada, "
     "toque nela.",
     (("palavra", "Tocar na palavra"),)),
    (r" texto (\w+ )?que (segue|acompanha) ", "nao_da",
     "O texto fica parado na tela, não segue as coisas. Diga o que escrever e onde: em cima, no meio ou embaixo.", ()),
    (r" (total|soma|somar|somando) .*(corridas|valores|ganhos) ", "nao_da",
     "Não faço a conta sozinho. Me diga o total e eu escrevo na tela.", ()),
    (r" (foto|fotos|selfie|retrato) (d[aeo]s? )?", "nao_achei",
     "A foto precisa vir do seu PC. Escolha o arquivo e eu ponho no vídeo.", (("enviar", "Escolher a foto"),)))]


def _muda_o_que_existe(frase: str, ctx: dict) -> dict | None:
    """"põe o ABRIU 3 segundos depois", "passa o zoom do 1:40 para 1:50", "muda o TÍTULO pra letra branca": a frase
    aponta um item que existe, então é ele que muda."""
    from . import conferencia as C
    xs = C.apontados(frase, ctx)
    if len(xs) != 1 or re.search(
                r"(?i)\b(outr[oa]|mais uma?|de novo|tamb[eé]m|escrev\w+|quando|n[aã]o|e|copia|duplica)\b",
                        frase.replace(xs[0][1], "")):
        return None
    x, dito = xs[0]
    if x.get("inteiro"):
        return None
    antes, depois = (y.strip(" ,") for y in frase.split(dito, 1))
    sinal = {"adianta": -1, "antecipa": -1, "atrasa": 1, "adia": 1}.get(V.norma(antes.split()[0]) if antes else "", 0)
    if antes and not (sinal or re.fullmatch(
                r"(?i)(pode |agora "
                        ")?(p[oõ]e|bota|coloca|coloque|ponha|passa|passe|muda|mude|move|mova|leva|leve|joga|empurra|puxa|"
                                          r"deixa|deixe|troca|troque|arrasta|traz|manda|quero|altera)( a cor "
                                                  "d[oa]?| a letra d[oa]?)?", antes)):
        return None
    f0, dur = A.para_final(ctx, x["video"], float(x["inicio"])), float(x["fim"]) - float(x["inicio"])
    solto = not antes and not re.match(r"(?i)(o|a|ess[ea]|texto) ", dito)      # "SÁBADO em 0:20": mover ou escrever?
    duvida = re.search(r"(?i)\b(podia|poderia|devia|tinha)\b", depois)
    t = re.fullmatch(r"(?i)(?:vai |podia ir |fica )?(?:para|pra|pro|em|nos?|aos?|l[aá] (?:para|pra|em)) (?:os? "
            r")?(?:minuto )?(\d+):(\d\d)", depois)
    d = re.fullmatch(r"(?i)(?:\w+ (?:entrar|aparecer|vir|ficar) )?(?:em |uns |mais "
            r")?(\d+|uma?|dois|duas|tr[eê]s|quatro|cinco|seis|sete|oito|nove|dez|meio) segundos?"
                     r"(?: (mais tarde|depois|(?:mais )?(?:pra|para) (?:a )?frente|adiante|(?:mais )?a frente|mais "
                             "cedo|antes|(?:mais )?(?:pra|para) tr[aá]s))?",
                     depois)
    if d and (d.group(2) or sinal):
        k = 0.5 if d.group(1) == "meio" else float(K.NUMEROS.get(V.norma(d.group(1)), 0) or (1 if d.group(1)[0] ==
                "u" else d.group(1)))
        sinal = sinal or (-1 if re.search(r"(?i)cedo|antes|tr[aá]s", d.group(2)) else 1)
    ponta = re.fullmatch(r"(?i)(?:vai )?(?:para|pra|pro|no) (?:o )?(come[cç]o|in[ií]cio|final|fim)(?: do v[ií]deo)?",
                         depois)
    if f0 is not None and (t or ponta or d and sinal):
        alvo = int(t.group(1)) * 60 + int(t.group(2)) if t else max(0.0, f0 + sinal * k) if not ponta else (
            0.0 if ponta.group(1)[0].lower() in "ci" else max(0.0, A.total(ctx) - dur))
        o = A.para_origem(ctx, min(alvo, A.total(ctx) - 0.1))
        if not o or t and alvo > A.total(ctx):
            return None
        r = R("aplicado", f"{_nome_item(x)[:1].upper()}{_nome_item(x)[1:]}: foi para {mmss(alvo)}.", ops=[
            {"op": "item.mover", "id": x["id"], **A.janela(ctx, o["video"], o["s"], dur)}])
        return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])} if duvida or solto else r
    jeito = re.sub(r"(?i)^(?:(?:para|pra|pro|por|em|de|com|d[ea]|n[ao]) )?(?:(?:a |uma )?(?:letra|cor|fonte)s? "
            "(?:da cor |na cor )?)?(?:em |de )?", "", depois)
    if x["tipo"] != "texto" or not jeito or not C._E_JEITO.fullmatch(jeito) or depois.isupper():
        return None
    r = _um(_montar(f"deixa ele {'mais para ' if re.match('(?i)(cima|baixo)', jeito) else ''}{jeito}", {
        **ctx, "selecionado": x["id"], "ultimo": x["id"]})[0])
    if not r or not r["ops"] or any(o.get("id") != x["id"] or "texto" in o for o in r["ops"]):
        return None
    return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])} if duvida and r[
                "tipo"] == "aplicado" else r


def _sob_medida(frase: str, ctx: dict) -> dict | None:
    """Frases inteiras com sentido próprio, antes de dividir. Texto dito (aspas, MAIÚSCULAS, "escreve") fica de fora."""
    toks = V.pedacos(frase, A.palavras_ditas(ctx))
    cs = [t.c for t in toks if t.k != "pont" and t.c]
    n = " " + " ".join(t.n for t in toks if t.k in ("pal", "num", "tempo", "grana") and t.n) + " "
    ordem = list(dict.fromkeys(t["video"] for t in ctx["projeto"].get("trechos") or []))
    duvida = _qual_video(frase, ctx)[1]
    if duvida:                                             # nunca o projeto todo no lugar de um vídeo
        return R("completar", pergunta=f"Não sei qual é o {duvida}. É o vídeo 1, o vídeo 2…?", guardado=frase.replace(
            duvida, "vídeo …", 1))
    m = re.match(r"(?i)(?:tira|remove|deixa sem|corta|apaga|n[aã]o quero|sem) (?:a )?m[uú]sica (?:n?d?o|em|do) "
            r"v[ií]deo (\d+)$", frase) or (
        re.match(r"(?i)deixa (?:o )?v[ií]deo (\d+) sem m[uú]sica$", frase))
    if m and 0 < int(m.group(1)) <= len(ordem) and len(ordem) > 1 and ctx["projeto"].get("musicas"):
        v = ordem[int(m.group(1)) - 1]
        ini = A.para_final(ctx, v, min(float(t["inicio"]) for t in ctx["projeto"]["trechos"] if t["video"] == v))
        onde = [(m2, ordem.index(m2["video"]), len(ordem) - 1 if m2.get("inteiro") else ordem.index(m2.get(
                "video_fim") or m2[
            "video"])) for m2 in ctx["projeto"]["musicas"] if m2.get("video") in ordem and (
                m2.get("video_fim") or m2["video"]) in ordem and m2.get("ligado", True)]
        tocam = [x for x in onde if x[1] <= ordem.index(v) <= x[2]]
        if onde and not tocam:
            return R("info", f"No vídeo {ordem.index(v) + 1} já não toca música. Não mudei nada.")
        if len(tocam) == 1 and tocam[0][1] == tocam[0][2]:
            return R("confirmar", f"Tirar a música do vídeo {ordem.index(v) + 1}?", ops=[
                {"op": "musica.apagar", "id": tocam[0][0]["id"]}])
        if v not in (ordem[0], ordem[-1]):
            return R("nao_da", "A música toca seguida, não dá para calar só no vídeo do meio. Posso deixar ela mais "
                    "baixa.")
        depois = A.para_final(ctx, ordem[1], min(float(t["inicio"]) for t in ctx["projeto"]["trechos"] if t[
                "video"] == ordem[1]))
        jeito = f"música só até {mmss(ini)}" if v == ordem[-1] else f"música só de {mmss(depois)} até o final"
        r = _um(_montar(jeito, ctx)[0]) if ini is not None and depois is not None else None
        if r and r["ops"]:
            return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])}
    m = re.match(r"(?i)(?:corta|tira|apaga|remove) (o|um peda[cç]o do|uma parte do) "
            r"(final|fim|come[cç]o|in[ií]cio|v[ií]deo \d+)"
                 r"( do v[ií]deo \d+)?$", frase)
    if m and (m.group(3) or m.group(1)[0].lower() == "u") or re.search(r" metade ", n) and _montar(frase, ctx)[0].tira:
        return R("completar", pergunta="De onde até onde eu corto? Diga os tempos.", guardado="corta de … até …")
    m = re.match(r"(?i)(?:escreve|escreva|bota|bote|coloca|coloque|p[oõ]e|ponha) (?:um texto com |escrito )?(?:o |a )?"
                 r"((?:meu|minha|nosso|nossa) "
                         r"(?:nome|contato|telefone|celular|zap|whats\w*|endere[cç]o|e-?mail|site|link|pix|"
                 r"n[uú]mero|cpf|idade|placa|cidade|bairro|cnpj|loja|empresa|profiss[aã]o)(?: completo| todo)?)"
                 r"(?! [eé] )(?: e (?:o |a )?(?:meu|minha) [\w@]+)?\b(.*)$", frase)
    if m and not m.group(1).isupper() and not re.search(r"[\"“:]|\d{3}|[A-ZÀ-Ú]{2}", m.group(2)) and not re.search(
            r"(?i) (maior|menor|mais |menos |em (amarelo|azul|verde|rosa|vermelho|branco)|embaixo da)", m.group(2)):
        return R("completar", pergunta=f"Qual é {_q(m.group(1))}? Escreva do jeito que é para aparecer.",
                 guardado=f"escreve … {m.group(2).strip()}".strip())
    qual = "|".join(_POSICAO).replace("u", "[uú]")
    m = re.match(rf"(?i)(.+?) (?:(?:em|de|n?os|dos) (?:todos|tudo)(?: os v[ií]deos)?,? )?(?:menos|exceto|fora)(?: "
            "n?d?o| em)? "
            rf"(?:v[ií]deo )?({qual}|\d+)$",
                 frase)
    par = re.match(rf"(?i)(.+?) (?:n?d?o )?(?:v[ií]deo )?({qual}|\d+) e (?:[oa]s? )?(?:n?d?o )?(?:v[ií]deo "
            rf")?({qual}|\d+)(?: "
            "v[ií]deos?)?$", frase) if (
        re.search(r"(?i)v[ií]deo", frase)) else None
    lista = re.match(r"(?i)(.+?) (?:os |n?dos |nos )?v[ií]deos? (\d+(?:(?:, ?| e )\d+)+)$", frase)
    if par and re.search(r"(?i)\bentre\b|dividid|lado|junt|\d", par.group(1)):
        par = None
    if lista and re.search(r"(?i)\bentre\b|dividid|lado|junt", lista.group(1)):
        lista = None
    par = None if lista else par
    if (m or par or lista) and len(ordem) > 1:
        def num(w):
            k = _POSICAO.get(V.norma(w)) or int(w) if V.norma(w) in _POSICAO or w.isdigit() else 0
            return k if k >= 0 else len(ordem) + 1 + k
        ks = [k for k in range(1, len(ordem) + 1) if k != num(m.group(2))] if m else [
            int(x) for x in re.findall(r"\d+", lista.group(2))] if lista else [num(par.group(2)), num(par.group(3))]
        m = m or lista or par
        base = re.sub(r"(?i)^(abaix\w+|aument\w+|diminu\w+) o (?:som|[aá]udio)$", r"\1 o volume", m.group(1))
        de = "do" if re.search(r"(?i)(in[ií]cio|come[cç]o|final|fim|meio)$", base) else "o"
        rs = [_um(_montar(f"{base} {de} vídeo {k}", ctx)[0]) for k in ks if 0 < k <= len(ordem)]
        if len(rs) == len(ks) and all(r and r["ops"] and all(o.get("video") == ordem[k - 1] for o in r["ops"]) for k,
                r in zip(ks, rs)):
            return R("confirmar", f"Fazer isso em {len(ks)} vídeo{'s' if len(ks) > 1 else ''} ({', '.join(str(
                        k) for k in ks)}): "
                     f"{m.group(1).lower()}?", ops=[o for r in rs for o in r["ops"]])
        return R("completar", pergunta="Um vídeo de cada vez: qual é o primeiro, e o que eu faço nele?")
    m = re.match(r"(?i)(?:escrev[ea]|bot[ae]|coloc\w+|p[oõ]e|mostr[ae]) (?:a[ií] |na tela |um texto "
            ")?(?:quant[oa]s?|qua(?:l|is)|onde|quando) "
                 r"(.+)$", frase)
    if m and not re.search(r"[\"“:]|[A-ZÀ-Ú]{2}", frase) and not re.match(
            r"(?i)(?:eu |ele |ela |a gente )?(?:fal|dig|diss)", m.group(1)):
        return R("completar", pergunta="O que eu escrevo? Diga com as palavras certas.", guardado="escreve …")
    if re.match(r"(?i)(?:escreve|bota|mostra|coloca) cada \w+(?: na tela)?$", frase):
        return R("completar", pergunta="O que eu escrevo, e em que momento? Diga um de cada vez.", guardado="escreve …")
    if re.search(r"(?i)^troca\w* .+ de lugar com ", frase) and "video" not in n:
        return R("nao_da", "Não troco dois de lugar de uma vez. Diga para onde vai cada um, por exemplo: \"move o "
                "zoom para 1:20\".")
    m = re.match(r"(?i)repet\w+ [oa] (.+?) (?:duas|tr[eê]s|quatro|cinco|\d+) vezes$", frase)
    if m:
        r = _um(_montar(f"repete a parte do {m.group(1)}", ctx)[0])
        return {**r, "tipo": "confirmar", "resumo": f"Eu repito uma vez por pedido. {_virar_pergunta(r[
                'resumo'])}"} if (
            r and r["ops"] and r["tipo"] == "aplicado") else r
    m = re.match(r"(?i)((?:o |a |ess[ea] ).+?) (?:t[aá]|est[aá]|ficou|veio|entrou|entra)(?: muito| meio| um pouco)? "
                 r"(atrasad[oa]|tarde|adiantad[oa]|cedo)(?: demais)?$", frase)
    r = _um(_montar(f"bota {m.group(1)} mais {'cedo' if m.group(2)[0].lower() in 'at' and m.group(2)[1].lower(
                ) in 'ta' else 'tarde'}", ctx)[0]) if (
        m and not re.search(r"(?i)legenda", m.group(1))) else None
    if r and [o["op"] for o in r["ops"]] == ["item.mover"]:
        return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])}
    m = re.match(r"(?i)(?:deixa |bota |quero )?(?:a )?legenda (?:s[oó]|apenas|somente) no v[ií]deo (\d+)$", frase)
    k = int(m.group(1)) - 1 if m else 0
    if m and k < len(ordem) > 1:
        rs = [_um(_montar(f"tira a legenda do vídeo {j + 1}", ctx)[0]) for j in range(len(ordem)) if j != k]
        ops = [o for r in rs if r for o in r["ops"]]
        return R("confirmar", f"Deixar a legenda só no vídeo {k + 1} e esconder nos outros?", ops=ops) if ops else R(
            "info", "A legenda já aparece só ali.")
    m = re.match(r"(?i)n[aã]o (?:gostei|curti) d(?:[aeo]s?|ess[ea]s?) ([^,.;]+)$", frase)
    if m and not (ctx["projeto"].get("pedidos") or []) and not re.search(r"(?i)m[uú]sica|legenda", frase):
        r = _um(_montar(f"tira {m.group(1)}", ctx)[0])
        if r and r["ops"] and all(o["op"] == "item.apagar" for o in r["ops"]):
            return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])}
    m = re.match(r"troca por ((?=.*[A-ZÀ-Ú]{2})[^a-zà-ú]+)$", frase)
    alvo = _ultimo_alvo(ctx) if m else None
    if m and alvo and alvo[0] == "item" and (A.item(ctx, alvo[1]) or {}).get("tipo") == "texto":
        return R("aplicado", f"Texto trocado para {_q(m.group(1).strip())}.", ops=[
            {"op": "texto.mudar", "id": alvo[1], "texto": m.group(1).strip()}])
    r = _ate_onde(frase, ctx) or _mais_tempo(frase, ctx) or _deixa_so(frase, ctx)
    if r:
        return r
    m = re.match(r"(?i)(?:passa|muda|leva|joga|move|p[oõ]e|bota) (?:el[ea] )?(?:para|pra|pro|no) (?:o )?v[ií]deo "
            r"(\d+)$", frase)
    alvo = _ultimo_alvo(ctx) if m else None
    if m and alvo and alvo[0] == "item" and 0 < int(m.group(1)) <= len(ordem):
        v = ordem[int(m.group(1)) - 1]
        ini = A.para_final(ctx, v, min(float(t["inicio"]) for t in ctx["projeto"]["trechos"] if t["video"] == v))
        r = _um(_montar(f"passa ele para {mmss(ini)}", ctx)[0]) if ini is not None else None
        if r and r["ops"]:
            return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])}
    m = re.match(r"(?i)(?:eu )?(?:posso|consigo) (.+?)\?$", frase)
    if m or re.search(r"(?i) depois\?$", frase):
        r = _um(_montar(m.group(1), ctx)[0]) if m and "depois" not in n else None
        return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])} if r and r["ops"] and r["tipo"] in (
            "aplicado", "confirmar") else R("info", "Pode, sim. Quando quiser, é só pedir.")
    if re.search(r"(?i)^(?!.*\bn[aã]o\b).*\b(?:ficou|t[aá]|est[aá]) (?:muito "
            r")?(?:bom|boa|legal|cert[oa]|bonit[oa]|melhor)\?$", frase):
        return R("controle", "Quem decide é você. Olha como está ficando.", botoes=[_bt("ver", "Ver este momento")])
    if re.match(r"(?i)(?:t[aá]|est[aá]|ficou|que) (?:muito |meio )?(?:sem "
            "gra[cç]a|chat[oa]|fei[oa]|ruim|horr[ií]vel) (?:ess[ea]|o|a) ", frase):
        return R("completar", pergunta="O que eu faço com isso: tiro, troco ou mudo?")
    m = re.match(r"(?i)((?:o |a |ess[ea] )(?:texto|t[ií]tulo|frase).*?) (?:passa|some|sumiu|sai|t[aá] passando) "
            "(?:muito |t[aã]o )?"
                 r"r[aá]pido(?: demais)?$", frase)
    if m:
        r = _um(_montar(f"deixa {m.group(1)} mais tempo na tela", ctx)[0])
        if r and r["ops"]:
            return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])} if r["tipo"] == "aplicado" else r
    m = None if re.search(r"(?i)texto|t[ií]tulo|legenda|m[uú]sica|v[ií]deo|\bsom\b|voz", frase) else re.match(
        r"(?i)(?:o |a |ess[ea] )(.+?) (?:é|eh|t[aá]|ficou|est[aá]) (?:muito |bem |meio "
                ")?(?:irritante|chat[oa]|fei[oa]|ruim|horr[ií]vel|"
        r"sem gra[cç]a|nada a ver|brega)$", frase)
    m = m or re.match(r"(?i)(?:o |a |os |as |ess[ea] |aquel[ea] )?(.+?) n[aã]o "
            r"(?:combin\w+|encaix\w+|funcion\w+|deu certo|"
                 r"fic(?:a|ou) (?:bom|boa|legal))$", frase)
    if m and not re.search(r"(?i)m[uú]sica", frase):       # "esse susto não combinou": tirar é com a pessoa
        r = _um(_montar(f"tira {frase[:m.end(1)]}", ctx)[0])
        if r and r["ops"] and all(o["op"] in ("item.apagar", "musica.apagar") for o in r["ops"]):
            return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])}
        return R("completar", pergunta="O que eu faço com isso: tiro, troco ou mudo?")
    m = re.match(r"(?i)(?:o |a |ess[ea] )?(\w+)(?: .+)? (?:t[aá]|est[aá]|ficou|caiu) n[oa] (?:lugar|hora|momento) "
            "errad[oa]$",
                 frase)
    if m:
        return R("completar", pergunta="Para que momento ele vai? Pare ali e diga \"aqui\", ou me diga o tempo.",
                 guardado=f"move o {m.group(1)} para …", botoes=[_bt("aqui", "Usar onde o vídeo está parado")])
    m = re.match(r"(?i)(?:tira|tire|apaga|remove) o (zoom|tremor|replay) d[aeo]s? (.+)$", frase)
    ef = [x for x in ctx["projeto"].get("itens") or [] if m and x["tipo"] == m.group(1).lower()]
    if len(ef) == 1 and not re.search(r"\d|v[ií]deo|come[cç]o|fim|final", m.group(2)) and not A.ditas(ctx, m.group(2)):
        return R("confirmar", f"Tirar {_nome_item(ef[0])} de {mmss(A.para_final(ctx, ef[0]['video'], float(ef[0][
                'inicio'])))}?", ops=[{"op": "item.apagar", "id": ef[0]["id"]}])
    if re.search(r" (encurta|(deixa|bota|faz) .*video .*mais curto) ", n) and re.search(
            r" video \d+ ", n) and not re.search(r"\d+ (segundo|minuto)", n):
        return R("completar", pergunta="O que eu corto dele? Diga de que tempo até que tempo.",
                guardado="corta de … até …")
    m = re.search(r"(?i),? *\b(?:([nd]o come[cç]o|[nd]o in[ií]cio|[nd]o final|[nd]o fim|[nd]o meio|[nd]o "
            "comecinho|[nd]o finalzinho) (?:de|em)|em) "
            "(?:cada|todos os) "
            r"v[ií]deos?\b", frase)
    if m and len(ordem) > 1 and not re.search(r"(?i)transi|legenda|m[uú]sica", frase):
        base, rs = (frase[:m.start()] + frase[m.end():]).strip(" ,"), []
        for k in range(len(ordem)):                        # "em cada vídeo": um por vídeo
            rs.append(_um(_montar(_meio_do_video(f"{base} {m.group(1) or 'no começo'} do vídeo {k + 1}", ctx), ctx)[0]))
        tipo = rs[0]["tipo"] if rs[0] else ""
        if tipo in ("escolher", "baixar") and all(r and r["tipo"] == tipo and len(r["opcoes"]) == len(
                rs[0]["opcoes"]) > 0 for r in rs):         # cada opção leva os lugares todos, tendo ou não o som no PC
            if any(y["op"].startswith(("trecho.", "fala.")) for r in rs for o in r["opcoes"] for y in o["ops"]):
                return R("completar", pergunta="Quanto eu corto em cada vídeo? Por exemplo: 3 segundos do começo.")
            opcoes = [{**o, "ops": [y for r in rs for y in r["opcoes"][k]["ops"]]} for k, o in enumerate(rs[0][
                        "opcoes"])]
            em = f"em cada um dos {len(ordem)} vídeos"
            if len(opcoes) == 1:
                return R(tipo, f"{_q(opcoes[0]['rotulo'])} ainda não está neste PC. Baixo e coloco {em}?",
                        opcoes=opcoes,
                         ops=opcoes[0]["ops"])
            return R(tipo, pergunta=f"Ainda não está neste PC. Qual eu baixo e coloco {em}?" if tipo == "baixar" else
                     f"Qual delas, {em}?", opcoes=opcoes)
        if all(r and len(r["ops"]) == 1 and r["ops"][0].get("video") == ordem[k] and not r["ops"][0].get("id") for k,
                r in enumerate(rs)):
            return R("confirmar", f"{_virar_pergunta(rs[0]['resumo']).split(' em ')[0].split(' de 0')[0].rstrip(
                        '.?')} em cada um dos {len(ordem)} vídeos?", ops=[
                r["ops"][0] for r in rs])
    m = re.match(r"(?i)(?:muda|passa|bota|coloca|p[oõ]e|leva|joga) o v[ií]deo d[aeo]s? (.+?) "
            "(?:(?:pra|para|pro|por|no|em) )?(?:o )?"
                 r"(antes|primeiro|come[cç]o|in[ií]cio|final|fim|[uú]ltimo)$", frase)
    if m:                                                  # "muda o vídeo da paçoca pra antes"
        vs = {o["video"] for o in A.ditas(ctx, m.group(1))} | {x["video"] for x in ctx["projeto"].get("itens") or [
                ] if V.norma(
            x.get("texto") or "-") == V.norma(m.group(1))}
        no_nome = [v for v in ctx["projeto"]["videos"] if V.norma(m.group(1)) in V.norma(v.get("nome"))]
        if len(vs) == 1 and next(iter(vs)) in ordem and not no_nome:
            k = ordem.index(next(iter(vs))) + 1
            r = _um(_montar(f"bota o vídeo {k} " + ("primeiro" if V.norma(m.group(2)) in (
                "antes", "primeiro", "comeco", "inicio") else "por último"), ctx)[0])
            return {**r, "tipo": "confirmar", "resumo": _virar_pergunta(r["resumo"])} if r and r["ops"] else r
        if not no_nome and not re.search(r"(?i)\d|gopro|celular|c[aâ]mera", m.group(1)):
            return R("completar", pergunta="Qual vídeo muda de lugar: o primeiro, o segundo…?",
                     guardado="bota o vídeo … primeiro")
    m = re.match(r"(?i)(?:tira|tire|remov\w+|apag\w+) (?:a |essa |aquela )?palavra (.+?) da legenda[.!]*$", frase)
    if m:
        return _tirar_da_legenda(Pedido(toks, [], ctx, frase), m.group(1).strip(" \"'“”"))
    if " contador " in n and " nao " not in n and re.search(r"\d", n) and not any(t.k == "aspas" for t in toks):
        return _contador(frase, n, ctx)
    if any(t.k == "aspas" for t in toks) or any(x in cs for x in ("escreve", "escrever", "escreva", "escrito",
                "nao")) or (
            V.gritos(toks)) or re.search(r" quando (eu |ele |ela )?(fal|dig|diss)", n):
        m = re.match(r"(?i)(?:termina|acaba|encerra|finaliza)\w*(?: o v[ií]deo)? quando (?:eu |a gente "
                     r")?(?:fal|dig|diss)\w+ (.+)$",
                     frase)
        if m and "nao" not in cs:
            return _fim_do_video(ctx, m.group(1).strip(" .!?"))
        m = re.match(r"(?i)(?:quando|na hora que|assim que) (?:eu |a gente )?(?:fal|dig|diss)\w+ (?:d[aeo]s? "
                     r")?(.+?)[,.;]? *"
                     r"(?:escrev\w+|(?:bot|coloc|p[oõ])\w+ (?:um |o )?(?:texto|t[ií]tulo))[.:!]*$", frase)
        return R("completar", pergunta="O que eu escrevo?", guardado=f'escreve … quando eu falar "{m.group(1)}"') if (
            m and A.ditas(ctx, m.group(1))) else None
    if re.search(r" (tira|tirar|corta|remove|muta|sem) (\w+ ){0,2}(som|audio|voz|barulho) .*(deixa|fica|mantem|com) "
                 r"(so|somente|"
                 r"apenas) (com )?(a )?musica | (deixa|fica) so (a )?musica ", n):
        # "tira o som do vídeo e deixa só a música": o que fica é a música
        resto = re.sub(r"(?i)^.*m[uú]sica\s*", "", frase) or "do vídeo todo"
        return _um(_montar("tira o som " + resto, ctx)[0])
    if re.search(r" (deixa|fica|quero) (so|somente|apenas) (o som d)?(a )?(minha )?voz ", n) and not re.search(r"\d",
                n):
        ms = [x for x in ctx["projeto"].get("musicas") or [] if x.get("ligado", True)]
        return R("confirmar", "Tirar a música e deixar a sua voz?", ops=[
            {"op": "musica.apagar", "id": x["id"]} for x in ms]) if ms else R("info", "Este vídeo não tem música.")
    if re.search(r" voz .*(mais alt[ao]|maior|por cima) (d[ao] )?(que |do que )?(a )?musica ", n):
        return _um(_montar("aumenta a minha voz no vídeo todo", ctx)[0])
    if re.search(r" (musica) .*mais (alt[ao]) (do )?que (a )?(minha )?voz ", n):
        return _um(_montar("aumenta a música", ctx)[0])
    m = re.match(r"(?i)(?:deixa|mant[eé]m|mostra|quero) (?:s[oó]|somente|apenas) ((?:a (?:parte|hora)|o "
                 r"(?:trecho|peda[cç]o|momento|"
                 r"\w+ v[ií]deo|v[ií]deo \d)|d[eao] ).*)$", frase)
    if m and not re.search(r" (legenda|musica|texto|zoom|voz|efeito)", n):
        return _so_fica(m.group(1), ctx)
    # só "do 2:05 ao 2:50"
    if re.fullmatch(r" (do|de) .+", n) and not any(t.c in V.ACAO or t.c in V.OBJETO for t in toks):
        x, p = A.item(ctx, ctx.get("ultimo")), _montar(frase, ctx)[0]
        onde = _onde(p) if p.faixas and not p.resto() else []
        ps = [y for o in onde for y in o[3]] if onde and not _ruim(onde) else []
        if x and len(ps) == 1 and _ultimo_alvo(ctx) == ("item", x["id"]):      # é onde vale o que ela acabou de pedir
            return R("aplicado" if x["tipo"] == "velocidade" else "confirmar", f"{_nome_item(x)[:1].upper(
                        )}{_nome_item(x)[1:]}"
                     f": de {mmss(onde[0][1])} a {mmss(onde[0][2])}{'.' if x['tipo'] == 'velocidade' else '?'}", ops=[
                         {"op": "item.mover", "id": x["id"], **{c: ps[0][c] for c in ("video", "inicio", "fim")}}])
    m = re.search(r" contador (?:\w+ )*?(?:ate|de) (?:r\$ )?(\S+)|(\S+) (?:reais )?subindo ", n)
    if re.search(r" (contador|subindo) ", n) and re.search(r"\d", (m.group(1) or m.group(2) or "") if m else ""):
        return _contador(frase, n, ctx)
    if re.fullmatch(r" (bem |muito |um pouco )?mais (rapido|devagar|lento) ", n) and not any(
            (A.item(ctx, ctx.get(c)) or {}).get("tipo") == "velocidade" for c in ("ultimo", "selecionado")):
        lento = " rapido " not in n
        return R("completar", pergunta=f"O que passa mais {'devagar' if lento
                else 'rápido'}? Diga de onde até onde, ou \"o "
                                       "vídeo todo\".", guardado="câmera lenta …" if lento else "acelera …")
    if re.fullmatch(r" (eu )?(odiei|detestei)( isso| tudo| esse| essa| \w+)? ", n):
        return _desfazer()
    if re.search(r" tela final ", n):
        return R("completar", pergunta="O que eu escrevo no final? Por exemplo: "
                                       "ME SEGUE LÁ.", guardado="escreve … no final")
    if re.search(r"^ (bota|poe|coloca|leva|passa) a parte .*(no|pro|para o) (comeco|inicio|final|fim)", n):
        return R("completar", pergunta="De que tempo até que tempo é essa parte?", guardado="copia de … " + (
            "pro final" if re.search(r"(final|fim)", n) else "pro começo"))
    if re.search(r" contador ", n):
        return R("completar", pergunta="Contador até quanto? Por exemplo: "
                                       "contador até 420.", guardado="bota um contador até …")
    if re.search(r" (quanto tempo|qual o tamanho|quantos minutos) (tem|dura|ta|esta|ficou|ficou com)? ?(o|esse|meu)? "
                 r"?video ", n):
        return R("info", f"O vídeo está com {mmss(A.total(ctx))}.")
    if re.search(r" (deixa|deixar|fica|quero) (o video |a imagem |isso )?mais (clar|escur)", n):
        return R("nao_da", "Ainda não mexo na luz nem na cor da imagem. Posso fazer zoom, texto, legenda e cortes.",
                 botoes=_pode_ia(ctx))
    if not re.search(r"[,;.]", frase) and re.fullmatch(r" (a )?legenda (ta|esta|ficou) (cobrindo|tampando|tapando|em "
                                                       r"cima d\w+|na frente d\w+) .+", n):
        r = _um(_montar("legenda mais para baixo", ctx)[0])
        return {**r, "tipo": "confirmar", "resumo": "Deixo a legenda mais para baixo?"} if r["ops"] else r
    x = next(((t, b, bt) for a, t, b, bt in _PRONTAS if a.search(n)), None)
    if x and not (x[0] == "nao_achei" and not re.search(r" (bota|botar|poe|coloca|colocar|insere|quero|mostra) ", n)):
        return R(x[0], x[1], botoes=[_bt(i, rot) for i, rot in x[2]])
    m = re.search(r"(?i)\b(?:tira|corta|remov\w+|apag\w+|elimin\w+) (?:a parte|o momento|a hora|o trecho|o peda[cç]o) "
                  r"(?:d[aeo]s? |em que |que |quando )(.+)$", frase)
    f = _frase_falada(ctx, m.group(1)) if m and not re.search(r"\d", frase) else None
    if f:
        return R("confirmar", f"Cortar {_q(f['texto'])} em {mmss(A.para_final(ctx, f['video'], f['inicio']))}?", ops=[
                _corte(f)])
    return None


def _contador(frase: str, n: str, ctx: dict) -> dict | None:
    """"contador até 420": a animação do app que conta o dinheiro."""
    toks = V.pedacos(frase, A.palavras_ditas(ctx))
    num = next((t for t in reversed(toks) if t.k in ("num", "grana") and re.search(r"\d", t.n)), None)
    if num is None:
        return None
    valor = re.sub(r"[^\d.,]", "", num.orig).strip(".,")
    p = _montar("bota um meme " + (frase[num.fim:] if " quando " in n or " em " in n or " aqui " in n else "aqui"),
                ctx)[0]
    return _colocar(p, lambda o, x: [{"op": "midia.inserir", **o, "origem": "animacao", "ref": "contador_rs",
                "midia": "video",
                                      "nome": "R$ subindo", "pos": {"modo": "auto"}, "params": {"valor": valor}, **x}],
                    f"Contador até R$ {valor}", 2.4)


def _da_pergunta(frase: str, ctx: dict) -> str:
    """"Qual cor?" (da legenda) aberta, "deixa rosa mesmo": a cor é da legenda, não de um texto."""
    abertas = [x for x in ctx["projeto"].get("pendencias") or [] if isinstance(x, dict) and isinstance(x.get(
                "resposta"), dict)]
    ops = [o for x in (abertas[-1]["resposta"].get("opcoes") or [] if abertas else []) for o in x.get("ops") or []]
    m = re.match(r"(?i)(?:deixa|bota|p[oõ]e|coloca|quero|pode ser|usa)?\s*(?:de |em |a |o )?(" + _COR + r")"
                 r"(?: mesmo| ent[aã]o| a[ií])*[.!]*$", frase)
    return f"deixa a legenda {m.group(1)}" if m and ops and all(str(o.get("chave")).startswith(
                "legenda.cor") for o in ops) else frase


def _interpretar(frase: str, ctx: dict, jeito: str = "") -> dict:
    if re.fullmatch(r"(?i)(n|nao|não|ai não|ah não)\s*[,.]+\s*(tira|apaga|remove)\s+(ele|ela|ess[ea]).*", frase) and (
            A.item(ctx, ctx.get("ultimo"))) and not _acabou_de_entrar(ctx):
        # "não, tira ela": a risada que já estava lá
        return _interpretar(re.sub(r"^[^,.]+[,.]+\s*", "", frase), ctx)
    if re.fullmatch(r"(?i)(n|nao|não|ai não|ah "
                    r"não)\s*[,.]+\s*(tira|apaga|remove|cancela|desfaz)(\s+(isso|ele|ela|essa?|a[ií]))*[.!]*", frase):
        return _desfazer()                                 # "não, tira": desgostou do que acabou de entrar
    if re.fullmatch(r"(?i)(ok|sim|isso|t[aá]|pode|beleza)( ser)?[\s,]+(mas|s[oó] que) (mais|menos)[.!]*", frase):
        return R("completar", pergunta="O que eu mudo? Por exemplo: \"zoom mais fraco\" ou \"música mais baixa\".",
                 guardado="…")
    if K.valendo(ctx["projeto"]) and _familia(ctx)[0]:     # "tira isso, não gostei": o que acabou de entrar
        frase = re.sub(r"(?i)^(tira|apaga|remove|desfaz) (isso|ele|ela)[, ]+(que )?(eu )?(n[aã]o "
                r"(gostei|curti))\b.*$", r"\5", frase)
    r = _deixa_o_que_tirou(frase, ctx)
    if r:
        return r
    frase = _da_pergunta(frase, ctx)
    num = _cada_um(frase, ctx)[1]
    if num:                                                # "dos três vídeos", e são dois: não adivinha
        total = len(A.ordem_dos_videos(ctx["projeto"]))
        quantos = "Você tem um vídeo só" if total == 1 else f"Você tem {total} vídeos, e não {num}"
        return _guardar(R("completar", pergunta=f"{quantos}. Em qual eu faço: no primeiro, no segundo, em todos?"
                          if total > 1 else f"{quantos}. Em que momento dele eu faço?", guardado=re.sub(
                              r"(?i)\b(?:n|d|em |de )?(?:todos )?os \w+ v[ií]deos", "…", frase)), frase, ctx)
    r = _sim_na_escolha(frase, ctx) or _quais_dois(frase, ctx)
    if r:
        return r if r["guardado"] is None or isinstance(r["guardado"], dict) else _guardar(r, frase, ctx)
    r = _na_fala(frase, ctx)
    if r:
        return _guardar(r, frase, ctx)
    frase = _EM_TANTO.sub(r"\1 \3", frase)                 # "adianta a buzina em dois segundos": é quanto, não onde
    frase = _de_outro_jeito(frase, ctx)
    if K.larga(frase) and "guardado" not in ctx and not V.norma(frase).startswith(("cancela", "pode")):
        return R("info", _QUIETO)
    r = _muda_o_que_existe(frase, ctx)
    if r:                                                  # "o zoom do 1:40": o tempo só dizia qual é
        hora = re.sub(r"(?i)\b(zoom|texto|t[ií]tulo|tremida|tremor|som|meme|efeito|emoji|risada|replay) "
                r"(?:d[eoa]s?|que (?:t[aá]|est[aá]) \w+) "
                      r"(?:minuto )?\d+:\d\d", r"\1", frase)
        return {**_guardar(r, frase, ctx), **({"lida": hora} if hora != frase else {})}
    r = _sob_medida(frase, ctx)
    if r:
        return _guardar(_travar(r, ctx, jeito), frase, ctx)
    curta = _RABO.sub("", frase)
    if curta != frase and any(t.c in V.ACAO or t.c in V.OBJETO for t in V.pedacos(curta, A.palavras_ditas(ctx))):
        frase = curta
    toks, spans = _ler(frase, ctx)
    if M.retratou(toks):
        return R("info", _QUIETO)
    s = M.cena_depois(spans)
    if s:                                                  # "quando ficar pronto apaga o texto": condição, não momento
        resto = f"{frase[:toks[s['i']].ini]} {frase[toks[s['j'] - 1].fim:]}".strip(" ,")
        return _interpretar(resto, ctx, M.CONDICAO) if resto else _nao_sei(ctx, frase)
    jeito = jeito or M.classificar(toks, spans)
    if re.match(r"(?i)se (eu )?fosse (voc[eê]|vc|tu)\b", frase):
        curta = M.sem_a_condicao(toks, frase)
        if curta:
            return _interpretar(curta, ctx, M.DUVIDA)
    # "se eu não gostar, tira a música": vale o pedido, como pergunta
    if jeito == M.CONDICAO and not s:
        curta = M.sem_a_condicao(toks, frase)
        if curta:
            return _interpretar(curta, ctx, M.CONDICAO)
    if jeito == M.DEPOIS:
        return R("info", _QUIETO + " Quando quiser, é só pedir.")
    if jeito in (M.PERGUNTA, M.HISTORICO):
        r = _pergunta(Pedido(toks, spans, ctx, frase), jeito)
        if r:
            return r
    falou = " " + " ".join(t.n for t in toks if t.k == "pal") + " "
    if re.search(r" (isso|isto|esse|essa|aquilo|ai|numero|ali) (\w+ )?nao (eh|e|era|foi) (\w+ ){0,2}("
                 r"endereco|telefone|celular|cpf|rg|documento|contato|dado|chave pix) ", falou):
        return R("protegido", "Se isso não é endereço, telefone nem documento, pare o vídeo em cima e toque no botão: "
                 "eu deixo de esconder essa palavra.", botoes=[_bt("nao_e_dado", "Não é dado pessoal")])
    if re.search(r" musica (\w+ )?(comeca|comecar|entra|entrar) (\w+ )?(alt|baix|fort|lev|frac)\w* .*(depois|vai) ",
                 falou):
        return R("nao_da", "A música fica com um volume só do começo ao fim. Posso deixar ela toda mais alta ou mais "
                           "baixa.")
    r = _tirar_menos(frase, toks, ctx)
    if r:
        return _guardar(_travar(r, ctx, jeito), frase, ctx)
    peds = _montar(frase, ctx)
    if len(peds[0].frase) < len(frase.strip(" .,!?")):    # foi dividida; mas pode ser um pedido só
        todo = Pedido(toks, [], ctx, frase)
        if peds[0].acao("desfazer") and not any(p.acoes or p.tem_quando for p in peds[1:]):
            peds = [todo]                                  # "desfaz o corte e o zoom"
        r = _trocar(todo)                                 # "na legenda tá Bia, troca por Bya"
        if r and r["tipo"] not in ("nao_achei", "completar") and not any(_so_troca(p) for p in peds):
            return _guardar(_travar(r, ctx, jeito), frase, ctx)
        if sum(bool(p.acoes) for p in peds) < 2:          # "a placa é minha, então pode mostrar"
            r = _protegido(todo)
            if r and r["tipo"] == "protegido":
                return r
    alvo = _ultimo_alvo(ctx)
    for p in peds if alvo and alvo[0] in ("musica", "volume") else ():
        if not p.objs and not p.reacao and not p.citado and not p.grito and all(
                p.t[s["i"]].c == "agora" for s in p.spans) and not p.acao("devolver") and (
                _direcao_som(p) or _so_mais(p) or p.re(r" (abaixa|aumenta|sobe|diminui|tira|apaga|corta) "
                                                       r"(el[ae]|isso) ")):
            r = _no_mesmo_som(p, alvo)
            if r:
                return _guardar(_travar(r, ctx, jeito), frase, ctx)
    if alvo and alvo[0] in ("corte", "legenda") and len(peds) == 1 and not peds[0].spans and not peds[0].objs and not (
            peds[0].reacao or peds[0].citado or peds[0].grito):
        p = peds[0]
        if alvo[0] == "corte" and _so_mais(p):
            return _guardar(R("completar", pergunta="Cortar mais de onde até onde?", guardado="corta de …"), frase, ctx)
        if alvo[0] == "legenda" and p.re(r" el[ea] ") and p.verbo in ("", "deixar", "por", "aumentar", "diminuir",
                "mover",
                                                                      "tirar") or alvo[0] == "legenda" and p.re(
                                                                          r" (sobe|desce|abaixa|levanta) el[ea] "):
            r = _um(_montar(re.sub(r"(?i)\bel[ea]\b", "a legenda", frase, count=1), ctx)[0])      # "deixa ela verde"
            if r and r["ops"]:
                if p.tira and r["tipo"] == "aplicado":
                    r["tipo"], r["resumo"] = "confirmar", _virar_pergunta(r["resumo"])
                return _guardar(_travar(r, ctx, jeito), frase, ctx)
    if _ultimo_foi_legenda(ctx):                           # "maior e verde", "tira o fundo": ainda fala da legenda
        for p in peds:
            if p.verbo != "escrever" and not p.objs and not p.reacao and not p.citado and not p.isso and not (
                    p.grito) and not p.tem_quando and (
                    p.cor() or _tamanho(p) or _vertical(p)) and not p.re(r" el[ea] ") or p.objs == ["fundo"]:
                p.mais_objs = ["legenda"]
                p._palavras(p.ks)
    rs = [(p, r) for p, r in ((p, _um(p)) for p in peds) if r]
    if any(r["resumo"] == _QUIETO for _p, r in rs):        # "corta não, deixa de 1:00 a 1:10": deixar é não mexer
        rs = [(p, r) for p, r in rs if r["resumo"] == _QUIETO or not (
            r["tipo"] == "completar" and p.verbo in ("deixar", "manter") and not p.objs)]
    # "iae mano, seguinte, corta…": a conversa da frente não é pedido
    if any(r["tipo"] != "nao_sei" for _p, r in rs):
        rs = [(p, r) for p, r in rs if r["tipo"] != "nao_sei" or p.acoes or p.objs or p.reacao or p.spans or p.grito
              or len(p.resto().split()) > 3]
    if not rs:
        return _nao_sei(ctx, frase)
    for p, r in rs:
        r["frase"] = f"{p.frase} {p.emprestado}" if p.emprestado else p.frase
        r["guardado"] = r["guardado"] or (p.guarda if r["tipo"] != "nao_achei" else None)
    r = _contar(_travar(_juntar([r for _p, r in rs]), ctx, jeito))
    if not r["partes"]:
        r.pop("frase", None)
    return _guardar(r, frase, ctx)


def _guardar(r: dict, frase: str, ctx: dict) -> dict:
    """O que falta para terminar depois vai num formato só: a frase e para onde a pessoa apontava naquela hora."""
    r = _sem_ouvir(r, ctx, frase)
    for x in r["partes"] or [r]:
        if x["tipo"] == "nao_achei" and not x["guardado"]:          # meme ou som que não tem: dizer "aqui" não resolve
            continue
        f = frase if x is r and x["tipo"] in ("esperando", "nao_achei") else x["guardado"] or frase
        x["guardado"] = {"frase": f.strip(), **{c: ctx.get(c) for c in ("agulha", "selecionado", "ultimo")}} if x[
            "tipo"] in ("completar", "esperando", "nao_achei") else None
    return r


_DESISTE = re.compile(r"(n[aã]?o?|deixa|esquece|cancelar?|nada|nenhum[ao]?|para|n[aã]o quero|"
                      r"n[aã]o precisa)( pra l[aá]| quieto| assim| isso| a[ií]| mais| mano| n[aã]o)*")
_NAO_SABE = re.compile(r"(eu )?(n[aã]o sei|pera[ií]?|espera( a[ií])?|calma|"
                       r"sim|ok|t[aá]|pode|isso a[ií])( mano)?")
_SO_LUGAR = V.ENCHE | {"poe", "bota", "coloca", "marca", "deixa", "quero", "momento", "nesse", "ponto", "sim", "exato",
                       "bem", "por", "usa", "faz"}


def _lugar(resposta: str, ctx: dict) -> str:
    """"põe aqui", "nesse ponto", "em 1:20", "no minuto 2", "1:20": a resposta é só um lugar? Devolve ele escrito."""
    toks = V.pedacos(resposta, A.palavras_ditas(ctx))
    if all(t.k == "pont" or t.c in _SO_LUGAR | {"ai", "ali", "la"} for t in toks) and any(
            t.c in ("ai", "ali", "nesse", "ponto") for t in toks):
        return "aqui"
    spans = [s for s in A.ler(toks, ctx) if s["q"]["tipo"] in ("ponto", "isso")]
    dentro = {k for s in spans for k in range(s["i"], s["j"])}
    if len(spans) == 1 and all(k in dentro or t.k == "pont" or t.c in _SO_LUGAR for k, t in enumerate(toks)):
        q = spans[0]["q"]
        em = q["ancora"]["em"] if q["tipo"] == "ponto" else "agulha"
        if em == "agulha":
            return "aqui"
        t = resposta[toks[spans[0]["i"]].ini:toks[spans[0]["j"] - 1].fim]
        return {"inicio": "no começo", "fim": "no final"}.get(em) or (
            f"em {mmss(q['ancora']['t'])}" if em == "tempo" else t if em == "origem" else "")
    r = A.Leitor(toks, ctx).tempo(0, True) if toks else None
    if r and r[1] >= len(toks) and r[2] != "seg":          # só "1:20", "minuto 2"
        return f"em {mmss(r[0])}"
    return ""


def _trocar_lugar(frase: str, lugar: str, ctx: dict) -> str:
    """O mesmo pedido, com o momento que não foi achado trocado pelo lugar que a pessoa disse."""
    toks, spans = _ler(frase, ctx)

    def falta(a):
        return a.get("em") in ("fala", "cena") and not _momentos({"ancora": a}, ctx)[1]
    for s in spans:
        q, ini, fim = s["q"], toks[s["i"]].ini, toks[s["j"] - 1].fim
        if q["tipo"] == "ponto" and falta(q["ancora"]):
            return f"{frase[:ini]} {lugar} {frase[fim:]}"
        if q["tipo"] == "faixa" and (falta(q["de"]) or falta(q["ate"] or {})):
            def ponta(a):
                if falta(a):
                    return {"no começo": "o começo", "no final": "o final"}.get(lugar) or re.sub(r"^em ", "", lugar)
                return {"tempo": mmss(a.get("t")), "inicio": "o começo", "fim": "o final", "agulha": "aqui"}.get(
                    a["em"]) or f"quando eu falo \"{a.get('texto')}\""
            de = ponta(q["de"])
            de, ate = "daqui" if de == "aqui" else "de " + de, ponta(q["ate"] or {"em": "fim"})
            return f"{frase[:ini]} {de} até {ate} {frase[fim:]}"
    return ""


# a pessoa respondeu só QUAL coisa quer mudar: a pergunta seguinte já diz as saídas
_ASPECTOS = ((r"cor", "Qual cor? Por exemplo: amarelo, verde, vermelho ou branco."),
             (r"tamanho|letra", "Maior ou menor?"), (r"lugar|altura|posicao", "Mais para cima ou mais para baixo?"),
             (r"tempo|duracao", "Mais tempo ou menos tempo na tela?"), (r"volume|som", "Mais alto ou mais baixo?"),
             (r"texto( novo)?|frase", "Qual é o texto novo?"),
             (r"estilo", "Qual estilo? Por exemplo: karaokê ou neon."))


def _aspecto(resposta: str, frase: str, ctx: dict) -> dict | None:
    t = " ".join(V.norma(w) for w in resposta.split())
    if frase == "apaga …" and re.fullmatch(r"(o )?(que )?(eu |voce )?(ja )?(pedi|pediu|fiz|pedidos)", t):
        return R("controle", "Toque no botão para tirar tudo o que você já pediu.",
                 botoes=[_bt("limpar_pedidos", "O que eu pedi")])
    if frase == "apaga …" and re.fullmatch(r"(o )?projeto( inteiro| todo)?", t):
        return R("controle", "Toque no botão para apagar o projeto. Os seus vídeos não são apagados.",
                 botoes=[_bt("apagar_projeto", "O projeto")])
    perg = next((y for x, y in _ASPECTOS if re.fullmatch(rf"(so )?(a |o )?({x})( d[aeo]l[ae])?", t)), None)
    if not perg or re.match(r"(?i)(bota|p[oõ]e|coloca|escreve|titulo|corta|tira|apaga)\b", frase):
        return None
    if "texto novo" in perg:
        frase = "troca o texto pra …"
    return R("completar", pergunta=perg, guardado={
        "frase": frase if "…" in frase else frase + " …", **{c: ctx.get(c)
                                                             for c in ("agulha", "selecionado", "ultimo")}})


# palavra de quem fala com o app, e não de quem dita um texto
_FALA_COM_O_APP = re.compile(
        r" (deixa|ja|nao|nem|acho|ali|aqui|ai|la|tanto faz|pode|podia|qualquer|sei|talvez|voce|vc|app|escolhe|"
                             r"decide|depende|tipo|alguma|algum|algo|coisa|mesmo|esse|essa|isso|aquele|aquela|precisa|melhor|sem|"
                             r"depois|quando|quero|queria|igual|outro|outra|sim|ok|ta|hum|sera|tem|"
                             r"ficou|gostei|video|texto|legenda) ")
_CONVERSA = re.compile(
        r" (ja|nao|nem|qualquer|tanto|deixa|precisa|nada|esquece|sei|melhor|talvez|depende|escolhe|decide|voce|vc|"
                       r"gostei|bom|otimo|legal|obrigad[oa]|valeu|hum|sera) ")
_TANTO_FAZ = re.compile(
        r"((ah|ai|entao|por mim|pra mim|eu acho que|acho que) )*(tanto faz|pode ser|sei la|qualquer (um|uma|coisa)|"
                        r"(o )?(que|qual) (voce|vc|ce|tu) (achar|quiser|preferir|escolher)( melhor)?|(voce|vc|ce) "
                                "(que )?(escolhe|"
                        r"decide|sabe)|voce que sabe|depende|talvez)( (mesmo|ai|entao|mano|pra mim|por mim))*")


def _sobra(resposta: str, r: dict, ctx: dict) -> bool:
    """Sobrou na resposta palavra que não é lugar, tempo, coisa conhecida nem o nome do que entrou? ("aqui tá lindo")"""
    if re.match(r"(?i)(quando|na hora|no momento|onde|assim que|depois|antes|at[eé]|de |do |da |n[oa] )", resposta):
        return False
    ops = [o for x in r["partes"] or [r] for o in x["ops"] + [y for z in x["opcoes"] for y in z["ops"]]]
    sabe = set(V.norma_frase(" ".join(str(o.get(c) or "") for o in ops for c in ("nome", "texto", "ref"))))
    sabe |= set(V.norma_frase(" ".join(str(x.get("nome") or x.get("texto") or "") for c in ("itens", "videos",
                "musicas")
                                       for x in ctx["projeto"].get(c) or [])))
    return any(len(w) > 2 and not re.search(r"\d", w) and w not in V.ENCHE | V.PRONOME | V.ARTIGO | sabe
                and w not in V.ACAO
               and w not in V.OBJETO and w not in V.REACAO and w not in V.CORES and w not in K.NUMEROS
                           and w not in V.ORDINAIS
               and w not in _DE_LUGAR and not A.ditas(ctx, w) for w in V.norma_frase(resposta))


_DE_LUGAR = set("comeco inicio meio fim final comecinho finalzinho metade todo toda tudo inteiro inteira minuto "
        "minutos segundo "
                "segundos ate desde agora aqui ali antes depois hora parte pedaco momento quando embaixo cima baixo "
                        "canto lado "
                "esquerda direita topo maior menor alto baixa alta baixo mais menos rapido lento forte fraco so "
                        "ultimo ultima "
                "nesse nessa desse dessa naquele naquela ponto lugar primeiro primeira todas todos vezes vez grande "
                        "pequeno pequena".split())


def _como_estava(guardado: dict) -> dict:
    """A resposta não respondeu a pergunta nem é um pedido inteiro: nada muda, e dá para responder de novo."""
    return R("info", "Deixei como estava.", guardado=dict(guardado), botoes=[_bt("responder", "Responder de novo")])


_MANDA_ESCREVER = re.compile(
    r"(?i)^(?:(?:e|ent[aã]o|a[ií]|ah|ent[aã]o t[aá]|por favor|quero que|pode) )*(?:escrev\w+|digit[ae]\w*|"
    r"(?:bot[ae]|coloc\w+|p[oõ]e)(?: a[ií])? escrito)(?: a[ií]| pra mim| na tela| assim| o texto)*:? (.+)$")
_NAO_QUER_TEXTO = re.compile(
    r"(n[aã]o|nem) (quero|precisa|preciso|vou querer|bota|coloca|escreve)( mais)?( de)?( "
            "(ess[ea]|est[ea]|o|a|nenhum|nenhuma"
    r"|um|uma))?( (texto|t[ií]tulo|frase|nada|isso|escrita|letra))( n[aã]o| mais| a[ií])*")
_COISA_QUE_NAO_CONTA = {"", "cor", "hora", "numero", "dinheiro", "palavra", "imagem", "projeto"}


def _e_pedido_novo(guardado: dict, frase: str, ctx: dict) -> bool:
    """Com pergunta aberta: a frase, sozinha, é um pedido (verbo de pedido e coisa conhecida), e não a resposta?"""
    dita, n = _limpar(guardado.get("frase")), V.norma_frase(frase)
    if '"' in frase or _lugar(frase, ctx) or not dita or not n:
        return False
    if _NO_TEXTO.match(frase) and re.search(r"[A-ZÀ-Ú]{2}|\d", frase) or _MUDA_TEXTO[0].match(
                frase) and not dita.startswith(
            "troca"):
        return True
    itens = {w for x in ctx["projeto"].get("itens") or [] for w in V.norma_frase(str(x.get("texto") or x.get(
                "nome") or ""))
             if len(w) > 3}
    coisas = {V.OBJETO.get(w, "") for w in n} - _COISA_QUE_NAO_CONTA | {"midia" for w in n if V.REACAO.get(w)} | {
        "item" for w in n if w in itens}
    verbo = next((V.ACAO[w] for w in n[:4] if w in V.ACAO), "")
    coisas -= {"item"} if "midia" in coisas else set()
    if verbo == "escrever" and re.search(r"[A-ZÀ-Ú]{2}", frase) and not dita.startswith(("escreve", "titulo")):
        return True
    if not K.pedido_inteiro(frase) or not coisas:
        return False
    if verbo in ("por", "deixar") and coisas <= {"midia", "som", "meme", "emoji"} and re.search(
            r"(?i)\b(som|meme|emoji|risada|barulho|efeito)\b.*…|…", dita) and not dita.startswith(("escreve", "cort",
                        "tir")):
        return False                                       # "Qual som?" "bota palmas"
    return True


def _pedido_no_meio(guardado: dict, frase: str, ctx: dict) -> dict | None:
    """Porta da frente de toda pergunta aberta: pedido novo é lido do zero, e nunca vira a resposta nem texto na tela.
    "O que eu escrevo?" + "escreve PARTIU" = o texto é PARTIU."""
    texto = K.pede_texto({"guardado": guardado})
    grito = not re.search(r"[a-zà-ÿ]", frase)
    baixa = _sem_grito(frase, ctx) if grito else frase
    nu = baixa.strip(" .!?,")
    if texto and re.match(r'^[\"“].*[\"”]$', frase.strip()):
        return None
    if texto and (_NAO_QUER_TEXTO.fullmatch(nu.lower()) or grito and re.match(
            r"(?i)(n[aã]o|nem|deixa|esquece) ", nu) and K.recusa_o_texto(baixa)):
        return _como_estava(guardado)
    m = _MANDA_ESCREVER.match(frase) if texto else None
    if m and not _LUGAR_NO_FIM.search(m.group(1)) and not _pedacos_de(baixa):
        dito = m.group(1).strip(' "“”')
        if ctx.get("do_cartao") is True or not dito.isupper():
            return _vai_aparecer(guardado, dito, ctx)
        return _continuar(guardado, f'"{dito}"', ctx)
    if not (_e_pedido_novo(guardado, baixa, ctx) or m):
        if texto and grito and V.ACAO.get((V.norma_frase(baixa) or [""])[0]) and " " in nu:
            return _vai_aparecer(guardado, frase.strip(), ctx)               # "TIRA O PÉ": pode ser texto ou pedido
        return None
    r = _interpretar_tudo(baixa, {k: v for k, v in ctx.items() if k not in ("guardado", "do_cartao")})
    if all(x["tipo"] == "nao_sei" for x in r["partes"] or [r]):
        return _como_estava(guardado) if not texto else None
    if texto and grito and not m or ctx.get("do_cartao") is True:
        r = _so_propor(r, ctx)
    return {**(_com_grito(r) if grito else r), "ordem_nova": True}


def _resposta_aberta(guardado: dict, resposta: str, ctx: dict) -> dict:
    """Com pergunta aberta, o texto ou responde ESSA pergunta, ou é um pedido novo inteiro. O resto não mexe."""
    limpa, dita = resposta.strip(" .!,?"), _limpar(guardado.get("frase"))
    livre = bool(re.search(r"[\"“]", resposta)) or limpa.isupper() and len(limpa) > 1
    if not dita:
        return _continuar(guardado, resposta, ctx)
    # "Qual é o seu @?": só serve um @, ou uma palavra só, com cartão
    if dita.startswith("escreve meu @"):
        escreve = {**guardado, "frase": dita.replace(" meu @", "", 1)}
        m = re.fullmatch(r"(?:(?:o meu |meu |o )?(?:@|arroba|insta)? ?(?:[eé] )?)?@ ?([\w.]{2,})", limpa)
        if m:
            return _continuar(escreve, "@" + m.group(1), ctx)
        if re.fullmatch(r"[\w.]{4,}", limpa) and not _FALA_COM_O_APP.search(f" {V.norma(
                limpa)} ") and not K.recusa_clara(limpa):
            return _vai_aparecer(escreve, "@" + limpa, ctx)
        if not K.pedido_inteiro(resposta) and not K.ordem_depois(resposta):
            return _como_estava(guardado)
    if livre:
        return _continuar(guardado, resposta, ctx)
    if K.pede_texto({"guardado": guardado}) and ctx.get("do_cartao") is True and not K.recusa_o_texto(
                resposta) and not re.search(
            r"[A-ZÀ-Ú]{2}", resposta) and not K.pedido_inteiro(resposta):
        return _continuar(guardado, f'"{limpa}"', ctx)     # digitado no campo do próprio cartão: é o texto, inteiro
    ordem, texto = K.ordem_depois(resposta), K.pede_texto({"guardado": guardado})
    # "esquece isso e bota um zoom em 1:20": pedido novo, com cartão
    if ordem:
        return {**_so_propor(_inteira(ordem, ctx), ctx), "conferido": True}
    lugar = re.sub(r"(?i)^(?:n[aã]o,? )?(?:aqui|a[ií]|ali) n[aã]o[ ,.]+(?:[eé] )?|^n[aã]o[ ,.]+(?=(?:[eé] "
            ")?(?:em|aos?|no|na|aqui) )",
                   "", resposta)
    if lugar != resposta and not texto and _lugar(lugar, ctx):
        return _continuar(guardado, lugar, ctx)            # "aqui não, em 1:25": respondeu onde
    n = " " + " ".join(V.norma_frase(resposta)) + " "
    if texto and not _NAO_SABE.fullmatch(limpa.lower()) and not K.recusa_o_texto(resposta) and (K.tem_recusa(
                resposta) or re.match(
                r" (nao|nem|deixa|esquece|sem) ", n)):
        return _vai_aparecer(guardado, limpa, ctx)
    if K.tem_recusa(resposta) or K.recusa_clara(resposta) and not dita.startswith("deixa só") or K.larga(
                resposta) or K.nega_a_pergunta(resposta) or _DESISTE.fullmatch(limpa.lower(
                )) or re.match(
            r" (nao|nem|deixa|esquece) ", n) and not K.pedido_inteiro(resposta) and not _NAO_SABE.fullmatch(
                        limpa.lower()):
        return _como_estava(guardado)
    if _TANTO_FAZ.fullmatch(n.strip()):
        return _como_estava(guardado)
    if K.papo(resposta):
        r = _continuar(guardado, resposta, ctx)
        return _vai_aparecer(guardado, limpa, ctx) if texto and r["ops"] and ctx.get("do_cartao") is not True else r
    toks = V.pedacos(resposta, A.palavras_ditas(ctx))
    inteiro = K.pedido_inteiro(resposta) or bool(toks) and not texto and (toks[0].c in V.OBJETO or bool(
        V.REACAO.get(toks[0].c))) and len(n.split()) > 1
    if not inteiro and not texto and _CONVERSA.search(n) and not re.match(
                r" (quando|na hora|no momento|onde|assim que) ", n):
        return _como_estava(guardado)
    if not inteiro and not texto and toks and toks[0].c in V.ACAO and not _lugar(resposta, ctx):
        return _como_estava(guardado)                      # "tira ela", "bota": nem respondeu, nem é um pedido inteiro
    if K.pedido_inteiro(resposta) and not re.match(r"(?i)(quando|na |no |em |de |aos? |…)", dita) and any(
            V.OBJETO.get(w) in (
            "musica", "legenda", "som", "zoom", "video", "transicao", "tremor", "volume", "projeto") for w in n.split(
                        )):
        r = _inteira(resposta, ctx)                        # "volta a música" manda no vídeo: não é a resposta
        if r["tipo"] not in ("nao_sei", "nao_da") or texto:
            return r if r["tipo"] not in ("nao_sei", "nao_da") else _como_estava(guardado)
    r = _continuar(guardado, resposta, ctx)
    if K.papo(resposta) or _NAO_SABE.fullmatch(limpa.lower()):
        return r
    if texto and not any(o["op"] == "texto.inserir" for x in r["partes"] or [r] for o in x["ops"]):
        return r                                           # "legenda maior": é outro pedido
    # texto que veio falado ou do campo livre: mostra como vai aparecer. Direto só em MAIÚSCULAS ou com "escreve …"
    if texto and ctx.get("do_cartao") is not True and not all(str(o.get("texto")).isupper() for x in r["partes"] or [
                r] for o in x[
            "ops"] if o["op"] == "texto.inserir") and not re.match(r"(?i)(escrev|digit)\w* .", resposta):
        return _vai_aparecer(guardado, limpa, ctx)
    if inteiro:
        return r
    if r["tipo"] in ("nao_sei", "nao_da") or r["tipo"] == "info" and not r["botoes"]:
        return _como_estava(guardado)
    if texto:
        return r
    if any(x["ops"] or x["opcoes"] for x in r["partes"] or [r]) and _sobra(resposta, r, ctx):
        return _como_estava(guardado)
    if r["tipo"] == "completar" and not re.search(r"\d", resposta) and not _lugar(resposta, ctx) and r[
            "pergunta"] == _interpretar(dita.replace("…", "").strip(), ctx)["pergunta"]:
        return _como_estava(guardado)                      # a mesma pergunta outra vez: a resposta não serviu
    return {**r, "so_clara": True}


def _vai_aparecer(guardado: dict, texto: str, ctx: dict) -> dict:
    """O cartão com o texto do jeito que vai aparecer: nada do campo livre é escrito sem a pessoa ver."""
    r = _continuar(guardado, f'"{texto}"', ctx)
    ops = [o for x in r["partes"] or [r] for o in x["ops"]]
    escrito = next((str(o["texto"]) for o in ops if o["op"] in ("texto.inserir", "texto.mudar") and o.get("texto")), "")
    if not escrito or len(ops) != 1:
        return r if not ops else _so_propor(r, ctx)
    return {**R("confirmar", f"Vai aparecer: {_q(escrito)}. Escrevo?".replace('"', "“", 1).replace('"', "”", 1),
                ops=ops),
            "vai_aparecer": True}


def _so_propor(r: dict, ctx: dict) -> dict:
    from . import conferencia
    return {**r, "partes": [conferencia.so_cartao(x, ctx) for x in r["partes"]]} if r["partes"] else {
        **conferencia.so_cartao(r, ctx), **({"lida": r["lida"]} if "lida" in r else {})}


def _continuar(guardado: dict, resposta: str, ctx: dict) -> dict:
    incompleto, frase = {"nao_sei", "completar", "nao_achei", "nao_da", "info"}, _limpar(guardado.get("frase"))
    limpa = resposta.strip(" .!,?")
    nega = re.match(r"(?i)(?:n[aã]o|nem) (?:quero|precisa)(?: mais)?(?: de)? (.+)$", limpa)   # "não quero música"
    if not limpa.isupper() and (_DESISTE.fullmatch(limpa.lower()) or K.larga(limpa) or K.recusa(limpa)
                or K.nega_a_pergunta(limpa) or nega
                and set(V.norma_frase(
            nega.group(1))) <= set(V.norma_frase(frase)) | V.ARTIGO | V.ENCHE):
        return R("info", "Tudo bem, deixei como estava.")
    if not frase:
        return _inteira(resposta, ctx)
    antes = {**ctx, **{c: guardado[c] for c in ("agulha", "selecionado", "ultimo") if c in guardado}}
    if not limpa.isupper() and _NAO_SABE.fullmatch(limpa.lower()):          # continua esperando a mesma coisa
        return R("completar",
                 pergunta="Tudo bem, sem pressa. Quando souber, é só dizer. Se quiser desistir, diga \"deixa\".",
                 guardado={"frase": frase, **{c: antes.get(c) for c in ("agulha", "selecionado", "ultimo")}})
    riso = K.papo(resposta)
    if riso == K.RISO or riso in (K.DE_NADA, K.OI) and not re.match(r"(escreve|titulo) ", frase):
        return R("completar", pergunta=f"{riso.split('!')[0]}! Ainda falta uma coisa no pedido "
                                       f"{_q(frase.strip(' …'))}. "
                                       "Se quiser desistir, diga \"deixa\".",
                 guardado={"frase": frase, **{c: antes.get(c) for c in ("agulha", "selecionado", "ultimo")}})
    r = _aspecto(limpa, frase, antes)
    if r:
        return r
    # "aqui não, em 1:25"
    resposta = re.sub(r"(?i)^(?:n[aã]o,? )?(?:aqui|a[ií]|ali) n[aã]o[ ,.]+(?:[eé] )?", "", resposta)
    lugar = _lugar(resposta, ctx)
    if frase.endswith("eu falar …") and lugar != "aqui" and not re.search(
            r"(?i)\d|minuto|segundo|come[cç]o|fim|final", limpa):       # "Qual número?" "quarenta e cinco"
        return _inteira(frase.replace("…", f'"{limpa}"'), antes)
    if lugar:
        outra = _trocar_lugar(frase, lugar, ctx)
        if outra:                                          # "aqui" é onde o vídeo está AGORA
            return _inteira(_limpar(outra), ctx if lugar == "aqui" else antes)
    if not lugar and re.match(r"(?i)(quando|na hora|no "
                              r"momento|assim que) ", resposta):       # troca o momento, não soma
        outra = _trocar_lugar(frase, resposta, ctx)
        if outra:
            return _inteira(_limpar(outra), antes)
    if frase in ("tira de … até o fim", "tira do começo até …"):
        nua = re.sub(r"(?i)^(de |da |do |a |o |na |no |quando |onde |desde |at[eé] |parte |hora |que |eu "
                     r"(falo|falei|digo|disse) )+", "",
                     limpa)
        if nua and not re.search(r"\d", nua):
            resposta = f'quando eu falo "{nua}"' if A.ditas(ctx, nua) else limpa
    so, toks = _inteira(resposta, ctx), V.pedacos(resposta, A.palavras_ditas(ctx))
    de_texto = bool(re.match(r"(escreve|titulo) ", frase))
    p, g = Pedido(*_ler(resposta, ctx), ctx, resposta), Pedido(*_ler(frase, ctx), ctx, frase)
    # resposta que já é um pedido inteiro vale sozinha; mas "VOLTA SEMPRE" pode ser só o texto pedido, e um pedido sem
    # momento é a continuação de "quando eu falar X"
    inteiro = bool(toks) and toks[0].c in V.ACAO and (
        not de_texto or Separador(toks, A.ler(toks, ctx)).forte(0)) and (p.tem_quando or not g.tem_quando or p.tira)
    # "corta" >> "legenda amarela": fala de outra coisa, do seu jeito; não é o que faltava
    outra_coisa = p.fortes() - g.fortes() - {"video", "corte", "numero", "hora", "dinheiro", "cor", "fundo"}
    inteiro = inteiro or bool(outra_coisa and not de_texto and (p.cor() or _tamanho(p)) and (
        not g.tira or re.match(r"(?i)cort", frase)) and (p.tem_quando or not g.tem_quando))
    if inteiro and so["tipo"] not in incompleto:
        if de_texto and any(_apaga_algo(o) for o in so["ops"]):
            so["tipo"], so["resumo"] = "confirmar", _virar_pergunta(so["resumo"])
        return so
    if de_texto and toks and (toks[0].c in V.ACAO or toks[0].c == "nao") and not any(t.k == "aspas" for t in toks):
        resposta = f'"{resposta}"'                         # o texto que a pessoa ditou não é comando
    # "pare o vídeo ali e diga aqui": quem aponta agora vale agora; senão vale o que estava apontado no pedido
    if not re.search(r"(?i)\b(aqui|agora|isso|ess[ae]|est[ae]|ness[ae]|nest[ae])\b", resposta):
        ctx = antes
    r = _inteira(_limpar(frase.replace("…", f" {resposta} ", 1) if "…" in frase else f"{frase} {resposta}"), ctx)
    sobrou = re.match(r"Entendi: (.+)\. Não entendi .+ Faço só isso\?$", r["resumo"])
    if lugar and sobrou and not any(_apaga_algo(o) for o in r["ops"]):     # a pergunta já tinha dito o que não entendeu
        r["tipo"], r["resumo"] = "aplicado", sobrou.group(1) + "."
    vale = p.acoes or p.reacao or p.grito or p.fortes() - {"video"}
    sozinha = so["tipo"] not in incompleto and vale and (r["tipo"] in incompleto or r["ops"] == so["ops"]) and not (
        r["tipo"] == so["tipo"] == "escolher" and g.tem_quando and not p.tem_quando)      # "risada": no 1:00 do pedido
    return so if sozinha else r


def _inteira(frase: str, ctx: dict) -> dict:
    return {**_interpretar(frase, ctx), "lida": frase}


def _conferir(frase: str, r: dict, ctx: dict) -> dict:
    """Um segundo leitor, que não conhece as regras daqui, confere se a resposta faz mesmo o que a frase diz."""
    try:
        from . import conferencia
        return conferencia.conferir(frase, r, ctx) or r
    except Exception:  # noqa: BLE001  (sem o conferente, vale a leitura normal)
        return r


def completar(guardado: dict, texto: str, ctx: dict) -> dict:
    """Junta a resposta da pessoa ao pedido que ficou pela metade. Se ela já é um pedido inteiro, vale sozinha."""
    return interpretar(texto, {**(ctx if isinstance(ctx, dict) else {}), "guardado": guardado})


def _sem_grito(frase: str, ctx: dict) -> str:
    """A frase TODA em maiúsculas lida como em minúsculas. O nome de um texto que existe fica como está."""
    if re.search(r"[a-zà-ÿ]", frase) or not re.search(r"[A-ZÀ-Ý]{2}", frase):
        return frase
    aspas = re.split(r"([\"“].*?[\"”])", frase)
    baixa = "".join(x if k % 2 else x.lower() for k, x in enumerate(aspas))
    nomes = sorted((str(x["texto"]) for x in ctx["projeto"].get("itens") or [] if x.get("tipo") == "texto" and x.get(
                "texto")),
                   key=len, reverse=True)
    for nome in nomes:
        m = re.search(r"(?<![\w\"])" + re.escape(nome.lower()) + r"(?![\w\"])", baixa)
        antes = V.norma_frase(baixa[:m.start()])[-1:] if m else []
        if m and V.norma(nome) in ("antes", "depois") and re.match(r" d[aeo]", baixa[m.end():]):
            continue                                       # "ANTES DO FIM" é lugar
        if m and (antes and antes[0] in V.ACAO and V.ACAO[antes[0]] != "escrever" or antes and antes[0] in ("o", "a",
                "do", "no", "texto", "titulo",
                "troca", "muda", "tira", "apaga") or len(
                nome.split()) > 1 or baixa.strip() == nome.lower()):
            baixa = baixa[:m.start()] + nome + baixa[m.end():]
    return baixa


def _com_grito(r: dict) -> dict:
    """O texto a escrever volta para as maiúsculas em que a pessoa digitou."""
    for x in [r, *r["partes"]]:
        for y in [x, *x["opcoes"]]:
            for o in y.get("ops") or []:
                t = o.get("texto") if o["op"] in ("texto.inserir", "texto.mudar") else None
                if t:
                    o["texto"] = t.upper()
                    for c in ("resumo", "pergunta", "rotulo"):
                        if y.get(c):
                            y[c] = y[c].replace(f'"{t}"', f'"{t.upper()}"').replace(f"“{t}”", f"“{t.upper()}”")
    return r


def interpretar(frase: str, ctx: dict) -> dict:
    """Entende um pedido do chat. Sempre responde: nunca quebra, nunca finge que fez. MAIÚSCULAS só ditam texto quando o
    resto da frase está em minúsculas, ou quando respondem "O que eu escrevo?"."""
    guardado = ctx.get("guardado") if isinstance(ctx, dict) else None
    texto = isinstance(frase, str) and len(frase) <= MAX_FRASE and not (isinstance(guardado, dict) and K.pede_texto(
        {"guardado": guardado}))
    baixa = _sem_grito(frase, A.limpo(ctx)) if texto else frase
    r = _interpretar_tudo(baixa, ctx)
    nova = r.pop("ordem_nova", False)
    if (nova or not isinstance(guardado, dict)) and isinstance(baixa, str) and isinstance(ctx, dict):
        r = _toda_palavra(baixa if nova is False else _sem_grito(baixa, A.limpo(ctx)), r, ctx)
    if isinstance(ctx, dict) and ctx.get("confirma_sempre") is True:
        # digitado no próprio cartão
        campo = isinstance(guardado, dict) and ctx.get("do_cartao") is True and not nova
        r = _sempre_pergunta(r, A.limpo(ctx), campo, isinstance(guardado, dict) and not nova and K.pede_texto(
            {"guardado": guardado}))
    if isinstance(baixa, str) and isinstance(ctx, dict) and not isinstance(guardado, dict) and re.match(
            r"(?i)(sim|pode|isso|ok|beleza)[, ]+e (?=\w)", baixa) and any(x["ops"] or x["opcoes"] for x in r[
                        "partes"] or [r]):
        r = _so_o_que_vale(_botoes(baixa, _so_propor(r, A.limpo(ctx)), A.limpo(ctx)), A.limpo(ctx))
        folha = next(x for x in r["partes"] or [r] if x["ops"] or x["opcoes"])
        c = "pergunta" if folha["pergunta"] else "resumo"
        folha[c] = "Deixei o anterior sem fazer. " + folha[c]
    return _com_grito(r) if baixa != frase else r


def _sempre_pergunta(r: dict, ctx: dict, resposta: bool, ditado: bool = False) -> dict:
    """Modo "sempre perguntar antes": nada que muda o vídeo sai direto. Só o campo do próprio cartão dispensa."""
    from . import conferencia

    def cada(x):
        if ditado and x["tipo"] in ("aplicado", "confirmar") and len(x["ops"]) == 1 and x["ops"][0][
                "op"] == "texto.inserir" and (
                not resposta or x["tipo"] == "confirmar"):
            t = conferencia.dizer_tudo(x["ops"], ctx).replace("escrever ", "", 1)
            return {**x, "tipo": "confirmar", "resumo": f"Vai aparecer: {t}. Escrevo?", "botoes": [
                _bt("aplicar", "Escrever"), _bt("nao", "Deixa pra lá")]}
        return x if resposta and x["tipo"] == "aplicado" else conferencia.cartao_inteiro(x, ctx)
    if not r["partes"]:
        return cada(r)
    fora = {**r, "partes": [cada(x) for x in r["partes"]]}
    return _contar(fora) if r["resumo"].startswith("São ") else fora


def _toda_palavra(frase: str, r: dict, ctx: dict) -> dict:
    """Só sai direto se toda palavra de conteúdo foi usada; senão, cartão que diz qual ficou de fora."""
    from . import conferencia
    try:
        ctx = A.limpo(ctx)
        antes = r
        if not hasattr(conferencia, "cobertura"):
            return r
        if _ENTRE_VIDEOS.search(frase) and not re.search(r"(?i)transi[cç]|flash|fade|escurec", frase):
            r = {**r, "partes": [conferencia.so_cartao(x, ctx) for x in r["partes"]]} if r[
                "partes"] else conferencia.so_cartao(r, ctx)      # "entre o vídeo 1 e o 2": cai na emenda, com cartão
        r = conferencia.cobertura(_em_vez_de(_sem_abertura(_corrigida(_limpar(frase))), ctx), r, ctx)
        return r if r is antes else _so_o_que_vale(_botoes(frase, r, ctx), ctx)
    except Exception:  # noqa: BLE001  (na dúvida, cartão)
        return {**r, "partes": [conferencia.so_cartao(x, ctx) for x in r["partes"]]} if r[
            "partes"] else conferencia.so_cartao(r, ctx)


def _interpretar_tudo(frase: str, ctx: dict) -> dict:
    guardado = ctx.get("guardado") if isinstance(ctx, dict) else None
    ctx = A.limpo(ctx)
    if len(str(frase or "")) > MAX_FRASE:
        return _nao_sei(ctx, "", "Esse pedido ficou comprido demais. Mande uma coisa de cada vez. Por exemplo:")
    frase = _limpar(frase)
    if not isinstance(guardado, dict) and re.match(r"(?i)(ah,? |n[aã]o,? )?(esquece|deixa( isso| pra l[aá]|,))", frase):
        frase = K.ordem_depois(frase) or frase             # "esquece isso e bota um zoom em 1:20": só o pedido novo
    ctx = {k: v for k, v in ctx.items() if k != "guardado"}
    alvo = _ultimo_alvo(ctx)
    # "ele" é o do último pedido, não o que a tela lembrava
    if alvo and alvo[0] == "item" and A.item(ctx, alvo[1]):
        ctx["ultimo"] = alvo[1]
        if not re.search(r"(?i)\b(iss?o|ess[ea]|est[ea]|dess[ea]|ness[ea])\b", frase):
            ctx["selecionado"] = None
    try:
        if not re.search(r"\w", frase) and not any(c in V.EMOJI_NOME for c in frase):
            return _nao_sei(ctx)
        frase = _corrigida(frase)
        frase = V.ordinais_juntos(frase)
        if not isinstance(guardado, dict):
            r = _todos_menos(frase, ctx) or _poe_de_volta(frase, ctx)
            if r:
                return _so_o_que_vale(r, ctx)
            frase = _reclama_do_lugar(_ate_o_fim_deste(_em_vez_de(frase, ctx), ctx), ctx)
            r = _nome_igual_a_palavra(frase, ctx) or _no_texto(frase, ctx) or _muda_texto(frase,
                        ctx) or _alguns_itens(frase, ctx)
            if r:
                r.pop("conferido", None)
                return _so_o_que_vale(_diz_onde(_botoes(frase, r, ctx), ctx), ctx)
            frase = _ditado_entre_aspas(frase)
            frase, falta = _entre_videos(_ajuste_do_mesmo(_sem_abertura(frase)), ctx)
            if falta:
                return _botoes(frase, _guardar(R("completar", pergunta=falta, guardado=f"{frase} …"), frase, ctx), ctx)
        if isinstance(guardado, dict):
            r = _pedido_no_meio(guardado, frase, ctx)
            if r and r.get("ordem_nova"):
                return r
            if r and not r.get("vai_aparecer"):
                r.pop("lida", None)
                return _so_o_que_vale(_botoes(frase, r, ctx), ctx)
        r = _varios_de_uma_vez(frase, ctx) if not isinstance(guardado, dict) else r if r and r.get(
                "vai_aparecer") else None
        if r and not r.get("vai_aparecer"):
            return _so_o_que_vale(r, ctx)
        r = r or _resposta_aberta(guardado, frase, ctx) if isinstance(guardado, dict) else _interpretar(frase, ctx)
        if r["tipo"] == "confirmar" and r["resumo"].startswith("A música volta") and r.pop("conferido", None):
            return _botoes(frase, r, ctx)
        if r.pop("vai_aparecer", None):
            return {**r, "ir_para": r["ir_para"] or _onde_mexe(r["ops"], ctx), "botoes": [
                _bt("aplicar", "Escrever"), _bt("nao", "Deixa pra lá")]}
        if r.pop("conferido", None) and re.search(_NESIMA, _qual_video(frase, ctx)[0]):
            return _so_o_que_vale(_botoes(frase, r, ctx), ctx)
        clara, _c = r.pop("so_clara", False), r.pop("conferido", None)
        # com pergunta aberta, veio um pedido inteiro novo
        nova = isinstance(guardado, dict) and V.norma_sp(r.get("lida") or "-") == V.norma_sp(frase)
        cada = [x.get("frase") for x in r["partes"]]
        antes = r["tipo"]
        r = _com_caminhos(frase, r, ctx)
        dita = r.pop("lida", frase)
        lida = _de_outro_jeito(dita, ctx)
        r = _freio(dita, _apagar_junto(frase, _conferir(lida, r, ctx), ctx), ctx)
        if _familia(ctx)[0] == "corte" and re.search(r"(?i)\b[dn]?el[ea]\b", frase):
            # logo depois de cortar ou mudar a ordem, "ele" vai com cartão
            r = _so_propor(r, ctx)
        if _ORDINAL.search(frase) and A.ordem_dos_videos(ctx["projeto"]) != [v["id"] for v in ctx["projeto"].get(
                "videos") or []]:
            # a ordem mudou: "o segundo" pode ser o de antes ou o de agora
            r = _so_propor(r, ctx)
        if re.match(r"Tirar a música do vídeo \d", r["resumo"]):    # já se viu que ela só toca ali
            r["resumo"] = re.sub(r"[.?] Isso vale para todos os vídeos.*$", "?", r["resumo"])
        r = _so_na_coisa(dita, _ninguem_sabe(dita, lida, r, ctx), ctx)
        r = _so_na_coisa(frase, r, ctx) if isinstance(guardado, dict) else r
        if clara and antes == "aplicado" and r["tipo"] == "confirmar" and re.search(r"Não (entendi|ouvi|sei se é)", r[
                "resumo"]):
            return _como_estava(guardado)                  # sobrou palavra sem explicação: não respondeu com clareza
        if isinstance(guardado, dict) and K.tem_recusa(frase):   # freio na saída: recusa não apaga nada direto
            from . import conferencia
            r = {**r, "partes": [conferencia.so_cartao(x, ctx, True) for x in r["partes"]]} if r[
                "partes"] else conferencia.so_cartao(r, ctx, True)
        r = _botoes(frase, _agora(frase, _com_caminhos(lida, r, ctx, "sem_lugar")), ctx)
        r = r if isinstance(guardado, dict) else _so_perguntou(frase, r)
        r = r if isinstance(guardado, dict) else _nada_do_excluido(frase, _diz_o_que_faltou(frase, r, ctx), ctx)
        if len(cada) == len(r["partes"]):                  # cada parte leva só a frase dela
            for x, f in zip(r["partes"], cada):
                x["frase"] = f or frase
        return {**_so_o_que_vale(_diz_onde(_pergunta_se_desfaz(r, ctx), ctx), ctx), **({"ordem_nova": True}
                if nova else {})}
    except Exception:  # noqa: BLE001  (o chat nunca cai; os testes chamam `_interpretar` direto e veem o erro)
        return _nao_sei(ctx, frase)
