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
