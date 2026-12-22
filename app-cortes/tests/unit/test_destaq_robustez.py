"""Destaq Cut com dado estragado, muita coisa de uma vez e tarefas ao mesmo tempo (achados do crítico)."""
import os
import threading
import time

import pytest

from cortes_app import config, rostos
from cortes_app.destaq import base as B, efeitos_projeto as EP, janela as J, legenda_projeto as LP, tempo, textos

INFOS = {"V1": {"dur": 20.0, "w": 1920, "h": 1080}}


def corte(**k):
    return {"id": "E1", "manter_tudo": True, "formato": "vertical", "edicoes": [],
            "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 10}], **k}


@pytest.mark.parametrize("enq", [{"planos": [None]}, {"rostos": "abc"}, {"planos": [["x", "rosto"]]}, {"rostos": [[1.0, [[0.5]]]]}])
def test_base_estragada_vale_como_nao_analisada(app_isolado, tmp_path, enq):
    c = corte(base={"V1": {"enquadramento": dict(enq, modo="auto"), "outras_vozes": [None]}})
    r = LP.ass_do_projeto(c, {"V1": [[1.0, 1.4, "oi", 0.9]]}, INFOS, config.carregar(), tmp_path / "a.ass")
    assert r["eventos"] >= 1 and r["exato"] is False


def test_trecho_estragado_fica_de_fora(app_isolado, tmp_path):
    ruins = [{"id": "a", "video": "V1", "inicio": None, "fim": 3}, {"id": "b", "video": "V1", "inicio": "x", "fim": 3}, None,
             {"id": "c", "inicio": 1, "fim": 2}, {"id": "d", "video": ["V1"], "inicio": 1, "fim": 2}]
    c = corte(trechos=[*ruins, {"id": "t1", "video": "V1", "inicio": 0, "fim": 10}])
    assert [(t["id"], t["_oi"]) for t in LP.trechos_validos(c, INFOS)] == [("t1", 5)]
    assert LP.ass_do_projeto(c, {"V1": [[1.0, 1.4, "oi", 0.9]]}, INFOS, config.carregar(), tmp_path / "a.ass")["eventos"] >= 1


def test_palavrao_do_canal_sai_disfarcado_no_texto():
    c = corte(edicoes=[{"id": "x", "tipo": "texto", "video": "V1", "inicio": 1, "fim": 4, "texto": "seu bocoió bobo"}])
    calc = tempo.calcular(c, {}, {"V1": {"dur": 20.0}}, 30)
    cfg = config.carregar()
    cfg["censura"] = {**(cfg.get("censura") or {}), "bocoió": "b*coió"}
    assert "bocoió" not in textos.preparar(c, calc, cfg)[0][0]["texto"] and "bobo" in textos.preparar(c, calc, cfg)[0][0]["texto"]


def test_bipes_demais_nao_pesam():
    """Cada amostra do som só pode olhar as faixas vizinhas: a conta não cresce com o número de bipes."""
    m = EP.MisturaProjeto(1800, None, [])
    m.bipes = [(6.0 * k + 0.5, 6.0 * k + 0.9) for k in range(250)]
    f = m.filtro("[0:a]", 1, "am")
    nivel = maior = 0
    for ch in f[f.index("aevalsrc"):]:
        nivel += (ch == "(") - (ch == ")")
        maior = max(maior, nivel)
    assert f.count("if(lt(t,") >= 80 and maior < 20 and len(m.bipes) == 250


def test_um_detector_de_rosto_por_linha_de_execucao(monkeypatch):
    feitos = []

    class Det:
        def __init__(self):
            self.dono = threading.get_ident()
            feitos.append(self)

        def setInputSize(self, *a):
            pass

        def detect(self, img):
            assert threading.get_ident() == self.dono
            return 0, None
    import numpy as np
    monkeypatch.setattr(rostos, "_yunet", {})
    monkeypatch.setattr(rostos.cv2, "FaceDetectorYN", type("F", (), {"create": staticmethod(lambda *a, **k: Det())}))
    erros = []
    porta = threading.Barrier(3)

    def usar():
        try:
            porta.wait()
            for _ in range(20):
                rostos._detectar(np.zeros((90, 160, 3), "uint8"))
        except Exception as ex:  # noqa: BLE001
            erros.append(ex)
    ths = [threading.Thread(target=usar) for _ in range(3)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    assert not erros and len(feitos) == 3


def test_tarefas_cruzadas_devolvem_os_nucleos(tmp_path):
    a = tmp_path / "v.mp4"
    a.write_bytes(b"x")
    antes = rostos.cv2.getNumThreads()
    um, dois = B._tarefa(a), B._tarefa(a)
    um.__enter__()
    dois.__enter__()
    um.__exit__(None, None, None)
    dois.__exit__(None, None, None)
    assert rostos.cv2.getNumThreads() == antes and not B._ATIVAS


def test_sobra_de_janela_que_morreu_some(tmp_path):
    velha, nova = tmp_path / ".janela_a", tmp_path / ".janela_b"
    velha.mkdir()
    nova.mkdir()
    os.utime(velha, (time.time() - 7200,) * 2)
    J._varrer_sobras(tmp_path)
    assert not velha.exists() and nova.exists()


def test_avisos_da_janela_sao_so_dela(monkeypatch):
    from cortes_app import editor_render
    monkeypatch.setattr(editor_render, "_AVISOS", ["do render"])
    monkeypatch.setattr(J, "_renderizar", lambda *a: [editor_render.avisar("meme fora"), a[-1].append("meme fora")])
    av = []
    J.renderizar_janela({}, {}, {}, {}, 0, 1, None, "x", avisos=av)
    assert av == ["meme fora"] and editor_render._AVISOS == ["do render"]


def test_frase_do_modo_seguro_num_projeto():
    from cortes_app.renderizar import _linha_relatorio
    assert "memes" in _linha_relatorio({"seguro": True, "segundos": 9}) and "sem" not in _linha_relatorio({"seguro": True, "projeto": True})


def test_nenhum_desfoque_a_mao_some(tmp_path):
    """Eram só os 12 primeiros, e o 13º ficava de fora sem aviso: numa placa marcada à mão, ela aparecia."""
    from cortes_app import editor_render as E
    d = [{"id": f"d{k}", "video": "V1", "inicio": k, "fim": k + 1, "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1, "motivo": "placa"} for k in range(300)]
    assert [x["id"] for x in E.normalizar_desfoques(d)] == [f"d{k}" for k in range(300)]
    ar = E.areas_borrar({"desfoques": d, "placas_auto": False}, {}, "V1", "x.mp4", None, 250.0, 252.0)
    assert len(ar) == 2
    juntos = [dict(x, inicio=0, fim=2, x=0.003 * k) for k, x in enumerate(d)]
    t = E.extras_trecho({"desfoques": juntos, "placas_auto": False}, {}, "V1", "x.mp4", None, 0.0, 2.0, "cinema", "horizontal", False, pasta=tmp_path)
    assert t["borrar"] and max(a["x"] + a["w"] for a in t["borrar"]) > 0.99
