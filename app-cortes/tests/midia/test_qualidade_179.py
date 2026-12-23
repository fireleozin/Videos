"""1.7.9: a qualidade pedida é a que vem (deitado e em pé, 4K incluído), as qualidades reais do link e os tipos de áudio."""
import json
import subprocess
import sys

import pytest

from cortes_app import pipeline, servidor
from test_baixar_mp3_178 import _codec, site  # noqa: F401

pytestmark = pytest.mark.midia


def _video(em_pe, maior=2160):
    """Lista de formatos como a do YouTube: H.264 só até 1080p; VP9 até 4K."""
    fs = [{"format_id": "m4a", "url": "https://x.invalid/a", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "filesize": 5_000_000, "abr": 128},
          {"format_id": "opus", "url": "https://x.invalid/o", "ext": "webm", "vcodec": "none", "acodec": "opus", "filesize": 6_000_000, "abr": 140}]
    for res, lado in ((360, 640), (480, 854), (720, 1280), (1080, 1920), (1440, 2560), (2160, 3840)):
        for cod, ext, mb in (("avc1.640028", "mp4", res // 2), ("vp9", "webm", res // 3)):
            if res <= maior and not (cod[0] == "a" and res > 1080):
                w, h = (res, lado) if em_pe else (lado, res)
                fs.append({"format_id": f"{cod[:3]}_{res}", "url": "https://x.invalid/v", "ext": ext, "width": w, "height": h, "vcodec": cod,
                           "acodec": "none", "filesize": mb * 10**6, "tbr": mb, "fps": 30, "protocol": "https"})
    return {"id": "abcdefghijk", "title": "t", "duration": 600, "extractor": "youtube", "extractor_key": "Youtube", "webpage_url": "https://x.invalid", "formats": fs}


@pytest.mark.parametrize("em_pe,maior,pedido,vem", [
    (False, 2160, "melhor", "vp9_2160+m4a"), (False, 2160, "1440p", "vp9_1440+m4a"), (False, 2160, "1080p", "avc_1080+m4a"),
    (True, 1080, "1080p", "avc_1080+m4a"), (True, 1080, "720p", "avc_720+m4a"), (True, 1080, "2160p", "avc_1080+m4a"),
    (False, 720, "1080p", "avc_720+m4a")])
def test_vem_a_qualidade_pedida(tmp_path, em_pe, maior, pedido, vem):
    arq = tmp_path / "i.json"
    arq.write_text(json.dumps(_video(em_pe, maior)))
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-warnings", "--simulate", "--load-info-json", str(arq), "-O", "%(format_id)s",
                        *pipeline._formato_ytdlp(pedido)], capture_output=True, text=True)
    assert r.stdout.strip() == vem, r.stderr


def test_qualidades_do_link_com_tamanho():
    ops = pipeline._opcoes_do_video(_video(False))
    assert [o["qualidade"] for o in ops] == ["2160p", "1440p", "1080p", "720p", "480p", "360p"]
    assert ops[2]["tamanho"] == 540_000_000 + 5_000_000               # o H.264 (o que baixa) mais o som M4A
    assert [o["qualidade"] for o in pipeline._opcoes_do_video(_video(True, 1080))][0] == "1080p"
    sem = {"duration": None, "formats": [{"width": 576, "height": 1024, "vcodec": "h264", "acodec": "aac"}, {"vcodec": "none"}, None, {"width": "x"}]}
    assert pipeline._opcoes_do_video(sem) == [{"qualidade": "576p", "nome": "576p", "tamanho": None, "h264": True}] and pipeline._opcoes_do_video({}) == []


@pytest.mark.parametrize("saida,motivo", [
    ((1, ["ERROR: qualquer"]), "sem_info"), ((0, ["nada"]), "sem_info"), ((0, ['{"_type": "playlist", "title": "L", "entries": []}']), "playlist"),
    ((1, ["ERROR: Video unavailable"]), "indisponivel"), ((1, ["ERROR: Sign in to confirm you're not a bot"]), "login")])
def test_consulta_que_nao_da_certo_diz_o_motivo(app_isolado, monkeypatch, saida, motivo):
    monkeypatch.setattr(pipeline, "_rodar_ytdlp", lambda *a, **k: saida)
    r = pipeline.consultar_link(f"https://exemplo.com/{motivo}/{len(saida[1][0])}")
    assert r["opcoes"] == [] and r["motivo"] == motivo


def test_uma_consulta_por_vez_e_sem_repetir(app_isolado, monkeypatch):
    import threading
    import time
    chamadas, canceladas = [], []

    def lento(args, progresso=None, timeout=None, cancelar=None):
        chamadas.append(args[-1])
        fim = time.time() + (5 if "velho" in args[-1] else 0.4)
        while time.time() < fim:
            if cancelar():
                canceladas.append(args[-1])
                return 1, ["ERROR: cancelado"]
            time.sleep(0.02)
        return 0, ['{"title": "t", "duration": 10, "formats": [{"width": 1920, "height": 804, "vcodec": "avc1", "acodec": "mp4a"}]}']
    monkeypatch.setattr(pipeline, "_rodar_ytdlp", lento)
    res = []
    fios = [threading.Thread(target=lambda u=u: res.append((u, pipeline.consultar_link(u)))) for u in ["https://e.com/velho"] + ["https://e.com/novo"] * 4]
    for f in fios:
        f.start()
        time.sleep(0.05)
    for f in fios:
        f.join(10)
    assert chamadas == ["https://e.com/velho", "https://e.com/novo"] and canceladas == ["https://e.com/velho"]
    novos = [r for u, r in res if "novo" in u]
    assert len(novos) == 4 and all(r["opcoes"][0]["nome"] == "1080p" and r["opcoes"][0]["qualidade"] == "804p" for r in novos)
    pipeline.consultar_link("https://e.com/novo")
    assert len(chamadas) == 2


def test_consulta_de_verdade_num_site_local(app_isolado, cliente, site):  # noqa: F811
    r = cliente.post("/api/downloads/consultar", json={"url": f"{site}/musica.mp4"})
    assert r.status_code == 200 and r.json()["titulo"] == "musica"
    assert cliente.post("/api/downloads/consultar", json={"url": "-J"}).status_code == 400


@pytest.mark.parametrize("tipo,codec", [("m4a", "aac"), ("wav", "pcm_s16le")])
def test_tipos_de_audio(app_isolado, tmp_path, site, tipo, codec):  # noqa: F811
    arqs = pipeline.baixar_link(f"{site}/musica.mp4", tmp_path / "d", tipo)
    c, dur = _codec(arqs[0])
    assert arqs[0].endswith(f".{tipo}") and c == codec and abs(float(dur) - 4) < 0.2


def test_facebook_tem_nome():
    assert servidor._plataforma("https://www.facebook.com/watch?v=1") == servidor._plataforma("https://pt-br.facebook.com/reel/1") == "facebook"
    assert servidor._plataforma("https://exemplo.com/?u=facebook.com") == "outro"
