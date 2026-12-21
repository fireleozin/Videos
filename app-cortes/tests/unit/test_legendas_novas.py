"""Estilos novos da legenda (14/12): geram o .ass sem erro, respeitam largura, área dos botões e o padrão do canal."""
import copy
import re

import pytest

from cortes_app import config
from cortes_app import legendas as L

pytestmark = pytest.mark.rapido

FALA = [(.2, .45, "Hoje", 0), (.45, .6, "eu", 0), (.6, .9, "fiz", 0), (.9, 1.1, "R$", 0), (1.1, 1.45, "340", 0),
        (1.45, 1.6, "em", 0), (1.6, 1.85, "11", 0), (1.85, 2.3, "horas.", 0),
        (3.0, 3.22, "Ela", 1), (3.22, 3.6, "jurou", 1), (3.6, 3.75, "que", 1), (3.75, 3.9, "eu", 1),
        (3.9, 4.1, "era", 1), (4.1, 4.2, "o", 1), (4.2, 4.65, "ex", 1), (4.65, 5.1, "dela.", 1),
        (5.6, 5.9, "Quanto", 2), (5.9, 6.1, "você", 2), (6.1, 6.3, "tira", 2), (6.3, 6.5, "num", 2),
        (6.5, 6.7, "dia", 2), (6.7, 7.0, "bom?", 2), (7.3, 7.6, "Trezentos", 3), (7.6, 7.9, "reais", 3),
        (7.9, 8.2, "limpo.", 3), (8.4, 8.9, "Inacreditavelmente!", 3), (9.0, 9.4, "•••", 3)]


def _ass(tmp_path, estilo, **kw):
    ap = copy.deepcopy(config.APARENCIA)
    ap["titulo"]["mostrar"] = False
    ap["legenda"]["estilo"] = estilo
    ap["legenda"]["emoji"] = True
    emo = []
    cam = tmp_path / f"{estilo}.ass"
    L.gerar_ass(FALA, 16.0, "", ap, "rosto", {}, str(cam), outras_vozes=[(5.5, 7.1)], emojis_legenda=emo, **kw)
    return cam.read_text(encoding="utf-8"), emo


def test_lista_de_estilos():
    assert set(L.ESTILOS_NOVOS) <= set(config.ESTILOS_LEGENDA)
    assert {"padrao", "caixa", "karaoke", "pulo", "enfase"} <= set(config.ESTILOS_LEGENDA)


@pytest.mark.parametrize("estilo", L.ESTILOS_NOVOS)
def test_estilo_novo_gera_legenda(tmp_path, estilo):
    txt, emo = _ass(tmp_path, estilo)
    eventos = [l for l in txt.splitlines() if l.startswith("Dialogue:") and ",Nova," in l]
    assert eventos, "o estilo novo caiu na legenda de sempre"
    fonte = L._NOVOS[estilo][0]
    assert any(f"\\fn{fonte}" in l for l in eventos)
    assert "•••" in txt                                    # dado oculto continua aparecendo como •••
    for l in eventos:                                      # nada abaixo de y=1440 (botões e descrição)
        for y in re.findall(r"\\pos\(\d+,(\d+)\)", l):
            assert int(y) <= L.Y_MAX_LEGENDA
    for e in emo:
        assert e["t"] >= 2.5 and 60 <= e["x"] - e["lado"] / 2 and e["x"] + e["lado"] / 2 <= 900


@pytest.mark.parametrize("estilo", [e for e in L.ESTILOS_NOVOS if e not in ("empilhado", "conversa")])
def test_bloco_cabe_na_largura(estilo):
    est = L._Est(estilo, 1080, 1920, 1.0, "FFFFFF", "#FFE14D")
    pal = L._palavras_prontas([(i * 0.3, i * 0.3 + 0.28, w, 0) for i, w in
                               enumerate("Inconstitucionalissimamente o motorista falou quilômetros".split())], {})
    L._marcar_enfase(pal)
    for w in pal:
        w["duvidosa"] = False
    L._marcar_chave(pal)
    for bl in L._blocos_novos(pal, est, 3):
        tam = L._tam_bloco(est, bl)
        linhas = L._quebra_2(est, bl, tam) if est.linhas == 2 else [bl]
        assert max(est.largura(l, tam) for l in linhas) <= est.larg_max + 2


