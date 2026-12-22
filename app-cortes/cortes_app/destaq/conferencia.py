"""Conferência de volta do chat: um segundo leitor, que não sabe como o intérprete chegou à resposta.

Ele parte do contrário: olha o que as operações FAZEM e risca da frase cada palavra que isso explica. O que sobra
(um verbo, uma coisa, uma cor, um momento, um pedaço do texto) é dúvida, e resposta com dúvida vira pergunta.
`conferir` nunca cria nem muda operação e nunca transforma pergunta em ação. Python puro, sem rede."""
from __future__ import annotations

import bisect
import re

from . import ancoras as A
from . import ops as O
from . import vocabulario as V

BOTOES = [{"id": "aplicar", "rotulo": "Aplicar"}, {"id": "nao", "rotulo": "Não era isso"}]
_VAZIA = {"tipo": "", "resumo": "", "ops": [], "ir_para": None, "opcoes": [], "todas": False, "pergunta": "",
          "guardado": None, "botoes": [], "regra": None, "partes": []}

# ------------------------------------------------------------------ palavras que não pedem nada
_ENFEITE = set("""
bonito bonita bonitinho bacana lindo linda show perfeito perfeita incrivel demais otimo otima melhor melhora melhorar
feio feia horrivel ruim chato chata engracado engracada divertido emocionante dramatico impacto estranho esquisito
fofo caprichado capricha caprichada certinho certinha direito direitinho diferente especial profissional chique
gostoso irado brabo favor gentileza obrigado obrigada meu mano mana galera pessoal povo cara veio velho irmao querido
querida filho isso isto disso disto nisso essa esse este esta dessa desse desta deste nessa nesse nesta neste aquela
aquele aquilo daquela daquele naquela naquele outro outra outros outras mesma mesmo proprio propria seu sua seus suas
teu tua nosso nossa dele dela deles delas aqui agora ali la ca daqui dai dali hoje ontem depois antes entao assim tipo
ja ainda sempre nunca logo rapidinho apenas somente tambem alem tanto tanta tao muito muita bem bastante pouco
pouquinho super mega meio quase mais menos so bocado tiquinho sei ne hein viu ver veja olha olhe escuta seguinte ideia
vontade jeito coisa coisas negocio treco parada lance detalhe video videos tela imagem cena cenas parte partes pedaco
trecho momento hora instante ponto vez vezes edicao projeto corte cortes filme que quem qual onde como quando enquanto
porque pois senao embora entretanto porem se caso nem nao sim ou e a o as os ao aos de do da dos das em no na nos nas
num numa por pelo pela pra para pro pras pros com sem sobre ate entre desde durante eu tu voce ele ela eles elas gente
alguem ninguem mim comigo contigo lhe te ta tava estava estao to estou ser eh era eram foi foram sao sou seja fosse
ficou ficar ficando fica fique ficaram parece parecendo ir vai vou vamos vem vir ia indo tem tinha ter tenho temos
haver ha houve pode podia poderia posso dar deu dah consegue conseguir quer quero queria queremos gostaria gostei
curti amei adorei acho achei acha achar preciso precisa precisava deve devia deveria tenta tentar tente ouvir escutar
enxergar ler assistir aparecer aparece aparecendo mexe mexer saber sabe entender entende acontece comeca comecar todo
toda todos todas tudo inteiro inteira cada algum alguma alguns algumas um uma uns umas ambos ambas segundo segundos
segundinho minuto minutos tempo duracao lado lugar posicao tamanho estilo cor cores efeito tom fonte volume escrito
escrita dizendo falando chamado chamada escrevendo nova novo novamente denovo volta normal normais padrao comum certo
certa errado errada nada podem devem conseguindo fico tras atras frente for esqueceu esqueci faltou faltando talo
maximo minimo exagerado exagerada rapidao durar dure dura rindo gritando torcendo porfavor pfv beleza blz valeu
tranquilo fechado partiu top quieto quieta parado ruido atrapalhando tampando ligado ligada fazendo passando rolando
tocando tarde cedo tchau oi ola opa bom boa dia noite camera total direto junto jeitinho
""".split()) | V.ENCHE | V.ARTIGO | V.PRONOME | V.POUCO | V.MUITO
_NUMERO = {w: n for n, l in enumerate("zero;um uma;dois duas;tres;quatro;cinco;seis;sete;oito;nove;dez;onze;doze"
                                       .split(";"))
           for w in l.split()} | {"vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "cem": 100, "dobro": 2}
_ENFEITE |= {"cento", "combina", "combinam", "comigo", "debaixo", "consigo", "prefiro", "enxergo"}
_MOTIVO = {"porque", "pois", "senao"}
_SEGUE_QUE = set("ta tava esta estava ficou fica eh era e foi nao o a os as eu ele ela eles meu minha ninguem "
                 "quase parece tem tinha atrapalha tampa vai ja so todo cobre incomoda".split())
_GENERICOS = {"por", "deixar", "ver", "manter", "mostrar", "destacar"}

# o que cada verbo aceita como feito
_ACEITA = {
    "por": "poe muda volta copia move mais menos cor pos mantem", "escrever": "texto troca",
    "tirar": "tira corta muta esconde", "cortar": "corta divide tira", "riscar": "corta tira",
    "deixar": "poe muda volta mantem mais menos cor pos move troca texto acelera lenta repete",
    "corrigir": "troca muda texto", "aumentar": "mais menos dura acelera", "diminuir": "menos mais dura lenta",
    "devolver": "volta mantem muda mais menos move repete", "acelerar": "acelera", "lento": "lenta", "congelar": "para",
    "tremer": "treme", "aproximar": "zoom rosto", "repetir": "repete copia poe", "copiar": "copia repete",
    "mutar": "muta tira", "borrar": "borra esconde", "mostrar": "poe volta", "dividir": "divide corta",
    "mover": "move pos dura", "destacar": "cor zoom poe muda", "manter": "mantem poe dura muda",
        "centralizar": "pos rosto"}
_PROPRIOS = {"tremer": "treme", "aproximar": "zoom", "escrever": "texto", "cortar": "corta", "acelerar": "acelera",
             "lento": "lenta", "congelar": "para", "repetir": "repete", "mutar": "muta", "dividir": "divide",
             "riscar": "corta", "copiar": "copia", "corrigir": "troca", "borrar": "borra"}
_COISAS_DO_EFEITO = {"zoom": "zoom rosto", "tremor": "tremor", "congelar": "congelar pausa",
    "velocidade": "velocidade lento",
                     "replay": "replay lento", "transicao": "transicao", "raiva": "raiva", "continua": "texto meme"}
_FEITO_DO_EFEITO = {"zoom": "zoom", "tremor": "treme", "congelar": "para", "replay": "repete", "raiva": "",
    "transicao": "",
                    "continua": "texto"}
_COISAS_DA_REGRA = {"dinheiro": "dinheiro numero", "hora": "hora numero", "numeros": "numero dinheiro hora",
    "fundo": "fundo",
                    "cor_destaque": "palavra", "palavras_por_vez": "palavra"}
_NIVEL = {"baixo": 0, "medio": 1, "alto": 2}
_FORCA = {"suave": 0, "leve": 0, "media": 1, "forte": 2}
_ALTURA = {"alta": 2, "media": 1, "baixa": 0}
_APAGA = {"item.apagar", "trecho.cortar", "fala.riscar", "musica.apagar", "desfoque.apagar", "regra.apagar"}
_CENA = {"efeito.inserir", "trecho.cortar", "volume.definir", "legenda.esconder", "trecho.dividir", "trecho.copiar",
    "pausa.mudar"}


def _n(v, senao=0.0) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else senao


def _sinal(a, b) -> int:
    return (a > b + 1e-6) - (a < b - 1e-6)


def _hora(s) -> str:
    """Segundo cheio para baixo, como o resto do chat ("4:45", nunca "4:46" aos 285,9 s)."""
    return O.relogio(int(_n(s) + 0.001))


def _palavras(*textos) -> set:
    return {w for t in textos for w in V.norma_frase(re.sub(r"[_\-/.,;:!?]", " ", str(t or ""))) if w}


# ------------------------------------------------------------------ o que uma operação faz
class Feito:
    """Uma operação lida pelo efeito: verbos que a pedem, coisas que ela toca, para que lado muda, onde e em que cor."""

    def __init__(self, op: dict, ctx: dict):
        self.op, self.nome, p = op, str(op.get("op") or ""), ctx["projeto"]
        self.item = O.item(p, op.get("id")) or next(
            (m for k in ("musicas", "riscos") for m in p.get(k) or [] if m.get("id") == op.get("id")), None)
        fam, _, acao = self.nome.partition(".")
        self.apaga = self.nome in _APAGA or self.nome == "item.ligar" and not op.get("ligado") or (
            op.get("chave") == "legenda.ligada" and op.get("valor") is False)
        self.faz, self.lado, self.numeros = set(), {}, set()
        self.anda = 0.0
        valor = op.get("valor")
        it = self.item or {}
        base = {**it, **op}
        tipo = base.get("tipo") if fam in ("efeito", "item") else fam
        self.tipo = "musica" if fam == "musica" or it.get("faixa") and "tipo" not in it else tipo or fam
        self.coisas = {"video"}
        self.palavras = _palavras(it.get("texto"), it.get("nome"), it.get("ref"), op.get("nome"), op.get("ref"),
            op.get("de"),
                                  op.get("texto"), *(op.get(k) for k in ("estilo", "jeito", "modo", "tipo", "formato")))
        if self.tipo == "texto":
            self.coisas |= {"texto", "titulo", "letra", "palavra", "arroba", "frase"}
        elif self.tipo == "midia":
            som = base.get("midia") == "som"
            self.coisas |= {"som", "meme", "fundo", "volume"} if som else {"imagem", "emoji", "meme", "som", "volume"}
        elif self.tipo == "musica":
            self.coisas |= {"musica", "som", "volume", "fundo"}
        elif self.tipo in O.EFEITOS:
            self.coisas |= set(_COISAS_DO_EFEITO[self.tipo].split()) | {"imagem"}
        if self.tipo in O.EFEITOS or self.tipo == "midia":
            self.coisas.add("efeito")
        getattr(self, "_" + fam, lambda *a: None)(op, it, acao, p)
        if acao in ("inserir", "mudar", "definir"):
            self.faz |= {"poe" if acao != "mudar" else "muda", "muda" if acao == "definir" else ""}
        cor = [x for x in (op.get("cor"), valor.get("cor") if isinstance(valor, dict) else None,
                           valor if "cor" in str(op.get("chave")) else None) if isinstance(x, str)]
        self.cores = {c.upper() for c in cor}
        if self.cores:
            self.faz |= {"cor", "tira"} if V.CORES["branco"] in self.cores else {"cor"}      # "tira o amarelo"
            self.coisas.add("cor")
        self.lado = {k: v for k, v in self.lado.items() if v}
        self.faz |= {"mais" if v > 0 else "menos" for v in self.lado.values()}
        a, b = _n(op.get("inicio"), None), _n(op.get("fim"), None)
        self.video = op.get("video") or it.get("video")
        self.novo = acao == "inserir"
        v = O.video(p, self.video) or {}
        self.palavras |= _palavras(v.get("nome")) - {"mp4", "mov", "mkv"}
        self.todo = b is not None and a is not None and b - a >= 0.95 * _n(v.get("dur"), 1e9)     # pega o vídeo inteiro
        if self.nome == "trecho.dividir":
            a = b = _n(op.get("em"), None)
            self.video = next((t.get("video") for t in p.get("trechos") or [] if t.get("id") == op.get("trecho")), None)
        if a is None and self.nome not in ("musica.mudar",):
            a, b = _n(it.get("inicio"), None), _n(it.get("fim"), None)
        self.a, self.b = a, b if b is not None else a
        self.numeros |= {round(_n(v), 2) for v in list(op.values()) + [valor] if _n(v, None) is not None}
        if a is not None and self.b is not None:
            self.numeros |= {round(self.b - a, 1)}

    def _texto(self, op, it, acao, p):
        self.faz.add("texto")
        self._comum(op, it)

    def _comum(self, op, it):
        if "tamanho" in op:
            self.lado["tamanho"] = _sinal(_n(op["tamanho"], 100), _n(it.get("tamanho"), 100))
        pos, velha = op.get("pos"), it.get("pos") or {}
        if isinstance(pos, dict) and "larg_pct" in pos:
            self.lado["tamanho"] = _sinal(_n(pos["larg_pct"]), _n(velha.get("larg_pct"), 50))
        if isinstance(pos, dict):
            self.faz |= {"pos", "move"}
            self.lado["altura"] = _sinal(_ALTURA.get(pos.get("modo"), 1),
                _ALTURA.get(velha.get("modo"), 1)) if velha else (
                _sinal(_ALTURA.get(pos.get("modo"), 1), 1))
            if pos.get("modo") == "livre":
                self.lado["altura"] = _sinal(_n(velha.get("y_pct"), 50), _n(pos.get("y_pct"), 50))
        if "volume_db" in op or op.get("mudo"):
            v = -60 if op.get("mudo") else _n(op.get("volume_db"))
            self.lado["som"] = _sinal(v, _n(it.get("volume_db")))
            self.faz |= {"muta"} if v <= -50 else set()

    def _efeito(self, op, it, acao, p):
        if self.tipo == "velocidade":
            v = _n(op.get("velocidade"), 1)
            self.faz.add("acelera" if v > 1 else "lenta")
            self.lado["vel"] = _sinal(v, _n(it.get("velocidade"), 1))
            self.palavras |= {"aceleracao", "rapido", "voando"}
            self.faz |= {"acelera"} if self.lado["vel"] > 0 else {"lenta"} if self.lado["vel"] < 0 else set()
        elif acao == "inserir":
            self.faz.add(_FEITO_DO_EFEITO.get(self.tipo, ""))
        if op.get("intensidade") and self.tipo != "velocidade":
            self.lado["forca"] = _sinal(_FORCA.get(op["intensidade"], 1), _FORCA.get(it.get("intensidade"), 1))
        self.faz |= {"mantem"} if op.get("fica") else {"tira"} if op.get("fica") is False else set()

    def _midia(self, op, it, acao, p):
        self._comum(op, it)

    def _item(self, op, it, acao, p):
        self.faz |= {"apagar": {"tira"}, "copiar": {"copia", "poe"}, "mover": {"move", "poe", "dura", "mais", "menos"},
                     "ligar": {"volta", "poe"} if op.get("ligado") else {"tira"}}.get(acao, set())
        if acao == "apagar" and self.tipo in O.EFEITOS:    # "volta a velocidade normal", "tira a aceleração"
            self.faz.add("volta")
            self.palavras |= {"aceleracao", "tremida"}
        if acao == "mover" and it.get("video") == op.get("video"):
            self.lado["tempo"] = _sinal(_n(op.get("inicio")), _n(it.get("inicio")))
            self.anda = round(abs(_n(op.get("inicio")) - _n(it.get("inicio"))), 2)
            self.numeros.add(self.anda)
            if op.get("fim") is not None:
                velha, nova = _n(it.get("fim")) - _n(it.get("inicio")), _n(op["fim"]) - _n(op.get("inicio"))
                self.lado["dura"] = _sinal(round(nova, 1), round(velha, 1))
                self.numeros.add(round(abs(nova - velha), 1))

    def _trecho(self, op, it, acao, p):
        self.faz |= set({"cortar": "corta", "aparar": "corta", "devolver": "volta", "dividir": "divide",
            "mover": "move poe",
                         "copiar": "copia repete poe"}.get(acao, "").split())
        self.coisas |= {"corte", "imagem", "palavra", "pausa", "frase"}
        if acao == "mover":
            self.palavras |= {"celular", "gopro", "camera", "ordem", "primeiro", "ultimo"}

    def _fala(self, op, it, acao, p):
        self.faz.add("corta" if acao == "riscar" else "volta")
        self.coisas |= {"palavra", "voz", "som", "pausa", "frase"}
        self.palavras |= {"risquei", "riscado", "riscada", "riscou"}

    def _pausas(self, op, it, acao, p):
        self.faz |= {"acelerar": {"acelera"}, "cortar": {"corta", "tira"}, "manter": {"mantem", "volta", "tira"}}.get(
            op.get("jeito"), set())
        self.coisas |= {"pausa", "velocidade"}
        self.palavras |= {"voando", "quieto", "quieta", "calado", "calada", "mudo", "muda", "parado", "parada"}

    _pausa = _pausas

    def _volume(self, op, it, acao, p):
        g = _n(op.get("ganho_db"))
        velho = next((_n(x.get("ganho_db")) for x in p.get("volumes") or [] if isinstance(x, dict) and x.get(
            "video") == op.get("video") and abs(_n(x.get("inicio")) - _n(op.get("inicio"))) < 0.1), 0)
        self.lado["som"] = _sinal(g, velho if velho > -50 else 0) or _sinal(g, 0)
        self.faz |= {"muta"} if g <= -50 else {"volta", "mantem"} if g == 0 else set()
        self.coisas |= {"som", "volume", "voz", "palavrao", "palavra"}
        self.palavras |= {"mudo", "muda", "mudos"} if g <= -50 else set()

    def _musica(self, op, it, acao, p):
        self.faz |= {"apagar": {"tira"}, "inserir": {"poe"}}.get(acao, {"mantem", "dura"})
        if acao == "mudar" and ("volume" in op or "ajuste" in op):
            def nivel(o):
                return 100 * _NIVEL.get(o.get("volume"), 1) + _n(o.get("ajuste"))
            self.lado["som"] = _sinal(nivel({**it, **op}), nivel(it))
        if acao == "mudar" and ("inicio" in op or "fim" in op):
            self.faz |= {"tira", "corta", "move", "para"}

    def _legenda(self, op, it, acao, p):
        self.coisas |= {"legenda", "letra", "palavra", "frase"}
        if acao == "trocar":
            self.faz |= {"troca", "texto"}
            self.coisas |= {"texto", "dinheiro", "numero", "hora"}
        else:
            self.faz |= {"esconde", "tira"} if op.get("ligado", True) else {"volta", "poe"}

    def _regra(self, op, it, acao, p):
        ch, v = str(op.get("chave") or "")[8:], op.get("valor")
        velho = next((r.get("valor") for r in p.get("regras") or [] if r.get("chave") == op.get("chave")), None)
        self.coisas |= {"legenda", "letra"} | set(_COISAS_DA_REGRA.get(ch, "").split())
        self.palavras |= _palavras(v if isinstance(v, str) else "")
        if ch in ("tamanho", "altura") and _n(v, None) is not None:
            s = _sinal(_n(v), _n(velho, 100 if ch == "tamanho" else 68))
            self.lado[ch] = s if ch == "tamanho" else -s
            self.faz |= {"pos", "move"} if ch == "altura" else set()
        if v is False or acao == "apagar" or isinstance(v, dict) and not v.get("prefixo", True):
            self.faz.add("tira")
        if ch == "fundo" and v:
            self.palavras |= {"preto", "preta", "escuro"}
        if ch == "caixa_alta":
            self.palavras |= {"caixa", "alta", "maiuscula", "maiusculas", "maiusculo", "minuscula", "minusculas",
                "minusculo"}
        if ch in ("dinheiro", "hora", "numeros"):
            self.faz |= {"troca", "texto"}
            self.palavras |= {"r$", "algarismo", "extenso", "cifrao", "prefixo"}

    def _desfoque(self, op, it, acao, p):
        self.faz.add("borra" if acao == "inserir" else "tira")
        self.coisas |= {"borrao", "rosto", "placa", "fundo", "imagem", "dado"}

    def _placa(self, op, it, acao, p):
        self.faz |= {"volta", "tira"}
        self.coisas |= {"placa", "borrao"}

    def _enquadramento(self, op, it, acao, p):
        self.faz |= {"rosto", "pos"}
        self.coisas |= {"rosto", "imagem", "zoom", "formato", "video"}
        self.palavras |= {"enquadra", "enquadrar", "enquadre", "seguindo", "segue", "seguir", "foco"}

    def _formato(self, op, it, acao, p):
        self.coisas |= {"formato"}
        self.palavras |= {"pe", "vertical", "horizontal", "deitado", "deitada", "retrato", "paisagem"}

    def _projeto(self, op, it, acao, p):
        self.faz |= {"texto", "troca"}
        self.coisas |= {"projeto", "titulo"}
        self.palavras |= {"nome"}


# ------------------------------------------------------------------ a frase, palavra por palavra
_LIGA_NAO = (r"(nao|nunca|jamais|nem|sem)( (me|se|e|eh|era|pra|para|precisa|precisava|pode|podia|quero|queria|quer|"
             r"vai|vou|"
             r"deixa|deixe|ia|pensa|pense|em|mais|ainda|devia|deve|tem|que|de|"
             r"voce|eu|e pra|vamos|inventa|inventar|quis|mandei|pedi))* $")
_NAO_VALE_SIM = re.compile(r"(nao|nunca) (esquece|esqueca|esquecer|deixa|deixe|para|custa) (de )?$|"
                            r"(nao da|nao consigo)[^.]*$")
_EDUCADA = re.compile(r"(se|caso) (der|puder|possivel|for possivel|conseguir|tiver como|quiser)|"
                      r"(sera|sei|ve|veja|olha) (que|se) "
                      r"(voce |ce |eu |a gente )?(da|dava|pode|podia|poderia|consegue|conseguiria|tem como|rola)")
_HIPOTESE = re.compile(r"(^| )(e se|sera|talvez|quem sabe|de repente|imagina|pensando|pensei|cogitando|queria saber|"
                       r"acho que (eu )?(vou|ia)|duvida|(sei|decidi|decidir|resolvi) se|vale a pena|que tal|"
                       r"(voce|ce|vcs|tu) acha|o que acha|"
                       r"ia|quase|devo|(se|caso) (eu|a gente|ficar|nao|ele|ela|precisar|fosse|essa|esse|o|a|for)) ")
_FUTURO = re.compile(r"(^| )((depois|daqui a pouco|mais pra frente|logo mais|um dia|no futuro|qualquer dia)( \w+)? "
                     r"(eu|a gente|nois|nos|vou|vamos)|amanha|mais tarde|outra hora|outro dia|semana que vem) ")
_PERGUNTA = re.compile(r"^((mas|e|ai|entao|oi|ei|mano|cara|ah) )*(como (que |eh que )?(eu|a gente|voce|se|faz|faco|ta|"
                       r"funciona|tira|corta|bota)|por ?que|quem|quant[oa]s?|onde fica|qual|"
                       r"pra que serve|o que acontece|cade) ")
_OPINIAO = re.compile(r"(^| )((voce|ce|tu) (acha|gosta|gostou|curtiu)|o que (voce )?acha|vale a pena|"
                      r"ta (bom|boa|legal) assim|ficou (bom|boa|legal) (ne|ou nao))( |$)")
_SEM = re.compile(r"(^| )(sem|chega de|fora|nada de|nao (quero|queria|precisa|preciso)( mais)?( de)?|para com|"
                  r"dispensa|some|cancela|livra|(pode|podia|tem que|devia) sair)( |$)")


class Leitura:
    """Frase em pedaços, com o papel de cada um: texto a escrever, momento, motivo, verbo..."""

    def __init__(self, frase: str, feitos: list, ctx: dict):
        self.frase, self.ctx, self.feitos = frase, ctx, feitos
        self.t = V.pedacos(frase, A.palavras_ditas(ctx))
        self.n = len(self.t)
        self.papel = [""] * self.n
        self.textos = []                                   # (feito, texto, i, j); i None = não está na frase
        for f in feitos:
            self._achar_texto(f)
        juntos, volta, k = [], [], 0
        # o texto a escrever vira um pedaço só: não é comando nem momento
        while k < self.n:
            j = k
            while j < self.n and self.papel[j] == "texto" and (j == k or self.papel[k] == "texto"):
                j += 1
            volta.append(k)
            juntos.append(V.Tok(frase[self.t[k].ini:self.t[j - 1].fim], "", "", self.t[k].ini, self.t[j - 1].fim,
                "aspas")
                          if j > k else self.t[k])
            k = max(j, k + 1)
        volta.append(self.n)
        self.quandos = [(volta[s["i"]], volta[s["j"]], s["q"]) for s in A.ler(juntos, ctx) if not (
            self.t[volta[s["i"]]].c == "agora" and s["j"] == s["i"] + 1 and (not any(f.novo for f in feitos)
                        or _LA.search(
                " " + " ".join(V.norma_frase(frase)) + " ")))]
        for i, j, q in self.quandos:
            for k in range(i, j):
                if not self.papel[k] and not (q["tipo"] == "ponto" and q.get("fraca") and self._conhecida(k)):
                    self.papel[k] = "momento"
        self._motivos()
        if any(f.nome == "volume.definir" for f in feitos):       # "tira o som e deixa só a música": a música fica
            for k in range(self.n):
                if self.c(k) == "musica" and {"so", "deixa", "fica"} & {self.c(x) for x in range(max(0, k - 3), k)}:
                    self.papel[k] = "fica"
        for k in range(1, self.n - 2):                     # "tira a música e DEIXA A RISADA": é para não mexer nela
            x = k + 1 + (self.c(k + 1) == "so")
            if self.c(k) in ("deixa", "mantem") and self.c(x) in ("o", "a", "os", "as") and x + 1 < self.n and (
                    x + 2 >= self.n or self.t[x + 2].k == "pont" or self.c(x + 2) in ("e", "quieto", "quieta")):
                for y in range(k, x + 2):
                    self.papel[y] = self.papel[y] or "fica"
        self.verbos = [k for k in range(self.n) if not self.papel[k] and self._verbo(k)]
        self.manda = {k: self._ordem(k) for k in self.verbos}

    def c(self, k: int) -> str:
        return self.t[k].c if 0 <= k < self.n else ""

    def nomeia(self, item: dict) -> bool:
        """A frase diz alguma palavra do texto (ou do nome) desse item?"""
        ditas = {w for t in self.t for w in (_palavras(t.orig) if t.k == "aspas" else {t.c, t.n})}
        return any(len(w) > 1 and w not in V.ENCHE and w in ditas for w in _palavras(item.get("texto"),
            item.get("nome")))

    def exceto(self) -> int:
        """Onde começa o "menos o…", "mas deixa…"; o fim da frase se não tem."""
        return next((k for k in range(1, self.n - 1) if self.papel[k] == "fica" or (
            self.c(k) in ("menos", "exceto") or self.c(k) in ("fora", "tirando") and {"tudo", "todos", "todas"} & {
                t.c for t in self.t[:k]})
            and self.c(k + 1) in V.ARTIGO
                  or self.c(k) == "mas" and (self.c(k + 1) in ("deixa", "mantem") or self.c(k + 1) == "nao")), self.n)

    def poupado(self, item: dict) -> bool:
        """"apaga tudo MENOS o meta batida", "tira os textos MAS DEIXA o dia 12": esse item é para ficar."""
        def tipo(x):
            return "som" if x.get("midia") == "som" else str(x.get("tipo"))

        def nome(x):
            return _palavras(x.get("texto"), x.get("nome")) - V.ENCHE
        k = self.exceto()
        cauda = {t.n for t in self.t[k:]}
        ditos = [x for x in self.ctx["projeto"].get("itens") or [] if nome(x) and nome(x) <= cauda]
        if item in ditos or nome(item) & (cauda - {w for x in ditos for w in nome(x)}):
            return True
        # "menos o texto meta batida" poupa só ele, e a "batida" do nome não é a música
        return tipo(item) not in {tipo(x) for x in ditos} and any(
            self.coisa(x) == tipo(item) for x in range(k, self.n) if not any(self.t[x].n in nome(y) for y in ditos))

    def coisa(self, k: int) -> str:
        """Coisa que a palavra nomeia. "cara, bota…" é chamado, não rosto; "a frase X" pode ser a fala."""
        c = self.c(k)
        if c == "cara" and self.c(k - 1) not in V.ARTIGO | {"minha", "sua", "na", "da", "dele", "dela", "nossa"}:
            return ""
        return "frase" if c in ("frase", "frases") else V.OBJETO.get(c, "")

    def _verbo(self, k: int) -> bool:
        t = self.t[k]
        nome = self.c(k - 1) in ("o", "um", "do", "no", "uma", "meu") or (self.c(k - 1) == "a" and t.c in V.OBJETO)
        if t.c == "some" and self.c(k + 1) in ("rapido", "muito", "logo", "antes", "cedo"):
            return False                                   # "o texto some rápido demais" reclama do tempo na tela
        return t.k == "pal" and t.c in V.ACAO and not (nome and k) and not (
            t.c in ("fica", "ficar", "ficasse", "faz", "vira", "leva", "passa", "liga")
                and self.c(k - 1) in ("que", "me", "se"))

    def _conhecida(self, k: int) -> bool:
        return self.c(k) in V.OBJETO or self.c(k) in V.CORES

    def _achar_texto(self, f: Feito) -> None:
        campo = {"legenda.trocar": ("de", "para"), "texto.inserir": ("texto",), "texto.mudar": ("texto",),
                 "projeto.renomear": ("nome",)}.get(f.nome, ())
        for k in campo:
            alvo = V.norma(f.op.get(k) or "")
            if not alvo:
                continue
            i, j = self._casar(alvo, ultimo=k == "para" or f.nome in ("texto.mudar", "projeto.renomear"))
            if k != "de" and not any(x[1] == f.op[k] for x in self.textos):
                self.textos.append((f, str(f.op[k]), i, j))
            for x in range(i or 0, j or 0):
                self.papel[x] = "texto"

    def _casar(self, alvo: str, ultimo: bool = False) -> tuple:
        achou = []
        for i in range(self.n):
            s = ""
            for j in range(i, self.n):
                s += "" if self.t[j].k == "pont" else V.norma(self.t[j].orig)
                if s == alvo:
                    achou.append((i, j + 1))
                if len(s) >= len(alvo):
                    break
        achou = [(i, j) for i, j in achou if self.t[i].k != "pont" and "texto" not in self.papel[i:j]]
        depois = [x for x in achou if any(V.ACAO.get(self.c(k)) in ("escrever", "por") or self.c(k) in (
            "texto", "titulo", "escrito", "dizendo", "frase") for k in range(x[0]))]
        return (depois or achou or [(None, None)])[-1 if ultimo else 0]

    def _motivos(self) -> None:
        """"…que tá tampando a boca", "…pra ficar mais bonito": explica o pedido, não pede."""
        dentro = False
        for k in range(self.n):
            c = self.c(k)
            if self.t[k].k == "pont" or self.papel[k]:
                dentro = dentro and self.t[k].k != "pont"
                continue
            if dentro and (c in ("e", "ai", "entao", "depois") and self.c(k + 1) in V.ACAO or c in V.ACAO
                    and self.c(k - 1) not in
                           V.PRONOME | {"que", "nao", "pra", "ta", "vai", "a", "o", "sem", "mais"} and (
                               self.c(k + 1) in V.ARTIGO | {"isso", "ela", "ele", "essa", "esse", "um", "uma", "mais"}
                               or V.OBJETO.get(self.c(k + 1)))):
                dentro = False
            elif c in _MOTIVO or c in ("ta", "esta", "fica") and re.search(r"[aei]ndo$", self.t[k + 1].n if k
                    + 1 < self.n else "") or c == "que" and k and self.c(k + 1) in _SEGUE_QUE and self.c(k - 1) not in (
                    "o", "quero", "queria", "tem", "tudo", "sempre", "sera", "acho") or c in ("para",
                        "pra") and k and self.c(
                    k + 1) in ("ficar", "dar", "dah", "ver", "nao", "ninguem", "todo", "chamar", "combinar",
                        "mostrar", "eu", "galera", "ele"):
                dentro = True
            if dentro:
                self.papel[k] = "motivo"

    def antes(self, k: int) -> str:
        a = max([x + 1 for x in range(k) if self.t[x].k == "pont" or self.papel[x] == "texto"
            or self.c(x) == "mas"] or [0])
        return " ".join(self.t[x].n if self.t[x].c != "nao" else "nao" for x in range(a, k)) + " "

    def _ordem(self, k: int) -> str:
        """"" = é ordem; senão, por que esse verbo não autoriza nada."""
        antes, t = self.antes(k), self.t[k]
        # "bota NÃO ACREDITO": o "não" é do texto
        depois = [self.c(x) for x in range(k + 1, self.n) if self.t[x].k != "pont" and self.papel[x] != "texto"]
        if V.ACAO[t.c] == "escrever":                      # "escreve não desiste": o "não" é do texto
            depois = []
        if not _NAO_VALE_SIM.search(antes) and re.search(r"(^| )" + _LIGA_NAO, antes) or depois[:1] in (["nao"],
                ["nada"]) or (
                depois[-1:] == ["nao"] and "nao" not in depois[:-1] and " nao " not in " " + antes
                    and self.t[-1].k != "pont"
                and self.t[self.n - 2].k != "pont" and k == max(x for x in range(self.n) if self._verbo(x))):
            return "nao"
        if _PERGUNTA.match(self.antes(k)):
            return "pergunta"
        if _HIPOTESE.search(antes) and not _EDUCADA.search(antes):
            return "hipotese"
        if _FUTURO.search(antes) or t.n.endswith("o") and self.c(k - 1) == "eu":
            return "depois"
        return ""

    def mandou_tirar(self) -> bool:
        if any(V.ACAO[self.c(k)] == "devolver" for k in self.verbos) and any(t.c in ("normal", "original")
                for t in self.t) and any(
                f.nome == "item.apagar" and f.tipo in O.EFEITOS for f in self.feitos):
            return True                                    # "volta a velocidade normal"
        solto = " ".join(t.n if t.c != "nao" else "nao" for k, t in enumerate(self.t) if self.papel[k] != "texto")
        return any(not self.manda[k] and V.ACAO[self.c(k)] in ("tirar", "cortar", "riscar", "mutar", "borrar",
            "desfazer")
                   for k in self.verbos) or bool(_SEM.search(solto))

    def aspas_de(self, ks: list) -> str:
        return self.frase[self.t[ks[0]].ini:self.t[ks[-1]].fim]


# ------------------------------------------------------------------ as dúvidas
_ADJ = {"tamanho": (set(V.MAIOR) | {w for w, v in V.GRANDE.items() if v > 100} | {"gigantesco", "gigantesca"},
                    set(V.MENOR) | {w for w, v in V.GRANDE.items() if v < 100}
                        | {"minuscula", "minusculo", "miudo", "miuda"}),
        "dura": ({"longo", "longa", "longos", "longas", "comprido", "comprida", "demorado", "demorada"},
                 {"curto", "curta", "curtos", "curtas", "rapido", "rapida"}),
        "forca": (V.FORTE, V.LEVE), "vel": ({"rapido", "rapida", "acelerado", "acelerada", "rapidao"},
                                            {"devagar", "lento", "lenta", "devagarzinho"}),
        "altura": ({"cima", "alto", "alta", "topo"}, {"baixo", "embaixo", "baixa", "rodape"}),
        "tempo": ({"tarde", "depois"}, {"cedo", "antes"}),
        "som": ({"alto", "alta", "altissimo", "altissima", "estourando", "estourado", "estourada", "altao"},
                {"baixo", "baixa", "baixinho", "baixinha", "baixissimo", "baixissima"})}
_JEITO = {w: p for p, (m, n) in _ADJ.items() for w in m | n}
_LUGAR = {"canto", "cantinho", "esquerda", "direita", "direito", "esquerdo", "cima", "embaixo", "topo", "rodape",
    "centro", "lateral"}
_TA = {"ta", "esta", "tava", "estava", "ficou", "fica", "ficando", "achei", "parece", "eh", "era", "tao", "estao"}
_ENTRE = V.MUITO | V.POUCO | {"tao", "meio", "mais", "um", "de", "exagerado", "exagerada", "absurdo", "ainda", "la",
    "pra", "em",
                              "estourando", "horrivel", "ruim", "feio", "feia", "estranho", "estranha", "pessimo",
                                  "pessima"}


def _sentidos(le: Leitura, f: Feito, prop: str) -> set:
    """Para que lado a frase quer levar `prop` (+1, -1), contando que reclamação pede o contrário."""
    out = set()
    sobe, desce = _ADJ[prop]
    tem_ordem = any(not m for m in le.manda.values())
    for k, t in enumerate(le.t):
        if le.papel[k] in ("texto", "momento"):
            continue
        s = 1 if t.c in sobe or t.n in sobe else -1 if t.c in desce or t.n in desce else 0
        if s and t.c not in V.MAIOR | V.MENOR:
            j = k - 1
            while j >= 0 and le.c(j) in _ENTRE:
                j -= 1
            reclama = le.c(j) in _TA or le.c(k + 1) == "demais" or any(le.c(x) in _TA for x in range(j + 1, k)) or (
                not tem_ordem and le.c(k - 1) in ("muito", "muita"))
            s = -s if reclama or le.c(k - 1) == "menos" else s
        if not s and le.c(k) in V.ACAO and not le.manda.get(k, "x"):
            v = V.ACAO[le.c(k)]
            s = {"aumentar": 1, "acelerar": 1 if prop == "vel" else 0, "lento": -1 if prop == "vel" else 0,
                "diminuir": -1}.get(v, 0)
            if prop == "tempo":
                s = -1 if t.c[:5] == "adian" else 1 if t.c[:5] == "atras" else 0
        if not s and t.n in ("exagerado", "exagerada", "exagerou"):
            s = -1
        if s:
            out.add(s)
    solto = " ".join(t.c for t in le.t)
    if prop == "dura" and re.search(r"(^| )mais (\w+ )?segundos?( |$)", solto):
        out = {1}                                          # "por mais 2 segundos"
    if prop == "som" and re.search(r"nao (da pra|consigo|to conseguindo|dah pra|pode)( \w+)? (ouvir|escutar)|"
                                   r"quase nao \w+( pra)? (ouve|escuta|ouvir|escutar)|nao (se )?(ouve|escuta)", solto):
        out.add(1)
    return out


def _final(ctx, v, s):
    f = A.para_final(ctx, v, s) if v else None
    return f if f is not None else A.para_final(ctx, v, s - 0.05) if v and s else None


def _dito_perto(ctx, f: Feito, palavras: set, folga: float, justo: float = 0.5, lado: str = "a") -> bool:
    """As palavras do momento aparecem na fala, perto de onde a operação caiu?"""
    ws = ((ctx.get("falas") or {}).get(f.video) or {}).get("palavras") or []
    de = f.b if lado == "b" else f.a
    if not ws or de is None or not palavras:
        return False
    ate = f.b if f.b and f.nome in ("trecho.cortar", "legenda.esconder", "volume.definir", "musica.mudar") else de
    a = bisect.bisect_left(ws, type(ws[0])([min(de, ate) - folga]))
    b = bisect.bisect_left(ws, type(ws[0])([ate + folga]))
    ditas = {V.norma(w[2]) for w in ws[a:b]}
    raiz = {w[:4] for w in ditas if len(w) > 3}
    acha = sum(w in ditas or len(w) > 3 and w[:4] in raiz for w in palavras)
    return acha >= max(1, justo * len(palavras))


def _no_ponto(ctx, le, f: Feito, a: dict, lado: str = "a", folga: float = 1.6) -> bool:
    em, s = a.get("em"), getattr(f, lado)
    if em in ("fala", "cena"):
        w = {x for x in _palavras(a.get("texto")) if x not in V.ENCHE | V.PRONOME | V.FALAR}
        return _dito_perto(ctx, f, w or _palavras(a.get("texto")), 3.0 + folga - 1.6, 0.7 if em == "fala" else 0.5,
            lado)
    if s is None or not f.video:
        return False
    x = _final(ctx, f.video, s)
    if em == "origem":
        return f.video == a.get("video") and abs(s - _n(a.get("s"))) <= folga + 3
    if x is None:
        return False
    if em == "agulha" and abs(x - _n((ctx.get("agulha") or {}).get("final"))) > folga and not _n(a.get("mais")):
        ag = ctx.get("agulha") or {}
        return f.video == ag.get("video") and f.a - 0.5 <= _n(ag.get("s")) <= f.b + 0.5
    total = A.total(ctx)
    alvo = {"inicio": 0.0, "fim": total, "agulha": _n((ctx.get("agulha") or {}).get("final"))}.get(em,
        _n(a.get("t"))) + _n(a.get("mais"))
    if em in ("inicio", "fim") and f.item and not f.novo and "move" not in f.faz:
        folga = 30.0                                       # "tira o texto do começo": o que está perto do começo
    return abs(x - alvo) <= (6.0 if em == "fim" and (f.novo or {"move", "copia"} & f.faz) and not a.get("mais")
        else folga)


def _momentos(le: Leitura, ctx: dict) -> list:
    """Cada "quando" da frase tem de ter uma operação lá."""
    out, bateu, atendidos = [], False, set()
    postos = [f for f in le.feitos if f.a is not None]
    pontos = [(i, j, q) for i, j, q in le.quandos if q["tipo"] in ("ponto", "faixa") and le.papel[i] != "motivo"]
    for i, j, q in pontos:
        dito, fraca = le.aspas_de(list(range(i, j))), q.get("fraca")
        if q["tipo"] == "faixa":
            de, ate = q["de"], q.get("ate")
            if q.get("aberta") and le.c(i) == "ate" and any("dura" in f.lado and _no_ponto(ctx, le, f, ate, "b")
                    for f in postos):
                bateu = True                               # "deixa o texto até o fim"
                continue
            # "muta a música de 1:00 a 2:00": acaba aqui, recomeça ali
            if any(f.tipo == "musica" for f in le.feitos):
                ok = any(_no_ponto(ctx, le, f, x, y) for f in le.feitos if f.video for x in (de, ate) if x
                    for y in "ab")
                if ok:
                    bateu = True
                    continue
            ok = any(_no_ponto(ctx, le, f, de) and (not ate or _no_ponto(ctx, le, f, ate, "b")) for f in postos) or (
                any(_no_ponto(ctx, le, f, de) for f in postos) and any(ate and _no_ponto(ctx, le, f, ate, "b")
                    for f in postos))
            if not ok and ate and any(f.nome == "trecho.cortar"
                    for f in postos):     # "deixa só de 2:00 a 3:00": sai o resto
                ok = any(_no_ponto(ctx, le, f, de, "b") for f in postos) or any(_no_ponto(ctx, le, f, ate)
                    for f in postos)
                ok = ok and any(t.c in ("so", "somente", "apenas") for t in le.t)
            ok = ok or any(v["tipo"] == "video" and f.video == v["video"] for _i, _j, v in le.quandos for f in postos)
            if not ok:                                     # (acima: "os 10 primeiros segundos do vídeo 2")
                out.append(("momento", f"Não tenho certeza de que é bem {_onde(dito)}", None, "faixa"))
            bateu = bateu or ok
            atendidos |= {id(f) for f in postos if ok and (_no_ponto(ctx, le, f, de) or ate
                and _no_ponto(ctx, le, f, ate, "b"))}
            continue
        a, soma = q["ancora"], _n(q.get("desloca"))
        if a.get("em") in ("fala", "cena"):
            w = _palavras(a.get("texto"))
            uteis = {x for x in w if x not in _ENFEITE | V.FALAR}
            geral = all(f.nome == "regra.definir" for f in le.feitos)
            if not w or "final" in w and le.c(i - 1) == "video" or uteis and all(_explica(le, x) for x in uteis) or (
                    not uteis and (geral or a["em"] == "cena" or any(_explica(le, x) and x in V.OBJETO for x in w))):
                continue
        if a.get("em") == "tempo" and any(f.anda and abs(f.anda - _n(a.get("t"))) < 0.3 for f in le.feitos):
            continue                                       # "adianta em 2 segundos" é quanto, não onde
        if a.get("em") in ("inicio", "fim") and (le.c(i - 1) == "video" or _na_ordem(le, a["em"])):
            continue
        folga = 1.6 + abs(soma) + (6 if le.c(i) in ("antes", "depois") else 0)
        perto = [f for f in postos if _no_ponto(ctx, le, f, a, folga=folga) or
                 le.c(i) in ("antes", "ate") and _no_ponto(ctx, le, f, a, "b", folga)]
        bateu = bateu or bool(perto)
        atendidos |= {id(f) for f in perto}
        if not perto and not any(f.op.get("inteiro") for f in le.feitos):
            if fraca and all(_solta(le, k) for k in range(i, j)):
                continue
            geral = [f for f in le.feitos if f.nome in ("regra.definir", "pausas.definir", "musica.mudar",
                "enquadramento.definir")]
            if geral and len(geral) == len(le.feitos) and a.get("em") != "agulha":
                out.append(("momento", f"Isso vale para o vídeo todo, e não só {_onde(dito)}", None, "geral"))
            elif a.get("em") != "agulha" or any(f.novo or f.nome in _CENA for f in postos):
                out.append(("momento", f"Não achei com certeza onde é {_onde(dito)}", None,
                            "fraca" if fraca or le.c(i) == "que" or q.get("nome")
                                and all(f.nome in _CENA for f in le.feitos) else ""))
            continue
        if a.get("em") == "fala" and perto:
            out += _ocorrencias(le, ctx, a, perto, dito) if len(pontos) == 1 or not q.get("nome") else []
    if bateu:                                              # "zoom no pão quando eu falo X": o X já diz onde é
        out = [d for d in out if d[3] != "fraca"]
    so_um = [q["video"] for _i, _j, q in le.quandos if q["tipo"] == "video"]
    if so_um and all(f.nome in ("regra.definir", "pausas.definir", "musica.apagar") or f.nome == "musica.mudar"
            and f.a is None
                     for f in le.feitos):
        out.append(("momento", "Isso vale para todos os vídeos, e não só um", None, "geral"))
    elif so_um and not any(f.video in so_um or f.nome.startswith("trecho.") for f in le.feitos):
        out.append(("momento", "Isso cai em outro vídeo", None, ""))
    if any(t.c == "titulo" for t in le.t):                 # título sem dizer onde é no começo mesmo
        postos = [f for f in postos if not (f.tipo == "texto" and (f.a or 0) < 0.1)]
    saiu = [f for f in postos if f.nome == "item.apagar"]
    if saiu and re.search(r" no lugar( d[aeo]\w*)?( |$)", " ".join(t.c for t in le.t)):
        f = next((f for f in postos if f.novo and not any(f.video == x.video and abs(f.a - x.a) < 1 for x in saiu)),
            None)
        if f:
            out.append(("momento", "Isso não cai no lugar do que eu tirei", f, ""))
    novos = [f for f in postos if (f.novo or f.nome in _CENA) and not f.op.get("inteiro")
        and f.op.get("papel") != "narracao"]
    soltos = [f for f in novos if f.novo and id(f) not in atendidos and not f.todo and not (f.tipo == "midia" and saiu)]
    if atendidos and soltos and len(novos) > 1 and not out and not saiu:
        out.append(("momento", "Não sei se esse vai no mesmo lugar", soltos[0], ""))
    if novos and not pontos and not any(q["tipo"] in ("todo", "video", "ocorrencia", "desloca") for _i, _j,
            q in le.quandos):
        for f in novos:
            if f.nome == "volume.definir" and any(x.get("video") == f.video and abs(_n(x.get("inicio")) - f.a) < 0.1
                                                  for x in ctx["projeto"].get("volumes") or [] if isinstance(x, dict)):
                continue                                   # "mais alto": no lugar em que ela acabou de mexer
            if not f.todo and not _apontado(ctx, f):
                out.append(("momento", "Você não disse em que momento", f, ""))
                break
    return out


def _na_ordem(le: Leitura, em: str) -> bool:
    """"põe o último vídeo no começo": o pedaço foi mesmo para lá?"""
    T = le.ctx["projeto"].get("trechos") or [{}]
    return any(f.nome in ("trecho.mover", "trecho.copiar") and f.op.get("antes_de") == (T[0].get("id")
        if em == "inicio" else None)
               for f in le.feitos)


def _onde(dito: str) -> str:
    return f"“{O._curto(dito.strip(' ,.'), 40)}”"


def _apontado(ctx, f: Feito) -> bool:
    ag = ctx.get("agulha") or {}
    if f.video == ag.get("video") and f.a - 3.5 <= _n(ag.get("s")) <= f.b + 3.5:
        return True
    return any(x and x.get("video") == f.video and f.a <= _n(x.get("fim")) + 0.5 and f.b >= _n(x.get("inicio")) - 0.5
               for x in (A.item(ctx, ctx.get("selecionado")), A.item(ctx, ctx.get("ultimo"))))


def _ocorrencias(le, ctx, a: dict, perto: list, dito: str) -> list:
    vezes, oc = A.ditas(ctx, str(a.get("texto") or "")), a.get("ocorrencia")
    if len(vezes) < 2 or any(le.c(k) == "ate" for k in range(le.n)):
        return []

    def na(o):
        return any(f.video == o["video"] and abs(f.a - o["inicio"]) < 2.0 or f.video == o["video"]
            and f.a <= o["inicio"] <= (f.b or f.a)
                   for f in perto)
    cobertas = [k for k, o in enumerate(vezes) if na(o)]
    if oc == "todas":
        falta = len(vezes) - len(cobertas)
        fora = "uma ficou" if falta == 1 else f"{falta} ficaram"
        return [("quantidade", f"Isso é falado {len(vezes)} vezes, e {fora} de fora",
                 None, "")] if falta else []
    if isinstance(oc, int) and (oc - 1 if oc > 0 else len(vezes) + oc) not in cobertas:
        return [("momento", f"Não é a vez que você disse ({_onde(dito)})", None, "")]
    if oc is None and len(cobertas) == 1 and any(f.novo for f in perto) and not any(w in V.ORDINAIS
            for w in (t.c for t in le.t)):
        return [("momento", f"Isso é falado {len(vezes)} vezes, e só peguei uma", None, "")]
    return []


def _explica(le: Leitura, w: str) -> bool:
    o = V.OBJETO.get(w)
    return any(w in f.palavras or o and (o in f.coisas or w in ("letra", "letras") and "letra" in f.coisas)
        for f in le.feitos)


def _da_midia(le: Leitura, w: str, so=None) -> bool:
    """O meme posto é mesmo desse assunto? Pelo nome; na falta, pergunta ao acervo."""
    e, buscar = V.REACAO.get(w) or V.OBJETO.get(w), le.ctx.get("buscar_acervo")
    for f in [so] if so else le.feitos:
        if f.tipo != "midia":
            continue
        if w in f.palavras or any(e and V.REACAO.get(x) == e or len(w) > 4 and x[:5] == w[:5] for x in f.palavras):
            return True
        ref = f.op.get("ref") or (f.item or {}).get("ref")
        if e and callable(buscar) and ref:
            r = buscar(w) or {}
            if any(o.get("ref") == ref for k in ("opcoes", "para_baixar", "reserva") for o in r.get(k) or []):
                return True
    return False


def _solta(le: Leitura, k: int) -> bool:
    """A palavra `k` não pede nada, ou alguma operação já a explica?"""
    t, c, F = le.t[k], le.c(k), le.feitos
    if t.k in ("pont", "tempo", "emoji", "arroba", "hex") or c in V.UNID_S | V.UNID_M:
        return True
    if le.c(k - 1) == "fundo" and t.n in ("preto", "preta", "escuro") and any(
            f.op.get("chave") == "legenda.fundo" and f.op.get("valor") for f in F):
        return True                                        # o fundo da legenda é preto
    if t.k == "pal" and c not in V.ACAO and any(f.nome == "texto.inserir" for f in F) and any(
            x.k == "pont" and ":" in x.orig for x in le.t[k + 1:]):
        return True                                        # "coloque o preço na tela: R$ 120": apresenta o texto
    if any(f.nome == "trecho.mover" and any(o["video"] in [x["video"] for x in le.ctx["projeto"].get(
            "trechos") or [] if x["id"] == f.op.get("trecho")] for o in A.ditas(le.ctx, t.orig)) for f in F):
        return True                                        # "o vídeo da paçoca": é nele que ela é dita
    if t.n in ("preto", "preta", "escuro", "fundo", "tarja") and any(f.op.get("estilo") in (
            "preto", "tarja") for f in F):
        return True
    if t.n in ("falada", "destaque", "dita", "destacada") and any(f.op.get("chave") ==
                "legenda.cor_destaque" for f in F):
        return True                                        # "a palavra falada em amarelo"
    if t.n in ("camera", "cameras") and any(f.tipo in ("velocidade", "replay") for f in F):
        return True
    if c in V.CORES or t.n in V.CORES:
        cor = V.CORES.get(c) or V.CORES.get(t.n)
        tirou = any(V.ACAO.get(le.c(x)) == "tirar" for x in (k - 1, k - 2)) and any(f.cores & {V.CORES["branco"]}
            for f in F)
        recusada = tirou or le.c(k - 1) in {"nao", "sem"} | _TA or le.c(k - 2) == "nao"
        return recusada or any(cor.upper() in f.cores for f in F)
    if t.n in ("r$", "10h", "10") + tuple(_NUMERO) and any(f.op.get("chave") in ("legenda.hora",
            "legenda.numeros") for f in F) or (
            t.n != "1" and any(t.n in f.palavras for f in F)):
        return True
    if t.k in ("num", "grana") and any(re.sub(r"\D", "", t.n) == re.sub(r"\D", "", str((f.op.get("params") or {}).get(
            "valor") or "-")) for f in F if isinstance(f.op.get("params") or {}, dict)):
        return True                                        # "contador até 420"
    if t.k in ("num", "grana") or c in _NUMERO and c not in ("um", "uma"):
        return _numero_ok(le, k)
    if t.k == "aspas":
        return False
    if re.match("(maiuscul|minuscul)[oa]s?$", t.n) or c == "caixa" or t.n == "alta" and le.c(k - 1) == "caixa":
        return any(t.n in f.palavras or "tamanho" in f.lado or str(f.op.get("texto") or "").isupper() for f in F)
    if c in _JEITO and c in V.OBJETO and _explica(le, c):
        return True
    if c in _LUGAR or c in _JEITO or t.n in _JEITO:
        prop = _JEITO.get(c) or _JEITO.get(t.n) or ""
        if c in ("canto", "cantinho", "esquerda", "direita", "lateral", "direito",
                "esquerdo") and le.c(k - 1) not in ("jeito",):
            return any(isinstance(f.op.get("pos"), dict) and f.op["pos"].get("modo") == "livre" or "move" in f.faz
                and not f.novo
                       for f in F) or c in ("direito",) and le.c(k - 1) != "canto"
        if c in ("cima", "embaixo", "topo", "rodape", "centro", "alto", "alta", "baixo", "baixa", "baixinho",
                "baixinha"):
            return any({"altura", "som"} & set(f.lado) or "pos" in f.faz or "muta" in f.faz or c in f.palavras
                for f in F)
        if prop == "tempo":
            return True
        if prop == "dura" and any(f.item for f in F):
            return any("dura" in f.lado for f in F)
        if prop == "vel" and any(f.nome == "efeito.inserir" and f.tipo == "zoom" and 0 < (f.b or 0) - (
                f.a or 0) < 1.2 for f in F):
            return True                                    # "zoom rápido"
        if prop == "vel":
            return any({"vel", "dura"} & set(f.lado) or {"acelera", "lenta", "repete", "mantem"} & f.faz for f in F)
        return any({"tamanho", "forca", "som", prop} & set(f.lado) or _n(f.op.get("tamanho"), 100) != 100
                   or f.op.get("intensidade") or c in f.palavras for f in F)
    if any(c in f.palavras or t.n in f.palavras for f in F) or (c in V.REACAO or c in V.OBJETO) and _da_midia(le, c):
        return True
    if c in V.OBJETO:
        o = le.coisa(k)
        return not o or any(o in f.coisas for f in F) or _explica(le, c) or o in ("video", "projeto", "corte", "cor",
            "volume", "efeito", "imagem")
    if c in V.REACAO:
        return False
    return t.n in _ENFEITE or len(t.n) < 2 or any(c in x for x in (_ENFEITE, V.PASSADO, V.FALAR, V.ACAO, V.ORDINAIS))


def _numero_ok(le: Leitura, k: int) -> bool:
    t, F = le.t[k], le.feitos
    try:
        if re.fullmatch(r"\d+\.\d{1,2}x?", t.n):          # "1.5" é um e meio; "1.000" é mil
            return any(abs(float(t.n.rstrip("x")) - x) < 0.05 for f in F for x in f.numeros)
        v = _NUMERO[t.c] if t.c in _NUMERO else float(re.sub(r"[^\d,.]", "", t.n).replace(".", "").replace(",",
            ".") or "x")
    except ValueError:
        return False
    v *= 60 if le.c(k + 1) in V.UNID_M else 1
    if v == len(F) or any(f.nome == "trecho.mover" for f in F) or le.c(k + 1) in ("video", "videos"):
        return True
    ditos = " ".join(str(x) for f in F for x in (f.op.get("para"), f.op.get("texto")) if x)
    if t.n.endswith("x"):
        return any(abs(v - _n(f.op.get(c), -9)) < 0.05 for f in F for c in ("velocidade", "vezes"))
    return any(abs(v - x) < 0.15 or abs(abs(x - 100) - v) < 0.5 and "tamanho" in f.lado for f in F
        for x in f.numeros) or (
        str(int(v)) in ditos)


# palavrinhas que quase nunca são conversa quando estão grudadas no texto ("quem trabalha chega LÁ", "SÓ hoje")
_DO_TEXTO = set("eh la so tudo junto isso assim sempre nunca hoje demais sim nao mesmo eu voce nos mais ja ainda "
                "meu minha".split())


_BEIRA_FIM = {"aqui", "mano", "porfavor", "ne", "viu", "blz", "beleza", "ai"}
_BEIRA_COMECO = {"dizendo", "escrito", "falando", "aqui", "mano", "errado", "errada"}
_ONDE_VAI = {"video", "final", "fim", "comeco", "inicio", "tela", "texto", "legenda", "titulo"}
_JEITO_DE_LETRA = re.compile(r" (em|com|de) (letra |letras )?(caixa alta|maiusculas?|negrito|italico|minusculas?)$")


def _tem_conversa(le: Leitura, f: Feito, cru: list, j: int) -> bool:
    """O texto levou junto um pedaço do pedido ("em cima…", "… aqui mano", "… em amarelo", "… e deixa maior")?"""
    ws = [t.c for t in cru if t.k != "pont"]
    if len(ws) < 2:
        return False
    if ws[1 if ws[0] in ("em", "no", "na", "a", "la", "ali", "bem") else 0] in _LUGAR | {"baixo", "alto"}:
        return True
    if cru[0].orig in ("ó", "tipo") or ws[0] in _BEIRA_COMECO or ws[:2] == ["o", "texto"]:
        return True
    if ws[-1] in _BEIRA_FIM or ws[-2:] == ["por", "favor"] or _JEITO_DE_LETRA.search(" ".join(ws)):
        return True
    if ws[-1] in V.CORES and ws[-2] in ("em", "de", "cor") or ws[-1] in V.GRANDE and ws[-2] in ("bem", "letra",
            "muito"):
        return True
    if f.nome == "legenda.trocar" and {"escrito", "errado", "legenda", "palavra", "certo"} & set(ws):
        return True
    if (le.t[j - 1].k == "num" or le.c(j - 1) in _NUMERO) and le.c(j) in {"vezes", "vez"} | V.UNID_S | V.UNID_M:
        return True                                        # "escreve calma três vezes"
    for x in range(1, len(ws) - 1):
        a, b, perto = ws[x], ws[x + 1], ws[x + 1:x + 4]
        if a in ("pra", "para") and b in ("aparecer", "ficar", "sumir", "durar", "entrar", "sair"):
            return True
        if a in ("no", "na", "do", "em") and b in _ONDE_VAI:
            return True
        if a == "com" and any(w in V.REACAO or w in V.OBJETO and V.OBJETO[w] not in ("rosto", "dinheiro")
                for w in perto):
            return True
        if a in ("e", "depois") and b in V.ACAO and any(
                w in V.CORES or w in _JEITO or w in V.OBJETO for w in ws[x + 2:x + 5]):
            return True
    return any(t.c in ("no", "na", "quando") and len(cru) - x > 2
               and A.ditas(le.ctx, " ".join(t.orig for t in cru[x + 1:])) for x, t in enumerate(cru) if x)


def _textos(le: Leitura) -> list:
    out = []
    grito = sorted(V.gritos(le.t))
    if grito and not any(k in grito for k in range(le.n) if le.papel[k] in ("texto", "momento")) and not any(
            _solta(le, k) and (f.item or f.nome == "regra.definir") for f in le.feitos for k in grito):
        out.append(("texto", f"Não sei se era para escrever “{le.aspas_de(grito)}”", None, ""))
    for f, texto, i, j in le.textos:
        if i is None:
            sabe = {t.n for t in le.t} | {str(int(_n(x[0]))) for x in (A.Leitor(le.t, le.ctx).num(k)
                for k in range(le.n)) if x}
            fora = [w for w in V.norma_frase(texto) if w not in sabe and w not in ("r$",)
                and w.strip("r$%.,") not in sabe]
            meu = V.norma((le.ctx.get("opcoes_canal") or {}).get("arroba")).lstrip("@")
            if meu and V.norma(texto).lstrip("@") == meu and any("arroba" in (t.k, t.c, t.n) for t in le.t):
                continue                                   # "coloca meu arroba": é o @ do canal
            if fora:
                out.append(("texto", f"Não ouvi “{O._curto(texto, 40)}” na sua frase", f, ""))
            continue
        cru = le.t[i:j]
        if len(cru) == 1 and cru[0].k == "aspas":
            continue
        ini = cru[0].ini
        if ini and le.frase[ini - 1] in "+#$" and not str(texto).startswith(le.frase[ini - 1]):
            out.append(("texto", f"Faltou o “{le.frase[ini - 1]}” no texto", f, ""))
        if grito and set(grito) & set(range(i, j)):
            bloco = [k for k in grito if k >= i - 6]
            fora = [k for k in bloco if not i <= k < j and all(x in grito or le.t[x].k == "pont"
                for x in range(min(k, i), max(k, j)))]
            if fora:
                out.append(("texto", f"Ficou de fora do texto: “{le.aspas_de(fora)}”", f, ""))
            if any(k not in grito and le.t[k].k == "pal" for k in range(i,
                    j)) and len(set(range(i, j)) & set(grito)) > 1:
                out.append(("texto", "Entrou mais coisa no texto do que você pediu", f, ""))
            continue
        if _tem_conversa(le, f, cru, j):
            out.append(("texto", "Pode ter entrado conversa no meio do texto", f, ""))
        a = i - 1                                          # o que ficou grudado antes e depois do texto
        while a >= 0 and not le.papel[a] and le.t[a].k == "pal" and le.c(a) not in V.ACAO and (
                le.c(a) not in V.OBJETO) and le.c(
                a) not in ("escrito", "escrita", "dizendo", "assim", "aqui", "ai", "tela", "que", "pra", "por",
                    "para", "um", "uma", "cima",
                           "baixo", "embaixo", "grande", "topo", "eh",
                               "certo") and le.c(a) not in V.CORES and le.c(a) not in V.GRANDE:
            a -= 1
        antes = [k for k in range(a + 1, i) if le.c(k) not in ("o", "a", "ta", "isso", "de", "bem", "so", "favor",
            "seguinte")]
        if antes and any(le.c(k) not in V.ENCHE or le.c(k) == "nao" for k in antes) and f.nome != "legenda.trocar":
            out.append(("texto", f"Ficou de fora do texto: “{le.aspas_de(list(range(antes[0], i)))}”", f, ""))
        if le.c(i - 1) in ("so", "nao", "nunca", "ja") and le.c(i - 2) in ("texto", "titulo",
                "frase") or le.c(i - 1) in _DO_TEXTO and (V.ACAO.get(le.c(i - 2)) == "escrever"
                or le.c(i - 2) in ("escrito", "dizendo")) or (
                le.c(j) in _DO_TEXTO and all(not le.papel[k] and le.c(k) in _DO_TEXTO | {"e", "mano", "ne"}
                    for k in range(j, le.n))):
            x = i - 1 if le.c(i - 1) in _DO_TEXTO and i > 1 and le.c(i - 1) != "a" else j
            out.append(("texto", f"Não sei se o “{le.t[min(x, le.n - 1)].orig}” também é do texto", f, ""))
        b = j
        while b < le.n and le.t[b].k in ("pal", "num") and not le.papel[b] and not (
                le.c(b) in V.ACAO or le.c(b) in ("quando", "aqui", "mano", "porfavor", "agora", "ai")):
            b += 1
        cauda = list(range(j, b))
        while cauda and (le.c(cauda[-1]) in _ENFEITE or le.c(cauda[-1]) in V.OBJETO or le.c(cauda[-1]) in _JEITO):
            cauda.pop()
        if any(re.match("maiuscul|caixa", le.t[k].n) for k in cauda) and str(texto).isupper():
            cauda = []
        if f.op.get("cor") and all(le.c(k) in V.CORES for k in cauda):
            cauda = []
        if cauda and le.c(cauda[0]) not in ("com", "na", "no", "bem") and not (
                le.c(cauda[0]) == "em" and (le.c(cauda[-1]) in V.CORES or len(cauda) == 2)):
            out.append(("texto", f"Ficou de fora do texto: “{le.aspas_de(cauda)}”", f, ""))
    return out


_ATRIBUTO = set("cor cores fundo sombra borda contorno animacao brilho negrito tarja maiuscula maiusculas destaque "
                "amarelo verde vermelho branco azul".split())


def _verbos(le: Leitura) -> list:
    out = []
    frase = " ".join(t.n for t in le.t) + " "
    pergunta = bool(_PERGUNTA.match(frase) or _OPINIAO.search(frase)) and not _EDUCADA.search(frase)
    ordens = [k for k in le.verbos if not le.manda[k]]
    sem = bool(_SEM.search(" ".join(t.n if t.c != "nao" else "nao" for k, t in enumerate(le.t)
        if le.papel[k] != "texto")))
    orfaos = [k for k in ordens if V.ACAO[le.c(k)] not in _GENERICOS and not any(
        set(_ACEITA.get(V.ACAO[le.c(k)], "").split()) & f.faz for f in le.feitos)]
    for f in le.feitos:
        def serve(k, f=f):
            v = V.ACAO[le.c(k)]
            return bool(set(_ACEITA.get(v, "").split()) & f.faz) or v in ("por", "deixar") and (f.apaga
                or "tira" in f.faz) and sem
        if f.apaga and f.item and le.poupado(f.item):
            out.append(("apagar", "Você disse para deixar", f, "poupado"))
            continue
        if f.apaga and not le.mandou_tirar():
            negou = any(le.manda[k] == "nao" for k in le.verbos)
            out.append(("apagar", "Você disse que não" if negou else "", f, ""))
            continue
        if f.apaga and f.nome != "legenda.trocar" and any(V.ACAO[le.c(k)] == "tirar" and next(
                (le.c(x) for x in range(k + 1, le.n) if le.c(x) not in V.ARTIGO), "") in _ATRIBUTO for k in ordens):
            out.append(("objeto", "Você pediu para tirar só uma parte, e isso tira tudo", f, ""))
            continue
        if f.novo and f.tipo in ("midia", *O.EFEITOS):     # "abaixa a música e AS PALMAS": é a que já está lá
            k = next((k for k in range(1, le.n) if not le.papel[k] and le.c(k - 1) in ("o", "a", "os", "as") and (
                f.tipo == "midia" and _da_midia(le, le.c(k), f) or le.coisa(k) == f.tipo)), 0)
            v = max([x for x in le.verbos if x < k] or [0])
            if k and v in ordens and not serve(v) and not any(t.k == "pont" for t in le.t[v:k]):
                out.append(("verbo", f"Você disse “{le.t[v].orig}”, e isso põe mais um", f, ""))
                continue
        if any(serve(k) for k in ordens) or ({"tira", "corta", "esconde", "muta"} & f.faz) and sem:
            continue
        if "mantem" in f.faz and any(le.manda[k] == "nao" for k in le.verbos):
            continue                                       # "não acelera as pausas" pede para ficarem como estão
        recusados = [le.manda[k] for k in le.verbos if le.manda[k] and serve(k)]
        if pergunta or recusados:
            por = recusados[0] if recusados else "pergunta"
            out.append(("verbo", {"nao": "Você disse que não", "hipotese": "Você só estava pensando nisso",
                                  "depois": "Você falou em fazer isso depois"}.get(por, "Isso parece uma pergunta"),
                                      f, ""))
        elif orfaos:
            out.append(("verbo", f"Você disse “{le.t[orfaos[0]].orig}”, e isso é outra coisa", f, "outra"))
        elif not ordens and not f.lado and any(t.c in V.PASSADO and t.n[-2:] in ("ei", "ou", "ha", "do", "va")
                for t in le.t) \
                and f.nome != "legenda.trocar" and f.novo:
            out.append(("verbo", "Parece que você só está contando", f, ""))
    if orfaos and not any(d[0] == "verbo" for d in out):
        k = orfaos[0]
        fim = k + 1
        while fim < le.n and le.t[fim].k != "pont" and fim not in ordens and le.c(fim) != "e" and fim < k + 6:
            fim += 1
        out.append(("quantidade", f"Ficou faltando: “{le.aspas_de(list(range(k, fim)))}”", None, ""))
    return out


def _objetos(le: Leitura) -> list:
    """Cada operação foi pedida? E o item mexido é o que a frase aponta?"""
    out, p = [], le.ctx["projeto"]
    ditas = {t.c for k, t in enumerate(le.t) if le.papel[k] != "texto" and t.k == "pal"} | {
        w for k, t in enumerate(le.t) if le.papel[k] == "texto" for w in _palavras(t.orig)}
    coisas = {le.coisa(k) for k, t in enumerate(le.t[:le.exceto()]) if le.coisa(k) and le.papel[k] not in (
        "texto", "motivo",
        "fica")} - {
        "video", "projeto", "cor", "volume", "efeito", "corte", "imagem", "palavra", "hora", "numero"}
    letra = bool({"letra", "letras", "letrinha", "letrinhas"} & ditas) and "legenda" not in ditas
    sel, ult = le.ctx.get("selecionado"), le.ctx.get("ultimo")
    acoes = {_PROPRIOS.get(V.ACAO[le.c(k)]) for k in le.verbos}
    escritos = {id(f) for f, _x, i, _j in le.textos if i is not None}
    for f in le.feitos:
        if id(f) in escritos and f.novo:
            continue
        nomeado = bool(coisas & f.coisas) or letra and "letra" in f.coisas or bool(acoes & f.faz) or (
            f.tipo == "midia" and any(w in V.REACAO and _da_midia(le, w, f) for w in ditas))
        pelo_nome = le.nomeia(f.item or {})
        if f.tipo in O.EFEITOS and any(t.c == "efeitos" for t in le.t):       # "todos os textos e efeitos"
            nomeado = True
        elif coisas and not (coisas & f.coisas) and not letra and not pelo_nome and not acoes & f.faz and not (
                f.tipo == "midia" and nomeado):
            out.append(("objeto", "Não tenho certeza de que era disso que você falava", f, ""))
            continue
        if not f.item or f.tipo in ("musica", "fala"):
            if f.nome == "legenda.trocar" and "legenda" not in coisas and any(
                    V.norma(x.get("texto") or "") == V.norma(f.op.get("de") or "-") for x in p.get("itens") or []):
                out.append(("objeto", "Tem também um texto na tela com essa palavra", f, ""))
            if not nomeado and not pelo_nome and f.novo and f.tipo in O.EFEITOS and not coisas and not (
                    f.tipo == "continua" and "contin" in le.frase.lower()) and not (
                    f.tipo == "velocidade" and any(_JEITO.get(w) == "vel" for w in ditas) or f.palavras & ditas):
                out.append(("objeto", "Não ouvi você pedir isso", f, ""))
            continue
        irmaos = [x for x in p.get("itens") or [] if x.get("tipo") == f.item.get("tipo") and (
            f.tipo != "midia" or x.get("midia") == f.item.get("midia"))]
        tocados = {g.op.get("id") for g in le.feitos}
        outro = next((x for x in p.get("itens") or [] if x.get("id") not in tocados and (
            w := {y for y in _palavras(x.get("texto"), x.get("nome")) if len(y) > 1 and y not in V.ENCHE})
                and w <= ditas), None)
        if outro and not pelo_nome:
            out.append(("objeto", f"Você falou de “{O._curto(outro.get('texto') or outro.get('nome'))}”", f, ""))
        elif not pelo_nome and any(g is not f and g.item and g.tipo == f.tipo and le.nomeia(g.item) for g in le.feitos):
            out.append(("objeto", "Não sei se é nesse também", f, ""))
        elif f.apaga and f.tipo == "midia" and coisas == {"som"} and {"meu", "minha", "original", "ambiente"} & ditas:
            out.append(("objeto", "Não sei se é esse som ou o som do vídeo", f, ""))
        elif pelo_nome or f.op.get("id") == sel or len(tocados) > 1:
            continue
        elif (coisas & f.coisas or f.tipo == "midia" and nomeado) and len(irmaos) == 1:
            continue
        elif coisas & f.coisas and any(q["tipo"] in ("ponto", "faixa") for _i, _j, q in le.quandos):
            continue                                       # "o texto de 1:20": quem confere é o momento
        elif f.op.get("id") == ult and not sel and (len(irmaos) == 1 or not coisas
                or {"ultimo", "esse", "essa", "isso", "desse",
                                                                                 "ele", "ela", "dele"} & ditas
                                                                                             or not f.apaga):
            continue
        elif V.ORDINAIS.keys() & ditas and irmaos:
            n = next(V.ORDINAIS[w] for w in V.ORDINAIS if w in ditas)
            dos = [v for v in _ditos_de_video(" " + " ".join(V.norma_frase(le.frase)) + " ", A.ordem_dos_videos(
                # "o primeiro texto do segundo vídeo": a conta é naquele vídeo
                le.ctx["projeto"])) if v]
            if dos:
                n = next((V.ORDINAIS[le.c(q)] for q in range(le.n) if le.c(q) in V.ORDINAIS and le.c(q + 1) not in (
                    "video", "videos")), n)
            irmaos = [x for x in irmaos if not dos or x.get("video") in dos]
            fila = sorted(irmaos, key=lambda x: _final(le.ctx, x.get("video"), _n(x.get("inicio"))) or 0)
            if abs(n) <= len(fila) and fila[n - 1 if n > 0 else n].get("id") != f.op.get("id"):
                out.append(("objeto", "Não é esse o da ordem que você falou", f, ""))
        else:
            out.append(("objeto", "Tem mais de um, e não sei se é esse" if len(irmaos) > 1
                else "Não sei se é desse que você fala",
                        f, ""))
    return out


def _quantos(le: Leitura) -> list:
    """"todos", "os dois", "os textos": as operações pegaram todos?"""
    for k, t in enumerate(le.t):
        o = V.OBJETO.get(t.c)
        if le.papel[k] in ("texto", "momento", "motivo") or o not in ("texto", "zoom", "tremor", "som", "meme",
                "replay", "emoji"):
            continue
        antes = [le.c(x) for x in range(max(0, k - 3), k)]
        n = next((_NUMERO[w] for w in antes if _NUMERO.get(w, 1) > 1), 0)
        if not ({"todos", "todas", "ambos", "ambas"} & set(antes) or t.n.endswith("s")
                and antes[-1:] in (["os"], ["as"]) or n and {
                "os", "as"} & set(antes)):
            continue
        do_tipo = [f for f in le.feitos if o in f.coisas and f.item]
        ha = [x for x in le.ctx["projeto"].get("itens") or [] if do_tipo
            and x.get("tipo") == do_tipo[0].item.get("tipo") and (
            x.get("tipo") != "midia" or x.get("midia") == do_tipo[0].item.get("midia")) and not le.poupado(x)]
        feitos = len({f.op.get("id") for f in do_tipo})
        if do_tipo and feitos < (min(n, len(ha)) or len(ha)):
            return [("quantidade", f"São {len(ha)}, e só peguei {feitos}", None, "")]
    return []


def _sobras(le: Leitura) -> list:
    presos = any(q["tipo"] in ("ponto", "faixa") for _i, _j, q in le.quandos)
    # "essa parte da água": a água é falada noutro lugar?
    aqui = any(q["tipo"] == "isso" for _i, _j, q in le.quandos)
    ditas = A.palavras_ditas(le.ctx) if aqui else ()
    so_cena = (presos or aqui) and all(f.nome in _CENA for f in le.feitos)
    grupos, atual = [], []
    for k in range(le.n):
        t = le.t[k]
        fala = le.papel[k] in ("texto", "momento", "fica") or le.papel[k] == "motivo" and not (
            t.c in V.CORES and le.c(k - 1) not in _TA or t.c in V.MAIOR | V.MENOR)
        if not fala and not _solta(le, k):
            com = any(le.c(x) in ("com", "e") for x in range(max(0, k - 2), k))
            dela = presos or t.n not in ditas or any(_dito_perto(le.ctx, f, {t.n}, 3) for f in le.feitos)
            nome = t.k == "pal" and not any(t.c in x for x in (V.OBJETO, V.REACAO, V.CORES, _JEITO, _LUGAR, _NUMERO))
            fala = so_cena and dela and nome and not com and V.OBJETO.get(le.c(k - 1)) not in O.EFEITOS and (
                not re.search(r"[aei]ndo$", t.n))      # "zoom no PÃO aqui" é a cena; "zoom GIRANDO aqui" é pedido
            if not fala:
                if atual and k - atual[-1] <= 2:
                    atual.append(k)
                else:
                    atual = [k]
                    grupos.append(atual)
    out = []
    for q in (q for _i, _j, q in le.quandos if q["tipo"] == "dura"):
        if not any(abs(_n(q.get("s")) - x) < 0.35 for f in le.feitos for x in f.numeros):
            out.append(("sobra", f"O tempo de {O._duracao(_n(q.get('s')))} não entrou", None, ""))
    if re.search(r"(^| )(mais|menos) tempo( |$)", " ".join(t.c for k, t in enumerate(le.t)
            if le.papel[k] != "texto")) and not any(
            "dura" in f.faz or "dura" in f.lado for f in le.feitos):
        out.append(("sobra", "Não mudei quanto tempo fica", None, ""))
    if any(q["tipo"] == "todo" for _i, _j, q in le.quandos) and any(
            f.novo and not f.op.get("inteiro") and (f.tipo in ("texto", "midia") or f.tipo == "zoom"
                and not f.op.get("fica"))
            and (f.b or 0) - (f.a or 0) < 10 for f in le.feitos):
        out.append(("sobra", "Não ficou no vídeo todo", None, ""))
    if grupos:
        ditos = [f"“{le.aspas_de(g)}”" for g in grupos[:3]]
        out.append(("sobra", "Não entendi " + (" e ".join([", ".join(ditos[:-1]), ditos[-1]]) if len(ditos) > 1
            else ditos[0]), None, ""))
    return out


_FAMILIAS = {"texto": "texto", "titulo": "texto", "zoom": "zoom", "tremor": "tremor", "som": "midia", "meme": "midia"}
_FORA_DO_TEXTO = set("aqui ai la ali mano cara na no nas nos tela video em de com bem e pra mim por favor um uma o a "
                     "os as texto "
                     "escrito dizendo assim embaixo cima baixo topo meio canto fundo letra letras cor".split())


def _outra_coisa(le: Leitura) -> list:
    """Contrato 1.1: a coisa que a frase nomeia é a coisa em que a operação mexe? E o texto está inteiro?"""
    n = " " + " ".join(t.n for t in le.t if t.k != "pont") + " "
    out = []

    def diz(texto, f):
        out.append(("sentido", texto, f, ""))
    for f in le.feitos:
        op, nome = f.op, f.nome
        if nome == "musica.apagar" and re.search(r" (deixa|fica|mantem|com) (so|somente|apenas)? ?(a )?musica | so (a "
                                                 r")?musica ", n):
            diz("Você disse para deixar a música", f)
        if nome == "midia.inserir" and op.get("origem") == "emoji" and re.search(r" (fotos?|selfie|retrato) ", n):
            diz("Você pediu uma foto, e isso é um emoji", f)
        if nome == "musica.mudar" and "volume" in op and re.search(
                r" n[oa] (meio|metade|parte|refrao|comeco|final) ", n):
            diz("O volume da música muda no vídeo todo, não só ali", f)
        if nome == "musica.mudar" and "inicio" in op and re.search(r" (poe|bota|coloca|quero) ", n) and not re.search(
                r" (so|somente|apenas) | comec", n):
            diz("Isso tira a música do resto do vídeo", f)
        if nome == "efeito.inserir" and f.tipo == "velocidade" and (f.b or 0) - (f.a or 0) < 10 and re.search(
                r" (acelera\w*|lent\w+|rapid\w+) (\w+ )?(o|esse|este) video ", n) and not re.search(r"\d", n):
            diz("Você falou do vídeo, e isso pega só um pedaço", f)
        if nome == "texto.mudar" and (V.norma_frase(str(op.get("texto") or "")) or [""])[
                0] in V.CORES and len(str(op["texto"]).split()) < 3 and not str(op["texto"]).isupper():
            diz("Pode ser a cor, e não o texto novo", f)
        if nome == "texto.inserir" and op.get("texto") and ":" not in le.frase and not any(t.k ==
                "aspas" for t in le.t) and not V.gritos(le.t):
            m = re.search(r" (?:escrev\w+|escrito|dizendo) (.+?)(?: (?:aqui|quando .*|na hora .*|em \d.*|no "
                          r"(?:comeco|inicio|final|"
                          r"fim)\b.*))? $", n)
            tem = set(V.norma_frase(str(op["texto"])))
            dita = {b for a, b in zip(n.split(), n.split()[1:]) if a in ("no", "na") and A.ditas(le.ctx, b)}
            falta = [w for w in m.group(1).split() if w not in dita and not re.search(r"\d|\$|maiuscul|caixa|alta",
                        w) and w not in tem and w not in _FORA_DO_TEXTO and not any(
                w in x for x in (V.CORES, V.GRANDE, V.MAIOR, V.MENOR, V.ACAO, V.MUITO, V.POUCO)) and w[:3] !=
                        "mai"] if m else []
            if falta and not re.search(r" (quando|enquanto|na "
                                       r"hora|nessa|ate|toda|segundos?|minutos?) ", " " + m.group(1) + " "):
                diz(f"Ficou de fora do texto: “{' '.join(falta)}”", f)
    tirados = {(f.item or {}).get("tipo") for f in le.feitos if f.nome == "item.apagar"}
    if tirados and le.exceto() == le.n:
        citadas = {_FAMILIAS[V.OBJETO[t.c]] for t in le.t if t.n.endswith("s") and V.OBJETO.get(t.c) in _FAMILIAS}
        efeitos = re.search(r" efeitos ", n) and not tirados & set(O.EFEITOS)
        ha = {x.get("tipo") for x in le.ctx["projeto"].get("itens") or []}
        if (citadas - tirados) & ha or efeitos and ha & set(O.EFEITOS):
            diz("Faltou uma das coisas que você citou", None)
    return out


# ------------------------------------------------------------------ só passa direto o que está provado
# palavras de enfeite que às vezes pedem alguma coisa: sozinhas, sem operação que as explique, viram cartão
_PESAM = set("diferente especial outro outra outros outras nunca nada ambos ambas lado lugar posicao fonte estilo "
             "tom normal normais padrao comum tras atras frente direto total maximo minimo camera quieto quieta noite "
             "ontem amanha cada faltando piscando tocando rolando novamente parado qualquer melhor melhora melhorar "
                     "certo "
             "certa errado errada exceto menos junto capricha caprichado volume".split())
_GERAIS = {"regra.definir", "pausas.definir", "formato.definir", "projeto.renomear", "enquadramento.definir",
           "musica.mudar", "musica.apagar", "legenda.trocar"}
_DO_VIDEO = ("trecho.", "formato.", "enquadramento.", "volume.", "musica.", "projeto.", "pausa", "legenda.", "regra.")
_COPULA = re.compile(r" (ta|tao|esta|estao|tava|estava|ficou|ficaram|ficando|eh|era|parece|achei|podia|poderia|devia|"
                     r"deveria|seria|saiu|atrapalha\w*|incomoda\w*|fica) ")
_LA = re.compile(r" (ali|nessa parte|nesse (?:pedaco|momento|ponto)|nessa hora|la(?! (?:em|embaixo|no|na|pra|para) "
        ")|tambem|junto|no mesmo (?:lugar|momento)) ")


def _ultimo(ctx, volta: bool = False) -> dict:
    """O último pedido que está valendo, ou o que acabou de ser desfeito se ele tinha apagado a coisa."""
    fim = (ctx["projeto"].get("pedidos") or [{}])[-1]
    if volta and fim.get("ops") and all(str(o.get("op")).endswith(".apagar") for o in fim["ops"]):
        return fim
    return next((x for x in reversed(ctx["projeto"].get("pedidos") or []) if x.get("estado", "aplicado") == "aplicado"
                 and x.get("ligado", True) and x.get("ops")), {})


def _lugar_do_ultimo(ctx) -> tuple | None:
    peds = [x for x in ctx["projeto"].get("pedidos") or [] if x.get("estado", "aplicado") == "aplicado" and x.get(
        "ligado", True) and x.get("ops")]
    ped = next((x for x in peds[:-4:-1] if not all(str(o.get("op")).startswith(("musica.", "regra.")) for o in x[
                "ops"])), {})
    for o in reversed(ped.get("ops") or []):
        if o.get("video") and o.get("inicio") is not None:
            return o["video"], _n(o["inicio"])
    ids = [o.get("id") for o in ped.get("ops") or []] + list(ped.get("alvos") or [])
    x = next((y for y in (A.item(ctx, i) for i in ids if isinstance(i, str)) if y), None)
    return (x["video"], _n(x["inicio"])) if x else None


_MACHO = {"texto", "zoom", "replay", "velocidade"}


def _mesma_coisa(ctx, f: Feito, le_n: str = "") -> bool:
    """"ela", "mais", "maior": é disso que o último pedido tratava? (Sem pedido nenhum, vale o item que a tela diz.)"""
    ped, i = _ultimo(ctx, bool(re.search(r" (n|d)?(ela|ele|elas|eles) ", le_n))), f.op.get("id")
    if f.tipo in _MACHO and re.search(r" (n|d)?(ela|elas|essa|essas) ", le_n) or re.search(r" (n|d)?(elas|eles) ",
                le_n) and (
            i and len([o for o in ped.get("ops") or [] if o.get("op")]) < 2 and f.tipo != "midia"):
        return False                                       # "abaixa elas" não é o texto que acabou de entrar
    if not ped:
        return bool(i) and i in (ctx.get("ultimo"), ctx.get("selecionado"))
    if i:
        return i in [o.get("id") for o in ped["ops"]] + list(ped.get("alvos") or []) or i == ctx.get("selecionado")
    familia = {str(o.get("chave") or o.get("op")).split(".")[0] for o in ped["ops"]}
    return str(f.op.get("chave") or f.nome).split(".")[0] in familia


def _so_atributo(le: Leitura, livres: list) -> bool:
    """"mais forte", "maior", "azul": só o jeito, sem mais nada."""
    ok = {"cor", "cores", "letra", "letras"} | set(V.CORES) | set(
                V.GRANDE) | V.MAIOR | V.MENOR | V.FORTE | V.LEVE | V.MUITO | V.POUCO | V.ENCHE | set(_JEITO)
    return all(le.c(k) in ok or le.c(k) in _LUGAR for k in livres)


_GRANA = set("dinheiro valor valores grana real reais preco precos".split())


def _provada(le: Leitura, w: str) -> bool:
    """A palavra de peso tem uma operação que faz o que ela diz?"""
    F = le.feitos
    return any({
        "camera": f.tipo in ("velocidade", "replay"), "normal": "volta" in f.faz or _n(f.op.get("tamanho"), 0) == 100
        or _n(f.op.get("valor"), 0) == 100 or f.op.get("jeito") == "manter" or f.op.get("valor") is False,
        "nada": f.nome == "trecho.cortar" or f.nome == "regra.definir", "cada": f.op.get(
            "chave") == "legenda.palavras_por_vez"}.get(w, False) for f in F)


def _sem_prova(le: Leitura) -> list:
    """O contrário das outras regras: aqui a dúvida é o padrão. Falta prova do verbo, da coisa, do momento, de uma
    palavra ou da quantidade -> cartão com a mesma proposta."""
    ctx, out = le.ctx, []
    livres = [k for k in range(le.n) if not le.papel[k] and le.t[k].k == "pal"]
    n = " " + " ".join("«" if le.papel[k] == "texto" else le.t[k].n for k in range(le.n) if le.t[k].k != "pont") + " "
    ordens = [] if re.search(
                r" (fica|ficam|ficou) (muito|pouco|bem|meio|tao) | (tinha|deve|devia|deveria|precisa|precisava) ("
                             r"que )?(ser|estar|ficar|aparecer|entrar|vir) ", n) else [
        k for k in le.verbos if not le.manda[k]]
    ditas = {le.c(k) for k in livres}
    coisas = {le.coisa(k) for k in livres} - {"", "projeto", "cor", "efeito", "imagem", "hora", "numero"}
    acoes = {_PROPRIOS.get(V.ACAO[le.c(k)]) for k in le.verbos}
    escritos = {id(f) for f, _x, i, _j in le.textos if i is not None}
    quando = [q for i, j, q in le.quandos if not _LA.fullmatch(" " + " ".join(t.n for t in le.t[i:j]) + " ")]
    o_video = re.search(r" (o|esse|este|meu|os|cada) videos? ", n)
    la, perto = _LA.search(n), _lugar_do_ultimo(ctx)

    def falta(texto, f=None):
        out.append(("prova", texto, f, "prova"))
    if not ordens and re.search(r" (tava|tavam|estava|estavam|ficava|ficavam|era|eram) ", n):
        falta("Você falou de como era antes")
    for f in le.feitos:
        # a) verbo de fazer, ou o jeito curto ("legenda amarela", "zoom aqui"); reclamação e comentário perguntam
        if not ordens and (_COPULA.search(n) or " que " in n and f.novo and f.tipo == "midia" or not (coisas
                or f.novo or f.lado or _so_atributo(le, livres))):
            if not (f.nome == "regra.definir" and f.op.get("chave") in ("legenda.tamanho", "legenda.altura")
                        and re.search(
                    r" (legenda|letra da legenda) "
                            ".*(muito|pequen|minuscul|miud|grand|gigant|cima|baixo|embaixo|alt|baix)", n)
                    and "?" not in le.frase):          # "a legenda tá pequena": só tem um jeito de atender
                falta("Você não disse o que fazer", f)
            continue
        # b) a coisa mexida foi dita, ou é a do último pedido
        proprias = f.coisas - {"video", "volume"}
        dita = id(f) in escritos and f.novo or bool(coisas & proprias) or bool(acoes & f.faz) or bool(
            f.item and le.nomeia(f.item)) or f.tipo == "midia" and any(_da_midia(le, w, f) for w in ditas) or (
            f.nome.startswith(("trecho.", "volume.")) and bool(ordens)) or (
            f.nome == "legenda.trocar" and _palavras(f.op.get("de")) <= {t.n for t in le.t}) or (
            f.nome.endswith(".devolver") and any(V.ACAO[le.c(k)] == "devolver" for k in ordens)) or (
            f.nome == "projeto.renomear" and "projeto" in ditas) or (
            f.nome == "fala.riscar" and _palavras(f.op.get("texto")) <= {t.n for t in le.t}) or (
            f.tipo in O.EFEITOS and "efeitos" in {t.n for t in le.t}) or (
            f.tipo == "midia" and any(t.k == "emoji" for t in le.t)) or (
            f.tipo == "velocidade" and any(_JEITO.get(w) == "vel" for w in ditas)) or (
            f.op.get("chave") == "legenda.dinheiro" and bool(ditas & _GRANA))
        if {"letra", "letras"} & ditas and not {"texto", "titulo", "legenda"} & coisas - {"legenda"} and (
                "legenda" not in ditas) and _ultimo(ctx):
            dita = False                                   # "letra maior": da legenda ou do texto que acabou de entrar?
        if f.item and f.tipo == "texto" and not f.apaga and le.nomeia(f.item) and not {
                "texto", "textos", "titulo", "titulos", "nome", "nomes"} & {t.n for t in le.t} and not _mesma_coisa(
                ctx, f, n) and len(_palavras(f.item.get("texto"))) > 1 and len(_palavras(f.item.get("texto")) & (
                {t.n for t in le.t} | {t.c for t in le.t})) == 1:
            falta(f"Não sei se é o texto “{f.item.get('texto')}”", f)
        if not dita and not _mesma_coisa(ctx, f, n):
            falta("Não sei se é disso que você fala", f)
        if (sobe := bool(re.search(r" (sobe|suba|subir) ", n))) != bool(re.search(r" (desce|desca|descer) ", n)) and (
                f.lado.get("altura", 0) * (1 if sobe else -1) < 0):
            falta(f"Você disse “{'sobe' if sobe else 'desce'}”, e isso faz o contrário", f)
        x = (f.op.get("pos") or {}).get("x_pct") if isinstance(f.op.get("pos"), dict) else None
        esq, dire = re.search(r" esquerd[ao] ", n), re.search(r" direit[ao] ", n)
        if (esq or dire) and not (esq and dire) and f.op.get("pos") and not _COPULA.search(n) and (
                x is None or (_n(x, 50) < 50) != bool(esq)):
            falta(f"Você disse “{'esquerda' if esq else 'direita'}”, e isso não vai para lá", f)
        if f.apaga and re.search(r" (depois de|ate|por|em) (\d+|um|dois|tres|quatro|cinco|dez) segundos? ", n):
            falta("Você falou de um tempo, e isso tira de vez", f)
        txt = str(f.op.get("texto") or "")
        if f.nome == "texto.inserir" and txt.islower() and not any(t.k == "pont"
                and ":" in t.orig for t in le.t) and re.match(
                r"(o que|aquil|o mesmo|a mesma|quem|onde|quanto|qual|como|meu|minha|seu|sua|nosso|nossa) ",
                        V.norma_sp(txt)) and not any(
                t.k == "aspas" for t in le.t):
            falta("Pode ser que o texto não seja bem esse", f)
        elif f.nome == "texto.inserir" and txt.islower() and "«" in n and not any(t.k ==
                "aspas" for t in le.t) and re.search(
                r" nao$|^(o|a|os|as) \w+ (\w+ )?d[aeo]s? ", V.norma_sp(txt)):
            falta("Pode ser que o texto não seja bem esse", f)
        if f.novo and None not in (f.a, f.b) and f.b - f.a > 10 and re.search(r" ate ", n) and not re.search(
                r" (de|do|da|desde|aqui|daqui|entre|a partir|comeco|inicio) .*ate ", n) and f.nome != "texto.inserir":
            falta("Não sei de onde começa", f)
        if f.nome == "regra.definir" and re.search(r" (so|somente|apenas) (aqui|ali|ness[ea]|no|na|quando) ", n):
            falta("Isso vale para o vídeo todo, e não só ali", f)
        if re.search(r" (n|d)?(esse|este) video ", n) and len(ctx["projeto"]["videos"]) > 1 and (
                f.nome.startswith("musica.") and f.nome != "musica.inserir" or f.nome == "regra.definir"):
            falta("Isso vale para todos os vídeos, e não só esse", f)
        ag = A.agulha(ctx) or {}
        if f.item and re.search(r" (n|d)?(esse|este) video ", n) and f.item.get("video") not in (None, ag.get("video")):
            falta("Isso está em outro vídeo, e não nesse", f)
        if f.op.get("inteiro") and f.novo and re.search(
                r" (primeiro|segundo|terceiro|quarto|quinto|ultimo) video | video (\d|um|dois|tres|quatro) ", n):
            falta("Você falou de um vídeo só, e isso pega todos", f)
        if f.item and f.tipo == "midia" and not _mesma_coisa(ctx, f, n) and not le.nomeia(f.item) and not any(
                _da_midia(le, w, f) for w in ditas - {"som", "sons", "audio", "volume", "barulho", "voz"}) and not {
                    "meme", "memes"} & {t.n for t in le.t}:
            falta("Não sei se é desse som que você fala", f)
        if o_video and f.item and not coisas & proprias and not f.nome.startswith(_DO_VIDEO):
            falta("Você falou do vídeo, e isso mexe em outra coisa", f)
        # c) o momento foi dito
        if f.a is None or not (f.novo or f.nome in _CENA) or f.op.get("inteiro") or f.nome in _GERAIS:
            continue
        firme = any(q["tipo"] in ("faixa", "video", "todo") or q["tipo"] == "ponto" and q["ancora"].get(
            "em") != "agulha" and (not la or _no_ponto(ctx, le, f, q["ancora"])) for q in quando)
        if la and perto and not firme and "tamb" not in la.group(1) and str((_ultimo(ctx).get("ops") or [{}])[0].get(
                "op")).startswith(
                ("musica.", "regra.")):
            falta(f"Pensei no lugar do pedido de antes, com “{la.group(1)}”", f)
        elif la and perto and not firme:
            if f.video != perto[0] or abs(f.a - perto[1]) > 1.6:
                falta(f"Não sei se é aqui que você quer dizer com “{la.group(1)}”", f)
        elif la and not firme and not perto and "tamb" not in la.group(1) and not re.search(r" (aqui|agora) ", n):
            falta(f"Não sei onde é “{la.group(1)}”", f)
        elif not (firme or quando or f.nome == "texto.inserir" or ctx.get("selecionado") or _mesma_coisa(ctx, f)):
            falta("Você não disse em que momento", f)
    # d) nenhuma palavra de peso pode sobrar
    anda = any(f.nome in ("item.mover", "trecho.mover") or "pos" in f.faz or f.novo for f in le.feitos)
    som = any("som" in f.lado for f in le.feitos)
    for k in livres:
        w = le.t[k].n
        if w in _PESAM and not _explica(le, w) and not _provada(le, w) and not (som and w in ("volume", "maximo",
                "minimo")) and not (
                anda and w in ("frente", "tras", "lado", "lugar", "junto")):
            falta(f"Não entendi “{le.t[k].orig}”")
            break
    # e) "cada vídeo", "todos os vídeos": a conta tem de bater
    vids = {f.video for f in le.feitos if f.video}
    if re.search(r" (cada|todos os|todo) videos? ", n) and not any(
            f.tipo == "transicao" for f in le.feitos) and vids and len(vids) < len(ctx["projeto"]["videos"]):
        falta("Você falou de cada vídeo, e isso não pega todos")
    return out


def duvidas(frase: str, ops: list, ctx: dict) -> list:
    """[(regra, texto, Feito ou None, detalhe)] do que não bate; vazia = pode aplicar."""
    feitos = [Feito(o, ctx) for o in ops]
    le = Leitura(frase, feitos, ctx)
    fim = le.exceto() if all(f.apaga for f in feitos) else le.n
    for k in range(fim, le.n):                             # "… menos o zoom": já foi conferido em `poupado`
        le.papel[k] = "fica"
    fica = re.search(r" (menos|exceto|(tudo|todo) (fora|tirando)|(deixa|deixar|fica) so|so (deixa|fica)) "
                     r"(d[eao]|quando|entre|a parte) ",
                     " " + " ".join(t.c for t in le.t) + " ")
    if fica and any(f.nome == "trecho.cortar" for f in feitos) and not any(
            _n(f.op.get("inicio")) < 0.05 for f in feitos):     # "corta tudo MENOS de 1:00 a 1:10" e cortou esse pedaço
        return [("sentido", "Você disse para deixar esse pedaço",
                 next(f for f in feitos if f.nome == "trecho.cortar"), "")]
    out = _outra_coisa(le) + _verbos(le) + _textos(le) + (_objetos(le) if fim == le.n else [])
    for f in feitos:
        for prop, lado in f.lado.items():
            if _sentidos(le, f, prop) == {-lado}:
                out.append(("sentido", "Parece que você queria o contrário", f, ""))
                break
        nega = {le.c(k + 1 + (le.c(k + 1) in V.ARTIGO)) for k in range(le.n) if le.c(k) == "sem"
            and le.papel[k] != "texto"}
        v = f.op.get("valor")
        if nega & {"r$", "real", "reais", "cifrao"} and isinstance(v,
                dict) and v.get("prefixo") is not False or v is True and (
                nega & {"fundo", "caixa", "maiuscula", "maiusculas", "legenda"} & {"caixa_alta": {"caixa",
                    "maiuscula", "maiusculas"}, "fundo": {
                    "fundo"}, "ligada": {"legenda"}}.get(str(f.op.get("chave"))[8:], set())):
            out.append(("sentido", f"Você disse “sem {'R$' if 'dinheiro' in f.coisas else 'isso'}”, e aqui fica com",
                f, ""))
        if f.nome == "item.mover" and "tempo" in f.lado and any(t.c[:5] in ("adian", "atras") for t in le.t):
            ler = A.Leitor(le.t, ctx)
            n = next((x[0] for x in map(ler.num, range(le.n)) if x and ler.c(x[1]) in V.UNID_S), None)
            if n and abs(f.anda - n) > 0.6:
                out.append(("sentido", "Não sei se é para mudar esse tanto", f, ""))
    out += _quantos(le) + _momentos(le, ctx)
    if not any(d[0] == "texto" for d in out):
        out += _sobras(le)
    return out or _sem_prova(le)


# ------------------------------------------------------------------ o que vai fazer, em português
def _mais(op: dict, f: Feito) -> list:
    out, valor = [], op.get("valor")
    cor = next(iter(f.cores), None)
    if cor:
        out.append("em " + V.NOME_COR.get(cor, "outra cor"))
    if "tamanho" in f.lado:
        out.append("maior" if f.lado["tamanho"] > 0 else "menor")
    x = _n((op.get("pos") or {}).get("x_pct"), 50) if isinstance(op.get("pos"), dict) else 50
    if x != 50:
        out.append("mais para a esquerda" if x < 50 else "mais para a direita")
    if op.get("op") == "texto.mudar" and op.get("estilo") == "tarja":
        out.append("com fundo")
    if "altura" in f.lado:
        out.append("mais para cima" if f.lado["altura"] > 0 else "mais para baixo")
    if "som" in f.lado and "muta" not in f.faz:
        out.append("mais alto" if f.lado["som"] > 0 else "mais baixo")
    if "forca" in f.lado:
        out.append("mais forte" if f.lado["forca"] > 0 else "mais fraco")
    if op.get("velocidade"):
        out.append(f"em {op['velocidade']:g}x".replace(".", ","))
    if op.get("fica"):
        out.append("que fica")
    return out if not isinstance(valor, bool) else []


def descrever(op: dict, ctx: dict) -> str:
    """"escrever “BORA” em 4:45", "apagar o texto “DIA 12” (0:01)"."""
    f, nome, it = Feito(op, ctx), op.get("op"), None
    it = f.item or {}
    x = _final(ctx, f.video, f.a) if f.a is not None else None
    em = f" em {_hora(x)}" if x is not None and not op.get("inteiro") else ""
    y = _final(ctx, f.video, f.b) if f.b is not None else None
    faixa = f" de {_hora(x)} a {_hora(y)}" if x is not None and y is not None and int(y) > int(x) else em
    jeito = " ".join([""] + _mais(op, f))
    tipo = {"texto": "o texto", "midia": "", "zoom": "o zoom", "tremor": "a tremida", "replay": "o replay",
        "transicao": "a transição",
            "congelar": "a imagem parada", "velocidade": "a velocidade",
                "raiva": "o efeito de raiva"}.get(it.get("tipo"), "o item")
    alvo = " ".join(w for w in (tipo, f"“{O._curto(it.get('texto') or it.get('nome'))}”" if it.get("texto")
        or it.get("nome") else "") if w)
    if it.get("video") and f.tipo != "musica":
        alvo += f" ({_hora(_final(ctx, it['video'], _n(it.get('inicio'))) or 0)})"
    if nome == "texto.inserir":
        return f"escrever “{O._curto(op.get('texto'), 40)}”{jeito}{em}"
    if nome == "efeito.inserir":
        t = {"zoom": "zoom", "tremor": "uma tremida", "congelar": "a imagem parada", "replay": "replay",
            "transicao": "uma transição",
             "velocidade": "câmera lenta" if _n(op.get("velocidade"), 1) < 1 else "o vídeo acelerado",
                 "raiva": "o efeito de raiva"}
        return f"pôr {t.get(op.get('tipo'), 'o efeito')}{jeito}{em}"
    if nome == "midia.inserir":
        return f"pôr “{O._curto(op.get('nome') or 'som')}”{em}"
    if nome in ("texto.mudar", "efeito.mudar", "midia.mudar"):
        novo = f" para “{O._curto(op.get('texto'), 40)}”" if op.get("texto") else ""
        return f"mudar {alvo}{novo}" + (f": {', '.join(_mais(op, f))}" if _mais(op, f) else "")
    if nome == "item.mover" and "dura" in f.lado and f.anda < 0.05:
        return f"deixar {alvo} por {O._duracao(max(1.0, f.b - f.a))}"
    if nome in ("item.apagar", "item.ligar", "item.mover", "item.copiar"):
        v = {"apagar": "apagar", "mover": "mudar de lugar", "copiar": "copiar"}.get(nome[5:], "ligar"
            if op.get("ligado") else "desligar")
        return f"{v} {alvo if f.tipo != 'musica' else 'a música'}" + (em.replace(" em", " para")
            if nome[5:] in ("mover", "copiar") else "")
    if nome in ("trecho.cortar", "trecho.devolver", "volume.definir", "legenda.esconder", "pausa.mudar",
            "trecho.copiar"):
        g = _n(op.get("ganho_db"))
        v = {"trecho.cortar": "cortar", "trecho.devolver": "devolver o pedaço", "trecho.copiar": "repetir o pedaço",
             "legenda.esconder": "esconder a legenda" if op.get("ligado", True) else "mostrar a legenda",
             "volume.definir": "tirar o som" if g <= -50 else "aumentar o som" if g > 0 else "abaixar o som" if g
                 else "deixar o som normal"}
        return v.get(nome, "mudar a pausa") + faixa
    if nome == "fala.riscar":
        return f"tirar da fala “{O._curto(op.get('texto'), 40)}”{em}"
    if str(nome).startswith("musica."):
        if "som" in f.lado:
            return "deixar a música mais " + ("alta" if f.lado["som"] > 0 else "baixa")
        v = {"inserir": "pôr a música", "apagar": "tirar a música"}.get(nome[7:], "mudar onde a música toca")
        return v + (em if nome == "musica.inserir" else "")
    if nome == "legenda.trocar":
        return f"trocar “{O._curto(op.get('de'))}” por “{O._curto(op.get('para'), 40)}” na legenda"
    if nome == "regra.definir":
        ch, v = str(op.get("chave"))[8:], op.get("valor")
        if ch == "dinheiro":
            return "deixar o dinheiro da legenda" + (jeito or " com R$")
        if isinstance(v, bool):
            t = {"ligada": "a legenda", "fundo": "o fundo da legenda",
                "caixa_alta": "a legenda em maiúsculas"}.get(ch, "a legenda")
            return ("ligar " if v else "tirar ") + t
        if ch == "palavras_por_vez":
            return f"mostrar {_n(v):g} " + ("palavra" if v == 1 else "palavras") + " por vez na legenda"
        return ("deixar a palavra falada da legenda" if ch == "cor_destaque" else "deixar a legenda") + (jeito
                or {"hora": " com as horas", "numeros": " com os números"}.get(ch,
            " em outro estilo")
                                     + (" em algarismo" if v == "algarismo" else " por extenso" if v == "extenso"
                                         else ""))
    if nome == "pausas.definir":
        return {"acelerar": "acelerar as pausas", "cortar": "cortar as pausas"}.get(op.get("jeito"),
            "deixar as pausas como foram gravadas")
    if nome == "formato.definir":
        return "deixar o vídeo " + ("em pé" if op.get("formato") == "vertical" else "deitado")
    if nome == "trecho.mover":
        return ordem_nova([op], ctx)
    s = O.OPS.get(nome, {}).get("rotulo", "fazer a mudança")
    return s + em


def _lista(ops: list, ctx: dict) -> str:
    fr = list(dict.fromkeys(descrever(o, ctx) for o in ops))
    if len(fr) > 3:
        return "; ".join(fr[:2]) + f" e mais {len(fr) - 2} mudanças"
    return fr[0] if len(fr) == 1 else ", ".join(fr[:-1]) + " e " + fr[-1]


# ------------------------------------------------------------------ a conferência
def _parada(r: dict, ctx: dict) -> dict | None:
    """Resposta que não muda nada no projeto: diz que já está assim."""
    x = O.executar(ctx["projeto"], r["ops"], "chat")
    if x["inversas"] or not (x["feitas"] or x["recusadas"]):
        return None
    if x["recusadas"]:
        return {**r, "tipo": "info", "ops": [], "ir_para": None, "regra": None, "botoes": [],
            "resumo": x["recusadas"][0]["motivo"]}
    limite = ""
    for o in r["ops"]:
        for k, (lo, hi) in {"tamanho": (40, 250), "velocidade": (0.25, 16), "volume_db": (-60, 12), "valor": (
                (40, 200) if o.get("chave") == "legenda.tamanho" else (5, 95))}.items():
            if _n(o.get(k), None) in (lo, hi):
                limite = " Não dá para passar disso."
        if o.get("op") == "musica.mudar" and o.get("volume") in ("baixo", "alto"):
            limite = " Esse já é o volume mais " + ("baixo." if o["volume"] == "baixo" else "alto.")
    return {**r, "tipo": "info", "ops": [], "ir_para": None, "regra": None, "botoes": [],
            "resumo": f"Já está assim, então não mudei nada ({_lista(r['ops'], ctx)}).{limite}"}


def _ja_dito(d: tuple, resumo: str) -> bool:
    """A pergunta do intérprete já fala disso ("não dá para fazer devagar", "Deixar só de 1:00 a 1:10")?"""
    ditas = re.findall("“(.+?)”", d[1])
    return not d[1] or " ".join(V.norma_frase(d[1])) in resumo or "vale para o vídeo todo" in d[
                1] and "video todo" in resumo or d[
                0] == "momento" and resumo.startswith("deixar so ") or d[0] == "sobra" and bool(ditas) and all(
        w[:5] in resumo for x in ditas for w in V.norma_frase(x))


def _perguntar(r: dict, dv: list, ctx: dict) -> dict:
    if r["tipo"] == "confirmar":
        dv = [d for d in dv if d[3] != "prova"]            # já é cartão: a falta de prova não acrescenta nada
        resumo = " ".join(V.norma_frase(r.get("resumo") or ""))
        dv = [d for d in dv if not _ja_dito(d, resumo)]
        if not dv:
            return r
    if any(b.get("id") == "mirar" for b in r.get("botoes") or []):      # já avisou que foi no meio da imagem
        dv = [d for d in dv if d[0] not in ("momento", "sobra")]
        if not dv:
            return r
    motivos = list(dict.fromkeys(d[1] for d in dv if d[1]))[:2]
    duvida = " ".join(m + "." for m in motivos)
    if r["tipo"] == "confirmar":                           # já era pergunta: só ganha o que ficou de fora
        base = re.sub(r"\s*(Posso \w+|Faço assim|Faço isso)\?$", "", str(r.get("resumo") or "")).rstrip("?. ")
        return {**r, "resumo": f"{base}. {duvida} Faço assim?" if base else r.get("resumo"),
            "botoes": r.get("botoes") or list(BOTOES)}
    apagar = next((d for d in dv if d[0] == "apagar"), None)
    if apagar:
        nega = apagar[1]
        return {**r, "tipo": "nao_sei", "ops": [], "ir_para": None, "regra": None, "botoes": [],
                "resumo": ("Não tirei nada, porque você disse para deixar isso. Me diga só o que é para tirar."
                            if apagar[3] == "poupado" else "Tudo bem, não tirei nada." if nega else
                           f"Não mexi em nada. Se é para {_lista([apagar[2].op], ctx)}, é só me pedir.")}
    return {**r, "tipo": "confirmar", "resumo": f"Entendi: {_lista(r['ops'], ctx)}. {duvida} Faço assim?",
        "botoes": list(BOTOES)}


def _boa(r) -> bool:
    return isinstance(r, dict) and r.get("tipo") in ("aplicado", "confirmar") and isinstance(r.get("ops"),
        list) and bool(r["ops"]) \
        and all(isinstance(o, dict) and o.get("op") in O.OPS for o in r["ops"])


def _conferir_varios(frase: str, r: dict, ctx: dict) -> dict:
    partes = list(r["partes"])
    boas = [k for k, p in enumerate(partes) if _boa(p)]
    if not boas:
        return r
    dv = duvidas(frase, [o for k in boas for o in partes[k]["ops"]], ctx)
    if len(boas) < len(partes):                            # a parte que ficou sem fazer já está dita no cartão dela
        if not re.search(r"[,;.\n]| (e|mas|depois|dps|ai|a[ií]|tamb[eé]m|mais|com) ", frase.lower()) and not dv:
            # um pedido só que saiu em pedaços: o resto muda o sentido dele
            f = Feito(partes[boas[-1]]["ops"][0], ctx)
            dv = [("verbo", "O resto da frase eu não entendi", f, "")]
        dv = [d for d in dv if d[0] in ("apagar", "sentido", "texto") or d[0] in ("verbo", "objeto") and d[2]
            and d[3] != "outra"]
        dv += [d for d in _sem_prova(Leitura(frase, [Feito(o, ctx) for k in boas for o in partes[k]["ops"]], ctx))
                if d[2]]
    # "escreve X e bota Y": Y não ficou de fora do texto, é outro pedido
    apos = re.search(r"(?i)(?:,| e | depois )(.*)$", frase)
    dv = [d for d in dv if not (d[1].startswith("Ficou de fora do texto") and apos and set(V.norma_frase(d[1].split(
        ":")[1])) <= {x for t in V.pedacos(apos.group(1)) for x in (t.c, t.n)})]
    dono = {id(o): k for k in boas for o in partes[k]["ops"]}
    for k in boas:
        p = partes[k]
        parada = _parada(p, ctx) if p["tipo"] == "aplicado" else None
        meus = [d for d in dv if d[2] and dono.get(id(d[2].op)) == k or not d[2] and k == boas[-1]]
        partes[k] = parada or (_perguntar(p, meus, ctx) if meus else p)
    return {**r, "partes": partes}


# ------------------------------------------------------------------ freio: frase que não pode sair direto
_MENOS = re.compile(
    r" (?:menos|exceto|salvo|tirando|poupando|com excecao d[aeo]s?|sem ser|a nao ser|fora(?= (?:o|a|os|as|esse|essa) )|"
    r"(?:mas |e |so |mas so )?(?:nao|n)(?= (?:o|a|os|as|esse|essa|mexe|tira|apaga) )|"
    r"(?:mas|e|so|mas so|e so) (?:deixa|mantem|fica|ficam|guarda|preserva|quero|sobra)(?: so| com)?|"
    r"(?:deixa|deixando|fica|ficando|mantem|mantendo|sobra|sobrando) (?:so|somente|apenas)) (.+?) $")
_ABERTO = re.compile(r" (tudo|resto|restante|menos|exceto|so|somente|apenas|etc|que mais|outros?|outras?|tal|coisas) ")
_TIRAR = {"tirar", "cortar", "mutar", "esconder", "apagar"}
_TIPO = {"titulo": "texto", "tremida": "tremor", "som": "midia", "meme": "midia", "emoji": "midia", "imagem": "midia",
         "lento": "velocidade"}
_POS = {"primeiro": 0, "primeira": 0, "segundo": 1, "segunda": 1, "terceiro": 2, "terceira": 2, "quarto": 3,
        "quinto": 4, "penultimo": -2, "ultimo": -1,
        "ultima": -1, **{w: k - 1 if k > 0 else k for w, k in V.ORDINAIS.items() if w not in ("segunda", "terceira")}}


def _coisas(ctx: dict) -> list:
    """Tudo o que se apaga, na ordem do vídeo: (id, tipo, texto ou nome, operação)."""
    proj = ctx["projeto"]
    itens = sorted(proj.get("itens") or [], key=lambda x: A.para_final(ctx, x.get("video"), _n(x.get("inicio"))) or 0.0)
    return [(x["id"], str(x.get("tipo")), str(x.get("texto") or x.get("nome") or ""), {"op": "item.apagar", "id": x[
                "id"]})
            for x in itens] + [(m["id"], "musica", str(m.get("nome") or ""), {"op": "musica.apagar", "id": m["id"]})
                               for m in proj.get("musicas") or []]


def _tipos(ws: list) -> set:
    objs = {V.OBJETO.get(w) or V.OBJETO.get(w.rstrip("s")) for w in ws} - {None}
    return {_TIPO.get(o, o) for o in objs} | (set(O.EFEITOS) if {"efeito", "efeitos"} & set(ws) else set())


def _quais(dito: str, de: list) -> list:
    """Das coisas de `de`, as que "o do preço", "R$ 40", "o meta batida", "os zooms", "o último" nomeiam."""
    ws = V.norma_frase(dito)
    nome = {w for w in ws if w not in V.ENCHE | V.ARTIGO and (len(w) > 2 or w.isdigit())}
    num = {w for w in ws if w.isdigit()}
    por_nome = [x for x in de if nome & set(V.norma_frase(x[2])) and (not num or num & set(re.findall(r"\d+", x[2])))]
    if por_nome or num:                                    # "o meta batida" é o texto, e não a música "batida calma"
        nota = [len(nome & set(V.norma_frase(x[2]))) for x in por_nome]
        return [x for x, k in zip(por_nome, nota) if k == max(nota)]
    if {"preco", "precos", "valor", "valores", "dinheiro", "grana", "reais"} & set(ws):
        return [x for x in de if re.search(r"R\$|\d+ ?(reais|conto)", x[2])]
    tipos = _tipos(ws)
    alvo = [x for x in de if x[1] in tipos] if tipos else list(de)
    k = next((_POS[w] for w in ws if w in _POS), None)
    if k is not None:
        return [alvo[k]] if alvo and -len(alvo) <= k < len(alvo) else []
    return alvo if tipos else []


def _dizer(xs: list, ctx: dict) -> str:
    """Os nomes, todos: o que sai e o que fica não se resume em "e mais 2"."""
    ns = [re.sub(r"^(apagar|tirar) ", "", descrever(x[3], ctx)) for x in xs]
    return ", ".join(ns[:-1]) + " e " + ns[-1] if len(ns) > 1 else "".join(ns)


def _cartao(texto: str, ops: list) -> dict:
    return {**_VAZIA, "tipo": "confirmar", "resumo": texto, "ops": ops, "opcoes": [], "partes": [], "botoes": list(
                BOTOES)}


def _qual_e(texto: str, frase: str, ctx: dict) -> dict:
    return {**_VAZIA, "tipo": "completar", "pergunta": texto, "ops": [], "opcoes": [], "partes": [], "botoes": [],
                "guardado": {
        "frase": frase, **{c: ctx.get(c) for c in ("agulha", "selecionado", "ultimo")}}}


def _de_tirar(o: dict) -> bool:
    return str(o.get("op")).endswith((".apagar", ".cortar", ".riscar", ".esconder")) or o.get(
        "op") == "volume.definir" and _n(o.get("ganho_db")) < -40 or o.get("op") == "regra.definir" and not o.get(
                "valor")


def _excecao(frase: str, n: str, ops: list, ctx: dict) -> dict | None:
    """"tira os textos menos o do preço": cartão com o que sai e o que fica, ou pergunta o que o fica."""
    n = re.sub(r"^( pode)?( \w+) fora ", r"\1\2 ", n)      # "tira fora os textos"
    v = re.search(r"(?i)^(.+), ([oa]s? [^,]+?) n[aã]o[.!]?$", frase)            # "tira os textos, o preço não"
    m = None if v else _MENOS.search(n)
    so = re.search(r" (?:deixa|fica|mantem|quero) (?:so |somente |apenas )?(.+?) e "
            r"(?:tira|apaga|remove|limpa|corta)\w* "
                   r"(?:o resto|o restante|tudo|os? outros?|as? outras?) $", n)
    if not (v or m or so):
        return None
    antes, x = ("tudo", so.group(1)) if so else (" ".join(V.norma_frase(y)) for y in v.groups()) if v else (
        n[:m.start()].strip(), m.group(1))
    outro = (r" (mais|menos|maior|menor|em|com|sem|parad\w+|parte|pedaco|comeco|"
             r"inicio|fim|final|fala|video|quando|" + "|".join(
                V.CORES) + r"|\d+ \d+) ")
    if re.search(outro, f" {x} ") or re.search(r" (que|nao|video|parte) ", f" {antes} ") or any(
            str(o.get("op")).startswith(("trecho.", "fala.")) for o in ops):
        # "… e deixa a legenda maior", "corta tudo menos a parte do bolo"
        return None
    todas = _coisas(ctx)
    base = _quais(antes, todas) if _tipos(antes.split()) else todas if " tudo " in f" {antes} " else []
    fica = _quais(x, base) or _quais(x, todas)
    sai = [y for y in base if y not in fica]
    if not fica and base and (len(base) > 1 or re.search(r" (tudo|todos|todas|os|as) ", f" {antes} ")):
        return _qual_e(f"Não achei o que é para deixar. O que fica? Tem: {_dizer(base, ctx)}.", antes + " menos …", ctx)
    if not fica or not base:
        return None
    return _cartao(f"Entendi: tirar {_dizer(sai, ctx)}. Fica: {_dizer(fica, ctx)}. Faço assim?", [y[
                3] for y in sai]) if sai else {
        **_VAZIA, "tipo": "info", "ops": [], "opcoes": [], "partes": [], "botoes": [],
        "resumo": "Só tem o que você disse para deixar. Não mexi em nada."}


def freio(frase: str, r: dict, ctx: dict) -> dict:
    """Última porta, para QUALQUER frase. Tirar citando duas coisas, "tudo", "menos", "só" ou "resto" é sempre
    cartão. Coisa citada que ficou de fora também. Texto descrito em vez de ditado vira pergunta."""
    partes = r["partes"] or [r]
    feitas = [o for x in partes if x["tipo"] in ("aplicado", "confirmar") for o in x["ops"]]
    ops = [o for x in partes for o in x["ops"]]
    n = " " + " ".join(V.norma_frase(re.sub(r"[\"“].*?[\"”]", " ", frase))) + " "
    verbos = {V.ACAO[w] for w in n.split() if w in V.ACAO}
    if " sem " in n and not verbos - {"deixar"}:
        verbos = {"tirar"}                                 # "deixa sem texto"
    menos = _excecao(frase, n, ops, ctx) if verbos & _TIRAR and r["tipo"] not in ("protegido", "nao_da") else None
    if menos:
        return menos
    direto = any(x["tipo"] == "aplicado" and x["ops"] for x in partes)
    so_tira, tirados = verbos - {"deixar"} <= _TIRAR, sum(map(_de_tirar, ops))
    aberto = re.sub(r"^( \w+) (?:so|somente|apenas)(?= )", r"\1", n) if len(feitas) == 1 and n.split()[
        0] in V.ACAO and V.ACAO[n.split()[0]] in _TIRAR else n     # "tira só a buzina": é uma coisa só, e foi ela
    if direto and tirados and verbos & _TIRAR and (
            _ABERTO.search(aberto) or _MENOS.search(n) or tirados > 1 or so_tira and len(partes) > 1):
        # "escreve OI e tira tudo": só a parte de tirar vira cartão
        if not so_tira or not all(map(_de_tirar, feitas)):
            return {**r, "partes": [_so_cartao(x, ctx) for x in r["partes"]]} if r["partes"] else _so_cartao(r, ctx)
        nota = " Se sai mais alguma coisa, diga o nome." if re.search(
            r" (tudo|resto|restante|etc|que mais|outr[oa]s?|tal|coisas) ", n) else ""
        nomes = f"tirar {_dizer([(0, 0, 0, o) for o in feitas], ctx)}" if all(
            str(o["op"]).endswith(".apagar") for o in feitas) else _lista(feitas, ctx)
        return _cartao(f"Entendi: {nomes}.{nota} Faço assim?", feitas)
    falta = _de_fora(frase, n, ops + [o for x in partes if x["opcoes"] for o in x["opcoes"][0]["ops"]],
                ctx) if direto else ""
    if falta:
        r = {**r, "partes": [_so_cartao(x, ctx, falta) for x in r["partes"]]} if r["partes"] else _so_cartao(r, ctx,
                falta)
    return _manda_no_cartao(frase, _descrito(frase, n, _no_que_existe(frase, n, r, ctx), ctx), ctx)


# ------------------------------------------------------------------ palavras que mandam
# Lista fechada: cada uma tem de ter virado campo da operação (qual vídeo, qual item, quantos, onde, o que fica de fora)
_ORD = (r"(?:primeir[oa]|segund[oa]|terceir[oa]|quart[oa]|quint[oa]|sext[oa]|setim[oa]|oitav[oa]|non[oa]|decim[oa]|"
        r"vigesim[oa]|(?:ante)?penultim[oa]|ultim[oa]|proxim[oa]|anterior|\d{1,2}[oa])")
_QTD = {"dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10}
_PONTA = {"comeco": 0, "comecinho": 0, "inicio": 0, "comecos": 0, "inicios": 0, "fim": 2, "final": 2, "finalzinho": 2,
          "finais": 2, "meio": 1, "meios": 1, "metade": 1}
_DA_TELA = r"(da |do )?(tela|imagem|quadro|canto|texto|legenda)"


class _Onde:
    """Onde as operações caem: vídeos, itens e tempos, para conferir com o que a frase manda."""

    def __init__(self, ops: list, ctx: dict):
        self.ctx, self.ops, proj = ctx, ops, ctx["projeto"]
        self.ordem = A.ordem_dos_videos(proj)
        trechos = {t.get("id"): t for t in proj.get("trechos") or []}
        musicas = {m.get("id"): m for m in proj.get("musicas") or []}
        self.vids, self.tempos, self.ids, self.geral, self.falas = [], [], [], False, []
        for o in ops:
            it = O.item(proj, o.get("id")) or musicas.get(o.get("id")) or {}
            v = o.get("video") or it.get("video") or (trechos.get(o.get("trecho")) or {}).get("video")
            if o.get("id"):
                self.ids.append(o["id"])
            if o.get("inteiro") or not v or o["op"].startswith(("regra.", "pausas.", "projeto.")):
                self.geral = True
                continue
            self.vids.append(v)
            a, b = o.get("inicio", it.get("inicio")), o.get("fim", it.get("fim"))
            if a is not None:
                fa, fb = A.para_final(ctx, v, _n(a)), A.para_final(ctx, v, max(_n(a), _n(b, _n(a)) - 0.06))
                self.tempos.append((v, _n(a), _n(b, _n(a)), fa, fb))

    def pontas(self, v: str) -> tuple:
        ts = [t for t in self.ctx["projeto"].get("trechos") or [] if t.get("video") == v]
        return (min(_n(t.get("inicio")) for t in ts), max(_n(t.get("fim")) for t in ts)) if ts else (0.0, 0.0)

    def na_ponta(self, qual: int, v: str = "") -> bool:
        """Alguma operação cai no começo (0), no meio (1) ou no fim (2) do vídeo `v` ou da montagem toda?"""
        for w, a, b, fa, fb in self.tempos:
            if v and w != v:
                continue
            ini, fim = self.pontas(v) if v else (0.0, A.total(self.ctx))
            x, y = (a, b) if v else (fa, fb)
            if x is None or y is None:
                x, y = (x if x is not None else y), (y if y is not None else x)
            if x is None:
                continue
            if qual == 0 and x - ini < 6 or qual == 2 and fim - y < 8 or qual == 1 and abs((x + y) / 2 - (
                    ini + fim) / 2) < max(6.0, 0.17 * (fim - ini)):
                return True
        return False


def _ditos_de_video(n: str, ordem: list) -> list:
    """Os vídeos que a frase cita por número ou posição (id, ou None se não existe)."""
    out = []
    for k in _numeros_de_video(n):
        out.append(ordem[k] if -len(ordem) <= k < len(ordem) else None)
    return out


def _numeros_de_video(n: str) -> list:
    ks = [int(x) - 1 for x in re.findall(r" videos? (\d+)(?= )", n)]
    ws = n.split()
    for k, w in enumerate(ws):
        if w not in ("video", "videos"):
            continue
        j, liga = k - 1, {"e", "o", "a", "do", "da", "no", "na", "os", "dos", "nos", "em", "ou"}
        while j >= 0 and (ws[j] in _POS or ws[j] in liga):
            ks += [_POS[ws[j]]] if ws[j] in _POS else []
            j -= 1
        j = k + 1
        while j < len(ws) and ws[k + 1] in ("e", "ou") and (ws[j] in _POS or ws[j] in liga):
            ks += [_POS[ws[j]]] if ws[j] in _POS else []
            j += 1
    return ks


def _limpa_o_dito(frase: str, ops: list, ctx: dict) -> str:
    """A frase sem o texto a escrever, a fala citada e os nomes: nada disso manda."""
    if re.search(r"[a-zà-ú]", frase):
        frase = re.sub(r"\b(?:\d+[ªº°] )?[A-ZÀ-Ú]{2,}(?:[ ,]+[A-ZÀ-Ú\d]+)*\b", " ¤ ", frase)
    frase = re.sub(r"[\"“].*?[\"”]", " ¤ ", frase)
    n = " " + " ".join(V.norma_frase(frase)) + " "
    fora = [o.get(c) for o in ops for c in ("texto", "de", "para", "nome") if isinstance(o.get(c), str)]
    fora += [str(x[2]) for x in _coisas(ctx) if len(x[2]) > 3 and x[2].isupper() is False and " " in x[2]]
    fora += [s["q"]["ancora"].get("texto") for s in A.ler(V.pedacos(frase, A.palavras_ditas(ctx)), ctx)
             if s["q"]["tipo"] == "ponto" and s["q"]["ancora"].get("em") in ("fala", "cena") and not s["q"].get("fraca")
             and A.ditas(ctx, s["q"]["ancora"].get("texto") or "")]
    for x in fora:
        w = " ".join(V.norma_frase(x or ""))
        if w and not re.fullmatch(
                _ORD + r"( (fala|frase|video|parte|vez))?|comeco|meio|fim|final|antes|depois|cada|tod[oa]s?|so", w):
            n = n.replace(f" {w} ", " ¤ ")
    return n


def _ordem_sem_dono(n: str, w: _Onde, citados: list) -> str:
    itens = [x for x in w.ctx["projeto"].get("itens") or [] if x.get("inicio") is not None]
    for m in re.finditer(r" (\w+ )?(" + _ORD + r")( \w+)?(?= )", n):
        antes, dito, seg = (m.group(1) or "").strip(), m.group(2), (m.group(3) or "").strip()
        if re.fullmatch(r"\d+|um|uma|meio|cada|por|de", antes) and dito in ("segundo", "primeira") or (
                seg in ("feira", "meia", "hora", "segundos", "minutos", "minuto") or seg.isdigit()):
            continue                                       # "um segundo antes", "de primeira", "segunda-feira"
        if seg == "¤" and any(-len(fs) <= _POS.get(dito, 99) < len(fs) and any(abs((t[3] or 0) - fs[_POS[
                dito]]) < 2.1 for t in (
                w.tempos)) for fs in w.falas):
            continue                                       # "no último olha isso": é a última vez que ele fala isso
        if seg in ("vez", "vezes") or m.start() == 0 and V.ACAO.get(seg):
            continue                                       # "a primeira vez que eu falo": quem confere é o momento
        k = _POS.get(dito, {"segunda": 1, "terceira": 2, "quarta": 3, "quarto": 3, "sexto": 5, "sexta": 5, "quinta": 4,
                            "penultima": -2}.get(dito))
        if seg in ("fala", "frase", "falas", "frases"):
            v = next((x for x in citados if x), None)
            fs = [f for x in ([v] if v else w.ordem) for f in A.frases_do_video(w.ctx, x)]
            f = fs[k] if k is not None and -len(fs) <= k < len(fs) else None
            if f and w.tempos and all(t[0] == f["video"] and abs(t[1] - f["inicio"]) < 1.0 and t[2] < f["fim"] + 6
                                      for t in w.tempos):
                continue
            return f"{dito} {seg}"
        if seg in ("video", "videos") or not seg or not (V.OBJETO.get(seg) or V.REACAO.get(seg)) and k is not None and (
                " video" in n and seg in ("e", "do", "no", "com", "por", "mais", "bem", "todo", "inteiro", "ate",
                        "em")):
            if any(str(o["op"]) in ("trecho.mover", "trecho.copiar") for o in w.ops) and k is not None:
                continue
            alvo = w.ordem[k] if k is not None and -len(w.ordem) <= k < len(w.ordem) else None
            if alvo and alvo in w.vids:
                continue
            if alvo and set(w.vids) == set(w.ordem) - {alvo} and re.search(
                    r" (menos|exceto|fora|tirando|salvo|a nao ser|sem ser) (\w+ ){0,2}" + dito + " ", n):
                continue                                   # "todos menos o segundo", e ele ficou mesmo de fora
            return f"{dito} {seg}".strip()
        tipos = _tipos([seg]) or ({"midia"} if V.REACAO.get(seg) else set())
        fila = sorted((x for x in itens if x.get("tipo") in tipos and (not citados or x.get("video") in citados)
                       and (seg not in V.REACAO or V.REACAO.get(seg) == V.REACAO.get(V.norma(str(x.get(
                           "nome") or "").split(" ")[0]), V.REACAO.get(seg)))),
                      key=lambda x: A.para_final(w.ctx, x.get("video"), _n(x["inicio"])) or 0.0)
        if tipos and k is not None and -len(fila) <= k < len(fila) and fila[k]["id"] in w.ids:
            continue
        if re.search(rf" {dito} (\d+|{'|'.join(_QTD)}) (segundos?|minutos?) ", n) or seg in ("segundos", "minutos",
                "minuto"):
            continue
        return f"{dito} {seg}"
    return ""


def _quantos_sem_dono(n: str, w: _Onde) -> str:
    if any(o.get("tipo") == "transicao" for o in w.ops) and " entre " in n:
        return ""                                          # "entre todos os vídeos": uma por emenda
    total = len(w.ordem)
    m = re.search(r" (?:os |as |nos |nas |dos |das |em |ambos )?((?:os )?(\w+) videos) ", n)
    q = _QTD.get(m.group(2)) if m else None
    cobre = len(set(w.vids))
    if q and (q != total or not w.geral and cobre != q):
        return m.group(1)
    if re.search(r" (amb[oa]s( os)?|cada( um d?os)?|todos os|todo|todos) videos? ",
                n) and not w.geral and cobre < total:
        return re.search(r" ((amb[oa]s( os)?|cada( um d?os)?|todos os|todo|todos) videos?) ", n).group(1)
    if " entre os videos " not in n and re.search(
                r" (?:n|d)?os (videos(?! \d)|comecos|inicios|finais|meios) | todos os (comecos|inicios|finais) ",
                        n) and (
            not w.geral and cobre < total):
        return re.search(r" (?:n|d)?((?:todos )?os (?:videos|comecos|inicios|finais|meios)) ", n).group(1)
    if re.search(r" video (todo|inteiro) | todo o video ", n) and not w.geral and w.tempos:
        if not all(abs(a - w.pontas(v)[0]) < 1 and abs(b - w.pontas(v)[1]) < 1.5 for v, a, b, _x, _y in w.tempos):
            return "vídeo todo"
    m = re.search(r" ((?:(\w+) )?(primeir|ultim|penultim)[oa]s(?: (\w+))?) ", n)
    if m and m.group(4) not in _QTD and not (m.group(4) or "").isdigit() and m.group(4) not in ("segundos",
                "minutos", "segundo"):
        q = _QTD.get(m.group(2) or "", int(m.group(2)) if (m.group(2) or "").isdigit() else 0)
        certos = w.ordem[:q] if m.group(3) == "primeir" else w.ordem[-q:]
        if m.group(4) not in ("video", "videos") or not q or w.geral or set(w.vids) != set(certos):
            return " ".join(x for x in (m.group(2) if q else "", m.group(3) + m.group(1).split(m.group(3))[1]) if x)
    m = re.search(r" (?:os|as|nos|nas|dos|das) (dois|duas|tres|quatro|cinco)(?= (\w+) | $)", n)
    if m and not re.match(r"(segundos?|minutos?|videos?|vezes|primeir|ultim)", m.group(2) or ""):
        if len(set(w.ids)) != _QTD[m.group(1)] and cobre != _QTD[m.group(1)]:
            return f"{m.group(1)} {m.group(2) or ''}".strip()
    m = re.search(r" (tod[oa]s) (?:[oa]s )?(\w+) ", n)
    if m and (tp := _tipos([m.group(2)]) or ({"midia"} if V.REACAO.get(m.group(2)) else set())) and w.ids:
        if len(set(w.ids)) < sum(x.get("tipo") in tp for x in w.ctx["projeto"].get("itens") or []) and not re.search(
                r" (menos|exceto|so|do|da|video|em|no|na) ", n):
            return m.group(1)
    m = re.search(r" nenh?um[a]? (\w+) ", n)
    if m and not any(map(_de_tirar, w.ops)):
        return "nenhum"
    m = re.search(r" (?:deixa|fica|mantem|quero) (?:so|somente|apenas) [oa]s? (\w+)|^ (?:so|somente|apenas) [oa]s? "
            r"(\w+) ", n)
    if m and not any(map(_de_tirar, w.ops)) and not w.vids[1:]:
        return "só"
    m = re.search(r" (?:so|somente|apenas) (?:n[oa]s?|ness[ea]|em|aqui|quando|ate|de) ", n)
    return "só" if m and w.geral and not any(o.get("inicio") is not None for o in w.ops) else ""


def _lugar_sem_dono(n: str, w: _Onde, citados: list, le) -> str:
    vs = [v for v in citados if v]
    todos = bool(re.search(r" (cada|ambos|todos os|os \w+|dos|nos) (videos?|comecos|finais) ", n))
    for m in re.finditer(r" (\w+ )?(comec\w+|inicios?|fi[mn]\w*|meios?|metade)(?= (\w+ )?(\w+)?)", n):
        dito = m.group(2)
        if dito not in _PONTA or re.match(r"(de semana|das contas|do (dia|mes|ano|expediente)|feliz)", n[m.end() + 1:]):
            continue
        resto = n[m.end() + 1:]
        if (m.group(1) or "").strip() in ("e", "por") and dito in ("fim", "final") and V.ACAO.get(resto.split(" ")[0]):
            continue
        if any(o.get("chave") == "legenda.altura" for o in w.ops):
            continue                                       # "legenda no meio": é o lugar na imagem
        qual = _PONTA[dito]
        if qual == 1 and not re.match(r"(d[oe]s? |de cada |de todos os |de ambos (os )?)video|del[ea]|dess[ea]",
                resto) and (
                re.match(_DA_TELA, resto) or any("pos" in o or o["op"].endswith(".mudar") for o in w.ops) or re.search(
                r" (texto|legenda|titulo|emoji) (\w+ )?(bem )?no meio ", n)):
            continue                                       # "no meio da tela": lugar na imagem
        dono = re.match(r"d[aoe]s? (\w+)", resto)
        if dono and dono.group(1) not in ("video", "videos", "cada", "todos", "ambos", *_QTD, *_POS, "ultima",
                "segunda") and not (
                dono.group(1).isdigit()) and (V.OBJETO.get(dono.group(1), "video") != "video" or dono.group(1) in (
                        "fala", "frase")):
            if not any(o["op"].startswith("musica.") for o in w.ops) or dono.group(1) != "musica":
                return f"{dito} d{resto[1]} {dono.group(1)}"
            continue
        if w.geral and not w.tempos:
            if any(o["op"] in ("trecho.mover", "trecho.dividir", "trecho.copiar") for o in w.ops):
                continue
            return dito
        if any(o["op"].startswith(("trecho.mover", "trecho.copiar", "musica.")) for o in w.ops):
            continue
        if qual == 1 and w.tempos:                         # "do meio até o fim": começa no meio; "no meio": só ali
            v0, a0, b0, fa, fb = w.tempos[0]
            ini, fim = w.pontas(v0) if vs or len(w.ordem) == 1 else (0.0, A.total(w.ctx))
            a1, b1 = (a0, b0) if vs or len(w.ordem) == 1 else (_n(fa), _n(fb))
            perto = max(6.0, 0.17 * (fim - ini))
            antes = (m.group(1) or "").strip()
            v2, _a, b2, _f, fb2 = w.tempos[-1]
            i2, f2 = w.pontas(v2) if vs or len(w.ordem) == 1 else (ini, fim)
            if " ate " in f" {resto}" and abs(a1 - (ini + fim) / 2) < 3 or re.search(r" ate [oa]$", n[:m.start(
                        2) - 1]) and abs(
                    (b2 if vs or len(w.ordem) == 1 else _n(fb2)) - (i2 + f2) / 2) < 3:
                return "…"                                 # o meio está certo: só confere no cartão
            if " ate " in f" {resto}" and antes in ("do", "da", "no") and abs(a1 - (
                        ini + fim) / 2) > perto or re.search(
                    r" ate [oa]$", n[:m.start(2) - 1]) and abs(b1 - (ini + fim) / 2) > perto or b1 - a1 > 0.6 * (
                                fim - ini) > 6:
                return dito
        if w.tempos and not (all(w.na_ponta(qual, v) for v in (vs or (w.ordem if todos else []))) if vs or todos
                else w.na_ponta(
                qual) or any(w.na_ponta(qual, v) for v in set(w.vids) if len(w.ordem) > 1 and re.search(
                        r" del[ea] | dess[ea] ", n))):
            return dito
    m = re.search(r" ((?:antes|depois) d[oa]s? (?:comeco|inicio|fim|final|meio)) ", n)
    if m and w.tempos and not re.search(r" (\d+|um|dois|tres|cinco|dez) (segundos?|minutos?) (antes|depois) ", n):
        return m.group(1)
    for x in w.ctx["projeto"].get("itens") or []:          # "depois do ANTES", "antes do QUE PEIXE"
        nome = str(x.get("texto") or "")
        m = re.search(r"(?i)\b(antes|depois) d[oa] (?:texto |t[ií]tulo )?[\"“]?(?-i:" + re.escape(nome) + r")(?!\w)",
                le.frase) if len(
            nome) > 1 else None
        t = A.para_final(w.ctx, x.get("video"), _n(x.get("inicio"))) if m else None
        if m and w.tempos and x.get("id") not in w.ids and (t is None or not any((y[3] or 0) >= t - 0.5 if m.group(
                1).lower() == "depois" else (y[3] or 0) <= t + 0.5 for y in w.tempos) or not any(
                    abs((y[3] or 0) - t) < 15 for y in w.tempos)):
            return m.group(1).lower() + " do"
    m = re.search(r" (antes|depois) d[aeo]s? (\w+)", n)
    if m and not re.match(r"\d|¤|um|dois|tres|cinco", m.group(2)) and w.tempos and m.group(2) not in ("video",
                "tudo", "isso"):
        nome = [x for x in _coisas(w.ctx) if m.group(2) in V.norma_frase(x[2]) or V.REACAO.get(m.group(2))
                and V.REACAO.get(
            m.group(2)) in {V.REACAO.get(y) for y in V.norma_frase(x[2])} or _tipos([m.group(2)]) & {x[1]}]
        t = [f for x in nome for it in [O.item(w.ctx["projeto"], x[0])] if it for f in [A.para_final(
            w.ctx, it.get("video"), _n(it.get("inicio")))] if f is not None and x[0] not in w.ids]
        ditas = [o["final"] for o in A.ditas(w.ctx, m.group(2)) if o.get("final") is not None]
        depois = m.group(1) == "depois"
        certo = any((x[3] or 0) >= y - 0.5 if depois else (x[3] or 0) <= y + 0.5 for x in w.tempos for y in t + ditas)
        if not certo:
            return f"{m.group(1)} d{n[m.end(1) + 2]} {m.group(2)}"
    if re.search(r" ate ", n) and w.tempos and not any(q["tipo"] == "faixa" for _i, _j,
                q in le.quandos) and not re.search(
            r" ate (que|la|mais|agora|entao) ", n):
        if not re.search(r" ate (o )?(fim|final) ", n) or not w.na_ponta(2) and not any(w.na_ponta(2, v) for v in set(
                w.vids)):
            return "até"
    if re.search(r" entre ", n) and not any(o.get("tipo") == "transicao" for o in w.ops) and not any(
            q["tipo"] == "faixa" for _i, _j, q in le.quandos):
        return "entre"
    if w.geral and not w.tempos and re.search(r" (aqui|ali)(?! (no|na|em)) ", n) and any(
            o["op"].startswith(("regra.", "musica.")) for o in w.ops):
        return "aqui" if " aqui " in n else "ali"
    return ""


def _excecao_sem_dono(n: str, w: _Onde) -> str:
    m = re.search(r" (menos|exceto|a nao ser|fora) ((?:[oa]s?|n[oa]s?|em|quando|ess[ea]|aquel[ea]) .+)$", n)
    if m and not (m.group(1) == "fora" and not re.search(r" (tudo|tod[oa]s) ", n)):
        fora = [v for v in _ditos_de_video(f" {m.group(2)} ", w.ordem) if v]
        if fora:
            if w.geral or set(fora) & set(w.vids) or set(w.ordem) - set(fora) - set(w.vids):
                return m.group(1)
        elif not any(map(_de_tirar, w.ops)) and not re.search(r" (voz|musica) ", m.group(2)):
            return m.group(1)
    m = re.search(r" sem (?:o |a |os |as |nenhum |nenhuma )?(\w+) ", n)
    obj = V.OBJETO.get(m.group(1)) if m else None
    if obj and obj != "cor" and not any(_de_tirar(o) or o.get("valor") is False or o["op"].startswith("pausas.")
                or isinstance(
            o.get("valor"), dict) for o in w.ops):
        return f"sem {m.group(1)}"
    return ""


def palavra_sem_dono(frase: str, ops: list, ctx: dict) -> str:
    """A palavra que manda e que nenhuma operação usou. "" = tudo o que a frase manda virou campo."""
    if not ops:
        return ""
    for o in ops:                                          # "…e tremida no primeiro" virou texto: era outro pedido
        t = V.norma_sp(o.get("texto") or "") if o["op"] == "texto.inserir" and str(o.get("texto")).islower() else ""
        m = re.search(r"\b(?:n[oa]s?|em) (" + _ORD + r"|comeco|inicio|meio|fim|final|cada|todos)\b", t)
        if m and not re.search(r"[\"“]", frase) and any(V.OBJETO.get(x) or V.REACAO.get(x)
                or x in V.ACAO for x in t.split()):
            return m.group(1)
    n, w = _limpa_o_dito(frase, ops, ctx), _Onde(ops, ctx)
    n = re.sub(r" mais ou menos | (e|um|uma) mei[oa](?= )|(?<=\d) e mei[oa] | mei[oa] (segundo|minuto|hora) ", " ", n)
    w.falas = [[_n(o.get("final")) for o in A.ditas(ctx, s["q"]["ancora"].get("texto") or "")] for s in A.ler(V.pedacos(
        frase, A.palavras_ditas(ctx)), ctx) if s["q"]["tipo"] == "ponto" and s["q"]["ancora"].get("em") == "fala"]
    citados = _ditos_de_video(n, w.ordem)
    return _ordem_sem_dono(n, w, citados) or _quantos_sem_dono(n, w) or _excecao_sem_dono(n, w) or _lugar_sem_dono(
        n, w, citados, Leitura(frase, [Feito(o, ctx) for o in ops], ctx))


def _como_disse(frase: str, solta: str) -> str:
    """"ultima fala" do jeito que a pessoa escreveu: "última fala"."""
    ws, alvo = re.findall(r"[^\W_]+", frase), solta.split()
    for k in range(len(ws) - len(alvo) + 1):
        if [V.norma(w) for w in ws[k:k + len(alvo)]] == alvo:
            return " ".join(ws[k:k + len(alvo)])
    return _como_disse(frase, " ".join(alvo[:-1])) if len(alvo) > 1 else solta


def _manda_no_cartao(frase: str, r: dict, ctx: dict) -> dict:
    """Sobrou palavra que manda: o que ia direto vira cartão, e o cartão diz qual palavra não foi usada."""
    partes = r["partes"] or [r]
    ops = [o for x in partes for o in (x["ops"] or (x["opcoes"][0]["ops"] if x["opcoes"] else []))]
    if r["tipo"] in ("nao_sei", "nao_da", "protegido", "info", "controle", "nao_achei") or not ops:
        return r
    try:
        solta = palavra_sem_dono(frase, ops, ctx)
    except Exception:  # noqa: BLE001  (na dúvida, cartão)
        solta = "…"
    if not solta:
        return r
    nota = f" Não entendi a parte “{_como_disse(frase, solta)}”." if solta != "…" else ""

    def sem_repetir(t):                                    # "Não entendi “2 últimos”" dentro de "2 últimos vídeos"
        ja = set(V.norma_frase(nota.split("“")[1])) if nota else set()
        return re.sub(r" Não (?:entendi|achei com certeza onde é) “([^”]*)”\.", lambda m: "" if set(V.norma_frase(
                m.group(
            1))) & ja else m.group(0), t)

    def muda(x):
        if x["tipo"] == "aplicado" and x["ops"]:
            return _cartao(f"Entendi: {_lista(x['ops'], ctx)}.{nota} Faço assim?", x["ops"])
        if x["tipo"] == "confirmar" and x["ops"] and nota and "Não entendi a parte" not in x[
                "resumo"] and solta.split()[
                -1] not in (
                V.norma_frase(x["resumo"])):
            m = re.search(r" (Faço|Tiro|Escrevo|Desfaço)[^.?]*\?$", x["resumo"])
            corpo = sem_repetir(x["resumo"][:m.start()] if m else x["resumo"].rstrip("?.") + ".")
            return {**x, "resumo": f"{corpo}{nota}{m.group(0) if m else ' Faço assim?'}"}
        if x["tipo"] in ("escolher", "baixar") and not x["pergunta"].startswith("Não achei") and nota.strip() not in (
                x["pergunta"] + x["resumo"]):
            c = "pergunta" if x["pergunta"] else "resumo"
            return {**x, c: x[c] + nota}
        return x
    return {**r, "partes": [muda(x) for x in r["partes"]]} if r["partes"] else muda(r)


_CRIA_MAIS = re.compile(
        r" (outr[oa]s?|mais um|mais uma|de "
                r"novo|novamente|tambem|novo|nova|copia|copiar|duplica\w*|repet\w+|igual|escrev\w+|escrito) ")
_E_JEITO = re.compile(
    r"(?i)(de |em |com )?(a |uma |o |um "
            r")?(letras?|cor|cores|fonte|tamanho|mais|menos|maior|menor|grande|pequen\w+|gigante|cima|baixo|embaixo|"
    r"meio|centro|canto|lado|topo|esquerda|direita|tr[aá]s|frente|antes|depois|negrito|fundo|\d+:\d\d|\d+ "
            r"seg\w+|" + "|".join(V.CORES) + r")\b.*")


def apontados(frase: str, ctx: dict) -> list:
    """[(item, pedaço da frase)] do que JÁ EXISTE e a frase aponta: o texto dele, "o zoom do 1:40", "esse texto"."""
    achou, itens = [], [x for x in ctx["projeto"].get("itens") or [] if x.get("inicio") is not None]
    for x in itens:
        nome = str((x.get("texto") if x.get("tipo") == "texto" else x.get("nome")) or "")
        if V.norma(nome) in ("antes", "depois", "final", "fim", "hoje", "agora") and nome not in frase:
            continue                                       # "começar antes" não fala do texto ANTES
        ws = [re.escape(w) for w in nome.split()]
        m = re.search(r"(?i)(?<!\w)(?:(?:o|a|os|as|ess[ea]|aquel[ea]) )?(?:(?:texto|t[ií]tulo|som|meme|emoji) "
                r")?[\"“]?" + r"\s+".join(
            ws) + r"[\"”]?(?!\w)", frase) if len(nome) > 1 else None
        cria = m and not re.match(r"(?i)(o|a|os|as|ess[ea]|aquel[ea]) ", m.group(0)) and re.search(
            # "bota palmas no final": é mais uma
            r"(?i)\b(bot\w+|coloc\w+|p[oõ]e|ponha|inser\w+|adicion\w+|tac\w+|met\w+)\b", frase)
        cria = cria or m and m.start() == 0 and re.match(
            r"(?i)(texto|t[ií]tulo|som|meme|emoji) ", m.group(0)) and re.match(
            r"(?i) (no|na|em|quando|aqui|aos?)\b", frase[m.end():])                    # "título dia 12 no começo"
        gruda = m and re.match(r" (?=[A-ZÀ-Ú]{2})", frase[m.end():])                       # "FAROFA NÃO" é outro texto
        if m and not cria and not gruda and frase[:m.start()].count('"') % 2 == 0 and not re.search(
                r"(?i)\b(no|na|em|quando|fal\w+|dig\w+|diss\w+|por|pra|para)\s*$", frase[:m.start()]):
            achou.append((x, m.group(0)))
    tipo = r"(zoom|texto|t[ií]tulo|tremida|tremor|som|meme|efeito|emoji|risada|replay)"
    for m in re.finditer(
                r"(?i)\b(?:[oa]|ess[ea]) " + tipo + r" (?:d[eoa]s?|que (?:t[aá]|est[aá]) (?:em|n[oa]s?|aos?)) "
                        r"(?:minuto )?(\d+):(\d\d)", frase):
        t, tipos = int(m.group(2)) * 60 + int(m.group(3)), _tipos([V.norma(m.group(1))]) or {"midia"}
        if V.norma(m.group(1)) == "efeito":
            tipos = set(O.EFEITOS)
        achou += [(x, m.group(0)) for x in itens if x["tipo"] in tipos and abs((A.para_final(
            ctx, x["video"], _n(x["inicio"])) or -9.0) - t) < 2.1]
    m = re.search(r"(?i)\b(?:(?:ess[ea]|est[ea]) " + tipo + r"(?: d[eo] antes)?|[oa] d[eo] antes)(?!\w)", frase)
    if m and not achou:
        tipos = _tipos([V.norma(m.group(1))]) or {"midia"} if m.group(1) else None
        x = next((x for i in (ctx.get("selecionado"), ctx.get("ultimo")) for x in itens if x["id"] == i and (
            not tipos or x["tipo"] in tipos)), None)
        unico = [x for x in itens if tipos and x["tipo"] in tipos]
        x = x or (unico[0] if len(unico) == 1 else None)
        achou += [(x, m.group(0))] if x else []
    return achou


def _no_que_existe(frase: str, n: str, r: dict, ctx: dict) -> dict:
    """A frase aponta um item que já existe: direto, só operação com o `id` dele. Criar outro é cartão,
    com a proposta de mover o que existe. Texto novo que é cor, tamanho, lugar ou tempo nunca vira o texto."""
    for x in r["partes"] or [r]:
        for o in x["ops"] if x["tipo"] in ("aplicado", "confirmar") else ():
            if o["op"] == "texto.mudar" and _E_JEITO.fullmatch(str(o.get("texto") or "")) and not str(o[
                        "texto"]).isupper():
                item = A.item(ctx, o["id"]) or {}
                x.update({**_qual_e(f"O que muda no texto “{item.get(
                        'texto')}”? Diga a cor, o tamanho, o lugar ou o tempo.",
                                    f"deixa o texto {item.get('texto')} …", ctx), "resumo": "", "ir_para": None})
                return r
    xs = [x for x, _p in apontados(frase, ctx)]
    diretas = [o for x in r["partes"] or [r] if x["tipo"] == "aplicado" for o in x["ops"]]
    ids = {x["id"] for x in xs}
    if not xs or not diretas or _CRIA_MAIS.search(n) or any(o.get("id") in ids for o in diretas) or re.search(
            r" (legenda|musica|video|voz|volume) ", n):
        return r
    novo = next((o for o in diretas if str(o["op"]).endswith(".inserir") and o.get("inicio") is not None), None)
    if novo and len(ids) == 1:
        x = xs[0]
        op = {"op": "item.mover", "id": x["id"], **A.janela(ctx, novo["video"], _n(novo["inicio"]), _n(x["fim"]) - _n(
                x["inicio"]))}
        return _cartao(f"Entendi: {descrever(op, ctx)}. Se é para criar mais um, diga “outro”. Faço assim?", [op])
    falta = _dizer([y for y in _coisas(ctx) if y[0] in ids], ctx)
    return {**r, "partes": [_so_cartao(x, ctx, falta) for x in r["partes"]]} if r["partes"] else _so_cartao(r, ctx,
                falta)


