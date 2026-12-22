"""Editor do corte (1.6.0): camadas de efeito não destrutivas, desfoque à mão e de placas, vistas da GoPro.

O que a pessoa faz no editor fica no plano, dentro do corte, e o vídeo original nunca é mexido:
- `Corte.edicoes`: [{id, tipo, video, inicio, fim, ...}] com tempos do VÍDEO DE ORIGEM (como os `trechos`). O render
  converte para o tempo do vídeo final pelo corte das pausas, então o efeito acompanha a fala mesmo que o trecho
  mude um pouco. Tipos: velocidade (0,5-2x), replay, congelar, zoom (de impacto), tremor, transicao (entre trechos)
  e pronto (efeito pronto ou animação do app).
- `Corte.desfoques`: [{id, video, x, y, w, h, inicio?, fim?, motivo}] retângulos (fração do quadro de origem)
  borrados antes do enquadramento (a caixa fica presa à cena, não à tela). `Corte.placas_auto` (P14, desligado por
  padrão; padrão do app em `cfg["desfocar_placas"]`) borra também as placas achadas, menos as `placas_ignoradas`.
- `lote.json` `vistas_gopro` (vai para `cfg["vistas_gopro"]`): {estrada|interior: {video, caminho, tempo, x, y, w,
  h}}. Plano sem rosto da GoPro usa o recorte da vista parecida no lugar do "vídeo inteiro com fundo desfocado".

O renderizar.py chama este módulo em poucos ganchos; corte sem nada disso sai exatamente como antes.
Ordem no vídeo: desfoques (na origem) → enquadramento → congelar/zoom/tremor/transição/efeito pronto (antes da
legenda, que fica por cima e parada) → legenda → [depois do vídeo montado] sons prontos e velocidade/replay (a
legenda já queimada acompanha a fala acelerada ou repetida).
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import subprocess
import threading
from pathlib import Path

import numpy as np

from . import config, efeitos, midia, pausas
from .destaq import efeitos_projeto, tempo

TIPOS = ("velocidade", "replay", "congelar", "zoom", "tremor", "transicao", "pronto")
TIPOS_TEMPO = ("velocidade", "replay")          # mudam a duração: feitos depois do vídeo montado
ESTILOS_TRANSICAO = ("flash", "preto", "zoom", "desfoque", "glitch")
INTENSIDADES = ("leve", "media", "forte")
ZOOM_AMP = {"leve": 0.12, "media": 0.22, "forte": 0.35}
TREMOR_PX = {"leve": 7, "media": 14, "forte": 24}        # amplitude em px num vídeo de 1080 de largura
DUR_PADRAO = {"velocidade": 3.0, "replay": 2.0, "congelar": 1.0, "zoom": 0.8, "tremor": 0.6, "pronto": 1.5}
DUR_FAIXA = {"velocidade": (0.4, 30.0), "replay": (0.5, 6.0), "congelar": (0.3, 3.0), "zoom": (0.3, 4.0),
             "tremor": (0.2, 3.0), "pronto": (0.3, 8.0)}
DUR_ANIMACAO_MAX = 600.0   # animação do app pode durar o corte todo (moldura REC)
MAX_EDICOES = 40
PASSADAS_POR_BLOCO = 10     # projeto do Destaq Cut: velocidade, pausa acelerada e replay (ver _blocos)
MAX_AREAS_TRECHO = 160       # pedaços borrados num trecho (o grafo do FFmpeg pesa com mais); ver juntar_areas
JUNTAR_FOLGA = 0.1           # s: áreas da mesma placa com até isso de vão entre elas são "contíguas"
JUNTAR_PEDACO = 1.2          # s: tamanho alvo de um pedaço juntado (caixa = união das áreas dele)
JANELA_LIMITE = 60.0         # 1.7.3: o limite de pedaços vale por janela de 60 s (não pelo trecho inteiro); um trecho
                             # com mais que MAX_AREAS_TRECHO pedaços é borrado por máscara (ver _borrar_mascara)
SEM_LIMITE = 10 ** 9         # juntar_areas sem aumentar os pedaços (quando a máscara vai ser usada)
MASCARA_LADO = 480           # px: lado maior da máscara (vídeo cinza pequeno, ampliado no FFmpeg)
REDUZ_MIN = 12               # o borrão reduz a caixa pelo menos 12x...
REDUZ_ALVO_PX = 5.0          # ...e, 1.7.3 (crítico, CRÍTICO): o bastante para a CAIXA reduzida ter no máximo ~5 px
                             # de altura (a placa, ~3 px). Antes era sempre 12x: placa perto da câmera (400-640 px de
                             # largura em 1080p) saía com 17+ px de altura reduzida e as letras dava para ler
REDUZ_ALVO_ROSTO_PX = 11.0   # 1.7.4 (crítico visual da 1.7.3): área de ROSTO de outra pessoa (desfoque com motivo
                             # "rosto") usa uma redução mais suave: ~10-12 px de altura reduzida. Continua
                             # irreconhecível e o rosto grande deixa de virar um bloco chapado (com 5 px sobravam 2-3
                             # tons). Placa, tela do app e "outro" continuam com a forte (texto tem de sumir)
ROSTO_LARGURA_MAX = 0.93     # largura/altura (da caixa já crescida) até onde a área conta como rosto: a que a pessoa
                             # desenha quadrada ou mais alta que larga. Mais larga que isso, borrão forte (era 1,2: um
                             # número curto enchendo uma caixa quase quadrada, "127", dava para adivinhar)
ROSTO_SIGMA = 2.0            # gblur mínimo do borrão suave de rosto, pelo mesmo motivo
REDUZ_PISO = (20, 12)        # imagem reduzida nunca menor que isso (gblur num quadro minúsculo deixava a placa VERDE)
VISTAS = ("estrada", "interior")
LIMIAR_VISTA = 0.45          # correlação mínima com o quadro de referência para usar o recorte da vista
SOM_PRONTO_LUFS = -20.0      # som pronto um pouco abaixo da fala (-14 LUFS)


def _f(v, padrao=None):
    try:
        x = float(v)
        return x if math.isfinite(x) else padrao
    except (TypeError, ValueError):
        return padrao


_AVISOS: list = []     # avisos do editor neste render (vão para relatorio_render.avisos, que a revisão mostra)
_DAQUI = threading.local()      # .lista: ver avisos_a_parte


def novo_render() -> None:
    """Começo de um render (ou de uma nova tentativa dele): zera os avisos do editor."""
    _AVISOS.clear()


@contextlib.contextmanager
def avisos_a_parte():
    """Os avisos desta linha de execução vão para uma lista própria até o fim do `with`: duas prévias (ou uma prévia e um vídeo) ao
    mesmo tempo não trocam de aviso."""
    antes, _DAQUI.lista = getattr(_DAQUI, "lista", None), []
    try:
        yield _DAQUI.lista
    finally:
        _DAQUI.lista = antes


def avisos() -> list:
    return list(dict.fromkeys(_AVISOS))


def _avisar(msg: str) -> None:
    """Aviso que a pessoa precisa ver (vai para o relatório do vídeo) e também para o log."""
    lista = getattr(_DAQUI, "lista", None)
    (_AVISOS if lista is None else lista).append(msg)
    _aviso(msg)


avisar = _avisar


def _aviso(msg: str) -> None:
    try:
        from .renderizar import _aviso as av   # noqa: PLC0415
        av(msg)
    except Exception:  # noqa: BLE001
        print(msg, flush=True)


# ------------------------------------------------------------------ validação
def normalizar_edicoes(lista) -> list:
    """Edições válidas (ligadas), com os números dentro das faixas. Item estragado é ignorado (nunca derruba)."""
    out = []
    for e in (lista if isinstance(lista, list) else [])[:MAX_EDICOES]:
        if not isinstance(e, dict) or e.get("tipo") not in TIPOS or e.get("ligado") is False:
            continue
        ini = _f(e.get("inicio"))
        if ini is None or ini < 0 or not isinstance(e.get("video"), str):
            continue
        tipo = e["tipo"]
        if tipo == "congelar" and e.get("acrescenta") is True:
            continue                   # Destaq Cut: já entrou na montagem, com tempo a mais (destaq/tempo.py)
        x = {"id": str(e.get("id") or f"e{len(out) + 1}"), "tipo": tipo, "video": e["video"], "inicio": ini}
        if tipo == "transicao":
            k = e.get("trecho")
            if not isinstance(k, int) or isinstance(k, bool) or k < 1:
                continue
            x["trecho"] = k
            x["estilo"] = e.get("estilo") if e.get("estilo") in ESTILOS_TRANSICAO else "flash"
            x["fim"] = ini
            out.append(x)
            continue
        lo, hi = DUR_FAIXA[tipo]
        if tipo == "pronto" and e.get("origem") == "animacao":
            hi = DUR_ANIMACAO_MAX      # moldura REC e afins: o corte todo, se a pessoa quiser
        fim = _f(e.get("fim"), ini + DUR_PADRAO[tipo])
        dur = min(max(fim - ini, lo), hi)
        x["fim"] = round(ini + dur, 3)
        if tipo == "velocidade":
            x["velocidade"] = min(max(_f(e.get("velocidade"), 0.5), 0.5), 2.0)
            if abs(x["velocidade"] - 1.0) < 0.02:
                continue
        elif tipo == "replay":
            x["velocidade"] = min(max(_f(e.get("velocidade"), 0.7), 0.5), 1.0)
        elif tipo == "congelar":
            x["zoom_lento"] = e.get("zoom_lento") is not False      # aproxima 6% devagar na imagem parada
        elif tipo in ("zoom", "tremor"):
            x["intensidade"] = e.get("intensidade") if e.get("intensidade") in INTENSIDADES else "media"
        elif tipo == "pronto":
            if not e.get("efeito"):
                continue
            x["efeito"] = str(e["efeito"])
            x["nome"] = str(e.get("nome") or e["efeito"])
            x["origem"] = "animacao" if e.get("origem") == "animacao" else "pronto"
            if e.get("inteiro") is True:                # "o vídeo todo" (ex.: moldura REC), do 1º ao último quadro
                x["inteiro"] = True
            if _f(e.get("valor")) is not None:          # animação "R$ subindo": o valor que conta
                x["valor"] = _f(e.get("valor"))
        out.append(x)
    return out


def _edicoes_do_render(corte: dict) -> list:
    """As edições que este módulo aplica: no projeto do Destaq Cut, só os efeitos prontos (zoom, raiva, velocidade… são
    de destaq/efeitos_projeto.py e destaq/tempo.py)."""
    eds = corte.get("edicoes")
    if corte.get("_proj") is None:
        return normalizar_edicoes(eds)
    prontos = [e for e in (eds if isinstance(eds, list) else []) if isinstance(e, dict) and e.get("tipo") == "pronto"]
    out = []
    for e in prontos:              # um por vez: sem o limite de 40, que cortaria calado
        for x in normalizar_edicoes([e]):
            out.append(dict(x, trecho=e["trecho"]) if isinstance(e.get("trecho"), str) else x)
    return out


def normalizar_desfoques(lista) -> list:
    """Todos os desfoques que prestam. `trilha` (só quando há) = [[s, x, y, w, h]], o borrão que anda (destaq/base.seguir_area)."""
    out = []
    for d in lista if isinstance(lista, list) else []:       # sem limite: borrão que some calado é placa à mostra
        if not isinstance(d, dict) or d.get("ligado") is False:
            continue
        x, y, w, h = (_f(d.get(k)) for k in ("x", "y", "w", "h"))
        if None in (x, y, w, h) or w <= 0.004 or h <= 0.004:
            continue
        x, y = min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0)
        w, h = min(w, 1.0 - x), min(h, 1.0 - y)
        if w <= 0.004 or h <= 0.004:
            continue
        ini, fim = _f(d.get("inicio")), _f(d.get("fim"))
        out.append({"id": str(d.get("id") or f"d{len(out) + 1}"), "video": d.get("video") if isinstance(d.get("video"), str) else None,
                    "x": x, "y": y, "w": w, "h": h, "inicio": ini, "fim": fim if (fim is None or ini is None or fim > ini) else None,
                    "motivo": str(d.get("motivo") or "outro")})
        trilha = _trilha_do_desfoque(d.get("trilha"))
        if trilha:
            out[-1]["trilha"] = trilha
    return out


def avisar_desfoque_estragado(corte: dict) -> None:
    """Destaq Cut: borrão ligado que não dá para entender (sem lugar, número em texto) não pode sumir calado."""
    lista = [d for d in corte.get("desfoques") or [] if not isinstance(d, dict) or d.get("ligado") is not False]
    ruins = len(lista) - len(normalizar_desfoques(lista))
    if ruins:
        avisar(f"{ruins} borrão que você marcou está estragado e não entrou. Marque de novo." if ruins == 1 else
               f"{ruins} borrões que você marcou estão estragados e não entraram. Marque de novo.")
    parados = sum(bool(isinstance(d, dict) and d.get("trilha") and normalizar_desfoques([d]) and not _trilha_do_desfoque(d["trilha"]))
                  for d in lista)
    if parados:
        avisar(f"{parados} borrão que seguia o alvo perdeu o caminho e ficou parado. Mande seguir de novo." if parados == 1 else
               f"{parados} borrões que seguiam o alvo perderam o caminho e ficaram parados. Mande seguir de novo.")


def avisar_bipe_estragado(corte: dict) -> None:
    """Destaq Cut: bipe pedido que o render não consegue usar (sem hora, ou com mais de 30 s) não pode sumir calado."""
    from .renderizar import MOTIVOS_BIPAR, _itens_ocultar   # noqa: PLC0415
    ruins = 0
    for x in corte.get("ocultar") if isinstance(corte.get("ocultar"), list) else []:
        bipa = isinstance(x, dict) and (x.get("acao") == "bipar" or not x.get("acao") and x.get("motivo") in MOTIVOS_BIPAR)
        if bipa and not _itens_ocultar({"ocultar": [x]}):
            ruins += 1
    if ruins:
        avisar(f"{ruins} bipe não entrou: está sem hora certa ou passa de 30 segundos. Marque de novo, em partes." if ruins == 1 else
               f"{ruins} bipes não entraram: estão sem hora certa ou passam de 30 segundos. Marque de novo, em partes.")


def _trilha_do_desfoque(lista) -> list:
    """Os pontos que prestam, em ordem de tempo e aparados no quadro. Nenhum = caixa parada."""
    out = []
    for p in lista if isinstance(lista, (list, tuple)) else ():
        v = [_f(k) for k in p] if isinstance(p, (list, tuple)) and len(p) == 5 else [None]
        if None in v or v[3] <= 0 or v[4] <= 0:
            continue
        x0, y0, x1, y1 = (min(max(k, 0.0), 1.0) for k in (v[1], v[2], v[1] + v[3], v[2] + v[4]))
        if x1 > x0 and y1 > y0:
            out.append((v[0], x0, y0, x1 - x0, y1 - y0))
    return sorted(out)


# ------------------------------------------------------------------ tempo de origem -> tempo do vídeo final
def tempo_final(info_trechos: list, video: str, s: float):
    """Tempo do vídeo montado (antes da velocidade/replay) de um instante `s` do vídeo de origem. Instante numa pausa
    tirada vai para o começo do pedaço seguinte. Fora do corte: None."""
    for x in info_trechos:
        if x.get("video") != video or x.get("cold"):
            continue
        a = float(x["orig_a"])
        ints = [(p + a, q + a) for p, q in x.get("ints") or []]
        if not ints or not (ints[0][0] - 0.06 <= s <= ints[-1][1] + 0.06):
            continue
        r = pausas.mapear(min(max(s, ints[0][0]), ints[-1][1] - 1e-3), ints)
        if r is None:
            acc = 0.0
            for p, q in ints:
                if s < p:
                    r = acc
                    break
                acc += q - p
            else:
                r = acc - 1e-3
        return float(x["offset"]) + r
    return None


def _janela(info_trechos: list, e: dict, total: float):
    """(t0, t1) no vídeo montado de uma edição com início e fim, ou None se caiu fora do corte. No projeto do Destaq Cut,
    respeita o `trecho` do item e dá None se o pedaço todo foi cortado (tempo na grade de quadros)."""
    proj = info_trechos[0].get("proj") if info_trechos else None
    if proj:
        return efeitos_projeto.janela(proj, e)
    t0 = tempo_final(info_trechos, e["video"], float(e["inicio"]))
    if t0 is None:
        return None
    t1 = tempo_final(info_trechos, e["video"], float(e["fim"]))
    dur = float(e["fim"]) - float(e["inicio"])
    if t1 is None or t1 <= t0 + 0.05 or t1 - t0 > dur + 0.6:
        t1 = t0 + dur              # atravessou uma emenda/pausa: mantém a duração pedida
    t0, t1 = max(0.0, t0), min(total, t1)
    return (round(t0, 3), round(t1, 3)) if t1 - t0 >= 0.05 else None


def _inicio_do_trecho(info_trechos: list, k: int):
    for x in info_trechos:
        if x.get("oi") == k and not x.get("cont") and not x.get("cold"):
            return float(x["offset"])
    return None


def transicao_do_usuario(corte: dict, trecho: dict) -> bool:
    """A pessoa escolheu a transição deste trecho (a automática, chicote/J-cut, não entra junto)."""
    k = trecho.get("_oi")
    if not isinstance(k, int) or trecho.get("_cont") or trecho.get("_cold"):
        return False
    return any(e["tipo"] == "transicao" and e.get("trecho") == k for e in normalizar_edicoes(corte.get("edicoes")))


# ------------------------------------------------------------------ efeitos prontos e animações (outros módulos)
def _lista_json_prontos() -> list:
    try:
        d = json.loads((config.BASE / "efeitos_prontos" / "lista.json").read_text(encoding="utf-8"))
        return [x for x in d.get("itens", []) if isinstance(x, dict) and x.get("id")]
    except (OSError, ValueError, AttributeError):
        return []


def _pastas_prontos() -> list:
    return [config.DADOS / "efeitos_prontos", config.DADOS / "efeitos", config.BASE / "efeitos_prontos" / "baixados"]


def _local_pronto(ident: str):
    """Caminho do arquivo baixado de um efeito pronto: pergunta ao módulo efeitos_prontos (de outra entrega) e,
    sem ele, procura nas pastas de download conhecidas (<id>.<ext>)."""
    try:
        from . import efeitos_prontos as ep   # noqa: PLC0415
        for nome in ("caminho_local", "arquivo_local", "caminho"):
            fn = getattr(ep, nome, None)
            if callable(fn):
                try:
                    c = fn(ident)
                except Exception:  # noqa: BLE001
                    c = None
                if c and Path(str(c)).is_file():
                    return str(c)
    except ImportError:
        pass
    for pasta in _pastas_prontos():
        if pasta.is_dir():
            for arq in pasta.glob(f"{ident}.*"):
                if arq.suffix.lower() in (".mp4", ".mov", ".webm", ".mp3", ".wav", ".ogg", ".png", ".m4a"):
                    return str(arq)
    return None


def listar_prontos() -> list:
    """[{id, nome, tipo: som|overlay|transicao|elemento|animacao, modo, duracao, baixado, origem}] para o editor."""
    itens, vistos = [], set()
    try:
        from . import efeitos_prontos as ep   # noqa: PLC0415
        fn = getattr(ep, "listar", None)
        base = fn() if callable(fn) else None
    except Exception:  # noqa: BLE001  (módulo ausente ou com problema: usa a lista do repositório)
        base = None
    if not isinstance(base, list):
        base = _lista_json_prontos()
    for x in base:
        if not isinstance(x, dict) or not x.get("id") or x["id"] in vistos:
            continue
        if x.get("status") in ("recusado", "rejeitado"):
            continue
        vistos.add(x["id"])
        local = x.get("caminho") if x.get("caminho") and Path(str(x["caminho"])).is_file() else _local_pronto(x["id"])
        aplicar = x.get("aplicar") if isinstance(x.get("aplicar"), dict) else {}
        itens.append({"id": x["id"], "nome": x.get("nome") or x["id"], "tipo": x.get("tipo") or "overlay",
                      "modo": x.get("modo") or aplicar.get("modo") or ("som" if x.get("tipo") == "som" else "screen"),
                      "duracao": _f(x.get("duracao_s") or x.get("duracao"), None), "baixado": bool(local),
                      "etiquetas": list(x.get("etiquetas") or [])[:6], "origem": "pronto"})
    try:
        from . import animacoes   # noqa: PLC0415
        fn = getattr(animacoes, "listar", None)
        for a in (fn() if callable(fn) else []) or []:
            if isinstance(a, dict) and a.get("id"):
                itens.append({"id": a["id"], "nome": a.get("nome") or a["id"], "tipo": "animacao", "modo": "alfa",
                              "duracao": _f(a.get("duracao"), 1.5), "baixado": True, "etiquetas": [],
                              "origem": "animacao"})
    except Exception:  # noqa: BLE001
        pass
    return itens


def _info_pronto(e: dict, pasta: Path, ow: int, oh: int, dur: float, fps: int = 30):
    """{caminho, tipo: som|video|imagem|alfa, modo} do efeito escolhido, conferido no ffprobe; None se não der."""
    if e.get("origem") == "animacao":
        try:
            from . import animacoes   # noqa: PLC0415
            fn = getattr(animacoes, "gerar", None) or getattr(animacoes, "renderizar", None)
            if not callable(fn):
                return None
            destino = pasta / f"anim_{e['id']}.mov"
            extra = {"valor": e["valor"]} if e.get("valor") is not None else {}
            extra.update(e.get("_params_anim") or {})      # lugar livre / texto do REC (extras_corte)
            try:
                c = fn(e["efeito"], destino, largura=ow, altura=oh, duracao=dur, fps=fps, **extra)
            except TypeError:
                c = fn(e["efeito"], destino)
            if not c:
                _avisar(f"A animação “{e.get('nome')}” ficou de fora"
                        + (": “R$ subindo” precisa do valor (Editar › Efeitos › Ajuste fino)." if e.get("efeito") ==
                           "contador_rs" else "."))
                return None
            c = str(c or destino)
            return {"caminho": c, "tipo": "alfa", "modo": "alfa"} if Path(c).is_file() else None
        except Exception as ex:  # noqa: BLE001
            _avisar(f"A animação “{e.get('nome')}” ficou de fora ({ex}).")
            return None
    caminho = _local_pronto(e["efeito"])
    if not caminho:
        _avisar(f"O efeito pronto “{e.get('nome')}” ficou de fora: o arquivo não está baixado neste PC.")
        return None
    meta = _meta_pronto(e["efeito"])
    modo = meta.get("modo") or "screen"
    ext = Path(caminho).suffix.lower()
    if ext in EXT_SOM or meta.get("tipo") == "som" or modo == "som":
        return {"caminho": caminho, "tipo": "som", "modo": "som"}
    if ext in EXT_IMAGEM:
        return {"caminho": caminho, "tipo": "imagem", "modo": modo if modo != "screen" or meta.get("modo") else "alfa",
                "fundo": meta.get("fundo")}
    try:
        inf = midia.info(caminho)
        if inf.duracao <= 0.05:
            raise ValueError("sem duração")
    except Exception as ex:  # noqa: BLE001
        _avisar(f"O efeito pronto “{e.get('nome')}” ficou de fora: o FFmpeg não abriu o arquivo ({ex}).")
        return None
    return {"caminho": caminho, "tipo": "video", "modo": modo, "fundo": meta.get("fundo")}


EXT_SOM = (".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac", ".opus")
EXT_IMAGEM = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def _meta_pronto(eid: str) -> dict:
    """{modo, fundo, tipo} do efeito: o que a biblioteca (efeitos_prontos) detectou, inclusive nos packs importados
    (alfa, colorkey, sobrepor_inteiro…); sem ela, a lista do repositório."""
    try:
        from . import efeitos_prontos as ep   # noqa: PLC0415
        i = ep.um(eid) if callable(getattr(ep, "um", None)) else None
        if isinstance(i, dict):
            tipo = {"sons": "som"}.get(i.get("categoria"), i.get("categoria"))
            return {"modo": i.get("modo"), "fundo": i.get("fundo"), "tipo": tipo}
    except Exception:  # noqa: BLE001
        pass
    x = next((x for x in _lista_json_prontos() if x.get("id") == eid), {})
    ap = x.get("aplicar") if isinstance(x.get("aplicar"), dict) else {}
    return {"modo": ap.get("modo"), "fundo": x.get("fundo"), "tipo": x.get("tipo")}


# ------------------------------------------------------------------ desfoques e vistas (por trecho)
def placas_ligadas(corte: dict, cfg: dict) -> bool:
    v = corte.get("placas_auto")
    return bool(v) if isinstance(v, bool) else bool(cfg.get("desfocar_placas", False))


def _ignorada(p: dict, ignoradas) -> bool:
    from .placas import _iou   # noqa: PLC0415
    for g in ignoradas if isinstance(ignoradas, list) else []:
        try:
            if g.get("video") not in (None, p.get("video")):
                continue
            if g.get("inicio") is not None and g.get("fim") is not None and (       # destaq: "não é placa" tem hora
                    p["fim"] < float(g["inicio"]) - 0.1 or p["inicio"] > float(g["fim"]) + 0.1):
                continue
            a = (p["x"], p["y"], p["w"], p["h"])
            b = (float(g["x"]), float(g["y"]), float(g["w"]), float(g["h"]))
            if _iou(a, b) >= 0.3 and (g.get("t") is None or (p["inicio"] - 2 <= float(g["t"]) <= p["fim"] + 2)):
                return True
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return False


def _sobrepoe(a: dict, b: dict, folga: float = 0.02) -> bool:
    """As caixas (frações do quadro) se tocam, com uma folga pequena."""
    return (a["x"] - folga < b["x"] + b["w"] and b["x"] - folga < a["x"] + a["w"]
            and a["y"] - folga < b["y"] + b["h"] and b["y"] - folga < a["y"] + a["h"])


def _uniao(p: dict, ar: dict) -> None:
    x0, y0 = min(p["x"], ar["x"]), min(p["y"], ar["y"])
    x1, y1 = max(p["x"] + p["w"], ar["x"] + ar["w"]), max(p["y"] + p["h"], ar["y"] + ar["h"])
    p.update(x=x0, y=y0, w=x1 - x0, h=y1 - y0, t0=min(p["t0"], ar["t0"]), t1=max(p["t1"], ar["t1"]))
    p["n"] = p.get("n", 1) + ar.get("n", 1)
    p["placa"] = bool(p.get("placa") or ar.get("placa"))
    # 1.7.4: o pedaço só fica com o borrão suave de rosto se TUDO nele é rosto (placa ou tela junto = o forte)
    p["rosto"] = bool(p.get("rosto") and ar.get("rosto")) and not p["placa"]
    p["trilhas"] = sorted(set(p.get("trilhas") or []) | set(ar.get("trilhas") or []))


def _juntar(areas: list, pedaco: float, folga: float, modo: str) -> list:
    """Uma passada: dentro de cada grupo, as áreas seguidas no tempo (vão ≤ folga) viram pedaços de até `pedaco` s
    com a caixa que cobre todas. Grupos (`modo`): "trilha" = a mesma placa (áreas sem trilha: as caixas que se
    tocam); "toque" = as caixas que se tocam; "tudo" = qualquer área. Nada é descartado: toda área entra num pedaço
    cujo tempo e caixa a contêm."""
    grupos: dict = {}
    for ar in sorted(areas, key=lambda a: (a["t0"], a["t1"])):
        tr = ar.get("trilhas") or []
        chave = ("t", tuple(tr)) if modo == "trilha" and tr else (("s",) if modo != "tudo" else ("*",))
        grupos.setdefault(chave, []).append(ar)
    out = []
    for chave, lista in grupos.items():
        abertos: list = []
        for ar in lista:
            alvo = None
            for p in abertos:
                if ar["t0"] > p["t1"] + folga:
                    continue
                if max(p["t1"], ar["t1"]) - min(p["t0"], ar["t0"]) > pedaco:
                    continue
                if chave[0] == "s" and not _sobrepoe(p, ar):
                    continue
                alvo = p
                break
            if alvo is None:
                alvo = dict(ar)
                alvo.setdefault("n", 1)
                abertos.append(alvo)
                out.append(alvo)
            else:
                _uniao(alvo, ar)
            # pedaço que já ficou para trás no tempo não recebe mais ninguém (a lista está em ordem de t0)
            abertos = [p for p in abertos if p["t1"] + folga >= ar["t0"]]
    out.sort(key=lambda a: (a["t0"], a["t1"]))
    return out


def _normalizar_tempo(a: dict):
    """Área com tempo -> cópia com t0/t1 float e t0 <= t1 (1.7.3: t1 < t0 era aceito calado e a área sumia do
    filtro). Tempo inválido (não número): None, com aviso."""
    b = dict(a)
    t0 = _f(a.get("t0"))
    t1 = _f(a.get("t1"), t0) if a.get("t1") is not None else t0
    if t0 is None or t1 is None:
        _aviso(f"Desfoque: área com tempo inválido ignorada ({a.get('t0')!r}, {a.get('t1')!r}).")
        return None
    if t1 < t0:
        _aviso(f"Desfoque: área com fim antes do início ({t0:.2f} > {t1:.2f}); tempos trocados.")
        t0, t1 = t1, t0
    b["t0"], b["t1"] = t0, t1
    return b


def _escalar(juntas: list, limite: int) -> tuple:
    """Pedaços maiores até caber em `limite` (borra a mais, nunca a menos). (pedaços, forçou)."""
    pedaco, folga, forcou = JUNTAR_PEDACO, JUNTAR_FOLGA, False
    passos = [("trilha", 2), ("trilha", 4), ("trilha", 8), ("trilha", 16), ("trilha", 64), ("toque", 64),
              ("tudo", 64), ("tudo", 1e9)]
    for modo, mult in passos:
        if len(juntas) <= limite:
            break
        forcou = True
        # pedaços mais longos e vão maior entre áreas também borrado (borra a mais, nunca a menos)
        juntas = _juntar(juntas, pedaco * mult, min(folga * mult, 1e9 if mult >= 1e9 else 2.0), modo)
    return juntas, forcou


def juntar_areas(areas: list, limite: int = MAX_AREAS_TRECHO, janela: float = JANELA_LIMITE) -> tuple:
    """1.7.2 (V1, crítico): placa que se mexe é seguida em pedaços curtos (~0,17 s, um por par de detecções): 80 s
    de placa davam ~720 áreas e o filtro borrava só as 160 primeiras (a placa voltava NÍTIDA no resto). Agora as
    áreas seguidas da mesma placa viram pedaços de ~1,2 s com a caixa que cobre todas (a placa nunca sai dela) e,
    se ainda passar do limite, pedaços maiores (caixas maiores), até caber. NUNCA descarta área.
    1.7.3 (crítico, MÉDIA): o limite vale por JANELA de `janela` s, não pelo trecho: numa Edição completa com 5-10
    min de estrada os pedaços chegavam a 42% da tela (modo "tudo" forçado). Cada janela só aumenta os pedaços se
    ELA passar do limite; o filtro_borrar divide o trecho em partes de `janela` s quando o total passa do limite.
    Devolve (áreas para o filtro, precisou_aumentar: bool). Áreas sem tempo (o trecho todo) ficam como estão."""
    fixas = [dict(a) for a in areas if a.get("t0") is None]
    tempo = []
    for a in areas:
        if a.get("t0") is None:
            continue
        b = _normalizar_tempo(a)
        if b is None:
            continue
        if "trilhas" not in b:
            b["trilhas"] = [a["trilha"]] if a.get("trilha") is not None else []
        b.pop("trilha", None)
        tempo.append(b)
    if not tempo:
        return fixas, False
    juntas = _juntar(tempo, JUNTAR_PEDACO, JUNTAR_FOLGA, "trilha")
    cabe = max(limite - len(fixas), 1)
    if len(juntas) + len(fixas) <= limite:
        return fixas + juntas, False
    grupos: dict = {}
    for p in juntas:          # janela de cada pedaço = a do começo dele (um pedaço tem no máximo ~1,2 s aqui)
        grupos.setdefault(int(max(p["t0"], 0.0) // max(janela, 1.0)), []).append(p)
    out, forcou = [], False
    for k in sorted(grupos):
        g, f = _escalar(grupos[k], cabe)
        forcou = forcou or f
        if len(g) > cabe:    # só com > limite desfoques fixos, o que a interface não deixa
            _aviso(f"Desfoque: {len(g) + len(fixas)} pedaços numa janela de {janela:.0f} s (acima de {limite}); "
                   "render mais lento.")
        out.extend(g)
    out.sort(key=lambda a: (a["t0"], a["t1"]))
    return fixas + out, forcou


def _por_janela(areas: list, janela: float) -> dict:
    """{índice da janela: [áreas que tocam a janela]} (uma área que passa da divisa conta nas duas)."""
    out: dict = {}
    for a in areas:
        if a.get("t0") is None:
            continue
        k0 = int(max(float(a["t0"]), 0.0) // janela)
        k1 = int(max(float(a["t1"]), 0.0) // janela)
        for k in range(k0, k1 + 1):
            out.setdefault(k, []).append(a)
    return out


def areas_borrar(corte: dict, cfg: dict, vid: str, src: str, inf, a: float, b: float) -> list:
    """Retângulos a borrar no trecho [a, b] do vídeo `vid`: [{x, y, w, h, t0, t1}] (fração do quadro; tempos
    relativos ao começo do trecho, None = o trecho todo)."""
    out = []
    for k, d in enumerate(normalizar_desfoques(corte.get("desfoques"))):
        if d["video"] not in (None, vid):
            continue
        ini, fim = d["inicio"], d["fim"]
        if d.get("trilha"):              # destaq: o borrão que anda. "gravada" = já em pedaços (ver extras_trecho)
            from .destaq import base   # noqa: PLC0415
            for x, y, cx in base.caixas_do_desfoque(d, a, b):
                out.append({**dict(zip("xywh", cx)), "t0": x - a, "t1": y - a, "gravada": True, "trilhas": [-1 - k]})
                if d.get("motivo") == "rosto":
                    out[-1]["rosto"] = True
            continue
        if ini is not None and fim is not None and (fim <= a or ini >= b):
            continue
        t0 = max(ini - a, 0.0) if ini is not None and ini > a else None
        t1 = min(fim - a, b - a) if fim is not None and fim < b else None
        if t0 is not None and t1 is None:
            t1 = b - a
        if t1 is not None and t0 is None:
            t0 = 0.0
        ar = {"x": d["x"], "y": d["y"], "w": d["w"], "h": d["h"], "t0": t0, "t1": t1}
        if d.get("motivo") == "rosto":
            ar["rosto"] = True     # 1.7.4: borrão de rosto, mais suave (ver REDUZ_ALVO_ROSTO_PX)
        out.append(ar)
    if placas_ligadas(corte, cfg):
        gravadas = _placas_da_base(corte, vid, src, a, b)
        if gravadas is not None:         # destaq: as mesmas caixas da base leve; None = a base não cobre, procura agora
            return out + gravadas
        try:
            from . import placas   # noqa: PLC0415
            # 1.6.1 (crítico): procura numa janela MAIOR que o trecho. Trecho dividido (outro plano do mesmo trecho,
            # a versão curta em pé) começava a busca no meio da placa: as detecções de antes do corte ficavam de
            # fora (mínimo de 2 seguidas) e a placa aparecia legível ~0,4 s. Com a folga, a placa que já estava na
            # tela é vista dos dois lados e borrada desde o 1º quadro do trecho.
            folga = placas.ANTES_DEPOIS + 1.5
            fim_v = float(getattr(inf, "duracao", 0) or 0) or (b + folga)
            ja, jb = max(0.0, a - folga), min(fim_v, b + folga)
            # 1.7.3: o começo do trecho é lido com mais cuidado e a placa confirmada é seguida pela aparência para
            # trás até onde ela já existia (antes ficava nítida ~3 s quando o detector demorava a confirmar)
            for p in placas.placas_do_trecho(src, round(ja, 2), round(jb, 2), inf=inf, cortes=(round(a, 2),)):
                if p["fim"] <= a or p["inicio"] >= b:
                    continue
                p = dict(p, video=vid)
                if _ignorada(p, corte.get("placas_ignoradas")):
                    continue
                out.append({"x": p["x"], "y": p["y"], "w": p["w"], "h": p["h"],
                            "t0": max(p["inicio"] - a, 0.0), "t1": min(p["fim"] - a, b - a), "placa": True,
                            "trilha": p.get("trilha")})
        except Exception as ex:  # noqa: BLE001  (detector é extra: sem ele, o vídeo sai sem o desfoque automático)
            _avisar(f"As placas não foram procuradas num trecho ({ex}); confira a prévia.")
    return out


def _placas_da_base(corte: dict, vid: str, src: str, a: float, b: float):
    """Destaq Cut: áreas das placas gravadas em corte["base"] (ver destaq/base.py), ou None para procurar agora."""
    if not corte.get("base"):
        return None
    try:
        from .destaq import base   # noqa: PLC0415
        return base.areas_gravadas(corte, vid, src, a, b)
    except Exception as ex:  # noqa: BLE001  (na dúvida, procura: placa nunca fica sem borrar por causa da base)
        _aviso(f"Placas gravadas não usadas num trecho ({ex}); procurando de novo.")
        return None


MARGEM_ALFA = 2      # px da imagem média: a ampliação bicúbica lê 2 vizinhos de cada lado


def _rampas_alfa(ini: int, fim: int, tam: int, med: int, eixo: str, tot: str) -> list:
    """Rampas do alfa num eixo, na imagem média (`med` px para `tam` px da caixa com folga). `ini`/`fim`: 1º e último
    pixel da caixa (sem folga) dentro do recorte. Devolve [(variável, distância)] para a = variável/distância: 0 na
    borda externa da folga e 1 a partir de MARGEM_ALFA px antes da caixa (no pixel médio que ainda influencia o 1º
    pixel da caixa na ampliação). Lado sem folga (borda do quadro) ou folga curta demais: sem rampa."""
    s = med / tam
    out = []
    # ampliação: o pixel p da caixa lê a posição (p + 0,5) * s - 0,5 da imagem média e os vizinhos piso-1 a piso+2
    u0 = int((ini + 0.5) * s - 0.5 + 1e-9) - MARGEM_ALFA          # pixel médio que tem de ser 1 (lado de cima/esq.)
    if u0 >= 1:
        out.append((eixo, u0))
    u1 = int((fim + 0.5) * s - 0.5 + 1e-9) + 1 + MARGEM_ALFA      # idem, lado de baixo/dir.
    d = (med - 1) - u1
    if d >= 1:
        out.append((f"({tot}-1-{eixo})", d))
    return out


def contar_placas(areas: list) -> int:
    """Quantas placas há nas áreas: uma por trilha (a placa seguida em vários pedaços conta uma vez); área de placa
    sem trilha conta uma cada."""
    trs, soltas = set(), 0
    for ar in areas or []:
        if not ar.get("placa"):
            continue
        tr = ar.get("trilhas") if ar.get("trilhas") is not None else (
            [ar["trilha"]] if ar.get("trilha") is not None else [])
        if tr:
            trs.update(tr)
        else:
            soltas += 1
    return len(trs) + soltas


def filtro_borrar(t: dict, i) -> str:
    """Trecho de filtro (começa com vírgula) que borra as áreas do trecho, inserido logo depois do setpts da fonte
    no _grafo. Vazio quando não há área."""
    areas = t.get("borrar") or []
    if not areas:
        return ""
    # 1.7.2 (V1): antes era areas[:MAX_AREAS_TRECHO] e o que passava disso ficava NÍTIDO. Agora junta (nunca corta);
    # quem chama sem ter juntado antes (narração, quadro parado) também passa por aqui
    # 1.7.3 (crítico, F2): com a pasta de trabalho (máscara, sem limite de pedaços) os pedaços NÃO aumentam: 490
    # placas em 60 s viravam 29 pedaços enormes antes de chegar à máscara
    mascara = bool(t.get("pasta_borrar"))
    if len(areas) > MAX_AREAS_TRECHO or any(a.get("trilha") is not None for a in areas):
        areas, _ = juntar_areas(areas, limite=SEM_LIMITE if mascara else MAX_AREAS_TRECHO)
    else:
        areas = [a if a.get("t0") is None else _normalizar_tempo(a) for a in areas]
        areas = [a for a in areas if a is not None]
    inf = t["inf"]
    r = f"bz{i}"
    if len(areas) <= MAX_AREAS_TRECHO:
        return _cadeia_borrar(areas, inf, r)
    if mascara:        # 1.7.3: muitos pedaços: máscara (o FFmpeg roda da pasta de trabalho)
        try:
            # 1.7.3 (F7): a máscara no fps de SAÍDA do grafo (o fps= antes deste filtro), no máximo 120: o fps do
            # arquivo (GoPro 240, celular com fps variável que o ffprobe lê como 1000) gravava máscaras enormes
            fps = _f(t.get("fps_saida")) or _f(getattr(inf, "fps", None)) or 30.0
            return _borrar_mascara(areas, inf, r, t["pasta_borrar"], min(max(fps, 1.0), 120.0))
        except Exception as ex:  # noqa: BLE001  (sem a máscara: a fila de overlays, com pedaços maiores)
            _aviso(f"Desfoque: a máscara das placas não foi gravada ({ex}); usando pedaços maiores.")
    # sem pasta de trabalho (narração, quadro parado): o limite volta a valer pelo trecho inteiro (pedaços maiores)
    areas, _ = juntar_areas(areas, janela=1e12)
    return _cadeia_borrar(areas, inf, r)


def _borrar_mascara(areas: list, inf, r: str, pasta: str, fps: float) -> str:
    """1.7.3 (crítico, MÉDIA): trecho com mais pedaços que MAX_AREAS_TRECHO (Edição completa com minutos de estrada,
    centenas de placas). Uma fila de overlays por pedaço não escala: o FFmpeg procura o próximo filtro a rodar
    entre TODOS os filtros do grafo (~11 por pedaço), então o tempo cresce com o quadrado (medido em 640x360: 160
    pedaços em 60 s = 14 s; 1280 pedaços em 600 s passou de 10 min e 2,2 GB, mesmo dividindo o grafo em partes).
    Aqui o grafo tem tamanho fixo: a região das placas é borrada inteira uma vez (reduz, gblur, amplia) e entra por
    cima com uma MÁSCARA (vídeo cinza pequeno gravado na pasta de trabalho, lido com movie=) que vale 255 nas caixas
    ativas em cada quadro e tem a borda macia do lado de fora. Cada caixa fica do tamanho dela (nada de juntar
    placas diferentes num pedaço enorme).
    1.7.3 (crítico, CRÍTICO): a redução era sempre 12x a região e a placa perto da câmera continuava legível. Agora
    as caixas são separadas em FAIXAS de tamanho (fator 12, 24, 48, 96... ver _fator_reducao): cada faixa tem o seu
    borrão e a sua máscara (normalmente 1 a 3 faixas; o grafo continua de tamanho fixo)."""
    W, H = inf.largura - inf.largura % 2, inf.altura - inf.altura % 2
    fixas = [a for a in areas if a.get("t0") is None]
    tempo = sorted((a for a in areas if a.get("t0") is not None), key=lambda a: float(a["t0"]))
    faixas: dict = {}
    suaves = set()               # faixas com rosto: o gblur mínimo do rosto (ROSTO_SIGMA)
    for ar in fixas + tempo:
        w = min(max(int(ar["w"] * W) // 2 * 2, 8), W)
        h = min(max(int(ar["h"] * H) // 2 * 2, 8), H)
        x = min(max(int(ar["x"] * W) // 2 * 2, 0), W - w)
        y = min(max(int(ar["y"] * H) // 2 * 2, 0), H - h)
        # 1.7.4 (crítico): a faixa é escolhida com a altura JÁ crescida, como na fila de overlays (_cadeia_borrar).
        # Antes usava a altura de antes de crescer e a máscara saía ~25% mais fraca que a fila
        x, y, w, h = _crescer_caixa(x, y, w, h, W, H)
        rosto = _so_rosto(ar, w, h)
        k = max(0, int(math.ceil(math.log2(_fator_reducao(h, not rosto) / REDUZ_MIN) - 1e-9)))
        if rosto:
            suaves.add(k)
        F = max(int(min(w, h) * 0.35), 6) // 2 * 2
        faixas.setdefault(k, []).append((x, y, w, h, F, ar.get("t0"), ar.get("t1")))
    fps = min(float(fps or 30.0), 120.0)
    ks = sorted(faixas)
    n = len(ks)
    txt = f",split={n + 1}[{r}m]" + "".join(f"[{r}b{k}]" for k in ks)
    ant = f"{r}m"
    for i, k in enumerate(ks):
        nome, (cx0, cy0, cw, ch) = _gravar_mascara(faixas[k], W, H, fps, f"{r}f{k}", pasta)
        pw, ph, sigma = _reducao(cw, ch, 0, REDUZ_MIN * 2 ** k, forte=k not in suaves)
        gb = f"gblur=sigma={sigma}," if pw >= REDUZ_PISO[0] and ph >= REDUZ_PISO[1] else ""
        txt += (f";[{r}b{k}]crop={cw}:{ch}:{cx0}:{cy0},scale={pw}:{ph}:flags=area,{gb}"
                f"scale={cw}:{ch}:flags=bicubic[{r}z{k}];"
                f"movie={nome},setpts=PTS-STARTPTS,format=gray,scale={cw}:{ch}:flags=bilinear[{r}k{k}];"
                f"[{r}z{k}][{r}k{k}]alphamerge[{r}a{k}];"
                f"[{ant}][{r}a{k}]overlay={cx0}:{cy0}:eof_action=pass")
        if i < n - 1:
            ant = f"{r}o{k}"
            txt += f"[{ant}]"
    return txt


def _gravar_mascara(caixas: list, W: int, H: int, fps: float, r: str, pasta: str) -> tuple:
    """Grava a máscara (ffv1 cinza) das `caixas` [(x, y, w, h, F, t0, t1)] em px. (nome do arquivo, região)."""
    sp = subprocess
    # região que contém todas as caixas com a folga (o borrão só é calculado nela)
    cx0 = max(min(c[0] - c[4] for c in caixas), 0) // 2 * 2
    cy0 = max(min(c[1] - c[4] for c in caixas), 0) // 2 * 2
    cw = (min(max(c[0] + c[2] + c[4] for c in caixas), W) - cx0) // 2 * 2
    ch = (min(max(c[1] + c[3] + c[4] for c in caixas), H) - cy0) // 2 * 2
    esc = min(1.0, MASCARA_LADO / max(cw, ch))
    mw, mh = max(int(cw * esc) // 2 * 2, 2), max(int(ch * esc) // 2 * 2, 2)
    sx, sy = mw / cw, mh / ch
    try:
        import cv2   # noqa: PLC0415
    except ImportError:
        cv2 = None

    def desenhar(ativas) -> bytes:
        duro = np.zeros((mh, mw), np.uint8)
        macio = np.zeros((mh, mw), np.uint8)
        for x, y, w, h, F, _, _ in ativas:
            # 1 px da máscara a mais para cada lado: a ampliação bilinear não deixa o alfa cair dentro da caixa
            a0, b0 = max(int(math.floor((x - cx0) * sx)) - 1, 0), max(int(math.floor((y - cy0) * sy)) - 1, 0)
            a1, b1 = min(int(math.ceil((x + w - cx0) * sx)) + 1, mw), min(int(math.ceil((y + h - cy0) * sy)) + 1, mh)
            duro[b0:b1, a0:a1] = 255
            # 1.7.3: meia folga aqui e o desfoque (largura = a folga) faz a rampa terminar DENTRO da folga (antes ela
            # passava da região e era cortada: uma beirada reta, visível com o borrão forte)
            fm = max(int(round(F * min(sx, sy) / 2)), 1)
            macio[max(b0 - fm, 0):b1 + fm, max(a0 - fm, 0):a1 + fm] = 255
        if cv2 is not None and macio.any():
            fm = max(int(round(min(c[4] for c in ativas) * min(sx, sy) / 2)), 1)
            macio = cv2.blur(macio, (2 * fm + 1, 2 * fm + 1))
            return np.maximum(duro, macio).tobytes()
        return duro.tobytes()

    fim = max([float(c[6]) for c in caixas if c[6] is not None] or [0.0]) + 0.1
    n_q = max(int(math.ceil(fim * fps)), 1)
    chave = hashlib.sha1(repr((W, H, fps, [c for c in caixas])).encode()).hexdigest()[:12]
    nome = f"borrar_{r}_{chave}.mkv"
    destino = Path(pasta) / nome
    if not destino.exists():
        temp = destino.with_name(destino.stem + ".parcial.mkv")
        proc = sp.Popen([midia.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{mw}x{mh}",
                         "-r", f"{fps:g}", "-i", "-", "-c:v", "ffv1", "-pix_fmt", "gray", str(temp)],
                        stdin=sp.PIPE, stderr=sp.PIPE, creationflags=getattr(sp, "CREATE_NO_WINDOW", 0))
        fixas_c = [c for c in caixas if c[5] is None]
        tempo_c = [c for c in caixas if c[5] is not None]
        j, abertas, ultima, quadro = 0, [], None, b""
        try:
            for k in range(n_q):
                q0, q1 = k / fps, (k + 1) / fps
                # vale para o quadro k toda caixa ativa em algum instante de [q0, q1): o quadro do vídeo que usa
                # esta máscara (a mais recente) nunca fica sem a caixa que começou entre duas máscaras
                while j < len(tempo_c) and float(tempo_c[j][5]) < q1:
                    abertas.append(tempo_c[j])
                    j += 1
                abertas = [c for c in abertas if float(c[6]) >= q0]
                ativas = fixas_c + abertas
                chave_q = tuple(id(c) for c in ativas)
                if chave_q != ultima:
                    quadro = desenhar(ativas) if ativas else bytes(mw * mh)
                    ultima = chave_q
                proc.stdin.write(quadro)
            proc.stdin.close()
            err = proc.stderr.read()
            if proc.wait(timeout=600) != 0:
                raise RuntimeError(err.decode("utf-8", "replace")[-300:])
        except Exception:
            proc.kill()
            temp.unlink(missing_ok=True)
            raise
        os.replace(temp, destino)
    return nome, (cx0, cy0, cw, ch)


def _so_rosto(ar: dict, w: float, h: float) -> bool:
    """1.7.4: área que é só rosto de outra pessoa (borrão suave). Placa junto (ou sem marca) = borrão forte.
    `w` e `h` em PIXELS (as frações enganam num quadro 16:9). Só vale para caixa com formato de rosto: o borrão suave
    mira ~11 px de ALTURA, então numa caixa larga (duas pessoas, o para-brisa) sobrava resolução na horizontal e uma
    placa dentro dela ficava legível (crítico visual). Rosto é mais alto que largo: caixa mais larga que alta usa o forte."""
    return bool(ar.get("rosto")) and not ar.get("placa") and w <= ROSTO_LARGURA_MAX * h


def _fator_reducao(h_caixa: float, forte: bool = True) -> float:
    """Quantas vezes o borrão reduz uma caixa de `h_caixa` px de altura (sem a folga macia): pelo menos REDUZ_MIN e
    o bastante para ela ficar com REDUZ_ALVO_PX px. Placa de 640 px em 1080p (caixa ~350 px): ~70x.
    1.7.4: `forte=False` (rosto) mira REDUZ_ALVO_ROSTO_PX (~11 px): borrão mais natural."""
    return max(float(REDUZ_MIN), float(h_caixa) / (REDUZ_ALVO_PX if forte else REDUZ_ALVO_ROSTO_PX))


def _reducao(w2: int, h2: int, h_caixa: float, fator: float | None = None, forte: bool = True) -> tuple:
    """(largura, altura, sigma) da imagem reduzida de um recorte w2 x h2 (caixa com folga). Tamanho sempre PAR
    (yuv420p) e nunca menor que REDUZ_PISO (sem passar do próprio recorte): aí o borrão compensa (sigma 2,5)."""
    f = fator or _fator_reducao(h_caixa, forte)
    pw, ph = max(int(w2 / f) // 2 * 2, 2), max(int(h2 / f) // 2 * 2, 2)
    sigma = 1.2
    if pw < REDUZ_PISO[0] or ph < REDUZ_PISO[1]:
        pw = max(pw, min(w2, REDUZ_PISO[0]) // 2 * 2, 2)
        ph = max(ph, min(h2, REDUZ_PISO[1]) // 2 * 2, 2)
        sigma = 2.5
    return pw, ph, sigma if forte else max(sigma, ROSTO_SIGMA)


def _crescer_caixa(x: int, y: int, w: int, h: int, W: int, H: int) -> tuple:
    """1.7.3 (crítico visual, V2): a parte 100% coberta cresce um pouco (mais para cima: a beirada de cima da placa no
    sol ficava como uma linha fina nítida de 2-4 px logo acima da caixa). Valores pares, dentro do quadro."""
    cima = (max(4, int(round(h * 0.12))) + 5) // 2 * 2    # a caixa do detector pega as LETRAS: a faixa clara de cima
                                                          # da placa fica ~0,15 da altura acima dela
    lado = max(2, int(round(h * 0.04))) // 2 * 2
    x0, y0 = max(x - lado, 0), max(y - cima, 0)
    x1, y1 = min(x + w + lado, W), min(y + h + lado, H)
    return x0, y0, (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2


def _cadeia_borrar(areas: list, inf, r: str) -> str:
    """Os pedaços borrados de `areas` numa fila de overlays (começa com vírgula; vazio sem área)."""
    W, H = inf.largura - inf.largura % 2, inf.altura - inf.altura % 2
    partes = []
    for k, ar in enumerate(areas):
        w = max(int(ar["w"] * W) // 2 * 2, 8)
        h = max(int(ar["h"] * H) // 2 * 2, 8)
        w, h = min(w, W), min(h, H)
        x = min(max(int(ar["x"] * W) // 2 * 2, 0), W - w)
        y = min(max(int(ar["y"] * H) // 2 * 2, 0), H - h)
        en, corte, pad = "", "", ""
        if ar.get("t0") is not None:
            en = f":enable='between(t,{float(ar['t0']):.3f},{float(ar['t1']):.3f})'"
            # o pedaço borrado só é calculado no tempo dele (com dezenas de placas, o resto do vídeo não paga)
            corte = f"trim=start={float(ar['t0']):.3f}:end={float(ar['t1']) + 0.05:.3f},setpts=PTS-STARTPTS,"
            # 1.6.3: o pedaço volta ao tempo certo com quadros vazios (tpad) no começo. Sem isso o overlay só soltava
            # o vídeo principal depois de receber o 1º quadro borrado e o FFmpeg guardava t0 segundos de 4K na
            # memória (uma Edição completa com placas passava de 11 GB e o PC do Danilo ia para o disco: "lento")
            pad = f",tpad=start_duration={float(ar['t0']):.3f}:color=black@0"
        # reduz ~12x e amplia de volta: borrão forte e barato, que não deixa ler letra nem número
        # tamanho reduzido sempre PAR (yuv420p) e nunca menor que 20x12: o gblur num quadro minúsculo (ex.: 13x5 de
        # uma placa pequena) estragava a cor e a placa saía como um bloco VERDE. Nesse caso o borrão compensa
        # (sigma 2,5): a placa pequena continua ilegível
        # crítico visual da 1.6: borda MACIA. A caixa cresce F para cada lado e o borrão vai sumindo nessa folga.
        # Na borda do quadro não há rampa (nada pode escapar ali).
        # 1.6.3 (crítico visual): o alfa é 1 na caixa INTEIRA; a rampa fica só na folga F, do lado de fora. Antes a
        # rampa terminava exatamente na borda da caixa e, com a ampliação, a 1ª linha da placa ficava só ~80%
        # coberta (sobrava ~20% do contraste). O alfa é feito numa imagem média (1/4 da caixa, barato até numa área
        # grande; caixa de até 160 px, no tamanho cheio) e chega a 1 MARGEM_ALFA px antes da caixa, para a ampliação
        # bicúbica (4 vizinhos) não puxar o 1 para baixo dentro dela; folga curta demais = lado sem rampa (borda
        # firme, fora da caixa).
        x, y, w, h = _crescer_caixa(x, y, w, h, W, H)
        F = max(int(min(w, h) * 0.35), 6) // 2 * 2
        x0, y0 = max(x - F, 0) // 2 * 2, max(y - F, 0) // 2 * 2
        w2 = (min(x + w + F, W) - x0) // 2 * 2
        h2 = (min(y + h + F, H) - y0) // 2 * 2
        # 1.7.3 (crítico): redução ABSOLUTA pela altura da caixa (ver _reducao), não mais sempre 12x
        # 1.7.4: rosto com redução própria, mais suave (ver REDUZ_ALVO_ROSTO_PX); o resto, a forte
        pw, ph, sigma = _reducao(w2, h2, h, forte=not _so_rosto(ar, w, h))
        gb = f"gblur=sigma={sigma}," if pw >= REDUZ_PISO[0] and ph >= REDUZ_PISO[1] else ""
        # caixa pequena (placa longe): alfa no tamanho cheio, senão a folga curta não comporta rampa nenhuma
        mw = w2 if w2 <= 160 else max((w2 // 4) // 2 * 2, pw, 2)
        mh = h2 if h2 <= 160 else max((h2 // 4) // 2 * 2, ph, 2)
        termos = []
        for var, dist in _rampas_alfa(x - x0, x + w - 1 - x0, w2, mw, "X", "W") + \
                _rampas_alfa(y - y0, y + h - 1 - y0, h2, mh, "Y", "H"):
            termos.append(f"{var}/{dist}")
        macio = ""
        if termos:
            expr = termos[0]
            for tt in termos[1:]:
                expr = f"min({expr},{tt})"
            macio = (f"scale={mw}:{mh}:flags=bicubic,format=yuva420p,"
                     f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='255*clip({expr},0,1)',")
        partes.append((f"{corte}crop={w2}:{h2}:{x0}:{y0},scale={pw}:{ph}:flags=area,"
                       f"{gb}{macio}scale={w2}:{h2}:flags=bicubic{pad}",
                       # repeat (quem limita o tempo é o enable): na narração os tempos são os do arquivo, o tpad arredonda e
                       # o último pedaço acabava 1 quadro antes do vídeo: a placa ficava nítida no fim (1.7.4)
                       f"overlay={x0}:{y0}{':eof_action=repeat' if corte else ''}{en}"))
    if not partes:
        return ""
    # 1.6.2.3: a fonte é dividida UMA vez (split=N+1) e os pedaços borrados entram numa fila de overlays.
    # Antes era um split=2 por área, encadeado: no FFmpeg novo (8.x/master) cada elo a mais deixava o grafo
    # exponencialmente mais lento (17+ áreas, comum numa placa seguida quadro a quadro, nunca terminava e o
    # vigia encerrava a montagem: "travou duas vezes").
    n = len(partes)
    txt = f",split={n + 1}[{r}m]" + "".join(f"[{r}b{k}]" for k in range(n))
    txt += "".join(f";[{r}b{k}]{cadeia}[{r}c{k}]" for k, (cadeia, _) in enumerate(partes))
    ant = f"{r}m"
    for k, (_, ov) in enumerate(partes):
        txt += f";[{ant}][{r}c{k}]{ov}"
        if k < n - 1:
            ant = f"{r}o{k}"
            txt += f"[{ant}]"
    return txt


def filtro_borrar_quadro(t: dict, rot, parado: float) -> str:
    """O mesmo borrão para o quadro bom de FORA do trecho (trecho preto com fala usa uma imagem parada de outro
    instante): as áreas que valem nesse instante, sem tempo (a imagem é uma só), nas medidas do vídeo original."""
    areas = [dict(a, t0=None, t1=None) for a in t.get("borrar") or []
             if a.get("t0") is None or float(a["t0"]) - 0.5 <= parado <= float(a["t1"]) + 0.5]
    if not areas:
        return ""
    return filtro_borrar({"borrar": areas, "inf": t.get("inf_orig") or t["inf"]}, rot)


_ASSINATURAS: dict = {}


def _assinatura(caminho: str, t: float):
    """Miniatura 64x36 em cinza, normalizada (média 0, desvio 1): compara a "cara" de dois quadros."""
    chave = (caminho, round(float(t), 1))
    if chave in _ASSINATURAS:
        return _ASSINATURAS[chave]
    sig = None
    try:
        r = subprocess.run([midia.FFMPEG, "-v", "error", "-ss", f"{max(float(t), 0):.2f}", "-i", caminho,
                            "-frames:v", "1", *midia.vf_com_sdr(caminho, "scale=64:36,format=gray"),
                            "-f", "rawvideo", "-"],
                           capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if len(r.stdout) >= 64 * 36:
            a = np.frombuffer(r.stdout[:64 * 36], np.uint8).astype(np.float32).reshape(36, 64)
            # um pouco de desfoque: o que importa é o desenho da cena (painel, janela, estrada), não o detalhe
            a = (a[:-1, :-1] + a[1:, :-1] + a[:-1, 1:] + a[1:, 1:]) / 4
            d = float(a.std())
            sig = (a - a.mean()) / d if d > 1.0 else None
    except (OSError, subprocess.SubprocessError):
        sig = None
    if len(_ASSINATURAS) > 200:
        _ASSINATURAS.clear()
    _ASSINATURAS[chave] = sig
    return sig


def parecido(a, b) -> float:
    if a is None or b is None or a.shape != b.shape:
        return -1.0
    return float(np.mean(a * b))


def vistas_validas(cfg: dict) -> dict:
    vs = cfg.get("vistas_gopro") if isinstance(cfg.get("vistas_gopro"), dict) else {}
    out = {}
    for nome in VISTAS:
        v = vs.get(nome)
        if not isinstance(v, dict) or not v.get("caminho"):
            continue
        x, y, w, h, t = (_f(v.get(k)) for k in ("x", "y", "w", "h", "tempo"))
        if None in (x, y, w, h, t) or w <= 0.02 or h <= 0.05:
            continue
        out[nome] = {"caminho": str(v["caminho"]), "tempo": t, "x": x, "y": y, "w": w, "h": h}
    return out


def vista_para(cfg: dict, src: str, inf, a: float, b: float):
    """Recorte da vista (estrada/interior) que mais se parece com o meio do trecho, ou None."""
    vs = vistas_validas(cfg)
    if not vs:
        return None
    meu = _assinatura(src, (a + b) / 2)
    melhor, nota = None, -1.0
    for nome, v in vs.items():
        p = parecido(meu, _assinatura(v["caminho"], v["tempo"]))
        if p > nota:
            melhor, nota = nome, p
    if melhor is None or nota < LIMIAR_VISTA:
        return None
    v = vs[melhor]
    return {"nome": melhor, "x": v["x"], "y": v["y"], "w": v["w"], "h": v["h"], "nota": round(nota, 3)}


def extras_trecho(corte: dict, cfg: dict, vid: str, src: str, inf, a: float, b: float, modo_pedido: str,
                  formato: str, usa_cinema: bool = True, pasta=None, plano=None) -> dict:
    """Campos a mais do trecho no info_trechos do render: "borrar" (áreas) e "vista" (recorte da GoPro). usa_cinema:
    o trecho tem algum pedaço sem rosto (só aí a vista importa; senão nem lê o quadro). plano: (de, ate) do plano gravado
    na base (Destaq Cut): a vista é escolhida por ele, e não pelo pedaço que sobrou do corte."""
    out = {}
    try:
        areas = areas_borrar(corte, cfg, vid, src, inf, a, b)
        if areas:
            # 1.7.2 (V1): áreas seguidas da mesma placa viram pedaços (ver juntar_areas); nenhuma fica de fora
            # 1.7.3 (crítico, F2): com pasta de trabalho, passou do limite = máscara (sem limite de pedaços): os
            # pedaços ficam do tamanho da placa (antes aumentavam até caber em 160 por janela e depois iam à máscara)
            prontas = [x for x in areas if x.get("gravada")]      # destaq: já juntadas no tempo do vídeo inteiro
            juntas, forcou = juntar_areas([x for x in areas if not x.get("gravada")] if prontas else areas,
                                          limite=SEM_LIMITE if pasta is not None else MAX_AREAS_TRECHO)
            juntas = juntas + prontas
            out["borrar"] = juntas
            if pasta is not None and len(juntas) > MAX_AREAS_TRECHO:
                out["pasta_borrar"] = str(pasta)     # 1.7.3: muitos pedaços = máscara gravada na pasta de trabalho
            n_pl = sum(1 for x in areas if x.get("placa"))
            out["borrar_resumo"] = {"areas": len(areas), "pedacos": len(juntas), "areas_placa": n_pl,
                                    "placas": contar_placas(areas)}
            if len(juntas) < len(areas):
                _aviso(f"Desfoque: {len(areas)} áreas ({n_pl} de placa) viraram {len(juntas)} pedaços num trecho "
                       f"de {b - a:.1f} s{' (pedaços maiores para caber no limite)' if forcou else ''}.")
            if forcou:
                _avisar("Muitas placas num trecho: o desfoque foi feito em pedaços maiores (caixas um pouco maiores "
                        "que a placa). Nenhuma placa ficou sem desfoque; confira a prévia.")
    except Exception as ex:  # noqa: BLE001
        _avisar(f"Um desfoque à mão ficou de fora num trecho ({ex}).")
    if usa_cinema and formato == "vertical" and not inf.vertical and modo_pedido != "cinema":
        try:
            v = vista_para(cfg, src, inf, *(plano or (a, b)))
            if v:
                out["vista"] = v
        except Exception as ex:  # noqa: BLE001
            _avisar(f"A vista da GoPro não foi usada num trecho ({ex}).")
    return out


def retangulo_vista(vista: dict, inf, ow: int, oh: int) -> tuple:
    """(w, h, x, y) em pixels do recorte da vista, na proporção do vídeo pronto."""
    W, H = inf.largura - inf.largura % 2, inf.altura - inf.altura % 2
    h = max(min(int(vista["h"] * H), H) // 2 * 2, 16)
    w = int(h * ow / oh) // 2 * 2
    if w > W:
        w = W
        h = min(int(w * oh / ow) // 2 * 2, H)
    cx = (vista["x"] + vista["w"] / 2) * W
    cy = (vista["y"] + vista["h"] / 2) * H
    x = int(min(max(cx - w / 2, 0), W - w)) // 2 * 2
    y = int(min(max(cy - h / 2, 0), H - h)) // 2 * 2
    return w, h, x, y


def filtro_vista(i, vista: dict, inf, ow: int, oh: int) -> str:
    """[s{i}] -> recorte 9:16 da vista, ampliado para ow x oh ([lay{i}])."""
    w, h, x, y = retangulo_vista(vista, inf, ow, oh)
    nit = ",unsharp=5:5:0.5" if ow / max(w, 1) >= 1.3 else ""
    return f"[s{i}]crop={w}:{h}:{x}:{y},scale={ow}:{oh}:flags=lanczos{nit}[lay{i}]"


# ------------------------------------------------------------------ efeitos antes da legenda (duração não muda)
def _ramo(atual: str, k: int, t0: float, t1: float, cadeia: str, filtros: list) -> str:
    """Aplica `cadeia` só em [t0, t1]: o pedaço é recortado, transformado e volta por cima do vídeo."""
    filtros.append(f"{atual}split=2[edb{k}][edf{k}]")
    # tpad (como nas placas, 1.6.3): sem os quadros vazios antes do efeito, o overlay segurava na memória o vídeo inteiro
    # até t0 (~92 MB por segundo em 1080p) e o ffmpeg ficava "parado" para o vigia. O vídeo que entra aqui tem de estar na
    # grade de quadros (filtro fps): fora dela pisca um quadro preto quando o efeito começa
    filtros.append(f"[edf{k}]{cadeia},format=yuv420p,setpts=PTS-STARTPTS,"
                   f"tpad=start_duration={t0:.4f}:color=black[edr{k}]")
    filtros.append(f"[edb{k}][edr{k}]overlay=0:0:eof_action=pass:enable='between(t,{t0:.4f},{t1:.4f})'[ed{k}]")
    return f"[ed{k}]"


def _corte(t0: float, t1: float) -> str:
    return f"trim=start={t0:.4f}:end={t1:.4f},setpts=PTS-STARTPTS"


def filtros_antes_legenda(corte: dict, info_trechos: list, atual: str, entradas: list, filtros: list, n_ent: int,
                          ow: int, oh: int, fps: int, total: float, pasta: Path) -> tuple:
    """Congelar, zoom de impacto, tremor, transição escolhida e efeito pronto (imagem), no vídeo montado e antes da
    legenda. Devolve (rótulo novo, n_ent). Guarda em corte["_edicoes_aplicadas"] o que entrou."""
    aplicadas = corte["_edicoes_aplicadas"] = []
    if corte.get("_proj") is not None:                 # projeto do Destaq Cut: zoom, tremor, raiva, continua...
        try:
            atual, n_ent, feitos = efeitos_projeto.aplicar(corte, atual, entradas, filtros, n_ent, ow, oh, pasta)
            aplicadas += feitos
        except Exception as ex:  # noqa: BLE001
            _avisar(f"Os efeitos do projeto não entraram neste vídeo ({ex}).")
    eds = _edicoes_do_render(corte)
    if not eds:
        return atual, n_ent
    pasta = Path(pasta)
    sem_prontos = bool(corte.get("_sem_prontos"))       # refeito depois de um efeito pronto que não abriu
    esc = ow / 1080
    k = 0
    ordem = {"congelar": 0, "zoom": 1, "tremor": 2, "transicao": 3, "pronto": 4}
    if any(x["tipo"] in ordem for x in eds):
        # 1.7.4 (crítico): o vídeo que sai do concat (cenas emendadas, blocos .mkv) tem tempos quebrados, e o tpad do _ramo
        # conta em quadros inteiros: o último quadro preto dele ainda valia quando o efeito ligava (a tela piscava preta).
        # Na grade de quadros, o recorte, o tpad e o overlay arredondam para o mesmo quadro
        filtros.append(f"{atual}fps={fps}[edg]")
        atual = "[edg]"
    for e in sorted((x for x in eds if x["tipo"] in ordem), key=lambda x: (ordem[x["tipo"]], x["inicio"])):
        try:
            if e["tipo"] == "transicao":
                T = _inicio_do_trecho(info_trechos, e["trecho"])
                if T is None or T <= 0.1 or T >= total - 0.1:
                    continue
                est = e["estilo"]
                if est != "zoom":
                    filtros.append(f"{atual}{efeitos_projeto.filtro_transicao(est, T, total, esc)}[ed{k}]")
                    atual = f"[ed{k}]"
                else:   # zoom rápido entrando na cena nova
                    a_, b_ = max(T - 0.05, 0), min(T + 0.45, total)
                    z = efeitos.expr_zoom([(0.1, 0.05)], ow, oh, 0.18, sobe=0.1, segura=0.05, desce=0.3,
                                          entrada="rapida", ancora=0.4)
                    atual = _ramo(atual, k, a_, b_, _corte(a_, b_) + z, filtros)
                aplicadas.append({"id": e["id"], "tipo": "transicao", "t": round(T, 2), "estilo": est})
                k += 1
                continue
            jan = (0.0, round(total, 3)) if e.get("inteiro") else _janela(info_trechos, e, total)
            if not jan:
                continue
            t0, t1 = jan
            d = t1 - t0
            if e["tipo"] == "congelar":
                n = max(int(round(d * fps)), 1)
                lento = (f"scale=w='trunc({ow}*(1+0.06*t/{d:.3f})/2)*2':h='trunc({oh}*(1+0.06*t/{d:.3f})/2)*2':"
                         f"eval=frame:flags=bicubic,crop={ow}:{oh},") if e.get("zoom_lento", True) else ""
                cad = (f"trim=start={t0:.4f}:end={t0 + 0.9 / fps:.4f},setpts=PTS-STARTPTS,"
                       f"loop=loop={n - 1}:size=1:start=0,setpts=N/{fps}/TB,{lento}"
                       f"eq=brightness='0.45*max(0,1-t/0.14)':eval=frame")
                atual = _ramo(atual, k, t0, t1, cad, filtros)
            elif e["tipo"] == "zoom":
                amp = ZOOM_AMP[e["intensidade"]]
                sobe, desce = min(0.12, d / 3), min(0.3, d / 3)
                z = efeitos.expr_zoom([(0.1, max(d - sobe - desce, 0.0))], ow, oh, amp, sobe=sobe,
                                      segura=max(d - sobe - desce, 0.0), desce=desce, entrada="rapida", ancora=0.4)
                atual = _ramo(atual, k, t0, t1, _corte(t0, t1) + z, filtros)
            elif e["tipo"] == "tremor":
                A = TREMOR_PX[e["intensidade"]] * esc
                W2 = int(ow + 2.6 * A) // 2 * 2 + 2
                H2 = int(oh * W2 / ow) // 2 * 2 + 2
                cad = (_corte(t0, t1) + f",scale={W2}:{H2}:flags=bicubic,crop={ow}:{oh}:"
                       f"x='({W2}-{ow})/2+{A:.1f}*sin(2*PI*t*13)*(1-0.6*t/{d:.3f})':"
                       f"y='({H2}-{oh})/2+{A:.1f}*cos(2*PI*t*17)*(1-0.6*t/{d:.3f})'")
                atual = _ramo(atual, k, t0, t1, cad, filtros)
            elif e["tipo"] == "pronto":
                if sem_prontos:
                    continue
                if e.get("origem") == "animacao":         # 1.5: fora do rosto/gancho e densidade (extras_corte)
                    from .extras_corte import ajustar_animacao_editor
                    aj = ajustar_animacao_editor(e, t0, t1)
                    if aj is None:
                        continue
                    t0, t1, e = aj
                    d = t1 - t0
                info = _info_pronto(e, pasta, ow, oh, d, fps)
                if not info or info["tipo"] == "som":
                    continue          # som: entra depois, na mistura (pos_processar)
                atual, n_ent = _pronto_imagem(atual, k, t0, t1, info, entradas, filtros, n_ent, ow, oh, fps)
            else:
                continue
            aplicadas.append({"id": e["id"], "tipo": e["tipo"], "t": round(t0, 2), "dur": round(d, 2)})
            k += 1
        except Exception as ex:  # noqa: BLE001  (um efeito com problema não derruba o vídeo)
            _avisar(f"Um efeito do editor ({e.get('tipo')}) ficou de fora: {ex}")
    return atual, n_ent


def _pronto_imagem(atual, k, t0, t1, info, entradas, filtros, n_ent, ow, oh, fps, na_grade: bool = False):
    """na_grade (projeto do Destaq Cut): t0 e t1 já estão na grade de quadros, e tudo é contado em quadros inteiros. Com tempo em
    casas decimais, o último quadro preto do tpad ainda valia quando o efeito ligava, e a tela piscava."""
    q0, q1 = round(t0 * fps), round(t1 * fps)
    liga = f"between(t,{(q0 - 0.5) / fps:.5f},{(q1 - 0.5) / fps:.5f})" if na_grade else f"between(t,{t0:.4f},{t1:.4f})"
    atrasa = f"settb=1/{fps},setpts=N+{q0}" if na_grade else f"setpts=PTS-STARTPTS+{t0:.4f}/TB"
    d = t1 - t0
    caminho = info["caminho"]
    if info["tipo"] == "imagem":
        entradas += ["-loop", "1", "-framerate", str(fps), "-t", f"{d:.3f}", "-i", caminho]
    else:
        entradas += ["-stream_loop", "-1", "-t", f"{d:.3f}", "-i", caminho]
    base = (f"[{n_ent}:v]fps={fps},scale={ow}:{oh}:force_original_aspect_ratio=increase:flags=bicubic,"
            f"crop={ow}:{oh},setsar=1")
    modo = info["modo"]
    fades = f"fade=t=in:st=0:d=0.08:alpha=1,fade=t=out:st={max(d - 0.12, 0):.3f}:d=0.12:alpha=1"
    if modo in ("screen", "screen_rapido", "multiply"):
        mistura = "multiply" if modo == "multiply" else "screen"
        filtros.append(f"{base}{f',settb=1/{fps},setpts=N' if na_grade else ''},format=gbrp[pz{k}]")
        filtros.append(f"{atual}split=2[edb{k}][edf{k}]")
        pedaco = f"trim=start_frame={q0}:end_frame={q1},settb=1/{fps},setpts=N" if na_grade else _corte(t0, t1)
        filtros.append(f"[edf{k}]{pedaco},format=gbrp[pm{k}]")
        filtros.append(f"[pm{k}][pz{k}]blend=all_mode={mistura}:shortest=1,format=yuv420p,"
                       f"setpts=PTS-STARTPTS,tpad={f'start={q0}' if na_grade else f'start_duration={t0:.4f}'}:color=black[edr{k}]")     # tpad: ver _ramo
        filtros.append(f"[edb{k}][edr{k}]overlay=0:0:eof_action=pass:enable='{liga}'[ed{k}]")
    else:
        branco = info.get("fundo") == "branco"
        chave = {"colorkey": "colorkey=0x00FF00:0.32:0.08,", "colorkey_duplo": "colorkey=0x00FF00:0.32:0.08,",
                 "colorkey_preto": "colorkey=0x000000:0.12:0.05,",
                 "lumakey": f"lumakey=threshold={1 if branco else 0}:tolerance=0.12,"}
        ck = chave.get(modo, "")
        if modo == "cartao":      # imagem do pack sem fundo para tirar: um cartão no meio, não a tela inteira
            cw = int(ow * 0.7) // 2 * 2
            filtros.append(f"[{n_ent}:v]fps={fps},scale={cw}:-2:flags=bicubic,setsar=1,format=rgba,{fades},"
                           f"{atrasa}[pz{k}]")
            filtros.append(f"{atual}[pz{k}]overlay=(W-w)/2:(H-h)*0.4:eof_action=pass[ed{k}]")
        else:
            filtros.append(f"{base},format=rgba,{ck}{fades},{atrasa}[pz{k}]")
            filtros.append(f"{atual}[pz{k}]overlay=0:0:eof_action=pass[ed{k}]")
    return f"[ed{k}]", n_ent + 1


# ------------------------------------------------------------------ depois do vídeo montado (duração muda)
def _pecas(total: float, vels: list, replays: list) -> list:
    """Sequência de pedaços (x, y, velocidade, é_replay) do vídeo montado."""
    cortes = {0.0, total}
    faixas = []
    for t0, t1, s in sorted(vels):
        if faixas and t0 < faixas[-1][1]:       # sobreposta: a de antes manda
            t0 = faixas[-1][1]
        if t1 - t0 >= 0.1:
            faixas.append((t0, t1, s))
            cortes |= {t0, t1}
    for _, t1, _ in replays:
        cortes.add(t1)
    pontos = sorted(c for c in cortes if 0.0 <= c <= total)
    pecas = []
    for x, y in zip(pontos, pontos[1:]):
        if y - x < 0.02:
            continue
        s = next((v for a, b, v in faixas if a <= x + 1e-6 and y <= b + 1e-6), 1.0)
        pecas.append((x, y, s, False))
        for r0, r1, rs in replays:
            if abs(r1 - y) < 0.011:
                pecas.append((r0, r1, rs, True))
    return pecas


def _atempo(s: float) -> str:
    return "" if abs(s - 1.0) < 1e-3 else f",atempo={s:.4f}"


def pecas_do_projeto(corte: dict, fps: int):
    """Passadas do projeto do Destaq Cut como peças (x, y, velocidade, é_replay), com a velocidade EXATA (quadros que
    entram / quadros que saem), para todo tempo bater com destaq/tempo.py. None = não é projeto do Destaq Cut."""
    ps = corte.get("_passadas")
    return None if ps is None else [(x / fps, y / fps, (y - x) / n, que == "replay") for x, y, _, n, que in ps]


def _filtro_passada(j: int, passada: tuple, fps: int, W: int, H: int, com_som: bool, q_base: int = 0,
                    s_base: float = 0.0, fase: tuple | None = None) -> list:
    """Filtros de uma passada do projeto: número exato de quadros na imagem e no som. fase = (f, m, n): é um pedaço de uma passada
    de m quadros em n, e começa f de quadro depois de x (destaq/janela.py). q_base e s_base: o quadro e o
    instante em que a entrada começa (vídeo montado em blocos, _montar_em_blocos)."""
    x, y, v, n, que = passada
    m, dd = y - x, n / fps
    f, m, de = (fase[0], fase[1] * n / fase[2], fase[1:]) if fase else (0.0, m, (m, n))
    imagem = f"[vs{j}]trim=start_frame={x - q_base}:end_frame={y - q_base},setpts=PTS-STARTPTS"
    if m != n or que == "replay":
        if que == "replay":
            imagem += (f",scale={int(W * 1.06) // 2 * 2}:{int(H * 1.06) // 2 * 2}:flags=bicubic,crop={W}:{H},"
                       f"eq=brightness='0.55*max(0,1-t/0.12)':eval=frame")
        if m >= 3 * n and que == "pausa":
            imagem += f",tmix=frames={min(int(m / n), 8)}"        # rastro do movimento: não pisca
        # em inteiros: a 1,5x metade dos quadros cai bem no meio de dois, e qualquer arredondamento escolheria o outro
        conta = f"(PTS*{de[1]}-{round(f * de[1]) * (90000 // fps)})/{de[0]}" if f else f"PTS*{de[1]}/{de[0]}"
        # a mesma régua de tempo no vídeo final e na janela: numa régua grossa (1/30 s) a conta escolhia outro quadro
        imagem += (f",settb=1/90000,setpts={conta},fps={fps}{':start_time=0' if f else ''},tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},"
                   f"setpts=PTS-STARTPTS")
    s0, s1 = (x + f) / fps - s_base, y / fps - s_base
    out = [f"{imagem},setsar=1,format=yuv420p[pv{j}]"]
    if not com_som:
        return out
    justo = f"atrim=end={dd:.6f},apad=whole_dur={dd:.6f},asetpts=N/SR/TB"
    fd = min(0.012, dd / 4)
    fades = f"afade=t=in:st=0:d={fd:.4f},afade=t=out:st={max(dd - fd, 0):.4f}:d={fd:.4f}"
    corta = f"[as{j}]atrim=start={s0:.6f}:end={s1:.6f},asetpts=PTS-STARTPTS"
    if m == n and que != "replay":
        out.append(f"{corta}[pa{j}]")            # velocidade normal: som intocado, sem mexer na emenda
    elif que == "pausa" and dd >= 0.1:
        # som ambiente da própria pausa em velocidade normal (o começo e o fim dela): atempo borbulha no ruído
        q = dd / 2 + 0.02
        out += [f"[as{j}]asplit=2[aa{j}][ab{j}]",
                f"[aa{j}]atrim=start={s0:.6f}:end={s0 + q:.6f},asetpts=PTS-STARTPTS[ac{j}]",
                f"[ab{j}]atrim=start={s1 - q:.6f}:end={s1:.6f},asetpts=PTS-STARTPTS[ad{j}]",
                f"[ac{j}][ad{j}]acrossfade=d=0.04:c1=qsin:c2=qsin,{justo}[pa{j}]"]
    elif v > tempo.VEL_COM_SOM + 1e-6 or que == "pausa":
        out.append(f"{corta},volume=0,atrim=end={min(dd, m / fps):.6f},{justo}[pa{j}]")
    else:
        s, etapas = m / n, []
        while s < 0.5:                             # atempo só vai até 0,5: a câmera lenta de 0,25x são duas etapas
            etapas.append(0.5)
            s /= 0.5
        out.append(corta + "".join(f",atempo={k:.6f}" for k in etapas + [s]) + f",{justo},{fades}[pa{j}]")
    return out


def _blocos(passadas: list) -> list:
    """[(i0, i1)] das passadas de cada bloco. Cada passada segura alguns quadros na memória até o fim do comando (~35 MB
    em 1080p) e o replay guarda tudo o que ele repete: um projeto com 130 pausas aceleradas pediria uns 9 GB. Em blocos de
    até PASSADAS_POR_BLOCO, sempre andando para a frente (o replay abre outro), a memória não cresce com a duração."""
    out, i0 = [], 0
    for i in range(1, len(passadas) + 1):
        if i == len(passadas) or i - i0 >= PASSADAS_POR_BLOCO or passadas[i][0] < passadas[i - 1][1]:
            out.append((i0, i))
            i0 = i
    return out


def _montar_em_blocos(arquivo: Path, som: Path | None, passadas: list, fps: int, W: int, H: int, cod_v: list, taxa: str,
                      pasta: Path, temp: Path) -> None:
    """As passadas do projeto, um FFmpeg por bloco, e a junção sem recodificar a imagem. `som` = arquivo do som, ou None."""
    feitos, listas = [], {"v": [], "a": []}
    fontes = [arquivo] if som in (None, arquivo) else [arquivo, som]
    try:
        for b, (i0, i1) in enumerate(_blocos(passadas)):
            grupo = passadas[i0:i1]
            x0, y1 = grupo[0][0], max(p[1] for p in grupo)
            q_base = max(x0 - fps // 2, 0)              # meio segundo de folga: o AAC precisa de um embalo
            # 10 ms antes do quadro: o primeiro quadro que sai da entrada é sempre o q_base
            s_base = round(q_base / fps - 0.01, 6) if q_base else 0.0
            ent = []
            for f in fontes:
                ent += (["-ss", f"{s_base:.6f}"] if q_base else []) + ["-t", f"{y1 / fps - s_base + 0.5:.3f}", "-i",
                                                                       str(f.resolve())]
            n, filtros, cat = len(grupo), [], ""
            filtros.append(f"[0:v]split={n}" + "".join(f"[vs{j}]" for j in range(n)) if n > 1 else "[0:v]null[vs0]")
            if som:
                a = f"[{len(fontes) - 1}:a]"
                filtros.append(f"{a}asplit={n}" + "".join(f"[as{j}]" for j in range(n)) if n > 1 else f"{a}anull[as0]")
            for j, p in enumerate(grupo):
                filtros += _filtro_passada(j, p, fps, W, H, bool(som), q_base, s_base)
                cat += f"[pv{j}][pa{j}]" if som else f"[pv{j}]"
            filtros.append(f"{cat}concat=n={n}:v=1:a={int(bool(som))}[cv]" + ("[ca]" if som else ""))
            filtros.append(f"[cv]fps={fps},format=yuv420p[vout]")
            nome = f"editor_b{b:03d}"
            (pasta / f"{nome}.txt").write_text(";\n".join(filtros), encoding="utf-8")
            saidas = ["-map", "[vout]"] + cod_v + ["-an", f"{nome}.mp4"]
            feitos += [pasta / f"{nome}.txt", pasta / f"{nome}.mp4", pasta / f"{nome}.wav"]
            listas["v"].append(f"file '{nome}.mp4'")
            if som:
                saidas += ["-map", "[ca]", "-c:a", "pcm_s16le", "-ar", "48000", f"{nome}.wav"]
                listas["a"].append(f"file '{nome}.wav'")
            dur = sum(p[3] for p in grupo) / fps
            midia.rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + ent
                        + midia.args_filtro_arquivo(f"{nome}.txt") + saidas,
                        cwd=str(pasta), timeout=max(600.0, dur * 20), parado=120.0, duracao=dur)
        junta = []
        for q, lista in listas.items():
            if lista:
                (pasta / f"editor_lista_{q}.txt").write_text("\n".join(lista) + "\n", encoding="utf-8")
                feitos.append(pasta / f"editor_lista_{q}.txt")
                junta += ["-f", "concat", "-safe", "0", "-i", f"editor_lista_{q}.txt"]
        total = sum(p[3] for p in passadas) / fps
        midia.rodar([midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + junta + ["-map", "0:v", "-c:v", "copy"]
                    + (["-map", "1:a", "-c:a", "aac", "-b:a", taxa, "-ar", "48000"] if som else [])
                    + ["-movflags", "+faststart", str(temp.resolve())],
                    cwd=str(pasta), timeout=max(600.0, total * 5), parado=120.0, duracao=total)
    finally:
        for f in feitos:
            f.unlink(missing_ok=True)


def pos_processar(arquivo: Path, corte: dict, info_trechos: list, total: float, pasta: Path, previa: bool,
                  enc: str, fps: int):
    """Sons prontos e velocidade/replay no vídeo já montado (com a legenda). Troca o arquivo no lugar e devolve a
    duração nova; None quando não há nada a fazer (ou se falhar: o vídeo sem esses efeitos fica valendo)."""
    corte.pop("_pecas_tempo", None)
    eds = _edicoes_do_render(corte)
    do_projeto = pecas_do_projeto(corte, fps) if tem_efeito_de_tempo(corte) else None
    if not eds and not do_projeto:
        return None
    aplicadas = corte.setdefault("_edicoes_aplicadas", [])
    pasta = Path(pasta)
    vels, replays, sons = [], [], []
    for e in eds:
        if e["tipo"] not in ("velocidade", "replay", "pronto"):
            continue
        if corte.get("_passadas") is not None and e["tipo"] != "pronto":
            continue                      # projeto do Destaq Cut: a conta já vem pronta de destaq/tempo.py
        jan = _janela(info_trechos, e, total)
        if not jan:
            continue
        t0, t1 = jan
        if e["tipo"] == "velocidade":
            vels.append((t0, t1, e["velocidade"]))
        elif e["tipo"] == "replay":
            if t1 - t0 >= 0.3:
                replays.append((t0, t1, e["velocidade"]))
        elif not corte.get("_sem_prontos"):
            info = _info_pronto(e, pasta, 16, 16, t1 - t0)
            if info and info["tipo"] == "som":
                sons.append((info["caminho"], t0, t1 - t0, e))
    muda_tempo = bool(vels or replays or do_projeto)
    if not (muda_tempo or sons):
        return None
    try:
        inf = midia.info(str(arquivo))
    except Exception as ex:  # noqa: BLE001
        _avisar("A velocidade, o replay e os sons prontos do editor não entraram neste vídeo (não deu para ler o vídeo montado).")
        return None
    if not inf.tem_audio:
        sons = []                     # vídeo sem faixa de som (não acontece no render, que sempre põe uma)
        if not muda_tempo:
            return None
    ent = ["-i", str(arquivo.resolve())]
    filtros = []
    rot_a = "[0:a]"
    if sons and inf.tem_audio:
        mix = []
        for j, (cam, t0, d, _) in enumerate(sons):
            ent += ["-i", cam]
            lufs = efeitos.loudness(cam)
            g = min(max(SOM_PRONTO_LUFS - lufs, -24.0), 6.0) if lufs is not None else -4.0
            ms = int(t0 * 1000)
            filtros.append(f"[{j + 1}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={d:.3f},"
                           f"afade=t=out:st={max(d - 0.08, 0):.3f}:d=0.08,volume={g:.1f}dB,adelay={ms}|{ms}[sp{j}]")
            mix.append(f"[sp{j}]")
        filtros.append(f"[0:a]{''.join(mix)}amix=inputs={len(mix) + 1}:normalize=0:duration=first,"
                       f"alimiter=limit=0.94:level=disabled[amx]")
        rot_a = "[amx]"
    filtros_som = list(filtros)
    pecas = do_projeto or (_pecas(total, vels, replays) if (vels or replays) else [(0.0, total, 1.0, False)])
    n = len(pecas)
    if muda_tempo:
        filtros.append(f"[0:v]split={n}" + "".join(f"[vs{j}]" for j in range(n)) if n > 1 else "[0:v]null[vs0]")
        if inf.tem_audio:
            filtros.append(f"{rot_a}asplit={n}" + "".join(f"[as{j}]" for j in range(n)) if n > 1 else f"{rot_a}anull[as0]")
        cat = []
        W, H = inf.largura, inf.altura
        for j, (x, y, s, rep) in enumerate(pecas):
            if do_projeto:
                filtros += _filtro_passada(j, corte["_passadas"][j], fps, W, H, inf.tem_audio)
                cat.append(f"[pv{j}][pa{j}]" if inf.tem_audio else f"[pv{j}]")
                continue
            extra = ""
            if rep:      # replay: um pouco mais perto e um clarão rápido no começo (fica claro que é repetição)
                extra = (f",scale={int(W * 1.06) // 2 * 2}:{int(H * 1.06) // 2 * 2}:flags=bicubic,crop={W}:{H},"
                         f"eq=brightness='0.55*max(0,1-t/0.12)':eval=frame")
            filtros.append(f"[vs{j}]trim=start={x:.4f}:end={y:.4f},setpts=(PTS-STARTPTS)/{s:.4f}{extra},"
                           f"setsar=1,format=yuv420p[pv{j}]")
            if inf.tem_audio:
                dd = (y - x) / s
                fd = min(0.012, dd / 4)
                filtros.append(f"[as{j}]atrim=start={x:.4f}:end={y:.4f},asetpts=PTS-STARTPTS{_atempo(s)},"
                               f"afade=t=in:st=0:d={fd:.3f},afade=t=out:st={max(dd - fd, 0):.3f}:d={fd:.3f}[pa{j}]")
                cat.append(f"[pv{j}][pa{j}]")
            else:
                cat.append(f"[pv{j}]")
        filtros.append("".join(cat) + f"concat=n={n}:v=1:a={1 if inf.tem_audio else 0}"
                       + ("[cv][ca]" if inf.tem_audio else "[cv]"))
        filtros.append(f"[cv]fps={fps},format=yuv420p[vout]")
        mapa = ["-map", "[vout]"] + (["-map", "[ca]"] if inf.tem_audio else [])
        cod_v = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "24"] if previa or enc == "previa"
                 else midia.args_encoder(enc))
        cod_v += ["-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                  "-color_range", "tv", "-r", str(fps)]
        novo = sum((y - x) / s for x, y, s, _ in pecas)
    else:                 # só sons: a imagem é copiada, sem perder qualidade
        mapa = ["-map", "0:v", "-map", rot_a]
        cod_v = ["-c:v", "copy"]
        novo = total
    arq_f = pasta / "filtro_editor.txt"
    pasta.mkdir(parents=True, exist_ok=True)
    arq_f.write_text(";\n".join(filtros), encoding="utf-8")
    temp = arquivo.with_name(arquivo.stem + "_ed" + arquivo.suffix)
    em_blocos = bool(do_projeto) and len(_blocos(corte["_passadas"])) > 1     # filtro_editor.txt fica só para conferência
    taxa = "128k" if previa else "192k"
    base_args = [midia.FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + ent

    def rodar(cv):
        if em_blocos:
            som = arquivo if inf.tem_audio else None
            if sons:                  # os sons prontos entram antes, no tempo do vídeo montado
                som = pasta / "editor_som.wav"
                (pasta / "filtro_editor_som.txt").write_text(";\n".join(filtros_som), encoding="utf-8")
                midia.rodar(base_args + midia.args_filtro_arquivo("filtro_editor_som.txt")
                            + ["-map", rot_a, "-c:a", "pcm_s16le", "-ar", "48000", "-rf64", "auto", str(som.resolve())],
                            cwd=str(pasta), timeout=max(600.0, total * 5), parado=120.0, duracao=total)
            try:
                return _montar_em_blocos(arquivo, som, corte["_passadas"], fps, inf.largura, inf.altura, cv, taxa, pasta, temp)
            finally:
                if sons:
                    som.unlink(missing_ok=True)
        midia.rodar(base_args + midia.args_filtro_arquivo(arq_f.name) + mapa + cv
                    + ["-c:a", "aac", "-b:a", taxa, "-ar", "48000", "-movflags", "+faststart",
                       str(temp.resolve())], cwd=str(pasta), timeout=max(600.0, novo * 20), parado=120.0, duracao=novo)
    try:
        try:
            rodar(cod_v)
        except Exception:  # noqa: BLE001  (placa de vídeo recusou: tenta no processador)
            if cod_v[:2] == ["-c:v", "copy"] or previa:
                raise
            rodar(["-c:v", "libx264", "-preset", "veryfast", "-crf", "19"] + cod_v[cod_v.index("-pix_fmt"):])
        temp.replace(arquivo)
    except Exception as ex:  # noqa: BLE001
        temp.unlink(missing_ok=True)
        _aviso(f"Editor: velocidade/replay/sons não entraram ({str(ex)[-300:]})")
        _avisar("A velocidade, o replay e os sons prontos do editor não entraram neste vídeo (erro ao montar).")
        return None
    if muda_tempo:
        corte["_pecas_tempo"] = pecas      # para levar os outros tempos (capítulos, tela, música) ao vídeo novo
    for x, y, v, _, que in corte["_passadas"] if do_projeto else []:
        if que != "normal":
            aplicadas.append({"tipo": que, "t": round(x / fps, 2), "dur": round((y - x) / fps, 2), "velocidade": v})
    for t0, t1, s in vels:
        aplicadas.append({"tipo": "velocidade", "t": round(t0, 2), "dur": round(t1 - t0, 2), "velocidade": s})
    for t0, t1, s in replays:
        aplicadas.append({"tipo": "replay", "t": round(t0, 2), "dur": round(t1 - t0, 2), "velocidade": s})
    for _, t0, d, e in sons:
        aplicadas.append({"id": e["id"], "tipo": "pronto", "t": round(t0, 2), "dur": round(d, 2), "som": True})
    return round(novo, 3)


def garantir_palavroes(corte: dict, transcricoes: dict, cfg: dict) -> int:
    """Bipe de palavrão também nos cortes feitos à mão ("Meus trechos") ou com os trechos mexidos no editor: a
    seleção só marca os dela. Com a opção do canal ligada, cada palavrão dito dentro dos trechos que ainda não está
    em `ocultar` entra (o mesmo item da seleção: narracao.e_palavrao); o que a pessoa liberou fica liberado.
    Devolve quantos entraram."""
    if not cfg.get("bipe_palavrao"):
        return 0
    try:
        from .narracao import e_palavrao   # noqa: PLC0415
    except Exception:  # noqa: BLE001
        return 0
    oc = list(corte.get("ocultar")) if isinstance(corte.get("ocultar"), list) else []
    lib = corte.get("ocultar_liberado") if isinstance(corte.get("ocultar_liberado"), list) else []

    novos = []
    try:                                     # só cobre o item que o render vai mesmo bipar (o de 30 s ou mais, por exemplo, não)
        from .renderizar import _itens_ocultar   # noqa: PLC0415
        valem = [{"video": v, "inicio": x, "fim": y} for x, y, _m, v, acao in _itens_ocultar(corte) if acao == "bipar"]
    except Exception:  # noqa: BLE001
        valem = oc

    def ja_tem(lista, vid, serve):
        for x in lista:
            try:
                if isinstance(x, dict) and x.get("video") in (None, vid) and x.get("acao", "bipar") == "bipar" and serve(x):
                    return True
            except (KeyError, TypeError, ValueError):
                continue
        return False

    def coberto(vid, ini, fim):             # cada palavrão conta sozinho: "caralho porra" são dois bipes
        return ja_tem(valem + novos, vid, lambda x: float(x.get("inicio", x.get("ini"))) <= ini + 0.06 and float(x["fim"]) >= max(ini + 0.1, fim - 0.05))

    def liberado(vid, ini):                 # a mesma folga do renderizar._liberado
        return ja_tem(lib, vid, lambda x: abs(float(x.get("inicio", x.get("ini"))) - ini) < 0.6)
    for t in corte.get("trechos") or []:
        try:
            vid, a, b = t.get("video"), float(t["inicio"]), float(t["fim"])
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
        for w in (transcricoes.get(vid) or {}).get("palavras") or []:
            try:
                w0, w1 = float(w[0]), float(w[1])
            except (TypeError, ValueError, IndexError):
                continue
            # o trecho também pode começar no meio do palavrão: o resto dele (0,1 s ou mais) ainda se ouve
            dentro = a - 0.05 <= w0 < b or (w0 < a and pausas._fim_real((w0, w1, w[2])) - a >= 0.1)
            if not dentro or not e_palavrao(str(w[2]), cfg):
                continue
            ini = round(max(0.0, w0 - 0.04), 2)
            if coberto(vid, ini, min(w1, pausas._fim_real((w0, w1, w[2])))) or liberado(vid, ini):
                continue
            novos.append({"video": vid, "inicio": ini, "fim": round(w1 + 0.04, 2), "motivo": "palavrao",
                          "acao": "bipar", "texto": str(w[2])})
    if novos:
        corte["ocultar"] = oc + novos
    return len(novos)


def tem_efeito_de_tempo(corte: dict) -> bool:
    """O corte tem velocidade ou replay (o vídeo muda de duração depois de montado)."""
    if corte.get("_passadas") is not None:             # projeto do Destaq Cut (conta pronta)
        return any(que != "normal" for *_, que in corte["_passadas"])
    return any(e["tipo"] in TIPOS_TEMPO for e in normalizar_edicoes(corte.get("edicoes")))


def mapear_tempo(pecas: list | None, t: float) -> float:
    """Tempo do vídeo montado -> tempo depois da velocidade/replay (a 1ª vez que o instante aparece)."""
    if not pecas:
        return t
    acc = 0.0
    for x, y, s, rep in pecas:
        if not rep and x - 1e-6 <= t <= y + 1e-6:
            return acc + (min(max(t, x), y) - x) / s
        acc += (y - x) / s
    return acc


def mapear_faixas(pecas: list | None, faixas: list) -> list:
    """Faixas [(a, b)] do vídeo montado -> todas as vezes que aparecem depois (o replay repete a fala)."""
    if not pecas:
        return list(faixas)
    out = []
    for a, b in faixas:
        acc = 0.0
        for x, y, s, _rep in pecas:
            if a < y and b > x:
                out.append((acc + (max(a, x) - x) / s, acc + (min(b, y) - x) / s))
            acc += (y - x) / s
    return sorted(out)


def musica_depois(arquivo: Path, cfg: dict, semente: str, falas: list, total: float, pasta: Path,
                  fade_fim: float | None):
    """Com velocidade/replay, a música entra DEPOIS (no tempo certo, sem ficar lenta nem repetida), com o abafamento
    nas falas já no tempo novo. Devolve o nome da música, ou None."""
    try:
        mist = efeitos.Mistura(total)
        if not efeitos.preparar_musica(mist, cfg, semente, falas, Path(pasta).resolve()):
            return None
        tmp = arquivo.with_name(arquivo.stem + "_mus" + arquivo.suffix)
        if midia.misturar_audio(str(arquivo), str(tmp), mist, fade_fim=fade_fim):
            tmp.replace(arquivo)
            return Path(mist.musica[0]).name
        tmp.unlink(missing_ok=True)
    except Exception as ex:  # noqa: BLE001
        _aviso(f"Música depois da velocidade/replay: {ex}")
    _avisar("A música de fundo não entrou neste corte (erro ao misturar depois da velocidade/replay).")
    return None


def reajustar_tempos(corte: dict) -> None:
    """Depois da velocidade/replay: capítulos (inicios_trechos) e o que a tela mostra (efeitos_usados) no tempo do
    vídeo final de verdade."""
    pecas = corte.pop("_pecas_tempo", None)
    if not pecas:
        return
    m = lambda t: round(mapear_tempo(pecas, float(t)), 2)   # noqa: E731
    if isinstance(corte.get("inicios_trechos"), list):
        corte["inicios_trechos"] = [m(t) for t in corte["inicios_trechos"]]
    eu = corte.get("efeitos_usados")
    if not isinstance(eu, dict):
        return
    for e in eu.get("edicoes") or []:
        if not isinstance(e, dict) or e.get("t") is None:
            continue
        if e.get("tipo") in TIPOS_TEMPO and e.get("dur"):
            vel = float(e.get("velocidade") or 1.0)
            # replay: entra logo depois do momento que ele repete; a duração vira a do vídeo final
            e["t"] = m(float(e["t"]) + float(e["dur"])) if e["tipo"] == "replay" else m(e["t"])
            e["dur"] = round(float(e["dur"]) / max(vel, 0.1), 2)
        else:
            e["t"] = m(e["t"])
    for chave in ("popups", "transicoes", "sfx", "planos"):
        eu[chave] = [[m(x[0])] + list(x[1:]) for x in eu.get(chave) or [] if isinstance(x, (list, tuple)) and x]
    for chave in ("emojis", "enfases", "enfases_escolhidas"):
        eu[chave] = [m(x) for x in eu.get(chave) or [] if isinstance(x, (int, float))]
    if isinstance(eu.get("meme"), list) and eu["meme"]:
        eu["meme"] = [m(eu["meme"][0])] + eu["meme"][1:]


def chave_cache(*partes) -> str:
    return hashlib.sha1("|".join(str(p) for p in partes).encode()).hexdigest()[:16]
