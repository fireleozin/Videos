"""Destaq Cut: busca no acervo, arquivo seguro de um item, lugar na tela e volume (destaq/acervo e midia_item)."""
import json
import subprocess
import sys
import wave

import numpy as np
import pytest

from conftest import APP
from cortes_app import config, efeitos, efeitos_prontos, legendas, memes
from cortes_app.destaq import acervo, midia_item


def _meme(mid, nome, tags, tipo="som", status="a_conferir", baixado=True, proprio=False, dur=2.0):
    return {"id": mid, "nome": nome, "titulo": "", "tipo": tipo, "tags": tags, "duracao": dur, "baixado": baixado,
            "arquivo_url": f"/api/memes/{mid}/arquivo?v=1" if baixado else None, "status": status, "proprio": proprio,
            "baixando": None}


@pytest.fixture
def cheio(monkeypatch):
    """Biblioteca de mentira: não toca na pasta dados/ nem mede som."""
    lista = [_meme("r1", "Risada do vilão", ["risada"]), _meme("r2", "Gargalhada boa", ["risada"], status="aprovado"),
             _meme("r3", "Risada minha", ["risada"], proprio=True, status="aprovado"),
             _meme("r4", "Risada proibida", ["risada"], status="fora"),
             _meme("r5", "Risada de longe", ["risada"], baixado=False),
             _meme("v1", "Vine boom", ["choque"]), _meme("s1", "Grito", ["choque"]),
             _meme("d1", "Cha-ching", ["dinheiro"]), _meme("f1", "Trombone", ["fail"]),
             _meme("g1", "Gato confuso", ["confusao"], tipo="imagem")]
    monkeypatch.setattr(memes, "biblioteca", lambda: {"memes": lista})
    monkeypatch.setattr(efeitos_prontos, "itens", lambda: [
        {"id": "p1", "nome": "Moeda caindo", "categoria": "sons", "duracao": 1.0, "arquivo_url": "/x", "baixado": True,
         "etiquetas": ["dinheiro", "moeda"], "status": "a_conferir", "proprio": False, "modo": "som", "fundo": None,
         "baixando": None},
        {"id": "p2", "nome": "Moeda ruim", "categoria": "sons", "duracao": 1.0, "arquivo_url": "/x", "baixado": True,
         "etiquetas": ["dinheiro", "moeda"], "status": "fora", "proprio": False, "modo": "som", "fundo": None,
         "baixando": None}])
    monkeypatch.setattr(midia_item, "ganho_item", lambda x: -3.0)
    return lista


def _refs(r, onde="opcoes"):
    return [o["ref"] for o in r[onde]]


