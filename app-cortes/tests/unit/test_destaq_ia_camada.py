"""Camada de IA (cortes_app/ia) sem chave e sem internet: servidor HTTP falso em 127.0.0.1 e um `claude` falso.

O `claude` falso é um script Python apontado por CORTES_CLAUDE. No Windows o Popen não abre .py direto: ali os testes
da assinatura são pulados (o jeito seria um .cmd ao lado, "@python claude_falso.py %*"). O `claude` de verdade NUNCA é
chamado, e nenhum teste usa login ou chave desta máquina.
"""
import copy
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from cortes_app import config, ditado, ia, pedido, selecionar
from cortes_app.ia import claude, compat, esquema, filtro, provedores, uso

CHAVE = "-".join(["sk", "ant", "teste", "0" * 12])       # falsa, montada na hora
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["ok"], "properties": {"ok": {"type": "string"}}}
so_posix = pytest.mark.skipif(os.name == "nt", reason="o claude falso é um script com #!")


# ---------------------------------------------------------------- servidor falso (Anthropic e formato OpenAI)
class Falso(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Mao)
        self.cenario, self.pedidos, self.modelo = "ok", [], ""
        self.entrada, self.saida, self.resposta = 1000, 50, {"ok": "sim"}
        self.solta, self.caiu = threading.Event(), threading.Event()

    @property
    def base(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


class _Mao(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, status, d, **cab):
        b = json.dumps(d).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b)))
        for k, v in cab.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(b)

    def _parado(self):
        """Fica mudo até o outro lado desligar (ou o teste acabar)."""
        self.connection.settimeout(0.05)
        while not self.server.solta.is_set():
            try:
                if self.connection.recv(1) == b"":
                    self.server.caiu.set()
                    return
            except TimeoutError:
                continue
            except OSError:
                self.server.caiu.set()
                return

    def do_POST(self):
        s, corpo = self.server, self.rfile.read(int(self.headers.get("content-length") or 0))
        # nunca guarda o valor do login, só se veio
        tem = bool(self.headers.get("authorization") or self.headers.get("x-api-key"))
        s.pedidos.append({"rota": self.path.split("?")[0], "corpo": json.loads(corpo or b"{}"), "login": tem})
        c = s.cenario
        if c == "desvio":
            self.send_response(307)
            self.send_header("location", s.base + "/outro/lugar")
            self.send_header("content-length", "0")
            self.end_headers()
        elif c == "mudo":
            self._parado()
        elif c.isdigit():
            extra = {"retry_after": "7"} if c == "429" else {"x_should_retry": "false"}
            self._json(int(c), {"type": "error", "error": {"type": "x", "message": "erro falso"}}, x_should_retry="false",
                       **{k: v for k, v in extra.items() if k == "retry_after"})
        elif c == "teto_conta":
            self._json(429, {"type": "error", "error": {"type": "rate_limit_error", "message": "x", "details": {
                "error_code": "enforced_spend_limit_reached"}}}, x_should_retry="false")
        elif "chat/completions" in self.path:
            self._openai(c)
        else:
            self._sse(c)

    def _openai(self, c):
        s = self.server
        if c == "enorme":
            return self._json(200, {"x": "a" * 2_100_000})
        texto = "não é json" if c == "invalido" else json.dumps(s.resposta)
        self._json(200, {"model": "local-7b", "usage": {"prompt_tokens": 10, "completion_tokens": 5}, "choices": [
            {"finish_reason": "length" if c == "cortado" else "stop",
             "message": {"content": texto, "refusal": "não" if c == "recusa" else None}}]})

    def _sse(self, c):
        s = self.server
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        quem = s.modelo or s.pedidos[-1]["corpo"]["model"]
        self._ev("message_start", message={"id": "msg_1", "type": "message", "role": "assistant", "model": quem,
                                           "content": [], "stop_reason": None, "stop_sequence": None,
                                           "usage": {"input_tokens": s.entrada, "output_tokens": 1}})
        if c == "lento":
            return self._parado()
        if c in ("cheio_no_meio", "caiu_no_meio"):
            self._ev("content_block_start", index=0, content_block={"type": "text", "text": ""})
            self._ev("content_block_delta", index=0, delta={"type": "text_delta", "text": '{"ok": "' + "palavra " * 100})
            if c == "cheio_no_meio":
                self._ev("error", error={"type": "overloaded_error", "message": "Overloaded"})
            return
        texto = {"invalido": "não é json", "cortado": '{"ok": "si'}.get(c, json.dumps(s.resposta))
        self._ev("content_block_start", index=0, content_block={"type": "text", "text": ""})
        self._ev("content_block_delta", index=0, delta={"type": "text_delta", "text": texto})
        self._ev("content_block_stop", index=0)
        fim = {"recusa": "refusal", "cortado": "max_tokens", "fora": "schema_enforcement_failed"}.get(c, "end_turn")
        u = {"output_tokens": s.saida}
        if c == "reserva":
            volta = {"cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
            u["iterations"] = [dict(volta, type="message", model="claude-opus-5-5", input_tokens=1000, output_tokens=10),
                               dict(volta, type="fallback_message", model="claude-opus-4-8", input_tokens=1000,
                                    output_tokens=50)]
        self._ev("message_delta", delta={"stop_reason": fim, "stop_sequence": None}, usage=u)
        self._ev("message_stop")

    def _ev(self, tipo, **d):
        self.wfile.write(f"event: {tipo}\ndata: {json.dumps(dict(d, type=tipo))}\n\n".encode())
        self.wfile.flush()


@pytest.fixture
def servidor(app_isolado, monkeypatch):
    claude.aquecer()                                      # carregar o SDK (1 a 3 s) não entra no relógio dos testes
    s = Falso()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    for k in list(os.environ):                            # nada do ambiente desta máquina entra no teste
        if k.startswith(("ANTHROPIC_", "CLAUDE_")) or k.lower().endswith("_proxy"):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", s.base)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(app_isolado.raiz / "sem_login"))
    monkeypatch.delenv("CORTES_SIMULAR", raising=False)
    yield s
    s.solta.set()
    s.shutdown()
    s.server_close()


def cfg_api(**k):
    return {"acesso_claude": "api", "anthropic_api_key": CHAVE, "modelo_claude": "claude-opus-5-5", **k}


def cfg_local(s, **k):
    return {"acesso_claude": "offline", "ia_chat": {"provedor": "local", "base": s.base + "/v1", "modelo": "m"}, **k}


def registros():
    arq = config.DADOS / "uso_ia.json"
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []


def chama(cfg, **k):
    return ia.chamar(cfg, "sistema", "pedido", SCHEMA, **{"origem": "chat", "limite_s": 20, "max_tokens": 2000, **k})


# ---------------------------------------------------------------- chave
def test_chave_ok_no_chat_vai_com_haiku_sem_reserva_e_registra_origem(servidor):
    r = chama(cfg_api())
    assert r.dados == {"ok": "sim"} and r.modelo == "claude-haiku-5-5" and r.via == "api"
    corpo = servidor.pedidos[0]["corpo"]
    assert servidor.pedidos[0]["login"] and corpo["max_tokens"] == 2000 and "fallbacks" not in corpo
    assert corpo["output_config"]["format"]["schema"] == SCHEMA and "cache_control" not in json.dumps(corpo)
    d = registros()
    assert len(d) == 1 and d[0]["origem"] == "chat" and d[0]["entrada"] == 1000 and d[0]["saida"] == 50
    assert d[0]["usd"] == pytest.approx((1000 * 0.10 + 50 * 0.50) / 1e6)


def test_lote_continua_com_opus_reserva_e_cache(servidor):
    assert selecionar.chamar_claude(cfg_api(), "s", "p", SCHEMA) == {"ok": "sim"}
    corpo = servidor.pedidos[0]["corpo"]
    assert corpo["model"] == "claude-opus-5-5" and corpo["fallbacks"] == "default" and corpo["max_tokens"] == 16000
    assert corpo["system"][0]["cache_control"] == {"type": "ephemeral"} and registros()[0]["origem"] == "lote"


@pytest.mark.parametrize("cenario, codigo", [("401", "sem_login"), ("403", "sem_login"), ("402", "limite"),
                                             ("429", "ocupado"), ("529", "ocupado"), ("500", "ocupado"), ("404", "falhou"),
                                             ("teto_conta", "limite"), ("recusa", "recusa"), ("cortado", "cortado"),
                                             ("invalido", "formato"), ("fora", "formato")])
def test_erros_da_chave_viram_codigos(servidor, cenario, codigo):
    servidor.cenario = cenario
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api())
    assert e.value.codigo == codigo and isinstance(e.value, RuntimeError)
    assert CHAVE not in str(e.value)
    if cenario == "429":
        assert e.value.tentar_em_s == 7
    # recusou, cortou ou saiu do formato depois de responder: foi cobrado, então conta
    assert len(registros()) == (1 if cenario in ("recusa", "cortado", "invalido", "fora") else 0)


