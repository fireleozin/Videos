"""Narração gravada à parte e tipo do vídeo (1.4.1, N1/N2), sem FFmpeg: âncoras automáticas, planos (montado,
bruto, híbrido), cenas sem fala do vlog, sugestão do tipo, opções do lote e o link do Google Drive."""
import pytest

from cortes_app import drive, narracao


def pal(ini, fim, txt):
    ws = txt.split()
    d = (fim - ini) / len(ws)
    return [[round(ini + k * d, 2), round(ini + k * d + d * 0.9, 2), w, 0.9] for k, w in enumerate(ws)]


# ---------------------------------------------------------------- âncoras
def test_ancoras_acham_a_mesma_fala_com_atraso():
    video = pal(20, 22, "será que vai chover hein") + pal(60, 62, "rodamos 86km hoje") + pal(80, 82, "faturamos R$270 mano")
    narr = (pal(1, 10, "olha nós aí acordando cedo pra caramba hoje de novo")
            + pal(26, 30, "e aí será que ia chover ou não chover eu pensei que ia chover")
            + pal(66, 69, "nosso dia aí 86km soldado em cinco horas")
            + pal(87, 90, "fizemos 270 em treze viagens"))
    anc = narracao.ancoras_automaticas(video, narr, "montado", 100, 100)
    pares = [(round(a["n"]), round(a["v"])) for a in anc]
    assert any(abs(n - 26.5) <= 1.5 and abs(v - 20.5) <= 1.5 for n, v in pares), pares    # será/chover
    assert any(abs(v - 60.7) <= 1 and abs(n - 66.9) <= 1 for n, v in pares), pares        # 86km
    assert any(abs(v - 81) <= 1.2 and abs(n - 87.7) <= 1.2 for n, v in pares), pares      # 270
    # a mesma palavra repetida na narração ("chover" 3x): fica a ocorrência com o atraso das vizinhas
    for a in anc:
        assert 4.0 <= a["n"] - a["v"] <= 8.5


def test_ancoras_sem_fala_no_video_ou_so_palavra_comum():
    assert narracao.ancoras_automaticas([], pal(0, 5, "bom dia rapaziada"), "montado", 60, 60) == []
    # só palavras vazias ("e", "que", "aí", "vamos") nunca viram âncora
    assert narracao.ancoras_automaticas(pal(10, 12, "e que aí vamos"), pal(11, 13, "e que aí vamos"), "montado", 60, 60) == []


def test_ancora_que_destoa_sai():
    video = pal(10, 11, "chuteirinha nike") + pal(30, 31, "mercedes estacionamento") + pal(50, 51, "brincão vendido")
    narr = pal(15, 16, "chuteirinha nike") + pal(35, 36, "mercedes estacionamento") + pal(52, 53, "brincão vendido")
    anc = narracao.ancoras_automaticas(video, narr, "montado", 70, 70)
    assert len(anc) == 3
    # o atraso pula de 5 para 2 s em 20 s: plausível (fala cortada na edição), fica
    longe = pal(15, 16, "chuteirinha nike") + pal(35, 36, "mercedes estacionamento") + pal(31, 32, "brincão vendido")
    anc2 = narracao.ancoras_automaticas(video, longe, "montado", 70, 70)
    assert all(a["n"] > 14 for a in anc2) and len(anc2) <= 2     # o "brincão" fora de ordem não entra


# ---------------------------------------------------------------- montado
def _contiguo(p):
    segs = p["segmentos"]
    for a, b in zip(segs, segs[1:]):
        assert abs(a["o_fim"] - b["o_ini"]) < 0.01, (a, b)


def test_montado_velocidade_limitada_e_nada_cortado():
    p = narracao.plano_montado(100.0, 108.0, [(30.0, 25.0), (70.0, 60.0)], 0.0)
    _contiguo(p)
    assert all(narracao.VEL_MIN - 1e-6 <= s["fator"] <= narracao.VEL_MAX + 1e-6 for s in p["segmentos"])
    assert p["segmentos"][0]["v_ini"] == 0 and p["segmentos"][-1]["v_fim"] == 100.0   # o vídeo inteiro entra
    for s in p["segmentos"]:
        assert s["fala"] is False
    # cada âncora cai perto do lugar (dentro do limite de velocidade dá para acertar)
    assert all(abs(e) < 0.6 for e in p["erros_ancoras"]), p["erros_ancoras"]


