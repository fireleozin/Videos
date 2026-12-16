"""1.6.2: aba "Legenda" do editor (E1), legenda que não junta frases diferentes e "Buscar na fala" (R3)."""
import pytest

from cortes_app import busca_fala, legendas


def _pal(lista):
    return [(a, b, p, 0) for a, b, p in lista]


def _textos_blocos(lista, **k):
    pal = legendas._palavras_prontas(_pal(lista), {})
    return [" ".join(x["w"] for x in bl) for bl in legendas._blocos(pal, **k)]


# ---------------------------------------------------------------- legenda palavra por palavra
def test_nao_junta_fim_de_frase_com_a_proxima():
    blocos = _textos_blocos([(0.0, 0.3, "por"), (0.3, 0.6, "você."), (0.62, 1.0, "Obrigado,"), (1.0, 1.4, "obrigado")])
    assert "VOCÊ OBRIGADO" not in blocos and blocos[0].endswith("VOCÊ")


def test_pontuacao_solta_quebra_a_frase():
    """Outro motor de transcrição devolve o ponto como palavra à parte ("você" + "."): cola na de antes e quebra."""
    blocos = _textos_blocos([(0.0, 0.3, "por"), (0.3, 0.6, "você"), (0.6, 0.6, "."), (0.62, 1.0, "Obrigado")])
    assert blocos == ["POR VOCÊ", "OBRIGADO"]
    assert "…" in legendas._juntar_hifens([(0, 0.3, "então", 0), (0.3, 0.3, "…", 0)])[0][2]


def test_reticencias_e_aspas_tambem_fecham_a_frase():
    assert _textos_blocos([(0, 0.3, "sei"), (0.3, 0.6, "lá…"), (0.65, 1, "Bora")]) == ["SEI LÁ…", "BORA"]
    assert _textos_blocos([(0, 0.3, "ele"), (0.3, 0.6, "falou.\""), (0.65, 1, "Eu")])[-1] == "EU"


def test_pausa_maior_que_0_3_quebra_e_menor_nao():
    assert _textos_blocos([(0, 0.3, "olha"), (0.65, 1.0, "isso")]) == ["OLHA", "ISSO"]
    assert _textos_blocos([(0, 0.3, "olha"), (0.45, 0.8, "isso")]) == ["OLHA ISSO"]


def test_valor_continua_junto_mesmo_com_pausa_curta():
    assert _textos_blocos([(0, 0.3, "R$"), (0.7, 1.0, "300")]) == ["R$ 300"]


def test_legenda_branca_usa_a_mesma_quebra(tmp_path):
    pal = [(0.0, 0.3, "por", 0), (0.3, 0.6, "você.", 0), (0.62, 1.0, "Obrigado,", 0), (1.0, 1.4, "obrigado", 0)]
    ap = {"titulo": {"mostrar": False}, "legenda": {"estilo": "branca", "max_palavras": 3}}
    arq = tmp_path / "l.ass"
    legendas.gerar_ass(pal, 3.0, "", ap, "rosto", {}, str(arq), 1080, 1920)
    txt = arq.read_text(encoding="utf-8")
    assert "VOCÊ" in txt and not any("VOCÊ" in l and "OBRIGADO" in l for l in txt.splitlines())


# ---------------------------------------------------------------- E1: tempo das palavras trocadas
ORIG = [[1.0, 1.3, "hoje", 0.9], [1.3, 1.7, "eu", 0.9], [1.7, 2.3, "faturemo", 0.4]]


def test_mesma_quantidade_mantem_o_tempo_de_cada_palavra():
    novas = legendas.distribuir_tempo(ORIG, "hoje eu faturei")
    assert [(a, b) for a, b, _ in novas] == [(1.0, 1.3), (1.3, 1.7), (1.7, 2.3)]


