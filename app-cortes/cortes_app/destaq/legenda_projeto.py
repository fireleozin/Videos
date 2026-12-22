"""A legenda e os textos do projeto do Destaq Cut num .ass, sem abrir vídeo: é o que a tela mostra na hora.

`ass_do_projeto` e o render (renderizar._renderizar_corte, com corte["manter_tudo"]) passam pelas MESMAS funções daqui
(`contar`, `montar_palavras`, `planos_e_rostos` e `escrever`): por isso o arquivo sai igual, byte a byte.

O que a tela precisa passar igual ao render: `infos[v]["dur"]` sem arredondar (midia.info), `fps` (60 se o primeiro vídeo
tiver 50 ou mais e a saída for "auto"; senão 30; a prévia do render nunca passa de 30) e os riscos já com a `emenda`
gravada (pausas.gravar_emendas).

Campos opcionais lidos de corte["base"][video]["enquadramento"] (quem grava é o destaq/base.py), tudo no tempo do vídeo
de ORIGEM:
  "formato": "vertical" | "horizontal"  para qual quadro foi gravado (sem ele, o do projeto; outro formato é ignorado)
  "modo":    "auto"|"rosto"|"duplo"|"cinema"  escolha deste vídeo (sem ele, corte["modo"])
  "planos":  [[s, "rosto"|"duplo"|"cinema"|"vertical"], ...]  onde o enquadramento muda (o primeiro vale desde o começo)
  "rostos":  [[s, [[cx, cy, meia_altura], ...]], ...]  rostos no QUADRO FINAL, de 0 a 1 (cx e meia_altura como em
             renderizar._rostos_finais); amostra vazia = ninguém ali
Com um trecho só cobrindo o vídeo inteiro, são os mesmos dados de renderizar._inicios_planos e _rostos_no_tempo.
corte["base"][video]["outras_vozes"] = [[ini, fim], ...] (opcional): falas de outra pessoa, para a cor por voz.

Só o 9:16 de vídeo deitado em modo auto, rosto ou duplo SEM "planos" gravados depende da imagem: aí `ass_do_projeto`
devolve "exato": False (a altura da legenda pode mudar no vídeo final).
"""
from __future__ import annotations

import re
import time
from bisect import bisect_left
from pathlib import Path

from .. import config, legendas, pausas, privacidade
from . import tempo, textos as textos_na_tela

APELIDOS = {"tamanho": "tamanho_pct", "altura": "pos_y_pct", "palavras_por_vez": "max_palavras"}
ESCRITAS = ("algarismo", "extenso")


# ------------------------------------------------------------------ aparência
def aparencia(ap: dict, corte: dict) -> dict:
    """A aparência pronta do canal com a do projeto por cima (corte["aparencia"]). Aceita as chaves da aparência e os nomes
    das regras do contrato (tamanho, altura, palavras_por_vez, dinheiro {cor, prefixo}); valor inválido fica de fora.
    Sem "aparencia" e sem "manter_tudo", devolve a mesma."""
    extra = corte.get("aparencia") if isinstance(corte.get("aparencia"), dict) else {}
    if not extra and not corte.get("manter_tudo"):
        return ap
    leg = {}
    for k, v in (extra.get("legenda") if isinstance(extra.get("legenda"), dict) else {}).items():
        if k == "dinheiro" and isinstance(v, dict):
            leg.update({"cor_dinheiro": v.get("cor"), "prefixo_dinheiro": v.get("prefixo")})
        else:
            leg[APELIDOS.get(k, k)] = v
    for k in list(leg):
        v = leg[k]
        if v is None or (k in ("cor", "cor_destaque", "cor_dinheiro") and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(v))) \
                or (k in ("hora", "numeros") and v not in ESCRITAS) or (k == "estilo" and v not in config.ESTILOS_LEGENDA):
            del leg[k]
        elif k in ("caixa_alta", "fundo", "ligada", "prefixo_dinheiro"):
            leg[k] = config._booleano(v, k == "ligada")
    out = config._conforme_padrao(config.mesclar(ap, dict(extra, legenda=leg)), config.APARENCIA)
    out["legenda"]["_projeto"] = frozenset(leg)
    if corte.get("manter_tudo"):         # dinheiro verde é regra fixa do canal: vale em todo estilo de legenda
        out["legenda"].setdefault("cor_dinheiro", legendas.COR_VERDE)
    return out