def test_montado_sem_ancora_alinha_do_comeco_e_deslocamento():
    p = narracao.plano_montado(60.0, 50.0, [], 0.0)
    assert len(p["segmentos"]) == 1 and p["segmentos"][0]["fator"] == 1.0
    p2 = narracao.plano_montado(60.0, 50.0, [], 2.5)
    assert p2["pecas"][0]["o_ini"] == 2.5          # narração começa 2,5 s depois
    p3 = narracao.plano_montado(60.0, 70.0, [], 0.0)   # narração mais longa: o vídeo desacelera (até 1,25x)
    assert 1.0 < p3["segmentos"][0]["fator"] <= narracao.VEL_MAX
    p4 = narracao.plano_montado(30.0, 70.0, [], 0.0)   # muito mais longa: avisa e corta o fim da narração
    assert p4["avisos"] and p4["pecas"][0]["n_fim"] <= p4["duracao"] + 0.01


# ---------------------------------------------------------------- bruto
def test_bruto_sem_buraco_e_so_imagem_boa():
    frs = narracao.frases(pal(1, 4, "bom dia rapaziada") + pal(5, 9, "hoje vamos rodar bastante na rua")
                          + pal(10, 14, "chegamos na mercedes agora mesmo") + pal(15.5, 19, "e fechamos o dia bem"))
    bons = [(0, 40), (55, 120), (130, 300)]          # 40-55 e 120-130: escuro/parado
    p = narracao.plano_bruto(300.0, bons, frs, [(10.0, 140.0)], 19.0)
    _contiguo(p)
    assert abs(p["duracao"] - (19.0 + 0.8 - 0.7)) < 0.3            # cobre a narração inteira
    for s in p["segmentos"]:
        assert any(a - 0.01 <= s["v_ini"] and s["v_fim"] <= b + 0.01 for a, b in bons), s
    # a frase da âncora (10 s na narração) usa a gravação perto de 140 s
    seg_10 = next(s for s in p["segmentos"] if s["o_ini"] <= 10 - 0.7 + 0.01 < s["o_fim"] + 0.01)
    assert 120 <= seg_10["v_ini"] <= 160
    # ordem da gravação acompanha a narração
    assert [s["v_ini"] for s in p["segmentos"]] == sorted(s["v_ini"] for s in p["segmentos"])


def test_bruto_gravacao_curta_nao_congela():
    frs = narracao.frases(pal(0.5, 20, "uma frase bem longa " * 8))
    p = narracao.plano_bruto(12.0, [(0, 12)], frs, [], 20.0)
    _contiguo(p)
    assert p["duracao"] >= 20.0 - 0.6
    assert all(s["v_fim"] - s["v_ini"] > 0 for s in p["segmentos"])


# ---------------------------------------------------------------- híbrido
def _sem_narracao_na_fala(p):
    for pc in p["pecas"]:
        a, b = pc["o_ini"], pc["o_ini"] + pc["n_fim"] - pc["n_ini"]
        for x, y in p["fala_camera"]:
            assert b <= x + 0.01 or a >= y - 0.01, (pc, (x, y))
        assert b <= p["duracao"] + 0.01


def test_hibrido_fala_da_camera_nunca_fica_embaixo_da_narracao():
    video = pal(5, 10, "olha só que dia bom hoje rapaziada") + pal(25, 30, "faturamos trezentos reais na mamãe uber")
    narr = pal(0.5, 3, "acordamos cedo hoje") + pal(4, 8, "pegamos o carro e saímos") + pal(9, 12, "voltamos para casa no fim")
    p = narracao.plano_hibrido(60.0, [(0, 60)], video, narracao.frases(narr), [], 12.0)
    _contiguo(p)
    _sem_narracao_na_fala(p)
    assert len(p["fala_camera"]) == 2
    for s in p["segmentos"]:
        if s["fala"]:
            assert s["fator"] == 1.0
    assert not p["avisos"]


def test_hibrido_avisa_quando_nao_cabe_e_esticar_ajuda():
    video = pal(2, 10, "fala bastante na câmera sem parar um minuto") + pal(13, 25, "continua falando muito aqui também mano")
    narr = pal(0.5, 3.2, "narração um dois três")
    frs = narracao.frases(narr)
    p = narracao.plano_hibrido(26.0, [(0, 26)], video, frs, [], 3.2)
    assert p["avisos"] and "não couberam" in p["avisos"][0]
    _sem_narracao_na_fala(p)
    p2 = narracao.plano_hibrido(26.0, [(0, 26)], video, frs, [], 3.2, esticar=True)
    _sem_narracao_na_fala(p2)
    assert p2.get("sobra_s", 0) <= p.get("sobra_s", 0)


