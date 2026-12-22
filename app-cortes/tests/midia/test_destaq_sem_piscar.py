"""Projeto do Destaq Cut: nada que entra na tela pode piscar um quadro preto, nem entrar um quadro antes ou depois.

Cenas emendadas com tempos quebrados, 30 e 60 quadros por segundo, efeitos começando fora da grade, no vídeo final e na janela."""
import subprocess

import numpy as np
import pytest

from cortes_app import config, midia, renderizar
from cortes_app.destaq import acervo, janela as J, tempo as T

pytestmark = pytest.mark.midia
L, A = 192, 108
CENAS = (1.733, 2.417, 1.289, 2.951, 1.127, 2.683)
INICIOS = (1.31, 3.37, 5.53, 7.21, 9.59)


def ff(*a):
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)


def medias(arq):
    r = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-vf", f"scale={L}:{A},format=gray", "-fps_mode", "passthrough", "-f",
                        "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, A, L).astype(float).mean(axis=(1, 2))


def item(k, tipo, a, d, **x):
    return dict({"id": f"e{k}", "tipo": "midia", "video": "V1", "inicio": round(a, 3), "fim": round(a + d, 3), "ligado": True, "nome": tipo,
                 "volume_db": 0, "mudo": True}, **x)


@pytest.mark.parametrize("fps", [30, 60])
@pytest.mark.parametrize("tipo", ["screen", "multiply", "alfa", "cartao", "gif", "foto", "video da pessoa", "transicao", "animacao", "borrão no fim"])
def test_nenhum_quadro_preto(app_isolado, tmp_path, monkeypatch, fps, tipo):
    v = tmp_path / "v.mp4"
    ff("-f", "lavfi", "-i", f"color=0x909090:s=640x360:r={fps}:d=16", "-f", "lavfi", "-i", "sine=f=220:r=48000:d=16", "-c:v", "libx264", "-preset",
       "ultrafast", "-crf", 10, "-pix_fmt", "yuv420p", "-c:a", "aac", v)
    # em cada caso, a peça é neutra (não muda o vídeo) ou mais clara: qualquer quadro escuro é defeito
    arq = tmp_path / {"gif": "p.gif", "screen": "p.jpg", "multiply": "p.mp4", "video da pessoa": "p.mp4"}.get(tipo, "p.png")
    cor = "black" if tipo == "screen" else "white"
    ff("-f", "lavfi", "-i", f"color={cor}:s=640x360:r=25:d=1", *(["-frames:v", 1] if arq.suffix in (".png", ".jpg") else ["-pix_fmt", "yuv420p"]
                                                                  if arq.suffix == ".mp4" else []), arq)
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: arq)
    monkeypatch.setattr(acervo, "info", lambda *a, **k: {"modo": tipo if tipo in ("screen", "multiply", "alfa", "cartao") else "alfa"})
    t, trechos = 0.217, []
    for k, d in enumerate(CENAS):
        trechos.append({"id": f"t{k}", "video": "V1", "inicio": round(t, 3), "fim": round(t + d, 3)})
        t += d + 0.31
    onde = {"origem": "arquivo", "midia": "imagem" if tipo in ("foto", "gif") else "video", "ref": "x",
            "pos": {"modo": "livre", "x_pct": 50, "y_pct": 50, "larg_pct": 100}, "borda": False} if tipo in ("foto", "gif", "video da pessoa") else \
        {} if tipo == "borrão no fim" else {"origem": "animacao", "ref": "seta", "midia": "video"} if tipo == "animacao" else {"origem": "pronto", "ref": "x", "midia": "video"}
    eds = [] if tipo == "borrão no fim" else [item(k, tipo, a, 0.53, **onde) for k, a in enumerate(INICIOS)] if tipo != "transicao" else [
        {"id": f"e{k}", "tipo": "transicao", "video": "V1", "trecho": f"t{k + 1}", "inicio": trechos[k + 1]["inicio"], "estilo": e, "ligado": True}
        for k, e in enumerate(("flash", "desfoque", "glitch", "zoom", "flash"))]
    c = {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "horizontal", "modo": "cinema", "legendas": False,
         "tirar_pausas": False, "trechos": trechos, "edicoes": eds, "riscos": []}
    if tipo == "borrão no fim":                     # o último quadro chegava sem duração e sumia
        c["desfoques"] = [{"id": "d", "video": "V1", "motivo": "placa", "x": 0.3, "y": 0.3, "w": 0.2, "h": 0.1, "inicio": 5.0, "fim": 16.0}]
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False, "fps_saida": str(fps)})
    s = tmp_path / "s.mp4"
    renderizar.renderizar_corte(c, {"V1": str(v)}, {"V1": {"palavras": [], "segmentos": []}}, cfg, tmp_path / "t", s,
                                previa=fps == 30)               # a prévia é sempre a 30
    postos = [x for x in c["relatorio_render"].get("avisos") or [] if "de fora" in x]
    assert not postos, postos
    J.renderizar_janela(c, {"V1": str(v)}, {"V1": []}, cfg, 2.0, 11.0, None, tmp_path / "j.mp4")
    total = T.montar_tempo(c, {}, {"V1": {"dur": 16.0}}, fps)["total_final"]
    for nome, m in (("final", medias(s)), ("janela", medias(tmp_path / "j.mp4"))):
        assert len(m) == round((total if nome == "final" else 9.0) * fps), nome
        # o fade do fim só escurece os últimos quadros do vídeo final
        escuros = [(k, round(m[k])) for k in range(len(m) - round(0.4 * fps) * (nome == "final")) if m[k] < 0.8 * np.median(m)]
        assert not escuros, (nome, escuros)
