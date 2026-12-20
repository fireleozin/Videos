"""1.6.3 (A5): o aviso da prévia que travou sobrevive à tela salvando o plano; "Gerar no modo seguro" chega ao motor;
atualizar confere de novo se ficou ocupado depois de parar a fila da noite."""
import pytest

from cortes_app import atualizacao, fila, pc_api, pipeline


def test_salvar_plano_preserva_previa_travou(cliente, lote_sintetico):
    lote = lote_sintetico()
    plano = pipeline.ler(lote.id, "plano.json")
    plano["cortes"][0].update(previa_travou=True, previa_falha="Tempo esgotado: ffmpeg ficou 120 s sem avançar")
    pipeline.gravar(lote.id, "plano.json", plano)
    novo = cliente.get(f"/api/lotes/{lote.id}").json()["plano"]
    assert novo["cortes"][0]["previa_travou"] is True
    novo["cortes"][0]["titulo_gancho"] = "Outro gancho"
    novo["cortes"][0].pop("previa_travou")                   # a tela (versão velha) não manda: o aviso fica
    novo["cortes"][0].pop("previa_falha")
    novo["cortes"][1]["previa_travou"] = True                # e não consegue inventar um
    assert cliente.put(f"/api/lotes/{lote.id}/plano", json=novo).status_code == 200
    salvo = pipeline.ler(lote.id, "plano.json")
    assert salvo["cortes"][0]["titulo_gancho"] == "Outro gancho"
    assert salvo["cortes"][0]["previa_travou"] is True and "sem avançar" in salvo["cortes"][0]["previa_falha"]
    assert "previa_travou" not in salvo["cortes"][1]


def test_gerar_no_modo_seguro_manda_o_sinal(cliente, lote_sintetico, monkeypatch):
    lote = lote_sintetico()
    pedidos = []
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda etapa, l, *a: pedidos.append((etapa, a)) or 0)
    r = cliente.post(f"/api/lotes/{lote.id}/renderizar", json={"itens": ["C1", "+seguro"]})
    assert r.status_code == 202, r.text
    assert pedidos == [("renderizar", ("C1", "+seguro"))]


def test_atualizar_confere_de_novo_depois_de_parar_a_fila(cliente, monkeypatch):
    from cortes_app import servidor
    monkeypatch.setattr(servidor, "ao_encerrar", lambda: None)
    estado = {"ocupado": "", "parou": 0, "voltou": 0, "iniciou": 0}

    def parar_vigia(*a, **k):
        estado["parou"] += 1
        estado["ocupado"] = "A fila da noite está gerando agora."   # um disparo começou bem nessa hora
        return True
    monkeypatch.setattr(pc_api, "ocupado_para_atualizar", lambda agora=None: estado["ocupado"])
    monkeypatch.setattr(fila, "parar_vigia", parar_vigia)
    monkeypatch.setattr(fila, "iniciar_vigia", lambda *a, **k: estado.__setitem__("voltou", estado["voltou"] + 1))
    monkeypatch.setattr(atualizacao, "iniciar", lambda porta: estado.__setitem__("iniciou", 1) or {"ok": True})
    r = cliente.post("/api/atualizacao/instalar", json={})
    assert r.status_code == 409 and r.json()["detail"]["pode_esperar"] is True
    assert estado == {"ocupado": "A fila da noite está gerando agora.", "parou": 1, "voltou": 1, "iniciou": 0}


def test_atualizar_livre_segue(cliente, monkeypatch):
    from cortes_app import servidor
    monkeypatch.setattr(servidor, "ao_encerrar", lambda: None)
    monkeypatch.setattr(pc_api, "ocupado_para_atualizar", lambda agora=None: "")
    monkeypatch.setattr(fila, "parar_vigia", lambda *a, **k: True)
    monkeypatch.setattr(atualizacao, "iniciar", lambda porta: {"ok": True, "versao": "9.9"})
    r = cliente.post("/api/atualizacao/instalar", json={})
    assert r.status_code == 200 and r.json()["versao"] == "9.9"


