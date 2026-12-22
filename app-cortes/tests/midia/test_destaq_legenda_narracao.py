"""Legenda da narração gravada (contrato 8.1): na tela (ass_do_projeto) e no vídeo final, a mesma."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import ensaio_seco as seco  # noqa: E402
from cortes_app import config, editor_render, midia, renderizar  # noqa: E402
from cortes_app.destaq import acervo, legenda_projeto as LP  # noqa: E402

MOD = (config, midia, renderizar, editor_render)
NARRA = [[1.0, 1.4, "fechei", .9], [1.5, 1.9, "duzentos", .9], [2.0, 2.4, "reais", .9], [5.0, 5.4, "porra", .9]]


def projeto(eds, **k):
    return {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "horizontal",
            "tirar_pausas": False, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 14}], "edicoes": eds, "riscos": [], **k}


def narracao(**k):
    return {"id": "i7", "tipo": "midia", "midia": "som", "origem": "arquivo", "ref": "voz.wav", "papel": "narracao", "nome": "Narração",
            "linha": 0.0, "comeco": 0.0, "dur": 6.0, "video": "V1", "inicio": 0, "fim": 6, "ligado": True, "volume_db": 0, **k}


def gerar(eds, tmp_path, falas_narra=NARRA, **k):
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "bipe_palavrao": True, "desfocar_placas": False})
    corte = projeto(eds, **k)
    falas = {"V1": seco.PALAVRAS, "i7": falas_narra}
    r = LP.ass_do_projeto(corte, falas, {"V1": {"dur": 20.0, "w": 320, "h": 180}}, cfg, tmp_path / "tela.ass")
    ass = Path(r["ass"]).read_text(encoding="utf-8")

    def seg(t):
        h, m, s = t.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    return ass, [(seg(c[1]), seg(c[2]), re.sub(r"\{[^}]*\}", "", c[9]).replace("\\N", " ").lower()) for c in
                 (ln.split(",", 9) for ln in ass.splitlines() if ln.startswith("Dialogue: 1,"))], corte, cfg


def test_sem_narracao_nada_muda(app_isolado, tmp_path):
    antes = gerar([], tmp_path)[0]
    assert gerar([], tmp_path, [])[0] == antes
    for parada in (dict(ligado=False), dict(mudo=True), dict(estado="esperando"), dict(estado="erro")):
        assert gerar([narracao(**parada)], tmp_path)[0] == antes
    assert gerar([narracao()], tmp_path, [])[0] == antes


def test_a_narracao_ganha_e_a_cena_volta_no_buraco(app_isolado, tmp_path):
    _, linhas, _, _ = gerar([narracao()], tmp_path)
    tudo = " ".join(x[2] for x in linhas)
    assert "fechei" in tudo and "200" in tudo and "porra" not in tudo and "p*" in tudo.replace("p•", "p*")
    assert "trezentos" not in tudo and "300" not in tudo                        # dito por cima da narração
    assert "caraca" in tudo and "rodei" in tudo                                 # buraco de 2,6 s e depois dela
    for (a0, b0, _), (a1, _, _) in zip(linhas, linhas[1:]):
        assert b0 <= a1 + 0.011


def test_comeco_dur_e_linha(app_isolado, tmp_path):
    _, linhas, _, _ = gerar([narracao(linha=6.0, comeco=1.3, dur=1.5)], tmp_path)
    minha = next(x for x in linhas if "200" in x[2])
    assert minha[0] == pytest.approx(6.0 + 1.5 - 1.3, abs=0.02) and "fechei" not in minha[2]


def test_duas_narracoes_vale_a_que_comecou_por_ultimo(app_isolado, tmp_path):
    uma = [[0.5 + k, 0.9 + k, p, .9] for k, p in enumerate("banana abacate cereja damasco figo goiaba".split())]
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False})
    corte = projeto([narracao(id="i8", linha=2.0, dur=2.0), narracao(dur=8.0)])
    r = LP.ass_do_projeto(corte, {"V1": [], "i7": uma, "i8": [[0.3, 0.7, "zebra", .9], [1.2, 1.6, "yakult", .9]]},
                          {"V1": {"dur": 20.0, "w": 320, "h": 180}}, cfg, tmp_path / "duas.ass")
    texto = re.sub(r"\{[^}]*\}", "", " ".join(ln.split(",", 9)[9] for ln in Path(r["ass"]).read_text(encoding="utf-8").splitlines()
                                             if ln.startswith("Dialogue: 1,"))).replace("\\N", " ").lower()
    assert texto.split() == ["banana", "abacate", "zebra", "yakult", "damasco", "figo", "goiaba"]


def test_com_velocidade_a_legenda_fica_com_a_voz(app_isolado, tmp_path):
    vel = {"id": "v", "tipo": "velocidade", "video": "V1", "inicio": 0, "fim": 8, "velocidade": 2, "ligado": True}
    _, linhas, _, _ = gerar([narracao(), vel], tmp_path)
    # a voz diz "fechei" 1,0 s depois do começo do vídeo pronto: no montado (que vai tocar a 2x), 2,0 s
    assert next(x for x in linhas if "fechei" in x[2])[0] == pytest.approx(2.0, abs=0.02)


@pytest.mark.parametrize("formato", ["horizontal", "vertical"])
def test_tela_e_video_iguais(app_isolado, tmp_path, monkeypatch, formato):
    video, voz = seco.clipe(tmp_path / "v é.mp4"), tmp_path / "voz.wav"
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=6", str(voz)], check=True)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, projeto=None: voz)
    ensaio = renderizar.renderizar_corte
    monkeypatch.setattr(renderizar, "renderizar_corte", lambda c, v, trs, *a, **k: ensaio(
        c, v, dict(trs, i7={"palavras": NARRA, "segmentos": []}), *a, **k))
    corte = projeto([narracao()], formato=formato, modo="cinema")
    res = seco.ensaio(MOD, corte, {"V1": video}, seco.PALAVRAS, tmp_path)
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "bipe_palavrao": True, "desfocar_placas": False})
    r = LP.ass_do_projeto(corte, {"V1": seco.PALAVRAS, "i7": NARRA}, {"V1": {"dur": midia.info(str(video)).duracao, "w": 320, "h": 180}},
                          cfg, tmp_path / "tela.ass")
    assert Path(r["ass"]).read_text(encoding="utf-8") == res["legendas.ass"] and "fechei" in res["legendas.ass"].lower()


def test_telefone_na_narracao_vira_pontinhos(app_isolado, tmp_path):
    ws = [[k * 0.5, k * 0.5 + 0.4, p, .9] for k, p in enumerate("me liga no 11 98765-4321 mano".split())]
    ass, linhas, _, _ = gerar([narracao()], tmp_path, ws)
    tudo = " ".join(x[2] for x in linhas)
    assert "98765" not in ass and "4321" not in ass and "•••" in tudo and "liga" in tudo


@pytest.mark.parametrize("formato", ["horizontal", "vertical"])
def test_animacao_do_app_so_na_previa(app_isolado, tmp_path, formato):
    seta = {"id": "i3", "tipo": "midia", "midia": "video", "origem": "animacao", "ref": "seta", "nome": "Seta", "video": "V1", "inicio": 2,
            "fim": 4, "ligado": True, "params": {"x_pct": 40, "y_pct": 50}}
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False})
    corte = projeto([seta, dict(seta, id="i4", ligado=False)], formato=formato, modo="cinema")
    args = (corte, {"V1": seco.PALAVRAS}, {"V1": {"dur": 20.0, "w": 320, "h": 180}}, cfg)
    sem = Path(LP.ass_do_projeto(*args, tmp_path / "a.ass")["ass"]).read_text(encoding="utf-8")
    r = LP.ass_do_projeto(*args, tmp_path / "b.ass", animacoes=True)
    com = Path(r["ass"]).read_text(encoding="utf-8")
    novas = [ln for ln in com.splitlines() if ",Anim," in ln and ln.startswith("Dialogue: 0,0:00:0")]
    assert ",Anim," not in sem and "Style: Anim," in com and novas and all("0:00:02" <= ln.split(",")[1] < "0:00:04.1" for ln in novas)
    assert [ln for ln in com.splitlines() if "Anim," not in ln] == sem.splitlines()
    assert "YCbCr Matrix: TV.709" in sem
    quadro = subprocess.run([midia.FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=gray:s=320x320:d=4:r=10", "-vf", "ass=b.ass", "-ss", "3",
                             "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True, cwd=tmp_path).stdout
    assert max(quadro) - min(quadro) > 60