def test_medida_usa_win_ascent():
    # Poppins: usWin (1,76 em) bem maior que o hhea (1,40): a medida segue o libass
    assert abs(L._razao_win("Poppins-ExtraBold.ttf") - 1.762) < 0.01
    assert abs(L._razao_win_bruta(config.FONTES / "Bangers-Regular.ttf") - L._razao_win("Bangers-Regular.ttf")) < 1e-6
    # Inter continua com a conta de sempre
    f = L._fonte_pil(88)
    assert f.size == round(88 * 1000 / sum(L.ImageFont.truetype(str(config.FONTES / "Inter-Black.otf"), 1000).getmetrics()))


def test_palavra_chave_humor_e_numero():
    pal = L._palavras_prontas([(i * 0.3, i * 0.3 + 0.28, w, 0) for i, w in
                               enumerate("ela jurou que eu era o ex dela".split())], {})
    L._marcar_enfase(pal)
    L._marcar_chave(pal)
    assert [w["w"] for w in pal if w["chave"]] == ["EX"]
    pal = L._palavras_prontas([(i * 0.3, i * 0.3 + 0.28, w, 0) for i, w in
                               enumerate("fiz 143 km hoje".split())], {})
    L._marcar_enfase(pal)
    L._marcar_chave(pal)
    assert [w["w"] for w in pal if w["chave"]] == ["143", "KM"]


def test_conversa_no_maximo_dois_baloes(tmp_path):
    txt, _ = _ass(tmp_path, "conversa")
    caixas = []
    for l in txt.splitlines():
        m = re.match(r"Dialogue: 0,([\d:.]+),([\d:.]+),Nova,.*\\p1", l)
        if m:
            t = [sum(float(x) * k for x, k in zip(v.split(":"), (3600, 60, 1))) for v in m.groups()]
            caixas.append(t)
    assert caixas
    for a, _b in caixas:
        assert sum(1 for x, y in caixas if x <= a + 0.001 < y) <= 2


def test_padrao_por_canal():
    from cortes_app import canais
    m = {"canais": [{"id": "danilo"}, {"id": "outro"}]}
    canais.migrar(m)                # 1.7.2: o "branca" do Danilo está gravado no canal dele (PC antigo migrado)
    assert config.aparencia(dict(m, canal_atual="danilo"))["legenda"]["estilo"] == "branca"     # 15/12
    assert config.aparencia(dict(m, canal_atual="outro"))["legenda"]["estilo"] == "padrao"
    assert config.aparencia({"canal_atual": "danilo"})["legenda"]["estilo"] == "padrao"       # nada pelo id
    assert config.aparencia(dict(m, canal_atual="danilo", aparencia={"legenda": {"estilo": "neon"}}))["legenda"][
        "estilo"] == "neon"
    assert config.aparencia(dict(m, canal_atual="danilo", aparencia={"legenda": {"estilo": "xyz"}}))["legenda"][
        "estilo"] == "branca"


def _fala(frase, passo=0.3):
    return [(i * passo, i * passo + passo - 0.05, w, 0) for i, w in enumerate(frase.split())]


def test_numero_por_extenso_vira_algarismo():
    pal = L._palavras_prontas(_fala("chegamos mil e oito e sessenta e nove reais hoje"), {})
    ws = [w["w"] for w in pal]
    assert ws == ["CHEGAMOS", "1.008,69", "REAIS", "HOJE"]
    n = pal[1]
    assert n["t"] == 0.3 and abs(n["fim"] - 2.35) < 1e-6        # do início de "mil" ao fim de "nove"
    assert n["dinheiro"] and pal[2]["dinheiro"] and not pal[0]["dinheiro"]
    # com o valor por extenso e "R$" grudado pelo Whisper
    assert [w["w"] for w in L._palavras_prontas(_fala("fiz R$340 hoje"), {})][1] == "R$ 340"
    assert [w["w"] for w in L._palavras_prontas([(0, .2, "R", 0), (.2, .5, "$8", 0), (.5, .6, ",00", 0)], {})] \
        == ["R$ 8,00"]
    # hora não é dinheiro, mesmo com "reais" logo antes
    pal = L._palavras_prontas(_fala("trezentos e quarenta reais em onze horas"), {})
    assert [w["w"] for w in pal][:3] == ["340", "REAIS", "EM"] and pal[4]["w"] == "HORAS"
    assert pal[3]["w"] in ("11", "ONZE") and not pal[3]["dinheiro"]
    # o .srt também sai com algarismos
    assert any("1.008,69" in w["raw"] for w in L._palavras_prontas(_fala("deu mil e oito e sessenta e nove reais"), {}))