# ---------------------------------------------------------------- vlog (N2)
def test_vlog_poe_cenas_sem_fala_curtas_entre_as_falas(monkeypatch):
    from cortes_app import cenas
    am = {"t": [x * 0.5 for x in range(400)], "luma": [100.0] * 400, "mov": [6.0] * 400, "rep": [False] * 400,
          "duracao": 200.0}
    for i in range(120, 160):        # 60-80 s: imagem parada
        am["mov"][i] = 0.2
    monkeypatch.setattr(cenas, "amostras", lambda c: am)
    fala = [{"video": "V1", "inicio": 10.0, "fim": 30.0, "capitulo": "A"}, {"video": "V1", "inicio": 40.0, "fim": 60.0, "capitulo": "A"},
            {"video": "V1", "inicio": 80.0, "fim": 100.0, "capitulo": "B"}, {"video": "V1", "inicio": 110.0, "fim": 120.0, "capitulo": "B"}]
    out = narracao.com_broll(fala, [{"id": "V1", "caminho": "x.mp4", "duracao": 200.0}])
    assert [t for t in out if not t.get("sem_fala")] == fala            # as falas não mudam (nem a ordem)
    broll = [t for t in out if t.get("sem_fala")]
    assert broll
    for t in broll:
        assert narracao.BROLL_MIN <= t["fim"] - t["inicio"] <= narracao.BROLL_MAX + 1e-6
        assert not (60 <= t["inicio"] < 80)                             # nada da imagem parada
    assert sum(t["fim"] - t["inicio"] for t in broll) <= 0.35 * sum(t["fim"] - t["inicio"] for t in out) + 1e-6
    for a, b in zip(out, out[1:]):
        assert not (a.get("sem_fala") and b.get("sem_fala"))           # nunca duas cenas sem fala seguidas


def test_vlog_sem_leitura_de_cenas_fica_so_com_as_falas(monkeypatch):
    from cortes_app import cenas

    def falha(c):
        raise RuntimeError("sem ffmpeg")
    monkeypatch.setattr(cenas, "amostras", falha)
    fala = [{"video": "V1", "inicio": 0.0, "fim": 5.0}, {"video": "V1", "inicio": 20.0, "fim": 25.0}]
    assert narracao.com_broll(fala, [{"id": "V1", "caminho": "x.mp4", "duracao": 30.0}]) == fala


def test_cenas_bons_intervalos():
    from cortes_app import cenas
    am = {"t": [0, 1, 2, 3, 4, 5, 6, 7], "luma": [90, 90, 10, 10, 90, 90, 90, 90], "mov": [5, 5, 5, 5, 5, 0.1, 5, 5],
          "rep": [False] * 8}
    assert cenas.bons_intervalos(am, 0, 8, 0.5) == [(0, 2), (4, 5), (6, 8)]


# ---------------------------------------------------------------- sugestão e opções
@pytest.mark.parametrize("dur,fala,narr,tipo", [
    ([240], 30, 250, "montado"), ([240], None, 250, "montado"), ([3600], 300, 600, "bruto"),
    ([300], 150, 280, "hibrido"), ([1800], 1500, None, "conversa"), ([1800], 400, None, "vlog"),
    ([1800], None, None, "conversa")])
def test_sugestao_do_tipo(dur, fala, narr, tipo):
    r = narracao.sugerir_tipo(dur, fala, narr)
    assert r["tipo"] == tipo and r["motivo"]


def test_opcoes_e_tipo_do_lote(tmp_path):
    assert narracao.tipo_do_lote({"opcoes": {}}) == "conversa"
    assert narracao.tipo_do_lote({"opcoes": {"tipo_video": "vlog"}}) == "vlog"
    assert narracao.tipo_do_lote({"opcoes": {"tipo_video": "montado"}}) == "conversa"   # sem narração
    with pytest.raises(ValueError):
        narracao.opcoes_validas({"tipo_video": "montado"})
    with pytest.raises(ValueError):
        narracao.opcoes_validas({"tipo_video": "xpto"})
    with pytest.raises(ValueError):
        narracao.opcoes_validas({"tipo_video": "bruto", "narracao": str(tmp_path / "nao_existe.m4a")})
    op = narracao.opcoes_validas({"tipo_video": "vlog", "narracao": "D:/x.m4a", "sugestao_tipo": {"tipo": "vlog", "motivo": "m" * 900}})
    assert "narracao" not in op and len(op["sugestao_tipo"]["motivo"]) == 300


