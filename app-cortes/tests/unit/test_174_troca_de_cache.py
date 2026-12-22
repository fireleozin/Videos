"""1.7.4: prévia pedida duas vezes ao mesmo tempo no Windows ("acesso negado" ao trocar o arquivo que alguém está lendo)."""
import os

import pytest

from cortes_app import config


def test_troca_insiste_e_fica_com_o_que_ja_serve(tmp_path, monkeypatch):
    novo, destino = tmp_path / "a.parcial", tmp_path / "a.mp4"
    novo.write_text("novo")
    destino.write_text("de antes")
    real, vezes = os.replace, []

    def ocupado(de, para):
        vezes.append(1)
        if len(vezes) <= falhas:
            raise PermissionError(13, "Access is denied")
        return real(de, para)
    monkeypatch.setattr(os, "replace", ocupado)
    falhas = 3
    config.trocar_cache(novo, destino)                      # solto depois de um instante: entra o novo
    assert destino.read_text() == "novo" and not novo.exists() and len(vezes) == 4
    novo.write_text("outro igual")
    vezes.clear()
    falhas = 10 ** 6
    config.trocar_cache(novo, destino, esperar_s=0.3)       # alguém tocando o vídeo: vale o que já está lá
    assert destino.read_text() == "novo" and not novo.exists()
    destino.unlink()
    novo.write_text("x")
    with pytest.raises(PermissionError):                    # sem nada que sirva, o erro aparece
        config.trocar_cache(novo, destino, esperar_s=0.2)
