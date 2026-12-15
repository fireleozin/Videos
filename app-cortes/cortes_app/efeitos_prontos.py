"""Biblioteca de "efeitos prontos": sons, overlays, transições e elementos grátis (Mixkit Free e Freesound CC0) e
os packs próprios que a pessoa importar (um .zip ou uma pasta com arquivos que ela já tem).

- A lista do repositório (efeitos_prontos/lista.json) só tem links, etiquetas, licença e crédito. Os arquivos são
  baixados SOB DEMANDA no PC de cada pessoa, em dados/efeitos_prontos/arquivos (no D:, como tudo do app), e NUNCA
  vão para o repositório (as licenças proíbem redistribuir o arquivo solto).
- Todo arquivo que chega (download ou pack) passa pela conferência de segurança (seguranca_midia.conferir):
  domínio oficial (só os hosts da lista, só https, sem redirecionar para fora), tipo declarado, tipo real pelos
  primeiros bytes, ffprobe, nada grudado no fim, tamanho, sha256 e, no Windows, o Windows Defender. Reprovado é
  apagado na hora. O sha256 aprovado fica gravado: o próximo download da mesma URL tem de ser idêntico.
- Item da lista começa "a_conferir" (a dona olha a licença na página e aprova). Pack próprio entra aprovado.
- O app nunca baixa nem indica material pirata: pack é só o que a pessoa já tem no PC.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
import uuid
import zipfile
from collections import deque
from pathlib import Path
from urllib.parse import urlparse

from . import config
from . import seguranca_midia as seg
from .memes import ArquivoPreso, _apagar_se_der, _com_tentativas

CATEGORIAS = ("sons", "overlays", "transicoes", "elementos")
TIPO_PARA_CATEGORIA = {"som": "sons", "overlay": "overlays", "transicao": "transicoes", "elemento": "elementos"}
CATEGORIA_PARA_TIPO = {v: k for k, v in TIPO_PARA_CATEGORIA.items()}
STATUS = ("a_conferir", "aprovado", "fora")
_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")
LIMITE_ZIP_TOTAL = 2 * 1024 ** 3              # 2 GB descompactado
LIMITE_ZIP_ARQUIVOS = 500
TAXA_BOMBA = 200                              # arquivo que descompacta mais de 200x é "bomba de zip"
NAO_MIDIA_IGNORAR = re.compile(r"(^|/)(__MACOSX/|\.DS_Store$|Thumbs\.db$|desktop\.ini$)", re.I)
TEXTO_LICENCA = re.compile(r"(licen|license|credit|credito|crédito|leia|readme|terms|termos)", re.I)
UA = "EstudioDeCortes/1.5 (efeitos prontos)"


# ---------------------------------------------------------------- pastas
def pasta() -> Path:
    return config.DADOS / "efeitos_prontos"


def pasta_arquivos() -> Path:
    return pasta() / "arquivos"


def _pasta_tmp() -> Path:
    return pasta() / "tmp"


def _arq_estado() -> Path:
    return pasta() / "estado.json"


def _arq_lista() -> Path:
    return config.BASE / "efeitos_prontos" / "lista.json"


def id_valido(eid: str) -> bool:
    return bool(_ID.fullmatch(eid or ""))


# ---------------------------------------------------------------- lista do repositório
_cache_lista: dict = {"mtime": None, "dados": None}


def lista_repo() -> dict:
    arq = _arq_lista()
    try:
        mt = arq.stat().st_mtime
    except OSError:
        return {"itens": [], "seguranca": {"hosts_permitidos": []}, "fontes": {}}
    if _cache_lista["mtime"] != mt:
        try:
            _cache_lista["dados"] = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache_lista["dados"] = {"itens": [], "seguranca": {"hosts_permitidos": []}, "fontes": {}}
        _cache_lista["mtime"] = mt
    return _cache_lista["dados"]


def hosts_permitidos() -> set:
    return {str(h).lower() for h in (lista_repo().get("seguranca") or {}).get("hosts_permitidos") or []}


def _itens_repo() -> dict:
    return {i["id"]: i for i in lista_repo().get("itens") or [] if isinstance(i, dict) and id_valido(i.get("id", ""))}


# ---------------------------------------------------------------- estado local
_trava = threading.RLock()


def _ler_estado() -> dict:
    try:
        d = json.loads(_arq_estado().read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError):
        # estado estragado (queda de energia): guarda a cópia e começa de novo (os arquivos baixados continuam;
        # sem o estado eles só precisam ser baixados/conferidos de novo)
        try:
            _arq_estado().replace(_arq_estado().with_name(f"estado.estragado.{int(time.time())}.json"))
        except OSError:
            pass
        d = {}
    for k in ("itens", "hashes", "packs"):
        if not isinstance(d.get(k), dict):
            d[k] = {}
    return d


def _gravar_estado(est: dict) -> None:
    config.gravar_atomico(_arq_estado(), json.dumps(est, ensure_ascii=False, indent=1))


def _mudar(eid: str, **campos) -> dict:
    with _trava:
        est = _ler_estado()
        e = est["itens"].setdefault(eid, {})
        for k, v in campos.items():
            if v is None:
                e.pop(k, None)
            else:
                e[k] = v
        _gravar_estado(est)
        return e


# ---------------------------------------------------------------- itens para a tela
def _url_escolhida(item: dict) -> tuple:
    """(url, tamanho esperado): vídeo usa a versão leve (720p, ~5 MB) quando existe; som, o arquivo único."""
    if item.get("tipo") != "som" and item.get("url_download_leve"):
        return item["url_download_leve"], item.get("tamanho_bytes_leve")
    return item.get("url_download"), item.get("tamanho_bytes")


def _arquivo(e: dict) -> Path | None:
    nome = e.get("arquivo")
    if not isinstance(nome, str) or not re.fullmatch(r"[A-Za-z0-9_\-]{1,80}\.[a-z0-9]{2,5}", nome):
        return None
    p = pasta_arquivos() / nome
    return p if p.is_file() else None


def _para_tela(base: dict, e: dict, fila_ids: list, atual: str | None) -> dict:
    eid = base["id"]
    arq = _arquivo(e)
    url, tam = _url_escolhida(base) if base.get("fonte") != "pack" else (None, e.get("tamanho"))
    baixando = "baixando" if atual == eid else ("fila" if eid in fila_ids else None)
    proprio = base.get("fonte") == "pack"
    aplicar = base.get("aplicar") or {}
    seguranca = None
    if e.get("sha256"):
        seguranca = {"sha256": e["sha256"], "tamanho": e.get("tamanho"), "tipo_real": e.get("tipo_real"),
                     "antivirus": e.get("antivirus") or "não verificado", "conferido_em": e.get("conferido_em"),
                     "hash_da_lista": bool(e.get("hash_da_lista")), "host": e.get("host")}
    return {
        "id": eid, "nome": e.get("nome") if proprio and e.get("nome") else base.get("nome", eid),
        "categoria": e.get("categoria") if proprio and e.get("categoria") in CATEGORIAS
        else TIPO_PARA_CATEGORIA.get(base.get("tipo"), "elementos"),
        "fonte": base.get("fonte", ""), "fonte_nome": base.get("fonte_nome") or
        ((lista_repo().get("fontes") or {}).get(base.get("fonte", ""), {}) or {}).get("nome", base.get("fonte", "")),
        "proprio": proprio, "pack": base.get("pack"),
        "url_pagina": base.get("url_pagina"), "host": urlparse(url).hostname if url else None,
        "licenca": base.get("licenca", ""), "licenca_url": base.get("licenca_url"),
        "atribuicao_obrigatoria": bool(base.get("atribuicao_obrigatoria")), "credito": e.get("credito", base.get("credito")),
        "autor": base.get("autor"), "etiquetas": list(base.get("etiquetas") or []),
        "duracao": e.get("duracao") or base.get("duracao_s"), "resolucao": base.get("resolucao_leve") if
        base.get("url_download_leve") and base.get("tipo") != "som" else base.get("resolucao"),
        "orientacao": base.get("orientacao"), "fundo": base.get("fundo"), "tem_audio": bool(base.get("tem_audio")),
        "modo": e.get("modo") or aplicar.get("modo") or ("som" if base.get("tipo") == "som" else "screen"),
        "dica": aplicar.get("texto", ""), "tamanho_bytes": tam,
        "status": e.get("status") if e.get("status") in STATUS else ("aprovado" if proprio else "a_conferir"),
        "baixado": bool(arq), "baixando": baixando, "erro": e.get("erro"),
        "arquivo_url": f"/api/efeitos_prontos/{eid}/arquivo?v={int(e.get('baixado_em') or 0)}" if arq else None,
        "seguranca": seguranca,
    }


def _bases(est: dict) -> list:
    """Itens da lista + os dos packs (que só existem no estado)."""
    out = list(_itens_repo().values())
    for eid, e in est["itens"].items():
        if isinstance(e, dict) and e.get("fonte") == "pack" and id_valido(eid):
            out.append({"id": eid, "fonte": "pack", "fonte_nome": "Pack seu", "tipo": CATEGORIA_PARA_TIPO.get(
                e.get("categoria"), "elemento"), "nome": e.get("nome") or eid, "pack": e.get("pack_nome"),
                "licenca": e.get("licenca") or "Arquivo seu (pack importado)", "licenca_url": None,
                "atribuicao_obrigatoria": False, "credito": e.get("credito") or "", "etiquetas": e.get("etiquetas") or [],
                "duracao_s": e.get("duracao"), "resolucao": e.get("resolucao"), "orientacao": e.get("orientacao"),
                "fundo": e.get("fundo"), "tem_audio": bool(e.get("tem_audio")),
                "aplicar": {"modo": e.get("modo") or "screen", "texto": e.get("dica") or ""}})
    return out


def itens() -> list:
    with _trava:
        est = _ler_estado()
    fila_ids, atual = list(_fila), _atual[0]
    return [_para_tela(b, est["itens"].get(b["id"], {}), fila_ids, atual) for b in _bases(est)]


def um(eid: str) -> dict | None:
    return next((i for i in itens() if i["id"] == eid), None)


def biblioteca() -> dict:
    with _trava:
        est = _ler_estado()
    packs = [{"id": k, **v} for k, v in est["packs"].items() if isinstance(v, dict)]
    return {"itens": itens(), "fila": estado_fila(), "pasta": str(pasta()), "categorias": list(CATEGORIAS),
            "hosts": sorted(hosts_permitidos()), "packs": sorted(packs, key=lambda p: -(p.get("importado_em") or 0)),
            "defender": os.name == "nt" and seg._mpcmdrun() is not None}


def caminho_arquivo(eid: str) -> Path | None:
    if not id_valido(eid):
        return None
    with _trava:
        est = _ler_estado()
    return _arquivo(est["itens"].get(eid, {}))


def usavel(eid: str) -> dict | None:
    """Item pronto para entrar num corte: baixado/importado, conferido e não "fora". {..., caminho}."""
    i = um(eid) if id_valido(eid) else None
    if not i or not i["baixado"] or i["status"] == "fora":
        return None
    p = caminho_arquivo(eid)
    return dict(i, caminho=str(p)) if p else None


# ---------------------------------------------------------------- para o editor da 1.6 (editor_render.py)
def caminho_local(eid: str) -> str | None:
    """Arquivo pronto para usar (baixado/importado, conferido e não "fora"), ou None."""
    i = usavel(eid)
    return i["caminho"] if i else None


def listar() -> list:
    """Itens usáveis para o editor: [{id, nome, tipo (som|overlay|transicao|elemento), modo, aplicar, duracao,
    etiquetas, caminho, status}] (só os baixados e que não estão "fora")."""
    out = []
    for i in itens():
        if not i["baixado"] or i["status"] == "fora":
            continue
        p = caminho_arquivo(i["id"])
        if p:
            out.append({"id": i["id"], "nome": i["nome"], "tipo": CATEGORIA_PARA_TIPO.get(i["categoria"], "elemento"),
                        "modo": i["modo"], "aplicar": {"modo": i["modo"]}, "duracao": i["duracao"],
                        "etiquetas": i["etiquetas"], "caminho": str(p), "status": i["status"]})
    return out


def editar(eid: str, d: dict) -> dict:
    if not isinstance(d, dict):
        raise ValueError("Dados inválidos.")
    atual = um(eid)
    if not atual:
        raise KeyError(eid)
    campos = {}
    if "status" in d:
        if d["status"] not in STATUS:
            raise ValueError("Situação inválida.")
        campos["status"] = d["status"]
    if atual["proprio"]:
        if "nome" in d:
            nome = str(d["nome"] or "").strip()[:80]
            if not nome:
                raise ValueError("Dê um nome ao efeito.")
            campos["nome"] = nome
        if "categoria" in d:
            if d["categoria"] not in CATEGORIAS:
                raise ValueError("Categoria inválida.")
            campos["categoria"] = d["categoria"]
        if "credito" in d:
            campos["credito"] = str(d["credito"] or "").strip()[:300]
    _mudar(eid, **campos)
    return um(eid)


def apagar(eid: str) -> dict | None:
    """Pack: apaga o item e o arquivo. Item da lista: apaga só o arquivo baixado (o item continua na lista)."""
    atual = um(eid)
    if not atual:
        raise KeyError(eid)
    tirar_da_fila(eid)
    with _trava:
        est = _ler_estado()
        e = est["itens"].get(eid, {})
        p = _arquivo(e)
        if p:
            _com_tentativas(lambda: p.unlink(missing_ok=True))
        if atual["proprio"]:
            est["itens"].pop(eid, None)
        else:
            for k in ("arquivo", "sha256", "tamanho", "tipo_real", "antivirus", "conferido_em", "baixado_em", "erro",
                      "duracao", "hash_da_lista", "host"):
                e.pop(k, None)
        _gravar_estado(est)
    return None if atual["proprio"] else um(eid)


# ---------------------------------------------------------------- download (só https, só os hosts da lista)

def _abrir(url: str, timeout: float = 30.0):
    """Abre a URL seguindo redirecionamento SÓ para os hosts permitidos (https). Devolve a resposta."""
    import urllib.request

    hosts = hosts_permitidos()

    class SoHostsDaLista(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            u = urlparse(newurl)
            if u.scheme != "https" or (u.hostname or "").lower() not in hosts:
                raise seg.Reprovado(f"o site redirecionou para outro endereço ({u.hostname or '?'})")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(SoHostsDaLista())
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    return opener.open(req, timeout=timeout)


def conferir_url(url: str) -> str:
    """Só https e só os hosts oficiais da lista. Devolve o host."""
    u = urlparse(str(url or ""))
    host = (u.hostname or "").lower()
    if u.scheme != "https":
        raise seg.Reprovado("o link não é https")
    if host not in hosts_permitidos():
        raise seg.Reprovado(f"o site {host or '?'} não está na lista de sites oficiais")
    if u.username or u.password or (u.port not in (None, 443)):
        raise seg.Reprovado("o link tem usuário, senha ou porta estranha")
    ext = Path(u.path).suffix.lower()
    if ext not in seg.EXTENSOES:
        raise seg.Reprovado(f"o link não é de um arquivo de mídia ({ext or 'sem extensão'})")
    return host


def _baixar_para(url: str, destino: Path, limite: int) -> dict:
    """Baixa em blocos para `destino` (tmp). Confere host final, Content-Type e tamanho durante o download."""
    conferir_url(url)
    with _abrir(url) as r:
        final = r.geturl() if hasattr(r, "geturl") else url
        uf = urlparse(final)
        if uf.scheme != "https" or (uf.hostname or "").lower() not in hosts_permitidos():
            raise seg.Reprovado(f"o download veio de outro endereço ({uf.hostname or '?'})")
        ctype = str(r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if not ctype.startswith(("video/", "audio/", "image/")):
            raise seg.Reprovado(f"o site mandou um arquivo que não é mídia ({ctype or 'sem tipo'})")
        cl = r.headers.get("Content-Length")
        if cl and str(cl).isdigit() and int(cl) > limite:
            raise seg.Reprovado("o arquivo é grande demais")
        total = 0
        with open(destino, "wb") as f:
            while True:
                bloco = r.read(1 << 20)
                if not bloco:
                    break
                total += len(bloco)
                if total > limite:
                    raise seg.Reprovado("o arquivo é grande demais")
                f.write(bloco)
                if _parar.is_set():
                    raise InterruptedError
        if cl and str(cl).isdigit() and total != int(cl):
            raise seg.Reprovado("o download veio incompleto")
    return {"content_type": ctype, "host": (uf.hostname or "").lower()}


def baixar(eid: str, escanear=None) -> dict:
    """Baixa e confere um item da lista. Aprovado: vai para arquivos/ e grava sha256/tamanho. Reprovado: apaga."""
    base = _itens_repo().get(eid)
    if not base:
        raise KeyError(eid)
    url, tam_esperado = _url_escolhida(base)
    ext = Path(urlparse(url or "").path).suffix.lower()
    trilha = "audio" if base.get("tipo") == "som" else "video"
    with _trava:
        est = _ler_estado()
    conf = base.get("conferencia") or {}
    sha_lista = conf.get("sha256") if conf.get("url") == url else None
    pino = (est["hashes"].get(url) or {}).get("sha256")
    sha_esperado = sha_lista or pino
    _pasta_tmp().mkdir(parents=True, exist_ok=True)
    tmp = _pasta_tmp() / f"{eid}.{uuid.uuid4().hex[:8]}.parcial{ext}"
    try:
        info = _baixar_para(url, tmp, seg.LIMITE_PADRAO)
        res = seg.conferir(tmp, ext=ext, trilha=trilha, tamanho_esperado=tam_esperado, sha_esperado=sha_esperado,
                           escanear=escanear)
        pasta_arquivos().mkdir(parents=True, exist_ok=True)
        destino = pasta_arquivos() / f"{eid}{ext}"
        _com_tentativas(lambda: os.replace(tmp, destino))
    except BaseException:
        _apagar_se_der(tmp)
        raise
    with _trava:
        est = _ler_estado()
        est["hashes"].setdefault(url, {"sha256": res["sha256"], "tamanho": res["tamanho"], "desde": int(time.time())})
        e = est["itens"].setdefault(eid, {})
        e.update(arquivo=destino.name, sha256=res["sha256"], tamanho=res["tamanho"], tipo_real=res["tipo_real"],
                 antivirus=res["antivirus"]["texto"], conferido_em=int(time.time()), baixado_em=int(time.time()),
                 duracao=res.get("duracao"), hash_da_lista=bool(sha_lista), host=info["host"])
        e.pop("erro", None)
        _gravar_estado(est)
    return um(eid)


# ---------------------------------------------------------------- fila (um download por vez, em segundo plano)
_fila: deque = deque()
_atual: list = [None]
_contagem = {"total": 0, "feitos": 0, "erros": 0}
_parar = threading.Event()
_acordar = threading.Event()
_thread: threading.Thread | None = None
ESPERA_FILA = 30.0


def estado_fila() -> dict:
    ativa = bool(_fila) or _atual[0] is not None
    return {"ativa": ativa, "atual": _atual[0], "pendentes": len(_fila), "total": _contagem["total"] if ativa else 0,
            "feitos": _contagem["feitos"] if ativa else 0, "erros": _contagem["erros"] if ativa else 0}


def enfileirar(ids: list) -> int:
    global _thread
    repo = _itens_repo()
    n = 0
    with _trava:
        if not _fila and _atual[0] is None:
            _contagem.update(total=0, feitos=0, erros=0)
        for eid in ids:
            if eid in repo and eid not in _fila and eid != _atual[0]:
                _fila.append(eid)
                n += 1
        _contagem["total"] += n
        _parar.clear()
        if n and (_thread is None or not _thread.is_alive()):
            _thread = threading.Thread(target=_trabalhar, name="efeitos-prontos", daemon=True)
            _thread.start()
    _acordar.set()
    return n


def parar_fila() -> int:
    with _trava:
        n = len(_fila)
        _fila.clear()
    return n


def tirar_da_fila(eid: str) -> None:
    with _trava:
        try:
            _fila.remove(eid)
        except ValueError:
            pass


def _trabalhar() -> None:
    while True:
        with _trava:
            eid = _fila.popleft() if _fila else None
            _atual[0] = eid
        if eid is None:
            _acordar.clear()
            if not _acordar.wait(ESPERA_FILA):
                with _trava:
                    if not _fila:
                        return
            continue
        try:
            baixar(eid)
            _contagem["feitos"] += 1
        except seg.Reprovado as e:
            _contagem["feitos"] += 1
            _contagem["erros"] += 1
            _mudar(eid, erro=f"Recusado pela conferência de segurança: {e}. O arquivo foi apagado.")
        except InterruptedError:
            pass
        except Exception as e:  # noqa: BLE001  (sem internet, site fora do ar, disco cheio)
            _contagem["feitos"] += 1
            _contagem["erros"] += 1
            _mudar(eid, erro=_msg_erro_rede(e))
        finally:
            with _trava:
                _atual[0] = None


def _msg_erro_rede(e: Exception) -> str:
    t = str(e)
    if isinstance(e, OSError) and getattr(e, "errno", None) == 28:
        return "O disco D: está cheio."
    if "HTTP Error 404" in t or "HTTP Error 410" in t or "HTTP Error 403" in t:
        return "O site não tem mais esse arquivo (ou recusou o download). Tente de novo mais tarde."
    if "timed out" in t.lower() or "urlopen error" in t.lower() or "getaddrinfo" in t.lower():
        return "Sem conexão com o site agora. Confira a internet e tente de novo."
    return f"Não deu para baixar ({t[:160]})."


def limpar_erros(ids: list) -> None:
    for eid in ids:
        if id_valido(eid):
            _mudar(eid, erro=None)


# ---------------------------------------------------------------- packs próprios (zip ou pasta)
def _seguro_no_zip(nome: str) -> str | None:
    """Nome normalizado ('a/b.mp4') ou None se for perigoso (absoluto, '..', unidade C:, caminho UNC)."""
    n = nome.replace("\\", "/")
    if n.startswith("/") or re.match(r"^[A-Za-z]:", n) or n.startswith("//"):
        return None
    partes = [p for p in n.split("/") if p not in ("", ".")]
    if any(p == ".." for p in partes) or any(":" in p for p in partes):
        return None
    return "/".join(partes)


def _pack_id(nome: str) -> str:
    return "pk_" + uuid.uuid4().hex[:10]


def _categoria_pack(caminho_rel: str, trilha: str) -> str:
    t = caminho_rel.lower()
    if trilha == "audio":
        return "sons"
    if trilha == "imagem":
        return "elementos"
    if re.search(r"transi|wipe|swipe|whip|chicote", t):
        return "transicoes"
    if re.search(r"elemento|element|sticker|seta|arrow|emoji|icone|icon|subscribe|inscrev|like|curt", t):
        return "elementos"
    return "overlays"


def _modo_pack(caminho: Path, sonda: dict, trilha: str) -> tuple:
    """(modo, fundo) de um vídeo/imagem do pack: com transparência = 'alfa'; fundo preto = 'screen';
    branco = 'multiply'; verde = 'colorkey'; senão o clipe inteiro por cima ('sobrepor_inteiro')."""
    if trilha == "audio":
        return "som", "n.a."
    pf = (sonda.get("pix_fmt") or "").lower()
    if any(x in pf for x in ("yuva", "rgba", "argb", "bgra", "abgr", "gbrap", "ya8", "ya16", "pal8")):
        return "alfa", "transparente"
    try:
        from . import midia
        import numpy as np
        ss = ["-ss", f"{min(1.0, (sonda.get('duracao') or 0) / 2):.2f}"] if trilha == "video" else []
        r = midia.rodar([midia.FFMPEG, "-v", "error"] + ss + ["-i", str(caminho), "-frames:v", "1", "-vf",
                         f"scale=16:16:flags=area,{midia.sdr_do_arquivo(caminho)}format=rgb24", "-f", "rawvideo", "-"],
                        timeout=60)
        px = np.frombuffer(r.stdout, np.uint8).reshape(16, 16, 3).astype(float)
        borda = np.concatenate([px[0], px[-1], px[:, 0], px[:, -1]])
        m = borda.mean(axis=0)
        if m.max() < 40:
            return "screen", "preto"
        if m.min() > 215:
            return "multiply", "branco"
        if m[1] > 150 and m[1] > m[0] * 1.6 and m[1] > m[2] * 1.6:
            return "colorkey", "verde"
    except Exception:  # noqa: BLE001
        pass
    return ("sobrepor_inteiro", "n.a.") if trilha == "video" else ("cartao", "n.a.")


def _guardar_do_pack(origem_tmp: Path, nome_rel: str, pack_id: str, pack_nome: str, escanear=None) -> dict:
    """Confere o arquivo (já num tmp) e guarda. Devolve {"id"} ou levanta seg.Reprovado."""
    ext = Path(nome_rel).suffix.lower()
    res = seg.conferir(origem_tmp, ext=ext, escanear=escanear)
    eid = "pack_" + res["sha256"][:12]
    with _trava:
        est = _ler_estado()
        if eid in est["itens"] and _arquivo(est["itens"][eid]):
            raise FileExistsError(eid)
    modo, fundo = _modo_pack(origem_tmp, res, res["trilha"])
    pasta_arquivos().mkdir(parents=True, exist_ok=True)
    destino = pasta_arquivos() / f"{eid}{ext}"
    _com_tentativas(lambda: os.replace(origem_tmp, destino))
    nome = re.sub(r"[_\-]+", " ", Path(nome_rel).stem).strip()[:80] or eid
    w, h = res.get("largura") or 0, res.get("altura") or 0
    with _trava:
        est = _ler_estado()
        est["itens"][eid] = {
            "fonte": "pack", "pack": pack_id, "pack_nome": pack_nome, "nome": nome, "status": "aprovado",
            "categoria": _categoria_pack(nome_rel, res["trilha"]), "modo": modo, "fundo": fundo,
            "arquivo": destino.name, "sha256": res["sha256"], "tamanho": res["tamanho"], "tipo_real": res["tipo_real"],
            "antivirus": res["antivirus"]["texto"], "conferido_em": int(time.time()), "baixado_em": int(time.time()),
            "duracao": res.get("duracao") or None, "resolucao": f"{w}x{h}" if w else None,
            "orientacao": ("vertical" if h > w else "horizontal") if w else None, "tem_audio": bool(res.get("audio")),
            "caminho_no_pack": nome_rel[:240], "credito": "",
        }
        _gravar_estado(est)
    return {"id": eid}


def _relatorio_vazio(nome: str) -> dict:
    return {"pack": nome, "importados": [], "recusados": [], "repetidos": 0, "ignorados": 0, "licenca_texto": ""}


def _registrar_pack(pack_id: str, rel: dict) -> None:
    with _trava:
        est = _ler_estado()
        est["packs"][pack_id] = {"nome": rel["pack"], "importado_em": int(time.time()), "n": len(rel["importados"]),
                                 "recusados": len(rel["recusados"]), "licenca_texto": rel["licenca_texto"][:4000]}
        _gravar_estado(est)


def _ler_texto_licenca(dados: bytes) -> str:
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return dados.decode(enc).replace("\x00", "")[:4000]
        except UnicodeDecodeError:
            continue
    return ""


def importar_zip(zip_caminho: Path, nome_pack: str = "", escanear=None) -> dict:
    """Importa um pack .zip. Nunca usa extractall: cada arquivo é lido para um tmp com limite, conferido e só
    então guardado. Zip com caminho perigoso (../, C:\\, link simbólico) é recusado inteiro, antes de gravar nada."""
    nome_pack = (nome_pack or Path(zip_caminho).stem).strip()[:80] or "Pack"
    try:
        z = zipfile.ZipFile(zip_caminho)
    except (zipfile.BadZipFile, OSError):
        raise ValueError("Esse arquivo não é um .zip válido.") from None
    rel = _relatorio_vazio(nome_pack)
    with z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > LIMITE_ZIP_ARQUIVOS:
            raise ValueError(f"O pack tem arquivos demais (máximo {LIMITE_ZIP_ARQUIVOS}).")
        total = 0
        for i in infos:
            n = _seguro_no_zip(i.filename)
            if n is None:
                raise ValueError(f"Pack recusado: tem um arquivo com caminho perigoso (“{i.filename[:80]}”). "
                                 "Nada foi importado.")
            if ((i.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError("Pack recusado: tem um link simbólico dentro. Nada foi importado.")
            if i.file_size > seg.LIMITE_PADRAO:
                raise ValueError(f"Pack recusado: “{n[:60]}” é grande demais (máximo 300 MB por arquivo).")
            if i.compress_size and i.file_size > 10 * 1024 * 1024 and i.file_size / i.compress_size > TAXA_BOMBA:
                raise ValueError("Pack recusado: parece uma “bomba de zip” (compactação absurda).")
            total += i.file_size
        if total > LIMITE_ZIP_TOTAL:
            raise ValueError("Pack recusado: descompactado passa de 2 GB.")
        pack_id = _pack_id(nome_pack)
        _pasta_tmp().mkdir(parents=True, exist_ok=True)
        for i in infos:
            n = _seguro_no_zip(i.filename)
            if NAO_MIDIA_IGNORAR.search(n):
                rel["ignorados"] += 1
                continue
            ext = Path(n).suffix.lower()
            if ext in (".txt", ".md", ".rtf") and TEXTO_LICENCA.search(Path(n).name) and i.file_size <= 64 * 1024:
                rel["licenca_texto"] += (("\n\n" if rel["licenca_texto"] else "") + f"[{Path(n).name}]\n"
                                         + _ler_texto_licenca(z.read(i))).strip()[:4000]
                continue
            if i.flag_bits & 0x1:
                rel["recusados"].append({"arquivo": n, "motivo": "está protegido por senha"})
                continue
            if ext in seg.PERIGOSAS:
                rel["recusados"].append({"arquivo": n, "motivo": "executável, script ou compactado (não é mídia)"})
                continue
            if ext not in seg.EXTENSOES:
                rel["recusados"].append({"arquivo": n, "motivo": f"tipo {ext or 'sem extensão'} não aceito"})
                continue
            tmp = _pasta_tmp() / f"pack_{uuid.uuid4().hex[:10]}{ext}"
            try:
                lidos = 0
                with z.open(i) as src, open(tmp, "wb") as dst:
                    while True:
                        b = src.read(1 << 20)
                        if not b:
                            break
                        lidos += len(b)
                        if lidos > i.file_size or lidos > seg.LIMITE_PADRAO:
                            raise seg.Reprovado("o arquivo descompacta maior do que diz")
                        dst.write(b)
                r = _guardar_do_pack(tmp, n, pack_id, nome_pack, escanear)
                rel["importados"].append({"arquivo": n, "id": r["id"]})
            except FileExistsError:
                rel["repetidos"] += 1
            except seg.Reprovado as e:
                rel["recusados"].append({"arquivo": n, "motivo": str(e)})
            except (zipfile.BadZipFile, RuntimeError, OSError) as e:
                if isinstance(e, OSError) and getattr(e, "errno", None) == 28:
                    raise
                rel["recusados"].append({"arquivo": n, "motivo": "não deu para ler do zip (estragado)"})
            finally:
                _apagar_se_der(tmp)
    if rel["importados"]:
        _registrar_pack(pack_id, rel)
    return rel


def importar_pasta(caminho: str | Path, escanear=None) -> dict:
    """Importa os arquivos de mídia de uma pasta do PC (até 4 níveis; atalhos e links simbólicos são ignorados)."""
    from .links_seguros import caminho_de_rede
    if caminho_de_rede(caminho):
        raise ValueError("Caminho de rede não é aceito. Copie o pack para uma pasta deste PC (no D:).")
    raiz = Path(str(caminho or "")).expanduser()
    if not str(caminho or "").strip() or not raiz.is_dir():
        raise ValueError("Escolha uma pasta que exista neste PC.")
    raiz = raiz.resolve()
    if raiz == Path(raiz.anchor):
        raise ValueError("Escolha uma pasta (não o disco inteiro).")
    nome_pack = raiz.name[:80] or "Pack"
    rel = _relatorio_vazio(nome_pack)
    pack_id = _pack_id(nome_pack)
    _pasta_tmp().mkdir(parents=True, exist_ok=True)
    vistos = 0
    for atual, dirs, arqs in os.walk(raiz, followlinks=False):
        prof = len(Path(atual).relative_to(raiz).parts)
        dirs[:] = [d for d in dirs if prof < 3 and not os.path.islink(os.path.join(atual, d)) and not d.startswith(".")]
        for nome in sorted(arqs):
            p = Path(atual) / nome
            n = p.relative_to(raiz).as_posix()
            if p.is_symlink() or NAO_MIDIA_IGNORAR.search(n):
                rel["ignorados"] += 1
                continue
            vistos += 1
            if vistos > LIMITE_ZIP_ARQUIVOS:
                rel["recusados"].append({"arquivo": n, "motivo": f"a pasta tem mais de {LIMITE_ZIP_ARQUIVOS} arquivos"})
                break
            ext = p.suffix.lower()
            try:
                tam = p.stat().st_size
            except OSError:
                continue
            if ext in (".txt", ".md") and TEXTO_LICENCA.search(nome) and tam <= 64 * 1024:
                try:
                    rel["licenca_texto"] += (("\n\n" if rel["licenca_texto"] else "") + f"[{nome}]\n"
                                             + _ler_texto_licenca(p.read_bytes())).strip()[:4000]
                except OSError:
                    pass
                continue
            if ext in seg.PERIGOSAS:
                rel["recusados"].append({"arquivo": n, "motivo": "executável, script ou compactado (não é mídia)"})
                continue
            if ext not in seg.EXTENSOES:
                rel["ignorados"] += 1          # documento, projeto do editor... só não entra
                continue
            if tam > seg.LIMITE_PADRAO:
                rel["recusados"].append({"arquivo": n, "motivo": "grande demais (máximo 300 MB)"})
                continue
            tmp = _pasta_tmp() / f"pack_{uuid.uuid4().hex[:10]}{ext}"
            try:
                shutil.copyfile(p, tmp)
                r = _guardar_do_pack(tmp, n, pack_id, nome_pack, escanear)
                rel["importados"].append({"arquivo": n, "id": r["id"]})
            except FileExistsError:
                rel["repetidos"] += 1
            except seg.Reprovado as e:
                rel["recusados"].append({"arquivo": n, "motivo": str(e)})
            except OSError as e:
                if getattr(e, "errno", None) == 28:
                    raise
                rel["recusados"].append({"arquivo": n, "motivo": "não deu para ler o arquivo"})
            finally:
                _apagar_se_der(tmp)
        else:
            continue
        break
    if rel["importados"]:
        _registrar_pack(pack_id, rel)
    return rel


def limpar_sobras(idade: float = 3600.0) -> int:
    """Apaga downloads/cópias pela metade que ficaram no tmp (queda de energia, app fechado no meio)."""
    n = 0
    if _pasta_tmp().is_dir():
        agora = time.time()
        for p in _pasta_tmp().iterdir():
            try:
                if p.is_file() and agora - p.stat().st_mtime > idade and _apagar_se_der(p):
                    n += 1
            except OSError:
                pass
    return n


__all__ = ["ArquivoPreso", "biblioteca", "itens", "um", "usavel", "editar", "apagar", "baixar", "enfileirar",
           "parar_fila", "estado_fila", "importar_zip", "importar_pasta", "caminho_arquivo", "CATEGORIAS"]
