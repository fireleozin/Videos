"""1.7.3 — Desafio do canal (canais[i].desafio): o selo "DIA 12", "EP 5", "META 10K: 4.200 SEGUIDORES" ou um texto fixo.

Substitui a "série do canal" (canais[i].selo_serie e o formato antigo canais[i].meta de 13/12), que era a "meta do
ano" do canal do Danilo escrita no código. Agora serve a qualquer canal:

- tipos: "dias" (DIA N, com {de} = total de dias: "DIA 12/100"), "episodio" (EP N, avança no 1º RENDER do lote),
  "meta" (número com unidade livre: R$, kg, seguidores, km, livros…; soma do dia ou valor atual; sobe ou desce; valor
  inicial; prazo) e "texto" (texto fixo);
- prazo e ciclos: passou o prazo, o selo para de contar (fica como no último dia) e a tela oferece "Começar novo
  ciclo", que guarda o resultado em ciclos_anteriores. Nada muda sozinho;
- "vale para": cortes, edição completa ou os dois.

Compatibilidade (a 1.7.2 só conhece selo_serie):
- a config antiga vira desafio na leitura (migrar_legado), com o MESMO texto do selo ("DIA 12 · META 30K: R$ 8.400");
- todo desafio gravado grava junto um selo_serie equivalente (espelho_legado), para um PC na 1.7.2 (pacote ou
  downgrade) continuar mostrando o mesmo selo;
- se uma versão antiga mexer no selo_serie, a próxima leitura traz a mudança para o desafio (espelho_selo guarda o
  selo_serie que esta versão gravou por último).

O selo de um lote é decidido por UMA função (selo_do_lote), usada pelo render, pela revisão e pelo Destaq Cut, e
continua congelado por lote (pipeline.serie_do_lote grava lote.json.selo_serie no 1º render).
"""
from __future__ import annotations

import copy
import datetime as dt
import math
import re

VERSAO = 1
TIPOS = ("dias", "episodio", "meta", "texto")
VALE_PARA = ("os_dois", "cortes", "edicao")
LIMITE_SELO = 40
# onde a pílula aparece (o motor desenha em legendas._selos; o Destaq Cut usa isto para pôr a camada no lugar certo)
POSICAO = {"lugar": "topo", "comeca": "depois_do_gancho", "duracao_s": 3.0, "formato": "vertical"}
_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")

TEXTO_PADRAO = {
    "dias": "DIA {n}",
    "episodio": "EP {n}",
    "meta_antes": "DIA {n} · META {alvo_curto}: {unidade} {feito}",     # R$: "DIA 12 · META 30K: R$ 8.400"
    "meta_depois": "DIA {n} · {feito}/{alvo_curto} {unidade}",          # "DIA 12 · 4.200/10K SEGUIDORES"
    "texto": "",
}
def texto_padrao(tipo: str, lado: str | None = "antes") -> str:
    if tipo == "meta":
        return TEXTO_PADRAO["meta_depois" if lado == "depois" else "meta_antes"]
    return TEXTO_PADRAO.get(tipo, "")


PERGUNTA_PADRAO = "Quanto avançou hoje?"
PERGUNTA_MOTORISTA = "Quanto você fez hoje?"
TEXTO_DANILO_ANTIGO = "DIA {n} · META {total_curto}: R$ {acumulado}"

PADRAO = {
    "versao": VERSAO, "ligado": False, "tipo": "dias", "nome": "", "texto": TEXTO_PADRAO["dias"],
    "vale_para": "os_dois",
    "comeco": "", "total_dias": 0,                          # dias: começou em; {de} (0 = sem total)
    "n": 1, "avancar": "por_lote",                         # episodio: próximo número; "manual" = não avança
    "alvo": 0.0, "inicial": 0.0, "unidade": "R$", "unidade_lado": "antes", "casas": 0,
    "registro": "somar", "sentido": "subir", "prazo": "",
    "pergunta": PERGUNTA_PADRAO, "pedir_na_revisao": False, "ouvir_no_video": False,
    "feito": 0.0, "dias": {}, "dias_em": {},
    "ciclos_anteriores": [],
}
# marcadores aceitos no texto: novos + os antigos do selo_serie (o selo salvo do Danilo continua igual)
MARCADORES = ("n", "de", "feito", "alvo", "alvo_curto", "falta", "pct", "unidade",
              "acumulado", "total", "total_curto", "valor_total", "dia_n")
