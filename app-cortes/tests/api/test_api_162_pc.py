"""1.6.2: rotas da placa de vídeo, do PC (sugestão do PC leve uma vez só), abrir com o Windows, fila depois de
reinício, "Analisar e gerar à noite" na criação do lote e "Atualizar quando terminar"."""
import time

from cortes_app import config, fila, pc_api, pipeline, placa_video


def test_placa_video_estado_e_ligar(cliente):
    e = cliente.get("/api/placa-video").json()
    assert e["ligado"] is False and e["componente"] is None and e["testando"] is False
    r = cliente.put("/api/placa-video", json={"ligado": True})
    assert r.status_code == 400 and "componente" in r.json()["detail"]
    assert cliente.get("/api/placa-video/relatorio").json()["texto"].startswith("=== Teste da placa de vídeo")


def test_placa_video_com_componente_falso(cliente, monkeypatch):
    monkeypatch.setattr(placa_video, "instalado", lambda: "1.20.1")
    r = cliente.put("/api/placa-video", json={"ligado": True})
    assert r.status_code == 200 and r.json()["ligado"] is True and config.carregar()["usar_placa_video"] is True
    assert cliente.put("/api/placa-video", json={"ligado": False}).json()["ligado"] is False


def test_testar_espera_o_trabalho(cliente, monkeypatch):
    from cortes_app import servidor
    monkeypatch.setattr(servidor, "trabalho_ativo", lambda: True)
    r = cliente.post("/api/placa-video/testar")
    assert r.status_code == 409 and "Espere terminar" in r.json()["detail"]


def test_sugestao_pc_leve_uma_vez_so(cliente, monkeypatch):
    pc_api._hardware.cache_clear()
    monkeypatch.setattr(placa_video, "hardware", lambda: {"nucleos": 4, "nucleos_fisicos": 2, "ram_gb": 8.0,
                                                         "processador": "x"})
    d = cliente.get("/api/pc").json()
    assert d["modesto"] and d["sugerir_pc_leve"] == "ficha"
    assert "abrir_com_windows" in d and "primeiros_passos" in d
    assert cliente.post("/api/pc/sugestao-pc-leve", json={"resposta": "agora_nao"}).status_code == 200
    assert cliente.get("/api/pc").json()["sugerir_pc_leve"] == ""
    assert config.carregar()["pc_leve"] is False
    assert cliente.post("/api/pc/sugestao-pc-leve", json={"resposta": "talvez"}).status_code == 400
    pc_api._hardware.cache_clear()


def test_sugestao_pelo_teste_medido(cliente, monkeypatch):
    pc_api._hardware.cache_clear()
    monkeypatch.setattr(placa_video, "hardware", lambda: {"nucleos": 4, "nucleos_fisicos": 2, "ram_gb": 8.0,
                                                         "processador": "x"})
    monkeypatch.setattr(placa_video, "ultimo_teste", lambda: {"resumo": {"pc_lento": False}})
    assert cliente.get("/api/pc").json()["sugerir_pc_leve"] == ""        # o teste mostrou que dá conta
    monkeypatch.setattr(placa_video, "ultimo_teste", lambda: {"resumo": {"pc_lento": True}})
    assert cliente.get("/api/pc").json()["sugerir_pc_leve"] == "medido"
    cliente.post("/api/pc/sugestao-pc-leve", json={"resposta": "ligar"})
    assert config.carregar()["pc_leve"] is True and cliente.get("/api/pc").json()["sugerir_pc_leve"] == ""
    pc_api._hardware.cache_clear()


def test_abrir_com_windows_fora_do_windows(cliente):
    import os
    if os.name == "nt":
        return
    r = cliente.put("/api/pc/abrir-com-windows", json={"ligado": True})
    assert r.status_code == 400
    assert cliente.put("/api/pc/abrir-com-windows", json={"ligado": False}).json()["ligado"] is False


