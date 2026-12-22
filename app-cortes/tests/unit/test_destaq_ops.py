"""Destaq Cut: operações do projeto (validar, aplicar, confirmar, desfazer, refazer)."""
import copy
import json
import random
import subprocess
import sys
from pathlib import Path

import pytest

from cortes_app.destaq import ops

VIDEOS = [{"id": "V1", "nome": "a.mp4", "dur": 120.0}, {"id": "V2", "nome": "b.mp4", "dur": 60.5}, {"id": "V3", "nome": "c.mp4", "dur": 30.0}]


V4 = {"id": "V4", "nome": "d.mp4", "dur": 45.0}


def proj(videos=VIDEOS):
    return ops.novo_projeto("p1", "Teste", videos=videos)


def faz(p, *lista, por="mao"):
    r = ops.executar(p, list(lista), por)
    assert not r["recusadas"], r["recusadas"]
    return r["projeto"]


def recusa(p, op):
    x, motivo = ops.validar(op, p)
    assert x is None and motivo and motivo[-1] in ".?…", (x, motivo)
    return motivo


def pedacos(p):
    return [(t["video"], t["inicio"], t["fim"]) for t in p["trechos"]]


def cortar(v, a, b, **k):
    return {"op": "trecho.cortar", "video": v, "inicio": a, "fim": b, **k}


def texto(s="OI", v="V1", a=10.0, **k):
    return {"op": "texto.inserir", "video": v, "inicio": a, "texto": s, **k}


# ------------------------------------------------------------------------------------------------ cortes
def test_corte_no_meio_divide_e_desfaz_junta():
    p = proj()
    r = ops.executar(p, [cortar("V1", 30, 40)])
    n = r["projeto"]
    assert pedacos(n)[:2] == [("V1", 0.0, 30.0), ("V1", 40.0, 120.0)] and [t["id"] for t in n["trechos"][:2]] == ["t1", "t4"]
    volta = ops.executar(n, r["inversas"], interno=True)
    assert volta["projeto"]["trechos"] == p["trechos"]
    de_novo = ops.executar(volta["projeto"], volta["inversas"], interno=True)["projeto"]
    assert de_novo["trechos"] == n["trechos"]                       # o refazer devolve os mesmos ids


def test_desfazer_corte_antigo_nao_estraga_o_novo():
    p = ops.registrar(proj(), [cortar("V1", 30, 40)])["projeto"]
    p = ops.registrar(p, [cortar("V1", 60, 70)])["projeto"]
    p = ops.desfazer(p, 1)["projeto"]
    assert pedacos(p)[:2] == [("V1", 0.0, 60.0), ("V1", 70.0, 120.0)]
    p = ops.desfazer(p, 2)["projeto"]
    assert p["trechos"] == proj()["trechos"]


def test_cortes_que_se_encostam_e_se_cruzam():
    p = ops.registrar(proj(), [cortar("V1", 30, 40)])["projeto"]
    p = ops.registrar(p, [cortar("V1", 35, 50)])["projeto"]         # só 40-50 é novo
    assert pedacos(p)[:2] == [("V1", 0.0, 30.0), ("V1", 50.0, 120.0)]
    p = ops.desfazer(p, 1)["projeto"]                               # vale o que o 2 pediu: 35-50 continua fora
    assert pedacos(p)[:2] == [("V1", 0.0, 35.0), ("V1", 50.0, 120.0)]
    assert ops.desfazer(p, 2)["projeto"]["trechos"] == proj()["trechos"]


def test_desfazer_corte_pequeno_dentro_de_um_maior_nao_abre_clarao():
    p = ops.registrar(proj(), [cortar("V1", 50, 50.4)])["projeto"]
    p = ops.registrar(p, [cortar("V1", 40, 60)])["projeto"]
    r = ops.desfazer(p, 1)
    assert pedacos(r["projeto"])[:2] == [("V1", 0.0, 40.0), ("V1", 60.0, 120.0)] and "outro corte" in r["avisos"][0]["texto"]
    p = ops.desfazer(r["projeto"], 2)["projeto"]                    # e o grande, desfeito, traz tudo de volta
    assert p["trechos"] == proj()["trechos"]
    p = ops.refazer(p, 1)["projeto"]
    assert pedacos(p)[:2] == [("V1", 0.0, 50.0), ("V1", 50.4, 120.0)]
    assert not ops.desfazer(p, 1)["avisos"]


def test_lasca_entre_cortes_desfeitos_fora_de_ordem_nao_se_perde():
    p = proj()
    for a, b in ((25.707, 32.707), (12.757, 32.757), (14.36, 34.36)):       # 32,707-32,757 só o segundo tira
        p = ops.registrar(p, [cortar("V2", a, b)])["projeto"]
    for n in (2, 1, 3):
        p = ops.desfazer(p, n)["projeto"]
    assert p["trechos"] == proj()["trechos"]


def test_desfazer_o_aparar_depois_de_outro_corte_no_mesmo_pedaco():
    p = ops.registrar(proj(), [{"op": "trecho.aparar", "trecho": "t1", "inicio": 20, "fim": 100}])["projeto"]
    p = ops.registrar(p, [cortar("V1", 60, 70)])["projeto"]
    p = ops.registrar(p, [cortar("V1", 15, 25)])["projeto"]
    p = ops.desfazer(p, 1)["projeto"]
    assert pedacos(p)[:3] == [("V1", 0.0, 15.0), ("V1", 25.0, 60.0), ("V1", 70.0, 120.0)]


def test_desfazer_o_devolver_e_o_corte_em_qualquer_ordem():
    p = ops.registrar(proj(), [cortar("V1", 30, 40)])["projeto"]
    p = ops.registrar(p, [{"op": "trecho.devolver", "video": "V1", "inicio": 33, "fim": 36}])["projeto"]
    q = ops.desfazer(p, 1)["projeto"]                               # sem o corte, não falta nada
    assert q["trechos"] == proj()["trechos"] and ops.desfazer(q, 2)["projeto"]["trechos"] == proj()["trechos"]
    q = ops.desfazer(ops.desfazer(p, 2)["projeto"], 1)["projeto"]
    assert q["trechos"] == proj()["trechos"]


def test_refazer_apagar_nao_leva_o_que_ja_estava_separado():
    """Apagar a metade da esquerda de uma velocidade dividida, desfazer e refazer: a da direita fica."""
    p = ops.registrar(proj(), [{"op": "efeito.inserir", "tipo": "velocidade", "velocidade": 4, "video": "V1", "inicio": 10, "fim": 40}])["projeto"]
    p = ops.registrar(p, [{"op": "efeito.inserir", "tipo": "velocidade", "velocidade": 0.5, "video": "V1", "inicio": 20, "fim": 30}])["projeto"]
    assert [i["id"] for i in p["itens"]] == ["i1", "i2", "i3"] and p["itens"][1]["parte_de"] == "i1"
    p = ops.registrar(p, [{"op": "item.apagar", "id": "i1"}])["projeto"]
    q = ops.refazer(ops.desfazer(p)["projeto"])["projeto"]
    assert [i["id"] for i in q["itens"]] == ["i2", "i3"]
    assert [i["id"] for i in ops.desfazer(p, 1)["projeto"]["itens"]] == ["i3"]       # mas desfazer a inserção leva a metade


def test_neto_sai_com_o_avo_mesmo_sem_o_pai():
    vel = {"op": "efeito.inserir", "tipo": "velocidade", "video": "V1"}
    p = ops.registrar(proj(), [{**vel, "velocidade": 4, "inicio": 10, "fim": 60}])["projeto"]
    p = ops.registrar(p, [{**vel, "velocidade": 0.5, "inicio": 20, "fim": 30}])["projeto"]          # i1 | i2 (de i1)
    p = ops.registrar(p, [{**vel, "velocidade": 2, "inicio": 40, "fim": 50}])["projeto"]            # i2 | i4 (de i2)
    neto = next(i for i in p["itens"] if i["inicio"] == 50)
    p = ops.registrar(p, [{"op": "item.apagar", "id": neto["parte_de"]}])["projeto"]
    p = ops.desfazer(p, 1)["projeto"]
    assert {i["velocidade"] for i in p["itens"]} == {0.5, 2}


def test_copias_desfeitas_nao_se_misturam():
    cop = {"op": "trecho.copiar", "video": "V3", "inicio": 0, "fim": 5, "antes_de": None}
    p = ops.desfazer(ops.registrar(proj(), [cop])["projeto"])["projeto"]
    p = ops.registrar(p, [{**cop, "inicio": 3, "fim": 9}])["projeto"]
    p = ops.refazer(p, 1)["projeto"]
    assert len({t.get("copia") for t in p["trechos"] if t.get("copia")}) == 2
    p = ops.desfazer(p, 1)["projeto"]
    assert [x[1:] for x in pedacos(p) if x[0] == "V3"] == [(0.0, 30.0), (3.0, 9.0)]


def test_desfazer_a_copia_leva_junto_o_que_foi_esticado_nela():
    """Repetiu um trecho e depois esticou a cópia: desfazer o "Repetiu" não pode deixar a parte esticada solta no vídeo."""
    p = ops.registrar(proj(), [{"op": "trecho.copiar", "trecho": "t1", "antes_de": None}])["projeto"]
    copia = next(t["id"] for t in p["trechos"] if t.get("copia"))
    p = ops.registrar(p, [{"op": "trecho.aparar", "trecho": copia, "inicio": 20, "fim": 40}])["projeto"]
    p = ops.registrar(p, [{"op": "trecho.aparar", "trecho": copia, "fim": 80}])["projeto"]
    cheio = p["trechos"]
    p = ops.desfazer(p, 1)["projeto"]
    assert p["trechos"] == proj()["trechos"]
    for n in (2, 3):                                                # mexer nos pedidos da cópia que não existe não a traz de volta
        p = ops.desfazer(p, n)["projeto"]
        assert p["trechos"] == proj()["trechos"], n
    for n in (3, 2, 1):
        p = ops.refazer(p, n)["projeto"]
    assert [(t["inicio"], t["fim"], t.get("copia")) for t in p["trechos"]] == [(t["inicio"], t["fim"], t.get("copia")) for t in cheio]


def test_copia_de_pedido_que_saiu_da_lista_continua_no_video(monkeypatch):
    monkeypatch.setattr(ops, "MAX_PEDIDOS", 60)
    p = ops.registrar(proj(), [{"op": "trecho.copiar", "video": "V1", "inicio": 10, "fim": 20, "antes_de": None}])["projeto"]
    copia = next(t["id"] for t in p["trechos"] if t.get("copia"))
    for k in range(70):
        p = ops.registrar(p, [texto(str(k), a=1 + k / 10)])["projeto"]
    assert p["pedidos"][0]["n"] > 1                                 # o "Repetiu" já não está na lista
    p = ops.registrar(p, [{"op": "trecho.aparar", "trecho": copia, "fim": 30}])["projeto"]
    n = p["pedidos"][-1]["n"]
    p = ops.registrar(p, [cortar("V1", 50, 60)])["projeto"]
    p = ops.desfazer(p, n)["projeto"]
    assert [(t["inicio"], t["fim"]) for t in p["trechos"] if t.get("copia")] == [(10.0, 20.0)]
    p = ops.refazer(p, n)["projeto"]
    assert [(t["inicio"], t["fim"]) for t in p["trechos"] if t.get("copia")] == [(10.0, 30.0)]