# encurtar antes de cortar (só quando passa do limite)
_ABREV = (("SEGUIDORES", "SEG."), ("SEGUIDOR", "SEG."), ("INSCRITOS", "INSC."), ("QUILÔMETROS", "KM"),
          ("QUILOMETROS", "KM"), ("EPISÓDIO", "EP"), ("EPISODIO", "EP"), ("VISUALIZAÇÕES", "VIEWS"))


# ---------------------------------------------------------------- utilidades
def hoje() -> dt.date:
    return dt.date.today()


def _data(v) -> dt.date | None:
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str) and _DATA.match(v):
        try:
            return dt.date.fromisoformat(v)
        except ValueError:
            return None
    return None


def _num(v, padrao: float = 0.0, minimo: float = -1e12, maximo: float = 1e12) -> float:
    try:
        n = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return padrao
    if not math.isfinite(n):
        return padrao
    return min(max(n, minimo), maximo)


def _int(v, padrao: int, minimo: int, maximo: int) -> int:
    return int(round(_num(v, padrao, minimo, maximo)))


def _bool(v, padrao: bool) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    if isinstance(v, str):
        t = v.strip().lower()
        if t in ("1", "true", "sim", "s", "yes", "on", "ligado"):
            return True
        if t in ("0", "false", "nao", "não", "n", "no", "off", "desligado", ""):
            return False
    return padrao


def fmt_num(v, casas: int = 0) -> str:
    """8400 -> "8.400"; 92.5 (casas=1) -> "92,5"; 80.0 (casas=1) -> "80". Igual ao selo antigo com casas=0."""
    n = _num(v, float("nan")) if v not in (None, "") else float("nan")
    if not math.isfinite(n):
        return ""
    casas = max(0, min(2, int(casas or 0)))
    txt = f"{abs(n):,.{casas}f}"
    if casas:
        txt = txt.rstrip("0").rstrip(".")
    txt = txt.replace(",", "#").replace(".", ",").replace("#", ".")
    return ("-" if n < 0 and txt.strip("0,.") else "") + txt


def fmt_curto(v) -> str:
    """30000 -> "30K"; 1500000 -> "1,5M" (mesmo cálculo do selo antigo)."""
    n = _num(v, float("nan"))
    if not math.isfinite(n):
        return str(v or "")
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "M"
    if n >= 1000:
        return f"{n / 1000:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "K"
    return fmt_num(n)


def caber(texto: str, limite: int = LIMITE_SELO) -> str:
    """O selo cabe na pílula: até `limite` caracteres. Passou: primeiro encurta unidades longas (SEGUIDORES -> SEG.),
    depois corta na última palavra inteira (nunca no meio da palavra) e tira o separador que sobrar no fim."""
    t = " ".join(str(texto or "").split())
    if len(t) <= limite:
        return t
    for longo, curto in _ABREV:
        t = re.sub(rf"(?i)(?<![\wÀ-ÿ]){longo}(?![\wÀ-ÿ])", curto, t)
    if len(t) <= limite:
        return t
    pedaco = t[:limite + 1]
    i = pedaco.rfind(" ")
    t = t[:i] if i > 0 else t[:limite]
    return t.rstrip(" ·:/|,;-–—").strip()


def _dias(d) -> dict:
    out = {}
    for k, v in (d or {}).items() if isinstance(d, dict) else ():
        if _DATA.match(str(k)):
            x = _num(v, float("nan"))
            if math.isfinite(x):
                out[str(k)] = round(x, 2)
    return dict(sorted(out.items())[-800:])


def _dias_em(d, dias: dict) -> dict:
    out = {}
    for k, v in (d or {}).items() if isinstance(d, dict) else ():
        if k in dias:
            x = _num(v, 0.0, 0.0)
            if x > 0:
                out[k] = x
    return out