def mostrar(corte: dict, ap: dict) -> bool:
    return bool(corte.get("legendas", True)) and ap["legenda"].get("ligada") is not False


# ------------------------------------------------------------------ palavras
def palavras_do_trecho(palavras: list, duvidosas: list, outras: list, ws: list, *, video: str, i: int, offset: float,
                       ints: list, itens_ocultar: list, cfg: dict, riscos: list | None = None, continua: bool = False,
                       sensiveis: list = (), plano_v2: bool = True, liberados: list = (), outras_vozes: list = ()) -> None:
    """Põe em `palavras` [(ini, fim, texto, i)] as palavras do trecho `i` no tempo do vídeo montado, com o que é escondido e
    os palavrões disfarçados; `duvidosas` e `outras` recebem as faixas de tempo delas. ws = as palavras do vídeo, já com as
    trocas da pessoa. ints = [(ini, fim)] que ficou, na origem. riscos != None: projeto do Destaq Cut (a palavra é de quem
    tem o meio dela). É a única montagem de palavras do app: o render e a prévia da tela passam por aqui."""
    from .. import renderizar as R
    oc_vid = [(oa, ob, acao) for oa, ob, _mot, ov, acao in itens_ocultar if ov in (None, video)]
    # palavrão (1.4.1): bipe no áudio, mas a legenda mostra a palavra mascarada (C*RALHO), não "•••"
    oc_palavrao = [(oa, ob) for oa, ob, mot, ov, acao in itens_ocultar
                   if ov in (None, video) and mot == "palavrao" and acao == "bipar"]
    folga_ini = 0.0 if continua else 0.05                # plano seguinte do mesmo trecho: a palavra é do anterior
    comeco, final = ints[0][0], ints[-1][1]
    ult_oculta = None
    for w in ws:
        if riscos is not None:
            if w[0] >= final or max(w[0], w[1]) < comeco:         # longe do trecho: nem faz a conta
                continue
            faixa = tempo.palavra_no_trecho(w, ints, riscos)
            if not faixa:
                continue
            ini, fim = faixa
        else:
            if not comeco - folga_ini <= w[0] < final:
                continue
            ini = pausas.mapear(max(w[0], comeco), ints)
            if ini is None:
                continue
            fim = pausas.mapear(min(w[1], final) - 0.001, ints)
            fim = ini + 0.1 if fim is None or fim <= ini else fim
        palavrao = any(w[0] < ob and pausas._fim_real(w) > oa for oa, ob in oc_palavrao)
        acoes = {ac for oa, ob, ac in oc_vid if w[0] < ob and pausas._fim_real(w) > oa
                 and not (palavrao and (oa, ob) in oc_palavrao)}
        if len(w) > 4 and w[4] == "troca":    # 1.6.2: a pessoa escreveu: nada de ••• nem "fora da legenda"
            acoes -= {"mascarar", "sem_legenda"}
        oculta = privacidade.dentro(w[0], sensiveis) or bool(acoes & {"bipar", "mascarar"})
        if oculta and ult_oculta is not None and palavras and palavras[-1][2] == "•••" \
                and palavras[-1][3] == i and offset + ini - palavras[-1][1] < 0.6:
            # endereço de várias palavras: um "•••" só, do começo ao fim
            palavras[-1] = (palavras[-1][0], offset + max(fim, ini + 0.1), "•••", i)
            continue
        # palavra duvidosa do Whisper ("ruchada"): no plano 2 quem decide é a seleção (item "sem_legenda" do
        # "ocultar", que a revisão mostra e pode liberar); só o plano antigo decide aqui, e respeita o liberado
        if not oculta and not plano_v2 and legendas.palavra_duvidosa(w, cfg) and not R._liberado(
                {"video": video, "inicio": float(w[0]), "acao": "sem_legenda"}, liberados):
            continue
        texto = "•••" if oculta else (R._mascarar_palavrao(w[2], cfg) if palavrao else w[2])
        palavras.append((offset + ini, offset + max(fim, ini + 0.1), texto, i))
        ult_oculta = True if oculta else None
        if "sem_legenda" in acoes and not oculta:    # áudio normal; a palavra fica fora da legenda
            duvidosas.append((offset + ini - 0.01, offset + max(fim, ini + 0.1)))
        if any(va <= w[0] < vb for va, vb in outras_vozes):
            outras.append((offset + ini - 0.01, offset + max(fim, ini + 0.1)))


