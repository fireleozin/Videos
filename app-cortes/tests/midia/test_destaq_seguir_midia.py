"""base.seguir_area com vídeo de verdade (gerado aqui, alvo conhecido quadro a quadro) e o borrão que anda no vídeo pronto.
A prova completa (centenas de vídeos, com foto de rosto) usa o mesmo gerador, tests/destaq_alvos.py, fora do repositório."""
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import destaq_alvos as D  # noqa: E402
from cortes_app import config, midia, renderizar  # noqa: E402
from cortes_app.destaq import base as B, janela as J, tempo as T  # noqa: E402

cv2 = pytest.importorskip("cv2")
pytestmark = pytest.mark.midia


@pytest.fixture(scope="module")
def pasta(tmp_path_factory):
    p = tmp_path_factory.mktemp("seguir") / "vídeos de ação"
    p.mkdir()
    return p


@pytest.fixture(scope="module")
def cena(pasta):
    feitas = {}

    def fazer(tipo, situacao, semente=3, dur=5.0):
        k = (tipo, situacao, semente, dur)
        if k not in feitas:
            arq = pasta / f"{tipo} {situacao} {semente}.mp4"
            feitas[k] = (str(arq), D.gerar(arq, tipo, situacao, semente, dur))
        return feitas[k]
    return fazer


def seguir(arq, v, **k):
    return B.seguir_area(arq, "V1", v["s"], v["area"], 0.0, v["dur"], {}, **k)


@pytest.mark.parametrize("tipo,situacao", [("placa", "tudo"), ("placa", "oclusao"), ("placa", "rapido"), ("rosto", "tudo"), ("rosto", "vira")])
def test_acompanha_o_alvo_do_comeco_ao_fim(app_isolado, cena, tipo, situacao):
    arq, v = cena(tipo, situacao)
    r = seguir(arq, v)
    m = D.medir(v, r)
    assert m["coberto"] >= 0.99 and m["pulou_s"] == 0 and m["falso_s"] <= 0.15 and m["seguiu"] > 0.95 and not r["perdeu"], (m, r)
    assert r["perdeu_em"] == [] and [p[0] for p in r["trilha"]] == sorted(p[0] for p in r["trilha"])
    assert all(0 <= p[1] and 0 <= p[2] and p[1] + p[3] <= 1.0001 and p[2] + p[4] <= 1.0001 for p in r["trilha"])


@pytest.mark.parametrize("tipo,situacao", [("placa", "substitui"), ("placa", "troca"), ("rosto", "substitui"), ("rosto", "troca"), ("rosto", "costas")])
def test_nunca_continua_em_cima_de_outra_coisa(app_isolado, cena, tipo, situacao):
    """Some atrás de um caminhão e aparece outro parecido no lugar; a câmera troca e há outro ali; o rosto vira de costas."""
    arq, v = cena(tipo, situacao)
    r = seguir(arq, v)
    m = D.medir(v, r)
    assert m["coberto"] >= 0.99 and m["pulou_s"] == 0 and m["falso_s"] <= (0.8 if situacao == "costas" else 0.1), (m, r)
    assert r["perdeu"] or situacao == "troca"
    assert r["inicio"] < 0.1 and r["fim"] > v["dur"] - 0.1 or r["paradas"]          # ou coberto, ou avisado: nunca calado


@pytest.mark.parametrize("tipo", ["placa", "rosto"])
def test_sai_da_imagem_e_volta(app_isolado, pasta, tipo):
    """Fora uns 2 s: ao voltar, continua borrado desde a beirada. Se quem volta é outro parecido, para e avisa onde."""
    arq = pasta / f"{tipo} volta.mp4"
    v = D.gerar(arq, tipo, "volta", 302, 7.0, s=1.5)
    r = seguir(str(arq), v)
    m = D.medir(v, r)
    assert m["coberto"] >= 0.99 and m["seguiu"] > 0.98 and r["paradas"] == [] and not r["perdeu"], (m, r)
    fora = [t for t in range(len(v["quadros"])) if v["quadros"][t]["visto"] == 0]
    assert fora and all((c := D.caixa_em(r["trilha"], k / D.FPS))[2] - c[0] < 0.5 for k in fora)       # não borra a tela toda esperando
    arq = pasta / f"{tipo} outro.mp4"
    v = D.gerar(arq, tipo, "nao_volta", 303, 7.0, s=1.5)
    r = seguir(str(arq), v)
    assert D.medir(v, r)["falso_s"] <= 0.1 and r["paradas"] == [{"s": r["fim"], "motivo": "saiu"}] and r["saiu_em"] == [r["fim"]]
    assert not r["perdeu"] and r["perdeu_em"] == []


def test_so_dentro_do_pedido(app_isolado, cena):
    arq, v = cena("placa", "tudo")
    r = B.seguir_area(arq, "V1", 2.0, v["area"], 1.5, 2.6, {})
    assert 1.5 - 0.04 <= r["inicio"] <= 1.54 and 2.55 <= r["fim"] <= 2.64
    assert r["trilha"][0][0] >= 1.46 and r["trilha"][-1][0] <= 2.64


def test_area_lisa_fica_parada_e_avisa(app_isolado, pasta):
    arq = pasta / "liso.mp4"
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=640x360:r=30:d=4", "-pix_fmt", "yuv420p", str(arq)],
                   check=True)
    r = B.seguir_area(str(arq), "V1", 2.0, {"x": 0.4, "y": 0.4, "w": 0.2, "h": 0.2}, 0.0, 4.0, {})
    assert r["perdeu"] and r["trilha"] == [] and r["perdeu_em"] == [2.0] and (r["inicio"], r["fim"]) == (2.0, 4.0)


