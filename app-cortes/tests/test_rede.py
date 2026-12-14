"""Conferências com a internet de verdade. NUNCA rodam no CI: só à mão, com CORTES_TESTE_REDE=1
    CORTES_TESTE_REDE=1 pytest -m rede -q
Servem para saber se um serviço externo mudou (formato do Open-Meteo, yt-dlp ainda acha os vídeos)."""
import pytest

from cortes_app import clima

pytestmark = pytest.mark.rede


def test_open_meteo_previsao_de_verdade(app_isolado):
    cidade = clima.normalizar_cidade({"nome": "Brasília", "admin1": "Distrito Federal", "latitude": -15.79,
                                      "longitude": -47.88, "timezone": "America/Sao_Paulo"})
    r = clima.previsao(cidade)
    assert r["horas"] and r["dias"] and not r["desatualizado"]


def test_open_meteo_busca_de_cidade_de_verdade(app_isolado):
    r = clima.buscar_cidades("Campinas")
    assert r and r[0]["pais_codigo"] == "BR"


def test_ytdlp_le_um_link_da_lista_de_memes(app_isolado):
    import json
    from cortes_app import config, memes
    lista = json.loads((config.BASE / "memes" / "lista.json").read_text(encoding="utf-8"))["memes"]
    codigo, texto = memes._rodar_yt(["--simulate", "--no-warnings", "--print", "%(duration)s", lista[0]["url"]],
                                    timeout=90)
    assert codigo == 0 or memes._link_morto(texto), texto[-300:]