def test_outra_quantidade_divide_pelo_tamanho_e_nunca_cai_na_pausa():
    orig = [[1.0, 1.5, "hoje", 0.9], [3.0, 3.5, "fiz", 0.9]]      # pausa de 1,5 s no meio
    novas = legendas.distribuir_tempo(orig, "hoje eu fiz muito")
    assert len(novas) == 4 and novas[0][0] == pytest.approx(1.0)
    for a, b, _ in novas:
        assert (1.0 - 1e-6 <= a < 1.5) or (3.0 - 1e-6 <= a < 3.5), (a, b)
        assert b > a
    assert [a for a, _, _ in novas] == sorted(a for a, _, _ in novas)
    longa, curta = novas[3], novas[1]           # "muito" ganha mais tempo que "eu"
    assert longa[1] - longa[0] > curta[1] - curta[0]


def test_aplicar_troca_mascara_palavrao_e_nunca_e_duvidosa():
    trocas = [{"id": "t1", "video": "V1", "inicio": 1.0, "fim": 2.3, "texto": "hoje foi caralho"}]
    out = legendas.aplicar_trocas(ORIG + [[3.0, 3.4, "bora", 0.9]], trocas, "V1")
    assert [w[2] for w in out] == ["hoje", "foi", "c*ralho", "bora"]
    assert all(w[3] == 1.0 for w in out[:3])
    assert legendas.aplicar_trocas(ORIG, trocas, "V2") is ORIG            # outro vídeo: nada muda


def test_troca_vazia_tira_a_frase_da_legenda():
    out = legendas.aplicar_trocas(ORIG, [{"video": "V1", "inicio": 1.0, "fim": 2.3, "texto": ""}], "V1")
    assert out == []


def test_versao_da_troca_longa_curta_ambas():
    t = lambda v: [{"video": "V1", "inicio": 1.0, "fim": 2.3, "texto": "a b c", "versao": v}]   # noqa: E731
    assert legendas.aplicar_trocas(ORIG, t("longa"), "V1", curta=True) is ORIG
    assert [w[2] for w in legendas.aplicar_trocas(ORIG, t("longa"), "V1")] == ["a", "b", "c"]
    assert legendas.aplicar_trocas(ORIG, t("curta"), "V1") is ORIG
    assert [w[2] for w in legendas.aplicar_trocas(ORIG, t("ambas"), "V1", curta=True)] == ["a", "b", "c"]


def test_trocas_invalidas_sao_ignoradas():
    assert legendas.trocas_validas([None, {"video": "V1"}, {"video": "V1", "inicio": 2, "fim": 1, "texto": "x"},
                                    {"video": "V1", "inicio": "nan", "fim": 3}]) == []
    t = legendas.trocas_validas([{"video": "V1", "inicio": 1, "fim": 2, "texto": "a\n{\\b1}b", "versao": "x"}])[0]
    assert t["texto"] == "a b" and t["versao"] == "ambas"


# ---------------------------------------------------------------- E1: as frases da aba "Legenda"
FALA = {"V1": {"palavras": [[0.5, 0.8, "Olha", 0.9], [0.8, 1.1, "isso.", 0.9], [1.2, 1.5, "Que", 0.9],
                            [1.5, 1.9, "caralho", 0.9], [3.0, 3.4, "bora", 0.9], [3.4, 3.8, "Mercedes", 0.9]]}}


def test_linhas_por_frase_com_tempo_do_corte():
    trechos = [{"video": "V1", "inicio": 0.0, "fim": 1.15}, {"video": "V1", "inicio": 1.15, "fim": 5.0}]
    ls = legendas.linhas_da_fala(trechos, FALA)
    assert [l["original"] for l in ls] == ["Olha isso.", "Que c*ralho", "bora Mercedes"]
    assert ls[1]["trecho"] == 1 and ls[1]["t_corte"] == pytest.approx(1.2)
    assert ls[0]["palavras"][0] == {"t": 0.5, "fim": 0.8, "w": "Olha"}
    assert all(l["troca"] is None for l in ls)


def test_linha_com_troca_e_palavrao_sem_bipe():
    trechos = [{"video": "V1", "inicio": 0.0, "fim": 5.0}]
    ls = legendas.linhas_da_fala(trechos, FALA)
    alvo = ls[2]
    troca = {"id": "t1", "video": "V1", "inicio": alvo["inicio"], "fim": alvo["fim"], "texto": "bora porra",
             "original": alvo["original"]}
    ls2 = legendas.linhas_da_fala(trechos, FALA, [troca])
    l = next(x for x in ls2 if x["troca"] == "t1")
    assert l["texto"] == "bora porra" and [w["w"] for w in l["novas"]] == ["bora", "p*rra"]
    assert l["palavroes_sem_bipe"] and l["palavroes_sem_bipe"][0]["w"] == "p*rra"
    oc = [{"video": "V1", "inicio": 3.3, "fim": 3.9, "acao": "bipar", "motivo": "palavrao"}]
    l3 = next(x for x in legendas.linhas_da_fala(trechos, FALA, [troca], ocultar=oc) if x["troca"] == "t1")
    assert l3["bipe"] and not l3["palavroes_sem_bipe"]


