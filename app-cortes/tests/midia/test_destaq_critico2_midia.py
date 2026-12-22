"""Achados da 2ª rodada do crítico de robustez, com vídeo de verdade."""
import subprocess

import numpy as np
import pytest

import test_destaq_base_midia as M
import test_destaq_efeitos_midia as E
from cortes_app import config, midia, renderizar
from cortes_app.destaq import acervo, base as B, janela as J
from test_destaq_base_midia import pronto  # noqa: F401  (fixture)

pytestmark = pytest.mark.midia


def ff(*a):
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)


@pytest.fixture
def cfg(app_isolado):
    c = config.carregar()
    c.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False, "bipe_palavrao": True})
    return c


@pytest.mark.parametrize("caso", ["projeto", "corte de hoje"])
def test_placa_com_a_imagem_dois_segundos_atrasada(pronto, tmp_path, monkeypatch, caso):  # noqa: F811
    """A cópia leve perdia o atraso e tudo o que se lia dela (placa, rosto) valia 2 s antes da hora."""
    monkeypatch.setattr(M, "placa_x", lambda t: int(120 + 110 * t) if t < 12 else None)
    M.gerar(tmp_path / "v.mp4", 6.0)
    v = tmp_path / "atrasada é.mp4"
    ff("-i", tmp_path / "v.mp4", "-itsoffset", 2, "-i", tmp_path / "v.mp4", "-map", "1:v", "-map", "0:a", "-c", "copy", v)
    trechos = [{"id": "t1", "video": "V1", "inicio": 0, "fim": 7}]
    c = M.corte(formato="horizontal", modo="cinema", trechos=trechos)
    if caso != "projeto":
        c.pop("manter_tudo")
    saida = M.final(str(v), dict(pronto, limpar_audio=False), c, tmp_path)
    sai = [saida]
    if caso == "projeto":
        sai.append(J.renderizar_janela(c, {"V1": str(v)}, {"V1": []}, pronto, 0, 6, None, tmp_path / "j.mp4"))
    for arq in sai:
        qs = M.quadros(arq, 960, 540)
        vistos = [M.letras(q) for q in qs[:180]]
        assert sum(x is not None for x in vistos) > 150 and not [k for k, x in enumerate(vistos) if x]
        assert M.numero(qs[30]) == 0 and M.numero(qs[150]) == 90


def test_audio_da_pessoa_entra_mudo_ate_ser_ouvido(cfg, tmp_path, monkeypatch):
    v = E.relogio(tmp_path / "v.mp4", 6)
    ff("-f", "lavfi", "-i", "sine=f=900:d=4", tmp_path / "recado.wav")
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: tmp_path / "recado.wav")
    e = {"id": "i", "tipo": "midia", "video": "V1", "inicio": 1, "fim": 5, "origem": "arquivo", "ref": "recado.wav", "midia": "som",
         "nome": "recado", "volume_db": 0, "ligado": True}

    def tom(arq):
        s = E.ler_som(arq)[2 * E.SR:4 * E.SR]
        return abs((s * np.exp(-2j * np.pi * 900 * np.arange(len(s)) / E.SR)).mean())
    niveis = []
    for k in ({}, {"som_protegido": True}):
        c = E.projeto(edicoes=[dict(e, **k)], trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 6}])
        s, _, av = E.gerar(c, {"V1": v}, tmp_path)
        assert any("recado" in a and "sem som" in a for a in av) != bool(k)
        av = []
        j = J.renderizar_janela(c, {"V1": str(v)}, {"V1": []}, cfg, 0, 5, None, tmp_path / "j.mp4", avisos=av)
        assert any("sem som" in a for a in av) != bool(k)
        niveis.append((tom(s), tom(j)))
    assert max(niveis[0]) < 0.002 and min(niveis[1]) > 0.02, niveis


