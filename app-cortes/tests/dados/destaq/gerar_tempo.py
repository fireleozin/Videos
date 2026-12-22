"""Gera tests/dados/destaq/tempo.json (casos do relógio, iguais para Python e TypeScript).

Rode só quando a REGRA mudar de propósito:  python3 tests/dados/destaq/gerar_tempo.py
Os números são conferidos por uma segunda conta, quadro a quadro, em tests/unit/test_destaq_tempo.py."""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2]))
from cortes_app.destaq import tempo as T  # noqa: E402

# fala 1: 0,5 a 5,0 | pausa até 9,0 | fala 2: 9,0 a 13,0 | pausa até 13,5 (curta) | fala 3: 13,5 a 15,0 | silêncio até 20
FALA = [[0.5, 0.95, "hoje", .9], [1.0, 1.25, "eu", .9], [1.3, 1.75, "ganhei", .9], [1.8, 2.35, "trezentos", .9],
        [2.4, 2.95, "reais", .9], [3.0, 3.8, "caraca", .9], [3.8, 4.3, "mano", .9], [4.4, 5.0, "né", .9],
        [9.0, 9.45, "rodei", .9], [9.5, 9.95, "duzentos", .9], [10.0, 10.8, "quilômetros", .9], [10.8, 11.0, "no", .9],
        [11.0, 11.5, "total", .9], [12.0, 12.4, "é", .9], [12.5, 13.0, "isso", .9], [13.5, 14.0, "aí", .9],
        [14.5, 15.0, "falou", .9]]
I1 = {"V1": {"dur": 20.0, "fps": 30.0, "w": 1920, "h": 1080}}
I2 = {**I1, "V2": {"dur": 12.0, "fps": 29.97, "w": 1080, "h": 1920}}
F1, F2 = {"V1": FALA}, {"V1": FALA, "V2": []}


def t(id_, a, b, v="V1"):
    return {"id": id_, "video": v, "inicio": a, "fim": b}


def r(a, b, v="V1", **k):
    return {"id": "r1", "video": v, "inicio": a, "fim": b, "ligado": True, **k}


def e(tipo, a, b, v="V1", **k):
    return {"id": "i1", "tipo": tipo, "video": v, "inicio": a, "fim": b, "ligado": True, **k}


def c(nome, trechos, pontos, falas=F1, infos=I1, fps=30, **k):
    return {"nome": nome, "corte": {"trechos": trechos, **k}, "falas": falas, "infos": infos, "fps": fps, "pontos": pontos}


