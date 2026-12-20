"""1.6.3 (A2) Render que não desperdiça horas: uma trava custa minutos.

Caso real (Danilo, Edição completa E1): a prévia já tinha travado e mesmo assim a montagem levou 2h17 até falhar;
cada bloco esperava 120 s parado, tentava de novo no processador e esperava mais 120 s. Aqui as travas são simuladas
(midia.rodar levantando midia.Travou) e cada trava "custa" 120 s no relógio de mentira."""
import json
import threading
import time
from pathlib import Path

import pytest

from cortes_app import config, fila, midia, pipeline
from cortes_app import renderizar as rend

PARADO = 120.0


def _bloco(k: int) -> list:
    return [midia.FFMPEG, "-y", "-ss", "0", "-hwaccel", "auto", "-i", "v.mp4", "-/filter_complex",
            f"filtro_bloco{k}.txt", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"bloco{k}.mkv"]


def _final(enc: str = "h264_amf") -> list:
    return [midia.FFMPEG, "-y", "-hwaccel", "auto", "-i", "bloco0.mkv", "-/filter_complex", "filtro.txt"] \
        + midia.args_encoder("libx264" if enc == "libx264" else "h264_nvenc") \
        + ["-pix_fmt", "yuv420p", "saida.mp4"]


class Relogio:
    """midia.rodar de mentira: decide por comando se trava (custa PARADO s) ou termina (custa 1 s)."""

    def __init__(self, trava):
        self.trava, self.chamadas, self.gasto = trava, [], 0.0

    def __call__(self, args, **kw):
        self.chamadas.append(list(args))
        if self.trava(list(args)):
            self.gasto += PARADO
            raise midia.Travou("Tempo esgotado: ffmpeg.exe ficou 120 s sem avançar (ffmpeg.exe)")
        self.gasto += 1.0
        return None


@pytest.fixture
def relogio(monkeypatch, tmp_path):
    monkeypatch.setattr(rend, "_aviso", lambda msg: None)
    rend.zerar_travas()
    rend._travas_do_item({})

    def fazer(trava):
        r = Relogio(trava)
        monkeypatch.setattr(midia, "rodar", r)
        return r
    yield fazer
    rend.zerar_travas()


def _na_placa(args) -> bool:
    return "-hwaccel" in args


# ---------------------------------------------------------------- (1) não repetir o que já travou
def test_placa_travou_uma_vez_os_proximos_blocos_vao_direto_ao_processador(relogio, tmp_path):
    r = relogio(_na_placa)                   # só a placa trava; o processador funciona
    for k in range(6):
        res = rend._executar(_bloco(k), tmp_path, "intermediario", 60.0)
        assert res["queda"]
    assert sum(1 for a in r.chamadas if _na_placa(a)) == 1, "a placa só é tentada uma vez no lote"
    assert len(r.chamadas) == 7 and r.gasto <= PARADO + 6


def test_caso_do_danilo_trava_em_tudo_custa_minutos(relogio, tmp_path):
    """Tudo trava (placa e processador): antes eram 120 s + 120 s em cada bloco até o fim; agora o vídeo para
    na segunda trava do mesmo tipo e os blocos seguintes nem rodam."""
    r = relogio(lambda a: True)
    erros = []
    for k in range(20):                       # uma Edição completa longa: 20 blocos
        try:
            rend._executar(_bloco(k), tmp_path, "intermediario", 300.0)
        except RuntimeError as e:
            erros.append(str(e))
    assert len(r.chamadas) == 2 and r.gasto <= 2 * PARADO + 1
    assert "travou" in erros[0] and "modo seguro" in erros[0]
    assert all("travou" in e for e in erros)


def test_mesmo_tipo_travou_duas_vezes_nao_roda_de_novo(relogio, tmp_path):
    """Bloco 1: a placa trava e o processador salva. Bloco 2: direto no processador, trava (2ª do tipo): para.
    Bloco 3: nem roda."""
    estado = {"n": 0}

    def trava(a):
        estado["n"] += 1
        return estado["n"] != 2               # só a 2ª chamada (bloco 1 no processador) termina
    r = relogio(trava)
    assert rend._executar(_bloco(1), tmp_path, "intermediario", 60.0)["queda"]
    with pytest.raises(RuntimeError, match="travou 2 vezes"):
        rend._executar(_bloco(2), tmp_path, "intermediario", 60.0)
    n = len(r.chamadas)
    with pytest.raises(RuntimeError, match="travou"):
        rend._executar(_bloco(3), tmp_path, "intermediario", 60.0)
    assert len(r.chamadas) == n, "o bloco 3 não roda: o mesmo tipo já travou duas vezes"
    assert r.gasto <= 3 * PARADO + 1


