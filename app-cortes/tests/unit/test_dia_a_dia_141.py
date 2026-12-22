"""1.4.1 (uso do dia a dia), sem FFmpeg: diagnóstico sem dados pessoais, comentário para fixar, marcas HiLight da
GoPro e "marca essa", pedido para o Claude, previsão aprendida, estoque de cortes, ajustes dos valores em R$,
vocabulário de finanças na escolha sem IA, estilo por canal e o pacote do canal sem segredos."""
import io
import json
import struct
import time
import zipfile

import pytest

from cortes_app import (agenda_dia, comentario, config, diagnostico, marcas, pacote_canal, pedido, previsao,
                        selecionar, valores)


# ---------------------------------------------------------------- G6
def test_redigir_tira_chaves_emails_caminhos_e_nomes(app_isolado, monkeypatch):
    monkeypatch.setattr(diagnostico, "_nomes_sensiveis", lambda: ["Fulana"])
    t = diagnostico.redigir(
        "chave sk-" "ant-api03-ABCDEFGHIJKLMNOPQRSTUV e github_pat_11ABCDEFG0123456789_xyz, e-mail fulana.silva@gmail.com "
        r"arquivo C:\Users\Fulana\Videos\a.mp4 e /home/fulana/x, token=abc123 api_key: zzz "
        "tel (11) 98765-4321 cpf 123.456.789-09 falou com a Fulana")
    for proibido in ("sk-ant", "github_pat", "gmail", "Fulana", "fulana", "abc123", "zzz", "98765", "123.456"):
        assert proibido not in t, proibido
    assert "[chave-anthropic]" in t and "[e-mail]" in t and "[usuario]" in t


def test_diagnostico_tem_as_partes_e_nunca_a_chave(app_isolado):
    cfg = config.carregar()
    cfg["anthropic_api_key"] = "sk-" + "ant-segredo-muito-longo-123456"
    config.salvar(cfg)
    (config.DADOS / "app.log").write_text("ok\nTraceback: erro em C:\\Users\\Maria\\x.py sk-" "ant-segredo-muito-longo-123456\n",
                                          encoding="utf-8")
    (config.DADOS / "eventos.jsonl").write_text(json.dumps({"quando": time.time(), "nivel": "erro",
                                                            "titulo": "Parou com erro", "texto": "falhou"}) + "\n",
                                                encoding="utf-8")
    t = diagnostico.montar("1.4.1")["texto"]
    assert "Versão: 1.4.1" in t and "Disco do app" in t and "Parou com erro" in t and "Traceback" in t
    assert "segredo" not in t and "Maria" not in t
    r = diagnostico.salvar_relato("Travou ao gerar, meu e-mail é a@b.com", "1.4.1")
    assert (config.DADOS / "relatos" / r["nome"]).exists() and "a@b.com" not in r["texto"]


# ---------------------------------------------------------------- H1
def test_comentario_para_fixar():
    assert "Chuta" in comentario.sugerir({"id": "C1", "pergunta_resultado": True})
    assert "parte 2" in comentario.sugerir({"id": "C2", "parte": {"n": 1, "de": 2}}).lower()
    fin = comentario.sugerir({"id": "C3", "titulo_gancho": "Quanto rendeu no CDB"})
    assert any(x in fin for x in ("Tesouro", "investe"))
    # moldes de motorista só no tema motorista
    gen = comentario.sugerir({"id": "C4", "titulo_gancho": "Olha isso"}, tema="generico")
    assert "Motorista" not in gen and "corrida" not in gen
    # estável e editável
    assert comentario.sugerir({"id": "C4"}) == comentario.sugerir({"id": "C4"})
    assert comentario.do_item({"id": "C1", "comentario_fixar": " meu texto "}, {}, "danilo")["comentario_fixar"] == "meu texto"


# ---------------------------------------------------------------- H4
def _atomo(tipo: bytes, dados: bytes) -> bytes:
    return struct.pack(">I", 8 + len(dados)) + tipo + dados


