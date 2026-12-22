"""Destaq Cut, onda 1 do motor: nada muda sem os campos novos; "manter tudo", riscos e tempo batem com destaq/tempo.py."""
import copy
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import ensaio_seco as seco  # noqa: E402
from cortes_app import config, editor_render, legendas, midia, pausas, renderizar
from cortes_app.destaq import tempo as T

MOD = (config, midia, renderizar, editor_render)
RETRATO = Path(__file__).parents[1] / "dados" / "destaq" / "igualdade.json.gz"


@pytest.fixture
def videos(app_isolado, tmp_path):
    pasta = tmp_path / "vídeos de ação"            # acento e espaço
    pasta.mkdir()
    return {"V1": seco.clipe(pasta / "GH01 é.mp4"), "V2": seco.clipe(pasta / "em pé.mp4", em_pe=True)}


def projeto(**k):
    return {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "horizontal",
            "tirar_pausas": False, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 20}], "edicoes": [], "riscos": [], **k}


def r(a, b, v="V1"):
    return {"id": "r1", "video": v, "inicio": a, "fim": b, "texto": "x", "ligado": True}


def e(tipo, a, b, v="V1", **k):
    return {"id": "i1", "tipo": tipo, "video": v, "inicio": a, "fim": b, "ligado": True, **k}


# ---------------------------------------------------------------- igualdade
def test_sem_campos_novos_sai_identico_ao_ponto_de_partida(app_isolado, tmp_path, monkeypatch):
    # 1.7.4: em canal que não é de motorista (o deste ensaio), a frase comprida da legenda 16:9 é dividida perto do meio. É a única
    # mudança de legenda desde o 82f0b42; sem ela, o resto tem de sair idêntico
    frases = legendas._frases
    monkeypatch.setattr(legendas, "_frases", lambda *a, equilibrar=False, **k: frases(*a, **k))
    ref = json.loads(gzip.decompress(RETRATO.read_bytes()))
    agora = seco.sem_declaradas(seco.todos(MOD, tmp_path))
    assert agora.keys() == ref.keys()
    for nome in ref:
        for campo in ref[nome]:
            assert agora[nome].get(campo) == ref[nome][campo], f"{nome}: {campo} mudou"


# ---------------------------------------------------------------- render = tempo.py
PROJETOS = {
    "limpo": projeto(),
    "em_pe": projeto(formato="vertical"),
    "dividido": projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 5.5}, {"id": "t2", "video": "V1", "inicio": 5.5, "fim": 20}]),
    "riscos": projeto(riscos=[r(3.0, 3.8), r(10.8, 11.0), r(3.8, 4.25)]),
    "riscos_em_pe": projeto(formato="vertical", trechos=[{"id": "t1", "video": "V2", "inicio": 0.017, "fim": 14.03}], riscos=[r(3.0, 3.45, "V2")]),
    "pausas_aceleradas": projeto(pausas_regra={"jeito": "acelerar", "velocidade": 3.0, "minimo_s": 0.7, "excecoes": []}),
    "pausas_cortadas": projeto(pausas_regra={"jeito": "cortar", "minimo_s": 0.7, "excecoes": []}),
    "congelar": projeto(edicoes=[e("congelar", 5.5, 7, acrescenta=True), e("congelar", 0, 1, acrescenta=True), e("continua", 20, 23)]),
    "velocidade": projeto(edicoes=[e("velocidade", 9, 11, velocidade=16), e("velocidade", 1, 2, velocidade=0.25),
                                   e("velocidade", 14, 18, velocidade=4, rampa=True), e("replay", 12, 13)]),
    "copia": projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 5}, {"id": "t9", "video": "V1", "inicio": 3, "fim": 5},
                              {"id": "t2", "video": "V2", "inicio": 9, "fim": 14}], riscos=[r(3.0, 3.8)],
                     edicoes=[e("velocidade", 3.9, 5, velocidade=2, trecho="t9")]),
    "muitos_cortes": projeto(trechos=[{"id": f"t{k}", "video": "V1", "inicio": k * 1.3, "fim": k * 1.3 + 0.9} for k in range(14)]),
}


