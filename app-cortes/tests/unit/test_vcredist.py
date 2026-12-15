"""V2 (1.6.1): Visual C++ Redistributable da Microsoft antes dos modelos de voz (Chatterbox, VoxCPM2, VoiceStudio).
Único item que vai para o C: (exceção aprovada em 15/12), sempre com confirmação. Fora do Windows não faz nada; aqui o
Windows é simulado trocando as funções que olham o System32, baixam, conferem a assinatura e rodam o instalador."""
from pathlib import Path

import pytest

from cortes_app import config, vcredist

MS = "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"


@pytest.fixture
def windows(monkeypatch, tmp_path):
    """Windows falso sem o componente. .faltando muda quando o instalador "roda"."""
    monkeypatch.setattr(config, "DADOS", tmp_path / "dados")
    estado = {"faltando": ["vcruntime140_1.dll", "msvcp140.dll"], "rodou": [], "baixou": [], "assinatura": ("Valid", MS),
              "codigo": 0}
    monkeypatch.setattr(vcredist, "_windows", lambda: True)
    monkeypatch.setattr(vcredist, "_dlls_faltando", lambda: list(estado["faltando"]))
    monkeypatch.setattr(vcredist, "_registro", lambda: None)

    def baixar(destino: Path):
        estado["baixou"].append(destino)
        destino.write_bytes(b"MZ" + b"\0" * 2048)

    def rodar(arq: Path, log: Path):
        estado["rodou"].append((arq, arq.exists(), log))
        if estado["codigo"] in (0, 3010, 1638):
            estado["faltando"] = []
        return estado["codigo"]
    monkeypatch.setattr(vcredist, "_baixar", baixar)
    monkeypatch.setattr(vcredist, "_assinatura", lambda arq: estado["assinatura"])
    monkeypatch.setattr(vcredist, "_rodar_instalador", rodar)
    vcredist._estado.update(rodando=False, etapa="", erro=None, reiniciar=False, codigo=None)
    yield estado
    vcredist.esperar(10)
    vcredist._estado.update(rodando=False, etapa="", erro=None, reiniciar=False, codigo=None)


def test_fora_do_windows_nao_faz_nada(monkeypatch):
    monkeypatch.setattr(vcredist, "_windows", lambda: False)
    assert vcredist.falta() is False
    e = vcredist.estado()
    assert e["windows"] is False and e["falta"] is False and e["faltando"] == []
    assert vcredist.instalar(True)["rodando"] is False


def test_sem_confirmacao_nao_instala(windows):
    with pytest.raises(PermissionError):
        vcredist.instalar(False)
    assert not windows["baixou"] and not windows["rodou"]


def test_explicacao_em_portugues_simples():
    e = vcredist.EXPLICACAO
    assert "Microsoft" in e and "25 MB" in e and "C:" in e and "único item fora da pasta do app" in e
    assert "não foi instalado" in vcredist.SEM_ELE


@pytest.mark.parametrize("codigo,reiniciar", [(0, False), (1638, False), (3010, True)])
def test_instala_confere_e_reconfere(windows, codigo, reiniciar):
    windows["codigo"] = codigo
    assert vcredist.falta() is True
    vcredist.instalar(True)
    e = vcredist.esperar(10)
    assert e["rodando"] is False and e["erro"] is None and e["reiniciar"] is reiniciar and e["falta"] is False
    destino = windows["baixou"][0]
    # Regra 0: baixado na pasta do app (D:), nunca no TEMP do Windows; apagado depois de instalar
    assert destino.parent == config.DADOS / "tmp" / "vcredist" and destino.name == "vc_redist.x64.exe"
    assert not destino.exists()
    arq, existia, log = windows["rodou"][0]
    assert existia and log.parent == destino.parent


@pytest.mark.parametrize("assinatura", [("NotSigned", ""), ("HashMismatch", MS), ("Valid", "CN=Outra Empresa Ltda"),
                                        ("", "")])
def test_assinatura_que_nao_e_da_microsoft_nao_instala(windows, assinatura):
    windows["assinatura"] = assinatura
    vcredist.instalar(True)
    e = vcredist.esperar(10)
    assert not windows["rodou"], "o instalador nunca roda sem a assinatura válida da Microsoft"
    assert e["erro"] and "assinatura" in e["erro"] and e["falta"] is True
    assert not windows["baixou"][0].exists()


@pytest.mark.parametrize("codigo,trecho", [(1602, "cancelada"), (1223, "cancelada"), (5, "código 5")])
def test_cancelado_ou_erro_do_instalador(windows, codigo, trecho):
    windows["codigo"] = codigo
    vcredist.instalar(True)
    e = vcredist.esperar(10)
    assert e["erro"] and trecho in e["erro"] and e["falta"] is True


def test_instalou_mas_os_arquivos_nao_apareceram(windows, monkeypatch):
    monkeypatch.setattr(vcredist, "_rodar_instalador", lambda arq, log: 0)     # não muda o "System32"
    vcredist.instalar(True)
    e = vcredist.esperar(10)
    assert e["erro"] and "Reinicie" in e["erro"]


def test_ja_instalado_nao_baixa(windows):
    windows["faltando"] = []
    e = vcredist.instalar(True)
    assert e["falta"] is False and e["rodando"] is False and not windows["baixou"]


def test_assinatura_ok_e_hosts():
    assert vcredist.assinatura_ok("Valid", MS)
    assert vcredist.assinatura_ok(" valid ", "CN=Microsoft Corporation")
    assert not vcredist.assinatura_ok("Valid", "CN=Microsoft Corporation Fake".replace("Microsoft Corporation", "Micr0soft"))
    assert not vcredist.assinatura_ok("UnknownError", MS)
    assert vcredist._host_ok("https://aka.ms/vs/17/release/vc_redist.x64.exe")
    assert vcredist._host_ok("https://download.visualstudio.microsoft.com/download/pr/x/VC_redist.x64.exe")
    assert not vcredist._host_ok("https://microsoft.com.exemplo.net/vc_redist.x64.exe")
    assert not vcredist._host_ok("https://github.com/x/vc_redist.x64.exe")
    assert vcredist.URL == "https://aka.ms/vs/17/release/vc_redist.x64.exe"


def test_motores_de_voz_pedem_o_componente_antes(windows, monkeypatch):
    from cortes_app import voz_clone as vc
    from cortes_app import voz_voicestudio_local as vsl
    with pytest.raises(vc.ErroVoz) as e1:
        vc.instalar_motor("chatterbox")
    assert e1.value.status == 428 and "Visual C++" in str(e1.value)
    with pytest.raises(vc.ErroVoz) as e2:
        vc.instalar_motor("voxcpm2")
    assert e2.value.status == 428
    with pytest.raises(vsl.ErroGerenciado) as e3:
        vsl.instalar(False)
    assert e3.value.status == 428 and "Microsoft" in str(e3.value)
    assert not windows["baixou"], "sem a confirmação da pessoa nada é baixado"
