""""Ver este momento" (destaq/janela.py) contra o vídeo final, quadro a quadro, no FFmpeg que estiver no PATH."""
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import ensaio_seco as seco  # noqa: E402
from cortes_app import config, midia, renderizar  # noqa: E402
from cortes_app.destaq import acervo, base as B, janela as J, legenda_projeto as LP, tempo as T  # noqa: E402


def ff(*a):
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)


@pytest.fixture(scope="module")
def cena(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("janela") / "é de ação"
    pasta.mkdir()
    # fundo que anda devagar + 10 barras com o número do quadro, no alto; tom de 300 Hz que muda a cada 2 s
    ff("-f", "lavfi", "-i", "gradients=s=640x360:r=30:d=20:speed=0.01:c0=0x204060:c1=0xc08040:seed=3", "-f", "lavfi", "-i",
       "aevalsrc='0.2*sin(2*PI*(300+40*floor(t/2))*t)':s=48000:d=20", "-vf",
       "geq=lum='if(lt(Y,36),if(mod(floor(N/pow(2,floor(X/64))),2),200,40),lum(X,Y))':cb='if(lt(Y,36),128,cb(X,Y))':cr='if(lt(Y,36),128,cr(X,Y))'",
       "-c:v", "libx264", "-preset", "ultrafast", "-crf", "8", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", pasta / "cena.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=3", "-f", "lavfi", "-i", "sine=f=1500:d=3", "-c:v", "libx264", "-pix_fmt",
       "yuv420p", "-c:a", "aac", pasta / "meme.mp4")
    return pasta


def e(i, t, a, b, **k):
    return dict(id=i, tipo=t, video="V1", inicio=a, fim=b, ligado=True, **k)


def projeto(formato):
    return {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": formato, "modo": "cinema",
            "tirar_pausas": False, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 7.5}, {"id": "t2", "video": "V1", "inicio": 8, "fim": 19}],
            "riscos": [{"id": "r1", "video": "V1", "inicio": 3.0, "fim": 3.8, "texto": "caraca", "ligado": True}],
            "pausas_regra": {"jeito": "acelerar", "velocidade": 3.0, "minimo_s": 0.7, "excecoes": []}, "edicoes": [
                e("z", "zoom", 1, 4.5, fica=True, intensidade="media"), e("v", "velocidade", 9, 11, velocidade=2),
                e("p", "congelar", 11.5, 12.5, acrescenta=True), e("r", "replay", 12, 13, velocidade=0.5), e("a", "raiva", 13.6, 14.6),
                e("m", "midia", 9.5, 12.5, origem="meme", ref="x", midia="video", nome="meme", pos={"modo": "auto"}, volume_db=0),
                e("t", "texto", 1, 4, texto="Olha isso", estilo="contorno", pos={"modo": "alta"}), e("c", "continua", 19, 21)]}


def quadros(arq):
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-vf", "scale=270:270,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(cru, np.uint8).reshape(-1, 270, 270).astype(np.int16)


def som(arq, t0, d):
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-af", f"atrim=start={t0}:end={t0 + d}", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(cru, np.float32)


@pytest.fixture
def pronto(app_isolado, cena, tmp_path, monkeypatch):
    monkeypatch.setattr(acervo, "caminho", lambda o, r, projeto=None: cena / "meme.mp4")
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": True, "bipe_palavrao": True, "limpar_audio": False})
    video = str(cena / "cena.mp4")

    def fazer(formato, com_base=True):
        corte = projeto(formato)
        dur = midia.info(video).duracao
        if com_base:
            corte["base"] = {"V1": B.analisar_video(video, "V1", corte, cfg)}
            partes = []
            for k, (de, ate) in enumerate(((0, 10), (10, dur))):
                r = B.fazer_pedaco(video, "V1", de, ate, corte, cfg, tmp_path / f"base{k}.mp4")
                partes.append({"de": r["de"], "ate": r["ate"], "arquivo": r["arquivo"]})
            B.fazer_som(video, "V1", corte, cfg, tmp_path / "som.m4a", falas={"V1": seco.PALAVRAS})
            corte["base"]["V1"].update(partes=partes, som=str(tmp_path / "som.m4a"))
        ass = LP.ass_do_projeto(corte, {"V1": seco.PALAVRAS}, {"V1": {"dur": dur, "w": 640, "h": 360}}, cfg, tmp_path / "p.ass")["ass"]
        relogio = T.montar_tempo(corte, {"V1": seco.PALAVRAS}, {"V1": {"dur": dur}}, 30)
        return corte, cfg, {"V1": video}, ass, relogio
    return fazer