def test_troca_sem_fala_continua_na_lista():
    ls = legendas.linhas_da_fala([{"video": "V1", "inicio": 0.0, "fim": 9.0}], {"V1": {"palavras": []}},
                                 [{"id": "t9", "video": "V1", "inicio": 2, "fim": 3, "texto": "oi", "original": "ola"}])
    assert len(ls) == 1 and ls[0]["sumiu"] and ls[0]["original"] == "ola"


# ---------------------------------------------------------------- R3: buscar na fala
WS = [[0, 0.4, "Hoje"], [0.5, 0.9, "eu"], [1, 1.4, "faturei"], [1.5, 1.9, "trinta"], [2, 2.3, "mil."],
      [3.5, 3.9, "Na"], [4, 4.5, "Mercêdes"], [5, 5.4, "R$300"], [5.5, 5.9, "duzentos"]]


@pytest.mark.parametrize("q,esperado", [
    ("30.000", [(3, 4)]), ("30 mil", [(3, 4)]), ("trinta mil", [(3, 4)]), ("MERCEDES", [(6, 6)]),
    ("fatur", [(2, 2)]), ("300", [(7, 7)]), ("200", [(8, 8)]), ("faturei 30 mil", [(2, 4)]), ("carro", []),
])
def test_busca_tolerante(q, esperado):
    assert busca_fala.achar(WS, busca_fala.preparar_consulta(q)) == esperado


def test_pedaco_sugerido_encaixa_na_frase():
    ws = [[k * 1.0, k * 1.0 + 0.8, f"p{k}" + ("." if k in (6, 21, 28) else "")] for k in range(40)]
    ini, fim = busca_fala.pedaco_sugerido(ws, 10, 10, 60.0)
    assert ini == pytest.approx(7.0 - 0.25)           # começo da frase depois de "p6."
    assert fim == pytest.approx(28.8 + 0.3)           # fim da frase "p28." (~20 s: "p21." daria curto demais)
    ini2, fim2 = busca_fala.pedaco_sugerido([[1.0, 1.4, "oi"]], 0, 0, 5.0)
    assert ini2 == pytest.approx(0.75) and fim2 == 5.0       # começo da fala; o fim não passa do vídeo


def test_bipe_posto_a_mao_fica_quando_o_app_refaz_a_lista():
    from cortes_app import heuristica, pipeline
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    tr = {"duracao": 6.0, "palavras": [[0.5, 0.9, "olha", 0.95], [1.0, 1.4, "isso", 0.95]], "segmentos": []}
    manual = {"video": "V1", "inicio": 0.96, "fim": 1.44, "motivo": "palavrao", "acao": "bipar", "texto": "p*rra",
              "manual": True}
    c = {"trechos": [{"video": "V1", "inicio": 0, "fim": 5}], "ocultar": [manual]}
    heuristica._ocultar(c, {"V1": {"id": "V1", "caminho": "x.mp4", "transcricao": tr}}, cfg)
    assert any(x.get("manual") and x["inicio"] == 0.96 for x in c["ocultar"])
    c2 = {"trechos": [{"video": "V2", "inicio": 0, "fim": 5}], "ocultar": [manual]}     # vídeo saiu do corte
    heuristica._ocultar(c2, {"V2": {"id": "V2", "caminho": "y.mp4", "transcricao": tr}}, cfg)
    assert not c2["ocultar"]


def test_palavra_trocada_vem_marcada():
    out = legendas.aplicar_trocas(ORIG, [{"video": "V1", "inicio": 1.0, "fim": 2.3, "texto": "a b c"}], "V1")
    assert all(len(w) == 5 and w[4] == "troca" for w in out)


