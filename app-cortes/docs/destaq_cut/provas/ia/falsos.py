"""Só CONTAGENS nas transcrições em cache (nada do conteúdo é impresso)."""
import glob, json, re, sys
from collections import Counter
sys.path.insert(0, "/home/user/wt/rascunho/ia/prototipo"); import proto
from cortes_app import privacidade, heuristica
arqs = [p for b in ("/home/user/Videos/app-cortes/dados/cache", "/home/user/Videos/app-cortes/dados") for p in glob.glob(b + "/**/*.json", recursive=True)]
vistos, n, c, fr, mask, chars, sent = set(), 0, Counter(), 0, 0, 0, 0
num = Counter()
for p in arqs:
    try: d = json.load(open(p, encoding="utf-8"))
    except Exception: continue
    if not (isinstance(d, dict) and isinstance(d.get("palavras"), list) and d.get("segmentos")): continue
    chave = json.dumps(d["palavras"][:30])
    if chave in vistos: continue
    vistos.add(chave); n += 1
    texto = " ".join(str(w[2]) for w in d["palavras"])
    for nome, rx in [("falado", proto.FALADO), ("url", proto.URL), ("caminho", proto.CAMINHO), ("arquivo", proto.ARQ), *[(k, v) for k, v in privacidade.PADROES.items()]]:
        c[nome] += len(rx.findall(texto))
    try: fs = heuristica.frases(d)
    except Exception: fs = d["segmentos"]
    m = {}
    for f in fs:
        fr += 1; t = f["texto"]; e = proto.esconder(t, m); mask += e != t; chars += len(t); sent += len(f"F{fr}: ") + len(e)
print("transcrições", n, "| frases", fr, "| frases com algo escondido", mask, "| por tipo", dict(c))
print("caracteres de fala", chars, "| com código F e sem segundos", sent, "| economia sobre '[ini-fim]'", round(1 - sent / (chars + fr * 13), 3))
