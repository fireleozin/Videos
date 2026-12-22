"""Operações do Destaq Cut: a única porta para mudar um projeto.

Tudo que muda um projeto é uma lista de operações, venha do chat, da IA, da mão ou das sugestões. Aqui ficam a tabela
(OPS), a conferência (validar), a aplicação (aplicar), a pergunta de confirmação (confirma) e os pedidos com desfazer e
refazer (registrar, desfazer, refazer).

- Python puro, sem ler nem gravar arquivo. O projeto que entra nunca é alterado: as funções devolvem outro.
- Tempos em segundos do arquivo ORIGINAL, com 3 casas.
- Pedaço repetido: o pedaço copiado leva `copia` (1, 2...; sem o campo = o original) e o item posto em cima dele leva o
  mesmo número. Dividir, aparar e mover não mudam esse número. O `trecho` do item (em qual pedaço ele aparece) sai daí:
  executar() preenche sozinho quando o vídeo tem pedaço repetido ("-" = o pedaço dele foi cortado).
- `dividido` no pedaço: a pessoa dividiu ali, então ele não se junta sozinho ao de antes.
- Desfazer: aplicar() devolve as "inversas", operações internas (nome começa com "_") que só o próprio app usa. Desfazer
  um pedido antigo não mexe no que veio depois: campo que outro pedido já mudou fica como está. Aplicar as inversas
  devolve, por sua vez, as inversas delas: é o refazer.
- Cortes desfeitos fora de ordem: cada pedido guarda em `cob` o que ele PEDIU para tirar ou devolver. Depois de desfazer
  ou refazer, o que aparece do vídeo é a conta dos pedidos que continuam valendo, na ordem em que foram feitos, como se
  o desfeito nunca tivesse existido (_acertar). Assim um corte pequeno desfeito não abre um clarão no meio de um corte
  maior que passou por cima, e nada se perde.
"""
from __future__ import annotations

import copy
import hashlib
import math
import re
import unicodedata

VERSAO = 1
MIN_PEDACO = 0.1          # s: sobra menor que isso vira um piscar; sai junto com o corte
MENOR_NARRACAO = 0.2        # s: aparar a narração para aqui
CORTE_GRANDE = 20.0       # s: tirar mais que isso de uma vez pergunta antes
APAGAR_MUITOS = 3         # apagar mais itens que isso de uma vez pergunta antes
MAX_ITENS = 400           # textos, efeitos, memes e sons de um projeto (passou, avisa; nunca corta calado)
MIN_ENQUADRE = 0.5        # s: pedaço com enquadramento próprio
MAX_DADO = 15.0           # s: soltar um dado pessoal que não era vale para uma fala curta
MAX_LISTA = 400           # riscos, volumes, trocas...
MAX_PEDIDOS = 500         # pedidos guardados para desfazer (os mais velhos feitos à mão saem primeiro)
MAX_UIDS = 1000           # envios já feitos que o projeto lembra: a fila da tela pode voltar dias depois
_PERTO = 0.002            # s: beiradas a menos disso são a mesma

TRANSICOES = ["flash", "preto", "zoom", "desfoque", "glitch"]
ESTILOS_LEGENDA = ["padrao", "caixa", "karaoke", "pulo", "enfase", "explosao", "uma_palavra", "minimalista", "revelar",
                   "marca_texto", "empilhado", "neon", "editorial", "conversa", "branca"]     # os de config.py (há teste)
EFEITOS = {               # duração em segundos: padrão, mínima e máxima
    "zoom": {"nome": "Zoom", "dur": 1.7, "min": 0.3, "max": 4.0, "campos": ("intensidade", "fica", "x_pct", "y_pct")},
    "tremor": {"nome": "Tremor", "dur": 0.6, "min": 0.2, "max": 3.0, "campos": ("intensidade",)},
    "congelar": {"nome": "Imagem parada", "dur": 1.0, "min": 0.3, "max": 5.0, "campos": ("zoom_lento", "acrescenta")},
    "velocidade": {"nome": "Velocidade", "dur": 3.0, "min": 0.4, "max": 7200.0, "campos": ("velocidade", "rampa")},
    "replay": {"nome": "Replay", "dur": 2.0, "min": 0.5, "max": 6.0, "campos": ("velocidade", "vezes")},
    "transicao": {"nome": "Transição", "dur": 0.5, "min": 0.1, "max": 0.5, "campos": ("estilo", "trecho")},
    "raiva": {"nome": "Raiva", "dur": 1.5, "min": 0.4, "max": 4.0, "campos": ("intensidade",)},
    "continua": {"nome": "Continua...", "dur": 3.0, "min": 1.5, "max": 8.0, "campos": ("texto",)},
}
LISTAS = {"itens": "i", "riscos": "r", "volumes": "v", "musicas": "m", "desfoques": "d", "placas_ignoradas": "p",
          "dados_ignorados": "b", "regras": "g", "legenda.trocas": "c", "legenda.esconder": "s", "pausas.excecoes": "e"}
PAUSAS_PADRAO = {"jeito": "manter", "velocidade": 3.0, "minimo_s": 0.7}


class Recusa(ValueError):
    """Operação que não dá para fazer; o texto é a frase mostrada à pessoa."""


# ---------------------------------------------------------------------------------------------------- tabela
def _c(tipo: str, **k) -> dict:
    return {"tipo": tipo, **k}


_TEMPO = {"video": _c("video"), "inicio": _c("seg"), "fim": _c("seg")}
_LIGACAO = {"ancora": _c("ancora"), "trecho": _c("id", lista="trechos"), "copia": _c("int", min=0, max=9999),
            "grupo": _c("chave"), "motivo": _c("texto", max=120, linhas=1), "tmp": _c("tmp")}
_TEXTO = {"texto": _c("texto", max=160, linhas=4), "estilo": _c("opcao", valores=["contorno", "dinheiro", "tarja"]),
          "pos": _c("pos"), "tamanho": _c("num", min=40, max=250), "cor": _c("cor", nulo=True),
          "animacao": _c("opcao", valores=["pop", "aparecer", "nenhuma"]), "inteiro": _c("bool")}
_EFEITO = {"intensidade": _c("opcao", valores=["suave", "leve", "media", "forte"]), "fica": _c("bool"),
           "zoom_lento": _c("bool"), "acrescenta": _c("bool"), "velocidade": _c("num", min=0.25, max=16.0),
           "rampa": _c("bool"), "estilo": _c("opcao", valores=TRANSICOES), "texto": _c("texto", max=40, linhas=2),
           "vezes": _c("int", min=1, max=4),        # replay: quantas vezes repete
           "x_pct": _c("num", min=0, max=100), "y_pct": _c("num", min=0, max=100)}      # zoom mirado: % do quadro do projeto
_MIDIA = {"origem": _c("opcao", valores=["meme", "som", "pronto", "animacao", "emoji", "arquivo"]), "ref": _c("ref"),
          "midia": _c("opcao", valores=["video", "imagem", "som"]), "nome": _c("texto", max=80, linhas=1),
          "pos": _c("pos"), "volume_db": _c("num", min=-60, max=12), "mudo": _c("bool"), "comeco": _c("seg"),
          "borda": _c("bool"), "inteiro": _c("bool"), "params": _c("params"),
          "estado": _c("opcao", valores=["pronto", "esperando", "erro"]),
          # narração gravada à parte: presa à posição no vídeo montado (`linha`), não a uma cena
          "papel": _c("opcao", valores=["narracao"]), "linha": _c("seg", nulo=True),
          "abaixar_original_db": _c("num", min=-60, max=0)}
_MUSICA = {"faixa": _c("ref"), "nome": _c("texto", max=120, linhas=1), **_TEMPO, "video_fim": _c("video"),
           "comeco": _c("seg"), "volume": _c("opcao", valores=["baixo", "medio", "alto"]),
           "ajuste": _c("num", min=-50, max=100), "inteiro": _c("bool"), "ligado": _c("bool")}
_AREA = {"x": _c("num", min=0, max=1), "y": _c("num", min=0, max=1), "w": _c("num", min=0, max=1),
         "h": _c("num", min=0, max=1)}
_FALA = _c("texto", max=60, linhas=1)


def _op(rotulo: str, campos: dict, exige: tuple = (), ia: bool = False) -> dict:
    return {"rotulo": rotulo, "campos": campos, "exige": list(exige), "ia": ia}


# `ia`: a operação pode vir da IA (e sempre volta para a pessoa confirmar). `campos` diz tipo e limites de cada campo:
# número fora do limite vai para a ponta; `nulo` = null tem sentido (volta ao padrão).
OPS = {
    "texto.inserir": _op("pôr texto", {**_TEMPO, **_TEXTO, **_LIGACAO}, ("texto",), True),
    "texto.mudar": _op("mudar o texto", {"id": _c("id", lista="itens"), **_TEMPO, **_TEXTO}, ("id",), True),
    "efeito.inserir": _op("pôr efeito", {"tipo": _c("opcao", valores=list(EFEITOS)), **_TEMPO, **_EFEITO, **_LIGACAO},
                          ("tipo",), True),
    "efeito.mudar": _op("mudar o efeito", {"id": _c("id", lista="itens"), **_TEMPO, **_EFEITO}, ("id",), True),
    "midia.inserir": _op("pôr meme, som ou imagem", {**_TEMPO, **_MIDIA, **_LIGACAO}, ("origem", "ref", "midia"), True),
    "midia.mudar": _op("mudar o meme, som ou imagem", {"id": _c("id", lista="itens"), **_TEMPO, **_MIDIA,
                                                       "dur": _c("num", min=0, max=7200)}, ("id",), True),    # dur: só na narração
    "item.mover": _op("mudar de lugar", {"id": _c("id", lista="itens"), **_TEMPO, "copia": _LIGACAO["copia"],
                                         "trecho": _LIGACAO["trecho"], "linha": _c("seg")}, ("id",)),
    "item.ligar": _op("ligar ou desligar", {"id": _c("id", lista="itens|musicas|riscos"), "ligado": _c("bool")}, ("id", "ligado")),
    "item.apagar": _op("apagar", {"id": _c("id", lista="itens")}, ("id",), True),
    "item.copiar": _op("copiar", {"id": _c("id", lista="itens"), "video": _c("video"), "inicio": _c("seg"),
                                  "copia": _LIGACAO["copia"], "trecho": _LIGACAO["trecho"], "tmp": _c("tmp")},
                       ("id", "video", "inicio")),
    "video.inserir": _op("pôr o vídeo na linha do tempo", {"video": _c("video"), "antes_de": _c("id", lista="trechos", nulo=True)},
                         ("video",)),
    "trecho.cortar": _op("cortar", {**_TEMPO, "trecho": _LIGACAO["trecho"], "copia": _LIGACAO["copia"]},
                         ("video", "inicio", "fim"), True),
    "trecho.devolver": _op("devolver o que foi cortado", {**_TEMPO, "copia": _LIGACAO["copia"]},
                           ("video", "inicio", "fim"), True),
    "trecho.dividir": _op("dividir", {"trecho": _c("id", lista="trechos"), "em": _c("seg"), "tmp": _c("tmp")},
                          ("trecho", "em")),
    "trecho.aparar": _op("aparar", {"trecho": _c("id", lista="trechos"), "inicio": _c("seg"), "fim": _c("seg")}, ("trecho",)),
    "trecho.mover": _op("mudar a ordem", {"trecho": _c("id", lista="trechos"),
                                          "antes_de": _c("id", lista="trechos", nulo=True)}, ("trecho",)),
    "trecho.copiar": _op("repetir o pedaço", {"trecho": _c("id", lista="trechos"), **_TEMPO,
                                              "antes_de": _c("id", lista="trechos", nulo=True), "tmp": _c("tmp")}),
    "fala.riscar": _op("riscar a fala", {**_TEMPO, "texto": _c("texto", max=600, linhas=1)}, ("video", "inicio", "fim"), True),
    "fala.devolver": _op("devolver a fala", {"id": _c("id", lista="riscos"), **_TEMPO}),
    "pausas.definir": _op("mudar as pausas", {"jeito": _c("opcao", valores=["manter", "acelerar", "cortar"]),
                                              "velocidade": _c("num", min=1.5, max=8), "minimo_s": _c("num", min=0.4, max=10)},
                          ("jeito",), True),
    "pausa.mudar": _op("mudar esta pausa", {**_TEMPO, "jeito": _c("opcao", valores=["manter", "acelerar", "cortar"])},
                       ("video", "inicio", "fim", "jeito")),
    "volume.definir": _op("mudar o volume", {**_TEMPO, "ganho_db": _c("num", min=-60, max=12)},
                          ("video", "inicio", "fim", "ganho_db"), True),
    "musica.inserir": _op("pôr música", {**_MUSICA, "tmp": _c("tmp")}, ("faixa",), True),
    "musica.mudar": _op("mudar a música", {"id": _c("id", lista="musicas"), **_MUSICA}, ("id",), True),
    "musica.apagar": _op("tirar a música", {"id": _c("id", lista="musicas")}, ("id",), True),
    "legenda.trocar": _op("corrigir a legenda", {**_TEMPO, "de": _FALA, "para": _FALA, "todas": _c("bool")}, ("para",), True),
    "legenda.esconder": _op("esconder a legenda", {**_TEMPO, "ligado": _c("bool")}, ("video", "inicio", "fim"), True),
    "regra.definir": _op("criar uma regra", {"chave": _c("regra"), "valor": _c("valor_regra", nulo=True),
                                             "frase": _c("texto", max=200, linhas=1), "nos_cortes": _c("bool")},
                         ("chave", "valor"), True),
    "regra.apagar": _op("apagar a regra", {"chave": _c("regra")}, ("chave",)),
    # segue: a área anda com o alvo marcado no instante `s` (quem acha o caminho é o preparo, que grava `trilha` e `estado`)
    "desfoque.inserir": _op("borrar uma parte", {**_TEMPO, **_AREA, "tmp": _c("tmp"), "s": _c("seg"), "segue": _c("bool"),
                                                 "motivo": _c("opcao", valores=["rosto", "placa", "tela", "documento", "outro"])},
                            ("video", "x", "y", "w", "h")),
    "desfoque.mudar": _op("mudar o borrão", {"id": _c("id", lista="desfoques"), "inicio": _c("seg"), "fim": _c("seg"), **_AREA,
                                             "s": _c("seg"), "segue": _c("bool"),
                                             "motivo": _c("opcao", valores=["placa", "rosto", "tela", "documento", "outro"])}, ("id",)),
    "desfoque.apagar": _op("tirar o borrão que você pôs", {"id": _c("id", lista="desfoques")}, ("id",)),
    "placa.ignorar": _op("avisar que não é placa", {**_TEMPO, **_AREA}, ("video", "inicio", "fim", "x", "y", "w", "h")),
    "placa.voltar": _op("voltar a borrar", {"id": _c("id", lista="placas_ignoradas")}, ("id",)),
    "dado.ignorar": _op("avisar que não é dado pessoal", {**_TEMPO}, ("video", "inicio", "fim")),
    "dado.voltar": _op("voltar a esconder", {"id": _c("id", lista="dados_ignorados")}, ("id",)),
    # livre: a pessoa moveu e aumentou a imagem; x_pct e y_pct = centro do recorte, em % da filmagem
    "enquadramento.definir": _op("mudar o enquadramento", {**_TEMPO, "modo": _c("opcao", valores=["auto", "rosto", "duplo", "cinema", "livre"]),
                                                           "x_pct": _c("num", min=0, max=100), "y_pct": _c("num", min=0, max=100),
                                                           "escala": _c("num", min=1, max=4)}, ("video", "modo")),
    "formato.definir": _op("mudar o formato", {"formato": _c("opcao", valores=["vertical", "horizontal"])}, ("formato",)),
    "projeto.renomear": _op("mudar o nome", {"nome": _c("texto", max=80, linhas=1)}, ("nome",)),
}

REGRAS = {
    "legenda.ligada": _c("bool"), "legenda.tamanho": _c("num", min=40, max=200), "legenda.altura": _c("num", min=5, max=95),
    "legenda.cor": _c("cor"), "legenda.cor_destaque": _c("cor"), "legenda.estilo": _c("opcao", valores=ESTILOS_LEGENDA),
    "legenda.caixa_alta": _c("bool"), "legenda.fundo": _c("bool"), "legenda.palavras_por_vez": _c("int", min=1, max=6),
    "legenda.dinheiro": _c("dinheiro"), "legenda.hora": _c("opcao", valores=["algarismo", "extenso"]),
    "legenda.numeros": _c("opcao", valores=["algarismo", "extenso"]),
}

_FALTOU = {"texto": "Faltou o texto.", "video": "Faltou dizer em que vídeo.", "inicio": "Faltou dizer em que momento.",
           "fim": "Faltou dizer até onde.", "id": "Faltou dizer qual item.", "trecho": "Faltou dizer qual pedaço.",
           "nome": "Escreva um nome.", "faixa": "Faltou escolher a música.", "para": "Escreva como deve ficar.",
           "valor": "Faltou dizer como deve ficar."}


# ---------------------------------------------------------------------------------------------------- campos
def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        f = float(v)
    except OverflowError:
        return None
    return f if math.isfinite(f) else None


