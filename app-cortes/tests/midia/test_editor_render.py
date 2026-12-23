"""Editor do corte (1.6.0) no render de verdade (prévia, vídeos sintéticos): camadas de efeito, desfoque à mão,
vista da GoPro e o detector de placas num vídeo com uma placa desenhada."""
import copy
import subprocess
import re as _re
# o borrão de área/placa (com a borda macia: alfa em rampa feito no geq da imagem reduzida)
BORRAO = _re.compile(r"flags=area,(gblur=sigma=(1\.2|2\.5):threads=1,)?(format=yuva420p,geq=.*?,)?scale=\d+:\d+:flags=bicubic")

import numpy as np
import pytest

from conftest import FFMPEG, ffprobe_json
from cortes_app import editor_render, pipeline, placas, renderizar as rend


@pytest.fixture
def base(app_isolado, video_sintetico, transcricao_falsa, tmp_path):
    V = {"V1": str(video_sintetico("deitado", "GH010581.MP4", tmp_path / "v", 10.0)),
         "V2": str(video_sintetico("deitado", "GH010582.MP4", tmp_path / "v", 6.0)),
         "PE": str(video_sintetico("em_pe", "celular.mp4", tmp_path / "v", 5.0))}
    T = {"V1": transcricao_falsa(0.3, 9.6, 24, duracao=10.0), "V2": transcricao_falsa(0.3, 5.6, 12, duracao=6.0),
         "PE": transcricao_falsa(0.2, 4.8, 10, duracao=5.0)}
    cfg = pipeline.cfg_do_lote({"opcoes": {}})
    cfg["tirar_pausas"] = False
    return V, T, cfg, tmp_path


def _render(base, corte, nome, cfg_extra=None):
    V, T, cfg, tmp = base
    c = copy.deepcopy(corte)
    c.setdefault("id", "C1")
    c.setdefault("titulo_gancho", "Teste do editor")
    c.setdefault("tirar_pausas", False)
    cfg = dict(copy.deepcopy(cfg), **(cfg_extra or {}))
    saida = tmp / "saida" / f"{nome}.mp4"
    trab = tmp / "trab" / nome
    dur = rend.renderizar_corte(c, V, T, cfg, trab, saida, previa=True)
    return c, saida, dur, trab


def _dur(arq) -> float:
    return float(ffprobe_json(arq)["format"]["duration"])


def _quadro_cinza(arq, t, w, h) -> np.ndarray:
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t:.2f}", "-i", str(arq), "-frames:v", "1", "-vf",
                        f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(h, w).astype(np.float32)


def _detalhe(img: np.ndarray) -> float:
    """Energia de alta frequência (variância do laplaciano simples)."""
    lap = img[1:-1, 1:-1] * 4 - img[:-2, 1:-1] - img[2:, 1:-1] - img[1:-1, :-2] - img[1:-1, 2:]
    return float(lap.var())


def test_velocidade_e_replay_mudam_a_duracao(base):
    trechos = [{"video": "V1", "inicio": 0.0, "fim": 8.0}]
    _, s0, d0, _ = _render(base, {"trechos": trechos}, "sem_edicao")
    eds = [{"id": "e1", "tipo": "velocidade", "video": "V1", "inicio": 1.0, "fim": 3.0, "velocidade": 2.0},
           {"id": "e2", "tipo": "replay", "video": "V1", "inicio": 4.0, "fim": 5.5, "velocidade": 0.75}]
    c, s1, d1, _ = _render(base, {"trechos": trechos, "edicoes": eds}, "com_edicao")
    # 2 s a 2x = -1 s; replay de 1,5 s a 0,75x = +2 s  →  +1 s no total
    assert abs((d1 - d0) - 1.0) < 0.25, (d0, d1)
    assert abs(_dur(s1) - d1) < 0.4
    feitos = {e["tipo"] for e in c["efeitos_usados"]["edicoes"]}
    assert {"velocidade", "replay"} <= feitos
    v = next(x for x in ffprobe_json(s1)["streams"] if x["codec_type"] == "video")
    assert v["pix_fmt"] == "yuv420p" and int(v["height"]) > int(v["width"])


