"""Detector de placas melhor (opcional, AGPL, baixado à parte): filtro dos falsos, caixa com folga, segurar ±14
quadros, conferência do arquivo e a troca automática no placas.py. Sessão do onnxruntime falsa (sem o modelo)."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from cortes_app import config, placas, placas_ia


class SessaoFalsa:
    """Responde como o YOLO exportado: [1, 5, N] com cx, cy, w, h, nota no tamanho da entrada (letterbox)."""

    def __init__(self, caixas):
        self.caixas = caixas
        self.formas = []

    def get_inputs(self):
        return [SimpleNamespace(name="images")]

    def run(self, _saidas, entrada):
        self.formas.append(entrada["images"].shape)
        out = np.array(self.caixas, np.float32).T if self.caixas else np.zeros((5, 0), np.float32)
        return [out[None]]


def test_filtro_dos_falsos():
    W, H = 1920, 1080
    assert placas_ia.plausivel(800, 700, 150, 45, 0.8, W, H)
    assert not placas_ia.plausivel(800, 700, 150, 45, 0.35, W, H)          # nota baixa
    assert not placas_ia.plausivel(800, 700, 60, 60, 0.9, W, H)            # quadrada (tela, calculadora)
    assert not placas_ia.plausivel(800, 700, 700, 30, 0.9, W, H)           # comprida demais (letreiro)
    assert not placas_ia.plausivel(100, 100, 900, 200, 0.9, W, H)          # larga e alta demais (tela do celular)
    assert not placas_ia.plausivel(100, 100, 400, 140, 0.9, W, H)          # mais de 12% da altura


def _quadro(fundo: int, tinta: int, texto: str, faixa: bool) -> np.ndarray:
    """1920x1080 com um retângulo de 800x260 px (42% da largura, 24% da altura) e um texto grande dentro."""
    from PIL import Image, ImageDraw, ImageFont

    from cortes_app import config
    im = Image.new("RGB", (1920, 1080), (70, 70, 75))
    d = ImageDraw.Draw(im)
    d.rectangle((500, 400, 1300, 660), fill=(fundo,) * 3, outline=(tinta,) * 3, width=6)
    if faixa:
        d.rectangle((500, 400, 1300, 452), fill=(20, 60, 160))
    f = ImageFont.truetype(str(config.FONTES / "Inter-Bold.otf"), 170)
    d.text((900 - f.getlength(texto) / 2, 440), texto, font=f, fill=(tinta,) * 3)
    return np.array(im)[:, :, ::-1].copy()


def test_placa_grande_perto_da_camera_nao_e_descartada():
    """1.7.4 (crítico visual): o modelo achava a placa grande e o filtro "alta demais" a jogava fora (saía nítida). Agora ela
    vale se tiver letras de placa; o botão de tela, que o modelo também aponta com nota alta, continua de fora."""
    r = min(800 / 1920, 448 / 1080)
    caixa = [900 * r, 530 * r, 800 * r, 260 * r]
    for nota in (0.75, 0.47):
        sess = SessaoFalsa([[*caixa, nota]])
        cx = placas_ia.detectar_quadro(_quadro(240, 18, "FTV1D23", True), sess)
        assert len(cx) == 1 and abs(cx[0][0] - 500) < 2 and abs(cx[0][2] - 800) < 2, nota
        assert placas_ia.detectar_quadro(_quadro(30, 235, "Star 6.3k", False), sess) == [], nota
        assert placas_ia.detectar_quadro(_quadro(240, 240, "", False), sess) == [], nota
    # nota baixa, 2:1 (tela de celular deitada) e o quadro quase inteiro: nem com letras
    for cxa in ([*caixa, 0.35], [900 * r, 530 * r, 520 * r, 260 * r, 0.9], [960 * r, 540 * r, 1900 * r, 600 * r, 0.9]):
        assert placas_ia.detectar_quadro(_quadro(240, 18, "FTV1D23", True), SessaoFalsa([cxa])) == [], cxa


def test_detectar_quadro_volta_para_o_quadro_e_filtra():
    img = np.zeros((1080, 1920, 3), np.uint8)
    r = min(800 / 1920, 448 / 1080)
    sess = SessaoFalsa([
        [400, 300, 62, 19, 0.85],       # placa
        [402, 301, 60, 20, 0.70],       # a mesma (NMS tira)
        [100, 100, 40, 40, 0.90],       # quadrada: falso
        [600, 200, 50, 15, 0.20],       # nota baixa
    ])
    cx = placas_ia.detectar_quadro(img, sess)
    assert sess.formas == [(1, 3, 448, 800)]            # deitado: 800x448
    assert len(cx) == 1
    x, y, w, h, nota = cx[0]
    assert abs(x - (400 - 31) / r) < 1 and abs(w - 62 / r) < 1 and nota == 0.85
    # em pé: entrada 448x800
    sess2 = SessaoFalsa([])
    assert placas_ia.detectar_quadro(np.zeros((1920, 1080, 3), np.uint8), sess2) == []
    assert sess2.formas == [(1, 3, 800, 448)]


def test_folga_e_segurar_quadros():
    x, y, w, h = placas_ia.expandir(0.5, 0.5, 0.1, 0.04)
    assert abs(x - 0.468) < 1e-9 and abs(w - 0.164) < 1e-9 and abs(y - 0.486) < 1e-9 and abs(h - 0.068) < 1e-9  # +32% (1.6.1)
    assert placas_ia.expandir(0.0, 0.98, 0.1, 0.04)[3] <= 0.02 + 1e-9 + 0.04 * 0.35   # não passa da borda
    fps = 30.0
    passo = placas_ia.PASSO_QUADROS / fps
    dets = [{"t": 10 + k * passo, "x": 0.5, "y": 0.6, "w": 0.08, "h": 0.03, "nota": 0.8} for k in range(10)]
    dets.append({"t": 20.0, "x": 0.1, "y": 0.1, "w": 0.08, "h": 0.03, "nota": 0.8})     # solta, mas forte: fica
    dets.append({"t": 30.0, "x": 0.7, "y": 0.2, "w": 0.08, "h": 0.03, "nota": 0.55})    # solta e fraca: falso
    tr = placas_ia.trilhas(dets, fps)
    # 10 seguidas: uma placa só, a caixa segue de uma detecção à outra, com as pontas seguras
    perto = [t for t in tr if t["x"] > 0.4]
    assert len({t["trilha"] for t in perto}) == 1 and all(t["n_placa"] == 10 for t in perto)
    assert min(t["inicio"] for t in perto) <= 10 - 1.5 and max(t["fim"] for t in perto) >= 10 + 9 * passo + 1.5
    assert all(t["fonte"] == "ia" for t in tr)
    sozinha = [t for t in tr if t["x"] < 0.2]                   # solta, mas forte: ±1,75 s
    assert sozinha and min(t["inicio"] for t in sozinha) <= 18.3 and max(t["fim"] for t in sozinha) >= 21.7
    assert not [t for t in tr if 0.6 < t["x"] < 0.8 and t["y"] < 0.3]          # solta e fraca: sai


def test_estimativa_por_minuto():
    assert placas_ia.segundos_por_minuto(None) is None
    assert placas_ia.segundos_por_minuto(100) == 36.0       # 30 fps, 1 a cada 5 quadros = 360 por minuto


def test_instalado_e_conferencia(app_isolado, monkeypatch, tmp_path):
    assert placas_ia.instalado() is None and not placas_ia.ligado({})
    with pytest.raises(ValueError, match="AGPL"):
        placas_ia.baixar("s", aceito=False)
    arq = tmp_path / "x.onnx"
    arq.write_bytes(b"nao e modelo")
    with pytest.raises(ValueError, match="bytes"):
        placas_ia.conferir(arq, "n")
    monkeypatch.setitem(placas_ia.VARIANTES, "n", dict(placas_ia.VARIANTES["n"], tamanho=arq.stat().st_size))
    with pytest.raises(ValueError, match="sha256"):
        placas_ia.conferir(arq, "n")
    # instalado = verificado.json + o arquivo com o tamanho certo
    placas_ia.pasta().mkdir(parents=True)
    alvo = placas_ia.pasta() / placas_ia.VARIANTES["n"]["arquivo"]
    alvo.write_bytes(arq.read_bytes())
    (placas_ia.pasta() / "verificado.json").write_text(json.dumps({"variante": "n", "arquivos": {"n": {"sha256": "ok"}},
                                                                   "ms_por_quadro": {"n": 50}}))
    assert placas_ia.instalado() == "n"
    assert placas_ia.ligado({}) and not placas_ia.ligado({"placas_ia": False})
    e = placas_ia.estado({})
    assert e["instalado"] == "n" and e["segundos_por_minuto"] == 18.0 and "AGPL" in e["aviso"]
    alvo.write_bytes(b"x")                                     # arquivo mexido: não vale mais
    assert placas_ia.instalado() is None
    placas_ia.remover()
    assert not (placas_ia.pasta() / "verificado.json").exists()
    assert config.MODELOS in placas_ia.pasta().parents        # na pasta do app (D:), nunca fora


def test_detector_em_uso(app_isolado, monkeypatch):
    assert placas.detector_em_uso() == "cv"
    monkeypatch.setattr(placas_ia, "instalado", lambda: "s")
    assert placas.detector_em_uso() == "ia-s"
    cfg = config.carregar()
    cfg["placas_ia"] = False
    config.salvar(cfg)
    assert placas.detector_em_uso() == "cv"


def test_solta_e_fraca_sai_e_n_da_placa_toda():
    fps = 30.0
    passo = placas_ia.PASSO_QUADROS / fps
    dets = [{"t": 5 + k * passo, "x": 0.5, "y": 0.6, "w": 0.08, "h": 0.03, "nota": 0.5} for k in range(5)]
    tr = placas_ia.trilhas(dets, fps)
    assert tr and all(t["n_placa"] == 5 for t in tr)            # 5 seguidas (mesmo fracas) = placa
    assert placas_ia.trilhas([{"t": 1.0, "x": 0.5, "y": 0.6, "w": 0.08, "h": 0.03, "nota": 0.6}], fps) == []


def test_rosto_so_derruba_deteccao_fraca():
    fps = 30.0
    passo = placas_ia.PASSO_QUADROS / fps
    perto = lambda nota: [{"t": 5 + k * passo, "x": 0.5, "y": 0.6, "w": 0.08, "h": 0.03, "nota": nota, "rosto": True}
                          for k in range(4)]
    assert placas_ia.trilhas(perto(0.5), fps) == []           # fraca em cima do rosto: bochecha, óculos
    assert placas_ia.trilhas(perto(0.8), fps)                  # forte e repetida, ao lado da cabeça: borra
