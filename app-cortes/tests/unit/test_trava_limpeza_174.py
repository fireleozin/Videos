"""1.7.4: trava pedida de novo por quem já está com ela não espera 15 s; "originais apagados" só quando apagou."""
import json
import threading
import time

from cortes_app import config, limpeza, pipeline


def test_trava_de_dentro_nao_espera(tmp_path):
    arq = tmp_path / "Meus Vídeos" / "lote.json"
    t = time.time()
    with config.trava(arq) as fora:
        with config.trava(arq) as dentro:
            assert dentro.minha
        assert fora.arq.exists()                 # a de dentro não solta a trava da de fora
        with config.trava(tmp_path / "outro.json") as outra:
            assert outra.minha
    assert time.time() - t < 2 and not fora.arq.exists()


def test_trava_ainda_segura_outra_linha_de_execucao(tmp_path):
    arq, ordem = tmp_path / "lote.json", []

    def outro():
        with config.trava(arq):
            ordem.append("outro")
    with config.trava(arq):
        with config.trava(arq):
            t = threading.Thread(target=outro)
            t.start()
            time.sleep(0.2)
        ordem.append("fora")
        time.sleep(0.1)
    t.join(5)
    assert ordem == ["fora", "outro"]


def test_trava_que_estourou_o_tempo_nao_vira_dona(tmp_path):
    arq = tmp_path / "lote.json"
    presa = config.trava(arq)
    presa.arq.write_text("de outro processo")
    with config.trava(arq, espera=0.1) as sem:
        assert not sem.minha
        t = time.time()
        with config.trava(arq, espera=0.1) as dentro:
            assert not dentro.minha
        assert time.time() - t < 2
    assert presa.arq.read_text() == "de outro processo"


def test_erro_no_meio_solta_a_trava(tmp_path):
    arq = tmp_path / "lote.json"
    try:
        with config.trava(arq):
            with config.trava(arq):
                raise ValueError("falhou")
    except ValueError:
        pass
    with config.trava(arq, espera=0.5) as depois:
        assert depois.minha


def _lote_vencido(nome, com_original):
    lote = f"2026-01-01_{nome}"
    pasta = config.LOTES / lote
    (pasta / "previas").mkdir(parents=True)
    (pasta / "previas" / "c1.mp4").write_bytes(b"x" * 5000)
    video = config.DADOS / "uploads" / nome / "a.mp4"
    if com_original:
        video.parent.mkdir(parents=True)
        video.write_bytes(b"x" * 9000)
    else:                                       # original numa pasta da própria pessoa: o app nunca apaga
        video = config.BASE.parent / "nao_existe" / "a.mp4"
    for arq, dados in (("lote.json", {"id": lote, "nome": nome, "arquivos": [str(video)], "videos": []}),
                       ("status.json", {"etapa": "pronto", "progresso": 1, "atualizado": time.time() - 400 * 86400})):
        (pasta / arq).write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return lote


def test_so_previa_apagada_nao_marca_originais(tmp_path):
    com, sem = _lote_vencido("com", True), _lote_vencido("sem", False)
    limpeza.executar(cfg=dict(config.PADRAO, limpeza_dias=7))
    assert pipeline.ler(com, "lote.json", {}).get("originais_apagados") is True
    assert not pipeline.ler(sem, "lote.json", {}).get("originais_apagados")
    assert not (config.LOTES / sem / "previas").exists()