@pytest.mark.parametrize("estilo", ["enfase", "explosao", "revelar", "marca_texto", "empilhado", "uma_palavra",
                                    "editorial"])
def test_valor_em_reais_fica_verde(tmp_path, estilo):
    ap = copy.deepcopy(config.APARENCIA)
    ap["titulo"]["mostrar"] = False
    ap["legenda"]["estilo"] = estilo
    cam = tmp_path / "v.ass"
    L.gerar_ass(_fala("hoje eu fiz trezentos e quarenta reais"), 6.0, "", ap, "rosto", {}, str(cam))
    txt = cam.read_text(encoding="utf-8")
    assert "340" in txt and "trezentos" not in txt.lower()
    assert L._cor_tag(L.COR_VERDE) in txt


def test_selo_46():
    assert L.SELO_TAM == 46


def test_hora_nunca_vira_dinheiro():
    for frase in ("ganhei trezentos reais e saí onze e meia", "ganhei trezentos reais e voltei às onze da noite",
                  "faturei duzentos e às onze horas parei"):
        ws = [w["w"] for w in L._palavras_prontas(_fala(frase), {})]
        assert ("11" in ws or "ONZE" in ws) and not any(w.startswith("R$ 11") for w in ws)


def test_gancho_nunca_separa_moeda_e_valor():
    linhas, _ = L._linhas_cabendo("A META ERA R$ 500. DOBREI?", 150, 928.8, "Anton-Regular.ttf", 2, 70)
    assert not any(l.endswith("R$") for l in linhas) and any("R$ 500." in l for l in linhas)
    for l in L._quebrar_titulo("HOJE EU FIZ 143 KM E GANHEI R$ 340 LIMPO NA RUA", 72, 520):
        assert not l.endswith(("R$", "143", "340"))


def test_gancho_sai_de_cima_dos_olhos(tmp_path):
    # close da GoPro: olhos na altura do gancho (y ~ 20%), rosto ocupando o terço de cima
    rostos = [(t / 10, [(0.5, 0.26, 0.16)]) for t in range(0, 50, 2)]
    ap = copy.deepcopy(config.APARENCIA)
    ap["titulo"]["estilo"] = "palavra_destaque"
    cam = tmp_path / "g.ass"
    L.gerar_ass(FALA, 16.0, "A meta era R$ 500. Dobrei?", ap, "rosto", {}, str(cam), rostos_tempo=rostos)
    zona = L.zonas_rosto([(0.5, 0.26, 0.16)], 1080, 1920)[0]
    ys = [int(y) for l in cam.read_text(encoding="utf-8").splitlines() if l.startswith("Dialogue: 5,")
          for y in re.findall(r"\\pos\(\d+,(\d+)\)", l)]
    assert ys and all(y > zona[3] for y in ys)                  # abaixo da boca
    # sem rosto no caminho, o gancho fica no lugar de sempre (19%)
    L.gerar_ass(FALA, 16.0, "A meta era R$ 500. Dobrei?", ap, "rosto", {}, str(cam),
                rostos_tempo=[(t / 10, [(0.5, 0.55, 0.08)]) for t in range(0, 50, 2)])
    ys = [int(y) for l in cam.read_text(encoding="utf-8").splitlines() if l.startswith("Dialogue: 5,")
          for y in re.findall(r"\\pos\(\d+,(\d+)\)", l)]
    assert ys and max(ys) < 0.32 * 1920