def test_sem_chave_nenhuma_e_sem_rede(servidor, monkeypatch):
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(anthropic_api_key=""))
    assert e.value.codigo == "sem_login" and not servidor.pedidos
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api())
    assert e.value.codigo == "sem_rede"


@pytest.mark.parametrize("cenario", ["lento", "mudo"])
def test_cancelar_no_meio_solta_o_soquete_da_chave(servidor, cenario):
    """"lento": a resposta começou e parou. "mudo": nem o cabeçalho chegou."""
    servidor.cenario, ev = cenario, threading.Event()
    threading.Timer(0.8, ev.set).start()
    t = time.monotonic()
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(), cancelar=ev)
    assert e.value.codigo == "cancelado" and time.monotonic() - t < 3
    assert servidor.caiu.wait(3), "a conexão continuou aberta depois do cancelar"
    if cenario == "lento":                                # a entrada já tinha sido contada: entra no gasto
        assert registros()[0]["entrada"] == 1000


def test_relogio_proprio_na_chave(servidor):
    servidor.cenario, t = "mudo", time.monotonic()
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(), limite_s=1.0)
    assert e.value.codigo == "demorou" and time.monotonic() - t < 3 and servidor.caiu.wait(3)


# ---------------------------------------------------------------- custo
def test_preco_pelo_modelo_que_respondeu_e_por_tentativa(servidor):
    servidor.modelo = "claude-opus-4-8"
    r = ia.chamar(cfg_api(), "s", "p", SCHEMA)
    assert r.modelo == "claude-opus-4-8" and r.usd == pytest.approx((1000 * 5 + 50 * 25) / 1e6)
    servidor.cenario = "reserva"
    r = ia.chamar(cfg_api(), "s", "p", SCHEMA)
    assert r.usd == pytest.approx((1000 * 4 + 10 * 20 + 1000 * 5 + 50 * 25) / 1e6)
    assert registros()[-1]["modelo"] == "claude-opus-4-8"


def test_haiku_acima_de_100_mil_tokens_custa_cinco_vezes_mais():
    assert uso.custo("claude-haiku-5-5", 100_000, 1000) == pytest.approx(0.0105)
    assert uso.custo("claude-haiku-5-5", 100_001, 1000) == pytest.approx(0.0525, abs=1e-5)
    assert uso.custo("claude-opus-5-5", 200_000, 0) == pytest.approx(0.8)
    # lote de 6 h com crítico: cada chamada é medida sozinha
    longo = next(m for m in uso.estimar_custo(480) if "haiku" in m["modelo"])
    barato = (longo["tokens_entrada"] * 0.10 + longo["tokens_saida"] * 0.50) / 1e6
    assert longo["usd"] == pytest.approx(5 * barato, abs=1e-4)


@pytest.mark.parametrize("modelo", list(uso.PRECOS))
@pytest.mark.parametrize("letras", [500, 5_000, 41_000, 240_000, 900_000])
def test_o_maximo_estimado_nunca_e_menor_que_o_real(modelo, letras):
    e = ia.estimar(modelo, letras, 2000)
    assert e["usd"] <= e["usd_max"]
    for por_token in (1.75, 2.45, 3.5):                   # texto denso, transcrição real, texto solto
        assert uso.custo(modelo, 0, 2000, escrita=int(letras / por_token)) <= e["usd_max"]


def test_teto_recusa_antes_de_chamar(servidor):
    uso.registrar_uso("claude-opus-5-5", 0, 0, 0.9995, "api")
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(limite_mensal_usd=1.0))
    assert e.value.codigo == "teto" and not servidor.pedidos
    assert chama(cfg_api(limite_mensal_usd=1.01)).dados == {"ok": "sim"}      # cabe: chama


def test_cinco_chamadas_juntas_nao_furam_o_teto(servidor):
    servidor.saida = 2000
    maximo = ia.estimar("claude-haiku-5-5", ia.contar_letras("sistema", "pedido", SCHEMA), 2000)["usd_max"]
    res = []

    def uma():
        try:
            res.append(chama(cfg_api(limite_mensal_usd=maximo * 1.2)).via)
        except ia.ErroIA as e:
            res.append(e.codigo)
    ts = [threading.Thread(target=uma) for _ in range(5)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert uso.uso_do_mes()["usd_api"] <= maximo * 1.2 and res.count("api") == len(servidor.pedidos) >= 1
    assert json.loads(uso._reservas().read_text()) == []                      # ninguém deixou reserva presa


def test_reserva_solta_no_erro_e_vence_sozinha(servidor):
    servidor.cenario = "401"
    with pytest.raises(ia.ErroIA):
        chama(cfg_api(limite_mensal_usd=1.0))
    assert json.loads(uso._reservas().read_text()) == []
    uso._reservas().write_text(json.dumps([{"id": "caiu", "usd": 0.99, "ate": time.time() + 60}]))
    servidor.cenario = "ok"
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(limite_mensal_usd=1.0, ia_chat={"modelo": "claude-opus-5-5"}))
    assert e.value.codigo == "teto" and "andamento" in str(e.value)
    uso._reservas().write_text(json.dumps([{"id": "caiu", "usd": 0.99, "ate": time.time() - 1}]))
    assert chama(cfg_api(limite_mensal_usd=1.0)).via == "api"


@pytest.mark.parametrize("escrito, vale", [("10,00", 10.0), ("US$ 10", 10.0), ("0,01", 0.01), ("1.000,50", 1000.5), ("10.5", 10.5),
                                           (7, 7.0), ("", 0.0), (None, 0.0), (0, 0.0), ("0", 0.0)])
def test_limite_escrito_de_qualquer_jeito(escrito, vale):
    assert uso.ler_limite(escrito) == vale


def test_lote_normal_cabe_no_teto(servidor):
    """Edição de 1 h no Opus com 1 dólar livre: o pior caso (US$ 1,72) não cabe, o que um lote gasta (0,23) cabe."""
    texto, livre = "a" * 47_000, 1.0
    pior = ia.estimar("claude-opus-5-5", len(texto), 32000)["usd_max"]
    assert pior > 1.5
    assert ia.chamar(cfg_api(limite_mensal_usd=livre), "s", texto, SCHEMA, max_tokens=32000).dados == {"ok": "sim"}
    with pytest.raises(ia.ErroIA) as e:                                      # nem 2,5 vezes o típico: não vai
        ia.chamar(cfg_api(limite_mensal_usd=0.4), "s", texto, SCHEMA, max_tokens=32000)
    assert e.value.codigo == "teto"
    with pytest.raises(ia.ErroIA):                                            # no chat continua o máximo
        chama(cfg_api(limite_mensal_usd=livre, ia_chat={"modelo": "claude-opus-5-5"}), max_tokens=32000)


def test_trava_de_processo_morto_nao_segura_ninguem(app_isolado):
    (config.DADOS / "uso_ia.json.trava").write_text("morto")
    cod = ("import sys, os; from pathlib import Path; from cortes_app import config; from cortes_app.ia import uso\n"
           "config.DADOS = Path(sys.argv[1]); uso._Trava().__enter__(); uso.config.gravar_atomico(config.DADOS / 'ja', 'x')\n"
           "import time; time.sleep(float(sys.argv[2])); os._exit(9)")
    subprocess.run([sys.executable, "-c", cod, str(config.DADOS), "0"], cwd=str(config.BASE))
    t = time.monotonic()
    assert uso.reservar({"limite_mensal_usd": 1}, 0.1) and time.monotonic() - t < 1


def test_cancelar_na_espera_da_trava_nao_envia_nada(servidor):
    ev = threading.Event()
    with uso._Trava():
        threading.Timer(0.5, ev.set).start()
        t = time.monotonic()
        with pytest.raises(ia.ErroIA) as e:
            chama(cfg_api(limite_mensal_usd=1), cancelar=ev)
        assert e.value.codigo == "cancelado" and time.monotonic() - t < 1.5
        t = time.monotonic()
        with pytest.raises(ia.ErroIA) as e:                                   # sem cancelar: 5 s no chat, e não gasta
            chama(cfg_api(limite_mensal_usd=1))
        assert e.value.codigo == "teto" and time.monotonic() - t < 7
    assert not servidor.pedidos


