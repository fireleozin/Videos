"""Achados da 3ª rodada do crítico de robustez, com vídeo de verdade."""
import random
import subprocess

import numpy as np
import pytest

import test_destaq_base_midia as M
import test_destaq_efeitos_midia as E
from cortes_app import config, midia, renderizar, rostos
from cortes_app.destaq import acervo, base as B, janela as J, midia_imagem as MI
from test_destaq_base_midia import pronto  # noqa: F401  (fixture)

pytestmark = pytest.mark.midia


def ff(*a):
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)


@pytest.fixture
def cfg(app_isolado):
    c = config.carregar()
    c.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False, "bipe_palavrao": True})
    return c


@pytest.mark.parametrize("caso", ["comum", "imagem atrasada", "quadros variáveis"])
def test_video_da_pessoa_borrado_ate_o_ultimo_quadro(pronto, tmp_path, monkeypatch, caso):  # noqa: F811
    """O último quadro (e cada volta, quando repete) saía com a placa nítida; com imagem atrasada, 2 s dela."""
    M.gerar(tmp_path / "v.mp4", 4.0)
    dela = tmp_path / "dela é.mp4"
    if caso == "imagem atrasada":
        ff("-i", tmp_path / "v.mp4", "-itsoffset", 1, "-i", tmp_path / "v.mp4", "-map", "1:v", "-map", "0:a", "-c", "copy", dela)
    elif caso == "quadros variáveis":
        ff("-i", tmp_path / "v.mp4", "-vf", "select='mod(n,3)*not(between(t,1.5,2.3))'", "-fps_mode", "vfr", "-c:v", "libx264", "-preset",
           "ultrafast", "-crf", 12, "-c:a", "copy", dela)
    else:
        ff("-i", tmp_path / "v.mp4", "-c", "copy", dela)
    limpa = E.fonte(tmp_path / "fundo.mp4", "color=gray:s=640x360:r=30:d=12", "sine=f=300:r=48000:d=12")
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: dela)
    e = {"id": "i", "tipo": "midia", "video": "V1", "inicio": 1, "fim": 10, "origem": "arquivo", "ref": "x", "midia": "video", "nome": "meu",
         "borda": False, "comeco": 0, "ligado": True, "pos": {"modo": "livre", "x_pct": 50, "y_pct": 50, "larg_pct": 100}}
    c = E.projeto(modo="cinema", trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 11}], edicoes=[e])
    s = tmp_path / "s.mp4"
    renderizar.renderizar_corte(c, {"V1": str(limpa)}, {"V1": {"palavras": [], "segmentos": []}}, dict(pronto, limpar_audio=False),
                                tmp_path / "t", s, previa=True)
    vistos = [M.letras(q) for q in M.quadros(s, 960, 540)]
    assert sum(x is not None for x in vistos) > 200 and not [k for k, x in enumerate(vistos) if x]


def sorteado(semente, dur):
    r = random.Random(semente)
    eds, t = [], 0.5
    while t < dur - 3:
        d = r.choice([0.4, 0.9, 2.0, 4.5])
        tipo = r.choice(["velocidade", "velocidade", "replay", "congelar"])
        k = {"velocidade": {"velocidade": r.choice([0.5, 1.5, 2, 4, 16])}, "replay": {"velocidade": 0.7}, "congelar": {"acrescenta": True}}[tipo]
        eds.append(E.e(tipo, round(t, 2), round(t + d, 2), id=f"e{len(eds)}", **k))
        t += d + r.uniform(0.5, 4)
    falas = [[round(x + 0.3 * k, 2), round(x + 0.3 * k + 0.25, 2), "oi", 0.9] for x in np.arange(0.2, dur - 1, 2.4) for k in range(4)]
    regra = r.choice([None, {"jeito": "cortar", "minimo_s": 0.7, "excecoes": []},
                      {"jeito": "acelerar", "velocidade": 3.0, "minimo_s": 0.7, "excecoes": []}])
    return E.projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": dur}], edicoes=eds, pausas_regra=regra), falas


@pytest.mark.parametrize("semente", [0, 1, 2, 3, 4, 10])           # 10: a janela começa num pedaço de 1 quadro só
def test_janela_com_velocidade_nunca_trava(cfg, tmp_path, monkeypatch, semente):
    """Imagem e som no mesmo comando esperavam um pelo outro quando havia velocidade: o FFmpeg parava para sempre."""
    v = E.relogio(tmp_path / "v.mp4", 33)
    c, falas = sorteado(semente, 32.0)
    s, dur, _ = E.gerar(c, {"V1": v}, tmp_path, falas)
    a = E.ler_relogio(s)
    rodar = B._Tarefa.rodar
    monkeypatch.setattr(B._Tarefa, "rodar", lambda self, cmd, **k: rodar(self, cmd, **{**k, "parado": 25.0, "minimo": 25.0}))
    for t0, t1 in ((0.0, 9.0), (max(dur - 5, 0), dur + 1)):
        j = J.renderizar_janela(c, {"V1": str(v)}, {"V1": falas}, cfg, t0, t1, None, tmp_path / "j.mp4")
        b, k = E.ler_relogio(j), round(t0 * 30)
        certo = a[k:k + len(b)]
        assert abs(len(b) - len(certo)) <= 1 and len(b) >= min(round((t1 - t0) * 30), len(a) - k) - 1
        assert sum(x != y for x, y in zip(b, certo)) <= 0.02 * len(b), [(i, x, y) for i, (x, y) in enumerate(zip(b, certo)) if x != y][:8]
        assert abs(len(E.ler_som(j)) / E.SR - len(b) / 30) < 0.06


