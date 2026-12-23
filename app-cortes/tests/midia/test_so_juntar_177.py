"""1.7.7: "Só juntar os vídeos" (pedido do Danilo, 22/12): todos inteiros, na ordem, deitado, com o som deles e sem enfeite."""
import json
import subprocess

import pytest

from cortes_app import config, midia, narracao, pipeline, renderizar

pytestmark = pytest.mark.midia


@pytest.fixture
def lote(app_isolado, tmp_path, monkeypatch):
    def criar(cores, durs, opcoes, palavras=None):
        arqs = []
        for k, (cor, d) in enumerate(zip(cores, durs)):
            a = tmp_path / f"c{k}.mp4"
            subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color={cor}:s=640x360:r=30:d={d}",
                            "-f", "lavfi", "-i", f"sine=f={300 + 200 * k}:d={d}", "-pix_fmt", "yuv420p", str(a)], check=True)
            arqs.append(a)
        lid = "2026-12-22_225739"
        (config.LOTES / lid).mkdir(parents=True)
        pal = palavras or {}
        videos = [{"id": f"V{i + 1}", "nome": a.name, "caminho": str(a), "duracao": midia.info(str(a)).duracao, "rostos": [], "reacoes": [],
                   "transcricao": {"duracao": d, "palavras": pal.get(i, []),
                                   "segmentos": [{"ini": w[0], "fim": w[1], "texto": w[2]} for w in pal.get(i, [])]}}
                  for i, (a, d) in enumerate(zip(arqs, durs))]
        dados = {"id": lid, "modo": "edicao", "canal": "danilo", "arquivos": [str(a) for a in arqs], "opcoes": opcoes, "formato": "horizontal",
                 "videos": [{k: v[k] for k in ("id", "nome", "caminho", "duracao")} for v in videos]}
        (config.LOTES / lid / "lote.json").write_text(json.dumps(dados), encoding="utf-8")
        monkeypatch.setattr(pipeline, "_previa_e_marcar", lambda *a, **k: None)
        cfg = dict(pipeline.cfg_do_lote(dados), acesso_claude="offline", desfocar_placas=False)
        return lid, dados, videos, cfg
    return criar


def _plano(lid):
    return json.loads((config.LOTES / lid / "plano.json").read_text(encoding="utf-8"))["edicao"]