def _so_cartao(x: dict, ctx: dict, falta: str = "") -> dict:
    if x["tipo"] != "aplicado" or not x["ops"] or not falta and not any(map(_de_tirar, x["ops"])):
        return x
    fora = f" Ficou de fora: {falta}." if falta else ""
    return _cartao(f"Entendi: {_lista(x['ops'], ctx)}.{fora} Faço assim?", x["ops"])


def so_cartao(x: dict, ctx: dict, so_de_tirar: bool = False) -> dict:
    """O que ia direto vira cartão (com `so_de_tirar`, só quando apaga alguma coisa)."""
    if x["tipo"] != "aplicado" or not x["ops"] or so_de_tirar and not any(map(_de_tirar, x["ops"])):
        return x
    return _cartao(f"Entendi: {_lista(x['ops'], ctx)}. Faço assim?", x["ops"])


def _ordinais_de_video(frase: str) -> set:
    """Os "primeiro", "segundo" que podem ser de vídeo. "O primeiro texto" e "o segundo vídeo primeiro" não."""
    ws = V.norma_frase(frase) + ["", ""]
    return {w for k, w in enumerate(ws) if w in _POS and ws[k - 1] not in ("video", "videos") and (
        ws[k + 1] in ("video", "videos") or not (V.OBJETO.get(ws[k + 1]) or V.REACAO.get(ws[k + 1]) or ws[k + 1] in (
            "pedaco", "parte", "item", "fala", "frase", "vez")))}


