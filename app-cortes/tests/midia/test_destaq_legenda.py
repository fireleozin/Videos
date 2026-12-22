"""Destaq Cut: o .ass que a tela mostra na hora (destaq/legenda_projeto.py) é o MESMO do vídeo final, byte a byte."""
import copy
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import ensaio_seco as seco  # noqa: E402
from cortes_app import config, editor_render, legendas, midia, renderizar
from cortes_app.destaq import legenda_projeto as LP

MOD = (config, midia, renderizar, editor_render)


@pytest.fixture
def videos(app_isolado, tmp_path):
    pasta = tmp_path / "vídeos de ação"
    pasta.mkdir()
    return {"V1": seco.clipe(pasta / "GH01 é.mp4"), "V2": seco.clipe(pasta / "em pé.mp4", em_pe=True)}


def _texto(ident, a, b, v="V1", **k):
    return {"id": ident, "tipo": "texto", "video": v, "inicio": a, "fim": b, "texto": "R$ 300 no bolso", "estilo": "dinheiro",
            "pos": {"modo": "alta"}, "tamanho": 100, "cor": None, "animacao": "pop", "ligado": True, **k}


def _projeto(**k):
    return {"id": "E1", "edicao": True, "manter_tudo": True, "titulos": ["a"], "titulo": "a", "formato": "horizontal",
            "tirar_pausas": False, "trechos": [{"id": "t1", "video": "V1", "inicio": 0, "fim": 20}], "edicoes": [], "riscos": [], **k}


def _cheio(v, formato, **k):
    """Projeto com tudo o que mexe na legenda de uma vez."""
    return _projeto(
        formato=formato,
        trechos=[{"id": "t1", "video": v, "inicio": 0.017, "fim": 5.4}, {"id": "t9", "video": v, "inicio": 1.0, "fim": 3.0},
                 {"id": "t2", "video": v, "inicio": 8.7, "fim": 14.03}],
        riscos=[{"id": "r1", "video": v, "inicio": 3.0, "fim": 3.45, "texto": "caraca", "ligado": True}],
        edicoes=[_texto("i1", 1.2, 4.6, v), _texto("i2", 9.0, 11.0, v, texto="olha isso aqui", estilo="tarja",
                                                    pos={"modo": "livre", "x_pct": 50, "y_pct": 68 if formato == "vertical" else 90}),
                 _texto("i3", 1.1, 2.9, v, trecho="t9", estilo="contorno", pos={"modo": "baixa"}, animacao="aparecer"),
                 {"id": "i4", "tipo": "congelar", "video": v, "inicio": 2.2, "fim": 3.2, "acrescenta": True},
                 {"id": "i5", "tipo": "velocidade", "video": v, "inicio": 11, "fim": 13, "velocidade": 2, "rampa": True}],
        legenda_trocas=[{"de": "mano", "para": "véi", "todas": True}, {"video": v, "inicio": 9.0, "fim": 9.4, "texto": "andei"}],
        legenda_esconder=[{"video": v, "inicio": 10.6, "fim": 11.2, "ligado": True}],
        aparencia={"legenda": {"cor_dinheiro": "#22DD66", "prefixo_dinheiro": True, "tamanho_pct": 110, "caixa_alta": True}}, **k)


BASE = {"V1": {"enquadramento": {
    "formato": "vertical", "planos": [[0.0, "rosto"], [9.6, "cinema"], [11.0, "rosto"]],
    "rostos": [[round(k * 0.2, 1), [[0.5, 0.62 if k > 55 else 0.35, 0.16]]] for k in range(100) if not 48 <= k < 55]}}}

PROJETOS = {
    "limpo_16x9": (_projeto(), {}),
    "limpo_em_pe": (_projeto(formato="vertical", trechos=[{"id": "t1", "video": "V2", "inicio": 0, "fim": 20}]), {}),
    "limpo_cinema": (_projeto(formato="vertical", modo="cinema"), {}),
    "cheio_16x9": (_cheio("V1", "horizontal"), {}),
    "cheio_em_pe": (_cheio("V2", "vertical"), {}),
    "cheio_cinema": (_cheio("V1", "vertical", modo="cinema"), {}),
    "base_gravada": (_cheio("V1", "vertical", base=BASE), {}),
    "sem_legenda": (_projeto(aparencia={"legenda": {"ligada": False}}, edicoes=[_texto("i1", 1, 3)]), {}),
    "opcoes_do_canal": (_projeto(), {"hora_algarismo": True, "censura": {"mano": "m*no"}, "fps_saida": "60"}),
}


