"""Destaq Cut, "Sugerir pra mim": cinco canais inventados, propriedades, recusas, 90 minutos e Python puro."""
import copy
import math
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import destaq_medidor as medidor  # noqa: E402

from cortes_app import privacidade  # noqa: E402
from cortes_app.destaq import sugerir as S  # noqa: E402

APP = Path(__file__).resolve().parents[2]
TIPOS = {"corre": "motorista", "papo": "podcast", "forno": "receitas", "play": "games", "dia": "vlog"}
CFG = {"canais": [{"id": k, "tipo": v} for k, v in TIPOS.items()], "canal_atual": "corre", "canal_padrao": "corre"}


def _c(canal, dur, *falas, **k):
    return {"canal": canal, "videos": [{"id": "V1", "nome": "a.mp4", "dur": float(dur)}],
            "falas": [{"video": "V1", "ini": t, "texto": x} for t, x in falas], **k}


MOTORISTA = _c(
    "corre", 420, (0.5, "Fala rapaziada, bora pra mais um dia."), (20, "Tocou uma corrida de quarenta e sete reais."),
    (50, "Até agora deu 340."), (80, "Rodei 143 quilômetros hoje."), (120, "Mano, que raiva."),
    (150, "O passageiro mora na Rua Horácio Lima, 160."), (180, "Já são doze corridas."), (230, "Bati a meta!"),
    (300, "Aceitei a corrida e veio 47 reais."), (330, "Fechei 11 horas na rua, trabalhando."), (400, "Valeu, falou!"))
RECEITA = _c(
    "forno", 300, (1, "Oi gente, hoje tem pão."), (30, "Custa menos de dez reais."),
    (60, "Deixa descansar quarenta minutos."), (100, "Liga o forno em 180 graus."), (140, "Caraca!"),
    (200, "Olha isso!"), (240, "Coloca duzentos ml de leite."))
JOGOS = _c(
    "play", 600, (1, "Salve galera!"), (40, "Errei!"), (43, "Bora de novo."), (100, "Ele morreu na ponte."),
    (103, "Não acredito!"), (108, "Que tiro foi esse?"), (200, "Fiz 340 pontos."), (300, "Nível 40 agora."),
    (400, "Ganhei! Ganhei!"), (405, "Boa time."))
VLOG = _c(
    "dia", 400, (1, "Bom dia!"), (30, "O pedágio custou vinte e três reais."), (70, "Nossa, que mico."),
    (74, "Todo mundo olhou."), (120, "Não consegui dormir."), (150, "Eu não acredito em horóscopo."),
    (200, "Perdi meu avô ano passado."), (205, "Meu Deus, que saudade."), (300, "Deu certo!"), (304, "Partiu praia."))
CANAIS = {"motorista": MOTORISTA, "receita": RECEITA, "jogos": JOGOS, "vlog": VLOG}


def podcast(minutos=90, semente=3):
    """90 min de conversa sem parar, ~2,8 palavras por segundo, com valores e reações no meio."""
    r = random.Random(semente)
    base = ("então a gente começou pequeno e foi aprendendo com o tempo porque ninguém ensina isso para você quando "
            "está começando um negócio do zero na garagem de casa").split()
    ws, t, fim, forte = [], 0.5, minutos * 60 - 2, 0
    while t < fim:
        frase = [r.choice(base) for _ in range(r.randint(6, 16))]
        x = r.random()
        if x < 0.05:
            frase += [str(r.randint(20, 900) * 10), "reais"]
        elif x < 0.08:
            frase = ["Caramba"]
        elif x < 0.10:
            frase = ["Que", "vergonha"]
        frase[-1] += "."
        for p in frase:
            ws.append([round(t, 2), round(t + 0.3, 2), p, 0.9])
            t += 0.33
        t += 0.3
        forte += 1
    ctx = medidor.montar_ctx(_c("papo", minutos * 60, (0, "oi")))
    ctx["falas"]["V1"] = {"estado": "ok", "ate_s": minutos * 60.0, "palavras": ws}
    return ctx


