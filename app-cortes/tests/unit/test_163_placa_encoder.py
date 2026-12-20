"""1.6.3 (A1), rápido (sem FFmpeg de verdade): HDR com hable, o teste da placa de vídeo com o filtro do render real
(60 s, em segundo plano, respeitando o modo PC leve) e o encoder "auto" seguindo o resultado do teste."""
import json
import subprocess
import sys
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from cortes_app import config, leve, midia, placa_video


# ---------------------------------------------------------------- HDR: hable (HLG e PQ) e o caminho de reserva
def _inf(hdr="arib-std-b67", bits=10):
    return midia.InfoVideo("x.mp4", 10.0, 1080, 1920, 30.0, True, hdr, bits)


@pytest.mark.parametrize("trc", ["arib-std-b67", "smpte2084"])
def test_hdr_usa_hable_com_npl_203(monkeypatch, trc):
    monkeypatch.setattr(midia, "tem_zscale", lambda: True)
    f = midia.filtro_sdr(_inf(trc))
    assert f == (f"zscale=tin={trc}:min=bt2020nc:pin=bt2020:rin=tv:t=linear:npl=203,format=gbrpf32le,"
                 "zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv:d=error_diffusion,"
                 "format=yuv420p,")


def test_sem_zscale_continua_a_reserva(monkeypatch):
    monkeypatch.setattr(midia, "tem_zscale", lambda: False)
    f = midia.filtro_sdr(_inf())
    assert f.startswith("colorspace=all=bt709:iall=bt2020") and "zscale" not in f and "tonemap" not in f
    assert midia.filtro_sdr(_inf("", 10)) == "format=yuv420p,"           # só 10 bits SDR
    assert midia.filtro_sdr(_inf("", 8)) == ""                            # GoPro: nada muda


@pytest.mark.parametrize("saida, tem", [
    (" TS. colorspace        V->V       Convert\n .SC zscale            V->V       Apply\n", True),   # FFmpeg 6.1
    (" TS colorspace        V->V       Convert\n .S zscale            V->V       Apply\n", True),      # 8.1 e master
    (" TS colorspace        V->V       Convert\n .S tonemap           V->V       Conv\n", False),      # sem zimg
])
def test_tem_zscale_nos_dois_formatos_da_lista(monkeypatch, saida, tem):
    monkeypatch.setattr(midia, "rodar", lambda *a, **k: SimpleNamespace(stdout=saida.encode()))
    assert midia.tem_zscale.__wrapped__() is tem


def test_tem_zscale_sem_ffmpeg_cai_na_reserva(monkeypatch):
    def falha(*a, **k):
        raise FileNotFoundError("ffmpeg")
    monkeypatch.setattr(midia, "rodar", falha)
    assert midia.tem_zscale.__wrapped__() is False


# ---------------------------------------------------------------- o encoder "auto" segue o teste
def _teste(cpu_s=50.0, gpu_s=20.0, gpu="ok", segundos=60.0, ffmpeg=None):
    exp = {"segundos": segundos, "cpu_s": cpu_s, "gpu": gpu, "encoder": "h264_amf"}
    if gpu == "ok":
        exp["gpu_s"] = gpu_s
    if ffmpeg is not None:
        exp["ffmpeg"] = ffmpeg
    return {"exportacao": exp}


def test_encoder_pelo_teste(monkeypatch):
    monkeypatch.setattr(midia, "versao_ffmpeg", lambda: 8)
    assert placa_video.encoder_pelo_teste({}) is None                                   # sem teste
    assert placa_video.encoder_pelo_teste(_teste(50, 20)) is None                       # a placa ganhou
    assert placa_video.encoder_pelo_teste(_teste(20, 50)) == "libx264"                  # o processador ganhou
    assert placa_video.encoder_pelo_teste(_teste(gpu="erro")) == "libx264"              # a placa falhou no teste
    assert placa_video.encoder_pelo_teste(_teste(gpu="indisponivel")) is None
    assert placa_video.encoder_pelo_teste(_teste(20, 50, segundos=8)) is None           # teste antigo (8 s)
    assert placa_video.encoder_pelo_teste({"exportacao": {"cpu_s": 2, "gpu_s": 5, "gpu": "ok"}}) is None
    assert placa_video.encoder_pelo_teste(_teste(20, 50, ffmpeg=8)) == "libx264"
    assert placa_video.encoder_pelo_teste(_teste(20, 50, ffmpeg=6)) is None             # FFmpeg mudou: testar de novo
    assert placa_video.encoder_pelo_teste({"exportacao": "estragado"}) is None


