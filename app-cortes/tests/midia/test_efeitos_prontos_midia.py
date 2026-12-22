"""1.5.0 com FFmpeg: conferência de segurança em mídia sintética (MP4, WebM, MP3, WAV, OGG, PNG, JPG), arquivo com
dados grudados, executável disfarçado, pack .zip malicioso (caminho ../, link simbólico, .exe como .mp4), pack de
pasta, download pela rede FALSA (host, redirecionamento, tipo, sha256 fixado), Windows Defender simulado, render
de um corte com efeitos prontos + animações + logo, e a animação com transparência para o editor."""
import io
import json
import os
import subprocess
import zipfile
from pathlib import Path

import pytest

from conftest import FFMPEG, ffprobe_json
from cortes_app import animacoes, config, efeitos_prontos as ep, extras_corte, pipeline, renderizar as rend
from cortes_app import seguranca_midia as seg

pytestmark = pytest.mark.midia
SEM_AV = {"antivirus": False}


def gera(pasta: Path, nome: str, args: list) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    p = pasta / nome
    subprocess.run([FFMPEG, "-v", "error", "-y"] + args + [str(p)], check=True, timeout=120)
    return p


@pytest.fixture
def midias(tmp_path):
    d = tmp_path / "midias"
    return {
        "mp4": gera(d, "fumaca.mp4", ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=2", "-c:v", "libx264",
                                      "-preset", "ultrafast", "-pix_fmt", "yuv420p"]),
        "webm": gera(d, "brilho.webm", ["-f", "lavfi", "-i", "testsrc2=s=160x90:r=15:d=1", "-c:v", "libvpx",
                                        "-b:v", "200k"]),
        "mp3": gera(d, "whoosh.mp3", ["-f", "lavfi", "-i", "sine=f=880:d=1.2", "-c:a", "libmp3lame", "-b:a", "128k"]),
        "wav": gera(d, "pop.wav", ["-f", "lavfi", "-i", "sine=f=440:d=0.6"]),
        "ogg": gera(d, "ding.ogg", ["-f", "lavfi", "-i", "sine=f=660:d=0.8", "-c:a", "libvorbis"]),
        "png": gera(d, "seta.png", ["-f", "lavfi", "-i", "color=c=red@0.5:s=120x120,format=rgba", "-frames:v", "1"]),
        "jpg": gera(d, "foto.jpg", ["-f", "lavfi", "-i", "testsrc2=s=200x200", "-frames:v", "1"]),
    }


def test_midias_boas_passam(midias):
    for ext, p in midias.items():
        r = seg.conferir(p, **SEM_AV)
        assert r["sobra"] == 0 and len(r["sha256"]) == 64, ext
        assert r["trilha"] == {"mp4": "video", "webm": "video", "png": "imagem", "jpg": "imagem"}.get(ext, "audio")


def test_dados_grudados_no_fim_reprovam(midias, tmp_path):
    for ext in ("mp4", "mp3", "png", "wav", "ogg", "webm", "jpg"):
        ruim = tmp_path / f"grudado.{ext}"
        ruim.write_bytes(midias[ext].read_bytes() + b"MZ" + os.urandom(6000))
        with pytest.raises(seg.Reprovado, match="grudados no fim|não é|cortad"):
            seg.conferir(ruim, **SEM_AV)


def test_extensao_trocada_reprova(midias, tmp_path):
    falso = tmp_path / "som.mp3"
    falso.write_bytes(midias["mp4"].read_bytes())
    with pytest.raises(seg.Reprovado, match="não é .mp3 de verdade"):
        seg.conferir(falso, **SEM_AV)
    so_audio = tmp_path / "overlay.mp4"                                     # mp4 sem imagem usado como overlay
    gera(tmp_path, "overlay.mp4", ["-f", "lavfi", "-i", "sine=d=1", "-c:a", "aac"])
    with pytest.raises(seg.Reprovado, match="não tem imagem"):
        seg.conferir(so_audio, trilha="video", **SEM_AV)


def test_defender_com_ameaca_reprova(midias):
    with pytest.raises(seg.Reprovado, match="Defender"):
        seg.conferir(midias["mp3"], escanear=lambda p: {"rodou": True, "ameaca": True, "texto": "ameaça"})
    r = seg.conferir(midias["mp3"], escanear=lambda p: {"rodou": True, "ameaca": False, "texto": "Windows Defender: ok"})
    assert r["antivirus"]["texto"] == "Windows Defender: ok"


