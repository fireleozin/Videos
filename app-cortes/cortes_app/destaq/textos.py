"""Textos na tela do Destaq Cut: os itens tipo "texto" de corte["edicoes"] desenhados no mesmo .ass da legenda.

Item (docs/destaq_cut/CONTRATO.md, seções 4 e 8):
  {"id","tipo":"texto","video","inicio","fim","trecho"?,"inteiro"?, "texto","estilo": contorno|dinheiro|tarja,
   "pos": {"modo": alta|media|baixa|livre|auto, "x_pct","y_pct"}, "tamanho": 40 a 250, "cor": "#RRGGBB" ou None,
   "animacao": pop|aparecer|nenhuma, "ligado"}

- "inteiro": true = do começo ao fim do vídeo pronto (video, inicio e fim não contam); "trecho": "-" = o pedaço dele foi
  cortado, não aparece.
- Tempo: a mesma conta do projeto (tempo.py). Pedaço cortado do meio não divide o texto; quadro parado também não.
- alta/media/baixa/auto: vai para a altura livre mais perto da pedida (rosto, legenda e outros textos ocupam lugar).
- livre: x_pct e y_pct são o CENTRO, a posição é da pessoa (só não deixa sair do quadro) e a legenda é que desvia; se
  não houver lugar para ela, some só enquanto o texto está por cima (`desviar_legenda`).
- Nada some calado: `preparar` devolve os avisos, e quem chama decide onde mostrar.

Medidas: docs/destaq_cut/mapas/prova_janela.md, seção 5. Sempre \\pos (nunca \\move): é o que renderizar._caixas_ass lê para
animação e meme desviarem do texto.
"""
from __future__ import annotations

import re
from functools import lru_cache

from .. import legendas as L
from . import tempo

ESTILOS = {
    "contorno": dict(fonte="Montserrat Black", arq="Montserrat-Black.ttf", fs=124, fs169=104, bord=6.5, shad=3.0,
                     alfa="70", maiusc=False, entrelinha=0.80, cor="#FFFFFF", contorno="#000000"),
    "dinheiro": dict(fonte="Montserrat Black", arq="Montserrat-Black.ttf", fs=150, fs169=124, bord=7.0, shad=4.0,
                     alfa="60", maiusc=True, entrelinha=0.80, cor=None, contorno="#04140B"),
    "tarja": dict(fonte="Inter Black", arq="Inter-Black.otf", fs=76, fs169=64, bord=0.0, shad=0.0,
                  alfa="FF", maiusc=False, entrelinha=1.12, cor=None, contorno="#000000"),
}
MODOS = ("alta", "media", "baixa", "livre", "auto")
ANIMACOES = ("pop", "aparecer", "nenhuma")
LARG_MAX = {True: 0.84, False: 0.70}                       # em pé / deitado
CENTRO = {True: {"alta": 20.5, "media": 45.0, "baixa": 60.0}, False: {"alta": 14.0, "media": 48.0, "baixa": 70.0}}
FAIXA_Y = {True: (230 / 1920, 1440 / 1920), False: (40 / 1080, 1040 / 1080)}     # abas em cima, botões embaixo
TAMANHO = (40, 250)
LINHAS = 3                   # até aqui a letra diminui para caber; só com a letra no mínimo entram mais linhas
LETRA_MIN = 34
MAX_TEXTOS = 400
MAX_LETRAS = 300
DUR_MIN = 0.1                # s: menos que isso só pisca
CAMADA = 12                  # acima de legenda, selo e pop-up; todos na mesma, para o texto de cima cobrir o de baixo
DESVIO_MIN = 0.3             # s: a legenda só muda de lugar se dividir a tela com o texto por mais que isso


def _cor(v, padrao=None):
    return v.upper() if isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v) else padrao


def _curto(t: str) -> str:
    return t if len(t) <= 40 else t[:39].rstrip() + "…"


def _texto_limpo(bruto, cfg=None) -> str:
    """Sem emoji nem código do .ass; a quebra de linha que a pessoa digitou fica; palavrão sai disfarçado."""
    linhas = [L.texto_tela(x) for x in str(bruto or "").replace("\r", "").split("\n")]
    return "\n".join(" ".join(L.mascarar_palavrao(p, cfg) for p in x.split()) for x in linhas if x)


