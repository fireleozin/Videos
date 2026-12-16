"""1.6.2 (R3): "Buscar na fala". Procura uma palavra ou frase nas transcrições que o app já fez (cache), sem IA.

Tolerante como uma pessoa espera: sem acento e sem maiúscula ("mercedes" acha "Mercedes"), número escrito de
qualquer jeito ("trinta mil" = "30 mil" = "30.000"; "duzentos" = "200") e a última palavra pela metade ("fatur"
acha "faturei", "faturamento"). Busca um lote, vários ou todos (a rota recebe a lista; a tela usa o lote aberto).
Também devolve o pedaço sugerido para "Criar corte daqui" (uns 3 s antes até uns 17 s depois, nas pontas das
frases quando dá)."""
from __future__ import annotations

import re
from pathlib import Path

from . import config, numeros

ANTES_S, DEPOIS_S = 3.0, 17.0          # pedaço sugerido para "Criar corte daqui" (~20 s: passa dos 14 s mínimos)
PAUSA_FRASE = 0.8
_FIM = re.compile(r"[.?!…]+[\"')\]”’»]*$")


def _tok(palavra: str) -> str:
    """Palavra -> forma de comparar: sem acento, minúscula, só letras e algarismos ("Você," -> "voce")."""
    return re.sub(r"^r\$", "", numeros._n(str(palavra))).replace("$", "")


def _dobrar_numeros(toks: list) -> list:
    """[(token, i_ini, i_fim)] com os números juntados num token só ("trinta", "mil" -> "#30000"). O "um"/"uma"
    sozinho fica palavra (artigo)."""
    try:
        achados = numeros.numeros_no_texto(toks, dinheiro=False)
    except Exception:  # noqa: BLE001
        achados = []
    por_ini = {n.i0: n for n in achados if not n.aprox}
    out, i = [], 0
    while i < len(toks):
        n = por_ini.get(i)
        if n is not None:
            v = n.valor
            out.append((f"#{int(v) if v == int(v) else v}", i, n.i1))
            i = n.i1 + 1
        else:
            if toks[i]:
                out.append((toks[i], i, i))
            i += 1
    return out


def preparar_consulta(q: str) -> list:
    """"Trinta mil reais" -> ["#30000", "reais"]. "30.000" e "30 mil" dão o mesmo."""
    brutos = re.findall(r"R\$|[\wÀ-ú$.,]+", str(q or ""))
    toks = []
    for b in brutos:
        # "30.000" e "1.500,50" são um número; "fim." é palavra com ponto
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?|\d+(,\d+)?", b):
            toks.append(re.sub(r",\d+$", "", b).replace(".", ""))
        else:
            toks.append(_tok(b))
    return [t for t, _a, _b in _dobrar_numeros([t for t in toks if t])]


def _tokens_da_fala(palavras: list) -> tuple:
    """(dobrados [(token, i0, i1)], palavras ordenadas) de uma transcrição."""
    ws = sorted((w for w in palavras or [] if isinstance(w, (list, tuple)) and len(w) >= 3), key=lambda w: float(w[0]))
    toks = []
    for w in ws:
        txt = str(w[2]).strip()
        if re.fullmatch(r"(R\$\s?)?\d{1,3}(\.\d{3})+(,\d+)?", txt):        # "30.000" / "R$ 1.500,00"
            toks.append(re.sub(r",\d+$", "", txt).replace(".", "").replace("R$", "").strip())
        else:
            toks.append(_tok(txt))
    return _dobrar_numeros(toks), ws


def _bate(tok: str, alvo: str, ultimo: bool) -> bool:
    if tok == alvo:
        return True
    # a última palavra pela metade ("fatur" -> "faturei"); número só bate inteiro
    return ultimo and not alvo.startswith("#") and len(alvo) >= 3 and tok.startswith(alvo)


def achar(palavras: list, consulta: list) -> list:
    """[(i_palavra_ini, i_palavra_fim)] das ocorrências da consulta (lista de tokens) na transcrição."""
    if not consulta:
        return []
    dob, _ws = _tokens_da_fala(palavras)
    out, n = [], len(consulta)
    for k in range(len(dob) - n + 1):
        if all(_bate(dob[k + j][0], consulta[j], j == n - 1) for j in range(n)):
            out.append((dob[k][1], dob[k + n - 1][2]))
    return out