def limpar_texto(v, linhas: int = 4) -> str:
    """Texto para a tela: sem caracteres de controle, invisíveis ou de direção, e sem chave nem barra (viram comando no
    arquivo da legenda). Emoji composto continua inteiro."""
    s = unicodedata.normalize("NFC", str(v)).replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\\N", "\n").replace("\\n", "\n").replace("\\", "/").replace("{", "(").replace("}", ")").replace("\t", " ")
    s = "".join(ch for ch in s if ch == "\n" or ch == "\u200d" or unicodedata.category(ch) not in ("Cc", "Cf", "Cs", "Co", "Cn"))
    partes = [re.sub(r"[^\S\n]+", " ", p).strip() for p in s.split("\n")]
    partes = [p for p in partes if p]
    if len(partes) > linhas:
        partes = partes[:linhas - 1] + [" ".join(partes[linhas - 1:])]
    return "\n".join(partes)


def _pos(v) -> dict:
    if isinstance(v, str):
        v = {"modo": v}
    if not isinstance(v, dict):
        raise Recusa("Não entendi a posição.")
    x, y = _num(v.get("x_pct")), _num(v.get("y_pct"))
    modo = v.get("modo") or ("livre" if x is not None and y is not None else "auto")
    if modo not in ("alta", "media", "baixa", "livre", "auto"):
        raise Recusa("Não conheço essa posição.")
    out = {"modo": modo}
    if modo == "livre" and (x is None or y is None):
        raise Recusa("Faltou dizer o lugar na tela.")
    if x is not None and y is not None and modo in ("livre", "auto"):      # no "auto", o lugar que o app achou
        out.update(x_pct=round(min(max(x, 0.0), 100.0), 2), y_pct=round(min(max(y, 0.0), 100.0), 2))
    larg = _num(v.get("larg_pct"))
    if larg is not None:
        out["larg_pct"] = round(min(max(larg, 3.0), 200.0), 2)
    return out


def _ancora(v) -> dict:
    if not isinstance(v, dict) or v.get("em") not in ("fala", "tempo", "agulha", "inicio", "fim", "item", "selecao", "origem"):
        raise Recusa("Não entendi em que momento.")
    out = {"em": v["em"]}
    if v["em"] == "fala":
        out["texto"] = limpar_texto(v.get("texto") or "", 1)[:120]
        if not out["texto"]:
            raise Recusa("Faltou dizer qual fala.")
        oc = v.get("ocorrencia", 1)
        out["ocorrencia"] = "todas" if oc == "todas" else max(1, int(_num(oc) or 1))
    for k in ("t", "s"):
        if _num(v.get(k)) is not None:
            out[k] = round(max(0.0, _num(v[k])), 3)
    for k in ("id", "video", "borda"):
        if isinstance(v.get(k), str) and re.fullmatch(r"[\w-]{1,40}", v[k]):
            out[k] = v[k]
    return out


def _dinheiro(v) -> dict:
    if not isinstance(v, dict) or not (set(v) & {"cor", "prefixo"}):
        raise Recusa("Não entendi como o dinheiro deve aparecer.")
    out = {}
    if v.get("cor") is not None:
        out["cor"] = _campo(_c("cor"), v["cor"], {})
    if v.get("prefixo") is not None:
        out["prefixo"] = _campo(_c("bool"), v["prefixo"], {})
    if not out:
        raise Recusa("Não entendi como o dinheiro deve aparecer.")
    return out


def _campo(spec: dict, v, proj: dict, nome: str = ""):
    """Valor conferido e arrumado de um campo, ou Recusa."""
    t = spec["tipo"]
    if v is None:
        if spec.get("nulo"):
            return None
        raise Recusa("Faltou uma informação nesse pedido.")
    if t == "video":
        if not isinstance(v, str) or not video(proj, v):
            raise Recusa("Esse vídeo não está no projeto.")
        return v
    if t in ("seg", "num", "int"):
        f = _num(v)
        if f is None:
            raise Recusa("Faltou um número nesse pedido." if t != "seg" else "Não entendi o tempo.")
        lo, hi = spec.get("min", 0.0 if t == "seg" else -math.inf), spec.get("max", math.inf)
        f = min(max(f, lo), hi)
        return int(round(f)) if t == "int" else round(f, 4 if nome in ("x", "y", "w", "h") else 3)
    if t == "bool":
        if not isinstance(v, bool):
            raise Recusa("Não entendi se é para ligar ou desligar.")
        return v
    if t == "cor":
        m = re.fullmatch(r"#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})", v.strip()) if isinstance(v, str) else None
        if not m:
            raise Recusa("Não conheço essa cor.")
        h = m.group(1)
        return "#" + (h if len(h) == 6 else "".join(ch * 2 for ch in h)).upper()
    if t == "texto":
        if not isinstance(v, (str, int, float)) or isinstance(v, bool):
            raise Recusa("Não entendi o texto.")
        s = limpar_texto(v, spec.get("linhas", 1))
        if spec.get("linhas", 1) == 1:
            s = s.replace("\n", " ")
        if len(s) > spec["max"]:
            raise Recusa(f"Esse texto passou do limite de {spec['max']} letras.")
        return s
    if t == "opcao":
        if v not in spec["valores"]:
            raise Recusa(f"Não conheço essa opção: {limpar_texto(v, 1)[:30]}.")
        return v
    if t == "pos":
        return _pos(v)
    if t == "ancora":
        return _ancora(v)
    if t == "id":
        v = (proj.get("tmps") or {}).get(v, v) if isinstance(v, str) else v
        if not isinstance(v, str) or not _onde(proj, v, spec["lista"]):
            raise Recusa({"trechos": "Esse pedaço não está mais no vídeo.", "itens": "Esse item já foi apagado."}
                         .get(spec["lista"], "Isso já foi apagado."))
        return v
    if t == "tmp":
        if not isinstance(v, str) or not re.fullmatch(r"tmp-[\w-]{1,40}", v):
            raise Recusa("Pedido estragado.")
        return v
    if t == "chave":
        if not isinstance(v, str) or not re.fullmatch(r"[\w.-]{1,60}", v):
            raise Recusa("Não conheço essa opção.")
        return v
    if t == "ref":         # nome no acervo, ou arquivo DENTRO da pasta do projeto: nunca um caminho do PC
        if (not isinstance(v, str) or not 0 < len(v) <= 200 or v != v.strip() or v.startswith("/")
                or {"", ".", ".."} & set(v.split("/"))
                or re.search(r'[\\:*?"<>|\x00-\x1f]', v)):
            raise Recusa("Não achei esse arquivo.")
        return v
    if t == "params":
        if not isinstance(v, dict):
            raise Recusa("Pedido estragado.")
        out = {}
        for k, x in list(v.items())[:12]:
            if not isinstance(k, str) or not re.fullmatch(r"\w{1,30}", k):
                continue
            if isinstance(x, bool) or x is None:
                out[k] = x
            elif _num(x) is not None:
                out[k] = round(_num(x), 4)
            elif isinstance(x, str):
                out[k] = limpar_texto(x, 1)[:80]
        return out
    if t == "regra":
        if v not in REGRAS:
            raise Recusa("Essa regra não existe no app.")
        return v
    if t == "dinheiro":
        return _dinheiro(v)
    if t == "valor_regra":
        return v                       # conferido em _conf_regra, que sabe a chave
    raise Recusa("Pedido estragado.")


# ---------------------------------------------------------------------------------------------------- projeto
def novo_projeto(id: str = "", nome: str = "", formato: str = "vertical", canal: str = "", videos=()) -> dict:
    """Projeto limpo: cada vídeo inteiro, na ordem dada, sem nenhum item."""
    p = completar({"id": id, "nome": nome, "formato": formato if formato in ("vertical", "horizontal") else "vertical",
                   "canal": canal})
    return acrescentar_videos(p, videos)


def copiar(proj: dict) -> dict:
    """Cópia para mexer à vontade. Os pedidos antigos são compartilhados (ninguém altera um pedido no lugar): copiar
    centenas deles a cada gesto deixaria a tela lenta num PC fraco."""
    n = copy.deepcopy({k: v for k, v in proj.items() if k != "pedidos"})
    if isinstance(proj.get("pedidos"), list):
        n["pedidos"] = list(proj["pedidos"])
    return n


def completar(proj: dict) -> dict:
    """Põe no próprio dicionário o que faltar (projeto de versão antiga ou feito em teste)."""
    p = proj
    p.setdefault("versao", VERSAO)
    p.setdefault("rev", 0)
    for k, v in (("id", ""), ("nome", ""), ("formato", "vertical"), ("canal", "")):
        p.setdefault(k, v)
    for k in ("prox", "enquadramento", "tmps", "uids"):
        if not isinstance(p.get(k), dict):
            p[k] = {}
    for k in ("videos", "trechos", "itens", "riscos", "volumes", "musicas", "desfoques", "placas_ignoradas",
              "dados_ignorados", "regras",
              "pedidos", "pendencias", "refazer"):
        if not isinstance(p.get(k), list):
            p[k] = []
    if not isinstance(p.get("pausas"), dict):
        p["pausas"] = {}
    for k, v in PAUSAS_PADRAO.items():
        p["pausas"].setdefault(k, v)
    p["pausas"].setdefault("excecoes", [])
    if not isinstance(p.get("legenda"), dict):
        p["legenda"] = {}
    p["legenda"].setdefault("trocas", [])
    p["legenda"].setdefault("esconder", [])
    p.setdefault("rev_gerada", None)
    return p


def acrescentar_videos(proj: dict, videos, antes_de: str | None = None) -> dict:
    """Projeto com mais vídeos, cada um inteiro na linha do tempo (no fim, ou antes de um pedaço). O id do vídeo é dado
    por quem chama e nunca se repete."""
    n = completar(copiar(proj))
    for v in videos:
        if not isinstance(v, dict) or not v.get("id") or video(n, v["id"]):
            continue
        n["videos"].append(copy.deepcopy(v))
        if (_num(v.get("dur")) or 0) >= MIN_PEDACO:
            t = {"id": _id(n, "t"), "video": v["id"], "inicio": 0.0, "fim": round(float(v["dur"]), 3)}
            n["trechos"].insert(_lugar(n["trechos"], antes_de, None) if antes_de else len(n["trechos"]), t)
            if isinstance(n.get("base"), list):          # vídeo que chega depois também é do começo
                n["base"].insert(_lugar(n["base"], antes_de, None) if antes_de else len(n["base"]), dict(t))
    return n


def trazer_videos(proj: dict, videos, antes_de: str | None = None, por: str = "mao", quando: str = "", uid: str = "") -> dict:
    """Mais vídeos num projeto que já está aberto: entram como um pedido ("Trouxe 2 vídeos"), que dá para desfazer. O vídeo
    que já estava na lista só ganha o que faltava (o link que terminou de baixar). Mesmo `uid`: não traz duas vezes.
    -> como registrar(): {"projeto", "pedido": None se nenhum entrou na linha do tempo, "recusadas", "avisos"}"""
    if repetido(proj, uid) is not None:
        return _de_novo(completar(copiar(proj)), uid)
    n = completar(copiar(proj))
    if "base" not in n and not n["pedidos"]:
        n["base"] = copy.deepcopy(n["trechos"])
    chegaram = []
    for v in videos:
        if not isinstance(v, dict) or not v.get("id"):
            continue
        velho = video(n, v["id"])
        if velho:
            velho.update({k: copy.deepcopy(x) for k, x in v.items() if x is not None})
        else:
            n["videos"].append(copy.deepcopy(v))
        chegaram.append({"op": "video.inserir", "video": v["id"], "antes_de": antes_de})
    prontos = [o for o in chegaram if _dur(n, o["video"]) >= MIN_PEDACO and not familia(n, o["video"])]
    if not prontos:
        if n["videos"] != (proj.get("videos") or []):
            n["rev"] = int(n.get("rev") or 0) + 1
        return {"projeto": n, "pedido": None, "recusadas": [], "avisos": []}
    return registrar(n, prontos, por, "", "" if len(prontos) == 1 else f"Trouxe {len(prontos)} vídeos", uid, quando)


def video(proj: dict, vid: str) -> dict | None:
    return next((v for v in proj.get("videos") or [] if isinstance(v, dict) and v.get("id") == vid), None)


def item(proj: dict, id: str) -> dict | None:
    return _acha(proj.get("itens") or [], id)


def _acha(lista, id):
    return next((o for o in lista or [] if isinstance(o, dict) and o.get("id") == id), None)


def _onde(proj: dict, id: str, listas: str) -> dict | None:
    """O objeto com esse id em qualquer uma das listas ("itens|musicas")."""
    return next((o for o in (_acha(_lista(proj, n), id) for n in listas.split("|")) if o), None)


def _lista(proj: dict, nome: str) -> list:
    *pais, ultimo = nome.split(".")
    for p in pais:
        proj = proj.setdefault(p, {})
    return proj.setdefault(ultimo, [])


def _listas(*projs) -> list:
    """Nomes de todas as listas com id, com os pedaços de enquadramento de cada vídeo ("enquadramento.V1.partes")."""
    return [*LISTAS, *(f"enquadramento.{v}.partes" for v in dict.fromkeys(v for p in projs for v in p["enquadramento"]))]


def _letra(nome: str) -> str:
    return LISTAS.get(nome, "q")


def _id(proj: dict, letra: str) -> str:
    """Próximo id livre da letra. Sobe sempre: id apagado não volta a ser usado por outra coisa."""
    prox = proj.setdefault("prox", {})
    usados = [int(prox.get(letra) or 1) - 1]
    nome = next((k for k, x in LISTAS.items() if x == letra), "trechos" if letra == "t" else "")
    for o in (_lista(proj, nome) if nome else []):
        m = re.fullmatch(letra + r"(\d+)", str(o.get("id")))
        if m:
            usados.append(int(m.group(1)))
    k = max(usados) + 1
    prox[letra] = k + 1
    return f"{letra}{k}"


def _dur(proj: dict, vid: str) -> float:
    return _num((video(proj, vid) or {}).get("dur")) or 0.0


def _copia(o: dict) -> int:
    return int(o.get("copia") or 0)


def familia(proj: dict, vid: str, copia: int = 0) -> list:
    """Pedaços de um vídeo (do original ou de uma cópia), na ordem da linha do tempo."""
    return [t for t in proj.get("trechos") or [] if t.get("video") == vid and _copia(t) == copia]


def trecho_do_item(proj: dict, it: dict) -> dict | None:
    """Pedaço em que o item aparece, ou None (o pedaço foi cortado). Transição: o pedaço que começa nela."""
    if it.get("tipo") == "transicao":
        t = _acha(proj.get("trechos"), it.get("trecho"))
        return t if t and proj["trechos"][0] is not t else None
    a, b = float(it.get("inicio") or 0), float(it.get("fim") or 0)
    melhor, tam = None, 0.0
    for t in familia(proj, it.get("video"), _copia(it)):
        x = min(b, t["fim"]) - max(a, t["inicio"])
        if t["inicio"] - _PERTO <= a < t["fim"] - _PERTO:
            return t
        if x > max(tam, _PERTO):
            melhor, tam = t, x
    return melhor


def _apontar(n: dict) -> None:
    """Preenche o `trecho` dos itens nos vídeos com pedaço repetido, para o item não aparecer duas vezes."""
    repetidos = {t["video"] for t in n["trechos"] if _copia(t)}
    for it in n["itens"]:
        if it.get("tipo") == "transicao":
            continue
        if not it.get("inteiro") and it.get("video") in repetidos or _copia(it) and not it.get("inteiro"):
            it["trecho"] = (trecho_do_item(n, it) or {"id": "-"})["id"]
        else:
            it.pop("trecho", None)


def _soma_uniao(faixas: list) -> float:
    total, fim = 0.0, -math.inf
    for a, b in sorted(faixas):
        a = max(a, fim)
        if b > a:
            total, fim = total + b - a, b
    return total


def visivel(proj: dict) -> float:
    """Segundos de vídeo que ficaram: pedaços menos as palavras riscadas (sem contar pausas nem velocidade)."""
    total = 0.0
    for t in proj.get("trechos") or []:
        riscado = [(max(r["inicio"], t["inicio"]), min(r["fim"], t["fim"])) for r in proj.get("riscos") or []
                   if r.get("video") == t["video"] and r.get("ligado") is not False]
        total += t["fim"] - t["inicio"] - _soma_uniao([(a, b) for a, b in riscado if b > a])
    return total


# ---------------------------------------------------------------------------------------------------- conferência
def _alvo_copia(x: dict, proj: dict) -> int:
    """Número da cópia de um item: a do pedaço indicado (manda mais), o número que veio, ou o original (0)."""
    copia = int(x.pop("copia", 0) or 0)
    if x.get("trecho") and x.get("tipo") != "transicao":
        t = _acha(proj["trechos"], x.pop("trecho"))
        if t:
            return _copia(t)
    return copia


def _faixa(x: dict, proj: dict, lo: float, hi: float, padrao: float, nome: str = "") -> None:
    """Arruma início e fim: duração padrão quando falta o fim, limites do efeito e do vídeo. Passou do máximo do efeito:
    fica no máximo e avisa (`_aviso`), nunca corta calado."""
    d = _dur(proj, x["video"])
    if d and x["inicio"] > d + 0.5:
        raise Recusa(f"Esse vídeo só vai até {relogio(d)}.")
    if d:
        x["inicio"] = round(min(x["inicio"], max(0.0, d - lo)), 3)
    fim = x.get("fim")
    if fim is None or fim <= x["inicio"]:
        fim = x["inicio"] + padrao
    if nome and fim - x["inicio"] > hi + 0.01:
        x["_aviso"] = f"{nome} vai até {f'{hi:g}'.replace('.', ',')} segundos."
    fim = x["inicio"] + min(max(fim - x["inicio"], lo), hi)
    x["fim"] = round(min(fim, d) if d else fim, 3)


