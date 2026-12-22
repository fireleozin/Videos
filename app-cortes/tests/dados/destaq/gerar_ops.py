"""Refaz `ops.json`: os casos das operações do Destaq Cut que o Python (cortes_app/destaq/ops.py) e a tela
(web/src/lib/destaq/ops.ts) têm de resolver igual.   python3 tests/dados/destaq/gerar_ops.py

Cada caso: {"nome", "antes": projeto, "ops": [...], "recusadas": [índices], "depois": {só as chaves do projeto que mudam}}.
`depois` se compara chave por chave, na ordem das listas. O que não se compara: `prox`, `pedidos`, `tmps`, `uids`, `rev`.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from cortes_app.destaq import ops  # noqa: E402

VIDEOS = [{"id": "V1", "nome": "a.mp4", "dur": 120.0}, {"id": "V2", "nome": "b.mp4", "dur": 60.5}, {"id": "V3", "nome": "c.mp4", "dur": 30.0}]
FORA = ("prox", "pedidos", "tmps", "uids", "rev", "refazer")


def V(op, a=None, b=None, v="V1", **k):
    return {"op": op, "video": v, **({"inicio": a} if a is not None else {}), **({"fim": b} if b is not None else {}), **k}


def cortar(a, b, v="V1", **k):
    return V("trecho.cortar", a, b, v, **k)


def texto(a, t="OI", v="V1", **k):
    return V("texto.inserir", a, None, v, texto=t, **k)


COPIA = {"op": "trecho.copiar", "trecho": "t1", "antes_de": "t1"}       # t4 = V1 inteiro repetido, antes do original
VEL = V("efeito.inserir", 10, 40, tipo="velocidade", velocidade=4)
MEME = V("midia.inserir", 50, 53, origem="meme", ref="p_risada", midia="video", nome="Risada")
NARRA = {"op": "midia.inserir", "origem": "arquivo", "ref": "voz.m4a", "midia": "som", "papel": "narracao", "linha": 12.4, "inicio": 0, "fim": 31.2}
CASOS = [
    # nome, operações de preparação, operações do caso
    ("cortar no meio divide", [], [cortar(30, 40)]),
    ("cortar o começo apara", [], [cortar(0, 5)]),
    ("cortar o vídeo do meio inteiro", [], [cortar(0, 60.5, "V2")]),
    ("sobra menor que 0,1 s sai junto", [], [cortar(0.05, 30), cortar(60, 119.95)]),
    ("cortar por cima de outro corte", [cortar(30, 40)], [cortar(35, 50)]),
    ("cortar passando por dois pedaços", [cortar(30, 40), cortar(60, 70)], [cortar(20, 65)]),
    ("cortar o que já saiu é recusado", [cortar(30, 40)], [cortar(32, 38), cortar(130, 140)]),
    ("cortar tudo é recusado", [cortar(0, 60.5, "V2"), cortar(0, 30, "V3")], [cortar(0, 120)]),
    ("cortar pega o original, não a cópia", [COPIA], [cortar(30, 40)]),
    ("cortar só no pedaço copiado", [COPIA], [cortar(30, 40, trecho="t4")]),
    ("devolver junta os dois lados", [cortar(30, 40)], [V("trecho.devolver", 30, 40)]),
    ("devolver uma parte", [cortar(30, 40)], [V("trecho.devolver", 30, 34)]),
    ("devolver só o que falta", [cortar(30, 40), cortar(60, 70)], [V("trecho.devolver", 20, 100)]),
    ("devolver pedaço solto no lugar certo", [cortar(0, 60.5, "V2")], [V("trecho.devolver", 10, 20, "V2")]),
    ("devolver o que já está é recusado", [], [V("trecho.devolver", 5, 15)]),
    ("dividir", [], [{"op": "trecho.dividir", "trecho": "t1", "em": 50}]),
    ("dividir na beirada é recusado", [], [{"op": "trecho.dividir", "trecho": "t1", "em": 0.05}]),
    ("divisão da pessoa não se junta ao devolver", [{"op": "trecho.dividir", "trecho": "t1", "em": 50}, cortar(45, 50)], [V("trecho.devolver", 45, 50)]),
    ("aparar as duas pontas", [], [{"op": "trecho.aparar", "trecho": "t2", "inicio": 4.2, "fim": 90}]),
    ("aparar até sumir é recusado", [], [{"op": "trecho.aparar", "trecho": "t2", "inicio": 60.45}]),
    ("mover para o começo e para o fim", [], [{"op": "trecho.mover", "trecho": "t3", "antes_de": "t1"}, {"op": "trecho.mover", "trecho": "t1", "antes_de": None}]),
    ("copiar um pedaço", [], [COPIA]),
    ("copiar uma parte com corte no meio", [cortar(30, 40)], [V("trecho.copiar", 20, 50, antes_de=None)]),
    ("texto com o que falta", [], [texto(10, "  R$ 300   NO BOLSO ")]),
    ("texto no fim do vídeo não passa dele", [], [texto(119.5)]),
    ("texto vazio, vídeo errado e momento fora são recusados", [cortar(30, 40)], [texto(10, " "), texto(10, v="V9"), texto(500), texto(33)]),
    ("texto na cópia e no original", [COPIA], [texto(10, "A"), texto(10, "B", trecho="t4")]),
    ("item do pedaço cortado", [COPIA, texto(33, "B", trecho="t4")], [cortar(30, 40, trecho="t4")]),
    ("dividir a cópia leva o item junto", [COPIA, texto(33, "B", trecho="t4")], [{"op": "trecho.dividir", "trecho": "t4", "em": 20}]),
    ("mudar o texto", [texto(10)], [{"op": "texto.mudar", "id": "i1", "texto": "OUTRO", "cor": "#3ee58a", "tamanho": 999}, {"op": "texto.mudar", "id": "i1"}]),
    ("mover o texto solta da fala", [texto(10, ancora={"em": "fala", "texto": "grana", "ocorrencia": 1})], [{"op": "item.mover", "id": "i1", "inicio": 20.5}]),
    ("aparar o fim do texto", [texto(10)], [{"op": "item.mover", "id": "i1", "inicio": 10, "fim": 18}]),
    ("levar o texto para outro vídeo", [texto(10)], [{"op": "item.mover", "id": "i1", "video": "V2", "inicio": 60}]),
    ("desligar, copiar e apagar", [texto(10), texto(20, "B")], [{"op": "item.ligar", "id": "i1", "ligado": False}, {"op": "item.copiar", "id": "i1", "video": "V3", "inicio": 2}, {"op": "item.apagar", "id": "i2"}, {"op": "item.apagar", "id": "i2"}]),
    ("zoom, zoom esticado e zoom que fica", [], [V("efeito.inserir", 5, tipo="zoom"), V("efeito.inserir", 20, 80, tipo="zoom", intensidade="suave"), V("efeito.inserir", 90, tipo="zoom", fica=True)]),
    ("velocidade nova por cima da velha", [VEL], [{**VEL, "inicio": 20, "fim": 30, "velocidade": 0.5}]),
    ("velocidade normal é recusada e o exagero vai para o limite", [], [{**VEL, "velocidade": 1}, {**VEL, "velocidade": 99}]),
    ("transição na emenda mais perto", [], [V("efeito.inserir", 119.2, tipo="transicao", estilo="glitch"), {"op": "efeito.inserir", "tipo": "transicao", "trecho": "t3"}]),
    ("transição longe de emenda divide", [], [V("efeito.inserir", 50, tipo="transicao")]),
    ("uma transição por emenda e nenhuma no começo", [{"op": "efeito.inserir", "tipo": "transicao", "trecho": "t2"}], [{"op": "efeito.inserir", "tipo": "transicao", "trecho": "t2", "estilo": "preto"}, {"op": "efeito.inserir", "tipo": "transicao", "trecho": "t1"}]),
    ("efeito esticado para no limite dele", [V("efeito.inserir", 5, tipo="tremor")], [{"op": "item.mover", "id": "i1", "inicio": 5, "fim": 20}]),
    ("mudar o efeito", [V("efeito.inserir", 5, tipo="tremor")], [{"op": "efeito.mudar", "id": "i1", "intensidade": "forte"}, {"op": "efeito.mudar", "id": "i1", "estilo": "flash"}]),
    ("raiva e continua", [], [V("efeito.inserir", 5, tipo="raiva"), V("efeito.inserir", 100, tipo="continua", texto="CONTINUA...")]),
    ("meme, som e imagem", [], [MEME, V("midia.inserir", 60, origem="som", ref="pop", midia="som"), V("midia.inserir", 70, origem="emoji", ref="1f602", midia="imagem", pos={"modo": "livre", "x_pct": 130, "y_pct": 20, "larg_pct": 30})]),
    ("arquivo fora da pasta é recusado", [], [{**MEME, "origem": "arquivo", "ref": "../segredo.txt"}, {**MEME, "origem": "arquivo", "ref": "C:/x.mp4"}]),
    ("mudar o meme", [MEME], [{"op": "midia.mudar", "id": "i1", "volume_db": -6, "mudo": True}]),
    ("riscar e devolver a palavra do meio", [V("fala.riscar", 3, 6, texto="tipo assim né")], [V("fala.riscar", 3.5, 5, texto="assim"), V("fala.devolver", 4, 5)]),
    ("devolver a fala pelo id", [V("fala.riscar", 3, 6, texto="né")], [{"op": "fala.devolver", "id": "r1"}]),
    ("pausas e exceção", [], [{"op": "pausas.definir", "jeito": "acelerar", "velocidade": 20}, V("pausa.mudar", 12, 14, jeito="manter"), V("pausa.mudar", 20, 22, jeito="acelerar")]),
    ("volume por cima de volume", [V("volume.definir", 10, 20, ganho_db=-60)], [V("volume.definir", 14, 16, ganho_db=3)]),
    ("volume normal limpa", [V("volume.definir", 10, 20, ganho_db=-60)], [V("volume.definir", 15, 25, ganho_db=0)]),
    ("música no vídeo todo", [], [{"op": "musica.inserir", "faixa": "yt_ab12", "nome": "Batida"}]),
    ("música por pedaço, passando para o vídeo seguinte", [{"op": "musica.inserir", "faixa": "yt_ab12", "nome": "Batida"}], [{"op": "musica.mudar", "id": "m1", "video": "V1", "inicio": 40, "video_fim": "V2", "fim": 10, "volume": "alto"}]),
    ("mudar a música de lugar", [V("musica.inserir", 10, 30, faixa="a")], [{"op": "musica.mudar", "id": "m1", "inicio": 50}]),
    ("texto no vídeo todo", [], [{"op": "texto.inserir", "texto": "@canal", "inteiro": True, "pos": "baixa"}]),
    ("tirar a música", [{"op": "musica.inserir", "faixa": "x"}], [{"op": "musica.apagar", "id": "m1"}, {"op": "musica.apagar", "id": "m1"}]),
    ("corrigir a legenda aqui e em todo lugar", [], [V("legenda.trocar", 3, 3.4, de="tres sentos", para="trezentos"), V("legenda.trocar", 3, 3.4, de="trezentos", para="300"), {"op": "legenda.trocar", "de": "iffod", "para": "iFood", "todas": True}]),
    ("esconder e mostrar parte da legenda", [V("legenda.esconder", 5, 15)], [V("legenda.esconder", 8, 10, ligado=False)]),
    ("regra do dinheiro guarda o que já foi pedido", [{"op": "regra.definir", "chave": "legenda.dinheiro", "valor": {"cor": "#3EE58A", "prefixo": True}, "frase": "grana verde com R$"}],
     [{"op": "regra.definir", "chave": "legenda.dinheiro", "valor": {"cor": "#00f"}}, {"op": "regra.definir", "chave": "legenda.tamanho", "valor": 500}, {"op": "regra.definir", "chave": "placa", "valor": False}]),
    ("apagar a regra", [{"op": "regra.definir", "chave": "legenda.caixa_alta", "valor": True}], [{"op": "regra.apagar", "chave": "legenda.caixa_alta"}]),
    ("tirar o borrão posto à mão", [V("desfoque.inserir", 5, 9, x=0.1, y=0.1, w=0.2, h=0.2)], [{"op": "desfoque.apagar", "id": "d1"}]),
    ("borrão à mão e não é placa (medidas de 0 a 1)", [], [V("desfoque.inserir", 5, 9, x=0.8, y=0.1, w=0.5, h=0.2, motivo="rosto"), V("placa.ignorar", 1, 2, x=0.1, y=0.1, w=0.1, h=0.1), V("desfoque.inserir", 5, 9, x=1, y=0, w=0.2, h=0.2)]),
    ("enquadramento, formato e nome", [], [{"op": "enquadramento.definir", "video": "V2", "modo": "rosto"}, {"op": "formato.definir", "formato": "horizontal"}, {"op": "formato.definir", "formato": "horizontal"}, {"op": "projeto.renomear", "nome": "  Corre   de sexta "}]),
    ("o que não existe é recusado", [], [{"op": "placa.desligar"}, {"op": "_tirar", "lista": "itens", "id": "i1"}]),
    ("id provisório da tela", [], [texto(10, tmp="tmp-a1"), {"op": "item.mover", "id": "tmp-a1", "inicio": 20}]),
    # acrescentados na 0.3 (o que a equipe da tela achou ao portar)
    ("aparar para onde começa o vizinho", [cortar(30, 40)], [{"op": "trecho.aparar", "trecho": "t1", "fim": 60}, {"op": "trecho.aparar", "trecho": "t1", "fim": 60}]),
    ("aparar pulando o vizinho é recusado", [cortar(30, 40)], [{"op": "trecho.aparar", "trecho": "t1", "inicio": 50, "fim": 70}, {"op": "trecho.aparar", "trecho": "t4", "inicio": 10}]),
    ("aparar a cópia não para no original", [cortar(60, 120), COPIA], [{"op": "trecho.aparar", "trecho": "t4", "fim": 90}]),
    ("música que terminava em outro vídeo", [V("musica.inserir", 10, 20, faixa="a", video_fim="V2")], [{"op": "musica.mudar", "id": "m1", "video_fim": "V1", "fim": 60}]),
    ("música do vídeo inteiro precisa de lugar para deixar de ser", [{"op": "musica.inserir", "faixa": "x"}], [{"op": "musica.mudar", "id": "m1", "inteiro": False}, V("musica.mudar", 5, 25, id="m1", inteiro=False), {"op": "musica.mudar", "id": "m1", "inteiro": False}]),
    ("texto do vídeo inteiro não se move", [{"op": "texto.inserir", "texto": "@canal", "inteiro": True}], [{"op": "item.mover", "id": "i1", "inicio": 5}, {"op": "texto.mudar", "id": "i1", "inicio": 5}, V("item.copiar", 5, id="i1"), {"op": "texto.mudar", "id": "i1", "cor": "#FF0000"}]),
    ("texto deixa de ser do vídeo inteiro", [{"op": "texto.inserir", "texto": "@canal", "inteiro": True}], [{"op": "texto.mudar", "id": "i1", "inteiro": False}]),
    ("texto deixa de ser do vídeo inteiro e vai para um momento", [{"op": "texto.inserir", "texto": "@canal", "inteiro": True}], [V("texto.mudar", 7, 9, "V2", id="i1", inteiro=False)]),
    ("mudar para um momento cortado é recusado", [cortar(30, 40), texto(10)], [{"op": "texto.mudar", "id": "i1", "inicio": 34}, {"op": "texto.mudar", "id": "i1", "inicio": 41}]),
    ("o pedaço indicado manda mais que o número da cópia", [COPIA], [texto(10, trecho="t1", copia=1), texto(20, trecho="t4", copia=0)]),
    ("sugestão guarda o motivo e o grupo", [], [texto(10, motivo="Falou quanto  ganhou", grupo="sg1", por="sugestao")]),
    ("meme que não baixou", [V("midia.inserir", 50, 53, origem="meme", ref="p_x", midia="video", estado="esperando")], [{"op": "midia.mudar", "id": "i1", "estado": "erro"}]),
    # acrescentados na 0.4 (pedidos da equipe do chat)
    ("replay que repete", [], [V("efeito.inserir", 10, 12, tipo="replay", vezes=2), V("efeito.inserir", 20, 22, tipo="replay", vezes=9), V("efeito.inserir", 30, 31, tipo="zoom", vezes=3), {"op": "efeito.mudar", "id": "i1", "vezes": 3}]),
    ("estilo da legenda só da lista", [], [{"op": "regra.definir", "chave": "legenda.estilo", "valor": "branca"}, {"op": "regra.definir", "chave": "legenda.estilo", "valor": "inventado"}]),
    ("nome de arquivo com dois pontos no meio", [], [{**MEME, "origem": "arquivo", "ref": "sons/a..b.mp4"}, {**MEME, "origem": "arquivo", "ref": "sons/../b.mp4"}, {**MEME, "origem": "arquivo", "ref": "./b.mp4"}]),
    # acrescentados na 0.6 (pedido da equipe da tela)
    ("aparar a narração", [NARRA], [{"op": "midia.mudar", "id": "i1", "dur": 12.5}, {"op": "midia.mudar", "id": "i1", "linha": 14.4, "comeco": 2, "dur": 10}, {"op": "midia.mudar", "id": "i1", "inicio": 5, "fim": 8}, {"op": "midia.mudar", "id": "i1", "dur": 0.05}]),
    # acrescentados na 1.0
    ("não é dado pessoal", [], [V("dado.ignorar", 12, 14.5), V("dado.ignorar", 0, 60), {"op": "dado.ignorar", "video": "V1", "inicio": 5}]),
    # acrescentados na 1.1
    ("borrão que segue o alvo", [], [V("desfoque.inserir", None, None, x=0.1, y=0.2, w=0.3, h=0.1, s=40.5, segue=True, motivo="placa"), V("desfoque.inserir", 5, 9, x=0.1, y=0.2, w=0.3, h=0.1, s=6), V("desfoque.inserir", None, None, x=0.1, y=0.2, w=0.3, h=0.1, s=500, segue=True)]),
    ("mudar o borrão", [V("desfoque.inserir", 5, 9, x=0.1, y=0.2, w=0.3, h=0.1), V("desfoque.inserir", None, None, x=0.1, y=0.2, w=0.3, h=0.1, s=40, segue=True)], [{"op": "desfoque.mudar", "id": "d1", "fim": 12}, {"op": "desfoque.mudar", "id": "d2", "x": 0.8, "s": 41}, {"op": "desfoque.mudar", "id": "d1", "inicio": 20}, {"op": "desfoque.mudar", "id": "d1"}]),
    ("voltar a proteger", [V("placa.ignorar", 5, 8, x=0.1, y=0.1, w=0.2, h=0.1), V("dado.ignorar", 5, 8)], [{"op": "placa.voltar", "id": "p1"}, {"op": "dado.voltar", "id": "b1"}, {"op": "dado.voltar", "id": "b1"}]),
    ("zoom mirado", [], [V("efeito.inserir", 5, 7, tipo="zoom", x_pct=80), V("efeito.inserir", 20, 22, tipo="tremor", x_pct=80, y_pct=10), {"op": "efeito.mudar", "id": "i1", "x_pct": 25, "y_pct": 130}]),
    ("mover a imagem num pedaço", [V("enquadramento.definir", 10, 30, modo="livre", x_pct=30, escala=1.5)], [V("enquadramento.definir", 18, 20, modo="rosto", x_pct=9), V("enquadramento.definir", 5, 5.2, modo="livre"), {"op": "enquadramento.definir", "video": "V2", "modo": "livre", "escala": 9}]),
    ("enquadramento do vídeo todo apaga os pedaços", [V("enquadramento.definir", 10, 30, modo="livre", x_pct=30)], [{"op": "enquadramento.definir", "video": "V1", "modo": "cinema"}]),
    ("pausa mínima", [], [{"op": "pausas.definir", "jeito": "cortar", "minimo_s": 0.1}]),
]


def visivel(p: dict) -> dict:
    return {k: v for k, v in p.items() if k not in FORA}


def gerar() -> list:
    base = ops.novo_projeto("p1", "Teste", videos=VIDEOS)
    out = []
    for nome, antes, lista in CASOS:
        r0 = ops.executar(base, antes, "mao")
        assert not r0["recusadas"], (nome, r0["recusadas"])
        r = ops.executar(r0["projeto"], lista, "mao")
        a, d = visivel(r0["projeto"]), visivel(r["projeto"])
        out.append({"nome": nome, "antes": {**a, "prox": r0["projeto"]["prox"]}, "ops": lista, "recusadas": [x["i"] for x in r["recusadas"]],
                    "depois": {k: v for k, v in d.items() if v != a[k]}})
    return out


if __name__ == "__main__":
    destino = Path(__file__).with_name("ops.json")
    destino.write_text("[\n" + ",\n".join(json.dumps(c, ensure_ascii=False) for c in gerar()) + "\n]\n", encoding="utf-8")
    print(len(CASOS), "casos,", destino.stat().st_size // 1024, "KB")
