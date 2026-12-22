"""1.6.3 (crítico visual): HDR "comportado" (BT.2408, nada acima do branco de referência de 203 nits) não pode sair
apagado, e o caso calibrado com o celular do Danilo (HLG com altas luzes de verdade) não pode mudar.

Fontes sintéticas (nunca mídia real): uma cena SDR conhecida (rampa de cinza + retalhos de cor, pele, branco e cinza
18%) convertida para HLG e PQ pelo zscale com npl=203. Sem a proteção, o hable calibrado deixava essa cena ~35% mais
escura que o SDR original (brilho médio ~68 x 105; branco 239 -> 150). Com ela, fica a poucos pontos do original.
"Celular": a mesma cena com um "céu estourado" no HLG 100% (~1000 nits), como o S26 Ultra grava ao ar livre: o pico
medido passa do limite e o filtro sai idêntico ao calibrado."""
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG
from cortes_app import midia

W, H = 640, 360
CALIBRADO_HLG = ("zscale=tin=arib-std-b67:min=bt2020nc:pin=bt2020:rin=tv:t=linear:npl=203,format=gbrpf32le,"
                 "zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv:d=error_diffusion,"
                 "format=yuv420p,")
RETALHOS = ("0xE0AC8C", "0x8D5A3B", "0x6EA0D8", "0x3C9A3C", "0xC82828", "0xF0F0F0", "0x767676")
BRANCO, CINZA = 5, 6


@pytest.fixture(autouse=True)
def _precisa_zscale(monkeypatch):
    if not FFMPEG or not midia.tem_zscale():
        pytest.skip("este FFmpeg não tem o zscale (o vídeo HDR de teste é feito com ele)")
    monkeypatch.setattr(midia, "AUTO_BRILHO_HDR", True)


def _cena_sdr(pasta):
    vf = (f"color=c=black:s={W}x{H}:r=30:d=2,format=rgb24,"
          f"geq=r='if(lt(Y,{H // 2}),X*255/{W},0)':g='if(lt(Y,{H // 2}),X*255/{W},0)':b='if(lt(Y,{H // 2}),X*255/{W},0)'")
    for k, c in enumerate(RETALHOS):
        vf += f",drawbox=x={10 + k * 90}:y={H // 2 + 30}:w=80:h=120:c={c}:t=fill"
    sdr = pasta / "sdr.mkv"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", vf, "-vf",
                    "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:"
                    "color_trc=bt709:colorspace=bt709", "-c:v", "ffv1", "-color_primaries",
                    "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(sdr)], check=True, timeout=120)
    return sdr


def _hdr(sdr, destino, trc, ceu=False):
    """SDR -> HDR (BT.2408: branco SDR = 203 nits). ceu=True: faixa no topo com o sinal no máximo (HLG/PQ 100%)."""
    conv = (f"zscale=tin=bt709:min=bt709:pin=bt709:rin=tv:t=linear:npl=203,format=gbrpf32le,"
            f"zscale=p=bt2020:t={trc}:m=bt2020nc:r=tv:npl=203,format=yuv420p10le")
    if ceu:
        fc = (f"[0:v]{conv}[b];color=c=white:s={W}x40:r=30:d=2,format=yuv420p10le[c];"
              "[b][c]overlay=0:0:format=yuv420p10:shortest=1,format=yuv420p10le[v]")
    else:
        fc = f"[0:v]{conv}[v]"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(sdr), "-filter_complex", fc, "-map", "[v]",
                    "-c:v", "libx265", "-preset", "ultrafast", "-crf", "6", "-x265-params", "log-level=error",
                    "-color_primaries", "bt2020", "-color_trc", trc, "-colorspace", "bt2020nc", str(destino)],
                   check=True, timeout=180)
    return destino


def _rgb(arq, vf=""):
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", "1", "-i", str(arq), "-frames:v", "1", "-vf",
                        f"{vf}scale=out_color_matrix=bt709:out_range=tv,format=rgb24", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=120)
    assert r.stdout, r.stderr.decode("utf-8", "replace")[-400:]
    return np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3).astype(np.float32)