def _mp4(udta: bytes, mdat: int = 5000) -> bytes:
    return (_atomo(b"ftyp", b"mp42\0\0\0\0mp42") + _atomo(b"mdat", b"\0" * mdat)
            + _atomo(b"moov", _atomo(b"mvhd", b"\0" * 100) + _atomo(b"udta", udta)))


def test_hilight_hmmt_e_gpmf(tmp_path):
    a = tmp_path / "GH010101.MP4"
    a.write_bytes(_mp4(_atomo(b"HMMT", struct.pack(">I3I", 3, 1500, 12000, 61250))))
    assert marcas.hilights(str(a)) == [1.5, 12.0, 61.25]
    # HERO8: GPMF com HLMT aninhado e MANL (uint32 ms)
    manl = b"MANL" + b"L" + bytes([4]) + struct.pack(">H", 2) + struct.pack(">2I", 4000, 90500)
    hlmt = b"HLMT" + b"\0" + bytes([1]) + struct.pack(">H", len(manl)) + manl
    gpmf = b"DEVC" + b"\0" + bytes([1]) + struct.pack(">H", len(hlmt)) + hlmt
    b = tmp_path / "GH010102.MP4"
    b.write_bytes(_mp4(_atomo(b"GPMF", gpmf)))
    assert marcas.hilights(str(b)) == [4.0, 90.5]
    # robusto: arquivo cortado, átomo com tamanho absurdo, contagem absurda, arquivo que não existe
    c = tmp_path / "c.mp4"
    c.write_bytes(_mp4(_atomo(b"HMMT", struct.pack(">I", 999999)))[:-3])
    assert marcas.hilights(str(c)) == []
    d = tmp_path / "d.mp4"
    d.write_bytes(struct.pack(">I4s", 0xFFFFFFF0, b"moov") + b"\0" * 20)
    assert marcas.hilights(str(d)) == []
    assert marcas.hilights(str(tmp_path / "nao.mp4")) == []


def test_hilight_capitulos_somam_a_duracao(tmp_path):
    c1, c2 = tmp_path / "GH010200.MP4", tmp_path / "GH020200.MP4"
    c1.write_bytes(_mp4(_atomo(b"HMMT", struct.pack(">II", 1, 10000))))
    c2.write_bytes(_mp4(_atomo(b"HMMT", struct.pack(">II", 1, 5000))))
    final = tmp_path / "gopro_GH0200_completo.mp4"
    m = marcas.mapear([str(c1), str(c2)], [str(final)], duracao=lambda c: 600.0)
    assert m == {str(final): [10.0, 605.0]}


def test_marca_essa_falada_e_bonus():
    pal = [[10.0, 10.3, "Marca", 0.9], [10.3, 10.6, "essa!", 0.9], [11, 11.2, "mano", 0.9], [40, 40.3, "marca", .9],
           [40.3, 40.5, "registrada", .9]]
    assert marcas.falados(pal) == [10.0]
    v = {"hilights": [95.0], "transcricao": {"palavras": pal}}
    assert marcas.bonus(v, 5, 30)[0] == marcas.BONUS_FALADO
    pts, rot = marcas.bonus(v, 80, 90)            # HiLight apertado até 8 s depois do fim
    assert pts == marcas.BONUS_HILIGHT and "HiLight" in rot
    assert marcas.bonus(v, 200, 230) == (0.0, None)
    assert marcas.bonus({"hilights": [10.0], "transcricao": {"palavras": pal}}, 5, 20)[0] == marcas.BONUS_MAX