# ------------------------------------------------------------------ tempo
def _faixas(calc: dict, item: dict, ini: float, fim: float) -> list:
    """[(q0, q1)] do item no montado. Atravessa o quadro parado que ficou no meio dele."""
    fx = tempo._faixas_no_montado(calc["linha"], item["video"], ini, fim, calc["fps"], item.get("trecho"))
    parados = [(em, em + n) for _, que, _, n, em in calc["linha"] if que == "parado"]
    juntas = []
    for x, y in fx:
        if juntas:
            z = juntas[-1][1]
            for p0, p1 in parados:
                z = p1 if p0 == z else z
            if z == x:
                juntas[-1] = (juntas[-1][0], y)
                continue
        juntas.append((x, y))
    return juntas


def preparar(corte: dict, calc: dict, cfg: dict | None = None) -> tuple:
    """(textos, avisos). textos = [{id, t0, t1, texto, estilo, modo, x, y, tamanho, cor, animacao}] no tempo montado.
    calc = tempo.calcular(...). cfg: a do canal (os palavrões que ela cadastrou também saem disfarçados)."""
    out, avisos, fps = [], [], calc["fps"]
    itens = [e for e in corte.get("edicoes") or [] if isinstance(e, dict) and e.get("tipo") == "texto"
             and e.get("ligado") is not False]
    if len(itens) > MAX_TEXTOS:
        avisos.append(f"São {len(itens)} textos na tela: só os {MAX_TEXTOS} primeiros entraram no vídeo.")
        itens = sorted(itens, key=lambda e: tempo._f(e.get("inicio"), 0.0))[:MAX_TEXTOS]
    for n, e in enumerate(itens):
        bruto = str(e.get("texto") or "")
        texto = _texto_limpo(bruto, cfg)
        if not texto:
            avisos.append("Um texto só com emoji não aparece no vídeo: as letras do app não têm esses desenhos." if bruto.strip()
                          else "Há um texto vazio na linha do tempo: ele não aparece no vídeo.")
            continue
        if L._EMOJI.search(bruto):
            avisos.append(f"O texto “{_curto(texto)}” sai sem os emojis: as letras do app não têm esses desenhos.")
        if len(texto) > MAX_LETRAS:
            avisos.append(f"O texto “{_curto(texto)}” é longo demais: só as primeiras {MAX_LETRAS} letras aparecem.")
            texto = texto[:MAX_LETRAS].rsplit(" ", 1)[0]
        inteiro = e.get("inteiro") is True
        ini, fim = tempo._f(e.get("inicio")), tempo._f(e.get("fim"))
        if inteiro:
            ini, fim = 0.0, 0.0
        elif ini is None or not isinstance(e.get("video"), str):
            avisos.append(f"O texto “{_curto(texto)}” ficou de fora: falta dizer em que momento ele entra.")
            continue
        fim = fim if fim is not None and fim > ini else ini + 2.5
        todas = [(0, calc["total"])] if inteiro else _faixas(calc, e, ini, fim)
        fx = [(x, y) for x, y in todas if (y - x) / fps >= DUR_MIN]
        if not fx:
            avisos.append(f"O texto “{_curto(texto)}” não aparece: o pedaço do vídeo em que ele estava foi cortado.")
            continue
        pos = e.get("pos") if isinstance(e.get("pos"), dict) else {}
        modo = pos.get("modo") if pos.get("modo") in MODOS else "auto"
        x_pct, y_pct = tempo._f(pos.get("x_pct"), 50.0), tempo._f(pos.get("y_pct"), 50.0)
        base = {"id": str(e.get("id") or f"x{n + 1}"), "texto": texto,
                "estilo": e.get("estilo") if e.get("estilo") in ESTILOS else "contorno", "modo": modo,
                "x": min(max(x_pct, 0.0), 100.0), "y": min(max(y_pct, 0.0), 100.0),
                "tamanho": min(max(tempo._f(e.get("tamanho"), 100.0), TAMANHO[0]), TAMANHO[1]), "cor": _cor(e.get("cor")),
                "animacao": e.get("animacao") if e.get("animacao") in ANIMACOES else "pop"}
        out += [dict(base, t0=x / fps, t1=y / fps) for x, y in fx]
    return sorted(out, key=lambda t: t["t0"]), list(dict.fromkeys(avisos))


