"""Crítico 1.6 (P3): nome de áudio com unidade/UNC, lote com "../" no agendamento, GET com caminho de rede (hash NTLM)
ou vindo de outro site, .parcial único e limpo (exportar, Drive), prévia de animação concorrente e cache limitado,
envio grande recusado enquanto chega (sem guardar tudo antes) e download de música com tempo máximo e cancelar."""
import json
import threading
import time
from pathlib import Path

import pytest

from cortes_app import agenda_dia, animacoes, config, exportar, musica_yt, pipeline

pytestmark = pytest.mark.api


def test_audio_da_musica_so_dentro_da_pasta(cliente):
    pasta = musica_yt.pasta("audios")
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "corte 1.mp3").write_bytes(b"ID3" + b"\x00" * 100)
    assert cliente.get("/api/musica/audio/corte%201.mp3").status_code == 200
    for ruim in ("C:x.mp3", "C%3Ax.mp3", "..%5C..%5Cx.mp3", "%5C%5Csrv%5Cs%5Cx.mp3", "x.mp3%3Afluxo.mp3", ".x.mp3",
                 "corte%201.mp3%00.mp3"):
        assert cliente.get(f"/api/musica/audio/{ruim}").status_code == 404, ruim


def test_agenda_ignora_lote_com_caminho(app_isolado):
    fora = config.LOTES.parent / "fora"
    fora.mkdir(parents=True)
    (fora / "plano.json").write_text(json.dumps({"modo": "cortes", "cortes": [{"id": "C1"}]}), encoding="utf-8")
    antes = (fora / "plano.json").read_text(encoding="utf-8")
    n = agenda_dia.aplicar([{"lote": "../fora", "item_id": "C1", "para": {"dia": "2026-12-16", "horario": "09:00"}},
                            {"lote": "x", "item_id": "../C1", "para": {"dia": "2026-12-16", "horario": "09:00"}}])
    assert n == 0 and (fora / "plano.json").read_text(encoding="utf-8") == antes


@pytest.mark.parametrize("rota", ["/api/miniatura_video?caminho={c}", "/api/narracao/arquivo?caminho={c}",
                                  "/api/pasta_videos?caminho={c}"])
