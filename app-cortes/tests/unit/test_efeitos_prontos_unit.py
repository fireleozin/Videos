"""1.5.0 sem FFmpeg: assinatura dos arquivos (tipo real), estrutura até o fim (dados grudados), caminhos perigosos
de zip, a lista curada (hosts e licenças), animações em ASS, logo (tamanho/posição do guia) e tempos automáticos."""
import json
import struct

import pytest

from cortes_app import animacoes, config, efeitos_prontos as ep, extras_corte, seguranca_midia as seg


def atomo(tipo: bytes, corpo: bytes) -> bytes:
    return struct.pack(">I", 8 + len(corpo)) + tipo + corpo


MP4_MINIMO = atomo(b"ftyp", b"isom\x00\x00\x02\x00isomiso2") + atomo(b"moov", b"\x00" * 40) + atomo(b"mdat", b"\x11" * 300)


def test_assinaturas():
    assert seg.tipo_pela_assinatura(b"MZ\x90\x00" + b"\x00" * 60) == "exe"
    assert seg.tipo_pela_assinatura(b"\x7fELF" + b"\x00" * 20) == "elf"
    assert seg.tipo_pela_assinatura(b"PK\x03\x04" + b"\x00" * 20) == "compactado"
    assert seg.tipo_pela_assinatura(MP4_MINIMO[:64]) == "mp4"
    assert seg.tipo_pela_assinatura(b"\x89PNG\r\n\x1a\n" + b"\x00" * 8) == "png"
    assert seg.tipo_pela_assinatura(b"ID3\x04\x00\x00" + b"\x00" * 10) == "mp3"
    assert seg.tipo_pela_assinatura(b"OggS\x00\x02" + b"\x00" * 30) == "ogg"
    assert seg.tipo_pela_assinatura(b"RIFF\x24\x00\x00\x00WAVEfmt ") == "wav"
    assert seg.tipo_pela_assinatura(b"\x1a\x45\xdf\xa3" + b"\x00" * 8) == "webm"
    assert seg.tipo_pela_assinatura(b"<html><script>alert(1)</script>") == "script"
    assert seg.tipo_pela_assinatura(b"@echo off\r\ndel *.*") == "script"
    assert seg.tipo_pela_assinatura(b"#!/bin/sh\nrm -rf /") == "script"


def test_mp4_com_dados_grudados_no_fim(tmp_path):
    bom = tmp_path / "a.mp4"
    bom.write_bytes(MP4_MINIMO)
    assert seg.bytes_sobrando(bom, "mp4") == 0
    ruim = tmp_path / "b.mp4"
    ruim.write_bytes(MP4_MINIMO + b"MZ" + b"\x00" * 500)          # um "executável" grudado depois do vídeo
    assert seg.bytes_sobrando(ruim, "mp4") == 502
    cortado = tmp_path / "c.mp4"
    cortado.write_bytes(MP4_MINIMO[:-50])
    with pytest.raises(seg.Reprovado, match="cortado"):
        seg.bytes_sobrando(cortado, "mp4")


def test_exe_disfarcado_reprovado_antes_do_ffprobe(tmp_path):
    exe = tmp_path / "video.mp4"
    exe.write_bytes(b"MZ\x90\x00\x03" + b"\x00" * 4000)
    with pytest.raises(seg.Reprovado, match="programa do Windows"):
        seg.conferir(exe, antivirus=False)


def test_extensoes_perigosas_e_desconhecidas(tmp_path):
    for nome in ("x.exe", "x.bat", "x.ps1", "x.js", "x.zip", "x.lnk", "x.scr", "x.svg"):
        p = tmp_path / nome
        p.write_bytes(b"qualquer coisa")
        with pytest.raises(seg.Reprovado, match="executável|script|compactado"):
            seg.conferir(p, antivirus=False)
    p = tmp_path / "x.docx"
    p.write_bytes(b"x")
    with pytest.raises(seg.Reprovado, match="não é aceito"):
        seg.conferir(p, antivirus=False)


