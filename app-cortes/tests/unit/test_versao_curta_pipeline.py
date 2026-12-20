"""1.6.1 (D1, crítica de funções): trocar o destino não deixa versão curta velha; "curto" sem capítulos da longa;
"Gerar versão curta" gera só a curta e tira o lote da fila da noite."""
import json
from pathlib import Path

import pytest

from cortes_app import config, pipeline


@pytest.fixture
def lote_ed(app_isolado, monkeypatch, tmp_path):
    from cortes_app import critico, renderizar as rend, transcrever
    L = config.LOTES / "ed1"
    P = L / "prontos"
    P.mkdir(parents=True)
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    (L / "lote.json").write_text(json.dumps({"modo": "edicao", "videos": [{"id": "V1", "nome": "v.mp4",
                                                                          "caminho": str(v)}]}))
    chamadas = []

    def falso(c, videos, trs, cfg, trab, saida, prog=None, **k):
        chamadas.append((Path(saida).name.replace(".gerando", ""), c.get("formato"), len(c.get("trechos") or [])))
        Path(saida).write_bytes(b"novo")
        c["inicios_trechos"] = [0.0, 10.0, 20.0][:len(c.get("trechos") or [])]
        return 100.0 if "reels" in Path(saida).name else 300.0
    monkeypatch.setattr(transcrever, "transcrever", lambda *a, **k: {})
    monkeypatch.setattr(rend, "renderizar_corte", falso)
    monkeypatch.setattr(critico, "avaliar", lambda *a, **k: {"tecnico": []})
    monkeypatch.setattr(pipeline, "_miniatura", lambda a, b, t: Path(b).write_bytes(b"j"))
    monkeypatch.setattr(pipeline, "_thumbnail", lambda *a, **k: None)
    monkeypatch.setattr(pipeline, "_agenda", lambda *a: None)

    def plano(destino, **extra):
        item = {"id": "E1", "titulo": "Dia", "titulos": ["Dia"], "descricao": "Desc", "formato": "horizontal",
                "modo": "auto", "trechos": [{"video": "V1", "inicio": i * 10.0, "fim": i * 10.0 + 10, "capitulo": c}
                                            for i, c in enumerate(("Manhã", "Tarde", "Noite"))],
                "destino": destino, "versao_curta": {"total_longo": 300, "total_curto": 100, "removidos": [
                    {"id": "T1", "ini": 10, "fim": 20, "texto": "", "motivo": "x", "devolvido": False}]}, **extra}
        ant = pipeline.ler("ed1", "plano.json") or {}
        if ant.get("edicao"):     # guarda o que o render anterior gravou (como na vida real)
            item = dict(ant["edicao"], **{k: v for k, v in item.items() if k in ("destino",)})
        pipeline.gravar("ed1", "plano.json", {"modo": "edicao", "edicao": item})
    return type("L", (), {"P": P, "plano": staticmethod(plano), "chamadas": chamadas})


def _item():
    return pipeline.ler("ed1", "plano.json")["edicao"]


@pytest.mark.parametrize("novo", ["youtube", "curto"])
def test_sair_de_os_dois_apaga_a_curta_velha(lote_ed, cliente, novo):
    lote_ed.plano("os_dois")
    pipeline.renderizar("ed1")
    it = _item()
    reels = Path(it["arquivo_curto"])
    assert reels.exists() and it["formato_curto"] == "vertical" and it["duracao_curta"] == 100.0
    lote_ed.plano(novo)
    pipeline.renderizar("ed1")
    it = _item()
    assert not any(k in it for k in ("arquivo_curto", "duracao_curta"))
    # "curto": formato_curto é o do próprio arquivo (16:9 vira 9:16); YouTube não tem versão curta
    assert it.get("formato_curto") == ("vertical" if novo == "curto" else None)
    prontos = cliente.get("/api/lotes/ed1").json()["prontos"]
    assert len(prontos) == 1 and "versao" not in prontos[0]
    bib = [c for c in cliente.get("/api/cortes").json() if c["lote"] == "ed1"]
    assert len(bib) == 1 and "versao" not in bib[0]
    if novo == "youtube":
        assert not reels.exists()                          # o _reels.mp4 velho saiu da pasta
    else:
        assert Path(it["arquivo"]).name == reels.name      # "curto" usa o mesmo nome: é o arquivo novo
        assert prontos[0]["formato"] == "vertical"


