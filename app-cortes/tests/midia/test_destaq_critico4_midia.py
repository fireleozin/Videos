"""Achados da 4ª rodada do crítico de robustez, com vídeo de verdade."""
import subprocess
import threading
import time

import numpy as np
import pytest

import test_destaq_efeitos_midia as E
from cortes_app import config, editor_render, midia, pausas
from cortes_app.destaq import acervo, base as B, bipe_narracao, janela as J, midia_imagem as MI

pytestmark = pytest.mark.midia


def ff(*a):
    subprocess.run([midia.FFMPEG, "-v", "error", "-y", *map(str, a)], check=True)


@pytest.fixture
def cfg(app_isolado):
    c = config.carregar()
    c.update({"canal": "x", "canal_atual": "x", "desfocar_placas": False, "limpar_audio": False, "bipe_palavrao": True})
    return c


def inteiro(v, **k):
    return E.projeto(modo="cinema", trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": v}], **k)


def test_bipe_no_lugar_depois_de_centenas_de_cortes(app_isolado, tmp_path, monkeypatch):
    """O som de cada pedaço em milésimos sobrava uns décimos de ms, e a sobra somava: aqui dava 0,1 s no fim. A "voz" de 2 kHz só
    existe dentro do palavrão."""
    monkeypatch.setattr(pausas, "gravar_emendas", lambda *a, **k: 0)
    dur, v = 160, tmp_path / "v.mp4"
    ff("-f", "lavfi", "-i", f"color=black:s=96x54:r=30:d={dur}", "-f", "lavfi", "-i",
       rf"aevalsrc=0.2*sin(2*PI*300*t)+0.3*sin(2*PI*2000*t)*between(mod(t\,20)\,18\,18.4):s=48000:d={dur}",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", v)
    riscos = []
    for k in range(int(dur / 0.4)):                  # pedaços de 8 quadros (0,2667 vira 0,267) com 4 tirados
        a, b = k * 0.4 + 8 / 30, k * 0.4 + 0.4
        if not 17.5 < a % 20 < 19:
            riscos.append({"id": f"r{k}", "video": "V1", "inicio": round(a, 4), "fim": round(b, 4), "texto": "x", "ligado": True,
                           "emenda": [round(a, 4), round(b, 4)]})
    assert len(riscos) > 350
    fala = [[20 * k + 18.0, 20 * k + 18.4, "caralho", 0.9] for k in range(dur // 20)]
    s, conta, _ = E.gerar(inteiro(dur, riscos=riscos), {"V1": v}, tmp_path, fala)
    x = E.ler_som(s)
    assert abs(len(x) / 48000 - conta) < 0.04
    onda = np.exp(-2j * np.pi * 2000 * np.arange(480) / 48000)
    voz = np.array([2 * abs(np.mean(x[k:k + 480] * onda)) for k in range(0, len(x) - 480, 480)])
    alto = np.where(voz > 0.03)[0]
    grupos = np.split(alto, np.where(np.diff(alto) > 50)[0] + 1) if len(alto) else []
    assert all(len(g) <= 4 for g in grupos), [(int(g[0]), len(g)) for g in grupos]      # só a borda, do começo ao fim


@pytest.mark.parametrize("falas,ouvido", [({}, None), ({"V1": [[1.0, 1.4, "oi", 0.9]]}, {"V1": 5.0})])
def test_janela_recusa_o_som_da_base_feito_antes_de_ouvir(cfg, tmp_path, falas, ouvido):
    v = E.relogio(tmp_path / "v.mp4", 12)
    c = inteiro(12, **({"ouvido": ouvido} if ouvido else {}))
    B.fazer_som(str(v), "V1", c, cfg, tmp_path / "som.m4a", falas=falas or None)
    c["base"] = {"V1": {"som": str(tmp_path / "som.m4a")}}
    with pytest.raises(RuntimeError, match="ouvindo"):
        J.renderizar_janela(c, {"V1": str(v)}, falas, cfg, 8, 10, None, tmp_path / "j.mp4")
    assert not (tmp_path / "j.mp4").exists()


def test_janela_avisa_borrao_e_bipe_estragados(cfg, tmp_path):
    v = E.relogio(tmp_path / "v.mp4", 6)
    bom = {"id": "d", "video": "V1", "inicio": 1, "fim": 5, "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2}
    c = inteiro(6, desfoques=[dict(bom, x="a"), dict(bom, id="e", trilha=[["x", 1, 2, 3, 4], [2, None, 0, 0, 0]])],
                ocultar=[{"video": "V1", "inicio": "3,0", "fim": 4.0, "motivo": "telefone", "acao": "bipar"}])
    av = []
    J.renderizar_janela(c, {"V1": str(v)}, {"V1": []}, cfg, 1, 2, None, tmp_path / "j.mp4", avisos=av)
    assert [sum(p in x for x in av) for p in ("está estragado", "perdeu o caminho", "bipe não entrou")] == [1, 1, 1]


def test_cancelar_enquanto_copia_o_video_da_pessoa(cfg, tmp_path, monkeypatch):
    dela = tmp_path / "dela.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=6", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", dela)
    limpa = E.fonte(tmp_path / "f.mp4", "color=gray:s=320x180:r=30:d=8", "sine=f=300:r=48000:d=8")
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: dela)
    area = {"x": 0.4, "y": 0.4, "w": 0.1, "h": 0.05, "t0": 0.0, "t1": 6.0}
    monkeypatch.setattr(MI, "_placas_em", lambda *a: [area])
    real, comecou = B._Tarefa._rodar, []

    def rodar(self, cmd, *a):
        if "protegido_" in str(cmd[-1]):
            comecou.append(time.monotonic())
            cmd = [cmd[0], "-re", *cmd[1:]]                 # no ritmo do relógio: a cópia inteira leva 6 s
        return real(self, cmd, *a)
    monkeypatch.setattr(B._Tarefa, "_rodar", rodar)
    e = {"id": "i", "tipo": "midia", "video": "V1", "inicio": 0, "fim": 6, "origem": "arquivo", "ref": "x", "midia": "video", "nome": "meu",
         "comeco": 0, "ligado": True, "pos": {"modo": "livre", "x_pct": 50, "y_pct": 50, "larg_pct": 50}}
    with pytest.raises(B.Cancelado):
        J.renderizar_janela(inteiro(8, edicoes=[e]), {"V1": str(limpa)}, {"V1": []}, dict(cfg, desfocar_placas=True), 0, 6, None,
                            tmp_path / "j.mp4", cancelar=lambda: bool(comecou) and time.monotonic() - comecou[0] > 1)
    assert comecou and time.monotonic() - comecou[0] < 4


def test_bipar_guarda_o_atraso_do_som(app_isolado, tmp_path):
    v = tmp_path / "tarde.mp4"
    ff("-f", "lavfi", "-i", "color=gray:s=96x54:r=30:d=5", "-itsoffset", 1, "-f", "lavfi", "-i", "sine=f=300:r=48000:d=4", "-c:v", "libx264",
       "-pix_fmt", "yuv420p", "-c:a", "aac", v)
    x = E.ler_som(bipe_narracao.bipar(v, [(3.0, 3.5)], tmp_path / "p.wav"))
    assert abs(len(x) / 48000 - 5) < 0.06 and np.abs(x[:45000]).max() < 0.01 < np.abs(x[50000:60000]).max()
    meio = x[int(3.1 * 48000):int(3.4 * 48000)]
    tom = lambda f: 2 * abs(np.mean(meio * np.exp(-2j * np.pi * f * np.arange(len(meio)) / 48000)))      # noqa: E731
    assert tom(1000) > 0.08 and tom(300) < 0.005


def test_hdr_da_pessoa_sai_na_mesma_cor_com_e_sem_placa(cfg, tmp_path, monkeypatch):
    dela = tmp_path / "hdr.mp4"
    ff("-f", "lavfi", "-i", "color=0x4060a0:s=640x360:r=30:d=3", "-vf", "format=yuv420p10le", "-c:v", "libx265", "-x265-params",
       "log-level=error", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc", dela)
    if not midia.info(str(dela)).hdr:
        pytest.skip("este FFmpeg não grava HDR")
    limpa = E.fonte(tmp_path / "f.mp4", "color=gray:s=320x180:r=30:d=4", "sine=f=300:r=48000:d=4")
    monkeypatch.setattr(acervo, "caminho", lambda *a, **k: dela)
    e = {"id": "i", "tipo": "midia", "video": "V1", "inicio": 0, "fim": 3, "origem": "arquivo", "ref": "x", "midia": "video", "nome": "meu",
         "borda": False, "comeco": 0, "ligado": True, "pos": {"modo": "livre", "x_pct": 50, "y_pct": 50, "larg_pct": 100}}
    cores = []
    for areas in ([], [{"x": 0.0, "y": 0.0, "w": 0.05, "h": 0.05, "t0": 0.0, "t1": 3.0}]):
        monkeypatch.setattr(MI, "_placas_em", lambda *a, areas=areas: areas)
        J.renderizar_janela(inteiro(4, edicoes=[e]), {"V1": str(limpa)}, {"V1": []}, dict(cfg, desfocar_placas=True), 1, 2, None,
                            tmp_path / "j.mp4")
        cru = subprocess.run([midia.FFMPEG, "-v", "error", "-i", str(tmp_path / "j.mp4"), "-vf", "crop=100:40,scale=1:1", "-frames:v", "1",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        cores.append(np.frombuffer(cru, np.uint8).astype(int))
    assert np.abs(cores[0] - cores[1]).max() <= 6, cores


def test_avisos_de_duas_janelas_juntas_nao_trocam(monkeypatch):
    chegou = threading.Barrier(2)

    def falso(corte, *a):
        editor_render.avisar(corte["id"])
        chegou.wait(5)
        a[-1].append(corte["id"] + " direto")
        chegou.wait(5)
    monkeypatch.setattr(J, "_renderizar", falso)
    monkeypatch.setattr(editor_render, "_AVISOS", [])
    saiu = {"A": [], "B": []}
    fios = [threading.Thread(target=J.renderizar_janela, args=({"id": k}, {}, {}, {}, 0, 1, None, "x"), kwargs={"avisos": v})
            for k, v in saiu.items()]
    [f.start() for f in fios]
    [f.join() for f in fios]
    assert saiu == {k: [k, f"{k} direto"] for k in "AB"} and editor_render._AVISOS == []
