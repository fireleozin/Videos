"""Detector de placas melhor (opcional, baixado sob demanda): YOLOv11 treinado para placas (morsetechlab, Hugging Face),
rodando no processador com o onnxruntime. Acha placas pequenas e de longe que o detector simples (placas.py, só
OpenCV) perde, como as do estacionamento.

Licença do modelo: AGPL-3.0. Por isso:
- NUNCA vai no repositório nem no instalador; só é baixado quando a pessoa pede, depois do aviso (AVISO_LICENCA);
- fica na pasta do app (dados/modelos/placas, no D:);
- o arquivo tem de ter o tamanho e o sha256 fixados aqui (os do Hugging Face no commit fixado) e abrir no
  onnxruntime; o que passou fica gravado em verificado.json e é conferido de novo (tamanho) a cada uso.

O filtro dos falsos (tela do celular, calculadora, letreiro) é o mesmo do vlog do dia 14: nota ≥ 0,40, proporção
1,7–6,5, até 45% da largura e 12% da altura do quadro. 1.7.4: a placa GRANDE (perto da câmera) passa desses limites se
tiver formato e letras de placa (GRANDE).
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.request
from pathlib import Path

import numpy as np

from . import config

REPO = "morsetechlab/yolov11-license-plate-detection"
COMMIT = "251a30d7daedca065f56e04b0af04052c907c68f"      # fixado: o arquivo não muda por baixo
VARIANTES = {
    # sha256 e tamanho = os do Hugging Face (X-Linked-Etag / X-Linked-Size) nesse commit
    "n": {"arquivo": "license-plate-finetune-v1n.onnx", "tamanho": 10481682,
          "sha256": "693133a1db97a3ba1e90068986f80afb72c3fcddb681e57181a89a9a3dc351d6",
          "nome": "Rápido (10 MB)"},
    "s": {"arquivo": "license-plate-finetune-v1s.onnx", "tamanho": 37805310,
          "sha256": "301e4239442b3a533c868ad1cc2ec38933e75ca53e5c94c58755cff2cfb294b7",
          "nome": "Caprichado (38 MB)"},
}
PADRAO = "s"          # ver o relatório da 1.6: no estacionamento o "n" perdeu placas que o "s" achou
LICENCA = "AGPL-3.0"
AVISO_LICENCA = ("Licença AGPL-3.0: uso próprio sem problema; se o app for vendido/distribuído, isso exige abrir o "
                 "código. Baixar mesmo assim?")
ENTRADA = (800, 448)      # lado maior x lado menor da imagem que vai ao modelo (letterbox; em pé fica 448x800)
NOTA_MIN = 0.40
PROPORCAO = (1.7, 6.5)
MAX_LARG, MAX_ALT = 0.45, 0.12
# 1.7.4 (crítico visual): o modelo achava a placa grande (parado atrás do carro) e o filtro a descartava por ser "alta
# demais". Só a nota não separa: em close a placa dá 0,46-0,79 e um botão de tela ("Star 6.3k") deu 0,73. Quem decide é o
# formato mais as letras escuras em fundo claro (placas.letras_de_placa)
GRANDE = {"larg": 0.95, "alt": 0.45, "proporcao": (2.2, 4.5)}
PASSO_QUADROS = 5         # detecta a cada 5 quadros...
SEGURA_QUADROS = 14       # ...e segura a caixa 14 quadros para cada lado
FOLGA = (0.32, 0.35)      # a caixa cresce 32% na horizontal (crítico 1.6.1: a beirada escapava) e 35% na vertical
NOTA_FORTE = 0.70         # detecção solta só conta se o modelo tiver muita certeza (senão: 2 seguidas)


def pasta() -> Path:
    return config.MODELOS / "placas"


def _url(v: str) -> str:
    return f"https://huggingface.co/{REPO}/resolve/{COMMIT}/{VARIANTES[v]['arquivo']}"


def _arq(v: str) -> Path:
    return pasta() / VARIANTES[v]["arquivo"]


def _ler_verificado() -> dict:
    try:
        d = json.loads((pasta() / "verificado.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def instalado() -> str | None:
    """Variante baixada e conferida ("n"/"s"), ou None. Confere de novo o tamanho (barato) a cada chamada."""
    d = _ler_verificado()
    for v in (d.get("variante"), PADRAO, "n", "s"):
        if v in VARIANTES and (d.get("arquivos") or {}).get(v):
            arq = _arq(v)
            try:
                if arq.stat().st_size == VARIANTES[v]["tamanho"]:
                    return v
            except OSError:
                continue
    return None


def ligado(cfg: dict | None = None) -> bool:
    """Usar o detector melhor: baixado e ligado em Configurações (padrão: ligado depois de baixar)."""
    cfg = cfg if cfg is not None else config.carregar()
    return bool(cfg.get("placas_ia", True)) and instalado() is not None


# ---------------------------------------------------------------- download (só com o aviso aceito)
_estado = {"baixando": False, "progresso": 0.0, "erro": None, "variante": None}
_trava = threading.Lock()


def estado(cfg: dict | None = None) -> dict:
    v = instalado()
    d = _ler_verificado()
    ms = ((d.get("ms_por_quadro") or {}).get(v) if v else None)
    from . import leve      # 1.6.1 (L3): no modo PC leve o recomendado é o "Rápido" (a pessoa ainda escolhe)
    padrao = "n" if leve.ligado(cfg if cfg is not None else None) else PADRAO
    return {"instalado": v, "ligado": ligado(cfg), "licenca": LICENCA, "aviso": AVISO_LICENCA, "padrao": padrao,
            "variantes": [{"id": k, "nome": x["nome"], "mb": round(x["tamanho"] / 1e6, 1)} for k, x in VARIANTES.items()],
            "ms_por_quadro": ms, "segundos_por_minuto": segundos_por_minuto(ms),
            "baixando": _estado["baixando"], "progresso": round(_estado["progresso"], 3), "erro": _estado["erro"]}


def segundos_por_minuto(ms: float | None, fps: float = 30.0) -> float | None:
    """Tempo do detector por minuto de vídeo (só a inferência; a leitura dos quadros soma um pouco)."""
    if not ms:
        return None
    return round(60 * fps / PASSO_QUADROS * ms / 1000, 1)


def _sha256(arq: Path) -> str:
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def conferir(arq: Path, v: str) -> float:
    """Tamanho, sha256 e o onnxruntime abrindo e rodando o modelo. Devolve os ms por quadro (medidos aqui).
    Levanta ValueError com a mensagem em português se algo não bater."""
    info = VARIANTES[v]
    if arq.stat().st_size != info["tamanho"]:
        raise ValueError(f"O arquivo veio com {arq.stat().st_size} bytes; o certo são {info['tamanho']}.")
    if _sha256(arq) != info["sha256"]:
        raise ValueError("O arquivo baixado não é o esperado (sha256 diferente). Foi apagado.")
    try:
        sess = _sessao(str(arq), novo=True, gpu=False)
        x = np.zeros((1, 3, ENTRADA[1], ENTRADA[0]), np.float32)
        nome = sess.get_inputs()[0].name
        sess.run(None, {nome: x})                       # a 1ª passada aquece
        t0 = time.perf_counter()
        for _ in range(3):
            out = sess.run(None, {nome: x})[0]
        ms = (time.perf_counter() - t0) / 3 * 1000
    except ImportError as e:
        raise ValueError("Falta o onnxruntime no app (rode o instalar.bat de novo).") from e
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"O modelo não abriu no onnxruntime ({e}).") from e
    if out.ndim != 3 or out.shape[1] != 5:
        raise ValueError("O modelo respondeu num formato inesperado.")
    return round(ms, 1)


def baixar(v: str = PADRAO, aceito: bool = False, progresso=None) -> dict:
    """Baixa, confere e registra a variante `v`. Só com o aviso da licença aceito. Bloqueia até terminar."""
    if not aceito:
        raise ValueError(AVISO_LICENCA)
    if v not in VARIANTES:
        raise ValueError("Variante desconhecida.")
    with _trava:
        if _estado["baixando"]:
            raise ValueError("O detector já está sendo baixado.")
        _estado.update(baixando=True, progresso=0.0, erro=None, variante=v)
    destino = _arq(v)
    parcial = destino.with_name(destino.name + ".parcial")
    try:
        pasta().mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(_url(v), headers={"User-Agent": "EstudioDeCortes (detector de placas)"})
        total = VARIANTES[v]["tamanho"]
        lido = 0
        with urllib.request.urlopen(req, timeout=60) as r, open(parcial, "wb") as f:
            while True:
                bloco = r.read(1 << 20)
                if not bloco:
                    break
                lido += len(bloco)
                if lido > total + 1024:
                    raise ValueError("O arquivo veio maior que o esperado. Foi apagado.")
                f.write(bloco)
                _estado["progresso"] = min(lido / total, 1.0)
                if progresso:
                    progresso(_estado["progresso"])
        ms = conferir(parcial, v)
        os.replace(parcial, destino)
        d = _ler_verificado()
        d.setdefault("arquivos", {})[v] = {"sha256": VARIANTES[v]["sha256"], "tamanho": VARIANTES[v]["tamanho"],
                                           "baixado_em": time.time(), "url": _url(v)}
        d.setdefault("ms_por_quadro", {})[v] = ms
        d["variante"] = v
        d["licenca"] = LICENCA
        config.gravar_atomico(pasta() / "verificado.json", json.dumps(d, indent=2))
        _sessoes.clear()
        return estado()
    except Exception as e:  # noqa: BLE001
        msg = str(e) if isinstance(e, ValueError) else f"Não deu para baixar o detector ({type(e).__name__}: {e})."
        _estado["erro"] = msg
        raise ValueError(msg) from e
    finally:
        try:
            parcial.unlink(missing_ok=True)
        except OSError:
            pass
        _estado["baixando"] = False


def baixar_em_segundo_plano(v: str, aceito: bool) -> None:
    if not aceito:
        raise ValueError(AVISO_LICENCA)
    if _estado["baixando"]:
        raise ValueError("O detector já está sendo baixado.")

    def rodar():
        try:
            baixar(v, aceito=True)
        except Exception:  # noqa: BLE001  (o erro fica em _estado["erro"] para a tela mostrar)
            pass
    threading.Thread(target=rodar, daemon=True, name="baixar-detector-placas").start()


def remover() -> None:
    _sessoes.clear()
    for v in VARIANTES:
        try:
            _arq(v).unlink(missing_ok=True)
        except OSError:
            pass
    try:
        (pasta() / "verificado.json").unlink(missing_ok=True)
    except OSError:
        pass


# ---------------------------------------------------------------- detecção
_sessoes: dict = {}


def _sessao(caminho: str, novo: bool = False, gpu: bool | None = None):
    """Sessão do onnxruntime. 1.6.2 (G1): com "Usar a placa de vídeo" ligado (e o DirectML instalado, só no Windows),
    tenta a placa (AMD, NVIDIA ou Intel); qualquer falha volta sozinha para o processador (só fica no log)."""
    from . import placa_video   # noqa: PLC0415
    if gpu is None:
        gpu = placa_video.preparar_import()
    chave = (caminho, bool(gpu))
    if not novo and chave in _sessoes:
        return _sessoes[chave]
    try:
        import onnxruntime as ort   # noqa: PLC0415  (só quando usa: o app abre sem ele)
    except ImportError as e:
        if not gpu:
            raise
        placa_video.registrar_falha("abrir o componente", e)
        placa_video.desfazer_import()
        import onnxruntime as ort   # noqa: PLC0415
        gpu = False
    op = ort.SessionOptions()
    op.log_severity_level = 3
    op.intra_op_num_threads = max(1, (os.cpu_count() or 2) - 1)     # deixa um núcleo para a tela e o resto do PC
    s = None
    if gpu and "DmlExecutionProvider" in ort.get_available_providers():
        try:
            og = ort.SessionOptions()
            og.log_severity_level = 3
            og.enable_mem_pattern = False                           # exigido pelo DirectML
            og.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            s = ort.InferenceSession(caminho, sess_options=og,
                                     providers=["DmlExecutionProvider", "CPUExecutionProvider"])
        except Exception as e:  # noqa: BLE001
            placa_video.registrar_falha("abrir o detector na placa", e)
            s = None
    elif gpu:
        placa_video.registrar_falha("abrir o detector na placa", "DirectML indisponível neste PC")
    if s is None:
        s = ort.InferenceSession(caminho, sess_options=op, providers=["CPUExecutionProvider"])
    if not novo:
        _sessoes[chave] = s
    return s


def _na_placa(sess) -> bool:
    try:
        return "DmlExecutionProvider" in sess.get_providers()
    except Exception:  # noqa: BLE001
        return False


def _rodar(sess, x):
    """sess.run; se a placa falhar no meio, segue no processador (mesmo modelo) sem derrubar o lote."""
    nome = sess.get_inputs()[0].name
    try:
        return sess.run(None, {nome: x})
    except Exception as e:  # noqa: BLE001
        if not _na_placa(sess):
            raise
        from . import placa_video   # noqa: PLC0415
        placa_video.registrar_falha("detectar na placa", e)
        caminho = _caminho_da.get(id(sess))
        cpu = _sessao(caminho, gpu=False) if caminho else None
        if cpu is None:
            raise
        _substituta[id(sess)] = cpu
        return cpu.run(None, {cpu.get_inputs()[0].name: x})


_caminho_da: dict = {}
_substituta: dict = {}


def sessao_atual():
    v = instalado()
    if v is None:
        raise RuntimeError("O detector de placas melhor não está baixado.")
    s = _sessao(str(_arq(v)))
    _caminho_da[id(s)] = str(_arq(v))
    return s


def plausivel(x: float, y: float, w: float, h: float, nota: float, W: int, H: int) -> bool:
    """Os falsos da tela do celular, calculadora e letreiro ficam de fora (pixels do quadro)."""
    return (nota >= NOTA_MIN and PROPORCAO[0] <= w / max(h, 1e-6) <= PROPORCAO[1]
            and w <= MAX_LARG * W and h <= MAX_ALT * H)


def _grande(c: tuple, W: int, H: int) -> bool:
    """Maior que os limites de `plausivel`, mas com formato e nota de placa (falta conferir as letras)."""
    _, _, w, h, nota = c
    g = GRANDE
    return (nota >= NOTA_MIN and (w > MAX_LARG * W or h > MAX_ALT * H) and w <= g["larg"] * W and h <= g["alt"] * H
            and g["proporcao"][0] <= w / max(h, 1e-6) <= g["proporcao"][1])


def _nms(caixas: list, limiar: float = 0.4) -> list:
    caixas = sorted(caixas, key=lambda c: -c[4])
    fica = []
    for c in caixas:
        if all(_iou(c, d) < limiar for d in fica):
            fica.append(c)
    return fica


def _iou(a, b) -> float:
    iw = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    ih = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = iw * ih
    uni = a[2] * a[3] + b[2] * b[3] - inter
    return inter / uni if uni > 0 else 0.0


def detectar_quadro(img: np.ndarray, sess=None, conf: float = 0.30) -> list:
    """Placas num quadro BGR: [(x, y, w, h, nota)] em pixels do quadro, já sem os falsos."""
    import cv2   # noqa: PLC0415
    sess = sess or sessao_atual()
    sess = _substituta.get(id(sess), sess)          # a placa falhou antes: já segue no processador
    H, W = img.shape[:2]
    ew, eh = (ENTRADA[0], ENTRADA[1]) if W >= H else (ENTRADA[1], ENTRADA[0])
    r = min(ew / W, eh / H)
    nw, nh = max(int(W * r), 1), max(int(H * r), 1)
    tela = np.full((eh, ew, 3), 114, np.uint8)
    tela[:nh, :nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    x = tela[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
    out = _rodar(sess, x)[0][0]                                       # 5 x N: cx, cy, w, h, nota
    cx, cy, bw, bh, sc = out
    m = sc > conf
    caixas = [((a - c / 2) / r, (b - d / 2) / r, c / r, d / r, float(s))
              for a, b, c, d, s in zip(cx[m], cy[m], bw[m], bh[m], sc[m])]
    grandes = [c for c in caixas if _grande(c, W, H)]
    if grandes:
        from .placas import letras_de_placa   # noqa: PLC0415
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        grandes = [c for c in _nms(grandes) if letras_de_placa(cinza, c)]
    caixas = [c for c in caixas if plausivel(*c, W, H)] + grandes
    return [(round(c[0], 1), round(c[1], 1), round(c[2], 1), round(c[3], 1), round(c[4], 3)) for c in _nms(caixas)]


def expandir(x: float, y: float, w: float, h: float) -> tuple:
    """Caixa com a folga (32% para os lados, 35% para cima e para baixo, até placas.FOLGA_TETO), dentro do quadro."""
    from .placas import FOLGA_TETO   # noqa: PLC0415
    fx, fy = min(w * FOLGA[0], FOLGA_TETO[0]), min(h * FOLGA[1], FOLGA_TETO[1])
    x0, y0 = max(0.0, x - fx), max(0.0, y - fy)
    x1, y1 = min(1.0, x + w + fx), min(1.0, y + h + fy)
    return x0, y0, x1 - x0, y1 - y0


def trilhas(dets: list, fps: float, passo_q: int = PASSO_QUADROS, segura_q: int = SEGURA_QUADROS,
            max_seguidas: int = 4, seguir=None, cortes=()) -> list:
    """Detecções [{t, x, y, w, h, nota, rosto?}] (frações, sem folga) -> caixas com tempo (placas.montar_trilhas,
    com a folga deste detector e "forte" = NOTA_FORTE). A caixa acompanha a placa de uma detecção à seguinte."""
    from .placas import montar_trilhas   # noqa: PLC0415
    # o modelo é bem mais confiável: 2 seguidas, ou 1 forte (≥ 0,70) longe de rosto
    return montar_trilhas(dets, NOTA_FORTE, segura=segura_q / max(fps, 1.0), expandir=expandir, fonte="ia",
                          min_n=2, min_n_forte=1, solo=NOTA_FORTE, seguir=seguir, cortes=cortes)
