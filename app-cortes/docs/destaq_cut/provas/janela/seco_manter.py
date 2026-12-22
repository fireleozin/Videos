"""Prova 3 no ensaio seco: Edição completa, um trecho por vídeo, tirar_pausas=false. O que o motor muda sozinho?"""
import json, pickle, sys
import base, itens, seco, sinteticos
from base import rend, rostos
from lote_unico import FONTE, item, cfg_limpo


def sint(f, caps=False):
    vids, trs, tre = {}, {}, []
    for k, n in enumerate(sinteticos.S):
        a, tr = sinteticos.fazer(n); vids[n], trs[n] = a, tr
        tre.append({"video": n, "inicio": 0.0, "fim": sinteticos.S[n][0], **({"capitulo": f"Cap {k + 1}"} if caps else {})})
    return item(f, edicoes=False, trechos=tre), vids, trs


O = {n: getattr(rend, n) for n in ("_fim_com_respiro", "RESPIRO_MIN", "_sem_sobreposicao")}
OR = {n: getattr(rostos, n) for n in ("escuros",)}


def guardas(liga):
    """As guardas que faltam no motor (aqui por fora): fim não anda, imagem escura fica, trechos não se juntam."""
    if liga:
        rend._fim_com_respiro = lambda *a, **k: None
        rend.RESPIRO_MIN = -1.0
        rend._sem_sobreposicao = lambda t: [dict(x) for x in t]
        rostos.escuros = lambda *a, **k: []
    else:
        for n, v in O.items(): setattr(rend, n, v)
        rostos.escuros = OR["escuros"]


R = {}
casos = [("sint_h", sint("h"), 0), ("sint_v", sint("v"), 0), ("caps_h", sint("h", True), 0), ("sint_h_config", sint("h"), 1), ("caps_h_config", sint("h", True), 1),
         ("sint_h_guardas", sint("h"), 2), ("caps_h_guardas", sint("h", True), 2),
         ("real_v", (item("v", edicoes=False), FONTE, itens.TRS), 0), ("real_h", (item("h", edicoes=False), FONTE, itens.TRS), 0),
         ("real_h_config", (item("h", edicoes=False), FONTE, itens.TRS), 1), ("real_h_guardas", (item("h", edicoes=False), FONTE, itens.TRS), 2)]
for nome, (it, vids, trs), nivel in casos:
    cfg = cfg_limpo() if nivel else base.cfg_do()
    guardas(nivel == 2)
    try:
        r = seco.ensaio(f"m_{nome}", it, vids, trs, cfg)
    finally:
        guardas(False)
    R[nome] = r
    pedido = sum(min(t["fim"], 70.25 if "V1" in vids else 99) - t["inicio"] for t in it["trechos"])
    ef = {k: v for k, v in r["efeitos"].items() if v and k not in ("ocultos", "duvidosas", "enfases_candidatas", "planos")}
    print(f"{nome:16s} pedido {pedido:.2f} s -> {r['total']:.2f} s ({r['total'] - pedido:+.2f}) | trechos",
          [(t["video"], [(round(x, 2), round(y, 2)) for x, y in t["ints"]], t["trans"], t["congela_fim"], t["modo"]) for t in r["trechos"]], "|", json.dumps(ef, ensure_ascii=False), flush=True)
    print("    som:", [l[:230] for l in r["filtro"].split(";\n") if "loudnorm" in l][:1], flush=True)
(base.TRAB / "seco_manter.pkl").write_bytes(pickle.dumps(R))