def _de_fora(frase: str, n: str, ops: list, ctx: dict) -> str:
    """Vídeo, tempo ou item citado que nenhuma operação pega. "" = pegou tudo."""
    escreve = " ".join(str(o.get("texto") or "") for o in ops)
    vids, ordem = {o["video"] for o in ops if o.get("video")}, list(dict.fromkeys(
        t["video"] for t in ctx["projeto"].get("trechos") or []))
    if " video" in n and vids:
        # "PRIMEIRO CLIENTE" é texto
        juntos = _ordinais_de_video(re.sub(r"\b[A-ZÀ-Ú]{2,}\b", " ", frase))
        ks = {_POS[w] for w in juntos} | {int(x) - 1 for x in re.findall(r" videos? (\d+)", n)}
        ditos = {ordem[k] for k in ks if -len(ordem) <= k < len(ordem)}
        if len(ditos) > 1 and ditos - vids:
            return " e ".join(f"o vídeo {ordem.index(v) + 1}" for v in ordem if v in ditos - vids)
    tempos = {int(a) * 60 + int(b) for a, b in re.findall(r"(?<![\d:])(\d{1,3}):(\d\d)(?![\d:])", frase)
              if f"{a}:{b}" not in escreve}
    lugares = [(o["video"], _n(o.get(c))) for o in ops if o.get("video") and not o["op"].startswith(
                "musica.") for c in ("inicio", "fim") if o.get(c) is not None]
    marcas = [t for v, s in lugares for t in (A.para_final(ctx, v, s), A.para_final(ctx, v, max(0.0, s - 0.05)))
                if t is not None]
    sem = sorted(t for t in tempos if not any(abs(t - x) < 2.1 for x in marcas))
    if len(tempos) > 1 and marcas and sem and len(sem) < len(tempos):
        return " e ".join(f"{t // 60}:{t % 60:02d}" for t in sem)
    pontos = [s["q"]["ancora"] for s in A.ler(V.pedacos(frase, A.palavras_ditas(ctx)), ctx) if s["q"]["tipo"] ==
                "ponto" and not s[
        "q"].get("fraca") and s["q"]["ancora"].get("em") in ("fala", "inicio", "fim")]
    if len(pontos) + len(tempos) > 1 and marcas and any(str(o["op"]).endswith(".inserir") for o in ops):
        for a in pontos:                                   # "no começo e no fim", "em 1:00 e no pix"
            onde = [0.0] if a["em"] == "inicio" else [A.total(ctx) - 2] if a["em"] == "fim" else [
                o["final"] for o in A.ditas(ctx, a.get("texto") or "") if o.get("final") is not None]
            if onde and V.norma(a.get("texto")) not in V.norma(escreve) and not any(abs(
                        t - x) < 3.5 for t in onde for x in marcas):
                return {"inicio": "o começo", "fim": "o final"}.get(a["em"], f"“{a.get('texto')}”")
    if re.search(r" (comeco|inicio) e .*(final|fim) ", n) and marcas and (min(marcas) > 3.5 or max(marcas) < A.total(
                ctx) - 6):
        return "o começo" if min(marcas) > 3.5 else "o final"
    ids = {o.get("id") for o in ops}
    ditos = [x for x in _coisas(ctx) if len(x[2]) > 1 and f" {' '.join(V.norma_frase(x[2]))} " in n and (
        V.norma(x[2]) not in ("antes", "depois", "final", "fim", "hoje", "agora") or x[2] in frase)]
    if len(ditos) > 1 and ids & {x[0] for x in ditos}:
        return _dizer([x for x in ditos if x[0] not in ids and V.norma(x[2]) not in V.norma(escreve)], ctx)
    return ""