def test_tipos_diferentes_contam_separado_e_o_proximo_video_recomeca(relogio, tmp_path):
    r = relogio(lambda a: "bloco" in a[-1])          # só os blocos travam; a montagem final funciona
    for k in range(2):
        with pytest.raises(RuntimeError):
            rend._executar(_bloco(k), tmp_path, "intermediario", 60.0)
    res = rend._executar(_final(), tmp_path, "h264_nvenc", 60.0)
    # a placa já travou no lote: a final foi direto no processador (sem -hwaccel e com libx264)
    assert res["encoder"] == "libx264" and not _na_placa(r.chamadas[-1]) and "libx264" in r.chamadas[-1]
    rend._travas_do_item({})                         # próximo vídeo do lote: a contagem por tipo recomeça
    n = len(r.chamadas)
    with pytest.raises(RuntimeError):
        rend._executar(_bloco(9), tmp_path, "intermediario", 60.0)
    assert len(r.chamadas) == n + 1                  # tentou (só no processador) e parou na primeira trava


def test_erro_comum_continua_com_a_segunda_tentativa(relogio, tmp_path, monkeypatch):
    """Falha que não é trava (ex.: driver) segue como antes: tenta no processador; não conta como trava."""
    def rodar(args, **kw):
        if _na_placa(args):
            raise RuntimeError("Falha ao executar ffmpeg:\nDevice creation failed")
    monkeypatch.setattr(midia, "rodar", rodar)
    res = rend._executar(_bloco(0), tmp_path, "intermediario", 10.0)
    assert res["queda"] == "placa indisponível" and rend._TRAVAS["placa"] == 0 and not rend._TRAVAS["por_tipo"]


# ---------------------------------------------------------------- (2) prévia que travou
def test_previa_travou_a_primeira_trava_da_montagem_ja_para(relogio, tmp_path):
    rend.zerar_travas(placa_travou=True)
    rend._travas_do_item({"_previa_travou": True})
    r = relogio(lambda a: True)
    with pytest.raises(RuntimeError, match="travou"):
        rend._executar(_bloco(0), tmp_path, "intermediario", 300.0)
    for k in range(1, 10):
        with pytest.raises(RuntimeError):
            rend._executar(_bloco(k), tmp_path, "intermediario", 300.0)
    assert len(r.chamadas) == 1 and not _na_placa(r.chamadas[0]) and r.gasto == PARADO


def test_modo_seguro_tudo_no_processador_sem_camadas_de_imagem_e_com_musica(monkeypatch, tmp_path):
    """1.6.3 (premissas): o modo seguro tira só meme, emoji, efeitos prontos, logo e tela final. Música, efeitos
    sonoros, bipe e o desfoque das placas continuam."""
    visto = {}

    def falso(corte, videos, trs, cfg, trab, saida, progresso=None, previa=False):
        visto.update(corte=corte, cfg=cfg, seguro=rend._TRAVAS["seguro"])
        corte["relatorio_render"] = {"linha": "x"}
        return 10.0
    monkeypatch.setattr(rend, "_renderizar_corte", falso)
    corte = {"id": "E1", "trechos": []}
    cfg = {"render_seguro": True, "musica_edicao": True, "musica_cortes": True, "sfx_cortes": True,
           "bipe_palavrao": True, "desfocar_placas": True, "usar_tela_final": True}
    rend.renderizar_corte(corte, {}, {}, cfg, tmp_path, tmp_path / "s.mp4")
    assert visto["cfg"]["encoder"] == "libx264"
    assert visto["cfg"]["musica_edicao"] is True and visto["cfg"]["musica_cortes"] is True
    assert visto["cfg"]["sfx_cortes"] is True and visto["cfg"]["bipe_palavrao"] is True
    assert visto["cfg"]["desfocar_placas"] is True and visto["cfg"]["usar_tela_final"] is False
    assert visto["corte"]["sem_emojis"] and visto["corte"]["memes_auto"] is False and visto["seguro"]
    assert visto["corte"]["_sem_prontos"] and visto["corte"]["sem_logo"]
    assert "refeito" not in corte["relatorio_render"]["linha"], "sem '(refeito )' quando nada foi refeito"
    assert rend._linha_relatorio({"seguro": True, "segundos": 200}).startswith("Feito no modo seguro")
    rend.zerar_travas()