def test_cancelado_depois_de_reservar_nao_envia(servidor, monkeypatch):
    ev, original = threading.Event(), uso.reservar
    monkeypatch.setattr(uso, "reservar", lambda *a, **k: (original(*a, **k), ev.set())[0])
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(limite_mensal_usd=1), cancelar=ev)
    assert e.value.codigo == "cancelado" and not servidor.pedidos and json.loads(uso._reservas().read_text()) == []


def test_registro_com_a_trava_presa_nao_segura_nem_se_perde(app_isolado, monkeypatch):
    preso = uso._Trava().__enter__()
    try:
        t = time.monotonic()
        uso.registrar_uso("claude-opus-5-5", 0, 0, 1.5, "api")
        assert 1.5 < time.monotonic() - t < 3 and uso.uso_do_mes()["usd_api"] == 0
        # com a trava ainda presa: depois de solta, a gravação pode terminar antes de alguém olhar
        fundo = [x for x in threading.enumerate() if x.name == "ia-registro"]
    finally:
        preso.__exit__()
    assert fundo and not fundo[0].daemon
    fundo[0].join(5)
    assert uso.uso_do_mes()["usd_api"] == 1.5 and uso.uso_do_mes()["chamadas"] == 1


@pytest.mark.parametrize("fala, nome", [
    ("buscar a Vitória Souza", "Souza"), ("buscar a Vitória da Silva", "Silva"), ("buscar a Rosa da portaria", "Rosa"),
    ("desembarque de Matias", "Matias"), ("buscar o Zé", "Zé"), ("meu zap é 2023 2024", "2023")])
def test_tirar_alarme_falso_nao_solta_nome_de_pessoa(fala, nome):
    assert nome not in filtro.Filtro().esconder(fala)


def test_limite_em_duvida_diz_como_escrever():
    with pytest.raises(ia.ErroIA, match="Escreva 1000 ou 1,00"):
        uso.ler_limite("1.000")


def test_reserva_de_processo_morto_e_devolvida(app_isolado):
    cod = ("import sys, os, time; from pathlib import Path; from cortes_app import config; from cortes_app.ia import uso\n"
           "config.DADOS = Path(sys.argv[1]); uso.reservar({'limite_mensal_usd': 1}, 0.8); print('ok', flush=True)\n"
           "time.sleep(60)")
    p = subprocess.Popen([sys.executable, "-c", cod, str(config.DADOS)], cwd=str(config.BASE), stdout=subprocess.PIPE)
    try:
        assert p.stdout.readline().strip() == b"ok"
        with pytest.raises(ia.ErroIA):                                        # vivo: o dinheiro dele está separado
            uso.reservar({"limite_mensal_usd": 1}, 0.8)
    finally:
        p.kill()
        p.wait()
        p.stdout.close()
    assert uso.reservar({"limite_mensal_usd": 1}, 0.8)


def test_reserva_com_numero_de_processo_reaproveitado_ou_eterna(app_isolado):
    from cortes_app.ia import processo
    eu = os.getpid()
    assert processo.morreu(eu, "outra marca") and not processo.morreu(eu, processo.inicio(eu)) and not processo.morreu(eu, None)
    uso._reservas().write_text(json.dumps([{"id": "a", "usd": 0.9, "ate": 1e300}, {"id": "b", "usd": 0.9, "ate": 9e9, "pid": eu,
                                                                                  "inicio": "outra marca"}, "lixo"]))
    vivas = uso._reservas_vivas()
    assert [r["id"] for r in vivas] == ["a"] and vivas[0]["ate"] <= time.time() + 7200


def test_arquivo_de_gastos_apagado_ou_com_texto(servidor):
    uso.registrar_uso("claude-opus-5-5", 0, 0, 5.0, "api")
    uso._arquivo_uso().unlink()
    assert uso.uso_do_mes()["usd_api"] == 5.0
    with pytest.raises(ia.ErroIA):
        chama(cfg_api(limite_mensal_usd=5))
    mes = time.strftime("%Y-%m")
    uso._arquivo_uso().write_text(json.dumps([{"mes": mes, "usd": "50", "via": "api"}, {"mes": mes, "usd": "?", "via": "api",
                                              "modelo": "claude-opus-5-5", "entrada": 1_000_000, "saida": 0}]))
    assert uso.uso_do_mes()["usd_api"] == 54.0


def test_erro_no_meio_da_resposta_e_ocupado_e_conta(servidor):
    servidor.cenario = "cheio_no_meio"
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api())
    assert e.value.codigo == "ocupado" and registros()[0]["entrada"] == 1000 and len(servidor.pedidos) == 1
    servidor.cenario = "caiu_no_meio"
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api())
    assert e.value.codigo == "sem_rede" and registros()[1]["saida"] > 100


@pytest.mark.parametrize("ruim", ["1.000", float("nan"), "nan", -1, "dez", "10,0,0", float("inf"), True, [10]])
def test_limite_que_nao_da_para_entender_nao_gasta(servidor, ruim):
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(limite_mensal_usd=ruim))
    assert e.value.codigo == "teto" and "limite" in str(e.value) and not servidor.pedidos


@pytest.mark.parametrize("lixo", ["{estragado", "{}", "", "[[["])
def test_arquivo_de_gastos_estragado(servidor, lixo):
    uso.registrar_uso("claude-opus-5-5", 0, 0, 5.0, "api")
    uso._arquivo_uso().write_text(lixo)
    assert uso.uso_do_mes()["usd_api"] == 5.0                                 # a cópia segura a conta
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(limite_mensal_usd=5.0))
    assert e.value.codigo == "teto" and not servidor.pedidos
    chama(cfg_api())                                                          # e volta a registrar
    assert uso.uso_do_mes()["chamadas"] == 2 and list(config.DADOS.glob("uso_ia.estragado-*"))


def test_sem_nem_a_copia_nao_gasta_calado(servidor):
    uso._arquivo_uso().write_text("{estragado")
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(limite_mensal_usd=5.0))
    assert "perdi a conta" in str(e.value) and not servidor.pedidos


def test_gasto_nan_nao_zera_a_conta(app_isolado):
    mes = time.strftime("%Y-%m")
    uso._arquivo_uso().write_text(f'[{{"mes":"{mes}","usd":NaN,"via":"api"}},{{"mes":"{mes}","usd":50,"via":"api"}},7]')
    assert uso.uso_do_mes()["usd_api"] == 50.0


@pytest.mark.parametrize("modelo", ["claude-opus-5-5", "claude-sonnet-5-5"])
def test_maximo_conta_a_tentativa_da_reserva(modelo):
    e = ia.estimar(modelo, 2500, 16000)
    assert e["usd_max"] >= uso.custo(modelo, 1000, 16000) + uso.custo("claude-opus-4-8", 1000, 16000)
    assert ia.estimar("claude-haiku-5-5", 2500, 16000)["usd_max"] < 0.01      # sem reserva


# ---------------------------------------------------------------- repetição
@pytest.mark.parametrize("cenario", ["mudo", "lento"])
@pytest.mark.parametrize("origem", ["chat", "lote"])
def test_parar_nunca_pede_de_novo_e_fica_registrado(servidor, cenario, origem):
    servidor.cenario = cenario
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(), limite_s=0.8, origem=origem)
    assert e.value.codigo == "demorou"
    time.sleep(2.5)                                                           # o SDK repetia depois de ~0,5 a 2 s
    d = registros()
    assert len(servidor.pedidos) == 1 and len(d) == 1 and d[0]["usd"] > 0 and d[0]["origem"] == origem
    assert d[0].get("estimado", False) is (cenario == "mudo")
    assert not [t for t in threading.enumerate() if t.name == "ia-chamada"]


def test_cancelar_na_espera_da_repeticao(servidor, monkeypatch):
    servidor.cenario, ev = "429", threading.Event()
    monkeypatch.setattr(claude, "_vale_repetir", lambda e: True)
    monkeypatch.setattr(claude, "_espera", lambda e: 4)
    threading.Timer(0.6, ev.set).start()
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(), cancelar=ev)
    time.sleep(0.5)
    assert e.value.codigo == "cancelado" and len(servidor.pedidos) == 1 and not registros()      # recusado: não cobrou