def _comparar(nome, corte, extra, videos, tmp_path, pal=None):
    pal = pal or seco.PALAVRAS
    usa = {v: videos[v] for v in sorted({t["video"] for t in corte["trechos"]})}
    res = seco.ensaio(MOD, corte, usa, pal, tmp_path, extra)
    cfg = config.carregar()
    cfg.update({"canal": "x", "canal_atual": "x", "bipe_palavrao": True, "desfocar_placas": False}, **extra)
    infos = {v: (lambda i: {"dur": i.duracao, "fps": i.fps, "w": i.largura, "h": i.altura})(midia.info(str(p))) for v, p in usa.items()}
    com_emenda = dict(corte, riscos=res["_corte"]["riscos"])
    antes = copy.deepcopy(com_emenda)
    destino = tmp_path / "ao vivo é.ass"
    r = LP.ass_do_projeto(com_emenda, {v: pal for v in usa}, infos, cfg, destino, int(extra.get("fps_saida", 30)))
    assert com_emenda == antes, "ass_do_projeto não pode mexer no projeto"
    do_render = (tmp_path / "trab" / "legendas.ass").read_bytes()
    assert destino.read_bytes() == do_render, nome
    assert r["exato"] and r["ass"] == str(destino) and r["eventos"] == do_render.count(b"Dialogue:")
    return do_render.decode("utf-8"), r, res


@pytest.mark.parametrize("nome", PROJETOS)
def test_igual_ao_do_render(nome, videos, tmp_path):
    corte, extra = PROJETOS[nome]
    ass, r, _ = _comparar(nome, corte, extra, videos, tmp_path)
    if nome.startswith("cheio") or nome == "base_gravada":
        assert "#" not in ass and "66DD22" in ass                   # verde escolhido (o .ass guarda azul, verde, vermelho)
        assert "caraca" not in ass.lower() and "VÉI" in ass and "MANO" not in ass
        assert "R$ 300" in ass and "ANDEI" in ass and "NO TOTAL" not in ass
        assert {t["id"] for t in r["textos"]} == {"i1", "i2", "i3"}
    if nome == "sem_legenda":
        assert r["eventos"] == 1


def test_palavrao_sai_igual_e_disfarcado(videos, tmp_path):
    pal = copy.deepcopy(seco.PALAVRAS)
    pal[5][2] = pal[10][2] = "caralho"
    ass, _, res = _comparar("palavrao", _projeto(edicoes=[_texto("i1", 1, 3, texto="que porra")]), {}, videos, tmp_path, pal)
    assert "caralho" not in ass.lower() and "PORRA" not in ass and res["efeitos"]["ocultos"]


def test_cor_por_voz_gravada(videos, tmp_path):
    ap = {"memes": {"cor_por_voz": True}}
    corte = _projeto(formato="vertical", modo="cinema", aparencia=ap, base={"V1": {"outras_vozes": [[9.0, 14.0]]}})
    ass, _, _ = _comparar("vozes", corte, {}, videos, tmp_path)
    assert legendas.COR_OUTRA_VOZ in ass


def test_sem_analise_da_imagem_avisa(app_isolado, tmp_path):
    corte = _projeto(formato="vertical")
    r = LP.ass_do_projeto(corte, {"V1": seco.PALAVRAS}, {"V1": {"dur": 20.0, "fps": 30, "w": 1920, "h": 1080}}, config.carregar(),
                          tmp_path / "a.ass")
    assert r["exato"] is False and r["eventos"] > 5


def test_texto_cortado_avisa_no_relatorio(videos, tmp_path):
    corte = _projeto(trechos=[{"id": "t1", "video": "V1", "inicio": 0, "fim": 5}, {"id": "t2", "video": "V1", "inicio": 9, "fim": 14}],
                     edicoes=[_texto("i1", 6, 8), _texto("i2", 10, 12)])
    ass, r, res = _comparar("cortado", corte, {}, videos, tmp_path)
    assert [t["id"] for t in r["textos"]] == ["i2"] and "foi cortado" in r["avisos"][0]
    assert any("foi cortado" in a for a in res["_corte"]["relatorio_render"]["avisos"])


