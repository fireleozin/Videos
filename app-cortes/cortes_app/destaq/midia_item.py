"""Mídia que a pessoa põe na linha do tempo (meme, som, efeito pronto, animação, emoji): arquivo, lugar e volume.

Item (tipo "midia" do CONTRATO, seções 4 e 8): {origem, ref, midia, video, inicio, fim, comeco, pos, volume_db,
mudo...}.
- info_midia: o arquivo conferido, para quem monta a imagem;
- lugar: resolve o "auto" (longe de rosto, legenda e botões do TikTok); posição posta à mão volta igual;
- ganho_item: o volume em dB. É o MESMO número na prévia e no vídeo pronto;
- por_som: põe os sons dos itens e as músicas por pedaço na efeitos.Mistura (chamada pronta para o motor).
"""
from __future__ import annotations

import json
import math
import os
import threading
from pathlib import Path

ALVO_LUFS = -19.0                    # o que a pessoa pôs fica 5 LU abaixo da voz (-14 LUFS)
GANHO_MIN, GANHO_MAX = -24.0, 6.0     # só do ajuste automático; o volume que a pessoa pede soma depois
PEDIDO_MIN, PEDIDO_MAX = -60.0, 12.0  # os limites do ops; no mínimo = sem som
MUDO_DB = -120.0
ALVO_NARRACAO = -14.0                # narração gravada é fala: mesmo nível da voz do vídeo...
GANHO_MAX_NARRACAO = 20.0            # ...e microfone fraco precisa subir mais que um som pronto
GANHO_SEM_MEDIDA = -4.0              # som que não deu para medir (o mesmo valor do editor)
DUR_IMAGEM = 1.5
DUR_MIN, DUR_MAX_SOM = 0.05, 600.0
VISIVEL_MIN = 0.002                  # sobra menor que isso é arredondamento (o mesmo do ops: tela e vídeo concordam)
VOLUMES_MUSICA = ("baixo", "medio", "alto")


def _num(v, padrao: float = 0.0) -> float:
    try:
        x = float(v)
        return x if math.isfinite(x) else padrao
    except (TypeError, ValueError):
        return padrao


# ---------------------------------------------------------------- arquivo
def info_midia(item: dict, pasta, ow: int, oh: int, dur: float, fps: int, avisos: list | None = None,
               projeto=None) -> dict | None:
    """{"caminho", "tipo": som|video|imagem|alfa, "modo", "fundo", "tem_audio"} do item, conferido no ffprobe. None
    quando não dá para usar (o motivo vai para `avisos`, em texto para a pessoa). modo: como a imagem entra ("cartao" =
    clipe com borda; "alfa" = tem transparência; os demais são os dos efeitos prontos). projeto: pasta do projeto, onde
    ficam os itens de origem "arquivo"."""
    from . import acervo
    avisos = avisos if avisos is not None else []
    origem, ref = str(item.get("origem") or ""), str(item.get("ref") or "")
    nome = str(item.get("nome") or "").strip() or "Um item"
    if origem == "animacao":
        return _info_animacao(item, ref, nome, Path(pasta), ow, oh, dur, fps, avisos)
    cam = acervo.caminho(origem, ref, projeto)
    if cam is None:
        avisos.append(f"“{nome}” ficou de fora: o arquivo não está neste PC.")
        return None
    modo, fundo, tipo = "cartao", None, "video"
    if origem == "pronto":
        ficha = acervo.info(origem, ref) or {}
        modo, fundo = ficha.get("modo") or "screen", ficha.get("fundo")
    elif origem == "emoji":
        modo = "alfa"
    try:
        from .. import memes
        s = memes.sondar(cam)
    except Exception:  # noqa: BLE001  (arquivo estragado: o vídeo sai sem ele)
        s = {}
    if not s.get("video"):
        tipo = modo = "som"
    elif s.get("imagem") or cam.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        tipo = "imagem"
        modo = "alfa" if cam.suffix.lower() in (".png", ".webp") and modo in ("cartao", "screen") else modo
    if not s or (tipo == "som" and not s.get("audio")) or (tipo != "imagem" and _num(s.get("duracao")) <= 0.02):
        avisos.append(f"“{nome}” ficou de fora: o arquivo não abriu.")
        return None
    return {"caminho": str(cam), "tipo": tipo, "modo": modo, "fundo": fundo, "tem_audio": bool(s.get("audio"))}


