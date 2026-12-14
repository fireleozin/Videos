"""Render de cortes com vídeos sintéticos (adaptado da bateria crit_render/casos.py): sem áudio, tom até o fim do
arquivo, dois vídeos com transição, em pé, preto com fala, HDR 10 bits, rotação 90°, 60 fps, edição horizontal,
trecho minúsculo, modos forçados (rosto sem rosto, duplo, cinema) e texto com cara de comando ASS na legenda.
Pasta com espaço, acento e colchetes. Aqui só a PRÉVIA (rápida); o render final com libx264 fica em tests/lento."""
import copy

import pytest

from conftest import ffprobe_json
from cortes_app import pipeline, renderizar as rend

COM = [{"video": "SA", "tempo": 4.0, "texto": "{\\b1}Olha 😂 \\N isso"},
       {"video": "TOM", "tempo": 3.0, "texto": "Comentário com acentuação ãé"}]
CASOS = {
    "sem_audio_auto": dict(trechos=[{"video": "SA", "inicio": 0, "fim": 30}], modo="auto", comentarios=COM,
                           titulo_gancho="Teste {gancho} \\N"),
    "tom_fim_arquivo": dict(trechos=[{"video": "TOM", "inicio": 0.0, "fim": 6.0}], modo="auto", comentarios=COM,
                            titulo_gancho="Gancho"),
    "dois_videos_chicote": dict(trechos=[{"video": "SA", "inicio": 1, "fim": 5}, {"video": "TOM", "inicio": 0.5,
                                                                                  "fim": 6.5}],
                                modo="auto", comentarios=COM, titulo_gancho="G"),
    "em_pe": dict(trechos=[{"video": "PE", "inicio": 0, "fim": 5}], modo="auto",
                  comentarios=[{"video": "PE", "tempo": 2.6, "texto": "oi"}], titulo_gancho="   "),
    "preto_com_fala": dict(trechos=[{"video": "PRETO", "inicio": 0, "fim": 4}], modo="auto", titulo_gancho="Preto"),
    "hdr_10bits_sem_fala": dict(trechos=[{"video": "HDR", "inicio": 0, "fim": 3}], modo="auto", titulo_gancho="HDR"),
    "rotacao90": dict(trechos=[{"video": "ROT", "inicio": 0, "fim": 3}], modo="auto", titulo_gancho="Em pé"),
    "fps60": dict(trechos=[{"video": "F60", "inicio": 0, "fim": 3}], modo="auto", titulo_gancho="60 fps"),
    "edicao_h": dict(id="E1", titulos=["t"], titulo="t", formato="horizontal", trechos=[
        {"video": "SA", "inicio": 0, "fim": 4, "capitulo": "A"}, {"video": "TOM", "inicio": 0, "fim": 6, "capitulo": "B"},
        {"video": "PE", "inicio": 0, "fim": 5, "capitulo": "B"}], modo="auto", titulo_gancho="", comentarios=COM),
    "trecho_minusculo": dict(trechos=[{"video": "SA", "inicio": 7.98, "fim": 8.0}], modo="auto"),
    "rosto_forcado_sem_rosto": dict(trechos=[{"video": "SA", "inicio": 0, "fim": 4}], modo="rosto"),
    "duplo_forcado": dict(trechos=[{"video": "TOM", "inicio": 0, "fim": 4}], modo="duplo"),
    "cinema_manual": dict(trechos=[{"video": "SA", "inicio": 0, "fim": 4}], modo="cinema", comentarios=COM),
}


@pytest.fixture
def cena(app_isolado, video_sintetico, transcricao_falsa, tmp_path):
    pasta = tmp_path / "pasta com espaço" / "ação ç"
    V = {"SA": video_sintetico("sem_audio", "vídeo sem áudio.mp4", pasta, 8.0),
         "TOM": video_sintetico("deitado", "vídeo com tom.mp4", pasta, 6.0),
         "PE": video_sintetico("em_pe", "em pé [1] {x}.mp4", pasta, 5.0),
         "PRETO": video_sintetico("preto", "preto.mp4", pasta, 4.0),
         "HDR": video_sintetico("hevc10_pq", "celular hdr.mp4", pasta, 3.0),
         "ROT": video_sintetico("rotacao90", "celular em pé.mp4", pasta, 3.0),
         "F60": video_sintetico("fps60", "GH010580.MP4", pasta, 3.0)}
    T = {"SA": transcricao_falsa(0.5, 7.9, 20), "TOM": transcricao_falsa(0.3, 5.9, 14, "R$ 300 "),
         "PE": transcricao_falsa(0.2, 4.8, 10), "PRETO": transcricao_falsa(0.5, 3.5, 6),
         "HDR": transcricao_falsa(n=0), "ROT": transcricao_falsa(0.2, 2.8, 6), "F60": transcricao_falsa(0.2, 2.8, 6)}
    cfg = pipeline.cfg_do_lote({"opcoes": {}})
    cfg.setdefault("aparencia", {}).setdefault("memes", {}).update({"cor_por_voz": True, "comentarios": True,
                                                                    "emojis": True})
    return {k: str(v) for k, v in V.items()}, T, cfg, tmp_path


def renderizar(cena, nome, previa=True, encoder=None):
    V, T, cfg, tmp = cena
    c = copy.deepcopy(CASOS[nome])
    c.setdefault("id", "C9")
    cfg = copy.deepcopy(cfg)
    if encoder:
        cfg["encoder"] = encoder
    saida = tmp / "saídas ç" / f"{nome}_{'previa' if previa else 'final'}.mp4"
    dur = rend.renderizar_corte(c, V, T, cfg, tmp / "trab ção [1]" / nome, saida, previa=previa)
    return c, saida, dur


def conferir(saida, dur, horizontal=False, previa=True):
    assert saida.exists() and saida.stat().st_size > 1000
    s = ffprobe_json(saida)
    v = next(x for x in s["streams"] if x["codec_type"] == "video")
    a = [x for x in s["streams"] if x["codec_type"] == "audio"]
    assert v["codec_name"] == "h264" and v.get("pix_fmt") == "yuv420p"
    w, h = int(v["width"]), int(v["height"])
    assert (w > h) == horizontal, f"{w}x{h}"
    if not previa:
        assert (w, h) == ((1920, 1080) if horizontal else (1080, 1920))
    assert a, "sempre com faixa de áudio (as redes recusam vídeo mudo sem faixa)"
    real = float(s["format"]["duration"])
    assert real > 0.3 and abs(real - float(dur)) < 1.0, (real, dur)


@pytest.mark.parametrize("nome", [n for n in CASOS if n != "trecho_minusculo"])
def test_previa(cena, nome):
    c, saida, dur = renderizar(cena, nome)
    conferir(saida, dur, horizontal=CASOS[nome].get("formato") == "horizontal")


def test_trecho_minusculo_nao_derruba(cena):
    """Trecho de 20 ms no fim do arquivo: ou sai um vídeo curto, ou um erro claro (nunca trava)."""
    try:
        c, saida, dur = renderizar(cena, "trecho_minusculo")
    except RuntimeError as e:
        assert str(e)
        return
    assert saida.exists()