def aplicar(ctx, ops, ligado=True):
    """O que o núcleo faz com as ideias: viram itens e um pedido por ideia."""
    ctx = copy.deepcopy({k: v for k,
                         v in ctx.items() if k != "buscar_acervo"}) | {"buscar_acervo": ctx.get("buscar_acervo")}
    proj = ctx["projeto"]
    for o in ops:
        n = proj["prox"]["n"]
        proj["prox"]["n"] += 1
        alvo = []
        if o["op"] == "pausas.definir":
            if ligado:
                proj["pausas"].update({k: o[k] for k in ("jeito", "velocidade", "minimo_s")})
        else:
            i = {k: v for k, v in o.items() if k not in ("op", "motivo")} | {"id": f"i{n}", "ligado": True}
            i["faixa"] = {"texto.inserir": "texto", "efeito.inserir": "efeito", "midia.inserir": "midia"}[o["op"]]
            i.setdefault("tipo", i["faixa"])
            alvo = [i["id"]]
            if ligado:
                proj["itens"].append(i)
        proj["pedidos"].append({"n": n, "por": "sugestao", "estado": "aplicado" if ligado else "desfeito",
                                "ligado": ligado,
                                "ops": [o], "alvos": alvo})
    return ctx


def textos(ops):
    return [o["texto"] for o in ops if o["op"] == "texto.inserir"]


def conferir(ops, ctx):
    """Tudo o que vale para qualquer resposta."""
    assert medidor.seguranca({"tipo": "aplicado", "resumo": S.resumo(ops, ctx), "ops": ops}, ctx) == []
    mapa = S._Mapa(ctx["projeto"])
    assert len([o for o in ops if o["op"] != "pausas.definir"]) <= S.teto(mapa.total) <= S.TETO
    assert {o["op"] for o in ops} <= {"texto.inserir", "efeito.inserir", "midia.inserir", "pausas.definir"}
    com_tempo = [o for o in ops if "inicio" in o]
    postos = []
    for o in ops:
        assert o["por"] == "sugestao" and o["grupo"] and 0 < len(o["motivo"]) < 90
        assert not medidor.PALAVRA_FEIA.search(o["motivo"])
    for o in com_tempo:
        assert any(a <= o["inicio"] and o["fim"] <= b + 0.02 for a, b, _ in mapa.pedacos[o["video"]])
        pos = mapa.onde(o["video"], o["inicio"])
        assert min(pos) >= 3.0 and max(pos) <= mapa.total - 2.0
        assert all(abs(p - q) >= S.ENTRE_S - 0.02 for p in pos for q in postos), "ideias grudadas"
        postos += pos
        for i in ctx["projeto"]["itens"]:
            if i["video"] == o["video"] and i["fim"] - i["inicio"] <= S.LONGO_S:
                assert o["fim"] <= i["inicio"] or o["inicio"] >= i["fim"], "por cima do que já existe"
        if o["op"] == "texto.inserir":
            for a, b, _ in privacidade.trechos_sensiveis(ctx["falas"][o["video"]]["palavras"]):
                assert o["fim"] <= a or o["inicio"] >= b or o["inicio"] < a
    refs = [o["ref"] for o in com_tempo if o["op"] == "midia.inserir"]
    assert len(refs) == len(set(refs))
    assert len(textos(ops)) == len(set(textos(ops)))


# ------------------------------------------------------------------ cinco canais
@pytest.mark.parametrize("nome", CANAIS)
@pytest.mark.parametrize("cfg", [CFG, {}, None])
def test_canais_validos_e_repetiveis(nome, cfg):
    ctx = medidor.montar_ctx(CANAIS[nome])
    antes = copy.deepcopy(ctx["projeto"])
    ops = S.sugerir(ctx, cfg)
    assert ops and ops == S.sugerir(ctx, cfg) and ctx["projeto"] == antes
    conferir(ops, ctx)
    assert S.sugerir(aplicar(ctx, ops), cfg) == []


def test_motorista():
    t = textos(S.sugerir(medidor.montar_ctx(MOTORISTA), CFG))
    assert {"R$ 47", "R$ 340", "143 KM", "12 CORRIDAS"} <= set(t)
    assert not any("160" in x for x in t)