def _ciclos(lista) -> list:
    out = []
    for c in lista if isinstance(lista, list) else []:
        if not isinstance(c, dict):
            continue
        out.append({"nome": str(c.get("nome") or "")[:60], "tipo": c.get("tipo") if c.get("tipo") in TIPOS else "meta",
                    "comeco": c.get("comeco") if _data(c.get("comeco")) else "",
                    "fim": c.get("fim") if _data(c.get("fim")) else "",
                    "alvo": round(_num(c.get("alvo")), 2), "inicial": round(_num(c.get("inicial")), 2),
                    "feito": round(_num(c.get("feito")), 2), "unidade": str(c.get("unidade") or "")[:16],
                    "unidade_lado": "depois" if c.get("unidade_lado") == "depois" else "antes",
                    "registro": "valor_atual" if c.get("registro") == "valor_atual" else "somar",
                    "sentido": "descer" if c.get("sentido") == "descer" else "subir",
                    "casas": _int(c.get("casas"), 0, 0, 2),
                    "dias_total": _int(c.get("dias_total"), 0, 0, 100000),
                    "selo_final": str(c.get("selo_final") or "")[:60],
                    "batida": bool(c.get("batida")), "fechado_em": _num(c.get("fechado_em"), 0.0, 0.0)})
    return out[-50:]


def normalizar(d: dict | None) -> dict:
    """Desafio com todos os campos, nos tipos e faixas certos (dado estranho vira o padrão; nunca levanta)."""
    d = d if isinstance(d, dict) else {}
    out = copy.deepcopy(PADRAO)
    out["ligado"] = _bool(d.get("ligado"), False)
    out["tipo"] = d.get("tipo") if d.get("tipo") in TIPOS else "dias"
    out["nome"] = " ".join(str(d.get("nome") or "").split())[:60]
    out["texto"] = str(d.get("texto") if d.get("texto") is not None else
                       texto_padrao(out["tipo"], d.get("unidade_lado")))[:80]
    out["vale_para"] = d.get("vale_para") if d.get("vale_para") in VALE_PARA else "os_dois"
    out["comeco"] = d.get("comeco") if _data(d.get("comeco")) else ""
    out["total_dias"] = _int(d.get("total_dias"), 0, 0, 100000)
    out["n"] = _int(d.get("n"), 1, 1, 1000000)
    out["avancar"] = "manual" if d.get("avancar") == "manual" else "por_lote"
    out["alvo"] = round(_num(d.get("alvo"), 0.0, 0.0), 2)
    out["inicial"] = round(_num(d.get("inicial"), 0.0), 2)
    out["unidade"] = " ".join(str(d.get("unidade") if d.get("unidade") is not None else "R$").split())[:16]
    out["unidade_lado"] = "depois" if d.get("unidade_lado") == "depois" else "antes"
    out["casas"] = _int(d.get("casas"), 0, 0, 2)
    out["registro"] = "valor_atual" if d.get("registro") == "valor_atual" else "somar"
    out["sentido"] = "descer" if d.get("sentido") == "descer" else "subir"
    out["prazo"] = d.get("prazo") if _data(d.get("prazo")) else ""
    out["pergunta"] = " ".join(str(d.get("pergunta") or "").split())[:80] or PERGUNTA_PADRAO
    out["pedir_na_revisao"] = _bool(d.get("pedir_na_revisao"), False)
    out["ouvir_no_video"] = _bool(d.get("ouvir_no_video"), False)
    out["feito"] = round(_num(d.get("feito"), 0.0), 2)
    out["dias"] = _dias(d.get("dias"))
    out["dias_em"] = _dias_em(d.get("dias_em"), out["dias"])
    out["ciclos_anteriores"] = _ciclos(d.get("ciclos_anteriores"))
    if "espelho_selo" in d:
        out["espelho_selo"] = copy.deepcopy(d["espelho_selo"]) if isinstance(d["espelho_selo"], dict) else None
    return out


# ---------------------------------------------------------------- migração e espelho (1.7.2)
def _canal(cfg: dict, cid: str | None) -> dict | None:
    for c in (cfg or {}).get("canais") or []:
        if isinstance(c, dict) and c.get("id") == cid:
            return c
    return None


