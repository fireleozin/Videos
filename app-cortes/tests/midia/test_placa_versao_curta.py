"""Crítico 1.6.1 (bloqueador): na versão curta em pé de uma edição "os dois" (YouTube + Reels/TikTok/Shorts) a placa
ficava legível ~0,4 s antes do borrão começar. Vídeo sintético: a câmera desce e a placa entra por baixo bem na
emenda de dois trechos; nas DUAS versões nenhum quadro pode mostrar a placa legível (o próprio detector de placas,
lendo o vídeo pronto quadro a quadro, não pode achar nada)."""
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

from conftest import FFMPEG, gravar_transcricao
from cortes_app import config, editor_render, pipeline, placas


def _video_com_placa(destino: Path) -> Path:
    import cv2
    rng = np.random.default_rng(3)
    img = cv2.GaussianBlur(rng.normal(95, 22, (900, 960, 3)).clip(0, 255).astype("uint8"), (7, 7), 0)
    cv2.rectangle(img, (330, 600), (630, 800), (40, 40, 160), -1)          # "traseira do carro"
    x, y, w, h = 405, 700, 150, 48
    cv2.rectangle(img, (x, y), (x + w, y + h), (235, 235, 235), -1)
    cv2.putText(img, "UQD2F35", (x + 6, y + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (20, 20, 20), 3)
    png = destino.with_suffix(".png")
    cv2.imwrite(str(png), img)
    # janela de 960x540 descendo 60 px/s: a placa começa a aparecer em ~2,7 s e está inteira a partir de ~3,5 s
    subprocess.run([FFMPEG, "-v", "error", "-y", "-loop", "1", "-i", str(png), "-f", "lavfi", "-i",
                    "sine=f=200:d=8", "-t", "8", "-r", "30", "-vf", "crop=960:540:0:'min(360,t*60)'",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(destino)], check=True, capture_output=True, timeout=180)
    return destino


def _quadros(arq: str, fps: int = 15) -> np.ndarray:
    from cortes_app import midia
    inf = midia.info(arq)
    w, h = inf.largura // 2 * 2, inf.altura // 2 * 2
    r = subprocess.run([FFMPEG, "-v", "error", "-i", arq, "-vf", f"fps={fps},scale={w}:{h},format=bgr24", "-f",
                        "rawvideo", "-"], capture_output=True, timeout=300, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w, 3)


def _placa_no_quadro(q: np.ndarray):
    """Caixa (x0, y0, x1, y1) da placa branca no quadro SEM borrão, ou None (fora/quase toda fora do quadro)."""
    branco = (q.min(axis=2) > 215).astype(np.uint8)
    import cv2
    n, _, st, _ = cv2.connectedComponentsWithStats(branco)
    if n <= 1:
        return None
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = st[k, :4]
    if w < 30 or h < 0.6 * w * 48 / 150:          # menos de 60% da altura da placa à mostra: não dá para ler
        return None
    return x, y, x + w, y + h


def _renderizar(nome: str, v: Path, placas_auto: bool) -> dict:
    dados = {"id": nome, "nome": "placa", "criado": time.time(), "modo": "edicao", "canal": "danilo",
             "formato": "horizontal", "opcoes": {"acesso_claude": "offline"}, "links": [], "arquivos": [],
             "videos": [{"id": "V1", "nome": v.name, "caminho": str(v), "duracao": 8.0}]}
    pipeline.gravar(nome, "lote.json", dados)
    item = {"id": "E1", "titulo": "Placa", "titulos": ["Placa"], "descricao": "", "aprovado": True,
            "formato": "horizontal", "legendas": False, "tirar_pausas": False, "modo": "auto", "qualidade": "720p",
            "placas_auto": placas_auto,
            "trechos": [{"video": "V1", "inicio": 0.0, "fim": 3.1, "capitulo": "A"},
                        {"video": "V1", "inicio": 3.1, "fim": 8.0, "capitulo": "B"}],
            "duracao": 8.0, "duracao_estimada": 8.0, "destino": "os_dois",
            "versao_curta": {"limite": 179, "total_longo": 8.0, "total_curto": 8.0, "removidos": []}}
    pipeline.gravar(nome, "plano.json", {"modo": "edicao", "edicao": item})
    pipeline.status(nome, "revisao", 1.0, "Pronto para revisar")
    pipeline.renderizar(nome)
    salvo = pipeline.ler(nome, "plano.json")["edicao"]
    assert salvo.get("arquivo") and salvo.get("arquivo_curto"), salvo.get("erro_render")
    return salvo


def test_placa_borrada_desde_o_primeiro_quadro_nas_duas_versoes(app_isolado, monkeypatch):
    monkeypatch.setattr(placas, "detector_em_uso", lambda: "cv")      # o detector que vem com o app
    pasta = config.LOTES / "placa_fonte"
    pasta.mkdir(parents=True, exist_ok=True)
    v = _video_com_placa(pasta / "celular.mp4")
    assert any(d["t"] >= 3.0 for d in placas.detectar(str(v), 0.0, 8.0, passo=0.5))
    pal = [[0.3 + 0.5 * k, 0.7 + 0.5 * k, f"palavra{k}", 0.9] for k in range(14)]
    gravar_transcricao(v, {"duracao": 8.0, "segmentos": [{"ini": 0.3, "fim": 7.2, "texto": "x"}], "palavras": pal})
    com = _renderizar("placa_com", v, True)
    sem = _renderizar("placa_sem", v, False)          # mesma montagem, sem o borrão: diz onde a placa aparece
    for chave in ("arquivo_curto", "arquivo"):
        qa, qb = _quadros(sem[chave]), _quadros(com[chave])
        n = min(len(qa), len(qb))
        vistos, legiveis = 0, []
        for k in range(n):
            caixa = _placa_no_quadro(qa[k])
            if caixa is None:
                continue
            vistos += 1
            x0, y0, x1, y1 = caixa
            escuro_ref = float((qa[k][y0:y1, x0:x1].max(axis=2) < 90).mean())     # as letras pretas da placa
            escuro = float((qb[k][y0:y1, x0:x1].max(axis=2) < 90).mean())
            if escuro_ref > 0.04 and escuro > 0.35 * escuro_ref:
                legiveis.append(round(k / 15, 2))
        assert vistos >= 10, f"{chave}: a placa quase não aparece no vídeo de teste ({vistos} quadros)"
        assert not legiveis, f"placa legível em {chave} nos instantes {legiveis[:10]}"


def test_janela_do_detector_passa_das_pontas_do_trecho(monkeypatch):
    """Trecho dividido (outro plano, versão curta): a busca de placas começa antes e termina depois do trecho, e
    as caixas voltam no tempo do trecho."""
    from types import SimpleNamespace
    pedidos = []

    def falso(src, a, b, inf=None, **k):
        pedidos.append((a, b))
        return [{"inicio": 9.0, "fim": 13.5, "x": 0.4, "y": 0.6, "w": 0.1, "h": 0.05},
                {"inicio": 1.0, "fim": 3.0, "x": 0.1, "y": 0.1, "w": 0.1, "h": 0.05}]     # antes do trecho: sai
    monkeypatch.setattr(placas, "placas_do_trecho", falso)
    monkeypatch.setattr(editor_render, "placas_ligadas", lambda c, cfg: True)
    inf = SimpleNamespace(duracao=30.0)
    areas = editor_render.areas_borrar({}, {}, "V1", "x.mp4", inf, 10.0, 15.0)
    a, b = pedidos[0]
    assert a < 10.0 - placas.ANTES_DEPOIS and b > 15.0 + placas.ANTES_DEPOIS
    assert len(areas) == 1 and areas[0]["t0"] == 0.0 and areas[0]["t1"] == pytest.approx(3.5)


def test_placa_entrando_pela_borda_segura_mais_para_tras():
    dets = [{"t": 5.0 + 0.2 * k, "x": 0.4, "y": 0.95 - 0.02 * k, "w": 0.12, "h": 0.05, "nota": 0.8} for k in range(5)]
    dets[0]["y"] = 0.951      # 1ª detecção encostada na borda de baixo (entrando)
    tr = placas.trilhas(dets)
    assert min(t["inicio"] for t in tr) <= 5.0 - placas.SEGURA_BORDA + 0.01
    meio = [{"t": 5.0 + 0.2 * k, "x": 0.4, "y": 0.5, "w": 0.12, "h": 0.05, "nota": 0.8} for k in range(5)]
    assert min(t["inicio"] for t in placas.trilhas(meio)) == pytest.approx(5.0 - placas.ANTES)
