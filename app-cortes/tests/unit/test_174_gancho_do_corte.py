"""1.7.4 (crítico visual): sem IA, o gancho e a descrição eram escritos ANTES de o corte ser acabado. Quando o app adianta
o começo para uma frase mais forte, a frase de onde o texto saiu ia embora e o vídeo abria com "PAGUEI 1250 REAIS NA
BATEDEIRA" em letras grandes, sem falar de batedeira nem de dinheiro.

Falas inventadas, embaralhadas de propósito (o começo do corte quase nunca é a frase mais forte)."""
import random

import pytest

import roteiros_neutros
from cortes_app import heuristica, selecionar, textos

CANAL = "papo"
FALAS = [f for t in roteiros_neutros.FALAS.values() for v in t for f in v]
# textos que o app usa quando não há frase boa: não falam de nada do vídeo, então servem em qualquer corte
PRONTOS = {heuristica.norm(t) for t in textos.GANCHOS_RESERVA + textos.HISTORIAS_RESERVA + textos.PERGUNTAS_NEUTRAS}


def _lote(semente: int, tipo: str = "vlog") -> tuple:
    fs = random.Random(semente).sample(FALAS, 26)
    videos = roteiros_neutros.videos([fs[:13], fs[13:]])
    cfg = {"canal": CANAL, "canais": [{"id": CANAL, "nome": "Papo na varanda", "tipo": tipo}], "acesso_claude": "offline"}
    heuristica.marcar_neutros(videos, cfg)
    sugestoes: list = []
    cortes = heuristica.escolher(videos, cfg, sugestoes)
    cortes = heuristica.finalizar(selecionar.ajustar_cortes(cortes, videos), videos, cfg)
    for c in selecionar.ajustar_cortes(sugestoes, videos):
        cortes += heuristica.finalizar([c], videos, cfg, outros=cortes)
    return cortes, {v["id"]: v["transcricao"]["palavras"] for v in videos}


def _dito(texto: str, corte: dict, palavras: dict) -> bool:
    """O texto fala de alguma coisa que se ouve no corte (60% das palavras com 4 letras ou mais)."""
    fala = " ".join(w[2] for t in corte["trechos"] for w in palavras[t["video"]] if t["inicio"] - 0.05 <= w[0] < t["fim"])
    ditas = set(heuristica.norm(fala).split())
    ps = [p for p in heuristica.norm(texto).split() if len(p) >= 4 and p not in heuristica.PALAVRAS_VAZIAS]
    return heuristica.norm(texto) in PRONTOS or not ps or sum(p in ditas for p in ps) >= 0.6 * len(ps)


@pytest.mark.parametrize("semente", range(0, 24))
def test_gancho_e_descricao_falam_do_que_ficou_no_corte(semente):
    cortes, palavras = _lote(semente)
    assert cortes
    for c in cortes:
        assert _dito(c["titulo_gancho"], c, palavras), (c["titulo_gancho"], c.get("ajustes_inicio"))
        assert _dito(c["descricao"], c, palavras), (c["descricao"], c.get("ajustes_inicio"))
        assert "_de_onde" not in c                      # material de trabalho: nunca vai para o plano do lote
        assert c["titulo_gancho"] not in c["ganchos_alternativos"]
    ganchos = [heuristica.norm(c["titulo_gancho"]) for c in cortes]
    assert len(set(ganchos)) == len(ganchos)


def test_texto_que_ainda_vale_nao_muda(monkeypatch):
    """Só troca o que ficou sem a frase: num corte que não perdeu nada, os textos são os da seleção."""
    videos = roteiros_neutros.videos("vlog")
    cfg = {"canal": CANAL, "canais": [{"id": CANAL, "nome": "Papo", "tipo": "vlog"}], "acesso_claude": "offline"}
    heuristica.marcar_neutros(videos, cfg)
    cortes = heuristica.escolher(videos, cfg, [])
    antes = [(c["titulo_gancho"], list(c["ganchos_alternativos"]), c["descricao"]) for c in cortes]
    for passo in ("_puxar_inicio", "_sem_palavrao_no_fim", "_fim_completo", "_podar"):
        monkeypatch.setattr(heuristica, passo, lambda *a, **k: None)
    heuristica.finalizar(cortes, videos, cfg)
    assert [(c["titulo_gancho"], c["ganchos_alternativos"], c["descricao"]) for c in cortes] == antes


def test_canal_de_motorista_nao_refaz_os_textos():
    """O canal do Danilo continua como na 1.7.3: nada do material novo entra nos cortes dele."""
    videos = roteiros_neutros.videos("vlog")
    cfg = {"canal": CANAL, "canais": [{"id": CANAL, "nome": "Papo", "tipo": "motorista"}], "acesso_claude": "offline"}
    heuristica.marcar_neutros(videos, cfg)
    assert all("_de_onde" not in c for c in heuristica.escolher(videos, cfg, []))
