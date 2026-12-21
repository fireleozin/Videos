"""Rodada 1.4.1 (decisões de 15/12 no CLAUDE.md): opções por canal (bipe no palavrão, placas, atraso da narração,
gíria na transcrição), palavrão bipado pelo "ocultar", placas desde o 1º quadro, previsão com placas, marcas do
criador garantidas, vistas da GoPro por canal e câmera, pacote do canal, celular (o dia todo e a corrida do servidor),
legenda "branca" como padrão do Danilo e a Regra 0 dos temporários."""
import json
import re
import time
from pathlib import Path

import pytest

from cortes_app import canal_opcoes, config


def pal(ini, fim, txt):
    ws = txt.split()
    d = (fim - ini) / len(ws)
    return [[round(ini + k * d, 2), round(ini + k * d + d * 0.9, 2), w, 0.95] for k, w in enumerate(ws)]


# ---------------------------------------------------------------- opções por canal
def test_opcoes_do_canal_padrao_e_migracao():
    from cortes_app import canais
    assert canal_opcoes.todas({"canais": [{"id": "danilo"}]}, "danilo")["bipe_palavrao"] is False   # nada pelo id
    antigo = {"canais": [{"id": "danilo"}, {"id": "outro"}], "desfocar_placas": True}
    canais.migrar(antigo)
    assert canal_opcoes.valor(antigo, "outro", "desfocar_placas") is True    # migração do antigo geral
    cfg = {"canais": [{"id": "danilo"}, {"id": "outro"}]}
    canais.migrar(cfg)              # 1.7.2: PC antigo migrado
    assert canal_opcoes.todas(cfg, "danilo") == {"bipe_palavrao": True, "desfocar_placas": True,
                                                 "atraso_narracao_s": 0.3, "giria_transcricao": True,
                                                 "hora_algarismo": True, "ocultar_nomes": True}
    assert canal_opcoes.valor(cfg, "outro", "bipe_palavrao") is False
    assert canal_opcoes.valor(cfg, "outro", "desfocar_placas") is False
    cfg["canais"][0]["bipe_palavrao"] = False
    assert canal_opcoes.aplicar({**cfg}, "danilo")["bipe_palavrao"] is False


def test_cfg_do_lote_leva_as_opcoes_do_canal(app_isolado):
    from cortes_app import pipeline
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    assert cfg["bipe_palavrao"] and cfg["desfocar_placas"] and cfg["atraso_narracao_s"] == 0.3
    lote = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {"desfocar_placas": False, "bipe_palavrao": False}})
    assert lote["desfocar_placas"] is False and lote["bipe_palavrao"] is False      # a escolha do lote vale mais


# ---------------------------------------------------------------- palavrão com bipe pelo "ocultar"
def _video(palavras):
    return {"id": "V1", "caminho": "x.mp4", "transcricao": {"duracao": 30, "palavras": palavras,
                                                             "segmentos": [{"ini": palavras[0][0], "fim": palavras[-1][1],
                                                                            "texto": " ".join(w[2] for w in palavras)}]}}


def test_palavrao_entra_no_ocultar_quando_o_canal_liga():
    from cortes_app import heuristica
    ws = pal(1.0, 6.0, "tarde pra caralho mano e carai que dia")
    v = _video(ws)
    c = {"trechos": [{"video": "V1", "inicio": 0.5, "fim": 6.5}]}
    heuristica._ocultar(c, {"V1": v}, {"bipe_palavrao": True, "canal": "danilo"})
    pal_itens = [x for x in c["ocultar"] if x["motivo"] == "palavrao"]
    assert [x["texto"] for x in pal_itens] == ["caralho", "carai"]
    assert all(x["acao"] == "bipar" and x["fim"] - x["inicio"] < 1.0 for x in pal_itens)
    c2 = {"trechos": [{"video": "V1", "inicio": 0.5, "fim": 6.5}]}
    heuristica._ocultar(c2, {"V1": v}, {"bipe_palavrao": False, "canal": "outro"})
    assert not [x for x in c2["ocultar"] if x["motivo"] == "palavrao"]