def _no_video(x: dict, proj: dict, copia: int) -> int:
    """Confere que o momento está no vídeo e devolve a cópia certa (se só a cópia tem aquele momento, é nela)."""
    copias = [copia] + sorted({_copia(t) for t in proj["trechos"] if t["video"] == x["video"]} - {copia})
    for c in copias:
        if any(min(x["fim"], t["fim"]) - max(x["inicio"], t["inicio"]) > _PERTO for t in familia(proj, x["video"], c)):
            return c
    raise Recusa("Esse momento foi cortado do vídeo.")


def _inteiro(x: dict, proj: dict) -> bool:
    """Item "o vídeo todo": guarda o primeiro pedaço como lugar."""
    if not x.get("inteiro"):
        x.pop("inteiro", None)
        return False
    if not proj["trechos"]:
        raise Recusa("O projeto está sem vídeo.")
    t = proj["trechos"][0]
    x.update(video=t["video"], inicio=t["inicio"], fim=t["fim"])
    return True


def _tempo_de_item(x: dict, proj: dict, lo: float, hi: float, padrao: float, nome: str = "") -> None:
    c = _alvo_copia(x, proj)
    if _inteiro(x, proj):
        return
    if x.get("video") is None or x.get("inicio") is None:
        raise Recusa("Faltou dizer em que momento.")
    _faixa(x, proj, lo, hi, padrao, nome)
    c = _no_video(x, proj, c)
    if c:
        x["copia"] = c


def _cabe_item(proj: dict) -> None:
    if len(proj["itens"]) >= MAX_ITENS:
        raise Recusa(f"Este projeto já tem {MAX_ITENS} itens. Apague algum antes de pôr outro.")


def _conf_texto_inserir(x, proj):
    _cabe_item(proj)
    if not x["texto"]:
        raise Recusa("Faltou o texto.")
    _tempo_de_item(x, proj, 0.3, 7200.0, 2.5)
    for k, v in (("estilo", "contorno"), ("pos", {"modo": "alta"}), ("tamanho", 100), ("cor", None), ("animacao", "pop")):
        x.setdefault(k, copy.deepcopy(v))


def _limites_do_item(it: dict) -> tuple:
    """(mínimo, máximo, nome para o aviso) da duração. Zoom esticado além do máximo passa a segurar (`fica`)."""
    if it["faixa"] == "efeito":
        e = EFEITOS[it["tipo"]]
        return e["min"], e["max"] if it["tipo"] != "zoom" else 7200.0, e["nome"]
    return 0.3 if it["faixa"] == "texto" else 0.1, 7200.0, ""


def _zoom_longo(x: dict, it: dict) -> None:
    if it.get("tipo") == "zoom" and not x.get("fica", it.get("fica")) and x["fim"] - x["inicio"] > EFEITOS["zoom"]["max"] + 0.01:
        x["fica"] = True


def _mudar_tempo(x, proj, it):
    if it.get("inteiro") and x.get("inteiro") is False:                 # deixou de ser do vídeo inteiro
        x.setdefault("inicio", it["inicio"])
        x.setdefault("fim", x["inicio"] + (2.5 if it["faixa"] == "texto" else 2.0))
    if any(k in x for k in ("video", "inicio", "fim")):
        _nao_inteiro(it, x)
        y = {"video": x.get("video", it["video"]), "inicio": x.get("inicio", it["inicio"]), "fim": x.get("fim", it["fim"])}
        if "inicio" in x and "fim" not in x:
            y["fim"] = y["inicio"] + (it["fim"] - it["inicio"])
        if y["fim"] <= y["inicio"]:
            raise Recusa("O fim ficou antes do começo.")
        lo, hi, nome = _limites_do_item(it)
        _faixa(y, proj, lo, hi, it["fim"] - it["inicio"], nome)
        c = _no_video(y, proj, _copia(it))
        if c != _copia(it):
            y["copia"] = c
        x.update(y)
        _zoom_longo(x, it)


def _nao_inteiro(it: dict, x: dict) -> None:
    if it.get("inteiro") and x.get("inteiro") is not False:
        raise Recusa("Isso aparece no vídeo inteiro. Desligue “vídeo inteiro” para escolher o momento.")


def _item_do_tipo(x, proj, faixa, nome):
    it = _acha(proj["itens"], x["id"])
    if it.get("faixa") != faixa:
        raise Recusa(f"Esse item não é {nome}.")
    if len(x) <= 2:
        raise Recusa("Faltou dizer o que mudar.")
    return it


def _conf_texto_mudar(x, proj):
    it = _item_do_tipo(x, proj, "texto", "um texto")
    if "texto" in x and not x["texto"]:
        raise Recusa("Faltou o texto.")
    if x.get("inteiro"):
        _inteiro(x, proj)
    else:
        _mudar_tempo(x, proj, it)


def _emenda(proj, vid, s, perto=1.5):
    """Pedaço que começa na emenda mais próxima daquele momento (ou None)."""
    melhor, dist = None, perto
    for a, b in zip(proj["trechos"], proj["trechos"][1:]):
        for v, x in ((a["video"], a["fim"]), (b["video"], b["inicio"])):
            if v == vid and abs(x - s) <= dist:
                melhor, dist = b, abs(x - s)
    return melhor


def _conf_efeito_inserir(x, proj):
    _cabe_item(proj)
    tipo = x["tipo"]
    e = EFEITOS[tipo]
    for k in list(x):                       # campo que não é deste efeito não atrapalha
        if k in _EFEITO and k not in e["campos"]:
            x.pop(k)
    if tipo == "transicao":
        x.setdefault("estilo", "flash")
        x.pop("copia", None)
        if not x.get("trecho"):
            if x.get("video") is None or x.get("inicio") is None:
                raise Recusa("Faltou dizer entre quais pedaços.")
            t = _emenda(proj, x["video"], x["inicio"])
            if t:
                x["trecho"] = t["id"]
            else:                           # sem emenda por perto: divide ali (quem aplica faz)
                t = next((t for t in proj["trechos"] if t["video"] == x["video"]
                          and t["inicio"] + 0.3 <= x["inicio"] <= t["fim"] - 0.3), None)
                if not t:
                    raise Recusa("Não achei uma emenda perto daí.")
                x["dividir"] = t["id"]
        elif proj["trechos"][0]["id"] == x["trecho"]:
            raise Recusa("A transição fica entre dois pedaços, e esse é o primeiro.")
        return
    if "x_pct" in x or "y_pct" in x:        # sem mira, o motor cresce em volta de 50, 40
        x.setdefault("x_pct", 50.0)
        x.setdefault("y_pct", 40.0)
    if tipo in ("velocidade", "replay"):
        x.setdefault("velocidade", 0.5 if tipo == "velocidade" else 0.7)
        if tipo == "replay":
            x["velocidade"] = min(max(x["velocidade"], 0.5), 1.0)
        elif abs(x["velocidade"] - 1.0) < 0.03:
            raise Recusa("Essa já é a velocidade normal.")
    if "intensidade" in e["campos"]:
        x.setdefault("intensidade", "media")
        if tipo != "zoom" and x["intensidade"] == "suave":
            x["intensidade"] = "leve"
    if tipo == "zoom" and x.get("fica") and x.get("fim") is None and x.get("video") and x.get("inicio") is not None:
        t = next((t for t in proj["trechos"] if t["video"] == x["video"] and t["inicio"] <= x["inicio"] < t["fim"]), None)
        if t:
            x["fim"] = t["fim"]                 # "dá zoom e fica": até o fim do pedaço
    lo, hi, nome = _limites_do_item({"faixa": "efeito", "tipo": tipo})
    _tempo_de_item(x, proj, lo, hi, e["dur"], nome)
    _zoom_longo(x, x)


def _conf_efeito_mudar(x, proj):
    it = _item_do_tipo(x, proj, "efeito", "um efeito")
    e = EFEITOS[it["tipo"]]
    for k in list(x):
        if k in _EFEITO and k not in e["campos"]:
            x.pop(k)
    if it["tipo"] == "transicao":
        for k in ("video", "inicio", "fim"):
            x.pop(k, None)
    if len(x) <= 2:
        raise Recusa(f"Isso não muda em {e['nome'].lower()}.")
    if it["tipo"] == "velocidade" and abs(x.get("velocidade", 0) - 1.0) < 0.03:
        raise Recusa("Essa já é a velocidade normal. Para tirar o efeito, apague o item.")
    if it["tipo"] == "replay" and "velocidade" in x:
        x["velocidade"] = min(max(x["velocidade"], 0.5), 1.0)
    _mudar_tempo(x, proj, it)
    if it["tipo"] == "zoom" and x.get("fica") is False and x.get("fim", it["fim"]) - x.get("inicio", it["inicio"]) > e["max"]:
        x["inicio"], x["fim"] = x.get("inicio", it["inicio"]), round(x.get("inicio", it["inicio"]) + e["max"], 3)


def _conf_midia_inserir(x, proj):
    _cabe_item(proj)
    if x.get("linha") is not None:          # narração: presa à posição no vídeo montado
        if x["midia"] != "som":
            raise Recusa("Só som pode ficar solto da cena.")
        x["dur"] = round(max(MENOR_NARRACAO, (x.get("fim") or 0) - (x.get("inicio") or 0)), 3)
        t = proj["trechos"][0] if proj["trechos"] else None
        if not t:
            raise Recusa("O projeto está sem vídeo.")
        x.update(video=t["video"], inicio=t["inicio"], fim=round(t["inicio"] + x["dur"], 3))
        for k in ("trecho", "copia"):
            x.pop(k, None)
    else:
        x.pop("linha", None)
        _tempo_de_item(x, proj, 0.1, 7200.0, 2.0)
    for k, v in (("nome", ""), ("comeco", 0.0), ("volume_db", 0), ("mudo", False), ("estado", "pronto")):
        x.setdefault(k, v)
    if x["midia"] != "som":
        x.setdefault("pos", {"modo": "auto"})
    else:
        x.pop("pos", None)


def _conf_midia_mudar(x, proj):
    it = _item_do_tipo(x, proj, "midia", "um meme, som ou imagem")
    if it.get("linha") is not None:         # narração: `linha`, `comeco` e `dur` (aparar); não tem lugar numa cena
        for k in ("video", "inicio", "fim", "inteiro"):
            x.pop(k, None)
        if x.get("linha") is None:
            x.pop("linha", None)
        if "dur" in x:
            x["dur"] = round(max(MENOR_NARRACAO, x["dur"]), 3)
            x["fim"] = round(it["inicio"] + x["dur"], 3)
        if len(x) <= 2:
            raise Recusa("Faltou dizer o que mudar.")
        return
    x.pop("linha", None)
    x.pop("dur", None)
    if len(x) <= 2:
        raise Recusa("Faltou dizer o que mudar.")
    if x.get("inteiro"):
        _inteiro(x, proj)
    else:
        _mudar_tempo(x, proj, it)


def _conf_item_mover(x, proj):
    it = _acha(proj["itens"], x["id"])
    if it["tipo"] == "transicao":
        raise Recusa("A transição fica na emenda. Apague esta e ponha na outra.")
    if it.get("linha") is not None:
        if x.get("linha") is None:
            raise Recusa("Faltou dizer para onde.")
        for k in ("video", "inicio", "fim", "copia", "trecho"):
            x.pop(k, None)
        return
    x.pop("linha", None)
    _nao_inteiro(it, x)
    c = _alvo_copia(x, proj) if ("copia" in x or "trecho" in x) else _copia(it)
    if x.get("inicio") is None and x.get("fim") is None:
        raise Recusa("Faltou dizer para onde.")
    x.setdefault("video", it["video"])
    x.setdefault("inicio", it["inicio"])
    if x.get("fim") is None:
        x["fim"] = x["inicio"] + (it["fim"] - it["inicio"])
    if x["fim"] <= x["inicio"]:
        raise Recusa("O fim ficou antes do começo.")
    lo, hi, nome = _limites_do_item(it)
    _faixa(x, proj, lo, hi, it["fim"] - it["inicio"], nome)
    _zoom_longo(x, it)
    x["copia"] = _no_video(x, proj, c)


def _conf_item_copiar(x, proj):
    _cabe_item(proj)
    it = _acha(proj["itens"], x["id"])
    if it["tipo"] == "transicao" or it.get("linha") is not None:
        raise Recusa("Esse item não dá para copiar assim.")
    _nao_inteiro(it, x)
    c = _alvo_copia(x, proj)
    x["fim"] = x["inicio"] + (it["fim"] - it["inicio"])
    lo, hi, _ = _limites_do_item(it)
    _faixa(x, proj, lo, hi, it["fim"] - it["inicio"])
    x["copia"] = _no_video(x, proj, c)


def _alvos_do_corte(x: dict, proj: dict) -> list:
    """Pedaços que o corte pega: o indicado; senão os do original; senão os da primeira cópia que tiver aquilo."""
    def pega(ts):
        return [t for t in ts if min(x["fim"], t["fim"]) - max(x["inicio"], t["inicio"]) > _PERTO]
    if x.get("trecho"):
        return pega([_acha(proj["trechos"], x["trecho"])])
    if x.get("copia"):
        return pega(familia(proj, x["video"], x["copia"]))
    for c in sorted({_copia(t) for t in proj["trechos"] if t["video"] == x["video"]}):
        if pega(familia(proj, x["video"], c)):
            return pega(familia(proj, x["video"], c))
    return []


def _conf_faixa(x, proj):
    if x["fim"] - x["inicio"] <= _PERTO:
        raise Recusa("O fim ficou antes do começo.")
    d = _dur(proj, x["video"])
    if d:
        if x["inicio"] >= d:
            raise Recusa(f"Esse vídeo só vai até {relogio(d)}.")
        x["fim"] = round(min(x["fim"], d), 3)


def _conf_cortar(x, proj):
    _conf_faixa(x, proj)
    if x.get("trecho") and _acha(proj["trechos"], x["trecho"])["video"] != x["video"]:
        raise Recusa("Esse pedaço é de outro vídeo.")
    alvos = _alvos_do_corte(x, proj)
    if not alvos:
        raise Recusa("Essa parte já está fora do vídeo.")
    sobra = sum(t["fim"] - t["inicio"] for t in proj["trechos"])
    tira = sum(min(x["fim"], t["fim"]) - max(x["inicio"], t["inicio"]) for t in alvos)
    if sobra - tira < MIN_PEDACO:
        raise Recusa("Isso apagaria o vídeo inteiro.")


def _conf_devolver(x, proj):
    _conf_faixa(x, proj)
    if not _faltas(proj, x["video"], x.get("copia") or 0, x["inicio"], x["fim"]):
        raise Recusa("Essa parte já está no vídeo.")


def _conf_video(x, proj):
    if _dur(proj, x["video"]) < MIN_PEDACO:
        raise Recusa("Esse vídeo ainda não está pronto para entrar.")
    if familia(proj, x["video"]):
        raise Recusa("Esse vídeo já está na linha do tempo.")
    x.setdefault("antes_de", None)


def _conf_dividir(x, proj):
    t = _acha(proj["trechos"], x["trecho"])
    if not t["inicio"] + MIN_PEDACO <= x["em"] <= t["fim"] - MIN_PEDACO:
        raise Recusa("Muito perto da beirada para dividir aqui.")


def _conf_aparar(x, proj):
    t = _acha(proj["trechos"], x["trecho"])
    if "inicio" not in x and "fim" not in x:
        raise Recusa("Faltou dizer até onde.")
    # estica só até o pedaço vizinho da mesma gravação: a mesma cena não toca duas vezes sem a pessoa copiar
    fam = [u for u in familia(proj, t["video"], _copia(t)) if u is not t]
    lo = max([u["fim"] for u in fam if u["fim"] <= t["inicio"] + _PERTO] + [0.0])
    hi = min([u["inicio"] for u in fam if u["inicio"] >= t["fim"] - _PERTO] + [math.inf])
    a, b = x.get("inicio", t["inicio"]), min(x.get("fim", t["fim"]), _dur(proj, t["video"]) or math.inf)
    if a < lo - _PERTO or b > hi + _PERTO:
        x["_aviso"] = "O pedaço vai só até onde começa o vizinho, para a mesma cena não tocar duas vezes."
    a, b = max(a, lo), min(b, hi)
    if b - a < MIN_PEDACO:
        raise Recusa("O pedaço ficaria curto demais.")
    if abs(a - t["inicio"]) < _PERTO and abs(b - t["fim"]) < _PERTO:
        raise Recusa("O pedaço já está assim.")
    x["inicio"], x["fim"] = round(a, 3), round(b, 3)


def _conf_mover_trecho(x, proj):
    ids = [t["id"] for t in proj["trechos"]]
    k = ids.index(x["trecho"])
    prox = ids[k + 1] if k + 1 < len(ids) else None
    x.setdefault("antes_de", None)
    if x["antes_de"] in (x["trecho"], prox):
        raise Recusa("O pedaço já está nesse lugar.")


def _conf_copiar_trecho(x, proj):
    if x.get("trecho"):
        t = _acha(proj["trechos"], x["trecho"])
        x.update(video=t["video"], inicio=t["inicio"], fim=t["fim"])
    elif any(x.get(k) is None for k in ("video", "inicio", "fim")):
        raise Recusa("Faltou dizer qual parte repetir.")
    _conf_faixa(x, proj)
    if not _alvos_do_corte(x, proj):
        raise Recusa("Essa parte está fora do vídeo.")
    x.setdefault("antes_de", None)
    if len(proj["trechos"]) >= 2000:
        raise Recusa("Este projeto já tem pedaços demais.")