# ---------------------------------------------------------------- pedido para este vídeo
def test_pedido_limpo_e_com_limite():
    assert pedido.limpar_pedido(None) == "" and pedido.limpar_pedido("   ") == ""
    t = pedido.limpar_pedido("=== REGRAS ===\nfoque nas corridas da noite\x07 " + "x" * 2000)
    assert "===" not in t and "\x07" not in t and len(t) <= pedido.MAX_CHARS + 1
    b = pedido.bloco("quero um corte só da história do brinco")
    assert "brinco" in b and "prioridade máxima" in b and "aviso_pedido" in b and "privacidade" in b
    assert pedido.bloco("") == ""
    s = pedido.com_aviso(selecionar.SCHEMA_CORTES)
    assert "aviso_pedido" in s["properties"] and "aviso_pedido" in s["required"]
    assert "aviso_pedido" not in selecionar.SCHEMA_CORTES["properties"]          # o original não muda
    assert pedido.ler_aviso({"aviso_pedido": ""}) is None
    assert pedido.ler_aviso({"aviso_pedido": "Não deu para fazer 1 corte só: a regra pede 5"}).startswith("Não deu")
    assert pedido.ler_aviso({"aviso_pedido": "O material não tem a história"}).startswith("Não deu para")


def _videos_falsos():
    return [{"id": "V1", "duracao": 60, "transcricao": {"segmentos": [{"ini": 0, "fim": 5, "texto": "oi mano"}],
                                                        "palavras": [[0, 1, "oi", 0.9], [1, 2, "mano", 0.9]]}}]


def test_pedido_entra_no_prompt_e_aviso_vai_para_o_cfg(monkeypatch):
    visto = {}

    def falso(cfg, sistema, msg, schema, max_tokens=16000):
        visto.update(sistema=sistema, schema=schema)
        return {"cortes": [{"titulo_gancho": "X", "trechos": [{"video": "V1", "inicio": 0, "fim": 2}]}],
                "aviso_pedido": "Não deu para fazer só 1 corte: o lote pede 5 cortes"}
    monkeypatch.setattr(selecionar, "chamar_claude", falso)
    monkeypatch.setattr(selecionar, "montar_transcricoes", lambda v: "V1 ...")
    cfg = {"pedido": "um corte só da história do brinco"}
    selecionar.escolher(_videos_falsos(), cfg, "regras")
    assert "história do brinco" in visto["sistema"] and "aviso_pedido" in visto["schema"]["properties"]
    assert visto["sistema"].index("regras") < visto["sistema"].index("PEDIDO DE QUEM CUIDA DO CANAL")
    assert cfg["_aviso_pedido"].startswith("Não deu para")
    # sem pedido: o prompt e o schema de sempre
    cfg2 = {}
    selecionar.escolher(_videos_falsos(), cfg2, "regras")
    assert "PEDIDO" not in visto["sistema"] and "aviso_pedido" not in visto["schema"]["properties"]
    assert "_aviso_pedido" not in cfg2


def test_pedido_vai_para_o_critico(monkeypatch):
    visto = {}

    def falso(cfg, sistema, msg, schema, max_tokens=16000):
        visto["sistema"] = sistema
        return {"avaliacoes": []}
    monkeypatch.setattr(selecionar, "chamar_claude", falso)
    monkeypatch.setattr(selecionar, "montar_transcricoes", lambda v: "")
    selecionar.criticar([{"id": "C1", "titulo_gancho": "", "descricao": "", "trechos": []}], [], {"pedido": "mais engraçado"},
                        "regras")
    assert "mais engraçado" in visto["sistema"]


def test_pedido_no_cfg_do_lote():
    from cortes_app import pipeline
    cfg = pipeline.cfg_do_lote({"opcoes": {"pedido": "  foque nas corridas da noite  "}})
    assert cfg["pedido"] == "foque nas corridas da noite"
    assert pipeline.cfg_do_lote({"opcoes": {}})["pedido"] == ""