@pytest.mark.parametrize("nome", PROJETOS)
def test_render_usa_a_mesma_conta(nome, videos, tmp_path):
    corte = PROJETOS[nome]
    usa = {v: videos[v] for v in sorted({t["video"] for t in corte["trechos"]})}
    res = seco.ensaio(MOD, corte, usa, seco.PALAVRAS, tmp_path)
    infos = {v: {"dur": midia.info(str(p)).duracao} for v, p in usa.items()}
    com_emenda = dict(corte, riscos=res["_corte"]["riscos"])
    t = T.montar_tempo(com_emenda, {v: seco.PALAVRAS for v in usa}, infos, 30)
    assert res["dur"] == pytest.approx(t["total_final"], abs=0.051)
    if "filtro_editor.txt" in res:             # número de quadros de cada passada
        quadros = [int(y) - int(x) for x, y in re.findall(r"\[vs\d+\]trim=start_frame=(\d+):end_frame=(\d+)", res["filtro_editor.txt"])]
        assert quadros == [round((p["ate"] - p["de"]) * 30) for p in t["passadas"]]
    # a imagem montada tem exatamente os quadros do montado (nos projetos com muitos trechos, a soma dos blocos)
    grafo = res["filtro.txt"]
    if "bloco" not in str(res["args"][-1]) and nome != "muitos_cortes":
        soma = sum(float(b) - float(a) for a, b in re.findall(r"\[lv\d+_\d+\]trim=start=([\d.]+):end=([\d.]+)", grafo))
        soma += sum(float(x) for x in re.findall(r"stop_duration=([\d.]+)", grafo))
        assert soma == pytest.approx(t["total_montado"], abs=0.02)
    # legenda: nada passa do fim, e a palavra riscada não aparece
    texto = " ".join(re.sub(r"\{[^}]*\}", "", ln.split(",", 9)[-1]) for ln in res["legendas.ass"].splitlines() if ln.startswith("Dialogue")).lower()
    assert ("caraca" in texto) == (not any(x["inicio"] == 3.0 for x in corte["riscos"]))
    assert "mano" in texto or nome == "riscos" or nome == "muitos_cortes"


def test_nada_automatico_no_projeto(videos, tmp_path):
    cfg = {"sfx_edicao": True, "transicao_capitulos": True, "jcut_edicao": True, "usar_tela_final": True}
    corte = projeto(formato="vertical", titulo_gancho="Gancho", trechos=[
        {"id": "t1", "video": "V1", "inicio": 0, "fim": 8, "capitulo": "Um"}, {"id": "t2", "video": "V1", "inicio": 8, "fim": 20, "capitulo": "Dois"}])
    res = seco.ensaio(MOD, corte, {"V1": videos["V1"]}, seco.PALAVRAS, tmp_path, cfg)
    ef = res["efeitos"]
    assert res["dur"] == pytest.approx(20.0, abs=0.06)
    assert not (ef["popups"] or ef["enfases"] or ef["transicoes"] or ef["sfx"] or ef["emojis"])
    assert "Gancho" not in res["legendas.ass"].replace("Style: Gancho", "") and "stop_duration" not in res["filtro.txt"]


def test_bipe_continua_no_projeto(videos, tmp_path):
    pal = copy.deepcopy(seco.PALAVRAS)
    pal[5][2] = "caralho"
    res = seco.ensaio(MOD, projeto(), {"V1": videos["V1"]}, pal, tmp_path)
    assert res["efeitos"]["ocultos"] and "caralho" not in res["legendas.ass"].lower()