def contar(corte: dict, trechos: list, falas: dict, duracoes: dict, fps: int, ouvido: dict | None = None) -> dict:
    """tempo.calcular do projeto, com o nome que cada trecho tem na tela. ouvido = {video: s} dos que ainda estão sendo ouvidos."""
    return tempo.calcular(dict(corte, trechos=[dict(t, id=t.get("id") or f"t{t['_oi'] + 1}") for t in trechos]), falas,
                          infos_do_tempo(duracoes, ouvido), fps)


def infos_do_tempo(duracoes: dict, ouvido: dict | None = None) -> dict:
    o = ouvido if isinstance(ouvido, dict) else {}
    return {v: {"dur": d, **({"ouvido": o[v]} if o.get(v) is not None else {})} for v, d in duracoes.items()}


def _pecas(calc: dict, trechos: list) -> list:
    """Os pedaços como o render monta: [{i, video, ints (na origem), offset (no montado), cont}]."""
    fps, em, out = calc["fps"], 0, []
    for i, p in enumerate(tempo.trechos_do_render(calc)):
        out.append({"i": i, "video": trechos[p["k"]]["video"], "offset": em / fps, "cont": p["cont"],
                    "ints": [(p["a"] + x / fps, p["a"] + y / fps) for x, y in p["rel"]]})
        em += sum(y - x for x, y in p["rel"]) + p["congela"]
    return out


def montar_palavras(corte: dict, pecas: list, falas: dict, cfg: dict, outras_vozes: dict) -> tuple:
    """(palavras, duvidosas, outras) do projeto inteiro. As trocas de câmera não dividem os blocos da legenda."""
    from .. import renderizar as R
    palavras, duvidosas, outras, prontas = [], [], [], {}
    itens = R._itens_ocultar(corte)
    for p in pecas:
        v = p["video"]
        if v not in prontas:
            prontas[v] = (legendas.aplicar_trocas(falas.get(v) or [], corte.get("legenda_trocas"), v, cfg=cfg),
                          tempo.riscos_do_video(corte, v))
        ws, riscos = prontas[v]
        palavras_do_trecho(palavras, duvidosas, outras, ws, video=v, i=p["i"], offset=p["offset"], ints=p["ints"],
                           itens_ocultar=itens, cfg=cfg, riscos=riscos, continua=p["cont"],
                           outras_vozes=outras_vozes.get(v) or ())
    return palavras, duvidosas, outras


# ------------------------------------------------------------------ narração gravada (contrato 8.1)
BURACO_NARRACAO_S = 1.0          # buraco maior que isso entre as frases da narração: volta a legenda da cena


def narracoes(corte: dict) -> list:
    """Os itens de narração que tocam: ligados, com som e com a gravação pronta."""
    return [e for e in corte.get("edicoes") or [] if isinstance(e, dict) and e.get("tipo") == "midia"
            and e.get("papel") == "narracao" and e.get("ligado") is not False and e.get("mudo") is not True
            and e.get("estado") not in ("esperando", "erro") and tempo._f(e.get("linha")) is not None]