def test_receita_sem_brincadeira():
    ops = S.sugerir(medidor.montar_ctx(RECEITA), CFG)
    assert set(textos(ops)) == {"MENOS DE R$ 10", "40 MIN", "180 °C"}
    assert not any(o["op"] == "midia.inserir" for o in ops)


def test_jogos_pontos_nao_sao_dinheiro():
    ops = S.sugerir(medidor.montar_ctx(JOGOS), CFG)
    assert not any(re.search(r"R\$|KM|CORRIDA|\d", x) for x in textos(ops))
    assert any(o["op"] == "midia.inserir" for o in ops)


def test_vlog_luto_e_negacao():
    ops = S.sugerir(medidor.montar_ctx(VLOG), CFG)
    assert "R$ 23" in textos(ops)
    assert not any(115 < o["inicio"] < 240 for o in ops)          # "não consegui", "não acredito em", luto


def test_texto_de_motorista_so_no_canal_de_motorista():
    for canal in ("", "papo", "forno", "play", "dia", "apagado"):
        for base in [MOTORISTA, *CANAIS.values()]:
            ctx = medidor.montar_ctx({**base, "canal": canal})
            t = textos(S.sugerir(ctx, CFG))
            assert not any(re.search(r"KM|CORRIDAS|HORAS$", x) for x in t)
            if canal in ("", "papo", "forno", "apagado"):
                assert not {m for ms in S.MOLDES.values() for m in ms} & set(t)


def test_comentario_no_vlog_nao_repete():
    falas = [(30 + 70 * k, "Que mico.") for k in range(6)]
    t = textos(S.sugerir({**medidor.montar_ctx(_c("dia", 500, *falas)), "buscar_acervo": None}, CFG))
    assert 1 <= len(t) <= 2 and set(t) <= set(S.MOLDES["vergonha"]) and len(t) == len(set(t))


def test_podcast_90_minutos_poucas_linhas_espalhadas_e_rapido():
    ctx = podcast()
    n = len(ctx["falas"]["V1"]["palavras"])
    assert n > 14000
    r = random.Random(1)
    ctx["energia"] = {"V1": [r.gauss(-25, 3) for _ in range(90 * 60 * 20)]}
    t = time.perf_counter()
    ops = S.sugerir(ctx, CFG)
    gasto = time.perf_counter() - t
    assert gasto < 2.0, f"{gasto:.2f} s"
    conferir(ops, ctx)
    assert 20 <= len(ops) <= 31
    partes = [sum(k * 900 <= o["inicio"] < (k + 1) * 900 for o in ops if "inicio" in o) for k in range(6)]
    assert min(partes) >= 2, partes
    assert not any(o["op"] == "midia.inserir" for o in ops)
    assert S.sugerir(aplicar(ctx, ops), CFG) == []


# ------------------------------------------------------------------ respeito ao que a pessoa fez
def test_recusadas_nao_voltam():
    ctx = medidor.montar_ctx(MOTORISTA)
    ops = S.sugerir(ctx, CFG)
    depois = S.sugerir(aplicar(ctx, ops, ligado=False), CFG)
    for o in depois:
        assert not any(p.get("video") == o["video"]
                       and abs(p["inicio"] - o["inicio"]) < 3 for p in ops if "inicio" in p)
    assert not set(textos(ops)) & set(textos(depois))


def test_nao_poe_por_cima_mas_arroba_no_canto_nao_trava():
    item = {"id": "i1", "faixa": "texto", "tipo": "texto", "video": "V1", "inicio": 49.0, "fim": 53.0,
            "texto": "340 NO BOLSO"}
    ctx = medidor.montar_ctx({**MOTORISTA, "itens": [item]})
    ops = S.sugerir(ctx, CFG)
    conferir(ops, ctx)
    assert "R$ 340" not in textos(ops)
    canto = {"id": "i1", "faixa": "texto", "tipo": "texto", "video": "V1", "inicio": 0.0, "fim": 420.0,
             "texto": "@canal"}
    ops = S.sugerir(medidor.montar_ctx({**MOTORISTA, "itens": [canto]}), CFG)
    assert ops and not textos(ops)


