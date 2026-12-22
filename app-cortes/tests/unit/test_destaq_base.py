"""destaq/base.py sem vídeo: divisão, unidades, junção dos pedaços, troca do arquivo e limites."""
import math
import threading

import pytest

from cortes_app import editor_render, placas, renderizar
from cortes_app.destaq import base as B, tempo as T


@pytest.mark.parametrize("dur", [3.2, 59.9, 60.0, 65.0, 70.0, 121.0, 508.24, 2123.317])
def test_pedacos_somam_o_video(dur):
    pcs = B.dividir(dur)
    assert pcs[0][0] == 0 and pcs[-1][1] == dur and all(a[1] == b[0] for a, b in zip(pcs, pcs[1:]))
    assert all(b - a >= 10 for a, b in pcs) or len(pcs) == 1
    fx = [B.quadros_do_pedaco(a, b, dur) for a, b in pcs]
    assert fx[0][0] == 0 and fx[-1][1] == T.quadro(dur, 30) and all(x[1] == y[0] for x, y in zip(fx, fx[1:]))


def test_dividir_vazio():
    assert B.dividir(0) == [] and B.dividir(None) == []


@pytest.fixture
def arquivo(tmp_path):
    a = tmp_path / "v.mp4"
    a.write_bytes(b"x" * 500)
    return str(a)


def marca(a, b, **k):
    return {"tipo": "cobertura", "video": "V1", "inicio": a, "fim": b, "tam": 500, "busca": placas.VERSAO_CACHE, "detector": "cv",
            "unidade": "%", "x": 0, "y": 0, "w": 0, "h": 0, **k}


def placa(a, b, x=40.0, trilha=1, **k):
    return {"video": "V1", "inicio": a, "fim": b, "x": x, "y": 50.0, "w": 10.0, "h": 5.0, "nota": 0.9, "n": 5, "t": a, "trilha": trilha, **k}