TUDO = [t("t1", 0, 20)]
ACEL = {"jeito": "acelerar", "velocidade": 3.0, "minimo_s": 0.7, "excecoes": []}
CORT = {"jeito": "cortar", "minimo_s": 0.7, "excecoes": []}
META, OUVINDO = {"V1": [w for w in FALA if w[0] < 11]}, {"V1": {**I1["V1"], "ouvido": 11.0}}      # a fala ainda está sendo ouvida
CASOS = [
    c("vídeo inteiro", TUDO, [("V1", 0), ("V1", 7.25), ("V1", 20.0)]),
    c("corte no meio", [t("t1", 0, 5.5), t("t2", 9.0, 20)], [("V1", 5.4), ("V1", 5.5), ("V1", 7), ("V1", 9.0), ("V1", 10)]),
    c("fim do trecho passa do arquivo", [t("t1", 15, 99)], [("V1", 15), ("V1", 19.9)]),
    c("trecho dividido na agulha", [t("t1", 0, 5.5), t("t2", 5.5, 20)], [("V1", 5.4), ("V1", 5.5), ("V1", 6)]),
    c("trechos fora de ordem", [t("t2", 9, 13), t("t1", 0, 5)], [("V1", 9), ("V1", 1), ("V1", 4.9)]),
    c("uma palavra riscada", TUDO, [("V1", 2.9), ("V1", 3.0), ("V1", 3.4), ("V1", 3.8), ("V1", 5)], riscos=[r(3.0, 3.8)]),
    c("risco com emenda no ponto quieto", TUDO, [("V1", 2.94), ("V1", 3.0), ("V1", 3.8), ("V1", 3.9)],
      riscos=[r(3.0, 3.8, emenda=[2.9537, 3.8412])]),
    c("risco desligado não corta", TUDO, [("V1", 3.4)], riscos=[r(3.0, 3.8, ligado=False)]),
    c("dois riscos com lasca no meio", TUDO, [("V1", 1.27), ("V1", 1.8)], riscos=[r(1.0, 1.25), r(1.3, 1.8)]),
    c("risco na divisa de dois trechos", [t("t1", 0, 3.4), t("t2", 3.4, 6)], [("V1", 2.9), ("V1", 3.2), ("V1", 3.6), ("V1", 4)],
      riscos=[r(3.0, 3.8)]),
    c("risco engole o trecho inteiro", [t("t1", 0, 2), t("t2", 3.0, 3.8), t("t3", 9, 10)], [("V1", 3.4), ("V1", 9)],
      riscos=[r(3.0, 3.8)]),
    c("meio quadro vai para o par", [t("t1", 0, 10)], [("V1", 0.1), ("V1", 0.3), ("V1", 1.0)],
      riscos=[r(0.15, 0.25), r(0.75, 0.95)]),
    c("trecho começa fora da grade", [t("t1", 1.017, 6.041)], [("V1", 1.017), ("V1", 2.5), ("V1", 4)], riscos=[r(3.0, 3.8)]),
    c("60 quadros por segundo", TUDO, [("V1", 2.9), ("V1", 3.8), ("V1", 6)], fps=60, riscos=[r(3.0083, 3.7917)],
      edicoes=[e("velocidade", 5, 9, velocidade=3)]),
    c("velocidade 3x", TUDO, [("V1", 5), ("V1", 6.5), ("V1", 9)], edicoes=[e("velocidade", 5, 9, velocidade=3.0)]),
    c("câmera lenta 0,25x", TUDO, [("V1", 10.5), ("V1", 11)], edicoes=[e("velocidade", 10, 11, velocidade=0.25)]),
    c("velocidade 16x não divide certo", TUDO, [("V1", 6), ("V1", 9.5)], edicoes=[e("velocidade", 5, 9.1, velocidade=16)]),
    c("velocidade acima do limite vira 16x", TUDO, [("V1", 9)], edicoes=[e("velocidade", 5, 9, velocidade=40)]),
    c("velocidade por cima de um risco", TUDO, [("V1", 2.5), ("V1", 4), ("V1", 5)], riscos=[r(3.0, 3.8)],
      edicoes=[e("velocidade", 2, 5, velocidade=2)]),
    c("velocidade atravessa a divisão", [t("t1", 0, 5.5), t("t2", 5.5, 20)], [("V1", 5.5), ("V1", 8)],
      edicoes=[e("velocidade", 5, 7, velocidade=2)]),
    c("duas velocidades sobrepostas", TUDO, [("V1", 6.5), ("V1", 7.5), ("V1", 9)],
      edicoes=[e("velocidade", 5, 7, velocidade=2), e("velocidade", 6, 8, velocidade=4)]),
    c("rampa", TUDO, [("V1", 5.1), ("V1", 5.5), ("V1", 7), ("V1", 8.9), ("V1", 10)],
      edicoes=[e("velocidade", 5, 9, velocidade=4, rampa=True)]),
    c("rampa que não cabe", TUDO, [("V1", 6)], edicoes=[e("velocidade", 5, 5.6, velocidade=2, rampa=True)]),
    c("replay", TUDO, [("V1", 9), ("V1", 11), ("V1", 12)], edicoes=[e("replay", 9, 11, velocidade=0.7)]),
    c("replay três vezes", TUDO, [("V1", 9), ("V1", 11), ("V1", 12)], edicoes=[e("replay", 9, 11, velocidade=0.5, vezes=3)]),
    c("replay dentro de uma velocidade", TUDO, [("V1", 9), ("V1", 10), ("V1", 12)],
      edicoes=[e("velocidade", 8, 12, velocidade=2), e("replay", 9, 10, velocidade=0.5)]),
    c("congelar que acrescenta tempo", TUDO, [("V1", 5.4), ("V1", 5.5), ("V1", 6)], edicoes=[e("congelar", 5.5, 7, acrescenta=True)]),
    c("congelar comum não muda o tempo", TUDO, [("V1", 6)], edicoes=[e("congelar", 5.5, 7)]),
    c("congelar no começo", TUDO, [("V1", 0), ("V1", 1)], edicoes=[e("congelar", 0, 1.5, acrescenta=True)]),
    c("congelar em lugar cortado some", TUDO, [("V1", 5)], riscos=[r(3.0, 3.8)], edicoes=[e("congelar", 3.4, 4.4, acrescenta=True)]),
    c("continua no fim do vídeo", TUDO, [("V1", 19.5)], edicoes=[e("continua", 20, 23)]),
    c("trecho copiado", [t("t1", 0, 5), t("t3", 3, 5), t("t2", 9, 13)], [("V1", 3.5), ("V1", 3.5, "t3"), ("V1", 9)]),
    c("efeito só na cópia", [t("t1", 0, 5), t("t3", 3, 5)], [("V1", 4), ("V1", 4, "t3"), ("V1", 4.8, "t3")],
      edicoes=[e("velocidade", 3.5, 4.5, velocidade=2, trecho="t3"), e("congelar", 4.8, 5.8, acrescenta=True, trecho="t3")]),
    c("efeito sem dono cai na primeira cópia", [t("t1", 0, 5), t("t3", 3, 5)], [("V1", 4.6), ("V1", 4, "t3")],
      edicoes=[e("velocidade", 3.5, 4.5, velocidade=2)]),
    c("pausas aceleradas", TUDO, [("V1", 5), ("V1", 5.05), ("V1", 7), ("V1", 8.8), ("V1", 9), ("V1", 16), ("V1", 20)],
      pausas_regra=ACEL),
    c("pausas cortadas", TUDO, [("V1", 5), ("V1", 7), ("V1", 8.85), ("V1", 16)], pausas_regra=CORT),
    c("uma pausa fica", TUDO, [("V1", 7), ("V1", 9), ("V1", 16)],
      pausas_regra={**ACEL, "excecoes": [{"video": "V1", "inicio": 5.05, "fim": 8.8, "jeito": "manter"}]}),
    c("só uma pausa cortada", TUDO, [("V1", 7), ("V1", 9), ("V1", 16)],
      pausas_regra={"jeito": "manter", "minimo_s": 0.7, "excecoes": [{"video": "V1", "inicio": 5.05, "fim": 8.8, "jeito": "cortar"}]}),
    c("velocidade escolhida ganha da pausa", TUDO, [("V1", 6), ("V1", 8), ("V1", 9)], pausas_regra=ACEL,
      edicoes=[e("velocidade", 4.5, 7, velocidade=0.5)]),
    c("ainda ouvindo, pausas cortadas", TUDO, [("V1", 5), ("V1", 7), ("V1", 11), ("V1", 14), ("V1", 20)], falas=META, infos=OUVINDO,
      pausas_regra=CORT),
    c("ainda ouvindo, pausas aceleradas", TUDO, [("V1", 5), ("V1", 7), ("V1", 11), ("V1", 14), ("V1", 20)], falas=META, infos=OUVINDO,
      pausas_regra=ACEL),
    c("ouvido no meio de uma pausa", TUDO, [("V1", 6), ("V1", 7.5), ("V1", 12)], falas={"V1": [w for w in FALA if w[0] < 5]},
      infos={"V1": {**I1["V1"], "ouvido": 7.0}}, pausas_regra=CORT),
    c("vídeo sem fala não tem pausa", [t("t1", 0, 12, "V2")], [("V2", 6)], falas=F2, infos=I2, pausas_regra=CORT),
    c("vários vídeos", [t("t1", 0, 5), t("t2", 1, 11.5, "V2"), t("t3", 9, 20)], [("V1", 4), ("V2", 2), ("V2", 11), ("V1", 9)],
      falas=F2, infos=I2, riscos=[r(3.0, 3.8), r(3.0, 3.8, "V2")], edicoes=[e("velocidade", 5, 9, "V2", velocidade=2)]),
    c("tudo junto", [t("t1", 0, 5.5), t("t2", 5.5, 14), t("t3", 9, 11), t("t4", 0, 6, "V2")],
      [("V1", 2.5), ("V1", 3.4), ("V1", 7), ("V1", 9.5), ("V1", 9.5, "t3"), ("V2", 3), ("V1", 15)], falas=F2, infos=I2,
      riscos=[r(3.0, 3.8, emenda=[2.98, 3.83]), r(10.8, 11.0)], pausas_regra=ACEL,
      edicoes=[e("congelar", 9.5, 11, acrescenta=True), e("replay", 12, 13), e("velocidade", 1, 4, "V2", velocidade=4, rampa=True)]),
    c("nada na linha do tempo", [], [("V1", 1)]),
]


