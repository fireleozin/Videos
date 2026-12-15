"""1.4.1 (decisão de 15/12): palavrão com bipe também nos cortes (campo "ocultar", motivo "palavrao"): a voz some
e entra o bipe de 1 kHz; a legenda mostra a palavra mascarada (C*RALHO), não "•••"."""
import re
import subprocess

from conftest import FFMPEG
from cortes_app import heuristica, pipeline, renderizar as rend


def _rms(arq, freq):
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(arq), "-af",
                        f"bandpass=f={freq}:width_type=h:width=40,bandpass=f={freq}:width_type=h:width=40,"
                        "astats=measure_overall=RMS_level:measure_perchannel=none", "-f", "null", "-"],
                       capture_output=True, timeout=120)
    m = re.findall(r"RMS level dB:\s*(-?[\d.]+|-inf)", r.stderr.decode("utf-8", "replace"))
    return float(m[-1]) if m and m[-1] != "-inf" else -200.0


def test_corte_com_palavrao_bipado_e_legenda_mascarada(app_isolado, video_sintetico, tmp_path, monkeypatch):
    v = video_sintetico("deitado", dur=6.0)
    palavras = [[0.4, 0.8, "olha", 0.95], [0.9, 1.3, "que", 0.95], [1.4, 1.9, "dia", 0.95],
                [2.2, 2.8, "caralho", 0.95], [3.0, 3.4, "mano", 0.95], [3.5, 4.0, "bora", 0.95]]
    tr = {"duracao": 6.0, "segmentos": [{"ini": 0.4, "fim": 4.0, "texto": " ".join(w[2] for w in palavras)}],
          "palavras": palavras}
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    assert cfg["bipe_palavrao"]
    textos = []
    orig = rend.legendas.gerar_ass

    def espiar(pal, *a, **k):
        textos.extend(str(w[2]) for w in pal)
        return orig(pal, *a, **k)
    monkeypatch.setattr(rend.legendas, "gerar_ass", espiar)
    saidas = {}
    for nome, bip in (("com", True), ("sem", False)):
        c = {"id": "C1", "titulo_gancho": "", "modo": "auto", "tirar_pausas": False, "legendas": True,
             "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}]}
        heuristica._ocultar(c, {"V1": {"id": "V1", "caminho": str(v), "transcricao": tr}}, dict(cfg, bipe_palavrao=bip))
        saida = tmp_path / f"{nome}.mp4"
        rend.renderizar_corte(c, {"V1": str(v)}, {"V1": tr}, dict(cfg, bipe_palavrao=bip), tmp_path / f"trab_{nome}",
                              saida, previa=True)
        saidas[nome] = saida
        if bip:
            assert any(x["motivo"] == "palavrao" for x in c["ocultar"])
            assert "c*ralho" in textos and "•••" not in textos and "caralho" not in textos
    assert _rms(saidas["com"], 1000) > _rms(saidas["sem"], 1000) + 15


def test_bipe_nao_engole_as_vizinhas(app_isolado, video_sintetico, tmp_path):
    """Crítico (rodada 2, P2): com as palavras coladas (como o Whisper devolve), o bipe fica só no palavrão."""
    v = video_sintetico("deitado", dur=6.0)
    pal = [[0.4, 0.8, "olha", 0.95], [0.8, 1.2, "que", 0.95], [1.2, 1.6, "dia", 0.95], [1.6, 2.1, "caralho", 0.95],
           [2.1, 2.5, "mano", 0.95], [2.5, 3.0, "bora", 0.95]]
    tr = {"duracao": 6.0, "segmentos": [{"ini": 0.4, "fim": 3.0, "texto": "x"}], "palavras": pal}
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    c = {"id": "C1", "titulo_gancho": "", "modo": "auto", "tirar_pausas": False, "legendas": True,
         "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}]}
    heuristica._ocultar(c, {"V1": {"id": "V1", "caminho": str(v), "transcricao": tr}}, cfg)
    rend.renderizar_corte(c, {"V1": str(v)}, {"V1": tr}, cfg, tmp_path / "t", tmp_path / "s.mp4", previa=True)
    (a, b), = c["efeitos_usados"]["ocultos"]
    assert a >= 1.5 and b <= 2.2, (a, b)
