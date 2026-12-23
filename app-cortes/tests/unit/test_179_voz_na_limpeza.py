"""1.7.9 (achado do agente de premissas): a limpeza automática apagava a pasta inteira das falas geradas com a voz clonada."""
import os

from cortes_app import config, limpeza


def test_falas_da_voz_clonada_nunca_somem_sozinhas(app_isolado):
    fala, velho = config.DADOS / "downloads" / "Voz clonada" / "fala.wav", config.DADOS / "downloads" / "abc" / "v.mp4"
    for p in (fala, velho):
        p.parent.mkdir(parents=True)
        p.write_bytes(b"x" * 50)
        os.utime(p, (1e9, 1e9))
        os.utime(p.parent, (1e9, 1e9))
    limpeza.executar(cfg=dict(config.carregar(), limpeza_ativa=True))
    assert fala.exists() and not velho.exists()