def test_dois_pedidos_que_esperavam_valem_na_ordem_em_que_entraram():
    """O 1 esperou e tirou 10-30; o 3 também esperou e, depois dele, devolveu 15-25. Mexer em outro pedido não troca a ordem."""
    p = ops.pendurar(proj(), ESPERA)["projeto"]                     # 1
    p = ops.registrar(p, [cortar("V2", 5, 8)])["projeto"]           # 2
    p = ops.pendurar(p, ESPERA)["projeto"]                          # 3
    a, b = [x["id"] for x in p["pendencias"]]
    p = ops.atender(p, a, [cortar("V1", 10, 30)])["projeto"]
    p = ops.atender(p, b, [{"op": "trecho.devolver", "video": "V1", "inicio": 15, "fim": 25}])["projeto"]
    certo = [x for x in pedacos(p) if x[0] == "V1"]
    assert certo == [("V1", 0.0, 10.0), ("V1", 15.0, 25.0), ("V1", 30.0, 120.0)]
    for _ in range(2):
        p = ops.desfazer(p, 2)["projeto"]
        assert [x for x in pedacos(p) if x[0] == "V1"] == certo
        p = ops.refazer(p, 2)["projeto"]
        assert [x for x in pedacos(p) if x[0] == "V1"] == certo


def test_trazer_videos_num_projeto_aberto_e_um_pedido():
    v5 = {"id": "V5", "nome": "e.mp4", "dur": 10.0}
    p = ops.registrar(proj(), [cortar("V1", 30, 40)])["projeto"]
    r = ops.trazer_videos(p, [V4, v5], antes_de="t2", quando="2026-12-22T10:00:00", uid="v-1")
    p = r["projeto"]
    assert r["pedido"]["resumo"] == "Trouxe 2 vídeos" and r["pedido"]["n"] == 2 and r["pedido"]["quando"]
    assert [x[0] for x in pedacos(p)] == ["V1", "V1", "V4", "V5", "V2", "V3"] and [v["id"] for v in p["videos"]][-2:] == ["V4", "V5"]
    assert ops.trazer_videos(p, [V4, v5], uid="v-1")["projeto"]["trechos"] == p["trechos"]      # a tela reenviou: nada dobra
    assert ops.ponto(r["pedido"], p) == {"video": "V4", "s": 0.0}
    p = ops.registrar(p, [cortar("V4", 10, 20)])["projeto"]
    cheio = p["trechos"]
    p = ops.desfazer(p, 2)["projeto"]                               # sem o vídeo, o corte dentro dele não deixa sobra
    assert pedacos(p) == [("V1", 0.0, 30.0), ("V1", 40.0, 120.0), ("V2", 0.0, 60.5), ("V3", 0.0, 30.0)]
    p = ops.desfazer(p, 3)["projeto"]
    assert "V4" not in [x[0] for x in pedacos(p)]
    p = ops.refazer(ops.refazer(p, 3)["projeto"], 2)["projeto"]
    assert pedacos(p) == [(t["video"], t["inicio"], t["fim"]) for t in cheio]
    p = ops.desfazer(ops.desfazer(ops.desfazer(p, 2)["projeto"], 1)["projeto"], 3)["projeto"]
    assert p["trechos"] == proj()["trechos"]


def test_video_que_ainda_esta_baixando_entra_quando_chega():
    r = ops.trazer_videos(proj(), [{"id": "V4", "nome": "link", "dur": None}], uid="a")
    p = r["projeto"]
    assert r["pedido"] is None and p["rev"] == 1 and len(p["videos"]) == 4 and pedacos(p) == pedacos(proj())
    r = ops.trazer_videos(p, [{**V4, "fps": 30}], por="app")
    assert r["pedido"]["resumo"] == "Trouxe o vídeo “d.mp4”" and pedacos(r["projeto"])[-1] == ("V4", 0.0, 45.0)
    assert ops.video(r["projeto"], "V4")["fps"] == 30 and len(r["projeto"]["videos"]) == 4
    assert ops.trazer_videos(r["projeto"], [V4])["pedido"] is None                              # já está lá
    assert "já está na linha" in recusa(r["projeto"], {"op": "video.inserir", "video": "V4"})
    assert "não está pronto" in recusa(p, {"op": "video.inserir", "video": "V4"})


def test_nao_e_dado_pessoal_solta_uma_fala_so():
    """"Peguei a Rua do Porto 25 reais": a pessoa diz que não é endereço. Nunca vale para o vídeo inteiro nem vem da IA."""
    p = ops.registrar(proj(), [{"op": "dado.ignorar", "video": "V1", "inicio": 12, "fim": 14.5}])["projeto"]
    assert p["dados_ignorados"] == [{"id": "b1", "video": "V1", "inicio": 12.0, "fim": 14.5}]
    assert "Escolha só" in recusa(p, {"op": "dado.ignorar", "video": "V1", "inicio": 0, "fim": 120})
    assert not ops.OPS["dado.ignorar"]["ia"] and not ops.OPS["placa.ignorar"]["ia"]
    assert ops.desfazer(p)["projeto"]["dados_ignorados"] == []


def test_borrao_que_segue_comeca_em_volta_do_instante_marcado():
    area = {"op": "desfoque.inserir", "video": "V1", "x": .1, "y": .2, "w": .3, "h": .1}
    p = faz(proj(), {**area, "s": 40.5, "segue": True, "motivo": "placa"}, {**area, "s": 9}, {**area, "inicio": 118.5, "segue": True})
    a, b, c = p["desfoques"]
    assert (a["s"], a["inicio"], a["fim"], a["segue"], a["estado"]) == (40.5, 40.5, 43.5, True, "seguindo")
    assert (b["inicio"], b["fim"]) == (0.0, 120.0) and not {"s", "segue", "estado"} & set(b)       # parado: o vídeo todo, como antes
    assert (c["s"], c["inicio"], c["fim"]) == (118.5, 118.5, 120.0)
    assert "só vai até" in recusa(p, {**area, "s": 300, "segue": True})


def test_mudar_o_borrao_sem_apagar_e_por_de_novo():
    p = faz(proj(), {"op": "desfoque.inserir", "video": "V1", "x": .1, "y": .2, "w": .3, "h": .1, "s": 40, "segue": True})
    d = p["desfoques"][0]
    d.update(estado="pronto", trilha=[[38.0, .1, .2, .3, .1], [46.0, .4, .2, .3, .1]], inicio=38.0, fim=46.0)       # o preparo achou o caminho
    r = ops.registrar(p, [{"op": "desfoque.mudar", "id": "d1", "inicio": 39}])
    e = r["projeto"]["desfoques"][0]
    assert (e["id"], e["inicio"], e["fim"], e["estado"]) == ("d1", 39.0, 46.0, "pronto") and e["trilha"] == d["trilha"]      # encurtou: serve
    assert ops.desfazer(r["projeto"])["projeto"]["desfoques"] == [d]
    e = faz(p, {"op": "desfoque.mudar", "id": "d1", "fim": 50})["desfoques"][0]
    assert e["estado"] == "seguindo" and e["trilha"] == d["trilha"]                                 # esticou: o que já achou continua valendo
    r = ops.registrar(p, [{"op": "desfoque.mudar", "id": "d1", "x": .8, "s": 44}])
    e = r["projeto"]["desfoques"][0]
    assert (e["x"], e["w"], e["s"], e["estado"]) == (.8, .2, 44.0, "seguindo") and "trilha" not in e
    assert ops.desfazer(r["projeto"])["projeto"]["desfoques"] == [d]
    e = faz(p, {"op": "desfoque.mudar", "id": "d1", "segue": False})["desfoques"][0]
    assert not {"segue", "s", "trilha", "estado"} & set(e)
    assert "antes do começo" in recusa(p, {"op": "desfoque.mudar", "id": "d1", "inicio": 60})
    assert "o que mudar" in recusa(p, {"op": "desfoque.mudar", "id": "d1"}) and recusa(p, {"op": "desfoque.mudar", "id": "d9", "fim": 3})


def test_resumo_da_altura_e_do_tamanho_da_legenda_em_palavras():
    def diz(p, chave, v):
        return ops.registrar(p, [{"op": "regra.definir", "chave": f"legenda.{chave}", "valor": v}])["pedido"]["resumo"]
    p = proj()
    assert [diz(p, "altura", v) for v in (20, 50, 62, 90)] == [
        "Legenda mais para cima, no alto da tela", "Legenda mais para cima, no meio da tela", "Legenda mais para cima, embaixo",
        "Legenda mais para baixo, embaixo"]
    q = faz(p, {"op": "regra.definir", "chave": "legenda.altura", "valor": 20})
    assert diz(q, "altura", 30) == "Legenda mais para baixo, no alto da tela"
    assert (diz(p, "tamanho", 130), diz(p, "tamanho", 80)) == ("Legenda maior (130%)", "Legenda menor (80%)")


def test_pergunta_que_ja_recebeu_outra_fala_so_responde_pelo_botao():
    p = ops.pendurar(proj(), {"tipo": "confirmar", "resumo": "", "pergunta": "Tiro 30 s?", "ops": [cortar("V1", 10, 40)]}, frase_pedida="tira a água")["projeto"]
    q = ops.so_botao(p)
    assert q["pendencias"][0]["so_botao"] is True and "so_botao" not in p["pendencias"][0] and ops.so_botao(q) is None
    r = ops.trocar_pendencia(q, q["pendencias"][0]["id"], {"tipo": "escolher", "pergunta": "Qual destas?", "opcoes": []})
    assert "so_botao" not in r["pendencias"][0]                     # pergunta nova no mesmo cartão: vale a próxima fala
    espera = ops.pendurar(proj(), {"tipo": "esperando", "resumo": "Faço quando ouvir."})["projeto"]
    assert ops.so_botao(espera) is None                             # quem espera a fala não é pergunta


def test_resumo_diz_qual_cor():
    nomes = {"#FFFFFF": "branca", "#fff": "branca", "#FFD400": "amarela", "#3EE58A": "verde", "#FF4040": "vermelha", "#3FA9FF": "azul", "#000000": "preta",
             "#FF8A1F": "laranja", "#FF6EC7": "rosa", "#B8BDC4": "cinza", "#C8A2F0": "lilás"}
    for cor, nome in nomes.items():
        assert ops.nome_da_cor(cor).split("-")[0] == nome, (cor, ops.nome_da_cor(cor))
    r = ops.registrar(proj(), [{"op": "regra.definir", "chave": "legenda.cor", "valor": "#FFD400"}])
    assert r["pedido"]["resumo"] == "Cor da legenda: amarela"


