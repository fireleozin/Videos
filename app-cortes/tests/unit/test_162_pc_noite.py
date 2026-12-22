"""1.6.2: Estúdio preso (inicio.py, com psutil falso), placa de vídeo (resumo, comparação, volta ao processador),
"Analisar e gerar à noite" (escolha dos cortes e a geração encadeada), fila depois de reinício, abrir com o
Windows e diagnóstico. Sem FFmpeg, sem processos de verdade."""
import json
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from cortes_app import config, fila, inicio, noite_auto, pipeline, placa_video


# ---------------------------------------------------------------- Estúdio preso (B1)
def test_eh_inicio_so_o_atalho():
    assert inicio._eh_inicio(["C:/D/venv/Scripts/pythonw.exe", "-m", "cortes_app.inicio"])
    assert not inicio._eh_inicio(["python.exe", "-m", "cortes_app.pipeline", "renderizar", "lote"])
    assert not inicio._eh_inicio(["python.exe", "-m", "cortes_app.voz_voicestudio_local"])
    assert not inicio._eh_inicio(["python.exe", "-c", "print('cortes_app.inicio')"])
    assert not inicio._eh_inicio([])


class _Proc:
    def __init__(self, pid, ppid, cmd, user="ana", nome="pythonw.exe", criado=None, negado=False):
        self.pid, self._ppid, self._cmd, self._user, self._negado = pid, ppid, cmd, user, negado
        self.info = {"pid": pid, "name": nome}
        self._criado = criado if criado is not None else time.time() - 3600

    def cmdline(self):
        if self._negado:
            raise _psutil_falso.AccessDenied()
        return self._cmd

    def username(self):
        return self._user

    def ppid(self):
        return self._ppid

    def status(self):
        return "running"

    def create_time(self):
        return self._criado

    def children(self, recursive=False):
        return []


class _AccessDenied(Exception):
    pass


_psutil_falso = SimpleNamespace(AccessDenied=_AccessDenied, STATUS_ZOMBIE="zombie")


@pytest.fixture
def psutil_falso(monkeypatch):
    import psutil
    eu = _Proc(100, 99, ["pythonw.exe", "-m", "cortes_app.inicio"], criado=time.time() - 50)
    lista = []
    monkeypatch.setattr(psutil, "Process", lambda pid=None: eu)
    monkeypatch.setattr(psutil, "process_iter", lambda attrs=None: list(lista))
    monkeypatch.setattr(psutil, "AccessDenied", _AccessDenied)
    return lista


def test_estudios_presos_acha_so_o_inicio_do_mesmo_usuario(psutil_falso):
    inicio_cmd = ["pythonw.exe", "-m", "cortes_app.inicio"]
    psutil_falso += [
        _Proc(10, 1, inicio_cmd),                                         # lançador do venv (preso)
        _Proc(11, 10, inicio_cmd),                                        # o Python de verdade, filho dele
        _Proc(20, 11, ["python.exe", "-m", "cortes_app.pipeline", "renderizar", "x"], nome="python.exe"),
        _Proc(30, 1, ["python.exe", "-m", "cortes_app.voz_voicestudio_local"], nome="python.exe"),
        _Proc(40, 1, inicio_cmd, user="outra"),                           # outro usuário do Windows
        _Proc(50, 1, inicio_cmd, criado=time.time() - 5),                 # outro clique esperando a vez (novo)
        _Proc(99, 1, inicio_cmd),                                         # o meu lançador
        _Proc(60, 1, ["notepad.exe"], nome="notepad.exe"),
    ]
    grupos, negado = inicio._estudios_presos()
    assert grupos == [[11, 10]] and not negado                            # filho primeiro, depois o lançador


def test_estudios_presos_aberto_como_administrador(psutil_falso):
    psutil_falso.append(_Proc(10, 1, [], negado=True))
    grupos, negado = inicio._estudios_presos()
    assert grupos == [] and negado