# ---------------------------------------------------------------- packs
def zip_pack(destino: Path, arquivos: dict, links: dict | None = None) -> Path:
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dados in arquivos.items():
            z.writestr(nome, dados)
        for nome, alvo in (links or {}).items():
            info = zipfile.ZipInfo(nome)
            info.external_attr = (0o120777 << 16)
            z.writestr(info, alvo)
    return destino


def test_zip_com_caminho_perigoso_recusado_inteiro(app_isolado, midias, tmp_path):
    fora = tmp_path / "fora.mp4"
    z = zip_pack(tmp_path / "malicioso.zip", {"bom.mp4": midias["mp4"].read_bytes(),
                                               "../fora.mp4": midias["mp4"].read_bytes()})
    with pytest.raises(ValueError, match="caminho perigoso"):
        ep.importar_zip(z, escanear=lambda p: {"rodou": False, "ameaca": False, "texto": "-"})
    assert not fora.exists()
    assert not ep.pasta_arquivos().exists() or not any(ep.pasta_arquivos().iterdir()), "nada foi importado"
    z2 = zip_pack(tmp_path / "link.zip", {"bom.mp4": midias["mp4"].read_bytes()}, {"atalho.mp4": "/etc/passwd"})
    with pytest.raises(ValueError, match="link simbólico"):
        ep.importar_zip(z2)


def test_zip_com_exe_disfarcado(app_isolado, midias, tmp_path):
    exe = b"MZ\x90\x00" + os.urandom(20000)
    z = zip_pack(tmp_path / "Pack Legal.zip", {
        "Pack Legal/Transições/whip pan.mp4": midias["mp4"].read_bytes(),
        "Pack Legal/sons/pop.wav": midias["wav"].read_bytes(),
        "Pack Legal/seta.png": midias["png"].read_bytes(),
        "Pack Legal/instalar.mp4": exe,                         # .exe disfarçado de vídeo
        "Pack Legal/setup.exe": exe,
        "Pack Legal/run.bat": b"@echo off\r\nformat c:",
        "Pack Legal/LICENCA.txt": "Uso livre no seu canal. Crédito: Fulano".encode("utf-8"),
        "__MACOSX/._seta.png": b"lixo",
    })
    rel = ep.importar_zip(z, escanear=lambda p: {"rodou": True, "ameaca": False, "texto": "Windows Defender: ok"})
    assert len(rel["importados"]) == 3, rel
    motivos = {r["arquivo"].split("/")[-1]: r["motivo"] for r in rel["recusados"]}
    assert "programa do Windows" in motivos["instalar.mp4"]
    assert "executável" in motivos["setup.exe"] and "executável" in motivos["run.bat"]
    assert "Uso livre" in rel["licenca_texto"] and rel["ignorados"] == 1
    # só mídia ficou no disco; nada com cara de executável
    arquivos = list(ep.pasta_arquivos().iterdir())
    assert len(arquivos) == 3 and all(p.read_bytes()[:2] != b"MZ" for p in arquivos)
    assert not any(ep._pasta_tmp().glob("pack_*")), "tmp limpo"
    bib = {i["id"]: i for i in ep.itens() if i["proprio"]}
    cats = sorted(i["categoria"] for i in bib.values())
    assert cats == ["elementos", "sons", "transicoes"]
    assert all(i["status"] == "aprovado" and i["baixado"] and i["seguranca"]["sha256"] for i in bib.values())
    assert ep.biblioteca()["packs"][0]["nome"] == "Pack Legal"
    # importar de novo: repetidos não duplicam
    rel2 = ep.importar_zip(z, escanear=lambda p: {"rodou": False, "ameaca": False, "texto": "-"})
    assert rel2["repetidos"] == 3 and not rel2["importados"]


def test_pack_de_pasta(app_isolado, midias, tmp_path):
    pasta = tmp_path / "Meu pack"
    (pasta / "sub").mkdir(parents=True)
    (pasta / "sub" / "brilho.webm").write_bytes(midias["webm"].read_bytes())
    (pasta / "ding.ogg").write_bytes(midias["ogg"].read_bytes())
    (pasta / "virus.mp3").write_bytes(b"MZ" + b"\x00" * 3000)
    (pasta / "abrir.vbs").write_text("CreateObject(\"WScript.Shell\")")
    (pasta / "projeto.prproj").write_text("x")
    rel = ep.importar_pasta(pasta, escanear=lambda p: {"rodou": False, "ameaca": False, "texto": "-"})
    assert len(rel["importados"]) == 2 and rel["ignorados"] == 1
    assert {r["arquivo"] for r in rel["recusados"]} == {"virus.mp3", "abrir.vbs"}
    with pytest.raises(ValueError):
        ep.importar_pasta(tmp_path / "nao existe")


