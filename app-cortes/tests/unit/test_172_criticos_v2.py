"""1.7.2 — correções da 2ª passada dos críticos.

- A1: o inicio.py tira CORTES_ATUALIZANDO do ambiente antes de chamar servidor.preparar_inicio(); a espera de 3 min
  para migrar as chaves (volta segura para a versão anterior) agora chega por parâmetro.
- B1: arquivo de chaves PRESO (OSError: antivírus, backup) não é posto de lado como "ilegível"; tenta de novo e, se
  continuar preso, a gravação falha sem mexer no arquivo.
- B2: erro de rede/5xx ao baixar o versao.sig não vira "não passou na conferência de segurança": a tela diz "não
  consegui verificar agora" e nada é instalado. 404 continua sendo "ausente" (bloqueada).
"""
import base64
import hashlib
import json
import os
import sys
import urllib.error
from pathlib import Path

import pytest

from cortes_app import assinatura, atualizacao, segredos


# ------------------------------------------------------------------------------------------------ A1
class _ServidorFalso:
    def __init__(self, *a, **k):
        self.started = False
        self.should_exit = False

    def run(self):
        return None


def test_inicio_passa_atualizando_para_preparar_inicio(app_isolado, monkeypatch, tmp_path):
    from cortes_app import config, inicio, servidor
    import uvicorn
    chamadas = []
    monkeypatch.setenv("CORTES_ATUALIZANDO", "1")
    monkeypatch.setattr(sys, "argv", ["inicio.py"])
    monkeypatch.setattr(inicio, "preparar_ambiente", lambda: None)
    monkeypatch.setattr(inicio, "preparar_log", lambda: tmp_path / "log.txt")
    monkeypatch.setattr(inicio, "_mutex_unico", lambda: True)
    monkeypatch.setattr(inicio, "_porta_ocupada", lambda: False)
    monkeypatch.setattr(inicio, "_gravar_pid", lambda *a: None)
    monkeypatch.setattr(inicio, "_trocar_nome_antigo", lambda *a: None)
    monkeypatch.setattr(inicio, "aviso", lambda *a, **k: False)
    monkeypatch.setattr(config, "garantir_pastas", lambda: None)
    monkeypatch.setattr(uvicorn, "Server", _ServidorFalso)
    monkeypatch.setattr(uvicorn, "Config", lambda *a, **k: None)
    monkeypatch.setattr(servidor, "preparar_inicio",
                        lambda atualizando=False: chamadas.append((atualizando, os.environ.get("CORTES_ATUALIZANDO"))))
    inicio.main()
    # a variável já saiu do ambiente (os processos filhos não herdam), mas o aviso chegou por parâmetro
    assert chamadas == [(True, None)]


def test_inicio_sem_atualizacao_passa_false(app_isolado, monkeypatch, tmp_path):
    from cortes_app import config, inicio, servidor
    import uvicorn
    chamadas = []
    monkeypatch.delenv("CORTES_ATUALIZANDO", raising=False)
    monkeypatch.setattr(sys, "argv", ["inicio.py"])
    for nome, f in (("preparar_ambiente", lambda: None), ("preparar_log", lambda: tmp_path / "log.txt"),
                    ("_mutex_unico", lambda: True), ("_porta_ocupada", lambda: False),
                    ("_gravar_pid", lambda *a: None), ("_trocar_nome_antigo", lambda *a: None),
                    ("aviso", lambda *a, **k: False)):
        monkeypatch.setattr(inicio, nome, f)
    monkeypatch.setattr(config, "garantir_pastas", lambda: None)
    monkeypatch.setattr(uvicorn, "Server", _ServidorFalso)
    monkeypatch.setattr(uvicorn, "Config", lambda *a, **k: None)
    monkeypatch.setattr(servidor, "preparar_inicio", lambda atualizando=False: chamadas.append(atualizando))
    inicio.main()
    assert chamadas == [False]