@pytest.mark.parametrize("vel", [1.5, 16])
def test_janela_no_meio_de_uma_passada_comprida(cfg, tmp_path, monkeypatch, vel):
    """Só monta o que está perto, em partes pequenas, e mostra os mesmos quadros do vídeo final."""
    monkeypatch.setattr(J, "PASSADA_INTEIRA_S", 0.5)
    monkeypatch.setattr(J, "PEDACOS_POR_VEZ", 3)
    monkeypatch.setattr(J, "SONS_POR_VEZ", 4)
    v = E.relogio(tmp_path / "v.mp4", 33)
    falas = [[t + 0.1 * k, t + 0.1 * k + 0.1, "oi", 0.9] for t in range(0, 33, 2) for k in range(5)]
    c = E.projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 32.034}], edicoes=[E.e("velocidade", 1, 32.03, velocidade=vel)],
                  pausas_regra={"jeito": "cortar", "minimo_s": 0.7, "excecoes": []})
    s, _, _ = E.gerar(c, {"V1": v}, tmp_path, falas)
    cmds, rodar = [], B._Tarefa._rodar
    monkeypatch.setattr(B._Tarefa, "_rodar", lambda self, cmd, *a: cmds.append(cmd) or rodar(self, cmd, *a))
    t0 = 6.0 if vel < 2 else 1.1
    j = J.renderizar_janela(c, {"V1": str(v)}, {"V1": falas}, cfg, t0, t0 + (3 if vel < 2 else 0.5), None, tmp_path / "j.mp4")
    a, b = E.ler_relogio(s), E.ler_relogio(j)
    k = round(t0 * 30)
    assert len(b) >= (90 if vel < 2 else 10) and b == a[k:k + len(b)]
    assert len([x for x in cmds if any("parte_" in str(y) for y in x)]) >= 2 and max(x.count("-i") for x in cmds) <= 8


def test_som_mudo_e_curto(cfg, tmp_path):
    v = tmp_path / "mudo.mp4"
    ff("-f", "lavfi", "-i", "color=gray:s=320x180:r=30:d=2", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", 2, "-pix_fmt", "yuv420p", v)
    c = E.projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 2}])
    J.renderizar_janela(c, {"V1": str(v)}, {"V1": []}, cfg, 0, 2, None, tmp_path / "j.mp4")
    r = B.fazer_som(v, "V1", c, cfg, tmp_path / "s.m4a", falas={"V1": []})
    for arq in (tmp_path / "j.mp4", r["arquivo"]):
        x = E.ler_som(arq)
        assert len(x) / E.SR == pytest.approx(2, abs=0.05) and np.isfinite(x).all() and np.abs(x).max() < 0.01


def test_som_do_fim_nao_atrasa_com_duracao_quebrada(cfg, tmp_path):
    """O loudnorm deixava um salto no relógio do som: os últimos 3 s saíam até 0,1 s tarde."""
    v = tmp_path / "v.mp4"
    ff("-f", "lavfi", "-i", "color=gray:s=320x180:r=30:d=13", "-f", "lavfi", "-i",
       r"aevalsrc=0.5*sin(2*PI*1000*t)*lt(mod(t\,0.5)\,0.05):s=48000:d=13", "-pix_fmt", "yuv420p", "-c:a", "aac", v)
    c = E.projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 12.034}])
    renderizar.renderizar_corte(c, {"V1": str(v)}, {"V1": {"palavras": [], "segmentos": []}}, cfg, tmp_path / "t", tmp_path / "s.mp4", previa=True)
    r = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(tmp_path / "s.mp4"), "-af", "aresample=async=1:first_pts=0:min_hard_comp=0.01",
                        "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.convolve(np.abs(np.frombuffer(r, np.float32)), np.ones(240) / 240, "same")
    on = x > 0.5 * np.percentile(x, 97)
    batidas = np.nonzero(on[1:] & ~on[:-1])[0][2:] / 48000
    assert len(batidas) >= 20 and np.abs(batidas * 2 - np.round(batidas * 2)).max() / 2 < 0.012
