"""H1d (1.6.1), rápido (sem FFmpeg): todo comando que decodifica o vídeo de origem leva a conversão HDR -> SDR quando
o vídeo é HDR (e nada muda no vídeo SDR, como a GoPro HERO8). A prova com mídia de verdade fica em
tests/midia/test_hdr_caminhos.py; aqui são os montadores de comando e uma varredura do código (um FFmpeg novo que lê
a imagem do vídeo sem passar pelo filtro faz este teste falhar)."""
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from cortes_app import midia

APP = Path(__file__).resolve().parents[2] / "cortes_app"
ZS = "zscale=tin=arib-std-b67"


@pytest.fixture
def hdr(monkeypatch, tmp_path):
    """Arquivos falsos: 'hdr*.mp4' é HLG 10 bits, o resto é SDR 8 bits. O FFmpeg não roda: os comandos são guardados."""
    monkeypatch.setattr(midia, "tem_zscale", lambda: True)
    # 1.6.3: a medida do pico do HDR (um FFmpeg por arquivo, com cache) fica fora da contagem de comandos daqui; ela
    # tem os testes próprios (tests/unit/test_163_hdr_borda.py e tests/midia/test_hdr_brilho_bt2408.py)
    monkeypatch.setattr(midia, "AUTO_BRILHO_HDR", False)

    def info(c):
        e_hdr = Path(str(c)).name.startswith("hdr")
        return midia.InfoVideo(str(c), 10.0, 1920, 1080, 30.0, True, "arib-std-b67" if e_hdr else "", 10 if e_hdr else 8)
    monkeypatch.setattr(midia, "info", info)
    midia._SDR_ARQ.clear()
    cmds = []

    def rodar(args, *a, **k):
        cmds.append([str(x) for x in args])
        return SimpleNamespace(stdout=b"", stderr=b"", returncode=0)
    monkeypatch.setattr(midia, "rodar", rodar)

    class Parar(Exception):
        pass

    def popen(args, *a, **k):
        cmds.append([str(x) for x in args])
        raise Parar()

    def run(args, *a, **k):
        cmds.append([str(x) for x in args])
        return SimpleNamespace(stdout=b"", stderr=b"", returncode=0)
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(subprocess, "run", run)
    a, b = tmp_path / "hdr celular ç.mp4", tmp_path / "GH010580.MP4"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    yield SimpleNamespace(hdr=str(a), sdr=str(b), cmds=cmds, Parar=Parar, info=info)
    midia._SDR_ARQ.clear()


def _vf(cmd):
    return " ".join(cmd[i + 1] for i, x in enumerate(cmd) if x in ("-vf", "-filter_complex"))