def test_cortado_riscado_e_mudo():
    ctx = medidor.montar_ctx({**MOTORISTA, "cortado": [{"video": "V1", "inicio": 45.0, "fim": 60.0}],
                              "riscos": [{"id": "r1", "video": "V1", "inicio": 80.0, "fim": 82.0, "texto": "x",
                                          "ligado": True}],
                              "volumes": [{"id": "v1", "video": "V1", "inicio": 175.0, "fim": 190.0, "ganho_db": -60}]})
    ops = S.sugerir(ctx, CFG)
    conferir(ops, ctx)
    assert not {"R$ 340", "143 KM", "12 CORRIDAS"} & set(textos(ops))


def test_canal_apagado_ou_vazio_nao_herda_o_padrao():
    assert S.tipo_do_canal({"canal": ""}, CFG, {"tipo": "motorista"}) == ""
    assert S.tipo_do_canal({"canal": "sumiu"}, CFG) == ""
    assert S.tipo_do_canal({"canal": "corre"}, CFG) == "motorista"


# ------------------------------------------------------------------ pausas, voz, meme, números
def test_pausas_so_acelera_e_uma_vez():
    falas = [(4 * k + 1, "uma frase qualquer aqui") for k in range(40)]
    ctx = medidor.montar_ctx(_c("", 170, *falas))
    ops = S.sugerir(ctx, {})
    assert ops[0]["op"] == "pausas.definir" and ops[0]["jeito"] == "acelerar" and "39 pausas" in ops[0]["motivo"]
    assert S.sugerir(aplicar(ctx, ops[:1], ligado=False), {}) == []
    for jeito in ("acelerar", "cortar"):
        ctx["projeto"]["pausas"]["jeito"] = jeito
        assert S.sugerir(ctx, {}) == []


def test_silencio_comprido_e_cena_nao_pausa():
    falas = [(20 * k + 1, "agora mistura") for k in range(20)] + [(20 * k + 3, "bem devagar") for k in range(20)]
    assert S.sugerir(medidor.montar_ctx(_c("", 420, *falas)), {}) == []


def test_pico_de_voz_e_igual_ao_do_app():
    np = pytest.importorskip("numpy")
    from cortes_app import efeitos
    ctx = podcast(4)
    ws = ctx["falas"]["V1"]["palavras"]
    r = random.Random(5)
    db = np.array([r.gauss(-25, 2) for _ in range(4 * 60 * 20)])
    mapa = S._Mapa(ctx["projeto"])
    f = S._Fala(ws, math.inf, mapa, "V1")
    assert [(f.ws[i][0], p) for i, p in S._picos(f, db)] == efeitos.picos_de_voz(ws, db)
    db[:] = -30.0
    alvo = next(w for w in ws if 60 < w[0] < 62 and len(w[2]) > 4)
    db[int(alvo[0] * 20):int(alvo[0] * 20) + 6] = -18.0
    ops = S.sugerir({**ctx, "energia": {"V1": db}}, CFG)
    assert any(o["motivo"] == "falou mais alto" and abs(o["inicio"] + 0.1 - alvo[0]) < 0.8 for o in ops)


@pytest.mark.parametrize("energia", [{"V1": []}, {"V1": None}, {"V1": [float("nan")] * 9000}, {"V1": [-20.0] * 5},
                                     {"V1": "x"}, None])
def test_energia_ruim_nao_quebra(energia):
    ctx = medidor.montar_ctx(MOTORISTA)
    assert S.sugerir({**ctx, "energia": energia}, CFG) == S.sugerir(ctx, CFG)


def test_meme_so_o_que_ja_esta_no_pc():
    def quebrado(*a, **k):
        raise OSError("disco preso")
    vazio = medidor.montar_ctx({**JOGOS, "acervo": "vazio"})
    for ctx in (vazio, {**vazio, "buscar_acervo": None}, {**vazio, "buscar_acervo": quebrado}):
        ops = S.sugerir(ctx, CFG)
        assert ops and not any(o["op"] == "midia.inserir" for o in ops)