def test_tamanho_fora_da_lista(tmp_path):
    p = tmp_path / "a.mp4"
    p.write_bytes(MP4_MINIMO)
    with pytest.raises(seg.Reprovado, match="tamanho não bate"):
        seg.conferir(p, tamanho_esperado=len(MP4_MINIMO) * 3, antivirus=False)
    with pytest.raises(seg.Reprovado, match="grande demais"):
        seg.conferir(p, limite=100, antivirus=False)


def test_defender_fora_do_windows_pula_sem_quebrar(tmp_path, monkeypatch):
    monkeypatch.setattr(seg, "_mpcmdrun", lambda: None)
    r = seg.escanear_defender(tmp_path / "x.mp4")
    assert r["rodou"] is False and r["ameaca"] is False and r["texto"]


def test_zip_slip_nomes():
    assert ep._seguro_no_zip("pasta/som.mp3") == "pasta/som.mp3"
    assert ep._seguro_no_zip("./a/./b.png") == "a/b.png"
    for ruim in ("../fora.mp4", "a/../../fora.mp4", "/etc/passwd", "C:\\Windows\\x.mp4", "C:x.mp4",
                 "..\\..\\fora.mp4", "\\\\servidor\\x.mp4", "a/b:stream.mp4"):
        assert ep._seguro_no_zip(ruim) is None, ruim


def test_lista_curada_hosts_e_licencas():
    d = json.loads((config.BASE / "efeitos_prontos" / "lista.json").read_text(encoding="utf-8"))
    hosts = set(d["seguranca"]["hosts_permitidos"])
    assert len(d["itens"]) == 87
    for i in d["itens"]:
        url, _ = ep._url_escolhida(i)
        assert ep.conferir_url(url) in hosts
        assert i["licenca"] in ("CC0 1.0 (domínio público)", "Mixkit Stock Video Free License")
        assert ep.TIPO_PARA_CATEGORIA[i["tipo"]] in ep.CATEGORIAS


def test_url_fora_da_lista_recusada(app_isolado):
    for url in ("http://assets.mixkit.co/videos/1/1-720.mp4", "https://evil.example.com/a.mp4",
                "https://assets.mixkit.co/videos/1/setup.exe", "https://user:x@assets.mixkit.co/a.mp4",
                "https://assets.mixkit.co:8443/a.mp4"):
        with pytest.raises(seg.Reprovado):
            ep.conferir_url(url)


def test_animacoes_geram_eventos():
    for a in animacoes.CATALOGO:
        ev = animacoes.eventos(a["id"], 1.0, animacoes.dur_padrao(a["id"], 8.0), 1080, 1920,
                               {"valor": 412.5, "x_pct": 70, "y_pct": 60})
        assert ev and all(x.startswith("Dialogue:") for x in ev), a["id"]
    assert animacoes.eventos("contador_rs", 0, 2, 1080, 1920, {}) == []          # sem valor: não desenha
    assert animacoes.eventos("nao_existe", 0, 2, 1080, 1920, {}) == []
    assert animacoes._valor_rs(1008.69) == "R$ 1.008,69" and animacoes._valor_rs(340) == "R$ 340"
    # horizontal (16:9) também
    assert animacoes.eventos("moldura_rec", 0, 3, 1920, 1080, {})


def test_logo_no_guia():
    lg = extras_corte.logo_cfg({"logo": {"mostrar": True, "largura_pct": 40, "opacidade_pct": 10, "posicao": "x"}})
    assert lg["largura_pct"] == 18 and lg["opacidade_pct"] == 70 and lg["posicao"] == "sup_dir"
    for pos in ("sup_esq", "sup_dir"):
        x, y, lado = extras_corte.geometria_logo(dict(lg, posicao=pos), 1080, 1920)
        assert lado <= 0.18 * 1080 + 1e-6
        assert 60 <= x and x + lado <= 1080 - 60 + 1e-6 and 230 <= y and y + lado <= 1440
    assert extras_corte.logo_cfg({})["mostrar"] is False                       # desligada por padrão


