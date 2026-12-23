"""1.7.0: o "Estúdio de Cortes" passa a se chamar Destaq.
Atalhos (o novo é criado antes de o antigo sair), "Abrir Destaq.bat", atalho da Inicializar migrando (ligado se
qualquer um existe; desligar apaga os dois), entrada em Aplicativos instalados e o que NÃO muda (chave do registro,
mutex, formato do pacote do canal)."""
from pathlib import Path

import pytest

from cortes_app import abrir_com_windows as acw
from cortes_app import instalador


# ---------------------------------------------------------------- atalhos da Área de Trabalho e do Menu Iniciar
def test_script_cria_destaq_e_so_depois_apaga_o_antigo():
    ps = instalador.script_atalhos(Path(r"D:\CortesApp"))
    assert "'Destaq.lnk'" in ps
    assert ps.index("$l.Save()") < ps.index("Remove-Item")                    # cria primeiro
    assert "if (Test-Path -LiteralPath $novo)" in ps                          # só apaga se o novo existe
    assert ps.index("if (Test-Path -LiteralPath $novo)") < ps.index("'Estúdio de Cortes.lnk'")
    assert "$l.Description = 'Destaq'" in ps
    assert "destaq.ico,0" in ps and "icone.ico" not in ps                      # ícone com nome novo (sem cache)


def test_aplicativos_instalados_com_nome_novo_e_mesma_chave():
    ps = instalador.script_atalhos(Path(r"D:\CortesApp"))
    assert "Uninstall\\EstudioDeCortes'" in ps                                 # a chave não muda
    assert "-Name DisplayName -Value 'Destaq'" in ps
    assert "-Name Publisher -Value 'Destaq'" in ps
    assert "-Name DisplayIcon -Value" in ps and "destaq.ico'" in ps
    assert "Estúdio de Cortes'" not in ps.split("$k =")[1]                     # nada do nome antigo na entrada


def test_icone_novo_existe_e_e_ico():
    rec = Path(instalador.__file__).with_name("recursos")
    assert (rec / "destaq.ico").read_bytes()[:4] == b"\x00\x00\x01\x00"
    assert (rec / "destaq.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_bat_novo_criado_e_antigo_apagado(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "iniciar.bat").write_text("@echo off\r\ntitle Destaq\r\n", encoding="utf-8")
    (tmp_path / "Abrir Estudio de Cortes.bat").write_text("velho", encoding="utf-8")
    assert instalador.trocar_bat(tmp_path) is True
    assert (tmp_path / "Abrir Destaq.bat").read_text(encoding="utf-8").startswith("@echo off")
    assert not (tmp_path / "Abrir Estudio de Cortes.bat").exists()


def test_bat_antigo_fica_se_o_novo_nao_deu(tmp_path, monkeypatch):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "iniciar.bat").write_text("x", encoding="utf-8")
    (tmp_path / "Abrir Estudio de Cortes.bat").write_text("velho", encoding="utf-8")

    def falha(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(instalador.shutil, "copy2", falha)
    assert instalador.trocar_bat(tmp_path) is False
    assert (tmp_path / "Abrir Estudio de Cortes.bat").exists()                 # ninguém fica sem como abrir


def test_atalhos_fora_do_windows_so_troca_o_bat(tmp_path, monkeypatch, capsys):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "iniciar.bat").write_text("x", encoding="utf-8")
    monkeypatch.setattr(instalador.os, "name", "posix")
    instalador.atalhos(tmp_path)
    assert (tmp_path / "Abrir Destaq.bat").exists()
    assert "só no Windows" in capsys.readouterr().out


def test_atualizador_copia_o_bat_novo_e_apaga_o_velho():
    from cortes_app import atualizador
    import inspect
    src = inspect.getsource(atualizador)
    assert '"Abrir Destaq.bat"' in src
    assert '("iniciar.bat", "Abrir Estudio de Cortes.bat")' not in src
    assert '(raiz / "Abrir Estudio de Cortes.bat").unlink' in src