def _relogio(calc: dict) -> tuple:
    """(montado -> final, final -> montado ou None no replay), em segundos. A narração não acelera com a cena: toca em
    velocidade normal a partir do instante em que a `linha` dela aparece no vídeo pronto."""
    fps, partes, em = calc["fps"], [], 0
    for x, y, _v, n, que in calc["passadas"]:
        partes.append((x / fps, y / fps, em / fps, (em + n) / fps, que == "replay"))
        em += n

    def final(m):
        for x, y, a, b, rep in partes:
            if not rep and m < y:
                return a + (m - x) * (b - a) / (y - x)
        return em / fps

    def montado(f):
        for x, y, a, b, rep in partes:
            if f < b:
                return None if rep else x + (f - a) * (y - x) / (b - a)
        return None
    return final, montado


def por_narracao(corte: dict, calc: dict, falas: dict, cfg: dict, palavras: list, duvidosas: list, outras: list) -> tuple:
    """Onde a narração fala, a legenda é a dela. falas[id do item] = palavras no tempo da gravação. Sem narração com fala,
    devolve as mesmas listas."""
    novas, blocos, tocam = [], [], []
    final, montado = _relogio(calc)
    for k, e in enumerate(narracoes(corte)):
        ws = falas.get(str(e.get("id"))) or []
        if ws:
            comeco, dur = max(tempo._f(e.get("comeco"), 0.0), 0.0), tempo._f(e.get("dur"), 1e9)
            t0 = final(max(tempo._f(e["linha"]), 0.0))
            tocam.append((t0, k, min(t0 + dur, t0 - comeco + max(float(tempo.fim_real(w)) for w in ws)), e, ws, comeco, dur))
    for t0, k, _, e, ws, comeco, dur in tocam:
        base = t0 - comeco
        sensiveis = privacidade.trechos_sensiveis(ws)       # telefone, endereço, CPF e placa ditos na gravação (contrato 8.4)
        por_cima = [(a, b) for a, j, b, *_ in tocam if (a, j) > (t0, k)]      # duas falando: vale a que começou por último
        for w in legendas.aplicar_trocas(ws, corte.get("legenda_trocas"), str(e["id"]), cfg=cfg):
            a, b = float(w[0]), max(float(w[1]), float(w[0]) + 0.05)
            fim = max(float(tempo.fim_real(w)), a + 0.05)
            meio = (a + fim) / 2
            if not comeco <= meio < comeco + dur or any(x <= base + meio < y for x, y in por_cima):
                continue
            m0, m1, mf = montado(base + max(a, comeco)), montado(base + b - 1e-4), montado(base + fim - 1e-4)
            if m0 is None:                                     # caiu no replay: a imagem ali é repetida
                continue
            m1, mf = m1 if m1 and m1 > m0 else m0 + 0.1, mf if mf and mf > m0 else m0 + 0.1
            if privacidade.dentro(meio, sensiveis):            # um "•••" só, do começo ao fim
                if novas and novas[-1][2] == "•••" and novas[-1][3] == 1_000_000 + k and m0 - novas[-1][1] < 0.6:
                    novas[-1] = (novas[-1][0], m1, "•••", 1_000_000 + k)
                else:
                    novas.append((m0, m1, "•••", 1_000_000 + k))
            else:
                novas.append((m0, m1, legendas.mascarar_palavrao(str(w[2]), cfg), 1_000_000 + k))
            blocos.append((m0, mf))
    if not novas:
        return palavras, duvidosas, outras
    juntos: list = []
    for a, b in sorted(blocos):
        if juntos and a - juntos[-1][1] <= BURACO_NARRACAO_S:
            juntos[-1][1] = max(juntos[-1][1], b)
        else:
            juntos.append([a, b])

    def livre(x):
        return not any(x[0] < b and x[1] > a for a, b in juntos)
    return (sorted([w for w in palavras if livre(w)] + novas, key=lambda w: w[0]), [d for d in duvidosas if livre(d)],
            [o for o in outras if livre(o)])


# ------------------------------------------------------------------ enquadramento gravado
def _da_base(corte: dict, video: str) -> dict:
    b = (corte.get("base") if isinstance(corte.get("base"), dict) else {}).get(video)
    return b if isinstance(b, dict) else {}