@pytest.mark.parametrize("atualizando", [True, False])
def test_preparar_inicio_espera_3_min_so_depois_de_atualizar(app_isolado, monkeypatch, atualizando):
    from cortes_app import servidor
    monkeypatch.delenv("CORTES_ATUALIZANDO", raising=False)
    timers, migrou = [], []

    class Timer:
        def __init__(self, t, f):
            timers.append((t, f))
            self.daemon = False

        def start(self):
            pass

    monkeypatch.setattr(servidor.threading, "Timer", Timer)
    monkeypatch.setattr(servidor, "_migrar_segredos", lambda: migrou.append(1))
    monkeypatch.setattr(servidor.referencias, "semear", lambda: None)
    monkeypatch.setattr(servidor.referencias, "retomar_fila", lambda: None)
    monkeypatch.setattr(servidor.fila, "iniciar_vigia", lambda: None)
    servidor.preparar_inicio(atualizando=atualizando)
    esperas = [t for t, _ in timers]
    if atualizando:
        assert servidor.ESPERA_MIGRAR_ATUALIZANDO in esperas and not migrou
    else:
        assert servidor.ESPERA_MIGRAR_ATUALIZANDO not in esperas
        import time
        for _ in range(50):
            if migrou:
                break
            time.sleep(0.02)
        assert migrou


# ------------------------------------------------------------------------------------------------ B1
CHAVE = "sk-" + "ant-api03-TESTE-preso-1234567890-ABCD"


@pytest.fixture
def isolado(app_isolado, monkeypatch):
    monkeypatch.setattr(atualizacao, "ARQ_CHAVE", app_isolado.raiz / "github_token.txt")
    monkeypatch.setattr(segredos, "ESPERA_LER", 0.0)
    segredos._estado.update(erro=None, migracao=None)
    return app_isolado