def _retalho(img, k):
    return float(img[H // 2 + 50:H // 2 + 130, 20 + k * 90:80 + k * 90].mean())


@pytest.mark.parametrize("trc", ["arib-std-b67", "smpte2084"])
def test_hdr_bt2408_sai_com_o_brilho_do_sdr(tmp_path, trc):
    sdr = _cena_sdr(tmp_path)
    hdr = _hdr(sdr, tmp_path / f"bt2408_{trc}.mp4", trc)
    ref = _rgb(sdr)
    inf = midia.info(str(hdr))
    pico = midia.pico_hdr(inf)
    assert pico is not None and 0.85 <= pico <= 1.15, pico          # nada acima do branco de referência
    f = midia.filtro_sdr(inf)
    assert "tonemap=hable:desat=0:peak=1.2," in f
    img = _rgb(hdr, f)
    antes = _rgb(hdr, CALIBRADO_HLG.replace("arib-std-b67", trc))
    # registro: brilho médio do SDR original ~105; o hable calibrado deixava ~68 (apagado); agora ~104
    assert ref.mean() - antes.mean() > 25, "a cena de teste precisa mostrar o defeito antigo"
    assert abs(img.mean() - ref.mean()) <= 6, f"brilho {img.mean():.1f} x SDR {ref.mean():.1f}"
    assert _retalho(img, BRANCO) >= 215, _retalho(img, BRANCO)      # o branco é branco (era ~150)
    assert abs(_retalho(img, CINZA) - _retalho(ref, CINZA)) <= 10   # cinza 18% (pele, rosto) no lugar
    assert img.max() < 256 and _retalho(img, BRANCO) <= _retalho(ref, BRANCO) + 3


def test_celular_com_altas_luzes_mantem_o_calibrado(tmp_path):
    """O caso do Danilo: HLG com céu/janela/farol acima do branco de referência. O hable calibrado já bate com o
    celular, então o filtro (e a imagem) têm de ser EXATAMENTE os de antes."""
    sdr = _cena_sdr(tmp_path)
    hdr = _hdr(sdr, tmp_path / "celular_hlg.mp4", "arib-std-b67", ceu=True)
    inf = midia.info(str(hdr))
    pico = midia.pico_hdr(inf)
    assert pico is not None and pico >= midia.PICO_CALIBRADO, pico
    assert midia.filtro_sdr(inf) == CALIBRADO_HLG
    assert np.array_equal(_rgb(hdr, midia.filtro_sdr(inf)), _rgb(hdr, CALIBRADO_HLG))


def test_mesma_decisao_em_todos_os_caminhos_com_cache(tmp_path, monkeypatch):
    sdr = _cena_sdr(tmp_path)
    hdr = _hdr(sdr, tmp_path / "bt2408_cache.mp4", "arib-std-b67")
    f = midia.filtro_sdr(midia.info(str(hdr)))
    assert ":peak=1.2" in f
    # miniaturas/capturas (vf_com_sdr) e quem tem o InfoVideo (render, narração, editor) recebem o mesmo filtro
    assert midia.vf_com_sdr(hdr, "scale=320:-2") == ["-vf", f + "scale=320:-2"]
    # segunda vez (outro processo: memória vazia) não mede de novo: lê dados/cache/hdr_pico.json
    midia._PICO_MEM.clear()
    reais = midia.rodar

    def sem_medir(args, *a, **k):
        assert "gbrpf32le" not in " ".join(map(str, args)), "mediu de novo"
        return reais(args, *a, **k)
    monkeypatch.setattr(midia, "rodar", sem_medir)
    assert midia.filtro_sdr(midia.info(str(hdr))) == f


def test_falha_na_medicao_fica_no_calibrado(tmp_path, monkeypatch):
    sdr = _cena_sdr(tmp_path)
    hdr = _hdr(sdr, tmp_path / "bt2408_falha.mp4", "arib-std-b67")
    midia._PICO_MEM.clear()
    monkeypatch.setattr(midia, "_arq_cache_pico", lambda: tmp_path / "sem_cache" / "hdr_pico.json")

    def quebra(*a, **k):
        raise RuntimeError("ffmpeg falhou")
    monkeypatch.setattr(midia, "_medir_pico", quebra)
    assert midia.filtro_sdr(midia.info(str(hdr))) == CALIBRADO_HLG