def test_voltar_a_proteger_mesmo_sem_o_pedido_antigo():
    c = {"video": "V1", "inicio": 5, "fim": 8}
    p = faz(proj(), {"op": "placa.ignorar", **c, "x": .1, "y": .1, "w": .2, "h": .1}, {"op": "dado.ignorar", **c})
    p["pedidos"] = []                       # a lista de pedidos é curta: o antigo já saiu
    r = ops.registrar(p, [{"op": "placa.voltar", "id": "p1"}, {"op": "dado.voltar", "id": "b1"}])
    q = r["projeto"]
    assert not q["placas_ignoradas"] and not q["dados_ignorados"] and r["pedido"]["resumo"].startswith("Voltou a borrar uma placa")
    assert ops.confirma([{"op": "placa.voltar", "id": "p1"}], p, por="mao") is None                 # proteger de novo não pergunta
    volta = ops.desfazer(q)["projeto"]
    assert volta["placas_ignoradas"] == p["placas_ignoradas"] and volta["dados_ignorados"] == p["dados_ignorados"]


def test_zoom_mirado_num_ponto():
    z = {"op": "efeito.inserir", "tipo": "zoom", "video": "V1", "inicio": 5}
    p = faz(proj(), {**z, "x_pct": 80}, {**z, "inicio": 20}, {**z, "tipo": "tremor", "inicio": 30, "x_pct": 10, "y_pct": 10})
    assert [(i.get("x_pct"), i.get("y_pct")) for i in p["itens"]] == [(80.0, 40.0), (None, None), (None, None)]
    p = faz(p, {"op": "efeito.mudar", "id": "i2", "x_pct": 25, "y_pct": 130})
    assert (p["itens"][1]["x_pct"], p["itens"][1]["y_pct"]) == (25.0, 100.0)


def test_mover_a_imagem_num_pedaco_e_no_video_todo():
    livre = {"op": "enquadramento.definir", "video": "V1", "modo": "livre", "x_pct": 30, "escala": 1.5}
    r1 = ops.registrar(proj(), [{**livre, "inicio": 10, "fim": 30}])
    p = r1["projeto"]
    assert r1["pedido"]["resumo"].startswith("Moveu a imagem")
    assert p["enquadramento"] == {"V1": {"partes": [{"id": "q1", "video": "V1", "inicio": 10.0, "fim": 30.0, "modo": "livre", "x_pct": 30.0,
                                                    "y_pct": 50.0, "escala": 1.5}]}}
    p = ops.registrar(p, [{"op": "enquadramento.definir", "video": "V1", "modo": "rosto", "inicio": 18, "fim": 20}])["projeto"]      # por cima
    assert [(x["inicio"], x["fim"], x["modo"]) for x in p["enquadramento"]["V1"]["partes"]] == [(10, 18, "livre"), (20, 30, "livre"), (18, 20, "rosto")]
    p = ops.registrar(p, [{**livre, "video": "V2"}])["projeto"]                                 # o vídeo todo, à mão
    assert [(x["inicio"], x["fim"]) for x in p["enquadramento"]["V2"]["partes"]] == [(0.0, 60.5)]
    tudo = ops.registrar(p, [{"op": "enquadramento.definir", "video": "V1", "modo": "cinema"}])["projeto"]
    assert tudo["enquadramento"]["V1"] == {"modo": "cinema"} and limpo(ops.desfazer(tudo)["projeto"]) == limpo(p)
    q = ops.desfazer(p, 1)["projeto"]                               # tira o 1º sem levar o 2º nem o do outro vídeo
    assert [(x["inicio"], x["fim"], x["modo"]) for x in q["enquadramento"]["V1"]["partes"]] == [(18, 20, "rosto")] and "V2" in q["enquadramento"]
    q = ops.desfazer(ops.desfazer(q, 2)["projeto"], 3)["projeto"]
    assert q["enquadramento"] == {}
    assert "meio segundo" in recusa(p, {**livre, "inicio": 5, "fim": 5.2})


def test_primeiro_pedido_do_projeto_e_trazer_um_video():
    """Sem nenhum pedido antes, o vídeo novo não pode virar "o começo": Ctrl+Z tira."""
    p = ops.trazer_videos(proj(), [V4])["projeto"]
    assert ops.desfazer(p)["projeto"]["trechos"] == proj()["trechos"]


def test_pedido_antigo_que_saiu_da_lista_continua_valendo(monkeypatch):
    monkeypatch.setattr(ops, "MAX_PEDIDOS", 60)
    p = ops.registrar(proj(), [cortar("V1", 30, 40)])["projeto"]
    for k in range(70):
        p = ops.registrar(p, [texto(str(k), a=1 + k / 10)])["projeto"]
    assert p["pedidos"][0]["n"] > 1 and len(p["pedidos"]) == 60
    p = ops.registrar(p, [cortar("V1", 35, 50)])["projeto"]
    while any(x["ligado"] for x in p["pedidos"]):
        p = ops.desfazer(p)["projeto"]
    assert pedacos(p)[:2] == [("V1", 0.0, 30.0), ("V1", 40.0, 120.0)]


def test_corte_da_ponta_e_do_video_inteiro_volta_no_lugar():
    p = proj()
    n = ops.registrar(p, [cortar("V2", 0, 60.5)])["projeto"]
    assert [t["video"] for t in n["trechos"]] == ["V1", "V3"]
    assert ops.desfazer(n)["projeto"]["trechos"] == p["trechos"]
    n = ops.registrar(p, [cortar("V1", 0, 5)])["projeto"]
    assert pedacos(n)[0] == ("V1", 5.0, 120.0) and ops.desfazer(n)["projeto"]["trechos"] == p["trechos"]


def test_sobra_minuscula_sai_junto():
    n = faz(proj(), cortar("V1", 0.05, 119.95), )
    assert [t["video"] for t in n["trechos"]] == ["V2", "V3"]


def test_nunca_apaga_o_video_inteiro():
    p = proj(VIDEOS[:1])
    assert "inteiro" in recusa(p, cortar("V1", 0, 120))
    assert "já está fora" in recusa(faz(p, cortar("V1", 10, 20)), cortar("V1", 12, 18))
    assert "2:00" in recusa(p, cortar("V1", 130, 140))


def test_devolver_por_intervalo():
    p = faz(proj(), cortar("V1", 30, 40), cortar("V1", 60, 70))
    p = faz(p, {"op": "trecho.devolver", "video": "V1", "inicio": 30, "fim": 40})
    assert pedacos(p)[:2] == [("V1", 0.0, 60.0), ("V1", 70.0, 120.0)]
    assert "já está no vídeo" in recusa(p, {"op": "trecho.devolver", "video": "V1", "inicio": 5, "fim": 15})
    p = faz(proj(), cortar("V2", 0, 60.5))
    p = faz(p, {"op": "trecho.devolver", "video": "V2", "inicio": 10, "fim": 20})
    assert pedacos(p) == [("V1", 0.0, 120.0), ("V2", 10.0, 20.0), ("V3", 0.0, 30.0)]


def test_dividir_mover_aparar_e_copiar():
    p = faz(proj(), {"op": "trecho.dividir", "trecho": "t1", "em": 50})
    assert pedacos(p)[:2] == [("V1", 0.0, 50.0), ("V1", 50.0, 120.0)]
    p = faz(p, {"op": "trecho.mover", "trecho": "t3", "antes_de": "t1"})
    assert [t["id"] for t in p["trechos"]] == ["t3", "t1", "t4", "t2"]
    p = faz(p, {"op": "trecho.aparar", "trecho": "t1", "fim": 45.5})
    assert ("V1", 0.0, 45.5) in pedacos(p)
    recusa(p, {"op": "trecho.aparar", "trecho": "t1", "inicio": 45.45})
    p = faz(p, {"op": "trecho.copiar", "trecho": "t4", "antes_de": "t3"})
    assert p["trechos"][0]["copia"] == 1 and pedacos(p)[0] == ("V1", 50.0, 120.0)
    recusa(p, {"op": "trecho.dividir", "trecho": "t1", "em": 0.02})
    recusa(p, {"op": "trecho.mover", "trecho": "t1", "antes_de": "t1"})


def test_copiar_parte_ja_cortada_respeita_o_corte():
    p = faz(proj(), cortar("V1", 30, 40), {"op": "trecho.copiar", "video": "V1", "inicio": 20, "fim": 50, "antes_de": "t1"})
    assert pedacos(p)[:4] == [("V1", 20.0, 30.0), ("V1", 40.0, 50.0), ("V1", 0.0, 30.0), ("V1", 40.0, 120.0)]
    assert [t.get("copia") for t in p["trechos"][:3]] == [1, 1, None]


def test_corte_pega_o_original_ou_o_pedaco_indicado():
    p = faz(proj(), {"op": "trecho.copiar", "trecho": "t1", "antes_de": "t1"})
    copia = p["trechos"][0]["id"]
    q = faz(p, cortar("V1", 30, 40))
    assert pedacos(q)[0] == ("V1", 0.0, 120.0) and pedacos(q)[1] == ("V1", 0.0, 30.0)
    q = faz(p, cortar("V1", 30, 40, trecho=copia))
    assert pedacos(q)[:3] == [("V1", 0.0, 30.0), ("V1", 40.0, 120.0), ("V1", 0.0, 120.0)]


# ------------------------------------------------------------------------------------------------ itens
def test_texto_padroes_limites_e_lixo():
    p = faz(proj(), texto("  R$ 300  NO   BOLSO "))
    it = p["itens"][0]
    assert (it["id"], it["fim"], it["estilo"], it["pos"], it["texto"]) == ("i1", 12.5, "contorno", {"modo": "alta"}, "R$ 300 NO BOLSO")
    sujo = ops.validar(texto("{\\pos(0,0)}oi\u202egnp\u200b\x07 👩\u200d👩\u200d👧"), p)[0]["texto"]
    assert sujo == "(/pos(0,0))oignp 👩\u200d👩\u200d👧"
    assert "160" in recusa(p, texto("a" * 161))
    recusa(p, texto("   "))
    recusa(p, texto(v="V9"))
    recusa(p, texto(a=float("nan")))
    recusa(p, texto(a=500))
    assert ops.validar(texto(a=119.9), p)[0]["fim"] == 120.0
    assert ops.validar(texto(tamanho=9999, pos={"x_pct": -5, "y_pct": 50}), p)[0]["tamanho"] == 250


def test_item_em_parte_cortada_recusa_e_volta_a_aparecer():
    p = faz(proj(), texto(a=35), cortar("V1", 30, 40))
    assert ops.trecho_do_item(p, p["itens"][0]) is None
    assert "cortado" in recusa(p, texto(a=33))
    p = faz(p, {"op": "trecho.devolver", "video": "V1", "inicio": 30, "fim": 40})
    assert ops.trecho_do_item(p, p["itens"][0])["id"] == "t1"


def test_item_na_copia_fica_na_copia():
    p = faz(proj(), {"op": "trecho.copiar", "trecho": "t1", "antes_de": "t1"})
    copia = p["trechos"][0]["id"]
    p = faz(p, texto("A"), texto("B", trecho=copia), {"op": "trecho.dividir", "trecho": copia, "em": 5})
    a, b = p["itens"]
    assert ops.trecho_do_item(p, a)["id"] == "t1" and "copia" not in a
    assert ops.trecho_do_item(p, b)["inicio"] == 5.0 and b["copia"] == 1        # segue na metade certa depois de dividir
    assert a["trecho"] == "t1" and b["trecho"] == ops.trecho_do_item(p, b)["id"]
    p = faz(p, cortar("V1", 5, 30, trecho=b["trecho"]))
    assert p["itens"][1]["trecho"] == "-"                                       # cortado: não pula para o outro
    sem = faz(p, *[cortar("V1", t["inicio"], t["fim"], trecho=t["id"]) for t in p["trechos"] if t.get("copia")])
    assert "trecho" not in sem["itens"][0]                                      # sem repetição, o campo some


