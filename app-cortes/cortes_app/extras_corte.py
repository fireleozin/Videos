"""Efeitos prontos, animações do app e logo dentro do render de um corte (1.5.0).

O renderizar.py chama `aplicar(...)` uma vez, depois dos memes e antes das legendas: aqui entram as entradas e os
filtros do FFmpeg (overlays, transições, elementos, animações em ASS e a logo) e os sons (que vão para a Mistura,
por cima da voz já limpa). Tudo é extra: item que falta, arquivo estragado ou tempo que não cabe vira aviso e o
corte sai sem ele.

Corte.extras (no plano, por corte):
    [{uid, tipo: "efeito"|"animacao", id, quando: "auto"|segundos do vídeo final, duracao?: s,
      lugar?: "alto"|"baixo", alvo?: {x_pct, y_pct}, valor?: número (R$ subindo)}]
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import animacoes, config, efeitos, midia

MAX_EXTRAS = 8                       # por corte (o guia pede 1 efeito pronto a cada 30 s; a tela avisa)
INICIO_LIVRE, FIM_LIVRE = 2.5, 2.0   # guia: nada além do gancho nos 2,5 s iniciais nem nos 2 s finais
ESPACO_AUTO = 4.0                    # dois extras automáticos ficam a pelo menos 4 s um do outro
SOM_LUFS = -28.0                     # efeito sonoro 12–16 LU abaixo da fala (-14 LUFS)
SOM_DUR_MAX = 6.0
FOLGA_SOM_INI, FOLGA_SOM_FIM = 0.15, 0.3
SAI_SOM_CORTADO = 0.08               # saída suave do som que a duração pedida corta no meio
LOGO_LARG = (6, 18)                  # % da largura (guia: logo ≤ 18%)
LOGO_OPAC = (70, 85)                 # % (guia: 70–85%)
LOGO_PADRAO = {"mostrar": False, "largura_pct": 12, "posicao": "sup_dir", "opacidade_pct": 80}


@dataclass
class Resultado:
    atual: str
    n_ent: int
    popups: list
    sons: list = field(default_factory=list)          # para Mistura.extras: (arquivo, tempo, duração, ganho_db)
    usados: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    logo: bool = False
    anims: list = field(default_factory=list)          # animações no animacoes.ass (conferidas com a legenda depois)
    lugares: object = None
    W: int = 1080
    H: int = 1920
    pasta: object = None


# ---------------------------------------------------------------- logo
def arquivo_logo() -> Path:
    return config.MARCA / "logo.png"


def logo_cfg(ap: dict) -> dict:
    lg = ap.get("logo") if isinstance(ap.get("logo"), dict) else {}
    out = dict(LOGO_PADRAO)
    out["mostrar"] = config._booleano(lg.get("mostrar"), False)
    try:
        out["largura_pct"] = min(max(float(lg.get("largura_pct", 12)), LOGO_LARG[0]), LOGO_LARG[1])
    except (TypeError, ValueError):
        pass
    try:
        out["opacidade_pct"] = min(max(float(lg.get("opacidade_pct", 80)), LOGO_OPAC[0]), LOGO_OPAC[1])
    except (TypeError, ValueError):
        pass
    if lg.get("posicao") in ("sup_esq", "sup_dir"):
        out["posicao"] = lg["posicao"]
    return out


def geometria_logo(lg: dict, W: int, H: int) -> tuple:
    """(x, y, lado_max) em px de W x H. Cantos de cima, dentro da área segura (embaixo ficam a legenda e os botões
    das redes). Vertical: 60 px das laterais, topo em y 240; 16:9: 50 px das bordas."""
    vertical = H > W
    lado = lg["largura_pct"] / 100 * (W if vertical else H)
    margem_x, y = (60, 240) if vertical else (50, 50)
    x = margem_x if lg["posicao"] == "sup_esq" else W - margem_x - lado
    return x, y, lado


# ---------------------------------------------------------------- tempos automáticos
def _livre(t: float, dur: float, total: float, ocupados: list, ini_min: float) -> bool:
    if t < ini_min or t + dur > total - FIM_LIVRE + 1e-6:
        return False
    return all(abs(t - o) >= ESPACO_AUTO for o in ocupados)


def _primeiro_livre(cands: list, dur: float, total: float, ocupados: list, ini_min: float) -> float | None:
    for c in cands:
        if _livre(c, dur, total, ocupados, ini_min):
            return round(c, 3)
    # sem candidato: o primeiro lugar livre entre o começo permitido e o fim
    t = ini_min
    while t + dur <= total - FIM_LIVRE:
        if _livre(t, dur, total, ocupados, ini_min):
            return round(t, 3)
        t += 0.5
    return None


def _valor_do_popup(p: dict) -> float | None:
    txt = str(p.get("texto") or "")
    m = re.search(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?", txt)
    if not m:
        return None
    v = float(m.group(1).replace(".", "")) + (int(m.group(2)) / (10 ** len(m.group(2))) if m.group(2) else 0)
    if re.search(r"\bmil\b", txt, re.I) and v < 1000:
        v *= 1000
    return v


def _quando(x) -> float | None:
    if x in (None, "", "auto"):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and v >= 0 else None


# ---------------------------------------------------------------- som
def _preparar_som(origem: str, pasta: Path, k: int, dur_max: float) -> tuple:
    """WAV com 0,15 s de silêncio antes e 0,3 s depois (a Mistura faz fade nas pontas: o ataque do som fica
    inteiro) e o ganho para ~-28 LUFS. Devolve (arquivo, duração com as folgas, ganho_db).
    O limite de duração vale para o SOM (antes contava o silêncio da frente: perdia os últimos 0,15 s e um som
    menor que isso saía mudo); som parado no meio some em 80 ms, em vez de parar seco."""
    saida = pasta / f"efeito_som_{k}.wav"
    ms = int(FOLGA_SOM_INI * 1000)
    inteiro = efeitos.duracao_som(origem)
    fecha = (f"afade=t=out:st={max(dur_max - SAI_SOM_CORTADO, 0):.3f}:d={SAI_SOM_CORTADO},"
             if inteiro > dur_max + 0.02 else "")
    midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-t", f"{dur_max:.3f}", "-i", origem, "-vn",
                 "-af", f"aresample=48000,aformat=channel_layouts=stereo,{fecha}adelay={ms}|{ms},"
                        f"apad=pad_dur={FOLGA_SOM_FIM}", "-c:a", "pcm_s16le", str(saida)], timeout=60)
    dur = efeitos.duracao_som(str(saida)) or dur_max + FOLGA_SOM_INI + FOLGA_SOM_FIM
    lufs = efeitos.loudness(str(saida))
    if lufs is not None:
        ganho = SOM_LUFS - lufs
    else:                                   # curto demais para medir: pelo pico (-12 dBFS)
        r = subprocess.run([midia.FFMPEG, "-hide_banner", "-nostats", "-i", str(saida), "-af", "volumedetect",
                            "-f", "null", "-"], capture_output=True, timeout=60)
        m = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr.decode("utf-8", "replace"))
        ganho = -12.0 - float(m.group(1)) if m else -10.0
    return str(saida), float(dur), float(min(max(ganho, -30.0), 8.0))


# ---------------------------------------------------------------- vídeo/imagem
_BLEND = {"screen", "screen_rapido", "multiply", "lumakey"}


def _modo_render(item: dict) -> str:
    modo = item.get("modo") or "screen"
    if modo == "lumakey":
        return "multiply" if item.get("fundo") == "branco" else "screen"
    if modo == "screen_rapido":
        return "screen"
    return modo


# ---------------------------------------------------------------- lugar livre na tela
CANDIDATOS_ALTO = (0.27, 0.33, 0.39, 0.45, 0.51, 0.56)       # centro (fração da altura), do preferido ao último


ESPERA_VALOR = 1.5                   # "R$ subindo" no máximo 1,5 s depois do valor falado (senão confunde)
ESPERA_MAX = 3.0                     # sem lugar/janela livre: espera até 3 s (além do gancho); depois, fica de fora
PASSO_ESPERA = 0.25
DUR_POPUP_ITEM = 1.8                 # quanto um pop-up ocupa a tela (o card, o mais longo)
MAX_ITENS_TELA = 2                   # guia: no máximo 2 coisas na tela além da legenda


class Lugares:
    """Onde e quando uma animação/elemento entra sem brigar com o resto:
    - fora do rosto (testa até a boca) durante TODO o tempo dela, em todos os planos (as amostras de rosto do vídeo
      final, inclusive quando o plano troca para um close no meio);
    - fora da faixa da legenda, da área proibida (botões das redes) e do gancho enquanto ele está na tela;
    - orçamento de densidade: no máximo 2 itens na tela além da legenda (gancho, REC, animação, pop-up, selo).
    Sem lugar/janela livre, espera a próxima janela (até 3 s depois do pedido, ou do fim do gancho); senão fica de
    fora com aviso (como o meme). Registra cada item colocado para os seguintes respeitarem."""

    def __init__(self, ap: dict, W: int, H: int, rostos_tempo: list, gancho_ate: float, total: float,
                 popups: list | None = None):
        from . import legendas
        self.W, self.H, self.rostos, self.gancho_ate, self.total = W, H, rostos_tempo or [], gancho_ate, total
        self.zonas_rosto = legendas.zonas_rosto
        vertical = H > W
        self.y_min, self.y_max = (230 * H / 1920, 1440 * H / 1920) if vertical else (0.08 * H, 0.92 * H)
        leg = float((ap.get("legenda") or {}).get("pos_y_pct") or 68)
        self.legenda = ((leg - 8) / 100 * H, (leg + 5) / 100 * H)
        tit = float((ap.get("titulo") or {}).get("pos_y_pct") or 19)
        self.gancho = ((tit - 8.5) / 100 * H, (tit + 8.5) / 100 * H)
        self.obstaculos_fn = None              # (t, dur) -> caixas já desenhadas (legenda etc.), quando existem
        self.itens = [(0.0, gancho_ate)] if gancho_ate > 0 else []
        self.itens += [(float(p["t"]), float(p["t"]) + DUR_POPUP_ITEM) for p in popups or [] if "t" in p]

    def registrar(self, a: float, b: float) -> None:
        self.itens.append((a, b))

    def lotacao(self, a: float, b: float) -> int:
        """Quantos itens estão na tela ao mesmo tempo (no pior instante) entre a e b."""
        marcos = sorted({a} | {x for x, y in self.itens if a <= x < b})
        return max((sum(1 for x, y in self.itens if x <= m < y) for m in marcos), default=0)

    def _rosto(self, t0: float, t1: float, x0: float, x1: float, y0: float, y1: float) -> float:
        area = 0.0
        for t, rs in self.rostos:
            if t0 - 0.3 <= t <= t1 + 0.3:            # o tempo TODO da animação (e um pouco antes/depois)
                for zx0, zx1, zy0, zy1 in self.zonas_rosto(rs, self.W, self.H):
                    area += max(0.0, min(x1, zx1) - max(x0, zx0)) * max(0.0, min(y1, zy1) - max(y0, zy0))
        return area

    def _y_livre(self, t: float, dur: float, larg: float, acima: float, abaixo: float, preferido: str,
                 obstaculos: list | None = None):
        cands = list(CANDIDATOS_ALTO if preferido != "baixo" else reversed(CANDIDATOS_ALTO))
        x0, x1 = (self.W - larg) / 2, (self.W + larg) / 2
        for f in cands:
            y = f * self.H
            a, b = y - acima, y + abaixo
            if a < self.y_min or b > self.y_max or (a < self.legenda[1] and b > self.legenda[0]):
                continue
            if t < self.gancho_ate and a < self.gancho[1] and b > self.gancho[0]:
                continue
            obst = obstaculos if obstaculos is not None else (self.obstaculos_fn(t, dur) if self.obstaculos_fn else [])
            if any(min(x1, ox1) > max(x0, ox0) and min(b, oy1) > max(a, oy0) for ox0, ox1, oy0, oy1 in obst):
                continue
            if self._rosto(t, t + dur, x0, x1, a, b) <= 0:
                return y
        return None

    def colocar(self, t: float, dur: float, caixa: tuple | None = None, preferido: str = "alto",
                esperar_gancho: bool = False, espera_max: float | None = None):
        """(t, y|None) onde entra, ou None (fica de fora). caixa = (largura, acima, abaixo) para escolher a altura;
        sem caixa (seta, círculo) só o tempo muda. esperar_gancho: não entra enquanto o gancho está na tela."""
        limite = max(t, self.gancho_ate if (esperar_gancho or caixa) else t) + ESPERA_MAX
        if espera_max is not None:                 # preso a uma fala (o valor dito): só um pouco depois dela
            limite = t + espera_max
        tt = t
        while tt <= limite + 1e-6 and tt + dur <= self.total - 0.3:      # inteira (nada de cortar no fim)
            d = dur
            if not (esperar_gancho and tt < self.gancho_ate) and self.lotacao(tt, tt + d) < MAX_ITENS_TELA:
                y = self._y_livre(tt, d, *caixa, preferido) if caixa else None
                if not caixa or y is not None:
                    self.registrar(tt, tt + d)
                    return round(tt, 3), y
            tt += PASSO_ESPERA
        return None


def conferir_legenda(res: "Resultado", ass_legendas, total: float) -> int:
    """Depois do legendas.ass pronto: a legenda desvia do rosto e pode subir (no close vai a ~y 510); nenhuma animação
    com lugar (contador, "curte e segue", sininho) pode ficar em cima dela, do gancho, dos pop-ups ou dos selos em
    NENHUM instante. Quem bate muda de altura, espera (contador: até 1,5 s; outros: até 3 s) ou sai com aviso.
    Regrava o animacoes.ass. Devolve quantas mudaram."""
    from .renderizar import _caixas_ass
    lug = res.lugares
    if not res.anims or lug is None or res.pasta is None:
        return 0
    mudou, fica = 0, []
    for a in res.anims:
        cx = animacoes.caixa(a["id"], res.W, res.H, a["params"]) if "y" in a["params"] else None
        if not cx:
            fica.append(a)
            continue
        larg, acima, abaixo = cx
        x0, x1 = (res.W - larg) / 2, (res.W + larg) / 2

        def bate(t, y):
            return any(min(x1, b[1]) > max(x0, b[0]) and min(y + abaixo, b[3]) > max(y - acima, b[2])
                       for b in _caixas_ass(ass_legendas, t, t + a["dur"], res.W, res.H))
        if not bate(a["t"], a["params"]["y"]):
            fica.append(a)
            continue
        espera = ESPERA_VALOR if a["id"] == "contador_rs" else ESPERA_MAX
        tt, achou = a["t"], None
        while tt <= a["t"] + espera + 1e-6 and tt + a["dur"] <= total - 0.3:
            obst = _caixas_ass(ass_legendas, tt, tt + a["dur"], res.W, res.H)
            y = lug._y_livre(tt, a["dur"], larg, acima, abaixo, a["params"].get("lugar") or "alto", obst)
            if y is not None:
                achou = (tt, y)
                break
            tt += PASSO_ESPERA
        nome = animacoes.POR_ID[a["id"]]["nome"]
        mudou += 1
        if achou is None:
            res.avisos.append(f"{nome}: a legenda ocupa o único lugar livre do rosto nesse momento; ficou de fora.")
            res.usados = [u for u in res.usados if not (u.get("id") == a["id"] and u.get("t") == round(a["t"], 2))]
            continue
        for u in res.usados:
            if u.get("id") == a["id"] and u.get("t") == round(a["t"], 2):
                u["t"] = round(achou[0], 2)
        a["t"], a["params"]["y"] = achou[0], round(achou[1])
        fica.append(a)
    if mudou:
        res.anims[:] = fica
        animacoes.gerar_ass(fica, res.W, res.H, Path(res.pasta) / "animacoes.ass")
    return mudou


# contexto do render em andamento (a thread que renderiza o corte): o editor da 1.6 usa o mesmo lugar livre
import threading as _threading  # noqa: E402
_CTX = _threading.local()


def ajustar_animacao_editor(e: dict, t0: float, t1: float):
    """Para as animações feitas no editor (edicoes "pronto" de origem "animacao"): a mesma regra do lugar livre,
    do gancho e da densidade. Devolve (t0, t1, e com "_params_anim") ou None (fica de fora; aviso no relatório)."""
    lug = getattr(_CTX, "lugares", None)
    eid = str(e.get("efeito") or "")
    if lug is None or eid not in animacoes.POR_ID:
        return t0, t1, e
    dur = t1 - t0
    extra = {}
    if eid == "moldura_rec":
        lug.registrar(max(t0, lug.gancho_ate), t1)               # só o "REC" e o cronômetro (os cantos não)
        if t0 < lug.gancho_ate:
            extra["texto_desde"] = round(lug.gancho_ate - t0, 3)        # o .mov da animação começa em 0
        return t0, t1, dict(e, _params_anim=extra)
    params = {"valor": e.get("valor")} if e.get("valor") is not None else {}
    pasta = getattr(_CTX, "pasta", None)
    if pasta is not None and (Path(pasta) / "legendas.ass").is_file():   # o editor monta depois da legenda
        from .renderizar import _caixas_ass
        arq = Path(pasta) / "legendas.ass"
        lug.obstaculos_fn = lambda t, d: _caixas_ass(arq, t, t + d, lug.W, lug.H)
    cx = animacoes.caixa(eid, lug.W, lug.H, params)
    r = lug.colocar(t0, dur, cx, "baixo" if eid == "curte_segue" else "alto", esperar_gancho=not cx,
                    espera_max=ESPERA_VALOR if eid == "contador_rs" else None)
    if r is None:
        avisos = getattr(_CTX, "avisos", None)
        if avisos is not None:
            avisos.append(f"{animacoes.POR_ID[eid]['nome']} (editor): sem lugar livre do rosto e do gancho perto desse "
                          "momento; ficou de fora.")
        return None
    t_novo, y = r
    if y is not None:
        extra["y"] = round(y)
    return t_novo, min(t_novo + dur, lug.total), dict(e, _params_anim=extra)


def aplicar(corte: dict, ap: dict, cfg: dict, *, total: float, W: int, H: int, ow: int, oh: int, fps: int,
            pasta: Path, info_trechos: list, popups: list, reacoes: list, tit_ate: float,
            entradas: list, filtros: list, atual: str, n_ent: int, previa: bool = False) -> Resultado:
    """Põe os extras do corte e a logo no grafo (entradas/filtros são alterados aqui). Ver o topo do arquivo."""
    _CTX.lugares, _CTX.avisos, _CTX.pasta = None, None, pasta
    from . import efeitos_prontos
    res = Resultado(atual=atual, n_ent=n_ent, popups=list(popups))
    pedidos = [] if corte.get("_sem_prontos") else \
        [x for x in (corte.get("extras") or []) if isinstance(x, dict)][:MAX_EXTRAS]
    ini_min = max(INICIO_LIVRE, float(tit_ate or 0) + 0.2)
    emendas = sorted(x["offset"] for x in info_trechos[1:] if not x.get("cont")) if info_trechos else []
    reac = sorted(r0 for r0, _ in (reacoes or []))
    dinheiro = [p for p in popups if p.get("tipo") == "dinheiro"]
    ocupados_auto: list = []         # extras de imagem automáticos (um a cada 4 s)
    sons_auto: list = []             # sons automáticos (contam à parte: um "vush" junto da seta é natural)
    blends, sobrepostos, anims = [], [], []
    gancho_ate = float(tit_ate or 0) + 0.2 if tit_ate else 0.0
    try:
        from .renderizar import _rostos_no_tempo
        rostos_tempo = _rostos_no_tempo(info_trechos, ow, oh)
    except Exception:  # noqa: BLE001  (sem amostras de rosto: só legenda, gancho e área proibida contam)
        rostos_tempo = []
    lugares = Lugares(ap, W, H, rostos_tempo, gancho_ate, total, popups)
    _CTX.lugares, _CTX.avisos = lugares, res.avisos
    # a moldura REC ocupa a tela toda: entra primeiro na conta da densidade
    pedidos = sorted(pedidos, key=lambda x: 0 if x.get("tipo") == "animacao" and x.get("id") == "moldura_rec" else 1)

    # ---------- decidir tempo, duração e o arquivo de cada extra ----------
    for k, x in enumerate(pedidos):
        tipo, eid = x.get("tipo"), str(x.get("id") or "")
        manual = _quando(x.get("quando"))
        try:
            if tipo == "animacao":
                if eid not in animacoes.POR_ID:
                    res.avisos.append(f"Animação desconhecida ({eid}): ficou de fora.")
                    continue
                nome = animacoes.POR_ID[eid]["nome"]
                params = {"lugar": x.get("lugar") if x.get("lugar") in ("alto", "baixo") else None}
                alvo = x.get("alvo") if isinstance(x.get("alvo"), dict) else {}
                for c in ("x_pct", "y_pct"):
                    if isinstance(alvo.get(c), (int, float)):
                        params[c] = float(alvo[c])
                dur = float(x.get("duracao") or animacoes.dur_padrao(eid, total))
                if eid == "moldura_rec":
                    t = manual if manual is not None else 0.0
                    dur = float(x.get("duracao") or (total - t))
                elif eid == "contador_rs":
                    valor = x.get("valor")
                    alvo_p = None
                    if manual is None:
                        alvo_p = next((p for p in dinheiro if p["t"] >= 1.0 and p["t"] + dur <= total - 0.5), None)
                        t = alvo_p["t"] if alvo_p else None
                    else:
                        t = manual
                        alvo_p = min(dinheiro, key=lambda p: abs(p["t"] - t), default=None)
                        if alvo_p and abs(alvo_p["t"] - t) > 3.0:
                            alvo_p = None
                    if not isinstance(valor, (int, float)) or valor <= 0:
                        valor = _valor_do_popup(alvo_p) if alvo_p else None
                    if t is None or not valor:
                        res.avisos.append(f"{nome}: não achei um valor em reais falado no corte (escolha o valor e "
                                          "o tempo na revisão).")
                        continue
                    params["valor"] = float(valor)
                    if alvo_p is not None:          # o contador substitui o pop-up desse valor
                        res.popups = [p for p in res.popups if p is not alvo_p]
                elif eid in ("curte_segue", "sininho"):
                    t = manual if manual is not None else max(ini_min, total - FIM_LIVRE - dur)
                else:                                # seta, círculo
                    t = manual if manual is not None else _primeiro_livre(
                        [r + 0.2 for r in reac] + [total * 0.4], dur, total, ocupados_auto, ini_min)
                if t is None:
                    res.avisos.append(f"{nome}: não coube no corte (curto demais).")
                    continue
                t = min(max(float(t), 0.0), max(total - 0.5, 0.0))
                dur = min(dur, total - t)
                if dur < 0.5:
                    res.avisos.append(f"{nome}: não coube no fim do corte.")
                    continue
                # nada de animação por baixo do gancho nem em cima do rosto, e no máximo 2 itens na tela: o REC
                # esconde o texto até o gancho sair; seta e círculo esperam; contador, "curte e segue" e sininho vão
                # para um lugar livre durante TODO o tempo deles, ou esperam (até 3 s), ou ficam de fora
                if eid == "moldura_rec":
                    lugares.registrar(max(t, gancho_ate), t + dur)     # só o "REC" e o cronômetro (os cantos não)
                    if t < gancho_ate:
                        params["texto_desde"] = gancho_ate
                else:
                    if eid == "contador_rs" and params.get("valor"):
                        # o pop-up que ele substitui não conta na densidade
                        lugares.itens = [i for i in lugares.itens
                                         if not any(abs(i[0] - p["t"]) < 1e-6 for p in popups if p not in res.popups)]
                    cx = animacoes.caixa(eid, W, H, params)
                    r = lugares.colocar(t, dur, cx, params.get("lugar") or ("baixo" if eid == "curte_segue" else "alto"),
                                        esperar_gancho=not cx,
                                        espera_max=ESPERA_VALOR if eid == "contador_rs" else None)
                    if r is None and eid == "contador_rs":
                        if alvo_p is not None and alvo_p not in res.popups:
                            res.popups.append(alvo_p)           # o pop-up do valor volta (ele já mostra o valor)
                            res.popups.sort(key=lambda p: p["t"])
                        res.avisos.append(f"{nome}: sem lugar livre logo depois do valor falado; ficou o pop-up do "
                                          "valor no lugar.")
                        continue
                    if r is None and manual is None and eid in ("curte_segue", "sininho"):
                        # automático perto do fim sem lugar livre: tenta uma janela livre um pouco antes
                        r = lugares.colocar(max(ini_min, total - FIM_LIVRE - dur - 6.0), dur, cx,
                                            params.get("lugar") or ("baixo" if eid == "curte_segue" else "alto"))
                    if r is None:
                        res.avisos.append(f"{nome}: sem lugar livre do rosto, do gancho e dos outros elementos perto "
                                          "desse momento; ficou de fora.")
                        continue
                    t, y = r
                    dur = min(dur, total - t)
                    if y is not None:
                        params["y"] = round(y)
                if dur < 0.5:
                    res.avisos.append(f"{nome}: não coube depois do gancho.")
                    continue
                if manual is None:
                    ocupados_auto.append(t)
                anims.append({"id": eid, "t": t, "dur": dur, "params": {k_: v for k_, v in params.items() if v is not None}})
                res.usados.append({"uid": x.get("uid"), "tipo": "animacao", "id": eid, "nome": nome,
                                   "t": round(t, 2), "dur": round(dur, 2), "auto": manual is None})
                continue

            if tipo != "efeito":
                continue
            item = efeitos_prontos.usavel(eid)
            if not item:
                res.avisos.append(f"Efeito “{eid}” não está pronto neste PC (não baixado ou marcado como fora): "
                                  "ficou de fora.")
                continue
            cat = item["categoria"]
            dur_arq = float(item.get("duracao") or 0) or 3.0
            etq = set(item.get("etiquetas") or [])
            if cat == "sons":
                dur = min(float(x.get("duracao") or dur_arq), SOM_DUR_MAX, dur_arq + 0.05)
                if manual is not None:
                    t = manual
                else:
                    cands = []
                    if etq & {"dinheiro", "cash", "moeda", "ding", "sucesso", "meta", "celebracao", "hype"}:
                        cands += [p["t"] - 0.05 for p in dinheiro]
                    if etq & {"transicao", "whoosh"}:
                        cands += [e - 0.2 for e in emendas]
                    if etq & {"suspense", "gancho"}:
                        cands += [0.3]
                    cands += [r + 0.25 for r in reac] + [total * 0.4]
                    # som pode cair no começo (não é imagem): só não fica a menos de 4 s de outro extra automático
                    t = next((c for c in cands if 0.2 <= c <= total - dur - 0.3
                              and all(abs(c - o) >= ESPACO_AUTO for o in sons_auto)), None)
                if t is None:
                    res.avisos.append(f"Som “{item['nome']}”: não coube no corte.")
                    continue
                t = min(max(float(t), FOLGA_SOM_INI), max(total - 0.3, FOLGA_SOM_INI))
                arq, dur_w, ganho = _preparar_som(item["caminho"], pasta, k, min(dur, total - t + 0.05))
                res.sons.append((arq, round(t - FOLGA_SOM_INI, 3), dur_w, ganho))
                if manual is None:
                    sons_auto.append(t)
                res.usados.append({"uid": x.get("uid"), "tipo": "efeito", "id": eid, "nome": item["nome"],
                                   "categoria": cat, "t": round(t, 2), "dur": round(dur, 2), "auto": manual is None})
                continue

            # vídeo / imagem
            modo = _modo_render(item)
            imagem = Path(item["caminho"]).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
            if cat == "transicoes":
                d_pad = 0.4 if item.get("modo") == "screen_rapido" else 0.9
                dur = min(float(x.get("duracao") or d_pad), dur_arq, 3.0)
                if manual is not None:
                    t = manual
                else:
                    cands = [e - dur / 2 for e in emendas] + [total * 0.5 - dur / 2]
                    t = _primeiro_livre(cands, dur, total, ocupados_auto, ini_min)
            else:
                dur = min(float(x.get("duracao") or 3.0), 12.0 if imagem else dur_arq, 12.0)
                t = manual if manual is not None else _primeiro_livre(
                    [r + 0.1 for r in reac] + [total * 0.35], dur, total, ocupados_auto, ini_min)
            if t is None:
                res.avisos.append(f"“{item['nome']}”: não coube no corte.")
                continue
            t = min(max(float(t), 0.0), max(total - 0.4, 0.0))
            dur = min(dur, total - t)
            if dur < 0.2:
                res.avisos.append(f"“{item['nome']}”: não coube no fim do corte.")
                continue
            if manual is None:
                ocupados_auto.append(t)
            ini_clip = 0.0 if imagem else min(float(x.get("inicio_clip") or 0.0), max(dur_arq - dur, 0.0))
            alvo = {"item": item, "t": t, "dur": dur, "modo": modo, "imagem": imagem, "ini": ini_clip,
                    "lugar": x.get("lugar") if x.get("lugar") in ("alto", "baixo") else "alto", "cat": cat}
            (blends if modo in _BLEND else sobrepostos).append(alvo)
            res.usados.append({"uid": x.get("uid"), "tipo": "efeito", "id": eid, "nome": item["nome"], "categoria": cat,
                               "t": round(t, 2), "dur": round(dur, 2), "auto": manual is None, "modo": modo})
        except Exception as e:  # noqa: BLE001  (um extra com problema não derruba o corte)
            res.avisos.append(f"Extra {eid or '?'} ficou de fora ({str(e)[:120]}).")

    # ---------- montar o grafo ----------
    fade_in, fade_out = 0.12, 0.2

    def entrada(a) -> int:
        if a["imagem"]:
            entradas.extend(["-loop", "1", "-framerate", str(fps), "-t", f"{a['dur'] + 0.1:.3f}", "-i", a["item"]["caminho"]])
        else:
            entradas.extend(["-ss", f"{a['ini']:.3f}", "-t", f"{a['dur'] + 0.1:.3f}", "-i", a["item"]["caminho"]])
        res.n_ent += 1
        return res.n_ent - 1

    if blends:
        filtros.append(f"{res.atual}format=gbrp[xb_base]")
        cur = "[xb_base]"
        for j, a in enumerate(blends):
            n = entrada(a)
            branco = a["modo"] == "multiply"
            cor = "white" if branco else "black"
            fo = max(a["dur"] - fade_out, 0.0)
            filtros.append(f"[{n}:v]fps={fps},scale={ow}:{oh}:force_original_aspect_ratio=increase:flags=bicubic,"
                           f"crop={ow}:{oh},setsar=1,format=gbrp,trim=duration={a['dur']:.3f},setpts=PTS-STARTPTS,"
                           f"fade=t=in:st=0:d={min(fade_in, a['dur'] / 3):.3f}:color={cor},"
                           f"fade=t=out:st={fo:.3f}:d={min(fade_out, a['dur'] / 3):.3f}:color={cor},"
                           f"tpad=start_duration={a['t']:.3f}:stop_duration={total + 1:.3f}:color={cor}[xb{j}]")
            modo_b = "multiply" if branco else "screen"
            filtros.append(f"{cur}[xb{j}]blend=all_mode={modo_b}:shortest=1:"
                           f"enable='between(t,{a['t']:.3f},{a['t'] + a['dur']:.3f})'[xbo{j}]")
            cur = f"[xbo{j}]"
        filtros.append(f"{cur}format=yuv420p[xb_fim]")
        res.atual = "[xb_fim]"

    for j, a in enumerate(sobrepostos):
        n = entrada(a)
        fo = max(a["dur"] - fade_out, 0.0)
        modo = a["modo"]
        fades = (f"fade=t=in:st=0:d={min(fade_in, a['dur'] / 3):.3f}:alpha=1,"
                 f"fade=t=out:st={fo:.3f}:d={min(fade_out, a['dur'] / 3):.3f}:alpha=1")
        if modo in ("alfa", "cartao") and (a["imagem"] or a["cat"] == "elementos"):
            # elemento recortado (PNG com transparência ou imagem com borda): 46% da largura, no lugar escolhido
            lw = int(ow * 0.46) // 2 * 2
            lh = int(oh * 0.26) // 2 * 2
            borda = "" if modo == "alfa" else (f",pad=iw+{max(int(ow * 0.011), 2) * 2}:ih+{max(int(ow * 0.011), 2) * 2}:"
                                                f"{max(int(ow * 0.011), 2)}:{max(int(ow * 0.011), 2)}:color=white")
            r_ = lugares.colocar(a["t"], a["dur"], (0.46 * W, 0.13 * H, 0.13 * H), a["lugar"])
            if r_ is None:
                res.avisos.append(f"“{a['item']['nome']}”: sem lugar livre do rosto perto desse momento; ficou de fora.")
                res.usados = [u for u in res.usados if not (u.get("tipo") == "efeito" and u.get("id") == a["item"]["id"]
                                                            and u.get("t") == round(a["t"], 2))]
                filtros.append(f"[{n}:v]nullsink")
                continue
            t2, y_h = r_
            if t2 != a["t"]:                     # esperou o gancho sair
                a["dur"] = max(min(a["dur"], total - t2), 0.3)
                a["t"] = t2
                fo = max(a["dur"] - fade_out, 0.0)
                fades = (f"fade=t=in:st=0:d={min(fade_in, a['dur'] / 3):.3f}:alpha=1,"
                         f"fade=t=out:st={fo:.3f}:d={min(fade_out, a['dur'] / 3):.3f}:alpha=1")
            y_c = int(y_h * oh / H)
            filtros.append(f"[{n}:v]fps={fps},format=rgba,scale={lw}:{lh}:force_original_aspect_ratio=decrease:"
                           f"flags=lanczos{borda},format=rgba,{fades},setpts=PTS-STARTPTS+{a['t']:.3f}/TB[xo{j}]")
            filtros.append(f"{res.atual}[xo{j}]overlay=(W-w)/2:{y_c}-h/2:eof_action=pass[xov{j}]")
        else:
            chave = ""
            if modo == "colorkey":
                chave = f",colorkey={a['item'].get('cor') or '0x00FF00'}:0.30:0.10"
            elif modo == "colorkey_preto":
                chave = ",colorkey=0x000000:0.15:0.05"
            elif modo == "colorkey_duplo":
                chave = ",colorkey=0x00FF00:0.30:0.10,colorkey=0x0000FF:0.30:0.10"
            filtros.append(f"[{n}:v]fps={fps},scale={ow}:{oh}:force_original_aspect_ratio=increase:flags=bicubic,"
                           f"crop={ow}:{oh},setsar=1,format=rgba{chave},{fades},"
                           f"setpts=PTS-STARTPTS+{a['t']:.3f}/TB[xo{j}]")
            filtros.append(f"{res.atual}[xo{j}]overlay=0:0:eof_action=pass[xov{j}]")
        res.atual = f"[xov{j}]"

    res.anims, res.lugares, res.W, res.H, res.pasta = anims, lugares, W, H, pasta
    if anims:
        ass = pasta / "animacoes.ass"
        if animacoes.gerar_ass(anims, W, H, ass):
            if not (pasta / "fontes").exists():
                shutil.copytree(config.FONTES, pasta / "fontes")
            filtros.append(f"{res.atual}ass=animacoes.ass:fontsdir=fontes[xanim]")
            res.atual = "[xanim]"

    # ---------- logo (PNG da pessoa), depois que o gancho sai ----------
    lg = logo_cfg(ap)
    if lg["mostrar"] and not corte.get("sem_logo") and arquivo_logo().is_file():
        try:
            x, y, lado = geometria_logo(lg, W, H)
            if any(a["id"] == "moldura_rec" for a in anims):
                y += 80 * min(W, H) / 1080          # a linha do "REC" e do cronômetro fica no topo: a logo desce
            f = ow / W
            lado_px = max(int(lado * f) // 2 * 2, 8)
            entradas.extend(["-loop", "1", "-framerate", str(fps), "-i", str(arquivo_logo())])
            n = res.n_ent
            res.n_ent += 1
            t_in = max(float(tit_ate or 0) + 0.2, 0.0)
            filtros.append(f"[{n}:v]format=rgba,scale={lado_px}:{lado_px}:force_original_aspect_ratio=decrease:"
                           f"flags=lanczos,colorchannelmixer=aa={lg['opacidade_pct'] / 100:.2f},"
                           f"fade=t=in:st={t_in:.3f}:d=0.25:alpha=1[xlogo]")
            xs = f"{x * f:.0f}" if lg["posicao"] == "sup_esq" else f"{(x + lado) * f:.0f}-w"
            filtros.append(f"{res.atual}[xlogo]overlay={xs}:{y * f:.0f}:shortest=1[xlogov]")
            res.atual = "[xlogov]"
            res.logo = True
        except Exception as e:  # noqa: BLE001
            res.avisos.append(f"Logo ficou de fora ({str(e)[:100]}).")
    return res