# ------------------------------------------------------------------ medida
def _partir(token: str, f, larg: float) -> list:
    """Palavra que sozinha não cabe na linha (um link, por exemplo): vira pedaços."""
    out = []
    while f.getlength(token) > larg and len(token) > 1:
        n = len(token) - 1
        while n > 1 and f.getlength(token[:n]) > larg:
            n -= 1
        out.append(token[:n])
        token = token[n:]
    return out + [token]


def _quebrar(texto: str, fs: int, larg: float, arq: str) -> list:
    """Linhas que cabem em `larg`, no menor número possível e de larguras parecidas (nenhuma palavra sozinha na última,
    se der). "R$ 300" e "143 km" nunca se separam. Nenhuma palavra some."""
    f, out = L._fonte_pil(fs, arq), []
    for par in texto.split("\n"):
        ps = [x for p in L._tokens_inseparaveis(par) for x in _partir(p, f, larg)]
        w = [f.getlength(p) for p in ps]
        esp, n = f.getlength(" "), len(ps)

        def largura(i, j):
            return sum(w[i:j]) + esp * (j - i - 1)
        # melhor[i] = (linhas, soma dos quadrados da sobra, onde a primeira linha termina) para as palavras i em diante
        melhor = [(0, 0.0, n)] * (n + 1)
        for i in range(n - 1, -1, -1):
            cands = []
            for j in range(i + 1, n + 1):
                lw = largura(i, j)
                if lw > larg and j > i + 1:
                    break
                cands.append((melhor[j][0] + 1, melhor[j][1] + (larg - lw) ** 2, j))
            melhor[i] = min(cands)
        i = 0
        while i < n:
            j = melhor[i][2]
            out.append(" ".join(ps[i:j]))
            i = j
    return out


@lru_cache(maxsize=512)
def _medir(texto: str, estilo: str, tamanho: float, W: int, H: int) -> tuple:
    """(linhas, letra, largura, altura, bordas x e y até a caixa) em px de W x H."""
    r, vertical, k = ESTILOS[estilo], H >= W, min(W, H) / 1080
    texto = texto.upper() if r["maiusc"] else texto
    fs = max(int((r["fs"] if vertical else r["fs169"]) * tamanho / 100 * k), 8)
    minimo = min(int(LETRA_MIN * k), fs)
    folga = 0.84 * fs if estilo == "tarja" else 0.0
    larg_max = W * LARG_MAX[vertical]
    max_linhas = max(LINHAS, texto.count("\n") + 1)
    while True:
        linhas = _quebrar(texto, fs, larg_max - folga, r["arq"])
        f = L._fonte_pil(fs, r["arq"])
        inteiras = sum(len(x.split()) for x in linhas) == len(texto.split())       # nenhuma palavra partida no meio
        if fs <= minimo or (len(linhas) <= max_linhas and inteiras and len(linhas) * fs * r["entrelinha"] <= 0.8 * H):
            break
        fs = max(int(fs * 0.94), minimo)
        folga = 0.84 * fs if estilo == "tarja" else 0.0
    larg, alt = max(f.getlength(x) for x in linhas), fs * r["entrelinha"] * len(linhas)
    bx, by = (0.42 * fs, 0.20 * fs) if estilo == "tarja" else ((r["bord"] + r["shad"]) * k,) * 2
    return tuple(linhas), fs, larg, alt, bx, by


def _dentro(c: float, meia: float, total: float) -> float:
    """O centro mais perto de `c` que não deixa a caixa sair do quadro."""
    return total / 2 if 2 * meia >= total else min(max(c, meia), total - meia)


def _retangulo(t: dict, W: int, H: int, cy: float | None = None) -> tuple:
    """(x0, y0, x1, y1) do texto em px. cy None = a posição pedida (nos modos automáticos, a altura preferida)."""
    _, _, larg, alt, bx, by = _medir(t["texto"], t["estilo"], t["tamanho"], W, H)
    mw, mh = larg / 2 + bx, alt / 2 + by
    if t["modo"] == "livre":
        cx, cy = W * t["x"] / 100, H * t["y"] / 100 if cy is None else cy
    else:
        cx = W / 2
        cy = H * CENTRO[H >= W].get(t["modo"], CENTRO[H >= W]["alta"]) / 100 if cy is None else cy
    cx, cy = _dentro(cx, mw, W), _dentro(cy, mh, H)
    return cx - mw, cy - mh, cx + mw, cy + mh