def test_conversa_nao_mexe_em_nada(app_isolado):
    item = {"id": "E1", "trechos": [{"video": "V1", "inicio": 1, "fim": 2}]}
    assert narracao.preparar_edicao("l1", {"opcoes": {}}, [], {}, item) is item
    assert not (app_isolado.lotes / "l1" / narracao.ARQ).exists()


def test_frases_e_blocos_de_legenda():
    frs = narracao.frases(pal(0, 3, "bom dia rapaziada.") + pal(3.2, 5, "hoje tem corrida") + pal(6, 8, "vamos nessa"))
    assert [f["texto"] for f in frs] == ["bom dia rapaziada.", "hoje tem corrida", "vamos nessa"]
    bl = narracao._blocos_legenda([(0, 0.3, "um"), (0.3, 0.6, "dois"), (0.6, 0.9, "três"), (0.9, 1.2, "quatro"), (1.2, 1.5, "cinco")])
    assert [len(b) for b in bl] == [3, 2]                  # até 3 palavras
    bl = narracao._blocos_legenda([(0, 0.3, "chuteirinha"), (0.3, 0.6, "no"), (0.6, 0.9, "pezinho")])
    assert [len(b) for b in bl] == [2, 1]                  # até ~17 letras


def test_legenda_da_narracao_so_letra_branca_e_palavrao_escondido(tmp_path):
    arq = tmp_path / "n.ass"
    narracao.ass_narracao([(0.5, 0.9, "tarde"), (0.9, 1.3, "pra"), (1.3, 1.8, "caralho")], 1080, 1920, {}, arq, 10.0)
    txt = arq.read_text(encoding="utf-8")
    estilo = next(l for l in txt.splitlines() if l.startswith("Style: Narr"))
    campos = estilo.split(",")
    assert campos[3] == "&H00FFFFFF"            # letra branca
    assert campos[15] == "1"                    # BorderStyle 1 = contorno (3 seria caixa/tarja)
    from cortes_app import legendas
    assert int(campos[2]) == 92 and float(campos[16]) == legendas.BRANCA_CONTORNO <= 4
    assert float(campos[17]) == legendas.BRANCA_SOMBRA and campos[21] == "540"
    eventos = txt.split("[Events]")[1]
    assert "C*RALHO" in eventos and "CARALHO" not in eventos and "caralho" not in eventos


def test_legenda_cada_palavra_so_quando_e_dita(tmp_path):
    """Gíria fica gíria (em caixa alta) e a palavra só aparece quando é falada; as próximas guardam o lugar."""
    arq = tmp_path / "n.ass"
    narracao.ass_narracao([(1.0, 1.3, "vamo"), (1.3, 1.6, "que"), (1.6, 2.0, "vamo,"), (3.0, 3.4, "nóis"), (3.4, 3.8, "tá")],
                          1080, 1920, {}, arq, 10.0)
    ev = [l for l in arq.read_text(encoding="utf-8").splitlines() if l.startswith("Dialogue")]
    assert ev[0].startswith("Dialogue: 0,0:00:01.00,0:00:01.30") and ev[0].endswith("VAMO {\\alpha&HFF&}QUE VAMO")
    assert ev[1].endswith("VAMO QUE {\\alpha&HFF&}VAMO") and ev[2].endswith("VAMO QUE VAMO")
    assert any(l.endswith("NÓIS TÁ") for l in ev)              # nada de "nós está"
    assert all("0:00:00" not in l.split(",")[1] for l in ev)    # nada antes de ser falado