@pytest.fixture
def placa_amd(monkeypatch):
    testados = []
    monkeypatch.setattr(midia, "encoders_disponiveis", lambda: {"h264_amf", "libx264"})
    monkeypatch.setattr(midia, "_encoder_funciona", lambda n: testados.append(n) or n == "h264_amf")
    monkeypatch.setattr(midia, "versao_ffmpeg", lambda: 8)
    return testados


def test_auto_usa_o_processador_quando_ele_ganhou_no_teste(monkeypatch, placa_amd):
    monkeypatch.setattr(placa_video, "ultimo_teste", lambda: _teste(cpu_s=30.0, gpu_s=45.0, ffmpeg=8))
    assert midia.escolher_encoder("auto") == "libx264"
    assert midia.escolher_encoder("") == "libx264"
    assert placa_amd == [], "com o teste dizendo processador, nem testa a placa"
    assert midia.escolher_encoder("h264_amf") == "h264_amf", "a escolha manual continua valendo"


def test_auto_usa_a_placa_quando_ela_ganhou_ou_sem_teste(monkeypatch, placa_amd):
    monkeypatch.setattr(placa_video, "ultimo_teste", lambda: _teste(cpu_s=50.0, gpu_s=20.0))
    assert midia.escolher_encoder("auto") == "h264_amf"
    monkeypatch.setattr(placa_video, "ultimo_teste", lambda: None)
    assert midia.escolher_encoder("auto") == "h264_amf"
    monkeypatch.setattr(placa_video, "ultimo_teste", lambda: _teste(cpu_s=30.0, gpu_s=45.0, segundos=8))
    assert midia.escolher_encoder("auto") == "h264_amf", "o teste antigo de 8 s não decide"


def test_auto_com_resultado_ilegivel_segue_como_antes(monkeypatch, placa_amd):
    def quebra():
        raise ValueError("json estragado")
    monkeypatch.setattr(placa_video, "ultimo_teste", quebra)
    assert midia.escolher_encoder("auto") == "h264_amf"


def test_auto_le_o_arquivo_do_teste_de_verdade(app_isolado, placa_amd):
    (app_isolado.dados / "placa_video.json").write_text(json.dumps(_teste(cpu_s=30.0, gpu_s=45.0, ffmpeg=8)),
                                                         encoding="utf-8")
    assert midia.escolher_encoder("auto") == "libx264"
    (app_isolado.dados / "placa_video.json").write_text("{quebrado", encoding="utf-8")
    assert midia.escolher_encoder("auto") == "h264_amf"


# ---------------------------------------------------------------- frases do resultado
def test_frase_quando_a_placa_e_mais_lenta():
    r = {"placas": [{"nome": "AMD Radeon RX 6600", "fabricante": "AMD", "data_driver": "2026-10-01"}],
         "detector": {}, "exportacao": {"gpu": "ok", "cpu_s": 30.0, "gpu_s": 45.0, "igual": True, "cpu_fps": 60}}
    f = placa_video.resumo(r)["detalhe_exportacao"]
    assert "mais lenta" in f and "processador" in f and "mais rápido" not in f and "0,7x" not in f
    r["exportacao"].update(cpu_s=30.0, gpu_s=10.0)
    assert "3,0x mais rápido, qualidade parecida." in placa_video.resumo(r)["detalhe_exportacao"]
    r["exportacao"].update(cpu_s=30.0, gpu_s=29.0)                  # 1,03x: não vende como "mais rápido"
    f = placa_video.resumo(r)["detalhe_exportacao"]
    assert "quase o mesmo tempo" in f and "1,0x" not in f


# ---------------------------------------------------------------- o teste: filtro do render, 60 s, PC leve
def test_teste_tem_60_s_e_o_filtro_do_render_real(monkeypatch, tmp_path):
    import inspect
    from cortes_app import renderizar
    assert placa_video.SEGUNDOS_TESTE == 60.0
    assert inspect.signature(placa_video.testar_aqui).parameters["segundos"].default == 60.0
    assert inspect.signature(placa_video.gerar_clipe).parameters["segundos"].default == 60.0
    inf = midia.InfoVideo("t", 0.0, 1920, 1080, 30.0, False, "", 8)
    f = placa_video.filtro_render(1920, 1080)
    assert renderizar._filtro_layout(0, "cinema", inf, 1080, 1920, "", "", 0, 0) in f      # o mesmo código
    assert f.startswith("[0:v]fps=30,") and f.endswith("[v]") and "gblur" in f and "lanczos" in f
    cmd = placa_video.comando_exportar(tmp_path / "c.mp4", tmp_path / "o.mp4", ["-c:v", "h264_amf"], 1920, 1080)
    assert cmd[cmd.index("-filter_complex") + 1] == f
    for x in ("-movflags", "+faststart", "-color_trc", "bt709", "-pix_fmt", "yuv420p", "-r", "30", "h264_amf"):
        assert x in cmd
    assert cmd[-1] == str(tmp_path / "o.mp4")


