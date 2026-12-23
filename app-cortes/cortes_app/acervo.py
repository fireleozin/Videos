"""1.8.0: aba Biblioteca. Junta tudo que foi baixado ou criado e está no PC (vídeos, áudios, memes, efeitos e vozes), com o tamanho, quem usa
e quando some sozinho. Só lê os índices de cada módulo e chama o "apagar" de cada um: nada é apagado por caminho vindo da tela.

Chave de um item: "tipo:id" (download, musica, extraido, meme, efeito, voz, fala). "Guardar": a limpeza automática nunca apaga."""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote

from . import config

_trava = threading.Lock()
_textos: dict = {}            # arquivo json do lote -> ((mtime, tamanho), textos dentro dele)
_ocupado: dict = {"t": 0.0, "r": None}


class NaoPode(Exception):
    """O item não pode sair agora; a mensagem vai para a tela."""


def _tamanho(p: Path) -> int:
    try:
        if p.is_file():
            return p.stat().st_size
    except OSError:
        return 0
    total = 0
    for raiz, _d, arqs in os.walk(p):
        for a in arqs:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                continue
    return total


# ---------------------------------------------------------------- "Guardar"
def _arq_guardados() -> Path:
    return config.DADOS / "guardados.json"


def guardados() -> set:
    try:
        d = json.loads(_arq_guardados().read_text(encoding="utf-8"))
        return {x for x in d if isinstance(x, str)} if isinstance(d, list) else set()
    except FileNotFoundError:
        return set()


def guardar(chave: str, ligado: bool) -> None:
    if not chave.startswith("download:") or not any(i["id"] == chave for i in listar()["itens"]):
        raise KeyError(chave)
    with _trava:
        g = guardados()
        (g.add if ligado else g.discard)(chave)
        config.gravar_atomico(_arq_guardados(), json.dumps(sorted(g), ensure_ascii=False))


# ---------------------------------------------------------------- quem usa
def _colher(x, out: set) -> None:
    if isinstance(x, str):
        if 2 < len(x) < 600:
            out.add(os.path.normcase(x))
    elif isinstance(x, dict):
        for v in x.values():
            _colher(v, out)
    elif isinstance(x, list):
        for v in x:
            _colher(v, out)


def _textos_do_lote(pasta: Path) -> set:
    """Todos os textos dos arquivos do lote que dizem o que ele usa (caminhos dos vídeos, da narração, ids de música e de efeito)."""
    out: set = set()
    for nome in ("lote.json", "plano.json", "narracao.json", "voz_ia.json"):
        arq = pasta / nome
        try:
            st = arq.stat()
        except OSError:
            _textos.pop(str(arq), None)
            continue
        chave = (st.st_mtime_ns, st.st_size)
        guardado = _textos.get(str(arq))
        if not guardado or guardado[0] != chave:
            achados: set = set()
            try:
                _colher(json.loads(arq.read_text(encoding="utf-8")), achados)
            except (OSError, ValueError):
                pass
            guardado = _textos[str(arq)] = (chave, achados)
        out |= guardado[1]
    return out


def _lotes() -> list:
    """[{id, nome, textos, livre}]: livre = pronto e fora da fila (perder o original só impede gerar de novo)."""
    from . import fila, pipeline
    out = []
    for lj in sorted(config.LOTES.glob("*/lote.json")) if config.LOTES.exists() else []:
        lote = lj.parent.name
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        try:
            na_fila = fila.item(lote) is not None
        except Exception:  # noqa: BLE001
            na_fila = False
        out.append({"id": lote, "nome": str(dados.get("nome") or lote), "textos": _textos_do_lote(lj.parent),
                    "livre": pipeline.status_real(lote).get("etapa") == "pronto" and not na_fila})
    return out


def _quem_usa(lotes: list, marcas) -> list:
    ms = {os.path.normcase(str(m)) for m in marcas if m}
    return [{"id": x["id"], "nome": x["nome"], "livre": x["livre"]} for x in lotes if ms & x["textos"]]