def test_tempos_automaticos_respeitam_comeco_e_fim():
    t = extras_corte._primeiro_livre([0.5, 10.0], 2.0, 30.0, [], 3.0)
    assert t == 10.0
    assert extras_corte._primeiro_livre([29.0], 2.0, 30.0, [], 3.0) == 3.0       # sem candidato: o primeiro livre
    assert extras_corte._primeiro_livre([], 2.0, 6.0, [], 3.0) is None           # não cabe
    assert extras_corte._valor_do_popup({"texto": "R$ 1.008,69"}) == pytest.approx(1008.69)
    assert extras_corte._valor_do_popup({"texto": "R$ 2 mil"}) == 2000


# ---------------------------------------------------------------- crítico visual 1.6: lugar livre e gancho
AP = {"legenda": {"pos_y_pct": 68}, "titulo": {"pos_y_pct": 19}}


def _caixa_y(eid, y, params=None):
    w, a, b = animacoes.caixa(eid, 1080, 1920, params)
    return y - a, y + b, w


def test_curte_e_segue_desvia_do_rosto_e_da_legenda():
    from cortes_app import legendas
    # rosto grande no meio (olhos ~0,45H, boca ~0,58H): a faixa testa-boca cobre ~0,37-0,63 da altura
    rostos = [(t / 5, [(0.5, 0.5, 0.12)]) for t in range(0, 100)]
    lug = extras_corte.Lugares(AP, 1080, 1920, rostos, gancho_ate=4.0, total=21.0)
    t, y = lug.colocar(16.4, 2.5, animacoes.caixa("curte_segue", 1080, 1920), "baixo")
    a, b, w = _caixa_y("curte_segue", y)
    zonas = legendas.zonas_rosto(rostos[0][1], 1080, 1920)
    assert all(b <= z[2] or a >= z[3] for z in zonas), (y, zonas)
    assert b <= lug.legenda[0] or a >= lug.legenda[1]
    assert w >= 1.35 * 7.6 * 64 * 0.99                          # ~1,4x maior que o selo antigo


def test_troca_para_close_no_meio_da_animacao():
    """Plano aberto (rosto pequeno no alto) até 5,5 s; depois um close que ocupa quase a tela toda até o fim:
    a animação pedida em 4,5 s nunca fica em cima do rosto (espera ou fica de fora)."""
    from cortes_app import legendas
    rostos = [(t / 5, [(0.5, 0.30, 0.05)] if t / 5 < 5.5 else [(0.5, 0.5, 0.30)]) for t in range(0, 60)]
    lug = extras_corte.Lugares(AP, 1080, 1920, rostos, gancho_ate=3.0, total=12.0)
    r = lug.colocar(4.5, 3.0, animacoes.caixa("curte_segue", 1080, 1920), "baixo")
    if r is not None:
        t, y = r
        a, b, _ = _caixa_y("curte_segue", y)
        for tt, rs in rostos:
            if t - 0.3 <= tt <= t + 3.3:
                assert all(b <= z[2] or a >= z[3] for z in legendas.zonas_rosto(rs, 1080, 1920)), (t, y, tt)
    # close do começo ao fim: fica de fora
    lug2 = extras_corte.Lugares(AP, 1080, 1920, [(t / 5, [(0.5, 0.5, 0.30)]) for t in range(0, 60)], 3.0, 12.0)
    assert lug2.colocar(4.5, 3.0, animacoes.caixa("curte_segue", 1080, 1920), "baixo") is None