def _rodar_ja_aberto(monkeypatch, *, saude_seq, presos=([], False), resposta=True, fechou=(True, False)):
    """Roda inicio._ja_aberto com tudo falso: o relógio anda 20 s por volta, a vaga nunca fica livre."""
    relogio = [1000.0]
    monkeypatch.setattr(inicio.time, "time", lambda: relogio[0])
    monkeypatch.setattr(inicio.time, "sleep", lambda s: relogio.__setitem__(0, relogio[0] + 20))
    seq = list(saude_seq)
    monkeypatch.setattr(inicio, "_saude", lambda timeout=1.5: seq.pop(0) if seq else None)
    monkeypatch.setattr(inicio, "_mutex_unico", lambda: False)
    monkeypatch.setattr(inicio, "_soltar_mutex", lambda nome="handle": None)
    monkeypatch.setattr(inicio, "_dono_atual", lambda: None)
    monkeypatch.setattr(inicio, "_so_eu_recupero", lambda: True)
    monkeypatch.setattr(inicio, "_SILENCIOSO", False)
    chamadas = {"avisos": [], "fechar": [], "janela": 0}
    monkeypatch.setattr(inicio, "_estudios_presos", lambda: presos)

    respostas = list(resposta) if isinstance(resposta, (list, tuple)) else None

    def aviso(texto, titulo="", pergunta=False):
        chamadas["avisos"].append(texto)
        if respostas is not None:
            return respostas.pop(0) if respostas else False
        return resposta
    monkeypatch.setattr(inicio, "aviso", aviso)

    def fechar(grupos):
        chamadas["fechar"].append(grupos)
        return fechou
    monkeypatch.setattr(inicio, "_fechar_presas_motivo", fechar)
    import cortes_app.janela as janela
    monkeypatch.setattr(janela, "abrir_janela", lambda url: chamadas.__setitem__("janela", chamadas["janela"] + 1))
    return inicio._ja_aberto(), chamadas


def test_preso_sem_dono_oferece_fechar(monkeypatch):
    # nunca responde; acha um Estúdio preso; a pessoa aceita; depois de fechar, a vaga continua presa (o teste para
    # na 2ª pergunta recusada)
    r, ch = _rodar_ja_aberto(monkeypatch, saude_seq=[], presos=([[11, 10]], False), resposta=[True, False])
    assert r is True and ch["fechar"] == [[[11, 10]]]
    assert "Fechar o Destaq preso" in ch["avisos"][0]


def test_ocupado_mas_respondendo_nunca_fecha(monkeypatch):
    # as conferidas rápidas falham (PC ocupado), mas a última, mais paciente, responde: só abre a janela
    seq = [None, None, None, None, {"app": "estudio-de-cortes"}]
    r, ch = _rodar_ja_aberto(monkeypatch, saude_seq=seq, presos=([[11, 10]], False))
    assert r is True and ch["fechar"] == [] and ch["janela"] == 1 and not ch["avisos"]


def test_preso_como_administrador_explica(monkeypatch):
    r, ch = _rodar_ja_aberto(monkeypatch, saude_seq=[], presos=([], True))
    assert r is True and ch["fechar"] == [] and "administrador" in ch["avisos"][-1]


def test_nao_conseguiu_fechar_por_permissao(monkeypatch):
    r, ch = _rodar_ja_aberto(monkeypatch, saude_seq=[], presos=([[11]], False), fechou=(False, True))
    assert r is True and "Gerenciador de Tarefas" in ch["avisos"][-1]


def test_gravar_pid_atomico(app_isolado, monkeypatch, tmp_path):
    monkeypatch.setattr(inicio, "APP", tmp_path)
    inicio._gravar_pid("pronto")
    d = json.loads((tmp_path / "dados" / "app.pid").read_text())
    assert d["fase"] == "pronto" and d["pid"] > 0
    assert not list((tmp_path / "dados").glob("*.tmp"))


# ---------------------------------------------------------------- placa de vídeo (G1)
def test_comparar_deteccoes():
    a = [[(10, 10, 50, 20, 0.80)], []]
    assert placa_video.comparar_deteccoes(a, [[(11, 10, 50, 20, 0.79)], []])["igual"]
    assert not placa_video.comparar_deteccoes(a, [[(200, 10, 50, 20, 0.80)], []])["igual"]     # outro lugar
    assert not placa_video.comparar_deteccoes(a, [[(10, 10, 50, 20, 0.60)], []])["igual"]      # nota diferente
    assert not placa_video.comparar_deteccoes(a, [[], []])["igual"]                             # perdeu a placa


