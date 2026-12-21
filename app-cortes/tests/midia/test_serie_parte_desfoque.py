"""Render 1.4.0 (simulação do dia real, agente de premissas):

- A2: o selo da série ("DIA N · META 30K: R$ X") sai pelo DIA DA GRAVAÇÃO do lote e fica CONGELADO no lote no 1º
  render (gerar de novo com o acumulado maior não muda); dia gravado sem faturamento anotado = pergunta pendente;
- A4: selo "PARTE 1" na história em 2 partes, nos primeiros ~2,5 s, abaixo do gancho;
- prévia de corte com desfoque avisa que sai sem o desfoque.
"""
import copy
import re

import pytest

from cortes_app import config, pipeline, renderizar as rend

SERIE = {"ligado": True, "tipo": "dia", "comeco": "2026-12-01", "texto": "DIA {n} · META {total_curto}: R$ {acumulado}",
         "valor_total": 30000, "acumulado": 1500, "n": 14,
         "dias": {"2026-12-10": 500, "2026-12-13": 300, "2026-12-14": 700}}


def _ligar_serie(serie: dict) -> None:
    cfg = config.carregar()
    cfg["canais"] = [{"id": "danilo", "nome": "Danilo (motorista de app)", "selo_serie": copy.deepcopy(serie)}]
    config.salvar(cfg)


def test_serie_no_dia_da_gravacao():
    """N e acumulado do dia gravado, não de hoje: dia 13 = DIA 13 e R$ 800 (o que havia antes dos dias anotados
    + 10/12 + 13/12; o 14/12 ainda não tinha acontecido)."""
    sel = rend.serie_no_dia(dict(SERIE), "2026-12-13")
    assert sel["n"] == 13
    assert sel["acumulado"] == 800
    assert sel["faturamento_do_dia"] is True
    cfg = {"canais": [{"id": "danilo", "selo_serie": dict(SERIE)}], "canal_atual": "danilo"}
    assert rend.texto_serie(cfg, "danilo", "2026-12-13") == "DIA 13 · META 30K: R$ 800"
    assert rend.serie_no_dia(dict(SERIE), "2026-12-12")["faturamento_do_dia"] is False


def test_selo_congelado_por_lote_e_pergunta_pendente(lote_sintetico):
    _ligar_serie(SERIE)
    lt = lote_sintetico("serie")
    dados = pipeline.ler(lt.id, "lote.json")
    dados["dia"] = "2026-12-13"
    pipeline.gravar(lt.id, "lote.json", dados)

    assert pipeline.serie_do_lote(lt.id, congelar=True) == "DIA 13 · META 30K: R$ 800"
    salvo = pipeline.ler(lt.id, "lote.json")
    assert salvo["selo_serie"]["texto"] == "DIA 13 · META 30K: R$ 800"
    assert salvo["serie_faturamento_pendente"] is None

    # depois da meia-noite, com mais faturamento anotado: o lote já gerado continua com o mesmo selo
    mais = dict(SERIE, acumulado=9000, dias=dict(SERIE["dias"], **{"2026-12-15": 7000}))
    _ligar_serie(mais)
    assert pipeline.serie_do_lote(lt.id, congelar=True) == "DIA 13 · META 30K: R$ 800"
    cfg = pipeline.cfg_do_lote(pipeline.ler(lt.id, "lote.json"))
    assert rend._serie_do_lote(cfg, {"canal": "danilo"}) == "DIA 13 · META 30K: R$ 800"

    # outro lote gravado num dia SEM faturamento anotado: a revisão pergunta, e o selo não é congelado ainda
    lt2 = lote_sintetico("serie2")
    d2 = pipeline.ler(lt2.id, "lote.json")
    d2["dia"] = "2026-12-12"
    pipeline.gravar(lt2.id, "lote.json", d2)
    pipeline.serie_do_lote(lt2.id, congelar=True)
    salvo2 = pipeline.ler(lt2.id, "lote.json")
    assert salvo2["serie_faturamento_pendente"]["data"] == "2026-12-12"
    # 1.7.3: a pergunta é a do desafio do canal ("Quanto você fez hoje?" no dia da gravação), sem nome no código
    assert salvo2["serie_faturamento_pendente"]["pergunta"] == "Quanto você fez em 12/12?"
    assert "selo_serie" not in salvo2