# ---------------------------------------------------------------- crítico visual (1.6.2): tempo e máscara
FRASE = [[10.0, 10.4, "tarde", .9], [10.45, 10.7, "pra", .9], [10.75, 11.2, "carai,", .9], [11.6, 11.8, "cê", .9],
         [11.85, 11.95, "é", .9], [12.0, 12.5, "louco", .9]]


def test_palavras_iguais_mantem_o_tempo_e_a_trocada_nao_adianta():
    novas = legendas.distribuir_tempo(FRASE, "tarde pra caralho, você é louco demais")
    t = {p: (a, b) for a, b, p in novas}
    assert t["tarde"] == (10.0, 10.4) and t["pra"] == (10.45, 10.7)
    assert t["caralho,"][0] == 10.75 and t["você"][0] == 11.6          # nunca antes do "cê" ser dito
    assert t["louco"][0] == 12.0 and 12.0 < t["demais"][0] < 12.5        # "demais" divide o tempo do "louco"
    assert all(b - a >= legendas.DUR_MIN_PALAVRA - 1e-6 for a, b, _ in novas)
    assert [a for a, _, _ in novas] == sorted(a for a, _, _ in novas)


def test_trecho_trocado_se_divide_so_no_tempo_dele():
    novas = legendas.distribuir_tempo(FRASE, "tarde pra caralho mesmo, cê é louco")
    t = {p: (a, b) for a, b, p in novas}
    assert 10.75 <= t["caralho"][0] < t["mesmo,"][0] < 11.2 and t["mesmo,"][1] <= 11.2 + 1e-6
    assert t["cê"] == (11.6, 11.8)


def test_duracao_minima_sem_passar_da_vizinha():
    orig = [[1.0, 1.03, "a", .9], [1.05, 1.5, "b", .9]]
    novas = legendas.distribuir_tempo(orig, "x y z")
    for k, (a, b, _) in enumerate(novas):
        assert b > a
        if k + 1 < len(novas):
            assert b <= novas[k + 1][0] + 1e-6
    assert legendas.distribuir_tempo(orig, "a b")[0][1] - 1.0 >= 0.05


@pytest.mark.parametrize("palavra,esperado", [
    ("FODA-SE", "F*da-SE"), ("foda-se!", "f*da-se!"), ("cacete", "c*cete"), ("fdp", "f*p"), ("Pqp!", "P*p!"),
    ("vsf", "v*f"), ("bosta", "b*sta"), ("arrombado", "arr*mbado"), ("cuzão", "c*zão"), ("putaria", "p*taria"),
    ("caralho,", "c*ralho,"), ("C*RALHO", "C*RALHO"), ("bem-vindo", "bem-vindo"), ("casa", "casa"),
])
def test_mascara_dos_palavroes(palavra, esperado):
    assert legendas.mascarar_palavrao(palavra) == esperado


def test_censurar_mascara_cada_parte_do_hifen():
    assert legendas.censurar("FODA-SE", {"foda": "f*da"}) == "F*da-SE"
    assert legendas.censurar("bem-vindos", {"bem-vindos": "bem-vindos!"}) == "bem-vindos!"


def test_sem_mascara_na_lista_a_segunda_letra_vira_asterisco(monkeypatch):
    monkeypatch.setattr(legendas, "e_palavrao", lambda p, cfg=None: legendas._norm_alinhar(p) == "xablau")
    assert legendas.mascarar_palavrao("Xablau!") == "X*blau!"


def test_tudo_que_bipa_sai_disfarcado_na_legenda():
    """A legenda bate com o bipe (heuristica.PALAVRAO e a lista da censura), também sem a troca da aba Legenda."""
    from cortes_app import heuristica
    ditas = ["porra", "caralho", "puta", "merda", "foda", "fdp", "cacete", "FODA-SE", "Porra!", "carai"]
    pal = legendas._palavras_prontas([(k, k + 0.4, w, 0) for k, w in enumerate(ditas)], {})
    for wd, dita in zip(pal, ditas):
        assert "*" in wd["raw"], (dita, wd["raw"])
        assert not heuristica.PALAVRAO.search(wd["raw"].replace("*", "")) or "*" in wd["raw"]