def _info_animacao(item, ref, nome, pasta, ow, oh, dur, fps, avisos) -> dict | None:
    from .. import animacoes
    params = item.get("params") if isinstance(item.get("params"), dict) else {}
    ok = {k: params[k] for k in ("valor", "x_pct", "y_pct", "lugar", "y", "texto_desde") if params.get(k) is not None}
    if ref == "contador_rs" and not ok.get("valor"):
        avisos.append(f"“{nome}” ficou de fora: falta dizer o valor em reais.")
        return None
    seguro = "".join(c for c in str(item.get("id") or ref) if c.isalnum() or c in "-_")[:40] or "x"
    try:
        c = animacoes.gerar(ref, pasta / f"anim_{seguro}.mov", largura=ow, altura=oh, duracao=dur, fps=fps, **ok)
    except Exception:  # noqa: BLE001
        c = None
    if not c:
        avisos.append(f"“{nome}” ficou de fora: a animação não pôde ser desenhada.")
        return None
    return {"caminho": str(c), "tipo": "alfa", "modo": "alfa", "fundo": None, "tem_audio": False}


# ---------------------------------------------------------------- lugar na tela
# Faixas em fração do quadro (x0, x1, y0, y1). Em pé: o topo e a coluna de botões do TikTok/Reels, o texto do post
# embaixo e a legenda do app (68% da altura). Deitado: só a legenda e a barra do player.
BOTOES = {True: [(0.0, 1.0, 0.0, 0.12), (0.85, 1.0, 0.42, 1.0), (0.0, 1.0, 0.76, 1.0)],
          False: [(0.0, 1.0, 0.94, 1.0)]}
LEGENDA = {True: (0.04, 0.96, 0.60, 0.74), False: (0.10, 0.90, 0.80, 0.96)}
LARGURAS = {True: {"emoji": (24, 20, 16), "meme": (48, 40, 32, 24)},
            False: {"emoji": (12, 10, 8), "meme": (30, 24, 20, 15)}}
ALTURAS = {True: {"alta": (0.22, 0.27, 0.32), "media": (0.44, 0.50, 0.38), "baixa": (0.54, 0.52, 0.50)},
           False: {"alta": (0.22, 0.27, 0.32), "media": (0.50, 0.44, 0.38), "baixa": (0.68, 0.64, 0.60)}}
COLUNAS = {True: (50, 30, 70), False: (80, 20, 50)}
FOLGA_PX = 0.008                     # do lado menor: nada encostado em nada


def tela_cheia(item: dict) -> bool:
    """O item cobre o quadro todo (fumaça, fogo, transição, animação que se desenha sozinha)?"""
    return item.get("origem") == "animacao" or (item.get("origem") == "pronto" and item.get("midia") == "video")


def _proporcao(item: dict) -> float:
    """Largura/altura do desenho: a do arquivo quando veio no item; senão a comum da origem."""
    w, h = _num(item.get("w")), _num(item.get("h"))
    if w > 0 and h > 0:
        return min(max(w / h, 0.3), 4.0)
    return 16 / 9 if item.get("midia") == "video" else 1.0


def _zonas(rostos, ow: int, oh: int) -> list:
    """Rostos em px (x0, x1, y0, y1), da testa à boca. Aceita (cx, cy, meia altura) em fração, a mesma conta de
    legendas.zonas_rosto, ou a caixa já em px."""
    out = []
    for r in rostos or []:
        if len(r) == 3:
            fh = max(float(r[2]), 0.05) * oh
            fw = fh / 1.25
            out.append((r[0] * ow - fw, r[0] * ow + fw, r[1] * oh - 0.65 * fh, r[1] * oh + 0.45 * fh))
        elif len(r) == 4:
            out.append(tuple(float(v) for v in r))
    return out


def _px(faixa, ow, oh) -> tuple:
    return faixa[0] * ow, faixa[1] * ow, faixa[2] * oh, faixa[3] * oh