def test_ffmpeg_do_teste_tem_vigia_e_metade_dos_nucleos_no_pc_leve(monkeypatch, tmp_path):
    """Os FFmpeg do teste passam pelo midia.rodar (vigia de travamento + leve.args_ffmpeg)."""
    vistos = []

    def rodar_falso(args, *a, **k):
        vistos.append((leve.args_ffmpeg(list(args)), k))
        return SimpleNamespace(stdout=b"", stderr=b"[Parsed_ssim_2] SSIM Y:0.99 All:0.987 (19.0)\n", returncode=0)
    monkeypatch.setattr(midia, "rodar", rodar_falso)
    monkeypatch.setenv(leve.ENV, "1")
    monkeypatch.delenv(leve.ENV_NOITE, raising=False)
    placa_video.gerar_clipe(tmp_path / "c.mp4", 60.0)
    placa_video._exportar(tmp_path / "c.mp4", tmp_path / "o.mp4", ["-c:v", "libx264"])
    assert placa_video._ssim(tmp_path / "o.mp4", tmp_path / "c.mp4", 1920, 1080, 60.0) == 0.987
    assert len(vistos) == 3
    for cmd, k in vistos:
        assert k.get("parado") == placa_video.PARADO_S and k.get("timeout", 0) >= 300
        assert "-threads" in cmd and "-filter_threads" in cmd, cmd[:8]
    assert "-f" in vistos[0][0] and "lavfi" in vistos[0][0]          # a cena entra por -i (PC leve limita)
    ssim = vistos[2][0]
    assert ssim.count("-t") >= 2 and "10.000" in ssim                 # SSIM só nos primeiros 10 s


def test_testar_aqui_espera_a_vez_no_pc_leve(monkeypatch, tmp_path, capsys):
    passos = []

    @contextmanager
    def vez(esperando=None, **k):
        passos.append("pediu a vez")
        esperando()
        yield True
        passos.append("soltou a vez")
    monkeypatch.setattr(leve, "vez", vez)
    monkeypatch.setattr(leve, "baixar_prioridade", lambda: passos.append("prioridade baixa") or True)
    monkeypatch.setattr(placa_video, "_testar_aqui", lambda *a: passos.append("testou") or {"ok": 1})
    assert placa_video.testar_aqui(tmp_path / "r.json") == {"ok": 1}
    assert passos == ["prioridade baixa", "pediu a vez", "testou", "soltou a vez"]
    out = capsys.readouterr().out
    assert placa_video.MARCA_ESPERA in out and placa_video.MARCA_COMECOU in out


