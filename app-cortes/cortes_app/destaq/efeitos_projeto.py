"""Efeitos do projeto do Destaq Cut no render (só com corte["_proj"], que renderizar._trechos_manter prepara).

Diferenças para o editor de hoje (editor_render.filtros_antes_legenda):
- o lugar de cada efeito sai da conta de destaq/tempo.py, em QUADROS: cai no quadro certo, respeita o `trecho` do pedaço
  copiado e some, com aviso, quando o pedaço foi cortado;
- nada é cortado calado: cada tipo tem o seu limite e o que passa vira aviso;
- zoom, tremor, congelar, raiva e "to be continued" entram numa corrente só de filtros, que fora do efeito deixa o quadro
  passar sem tocar nele. Um ramo por efeito (editor_render._ramo) custa memória e tempo POR efeito: 100 zooms em 5 min
  pequenos levaram 76 s e 214 MB; na corrente, 5 s e 52 MB.
Som: `mistura()` devolve um efeitos.Mistura que antes aplica os volumes do projeto na voz e põe os sons próprios.
"""
from __future__ import annotations

import inspect
import wave
from pathlib import Path

import numpy as np

from .. import config, efeitos
from . import tempo

SR = 48000
VISUAIS = ("congelar", "zoom", "tremor", "raiva", "continua", "transicao")
NOMES = {"congelar": "Congelar", "zoom": "Zoom", "tremor": "Tremor", "raiva": "Raiva", "continua": "To be continued",
         "transicao": "Transição", "velocidade": "Velocidade", "replay": "Replay", "pronto": "Efeito pronto"}
MAX_EFEITOS = 600            # por projeto; passou disso, avisa
DUR_PADRAO = {"congelar": 1.0, "zoom": 1.7, "tremor": 0.6, "raiva": 1.5, "continua": 3.0, "velocidade": 3.0,
              "replay": 2.0, "pronto": 1.5}
DUR_MAX = {"zoom": 4.0, "tremor": 3.0, "raiva": 4.0, "congelar": 5.0, "continua": 8.0}   # s; os mesmos do núcleo (ops.py)
ZOOM = {"suave": 0.07, "leve": 0.12, "media": 0.22, "forte": 0.35}
ENTRADA = {"suave": 0.7, "leve": 0.2, "media": 0.12, "forte": 0.12}       # s: impacto
ENTRADA_FICA = {"suave": 0.9, "leve": 0.45, "media": 0.35, "forte": 0.35}   # s: zoom que fica chega sem tranco
TREMOR = {"suave": 4, "leve": 7, "media": 14, "forte": 24}   # px num quadro com 1080 no lado menor
TERMOS = 40                  # efeitos por filtro (expressão curta)
VOLUME_FAIXA = (-60.0, 12.0)
MUDO_DB = -59.5              # daqui para baixo é silêncio de verdade
RAMPA_VOLUME_S = 0.02
VOZ_LUFS = -14.0             # a fala sai do render neste volume
RAIVA_DB, CONTINUA_DB = -3.0, -5.0      # ganho sobre os arquivos (pico em -1 dBFS)


def _avisar(msg: str) -> None:
    from .. import editor_render   # noqa: PLC0415  (ele importa este módulo)
    editor_render.avisar(msg)