def _coberto(cx, cy, lw, lh, zona, folga=0.0) -> float:
    """Fração do item que cai em cima da zona."""
    dx = min(cx + lw / 2, zona[1] + folga) - max(cx - lw / 2, zona[0] - folga)
    dy = min(cy + lh / 2, zona[3] + folga) - max(cy - lh / 2, zona[2] - folga)
    return max(dx, 0.0) * max(dy, 0.0) / max(lw * lh, 1.0)


def lugar(item: dict, ow: int, oh: int, rostos, ocupado) -> dict:
    """{"x_pct", "y_pct", "larg_pct"}: centro e largura do item em % do quadro.
    rostos: ver _zonas. ocupado: caixas (x0, x1, y0, y1) em px do quadro com o que já está na tela (legenda, textos,
    outros itens). A faixa da legenda e os botões do TikTok contam sempre.
    "livre" volta igual (só completa a largura). "auto" já resolvido também: para procurar de novo, mande sem x/y.
    Sem lugar livre: o menos ruim, no menor tamanho, e nunca em cima do rosto se der para evitar."""
    pos = item.get("pos") if isinstance(item.get("pos"), dict) else {}
    modo = pos.get("modo") if pos.get("modo") in ("alta", "media", "baixa", "livre") else "auto"
    em_pe = oh > ow
    larguras = LARGURAS[em_pe]["emoji" if item.get("origem") == "emoji" else "meme"]
    pedida = _num(pos.get("larg_pct"))
    larg_ok = min(max(pedida, 3.0), 100.0) if pedida > 0 else None
    if pos.get("x_pct") is not None and pos.get("y_pct") is not None and modo in ("livre", "auto"):
        return {"x_pct": pos["x_pct"], "y_pct": pos["y_pct"],
                "larg_pct": pos["larg_pct"] if larg_ok else float(larguras[0])}
    if tela_cheia(item):
        return {"x_pct": 50.0, "y_pct": 50.0, "larg_pct": 100.0}
    folga, prop = FOLGA_PX * min(ow, oh), _proporcao(item)
    duras = _zonas(rostos, ow, oh)
    outras = [tuple(c) for c in ocupado or []] + [_px(LEGENDA[em_pe], ow, oh)] + [_px(b, ow, oh) for b in BOTOES[em_pe]]
    faixas = ALTURAS[em_pe]
    alturas = faixas[modo] if modo in faixas else faixas["alta"] + faixas["media"] + faixas["baixa"]
    melhor = None
    for lp in ([larg_ok] if larg_ok else larguras):
        lw = lp / 100 * ow
        lh = lw / prop
        teto = 0.42 * oh if em_pe else 0.55 * oh             # imagem em pé não toma a tela toda
        if lh > teto and not larg_ok:
            lw, lh = lw * teto / lh, teto
        for fy in alturas:
            for fx in COLUNAS[em_pe]:
                cx = min(max(fx / 100 * ow, lw / 2 + folga), ow - lw / 2 - folga)
                cy = min(max(fy * oh, lh / 2 + folga), oh - lh / 2 - folga)
                if em_pe:                                    # encosta embaixo da barra do topo, sem entrar nela
                    cy = max(cy, BOTOES[True][0][3] * oh + lh / 2 + 1.5 * folga)
                rosto = sum(_coberto(cx, cy, lw, lh, z, folga) for z in duras)
                resto = sum(_coberto(cx, cy, lw, lh, z, folga) for z in outras)
                achado = {"x_pct": round(100 * cx / ow, 2), "y_pct": round(100 * cy / oh, 2),
                          "larg_pct": round(100 * lw / ow, 2)}
                custo = 10 * rosto + resto
                if custo <= 0:
                    return achado
                if melhor is None or custo < melhor[0] - 1e-9:
                    melhor = (custo, achado)
    return melhor[1]