def test_palavra_duvidosa_some_giria_fica():
    # 1.7.2: o canal do Danilo com o que a migração grava nele (antes este teste só passava porque outro teste
    # importava o pacote do Danilo e deixava o canal dentro do config.PADRAO da memória)
    from cortes_app import canais
    cfg = dict(config.PADRAO, canal="danilo", canais=[{"id": "danilo", "nome": "Danilo", "tipo": "motorista"}],
               hotwords=dict(canais.LEGADO["hotwords"]), jeito_de_falar=dict(canais.LEGADO["jeito_de_falar"]),
               temas=dict(canais.LEGADO["temas"]))
    for palavra, prob in (("ruchada", 0.79), ("Moiado", 0.56), ("binele", 0.35)):
        assert L.palavra_duvidosa((0, 1, palavra, prob), cfg), palavra
    for palavra, prob in (("milão", 0.71), ("parça.", 0.93), ("voltita", 0.91), ("Comfort", 0.39),
                          ("mangotes", 0.71), ("trezentos", 0.2), ("340", 0.1), ("eu", 0.2), ("dinheiro", 0.3)):
        assert not L.palavra_duvidosa((0, 1, palavra, prob), cfg), palavra
    assert not L.palavra_duvidosa((0, 1, "ruchada"), cfg)       # sem probabilidade: fica


@pytest.mark.parametrize("com_wordfreq", [True, False])
def test_duvidosa_nunca_esconde_giria_do_canal_nem_palavrao(monkeypatch, com_wordfreq):
    if not com_wordfreq:              # simula a instalação sem o wordfreq
        monkeypatch.setattr(L, "_frequencia_pt", lambda palavra: None)
    cfg = dict(config.PADRAO, canal="danilo", hotwords={"danilo": "Comfort, roletar"},
               jeito_de_falar={"danilo": "molhado = moiado\nrodar = rodá"})
    for palavra, prob in (("roletar", 0.6), ("Roletar!", 0.2), ("moiado", 0.3), ("Moiado.", 0.56),
                          ("caralho", 0.2), ("Porra!", 0.1), ("merda", 0.3), ("c*ralho", 0.2)):
        assert not L.palavra_duvidosa((0, 1, palavra, prob), cfg), (palavra, com_wordfreq)
    # hotwords em lista também valem
    cfg_lista = dict(cfg, hotwords={"danilo": ["Comfort", "roletar"]})
    assert not L.palavra_duvidosa((0, 1, "roletar", 0.2), cfg_lista)
    # palavra inventada pelo Whisper com probabilidade bem baixa some com e sem o wordfreq
    assert L.palavra_duvidosa((0, 1, "condilhada", 0.2), cfg)


GANCHOS = ["atual", "palavra_destaque", "fita", "pergunta", "contorno_gigante", "noticia"]


def _eventos(txt, camada_ou_estilo):
    return [l for l in txt.splitlines() if l.startswith("Dialogue:") and camada_ou_estilo in l]