# ---------------------------------------------------------------- download (rede falsa)
class Resposta(io.BytesIO):
    def __init__(self, dados: bytes, url: str, tipo: str, tamanho: int | None = None):
        super().__init__(dados)
        self._url = url
        self.headers = {"Content-Type": tipo, "Content-Length": str(len(dados) if tamanho is None else tamanho)}

    def geturl(self):
        return self._url


def item_lista(eid="freesound_653929"):
    return ep._itens_repo()[eid]


def test_download_com_rede_falsa(app_isolado, midias, monkeypatch):
    item = item_lista()
    url, _ = ep._url_escolhida(item)
    dados = midias["mp3"].read_bytes()
    monkeypatch.setattr(ep, "_itens_repo", lambda: {item["id"]: dict(item, tamanho_bytes=len(dados))})
    monkeypatch.setattr(ep, "_abrir", lambda u, timeout=30.0: Resposta(dados, u, "audio/mpeg"))
    sem_av = lambda p: {"rodou": False, "ameaca": False, "texto": "só no Windows"}  # noqa: E731
    i = ep.baixar(item["id"], escanear=sem_av)
    assert i["baixado"] and i["status"] == "a_conferir" and i["seguranca"]["host"] == "cdn.freesound.org"
    assert i["licenca"].startswith("CC0") and "OminousPlayer" in i["credito"]
    pino = json.loads(ep._arq_estado().read_text(encoding="utf-8"))["hashes"][url]["sha256"]
    assert pino == i["seguranca"]["sha256"]
    # o site troca o arquivo: o sha256 gravado não bate -> recusado e apagado
    outro = midias["mp3"].read_bytes()[:-418] + midias["mp3"].read_bytes()[-418:]  # mesmo tamanho, mas...
    outro = bytearray(dados)
    outro[-600] ^= 0xFF
    monkeypatch.setattr(ep, "_abrir", lambda u, timeout=30.0: Resposta(bytes(outro), u, "audio/mpeg"))
    with pytest.raises(seg.Reprovado, match="sha256"):
        ep.baixar(item["id"], escanear=sem_av)
    assert not any(ep._pasta_tmp().iterdir())


def test_download_recusa_host_tipo_e_tamanho(app_isolado, midias, monkeypatch):
    item = item_lista("freesound_585257")
    dados = midias["mp3"].read_bytes()
    monkeypatch.setattr(ep, "_itens_repo", lambda: {item["id"]: dict(item, tamanho_bytes=len(dados))})
    casos = [
        (lambda u, timeout=30.0: Resposta(dados, "https://espelho.example.com/a.mp3", "audio/mpeg"), "outro endereço"),
        (lambda u, timeout=30.0: Resposta(b"<html>login</html>", u, "text/html"), "não é mídia"),
        (lambda u, timeout=30.0: Resposta(dados, u, "audio/mpeg", tamanho=len(dados) + 10), "incompleto"),
        (lambda u, timeout=30.0: Resposta(b"MZ" + b"\x00" * 3000, u, "audio/mpeg"), "programa do Windows"),
    ]
    for abrir, motivo in casos:
        monkeypatch.setattr(ep, "_abrir", abrir)
        with pytest.raises(seg.Reprovado, match=motivo):
            ep.baixar(item["id"], escanear=lambda p: {"rodou": False, "ameaca": False, "texto": "-"})
        assert not ep.caminho_arquivo(item["id"]) and not any(ep._pasta_tmp().iterdir())


def test_fila_marca_erro_do_reprovado(app_isolado, monkeypatch):
    item = item_lista("freesound_585257")
    monkeypatch.setattr(ep, "_abrir", lambda u, timeout=30.0: Resposta(b"<html/>", u, "text/html"))
    monkeypatch.setattr(ep, "ESPERA_FILA", 0.1)
    assert ep.enfileirar([item["id"]]) == 1
    import time
    t0 = time.time()
    while ep.estado_fila()["ativa"] and time.time() - t0 < 10:
        time.sleep(0.05)
    i = ep.um(item["id"])
    assert "segurança" in i["erro"] and not i["baixado"]


