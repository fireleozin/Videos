"""Vistas da GoPro lembradas por canal e câmera (1.4.1).

A GoPro fica presa no mesmo lugar do carro: o recorte da "estrada" e do "interior" escolhido num lote serve para os
próximos. Ao salvar as vistas de um lote (editor_api), elas ficam guardadas para (canal, câmera); um lote novo do
mesmo canal com vídeo da mesma câmera já começa com elas ("usar as vistas da última vez"). A pessoa troca no lote
quando quiser, e o Estúdio pode desligar com `opcoes.vistas_ultima_vez: false`.

Câmera = modelo/firmware lido do arquivo (ex.: "GoPro HD8" da HERO8 Black); número de série quando o arquivo traz.
Guardado em dados/vistas_canal.json (só caminhos de vídeos do próprio PC; nunca vai para o GitHub).
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import config, midia

ARQ = "vistas_canal.json"


def _arq() -> Path:
    return config.DADOS / ARQ


def _ler() -> dict:
    try:
        d = json.loads(_arq().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def camera(caminho: str) -> str:
    """Identificação da câmera do arquivo: "GoPro HD8", "GoPro HD8 C3441...", "Samsung SM-S928B" ou "desconhecida"."""
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json",
                         str(caminho)], timeout=60)
        d = json.loads(r.stdout or b"{}")
    except Exception:  # noqa: BLE001
        return "desconhecida"
    tags = {}
    for bloco in [d.get("format") or {}] + list(d.get("streams") or []):
        for k, v in (bloco.get("tags") or {}).items():
            tags.setdefault(str(k).lower(), str(v))
    fw = tags.get("firmware", "")
    if fw:
        m = re.match(r"([A-Z]{1,3}\d{1,2})", fw)
        serie = tags.get("camera serial number") or tags.get("serial") or ""
        return ("GoPro " + (m.group(1) if m else fw[:8]) + (f" {serie[:20]}" if serie else "")).strip()
    if "gopro" in " ".join(tags.values()).lower():
        return "GoPro"
    marca = tags.get("com.android.manufacturer") or tags.get("make") or tags.get("com.apple.quicktime.make") or ""
    modelo = tags.get("com.android.model") or tags.get("model") or tags.get("com.apple.quicktime.model") or ""
    nome = f"{marca} {modelo}".strip()
    return nome[:60] or "desconhecida"


def lembrar(canal: str, dados: dict, vistas: dict) -> int:
    """Guarda as vistas do lote para (canal, câmera de cada vídeo usado). Devolve quantas câmeras foram gravadas."""
    if not isinstance(vistas, dict) or not vistas:
        return 0
    por_video = {v.get("id"): v for v in dados.get("videos") or [] if isinstance(v, dict)}
    grupos: dict = {}
    for nome, vs in vistas.items():
        if not isinstance(vs, dict) or not vs.get("caminho"):
            continue
        v = por_video.get(vs.get("video")) or {}
        cam = camera(vs.get("caminho") or v.get("caminho") or "")
        grupos.setdefault(cam, {})[nome] = {k: vs.get(k) for k in ("caminho", "tempo", "x", "y", "w", "h")}
    if not grupos:
        return 0
    with config.trava(_arq()):
        mem = _ler()
        for cam, vs in grupos.items():
            mem[f"{canal or _padrao()}|{cam}"] = {"vistas": vs, "quando": time.time()}
        config.gravar_atomico(_arq(), json.dumps(mem, ensure_ascii=False, indent=1))
    return len(grupos)


def _padrao() -> str:
    from . import canais
    return canais.canal_legado(config.carregar())


def ultimas(canal: str, cam: str) -> dict | None:
    """As vistas guardadas para (canal, câmera), só as que ainda têm o vídeo de referência no PC."""
    item = _ler().get(f"{canal or _padrao()}|{cam}")
    if not isinstance(item, dict):
        return None
    out = {nome: v for nome, v in (item.get("vistas") or {}).items()
           if isinstance(v, dict) and v.get("caminho") and Path(v["caminho"]).exists()}
    return out or None


def aplicar_no_lote(dados: dict) -> bool:
    """Lote sem vistas próprias: usa as da última vez (mesmo canal e câmera do 1º vídeo deitado). Grava no `dados`
    (o chamador grava o lote.json). Devolve True se aplicou."""
    if isinstance(dados.get("vistas_gopro"), dict) and dados["vistas_gopro"]:
        return False
    if (dados.get("opcoes") or {}).get("vistas_ultima_vez") is False:
        return False
    from . import canais
    canal = canais.canal_do_lote(dados, config.carregar())
    for v in dados.get("videos") or []:
        if v.get("vertical") or not v.get("caminho"):
            continue
        cam = camera(v["caminho"])
        vs = ultimas(canal, cam)
        if vs:
            # o quadro de referência é o do lote antigo (o vídeo dele): "video" fica vazio e a tela mostra a origem
            ref = {nome: dict(x, video=None, de_outro_lote=True) for nome, x in vs.items()}
            dados["vistas_gopro"] = ref
            dados["vistas_origem"] = {"de": "ultima_vez", "camera": cam}
            return True
    return False
