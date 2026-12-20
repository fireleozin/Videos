"""1.6.1 (L4) Fila da noite: lotes marcados "Processar à noite" começam sozinhos na hora escolhida (padrão 01:00)
enquanto o app estiver aberto, um de cada vez.

- Guardada em dados/fila_noite.json (sobrevive a fechar/abrir o app e a reiniciar o PC).
- A janela da noite vai da hora escolhida até 6 h depois (01:00 às 07:00). Se o app estava fechado nessa hora,
  o lote espera a próxima noite (não começa de surpresa às 9 h com a pessoa usando o PC); "Começar agora" resolve.
- Um de cada vez: o próximo só começa quando o anterior (e qualquer outro trabalho pesado) terminar.
- Com lote na fila, o app pede ao Windows para não suspender (a tela pode apagar). Desligar o PC ainda impede.
- Análise na fila: o lote fica com a etapa "agendado". Render na fila: o lote continua como está (revisão ou
  pronto) e a tela mostra o aviso da fila; gerar na hora tira o lote da fila.
"""
import json
import re
import threading
import time
from datetime import datetime, timedelta

from . import config

JANELA_H = 6
ETAPAS = ("analisar", "renderizar")
_trava_mem = threading.Lock()


def _arq():
    return config.DADOS / "fila_noite.json"


