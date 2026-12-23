"""1.8.1: "Escolher vídeos": a janela mostra os arquivos e devolve um ou vários; a janela em si é trocada por uma resposta pronta."""
import json
from types import SimpleNamespace

from cortes_app import config, servidor


def test_escolher_videos(cliente, tmp_path, monkeypatch):
    for n in ("GH010600.MP4", "GH010596.MP4", "nota.txt"):
        (tmp_path / n).write_bytes(b"x")
    pedidos = []

    def janela(args, **k):
        pedidos.append(args)
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({"p": [str(tmp_path / n) for n in ("GH010600.MP4", "nota.txt", "GH010596.MP4", "sumiu.mp4")]}))
    monkeypatch.setattr(servidor.subprocess, "run", janela)
    r = cliente.post("/api/escolher_videos").json()
    assert [c[-12:] for c in r["caminhos"]] == ["GH010596.MP4", "GH010600.MP4"]          # só vídeo que existe, em ordem
    assert config.carregar()["ultima_pasta_videos"] == str(tmp_path)
    assert "askopenfilenames" in pedidos[0][3] and "*.mp4" in pedidos[0][6]
    compile(pedidos[0][3], "janela", "exec")
    monkeypatch.setattr(servidor.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stderr="", stdout='{"p": []}'))
    assert cliente.post("/api/escolher_videos").json() == {"caminhos": []}
    monkeypatch.setattr(servidor.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stderr="sem tela", stdout=""))
    assert cliente.post("/api/escolher_videos").status_code == 500
    monkeypatch.setattr(servidor.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stderr="", stdout='{"p": []}'))
    assert cliente.post("/api/escolher_videos").status_code == 200                       # a trava soltou depois do erro
