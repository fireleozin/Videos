"""1.6.3: pontos do crítico de funções (2ª passada): render interrompido só nos itens pedidos, id do relato atômico,
"Mostrar no Explorador" com vírgula no caminho, nome de anexo, processo_vivo, vigia da fila e a frase dos cortes.
Sem mídia real: tudo com arquivos falsos e mocks."""
import io
import json
import threading
import time
from pathlib import Path

import pytest

from cortes_app import config, diagnostico as dg, explorador, fila, pipeline


# ---------------------------------------------------------------- 1. render interrompido
def _lote_cortes(nome: str, tmp_path, cortes: list) -> Path:
    L = config.LOTES / nome
    (L / "prontos").mkdir(parents=True)
    (L / "lote.json").write_text(json.dumps({"modo": "cortes", "videos": []}))
    (L / "plano.json").write_text(json.dumps({"modo": "cortes", "cortes": cortes}))
    return L


def _status_morto(nome: str, pedido=None):
    st = {"etapa": "renderizando", "progresso": 0.4, "mensagem": "Vídeo 2 de 2", "erro": "", "pid": 999999,
          "pid_criado": 1.0, "grupo": "renderizando", "inicio": time.time() - 500, "desde": time.time() - 500,
          "atualizado": time.time() - 300}
    if pedido is not None:
        st["render_pedido"] = pedido
    pipeline.gravar(nome, "status.json", st)


@pytest.fixture
def morto(monkeypatch):
    monkeypatch.setattr(pipeline, "processo_vivo", lambda *a, **k: False)


def test_interrompido_marca_so_os_pedidos_nesta_geracao(app_isolado, morto, tmp_path):
    L = _lote_cortes("ri1", tmp_path, [
        {"id": "C1", "aprovado": True, "horario": "09:00"},
        {"id": "C2", "aprovado": True, "horario": "12:00"},
        {"id": "C3", "aprovado": True, "horario": "15:00"},     # aprovado, mas não foi pedido agora
    ])
    pronto = L / "prontos" / "c1.mp4"
    pronto.write_bytes(b"v")
    plano = pipeline.ler("ri1", "plano.json")
    plano["cortes"][0]["arquivo"] = str(pronto)
    pipeline.gravar("ri1", "plano.json", plano)
    _status_morto("ri1", {"ids": ["C1", "C2"], "curta": False, "seguro": False})
    st = pipeline.status_real("ri1")
    assert st["etapa"] == "erro" and "1 de 2 vídeos prontos" in st["erro"]
    cortes = {c["id"]: c for c in pipeline.ler("ri1", "plano.json")["cortes"]}
    assert "erro_render" not in cortes["C1"]
    assert "erro_render" in cortes["C2"]
    assert "erro_render" not in cortes["C3"], "C3 nem foi pedido nesta geração"


def test_interrompido_status_antigo_sem_lista_marca_todos_os_aprovados(app_isolado, morto, tmp_path):
    _lote_cortes("ri2", tmp_path, [{"id": "C1", "aprovado": True}, {"id": "C2", "aprovado": True},
                                   {"id": "C3", "aprovado": False}])
    _status_morto("ri2")
    st = pipeline.status_real("ri2")
    assert "0 de 2 vídeos prontos" in st["erro"]
    cortes = {c["id"]: c for c in pipeline.ler("ri2", "plano.json")["cortes"]}
    assert "erro_render" in cortes["C1"] and "erro_render" in cortes["C2"] and "erro_render" not in cortes["C3"]