def _cabe(proj, lista):
    if len(_lista(proj, lista)) >= MAX_LISTA:
        raise Recusa("Este projeto já tem mudanças demais desse tipo. Desfaça alguma antes.")


def _conf_riscar(x, proj):
    _cabe(proj, "riscos")
    _conf_faixa(x, proj)
    x.setdefault("texto", "")
    feitos = [(r["inicio"], r["fim"]) for r in proj["riscos"] if r["video"] == x["video"] and r.get("ligado") is not False]
    dentro = _soma_uniao([(max(a, x["inicio"]), min(b, x["fim"])) for a, b in feitos if min(b, x["fim"]) > max(a, x["inicio"])])
    if x["fim"] - x["inicio"] - dentro < 0.01:
        raise Recusa("Isso já está riscado.")


def _conf_devolver_fala(x, proj):
    if x.get("id"):
        return
    if any(x.get(k) is None for k in ("video", "inicio", "fim")):
        raise Recusa("Faltou dizer qual fala.")
    _conf_faixa(x, proj)
    if not any(r["video"] == x["video"] and min(r["fim"], x["fim"]) - max(r["inicio"], x["inicio"]) > _PERTO
               for r in proj["riscos"]):
        raise Recusa("Essa fala não está riscada.")


def _conf_musica(x, proj):
    if x["op"] == "musica.mudar" and len(x) <= 2:
        raise Recusa("Faltou dizer o que mudar.")
    if x["op"] == "musica.inserir":
        _cabe(proj, "musicas")
        for k, v in (("nome", ""), ("comeco", 0.0), ("volume", "medio"), ("ajuste", 0)):
            x.setdefault(k, v)
        if x.get("video") is None or x.get("inicio") is None:
            x["inteiro"] = True
    if x.get("inteiro"):
        for k in ("video", "inicio", "fim", "video_fim"):
            x.pop(k, None)
        return
    velho = _acha(proj["musicas"], x.get("id")) or {}
    if x.get("inteiro") is False and not any(k in x for k in ("video", "inicio")):
        if velho.get("inteiro") or not velho:
            raise Recusa("Faltou dizer onde a música começa.")
        x.pop("inteiro")
        if len(x) <= 2:
            raise Recusa("Essa música já não toca no vídeo inteiro.")
    if any(k in x for k in ("video", "inicio", "fim", "video_fim")):
        y = {k: x.get(k, velho.get(k)) for k in ("video", "inicio", "fim", "video_fim")}
        if "inicio" in x and "fim" not in x and "video_fim" not in x and velho.get("fim") is not None and not velho.get("video_fim"):
            y["fim"] = x["inicio"] + velho["fim"] - velho["inicio"]         # mudou de lugar: a duração fica
        if y["video"] is None or y["inicio"] is None:
            raise Recusa("Faltou dizer onde a música começa.")
        y["video_fim"] = y["video_fim"] or y["video"]
        d0, d1 = _dur(proj, y["video"]), _dur(proj, y["video_fim"])
        if d0 and y["inicio"] >= d0:
            raise Recusa(f"Esse vídeo só vai até {relogio(d0)}.")
        y["fim"] = d1 if y["fim"] is None else min(y["fim"], d1 or y["fim"])
        if y["video"] == y["video_fim"] and y["fim"] - y["inicio"] < 0.5:
            raise Recusa("O fim da música ficou antes do começo.")
        if y["video_fim"] == y["video"]:
            y.pop("video_fim")
            x.pop("video_fim", None)
            if velho.get("video_fim"):
                y["video_fim"] = None       # terminava em outro vídeo: agora termina neste
        x.update(y, inteiro=False)


def _conf_trocar(x, proj):
    _cabe(proj, "legenda.trocas")
    if not x["para"]:
        raise Recusa("Escreva como deve ficar.")
    if x.get("todas"):
        if not x.get("de"):
            raise Recusa("Faltou dizer qual palavra trocar.")
        for k in ("video", "inicio", "fim"):
            x.pop(k, None)
        return
    x["todas"] = False
    if any(x.get(k) is None for k in ("video", "inicio", "fim")):
        raise Recusa("Faltou dizer qual fala.")
    x.setdefault("de", "")
    _conf_faixa(x, proj)


def _conf_esconder(x, proj):
    _cabe(proj, "legenda.esconder")
    _conf_faixa(x, proj)
    x.setdefault("ligado", True)


def _conf_intervalo(x, proj):
    _cabe(proj, "volumes" if x["op"] == "volume.definir" else "pausas.excecoes")
    _conf_faixa(x, proj)


def _conf_regra(x, proj):
    if x.get("valor") is None:
        raise Recusa("Faltou dizer como deve ficar.")
    x["valor"] = _campo(REGRAS[x["chave"]], x["valor"], proj)


def _conf_regra_apagar(x, proj):
    if not any(r.get("chave") == x["chave"] for r in proj["regras"]):
        raise Recusa("Essa regra não está ligada.")


def _conf_area(x, proj):
    _cabe(proj, "desfoques" if x["op"] == "desfoque.inserir" else "placas_ignoradas")
    x["w"], x["h"] = round(min(x["w"], 1 - x["x"]), 4), round(min(x["h"], 1 - x["y"]), 4)
    if x["w"] <= 0.004 or x["h"] <= 0.004:
        raise Recusa("A área ficou pequena demais.")
    if x["op"] == "desfoque.inserir":
        _conf_segue(x, proj)
    if x.get("inicio") is None and x.get("fim") is None:
        x["inicio"], x["fim"] = 0.0, round(_dur(proj, x["video"]), 3)
    elif x.get("inicio") is None:
        x["inicio"] = 0.0
    elif x.get("fim") is None:
        x["fim"] = round(_dur(proj, x["video"]), 3)
    _conf_faixa(x, proj)
    if x["op"] == "desfoque.inserir":
        x.setdefault("motivo", "outro")


def _conf_segue(x, proj):
    """Borrão que anda com o alvo: começa parado em volta do instante marcado, e o preparo estica para os dois lados."""
    if not x.get("segue"):
        x.pop("segue", None)
        x.pop("s", None)
        return
    d = _dur(proj, x["video"])
    if x.get("s") is None:
        x["s"] = x.get("inicio") or 0.0
    if d and x["s"] >= d:
        raise Recusa(f"Esse vídeo só vai até {relogio(d)}.")
    x.setdefault("inicio", x["s"])
    if x.get("fim") is None:
        x["fim"] = round(min(x["s"] + 3.0, d or x["s"] + 3.0), 3)


def _conf_desfoque_mudar(x, proj):
    if len(x) <= 2:
        raise Recusa("Faltou dizer o que mudar.")
    d = _acha(proj["desfoques"], x["id"])
    y = {**d, **x}
    if "s" in x and x.get("segue") is not False:                # marcou o alvo de novo
        y["segue"] = x["segue"] = True
    if {"x", "y", "w", "h"} & set(x):
        y["w"], y["h"] = round(min(y["w"], 1 - y["x"]), 4), round(min(y["h"], 1 - y["y"]), 4)
        if y["w"] <= 0.004 or y["h"] <= 0.004:
            raise Recusa("A área ficou pequena demais.")
        x.update({k: y[k] for k in ("x", "y", "w", "h")})
    if "inicio" in x or "fim" in x:
        _conf_faixa(y, proj)
        x["inicio"], x["fim"] = y["inicio"], y["fim"]
    if y.get("segue"):
        total = _dur(proj, d["video"])
        if y.get("s") is None:
            x["s"] = y["s"] = y["inicio"]
        if total and y["s"] >= total:
            raise Recusa(f"Esse vídeo só vai até {relogio(total)}.")


def _conf_dado(x, proj):
    _cabe(proj, "dados_ignorados")
    _conf_faixa(x, proj)
    if x["fim"] - x["inicio"] > MAX_DADO:       # um engano de cada vez: isto não pode virar um jeito de desligar a proteção
        raise Recusa("Escolha só o pedaço da fala que não é dado pessoal.")


def _conf_enquadrar(x, proj):
    if x["modo"] != "livre":
        for k in ("x_pct", "y_pct", "escala"):
            x.pop(k, None)
    else:
        for k, v in (("x_pct", 50.0), ("y_pct", 50.0), ("escala", 1.0)):
            x.setdefault(k, v)
    if x["modo"] == "livre" or x.get("inicio") is not None or x.get("fim") is not None:
        x["inicio"] = x.get("inicio") or 0.0
        if x.get("fim") is None:
            x["fim"] = round(_dur(proj, x["video"]), 3)
        _conf_faixa(x, proj)
        if x["fim"] - x["inicio"] < MIN_ENQUADRE - _PERTO:
            raise Recusa("Escolha um pedaço de pelo menos meio segundo.")
        if len((proj["enquadramento"].get(x["video"]) or {}).get("partes") or ()) >= MAX_LISTA:
            raise Recusa("Este projeto já tem mudanças demais desse tipo. Desfaça alguma antes.")


def _conf_formato(x, proj):
    if proj.get("formato") == x["formato"]:
        raise Recusa("O vídeo já está " + ("em pé." if x["formato"] == "vertical" else "deitado."))


_CONFERIR = {
    "texto.inserir": _conf_texto_inserir, "texto.mudar": _conf_texto_mudar, "efeito.inserir": _conf_efeito_inserir,
    "efeito.mudar": _conf_efeito_mudar, "midia.inserir": _conf_midia_inserir, "midia.mudar": _conf_midia_mudar,
    "item.mover": _conf_item_mover, "item.copiar": _conf_item_copiar, "video.inserir": _conf_video, "trecho.cortar": _conf_cortar,
    "trecho.devolver": _conf_devolver, "trecho.dividir": _conf_dividir, "trecho.aparar": _conf_aparar,
    "trecho.mover": _conf_mover_trecho, "trecho.copiar": _conf_copiar_trecho, "fala.riscar": _conf_riscar,
    "fala.devolver": _conf_devolver_fala, "pausa.mudar": _conf_intervalo, "volume.definir": _conf_intervalo,
    "musica.inserir": _conf_musica, "musica.mudar": _conf_musica, "legenda.trocar": _conf_trocar,
    "legenda.esconder": _conf_esconder, "regra.definir": _conf_regra, "regra.apagar": _conf_regra_apagar,
    "desfoque.inserir": _conf_area, "desfoque.mudar": _conf_desfoque_mudar, "placa.ignorar": _conf_area, "dado.ignorar": _conf_dado, "formato.definir": _conf_formato,
    "enquadramento.definir": _conf_enquadrar,
}


def _validar(op, proj: dict) -> dict:
    if not isinstance(op, dict):
        raise Recusa("Pedido estragado.")
    nome = op.get("op")
    spec = OPS.get(nome) if isinstance(nome, str) else None
    if not spec:
        raise Recusa("O app não faz essa mudança.")
    x = {"op": nome}
    for c, s in spec["campos"].items():
        if c in op and (op[c] is not None or s.get("nulo")):
            x[c] = _campo(s, op[c], proj, c)
    for c in spec["exige"]:
        if x.get(c) is None or x.get(c) == "":
            raise Recusa(_FALTOU.get(c, "Faltou uma informação nesse pedido."))
    if nome in _CONFERIR:
        _CONFERIR[nome](x, proj)
    return x


def validar(op: dict, proj: dict) -> tuple:
    """(operação arrumada, None), ou (None, motivo em português). Não altera nada."""
    try:
        x = _validar(op, completar(copiar(proj)))
        x.pop("_aviso", None)
        return x, None
    except Recusa as e:
        return None, str(e)


# ---------------------------------------------------------------------------------------------------- pedaços
def _lugar(T: list, antes_de, depois_de) -> int:
    """Onde pôr um pedaço: depois do vizinho de antes, senão antes do vizinho de depois, senão no fim."""
    ids = [t["id"] for t in T]
    if depois_de in ids:
        return ids.index(depois_de) + 1
    if antes_de in ids:
        return ids.index(antes_de)
    return 0 if depois_de is None and antes_de is not None else len(T)


def _vizinhos(T: list, k: int) -> dict:
    return {"antes_de": T[k + 1]["id"] if k + 1 < len(T) else None, "depois_de": T[k - 1]["id"] if k else None}


def _faltas(proj: dict, vid: str, copia: int, a: float, b: float) -> list:
    """O que falta de [a, b] nos pedaços do vídeo: [(inicio, fim)]."""
    out, pos = [], a
    for x, y in sorted((t["inicio"], t["fim"]) for t in familia(proj, vid, copia)):
        if y <= pos + _PERTO:
            continue
        if x >= b - _PERTO:
            break
        if x > pos + _PERTO:
            out.append((round(pos, 3), round(x, 3)))
        pos = max(pos, y)
    if b > pos + _PERTO:
        out.append((round(pos, 3), round(b, 3)))
    return out


def _tirar_faixa(n: dict, t: dict, a: float, b: float, novo_id: str | None = None) -> dict | None:
    """Tira [a, b] de um pedaço (sobra menor que MIN_PEDACO sai junto). Devolve a inversa."""
    T = n["trechos"]
    x, y = max(a, t["inicio"]), min(b, t["fim"])
    if y - x <= _PERTO:
        return None
    if x - t["inicio"] < MIN_PEDACO:
        x = t["inicio"]
    if t["fim"] - y < MIN_PEDACO:
        y = t["fim"]
    x, y, k = round(x, 3), round(y, 3), T.index(t)
    dica = _vizinhos(T, k)
    if x <= t["inicio"] and y >= t["fim"]:
        dica.update(id=t["id"], dividido=t.get("dividido"))
        T.pop(k)
    elif x <= t["inicio"]:
        dica["dir"] = t["id"]
        t["inicio"] = y
    elif y >= t["fim"]:
        dica["esq"] = t["id"]
        t["fim"] = x
    else:
        d = {**copy.deepcopy(t), "id": novo_id if novo_id and not _acha(T, novo_id) else _id(n, "t"), "inicio": y}
        d.pop("dividido", None)
        t["fim"] = x
        T.insert(k + 1, d)
        dica.update(esq=t["id"], dir=d["id"])
    return {"op": "_trecho.por_faixa", "video": t["video"], "copia": _copia(t), "inicio": x, "fim": y,
            "dica": {k: v for k, v in dica.items() if v}}


def _por_faixa(n: dict, vid: str, copia: int, a: float, b: float, dica: dict) -> list:
    """Devolve [a, b] ao vídeo, só o que falta, no lugar de onde saiu. Devolve as inversas."""
    T, inv = n["trechos"], []
    for p, q in _faltas(n, vid, copia, a, b):
        fam = familia(n, vid, copia)
        esq = [t for t in fam if abs(t["fim"] - p) <= _PERTO]
        dir_ = [t for t in fam if abs(t["inicio"] - q) <= _PERTO]
        e = _acha(esq, dica.get("esq")) or (esq[0] if esq else None)
        d = _acha(dir_, dica.get("dir")) or (dir_[0] if dir_ else None)
        x = {"op": "_trecho.tirar_faixa", "video": vid, "copia": copia, "inicio": p, "fim": q}
        proprio = dica.get("id") and not _acha(T, dica["id"]) and q - p >= MIN_PEDACO      # saiu inteiro: volta inteiro
        if e and not proprio and (dica.get("esq") == e["id"] or not (d and dica.get("dir") == d["id"])):
            e["fim"], x["trecho"] = q, e["id"]
        elif d and not proprio:
            d["inicio"], x["trecho"] = p, d["id"]
        elif q - p >= MIN_PEDACO:
            e = {"id": dica["id"] if proprio else _id(n, "t"), "video": vid, "inicio": p, "fim": q}
            if copia:
                e["copia"] = copia
            if dica.get("dividido"):
                e["dividido"] = True
            T.insert(_lugar_no_tempo(n, e, dica), e)
            x["trecho"] = e["id"]
        else:
            continue
        # os dois lados de um corte voltam a ser um pedaço só; divisão feita pela pessoa continua dividida
        k = next(i for i, t in enumerate(T) if t["id"] == x["trecho"])
        if k + 1 < len(T) and _continua(T[k], T[k + 1]):
            x["novo_id"] = T[k + 1]["id"]
            T[k]["fim"] = T[k + 1]["fim"]
            T.pop(k + 1)
        if k and _continua(T[k - 1], T[k]):
            T[k - 1]["fim"] = T[k]["fim"]
            x.setdefault("novo_id", T[k]["id"])
            x["trecho"] = T[k - 1]["id"]
            T.pop(k)
        inv.append(x)
    return inv


def _continua(e: dict, d: dict) -> bool:
    return (e["video"] == d["video"] and _copia(e) == _copia(d) and abs(e["fim"] - d["inicio"]) <= _PERTO
            and not d.get("dividido"))


def _seguidos(T: list) -> list:
    """Vizinhos que são a mesma gravação seguida, sem divisão feita pela pessoa: [[id, id]]."""
    return [[e["id"], d["id"]] for e, d in zip(T, T[1:]) if _continua(e, d)]


