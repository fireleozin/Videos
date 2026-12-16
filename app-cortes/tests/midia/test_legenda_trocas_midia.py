"""1.6.2 (E1): a frase reescrita na aba "Legenda" sai no vídeo (cortes e edição completa) e o bipe continua."""
from cortes_app import heuristica, pipeline, renderizar as rend

PAL = [[0.4, 0.8, "olha", 0.95], [0.9, 1.3, "que", 0.95], [1.4, 1.9, "dia", 0.95],
       [2.2, 2.8, "caralho", 0.95], [3.0, 3.4, "mano", 0.95], [3.5, 4.0, "bora", 0.95]]
TR = {"duracao": 6.0, "segmentos": [{"ini": 0.4, "fim": 4.0, "texto": " ".join(w[2] for w in PAL)}], "palavras": PAL}


def _espiar(monkeypatch):
    textos = []
    orig = rend.legendas.gerar_ass

    def espiar(pal, *a, **k):
        textos.append([str(w[2]) for w in pal])
        return orig(pal, *a, **k)
    monkeypatch.setattr(rend.legendas, "gerar_ass", espiar)
    return textos


def test_troca_entra_na_legenda_e_o_bipe_fica(app_isolado, video_sintetico, tmp_path, monkeypatch):
    v = video_sintetico("deitado", dur=6.0)
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    textos = _espiar(monkeypatch)
    c = {"id": "C1", "titulo_gancho": "", "modo": "auto", "tirar_pausas": True, "legendas": True,
         "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}],
         "legenda_trocas": [{"id": "t1", "video": "V1", "inicio": 0.4, "fim": 2.0, "texto": "olha que dia lindo"},
                            {"id": "t2", "video": "V1", "inicio": 2.2, "fim": 2.9, "texto": "caralho"}]}
    heuristica._ocultar(c, {"V1": {"id": "V1", "caminho": str(v), "transcricao": TR}}, cfg)
    assert any(x["motivo"] == "palavrao" for x in c["ocultar"])
    saida = tmp_path / "s.mp4"
    rend.renderizar_corte(c, {"V1": str(v)}, {"V1": TR}, cfg, tmp_path / "t", saida, previa=False)
    assert textos[-1] == ["olha", "que", "dia", "lindo", "c*ralho", "mano", "bora"]
    assert c["efeitos_usados"]["ocultos"]                       # o bipe do palavrão continua
    srt = saida.with_suffix(".srt")
    if srt.exists():
        assert "lindo" in srt.read_text(encoding="utf-8")


def test_troca_so_na_longa_nao_entra_na_curta(app_isolado, video_sintetico, tmp_path, monkeypatch):
    v = video_sintetico("deitado", dur=6.0)
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    textos = _espiar(monkeypatch)
    item = {"id": "E1", "titulo": "x", "modo": "auto", "tirar_pausas": False, "legendas": True, "formato": "horizontal",
            "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}],
            "legenda_trocas": [{"id": "t1", "video": "V1", "inicio": 3.5, "fim": 4.1, "texto": "partiu",
                                "versao": "longa"}]}
    rend.renderizar_corte(dict(item), {"V1": str(v)}, {"V1": TR}, cfg, tmp_path / "t1", tmp_path / "l.mp4", previa=True)
    assert "partiu" in textos[-1]
    rend.renderizar_corte(dict(item, _render_curto=True), {"V1": str(v)}, {"V1": TR}, cfg, tmp_path / "t2",
                          tmp_path / "c.mp4", previa=True)
    assert "partiu" not in textos[-1] and "bora" in textos[-1]


def test_palavra_corrigida_nao_sai_mascarada_nem_escondida(app_isolado, video_sintetico, tmp_path, monkeypatch):
    """A palavra que o Whisper ouviu mal ("ruchada", prob baixa) é a que a pessoa mais corrige: o texto novo aparece
    (sem ••• nem "fora da legenda"); o bipe posto à mão toca mesmo sem palavra da transcrição ali."""
    v = video_sintetico("deitado", dur=6.0)
    cfg = pipeline.cfg_do_lote({"canal": "danilo", "opcoes": {}})
    textos = _espiar(monkeypatch)
    c = {"id": "C1", "titulo_gancho": "", "modo": "auto", "tirar_pausas": False, "legendas": True,
         "trechos": [{"video": "V1", "inicio": 0.0, "fim": 5.0}],
         "ocultar": [{"video": "V1", "inicio": 1.4, "fim": 1.9, "motivo": "baixa_confianca", "acao": "mascarar",
                      "texto": "dia"},
                     {"video": "V1", "inicio": 3.0, "fim": 3.4, "motivo": "palavra_duvidosa", "acao": "sem_legenda",
                      "texto": "mano"},
                     {"video": "V1", "inicio": 3.52, "fim": 3.7, "motivo": "palavrao", "acao": "bipar",
                      "texto": "p*rra", "manual": True}],
         "legenda_trocas": [{"id": "t1", "video": "V1", "inicio": 1.4, "fim": 2.0, "texto": "dia"},
                            {"id": "t2", "video": "V1", "inicio": 3.0, "fim": 3.45, "texto": "mano"}]}
    rend.renderizar_corte(c, {"V1": str(v)}, {"V1": TR}, cfg, tmp_path / "t", tmp_path / "s.mp4", previa=True)
    assert "dia" in textos[-1] and "mano" in textos[-1] and "•••" not in textos[-1]
    ocultos = c["efeitos_usados"]["ocultos"]
    assert any(a <= 3.55 and b >= 3.68 for a, b in ocultos), ocultos      # "bora" (meio em 3,75) fica de fora
