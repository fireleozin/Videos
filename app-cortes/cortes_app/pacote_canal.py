"""H6 (+ P13): pacote do canal para levar de um PC para outro (ex.: o da dona → o do Danilo).

Leva: regras, referências (o guia escrito, sem os vídeos), nome do canal, hashtags, nomes liberados, hotwords, tema,
"jeito de falar", estilo dos vídeos (P12), foto/logo e a série com a meta (dias anotados e totais: P13).
NUNCA leva: chave da API, chave do GitHub, senhas, cookies, caminhos de pastas do PC, lotes ou vídeos.

O pacote é um .zip com `pacote.json` (+ `regras.md` e `logo/avatar.png|jpg`). A importação confere tudo antes de
gravar: só aceita esses nomes, tamanho máximo, JSON válido; nada fora da pasta do app.

Série/meta entre dois PCs: os dias anotados são juntados (no mesmo dia com valores diferentes, vale o do pacote, que é
o mais novo) e o acumulado é corrigido só pela diferença, como no "Quanto você fez hoje?".
"""
import io
import json
import re
import time
import zipfile
from pathlib import Path

from . import config

FORMATO = "estudio-de-cortes/pacote-canal"
VERSAO = 1
MAX_ZIP = 25 * 1024 * 1024
MAX_JSON = 4 * 1024 * 1024
MAX_IMG = 5 * 1024 * 1024
NOMES_OK = {"pacote.json", "regras.md", "logo/avatar.png", "logo/avatar.jpg"}

# chaves do canal que podem viajar (o resto fica no PC)
CAMPOS_CANAL = ("id", "nome", "hashtags", "nomes_liberados", "selo_serie")
# dicionários da configuração geral indexados pelo canal
POR_CANAL = ("hotwords", "temas", "jeito_de_falar")
_SEGREDO = re.compile(r"(?i)api[_-]?key|token|senha|password|secret|cookie|github|anthropic|pat_|credenc")
# campos de caminho do PC: nunca no pacote
_CAMINHO = re.compile(r"^[A-Za-z]:[\\/]|^/|\\\\")


class ErroPacote(Exception):
    pass


def _sem_segredos(obj, prof: int = 0):
    """Cópia sem nenhuma chave com cara de segredo e sem textos que sejam caminhos do PC."""
    if prof > 8:
        return None
    if isinstance(obj, dict):
        return {k: _sem_segredos(v, prof + 1) for k, v in obj.items()
                if isinstance(k, str) and not _SEGREDO.search(k) and not (isinstance(v, str) and _CAMINHO.match(v))}
    if isinstance(obj, list):
        return [_sem_segredos(v, prof + 1) for v in obj if not (isinstance(v, str) and _CAMINHO.match(v))]
    if isinstance(obj, str) and re.search(r"sk-ant-|github_pat_|ghp_", obj):
        return ""
    return obj


def _canal(cfg: dict, cid: str) -> dict:
    c = next((c for c in cfg.get("canais") or [] if isinstance(c, dict) and c.get("id") == cid), None)
    if c is None:
        raise ErroPacote("Canal não encontrado.")
    return c


def _avatar() -> Path | None:
    return next((p for p in (config.MARCA / "avatar.png", config.MARCA / "avatar.jpg") if p.exists()), None)


def exportar(cid: str) -> tuple:
    """(bytes do zip, nome sugerido)."""
    from . import referencias
    cfg = config.carregar()
    c = _canal(cfg, cid)
    canal = {k: c[k] for k in CAMPOS_CANAL if k in c}
    dados = {
        "formato": FORMATO, "versao": VERSAO, "exportado_em": time.time(),
        "canal": canal,
        "por_canal": {k: (cfg.get(k) or {}).get(cid) for k in POR_CANAL if (cfg.get(k) or {}).get(cid) is not None},
        "aparencia": config.aparencia_salva(cfg, cid) or None,
        "referencias": [{k: v for k, v in r.items() if k in ("id", "nome", "links", "ativa", "guia", "resumo", "tema",
                                                               "canal")}
                        for r in referencias.listar() if (r.get("canal") or "danilo") == cid],
    }
    if cid == cfg.get("canal_padrao", "danilo"):
        dados["identidade"] = {"nome_canal": cfg.get("nome_canal", ""), "arroba": cfg.get("arroba", "")}
    dados = _sem_segredos(dados)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pacote.json", json.dumps(dados, ensure_ascii=False, indent=1))
        regras = config.regras_do_canal(cid)
        if regras.exists():
            z.writestr("regras.md", regras.read_text(encoding="utf-8"))
        av = _avatar()
        if av and av.stat().st_size <= MAX_IMG:
            z.write(av, f"logo/{av.name}")
    nome = re.sub(r"[^a-z0-9]+", "_", (c.get("nome") or cid).lower()).strip("_")[:30] or cid
    return buf.getvalue(), f"pacote_canal_{nome}_{time.strftime('%Y%m%d')}.zip"