def _em_pct(cx0, y0, x1, y1, W, H) -> dict:
    p = lambda v, t: round(100 * v / t, 3)          # noqa: E731
    return {"x_pct": p((cx0 + x1) / 2, W), "y_pct": p((y0 + y1) / 2, H), "larg_pct": p(x1 - cx0, W), "alt_pct": p(y1 - y0, H)}


def caixa(item: dict, W: int = 1080, H: int = 1920) -> dict | None:
    """A caixa de um item "texto" para as alças da tela, em % do quadro (centro e tamanho): {"x_pct","y_pct","larg_pct",
    "alt_pct"}. Não olha o resto do vídeo: nos modos automáticos é a altura preferida; onde o texto ficou de verdade vem em
    legenda_projeto.ass_do_projeto()["textos"]. None = não há nada para desenhar."""
    fala = {"fps": 30, "total": 300, "linha": [({"id": "t", "video": "V", "a": 0.0}, "video", 0, 300, 0)]}
    ts, _ = preparar({"edicoes": [dict(item, tipo="texto", ligado=True, video="V", trecho=None, inicio=0, fim=5)]}, fala)
    return _em_pct(*_retangulo(ts[0], W, H), W, H) if ts else None


# ------------------------------------------------------------------ desenho
def _entrada(t: dict) -> str:
    """Efeito de entrada e saída, encurtado quando o texto fica pouco tempo na tela."""
    dur = int((t["t1"] - t["t0"]) * 1000)
    if t["animacao"] == "nenhuma":
        return ""
    if t["animacao"] == "aparecer":
        return f"\\fad({min(120, dur // 4)},{min(200, dur // 4)})"
    if dur >= 700:
        return L._ANIM_GANCHO
    return f"\\fscx85\\fscy85\\t(0,{max(dur // 4, 1)},\\fscx100\\fscy100)\\fad(0,{dur // 4})"


def desenhar(t: dict, ret: tuple, W: int, H: int, cor_dinheiro: str, cor_canal: str) -> list:
    r, k = ESTILOS[t["estilo"]], min(W, H) / 1080
    linhas, fs, larg, alt, bx, by = _medir(t["texto"], t["estilo"], t["tamanho"], W, H)
    cx, cy = (ret[0] + ret[2]) / 2, (ret[1] + ret[3]) / 2
    T, anim, ev = f"{L._ts(t['t0'])},{L._ts(t['t1'])}", _entrada(t), []
    if t["estilo"] == "tarja":
        fundo = t["cor"] or cor_canal
        cor, borda, desce = "#111111" if L._claro(fundo) else "#FFFFFF", "\\bord0\\shad0", fs * 0.035
        ev.append(f"Dialogue: {CAMADA},{T},Caixa,,0,0,0,,{{\\an5\\pos({cx:.0f},{cy:.0f})\\c&H{L._cor_tag(fundo)}&\\bord0\\shad0"
                  f"{anim}\\p1}}{L._ret_arredondado(0, 0, larg + 2 * bx, alt + 2 * by, 0.24 * fs)}")
    else:
        cor, desce = t["cor"] or r["cor"] or cor_dinheiro, 0.0
        contorno = r["contorno"] if _luz(cor) > 0.10 else "#FFFFFF"      # letra escura pede contorno branco
        fator = k * min(max(fs / ((r["fs"] if H >= W else r["fs169"]) * k), 0.45), 1.6)       # acompanha o tamanho
        borda = (f"\\3c&H{L._cor_tag(contorno)}&\\bord{r['bord'] * fator:.1f}\\4c&H000000&\\4a&H{r['alfa']}&"
                 f"\\shad{r['shad'] * fator:.1f}")
    for n, x in enumerate(linhas):
        y = cy - alt / 2 + alt / len(linhas) * (n + 0.5) + desce
        ev.append(f"Dialogue: {CAMADA},{T},Tit,,0,0,0,,{{\\an5\\pos({cx:.0f},{y:.0f})\\fn{r['fonte']}\\fs{fs}"
                  f"\\c&H{L._cor_tag(cor)}&{borda}{anim}}}{L._esc(x)}")
    return ev