def test_resumo_em_portugues_simples(monkeypatch):
    monkeypatch.setenv("CORTES_TESTE_DML", "1")
    r = {"directml": "1.20", "placas": [{"nome": "AMD Radeon RX 6600", "fabricante": "AMD", "data_driver": "2026-10-01"}],
         "detector": {"gpu": "ok", "cpu_ms": 90.0, "gpu_ms": 30.0, "comparacao": {"igual": True}},
         "exportacao": {"gpu": "ok", "cpu_s": 6.0, "gpu_s": 2.0, "igual": True, "cpu_fps": 40}}
    res = placa_video.resumo(r)
    assert res["frase"].endswith("3,0x mais rápido, resultado igual. Recomendado ligar.") and res["recomendado"]
    assert "placas de carro" in res["frase"] and "placa de vídeo" in res["frase"]
    assert "3,0x" in res["detalhe_exportacao"] and not res["pc_lento"] and not res["driver"]
    r["detector"]["comparacao"]["igual"] = False
    assert not placa_video.resumo(r)["recomendado"]
    # driver velho e a placa não abriu: manda atualizar pelo site da fabricante, sem jargão
    r2 = {"directml": "1.20", "placas": [{"nome": "NVIDIA GeForce GTX 1050", "fabricante": "NVIDIA", "data_driver": "2019-01-01"}],
          "detector": {"gpu": "nao_abriu", "cpu_ms": 500.0}, "exportacao": {"gpu": "indisponivel", "cpu_fps": 12}}
    res2 = placa_video.resumo(r2)
    assert "site da NVIDIA" in res2["frase"] and res2["pc_lento"] and res2["driver_velho"]
    assert "Error" not in res2["frase"] and "DirectML" not in res2["frase"]


def test_pc_modesto_e_fabricante():
    assert placa_video.pc_modesto({"nucleos_fisicos": 4, "ram_gb": 16})
    assert placa_video.pc_modesto({"nucleos_fisicos": 8, "ram_gb": 8})
    assert not placa_video.pc_modesto({"nucleos_fisicos": 6, "ram_gb": 32})
    assert placa_video.fabricante("Intel(R) UHD Graphics 620") == "Intel"
    assert placa_video.fabricante("AMD Radeon RX 6600") == "AMD"


def test_desligado_por_padrao_e_fora_do_windows(app_isolado, monkeypatch):
    monkeypatch.delenv("CORTES_TESTE_DML", raising=False)
    assert config.carregar()["usar_placa_video"] is False
    assert not placa_video.ligado() and not placa_video.preparar_import()


def test_comando_instalar_fica_na_pasta_do_app(app_isolado):
    cmd = placa_video.comando_instalar()
    assert "--target" in cmd and str(placa_video.pasta()) in cmd and "--no-deps" in cmd
    assert str(placa_video.pasta()).startswith(str(config.DADOS))


class _SessaoFalsa:
    def __init__(self, provs, falha=False):
        self._provs, self._falha = provs, falha
        self.rodou = 0

    def get_providers(self):
        return self._provs

    def get_inputs(self):
        return [SimpleNamespace(name="images")]

    def run(self, _saida, _entrada):
        if self._falha:
            raise RuntimeError("DML device removed")
        self.rodou += 1
        import numpy as np
        return [np.zeros((1, 5, 10), np.float32)]


def test_placa_falha_no_meio_volta_ao_processador(app_isolado, monkeypatch):
    """Se a placa falhar no meio da detecção, segue no processador com o mesmo modelo, sem erro na tela."""
    from cortes_app import placas_ia
    import numpy as np
    gpu = _SessaoFalsa(["DmlExecutionProvider", "CPUExecutionProvider"], falha=True)
    cpu = _SessaoFalsa(["CPUExecutionProvider"])
    placas_ia._caminho_da[id(gpu)] = "modelo.onnx"
    monkeypatch.setattr(placas_ia, "_sessao", lambda caminho, novo=False, gpu=None: cpu)
    antes = len(placa_video.falhas())
    assert placas_ia.detectar_quadro(np.zeros((90, 160, 3), np.uint8), gpu) == []
    assert cpu.rodou == 1 and len(placa_video.falhas()) == antes + 1
    assert placas_ia.detectar_quadro(np.zeros((90, 160, 3), np.uint8), gpu) == []     # já vai direto ao processador
    assert cpu.rodou == 2
    placas_ia._substituta.clear()
    placas_ia._caminho_da.clear()