def test_palavrao_vira_bipe_na_saida():
    cfg = {"censura": {"mesmo": "memo", "caralho": "c*ralho"}}        # "jeito de falar" (mesmo = memo) não é palavrão
    pal = [[1.0, 1.4, "tarde", 0.9], [1.4, 1.9, "pra", 0.9], [1.9, 2.4, "caralho,", 0.9], [3.0, 3.3, "carai", 0.9],
           [4.0, 4.3, "mesmo", 0.9], [5.0, 5.4, "porra!", 0.9]]
    assert [round(a, 2) for a, _ in narracao.palavroes(pal, cfg)] == [1.86, 2.96, 4.96]
    pecas = [{"n_ini": 0.0, "n_fim": 2.6, "o_ini": 10.0}, {"n_ini": 4.8, "n_fim": 6.0, "o_ini": 20.0}]
    assert [(round(a, 2), round(b, 2)) for a, b in narracao.bipes_na_saida(pal, pecas, cfg)] == [(11.86, 12.44), (20.16, 20.64)]


def test_silencio_longo_vira_um_segundo():
    pal_ = pal(0, 4, "olha nós aí acordando") + pal(11, 14, "tarde pra caramba") + pal(14.5, 16, "bora")
    cortes = narracao.silencios_longos(pal_)
    assert len(cortes) == 1 and abs((cortes[0][1] - cortes[0][0]) - (11 - pal_[3][1] - 1.0)) < 0.01
    assert narracao._n2(12.0, cortes) == pytest.approx(12.0 - (cortes[0][1] - cortes[0][0]))
    pecas = narracao._pecas_no_original([{"n_ini": 0.0, "n_fim": 10.0, "o_ini": 0.0}], cortes)
    assert len(pecas) == 2 and pecas[1]["n_ini"] == pytest.approx(cortes[0][1])           # pula o silêncio
    assert pecas[1]["o_ini"] == pytest.approx(pecas[0]["o_ini"] + pecas[0]["n_fim"] - pecas[0]["n_ini"])


def test_velocidade_mais_livre_sem_gente_na_tela():
    ctx = {"pal_video": pal(92, 94, "olha que dia bom"), "V": 100.0, "gente": [50.0]}
    lim = narracao.limites_de_velocidade(ctx)
    assert lim(91, 95) == (narracao.VEL_MIN, narracao.VEL_MAX)       # fala na câmera
    assert lim(48, 52) == (narracao.VEL_MIN, narracao.VEL_MAX)       # rosto na tela
    assert lim(0, 30) == narracao.VEL_LIVRE                          # tela do celular / estrada
    # a âncora pede 1,5x num trecho sem gente: agora dá (antes parava em 1,25x)
    p = narracao.plano_montado(100.0, 105.0, [(45.0, 30.0), (95.0, 90.0)], 0.0, limites=lim)
    assert max(s["fator"] for s in p["segmentos"]) > narracao.VEL_MAX
    assert all(s["fator"] <= narracao.VEL_MAX + 1e-6 for s in p["segmentos"] if s["v_ini"] < 94 and s["v_fim"] > 92)


def test_ancora_visual_oferece_tira_de_quadros():
    est = {"ancoras": [], "visuais_dispensados": []}
    p = {"pecas": [{"n_ini": 0.0, "n_fim": 60.0, "o_ini": 0.0}],
         "segmentos": [{"v_ini": 0.0, "v_fim": 60.0, "fator": 1.0, "o_ini": 0.0, "o_fim": 60.0, "fala": False}]}
    ctx = {"V": 60.0, "linha": [("V1", "x.mp4", 0.0, 60.0)]}
    narr = {"palavras": pal(20, 22, "e agora na 99") + pal(23, 24, "bora")}
    c = narracao.candidatos_visuais(est, p, ctx, narr)
    assert len(c) == 1 and c[0]["palavra"] == "99" and len(c[0]["opcoes"]) == 7
    assert c[0]["opcoes"][3]["v_local"] == pytest.approx(c[0]["n"], abs=0.05)
    est["visuais_dispensados"] = [c[0]["n"]]
    assert narracao.candidatos_visuais(est, p, ctx, narr) == []


def test_placa_plausivel_tira_tela_de_celular():
    from types import SimpleNamespace
    inf = SimpleNamespace(largura=1080, altura=1920)
    placa = {"x": 0.4, "y": 0.6, "w": 0.2, "h": 0.03}                 # 216x58 px: 3,7
    assert narracao.placa_plausivel(placa, inf)
    assert not narracao.placa_plausivel({"x": 0, "y": 0, "w": 0.9, "h": 0.1}, inf)    # larga demais (tela)
    assert not narracao.placa_plausivel({"x": 0, "y": 0, "w": 0.3, "h": 0.2}, inf)    # alta demais
    assert not narracao.placa_plausivel({"x": 0, "y": 0, "w": 0.1, "h": 0.1}, inf)    # quadrada