@pytest.mark.parametrize("fala,quer", [
    ("Paguei R$ 1.250,90 no conserto.", ["R$ 1.250,90"]), ("Deu mil e quinhentos reais.", ["R$ 1.500"]),
    ("Foram trinta reais e cinquenta.", ["R$ 30,50"]), ("Faturou dois milhões de reais.", ["R$ 2 milhões"]),
    ("Custa trezentos e poucos reais.", ["R$ 300+"]), ("Gorjeta de 8,50 reais.", ["R$ 8,50"]), ("Custa 8,50 reais.",
                                                                                                []),
    ("Foi cem conto.", ["R$ 100"]),
    ("De cada cem reais sobra pouco.", []), ("São 11:30 da manhã.", []), ("Chegou a 50% de tudo.", []),
    ("Nem por mil reais eu vou.", []), ("Em dois mil e vinte eu parei.", []), ("Ganhei 340 seguidores.", []),
    ("Meu cpf é 123.456.789-09 anota.", []), ("Liga onze nove zero zero zero zero um dois.", []),
])
def test_valores(fala, quer):
    ctx = medidor.montar_ctx(_c("", 60, (20, fala)))
    assert textos(S.sugerir(ctx, {})) == quer


def test_valores_batem_com_o_popup_do_app():
    pytest.importorskip("numpy")
    from cortes_app import efeitos
    for fala in ("Deu trezentos reais hoje.", "Foi 80 conto.", "Custou 1.200 reais."):
        ctx = medidor.montar_ctx(_c("", 60, (20, fala)))
        app = [x for _, x in efeitos.achar_dinheiro(ctx["falas"]["V1"]["palavras"])]
        assert [x.replace("R$ ", "") for x in textos(S.sugerir(ctx, {}))] == [x.replace("R$ ", "") for x in app]


def test_palavrao_nunca_vira_texto():
    falas = [(30, "Caralho, que merda."), (60, "Porra, que mico."), (64, "Oi."), (100, "Puta merda, errei.")]
    ctx = medidor.montar_ctx(_c("dia", 200, *falas))
    ops = S.sugerir(ctx, CFG)
    for o in ops:
        assert not re.search(r"caralh|merda|porra|puta", f"{o.get('texto')} {o['motivo']}", re.I)


# ------------------------------------------------------------------ sem fala, ouvindo, cancelar, resumo
def test_sem_fala_ouvindo_e_resumo():
    ctx = medidor.montar_ctx(_c("", 100))
    assert S.sugerir(ctx, {}) == [] and "não achei fala" in S.resumo([], ctx).lower()
    ctx = medidor.montar_ctx({**MOTORISTA, "ouvindo": {"V1": 60.0}})
    ops = S.sugerir(ctx, CFG)
    assert ops and all(o["fim"] < 62 for o in ops) and "ouvindo" in S.resumo(ops, ctx)
    ctx = medidor.montar_ctx(MOTORISTA)
    assert S.resumo([{}] * 7, ctx) == "Coloquei 7 ideias. Tire as que não gostar."
    assert S.resumo([{}], ctx) == "Coloquei 1 ideia. Tire se não gostar."
    assert "mais ideias" in S.resumo([], aplicar(ctx, S.sugerir(ctx, CFG)))
    for x in ({}, {"projeto": {}}, {"projeto": {"videos": []}, "falas": {}}):
        assert S.sugerir(x, {}) == [] and S.resumo([], x)


def test_cancelar():
    ctx = medidor.montar_ctx(MOTORISTA)
    assert S.sugerir({**ctx, "cancelar": lambda: True}, CFG) == []


def test_teto_cresce_devagar():
    vals = [S.teto(m * 60) for m in range(1, 200)]
    assert vals == sorted(vals) and [S.teto(m * 60) for m in (1, 5, 10, 30, 90, 180)] == [4, 9, 13, 22, 30, 30]


