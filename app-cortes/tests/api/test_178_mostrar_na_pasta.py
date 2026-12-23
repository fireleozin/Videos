"""1.7.8: "Mostrar na pasta" das músicas e dos downloads abre o arquivo certo, e só arquivos do app/da lista."""
import pytest
from fastapi import HTTPException

from cortes_app import explorador, musica_api, musica_yt


def test_musica(tmp_path, monkeypatch):
    arq = tmp_path / "a.m4a"
    arq.write_bytes(b"x")
    abriu = []
    monkeypatch.setattr(explorador, "mostrar", lambda c: abriu.append(str(c)))
    monkeypatch.setattr(musica_yt, "faixa", lambda fid: {"arquivo": str(arq)} if fid == "yt_abc" else None)
    assert musica_api.abrir_pasta({"id": "yt_abc"})["caminho"] == str(arq) and abriu == [str(arq)]
    with pytest.raises(HTTPException) as e:
        musica_api.abrir_pasta({"id": "../../x"})
    assert e.value.status_code == 404
    arq.unlink()
    with pytest.raises(HTTPException):
        musica_api.abrir_pasta({"id": "yt_abc"})
    assert len(abriu) == 1