def test_processador_com_erro_nao_esconde(app_isolado):
    from cortes_app import placas_ia
    import numpy as np
    cpu = _SessaoFalsa(["CPUExecutionProvider"], falha=True)
    with pytest.raises(RuntimeError):
        placas_ia.detectar_quadro(np.zeros((90, 160, 3), np.uint8), cpu)


# ---------------------------------------------------------------- "Analisar e gerar à noite"
def _corte(i, dur, **kw):
    return dict({"id": f"C{i}", "aprovado": True, "duracao_estimada": dur, "forca": 10 - i,
                 "trechos": [{"video": "V1", "inicio": 0.0, "fim": dur}]}, **kw)


def _cfg():
    return {"cortes_por_lote": 5, "cortes_longos": 2, "duracao_longa_min": 66}


SEM_PASSAGEIRO = {"V1": [(t, 1) for t in range(0, 200)]}


def test_escolher_respeita_a_regra_e_tira_o_que_pede_confirmacao():
    cortes = [_corte(1, 70), _corte(2, 30, exige_consentimento=True), _corte(3, 30), _corte(4, 30), _corte(5, 30),
              _corte(6, 80, aprovado=False, reserva=True), _corte(7, 25, aprovado=False, reserva=True),
              _corte(8, 30, aprovado=False, reserva=True, titulo="O gol do jogo do Brasileirão no rádio")]
    r = noite_auto.escolher(cortes, {"videos": []}, _cfg(), SEM_PASSAGEIRO)
    assert r["ok"] and len(r["ids"]) == 5
    assert "C2" not in r["ids"] and "C8" not in r["ids"]                  # vida de outra pessoa e transmissão
    assert "C6" in r["ids"]                                               # entra um longo para fechar a regra
    assert set(r["fora"]) == {"C2", "C8"}


def test_escolher_bloqueia_sem_longos():
    cortes = [_corte(i, 30) for i in range(1, 6)]
    r = noite_auto.escolher(cortes, {"videos": []}, _cfg(), SEM_PASSAGEIRO)
    assert not r["ok"] and "2 com mais de 1 minuto" in r["bloqueio"]


def test_sugestoes_nunca_entram():
    cortes = [_corte(1, 70), _corte(2, 70), _corte(3, 30), _corte(4, 30),
              _corte(9, 30, aprovado=False, sugestao=True)]
    r = noite_auto.escolher(cortes, {"videos": []}, _cfg(), SEM_PASSAGEIRO)
    assert not r["ok"] and "C9" not in r["ids"]


def test_passageiro_sem_autorizacao():
    com_dois = {"V1": [(t, 2) for t in range(0, 60)]}
    dados = {"videos": [{"id": "V1", "caminho": "x.mp4"}], "opcoes": {}}
    assert "outra pessoa" in noite_auto.precisa_conferir(_corte(1, 30), dados, com_dois)
    assert noite_auto.precisa_conferir(_corte(1, 30, passageiro_autorizou=True), dados, com_dois) is None
    assert noite_auto.precisa_conferir(_corte(1, 30, desfocar=True), dados, com_dois) is None
    assert noite_auto.precisa_conferir(_corte(1, 30), dict(dados, opcoes={"cenas_encenadas": True}), com_dois) is None
    # o desfoque padrão do LOTE não vale: só o do corte
    assert "outra pessoa" in noite_auto.precisa_conferir(_corte(1, 30), dict(dados, opcoes={"desfocar": True}), com_dois)


def test_sem_medida_de_rostos_precisa_conferir():
    dados = {"videos": [{"id": "V1", "caminho": "x.mp4"}], "opcoes": {}}
    assert "outra pessoa" in noite_auto.precisa_conferir(_corte(1, 30), dados, {})          # nada medido
    assert "outra pessoa" in noite_auto.precisa_conferir(_corte(1, 30), dados, {"V1": []})  # medida vazia
    assert noite_auto.precisa_conferir(_corte(1, 30), dict(dados, opcoes={"cenas_encenadas": True}), {}) is None
    assert noite_auto.precisa_conferir(_corte(1, 30), dados, SEM_PASSAGEIRO) is None


def test_palavras_de_direitos_sem_falso_positivo():
    d = {"videos": [], "opcoes": {}}
    assert noite_auto.precisa_conferir(_corte(1, 30, titulo="Meu Gol novo chegou, olha a Globo de ouro"), d,
                                       SEM_PASSAGEIRO) is None
    assert "direitos" in noite_auto.precisa_conferir(_corte(1, 30, titulo="O gol do Flamengo no rádio"), d, SEM_PASSAGEIRO)
    assert "direitos" in noite_auto.precisa_conferir(_corte(1, 30, titulo="Tocando a Rádio Globo"), d, SEM_PASSAGEIRO)


