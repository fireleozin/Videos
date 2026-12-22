"""A narração por cima (narracao.renderizar) sai igual ao commit 82f0b42, o ponto de partida do Destaq Cut. O retrato foi
tirado daquele código:  python3 tests/ensaio_seco.py <app-cortes do 82f0b42> <igualdade_narracao.json.gz> narracao"""
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import ensaio_seco as seco  # noqa: E402

RETRATO = json.loads(gzip.decompress(
    (Path(__file__).parents[1] / "dados" / "destaq" / "igualdade_narracao.json.gz").read_bytes()))


@pytest.fixture
def ensaiar(app_isolado, tmp_path):
    videos = {"V1": seco.clipe(tmp_path / "deitado.mp4"), "V2": seco.clipe(tmp_path / "empe.mp4", em_pe=True)}

    def fazer(nome, **k):
        tipo, item, cfg, render = seco.planos_narracao()[nome]
        return seco.ensaio_narracao(tipo, item, videos, tmp_path, cfg, **k, **render)
    return fazer


def diferencas(antes, agora, onde="") -> list:
    """O que mudou, no menor pedaço: o campo, a linha do arquivo ou o item da lista."""
    if type(antes) is type(agora):
        if isinstance(antes, dict):
            return [d for k in sorted({*antes, *agora}) for d in diferencas(antes.get(k), agora.get(k), f"{onde} > {k}")]
        if isinstance(antes, list) and len(antes) == len(agora):
            return [d for k, (x, y) in enumerate(zip(antes, agora)) for d in diferencas(x, y, f"{onde} [{k}]")]
        if isinstance(antes, str) and "\n" in antes and antes.count("\n") == agora.count("\n"):
            return diferencas(antes.split("\n"), agora.split("\n"), f"{onde}, linha")
    return [] if antes == agora else [f"{onde}\n   antes: {antes}\n   agora: {agora}"]


def test_os_casos_sao_os_do_retrato():
    assert set(RETRATO) == set(seco.planos_narracao())


@pytest.mark.parametrize("nome", seco.planos_narracao())
def test_narracao_sai_igual_ao_ponto_de_partida(nome, ensaiar):
    dif = diferencas(RETRATO[nome], ensaiar(nome), nome)
    assert not dif, f"{len(dif)} diferença(s) na narração:\n" + "\n".join(dif[:8])


def test_o_retrato_exercita_o_que_promete():
    """Um retrato vazio também seria "igual": confere que as falas difíceis estão mesmo nele."""
    r = RETRATO
    assert "ÀS ONZE" in r["narracao"]["narr.ass"] and "11:30" in r["narracao_algarismo"]["narr.ass"]
    assert "}1.080{" in r["narracao_algarismo"]["narr.ass"] and "100%" in r["narracao_algarismo"]["narr.ass"]
    assert "350" in r["narracao_fala_camera"]["fala.ass"] and "CARAMBA" in r["narracao_fala_camera"]["fala.ass"]
    assert "p*rra c*ralho" in r["narracao_curta"]["fala.ass"] and r["narracao_curta"]["dur"] == r["narracao_fala_camera"]["dur"] - 3
    segura = r["narracao_segura"]
    assert segura["item"]["relatorio_render"]["seguro"] and "libx264" in segura["comandos"][0]["args"]
    assert "amultiply" in segura["final.txt"] and "gblur" in segura["seg_0000.txt"]           # música e placa
    for caso in r.values():
        assert len(caso["bipes"]) == 2, "os dois palavrões colados são dois bipes"
        assert "silêncio(s) longo(s)" in caso["item"]["relatorio_render"]["avisos"][0]


# ---------------------------------------------------------------- a única mudança, de propósito
def test_mudanca_registrada_numero_em_algarismo_demorado(ensaiar):
    """Commit 6b20f92: a folga de tempo do número juntado olha só a própria palavra. Na fala da câmera "ganhei trezentos e
    cinquenta reais e rodei 86km", com o "86km" esticado pelo Whisper por 2,2 s, o "86KM" ficava 2,55 s na tela
    (5,44 a 7,99) só porque OUTRO número da fala, o "350", tinha sido juntado; agora fica 0,95 s (5,44 a 6,39), como já era
    numa fala sem número juntado. A legenda da própria narração (narr.ass) não passa por essa conta."""
    fala = seco.ditas(2.5, "ganhei trezentos e cinquenta reais e rodei 86km")
    fala[-1][1] = round(fala[-1][0] + 2.2, 2)
    res = ensaiar("narracao_fala_camera", na_camera={"V1": fala, "V2": []})
    linha = [x for x in res["fala.ass"].splitlines() if "86KM" in x][-1]
    assert linha.startswith("Dialogue: 1,0:00:05.44,0:00:06.39,Leg,")        # no 82f0b42: 0:00:05.44,0:00:07.99