def test_render_mascara_o_palavrao_e_aceita_o_motivo():
    from cortes_app import renderizar as rend
    assert rend._mascarar_palavrao("caralho,", {}) == "c*ralho,"
    assert rend._mascarar_palavrao("Carai!", {}) == "C*rai!"
    itens = rend._itens_ocultar({"ocultar": [{"video": "V1", "inicio": 1.0, "fim": 1.5, "motivo": "palavrao"}]})
    assert itens == [(1.0, 1.5, "palavrao", "V1", "bipar")]          # sem "acao": o motivo decide (bipar)
    # liberado na revisão ("Tirar bipe"): sai
    assert rend._itens_ocultar({"ocultar": [{"video": "V1", "inicio": 1.0, "fim": 1.5, "motivo": "palavrao",
                                             "acao": "bipar"}],
                                "ocultar_liberado": [{"video": "V1", "inicio": 1.0, "acao": "bipar"}]}) == []


# ---------------------------------------------------------------- placas
def test_placa_borrada_antes_e_depois_da_deteccao():
    from cortes_app import placas
    dets = [{"t": 10.0, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.03, "nota": 0.8},
            {"t": 10.25, "x": 0.405, "y": 0.6, "w": 0.1, "h": 0.03, "nota": 0.8},
            {"t": 10.5, "x": 0.41, "y": 0.6, "w": 0.1, "h": 0.03, "nota": 0.8}]
    tr = placas.trilhas(dets, 0.5)          # (1.6: a caixa segue a placa em pedaços; as pontas ficam seguras)
    assert min(t["inicio"] for t in tr) <= 10.0 - 1.5 and max(t["fim"] for t in tr) >= 10.5 + 1.5
    # detector melhor: só as pontas de cada placa crescem (as caixas do meio continuam coladas)
    seq = [{"inicio": 5.0, "fim": 6.0, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.03, "n": 4},
           {"inicio": 5.9, "fim": 7.0, "x": 0.41, "y": 0.6, "w": 0.1, "h": 0.03, "n": 4}]
    est = placas.estender_pontas(seq)
    assert est[0]["inicio"] == pytest.approx(5.0 - placas.ANTES_DEPOIS) and est[0]["fim"] == 6.0
    assert est[1]["inicio"] == 5.9 and est[1]["fim"] == pytest.approx(7.0 + placas.ANTES_DEPOIS)


def test_detector_simples_le_2_quadros_por_segundo(app_isolado, monkeypatch, tmp_path):
    from cortes_app import placas
    vistos = []
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    monkeypatch.setattr(placas, "detectar", lambda c, a, b, passo, inf=None, **k: vistos.append(passo) or [])
    arq = tmp_path / "v.mp4"
    arq.write_bytes(b"x")
    placas.placas_do_trecho(str(arq), 0, 10)
    assert vistos == [placas.PASSO_CV] and placas.PASSO_CV <= 0.5


def test_placa_tem_altura_maxima_no_detector_simples():
    import numpy as np
    from cortes_app import placas
    img = np.full((540, 960, 3), 200, np.uint8)         # quadro liso: nada; e uma faixa alta (tela) não vira placa
    img[100:300, 300:700] = 255
    assert placas.detectar_quadro(img) == []


def test_previsao_soma_as_placas(app_isolado):
    from cortes_app import previsao
    sem = previsao.estimar(10, "cortes", placas=False)
    com = previsao.estimar(10, "cortes", placas=True)
    assert any(e["etapa"] == "placas" for e in com["etapas"]) and (com["render_s"] or 0) > (sem["render_s"] or 0)
    arq = config.DADOS / previsao.ARQ
    linhas = [json.dumps({"etapa": "renderizando", "segundos": 300, "minutos_video": 10, "modo": "cortes",
                          "placas": True}) for _ in range(2)]
    arq.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    aprendido = previsao.estimar(10, "cortes", placas=True)
    assert not any(e["etapa"] == "placas" for e in aprendido["etapas"])      # o histórico já inclui as placas


# ---------------------------------------------------------------- marcas do criador
def test_hilight_sempre_vira_sugestao():
    from cortes_app import heuristica
    v = {"id": "V1", "hilights": [100.0], "transcricao": {"palavras": pal(200, 201, "marca essa aí")},
         "gravado_em": "2026-12-14T10:00:00"}
    cands = [{"trechos": [{"video": "V1", "inicio": 90.0, "fim": 99.0}], "pontos": 3},
             {"trechos": [{"video": "V1", "inicio": 195.0, "fim": 205.0}], "pontos": 1},
             {"trechos": [{"video": "V1", "inicio": 10.0, "fim": 20.0}], "pontos": 9}]
    escolhidos, extras = [cands[2]], []
    heuristica._garantir_marcas([v], cands, escolhidos, extras)
    assert cands[0] in extras and cands[0]["_marcado"] == {"tempo": 100.0, "hora": "10:01", "tipo": "hilight"}
    assert cands[1] in extras and cands[1]["_marcado"]["tipo"] == "falado"
    # marca já dentro de um corte escolhido: nada a mais
    extras2 = []
    heuristica._garantir_marcas([v], cands, [cands[0], cands[1]], extras2)
    assert extras2 == []


