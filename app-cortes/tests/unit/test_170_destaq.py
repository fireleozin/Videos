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
    from cortes_app import inicio
    import inspect
    src = inspect.getsource(inicio)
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