def _lugar_no_tempo(n: dict, novo: dict, dica: dict) -> int:
    """Onde pôr um pedaço que volta: encostado em quem ele saiu (`esq`, `dir`) ou entre os vizinhos de quando saiu
    (`depois_de`, `antes_de`); sem nenhum deles, na ordem do tempo do próprio vídeo."""
    T, fam, mesmo = n["trechos"], familia(n, novo["video"], _copia(novo)), novo["video"]
    lugar = {t["id"]: k for k, t in enumerate(T)}
    antes = [t for t in fam if t["fim"] <= novo["inicio"] + _PERTO]
    depois = [t for t in fam if t["inicio"] >= novo["fim"] - _PERTO]
    e, d, a, b = (lugar.get(dica.get(k)) for k in ("esq", "dir", "depois_de", "antes_de"))
    if e is None and d is None and a is not None and b == a + 1:
        return b
    if e is None and d is None and a is None and b is None:
        if antes:
            e = lugar[max(antes, key=lambda t: t["fim"])["id"]]
        elif depois:
            d = lugar[min(depois, key=lambda t: t["inicio"])["id"]]
        else:
            return _lugar_do_video(n, mesmo)

    def separa(k):                          # entre dois pedaços seguidos de outro vídeo não é lugar
        return 0 < k < len(T) and T[k]["video"] == T[k - 1]["video"] != mesmo and T[k - 1]["fim"] <= T[k]["inicio"] + _PERTO
    if e is not None or (d is None and a is not None):
        k = (e if e is not None else a) + 1
        while k < len(T) and (T[k] in antes or separa(k)):
            k += 1
    else:
        k = d if d is not None else b
        while k and (T[k - 1] in depois or separa(k)):
            k -= 1
    return k


def _lugar_do_video(n: dict, vid: str) -> int:
    """Vídeo que não tem mais nenhum pedaço: volta na ordem em que os vídeos entraram no projeto."""
    ordem = [v["id"] for v in n["videos"]]
    depois = set(ordem[ordem.index(vid) + 1:]) if vid in ordem else set()
    return next((k for k, t in enumerate(n["trechos"]) if t["video"] in depois), len(n["trechos"]))


def _dividir(n: dict, t: dict, em: float, novo_id: str | None = None) -> dict:
    d = {**copy.deepcopy(t), "id": novo_id if novo_id and not _acha(n["trechos"], novo_id) else _id(n, "t"),
         "inicio": round(em, 3), "dividido": True}
    t["fim"] = round(em, 3)
    n["trechos"].insert(n["trechos"].index(t) + 1, d)
    return d


# ---------------------------------------------------------------------------------------------------- aplicar
def _por_item(n: dict, x: dict, c: dict, faixa: str, tipo: str) -> dict:
    campos = {k: v for k, v in x.items() if k not in ("op", "tmp", "dividir", "tipo")}
    it = {"id": _id(n, "i"), "faixa": faixa, "tipo": tipo, **campos, "ligado": True, "por": c["por"], "pedido": c["pedido"]}
    n["itens"].append(it)
    _tmp(n, x, it["id"])
    return it


def _tmp(n: dict, x: dict, id_: str) -> None:
    """Guarda o id provisório da tela (`tmp-...`) para as próximas operações que ainda o usarem."""
    if x.get("tmp"):
        n["tmps"][x["tmp"]] = id_
        for k in list(n["tmps"])[:-100]:
            n["tmps"].pop(k)


def _mudar(o: dict, x: dict, fora=("op", "id", "tmp", "trecho")) -> None:
    for k, v in x.items():
        if k not in fora:
            o[k] = copy.deepcopy(v)
    if o.get("copia") == 0:
        o.pop("copia")
    if o.get("inteiro") is False:
        o.pop("inteiro")


def _abrir(n: dict, nome: str, vid: str, a: float, b: float, filtro=None, menor: float = 0.05) -> None:
    """Abre espaço numa lista de intervalos: tira [a, b] dos que já existem ali (o novo pedido vale por cima)."""
    lista = _lista(n, nome)
    for o in list(lista):
        if o.get("video") != vid or (filtro and not filtro(o)) or o["fim"] <= a + _PERTO or o["inicio"] >= b - _PERTO:
            continue
        esq, dir_ = a - o["inicio"] >= menor, o["fim"] - b >= menor
        if esq and dir_:
            novo = {**copy.deepcopy(o), "id": _id(n, _letra(nome)), "inicio": round(b, 3), "parte_de": o["id"]}
            if o.get("parte_de"):           # neto: se o avô for desfeito, ele sai junto mesmo que o pai já tenha saído
                novo["avos"] = [*(o.get("avos") or []), o["parte_de"]]
            lista.insert(lista.index(o) + 1, novo)
        if esq:
            o["fim"] = round(a, 3)
        elif dir_:
            o["inicio"] = round(b, 3)
        else:
            lista.remove(o)


def _ap_texto(n, x, c):
    _por_item(n, x, c, "texto", "texto")


def _ap_efeito(n, x, c):
    if x["tipo"] == "transicao":
        if x.get("dividir"):
            t = _acha(n["trechos"], x["dividir"])
            d = _dividir(n, t, x["inicio"])
            c["inv"].append({"op": "_trecho.juntar", "esq": t["id"], "dir": d["id"]})
            x["trecho"] = d["id"]
        t = _acha(n["trechos"], x["trecho"])
        x.update(video=t["video"], inicio=t["inicio"], fim=round(min(t["inicio"] + EFEITOS["transicao"]["dur"], t["fim"]), 3))
        n["itens"][:] = [i for i in n["itens"] if not (i["tipo"] == "transicao" and i.get("trecho") == t["id"])]
    elif x["tipo"] in ("velocidade", "replay"):
        _abrir(n, "itens", x["video"], x["inicio"], x["fim"], menor=EFEITOS[x["tipo"]]["min"],
               filtro=lambda i: i["tipo"] in ("velocidade", "replay") and _copia(i) == int(x.get("copia") or 0))
    _por_item(n, x, c, "efeito", x["tipo"])


def _ap_midia(n, x, c):
    _por_item(n, x, c, "midia", "midia")


def _ap_item_mudar(n, x, c):
    it = _acha(n["itens"], x["id"])
    _mudar(it, x)
    if any(k in x for k in ("video", "inicio")):
        it.pop("ancora", None)              # mexeu no lugar à mão: não segue mais a fala


def _ap_ligar(n, x, c):
    _onde(n, x["id"], "itens|musicas|riscos")["ligado"] = x["ligado"]


def _ap_apagar(n, x, c):
    n["itens"].remove(_acha(n["itens"], x["id"]))


def _ap_copiar(n, x, c):
    it = copy.deepcopy(_acha(n["itens"], x["id"]))
    for k in ("ancora", "copia", "parte_de", "avos", "trecho", "motivo", "grupo"):
        it.pop(k, None)
    it.update(id=_id(n, "i"), video=x["video"], inicio=x["inicio"], fim=x["fim"], ligado=True, por=c["por"], pedido=c["pedido"])
    if x.get("copia"):
        it["copia"] = x["copia"]
    n["itens"].append(it)
    _tmp(n, x, it["id"])


def _ap_video(n, x, c):
    T, vid, dur = n["trechos"], x["video"], round(_dur(n, x["video"]), 3)
    T.insert(_lugar(T, x["antes_de"], None) if x["antes_de"] else len(T), {"id": _id(n, "t"), "video": vid, "inicio": 0.0, "fim": dur})
    c["inv"].append({"op": "_trecho.tirar_faixa", "video": vid, "copia": 0, "inicio": 0.0, "fim": dur})
    c["cob"].append([vid, 0, 1, 0.0, dur])


def _ap_cortar(n, x, c):
    alvos = _alvos_do_corte(x, n)
    copia = _copia(alvos[0]) if alvos else 0
    antes = _cobre(n, x["video"], copia)
    pedido = [] if x.get("trecho") else [(x["inicio"], x["fim"])]       # vale mesmo onde outro corte já tinha passado
    for t in alvos:
        inv = _tirar_faixa(n, t, x["inicio"], x["fim"])
        if inv:
            c["inv"].append(inv)
    c["cob"] += [[x["video"], copia, -1, a, b] for a, b in _uniao(pedido + _menos(antes, _cobre(n, x["video"], copia)))]


def _ap_devolver(n, x, c):
    copia = x.get("copia") or 0
    c["inv"] += _por_faixa(n, x["video"], copia, x["inicio"], x["fim"], {})
    c["cob"].append([x["video"], copia, 1, x["inicio"], x["fim"]])


def _ap_dividir(n, x, c):
    t = _acha(n["trechos"], x["trecho"])
    d = _dividir(n, t, x["em"])
    _tmp(n, x, d["id"])
    c["inv"].append({"op": "_trecho.juntar", "esq": t["id"], "dir": d["id"]})


def _ap_aparar(n, x, c):
    t = _acha(n["trechos"], x["trecho"])
    vid, copia, a0, b0, a1, b1 = t["video"], _copia(t), t["inicio"], t["fim"], x["inicio"], x["fim"]
    t["inicio"], t["fim"] = a1, b1
    # as inversas são aplicadas de trás para a frente: primeiro volta o que saiu, depois sai o que entrou
    for a, b in ((a1, min(a0, b1)), (max(b0, a1), b1)):
        if b - a > _PERTO:
            c["cob"].append([vid, copia, 1, a, b])
            c["inv"].append({"op": "_trecho.tirar_faixa", "video": vid, "copia": copia, "inicio": a, "fim": b, "trecho": t["id"]})
    for a, b, lado in ((a0, min(a1, b0), "dir"), (max(b1, a0), b0, "esq")):
        if b - a > _PERTO:
            c["cob"].append([vid, copia, -1, a, b])
            c["inv"].append({"op": "_trecho.por_faixa", "video": vid, "copia": copia, "inicio": a, "fim": b, "dica": {lado: t["id"]}})


def _ap_mover(n, x, c):
    T = n["trechos"]
    k = next(i for i, t in enumerate(T) if t["id"] == x["trecho"])
    c["inv"].append({"op": "_trecho.mover", "trecho": x["trecho"], **_vizinhos(T, k)})
    t = T.pop(k)
    ids = [y["id"] for y in T]
    T.insert(ids.index(x["antes_de"]) if x["antes_de"] in ids else len(T), t)


def _ap_copiar_trecho(n, x, c):
    alvos = [(max(x["inicio"], t["inicio"]), min(x["fim"], t["fim"]), copy.deepcopy(t)) for t in _alvos_do_corte(x, n)]
    num = max(int(n["prox"].get("copia") or 1), 1 + max(_copia(t) for t in n["trechos"]))      # nunca se repete
    n["prox"]["copia"] = num + 1
    ids = [t["id"] for t in n["trechos"]]
    k = ids.index(x["antes_de"]) if x["antes_de"] in ids else len(ids)
    for a, b, t in alvos:
        if b - a < MIN_PEDACO:
            continue
        novo = {**t, "id": _id(n, "t"), "inicio": round(a, 3), "fim": round(b, 3), "copia": num}
        novo.pop("dividido", None)
        n["trechos"].insert(k, novo)
        k += 1
        c["cob"].append([novo["video"], num, 1, novo["inicio"], novo["fim"]])
        _tmp(n, x, novo["id"])
    c["inv"].append({"op": "_trecho.tirar_copia", "copia": num})


def _ap_riscar(n, x, c):
    igual = next((r for r in n["riscos"] if r["video"] == x["video"] and abs(r["inicio"] - x["inicio"]) < 0.01
                  and abs(r["fim"] - x["fim"]) < 0.01), None)
    if igual:                               # estava desligado: liga de novo
        igual["ligado"] = True
        return
    n["riscos"].append({"id": _id(n, "r"), **{k: x[k] for k in ("video", "inicio", "fim", "texto")}, "ligado": True})


def _ap_devolver_fala(n, x, c):
    if x.get("id"):
        n["riscos"].remove(_acha(n["riscos"], x["id"]))
    else:
        _abrir(n, "riscos", x["video"], x["inicio"], x["fim"], menor=0.03)


def _ap_pausas(n, x, c):
    _mudar(n["pausas"], x)


def _ap_pausa(n, x, c):
    _abrir(n, "pausas.excecoes", x["video"], x["inicio"], x["fim"])
    if x["jeito"] != n["pausas"]["jeito"]:
        n["pausas"]["excecoes"].append({"id": _id(n, "e"), **{k: x[k] for k in ("video", "inicio", "fim", "jeito")}})


def _ap_volume(n, x, c):
    _abrir(n, "volumes", x["video"], x["inicio"], x["fim"])
    if abs(x["ganho_db"]) >= 0.1:
        n["volumes"].append({"id": _id(n, "v"), **{k: x[k] for k in ("video", "inicio", "fim", "ganho_db")}})


def _ap_musica(n, x, c):
    m = {"id": _id(n, "m"), **{k: v for k, v in x.items() if k not in ("op", "tmp")}, "ligado": True}
    if not m.get("inteiro"):
        m.pop("inteiro", None)
    n["musicas"].append(m)
    _tmp(n, x, m["id"])


def _ap_musica_mudar(n, x, c):
    m = _acha(n["musicas"], x["id"])
    _mudar(m, x)
    if x.get("inteiro"):
        for k in ("video", "inicio", "fim", "video_fim"):
            m.pop(k, None)
    elif m.get("video_fim") in (None, m.get("video")):
        m.pop("video_fim", None)


def _ap_musica_apagar(n, x, c):
    n["musicas"].remove(_acha(n["musicas"], x["id"]))


def _ap_trocar(n, x, c):
    lista = n["legenda"]["trocas"]
    if x["todas"]:
        lista[:] = [t for t in lista if not (t.get("todas") and str(t.get("de")).casefold() == x["de"].casefold())]
        lista.append({"id": _id(n, "c"), "de": x["de"], "para": x["para"], "todas": True})
        return
    fora = [t for t in lista if not t.get("todas") and t.get("video") == x["video"]
            and min(t["fim"], x["fim"]) - max(t["inicio"], x["inicio"]) > _PERTO]
    if len(fora) == 1 and abs(fora[0]["inicio"] - x["inicio"]) < 0.01 and abs(fora[0]["fim"] - x["fim"]) < 0.01:
        x["de"] = fora[0]["de"] or x["de"]          # correção da correção: `de` continua sendo o que a fala transcreveu
    lista[:] = [t for t in lista if t not in fora]
    lista.append({"id": _id(n, "c"), **{k: x[k] for k in ("video", "inicio", "fim", "de", "para")}, "todas": False})


def _ap_esconder(n, x, c):
    _abrir(n, "legenda.esconder", x["video"], x["inicio"], x["fim"])
    if x["ligado"]:
        n["legenda"]["esconder"].append({"id": _id(n, "s"), **{k: x[k] for k in ("video", "inicio", "fim")}})


def _ap_regra(n, x, c):
    r = next((r for r in n["regras"] if r.get("chave") == x["chave"]), None)
    if not r:
        r = {"id": _id(n, "g"), "chave": x["chave"], "nos_cortes": None}
        n["regras"].append(r)
    if isinstance(x["valor"], dict) and isinstance(r.get("valor"), dict):
        r["valor"] = {**r["valor"], **x["valor"]}          # "deixa azul" não desliga o R$ pedido antes
    else:
        r["valor"] = copy.deepcopy(x["valor"])
    for k in ("frase", "nos_cortes"):
        if k in x:
            r[k] = x[k]


def _ap_regra_apagar(n, x, c):
    n["regras"][:] = [r for r in n["regras"] if r.get("chave") != x["chave"]]


def _ap_desfoque(n, x, c):
    d = {"id": _id(n, "d"), **{k: x[k] for k in ("video", "inicio", "fim", "x", "y", "w", "h", "motivo", "s", "segue") if k in x}}
    if d.get("segue"):
        d["estado"] = "seguindo"
    n["desfoques"].append(d)
    _tmp(n, x, d["id"])


def _ap_desfoque_mudar(n, x, c):
    d = _acha(n["desfoques"], x["id"])
    novo = {**d, **{k: v for k, v in x.items() if k not in ("op", "id")}}
    if not novo.get("segue"):               # voltou a ser uma caixa parada
        for k in ("segue", "s", "trilha", "estado"):
            novo.pop(k, None)
    elif any(novo.get(k) != d.get(k) for k in ("x", "y", "w", "h", "s", "segue")):
        novo.pop("trilha", None)            # outro alvo: o caminho de antes não serve
        novo["estado"] = "seguindo"
    elif novo["inicio"] < d["inicio"] - _PERTO or novo["fim"] > d["fim"] + _PERTO:
        novo["estado"] = "seguindo"         # esticou: falta achar o caminho do pedaço novo
    d.clear()
    d.update(novo)


def _ap_desfoque_apagar(n, x, c):
    n["desfoques"].remove(_acha(n["desfoques"], x["id"]))


def _ap_placa(n, x, c):
    n["placas_ignoradas"].append({"id": _id(n, "p"), **{k: x[k] for k in ("video", "inicio", "fim", "x", "y", "w", "h")}})


def _ap_placa_voltar(n, x, c):
    n["placas_ignoradas"].remove(_acha(n["placas_ignoradas"], x["id"]))


def _ap_dado_voltar(n, x, c):
    n["dados_ignorados"].remove(_acha(n["dados_ignorados"], x["id"]))


def _ap_dado(n, x, c):
    n["dados_ignorados"].append({"id": _id(n, "b"), **{k: x[k] for k in ("video", "inicio", "fim")}})


def _ap_enquadrar(n, x, c):
    if "inicio" not in x:                   # o vídeo todo: os pedaços de antes saem
        n["enquadramento"][x["video"]] = {"modo": x["modo"]}
        return
    nome = f"enquadramento.{x['video']}.partes"
    _abrir(n, nome, x["video"], x["inicio"], x["fim"], menor=MIN_ENQUADRE)
    _lista(n, nome).append({"id": _id(n, "q"), **{k: x[k] for k in ("video", "inicio", "fim", "modo", "x_pct", "y_pct", "escala") if k in x}})


def _ap_formato(n, x, c):
    n["formato"] = x["formato"]


def _ap_nome(n, x, c):
    n["nome"] = x["nome"]


