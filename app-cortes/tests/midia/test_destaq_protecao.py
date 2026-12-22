"""As proteções do Destaq Cut nos caminhos que o crítico achou abertos: palavrão partido pelo corte e o que a pessoa trouxe."""
import subprocess

import numpy as np
import pytest
from PIL import Image

import test_destaq_base_midia as M
from cortes_app import midia
from cortes_app.destaq import acervo, janela as J
from test_destaq_base_midia import pronto, video  # noqa: F401  (fixtures)

pytestmark = pytest.mark.midia


def tom(arq, a, b, f):
    """dB do tom de f Hz em [a, b]."""
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-ss", f"{a}", "-t", f"{b - a}", "-i", str(arq), "-ac", "1", "-ar", "48000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(cru, np.float32)
    x = x * np.hanning(len(x))
    k = np.exp(-2j * np.pi * f * np.arange(len(x)) / 48000)
    return 20 * np.log10(4 * abs((x * k).mean()) + 1e-9)


def item(**k):
    return dict({"id": "i1", "tipo": "midia", "video": "V1", "inicio": 18.0, "fim": 22.0, "origem": "arquivo", "ref": "x", "midia": "video",
                 "nome": "meu vídeo", "borda": False, "comeco": 0, "volume_db": 0, "ligado": True,
                 "pos": {"modo": "livre", "x_pct": 50, "y_pct": 50, "larg_pct": 100}}, **k)


def cena(*itens, **k):
    # de 18 a 22 s a filmagem não tem placa: a que aparecer é a do item
    return M.corte(formato="horizontal", modo="cinema", trechos=[{"id": "t1", "video": "V1", "inicio": 18, "fim": 22}],
                   edicoes=list(itens), **k)


def avisos(c):
    return " ".join(c["relatorio_render"]["avisos"])


def test_palavrao_partido_pelo_comeco_do_trecho(pronto, video, tmp_path):  # noqa: F811
    """O trecho começa no meio de "caralho" (1,5 a 2,0 s): o resto dele sai com bipe no vídeo e na janela."""
    cfg = dict(pronto, limpar_audio=False, desfocar_placas=False)
    c = M.corte(formato="horizontal", modo="cinema", trechos=[{"id": "t1", "video": "V1", "inicio": 1.6, "fim": 6.0}])
    s = M.final(video, cfg, c, tmp_path)
    j = J.renderizar_janela(c, {"V1": video}, {"V1": M.PALAVRAS}, cfg, 0, 3, None, tmp_path / "j.mp4")
    for arq in (s, j):
        assert tom(arq, 0.05, 0.35, 1000) > tom(arq, 0.05, 0.35, 220) + 20
        assert tom(arq, 1.0, 1.3, 220) > tom(arq, 1.0, 1.3, 1000) + 20          # depois dele a voz volta


@pytest.mark.parametrize("comeco", [0, 3.0])
def test_video_da_pessoa_sai_com_a_placa_borrada_e_sem_som(pronto, video, tmp_path, monkeypatch, comeco):  # noqa: F811
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: M.Path(video))
    cfg = dict(pronto, limpar_audio=False)
    c = cena(item(comeco=comeco))
    s = M.final(video, cfg, c, tmp_path)
    qs = M.quadros(s, 960, 540)
    vistos = [M.letras(q) for q in qs[6:112]]
    assert sum(v is not None for v in vistos) > 90 and not [v for v in vistos if v], vistos
    assert abs(M.numero(qs[60]) - (60 + comeco * 30)) <= 1                        # é o momento certo do vídeo dela
    assert "entrou sem som" in avisos(c)
    j = J.renderizar_janela(cena(item(comeco=comeco)), {"V1": video}, {"V1": M.PALAVRAS}, cfg, 1.5, 3, None, tmp_path / "j.mp4")
    qj = M.quadros(j, 960, 540)
    vistos = [M.letras(q) for q in qj]
    assert sum(v is not None for v in vistos) > 35 and not [v for v in vistos if v], vistos
    assert abs(M.numero(qj[15]) - (60 + comeco * 30)) <= 1


def test_som_ja_ouvido_entra_e_a_placa_continua_borrada(pronto, video, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: M.Path(video))
    c = cena(item(som_protegido=True))
    s = M.final(video, dict(pronto, limpar_audio=False), c, tmp_path)
    vistos = [M.letras(q) for q in M.quadros(s, 960, 540)[10:110:10]]
    assert vistos == [0] * 10 and "sem som" not in avisos(c), vistos
    c = cena(item())
    s = M.final(video, dict(pronto, limpar_audio=False, desfocar_placas=False), c, tmp_path, "desligada")
    assert (M.letras(M.quadros(s, 960, 540)[60]) or 0) > 40 and "sem som" in avisos(c)      # o dado pessoal vale sempre


def test_sem_conseguir_procurar_a_placa_o_item_nao_entra(pronto, video, tmp_path, monkeypatch):  # noqa: F811
    from cortes_app.destaq import midia_imagem
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: M.Path(video))

    def falha(*a, **k):
        raise RuntimeError("detector quebrado")
    monkeypatch.setattr(midia_imagem, "_placas_em", falha)
    c = cena(item())
    s = M.final(video, dict(pronto, limpar_audio=False), c, tmp_path)
    assert all(M.letras(q) is None for q in M.quadros(s, 960, 540)[::20]) and "ficou de fora" in avisos(c)


def test_foto_da_pessoa(pronto, video, tmp_path, monkeypatch):  # noqa: F811
    """Placa borrada, foto de celular em pé (virada no arquivo) na proporção certa e a de 12 MP reduzida."""
    foto = tmp_path / "foto é.jpg"
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-ss", "2", "-i", video, "-frames:v", "1", "-q:v", "2", str(foto)], check=True)
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: foto)
    c = cena(item(midia="imagem"))
    s = M.final(video, dict(pronto, limpar_audio=False), c, tmp_path)
    vistos = [M.letras(q) for q in M.quadros(s, 960, 540)[10:110:10]]
    assert vistos == [0] * len(vistos), vistos
    grande = Image.new("RGB", (4000, 3000), (255, 0, 0))
    ex = Image.Exif()
    ex[0x0112] = 6
    grande.save(foto, exif=ex)
    c = cena(item(midia="imagem", w=4000, h=3000, pos={"modo": "livre", "x_pct": 50, "y_pct": 50, "larg_pct": 20}))
    s = M.final(video, dict(pronto, limpar_audio=False, desfocar_placas=False), c, tmp_path, "grande")
    q = M.quadros(s, 960, 540)[60].astype(int)
    ys, xs = np.nonzero((q[..., 2] > 180) & (q[..., 1] < 60) & (q[..., 0] < 60))
    assert np.ptp(xs) + 1 == pytest.approx(192, abs=4) and np.ptp(ys) + 1 == pytest.approx(256, abs=5)
    assert Image.open(tmp_path / "trab_grande" / "foto_0.png").width <= 1920 * 0.2 + 2
