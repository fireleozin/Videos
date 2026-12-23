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

TRAVA = threading.RLock()           # também da limpeza: guardar e apagar nunca se cruzam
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


def _ler_guardados(arq: Path) -> set:
    d = json.loads(arq.read_text(encoding="utf-8"))
    if not isinstance(d, list):
        raise ValueError("lista de guardados inválida")
    return {x for x in d if isinstance(x, str)}


def guardados() -> set:
    """Os itens guardados. Arquivo estragado (queda de energia): vale a cópia de antes. Sem nenhuma das duas, levanta ValueError/OSError
    e quem apaga não apaga nada."""
    arq = _arq_guardados()
    if not arq.exists() and not arq.with_suffix(".bak").exists():
        return set()
    try:
        return _ler_guardados(arq)
    except (OSError, ValueError):
        return _ler_guardados(arq.with_suffix(".bak"))


def _gravar_guardados(g: set) -> None:
    texto = json.dumps(sorted(g), ensure_ascii=False)
    config.gravar_atomico(_arq_guardados(), texto)
    config.gravar_atomico(_arq_guardados().with_suffix(".bak"), texto)


def _guardados_ou_nada() -> set:
    try:
        return guardados()
    except (OSError, ValueError):
        return set()


def guardar(chave: str, ligado: bool) -> None:
    from . import servidor
    tipo, _, did = chave.partition(":")
    d = next((d for d in servidor._downloads_lista() if d["id"] == did and d.get("estado") == "pronto"), None) if tipo == "download" else None
    if not d or d.get("pasta"):
        raise KeyError(chave)
    with TRAVA:
        if not any(p.is_file() for p in (config.DADOS / "downloads" / did).rglob("*")):
            raise KeyError(chave)               # a limpeza levou neste instante
        g = _guardados_ou_nada()
        (g.add if ligado else g.discard)(chave)
        _gravar_guardados(g)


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


def _ler_textos(arq: Path) -> set:
    for n in range(4):                   # antivírus ou o próprio render segurando o arquivo por um instante
        try:
            bruto = arq.read_text(encoding="utf-8")
            break
        except OSError:
            if n == 3:
                raise
            time.sleep(0.15)
    achados: set = set()
    try:
        _colher(json.loads(bruto), achados)
    except ValueError:                   # arquivo estragado: ainda dá para achar os caminhos escritos nele
        for x in re.findall(r'"((?:[^"\\]|\\.)*)"', bruto):
            try:
                _colher(json.loads(f'"{x}"'), achados)
            except ValueError:
                continue
        if arq.name == "lote.json" and not any(os.path.isabs(x) for x in achados):
            raise OSError("lote estragado: não dá para saber o que ele usa") from None
    return achados


def _textos_do_lote(pasta: Path) -> set | None:
    """Todos os textos dos arquivos do lote que dizem o que ele usa (caminhos dos vídeos, da narração, ids de música e de efeito).
    None: não deu para ler agora (quem apaga tem de recusar)."""
    out: set = set()
    for nome in ("lote.json", "plano.json", "narracao.json", "voz_ia.json"):
        arq = pasta / nome
        if not arq.exists():
            continue
        try:
            st = arq.stat()
            chave = (st.st_mtime_ns, st.st_size)
            guardado = _textos.get(str(arq))
            if not guardado or guardado[0] != chave:
                guardado = _textos[str(arq)] = (chave, _ler_textos(arq))
        except OSError:
            return None
        out |= guardado[1]
    return out


def _lotes(cfg: dict) -> list:
    """[{id, nome, textos, livre, vence_em}] pela regra da limpeza. livre = já gerado e parado: perder o original só impede gerar de novo."""
    from . import limpeza
    return [{"id": x["id"], "nome": str(x["dados"].get("nome") or x["id"]), "textos": _textos_do_lote(x["pasta"]),
             "livre": x["vence_em"] is not None, "vence_em": x["vence_em"]} for x in limpeza.lotes_e_usos(cfg)]


def _usam(lotes: list, marcas) -> list:
    ms = {os.path.normcase(str(m)) for m in marcas if m}
    return [x for x in lotes if x["textos"] and ms & x["textos"]]