_DESCREVE = re.compile(
    r" (?:texto|textinho|titulo|frase|letreiro|mensagem|aviso)s? (?:\w+ "
            r"){0,2}(?:com|sobre|igual\w*|parecido|explicando|mostrando|"
    r"contando|falando|informando|que (?:diga|fale|mostre|explique|conte|diz|fala)|tipo|estilo|para|pra) ")


def _descrito(frase: str, n: str, r: dict, ctx: dict) -> dict:
    """"um texto com o dia da semana", "um texto igual": descreve, não dita. Aspas, MAIÚSCULAS e "escrito" ditam."""
    if not _DESCREVE.search(n) or re.search(r"[\"“]|:(?!\d)", frase) or re.search(r" (escrito|escrita|dizendo) ", n):
        return r
    for x in r["partes"] or [r]:
        txt = next((str(o.get("texto")) for o in x["ops"] if o["op"] == "texto.inserir"), "")
        w = " ".join(V.norma_frase(txt))
        antes = n[:max(0, n.find(f" {w} "))].split()[-1:]
        if txt and not re.search(r"[A-ZÀ-Ú]{2}", txt) and (_DESCREVE.search(f" texto {w} ") or antes
                and _DESCREVE.search(
                f" texto {antes[0]} ") or antes[:1] and antes[0] in ("diga", "fale", "mostre", "explique", "conte",
                        "diz", "fala")):
            x.update(_qual_e("O que eu escrevo? Diga com as palavras certas.", "escreve …", ctx))
    return r


