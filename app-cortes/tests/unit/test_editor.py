"""Editor do corte (1.6.0): validação das camadas, conversão de tempo, pedaços de velocidade/replay, desfoque e
detector de placas (sem FFmpeg)."""
from types import SimpleNamespace

import numpy as np

from cortes_app import editor_render as er
from cortes_app import placas


def test_normalizar_edicoes_limita_e_ignora_o_que_nao_presta():
    eds = er.normalizar_edicoes([
        {"id": "a", "tipo": "velocidade", "video": "V1", "inicio": 2, "fim": 4, "velocidade": 9},
        {"id": "b", "tipo": "velocidade", "video": "V1", "inicio": 2, "fim": 4, "velocidade": 1.0},   # sem efeito
        {"id": "c", "tipo": "congelar", "video": "V1", "inicio": 5, "fim": 50},
        {"id": "d", "tipo": "zoom", "video": "V1", "inicio": 1, "intensidade": "absurda"},
        {"id": "e", "tipo": "transicao", "video": "V1", "inicio": 1, "trecho": 0},                    # antes do 1º
        {"id": "f", "tipo": "transicao", "video": "V1", "inicio": 1, "trecho": 2, "estilo": "xyz"},
        {"id": "g", "tipo": "pronto", "video": "V1", "inicio": 1},                                    # sem efeito
        {"id": "h", "tipo": "replay", "video": "V1", "inicio": 3, "fim": 4, "ligado": False},
        {"id": "i", "tipo": "tremor", "video": "V1", "inicio": "x"},
        "lixo", None, {"tipo": "zoom"},
    ])
    por = {e["id"]: e for e in eds}
    assert set(por) == {"a", "c", "d", "f"}
    assert por["a"]["velocidade"] == 2.0
    assert por["c"]["fim"] - por["c"]["inicio"] == er.DUR_FAIXA["congelar"][1]
    assert por["d"]["intensidade"] == "media" and por["d"]["fim"] > por["d"]["inicio"]
    assert por["f"]["estilo"] == "flash"


def _info(video, a, b, offset, ints=None, oi=0, **kw):
    rel = ints if ints is not None else [(0.0, b - a)]
    return dict(video=video, orig_a=a, orig_b=b, offset=offset, ints=rel, oi=oi, **kw)


def test_tempo_final_segue_o_corte_das_pausas():
    # trecho V1 10-20 com uma pausa tirada de 13 a 15 (relativo: 0-3 e 5-10); depois V2 0-5
    info = [_info("V1", 10, 20, 0.0, [(0.0, 3.0), (5.0, 10.0)]), _info("V2", 0, 5, 8.0, oi=1)]
    assert er.tempo_final(info, "V1", 11.0) == 1.0
    assert er.tempo_final(info, "V1", 16.0) == 4.0          # 3 s antes da pausa + 1 s depois
    assert er.tempo_final(info, "V1", 14.0) == 3.0          # dentro da pausa: começo do pedaço seguinte
    assert er.tempo_final(info, "V2", 2.0) == 10.0
    assert er.tempo_final(info, "V2", 30.0) is None
    assert er.tempo_final(info, "V9", 1.0) is None
    assert er._inicio_do_trecho(info, 1) == 8.0


def test_pecas_de_velocidade_e_replay():
    pecas = er._pecas(10.0, [(2.0, 4.0, 2.0)], [(5.0, 6.0, 0.5)])
    assert pecas == [(0.0, 2.0, 1.0, False), (2.0, 4.0, 2.0, False), (4.0, 6.0, 1.0, False),
                     (5.0, 6.0, 0.5, True), (6.0, 10.0, 1.0, False)]
    assert abs(sum((y - x) / s for x, y, s, _ in pecas) - (10 - 1 + 2)) < 1e-9
    # faixas sobrepostas: a primeira manda
    pecas = er._pecas(10.0, [(1.0, 5.0, 0.5), (4.0, 6.0, 2.0)], [])
    assert (1.0, 5.0, 0.5, False) in pecas and (5.0, 6.0, 2.0, False) in pecas