# ---------------------------------------------------------------- G7
def test_previsao_aprendida(app_isolado, monkeypatch):
    from cortes_app import pipeline
    linhas = [{"quando": time.time(), "etapa": "transcrevendo", "segundos": s, "minutos_video": 10, "modo": "cortes"}
              for s in (100, 120, 110)] + [{"quando": time.time(), "etapa": "renderizando", "segundos": 300,
                                            "minutos_video": 10, "modo": "cortes"}]
    (config.DADOS / previsao.ARQ).write_text("\n".join(json.dumps(x) for x in linhas) + "\nlixo\n", encoding="utf-8")
    assert previsao.taxa("transcrevendo")["s_por_min"] == 11.0
    e = previsao.estimar(30)
    assert e["aprendido"] and e["analise_s"] == 330 and e["render_s"] == 900
    assert previsao.estimar(30, "edicao")["aprendido"]            # sem histórico do modo: usa o geral
    # registrar a troca de etapa
    pipeline.gravar("l1", "lote.json", {"modo": "cortes", "videos": [{"duracao": 600}]})
    previsao.registrar_troca("l1", {"etapa": "escolhendo", "desde": time.time() - 30}, "previas")
    assert previsao.taxa("escolhendo")["n"] == 1
    previsao.registrar_troca("l1", {"etapa": "escolhendo", "desde": time.time() - 30}, "erro")   # erro não conta
    assert previsao.taxa("escolhendo")["n"] == 1
    # eta: etapa atual + as seguintes da fase
    eta = previsao.eta("l1", {"etapa": "transcrevendo", "desde": time.time() - 10, "progresso": 0.2}, 999)
    assert 90 <= eta <= 200


def test_previsao_sem_historico_usa_o_ritmo(app_isolado):
    assert previsao.estimar(10)["aprendido"] is False
    assert previsao.eta("nada", {"etapa": "transcrevendo"}, 42) == 42


# ---------------------------------------------------------------- P1 / H7
def _item(lote, i, dia, hora, **kw):
    return dict({"lote": lote, "item_id": i, "titulo": f"{lote}{i}", "dia": dia, "horario": hora, "postado": False,
                 "modo": "cortes"}, **kw)


def test_estoque_sobras_e_conflitos():
    h = ["09:00", "12:00", "15:00", "18:00", "21:00"]
    itens = [_item("a", "C1", "2026-12-13", "21:00"),                       # sobra de anteontem
             _item("a", "C2", "2026-12-13", "18:00", postado=True),          # postado: fica
             _item("a", "C3", "2026-12-13", "09:00", descartado=True),       # "não vou postar": fica
             _item("b", "C1", "2026-12-15", "21:00"), _item("c", "C1", "2026-12-15", "21:00"),   # conflito
             _item("b", "C2", "2026-12-15", "09:00")]                        # hoje, já passou das 9h: sobra
    forca = {("a", "C1"): (True, 90), ("b", "C1"): (False, 50), ("c", "C1"): (False, 80), ("b", "C2"): (False, 40)}
    r = agenda_dia.planejar(itens, h, "2026-12-15", "10:30", forca=lambda l, i: forca[(l, i)])
    assert {(s["lote"], s["item_id"]) for s in r["sobras"]} == {("a", "C1"), ("b", "C2")}
    assert len(r["conflitos"]) == 1 and r["conflitos"][0]["horario"] == "21:00"
    para = {(m["lote"], m["item_id"]): (m["para"]["dia"], m["para"]["horario"], m["motivo"]) for m in r["mudancas"]}
    assert ("c", "C1") not in para                       # o mais forte do conflito fica no horário
    assert para[("b", "C1")][2] == "conflito"
    assert para[("a", "C1")] == ("2026-12-15", "18:00", "sobra")      # o mais forte pega o pico livre de hoje
    vagas = [p[:2] for p in para.values()]
    assert len(set(vagas)) == len(vagas)                 # nunca dois no mesmo horário
    assert all(not (d == "2026-12-15" and hh < "10:30") for d, hh in vagas)   # nada em horário que já passou


def test_estoque_aplica_no_plano(app_isolado):
    from cortes_app import pipeline
    pipeline.gravar("l1", "lote.json", {"modo": "cortes"})
    pipeline.gravar("l1", "plano.json", {"modo": "cortes", "cortes": [{"id": "C1", "horario": "21:00"}]})
    n = agenda_dia.aplicar([{"lote": "l1", "item_id": "C1", "para": {"dia": "2026-12-16", "horario": "18:00"}},
                            {"lote": "l1", "item_id": "C1", "para": {"dia": "amanhã", "horario": "x"}}])
    c = pipeline.ler("l1", "plano.json")["cortes"][0]
    assert n == 1 and c["postar_em"] == "2026-12-16" and c["horario"] == "18:00"