def conferir(frase, resposta, ctx):
    """A resposta do intérprete, ou uma pergunta no lugar dela quando a frase não diz isso. Nunca quebra."""
    try:
        return _conferir(frase, resposta, ctx)
    except Exception:  # noqa: BLE001  (não derruba o chat, e sem conferir nada sai direto; os testes veem o erro)
        return {**resposta, "tipo": "confirmar", "resumo": f"{resposta['resumo'].rstrip(
                '.')}: faço isso?"} if isinstance(
            resposta, dict) and resposta.get("tipo") == "aplicado" else resposta


def _conferir(frase, resposta, ctx):
    if not isinstance(resposta, dict) or not isinstance(frase, str) or not frase.strip():
        return resposta
    varios = resposta.get("tipo") == "varios" and isinstance(resposta.get("partes"), list)
    if not varios and not _boa(resposta):
        return resposta
    ctx = A.limpo(ctx)
    if varios:
        return _conferir_varios(frase, resposta, ctx)
    parada = _parada(resposta, ctx) if resposta["tipo"] == "aplicado" else None
    dv = [] if parada else duvidas(frase, resposta["ops"], ctx)
    return parada or (_perguntar(resposta, dv, ctx) if dv else resposta)


# ------------------------------------------------------------------ para sair direto, toda palavra tem dono
# palavras que parecem enfeite, mas pedem alguma coisa: cada uma só passa com a operação que a explica
_PEDE_ALGO = {
    **dict.fromkeys(("cor", "cores"), lambda f: bool(f.cores)),
    **dict.fromkeys(("tamanho",), lambda f: "tamanho" in f.lado or f.op.get("tamanho") or "tamanho" in str(
        f.op.get("chave"))),
    **dict.fromkeys(("posicao", "lugar", "lado", "frente", "tras", "atras"), lambda f: "pos" in f.faz or "move" in
                    f.faz or "tempo" in f.lado or "altura" in f.lado),
    **dict.fromkeys(("duracao", "durar", "dura", "dure"), lambda f: "dura" in f.lado or "dura" in f.faz or f.novo),
    **dict.fromkeys(("tarde", "cedo"), lambda f: "tempo" in f.lado or "move" in f.faz or f.item),
    **dict.fromkeys(("maximo", "minimo"), lambda f: bool(f.lado) or bool(f.numeros)),
    **dict.fromkeys(("parado", "parada"), lambda f: f.tipo == "congelar" or f.nome in (
        "pausas.definir", "trecho.cortar") or f.tipo == "velocidade"),
    **dict.fromkeys(("rindo", "gritando", "torcendo"), lambda f: f.tipo == "midia"),
    **dict.fromkeys(("estilo", "fonte", "tom", "diferente", "especial", "nova", "novo", "novamente", "denovo"),
                    lambda f: f.tipo == "velocidade" or f.nome in ("midia.inserir", "texto.mudar",
                                "projeto.renomear", "trecho.devolver",
                                         "fala.devolver", "item.copiar", "trecho.copiar") or f.tipo == "replay"
                    or "volta" in f.faz or str(f.op.get("chave")).endswith("estilo") or bool(f.op.get("estilo"))),
    **dict.fromkeys(("dramatico", "dramatica", "impacto"), lambda f: f.tipo in ("zoom", "midia", "velocidade", "tremor",
                                                                                 "replay") or f.nome.startswith(
                                                                                             "musica.")),
    **dict.fromkeys(("sombra", "contorno", "borda"), lambda f: False),
}


