"""H1d (1.6.1): vídeo de celular em HDR (HLG/PQ, 10 bits, BT.2020) sai SDR BT.709 com a cor do original em TODOS os
caminhos: cortes, edição completa, narração por cima (já montado, bruto, misto), editor (congelar, replay,
velocidade), quadro de fora do trecho, desfoque de placas e as capturas/miniaturas que alimentam a análise.

O vídeo de teste (conftest: tipos "hlg" e "pq") é uma cena SDR azul convertida de verdade para HDR pelo zscale.
"Lavado" = saturação baixa e pretos levantados: o quadro de cada caminho é comparado com a conversão de referência
(midia.filtro_sdr direto no original) e com a leitura ingênua (sem converter), que é o defeito do vlog do dia 14."""
import copy
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG, ffprobe_json, gravar_transcricao
from cortes_app import config, midia, pipeline, renderizar as rend

TOL_Y = 12.0          # brilho (0-255) contra a referência
TOL_S = 0.07          # saturação (0-1) contra a referência


@pytest.fixture(autouse=True)
def _precisa_zscale():
    if not FFMPEG or not midia.tem_zscale():
        pytest.skip("este FFmpeg não tem o zscale (o vídeo HDR de teste é feito com ele)")


def _rgb(arq, t: float, vf: str = "") -> np.ndarray:
    ss = ["-ss", f"{t:.3f}"] if t > 0 else []          # imagem (jpg): sem -ss (com ele o FFmpeg não lê nada)
    r = subprocess.run([FFMPEG, "-v", "error", *ss, "-i", str(arq), "-frames:v", "1",
                        "-vf", f"{vf}scale=160:-2:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, timeout=120)
    assert r.stdout, r.stderr.decode("utf-8", "replace")[-300:]
    a = np.frombuffer(r.stdout, np.uint8)
    return a.reshape(-1, 160, 3).astype(np.float32)


def _medidas(img: np.ndarray, regiao=None) -> tuple:
    """(brilho mediano, saturação mediana) de uma região (y0, y1, x0, x1 em frações) da imagem RGB."""
    if regiao:
        h, w = img.shape[:2]
        y0, y1, x0, x1 = regiao
        img = img[int(h * y0):max(int(h * y1), int(h * y0) + 1), int(w * x0):max(int(w * x1), int(w * x0) + 1)]
    px = img.reshape(-1, 3)
    y = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    mx, mn = px.max(1), px.min(1)
    s = (mx - mn) / np.maximum(mx, 1)
    return float(np.median(y)), float(np.median(s))


def _referencia(original, t: float = 1.5) -> dict:
    """O azul do fundo convertido do jeito certo (filtro do app) e do jeito errado (sem converter)."""
    inf = midia.info(str(original))
    assert inf.hdr and inf.bits == 10
    certo = _medidas(_rgb(original, t, midia.filtro_sdr(inf)), (0.5, 0.95, 0.0, 1.0))
    errado = _medidas(_rgb(original, t), (0.5, 0.95, 0.0, 1.0))
    assert certo[1] - errado[1] > 0.12, "o vídeo de teste precisa diferenciar o certo do lavado"
    return {"y": certo[0], "s": certo[1], "y_lavado": errado[0], "s_lavado": errado[1]}


def _cor_certa(medida: tuple, ref: dict, onde: str) -> None:
    y, s = medida
    assert abs(y - ref["y"]) <= TOL_Y, f"{onde}: brilho {y:.1f} (referência {ref['y']:.1f}, lavado {ref['y_lavado']:.1f})"
    assert abs(s - ref["s"]) <= TOL_S, f"{onde}: saturação {s:.3f} (referência {ref['s']:.3f}, lavado {ref['s_lavado']:.3f})"
    assert s > ref["s_lavado"] + 0.08, f"{onde}: saiu lavado (saturação {s:.3f}, lavado {ref['s_lavado']:.3f})"


def _sdr_709(arq) -> None:
    """O vídeo pronto é 8 bits 4:2:0 e, se marcado, marcado BT.709 (nunca HLG/PQ/BT.2020)."""
    v = next(x for x in ffprobe_json(arq)["streams"] if x["codec_type"] == "video")
    assert v.get("pix_fmt") == "yuv420p", v.get("pix_fmt")
    assert v.get("color_transfer") in (None, "bt709", "unknown"), v.get("color_transfer")
    assert v.get("color_primaries") in (None, "bt709", "unknown"), v.get("color_primaries")
    assert v.get("color_space") in (None, "bt709", "unknown"), v.get("color_space")


# ---------------------------------------------------------------- cortes e edição completa (renderizar_corte)
@pytest.fixture
def cena_hdr(app_isolado, video_sintetico, transcricao_falsa, tmp_path):
    def fazer(tipo="hlg", dur=4.0):
        v = video_sintetico(tipo, f"celular {tipo} ç.mp4", tmp_path / "vídeos", dur)
        cfg = pipeline.cfg_do_lote({"opcoes": {}})
        cfg["tirar_pausas"] = False
        cfg.setdefault("aparencia", {}).setdefault("memes", {}).update({"emojis": False, "comentarios": False})
        return {"HDR": str(v)}, {"HDR": transcricao_falsa(n=0, duracao=dur)}, cfg, v
    return fazer


def _render(cena, corte, nome, tmp_path):
    V, T, cfg, _ = cena
    c = copy.deepcopy(corte)
    c.setdefault("id", "C1")
    c.setdefault("titulo_gancho", "")
    c.setdefault("tirar_pausas", False)
    saida = tmp_path / "saída" / f"{nome}.mp4"
    trab = tmp_path / "trab" / nome
    dur = rend.renderizar_corte(c, V, T, copy.deepcopy(cfg), trab, saida, previa=True)
    assert saida.exists() and dur > 0.5
    return c, saida, dur, trab


@pytest.mark.parametrize("tipo", ["hlg", "pq"])
def test_corte_vertical_hdr_sai_sdr_com_a_cor_certa(cena_hdr, tmp_path, tipo):
    cena = cena_hdr(tipo)
    ref = _referencia(cena[3])
    _, saida, dur, trab = _render(cena, {"trechos": [{"video": "HDR", "inicio": 0.0, "fim": 3.0}], "modo": "auto"},
                                  f"corte_{tipo}", tmp_path)
    _sdr_709(saida)
    assert "zscale=tin=" in (trab / "filtro.txt").read_text(encoding="utf-8")
    # meio da tela (no 9:16 do 16:9 o fundo é desfocado e mais saturado de propósito: mede só a imagem)
    _cor_certa(_medidas(_rgb(saida, 1.5), (0.45, 0.55, 0.35, 0.65)), ref, f"corte {tipo}")


def test_edicao_completa_horizontal_hdr(cena_hdr, tmp_path):
    cena = cena_hdr("hlg", 6.0)
    ref = _referencia(cena[3])
    corte = {"id": "E1", "titulos": ["t"], "titulo": "t", "formato": "horizontal", "modo": "auto",
             "trechos": [{"video": "HDR", "inicio": 0.0, "fim": 2.5, "capitulo": "A"},
                         {"video": "HDR", "inicio": 3.0, "fim": 5.5, "capitulo": "B"}]}
    _, saida, dur, _ = _render(cena, corte, "edicao_hlg", tmp_path)
    _sdr_709(saida)
    v = next(x for x in ffprobe_json(saida)["streams"] if x["codec_type"] == "video")
    assert int(v["width"]) > int(v["height"])
    for t in (1.0, dur - 1.0):
        _cor_certa(_medidas(_rgb(saida, t), (0.5, 0.95, 0.0, 1.0)), ref, f"edição completa em {t:.1f}s")


def test_editor_congelar_replay_velocidade_hdr(cena_hdr, tmp_path):
    cena = cena_hdr("hlg", 8.0)
    ref = _referencia(cena[3])
    eds = [{"id": "v", "tipo": "velocidade", "video": "HDR", "inicio": 0.5, "fim": 2.0, "velocidade": 2.0},
           {"id": "c", "tipo": "congelar", "video": "HDR", "inicio": 3.0, "fim": 3.8, "zoom_lento": False},
           {"id": "r", "tipo": "replay", "video": "HDR", "inicio": 5.0, "fim": 6.0, "velocidade": 0.75}]
    c, saida, dur, _ = _render(cena, {"trechos": [{"video": "HDR", "inicio": 0.0, "fim": 7.5}], "edicoes": eds},
                               "editor_hlg", tmp_path)
    feitos = {e["tipo"][0]: e for e in c["efeitos_usados"]["edicoes"]}
    assert {"v", "c", "r"} <= set(feitos), feitos
    _sdr_709(saida)
    regiao = (0.45, 0.55, 0.35, 0.65)
    _cor_certa(_medidas(_rgb(saida, feitos["c"]["t"] + 0.3), regiao), ref, "imagem congelada")
    _cor_certa(_medidas(_rgb(saida, feitos["r"]["t"] + 0.4), regiao), ref, "replay")
    _cor_certa(_medidas(_rgb(saida, feitos["v"]["t"] + 0.2), regiao), ref, "trecho acelerado")


def test_quadro_de_fora_do_trecho_hdr(app_isolado, tmp_path):
    """Trecho todo preto com fala: a imagem vem de um quadro bom de FORA do trecho, que também é HDR."""
    arq = tmp_path / "liga e apaga hlg.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2060C0:s=640x360:r=30:d=3",
                    "-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=4", "-f", "lavfi", "-i", "sine=f=220:d=7",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0,zscale=tin=bt709:min=bt709:pin=bt709:rin=tv:"
                    "t=arib-std-b67:p=bt2020:m=bt2020nc:r=tv:npl=203,format=yuv420p10le[v]",
                    "-map", "[v]", "-map", "2:a", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params",
                    "log-level=error", "-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc",
                    "arib-std-b67", "-colorspace", "bt2020nc", "-c:a", "aac", "-shortest", str(arq)],
                   check=True, capture_output=True, timeout=180)
    ref = _referencia(arq, 1.0)
    V = {"PR": str(arq)}
    T = {"PR": {"duracao": 7.0, "segmentos": [], "palavras": [[3.4 + 0.4 * k, 3.7 + 0.4 * k, f"fala{k}", 0.9]
                                                             for k in range(8)]}}
    cfg = pipeline.cfg_do_lote({"opcoes": {}})
    cfg["tirar_pausas"] = False
    cfg.setdefault("aparencia", {}).setdefault("memes", {}).update({"emojis": False, "comentarios": False})
    _, saida, dur, trab = _render((V, T, cfg, arq), {"trechos": [{"video": "PR", "inicio": 3.3, "fim": 6.6}]},
                                  "fora_do_trecho", tmp_path)
    filtro = (trab / "filtro.txt").read_text(encoding="utf-8")
    if "trim=end_frame=1" not in filtro:
        pytest.skip("este render não usou o quadro de fora do trecho")
    _sdr_709(saida)
    _cor_certa(_medidas(_rgb(saida, dur / 2), (0.45, 0.55, 0.35, 0.65)), ref, "quadro de fora do trecho")


