"""Destaq Cut: onde cada efeito do projeto cai, o que vira aviso, e o som do projeto (sem FFmpeg)."""
import wave

import numpy as np
import pytest

from cortes_app import editor_render as er
from cortes_app import efeitos, musica_yt
from cortes_app.destaq import efeitos_projeto as ep
from cortes_app.destaq import tempo as T

DOIS = [{"id": "t1", "video": "V1", "inicio": 0, "fim": 5}, {"id": "t9", "video": "V1", "inicio": 3, "fim": 5},
        {"id": "t2", "video": "V1", "inicio": 9, "fim": 14}]


def e(tipo, a, b, **k):
    return {"id": k.pop("id", "i1"), "tipo": tipo, "video": "V1", "inicio": a, "fim": b, "ligado": True, **k}


def preparar(edicoes, trechos=None, fps=30, **k):
    corte = {"trechos": trechos or [{"id": "t1", "video": "V1", "inicio": 0, "fim": 20}], "edicoes": edicoes, **k}
    base = dict(corte, trechos=[dict(t, _oi=j) for j, t in enumerate(corte["trechos"])])
    infos = {"V1": {"dur": 20.0}, "V2": {"dur": 20.0}}
    er.novo_render()
    calc = T.calcular(base, {}, infos, fps)
    corte["_passadas"] = calc["passadas"]
    ep.preparar(corte, calc, base, {}, infos)
    return corte, [(x["tipo"], x["q0"], x["q1"]) for x in corte["_proj"]["efeitos"]], er.avisos()


def test_zoom_que_fica_nao_tem_limite():
    _, efs, av = preparar([e("zoom", 1, 19, fica=True)])
    assert efs == [("zoom", 30, 570)] and not av


@pytest.mark.parametrize("tipo,teto", [("zoom", 4), ("tremor", 3), ("raiva", 4), ("congelar", 5)])
def test_passou_do_limite_avisa(tipo, teto):
    _, efs, av = preparar([e(tipo, 1, 19)])
    assert efs == [(tipo, 30, 30 + teto * 30)]
    assert len(av) == 1 and "0:01" in av[0] and f"{teto} s" in av[0]


def test_muitos_efeitos_nenhum_some_calado(monkeypatch):
    muitos = [e("zoom", k * 0.2, k * 0.2 + 0.1) for k in range(99)]
    _, efs, av = preparar(muitos)
    assert len(efs) == 99 and not av                      # o teto de 40 do editor antigo não vale aqui
    monkeypatch.setattr(ep, "MAX_EFEITOS", 50)
    _, efs, av = preparar(muitos)
    assert len(efs) == 50 and "49" in av[0]


def test_pedaco_copiado():
    assert preparar([e("tremor", 3.5, 4.5)], DOIS)[1] == [("tremor", 105, 135)]                 # sem trecho: a primeira vez
    corte, efs, _ = preparar([e("tremor", 3.5, 4.5, trecho="t9")], DOIS)
    assert efs == [("tremor", 165, 195)]
    # os outros módulos (texto, efeito pronto) usam _janela e recebem o mesmo lugar
    info = [{"proj": corte["_proj"]}]
    assert er._janela(info, e("pronto", 3.5, 4.5, trecho="t9"), 12) == (5.5, 6.5)
    assert er._janela(info, e("pronto", 6, 8), 12) is None


@pytest.mark.parametrize("item", [e("zoom", 6, 8), e("raiva", 6, 8), e("velocidade", 6, 8, velocidade=2), e("continua", 7, 10),
                                  e("zoom", 1, 2, trecho="-"), e("transicao", 9, 9, trecho="-"), e("replay", 6, 8)])
def test_pedaco_cortado_some_com_aviso(item):
    _, efs, av = preparar([item], DOIS)
    assert efs == [] and len(av) == 1 and "cortado" in av[0]


def test_efeito_por_cima_de_palavra_riscada_e_de_imagem_parada():
    riscos = [{"id": "r1", "video": "V1", "inicio": 2.0, "fim": 3.0, "ligado": True}]
    _, efs, _ = preparar([e("zoom", 1, 4, fica=True)], riscos=riscos)
    assert efs == [("zoom", 30, 90)]
    _, efs, _ = preparar([e("zoom", 1, 4, fica=True), e("congelar", 2, 3, acrescenta=True, id="i2")])
    assert efs == [("zoom", 30, 150)]                     # atravessa a imagem parada