def _canal_id(cfg: dict, canal: str | None) -> str:
    return str(canal or (cfg or {}).get("canal_atual") or (cfg or {}).get("canal_padrao") or "")


def migrar_legado(cfg: dict, cid: str | None) -> dict:
    """Desafio equivalente ao selo_serie/meta antigo do canal (config.selo_serie), com o MESMO texto do selo."""
    from . import config
    sel = config.selo_serie(cfg, cid)
    c = _canal(cfg, cid) or {}
    tipo_leg = str(sel.get("tipo") or "dia")
    alvo = _num(sel.get("valor_total"), 0.0, 0.0)
    if tipo_leg == "episodio":
        tipo = "episodio"
    elif tipo_leg == "livre":
        tipo = "texto"
    else:
        tipo = "meta" if alvo > 0 else "dias"
    motorista = str(c.get("tipo") or "") == "motorista" or cid == "danilo"
    comeco = sel.get("comeco") if _data(sel.get("comeco")) else ""
    ano = (_data(comeco) or hoje()).year
    d = {
        "ligado": sel.get("ligado"), "tipo": tipo, "texto": sel.get("texto"),
        "nome": {"meta": "Meta do ano" if motorista else "Meta", "dias": "Dias seguidos", "episodio": "Episódios",
                 "texto": "Selo"}[tipo],
        "comeco": comeco, "n": sel.get("n"), "avancar": "manual",      # o EP antigo não avançava sozinho
        "alvo": alvo, "feito": sel.get("acumulado"), "unidade": "R$", "unidade_lado": "antes",
        "registro": "somar", "sentido": "subir",
        "prazo": "",                       # 21/12: a dona decidiu "continua contando" (sem prazo)
        "pergunta": PERGUNTA_MOTORISTA if motorista else PERGUNTA_PADRAO,
        "pedir_na_revisao": tipo == "meta", "ouvir_no_video": tipo == "meta" and motorista,
        "dias": sel.get("dias"), "dias_em": sel.get("dias_em"),
    }
    out = normalizar(d)
    out["espelho_selo"] = copy.deepcopy(c.get("selo_serie")) if isinstance(c.get("selo_serie"), dict) else None
    return out


def _texto_legado(d: dict) -> str:
    """Texto do selo com os marcadores que a 1.7.2 conhece (unidade e total de dias viram texto fixo)."""
    trocas = {"feito": "{acumulado}", "alvo": "{total}", "alvo_curto": "{total_curto}",
              "unidade": str(d.get("unidade") or "").upper(), "de": fmt_num(d.get("total_dias")) if d.get("total_dias") else ""}
    return re.sub(r"\{(\w+)\}", lambda m: trocas.get(m.group(1), m.group(0)), str(d.get("texto") or ""))


def espelho_legado(d: dict) -> dict:
    """selo_serie equivalente (para PCs na 1.7.2: pacote e downgrade)."""
    d = normalizar(d)
    e = estado(d)
    tipo = {"dias": "dia", "meta": "dia", "episodio": "episodio", "texto": "livre"}[d["tipo"]]
    conta = d["tipo"] in ("dias", "meta") and bool(d["comeco"])
    out = {"ligado": d["ligado"], "tipo": tipo, "texto": _texto_legado(d), "n": e["n"] if conta else d["n"],
           "comeco": d["comeco"], "valor_total": d["alvo"], "acumulado": e["atual"]}
    if d["registro"] == "somar" and d["dias"]:
        out["dias"] = dict(d["dias"])
        out["dias_em"] = dict(d["dias_em"])
        out["acumulado"] = d["feito"]
    return out


