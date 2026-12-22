import json, random, sys
sys.path.insert(0, "/home/user/wt/rascunho/ia/prototipo"); from proto import *
from cortes_app import selecionar
ETQ = ["risada", "choque", "vergonha", "dinheiro", "aplauso", "suspense", "erro", "comemoracao", "tristeza", "raiva", "duvida", "surpresa"]
REG = ["legenda.dinheiro=cor", "legenda.hora=algarismo", "legenda.numeros_pequenos=algarismo", "legenda.tamanho=maior|menor", "legenda.posicao=alta|media|baixa", "legenda.cor=cor"]
E = json.dumps(esquema(ETQ), ensure_ascii=False)
print("esquema:", len(E), "car. | sistema:", len(SISTEMA), "car.")
random.seed(7)
VOC = "então aí eu fui lá pegar o cara no posto e ele falou que não tinha troco daí eu falei beleza vamos ver quanto deu a corrida hoje foi um dia puxado mas rendeu bastante".split()
def frase(n=36):
    s = ""
    while len(s) < n: s += (" " if s else "") + random.choice(VOC)
    return s
CASOS = {"enxuto (24 frases perto do momento)": 24, "vídeo de 15 min inteiro": round(13.0 * 15), "vídeo de 60 min inteiro": round(13.0 * 60)}
CPT = 2.5; SAIDA_TIPICA = 800; TETO = 2000
def usd(m, e, s):
    pe, ps = selecionar.PRECOS[m]
    if m.startswith("claude-haiku") and e > 100_000: pe, ps = 0.5, 2.5
    return e / 1e6 * pe + s / 1e6 * ps
for nome, n in CASOS.items():
    msg, _, _ = montar("coloca uma risada na parte que eu brinco com o cara do posto e escreve DEU RUIM em verde em 1:23", [(f"F{i+1}", frase()) for i in range(n)], [("I1", "texto verde: META BATIDA"), ("I2", "zoom médio")], ETQ, REG)
    ent = round((len(E) + len(SISTEMA) + len(msg)) / CPT)
    print(f"{nome}: mensagem {len(msg)} car., total {len(E)+len(SISTEMA)+len(msg)} car. = ~{ent} tokens")
    for m in selecionar.PRECOS:
        print(f"    {m:18s} típico US$ {usd(m, ent, SAIDA_TIPICA):.5f} | teto (max_tokens={TETO}) US$ {usd(m, ent, TETO):.5f} | pedidos com US$ 10: {int(10/usd(m, ent, SAIDA_TIPICA))}")
um = {"op": "texto.inserir", "quando": {"em": "fala", "frase": "F12", "palavras": "deu trezentos", "tempo": ""}, "ate": {"em": "nenhum", "frase": "", "palavras": "", "tempo": ""}, "todas": False, "alvo": "", "texto": "DEU RUIM", "de": "", "opcao": "verde", "etiqueta": "", "do_pedido": "escreve DEU RUIM em verde"}
print("uma op em JSON:", len(json.dumps(um, ensure_ascii=False, separators=(",", ":"))), "car.")