@pytest.mark.parametrize("fps", [30, 60])
def test_continua_acha_a_imagem_parada_dela(fps):
    eds = [e("congelar", 2, 5, acrescenta=True, id="a"), e("continua", 20, 23, id="b"), e("continua", 10, 13, id="c")]
    corte, efs, av = preparar(eds, fps=fps)
    assert not av
    onde = {x["id"]: (x["q0"] / fps, x["q1"] / fps) for x in corte["_proj"]["efeitos"]}
    assert onde == {"b": (26.0, 29.0), "c": (13.0, 16.0)}
    # duas imagens paradas no mesmo instante e com a mesma duração não se confundem
    corte, _, _ = preparar([e("congelar", 20, 23, acrescenta=True, id="a"), e("continua", 20, 23, id="b")], fps=fps)
    q0 = corte["_proj"]["efeitos"][0]["q0"] / fps
    assert q0 in (20.0, 23.0)


def test_transicao_pelo_id():
    def quadros(**k):
        return [q for _, q, _ in preparar([e("transicao", 9, 9, **k)], DOIS)[1]]
    assert quadros(trecho="t2") == quadros(trecho=2) == quadros() == [210]
    assert quadros(trecho="t9") == [150]
    _, efs, av = preparar([e("transicao", 0, 0, trecho="t1")], DOIS)
    assert efs == [] and "Transição" in av[0]


def test_velocidade_fora_da_faixa_avisa():
    av = preparar([e("velocidade", 1, 5, velocidade=40), e("replay", 6, 15, velocidade=0.7)])[2]
    assert any("0,25x a 16x" in a for a in av) and any("últimos 6 s" in a for a in av)


def test_item_de_outro_modulo_ou_estragado():
    _, efs, av = preparar([e("texto", 1, 2), e("midia", 1, 2, linha=3.0, papel="narracao"), None, "x", {"tipo": "zoom"},
                           e("zoom", 1, 2, ligado=False)])
    assert efs == [] and len(av) == 1 and "Zoom" in av[0]


def test_fora_do_projeto_nada_muda():
    m = ep.mistura({}, 10.0, None)
    assert type(m) is efeitos.Mistura and m.vazia()
    assert [x["tipo"] for x in er._edicoes_do_render({"edicoes": [e("zoom", 1, 9), e("raiva", 1, 2)]})] == ["zoom"]


# ---------------------------------------------------------------- som
def test_volumes_viram_envelope(tmp_path):
    vol = [{"id": "v1", "video": "V1", "inicio": 3.0, "fim": 4.0, "ganho_db": -60},
           {"id": "v2", "video": "V1", "inicio": 9.0, "fim": 10.0, "ganho_db": 6}]
    corte, _, _ = preparar([], DOIS, volumes=vol)
    arq = ep.envelope_volumes(corte, tmp_path / "é v.wav")
    with wave.open(arq) as w:
        g = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32767 * 4
    assert g[3000:4000].max() == 0 and g[5000:6000].max() == 0        # nas duas cópias do pedaço
    assert g[7000:8000] == pytest.approx(10 ** 0.3, abs=2e-3)
    assert g[2900] == pytest.approx(1, abs=1e-3) and g[4500] == pytest.approx(1, abs=1e-3)
    assert np.abs(np.diff(g)).max() < 0.08                            # rampa: sem estalo
    assert ep.envelope_volumes(preparar([], volumes=[])[0], tmp_path / "x.wav") is None


def test_volume_so_mexe_na_voz(tmp_path):
    """O bipe entra na mistura depois do volume."""
    corte, _, _ = preparar([e("raiva", 1, 2)], volumes=[{"id": "v1", "video": "V1", "inicio": 3, "fim": 4, "ganho_db": -60}])
    m = ep.mistura(corte, 20.0, tmp_path)
    m.bipes = [(3.2, 3.6)]
    f = m.filtro("[voz]", 5, "s")
    assert m.entradas().count("-i") == 2 and "[5:a]" in f and "[6:a]" in f
    assert f.index("amultiply") < f.index("[bipe]") and f.startswith("[voz]")