def test_interrompido_so_a_versao_curta_marca_a_curta(app_isolado, morto, tmp_path):
    L = config.LOTES / "ri3"
    (L / "prontos").mkdir(parents=True)
    longa = L / "prontos" / "dia_youtube.mp4"
    longa.write_bytes(b"v")
    (L / "lote.json").write_text(json.dumps({"modo": "edicao", "videos": []}))
    (L / "plano.json").write_text(json.dumps({"modo": "edicao", "edicao": {
        "id": "E1", "arquivo": str(longa), "duracao_final": 600.0, "destino": "os_dois",
        "arquivo_curto": str(L / "prontos" / "sumiu_reels.mp4"), "duracao_curta": 100.0}}))
    _status_morto("ri3", {"ids": ["E1"], "curta": True, "seguro": False})
    st = pipeline.status_real("ri3")
    assert st["etapa"] == "erro" and "versão curta" in st["erro"] and "longo continua pronto" in st["erro"]
    it = pipeline.ler("ri3", "plano.json")["edicao"]
    assert "erro_render" not in it and it["arquivo"] == str(longa), "a longa continua pronta"
    assert "versão curta" in it["erro_curta"] and "arquivo_curto" not in it and "duracao_curta" not in it


def test_interrompido_video_de_antes_continua_com_aviso(app_isolado, morto, tmp_path):
    """1.6.3: gerando de novo um corte que já tinha vídeo: o de antes (anterior ao começo desta geração) continua
    pronto, com erro_render + erro_render_mantido; o temporário ….gerando.mp4 sai da pasta."""
    import os
    L = _lote_cortes("ri6", tmp_path, [{"id": "C1", "aprovado": True, "horario": "09:00"}])
    velho = L / "prontos" / "c1.mp4"
    velho.write_bytes(b"v")
    os.utime(velho, (time.time() - 3600, time.time() - 3600))
    (L / "prontos" / "c1.gerando.mp4").write_bytes(b"metade")
    plano = pipeline.ler("ri6", "plano.json")
    plano["cortes"][0].update(arquivo=str(velho), duracao_final=70.0)
    pipeline.gravar("ri6", "plano.json", plano)
    _status_morto("ri6", {"ids": ["C1"], "curta": False, "seguro": False})
    st = pipeline.status_real("ri6")
    assert "0 de 1 vídeo pronto" in st["erro"]
    c = pipeline.ler("ri6", "plano.json")["cortes"][0]
    assert c["erro_render"] and c["erro_render_mantido"] is True and c["arquivo"] == str(velho) and velho.exists()
    assert not (L / "prontos" / "c1.gerando.mp4").exists()


def test_status_guarda_o_pedido_so_no_mesmo_processo(app_isolado, tmp_path):
    _lote_cortes("ri4", tmp_path, [{"id": "C1", "aprovado": True}])
    pipeline.status("ri4", "renderizando", 0.0, "Começando…")
    pipeline._gravar_pedido_render("ri4", ["C1"], True, False)
    pipeline.status("ri4", "renderizando", 0.5, "Vídeo 1 de 1")
    assert pipeline.ler("ri4", "status.json")["render_pedido"] == {"ids": ["C1"], "curta": True, "seguro": False}
    st = pipeline.ler("ri4", "status.json")
    st["pid"] = 999999                                        # gravado por OUTRO processo (geração anterior)
    pipeline.gravar("ri4", "status.json", st)
    pipeline.status("ri4", "renderizando", 0.0, "Começando…")
    assert "render_pedido" not in pipeline.ler("ri4", "status.json")


def test_renderizar_grava_os_ids_pedidos(app_isolado, monkeypatch, tmp_path):
    from cortes_app import critico, midia, transcrever
    from cortes_app import renderizar as rend
    _lote_cortes("ri5", tmp_path, [{"id": "C1", "aprovado": True, "horario": "09:00", "trechos": []},
                                   {"id": "C2", "aprovado": True, "horario": "12:00", "trechos": []}])
    dados = pipeline.ler("ri5", "lote.json")
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    dados["videos"] = [{"id": "V1", "nome": "v.mp4", "caminho": str(v)}]
    pipeline.gravar("ri5", "lote.json", dados)
    monkeypatch.setattr(transcrever, "transcrever", lambda *a, **k: {})
    monkeypatch.setattr(critico, "avaliar", lambda *a, **k: {"tecnico": []})
    monkeypatch.setattr(pipeline, "_miniatura", lambda a, b, t: Path(b).write_bytes(b"j"))
    monkeypatch.setattr(pipeline, "_agenda", lambda *a: None)
    monkeypatch.setattr(pipeline, "_preparar_copia_leve", lambda *a, **k: None)
    monkeypatch.setattr(midia, "info", lambda c: midia.InfoVideo(str(c), 1000.0, 1920, 1080, 30.0, True))
    visto = {}

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        visto["pedido"] = (pipeline.ler("ri5", "status.json") or {}).get("render_pedido")
        Path(saida).write_bytes(b"ok")
        return 70.0
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    pipeline.status("ri5", "renderizando", 0.0, "Começando…")
    pipeline.renderizar("ri5", ["C2", "+seguro"])
    assert visto["pedido"] == {"ids": ["C2"], "curta": False, "seguro": True}
    rend.zerar_travas()


