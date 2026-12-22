"""Base leve do Destaq Cut (destaq/base.py) com vídeo de verdade, gerado aqui.

O vídeo sintético (1920x1080, 24 s) tem: o número do quadro em barras no alto; uma régua de cinza embaixo (o tom diz em que x
do original aquela coluna está, então dá para ler o recorte em qualquer quadro pronto); um quadrado verde que faz o papel do
rosto (o detector é trocado por um que acha verde); e a placa "ABC1D23" sob uma barra magenta. Os pedaços aqui têm 10 s."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from conftest import FFMPEG
from cortes_app import config, copia_leve, editor_render, midia, placas, renderizar, rostos
from cortes_app.destaq import base as B, tempo as T

cv2 = pytest.importorskip("cv2")
pytestmark = pytest.mark.midia

W, H, FPS, DUR = 1920, 1080, 30, 24.0
PW, PH, GAP = 330, 108, 60
TROCA = 13.0                                   # troca de câmera
REGUA = (700, 800)
PALAVRAS = [[1.0, 1.4, "hoje", 0.9], [1.5, 2.0, "caralho", 0.9], [9.8, 10.3, "porra", 0.9], [15.0, 15.4, "mano", 0.9]]


def rosto_x(t):
    """Centro do "rosto" (fração): anda, troca de lado na troca de câmera e some de 19 a 22 s."""
    if t >= TROCA:
        return None if 19.0 <= t < 22.0 else 0.72
    return 0.30 + 0.12 * np.sin(t * 0.7)


def placa_x(t):
    """A placa está na tela desde o quadro 0 e atravessa a divisa dos 10 s; some aos 17 s."""
    return int(500 + 28 * t) if t < 17.0 else None


def _fundo(semente):
    rng = np.random.default_rng(semente)
    f = cv2.GaussianBlur(rng.normal(110, 40, (H // 4, W // 4, 3)).clip(0, 255).astype("uint8"), (5, 5), 0)
    return cv2.resize(f, (W, H), interpolation=cv2.INTER_CUBIC)


def gerar(destino, dur=DUR):
    fundos = [_fundo(5), cv2.convertScaleAbs(_fundo(9), alpha=0.5)]
    regua = np.linspace(30, 220, W).astype("uint8")[None, :, None]
    p = subprocess.Popen([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-f", "lavfi", "-i", f"sine=f=220:r=48000:d={dur}", "-c:v", "libx264", "-preset", "ultrafast",
                          "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(destino)], stdin=subprocess.PIPE)
    for i in range(int(FPS * dur)):
        t = i / FPS
        img = fundos[t >= TROCA].copy()
        for k in range(10):
            img[0:40, k * 192:(k + 1) * 192] = 220 if i >> k & 1 else 35
        img[REGUA[0]:REGUA[1]] = regua
        x = rosto_x(t)
        if x is not None:
            cv2.rectangle(img, (int(x * W) - 110, 300), (int(x * W) + 110, 520), (0, 230, 0), -1)
        x = placa_x(t)
        if x is not None:
            y = 900
            cv2.rectangle(img, (x - 60, y - GAP + 6), (x + PW + 60, H), (120, 120, 140), -1)
            cv2.rectangle(img, (x, y), (x + PW, y + PH), (235, 235, 235), -1)
            cv2.putText(img, "ABC1D23", (x + 12, y + 84), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (20, 20, 20), 6, cv2.LINE_AA)
            cv2.rectangle(img, (x, y - GAP - 10), (x + PW, y - GAP), (255, 0, 255), -1)
        p.stdin.write(img.tobytes())
    p.stdin.close()
    assert p.wait(timeout=300) == 0
    return str(destino)


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("base") / "vídeos de ação"      # acento e espaço
    pasta.mkdir()
    return gerar(pasta / "GH01 é.mp4")


def acha_verde(img):
    b, g, r = (img[..., k].astype(int) for k in range(3))
    m = ((g > 150) & (r < 90) & (b < 90)).astype("uint8")
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    return [tuple(int(v) for v in s[:4]) for s in st[1:] if s[4] > 0.4 * s[2] * s[3] and s[2] > 20]


@pytest.fixture
def pronto(app_isolado, monkeypatch):
    monkeypatch.setattr(rostos, "_detectar", acha_verde)
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    monkeypatch.setattr(B, "PEDACO_S", 10.0)
    monkeypatch.setattr(B, "RESTO_MIN", 3.0)
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": True, "bipe_palavrao": True})
    return cfg


def corte(**k):
    return {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "vertical", "legendas": False,
            "tirar_pausas": False, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": DUR}], "edicoes": [], "riscos": [], **k}


def quadros(arq, w=None, h=None):
    inf = midia.info(str(arq))
    w, h = w or inf.largura, h or inf.altura
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(arq), "-vf", f"scale={w}:{h}:flags=area,format=bgr24", "-fps_mode", "passthrough",
                        "-f", "rawvideo", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w, 3)


def numero(q):
    """O número do quadro do original (só em 16:9)."""
    h, w = q.shape[:2]
    f = q[int(h * 0.01):int(h * 0.03)].mean(axis=(0, 2))
    return sum(int(f[int(w * (k + 0.3) / 10):int(w * (k + 0.7) / 10)].mean() > 125) << k for k in range(10))


def recorte(q):
    """(x esquerdo, x direito) do original que aparecem no quadro 9:16, pela régua."""
    h, w = q.shape[:2]
    achou = []
    for y in range(int(h * 0.5), int(h * 0.85), 4):
        f = q[y:y + 3].mean(axis=(0, 2))
        inc = np.polyfit(np.arange(6, w - 6), f[6:-6], 1)
        if inc[0] * w > 25 and np.abs(np.polyval(inc, np.arange(6, w - 6)) - f[6:-6]).max() < 4:
            achou.append([(np.polyval(inc, x) - 30) / 190 for x in (0, w)])
    return tuple(np.median(achou, axis=0)) if len(achou) >= 6 else None      # a beirada borrada da régua engana uma linha ou outra


def letras(q):
    """Colunas com letra nítida na placa que está debaixo da barra magenta (0 = ilegível); None = a placa não aparece
    inteira. Só em 16:9."""
    mag = ((q[..., 2] > 170) & (q[..., 0] > 170) & (q[..., 1] < 110)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(mag)
    if n <= 1:
        return None
    x, y, w, h = st[1 + int(np.argmax(st[1:, 4]))][:4]
    e = q.shape[1] / W
    if w < 0.95 * PW * e:
        return None
    y0, y1 = int(y + h + (GAP + 4) * e), int(y + h + (GAP + PH - 4) * e)
    return int(((q[y0:y1, x + 2:x + w - 2].max(axis=2) < 80).sum(axis=0) >= 2).sum())


def analisado(video, cfg, c, modo="auto"):
    """A base como o preparo faz: pedaço a pedaço, junta e grava em JSON."""
    pcs = B.dividir(midia.info(video).duracao)
    assert len(pcs) >= 2
    e = [B.enquadrar(video, "V1", a, b, c["formato"], modo, cfg) for a, b in pcs]
    p = [B.achar_placas(video, "V1", a, b, cfg) for a, b in pcs]
    return json.loads(json.dumps({"V1": {"enquadramento": B.juntar_enquadramento(e), "placas": B.juntar_placas(p)}}))


def base_inteira(video, cfg, c, pasta):
    out, infos = [], []
    for k, (a, b) in enumerate(B.dividir(midia.info(video).duracao)):
        r = B.fazer_pedaco(video, "V1", a, b, c, cfg, pasta / f"base {k}.mp4")
        qs = quadros(r["arquivo"])
        assert len(qs) == r["quadros"]
        out.append(qs)
        infos.append(r)
    return np.concatenate(out), infos


def final(video, cfg, c, pasta, nome="final", previa=True):
    saida = pasta / f"{nome}.mp4"
    renderizar.renderizar_corte(c, {"V1": video}, {"V1": {"palavras": PALAVRAS, "segmentos": []}}, dict(cfg), pasta / f"trab_{nome}", saida,
                                previa=previa)
    return saida


def proibir_analise(monkeypatch):
    def nao(*a, **k):
        raise AssertionError("o render analisou de novo")
    monkeypatch.setattr(renderizar.rostos, "amostrar", nao)
    monkeypatch.setattr(placas, "placas_do_trecho", nao)


def chaves(arq):
    r = subprocess.run([midia.FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0",
                        str(arq)], capture_output=True, text=True, check=True)
    return [float(ln.split(",")[0]) for ln in r.stdout.split() if "K" in ln]


# ---------------------------------------------------------------- quadros, emenda e placa
def test_pedacos_emendados_sao_o_video_inteiro_com_a_placa_borrada(pronto, video, tmp_path, monkeypatch):
    c = corte(formato="horizontal")
    original = quadros(video, 960, 540)
    assert sum((letras(q) or 0) > 40 for q in original[:480]) > 470, "a placa do vídeo de teste não está legível"
    c["base"] = analisado(video, pronto, c)
    pl = c["base"]["V1"]["placas"]
    assert pl[0]["tipo"] == "cobertura" and (pl[0]["inicio"], pl[0]["fim"]) == (0, DUR)
    assert max(p["x"] + p["w"] for p in pl) > 10 and max(p["x"] + p["w"] for p in pl) <= 100      # %, não fração
    todos, infos = base_inteira(video, pronto, c, tmp_path)
    assert [i["quadros"] for i in infos] == [300, 300, 120] and len(todos) == T.quadro(DUR, 30)
    assert [numero(q) for q in todos] == list(range(720))                                # nenhum a mais, a menos ou trocado
    for i in infos:
        assert chaves(i["arquivo"]) == pytest.approx([k for k in range(i["quadros"] // 30)])
        assert not midia.info(i["arquivo"]).tem_audio and (i["w"], i["h"]) == (960, 540)
    vistos = [letras(q) for q in todos]
    assert vistos[0] is not None and sum(v is not None for v in vistos) > 480
    assert not [(k, v) for k, v in enumerate(vistos) if v], "placa legível na base"
    # sem salto na divisa: a troca do quadro 299 para o 300 é igual à dos outros quadros-chave
    dif = {k: np.abs(todos[k].astype(int) - todos[k - 1]).mean() for k in range(30, 390, 30)}
    assert dif[300] < 1.25 * max(v for k, v in dif.items() if k != 300), dif
    # o 4K foi lido uma vez (24 s e as margens da análise), e a imagem saiu da análise já feita
    proibir_analise(monkeypatch)
    r = B.fazer_pedaco(video, "V1", 0, 10, c, pronto, tmp_path / "base 0.mp4")
    assert r["reaproveitado"] and r["base"] is None
    os.remove(tmp_path / "base 0.mp4")
    assert not B.fazer_pedaco(video, "V1", 0, 10, c, pronto, tmp_path / "base 0.mp4")["reaproveitado"]


def test_placas_ignoradas_e_desfoque_a_mao_por_cima_da_base(pronto, video, tmp_path, monkeypatch):
    c = corte(formato="horizontal")
    c["base"] = analisado(video, pronto, c)
    proibir_analise(monkeypatch)
    inf = midia.info(video)
    todas = editor_render.areas_borrar(c, pronto, "V1", video, inf, 0.0, 5.0)
    assert todas and all(a["placa"] and 0 <= a["x"] and a["x"] + a["w"] <= 1 for a in todas)
    c["placas_ignoradas"] = [{"video": "V1", "x": (placa_x(t) - 60) / W, "y": 0.78, "w": 0.24, "h": 0.2, "inicio": 0, "fim": 24}
                             for t in range(17)]                                        # fração do quadro
    c["desfoques"] = [{"id": "d1", "video": "V1", "inicio": 1.0, "fim": 2.0, "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2, "motivo": "outro"}]
    fica = editor_render.areas_borrar(c, pronto, "V1", video, inf, 0.0, 5.0)
    assert not [a for a in fica if a.get("placa")] and [a["x"] for a in fica] == [0.1]
    qs = quadros(B.fazer_pedaco(video, "V1", 0, 5, c, pronto, tmp_path / "p.mp4")["arquivo"])
    assert max(letras(q) or 0 for q in qs) > 40                                            # "não é placa" vale na base
    c["desfoques"] = []                                                                    # o borrão à mão não: a tela desenha
    assert B.fazer_pedaco(video, "V1", 0, 5, c, pronto, tmp_path / "p.mp4")["reaproveitado"]


def test_final_usa_a_base_mesmo_cortado_copiado_e_riscado(pronto, video, tmp_path, monkeypatch):
    c = corte()
    c["base"] = analisado(video, pronto, c)
    enq = c["base"]["V1"]["enquadramento"]
    assert [p["layout"] for p in enq["decisoes"]] == ["rosto", "rosto"] and enq["decisoes"][1]["de"] == TROCA
    assert enq["decisoes"][1]["abertos"] == [[19.0, 22.0]]
    todos, _ = base_inteira(video, pronto, c, tmp_path)
    assert len(todos) == 720
    vivo = midia.info(video)
    c.update(trechos=[{"id": "t1", "video": "V1", "inicio": 2.3, "fim": 11.5}, {"id": "t9", "video": "V1", "inicio": 4.0, "fim": 6.0},
                      {"id": "t2", "video": "V1", "inicio": 12.0, "fim": 20.6}],
             riscos=[{"id": "r1", "video": "V1", "inicio": 9.8, "fim": 10.3, "texto": "porra", "ligado": True}])
    proibir_analise(monkeypatch)
    pronto_ = quadros(final(video, pronto, c, tmp_path))
    t = T.montar_tempo(c, {"V1": PALAVRAS}, {"V1": {"dur": vivo.duracao}}, 30)
    assert len(pronto_) == round(t["total_final"] * 30)
    piores = []
    for k, q in enumerate(pronto_):
        o = T.para_origem(t, k / 30 + 1e-4)["s"]
        cand = [todos[n] for n in {int(o * 30), min(int(o * 30) + 1, 719), max(int(o * 30) - 1, 0)}]
        dif, igual = min(((np.abs(b.astype(int) - q).mean(), i) for i, b in enumerate(cand)), key=lambda x: x[0])
        rf, rb = recorte(q), recorte(cand[igual])
        assert rf and rb, (k, o)
        assert max(abs(x - y) for x, y in zip(rf, rb)) < 0.012, (k, o, rf, rb)            # mesmo recorte (1 tom da régua = 0,005)
        cinzas = [cv2.cvtColor(x[60:640], cv2.COLOR_BGR2GRAY).astype(np.float32) for x in (q, cand[igual])]
        assert max(abs(v) for v in cv2.phaseCorrelate(*cinzas)[0]) < 3.1, (k, o)          # e em pixels, em 540 (2 da cópia de 720p)
        piores.append((dif, k, round(o, 2)))
    assert max(piores)[0] < 4.0, sorted(piores)[-5:]                                      # mesma imagem, borrão incluído


def test_base_que_nao_serve_faz_o_render_analisar(pronto, video, tmp_path, monkeypatch):
    c = corte()
    b = analisado(video, pronto, c)
    inf = midia.info(video)
    chamou = []
    real = placas.placas_do_trecho
    monkeypatch.setattr(placas, "placas_do_trecho", lambda *a, **k: chamou.append(a[1:3]) or real(*a, **k))

    def areas(mexe, a=0.0, z=5.0):
        x = json.loads(json.dumps(b))
        mexe(x["V1"])
        chamou.clear()
        r = editor_render.areas_borrar(dict(c, base=x), pronto, "V1", video, inf, a, z)
        assert r, "placa sem borrão"
        return bool(chamou), B.planos_gravados(dict(c, base=x), "V1", video, a, z, "auto")
    assert areas(lambda x: None) == (False, B.planos_gravados(dict(c, base=b), "V1", video, 0.0, 5.0, "auto"))
    for nome, mexe in {
        "sem marca": lambda x: x["placas"].pop(0), "sem placas": lambda x: x.pop("placas"), "lista vazia": lambda x: x.update(placas=[]),
        "outro arquivo": lambda x: x["placas"][0].update(tam=1), "busca velha": lambda x: x["placas"][0].update(busca=1),
        "meio coberto": lambda x: x["placas"][0].update(fim=4.0), "em fração": lambda x: x["placas"][0].pop("unidade"),
        "estragada": lambda x: x["placas"][1].pop("x"), "lixo": lambda x: x.update(placas=[3]),
    }.items():
        assert areas(mexe)[0], nome
    for nome, mexe in {
        "outro arquivo": lambda x: x["enquadramento"].update(tam=1), "outro formato": lambda x: x["enquadramento"].update(formato="horizontal"),
        "outro modo": lambda x: x["enquadramento"].update(modo="duplo"), "vazio": lambda x: x.update(enquadramento={}),
        "meio coberto": lambda x: x["enquadramento"].update(cobre=[[0, 4]]), "sem centros": lambda x: x["enquadramento"]["decisoes"][0].pop("centros"),
    }.items():
        assert areas(mexe)[1] is None, nome


# ---------------------------------------------------------------- legenda
@pytest.mark.parametrize("modo", ["auto", "rosto"])
def test_legenda_do_projeto_igual_a_do_render_com_base_de_verdade(modo, pronto, video, tmp_path, monkeypatch):
    """9:16 de vídeo deitado: ass_do_projeto (o que a tela mostra, sem abrir o vídeo) = legendas.ass do render, byte a byte;
    e "planos"/"rostos" gravados são o que o render mede com o vídeo inteiro num trecho só."""
    from cortes_app.destaq import legenda_projeto
    falas = [[round(0.4 * k, 2), round(0.4 * k + 0.35, 2), w, 0.9] for k, w in enumerate(
        ("hoje eu rodei muito mano caralho ganhei trezentos reais no dia e ainda sobrou tempo pra tomar um café " * 3).split()[:58])]
    c = corte(legendas=True, modo=modo)
    c["base"] = analisado(video, pronto, c, modo)
    enq, cfg, medido, real = c["base"]["V1"]["enquadramento"], dict(pronto, encoder="libx264"), {}, legenda_projeto.escrever

    def escrever(*a, **k):
        if len(a) > 9:                   # o render (a tela não tem como medir)
            medido.update(zip(("planos", "rostos"), a[9]()), gravados=a[0]["base"]["V1"]["enquadramento"].get("planos"))
        return real(*a, **k)
    monkeypatch.setattr(legenda_projeto, "escrever", escrever)
    monkeypatch.setattr(renderizar, "_executar", lambda args, *a, **k: shutil.copyfile(video, args[-1]) and {"encoder": "x"})
    monkeypatch.setattr(renderizar, "_ajustar_loudness", lambda *a, **k: {})

    def render(c_):
        shutil.rmtree(tmp_path / "t", ignore_errors=True)
        renderizar.renderizar_corte(c_, {"V1": video}, {"V1": {"palavras": falas, "segmentos": []}}, dict(cfg), tmp_path / "t",
                                    tmp_path / "s.mp4")
        return (tmp_path / "t" / "legendas.ass").read_bytes()
    render(json.loads(json.dumps(dict(c, base={"V1": {"enquadramento": {}, "placas": c["base"]["V1"]["placas"]}}))))
    assert not medido["gravados"] and [m for _, m in enq["planos"]] == [m for _, m in medido["planos"]] and len(enq["planos"]) == 4
    assert [t for t, _ in enq["planos"]] == pytest.approx([t for t, _ in medido["planos"]], abs=0.034)
    assert len(enq["rostos"]) == len(medido["rostos"]) > 90
    for (ta, fa), (tb, fb) in zip(enq["rostos"], medido["rostos"]):
        assert ta == pytest.approx(tb, abs=0.002) and np.allclose(fa, fb, atol=0.006), (ta, fa, fb)
    proibir_analise(monkeypatch)
    infos = {"V1": {"dur": midia.info(video).duracao, "w": W, "h": H}}
    for nome, mexe in {"inteiro": {}, "cortado": {
            "trechos": [{"id": "t1", "video": "V1", "inicio": 2.317, "fim": 11.5}, {"id": "t9", "video": "V1", "inicio": 4.0, "fim": 6.0},
                        {"id": "t2", "video": "V1", "inicio": 12.0, "fim": 21.5}],
            "riscos": [{"id": "r1", "video": "V1", "inicio": 9.8, "fim": 10.3, "texto": "x", "ligado": True}],
            "edicoes": [{"id": "i1", "tipo": "congelar", "video": "V1", "inicio": 15.0, "fim": 16.0, "acrescenta": True, "ligado": True}]}}.items():
        c_ = json.loads(json.dumps(dict(c, **mexe)))
        do_render = render(c_)
        assert medido["gravados"]
        r = legenda_projeto.ass_do_projeto(json.loads(json.dumps({k: v for k, v in c_.items() if not k.startswith("_")})),
                                           {"V1": falas}, infos, cfg, tmp_path / "tela.ass")
        assert r["exato"] and r["eventos"] > 20 and (tmp_path / "tela.ass").read_bytes() == do_render, nome


# ---------------------------------------------------------------- som
def _tom(arq, t0, t1, f=1000):
    cru = subprocess.run([FFMPEG, "-v", "error", "-i", str(arq), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(cru, np.float32)[int(t0 * 16000):int(t1 * 16000)]
    e = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    fs = np.fft.rfftfreq(len(x), 1 / 16000)
    return e[np.abs(fs - f) < 40].sum() / max(e.sum(), 1e-12)


def dur_som(arq):
    return float(B._sondar(arq, "-show_entries", "format=duration")["format"]["duration"])


def test_som_com_bipe_nas_mesmas_faixas_do_render(pronto, video, tmp_path):
    c = corte(ocultar=[{"video": "V1", "inicio": 15.0, "fim": 15.4, "motivo": "endereco", "acao": "bipar"}])
    r = B.fazer_som(video, "V1", c, pronto, tmp_path / "som é.m4a", falas={"V1": PALAVRAS})
    c2 = dict(c, base={"V1": {"enquadramento": {}, "placas": []}})
    final(video, dict(pronto, desfocar_placas=False), c2, tmp_path)
    assert r["faixas"] == pytest.approx(np.array(c2["efeitos_usados"]["ocultos"]), abs=0.011) and len(r["faixas"]) == 3
    assert dur_som(r["arquivo"]) == pytest.approx(DUR, abs=0.03) and r["tem_som"] and not r["falta_fala"]
    for a, b in r["faixas"]:
        assert _tom(r["arquivo"], a + 0.03, b - 0.03) > 0.95
        assert _tom(r["arquivo"], a - 0.3, a - 0.02) < 0.02 and _tom(r["arquivo"], b + 0.02, b + 0.3) < 0.02
    assert B.fazer_som(video, "V1", c, pronto, tmp_path / "som é.m4a", falas={"V1": PALAVRAS})["reaproveitado"]
    assert B.fazer_som(video, "V1", corte(), pronto, tmp_path / "x.m4a")["falta_fala"]


# ---------------------------------------------------------------- outros vídeos
@pytest.mark.parametrize("nome,tam,fps,extra,som", [
    ("em pé 60", "1080x1920", "60", [], True), ("29,97 sem som", "1920x1080", "30000/1001", [], False),
    ("hdr", "1920x1080", "30", ["-pix_fmt", "yuv420p10le", "-color_trc", "arib-std-b67", "-color_primaries", "bt2020", "-colorspace", "bt2020nc"], True),
    ("pequeno 25", "640x360", "25", [], True)])
def test_outros_videos(nome, tam, fps, extra, som, pronto, tmp_path):
    w, h = map(int, tam.split("x"))
    v = tmp_path / f"{nome}.mp4"
    barras = f"color=black:s={tam}:r={fps}:d=17,format=gray,geq=lum='if(mod(floor(N/pow(2,floor(X/{w // 10}))),2),200,40)',format=yuv420p"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", barras, *(["-f", "lavfi", "-i", "sine=f=300:d=17"] if som else []),
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p", *extra, str(v)], check=True)
    inf = midia.info(str(v))
    assert bool(inf.hdr) == (nome == "hdr")
    c = corte(formato="vertical" if h > w else "horizontal")
    c["base"] = analisado(str(v), pronto, c)
    todos, _ = base_inteira(str(v), pronto, c, tmp_path)
    assert len(todos) == T.quadro(inf.duracao, 30)
    larg = todos.shape[2]
    lidos = [sum(int(q[:, int((k + .3) * larg / 10):int((k + .7) * larg / 10)].mean() > (125 if nome != "hdr" else 90)) << k
                 for k in range(10)) for q in todos]
    ref = quadros_ref(v)
    fora = [(k, a, b) for k, (a, b) in enumerate(zip(lidos, ref)) if a != b % 1024]
    assert not fora, fora[:5]
    r = B.fazer_som(str(v), "V1", c, pronto, tmp_path / "s.m4a", falas={"V1": []})
    assert r["tem_som"] == som and dur_som(r["arquivo"]) == pytest.approx(inf.duracao, abs=0.05)


def quadros_ref(v):
    """O número do quadro que o render mostra em cada instante (fps=30, como renderizar._grafo)."""
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(v), "-vf", "fps=30,setpts=PTS-STARTPTS,scale=320:18,format=gray", "-f", "rawvideo",
                        "-"], capture_output=True, check=True).stdout
    q = np.frombuffer(r, np.uint8).reshape(-1, 18, 320)
    lim = (int(q.max()) + int(q.min())) / 2
    return [sum(int(f[:, 32 * k + 10:32 * k + 22].mean() > lim) << k for k in range(10)) for f in q]


def test_tira_de_miniaturas(pronto, video, tmp_path, monkeypatch):
    r = B.tira_de_miniaturas(video, tmp_path / "tira é.jpg")
    img = cv2.imdecode(np.fromfile(tmp_path / "tira é.jpg", np.uint8), cv2.IMREAD_COLOR)
    assert (r["w"], r["h"], r["n"], r["passo_s"], r["colunas"]) == (96, 54, 12, 2.0, 12) and img.shape == (54, 96 * 12, 3)
    claro = [img[:, 96 * k:96 * (k + 1)].mean() for k in range(12)]
    assert min(claro[:7]) > max(claro[7:]) + 15                      # troca de câmera em 13 s: a 8ª (14 s) já é a outra
    assert B.tira_de_miniaturas(video, tmp_path / "tira é.jpg") == r
    monkeypatch.setattr(B, "LARG_TIRA_MAX", 500)                     # vídeo longo: várias linhas
    r = B.tira_de_miniaturas(video, tmp_path / "linhas.jpg")
    img2 = cv2.imread(str(tmp_path / "linhas.jpg"))
    assert (r["colunas"], r["n"]) == (5, 12) and img2.shape == (54 * 3, 96 * 5, 3)
    for k in range(12):
        li, co = k // 5 * 54, k % 5 * 96
        assert np.abs(img2[li:li + 54, co:co + 96].astype(int) - img[:, 96 * k:96 * (k + 1)]).mean() < 6


# ---------------------------------------------------------------- cancelar, morrer, arquivo preso
def _sobras(pasta):
    return [p.name for p in pasta.rglob("*") if "parcial" in p.name]


@pytest.mark.parametrize("oque", ["enquadrar", "placas", "pedaco", "som", "tira"])
def test_cancelar_responde_em_ate_2_s(oque, pronto, video, tmp_path, monkeypatch):
    lento = tmp_path / "longo.mp4"          # 4 min do mesmo vídeo: nada disto acaba antes do cancelamento
    lista = tmp_path / "l.txt"
    lista.write_text(f"file '{video}'\n" * 10, encoding="utf-8")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(lento)], check=True)
    monkeypatch.setattr(B, "PEDACO_S", 60.0)
    c, saida = corte(formato="horizontal"), tmp_path / "saída"
    if oque == "pedaco":                    # já analisado: o que se cancela é a cópia leve e a montagem
        real = placas.placas_do_trecho
        monkeypatch.setattr(placas, "placas_do_trecho", lambda *a, **k: [])
        c["base"] = {"V1": B.analisar_video(lento, "V1", c, pronto)}
        monkeypatch.setattr(placas, "placas_do_trecho", real)
    saida.mkdir()
    f = {"enquadrar": lambda p: B.enquadrar(lento, "V1", 0, 60, "vertical", "auto", pronto, p),
         "placas": lambda p: B.achar_placas(lento, "V1", 0, 60, pronto, p),
         "pedaco": lambda p: B.fazer_pedaco(lento, "V1", 0, 60, c, pronto, saida / "p.mp4", p),
         "som": lambda p: B.fazer_som(lento, "V1", c, pronto, saida / "s.m4a", p, {"V1": PALAVRAS}),
         "tira": lambda p: B.tira_de_miniaturas(lento, saida / "t.jpg", cancelar=p)}[oque]
    esperas = (0.15,) if oque in ("tira", "som") else (0.3, 2.5, 7.0) if oque == "placas" else (0.5, 5.0)
    for espera in esperas:                  # na cópia leve, na leitura dos quadros e no seguimento das placas
        ev = threading.Event()
        mandou = []
        threading.Timer(espera, lambda: (mandou.append(time.monotonic()), ev.set())).start()
        with pytest.raises(B.Cancelado):
            f(ev if espera != 0.5 else ev.is_set)
        assert time.monotonic() - mandou[0] < 2.0
        assert not list(saida.iterdir()) and not _sobras(tmp_path) and not _sobras(config.DADOS)
    assert getattr(rostos._LOCAL, "tarefa", None) is None


def test_processo_morto_no_meio_nao_deixa_arquivo_pronto(pronto, video, tmp_path):
    destino = tmp_path / "p.mp4"
    prog = ("import sys;sys.path.insert(0,sys.argv[1])\nfrom pathlib import Path\nfrom cortes_app import config\n"
            "d=Path(sys.argv[4]);config.DADOS=d;config.CACHE=d/'cache';config.CONFIG_FILE=d/'c.json'\n"
            "from cortes_app.destaq import base as B\n"
            "B.fazer_pedaco(sys.argv[2],'V1',0,24,{'formato':'horizontal','placas_auto':False},{},sys.argv[3])")
    p = subprocess.Popen([sys.executable, "-c", prog, str(Path(B.__file__).parents[2]), video, str(destino), str(tmp_path / "d")])
    fim = time.monotonic() + 60
    while time.monotonic() < fim and not list(tmp_path.glob("p.*.parcial.mp4")):
        time.sleep(0.02)
    p.kill()
    p.wait()
    assert list(tmp_path.glob("p.*.parcial.mp4")) and not destino.exists()
    r = B.fazer_pedaco(video, "V1", 0, DUR, corte(formato="horizontal", placas_auto=False), pronto, destino)
    assert not r["reaproveitado"] and len(quadros(destino)) == 720 and not _sobras(tmp_path)


def test_copia_leve_da_base_guarda_o_instante_do_quadro(pronto, video):
    inf = midia.info(video)
    with B._tarefa(video) as t:
        arq, a0 = t.copia(10.0, 20.0)
        assert a0 == 6.5 and copia_leve.dimensoes(inf) == (1280, 720)
        assert t.copia(11.0, 12.0) == (arq, a0) and t.lido == pytest.approx(17.0)