def test_densidade_no_maximo_2_itens_alem_da_legenda():
    lug = extras_corte.Lugares(AP, 1080, 1920, [], gancho_ate=4.2, total=30.0, popups=[{"t": 6.0}])
    lug.registrar(0.0, 30.0)                                    # outro item no vídeo todo (ex.: selo)
    caixa = animacoes.caixa("contador_rs", 1080, 1920, {"valor": 340})
    # pedido em 1 s: o gancho e o REC já são 2; depois, o pop-up de 6 s a 7,8 s; não há janela até 7,2 s: fica de fora
    assert lug.colocar(1.0, 2.4, caixa, "alto") is None
    t, y = lug.colocar(3.0, 1.5, caixa, "alto")                 # cabe entre o fim do gancho e o pop-up
    assert 4.2 <= t and t + 1.5 <= 6.0 + 1e-6, t
    assert max(lug.lotacao(x, x + 0.01) for x in [i / 10 for i in range(300)]) <= 2
    # tudo ocupado por mais de 3 s: fica de fora
    lug2 = extras_corte.Lugares(AP, 1080, 1920, [], gancho_ate=0.0, total=30.0)
    lug2.registrar(0, 30)
    lug2.registrar(0, 30)
    assert lug2.colocar(5.0, 2.0, None) is None


def test_contador_nao_fica_sob_o_gancho():
    lug = extras_corte.Lugares(AP, 1080, 1920, [], gancho_ate=4.5, total=30.0)
    t, y = lug.colocar(2.0, 2.4, animacoes.caixa("contador_rs", 1080, 1920, {"valor": 340}), "alto")
    a, b, _ = _caixa_y("contador_rs", y, {"valor": 340})
    assert t >= 4.5 or a >= lug.gancho[1] or b <= lug.gancho[0], (t, a, b, lug.gancho)


def test_animacao_do_editor_espera_o_gancho():
    lug = extras_corte.Lugares(AP, 1080, 1920, [], gancho_ate=3.0, total=12.0)
    extras_corte._CTX.lugares, extras_corte._CTX.avisos = lug, []
    try:
        t0, t1, e = extras_corte.ajustar_animacao_editor({"efeito": "moldura_rec", "id": "r"}, 0.0, 11.5)
        assert e["_params_anim"]["texto_desde"] == 3.0
        t0, t1, e = extras_corte.ajustar_animacao_editor({"efeito": "contador_rs", "id": "c", "valor": 340}, 0.7, 3.1)
        y = e["_params_anim"]["y"]                                # REC só conta depois do gancho: lugar livre já
        w, a_, b_ = animacoes.caixa("contador_rs", 1080, 1920, {"valor": 340})
        assert t0 <= 0.7 + 1.5 and (t0 >= 3.0 or y - a_ >= lug.gancho[1] or y + b_ <= lug.gancho[0])
        t0, t1, e = extras_corte.ajustar_animacao_editor({"efeito": "seta", "id": "s"}, 1.0, 3.0)
        assert t0 >= 3.0
    finally:
        extras_corte._CTX.lugares = None


def test_rec_esconde_texto_durante_o_gancho():
    ev = animacoes.eventos("moldura_rec", 0.0, 8.0, 1080, 1920, {"texto_desde": 4.2})
    textos = [e for e in ev if "REC" in e.split(",,")[-1] or ":00:0" in e.split(",,")[-1]]
    assert textos and all(e.split(",")[1] >= "0:00:04.20" for e in textos)


def test_seta_manual_no_gancho_espera(tmp_path):
    corte = {"extras": [{"uid": "a", "tipo": "animacao", "id": "seta", "quando": 1.0}]}
    entradas, filtros = [], []
    r = extras_corte.aplicar(corte, AP, {}, total=20.0, W=1080, H=1920, ow=540, oh=960, fps=30,
                             pasta=tmp_path, info_trechos=[], popups=[], reacoes=[],
                             tit_ate=4.0, entradas=entradas, filtros=filtros, atual="[cv]", n_ent=1)
    assert r.usados and r.usados[0]["t"] >= 4.2