def _livre(le: Leitura, k: int) -> bool:
    """A palavra `k` não pede nada, ou alguma operação faz o que ela diz?"""
    t, c = le.t[k], le.c(k)
    if le.papel[k] or t.k == "pont":
        return True
    if k in le.verbos:
        return bool(le.manda[k]) or V.ACAO[c] in _GENERICOS or le.c(k - 1) in ("que", "pra", "para") or any(
            set(_ACEITA.get(V.ACAO[c], "").split()) & f.faz for f in le.feitos) or V.ACAO[c] not in _ACEITA or V.ACAO[
            c] == "tirar" and any(f.nome in ("item.mover", "texto.mudar") for f in le.feitos)
    if (c in V.ACAO or c in V.PASSADO) and re.search(r"[ai]d[oa]s?$", t.n) and le.c(k - 1) not in ("tinha", "foi",
                "ta", "esta", "tava", "que",
                                                                              "ficou", "esse", "o", "um", "do",
                                                                              "aquele") and not (
            t.n.startswith(("deslig", "ligad", "escondid")) and any("legenda" in str(f.nome) + str(f.op.get(
                "chave")) for f in le.feitos)):
        return any(set(_ACEITA.get(V.ACAO[c], "").split()) & f.faz for f in le.feitos)      # "zoom centralizado"
    if (c in V.GRANDE or c in V.FORTE or c in V.LEVE) and all(f.nome == "volume.definir" and _n(
            f.op.get("ganho_db")) <= -50 for f in le.feitos):
        return False                                       # "tira o som bem forte"
    if t.n in _PEDE_ALGO:
        return any(_PEDE_ALGO[t.n](f) for f in le.feitos) or _explica(le, t.n)
    return _solta(le, k) or _do_contexto(le, k)