def test_efeitos_sem_mudar_a_duracao_e_transicao_entre_trechos(base):
    trechos = [{"video": "V1", "inicio": 0.0, "fim": 4.0}, {"video": "V2", "inicio": 0.5, "fim": 4.5}]
    eds = [{"id": "z", "tipo": "zoom", "video": "V1", "inicio": 1.0, "fim": 1.8, "intensidade": "forte"},
           {"id": "c", "tipo": "congelar", "video": "V1", "inicio": 2.2, "fim": 3.0, "zoom_lento": False},
           {"id": "t", "tipo": "tremor", "video": "V2", "inicio": 1.0, "fim": 1.6, "intensidade": "media"},
           {"id": "x", "tipo": "transicao", "video": "V2", "inicio": 0.5, "trecho": 1, "estilo": "flash"},
           {"id": "off", "tipo": "zoom", "video": "V1", "inicio": 0.5, "fim": 1.0, "ligado": False},
           {"id": "lixo", "tipo": "explodir", "video": "V1", "inicio": 1.0}]
    c0, s0, d0, _ = _render(base, {"trechos": trechos}, "base_dois")
    c, s1, d1, trab = _render(base, {"trechos": trechos, "edicoes": eds}, "efeitos")
    # nada disso muda a duração (só a transição automática que saiu devolve o tempo dela)
    devolvido = sum(rend.TRANSICOES[t] for _, t in c0["efeitos_usados"]["transicoes"])
    assert abs(d1 - d0 - devolvido) < 0.15, (d0, d1, devolvido)
    feitos = {e["id"] for e in c["efeitos_usados"]["edicoes"]}
    assert {"z", "c", "t", "x"} <= feitos and not ({"off", "lixo"} & feitos)
    # a transição escolhida tira a automática (chicote) daquela emenda
    assert not c["efeitos_usados"]["transicoes"]
    filtro = (trab / "filtro.txt").read_text(encoding="utf-8")
    assert "loop=loop=" in filtro and "eq=brightness" in filtro
    # congelado: dois quadros dentro do congelamento são iguais (a legenda pode mudar: compara a metade de cima)
    t_c = next(e["t"] for e in c["efeitos_usados"]["edicoes"] if e["id"] == "c")
    def mudanca(arq):          # meio da imagem (sem o gancho em cima nem a legenda embaixo)
        return float(np.abs(_quadro_cinza(arq, t_c + 0.2, 90, 160)[56:96]
                            - _quadro_cinza(arq, t_c + 0.6, 90, 160)[56:96]).mean())
    assert mudanca(s1) < 1.0 < mudanca(s0), (mudanca(s1), mudanca(s0))


def test_desfoque_a_mao_borra_so_a_area(base):
    caixa = {"id": "d1", "video": "PE", "x": 0.25, "y": 0.35, "w": 0.5, "h": 0.25, "motivo": "tela_app"}
    trechos = [{"video": "PE", "inicio": 0.0, "fim": 4.0}]
    _, s0, _, _ = _render(base, {"trechos": trechos, "modo": "auto"}, "pe_normal")
    _, s1, _, trab = _render(base, {"trechos": trechos, "modo": "auto", "desfoques": [caixa]}, "pe_borrado")
    assert BORRAO.search((trab / "filtro.txt").read_text(encoding="utf-8"))
    W, H = 270, 480
    f0, f1 = _quadro_cinza(s0, 1.5, W, H), _quadro_cinza(s1, 1.5, W, H)
    dentro = (slice(int(H * 0.40), int(H * 0.55)), slice(int(W * 0.32), int(W * 0.68)))
    fora = (slice(int(H * 0.05), int(H * 0.25)), slice(int(W * 0.05), int(W * 0.3)))
    assert _detalhe(f1[dentro]) < _detalhe(f0[dentro]) * 0.35
    assert _detalhe(f1[fora]) > _detalhe(f0[fora]) * 0.7


def test_vista_da_gopro_troca_o_cinema_pelo_recorte(base):
    V, T, cfg, tmp = base
    vistas = {"estrada": {"video": "V1", "caminho": V["V1"], "tempo": 2.0, "x": 0.3, "y": 0.0, "w": 0.3164, "h": 1.0}}
    trechos = [{"video": "V1", "inicio": 0.0, "fim": 4.0}]
    _, _, _, trab0 = _render(base, {"trechos": trechos, "modo": "auto"}, "sem_vista")
    assert "gblur=sigma=10" in (trab0 / "filtro.txt").read_text(encoding="utf-8")     # cinema com fundo desfocado
    _, s1, _, trab1 = _render(base, {"trechos": trechos, "modo": "auto"}, "com_vista", {"vistas_gopro": vistas})
    filtro = (trab1 / "filtro.txt").read_text(encoding="utf-8")
    assert "[s0]crop=" in filtro and "gblur=sigma=10" not in filtro
    # pedido explícito de "vídeo inteiro" continua valendo
    _, _, _, trab2 = _render(base, {"trechos": trechos, "modo": "cinema"}, "cinema_pedido", {"vistas_gopro": vistas})
    assert "[s0]crop=" not in (trab2 / "filtro.txt").read_text(encoding="utf-8")


