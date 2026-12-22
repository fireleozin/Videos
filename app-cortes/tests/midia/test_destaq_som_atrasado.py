"""Arquivo em que o som (ou a imagem) começa depois: quadro, apito, bipe e placa no lugar certo na base, na janela e no final.

O conteúdo anda junto com o fluxo dele: com o som 0,4 s atrasado, o apito dos 3 s cai em 3,4 s do relógio do arquivo."""
import copy
import subprocess

import numpy as np
import pytest

import test_destaq_base_midia as M
from cortes_app import midia
from cortes_app.destaq import base as B, janela as J
from test_destaq_base_midia import pronto  # noqa: F401  (fixture)

pytestmark = pytest.mark.midia
ATRASO = 0.4
FALA = [[1.0, 1.4, "hoje", 0.9], [4.0, 4.4, "caralho", 0.9], [5.0, 5.4, "mano", 0.9]]         # como o Whisper dá: a partir do som


@pytest.fixture(scope="module")
def cena(tmp_path_factory):
    p = tmp_path_factory.mktemp("atraso é")
    M.gerar(p / "v0.mp4", 7.0)

    def ff(*a):
        subprocess.run([M.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)
    ff("-i", p / "v0.mp4", "-f", "lavfi", "-i", r"aevalsrc=0.2*sin(2*PI*220*t)+0.5*sin(2*PI*2000*t)*between(t\,3\,3.1):s=48000:d=7",
       "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", p / "v.mp4")
    for que, v, a in (("som", "0:v", "1:a"), ("imagem", "1:v", "0:a")):
        ff("-i", p / "v.mp4", "-itsoffset", ATRASO, "-i", p / "v.mp4", "-map", v, "-map", a, "-c", "copy", p / f"{que}.mp4")
    return p


def onde(arq, f):
    """(começo, fim) do tom de f Hz, em s."""
    cru = subprocess.run([M.FFMPEG, "-v", "error", "-i", str(arq), "-af", f"bandpass=f={f}:w=60", "-ac", "1", "-ar", "48000", "-f", "f32le",
                          "-"], capture_output=True, check=True).stdout
    s = np.convolve(np.abs(np.frombuffer(cru, np.float32)), np.ones(480) / 480, "same")
    ix = np.where(s > s.max() * 0.5)[0]
    return ix[0] / 48000, ix[-1] / 48000


@pytest.mark.parametrize("que", ["som", "imagem"])
def test_tudo_no_relogio_do_arquivo(pronto, cena, tmp_path, que):  # noqa: F811
    f = str(cena / f"{que}.mp4")
    v0, a0 = (ATRASO, 0.0) if que == "imagem" else (0.0, ATRASO)
    assert B.atrasos(f) == pytest.approx((v0, a0), abs=0.03) and B.atrasos(cena / "v.mp4") == (0.0, 0.0)
    cfg = dict(pronto, limpar_audio=False)
    # a escuta antiga pulava o começo do arquivo nos dois casos (com a imagem atrasada, até o pacote de som mais perto dela)
    fala = B.falas_no_relogio(f, FALA)
    assert fala[1][0] == pytest.approx(4.0 + ATRASO, abs=0.1) and FALA[1][0] == 4.0
    pulo = fala[1][0] - 4.0
    antiga = [[x - pulo + a0, y - pulo + a0, *r] for x, y, *r in FALA]             # o que ela gravou para um palavrão em 4 + a0
    fala = B.falas_no_relogio(f, antiga)
    inteira = B.falas_no_relogio(f, {"palavras": antiga, "segmentos": [{"ini": 1.0, "fim": 2.0, "texto": "x"}]})
    assert B.falas_no_relogio(f, inteira) == inteira and inteira["palavras"] == fala                                     # não soma duas vezes
    ouvido = np.abs(midia.audio_16k(f))                     # o que o Whisper, a energia e o detector de voz leem conta do arquivo
    assert len(ouvido) / 16000 == pytest.approx(7 + a0, abs=0.05) and (not a0 or ouvido[:int(16000 * (a0 - 0.05))].max() < 1e-3)
    assert len(midia.audio_16k(f, 2.0, 1.0)) == pytest.approx(16000, abs=400)

    def corte(ini, projeto=True):
        c = M.corte(formato="horizontal", modo="cinema", trechos=[{"id": "t1", "video": "V1", "inicio": ini, "fim": 6.5}])
        return c if projeto else dict({k: x for k, x in c.items() if k != "manter_tudo"}, _plano_versao=2)

    def conferir(imagem, som, ini, ks=(0, 5, 20, 60, 100)):
        qs = M.quadros(imagem, 960, 540)
        for k in ks:
            assert M.numero(qs[k]) == max(round((ini + k / 30 - v0) * 30), 0), (ini, k)
        assert not [x for x in map(M.letras, qs[::3]) if x]
        assert onde(som, 2000)[0] + ini == pytest.approx(3 + a0, abs=0.035)
        de, ate = onde(som, 1000)
        assert (de + ini, ate + ini) == pytest.approx((4 + a0, 4.4 + a0), abs=0.05)
    c = corte(0)
    r = B.fazer_pedaco(f, "V1", 0, 6, c, cfg, tmp_path / "b.mp4")
    conferir(r["arquivo"], B.fazer_som(f, "V1", c, cfg, tmp_path / "b.m4a", falas={"V1": fala})["arquivo"], 0)
    for ini, projeto in ((0, True), (1.0, True), (0, False), (1.0, False)):           # e a edição de hoje, que tinha o mesmo furo
        saida = tmp_path / f"f{ini}{projeto}.mp4"
        M.renderizar.renderizar_corte(corte(ini, projeto), {"V1": f}, {"V1": {"palavras": copy.deepcopy(antiga), "segmentos": []}}, dict(cfg),
                                      tmp_path / f"t{ini}{projeto}", saida, previa=True)
        conferir(saida, saida, ini, *([] if projeto else [(0, 5, 20, 60)]))        # depois disso a edição dá zoom sozinha
    j = J.renderizar_janela(corte(0), {"V1": f}, {"V1": fala}, cfg, 0, 5.5, None, tmp_path / "j.mp4")
    conferir(j, j, 0)