def _gravado(corte: dict, video: str) -> dict:
    from . import base
    enq = base._enq(corte, video, legenda=True)       # com o que a pessoa enquadrou à mão por cima
    formato = corte.get("formato", "vertical")
    return enq if isinstance(enq, dict) and enq.get("formato", formato) == formato else {}


def vozes_gravadas(corte: dict, video: str) -> list | None:
    v = _da_base(corte, video).get("outras_vozes")
    try:
        return [(float(a), float(b)) for a, b in v] if isinstance(v, list) else None
    except (TypeError, ValueError):
        return None


def _lidos(enq: dict) -> tuple:
    """(planos, rostos) gravados, ou None se o arquivo estiver estragado (aí vale como não analisado)."""
    try:
        return ([(float(s), str(lay)) for s, lay in enq.get("planos") or []],
                sorted((float(s), [(float(r[0]), float(r[1]), float(r[2])) for r in lst]) for s, lst in enq.get("rostos") or []))
    except (TypeError, ValueError, IndexError):
        return None


def trechos_validos(corte: dict, videos) -> list:
    """Os trechos que dão para montar, com o lugar deles no plano ("_oi"). O estragado (sem hora, hora em texto) fica de fora."""
    out = []
    for k, t in enumerate(corte.get("trechos") or []):
        if isinstance(t, dict) and isinstance(t.get("video"), str) and t["video"] in videos:
            a, b = tempo._f(t.get("inicio")), tempo._f(t.get("fim"))
            if a is not None and b is not None and b > a:
                out.append(dict(t, inicio=a, fim=b, _oi=k))
    return out


def planos_e_rostos(corte: dict, pecas: list, em_pe: dict) -> tuple:
    """(planos [(t, layout)], rostos [(t, [(cx, cy, meia_altura)])], exato) no tempo montado, só com o que está gravado.
    em_pe = {video: True se a imagem é em pé}. exato False: falta gravar um vídeo cujo enquadramento depende da imagem."""
    from . import base
    planos, rostos, exato, ultimo, feitos = [], [], True, None, {}
    vertical = corte.get("formato", "vertical") == "vertical"
    for p in pecas:
        v = p["video"]
        if v not in feitos:
            enq = _gravado(corte, v)
            lidos = _lidos(enq)
            ps, rs = lidos or ([], [])
            ps = ps if vertical else []
            if not ps:
                modo = enq.get("modo") or corte.get("modo") or "auto"
                olha = [modo, *(x["modo"] for x in base.partes_a_mao(corte, v))]
                if vertical and not em_pe.get(v) and set(olha) & {"auto", "rosto", "duplo"}:
                    exato = False
                ps = [(0.0, "vertical" if vertical and em_pe.get(v) else "cinema")]
            feitos[v] = (sorted(ps, key=lambda x: x[0]), rs, [r[0] for r in rs])
        ps, rs, ts = feitos[v]
        ints, a = p["ints"], p["ints"][0][0]
        atual = [x for x in ps if x[0] <= a + 1e-6]
        trocas = [(a, (atual[-1] if atual else ps[0])[1], True)]
        trocas += [(s, lay, False) for s, lay in ps if a + 1e-6 < s < ints[-1][1]]
        for s, lay, comeco in trocas:
            if lay == ultimo and not (comeco and not p["cont"]):
                continue
            t = round(p["offset"] + sum(min(max(s - x, 0.0), y - x) for x, y in ints), 3)
            if planos and abs(planos[-1][0] - t) < 1e-3:
                planos[-1] = (t, lay)
            else:
                planos.append((t, lay))
            ultimo = lay
        acc = p["offset"]
        for x, y in ints:
            rostos += [(acc + s - x, lst) for s, lst in rs[bisect_left(ts, x):bisect_left(ts, y)]]
            acc += y - x
    return planos, rostos, exato