def test_criar_lote_analisar_e_gerar(cliente, video_sintetico, monkeypatch):
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a, **k: 777)
    v = video_sintetico("deitado", dur=2.0)
    r = cliente.post("/api/lotes", json={"caminhos": [str(v)], "modo": "cortes", "quando": "noite_gerar"})
    assert r.status_code == 200, r.text
    lote = r.json()["id"]
    assert r.json()["noite"]["gerar_depois"] is True
    assert fila.item(lote)["gerar_depois"] is True
    assert cliente.get("/api/fila").json()["itens"][0]["gerar_depois"] is True


def test_retomar_e_relatorio(cliente):
    assert cliente.post("/api/fila/retomar", json={"quando": "depois"}).status_code == 400
    r = cliente.post("/api/fila/retomar", json={"quando": "noite"})
    assert r.status_code == 200 and r.json()["retomar"] is None
    assert cliente.delete("/api/fila/relatorio").status_code == 200


def test_atualizar_quando_terminar(cliente, monkeypatch):
    from cortes_app import servidor
    monkeypatch.setattr(servidor, "ao_encerrar", lambda: None)
    monkeypatch.setattr(pc_api, "ocupado_para_atualizar", lambda agora=None: "A fila da noite está gerando agora.")
    chamou = []
    monkeypatch.setattr(servidor, "_atualizar_agora", lambda: chamou.append(1) or {"ok": True})
    r = cliente.post("/api/atualizacao/instalar", json={})
    assert r.status_code == 409 and r.json()["detail"]["pode_esperar"] is True and not chamou
    monkeypatch.setattr(pc_api, "esperar_e_atualizar", lambda iniciar, intervalo=20.0: pc_api._espera.update(ativa=True))
    r = cliente.post("/api/atualizacao/instalar", json={"quando_terminar": True})
    assert r.status_code == 200 and r.json()["esperando"] is True and not chamou
    assert cliente.get("/api/atualizacao/espera").json()["esperando"] is True
    assert cliente.delete("/api/atualizacao/espera").json()["esperando"] is False


def test_espera_atualiza_quando_livre(app_isolado, monkeypatch):
    estado = {"ocupado": "rodando"}
    monkeypatch.setattr(pc_api, "ocupado_para_atualizar", lambda agora=None: estado["ocupado"])
    feito = []
    pc_api.esperar_e_atualizar(lambda: feito.append(1), intervalo=0.05)
    time.sleep(0.2)
    assert not feito and pc_api._espera["ativa"]
    estado["ocupado"] = ""
    for _ in range(40):
        if feito:
            break
        time.sleep(0.05)
    assert feito == [1] and not pc_api._espera["ativa"]


def test_celular_mostra_o_selo_do_app():
    from cortes_app import celular
    h = celular.pagina_dia({"dia": "2026-12-17", "itens": [{"titulo": "a", "nome": "a.mp4", "aprovado_pelo_app": True},
                                                           {"titulo": "b", "nome": "b.mp4"}]}, "/v/x")
    assert h.count("Aprovado pelo app — confira antes de postar") == 1


def test_componente_nao_muda_com_o_detector_em_uso(cliente, monkeypatch):
    monkeypatch.setattr(placa_video, "testando", lambda: True)
    assert cliente.post("/api/placa-video/instalar").status_code == 409
    assert cliente.delete("/api/placa-video/componente").status_code == 409
    assert "teste da placa" in pc_api.ocupado_para_atualizar()


def test_instalar_marca_antes_do_fio(app_isolado, monkeypatch):
    monkeypatch.setenv("CORTES_TESTE_DML", "1")
    import threading
    monkeypatch.setattr(threading.Thread, "start", lambda self: None)       # o fio nem começa
    placa_video._inst["rodando"] = False
    placa_video.instalar_em_segundo_plano()
    assert placa_video._inst["rodando"] is True
    import pytest
    with pytest.raises(ValueError):
        placa_video.instalar_em_segundo_plano()                              # dois cliques: um só
    placa_video._inst["rodando"] = False
    assert "--require-hashes" in placa_video.comando_instalar() and placa_video.PACOTE.endswith("==1.20.1")