def test_transicao_do_usuario_tira_a_automatica():
    c = {"edicoes": [{"tipo": "transicao", "video": "V1", "inicio": 3, "trecho": 1, "estilo": "preto"}]}
    assert er.transicao_do_usuario(c, {"_oi": 1})
    assert not er.transicao_do_usuario(c, {"_oi": 2})
    assert not er.transicao_do_usuario(c, {"_oi": 1, "_cont": True})     # outro plano do mesmo trecho
    assert not er.transicao_do_usuario({}, {"_oi": 1})


def test_desfoques_por_video_e_por_tempo():
    c = {"desfoques": [{"id": "a", "video": "V1", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1},
                       {"id": "b", "video": "V2", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1},
                       {"id": "c", "video": "V1", "x": 0.5, "y": 0.5, "w": 0.9, "h": 0.9, "inicio": 12, "fim": 14},
                       {"id": "d", "video": "V1", "x": 0.5, "y": 0.5, "w": 0.0, "h": 0.2},      # vazio
                       {"id": "e", "video": "V1", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2, "inicio": 50, "fim": 60}]}
    areas = er.areas_borrar(c, {}, "V1", "x.mp4", None, 10.0, 20.0)
    assert len(areas) == 2
    assert areas[0]["t0"] is None
    assert areas[1]["t0"] == 2.0 and areas[1]["t1"] == 4.0
    assert areas[1]["x"] + areas[1]["w"] <= 1.0 and areas[1]["y"] + areas[1]["h"] <= 1.0   # cortada na borda
    inf = SimpleNamespace(largura=1920, altura=1080)
    f = er.filtro_borrar({"borrar": areas, "inf": inf}, 3)
    # 1.6.2.3: a fonte é dividida UMA vez (2 áreas = split=3) e não um split=2 encadeado por área (no FFmpeg 8 a
    # corrente ficava exponencialmente lenta e a montagem "travava duas vezes")
    assert f.startswith(",split=3[bz3m][bz3b0][bz3b1]") and f.count("split=") == 1
    assert "enable='between(t,2.000,4.000)'" in f
    # 1.7.3 (V2): a parte 100% coberta cresce 18 px para cima e 4 px nos outros lados (384x108 -> 392x130); a folga
    # macia é 35% do lado menor (44 px) e o borrão some aos poucos nela (borda macia)
    assert "crop=480:218:144:46" in f and "overlay=144:46" in f and "geq=" in f and "a='255*clip(" in f
    # 1.7.3 (crítico): redução absoluta (a caixa de 108 px de altura vira ~5 px: piso 20x12, sigma 2,5)
    assert "scale=20:12:flags=area,gblur=sigma=2.5" in f
    assert er.filtro_borrar({"borrar": [], "inf": inf}, 0) == ""


def test_vista_vira_recorte_9x16():
    inf = SimpleNamespace(largura=1920, altura=1080, vertical=False)
    f = er.filtro_vista(0, {"x": 0.5, "y": 0.0, "w": 0.3164, "h": 1.0}, inf, 1080, 1920)
    assert f.startswith("[s0]crop=606:1080:") and f.endswith("[lay0]") and "scale=1080:1920" in f
    # recorte menor (mais zoom) e perto da borda: continua dentro do quadro
    f = er.filtro_vista(1, {"x": 0.95, "y": 0.6, "w": 0.1, "h": 0.4}, inf, 1080, 1920)
    larg, alt, x, y = (int(v) for v in f.split("crop=")[1].split(",")[0].split(":"))
    assert x + larg <= 1920 and y + alt <= 1080 and abs(larg / alt - 9 / 16) < 0.02