def _quem_usa(lotes: list, marcas) -> list:
    return [{"id": x["id"], "nome": x["nome"], "livre": x["livre"]} for x in _usam(lotes, marcas)]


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
    out, g, dias = [], _guardados_ou_nada(), float(cfg.get("limpeza_dias", 3))
    for d in servidor._downloads_lista():
        arqs = [Path(a) for a in dict.fromkeys([*(d.get("arquivos") or [d.get("arquivo")]), *(d.get("audios") or [])]) if a and Path(a).is_file()]
        if d.get("estado") != "pronto" or not arqs:
            continue
        chave, do_app = f"download:{d['id']}", not d.get("pasta")
        pasta = config.DADOS / "downloads" / str(d["id"])
        # apagar leva a pasta inteira do download: conta (e procura quem usa) tudo que está nela
        todos = [p for p in pasta.rglob("*") if p.is_file()] if do_app else arqs
        usam = _usam(lotes, [*arqs, *todos])
        some = None
        if do_app and cfg.get("limpeza_ativa", True) and chave not in g and all(x["livre"] for x in usam):
            try:
                falta = (max(x["vence_em"] for x in usam) if usam else pasta.stat().st_mtime + dias * 86400) - time.time()
                some = 0 if falta < 86400 else max(1, round(falta / 86400))
            except OSError:
                pass
        audio = bool(d.get("audio"))
        out.append(_item(chave, "audio" if audio else "video", d.get("titulo"), _PLATAFORMA.get(d.get("plataforma"), "Link"),
                         sum(_tamanho(a) for a in todos), d.get("criado"), _ver(arqs[0]), duracao=d.get("duracao"),
                         n=len(arqs), miniatura_url=None if audio else d.get("miniatura_url"), usado_em=_quem_usa(usam, [*arqs, *todos]),
                         some_em_dias=some, guardado=(chave in g) if do_app else None, acao="apagar" if do_app else "tirar"))
    return out


def _musicas(lotes: list, cfg: dict) -> list:
    from . import musica_yt
    out, padrao = [], os.path.normcase(str(cfg.get("musica_arquivo") or ""))
    for f in musica_yt.listar():
        arq = Path(f.get("arquivo") or "")
        if arq.name and arq.is_file():
            yt = str(f["id"]).startswith("yt_")
            out.append(_item(f"musica:{f['id']}", "audio", f.get("titulo"), "Música do YouTube" if yt else "Música livre", _tamanho(arq),
                             f.get("criado"), _ver(arq, True), duracao=f.get("duracao"), usado_em=_quem_usa(lotes, [f["id"], arq]), padrao=os.path.normcase(str(arq)) == padrao))
    for arq in musica_yt.pasta("audios").glob("*.mp3"):
        if ".parcial" not in arq.name:
            out.append(_item(f"extraido:{arq.name}", "audio", arq.stem.replace("_", " "), "Tirado de um vídeo", _tamanho(arq), arq.stat().st_mtime,
                             "audio", usado_em=_quem_usa(lotes, [arq])))
    return out


def _memes() -> list:
    from . import memes
    out, est = [], memes._ler_estado()           # o estado é lido uma vez só (com centenas de memes, reler a cada um demorava)
    for m in memes.biblioteca()["memes"]:
        b = memes._base(m["id"], est) if m["baixado"] else None
        arq = memes._arquivo(b) if b else None
        if arq:
            orig = memes._original(b) if m["proprio"] else None
            out.append(_item(f"meme:{m['id']}", "meme", m["nome"], "Meme seu" if m["proprio"] else "Lista do app",
                             _tamanho(arq) + (_tamanho(orig) if orig else 0), m.get("baixado_em") or arq.stat().st_mtime, _ver(arq), duracao=m.get("duracao")))
    return out