# --- internas (desfazer e refazer): nunca recusam; se o alvo já mudou, não fazem nada
def _in_tirar(n, x, c):
    lista, ficam = _lista(n, x["lista"]), x.get("ficam") or ()      # `ficam`: já existiam sem ele (refazer um "apagar")
    lista[:] = [o for o in lista if o["id"] != x["id"] and (o["id"] in ficam or x["id"] not in _linhagem(o))]


def _linhagem(o: dict) -> list:
    """De quais itens este nasceu, por divisão."""
    return [*(o.get("avos") or []), *([o["parte_de"]] if o.get("parte_de") else [])]


def _in_por(n, x, c):
    lista = _lista(n, x["lista"])
    if not _acha(lista, x["obj"]["id"]):
        lista.insert(min(int(x.get("pos", len(lista))), len(lista)), copy.deepcopy(x["obj"]))


def _raiz(n: dict, nome: str) -> dict:
    return {"@raiz": n, "@pausas": n["pausas"]}[nome]


def _in_enquadrar(n, x, c):
    """O modo do vídeo todo (os pedaços têm inversa própria)."""
    e = n["enquadramento"].setdefault(x["video"], {})
    if e.get("modo") == x["de"]:
        e.pop("modo", None)
        if x["para"]:
            e["modo"] = x["para"]


def _enxugar(n: dict) -> None:
    for v, e in list(n["enquadramento"].items()):
        if not e.get("partes"):
            e.pop("partes", None)
        if not e:
            n["enquadramento"].pop(v)


_LUGAR = ("video", "copia", "inicio", "fim", "video_fim")      # onde uma coisa está: volta tudo junto ou não volta


def _in_campos(n, x, c):
    o = _raiz(n, x["lista"]) if x["lista"].startswith("@") else _acha(_lista(n, x["lista"]), x["id"])
    if o is None:
        return
    igual = {m["c"]: ("de" in m) == (m["c"] in o) and ("de" not in m or o[m["c"]] == m["de"]) for m in x["campos"]}
    lugar = [k for k in igual if k in _LUGAR]
    if "inicio" in lugar and "fim" in lugar and not all(igual[k] for k in lugar):
        # o pedido tinha mudado de lugar e outro mexeu depois: se só aparou, volta para onde estava; se levou embora, fica
        volta = all(igual[k] for k in lugar if k not in ("inicio", "fim")) and (igual["inicio"] or igual["fim"])
        igual.update((k, volta) for k in lugar)
    antes = {k: o[k] for k in _LUGAR if k in o}
    for m in x["campos"]:
        if not igual[m["c"]]:
            continue                        # outro pedido mexeu nesse campo depois: fica o dele
        if "para" in m:
            o[m["c"]] = copy.deepcopy(m["para"])
        else:
            o.pop(m["c"], None)
    if lugar and not _cabe_ali(n, o):       # uma ponta de cada pedido não dá um lugar que exista: fica o do último
        for k in _LUGAR:
            o.pop(k, None)
        o.update(antes)


def _cabe_ali(n: dict, o: dict) -> bool:
    if o.get("inicio") is None or o.get("fim") is None:
        return True
    fim_em = o.get("video_fim") or o.get("video")
    return o["inicio"] >= 0 and o["inicio"] < _dur(n, o.get("video")) and o["fim"] <= _dur(n, fim_em) + _PERTO \
        and (fim_em != o.get("video") or o["fim"] - o["inicio"] >= 0.03 - _PERTO)


def _in_tirar_faixa(n, x, c):
    t = _acha(n["trechos"], x.get("trecho"))
    alvos = [t] if t and t["video"] == x["video"] and t["inicio"] < x["fim"] and t["fim"] > x["inicio"] else \
        familia(n, x["video"], x["copia"])
    for t in list(alvos):
        if len(n["trechos"]) == 1 and t["inicio"] >= x["inicio"] - _PERTO and t["fim"] <= x["fim"] + _PERTO:
            continue                        # nunca deixa o projeto sem nenhum pedaço
        inv = _tirar_faixa(n, t, x["inicio"], x["fim"], x.get("novo_id"))
        if inv:
            c["inv"].append(inv)


def _in_por_faixa(n, x, c):
    c["inv"] += _por_faixa(n, x["video"], x["copia"], x["inicio"], x["fim"], x.get("dica") or {})


def _in_mover(n, x, c):
    T = n["trechos"]
    k = next((i for i, t in enumerate(T) if t["id"] == x["trecho"]), None)
    if k is None:
        return
    c["inv"].append({"op": "_trecho.mover", "trecho": x["trecho"], **_vizinhos(T, k)})
    t = T.pop(k)
    T.insert(_lugar_no_tempo(n, t, x), t)


def _in_tirar_copia(n, x, c):
    """Tira a cópia inteira, mesmo que ela tenha sido dividida ou cortada depois."""
    T = n["trechos"]
    if all(_copia(t) == x["copia"] for t in T):
        return
    for t in [t for t in T if _copia(t) == x["copia"]]:
        k = T.index(t)
        c["inv"].append({"op": "_trecho.por", "obj": copy.deepcopy(t), **_vizinhos(T, k)})
        T.pop(k)


def _in_por_trecho(n, x, c):
    if not _acha(n["trechos"], x["obj"]["id"]):
        n["trechos"].insert(_lugar_no_tempo(n, x["obj"], x), copy.deepcopy(x["obj"]))
        c["inv"].append({"op": "_trecho.tirar_copia", "copia": _copia(x["obj"])})


def _in_juntar(n, x, c):
    T = n["trechos"]
    e, d = _acha(T, x["esq"]), _acha(T, x["dir"])
    if e and d and T.index(d) == T.index(e) + 1 and abs(e["fim"] - d["inicio"]) <= _PERTO:
        c["inv"].append({"op": "_trecho.dividir", "trecho": e["id"], "em": d["inicio"], "novo_id": d["id"]})
        e["fim"] = d["fim"]
        T.remove(d)
    elif d:
        d.pop("dividido", None)         # um corte passou pela divisão: ela deixa de valer se o corte voltar


def _in_exato(n, x, c):
    """Desfaz mudanças nos pedaços. Se ninguém mexeu neles depois, volta exatamente ao que era; se mexeram, usa o jeito
    que respeita o que veio depois (`senao`)."""
    ras = {"trechos": copy.deepcopy(n["trechos"]), "videos": n["videos"], "prox": dict(n["prox"])}
    for s in x["senao"]:
        _INTERNAS[s["op"]](ras, s, c)       # também junta as inversas desse jeito, para o refazer
    novo = _exato(n["trechos"], x)
    if novo:
        n["trechos"] = novo
    else:
        n["trechos"], n["prox"], c["exato"] = ras["trechos"], ras["prox"], False


def _exato(T: list, x: dict) -> list | None:
    """Os pedaços como eram, ou None se outro pedido mexeu neles (ou ali do lado) depois."""
    T = copy.deepcopy(T)
    ids = [t["id"] for t in T]
    if (any(_acha(T, o["id"]) != o for o in x["tira"] + [m["de"] for m in x["muda"]]) or any(p["obj"]["id"] in ids for p in x["poe"])
            or x.get("ordem") and ids != x["ordem"]["de"] or any(ids.index(j) != ids.index(i) + 1 for i, j in x["juntos"])):
        return None
    fora, soltos = {o["id"] for o in x["tira"]}, _seguidos(T) + x["soltos"]
    T = [t for t in T if t["id"] not in fora]
    ids = [t["id"] for t in T] + [None]
    for e, d in [] if x.get("ordem") else x["vaos"]:       # quem volta cabe exatamente onde estava (com a ordem toda igual, cabe)
        if e not in ids or d not in ids or ids.index(d) != (ids.index(e) + 1 if e else 0):
            return None
    for m in x["muda"]:
        T[ids.index(m["de"]["id"])] = copy.deepcopy(m["para"])
    for p in x["poe"]:
        T.insert(_lugar(T, p["antes_de"], p["depois_de"]), copy.deepcopy(p["obj"]))
    if x.get("ordem"):
        lugar = {i: k for k, i in enumerate(x["ordem"]["para"])}
        T.sort(key=lambda t: lugar.get(t["id"], len(lugar)))
    if any(c not in x["cruzam"] for c in _cruzam(T, {m["de"]["id"] for m in x["muda"]} | {p["obj"]["id"] for p in x["poe"]})):
        return None                         # outro pedido já devolveu uma parte disso
    k = 0
    while k + 1 < len(T):                   # encostou no que outro pedido já tinha devolvido: vira um pedaço só
        if _continua(T[k], T[k + 1]) and [T[k]["id"], T[k + 1]["id"]] not in soltos:
            T[k]["fim"] = T.pop(k + 1)["fim"]
        else:
            k += 1
    return T


def _cruzam(T: list, quais: set) -> list:
    """Pares de pedaços que repetem a mesma parte do vídeo, com pelo menos um deles em `quais`."""
    return [sorted([t["id"], u["id"]]) for t in T if t["id"] in quais for u in T if u is not t and u["video"] == t["video"]
            and _copia(u) == _copia(t) and min(u["fim"], t["fim"]) - max(u["inicio"], t["inicio"]) > _PERTO]


def _dif_trechos(A: list, D: list, senao: list) -> list:
    """Operação interna que leva os pedaços de `D` de volta a `A`."""
    if A == D:
        return []
    a, d = {t["id"]: t for t in A}, {t["id"]: t for t in D}
    mexidos = {i for i in d if i not in a or a[i] != d[i]}
    beira, vaos = [None] + [t["id"] for t in A] + [None], []
    for k in range(1, len(beira)):
        if beira[k] is not None and beira[k] not in d and (k == 1 or beira[k - 1] in d):
            f = next(j for j in range(k, len(beira)) if beira[j] is None or beira[j] in d)
            vaos.append([beira[k - 1], beira[f]])
    x = {"op": "_trecho.exato", "tira": [t for t in D if t["id"] not in a],
         "muda": [{"de": t, "para": a[t["id"]]} for t in D if t["id"] in a and a[t["id"]] != t],
         "poe": [{"obj": t, **_vizinhos(A, k)} for k, t in enumerate(A) if t["id"] not in d], "vaos": vaos,
         "juntos": [[e["id"], f["id"]] for e, f in zip(D, D[1:]) if e["id"] in mexidos and f["id"] in mexidos],
         "soltos": _seguidos(A), "cruzam": _cruzam(A, {i for i in a if i not in d or a[i] != d[i]}), "senao": senao}
    if [t["id"] for t in A if t["id"] in d] != [t["id"] for t in D if t["id"] in a]:
        x["ordem"] = {"de": [t["id"] for t in D], "para": [t["id"] for t in A]}
    return [copy.deepcopy(x)]


def _in_dividir(n, x, c):
    t = _acha(n["trechos"], x["trecho"])
    if t and t["inicio"] + MIN_PEDACO <= x["em"] <= t["fim"] - MIN_PEDACO:
        d = _dividir(n, t, x["em"], x.get("novo_id"))
        c["inv"].append({"op": "_trecho.juntar", "esq": t["id"], "dir": d["id"]})


# --- o que aparece de cada vídeo, pela conta dos pedidos que valem
def _uniao(faixas) -> list:
    out = []
    for a, b in sorted((a, b) for a, b in faixas):
        if out and a <= out[-1][1] + _PERTO:
            out[-1][1] = max(out[-1][1], b)
        elif b > a:
            out.append([a, b])
    return out


def _menos(A: list, B: list) -> list:
    """Partes de A que B não cobre (faixas de até 2 ms não contam)."""
    out = []
    for a, b in _uniao(A):
        for x, y in _uniao(B):
            if y <= a or x >= b:
                continue
            if x > a + _PERTO:
                out.append((round(a, 3), round(x, 3)))
            a = max(a, y)
        if b > a + _PERTO:
            out.append((round(a, 3), round(b, 3)))
    return out


def _cobre(n: dict, vid: str, copia: int) -> list:
    return _uniao([(t["inicio"], t["fim"]) for t in familia(n, vid, copia)])


def _cob_valendo(n: dict, num, ligar: bool) -> list | None:
    """[(pedido, linhas de `cob`)] do que vale, com o pedido `num` ligado ou desligado. None = projeto sem essa conta."""
    if not isinstance(n.get("base"), list):
        return None
    velhas = [(k, c) for k, c in n.get("cob_velha") or []]
    com = sorted((p for p in n["pedidos"] if p.get("cob")), key=_vez)
    vale = {p["n"]: ligar if p["n"] == num else bool(p.get("ligado")) for p in com}
    # sem o pedido que fez a cópia (ou trouxe o vídeo), o que os outros mexeram ali não conta: desfazer leva tudo junto
    conta = {k: True for k in [(t["video"], _copia(t)) for t in n["base"]] + [(c[0], c[1]) for _, cob in velhas for c in cob]}
    for p in com:
        for c in p["cob"]:
            conta.setdefault((c[0], c[1]), vale[p["n"]])
    linhas = velhas + [(_vez(p), [c for c in p["cob"] if conta[(c[0], c[1])]]) for p in com if vale[p["n"]]]
    return sorted(linhas, key=lambda x: x[0])


def _vez(ped: dict) -> int:
    """Em que ordem o pedido entrou no vídeo. É o número dele, menos quando ele esperou a fala ou uma resposta."""
    return ped.get("vez") or ped["n"]


def _marca(num) -> int:
    return int.from_bytes(hashlib.blake2b(str(num).encode(), digest_size=6).digest(), "big")


def _valendo(n: dict, menos=None) -> int:
    """Um número que resume quais pedidos valem agora, sem contar `menos`."""
    soma = int(n.get("podado") or 0)
    for p in n["pedidos"]:
        if p.get("ligado") and p["n"] != menos:
            soma ^= _marca(p["n"])
    return soma


def _nada_vale(n: dict, num: int, ligar: bool) -> bool:
    return not n.get("podado") and not any(ligar if p["n"] == num else p.get("ligado") for p in n["pedidos"])


def _acertar(n: dict, c: dict, num: int, ligar: bool) -> None:
    """Deixa aparecendo só o que os pedidos que valem mandam. Quase sempre não há nada a acertar."""
    linhas = _cob_valendo(n, num, ligar)
    if linhas is None:
        return
    if _nada_vale(n, num, ligar):
        n["trechos"] = copy.deepcopy(n["base"])          # o vídeo é o do começo
        return
    quer = {}
    for t in n["base"]:
        quer.setdefault((t["video"], _copia(t)), []).append([t["inicio"], t["fim"]])
    for _, cob in linhas:
        for vid, copia, sinal, a, b in cob:
            fx = quer.get((vid, copia), [])
            quer[(vid, copia)] = _uniao([*fx, [a, b]]) if sinal > 0 else _menos(fx, [[a, b]])
    for volta in (1, 2):                    # 2ª volta: tirar o que sobra pode levar junto uma lasca que devia ficar
        for (vid, copia), fx in quer.items():
            for a, b in _menos(fx, _cobre(n, vid, copia)):
                c["inv"] += _por_faixa(n, vid, copia, a, b, {})
        if volta == 2:
            return
        mexeu = False
        for vid, copia in dict.fromkeys((t["video"], _copia(t)) for t in n["trechos"]):
            for a, b in _menos(_cobre(n, vid, copia), quer.get((vid, copia), [])):
                for t in familia(n, vid, copia):
                    if len(n["trechos"]) == 1 and t["inicio"] >= a - _PERTO and t["fim"] <= b + _PERTO:
                        continue            # nunca deixa o projeto sem nenhum pedaço
                    inv = _tirar_faixa(n, t, a, b)
                    if inv:
                        c["inv"].append(inv)
                        mexeu = True
        if not mexeu:
            return


_APLICAR = {
    "texto.inserir": _ap_texto, "texto.mudar": _ap_item_mudar, "efeito.inserir": _ap_efeito, "efeito.mudar": _ap_item_mudar,
    "midia.inserir": _ap_midia, "midia.mudar": _ap_item_mudar, "item.mover": _ap_item_mudar, "item.ligar": _ap_ligar,
    "item.apagar": _ap_apagar, "item.copiar": _ap_copiar, "video.inserir": _ap_video, "trecho.cortar": _ap_cortar,
    "trecho.devolver": _ap_devolver,
    "trecho.dividir": _ap_dividir, "trecho.aparar": _ap_aparar, "trecho.mover": _ap_mover, "trecho.copiar": _ap_copiar_trecho,
    "fala.riscar": _ap_riscar, "fala.devolver": _ap_devolver_fala, "pausas.definir": _ap_pausas, "pausa.mudar": _ap_pausa,
    "volume.definir": _ap_volume, "musica.inserir": _ap_musica, "musica.mudar": _ap_musica_mudar,
    "musica.apagar": _ap_musica_apagar, "legenda.trocar": _ap_trocar, "legenda.esconder": _ap_esconder,
    "regra.definir": _ap_regra, "regra.apagar": _ap_regra_apagar, "desfoque.inserir": _ap_desfoque,
    "desfoque.apagar": _ap_desfoque_apagar, "placa.ignorar": _ap_placa, "dado.ignorar": _ap_dado,
    "desfoque.mudar": _ap_desfoque_mudar, "placa.voltar": _ap_placa_voltar, "dado.voltar": _ap_dado_voltar,
    "enquadramento.definir": _ap_enquadrar,
    "formato.definir": _ap_formato, "projeto.renomear": _ap_nome,
}
_INTERNAS = {
    "_tirar": _in_tirar, "_por": _in_por, "_campos": _in_campos, "_enquadrar": _in_enquadrar,
    "_trecho.tirar_faixa": _in_tirar_faixa,
    "_trecho.por_faixa": _in_por_faixa, "_trecho.mover": _in_mover,
    "_trecho.tirar_copia": _in_tirar_copia, "_trecho.por": _in_por_trecho, "_trecho.juntar": _in_juntar,
    "_trecho.dividir": _in_dividir, "_trecho.exato": _in_exato,
}


