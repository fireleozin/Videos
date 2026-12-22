"""1.6.3 (A2) com o render de verdade (vídeo sintético, Edição completa em blocos): a trava é simulada no midia.rodar
(levanta midia.Travou na hora, sem esperar os 120 s) e o teste confere quantos comandos de bloco chegaram a rodar."""
import pytest

from cortes_app import midia, pipeline, renderizar as rend


def _edicao(n: int = 12) -> dict:
    return {"id": "E1", "titulo": "Dia", "titulos": ["Dia"], "formato": "horizontal", "modo": "auto",
            "tirar_pausas": False, "legendas": False, "desfocar": False,
            "trechos": [{"video": "V1", "inicio": k * 1.0, "fim": k * 1.0 + 0.9} for k in range(n)]}


@pytest.fixture
def cena(app_isolado, video_sintetico, transcricao_falsa, tmp_path, monkeypatch):
    v = video_sintetico("deitado", dur=13.0)
    tr = transcricao_falsa(0.2, 12.8, 24, duracao=13.0)
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "modo": "edicao", "opcoes": {}})
    cfg.update(musica_edicao=False, sfx_edicao=False, encoder="libx264")
    rodou = []
    real = midia.rodar

    def espiar(trava):
        def rodar(args, **kw):
            if any("filtro_bloco" in str(a) for a in args):
                rodou.append(list(args))
                if trava(list(args)):
                    raise midia.Travou("Tempo esgotado: ffmpeg ficou 120 s sem avançar (ffmpeg)")
            return real(args, **kw)
        monkeypatch.setattr(midia, "rodar", rodar)
    rend.zerar_travas()
    yield {"v": v, "tr": tr, "cfg": cfg, "rodou": rodou, "espiar": espiar, "tmp": tmp_path}
    rend.zerar_travas()


def test_blocos_que_travam_param_na_segunda_trava(cena, monkeypatch):
    for m in (midia, rend):                 # o CI roda com CORTES_SEM_GPU=1
        monkeypatch.setattr(m, "HWACCEL", ["-hwaccel", "auto"])
    cena["espiar"](lambda a: True)
    with pytest.raises(RuntimeError, match="travou"):
        rend.renderizar_corte(_edicao(), {"V1": str(cena["v"])}, {"V1": cena["tr"]}, dict(cena["cfg"]),
                              cena["tmp"] / "trab", cena["tmp"] / "saida.mp4")
    # bloco 1 na placa + bloco 1 no processador; o bloco 2 nem roda (antes: 120 s + 120 s em todos)
    assert len(cena["rodou"]) == 2
    assert "-hwaccel" in cena["rodou"][0] and "-hwaccel" not in cena["rodou"][1]


def test_modo_seguro_blocos_menores_sem_a_placa(cena):
    cena["espiar"](lambda a: "-hwaccel" in a)            # a placa travaria; o modo seguro nem tenta
    corte = _edicao()
    saida = cena["tmp"] / "seguro.mp4"
    dur = rend.renderizar_corte(corte, {"V1": str(cena["v"])}, {"V1": cena["tr"]},
                                dict(cena["cfg"], render_seguro=True), cena["tmp"] / "trab2", saida)
    assert saida.exists() and dur > 5
    assert len(cena["rodou"]) == 3                       # 12 trechos em blocos de 4
    assert not any("-hwaccel" in a for a in cena["rodou"])
    rel = corte["relatorio_render"]
    assert rel["seguro"] and rel["linha"].startswith("Feito no modo seguro") and rel["decodificacao"] == "processador"