# ---------------------------------------------------------------- atalho da Inicializar ("Abrir o Destaq quando o Windows ligar")
@pytest.fixture
def inicializar(monkeypatch, tmp_path):
    """Pasta Inicializar falsa; ligar() cria o atalho novo sem PowerShell."""
    pasta = tmp_path / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
    pasta.mkdir(parents=True)
    monkeypatch.setenv("CORTES_APPDATA_ORIGINAL", str(tmp_path / "Roaming"))
    monkeypatch.setattr(acw, "suportado", lambda: True)
    chamadas = []

    def ligar_falso():
        chamadas.append("ligar")
        (pasta / acw.NOME).write_bytes(b"lnk novo")
    monkeypatch.setattr(acw, "ligar", ligar_falso)
    return pasta, chamadas


def test_nomes_dos_atalhos_da_inicializar():
    assert acw.NOME == "Destaq.lnk" and acw.NOME_ANTIGO == "Estúdio de Cortes.lnk"


def test_ligado_com_o_antigo_ou_o_novo(inicializar):
    pasta, _ = inicializar
    assert acw.estado() == {"suportado": True, "ligado": False}
    (pasta / acw.NOME_ANTIGO).write_bytes(b"lnk velho")
    assert acw.estado()["ligado"] is True                                      # só o antigo: aparece LIGADO
    (pasta / acw.NOME_ANTIGO).unlink()
    (pasta / acw.NOME).write_bytes(b"lnk novo")
    assert acw.estado()["ligado"] is True


def test_migrar_cria_o_novo_e_depois_apaga_o_antigo(inicializar):
    pasta, chamadas = inicializar
    (pasta / acw.NOME_ANTIGO).write_bytes(b"lnk velho")
    assert acw.migrar() is True
    assert chamadas == ["ligar"]
    assert (pasta / acw.NOME).exists() and not (pasta / acw.NOME_ANTIGO).exists()
    assert acw.ligado() is True
    assert acw.migrar() is False                                               # já trocado: não faz nada


def test_migrar_nao_liga_quem_estava_desligado(inicializar):
    pasta, chamadas = inicializar
    assert acw.migrar() is False
    assert chamadas == [] and not any(pasta.iterdir())


def test_migrar_mantem_o_antigo_se_o_novo_falhar(inicializar, monkeypatch):
    pasta, _ = inicializar
    (pasta / acw.NOME_ANTIGO).write_bytes(b"lnk velho")

    def falha():
        raise ValueError("Não deu para criar o atalho de abrir com o Windows.")
    monkeypatch.setattr(acw, "ligar", falha)
    assert acw.migrar() is False
    assert (pasta / acw.NOME_ANTIGO).exists() and acw.ligado() is True       # continua abrindo com o Windows


def test_migrar_com_os_dois_so_apaga_o_antigo(inicializar):
    pasta, chamadas = inicializar
    (pasta / acw.NOME_ANTIGO).write_bytes(b"lnk velho")
    (pasta / acw.NOME).write_bytes(b"lnk novo")
    assert acw.migrar() is True
    assert chamadas == [] and (pasta / acw.NOME).exists() and not (pasta / acw.NOME_ANTIGO).exists()


def test_desligar_apaga_os_dois(inicializar):
    pasta, _ = inicializar
    (pasta / acw.NOME_ANTIGO).write_bytes(b"lnk velho")
    (pasta / acw.NOME).write_bytes(b"lnk novo")
    acw.desligar()
    assert not any(pasta.iterdir())
    assert acw.estado()["ligado"] is False


def test_atalho_da_inicializar_usa_o_icone_e_o_nome_novos():
    import inspect
    src = inspect.getsource(acw.ligar)
    assert "destaq.ico" in src and "$l.Description = 'Destaq'" in src and "--ao-ligar" in src