def test_filtro_sdr_e_vf_com_sdr(hdr):
    f = midia.filtro_sdr(hdr.info(hdr.hdr))
    assert f.startswith(ZS) and "tonemap=tonemap=hable:desat=0" in f and "mobius" not in f and "zscale=t=bt709:m=bt709" in f
    assert f.endswith("format=yuv420p,")
    assert midia.filtro_sdr(hdr.info(hdr.sdr)) == ""
    assert midia.vf_com_sdr(hdr.sdr) == [] and midia.vf_com_sdr(hdr.sdr, "scale=480:-2") == ["-vf", "scale=480:-2"]
    vf = midia.vf_com_sdr(hdr.hdr, "scale=480:-2")
    assert vf[0] == "-vf" and vf[1].startswith(ZS) and vf[1].endswith("format=yuv420p,scale=480:-2")
    # sem filtro depois: termina num scale neutro (o JPEG pede yuvj420p)
    assert midia.vf_com_sdr(hdr.hdr)[1].endswith(",scale=iw:ih")
    assert midia.sdr_do_arquivo(Path(hdr.hdr).with_name("nao_existe.mp4")) == ""
    assert midia.TAGS_BT709 == ("-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                "-color_range", "tv")


def test_grafo_do_render_converte_toda_entrada_hdr(hdr):
    """Cortes e edição completa (mesmo grafo, direto ou em blocos), incluindo o quadro de fora do trecho."""
    from cortes_app import renderizar as rend
    for src, deve in ((hdr.hdr, True), (hdr.sdr, False)):
        inf = hdr.info(src)
        t = {"src": src, "a": 2.0, "d": 3.0, "pedacos": [(0, 1.5, True, False, None), (1.5, 3.0, True, False, 5.0)],
             "modo": "cinema", "inf": inf, "cmd_a": "", "cmd_b": "", "y_a": 0, "y_b": 0, "orig_a": 2.0,
             "src_orig": src, "inf_orig": inf}
        ent, filt, _ = rend._grafo([t], 1080, 1920, 30, False, 0)
        assert ent.count("-i") == 2                       # o trecho e o quadro bom de fora dele
        entradas_v = [f for f in filt if re.match(r"\[(\d+|\{ENTRADA_[^}]+\}):v\]", f)]
        assert len(entradas_v) == 2
        for f in entradas_v:
            assert f.split("]", 1)[1].startswith(ZS) == deve, f[:120]


def test_narracao_converte_cada_pedaco(hdr):
    from cortes_app import narracao
    assert ZS in narracao._filtro_imagem(hdr.info(hdr.hdr), 1920, 1080, 1.0, 30)
    assert "zscale" not in narracao._filtro_imagem(hdr.info(hdr.sdr), 1920, 1080, 1.0, 30)
    # o borrão das placas entra DEPOIS da conversão
    f = narracao._filtro_imagem(hdr.info(hdr.hdr), 1920, 1080, 1.0, 30, antes=",gblur=sigma=9")
    assert f.index(ZS) < f.index("gblur")


def test_miniaturas_previa_e_mosaico(hdr):
    from cortes_app import pipeline, referencias
    # 1.6.2: sem momento seguro da capa, a miniatura sai do vídeo PRONTO (nunca do original cru)
    pipeline._thumbnail({"momento_thumbnail": {"video": "V1", "inicio": 1, "fim": 2}, "duracao_final": 2.0},
                        {"V1": hdr.hdr}, Path(hdr.hdr).with_name("t.jpg"), pronto=Path(hdr.hdr))
    pipeline._miniatura(Path(hdr.hdr), Path(hdr.hdr).with_name("m.jpg"), 1.0)
    pipeline.gerar_previa([{"video": "V1", "inicio": 0, "fim": 2}], {"V1": hdr.hdr}, Path(hdr.hdr).with_name("p.mp4"))
    referencias._mosaico(hdr.hdr, 10.0, Path(hdr.hdr).with_name("mo.jpg"))
    assert len(hdr.cmds) == 4
    for c in hdr.cmds:
        assert ZS in _vf(c), c
    hdr.cmds.clear()
    pipeline._thumbnail({"momento_thumbnail": {"video": "V1", "inicio": 1, "fim": 2}, "duracao_final": 2.0},
                        {"V1": hdr.sdr}, Path(hdr.sdr).with_name("t.jpg"), pronto=Path(hdr.sdr))
    pipeline._miniatura(Path(hdr.sdr), Path(hdr.sdr).with_name("m.jpg"), 1.0)
    assert all("zscale" not in _vf(c) for c in hdr.cmds)
    assert "-vf" not in hdr.cmds[0]                          # GoPro: o comando de sempre


def test_leituras_de_analise(hdr, monkeypatch, tmp_path):
    """Rostos (presença e brilho), cenas (B-roll), assinatura da cena do editor e detector de placas."""
    from cortes_app import cenas, config, editor_render, placas, rostos
    monkeypatch.setattr(config, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(midia, "versao_ffmpeg", lambda: 6)
    for chamar in (lambda: rostos.luma(hdr.hdr, 0.0, 2.0),
                   lambda: rostos.presenca(hdr.hdr),
                   lambda: cenas._ler_quadros(hdr.hdr, True, 10.0),
                   lambda: list(rostos._quadros(hdr.hdr, 0.0, 1.0, 2.0, 320, 180, midia.filtro_sdr(hdr.info(hdr.hdr)))),
                   lambda: placas._ler(hdr.hdr, 0.0, 1.0, 2.0, hdr.info(hdr.hdr), lambda img: [])):
        with pytest.raises(hdr.Parar):
            chamar()
    editor_render._ASSINATURAS.clear()
    editor_render._assinatura(hdr.hdr, 1.0)
    assert len(hdr.cmds) == 6
    for c in hdr.cmds:
        assert ZS in _vf(c), c
    # amostrar (enquadramento): o filtro vem do inf do trecho
    hdr.cmds.clear()
    with pytest.raises(hdr.Parar):
        rostos.amostrar(hdr.hdr, 0.0, 1.0, hdr.info(hdr.hdr))
    assert ZS in _vf(hdr.cmds[0])


def test_capturas_das_telas(hdr, monkeypatch):
    """Miniatura do vídeo do lote, do download, da lista de vídeos e o quadro grande do editor."""
    txt = {n: (APP / n).read_text(encoding="utf-8") for n in ("servidor.py", "videos_api.py", "editor_api.py",
                                                              "pacote_canal.py", "memes.py", "efeitos_prontos.py")}
    assert txt["servidor.py"].count("midia.vf_com_sdr(") >= 2
    assert "midia.vf_com_sdr(p, " in txt["videos_api.py"]
    assert "midia.filtro_sdr(inf)}scale=" in txt["editor_api.py"]
    assert "midia.vf_com_sdr(v[\"caminho\"]" in txt["pacote_canal.py"]
    assert "midia.sdr_do_arquivo(entrada)" in txt["memes.py"] and "midia.vf_com_sdr(entrada" in txt["memes.py"]
    assert "midia.sdr_do_arquivo(caminho)" in txt["efeitos_prontos.py"]


# Chamadas do FFmpeg que leem a IMAGEM e não precisam da conversão (com o motivo). Qualquer outra tem que passar
# por filtro_sdr / sdr_do_arquivo / vf_com_sdr.
LIBERADAS = {
    ("animacoes.py", '"-f", "lavfi"'): "imagem gerada pelo próprio FFmpeg (lavfi)",
    ("servidor.py", '"-f", "lavfi"'): "prévia da legenda sobre fundo gerado (lavfi)",
    ("critico.py", "blackdetect"): "lê o vídeo PRONTO (já SDR BT.709)",
    ("critico.py", "tile=4x2"): "lê o vídeo PRONTO (já SDR BT.709)",
    ("editor_render.py", "base_args"): "velocidade/replay sobre o vídeo PRONTO (já SDR BT.709)",
    ("editor_render.py", "+ ent"): "velocidade, câmera lenta e replay em blocos, sobre o vídeo PRONTO (já SDR BT.709)",
    ("editor_render.py", '"-pix_fmt", "gray", "-s"'): "1.7.3: grava a máscara do desfoque (cinza, feita no Python)",
    ("renderizar.py", "res_bloco"): "blocos montados pelo _grafo (a conversão está no _grafo)",
    ("renderizar.py", "args = ([midia.FFMPEG"): "montagem final: entradas do _grafo (a conversão está nele)",
    ("rostos.py", '"-v", nivel'): "_quadros: quem chama passa o filtro em pre= (amostrar e placas)",
    ("referencias.py", "select='gt(scene"): "conta cortes por minuto de vídeo de referência (diferença, não cor)",
    ("pipeline.py", '"-y"] + entradas'): "gerar_previa: o filtro está no grafo, linhas acima",
    ("narracao.py", '"narr.txt"'): "só o áudio da narração (o arquivo gravado não tem imagem)",
}


def test_nenhum_ffmpeg_le_a_imagem_sem_a_conversao():
    faltando = []
    for p in sorted(APP.glob("*.py")):
        linhas = p.read_text(encoding="utf-8").splitlines()
        for i, ln in enumerate(linhas):
            if "midia.FFMPEG" not in ln:
                continue
            bloco = "\n".join(linhas[max(i - 4, 0):i + 7])
            so_audio = '"-vn"' in bloco or '"-c", "copy"' in bloco or '"-c:v", "copy"' in bloco
            imagem = any(x in bloco for x in ('"-vf"', "filter_complex", "frames:v", "rawvideo", "args_filtro_arquivo",
                                              "vf_com_sdr"))
            if not imagem or so_audio or "sdr" in bloco.lower():
                continue
            if any(arq == p.name and trecho in bloco for arq, trecho in LIBERADAS):
                continue
            faltando.append(f"{p.name}:{i + 1}: {ln.strip()[:100]}")
    assert not faltando, "FFmpeg lendo a imagem sem a conversão HDR -> SDR (midia.filtro_sdr):\n" + "\n".join(faltando)
