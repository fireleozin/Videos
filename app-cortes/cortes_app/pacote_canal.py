"""H6 (+ P13): pacote do canal para levar de um PC para outro.

Leva: regras, referências (o guia escrito, sem os vídeos), nome do canal, hashtags, nomes liberados, hotwords, tema,
"jeito de falar", estilo dos vídeos (P12), foto/logo e a série com a meta (dias anotados e totais: P13).
1.7.2: leva também o TIPO do canal, as opções (bipe, placas, hora em algarismo, gíria, atraso, nomes), as regras do
lote, a identidade (nome, @, marca d'água, tela final) e o estilo padrão da legenda e do gancho. O FORMATO é o mesmo
(versão 1): um PC antigo ignora o que não conhece, e um pacote antigo continua entrando aqui.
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

from . import canais, config

FORMATO = "estudio-de-cortes/pacote-canal"
VERSAO = 1
MAX_ZIP = 25 * 1024 * 1024
MAX_JSON = 4 * 1024 * 1024
MAX_IMG = 5 * 1024 * 1024
NOMES_OK = {"pacote.json", "regras.md", "logo/avatar.png", "logo/avatar.jpg", "logo/logo.png"}
# 1.4.1: quadro de referência de cada vista da GoPro (estrada/interior) por câmera
_NOME_VISTA = re.compile(r"^vistas/[a-z0-9_]{1,60}\.jpg$")
MAX_VISTAS = 12

# chaves do canal que podem viajar (o resto fica no PC)
CAMPOS_CANAL = ("id", "nome", "hashtags", "nomes_liberados", "selo_serie", "desafio",
                # 1.7.2
                "tipo", "bipe_palavrao", "desfocar_placas", "hora_algarismo", "giria_transcricao", "atraso_narracao_s",
                "ocultar_nomes", "lote", "identidade", "estilo_legenda", "estilo_gancho", "hashtags_filtrar_plataformas")
# dicionários da configuração geral indexados pelo canal
POR_CANAL = ("hotwords", "temas", "jeito_de_falar")
_SEGREDO = re.compile(r"(?i)api[_-]?key|token|senha|password|secret|segredo|cookie|github|anthropic|pat_|credenc")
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
        "estilo_podcast_novo": True,   # 1.7.3: "podcast" aqui é o coral novo (num pacote da 1.7.2 era o roxo)
        "referencias": [{k: v for k, v in r.items() if k in ("id", "nome", "links", "ativa", "guia", "resumo", "tema",
                                                               "canal")}
                        for r in referencias.listar() if canais.canal_da_ref(r, cfg) == cid],
    }
    ident = canais.identidade(cfg, cid)
    canal["identidade"] = ident
    # 1.7.3: o desafio (lido já com as mudanças de uma versão antiga) e o selo_serie equivalente (PCs na 1.7.2)
    from . import desafio
    des = desafio.do_canal(cfg, cid)
    canal["selo_serie"] = desafio.espelho_legado(des)
    des.pop("espelho_selo", None)
    canal["desafio"] = des
    canal.pop("meta", None)
    canal.setdefault("tipo", canais.tipo(cfg, cid))
    # formato antigo (PCs na 1.7.1 só aplicam no canal padrão deles)
    dados["identidade"] = {"nome_canal": ident["nome"], "arroba": ident["arroba"]}
    # 1.4.1: a lista de palavrões/trocas da legenda (censura) e as vistas da GoPro (recorte + quadro de referência)
    if isinstance(cfg.get("censura"), dict):
        dados["censura"] = {str(k)[:40]: str(v)[:40] for k, v in cfg["censura"].items()}
    vistas, quadros = _vistas_para_exportar(cid)
    if vistas:
        dados["vistas"] = vistas
    dados = _sem_segredos(dados)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pacote.json", json.dumps(dados, ensure_ascii=False, indent=1))
        regras = config.regras_do_canal(cid)
        if regras.exists():
            z.writestr("regras.md", regras.read_text(encoding="utf-8"))
        else:                                       # canal que nunca salvou: o modelo que ele está usando
            z.writestr("regras.md", canais.regras_texto(cid, c.get("nome") or cid))
        av = _avatar()
        if av and av.stat().st_size <= MAX_IMG:
            z.write(av, f"logo/{av.name}")
        logo = config.MARCA / "logo.png"           # logo própria em PNG (G2)
        if logo.exists() and logo.stat().st_size <= MAX_IMG:
            z.write(logo, "logo/logo.png")
        for nome_zip, b in quadros:
            z.writestr(nome_zip, b)
    nome = re.sub(r"[^a-z0-9]+", "_", (c.get("nome") or cid).lower()).strip("_")[:30] or cid
    return buf.getvalue(), f"pacote_canal_{nome}_{time.strftime('%Y%m%d')}.zip"


def _vistas_para_exportar(cid: str) -> tuple:
    """([{camera, nome, x, y, w, h, arquivo}], [(nome no zip, jpg)]) das vistas lembradas do canal."""
    from . import midia, vistas_canal
    lista, quadros = [], []
    for chave, item in vistas_canal._ler().items():
        canal, _, cam = chave.partition("|")
        if canal != cid or not isinstance(item, dict):
            continue
        for nome, v in (item.get("vistas") or {}).items():
            if len(lista) >= MAX_VISTAS or not isinstance(v, dict) or not v.get("caminho"):
                continue
            slug = re.sub(r"[^a-z0-9]+", "_", f"{cam}_{nome}".lower()).strip("_")[:60] or "vista"
            try:
                r = midia.rodar([midia.FFMPEG, "-v", "error", "-ss", f"{float(v.get('tempo') or 0):.2f}", "-i",
                                 str(v["caminho"]), "-frames:v", "1", *midia.vf_com_sdr(v["caminho"], "scale=640:-2"),
                                 "-q:v", "4",
                                 "-f", "image2", "-c:v", "mjpeg", "-"], timeout=60)
                jpg = r.stdout
            except Exception:  # noqa: BLE001  (vídeo de referência apagado: a vista não vai)
                continue
            if not jpg.startswith(b"\xff\xd8") or len(jpg) > MAX_IMG:
                continue
            quadros.append((f"vistas/{slug}.jpg", jpg))
            lista.append({"camera": cam, "nome": nome, "arquivo": f"vistas/{slug}.jpg",
                          **{k: v.get(k) for k in ("x", "y", "w", "h")}})
    return lista, quadros


def _ler(conteudo: bytes) -> dict:
    if len(conteudo) > MAX_ZIP:
        raise ErroPacote("Pacote grande demais (máximo 25 MB).")
    try:
        z = zipfile.ZipFile(io.BytesIO(conteudo))
    except zipfile.BadZipFile:
        raise ErroPacote("Esse arquivo não é um pacote do canal (.zip do Destaq ou do Estúdio de Cortes).")
    with z:
        nomes = [i.filename for i in z.infolist() if not i.is_dir()]
        pastas = [i.filename for i in z.infolist() if i.is_dir()]
        estranhos = [n for n in nomes if n not in NOMES_OK and not _NOME_VISTA.match(n)] + \
            [n for n in pastas if n not in ("logo/", "vistas/")]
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
            raise ErroPacote("Esse .zip não é um pacote do canal do Destaq.")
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
        logo_png = None
        if "logo/logo.png" in info:
            if info["logo/logo.png"].file_size > MAX_IMG:
                raise ErroPacote("Logo grande demais (máximo 5 MB).")
            b = z.read("logo/logo.png")
            if not b.startswith(b"\x89PNG"):
                raise ErroPacote("A logo do pacote não é PNG.")
            logo_png = b
        quadros = {}
        for n in nomes:
            if _NOME_VISTA.match(n) and len(quadros) < MAX_VISTAS:
                if info[n].file_size > MAX_IMG:
                    raise ErroPacote("Quadro de vista grande demais.")
                b = z.read(n)
                if not b.startswith(b"\xff\xd8"):
                    raise ErroPacote("Quadro de vista do pacote não é JPG.")
                quadros[n] = b
    canal = dados.get("canal") if isinstance(dados.get("canal"), dict) else {}
    cid = str(canal.get("id") or "")
    if not re.fullmatch(r"[a-z0-9_]{1,40}", cid):
        raise ErroPacote("O pacote não diz de qual canal é.")
    return {"dados": _sem_segredos(dados), "regras": regras, "logo": logo, "cid": cid, "logo_png": logo_png,
            "quadros": quadros}


def _quando(sel, dia: str) -> float:
    """Quando o valor do dia foi anotado (selo_serie.dias_em; 0 = não sabe, pacote antigo)."""
    try:
        return float(((sel or {}).get("dias_em") or {}).get(dia) or 0)
    except (TypeError, ValueError, AttributeError):
        return 0.0


def juntar_dias(sel_local: dict, sel_pac: dict) -> tuple:
    """(dias, dias_em, acumulado, n_mudados): no mesmo dia vale o valor anotado por ÚLTIMO (timestamp de cada dia);
    sem timestamp dos dois lados, vale o do pacote (o comportamento antigo). O acumulado muda só pela diferença."""
    local, novo = _dias(sel_local), _dias(sel_pac)
    acumulado = float(sel_local.get("acumulado") or 0) if sel_local else float(sel_pac.get("acumulado") or 0)
    dias, em = dict(local), {k: _quando(sel_local, k) for k in local}
    mudados = 0
    for k, v in novo.items():
        t_pac, t_loc = _quando(sel_pac, k), _quando(sel_local, k)
        if k in local and (t_loc > t_pac or (t_loc == t_pac and t_loc > 0)):
            continue                           # o deste PC é mais novo (ou o mesmo)
        if sel_local:
            acumulado += v - local.get(k, 0.0)
        if local.get(k) != v:
            mudados += 1
        dias[k] = v
        em[k] = t_pac
    return dias, {k: t for k, t in em.items() if t}, round(acumulado, 2), mudados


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


def _importar_desafio(cfg: dict, c: dict, cid: str, pac: dict) -> int:
    """Junta o desafio do pacote com o deste PC: a configuração vem do pacote, os valores por dia se juntam (no mesmo
    dia vale o anotado por último), os ciclos anteriores se somam. Grava o desafio e o selo_serie equivalente.
    Devolve quantos dias mudaram."""
    from . import desafio
    des_p = pac.get("desafio") if isinstance(pac.get("desafio"), dict) else None
    sel_p = pac.get("selo_serie") if isinstance(pac.get("selo_serie"), dict) else None
    if not des_p and not sel_p:
        return 0
    tinha = isinstance(c.get("desafio"), dict) or isinstance(c.get("selo_serie"), dict) or isinstance(c.get("meta"), dict)
    local = desafio.do_canal(cfg, cid)
    if des_p:
        vindo = desafio.normalizar(des_p)
    else:                                   # pacote de um PC na 1.7.2: o selo_serie vira desafio do mesmo jeito
        vindo = desafio.migrar_legado({"canais": [{"id": cid, "tipo": c.get("tipo"), "selo_serie": sel_p}],
                                       "canal_padrao": cid}, cid)
        if tinha:                           # o que só a 1.7.3 sabe (unidade, prazo, ciclos…) fica o deste PC
            for k in ("nome", "unidade", "unidade_lado", "casas", "registro", "sentido", "prazo", "pergunta",
                      "pedir_na_revisao", "ouvir_no_video", "inicial", "total_dias", "vale_para", "avancar"):
                vindo[k] = local[k]
            if vindo["tipo"] == "dias" and local["tipo"] == "meta":
                vindo["tipo"] = "meta"
    sel_local = {"dias": local["dias"], "dias_em": local["dias_em"], "acumulado": local["feito"]} if tinha else {}
    sel_vindo = {"dias": vindo["dias"], "dias_em": vindo["dias_em"], "acumulado": vindo["feito"]}
    dias, dias_em, acumulado, juntos = juntar_dias(sel_local, sel_vindo)
    novo = dict(vindo)
    novo["dias"] = dict(sorted(dias.items())[-800:])
    novo["dias_em"] = {k: dias_em[k] for k in novo["dias"] if k in dias_em}
    if novo["registro"] == "valor_atual":
        novo["feito"] = novo["dias"][max(novo["dias"])] if novo["dias"] else vindo["feito"]
    else:
        novo["feito"] = acumulado
    if tinha and vindo["tipo"] == "episodio" and local["tipo"] == "episodio":
        novo["n"] = max(local["n"], vindo["n"])            # nunca volta um número de episódio já usado aqui
    vistos = {(x["comeco"], x["fim"]) for x in vindo["ciclos_anteriores"]}
    novo["ciclos_anteriores"] = sorted(vindo["ciclos_anteriores"] + [x for x in local["ciclos_anteriores"]
                                                                     if (x["comeco"], x["fim"]) not in vistos],
                                       key=lambda x: (x["fim"], x["comeco"]))
    desafio.gravar(c, novo)
    return juntos


def _so_meu_canal_vazio(cfg: dict, cid_pacote: str) -> tuple:
    """(sugerir_padrao, substituir) para importar `cid_pacote` como canal NOVO.
    sugerir_padrao: o PC só tem um canal e ele não tem lotes (instalação nova): o importado deve virar o padrão,
    senão o Estúdio abriria no canal vazio (e as placas do Danilo sairiam sem desfoque).
    substituir: esse canal é o "Meu canal" de fábrica, intocado (nome, sem lotes, sem referências): ele sai."""
    from .canais_api import _lotes_do_canal
    from . import referencias
    ls = [c for c in canais.lista(cfg) if c["id"] != cid_pacote]
    if len(ls) != 1 or canais.canal(cfg, cid_pacote) is not None:
        return False, False
    unico = ls[0]
    if _lotes_do_canal(cfg, unico["id"]):
        return False, False
    try:
        refs = [r for r in referencias.listar() if canais.canal_da_ref(r, cfg) == unico["id"]]
    except Exception:  # noqa: BLE001
        refs = [None]
    padrao_fabrica = config.PADRAO["canais"][0]
    intocado = (unico["id"] == padrao_fabrica["id"] and str(unico.get("nome") or "") == padrao_fabrica["nome"]
                and not refs)
    return True, intocado


def resumo(conteudo: bytes) -> dict:
    """O que a importação vai fazer (para a tela confirmar antes)."""
    p = _ler(conteudo)
    d, cid = p["dados"], p["cid"]
    cfg = config.carregar()
    existe = any(isinstance(c, dict) and c.get("id") == cid for c in cfg.get("canais") or [])
    from . import desafio
    local = _dias(desafio.do_canal(cfg, cid) if existe else {})
    pac = d.get("canal") or {}
    novo = _dias(pac.get("desafio") if isinstance(pac.get("desafio"), dict) else pac.get("selo_serie") or {})
    diferentes = sorted(k for k in novo if k in local and abs(local[k] - novo[k]) > 0.004)
    sugerir, substitui = _so_meu_canal_vazio(cfg, cid)
    return {"sugerir_padrao": sugerir, "substitui_meu_canal": substitui,"canal": cid, "nome": (d.get("canal") or {}).get("nome") or cid, "existe": existe,
            "padrao_atual": canais.canal_padrao(cfg) == cid,
            "tipo": (d.get("canal") or {}).get("tipo") if (d.get("canal") or {}).get("tipo") in canais.TIPOS else None,
            "regras": p["regras"] is not None, "referencias": len(d.get("referencias") or []),
            "estilo": bool(d.get("aparencia")), "logo": p["logo"] is not None,
            "dias_serie": len(novo), "dias_novos": len([k for k in novo if k not in local]),
            "dias_diferentes": diferentes, "exportado_em": d.get("exportado_em")}


_OPCOES_BOOL = ("bipe_palavrao", "desfocar_placas", "hora_algarismo", "giria_transcricao", "ocultar_nomes",
                "hashtags_filtrar_plataformas")


def _campos_novos(c: dict, pac: dict, cfg: dict) -> None:
    """1.7.2: tipo, opções, regras do lote, identidade e estilo padrão do pacote, conferidos um a um."""
    if pac.get("tipo") in canais.TIPOS:
        c["tipo"] = pac["tipo"]
    for k in _OPCOES_BOOL:
        if isinstance(pac.get(k), bool):
            c[k] = pac[k]
    try:
        if pac.get("atraso_narracao_s") is not None:
            x = float(pac["atraso_narracao_s"])
            if x == x:
                c["atraso_narracao_s"] = round(max(-3.0, min(3.0, x)), 2)
    except (TypeError, ValueError):
        pass
    if isinstance(pac.get("lote"), dict):
        from .canais_api import _lote
        try:
            c["lote"] = _lote(pac["lote"], canais.lote(cfg, c["id"]))
        except Exception:  # noqa: BLE001  (valor estranho: fica o deste PC)
            pass
    if isinstance(pac.get("identidade"), dict):
        from .canais_api import _identidade
        try:
            c["identidade"] = _identidade(pac["identidade"], canais.identidade(cfg, c["id"]))
        except Exception:  # noqa: BLE001
            pass
    if pac.get("estilo_legenda") in config.ESTILOS_LEGENDA:
        c["estilo_legenda"] = pac["estilo_legenda"]
    if pac.get("estilo_gancho") in config.ESTILOS_GANCHO:
        c["estilo_gancho"] = pac["estilo_gancho"]


def importar(conteudo: bytes, trocar_logo: bool = False, tornar_padrao: bool = False) -> dict:
    from . import referencias
    p = _ler(conteudo)
    d, cid = p["dados"], p["cid"]
    pac = d.get("canal") or {}
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        _, substituir = _so_meu_canal_vazio(cfg, cid)
        lista = cfg.setdefault("canais", [])
        c = next((x for x in lista if isinstance(x, dict) and x.get("id") == cid), None)
        criado = c is None
        if criado:
            c = {"id": cid, "nome": str(pac.get("nome") or cid)[:80]}
            lista.append(c)
            if cid in (cfg.get("canais_apagados") or []):    # o canal volta: o id deixa de estar "apagado"
                cfg["canais_apagados"] = [x for x in cfg["canais_apagados"] if x != cid]
        if pac.get("nome"):
            c["nome"] = str(pac["nome"])[:80]
        if isinstance(pac.get("hashtags"), str):
            c["hashtags"] = pac["hashtags"][:2000]
        if isinstance(pac.get("nomes_liberados"), list):
            nomes = list(dict.fromkeys([*(c.get("nomes_liberados") or []),
                                        *[str(n)[:60] for n in pac["nomes_liberados"] if isinstance(n, str)]]))
            c["nomes_liberados"] = nomes[:300]
        # série e meta (P13); 1.7.3: Desafio do canal. Pacote novo traz `desafio`; pacote da 1.7.2, só selo_serie
        juntos = _importar_desafio(cfg, c, cid, pac)
        # 1.4.1: palavrões/trocas da legenda: entram as que faltam (as deste PC ficam)
        if isinstance(d.get("censura"), dict):
            cens = cfg.setdefault("censura", dict(config.PADRAO.get("censura") or {}))
            for k, v in d["censura"].items():
                if isinstance(k, str) and isinstance(v, str) and k.strip() and k not in cens:
                    cens[k[:40]] = v[:40]
        for k, v in (d.get("por_canal") or {}).items():
            if k in POR_CANAL and isinstance(v, str):
                cfg.setdefault(k, {})[cid] = v[:4000]
        if isinstance(d.get("aparencia"), dict) and d["aparencia"]:
            ap = config._conforme_padrao(d["aparencia"], config.APARENCIA)
            # 1.7.3 (crítico, F6): pacote de um PC na 1.7.2 com o estilo "podcast" (lá era o roxo) entra como
            # "podcast_roxo", como a migração da config faz (as cores vêm gravadas na aparência)
            if ap.get("estilo") == "podcast" and not d.get("estilo_podcast_novo") and \
                    not isinstance(pac.get("desafio"), dict):
                ap["estilo"] = "podcast_roxo"
            ap["identidade"].pop("avatar_url", None)
            if not isinstance(cfg.get("aparencia_canais"), dict):
                cfg["aparencia_canais"] = {}
            cfg["aparencia_canais"][cid] = config.mesclar(config.APARENCIA, ap)
        antigo = "tipo" not in pac                     # pacote da 1.7.1 ou anterior
        if antigo and criado:
            # o pacote antigo não diz o que o canal tinha "de fábrica" (vinha do código do PC que exportou): grava
            # o que ele tinha lá, como a migração faz num PC antigo
            mini = {"canais": [c], "canal_padrao": cid,
                    **{k: {cid: v} for k, v in (d.get("por_canal") or {}).items() if k in POR_CANAL}}
            for k in POR_CANAL:
                mini.setdefault(k, {})
            ok_hashtags = "hashtags" in c
            canais.migrar(mini)
            if not ok_hashtags:
                c.pop("hashtags", None)
                c.pop("hashtags_filtrar_plataformas", None)
        _campos_novos(c, pac, cfg)
        ident = d.get("identidade") if isinstance(d.get("identidade"), dict) else None
        if ident and antigo:                         # formato antigo: nome/@ (só os de verdade, nunca o provisório)
            atual = canais.identidade(cfg, cid)
            for k, dest in (("nome_canal", "nome"), ("arroba", "arroba")):
                v = str(ident.get(k) or "").strip()[:60]
                if v and not (config.nome_provisorio(v) if k == "nome_canal" else config.arroba_provisoria(v)):
                    atual[dest] = v
            c["identidade"] = atual
        if substituir:
            # instalação nova com só o "Meu canal" de fábrica, vazio: o canal importado toma o lugar dele
            tornar_padrao = True
        if tornar_padrao:
            from .canais_api import _trocar_padrao
            _trocar_padrao(cfg, cid)
        removido = ""
        if substituir:
            velho = next((x["id"] for x in canais.lista(cfg) if x["id"] != cid), "")
            if velho:
                cfg["canais"] = [x for x in cfg["canais"] if not (isinstance(x, dict) and x.get("id") == velho)]
                for k in ("hotwords", "temas", "jeito_de_falar", "aparencia_canais"):
                    if isinstance(cfg.get(k), dict) and velho in cfg[k]:
                        cfg[k] = {a: b for a, b in cfg[k].items() if a != velho}
                if cfg.get("canal_legado") == velho:
                    cfg["canal_legado"] = cid
                removido = velho
        cfg["pacote_importado_em"] = time.time()      # 1.6.2: "Primeiros passos" (importar o pacote do canal)
        config.salvar(cfg)
    if p["regras"] is not None:
        config.gravar_atomico(config.regras_do_canal(cid), p["regras"])
    n_refs = 0
    existentes = {r["id"]: r for r in referencias.listar()}
    for r in d.get("referencias") or []:
        if not isinstance(r, dict) or not r.get("nome"):
            continue
        rid = re.sub(r"[^a-z0-9_]+", "_", str(r.get("id") or r["nome"]).lower()).strip("_")[:40] or "ref"
        if rid in existentes and canais.canal_da_ref(existentes[rid], cfg) != cid:
            rid = f"{rid}_{cid}"[:48]
        ref = dict(existentes.get(rid) or {})
        ref.update({k: r[k] for k in ("nome", "links", "ativa", "guia", "resumo", "tema") if k in r})
        if "links" in r:                # só links http(s): "--opção" viraria comando no yt-dlp
            from .links_seguros import limpar_links
            ref["links"] = limpar_links(r["links"])
        ref.update(id=rid, canal=cid)
        ref.setdefault("videos", [])
        referencias.salvar(ref)
        n_refs += 1
    # 1.4.1: logo PNG e vistas da GoPro (quadro de referência vai para dados/vistas_ref, no D:)
    logo_png = False
    if p.get("logo_png") and (trocar_logo or not (config.MARCA / "logo.png").exists()):
        try:          # a mesma limpeza do envio pela tela: Pillow, sem borda transparente, no máximo 800 px
            from .efeitos_prontos_api import _processar_logo
            _processar_logo(p["logo_png"])
            logo_png = True
        except ValueError:
            logo_png = False          # logo estranha (gigante, estragada): fica a deste PC
    n_vistas = _importar_vistas(cid, d.get("vistas"), p.get("quadros") or {})
    logo = False
    if p["logo"] and (trocar_logo or _avatar() is None):
        ext, b = p["logo"]
        limpa = imagem_normalizada(b, "PNG" if ext == "png" else "JPEG")
        if limpa is not None:
            config.MARCA.mkdir(parents=True, exist_ok=True)
            for velho in (config.MARCA / "avatar.png", config.MARCA / "avatar.jpg"):
                velho.unlink(missing_ok=True)
            (config.MARCA / f"avatar.{ext}").write_bytes(limpa)
            logo = True
    return {"canal": cid, "criado": criado, "padrao": tornar_padrao, "removido": removido, "referencias": n_refs, "dias_atualizados": juntos, "logo": logo,
            "regras": p["regras"] is not None, "logo_png": logo_png, "vistas": n_vistas}


def imagem_normalizada(b: bytes, formato: str, maximo: int = 800) -> bytes | None:
    """Imagem do pacote regravada pelo Pillow (só os pixels), com no máximo `maximo` px no lado maior. None se não
    abrir, se o formato não bater ou se for gigante (bomba de pixels)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        with Image.open(io.BytesIO(b)) as im:
            if (im.format or "").upper() != formato:
                return None
            im.verify()
        with Image.open(io.BytesIO(b)) as im:
            img = im.convert("RGBA" if formato == "PNG" else "RGB")
    except Exception:  # noqa: BLE001  (estragada, bomba de pixels, formato trocado)
        return None
    img.thumbnail((maximo, maximo), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, formato, **({"optimize": True} if formato == "PNG" else {"quality": 88}))
    return out.getvalue()


