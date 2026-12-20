"""midia/gopro/vozes com FFmpeg de verdade e vídeos sintéticos: leitura (em pé, deitado, sem áudio, HEVC 10 bits
HDR, rotação 90°, 60 fps), filtro HDR -> SDR, queda do encoder da placa para libx264 (no CI não há AMF), vigia de
travamento, junção de capítulos da GoPro, prévia simples e tom de voz (passageira) num áudio sintético."""
import subprocess
import sys

import numpy as np
import pytest

from conftest import FFMPEG, ffprobe_json
from cortes_app import config, gopro, midia, pipeline, vozes


@pytest.mark.parametrize("tipo,w,h,audio,fps,hdr,bits", [
    ("deitado", 640, 360, True, 30, "", 8),
    ("em_pe", 360, 640, True, 30, "", 8),
    ("sem_audio", 640, 360, False, 30, "", 8),
    ("preto", 640, 360, True, 30, "", 8),
    ("fps60", 640, 360, True, 60, "", 8),
    ("rotacao90", 360, 640, True, 30, "", 8),
    ("hevc10_pq", 640, 360, True, 30, "smpte2084", 10),
])
def test_info(video_sintetico, tipo, w, h, audio, fps, hdr, bits):
    v = video_sintetico(tipo, dur=2.0)
    inf = midia.info(str(v))
    assert (inf.largura, inf.altura) == (w, h)
    assert inf.vertical == (h > w)
    assert inf.tem_audio is audio and abs(inf.fps - fps) < 0.5
    assert inf.hdr == hdr and inf.bits == bits
    assert 1.8 <= inf.duracao <= 2.2


def test_info_nomes_dificeis(video_sintetico, tmp_path):
    pasta = tmp_path / "pasta com espaço" / "ação ç [1] {x}"
    v = video_sintetico("deitado", nome="GH010580.MP4", pasta=pasta, dur=1.0)
    assert midia.info(str(v)).largura == 640
    assert len(midia.audio_16k(str(v))) == pytest.approx(16000, rel=0.1)


def test_filtro_sdr(video_sintetico):
    hdr = midia.info(str(video_sintetico("hevc10_pq", dur=1.0)))
    sdr = midia.info(str(video_sintetico("deitado", dur=1.0)))
    f = midia.filtro_sdr(hdr)
    assert f.endswith(",") and ("tonemap" in f or "colorspace" in f)
    assert midia.filtro_sdr(sdr) == "" and midia.filtro_sdr(None) == ""


def test_filtro_sdr_funciona_no_ffmpeg(video_sintetico, tmp_path):
    v = video_sintetico("hevc10_pq", dur=1.0)
    f = midia.filtro_sdr(midia.info(str(v))).rstrip(",")
    out = tmp_path / "sdr.mp4"
    midia.rodar([FFMPEG, "-v", "error", "-y", "-i", str(v), "-vf", f, "-c:v", "libx264", "-preset", "ultrafast",
                 "-pix_fmt", "yuv420p", str(out)])
    s = next(x for x in ffprobe_json(out)["streams"] if x["codec_type"] == "video")
    assert s["pix_fmt"] == "yuv420p"


def test_audio_16k_trecho(video_sintetico):
    v = video_sintetico("deitado", dur=4.0)
    a = midia.audio_16k(str(v), inicio=1.0, duracao=2.0)
    assert a.dtype == np.float32 and abs(len(a) - 32000) < 1600 and np.abs(a).max() > 0.01