def test_vistas_validas_ignora_incompletas():
    cfg = {"vistas_gopro": {"estrada": {"caminho": "a.mp4", "tempo": 1, "x": 0, "y": 0, "w": 0.3, "h": 1},
                            "interior": {"caminho": "", "tempo": 1, "x": 0, "y": 0, "w": 0.3, "h": 1},
                            "outra": {"caminho": "b.mp4"}}}
    assert list(er.vistas_validas(cfg)) == ["estrada"]
    assert er.vista_para({}, "x.mp4", None, 0, 1) is None


def _quadro_com_placa():
    import cv2
    rng = np.random.default_rng(1)
    img = cv2.GaussianBlur(rng.normal(90, 25, (540, 960, 3)).clip(0, 255).astype("uint8"), (7, 7), 0)
    cv2.rectangle(img, (300, 250), (700, 450), (40, 40, 50), -1)
    cv2.rectangle(img, (430, 370), (580, 418), (235, 235, 235), -1)
    cv2.putText(img, "BRA2E19", (438, 412), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (20, 20, 20), 3)
    cv2.rectangle(img, (50, 100), (250, 150), (240, 240, 240), -1)            # faixa branca sem letras
    return img


def test_detector_acha_a_placa_e_nao_acha_ruido():
    caixas = placas.detectar_quadro(_quadro_com_placa())
    assert len(caixas) == 1
    x, y, w, h, nota = caixas[0]
    assert 420 <= x <= 440 and 360 <= y <= 395 and 130 <= w <= 175 and nota >= placas.NOTA_MIN
    ruido = np.random.default_rng(3).normal(120, 40, (540, 960, 3)).clip(0, 255).astype("uint8")
    assert placas.detectar_quadro(ruido) == []
    assert placas.detectar_quadro(np.full((540, 960, 3), 200, np.uint8)) == []


def test_trilhas_juntam_deteccoes_seguidas():
    dets = [{"t": t, "x": 0.4 + 0.002 * k, "y": 0.6, "w": 0.15, "h": 0.06, "nota": 0.8} for k, t in enumerate([1, 2, 3])]
    dets.append({"t": 9.0, "x": 0.1, "y": 0.1, "w": 0.1, "h": 0.04, "nota": 0.6})
    tr = placas.trilhas(dets)
    assert {t["trilha"] for t in tr} == {0}  # a detecção solta e fraca (t=9) é falso quase sempre: não vira borrão
    assert min(t["inicio"] for t in tr) == 0.0 and max(t["fim"] for t in tr) >= 3 + 1.5
    assert all(t["x"] < 0.4 and t["x"] + t["w"] > 0.55 for t in tr)


def test_placa_andando_e_solta_forte():
    # câmera mexendo: a placa anda quase uma caixa por leitura (sem sobreposição) e continua a mesma
    dets = [{"t": 41.0 + 0.133 * k, "x": 0.14 - 0.025 * k, "y": 0.53 + 0.01 * k, "w": 0.17, "h": 0.05, "nota": 0.95}
            for k in range(6)]
    tr = placas.trilhas(dets)
    assert len({t["trilha"] for t in tr}) == 1 and tr[0]["n"] == 6
    for d in dets:                                  # todo instante coberto, a caixa acompanhando
        assert any(t["inicio"] <= d["t"] <= t["fim"] and t["x"] <= d["x"] + 0.01 and t["x"] + t["w"] >= d["x"] + d["w"] - 0.01
                   for t in tr)
    um = placas.trilhas([{"t": 5.0, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.03, "nota": 0.98}])       # muito forte
    assert um and all(abs(t["x"] - 0.368) < 1e-6 and abs(t["w"] - 0.164) < 1e-6 for t in um)   # +32% de cada lado (1.6.1)
    assert not placas.trilhas([{"t": 5.0, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.03, "nota": 0.98, "rosto": True}])
    assert not placas.trilhas([{"t": 5.0, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.03, "nota": 0.93}])  # pisca 1 vez
    perto = [dict(d, rosto=True) for d in dets]
    assert placas.trilhas(perto)                     # forte e repetida ao lado da cabeça: borra assim mesmo
    assert not placas.trilhas([dict(d, nota=0.6) for d in perto])   # fraca no rosto: sai


