"""Destaq Cut: efeitos do projeto em vídeo de verdade (quadro certo, som certo) e a velocidade montada em blocos."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import ensaio_seco as seco  # noqa: E402
from cortes_app import config, editor_render, midia, renderizar
from cortes_app.destaq import efeitos_projeto as ep
from cortes_app.destaq import tempo as T

MOD = (config, midia, renderizar, editor_render)
SR = 48000


def e(tipo, a, b, **k):
    return {"id": k.pop("id", tipo), "tipo": tipo, "video": "V1", "inicio": a, "fim": b, "ligado": True, **k}


def projeto(**k):
    return {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "horizontal",
            "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 20}], "edicoes": [], "legendas": False, **k}


def fonte(arq, imagem, som="sine=f=300:r=48000:d=20"):
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", imagem, "-f", "lavfi", "-i", som, "-c:v", "libx264",
                    "-preset", "ultrafast", "-crf", "8", "-pix_fmt", "yuv420p", "-c:a", "aac", str(arq)], check=True)
    return arq


def relogio(arq, dur=20):
    """10 barras: o número do quadro da origem em binário."""
    return fonte(arq, f"color=black:s=640x360:r=30:d={dur},format=gray,geq=lum='if(mod(floor(N/pow(2,floor(X/64))),2),200,40)'",
                 f"sine=f=300:r=48000:d={dur}")


def ler_relogio(arq):
    cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-vf", "scale=640:360,crop=640:20:0:170,format=gray", "-f",
                          "rawvideo", "-"], capture_output=True, check=True).stdout
    q = np.frombuffer(cru, np.uint8).reshape(-1, 20, 640)
    return [sum(int(f[:, 64 * k + 28: 64 * k + 36].mean() > 120) << k for k in range(10)) for f in q]


def ler_som(arq):
    r = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(arq), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def gerar(corte, videos, tmp_path, falas=()):
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False, "bipe_palavrao": True})
    saida = tmp_path / "saída.mp4"
    dur = renderizar.renderizar_corte(corte, {v: str(p) for v, p in videos.items()},
                                      {v: {"palavras": list(falas), "segmentos": []} for v in videos}, cfg, tmp_path / "trab é",
                                      saida, previa=True)
    return saida, dur, corte["relatorio_render"]["avisos"]


def filtrar(corrente, W=320, H=180, dur=4, imagem="testsrc2"):
    """Quadros de um vídeo sintético antes e depois da corrente de filtros."""
    def rodar(vf):
        r = subprocess.run([midia.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"{imagem}=s={W}x{H}:r=30:d={dur},format=yuv420p",
                            "-filter_complex", vf, "-map", "[pje]", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], capture_output=True)
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-500:]
        return np.frombuffer(r.stdout, np.uint8).reshape(-1, H * 3 // 2, W)
    return rodar("[0:v]null[pje]"), rodar(corrente)


def corrente(efs, W=320, H=180, total=120):
    completos = [{"id": "x", "intensidade": "media", "fica": False, "parou": False, "som": True, "zoom_lento": False,
                  "estilo": "flash", **x} for x in efs]
    filtros = []
    corte = {"_proj": {"fps": 30, "total": total, "efeitos": completos, "linha": []}}
    ep.aplicar(corte, "[0:v]", [], filtros, 1, W, H, Path("."))
    return ";".join(filtros)


@pytest.mark.parametrize("ef,q0,q1", [
    ({"tipo": "zoom", "fica": True}, 31, 77), ({"tipo": "zoom"}, 31, 77), ({"tipo": "tremor"}, 31, 77), ({"tipo": "raiva"}, 31, 77),
    ({"tipo": "congelar"}, 31, 77), ({"tipo": "congelar", "zoom_lento": True}, 60, 120), ({"tipo": "raiva"}, 0, 120)])
def test_so_os_quadros_do_efeito_mudam(ef, q0, q1):
    antes, depois = filtrar(corrente([dict(ef, q0=q0, q1=q1)]))
    assert len(antes) == len(depois) == 120
    iguais = [bool((a == b).all()) for a, b in zip(antes, depois)]
    assert all(iguais[:q0]) and all(iguais[q1:])           # fora dele, nem um bit muda
    assert not any(iguais[q0 + 1:q1])
    if ef["tipo"] == "congelar" and not ef.get("zoom_lento"):
        meio = depois[q0 + 10:q1]
        assert all((f == antes[q0]).all() for f in meio)   # parou exatamente no primeiro quadro


def test_zoom_que_fica_vai_ao_centro_e_segura():
    W, H = 320, 180
    antes, depois = filtrar(corrente([{"tipo": "zoom", "fica": True, "q0": 10, "q1": 110}]))
    z = 1 + ep.ZOOM["media"]
    w, h = int(W * z / 2) * 2, int(H * z / 2) * 2
    certo = f"[0:v]scale={w}:{h}:flags=bicubic,crop={W}:{H}:{(w - W) // 2}:{int((h - H) * 0.4)}[pje]"
    _, alvo = filtrar(certo)
    for k in (40, 108, 109):                               # do fim da entrada até o último quadro
        assert np.abs(alvo[k][:H].astype(int) - depois[k][:H]).mean() < 2


def test_corrente_grande_nao_pesa_na_memoria():
    muitos = [{"tipo": t, "q0": k * 6, "q1": k * 6 + 4} for k in range(100) for t in ("zoom", "raiva")]
    _, depois = filtrar(corrente(muitos, total=600), dur=20)
    assert len(depois) == 600


# ---------------------------------------------------------------- velocidade em blocos
def test_blocos_dao_os_quadros_do_tempo_py(app_isolado, tmp_path):
    fps, ps, q = 30, [], 0
    for k in range(14):                                    # normal, pausa a 3x ou velocidade
        ps.append((q, q + 21, 1.0, 21, "normal"))
        v, que = ((3.0, "pausa"), (2.0, "velocidade"), (0.5, "velocidade"))[k % 3]
        ps.append((q + 21, q + 39, v, round(18 / v), que))
        q += 39
        if k == 7:
            ps.append((q - 39, q, 0.7, 56, "replay"))
    arq = relogio(tmp_path / "vídeo é.mp4", 20)
    assert len(editor_render._blocos(ps)) >= 3
    dur = editor_render.pos_processar(arq, {"_passadas": ps, "edicoes": []}, [], q / fps, tmp_path / "trab é", True, "previa", fps)
    assert not editor_render.avisos() and dur == pytest.approx(sum(p[3] for p in ps) / fps, abs=1e-3)
    lido, k = ler_relogio(arq), 0
    assert len(lido) == sum(p[3] for p in ps)
    for x, y, v, n, que in ps:
        if que == "normal":
            assert lido[k:k + n] == list(range(x, y)), (x, y)
        elif que == "velocidade":
            assert all(abs(q_ - (x + j * v)) <= 1 for j, q_ in enumerate(lido[k:k + n])), (x, y, lido[k:k + n])
        k += n
    som = ler_som(arq)
    assert len(som) / SR == pytest.approx(dur, abs=0.045)
    k = 0
    for _, _, v, n, que in ps:                             # nos trechos normais e nas pausas não há buraco nem na emenda
        a, b = k * SR // fps, (k + n) * SR // fps
        rms = [float(np.sqrt(np.mean(som[j:j + 480] ** 2))) for j in range(a, b - 479, 480)]
        if que in ("normal", "pausa") and k:
            assert min(rms[1:-1]) > 0.06, (k, n, que, [round(x, 3) for x in rms])
        k += n
    assert not list((tmp_path / "trab é").glob("editor_b*"))


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="mede a memória do Linux")
def test_memoria_nao_cresce_com_as_pausas(app_isolado, tmp_path):
    def pico(n):
        base = tmp_path / f"m{n}.mp4"
        fonte(base, f"testsrc2=s=640x360:r=30:d={n * 0.8}", f"sine=d={n * 0.8}")
        cod = ("import sys,resource;sys.path.insert(0,sys.argv[1]);from pathlib import Path;from cortes_app import editor_render as e;"
               "n=int(sys.argv[3]);ps=[p for k in range(n) for p in ((k*24,k*24+12,1.0,12,'normal'),(k*24+12,k*24+24,3.0,4,'pausa'))];"
               "a=Path(sys.argv[2]);d=e.pos_processar(a,{'_passadas':ps,'edicoes':[]},[],n*.8,a.parent/'t',True,'previa',30);"
               "print(d,resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)")
        r = subprocess.run([sys.executable, "-c", cod, str(Path(config.__file__).parents[1]), str(base), str(n)],
                           capture_output=True, text=True, timeout=200)
        d, kb = r.stdout.split()[-2:]
        assert float(d) == pytest.approx(n * 16 / 30, abs=0.01), r.stderr[-400:]
        return int(kb) / 1024
    poucas, muitas = pico(6), pico(40)
    assert muitas < poucas + 60, f"6 pausas: {poucas:.0f} MB; 40 pausas: {muitas:.0f} MB"


# ---------------------------------------------------------------- render inteiro
def test_render_de_verdade_com_tudo(app_isolado, tmp_path):
    cinza = fonte(tmp_path / "cena é.mp4", "testsrc2=s=640x360:r=30:d=20", "sine=f=300:r=48000:d=20")
    falas = [[1.0, 1.5, "oi", .9], [3.0, 3.5, "caralho", .9], [5.0, 5.5, "tchau", .9]]
    corte = projeto(
        trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 6}, {"id": "t2", "video": "V1", "inicio": 8, "fim": 12}],
        edicoes=[e("raiva", 4.0, 5.0), e("zoom", 8.5, 11, fica=True), e("continua", 12, 15), e("tremor", 6.5, 7.5),
                 e("transicao", 8, 8, trecho="t2", estilo="preto")],
        volumes=[{"id": "v1", "video": "V1", "inicio": 2.5, "fim": 4.0, "ganho_db": -60}])
    saida, dur, avisos = gerar(corte, {"V1": cinza}, tmp_path, falas)
    assert dur == pytest.approx(13.0, abs=0.05)
    assert len(avisos) == 1 and "Tremor" in avisos[0] and "cortado" in avisos[0]
    assert {x["tipo"]: x["t"] for x in corte["efeitos_usados"]["edicoes"]} == {
        "raiva": 4.0, "zoom": 6.5, "continua": 10.0, "transicao": 6.0}
    som = ler_som(saida)
    nivel = lambda a, b: float(np.sqrt(np.mean(som[int(a * SR):int(b * SR)] ** 2)))   # noqa: E731
    assert nivel(2.55, 2.9) < 0.002 < 0.05 < nivel(1.5, 2.4)         # sem a voz onde o volume é -60...
    assert nivel(3.1, 3.4) > 0.02                                    # ...mas o bipe do palavrão continua
    grave = np.abs(np.fft.rfft(som[int(4.02 * SR):int(4.52 * SR)]))[:75].max()        # até 150 Hz: a pancada
    assert grave > 20 * np.abs(np.fft.rfft(som[int(1.5 * SR):int(2.0 * SR)]))[:75].max()
    assert nivel(10.3, 11.5) > 0.02                                  # som do "to be continued"

    def quadro(t):
        r = subprocess.run([midia.FFMPEG, "-v", "error", "-ss", f"{t}", "-i", str(saida), "-frames:v", "1", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
        return np.frombuffer(r.stdout, np.uint8).reshape(540, 960, 3).astype(float)
    raiva, normal = quadro(4.5), quadro(2.0)
    assert raiva[..., 0].mean() > 2 * raiva[..., 1].mean() and normal[..., 0].mean() < 1.5 * normal[..., 1].mean()
    assert np.abs(quadro(11.0) - quadro(12.5)).mean() < 3            # imagem parada, com o letreiro no lugar
    assert quadro(12.0)[..., 0].mean() > 1.2 * quadro(12.0)[..., 2].mean()


def test_ensaio_em_pe_com_copia_e_velocidade(app_isolado, tmp_path):
    video = seco.clipe(tmp_path / "em pé.mp4", em_pe=True)
    corte = projeto(formato="vertical", trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 5},
                                                 {"id": "t9", "video": "V1", "inicio": 3, "fim": 5}],
                    edicoes=[e("zoom", 3.5, 4.5, trecho="t9"), e("velocidade", 0, 2, velocidade=2), e("continua", 5, 8, trecho="t9")])
    res = seco.ensaio(MOD, corte, {"V1": video}, seco.PALAVRAS, tmp_path)
    t = T.montar_tempo(res["_corte"], {"V1": seco.PALAVRAS}, {"V1": {"dur": midia.info(str(video)).duracao}}, 30)
    assert res["dur"] == pytest.approx(t["total_final"], abs=0.051)
    tempos = {x["id"]: x["t"] for x in res["efeitos"]["edicoes"] if "id" in x}
    assert tempos["zoom"] == pytest.approx(4.5) and tempos["continua"] == pytest.approx(6.0)     # já no tempo final


def pontos(efs, x, y, qs):
    """Onde está, em cada quadro de qs, um ponto branco que na filmagem fica em (x, y) (fração do quadro)."""
    W, H = 640, 360
    c = corrente(efs, W, H)
    assert c.startswith("[0:v]")
    c = f"[0:v]drawbox=x={x * W - 4:.0f}:y={y * H - 4:.0f}:w=8:h=8:color=white:t=fill[pt];[pt]" + c[5:]
    img = filtrar(c, W, H, imagem="color")[1]
    achados = [np.nonzero(img[q][:H].astype(int) > 150) for q in qs]
    return [((xs.mean() + 0.5) / W, (ys.mean() + 0.5) / H) for ys, xs in achados]


def test_zoom_mirado():
    """O zoom cresce em volta do ponto pedido; dois juntos: vale o que começou depois; com tremor, a mira é a mesma."""
    canto = {"tipo": "zoom", "fica": True, "q0": 10, "q1": 110, "mira": (0.8, 0.7)}
    outro = {"tipo": "zoom", "fica": True, "q0": 50, "q1": 110, "mira": (0.2, 0.3)}
    assert pontos([outro, canto], 0.8, 0.7, [30])[0] == pytest.approx((0.8, 0.7), abs=0.006)
    assert pontos([canto, outro], 0.2, 0.3, [90])[0] == pytest.approx((0.2, 0.3), abs=0.006)
    longe = pontos([canto], 0.5, 0.4, [60])[0]
    assert longe[0] < 0.47 and longe[1] < 0.37                                    # o resto foge do ponto
    com = pontos([canto, {"tipo": "tremor", "q0": 50, "q1": 80}], 0.8, 0.7, range(52, 78, 3))
    assert max(abs(x - 0.8) for x, _ in com) < 0.03 and max(abs(y - 0.7) for _, y in com) < 0.04
    assert ep._mira({}) is None and ep._mira({"x_pct": 130}) == (1.0, 0.4)
    assert corrente([dict(canto, mira=None)]) == corrente([{k: v for k, v in canto.items() if k != "mira"}])