def main():
    out = []
    for x in CASOS:
        tp = T.montar_tempo(x["corte"], x["falas"], x["infos"], x["fps"])
        pts = []
        for v, s, *tr in x["pontos"]:
            m = T.para_montado(tp, v, s, tr[0] if tr else None)
            pts.append({"video": v, "s": s, **({"trecho": tr[0]} if tr else {}), "montado": m,
                        "final": None if m is None else T.para_final(tp, m)})
        # final -> origem: o meio de cada passada (o replay é uma delas), de cada quadro parado e o último instante
        fins = [p["em"] + (f - p["em"]) * 0.37 for p, f in T._passadas_com_fim(tp)]
        fins += [T.para_final(tp, p["em"] + p["parado"] / 2) for p in tp["montagem"] if p.get("parado")]
        volta = []
        for f in sorted({round(f, 6) for f in fins if f is not None} | ({tp["total_final"]} if tp["passadas"] else set())):
            volta.append({"final": f, **T.para_origem(tp, f)})
        out.append({**{k: x[k] for k in ("nome", "corte", "falas", "infos", "fps")},
                    "esperado": {k: tp[k] for k in ("montagem", "passadas", "total_montado", "total_final")}, "pontos": pts, "volta": volta})
    (AQUI / "tempo.json").write_text("[\n" + ",\n".join(json.dumps(o, ensure_ascii=False) for o in out) + "\n]\n", encoding="utf-8")
    print(len(out), "casos")


if __name__ == "__main__":
    main()
