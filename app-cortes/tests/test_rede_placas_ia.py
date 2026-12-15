"""Download de verdade do detector de placas melhor (Hugging Face): só com CORTES_TESTE_REDE=1, nunca no CI.
Baixa o menor (v1n, 10 MB) numa pasta temporária, confere tamanho, sha256 e o onnxruntime rodando."""
import pytest

from cortes_app import placas_ia


@pytest.mark.rede
def test_baixar_e_conferir_o_detector(app_isolado):
    pytest.importorskip("onnxruntime")
    e = placas_ia.baixar("n", aceito=True)
    assert e["instalado"] == "n" and e["ms_por_quadro"] and e["ms_por_quadro"] > 0
    arq = placas_ia.pasta() / placas_ia.VARIANTES["n"]["arquivo"]
    assert arq.stat().st_size == placas_ia.VARIANTES["n"]["tamanho"]
    assert placas_ia._sha256(arq) == placas_ia.VARIANTES["n"]["sha256"]
    import numpy as np
    assert placas_ia.detectar_quadro(np.zeros((1080, 1920, 3), np.uint8)) == []
    placas_ia.remover()
    assert placas_ia.instalado() is None
