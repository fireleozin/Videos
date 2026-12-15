"""Música do YouTube com a internet de verdade (1.5.0). NUNCA roda no CI: só à mão, com CORTES_TESTE_REDE=1
    CORTES_TESTE_REDE=1 CORTES_TESTE_TMP=<pasta de rascunho> pytest tests/test_rede_musica.py -q
Busca pelo nome (ytsearch), trecho de 20 s para ouvir e o download só do áudio de UMA faixa curta Creative Commons
(Kevin MacLeod, CC BY), que fica na pasta temporária do teste e é apagada no fim (nunca no repositório)."""
import time

import pytest

from cortes_app import musica_yt

pytestmark = pytest.mark.rede

BUSCA = "Kevin MacLeod Monkeys Spinning Monkeys"


def test_busca_previa_e_download_de_verdade(app_isolado):
    res = musica_yt.buscar(BUSCA)
    assert res, "a busca não trouxe nada"
    curtas = [r for r in res if r["duracao"] and 60 <= r["duracao"] <= 300 and not r["ao_vivo"]]
    assert curtas, res
    alvo = curtas[0]
    try:
        trecho = musica_yt.previa(alvo["video_id"], alvo["duracao"])
    except ConnectionError as e:          # IP de servidor (nuvem): o YouTube pede "confirme que não é um robô"
        if "login" in str(e):
            pytest.skip(f"a busca funcionou; o YouTube pediu login para baixar deste IP ({e})")
        raise
    musica_yt.conferir_audio_curto(trecho)
    musica_yt.aceitar_aviso("danilo")
    fid = musica_yt.baixar(alvo["video_id"], alvo["titulo"], alvo["autor"], alvo["duracao"])
    t0 = time.time()
    while time.time() - t0 < 240:
        f = next(x for x in musica_yt.listar() if x["id"] == fid)
        if f["estado"] in ("pronto", "erro"):
            break
        time.sleep(1)
    assert f["estado"] == "pronto", f
    info = musica_yt.conferir_audio(__import__("pathlib").Path(f["arquivo"]))
    assert abs(info["duracao"] - alvo["duracao"]) < 5
    assert f["bpm"] and 60 <= f["bpm"] <= 200
    print("faixa:", f["titulo"], f["bpm"], "BPM", info)
    musica_yt.apagar(fid)