def test_vista_parecida(base):
    V, _, _, _ = base
    a = editor_render._assinatura(V["V1"], 2.0)
    b = editor_render._assinatura(V["V1"], 2.0)
    assert editor_render.parecido(a, b) > 0.95
    assert editor_render.parecido(a, editor_render._assinatura(V["PE"], 2.0)) < 0.99   # formas diferentes


def _video_com_placa(tmp_path, dur=3.0):
    import cv2
    rng = np.random.default_rng(1)
    img = rng.normal(90, 25, (540, 960, 3)).clip(0, 255).astype("uint8")
    img = cv2.GaussianBlur(img, (7, 7), 0)
    cv2.rectangle(img, (300, 250), (700, 450), (40, 40, 50), -1)
    x, y, w, h = 430, 370, 150, 48
    cv2.rectangle(img, (x, y), (x + w, y + h), (235, 235, 235), -1)
    cv2.rectangle(img, (x, y), (x + w, y + 9), (160, 60, 20), -1)
    cv2.putText(img, "BRA2E19", (x + 8, y + 42), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (20, 20, 20), 3)
    png = tmp_path / "placa.png"
    cv2.imwrite(str(png), img)
    arq = tmp_path / "placa.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-loop", "1", "-i", str(png), "-f", "lavfi", "-i",
                    f"sine=f=200:d={dur}", "-t", str(dur), "-r", "30", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(arq)], check=True, capture_output=True)
    return arq


def test_detector_de_placas_no_video(app_isolado, tmp_path):
    arq = _video_com_placa(tmp_path)
    tr = placas.placas_do_trecho(str(arq), 0.0, 3.0)
    assert {t["trilha"] for t in tr} == {0}            # uma placa só (a caixa vem em pedaços que a seguem)
    # 1.6.1: folga de 32% para os lados (a beirada da placa escapava)
    assert all(0.38 < p["x"] < 0.47 and 0.64 < p["y"] < 0.72 and p["w"] < 0.27 and p["n"] >= 2 for p in tr)
    assert placas.placas_do_trecho(str(arq), 0.0, 3.0) == tr        # cache


def test_placas_automaticas_e_ignoradas_no_render(base, tmp_path):
    V, T, cfg, tmp = base
    V["PL"] = str(_video_com_placa(tmp_path))
    T["PL"] = {"duracao": 3.0, "segmentos": [], "palavras": []}
    trechos = [{"video": "PL", "inicio": 0.0, "fim": 3.0}]
    _, _, _, trab = _render(base, {"trechos": trechos, "placas_auto": True}, "placa_auto")
    assert BORRAO.search((trab / "filtro.txt").read_text(encoding="utf-8"))
    p = placas.placas_do_trecho(V["PL"], 0.0, 3.0)[0]
    ign = [{"video": "PL", "x": p["x"], "y": p["y"], "w": p["w"], "h": p["h"]}]
    _, _, _, trab2 = _render(base, {"trechos": trechos, "placas_auto": True, "placas_ignoradas": ign}, "placa_ign")
    assert not BORRAO.search((trab2 / "filtro.txt").read_text(encoding="utf-8"))
    # desligado no corte (o padrão é do canal: ligado no Danilo, desligado nos outros)
    _, _, _, trab3 = _render(base, {"trechos": trechos, "placas_auto": False}, "placa_desligada")
    assert not BORRAO.search((trab3 / "filtro.txt").read_text(encoding="utf-8"))