# ---------------------------------------------------------------- a lista
def _item(chave: str, tipo: str, nome: str, origem: str, tamanho: int, criado, ver: str | None, **k) -> dict:
    return {"id": chave, "tipo": tipo, "nome": str(nome or "Sem nome"), "origem": origem, "tamanho": int(tamanho or 0),
            "criado": float(criado or 0) or None, "ver": ver, "url": f"/api/acervo/arquivo?id={quote(chave, safe='')}" if ver else None,
            "miniatura_url": None, "duracao": None, "usado_em": [], "some_em_dias": None, "guardado": None, "acao": "apagar", "na_pasta": True, **k}


def _ver(p: Path, musica: bool = False) -> str | None:
    e = p.suffix.lower()
    if e == ".webm":                 # na pasta de músicas é só som; nas outras, vídeo
        return "audio" if musica else "video"
    from .musica_api import TIPOS
    return ("audio" if e in TIPOS else "video" if e in (".mp4", ".m4v", ".mov", ".webm", ".mkv") else
            "imagem" if e in (".png", ".jpg", ".jpeg", ".webp", ".gif") else None)


_PLATAFORMA = {"youtube": "YouTube", "tiktok": "TikTok", "instagram": "Instagram", "twitch": "Twitch", "kick": "Kick", "drive": "Google Drive",
               "facebook": "Facebook"}