# ---------------------------------------------------------------- vídeo de verdade
def test_video_de_verdade_quadro_a_quadro(app_isolado, tmp_path):
    """O arquivo tem os quadros que tempo.py prometeu, e cada um é o quadro certo da origem. (Volume fora: outro teste.)"""
    fonte = tmp_path / "relogio.mp4"           # 10 barras: o número do quadro da origem em binário
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i",
                    "color=black:s=640x360:r=30:d=20,format=gray,geq=lum='if(mod(floor(N/pow(2,floor(X/64))),2),200,40)',"
                    "format=yuv420p", "-f", "lavfi", "-i",
                    "sine=f=300:r=48000:d=20", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "8", "-c:a", "aac", str(fonte)], check=True)
    corte = projeto(riscos=[r(3.0, 3.8)], pausas_regra={"jeito": "acelerar", "velocidade": 3.0, "minimo_s": 0.7, "excecoes": []},
                    edicoes=[e("velocidade", 9, 11, velocidade=2), e("congelar", 11.5, 12.5, acrescenta=True), e("replay", 12, 13)],
                    legendas=False)
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False})
    saida = tmp_path / "saída.mp4"
    renderizar.renderizar_corte(corte, {"V1": str(fonte)}, {"V1": {"palavras": seco.PALAVRAS, "segmentos": []}}, cfg, tmp_path / "trab",
                                saida, previa=True)
    t = T.montar_tempo(corte, {"V1": seco.PALAVRAS}, {"V1": {"dur": midia.info(str(fonte)).duracao}}, 30)
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(saida), "-vf", "scale=640:360,crop=640:20:0:170,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    q = np.frombuffer(cru, np.uint8).reshape(-1, 20, 640)
    assert len(q) == round(t["total_final"] * 30)
    lido = [sum(int(f[:, 64 * k + 28: 64 * k + 36].mean() > 120) << k for k in range(10)) for f in q]
    som = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(saida), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    assert len(som) / 4 / 48000 == pytest.approx(t["total_final"], abs=0.045)      # o AAC fecha em blocos de 21 ms
    fins = [p["em"] for p in t["passadas"][1:]] + [t["total_final"]]
    conferidos = 0
    for k, n in enumerate(lido):
        p = next(p for p, fim in zip(t["passadas"], fins) if k / 30 < fim - 1e-6)
        if p["vel"] == 3.0 or (p["vel"] == 0.7 and k / 30 < p["em"] + 0.15):
            continue                           # pausa acelerada (rastro mistura quadros) e clarão do começo do replay
        certo = int(T.para_origem(t, k / 30 + 1e-4)["s"] * 30 + 1e-3)
        # no quadro parado, a imagem é o último quadro antes do ponto (1 a menos); em velocidade normal, exato
        parado = any(x.get("parado") and abs(x["ini"] * 30 - certo) < 0.01 for x in t["montagem"])
        assert abs(n - certo) <= (0 if p["vel"] == 1.0 and not parado else 1), (k, n, certo, p)
        conferidos += 1
    assert conferidos > 250


# ---------------------------------------------------------------- emenda e legenda
def test_emenda_no_ponto_quieto(app_isolado, tmp_path):
    v = tmp_path / "som.mp4"      # voz (tom) com buracos de silêncio em 2,95-3,00 e 3,82-3,86
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=160x90:r=30:d=8", "-f", "lavfi", "-i",
                    "aevalsrc='0.3*sin(2*PI*220*t)*(1-between(t,2.95,3.0))*(1-between(t,3.82,3.86))':s=48000:d=8",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(v)], check=True)
    tr = {"V1": {"palavras": [[2.4, 3.0, "reais", 1], [3.0, 3.8, "caraca", 1], [3.8, 4.3, "mano", 1]]}}
    corte = {"riscos": [r(3.0, 3.8)]}
    assert pausas.gravar_emendas(corte, {"V1": str(v)}, tr) == 1
    x, y = corte["riscos"][0]["emenda"]
    assert x == pytest.approx(2.975, abs=0.02) and y == pytest.approx(3.84, abs=0.02)
    assert pausas.gravar_emendas(corte, {"V1": str(v)}, tr) == 0                  # nada mudou: não lê o som de novo
    corte["riscos"].append(r(3.8, 4.3))                                            # a palavra seguinte também: um corte só
    assert pausas.gravar_emendas(corte, {"V1": str(v)}, tr) == 1
    assert corte["riscos"][0]["emenda"][1] == corte["riscos"][1]["emenda"][0]
    corte["riscos"][1]["ligado"] = False
    pausas.gravar_emendas(corte, {"V1": str(v)}, tr)
    assert corte["riscos"][0]["emenda"][1] == pytest.approx(3.84, abs=0.02)
    # vídeo que não abre: fica a borda da palavra
    ruim = {"riscos": [r(3.0, 3.8)]}
    assert pausas.gravar_emendas(ruim, {"V1": str(tmp_path / "sumiu.mp4")}, tr) == 0 and "emenda" not in ruim["riscos"][0]


def test_regra_do_numero_e_local_so_no_projeto():
    """legendas.py: com as regras de número do projeto, um número longe daqui não muda como esta frase sai. Sem elas, vale a
    conta do 82f0b42 (olha a fala inteira): a legenda dos cortes de hoje não muda."""
    longa = [(5.0, 6.5, "2025", 0), (6.6, 6.9, "foi", 0)]
    outro = [(0.0, 0.3, "vinte", 0), (0.3, 0.4, "e", 0), (0.4, 0.8, "cinco", 0)]
    for regras, igual in (({"numeros": "algarismo"}, True), (None, False)):
        sozinho = legendas._palavras_prontas(longa, {}, regras=regras)
        com_outro = legendas._palavras_prontas(outro + longa, {}, regras=regras)
        assert (com_outro[-2]["fim"] == sozinho[0]["fim"]) is igual