def _ler(conteudo: bytes) -> dict:
    if len(conteudo) > MAX_ZIP:
        raise ErroPacote("Pacote grande demais (máximo 25 MB).")
    try:
        z = zipfile.ZipFile(io.BytesIO(conteudo))
    except zipfile.BadZipFile:
        raise ErroPacote("Esse arquivo não é um pacote do canal (.zip do Estúdio de Cortes).")
    with z:
        nomes = [i.filename for i in z.infolist() if not i.is_dir()]
        estranhos = [n for n in nomes if n not in NOMES_OK]
        if estranhos:
            raise ErroPacote(f"O pacote tem arquivos que o app não aceita ({estranhos[0]}).")
        if "pacote.json" not in nomes:
            raise ErroPacote("O pacote não tem o pacote.json (não é um pacote do canal).")
        info = {i.filename: i for i in z.infolist()}
        if info["pacote.json"].file_size > MAX_JSON:
            raise ErroPacote("pacote.json grande demais.")
        try:
            dados = json.loads(z.read("pacote.json").decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ErroPacote("pacote.json estragado.")
        if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
            raise ErroPacote("Esse .zip não é um pacote do canal do Estúdio de Cortes.")
        if int(dados.get("versao") or 0) > VERSAO:
            raise ErroPacote("Pacote feito numa versão mais nova do app. Atualize este PC antes de importar.")
        regras = None
        if "regras.md" in info:
            if info["regras.md"].file_size > MAX_JSON:
                raise ErroPacote("regras.md grande demais.")
            regras = z.read("regras.md").decode("utf-8", errors="replace")
        logo = None
        for n in ("logo/avatar.png", "logo/avatar.jpg"):
            if n in info:
                if info[n].file_size > MAX_IMG:
                    raise ErroPacote("Foto do canal grande demais (máximo 5 MB).")
                b = z.read(n)
                if not (b.startswith(b"\x89PNG") or b.startswith(b"\xff\xd8")):
                    raise ErroPacote("A foto do canal no pacote não é uma imagem PNG/JPG.")
                logo = (n.rsplit(".", 1)[1], b)
    canal = dados.get("canal") if isinstance(dados.get("canal"), dict) else {}
    cid = str(canal.get("id") or "")
    if not re.fullmatch(r"[a-z0-9_]{1,40}", cid):
        raise ErroPacote("O pacote não diz de qual canal é.")
    return {"dados": _sem_segredos(dados), "regras": regras, "logo": logo, "cid": cid}


def _dias(sel) -> dict:
    d = sel.get("dias") if isinstance(sel, dict) else None
    out = {}
    for k, v in (d or {}).items():
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(k)):
            try:
                out[str(k)] = round(float(v), 2)
            except (TypeError, ValueError):
                continue
    return out


def resumo(conteudo: bytes) -> dict:
    """O que a importação vai fazer (para a tela confirmar antes)."""
    p = _ler(conteudo)
    d, cid = p["dados"], p["cid"]
    cfg = config.carregar()
    existe = any(isinstance(c, dict) and c.get("id") == cid for c in cfg.get("canais") or [])
    local = _dias((_canal(cfg, cid).get("selo_serie") if existe else None) or {})
    novo = _dias((d.get("canal") or {}).get("selo_serie") or {})
    diferentes = sorted(k for k in novo if k in local and abs(local[k] - novo[k]) > 0.004)
    return {"canal": cid, "nome": (d.get("canal") or {}).get("nome") or cid, "existe": existe,
            "regras": p["regras"] is not None, "referencias": len(d.get("referencias") or []),
            "estilo": bool(d.get("aparencia")), "logo": p["logo"] is not None,
            "dias_serie": len(novo), "dias_novos": len([k for k in novo if k not in local]),
            "dias_diferentes": diferentes, "exportado_em": d.get("exportado_em")}


