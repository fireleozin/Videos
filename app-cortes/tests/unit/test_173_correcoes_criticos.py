"""1.7.3: correções pedidas pelos críticos (F2, F5, F6, F7, F1 sem vídeo).

- F2: com a pasta de trabalho (máscara, sem limite de pedaços) os pedaços NÃO aumentam: 490 placas em 60 s viravam
  29 pedaços enormes antes de chegar à máscara.
- F5: espelho do selo para a 1.7.2 com a unidade em MAIÚSCULAS (como o vídeo da 1.7.3 mostra).
- F6: pacote de um PC na 1.7.2 com o estilo "podcast" (lá era o roxo) entra como "podcast_roxo".
- F7: a máscara das placas usa o fps de saída do grafo (no máximo 120), não o fps do arquivo.
- F1: o seguimento de várias trilhas lê cada janela de tempo UMA vez (montar_trilhas chama seguir.lote)."""
import io
import json
import random
import zipfile
from types import SimpleNamespace

from cortes_app import config, desafio, editor_render as er, placas


def _areas_estrada(n_placas: int = 490, dur: float = 60.0) -> list:
    """Áreas como o detector entrega (um pedaço curto por par de detecções), muitas placas em `dur` s."""
    rnd = random.Random(7)
    out = []
    for k in range(n_placas):
        t0 = rnd.random() * (dur - 3)
        x, y = 0.05 + rnd.random() * 0.8, 0.5 + rnd.random() * 0.4
        vx = (rnd.random() - 0.5) * 0.05
        t = t0
        while t < t0 + 1.5:
            out.append({"x": x + vx * (t - t0), "y": y, "w": 0.06, "h": 0.03, "t0": round(t, 3),
                        "t1": round(t + 0.17, 3), "placa": True, "trilha": k})
            t += 0.17
    return out


def test_f2_com_mascara_os_pedacos_ficam_do_tamanho_da_placa(tmp_path, monkeypatch):
    areas = _areas_estrada()
    sem_limite, forcou = er.juntar_areas(areas, limite=er.SEM_LIMITE)
    assert not forcou and len(sem_limite) > er.MAX_AREAS_TRECHO
    assert max(p["w"] * p["h"] for p in sem_limite) < 0.01          # nenhum pedaço enorme
    com_limite, forcou2 = er.juntar_areas(areas)
    assert forcou2 and len(com_limite) <= er.MAX_AREAS_TRECHO + 10   # sem pasta (narração antiga): aumenta

    # extras_trecho com pasta: guarda os pedaços pequenos e liga a máscara
    monkeypatch.setattr(er, "areas_borrar", lambda *a, **k: areas)
    inf = SimpleNamespace(largura=1920, altura=1080, fps=30.0, vertical=False, duracao=60.0)
    out = er.extras_trecho({}, {}, "V1", "x.mp4", inf, 0.0, 60.0, "auto", "horizontal", usa_cinema=False,
                           pasta=tmp_path)
    assert out["pasta_borrar"] == str(tmp_path) and len(out["borrar"]) == len(sem_limite)
    # e o filtro_borrar não junta de novo (a máscara recebe as caixas pequenas)
    vistos = {}

    def falsa(areas_, inf_, r, pasta, fps):
        vistos["n"], vistos["fps"] = len(areas_), fps
        return ",null"
    monkeypatch.setattr(er, "_borrar_mascara", falsa)
    t = {"borrar": out["borrar"], "inf": inf, "pasta_borrar": str(tmp_path), "fps_saida": 30}
    assert er.filtro_borrar(t, 0) == ",null"
    assert vistos["n"] == len(sem_limite)
    # narração (manda as áreas cruas, com pasta): também sem aumentar
    vistos.clear()
    er.filtro_borrar({"borrar": areas, "inf": inf, "pasta_borrar": str(tmp_path)}, 0)
    assert vistos["n"] == len(sem_limite)