def test_placa_ignorada():
    p = {"video": "V1", "x": 0.4, "y": 0.6, "w": 0.15, "h": 0.06, "inicio": 1, "fim": 3}
    assert er._ignorada(p, [{"video": "V1", "x": 0.41, "y": 0.6, "w": 0.15, "h": 0.06}])
    assert not er._ignorada(p, [{"video": "V2", "x": 0.41, "y": 0.6, "w": 0.15, "h": 0.06}])
    assert not er._ignorada(p, [{"video": "V1", "x": 0.1, "y": 0.1, "w": 0.1, "h": 0.06}])
    assert not er._ignorada(p, "lixo")


def test_placas_desligadas_por_padrao():
    assert not er.placas_ligadas({}, {})
    assert er.placas_ligadas({}, {"desfocar_placas": True})
    assert not er.placas_ligadas({"placas_auto": False}, {"desfocar_placas": True})
    assert er.placas_ligadas({"placas_auto": True}, {})


def test_lista_de_efeitos_prontos():
    itens = er.listar_prontos()
    assert all({"id", "nome", "tipo", "baixado", "origem"} <= set(x) for x in itens)
    assert len({x["id"] for x in itens}) == len(itens)


def test_lista_de_efeitos_prontos_sem_os_modulos(monkeypatch):
    import builtins
    orig = builtins.__import__

    def sem(nome, *a, **k):
        if nome.endswith(("efeitos_prontos", "animacoes")) or (a and a[2] and set(a[2]) & {"efeitos_prontos", "animacoes"}):
            raise ImportError(nome)
        return orig(nome, *a, **k)
    monkeypatch.setattr(builtins, "__import__", sem)
    itens = er.listar_prontos()          # cai na lista do repositório (nada baixado)
    assert itens and any(x["tipo"] == "som" for x in itens) and not any(x["baixado"] for x in itens)


def test_tempos_depois_da_velocidade_e_do_replay():
    pecas = er._pecas(10.0, [(2.0, 4.0, 0.5)], [(5.0, 6.0, 1.0)])
    assert er.mapear_tempo(pecas, 1.0) == 1.0
    assert er.mapear_tempo(pecas, 3.0) == 4.0                  # 1 s a 0,5x = 2 s
    assert er.mapear_tempo(pecas, 7.0) == 10.0                 # +2 do lento, +1 do replay
    assert er.mapear_tempo(None, 7.0) == 7.0
    # a fala que o replay repete aparece duas vezes (a música abafa nas duas)
    assert er.mapear_faixas(pecas, [(5.2, 5.8)]) == [(7.2, 7.8), (8.2, 8.8)]
    c = {"_pecas_tempo": pecas, "inicios_trechos": [0.0, 5.0],
         "efeitos_usados": {"edicoes": [{"tipo": "replay", "t": 5.0}], "popups": [[3.0, "R$ 10"]], "emojis": [7.0]}}
    er.reajustar_tempos(c)
    assert c["inicios_trechos"] == [0.0, 7.0] and c["efeitos_usados"]["edicoes"][0]["t"] == 7.0
    assert c["efeitos_usados"]["popups"] == [[4.0, "R$ 10"]] and c["efeitos_usados"]["emojis"] == [10.0]
    assert "_pecas_tempo" not in c
    assert er.tem_efeito_de_tempo({"edicoes": [{"tipo": "replay", "video": "V1", "inicio": 1, "fim": 2}]})
    assert not er.tem_efeito_de_tempo({"edicoes": [{"tipo": "zoom", "video": "V1", "inicio": 1, "fim": 2}]})