# ---------------------------------------------------------------- vistas da GoPro por canal e câmera
def test_vistas_da_ultima_vez(app_isolado, monkeypatch, tmp_path):
    from cortes_app import config, vistas_canal
    cfg = config.carregar()                    # 1.7.2: canal de lote que não existe vira o legado; os dois existem
    cfg["canais"] = [{"id": "danilo", "nome": "Danilo"}, {"id": "outro", "nome": "Outro"}]
    config.salvar(cfg)
    ref = tmp_path / "GH010580.MP4"
    ref.write_bytes(b"x")
    monkeypatch.setattr(vistas_canal, "camera", lambda c: "GoPro HD8")
    dados = {"canal": "danilo", "videos": [{"id": "V1", "caminho": str(ref)}]}
    vistas = {"estrada": {"video": "V1", "caminho": str(ref), "tempo": 3.0, "x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5}}
    assert vistas_canal.lembrar("danilo", dados, vistas) == 1
    novo = {"canal": "danilo", "videos": [{"id": "V1", "caminho": str(tmp_path / "GH010590.MP4"), "vertical": False}],
            "opcoes": {}}
    assert vistas_canal.aplicar_no_lote(novo)
    assert novo["vistas_gopro"]["estrada"]["caminho"] == str(ref) and novo["vistas_origem"]["camera"] == "GoPro HD8"
    outro_canal = dict(novo, canal="outro", vistas_gopro={})
    assert not vistas_canal.aplicar_no_lote(outro_canal)                         # cada canal com as suas
    sem = dict(novo, vistas_gopro={}, opcoes={"vistas_ultima_vez": False})
    assert not vistas_canal.aplicar_no_lote(sem)                                 # o lote pode recusar


# ---------------------------------------------------------------- narração: atraso do canal
def test_atraso_da_narracao_vem_do_canal(app_isolado, tmp_path, monkeypatch):
    from cortes_app import narracao
    p = narracao.plano_bruto(60.0, [(0, 60)], narracao.frases(pal(1, 4, "bom dia rapaziada") + pal(5, 8, "bora rodar")),
                             [], 8.0)
    est = {"tipo": "bruto", "desloc": 0.3, "ancoras": [], "encurtar_silencios": True}
    ctx = {"V": 60.0, "bons": [(0, 60)], "pal_video": [], "linha": [("V1", "x", 0.0, 60.0)], "gente": []}
    p2 = narracao.planejar(est, ctx, {"palavras": pal(1, 4, "bom dia rapaziada") + pal(5, 8, "bora rodar"),
                                      "duracao": 9})
    assert p2["pecas"][0]["o_ini"] == pytest.approx(p["pecas"][0]["o_ini"] + 0.3)
    assert p2["duracao"] == pytest.approx(p["duracao"] + 0.3, abs=0.01)


# ---------------------------------------------------------------- pacote do canal: o dia mais novo vale
def test_meta_do_dia_vale_a_mais_recente():
    from cortes_app import pacote_canal as pc
    local = {"dias": {"2026-12-13": 300, "2026-12-14": 500}, "dias_em": {"2026-12-13": 100, "2026-12-14": 900},
             "acumulado": 800}
    pacote = {"dias": {"2026-12-13": 350, "2026-12-14": 450, "2026-12-15": 200},
              "dias_em": {"2026-12-13": 200, "2026-12-14": 500, "2026-12-15": 300}, "acumulado": 1000}
    dias, em, acumulado, n = pc.juntar_dias(local, pacote)
    assert dias == {"2026-12-13": 350, "2026-12-14": 500, "2026-12-15": 200}
    assert acumulado == pytest.approx(800 + 50 + 200) and n == 2 and em["2026-12-14"] == 900


def test_pacote_leva_logo_png_e_palavroes(app_isolado):
    from cortes_app import pacote_canal as pc
    config.MARCA.mkdir(parents=True, exist_ok=True)
    import io
    from PIL import Image
    png = io.BytesIO()
    Image.new("RGBA", (300, 120), (255, 0, 0, 255)).save(png, "PNG")
    (config.MARCA / "logo.png").write_bytes(png.getvalue())
    cfg = config.carregar()
    cfg["censura"] = {**config.PADRAO["censura"], "carai": "c*rai"}
    config.salvar(cfg)
    zipb, _ = pc.exportar("danilo")
    (config.MARCA / "logo.png").unlink()
    cfg = config.carregar()
    cfg["censura"] = {"porra": "p*rra"}
    config.salvar(cfg)
    r = pc.importar(zipb)
    assert r["logo_png"] and (config.MARCA / "logo.png").read_bytes().startswith(b"\x89PNG")
    cens = config.carregar()["censura"]
    assert cens["carai"] == "c*rai" and cens["porra"] == "p*rra"


# ---------------------------------------------------------------- celular
def test_celular_servidor_nao_para_com_link_novo(app_isolado, monkeypatch, tmp_path):
    from cortes_app import celular
    monkeypatch.setattr(celular, "ip_da_rede", lambda: "127.0.0.1")
    monkeypatch.setattr(celular, "PORTA", 0)
    arq = tmp_path / "v.mp4"
    arq.write_bytes(b"0" * 100)
    try:
        a = celular.abrir(str(arq), "v")
        g1 = celular._srv["geracao"]
        with celular._trava:                        # o 1º link expirou: o servidor para
            celular._links.clear()
        celular._limpar_expirados()
        assert celular._srv["servidor"] is None
        b = celular.abrir(str(arq), "v")
        g2 = celular._srv["geracao"]
        assert g2 == g1 + 1 and celular._srv["servidor"] is not None
        celular._parar(geracao=g1)                  # o vigia velho nunca para o servidor novo
        assert celular._srv["servidor"] is not None
        celular._parar(so_se_vazio=True)            # e ninguém para o servidor enquanto existe link
        assert celular._srv["servidor"] is not None
        assert a["token"] != b["token"]
    finally:
        with celular._trava:
            celular._links.clear()
        celular._parar()


def test_celular_pagina_do_dia_tem_baixar_e_copiar(tmp_path):
    from cortes_app import celular
    ln = {"dia": "2026-12-15", "itens": [{"titulo": "Corrida <boa>", "horario": "18:00", "descricao": "TEXTO",
                                          "hashtags": "#uber", "comentario": "chuta aí", "nome": "18h corrida.mp4",
                                          "arquivo": str(tmp_path / "a.mp4")}]}
    html = celular.pagina_dia(ln, "/v/abc")
    assert "Baixar o vídeo" in html and html.count("Copiar") >= 3 and "/v/abc/0/arquivo?baixar=1" in html
    assert "Corrida &lt;boa&gt;" in html                       # nada de HTML do título


# ---------------------------------------------------------------- legenda "branca" e gíria
def test_branca_e_o_padrao_do_danilo_e_pinta_dinheiro():
    from cortes_app import legendas as L
    from cortes_app import canais
    m = {"canais": [{"id": "danilo"}], "canal_atual": "danilo"}
    canais.migrar(m)
    assert config.aparencia(m)["legenda"]["estilo"] == "branca"
    ap = config.aparencia(m)
    ap["titulo"]["mostrar"] = False
    import tempfile
    with tempfile.TemporaryDirectory(dir=str(config.DADOS)) as d:
        arq = Path(d) / "l.ass"
        L.gerar_ass(pal(0.5, 3.5, "faturei R$ 300 hoje mano"), 5.0, "", ap, "auto", {}, str(arq))
        ev = [l for l in arq.read_text(encoding="utf-8").splitlines() if l.startswith("Dialogue")]
    assert any("\\fs92" in l for l in ev) and any(L._cor_tag(L.COR_VERDE) in l for l in ev)
    assert any("FATUREI" in l for l in ev)


def test_giria_na_transcricao_so_em_lote_novo(app_isolado, monkeypatch, tmp_path):
    from cortes_app import transcrever
    arq = tmp_path / "v.mp4"
    arq.write_bytes(b"x" * 10)
    prompts = []
    monkeypatch.setattr(transcrever, "_transcrever_agora",
                        lambda c, cfg, nome, progresso=None, hw="", prompt="": prompts.append(prompt) or
                        {"duracao": 1, "segmentos": [], "palavras": []})
    monkeypatch.setattr(transcrever, "suporta_hotwords", lambda: False)
    antigo = {"duracao": 1, "segmentos": [], "palavras": [[0, 1, "nós", 0.9]]}
    config.CACHE.mkdir(parents=True, exist_ok=True)
    chave_velha = transcrever._chave_cache(str(arq), "large-v3-turbo")
    (config.CACHE / f"{chave_velha}.json").write_text(json.dumps(antigo), encoding="utf-8")
    cfg = {"canal": "danilo", "giria_transcricao": True, "jeito_de_falar": {"danilo": "nós=nóis"}}
    # lote que já existe (com a chave gravada): continua com a transcrição dele, sem transcrever de novo
    d = transcrever.transcrever(str(arq), dict(cfg, transcricao_chaves={str(arq): chave_velha}))
    assert d["palavras"][0][2] == "nós" and prompts == []
    # render/prévia sem a chave: o cache serve (nada de Whisper no meio do render)
    assert transcrever.transcrever(str(arq), cfg)["palavras"][0][2] == "nós" and prompts == []
    # análise de lote NOVO: transcreve com o prompt de gíria (+ o jeito de falar), em outra chave
    d = transcrever.transcrever(str(arq), dict(cfg, _transcricao_nova=True))
    assert prompts and "vamo que vamo" in prompts[0] and "nóis" in prompts[0]
    assert d["_chave"] != chave_velha
    # canal sem gíria: o de sempre
    assert transcrever.versao_giria({"canal": "outro", "giria_transcricao": False}) == ""


# ---------------------------------------------------------------- Regra 0
def test_nenhum_temporario_fora_da_pasta_do_app():
    raiz = Path(__file__).resolve().parents[2] / "cortes_app"
    ruins = []
    for p in raiz.glob("*.py"):
        for n, linha in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"tempfile\.(TemporaryDirectory|mkdtemp|NamedTemporaryFile|mkstemp)\((?![^)]*dir=)", linha):
                ruins.append(f"{p.name}:{n}")
    assert not ruins, ruins
    bat = (raiz.parent / "iniciar.bat").read_text(encoding="utf-8", errors="replace")
    for var in ("TEMP", "TMP", "HF_HOME", "XDG_CACHE_HOME", "TORCH_HOME", "NUMBA_CACHE_DIR"):
        assert f'set "{var}=%RAIZ%' in bat, var


def test_lote_antigo_nunca_ganha_giria_por_cima(app_isolado, monkeypatch, tmp_path):
    """Crítico (rodada 2, P1): lote de antes de 14/12 (videos sem transcricao_chave) analisado de novo ("Analisar de
    novo", "Refazer com outro pedido") usa a transcrição antiga do cache, nunca o Whisper de novo."""
    from cortes_app import pipeline, transcrever
    arq = tmp_path / "GH010580.MP4"
    arq.write_bytes(b"x" * 10)
    chamadas = []
    monkeypatch.setattr(transcrever, "_transcrever_agora",
                        lambda *a, **k: chamadas.append(1) or {"duracao": 1, "segmentos": [], "palavras": []})
    for versao in ("coloquial3", "coloquial2", ""):
        config.CACHE.mkdir(parents=True, exist_ok=True)
        (config.CACHE / f"{transcrever._chave_cache(str(arq), 'large-v3-turbo', versao)}.json").write_text(
            json.dumps({"duracao": 1, "segmentos": [], "palavras": [[0, 1, "ANTIGA", 1]]}), encoding="utf-8")
        cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}, "videos": [{"id": "V1", "caminho": str(arq)}]})
        assert cfg["_lote_existente"]
        tr = transcrever.transcrever(str(arq), dict(cfg, _transcricao_nova=True))
        assert tr["palavras"][0][2] == "ANTIGA" and not chamadas
        for f in config.CACHE.glob("*.json"):
            f.unlink()
    # 1ª análise (lote.json ainda sem videos): aí sim, a gíria
    assert not pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}, "videos": []})["_lote_existente"]


def test_logo_do_pacote_reduzida(app_isolado):
    import io
    import zipfile
    from PIL import Image
    from cortes_app import pacote_canal as pc
    b = io.BytesIO()
    Image.new("RGBA", (3000, 1500), (255, 0, 0, 255)).save(b, "PNG")
    dados = {"formato": pc.FORMATO, "versao": 1, "canal": {"id": "x", "nome": "X"}}
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as zz:
        zz.writestr("pacote.json", json.dumps(dados))
        zz.writestr("logo/logo.png", b.getvalue())
        zz.writestr("logo/avatar.png", b.getvalue())
    r = pc.importar(z.getvalue(), trocar_logo=True)
    assert r["logo_png"] and r["logo"]
    assert max(Image.open(config.MARCA / "logo.png").size) <= 800
    assert max(Image.open(config.MARCA / "avatar.png").size) <= 800