def _campos_diferentes(antes: dict, depois: dict, fora=()) -> list:
    """Mudanças de campo para voltar de `depois` a `antes`."""
    out = []
    for k in sorted(set(antes) | set(depois)):
        if k in fora or (k in antes) == (k in depois) and antes.get(k) == depois.get(k):
            continue
        m = {"c": k}
        if k in depois:
            m["de"] = copy.deepcopy(depois[k])
        if k in antes:
            m["para"] = copy.deepcopy(antes[k])
        out.append(m)
    return out


def _diferencas(antes: dict, depois: dict) -> list:
    """Operações internas que levam `depois` de volta a `antes` (tudo, menos os pedaços: esses têm inversa própria)."""
    out = []
    for nome in _listas(antes, depois):
        a = {o["id"]: (k, o) for k, o in enumerate(_lista(antes, nome))}
        d = {o["id"]: o for o in _lista(depois, nome)}
        for i in d:
            if i not in a:
                ficam = [j for j, o in d.items() if j in a and i in _linhagem(o)]
                out.append({"op": "_tirar", "lista": nome, "id": i, **({"ficam": ficam} if ficam else {})})
        out += [{"op": "_por", "lista": nome, "obj": copy.deepcopy(o), "pos": k} for i, (k, o) in a.items() if i not in d]
        for i, (_, o) in a.items():
            campos = _campos_diferentes(o, d[i], ("trecho",) if nome == "itens" and o.get("tipo") != "transicao" else ()) \
                if i in d else []
            if campos:
                out.append({"op": "_campos", "lista": nome, "id": i, "campos": campos})
    for nome, a, d in (("@raiz", {k: antes.get(k) for k in ("nome", "formato")}, {k: depois.get(k) for k in ("nome", "formato")}),
                       ("@pausas", antes["pausas"], depois["pausas"])):
        campos = _campos_diferentes(a, d, fora=("excecoes",))
        if campos:
            out.append({"op": "_campos", "lista": nome, "campos": campos})
    for v in dict.fromkeys([*antes["enquadramento"], *depois["enquadramento"]]):
        a, d = ((p["enquadramento"].get(v) or {}).get("modo") for p in (antes, depois))
        if a != d:
            out.append({"op": "_enquadrar", "video": v, "de": d, "para": a})
    _enxugar(antes)
    _enxugar(depois)
    return out


def executar(proj: dict, ops: list, por: str = "mao", pedido: int | None = None, interno: bool = False,
             ligar: bool | None = None, mesmos: bool = False) -> dict:
    """Aplica uma lista de operações. Uma recusada não atrapalha as outras.
    -> {"projeto", "inversas", "recusadas": [{"i", "motivo"}], "avisos": [{"i", "texto"}], "feitas": [operações arrumadas],
        "alvos": [ids tocados], "cob": o que foi pedido para tirar e devolver do vídeo}
    `interno`, `ligar` e `mesmos` são do desfazer e do refazer: `ligar` diz se o `pedido` passa a valer; `mesmos`, se os
    outros pedidos que valem são os mesmos de quando as inversas foram feitas (aí, voltando exato, não há o que acertar)."""
    antes = completar(copiar(proj))
    n = copiar(antes)
    feitas, recusadas, avisos, pilha, cob, exato = [], [], [], [], [], True
    for i, op in enumerate(ops if isinstance(ops, list) else []):
        c = {"por": por, "pedido": pedido, "inv": [], "cob": cob}
        nome = op.get("op") if isinstance(op, dict) else None
        if interno and nome in _INTERNAS:
            _INTERNAS[nome](n, op, c)
        else:
            try:
                x = _validar(op, n)
            except Recusa as e:
                recusadas.append({"i": i, "motivo": str(e)})
                continue
            if x.get("_aviso"):
                avisos.append({"i": i, "texto": x["_aviso"]})
            x.pop("_aviso", None)
            feitas.append(copy.deepcopy(x))
            _APLICAR[nome](n, x, c)
        pilha.append(c["inv"])
        exato = exato and c.get("exato", True)
    if ligar is not None and (not (mesmos and exato) or _nada_vale(n, pedido, ligar)):
        c = {"inv": []}
        _acertar(n, c, pedido, ligar)
        pilha.append(c["inv"])
    _apontar(n)
    dif = _diferencas(antes, n)
    inversas = dif + _dif_trechos(antes["trechos"], n["trechos"], [x for inv in reversed(pilha) for x in reversed(inv)])
    alvos = [x.get("id") or x["obj"]["id"] for x in dif if not x.get("lista", "@").startswith("@")]
    velhos = {t["id"]: t for t in antes["trechos"]}
    alvos += [t["id"] for t in n["trechos"] if velhos.get(t["id"]) != t]
    return {"projeto": n, "inversas": inversas, "recusadas": recusadas, "avisos": avisos, "feitas": feitas,
            "alvos": list(dict.fromkeys(alvos)), "cob": cob}


def aplicar(proj: dict, ops: list, por: str = "mao") -> tuple:
    """(projeto novo, inversas, recusadas). Ver executar()."""
    r = executar(proj, ops, por)
    return r["projeto"], r["inversas"], r["recusadas"]


# ---------------------------------------------------------------------------------------------------- confirmação
def relogio(s: float) -> str:
    s = max(0, int(round(float(s or 0))))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _duracao(s: float) -> str:
    s = int(round(s))
    if s < 60:
        return "1 segundo" if s == 1 else f"{s} segundos"
    m, r = divmod(s, 60)
    return (f"{m} minuto" + ("s" if m > 1 else "")) + (f" e {r} segundos" if r > 1 else " e 1 segundo" if r else "")


def confirma(ops: list, proj: dict, por: str = "chat", pausas_s: float | None = None) -> str | None:
    """Pergunta a fazer antes de aplicar, ou None. Na mão, o gesto já é a confirmação (só placa, dado pessoal e formato perguntam);
    o que vem da IA sempre pergunta. `pausas_s`: quanto as pausas somam, quando quem chama sabe."""
    nomes = [o.get("op") for o in ops if isinstance(o, dict)]
    if "placa.ignorar" in nomes:
        return "Essa parte vai aparecer sem borrão no vídeo pronto. Tem certeza de que não é placa de carro?"
    if "dado.ignorar" in nomes:
        return "Essa fala vai sair sem bipe e aparecer na legenda. Tem certeza de que não é dado pessoal de ninguém?"
    f = next((o.get("formato") for o in ops if isinstance(o, dict) and o.get("op") == "formato.definir"), None)
    if f:
        return f"Mudar o vídeo para {'em pé (9:16)' if f == 'vertical' else 'deitado (16:9)'}? A prévia vai ser refeita."
    if por == "mao":
        return None
    r = executar(proj, ops, por)
    tira = visivel(completar(copiar(proj))) - visivel(r["projeto"])
    cortar = any(o["op"] == "pausas.definir" and o.get("jeito") == "cortar" for o in r["feitas"])
    if cortar:
        tira += pausas_s or 0
    if tira > CORTE_GRANDE:
        return f"Isso tira {_duracao(tira)} do vídeo. Posso cortar?"
    if cortar and pausas_s is None:
        return "Isso corta todas as pausas compridas do vídeo. Posso cortar?"
    apaga = sum(o["op"] == "item.apagar" for o in r["feitas"])
    if apaga > APAGAR_MUITOS:
        return f"Isso apaga {apaga} itens. Posso apagar?"
    if por == "ia" and r["feitas"]:
        k = len(r["feitas"])
        return "A IA sugeriu 1 mudança. Posso aplicar?" if k == 1 else f"A IA sugeriu {k} mudanças. Posso aplicar?"
    return None


# ---------------------------------------------------------------------------------------------------- resumo
_REGRA_NOME = {"legenda.ligada": "Legenda", "legenda.tamanho": "Tamanho da legenda", "legenda.altura": "Altura da legenda",
               "legenda.cor": "Cor da legenda", "legenda.cor_destaque": "Cor de destaque da legenda",
               "legenda.estilo": "Estilo da legenda", "legenda.caixa_alta": "Legenda em maiúsculas",
               "legenda.fundo": "Fundo da legenda", "legenda.palavras_por_vez": "Palavras por vez na legenda",
               "legenda.dinheiro": "Dinheiro na legenda", "legenda.hora": "Hora na legenda", "legenda.numeros": "Números na legenda"}


def _curto(s, n: int = 28) -> str:
    s = str(s or "").replace("\n", " ")
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


_CORES = {"branca": (255, 255, 255), "preta": (0, 0, 0), "cinza": (128, 128, 128), "cinza-clara": (186, 190, 196), "vermelha": (230, 40, 40), "laranja": (255, 140, 30),
          "amarela": (255, 212, 0), "verde": (62, 229, 138), "verde-escura": (20, 110, 50), "azul-clara": (120, 210, 255), "azul": (40, 110, 240),
          "rosa": (255, 110, 190), "roxa": (155, 93, 229), "lilás": (200, 162, 240), "marrom": (120, 70, 35), "bege": (235, 215, 180)}


def nome_da_cor(cor) -> str:
    """"#FFD400" -> "amarela": a mais parecida das cores que têm nome."""
    h = str(cor or "").lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    try:
        rgb = [int(h[k:k + 2], 16) for k in (0, 2, 4)]
    except ValueError:
        return str(cor or "")
    return min(_CORES, key=lambda n: sum(p * (a - b) ** 2 for p, a, b in zip((3, 4, 2), rgb, _CORES[n])))


def frase(op: dict, proj: dict, quando=None) -> str:
    """Uma linha para "O que eu pedi". `proj`: o projeto ANTES da operação. `quando(video, s)` devolve o tempo no vídeo
    final, em segundos (None = cortado); sem ela, a frase sai sem o tempo."""
    nome = op["op"]
    it = _acha(proj.get("itens"), op.get("id")) or {}

    def em(v=None, s=None):
        t = quando(v or op.get("video") or it.get("video"), s if s is not None else op.get("inicio", it.get("inicio"))) if quando else None
        return f" em {relogio(t)}" if t is not None else ""

    def qual(o):
        if o.get("tipo") == "texto":
            return f"texto “{_curto(o.get('texto'))}”"
        if o.get("tipo") == "midia":
            return f"“{_curto(o['nome'])}”" if o.get("nome") else {"som": "som", "imagem": "imagem"}.get(o.get("midia"), "clipe")
        return EFEITOS.get(o.get("tipo"), {}).get("nome", "item").lower()

    def seg():
        return _duracao(max(1.0, op["fim"] - op["inicio"]))
    if nome == "texto.inserir":
        return f"Texto “{_curto(op['texto'])}”{em()}"
    if nome == "efeito.inserir":
        e = EFEITOS[op["tipo"]]["nome"]
        if op["tipo"] == "velocidade":
            e = ("Câmera lenta " if op["velocidade"] < 1 else "Acelerado ") + f"{op['velocidade']:g}x".replace(".", ",")
        return e + em()
    if nome == "midia.inserir":
        return (qual({**op, "tipo": "midia"}) + em())[:1].upper() + (qual({**op, "tipo": "midia"}) + em())[1:]
    if nome in ("texto.mudar", "efeito.mudar", "midia.mudar"):
        return f"Mudou {qual({**it, 'texto': op.get('texto', it.get('texto'))})}{em()}"
    if nome == "item.mover":
        return f"Mudou {qual(it)} de lugar{em()}"
    if nome == "item.ligar":
        return ("Ligou " if op["ligado"] else "Desligou ") + qual(it)
    if nome == "item.apagar":
        return f"Apagou {qual(it)}"
    if nome == "item.copiar":
        return f"Copiou {qual(it)}{em()}"
    if nome == "video.inserir":
        return f"Trouxe o vídeo “{_curto((video(proj, op['video']) or {}).get('nome'))}”"
    if nome == "trecho.cortar":
        return f"Cortou {seg()}{em()}"
    if nome == "trecho.devolver":
        return f"Devolveu {seg()} que estavam cortados"
    if nome in ("trecho.dividir", "trecho.aparar", "trecho.mover", "trecho.copiar"):
        t = _acha(proj.get("trechos"), op.get("trecho")) or {}
        if nome == "trecho.dividir":
            return f"Dividiu o vídeo{em(t.get('video'), op['em'])}"
        return {"trecho.aparar": "Aparou um pedaço", "trecho.mover": "Mudou a ordem dos pedaços",
                "trecho.copiar": f"Repetiu {seg() if 'inicio' in op else 'um pedaço'}"}[nome]
    if nome == "fala.riscar":
        return f"Riscou “{_curto(op.get('texto'))}”{em()}" if op.get("texto") else f"Riscou um pedaço da fala{em()}"
    if nome == "fala.devolver":
        r = _acha(proj.get("riscos"), op.get("id")) or {}
        return f"Devolveu “{_curto(r['texto'])}”" if r.get("texto") else "Devolveu um pedaço da fala"
    if nome == "pausas.definir":
        return {"manter": "Pausas do jeito que foram gravadas", "acelerar": "Pausas aceleradas", "cortar": "Pausas cortadas"}[op["jeito"]]
    if nome == "pausa.mudar":
        return {"manter": "Manteve uma pausa", "acelerar": "Acelerou uma pausa", "cortar": "Cortou uma pausa"}[op["jeito"]] + em()
    if nome == "volume.definir":
        g = op["ganho_db"]
        return ("Tirou o som" if g <= -50 else "Som normal" if abs(g) < 0.1 else "Aumentou o som" if g > 0 else "Abaixou o som") + em()
    if nome.startswith("musica."):
        m = op.get("nome") or (_acha(proj.get("musicas"), op.get("id")) or {}).get("nome") or ""
        return {"inserir": "Música", "mudar": "Mudou a música", "apagar": "Tirou a música"}[nome[7:]] + (f" “{_curto(m)}”" if m else "")
    if nome == "legenda.trocar":
        return f"Legenda: “{_curto(op.get('de'), 20)}” virou “{_curto(op['para'], 20)}”" if op.get("de") else f"Legenda: “{_curto(op['para'])}”"
    if nome == "legenda.esconder":
        return ("Escondeu a legenda" if op["ligado"] else "Mostrou a legenda") + em()
    if nome == "regra.definir":
        v, r = op["valor"], _REGRA_NOME[op["chave"]]
        if isinstance(v, bool):
            return f"{r}: {'sim' if v else 'não'}"
        if op["chave"] == "legenda.dinheiro":
            return "Dinheiro " + " ".join(x for x in ("com cor própria" if v.get("cor") else "", "com R$" if v.get("prefixo") else "") if x) \
                if v.get("cor") or v.get("prefixo") else "Dinheiro sem R$ na legenda"
        if op["chave"] in ("legenda.hora", "legenda.numeros"):
            return f"{r} {'em número' if v == 'algarismo' else 'por extenso'}"
        if op["chave"] in ("legenda.cor", "legenda.cor_destaque") and v:
            return f"{r}: {nome_da_cor(v)}"
        if op["chave"] in ("legenda.altura", "legenda.tamanho"):        # o número sozinho não diz nada (90 é lá embaixo)
            de = next((g.get("valor") for g in proj["regras"] if g.get("chave") == op["chave"]), None)
            if op["chave"] == "legenda.tamanho":
                de = 100.0 if de is None else de
                return f"Legenda {'maior' if v > de else 'menor' if v < de else 'do mesmo tamanho'} ({v:g}%)"
            de = 70.0 if de is None else de
            onde = "no alto da tela" if v <= 35 else "no meio da tela" if v <= 58 else "embaixo"
            return f"Legenda mais para {'cima' if v < de else 'baixo'}, {onde}" if abs(v - de) >= 1 else f"Legenda {onde}"
        return f"{r}: {v:g}" if isinstance(v, (int, float)) else r
    return {"regra.apagar": "Apagou uma regra da legenda", "desfoque.inserir": "Borrou uma parte da imagem",
            "desfoque.apagar": "Tirou um borrão posto à mão", "placa.ignorar": "Marcou que não é placa",
            "dado.ignorar": "Marcou que não é dado pessoal", "placa.voltar": "Voltou a borrar uma placa",
            "dado.voltar": "Voltou a esconder um dado pessoal", "desfoque.mudar": "Mudou um borrão posto à mão",
            "enquadramento.definir": "Moveu a imagem" + em() if op.get("modo") == "livre" else "Mudou o enquadramento" + (em() if "inicio" in op else ""), "projeto.renomear": f"Nome do projeto: {_curto(op.get('nome'))}",
            "formato.definir": "Vídeo em pé" if op.get("formato") == "vertical" else "Vídeo deitado"}[nome]


def resumir(ops: list, proj: dict, quando=None) -> str:
    """Resumo de várias operações: as duas primeiras frases e quantas mais."""
    fr = [frase(o, proj, quando) for o in ops]
    fr = list(dict.fromkeys(fr))
    return "; ".join(fr[:2]) + (f" e mais {len(fr) - 2}" if len(fr) > 2 else "")