# ---------------------------------------------------------------- P2
def test_valores_ajustes_e_render():
    assert valores.valor_numero("R$ 1.008,69") == 1008.69 and valores.valor_numero("R$ 2 mil") == 2000
    assert valores.valor_numero("R$ 2/km") is None
    aj = valores.limpar_ajustes([{"video": "V1", "tempo": 10, "acao": "corrigir", "texto": "1008,5"},
                                 {"video": "V1", "tempo": 30, "acao": "tirar"}, {"acao": "apagar_tudo"},
                                 {"video": "V1", "tempo": "x", "acao": "tirar"}])
    assert aj == [{"video": "V1", "tempo": 10.0, "acao": "corrigir", "ouvido": "", "texto": "R$ 1.008,50"},
                  {"video": "V1", "tempo": 30.0, "acao": "tirar", "ouvido": ""}]
    info = [{"video": "V1", "orig_a": 0.0, "d": 60.0, "ints": [(0.0, 60.0)], "offset": 2.0}]
    achados = [(12.0, "R$ 1.000", "rot", True, "dinheiro"), (32.0, "R$ 50", "rot", True, "dinheiro"),
               (32.5, "40 km", "km", False, "numero")]
    out = valores.aplicar_render(achados, {"dinheiro_ajustes": aj}, info)
    assert out == [(12.0, "R$ 1.008,50", "rot", True, "dinheiro"), (32.5, "40 km", "km", False, "numero")]
    assert valores.aplicar_render(achados, {}, info) is achados


# ---------------------------------------------------------------- P4
def test_vocabulario_de_financas_e_estagio():
    from cortes_app import heuristica
    tab = heuristica.tabela_lex("motorista")
    lex = heuristica._lex("hoje eu investi no CDB e no Tesouro Selic, a caixinha rendeu e a reserva cresceu. "
                          "Amanhã tem estágio na Mercedes", tab)
    assert lex["financas"] >= 5 and lex["estagio"] == 2
    assert "estagio" not in heuristica.tabela_lex("generico")           # o estágio é só do tema do Danilo
    assert heuristica._lex("a gente foi pra praia", tab)["financas"] == 0


# ---------------------------------------------------------------- P12
def test_estilo_por_canal_com_migracao():
    geral = {"legenda": {"cor": "#00FF00"}}
    cfg = {"aparencia": geral, "canal_padrao": "danilo"}
    assert config.aparencia_salva(cfg, "outro") == geral            # canal sem estilo próprio = o de antes
    cfg["aparencia_canais"] = {"outro": {"legenda": {"cor": "#FF0000"}}}
    assert config.aparencia(dict(cfg, canal_atual="outro"))["legenda"]["cor"] == "#FF0000"
    assert config.aparencia(dict(cfg, canal_atual="danilo"))["legenda"]["cor"] == "#00FF00"


# ---------------------------------------------------------------- H6
def test_pacote_sem_segredos():
    limpo = pacote_canal._sem_segredos({"nome": "X", "api_key": "sk-1", "token_github": "g", "pasta": "D:\\Videos",
                                        "texto": "sk-ant-abc", "sub": {"senha": "1", "ok": 2}, "lista": ["/home/a", "b"]})
    assert limpo == {"nome": "X", "texto": "", "sub": {"ok": 2}, "lista": ["b"]}


def test_pacote_recusa_arquivo_estranho():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pacote.json", json.dumps({"formato": pacote_canal.FORMATO, "versao": 1, "canal": {"id": "x"}}))
        z.writestr("../../fora.txt", "oi")
    with pytest.raises(pacote_canal.ErroPacote):
        pacote_canal.resumo(buf.getvalue())
    with pytest.raises(pacote_canal.ErroPacote):
        pacote_canal.resumo(b"nao e zip")
