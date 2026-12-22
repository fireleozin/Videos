"""Destaq Cut: textos na tela e regras da legenda por projeto (sem FFmpeg)."""
import re

import pytest

from cortes_app import config, legendas as L, numeros as N
from cortes_app.destaq import legenda_projeto as LP, tempo, textos as T

INFOS = {"V1": {"dur": 20.0, "fps": 30, "w": 1920, "h": 1080}}


def tx(ident="i1", a=1.0, b=4.0, texto="R$ 300 no bolso", modo="alta", **k):
    pos = {"modo": modo, "x_pct": k.pop("x", 50), "y_pct": k.pop("y", 50)}
    return {"id": ident, "tipo": "texto", "video": "V1", "inicio": a, "fim": b, "texto": texto, "estilo": "contorno", "pos": pos, **k}


def proj(*itens, **k):
    return {"id": "E1", "manter_tudo": True, "formato": "vertical", "modo": "cinema",
            "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 20}], "edicoes": list(itens), **k}


def preparar(corte):
    return T.preparar(corte, tempo.calcular(corte, {}, {"V1": {"dur": 20.0}}, 30))


def fala(txt, t=0.3, d=0.4):
    return [[round(t + d * k, 2), round(t + d * k + 0.35, 2), w, 0.9] for k, w in enumerate(txt.split())]


def rodar(corte, txt, tmp_path, **cfg):
    destino = tmp_path / "ação é.ass"
    r = LP.ass_do_projeto(corte, {"V1": fala(txt)}, INFOS, dict(config.carregar(), canal="x", canal_atual="x", **cfg), destino)
    return destino.read_text(encoding="utf-8"), r


def limpo(ass):
    """Texto na tela, sem os desenhos."""
    return " ".join(re.sub(r"\{[^}]*\}", "", ln.split(",", 9)[-1]) for ln in ass.splitlines()
                    if ln.startswith("Dialogue") and "\\p1" not in ln)


# ---------------------------------------------------------------- tempo
def test_tempo_do_texto():
    ts, av = preparar(proj(tx(a=1, b=4)))
    assert (ts[0]["t0"], ts[0]["t1"], av) == (1.0, 4.0, [])
    # palavra riscada no meio: um texto só, mais curto
    ts, _ = preparar(proj(tx(a=1, b=4), riscos=[{"video": "V1", "inicio": 2, "fim": 3}]))
    assert [(t["t0"], t["t1"]) for t in ts] == [(1.0, 3.0)]
    # a imagem para no meio dele: continua na tela
    ts, _ = preparar(proj(tx(a=1, b=4), {"tipo": "congelar", "video": "V1", "inicio": 2, "fim": 3.5, "acrescenta": True}))
    assert [(t["t0"], t["t1"]) for t in ts] == [(1.0, 5.5)]


def test_texto_da_copia_e_texto_cortado():
    trechos = [{"id": "t1", "video": "V1", "inicio": 0, "fim": 5}, {"id": "t9", "video": "V1", "inicio": 2, "fim": 4}]
    ts, av = preparar(proj(tx("a", 2, 3), tx("b", 2, 3, trecho="t9"), tx("c", 8, 9), tx("d", 2, 3, trecho="sumiu"), trechos=trechos))
    assert [(t["id"], t["t0"]) for t in ts] == [("a", 2.0), ("b", 5.0)]
    assert len(av) == 1 and "foi cortado" in av[0]


def test_texto_no_video_inteiro_e_pedaco_que_saiu():
    trechos = [{"id": "t1", "video": "V1", "inicio": 0, "fim": 5}, {"id": "t2", "video": "V1", "inicio": 9, "fim": 12}]
    ts, av = preparar(proj(tx("a", 6, 7, inteiro=True), tx("b", 1, 2, trecho="-"), trechos=trechos))
    assert [(t["id"], t["t0"], t["t1"]) for t in ts] == [("a", 0.0, 8.0)] and len(av) == 1 and "foi cortado" in av[0]
    sem_video = {k: v for k, v in tx(inteiro=True).items() if k not in ("video", "inicio", "fim")}
    assert preparar(proj(sem_video))[0][0]["t1"] == 20.0
    assert T.caixa(sem_video) == T.caixa(tx())


def test_nada_some_calado():
    muitos = [tx(f"i{k}", k * 0.04, k * 0.04 + 1) for k in range(T.MAX_TEXTOS + 5)]
    ts, av = preparar(proj(*muitos))
    assert len(ts) == T.MAX_TEXTOS and "405 textos" in av[0]
    ts, av = preparar(proj(tx(texto="😂"), tx(texto="boa 😂"), tx(texto=""), tx(texto="a " * 400), tx(ligado=False)))
    assert len(ts) == 2 and len(av) == 4


def test_palavrao_no_texto_sai_disfarcado():
    assert "caralho" not in preparar(proj(tx(texto="que caralho")))[0][0]["texto"]


# ---------------------------------------------------------------- medida
@pytest.mark.parametrize("estilo", list(T.ESTILOS))
@pytest.mark.parametrize("quadro", [(1080, 1920), (1920, 1080)])
@pytest.mark.parametrize("tamanho", [40, 100, 250])
def test_nenhuma_palavra_some_e_tudo_cabe(estilo, quadro, tamanho):
    W, H = quadro
    for texto in ("oi", "essa parte aqui é importante, presta atenção", "ganhei R$ 1.500 em 143 km hoje", "palavra " * 37,
                  "https://exemplo.com.br/um-endereco-bem-comprido-que-nao-tem-espaco-nenhum/para/quebrar", "uma\nduas\ntrês\nquatro"):
        linhas, fs, larg, alt, bx, by = T._medir(texto.strip(), estilo, tamanho, W, H)
        junto = "".join("".join(linhas).split()).lower()
        assert junto == "".join(texto.split()).lower()
        assert larg + 2 * bx <= W and alt + 2 * by <= H and fs >= 13
        assert not any(x.endswith("R$") or x.endswith("143") for x in linhas)


def test_ultima_linha_nao_fica_com_uma_palavra_sozinha():
    linhas = T._medir("isso aqui é o que eu mais queria falar", "contorno", 100, 1080, 1920)[0]
    assert len(linhas) > 1 and len(linhas[-1].split()) > 1


def test_caixa_para_as_alcas():
    c = T.caixa(tx(modo="livre", x=50, y=40), 1080, 1920)
    assert (c["x_pct"], c["y_pct"]) == (50, 40) and c["larg_pct"] < 86
    canto = T.caixa(tx(modo="livre", x=0, y=100), 1080, 1920)           # encosta na borda, nunca sai do quadro
    assert canto["x_pct"] == pytest.approx(canto["larg_pct"] / 2, abs=0.01)
    assert canto["y_pct"] == pytest.approx(100 - canto["alt_pct"] / 2, abs=0.01)
    assert T.caixa(tx(modo="alta"), 1920, 1080)["y_pct"] == 14 and T.caixa(tx(texto="")) is None


# ---------------------------------------------------------------- lugar
def _bate(a, b):
    return all(abs(a[f"{e}_pct"] - b[f"{e}_pct"]) < (a[t] + b[t]) / 2 for e, t in (("x", "larg_pct"), ("y", "alt_pct")))


@pytest.mark.parametrize("formato", ["vertical", "horizontal"])
def test_textos_nao_se_cobrem(formato, tmp_path):
    corte = proj(tx("a"), tx("b", modo="alta"), tx("c", modo="auto"), tx("d", modo="livre", y=20), formato=formato)
    _, r = rodar(corte, "hoje eu rodei bastante e foi bom demais", tmp_path)
    ts = r["textos"]
    assert len(ts) == 4 and not any(_bate(x, y) for i, x in enumerate(ts) for y in ts[i + 1:])


def test_texto_desvia_do_rosto(tmp_path):
    base = {"V1": {"enquadramento": {"planos": [[0, "rosto"]], "rostos": [[k * 0.2, [[0.5, 0.2, 0.12]]] for k in range(100)]}}}
    _, r = rodar(proj(tx(), base=base, modo="auto"), "oi", tmp_path)
    x0, x1, y0, y1 = L.zonas_rosto([(0.5, 0.2, 0.12)], 1080, 1920)[0]
    c = r["textos"][0]
    assert r["exato"] and not _bate(c, T._em_pct(x0, y0, x1, y1, 1080, 1920))


def _legenda(ass):
    """[(ini, fim, y)] dos eventos de letra da legenda (os textos usam o estilo Tit)."""
    out = []
    for ln in ass.splitlines():
        c = ln.split(",", 9)
        if ln.startswith("Dialogue") and c[3] in ("Leg", "Nova"):
            h, m, s = c[1].split(":")
            h2, m2, s2 = c[2].split(":")
            out.append((int(m) * 60 + float(s), int(m2) * 60 + float(s2), float(re.search(r"\\pos\([-\d.]+,([-\d.]+)", c[9]).group(1))))
    return out


@pytest.mark.parametrize("formato,y", [("vertical", 68), ("horizontal", 92)])
def test_legenda_da_lugar_ao_texto_livre(formato, y, tmp_path):
    corte = proj(tx(a=2, b=5, modo="livre", y=y), formato=formato)
    ass, r = rodar(corte, "hoje eu rodei bastante na cidade e foi bom demais mano eu gostei muito disso", tmp_path)
    H = 1920 if formato == "vertical" else 1080
    c = r["textos"][0]
    cy0, cy1 = (c["y_pct"] - c["alt_pct"] / 2) * H / 100, (c["y_pct"] + c["alt_pct"] / 2) * H / 100
    leg = _legenda(ass)
    durante = [x for x in leg if x[0] < 4.9 and x[1] > 2.1]
    assert durante and all(not cy0 < v < cy1 for _, _, v in durante)              # continua na tela, em outra altura
    assert {v for a, b, v in leg if b <= 1.5} == {v for a, b, v in leg if a >= 5.2}      # e volta para o lugar dela


def test_sem_lugar_a_legenda_some_so_ali(tmp_path):
    corte = proj(tx(a=2, b=3, texto="palavra " * 30, tamanho=250, modo="livre", y=50), formato="horizontal",
                 aparencia={"legenda": {"tamanho": 200, "altura": 50}})
    ass, _ = rodar(corte, "hoje eu rodei bastante na cidade e foi bom demais mano", tmp_path)
    leg = _legenda(ass)
    assert any(a < 2 for a, _, _ in leg) and any(b > 3 for _, b, _ in leg)


# ---------------------------------------------------------------- regras da legenda
def test_dinheiro_com_prefixo(tmp_path):
    txt = "ganhei trezentos reais e paguei cinco reais e dez reais e cinquenta centavos"
    ass, _ = rodar(proj(formato="horizontal", aparencia={"legenda": {"dinheiro": {"cor": "#112233", "prefixo": True}}}), txt, tmp_path)
    assert limpo(ass) == "ganhei R$ 300 e paguei R$ 5 e R$ 10,50"
    assert "reais" not in limpo(ass) and "332211" in ass
    ass, _ = rodar(proj(formato="horizontal"), txt, tmp_path)
    assert "300 reais" in limpo(ass) and L._cor_tag(L.COR_VERDE) in ass          # verde é regra fixa


def test_prefixar_dinheiro():
    f = lambda t: " ".join(w[2] for w in N.prefixar_dinheiro([(k, k + 1, x.replace("_", " "), 0) for k, x in enumerate(t.split())]))  # noqa: E731
    assert f("300 reais") == f("R$_300 reais") == "R$ 300"
    assert f("1500 conto,") == "R$ 1.500," and f("um real") == "R$ 1" and f("2.000.000 de reais") == "R$ 2.000.000"
    for igual in ("um conto", "300 km", "300, reais", "dois paus", "reais"):
        assert f(igual) == igual


def test_por_extenso():
    casos = {"300": "trezentos", "1.250": "mil duzentos e cinquenta", "2026": "dois mil e vinte e seis", "11:30": "onze e meia",
             "10h": "dez horas", "R$ 10,50": "dez reais e cinquenta centavos", "100%": "cem por cento", "S26": "S26", "007": "007",
             "1500.": "mil e quinhentos."}
    assert {k: N.palavra_por_extenso(k) for k in casos} == casos
    assert N.palavra_por_extenso("200", "corridas") == "duzentas" and N.palavra_por_extenso("2", "dias") == "dois"


def test_hora_e_numeros_por_projeto(tmp_path):
    def sai(txt, **leg):
        return limpo(rodar(proj(formato="horizontal", aparencia={"legenda": leg}), txt, tmp_path)[0])
    falado = "comecei às onze e meia e fiz três corridas por 200 reais"
    assert "onze e meia" in sai(falado) and "três corridas" in sai(falado)
    assert "11:30" in sai(falado, hora="algarismo") and "três corridas" in sai(falado, hora="algarismo")
    assert "3 corridas" in sai(falado, numeros="algarismo") and "onze e meia" in sai(falado, numeros="algarismo")
    assert "duzentos reais" in sai(falado, numeros="extenso")
    ass, _ = rodar(proj(formato="horizontal", aparencia={"legenda": {"numeros": "extenso"}}), falado, tmp_path)
    assert f"{{\\c&H{L._cor_tag(L.COR_VERDE)}&}}duzentos reais" in ass          # continua verde


def test_aparencia_do_projeto():
    ap = config.aparencia({})
    assert LP.aparencia(ap, {}) is ap and LP.aparencia(ap, {"aparencia": {}}) is ap
    leg = LP.aparencia(ap, {"aparencia": {"legenda": {"tamanho": 999, "altura": 30, "cor": "verde", "estilo": "nenhum", "hora": "x",
                                                      "palavras_por_vez": 5, "caixa_alta": "não", "fundo": True}}})["legenda"]
    assert (leg["tamanho_pct"], leg["pos_y_pct"], leg["max_palavras"], leg["caixa_alta"], leg["fundo"]) == (200, 30, 5, False, True)
    assert leg["cor"] == ap["legenda"]["cor"] and leg["estilo"] == ap["legenda"]["estilo"] and "hora" not in leg
    assert "_projeto" not in ap["legenda"]


@pytest.mark.parametrize("formato", ["vertical", "horizontal"])
@pytest.mark.parametrize("estilo", config.ESTILOS_LEGENDA)
def test_todo_estilo_aceita_as_regras(formato, estilo, tmp_path):
    leg = {"estilo": estilo, "cor_dinheiro": "#112233", "prefixo_dinheiro": True, "caixa_alta": False, "fundo": True,
           "palavras_por_vez": 5, "tamanho": 130, "altura": 55, "cor_destaque": "#445566"}
    ass, r = rodar(proj(tx(modo="livre", y=55), formato=formato, aparencia={"legenda": leg}),
                   "hoje eu ganhei trezentos reais mano e foi bom demais", tmp_path)
    assert r["avisos"] == [] and "foi" in limpo(ass)
    assert "332211" in ass or estilo == "conversa" and formato == "vertical"          # o balão tem letra preta
    ass, r = rodar(proj(formato=formato, aparencia={"legenda": {"ligada": False}}), "hoje eu fui", tmp_path)
    assert r["eventos"] == 0


def test_esconder_so_ali(tmp_path):
    for formato in ("vertical", "horizontal"):
        ass, _ = rodar(proj(formato=formato, legenda_esconder=[{"video": "V1", "inicio": 1.5, "fim": 2.7}]),
                       "um dois tres quatro cinco seis sete oito nove dez", tmp_path)
        leg = _legenda(ass)
        assert not any(a < 2.69 and b > 1.51 for a, b, _ in leg)
        assert any(b <= 1.51 for _, b, _ in leg) and any(a >= 2.69 for a, _, _ in leg)


# ---------------------------------------------------------------- trocas
def test_trocar_em_todas():
    ws = fala("Mesmo assim foi. mesmo, o tres sentos conto mesmo")
    so_tempo = {"id": "c1", "video": "V1", "inicio": ws[0][0], "fim": ws[0][1], "de": "nada a ver", "para": "Igual", "todas": False}
    assert L.aplicar_trocas(ws, [so_tempo], "V1")[0][2] == "Igual"              # de um lugar só: vale o tempo, não o "de"
    out = L.aplicar_trocas(ws, [{"de": "mesmo", "para": "memo", "todas": True}, {"de": "três sentos", "para": "trezentos", "todas": True},
                                {"video": "V1", "inicio": ws[-1][0], "fim": ws[-1][1], "de": "mesmo", "para": "igual"}], "V1")
    assert [w[2] for w in out] == ["Memo", "assim", "foi.", "memo,", "o", "trezentos", "conto", "igual"]
    assert out[5][0] == ws[5][0] and out[6][0] == ws[7][0]                       # cada uma no tempo da que trocou
    assert L.aplicar_trocas(ws, [], "V1") is ws


def test_planos_e_rostos_gravados():
    base = {"V1": {"enquadramento": {"planos": [[0, "rosto"], [4, "cinema"], [8, "rosto"]], "rostos": [[1, [[0.5, 0.3, 0.1]]], [6, []], [9, []]]}}}
    corte = proj(base=base, modo="auto", trechos=[{"id": "t1", "video": "V1", "inicio": 0.5, "fim": 12, "_oi": 0}],
                 riscos=[{"video": "V1", "inicio": 3, "fim": 5}])
    pecas = LP._pecas(LP.contar(corte, corte["trechos"], {}, {"V1": 20.0}, 30), corte["trechos"])
    planos, rostos, exato = LP.planos_e_rostos(corte, pecas, {"V1": False})
    assert exato and planos == [(0.0, "rosto"), (2.5, "cinema"), (5.5, "rosto")]
    assert [(round(t, 3), len(r)) for t, r in rostos] == [(0.5, 1), (3.5, 0), (6.5, 0)]
    base["V1"]["enquadramento"]["formato"] = "horizontal"                       # gravado para outro quadro: não serve
    assert LP.planos_e_rostos(corte, pecas, {"V1": False})[2] is False


def test_trocar_300_acha_trezentos_falado():
    ws = [[k * 0.5, k * 0.5 + 0.4, p, 0.9] for k, p in enumerate("ganhei trezentos reais e trezentos e dois. Depois trezentos".split())]

    def troca(de, para):
        return " ".join(str(w[2]) for w in L.aplicar_trocas(ws, [{"de": de, "para": para, "todas": True}], "V1"))
    assert troca("300", "400") == "ganhei 400 reais e trezentos e dois. Depois 400"
    assert troca("R$ 300", "R$ 400") == "ganhei R$ 400 e trezentos e dois. Depois R$ 400"
    assert troca("300 reais", "muita grana") == "ganhei muita grana e trezentos e dois. Depois trezentos"


def test_srt_do_projeto_esconde_e_segue_a_velocidade():
    from cortes_app.destaq import legenda_projeto as LP
    leg = {"palavras": [(0.0, 0.4, "oi", 0), (2.0, 2.4, "segredo", 0), (4.0, 4.4, "tchau", 0)], "esconder": [(1.5, 3.0)]}
    assert LP.palavras_do_srt(leg, None) == [(0.0, 0.4, "oi", 0), (4.0, 4.4, "tchau", 0)]
    pecas = [(0.0, 1.0, 1.0, False), (1.0, 5.0, 2.0, False)]
    assert [round(w[0], 3) for w in LP.palavras_do_srt(leg, pecas)] == [0.0, 2.5]


def test_rs_na_frente_no_corte_automatico_so_com_o_sempre(tmp_path):
    from cortes_app import config
    ws = [(0.2, 0.5, "ganhei", 0), (0.5, 1.0, "trezentos", 0), (1.0, 1.4, "reais", 0)]

    def ass(**leg):
        p = tmp_path / "x.ass"
        L.gerar_ass(ws, 3.0, "", config.aparencia({"aparencia": {"legenda": {"estilo": "branca", **leg}}}), "cinema", {}, str(p))
        return p.read_text(encoding="utf-8")
    assert "YCbCr" not in ass() and "R$" not in ass() and ass() == ass(prefixo_dinheiro=False)
    com = ass(prefixo_dinheiro=True)
    assert "R$" in com and "REAIS" not in com and "YCbCr" not in com