def test_ruido_nao_grita_na_janela(cfg, tmp_path):
    """Sem o som da base, cada pedacinho era normalizado sozinho: a pausa entre as falas saía na altura da voz."""
    v = E.fonte(tmp_path / "v.mp4", "color=gray:s=320x180:r=30:d=40",
                r"aevalsrc=0.3*sin(2*PI*300*t)*lt(mod(t\,10)\,6)+0.001*sin(2*PI*90*t):s=48000:d=40")
    c = E.projeto(trechos=[{"id": f"t{k}", "video": "V1", "inicio": a, "fim": a + 1} for k, a in enumerate((2, 17, 3, 27))])
    s, _, _ = E.gerar(c, {"V1": v}, tmp_path)
    j = J.renderizar_janela(c, {"V1": str(v)}, {"V1": []}, cfg, 0, 4, None, tmp_path / "j.mp4")

    def db(x, k):
        x = x[int((k + 0.2) * E.SR):int((k + 0.8) * E.SR)]
        return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
    f, w = E.ler_som(s), E.ler_som(j)
    for k in range(4):
        assert abs(db(f, k) - db(w, k)) < 6, (k, db(f, k), db(w, k))
    assert db(w, 1) < db(w, 0) - 25


def test_nada_sai_do_que_ainda_nao_foi_ouvido(cfg, tmp_path, monkeypatch):
    v = str(E.relogio(tmp_path / "v.mp4", 8))
    c = E.projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 7}], ouvido={"V1": 3.0})
    J.renderizar_janela(c, {"V1": v}, {"V1": []}, cfg, 0, 2, None, tmp_path / "j.mp4")
    with pytest.raises(RuntimeError, match="ouvindo"):
        J.renderizar_janela(c, {"V1": v}, {"V1": []}, cfg, 2, 5, None, tmp_path / "j2.mp4")
    assert B.fazer_som(v, "V1", c, cfg, tmp_path / "s.m4a", falas={"V1": []})["falta_fala"]
    for t in ({"palavras": [], "estado": "ouvindo", "ate_s": 2.0}, {"palavras": [], "estado": "erro"}, None):
        with pytest.raises(RuntimeError, match="ouvindo"):
            renderizar.renderizar_corte(dict(c, ouvido={}), {"V1": v}, {"V1": t} if t else {}, cfg, tmp_path / "t", tmp_path / "f.mp4", previa=True)
    assert [MI._ouvida(x) for x in ([], {"palavras": []}, {"palavras": [], "estado": "sem_fala"}, None, "ouvindo", "erro", {"palavras": None})] \
        == [True] * 3 + [False] * 4


def test_som_atrasado_com_passageiros_desfocados(cfg, tmp_path):
    """A cópia com os rostos desfocados perdia o atraso do som, e o bipe caía longe do palavrão."""
    ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=7", "-f", "lavfi", "-i", r"aevalsrc=0.5*sin(2*PI*2000*t)*between(t\,2\,2.3):s=48000:d=7",
       "-pix_fmt", "yuv420p", "-c:a", "aac", tmp_path / "v0.mp4")
    v = tmp_path / "v.mp4"
    ff("-i", tmp_path / "v0.mp4", "-itsoffset", 1.5, "-i", tmp_path / "v0.mp4", "-map", "0:v", "-map", "1:a", "-c", "copy", v)
    rostos.desfocar_passageiros(str(v), 0.0, 6.0, midia.info(str(v)), str(tmp_path / "d.mkv"), 30)
    x = np.abs(E.ler_som(tmp_path / "d.mkv"))
    assert np.argmax(x > 0.2) / E.SR == pytest.approx(3.5, abs=0.05)


def test_projeto_curto_e_mudo_sai_de_primeira(cfg, tmp_path):
    v = tmp_path / "v.mp4"
    ff("-f", "lavfi", "-i", "color=gray:s=320x180:r=30:d=2", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", 2, "-pix_fmt", "yuv420p", v)
    c = E.projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 2}])
    s, dur, _ = E.gerar(c, {"V1": v}, tmp_path)
    assert dur == pytest.approx(2, abs=0.04) and not c["relatorio_render"]["queda"] and len(E.ler_som(s)) / E.SR == pytest.approx(2, abs=0.06)