def test_get_com_caminho_de_rede_ou_de_outro_site(cliente, rota):
    for unc in ("%5C%5Catacante%5Cs%5Cx.mp4", "//atacante/s/x.mp4", "%5C%5C%3F%5CUNC%5Catacante%5Cx.mp4"):
        r = cliente.get(rota.format(c=unc))
        assert r.status_code == 400 and "rede" in r.json()["detail"], (rota, unc)
    local = rota.format(c="%2Fnao%2Fexiste.mp4")
    assert cliente.get(local, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert cliente.get(local, headers={"Sec-Fetch-Site": "same-site"}).status_code == 403
    assert cliente.get(local, headers={"Sec-Fetch-Site": "same-origin"}).status_code != 403
    assert cliente.get(local, headers={"Sec-Fetch-Site": "none"}).status_code != 403


def test_arquivo_do_lote_de_outro_site(cliente):
    assert cliente.get("/api/lotes/l1/arquivo/prontos/a.mp4", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_exportar_limpa_parcial_no_erro(app_isolado, tmp_path, monkeypatch):
    orig = tmp_path / "a.mp4"
    orig.write_bytes(b"x" * 300_000)
    dest = tmp_path / "pen"
    dest.mkdir()
    est = {"id": "abc123", "cancelar": False, "bytes_feitos": 0, "bytes_total": 300_000, "pulados": 0, "feitos": 0,
           "estado": "copiando", "progresso": 0.0, "atual": "", "erro": None, "inicio": time.time(), "fim": None}
    it = {"titulo": "a", "nome": "a.mp4", "tamanho": 300_000, "origem": str(orig), "legenda": ""}

    def falha(a, b):
        raise OSError(5, "Erro de E/S (pen drive saiu)")
    monkeypatch.setattr(exportar.os, "replace", falha)
    exportar._copiar(est, [it], dest, False)
    assert est["estado"] == "erro" and not list(dest.glob("*.parcial")), list(dest.iterdir())


def test_drive_parcial_unico(app_isolado, tmp_path, monkeypatch):
    from cortes_app import drive
    vistos = []

    class Resp:
        headers = {"Content-Disposition": 'attachment; filename="v.mp4"', "Content-Length": "10"}

        def iter_content(self, n):
            vistos.append([p.name for p in tmp_path.glob("*.parcial")])
            yield b"0123456789"

        def close(self):
            pass
    monkeypatch.setattr(drive, "_abrir", lambda sess, fid, inicio=0: Resp())
    monkeypatch.setattr(drive, "FOLGA_DISCO", 0)
    monkeypatch.setattr(drive, "conferir_midia", lambda p: (_ for _ in ()).throw(ValueError("não é mídia")))
    for _ in range(2):
        with pytest.raises(ValueError):
            drive.baixar_arquivo("https://drive.google.com/file/d/abcdefghijklmnopqrstuvwxyz12/view", tmp_path,
                                 sess=object())
    nomes = [n for lista in vistos for n in lista]
    assert len(nomes) == 2 and nomes[0] != nomes[1] and all(n.startswith("v.mp4.") for n in nomes)
    assert not list(tmp_path.glob("*.parcial"))


@pytest.mark.midia
def test_previa_de_animacao_concorrente_e_cache(app_isolado, monkeypatch):
    res, erros = [], []

    def gerar():
        try:
            res.append(animacoes.previa("circulo", {"x_pct": 31}))
        except Exception as e:  # noqa: BLE001
            erros.append(e)
    ts = [threading.Thread(target=gerar) for _ in range(3)]
    [t.start() for t in ts]
    [t.join(120) for t in ts]
    assert not erros and len(res) == 3 and res[0].is_file()
    pasta = config.CACHE / "animacoes"
    assert not [p for p in pasta.iterdir() if p.name.startswith("trab_") or ".parcial." in p.name]
    monkeypatch.setattr(animacoes, "CACHE_MAX_ARQUIVOS", 2)
    for i in range(4):
        (pasta / f"velha_{i}.mp4").write_bytes(b"x" * 2000)
        t = time.time() - 1000 + i
        import os
        os.utime(pasta / f"velha_{i}.mp4", (t, t))
    animacoes._limpar_cache(pasta)
    assert len(list(pasta.glob("*.mp4"))) == 2


def test_envio_grande_recusado_enquanto_chega(cliente):
    from cortes_app import pacote_canal
    grande = pacote_canal.MAX_ZIP + 2 * 1024 * 1024

    def corpo():                      # sem content-length (chunked): a rota conta o que chega e para
        yield b"--b\r\nContent-Disposition: form-data; name=\"arquivo\"; filename=\"p.zip\"\r\n" \
              b"Content-Type: application/zip\r\n\r\n"
        enviado = 0
        while enviado < grande:
            yield b"\x00" * (1024 * 1024)
            enviado += 1024 * 1024
        yield b"\r\n--b--\r\n"
    r = cliente.post("/api/canais/pacote/conferir", content=corpo(),
                     headers={"Content-Type": "multipart/form-data; boundary=b"})
    assert r.status_code == 413
    r = cliente.post("/api/transcrever_pedido", content=b"x" * 10,
                     headers={"Content-Type": "multipart/form-data; boundary=b", "Content-Length": str(50 * 1024 * 1024)})
    assert r.status_code == 413


def test_ytdlp_com_tempo_maximo_e_cancelar(app_isolado, yt_falso):
    yt_falso("import time\ntime.sleep(60)\n")
    t0 = time.monotonic()
    cod, linhas = pipeline._rodar_ytdlp(["--", "https://www.youtube.com/watch?v=abcdefghijk"], timeout=1)
    assert cod == 1 and linhas[-1] == "ERROR: tempo esgotado" and time.monotonic() - t0 < 15
    t0 = time.monotonic()
    cod, linhas = pipeline._rodar_ytdlp(["--", "https://www.youtube.com/watch?v=abcdefghijk"],
                                        cancelar=lambda: time.monotonic() - t0 > 1)
    assert cod == 1 and linhas[-1] == "ERROR: cancelado" and time.monotonic() - t0 < 15


def test_musica_cancelar_download(app_isolado, yt_falso, monkeypatch):
    yt_falso("import time\ntime.sleep(60)\n")
    monkeypatch.setattr(musica_yt, "_tentativas_login", lambda *a: [[]], raising=False)
    fid = musica_yt.baixar("abcdefghijk", "Teste")
    time.sleep(1.0)
    assert musica_yt.apagar(fid) is True                 # ainda baixando: cancela
    t0 = time.time()
    while musica_yt.baixando() and time.time() - t0 < 20:
        time.sleep(0.2)
    assert musica_yt.baixando() == 0 and musica_yt.faixa(fid) is None