def test_modo_seguro_nem_tenta_a_placa(relogio, tmp_path):
    rend._travas_do_item({"render_seguro": True})
    r = relogio(lambda a: False)
    res = rend._executar(_final(), tmp_path, "h264_nvenc", 10.0)
    assert len(r.chamadas) == 1 and not _na_placa(r.chamadas[0])
    assert res["encoder"] == "libx264" and res["queda"] is None


def test_modo_seguro_teto_maior_e_sem_detector_de_lentidao(monkeypatch, tmp_path):
    """1.6.3: no modo seguro (processador, PC que já travou) devagar é o esperado: sem velocidade_min, teto
    120 + 40x a duração; o vigia de parado (120 s) continua."""
    monkeypatch.setattr(rend, "_aviso", lambda msg: None)
    vistos = []
    monkeypatch.setattr(midia, "rodar", lambda args, **kw: vistos.append(kw))
    rend.zerar_travas()
    rend._travas_do_item({"render_seguro": True})
    rend._executar(_bloco(0), tmp_path, "intermediario", 300.0)
    rend._travas_do_item({})
    rend._executar(_bloco(1), tmp_path, "intermediario", 300.0)
    rend.zerar_travas()
    seguro, normal = vistos
    assert seguro["velocidade_min"] is None and seguro["parado"] == rend.PARADO_MAX
    assert seguro["timeout"] == 120.0 + 40.0 * 300.0
    assert normal["velocidade_min"] == rend.VELOCIDADE_MIN and normal["timeout"] == rend._tempo_limite(300.0)


def test_previa_travada_so_tira_a_placa_do_proprio_item(relogio, tmp_path):
    """1.6.3: a prévia do corte das 12:00 travou: ele vai direto ao processador, mas os outros cortes do lote
    continuam tentando a placa."""
    r = relogio(lambda a: False)
    rend._travas_do_item({"_previa_travou": True})
    rend._executar(_bloco(0), tmp_path, "intermediario", 60.0)
    assert not _na_placa(r.chamadas[-1])
    rend._travas_do_item({})
    rend._executar(_bloco(1), tmp_path, "intermediario", 60.0)
    assert _na_placa(r.chamadas[-1]) and rend._TRAVAS["placa"] == 0


def test_mensagem_no_modo_seguro_nao_manda_usar_o_modo_seguro(relogio, tmp_path):
    rend._travas_do_item({"render_seguro": True})
    relogio(lambda a: True)
    with pytest.raises(RuntimeError) as e:
        rend._executar(_bloco(0), tmp_path, "intermediario", 10.0)
    assert "modo seguro" in str(e.value) and "Já estava" in str(e.value)


# ---------------------------------------------------------------- pipeline
def _lote(nome: str, plano: dict, tmp_path) -> Path:
    L = config.LOTES / nome
    (L / "prontos").mkdir(parents=True)
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    (L / "lote.json").write_text(json.dumps({"modo": plano.get("modo"), "videos": [
        {"id": "V1", "nome": "v.mp4", "caminho": str(v)}]}))
    (L / "plano.json").write_text(json.dumps(plano))
    return L


@pytest.fixture
def sem_render(app_isolado, monkeypatch):
    from cortes_app import critico, transcrever
    monkeypatch.setattr(transcrever, "transcrever", lambda *a, **k: {})
    monkeypatch.setattr(critico, "avaliar", lambda *a, **k: {"tecnico": []})
    monkeypatch.setattr(pipeline, "_miniatura", lambda a, b, t: Path(b).write_bytes(b"j"))
    monkeypatch.setattr(pipeline, "_thumbnail", lambda *a, **k: None)
    monkeypatch.setattr(pipeline, "_capa_edicao", lambda *a, **k: False)
    monkeypatch.setattr(pipeline, "_agenda", lambda *a: None)
    monkeypatch.setattr(midia, "info", lambda c: midia.InfoVideo(str(c), 1000.0, 1920, 1080, 30.0, True))
    yield
    rend.zerar_travas()