# ------------------------------------------------------------------ o arquivo
def escrever(corte: dict, trechos: list, calc: dict, falas: dict, cfg: dict, ap: dict, em_pe: dict, destino,
             outras_vozes: dict | None = None, analisado=None) -> dict:
    """Grava o .ass do projeto. analisado() -> (planos, rostos) medidos na imagem, usado só quando falta enquadramento
    gravado. Devolve {"palavras", "textos", "avisos", "exato"}."""
    from .. import renderizar as R
    W, H = R.TAMANHOS[corte.get("formato", "vertical")]
    fps = calc["fps"]
    pecas = _pecas(calc, trechos)
    palavras, duvidosas, outras = montar_palavras(corte, pecas, falas, cfg, outras_vozes or {})
    palavras, duvidosas, outras = por_narracao(corte, calc, falas, cfg, palavras, duvidosas, outras)
    planos, rostos, exato = planos_e_rostos(corte, pecas, em_pe)
    if not exato and analisado:
        planos, rostos = analisado()
    esconder = [(x / fps, y / fps) for a, b, e in tempo._ligados(corte.get("legenda_esconder"))
                for x, y in tempo._faixas_no_montado(calc["linha"], e.get("video"), a, b, fps, e.get("trecho"), todas=True)]
    ts, avisos = textos_na_tela.preparar(corte, calc, cfg)
    total = calc["total"] / fps

    def gerar(textos):
        legendas.gerar_ass(palavras, total, corte.get("titulo_gancho", ""), ap, planos[0][1] if planos else "",
                           cfg.get("censura", {}), str(destino), largura=W, altura=H, mostrar_legendas=mostrar(corte, ap),
                           outras_vozes=outras, rostos_tempo=rostos, planos=planos,
                           selo_parte=R._texto_parte(corte) if H > W else "", duvidosas=duvidosas,
                           hora_algarismo=bool(cfg.get("hora_algarismo")), textos=textos, esconder=esconder,
                           esticar=bool(cfg.get("esticar_enfase", True)), motorista=R._canal_de_motorista(cfg, corte))
    try:
        gerar(ts)
    except Exception as e:  # noqa: BLE001  (um texto com problema não pode custar o vídeo nem a legenda)
        if not ts:
            raise
        avisos.append(f"Os textos na tela ficaram de fora por um erro ({type(e).__name__}).")
        ts = []
        gerar(ts)
    return {"palavras": palavras, "textos": ts, "avisos": avisos, "exato": exato, "esconder": esconder}


def palavras_do_srt(leg: dict, pecas: list | None) -> list:
    """As palavras do .srt do projeto: sem o que a pessoa escondeu e no tempo do vídeo pronto (depois da velocidade)."""
    from .. import editor_render
    out = []
    for w in leg["palavras"]:
        meio = (w[0] + w[1]) / 2
        if not any(a <= meio < b for a, b in leg["esconder"]):
            a, b = (editor_render.mapear_tempo(pecas, x) for x in w[:2])
            out.append((a, max(b, a + 0.05), *w[2:]))
    return out


def _so_palavroes(falas: dict, cfg: dict) -> dict:
    """Só as palavras que são palavrão: editor_render.garantir_palavroes ignora as outras, e olhar cada palavra diferente
    uma vez só é bem mais rápido que olhar o dia inteiro."""
    if not cfg.get("bipe_palavrao"):
        return {}
    from ..narracao import e_palavrao
    sujas = {p for p in {str(w[2]) for ws in falas.values() for w in ws} if e_palavrao(p, cfg)}
    return {v: {"palavras": [w for w in ws if str(w[2]) in sujas]} for v, ws in falas.items()}