def test_efeito_pronto_overlay_som_e_animacao(base, monkeypatch, tmp_path):
    som = tmp_path / "ding.wav"
    sobre = tmp_path / "brilho.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=880:d=0.6", str(som)], check=True)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=2", "-pix_fmt",
                    "yuv420p", str(sobre)], check=True)
    arquivos = {"som_ding": str(som), "ov_brilho": str(sobre)}
    monkeypatch.setattr(editor_render, "_local_pronto", lambda i: arquivos.get(i))
    monkeypatch.setattr(editor_render, "_lista_json_prontos", lambda: [
        {"id": "som_ding", "tipo": "som", "aplicar": {"modo": "som"}},
        {"id": "ov_brilho", "tipo": "overlay", "aplicar": {"modo": "screen"}}])
    # A animação (p3) fica DEPOIS do gancho e inteira antes do fim: desde a regra do lugar livre (extras_corte,
    # ajustar_animacao_editor) uma animação do editor nunca entra com o gancho na tela nem é cortada no fim. Antes o
    # teste usava um corte de 6 s com a seta em 3,5-5,0 s: o gancho ainda estava na tela e não sobrava 1,5 s antes do
    # fim, então a regra (certa) tirava a seta e o teste falhava sem bug no render.
    trechos = [{"video": "V1", "inicio": 0.0, "fim": 10.0}]
    eds = [{"id": "p1", "tipo": "pronto", "video": "V1", "inicio": 1.0, "fim": 1.6, "efeito": "som_ding", "nome": "Ding"},
           {"id": "p2", "tipo": "pronto", "video": "V1", "inicio": 2.0, "fim": 3.0, "efeito": "ov_brilho", "nome": "Brilho"},
           {"id": "p3", "tipo": "pronto", "video": "V1", "inicio": 6.0, "fim": 7.5, "efeito": "seta", "nome": "Seta",
            "origem": "animacao"},
           {"id": "p4", "tipo": "pronto", "video": "V1", "inicio": 4.0, "fim": 5.0, "efeito": "sumiu", "nome": "Sumiu"}]
    _, s0, d0, _ = _render(base, {"trechos": trechos}, "pronto_base")
    c, s1, d1, trab = _render(base, {"trechos": trechos, "edicoes": eds}, "pronto")
    feitos = {e["id"] for e in c["efeitos_usados"]["edicoes"]}
    assert {"p1", "p2"} <= feitos and "p4" not in feitos        # arquivo que não existe: só fica de fora
    try:
        from cortes_app import animacoes  # noqa: F401
        assert "p3" in feitos
    except ImportError:
        pass
    assert abs(d1 - d0) < 0.15
    assert "blend=all_mode=screen" in (trab / "filtro.txt").read_text(encoding="utf-8")
    assert "adelay=1000|1000" in (trab / "filtro_editor.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------- crítico da 1.6 (P2)
def _clique(p, bpm=120, dur=40.0):
    per = 60.0 / bpm
    expr = f"sin(2*PI*1500*t)*exp(-60*mod(t,{per}))"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc=exprs='{expr}':s=44100:d={dur}",
                    str(p)], check=True, timeout=120)
    return p


def _intervalo_cliques(arq, t0, t1) -> float:
    """Mediana do intervalo entre os cliques de 1,5 kHz da música em [t0, t1] do vídeo final."""
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t0:.2f}", "-t", f"{t1 - t0:.2f}", "-i", str(arq), "-vn",
                        "-af", "highpass=f=1200,lowpass=f=1800,aformat=channel_layouts=mono", "-ar", "8000",
                        "-f", "s16le", "-"], capture_output=True, check=True)
    x = np.abs(np.frombuffer(r.stdout, np.int16).astype(np.float32))
    jan = 80                                     # 10 ms
    env = x[: len(x) // jan * jan].reshape(-1, jan).max(axis=1)
    limiar = env.max() * 0.5
    picos = [i for i in range(1, len(env)) if env[i] >= limiar and env[i - 1] < limiar]
    return float(np.median(np.diff(picos))) * 0.01 if len(picos) > 2 else 0.0


def test_velocidade_e_replay_nao_mexem_na_musica_nem_no_ritmo(base, tmp_path):
    V, T, cfg, tmp = base
    T["V1"] = {"duracao": 10.0, "segmentos": [], "palavras": [w for w in T["V1"]["palavras"] if w[0] < 1.5]}
    mus = _clique(tmp_path / "batida.wav")
    extra = {"musica_cortes": True, "musica_arquivo": str(mus), "musica_pasta": "", "musica_ritmo": True}
    eds = [{"id": "v", "tipo": "velocidade", "video": "V1", "inicio": 2.0, "fim": 6.0, "velocidade": 0.5},
           {"id": "r", "tipo": "replay", "video": "V1", "inicio": 7.0, "fim": 8.0, "velocidade": 0.6}]
    c, s1, d1, _ = _render(base, {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 9.0}], "edicoes": eds},
                           "musica_tempo", extra)
    eu = c["efeitos_usados"]
    assert eu["ritmo"] is False and eu["musica"] == "batida.wav"
    assert any("Cortar no ritmo" in a for a in c["relatorio_render"]["avisos"])
    # 4 s a 0,5x = 8 s (2 a 10 s no vídeo final): a música continua a 120 BPM (um clique a cada 0,5 s), nem lenta
    assert abs(_intervalo_cliques(s1, 3.0, 9.0) - 0.5) < 0.06
    # o replay (depois do 8 s de origem) também não repete a música
    assert abs(_intervalo_cliques(s1, d1 - 3.0, d1 - 0.3) - 0.5) < 0.06
    # tempos levados para o vídeo novo: o replay começa depois do trecho lento
    t_rep = next(e["t"] for e in eu["edicoes"] if e["tipo"] == "replay")
    assert t_rep > 10.5, eu["edicoes"]
    assert abs(_dur(s1) - d1) < 0.4