def _trazer_do_legado(d: dict, velho: dict | None, novo: dict) -> dict:
    """Uma versão antiga (ou um pacote antigo) mudou o selo_serie depois do último espelho: traz o que mudou."""
    velho = velho if isinstance(velho, dict) else {}
    d = dict(d)

    def mudou(k):
        return k in novo and novo.get(k) != velho.get(k)
    if mudou("ligado"):
        d["ligado"] = _bool(novo["ligado"], d["ligado"])
    if mudou("texto"):
        d["texto"] = str(novo.get("texto") or "")
    if mudou("tipo"):
        t = {"episodio": "episodio", "livre": "texto"}.get(str(novo.get("tipo")))
        if t:
            d["tipo"] = t
        elif d["tipo"] in ("episodio", "texto"):
            d["tipo"] = "meta" if _num(novo.get("valor_total")) > 0 else "dias"
    if mudou("n"):
        d["n"] = novo["n"]
    if mudou("comeco"):
        d["comeco"] = novo.get("comeco") or ""
    if mudou("valor_total"):
        d["alvo"] = novo["valor_total"]
        if d["tipo"] == "dias" and _num(novo["valor_total"]) > 0:
            d["tipo"] = "meta"
    if mudou("acumulado"):
        d["feito"] = novo["acumulado"]
    if mudou("dias") or mudou("dias_em"):
        d["dias"] = novo.get("dias") if isinstance(novo.get("dias"), dict) else {}
        d["dias_em"] = novo.get("dias_em") if isinstance(novo.get("dias_em"), dict) else {}
    out = normalizar(d)
    out["espelho_selo"] = copy.deepcopy(novo)
    return out


def do_canal(cfg: dict, canal: str | None = None) -> dict:
    """O desafio do canal, sempre completo. Sem `desafio` gravado: o equivalente do selo_serie/meta antigo."""
    cid = _canal_id(cfg, canal)
    c = _canal(cfg, cid)
    if c is None or not isinstance(c.get("desafio"), dict):
        return migrar_legado(cfg, cid)
    d = c["desafio"]
    sel = c.get("selo_serie")
    if isinstance(sel, dict) and sel != d.get("espelho_selo"):
        return _trazer_do_legado(normalizar(d), d.get("espelho_selo"), sel)
    return normalizar(d)


def gravar(c: dict, d: dict) -> dict:
    """Grava o desafio no canal (dict do config) e o selo_serie equivalente junto (PCs na 1.7.2)."""
    d = normalizar(d)
    esp = espelho_legado(d)
    d["espelho_selo"] = copy.deepcopy(esp)
    c["desafio"] = d
    c["selo_serie"] = esp
    return d


def migrar_cfg(cfg: dict) -> bool:
    """Na leitura da config: canal com selo_serie/meta antigo e sem desafio ganha o desafio (uma vez; o prazo da meta
    fica fixo no ano em que migrou). O selo_serie e a meta antigos ficam como estão. True = mudou."""
    mudou = False
    for c in (cfg or {}).get("canais") or []:
        if not isinstance(c, dict) or isinstance(c.get("desafio"), dict):
            continue
        if isinstance(c.get("meta"), dict) or isinstance(c.get("selo_serie"), dict):
            try:
                c["desafio"] = migrar_legado(cfg, c.get("id"))
                mudou = True
            except Exception:  # noqa: BLE001  (config estranha: fica no formato antigo, lido na hora)
                continue
    return mudou


# ---------------------------------------------------------------- cálculo
def fim(d: dict) -> dt.date | None:
    """Último dia do ciclo: o prazo; no tipo "dias" com total, o dia N = total."""
    p = _data(d.get("prazo"))
    if p:
        return p
    c = _data(d.get("comeco"))
    if d.get("tipo") == "dias" and c and int(d.get("total_dias") or 0) > 0:
        return c + dt.timedelta(days=int(d["total_dias"]) - 1)
    return None


def _valor_no_dia(d: dict, dia: dt.date) -> float:
    dias = d.get("dias") or {}
    chave = dia.isoformat()
    if d.get("registro") == "valor_atual":
        antes = [k for k in dias if k <= chave]
        if antes:
            return float(dias[max(antes)])
        return float(d.get("feito") if not dias else d.get("inicial") or 0)
    total = sum(float(v) for v in dias.values())
    base = float(d.get("feito") or 0) - total          # o que já havia antes de anotar dia a dia
    return round(base + sum(float(v) for k, v in dias.items() if k <= chave), 2)