def test_edicao_confere_passageiro_e_direitos(app_isolado, tmp_path):
    arq = tmp_path / "e.mp4"
    arq.write_bytes(b"x")
    pipeline.gravar("ed1", "lote.json", {"id": "ed1", "nome": "Edição", "modo": "edicao", "canal": "danilo",
                                         "opcoes": {}, "videos": [{"id": "V1", "caminho": str(arq)}]})
    e = {"id": "E", "trechos": [{"video": "V1", "inicio": 0.0, "fim": 50.0}]}
    pipeline.gravar("ed1", "plano.json", {"modo": "edicao", "edicao": dict(e)})
    pipeline.gravar("ed1", "rostos.json", {"V1": [(t, 2) for t in range(0, 60)]})       # passageiro o tempo todo
    r = noite_auto.aprovar("ed1")
    assert not r["ok"] and "outra pessoa" in r["bloqueio"]
    assert not pipeline.ler("ed1", "plano.json")["edicao"].get("aprovado_pelo_app")
    pipeline.gravar("ed1", "rostos.json", SEM_PASSAGEIRO)
    pipeline.gravar("ed1", "plano.json", {"modo": "edicao", "edicao": dict(e, titulo="Narração do jogo: gol do Brasil")})
    assert "direitos" in noite_auto.aprovar("ed1")["bloqueio"]
    pipeline.gravar("ed1", "plano.json", {"modo": "edicao", "edicao": dict(e)})
    assert noite_auto.aprovar("ed1")["ok"] and pipeline.ler("ed1", "plano.json")["edicao"]["aprovado_pelo_app"]


def _lote_sem_video(nome, cortes, tmp_path):
    from cortes_app import config
    if not config.CONFIG_FILE.exists():   # 1.7.2: PC antigo (o canal do Danilo migrado pede 2 longos)
        config.CONFIG_FILE.write_text(json.dumps({"canais": [{"id": "danilo", "nome": "Danilo"}],
                                                  "canal_padrao": "danilo"}), encoding="utf-8")
    arq = tmp_path / f"{nome}.mp4"
    arq.write_bytes(b"x")
    pipeline.gravar(nome, "lote.json", {"id": nome, "nome": "Lote de teste", "criado": time.time(), "modo": "cortes",
                                        "canal": "danilo", "opcoes": {}, "videos": [{"id": "V1", "caminho": str(arq)}]})
    pipeline.gravar(nome, "plano.json", {"modo": "cortes", "cortes": cortes, "sugestoes": []})
    pipeline.gravar(nome, "rostos.json", SEM_PASSAGEIRO)
    pipeline.status(nome, "revisao", 1.0, "Pronto para revisar")


def _sem_processo(monkeypatch):
    chamadas = []
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a, **k: chamadas.append((a, k)) or 4242)
    monkeypatch.setattr(pipeline, "processo_vivo", lambda pid, criado=None: False)
    monkeypatch.setattr(pipeline, "_criado", lambda pid: 1.0)
    return chamadas


def test_analisar_e_gerar_encadeia(app_isolado, monkeypatch, tmp_path):
    chamadas = _sem_processo(monkeypatch)
    cortes = [_corte(1, 70), _corte(2, 75), _corte(3, 30), _corte(4, 30), _corte(5, 30)]
    _lote_sem_video("lt1", cortes, tmp_path)
    fila.agendar("lt1", "analisar", gerar_depois=True)
    noite = datetime(2026, 12, 17, 1, 30)
    assert fila.processar(noite) == "lt1"
    assert chamadas[-1][0][:2] == ("analisar", "lt1")
    pipeline.status("lt1", "revisao", 1.0, "Pronto")             # a análise terminou
    assert fila.processar(noite) == "lt1"                         # aprova sozinho e gera
    assert chamadas[-1][0][:2] == ("renderizar", "lt1")
    plano = pipeline.ler("lt1", "plano.json")
    assert all(c.get("aprovado_pelo_app") for c in plano["cortes"] if c["aprovado"])
    pipeline.status("lt1", "pronto", 1.0, "Pronto")
    fila.processar(noite)
    rel = fila.para_tela(noite)["relatorio"]
    assert rel and rel["lotes"][0]["lote"] == "lt1" and rel["lotes"][0]["etapa"] == "gerou"
    fila.fechar_relatorio()
    assert fila.para_tela(noite)["relatorio"] is None