@pytest.mark.parametrize("formato", ["horizontal", "vertical"])
def test_janela_igual_ao_final(pronto, tmp_path, formato):
    corte, cfg, videos, ass, relogio = pronto(formato)
    final = tmp_path / "final.mp4"
    renderizar.renderizar_corte(dict(corte), videos, {"V1": {"palavras": seco.PALAVRAS, "segmentos": []}}, cfg, tmp_path / "trab", final,
                                previa=True)
    todos = quadros(final)
    assert len(todos) == round(relogio["total_final"] * 30)
    total, erros = relogio["total_final"], []
    for t0, d in ((1.0, 3.0), (5.3, 4.0), (8.7, 4.0), (total - 2.5, 2.5)):
        saida = J.renderizar_janela(corte, videos, {"V1": seco.PALAVRAS}, cfg, t0, t0 + d, ass, tmp_path / f"j{t0:.1f}.mp4")
        a, b = quadros(saida), todos[round(t0 * 30):round((t0 + d) * 30)]
        assert len(a) == len(b)
        dif = np.abs(a - b).mean(axis=(1, 2))
        ruins = [(round(t0 + k / 30, 2), round(float(x), 1)) for k, x in enumerate(dif) if x > 4.0]
        erros += ruins if len(ruins) > 2 else []
        x, y = som(saida, 0, d), som(final, round(t0 * 30) / 30, d)
        m = min(len(x), len(y)) // 1600
        nx, ny = (20 * np.log10(np.sqrt((v[: m * 1600].reshape(m, 1600) ** 2).mean(axis=1)) + 1e-4) for v in (x, y))
        fora = np.abs((nx - np.median(nx)) - (ny - np.median(ny))) > 6
        assert fora.mean() < 0.15, (t0, nx.round(), ny.round())
    assert not erros, erros
    assert not list(tmp_path.glob(".janela_*")) and not list(tmp_path.glob("*.parcial*"))


def test_sem_base_faz_na_hora_e_cancela(pronto, tmp_path):
    corte, cfg, videos, _, _ = pronto("horizontal", com_base=False)
    saida = J.renderizar_janela(corte, videos, {"V1": seco.PALAVRAS}, cfg, 1.0, 3.0, None, tmp_path / "j.mp4")
    assert len(quadros(saida)) == 60
    t = time.monotonic()
    with pytest.raises(B.Cancelado):
        J.renderizar_janela(corte, videos, {"V1": seco.PALAVRAS}, cfg, 1.0, 8.0, None, tmp_path / "k.mp4",
                            cancelar=lambda: time.monotonic() - t > 1.0)
    assert time.monotonic() - t < 5 and not (tmp_path / "k.mp4").exists() and not list(tmp_path.glob(".janela_*"))