def test_encoder_sem_placa_cai_para_libx264(monkeypatch):
    """No PC dela o AMF (RX 6600) é testado de verdade; aqui, compilado mas sem placa -> libx264."""
    testados = []
    from cortes_app import placa_video
    monkeypatch.setattr(placa_video, "ultimo_teste", lambda: None)   # sem teste da placa (1.6.3: o "auto" segue o teste)
    monkeypatch.setattr(midia, "encoders_disponiveis", lambda: {"h264_amf", "h264_nvenc", "libx264"})
    monkeypatch.setattr(midia, "_encoder_funciona", lambda nome: testados.append(nome) or False)
    assert midia.escolher_encoder("auto") == "libx264"
    assert testados == ["h264_amf", "h264_nvenc"], "testa a placa antes de usar (AMD primeiro)"
    assert midia.escolher_encoder("") == "libx264"
    assert midia.escolher_encoder("h264_amf") == "h264_amf", "escolha manual é respeitada"
    assert midia.args_encoder("libx264")[:2] == ["-c:v", "libx264"]
    monkeypatch.setattr(midia, "_amf_avancado_ok", lambda: False)
    assert "-vbaq" not in midia.args_encoder("h264_amf")
    monkeypatch.setattr(midia, "_encoder_funciona", lambda nome: nome == "h264_amf")
    assert midia.escolher_encoder("auto") == "h264_amf"


def test_amf_compilado_mas_sem_placa_falha_no_teste_real():
    """O teste de verdade do encoder (_encoder_funciona) diz False para um encoder que não existe."""
    assert midia._encoder_funciona("encoder_que_nao_existe") is False


def test_encoder_real_desta_maquina():
    enc = midia.escolher_encoder("auto")
    assert enc in ("h264_amf", "h264_nvenc", "h264_qsv", "libx264")
    assert midia.versao_ffmpeg() >= 4
    assert midia.args_filtro_arquivo("f.txt")[1] == "f.txt"


def test_rodar_erro_e_vigia():
    with pytest.raises(RuntimeError, match="Falha ao executar"):
        midia.rodar([FFMPEG, "-v", "error", "-i", "nao_existe.mp4", "-f", "null", "-"])
    with pytest.raises(midia.Travou):
        midia.rodar([sys.executable, "-c", "import time; time.sleep(30)"], timeout=3)


def test_gopro_junta_capitulos_de_verdade(video_sintetico, tmp_path):
    pasta = tmp_path / "cartão GoPro"
    c1 = video_sintetico("deitado", nome="GH010580.MP4", pasta=pasta, dur=2.0)
    c2 = video_sintetico("deitado", nome="GH020580.MP4", pasta=pasta, dur=2.0)
    outro = video_sintetico("em_pe", nome="celular.mp4", pasta=pasta, dur=1.0)
    destino = tmp_path / "entrada"
    destino.mkdir()
    out = gopro.juntar_capitulos([str(outro), str(c2), str(c1)], destino, log=lambda *a: None)
    assert out[0] == str(outro) and out[1].endswith("gopro_GH0580_completo.mp4") and len(out) == 2
    assert 3.6 <= midia.info(out[1]).duracao <= 4.4
    assert not list(destino.glob("*.parcial.mp4"))


def test_previa_simples(video_sintetico, tmp_path):
    v = video_sintetico("deitado", dur=4.0)
    saida = tmp_path / "prévias" / "C1.mp4"
    pipeline.gerar_previa([{"video": "V1", "inicio": 0.5, "fim": 2.5}, {"video": "V1", "inicio": 3, "fim": 4}],
                          {"V1": str(v)}, saida)
    s = ffprobe_json(saida)
    assert 2.6 <= float(s["format"]["duration"]) <= 3.4
    with pytest.raises(RuntimeError):
        pipeline.gerar_previa([{"video": "X", "inicio": 0, "fim": 1}], {"V1": str(v)}, tmp_path / "x.mp4")


def test_miniatura_do_pronto(video_sintetico, tmp_path):
    v = video_sintetico("deitado", dur=2.0)
    jpg = tmp_path / "mini.jpg"
    pipeline._miniatura(v, jpg, 1.0)
    assert jpg.exists() and jpg.read_bytes()[:3] == b"\xff\xd8\xff"


# ---------------------------------------------------------------- vozes (áudio sintético)
SR = 16000


def _voz(f0, dur, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(dur * SR)) / SR
    fase = 2 * np.pi * np.cumsum(f0 * (1 + 0.02 * np.sin(2 * np.pi * 5 * t))) / SR
    x = sum((0.5 / k) * np.sin(k * fase) for k in range(1, 6))
    return (0.3 * x + 0.02 * rng.standard_normal(len(t))).astype(np.float32)