def cobre(item: dict, pos: dict, ow: int, oh: int, rostos, ocupado=()) -> list:
    """O que o item tampa nesse lugar: ["rosto", "legenda", "botoes", "outro"]. Para avisar sem mexer na posição que a
    pessoa escolheu."""
    if tela_cheia(item):
        return []
    lw = _num(pos.get("larg_pct"), 30.0) / 100 * ow
    cx, cy = _num(pos.get("x_pct"), 50.0) / 100 * ow, _num(pos.get("y_pct"), 50.0) / 100 * oh
    caixa = (cx, cy, lw, lw / _proporcao(item))
    grupos = [("rosto", _zonas(rostos, ow, oh)), ("legenda", [_px(LEGENDA[oh > ow], ow, oh)]),
              ("botoes", [_px(b, ow, oh) for b in BOTOES[oh > ow]]), ("outro", [tuple(c) for c in ocupado or []])]
    return [nome for nome, zonas in grupos if any(_coberto(*caixa, z) > 0.02 for z in zonas)]


# ---------------------------------------------------------------- volume
_MEDIDAS: dict | None = None         # "caminho|tamanho|data" -> LUFS (memória + um JSON pequeno no cache do app)
_trava = threading.Lock()
MAX_MEDIDAS = 2000


def _arq_medidas() -> Path:
    from .. import config
    return config.CACHE / "som_lufs_2.json"


def _medir(caminho: str) -> float | None:
    """LUFS do som como ele toca: o mono sai inteiro nos dois lados (3 dB acima da medida de um canal só). Curto
    demais para a medida normal (menos de 0,4 s): completa com silêncio, que é como o ouvido percebe um som curto
    (mais fraco que um longo do mesmo pico)."""
    import re
    from .. import midia

    def ler(filtro: str) -> tuple:
        r = midia.rodar([midia.FFMPEG, "-hide_banner", "-nostats", "-t", "120", "-i", caminho, "-map", "0:a:0", "-af",
                         filtro, "-f", "null", "-"], timeout=120)
        txt = r.stderr.decode("utf-8", "replace")
        m = re.findall(r"I:\s+(-?[\d.]+) LUFS", txt)
        entrada = re.search(r"Stream #0:\d+[^\n]*Audio: [^\n]*", txt)
        mono = bool(entrada and re.search(r", (mono|1 channels)\b", entrada.group()))
        v = float(m[-1]) if m else -70.0
        return (v if v > -69 else None), mono
    try:
        v, mono = ler("ebur128=framelog=quiet")
        if v is None:
            v, mono = ler("aresample=48000,apad=whole_dur=0.5,ebur128=framelog=quiet")
        return None if v is None else v + (10 * math.log10(2) if mono else 0.0)
    except Exception:  # noqa: BLE001
        return None


def _lufs(caminho) -> float | None:
    """LUFS do arquivo, medido uma vez só (o arquivo trocado é medido de novo)."""
    global _MEDIDAS
    try:
        st = os.stat(caminho)
    except OSError:
        return None
    chave = f"{caminho}|{st.st_size}|{st.st_mtime_ns}"
    with _trava:
        if _MEDIDAS is None:
            try:
                d = json.loads(_arq_medidas().read_text(encoding="utf-8"))
                _MEDIDAS = d if isinstance(d, dict) else {}
            except (OSError, ValueError):
                _MEDIDAS = {}
        if chave in _MEDIDAS:
            return _MEDIDAS[chave]
    v = _medir(str(caminho))
    if v is None:                    # pode ter sido só o arquivo preso no Windows: não guarda
        return None
    with _trava:
        if len(_MEDIDAS) >= MAX_MEDIDAS:
            _MEDIDAS.clear()
        _MEDIDAS[chave] = v
        try:
            from .. import config
            _arq_medidas().parent.mkdir(parents=True, exist_ok=True)
            config.gravar_atomico(_arq_medidas(), json.dumps(_MEDIDAS))
        except OSError:              # cache é só para ser rápido
            pass
    return v