# ---------------------------------------------------------------- render com extras e logo
def test_render_com_efeitos_animacoes_e_logo(app_isolado, video_sintetico, transcricao_falsa, midias, tmp_path):
    rel = ep.importar_zip(zip_pack(tmp_path / "p.zip", {"overlay/fumaca.mp4": midias["mp4"].read_bytes(),
                                                         "pop.wav": midias["wav"].read_bytes(),
                                                         "seta.png": midias["png"].read_bytes()}),
                          escanear=lambda p: {"rodou": False, "ameaca": False, "texto": "-"})
    ids = {r["arquivo"]: r["id"] for r in rel["importados"]}
    from PIL import Image
    config.MARCA.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (300, 150), (255, 225, 77, 255)).save(extras_corte.arquivo_logo())
    v = str(video_sintetico("deitado", "GH010001.MP4", tmp_path / "v", 12.0))
    tr = transcricao_falsa(0.3, 11.5, 30, "R$ 300 ")
    cfg = pipeline.cfg_do_lote({"opcoes": {}})
    cfg["aparencia"] = config.mesclar(config.aparencia(cfg), {"logo": {"mostrar": True, "largura_pct": 30,
                                                                       "posicao": "sup_esq", "opacidade_pct": 80}})
    corte = {"id": "C1", "titulo_gancho": "Teste", "modo": "cinema", "trechos": [{"video": "V1", "inicio": 0, "fim": 11.5}],
             "extras": [
                 {"uid": "a", "tipo": "efeito", "id": ids["overlay/fumaca.mp4"], "quando": 4.0, "duracao": 1.5},
                 {"uid": "b", "tipo": "efeito", "id": ids["pop.wav"], "quando": "auto"},
                 {"uid": "c", "tipo": "efeito", "id": ids["seta.png"], "quando": 6.0, "duracao": 1.2},
                 {"uid": "d", "tipo": "animacao", "id": "contador_rs", "quando": 3.0, "valor": 412},
                 {"uid": "e", "tipo": "animacao", "id": "moldura_rec", "quando": "auto"},
                 {"uid": "f", "tipo": "animacao", "id": "seta", "quando": "auto", "alvo": {"x_pct": 30, "y_pct": 50}},
                 {"uid": "g", "tipo": "efeito", "id": "mixkit_v_4111", "quando": 2},           # não baixado: aviso
             ]}
    saida = tmp_path / "out" / "c1.mp4"
    dur = rend.renderizar_corte(corte, {"V1": v}, {"V1": tr}, cfg, tmp_path / "trab", saida, previa=True)
    assert saida.is_file() and dur > 8
    usados = corte["efeitos_usados"]["prontos"]
    uids = {u["uid"] for u in usados}
    avisos = corte["relatorio_render"]["avisos"]
    assert {"a", "b", "d", "e"} <= uids, usados
    # densidade (no máximo 2 itens além da legenda): o que não coube espera ou fica de fora, sempre com aviso
    for uid, nome in (("c", "seta"), ("f", "Seta")):
        assert uid in uids or any(nome in a for a in avisos), (uid, avisos)
    assert corte["efeitos_usados"]["logo"] is True
    assert any("não está pronto" in a for a in corte["relatorio_render"]["avisos"])
    # a logo aparece no canto de cima à esquerda depois do gancho (cor amarela), 80 px mais baixa por causa da linha do "REC"
    png = tmp_path / "q.png"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", "8", "-i", str(saida), "-frames:v", "1", str(png)], check=True)
    im = Image.open(png).convert("RGB")
    W = im.width
    x, y = int(70 / 1080 * W), int(330 / 1920 * im.height)
    r, g, b = im.getpixel((x + 5, y + 5))
    assert r > 200 and g > 180 and b < 100, (r, g, b)
    assert ffprobe_json(saida)["streams"][1]["codec_type"] == "audio"


def test_animacao_com_transparencia_para_o_editor(app_isolado, tmp_path):
    p = animacoes.gerar("sininho", tmp_path / "s.mov", largura=540, altura=960, duracao=1.2)
    assert p and p.is_file()
    v = ffprobe_json(p)["streams"][0]
    assert v["codec_name"] == "qtrle" and "a" in v["pix_fmt"] and v["width"] == 540
    assert animacoes.gerar("contador_rs", tmp_path / "c.mov") is None          # sem valor
    assert animacoes.gerar("contador_rs", tmp_path / "c.mov", valor=300, duracao=1.0)


def test_previa_da_animacao(app_isolado):
    p = animacoes.previa("curte_segue")
    assert p.is_file() and ffprobe_json(p)["streams"][0]["width"] == 540
    assert animacoes.previa("curte_segue") == p                                 # cache
