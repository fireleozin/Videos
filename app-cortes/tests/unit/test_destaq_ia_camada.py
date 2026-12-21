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
SAI = [FONE, "(11) 9 8765" + "-4321", "+55 " + FONE, "119" + "87654321", "11 3456" + "-7890",
       "onze nove oito sete meia cinco quatro três dois um", "123.456.789" + "-09", "ABC1D23", "ABC-1234", "01234" + "-567",
       "Rua das Flores, 120", "fulano.x@exemplo.com.br", "@fulano_x", "D:\\Meus vídeos\\Corrida da Ana.mp4",
       "https://exemplo.com/a?b=1", "golpe.com", CHAVE]
FICA = ["[92345.6-92350.2] fala", "[99990-99999] (ninguém aparece na câmera)", "fiz R$ 1.500,00 hoje", "fiz 90000 1500 reais",
        "faturei 95000 2025 foi bom", "R$ 912345678", "meta de 30.000 reais", "das 9h às 18h30", "BMW 2015 linda",
        "rodei 98765 4321 km", "nove oito sete seis cinco quatro três dois um", "de 2:10 a 2:40", "2025-2026",
        "vinte e cinco vinte e três vinte e dois vinte e um", "peguei corridas de 25 40 e 60 reais", "foi mal. mas tá bom",
        "12345678901 visualizações", "um dois três quatro cinco seis sete oito"]


@pytest.mark.parametrize("dado", SAI)
def test_dado_pessoal_vira_ficha_e_volta(dado):
    f, frase = filtro.Filtro(), f"olha só {dado} tá bom"
    s = f.esconder(frase)
    assert dado not in s and "DADO1" in s and not filtro.vaza(s) and filtro.vaza(frase)
    assert f.devolver({"a": [s]}) == {"a": [frase]} and f.esconder(s) == s


@pytest.mark.parametrize("frase", FICA)
def test_numero_comum_nao_vira_ficha(frase):
    f = filtro.Filtro()
    assert f.esconder(frase) == frase and not f.mapa and not filtro.vaza(frase)


def test_ficha_escrita_pela_pessoa_nao_troca_de_dono():
    f = filtro.Filtro()
    s = f.esconder(f"DADO2 e {FONE} e DADO1")
    assert f.devolver(s) == f"DADO2 e {FONE} e DADO1"


def test_barreira_do_chat_nao_deixa_sair(servidor):
    with pytest.raises(ia.ErroIA):
        ia.chamar(cfg_api(), "s", f"liga no {FONE}", SCHEMA, origem="chat")
    assert not servidor.pedidos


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


def test_lote_sai_sem_dado_e_volta_com_ele(monkeypatch):
    v = _video(LIMPAS + [f"me chama no {FONE} que eu busco.", "minha placa é ABC1D23 pode anotar.", "foi um dia bom demais."])
    visto = {}

    def falso(cfg, sistema, texto, schema, max_tokens=16000):
        visto.setdefault("tudo", []).append(sistema + texto)
        cod = next(p for p in texto.split() if p.startswith("DADO"))
        if "avaliacoes" in schema["properties"]:
            return {"avaliacoes": [{"id": "C1", "veredito": "aprovar", "nota": 80, "problemas": [f"fala {cod}"],
                                    "trechos_corrigidos": []}, "lixo"]}
        return {"cortes": [{"titulo_gancho": "ME CHAMA", "fala_chave": f"me chama no {cod} que eu busco", "motivo": "x",
                            "descricao": "d", "trechos": [{"video": "V1", "inicio": 0, "fim": 40}], "nota_gancho": 90}],
                "aviso_pedido": ""}
    monkeypatch.setattr(selecionar, "chamar_claude", falso)
    cfg = {"pedido": f"usa a parte do {FONE}", "canal": "danilo"}
    cortes = selecionar.escolher([copy.deepcopy(v)], cfg, "regras")
    assert FONE in cortes[0]["fala_chave"] and cortes[0]["fala_chave_ok"] is True
    cortes[0]["id"] = "C1"
    crit = selecionar.criticar(cortes, [copy.deepcopy(v)], cfg, "regras")
    assert crit["C1"]["problemas"] == [f"fala {FONE}"]
    for saiu in visto["tudo"]:
        for dado in (FONE, "8765", "ABC1D23", "Corrida da Ana"):
            assert dado not in saiu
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