def importar(conteudo: bytes, trocar_logo: bool = False) -> dict:
    from . import referencias
    p = _ler(conteudo)
    d, cid = p["dados"], p["cid"]
    pac = d.get("canal") or {}
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        canais = cfg.setdefault("canais", [])
        c = next((x for x in canais if isinstance(x, dict) and x.get("id") == cid), None)
        criado = c is None
        if criado:
            c = {"id": cid, "nome": str(pac.get("nome") or cid)[:80]}
            canais.append(c)
        if pac.get("nome"):
            c["nome"] = str(pac["nome"])[:80]
        if isinstance(pac.get("hashtags"), str):
            c["hashtags"] = pac["hashtags"][:2000]
        if isinstance(pac.get("nomes_liberados"), list):
            nomes = list(dict.fromkeys([*(c.get("nomes_liberados") or []),
                                        *[str(n)[:60] for n in pac["nomes_liberados"] if isinstance(n, str)]]))
            c["nomes_liberados"] = nomes[:300]
        # série e meta (P13)
        sel_p = pac.get("selo_serie") if isinstance(pac.get("selo_serie"), dict) else None
        juntos = 0
        if sel_p:
            sel = dict(c.get("selo_serie") or {})
            local, novo = _dias(sel), _dias(sel_p)
            acumulado = float(sel.get("acumulado") or 0) if sel else float(sel_p.get("acumulado") or 0)
            if sel:
                for k, v in novo.items():
                    acumulado += v - local.get(k, 0.0)
                    if local.get(k) != v:
                        juntos += 1
            else:
                juntos = len(novo)
            for k in ("ligado", "tipo", "texto", "valor_total", "comeco"):
                if k in sel_p:
                    sel[k] = sel_p[k]
            sel["dias"] = dict(sorted({**local, **novo}.items())[-400:])
            sel["acumulado"] = round(acumulado, 2)
            c["selo_serie"] = sel
        for k, v in (d.get("por_canal") or {}).items():
            if k in POR_CANAL and isinstance(v, str):
                cfg.setdefault(k, {})[cid] = v[:4000]
        if isinstance(d.get("aparencia"), dict) and d["aparencia"]:
            ap = config._conforme_padrao(d["aparencia"], config.APARENCIA)
            ap["identidade"].pop("avatar_url", None)
            if not isinstance(cfg.get("aparencia_canais"), dict):
                cfg["aparencia_canais"] = {}
            cfg["aparencia_canais"][cid] = config.mesclar(config.APARENCIA, ap)
        ident = d.get("identidade") if isinstance(d.get("identidade"), dict) else None
        if ident and cid == cfg.get("canal_padrao", "danilo"):
            for k in ("nome_canal", "arroba"):
                v = str(ident.get(k) or "").strip()[:60]
                if v and not (config.nome_provisorio(v) if k == "nome_canal" else config.arroba_provisoria(v)):
                    cfg[k] = v
        config.salvar(cfg)
    if p["regras"] is not None:
        config.gravar_atomico(config.regras_do_canal(cid), p["regras"])
    n_refs = 0
    existentes = {r["id"]: r for r in referencias.listar()}
    for r in d.get("referencias") or []:
        if not isinstance(r, dict) or not r.get("nome"):
            continue
        rid = re.sub(r"[^a-z0-9_]+", "_", str(r.get("id") or r["nome"]).lower()).strip("_")[:40] or "ref"
        if rid in existentes and (existentes[rid].get("canal") or "danilo") != cid:
            rid = f"{rid}_{cid}"[:48]
        ref = dict(existentes.get(rid) or {})
        ref.update({k: r[k] for k in ("nome", "links", "ativa", "guia", "resumo", "tema") if k in r})
        ref.update(id=rid, canal=cid)
        ref.setdefault("videos", [])
        referencias.salvar(ref)
        n_refs += 1
    logo = False
    if p["logo"] and (trocar_logo or _avatar() is None):
        ext, b = p["logo"]
        config.MARCA.mkdir(parents=True, exist_ok=True)
        for velho in (config.MARCA / "avatar.png", config.MARCA / "avatar.jpg"):
            velho.unlink(missing_ok=True)
        (config.MARCA / f"avatar.{ext}").write_bytes(b)
        logo = True
    return {"canal": cid, "criado": criado, "referencias": n_refs, "dias_atualizados": juntos, "logo": logo,
            "regras": p["regras"] is not None}
