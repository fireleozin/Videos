"""pipeline (sem FFmpeg): ordem natural dos arquivos (GoPro GH010580...), capítulos da GoPro, criação de lote,
cfg do lote e o render que troca a versão anterior de um corte sem apagar arquivo de outro corte."""
import json
from pathlib import Path

import pytest

from cortes_app import config, gopro, pipeline


def test_ordem_natural():
    ent = ["b/GH010590.MP4", "a/vídeo 10.mp4", "a/Vídeo 2.mp4", "b/GH010581.MP4", "b/GH010580.MP4"]
    assert pipeline.ordem_natural(ent) == ["a/Vídeo 2.mp4", "a/vídeo 10.mp4", "b/GH010580.MP4", "b/GH010581.MP4",
                                           "b/GH010590.MP4"]


def test_capitulos_sem_juntar_mantem_a_ordem(tmp_path):
    ent = ["D:/x/Vlog YouTube.mp4", "D:/x/GH010583.MP4", "D:/x/GH010580.MP4", "D:/x/celular.mp4", "D:/x/GX010581.MP4"]
    assert gopro.juntar_capitulos(ent, tmp_path, log=lambda *a: None) == ent


def test_capitulos_entram_no_lugar_do_primeiro(tmp_path):
    (tmp_path / "gopro_GH0580_completo.mp4").write_bytes(b"")          # já juntado: não roda o FFmpeg
    ent = ["D:/x/A.mp4", "D:/x/GH020580.MP4", "D:/x/B.mp4", "D:/x/GH010580.MP4", "D:/x/GH010581.MP4"]
    out = gopro.juntar_capitulos(ent, tmp_path, log=lambda *a: None)
    assert out == ["D:/x/A.mp4", "D:/x/B.mp4", str(tmp_path / "gopro_GH0580_completo.mp4"), "D:/x/GH010581.MP4"]


@pytest.mark.parametrize("nome,chave", [("GH010580.MP4", ("GH0580", 1)), ("gh020580.mp4", ("GH0580", 2)),
                                        ("GX010123.MP4", ("GX0123", 1)), ("GOPR0123.MP4", ("GOPR0123", 0)),
                                        ("GP020123.MP4", ("GOPR0123", 2)), ("celular.mp4", None)])
def test_chave_gopro(nome, chave):
    assert gopro._chave(nome) == chave


def test_criar_lote_ordem(app_isolado, tmp_path):
    vids = tmp_path / "vídeos do dia"
    (vids / "sub").mkdir(parents=True)
    for n in ("GH010581.MP4", "GH010580.MP4", "sub/Vlog 10 - carro.mp4", "Vlog 9 - casa.mp4",
              "GH010582.parcial.mp4", "notas.txt"):
        (vids / n).write_bytes(b"x")
    explicito = [str(vids / "sub" / "Vlog 10 - carro.mp4"), str(vids / "GH010581.MP4"), str(vids / "GH010580.MP4")]
    lote = pipeline.criar_lote([], explicito, "teste", opcoes={"ordem_manual": True})
    dados = pipeline.ler(lote, "lote.json")
    assert [Path(a).name for a in dados["arquivos"]] == ["Vlog 10 - carro.mp4", "GH010581.MP4", "GH010580.MP4"]
    assert dados["canal"] == "danilo" and dados["opcoes"] == {"ordem_manual": True}
    lote2 = pipeline.criar_lote([], [str(vids)], "teste2")
    nomes = [Path(a).name for a in pipeline.ler(lote2, "lote.json")["arquivos"]]
    # pasta inteira: ordem natural do caminho completo (a subpasta "sub/" vem antes de "Vlog 9")
    assert nomes == ["GH010580.MP4", "GH010581.MP4", "Vlog 10 - carro.mp4", "Vlog 9 - casa.mp4"]
    assert "GH010582.parcial.mp4" not in nomes and "notas.txt" not in nomes
    assert pipeline.status_real(lote)["etapa"] == "na_fila"
    assert (config.LOTES / lote).is_dir() and str(config.LOTES).startswith(str(app_isolado.raiz))


def test_criar_lote_nome_amigavel(app_isolado):
    lote = pipeline.criar_lote(["https://youtu.be/x", " "], [], "")
    nome = pipeline.ler(lote, "lote.json")["nome"]
    assert "Corte" in nome and "1 vídeo" in nome


def test_cfg_do_lote(app_isolado):
    cfg = pipeline.cfg_do_lote({"opcoes": {"whisper": "small", "avaliador": "heuristica", "quantidade": "3",
                                           "desfocar": 1}, "canal": "danilo"})
    assert cfg["whisper_modelo"] == "small" and cfg["acesso_claude"] == "offline"
    assert cfg["cortes_por_lote"] == 3 and cfg["desfocar_padrao"] is True
    assert cfg["usar_tela_final"] is False


