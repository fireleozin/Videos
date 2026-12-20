"""1.6.3: a narração aceita os formatos dos gravadores de voz do Android: .amr (AMR-NB), .awb (AMR-WB), .3ga (AAC num
contêiner 3GP) e .3gp (pode ser vídeo ou só voz: decidido pelo conteúdo). Arquivos sintéticos, nunca mídia real.

O FFmpeg do app só DECODIFICA AMR (decodificadores nativos amrnb/amrwb; o encoder AMR é licenciado à parte e não vem
no build). Por isso o .amr/.awb do teste é montado à mão: cabeçalho do formato (RFC 4867) + quadros de dados válidos
(no AMR qualquer sequência de bits de um quadro é decodificável), e o FFmpeg tem de abrir, medir e decodificar."""
import subprocess

import pytest

from cortes_app import drive, midia, narracao, pipeline
from conftest import FFMPEG


def _ff(args):
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y"] + args, check=True, capture_output=True, timeout=120)


def _amr(caminho, wb: bool, segundos: float = 3.0):
    """AMR-NB 12,2 kbit/s (modo 7: 1 byte de cabeçalho + 31 de dados) ou AMR-WB 23,85 kbit/s (modo 8: 1 + 60),
    um quadro a cada 20 ms."""
    cab, modo, tam = (b"#!AMR-WB\n", 8, 60) if wb else (b"#!AMR\n", 7, 31)
    quadro = bytes([(modo << 3) | 0x04]) + bytes((k * 37 + 11) % 256 for k in range(tam))
    caminho.write_bytes(cab + quadro * int(segundos / 0.02))
    return caminho


def _pcm(caminho) -> int:
    """Bytes de áudio decodificado (s16 mono 16 kHz)."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-i", str(caminho), "-vn", "-ac", "1", "-ar", "16000",
                        "-f", "s16le", "-"], capture_output=True, timeout=120)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    return len(r.stdout)


@pytest.mark.parametrize("wb", [False, True])
def test_amr_do_gravador_do_android(tmp_path, wb):
    arq = _amr(tmp_path / ("voz.awb" if wb else "voz.amr"), wb)
    assert narracao.validar_arquivo(str(arq)) == str(arq)
    assert narracao.e_audio(str(arq))
    assert abs(narracao.duracao(str(arq)) - 3.0) < 0.25          # (o ffprobe estima pelo tamanho)
    assert _pcm(arq) > 16000 * 2 * 2.5                    # decodificou ~3 s de som
    with open(arq, "rb") as fh:
        assert drive.tipo_pelos_bytes(fh.read(64)) == "audio"
    assert drive.conferir_midia(arq)["tipo"] == "audio"


def test_3ga_aac_em_3gp(tmp_path):
    arq = tmp_path / "Gravação 001.3ga"
    _ff(["-f", "lavfi", "-i", "sine=f=440:d=3", "-c:a", "aac", "-b:a", "64k", "-f", "3gp", str(arq)])
    assert narracao.validar_arquivo(str(arq)) == str(arq) and narracao.e_audio(str(arq))
    assert abs(narracao.duracao(str(arq)) - 3.0) < 0.2 and _pcm(arq) > 16000 * 2 * 2.5
    assert drive.conferir_midia(arq)["tipo"] == "audio"


def test_3gp_so_voz_e_audio_e_3gp_com_imagem_e_video(tmp_path):
    voz = tmp_path / "voz.3gp"
    _ff(["-f", "lavfi", "-i", "sine=f=440:d=3", "-c:a", "aac", "-f", "3gp", str(voz)])
    video = tmp_path / "clipe.3gp"
    _ff(["-f", "lavfi", "-i", "testsrc2=s=176x144:r=15:d=3", "-f", "lavfi", "-i", "sine=f=330:d=3",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-f", "3gp",
         str(video)])
    assert narracao.e_audio(str(voz)) and not narracao.e_audio(str(video))
    # os dois servem de narração (do vídeo com som, só o som é usado, como no .mp4)
    assert narracao.validar_arquivo(str(voz)) and narracao.validar_arquivo(str(video))
    mudo = tmp_path / "mudo.3gp"
    _ff(["-f", "lavfi", "-i", "testsrc2=s=176x144:r=15:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-f", "3gp",
         str(mudo)])
    with pytest.raises(ValueError, match="não tem som"):
        narracao.validar_arquivo(str(mudo))


def test_extensoes_aceitas_em_todos_os_caminhos():
    for ext in (".3ga", ".amr", ".awb"):
        assert ext in narracao.EXT_AUDIO and ext in drive.EXT_AUDIO and ext in pipeline.EXT_AUDIO_DRIVE
    assert ".3gp" in drive.EXT_VIDEO and ".3gp" in pipeline.EXT_VIDEO and ".3gp" in narracao.EXT_VIDEO_COM_SOM
    assert drive.nome_seguro("Gravação 001.3ga").endswith(".3ga") and drive.nome_seguro("voz.amr").endswith(".amr")
    assert midia.FFMPEG
