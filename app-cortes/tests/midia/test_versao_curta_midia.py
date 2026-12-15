"""1.6.1 (D1): narração "já montado" de ~4 min vira a versão curta de até 2min59 — gerada pedaço por pedaço (memória
baixa), com a legenda acompanhando o corte (palavras que saíram não aparecem; as que ficam caem no tempo novo)."""
import json
import re
import subprocess

from conftest import FFMPEG
from cortes_app import config, narracao, pipeline, versao_curta


def _ts(s):
    h, m, x = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(x)


def test_narracao_de_4_min_vira_curta_ate_179s(app_isolado, tmp_path):
    dur = 236.0
    v = tmp_path / "vlog.mp4"
    n = tmp_path / "narr.m4a"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=180x320:r=15:d={dur}", "-f", "lavfi",
                    "-i", f"sine=f=220:d={dur}", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(v)], check=True, timeout=300)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=1000:d={dur}", "-c:a", "aac", str(n)],
                   check=True, timeout=120)
    frases = ["olha nós aí acordando cedo", "toma toma de novo vamo que vamo", "faturei trezentos reais hoje",
              "é isso mesmo rapaziada é isso mesmo", "tome-lhe tome-lhe de novo", "deu 86 km rodado",
              "vamo na sequência tome mais um", "bora que bora vamo que vamo", "o dia foi bom"] * 3
    frases[-1] = "bora dormir que amanhã tem mais"
    pal, t = [], 0.5
    for k, f in enumerate(frases):
        ws = f.split()
        for j, w in enumerate(ws):
            pal.append([round(t + j * 0.5, 2), round(t + j * 0.5 + 0.4, 2), f"{w}{k}" if w == "dia" else w, 0.9])
        t += 8.5
    cfg = config.carregar()
    op = narracao.opcoes_validas({"tipo_video": "montado", "narracao": str(n), "acesso_claude": "offline"})
    lote = pipeline.criar_lote([], [str(v)], "curta4min", "edicao", "vertical", None, dict(op, destino="curto"))
    dados = pipeline.ler(lote, "lote.json")
    dados["videos"] = [{"id": "V1", "nome": "vlog.mp4", "caminho": str(v), "duracao": dur}]
    pipeline.gravar(lote, "lote.json", dados)
    cfg = pipeline.cfg_do_lote(dados)
    narracao._arq_cache_narracao(str(n), cfg).write_text(json.dumps({"duracao": dur, "segmentos": [], "palavras": pal}))
    item = {"id": "E1", "titulo": "T", "trechos": [{"video": "V1", "inicio": 0, "fim": dur}], "formato": "vertical",
            "legendas": True, "qualidade": "720p", "modo": "auto"}
    item = narracao.preparar_edicao(lote, dados, [{"id": "V1", "caminho": str(v), "duracao": dur,
                                                   "transcricao": {"palavras": [], "segmentos": []}}], cfg, item)
    item["destino"] = "curto"
    versao_curta.calcular(lote, item, cfg)
    vc = item["versao_curta"]
    assert vc["total_longo"] > 179 and vc["total_curto"] <= 179
    saida = tmp_path / "curta.mp4"
    trab = tmp_path / "trab"
    dur_final = narracao.renderizar(lote, item, cfg, trab, saida, previa=True, curta=True)
    real = narracao.duracao(str(saida))
    assert real <= 179.5 and abs(real - dur_final) < 0.3 and abs(dur_final - vc["total_curto"]) < 1.0
    # pedaço por pedaço: vários arquivos de filtro, cada um lendo UM pedaço (nunca vários trims da mesma entrada)
    filtros = sorted(trab.glob("seg_*.txt"))
    assert len(filtros) >= 2
    for f in filtros:
        g = f.read_text(encoding="utf-8")
        assert g.count("[0:v]") == 1 and "concat=" not in g  # o desfoque de placa faz trims curtos DENTRO do pedaço
    # legenda acompanha: a fala que saiu não aparece; a que ficou cai no tempo novo
    ass = (trab / "narr.ass").read_text(encoding="utf-8")
    eventos = [l for l in ass.splitlines() if l.startswith("Dialogue")]
    spans = versao_curta.spans_ativos(vc)
    est = narracao.ler_estado(lote)
    p = narracao.planejar(est, narracao._contexto(lote, cfg), narracao.narracao_em_cache(str(n), cfg))
    for w in pal:
        if not w[2].startswith("dia"):
            continue
        o = narracao._n_para_saida(w[0], p["pecas"])
        saiu = any(a <= o < b for a, b in spans)
        linhas = [l for l in eventos if w[2].upper() in l.split(",,")[-1].replace("{\\alpha&HFF&}", "#")
                  .split("#")[0]]
        if saiu:
            assert not linhas, w
        else:
            esperado = o - versao_curta._antes(o, spans)
            assert linhas and min(abs(_ts(l.split(",")[1]) - esperado) for l in linhas) < 0.1, (w, esperado)
