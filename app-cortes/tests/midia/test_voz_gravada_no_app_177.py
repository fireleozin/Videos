"""1.7.7: a gravação do "Gravar agora" (WebM sem a duração escrita, como o navegador faz) era lida como 0,0 s e recusada."""
import subprocess

import pytest

from cortes_app import midia, voz_clone

pytestmark = pytest.mark.midia


def _webm_do_navegador(arq, s):
    # saída em cano, como o MediaRecorder: o FFmpeg não consegue voltar para escrever a duração
    r = subprocess.run([midia.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"sine=f=220:d={s}", "-ac", "1", "-c:a", "libopus", "-f", "webm",
                        "-live", "1", "-"], capture_output=True, check=True)
    arq.write_bytes(r.stdout)
    p = subprocess.run([midia.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(arq)],
                       capture_output=True, text=True, check=True)
    assert p.stdout.strip() == "N/A"
    return arq


def test_mede_e_aceita_a_gravacao(app_isolado, tmp_path, monkeypatch):
    arq = _webm_do_navegador(tmp_path / "gravacao.webm", 8)
    assert abs(voz_clone.duracao(arq) - 8.0) < 0.2
    monkeypatch.setattr(voz_clone, "_transcrever_ref", lambda pid: None)
    p = voz_clone.criar_perfil("Minha voz", arq, True)
    assert abs(p["duracao"] - 8.0) < 0.5


def test_curta_demais_diz_o_tempo_certo(app_isolado, tmp_path):
    with pytest.raises(voz_clone.ErroVoz, match=r"Essa tem 3[.,]\d"):
        voz_clone.criar_perfil("Minha voz", _webm_do_navegador(tmp_path / "g.webm", 3), True)