def estado(d: dict, data=None) -> dict:
    """Números do desafio num dia (padrão: hoje). Passado o fim do ciclo, tudo fica como no último dia."""
    dia = _data(data) or hoje()
    f = fim(d)
    terminou = bool(f and dia > f)
    ate = f if terminou else dia
    comeco = _data(d.get("comeco"))
    if d.get("tipo") in ("dias", "meta") and comeco:
        n = max(1, (ate - comeco).days + 1)
    else:
        n = int(d.get("n") or 1)
    atual = _valor_no_dia(d, ate)
    alvo, inicial = float(d.get("alvo") or 0), float(d.get("inicial") or 0)
    if d.get("registro") == "valor_atual":
        if d.get("sentido") == "descer":
            faixa, feito_rel, falta = inicial - alvo, inicial - atual, atual - alvo
        else:
            faixa, feito_rel, falta = alvo - inicial, atual - inicial, alvo - atual
    else:
        faixa, feito_rel, falta = alvo, atual, alvo - atual
    pct = (feito_rel / faixa * 100) if faixa > 0 else None
    return {"data": dia.isoformat(), "n": n, "atual": round(atual, 2), "falta": round(max(falta, 0), 2),
            "pct": None if pct is None else max(0.0, min(pct, 999.0)), "batida": bool(faixa > 0 and feito_rel >= faixa),
            "fim": f.isoformat() if f else "", "terminou": terminou,
            "dias_restantes": (f - dia).days if f and not terminou else None,
            "valor_do_dia": (d.get("dias") or {}).get(dia.isoformat())}


def valores(d: dict, data=None, n: int | None = None) -> dict:
    """Valor de cada marcador do selo nesse dia."""
    e = estado(d, data)
    nn = n if n is not None else e["n"]
    casas = int(d.get("casas") or 0)
    alvo = d.get("alvo") or 0
    pct = "" if e["pct"] is None else f"{e['pct']:.0f}%"
    return {"n": fmt_num(nn), "dia_n": fmt_num(nn), "de": fmt_num(d.get("total_dias")) if d.get("total_dias") else "",
            "feito": fmt_num(e["atual"], casas), "acumulado": fmt_num(e["atual"], casas),
            "alvo": fmt_num(alvo, casas), "total": fmt_num(alvo, casas), "valor_total": fmt_num(alvo, casas),
            "alvo_curto": fmt_curto(alvo), "total_curto": fmt_curto(alvo),
            "falta": fmt_num(e["falta"], casas), "pct": pct, "unidade": str(d.get("unidade") or "").upper()}


def texto_cru(d: dict, data=None, n: int | None = None) -> str:
    """Texto com os marcadores trocados, ANTES de caber em 40 caracteres (a tela avisa quando passa)."""
    from . import legendas
    v = valores(d, data, n)
    t = re.sub(r"\{(\w+)\}", lambda m: v.get(m.group(1), m.group(0)), str(d.get("texto") or ""))
    return legendas.texto_tela(t)


def texto_do_selo(d: dict, data=None, n: int | None = None) -> str:
    """O texto como sai no vídeo (vazio se desligado). Marcador desconhecido fica como está (nunca quebra)."""
    if not d.get("ligado"):
        return ""
    return caber(texto_cru(d, data, n))


def vale(d: dict, modo: str | None) -> bool:
    """O selo vale para este modo de lote ("cortes" ou "edicao")?"""
    v = d.get("vale_para") or "os_dois"
    return v == "os_dois" or v == ("edicao" if modo == "edicao" else "cortes")


def pergunta_do_dia(d: dict, data: str) -> str:
    """"Quanto você fez hoje?" -> "Quanto você fez em 13/12?" (a pergunta do canal, no dia da gravação)."""
    p = str(d.get("pergunta") or PERGUNTA_PADRAO).strip()
    quando = f"{data[8:10]}/{data[5:7]}"
    if re.search(r"(?i)\bhoje\b", p):
        return re.sub(r"(?i)\bhoje\b", f"em {quando}", p, count=1)
    return f"{p.rstrip('?').rstrip()} em {quando}?"


