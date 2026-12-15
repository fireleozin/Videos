"""Música e ritmo com áudio de verdade gerado pelo FFmpeg (lavfi): BPM de click tracks (±2 BPM), cache por faixa,
conferência do tipo real do arquivo (ffprobe), MP3 extraído de um vídeo e render com música + "Cortar no ritmo"."""
import copy
import json
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG, ffprobe_json
from cortes_app import config, musica_yt, pipeline, renderizar as rend, ritmo

pytestmark = pytest.mark.midia


def click(tmp_path, bpm, dur=30.0, inicio=0.5, nome=None, ext="wav", extra=()):
    per = 60.0 / bpm
    expr = f"if(gte(t,{inicio}),sin(2*PI*1500*t)*exp(-60*mod(t-{inicio},{per})),0)"
    p = tmp_path / (nome or f"click_{bpm}.{ext}")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc=exprs='{expr}':s=44100:d={dur}",
                    *extra, str(p)], check=True, timeout=120)
    return p, per


@pytest.mark.parametrize("bpm", [72, 90, 128, 150, 174])
def test_bpm_do_click_track(app_isolado, tmp_path, bpm):
    p, per = click(tmp_path, bpm)
    d = ritmo.analisar(str(p))
    assert abs(d["bpm"] - bpm) <= 2, d["bpm"]
    assert d["confianca"] >= 0.5
    esperadas = 0.5 + per * np.arange(int((30 - 0.5) / per) + 1)
    erros = [float(np.min(np.abs(esperadas - t))) for t in d["batidas"]]
    assert len(d["batidas"]) >= len(esperadas) - 2
    assert np.median(erros) < 0.02 and max(erros) < 0.05        # cada batida no lugar (±50 ms)


def test_cache_por_faixa(app_isolado, tmp_path, monkeypatch):
    p, _ = click(tmp_path, 100, 20)
    d1 = ritmo.analisar(str(p))
    assert list((config.CACHE / "ritmo").glob("*.json"))
    monkeypatch.setattr(ritmo, "_decodificar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sem cache")))
    assert ritmo.analisar(str(p)) == d1
    assert ritmo.em_cache(str(tmp_path / "nao_existe.wav")) is None


def test_faixa_estragada_nao_derruba(app_isolado, tmp_path):
    ruim = tmp_path / "estragada.mp3"
    ruim.write_bytes(b"isto nao e audio" * 100)
    d = ritmo.analisar(str(ruim))
    assert d["bpm"] is None and d["batidas"] == []


def test_conferir_audio_pelo_tipo_real(app_isolado, tmp_path):
    bom, _ = click(tmp_path, 120, 8, nome="bom.m4a", extra=("-c:a", "aac"))
    assert musica_yt.conferir_audio(bom)["codec"] == "aac"
    video = tmp_path / "video_disfarcado.mp3"           # extensão de áudio, conteúdo de vídeo: recusa
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:d=6", "-f", "lavfi", "-i",
                    "sine=d=6", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-f", "mp4", str(video)],
                   check=True, timeout=120)
    with pytest.raises(ValueError, match="imagem de vídeo"):
        musica_yt.conferir_audio(video)
    curto, _ = click(tmp_path, 120, 2, nome="curto.wav")
    with pytest.raises(ValueError, match="menos de 5"):
        musica_yt.conferir_audio(curto)
    lixo = tmp_path / "lixo.m4a"
    lixo.write_bytes(b"\x00" * 5000)
    with pytest.raises(ValueError):
        musica_yt.conferir_audio(lixo)


def test_extrair_mp3_de_um_video(app_isolado, video_sintetico):
    v = video_sintetico("deitado", "GH010001.MP4", dur=4.0)
    mp3 = musica_yt.extrair_mp3(v, "lote 1/V1: ação")
    assert mp3.parent == musica_yt.pasta("audios") and mp3.suffix == ".mp3" and "/" not in mp3.name
    s = ffprobe_json(mp3)
    assert [x["codec_name"] for x in s["streams"]] == ["mp3"]
    assert abs(float(s["format"]["duration"]) - 4.0) < 0.3
    with pytest.raises(ValueError, match="não tem som"):
        musica_yt.extrair_mp3(video_sintetico("sem_audio", dur=3.0), "mudo")


def test_render_com_musica_no_ritmo(app_isolado, video_sintetico, transcricao_falsa, tmp_path):
    """Dois trechos do mesmo vídeo com música de 120 BPM e "Cortar no ritmo": a troca de cena cai na batida
    (±1 quadro) quando o silêncio do fim da cena deixa; o relatório marca o ritmo e a música entra no áudio."""
    v = video_sintetico("deitado", "tom.mp4", dur=12.0)
    livres = musica_yt.pasta("livres")
    musica, per = click(tmp_path, 120, 40, inicio=0.25, nome="batida 120.wav")
    (livres / musica.name).write_bytes(musica.read_bytes())
    fid = musica_yt._id_livre(musica.name)
    tr = transcricao_falsa(0.3, 11.5, 30)
    # fala para um pouco antes do fim do 1º trecho (2,6 s): sobra silêncio para a troca ir até a batida
    tr["palavras"] = [w for w in tr["palavras"] if not (2.6 <= w[0] < 4.0)]
    cfg = pipeline.cfg_do_lote({"opcoes": {}})
    cfg["tirar_pausas"] = False
    plano = {"musica": {"modo": "faixa", "faixa": fid, "ritmo": True}}
    corte = {"id": "C1", "titulo_gancho": "Teste", "modo": "cinema", "tirar_pausas": False,
             "trechos": [{"video": "V1", "inicio": 0.0, "fim": 3.13}, {"video": "V1", "inicio": 6.0, "fim": 9.0}]}
    cfg_c = musica_yt.cfg_do_corte(cfg, corte, plano)
    assert cfg_c["musica_ritmo"] and cfg_c["musica_arquivo"].endswith(musica.name)
    c = copy.deepcopy(corte)
    saida = tmp_path / "saida.mp4"
    rend.renderizar_corte(c, {"V1": str(v)}, {"V1": tr}, cfg_c, tmp_path / "trab", saida, previa=True)
    assert saida.exists()
    eu = c["efeitos_usados"]
    assert eu["musica"] == musica.name and eu["ritmo"] is True
    batidas = 0.25 + per * np.arange(100)
    troca = c["inicios_trechos"][1]
    assert np.min(np.abs(batidas - troca)) <= 1 / 30 + 0.011, (troca, c["inicios_trechos"])
    # sem o ritmo, a mesma troca fica onde estava (3,13 s: 120 ms fora da batida de 3,25)
    c2 = copy.deepcopy(corte)
    cfg_sem = dict(cfg_c, musica_ritmo=False)
    rend.renderizar_corte(c2, {"V1": str(v)}, {"V1": tr}, cfg_sem, tmp_path / "trab2", tmp_path / "s2.mp4",
                          previa=True)
    assert c2["efeitos_usados"]["ritmo"] is False
    assert abs(c2["inicios_trechos"][1] - 3.13) < 0.05
    s = ffprobe_json(saida)
    assert any(x["codec_type"] == "audio" for x in s["streams"])
    json.dumps(c["efeitos_usados"])                       # o relatório continua serializável