def _filho(codigo: str):
    return subprocess.Popen([sys.executable, "-c", codigo], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def test_acompanhar_nao_conta_a_espera_do_pc_leve():
    esp, com = placa_video.MARCA_ESPERA, placa_video.MARCA_COMECOU
    p = _filho(f"import time;print({esp!r},flush=True);time.sleep(2.5);print({com!r},flush=True);time.sleep(0.2)")
    assert placa_video._acompanhar(p, teto=1.2, passo=0.2) is True and p.returncode == 0
    assert placa_video._teste["esperando"] is False
    p = _filho(f"import time;print({com!r},flush=True);time.sleep(30)")
    assert placa_video._acompanhar(p, teto=1.0, passo=0.2) is False                       # travado: encerrado
    assert p.poll() is not None


def test_disparo_leva_o_pc_leve_para_o_processo(app_isolado, monkeypatch):
    visto = {}

    class P:
        returncode = 0
        stdout = None

        def __init__(self, cmd, **k):
            visto.update(k, cmd=cmd)
            self.stdout = SimpleNamespace(readline=lambda: b"")

        def wait(self, timeout=None):
            return 0
    monkeypatch.setattr(placa_video.subprocess, "Popen", P)
    monkeypatch.setenv(leve.ENV, "1")
    placa_video._teste["rodando"] = False
    placa_video.testar_em_segundo_plano()
    import time
    for _ in range(100):
        if not placa_video._teste["rodando"]:
            break
        time.sleep(0.05)
    assert visto["env"][leve.ENV] == "1" and visto["env"]["PYTHONUTF8"] == "1"
    assert visto["cmd"][-2:] == ["testar", str(app_isolado.dados / "placa_video.json")]
    assert placa_video._teste["erro"] is None
    assert placa_video.estado()["teste_esperando"] is False


# ---------------------------------------------------------------- bug 7: versão instalada no relatório
def test_versao_app_usa_a_instalada(monkeypatch, tmp_path):
    base = tmp_path / "app"
    base.mkdir()
    monkeypatch.setattr(config, "BASE", base)
    assert placa_video._versao_app() == "?"
    (base / "versao.json").write_text(json.dumps({"versao": "1.6.3"}), encoding="utf-8")
    assert placa_video._versao_app() == "1.6.3"                                   # sem a instalada: a do código
    (tmp_path / "versao_instalada.json").write_text("\ufeff" + json.dumps({"versao": "1.6.2.2", "commit": "x"}),
                                                    encoding="utf-8")
    assert placa_video._versao_app() == "1.6.2.2"                                 # a instalada manda
    (tmp_path / "versao_instalada.json").write_text("{estragado", encoding="utf-8")
    assert placa_video._versao_app() == "1.6.3"


# ---------------------------------------------------------------- 1.6.3 (crítico de funções)
def test_processador_so_ganha_com_mais_de_10_por_cento(monkeypatch):
    monkeypatch.setattr(midia, "versao_ffmpeg", lambda: 8)
    assert placa_video.encoder_pelo_teste(_teste(30.0, 32.0)) is None, "placa 7% mais lenta: ruído, segue a placa"
    assert placa_video.encoder_pelo_teste(_teste(30.0, 33.0)) is None, "exatamente 10%: ainda não"
    assert placa_video.encoder_pelo_teste(_teste(30.0, 33.5)) == "libx264"


def test_teste_com_mais_de_60_dias_nao_decide(monkeypatch):
    import time
    monkeypatch.setattr(midia, "versao_ffmpeg", lambda: 8)
    t = dict(_teste(20, 50), quando=time.time() - 61 * 86400)
    assert placa_video.encoder_pelo_teste(t) is None
    t["quando"] = time.time() - 10 * 86400
    assert placa_video.encoder_pelo_teste(t) == "libx264"


def test_placa_ou_driver_mudou_desde_o_teste(monkeypatch):
    monkeypatch.setattr(midia, "versao_ffmpeg", lambda: 8)
    placas = [{"nome": "AMD Radeon RX 6600", "driver": "31.0.24027.1012"}]
    t = dict(_teste(20, 50), placas=placas)
    monkeypatch.setattr(placa_video, "_assinatura_cache", {"agora": placa_video._assinatura_placas(placas)})
    assert placa_video.encoder_pelo_teste(t) == "libx264"
    novo = [{"nome": "AMD Radeon RX 6600", "driver": "32.0.12011.1036"}]          # driver atualizado
    monkeypatch.setattr(placa_video, "_assinatura_cache", {"agora": placa_video._assinatura_placas(novo)})
    assert placa_video.encoder_pelo_teste(t) is None
    monkeypatch.setattr(placa_video, "_assinatura_cache", {"agora": ()})           # não deu para ler agora
    assert placa_video.encoder_pelo_teste(t) == "libx264"


def test_erro_da_placa_no_teste_nao_fixa_o_processador_depois_de_atualizar(monkeypatch):
    monkeypatch.setattr(midia, "versao_ffmpeg", lambda: 8)
    t = dict(_teste(gpu="erro"), versao_app="1.6.2")
    monkeypatch.setattr(placa_video, "_versao_app", lambda: "1.6.2")
    assert placa_video.encoder_pelo_teste(t) == "libx264"
    monkeypatch.setattr(placa_video, "_versao_app", lambda: "1.6.3")
    assert placa_video.encoder_pelo_teste(t) is None, "atualizou o app: a placa volta a ser tentada"
    # o processador que GANHOU (medido) continua valendo depois da atualização
    monkeypatch.setattr(placa_video, "_versao_app", lambda: "1.6.3")
    assert placa_video.encoder_pelo_teste(dict(_teste(20, 50), versao_app="1.6.2")) == "libx264"


def test_detector_na_placa_obedece_o_modo_seguro(monkeypatch):
    monkeypatch.setenv("CORTES_TESTE_DML", "1")
    monkeypatch.setattr(placa_video, "instalado", lambda: "1.20")
    monkeypatch.delenv(placa_video.ENV_SEGURO, raising=False)
    assert placa_video.ligado({"usar_placa_video": True}) is True
    assert placa_video.ligado({"usar_placa_video": True, "render_seguro": True}) is False
    monkeypatch.setenv(placa_video.ENV_SEGURO, "1")
    assert placa_video.ligado({"usar_placa_video": True}) is False