def _downloads(lotes: list, cfg: dict) -> list:
    from . import servidor
    out, g, dias = [], guardados(), float(cfg.get("limpeza_dias", 3))
    for d in servidor._downloads_lista():
        arqs = [Path(a) for a in d.get("arquivos") or [d.get("arquivo")] if a and Path(a).is_file()]
        if d.get("estado") != "pronto" or not arqs:
            continue
        chave = f"download:{d['id']}"
        usos = _quem_usa(lotes, arqs)
        do_app = not d.get("pasta")
        some = None
        if do_app and cfg.get("limpeza_ativa", True) and chave not in g and not usos:
            try:
                some = max(0, int((arqs[0].parent.stat().st_mtime + dias * 86400 - time.time()) // 86400))
            except OSError:
                pass
        audio = bool(d.get("audio"))
        ver = _ver(arqs[0])
        out.append(_item(chave, "audio" if audio else "video", d.get("titulo"), _PLATAFORMA.get(d.get("plataforma"), "Link"),
                         sum(_tamanho(a) for a in arqs), d.get("criado"), "audio" if audio and ver else ver, duracao=d.get("duracao"),
                         n=len(arqs), miniatura_url=None if audio else d.get("miniatura_url"), usado_em=usos, some_em_dias=some,
                         guardado=(chave in g) if do_app else None, acao="apagar" if do_app else "tirar"))
    return out


def _musicas(lotes: list) -> list:
    from . import musica_yt
    out = []
    for f in musica_yt.listar():
        arq = Path(f.get("arquivo") or "")
        if arq.name and arq.is_file():
            yt = str(f["id"]).startswith("yt_")
            out.append(_item(f"musica:{f['id']}", "audio", f.get("titulo"), "Música do YouTube" if yt else "Música livre", _tamanho(arq),
                             f.get("criado"), _ver(arq, True), duracao=f.get("duracao"), usado_em=_quem_usa(lotes, [f["id"], arq])))
    for arq in musica_yt.pasta("audios").glob("*.mp3"):
        if ".parcial" not in arq.name:
            out.append(_item(f"extraido:{arq.name}", "audio", arq.stem.replace("_", " "), "Tirado de um vídeo", _tamanho(arq), arq.stat().st_mtime,
                             "audio", usado_em=_quem_usa(lotes, [arq])))
    return out


def _memes() -> list:
    from . import memes
    out = []
    for m in memes.biblioteca()["memes"]:
        arq = memes.caminho_arquivo(m["id"]) if m["baixado"] else None
        if arq:
            orig = memes.caminho_arquivo(m["id"], original=True) if m["proprio"] else None
            out.append(_item(f"meme:{m['id']}", "meme", m["nome"], "Meme seu" if m["proprio"] else "Lista do app",
                             _tamanho(arq) + (_tamanho(orig) if orig else 0), m.get("baixado_em") or arq.stat().st_mtime, _ver(arq), duracao=m.get("duracao")))
    return out


def _efeitos(lotes: list) -> list:
    from . import efeitos_prontos
    out = []
    for e in efeitos_prontos.itens():
        arq = efeitos_prontos.caminho_arquivo(e["id"]) if e["baixado"] else None
        if arq:
            out.append(_item(f"efeito:{e['id']}", "efeito", e["nome"], "Pacote importado" if e["proprio"] else "Lista do app", _tamanho(arq),
                             arq.stat().st_mtime, _ver(arq), duracao=e.get("duracao"), usado_em=_quem_usa(lotes, [e["id"]])))
    return out


def _id_fala(caminho: str) -> str:
    return hashlib.sha1(os.path.normcase(caminho).encode("utf-8")).hexdigest()[:16]


def _falas_no_disco() -> dict:
    """{id: (caminho, registro)} das falas que o app gerou e ainda existem (a lista é a do registro do app)."""
    from . import voz_clone
    out = {}
    for r in voz_clone.registro(100000):
        if r.get("acao") == "gerado" and isinstance(r.get("arquivo"), str) and Path(r["arquivo"]).is_file():
            out.setdefault(_id_fala(r["arquivo"]), (Path(r["arquivo"]), r))
    return out


def _vozes(lotes: list) -> list:
    from . import voz_clone
    out = []
    for p in voz_clone.perfis():
        pasta = voz_clone._perfis() / p["id"]
        out.append(_item(f"voz:{p['id']}", "voz", p["nome"], "Voz clonada", _tamanho(pasta), p["criado"], "audio", duracao=p.get("duracao"),
                         nuvem=bool(p.get("elevenlabs"))))
    for fid, (arq, r) in _falas_no_disco().items():
        out.append(_item(f"fala:{fid}", "voz", str(r.get("texto") or arq.stem)[:120], f"Fala de {r.get('nome') or 'voz clonada'}", _tamanho(arq),
                         arq.stat().st_mtime, _ver(arq), duracao=r.get("duracao"), usado_em=_quem_usa(lotes, [arq])))
    return out


def listar() -> dict:
    """{itens, falhas}: um tipo que não abre não esconde os outros."""
    cfg = config.carregar()
    lotes = _lotes()
    itens, falhas = [], []
    for nome, f in (("vídeos e áudios baixados", lambda: _downloads(lotes, cfg)), ("músicas", lambda: _musicas(lotes)), ("memes", _memes),
                    ("efeitos", lambda: _efeitos(lotes)), ("vozes", lambda: _vozes(lotes))):
        try:
            itens += f()
        except Exception as e:  # noqa: BLE001
            print(f"biblioteca, {nome}: {type(e).__name__}: {e}", flush=True)
            falhas.append(nome)
    itens.sort(key=lambda i: -i["tamanho"])
    return {"itens": itens, "falhas": falhas, "limpeza_dias": float(cfg.get("limpeza_dias", 3)) if cfg.get("limpeza_ativa", True) else None}


# ---------------------------------------------------------------- um item
def caminho(chave: str) -> Path:
    """O arquivo do item, achado pelo índice de cada módulo (a tela só manda a chave)."""
    tipo, _, x = str(chave).partition(":")
    p = None
    if tipo == "download":
        from . import servidor
        d = next((d for d in servidor._downloads_lista() if d["id"] == x and d.get("estado") == "pronto"), None)
        p = Path(d["arquivo"]) if d and d.get("arquivo") else None
    elif tipo == "musica":
        from . import musica_yt
        f = musica_yt.faixa(x)
        p = Path(f["arquivo"]) if f and f.get("arquivo") else None
    elif tipo == "extraido" and re.fullmatch(r"[^\\/:*?\"<>|\x00-\x1f]{1,200}\.mp3", x) and not x.startswith("."):
        from . import musica_yt
        p = musica_yt.pasta("audios") / x
    elif tipo == "meme":
        from . import memes
        p = memes.caminho_arquivo(x) if memes.id_valido(x) else None
    elif tipo == "efeito":
        from . import efeitos_prontos
        p = efeitos_prontos.caminho_arquivo(x)
    elif tipo == "voz":
        from . import voz_clone
        p = voz_clone._perfis() / x / "referencia.wav" if voz_clone._id_valido(x) else None
    elif tipo == "fala":
        p = (_falas_no_disco().get(x) or (None,))[0]
    if not p or not p.is_file():
        raise KeyError(chave)
    return p


def apagar(chave: str) -> dict:
    """Apaga do PC (ou tira da lista, se o arquivo está na pasta da pessoa). Lote que ainda vai usar o arquivo impede."""
    i = next((i for i in listar()["itens"] if i["id"] == chave), None)
    if not i:
        raise KeyError(chave)
    presos = [u["nome"] for u in i["usado_em"] if not u["livre"]]
    if presos and i["acao"] == "apagar":
        raise NaoPode(f"O lote “{presos[0]}” ainda usa este arquivo e não foi gerado. Gere ou apague o lote antes.")
    tipo, _, x = chave.partition(":")
    aviso = None
    if tipo == "download":
        aviso = _apagar_download(x, i["acao"] == "tirar")
    elif tipo == "musica":
        from . import musica_yt
        musica_yt.apagar(x)
    elif tipo in ("extraido", "fala"):
        try:
            caminho(chave).unlink()
        except PermissionError:
            raise NaoPode("O arquivo está aberto (tocando na tela ou em outro programa). Pare e tente de novo.") from None
    elif tipo == "meme":
        from . import memes
        arq = memes.caminho_arquivo(x)
        if arq:
            _conferir_solto(arq)
        memes.apagar(x) if i["origem"] == "Meme seu" else memes.apagar_arquivo(x)
    elif tipo == "efeito":
        from . import efeitos_prontos
        _conferir_solto(caminho(chave))
        efeitos_prontos.apagar(x)
    elif tipo == "voz":
        from . import voz_clone
        aviso = voz_clone.apagar_perfil(x).get("aviso")
    _ocupado["t"] = 0.0
    return {"ok": True, "liberado": 0 if i["acao"] == "tirar" else i["tamanho"], "aviso": aviso}


def _conferir_solto(p: Path) -> None:
    """No Windows, arquivo aberto não sai: descobre ANTES de tirar da lista (senão o item some e o arquivo fica)."""
    if os.name != "nt":
        return
    try:
        os.rename(p, p)
    except OSError:
        raise NaoPode("O arquivo está aberto (tocando na tela ou em outro programa). Pare e tente de novo.") from None


def _apagar_download(did: str, so_lista: bool) -> None:
    import shutil
    from . import servidor
    pasta = config.DADOS / "downloads" / did
    if not re.fullmatch(r"[\w\-]{1,40}", did):
        raise KeyError(did)
    if not so_lista:
        for a in [p for p in pasta.rglob("*") if p.is_file()]:
            _conferir_solto(a)
    shutil.rmtree(pasta, ignore_errors=True)          # pasta da pessoa: aqui dentro só há a miniatura
    if not so_lista and any(p.is_file() for p in pasta.rglob("*")):
        raise NaoPode("Um arquivo está aberto em outro programa e não saiu. Feche e tente de novo.")
    with servidor._dl_trava:
        servidor._dl_carregar()
        servidor._dl_estado.pop(did, None)
        servidor._dl_salvar()
    with _trava:
        g = guardados()
        if f"download:{did}" in g:
            config.gravar_atomico(_arq_guardados(), json.dumps(sorted(g - {f"download:{did}"}), ensure_ascii=False))


# ---------------------------------------------------------------- o que mais ocupa
def ocupacao() -> dict:
    """Para onde foi o disco: partes da pasta de dados, da maior para a menor (vale 2 min; somar pasta grande demora)."""
    if _ocupado["r"] and time.time() - _ocupado["t"] < 120:
        return _ocupado["r"]
    d = config.DADOS
    partes = [("Lotes: vídeos prontos, originais e prévias", [config.LOTES], "/lotes"),
              ("Vídeos e áudios baixados", [d / "downloads", d / "uploads"], "/biblioteca"),
              ("Músicas, memes e efeitos", [d / "musicas", d / "memes", d / "efeitos_prontos"], "/biblioteca"),
              ("Vozes e programas de voz", [d / "voz"], "/voz"),
              ("Modelos que ouvem e enxergam os vídeos", [config.MODELOS], None)]
    out, soma = [], 0
    for nome, ps, para in partes:
        n = sum(_tamanho(p) for p in ps if p.exists())
        soma += n
        out.append({"nome": nome, "tamanho": n, "para": para})
    total = _tamanho(d)
    out.append({"nome": "Outros arquivos do app", "tamanho": max(0, total - soma), "para": None})
    out.sort(key=lambda x: -x["tamanho"])
    _ocupado.update(t=time.time(), r={"total": total, "partes": [x for x in out if x["tamanho"] > 0]})
    return _ocupado["r"]