def test_modulos_puros_no_topo():
    """Vão rodar no celular: importar não pode trazer numpy, cv2 nem o resto do app."""
    cod = ("import sys; import cortes_app.destaq.acervo, cortes_app.destaq.midia_item; "
           "print([m for m in sys.modules if m.split('.')[0] in ('numpy','cv2','psutil','anthropic','PIL')])")
    r = subprocess.run([sys.executable, "-c", cod], capture_output=True, text=True, cwd=APP, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "[]", r.stdout + r.stderr


@pytest.mark.parametrize("q,etiqueta,primeiros", [
    ("risadinha", "risada", {"r3"}), ("RISADAS!!", "risada", {"r3"}), ("kkkkkk", "risada", {"r3"}),
    ("rizada", "risada", {"r3"}), ("uma gargalhada", "risada", {"r2"}),
    ("som de dinheiro", "dinheiro", {"d1", "p1"}), ("dinheirinho", "dinheiro", {"d1", "p1"}),
    ("grana", "dinheiro", {"d1", "p1"}), ("moeda", "dinheiro", {"p1"}),
    ("vine boom", "choque", {"v1"}), ("que susto", "choque", {"v1", "s1"}), ("deu ruim", "fail", {"f1"}),
    ("quando ele caiu", "fail", {"f1"}), ("gatinho", None, {"g1"}), ("confusão", "confusao", {"g1"}),
])
def test_acha_por_nome_etiqueta_e_giria(cheio, q, etiqueta, primeiros):
    r = acervo.buscar(q)
    assert r["etiqueta"] == etiqueta and r["opcoes"] and r["opcoes"][0]["ref"] in primeiros, r


def test_formato_do_contrato(cheio):
    r = acervo.buscar("risada")
    assert set(r) == {"q", "etiqueta", "opcoes", "para_baixar", "reserva", "enviar"} and r["enviar"] is True
    assert set(r["opcoes"][0]) == {"origem", "ref", "nome", "midia", "dur", "url", "ganho_db"}
    assert len(r["opcoes"]) == 3 and _refs(r, "para_baixar") == ["r5"]
    assert r["reserva"][0]["origem"] == "emoji" and r["reserva"][0]["ref"] == "chorando_de_rir"
    json.dumps(r)
    vazio = acervo.buscar("abacaxi")
    assert not (vazio["opcoes"] or vazio["para_baixar"] or vazio["reserva"] or vazio["etiqueta"])


def test_recusado_nunca_aparece_usado_desce_proprio_sobe(cheio):
    for q in ("risada", "risada proibida", "moeda ruim", "moeda"):
        r = acervo.buscar(q, limite=50)
        assert not {"r4", "p2"} & set(_refs(r) + _refs(r, "para_baixar"))
    assert _refs(acervo.buscar("risada")) == ["r3", "r1", "r2"]
    for usados in (["r3"], ["meme/r3"], [("meme", "r3")], [{"origem": "meme", "ref": "r3"}]):
        assert _refs(acervo.buscar("risada", usados=usados)) == ["r1", "r2", "r3"]


def test_filtro_de_midia_e_emoji(cheio):
    assert all(o["midia"] == "som" for o in acervo.buscar("dinheiro", midia="som")["opcoes"])
    assert _refs(acervo.buscar("emoji de fogo")) == ["fogo"]
    assert _refs(acervo.buscar("figurinha de risada"))[:2] == ["risada", "chorando_de_rir"]
    assert {o["midia"] for o in acervo.buscar("som de risada", limite=9)["reserva"]} <= {"som"}
    assert _refs(acervo.buscar("uma seta apontando")) == ["seta"] and _refs(acervo.buscar("whoosh")) == ["whoosh"]


def test_biblioteca_com_problema_nao_derruba(monkeypatch):
    def erro():
        raise memes.ArquivoPreso("preso")
    monkeypatch.setattr(memes, "biblioteca", erro)
    monkeypatch.setattr(efeitos_prontos, "itens", lambda: 1 / 0)
    assert _refs(acervo.buscar("dinheiro"), "reserva") == ["dinheiro", "ding"]


def test_emojis_e_sons_da_lista_existem_no_app():
    assert {p.stem for p in config.EMOJIS.glob("*.png")} == set(acervo.EMOJIS)
    from cortes_app import animacoes, sfx
    assert set(sfx.NOMES) == set(acervo.SONS_APP) and set(acervo.FALA_ANIMACAO) == set(animacoes.POR_ID)
    for d in acervo.ASSUNTOS.values():
        assert all(r in (acervo.EMOJIS if o == "emoji" else acervo.SONS_APP) for o, r in d["app"])
        assert d.get("vizinho", "risada") in acervo.ASSUNTOS


# ---------------------------------------------------------------- arquivo de um item
@pytest.mark.parametrize("ref", ["../config", "..\\config", "C:\\x", "C:x", "/etc/passwd", "a/b", "", ".", "..",
                                 "pop.wav", "x\x00", "pop\n", "a" * 65, None])
def test_caminho_nao_foge_da_pasta(ref):
    for o in acervo.ORIGENS + ("arquivo", "../x", "", None):
        assert acervo.caminho(o, ref) is None and acervo.info(o, ref) is None


def test_caminho_e_info(app_isolado):
    assert acervo.caminho("som", "pop").name == "pop.wav" and acervo.caminho("emoji", "fogo").name == "fogo.png"
    assert acervo.caminho("som", "fogo") is None and acervo.caminho("emoji", "nao_tem") is None
    memes.pasta_arquivos().mkdir(parents=True, exist_ok=True)
    (memes.pasta_arquivos() / "m1.m4a").write_bytes(b"x")
    memes._mudar("m1", proprio=True, nome="Meu", tipo="som", arquivo="m1.m4a", tags=["risada"], status="aprovado")
    memes._mudar("m2", proprio=True, nome="Fugiu", tipo="som", arquivo="../estado.json", tags=[], status="aprovado")
    assert acervo.caminho("meme", "m1") == memes.pasta_arquivos().resolve() / "m1.m4a"
    assert acervo.caminho("meme", "m2") is None
    ficha = acervo.info("meme", "m1")
    assert ficha["estado"] == "pronto" and ficha["nome"] == "Meu" and ficha["ganho_db"] == midia_item.GANHO_SEM_MEDIDA
    assert acervo.info("meme", "m2")["estado"] == "falta" and acervo.info("meme", "nunca") is None
    memes._mudar("m1", status="fora")
    assert acervo.caminho("meme", "m1") is None and acervo.info("meme", "m1")["estado"] == "fora"


# ---------------------------------------------------------------- lugar
TELAS = [(1080, 1920), (1920, 1080), (540, 960)]
MEME = {"origem": "meme", "midia": "video", "pos": {"modo": "auto"}}


@pytest.mark.parametrize("ow,oh", TELAS)
@pytest.mark.parametrize("rosto", [(0.5, 0.40, 0.12), (0.5, 0.25, 0.10), (0.3, 0.5, 0.15), (0.7, 0.33, 0.12), None])
@pytest.mark.parametrize("origem,midia,modo", [("meme", "video", "auto"), ("emoji", "imagem", "auto"),
                                               ("meme", "imagem", "auto")])
def test_auto_nao_cobre_rosto_legenda_nem_botoes(ow, oh, rosto, origem, midia, modo):
    item = {"origem": origem, "midia": midia, "pos": {"modo": modo}}
    rostos = [rosto] if rosto else []
    p = midia_item.lugar(item, ow, oh, rostos, [])
    assert midia_item.cobre(item, p, ow, oh, rostos) == []
    meia = p["larg_pct"] / 2
    assert meia <= p["x_pct"] <= 100 - meia


def test_auto_desvia_do_que_ja_esta_na_tela():
    ocupado = [(0, 1080, 200, 800)]
    p = midia_item.lugar(MEME, 1080, 1920, [], ocupado)
    assert midia_item.cobre(MEME, p, 1080, 1920, [], ocupado) == []
    assert p == midia_item.lugar(MEME, 1080, 1920, [], ocupado)            # mesma entrada, mesmo lugar


def test_sem_lugar_livre_poupa_o_rosto():
    cheio = [(0, 1080, 0, 1920)]
    p = midia_item.lugar(MEME, 1080, 1920, [(0.5, 0.45, 0.12)], cheio)
    assert "rosto" not in midia_item.cobre(MEME, p, 1080, 1920, [(0.5, 0.45, 0.12)], cheio)


def test_posicao_da_mao_nunca_muda():
    rosto = [(0.5, 0.4, 0.2)]
    for pos in ({"modo": "livre", "x_pct": 50, "y_pct": 40, "larg_pct": 77.7},
                {"modo": "livre", "x_pct": 0, "y_pct": 100, "larg_pct": 5},
                {"modo": "auto", "x_pct": 12.5, "y_pct": 33, "larg_pct": 30}):
        p = midia_item.lugar(dict(MEME, pos=pos), 1080, 1920, rosto, [(0, 1080, 0, 1920)])
        assert p == {k: pos[k] for k in ("x_pct", "y_pct", "larg_pct")}
    assert "rosto" in midia_item.cobre(MEME, {"x_pct": 50, "y_pct": 40, "larg_pct": 40}, 1080, 1920, rosto)


@pytest.mark.parametrize("ow,oh", TELAS)
def test_alta_media_baixa_e_tela_cheia(ow, oh):
    ys = [midia_item.lugar({"origem": "emoji", "midia": "imagem", "pos": {"modo": m}}, ow, oh, [], [])["y_pct"]
          for m in ("alta", "media", "baixa")]
    assert ys == sorted(ys) and ys[0] < 34 < ys[1]
    cheia = {"x_pct": 50.0, "y_pct": 50.0, "larg_pct": 100.0}
    assert midia_item.lugar({"origem": "pronto", "midia": "video"}, ow, oh, [], []) == cheia


def test_zona_de_rosto_igual_a_da_legenda():
    rostos = [(0.5, 0.4, 0.12), (0.2, 0.7, 0.02)]
    assert np.allclose(midia_item._zonas(rostos, 1080, 1920), legendas.zonas_rosto(rostos, 1080, 1920))


# ---------------------------------------------------------------- volume
def _tom(arq, dur, amp, sr=48000):
    t = np.arange(int(dur * sr)) / sr
    with wave.open(str(arq), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        x = (amp * np.sin(2 * np.pi * 997 * t) * 32767).astype("<i2")
        w.writeframes(np.stack([x, x], 1).tobytes())


def test_ganho_item(app_isolado, monkeypatch, tmp_path):
    arq = tmp_path / "som açaí.wav"
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: arq)
    item = {"origem": "meme", "ref": "x", "midia": "som"}
    _tom(arq, 2.0, 0.1)                                   # seno estéreo a -20 dBFS = -20 LUFS
    assert midia_item.ganho_item(item) == pytest.approx(1.0, abs=0.2)
    assert midia_item.ganho_item(dict(item, volume_db=-3)) == pytest.approx(-2.0, abs=0.2)
    assert midia_item.ganho_item(dict(item, volume_db=12)) == pytest.approx(13.0, abs=0.2)     # soma por cima, inteiro
    assert midia_item.ganho_item(dict(item, volume_db=-30)) == pytest.approx(-29.0, abs=0.2)
    assert midia_item.ganho_item(dict(item, volume_db=40)) == midia_item.ganho_item(dict(item, volume_db=12))
    assert midia_item.ganho_item(dict(item, volume_db=-60)) == midia_item.MUDO_DB
    assert midia_item.ganho_item(dict(item, volume_db="nan", mudo=True)) == pytest.approx(1.0, abs=0.2)
    # medido uma vez só, também depois de reabrir o app; arquivo trocado é medido de novo
    chamadas = []
    real = midia_item._medir
    monkeypatch.setattr(midia_item, "_medir", lambda a: chamadas.append(a) or real(a))
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    midia_item.ganho_item(item)
    assert not chamadas
    _tom(arq, 2.5, 0.5)
    assert midia_item.ganho_item(item) == pytest.approx(-13.0, abs=0.2) and len(chamadas) == 1
    _tom(arq, 0.2, 0.1)                                   # curto demais para a medida comum: ainda assim tem número
    assert 1.0 < midia_item.ganho_item(item) <= 6.0


def test_info_midia(app_isolado, tmp_path):
    d = tmp_path / "trab"
    d.mkdir()
    pede = lambda item, avisos=None: midia_item.info_midia(item, d, 540, 960, 1.0, 30, avisos)   # noqa: E731
    assert pede({"origem": "emoji", "ref": "fogo"})["tipo"] == "imagem"
    assert pede({"origem": "emoji", "ref": "fogo"})["modo"] == "alfa"
    som = pede({"origem": "som", "ref": "pop"})
    assert som["tipo"] == som["modo"] == "som" and som["tem_audio"]
    memes.pasta_arquivos().mkdir(parents=True, exist_ok=True)
    (memes.pasta_arquivos() / "m1.mp4").write_bytes(b"estragado" * 100)
    memes._mudar("m1", proprio=True, nome="Meu", tipo="video", arquivo="m1.mp4", tags=[], status="aprovado")
    avisos = []
    assert pede({"origem": "meme", "ref": "m1", "nome": "Meu"}, avisos) is None
    assert pede({"origem": "meme", "ref": "nao_tem"}, avisos) is None
    assert pede({"origem": "animacao", "ref": "contador_rs", "nome": "R$ subindo"}, avisos) is None
    assert ["não abriu" in avisos[0], "não está neste PC" in avisos[1], "valor em reais" in avisos[2]] == [True] * 3
    seta = pede({"id": "i/../7", "origem": "animacao", "ref": "seta", "params": {"x_pct": 20, "y_pct": 30}})
    assert seta["tipo"] == "alfa" and seta["caminho"].startswith(str(d)) and not seta["tem_audio"]


def test_ganho_dos_sons_do_app():
    for n in acervo.SONS_APP:
        assert midia_item.ganho_item({"origem": "som", "ref": n}) == efeitos.GANHO_SFX[n]
    assert midia_item.ganho_item({"origem": "emoji", "ref": "fogo", "volume_db": 5}) == 0.0


# ---------------------------------------------------------------- tempo das músicas
def test_musica_atravessa_corte_e_acompanha_cena_movida():
    inf = [{"video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 10.0)]},
           {"video": "V1", "orig_a": 20.0, "offset": 10.0, "ints": [(0.0, 5.0), (6.0, 10.0)]},
           {"video": "V2", "orig_a": 0.0, "offset": 19.0, "ints": [(0.0, 5.0)]},
           {"video": "V1", "orig_a": 40.0, "offset": 24.0, "ints": [(0.0, 5.0)]}]
    f = midia_item.pedacos_montados
    assert f(inf, "V1", 5, 22) == [(5.0, 12.0)]            # cena cortada no meio: segue sem buraco
    assert f(inf, "V1", 15, 28) == [(10.0, 17.0)]          # o começo dela foi cortado: entra no que sobrou
    assert f(inf, "V1", 25, 42) == [(15.0, 19.0), (24.0, 26.0)]
    assert f(inf, "V1", 11, 19) == [] and f(inf, "V9", 0, 9) == []


INF = [{"video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 10.0)]},          # V1: 0-10 e 20-30; V2: 5-15
       {"video": "V1", "orig_a": 20.0, "offset": 10.0, "ints": [(0.0, 10.0)]},
       {"video": "V2", "orig_a": 5.0, "offset": 20.0, "ints": [(0.0, 10.0)]},
       {"video": "V1", "orig_a": 0.0, "offset": 30.0, "ints": [(0.0, 5.0)], "copia": 1}]


@pytest.mark.parametrize("m,esperado", [
    ({"inteiro": True}, [(0.0, 35.0)]), ({}, [(0.0, 35.0)]),
    ({"video": "V1", "inicio": 4, "fim": 8}, [(4.0, 8.0)]),                            # a cópia não toca de novo
    ({"video": "V1", "inicio": 15, "fim": 25}, [(10.0, 15.0)]),                         # começo cortado
    ({"video": "V1", "inicio": 5, "fim": 15}, [(5.0, 10.0)]),                           # fim cortado
    ({"video": "V1", "inicio": 11, "fim": 19}, []),                                     # tudo cortado
    ({"video": "V1", "inicio": 25, "video_fim": "V2", "fim": 10}, [(15.0, 25.0)]),      # dois vídeos
    ({"video": "V1", "inicio": 12, "video_fim": "V2", "fim": 10}, [(10.0, 25.0)]),      # começo cortado
    ({"video": "V1", "inicio": 40, "video_fim": "V2", "fim": 10}, [(20.0, 25.0)]),      # depois do que sobrou do V1
    ({"video": "V1", "inicio": 25, "video_fim": "V2", "fim": 2}, [(15.0, 20.0)]),       # fim cortado: até a emenda
    ({"video": "V2", "inicio": 10, "video_fim": "V1", "fim": 5}, [(25.0, 30.0)]),       # ordem trocada: até o fim do V2
    ({"video": "V9", "inicio": 1, "video_fim": "V2", "fim": 10}, [(20.0, 25.0)]),       # o V1 saiu inteiro
    ({"video": "V9", "inicio": 1, "video_fim": "V8", "fim": 10}, []),
])
def test_faixas_da_musica(m, esperado):
    assert midia_item.faixas_da_musica(m, INF, 35.0) == esperado


# ---------------------------------------------------------------- arquivo do projeto (gravação da pessoa)
def test_arquivo_so_de_dentro_do_projeto(tmp_path):
    proj = tmp_path / "projeto é este"
    (proj / "gravações").mkdir(parents=True)
    fala = proj / "gravações" / "fala 1.wav"
    fala.write_bytes(b"x")
    (proj / "destaq.json").write_text("{}")
    (tmp_path / "fora.wav").write_bytes(b"x")
    assert acervo.caminho("arquivo", "gravações/fala 1.wav", proj) == fala.resolve()
    assert acervo.caminho("arquivo", "gravações/fala 1.wav") is None
    for ref in ("destaq.json", "../fora.wav", "gravações/../../fora.wav", "/etc/x.wav", "C:/x.wav",
                "a\\b.wav", "", None, "gravações", "nao_tem.wav", str(tmp_path / "fora.wav")):
        assert acervo.caminho("arquivo", ref, proj) is None, ref
    try:
        (proj / "atalho.wav").symlink_to(tmp_path / "fora.wav")
    except OSError:                                    # Windows sem permissão de atalho
        return
    assert acervo.caminho("arquivo", "atalho.wav", proj) is None


def test_mesmo_ganho_na_busca_na_ficha_e_no_video(app_isolado, monkeypatch, tmp_path):
    """O número que a prévia recebe é o que vai para a mistura do vídeo pronto."""
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    memes.pasta_arquivos().mkdir(parents=True, exist_ok=True)
    _tom(memes.pasta_arquivos() / "m1.wav", 1.0, 0.3)
    memes._mudar("m1", proprio=True, nome="Risada nova", tipo="som", arquivo="m1.wav", tags=["risada"],
                status="aprovado")
    inf = [{"video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 10.0)]}]
    achado = acervo.buscar("risada nova")["opcoes"][0]
    for vol in (0, -4, 30):
        itens = [dict(achado, tipo="midia", video="V1", inicio=1.0, fim=2.0, volume_db=vol),
                 {"tipo": "midia", "video": "V1", "inicio": 4, "fim": 5, "origem": "som", "ref": "ding", "midia": "som",
                  "volume_db": vol}]
        mist = efeitos.Mistura(10.0)
        midia_item.por_som(mist, {"edicoes": itens}, inf, [], {}, tmp_path)
        assert [i[3] for i in mist.itens] == [midia_item.ganho_item(i) for i in itens]
    assert achado["ganho_db"] == acervo.info("meme", "m1")["ganho_db"] == midia_item.ganho_item(achado)


# ---------------------------------------------------------------- crítico: volume, pedaço certo, busca honesta
@pytest.mark.parametrize("amp,auto", [(0.002, 6.0), (0.9, -18.1)])
def test_cada_db_pedido_vale(app_isolado, monkeypatch, tmp_path, amp, auto):
    """Som muito fraco ou muito forte: o ajuste automático tem teto, o pedido da pessoa não some."""
    arq = tmp_path / "x.wav"
    _tom(arq, 1.0, amp)
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, p=None: arq)
    g = [midia_item.ganho_item({"origem": "meme", "ref": "x", "midia": "som", "volume_db": v})
         for v in (0, 6, 12, -6, -30)]
    assert g[0] == pytest.approx(auto, abs=0.2) and np.allclose(np.diff([g[4], g[3], g[0], g[1], g[2]]), [24, 6, 6, 6])


def _item(ini, fim, **mais):
    return dict({"video": "V1", "inicio": ini, "fim": fim}, **mais)


def test_item_no_pedaco_certo_e_na_emenda():
    j = midia_item.janela_item
    um = [{"id": "t1", "video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 10.0)]},
          {"id": "t2", "video": "V1", "orig_a": 2.0, "offset": 10.0, "ints": [(0.0, 3.0)], "copia": 1}]
    assert j(_item(3, 4), um, 13) == (3.0, 4.0) and j(_item(3, 4, trecho="t2", copia=1), um, 13) == (11.0, 12.0)
    assert j(_item(3, 4, copia=1), um, 13) == (11.0, 12.0)
    assert j(_item(3, 4, trecho="-"), um, 13) is None and j(_item(3, 4, trecho="t9"), um, 13) is None
    corte = [{"id": "t1", "video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 5.0)]},
             {"id": "t2", "video": "V1", "orig_a": 8.0, "offset": 5.0, "ints": [(0.0, 7.0)]}]
    assert j(_item(7.5, 9.5), corte, 12) == (5.0, 7.0)                # começo cortado: entra na emenda, inteiro
    assert j(_item(4.9, 12), corte, 12) == (4.9, 12)                  # quem tem o começo ganha da sobra maior
    assert j(_item(6, 7), corte, 12) is None and j(_item(20, 22), corte, 12) is None
    risco = [{"video": "V1", "orig_a": 0.0, "offset": 0.0, "ints": [(0.0, 5.0), (8.0, 15.0)]}]
    assert j(_item(7.5, 9.5), risco, 12) == (5.0, 7.0) and j(_item(6, 7), risco, 12) is None


def test_mesmo_pedaco_que_a_tela_mostra():
    """Itens e cortes sorteados pelo ops de verdade: o instante do vídeo cai no pedaço de ops.trecho_do_item."""
    import random
    from cortes_app.destaq import ops
    sorte = random.Random(5)
    for _ in range(60):
        proj = ops.novo_projeto("p", videos=[{"id": "V1", "nome": "a.mp4", "dur": 30.0}])
        a = round(sorte.uniform(0, 27), 2)
        pedidos = [{"op": "midia.inserir", "video": "V1", "inicio": a, "fim": a + 2.5, "origem": "meme", "ref": "x",
                    "midia": "som"}]
        for _k in range(3):
            c = round(sorte.uniform(0, 26), 2)
            pedidos.append({"op": "trecho.cortar", "video": "V1", "inicio": c,
                            "fim": round(c + sorte.uniform(0.5, 4), 2)})
        c = round(sorte.uniform(0, 26), 2)
        pedidos.append({"op": "trecho.copiar", "video": "V1", "inicio": c, "fim": c + 3, "antes_de": None})
        proj = ops.executar(proj, pedidos, "mao")["projeto"]
        em, inf = 0.0, []
        for k, t in enumerate(proj["trechos"]):
            inf.append({"video": "V1", "orig_a": t["inicio"], "offset": em, "oi": k,
                        "ints": [(0.0, t["fim"] - t["inicio"])]})
            em += t["fim"] - t["inicio"]
        item = proj["itens"][0]
        com = midia_item._com_pedaco(inf, proj)
        jan, tela = midia_item.janela_item(item, com, em), ops.trecho_do_item(proj, item)
        assert (jan is None) == (tela is None), (item, proj["trechos"])
        if jan:
            x = next(x for x in com if x["id"] == tela["id"])
            assert x["offset"] - 1e-3 <= jan[0] < x["offset"] + tela["fim"] - tela["inicio"]


def _nomes(q):
    r = acervo.buscar(q)
    return [o["nome"] for o in r["opcoes"] + r["para_baixar"]], r


@pytest.mark.parametrize("q,etiqueta", [
    ("cara, bota uma risada", "risada"), ("cara põe um som de dinheiro aqui", "dinheiro"), ("cara de bravo", "raiva"),
    ("cara de susto", "choque"), ("nossaaa", "choque"), ("se fudeu", "fail"), ("foguinho", "fogo"),
    ("risda", "risada"), ("sutso", "choque"), ("errrou", "fail"),
    ("vuush", "transicao"), ("swosh", "transicao"),
    ("cri cri cri", "grilo"), ("grilinho", "grilo"), ("carinho", "amor"), ("som de sustu", "choque"),
    ("dinhero", "dinheiro"), ("caixa registadora", "dinheiro"), ("buzina de caminhao", "buzina")])
def test_busca_entende_o_jeito_de_falar(app_isolado, q, etiqueta):
    assert acervo.buscar(q)["etiqueta"] == etiqueta


@pytest.mark.parametrize("q", ["freada", "pneu cantando", "tiro", "noite", "sirene de policia", "windows desligando",
                               "caro demais", "cara de paisagem",
                               "coroa", "cadeira", "parede", "caminho", "ferro", "bolsa",
                               "tela preta"])
def test_sem_resultado_honesto(app_isolado, q):
    achou, r = _nomes(q)
    assert not achou and not r["reserva"] and r["etiqueta"] is None, r


def test_buzina_so_traz_buzina(app_isolado):
    achou, _ = _nomes("buzina de caminhão")
    assert achou and achou[0] == "Buzina de carro" and all("uzina" in n for n in achou)
    assert all("rilo" in n or "ricket" in n for n in _nomes("cri cri")[0][:3])


def test_arquivo_com_dois_pontos_seguidos_no_nome(tmp_path):
    (tmp_path / "a..b.wav").write_bytes(b"x")
    assert acervo.caminho("arquivo", "a..b.wav", tmp_path).name == "a..b.wav"
    assert acervo.caminho("arquivo", "a..b.wav/", tmp_path) is None
    assert acervo.caminho("arquivo", "../a.wav", tmp_path) is None


def test_erro_do_windows_e_vento(app_isolado):
    assert all("windows error" in n.lower() for n in _nomes("erro do windows")[0][:2])
    r = acervo.buscar("tipo um vento passando")
    assert r["para_baixar"] and all(o["midia"] == "som" for o in r["para_baixar"])


# ---------------------------------------------------------------- texto vazio: tudo que já está neste PC
def test_texto_vazio_lista_o_que_esta_no_pc(cheio):
    for vazio in ("", "   ", None, " ?! "):
        r = acervo.buscar(vazio)
        assert r["etiqueta"] is None and r["para_baixar"] == r["reserva"] == [] and r["enviar"] is True
        refs = _refs(r)
        assert refs[0] == "r3" and refs[1] == "r2"                      # da pessoa, depois aprovado
        assert not {"r4", "p2", "r5"} & set(refs)                       # recusado e não baixado nunca
        assert {"pop", "fogo", "seta", "p1", "v1"} <= set(refs) and all("ganho_db" in o for o in r["opcoes"])
    for m in acervo.MIDIAS:
        lista = acervo.buscar("", midia=m)["opcoes"]
        assert lista and {o["midia"] for o in lista} == {m}
    assert _refs(acervo.buscar("", usados=["r3"]))[-1] == "r3"


def test_texto_vazio_ate_60_e_mede_uma_vez(app_isolado, monkeypatch):
    memes.pasta_arquivos().mkdir(parents=True, exist_ok=True)
    est = {"versao": 1, "memes": {}}
    for k in range(70):
        _tom(memes.pasta_arquivos() / f"m{k}.wav", 0.5, 0.1)
        est["memes"][f"m{k}"] = {"proprio": True, "nome": f"Som {k}", "tipo": "som", "arquivo": f"m{k}.wav", "tags": [],
                                 "status": "aprovado", "duracao": 0.5}
    memes._gravar_estado(est)
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)
    medidas, real = [], midia_item._medir
    monkeypatch.setattr(midia_item, "_medir", lambda a: medidas.append(a) or real(a))
    r = acervo.buscar("", midia="som")
    assert len(r["opcoes"]) == 60 and len(medidas) == 60
    assert all(o["ganho_db"] == pytest.approx(1.0, abs=0.3) for o in r["opcoes"])
    monkeypatch.setattr(midia_item, "_MEDIDAS", None)                    # abriu o app de novo: vale o que está gravado
    assert acervo.buscar("", midia="som") == r and len(medidas) == 60
