"""P1 (com o H7): estoque de cortes entre dias.

- "Sobras": vídeos prontos de dias que já passaram (ou de horários de hoje que já passaram) e que não foram postados
  nem marcados "não vou postar". "Agendar as sobras para o próximo dia livre" põe cada uma num horário vago, a
  partir de hoje (só horários que ainda não passaram) ou dos próximos dias. Os mais fortes e os longos ficam nos
  horários de pico (18h e 21h), como na agenda normal.
- "Conflitos": dois lotes com vídeo no mesmo dia e horário. O app avisa e pode mover o excedente para o próximo
  horário vago.

Os vídeos movidos ganham `postar_em` (dia) e `horario` próprios no item do plano; o dia do lote não muda.
"""
import datetime as dt
import re
import time

from . import config

DIAS_A_FRENTE = 21


def _chave(x: dict) -> tuple:
    return (x.get("lote"), x.get("item_id"))


def _postado(x: dict) -> bool:
    return bool(x.get("postado")) or bool(x.get("postado_em")) and any((x.get("postado_em") or {}).values())


def _forca(lote: str, item: str) -> tuple:
    from . import pipeline
    plano = pipeline.ler(lote, "plano.json") or {}
    c = pipeline._item(plano, item) if plano else None
    return (bool((c or {}).get("longo")), int((c or {}).get("forca") or 0))


def planejar(itens: list, horarios: list, hoje: str | None = None, agora: str | None = None,
             forca=None) -> dict:
    """{sobras: [...], conflitos: [{dia, horario, itens}], mudancas: [{lote, item_id, titulo, de, para, motivo}],
    sem_vaga: n}. `itens` = a lista da biblioteca (GET /api/cortes). Não grava nada."""
    forca = forca or _forca
    hoje = hoje or time.strftime("%Y-%m-%d")
    agora = agora or time.strftime("%H:%M")
    horarios = sorted(h for h in horarios or [] if isinstance(h, str))
    ativos = [x for x in itens if not x.get("descartado") and not _postado(x) and x.get("modo", "cortes") != "edicao"]
    # ocupação dos horários (todos os vídeos com dia e horário, postados ou não, contam como ocupados)
    ocupado: dict = {}
    for x in itens:
        if x.get("descartado") or x.get("modo") == "edicao":
            continue
        if x.get("dia") and x.get("horario"):
            ocupado.setdefault((x["dia"], x["horario"]), []).append(x)
    conflitos = [{"dia": d, "horario": h, "itens": [{"lote": x["lote"], "item_id": x["item_id"],
                                                    "titulo": x.get("titulo", "")} for x in xs]}
                 for (d, h), xs in sorted(ocupado.items()) if len(xs) > 1 and d >= hoje]
    sobras = [x for x in ativos if x.get("dia") and (x["dia"] < hoje or (x["dia"] == hoje and x.get("horario")
                                                                          and x["horario"] < agora))]
    # quem sai do conflito: o mais fraco (fica no horário o mais forte); só conflitos de vídeos ainda não postados
    excedentes = []
    for cf in conflitos:
        xs = [x for x in ocupado[(cf["dia"], cf["horario"])] if not _postado(x) and x in ativos]
        fixos = len(ocupado[(cf["dia"], cf["horario"])]) - len(xs)
        xs.sort(key=lambda x: forca(x["lote"], x["item_id"]), reverse=True)
        excedentes += xs[(0 if fixos else 1):]
    mover = []
    vistos = set()
    for x, motivo in [(x, "sobra") for x in sobras] + [(x, "conflito") for x in excedentes]:
        if _chave(x) not in vistos:
            vistos.add(_chave(x))
            mover.append((x, motivo))
    # vagas: de hoje (horários que ainda não passaram) em diante; quem sai libera o horário dele
    livres_ocup = {k: [x for x in v if _chave(x) not in vistos] for k, v in ocupado.items()}
    dia0 = dt.date.fromisoformat(hoje)
    mover.sort(key=lambda xm: forca(xm[0]["lote"], xm[0]["item_id"]), reverse=True)   # mais fortes primeiro
    mudancas, sem_vaga = [], 0
    for x, motivo in mover:
        destino = None
        for k in range(DIAS_A_FRENTE):
            dia = (dia0 + dt.timedelta(days=k)).isoformat()
            vagos = [h for h in horarios if not livres_ocup.get((dia, h)) and (k > 0 or h > agora)]
            if vagos:
                destino = (dia, vagos[-1])           # o mais tarde do dia (pico): os mais fortes vão primeiro
                break
        if not destino:
            sem_vaga += 1
            continue
        livres_ocup.setdefault(destino, []).append(x)
        mudancas.append({"lote": x["lote"], "item_id": x["item_id"], "titulo": x.get("titulo", ""), "motivo": motivo,
                         "de": {"dia": x.get("dia"), "horario": x.get("horario")},
                         "para": {"dia": destino[0], "horario": destino[1]}})
    return {"sobras": [{"lote": x["lote"], "item_id": x["item_id"], "titulo": x.get("titulo", ""),
                        "dia": x.get("dia"), "horario": x.get("horario")} for x in sobras],
            "conflitos": conflitos, "mudancas": mudancas, "sem_vaga": sem_vaga}


def aplicar(mudancas: list) -> int:
    """Grava `postar_em` e `horario` em cada item movido. Devolve quantos mudaram."""
    from . import pipeline
    por_lote: dict = {}
    for m in mudancas or []:
        try:
            lote, item = str(m["lote"]), str(m["item_id"])
            if not re.fullmatch(r"[\w\-]{1,120}", lote) or not re.fullmatch(r"[\w\-]{1,64}", item):
                continue                      # nada de "../" nem caminho no nome do lote
            dia, hora = str(m["para"]["dia"]), str(m["para"]["horario"])
            dt.date.fromisoformat(dia)
            dt.datetime.strptime(hora, "%H:%M")
        except (KeyError, TypeError, ValueError):
            continue
        por_lote.setdefault(lote, []).append((item, dia, hora))
    n = 0
    for lote, lista in por_lote.items():
        if not (config.LOTES / lote / "plano.json").exists():
            continue
        with config.trava(config.LOTES / lote / "plano.json"):
            plano = pipeline.ler(lote, "plano.json")
            for item, dia, hora in lista:
                c = pipeline._item(plano, item) if plano else None
                if c is None:
                    continue
                c["postar_em"], c["horario"] = dia, hora
                n += 1
            pipeline.gravar(lote, "plano.json", plano)
        try:
            pipeline._agenda(lote, pipeline.cfg_do_lote(pipeline.ler(lote, "lote.json", {}) or {}))
        except Exception:  # noqa: BLE001
            pass
    return n