def test_esperando_e_ocupou_de_novo_volta_a_esperar(monkeypatch):
    from fastapi import HTTPException
    from cortes_app import servidor
    armou = []

    def ocupado():
        raise HTTPException(status_code=409, detail={"mensagem": "x", "pode_esperar": True})
    monkeypatch.setattr(servidor, "_atualizar_agora", ocupado)

    class Timer:
        def __init__(self, espera, fn, args=()):
            self.fn, self.args = fn, args

        def start(self):
            armou.append(self.args)
    monkeypatch.setattr(servidor.threading, "Timer", Timer)
    with pytest.raises(HTTPException):
        servidor._atualizar_quando_livre()
    assert armou == [(servidor._atualizar_quando_livre,)]


# ---------------------------------------------------------------- 1.6.3 (correções do crítico de funções)
def test_atualizar_com_a_fila_que_nao_parou_responde_ocupado_sem_criar_outra_fila(cliente, monkeypatch):
    """parar_vigia devolveu False (a volta da fila não terminou em 60 s): 409, sem trocar o programa, e a fila
    volta pela mesma thread (iniciar_vigia não cria uma segunda)."""
    from cortes_app import servidor
    monkeypatch.setattr(servidor, "ao_encerrar", lambda: None)
    estado = {"voltou": 0, "iniciou": 0}
    monkeypatch.setattr(pc_api, "ocupado_para_atualizar", lambda agora=None: "")
    monkeypatch.setattr(fila, "parar_vigia", lambda *a, **k: False)
    monkeypatch.setattr(fila, "iniciar_vigia", lambda *a, **k: estado.__setitem__("voltou", estado["voltou"] + 1))
    monkeypatch.setattr(atualizacao, "iniciar", lambda porta: estado.__setitem__("iniciou", 1) or {"ok": True})
    r = cliente.post("/api/atualizacao/instalar", json={})
    assert r.status_code == 409 and r.json()["detail"]["pode_esperar"] is True
    assert estado == {"voltou": 1, "iniciou": 0}


def test_atualizar_nao_trava_o_servidor_enquanto_espera_a_fila(cliente, monkeypatch):
    """Enquanto o parar_vigia espera (até 60 s), outras requisições continuam respondendo."""
    import threading
    import time
    from cortes_app import servidor
    monkeypatch.setattr(servidor, "ao_encerrar", lambda: None)
    monkeypatch.setattr(pc_api, "ocupado_para_atualizar", lambda agora=None: "")
    solta = threading.Event()
    monkeypatch.setattr(fila, "parar_vigia", lambda *a, **k: solta.wait(10) or True)
    monkeypatch.setattr(atualizacao, "iniciar", lambda porta: {"ok": True})
    resp = {}
    th = threading.Thread(target=lambda: resp.update(r=cliente.post("/api/atualizacao/instalar", json={})))
    th.start()
    time.sleep(0.3)
    t0 = time.monotonic()
    assert cliente.get("/api/lotes").status_code == 200
    assert time.monotonic() - t0 < 3, "o laço do servidor ficou preso esperando a fila"
    solta.set()
    th.join(10)
    assert resp["r"].status_code == 200


def test_iniciar_vigia_com_a_volta_ainda_rodando_nao_cria_segunda_thread(app_isolado, monkeypatch):
    import threading
    import time
    solta = threading.Event()
    monkeypatch.setattr(fila, "processar", lambda: solta.wait(10))
    monkeypatch.setattr(fila, "checar_retomar", lambda: None)
    monkeypatch.setattr(fila, "tem_pendentes", lambda: False)
    fila.iniciar_vigia(intervalo=0.01)
    try:
        time.sleep(0.2)
        th = fila._vigia["th"]
        assert fila.parar_vigia(espera=0.2) is False
        monkeypatch.setattr(th, "join", lambda timeout=None: None)     # não espera os 5 s no teste
        fila.iniciar_vigia(intervalo=0.01)
        assert fila._vigia["th"] is th and not fila._vigia["parar"].is_set()
        assert sum(1 for t in threading.enumerate() if t.name == "fila_noite") == 1
    finally:
        solta.set()
        fila.parar_vigia(espera=5)