def test_desfoque_de_placa_no_video_hdr(cena_hdr, tmp_path, monkeypatch):
    """Placa borrada (desfoque à mão e detector): o borrão entra depois da conversão, e o detector lê em SDR."""
    from cortes_app import placas
    cena = cena_hdr("hlg", 4.0)
    ref = _referencia(cena[3])
    caixa = {"id": "d", "video": "HDR", "x": 0.30, "y": 0.55, "w": 0.4, "h": 0.15, "motivo": "placa"}
    _, saida, dur, trab = _render(cena, {"trechos": [{"video": "HDR", "inicio": 0.0, "fim": 3.0}], "modo": "cinema",
                                         "desfoques": [caixa]}, "placa_hlg", tmp_path)
    _sdr_709(saida)
    filtro = (trab / "filtro.txt").read_text(encoding="utf-8")
    assert filtro.index("zscale=tin=") < filtro.index("gblur"), "o borrão vem depois da conversão para SDR"
    _cor_certa(_medidas(_rgb(saida, 1.5), (0.42, 0.47, 0.2, 0.8)), ref, "imagem com a placa borrada")
    # o detector de placas recebe o quadro já em SDR (como ele aparece no vídeo pronto)
    vistos = []
    inf = midia.info(str(cena[3]))
    placas._ler(str(cena[3]), 1.0, 0.5, 2.0, inf,
                lambda img: vistos.append(img[img.shape[0] // 2:, :, ::-1].astype(np.float32)) or [])
    assert vistos
    _cor_certa(_medidas(vistos[0]), ref, "quadro lido pelo detector de placas")


# ---------------------------------------------------------------- narração por cima (já montado, bruto, misto)
def _pal(ini, fim, txt):
    ws = txt.split()
    d = (fim - ini) / len(ws)
    return [[round(ini + k * d, 2), round(ini + k * d + d * 0.9, 2), w, 0.9] for k, w in enumerate(ws)]


@pytest.mark.parametrize("tipo", ["montado", "bruto", "hibrido"])
def test_narracao_por_cima_hdr(app_isolado, video_sintetico, tmp_path, tipo):
    from cortes_app import narracao
    v = video_sintetico("hlg", f"vlog hlg {tipo}.mp4", tmp_path / "v", 20.0)
    ref = _referencia(v, 6.0)
    n = tmp_path / f"narr_{tipo}.m4a"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=1000:d=14", "-c:a", "aac", str(n)],
                   check=True, capture_output=True, timeout=120)
    pal_video = _pal(2.0, 4.0, "olha faturamos duzentos reais") + _pal(12.0, 14.0, "chegamos mercedes estacionamento agora")
    pal_narr = (_pal(0.5, 3.0, "bom dia rapaziada") + _pal(4.5, 6.5, "faturamos duzentos reais hoje")
                + _pal(8.0, 11.0, "depois fomos embora para casa") + _pal(11.5, 13.5, "chegamos mercedes estacionamento"))
    cfg = config.carregar()
    gravar_transcricao(v, {"duracao": 20.0, "segmentos": [], "palavras": pal_video})
    narracao._arq_cache_narracao(str(n), cfg).write_text(
        __import__("json").dumps({"duracao": 14.0, "segmentos": [], "palavras": pal_narr}), encoding="utf-8")
    op = narracao.opcoes_validas({"tipo_video": tipo, "narracao": str(n), "acesso_claude": "offline", "qualidade": "720p"})
    lote = pipeline.criar_lote([], [str(v)], f"hdr_{tipo}", "edicao", "horizontal", None, op)
    dados = pipeline.ler(lote, "lote.json")
    dados["videos"] = [{"id": "V1", "nome": v.name, "caminho": str(v), "duracao": 20.0}]
    pipeline.gravar(lote, "lote.json", dados)
    item = {"id": "E1", "titulo": "Teste", "trechos": [{"video": "V1", "inicio": 1.8, "fim": 4.4}],
            "formato": "horizontal", "legendas": True, "qualidade": "720p", "modo": "auto"}
    vids = [{"id": "V1", "caminho": str(v), "duracao": 20.0, "transcricao": {"palavras": pal_video, "segmentos": []}}]
    item = narracao.preparar_edicao(lote, dados, vids, pipeline.cfg_do_lote(dados), item)
    pipeline.gravar(lote, "plano.json", {"modo": "edicao", "edicao": item})
    saida = tmp_path / f"narracao_{tipo}.mp4"
    dur = narracao.renderizar(lote, item, pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")),
                              tmp_path / f"trab_{tipo}", saida, previa=True)
    _sdr_709(saida)
    v_out = next(x for x in ffprobe_json(saida)["streams"] if x["codec_type"] == "video")
    assert v_out.get("color_transfer") == "bt709", "o vídeo da narração sai marcado BT.709"
    for t in (dur * 0.3, dur * 0.7):     # metade de cima (a legenda da narração fica embaixo)
        _cor_certa(_medidas(_rgb(saida, t), (0.3, 0.6, 0.0, 1.0)), ref, f"narração ({tipo}) em {t:.1f}s")


# ---------------------------------------------------------------- capturas e miniaturas (análise e telas)
def test_miniaturas_e_capturas_do_hdr(app_isolado, video_sintetico, tmp_path):
    v = video_sintetico("hlg", "celular hlg.mp4", tmp_path / "v", 4.0)
    ref = _referencia(v, 1.5)
    # thumbnail do corte (momento_thumbnail) e miniatura da lista
    thumb = tmp_path / "thumb.jpg"
    # 1.6.2: sem momento seguro da capa, a miniatura sai do vídeo PRONTO (aqui o próprio HDR, para testar a conversão)
    pipeline._thumbnail({"momento_thumbnail": {"video": "V1", "inicio": 1.0, "fim": 2.0}, "duracao_final": 4.0},
                        {"V1": str(v)}, thumb, pronto=v)
    _cor_certa(_medidas(_rgb(thumb, 0), (0.5, 0.95, 0.0, 1.0)), ref, "thumbnail do corte")
    mini = tmp_path / "mini.jpg"
    pipeline._miniatura(v, mini, 1.5)
    _cor_certa(_medidas(_rgb(mini, 0), (0.5, 0.95, 0.0, 1.0)), ref, "miniatura")
    # prévia leve da revisão
    previa = tmp_path / "previa.mp4"
    pipeline.gerar_previa([{"video": "V1", "inicio": 0.5, "fim": 2.5}], {"V1": str(v)}, previa)
    _cor_certa(_medidas(_rgb(previa, 1.0), (0.6, 0.75, 0.3, 0.7)), ref, "prévia da revisão")
    # mosaico das referências
    from cortes_app import referencias
    mos = referencias._mosaico(str(v), 4.0, tmp_path / "mosaico.jpg")
    _cor_certa(_medidas(_rgb(mos, 0), (0.25, 0.5, 0.0, 1.0)), ref, "mosaico de referência")


def test_leituras_de_analise_em_sdr(app_isolado, video_sintetico, tmp_path):
    """Rostos (amostrar/luma/presença), cenas (brilho para o B-roll) e a assinatura da cena do editor leem o quadro
    já convertido: o brilho bate com o da referência (cinza do quadro em SDR)."""
    from cortes_app import cenas, rostos
    v = video_sintetico("pq", "celular pq.mp4", tmp_path / "v", 4.0)      # PQ: sem converter, o brilho erra muito
    inf = midia.info(str(v))
    cinza = lambda vf: float(np.median(_rgb(v, 1.5, vf)[45:, :] @ np.array([0.299, 0.587, 0.114], np.float32)))  # noqa: E731
    certo, errado = cinza(midia.filtro_sdr(inf)), cinza("")
    assert abs(certo - errado) > 8
    am = rostos.amostrar(str(v), 1.0, 2.0, inf, fps=4)
    assert am.luma and abs(np.median([x[1] for x in am.luma]) - certo) < abs(np.median([x[1] for x in am.luma]) - errado)
    lu = rostos.luma(str(v), 1.0, 2.0, fps=4)
    assert lu and abs(np.median([x[1] for x in lu]) - certo) < abs(np.median([x[1] for x in lu]) - errado)
    tempos, quadros = cenas._ler_quadros(str(v), False, 4.0)[:2]
    assert len(quadros) and abs(float(np.median(quadros)) - certo) < abs(float(np.median(quadros)) - errado)
    assert rostos.presenca(str(v), inf) is not None