def _render(lt, tmp_path, corte, previa=True, cfg_extra=None):
    cfg = pipeline.cfg_do_lote(pipeline.ler(lt.id, "lote.json"))
    cfg["encoder"] = "libx264"
    cfg.update(cfg_extra or {})
    trab = tmp_path / f"trab_{corte['id']}"
    rend.renderizar_corte(corte, lt.videos, lt.transcricoes, cfg, trab, tmp_path / f"{corte['id']}.mp4", previa=previa)
    return (trab / "legendas.ass").read_text(encoding="utf-8")


def test_selo_congelado_entra_no_video(lote_sintetico, tmp_path):
    _ligar_serie(SERIE)
    lt = lote_sintetico("serie3", dur=12.0)   # gancho (~5 s) + 3 s de selo cabem
    dados = pipeline.ler(lt.id, "lote.json")
    dados["dia"] = "2026-12-13"
    dados["selo_serie"] = {"texto": "DIA 13 · META 30K: R$ 800", "data": "2026-12-13", "fixado_em": 1}
    pipeline.gravar(lt.id, "lote.json", dados)
    _ligar_serie(dict(SERIE, acumulado=9999))           # o acumulado de hoje é outro: o vídeo usa o congelado
    ass = _render(lt, tmp_path, {"id": "C1", "titulo_gancho": "Série", "modo": "auto",
                                 "trechos": [{"video": "V1", "inicio": 0.0, "fim": 12.0}]})
    assert "DIA 13 · META 30K: R$ 800" in ass


def test_selo_parte(lote_sintetico, tmp_path):
    lt = lote_sintetico("parte", dur=6.0)
    ass = _render(lt, tmp_path, {"id": "C1", "titulo_gancho": "Quanto eu fiz hoje", "modo": "auto",
                                 "parte": {"n": 1, "de": 2, "grupo": "g1"},
                                 "trechos": [{"video": "V1", "inicio": 0.0, "fim": 6.0}]})
    linhas = [ln for ln in ass.splitlines() if ln.startswith("Dialogue:") and ln.endswith("PARTE 1")]
    assert linhas, "selo PARTE 1 não entrou"
    campos = linhas[0].split(",")
    assert campos[1] == "0:00:00.20" and campos[2] == "0:00:02.70"
    y = float(re.search(r"\\pos\(([\d.]+),([\d.]+)\)", linhas[0]).group(2))
    # abaixo da caixa do gancho (que fica em ~19% da altura): nunca por cima dele
    tit = [ln for ln in ass.splitlines() if ln.startswith("Dialogue:") and "QUANTO" in ln.upper()
           and "PARTE" not in ln]
    y_tit = max(float(re.search(r"\\pos\(([\d.]+),([\d.]+)\)", ln).group(2)) for ln in tit)
    assert y > y_tit
    # sem "parte": sem selo
    ass2 = _render(lt, tmp_path, {"id": "C2", "titulo_gancho": "Quanto eu fiz hoje", "modo": "auto",
                                  "trechos": [{"video": "V1", "inicio": 0.0, "fim": 6.0}]})
    assert "PARTE" not in ass2


def test_previa_com_desfoque_avisa(lote_sintetico, tmp_path):
    lt = lote_sintetico("desfoque", dur=5.0)
    corte = {"id": "C1", "titulo_gancho": "Desfoque", "modo": "auto", "desfocar": True,
             "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}]}
    _render(lt, tmp_path, corte, previa=True)
    rel = corte["relatorio_render"]
    assert rel["aviso_previa"] == "A prévia sai sem o desfoque; o vídeo final sai com desfoque"
    assert rel["aviso_previa"] in rel["avisos"]
    corte2 = dict(corte, id="C2", desfocar=False)
    _render(lt, tmp_path, corte2, previa=True)
    assert "aviso_previa" not in corte2["relatorio_render"]