def test_analisar_e_gerar_para_no_bloqueio(app_isolado, monkeypatch, tmp_path):
    chamadas = _sem_processo(monkeypatch)
    _lote_sem_video("lt2", [_corte(i, 30) for i in range(1, 6)], tmp_path)     # sem os 2 longos
    fila.agendar("lt2", "analisar", gerar_depois=True)
    noite = datetime(2026, 12, 17, 1, 30)
    fila.processar(noite)
    pipeline.status("lt2", "revisao", 1.0, "Pronto")
    fila.processar(noite)
    assert [c[0][0] for c in chamadas] == ["analisar"]             # não gerou
    t = fila.para_tela(noite)
    assert t["avisos"] and "não gerou" in t["avisos"][0]["texto"] and t["relatorio"]["lotes"][0]["etapa"] == "so_analisou"
    assert not any(c.get("aprovado_pelo_app") for c in pipeline.ler("lt2", "plano.json")["cortes"])


# ---------------------------------------------------------------- fila depois de reinício
def test_perdeu_janela():
    h = "01:00"
    a = datetime(2026, 12, 16, 22, 0).timestamp()
    assert fila.perdeu_janela(a, datetime(2026, 12, 17, 9, 0).timestamp(), h) == 360       # a noite toda
    assert fila.perdeu_janela(a, datetime(2026, 12, 16, 23, 0).timestamp(), h) == 0
    assert fila.perdeu_janela(datetime(2026, 12, 17, 3, 0).timestamp(),
                              datetime(2026, 12, 17, 9, 0).timestamp(), h) == 240         # fechou às 3 h


def test_checar_retomar_e_continuar_agora(app_isolado, monkeypatch, tmp_path):
    chamadas = _sem_processo(monkeypatch)
    _lote_sem_video("lt3", [_corte(1, 70)], tmp_path)
    fila.agendar("lt3", "analisar")
    d = fila._ler()
    d["visto"] = datetime(2026, 12, 16, 22, 0).timestamp()          # o app estava aberto às 22 h e depois não
    fila._gravar(d)
    manha = datetime(2026, 12, 17, 9, 0)
    ret = fila.checar_retomar(manha)
    assert ret and ret["lotes"] == ["Lote de teste"]
    assert fila.para_tela(manha)["retomar"]
    assert fila.processar(manha) is None                           # fora da hora: espera a resposta
    fila.retomar("agora")
    assert fila.para_tela(manha)["retomar"] is None
    assert fila.processar(manha) == "lt3" and chamadas[-1][1] == {"noite": False}


def test_retomar_reenfileira_o_que_morreu(app_isolado, monkeypatch, tmp_path):
    _sem_processo(monkeypatch)
    _lote_sem_video("lt4", [_corte(1, 70)], tmp_path)
    d = fila._ler()
    d["rodando"] = {"lote": "lt4", "pid": 999999, "criado": 1.0, "etapa": "renderizar",
                    "item": {"lote": "lt4", "etapa": "renderizar", "extra": []}}
    d["visto"] = time.time() - 60
    fila._gravar(d)
    pipeline.status("lt4", "renderizando", 0.4, "Gerando")
    st = json.loads((config.LOTES / "lt4" / "status.json").read_text())
    st["pid"] = 999999
    (config.LOTES / "lt4" / "status.json").write_text(json.dumps(st))
    ret = fila.checar_retomar(datetime(2026, 12, 17, 9, 0))
    assert ret is not None and fila.item("lt4")["etapa"] == "renderizar"


def test_hora_da_noite_nao_pergunta(app_isolado, monkeypatch, tmp_path):
    _sem_processo(monkeypatch)
    _lote_sem_video("lt5", [_corte(1, 70)], tmp_path)
    fila.agendar("lt5", "analisar")
    assert fila.checar_retomar(datetime(2026, 12, 17, 2, 0)) is None      # está na hora: a fila só roda