def test_ligar_vale_para_musica_e_palavra_riscada():
    p = faz(proj(), {"op": "musica.inserir", "faixa": "f1"}, {"op": "fala.riscar", "video": "V1", "inicio": 3, "fim": 4, "texto": "né"},
            {"op": "item.ligar", "id": "m1", "ligado": False}, {"op": "item.ligar", "id": "r1", "ligado": False})
    assert not p["musicas"][0]["ligado"] and not p["riscos"][0]["ligado"] and ops.visivel(p) == 210.5
    p = faz(p, {"op": "fala.riscar", "video": "V1", "inicio": 3, "fim": 4, "texto": "né"})
    assert [(r["id"], r["ligado"]) for r in p["riscos"]] == [("r1", True)]


def test_mover_solta_da_fala_e_mantem_a_duracao():
    p = faz(proj(), texto(ancora={"em": "fala", "texto": "grana", "ocorrencia": 2}))
    assert p["itens"][0]["ancora"]["ocorrencia"] == 2
    p = faz(p, {"op": "item.mover", "id": "i1", "video": "V2", "inicio": 5})
    assert "ancora" not in p["itens"][0] and (p["itens"][0]["video"], p["itens"][0]["fim"]) == ("V2", 7.5)
    p = faz(p, {"op": "texto.mudar", "id": "i1", "cor": "#3e8"}, {"op": "texto.mudar", "id": "i1", "cor": None})
    assert p["itens"][0]["cor"] is None
    recusa(p, {"op": "texto.mudar", "id": "i1"})
    recusa(p, {"op": "efeito.mudar", "id": "i1", "intensidade": "forte"})


def test_transicao_na_emenda_mais_perto_ou_divide():
    p = faz(proj(), {"op": "efeito.inserir", "tipo": "transicao", "video": "V1", "inicio": 119.5, "estilo": "glitch"})
    assert (p["itens"][0]["trecho"], p["itens"][0]["video"]) == ("t2", "V2")
    p = faz(p, {"op": "efeito.inserir", "tipo": "transicao", "trecho": "t2"})
    assert [i["estilo"] for i in p["itens"]] == ["flash"]                        # uma por emenda
    q = ops.registrar(p, [{"op": "efeito.inserir", "tipo": "transicao", "video": "V1", "inicio": 50}])["projeto"]
    assert pedacos(q)[:2] == [("V1", 0.0, 50.0), ("V1", 50.0, 120.0)]
    volta = ops.desfazer(q)["projeto"]
    assert volta["trechos"] == p["trechos"] and volta["itens"] == p["itens"]
    de_novo = ops.refazer(volta)["projeto"]
    assert de_novo["trechos"] == q["trechos"] and de_novo["itens"] == q["itens"]
    assert "primeiro" in recusa(p, {"op": "efeito.inserir", "tipo": "transicao", "trecho": "t1"})


def test_velocidade_por_cima_de_velocidade():
    v = {"op": "efeito.inserir", "tipo": "velocidade", "video": "V1"}
    p = faz(proj(), {**v, "inicio": 10, "fim": 40, "velocidade": 4}, {**v, "inicio": 20, "fim": 30, "velocidade": 0.5})
    assert sorted((i["inicio"], i["fim"], i["velocidade"]) for i in p["itens"]) == [(10.0, 20.0, 4), (20.0, 30.0, 0.5), (30.0, 40.0, 4)]
    assert "normal" in recusa(p, {**v, "inicio": 1, "fim": 5, "velocidade": 1.0})
    assert ops.validar({**v, "inicio": 1, "fim": 5, "velocidade": 99}, p)[0]["velocidade"] == 16


def test_zoom_esticado_segura_e_os_outros_avisam():
    z = {"op": "efeito.inserir", "tipo": "zoom", "video": "V1", "inicio": 10}
    assert ops.validar(z, proj())[0]["fim"] == 11.7
    longo = ops.validar({**z, "fim": 60}, proj())[0]
    assert longo["fim"] == 60.0 and longo["fica"] is True and "_aviso" not in longo
    assert ops.validar({**z, "fica": True}, proj())[0]["fim"] == 120.0          # "dá zoom e fica": até o fim do pedaço
    p = faz(proj(), z, {"op": "item.mover", "id": "i1", "inicio": 10, "fim": 30})
    assert p["itens"][0]["fica"] is True and p["itens"][0]["fim"] == 30.0
    p = faz(p, {"op": "efeito.mudar", "id": "i1", "fica": False})
    assert p["itens"][0]["fim"] == 14.0
    r = ops.executar(proj(), [z, {**z, "tipo": "tremor", "fim": 40}, {**z, "tipo": "congelar", "fim": 12}])
    assert r["avisos"] == [{"i": 1, "texto": "Tremor vai até 3 segundos."}] and r["projeto"]["itens"][1]["fim"] == 13.0
    assert not any("_aviso" in o for o in r["feitas"] + r["projeto"]["itens"])


def test_item_do_video_todo():
    p = faz(proj(), {"op": "texto.inserir", "texto": "@canal", "inteiro": True}, {"op": "trecho.copiar", "trecho": "t1", "antes_de": None},
            cortar("V1", 0, 120))
    assert p["itens"][0]["inteiro"] is True and "trecho" not in p["itens"][0]


def test_ref_com_dois_pontos_no_nome_vale():
    for ref in ("a..b.wav", "sons/a..b.wav", "..som.mp3"):
        faz(proj(), {"op": "midia.inserir", "video": "V1", "inicio": 5, "origem": "arquivo", "ref": ref, "midia": "som"})
    for ref in ("../a.wav", "a/../b.wav", "a/..", "./a.wav", "a//b.wav", "a/"):
        recusa(proj(), {"op": "midia.inserir", "video": "V1", "inicio": 5, "origem": "arquivo", "ref": ref, "midia": "som"})


def test_midia_ref_nunca_sai_da_pasta():
    m = {"op": "midia.inserir", "origem": "arquivo", "midia": "som", "video": "V1", "inicio": 3}
    for ruim in ("../config.json", "C:\\Users\\x\\a.mp3", "/etc/passwd", "a/../../b", "", " a", "a\x00b", "\\\\pc\\x"):
        recusa(proj(), {**m, "ref": ruim})
    p = faz(proj(), {**m, "ref": "destaq/sons/a1.m4a", "papel": "narracao", "linha": 12.4, "inicio": 0, "fim": 31.2})
    r = ops.registrar(p, [{"op": "midia.mudar", "id": "i1", "linha": 14.4, "comeco": 2.0, "dur": 20, "video": "V2", "inicio": 9}])
    i = r["projeto"]["itens"][0]                                    # aparar a narração: o lugar na cena não entra na conta
    assert (i["linha"], i["comeco"], i["dur"], i["video"], i["inicio"], i["fim"]) == (14.4, 2.0, 20.0, "V1", 0.0, 20.0)
    assert limpo(ops.desfazer(r["projeto"])["projeto"]) == limpo(p)
    assert faz(p, {"op": "midia.mudar", "id": "i1", "dur": 0})["itens"][0]["dur"] == ops.MENOR_NARRACAO
    assert "Faltou" in recusa(p, {"op": "midia.mudar", "id": "i1", "inicio": 5, "fim": 8})
    assert p["itens"][0]["linha"] == 12.4 and p["itens"][0]["dur"] == 31.2 and "pos" not in p["itens"][0]


def test_id_provisorio_da_tela():
    p = faz(proj(), texto(tmp="tmp-a1"), {"op": "item.mover", "id": "tmp-a1", "inicio": 20})
    assert (p["itens"][0]["id"], p["itens"][0]["inicio"], p["tmps"]) == ("i1", 20.0, {"tmp-a1": "i1"})
    p = faz(p, {"op": "item.apagar", "id": "tmp-a1"})
    assert not p["itens"] and "apagado" in recusa(p, {"op": "item.ligar", "id": "i1", "ligado": False})
    assert faz(p, texto())["itens"][0]["id"] == "i2"                # id apagado não volta


# ------------------------------------------------------------------------------------------------ fala, som, legenda, regras
def test_riscar_e_devolver_palavra_do_meio():
    p = faz(proj(), {"op": "fala.riscar", "video": "V1", "inicio": 3, "fim": 6, "texto": "tipo assim né"})
    assert round(ops.visivel(p), 3) == round(210.5 - 3, 3)
    recusa(p, {"op": "fala.riscar", "video": "V1", "inicio": 3.5, "fim": 5})
    p = faz(p, {"op": "fala.devolver", "video": "V1", "inicio": 4, "fim": 5})
    assert [(r["inicio"], r["fim"]) for r in p["riscos"]] == [(3.0, 4.0), (5.0, 6.0)]
    recusa(p, {"op": "fala.devolver", "video": "V1", "inicio": 4.2, "fim": 4.8})


def test_volume_o_ultimo_vale_e_zero_limpa():
    v = {"op": "volume.definir", "video": "V1"}
    p = ops.registrar(proj(), [{**v, "inicio": 10, "fim": 20, "ganho_db": -60}])["projeto"]
    p = ops.registrar(p, [{**v, "inicio": 14, "fim": 16, "ganho_db": 3}])["projeto"]
    assert sorted((x["inicio"], x["fim"], x["ganho_db"]) for x in p["volumes"]) == [(10, 14, -60), (14, 16, 3), (16, 20, -60)]
    assert not faz(p, {**v, "inicio": 0, "fim": 120, "ganho_db": 0})["volumes"]
    assert [(x["inicio"], x["fim"]) for x in ops.desfazer(p, 1)["projeto"]["volumes"]] == [(14, 16)]     # sem resto do 1º


def test_musica_no_video_todo_e_por_pedaco():
    p = faz(proj(), {"op": "musica.inserir", "faixa": "yt_ab12", "nome": "Batida"})
    assert p["musicas"][0]["inteiro"] and "video" not in p["musicas"][0]
    p = faz(p, {"op": "musica.mudar", "id": "m1", "video": "V1", "inicio": 40, "video_fim": "V2", "fim": 10})
    m = p["musicas"][0]
    assert (m["video"], m["inicio"], m["video_fim"], m["fim"]) == ("V1", 40.0, "V2", 10.0) and not m.get("inteiro")
    recusa(p, {"op": "musica.mudar", "id": "m1", "video": "V1", "video_fim": "V1", "inicio": 40, "fim": 30})
    p = faz(proj(), {"op": "musica.inserir", "faixa": "a", "video": "V1", "inicio": 10, "fim": 30}, {"op": "musica.mudar", "id": "m1", "inicio": 50})
    assert (p["musicas"][0]["inicio"], p["musicas"][0]["fim"]) == (50.0, 70.0)