def test_prompt_de_giria_leva_o_jeito_de_falar():
    cfg = {"canal": "danilo", "jeito_de_falar": {"danilo": "mesmo=memo\nnós=nóis"}}
    pr = narracao.prompt_giria(cfg)
    assert "nóis" in pr and "vamo que vamo" in pr and "memo" in pr


def test_placas_sugeridas_no_vlog_e_narracao():
    op = narracao.opcoes_validas({"tipo_video": "vlog", "desfocar_placas": 1})
    assert op["desfocar_placas"] is True
    est = narracao._novo_estado("montado", "x.m4a", None)
    assert est["placas"] and est["bipe_palavrao"] and est["encurtar_silencios"] and est["abaixar_fala_antiga"]


# ---------------------------------------------------------------- Google Drive
@pytest.mark.parametrize("link,fid", [
    ("https://drive.google.com/file/d/1yBl6R0jvXNsTpA2PA9oOo_LMJF28GMOG/view?usp=drivesdk", "1yBl6R0jvXNsTpA2PA9oOo_LMJF28GMOG"),
    ("https://drive.google.com/file/d/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg/view", "1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg"),
    ("https://drive.google.com/open?id=1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg", "1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg"),
    ("https://drive.google.com/uc?export=download&id=1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg", "1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg"),
    ("https://drive.google.com/drive/folders/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg", None),
    ("https://drive.google.com.evil.com/file/d/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg/view", None),
    ("https://youtube.com/watch?v=abc", None)])
def test_id_do_link_drive(link, fid):
    assert drive.id_do_link(link) == fid


def test_nome_seguro_drive():
    assert drive.nome_seguro("narração dia 14.m4a") == "narração dia 14.m4a"
    assert drive.nome_seguro("..\\..\\Windows\\vlog.MP4") == "vlog.mp4"
    assert drive.nome_seguro("con.mp3").startswith("_con")
    assert drive.nome_seguro('a<b>:"|?*.wav') == "a_b______.wav"
    for ruim in ("virus.exe", "planilha.xlsx", "sem_extensao", "video.mp4.bat"):
        with pytest.raises(ValueError):
            drive.nome_seguro(ruim)


def test_tipo_pelos_bytes():
    assert drive.tipo_pelos_bytes(b"\x00\x00\x00\x20ftypM4A \x00\x00") == "audio"
    assert drive.tipo_pelos_bytes(b"\x00\x00\x00\x20ftypisom\x00\x00") == "midia"
    assert drive.tipo_pelos_bytes(b"\x1a\x45\xdf\xa3" + b"\x00" * 12) == "video"
    assert drive.tipo_pelos_bytes(b"ID3\x04" + b"\x00" * 12) == "audio"
    assert drive.tipo_pelos_bytes(b"MZ\x90\x00" + b"\x00" * 12) is None              # programa do Windows
    assert drive.tipo_pelos_bytes(b"<!DOCTYPE html>" + b"\x00" * 4) is None


def test_estilo_branca_nas_legendas_do_app(tmp_path):
    """O estilo "branca" também vale para os cortes (Aparência): só letra branca, contorno fino, sem caixa."""
    from cortes_app import config, legendas
    assert "branca" in config.ESTILOS_LEGENDA and "branca" in legendas.ESTILOS_NOVOS
    ap = config.aparencia({"aparencia": {"legenda": {"estilo": "branca"}}})
    assert ap["legenda"]["estilo"] == "branca"
    arq = tmp_path / "l.ass"
    pal = [(0.5 + i * 0.4, 0.85 + i * 0.4, w, 0) for i, w in enumerate("hoje rodamos oitenta e seis km".split())]
    legendas.gerar_ass(pal, 5.0, "", ap, "auto", {}, str(arq), largura=1080, altura=1920)
    ev = [l for l in arq.read_text(encoding="utf-8").splitlines() if l.startswith("Dialogue")]
    assert ev and all(f"\\bord{legendas.BRANCA_CONTORNO}" in l and "\\c&HFFFFFF&" in l and "\\fs92" in l for l in ev)
    assert "RODAMOS" in " ".join(ev)                                             # caixa alta
    assert any("\\alpha&HFF&" in l for l in ev)                                # a próxima palavra guarda o lugar