def pede_valor(d: dict) -> bool:
    """A revisão pergunta o valor do dia? Só meta que soma, com "pedir na revisão" ligado."""
    return bool(d.get("ligado") and d.get("tipo") == "meta" and d.get("registro") == "somar"
                and d.get("pedir_na_revisao"))


def selo_do_lote(cfg: dict, dados_lote: dict | None, canal: str | None = None, data: str | None = None) -> dict:
    """O selo do desafio de UM lote. Única função que decide o texto (render, revisão e Destaq Cut, que põe como
    camada em `posicao`). Não grava nada.

    {mostrar, texto, congelado, data, ep, pendente: {data, canal, pergunta, unidade, unidade_lado} | None,
     terminou: {fim, nome} | None, posicao}"""
    dados_lote = dados_lote or {}
    cid = _canal_id(cfg, canal or dados_lote.get("canal"))
    d = do_canal(cfg, cid)
    data = data or dados_lote.get("dia") or dados_lote.get("data_gravacao") or (cfg or {}).get("data_gravacao")
    data = data if isinstance(data, str) and _DATA.match(data) else None
    out = {"mostrar": False, "texto": "", "congelado": False, "data": data, "ep": None, "pendente": None,
           "terminou": None, "posicao": dict(POSICAO), "tipo": d["tipo"]}
    if not d["ligado"] or not vale(d, dados_lote.get("modo")):
        return out
    from . import legendas
    if data and pede_valor(d):
        e = estado(d, data)
        if not e["terminou"] and e["valor_do_dia"] is None:
            out["pendente"] = {"data": data, "canal": cid, "pergunta": pergunta_do_dia(d, data),
                               "unidade": d["unidade"], "unidade_lado": d["unidade_lado"], "casas": d["casas"]}
    if data:
        e = estado(d, data)
        if e["terminou"]:
            out["terminou"] = {"fim": e["fim"], "nome": d["nome"] or "O desafio"}
    fixo = dados_lote.get("selo_serie")
    if isinstance(fixo, dict) and isinstance(fixo.get("texto"), str):
        texto = caber(legendas.texto_tela(fixo["texto"]))
        ep = fixo.get("ep") if isinstance(fixo.get("ep"), int) else None
        return dict(out, mostrar=bool(texto), texto=texto, congelado=True, ep=ep)
    ep = d["n"] if d["tipo"] == "episodio" else None
    texto = texto_do_selo(d, data, ep)
    return dict(out, mostrar=bool(texto), texto=texto, ep=ep)


# ---------------------------------------------------------------- mudanças (chamadas com a config travada)
def anotar(d: dict, valor: float, data: str, quando: float) -> dict:
    """Valor do dia ("Quanto avançou hoje?"). Soma: o feito muda pela diferença; valor atual: o feito é o do dia
    anotado mais recente."""
    d = dict(d)
    dias = dict(d.get("dias") or {})
    antes = float(dias.get(data) or 0)
    dias[data] = round(float(valor), 2)
    dias = dict(sorted(dias.items())[-800:])
    em = {k: v for k, v in (d.get("dias_em") or {}).items() if k in dias}
    em[data] = quando
    d["dias"], d["dias_em"] = dias, em
    if d.get("registro") == "valor_atual":
        d["feito"] = dias[max(dias)]
    else:
        d["feito"] = round(float(d.get("feito") or 0) - antes + float(valor), 2)
    return d


def _depois(data: dt.date, anos: int) -> dt.date:
    try:
        return data.replace(year=data.year + anos)
    except ValueError:                       # 29/02
        return data.replace(year=data.year + anos, day=28)


def _fecha(d: dict) -> dt.date:
    """Último dia do ciclo que vai ser fechado: o fim, se já passou; antes disso (recomeçar antes do prazo), ontem."""
    f, h = fim(d), hoje()
    return f if f and f < h else h - dt.timedelta(days=1)