def _efeitos(lotes: list) -> list:
    from . import efeitos_prontos
    with efeitos_prontos._trava:
        est = efeitos_prontos._ler_estado()["itens"]
    out = []
    for e in efeitos_prontos.itens():
        arq = efeitos_prontos._arquivo(est.get(e["id"], {})) if e["baixado"] else None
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
    lotes = _lotes(cfg)
    itens, falhas = [], []
    for nome, f in (("vídeos e áudios baixados", lambda: _downloads(lotes, cfg)), ("músicas", lambda: _musicas(lotes, cfg)), ("memes", _memes),
                    ("efeitos", lambda: _efeitos(lotes)), ("vozes", lambda: _vozes(lotes))):
        try:
            itens += f()
        except Exception as e:  # noqa: BLE001
            print(f"biblioteca, {nome}: {type(e).__name__}: {e}", flush=True)
            falhas.append(nome)
    itens.sort(key=lambda i: -i["tamanho"])
    try:
        guardados()
    except (OSError, ValueError):
        falhas.append("lista do que você guardou (clique em Guardar de novo no que quiser manter)")
    return {"itens": itens, "falhas": falhas, "lotes_ilegiveis": [x["nome"] for x in lotes if x["textos"] is None], "limpeza_dias": float(cfg.get("limpeza_dias", 3)) if cfg.get("limpeza_ativa", True) else None}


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
    if chave.startswith("voz:"):            # a cópia na ElevenLabs pode demorar; nenhuma limpeza mexe nas vozes
        return _apagar(chave)
    with TRAVA:
        return _apagar(chave)


def _apagar(chave: str) -> dict:
    lista = listar()
    i = next((i for i in lista["itens"] if i["id"] == chave), None)
    if not i:
        raise KeyError(chave)
    so_lista = i["acao"] == "tirar"
    presos = [u["nome"] for u in i["usado_em"] if not u["livre"]]
    if presos and not so_lista:
        raise NaoPode(f"O lote “{presos[0]}” ainda usa este arquivo e não foi gerado. Gere ou apague o lote antes.")
    if lista["lotes_ilegiveis"] and not so_lista:
        raise NaoPode(f"Não consegui conferir agora se o lote “{lista['lotes_ilegiveis'][0]}” usa este arquivo. Tente de novo em instantes; se "
                      "continuar assim, o lote está estragado: apague ele em Meus lotes.")
    tipo, _, x = chave.partition(":")
    aviso = None
    if tipo == "download":
        _apagar_download(x, so_lista)
    elif tipo == "musica":
        from . import musica_yt
        _conferir_solto(caminho(chave))
        musica_yt.apagar(x)
    elif tipo in ("extraido", "fala"):
        p = caminho(chave)
        _conferir_solto(p)
        p.unlink()
    elif tipo == "meme":
        from . import memes
        _conferir_solto(caminho(chave))
        memes.apagar(x) if i["origem"] == "Meme seu" else memes.apagar_arquivo(x)
    elif tipo == "efeito":
        from . import efeitos_prontos
        _conferir_solto(caminho(chave))
        efeitos_prontos.apagar(x)
    elif tipo == "voz":
        from . import voz_clone
        pasta = voz_clone._perfis() / x
        for a in [p for p in pasta.rglob("*") if p.is_file()]:
            _conferir_solto(a)                 # antes de tudo: a cópia na ElevenLabs sai primeiro e não volta
        aviso = voz_clone.apagar_perfil(x).get("aviso")
        if any(p.is_file() for p in pasta.rglob("*")):
            raise NaoPode(f"A voz saiu da lista, mas a gravação continua no PC, aberta em outro programa. Feche e apague a pasta {pasta}.")
    _ocupado["t"] = 0.0
    return {"ok": True, "liberado": 0 if so_lista else i["tamanho"], "aviso": aviso}


def _solto(p: Path) -> bool:
    try:
        os.rename(p, p)                        # no Windows, arquivo aberto não deixa
        return True
    except OSError:
        return False


def _conferir_solto(p: Path) -> None:
    """No Windows, arquivo aberto não sai: descobre ANTES de tirar da lista (senão o item some e o arquivo fica). O tocador da tela acabou
    de parar: espera um pouco ele soltar."""
    for _ in range(8):
        if _solto(p):
            return
        time.sleep(0.25)
    raise NaoPode("O arquivo está aberto (tocando na tela ou em outro programa). Pare e tente de novo.")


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
    with TRAVA:
        g = _guardados_ou_nada()
        if f"download:{did}" in g:
            _gravar_guardados(g - {f"download:{did}"})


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
