"""1.6.1 (L2): cópia leve (720p) só para analisar. O ponto crítico é a conversão das coordenadas e do tempo:
a caixa lida na cópia tem de cair no MESMO lugar (fração do quadro) e no MESMO instante que no original, em vídeo
deitado, em pé (rotação 90°) e HDR (o tonemap acontece uma vez só, na cópia). Vídeos gerados pelo FFmpeg."""
import os

import numpy as np
import pytest

from conftest import _ff
from cortes_app import config, copia_leve, midia, placas, rostos

# caixa branca andando 60 px/s para a direita num fundo preto: posição conhecida em cada instante
def _grafo(w, h, dur):
    return (f"color=c=black:s={w}x{h}:r=30:d={dur}[f];color=c=white:s=160x90:r=30:d={dur}[c];"
            "[f][c]overlay=x='200+60*t':y=300:shortest=1")


@pytest.fixture
def leve_isolado(app_isolado):
    os.environ.pop("CORTES_SEM_COPIA_LEVE", None)
    return app_isolado


def _video(pasta, nome, w=1920, h=1080, dur=14, extra=None, saida=None):
    arq = pasta / nome
    _ff(["-f", "lavfi", "-i", _grafo(w, h, dur)]
        + (saida or ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]) + [str(arq)])
    if extra:
        girado = pasta / ("girado_" + nome)
        _ff(extra + ["-i", str(arq), "-c", "copy", str(girado)])
        return girado
    return arq


def _centro(img) -> tuple | None:
    g = img.mean(axis=2) if img.ndim == 3 else img
    ys, xs = np.nonzero(g > 128)
    if not len(xs):
        return None
    h, w = g.shape
    return (xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h)


def _ler(caminho, inf, a, dur, lw, lh, usar_copia, monkeypatch):
    if usar_copia:
        monkeypatch.delenv("CORTES_SEM_COPIA_LEVE", raising=False)
    else:
        monkeypatch.setenv("CORTES_SEM_COPIA_LEVE", "1")
    return [(t, _centro(img)) for t, img in rostos._quadros(str(caminho), a, dur, 2.0, lw, lh, midia.filtro_sdr(inf))]


def _compara(orig, copia, tol=0.012):
    assert len(orig) == len(copia) and len(orig) >= 10
    for (t1, c1), (t2, c2) in zip(orig, copia):
        assert t1 == pytest.approx(t2)
        assert c1 is not None and c2 is not None
        for x, y in zip(c1, c2):
            assert x == pytest.approx(y, abs=tol), (t1, c1, c2)


def test_deitado_mesmas_fracoes_e_tempo(leve_isolado, tmp_path, monkeypatch):
    v = _video(tmp_path, "deitado 1080p ação.mp4")
    inf = midia.info(str(v))
    orig = _ler(v, inf, 5.0, 8.5, 480, 270, False, monkeypatch)
    copia = _ler(v, inf, 5.0, 8.5, 480, 270, True, monkeypatch)
    feitas = list(copia_leve.pasta().glob("*.mp4"))
    assert len(feitas) == 1 and "_1500_14000_1280x720" in feitas[0].name     # [5-3,5, fim do vídeo] em ms, 1280x720
    ci = midia.info(str(feitas[0]))
    assert (ci.largura, ci.altura) == (1280, 720) and not ci.tem_audio
    _compara(orig, copia)
    # a caixa anda: o instante também confere (centro x em t=5 s e t=13 s)
    assert copia[0][1][0] == pytest.approx((200 + 60 * 5.0) / 1920, abs=0.01)
    assert copia[-1][1][0] == pytest.approx((200 + 60 * 13.0) / 1920, abs=0.01)
    # uma leitura menor dentro do trecho reaproveita a mesma cópia (não cria outra)
    sub = _ler(v, inf, 5.0, 2.0, 480, 270, True, monkeypatch)
    assert len(list(copia_leve.pasta().glob("*.mp4"))) == 1
    _compara(_ler(v, inf, 5.0, 2.0, 480, 270, False, monkeypatch), sub) if len(sub) >= 10 else None
    assert copia_leve.para_ler(str(v), 5.0, 2.0, 480, 270)[1] == pytest.approx(3.5)   # 5 s do original = 3,5 s da cópia


def test_em_pe_girado(leve_isolado, tmp_path, monkeypatch):
    """Celular em pé (deitado no arquivo + rotação 90°): a cópia já sai em pé (720x1280) e as frações batem."""
    try:
        v = _video(tmp_path, "em_pe.mp4", extra=["-display_rotation", "90"])
    except Exception:  # noqa: BLE001  FFmpeg < 6
        v = _video(tmp_path, "em_pe.mp4")
        pytest.skip("FFmpeg sem -display_rotation")
    inf = midia.info(str(v))
    assert (inf.largura, inf.altura) == (1080, 1920)
    orig = _ler(v, inf, 2.0, 8.0, 270, 480, False, monkeypatch)
    copia = _ler(v, inf, 2.0, 8.0, 270, 480, True, monkeypatch)
    feita = next(copia_leve.pasta().glob("*.mp4"))
    ci = midia.info(str(feita))
    assert (ci.largura, ci.altura) == (720, 1280)
    _compara(orig, copia)