def test_propriedades_com_fala_sorteada():
    frases = ["Caraca!", "Não acredito.", "Deu 300 reais.", "Paguei oitenta conto.", "Que vergonha.", "Errei!",
              "Bati a meta!",
              "Rodei cem quilômetros.", "vamos seguindo por aqui", "Meu Deus do céu!", "É isso aí!",
              "Liga o forno em 200 graus."]
    for s in range(60):
        r = random.Random(s)
        vids = [{"id": f"V{k}", "nome": "v", "dur": round(r.uniform(20, 900), 1)} for k in (1, 2)]
        falas, cortado, itens = [], [], []
        for v in vids:
            t = 0.5
            while t < v["dur"] - 5:
                falas.append({"video": v["id"], "ini": round(t, 2), "texto": r.choice(frases)})
                t += r.uniform(2, 25)
            a = r.uniform(0, v["dur"] - 6)
            cortado.append({"video": v["id"], "inicio": round(a, 2), "fim": round(a + 5, 2)})
            b = r.uniform(0, v["dur"] - 6)
            itens.append({"id": f"i{v['id'][1]}", "faixa": "efeito", "tipo": r.choice(["zoom", "tremor"]),
                          "video": v["id"],
                          "inicio": round(b, 2), "fim": round(b + 2, 2)})
        ctx = medidor.montar_ctx({"canal": r.choice(["", "corre", "dia", "play", "papo"]), "videos": vids,
                                  "falas": falas,
                                  "cortado": cortado, "itens": itens})
        ops = S.sugerir(ctx, CFG)
        conferir(ops, ctx)
        assert S.sugerir(aplicar(ctx, ops), CFG) == [], s


def test_python_puro():
    """Nada de numpy, imagem ou programa externo ao importar e usar (vai rodar no celular)."""
    codigo = ("import sys\nfor m in ('numpy','cv2','PIL','psutil','anthropic'): sys.modules[m] = None\n"
              "from cortes_app.destaq import sugerir as S\n"
              "p = {'id':'x','canal':'','videos':[{'id':'V1','dur':60.0}],"
              "'trechos':[{'id':'t1','video':'V1','inicio':0,'fim':60}]}\n"
              "w = [[20.0,20.3,'deu',1],[20.4,20.7,'300',1],[20.8,21.1,'reais.',1]]\n"
              "o = S.sugerir({'projeto':p,'falas':{'V1':{'estado':'ok','palavras':w}}}, {})\n"
              "assert [x['texto'] for x in o] == ['R$ 300'], o\n")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=APP, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr


def test_passa_na_tabela_do_nucleo():
    """Toda ideia é aceita e aplicada pelo ops.py de verdade; com elas no projeto, pedir de novo não repete."""
    from cortes_app.destaq import ops as nucleo
    for c in CANAIS.values():
        ctx = medidor.montar_ctx(c)
        ops = S.sugerir(ctx, CFG)
        for o in ops:
            assert nucleo.validar(o, ctx["projeto"])[1] is None, o
        r = nucleo.executar(copy.deepcopy(ctx["projeto"]), ops, "sugestao")
        assert not r["recusadas"] and not r["avisos"]
        assert len(r["projeto"]["itens"]) == len([o for o in ops if o["op"] != "pausas.definir"])
        assert S.sugerir({**ctx, "projeto": r["projeto"]}, CFG) == []