def test_curto_sem_capitulos_da_longa(lote_ed):
    lote_ed.plano("youtube")
    pipeline.gravar("ed1", "plano.json", dict(pipeline.ler("ed1", "plano.json"),
                                               edicao=dict(_item(), versao_curta=None)))
    pipeline.renderizar("ed1")
    assert "0:00 Manhã" in _item()["descricao_final"]     # a longa tem capítulos
    lote_ed.plano("curto")
    it = _item()
    it["versao_curta"] = {"total_longo": 300, "total_curto": 100, "removidos": [
        {"id": "T1", "ini": 10, "fim": 20, "texto": "", "motivo": "x", "devolvido": False}]}
    pipeline.gravar("ed1", "plano.json", {"modo": "edicao", "edicao": it})
    pipeline.renderizar("ed1")
    it = _item()
    assert "inicios_trechos" not in it and "Manhã" not in it["descricao_final"]
    assert it["arquivo"].endswith("_reels.mp4")


def test_gerar_so_a_curta_reaproveita_a_longa(lote_ed):
    lote_ed.plano("youtube")
    pipeline.gravar("ed1", "plano.json", dict(pipeline.ler("ed1", "plano.json"),
                                               edicao=dict(_item(), versao_curta=None)))
    pipeline.renderizar("ed1")
    longa_antes = Path(_item()["arquivo"])
    desc = _item()["descricao_final"]
    lote_ed.plano("os_dois")
    it = _item()
    it["versao_curta"] = {"total_longo": 300, "total_curto": 100, "removidos": [
        {"id": "T1", "ini": 10, "fim": 20, "texto": "", "motivo": "x", "devolvido": False}]}
    pipeline.gravar("ed1", "plano.json", {"modo": "edicao", "edicao": it})
    lote_ed.chamadas.clear()
    pipeline.renderizar("ed1", ["E1", "+curta"])
    it = _item()
    assert [c[0] for c in lote_ed.chamadas] == [Path(it["arquivo_curto"]).name]   # só a curta foi gerada
    assert lote_ed.chamadas[0][1:] == ("vertical", 2)
    assert it["arquivo"].endswith("_youtube.mp4") and Path(it["arquivo"]).exists() and not longa_antes.exists()
    assert it["duracao_final"] == 300.0 and it["descricao_final"] == desc


def test_rota_gerar_tira_da_fila_e_pede_so_a_curta(lote_ed, cliente, monkeypatch):
    from cortes_app import fila
    lote_ed.plano("os_dois")
    tirados, pedidos = [], []
    monkeypatch.setattr(fila, "remover", lambda lote: tirados.append(lote))
    monkeypatch.setattr(pipeline, "iniciar_em_segundo_plano", lambda *a, **k: pedidos.append(a) or 0)
    assert cliente.post("/api/lotes/ed1/versao_curta/gerar").status_code == 202
    assert tirados == ["ed1"] and pedidos == [("renderizar", "ed1", "E1", "+curta")]