def test_lote_mostra_modo_seguro(cliente, lote_sintetico):
    lote = lote_sintetico()
    assert cliente.get(f"/api/lotes/{lote.id}").json()["modo_seguro"] is False
    pipeline._marcar_modo_seguro(lote.id, True)
    assert cliente.get(f"/api/lotes/{lote.id}").json()["modo_seguro"] is True
    assert [x for x in cliente.get("/api/lotes").json() if x["id"] == lote.id][0]["modo_seguro"] is True
    dados = pipeline.ler(lote.id, "lote.json")
    dados.pop("modo_seguro")
    pipeline.gravar_lote(lote.id, dados)          # quem grava o lote.json sem o campo não apaga a marca
    assert pipeline.ler(lote.id, "lote.json")["modo_seguro"] is True


def test_detalhe_do_lote_traz_largura_e_altura_dos_videos(cliente, lote_sintetico):
    lote = lote_sintetico()
    v = cliente.get(f"/api/lotes/{lote.id}").json()["videos"][0]
    assert (v["largura"], v["altura"]) == (640, 360)          # vídeo sintético "deitado"
    dados = pipeline.ler(lote.id, "lote.json")
    dados["videos"][0]["caminho"] = str(lote.pasta / "sumiu.mp4")
    pipeline.gravar(lote.id, "lote.json", dados)
    v = cliente.get(f"/api/lotes/{lote.id}").json()["videos"][0]
    assert v["largura"] is None and v["altura"] is None


def test_pc_desligou_no_meio_da_geracao_vira_erro_com_o_que_ficou_pronto(cliente, lote_sintetico, monkeypatch):
    """O processo do render morreu (PC desligou): ao reabrir, a barra não fica parada; o lote vira erro com
    "X de Y prontos" e os que faltaram ficam com erro_render (a tela oferece tentar de novo só eles)."""
    import time
    lote = lote_sintetico()
    plano = pipeline.ler(lote.id, "plano.json")
    plano["cortes"][3]["aprovado"] = plano["cortes"][4]["aprovado"] = False
    for k in (0, 1):
        arq = lote.pasta / "prontos" / f"c{k}.mp4"
        arq.write_bytes(b"ok")
        plano["cortes"][k]["arquivo"] = str(arq)
    pipeline.gravar(lote.id, "plano.json", plano)
    pipeline.gravar(lote.id, "status.json", {"etapa": "renderizando", "progresso": 0.5, "mensagem": "Vídeo 3 de 3",
                                             "pid": 999999, "pid_criado": 1.0, "atualizado": time.time() - 120,
                                             "grupo": "renderizando", "inicio": time.time() - 600})
    r = cliente.get(f"/api/lotes/{lote.id}").json()
    assert r["etapa"] == "erro"
    assert "o app fechou no meio: 2 de 3 vídeos prontos" in r["erro"]
    assert "C1" not in r["erro"] and "C3" not in r["erro"]
    cortes = pipeline.ler(lote.id, "plano.json")["cortes"]
    assert "erro_render" not in cortes[0] and "erro_render" not in cortes[1]
    assert "desligou" in cortes[2]["erro_render"] and "erro_render" not in cortes[3]
    assert pipeline.ler(lote.id, "status.json")["etapa"] == "erro", "gravado de vez (não recalcula a cada abertura)"
    # "Tentar de novo" (só os que faltaram) é aceito: o lote não está mais "ocupado"
    pedidos = []
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda etapa, l, *a: pedidos.append(a) or 0)
    assert cliente.post(f"/api/lotes/{lote.id}/renderizar", json={"itens": ["C3"]}).status_code == 202
    assert pedidos == [("C3",)]