# ---------------------------------------------------------------- 2. id do relato
@pytest.fixture
def relato_rapido(app_isolado, monkeypatch):
    real = time.strftime
    monkeypatch.setattr(dg, "montar", lambda versao="": {"texto": "diag", "gerado_em": 0})
    monkeypatch.setattr(dg.time, "strftime",
                        lambda f, *a: "relato_20261220_101010" if f.startswith("relato_") else real(f, *a))


def test_dois_relatos_ao_mesmo_tempo_ganham_pastas_diferentes(relato_rapido, monkeypatch):
    barreira = threading.Barrier(2)
    real_redigir = dg.redigir

    def redigir(t):                          # os dois chegam juntos na escolha do id
        barreira.wait(5)
        return real_redigir(t)
    monkeypatch.setattr(dg, "redigir", redigir)
    res, erros = [], []

    def salvar(k):
        try:
            res.append(dg.salvar_relato(f"relato {k}", anexos=[(f"print{k}.png", io.BytesIO(b"png" * 10))]))
        except Exception as e:  # noqa: BLE001
            erros.append(e)
    ths = [threading.Thread(target=salvar, args=(k,)) for k in (1, 2)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(10)
    assert not erros, erros
    ids = sorted(r["id"] for r in res)
    assert ids == ["relato_20261220_101010", "relato_20261220_101010_2"]
    for r in res:
        assert Path(r["arquivo"]).is_file() and (Path(r["pasta"]) / r["zip"]).is_file()
        assert len(r["anexos"]) == 1


def test_relato_que_falha_apaga_so_a_pasta_que_ele_criou(relato_rapido):
    base = dg.pasta_relatos()
    outro = base / "relato_20261220_101010"          # de outro pedido (ainda gravando)
    (outro / "anexos").mkdir(parents=True)
    (outro / "anexos" / "a.png").write_bytes(b"x")
    with pytest.raises(dg.ErroRelato, match="vazio"):
        dg.salvar_relato("x", anexos=[("vazio.png", io.BytesIO(b""))])
    assert (outro / "anexos" / "a.png").is_file(), "a pasta do outro pedido não pode sumir"
    assert not (base / "relato_20261220_101010_2").exists()


# ---------------------------------------------------------------- 3. Explorador com vírgula
def test_mostrar_no_explorador_com_virgula_espaco_e_acento(monkeypatch):
    chamadas = []
    monkeypatch.setattr(explorador.subprocess, "Popen", lambda cmd, **kw: chamadas.append((cmd, kw)))
    caminho = r"D:\CortesApp\dados\lotes\Sáb 13, vídeo\prontos\18h00_C1_corrida, final.mp4"
    assert explorador.mostrar(caminho, windows=True) is True
    cmd, kw = chamadas[0]
    assert isinstance(cmd, str), "string única: com lista o explorer quebra o caminho na vírgula"
    assert cmd == f'explorer /select,"{Path(caminho)}"'
    assert "creationflags" in kw
    assert explorador.mostrar(caminho, windows=False) is False and len(chamadas) == 1
    with pytest.raises(ValueError):
        explorador.comando_selecionar('D:\\a"b.mp4')


def test_rotas_usam_o_explorador_central():
    raiz = Path(pipeline.__file__).parent
    for arq in ("dia_a_dia_api.py", "servidor.py", "voz_api.py"):
        texto = (raiz / arq).read_text(encoding="utf-8")
        assert '"/select,"' not in texto and "explorador.mostrar(" in texto, arq


# ---------------------------------------------------------------- 4. nome do anexo
@pytest.mark.parametrize("entrada,saida", [
    (".png", "anexo.png"), ("...jpg", "anexo.jpg"), ("foto.", "foto"), (".hidden.txt", "hidden.txt"),
    ("print\u202egnp.exe", "printgnp.exe"), ("tela\u200b.png", "tela.png"), ("a\u2066b\u2069.log", "ab.log"),
    ("ok.png", "ok.png"), ("relato. ", "relato"),
])
def test_nome_seguro_extensao_e_invisiveis(entrada, saida):
    assert dg.nome_seguro(entrada) == saida


def test_so_extensao_vira_anexo_e_ponto_no_fim_continua_recusado():
    assert dg.tipo_anexo(dg.nome_seguro(".png")) == "imagem"
    with pytest.raises(dg.ErroRelato):
        dg.tipo_anexo(dg.nome_seguro("foto."))
    with pytest.raises(dg.ErroRelato):            # U+202E disfarçando "exe" de "png" não passa como imagem
        dg.tipo_anexo(dg.nome_seguro("foto\u202egnp.exe"))


# ---------------------------------------------------------------- 5. requirements
def test_requirements_pede_starlette_com_max_part_size():
    req = (Path(pipeline.__file__).parent.parent / "requirements.txt").read_text(encoding="utf-8")
    linhas = [ln.split("#")[0].strip().replace(" ", "") for ln in req.splitlines()]
    assert "starlette>=0.44" in linhas
    assert any(ln.startswith("fastapi>=0.115") for ln in linhas)


# ---------------------------------------------------------------- 6. processo_vivo
def test_processo_vivo_access_denied_e_no_such_process(monkeypatch):
    import psutil

    class SemPermissao:
        def __init__(self, pid):
            pass

        def status(self):
            raise psutil.AccessDenied(123)

    class SemPermissaoNaHora:
        def __init__(self, pid):
            pass

        def status(self):
            return psutil.STATUS_RUNNING

        def create_time(self):
            raise psutil.AccessDenied(123)

    class Sumiu:
        def __init__(self, pid):
            raise psutil.NoSuchProcess(123)

    class Estranho:
        def __init__(self, pid):
            raise OSError("estranho")
    monkeypatch.setattr(psutil, "pid_exists", lambda pid: True)
    monkeypatch.setattr(psutil, "Process", SemPermissao)
    assert pipeline.processo_vivo(123, 1.0) is True
    monkeypatch.setattr(psutil, "Process", SemPermissaoNaHora)
    assert pipeline.processo_vivo(123, 1.0) is True
    monkeypatch.setattr(psutil, "Process", Sumiu)
    assert pipeline.processo_vivo(123) is False
    monkeypatch.setattr(psutil, "Process", Estranho)
    assert pipeline.processo_vivo(123) is False
    monkeypatch.setattr(psutil, "pid_exists", lambda pid: False)
    assert pipeline.processo_vivo(123) is False
    assert pipeline.processo_vivo(None) is False


# ---------------------------------------------------------------- 7. vigia da fila
def test_iniciar_vigia_recria_se_a_thread_morre_logo_depois_do_clear(app_isolado, monkeypatch):
    monkeypatch.setattr(fila, "processar", lambda: None)
    monkeypatch.setattr(fila, "checar_retomar", lambda: None)
    monkeypatch.setattr(fila, "tem_pendentes", lambda: False)

    class Saindo:
        """Thread que já tinha visto o "parar" e termina logo depois do clear()."""
        def __init__(self):
            self.vivo, self.joins = True, []

        def is_alive(self):
            return self.vivo

        def join(self, timeout=None):
            self.joins.append(timeout)
            if len(self.joins) >= 2:
                self.vivo = False
    velha = Saindo()
    monkeypatch.setitem(fila._vigia, "th", velha)
    fila._vigia["parar"].set()
    try:
        fila.iniciar_vigia(intervalo=0.01)
        nova = fila._vigia["th"]
        assert nova is not velha and nova.is_alive() and not fila._vigia["parar"].is_set()
        assert velha.joins[-1] == pytest.approx(1.0)
    finally:
        fila.parar_vigia(espera=5)


# ---------------------------------------------------------------- 9. frase dos cortes misturados
def test_nomes_itens_misturados_fica_natural():
    assert pipeline.nomes_itens([{"horario": "12:00"}]) == "o corte das 12:00"
    assert pipeline.nomes_itens([{"horario": "12:00"}, {"horario": "21:00"}]) == "os cortes das 12:00 e 21:00"
    mist = pipeline.nomes_itens([{"horario": "12:00"}, {}, {"titulo_gancho": "Corrida maluca"}])
    assert mist == "os 3 cortes (12:00, “Corrida maluca” e sem horário)"
    assert "d" + mist == "dos 3 cortes (12:00, “Corrida maluca” e sem horário)"
    assert pipeline.nomes_itens([{"horario": "12:00"}, {}, {}]) == "os 3 cortes (12:00 e 2 sem horário)"
    assert pipeline.nomes_itens([{}, {}]) == "os 2 cortes sem horário"
    assert pipeline.nomes_itens([{"horario": "09:00"}] + [{}] * 5) == "os 6 cortes"
    assert pipeline.nomes_itens([{}, {}], edicao=True) == "o vídeo"


# ---------------------------------------------------------------- 11. gerar de novo e falhar mantém o vídeo antigo
@pytest.fixture
def cortes_falsos(app_isolado, monkeypatch, tmp_path):
    from cortes_app import critico, midia, transcrever
    from cortes_app import renderizar as rend
    L = _lote_cortes("rf1", tmp_path, [{"id": "C1", "aprovado": True, "horario": "18:00", "titulo_gancho": "Corrida",
                                       "trechos": []}])
    dados = pipeline.ler("rf1", "lote.json")
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    dados["videos"] = [{"id": "V1", "nome": "v.mp4", "caminho": str(v)}]
    pipeline.gravar("rf1", "lote.json", dados)
    monkeypatch.setattr(transcrever, "transcrever", lambda *a, **k: {})
    monkeypatch.setattr(critico, "avaliar", lambda *a, **k: {"tecnico": []})
    monkeypatch.setattr(pipeline, "_miniatura", lambda a, b, t: Path(b).write_bytes(b"j"))
    monkeypatch.setattr(pipeline, "_agenda", lambda *a: None)
    monkeypatch.setattr(pipeline, "_preparar_copia_leve", lambda *a, **k: None)
    monkeypatch.setattr(midia, "info", lambda c: midia.InfoVideo(str(c), 1000.0, 1920, 1080, 30.0, True))
    estado = {"falhar": False, "conteudo": b"v1"}

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        if estado["falhar"]:
            Path(saida).write_bytes(b"metade")
            raise RuntimeError("ffmpeg caiu")
        Path(saida).write_bytes(estado["conteudo"])
        c["relatorio_render"] = {"linha": f"feito {estado['conteudo'].decode()}", "avisos": []}
        return 70.0
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    yield L, estado
    rend.zerar_travas()


def _c1():
    return pipeline.ler("rf1", "plano.json")["cortes"][0]


def test_gerar_de_novo_e_falhar_mantem_o_video_e_o_plano_antigos(cortes_falsos):
    L, estado = cortes_falsos
    pipeline.renderizar("rf1")
    antes = _c1()
    arq = Path(antes["arquivo"])
    assert arq.read_bytes() == b"v1" and arq.parent == L / "prontos"
    estado["falhar"] = True
    pipeline.renderizar("rf1")          # 1.6.3: o vídeo de antes continua valendo: o lote fica pronto, não em erro
    st = pipeline.ler("rf1", "status.json")
    assert st["etapa"] == "pronto" and "continua valendo" in st["mensagem"]
    c = _c1()
    assert arq.read_bytes() == b"v1" and arq.with_suffix(".jpg").exists()
    assert c["arquivo"] == str(arq) and c["relatorio_render"] == antes["relatorio_render"]
    assert c["erro_render"] and c["erro_render_mantido"] is True and c["erro_render_em"] > 0
    assert not list((L / "prontos").glob("*.gerando*"))
    falhas = fila._resumo_render("rf1")["falhas"] if hasattr(fila, "_resumo_render") else []
    assert falhas and falhas[0]["mantido"] is True
    estado.update(falhar=False, conteudo=b"v2")               # tentar de novo e dar certo: limpa o aviso
    pipeline.renderizar("rf1")
    c = _c1()
    assert Path(c["arquivo"]).read_bytes() == b"v2"
    assert not any(k in c for k in ("erro_render", "erro_render_mantido", "erro_render_em"))


def test_sem_video_antigo_a_falha_deixa_o_item_sem_arquivo(cortes_falsos):
    _L, estado = cortes_falsos
    estado["falhar"] = True
    with pytest.raises(RuntimeError):
        pipeline.renderizar("rf1")
    c = _c1()
    assert c["erro_render"] and "arquivo" not in c and "erro_render_mantido" not in c


def test_titulo_mudou_a_versao_antiga_so_sai_quando_a_nova_da_certo(cortes_falsos):
    L, estado = cortes_falsos
    pipeline.renderizar("rf1")
    velho = Path(_c1()["arquivo"])
    plano = pipeline.ler("rf1", "plano.json")
    plano["cortes"][0]["horario"] = "21:00"                  # o nome do arquivo muda
    pipeline.gravar("rf1", "plano.json", plano)
    estado["falhar"] = True
    pipeline.renderizar("rf1")              # vídeo de antes mantido: lote continua pronto
    assert velho.exists() and _c1()["arquivo"] == str(velho)
    estado.update(falhar=False, conteudo=b"v2")
    pipeline.renderizar("rf1")
    novo = Path(_c1()["arquivo"])
    assert novo != velho and novo.read_bytes() == b"v2" and "21h00" in novo.name
    assert not velho.exists() and not velho.with_suffix(".jpg").exists()


def test_instalar_pronto_com_o_antigo_aberto_no_player(tmp_path, monkeypatch):
    import os as _os
    real = _os.replace
    destino = tmp_path / "18h00_C1.mp4"
    destino.write_bytes(b"antigo")
    (tmp_path / "18h00_C1.srt").write_bytes(b"srt antigo")

    def gerar():
        g = pipeline._tmp_de(destino)
        g.write_bytes(b"novo")
        return g
    # 1) travado só um pouco (o player soltou): entra no lugar, sem aviso; legenda velha some (o novo não tem)
    falhas = {"n": 2}

    def preso_um_pouco(a, b):
        if Path(b) == destino and falhas["n"] > 0:
            falhas["n"] -= 1
            raise PermissionError("em uso")
        return real(a, b)
    monkeypatch.setattr(pipeline.os, "replace", preso_um_pouco)
    final, aviso = pipeline._instalar_pronto(gerar(), destino, espera=0)
    assert final == destino and aviso is None and destino.read_bytes() == b"novo"
    assert not (tmp_path / "18h00_C1.srt").exists()
    # 2) sempre travado: salva como _v2 e avisa (o antigo fica intacto)
    monkeypatch.setattr(pipeline.os, "replace",
                        lambda a, b: (_ for _ in ()).throw(PermissionError("em uso")) if Path(b) == destino
                        else real(a, b))
    final, aviso = pipeline._instalar_pronto(gerar(), destino, espera=0)
    assert final.name == "18h00_C1_v2.mp4" and final.read_bytes() == b"novo" and "aberto" in aviso
    assert destino.read_bytes() == b"novo"
    # 3) nada dá: fica o temporário, com aviso
    monkeypatch.setattr(pipeline.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError("em uso")))
    g = gerar()
    final, aviso = pipeline._instalar_pronto(g, destino, tentativas=2, espera=0)
    assert final == g and g.exists() and "ficou salvo como" in aviso


def test_dica_de_trava_sugere_primeiro_o_modo_seguro():
    from cortes_app import renderizar as rend
    rend.zerar_travas()
    msg = rend._msg_travou(1)
    assert "travou" in msg and msg.endswith("Use “Gerar no modo seguro” ou feche outros programas e tente de novo.")