def test_troca_de_legenda_e_regra():
    t = {"op": "legenda.trocar", "video": "V1", "inicio": 3, "fim": 3.4, "de": "tres sentos", "para": "trezentos"}
    p = faz(proj(), t, {**t, "para": "300"}, {"op": "legenda.trocar", "de": "iffod", "para": "iFood", "todas": True})
    assert [(x["de"], x["para"], x["todas"]) for x in p["legenda"]["trocas"]] == [("tres sentos", "300", False), ("iffod", "iFood", True)]
    p2 = faz(p, {**t, "de": "300", "para": "R$ 300"})
    assert p2["legenda"]["trocas"][-1]["de"] == "tres sentos"          # correção da correção guarda o que foi transcrito
    p = faz(p, {"op": "regra.definir", "chave": "legenda.dinheiro", "valor": {"cor": "#3EE58A", "prefixo": True}})
    p = faz(p, {"op": "regra.definir", "chave": "legenda.dinheiro", "valor": {"cor": "#0000ff"}})
    assert p["regras"] == [{"id": "g1", "chave": "legenda.dinheiro", "nos_cortes": None, "valor": {"cor": "#0000FF", "prefixo": True}}]
    recusa(p, {"op": "regra.definir", "chave": "placas.ligadas", "valor": False})
    recusa(p, {"op": "regra.definir", "chave": "legenda.ligada", "valor": "sim"})
    assert not faz(p, {"op": "regra.apagar", "chave": "legenda.dinheiro"})["regras"]


def test_nao_existe_operacao_que_desligue_protecao():
    for nome in ("placa.desligar", "bipe.desligar", "protecao.definir", "desfoque.desligar", "_tirar", "_campos", "_trecho.por", None, 3):
        assert "não faz" in recusa(proj(), {"op": nome, "lista": "itens", "id": "i1"})
    r = ops.executar(faz(proj(), texto()), [{"op": "_tirar", "lista": "itens", "id": "i1"}])
    assert r["recusadas"] and r["projeto"]["itens"]
    assert "placa" in ops.confirma([{"op": "placa.ignorar"}], proj(), por="mao")
    assert "dado pessoal" in ops.confirma([{"op": "dado.ignorar"}], proj(), por="mao")


# ------------------------------------------------------------------------------------------------ confirmar, resumo
def test_confirma_so_o_que_e_grande():
    p = proj()
    assert ops.confirma([cortar("V1", 10, 20)], p) is None
    assert "30 segundos" in ops.confirma([cortar("V1", 10, 20), cortar("V1", 50, 70)], p)
    assert ops.confirma([cortar("V1", 10, 20), cortar("V1", 12, 21)], p) is None        # cruzados: 11 s, não 19
    assert ops.confirma([cortar("V1", 10, 90)], p, por="mao") is None
    assert "1 mudança" in ops.confirma([texto()], p, por="ia")
    q = faz(p, *[texto(str(k), a=k * 5) for k in range(5)])
    apaga = [{"op": "item.apagar", "id": f"i{k}"} for k in range(1, 6)]
    assert "5 itens" in ops.confirma(apaga, q) and ops.confirma(apaga[:3], q) is None
    corta = [{"op": "pausas.definir", "jeito": "cortar"}]
    assert "pausas" in ops.confirma(corta, p) and ops.confirma(corta, p, pausas_s=9) is None and "40 segundos" in ops.confirma(corta, p, pausas_s=40)
    assert ops.confirma([{"op": "pausas.definir", "jeito": "acelerar"}], p) is None
    assert "deitado" in ops.confirma([{"op": "formato.definir", "formato": "horizontal"}], p)


def test_resumo_de_toda_operacao_sem_termo_tecnico():
    p = faz(proj(), texto("META BATIDA"), {"op": "efeito.inserir", "tipo": "zoom", "video": "V1", "inicio": 5},
            {"op": "midia.inserir", "origem": "meme", "ref": "p_1", "midia": "som", "nome": "Risada", "video": "V1", "inicio": 8},
            {"op": "musica.inserir", "faixa": "f1", "nome": "Batida"}, {"op": "fala.riscar", "video": "V1", "inicio": 3, "fim": 4, "texto": "né"},
            {"op": "desfoque.inserir", "video": "V1", "x": .1, "y": .1, "w": .2, "h": .2}, cortar("V1", 30, 40),
            {"op": "placa.ignorar", "video": "V1", "inicio": 1, "fim": 2, "x": .1, "y": .1, "w": .2, "h": .2},
            {"op": "dado.ignorar", "video": "V1", "inicio": 1, "fim": 2}, {"op": "regra.definir", "chave": "legenda.ligada", "valor": True})
    p["videos"].append(V4)
    tempo = {"video": "V1", "inicio": 50.0, "fim": 60.0}
    casos = {
        "video.inserir": {"video": "V4"},
        "texto.inserir": texto("OI", a=50), "texto.mudar": {"id": "i1", "texto": "B"}, "efeito.inserir": {"tipo": "velocidade", "velocidade": 8, **tempo},
        "efeito.mudar": {"id": "i2", "intensidade": "forte"}, "midia.inserir": {"origem": "som", "ref": "pop", "midia": "som", **tempo},
        "midia.mudar": {"id": "i3", "mudo": True}, "item.mover": {"id": "i1", "inicio": 60}, "item.ligar": {"id": "i1", "ligado": False},
        "item.apagar": {"id": "i3"}, "item.copiar": {"id": "i1", "video": "V2", "inicio": 3}, "trecho.cortar": tempo,
        "trecho.devolver": {"video": "V1", "inicio": 30, "fim": 40}, "trecho.dividir": {"trecho": "t1", "em": 20},
        "trecho.aparar": {"trecho": "t1", "fim": 25}, "trecho.mover": {"trecho": "t2", "antes_de": "t1"}, "trecho.copiar": {"trecho": "t2"},
        "fala.riscar": {**tempo, "texto": "tipo assim"}, "fala.devolver": {"id": "r1"}, "pausas.definir": {"jeito": "acelerar"},
        "pausa.mudar": {**tempo, "jeito": "cortar"}, "volume.definir": {**tempo, "ganho_db": -60}, "musica.inserir": {"faixa": "x"},
        "musica.mudar": {"id": "m1", "volume": "alto"}, "musica.apagar": {"id": "m1"}, "legenda.trocar": {**tempo, "de": "a", "para": "b"},
        "legenda.esconder": tempo, "regra.definir": {"chave": "legenda.dinheiro", "valor": {"cor": "#fff", "prefixo": True}},
        "regra.apagar": {"chave": "legenda.ligada"}, "desfoque.inserir": {**tempo, "x": 0, "y": 0, "w": .5, "h": .5}, "desfoque.apagar": {"id": "d1"},
        "desfoque.mudar": {"id": "d1", "fim": 9}, "placa.voltar": {"id": "p1"}, "dado.voltar": {"id": "b1"},
        "dado.ignorar": tempo, "placa.ignorar": {**tempo, "x": 0, "y": 0, "w": .5, "h": .5}, "enquadramento.definir": {"video": "V1", "modo": "rosto"},
        "formato.definir": {"formato": "horizontal"}, "projeto.renomear": {"nome": "Corre"},
    }
    assert set(casos) == set(ops.OPS)
    for nome, campos in casos.items():
        op = {**campos, "op": nome}
        r = ops.registrar(p, [op], quando="2026-12-21T20:00:00")
        assert not r["recusadas"], (nome, r["recusadas"])
        s = r["pedido"]["resumo"]
        assert s and s[0].isupper() and len(s) < 90, (nome, s)
        assert not any(t in s.lower() for t in ("trecho", "render", "lote", "none", "{", "âncora", "operação")), (nome, s)
        volta = ops.desfazer(r["projeto"])["projeto"]
        assert limpo(volta) == limpo(p), nome
        assert limpo(ops.refazer(volta)["projeto"]) == limpo(r["projeto"]), nome


# ------------------------------------------------------------------------------------------------ pedidos
def limpo(p):
    """O que a pessoa vê do projeto: sem contadores nem histórico."""
    q = {k: v for k, v in p.items() if k not in ("prox", "tmps", "uids", "pedidos", "refazer", "rev", "base", "cob_velha", "podado")}
    return json.loads(json.dumps(q, sort_keys=True))


def test_mesmo_uid_nao_aplica_duas_vezes():
    r = ops.registrar(proj(), [texto()], uid="m-1", por="chat", frase_pedida="escreve oi")
    r2 = ops.registrar(r["projeto"], [texto()], uid="m-1", por="chat")
    assert len(r2["projeto"]["itens"]) == 1 and r2["pedido"]["n"] == 1 and r2["projeto"]["rev"] == r["projeto"]["rev"] == 1


def test_gestos_seguidos_viram_um_pedido():
    p = ops.registrar(proj(), [texto()])["projeto"]
    for k in range(40):
        p = ops.registrar(p, [{"op": "texto.mudar", "id": "i1", "tamanho": 100 + k}], grupo="tam-i1")["projeto"]
    assert len(p["pedidos"]) == 2 and len(p["pedidos"][1]["inversas"]) == 1
    p = ops.desfazer(p)["projeto"]
    assert p["itens"][0]["tamanho"] == 100
    p = ops.refazer(p)["projeto"]
    assert p["itens"][0]["tamanho"] == 139


def test_refazer_acaba_quando_ha_pedido_novo():
    p = ops.registrar(proj(), [texto("A")])["projeto"]
    p = ops.desfazer(ops.registrar(p, [texto("B")])["projeto"])["projeto"]
    p = ops.registrar(p, [texto("C")])["projeto"]
    with pytest.raises(ops.Recusa):
        ops.refazer(p)
    assert sorted(i["texto"] for i in ops.refazer(p, 2)["projeto"]["itens"]) == ["A", "B", "C"]      # pela lista ainda dá
    with pytest.raises(ops.Recusa):
        ops.desfazer(proj())


def test_campo_mudado_depois_nao_volta():
    p = ops.registrar(proj(), [texto("A")])["projeto"]
    p = ops.registrar(p, [{"op": "texto.mudar", "id": "i1", "cor": "#FF0000", "tamanho": 150}])["projeto"]
    p = ops.registrar(p, [{"op": "texto.mudar", "id": "i1", "cor": "#00FF00"}])["projeto"]
    p = ops.desfazer(p, 2)["projeto"]
    assert (p["itens"][0]["cor"], p["itens"][0]["tamanho"]) == ("#00FF00", 100)
    p = ops.desfazer(p, 1)["projeto"]
    assert not p["itens"] and ops.refazer(p, 1)["projeto"]["itens"][0]["cor"] == "#00FF00"


def test_publico_nao_leva_as_anotacoes():
    p = ops.publico(ops.registrar(proj(), [texto(tmp="tmp-1"), cortar("V1", 5, 9)], uid="u")["projeto"])
    assert not {"uids", "tmps", "prox", "base", "podado"} & set(p) and p["pedidos"][0]["resumo"]
    assert not {"inversas", "ops", "cob", "com"} & set(p["pedidos"][0])


