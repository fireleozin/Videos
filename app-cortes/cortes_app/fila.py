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
    else:
        cortes = plano.get("cortes") or []
        ids = [str(i) for i in (itens or [])]
        lista = [c for c in cortes if c.get("id") in ids and c.get("aprovado")] if ids else \
                [c for c in cortes if c.get("aprovado")]
        if not lista:
            bloqueios.append("Nenhum corte selecionado.")
        cfg = config.carregar()
        longo_min = float(cfg.get("duracao_longa_min") or 62)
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


def agendar(lote: str, etapa: str, extra: list | None = None, conferencia: dict | None = None) -> dict:
    """Põe (ou atualiza) o lote na fila da noite. Análise: o lote passa a "agendado"."""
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
                "conferencia": conferencia or None,
                "status_antes": (antes or {}).get("status_antes") or
                                {k: st.get(k) for k in ("etapa", "progresso", "mensagem", "erro")}}
        d["itens"].append(novo)
        _gravar(d)
    if etapa == "analisar":
        pipeline.status(lote, "agendado", 0.0, f"Fila da noite: começa {texto_inicio(datetime.now(), h)}")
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
    """Tira da fila e devolve o lote ao estado de antes (análise que nunca rodou: erro com "tentar de novo")."""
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
            pipeline.status(lote, "erro", 0.0, "Tirado da fila da noite",
                            "Você tirou este lote da fila da noite. Clique em tentar de novo quando quiser analisar.")
    return True


def _disparar(it: dict) -> int:
    from . import pipeline
    lote, etapa = it["lote"], it["etapa"]
    pid = pipeline.iniciar_em_segundo_plano(etapa, lote, *it.get("extra", []))
    if etapa == "renderizar":
        pipeline.status(lote, "renderizando", 0.0, "Começando a renderização (fila da noite)…", pid=pid)
    else:
        pipeline.status(lote, "na_fila", 0.0, "Começando (fila da noite)…", pid=pid)
    return pid


def comecar_agora(lote: str) -> int | None:
    """"Começar agora": tira da fila e dispara já (o modo PC leve ainda faz esperar a outra tarefa, se houver)."""
    it = remover(lote)
    if it is None or not _lote_existe(lote):
        return None
    return _disparar(it)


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
            return None
        mudou = bool(rod)
        d["rodando"] = None
        validos = []
        for it in d["itens"]:
            if not _lote_existe(it.get("lote", "")) or it.get("etapa") not in ETAPAS:
                mudou = True
                continue
            validos.append(it)
        d["itens"] = validos
        if not validos or not na_janela(agora, h) or _algum_ativo():
            if mudou:
                _gravar(d)
            return None
        it = d["itens"].pop(0)
        if it["etapa"] == "renderizar":          # os cortes podem ter mudado depois de entrar na fila: confere de novo
            conf = it.get("conferencia") or {}
            try:
                r = conferir_render(it["lote"], it.get("extra"), bool(conf.get("so_fortes")))
            except Exception as e:  # noqa: BLE001
                r = {"bloqueios": [f"Não deu para conferir os cortes ({e})."], "avisos": [], "assinatura": ""}
            if r["bloqueios"]:
                texto = "Não gerou à noite: " + " ".join(r["bloqueios"]) + " Ajuste o lote e gere de novo."
                _anotar_aviso(d, it["lote"], texto)
                _gravar(d)
                pipeline.evento("fila", "Fila da noite: não gerou", f"{_nome(it['lote'])}: {texto}", it["lote"], "erro")
                return None
            novos = [a for a in r["avisos"] if a not in (conf.get("avisos_aceitos") or [])]
            if novos and r["assinatura"] != conf.get("assinatura"):
                pipeline.evento("fila", "Fila da noite: os cortes mudaram",
                                f"{_nome(it['lote'])}: gerou mesmo assim. " + " ".join(novos), it["lote"], "info")
        try:
            pid = _disparar(it)
        except Exception as e:  # noqa: BLE001  (não trava a fila: o lote fica com erro e o próximo segue)
            pipeline.status(it["lote"], "erro", 0.0, "Não deu para começar", str(e)[:300])
            _gravar(d)
            return None
        d["rodando"] = {"lote": it["lote"], "pid": pid, "criado": pipeline._criado(pid)}
        _gravar(d)
    pipeline.evento("fila", "Fila da noite começou", _nome(it["lote"]), it["lote"])
    return it["lote"]


def tem_pendentes() -> bool:
    return bool(_ler()["itens"])


def para_tela(agora: datetime | None = None) -> dict:
    agora = agora or datetime.now()
    h = hora()
    d = _ler()
    itens = []
    for n, it in enumerate(it for it in d["itens"] if _lote_existe(it.get("lote", ""))):
        itens.append({"lote": it["lote"], "nome": _nome(it["lote"]), "etapa": it["etapa"], "posicao": n + 1,
                      "n_itens": len(it.get("extra") or [])})
    avisos = [a for a in (d.get("avisos") or []) if _lote_existe(a.get("lote", ""))]
    return {"hora": h, "comeca": texto_inicio(agora, h), "na_janela": na_janela(agora, h), "itens": itens,
            "rodando": (d.get("rodando") or {}).get("lote"), "avisos": avisos}


def resumo_lote(lote: str, agora: datetime | None = None) -> dict | None:
    """{etapa, hora, comeca, posicao} se o lote está na fila (para a lista de lotes e a página do lote)."""
    d = _ler()
    for n, it in enumerate(d["itens"]):
        if it.get("lote") == lote:
            h = hora()
            return {"etapa": it["etapa"], "hora": h, "comeca": texto_inicio(agora or datetime.now(), h),
                    "posicao": n + 1}
    return None


# ---------------------------------------------------------------- vigia (thread do servidor)
_vigia = {"th": None, "parar": threading.Event()}


def iniciar_vigia(intervalo: float = 20.0) -> None:
    if _vigia["th"] is not None and _vigia["th"].is_alive():
        return
    _vigia["parar"].clear()

    def laco():
        # Com lote esperando a noite, o Windows não pode dormir (senão a fila nunca começa); o pedido vale enquanto
        # esta thread pedir (SetThreadExecutionState é por thread) e sai quando a fila esvazia.
        from . import midia
        acordado = False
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


def parar_vigia() -> None:
    _vigia["parar"].set()