def test_contador_no_maximo_1_5_s_depois_do_valor():
    lug = extras_corte.Lugares(AP, 1080, 1920, [], gancho_ate=0.0, total=30.0, popups=[{"t": 5.0}])
    lug.registrar(0, 30)                                        # já há 1 item; o pop-up de 5 a 6,8 s faz 2
    caixa = animacoes.caixa("contador_rs", 1080, 1920, {"valor": 340})
    assert lug.colocar(5.0, 2.4, caixa, espera_max=extras_corte.ESPERA_VALOR) is None   # 6,8 s > 5 + 1,5: fica de fora
    r = lug.colocar(10.0, 2.4, caixa, espera_max=extras_corte.ESPERA_VALOR)
    assert r and r[0] <= 11.5


def _ass_legenda_alta(pasta):
    """Close: a legenda subiu para y≈510 (desviando do rosto) entre 9 e 11,5 s."""
    from cortes_app import legendas
    txt = ("[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\nStyle: Leg,Inter Black,88,&H00FFFFFF,"
           "&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,8,0,5,0,0,0,1\n\n[Events]\n")
    for a, b, w in ((9.0, 9.8, "TCHAU"), (9.8, 10.6, "CHEGANDO"), (10.6, 11.5, "MOSTRO")):
        txt += f"Dialogue: 1,{legendas._ts(a)},{legendas._ts(b)},Leg,,0,0,0,,{{\\an5\\pos(540,510)}}{w}\n"
    (pasta / "legendas.ass").write_text(txt, encoding="utf-8")
    return pasta / "legendas.ass"


def test_animacao_nunca_em_cima_da_legenda_que_subiu(tmp_path):
    from cortes_app.renderizar import _caixas_ass
    ass = _ass_legenda_alta(tmp_path)
    # rosto do close no meio: os lugares de baixo estão no rosto; o de cima (0,27) é onde a legenda subiu
    rostos = [(t / 5, [(0.5, 0.55, 0.16)]) for t in range(0, 80)]
    lug = extras_corte.Lugares(AP, 1080, 1920, rostos, gancho_ate=2.0, total=16.0)
    res = extras_corte.Resultado(atual="[v]", n_ent=1, popups=[])
    res.anims = [{"id": "curte_segue", "t": 9.0, "dur": 2.5, "params": {"y": 510}}]
    res.usados = [{"id": "curte_segue", "t": 9.0}]
    res.lugares, res.pasta = lug, tmp_path
    extras_corte.conferir_legenda(res, ass, 16.0)
    w, acima, abaixo = animacoes.caixa("curte_segue", 1080, 1920)
    for a in res.anims:
        y = a["params"]["y"]
        for b in _caixas_ass(ass, a["t"], a["t"] + a["dur"], 1080, 1920):
            assert not (min((1080 + w) / 2, b[1]) > max((1080 - w) / 2, b[0]) and min(y + abaixo, b[3]) > max(y - acima, b[2]))
    assert res.anims or any("legenda" in x for x in res.avisos)
    assert (tmp_path / "animacoes.ass").is_file()


def test_animacao_do_editor_desvia_da_legenda(tmp_path):
    from cortes_app.renderizar import _caixas_ass
    ass = _ass_legenda_alta(tmp_path)
    lug = extras_corte.Lugares(AP, 1080, 1920, [], gancho_ate=2.0, total=16.0)
    extras_corte._CTX.lugares, extras_corte._CTX.avisos, extras_corte._CTX.pasta = lug, [], tmp_path
    try:
        r = extras_corte.ajustar_animacao_editor({"efeito": "curte_segue", "id": "c"}, 9.0, 11.5)
        assert r is not None
        t0, t1, e = r
        y = e["_params_anim"]["y"]
        w, acima, abaixo = animacoes.caixa("curte_segue", 1080, 1920)
        for b in _caixas_ass(ass, t0, t1, 1080, 1920):
            assert not (min(y + abaixo, b[3]) > max(y - acima, b[2]))
    finally:
        extras_corte._CTX.lugares = extras_corte._CTX.pasta = None