def _do_contexto(le: Leitura, k: int) -> bool:
    """Palavra que diz de que cena, item ou vídeo se fala, ou conta uma história: não pede nada a mais."""
    t, F, antes, ant2 = le.t[k], le.feitos, le.c(k - 1), le.c(k - 2)
    if t.k in ("num", "grana") and re.sub(r"\D", "", t.n) in {re.sub(r"\D", "", w) for f in F if f.item for w in str(
            f.item.get("texto") or "").split()} - {""}:
        return True                                        # "muda o texto R$ 20 pra R$ 22": o 20 diz qual texto
    onde = {q["tipo"] for _i, _j, q in le.quandos}
    if t.k == "pal" and t.c not in V.CORES and t.c not in V.REACAO and t.c not in V.OBJETO and t.c not in _JEITO:
        if antes in ("no", "na", "nos", "nas", "do", "da") and onde & {"isso", "ponto", "faixa"}:
            return True                                    # "zoom no pão aqui"
        if antes in ("o", "a", "os", "as") and "faixa" in onde and all(f.nome in _CENA for f in F):
            return True                                    # "acelera o trânsito de 2:35 a 2:45"
        if antes in ("do", "da", "dos", "das") and (ant2 in ("video", "nome", "nomes")) and any(
                f.video or f.item for f in F):
            return True                                    # "o vídeo da cozinha", "o nome da receita"
        if t.n[-2:] in ("ei", "ou") and (antes in ("eu", "ele", "ela", "quem", "que") or k == 0):
            return True                                    # "que ali eu gaguejei"
        if k == 0 and le.n > 1 and le.t[1].k == "pont" or antes == "sem" and t.n == "graca" or antes == "que" and (
                t.n == "tal") or antes == "nao" and t.n[:6] == "esquec":
            return True                                    # "Marcos, corta…", "tá sem graça", "que tal"
        if any(f.nome.startswith("musica.") and f.lado for f in F) and any(
                le.c(x) == "que" and le.c(x + 2) == "musica" for x in range(k, le.n)):
            return True                                    # "o parabéns mais alto que a música": baixa a música
        if any(f.nome == "trecho.copiar" for f in F) and A.ditas(le.ctx, t.orig):
            return True                                    # "repete o ganhei ganhei"
        if t.n in ("motion", "speed", "ramp", "slow") and any(f.tipo == "velocidade" for f in F):
            return True
        if t.n in ("nome", "nomes") and any(f.item or f.nome.startswith("projeto.") for f in F):
            return True
    if t.n == "voz" and any(f.nome in ("volume.definir", "musica.mudar") for f in F) or t.c == "hora" and any(
            re.search(r"\d:\d\d", str(f.op.get("texto"))) for f in F):
        return True
    if t.k == "num" and antes == "e" and any("entre" == le.c(x) for x in range(k)):
        return True                                        # "transição entre o vídeo 1 e 2"
    dois = next((x for x in range(k, le.n) if le.t[x].k == "pont" and le.t[x].orig == ":"), None)
    if dois and not any(V.ACAO.get(le.c(x)) or le.t[x].c in V.CORES for x in range(k, dois)):
        return True                                        # "errei tudo, que vergonha: zoom nisso"
    return len(t.n) > 3 and any(_dito_perto(le.ctx, f, {t.n}, 3) for f in F if f.a is not None)