# ---------------------------------------------------------------------------------------------------- pedidos
def _comprimir(inversas: list) -> list:
    """Junta mudanças seguidas do mesmo campo (arrastar um controle gera dezenas): fica a ponta de cada lado."""
    out, visto = [], {}
    for x in inversas:
        if x["op"] == "_campos":
            chave = (x["lista"], x.get("id"))
            if chave in visto:
                velhos = {m["c"]: m for m in visto[chave]["campos"]}
                for m in x["campos"]:
                    if m["c"] in velhos:
                        velhos[m["c"]].pop("para", None)
                        if "para" in m:
                            velhos[m["c"]]["para"] = m["para"]
                    else:
                        visto[chave]["campos"].append(m)
                continue
            x = {**x, "campos": [dict(m) for m in x["campos"]]}
            visto[chave] = x
        elif x["op"].startswith("_trecho"):
            visto = {}                      # a ordem com os pedaços importa: não junta por cima deles
        out.append(x)
    return out


def registrar(proj: dict, ops: list, por: str = "mao", frase_pedida: str = "", resumo: str = "", uid: str = "", quando: str = "",
              grupo: str | None = None, estado: str = "aplicado", motivo: str = "") -> dict:
    """Aplica e guarda como um pedido da lista "O que eu pedi". Mesmo `uid` de novo não aplica duas vezes.
    `grupo`: gestos seguidos do mesmo controle (arrastar, digitar) viram um pedido só. `motivo`: por que o app sugeriu.
    -> {"projeto", "pedido": o pedido ou None (nada entrou), "recusadas", "avisos"}"""
    base = completar(copiar(proj))
    if repetido(base, uid) is not None:
        return _de_novo(base, uid)
    ult = base["pedidos"][-1] if base["pedidos"] else None
    junta = bool(grupo and ult and ult.get("grupo") == grupo and ult["por"] == por and ult["estado"] == "aplicado" and not base["refazer"])
    n = ult["n"] if junta else int(base["prox"].get("n") or max([p["n"] for p in base["pedidos"]] + [0]) + 1)
    if "base" not in base and not base["pedidos"]:
        base["base"] = copy.deepcopy(base["trechos"])    # o vídeo antes do primeiro pedido
    r = executar(base, ops, por, n)
    novo = r["projeto"]
    if not r["feitas"] and estado == "aplicado":
        return {"projeto": base, "pedido": None, "recusadas": r["recusadas"], "avisos": []}
    if junta:
        ped = novo["pedidos"][-1] = dict(novo["pedidos"][-1])
        ped["inversas"] = _comprimir(r["inversas"] + ped["inversas"])
        ped["alvos"] = list(dict.fromkeys(ped["alvos"] + r["alvos"]))
        ped["cob"] = ped.get("cob", []) + r["cob"]
        ped["resumo"] = resumo or ped["resumo"]
        ped["quando"] = quando or ped["quando"]
    else:
        novo["prox"]["n"] = n + 1
        ped = {"n": n, "uid": uid, "quando": quando, "por": por, "frase": frase_pedida, "resumo": resumo or resumir(r["feitas"], base),
               "estado": estado, "ligado": estado == "aplicado", "alvos": r["alvos"], "ops": r["feitas"], "inversas": r["inversas"],
               "com": _valendo(base)}
        for k, v in (("cob", r["cob"]), ("grupo", grupo), ("motivo", limpar_texto(motivo, 1)[:120])):
            if v:
                ped[k] = v
        novo["pedidos"].append(ped)
        novo["refazer"] = []
    _lembrar(novo, uid, n)
    _podar(novo)
    novo["rev"] = int(novo.get("rev") or 0) + 1
    return {"projeto": novo, "pedido": ped, "recusadas": r["recusadas"], "avisos": r["avisos"]}


def _de_novo(proj: dict, uid: str) -> dict:
    """O mesmo envio chegou outra vez: nada muda, e a resposta é o projeto de agora com o pedido daquela vez."""
    n = proj["uids"][uid]
    return {"projeto": proj, "pedido": next((p for p in proj["pedidos"] if p["n"] == n), None), "recusadas": [], "avisos": []}


def _lembrar(n: dict, uid: str, num: int) -> None:
    if uid:
        n["uids"].pop(uid, None)
        n["uids"][uid] = num
        for k in list(n["uids"])[:-MAX_UIDS]:
            n["uids"].pop(k)


def repetido(proj: dict, uid: str) -> int | None:
    """Número do pedido que esse envio (`uid`) já fez, desfez ou respondeu, ou None se é a primeira vez que ele chega."""
    return (proj.get("uids") or {}).get(uid) if uid else None


_ESPERANDO = ("pendente", "esperando")


def _podar(n: dict) -> None:
    """Guarda só os últimos pedidos (os velhos feitos à mão saem primeiro). O que eles cortaram continua valendo."""
    sobra = len(n["pedidos"]) - MAX_PEDIDOS
    if sobra <= 0:
        return
    velhos = [p for p in n["pedidos"] if p.get("estado") not in _ESPERANDO]      # o que ainda espera resposta não sai
    fora = [p for p in velhos[:-50] if p["por"] == "mao"][:sobra]
    fora += [p for p in velhos if p not in fora][:sobra - len(fora)]
    for p in fora:
        n["pedidos"].remove(p)
        if p.get("ligado"):
            n["podado"] = int(n.get("podado") or 0) ^ _marca(p["n"])
            if p.get("cob"):
                n.setdefault("cob_velha", []).append([_vez(p), p["cob"]])


# ---------------------------------------------------------------------------------------------------- pedidos que esperam
def pendurar(proj: dict, resposta: dict, por: str = "chat", frase_pedida: str = "", resumo: str = "", uid: str = "",
             quando: str = "") -> dict:
    """Guarda um pedido que ainda não entrou no vídeo: uma pergunta para a pessoa (`pendente`) ou um pedido que depende da
    fala que ainda não terminou (`esperando`). O mesmo `uid` de novo devolve o que já existe.
    -> {"projeto", "pedido", "pendencia": "p3"}"""
    novo = completar(copiar(proj))
    if uid and uid in novo["uids"]:
        n = novo["uids"][uid]
        return {"projeto": novo, "pedido": next((p for p in novo["pedidos"] if p["n"] == n), None),
                "pendencia": next((x["id"] for x in novo["pendencias"] if x["n"] == n), None)}
    if "base" not in novo and not novo["pedidos"]:
        novo["base"] = copy.deepcopy(novo["trechos"])
    n = int(novo["prox"].get("n") or max([p["n"] for p in novo["pedidos"]] + [0]) + 1)
    novo["prox"]["n"] = n + 1
    pid = _id(novo, "p")
    ped = {"n": n, "uid": uid, "quando": quando, "por": por, "frase": frase_pedida, "resumo": resumo or _resumo_da(resposta),
           "estado": _espera(resposta), "ligado": False, "alvos": [], "ops": [], "inversas": []}
    novo["pedidos"].append(ped)
    novo["pendencias"].append({"id": pid, "n": n, "resposta": copy.deepcopy(resposta)})
    _lembrar(novo, uid, n)
    _podar(novo)
    novo["rev"] = int(novo.get("rev") or 0) + 1
    return {"projeto": novo, "pedido": ped, "pendencia": pid}


def _espera(resposta: dict) -> str:
    return "esperando" if (resposta or {}).get("tipo") == "esperando" else "pendente"


def _resumo_da(resposta: dict) -> str:
    r = resposta or {}
    return limpar_texto(r.get("resumo") or r.get("pergunta") or "", 2)[:300]


def _pendencia(proj: dict, pid: str) -> dict:
    x = _acha(proj.get("pendencias"), pid)
    if not x:
        raise Recusa("Esse pedido já foi respondido.")
    return x


def trocar_pendencia(proj: dict, pid: str, resposta: dict, uid: str = "") -> dict:
    """A pergunta mudou (a fala chegou e agora é preciso escolher): mesmo pedido, mesmo cartão. -> projeto"""
    novo = completar(copiar(proj))
    if repetido(novo, uid) is not None:
        return novo
    x = _pendencia(novo, pid)
    _lembrar(novo, uid, x["n"])
    x["resposta"] = copy.deepcopy(resposta)
    x.pop("so_botao", None)                 # pergunta nova: a primeira fala depois dela vale como resposta
    k = next((k for k, p in enumerate(novo["pedidos"]) if p["n"] == x["n"]), None)
    if k is not None:
        novo["pedidos"][k] = {**novo["pedidos"][k], "estado": _espera(resposta),
                              "resumo": _resumo_da(resposta) or novo["pedidos"][k].get("resumo", "")}
    novo["rev"] = int(novo.get("rev") or 0) + 1
    return novo


def atender(proj: dict, pid: str, ops: list, resumo: str = "", quando: str = "", uid: str = "") -> dict:
    """O pedido que esperava entra no vídeo, com o mesmo número. Vale por cima do que entrou enquanto ele esperava.
    -> {"projeto", "pedido": None se nada coube (e aí ele sai da lista), "recusadas", "avisos"}"""
    base = completar(copiar(proj))
    if repetido(base, uid) is not None:
        return _de_novo(base, uid)
    x = _pendencia(base, pid)
    n = x["n"]
    _lembrar(base, uid, n)
    velho = next((p for p in base["pedidos"] if p["n"] == n), None) or {"n": n, "uid": "", "por": "chat", "frase": "", "quando": ""}
    base["pendencias"] = [y for y in base["pendencias"] if y["id"] != pid]
    if "base" not in base and not any(p.get("ligado") for p in base["pedidos"]):
        base["base"] = copy.deepcopy(base["trechos"])
    r = executar(base, ops, velho["por"], n)
    novo = r["projeto"]
    novo["rev"] = int(novo.get("rev") or 0) + 1
    k = next((k for k, p in enumerate(novo["pedidos"]) if p["n"] == n), None)
    if not r["feitas"]:
        if k is not None:
            novo["pedidos"].pop(k)
        return {"projeto": novo, "pedido": None, "recusadas": r["recusadas"], "avisos": []}
    ped = {**velho, "quando": quando or velho.get("quando") or "", "resumo": resumo or resumir(r["feitas"], base),
           "estado": "aplicado", "ligado": True, "alvos": r["alvos"], "ops": r["feitas"], "inversas": r["inversas"],
           "com": _valendo(base, n)}
    if r["cob"]:
        ped["cob"] = r["cob"]
    if any(_vez(p) > n for p in novo["pedidos"] if p["n"] != n):     # entrou depois dos que vieram na frente
        ped["vez"] = int(novo["prox"]["n"])
        novo["prox"]["n"] = ped["vez"] + 1
    if k is None:
        novo["pedidos"].append(ped)
    else:
        novo["pedidos"][k] = ped
    _podar(novo)
    return {"projeto": novo, "pedido": ped, "recusadas": r["recusadas"], "avisos": r["avisos"]}


def so_botao(proj: dict) -> dict | None:
    """A pessoa disse outra coisa depois das perguntas abertas: daqui em diante elas só se respondem pelos botões do cartão. Um "ok"
    dito mais tarde não confirma uma dúvida que ela já tinha deixado para trás. -> projeto, ou None se não havia pergunta."""
    abertas = [x["id"] for x in proj.get("pendencias") or [] if (x.get("resposta") or {}).get("tipo") != "esperando" and not x.get("so_botao")]
    if not abertas:
        return None
    novo = copiar(proj)
    novo["pendencias"] = [{**x, "so_botao": True} if x["id"] in abertas else x for x in novo["pendencias"]]
    return novo


def dispensar(proj: dict, pid: str, uid: str = "") -> dict:
    """"Deixa pra lá": o pedido que esperava sai da lista sem mudar nada no vídeo. -> projeto"""
    novo = completar(copiar(proj))
    if repetido(novo, uid) is not None:
        return novo
    x = _pendencia(novo, pid)
    _lembrar(novo, uid, x["n"])
    novo["pendencias"] = [y for y in novo["pendencias"] if y["id"] != pid]
    novo["pedidos"] = [p for p in novo["pedidos"] if p["n"] != x["n"] or p.get("estado") not in _ESPERANDO]
    novo["rev"] = int(novo.get("rev") or 0) + 1
    return novo


def acertar_midias(proj: dict, estado_de) -> dict | None:
    """Meme ou som que estava baixando chegou (ou não veio): só o `estado` do item muda, sem virar pedido. Chame também ao
    abrir e depois de refazer: o item volta com o estado que tinha quando foi posto.
    estado_de(origem, ref) -> "pronto" | "esperando" | "erro" | None (não sei). -> projeto novo, ou None se nada mudou."""
    muda = {}
    for x in proj.get("itens") or []:
        if x.get("tipo") == "midia" and x.get("estado") in ("esperando", "erro"):
            e = estado_de(x.get("origem"), x.get("ref"))
            if e in ("pronto", "esperando", "erro") and e != x["estado"]:
                muda[x["id"]] = e
    if not muda:
        return None
    novo = completar(copiar(proj))
    for x in novo["itens"]:
        if x["id"] in muda:
            x["estado"] = muda[x["id"]]
    novo["rev"] = int(novo.get("rev") or 0) + 1
    return novo


def _virar(proj: dict, n: int, ligar: bool, uid: str = "") -> dict:
    ped = next((p for p in proj.get("pedidos") or [] if p["n"] == n), None)
    if not ped or ped["estado"] not in ("aplicado", "desfeito") or ped["ligado"] == ligar:
        raise Recusa("Não há nada para " + ("refazer." if ligar else "desfazer."))
    outros = _valendo(proj, n)
    r = executar(proj, ped["inversas"], "app", n, interno=True, ligar=ligar, mesmos=ped.get("com") == outros)
    novo = r["projeto"]
    k = next(k for k, p in enumerate(novo["pedidos"]) if p["n"] == n)
    ped = novo["pedidos"][k] = {**ped, "inversas": r["inversas"], "ligado": ligar, "estado": "aplicado" if ligar else "desfeito",
                                "com": outros}
    novo["refazer"] = [k for k in novo["refazer"] if k != n] + ([] if ligar else [n])
    _lembrar(novo, uid, n)
    novo["rev"] = int(novo.get("rev") or 0) + 1
    avisos = []
    if any(c[2] < 0 for c in ped.get("cob") or []) and novo["trechos"] == proj["trechos"]:
        avisos = [{"i": 0, "texto": "Essa parte já estava fora por causa de outro corte." if ligar else
                   "Essa parte continua fora: outro corte passa por cima dela."}]
    return {"projeto": novo, "pedido": ped, "recusadas": [], "avisos": avisos}


def desfazer(proj: dict, n: int | None = None, uid: str = "") -> dict:
    """Desfaz um pedido (ou o último que está valendo). Recusa se não há o que desfazer. O mesmo `uid` outra vez não
    desfaz mais um: a tela reenvia quando a resposta não chegou."""
    if repetido(proj, uid) is not None:
        return _de_novo(completar(copiar(proj)), uid)
    if n is None:                           # o último que entrou no vídeo, mesmo que tenha sido pedido antes de outros
        ult = max((p for p in proj.get("pedidos") or [] if p.get("ligado") and p.get("estado") == "aplicado"), key=_vez, default=None)
        n = ult["n"] if ult else None
    if n is None:
        raise Recusa("Não há nada para desfazer.")
    return _virar(proj, int(n), False, uid)


def refazer(proj: dict, n: int | None = None, uid: str = "") -> dict:
    """Refaz um pedido desfeito (ou o último desfeito). `uid`: como em desfazer()."""
    if repetido(proj, uid) is not None:
        return _de_novo(completar(copiar(proj)), uid)
    if n is None:
        n = (proj.get("refazer") or [None])[-1]
    if n is None:
        raise Recusa("Não há nada para refazer.")
    return _virar(proj, int(n), True, uid)


def ponto(ped: dict, proj: dict, por_id: dict | None = None) -> dict | None:
    """Para onde ir ao tocar num pedido da lista: {"video", "s"} (num corte, onde ele começa), ou None. por_id = _por_id(proj), para quem
    pergunta de muitos pedidos."""
    por_id = _por_id(proj) if por_id is None else por_id
    itens, trechos = por_id["itens"], por_id["trechos"]
    for o in ped.get("ops") or []:
        t, it = trechos.get(o.get("trecho")) or {}, itens.get(o.get("id")) or {}
        vid = o.get("video") or it.get("video") or t.get("video")
        s = next((x for x in (o.get("inicio"), o.get("em"), it.get("inicio"), t.get("inicio")) if x is not None), None)
        if vid and s is not None:
            return {"video": vid, "s": s}
    for i in ped.get("alvos") or []:        # o que nasceu do pedido
        x = itens.get(i) or trechos.get(i)
        if x and x.get("video"):
            return {"video": x["video"], "s": x["inicio"]}
    return None


def _por_id(proj: dict) -> dict:
    return {n: {o["id"]: o for o in proj.get(n) or []} for n in ("itens", "trechos")}


def publico(proj: dict) -> dict:
    """O projeto como a tela recebe: sem o miolo dos pedidos (ops, inversas) e sem as anotações internas. Cada pedido ganha
    `ponto` (para onde ir) e `oculto` (só ligou ou desligou algo na mão: não vale uma linha na lista)."""
    p = {k: v for k, v in proj.items() if k not in ("uids", "tmps", "prox", "base", "cob_velha", "podado")}
    por_id = _por_id(proj)
    p["pendencias"] = [{k: v for k, v in x.items() if k != "so_botao"} for x in proj.get("pendencias") or []]
    p["pedidos"] = [{**{k: v for k, v in x.items() if k not in ("ops", "inversas", "cob", "com", "vez")}, "ponto": ponto(x, proj, por_id),
                     "oculto": x.get("por") == "mao" and bool(x.get("ops")) and all(o["op"] == "item.ligar" for o in x["ops"])}
                    for x in proj.get("pedidos") or []]
    return p
