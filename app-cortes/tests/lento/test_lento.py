"""Testes lentos (rodam na versão, não a cada push): Whisper "tiny" de verdade numa voz sintética (flite),
pipeline completo no modo Sem IA (analisar um lote sintético e renderizar) e render FINAL com libx264.

O modelo "tiny" precisa estar baixado antes (sem internet durante os testes):
    python -c "from faster_whisper import WhisperModel; WhisperModel('tiny', download_root='dados/modelos_teste')"
(no CI: CORTES_TESTE_MODELOS aponta para o cache do GitHub). Sem o modelo, os testes do Whisper são pulados."""
import copy
import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from conftest import FFMPEG, ffprobe_json, pasta_modelos_teste
from cortes_app import config, pipeline, renderizar as rend, transcrever as T


def _tem_flite() -> bool:
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, timeout=30)
        return b" flite " in r.stdout
    except Exception:          # noqa: BLE001
        return False


@pytest.fixture(scope="session")
def modelo_tiny():
    pasta = pasta_modelos_teste()
    if not (pasta / "models--Systran--faster-whisper-tiny").is_dir():
        pytest.skip(f"Whisper tiny não baixado em {pasta} (veja o topo deste arquivo)")
    from faster_whisper import WhisperModel
    try:
        return WhisperModel("tiny", device="cpu", compute_type="int8", download_root=str(pasta),
                            local_files_only=True, cpu_threads=2)
    except Exception as e:      # noqa: BLE001
        pytest.skip(f"não consegui abrir o Whisper tiny offline: {e}")


@pytest.fixture
def whisper(app_isolado, modelo_tiny, monkeypatch):
    usos = []

    def carregar(nome, threads):
        usos.append(nome)
        return modelo_tiny
    monkeypatch.setattr(T, "_carregar_modelo", carregar)
    return usos


@pytest.fixture
def fala(video_sintetico):
    if not _tem_flite():
        pytest.skip("este FFmpeg não tem o flite (voz sintética)")
    return video_sintetico


CFG = {"whisper_modelo": "tiny", "whisper_threads": 2}


def test_whisper_tiny_transcreve_e_guarda_no_cache(whisper, fala):
    v = fala("fala", nome="GH010580.MP4", dur=12.0)
    t0 = time.time()
    r = T.transcrever(str(v), CFG)
    assert r["segmentos"], "a voz sintética virou texto"
    assert all(0 <= s["ini"] < s["fim"] <= 12.5 for s in r["segmentos"])
    assert r["palavras"] and all(len(w) == 4 and w[0] <= w[1] for w in r["palavras"])
    assert whisper == ["tiny"]
    arq = config.CACHE / f"{T._chave_cache(str(v), 'tiny')}.json"
    assert arq.exists() and json.loads(arq.read_text(encoding="utf-8"))["segmentos"] == r["segmentos"]
    t1 = time.time()
    assert T.transcrever(str(v), CFG) == r and whisper == ["tiny"], "segunda vez vem do cache"
    assert time.time() - t1 < (t1 - t0)


def test_whisper_video_sem_audio_nem_carrega_o_modelo(whisper, video_sintetico):
    v = video_sintetico("sem_audio", dur=3.0)
    assert T.transcrever(str(v), CFG)["segmentos"] == [] and whisper == []


def test_whisper_silencio_nao_inventa_frase(whisper, video_sintetico):
    """Só tom/ruído (sem voz): o filtro tira as frases que o Whisper inventa ("Obrigado por assistir!")."""
    v = video_sintetico("preto", dur=10.0)
    r = T.transcrever(str(v), CFG)
    textos = " ".join(s["texto"].lower() for s in r["segmentos"])
    assert "amara" not in textos and "obrigado por assistir" not in textos


