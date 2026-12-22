"""1.7.3 (crítico, ALTA desde a 1.6.1): placa que JÁ está na tela no 1º quadro do trecho tem de sair borrada desde
o quadro 0 e em todos até o fim, nos três modos (corte, Edição completa e narração), mesmo quando o detector simples
só a confirma segundos depois. Antes ela ficava nítida ~3 s no corte e ~4 s na edição.

Vídeo sintético (gerado aqui com OpenCV, nunca mídia de verdade): placa "ABC1D23" na sombra até 5 s (fundo 95: o
detector simples não aceita placa escura, então só confirma em ~5 s) e no sol depois. Uma barra magenta 50 px acima
da placa (fora da caixa borrada) diz onde a placa está em qualquer enquadramento do vídeo pronto (9:16 do corte,
16:9 da edição): a placa é a região logo abaixo dela. Legível = letras escuras (< 50) dentro da caixa da placa.
Também: placa que se move (40 px/s) sem "lasca" nítida na beirada."""
import json
import subprocess

import numpy as np
import pytest

from conftest import FFMPEG, gravar_transcricao
from cortes_app import config, midia, narracao, pipeline, placas, renderizar as rend

cv2 = pytest.importorskip("cv2")
pytestmark = pytest.mark.midia

W, H, FPS, DUR = 1280, 720, 30, 12.0
SOMBRA = 5.0
PW, PH, GAP = 240, 78, 50          # placa e a distância da barra magenta até ela (px do original)


def _px(t: float, vx: float) -> tuple:
    return int(round(470 + vx * t)), 470