def test_ponto_e_oculto_para_a_lista_de_pedidos():
    p = ops.registrar(proj(), [cortar("V1", 30, 40)])["projeto"]
    p = ops.registrar(p, [texto(a=50)], por="chat")["projeto"]
    p = ops.registrar(p, [{"op": "item.ligar", "id": "i1", "ligado": False}])["projeto"]
    p = ops.registrar(p, [{"op": "texto.mudar", "id": "i1", "cor": "#FF0000"}])["projeto"]
    p = ops.registrar(p, [{"op": "trecho.dividir", "trecho": "t1", "em": 12}])["projeto"]
    p = ops.registrar(p, [{"op": "regra.definir", "chave": "legenda.caixa_alta", "valor": True}])["projeto"]
    q = ops.publico(p)["pedidos"]
    assert [x["ponto"] for x in q] == [{"video": "V1", "s": 30.0}, *[{"video": "V1", "s": 50.0}] * 3, {"video": "V1", "s": 12.0}, None]
    assert [x["oculto"] for x in q] == [False, False, True, False, False, False]


def test_sugestao_guarda_o_motivo_e_o_grupo():
    ideia = {**texto(), "por": "sugestao", "motivo": "Falou quanto ganhou", "grupo": "sg1"}
    r = ops.registrar(proj(), [ideia], por="sugestao", motivo=ideia["motivo"])
    it = r["projeto"]["itens"][0]
    assert (it["por"], it["motivo"], it["grupo"]) == ("sugestao", "Falou quanto ganhou", "sg1") and r["pedido"]["motivo"]
    copia = faz(r["projeto"], {"op": "item.copiar", "id": "i1", "video": "V1", "inicio": 50})["itens"][1]
    assert not {"motivo", "grupo"} & set(copia)


def test_refazer_corte_e_mudanca_de_ordem_no_mesmo_pedido():
    """Achado no sorteio (semente 1375): o pedaço cortado voltava num lugar que só existe depois de mudar a ordem."""
    p = faz(proj(), {"op": "trecho.mover", "trecho": "t3", "antes_de": "t1"}, {"op": "trecho.mover", "trecho": "t2", "antes_de": "t1"},
            {"op": "trecho.aparar", "trecho": "t2", "inicio": 0, "fim": 40})
    assert [t["id"] for t in p["trechos"]] == ["t3", "t2", "t1"]
    d = ops.registrar(p, [cortar("V3", 10, 11), {"op": "trecho.aparar", "trecho": "t2", "inicio": 50, "fim": 55},
                          {"op": "trecho.mover", "trecho": "t2", "antes_de": None}])["projeto"]
    volta = ops.desfazer(d)["projeto"]
    assert volta["trechos"] == p["trechos"]
    assert ops.refazer(volta)["projeto"]["trechos"] == d["trechos"]


def _item(p, i="i1"):
    return {k: v for k, v in ops.item(p, i).items() if k in ("video", "inicio", "fim")}


def test_desfazer_mudanca_de_lugar_antiga_volta_o_lugar_inteiro():
    """Achado no sorteio (sementes 1358 e 5015): voltava só o começo e o vídeo, e o item acabava antes de começar."""
    v = {"op": "efeito.inserir", "tipo": "velocidade", "velocidade": 0.5}
    p = faz(proj(), {**v, "video": "V1", "inicio": 97, "fim": 120})
    p = ops.registrar(p, [{"op": "item.mover", "id": "i1", "video": "V2", "inicio": 23, "fim": 32}])["projeto"]
    n = p["pedidos"][-1]["n"]
    p = ops.registrar(p, [{**v, "video": "V2", "inicio": 29, "fim": 35}])["projeto"]        # aparou o i1 em 29
    assert _item(p) == {"video": "V2", "inicio": 23, "fim": 29}
    d = ops.desfazer(p, n)["projeto"]
    assert _item(d) == {"video": "V1", "inicio": 97, "fim": 120}
    assert _item(ops.refazer(d, n)["projeto"]) == {"video": "V2", "inicio": 23, "fim": 29}


def test_desfazer_mudanca_de_lugar_nao_puxa_o_que_outro_pedido_levou_embora():
    p = faz(proj(), texto("A", "V1", 10))
    p = ops.registrar(p, [{"op": "item.mover", "id": "i1", "inicio": 50, "fim": 55}])["projeto"]
    n = p["pedidos"][-1]["n"]
    p = faz(p, {"op": "item.mover", "id": "i1", "video": "V2", "inicio": 5, "fim": 9})
    assert _item(ops.desfazer(p, n)["projeto"]) == {"video": "V2", "inicio": 5, "fim": 9}


def test_desfazer_uma_ponta_que_ficaria_sem_sentido_deixa_como_esta():
    p = faz(proj(), {"op": "texto.inserir", "texto": "A", "video": "V1", "inicio": 20, "fim": 30})
    p = ops.registrar(p, [{"op": "item.mover", "id": "i1", "inicio": 10, "fim": 30}])["projeto"]      # puxou o começo
    n = p["pedidos"][-1]["n"]
    p = faz(p, {"op": "item.mover", "id": "i1", "inicio": 10, "fim": 15})                              # puxou o fim
    assert _item(ops.desfazer(p, n)["projeto"]) == {"video": "V1", "inicio": 10, "fim": 15}            # 20 a 15 não existe


def test_reenvio_do_mesmo_desfazer_e_refazer_nao_faz_de_novo():
    """A resposta se perdeu e a tela mandou de novo: um toque continua valendo um desfazer só."""
    p = ops.registrar(proj(), [texto("A", "V1", 10)])["projeto"]
    p = ops.registrar(p, [texto("B", "V1", 20)])["projeto"]
    d = ops.desfazer(p, uid="u1")
    outra = ops.desfazer(d["projeto"], uid="u1")
    assert len(d["projeto"]["itens"]) == 1 and outra["projeto"] == d["projeto"] and outra["pedido"] == d["pedido"]
    assert ops.repetido(d["projeto"], "u1") == d["pedido"]["n"] and ops.repetido(d["projeto"], "x") is None and ops.repetido(p, "") is None
    d2 = ops.desfazer(d["projeto"], uid="u2")["projeto"]
    assert d2["itens"] == []
    assert ops.desfazer(d2, uid="u1")["projeto"] == d2                          # nem quando já não há o que desfazer
    r = ops.refazer(d2, uid="u3")["projeto"]
    assert len(r["itens"]) == 1 and ops.refazer(r, uid="u3")["projeto"] == r
    assert ops.refazer(d2)["projeto"]["itens"] and ops.desfazer(p)["projeto"]["uids"] == p["uids"]       # sem uid, como antes


def test_projeto_lembra_mil_envios_e_esquece_os_mais_velhos():
    p = ops.registrar(proj(), [texto("A", "V1", 10)])["projeto"]
    p["uids"] = {f"v{k}": 1 for k in range(ops.MAX_UIDS)}
    p = ops.desfazer(p, uid="novo")["projeto"]
    assert len(p["uids"]) == ops.MAX_UIDS and ops.repetido(p, "novo") == 1 and ops.repetido(p, "v0") is None and ops.repetido(p, "v1") == 1


# ------------------------------------------------------------------------------------------------ pedidos que esperam
PERGUNTA = {"tipo": "escolher", "pergunta": "\"Grana\" aparece 2 vezes. Em qual?", "opcoes": [{"id": "a", "rotulo": "0:12"}]}
ESPERA = {"tipo": "esperando", "resumo": "Faço assim que ouvir o vídeo 2.", "guardado": {"frase": "quando eu falar grana põe um pop"}}


def test_pedido_que_espera_entra_com_o_mesmo_numero():
    r = ops.pendurar(proj(), ESPERA, frase_pedida="quando eu falar grana põe um pop", uid="c-1", quando="09:00")
    p = r["projeto"]
    assert r["pendencia"] == "p1" and r["pedido"]["n"] == 1 and p["rev"] == 1
    assert (r["pedido"]["estado"], r["pedido"]["ligado"], r["pedido"]["resumo"]) == ("esperando", False, "Faço assim que ouvir o vídeo 2.")
    assert p["pendencias"] == [{"id": "p1", "n": 1, "resposta": ESPERA}]
    de_novo = ops.pendurar(p, ESPERA, uid="c-1")                      # a mesma mensagem mandada duas vezes
    assert de_novo["pendencia"] == "p1" and len(de_novo["projeto"]["pedidos"]) == 1 and de_novo["projeto"]["rev"] == 1
    p = ops.registrar(p, [texto("A MÃO")])["projeto"]
    p = ops.trocar_pendencia(p, "p1", PERGUNTA)                       # ouviu: agora é uma pergunta, no mesmo cartão
    assert p["pedidos"][0]["estado"] == "pendente" and p["pendencias"][0] == {"id": "p1", "n": 1, "resposta": PERGUNTA}
    assert p["pedidos"][0]["resumo"] == PERGUNTA["pergunta"] and p["rev"] == 3
    f = ops.atender(p, "p1", [texto("DO CHAT", a=40)], resumo="Texto aos 0:40.")
    p = f["projeto"]
    assert (f["pedido"]["n"], f["pedido"]["estado"], f["pedido"]["ligado"], f["pedido"]["resumo"]) == (1, "aplicado", True, "Texto aos 0:40.")
    assert f["pedido"]["frase"] == "quando eu falar grana põe um pop" and f["pedido"]["quando"] == "09:00" and f["pedido"]["uid"] == "c-1"
    assert not p["pendencias"] and [x["n"] for x in p["pedidos"]] == [1, 2] and [i["pedido"] for i in p["itens"]] == [2, 1]
    assert [i["texto"] for i in ops.desfazer(p)["projeto"]["itens"]] == ["A MÃO"]      # Ctrl+Z tira o que entrou por último
    with pytest.raises(ops.Recusa):
        ops.atender(p, "p1", [texto()])                               # o segundo toque no mesmo botão
    assert "vez" not in ops.publico(p)["pedidos"][0]


def test_pedido_que_espera_e_dispensado_ou_nao_cabe():
    p = ops.pendurar(proj(), PERGUNTA)["projeto"]
    p = ops.pendurar(p, PERGUNTA)["projeto"]
    q = ops.dispensar(p, "p1")
    assert [x["n"] for x in q["pedidos"]] == [2] and [x["id"] for x in q["pendencias"]] == ["p2"] and q["rev"] == 3
    r = ops.atender(q, "p2", [texto(v="V9")])
    assert r["pedido"] is None and r["recusadas"] and not r["projeto"]["pedidos"] and not r["projeto"]["pendencias"]
    assert r["projeto"]["trechos"] == proj()["trechos"] and r["projeto"]["rev"] == 4
    for f in (ops.dispensar, lambda a, b: ops.trocar_pendencia(a, b, PERGUNTA)):
        with pytest.raises(ops.Recusa):
            f(q, "p1")
    with pytest.raises(ops.Recusa):
        ops.desfazer(p)                                               # o que ainda espera não se desfaz


def test_corte_que_esperou_vale_por_cima_do_que_veio_antes_dele():
    p = ops.pendurar(proj(), ESPERA)["projeto"]
    p = ops.registrar(p, [cortar("V1", 30, 50)])["projeto"]
    p = ops.registrar(p, [{**cortar("V1", 30, 50), "op": "trecho.devolver"}])["projeto"]
    p = ops.atender(p, "p1", [cortar("V1", 35, 40)])["projeto"]        # nº 1, mas entrou depois do nº 3
    assert pedacos(p)[:2] == [("V1", 0.0, 35.0), ("V1", 40.0, 120.0)]
    volta = ops.refazer(ops.desfazer(p, 2)["projeto"], 2)["projeto"]
    assert pedacos(volta) == pedacos(p)
    p = ops.registrar(p, [texto()])["projeto"]
    assert [x["n"] for x in p["pedidos"]] == [1, 2, 3, 5]              # o 4 ficou para a ordem do que esperou