def _fim_de_frase(ws: list, i: int) -> bool:
    if i >= len(ws) - 1:
        return True
    return bool(_FIM.search(str(ws[i][2]).strip())) or float(ws[i + 1][0]) - float(ws[i][1]) > PAUSA_FRASE


def pedaco_sugerido(ws: list, i0: int, i1: int, duracao: float = 0.0) -> tuple:
    """(início, fim) para "Criar corte daqui": ~3 s antes até ~17 s depois, encaixado no começo/fim de frase."""
    t, t_fim = float(ws[i0][0]), float(ws[i1][1])
    ini = max(0.0, t - ANTES_S)
    # começo de frase mais perto do alvo, entre 8 s antes e o próprio achado
    comecos = [float(ws[j][0]) for j in range(0, i0 + 1) if (j == 0 or _fim_de_frase(ws, j - 1))
               and t - 8.0 <= float(ws[j][0]) <= t]
    if comecos:
        ini = max(0.0, min(comecos, key=lambda x: abs(x - (t - ANTES_S))) - 0.25)
    fim = t + DEPOIS_S
    fins = [float(ws[j][1]) for j in range(i1, len(ws)) if _fim_de_frase(ws, j)
            and t + 14.0 <= float(ws[j][1]) <= t + 27.0]
    if fins:
        fim = min(fins, key=lambda x: abs(x - (t + DEPOIS_S))) + 0.3
    if duracao:
        fim = min(fim, duracao)
    fim = max(fim, min(t_fim + 1.0, duracao or t_fim + 1.0), ini + 1.0)
    return round(ini, 2), round(fim, 2)


def _cortes_com(plano: dict, video: str, t: float) -> list:
    out = []
    itens = [plano["edicao"]] if plano.get("modo") == "edicao" and isinstance(plano.get("edicao"), dict) \
        else [c for c in plano.get("cortes") or [] if isinstance(c, dict)]
    for c in itens:
        for tr in c.get("trechos") or []:
            try:
                if tr.get("video") == video and float(tr["inicio"]) <= t < float(tr["fim"]):
                    out.append({"id": c.get("id"), "horario": c.get("horario") or "", "aprovado": bool(c.get("aprovado", True))})
                    break
            except (KeyError, TypeError, ValueError):
                continue
    return out


def _lotes(ids) -> list:
    if ids:
        return list(ids)
    if not config.LOTES.is_dir():
        return []
    return sorted((p.name for p in config.LOTES.iterdir() if (p / "lote.json").is_file()), reverse=True)


def buscar(q: str, ids: list | None = None, limite: int = 200) -> dict:
    from . import pipeline, transcrever   # noqa: PLC0415
    consulta = preparar_consulta(q)
    res, total = [], 0
    for lote in _lotes(ids):
        dados = pipeline.ler(lote, "lote.json", {}) or {}
        if not dados:
            continue
        cfg = pipeline.cfg_do_lote(dados)
        plano = pipeline.ler(lote, "plano.json") or {}
        for n_v, v in enumerate(dados.get("videos") or [], 1):
            if not isinstance(v, dict) or not v.get("id"):
                continue
            try:
                tr = transcrever.em_cache(v.get("caminho") or "", cfg) or {}
            except Exception:  # noqa: BLE001  (vídeo apagado: a transcrição dele não dá para achar)
                continue
            _dob, ws = _tokens_da_fala(tr.get("palavras") or [])
            for i0, i1 in achar(ws, consulta):
                total += 1
                if len(res) >= limite:
                    continue
                ini, fim = pedaco_sugerido(ws, i0, i1, float(v.get("duracao") or tr.get("duracao") or 0))
                res.append({
                    "lote": lote, "video": v["id"], "video_n": n_v, "nome": Path(str(v.get("nome") or "")).name,
                    "inicio": round(float(ws[i0][0]), 2), "fim": round(float(ws[i1][1]), 2),
                    "antes": " ".join(str(w[2]).strip() for w in ws[max(0, i0 - 7):i0]),
                    "achado": " ".join(str(w[2]).strip() for w in ws[i0:i1 + 1]),
                    "depois": " ".join(str(w[2]).strip() for w in ws[i1 + 1:i1 + 9]),
                    "frase_ini": ini, "frase_fim": fim, "cortes": _cortes_com(plano, v["id"], float(ws[i0][0]))})
    return {"q": q, "consulta": consulta, "resultados": res, "total": total, "mais": total > len(res)}