@pytest.mark.parametrize("estilo", GANCHOS)
def test_gancho_em_cima_quando_cabe_e_nunca_nos_olhos(tmp_path, estilo):
    """Regra 1.4.0 (crítico visual): só a faixa olhos-boca é protegida; em cima se couber, sempre em 100%."""
    ap = copy.deepcopy(config.APARENCIA)
    ap["titulo"]["estilo"] = estilo
    ap["legenda"]["estilo"] = "padrao"
    cam = tmp_path / "g.ass"
    titulo = "A meta era R$ 500. Dobrei?"
    # 1) olhos a ~37% (cabe em cima, mesmo cobrindo a testa): o gancho fica em cima e a legenda aparece
    rostos = [(t / 10, [(0.5, 0.45, 0.16)]) for t in range(0, 60, 2)]
    L.gerar_ass(FALA, 16.0, titulo, ap, "rosto", {}, str(cam), rostos_tempo=rostos)
    alto = cam.read_text(encoding="utf-8")
    L.gerar_ass(FALA, 16.0, titulo, ap, "rosto", {}, str(cam))
    sem_rosto = cam.read_text(encoding="utf-8")
    assert re.findall(r"\\fs(\d+)", alto)[:3] == re.findall(r"\\fs(\d+)", sem_rosto)[:3]     # letra de 100%
    sobrancelha = (0.45 - L.GANCHO_SOBRANCELHA * 0.16) * 1920
    abaixo_olhos = (0.45 + L.OLHOS_LINHA * 0.16) * 1920
    ys = [int(y) for l in _eventos(alto, ",Tit,") + _eventos(alto, ",A,") + _eventos(alto, ",B,")
          for y in re.findall(r"\\pos\(\d+,(\d+)\)", l)]
    em_cima = all(y < sobrancelha for y in ys)
    assert em_cima or all(y > abaixo_olhos for y in ys)              # nunca na faixa sobrancelha-olhos
    if em_cima:
        assert any(l.split(",")[1] < "0:00:03" for l in _eventos(alto, ",Leg,"))    # legenda junto com o gancho
    # 2) close: olhos a ~22% (não cabe em cima): o gancho desce para baixo da boca e a legenda some enquanto ele está
    rostos = [(t / 10, [(0.5, 0.26, 0.16)]) for t in range(0, 60, 2)]
    L.gerar_ass(FALA, 16.0, titulo, ap, "rosto", {}, str(cam), rostos_tempo=rostos)
    txt = cam.read_text(encoding="utf-8")
    boca = (0.26 + L.BOCA_ABAIXO * 0.16) * 1920
    gancho = _eventos(txt, ",Tit,") + _eventos(txt, ",A,") + _eventos(txt, ",B,") + _eventos(txt, ",Caixa,")
    fim_gancho = max(l.split(",")[2] for l in gancho)
    assert all(int(y) > boca - 2 for l in gancho for y in re.findall(r"\\pos\(\d+,(\d+)\)", l))
    assert re.findall(r"\\fs(\d+)", txt)[:3] == re.findall(r"\\fs(\d+)", sem_rosto)[:3]
    assert all(l.split(",")[1] >= fim_gancho for l in _eventos(txt, ",Leg,"))


def test_legenda_sai_do_rosto_que_passa_no_meio_do_plano():
    pal = L._palavras_prontas(_fala("ai a gente vai rodar a noite toda hoje mano"), {})
    L._marcar_enfase(pal)
    for w in pal:
        w["duvidosa"] = False
    blocos = L._blocos(pal)
    ys = [1305] * len(blocos)
    t_meio = blocos[1][0]["t"]
    # o rosto desce até a altura da legenda só durante o 2º bloco (chicote), e enche a tela no 3º
    rostos = [(t / 10, [(0.5, 0.30, 0.12)]) for t in range(0, 40)]
    rostos = [(t, [(0.5, 0.66, 0.10)]) if t_meio + 0.1 <= t <= t_meio + 0.3 else (t, l) for t, l in rostos]
    t3 = blocos[2][0]["t"]
    rostos = [(t, [(0.5, 0.50, 0.60)]) if t3 + 0.2 <= t <= blocos[2][-1]["fim"] - 0.05 else (t, l) for t, l in rostos]
    f = L._fonte_pil(88)
    out = L._y_por_tempo(blocos, ys, rostos, 1080, 1920, 1305, 55, lambda bl: L._largura(f, "X" * 8), 1385, [])
    assert out[0] == 1305
    z0, z1 = L._faixa_rosto((0.5, 0.66, 0.10), 1920, L.TESTA_ACIMA, L.BOCA_ABAIXO)
    assert out[1] is not None and (out[1] + 55 <= z0 or out[1] - 55 >= z1)
    assert out[2] is None                                    # rosto enchendo a tela: o bloco some
    # sem rosto nenhum nas amostras (estrada): altura padrão, mesmo que o plano tenha mandado a legenda para cima
    vazio = [(t / 10, []) for t in range(0, 40)]
    assert L._y_por_tempo(blocos, [400] * len(blocos), vazio, 1080, 1920, 1305, 55, lambda bl: 300, 1385, []) \
        == [1305] * len(blocos)


def test_numero_e_unidade_no_mesmo_bloco():
    pal = L._palavras_prontas(_fala("fiquei parado uns dez minutos esperando"), {})
    L._marcar_enfase(pal)
    juntos = [[w["w"] for w in bl] for bl in L._blocos(pal, max_pal=2)]
    assert any("MINUTOS" in b and ("10" in b or "DEZ" in b) for b in juntos), juntos


