"""Narração por cima e tipo do vídeo (1.4.1) com FFmpeg de verdade e mídia sintética (lavfi): os 4 casos
(conversa igual à 1.4.0, já montado + narração, bruto + narração, misto), o som original nunca zerado, a fala da
câmera nunca embaixo da narração, nada de imagem congelada, o vlog com cenas sem fala e o download do Drive."""
import json
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from cortes_app import config, drive, narracao, pipeline
from conftest import FFMPEG, gravar_transcricao


def pal(ini, fim, txt):
    ws = txt.split()
    d = (fim - ini) / len(ws)
    return [[round(ini + k * d, 2), round(ini + k * d + d * 0.9, 2), w, 0.9] for k, w in enumerate(ws)]


def _ff(args):
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y"] + args, check=True, capture_output=True, timeout=180)


def _rms(arq, ini, dur, freq):
    """Nível RMS (dB) só da frequência `freq` num pedaço do áudio."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-ss", f"{ini:.2f}", "-t", f"{dur:.2f}", "-i", str(arq),
                        "-af", f"bandpass=f={freq}:width_type=h:width=40,bandpass=f={freq}:width_type=h:width=40,"
                               "astats=measure_overall=RMS_level:measure_perchannel=none", "-f", "null", "-"],
                       capture_output=True, timeout=120)
    m = re.findall(r"RMS level dB:\s*(-?[\d.]+|-inf)", r.stderr.decode("utf-8", "replace"))
    return float(m[-1]) if m and m[-1] != "-inf" else -200.0


@pytest.fixture
def lote_narracao(app_isolado, video_sintetico, tmp_path):
    """Fábrica: lote_narracao(tipo, pal_video, pal_narr, dur_video, dur_narr) -> (lote, item). Vídeo com tom de
    220 Hz (o "som original") e narração com tom de 1 kHz; transcrições falsas no cache."""
    def fazer(tipo, pal_video, pal_narr, dur_video=20.0, dur_narr=18.0, formato="vertical", nome=None, freq_narr=1000):
        v = tmp_path / f"video_{nome or tipo}.mp4"     # imagem andando + tom de 220 Hz (o "som original")
        tam = "360x640" if formato == "vertical" else "640x360"
        _ff(["-f", "lavfi", "-i", f"testsrc2=s={tam}:r=30:d={dur_video}", "-f", "lavfi", "-i", f"sine=f=220:d={dur_video}",
             "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(v)])
        n = tmp_path / f"narr_{tipo}.m4a"
        _ff(["-f", "lavfi", "-i", f"sine=f={freq_narr}:d={dur_narr}", "-c:a", "aac", str(n)])
        cfg = config.carregar()
        gravar_transcricao(v, {"duracao": dur_video, "segmentos": [], "palavras": pal_video})
        narracao._arq_cache_narracao(str(n), cfg).write_text(json.dumps(
            {"duracao": dur_narr, "segmentos": [], "palavras": pal_narr}), encoding="utf-8")
        op = narracao.opcoes_validas({"tipo_video": tipo, "narracao": str(n), "acesso_claude": "offline",
                                      "qualidade": "720p"})
        lote = pipeline.criar_lote([], [str(v)], nome or f"n_{tipo}", "edicao", formato, None, op)
        dados = pipeline.ler(lote, "lote.json")
        dados["videos"] = [{"id": "V1", "nome": v.name, "caminho": str(v), "duracao": dur_video}]
        pipeline.gravar(lote, "lote.json", dados)
        fala = [{"video": "V1", "inicio": max(0, w[0] - 0.2), "fim": w[1] + 0.4} for w in pal_video[:1]]
        item = {"id": "E1", "titulo": "Teste", "trechos": fala or [{"video": "V1", "inicio": 0, "fim": 3}],
                "formato": formato, "legendas": True, "qualidade": "720p", "modo": "auto"}
        vids = [{"id": "V1", "caminho": str(v), "duracao": dur_video,
                 "transcricao": {"palavras": pal_video, "segmentos": []}}]
        item = narracao.preparar_edicao(lote, dados, vids, pipeline.cfg_do_lote(dados), item)
        pipeline.gravar(lote, "plano.json", {"modo": "edicao", "edicao": item})
        return lote, item
    return fazer


def _render(lote, item, tmp_path):
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    saida = tmp_path / f"{lote}.mp4"
    dur = narracao.renderizar(lote, item, cfg, tmp_path / f"trab_{lote}", saida)
    return saida, dur


def _dur(arq):
    return narracao.duracao(str(arq))


VIDEO_FALA = pal(2.0, 4.0, "olha faturamos duzentos reais") + pal(12.0, 14.0, "chegamos mercedes estacionamento agora")
NARR = (pal(0.5, 3.0, "bom dia rapaziada") + pal(4.5, 6.5, "faturamos duzentos reais hoje")
        + pal(8.0, 11.0, "depois fomos embora para casa") + pal(13.5, 16.0, "chegamos mercedes estacionamento enfim"))


def test_montado_som_original_nunca_zerado(lote_narracao, tmp_path):
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR)
    assert narracao.ativa(lote)
    est = narracao.ler_estado(lote)
    assert len(est["ancoras"]) >= 2                           # "faturamos..." e "chegamos mercedes..." casaram
    saida, dur = _render(lote, item, tmp_path)
    assert abs(_dur(saida) - dur) < 0.25
    narr_db, orig_db = _rms(saida, 5.0, 4.0, 1000), _rms(saida, 5.0, 4.0, 220)
    assert narr_db > orig_db + 6                              # narração na frente
    assert orig_db > -70                                      # o som do vídeo continua lá (zerado seria < -90)
    txt = (tmp_path / f"trab_{lote}" / "narr.ass").read_text(encoding="utf-8")
    assert "Style: Narr,Montserrat ExtraBold" in txt and ",1,3.8,4,2," in txt and "&H00000000,&H70000000" in txt  # só letra branca, sem tarja
    rel = item["relatorio_render"]
    assert rel["lufs"] is None or -16.5 <= rel["lufs"] <= -11.5


def test_montado_volume_ajustavel_e_sem_abafar(lote_narracao, tmp_path):
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR, nome="n_vol")
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    com_abafar, _ = _render(lote, item, tmp_path)
    narracao.ajustar(lote, {"abafar": False}, cfg)
    sem_abafar = tmp_path / "sem_abafar.mp4"
    narracao.renderizar(lote, item, cfg, tmp_path / "trab_sem", sem_abafar)
    assert _rms(sem_abafar, 5.0, 4.0, 220) > _rms(com_abafar, 5.0, 4.0, 220) + 3   # o abafar abaixa mais o som
    narracao.ajustar(lote, {"volume_original_db": -100}, cfg)
    assert narracao.ler_estado(lote)["volume_original_db"] == narracao.VOLUME_MIN   # nunca zera: para no mínimo
    baixo = tmp_path / "baixo.mp4"
    narracao.renderizar(lote, item, cfg, tmp_path / "trab_baixo", baixo)
    assert -85 < _rms(baixo, 5.0, 4.0, 220) < _rms(sem_abafar, 5.0, 4.0, 220)


def test_bruto_sem_imagem_congelada(lote_narracao, tmp_path):
    narr = pal(0.5, 4.0, "bom dia rapaziada vamos lá") + pal(5.0, 9.0, "hoje vamos rodar muito na rua") + pal(10, 13, "e fechamos o dia")
    lote, item = lote_narracao("bruto", pal(30, 32, "rodar muito rua"), narr, dur_video=60.0, dur_narr=14.0)
    saida, dur = _render(lote, item, tmp_path)
    assert abs(dur - (13 + 0.8 - 0.2)) < 0.6
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(saida), "-vf", "freezedetect=n=0.001:d=0.6",
                        "-an", "-f", "null", "-"], capture_output=True, timeout=120)
    assert "freeze_start" not in r.stderr.decode("utf-8", "replace")


def test_hibrido_fala_da_camera_sem_narracao_por_cima(lote_narracao, tmp_path):
    video = pal(3.0, 7.0, "olha só que dia bom hoje rapaziada") + pal(20.0, 24.0, "faturamos trezentos reais na mamãe")
    narr = pal(0.5, 3.0, "acordamos cedo hoje") + pal(4.0, 7.0, "pegamos o carro e saímos") + pal(8, 10.5, "voltamos para casa")
    lote, item = lote_narracao("hibrido", video, narr, dur_video=30.0, dur_narr=12.0)
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    ctx = narracao._contexto(lote, cfg)
    p = narracao.planejar(narracao.ler_estado(lote), ctx, narracao.narracao_em_cache(
        narracao.ler_estado(lote)["arquivo"], cfg))
    assert p["fala_camera"] and p["pecas"]
    saida, dur = _render(lote, item, tmp_path)
    for a, b in p["fala_camera"]:
        if b - a < 1.5:
            continue
        x, d = a + 0.4, b - a - 0.8
        assert _rms(saida, x, d, 1000) < _rms(saida, x, d, 220) - 15      # nada de narração na fala da câmera
    gap = next((pc for pc in p["pecas"]), None)
    assert _rms(saida, gap["o_ini"] + 0.3, 1.5, 220) > -50               # e o som original nunca some


def test_trocar_o_tipo_nao_transcreve_de_novo(lote_narracao, monkeypatch):
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR, nome="n_troca")
    from cortes_app import transcrever

    def proibido(*a, **k):
        raise AssertionError("não pode transcrever de novo")
    monkeypatch.setattr(transcrever, "_carregar_modelo", proibido)
    monkeypatch.setattr(narracao, "transcrever_narracao", proibido)
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    for t in ("bruto", "hibrido", "conversa", "vlog", "montado"):
        r = narracao.ajustar(lote, {"tipo": t}, cfg)
        assert r["tipo"] == t
        plano = pipeline.ler(lote, "plano.json")
        assert plano["edicao"]["tipo_video"] == t
        assert bool(plano["edicao"].get("narracao")) == (t in narracao.TIPOS_NARRACAO)
    # voltar para "conversa" devolve o roteiro só de fala
    narracao.ajustar(lote, {"tipo": "conversa"}, cfg)
    plano = pipeline.ler(lote, "plano.json")
    assert plano["edicao"]["trechos"] == plano["edicao"]["trechos_fala"]


def test_vlog_com_cenas_reais(app_isolado, video_sintetico):
    v = video_sintetico("deitado", dur=40.0)
    fala = [{"video": "V1", "inicio": 2.0, "fim": 10.0, "capitulo": "A"}, {"video": "V1", "inicio": 20.0, "fim": 30.0, "capitulo": "A"}]
    out = narracao.com_broll(fala, [{"id": "V1", "caminho": str(v), "duracao": 40.0}])
    assert [t for t in out if not t.get("sem_fala")] == fala
    assert any(t.get("sem_fala") and 10 <= t["inicio"] and t["fim"] <= 20 for t in out)


def test_video_preto_nao_vira_broll(app_isolado, video_sintetico):
    v = video_sintetico("preto", dur=30.0)
    fala = [{"video": "V1", "inicio": 2.0, "fim": 8.0}, {"video": "V1", "inicio": 20.0, "fim": 26.0}]
    assert narracao.com_broll(fala, [{"id": "V1", "caminho": str(v), "duracao": 30.0}]) == fala


# ---------------------------------------------------------------- pedidos de 15/12 (depois do vlog do dia 14)
def test_palavrao_ganha_bipe_e_a_voz_some(lote_narracao, tmp_path):
    narr = pal(0.5, 3.0, "bom dia rapaziada") + [[5.0, 5.6, "caralho", 0.9]] + pal(7.0, 9.0, "vamo que vamo")
    lote, item = lote_narracao("montado", [], narr, dur_video=12.0, dur_narr=11.0, nome="n_bipe", freq_narr=600)
    saida, _ = _render(lote, item, tmp_path)
    cfg0 = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    est = narracao.ler_estado(lote)
    plano = narracao.planejar(est, narracao._contexto(lote, cfg0), narracao.narracao_em_cache(est["arquivo"], cfg0))
    p = narracao.bipes_na_saida(narr, plano["pecas"], cfg0)        # (a narração começa +0,3 s: atraso do canal)
    x0, x1 = p[0]
    assert _rms(saida, x0 + 0.1, x1 - x0 - 0.2, 1000) > _rms(saida, 2.0, 0.6, 1000) + 20     # o bipe está lá
    assert _rms(saida, x0 + 0.1, x1 - x0 - 0.2, 600) < _rms(saida, 2.0, 0.6, 600) - 20       # e a voz sumiu
    txt = (tmp_path / f"trab_{lote}" / "narr.ass").read_text(encoding="utf-8")
    assert "C*RALHO" in txt
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    narracao.ajustar(lote, {"bipe_palavrao": False}, cfg)
    sem = tmp_path / "sem_bipe.mp4"
    narracao.renderizar(lote, item, cfg, tmp_path / "trab_sem_bipe", sem)
    assert _rms(sem, x0 + 0.1, x1 - x0 - 0.2, 1000) < -60


def test_fala_antiga_do_video_fica_quase_muda(lote_narracao, tmp_path):
    video = pal(10.0, 14.0, "aqui eu já tava me preparando pra sair")        # a narração antiga, dentro do vídeo
    lote, item = lote_narracao("montado", video, pal(0.5, 18.0, "uma narração nova bem comprida " * 3),
                               dur_video=20.0, dur_narr=19.0, nome="n_antiga", freq_narr=1000)
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    narracao.ajustar(lote, {"abafar": False}, cfg)            # só o efeito da fala antiga (sem o sidechain)
    saida, _ = _render(lote, item, tmp_path)
    p = narracao.planejar(narracao.ler_estado(lote), narracao._contexto(lote, cfg), narracao.narracao_em_cache(
        narracao.ler_estado(lote)["arquivo"], cfg))
    f = narracao._mapa_saida(p)
    dentro, fora = f(11.5), f(4.0)
    assert _rms(saida, dentro, 1.5, 220) < _rms(saida, fora, 1.5, 220) - 12        # -30 dB contra -8 dB
    assert _rms(saida, dentro, 1.5, 220) > -95                                     # quase mudo, não zerado


def test_placa_borrada_no_video_com_narracao(lote_narracao, tmp_path, monkeypatch):
    from cortes_app import placas
    caixa = {"inicio": 0.0, "fim": 20.0, "x": 0.25, "y": 0.45, "w": 0.4, "h": 0.06, "nota": 0.9, "n": 5, "t": 3.0}
    monkeypatch.setattr(placas, "placas_do_trecho", lambda *a, **k: [dict(caixa)])
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR, nome="n_placa")
    saida, _ = _render(lote, item, tmp_path)
    cfg = pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json"))
    narracao.ajustar(lote, {"placas": False}, cfg)
    sem = tmp_path / "sem_placa.mp4"
    narracao.renderizar(lote, item, cfg, tmp_path / "trab_sem_placa", sem)

    def quadro(arq):
        import numpy as np
        r = subprocess.run([FFMPEG, "-v", "error", "-ss", "6", "-i", str(arq), "-frames:v", "1", "-vf",
                            "scale=270:480,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=60)
        return np.frombuffer(r.stdout, np.uint8).astype(float).reshape(480, 270)
    dif = abs(quadro(saida) - quadro(sem))
    dentro = dif[int(480 * 0.46):int(480 * 0.50), int(270 * 0.3):int(270 * 0.6)].mean()
    fora = dif[int(480 * 0.10):int(480 * 0.30), :].mean()
    assert dentro > 8 and fora < 3          # só a caixa da placa mudou (borrada); o resto da imagem é o mesmo


# ---------------------------------------------------------------- conversa: igual à 1.4.0
def test_conversa_plano_igual_ao_de_antes(lote_sintetico, monkeypatch):
    """Lote de edição sem as opções novas: o plano (e o caminho do render) é exatamente o de antes da 1.4.1."""
    lt = lote_sintetico(nome="ed_ouro", modo="edicao", dur=20.0)
    dados = pipeline.ler(lt.id, "lote.json")
    videos = [{"id": "V1", "nome": "x", "caminho": lt.videos["V1"], "duracao": 20.0, "vertical": False,
               "transcricao": lt.transcricoes["V1"], "reacoes": [], "rostos": []}]
    cfg = pipeline.cfg_do_lote(dados)
    monkeypatch.setattr(pipeline, "_previa_e_marcar", lambda *a, **k: None)
    pipeline._analisar_edicao(lt.id, dados, videos, cfg, "")
    com_gancho = pipeline.ler(lt.id, "plano.json")
    monkeypatch.setattr(narracao, "preparar_edicao", lambda lote, dados, videos, cfg, item, **k: item)
    pipeline._analisar_edicao(lt.id, dados, videos, cfg, "")
    antes = pipeline.ler(lt.id, "plano.json")
    assert com_gancho == antes
    assert "tipo_video" not in com_gancho["edicao"] and "narracao" not in com_gancho["edicao"]
    assert not (lt.pasta / narracao.ARQ).exists()
    assert not narracao.ativa(lt.id)                         # o render segue pelo renderizar_corte de sempre
    assert pipeline.ler(lt.id, "lote.json") == dados


# ---------------------------------------------------------------- Google Drive (servidor falso local)
class _Drive(BaseHTTPRequestHandler):
    corpo = b""
    nome = "narração dia 14.m4a"
    tipo = "audio/mp4"

    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", self.tipo)
        self.send_header("Content-Length", str(len(self.corpo)))
        from urllib.parse import quote
        self.send_header("Content-Disposition", f"attachment; filename=\"x.m4a\"; filename*=UTF-8''{quote(self.nome)}")
        self.end_headers()
        self.wfile.write(self.corpo)

    def log_message(self, *a):
        pass


@pytest.fixture
def drive_falso(monkeypatch, tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Drive)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    monkeypatch.setattr(drive, "URL", f"http://127.0.0.1:{srv.server_address[1]}/download")
    yield _Drive
    srv.shutdown()


def test_drive_baixa_audio_com_nome_original(drive_falso, tmp_path):
    m4a = tmp_path / "a.m4a"
    _ff(["-f", "lavfi", "-i", "sine=f=500:d=2", "-c:a", "aac", str(m4a)])
    drive_falso.corpo, drive_falso.nome, drive_falso.tipo = m4a.read_bytes(), "narração dia 14.m4a", "audio/mp4"
    avisos = []
    arq = drive.baixar_arquivo("https://drive.google.com/file/d/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg/view?usp=drivesdk",
                               tmp_path / "baixados", progresso=lambda p, l: avisos.append(p))
    assert arq.name == "narração dia 14.m4a" and arq.exists()
    assert not list((tmp_path / "baixados").glob("*.parcial"))
    # de novo: já está lá, não baixa outra vez
    assert drive.baixar_arquivo("https://drive.google.com/open?id=1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg", tmp_path / "baixados") == arq


def test_drive_recusa_o_que_nao_e_midia(drive_falso, tmp_path):
    drive_falso.corpo, drive_falso.nome, drive_falso.tipo = b"MZ\x90\x00" + b"\x00" * 4000, "musica.mp3", "audio/mpeg"
    with pytest.raises(ValueError, match="não é um vídeo ou áudio"):
        drive.baixar_arquivo("https://drive.google.com/file/d/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg/view", tmp_path / "b")
    assert not any((tmp_path / "b").iterdir())                    # nada fica no disco
    drive_falso.corpo, drive_falso.nome = b"\x00" * 100, "programa.exe"
    with pytest.raises(ValueError, match="não é vídeo nem áudio"):
        drive.baixar_arquivo("https://drive.google.com/file/d/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg/view", tmp_path / "b")
    drive_falso.corpo, drive_falso.nome, drive_falso.tipo = b"<html>login</html>", "x.mp4", "text/html; charset=utf-8"
    with pytest.raises(RuntimeError, match="Qualquer pessoa com o link"):
        drive.baixar_arquivo("https://drive.google.com/file/d/1CPHrIxUHt5CPvFIibCXtnNqjyPVK5cRg/view", tmp_path / "b")


def test_drive_pelo_baixar_link_do_app(drive_falso, tmp_path):
    mp4 = tmp_path / "v.mp4"
    _ff(["-f", "lavfi", "-i", "testsrc2=s=320x180:d=2", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mp4)])
    drive_falso.corpo, drive_falso.nome, drive_falso.tipo = mp4.read_bytes(), "vlog dia 14.mp4", "video/mp4"
    arqs = pipeline.baixar_link("https://drive.google.com/file/d/1yBl6R0jvXNsTpA2PA9oOo_LMJF28GMOG/view", tmp_path / "d")
    assert [Path(a).name for a in arqs] == ["vlog dia 14.mp4"]


def test_musica_de_fundo_na_narracao_em_loop_e_abaixando(lote_narracao, tmp_path):
    """1.6.1 (M1): a música do lote entra na narração por cima: uma vez só sobre o áudio final (nunca por pedaço), em
    loop até o fim (faixa de 5 s num vídeo de ~18 s), abaixando sob a voz e com fade no fim."""
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR, nome="musica_narr")
    mus = tmp_path / "faixa.m4a"
    _ff(["-f", "lavfi", "-i", "sine=f=3000:d=5", "-c:a", "aac", str(mus)])
    cfg = dict(pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")), musica_edicao=True, musica_arquivo=str(mus),
               musica_pasta="", musica_lu_abaixo_voz=14)
    saida, trab = tmp_path / "com_musica.mp4", tmp_path / "trab_musica"
    dur = narracao.renderizar(lote, item, cfg, trab, saida)
    assert abs(_dur(saida) - dur) < 0.25
    assert item["relatorio_render"].get("musica") == "faixa.m4a" and "música faixa.m4a" in item["relatorio_render"]["linha"]
    final = (trab / "final.txt").read_text(encoding="utf-8")
    assert final.count("amultiply") == 1                          # mistura uma vez só, no áudio final
    for f in trab.glob("seg_*.txt"):
        assert "amultiply" not in f.read_text(encoding="utf-8")   # nada de música por pedaço
    # loop: depois que a faixa de 5 s acaba, a música continua (6-7 s e 12-13 s)
    assert _rms(saida, 6.0, 1.0, 3000) > -60 and _rms(saida, 11.3, 1.5, 3000) > -60
    # abaixa sob a voz: na narração ("depois fomos embora", 8-11 s) mais baixo que no vão sem fala (11,3-12,8 s)
    assert _rms(saida, 11.3, 1.5, 3000) > _rms(saida, 8.6, 1.5, 3000) + 4
    # fade no fim
    assert _rms(saida, dur - 0.35, 0.3, 3000) < _rms(saida, 11.3, 1.5, 3000) - 6
    # a voz continua na frente
    assert _rms(saida, 8.6, 1.5, 1000) > _rms(saida, 8.6, 1.5, 3000) + 6
    # a música não sobe o volume final: o total volta para -14 LUFS e o pico fica abaixo de -1,5 dBTP (com folga)
    assert "[mix]loudnorm=I=-14:TP=-1.5" in final
    rel = item["relatorio_render"]
    assert rel["lufs"] is not None and -15.0 <= rel["lufs"] <= -13.0, rel["lufs"]
    assert rel["pico_dbtp"] is None or rel["pico_dbtp"] <= -1.0, rel["pico_dbtp"]


def test_modo_seguro_na_narracao_processador_com_musica_e_bipe(lote_narracao, tmp_path, monkeypatch):
    """1.6.3: "Gerar no modo seguro" na narração por cima: tudo no processador (libx264, nunca a placa), teto maior;
    a música e o bipe do palavrão continuam (o modo seguro só tira camadas de imagem, e a narração não tem)."""
    from cortes_app import midia
    narr = NARR[:-4] + pal(13.5, 16.0, "chegamos caralho estacionamento enfim")
    lote, item = lote_narracao("montado", VIDEO_FALA, narr, nome="seguro_narr")
    mus = tmp_path / "faixa_s.m4a"
    _ff(["-f", "lavfi", "-i", "sine=f=3000:d=5", "-c:a", "aac", str(mus)])
    cfg = dict(pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")), musica_edicao=True, musica_arquivo=str(mus),
               musica_pasta="", render_seguro=True, encoder="auto")
    monkeypatch.setattr(midia, "escolher_encoder", lambda *a, **k: "h264_amf")   # o "auto" escolheria a placa
    tetos = []
    real = midia.rodar
    monkeypatch.setattr(midia, "rodar", lambda args, **kw: tetos.append((list(args), kw.get("timeout"),
                                                                           kw.get("duracao"))) or real(args, **kw))
    saida, trab = tmp_path / "seguro.mp4", tmp_path / "trab_seguro"
    narracao.renderizar(lote, item, cfg, trab, saida)
    rel = item["relatorio_render"]
    assert rel["encoder"] == "libx264" and rel["seguro"] is True and "modo seguro" in rel["linha"]
    assert rel.get("musica") == "faixa_s.m4a"
    assert not any("h264_amf" in a for a, _t, _d in tetos)
    assert all(t == pytest.approx(300.0 + 60.0 * max(d, 1.0)) for _a, t, d in tetos if t and d)
    assert "sin(2*PI*1000*t)" in (trab / "narr.txt").read_text(encoding="utf-8"), "o bipe continua"


def test_previa_travada_na_narracao_vai_direto_ao_processador(lote_narracao, tmp_path, monkeypatch):
    """1.6.3: a prévia DESTE vídeo travou (cfg["_previa_travou"], posto por pipeline.renderizar só para o item):
    a narração grava direto no processador (libx264), como o placa_item dos cortes/edição; sem o modo seguro."""
    from cortes_app import midia
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR, nome="travada_narr")
    cfg = dict(pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")), _previa_travou=True, encoder="auto")
    monkeypatch.setattr(midia, "escolher_encoder", lambda *a, **k: "h264_amf")   # o "auto" escolheria a placa
    vistos = []
    real = midia.rodar
    monkeypatch.setattr(midia, "rodar", lambda args, **kw: vistos.append(list(args)) or real(args, **kw))
    saida = tmp_path / "travada.mp4"
    narracao.renderizar(lote, item, cfg, tmp_path / "trab_travada", saida)
    rel = item["relatorio_render"]
    assert saida.is_file() and rel["encoder"] == "libx264" and "prévia travou" in (rel["queda"] or "")
    assert not rel.get("seguro")
    assert not any("h264_amf" in a for a in vistos)


def test_cartao_e_plim_no_valor_da_narracao(lote_narracao, tmp_path):
    """1.8.1 (pedido da dona): a narração diz "duzentos reais" e aparece o cartão com o plim, com e sem música."""
    from cortes_app import efeitos, sfx
    narr = pal(0.5, 3.0, "bom dia rapaziada") + pal(6.0, 8.0, "hoje faturamos 200 reais") + pal(13.5, 16.0, "chegamos mercedes estacionamento enfim")
    lote, item = lote_narracao("montado", VIDEO_FALA, narr, nome="cartao")
    est = narracao.ler_estado(lote)
    assert est["cartoes"] is True and narracao.para_tela(lote, pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")))["cartoes"] is True
    com, dur = _render(lote, item, tmp_path)
    ass = (tmp_path / f"trab_{lote}" / "cartoes.ass").read_text(encoding="utf-8")
    assert "200" in ass
    assert "1 cartão" in item["relatorio_render"]["linha"], item["relatorio_render"]["linha"]
    assert not any("cartões" in a for a in item["relatorio_render"]["avisos"])
    filtro = (tmp_path / f"trab_{lote}" / "final.txt").read_text(encoding="utf-8")
    assert "sx_ding" in filtro
    narracao.ajustar(lote, {"cartoes": False}, config.carregar())
    sem = tmp_path / "sem.mp4"
    it2 = pipeline.ler(lote, "plano.json")["edicao"]
    narracao.renderizar(lote, it2, pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")), tmp_path / "t2", sem)
    assert not (tmp_path / "t2" / "cartoes.ass").exists() and "cartão" not in it2["relatorio_render"]["linha"]
    assert abs(_dur(com) - _dur(sem)) < 0.1
    h, m, seg = re.search(r"Dialogue: \d+,(\d+):(\d+):([\d.]+),", ass).groups()      # a narração é reencaixada: o tempo vem do arquivo
    quando = int(h) * 3600 + int(m) * 60 + float(seg)

    def quadro(arq, t):
        r = subprocess.run([FFMPEG, "-v", "error", "-ss", str(t), "-i", str(arq), "-frames:v", "1", "-vf", "scale=90:160,format=gray", "-f",
                            "rawvideo", "-"], capture_output=True, check=True).stdout
        return r
    dif = lambda t: sum(abs(a - b) for a, b in zip(quadro(com, t), quadro(sem, t))) / (90 * 160)  # noqa: E731
    assert max(dif(quando + x) for x in (0.4, 0.7, 1.0)) > 2 * max(dif(2.0), 0.3)          # a imagem muda só na hora do valor
    assert sfx.caminho(efeitos.ARQUIVO_SFX.get("ding", "ding"))


def test_lote_antigo_continua_sem_cartao(lote_narracao, tmp_path):
    lote, item = lote_narracao("montado", VIDEO_FALA, NARR, nome="antigo")
    est = narracao.ler_estado(lote)
    est.pop("cartoes")
    narracao.gravar_estado(lote, est)
    _render(lote, item, tmp_path)
    assert "cartão" not in item["relatorio_render"]["linha"]