def test_ler_json_estragado(app_isolado):
    (config.LOTES / "x").mkdir(parents=True)
    (config.LOTES / "x" / "plano.json").write_text("{", encoding="utf-8")
    assert pipeline.ler("x", "plano.json", {"vazio": True}) == {"vazio": True}
    assert pipeline.ler("x", "nao_existe.json") is None


def test_renderizar_troca_so_a_versao_anterior_do_corte(app_isolado, monkeypatch, tmp_path):
    """Versão anterior de um corte: apaga exatamente o arquivo gravado no plano (e .jpg/.srt), nada de glob."""
    from cortes_app import critico, renderizar as rend, transcrever
    L = config.LOTES / "l1"
    P = L / "prontos"
    P.mkdir(parents=True)
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    velho_c1 = P / "C1_titulo-antigo.mp4"            # corte sem horário: não tem "_" antes do id
    outro = P / "18h00_C2_fala-do_c1_x.mp4"          # slug de outro corte com "_c1_"
    extra = P / "solto_C1_nao-e-do-plano.mp4"        # arquivo qualquer com o id no nome, fora do plano
    for f in (velho_c1, velho_c1.with_suffix(".jpg"), velho_c1.with_suffix(".srt"), outro, outro.with_suffix(".jpg"),
              extra):
        f.write_bytes(b"x")
    (L / "lote.json").write_text(json.dumps({"videos": [{"id": "V1", "nome": "v.mp4", "caminho": str(v)}]}))
    (L / "plano.json").write_text(json.dumps({"modo": "cortes", "cortes": [
        {"id": "C1", "aprovado": True, "titulo_gancho": "Título novo", "arquivo": str(velho_c1), "trechos": []},
        {"id": "C2", "aprovado": True, "horario": "18:00", "titulo_gancho": "fala do c1 x", "arquivo": str(outro),
         "trechos": []}]}))
    monkeypatch.setattr(transcrever, "transcrever", lambda *a, **k: {})

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        Path(saida).write_bytes(b"novo")
        return 70.0
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    monkeypatch.setattr(critico, "avaliar", lambda *a, **k: {"tecnico": []})
    monkeypatch.setattr(pipeline, "_miniatura", lambda a, b, t: Path(b).write_bytes(b"j"))
    monkeypatch.setattr(pipeline, "_agenda", lambda *a: None)
    pipeline.renderizar("l1", ["C1"])
    assert not velho_c1.exists() and not velho_c1.with_suffix(".jpg").exists()
    assert not velho_c1.with_suffix(".srt").exists()
    assert outro.exists() and outro.with_suffix(".jpg").exists() and extra.exists()
    novo = P / "C1_titulo_novo.mp4"
    assert novo.exists()
    assert Path(json.loads((L / "plano.json").read_text())["cortes"][0]["arquivo"]).name == novo.name
    pipeline.renderizar("l1", ["C1"])
    assert novo.exists(), "renderizar de novo com o mesmo nome não apaga o próprio arquivo"


def test_renderizar_corte_que_falha_nao_aparece_como_pronto(app_isolado, monkeypatch, tmp_path):
    from cortes_app import critico, renderizar as rend, transcrever
    L = config.LOTES / "l2"
    (L / "prontos").mkdir(parents=True)
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    (L / "lote.json").write_text(json.dumps({"videos": [{"id": "V1", "nome": "v.mp4", "caminho": str(v)}]}))
    (L / "plano.json").write_text(json.dumps({"modo": "cortes", "cortes": [
        {"id": "C1", "aprovado": True, "titulo_gancho": "a", "trechos": [], "arquivo": "x.mp4"},
        {"id": "C2", "aprovado": True, "titulo_gancho": "b", "trechos": []}]}))
    monkeypatch.setattr(transcrever, "transcrever", lambda *a, **k: {})

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        if c["id"] == "C1":
            raise RuntimeError("ffmpeg caiu")
        Path(saida).write_bytes(b"novo")
        return 30.0
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    monkeypatch.setattr(critico, "avaliar", lambda *a, **k: {"tecnico": []})
    monkeypatch.setattr(pipeline, "_miniatura", lambda a, b, t: Path(b).write_bytes(b"j"))
    monkeypatch.setattr(pipeline, "_agenda", lambda *a: None)
    try:
        pipeline.renderizar("l2")
    except Exception:          # noqa: BLE001  (pode avisar no fim que um corte falhou)
        pass
    plano = json.loads((L / "plano.json").read_text())
    c1, c2 = plano["cortes"]
    assert "arquivo" not in c1 and c1.get("erro_render")
    assert c2.get("arquivo") and Path(c2["arquivo"]).exists()