def ganho_item(item: dict, projeto=None) -> float:
    """Ganho (dB) do som do item: o ajuste automático leva o som a -19 LUFS (entre -24 e +6 dB) e o volume que a
    pessoa pediu soma POR CIMA, inteiro (-60 = sem som); o limitador no fim da mistura segura o pico. Sons do app
    (pop, ding, whoosh) usam o ganho já calibrado. Som mono toca inteiro nos dois lados, na prévia e no vídeo. `mudo`
    não muda o número: quem toca é que pula o item. Narração gravada: -14 LUFS, com ajuste de até +20 dB. projeto:
    pasta do projeto (só para a origem "arquivo")."""
    pedido = min(max(_num(item.get("volume_db")), PEDIDO_MIN), PEDIDO_MAX)
    narra = item.get("papel") == "narracao"
    origem, ref = str(item.get("origem") or ""), str(item.get("ref") or "")
    if item.get("midia") == "imagem" or origem in ("emoji", "animacao"):
        return 0.0
    if origem == "som":
        from .. import efeitos
        base = efeitos.GANHO_SFX.get(ref, GANHO_SEM_MEDIDA)
    else:
        from . import acervo
        cam = acervo.caminho(origem, ref, projeto)
        lufs = _lufs(cam) if cam else None
        base = GANHO_SEM_MEDIDA if lufs is None else (ALVO_NARRACAO if narra else ALVO_LUFS) - lufs
    if pedido <= PEDIDO_MIN:
        return MUDO_DB
    return round(min(max(base, GANHO_MIN), GANHO_MAX_NARRACAO if narra else GANHO_MAX) + pedido, 2)


# ---------------------------------------------------------------- som na mistura (para o motor)
def _com_som(corte: dict) -> list:
    return [e for e in corte.get("edicoes") or [] if isinstance(e, dict) and e.get("tipo") == "midia"
            and e.get("ligado") is not False and not e.get("mudo")
            and _num(e.get("volume_db")) > PEDIDO_MIN and e.get("estado") != "esperando"
            and e.get("midia") != "imagem" and e.get("origem") not in ("emoji", "animacao")]


def _musicas(corte: dict) -> list:
    return [m for m in corte.get("musicas") or [] if isinstance(m, dict) and m.get("ligado") is not False
            and m.get("faixa")]


def tem_som(corte: dict) -> bool:
    """O corte tem som posto pela pessoa ou música por pedaço?"""
    return bool(_com_som(corte) or _musicas(corte))


def _com_pedaco(info_trechos: list, corte: dict) -> list:
    """info_trechos com o `id` e a `copia` do pedaço do projeto, achados pelo índice no plano ("oi") quando faltam."""
    plano, out = corte.get("trechos") or [], []
    for x in info_trechos:
        oi = x.get("oi")
        t = plano[oi] if isinstance(oi, int) and 0 <= oi < len(plano) and isinstance(plano[oi], dict) else {}
        out.append(dict(x, id=x.get("id") or t.get("id"), copia=x.get("copia") or t.get("copia") or 0))
    return out


def janela_item(e: dict, info_trechos: list, montado: float) -> tuple | None:
    """(t0, t1) do item no vídeo montado (imagem ou som), ou None se o momento dele saiu do vídeo. O mesmo pedaço que
    ops.trecho_do_item mostra na tela: o que tem o começo do item; senão, o que tem a sobra maior. Começo cortado ou
    riscado: entra na emenda. A duração pedida fica. `trecho`: só naquele pedaço ("-" = foi cortado)."""
    ini, fim = _num(e.get("inicio")), _num(e.get("fim"))
    so, copia = e.get("trecho"), e.get("copia") or 0
    grupos: dict = {}                               # pedaço do projeto -> [contém o começo, sobra, 1º instante]
    for k, x in enumerate(info_trechos):
        if x.get("video") != e.get("video") or x.get("cold"):
            continue
        if x.get("id") != so if so else (x.get("copia") or 0) != copia:
            continue
        a, em = float(x["orig_a"]), float(x["offset"])
        ints = x.get("ints") or []
        g = grupos.setdefault(x.get("id") or f"#{k}", [False, 0.0, None])
        if ints and a + ints[0][0] - 1e-3 <= ini < a + ints[-1][1] - 1e-3:
            g[0] = True
        for p, q in ints:
            i0, i1 = max(ini, a + p), min(fim, a + q)
            if i1 - i0 > VISIVEL_MIN:
                g[1] += i1 - i0
                t = em + i0 - (a + p)
                g[2] = t if g[2] is None else min(g[2], t)
            em += q - p
    vivos = [g for g in grupos.values() if g[2] is not None]
    if not vivos:
        return None
    t0 = max(vivos, key=lambda g: (g[0], g[1]))[2]
    t1 = min(t0 + fim - ini, montado)
    return (round(t0, 3), round(t1, 3)) if t1 - t0 > VISIVEL_MIN else None