def test_sons_proprios(tmp_path):
    corte, _, _ = preparar([e("raiva", 1, 2), e("raiva", 5, 6), e("continua", 20, 23)])
    sons = ep.sons(corte, tmp_path)
    assert [(t, d) for _, t, d, _ in sons] == [(1.0, 1.1), (5.0, 1.1), (20.0, 3.0)]
    for arq, _, d, _ in sons:
        with wave.open(arq) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
        assert 0.8 < np.abs(x).max() < 0.95 and np.abs(x[-5:]).max() < 0.02
        assert np.abs(x[:4800]).max() > 0.3                            # o golpe é no começo, junto com a imagem


# ---------------------------------------------------------------- músicas (a parte de efeitos.py é de outra equipe)
class Imitacao(efeitos.Mistura):
    """Como o contrato diz que o Mistura vai ficar (seção 10)."""
    recebeu = None

    def __init__(self, total, itens=(), musicas=()):
        super().__init__(total)
        Imitacao.recebeu = list(musicas)


@pytest.fixture
def com_musica(monkeypatch, tmp_path):
    arq = tmp_path / "música.mp3"
    arq.write_bytes(b"x")
    monkeypatch.setattr(musica_yt, "faixa", lambda f: {"arquivo": str(arq)} if f == "yt_ab12" else None)
    monkeypatch.setattr(efeitos, "loudness", lambda a, *k: -10.0)
    video = tmp_path / "v.mp4"
    video.write_bytes(b"antes")

    def misturar(entrada, saida, mist, fade_fim=None):
        open(saida, "wb").write(b"depois")
        return True
    from cortes_app import midia
    monkeypatch.setattr(midia, "misturar_audio", misturar)
    return video, str(arq)


def musica(**k):
    return {"id": "m1", "faixa": "yt_ab12", "nome": "Som", "video": "V1", "inicio": 4.0, "fim": 12.0, "comeco": 12.5,
            "volume": "medio", "ajuste": 0, "ligado": True, **k}


def test_musicas_vao_no_tempo_final(com_musica, monkeypatch):
    video, arq = com_musica
    monkeypatch.setattr(efeitos, "Mistura", Imitacao)
    corte, _, _ = preparar([e("velocidade", 0, 2, velocidade=2)], musicas=[musica()])
    corte["_pecas_tempo"] = er.pecas_do_projeto(corte, 30)
    assert ep.musicas_depois(video, corte, 19.0, None) == "música.mp3" and video.read_bytes() == b"depois"
    assert Imitacao.recebeu == [(arq, -22.0, 3.0, 11.0, 12.5)]
    # o vídeo inteiro, e a que termina em outro vídeo
    corte, _, _ = preparar([], [dict(DOIS[0]), {"id": "t2", "video": "V2", "inicio": 2, "fim": 8}], musicas=[
        {k: v for k, v in musica(inteiro=True).items() if k not in ("video", "inicio", "fim")}, musica(video_fim="V2", fim=6.0)])
    ep.musicas_depois(video, corte, 11.0, None)
    assert [m[2:4] for m in Imitacao.recebeu] == [(0.0, 11.0), (4.0, 9.0)]


def test_musica_sem_suporte_ou_sem_arquivo_avisa(com_musica, monkeypatch):
    class Antiga(efeitos.Mistura):
        def __init__(self, total):
            self.total = total
    video, _ = com_musica
    monkeypatch.setattr(efeitos, "Mistura", Antiga)
    corte, _, _ = preparar([], DOIS, musicas=[musica()])
    assert ep.musicas_depois(video, corte, 12.0, None) is None and video.read_bytes() == b"antes"
    assert any("ainda não entra" in a for a in er.avisos())
    corte, _, _ = preparar([], DOIS, musicas=[musica(faixa="yt_sumiu"), musica(inicio=6, fim=8)])
    assert ep.musicas_depois(video, corte, 12.0, None) is None
    assert any("não está neste PC" in a for a in er.avisos()) and any("cortado" in a for a in er.avisos())


# ---------------------------------------------------------------- blocos
def test_blocos_andam_para_a_frente_e_cobrem_tudo():
    ps = [(k * 10, k * 10 + 10, 1.0, 10, "normal") for k in range(23)]
    assert er._blocos(ps) == [(0, 10), (10, 20), (20, 23)]
    com_replay = ps[:3] + [(20, 30, 0.7, 14, "replay")] + ps[3:5]
    assert er._blocos(com_replay) == [(0, 3), (3, 6)]
    assert er._blocos(ps[:4]) == [(0, 4)]