def test_cancelar_em_ate_dois_segundos(app_isolado, cena):
    arq, v = cena("placa", "tudo")
    for espera in (0.0, 0.7):
        pare = threading.Event()
        t = threading.Timer(espera, pare.set)
        t.start()
        ini = time.monotonic()
        with pytest.raises(B.Cancelado):
            for _ in range(20):
                seguir(arq, v, cancelar=pare)
        assert time.monotonic() - ini < espera + 2.0


@pytest.mark.parametrize("extra", [["-c:v", "libx264", "-pix_fmt", "yuv420p"], [
    "-c:v", "libx265", "-x265-params", "log-level=error", "-pix_fmt", "yuv420p10le", "-color_trc", "arib-std-b67", "-color_primaries", "bt2020",
    "-colorspace", "bt2020nc"]], ids=["1080p", "hdr"])
def test_le_a_copia_leve_uma_vez(app_isolado, cena, pasta, extra, monkeypatch):
    from cortes_app import copia_leve
    arq, v = cena("placa", "balanco", 3, 9.0)
    grande = pasta / f"grande {len(extra)}.mp4"
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-i", arq, "-vf", "scale=1920:1080", "-preset", "ultrafast", *extra, str(grande)], check=True)
    feitas, real = [], copia_leve.criar
    monkeypatch.setattr(copia_leve, "criar", lambda *a, **k: feitas.append(a) or real(*a, **k))
    r = seguir(str(grande), v)
    m = D.medir(v, r)
    assert len(feitas) == 1 and len(list(copia_leve.pasta().glob("*.mp4"))) == 1
    assert m["coberto"] >= 0.99 and m["seguiu"] > 0.95 and not r["perdeu"], (m, r)


# ---------------------------------------------------------------- o vídeo pronto
def nitidez(q, quad):
    """Quanto desenho fino sobra na placa (as letras): ~0 = ilegível."""
    k = q.shape[1] / D.W
    M = cv2.getPerspectiveTransform((quad * k).astype(np.float32), np.float32([[0, 0], [160, 0], [160, 52], [0, 52]]))
    p = cv2.cvtColor(cv2.warpPerspective(q, M, (160, 52), flags=cv2.INTER_LINEAR), cv2.COLOR_BGR2GRAY).astype(np.float32)[12:]
    return float((p - cv2.GaussianBlur(p, (0, 0), 5)).std())


def quadros(arq, w=640, h=360):
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-vf", f"scale={w}:{h}:flags=area,format=bgr24", "-fps_mode",
                          "passthrough", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(cru, np.uint8).reshape(-1, h, w, 3)


def test_placa_marcada_a_mao_borrada_em_todos_os_quadros(app_isolado, cena, tmp_path):
    """Pedaço cortado, copiado e acelerado; no vídeo final e na janela."""
    arq, v = cena("placa", "tudo")
    r = seguir(arq, v)
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False})
    a = v["area"]
    corte = {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "horizontal", "legendas": False,
             "tirar_pausas": False, "riscos": [], "trechos": [{"id": "t1", "video": "V1", "inicio": 0.0, "fim": 3.2}, {
                 "id": "t9", "video": "V1", "inicio": 1.4, "fim": 2.6}, {"id": "t2", "video": "V1", "inicio": 3.2, "fim": 5.0}],
             "edicoes": [{"id": "i1", "tipo": "velocidade", "video": "V1", "inicio": 3.4, "fim": 4.8, "velocidade": 2, "ligado": True}]}
    com = dict(corte, desfoques=[{"id": "d1", "video": "V1", "motivo": "placa", "s": v["s"], "segue": True, "estado": "pronto", **a,
                                  **{k: r[k] for k in ("trilha", "inicio", "fim")}}])
    relogio = T.montar_tempo(corte, {"V1": []}, {"V1": {"dur": midia.info(arq).duracao}}, 30)

    def olhar(video, t0=0.0):
        out = []
        for k, q in enumerate(quadros(video)):
            o = T.para_origem(relogio, t0 + k / 30 + 1e-4)["s"] * 30
            out.append(max(nitidez(q, v["quadros"][min(max(int(o) + d, 0), 149)]["alvo"]) for d in (0, 1)))
        return np.array(out)

    def render(c, nome):
        renderizar.renderizar_corte(c, {"V1": arq}, {"V1": {"palavras": [], "segmentos": []}}, dict(cfg), tmp_path / nome,
                                    tmp_path / f"{nome}.mp4", previa=True)
        return olhar(tmp_path / f"{nome}.mp4")
    sem, borrado = render(dict(corte), "sem"), render(com, "com")
    assert len(sem) == len(borrado) == round(relogio["total_final"] * 30)
    assert np.percentile(sem, 5) > 25, "a placa do vídeo de teste não está legível"
    assert (borrado < 0.35 * sem).all() and borrado.max() < 12, (borrado.max(), int(np.argmax(borrado / sem)), sem.min())
    J.renderizar_janela(com, {"V1": arq}, {"V1": []}, cfg, 2.5, 5.0, None, tmp_path / "janela.mp4")
    jan = olhar(tmp_path / "janela.mp4", 2.5)
    assert len(jan) == 75 and jan.max() < 12, jan
