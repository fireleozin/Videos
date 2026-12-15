"""Efeitos prontos de verdade (rede): baixa 2 itens pequenos da lista curada (Freesound e Mixkit) e confere que
passam pela checagem de segurança, com o sha256 da lista quando ela tem. Só com CORTES_TESTE_REDE=1."""
import pytest

from cortes_app import efeitos_prontos as ep

pytestmark = pytest.mark.rede


@pytest.mark.parametrize("eid", ["freesound_585257", "mixkit_v_4407"])
def test_baixar_item_real(app_isolado, eid):
    i = ep.baixar(eid)
    assert i["baixado"] and i["seguranca"]["sha256"] and i["seguranca"]["host"] in ep.hosts_permitidos()
    assert i["status"] == "a_conferir"                          # a dona ainda aprova olhando a licença na página
    assert ep.caminho_arquivo(eid).stat().st_size == i["seguranca"]["tamanho"]