def _ditado_que_pede(o: dict, frase: str) -> bool:
    """O texto ditado sem aspas nem MAIÚSCULAS traz um verbo de pedido no meio ("do preço coloca R$ 13")?"""
    t = str(o.get("texto") or "") if o.get("op") == "texto.inserir" else ""
    if not t or re.search(r"[\"“”]", frase) or not re.search(r"[a-zà-ú]", t) or re.search(
            r":\s*" + re.escape(t), frase):
        return False
    ws = V.norma_frase(t)
    return any(V.ACAO.get(w) in ("por", "escrever", "tirar", "cortar", "deixar", "aumentar", "diminuir", "mover",
                                 "acelerar", "aproximar", "tremer", "congelar", "corrigir", "mutar") and w not in (
        "vai", "volta", "fica", "passa", "faz", "da", "fico", "leva", "vira", "ficou", "ficar", "deixa", "corta")
        for w in ws)


def cobertura(frase: str, r: dict, ctx: dict) -> dict:
    """Última porta do que sai direto: palavra de conteúdo que nenhuma operação, lugar ou texto usou vira cartão."""
    partes = r["partes"] or [r]
    if not any(x["tipo"] == "aplicado" and x["ops"] for x in partes):
        return r
    ops = [o for x in partes for o in x["ops"] or [y for z in x["opcoes"] for y in z.get("ops") or []]]
    ditado = next((o for x in partes if x["tipo"] == "aplicado" for o in x["ops"] if _ditado_que_pede(o, frase)), None)
    le = Leitura(frase, [Feito(o, ctx) for o in ops], ctx)
    sobra = [k for k in range(le.n) if not _livre(le, k)]
    if not sobra and not ditado:
        return r
    grupo = [k for k in sobra if k - sobra[0] <= 2 + sobra.index(k)] if sobra else []
    nota = f"Não entendi a parte “{le.aspas_de(grupo)}”." if sobra else (
        "Não sei se tudo isso é para escrever.")

    def muda(x):
        return {**x, **{c: v for c, v in _cartao(f"Entendi: {_lista(x['ops'], ctx)}. {nota} Faço assim?", x[
            "ops"]).items() if c in ("tipo", "resumo", "botoes")}} if x["tipo"] == "aplicado" and x["ops"] else x
    return {**r, "partes": [muda(x) for x in r["partes"]]} if r["partes"] else muda(r)


# ------------------------------------------------------------------ o cartão que diz tudo (ctx["confirma_sempre"])
_PCT = {"legenda.tamanho", "legenda.altura"}


def _onde_no_video(op: dict, f: Feito, ctx: dict, faixa: bool) -> str:
    """"em 1:00 do vídeo 2, por 3 segundos", "de 1:00 a 1:10, no vídeo 1", "no vídeo 2 inteiro"."""
    ordem = A.ordem_dos_videos(ctx["projeto"])
    n = f" {ordem.index(f.video) + 1}" if f.video in ordem and len(ordem) > 1 else ""
    if op.get("inteiro"):
        return "do começo ao fim" if not n else f"no vídeo{n} inteiro" if f.video else "em todos os vídeos"
    x, y = (_final(ctx, f.video, t) if t is not None else None for t in (f.a, f.b))
    if x is None:
        return f"no vídeo{n}" if n else ""
    onde = f", no vídeo{n}" if n else ""
    if y is None:
        y = _final(ctx, f.video, max(f.a, f.b - 0.06)) if f.b is not None else None
    dura = (f.b or f.a) - f.a
    trechos = [t for t in ctx["projeto"].get("trechos") or [] if t["video"] == f.video]
    if faixa and trechos and f.a <= min(t["inicio"] for t in trechos) + 0.1 and (f.b or 0) >= max(
            t["fim"] for t in trechos) - 0.1:
        return f"no vídeo{n} inteiro" if n else "no vídeo inteiro"
    if faixa and y is not None and int(y) > int(x):
        return f"de {_hora(x)} a {_hora(y)}{onde}"
    return f"em {_hora(x)}{onde}" + (f", por {O._duracao(dura)}" if dura >= 0.95 and not faixa else "")


def _jeito_todo(op: dict, f: Feito) -> list:
    out = [x for x in _mais(op, f) if x not in ("que fica",)]
    if op.get("tamanho") and "%" not in " ".join(out):
        out.append(f"no tamanho {_n(op['tamanho']):g}%")
    pos = op.get("pos") if isinstance(op.get("pos"), dict) else {}
    if pos.get("y_pct") is not None and "altura" not in f.lado:
        y = _n(pos["y_pct"])
        out.append("em cima" if y < 35 else "embaixo" if y > 65 else "no meio da tela")
    if op.get("estilo") == "tarja" and "com fundo" not in out:
        out.append("com fundo")
    if op.get("op") == "efeito.inserir" and op.get("tipo") == "transicao" and op.get("estilo"):
        out.append(f"“{ {'preto': 'escurecer'}.get(op['estilo'], op['estilo'])}”")
    if op.get("op") == "efeito.inserir" and op.get("intensidade"):
        k = _n(op["intensidade"])
        out.append("forte" if k > 1.05 else "fraco" if k < 0.95 else "")
    if op.get("fica"):
        out.append("que fica até o fim desse pedaço")
    return [x for x in out if x]


def dizer_tudo(ops: list, ctx: dict) -> str:
    """Tudo o que vai mudar, em palavras de gente: o quê, onde, quanto, cor e texto. O repetido junta os lugares."""
    grupos: dict = {}
    for op in ops:
        f, nome = Feito(op, ctx), str(op.get("op"))
        jeito = " ".join(["", *_jeito_todo(op, f)])
        if nome == "texto.inserir":
            oque, onde = f"escrever “{op.get('texto')}”{jeito}", _onde_no_video(op, f, ctx, False)
        elif nome == "efeito.inserir":
            oque = re.sub(r" em \d+:\d\d$", "", descrever({k: v for k, v in op.items() if k != "fica"}, ctx))
            ja = set(_mais({k: v for k, v in op.items() if k != "fica"}, f))
            oque += " ".join(["", *(x for x in _jeito_todo(op, f) if x not in ja)])
            onde = _onde_no_video(op, f, ctx, op.get("tipo") == "velocidade" or bool(op.get("fica")))
        elif nome == "midia.inserir":
            oque, onde = f"pôr “{op.get('nome') or 'som'}”{jeito}", _onde_no_video(op, f, ctx, False)
        elif nome in ("trecho.cortar", "trecho.devolver", "volume.definir", "legenda.esconder", "pausa.mudar",
                      "trecho.copiar"):
            oque = re.sub(r" (de \d+:\d\d a \d+:\d\d|em \d+:\d\d)$", "", descrever(op, ctx))
            g = _n(op.get("ganho_db"))
            if nome == "volume.definir" and g and g > -50:
                oque = "deixar o som mais " + ("alto" if g > 0 else "baixo")
            onde = _onde_no_video(op, f, ctx, True)
            if "inteiro" in onde and nome == "trecho.cortar":
                onde = onde.replace("no vídeo", "o vídeo")
            elif "inteiro" not in onde and nome in ("legenda.esconder", "volume.definir"):
                onde = "só " + onde                        # pega um pedaço, e a pessoa pode ter querido tudo
        elif nome == "texto.mudar" and op.get("texto"):
            jeito = [x for x in _jeito_todo(op, f)]
            oque = f"trocar o texto “{(f.item or {}).get('texto')}” por “{op['texto']}”" + (
                f", {', '.join(jeito)}" if jeito else "")
            onde = _onde_no_video({}, f, ctx, False).split(", por ")[0]
        elif nome.endswith(".mudar") and op.get("id") and not nome.startswith("musica."):
            base = descrever(op, ctx).split(": ")[0]
            base = base.replace("mudar ", "mudar só ", 1) if _sobra_irmao(ops, f, ctx) else base
            jeito = _jeito_todo(op, f)
            oque = base + (f": {', '.join(jeito)}" if jeito else "")
            onde = _de_que_video(f, ctx)
        elif nome in ("item.apagar", "item.mover", "item.copiar", "item.ligar"):
            oque = descrever(op, ctx)
            if nome == "item.apagar" and _sobra_irmao(ops, f, ctx):
                oque = oque.replace("apagar ", "apagar só ", 1)
            onde = _de_que_video(f, ctx) if nome == "item.apagar" or "por" in oque.split() else _onde_no_video(
                op, f, ctx, False).split(", por ")[0].partition(", ")[2]
            oque += "," if onde and nome != "item.apagar" else ""
            if nome == "item.mover" and 0 < abs(f.anda) < 1:
                oque = f"mover {oque[15:].split(') para ')[0]}) {abs(f.anda):.1f}".replace(".", ",") + (
                    " segundo para " + ("trás" if f.anda < 0 else "a frente")) if ") para " in oque else oque
        elif nome in ("musica.inserir", "musica.mudar") and op.get("inicio", op.get("fim")) is not None:
            m = next((y for y in ctx["projeto"].get("musicas") or [] if y.get("id") == op.get("id")), {})
            v2 = op.get("video_fim") or op.get("video") or m.get("video")
            a = _final(ctx, op.get("video") or m.get("video"), _n(op.get("inicio", m.get("inicio"))))
            b = _final(ctx, v2, _n(op.get("fim", m.get("fim"))))
            oque = f"{'pôr' if nome == 'musica.inserir' else 'deixar'} a música “{O._curto(op.get('nome') or m.get(
                        'nome') or '')}”"
            oque = oque.replace(" “”", "") + (" tocando" if nome == "musica.mudar" else "") + {
                "baixo": ", bem baixinha,", "alto": ", alta,"}.get(str(op.get("volume")), "")
            onde = " ".join(x for x in (f"de {_hora(a)}" if a is not None else "", f"a {_hora(b)}" if b is not None
                                        else "") if x)
            num, v1 = A.ordem_dos_videos(ctx["projeto"]), op.get("video") or m.get("video")
            if len(num) > 1 and v1 in num:                 # a música pode atravessar vídeos: diz onde começa e acaba
                onde += f", no vídeo {num.index(v1) + 1}" if v2 in (v1, None) or v2 not in num else (
                    f", do vídeo {num.index(v1) + 1} ao vídeo {num.index(v2) + 1}")
        elif nome in ("musica.mudar", "musica.apagar"):
            m = next((y for y in ctx["projeto"].get("musicas") or [] if y.get("id") == op.get("id")), {})
            nome_m = f" “{O._curto(m['nome'])}”" if m.get("nome") else ""
            varias = len(ctx["projeto"].get("musicas") or []) > 1
            oque = f"tirar {'só ' if varias else ''}a música{'' if varias else ' inteira'}{nome_m}," if nome.endswith(
                "apagar") else descrever(op, ctx).replace("a música", f"a música{nome_m}", 1) + ","
            a, b = (_final(ctx, v, _n(m.get(x))) if m.get(x) is not None else None for v, x in (
                (m.get("video"), "inicio"), (m.get("video_fim") or m.get("video"), "fim")))
            onde = "que toca o vídeo todo" if m.get("inteiro") or b is None else (
                f"que toca de {_hora(a or 0)} a {_hora(b)}")
        elif nome == "pausas.definir":
            oque, onde = descrever(op, ctx) + (f" em {_n(op['velocidade']):g}x" if op.get("velocidade") else ""), ""
        elif nome == "enquadramento.definir":
            modo = {"rosto": "centralizar no rosto", "meio": "centralizar a imagem", "centro": "centralizar a imagem"}
            oque = modo.get(str(op.get("modo")), "mudar o enquadramento") + (
                f" ({_n(op['escala']):g}x)" if op.get("escala") else "")
            onde = _onde_no_video(op, f, ctx, True)
        elif nome == "regra.definir":
            v = op.get("valor")
            oque = descrever(op, ctx) + (f" ({_n(v):g}%)" if op.get("chave") in _PCT and not isinstance(v, bool)
                        else "")
            onde = "em todos os vídeos" if len(A.ordem_dos_videos(ctx["projeto"])) > 1 else "no vídeo todo"
        else:
            oque, onde = descrever(op, ctx), _de_que_video(f, ctx) if f.video else ""
            oque += "," if onde and re.search(r"\d:\d\d$", oque) else ""
        grupos.setdefault(oque.strip(), [])
        if onde and onde not in grupos[oque.strip()]:
            grupos[oque.strip()].append(onde)
    movidos = [o for o in ops if o.get("op") == "trecho.mover"]
    if movidos:
        grupos = {k: v for k, v in grupos.items() if not k.startswith("mudar a ordem")}
        grupos[ordem_nova(movidos, ctx)] = []
    frases = [f"{oque} {_juntar_lugares(ls)}".strip() for oque, ls in grupos.items()]
    n = sum(max(1, len(ls)) for ls in grupos.values())
    return (f"{n} mudanças: " if n > 1 and len(frases) > 1 else "") + "; ".join(frases)


def _juntar_lugares(ls: list) -> str:
    """["em 0:03, no vídeo 1, por 2 segundos", "em 0:08, no vídeo 1, por 2 segundos"] -> "em 0:03 e em 0:08, no vídeo 1,
    por 2 segundos"."""
    grupos: dict = {}
    for x in ls:
        hora, _v, resto = x.partition(", ")
        grupos.setdefault(resto, []).append(hora)
    out = []
    for resto, hs in grupos.items():
        t = hs[0] if len(hs) == 1 else ", ".join(hs[:-1]) + " e " + hs[-1]
        out.append(t + (f", {resto}" if resto else ""))
    vezes = f" ({len(ls)} lugares)" if len(ls) > 2 else ""
    return "; e ".join(out) + vezes


def ordem_nova(ops: list, ctx: dict) -> str:
    """"mudar a ordem para: vídeo 3, vídeo 1, vídeo 2" (pelos números de agora)."""
    ts, num = list(ctx["projeto"].get("trechos") or []), A.ordem_dos_videos(ctx["projeto"])
    for o in ops:
        t = next((x for x in ts if x.get("id") == o.get("trecho")), None)
        if not t:
            return "mudar a ordem"
        ts.remove(t)
        k = next((k for k, x in enumerate(ts) if x.get("id") == o.get("antes_de")), len(ts))
        ts.insert(k, t)
    vs = [num.index(t["video"]) + 1 for t in ts if t.get("video") in num]
    vs = [v for k, v in enumerate(vs) if not k or vs[k - 1] != v]
    return "mudar a ordem para: " + ", ".join(f"vídeo {v}" for v in vs) if len(vs) > 1 else "mudar a ordem"


def _sobra_irmao(ops: list, f: Feito, ctx: dict) -> bool:
    """Há outro item do mesmo tipo que fica como está? Então o cartão diz "só"."""
    ids = {o.get("id") for o in ops}
    return bool(f.item) and any(x.get("tipo") == f.item.get("tipo") and x.get("id") not in ids
                                for x in ctx["projeto"].get("itens") or [])


def _de_que_video(f: Feito, ctx: dict) -> str:
    ordem = A.ordem_dos_videos(ctx["projeto"])
    v = (f.item or {}).get("video") or f.video
    return f"no vídeo {ordem.index(v) + 1}" if v in ordem and len(ordem) > 1 else ""


_AVISO = re.compile(r"\b(não|nao|só|todos|todas|mas|fica|ficou|você|isso vale|entrou|parece|pode ser|mais de um)\b",
        re.I)


def cartao_inteiro(x: dict, ctx: dict) -> dict:
    """Primeira linha: o que não foi entendido. Depois, tudo o que vai mudar. Um toque em Aplicar resolve."""
    if x["tipo"] not in ("aplicado", "confirmar") or not x["ops"]:
        return x
    avisos = [] if x["tipo"] == "aplicado" else [
        t.strip() for t in re.findall(r"(?:“[^”]*”|\"[^\"]*\"|\d:\d|[^.?])+[.?]", str(x["resumo"]))
        if not t.strip().endswith("?") and not t.strip().startswith("Entendi:") and _AVISO.search(
            re.sub(r"“[^”]*”|\"[^\"]*\"", "", t)) and not t.strip().startswith("Isso mexe em")]
    avisos.sort(key=lambda t: not t.startswith(("Não entendi", "Ficou de fora")))
    texto = (" ".join(avisos) + "\n" if avisos else "") + f"Entendi: {dizer_tudo(x['ops'], ctx)}. Faço assim?"
    outros = [b for b in x["botoes"] if b.get("id") not in ("aplicar", "nao")] if x["tipo"] == "confirmar" else []
    return {**x, "tipo": "confirmar", "resumo": texto, "botoes": [{"id": "aplicar", "rotulo": "Aplicar"}, {
        "id": "nao", "rotulo": "Não era isso"}] + outros}


# ------------------------------------------------------------------ "Não era isso"
def alternativas(frase, resposta, ctx) -> list:
    """Até 3 outras leituras prontas: outro item ou outra vez em que aquilo é dito. Vazia se não houver nenhuma boa."""
    try:
        ctx = A.limpo(ctx)
        if not _boa(resposta) or len(resposta["ops"]) != 1:
            return []
        op = resposta["ops"][0]
        f, saida = Feito(op, ctx), []
        saida += _outro_item(op, f, ctx) + _outro_momento(str(frase or ""), op, f, ctx)
        out = []
        for o in saida:
            boa, motivo = O.validar(o, ctx["projeto"])
            if motivo or not boa or not O.executar(ctx["projeto"], [o], "chat")["inversas"]:
                continue
            d = descrever(o, ctx)
            if d not in [x["_d"] for x in out] and d != descrever(op, ctx):
                ir = {"video": o["video"], "s": o["inicio"]} if o.get("video") and o.get("inicio") is not None else None
                out.append({**_VAZIA, "tipo": "confirmar", "resumo": d[:1].upper() + d[1:] + "?", "ops": [o],
                    "ir_para": ir,
                            "opcoes": [], "partes": [], "botoes": list(BOTOES), "_d": d})
        return [{k: v for k, v in x.items() if k != "_d"} for x in out[:3]]
    except Exception:  # noqa: BLE001
        return []


def _outro_item(op: dict, f: Feito, ctx: dict) -> list:
    if not f.item or f.tipo == "musica" or op["op"] in ("item.mover", "item.copiar"):
        return []
    irmaos = [x for x in ctx["projeto"].get("itens") or [] if x.get("tipo") == f.item.get("tipo")
        and x["id"] != op["id"]]
    perto = {ctx.get("selecionado"): 0, ctx.get("ultimo"): 1}
    return [{**op, "id": x["id"]} for x in sorted(irmaos, key=lambda x: perto.get(x["id"], 2))[:2]]


def _outro_momento(frase: str, op: dict, f: Feito, ctx: dict) -> list:
    if not f.novo or f.a is None or op.get("inteiro") or f.tipo == "musica":
        return []
    dura, lugares = max(0.1, f.b - f.a), []
    for s in A.ler(V.pedacos(frase, A.palavras_ditas(ctx)), ctx):
        a = s["q"].get("ancora") or {}
        if a.get("em") == "fala" and a.get("texto"):
            lugares += [(o["video"], o["inicio"]) for o in A.ditas(ctx, a["texto"])]
    out = []
    for v, s in lugares:
        if v == f.video and abs(s - f.a) < 1.0:
            continue
        limpa = {k: x for k, x in op.items() if k not in ("ancora", "tmp", "trecho", "copia")}
        out.append({**limpa, "video": v, "inicio": round(s, 3), "fim": round(s + dura, 3)})
    return out[:2]