def test_placas_mesmas_caixas(leve_isolado, tmp_path, monkeypatch):
    """O leitor das placas devolve as caixas em fração: o mesmo resultado lendo a cópia ou o original."""
    v = _video(tmp_path, "placas.mp4")
    inf = midia.info(str(v))

    def achar(img):
        c = _centro(img)
        if not c:
            return []
        h, w = img.shape[:2]
        return [(c[0] * w, c[1] * h, (c[2] - c[0]) * w, (c[3] - c[1]) * h, 0.9)]
    monkeypatch.setenv("CORTES_SEM_COPIA_LEVE", "1")
    a = placas._ler(str(v), 2.0, 10.0, 2.0, inf, achar)
    monkeypatch.delenv("CORTES_SEM_COPIA_LEVE")
    b = placas._ler(str(v), 2.0, 10.0, 2.0, inf, achar)
    assert list(copia_leve.pasta().glob("*.mp4"))
    assert len(a) == len(b) >= 15
    for d1, d2 in zip(a, b):
        assert d1["t"] == pytest.approx(d2["t"])
        for k in ("x", "y", "w", "h"):
            assert d1[k] == pytest.approx(d2[k], abs=0.012)


def test_placas_em_pe_le_o_original(leve_isolado, tmp_path, monkeypatch):
    """Detector simples em vídeo em pé lê 960 px de largura: maior que a cópia (720). Lê o original (não perde
    placa pequena) e não cria cópia."""
    v = _video(tmp_path, "pe.mp4", w=1080, h=1920, dur=12)
    arq, ini, pre_ok = copia_leve.para_ler(str(v), 2.0, 8.0, 960, 1706)
    assert arq == str(v) and ini == 2.0 and pre_ok
    assert not list(copia_leve.pasta().glob("*.mp4")) if copia_leve.pasta().exists() else True


def test_ate_720p_nao_faz_copia(leve_isolado, tmp_path):
    v = _video(tmp_path, "hd.mp4", w=1280, h=720, dur=12)
    assert copia_leve.para_ler(str(v), 1.0, 9.0, 480, 270) == (str(v), 1.0, True)
    assert not copia_leve.pasta().exists() or not list(copia_leve.pasta().glob("*.mp4"))


def test_trecho_curto_le_o_original(leve_isolado, tmp_path):
    v = _video(tmp_path, "curto.mp4", dur=12)
    assert copia_leve.para_ler(str(v), 1.0, 3.0, 480, 270)[0] == str(v)


def test_hdr_tonemap_uma_vez(leve_isolado, tmp_path, monkeypatch):
    """HLG 10 bits: a cópia sai SDR 8 bits e quem lê a cópia não aplica o filtro de novo (brilho igual ao do
    original lido com o filtro; aplicar duas vezes escureceria/lavaria)."""
    v = tmp_path / "hdr.mp4"
    try:
        _ff(["-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=12,setparams=color_primaries=bt2020:color_trc="
             "arib-std-b67:colorspace=bt2020nc", "-c:v", "libx265", "-preset", "ultrafast",
             "-x265-params", "log-level=error", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1", str(v)])    # a cor vai no quadro: o 8.1 ignora -color_trc na saída
    except Exception:  # noqa: BLE001
        pytest.skip("FFmpeg sem libx265")
    inf = midia.info(str(v))
    assert inf.hdr == "arib-std-b67" and inf.bits == 10

    def medias(usar):
        if usar:
            monkeypatch.delenv("CORTES_SEM_COPIA_LEVE", raising=False)
        else:
            monkeypatch.setenv("CORTES_SEM_COPIA_LEVE", "1")
        return [img.reshape(-1, 3).mean(axis=0) for _, img in
                rostos._quadros(str(v), 2.0, 8.0, 1.0, 480, 270, midia.filtro_sdr(inf))]
    o, c = medias(False), medias(True)
    feita = next(copia_leve.pasta().glob("*.mp4"))
    ci = midia.info(str(feita))
    assert ci.hdr == "" and ci.bits == 8
    assert len(o) == len(c) >= 6
    for a, b in zip(o, c):
        assert np.abs(a - b).max() < 6.0, (a, b)


def test_limpar(leve_isolado, tmp_path, monkeypatch):
    v = _video(tmp_path, "limpar.mp4", dur=12)
    assert copia_leve.preparar(str(v), 1.0, 10.0)
    outro = copia_leve.pasta() / "ffffffffffffffff_0_9000_1280x720.mp4"
    outro.write_bytes(b"x" * 2000)
    os.utime(outro, (1, 1))                       # sem uso há muito tempo
    liberado = copia_leve.limpar([str(v)])
    assert liberado > 2000 and not list(copia_leve.pasta().glob("*.mp4"))


def test_desligada_pela_config(leve_isolado, tmp_path):
    cfg = config.carregar()
    cfg["copia_leve"] = False
    config.salvar(cfg)
    v = _video(tmp_path, "off.mp4", dur=12)
    assert copia_leve.para_ler(str(v), 1.0, 9.0, 480, 270)[0] == str(v)
