"""O arquivo que vai para o Instagram: formato aceito, som e imagem no lugar."""
import subprocess

import pytest

from conftest import FFMPEG
from cortes_app.redes import base, copia_envio


@pytest.fixture
def video(tmp_path):
    def fazer(nome="v.mp4", dur=5, tam="720x1280", extra=("-bf", "2")):
        p = tmp_path / nome
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={tam}:r=30:d={dur}", "-f", "lavfi", "-i", f"sine=f=440:d={dur}",
                        "-c:v", "libx264", "-preset", "ultrafast", *extra, "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(p)], check=True)
        return p
    return fazer


def test_copia_sai_no_formato_que_a_rede_aceita(app_isolado, video):
    v = video()
    assert copia_envio.tem_edit_list(v), "o vídeo de sempre tem edit list (é por isso que existe a cópia)"
    arq, d = copia_envio.preparar(v)
    assert not copia_envio.tem_edit_list(arq) and copia_envio._indice_no_comeco(arq)
    assert (d["largura"], d["altura"]) == (1080, 1920) and abs(d["duracao"] - 5) < 0.2
    feito = arq.stat().st_mtime_ns
    assert copia_envio.preparar(v)[0] == arq and arq.stat().st_mtime_ns == feito, "não faz duas vezes"
    assert not list(arq.parent.glob("*.parcial*"))
    with pytest.raises(base.ErroRede):
        copia_envio.conferir(v)


def test_curto_demais_e_arquivo_sumido(app_isolado, video, tmp_path):
    for origem in (video("c.mp4", dur=1), tmp_path / "nao.mp4"):
        with pytest.raises(base.ErroRede) as e:
            copia_envio.preparar(origem)
        assert e.value.tipo == "video"


def test_video_mudo_e_deitado(app_isolado, video, tmp_path):
    m = tmp_path / "m.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(video("d.mp4", tam="1280x720")), "-an", "-c", "copy", str(m)], check=True)
    d = copia_envio.preparar(m)[1]
    assert (d["largura"], d["altura"]) == (1920, 1080)