def test_so_a_curta_falhou_lote_continua_pronto(lote_ed, cliente, monkeypatch):
    """"+curta" e a curta falha: a longa continua pronta, o lote fica "pronto" (sem "Nenhum vídeo foi gerado"), o aviso
    aparece e "Tentar de novo" gera só a curta (e limpa o aviso)."""
    from cortes_app import renderizar as rend
    lote_ed.plano("youtube")
    pipeline.gravar("ed1", "plano.json", dict(pipeline.ler("ed1", "plano.json"),
                                               edicao=dict(_item(), versao_curta=None)))
    pipeline.renderizar("ed1")
    lote_ed.plano("os_dois")
    it = _item()
    it["versao_curta"] = {"total_longo": 300, "total_curto": 100, "removidos": [
        {"id": "T1", "ini": 10, "fim": 20, "texto": "", "motivo": "x", "devolvido": False}]}
    pipeline.gravar("ed1", "plano.json", {"modo": "edicao", "edicao": it})
    bom = rend.renderizar_corte

    def falha(c, videos, trs, cfg, trab, saida, prog=None, **k):
        raise RuntimeError("ffmpeg caiu")
    monkeypatch.setattr(rend, "renderizar_corte", falha)
    pipeline.renderizar("ed1", ["E1", "+curta"])            # não levanta "Nenhum vídeo foi gerado"
    it = _item()
    st = pipeline.ler("ed1", "status.json") or {}
    assert st.get("etapa") == "pronto" and "versão curta não saiu" in st.get("mensagem", "")
    assert it.get("erro_curta") and "erro_render" not in it and "arquivo_curto" not in it
    assert Path(it["arquivo"]).exists() and it["arquivo"].endswith("_youtube.mp4")
    assert cliente.get("/api/lotes/ed1/versao_curta").json()["erro_curta"] == it["erro_curta"]
    prontos = cliente.get("/api/lotes/ed1").json()["prontos"]
    assert len(prontos) == 1                                # a longa continua em Prontos
    # tentar de novo: só a curta, e o aviso some
    monkeypatch.setattr(rend, "renderizar_corte", bom)
    lote_ed.chamadas.clear()
    pipeline.renderizar("ed1", ["E1", "+curta"])
    it = _item()
    assert [c[0] for c in lote_ed.chamadas] == [Path(it["arquivo_curto"]).name] and "erro_curta" not in it


def test_os_dois_falhou_de_novo_mantem_longa_e_curta_antigas(lote_ed, monkeypatch):
    """1.6.3: gerar de novo "os dois" e a longa falhar: o _youtube.mp4 e o _reels.mp4 de antes continuam (arquivo e
    plano), com erro_render + erro_render_mantido; nada de ….gerando.mp4 sobrando."""
    from cortes_app import renderizar as rend
    lote_ed.plano("os_dois")
    pipeline.renderizar("ed1")
    antes = _item()
    longa, reels = Path(antes["arquivo"]), Path(antes["arquivo_curto"])
    assert longa.read_bytes() == b"novo" and reels.exists()

    def falha(c, videos, trs, cfg, trab, saida, prog=None, **k):
        Path(saida).write_bytes(b"pela metade")               # o temporário chegou a ser escrito
        raise RuntimeError("ffmpeg caiu")
    monkeypatch.setattr(rend, "renderizar_corte", falha)
    pipeline.renderizar("ed1")              # 1.6.3: o vídeo de antes continua valendo: lote pronto, não erro
    assert pipeline.ler("ed1", "status.json")["etapa"] == "pronto"
    it = _item()
    assert it["erro_render"] and it["erro_render_mantido"] is True
    assert it["arquivo"] == str(longa) and longa.read_bytes() == b"novo"
    assert it["arquivo_curto"] == str(reels) and reels.exists()
    assert it.get("relatorio_render") == antes.get("relatorio_render") and it["duracao_final"] == antes["duracao_final"]
    assert not list(lote_ed.P.glob("*.gerando*"))


def test_os_dois_so_a_curta_falhou_mantem_a_curta_antiga(lote_ed, monkeypatch):
    from cortes_app import renderizar as rend
    lote_ed.plano("os_dois")
    pipeline.renderizar("ed1")
    reels = Path(_item()["arquivo_curto"])
    bom = rend.renderizar_corte

    def curta_falha(c, videos, trs, cfg, trab, saida, prog=None, **k):
        if "reels" in Path(saida).name:
            raise RuntimeError("ffmpeg caiu na curta")
        return bom(c, videos, trs, cfg, trab, saida, prog, **k)
    monkeypatch.setattr(rend, "renderizar_corte", curta_falha)
    pipeline.renderizar("ed1")                                  # a longa saiu: o lote não falha
    it = _item()
    assert it["erro_curta"] and "erro_render" not in it
    assert it["arquivo_curto"] == str(reels) and reels.exists(), "a curta de antes continua"
    pipeline.renderizar("ed1", ["E1", "+curta"])               # "+curta" falhando de novo: idem
    it = _item()
    assert it["erro_curta"] and it["arquivo_curto"] == str(reels) and reels.exists()