def _edicao(**extra) -> dict:
    return {"modo": "edicao", "edicao": {"id": "E1", "titulo": "Dia", "formato": "horizontal",
                                        "trechos": [{"video": "V1", "inicio": 0, "fim": 10}], **extra}}


def test_previa_que_travou_fica_marcada_no_plano(sem_render, monkeypatch, tmp_path):
    _lote("p1", _edicao(), tmp_path)

    def trava(*a, **k):
        raise RuntimeError(rend._msg_travou(2))
    monkeypatch.setattr(rend, "renderizar_corte", trava)
    def simples(tr, v, saida, limite=120):
        Path(saida).parent.mkdir(parents=True, exist_ok=True)
        Path(saida).write_bytes(b"p")
    monkeypatch.setattr(pipeline, "gerar_previa", simples)
    pipeline._previa_e_marcar("p1", "E1")
    it = pipeline.ler("p1", "plano.json")["edicao"]
    assert it["previa_estado"] == "pronta" and it["previa_travou"] is True and "travou" in it["previa_falha"]
    # a prévia de verdade saiu depois: a marca some
    monkeypatch.setattr(rend, "renderizar_corte", lambda c, v, t, cfg, trab, saida, **k: simples(0, 0, saida))
    pipeline._previa_e_marcar("p1", "E1")
    it = pipeline.ler("p1", "plano.json")["edicao"]
    assert "previa_travou" not in it and "previa_falha" not in it


def test_render_avisa_antes_quando_a_previa_travou(sem_render, monkeypatch, tmp_path):
    _lote("p2", _edicao(previa_travou=True, previa_falha="travou"), tmp_path)
    visto = {}

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        rend._travas_do_item(cfg)
        visto.update(cfg=cfg, placa=rend._TRAVAS["placa"], placa_item=rend._TRAVAS["placa_item"],
                     status=(pipeline.ler("p2", "status.json") or {}).get("mensagem", ""))
        raise RuntimeError(rend._msg_travou(1))
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    with pytest.raises(RuntimeError, match="O vídeo não foi gerado: A montagem do vídeo travou"):
        pipeline.renderizar("p2")
    # 1.6.3: a placa não é desligada para o lote inteiro; só este item vai direto ao processador
    assert visto["cfg"]["_previa_travou"] is True and visto["placa"] == 0 and visto["placa_item"] is True
    log = (config.LOTES / "p2" / "log.txt").read_text(encoding="utf-8")
    evs = [e for e in pipeline.eventos() if e.get("lote") == "p2" and e.get("tipo") == "render"]
    assert evs and "modo seguro" in evs[0]["texto"] and "A prévia deste vídeo travou" in log
    assert "A prévia deste vídeo travou" in visto["status"]        # avisado ANTES de começar a montar
    assert "E1" not in visto["status"] and "E1" not in evs[0]["texto"], "sem id interno na tela"
    it = pipeline.ler("p2", "plano.json")["edicao"]
    assert "travou" in it["erro_render"] and "modo seguro" in it["erro_render"]


def test_render_modo_seguro_pelo_extra(sem_render, monkeypatch, tmp_path):
    _lote("p3", _edicao(previa_travou=True), tmp_path)
    visto = {}

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        visto["cfg"] = cfg
        Path(saida).write_bytes(b"ok")
        return 300.0
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    pipeline.renderizar("p3", ["E1", "+seguro"])
    assert visto["cfg"]["render_seguro"] is True and visto["cfg"]["_previa_travou"] is False
    assert pipeline.ler("p3", "lote.json")["modo_seguro"] is True, "a tela mostra que foi no modo seguro"
    pipeline.renderizar("p3", ["E1"])
    assert pipeline.ler("p3", "lote.json")["modo_seguro"] is False, "geração normal desmarca"
    import os as _os
    from cortes_app import placa_video
    assert not _os.environ.get(placa_video.ENV_SEGURO)
    assert not [e for e in pipeline.eventos() if e.get("lote") == "p3" and e.get("tipo") == "render"]
    it = pipeline.ler("p3", "plano.json")["edicao"]
    assert Path(it["arquivo"]).exists() and "previa_travou" not in it, "saiu: o aviso da prévia some"