def test_repete_o_que_o_servidor_recusou(servidor, monkeypatch):
    monkeypatch.setattr(claude, "_vale_repetir", lambda e: True)
    monkeypatch.setattr(claude, "_espera", lambda e: 0.01)
    servidor.cenario = "529"
    for origem, vezes in (("chat", 2), ("lote", 3)):
        servidor.pedidos.clear()
        with pytest.raises(ia.ErroIA) as e:
            chama(cfg_api(), origem=origem)
        assert e.value.codigo == "ocupado" and len(servidor.pedidos) == vezes


def test_uso_do_mes_soma_toda_via_paga(app_isolado):
    for via, usd in (("api", 1.0), ("outra_paga", 2.0), ("assinatura", 4.0), ("local", 8.0)):
        uso.registrar_uso("m", 1, 1, usd, via, origem="chat")
    d = selecionar.uso_do_mes()
    assert d["usd_api"] == 3.0 and d["usd_assinatura_equivalente"] == 4.0 and d["chamadas"] == 4


def test_custo_escrito_para_leigo():
    assert uso.texto_custo(0.0012) == "menos de 1 centavo de dólar"
    assert uso.texto_custo(0.0312) == "uns 4 centavos de dólar"
    assert uso.texto_custo(1.5) == "uns US$ 1,50"
    assert "plano" in uso.texto_custo(0.5, "assinatura")


# ---------------------------------------------------------------- assinatura (claude falso)
CLAUDE_FALSO = '''#!{py}
import json, os, sys, subprocess, time
from pathlib import Path
pasta = Path({pasta!r})
cen = (pasta / "cenario").read_text()
args = sys.argv[1:]
sis = Path(args[args.index("--system-prompt-file") + 1]).read_text(encoding="utf-8")
ent = sys.stdin.buffer.read().decode("utf-8")
(pasta / "visto.json").write_text(json.dumps({{"args": args, "env": dict(os.environ), "sistema": sis, "entrada": ent}}))
if cen == "mudo":
    f = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    (pasta / "pids").write_text(f"{{os.getpid()}} {{f.pid}}")
    time.sleep(60)
d = {{"type": "result", "subtype": "success", "is_error": False, "result": "", "total_cost_usd": 0.01,
     "usage": {{"input_tokens": 100, "cache_read_input_tokens": 20, "output_tokens": 30}},
     "modelUsage": {{"claude-haiku-5-5": {{"outputTokens": 2}}, "claude-opus-5-5": {{"outputTokens": 28}}}}}}
erros = {{
  "401": dict(is_error=True, api_error_status=401, result="Please run /login"),
  "passageiro": dict(is_error=True, api_error_status=429, result="Server is temporarily limiting requests (not your usage limit)"),
  "plano": dict(is_error=True, api_error_status=429, result="Claude usage limit reached. Your limit will reset at 5pm"),
  "cheio": dict(is_error=True, api_error_status=529, result="Overloaded"),
  "formato": dict(is_error=True, terminal_reason="structured_output_retry_exhausted"),
  "cortado": dict(is_error=True, result="response exceeded the 2000 output token maximum"),
  "sem_rede": dict(is_error=True, result="Connection error."),
  "ok": dict(structured_output={{"ok": "sim", "a_mais": 1}}),
  "solto": dict(result='```json\\n{{"ok": "solto"}}\\n```'),
  "solto_errado": dict(result='{{"outra": 1}}'),
  "conversa": dict(result="Claro! Vou fazer.")}}
if cen in ("u2028", "nel"):
    d["structured_output"] = {{"ok": "a" + ("\\u2028" if cen == "u2028" else "\\x85") + "b"}}
    sys.stdout.buffer.write(json.dumps(d, ensure_ascii=False).encode("utf-8")); sys.exit(0)
if cen == "depois":
    print(json.dumps(dict(d, structured_output={{"ok": "sim"}}))); print("Update available: 2.2.0"); sys.exit(0)
if cen == "fundo":
    print('{{"type":"result","structured_output":' + '{{"ok":' * 20000 + '1' + '}}' * 20000 + '}}'); sys.exit(0)
if cen == "tipos":
    d.update(structured_output={{"ok": "sim"}}, usage={{"input_tokens": "muitos", "output_tokens": None}}, total_cost_usd="caro",
             modelUsage={{"a": {{"outputTokens": "x"}}, "b": {{"outputTokens": 3}}, "c": 5}})
    print(json.dumps(d)); sys.exit(0)
if cen == "enxurrada":
    while True: sys.stdout.buffer.write(b"z" * 1000000)
if cen == "neto":
    f = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    (pasta / "pids").write_text(f"{{os.getpid()}} {{f.pid}}")
    print(json.dumps(dict(d, structured_output={{"ok": "sim"}}))); sys.exit(0)
if cen == "vaza":
    print(json.dumps(dict(d, is_error=True, result="ENOENT C:\\\\Users\\\\Fulana\\\\x " + "-".join(["sk", "ant", "abc12345678"])))); sys.exit(1)
d.update(erros[cen])
print("aviso qualquer")
print(json.dumps(d))
sys.exit(1 if d["is_error"] else 0)
'''