def _wav(tmp_path, plano, nome):
    partes, segs, t = [], [], 0.0
    for f0, d in plano:
        partes.append(_voz(f0, d, seed=int(t)) if f0 else np.zeros(int(d * SR), np.float32))
        if f0:
            segs.append({"ini": round(t, 2), "fim": round(t + d, 2), "texto": str(f0), "f0": f0})
        t += d
    wav = tmp_path / nome
    pcm = (np.clip(np.concatenate(partes), -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", str(wav)],
                   input=pcm, check=True)
    return wav, segs


def test_outras_vozes(app_isolado, tmp_path, monkeypatch):
    # motorista grave (100 Hz), motorista gritando (150 Hz), passageira (230 Hz), silêncio longo no meio
    plano = [(100, 2.0), (None, 1.0), (100, 2.0), (None, 0.5), (150, 2.0), (None, 1.0), (230, 2.0), (None, 30.0),
             (100, 2.5), (None, 1.0), (230, 2.0), (None, 1.0), (100, 2.0)]
    wav, segs = _wav(tmp_path, plano, "sint.wav")
    chamadas = []
    orig = midia.audio_16k

    def espiao(c, inicio=0.0, duracao=None):
        chamadas.append((inicio, duracao))
        return orig(c, inicio, duracao)
    monkeypatch.setattr(vozes.midia, "audio_16k", espiao)
    res = vozes.outras_vozes(str(wav), segs)
    rosa = [s["f0"] for s in segs if any(abs(a - s["ini"]) < 1e-6 for a, b in res)]
    assert rosa == [230, 230], "só a passageira; o motorista gritando não"
    assert all(d is not None and d <= vozes.JANELA for _, d in chamadas), "lê só janelas, nunca o arquivo inteiro"
    assert len(chamadas) == 2, "vão de 30 s sem fala abre janela nova"
    n = len(chamadas)
    assert vozes.outras_vozes(str(wav), segs) == res and len(chamadas) == n, "segunda vez vem do cache"
    assert list(config.CACHE.glob("vozes_*.json"))
    assert vozes.outras_vozes(str(wav), segs, f0_ref=200.0) == []
    assert len(vozes.outras_vozes(str(wav), segs, f0_ref=90.0)) == 2
    assert vozes.outras_vozes(str(wav), segs[:2]) == [], "poucas frases e sem referência: não marca nada"


def test_referencia_do_lote(app_isolado, tmp_path):
    wav, segs = _wav(tmp_path, [(100, 2.0), (None, 1.0), (100, 2.0), (None, 0.5), (230, 2.0), (None, 1.0),
                                (100, 2.0)], "v1.wav")
    wav2, segs2 = _wav(tmp_path, [(230, 2.0), (None, 0.5), (230, 2.0), (None, 0.5), (230, 2.0), (None, 0.5),
                                  (100, 2.0)], "v2.wav")
    assert vozes.outras_vozes(str(wav2), segs2) == [], "sozinho, o vídeo 2 acha que a passageira é a voz principal"
    ref = vozes.referencia_do_lote([(str(wav), segs), (str(wav2), segs2), (str(wav), segs)])
    assert ref is not None and 95 < ref < 160
    assert len(vozes.outras_vozes(str(wav2), segs2, f0_ref=ref)) == 3
    assert vozes.referencia_do_lote([]) is None and vozes.referencia_do_lote([(str(wav), [])]) is None
    assert vozes.referencia_do_lote([("/nao/existe.mp4", segs), (str(wav), segs)]) is not None


def test_tons_com_segmentos_estranhos(app_isolado, video_sintetico):
    v = video_sintetico("deitado", dur=4.0)
    segs = [{"ini": 5, "fim": 3}, {"ini": -2, "fim": 1}, {"ini": 1e6, "fim": 1e6 + 2}, {"ini": "1.5", "fim": "3"}]
    t = vozes.tons(str(v), segs)
    assert len(t) == 4