def sugestao_novo_ciclo(d: dict) -> dict:
    """Começo, prazo e meta sugeridos para o próximo ciclo (a pessoa confirma ou muda)."""
    f = _fecha(d)
    comeco = f + dt.timedelta(days=1)
    c0, p = _data(d.get("comeco")), _data(d.get("prazo"))
    if p and p.month == 12 and p.day == 31:
        prazo = dt.date(comeco.year, 12, 31)                     # "no ano": até 31/12 do ano novo
    elif c0 and p:
        prazo = comeco + (p - c0)                               # mesmo tamanho do ciclo anterior
    elif c0 and d.get("tipo") == "dias" and d.get("total_dias"):
        prazo = None                                              # dias: o fim sai do total de dias
    else:
        prazo = _depois(comeco, 1) - dt.timedelta(days=1)
    e = estado(d, f)
    return {"comeco": comeco.isoformat(), "prazo": prazo.isoformat() if prazo else "", "alvo": d.get("alvo") or 0,
            "inicial": e["atual"] if d.get("registro") == "valor_atual" else 0,
            "nome": d.get("nome") or ""}


def novo_ciclo(d: dict, pedido: dict | None = None) -> dict:
    """Fecha o ciclo atual (guarda período, meta e resultado em ciclos_anteriores) e começa outro: DIA 1 no começo
    novo, feito zerado. Valores anotados DEPOIS do fim do ciclo velho passam para o novo (já eram do ciclo novo)."""
    import time
    pedido = pedido if isinstance(pedido, dict) else {}
    d = normalizar(d)
    sug = sugestao_novo_ciclo(d)
    f = _fecha(d)
    e = estado(d, f)
    vals = valores(d, f)
    registro = {"nome": d["nome"], "tipo": d["tipo"], "comeco": d["comeco"], "fim": f.isoformat(),
                "alvo": d["alvo"], "inicial": d["inicial"], "feito": e["atual"], "unidade": d["unidade"],
                "unidade_lado": d["unidade_lado"], "registro": d["registro"], "sentido": d["sentido"],
                "casas": d["casas"], "dias_total": e["n"], "batida": e["batida"],
                "selo_final": caber(re.sub(r"\{(\w+)\}", lambda m: vals.get(m.group(1), m.group(0)), d["texto"])),
                "fechado_em": time.time()}
    novo = dict(d)
    novo["ciclos_anteriores"] = (d["ciclos_anteriores"] + [registro])[-50:]
    comeco = pedido.get("comeco") if _data(pedido.get("comeco")) else sug["comeco"]
    novo["comeco"] = comeco
    if "prazo" in pedido:
        novo["prazo"] = pedido["prazo"] if _data(pedido.get("prazo")) else ""
    else:
        novo["prazo"] = sug["prazo"]
    if "alvo" in pedido:
        novo["alvo"] = _num(pedido.get("alvo"), d["alvo"], 0.0)
    if pedido.get("nome"):
        novo["nome"] = pedido["nome"]
    if "total_dias" in pedido:
        novo["total_dias"] = pedido["total_dias"]
    resto = {k: v for k, v in d["dias"].items() if k >= comeco}
    novo["dias"] = resto
    novo["dias_em"] = {k: v for k, v in d["dias_em"].items() if k in resto}
    if d["registro"] == "valor_atual":
        novo["inicial"] = _num(pedido.get("inicial"), e["atual"]) if "inicial" in pedido else e["atual"]
        novo["feito"] = resto[max(resto)] if resto else novo["inicial"]
    else:
        novo["feito"] = round(sum(resto.values()), 2)
    novo["n"] = 1 if d["tipo"] in ("dias", "meta") else d["n"]
    return normalizar(novo)


def para_ui(d: dict, data=None) -> dict:
    """O desafio como a tela usa: os campos + o estado de hoje + o texto do selo (e se passou de 40 caracteres)."""
    d = normalizar(d)
    d.pop("espelho_selo", None)
    e = estado(d, data)
    cru = texto_cru(d, data, d["n"] if d["tipo"] == "episodio" else None)
    return dict(d, estado=e, selo_hoje=caber(cru), selo_tamanho=len(cru), selo_cortado=len(cru) > LIMITE_SELO,
                sugestao_novo_ciclo=sugestao_novo_ciclo(d) if e["terminou"] else None)