def test_o_que_espera_resposta_nunca_sai_da_lista(monkeypatch):
    monkeypatch.setattr(ops, "MAX_PEDIDOS", 60)
    p = ops.pendurar(proj(), PERGUNTA)["projeto"]
    for k in range(70):
        p = ops.registrar(p, [texto(a=k)])["projeto"]
    assert len(p["pedidos"]) == 60 and p["pedidos"][0]["n"] == 1 and p["pedidos"][0]["estado"] == "pendente"
    assert ops.atender(p, "p1", [texto("OI")])["pedido"]["n"] == 1


def test_meme_que_baixou_muda_sozinho():
    meme = {"op": "midia.inserir", "video": "V1", "inicio": 5, "origem": "meme", "ref": "p_x", "midia": "video", "estado": "esperando"}
    p = ops.registrar(proj(), [meme])["projeto"]
    assert ops.acertar_midias(p, lambda o, r: "esperando") is None and ops.acertar_midias(p, lambda o, r: None) is None
    q = ops.acertar_midias(p, lambda o, r: "pronto" if (o, r) == ("meme", "p_x") else None)
    assert q["itens"][0]["estado"] == "pronto" and q["rev"] == p["rev"] + 1 and len(q["pedidos"]) == 1
    assert p["itens"][0]["estado"] == "esperando" and ops.acertar_midias(q, lambda o, r: "erro") is None


def test_o_que_o_chat_pediu_na_tabela():
    p = faz(proj(), {"op": "efeito.inserir", "tipo": "replay", "video": "V1", "inicio": 10, "fim": 12, "vezes": 9})
    assert p["itens"][0]["vezes"] == 4
    p = faz(p, {"op": "efeito.mudar", "id": "i1", "vezes": 2})
    assert p["itens"][0]["vezes"] == 2
    z = faz(proj(), {"op": "efeito.inserir", "tipo": "zoom", "video": "V1", "inicio": 10, "vezes": 2})
    assert "vezes" not in z["itens"][0]
    recusa(proj(), {"op": "regra.definir", "chave": "legenda.estilo", "valor": "estilo_que_nao_existe"})
    faz(proj(), {"op": "regra.definir", "chave": "legenda.estilo", "valor": "branca"})
    from cortes_app import config
    assert ops.ESTILOS_LEGENDA == config.ESTILOS_LEGENDA


# ------------------------------------------------------------------------------------------------ acaso
def _sorteia(rng, p):
    v = rng.choice(VIDEOS)
    a = round(rng.uniform(-3, v["dur"] + 3), 3)
    b = round(a + rng.choice([0.03, 0.5, 2, 9, 30, -1]), 3)
    tempo = {"video": v["id"], "inicio": a, "fim": b}
    t = rng.choice(p["trechos"])["id"]
    i = rng.choice(p["itens"])["id"] if p["itens"] else "i1"
    m = rng.choice(p["musicas"])["id"] if p["musicas"] else "m1"
    cx = {k: round(rng.random(), 3) for k in ("x", "y", "w", "h")}
    return rng.choice([
        cortar(v["id"], a, b), cortar(v["id"], a, b), cortar(v["id"], a, b, trecho=t), {"op": "trecho.devolver", **tempo},
        {"op": "trecho.dividir", "trecho": t, "em": a}, {"op": "trecho.aparar", "trecho": t, "inicio": a, "fim": b},
        {"op": "trecho.mover", "trecho": t, "antes_de": rng.choice([None] + [x["id"] for x in p["trechos"]])},
        {"op": "trecho.copiar", "trecho": t, "antes_de": rng.choice([None] + [x["id"] for x in p["trechos"]])},
        texto(rng.choice(["A", "", "{\\b1}"]), v["id"], a, trecho=rng.choice([None, t])), {"op": "item.mover", "id": i, **tempo},
        {"op": "item.apagar", "id": i}, {"op": "item.ligar", "id": i, "ligado": rng.random() < .5}, {"op": "item.copiar", "id": i, **tempo},
        {"op": "texto.mudar", "id": i, "tamanho": rng.randint(1, 400)}, {"op": "efeito.inserir", "tipo": rng.choice(list(ops.EFEITOS)), **tempo},
        {"op": "efeito.inserir", "tipo": "velocidade", "velocidade": rng.choice([0.5, 2, 9]), **tempo},
        {"op": "efeito.inserir", "tipo": "transicao", "trecho": t}, {"op": "fala.riscar", **tempo, "texto": "x"}, {"op": "fala.devolver", **tempo},
        {"op": "volume.definir", **tempo, "ganho_db": rng.choice([-60, 0, 4])}, {"op": "pausa.mudar", **tempo, "jeito": rng.choice(["manter", "cortar"])},
        {"op": "pausas.definir", "jeito": rng.choice(["manter", "acelerar", "cortar"])}, {"op": "legenda.esconder", **tempo, "ligado": rng.random() < .6},
        {"op": "legenda.trocar", **tempo, "de": "a", "para": "b"}, {"op": "musica.inserir", "faixa": "f", **tempo}, {"op": "musica.apagar", "id": m},
        {"op": "musica.mudar", "id": m, "volume": "alto", **tempo}, {"op": "regra.definir", "chave": "legenda.tamanho", "valor": rng.randint(1, 300)},
        {"op": "regra.apagar", "chave": "legenda.tamanho"}, {"op": "desfoque.inserir", **tempo, **cx}, {"op": "desfoque.mudar", "id": f"d{rng.randint(1, 4)}", "fim": 30, "s": 4}, {"op": "placa.voltar", "id": "p1"}, {"op": "dado.voltar", "id": "b1"},
        {"op": "enquadramento.definir", "video": v["id"], "modo": "livre", "x_pct": 20, **tempo}, {"op": "enquadramento.definir", "video": v["id"], "modo": "rosto"},
        {"op": "formato.definir", "formato": rng.choice(["vertical", "horizontal"])}, {"op": "projeto.renomear", "nome": str(a)},
        {"op": "lixo"}, None, {"op": "trecho.cortar", "video": 3, "inicio": "x", "fim": None},
    ])


def _confere(p):
    json.dumps(p, allow_nan=False)
    p = ops.copiar(p)                       # olhar uma lista vazia cria a lista: não mexer no projeto de verdade
    ids = [t["id"] for t in p["trechos"]]
    assert ids and len(ids) == len(set(ids))
    for t in p["trechos"]:
        assert t["fim"] - t["inicio"] >= ops.MIN_PEDACO - 0.0015 and t["inicio"] >= 0 and t["fim"] <= ops._dur(p, t["video"]) + 1e-6, t
        assert t["inicio"] == round(t["inicio"], 3) and t["fim"] == round(t["fim"], 3)
    for vid, cop in {(t["video"], ops._copia(t)) for t in p["trechos"]}:       # a mesma cena só toca duas vezes se for cópia
        fam = sorted((t["inicio"], t["fim"]) for t in ops.familia(p, vid, cop))
        assert all(x[1] <= y[0] + ops._PERTO for x, y in zip(fam, fam[1:])), (vid, cop, fam)
    for nome in ops._listas(p):
        ids = [o["id"] for o in ops._lista(p, nome)]
        assert len(ids) == len(set(ids)), nome
        for o in ops._lista(p, nome):
            if "inicio" in o:
                assert 0 <= o["inicio"] < ops._dur(p, o["video"]) and o["fim"] <= ops._dur(p, o.get("video_fim") or o["video"]) + ops._PERTO, (nome, o)
                assert "video_fim" in o or o["fim"] > o["inicio"], (nome, o)
    copias = {t["video"] for t in p["trechos"] if t.get("copia")}
    for o in p["itens"]:
        if o["tipo"] != "transicao":
            assert ("trecho" in o) == (o["video"] in copias or bool(o.get("copia"))), o
            assert o.get("trecho") in (None, "-") or ops._acha(p["trechos"], o["trecho"])["video"] == o["video"]


@pytest.mark.parametrize("semente", range(60))
def test_acaso_desfazer_tudo_volta_ao_comeco(semente):
    rng = random.Random(semente)
    p0 = proj()
    p, estados = p0, [p0]
    for _ in range(45):
        lista = [_sorteia(rng, p) for _ in range(rng.choice([1, 1, 2, 4]))]
        antes = json.dumps(p, sort_keys=True)
        r = ops.registrar(p, lista, por=rng.choice(["mao", "chat"]))
        assert json.dumps(p, sort_keys=True) == antes                 # o projeto que entrou não muda
        _confere(r["projeto"])
        if r["pedido"]:
            p = r["projeto"]
            estados.append(p)
    fim = p
    for esperado in reversed(estados[:-1]):                           # Ctrl+Z até o começo
        p = ops.desfazer(p)["projeto"]
        _confere(p)
        assert limpo(p) == limpo(esperado)
    for esperado in estados[1:]:                                      # Ctrl+Y até o fim
        p = ops.refazer(p)["projeto"]
        assert limpo(p) == limpo(esperado)
    assert limpo(p) == limpo(fim)


@pytest.mark.parametrize("semente", range(60))
def test_acaso_desfazer_em_qualquer_ordem(semente):
    rng = random.Random(1000 + semente)
    p = proj()
    for _ in range(30):
        if rng.random() < 0.2:
            p = ops.pendurar(p, rng.choice([PERGUNTA, ESPERA]))["projeto"]
        lista = [_sorteia(rng, p) for _ in range(rng.choice([1, 2]))]
        if p["pendencias"] and rng.random() < 0.3:
            pid = rng.choice(p["pendencias"])["id"]
            p = ops.atender(p, pid, lista)["projeto"] if rng.random() < 0.8 else ops.dispensar(p, pid)
        else:
            r = ops.registrar(p, lista)
            p = r["projeto"] if r["pedido"] else p
        _confere(p)
    ns = [x["n"] for x in p["pedidos"] if x["estado"] == "aplicado"]
    for _ in range(80):
        n = rng.choice(ns)
        ligado = next(x for x in p["pedidos"] if x["n"] == n)["ligado"]
        p = (ops.desfazer if ligado else ops.refazer)(p, n)["projeto"]
        _confere(p)