def test_revelar_ancorado_na_linha_de_cima_e_centrado(tmp_path):
    txt, _ = _ass(tmp_path, "revelar")
    eventos = _eventos(txt, ",Nova,")
    tops = {re.search(r"\\pos\(\d+,(\d+)\)", l).group(1) for l in eventos}
    assert all("\\an8" in l for l in eventos) and len(tops) <= 2   # topo fixo (no máximo 1 desvio de rosto)
    # só o que já foi dito aparece (nada de palavra invisível guardando lugar)
    assert not any("\\alpha&HFF&\\blur0}" in l for l in eventos)


def test_caixa_de_frase_sem_maiuscula_no_meio():
    pal = L._palavras_prontas(_fala("Hoje Eu fui pra Sorocaba. Mano Eu tô cansado, PIX caiu"), {})
    L._caixa_de_frase(pal)
    assert " ".join(w["frase"] for w in pal) == "Hoje eu fui pra Sorocaba. Mano eu tô cansado, PIX caiu"


def test_selos_e_amarelo_consistentes(tmp_path):
    assert L.COR_GANCHO.upper() == "#FFE14D" == config.APARENCIA["legenda"]["cor_destaque"].upper()
    ev = L._selos([(5.0, "16:57 · DOBRAR A META")], "DIA 12 · META 30K", 4.0, 1080, 1920, 30.0, [], [])
    fs = set(re.findall(r"\\fs(\d+)", " ".join(ev)))
    xs = {re.search(r"\\pos\((\d+),", l).group(1) for l in ev if "\\an7" in l}
    assert fs == {str(L.SELO_TAM)} and len(xs) == 1           # mesmo tamanho e mesmo alinhamento (à esquerda)


def _cobertura(txt, palavras, fim):
    def seg(ts):
        h, m, s_ = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s_)

    def uniao(iv):
        out = []
        for a, b in sorted(iv):
            if out and a <= out[-1][1]:
                out[-1][1] = max(out[-1][1], b)
            else:
                out.append([a, b])
        return out
    cap = uniao([[seg(l.split(",")[1]), seg(l.split(",")[2])] for l in txt.splitlines()
                 if l.startswith("Dialogue:") and re.search(r",(Leg|Kar|Nova),", l)])
    fala = uniao([[a, min(b, fim)] for a, b, *_ in palavras if a < fim])
    dentro = sum(max(0.0, min(b, d) - max(a, c)) for a, b in fala for c, d in cap)
    return dentro / sum(b - a for a, b in fala)


FRASES_CLOSE = ("hoje eu acordei cedo e fui direto pra rua rodar o dia inteiro na chuva mano "
                "a meta era fazer trezentos reais e eu fiz trezentos e quarenta em onze horas "
                "o carro aguentou firme e a passageira do fim da tarde foi a melhor do dia "
                "agora é descansar e amanhã tem mais").split()


@pytest.mark.parametrize("estilo", config.ESTILOS_LEGENDA)
def test_close_legenda_quase_sempre_na_tela(tmp_path, estilo):
    """Guarda (crítico visual, rodada 2): num close da GoPro com o rosto mexendo, a legenda aparece em >= 85% do tempo
    de fala, em todos os 14 estilos (desviar do rosto nunca vira "sumir")."""
    import math
    fala = [(i * 0.32, i * 0.32 + 0.28, w, i // 16) for i, w in enumerate(FRASES_CLOSE)]
    fim = fala[-1][1] + 1.0
    rostos = [(t / 5, [(0.5 + 0.05 * math.sin(t / 7), 0.40 + 0.04 * math.sin(t / 4), 0.22)])
              for t in range(0, int(fim * 5) + 1)]
    ap = copy.deepcopy(config.APARENCIA)
    ap["titulo"]["mostrar"] = False
    ap["legenda"]["estilo"] = estilo
    cam = tmp_path / "c.ass"
    L.gerar_ass(fala, fim, "", ap, "rosto", {}, str(cam), rostos_tempo=rostos)
    assert _cobertura(cam.read_text(encoding="utf-8"), fala, fim - 0.15) >= 0.85
