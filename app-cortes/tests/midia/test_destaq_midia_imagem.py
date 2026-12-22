"""Memes, emojis e imagens do projeto no vídeo (destaq/midia_imagem.py) e os sons deles (destaq/midia_item.py)."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import ensaio_seco as seco  # noqa: E402
from cortes_app import config, editor_render, midia, renderizar  # noqa: E402
from cortes_app.destaq import acervo  # noqa: E402

MOD = (config, midia, renderizar, editor_render)


@pytest.fixture
def base(app_isolado, tmp_path, monkeypatch):
    pasta = tmp_path / "projeto é meu"
    pasta.mkdir()

    def ff(*a):
        subprocess.run([midia.FFMPEG, "-v", "error", "-y", *a], check=True)
    ff("-f", "lavfi", "-i", "color=0x203040:s=640x360:r=30:d=12", "-f", "lavfi", "-i", "anoisesrc=a=0.01:r=48000:d=12",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(pasta / "fonte.mp4"))
    ff("-f", "lavfi", "-i", "color=red:s=320x180:r=30:d=2", "-f", "lavfi", "-i", "sine=f=880:r=48000:d=2",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(pasta / "meme.mp4"))
    arqs = {("meme", "yt_1"): pasta / "meme.mp4", ("emoji", "carro"): config.EMOJIS / "carro.png"}
    monkeypatch.setattr(acervo, "caminho", lambda o, r, projeto=None: arqs.get((o, r)))
    return pasta, arqs


def m(ident, a, b, origem="meme", ref="yt_1", tipo="video", **k):
    return {"id": ident, "tipo": "midia", "video": "V1", "inicio": a, "fim": b, "origem": origem, "ref": ref, "midia": tipo,
            "nome": ident, "pos": {"modo": "auto"}, "volume_db": 0, "mudo": False, "ligado": True, "comeco": 0.0, **k}


def projeto(eds, **k):
    return {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "vertical", "modo": "cinema",
            "tirar_pausas": False, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 12}], "edicoes": eds, "riscos": [], **k}


def quadro(video, t, w=108, h=192):
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1", "-vf", f"scale={w}:{h}",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(cru, np.uint8).reshape(h, w, 3).astype(int)


def vermelho(q):
    ys, xs = np.nonzero((q[..., 0] > 150) & (q[..., 1] < 90) & (q[..., 2] < 90))
    return (xs.mean(), ys.mean(), len(xs)) if len(xs) else None


def nivel(video, t0, t1, f=880):
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-ss", f"{t0}", "-t", f"{t1 - t0}", "-i", str(video), "-af", f"bandpass=f={f}:w=60",
                          "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return 20 * np.log10(np.sqrt(np.mean(np.frombuffer(cru, np.float32) ** 2)) + 1e-9)


@pytest.mark.parametrize("rapido", [False, True], ids=["normal", "com velocidade"])
def test_meme_na_tela_e_no_som_na_hora_certa(base, tmp_path, rapido):
    pasta, _ = base
    eds = [m("meme", 6, 8, pos={"modo": "livre", "x_pct": 50, "y_pct": 30, "larg_pct": 50}), m("carro", 9, 10, "emoji", "carro", "imagem")]
    eds += [{"id": "v", "tipo": "velocidade", "video": "V1", "inicio": 0, "fim": 4, "velocidade": 2, "ligado": True}] if rapido else []
    corte = projeto(eds)
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False})
    saida = tmp_path / "saída.mp4"
    renderizar.renderizar_corte(corte, {"V1": str(pasta / "fonte.mp4")}, {"V1": {"palavras": [], "segmentos": []}}, cfg,
                                tmp_path / "trab", saida, previa=True)
    menos = 2.0 if rapido else 0.0
    x, y, n = vermelho(quadro(saida, 7 - menos))
    assert abs(x - 54) < 2 and abs(y - 57.6) < 3 and n > 1000
    assert vermelho(quadro(saida, 5.8 - menos)) is None and vermelho(quadro(saida, 8.2 - menos)) is None
    assert np.abs(quadro(saida, 9.5 - menos) - quadro(saida, 11 - menos)).max() > 60           # o emoji apareceu
    assert nivel(saida, 6.3 - menos, 7.7 - menos) > nivel(saida, 8.5 - menos, 9.9 - menos) + 25
    assert not [a for a in corte["relatorio_render"]["avisos"]], corte["relatorio_render"]["avisos"]


def test_auto_desvia_da_legenda_e_dos_outros(base, tmp_path):
    pasta, _ = base
    corte = projeto([m("um", 9, 11), m("dois", 9, 11, "emoji", "carro", "imagem"), m("sumiu", 9, 11, ref="nada"),
                     m("cortado", 9, 11, trecho="-"), m("todo", 0, 1, "emoji", "carro", "imagem", inteiro=True),
                     m("desligado", 9, 11, ligado=False)])
    res = seco.ensaio(MOD, corte, {"V1": pasta / "fonte.mp4"}, seco.PALAVRAS, tmp_path)
    postos = {x["id"]: x for x in res["efeitos"]["edicoes"] if x["tipo"] == "midia"}
    assert set(postos) == {"um", "dois", "todo"} and postos["todo"]["dur"] == pytest.approx(12, abs=0.1)
    W, H = 1080, 1920

    def caixa(p, prop):
        lw = p["larg_pct"] / 100 * W
        return p["x_pct"] / 100 * W - lw / 2, p["x_pct"] / 100 * W + lw / 2, p["y_pct"] / 100 * H - lw / prop / 2, p["y_pct"] / 100 * H + lw / prop / 2
    a, b = caixa(postos["um"], 16 / 9), caixa(postos["dois"], 1)
    legendas = renderizar._caixas_ass(tmp_path / "trab" / "legendas.ass", 9, 11, W, H)
    assert legendas
    for x, y in [(a, b)] + [(a, c) for c in legendas] + [(b, c) for c in legendas]:
        assert min(x[1], y[1]) <= max(x[0], y[0]) or min(x[3], y[3]) <= max(x[2], y[2])
    avisos = " ".join(res["_corte"]["relatorio_render"]["avisos"])
    assert "sumiu" in avisos and "cortado" in avisos and "desligado" not in avisos


def test_imagem_que_o_ffmpeg_recusa_nao_perde_o_video(base, tmp_path, monkeypatch):
    pasta, _ = base
    chamadas, original = [], renderizar._refinar_refazer
    executar = renderizar._executar

    def falha_uma(args, *a, **k):
        ruim = str(pasta / "meme.mp4")
        chamadas.append(ruim in [str(x) for x in args])
        if chamadas[-1]:
            raise renderizar._Refazer("não abriu", {}, {}, "x", ruim)
        return executar(args, *a, **k)
    monkeypatch.setattr(renderizar, "_executar", falha_uma)
    assert original
    corte = projeto([m("meme", 6, 8, mudo=True)], legendas=False)
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False})
    renderizar.renderizar_corte(corte, {"V1": str(pasta / "fonte.mp4")}, {"V1": {"palavras": [], "segmentos": []}}, cfg, tmp_path / "trab",
                                tmp_path / "s.mp4", previa=True)
    assert chamadas == [True, False] and (tmp_path / "s.mp4").is_file()
    assert any("não abriu" in a for a in corte["relatorio_render"]["avisos"])