@pytest.mark.parametrize("semente", range(40))
def test_acaso_so_cortes_em_qualquer_ordem_devolve_tudo(semente):
    """Cortes de pedidos diferentes, desfeitos em ordem sorteada: o vídeo volta inteiro, num pedaço só."""
    rng = random.Random(2000 + semente)
    p = proj()
    for _ in range(14):
        v = rng.choice(VIDEOS)
        a = round(rng.uniform(0, v["dur"] - 1), 3)
        r = ops.registrar(p, [cortar(v["id"], a, a + rng.choice([0.4, 2, 7, 20]))])
        p = r["projeto"] if r["pedido"] else p
    ns = [x["n"] for x in p["pedidos"]]
    rng.shuffle(ns)
    fora = sorted(ns[:len(ns) // 2])
    for n in ns[:len(ns) // 2] + fora + ns:                           # desfaz metade, refaz, e desfaz tudo
        ligado = next(x for x in p["pedidos"] if x["n"] == n)["ligado"]
        antes = ops.visivel(p)
        p = (ops.desfazer if ligado else ops.refazer)(p, n)["projeto"]
        _confere(p)
        assert ops.visivel(p) >= antes if ligado else ops.visivel(p) <= antes
        assert pedacos(p) == sorted(pedacos(p))                       # nada fora de ordem
        assert all(a[0] != b[0] or a[2] <= b[1] for a, b in zip(pedacos(p), pedacos(p)[1:]))      # nem repetido
    assert round(ops.visivel(p), 2) == 210.5
    assert sorted(pedacos(p)) == [("V1", 0.0, 120.0), ("V2", 0.0, 60.5), ("V3", 0.0, 30.0)]


def _mostra(p, vid):
    return ops._cobre(p, vid, 0)


def _longe(A, B) -> list:
    """Diferenças entre dois jeitos de mostrar o vídeo, fora as lascas que saem junto com um corte."""
    return [x for x in ops._menos(A, B) + ops._menos(B, A) if x[1] - x[0] >= ops.MIN_PEDACO + 0.002]


@pytest.mark.parametrize("semente", range(40))
def test_acaso_desfazer_e_como_se_nunca_tivesse_existido(semente):
    """Cortes e devoluções, ligados e desligados em ordem sorteada: aparece o mesmo que num projeto feito só com os que valem."""
    rng = random.Random(3000 + semente)
    p, feitas = proj(), {}
    for _ in range(16):
        v = rng.choice(VIDEOS[:2])                                   # o V3 fica inteiro: nunca falta pedaço
        a = round(rng.uniform(0, v["dur"] - 1), 3)
        op = {**cortar(v["id"], a, round(a + rng.choice([0.4, 2, 7, 20]), 3)), "op": rng.choice(["trecho.cortar"] * 3 + ["trecho.devolver"])}
        if rng.random() < 0.25:
            p = ops.pendurar(p, ESPERA)["projeto"]
        espera = p["pendencias"] and rng.random() < 0.4             # o que esperou entra agora, por cima do que veio antes
        r = ops.atender(p, rng.choice(p["pendencias"])["id"], [op]) if espera else ops.registrar(p, [op])
        if r["pedido"] or espera:
            p = r["projeto"]
        if r["pedido"]:
            feitas[r["pedido"]["n"]] = op
    for _ in range(40):
        n = rng.choice(list(feitas))
        x = next(x for x in p["pedidos"] if x["n"] == n)
        p = (ops.desfazer if x["ligado"] else ops.refazer)(p, n)["projeto"]
        _confere(p)
        limpo_ = proj()
        for x in sorted(p["pedidos"], key=ops._vez):
            if x["ligado"]:
                limpo_ = ops.registrar(limpo_, [feitas[x["n"]]])["projeto"]
        for v in VIDEOS:
            assert not _longe(_mostra(p, v["id"]), _mostra(limpo_, v["id"])), (n, v["id"], _mostra(p, v["id"]), _mostra(limpo_, v["id"]))
        assert pedacos(p) == sorted(pedacos(p))


@pytest.mark.parametrize("semente", range(40))
def test_acaso_com_videos_que_chegam_depois(semente):
    """Vídeos trazidos no meio da edição, com cortes, cópias e mudanças de ordem dentro deles, desfeitos em qualquer ordem."""
    rng = random.Random(9000 + semente)
    novos = [V4, {"id": "V5", "nome": "e.mp4", "dur": 18.5}]
    p, traz = proj(), {}
    p0 = p["trechos"]
    for _ in range(14):
        if novos and rng.random() < 0.3:
            v = novos.pop()
            r = ops.trazer_videos(p, [v], antes_de=rng.choice([None] + [t["id"] for t in p["trechos"]]))
            traz[r["pedido"]["n"]] = v["id"]
        else:
            t = rng.choice(p["trechos"])
            a = round(rng.uniform(t["inicio"], t["fim"] - 0.05), 3)
            r = ops.registrar(p, [rng.choice([
                cortar(t["video"], a, round(a + rng.choice([0.5, 3, 9]), 3)), {"op": "trecho.dividir", "trecho": t["id"], "em": a},
                {"op": "trecho.aparar", "trecho": t["id"], "fim": a + 0.2}, {"op": "trecho.copiar", "trecho": t["id"], "antes_de": None},
                {"op": "trecho.devolver", "video": t["video"], "inicio": max(0, a - 5), "fim": a + 5},
                {"op": "trecho.mover", "trecho": t["id"], "antes_de": rng.choice([None] + [x["id"] for x in p["trechos"]])}])])
        p = r["projeto"]
        _confere(p)
    def aparece(q):                                                 # a ordem dos pedaços pode mudar; o que aparece, não
        return {k: ops._cobre(q, *k) for k in {(t["video"], ops._copia(t)) for t in q["trechos"]}}
    cheio = aparece(p)
    ns = [x["n"] for x in p["pedidos"]]
    for _ in range(40):
        n = rng.choice(ns)
        lig = next(x for x in p["pedidos"] if x["n"] == n)["ligado"]
        p = (ops.desfazer if lig else ops.refazer)(p, n)["projeto"]
        _confere(p)
        for x in p["pedidos"]:                                      # sem o pedido que o trouxe, nada do original aparece
            if x["n"] in traz and not x["ligado"]:
                assert not ops.familia(p, traz[x["n"]]) or len(p["trechos"]) == 1, (semente, n)
    for n in reversed(ns):
        if next(x for x in p["pedidos"] if x["n"] == n)["ligado"]:
            p = ops.desfazer(p, n)["projeto"]
    assert p["trechos"] == p0
    for n in ns:
        p = ops.refazer(p, n)["projeto"]
    fim = aparece(p)
    assert set(fim) == set(cheio) and not any(_longe(fim[k], cheio[k]) for k in cheio), (cheio, fim)


@pytest.mark.parametrize("semente", range(40))
def test_acaso_nada_se_perde_sem_ninguem_ter_pedido(semente):
    """Com dividir, mover, aparar e copiar no meio: some do vídeo só o que um pedido que vale mandou tirar."""
    rng = random.Random(4000 + semente)
    p = proj()
    for _ in range(30):
        t = rng.choice(p["trechos"])
        a = round(rng.uniform(t["inicio"], t["fim"]), 3)
        b = round(a + rng.choice([0.4, 2, 7, 20]), 3)
        r = ops.registrar(p, [rng.choice([
            cortar(t["video"], a, b), cortar(t["video"], a, b, trecho=t["id"]), {**cortar(t["video"], a, b), "op": "trecho.devolver"},
            {"op": "trecho.dividir", "trecho": t["id"], "em": a}, {"op": "trecho.aparar", "trecho": t["id"], rng.choice(["inicio", "fim"]): a},
            {"op": "trecho.mover", "trecho": t["id"], "antes_de": rng.choice(p["trechos"])["id"]},
            {"op": "trecho.copiar", "trecho": t["id"], "antes_de": None}])])
        p = r["projeto"] if r["pedido"] else p
    for _ in range(40):
        x = rng.choice(p["pedidos"])
        p = (ops.desfazer if x["ligado"] else ops.refazer)(p, x["n"])["projeto"]
        _confere(p)
        for v in VIDEOS:
            tirados = [[a, b] for y in p["pedidos"] if y["ligado"] for vid, cop, s, a, b in y.get("cob", []) if s < 0 and (vid, cop) == (v["id"], 0)]
            perdido = [f for f in ops._menos([[0.0, v["dur"]]], _mostra(p, v["id"]) + tirados) if f[1] - f[0] >= ops.MIN_PEDACO]
            assert not perdido, (x["n"], v["id"], perdido)


def test_reenvio_de_resposta_de_cartao_nao_faz_de_novo():
    p = ops.pendurar(proj(), PERGUNTA, uid="c1")["projeto"]
    p = ops.trocar_pendencia(p, "p1", {"tipo": "confirmar", "pergunta": "Posso?"}, uid="r1")
    assert ops.trocar_pendencia(p, "p1", {"tipo": "outra"}, uid="r1") == p                       # a segunda não troca de novo
    a = ops.atender(p, "p1", [texto("A", "V1", 10)], uid="r2")
    assert a["pedido"]["n"] == 1 and ops.repetido(a["projeto"], "r2") == 1
    b = ops.atender(a["projeto"], "p1", [texto("A", "V1", 10)], uid="r2")
    assert b["projeto"] == a["projeto"] and b["pedido"] == a["pedido"] and len(b["projeto"]["itens"]) == 1
    with pytest.raises(ops.Recusa):
        ops.atender(a["projeto"], "p1", [texto("B", "V1", 20)], uid="r3")                       # outro toque: já foi respondido
    p = ops.pendurar(a["projeto"], PERGUNTA, uid="c2")["projeto"]
    d = ops.dispensar(p, p["pendencias"][0]["id"], uid="r4")
    assert not d["pendencias"] and ops.dispensar(d, "p2", uid="r4") == d


def test_modulo_e_python_puro():
    """Roda no celular: importar não pode puxar numpy, cv2, psutil nem o SDK."""
    cod = ("import sys; from cortes_app.destaq import ops; ruins=[m for m in ('numpy','cv2','psutil','anthropic','fastapi','PIL') "
           "if m in sys.modules]; print(ruins); sys.exit(bool(ruins))")
    r = subprocess.run([sys.executable, "-c", cod], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def test_projeto_grande_responde_na_hora():
    import time
    v = [{"id": "V1", "nome": "a", "dur": 7200.0}]
    p = proj(v)
    p = faz(p, *[cortar("V1", 10 + k * 20, 12 + k * 20) for k in range(300)], *[texto(str(k), a=k * 17 + 13) for k in range(390)])
    p["pedidos"] = [{"n": k, "uid": "", "quando": "", "por": "chat", "frase": "x" * 80, "resumo": "y" * 40, "estado": "aplicado", "ligado": True,
                     "alvos": ["i1"], "ops": [texto("z" * 60)] * 3, "inversas": [{"op": "_tirar", "lista": "itens", "id": "i0"}] * 3} for k in range(1, 500)]
    t = time.process_time()
    r = ops.registrar(p, [{"op": "item.mover", "id": "i200", "inicio": 500}])
    assert time.process_time() - t < 0.5 and r["pedido"]
    assert copy.deepcopy(r["projeto"]) == r["projeto"]


def test_casos_compartilhados_com_a_tela():
    """tests/dados/destaq/ops.json é o que a tela confere também. Mudou a regra de propósito: rode gerar_ops.py."""
    pasta = Path(__file__).resolve().parents[1] / "dados" / "destaq"
    sys.path.insert(0, str(pasta))
    try:
        import gerar_ops
    finally:
        sys.path.remove(str(pasta))
    assert json.loads((pasta / "ops.json").read_text(encoding="utf-8")) == json.loads(json.dumps(gerar_ops.gerar()))
    usadas = {o["op"] for c in gerar_ops.CASOS for lista in c[1:] for o in lista}
    # video.inserir só nasce no servidor (POST /videos): a tela nunca faz essa conta
    assert set(ops.OPS) <= usadas | {"trecho.cortar", "video.inserir"}, set(ops.OPS) - usadas