def pedacos_montados(info_trechos: list, video: str, ini: float, fim: float) -> list:
    """[(t0, t1)] em que [ini, fim] do vídeo de origem aparece no vídeo montado, com os pedaços colados juntos. Um corte
    no meio (ou bem no começo) da música não a derruba: ela só fica menor. Pedaço repetido ("copia") não conta."""
    faixas = []
    for x in info_trechos:
        if x.get("video") != video or x.get("cold") or x.get("copia"):
            continue
        a, em = float(x["orig_a"]), float(x["offset"])
        for p, q in x.get("ints") or []:
            i0, i1 = max(ini, a + p), min(fim, a + q)
            if i1 > i0:
                faixas.append([em + i0 - (a + p), em + i1 - (a + p)])
            em += q - p
    juntos = []
    for t0, t1 in sorted(faixas):
        if juntos and t0 - juntos[-1][1] < 0.06:
            juntos[-1][1] = max(juntos[-1][1], t1)
        else:
            juntos.append([t0, t1])
    return [(round(a, 3), round(b, 3)) for a, b in juntos if b - a >= 0.1]


def faixas_da_musica(m: dict, info_trechos: list, montado: float) -> list:
    """[(ini, fim)] da música no vídeo montado (segundos, antes da velocidade); vazia = o momento dela foi cortado.
    - `inteiro` ou sem `video`: o vídeo todo;
    - um vídeo só: onde a parte dela aparece (começo, meio ou fim cortado: fica o que sobrou);
    - `video_fim`: do começo num vídeo ao fim em outro, sem parar no caminho. Ponta cortada: a emenda onde ela estaria.
      Se a pessoa inverteu a ordem dos vídeos, toca só até o fim da parte em que começa."""
    if m.get("inteiro") or not m.get("video"):
        return [(0.0, round(montado, 3))] if montado > 0.1 else []
    v0, v1, ini, fim = m["video"], m.get("video_fim") or m["video"], _num(m.get("inicio")), _num(m.get("fim"), 1e9)
    if v1 == v0:
        return pedacos_montados(info_trechos, v0, ini, fim)
    depois, antes = pedacos_montados(info_trechos, v0, ini, 1e9), pedacos_montados(info_trechos, v0, 0.0, ini)
    ate, seguinte = pedacos_montados(info_trechos, v1, 0.0, fim), pedacos_montados(info_trechos, v1, fim, 1e9)
    if not (depois or antes) or not (ate or seguinte):       # um dos dois vídeos saiu inteiro: fica o que sobrou
        return depois or ate
    t0 = depois[0][0] if depois else antes[-1][1]
    t1 = ate[-1][1] if ate else seguinte[0][0]
    return [(t0, t1)] if t1 - t0 >= 0.1 else depois[:1]


def ganho_previa_musica(m: dict, cfg: dict) -> float | None:
    """Ganho (dB) com que a prévia toca a música `m` nas pausas da fala (na fala, 8 dB a menos): o nível que sai no
    vídeo pronto. None se a faixa não está neste PC."""
    from .. import efeitos, musica_yt
    g = _ganho_da_musica(musica_yt.faixa(str(m.get("faixa") or "")) or {}, m, cfg or {})
    return None if g is None else round(g + efeitos.CURVA_DB, 2)


def _ganho_da_musica(faixa: dict, m: dict, cfg: dict) -> float | None:
    """Ganho para efeitos.Mistura.musicas (a curva que abaixa na fala ainda tira efeitos.CURVA_DB)."""
    from .. import efeitos, musica_yt
    lufs = _lufs(faixa["arquivo"]) if faixa.get("arquivo") else None
    if lufs is None:
        return None
    nivel = str(m.get("volume") or "")
    abaixo = musica_yt.VOLUMES.get(nivel) or _num(cfg.get("musica_lu_abaixo_voz"), 18.0) or 18.0
    return efeitos.ganho_musica(lufs, abaixo, {"musica_ajuste_pct": m.get("ajuste")})