def test_pipeline_completo_sem_ia(whisper, fala, monkeypatch):
    """Lote sintético do começo ao fim no modo Sem IA: analisar (Whisper tiny + heurística) e renderizar."""
    cfg = config.carregar()
    cfg.update(acesso_claude="offline", whisper_modelo="tiny", whisper_threads=2, critico_visual=False,
               critico_editorial=False, encoder="libx264")
    config.salvar(cfg)
    pasta = app_pasta = config.DADOS.parent / "vídeos do dia ção"
    for i, dur in enumerate((80.0, 75.0)):
        fala("fala", nome=f"GH01058{i}.MP4", pasta=pasta, dur=dur)
    lote = pipeline.criar_lote([], [str(app_pasta)], "teste lento", opcoes={"acesso_claude": "offline"})
    pipeline.analisar(lote)
    st = pipeline.status_real(lote)
    assert st.get("etapa") not in ("erro",), st
    plano = pipeline.ler(lote, "plano.json")
    assert plano and plano.get("modo") == "cortes" and plano["cortes"], "a análise sem IA sugeriu cortes"
    dados = pipeline.ler(lote, "lote.json")
    assert dados.get("avaliador") == "heuristica"
    for c in plano["cortes"]:
        assert c["trechos"] and all(0 <= float(t["inicio"]) < float(t["fim"]) for t in c["trechos"])
    escolhido = plano["cortes"][0]["id"]
    for c in plano["cortes"]:
        c["aprovado"] = c["id"] == escolhido
    pipeline.gravar(lote, "plano.json", plano)
    pipeline.renderizar(lote, [escolhido])
    plano = pipeline.ler(lote, "plano.json")
    c = next(x for x in plano["cortes"] if x["id"] == escolhido)
    assert not c.get("erro_render"), c.get("erro_render")
    assert c.get("arquivo") and Path(c["arquivo"]).exists()
    v = next(x for x in ffprobe_json(c["arquivo"])["streams"] if x["codec_type"] == "video")
    assert (int(v["width"]), int(v["height"])) == (1080, 1920)
    assert Path(c["arquivo"]).with_suffix(".jpg").exists(), "miniatura do pronto"


# ---------------------------------------------------------------- render final (libx264, 1080x1920)
@pytest.fixture
def cena_final(app_isolado, video_sintetico, transcricao_falsa, tmp_path):
    pasta = tmp_path / "pasta com espaço" / "ação ç"
    V = {"TOM": str(video_sintetico("deitado", "vídeo com tom.mp4", pasta, 6.0)),
         "PE": str(video_sintetico("em_pe", "em pé [1] {x}.mp4", pasta, 5.0)),
         "HDR": str(video_sintetico("hevc10_pq", "celular hdr.mp4", pasta, 3.0))}
    Tr = {"TOM": transcricao_falsa(0.3, 5.9, 14, "R$ 300 "), "PE": transcricao_falsa(0.2, 4.8, 10),
          "HDR": transcricao_falsa(n=0)}
    cfg = pipeline.cfg_do_lote({"opcoes": {}})
    cfg["encoder"] = "libx264"
    return V, Tr, cfg, tmp_path


@pytest.mark.parametrize("nome,corte,horizontal", [
    ("vertical_dois_videos", dict(trechos=[{"video": "TOM", "inicio": 0.5, "fim": 5.5},
                                           {"video": "PE", "inicio": 0, "fim": 4.5}], modo="auto",
                                  titulo_gancho="Fiz R$ 300 hoje"), False),
    ("hdr", dict(trechos=[{"video": "HDR", "inicio": 0, "fim": 3}], modo="auto", titulo_gancho="HDR"), False),
    ("edicao_horizontal", dict(id="E1", titulos=["t"], titulo="t", formato="horizontal", modo="auto",
                               titulo_gancho="", trechos=[{"video": "TOM", "inicio": 0, "fim": 6, "capitulo": "A"},
                                                          {"video": "PE", "inicio": 0, "fim": 5, "capitulo": "B"}]),
     True),
])
def test_render_final_libx264(cena_final, nome, corte, horizontal):
    V, Tr, cfg, tmp = cena_final
    c = copy.deepcopy(corte)
    c.setdefault("id", "C1")
    saida = tmp / "prontos" / f"{nome}.mp4"
    dur = rend.renderizar_corte(c, V, Tr, copy.deepcopy(cfg), tmp / "trab" / nome, saida, previa=False)
    s = ffprobe_json(saida)
    v = next(x for x in s["streams"] if x["codec_type"] == "video")
    assert (int(v["width"]), int(v["height"])) == ((1920, 1080) if horizontal else (1080, 1920))
    assert v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p"
    assert [x for x in s["streams"] if x["codec_type"] == "audio"]
    assert abs(float(s["format"]["duration"]) - float(dur)) < 1.0
    rel = c.get("relatorio_render") or {}
    if rel.get("encoder"):
        assert rel["encoder"] == "libx264"
    assert os.path.getsize(saida) > 50_000