def test_protecao_e_limites(pronto, tmp_path):
    corte, cfg, videos, ass, _ = pronto("horizontal", com_base=False)
    with pytest.raises(RuntimeError, match="ouvindo"):          # fala ainda não ouvida: não sai sem bipe
        J.renderizar_janela(corte, videos, {}, cfg, 1.0, 3.0, ass, tmp_path / "j.mp4")
    with pytest.raises(ValueError):
        J.renderizar_janela(corte, videos, {"V1": seco.PALAVRAS}, cfg, 500, 510, ass, tmp_path / "j.mp4")
    fala = [list(w) for w in seco.PALAVRAS]
    fala[2][2] = "caralho"                                       # 1,3 a 1,75 s
    saida = J.renderizar_janela(dict(corte, edicoes=[]), videos, {"V1": fala}, cfg, 1.0, 3.0, None, tmp_path / "b.mp4")
    x = som(saida, 0, 2.0)

    def tom(a, b, f):
        t = x[int(a * 16000):int(b * 16000)]
        return 2 * abs(np.mean(t * np.exp(-2j * np.pi * f * np.arange(len(t)) / 16000)))
    assert tom(0.35, 0.65, 1000) > 0.07 and tom(0.35, 0.65, 300) < 0.01 and tom(1.1, 1.8, 1000) < 0.005


def test_base_feita_com_a_chave_desligada_nao_serve(pronto, tmp_path):
    corte, cfg, videos, _, _ = pronto("horizontal")
    v, b = videos["V1"], corte["base"]["V1"]
    sem = dict(cfg, desfocar_placas=False, bipe_palavrao=False)
    p = b["partes"][0]
    assert B.pedaco_valido(v, "V1", p["de"], p["ate"], corte, cfg, p["arquivo"])
    assert not B.pedaco_valido(v, "V1", p["de"], p["ate"], corte, sem, p["arquivo"])
    assert B.assinatura("V1", 0, 10, corte, cfg) != B.assinatura("V1", 0, 10, corte, sem)
    assert B.assinatura_som("V1", corte, cfg) != B.assinatura_som("V1", corte, sem)
    assert B.achar_placas(v, "V1", 0, 5, sem) == [] and B.base_completa(dict(corte, base={}), v, "V1", sem, 20.0)
    assert B.som_valido(v, "V1", corte, cfg, b["som"], {"V1": seco.PALAVRAS})
    sujo = [list(w) for w in seco.PALAVRAS]
    sujo[2][2] = "caralho"
    assert not B.som_valido(v, "V1", corte, cfg, b["som"], {"V1": sujo})


def test_narracao_nao_estica_com_a_cena(pronto, tmp_path, cena, monkeypatch):
    """Cena a 2x com narração por cima: a duração e o tom da gravação são os mesmos no vídeo final e na janela."""
    voz = tmp_path / "voz.wav"
    ff("-f", "lavfi", "-i", "sine=f=700:r=48000:d=3", voz)
    monkeypatch.setattr(acervo, "caminho", lambda o, r, projeto=None: voz)
    corte, cfg, videos, _, _ = pronto("horizontal", com_base=False)
    corte.update(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 12}], riscos=[], pausas_regra=None, edicoes=[
        e("v", "velocidade", 0, 10, velocidade=2),
        e("n", "midia", 0, 3, origem="arquivo", ref="voz.wav", midia="som", nome="Narração", papel="narracao", linha=2.0, comeco=0.0,
          dur=3.0, volume_db=0)])
    final = tmp_path / "f.mp4"
    renderizar.renderizar_corte(dict(corte), videos, {v: {"palavras": [], "segmentos": []} for v in ("V1", "n")}, cfg, tmp_path / "trab", final, previa=True)
    janela = J.renderizar_janela(corte, videos, {"V1": [], "n": []}, cfg, 0.0, 6.0, None, tmp_path / "j.mp4")

    def toca(arq, f):
        x = som(arq, 0, 6.0)
        x = x[: len(x) // 800 * 800].reshape(-1, 800)              # blocos de 50 ms
        return 2 * np.abs((x * np.exp(-2j * np.pi * f * np.arange(800) / 16000)).mean(axis=1))
    for arq in (final, janela):
        t = np.nonzero(toca(arq, 700) > 0.05)[0] * 0.05            # linha 2,0 a 2x = 1,0 s no final; 3 s de gravação
        assert t[0] == pytest.approx(1.0, abs=0.1) and t[-1] == pytest.approx(3.95, abs=0.1), (arq.name, t[0], t[-1])
        assert toca(arq, 1400).max() < 0.03                          # (350 Hz é a cena: o tom dela passa por 340)