def _cor(arq, t):
    r = subprocess.run([midia.FFMPEG, "-v", "error", "-ss", str(t), "-i", str(arq), "-frames:v", "1", "-vf", "scale=1:1", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return tuple(r[:3])


def _gerar(e, videos, cfg, tmp_path):
    saida = tmp_path / "s.mp4"
    renderizar.renderizar_corte(e, {v["id"]: v["caminho"] for v in videos}, {v["id"]: v["transcricao"] for v in videos}, cfg, tmp_path / "t", saida)
    return saida


def test_sai_inteiro_na_ordem_e_deitado(lote, tmp_path, monkeypatch):
    # o 3º é escuro e o 1º tem uma fala curta com silêncio longo: nada disso pode ser cortado
    lid, dados, videos, cfg = lote(["red", "green", "black", "blue"], [9.0, 7.0, 4.0, 3.0], {"tipo_video": "juntar"},
                                   {0: [[1.0, 1.5, "ganhei"], [1.6, 2.2, "100"], [2.3, 2.9, "reais"]]})
    from cortes_app import selecionar
    monkeypatch.setattr(selecionar, "escolher_edicao", lambda *a: pytest.fail("não pode chamar a IA"))
    pipeline._analisar_edicao(lid, dados, videos, dict(cfg, acesso_claude="api"), "")
    e = _plano(lid)
    assert [t["video"] for t in e["trechos"]] == ["V1", "V2", "V3", "V4"]
    assert e["tirar_pausas"] is False and e["legendas"] is False and e["tipo_video"] == "juntar"
    s = _gerar(e, videos, cfg, tmp_path)
    inf = midia.info(str(s))
    assert abs(inf.duracao - 23.0) < 0.3 and inf.largura > inf.altura and inf.tem_audio
    r, g, p, b = _cor(s, 5), _cor(s, 12), _cor(s, 18), _cor(s, 21.5)
    assert r[0] > 200 and g[1] > 90 and max(p) < 40 and b[2] > 200
    # troca seca: um quadro antes e um depois da emenda já são as cores cheias
    assert _cor(s, 8.9)[0] > 200 and _cor(s, 9.1)[0] < 60


def test_lote_que_deu_erro_vira_juntar_na_revisao_e_volta(lote, tmp_path):
    lid, dados, videos, cfg = lote(["red", "green"], [3.0, 8.0], {})
    velho = {"modo": "edicao", "edicao": {"id": "E1", "titulos": ["x"], "titulo": "x", "descricao": "", "trechos": [], "formato": "horizontal",
                                          "modo": "auto", "legendas": True, "tirar_pausas": True, "aprovado": True, "duracao": 0}}
    pipeline.gravar(lid, "plano.json", velho)
    narracao.ajustar(lid, {"tipo": "juntar"}, cfg)
    e = _plano(lid)
    assert [round(t["fim"]) for t in e["trechos"]] == [3, 8] and e["duracao_estimada"] == 11.0
    assert abs(midia.info(str(_gerar(e, videos, cfg, tmp_path))).duracao - 11.0) < 0.3
    with pytest.raises(ValueError, match="Não achei fala"):       # ninguém fala: montar pela fala daria o roteiro vazio de novo
        narracao.ajustar(lid, {"tipo": "vlog"}, cfg)
    assert _plano(lid)["tipo_video"] == "juntar"


@pytest.mark.parametrize("sobra", [0.1, 1.0, 2.9])
def test_ultimo_video_vai_ate_o_fim_mesmo_com_fala(lote, tmp_path, sobra):
    f = 4.0 - sobra
    lid, dados, videos, cfg = lote(["red", "green"], [3.0, 4.0], {"tipo_video": "juntar"}, {1: [[f - 0.6, f, "tchau"]]})
    pipeline._analisar_edicao(lid, dados, videos, cfg, "")
    assert abs(midia.info(str(_gerar(_plano(lid), videos, cfg, tmp_path))).duracao - 7.0) < 0.1
    narracao.ajustar(lid, {"tipo": "conversa"}, cfg)              # com fala, dá para voltar
    e = _plano(lid)
    assert e["legendas"] is True and e["tirar_pausas"] is True and e["trechos"]


def test_tela_atrasada_nao_desfaz_a_troca_de_tipo(lote, app_isolado):
    """Achado do crítico: a tela salva o plano inteiro; com as cenas de antes, apagava a troca."""
    from cortes_app import servidor
    lid, dados, videos, cfg = lote(["red", "green"], [3.0, 4.0], {})
    velho = {"modo": "edicao", "edicao": {"id": "E1", "titulos": ["x"], "titulo": "x", "descricao": "", "trechos": [], "formato": "horizontal",
                                          "modo": "auto", "legendas": True, "tirar_pausas": True, "aprovado": True}}
    pipeline.gravar(lid, "plano.json", velho)
    narracao.ajustar(lid, {"tipo": "juntar"}, cfg)
    velho["edicao"]["titulo"] = "Meu dia"
    servidor._salvar_plano_travado(lid, json.loads(json.dumps(velho)))
    e = _plano(lid)
    assert e["titulo"] == "Meu dia" and len(e["trechos"]) == 2 and e["tirar_pausas"] is False and e["tipo_video"] == "juntar"
    e["trechos"].reverse()                                        # a tela em dia muda a ordem normalmente
    servidor._salvar_plano_travado(lid, {"modo": "edicao", "edicao": json.loads(json.dumps(e))})
    assert [t["video"] for t in _plano(lid)["trechos"]] == ["V2", "V1"]


def test_palavrao_continua_com_bipe(lote, monkeypatch):
    lid, dados, videos, cfg = lote(["red"], [4.0], {"tipo_video": "juntar"}, {0: [[1.0, 1.5, "caralho"]]})
    cfg["bipe_palavrao"] = True
    pipeline._analisar_edicao(lid, dados, videos, cfg, "")
    assert any(o["acao"] == "bipar" for o in _plano(lid)["ocultar"])


def test_analisar_de_novo_respeita_o_tipo_escolhido_na_revisao(lote):
    lid, dados, videos, cfg = lote(["red", "green"], [9.0, 8.0], {})
    pipeline.gravar(lid, "plano.json", {"modo": "edicao", "edicao": {"id": "E1", "trechos": [], "titulos": [], "titulo": "", "legendas": True}})
    narracao.ajustar(lid, {"tipo": "juntar"}, cfg)
    pipeline._analisar_edicao(lid, pipeline.ler(lid, "lote.json"), videos, cfg, "")
    e = _plano(lid)
    assert e["tipo_video"] == "juntar" and round(e["trechos"][0]["fim"]) == 9
    narracao.ajustar(lid, {"tipo": "conversa"}, cfg)              # as cenas pela imagem da análise permitem voltar
    assert narracao.tipo_do_lote(pipeline.ler(lid, "lote.json")) == "conversa" and _plano(lid)["legendas"] is True


def test_cartao_no_valor_so_quando_a_pessoa_liga(lote, tmp_path):
    """1.8.1: no "Só juntar", o cartão e o plim são uma opção desligada de fábrica; ligada, nada é cortado."""
    lid, dados, videos, cfg = lote(["gray", "gray"], [8.0, 4.0], {"tipo_video": "juntar"}, {0: [[3.0, 3.4, "300"], [3.5, 4.0, "reais"]]})
    pipeline._analisar_edicao(lid, dados, videos, cfg, "")
    e = _plano(lid)
    s = _gerar(e, videos, cfg, tmp_path)
    assert not e["relatorio_render"].get("popups") and "cartoes" not in e and abs(midia.info(str(s)).duracao - 12.0) < 0.2
    e["cartoes"] = True
    s = _gerar(e, videos, cfg, tmp_path)
    assert abs(midia.info(str(s)).duracao - 12.0) < 0.2 and "300" in json.dumps(e.get("relatorio_render", {}).get("popups") or e.get("efeitos_usados") or {})