def _luz(cor: str) -> float:
    r, g, b = (int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# ------------------------------------------------------------------ lugar
def _cruza(a: tuple, b: tuple, folga: float = 0.0) -> bool:
    return a[0] < b[2] + folga and b[0] - folga < a[2] and a[1] < b[3] + folga and b[1] - folga < a[3]


def _rostos(rostos_tempo: list, t0: float, t1: float, W: int, H: int) -> list:
    """[[(x0, y0, x1, y1)]] por amostra: da testa à boca, entre t0 e t1."""
    return [[(x0, y0, x1, y1) for x0, x1, y0, y1 in L.zonas_rosto(lst, W, H)]
            for t, lst in L._no_tempo(rostos_tempo, t0 - 0.1, t1 + 0.1)]


def _altura(t: dict, W: int, H: int, ocupado: list, rostos_tempo: list) -> tuple:
    """O retângulo livre mais perto da altura pedida. Conta, nesta ordem: outros textos, legenda, rosto, distância."""
    ret = _retangulo(t, W, H)
    mh, pedido = (ret[3] - ret[1]) / 2, (ret[1] + ret[3]) / 2
    y0, y1 = (v * H for v in FAIXA_Y[H >= W])
    lo, hi = y0 + mh, y1 - mh
    if lo > hi:
        return ret
    amostras = _rostos(rostos_tempo, t["t0"], t["t1"], W, H)
    faixas = [o for o in ocupado if o[2] < t["t1"] and t["t0"] < o[3]]
    folga = 14 * H / 1920

    def custo(cy):
        r = _retangulo(t, W, H, cy)
        bate = sum(40 if len(o) > 4 else 10 for o in faixas
                   if _cruza(r, (o[4][0], o[0], o[4][1], o[1]) if len(o) > 4 else (0, o[0], W, o[1]), folga))
        cara = sum(1 for zs in amostras if any(_cruza(r, z, folga) for z in zs)) / max(len(amostras), 1)
        return bate + 5 * cara + abs(cy - pedido) / H
    pedido = min(max(pedido, lo), hi)
    passos = int((hi - lo) / (0.0125 * H))
    cands = [pedido] + [lo + (hi - lo) * i / max(passos, 1) for i in range(passos + 1)]
    return _retangulo(t, W, H, min(cands, key=custo))


def _guardar(t: dict, ret: tuple, W: int, H: int) -> None:
    t["caixa"], t["_ret"] = _em_pct(*ret, W, H), ret


def por_livres(textos: list, W: int, H: int) -> list:
    """Marca o lugar dos textos livres (antes da legenda) e devolve [(x0, y0, x1, y1, t0, t1)] para ela desviar."""
    out = []
    for t in textos:
        if t["modo"] == "livre":
            _guardar(t, _retangulo(t, W, H), W, H)
            out.append((*t["_ret"], t["t0"], t["t1"]))
    return out


def por_automaticos(textos: list, W: int, H: int, ocupado: list, rostos_tempo: list) -> list:
    """Escolhe a altura dos outros (depois da legenda). ocupado = [(y0, y1, t0, t1)] da legenda, selos e afins. Devolve as
    faixas de tempo em que não houve jeito e a legenda precisa sair: [(t0, t1)]."""
    meus = [(r[1], r[3], t["t0"], t["t1"], (r[0], r[2])) for t in textos if (r := t.get("_ret"))]
    sair = []
    for t in textos:
        if t["modo"] == "livre":
            continue
        ret = _altura(t, W, H, list(ocupado) + meus, rostos_tempo)
        _guardar(t, ret, W, H)
        meus.append((ret[1], ret[3], t["t0"], t["t1"], (ret[0], ret[2])))
        sair += [(max(a, t["t0"]), min(b, t["t1"])) for y0, y1, a, b in ocupado
                 if a < t["t1"] and t["t0"] < b and y0 < ret[3] and ret[1] < y1]
    return sair


def desviar_legenda(blocos: list, ys: list, meia, larg_fn, y_faixa: tuple, livres: list, ocupado: list, rostos_tempo: list,
                    W: int, H: int, fim: float) -> tuple:
    """A legenda dá lugar aos textos livres: o bloco inteiro vai para a altura livre mais perto (logo acima ou logo abaixo
    do texto) e volta quando o texto sai. Sem lugar, some só enquanto o texto está ali. meia(bloco) = metade da altura
    dele. Devolve (ys, [(t0, t1)] em que a legenda some)."""
    ys, sair, ant = list(ys), [], None
    livres = sorted(livres, key=lambda x: x[4])
    dur_max = max((x[5] - x[4] for x in livres), default=0.0)
    ini = 0
    for bi, bl in enumerate(blocos):
        t0 = bl[0]["t"]
        t1 = min(blocos[bi + 1][0]["t"] if bi + 1 < len(blocos) else fim, bl[-1]["fim"] + 0.6)
        while ini < len(livres) and livres[ini][4] + dur_max <= t0:
            ini += 1
        perto = []
        for x in livres[ini:]:
            if x[4] >= t1:
                break
            if x[5] > t0:
                perto.append(x)
        if not perto:
            ant = None
            continue
        m, larg = meia(bl), larg_fn(bl)

        def ret(y, m=m, larg=larg):
            return W / 2 - larg / 2, y - m, W / 2 + larg / 2, y + m
        bate = [x for x in perto if _cruza(ret(ys[bi]), x, 6)]
        # encostou só na pontinha do bloco: some nesse instante, sem tirar o bloco inteiro do lugar
        sair += [(max(x[4], t0), min(x[5], t1)) for x in bate if min(x[5], t1) - max(x[4], t0) < DESVIO_MIN]
        bate = [x for x in bate if min(x[5], t1) - max(x[4], t0) >= DESVIO_MIN]
        if not bate:
            ant = None
            continue
        folga = 14 * H / 1920
        amostras = _rostos(rostos_tempo, t0, t1, W, H)
        outros = [o for o in ocupado if o[2] < t1 and t0 < o[3]]

        def serve(y):
            r = ret(y)
            return (y_faixa[0] <= y - m and y + m <= y_faixa[1] and not any(_cruza(r, x, 6) for x in perto)
                    and not any(_cruza(r, z) for zs in amostras for z in zs)
                    and not any(r[1] < o[1] and o[0] < r[3] for o in outros))
        cands = sorted({y for x in perto for y in (x[1] - folga - m, x[3] + folga + m)}, key=lambda y: abs(y - ys[bi]))
        if ant is not None and serve(ant):          # não fica pulando entre em cima e embaixo do mesmo texto
            cands.insert(0, ant)
        novo = next((y for y in cands if serve(y)), None)
        if novo is None:
            sair += [(max(x[4], t0), min(x[5], t1)) for x in bate]
            ant = None
        else:
            ys[bi] = ant = int(round(novo))
    return ys, sair


def esconder(ev: list, faixas: list, minimo: float = 0.05) -> list:
    """Tira os eventos `ev` (só os da legenda) do ar nas faixas [(t0, t1)]: o que atravessa a borda fica cortado nela."""
    juntas = []
    for a, b in sorted((a, b) for a, b in faixas if b > a):
        if juntas and a <= juntas[-1][1]:
            juntas[-1][1] = max(juntas[-1][1], b)
        else:
            juntas.append([a, b])
    if not juntas:
        return ev

    def seg(ts):
        h, m, s = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    out = []
    for ln in ev:
        c = ln.split(",", 3)
        a, b = seg(c[1]), seg(c[2])
        sobra, mexeu = [(a, b)], False
        for x, y in juntas:
            if x >= b:
                break
            if y > a:
                mexeu = True
                sobra = [p for s0, s1 in sobra for p in ((s0, min(s1, x)), (max(s0, y), s1)) if p[1] > p[0]]
        if not mexeu:
            out.append(ln)
            continue
        out += [",".join((c[0], L._ts(s0), L._ts(s1), c[3])) for s0, s1 in sobra if s1 - s0 >= minimo]
    return out


def eventos(textos: list, W: int, H: int, cor_dinheiro: str, cor_canal: str) -> list:
    return [ln for t in textos if t.get("_ret") for ln in desenhar(t, t["_ret"], W, H, cor_dinheiro, cor_canal)]


def para_a_tela(textos: list) -> list:
    """[{"id","t0","t1","x_pct","y_pct","larg_pct","alt_pct"}] (tempo montado) de onde cada texto ficou."""
    return [{"id": t["id"], "t0": round(t["t0"], 3), "t1": round(t["t1"], 3), **t["caixa"]} for t in textos if t.get("caixa")]