# ---------------------------------------------------------------- abrir com o Windows e diagnóstico
def test_abrir_com_windows_usa_o_appdata_original(monkeypatch, tmp_path):
    from cortes_app import abrir_com_windows as acw
    monkeypatch.setenv("CORTES_APPDATA_ORIGINAL", str(tmp_path / "Roaming"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "app" / "perfil"))
    assert acw.atalho() == tmp_path / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / acw.NOME
    if acw.suportado():
        return
    assert acw.estado() == {"suportado": False, "ligado": False}
    with pytest.raises(ValueError):
        acw.ligar()


def test_diagnostico_tem_pc_e_logs_sem_dados_pessoais(app_isolado, monkeypatch):
    from cortes_app import diagnostico
    (config.DADOS / "app.log").write_text("abrindo\nerro em C:\\Users\\Fulana\\Videos\\x.mp4 sk-ant-abcdefghijklmn\n",
                                          encoding="utf-8")
    t = diagnostico.montar("1.6.2")["texto"]
    assert "--- PC ---" in t and "--- Fim do app.log ---" in t and "atualizacao.log" in t
    assert "Fulana" not in t and "sk-ant-abc" not in t


def test_aberto_pelo_windows_na_hora_conta_60s(app_isolado, monkeypatch, tmp_path):
    chamadas = _sem_processo(monkeypatch)
    _lote_sem_video("lt6", [_corte(1, 70)], tmp_path)
    fila.agendar("lt6", "analisar")
    noite = datetime(2026, 12, 17, 3, 0)
    ret = fila.checar_retomar(noite, ao_ligar=True)
    assert ret and ret["auto_em"] > time.time()
    assert fila.processar(noite) is None and not chamadas            # contagem na tela
    d = fila._ler()
    d["retomar"]["auto_em"] = time.time() - 1                          # ninguém respondeu em 60 s
    fila._gravar(d)
    assert fila.processar(noite) == "lt6" and fila.para_tela(noite)["retomar"] is None


def test_hoje_a_noite_na_contagem_pausa(app_isolado, monkeypatch, tmp_path):
    chamadas = _sem_processo(monkeypatch)
    _lote_sem_video("lt7", [_corte(1, 70)], tmp_path)
    fila.agendar("lt7", "analisar")
    noite = datetime(2026, 12, 17, 3, 0)
    fila.checar_retomar(noite, ao_ligar=True)
    fila.retomar("noite")
    assert fila.processar(noite) is None and not chamadas
    fila.retomar("agora")
    assert fila.processar(noite) == "lt7"


def test_atalho_do_windows_leva_ao_ligar():
    from cortes_app import abrir_com_windows
    import inspect
    assert "--ao-ligar" in inspect.getsource(abrir_com_windows.ligar)


def test_comecar_agora_com_outro_rodando_vai_para_a_frente(app_isolado, monkeypatch, tmp_path):
    chamadas = _sem_processo(monkeypatch)
    vivos = {"pid": 1111}
    monkeypatch.setattr(pipeline, "processo_vivo", lambda pid, criado=None: pid == vivos["pid"])
    _lote_sem_video("la", [_corte(1, 70)], tmp_path)
    _lote_sem_video("lb", [_corte(1, 70)], tmp_path)
    fila.agendar("lb", "analisar")
    d = fila._ler()
    d["rodando"] = {"lote": "la", "pid": 1111, "criado": 1.0, "etapa": "analisar", "gerar_depois": True,
                    "relatar": True, "item": {"lote": "la", "etapa": "analisar", "extra": [], "gerar_depois": True}}
    fila._gravar(d)
    assert fila.comecar_agora("lb") is None and not chamadas
    d = fila._ler()
    assert d["rodando"]["lote"] == "la" and d["itens"][0]["lote"] == "lb" and d["itens"][0]["agora"] is True
    # a primeira termina: o "gerar depois" dela é tratado (vai gerar) antes do lb
    vivos["pid"] = None
    pipeline.status("la", "revisao", 1.0, "Pronto")
    manha = datetime(2026, 12, 17, 15, 0)
    assert fila.processar(manha) == "lb"                               # o lb (agora) começa fora da hora
    t = fila.para_tela(manha)
    assert any(a["lote"] == "la" for a in t["avisos"])                  # o fim do "la" foi tratado (só 1 corte)
    assert t["relatorio"] and any(x["lote"] == "la" for x in t["relatorio"]["lotes"])
    assert chamadas[-1][0][:2] == ("analisar", "lb")