def _ler() -> dict:
    try:
        d = json.loads(_arq().read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("itens"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"itens": [], "rodando": None}


def _gravar(d: dict) -> None:
    config.DADOS.mkdir(parents=True, exist_ok=True)
    config.gravar_atomico(_arq(), json.dumps(d, ensure_ascii=False, indent=1))


class _Trava:
    def __enter__(self):
        _trava_mem.acquire()
        self._t = config.trava(_arq())
        self._t.__enter__()
        return self

    def __exit__(self, *a):
        try:
            self._t.__exit__(*a)
        finally:
            _trava_mem.release()


def hora(cfg: dict | None = None) -> str:
    cfg = cfg if cfg is not None else config.carregar()
    h = str(cfg.get("fila_noite_hora") or "01:00").strip()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", h)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return "01:00"
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def _min(h: str) -> int:
    a, b = h.split(":")
    return int(a) * 60 + int(b)


def na_janela(agora: datetime, h: str) -> bool:
    """agora está entre a hora da fila e JANELA_H horas depois (passando da meia-noite se precisar)?"""
    desde = (agora.hour * 60 + agora.minute - _min(h)) % 1440
    return desde < JANELA_H * 60


def proximo_inicio(agora: datetime, h: str) -> datetime:
    if na_janela(agora, h):
        return agora
    alvo = agora.replace(hour=_min(h) // 60, minute=_min(h) % 60, second=0, microsecond=0)
    return alvo if alvo > agora else alvo + timedelta(days=1)


def texto_inicio(agora: datetime, h: str) -> str:
    """"hoje à 01:00" / "amanhã às 23:00" / "agora" (para a tela)."""
    p = proximo_inicio(agora, h)
    if p == agora:
        return "agora (já é a hora da fila)"
    dia = "hoje" if p.date() == agora.date() else "amanhã"
    return f"{dia} {'à' if p.hour == 1 else 'às'} {p:%H:%M}"


def _status_lote(lote: str) -> dict:
    from . import pipeline
    return pipeline.ler(lote, "status.json", {}) or {}


def _lote_existe(lote: str) -> bool:
    return bool(re.fullmatch(r"[\w\-]+", lote or "")) and (config.LOTES / lote / "lote.json").exists()


def item(lote: str) -> dict | None:
    for it in _ler()["itens"]:
        if it.get("lote") == lote:
            return it
    return None


# ---------------------------------------------------------------- conferências do "Gerar" (as mesmas da revisão)
def conferir_render(lote: str, itens: list | None = None, so_fortes: bool = False) -> dict:
    """As conferências que o botão "Gerar" faz na revisão (RevisaoCortes.gerar e servidor.renderizar), aqui no
    servidor para a fila da noite: na hora de pôr na fila e de novo à noite, se os cortes mudaram.
    {bloqueios: [...], avisos: [...], assinatura}. Bloqueio = não dá para gerar; aviso = a pessoa confirma."""
    import hashlib
    from pathlib import Path
    from . import pipeline
    bloqueios, avisos = [], []
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    if any(not Path(v["caminho"]).exists() for v in dados.get("videos", [])):
        bloqueios.append("Os vídeos originais deste lote já foram apagados (ou mudaram de pasta).")
    plano = pipeline.ler(lote, "plano.json") or {}
    if not plano:
        bloqueios.append("O lote ainda não tem sugestões.")
        return {"bloqueios": bloqueios, "avisos": avisos, "assinatura": ""}
    if plano.get("modo") == "edicao":
        e = plano.get("edicao") or {}
        chave = [e.get("trechos"), e.get("destino")]
        if not e.get("trechos"):
            bloqueios.append("A edição não tem trechos.")
        lista = [e] if e else []
    else:
        cortes = plano.get("cortes") or []
        ids = [str(i) for i in (itens or [])]
        lista = [c for c in cortes if c.get("id") in ids and c.get("aprovado")] if ids else \
                [c for c in cortes if c.get("aprovado")]
        if not lista:
            bloqueios.append("Nenhum corte selecionado.")
        cfg = pipeline.cfg_do_lote(dados)        # 1.6.2: as regras do canal do lote (mesmo limiar da noite)
        longo_min = float(cfg.get("duracao_longa_min") or 66)
        exigidos = int(cfg.get("cortes_longos") or 0)
        n_longos = sum(1 for c in lista if float(c.get("duracao_estimada") or c.get("duracao") or 0) >= longo_min)
        if lista and n_longos < exigidos:
            avisos.append(f"Só {n_longos} dos {exigidos} cortes longos {'passa' if n_longos == 1 else 'passam'} de "
                          f"1 minuto (a regra do canal pede {exigidos}).")
        horarios = sorted(cfg.get("horarios") or ["09:00", "12:00", "15:00", "18:00", "21:00"])
        if lista and not so_fortes:
            for h in horarios:
                if not any(c.get("horario") == h for c in lista):
                    avisos.append(f"O horário das {h} ficou vazio. Use uma reserva.")
        for h in sorted({c.get("horario") for c in lista if c.get("horario")}):
            if sum(1 for c in lista if c.get("horario") == h) > 1:
                avisos.append(f"Dois cortes estão às {h}.")
        chave = sorted(([c.get("id"), c.get("horario"), c.get("trechos"), c.get("duracao_estimada")] for c in lista),
                       key=lambda x: str(x[0]))
    # 1.6.3 (A2): a prévia de verdade travou: a montagem pode travar também (aviso antes, com o caminho seguro)
    travadas = [c for c in lista if c.get("previa_travou")]
    if travadas and "+seguro" not in [str(i) for i in (itens or [])]:
        quem = "deste vídeo" if plano.get("modo") == "edicao" else "d" + pipeline.nomes_itens(travadas)
        avisos.append(f"A prévia {quem} travou. A montagem "
                      f"pode travar também (se travar, ela para em poucos minutos). Para evitar, use “Gerar no "
                      f"modo seguro”.")
    assinatura = hashlib.sha1(json.dumps(chave, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return {"bloqueios": bloqueios, "avisos": avisos, "assinatura": assinatura}


def _anotar_aviso(d: dict, lote: str, texto: str) -> None:
    """Aviso que fica na tela Hoje até a pessoa fechar (o sino recebe o evento também)."""
    d["avisos"] = [a for a in (d.get("avisos") or []) if a.get("lote") != lote][-9:]
    d["avisos"].append({"lote": lote, "nome": _nome(lote), "texto": texto, "quando": time.time()})


def fechar_aviso(lote: str) -> bool:
    with _Trava():
        d = _ler()
        antes = len(d.get("avisos") or [])
        d["avisos"] = [a for a in (d.get("avisos") or []) if a.get("lote") != lote]
        _gravar(d)
    return len(d["avisos"]) != antes


def agendar(lote: str, etapa: str, extra: list | None = None, conferencia: dict | None = None,
            gerar_depois: bool = False) -> dict:
    """Põe (ou atualiza) o lote na fila da noite. Análise: o lote passa a "agendado".
    1.6.2: gerar_depois (só com a análise) = "Analisar e gerar à noite": depois da análise, aprova sozinho os cortes
    da seleção padrão (noite_auto) e gera os vídeos na mesma noite."""
    from . import pipeline
    if etapa not in ETAPAS:
        raise ValueError("Etapa desconhecida.")
    if not _lote_existe(lote):
        raise ValueError("Lote não encontrado.")
    h = hora()
    with _Trava():
        d = _ler()
        antes = next((it for it in d["itens"] if it.get("lote") == lote), None)
        d["itens"] = [it for it in d["itens"] if it.get("lote") != lote]
        st = _status_lote(lote)
        novo = {"lote": lote, "etapa": etapa, "extra": [str(x) for x in (extra or [])], "criado": time.time(),
                "conferencia": conferencia or None, "gerar_depois": bool(gerar_depois and etapa == "analisar"),
                "status_antes": (antes or {}).get("status_antes") or
                                {k: st.get(k) for k in ("etapa", "progresso", "mensagem", "erro")}}
        d["itens"].append(novo)
        _gravar(d)
    if etapa == "analisar":
        pipeline.status(lote, "agendado", 0.0, f"Fila da noite: {'analisa e gera' if novo['gerar_depois'] else 'começa'} "
                                               f"{texto_inicio(datetime.now(), h)}")
    pipeline.evento("fila", "Na fila da noite", f"{_nome(lote)}: começa {texto_inicio(datetime.now(), h)}", lote)
    return novo


def _nome(lote: str) -> str:
    from . import pipeline
    return (pipeline.ler(lote, "lote.json", {}) or {}).get("nome") or lote


def remover(lote: str) -> dict | None:
    """Tira da fila sem mexer no status (quem chama decide). Devolve o item tirado."""
    with _Trava():
        d = _ler()
        tirado = next((it for it in d["itens"] if it.get("lote") == lote), None)
        if tirado is None:
            return None
        d["itens"] = [it for it in d["itens"] if it.get("lote") != lote]
        _gravar(d)
    return tirado


def cancelar(lote: str) -> bool:
    """Tira da fila e devolve o lote ao estado de antes (análise que nunca rodou: "parado", sem erro)."""
    from . import pipeline
    it = remover(lote)
    if it is None:
        return False
    if _status_lote(lote).get("etapa") == "agendado":
        ant = it.get("status_antes") or {}
        if ant.get("etapa") in ("revisao", "pronto", "erro"):
            pipeline.status(lote, ant["etapa"], float(ant.get("progresso") or 0), ant.get("mensagem") or "",
                            ant.get("erro") or "")
        else:
            pipeline.status(lote, "parado", 0.0, "Ainda não foi analisado. Clique em “Analisar agora” quando quiser.")
    return True


def _disparar(it: dict, noturno: bool = True) -> int:
    from . import pipeline
    lote, etapa = it["lote"], it["etapa"]
    pid = pipeline.iniciar_em_segundo_plano(etapa, lote, *it.get("extra", []), noite=noturno)
    if etapa == "renderizar":
        pipeline.status(lote, "renderizando", 0.0, "Começando a renderização (fila da noite)…", pid=pid)
    else:
        pipeline.status(lote, "na_fila", 0.0, "Começando (fila da noite)…", pid=pid)
    return pid


def comecar_agora(lote: str) -> int | None:
    """"Começar agora": tira da fila e dispara já (o modo PC leve ainda faz esperar a outra tarefa, se houver).
    1.6.2: fica anotado como "rodando" para o "Analisar e gerar" continuar na geração quando a análise terminar.
    Se outra tarefa da fila está rodando, este vai para o começo da fila (com "agora", fora da hora) e devolve None:
    não sobrescreve o "rodando" (senão o fim da primeira nunca seria tratado)."""
    from . import pipeline
    with _Trava():
        d = _ler()
        rod = d.get("rodando")
        if rod and rod.get("lote") != lote and pipeline.processo_vivo(rod.get("pid"), rod.get("criado")):
            it = next((x for x in d["itens"] if x.get("lote") == lote), None)
            if it is None:
                return None
            d["itens"] = [it] + [x for x in d["itens"] if x is not it]
            it["agora"] = True
            _gravar(d)
            return None
    it = remover(lote)
    if it is None or not _lote_existe(lote):
        return None
    pid = _disparar(it, noturno=False)
    if it.get("gerar_depois") or it.get("relatar"):
        with _Trava():
            d = _ler()
            d["rodando"] = {"lote": lote, "pid": pid, "criado": pipeline._criado(pid), "etapa": it["etapa"],
                            "gerar_depois": bool(it.get("gerar_depois")), "relatar": True, "item": it, "agora": True}
            _relatorio(d)
            _gravar(d)
    return pid


def _algum_ativo() -> bool:
    """Tem lote analisando/gerando agora (processo vivo)?"""
    from . import pipeline
    if not config.LOTES.exists():
        return False
    for p in config.LOTES.glob("*/status.json"):
        try:
            st = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if st.get("etapa") in pipeline.ETAPAS_ATIVAS and pipeline.processo_vivo(st.get("pid"), st.get("pid_criado")):
            return True
    return False


JANELA_CONTINUAR_H = 3     # "Analisar e gerar": a geração que vem logo depois da análise pode passar 3 h da janela


def _janela_aberta(d: dict, agora: datetime, h: str, extra_h: float = 0) -> bool:
    if time.time() < float(d.get("agora_ate") or 0):        # "Continuar agora" depois de um reinício
        return True
    desde = (agora.hour * 60 + agora.minute - _min(h)) % 1440
    return desde < (JANELA_H + extra_h) * 60


def _relatorio(d: dict) -> dict:
    """"O que a noite fez" (tela Hoje): recomeça a cada noite nova."""
    r = d.get("relatorio") or {}
    if time.time() - float(r.get("quando") or 0) > 18 * 3600 or r.get("fechado"):
        r = {"quando": time.time(), "lotes": {}}
    d["relatorio"] = r
    return r


def _anotar_relatorio(d: dict, lote: str, **campos) -> None:
    r = _relatorio(d)
    it = r["lotes"].setdefault(lote, {"lote": lote, "nome": _nome(lote)})
    it.update(campos)
    r["quando"] = time.time()


def _resumo_render(lote: str) -> dict:
    """Depois de gerar: quantos ficaram prontos, os que falharam (e por quê) e os que pedem uma olhada."""
    from pathlib import Path
    from . import pipeline
    plano = pipeline.ler(lote, "plano.json", {}) or {}
    itens = [plano["edicao"]] if plano.get("modo") == "edicao" and plano.get("edicao") else \
        [c for c in plano.get("cortes") or [] if c.get("aprovado")]
    feitos, falhas, conferir = [], [], []
    for c in itens:
        nome = c.get("titulo") or c.get("titulo_gancho") or c.get("id") or "vídeo"
        if c.get("erro_render"):
            falhas.append({"id": c.get("id"), "titulo": nome, "motivo": str(c["erro_render"])[:200],
                           # 1.6.3: o vídeo de antes continua pronto (só a nova tentativa falhou)
                           "mantido": bool(c.get("erro_render_mantido") and c.get("arquivo")
                                           and Path(c["arquivo"]).exists())})
        elif c.get("arquivo") and Path(c["arquivo"]).exists():
            feitos.append(c.get("id"))
            if c.get("aprovado_pelo_app"):
                conferir.append({"id": c.get("id"), "titulo": nome, "motivo": "aprovado pelo app"})
    for c in plano.get("cortes") or []:
        if c.get("fora_da_noite"):
            conferir.append({"id": c.get("id"), "titulo": c.get("titulo") or c.get("id"),
                             "motivo": f"ficou de fora: {c['fora_da_noite']}"})
    return {"feitos": len(feitos), "falhas": falhas, "conferir": conferir[:12]}


def _ao_terminar(d: dict, rod: dict) -> None:
    """O que rodava terminou (ou o processo morreu). Análise com "gerar depois": aprova e põe a geração no começo
    da fila. Geração: anota no "O que a noite fez"."""
    from . import pipeline
    lote = rod.get("lote") or ""
    if not _lote_existe(lote):
        return
    st = pipeline.status_real(lote)
    if rod.get("etapa") == "renderizar":
        if not rod.get("relatar"):
            return
        r = _resumo_render(lote)
        _anotar_relatorio(d, lote, etapa="gerou" if st.get("etapa") == "pronto" else "erro", **r,
                          erro=(st.get("erro") or "")[:240] if st.get("etapa") == "erro" else "")
        txt = f"{_nome(lote)}: {r['feitos']} {'vídeo pronto' if r['feitos'] == 1 else 'vídeos prontos'}"
        if r["falhas"]:
            txt += f", {len(r['falhas'])} com problema"
        pipeline.evento("fila", "A noite gerou os vídeos", txt + ". Aprovados pelo app: confira antes de postar.",
                        lote, "erro" if r["falhas"] else "ok")
        return
    if not rod.get("gerar_depois"):
        return
    if st.get("etapa") != "revisao":
        texto = ("A análise não terminou: " + (st.get("erro") or st.get("mensagem") or "parou no meio.")).strip()
        _anotar_relatorio(d, lote, etapa="erro", feitos=0, falhas=[], conferir=[], erro=texto[:240])
        _anotar_aviso(d, lote, texto + " Os vídeos não foram gerados.")
        pipeline.evento("fila", "Fila da noite: não gerou", f"{_nome(lote)}: {texto}", lote, "erro")
        return
    from . import noite_auto
    try:
        esc = noite_auto.aprovar(lote)
    except Exception as e:  # noqa: BLE001
        esc = {"ok": False, "bloqueio": f"Não deu para escolher os cortes ({type(e).__name__}).", "fora": {}}
    bloqueios = [esc["bloqueio"]] if not esc.get("ok") else []
    if not bloqueios:
        try:
            conf = conferir_render(lote, None, False)
        except Exception as e:  # noqa: BLE001
            conf = {"bloqueios": [f"Não deu para conferir os cortes ({e})."], "avisos": [], "assinatura": ""}
        bloqueios = conf["bloqueios"]
    if bloqueios:
        texto = "Analisou, mas não gerou: " + " ".join(bloqueios)
        _anotar_relatorio(d, lote, etapa="so_analisou", feitos=0, falhas=[],
                          conferir=[{"id": k, "titulo": k, "motivo": f"ficou de fora: {v}"}
                                    for k, v in (esc.get("fora") or {}).items()], erro=texto[:300])
        _anotar_aviso(d, lote, texto)
        pipeline.evento("fila", "Fila da noite: só analisou", f"{_nome(lote)}: {texto}", lote, "erro")
        return
    d["itens"].insert(0, {"lote": lote, "etapa": "renderizar", "extra": [], "criado": time.time(),
                          "conferencia": {"assinatura": conf["assinatura"], "avisos_aceitos": conf["avisos"],
                                          "so_fortes": False},
                          "continuacao": True, "relatar": True, "status_antes": None, "agora": bool(rod.get("agora"))})
    pipeline.evento("fila", "Fila da noite: cortes escolhidos pelo app",
                    f"{_nome(lote)}: {len(esc.get('ids') or [])} cortes. Gerando os vídeos.", lote)


def processar(agora: datetime | None = None) -> str | None:
    """Chamado a cada ~20 s pelo servidor. Na janela da noite, dispara o próximo da fila se nada pesado estiver
    rodando. Devolve o lote disparado (ou None)."""
    from . import pipeline
    agora = agora or datetime.now()
    h = hora()
    with _Trava():
        d = _ler()
        rod = d.get("rodando")
        if rod and pipeline.processo_vivo(rod.get("pid"), rod.get("criado")):
            if _marcar_visto(d):
                _gravar(d)
            return None
        mudou = bool(rod)
        d["rodando"] = None
        if rod:
            try:
                _ao_terminar(d, rod)
            except Exception as e:  # noqa: BLE001
                print(f"[fila da noite] depois de {rod.get('lote')}: {e}", flush=True)
        validos = []
        for it in d["itens"]:
            if not _lote_existe(it.get("lote", "")) or it.get("etapa") not in ETAPAS:
                mudou = True
                continue
            validos.append(it)
        d["itens"] = validos
        mudou = _marcar_visto(d) or mudou
        ret = d.get("retomar") or {}
        if ret.get("auto_em"):
            if time.time() < float(ret["auto_em"]):          # contagem na tela: espera a resposta
                if mudou:
                    _gravar(d)
                return None
            d.pop("retomar", None)                           # ninguém respondeu: continua sozinho
            mudou = True
        if time.time() < float(d.get("pausa_ate") or 0):
            if mudou:
                _gravar(d)
            return None
        prox = validos[0] if validos else None
        aberta = prox is not None and (bool(prox.get("agora")) or
                                       _janela_aberta(d, agora, h, JANELA_CONTINUAR_H if prox.get("continuacao") else 0))
        if not validos or not aberta or _algum_ativo():
            if mudou:
                _gravar(d)
            return None
        it = d["itens"].pop(0)
        d.pop("retomar", None)                   # a fila voltou a andar: a pergunta não vale mais
        if it["etapa"] == "renderizar":          # os cortes podem ter mudado depois de entrar na fila: confere de novo
            conf = it.get("conferencia") or {}
            try:
                r = conferir_render(it["lote"], it.get("extra"), bool(conf.get("so_fortes")))
            except Exception as e:  # noqa: BLE001
                r = {"bloqueios": [f"Não deu para conferir os cortes ({e})."], "avisos": [], "assinatura": ""}
            if r["bloqueios"]:
                texto = "Não gerou à noite: " + " ".join(r["bloqueios"]) + " Ajuste o lote e gere de novo."
                _anotar_aviso(d, it["lote"], texto)
                _anotar_relatorio(d, it["lote"], etapa="erro", feitos=0, falhas=[], conferir=[], erro=texto[:300])
                _gravar(d)
                pipeline.evento("fila", "Fila da noite: não gerou", f"{_nome(it['lote'])}: {texto}", it["lote"], "erro")
                return None
            novos = [a for a in r["avisos"] if a not in (conf.get("avisos_aceitos") or [])]
            if novos and r["assinatura"] != conf.get("assinatura"):
                pipeline.evento("fila", "Fila da noite: os cortes mudaram",
                                f"{_nome(it['lote'])}: gerou mesmo assim. " + " ".join(novos), it["lote"], "info")
        noturno = not it.get("agora") and not (time.time() < float(d.get("agora_ate") or 0) and not na_janela(agora, h))
        if _vigia["parar"].is_set() and threading.current_thread() is _vigia["th"]:
            return None                          # 1.6.3: a fila foi parada (atualização): não dispara (nem grava)
        try:
            pid = _disparar(it, noturno=noturno)
        except Exception as e:  # noqa: BLE001  (não trava a fila: o lote fica com erro e o próximo segue)
            pipeline.status(it["lote"], "erro", 0.0, "Não deu para começar", str(e)[:300])
            _gravar(d)
            return None
        d["rodando"] = {"lote": it["lote"], "pid": pid, "criado": pipeline._criado(pid), "etapa": it["etapa"],
                        "gerar_depois": bool(it.get("gerar_depois")),
                        "relatar": bool(it.get("relatar") or it.get("gerar_depois")), "item": it,
                        "agora": not noturno}
        if it.get("gerar_depois"):
            _relatorio(d)
        _gravar(d)
    pipeline.evento("fila", "Fila da noite começou", _nome(it["lote"]), it["lote"])
    return it["lote"]


# ---------------------------------------------------------------- 1.6.2: o app ficou fechado na hora da fila
VISTO_S = 300                # o app grava "estava aberto" a cada 5 min (só com coisa na fila)
CONTAGEM_S = 60              # aberto pelo Windows na hora da fila: continua sozinho depois desta contagem
ABERTO_AO_LIGAR = False      # inicio.py liga com --ao-ligar (atalho da pasta Inicializar)


def _marcar_visto(d: dict) -> bool:
    if not d.get("itens") and not d.get("rodando"):
        return False
    if time.time() - float(d.get("visto") or 0) < VISTO_S:
        return False
    d["visto"] = time.time()
    return True


def perdeu_janela(desde: float, ate: float, h: str) -> float:
    """Minutos da janela da noite que passaram com o app fechado entre `desde` e `ate` (timestamps)."""
    if not desde or ate <= desde:
        return 0.0
    ini, fim = datetime.fromtimestamp(desde), datetime.fromtimestamp(ate)
    total = 0.0
    dia = (ini - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    while dia <= fim:
        a = dia.replace(hour=_min(h) // 60, minute=_min(h) % 60)
        b = a + timedelta(hours=JANELA_H)
        x, y = max(a, ini), min(b, fim)
        if y > x:
            total += (y - x).total_seconds() / 60
        dia += timedelta(days=1)
    return total


def checar_retomar(agora: datetime | None = None, ao_ligar: bool | None = None) -> dict | None:
    """Ao abrir o app: a fila da noite não terminou porque o app ficou fechado (ou o PC reiniciou) na hora dela?
    O que estava rodando e morreu volta para o começo da fila. Grava d["retomar"] para a tela perguntar
    "A fila da noite não terminou. Continuar agora?" (Agora / Hoje à noite)."""
    from . import pipeline
    agora = agora or datetime.now()
    ao_ligar = ABERTO_AO_LIGAR if ao_ligar is None else ao_ligar
    h = hora()
    with _Trava():
        d = _ler()
        rod = d.get("rodando")
        voltou = False
        if rod and not pipeline.processo_vivo(rod.get("pid"), rod.get("criado")) and _lote_existe(rod.get("lote", "")):
            st = pipeline.ler(rod["lote"], "status.json", {}) or {}
            if st.get("etapa") in pipeline.ETAPAS_ATIVAS:          # morreu no meio: refaz desde o começo
                it = dict(rod.get("item") or {"lote": rod["lote"], "etapa": rod.get("etapa") or "analisar", "extra": []})
                if it["etapa"] == "analisar":
                    pipeline.status(rod["lote"], "agendado", 0.0, "Fila da noite: parou no meio (o PC desligou?)")
                d["itens"].insert(0, it)
                d["rodando"] = None
                voltou = True
        perdidos = perdeu_janela(float(d.get("visto") or 0), agora.timestamp(), h)
        pendentes = [it for it in d["itens"] if _lote_existe(it.get("lote", ""))]
        nomes = [_nome(it["lote"]) for it in pendentes][:6]
        if pendentes and (voltou or perdidos >= 5) and not na_janela(agora, h):
            d["retomar"] = {"desde": time.time(), "lotes": nomes}
        elif pendentes and ao_ligar and na_janela(agora, h):
            # aberto pelo Windows (PC reiniciou de madrugada) na hora da fila: contagem visível e continua sozinho
            d["retomar"] = {"desde": time.time(), "lotes": nomes, "auto_em": time.time() + CONTAGEM_S}
        d["visto"] = time.time()
        _gravar(d)
        return d.get("retomar")


def retomar(quando: str) -> dict:
    """"Agora": a fila roda já (como se fosse a hora da noite) por até 6 h. "noite": espera a hora de sempre."""
    if quando not in ("agora", "noite"):
        raise ValueError("Escolha agora ou noite.")
    with _Trava():
        d = _ler()
        antes = d.pop("retomar", None) or {}
        if quando == "agora":
            d.pop("pausa_ate", None)
        if quando == "agora" and d["itens"]:
            d["agora_ate"] = time.time() + JANELA_H * 3600
        elif quando == "noite" and antes.get("auto_em"):     # "Hoje à noite" na contagem: não roda nesta janela
            d["pausa_ate"] = time.time() + JANELA_H * 3600
        _gravar(d)
    return para_tela()


def fechar_relatorio() -> None:
    with _Trava():
        d = _ler()
        if d.get("relatorio"):
            d["relatorio"]["fechado"] = True
        _gravar(d)


def tem_pendentes() -> bool:
    return bool(_ler()["itens"])


def para_tela(agora: datetime | None = None) -> dict:
    agora = agora or datetime.now()
    h = hora()
    d = _ler()
    itens = []
    for n, it in enumerate(it for it in d["itens"] if _lote_existe(it.get("lote", ""))):
        itens.append({"lote": it["lote"], "nome": _nome(it["lote"]), "etapa": it["etapa"], "posicao": n + 1,
                      "n_itens": len(it.get("extra") or []), "gerar_depois": bool(it.get("gerar_depois"))})
    avisos = [a for a in (d.get("avisos") or []) if _lote_existe(a.get("lote", ""))]
    rel = d.get("relatorio") or {}
    relatorio = None
    if rel.get("lotes") and not rel.get("fechado") and time.time() - float(rel.get("quando") or 0) < 30 * 3600:
        relatorio = {"quando": rel.get("quando"), "lotes": [x for x in rel["lotes"].values()
                                                            if _lote_existe(x.get("lote", ""))]}
    return {"hora": h, "comeca": texto_inicio(agora, h), "na_janela": na_janela(agora, h), "itens": itens,
            "rodando": (d.get("rodando") or {}).get("lote"), "avisos": avisos, "relatorio": relatorio,
            "retomar": d.get("retomar"), "agora": time.time() < float(d.get("agora_ate") or 0)}


def resumo_lote(lote: str, agora: datetime | None = None) -> dict | None:
    """{etapa, hora, comeca, posicao} se o lote está na fila (para a lista de lotes e a página do lote)."""
    d = _ler()
    for n, it in enumerate(d["itens"]):
        if it.get("lote") == lote:
            h = hora()
            return {"etapa": it["etapa"], "hora": h, "comeca": texto_inicio(agora or datetime.now(), h),
                    "posicao": n + 1, "gerar_depois": bool(it.get("gerar_depois"))}
    return None


# ---------------------------------------------------------------- vigia (thread do servidor)
_vigia = {"th": None, "parar": threading.Event()}


def iniciar_vigia(intervalo: float = 20.0) -> None:
    if _vigia["th"] is not None and _vigia["th"].is_alive():
        if not _vigia["parar"].is_set():
            return
        _vigia["th"].join(timeout=5)              # parado agora há pouco (atualização que não começou)
        if _vigia["th"].is_alive():
            # 1.6.3: a volta em andamento ainda não terminou: a mesma thread continua (desmarca o "parar"); criar
            # outra deixaria duas filas disparando ao mesmo tempo
            _vigia["parar"].clear()
            # ...mas ela pode ter visto o "parar" um instante antes do clear() e estar saindo: se morrer em até
            # ~1 s, cria outra (senão a fila da noite ficaria sem vigia até reabrir o app)
            _vigia["th"].join(timeout=1.0)
            if _vigia["th"].is_alive():
                return
    _vigia["parar"].clear()

    def laco():
        # Com lote esperando a noite, o Windows não pode dormir (senão a fila nunca começa); o pedido vale enquanto
        # esta thread pedir (SetThreadExecutionState é por thread) e sai quando a fila esvazia.
        from . import midia
        acordado = False
        try:
            checar_retomar()
        except Exception as e:  # noqa: BLE001
            print(f"[fila da noite] conferir ao abrir: {e}", flush=True)
        while not _vigia["parar"].wait(intervalo):
            try:
                processar()
                pendente = tem_pendentes()
                if pendente and not acordado:
                    acordado = midia.manter_acordado()
                elif not pendente and acordado:
                    midia.liberar_sono()
                    acordado = False
            except Exception as e:  # noqa: BLE001
                print(f"[fila da noite] {e}", flush=True)
    _vigia["th"] = threading.Thread(target=laco, name="fila_noite", daemon=True)
    _vigia["th"].start()


def parar_vigia(espera: float = 60.0) -> bool:
    """Para a fila da noite e ESPERA a volta em andamento terminar (1.6.3): sem isso, um disparo que já tinha
    começado podia abrir um render no meio da atualização. Devolve True se a thread parou dentro da espera."""
    _vigia["parar"].set()
    th = _vigia["th"]
    if th is None or th is threading.current_thread():
        return True
    th.join(timeout=espera)
    return not th.is_alive()
