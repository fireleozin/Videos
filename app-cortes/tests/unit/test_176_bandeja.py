"""1.7.6: o ícone perto do relógio tenta de novo quando o Windows recusa, e o diagnóstico conta o que houve."""
import re
from pathlib import Path

from cortes_app import diagnostico, inicio, servidor


def test_diagnostico_diz_se_o_icone_apareceu(app_isolado, monkeypatch):
    monkeypatch.setitem(servidor.BANDEJA, "situacao", "não apareceu: OSError: recusado")
    assert "Ícone perto do relógio: não apareceu: OSError: recusado" in diagnostico.montar()["texto"]


def test_tenta_de_novo_antes_de_desistir():
    f = Path(inicio.__file__).read_text(encoding="utf-8")
    assert "icone.run(setup=apareceu)" in f and re.search(r"for espera in \(3, 10, 30, 60, None\):", f) and "nonlocal icone" in f