def test_abertura_chama_a_troca_sem_atrasar_a_janela():
    from cortes_app import inicio
    import inspect
    src = inspect.getsource(inicio.main)
    assert 'threading.Thread(target=_trocar_nome_antigo' in src
    troca = inspect.getsource(inicio._trocar_nome_antigo)
    assert "abrir_com_windows.migrar()" in troca and "instalador.trocar_bat(RAIZ)" in troca


# ---------------------------------------------------------------- textos e o que fica igual de propósito
def test_textos_visiveis_com_o_nome_novo():
    from cortes_app import bandeja, inicio
    import inspect
    src = inspect.getsource(inicio) + inspect.getsource(bandeja)
    assert 'pystray.MenuItem("Abrir o Destaq"' in src
    assert 'titulo: str = "Destaq"' in src
    assert '"destaq.png"' in src
    assert "Estúdio de Cortes não" not in src and "O Estúdio de Cortes" not in src


def test_identidades_internas_nao_mudam():
    from cortes_app import inicio, pacote_canal
    import inspect
    src = inspect.getsource(inicio)
    assert '"Local\\\\EstudioDeCortes"' in src                                # mutex (dois apps abertos na troca)
    assert pacote_canal.FORMATO == "estudio-de-cortes/pacote-canal"           # pacotes antigos continuam importando
    assert "PORTA = 8765" in src


# ---------------------------------------------------------------- correções da 1.7.0 (críticos)
def _troca_falsa(monkeypatch, tmp_path):
    from cortes_app import inicio
    chamadas = []
    monkeypatch.setattr(inicio, "RAIZ", tmp_path)
    monkeypatch.setattr(acw, "migrar", lambda: chamadas.append("migrar") or True)
    monkeypatch.setattr(instalador, "trocar_bat", lambda raiz: chamadas.append(("bat", raiz)) or True)
    (tmp_path / instalador.BAT_ANTIGO).write_text("velho", encoding="utf-8")
    return inicio, chamadas


def test_aberto_pelo_atualizador_nao_troca_o_atalho_da_inicializar(monkeypatch, tmp_path):
    """Se a 1.7.0 não responder, o atualizador volta para a 1.6.3, que só conhece o "Estúdio de Cortes.lnk".
    Aberto pelo atualizador (CORTES_ATUALIZANDO), o atalho fica para a próxima abertura normal; o .bat troca já."""
    inicio, chamadas = _troca_falsa(monkeypatch, tmp_path)
    inicio._trocar_nome_antigo(True)
    assert chamadas == [("bat", tmp_path)]


def test_abertura_normal_troca_o_atalho_e_o_bat(monkeypatch, tmp_path):
    inicio, chamadas = _troca_falsa(monkeypatch, tmp_path)
    inicio._trocar_nome_antigo(False)
    assert chamadas == ["migrar", ("bat", tmp_path)]


def test_main_passa_o_silencioso_para_a_troca():
    from cortes_app import inicio
    import inspect
    src = inspect.getsource(inicio.main)
    assert "target=_trocar_nome_antigo, args=(_SILENCIOSO,)" in src
    # a troca começa ANTES de o _SILENCIOSO voltar a False (servidor no ar)
    assert src.index("target=_trocar_nome_antigo") < src.index("_SILENCIOSO = False")


def test_bats_em_crlf_puro_e_ascii():
    """O cmd.exe lê .bat com fim de linha só LF errado (pula ou junta linhas, principalmente com rótulos e goto)."""
    raiz = Path(instalador.__file__).resolve().parents[1]
    bats = sorted(raiz.glob("*.bat"))
    assert {b.name for b in bats} >= {"instalar.bat", "iniciar.bat", "desinstalar.bat", "entrar_claude.bat"}
    for b in bats:
        dados = b.read_bytes()
        assert dados.count(b"\n") == dados.count(b"\r\n"), f"{b.name}: linha só com LF"
        assert dados.count(b"\r") == dados.count(b"\r\n"), f"{b.name}: CR solto"
        assert all(c < 128 for c in dados), f"{b.name}: caractere fora do ASCII"