def ass_do_projeto(corte: dict, falas: dict, infos: dict, cfg: dict, destino, fps: int = 30, animacoes: bool = False) -> dict:
    """O .ass do projeto inteiro (legenda e textos) sem ler vídeo, igual ao do vídeo final. falas = {"V1": [[ini, fim,
    "palavra", prob]]}; infos = {"V1": {"dur", "w", "h"}}; cfg = a do lote. Não muda `corte`.
    animacoes=True: põe também as animações do app (seta, contador), só para a prévia da tela: no vídeo elas são imagem.
    {"ass": caminho, "eventos": quantos, "segundos": quanto levou, "textos": onde cada texto ficou (textos.para_a_tela),
     "avisos": frases para a pessoa, "exato": False se a imagem ainda não foi analisada (ver o topo)}."""
    from .. import editor_render, renderizar as R
    t0 = time.perf_counter()
    corte = dict(corte, **R.MANTER_CORTE, manter_tudo=True, _plano_versao=2)
    cfg = dict(cfg, **R.MANTER_CFG)
    falas = {v: ws or [] for v, ws in (falas or {}).items()}
    editor_render.garantir_palavroes(corte, _so_palavroes(falas, cfg), cfg)
    trechos = trechos_validos(corte, infos)
    calc = contar(corte, trechos, {v: falas.get(v) or [] for v in infos}, {v: i.get("dur") for v, i in infos.items()}, fps,
                  {v: i.get("ouvido") for v, i in infos.items()})
    ap = aparencia_final(config.aparencia(cfg), corte)
    vozes, sem_voz = {}, False
    if ap["memes"].get("cor_por_voz", False):
        for v in {t["video"] for t in trechos}:
            vozes[v] = vozes_gravadas(corte, v)
            sem_voz = sem_voz or vozes[v] is None
    em_pe = {v: float(i.get("h") or 0) > float(i.get("w") or 0) for v, i in infos.items()}
    r = escrever(corte, trechos, calc, falas, cfg, ap, em_pe, destino, vozes)
    if animacoes:
        _por_animacoes(corte, calc, trechos, destino)
    n = sum(1 for ln in Path(destino).read_text(encoding="utf-8").splitlines() if ln.startswith("Dialogue:"))
    return {"ass": str(destino), "eventos": n, "segundos": round(time.perf_counter() - t0, 3),
            "textos": textos_na_tela.para_a_tela(r["textos"]), "avisos": r["avisos"], "exato": r["exato"] and not sem_voz}


def _por_animacoes(corte: dict, calc: dict, trechos: list, destino) -> None:
    """Desenha no .ass as mídias de origem "animacao", no mesmo instante e lugar do vídeo pronto, por baixo da legenda."""
    from .. import animacoes, renderizar as R
    from . import janela, midia_imagem
    W, H = R.TAMANHOS[corte.get("formato", "vertical")]
    infos_t, novas = janela._info_trechos(calc, trechos), []
    for e in corte.get("edicoes") or []:
        if not isinstance(e, dict) or e.get("tipo") != "midia" or e.get("origem") != "animacao" or e.get("ligado") is False:
            continue
        jan = midia_imagem._momento(e, infos_t, calc["total"] / calc["fps"], calc["fps"])
        if not jan:
            continue
        p = e.get("params") if isinstance(e.get("params"), dict) else {}
        try:
            ev = animacoes.eventos(str(e.get("ref")), jan[0], jan[1] - jan[0], W, H, {k: v for k, v in p.items() if v is not None})
        except Exception:  # noqa: BLE001  (a prévia continua com a legenda; o vídeo avisa do que não deu)
            continue
        novas += [re.sub(r"^Dialogue: \d+,", "Dialogue: 0,", ln) for ln in ev]
    if novas:
        texto = Path(destino).read_text(encoding="utf-8")
        estilo = next(ln for ln in animacoes.cabecalho(W, H).splitlines() if ln.startswith("Style:"))
        texto = texto.replace("\n[Events]", f"{estilo}\n\n[Events]", 1)
        Path(destino).write_text(texto.rstrip("\n") + "\n" + "\n".join(novas) + "\n", encoding="utf-8")


def aparencia_final(ap: dict, corte: dict) -> dict:
    """A aparência da legenda do projeto: a do canal, a do projeto por cima, nada automático, e sem a marca d'água quando a
    identidade do canal (desenhada pelo render) está ligada."""
    from .. import renderizar as R
    ap = config.mesclar(aparencia(ap, corte), R.MANTER_APARENCIA)
    ident = ap.get("identidade") or {}
    if ident.get("mostrar") and (ident.get("nome") or ident.get("arroba")):
        ap = config.mesclar(ap, {"marca_dagua": {"mostrar": False}})
    return ap