def test_dia_inteiro_em_menos_de_um_segundo(app_isolado, tmp_path):
    falas, infos, trechos = dia_inteiro()
    cfg = dict(config.carregar(), canal="x", canal_atual="x", bipe_palavrao=True)
    for formato in ("horizontal", "vertical"):
        corte = _projeto(formato=formato, modo="cinema", trechos=trechos,
                         edicoes=[_texto(f"i{k}", 5 + 20 * k, 8 + 20 * k, f"V{1 + k % 21}") for k in range(5)])
        segundos = [LP.ass_do_projeto(corte, falas, infos, cfg, tmp_path / "a.ass")["segundos"] for _ in range(3)]
        print(formato, segundos)
        assert min(segundos) < 1.5            # folga para a máquina de teste carregada; a meta é 1 s


def dia_inteiro():
    """35 min em 21 vídeos, ~2.820 palavras com números, palavrão e pausas."""
    frase = ("hoje eu rodei duzentos quilômetros e ganhei trezentos reais mano caraca que dia foi esse né. "
             "saí de casa às onze e meia e fiz três corridas, o passageiro era gente boa demais. "
             "que merda de trânsito, mas deu cento e vinte conto no final").split()
    falas, infos, trechos = {}, {}, []
    for v in range(21):
        t, ws = 0.8, []
        for k in range(135):
            p = frase[(k * 7 // 7 + v * 3) % len(frase)]
            ws.append([round(t, 2), round(t + 0.38, 2), p if k % 9 else p.capitalize(), 0.9])
            t += 0.4 if (k + v) % 11 else 3.9
        falas[f"V{v + 1}"], infos[f"V{v + 1}"] = ws, {"dur": 100.0, "fps": 30, "w": 1920, "h": 1080}
        trechos.append({"id": f"t{v + 1}", "video": f"V{v + 1}", "inicio": 0, "fim": 100.0})
    return falas, infos, trechos


@pytest.mark.parametrize("quadro", [(1080, 1920), (1920, 1080)])
def test_o_desenho_cabe_na_caixa(quadro, app_isolado, tmp_path):
    """O libass desenha dentro da caixa que a tela usa nas alças (até 3 px de sobra) e ela não é maior que o preciso."""
    W, H = quadro
    itens = [("contorno", "Olha isso aqui, presta atenção"), ("dinheiro", "R$ 1.500 no bolso"), ("tarja", "segunda, 7h da manhã")]
    for estilo, texto in itens:
        corte = _projeto(formato="vertical" if H > W else "horizontal", modo="cinema", legendas=False,
                         edicoes=[_texto("i1", 0, 3, texto=texto, estilo=estilo, cor="#FFFFFF", animacao="nenhuma",
                                         pos={"modo": "livre", "x_pct": 45, "y_pct": 40})])
        r = LP.ass_do_projeto(corte, {}, {"V1": {"dur": 20.0, "w": 1920, "h": 1080}}, config.carregar(), tmp_path / "a.ass")
        cru = subprocess.run([midia.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"color=0x3060C0:s={W}x{H}:r=1:d=2", "-vf",
                              f"ass=a.ass:fontsdir='{config.FONTES}'", "-frames:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                             capture_output=True, check=True, cwd=tmp_path).stdout
        q = np.frombuffer(cru, np.uint8).reshape(H, W).astype(int)
        ys, xs = np.nonzero(abs(q - q[0, 0]) > 25)
        c = r["textos"][0]
        x0, x1 = ((c["x_pct"] + s * c["larg_pct"] / 2) * W / 100 for s in (-1, 1))
        y0, y1 = ((c["y_pct"] + s * c["alt_pct"] / 2) * H / 100 for s in (-1, 1))
        assert xs.min() >= x0 - 3 and xs.max() <= x1 + 3 and ys.min() >= y0 - 3 and ys.max() <= y1 + 3, (estilo, quadro)
        assert xs.max() - xs.min() >= 0.93 * (x1 - x0) and ys.max() - ys.min() >= 0.6 * (y1 - y0), (estilo, quadro)