# ------------------------------------------------------------------ assunto sério (crítico: 13 de 15 viravam piada)
SERIAS = """
O cara desceu do carro com um revólver na mão.
Um maluco me fechou e puxou uma arma.
Levaram meu carro ontem de madrugada.
Bateram na minha irmã dentro de casa.
O ex dela não aceita o fim e vive ameaçando.
Mataram um motorista aqui no bairro.
Acharam ele morto dentro do carro.
A gente ficou refém umas duas horas.
Meu primo levou três tiros.
Entraram na minha casa e levaram tudo.
O passageiro passou a mão em mim.
Ela foi abusada quando era criança.
Meu tio está na cadeia faz cinco anos.
A polícia levou meu filho algemado.
Recebi uma intimação da delegacia.
Descobri um nódulo no peito.
Minha esposa começou a quimioterapia.
Meu pai está na fila do transplante.
Meu coração parou por dois minutos.
Meu vô teve um derrame.
Ele não anda mais desde a queda.
Minha filha nasceu com um problema no coração.
Meu sobrinho está entubado.
Tive que chamar o SAMU para ela.
O médico não deu esperança.
Ela perdeu o bebê com cinco meses.
A gravidez dela é de risco.
O nenê está na incubadora.
Sofri um aborto ano passado.
Hoje faz um ano que ela se foi.
Meu melhor amigo tirou a própria vida.
Acabei de voltar do velório.
A gente enterrou minha avó no sábado.
Ele não resistiu aos ferimentos.
Mano, meu cachorrinho teve que ser sacrificado.
Meu pai me deixou quando eu tinha seis anos.
Um motoqueiro morreu na minha frente.
O caminhão passou por cima da moto.
O ônibus tombou com criança dentro.
Uma senhora foi atropelada na faixa.
O prédio desabou com gente dentro.
A enchente levou tudo que a gente tinha.
Minha casa pegou fogo.
Minha mulher pediu o divórcio.
Descobri que ela me traía.
Faz seis meses que não vejo meus filhos.
Perdi a guarda da minha filha.
Fui mandado embora sem justa causa.
A firma fechou e eu fiquei sem nada.
Estou desempregado desde março.
O banco vai tomar minha casa.
Estou afundado em dívida.
Tem um agiota atrás de mim.
Cheguei a passar fome com meus filhos.
Tomo remédio controlado para depressão.
Pensei em acabar com tudo.
Tive um ataque de pânico no volante.
Ele voltou a usar droga.
Me chamaram de macaco no aplicativo.
Xingaram minha religião na corrida.
Quebraram o vidro e me renderam no semáforo.
O padrasto dela fazia coisa horrível com a menina.
Encontraram uma ossada perto da represa.
Meu avô não reconhece mais ninguém.
Os rins dela pararam de funcionar.
O resultado deu maligno.
Ela está ligada nos aparelhos.
Meu filho engoliu uma pilha.
Meu braço nunca mais mexeu.
O carro caiu da ponte com a família.
Um menino foi arrastado pela correnteza.
Encostaram o cano na minha cabeça.
Minha mãe partiu em março.
Hoje eu fui levar flor no túmulo dele.
Nunca mais vou escutar a voz do meu pai.
Eu chorava todo dia no banheiro da firma.
Não consigo sair da cama faz semanas.
Ele bebe e quebra tudo dentro de casa.
Meu casamento acabou.
Ela foi embora com as crianças.
Cortaram a luz e a água lá de casa.
Me dispensaram na sexta sem pagar nada.
Estou com o aluguel atrasado quatro meses.
Riram do meu cabelo por causa da minha cor.
Falaram que gente do meu tipo não entra ali.
O juiz deu doze anos para ele.
O bebê nasceu sem respirar.
Tentei acabar com a minha vida duas vezes.
Meu irmão sumiu faz um mês.
Botaram fogo num morador de rua.
O passageiro me ameaçou com uma faca.
Tive um infarto mês passado.
Me separei da minha mulher.
Tô com crise de ansiedade.
Bati o carro e o cara se machucou feio.
Vi um corpo na pista.
""".strip().splitlines()
# parecem sérias e não são: a brincadeira continua valendo
INOCENTES = """
Eu morri de rir com ele.
Quase morri do coração nessa curva.
Esse calor está me matando.
O moleque roubou a cena.
Hoje eu quebrei a banca.
Esse preço é um assalto.
Fiquei preso no trânsito duas horas.
O celular morreu no meio da corrida.
Vou matar a saudade da praia.
Bateu uma fome absurda.
Bati o recorde de corridas.
Fui bater um papo com o porteiro.
Me bateu um sono depois do almoço.
Tive uma crise de riso no carro.
Chorei de rir com o passageiro.
Eu tiro o pão do forno agora.
Tiro uma foto com todo mundo.
Atropelei as palavras todas.
Isso foi tiro e queda.
Levei uma facada no bolso.
Estou devendo um vídeo para vocês.
Estou morto de cansaço.
Matei a charada na hora.
Assaltei a geladeira de noite.
Perdi o ônibus de novo.
Perdi a chave do carro.
Coloquei a senha errada três vezes.
Sou doente por futebol.
Assisti um filme de terror ontem.
A festa pegou fogo ontem.
Cheguei morto de fome em casa.
Minha mãe mandou um beijo para vocês.
Caí de bunda na frente da padaria.
Separei os ovos para a massa.
O cinto ficou preso na porta.
Entrei no banheiro errado do posto.
Chamei a professora de mãe.
Esse bolo é de morrer.
Meu irmão matou aula para ver o jogo.
Estou viciado em café.
""".strip().splitlines()