def test_powershell_dos_atalhos_le_a_saida_sem_quebrar():
    """Mensagem de erro do PowerShell com acento (página OEM) não pode derrubar a leitura (UnicodeDecodeError)."""
    import inspect
    for fonte in (inspect.getsource(instalador.atalhos), inspect.getsource(acw.ligar)):
        assert 'errors="replace"' in fonte and "encoding=_ENCODING_PS" in fonte
    import os
    esperado = "oem" if os.name == "nt" else None
    assert instalador._ENCODING_PS == esperado and acw._ENCODING_PS == esperado


def test_icones_antigos_continuam_existindo():
    """Atalhos fixados na barra de tarefas/Início antes da 1.7.0 apontam para icone.ico (e a bandeja antiga para
    icone.png). Apagar deixaria esses atalhos com ícone em branco."""
    rec = Path(instalador.__file__).with_name("recursos")
    assert (rec / "icone.ico").read_bytes()[:4] == b"\x00\x00\x01\x00"
    assert (rec / "icone.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_destaq_ico_tamanhos_e_bmp_nos_pequenos():
    """Até 48 px em BMP (o Explorer antigo e alguns atalhos não leem PNG dentro do .ico); 20 e 40 px para 125%."""
    import io
    import struct
    from PIL import Image
    rec = Path(instalador.__file__).with_name("recursos")
    b = (rec / "destaq.ico").read_bytes()
    n = struct.unpack("<H", b[4:6])[0]
    tamanhos = {}
    for i in range(n):
        e = b[6 + 16 * i:22 + 16 * i]
        lado = e[0] or 256
        sz, off = struct.unpack("<II", e[8:16])
        tamanhos[lado] = b[off:off + sz]
    assert set(tamanhos) >= {16, 20, 24, 32, 40, 48, 256}
    for lado, dados in tamanhos.items():
        if lado <= 48:
            assert dados[:4] == struct.pack("<I", 40), f"{lado}px devia ser BMP"
        assert not dados.startswith(b"\x89PNG") or lado > 48
    im = Image.open(io.BytesIO(b))
    for lado in tamanhos:
        im.size = (lado, lado)
        im.load()
        assert im.mode == "RGBA" and im.getpixel((lado // 2, 2))[3] == 255           # opaco no meio de cima
        assert im.getpixel((0, 0))[3] < 128                                             # canto arredondado


def test_cimd_da_elevenlabs_com_nome_novo_e_mesmo_client_id():
    """client_name é só o nome exibido na tela de consentimento; o client_id (o endereço) não muda, então
    o login já feito continua valendo."""
    import json
    from cortes_app import voz_elevenlabs as el
    raiz = Path(instalador.__file__).resolve().parents[1]
    j = json.loads((raiz / "docs" / "elevenlabs-client.json").read_text(encoding="utf-8"))
    assert j["client_name"] == "Destaq"
    assert j["client_id"].endswith("/app-cortes/docs/elevenlabs-client.json")
    assert el._client_id_padrao().endswith("/app-cortes/docs/elevenlabs-client.json")


def test_versao_publicada_170_anuncia_o_nome_novo():
    """A 1.6.3 mostra as novidades do versao.json remoto ao oferecer a atualização: a partir da 1.7.0 a primeira
    novidade tem que contar que o app virou Destaq (senão a pessoa só descobre depois de atualizar). Hoje o
    versao.json ainda é da 1.6.3, então o teste só passa a valer quando a 1.7.0 for publicada."""
    import json
    raiz = Path(instalador.__file__).resolve().parents[1]
    v = json.loads((raiz / "versao.json").read_text(encoding="utf-8"))
    numero = tuple(int(x) for x in v["versao"].split(".")[:3])
    if numero >= (1, 7, 0):
        assert v.get("novidades"), "versao.json da 1.7.0 sem novidades"
        assert "Destaq" in v["novidades"][0], "a primeira novidade da 1.7.0 tem que falar do nome Destaq"