def test_unidades_num_lugar_so(arquivo):
    """As trilhas da base são em % (0 a 100); o desfoque à mão, a placa ignorada e o que vai para o render, em fração."""
    p = {"x": 0.4, "y": 0.5, "w": 0.1, "h": 0.05}
    assert B._em_pct(p) == {"x": 40.0, "y": 50.0, "w": 10.0, "h": 5.0}
    assert B._em_fracao(B._em_pct(p)) == pytest.approx(p)
    c = {"base": {"V1": {"placas": [marca(0, 60), placa(1, 2)]}}, "placas_auto": True,
         "desfoques": [{"id": "d1", "video": "V1", "x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4, "motivo": "outro"}]}
    mao, auto = editor_render.areas_borrar(c, {}, "V1", arquivo, None, 0.0, 10.0)
    assert (mao["x"], mao["w"]) == (0.1, 0.3) and [auto[k] for k in "xywh"] == pytest.approx([0.4, 0.5, 0.1, 0.05])
    c["placas_ignoradas"] = [{"video": "V1", "x": 0.4, "y": 0.5, "w": 0.1, "h": 0.05, "inicio": 0, "fim": 9}]
    assert len(editor_render.areas_borrar(c, {}, "V1", arquivo, None, 0.0, 10.0)) == 1


def test_areas_recortadas_depois_de_juntar(arquivo):
    """A caixa em cada instante é a mesma com o vídeo inteiro ou com um pedaço dele."""
    lista = [placa(k * 0.2, k * 0.2 + 0.25, x=20 + k * 0.5) for k in range(60)]
    c = {"base": {"V1": {"placas": [marca(0, 30), *lista]}}}
    todas = B.areas_gravadas(c, "V1", arquivo, 0.0, 30.0)
    parte = B.areas_gravadas(c, "V1", arquivo, 5.3, 9.1)

    def em(areas, t):
        return sorted((a["x"], a["w"]) for a in areas if a["t0"] <= t <= a["t1"])
    for t in (k / 10 + 0.0371 for k in range(37)):
        assert em(todas, 5.3 + t) == em(parte, t)
    assert min(a["t0"] for a in parte) == 0 and max(a["t1"] for a in parte) == pytest.approx(3.8)


def test_placa_logo_depois_do_corte_e_borrada_desde_ele(arquivo):
    c = {"base": {"V1": {"placas": [marca(0, 60), placa(21.5, 25, t=23.5)]}}}
    assert min(a["t0"] for a in B.areas_gravadas(c, "V1", arquivo, 20.0, 30.0)) == 0          # corte da pessoa aos 20 s
    assert min(a["t0"] for a in B.areas_gravadas(dict(c, _pedaco_base=True), "V1", arquivo, 20.0, 30.0)) == 1.5
    assert min(a["t0"] for a in B.areas_gravadas(c, "V1", arquivo, 15.0, 30.0)) == 6.5        # longe do corte: como na base


@pytest.mark.parametrize("lista,a,b,serve", [
    ([marca(0, 60)], 0, 60, True), ([marca(0, 60), marca(60, 90)], 50, 80, True), ([marca(0, 60), marca(61, 90)], 50, 80, False),
    ([], 0, 5, False), (None, 0, 5, False), ([marca(0, 60, tam=9)], 0, 5, False), ([marca(0, 60, video="V2")], 0, 5, False)])
def test_cobertura(lista, a, b, serve, arquivo):
    r = B.areas_gravadas({"base": {"V1": {"placas": lista}}}, "V1", arquivo, a, b)
    assert r == ([] if serve else None)


def test_juntar_placas_liga_a_mesma_placa_na_divisa():
    um = [marca(0, 60), placa(50, 61, trilha=3), placa(20, 25, x=80, trilha=4)]
    dois = [marca(60, 120), placa(58, 70, x=41, trilha=600003), placa(58, 62, x=5, trilha=600004)]
    j = B.juntar_placas([um, dois])
    assert [(p["inicio"], p["fim"]) for p in j if p.get("tipo")] == [(0, 120)]
    assert [p["trilha"] for p in j if not p.get("tipo")] == [4, 3, 3, 600004]
    assert B.juntar_placas([[marca(0, 60)], [marca(70, 120)]])[1]["inicio"] == 70                # buraco continua buraco


def enq(cobre, amostras, trocas=(), **k):
    return B._decidir({"versao": B.VERSAO, "video": "V1", "tam": 500, "dur": 60, "w": 3840, "h": 2160, "formato": "vertical", "modo": "auto",
                       "cobre": cobre, "amostras": amostras, "trocas": list(trocas), **k})


def am(a, b, x=0.4):
    return [[round(a + k * 0.2, 3), [[x, 0.4, 0.1]]] for k in range(int(round((b - a) / 0.2)))]


def test_juntar_enquadramento_decide_pelo_video_inteiro():
    um, dois = enq([[0, 20]], am(0, 20)), enq([[20, 40]], [[t, []] for t, _ in am(20, 40)])
    assert dois["decisoes"][0]["layout"] == "cinema"
    j = B.juntar_enquadramento([dois, um])
    assert [p["layout"] for p in j["decisoes"]] == ["rosto"] and j["decisoes"][0]["abertos"] == [[20.0, 40.0]] and j["cobre"] == [[0, 40]]
    assert j["decisoes"][0]["centros"]["meio"][0] == [0.0, 0.4]
    with pytest.raises(ValueError):
        B.juntar_enquadramento([um, dict(dois, tam=1)])
    assert B.juntar_enquadramento([]) == {}


def test_planos_no_pedaco_e_comandos(arquivo):
    e = enq([[0, 40]], am(0, 12, 0.3) + am(12, 40, 0.7), [12.0])
    c = {"base": {"V1": {"enquadramento": e}}}
    ps = B.planos_gravados(c, "V1", arquivo, 10.0, 20.0, "auto")
    assert [(round(a, 3), round(b, 3), m) for a, b, m, _ in ps] == [(0, 2, "rosto"), (2, 10, "rosto")]
    assert ps[1][3][0][0] == pytest.approx(0) and B.planos_gravados(c, "V1", arquivo, 12.0, 41.0, "auto") is None
    assert B.planos_gravados(c, "V1", arquivo, 11.96, 20.0, "auto")[0][3].gravado["plano"]["de"] == 12.0      # lasca some
    g = ps[1][3].gravado
    txt = B.comandos_crop(g, None, "crop@ca0", 3840, 1084, 8.0)
    assert txt == f"0.000 crop@ca0 x {int(0.7 * 3840 - 542) // 2 * 2};\n"
    # um pedaço sem nenhuma amostra ainda tem recorte
    assert B.planos_gravados(c, "V1", arquivo, 15.05, 15.15, "auto")[0][2] == "rosto"


def test_modo_pedido():
    c = {"base": {"V1": {"enquadramento": {"modo": "duplo"}}}}
    assert B.modo_do_video({}, "V1") == "auto" and B.modo_do_video({"modo": "cinema"}, "V1") == "cinema"
    assert B.modo_do_video(c, "V1") == "duplo" and B.modo_do_video(dict(c, modo="auto"), "V1") == "auto"
    assert B.modo_do_video(dict(c, enquadramento={"V1": {"modo": "rosto"}}), "V1") == "rosto"
    assert renderizar._alt_rosto([]) == renderizar.ALT_ROSTO


def test_rampas_em_arvore_dao_o_mesmo_valor():
    fx = [(k * 1.5, k * 1.5 + 0.4) for k in range(40)]
    amb = {"clip": lambda x, a, b: min(max(x, a), b), "lt": lambda a, b: a < b, "se": lambda c, a, b: a if c else b}
    arv, reta = B._rampas(fx).replace("if(", "se("), "+".join(B._rampas([f]) for f in fx)
    for k in range(6100):
        t = k * 0.0101
        assert eval(arv, amb, {"t": t}) == pytest.approx(eval(reta, amb, {"t": t}), abs=1e-9)
    assert B._rampas([]) == "0"


def test_arquivo_preso_espera_e_avisa(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "ESPERA_ARQUIVO_S", 0.6)
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x" * 500)
    destino, tentou = tmp_path / "p é.mp4", []
    real = B.os.replace

    def preso(a, b, solta=3):
        tentou.append(1)
        if len(tentou) <= solta:
            raise PermissionError("em uso")
        return real(a, b)

    def gravar():
        with B._tarefa(str(v)) as t, B._gravando(destino, t) as p:
            p.write_bytes(b"y" * 300)
    monkeypatch.setattr(B.os, "replace", lambda a, b: preso(a, b, 2))
    gravar()
    assert destino.read_bytes() == b"y" * 300 and len(tentou) == 3
    destino.write_bytes(b"antigo" * 50)
    monkeypatch.setattr(B.os, "replace", lambda a, b: preso(a, b, 999))
    with pytest.raises(RuntimeError, match="aberto"):
        gravar()
    assert destino.read_bytes() == b"antigo" * 50 and [p.name for p in tmp_path.iterdir() if "parcial" in p.name] == []


def test_cancelado_antes_de_comecar_e_video_que_sumiu(arquivo, tmp_path):
    ev = threading.Event()
    ev.set()
    for cancelar in (ev, lambda: True):
        with pytest.raises(B.Cancelado):
            B.enquadrar(arquivo, "V1", 0, 1, "vertical", "auto", {}, cancelar)
    with pytest.raises(RuntimeError, match="mudou de lugar"):
        B.achar_placas(str(tmp_path / "nada.mp4"), "V1", 0, 1, {})


@pytest.mark.parametrize("cpus,noite,leve,espera", [(4, "", "0", 2), (2, "", "0", 1), (12, "", "0", 10), (12, "", "1", 6), (4, "1", "0", 4)])
def test_nucleos(cpus, noite, leve, espera, monkeypatch):
    monkeypatch.setattr(B.os, "cpu_count", lambda: cpus)
    monkeypatch.setenv("CORTES_NOITE", noite)
    monkeypatch.setenv("CORTES_PC_LEVE", leve)
    assert B.nucleos() == espera


def test_args_limitados():
    a = B._args_limitados(["ffmpeg", "-hwaccel", "auto", "-i", "x", "-filter_complex_script", "f", "s.mp4"], 2)
    assert a[-3:] == ["-threads", "2", "s.mp4"] and a[a.index("-i") - 2:a.index("-i")] == ["-threads", "2"] and "-filter_complex_threads" in a
    assert B._sem_placa_de_video(a).count("-hwaccel") == 0 and math.isfinite(len(a))


# ---------------------------------------------------------------- "não é placa": do toque na tela para a trilha
DEITADO, EM_PE = {"dur": 60, "fps": 30, "w": 3840, "h": 2160}, {"dur": 60, "fps": 30, "w": 2160, "h": 3840}


def na_tela(px, py, layout, inf, alt=None, x0=0.0, y0=0.0, amp=1.8):
    """Conta direta, escrita à parte: ponto da origem (fração) -> ponto do quadro pronto (fração)."""
    w, h = inf["w"], inf["h"]
    if layout == "rosto":
        ch = int(h * alt) // 2 * 2
        cw = int(ch * 9 / 16) // 2 * 2
        return (px * w - x0) / cw, (py * h - y0) / ch
    if layout == "cinema":                       # 1080x1920, imagem ampliada no meio
        fw = int(1080 * amp) // 2 * 2
        fh = int(fw * h / w) // 2 * 2
        return (px * fw - (fw - 1080) / 2) / 1080, (py * fh + max(min(1920 * 0.45 - fh / 2, 1920 - fh), 0)) / 1920
    return px, py


def com_placas(enquadramento=None):
    """Uma placa andando (trilha 1), outra parada dentro da caixa da trilha 1 (trilha 2) e uma 3ª em outra hora."""
    pl = [marca(0, 60)] + [placa(10 + k * 0.2, 10.25 + k * 0.2, x=35 + k * 0.4, trilha=1) for k in range(50)]
    pl += [placa(10, 20, x=48, y=50.5, w=6.0, h=4.0, trilha=2), placa(30, 35, x=40, trilha=3)]
    return {"placas": pl, "enquadramento": enquadramento or {}}


@pytest.mark.parametrize("modo", ["rosto", "aberto", "cinema", "duplo", "vertical", "horizontal", "em_pe_no_horizontal"])
def test_placa_no_ponto_em_cada_modo(modo, arquivo):
    px, py, formato, inf = 0.44, 0.525, "vertical", DEITADO        # aos 12 s: centro da trilha 1 (x 0,39 a 0,49; y 0,50 a 0,55)
    if modo in ("rosto", "aberto"):
        b = com_placas(enq([[0, 60]], am(0, 60, 0.45) if modo == "rosto" else am(0, 5, 0.45) + [[t, []] for t, _ in am(5, 25)] + am(25, 60, 0.45)))
        d = b["enquadramento"]["decisoes"][0]
        assert d["layout"] == "rosto" and bool(d["abertos"]) == (modo == "aberto")
        ch = int(2160 * d["alt"]) // 2 * 2
        x, y = na_tela(px, py, "rosto" if modo == "rosto" else "cinema", inf, d["alt"], 0.45 * 3840 - int(ch * 9 / 16) // 2 * 2 / 2,
                       min(max(0.4 * 2160 - 0.4 * ch, 0), 2160 - ch))
    elif modo == "cinema":
        b = com_placas(enq([[0, 60]], [], modo="cinema"))
        x, y = na_tela(px, py, "cinema", inf, amp=1.2)
    elif modo == "duplo":
        dois = [[t, [[0.25, 0.4, 0.1], [0.75, 0.4, 0.1]]] for t, _ in am(0, 60)]
        b = com_placas(enq([[0, 60]], dois, modo="duplo"))
        assert b["enquadramento"]["decisoes"][0]["layout"] == "duplo"
        cw = int(2160 * 9 / 8) // 2 * 2
        x, y = (px * 3840 - max(0.25 * 3840 - cw / 2, 0)) / cw, py / 2                                # a pessoa da esquerda, em cima
        xd, yd = (px * 3840 - min(0.75 * 3840 - cw / 2, 3840 - cw)) / cw, 0.5 + py / 2                # e a da direita, embaixo
        if 0 <= xd <= 1:
            assert B.placa_no_ponto(b, "V1", 12.0, xd, yd, inf, formato) == B.placa_no_ponto(b, "V1", 12.0, x, y, inf, formato)
    else:
        b, x, y = com_placas(), px, py
        inf = DEITADO if modo == "horizontal" else EM_PE
        formato = "vertical" if modo == "vertical" else "horizontal"
        if modo == "em_pe_no_horizontal":
            x = 0.5 + (px - 0.5) * (1080 * 9 / 16) / 1920
            assert B.placa_no_ponto(b, "V1", 12.0, 0.05, y, inf, formato) is None                    # fundo desfocado
    r = B.placa_no_ponto(b, "V1", 12.0, x, y, inf, formato)
    assert r == {"video": "V1", "inicio": 10.0, "fim": pytest.approx(20.05), "x": 0.35, "y": 0.5, "w": pytest.approx(0.296), "h": 0.05}
    assert r == B.placa_no_ponto(b, "V1", 12.0, x, y, inf, formato, copia=1)
    assert B.placa_no_ponto(b, "V1", 25.0, x, y, inf, formato) is None and B.placa_no_ponto(b, "V1", 12.0, x, 0.02, inf, formato) is None
    # ignorar tira a trilha inteira, e só ela: a vizinha dentro da caixa e a de outra hora continuam borradas
    c = {"base": {"V1": b}, "placas_ignoradas": [r]}
    antes = {t for a in B.areas_gravadas(dict(c, placas_ignoradas=[]), "V1", arquivo, 0.0, 60.0) for t in a["trilhas"]}
    assert antes == {1, 2, 3} and {t for a in B.areas_gravadas(c, "V1", arquivo, 0.0, 60.0) for t in a["trilhas"]} == {2, 3}
    # sem a base (o render procura de novo), a ignorada com hora não solta placa de outra hora
    livre = {"video": "V1", "x": 0.35, "y": 0.5, "w": 0.3, "h": 0.05}
    assert not editor_render._ignorada(dict(livre, inicio=30, fim=35), [r]) and editor_render._ignorada(dict(livre, inicio=12, fim=13), [r])


def test_placa_no_ponto_sem_enquadramento_gravado():
    assert B.placa_no_ponto(com_placas(), "V1", 12.0, 0.5, 0.5, DEITADO, "vertical") is None
    assert B.placa_no_ponto({}, "V1", 12.0, 0.44, 0.525, DEITADO, "horizontal") is None


def test_assinaturas_so_mudam_quando_precisa_refazer():
    e = enq([[0, 180]], am(0, 100, 0.3) + am(100, 180, 0.7), [100.0], dur=180)
    pl = [marca(0, 180), placa(10, 20, trilha=1), placa(55, 70, x=70, trilha=2), placa(150, 160, x=20, trilha=3)]
    c = {"formato": "vertical", "manter_tudo": True, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 180}],
         "falas": {"V1": [[1.0, 1.4, "caralho", 1], [90.0, 90.4, "mano", 1]]}, "base": {"V1": {"enquadramento": e, "placas": pl}}}
    cfg = {"bipe_palavrao": True, "desfocar_placas": True}

    def todas(c, cfg=cfg):
        return [B.assinatura("V1", a, b, c, cfg) for a, b in B.dividir(180)] + [B.assinatura_som("V1", c, cfg)]

    def mudou(**k):
        return [i for i, (x, y) in enumerate(zip(todas(c), todas(dict(c, **k)))) if x != y]
    assert len(set(todas(c))) == 4 and mudou() == []
    assert mudou(trechos=[{"id": "t1", "video": "V1", "inicio": 5, "fim": 50}], riscos=[{"video": "V1", "inicio": 1, "fim": 1.4}],
                 edicoes=[{"tipo": "texto", "texto": "x", "video": "V1", "inicio": 1, "fim": 2}, {"tipo": "zoom", "video": "V1", "inicio": 1, "fim": 2}],
                 legenda_trocas=[{"video": "V1", "inicio": 1, "fim": 2, "de": "a", "para": "b"}], aparencia={"legenda": {"cor": "#FF0000"}},
                 desfoques=[{"video": "V1", "inicio": 1, "fim": 2, "x": 0, "y": 0, "w": 0.1, "h": 0.1}], volumes=[{"x": 1}], legendas=False) == []

    def nao_e(t, s):
        return {"placas_ignoradas": [B.placa_no_ponto(dict(c["base"]["V1"], enquadramento=dict(e, formato="horizontal")), "V1", s,
                                                      t, 0.525, dict(DEITADO, dur=180), "horizontal")]}
    assert mudou(**nao_e(0.45, 15)) == [0] and mudou(**nao_e(0.75, 60)) == [0, 1] and mudou(**nao_e(0.25, 155)) == [2]
    outra = enq([[0, 180]], am(0, 100, 0.3) + am(100, 180, 0.6), [100.0], dur=180)          # só o plano do fim mudou
    assert mudou(base={"V1": {"enquadramento": outra, "placas": pl}}) == [1, 2]
    assert mudou(formato="horizontal") == [0, 1, 2] == mudou(modo="cinema")
    assert mudou(falas={"V1": [[1.0, 1.4, "caramba", 1]]}) == [3] == mudou(ocultar_liberado=[{"video": "V1", "inicio": 0.96}])
    assert todas(c, dict(cfg, limpar_audio=False))[3] != todas(c)[3]
    assert len(set(todas({}))) == 4                                                       # sem base ainda: não falha


def test_chave_de_placa_do_canal_vale_na_base():
    corte = {"formato": "vertical", "trechos": []}
    lig, des = {"desfocar_placas": True}, {"desfocar_placas": False}
    assert B.assinatura("V1", 0, 60, corte, lig) != B.assinatura("V1", 0, 60, corte, des)
    assert B._borra_placas({}, None) and B._borra_placas({}, lig) and not B._borra_placas({}, des)      # sem configuração, protege
    assert B.assinatura_som("V1", corte, {"bipe_palavrao": True}) != B.assinatura_som("V1", corte, {"bipe_palavrao": False})


def test_area_na_origem_e_a_volta_da_caixa():
    deitado, em_pe = dict(DEITADO, dur=20), {"dur": 20, "fps": 30, "w": 1080, "h": 1920}
    cinema = {"enquadramento": {"formato": "vertical", "modo": "cinema"}, "placas": []}
    # sem recorte (mesma proporção): a caixa é a mesma
    igual = B.area_na_origem({"enquadramento": {}}, 5, {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}, deitado, "horizontal")
    assert igual == {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}
    assert B.area_na_origem({}, 5, {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}, em_pe, "vertical") == igual
    # cinema: uma área da origem levada ao quadro do projeto volta a ela; a que passa da imagem é aparada; no fundo, nada
    from types import SimpleNamespace
    from cortes_app import renderizar as R
    fw, fh, yb = R._geo_cinema(1080, 1920, SimpleNamespace(largura=1920, altura=1080, vertical=False), R.AMP_CINEMA_MANUAL)
    ida = {"x": (0.4 * fw - (fw - 1080) / 2) / 1080, "y": (yb + 0.3 * fh) / 1920, "w": 0.2 * fw / 1080, "h": 0.25 * fh / 1920}
    c = B.area_na_origem(cinema, 5, ida, deitado, "vertical")
    assert all(abs(c[k] - v) < 0.002 for k, v in {"x": 0.4, "y": 0.3, "w": 0.2, "h": 0.25}.items())
    tudo = B.area_na_origem(cinema, 5, {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, deitado, "vertical")
    assert tudo["y"] == 0.0 and tudo["h"] == 1.0
    assert B.area_na_origem(cinema, 5, {"x": 0.4, "y": 0.0, "w": 0.2, "h": 0.05}, deitado, "vertical") is None
    # a ida (placa_no_ponto usa a mesma conta) e a volta batem, também no recorte do rosto
    e = enq([[0, 20]], am(0, 20, 0.3), [], dur=20)
    r = B.area_na_origem({"enquadramento": e}, 5, {"x": 0.25, "y": 0.4, "w": 0.5, "h": 0.2}, deitado, "vertical")
    p0 = B._para_a_origem({"enquadramento": e}, 5, 0.25, 0.4, deitado, "vertical")
    assert abs(r["x"] - p0[0]) < 1e-4 and abs(r["y"] - p0[1]) < 1e-4 and 0 < r["w"] < 0.5
    for ruim in ({}, {"x": 0.1, "y": 0.1, "w": 0, "h": 1}, {"x": "a", "y": 0, "w": 1, "h": 1}):
        assert B.area_na_origem(cinema, 5, ruim, deitado, "vertical") is None


def _base(x=0.4, pl=(), modo="auto", desvio=(), alt=0.85, olho=0.4, corta=None):
    """Uma base[V] de 60 s com o recorte em x (e x + d nos pedaços de `desvio` = [(de, ate, d)])."""
    pts = [[k / 5, x + sum(d for a, b, d in desvio if a <= k / 5 < b)] for k in range(301)]
    ds = [{"de": 0.0, "ate": 60.0, "layout": "rosto", "fixo": False, "alt": alt, "rosto_min": 0.0, "abertos": [], "olhos": {"meio": olho},
           "centros": {"meio": pts}}]
    if corta:
        ds = [dict(ds[0], ate=corta), dict(ds[0], de=corta, layout="cinema")]
    return {"enquadramento": {"versao": B.VERSAO, "video": "V1", "tam": 500, "dur": 60.0, "w": 1920, "h": 1080, "formato": "vertical",
                              "modo": modo, "cobre": [[0, 60]], "amostras": [[p[0], [[p[1], olho, 0.1]]] for p in pts], "trocas": [],
                              "decisoes": ds}, "placas": [marca(0, 60), *pl]}


def test_quase_igual():
    cfg = {"desfocar_placas": True}

    def q(antes, agora, c=cfg, de=0.0, ate=30.0):
        return B.quase_igual("V1", de, ate, antes, agora, c)
    assert q(_base(), _base()) and q(_base(), _base(0.408)) and not q(_base(), _base(0.415))
    assert q(_base(), _base(desvio=[(10, 11, 0.2)])) and not q(_base(), _base(desvio=[(10, 13, 0.2)]))       # 5% de 30 s = 1,5 s
    assert q(_base(), _base(desvio=[(40, 50, 0.2)])) and not q(_base(), _base(desvio=[(40, 50, 0.2)]), ate=60.0)
    assert not q(_base(), _base(alt=1.0)) and not q(_base(), _base(corta=20.0)) and not q(_base(), _base(modo="rosto"))
    assert not q(_base(), _base(pl=[placa(5, 6)])) and q(_base(), _base(pl=[placa(5, 6)]), {"desfocar_placas": False})
    for ruim in (None, {}, {"enquadramento": None}, {"enquadramento": _base()["enquadramento"]}):
        assert not q(_base(), ruim) and not q(ruim, _base())


def test_pedaco_feito_com_a_base_de_antes(arquivo, monkeypatch):
    """O arquivo feito na 1ª volta serve enquanto a decisão nova quase não muda a imagem."""
    cfg = {"desfocar_placas": True}
    antes, perto, longe = _base(), _base(0.405), _base(0.5)
    monkeypatch.setattr(B, "_info", lambda c: type("I", (), {"duracao": 60.0}))
    feito = {}
    monkeypatch.setattr(B, "_ja_pronto", lambda d, chave: chave == feito["chave"])

    def c(b, **k):
        return {"formato": "vertical", "base": {"V1": b}, **k}
    feito["chave"] = B._chave(B._id_arquivo(arquivo), True, 0, 900, B.assinatura("V1", 0, 30, c(antes), cfg))

    def vale(b, com=None, **k):
        return B.pedaco_valido(arquivo, "V1", 0, 30, c(b, **k), cfg, "x.mp4", com)
    assert vale(antes) and vale(antes, antes) and not vale(perto) and vale(perto, antes) and not vale(longe, antes)
    # "não é placa" depois de feito: o borrão mudou, o arquivo não serve
    ruim = _base(pl=[placa(5, 6)])
    feito["chave"] = B._chave(B._id_arquivo(arquivo), True, 0, 900, B.assinatura("V1", 0, 30, c(ruim), cfg))
    solta = [{"video": "V1", "x": 0.4, "y": 0.5, "w": 0.1, "h": 0.05, "inicio": 0, "fim": 9}]
    assert vale(_base(0.405, pl=[placa(5, 6)]), ruim) and not vale(_base(0.405, pl=[placa(5, 6)]), ruim, placas_ignoradas=solta)