@pytest.fixture
def claude_falso(app_isolado, monkeypatch):
    pasta = app_isolado.raiz / "claude é falso"            # acento e espaço no caminho
    pasta.mkdir()
    exe = pasta / "claude"
    exe.write_text(CLAUDE_FALSO.format(py=sys.executable, pasta=str(pasta)), encoding="utf-8")
    exe.chmod(0o755)
    monkeypatch.setenv("CORTES_CLAUDE", str(exe))
    monkeypatch.delenv("CORTES_SIMULAR", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", CHAVE)         # como num Windows com a chave no ambiente
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", CHAVE)
    monkeypatch.setenv("CLAUDE_CODE_USE_BEDROCK", "1")

    class C:
        def cenario(self, nome):
            (pasta / "cenario").write_text(nome)

        def visto(self):
            return json.loads((pasta / "visto.json").read_text(encoding="utf-8"))
        pids = property(lambda self: [int(x) for x in (pasta / "pids").read_text().split()])
    c = C()
    c.cenario("ok")
    # garantia: se o falso não for achado, o teste para em vez de abrir o programa de verdade
    assert claude.caminho_claude_code({}) == str(exe)
    return c


ASSINATURA = {"acesso_claude": "assinatura", "modelo_claude": "claude-opus-5-5"}


@so_posix
def test_assinatura_sem_chave_no_ambiente_e_fechada(claude_falso):
    r = chama(ASSINATURA)
    v = claude_falso.visto()
    assert r.dados == {"ok": "sim"} and r.via == "assinatura" and r.modelo == "claude-opus-5-5"
    assert CHAVE not in json.dumps(v)                                        # nem no ambiente, nem nos argumentos
    assert not {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK"} & set(v["env"])
    for k, x in {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
                 "CLAUDE_CODE_DISABLE_ENVIRONMENT_INFO": "1", "CLAUDE_CODE_MAX_RETRIES": "1",
                 "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "2000"}.items():
        assert v["env"][k] == x
    a = v["args"]
    assert "--strict-mcp-config" in a and a[a.index("--tools") + 1] == "" and v["entrada"] == "pedido"
    assert a[a.index("--model") + 1] == "claude-haiku-5-5"                   # chat: o barato, de fábrica
    d = registros()[0]
    assert d["via"] == "assinatura" and d["origem"] == "chat" and d["entrada"] == 120 and uso.uso_do_mes()["usd_api"] == 0
    assert not list((config.DADOS / "claude_trabalho").iterdir())            # nada sobra na pasta de trabalho


@so_posix
def test_assinatura_no_lote_mantem_modelo_e_da_folga(claude_falso):
    assert selecionar.chamar_claude(ASSINATURA, "s", "p", SCHEMA) == {"ok": "sim"}
    v = claude_falso.visto()
    assert v["args"][v["args"].index("--model") + 1] == "claude-opus-5-5"
    assert v["env"]["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == "32000" and "MAX_STRUCTURED_OUTPUT_RETRIES" not in v["env"]
    img = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AAAA"}},
           {"type": "text", "text": "avalie"}]
    selecionar.chamar_claude(ASSINATURA, "s", img, SCHEMA)
    v = claude_falso.visto()
    assert v["args"][v["args"].index("--tools") + 1] == "Read" and "imagem_0.jpg" in v["entrada"]
    assert "CLAUDE_CODE_DISABLE_ENVIRONMENT_INFO" not in v["env"]


@so_posix
@pytest.mark.parametrize("cenario, codigo", [("401", "sem_login"), ("passageiro", "ocupado"), ("plano", "limite"),
                                             ("cheio", "ocupado"), ("formato", "formato"), ("cortado", "cortado"),
                                             ("sem_rede", "sem_rede"), ("solto_errado", "formato"),
                                             ("conversa", "formato")])
def test_erros_da_assinatura(claude_falso, cenario, codigo):
    claude_falso.cenario(cenario)
    with pytest.raises(ia.ErroIA) as e:
        chama(ASSINATURA)
    assert e.value.codigo == codigo


@so_posix
def test_texto_solto_no_formato_certo_e_aceito(claude_falso):
    claude_falso.cenario("solto")
    assert chama(ASSINATURA).dados == {"ok": "solto"}


@so_posix
@pytest.mark.parametrize("cenario, texto", [("u2028", "a\u2028b"), ("nel", "a\x85b"), ("depois", "sim"), ("tipos", "sim")])
def test_saida_estranha_do_claude_e_lida(claude_falso, cenario, texto):
    claude_falso.cenario(cenario)
    assert chama(ASSINATURA).dados == {"ok": texto} and len(registros()) == 1


@so_posix
def test_json_fundo_demais_e_erro_de_formato(claude_falso):
    claude_falso.cenario("fundo")
    with pytest.raises(ia.ErroIA) as e:
        chama(ASSINATURA)
    assert e.value.codigo == "formato"


def test_erro_cru_de_provedor_vira_erroia(servidor, monkeypatch):
    monkeypatch.setattr(claude, "chave", lambda *a, **k: 1 / 0)
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_api(limite_mensal_usd=5))
    assert e.value.codigo == "falhou" and json.loads(uso._reservas().read_text()) == []


@so_posix
def test_mensagem_de_erro_nao_mostra_caminho_nem_chave(claude_falso):
    claude_falso.cenario("vaza")
    with pytest.raises(ia.ErroIA) as e:
        chama(ASSINATURA)
    assert "•••" in str(e.value) and "Fulana" not in str(e.value) and "abc123" not in str(e.value)


@so_posix
def test_saida_sem_fim_nao_enche_a_memoria(claude_falso):
    import resource
    claude_falso.cenario("enxurrada")
    antes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with pytest.raises(ia.ErroIA) as e:
        chama(ASSINATURA, limite_s=2)
    assert e.value.codigo == "demorou" and resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - antes < 150_000      # KB


@so_posix
def test_filho_esquecido_nao_segura_a_resposta_e_morre(claude_falso):
    claude_falso.cenario("neto")
    t = time.monotonic()
    assert chama(ASSINATURA).dados == {"ok": "sim"} and time.monotonic() - t < 4
    time.sleep(0.2)
    assert not _vivo(claude_falso.pids[1])


@so_posix
def test_limpa_so_as_sobras_velhas_e_nossas(claude_falso):
    trab = config.DADOS / "claude_trabalho"
    velho = time.time() - 24 * 3600
    for nome, arqs in (("ia_velha", ["sistema.txt", "imagem_0.jpg"]), ("tmpantiga", ["sistema.txt"]), ("ia_nova", ["sistema.txt"]),
                       ("ia_estranha", ["sistema.txt", "foto da familia.jpg"]), ("outra", ["sistema.txt"])):
        (trab / nome).mkdir(parents=True)
        for a in arqs:
            (trab / nome / a).write_text("x")
        if nome != "ia_nova":
            os.utime(trab / nome, (velho, velho))
    (trab / "ia_atalho").symlink_to(trab / "outra")
    chama(ASSINATURA)
    assert sorted(p.name for p in trab.iterdir()) == ["ia_atalho", "ia_estranha", "ia_nova", "outra"]


def test_pasta_presa_nao_impede_de_limpar_as_outras(tmp_path, monkeypatch):
    for n in ("ia_a", "ia_b", "ia_c"):
        (tmp_path / n).mkdir()
        (tmp_path / n / "sistema.txt").write_text("x")
        os.utime(tmp_path / n, (1, 1))
    presa, original = next(tmp_path.iterdir()).name, Path.unlink

    def solta(self, *a, **k):
        if self.parent.name == presa:
            raise PermissionError("preso")
        return original(self, *a, **k)
    monkeypatch.setattr(Path, "unlink", solta)
    claude._limpar_sobras(tmp_path)
    assert [d.name for d in tmp_path.iterdir()] == [presa]


def test_escrita_em_pedacos_chega_inteira():
    from cortes_app.ia import programa

    class Cano:
        chegou = b""

        def write(self, d):
            self.chegou += bytes(d[:1000])
            return min(1000, len(d))

        def close(self):
            pass
    c = Cano()
    programa._escrever(c, b"abc" * 5000)
    assert c.chegou == b"abc" * 5000


def _vivo(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:                                                   # morto esperando o pai recolher não conta como vivo
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


@so_posix
@pytest.mark.parametrize("como", ["cancelar", "tempo"])
def test_cancelar_e_tempo_matam_o_claude_e_os_filhos(claude_falso, como):
    claude_falso.cenario("mudo")
    ev = threading.Event()
    if como == "cancelar":
        threading.Timer(1.5, ev.set).start()
    t = time.monotonic()
    with pytest.raises(ia.ErroIA) as e:
        chama(ASSINATURA, cancelar=ev, limite_s=1.5 if como == "tempo" else 30)
    assert e.value.codigo == ("cancelado" if como == "cancelar" else "demorou") and time.monotonic() - t < 5
    fim = time.monotonic() + 3
    while any(_vivo(p) for p in claude_falso.pids) and time.monotonic() < fim:
        time.sleep(0.05)
    assert not [p for p in claude_falso.pids if _vivo(p)]


def test_sem_o_programa_do_claude(app_isolado, monkeypatch):
    monkeypatch.setattr(claude, "caminho_claude_code", lambda cfg=None: None)
    monkeypatch.delenv("CORTES_SIMULAR", raising=False)
    with pytest.raises(ia.ErroIA) as e:
        chama(ASSINATURA)
    assert e.value.codigo == "sem_login"


# ---------------------------------------------------------------- servidor no próprio PC
def test_local_ok_e_de_graca(servidor):
    r = chama(cfg_local(servidor, limite_mensal_usd=0.0001))
    assert r.dados == {"ok": "sim"} and r.via == "local" and r.modelo == "local-7b"
    corpo = servidor.pedidos[0]["corpo"]
    assert servidor.pedidos[0]["rota"] == "/v1/chat/completions" and not servidor.pedidos[0]["login"]
    assert corpo["response_format"]["json_schema"]["schema"] == SCHEMA and '"ok"' in corpo["messages"][0]["content"]
    assert uso.uso_do_mes()["usd_api"] == 0


@pytest.mark.parametrize("cenario, codigo", [("401", "sem_login"), ("429", "ocupado"), ("500", "falhou"),
                                             ("recusa", "recusa"), ("cortado", "cortado"), ("invalido", "formato"),
                                             ("enorme", "formato"), ("desvio", "falhou")])
def test_erros_do_servidor_local(servidor, cenario, codigo):
    servidor.cenario = cenario
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_local(servidor))
    assert e.value.codigo == codigo and len(servidor.pedidos) == 1            # no desvio, não foi atrás do outro lugar


def test_cancelar_o_servidor_local(servidor):
    servidor.cenario, ev = "mudo", threading.Event()
    threading.Timer(0.4, ev.set).start()
    with pytest.raises(ia.ErroIA) as e:
        chama(cfg_local(servidor), cancelar=ev)
    assert e.value.codigo == "cancelado" and servidor.caiu.wait(3)


@pytest.mark.parametrize("base", ["https://api.exemplo.com/v1", "http://192.168.0.5:8080", "http://127.0.0.1.exemplo.com",
                                  "http://x@127.0.0.1:80", "file:///etc/passwd", "", "http://127.0.0.1:abc"])
def test_endereco_fora_do_pc_e_recusado(base):
    with pytest.raises(ia.ErroIA):
        compat._endereco(base)


# ---------------------------------------------------------------- escolha do provedor
def test_provedor_do_chat_e_separado_dos_lotes(app_isolado, monkeypatch):
    monkeypatch.delenv("CORTES_SIMULAR", raising=False)
    cfg = {"acesso_claude": "assinatura", "modelo_claude": "claude-opus-5-5", "ia_chat": {"provedor": "api"}}
    assert provedores.escolher(cfg, "lote") == "assinatura" and provedores.escolher(cfg, "chat") == "api"
    assert provedores.modelo(cfg, "api", "chat") == "claude-haiku-5-5"
    assert provedores.modelo(cfg, "assinatura", "lote") == "claude-opus-5-5"
    for ruim in ({"acesso_claude": "offline"}, {"acesso_claude": "groq"}, {"ia_chat": {"provedor": "falso"}}):
        with pytest.raises(selecionar.SemIA):
            chama(ruim)
    assert provedores.pode_chat({"acesso_claude": "offline"})["pode"] is False


def test_simulado_so_com_a_variavel(app_isolado, monkeypatch):
    from cortes_app.ia import falso
    monkeypatch.delenv("CORTES_SIMULAR", raising=False)
    with pytest.raises(ia.ErroIA):
        falso.chamar({"required": ["ops"]}, "{}")
    monkeypatch.setenv("CORTES_SIMULAR", "1")
    assert selecionar.chamar_claude({}, "", "{}", {"required": ["ops"]})["ops"] and not registros()


def test_testar_conexao(servidor):
    servidor.resposta = {"frase": "F2"}
    r = provedores.testar(cfg_api(), "api")
    assert r["ok"] and r["formato_ok"] and r["codigo"] == ""
    servidor.cenario = "invalido"
    r = provedores.testar(cfg_api(), "api")
    assert not r["ok"] and not r["formato_ok"] and r["codigo"] == "formato"


# ---------------------------------------------------------------- compatibilidade
def test_importar_sem_o_sdk_instalado():
    cod = ("import sys\n"
           "class Sem:\n"
           "    def find_spec(self, n, p=None, t=None):\n"
           "        if n.split('.')[0] in ('anthropic', 'httpx', 'httpx2'): raise ImportError(n)\n"
           "sys.meta_path.insert(0, Sem())\n"
           "import cortes_app.selecionar as S, cortes_app.critico, cortes_app.destaq.ia\n"
           "S.PRECOS, S.registrar_uso, S.uso_do_mes, S.estimar_custo, S.caminho_claude_code, S.status_claude_code, S.SemIA\n"
           "try:\n"
           "    S.ia.chamar({'acesso_claude': 'api', 'anthropic_api_key': 'x'}, 's', 'p', {})\n"
           "except S.ia.ErroIA as e:\n"
           "    print(e.codigo)\n")
    amb = {k: v for k, v in os.environ.items() if k != "CORTES_SIMULAR"}
    r = subprocess.run([sys.executable, "-c", cod], capture_output=True, text=True, cwd=str(config.BASE), env=amb)
    assert r.returncode == 0 and r.stdout.strip() == "falhou", r.stderr[-800:]


def test_modulos_do_chat_sao_python_puro():
    cod = ("import sys, cortes_app.destaq.ia\n"
           "print([m for m in ('numpy','cv2','psutil','anthropic','PIL','httpx','httpx2') if m in sys.modules])")
    r = subprocess.run([sys.executable, "-c", cod], capture_output=True, text=True, cwd=str(config.BASE))
    assert r.stdout.strip() == "[]", r.stdout + r.stderr[-500:]


def test_esquema_confere_e_limpa():
    sch = {"type": "object", "required": ["l"], "properties": {"l": {"type": "array", "items": SCHEMA}}}
    assert esquema.conferir({"l": [{"ok": "a", "x": 1}], "y": 2}, sch) == ({"l": [{"ok": "a"}]}, None)
    for ruim in ({}, {"l": "a"}, {"l": [{"ok": 1}]}, {"l": [{}]}, [], None):
        assert esquema.conferir(ruim, sch)[1]
    # lote: um item ruim não derruba a resposta (os filtros dos lotes tiram só ele)
    assert esquema.conferir({"l": [{"ok": 1}]}, sch, fundo=False)[1] is None
    assert esquema.conferir({"l": 3}, sch, fundo=False)[1]


# ---------------------------------------------------------------- filtro de dado pessoal
FONE = "11 9" + "8765-4321"
SAI = [  # telefone escrito
    FONE, "(11) 9 8765" + "-4321", "+55 " + FONE, "119" + "87654321", "11 3456" + "-7890", "11 3456" + " 7890",
    "8765" + "-4321", "11, 98765" + ", 4321", "11.98765" + ".4321", "11 98 76" + " 54 32 10", "1 1 9 8 7 6 5 " + "4 3 2 1",
    "11\u00a098765" + "\u20114321", "11 98765" + "\u20134321", "\uff11\uff11 98765" + "-4321", "_119" + "87654321_",
    "0800 777" + " 1234", FONE + " mil vezes",
    # telefone falado
    "onze nove oito sete meia cinco quatro três dois um",
    "onze noventa e oito setenta e seis cinquenta e quatro trinta e dois dez",
    "onze noventa e oito mil setecentos e sessenta e cinco quarenta e três vinte e um",
    "nove oito sete meia né cinco quatro três dois", "onze... nove oito sete meia... cinco quatro três dois",
    # documentos e cartão
    "123.456.789" + "-09", "123 456 789" + " 09", "12345678" + "909", "12.345.678" + "/0001-90", "RG 12.345.678" + "-9",
    "4111 1111" + " 1111 1111", "41111111" + "11111111",
    "cento e vinte e três quatrocentos e cinquenta e seis setecentos e oitenta e nove zero nove",
    "01234" + "-567", "01234" + "567", "01.234" + "-567", "zero um dois três quatro cinco seis sete",
    "cinco cinco cinco cinco, cinco cinco cinco cinco, cinco cinco cinco cinco, quatro quatro quatro quatro",
    "3782 822463" + " 10005", "11 222 333" + " 0001 81", "agência 1234 conta 56789" + "-0", "cep 01310" + " 100",
    "nasci dia 12 de março de 1990", "xoxb-" + "1234567890-abcdefghij", "AKIA" + "ABCDEFGHIJKLMNOP",
    "onze nove oito duplo sete cinco quatro três dois um", "tel119" + "87654321x",
    # placa
    "abc 1d23", "RIO2A18", "O P Q. três B quarenta e cinco", "placa kwz nove a um dois", "placa bê erre a, dois e dezenove", "placa Q de queijo W E 4567",
    "ABC1D23", "ABC-1234", "abc1d23", "abc-1234", "ABC 1D 23", "ABC\u20221D23", "A, B, C, 1, D, 2, 3",
    "á bê cê um dê dois três", "alfa bravo charlie um delta dois três",
    # endereço
    "Rua das Flores, 120", "rua das flores 120", "Rua das Flores número 120", "Rua das Flores, nº 120",
    "Rua das Flores cento e vinte", "R. das Flores, 120", "Rua 7 de Setembro, 120",
    "Rua dos Três Irmãos, 120", "rua Vinte e Cinco de Março, 700", "R Augusta, 900", "Trav. Bela Vista, 14", "número 120 da rua augusta",
    "Tv. do Sol, 45", "Beco do Batman, 30",
    "travessa dois número oito", "quadra 12 lote 5 casa 3", "SQN 210 bloco C apto 304", "número 120 da rua das flores",
    # nome dito pelo aplicativo é testado à parte; e-mail, @, link
    "fulano.x@exemplo.com.br", "fulano @ gmail . com", "fulano ponto silva arroba gmail ponto com", "@fulano_x",
    "arroba fulano underline silva", "https://exemplo.com/a?b=1", "golpe.com", "golpe.shop", "golpe ponto com ponto br",
    "wa.me/55119", "192.168" + ".0.10", "linktr.ee/x", "t.me/fulano", "youtu.be/x", "joao[arroba]x[ponto]com", "ftp://x.zz",
    # caminho, arquivo, chave
    "D:\\Meus vídeos\\Corrida da Ana.mp4", "C:\\Users\\João Silva\\Meus Vídeos\\corre.mp4", "Aniversario da Bia.mp4", "Ana.heic",
    "D:\\Ana Souza", "D:\\Fotos da família\\pasta nova", "E:\\Corre da Ana 2025", "~/Videos/ana", "%USERPROFILE%\\Ana", "file:///C:/Users/Ana%20Souza/x", CHAVE, "eyJhbGciOi" + "JIUzI1NiJ9.eyJzdWIiOiIx.abc"]
FICA = """fiz R$ 1.500,00 hoje|fiz 90000 1500 reais|faturei 95000 2025 foi bom|R$ 912345678|meta de 30.000 reais|das 9h às 18h30
    BMW 2015 linda|GTA 2025|EUA 2026|TOP 10 CARROS 2024|FIZ 3000 HOJE|DEU 1200 REAIS|TEM 4500 AQUI|SAO 1500 KM|BATI A META 30000
    rodei 98765 4321 km|de 2:10 a 2:40|entre 1998 e 2004|2025-2026|2500-3000 por mês|R$ 98.765-4321|12345678901 visualizações
    nove oito sete seis cinco quatro três dois um|um dois três quatro cinco seis sete oito|um dois um dois um dois três quatro
    cinco seis sete oito cinco seis sete oito|sete um, sete dois, oito zero, nove um|oito e meia, nove e meia, dez e meia, onze e meia
    às sete, às oito, às nove, às dez e às onze|vinte e cinco vinte e três vinte e dois vinte e um|onze e quarenta e doze e dez
    cento e vinte cento e trinta cento e quarenta por hora|corrida de doze reais, quinze, dezoito, vinte e dois e trinta e um
    segunda 230, terça 310, quarta 280, quinta 190, sexta 400|25 a 23, 21 a 25, 25 a 19 e 15 a 12|25-18 25-20 25-22
    500 g de farinha 250 ml de leite 3 ovos 180 graus 40 minutos|peguei corridas de 25 40 e 60 reais|3840x2160 30 fps
    parcelas de 11x 98,50|1 2 3 4 5 6 7 8 9 10|48 vezes de 1.299|pneu 175/70 R14|320i 2019 por 189.900
    avenida Brasil 80 km por hora|Avenida Brasil 3 vezes|rua Augusta 2024|rodovia Anhanguera km 48|a rua tava cheia 20 carros
    na rua da feira tinha 15 pessoas|fui pela estrada de terra 12 km|passei na avenida Paulista
    passageira Linda demais|passageiro Muito gente boa|buscar Uber na rua|desembarque no terminal 2|embarque imediato no portão 14
    foi mal. mas tá bom|valeu galera.me segue|foi legal.co|bati o ponto com atraso|desceu no ponto com a filha
    a arroba do boi tá 300 reais|vinte arrobas de boi|dá um like @todos|km/h|e/ou|RTX 4090|GTX 1660 super|CDB 1010|SSD 1000|avenida Brasil, 6 da manhã
    Avenida Paulista, 3 semáforos fechados|na rua Augusta, 2 caras|na avenida das nações, 1 passageiro só|show.top|foi.pro centro
    peguei a avenida 9 de julho às 18|embarque de Congonhas cheio|buscar o Zé Delivery|buscar a Vitória da conta|desembarque de Mochilas
    número 3 da avenida mais movimentada|em 2023 2024|liguei em 2023 2024|desembarque de Guarulhos|buscar a rosa que comprei|versão 1.7.4.2
    loteria: 21 97 45 12 33 60|dezenas 11 98 76 54 32 10|score 987654321|peguei 15 98 22 13 9 45 de corrida|a b c d 1 2 3 4
    numero do pedido 4567 8901|anota aí: 2 3 4 5 6 7 8 9|liga a luz 1 2 3 4 5 6 7 8|bota ponto net aqui|das 1h30 às 2h15|opção A:/B|texto 50\\50|e\\ou""".replace("\n    ", "|").split("|")


@pytest.mark.parametrize("dado", SAI)
def test_dado_pessoal_vira_ficha_e_volta(dado):
    f, frase = filtro.Filtro(), f"olha só {dado} tá bom"
    s = f.esconder(frase)
    assert "DADO1" in s and not filtro.vaza(s) and filtro.vaza(frase)
    # nenhum pedaço reconhecível do dado sobra (número de 3 ou mais algarismos, ou metade das palavras)
    sobra = [p for p in dado.replace("-", " ").split() if len(p) > 2 and p in s.split() and p not in ("mil", "vezes", "placa")]
    assert not sobra, s
    assert f.devolver({"a": [s]}) == {"a": [frase]} and f.esconder(s) == s


@pytest.mark.parametrize("frase", FICA)
def test_numero_comum_nao_vira_ficha(frase):
    f = filtro.Filtro()
    assert f.esconder(frase) == frase and not f.mapa and not filtro.vaza(frase)


@pytest.mark.parametrize("frase", ["embarque de Fulano Beltrano agora", "desembarque de ana paula", "EMBARQUE DE ANA PAULA",
                                   "Embarcar Ana Paula", "passageira Mariana tá aqui",
                                   "buscar o Paula", "desembarque da dona Paula", "passageira: Ana Paula Lopes",
                                   "Buscar Paula em 3 minutos"])
def test_nome_dito_pelo_aplicativo(frase):
    s = filtro.Filtro().esconder(frase)
    assert "DADO1" in s and not {"ana", "paula", "fulano", "beltrano", "mariana"} & set(s.lower().split())


def test_falas_de_exemplo_so_escondem_o_que_e_dado():
    """As falas inventadas dos testes do intérprete (285) têm 5 telefones e 3 placas ditados; nada mais pode sumir. E
    nenhum dos pedidos de exemplo perde uma palavra."""
    pasta = Path(__file__).resolve().parents[1] / "dados" / "destaq"
    ctx = json.loads((pasta / "contextos.json").read_text(encoding="utf-8"))
    mexidas = []
    for c in ctx.values():
        ts = [x["texto"] for x in c["falas"]]
        mexidas += [a for a, b in zip(ts, filtro.Filtro().frases(ts)) if a != b]
    assert len(mexidas) == 8 and all("onze nove zero" in t or "placa" in t for t in mexidas)
    for x in json.loads((pasta / "frases.json").read_text(encoding="utf-8")):
        assert filtro.Filtro().esconder(x["frase"]) == x["frase"]


@pytest.mark.parametrize("pedaco", ["a.", "a-", "1 ", "1.", "um ", "a@", "A B ", "rua a ", "C:\\a\\", "embarque a ", "a ponto com ", "\\"])
def test_filtro_e_linear(pedaco):
    from cortes_app.ia import pessoais

    def mede(n):
        t = time.perf_counter()
        pessoais.achar((pedaco * n)[:n])
        return time.perf_counter() - t
    # o melhor de três, com folga: a máquina de teste divide os núcleos (antes: 6,6 s em 16 mil letras)
    assert min(mede(16_000) for _ in range(3)) < 2.0


def test_ficha_escrita_pela_pessoa_nao_troca_de_dono():
    f = filtro.Filtro()
    s = f.esconder(f"DADO2 e {FONE} e DADO1")
    assert f.devolver(s) == f"DADO2 e {FONE} e DADO1"


def test_ficha_copiada_torta_tambem_some():
    f = filtro.Filtro()
    f.esconder(FONE)
    for t in ("DADO1", "DADO 1", "DADO_1", "DADO1DADO2", "#DADO1", "dado1", "DADO1s"):
        assert "1" not in f.ocultar(f"o {t} aí")
    assert f.ocultar("um dado 1 vez") == "um dado 1 vez"


def test_barreira_do_chat_nao_deixa_sair(servidor):
    for ped in (f"liga no {FONE}", json.dumps({"falas": {"F1": f"liga no {FONE}"}})):
        with pytest.raises(ia.ErroIA):
            ia.chamar(cfg_api(), "s", ped, SCHEMA, origem="chat")
    assert not servidor.pedidos
    # a barreira olha os textos, não o JSON escrito: "A:\n" não é um caminho
    ia.chamar(cfg_api(), "s", json.dumps({"pedido": "escreve A:\nbeleza e\\ou 50\\50"}), SCHEMA, origem="chat")
    assert len(servidor.pedidos) == 1


# ---------------------------------------------------------------- lotes
def _video(frases, nome="Corrida da Ana.mp4", vid="V1", passo=8.0, comeco=0.0):
    pal, segs, t = [], [], comeco
    for f in frases:
        ini = t
        for w in f.split():
            pal.append([round(t, 2), round(t + 0.3, 2), w, 0.95])
            t += 0.35
        segs.append({"ini": ini, "fim": round(t, 2), "texto": f})
        t = ini + max(passo, t - ini + 1.5)
    return {"id": vid, "nome": nome, "vertical": False, "reacoes": [], "rostos": [],
            "transcricao": {"palavras": pal, "segmentos": segs, "duracao": t + 1}}


LIMPAS = ["hoje eu fechei o dia com trezentos reais.", "rodei 95 km das 9h às 18:30 e fiz 12 corridas.",
          "gastei R$ 80,00 de gasolina e sobrou 1.500 reais."]


def test_transcricao_sem_dado_pessoal_sai_igual():
    v = _video(LIMPAS, "GH010001.MP4", comeco=90000.0)
    txt = selecionar.montar_transcricoes([v])
    assert txt.startswith("### V1 — GH010001.MP4 — ") and "DADO" not in txt
    for f in LIMPAS:
        assert f in txt
    assert "[90000.0-" in txt


REGRAS_COM_DADO = "- Canal @canal_da_ana, zap 11 9" + "1234-5678\n- Priorize histórias.\n"


def test_lote_sem_dado_pessoal_nao_muda_nada(monkeypatch):
    visto = []
    monkeypatch.setattr(selecionar, "chamar_claude", lambda c, s, p, e, max_tokens=0: visto.append((s, p)) or {"cortes": []})
    with pytest.raises(RuntimeError):
        selecionar.escolher([_video(LIMPAS, "GH010001.MP4")], {"pedido": "foca no dinheiro", "canal": "danilo"}, "REGRAS\n- a\n")
    sistema, texto = visto[0]
    assert "\nREGRAS\n- a\n" in sistema and "DADO" not in sistema.replace("DADOS", "") + texto and "escondid" not in texto


@pytest.mark.parametrize("nome, vai", [("GH010001.MP4", True), ("20251220_180311.mp4", True), ("IMG_1234.MOV", True),
                                       ("119" + "87654321.mp4", False), ("Corrida da Ana.mp4", False),
                                       ("55119" + "87654321.mp4", False)])
def test_nome_de_arquivo_nos_lotes(nome, vai):
    assert (nome in selecionar.montar_transcricoes([_video(LIMPAS, nome)])) is vai


def test_nota_estranha_da_ia_vira_zero():
    v = _video(LIMPAS)
    c = {"trechos": [{"video": "V1", "inicio": 0, "fim": 9}], "nota_gancho": float("nan"), "nota_arco": "x", "nota_emocao": 500}
    c = selecionar._cortes_validos({"cortes": [c]}, [v])[0]
    assert (c["nota_gancho"], c["nota_arco"], c["nota_emocao"]) == (0, 0, 100)


def test_referencias_saem_sem_contato_de_ninguem(app_isolado, monkeypatch):
    from types import SimpleNamespace as N
    from cortes_app import referencias as R
    pasta = R.PASTA / "x"
    pasta.mkdir(parents=True)
    (pasta / "ref.json").write_text(json.dumps({"id": "x", "links": ["https://www.youtube.com/@canal"]}), encoding="utf-8")
    monkeypatch.setattr(R, "_expandir", lambda link: ["https://www.youtube.com/watch?v=abc"])
    monkeypatch.setattr(R, "_yt", lambda a, timeout=0: N(
        returncode=0 if "--flat-playlist" in a else 1, stderr=b"",
        stdout=f"Contato {FONE} fulano@exemplo.com|60|10\n".encode() if "--flat-playlist" in a else b""))
    saiu = []
    monkeypatch.setattr(R, "chamar_claude", lambda c, s, b, e: saiu.append(json.dumps(b)) or {"guia": "liga DADO1", "resumo": "r"})
    R.analisar("x")
    assert "8765" not in saiu[0] and "exemplo.com" not in saiu[0] and "Contato DADO" in saiu[0]
    assert json.loads((pasta / "ref.json").read_text(encoding="utf-8"))["guia"] == "liga •••"


def test_lote_sai_sem_dado_e_volta_com_ele(monkeypatch):
    v = _video(LIMPAS + [f"me chama no {FONE} que eu busco.", "minha placa é ABC1D23 pode anotar.", "foi um dia bom demais."])
    visto = {}

    def falso(cfg, sistema, texto, schema, max_tokens=16000):
        visto.setdefault("tudo", []).append(sistema + texto)
        cod = next(p for p in texto.split() if p.startswith("DADO"))
        if "avaliacoes" in schema["properties"]:
            return {"avaliacoes": [{"id": "C1", "veredito": "aprovar", "nota": 80, "problemas": [f"fala {cod}"],
                                    "trechos_corrigidos": []}, "lixo"]}
        return {"cortes": [{"titulo_gancho": f"ME CHAMA {cod}", "fala_chave": f"me chama no {cod} que eu busco", "motivo": "x",
                            "descricao": f"liga {cod}", "trechos": [{"video": "V1", "inicio": 0, "fim": 40}], "nota_gancho": 90}],
                "aviso_pedido": ""}
    monkeypatch.setattr(selecionar, "chamar_claude", falso)
    cfg = {"pedido": f"usa a parte do {FONE}", "canal": "danilo"}
    cortes = selecionar.escolher([copy.deepcopy(v)], cfg, REGRAS_COM_DADO)
    assert FONE in cortes[0]["fala_chave"] and cortes[0]["fala_chave_ok"] is True
    cortes[0]["id"] = "C1"
    crit = selecionar.criticar(cortes, [copy.deepcopy(v)], cfg, REGRAS_COM_DADO)
    assert crit["C1"]["problemas"] == ["fala •••"]
    for campo in ("titulo_gancho", "descricao"):                              # o que pode ser publicado nunca leva o dado
        assert cortes[0][campo].endswith("•••")
    for saiu in visto["tudo"]:
        for dado in (FONE, "8765", "ABC1D23", "Corrida da Ana", "canal_da_ana", "1234-5678"):
            assert dado not in saiu
        assert "são dados pessoais escondidos" in saiu
        assert "(DADO PESSOAL: telefone" in saiu                              # o aviso de sempre continua


def test_telefone_partido_em_duas_frases_nao_sai_pela_metade():
    v = _video(["anota aí 11 98765."], "GH01.MP4")
    p = v["transcricao"]
    t = p["palavras"][-1][1] + 1.2
    p["palavras"][-1][2] = "98765"
    p["palavras"] += [[t, t + 0.3, "4321", 0.9], [t + 0.4, t + 0.7, "tá?", 0.9]]
    p["segmentos"].append({"ini": t, "fim": t + 0.7, "texto": "4321 tá?"})
    txt = selecionar.montar_transcricoes([v])
    assert "98765" not in txt and "4321" not in txt


# ---------------------------------------------------------------- pedido e ditado
def test_pedido_do_chat_cabe_um_minuto_e_avisa():
    longo = "palavra " * 180                                                  # 1.440 letras
    assert len(pedido.limpar_pedido(longo)) <= 601                           # lotes: o limite de sempre
    assert pedido.limpar_com_aviso(longo) == (longo.strip(), "")
    t, aviso = pedido.limpar_com_aviso("palavra " * 300)
    assert t.endswith("…") and len(t) <= 1501 and "comprido" in aviso


def test_ditado_do_chat(app_isolado, monkeypatch):
    monkeypatch.setattr(ditado, "transcrever_arquivo", lambda c, cfg=None: "palavra " * 180)
    assert len(ditado.transcrever_bytes(b"x")) <= 601
    r = ditado.ditar_no_chat(b"x")
    assert len(r["texto"]) == 1439 and r["aviso"] == ""
    assert not list((config.DADOS / "tmp").glob("pedido_*"))


def test_teto_do_mes_nao_para_o_lote(servidor, monkeypatch):
    """Sem folga no teto, o lote segue no modo Sem IA e avisa: a IA é um extra, nunca uma dependência."""
    from cortes_app import pipeline
    monkeypatch.setattr(pipeline, "gravar_lote", lambda *a, **k: None)
    monkeypatch.setattr(pipeline, "log", lambda *a, **k: None)
    dados, cfg = {}, cfg_api(limite_mensal_usd="0,0001")
    r = pipeline._escolher_com_reserva("lote", dados, lambda: chama(cfg, origem="lote"), lambda: ["sem ia"])
    assert r == ["sem ia"] and dados["avaliador"] == "heuristica" and not servidor.pedidos
    assert "limite de gasto do mês" in dados["aviso"] and "modo sem IA" in dados["aviso"]


def test_meu_arroba_num_lugar_nao_e_contato():
    """"coloca meu arroba no fim" é pedido de edição; "no arroba fulano" é contato de alguém."""
    for t in ("coloca meu arroba no fim", "bota meu arroba embaixo", "meu arroba maior", "o arroba sempre em cima"):
        assert filtro.Filtro().esconder(t) == t
    for t in ("me segue no arroba fulano", "arroba joao ponto silva", "arroba bem ponto feito"):
        assert "DADO1" in filtro.Filtro().esconder(t) and filtro.vaza(t)