def test_os_que_deram_certo_ficam_e_a_mensagem_diz_quais_faltaram(sem_render, monkeypatch, tmp_path):
    _lote("p4", {"modo": "cortes", "cortes": [
        {"id": f"C{k}", "aprovado": True, "titulo_gancho": f"t{k}", "trechos": [], "horario": h}
        for k, h in ((1, "09:00"), (2, "18:00"), (3, "21:00"))]}, tmp_path)

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        if c["id"] == "C2":
            raise RuntimeError(rend._msg_travou(2))
        Path(saida).write_bytes(b"ok")
        return 70.0
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    pipeline.renderizar("p4")
    st = pipeline.ler("p4", "status.json")
    assert st["etapa"] == "pronto"
    # 1.6.3: o corte pelo horário de publicação, sem id interno (C1, C2…)
    assert st["mensagem"].startswith("2 de 3 vídeos prontos. Faltou o corte das 18:00: a montagem do vídeo travou")
    assert not any(f"C{k}" in st["mensagem"] for k in range(1, 4))
    cortes = {c["id"]: c for c in pipeline.ler("p4", "plano.json")["cortes"]}
    assert Path(cortes["C1"]["arquivo"]).exists() and Path(cortes["C3"]["arquivo"]).exists()
    assert "arquivo" not in cortes["C2"] and cortes["C2"]["erro_render"]


def test_os_dois_a_curta_falha_e_a_longa_fica_pronta(sem_render, monkeypatch, tmp_path):
    _lote("p5", _edicao(destino="os_dois", versao_curta={"total_longo": 20, "total_curto": 10, "removidos": []}),
          tmp_path)
    from cortes_app import versao_curta
    monkeypatch.setattr(versao_curta, "item_curto", lambda c, vc: dict(c))
    monkeypatch.setattr(versao_curta, "para_vertical", lambda c: dict(c, formato="vertical"))

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        if "reels" in Path(saida).name:
            raise RuntimeError(rend._msg_travou(2))
        Path(saida).write_bytes(b"longa")
        return 600.0
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    pipeline.renderizar("p5")                         # não levanta "Nenhum vídeo foi gerado"
    it = pipeline.ler("p5", "plano.json")["edicao"]
    st = pipeline.ler("p5", "status.json")
    assert Path(it["arquivo"]).exists() and it["duracao_final"] == 600.0 and "erro_render" not in it
    assert "travou" in it["erro_curta"] and "arquivo_curto" not in it
    assert st["etapa"] == "pronto" and "versão curta não saiu" in st["mensagem"] and "E1" not in st["mensagem"]


# ---------------------------------------------------------------- fila
def test_conferir_render_avisa_previa_travada(app_isolado, tmp_path):
    _lote("f1", _edicao(previa_travou=True), tmp_path)
    r = fila.conferir_render("f1")
    assert any("travou" in a and "modo seguro" in a for a in r["avisos"])
    r2 = fila.conferir_render("f1", ["E1", "+seguro"])
    assert not any("travou" in a for a in r2["avisos"])


def test_parar_vigia_espera_o_disparo_terminar(app_isolado, monkeypatch):
    comecou, terminou = threading.Event(), threading.Event()

    def processar():
        comecou.set()
        time.sleep(0.6)                               # um disparo demorado (abrir o processo do render)
        terminou.set()
    monkeypatch.setattr(fila, "processar", processar)
    monkeypatch.setattr(fila, "checar_retomar", lambda: None)
    monkeypatch.setattr(fila, "tem_pendentes", lambda: False)
    fila.iniciar_vigia(intervalo=0.01)
    try:
        assert comecou.wait(5)
        assert fila.parar_vigia(espera=5) is True
        assert terminou.is_set(), "parar_vigia voltou antes de o disparo em andamento terminar"
        assert not fila._vigia["th"].is_alive()
    finally:
        fila.parar_vigia(espera=5)
