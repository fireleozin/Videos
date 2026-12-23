"""1.7.7: depois de atualizar fica uma janela só (a antiga fecha, e só depois que a nova apareceu)."""
from cortes_app import inicio, janela


def _tela(monkeypatch, antes, depois):
    passos = [antes, *depois]
    feito = []
    monkeypatch.setattr(janela, "janelas_do_app", lambda: passos.pop(0) if len(passos) > 1 else passos[0])
    monkeypatch.setattr(janela, "abrir_janela", lambda u: feito.append("abriu"))
    monkeypatch.setattr(janela, "_pedir_para_fechar", lambda h: feito.append(h))
    monkeypatch.setattr("time.sleep", lambda s: None)
    return feito


def test_fecha_so_a_antiga_depois_da_nova(monkeypatch):
    feito = _tela(monkeypatch, [1], [[1], [1, 2]])
    assert janela.trocar_janela("u") == 1 and feito == ["abriu", 1]


def test_sem_janela_antiga_nao_fecha_nada(monkeypatch):
    feito = _tela(monkeypatch, [], [[2]])
    assert janela.trocar_janela("u") == 0 and feito == ["abriu"]


def test_nova_que_nao_aparece_deixa_a_antiga(monkeypatch):
    feito = _tela(monkeypatch, [1], [[1]])
    assert janela.trocar_janela("u", espera=0.05) == 0 and feito == ["abriu"]


def test_erro_ao_listar_abre_mesmo_assim(monkeypatch):
    feito = _tela(monkeypatch, [], [[]])
    monkeypatch.setattr(janela, "janelas_do_app", lambda: 1 / 0)
    assert janela.trocar_janela("u") == 0 and feito == ["abriu"]


def test_fechar_uma_de_duas_janelas_nao_desliga_o_app():
    assert inicio.SEM_SINAL_FECHOU_S > 20 + 5        # a outra manda sinal a cada 20 s e o vigia olha a cada 5 s


def test_fechar_a_antiga_renova_o_sinal(monkeypatch):
    sinais = []
    monkeypatch.setattr(janela, "trocar_janela", lambda u: 1)
    monkeypatch.setattr(inicio.time, "sleep", lambda s: None)
    inicio._abrir_e_fechar_antigas("u", type("S", (), {"marcar_sinal": staticmethod(lambda: sinais.append(1))}))
    assert sinais


def test_reconhece_o_titulo_com_andamento_e_nao_o_de_fora():
    r = janela.TITULO_DO_APP.fullmatch
    assert all(r(x) for x in ("Destaq", "(45%) Destaq", "● Revisar (2) · Destaq", "127.0.0.1"))
    assert not any(r(x) for x in ("Destaq - YouTube", "YouTube Studio", "TikTok", ""))


def test_fechar_o_app_fecha_todas_as_janelas_e_nunca_trava(monkeypatch):
    foi = []
    monkeypatch.setattr(janela, "janelas_do_app", lambda: [1, 2])
    monkeypatch.setattr(janela, "_pedir_para_fechar", foi.append)
    assert janela.fechar_todas() == 2 and foi == [1, 2]
    monkeypatch.setattr(janela, "janelas_do_app", lambda: 1 / 0)
    assert janela.fechar_todas() == 0