def _num(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def _relogio(s: float) -> str:
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def _quando(tempos: list) -> str:
    """"1:23" ou "1:23, 2:05, 3:10 e mais 4"."""
    ts = [_relogio(t) for t in tempos]
    return ", ".join(ts[:4]) + (f" e mais {len(ts) - 4}" if len(ts) > 4 else "")


# ------------------------------------------------------------------ onde cada efeito cai
def _pares(faixas: list, linha: list) -> list:
    """Junta as faixas separadas só por quadro parado (o efeito atravessa a pausa posta no meio dele)."""
    parados = [(em, em + y) for _, que, _, y, em in linha if que == "parado"]
    out = []
    for x, y in faixas:
        if out:
            p = out[-1][1]
            while p < x:
                prox = next((b for a, b in parados if a <= p < b), None)
                if prox is None:
                    break
                p = prox
            if p >= x:
                out[-1] = (out[-1][0], y)
                continue
        out.append((x, y))
    return out


def faixas(proj: dict, e: dict, todas: bool = False) -> list:
    """[(q0, q1)] do item no montado, em quadros. Vazio = o pedaço foi cortado."""
    ini, fim = tempo._f(e.get("inicio")), tempo._f(e.get("fim"))
    if ini is None or fim is None or fim <= ini:
        return []
    trecho = e.get("trecho") if isinstance(e.get("trecho"), str) else None
    fx = tempo._faixas_no_montado(proj["linha"], e.get("video"), ini, fim, proj["fps"], trecho, todas)
    return _pares(fx, proj["linha"])


def janela(proj: dict, e: dict):
    """(t0, t1) em segundos do montado (a primeira vez que aparece), ou None. É o que editor_render._janela usa."""
    fx = [f for f in faixas(proj, e) if f[1] - f[0] >= 2]
    return (round(fx[0][0] / proj["fps"], 6), round(fx[0][1] / proj["fps"], 6)) if fx else None


def _parados(linha: list) -> list:
    return [(em, y) for _, que, _, y, em in linha if que == "parado"]


def _onde_parou(base: dict, calc: dict, falas: dict, infos: dict, k: int):
    """(q0, q1) do quadro parado que o item k pôs no vídeo. Muda a duração dele em 1 quadro e vê qual parado mudou:
    quem decide o lugar continua sendo só o tempo.py."""
    fps, e = calc["fps"], base["edicoes"][k]
    ini = float(e["inicio"])
    lo, hi = (tempo.quadro(v, fps) for v in tempo.PARADO_FAIXA)
    fim = tempo._f(e.get("fim"))
    d = fim - ini if fim is not None and fim > ini else (3.0 if e["tipo"] == "continua" else 1.0)
    n = min(max(tempo.quadro(d, fps), lo), hi)
    outras = list(base["edicoes"])
    outras[k] = dict(e, fim=ini + (n + 1 if n < hi else n - 1) / fps)
    novo = _parados(tempo._linha(tempo._montar(dict(base, edicoes=outras), falas, infos, fps)[0]))
    for (em, y), (_, z) in zip(_parados(calc["linha"]), novo):
        if y != z:
            return em, em + y
    return None


def _transicao_em(base: dict, proj: dict, e: dict):
    """(k do trecho, quadro) da transição: `trecho` é o id do pedaço que entra (ou a posição dele, como no editor de
    hoje); sem trecho, vale o pedaço que começa mais perto de `inicio` (até 0,5 s)."""
    comeco = {}
    for t, _, _, _, em in proj["linha"]:
        comeco.setdefault(base["trechos"][t["k"]].get("_oi", t["k"]), (em, t))
    alvo = e.get("trecho")
    if isinstance(alvo, bool):
        alvo = None
    if isinstance(alvo, int):
        return (alvo, comeco[alvo][0]) if alvo in comeco else None
    if isinstance(alvo, str):
        return next(((k, em) for k, (em, t) in comeco.items() if t["id"] == alvo), None)
    ini = tempo._f(e.get("inicio"))
    perto = [(abs(t["a"] - ini), k, em) for k, (em, t) in comeco.items()
             if em > 0 and t["video"] == e.get("video")] if ini is not None else []
    return min(perto)[1:] if perto and min(perto)[0] <= 0.5 else None


def preparar(corte: dict, calc: dict, base: dict, falas: dict, infos: dict) -> None:
    """Guarda em corte["_proj"] a linha do tempo e os efeitos já no lugar; avisa o que ficou de fora ou encurtou.
    `base` = o corte com os trechos que o render vai montar (com `id`)."""
    from .. import editor_render as er   # noqa: PLC0415
    fps, total = calc["fps"], calc["total"]
    proj = corte["_proj"] = {"linha": calc["linha"], "fps": fps, "total": total, "efeitos": []}
    cortados, ruins, longos, faixa_vel = {}, {}, {}, {}
    n_ef = 0
    for k, e in enumerate(corte.get("edicoes") if isinstance(corte.get("edicoes"), list) else []):
        if not isinstance(e, dict) or e.get("ligado") is False or e.get("tipo") not in NOMES:
            continue                                   # texto e mídia têm módulo próprio
        tipo, ini = e["tipo"], tempo._f(e.get("inicio"))
        if tipo == "transicao":
            r = _transicao_em(base, proj, e)
            if r is None:
                cortados.setdefault(tipo, []).append(ini or 0.0)
            elif not 0 < r[1] < total:
                ruins.setdefault(tipo, []).append(ini or 0.0)
            else:
                proj["efeitos"].append({"id": str(e.get("id") or f"e{k + 1}"), "tipo": tipo, "q0": r[1], "q1": r[1],
                                        "estilo": e.get("estilo") if e.get("estilo") in er.ESTILOS_TRANSICAO else "flash"})
                n_ef += 1
            continue
        if ini is None or ini < 0 or not isinstance(e.get("video"), str):
            ruins.setdefault(tipo, []).append(ini or 0.0)
            continue
        fim = tempo._f(e.get("fim"))
        if fim is None or fim <= ini:
            fim = ini + DUR_PADRAO[tipo]
        fica = tipo == "zoom" and e.get("fica") is True
        parou = tipo == "congelar" and e.get("acrescenta") is True or tipo == "continua" and e.get("acrescenta") is not False
        teto = None if fica else tempo.PARADO_FAIXA[1] if parou else DUR_MAX.get(tipo)     # parado: quem limita é o tempo.py
        if teto and fim - ini > teto + 0.01:
            longos.setdefault((tipo, teto), []).append(ini)
            fim = ini + teto
        if tipo in ("velocidade", "replay"):
            v = tempo._f(e.get("velocidade"))
            lo, hi = tempo.VEL_FAIXA if tipo == "velocidade" else tempo.VEL_REPLAY
            if v is not None and not lo - 1e-6 <= v <= hi + 1e-6:
                faixa_vel.setdefault((tipo, lo, hi), []).append(ini)
            if tipo == "replay" and fim - ini > tempo.REPLAY_FAIXA[1] + 0.01:
                longos.setdefault((tipo, tempo.REPLAY_FAIXA[1]), []).append(ini)
        if parou:                                      # o quadro parado já está na montagem
            onde = _onde_parou(base, calc, falas, infos, k)
            fx = [onde] if onde else []
        else:
            fx = [f for f in faixas(proj, dict(e, inicio=ini, fim=fim)) if f[1] - f[0] >= 2]
        if not fx:
            cortados.setdefault(tipo, []).append(ini)
            continue
        if tipo not in VISUAIS or tipo == "congelar" and parou:
            continue
        n_ef += 1
        if n_ef > MAX_EFEITOS:
            continue
        inten = e.get("intensidade") if e.get("intensidade") in ZOOM else "media"
        for j, (q0, q1) in enumerate(fx):
            proj["efeitos"].append({"id": str(e.get("id") or f"e{k + 1}"), "tipo": tipo, "q0": q0, "q1": q1, "fica": fica,
                                    "intensidade": inten, "parou": parou, "som": j == 0 and e.get("mudo") is not True,
                                    "zoom_lento": e.get("zoom_lento") is not False})
    for tipo, ts in cortados.items():
        _avisar(f"{NOMES[tipo]} ({_quando(ts)}): ficou de fora, porque esse pedaço do vídeo foi cortado.")
    for tipo, ts in ruins.items():
        _avisar(f"{NOMES[tipo]} ({_quando(ts)}): ficou de fora, " + (
            "porque não há outro pedaço antes para fazer a passagem." if tipo == "transicao" else "porque está sem tempo certo."))
    for (tipo, teto), ts in longos.items():
        extra = " Ligue “fica até o fim” para segurar o zoom mais tempo." if tipo == "zoom" else ""
        parte = "entraram só os últimos" if tipo == "replay" else "vai só até"
        _avisar(f"{NOMES[tipo]} ({_quando(ts)}): passou do máximo, {parte} {_num(teto)} s.{extra}")
    for (tipo, lo, hi), ts in faixa_vel.items():
        _avisar(f"{NOMES[tipo]} ({_quando(ts)}): a velocidade foi ajustada para o limite, de {_num(lo)}x a {_num(hi)}x.")
    if n_ef > MAX_EFEITOS:
        _avisar(f"O projeto tem {n_ef} efeitos e o vídeo aceita {MAX_EFEITOS}: os últimos {n_ef - MAX_EFEITOS} ficaram de fora.")


# ------------------------------------------------------------------ imagem
def _entre(q0: int, q1: int, fps: int) -> str:
    """Do quadro q0 ao q1 - 1 (as bordas ficam entre dois quadros: nada de um a mais ou a menos)."""
    return f"between(t,{(q0 - 0.5) / fps:.4f},{(q1 - 0.5) / fps:.4f})"


def _termo_zoom(x: dict, fps: int, amp: float, sobe: float, desce: float) -> str:
    """Quanto o zoom soma em cada instante: chega rápido e assenta; na saída, volta suave (desce=0: fica até o fim)."""
    t0, t1 = x["q0"] / fps, x["q1"] / fps
    s1 = f"clip((t-{t0:.4f})/{sobe:.3f},0,1)"
    e = f"(1-pow(1-{s1},2))" if x["tipo"] != "congelar" else s1
    if desce > 0:
        s2 = f"clip((t-{t1 - desce:.4f})/{desce:.3f},0,1)"
        e = f"({e}-{s2}*{s2}*(3-2*{s2}))"
    return f"{amp:.4f}*{_entre(x['q0'], x['q1'], fps)}*{e}"


def _aproximar(efs: list, ow: int, oh: int, fps: int) -> str:
    """Zoom, tremor e a aproximação do congelar num scale + crop só. Fora deles o quadro passa inteiro."""
    lado, zooms, dx, dy = min(ow, oh), [], [], []
    for x in efs:
        d = (x["q1"] - x["q0"]) / fps
        if x["tipo"] == "zoom":
            entrada = (ENTRADA_FICA if x["fica"] else ENTRADA)[x["intensidade"]]
            zooms.append(_termo_zoom(x, fps, ZOOM[x["intensidade"]], min(entrada, d / 3), 0.0 if x["fica"] else min(0.3, d / 3)))
        elif x["tipo"] == "congelar":
            zooms.append(_termo_zoom(x, fps, 0.06, d, 0.0))
        else:                                          # tremor e raiva
            A = TREMOR["media" if x["tipo"] == "raiva" else x["intensidade"]] * lado / 1080
            on, tau = _entre(x["q0"], x["q1"], fps), f"(t-{x['q0'] / fps:.4f})"
            zooms.append(f"{2.7 * A / lado:.4f}*{on}")
            morre = f"(1-0.6*{tau}/{d:.4f})"
            dx.append(f"{A:.2f}*{on}*sin(2*PI*{tau}*13)*{morre}")
            dy.append(f"{A:.2f}*{on}*cos(2*PI*{tau}*17)*{morre}")
    z = f"(1+{'+'.join(zooms)})"
    w, h = f"trunc({ow}*{z}/2)*2", f"trunc({oh}*{z}/2)*2"
    # a conta do tamanho vai por extenso no crop: o `iw` dele fica no tamanho do primeiro quadro (o zoom ia para o canto)
    return (f"scale=w='{w}':h='{h}':eval=frame:flags=bicubic,crop=w={ow}:h={oh}:"
            f"x='({w}-{ow})/2{''.join('+' + v for v in dx)}':y='({h}-{oh})*{0.5 if dy else 0.4}{''.join('+' + v for v in dy)}'")


def _lotes(lista: list, n: int = TERMOS) -> list:
    return [lista[k:k + n] for k in range(0, len(lista), n)]


def _congelar(efs: list, fps: int, total: int) -> str:
    """A imagem para no primeiro quadro de cada faixa e a duração não muda: os outros quadros dela são jogados fora e o
    `fps` repete o que ficou."""
    fora = "+".join(f"between(n,{x['q0'] + 1},{x['q1'] - 1})" for x in efs)
    fim = f",tpad=stop_mode=clone:stop={max(x['q1'] - x['q0'] for x in efs)},trim=end_frame={total}" \
        if any(x["q1"] >= total for x in efs) else ""
    return f"select='not({fora})',fps={fps}{fim}"


def _enable(efs: list, fps: int) -> str:
    return "'" + "+".join(_entre(x["q0"], x["q1"], fps) for x in efs) + "'"


def filtro_transicao(est: str, T: float, total: float, esc: float) -> str:
    """Flash, preto, desfoque ou glitch na passagem do instante T (o "zoom" entra no _aproximar)."""
    if est == "flash":
        a, b = max(T - 0.08, 0), min(T + 0.2, total)
        return (f"eq=brightness='0.85*max(0,1-abs(t-{T:.3f})/0.14)':eval=frame:enable='between(t,{a:.3f},{b:.3f})'")
    if est == "preto":
        a, b = max(T - 0.2, 0), min(T + 0.2, total)
        return (f"eq=brightness='-0.9*max(0,1-abs(t-{T:.3f})/0.2)':saturation='1-max(0,1-abs(t-{T:.3f})/0.2)':eval=frame:"
                f"enable='between(t,{a:.3f},{b:.3f})'")
    if est == "desfoque":
        a, b = max(T - 0.12, 0), min(T + 0.12, total)
        return f"gblur=sigma={14 * esc:.1f}:enable='between(t,{a:.3f},{b:.3f})'"
    a, b = max(T - 0.1, 0), min(T + 0.14, total)
    d = max(int(14 * esc), 2)
    return (f"rgbashift=rh=-{d}:bh={d}:enable='between(t,{a:.3f},{b:.3f})',"
            f"noise=alls=28:allf=t:enable='between(t,{a:.3f},{b:.3f})'")


# Vermelho da raiva e sépia do "to be continued": a cor sai do brilho de cada ponto (pseudocolor), então preto continua
# preto; um resto da cor de verdade fica (opacity). Em YUV e só dentro da faixa: fora dela nem um bit muda.
RAIVA = ("pseudocolor=c0='clip((val-16)*0.62+14,16,235)':c1='clip(128-(val-16)*0.13,16,240)':"
         "c2='clip(128+(val-16)*0.62,16,240)':opacity=0.82")
SEPIA = ("pseudocolor=c0='clip((val-16)*0.76+15,16,235)':c1='clip(128-(val-16)*0.15,16,240)':"
         "c2='clip(128+(val-16)*0.13,16,240)':opacity=0.95")


def aplicar(corte: dict, atual: str, entradas: list, filtros: list, n_ent: int, ow: int, oh: int, pasta: Path) -> tuple:
    """Imagem dos efeitos do projeto. Devolve (rótulo, n_ent, aplicadas)."""
    proj = corte["_proj"]
    fps, total, efs = proj["fps"], proj["total"], proj["efeitos"]
    por = {t: sorted((x for x in efs if x["tipo"] == t), key=lambda x: x["q0"]) for t in VISUAIS}
    corrente = []
    parar = por["congelar"] + [x for x in por["continua"] if not x["parou"]]
    corrente += [_congelar(g, fps, total) for g in _lotes(parar)]
    perto = por["zoom"] + por["tremor"] + por["raiva"] + [x for x in por["congelar"] if x["zoom_lento"]]
    for t in por["transicao"]:
        if t["estilo"] == "zoom":                      # entra na cena nova já perto e abre
            perto.append({"tipo": "zoom", "q0": max(t["q0"] - round(0.05 * fps), 0), "fica": False, "intensidade": "media",
                          "q1": min(t["q0"] + round(0.45 * fps), total)})
    corrente += [_aproximar(g, ow, oh, fps) for g in _lotes(sorted(perto, key=lambda x: x["q0"]))]
    corrente += [f"{RAIVA}:enable={_enable(g, fps)},vignette=angle=PI/4.5:enable={_enable(g, fps)}" for g in _lotes(por["raiva"])]
    corrente += [f"{SEPIA}:enable={_enable(g, fps)},vignette=angle=PI/5:enable={_enable(g, fps)}" for g in _lotes(por["continua"])]
    for x in por["congelar"]:                          # clarão de "foto" quando a imagem para
        t0 = x["q0"] / fps
        corrente.append(f"eq=brightness='0.45*max(0,1-(t-{t0:.4f})/0.14)':eval=frame:"
                        f"enable={_enable([dict(x, q1=min(x['q1'], x['q0'] + round(0.14 * fps) + 1))], fps)}")
    corrente += [filtro_transicao(t["estilo"], t["q0"] / fps, total / fps, min(ow, oh) / 1080)
                 for t in por["transicao"] if t["estilo"] != "zoom"]
    if corrente:
        filtros.append(f"{atual}{','.join(corrente)}[pje]")
        atual = "[pje]"
    if por["continua"]:
        try:
            atual, n_ent = _placa_continua(por["continua"], atual, entradas, filtros, n_ent, ow, oh, fps, Path(pasta))
        except Exception as ex:  # noqa: BLE001  (sem o letreiro, a imagem parada e o som ficam)
            _avisar(f"To be continued: o letreiro ficou de fora ({ex}).")
    return atual, n_ent, [{"id": x["id"], "tipo": x["tipo"], "t": round(x["q0"] / fps, 2),
                           **({"estilo": x["estilo"]} if x["tipo"] == "transicao" else
                              {"dur": round((x["q1"] - x["q0"]) / fps, 2)})} for x in efs]


def _placa_continua(efs, atual, entradas, filtros, n_ent, ow, oh, fps, pasta) -> tuple:
    em_pe = oh > ow
    lw = int(ow * (0.80 if em_pe else 0.44)) // 2 * 2
    png = letreiro(pasta / "continua.png", lw)
    x0, cy = int(ow * (0.045 if em_pe else 0.04)), 0.665 if em_pe else 0.80      # longe dos botões do TikTok
    for k, x in enumerate(efs):
        t0, d = x["q0"] / fps, (x["q1"] - x["q0"]) / fps
        ent = min(0.35, d / 3)
        entradas += ["-loop", "1", "-framerate", str(fps), "-t", f"{d:.3f}", "-i", str(png)]
        filtros.append(f"[{n_ent}:v]format=rgba,setpts=PTS-STARTPTS+{t0:.4f}/TB[pjc{k}]")
        filtros.append(f"{atual}[pjc{k}]overlay=x='{x0}+({ow}-{x0})*pow(1-clip((t-{t0:.4f})/{ent:.3f},0,1),3)':"
                       f"y={int(oh * cy)}-h/2:eof_action=pass:enable={_enable([x], fps)}[pjd{k}]")
        atual, n_ent = f"[pjd{k}]", n_ent + 1
    return atual, n_ent


def letreiro(destino: Path, largura: int) -> Path:
    """Seta para a esquerda com "To be continued", desenhada pelo app (fonte Inter, que já vem nele)."""
    from PIL import Image, ImageDraw, ImageFont   # noqa: PLC0415
    f = 3                                              # desenha 3x maior e reduz: borda lisa
    W = largura * f
    H = int(W * 0.235)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    b = max(int(H * 0.045), 2)                         # borda
    meio, ponta, corpo = H / 2, H * 0.62, H * 0.27
    seta = [(b, meio), (ponta, b), (ponta, meio - corpo), (W - b, meio - corpo), (W - b, meio + corpo),
            (ponta, meio + corpo), (ponta, H - b)]
    d.polygon(seta, fill=(22, 17, 13, 255))
    d.line(seta + seta[:2], fill=(244, 230, 200, 255), width=b, joint="curve")
    texto, livre = "To be continued", W - b * 3 - ponta - H * 0.02
    tam = int(corpo * 2)
    while tam > 8:
        fonte = ImageFont.truetype(str(config.FONTES / "Inter-BlackItalic.otf"), tam)
        x0, y0, x1, y1 = d.textbbox((0, 0), texto, font=fonte)
        if x1 - x0 <= livre * 0.96 and y1 - y0 <= corpo * 2 * 0.72:
            break
        tam -= 2
    d.text((ponta + (livre - (x1 - x0)) / 2 - x0, meio - (y0 + y1) / 2), texto, font=fonte, fill=(244, 230, 200, 255))
    destino.parent.mkdir(parents=True, exist_ok=True)
    im.resize((largura, max(H // f // 2 * 2, 2)), Image.LANCZOS).save(destino)
    return destino


# ------------------------------------------------------------------ som
def _ler_wav(arq) -> np.ndarray:
    with wave.open(str(arq), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768
        return x.reshape(-1, w.getnchannels()).mean(axis=1)


def _lento(x: np.ndarray, vezes: float) -> np.ndarray:
    return np.interp(np.arange(int(len(x) * vezes)) / vezes, np.arange(len(x)), x)


def _gravar(arq: Path, x: np.ndarray) -> Path:
    x = x / max(float(np.abs(x).max()), 1e-9) * 0.89
    arq.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(arq), "wb") as w:
        w.setparams((1, 2, SR, 0, "NONE", ""))
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return arq


def som_raiva(arq: Path) -> Path:
    """Pancada grave: o "pop" e o "whoosh" do app (pasta sfx/) tocados bem mais devagar, com um pouco de distorção."""
    from .. import sfx   # noqa: PLC0415
    pop, vento = sfx.caminho("pop"), sfx.caminho("whoosh")
    if not pop or not vento:
        raise RuntimeError("faltam os sons do app")
    golpe, ar = _lento(_ler_wav(pop), 5.0), _lento(_ler_wav(vento), 2.4)
    x = np.zeros(max(len(golpe), len(ar)) + SR // 10)
    x[:len(golpe)] += np.tanh(2.2 * golpe)
    x[:len(ar)] += 0.45 * ar
    n = len(x)
    x *= np.clip((n - np.arange(n)) / (0.25 * SR), 0, 1)
    return _gravar(arq, x)


def som_continua(arq: Path, dur: float) -> Path:
    """Suspense próprio, gerado aqui: um toque grave, três notas de corda descendo e um acorde menor que se apaga."""
    n = int(max(dur, 0.5) * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * np.cumsum(48 + 75 * np.exp(-t * 18)) / SR) * np.exp(-t * 5) * 0.9 * np.minimum(t * 400, 1)
    for f, a in ((110.0, 0.20), (164.81, 0.13), (220.0, 0.11), (261.63, 0.10)):          # lá menor
        for h in (1, 2, 3):
            x += a / h ** 1.6 * np.sin(2 * np.pi * f * h * t * (1 + 0.0007 * h)) * np.minimum(t / 0.25, 1) * np.exp(-t * 0.7)
    rng = np.random.default_rng(11)
    for ini, f in ((0.30, 659.26), (0.55, 523.25), (0.80, 440.0)):
        k0, p = int(ini * SR), int(SR / f)
        if k0 >= n:
            break
        voltas = (n - k0) // p + 1
        corda, partes = rng.uniform(-1, 1, p), []                  # corda dedilhada (Karplus-Strong), volta a volta
        for _ in range(voltas):
            partes.append(corda)
            corda = 0.4985 * (corda + np.roll(corda, 1))
        x[k0:] += 0.42 * np.concatenate(partes)[:n - k0]
    fim = min(0.35, dur / 3)
    x *= np.clip((n - np.arange(n)) / (fim * SR), 0, 1)
    return _gravar(arq, x)


def sons(corte: dict, pasta: Path) -> list:
    """[(arquivo, t, dur, ganho_db)] dos efeitos com som próprio, no tempo do montado."""
    proj, out = corte["_proj"], []
    for x in proj["efeitos"]:
        if x["tipo"] not in ("raiva", "continua") or not x["som"]:
            continue
        t, d = x["q0"] / proj["fps"], (x["q1"] - x["q0"]) / proj["fps"]
        try:
            if x["tipo"] == "raiva":
                arq = Path(pasta) / "som_raiva.wav"
                if not any(o[0] == str(arq) for o in out):
                    som_raiva(arq)
                out.append((str(arq), t, max(d, 1.1), RAIVA_DB))
            else:
                arq = Path(pasta) / f"som_continua_{x['q1'] - x['q0']}.wav"
                if not any(o[0] == str(arq) for o in out):
                    som_continua(arq, d)
                out.append((str(arq), t, d, CONTINUA_DB))
        except Exception as ex:  # noqa: BLE001
            _avisar(f"{NOMES[x['tipo']]} ({_relogio(t)}): entrou sem o som ({ex}).")
    return out


def envelope_volumes(corte: dict, arq: Path):
    """WAV de ganho (1 kHz, dividido por 4) com os `volumes` do projeto no tempo do montado; None = nada a mudar. Um
    volume vale em todas as cópias do pedaço; um por cima do outro, vale o último."""
    proj, sr = corte["_proj"], 1000
    n = int(proj["total"] / proj["fps"] * sr) + sr
    g, mudou, fora = np.ones(n), False, []
    r = int(RAMPA_VOLUME_S * sr)
    for v in corte.get("volumes") if isinstance(corte.get("volumes"), list) else []:
        db = tempo._f(v.get("ganho_db")) if isinstance(v, dict) and v.get("ligado") is not False else None
        if db is None:
            continue
        if not VOLUME_FAIXA[0] <= db <= VOLUME_FAIXA[1]:
            fora.append(tempo._f(v.get("inicio"), 0.0))
            db = min(max(db, VOLUME_FAIXA[0]), VOLUME_FAIXA[1])
        alvo = 0.0 if db <= MUDO_DB else 10 ** (db / 20)
        for q0, q1 in faixas(proj, v, todas=True):
            a, b = round(q0 / proj["fps"] * sr), round(q1 / proj["fps"] * sr)
            x, y = max(a - r, 0), min(b + r, n)                  # a rampa fica do lado de fora: dentro vale o pedido
            g[x:a] = np.linspace(g[x], alvo, a - x, endpoint=False)
            g[b:y] = np.linspace(alvo, g[y - 1], y - b)
            g[a:b] = alvo
            mudou = True
    if fora:
        _avisar(f"Volume ({_quando(fora)}): ajustado para o limite, de {VOLUME_FAIXA[0]:g} a +{VOLUME_FAIXA[1]:g} dB.")
    if not mudou or bool(np.allclose(g, 1.0, atol=1e-3)):
        return None
    arq.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(arq), "wb") as w:
        w.setparams((1, 2, sr, 0, "NONE", ""))
        w.writeframes(np.round(g / 4 * 32767).astype("<i2").tobytes())
    return str(arq)


class MisturaProjeto(efeitos.Mistura):
    """Mistura que, antes de tudo, aplica os volumes na VOZ e soma os sons do projeto. Por ficar na mistura, vale igual
    com e sem a limpeza de voz por IA (que passa o loudnorm de novo), e o bipe, que entra depois, não muda."""

    def __init__(self, total: float, envelope: str | None = None, sons_proj=()):
        super().__init__(total)
        self.env_volumes, self.sons_proj = envelope, list(sons_proj)

    def vazia(self) -> bool:
        return super().vazia() and not self.env_volumes and not self.sons_proj

    def _arquivos(self) -> list:
        return list(dict.fromkeys(s[0] for s in self.sons_proj))

    def entradas(self) -> list:
        args = super().entradas()
        for a in ([self.env_volumes] if self.env_volumes else []) + self._arquivos():
            args += ["-i", a]
        return args

    def filtro(self, base: str, idx0: int, saida: str = "amix") -> str:
        k, linhas = idx0 + super().entradas().count("-i"), []
        fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
        if self.env_volumes:
            linhas += [f"{base}{fmt}[pjv]", f"[{k}:a]{fmt},volume=4[pjg]", "[pjv][pjg]amultiply[pjvoz]"]
            base, k = "[pjvoz]", k + 1
        if self.sons_proj:
            rot = []
            for i, arq in enumerate(self._arquivos()):
                meus = [s for s in self.sons_proj if s[0] == arq]
                nomes = [f"[pjs{i}_{j}]" for j in range(len(meus))]
                linhas.append(f"[{k}:a]{fmt}" + (f",asplit={len(meus)}" if len(meus) > 1 else "") + "".join(nomes))
                for j, (_, t, dur, ganho) in enumerate(meus):
                    ms = int(round(max(t, 0) * 1000))
                    linhas.append(f"{nomes[j]}atrim=0:{dur:.3f},volume={ganho:.2f}dB,"
                                  f"afade=t=out:st={max(dur - 0.05, 0):.3f}:d=0.05,adelay={ms}|{ms}[pjt{i}_{j}]")
                    rot.append(f"[pjt{i}_{j}]")
                k += 1
            linhas.append(f"{base}{''.join(rot)}amix=inputs={len(rot) + 1}:normalize=0:duration=first[pjm]")
            base = "[pjm]"
        return ";".join(linhas + [super().filtro(base, idx0, saida)])


def mistura(corte: dict, total: float, pasta: Path) -> efeitos.Mistura:
    """O Mistura do render do projeto. Qualquer problema no som extra vira aviso (a voz e o bipe sempre saem)."""
    if not corte.get("_proj"):
        return efeitos.Mistura(total)
    try:
        env = envelope_volumes(corte, Path(pasta).resolve() / "volumes_projeto.wav")
    except Exception as ex:  # noqa: BLE001
        _avisar(f"Os volumes por pedaço não entraram ({ex}).")
        env = None
    return MisturaProjeto(total, env, sons(corte, Path(pasta).resolve()))


# ------------------------------------------------------------------ músicas do projeto (no tempo FINAL)
def _lugar_musica(proj: dict, m: dict):
    """(q0, q1) no montado: a música inteira, ou de (video, inicio) até (video_fim ou video, fim). None = foi cortado."""
    if m.get("inteiro") is True or not m.get("video"):
        return 0, proj["total"]
    if not m.get("video_fim") or m["video_fim"] == m["video"]:
        fx = faixas(proj, m)
        return (fx[0][0], fx[-1][1]) if fx else None
    comeco = faixas(proj, dict(m, fim=1e6))
    fim = faixas(proj, {"video": m["video_fim"], "inicio": 0.0, "fim": m.get("fim")}, todas=True)
    fim = [y for _, y in fim if comeco and y > comeco[0][0]]
    return (comeco[0][0], max(fim)) if fim else None


def lista_musicas(corte: dict, pecas) -> list:
    """[(arquivo, ganho_db, ini, fim, comeco)] no tempo do vídeo final, como no contrato (seção 10)."""
    from .. import editor_render, musica_yt   # noqa: PLC0415
    proj, out = corte["_proj"], []
    for m in corte.get("musicas") if isinstance(corte.get("musicas"), list) else []:
        if not isinstance(m, dict) or m.get("ligado") is False:
            continue
        nome = str(m.get("nome") or "sem nome")
        lugar = _lugar_musica(proj, m)
        if not lugar:
            _avisar(f"A música “{nome}” ficou de fora: o pedaço do vídeo em que ela tocava foi cortado.")
            continue
        info = musica_yt.faixa(str(m.get("faixa") or "")) or {}
        arq = str(info.get("arquivo") or "")
        lufs = efeitos.loudness(arq) if arq and Path(arq).is_file() else None
        if lufs is None:
            _avisar(f"A música “{nome}” ficou de fora: o arquivo não está neste PC ou não abriu.")
            continue
        ajuste = efeitos.ajuste_musica_db({"musica_ajuste_pct": m.get("ajuste")})
        ganho = VOZ_LUFS - musica_yt.VOLUMES.get(m.get("volume"), musica_yt.VOLUMES["medio"]) - lufs + ajuste
        ini, fim = (editor_render.mapear_tempo(pecas, q / proj["fps"]) for q in lugar)
        out.append((arq, round(min(max(ganho, -40.0), 12.0), 2), round(ini, 3), round(fim, 3),
                    max(tempo._f(m.get("comeco"), 0.0), 0.0)))
    return out


def _mistura_com_musicas(total: float, musicas: list):
    """Mistura(musicas=...) do contrato, por parâmetro ou por atributo; None se efeitos.py ainda não souber."""
    if "musicas" in inspect.signature(efeitos.Mistura.__init__).parameters:
        return efeitos.Mistura(total, musicas=musicas)
    mist = efeitos.Mistura(total)
    if not hasattr(mist, "musicas"):
        return None
    mist.musicas = musicas
    return mist


def musicas_depois(arquivo: Path, corte: dict, total: float, fade_fim: float | None):
    """Põe as `musicas` do projeto no vídeo pronto, depois da velocidade. Devolve os nomes dos arquivos, ou None."""
    from .. import midia   # noqa: PLC0415
    if not corte.get("_proj") or not corte.get("musicas"):
        return None
    try:
        lista = lista_musicas(corte, corte.get("_pecas_tempo"))
        if not lista:
            return None
        mist = _mistura_com_musicas(total, lista)
        if mist is None:
            _avisar("A música do projeto ainda não entra no vídeo pronto nesta versão.")
            return None
        tmp = arquivo.with_name(arquivo.stem + "_mus" + arquivo.suffix)
        if midia.misturar_audio(str(arquivo), str(tmp), mist, fade_fim=fade_fim):
            tmp.replace(arquivo)
            return ", ".join(dict.fromkeys(Path(m[0]).name for m in lista))
        tmp.unlink(missing_ok=True)
    except Exception as ex:  # noqa: BLE001
        _avisar(f"A música do projeto não entrou ({str(ex)[-160:]}).")
        return None
    _avisar("A música do projeto não entrou neste vídeo (erro ao misturar o som).")
    return None