def _video(destino, vx: float = 0.0):
    rng = np.random.default_rng(5)
    fundo = cv2.GaussianBlur(rng.normal(110, 30, (H, W, 3)).clip(0, 255).astype("uint8"), (5, 5), 0)
    cv2.rectangle(fundo, (250, 300), (1100, 620), (40, 40, 150), -1)                # traseira do carro
    p = subprocess.Popen([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", f"sine=f=220:d={DUR}", "-c:v", "libx264",
                          "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                          str(destino)], stdin=subprocess.PIPE)
    for i in range(int(FPS * DUR)):
        t = i / FPS
        img = fundo.copy()
        x, y = _px(t, vx)
        claro, letra = (95, 15) if t < SOMBRA else (235, 20)
        cv2.rectangle(img, (x, y), (x + PW, y + PH), (claro, claro, claro), -1)
        cv2.putText(img, "ABC1D23", (x + 10, y + 62), cv2.FONT_HERSHEY_SIMPLEX, 1.45, (letra, letra, letra), 4,
                    cv2.LINE_AA)
        cv2.rectangle(img, (x, y - GAP - 8), (x + PW, y - GAP), (255, 0, 255), -1)   # marcador (fora da caixa)
        p.stdin.write(img.tobytes())
    p.stdin.close()
    assert p.wait(timeout=300) == 0
    return destino


@pytest.fixture(scope="module")
def videos(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("placa173")
    return {"parada": _video(pasta / "GH010173.MP4"), "andando": _video(pasta / "GH020173.MP4", vx=40.0)}


def _quadros(arq) -> np.ndarray:
    inf = midia.info(str(arq))
    w, h = inf.largura // 2 * 2, inf.altura // 2 * 2
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(arq), "-vf", f"fps=15,scale={w}:{h},format=bgr24", "-f",
                        "rawvideo", "-"], capture_output=True, timeout=300, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w, 3)


def _legiveis(arq) -> tuple:
    """(quadros com a placa à mostra, [(instante, colunas legíveis)] dos quadros com letra nítida). Colunas legíveis:
    colunas da caixa da placa com 3+ pixels de letra (< 50) — a "lasca" que escapa na beirada aparece aqui."""
    vistos, ruins, larg = 0, [], []
    qs = _quadros(arq)
    for k, q in enumerate(qs):
        mag = ((q[:, :, 2] > 190) & (q[:, :, 0] > 190) & (q[:, :, 1] < 80)).astype(np.uint8)
        n, _, st, _ = cv2.connectedComponentsWithStats(mag)
        if n <= 1:
            continue
        j = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        x, y, w, h = st[j, :4]
        larg.append(w)
        if w < 0.9 * max(larg) or w < 20:
            continue
        esc = w / PW
        y0, y1 = int(y + h + (GAP - 0) * esc), int(y + h + (GAP + PH) * esc)
        x0, x1 = int(x + 3 * esc), int(x + w - 3 * esc)
        y0, y1 = y0 + int(3 * esc), y1 - int(3 * esc)
        if y1 > q.shape[0] or y1 - y0 < 8:
            continue
        vistos += 1
        escuro = (q[y0:y1, x0:x1].max(axis=2) < 50)
        cols = int((escuro.sum(axis=0) >= 3).sum())
        if cols:
            ruins.append((round(k / 15, 2), cols))
    return vistos, ruins


def _tr():
    pal = [[0.3 + 0.5 * k, 0.7 + 0.5 * k, f"palavra{k}", 0.9] for k in range(22)]
    return {"duracao": DUR, "segmentos": [{"ini": 0.3, "fim": 11.2, "texto": "x"}], "palavras": pal}


def test_detector_so_confirma_tarde_e_o_borrao_volta_ao_quadro_0(app_isolado, videos, monkeypatch):
    """O caso do crítico: o detector só acha a placa em ~5 s; a trilha seguida pela aparência começa em 0."""
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    v = str(videos["parada"])
    dets = placas.detectar(v, 0.0, DUR, placas.PASSO_CV)
    assert dets and min(d["t"] for d in dets) >= SOMBRA - 0.2, "o vídeo de teste não reproduz a confirmação tardia"
    tr = placas.placas_do_trecho(v, 0.0, DUR, cortes=(0.0,))
    assert min(p["inicio"] for p in tr) == 0.0
    assert max(p["fim"] for p in tr) >= DUR - 0.2
    # sem buraco no tempo: os pedaços cobrem [0, fim] sem vão
    fim = 0.0
    for p in sorted(tr, key=lambda p: p["inicio"]):
        assert p["inicio"] <= fim + 0.02, (fim, p)
        fim = max(fim, p["fim"])
    seguida = placas.seguir_trilha(v, midia.info(v), dets[:3], 0.0, DUR)
    assert min(d["t"] for d in seguida) <= 0.2 and all(d.get("seguida") for d in seguida if d["t"] < dets[0]["t"])


def test_corte_placa_borrada_do_quadro_0_ao_fim(app_isolado, videos, tmp_path, monkeypatch):
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    for nome in ("parada", "andando"):
        v = str(videos[nome])
        c = {"id": "C1", "titulo_gancho": "", "modo": "auto", "tirar_pausas": False, "legendas": False,
             "placas_auto": True, "trechos": [{"video": "V1", "inicio": 0.0, "fim": 10.0}]}
        saida = tmp_path / f"corte_{nome}.mp4"
        rend.renderizar_corte(c, {"V1": v}, {"V1": _tr()}, dict(cfg), tmp_path / f"trab_{nome}", saida, previa=True)
        vistos, ruins = _legiveis(saida)
        assert vistos >= 100, f"{nome}: a placa quase não aparece no corte ({vistos} quadros)"
        assert not ruins, f"{nome}: placa (ou lasca dela) legível no corte em {ruins[:10]}"


def _renderizar_edicao(nome: str, v, trechos: list) -> dict:
    import time
    dados = {"id": nome, "nome": "placa", "criado": time.time(), "modo": "edicao", "canal": "danilo",
             "formato": "horizontal", "opcoes": {"acesso_claude": "offline"}, "links": [], "arquivos": [],
             "videos": [{"id": "V1", "nome": v.name, "caminho": str(v), "duracao": DUR}]}
    pipeline.gravar(nome, "lote.json", dados)
    item = {"id": "E1", "titulo": "Placa", "titulos": ["Placa"], "descricao": "", "aprovado": True,
            "formato": "horizontal", "legendas": False, "tirar_pausas": False, "modo": "auto", "qualidade": "720p",
            "placas_auto": True, "trechos": trechos, "duracao": DUR, "duracao_estimada": DUR, "destino": "youtube"}
    pipeline.gravar(nome, "plano.json", {"modo": "edicao", "edicao": item})
    pipeline.status(nome, "revisao", 1.0, "Pronto para revisar")
    pipeline.renderizar(nome)
    salvo = pipeline.ler(nome, "plano.json")["edicao"]
    assert salvo.get("arquivo"), salvo.get("erro_render")
    return salvo


def test_edicao_completa_placa_borrada_do_quadro_0_ao_fim(app_isolado, videos, monkeypatch):
    """Dois trechos: o 2º começa em 3 s, com a placa já na tela (e ainda na sombra: o detector não a vê ali)."""
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    for nome in ("parada", "andando"):
        v = videos[nome]
        gravar_transcricao(v, _tr())
        salvo = _renderizar_edicao(f"ed_{nome}", v, [{"video": "V1", "inicio": 0.0, "fim": 2.0, "capitulo": "A"},
                                                     {"video": "V1", "inicio": 3.0, "fim": 12.0, "capitulo": "B"}])
        arq = config.LOTES / f"ed_{nome}" / salvo["arquivo"] if not str(salvo["arquivo"]).startswith("/") \
            else salvo["arquivo"]
        vistos, ruins = _legiveis(arq)
        assert vistos >= 120, f"{nome}: a placa quase não aparece na edição ({vistos} quadros)"
        assert not ruins, f"{nome}: placa (ou lasca dela) legível na edição em {ruins[:10]}"


def test_narracao_placa_borrada_do_quadro_0_ao_fim(app_isolado, videos, tmp_path, monkeypatch):
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")
    v = videos["parada"]
    pal_v = [[2.0, 2.4, "olha", 0.9], [2.5, 2.9, "faturamos", 0.9], [3.0, 3.4, "duzentos", 0.9],
             [3.5, 3.9, "reais", 0.9]]
    gravar_transcricao(v, {"duracao": DUR, "segmentos": [], "palavras": pal_v})
    n = tmp_path / "narr.m4a"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=1000:d=10", "-c:a", "aac", str(n)],
                   check=True, capture_output=True, timeout=120)
    cfg = config.carregar()
    pal_n = [[0.5, 0.9, "bom", 0.9], [1.0, 1.4, "dia", 0.9], [4.5, 4.9, "faturamos", 0.9], [5.0, 5.4, "duzentos", 0.9],
             [5.5, 5.9, "reais", 0.9], [7.0, 7.4, "fomos", 0.9], [7.5, 7.9, "embora", 0.9]]
    narracao._arq_cache_narracao(str(n), cfg).write_text(json.dumps(
        {"duracao": 10.0, "segmentos": [], "palavras": pal_n}), encoding="utf-8")
    op = narracao.opcoes_validas({"tipo_video": "bruto", "narracao": str(n), "acesso_claude": "offline",
                                  "qualidade": "720p"})
    lote = pipeline.criar_lote([], [str(v)], "n_placa173", "edicao", "horizontal", None, op)
    dados = pipeline.ler(lote, "lote.json")
    dados["videos"] = [{"id": "V1", "nome": v.name, "caminho": str(v), "duracao": DUR}]
    pipeline.gravar(lote, "lote.json", dados)
    item = {"id": "E1", "titulo": "Teste", "trechos": [{"video": "V1", "inicio": 0.0, "fim": DUR}],
            "formato": "horizontal", "legendas": False, "qualidade": "720p", "modo": "auto"}
    vids = [{"id": "V1", "caminho": str(v), "duracao": DUR, "transcricao": {"palavras": pal_v, "segmentos": []}}]
    item = narracao.preparar_edicao(lote, dados, vids, pipeline.cfg_do_lote(dados), item)
    pipeline.gravar(lote, "plano.json", {"modo": "edicao", "edicao": item})
    saida = tmp_path / "narr.mp4"
    narracao.renderizar(lote, item, pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json")), tmp_path / "trab", saida)
    vistos, ruins = _legiveis(saida)
    assert vistos >= 60, f"a placa quase não aparece na narração ({vistos} quadros)"
    assert not ruins, f"placa legível na narração em {ruins[:10]}"


# ---------------------------------------------------------------- 1.7.3 (MÉDIA): centenas de placas num trecho longo
LW, LH, LFPS, LDUR = 480, 270, 10, 600.0
PLW, PLH = 0.07, 0.04


def _placas_longas(seed: int = 3) -> list:
    """~300 placas em 600 s de estrada: (início, fim, x0, y0, vx) em frações, como o detector as veria."""
    import random
    rnd = random.Random(seed)
    out, t = [], 1.0
    while t < LDUR - 6:
        out.append((t, t + 1 + rnd.random() * 4, 0.05 + rnd.random() * 0.75, 0.5 + rnd.random() * 0.42,
                    (rnd.random() - 0.5) * 0.08))
        t += rnd.expovariate(1 / 2.0)
    return out


def _caixa(p, t):
    a, _, x0, y0, vx = p
    return x0 + vx * (t - a), y0


def test_trecho_longo_com_300_placas(tmp_path):
    """Trecho de 600 s com ~300 placas: os pedaços continuam do tamanho da placa (antes o limite de 160 por TRECHO
    forçava o modo "tudo": pedaços de até 42% da tela), nenhum pedaço passa de 10% da tela, toda placa fica coberta
    em TODOS os quadros (vídeo sintético renderizado de verdade, com a máscara) e o FFmpeg não explode."""
    import sys
    import time
    from cortes_app import editor_render as er
    pls = _placas_longas()
    assert 250 <= len(pls) <= 350
    dets = []
    for p in pls:
        k = 0
        while p[0] + k * 0.1333 <= p[1]:
            t = round(p[0] + k * 0.1333, 3)
            x, y = _caixa(p, t)
            dets.append({"t": t, "x": x, "y": y, "w": PLW, "h": PLH, "nota": 0.95, "rosto": False})
            k += 1
    trs = placas.montar_trilhas(dets, 0.7, min_n=2, min_n_forte=1, solo=0.7,
                                expandir=lambda x, y, w, h: placas._folga(x, y, w, h, (0.32, 0.35)))
    areas = [{"x": q["x"], "y": q["y"], "w": q["w"], "h": q["h"], "t0": q["inicio"], "t1": min(q["fim"], LDUR),
              "placa": True, "trilha": q["trilha"]} for q in trs]
    inf = midia.InfoVideo("sintetico", LDUR, LW, LH, float(LFPS), False, "", 8)
    juntas, _ = er.juntar_areas(areas)
    media_in = sum(a["w"] * a["h"] for a in areas) / len(areas)
    tam = [p["w"] * p["h"] for p in juntas]
    assert sum(tam) / len(tam) < 2 * media_in, (sum(tam) / len(tam), media_in)
    assert max(tam) <= 0.10, max(tam)
    for k, v in er._por_janela(juntas, er.JANELA_LIMITE).items():
        assert len(v) <= er.MAX_AREAS_TRECHO + 10, (k, len(v))
    for a in areas:     # nenhuma área de placa ficou de fora (tempo e caixa)
        assert any(p["t0"] <= a["t0"] + 1e-6 and p["t1"] >= a["t1"] - 1e-6 and p["x"] <= a["x"] + 1e-6
                   and p["x"] + p["w"] >= a["x"] + a["w"] - 1e-6 and p["y"] <= a["y"] + 1e-6
                   and p["y"] + p["h"] >= a["y"] + a["h"] - 1e-6 for p in juntas), a
    assert len(juntas) > er.MAX_AREAS_TRECHO          # o caso que precisa da máscara

    # vídeo: as placas (fundo claro e 6 "letras" pretas) andando sobre o asfalto
    fonte = tmp_path / "estrada.mp4"
    pr = subprocess.Popen([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{LW}x{LH}",
                           "-r", str(LFPS), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0",
                           "-pix_fmt", "yuv444p", str(fonte)], stdin=subprocess.PIPE)
    base = np.full((LH, LW, 3), 90, np.uint8)

    def visiveis(t):
        return [p for p in pls if p[0] <= t <= p[1]]

    def px(p, t):
        x, y = _caixa(p, t)
        return int(x * LW), int(y * LH), int(PLW * LW), int(PLH * LH)
    for i in range(int(LDUR * LFPS)):
        t = i / LFPS
        img = base.copy()
        for p in visiveis(t):
            x, y, w, h = px(p, t)
            img[y:y + h, x:x + w] = 235
            for c in range(x + 3, x + w - 3, 5):
                img[y + 2:y + h - 2, c:c + 2] = 15
        pr.stdin.write(img.tobytes())
    pr.stdin.close()
    assert pr.wait(timeout=600) == 0

    filtro = er.filtro_borrar({"borrar": juntas, "inf": inf, "pasta_borrar": str(tmp_path)}, 0)
    # grafo de tamanho fixo: uma máscara por FAIXA de tamanho (1.7.4: a faixa usa a altura já crescida, como a fila
    # de overlays; as placas deste teste ficam na divisa e podem cair em 2 faixas), nunca um overlay por placa
    assert "movie=" in filtro and filtro.count("overlay=") == filtro.count("movie=") <= 3
    (tmp_path / "g.txt").write_text(f"[0:v]fps={LFPS},setpts=PTS-STARTPTS{filtro},format=bgr24[v]", encoding="utf-8")
    medir = ("import subprocess, sys\n"
             "r = subprocess.run(sys.argv[1:], stdout=open('saida.raw', 'wb'), stderr=subprocess.PIPE)\n"
             "sys.stderr.write(r.stderr.decode('utf-8', 'replace')[-2000:])\n"
             "try:\n    import resource\n    kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss\n"
             "except ImportError:\n    kb = 0      # Windows: sem a medida de memória; o resto da prova vale\n"
             "print(kb, r.returncode)\n")
    t0 = time.time()
    r = subprocess.run([sys.executable, "-c", medir, FFMPEG, "-v", "error", "-i", str(fonte),
                        *midia.args_filtro_arquivo("g.txt"), "-map", "[v]", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=900, cwd=str(tmp_path))
    gasto = time.time() - t0
    kb, rc = r.stdout.decode().split()
    assert rc == "0", r.stderr.decode("utf-8", "replace")
    pico = int(kb) / 1024.0 / (1024.0 if sys.platform == "darwin" else 1.0)
    print(f"\n[600 s, {len(pls)} placas, {len(juntas)} pedaços] FFmpeg {gasto:.0f} s, pico {pico:.0f} MB")
    assert pico < 600, pico
    ruins, vistas = [], 0
    with open(tmp_path / "saida.raw", "rb") as f:
        for i in range(int(LDUR * LFPS)):
            buf = f.read(LW * LH * 3)
            assert len(buf) == LW * LH * 3, i
            t = i / LFPS
            q = np.frombuffer(buf, np.uint8).reshape(LH, LW, 3)
            for p in visiveis(t):
                x, y, w, h = px(p, t)
                vistas += 1
                if (q[y + 2:y + h - 2, x + 2:x + w - 2].max(axis=2) < 50).mean() > 0.02:
                    ruins.append((round(t, 1), p[0]))
    assert vistas > 5000
    assert not ruins, f"{len(ruins)} placas legíveis (ex.: {ruins[:8]})"