def por_som(mist, corte: dict, info_trechos: list, falas: list, cfg: dict, pasta, pecas: list | None = None,
            avisos: list | None = None, janela=None, projeto=None) -> bool:
    """Põe em `mist` (efeitos.Mistura) os sons dos itens "midia" e as `musicas` do corte. True se entrou alguma coisa.
    info_trechos: os do render (tempo montado). falas: [(ini, fim)] já no tempo de `mist` (abaixam a música).
    pecas: corte["_pecas_tempo"] quando a mistura é feita DEPOIS da velocidade/replay: cada som cai no instante novo,
    sem ficar lento nem rápido. janela(e) -> (t0, t1) ou None: de fábrica, janela_item.
    projeto: pasta do projeto (gravações e arquivos da pessoa). Item "inteiro": do começo ao fim, repetindo se
    for curto.
    Narração (papel "narracao"): entra em `linha` (tempo montado), abaixa a música como a fala do vídeo e, com
    abaixar_original_db, também o som do vídeo."""
    from .. import editor_render, efeitos, musica_yt
    from . import acervo
    avisos = avisos if avisos is not None else []
    montado = pecas[-1][1] if pecas else mist.total
    info_trechos = _com_pedaco(info_trechos, corte)
    janela = janela or (lambda e: janela_item(e, info_trechos, montado))
    novo = (lambda t: editor_render.mapear_tempo(pecas, t)) if pecas else (lambda t: t)
    itens, musicas, fundos, narradas, abaixar = [], [], [], [], []
    for e in _com_som(corte):
        nome = str(e.get("nome") or "").strip() or "Um som"
        cam = acervo.caminho(str(e.get("origem") or ""), str(e.get("ref") or ""), projeto)
        if cam is None:
            avisos.append(f"“{nome}” ficou sem som: o arquivo não está neste PC.")
            continue
        if e.get("midia") == "video" and not _tem_audio(cam):
            continue
        ganho, comeco = ganho_item(e, projeto), max(_num(e.get("comeco")), 0.0)
        if comeco and 0 < efeitos.duracao_som(str(cam)) <= comeco + DUR_MIN:
            avisos.append(f"“{nome}” ficou de fora: ele é mais curto do que o ponto de começo escolhido.")
            continue
        if e.get("linha") is not None:
            t, dur = max(_num(e["linha"]), 0.0), max(_num(e.get("dur")), DUR_MIN)
            if t >= montado - DUR_MIN:
                avisos.append(f"“{nome}” ficou de fora: o vídeo acaba antes dela.")
                continue
            t = novo(t)
            itens.append((str(cam), round(t, 3), round(dur, 3), ganho, comeco))
            if e.get("papel") == "narracao":
                fim = min(t + dur, mist.total)
                narradas.append((t, fim))
                if _num(e.get("abaixar_original_db")) < 0:
                    abaixar.append((t, fim, _num(e["abaixar_original_db"])))
            continue
        if e.get("inteiro"):
            if 0 < efeitos.duracao_som(str(cam)) < efeitos.CURTINHO < mist.total:      # repetir viraria um zumbido
                avisos.append(f"“{nome}” é curto demais para tocar o vídeo todo: tocou uma vez, no começo.")
                itens.append((str(cam), 0.0, efeitos.CURTINHO, ganho, 0.0))
                continue
            fundos.append((str(cam), ganho, 0.0, round(mist.total, 3)))
            continue
        ini = _num(e.get("inicio"))
        fim = _num(e.get("fim"), ini + DUR_IMAGEM)
        jan = janela(dict(e, inicio=ini, fim=max(fim, ini + DUR_MIN)))
        if not jan:
            avisos.append(f"“{nome}” ficou de fora: o momento dele foi cortado do vídeo.")
            continue
        dur = min(max(fim - ini, DUR_MIN), DUR_MAX_SOM)          # corte no meio da cena não encurta o som
        itens.append((str(cam), round(novo(jan[0]), 3), round(dur, 3), ganho, comeco))
    for m in _musicas(corte):
        faixa = musica_yt.faixa(str(m["faixa"])) or {}
        ganho = _ganho_da_musica(faixa, m, cfg or {})
        if ganho is None:
            avisos.append(f"A música “{m.get('nome') or faixa.get('titulo') or 'escolhida'}” não está neste PC e ficou "
                          "de fora.")
            continue
        comeco = max(_num(m.get("comeco")), 0.0)
        titulo = m.get("nome") or faixa.get("titulo") or "escolhida"
        if comeco and 0 < efeitos.duracao_som(str(faixa["arquivo"])) <= comeco + 0.5:
            avisos.append(f"A música “{titulo}” é mais curta do que o ponto de começo escolhido: ela toca do início.")
            comeco = 0.0
        faixas = faixas_da_musica(m, info_trechos, montado)
        if not faixas:
            avisos.append(f"A música “{titulo}” ficou de fora: o momento dela foi cortado do vídeo.")
        for a, b in faixas:
            a, b = novo(a), novo(b)
            if b - a < 0.1:
                continue
            musicas.append((str(faixa["arquivo"]), round(ganho, 2), round(a, 3), round(b, 3), round(comeco, 3)))
            comeco += b - a                                      # depois do vão, a música continua de onde estava
    if not itens and not musicas and not fundos:
        return False
    pasta = Path(pasta).resolve()
    mist.itens, mist.musicas = list(mist.itens) + itens, list(mist.musicas) + musicas
    mist.fundos = list(mist.fundos) + fundos
    mist.pasta = mist.pasta or str(pasta)
    mist.avisos = avisos                                         # som que não abrir na hora de juntar avisa aqui
    if (musicas and not mist.musica) or (narradas and (musicas or mist.musica)):
        env = efeitos.envelope_ducking(list(falas) + narradas, mist.total, str(mist.arquivo_novo("envelope", ".wav")),
                                       duck_db=-efeitos.DUCK_MUSICA_DB)
        if mist.musica:
            mist.musica = (mist.musica[0], mist.musica[1], env)
        else:
            mist.envelope = env
    if abaixar:
        mist.baixar_voz = efeitos.envelope_original(abaixar, mist.total,
                                                   str(mist.arquivo_novo("envelope", ".wav")))
    return True