def test_quadro_de_fora_leva_as_areas_do_instante():
    inf = SimpleNamespace(largura=1920, altura=1080)
    t = {"inf": inf, "inf_orig": inf, "borrar": [{"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1, "t0": None, "t1": None},
                                                 {"x": 0.5, "y": 0.5, "w": 0.2, "h": 0.1, "t0": 4.0, "t1": 6.0}]}
    f = er.filtro_borrar_quadro(t, "2g1", 1.0)
    assert f.count("split=2") == 1 and "enable" not in f       # só a do corte todo; imagem parada = sem tempo
    f5 = er.filtro_borrar_quadro(t, "2g1", 5.0)
    assert f5.count("split=3") == 1 and f5.count("overlay=") == 2      # as duas áreas valem às 5 s
    assert er.filtro_borrar_quadro({"inf": inf, "borrar": []}, "x", 1.0) == ""


def test_avisos_do_editor():
    er.novo_render()
    er.avisar("um")
    er.avisar("um")
    er.avisar("dois")
    assert er.avisos() == ["um", "dois"]
    er.novo_render()
    assert er.avisos() == []


def test_detectar_quadro_tira_o_que_cai_no_rosto(monkeypatch):
    caixas = [(100, 100, 60, 20, 0.9), (400, 300, 60, 20, 0.9)]
    monkeypatch.setattr(placas, "_zonas_rosto", lambda img: [(80, 60, 120, 140)])      # rosto + boca/queixo
    assert placas.fora_do_rosto(caixas, None) == [caixas[1]]
    monkeypatch.setattr(placas, "_zonas_rosto", lambda img: [])
    assert placas.fora_do_rosto(caixas, None) == caixas


def test_pontas_nao_esticam_deteccao_solta():
    trs = [{"inicio": 10.0, "fim": 11.0, "x": 0.5, "y": 0.5, "w": 0.1, "h": 0.04, "n": 1},
           {"inicio": 20.0, "fim": 22.0, "x": 0.5, "y": 0.5, "w": 0.1, "h": 0.04, "n": 4},
           {"inicio": 30.0, "fim": 30.5, "x": 0.5, "y": 0.5, "w": 0.1, "h": 0.04, "n": 1, "n_placa": 6}]
    out = placas.estender_pontas(trs)
    assert (out[0]["inicio"], out[0]["fim"]) == (10.0, 11.0)
    assert out[1]["inicio"] < 20.0 and out[1]["fim"] > 22.0
    assert out[2]["fim"] > 30.5


def test_palavrao_com_bipe_no_corte_feito_a_mao():
    trs = {"V1": {"palavras": [[1.0, 1.3, "mano", 0.9], [1.4, 1.8, "porra", 0.9], [3.0, 3.4, "caralho", 0.9],
                               [9.0, 9.3, "porra", 0.9]]}}
    c = {"manual": True, "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}],
         "ocultar_liberado": [{"video": "V1", "inicio": 2.96, "acao": "bipar"}]}
    assert er.garantir_palavroes(c, trs, {"bipe_palavrao": False}) == 0 and "ocultar" not in c
    assert er.garantir_palavroes(c, trs, {"bipe_palavrao": True}) == 1        # o "caralho" foi liberado; 9 s fora
    assert c["ocultar"] == [{"video": "V1", "inicio": 1.36, "fim": 1.84, "motivo": "palavrao", "acao": "bipar",
                             "texto": "porra"}]
    assert er.garantir_palavroes(c, trs, {"bipe_palavrao": True}) == 0        # não duplica


def test_dois_palavroes_colados_sao_dois_bipes():
    """"caralho porra" falado rápido: o bipe do 1º não cobre o 2º (saía sem bipe nos cortes feitos à mão)."""
    trs = {"V1": {"palavras": [[1.0, 1.28, "caralho", 0.9], [1.3, 1.6, "porra", 0.9], [1.7, 1.9, "mano", 0.9]]}}
    c = {"manual": True, "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}]}
    assert er.garantir_palavroes(c, trs, {"bipe_palavrao": True}) == 2
    assert [(x["inicio"], x["fim"], x["texto"]) for x in c["ocultar"]] == [(0.96, 1.32, "caralho"), (1.26, 1.64, "porra")]
    assert er.garantir_palavroes(c, trs, {"bipe_palavrao": True}) == 0
    # a seleção já tinha marcado os dois num item só: nada a acrescentar
    c = {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}], "ocultar": [{"video": "V1", "inicio": 0.9, "fim": 1.7, "acao": "bipar"}]}
    assert er.garantir_palavroes(c, trs, {"bipe_palavrao": True}) == 0