def _importar_vistas(cid: str, vistas, quadros: dict) -> int:
    from . import vistas_canal
    if not isinstance(vistas, list) or not quadros:
        return 0
    pasta = config.DADOS / "vistas_ref"
    pasta.mkdir(parents=True, exist_ok=True)
    grupos: dict = {}
    for v in vistas[:MAX_VISTAS]:
        if not isinstance(v, dict) or v.get("arquivo") not in quadros or v.get("nome") not in ("estrada", "interior"):
            continue
        try:
            x, y, w, h = (float(v[k]) for k in ("x", "y", "w", "h"))
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 <= x < 1 and 0 <= y < 1 and 0.02 < w <= 1 and 0.05 < h <= 1):
            continue
        limpa = imagem_normalizada(quadros[v["arquivo"]], "JPEG")
        if limpa is None:
            continue
        destino = pasta / f"{cid}_{Path(v['arquivo']).name}"
        destino.write_bytes(limpa)
        cam = str(v.get("camera") or "desconhecida")[:80]
        grupos.setdefault(cam, {})[v["nome"]] = {"caminho": str(destino), "tempo": 0.0, "x": x, "y": y, "w": w, "h": h}
    if grupos:
        with config.trava(vistas_canal._arq()):
            mem = vistas_canal._ler()
            for cam, vs in grupos.items():
                atual = mem.get(f"{cid}|{cam}") or {}
                if not atual.get("vistas"):            # as deste PC ficam; o pacote só completa
                    mem[f"{cid}|{cam}"] = {"vistas": vs, "quando": time.time()}
            config.gravar_atomico(vistas_canal._arq(), json.dumps(mem, ensure_ascii=False, indent=1))
    return sum(len(v) for v in grupos.values())