def _tem_audio(caminho) -> bool:
    from .. import memes
    try:
        return bool(memes.sondar(caminho)["audio"])
    except Exception:  # noqa: BLE001
        return False


def som_depois(arquivo, cfg: dict, semente: str, falas: list, total: float, pasta, fade_fim: float | None,
               corte: dict, info_trechos: list, com_musica: bool, avisos: list | None = None, projeto=None):
    """A passada de som DEPOIS da velocidade/replay: música do vídeo todo (se com_musica), músicas por pedaço e sons,
    todos no tempo novo. Troca o arquivo no lugar. Devolve o nome da música do vídeo todo, "" se só entraram sons, ou
    None se nada entrou (com aviso quando devia ter entrado)."""
    from .. import efeitos, midia
    arquivo, pasta = Path(arquivo), Path(pasta).resolve()
    avisos = avisos if avisos is not None else []
    mist = efeitos.Mistura(total, pasta)
    tmp = arquivo.with_name(arquivo.stem + "_som" + arquivo.suffix)
    try:
        tem = efeitos.preparar_musica(mist, cfg, semente, falas, pasta) if com_musica else False
        tem = por_som(mist, corte, info_trechos, falas, cfg, pasta, corte.get("_pecas_tempo"), avisos,
                      projeto=projeto) or tem
        if not tem:
            return None
        if midia.misturar_audio(str(arquivo), str(tmp), mist, fade_fim=fade_fim):
            efeitos.trocar_arquivo(tmp, arquivo)
            return Path(mist.musica[0]).name if mist.musica else ""
    except Exception:  # noqa: BLE001
        pass
    efeitos.apagar_sobra(tmp)
    if efeitos.AVISO_SONS not in avisos:                         # a mistura pode já ter avisado a mesma coisa
        avisos.append(efeitos.AVISO_SONS)
    return None