def test_palavrao_com_duracao_zero_ganha_um_bipe_so():
    """O Whisper às vezes devolve a palavra com o começo igual ao fim: 4 chamadas davam 4 bipes iguais."""
    trs = {"V1": {"palavras": [[1.0, 1.0, "caralho", 0.9], [1.0, 1.0, "porra", 0.9], [2.0, 2.03, "porra", 0.9], [3.0, 3.4, "porra", 0.9]]}}
    c = {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}]}
    assert [er.garantir_palavroes(c, trs, {"bipe_palavrao": True}) for _ in range(4)] == [4, 0, 0, 0]
    assert [(x["inicio"], x["fim"], x["texto"]) for x in c["ocultar"]] == [
        (0.96, 1.04, "caralho"), (0.96, 1.04, "porra"), (1.96, 2.07, "porra"), (2.96, 3.44, "porra")]


def test_palavrao_partido_pelo_comeco_do_trecho_tambem_ganha_bipe():
    """O corte começa no meio do palavrão: o resto dele saía sem bipe."""
    trs = {"V1": {"palavras": [[1.0, 1.5, "caralho", 0.9], [1.6, 1.9, "mano", 0.9]]}}
    for inicio, bipes in ((1.2, 1), (1.4, 1), (1.45, 0), (1.55, 0)):          # 0,05 s de sobra não se entende
        c = {"trechos": [{"video": "V1", "inicio": inicio, "fim": 5.0}]}
        assert er.garantir_palavroes(c, trs, {"bipe_palavrao": True}) == bipes, inicio
    # palavra que o Whisper esticou por cima do silêncio: o fim de verdade é que conta
    trs = {"V1": {"palavras": [[1.0, 4.0, "caralho", 0.9]]}}
    assert er.garantir_palavroes({"trechos": [{"video": "V1", "inicio": 2.0, "fim": 5.0}]}, trs, {"bipe_palavrao": True}) == 0


def test_animacao_pode_durar_o_corte_todo():
    eds = er.normalizar_edicoes([{"id": "rec", "tipo": "pronto", "video": "V1", "inicio": 0.5, "fim": 20.5,
                                  "efeito": "moldura_rec", "origem": "animacao", "inteiro": True},
                                 {"id": "som", "tipo": "pronto", "video": "V1", "inicio": 0.5, "fim": 20.5,
                                  "efeito": "x"}])
    assert eds[0]["fim"] == 20.5 and eds[0]["inteiro"] is True
    assert eds[1]["fim"] == 0.5 + er.DUR_FAIXA["pronto"][1]                   # efeito pronto comum: até 8 s


def test_muitas_placas_nao_encadeiam_split():
    """Placa seguida quadro a quadro gera dezenas de áreas: o grafo divide a fonte uma vez só e encadeia só os
    overlays, que terminam sem rótulo (o _grafo continua a cadeia com vírgula)."""
    inf = SimpleNamespace(largura=1280, altura=720)
    areas = [{"x": 0.3, "y": 0.4, "w": 0.2, "h": 0.06, "t0": k * 0.13, "t1": k * 0.13 + 0.2} for k in range(40)]
    f = er.filtro_borrar({"borrar": areas, "inf": inf}, 0)
    assert f.count("split=") == 1 and f.count("overlay=") == len(areas[:er.MAX_AREAS_TRECHO])
    assert not f.rstrip().endswith("]")