def test_f7_mascara_no_fps_de_saida_limitado_a_120(tmp_path, monkeypatch):
    vistos = []
    monkeypatch.setattr(er, "_borrar_mascara", lambda a, i, r, p, fps: vistos.append(fps) or ",null")
    areas = _areas_estrada(200)
    inf = SimpleNamespace(largura=1920, altura=1080, fps=1000.0)     # celular com fps variável lido errado
    er.filtro_borrar({"borrar": areas, "inf": inf, "pasta_borrar": str(tmp_path), "fps_saida": 30}, 0)
    er.filtro_borrar({"borrar": areas, "inf": inf, "pasta_borrar": str(tmp_path)}, 0)
    er.filtro_borrar({"borrar": areas, "inf": SimpleNamespace(largura=1920, altura=1080, fps=None),
                      "pasta_borrar": str(tmp_path)}, 0)
    assert vistos == [30.0, 120.0, 30.0]


def test_f5_espelho_com_unidade_em_maiusculas():
    d = desafio.normalizar({"ligado": True, "tipo": "meta", "unidade": "seguidores", "unidade_lado": "depois",
                            "texto": "{feito}/{alvo_curto} {unidade}", "alvo": 10000, "feito": 4200})
    assert desafio.espelho_legado(d)["texto"] == "{acumulado}/{total_curto} SEGUIDORES"
    assert desafio.texto_do_selo(d) == "4.200/10K SEGUIDORES"


def _zip(dados: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pacote.json", json.dumps(dict({"formato": "estudio-de-cortes/pacote-canal", "versao": 1}, **dados)))
    return buf.getvalue()


def test_f6_pacote_da_172_com_podcast_entra_como_podcast_roxo(app_isolado):
    from cortes_app import pacote_canal
    roxo = config.estilo("podcast_roxo")
    ap_172 = dict(roxo, estilo="podcast")                  # como a 1.7.2 gravava (as cores roxas na aparência)
    pacote_canal.importar(_zip({"canal": {"id": "c172", "nome": "Do PC antigo", "tipo": "podcast",
                                          "selo_serie": {"ligado": False}}, "aparencia": ap_172}))
    ap = config.carregar()["aparencia_canais"]["c172"]
    assert ap["estilo"] == "podcast_roxo" and ap["titulo"]["fundo"]["cor"] == "#7C5CFF"


def test_f6_pacote_da_173_com_podcast_continua_podcast(app_isolado):
    from cortes_app import pacote_canal
    cfg = config.carregar()
    cfg["canais"] = [{"id": "c173", "nome": "Novo", "tipo": "podcast"}]
    cfg["canal_padrao"] = "c173"
    cfg["aparencia_canais"] = {"c173": config.estilo("podcast")}
    config.salvar(cfg)
    conteudo, _ = pacote_canal.exportar("c173")
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        dados = json.loads(z.read("pacote.json"))
    assert dados["estilo_podcast_novo"] is True
    dados["canal"]["id"] = "c173b"
    pacote_canal.importar(_zip({k: v for k, v in dados.items() if k not in ("formato", "versao")}))
    ap = config.carregar()["aparencia_canais"]["c173b"]
    assert ap["estilo"] == "podcast" and "7C5CFF" not in json.dumps(ap)


def test_f1_montar_trilhas_segue_todas_de_uma_vez():
    chamadas = []

    def seguir(tr):
        raise AssertionError("com seguir.lote, não segue uma trilha por vez")

    def lote(trs):
        chamadas.append(len(trs))
        return trs
    seguir.lote = lote
    dets = []
    for k in range(3):
        for j in range(4):
            dets.append({"t": 10.0 * k + 0.13 * j, "x": 0.1 + 0.3 * k, "y": 0.5, "w": 0.1, "h": 0.03, "nota": 0.8})
    out = placas.trilhas(dets, seguir=seguir)
    assert chamadas == [3] and len({p["trilha"] for p in out}) == 3


def test_f1_para_tras_sem_limite_so_perto_do_inicio_ou_da_borda():
    assert placas._perto_do_inicio({"t": 5.0, "x": 0.3, "y": 0.5, "w": 0.1, "h": 0.03}, 0.0, ())
    assert placas._perto_do_inicio({"t": 25.0, "x": 0.3, "y": 0.5, "w": 0.1, "h": 0.03}, 0.0, (20.0,))
    assert placas._perto_do_inicio({"t": 40.0, "x": 0.0, "y": 0.5, "w": 0.1, "h": 0.03}, 0.0, ())
    assert not placas._perto_do_inicio({"t": 40.0, "x": 0.3, "y": 0.5, "w": 0.1, "h": 0.03}, 0.0, (20.0,))