def test_capitulos_no_tempo_novo(base):
    trechos = [{"video": "V1", "inicio": 0.0, "fim": 4.0}, {"video": "V2", "inicio": 0.5, "fim": 4.5}]
    eds = [{"id": "v", "tipo": "velocidade", "video": "V1", "inicio": 0.5, "fim": 3.5, "velocidade": 0.5}]
    c0, _, _, _ = _render(base, {"trechos": trechos}, "cap_base")
    c, _, _, _ = _render(base, {"trechos": trechos, "edicoes": eds}, "cap_lento")
    # o 2º trecho começa uns 3 s depois (3 s a 0,5x)
    assert c["inicios_trechos"][1] - c0["inicios_trechos"][1] > 2.5, (c0["inicios_trechos"], c["inicios_trechos"])


def test_pack_importado_usa_o_modo_detectado_e_jpg(base, monkeypatch, tmp_path):
    verde = tmp_path / "verde.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x00FF00:s=320x180:r=30:d=2",
                    "-vf", "drawbox=x=100:y=50:w=80:h=60:color=red:t=fill", "-pix_fmt", "yuv420p", str(verde)],
                   check=True)
    foto = tmp_path / "carimbo.jpg"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=200x120", "-frames:v", "1",
                    str(foto)], check=True)
    arquivos = {"pack_verde": str(verde), "pack_foto": str(foto)}
    monkeypatch.setattr(editor_render, "_local_pronto", lambda i: arquivos.get(i))
    from cortes_app import efeitos_prontos
    metas = {"pack_verde": {"modo": "colorkey", "fundo": "verde", "categoria": "elementos"},
             "pack_foto": {"modo": "cartao", "fundo": "n.a.", "categoria": "elementos"}}
    monkeypatch.setattr(efeitos_prontos, "um", lambda eid: metas.get(eid))
    eds = [{"id": "g", "tipo": "pronto", "video": "V1", "inicio": 1.0, "fim": 2.0, "efeito": "pack_verde", "nome": "Verde"},
           {"id": "f", "tipo": "pronto", "video": "V1", "inicio": 3.0, "fim": 4.0, "efeito": "pack_foto", "nome": "Foto"}]
    c, _, _, trab = _render(base, {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}], "edicoes": eds}, "pack")
    filtro = (trab / "filtro.txt").read_text(encoding="utf-8")
    assert "colorkey=0x00FF00" in filtro and "blend=all_mode=screen" not in filtro
    assert "overlay=(W-w)/2" in filtro                           # o JPG entrou como imagem (cartão no meio)
    assert {"g", "f"} <= {e["id"] for e in c["efeitos_usados"]["edicoes"]}


def test_avisos_do_editor_chegam_ao_relatorio(base):
    eds = [{"id": "a", "tipo": "pronto", "video": "V1", "inicio": 1.0, "fim": 2.0, "efeito": "nao_baixado", "nome": "Brilho"},
           {"id": "b", "tipo": "pronto", "video": "V1", "inicio": 2.0, "fim": 4.0, "efeito": "contador_rs",
            "nome": "R$ subindo", "origem": "animacao"}]
    c, _, _, _ = _render(base, {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}], "edicoes": eds}, "avisos")
    avisos = " | ".join(c["relatorio_render"]["avisos"])
    assert "“Brilho” ficou de fora" in avisos and "não está baixado" in avisos
    try:
        from cortes_app import animacoes  # noqa: F401
        assert "R$ subindo" in avisos and "valor" in avisos
    except ImportError:
        pass