def _prender(monkeypatch, vezes: int):
    """O arquivo de chaves dá PermissionError nas `vezes` primeiras leituras (antivírus segurando)."""
    original = Path.read_text
    cont = {"n": 0}

    def ler(self, *a, **k):
        if self.name == segredos.NOME_ARQUIVO and cont["n"] < vezes:
            cont["n"] += 1
            raise PermissionError(13, "arquivo em uso")
        return original(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", ler)
    return cont


def _sobras():
    return sorted(p.name for p in segredos.arquivo().parent.glob(segredos.NOME_ARQUIVO + "*"))


def test_arquivo_preso_um_instante_le_na_segunda_tentativa(isolado, monkeypatch):
    segredos.definir(segredos.ANTHROPIC, CHAVE)
    cont = _prender(monkeypatch, 2)
    segredos.definir(segredos.GITHUB, "github_pat_" + "TESTE-preso-0987654321")
    assert cont["n"] == 2
    assert segredos.ler(segredos.ANTHROPIC) == CHAVE                  # nada se perdeu
    assert _sobras() == [segredos.NOME_ARQUIVO]                         # nenhum .ilegivel-*


@pytest.mark.parametrize("funcao", ["definir", "atualizar", "migrar"])
def test_arquivo_sempre_preso_falha_sem_mexer_no_arquivo(isolado, monkeypatch, funcao):
    segredos.definir(segredos.ANTHROPIC, CHAVE)
    antes = segredos.arquivo().read_bytes()
    if funcao == "migrar":                                              # há texto puro para migrar
        atualizacao.ARQ_CHAVE.write_text("github_pat_" + "TESTE-migrar-123456789", encoding="utf-8")
    with monkeypatch.context() as m:
        _prender(m, 10 ** 6)
        if funcao == "definir":
            with pytest.raises(segredos.ErroArquivoPreso):
                segredos.definir(segredos.GITHUB, "github_pat_" + "TESTE-novo-123456789")
        elif funcao == "atualizar":
            with pytest.raises(segredos.ErroArquivoPreso):
                segredos.atualizar(segredos.VOZ, lambda v: {"x": 1})
        else:
            res = segredos.migrar()
            assert res["erro"] == segredos.MSG_PRESO and not res["migrados"]
            assert atualizacao.ARQ_CHAVE.exists()                       # o texto puro continua valendo
        assert _sobras() == [segredos.NOME_ARQUIVO]
    assert segredos.arquivo().read_bytes() == antes
    assert segredos.ler(segredos.ANTHROPIC) == CHAVE


def test_arquivo_preso_mensagem_propria_na_tela(isolado, monkeypatch):
    segredos.definir(segredos.ANTHROPIC, CHAVE)
    segredos._cache.update(chave=None, dados=None)
    _prender(monkeypatch, 10 ** 6)
    assert segredos.ler_ou_vazio(segredos.ANTHROPIC) is None
    assert segredos.estado()["erro"] == segredos.MSG_PRESO


def test_arquivo_estragado_continua_saindo_do_caminho(isolado):
    segredos.definir(segredos.ANTHROPIC, CHAVE)
    segredos.arquivo().write_text("isto não é json", encoding="utf-8")
    segredos.definir(segredos.ANTHROPIC, CHAVE)
    assert any(".ilegivel-" in n for n in _sobras())
    assert segredos.ler(segredos.ANTHROPIC) == CHAVE


# ------------------------------------------------------------------------------------------------ B2
VJ = {"versao": "1.7.3", "commit": "a" * 40, "data": "2027-01-05", "novidades": ["Exemplo"]}
MANIFESTO = hashlib.sha256(b"manifesto de teste").hexdigest()


class _Resp:
    def __init__(self, dados):
        self._d = dados if isinstance(dados, bytes) else json.dumps(dados).encode()
        self.headers = {}

    def read(self, n=-1):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _servir(monkeypatch, sig_falha):
    def urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "versao.sig" in url:
            if isinstance(sig_falha, int):
                raise urllib.error.HTTPError(url, sig_falha, "erro", {}, None)
            if isinstance(sig_falha, bytes):
                return _Resp(sig_falha)
            raise sig_falha
        return _Resp(VJ)
    monkeypatch.setattr(atualizacao.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(atualizacao, "chave", lambda: "")
    monkeypatch.setattr(atualizacao, "instalada", lambda: {"versao": "1.7.2", "commit": ""})
    atualizacao._cache.update(quando=0.0, dados=None, sig=None)


@pytest.fixture
def popen(monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(atualizacao.subprocess, "Popen", lambda args, **kw: chamadas.append(args))
    monkeypatch.setattr(atualizacao, "RAIZ", tmp_path)
    return chamadas


def _ligar_chaves(monkeypatch):
    semente = os.urandom(32)
    monkeypatch.setattr(assinatura, "CHAVES_PUBLICAS", (base64.b64encode(assinatura.publica_de(semente)).decode(),))


@pytest.mark.parametrize("falha", [urllib.error.URLError("sem internet"), TimeoutError("tempo"), 500, 503, 403])
def test_sig_sem_rede_diz_tente_mais_tarde_e_nao_instala(app_isolado, monkeypatch, popen, falha):
    _ligar_chaves(monkeypatch)
    _servir(monkeypatch, falha)
    info = atualizacao.verificar(forcar=True)
    assert not info["ha_nova"] and not info["bloqueada"]
    assert info["assinatura"]["estado"] == "sem_rede"
    assert "não consegui verificar" in info["erro"] and "tente mais tarde" in info["erro"]
    assert "conferência de segurança" not in info["erro"]
    with pytest.raises(RuntimeError):
        atualizacao.iniciar(8765)
    assert not popen


def test_sig_404_continua_ausente_e_bloqueada(app_isolado, monkeypatch, popen):
    _ligar_chaves(monkeypatch)
    _servir(monkeypatch, 404)
    info = atualizacao.verificar(forcar=True)
    assert not info["ha_nova"] and info["bloqueada"] == "1.7.3"
    assert info["assinatura"]["estado"] == "ausente" and "conferência de segurança" in info["erro"]
    with pytest.raises(RuntimeError):
        atualizacao.iniciar(8765)
    assert not popen


def test_sig_estragado_e_invalido(app_isolado, monkeypatch, popen):
    _ligar_chaves(monkeypatch)
    _servir(monkeypatch, b"<html>nao e json</html>")
    info = atualizacao.verificar(forcar=True)
    assert not info["ha_nova"] and info["bloqueada"] == "1.7.3" and info["assinatura"]["estado"] == "invalida"
    assert not popen


def test_sem_chaves_no_app_erro_de_rede_no_sig_nao_bloqueia(app_isolado, monkeypatch, popen):
    """Transição (app sem chaves públicas): como antes, a assinatura não é exigida, nem quando a rede falha."""
    monkeypatch.setattr(assinatura, "CHAVES_PUBLICAS", ())
    _servir(monkeypatch, urllib.error.URLError("sem internet"))
    info = atualizacao.verificar(forcar=True)
    assert info["ha_nova"] and info["assinatura"]["estado"] == "desligada"