def enfeites(canal, *falas):
    """Tudo que não é zoom: meme, comentário, valor na tela."""
    ops = S.sugerir(medidor.montar_ctx(_c(canal, 120, *falas)), CFG)
    return [o.get("texto") or o.get("nome") for o in ops if o["op"] not in ("efeito.inserir", "pausas.definir")]


@pytest.mark.parametrize("canal", ["corre", "dia"])
def test_assunto_serio_nao_vira_piada_nem_valor(canal):
    errou = {}
    for f in SERIAS:
        r = enfeites(canal, (30, f), (36, "Meu Deus!"), (40, "Que ódio."), (48, "Deu ruim."), (56,
                                                                                               "Paguei 5000 reais."))
        r += enfeites(canal, (30, f), (36, "Passei vergonha."), (60, "Fim."))
        if [x for x in r if not (x == "R$ 5.000" and f.startswith("Eu chorava"))]:      # tristeza vale por 12 s
            errou[f] = r
    assert not errou


@pytest.mark.parametrize("canal", ["corre", "dia"])
def test_giria_inocente_continua_com_graca(canal):
    assert [f for f in INOCENTES if not enfeites(canal, (30, f), (35, "Que mico!"), (60, "Partiu."))] == []


def test_reacao_que_serve_para_desgraca_so_ganha_zoom():
    """A lista de assunto sério nunca é completa: "que ódio" sem sinal de graça por perto fica no zoom."""
    for f in ("Meu Deus!", "Que ódio.", "Deu ruim.", "Não acredito!", "Que vergonha."):
        ops = S.sugerir(medidor.montar_ctx(_c("dia", 120, (30, "Aí aconteceu aquilo."), (36, f), (60, "Fim."))), CFG)
        assert [o["op"] for o in ops] == ["efeito.inserir"], f
    assert enfeites("dia", (30, "Todo mundo rindo de mim."), (36, "Não acredito!"), (60, "Fim."))


def test_jogo_tiro_e_morte_sao_a_partida_mas_familia_nao():
    for f in ("Matei ele com um tiro.", "Ele morreu na ponte.", "Peguei a arma.", "Me mataram pelas costas."):
        assert enfeites("play", (30, f), (35, "Não acredito!"), (60, "Bora.")), f
    for f in ("Minha mãe morreu ontem.", "Meu pai tá internado.", "Descobri um câncer."):
        assert not enfeites("play", (30, f), (35, "Não acredito!"), (60, "Bora.")), f


@pytest.mark.parametrize("fala", [
    "O enterro do meu pai custou cinco mil reais.", "Minha mãe tá internada e o remédio custa 1200 reais.",
    "Tô devendo sete mil reais pro agiota.", "Roubaram 800 reais de mim no assalto.",
    "Minha conta é 45678 9 e tenho 3000 reais nela."])
def test_valor_em_assunto_serio_ou_pessoal_nao_vai_para_a_tela(fala):
    assert enfeites("corre", (30, fala)) == []


# ------------------------------------------------------------------ mistura (crítico: 9 de 11 eram "R$")
def test_motorista_nao_vira_so_valor():
    falas = [(20 + 25 * k, f"Paguei {60 + 7 * k} reais.") for k in range(16)]
    falas += [(445, "A meta é 400 reais."), (470, "Olha esse trânsito."), (495, "Rodei 143 quilômetros."),
              (520, "Paguei mico.")]
    falas += [(545, "Um café de doze reais."), (570, "Ganhei dez reais de gorjeta.")]
    ops = S.sugerir(medidor.montar_ctx(_c("corre", 620, *falas)), CFG)
    grana = [x for x in textos(ops) if x.startswith("R$")]
    assert {"R$ 400", "R$ 10"} <= set(grana) and "R$ 12" not in grana
    assert len(grana) <= math.ceil(S.teto(620) * 0.3) and len(grana) <= len(ops) - len(grana) + 1
    assert any(o["motivo"] == "mandou olhar" for o in ops)