def test_quadro_de_fora_do_trecho_tambem_borrado(base, tmp_path):
    """Trecho preto com fala usa uma imagem boa de FORA dele: essa imagem também leva o borrão (placa congelada)."""
    V, T, cfg, tmp = base
    arq = tmp_path / "liga_e_apaga.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=3", "-f", "lavfi",
                    "-i", "color=c=black:s=640x360:r=30:d=4", "-f", "lavfi", "-i", "sine=f=220:d=7",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(arq)], check=True)
    V["PR"] = str(arq)
    T["PR"] = {"duracao": 7.0, "segmentos": [], "palavras": [[3.4 + 0.4 * k, 3.7 + 0.4 * k, f"fala{k}", 0.9]
                                                             for k in range(8)]}
    caixa = {"id": "d", "video": "PR", "x": 0.3, "y": 0.3, "w": 0.3, "h": 0.2, "motivo": "placa"}
    _, _, _, trab = _render(base, {"trechos": [{"video": "PR", "inicio": 3.3, "fim": 6.6}], "desfoques": [caixa]},
                            "preto_borrado")
    filtro = (trab / "filtro.txt").read_text(encoding="utf-8")
    if "trim=end_frame=1" not in filtro:
        pytest.skip("este render não usou o quadro de fora do trecho")
    assert "trim=end_frame=1,split=2[bz" in filtro


def test_rec_no_corte_todo_e_bipe_no_corte_a_mao(base):
    V, T, cfg, tmp = base
    T["V1"] = {"duracao": 10.0, "segmentos": [], "palavras": [[1.0 + 0.5 * k, 1.4 + 0.5 * k, "palavra", 0.9]
                                                              for k in range(12)]}
    T["V1"]["palavras"][4][2] = "porra"
    eds = [{"id": "rec", "tipo": "pronto", "video": "V1", "inicio": 0.0, "fim": 1.0, "efeito": "moldura_rec",
            "nome": "REC", "origem": "animacao", "inteiro": True}]
    c, s1, d1, _ = _render(base, {"trechos": [{"video": "V1", "inicio": 0.0, "fim": 9.0}], "edicoes": eds,
                                  "manual": True, "sugerido_por": "manual"}, "rec_bipe", {"bipe_palavrao": True})
    try:
        from cortes_app import animacoes  # noqa: F401
        rec = next(e for e in c["efeitos_usados"]["edicoes"] if e.get("id") == "rec")
        assert rec["t"] == 0.0 and rec["dur"] >= d1 - 0.5          # do 1º ao último quadro
    except ImportError:
        pass
    assert any(x["motivo"] == "palavrao" for x in c["ocultar"])
    assert c["efeitos_usados"]["ocultos"], "o palavrão do corte à mão leva bipe"


def test_placa_com_a_camera_mexendo_borrada_em_todo_quadro(app_isolado, tmp_path):
    """Câmera passando pela placa (panorâmica): a caixa acompanha e cobre a placa em todos os instantes em que ela
    aparece (regra da dona: placa de verdade sempre borrada)."""
    import cv2
    rng = np.random.default_rng(1)
    img = cv2.GaussianBlur(rng.normal(90, 25, (540, 1600, 3)).clip(0, 255).astype("uint8"), (7, 7), 0)
    cv2.rectangle(img, (650, 250), (1050, 450), (40, 40, 50), -1)
    x, y, w, h = 780, 370, 150, 48
    cv2.rectangle(img, (x, y), (x + w, y + h), (235, 235, 235), -1)
    cv2.putText(img, "UQD2F35", (x + 6, y + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (20, 20, 20), 3)
    png = tmp_path / "rua.png"
    cv2.imwrite(str(png), img)
    arq = tmp_path / "pan.mp4"
    # 960 de janela andando 640 px em 4 s: a placa entra pela direita e sai pela esquerda
    subprocess.run([FFMPEG, "-v", "error", "-y", "-loop", "1", "-i", str(png), "-t", "4", "-r", "30", "-vf",
                    "crop=960:540:'min(640,t*160)':0", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt",
                    "yuv420p", str(arq)], check=True, capture_output=True)
    tr = placas.placas_do_trecho(str(arq), 0.0, 4.0)
    assert tr
    for k in range(40):
        t = k / 10
        px = x - min(640, t * 160)                    # a placa no quadro de 960
        if px < 0 or px + w > 960:
            continue                                  # meio fora: não dá para ler
        cx, cy = (px + w / 2) / 960, (y + h / 2) / 540
        assert any(a["inicio"] <= t <= a["fim"] and a["x"] <= cx <= a["x"] + a["w"] and a["y"] <= cy <= a["y"] + a["h"]
                   for a in tr), (t, cx, cy)
