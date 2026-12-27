"""A fila de postagens. Regra número um: nunca postar duas vezes. O passo sem volta (publicar) só acontece depois de gravado, nas duas cópias da fila,
que ia acontecer; se a resposta se perder (internet, queda de luz, app fechado), o app PERGUNTA à rede antes de qualquer coisa e, se ela não souber
dizer, para e pergunta à pessoa.

Estados: aguardando > enviando > processando > pronto > publicando > publicado. Fora do caminho: duvida, parado, cancelado."""
from __future__ import annotations

import contextlib
import hashlib
import json
import threading
import uuid
from datetime import datetime
from pathlib import Path

from .. import config, midia, segredos
from . import base, contas, copia_envio, meta

PREPARAR_ANTES_S = 40 * 60       # o vídeo preparado vale 24 h; 40 min dão folga para internet lenta e para o Instagram processar
ACORDADO_S = 16 * 3600            # com post marcado para as próximas horas, o Windows não suspende sozinho
ATRASO_MAX_S = 90 * 60           # PC desligado na hora: até aqui posta assim que ligar; depois, pergunta
VALE_S = 23 * 3600
ESPERAS = (60, 180, 600, 1800, 3600)
VIVOS = ("aguardando", "enviando", "processando", "pronto", "publicando", "duvida", "parado")
MAX_LEGENDA, MAX_TAGS, MAX_ARROBAS = 2200, 30, 20

_parar = threading.Event()
_acorda = threading.Event()
_thread: threading.Thread | None = None
_agora_enviando: dict = {}        # id -> 0..1, só para a tela
_ao_publicar = None


def _arq() -> Path:
    return base.pasta() / "postagens.json"


def _ler() -> dict:
    return base.ler_firme(_arq(), {"versao": 1, "itens": []})


@contextlib.contextmanager
def _mudando():
    """Ler-alterar-gravar a fila, também entre processos (o app novo e o antigo durante uma atualização). Sem a trava, não mexe."""
    with base.TRAVA, config.trava(_arq()) as tr:
        if not tr.minha:
            raise base.ErroRede("A fila de postagens está ocupada. Tente de novo.", "passa")
        yield


def listar(canal: str = "") -> list:
    with base.TRAVA:
        itens = _ler()["itens"]
    return [{**{k: v for k, v in i.items() if k not in ("arquivo", "resumo", "envio")}, "progresso": _agora_enviando.get(i["id"])}
            for i in itens if not canal or i["canal"] == canal]


def _mexer(ident: str, de: tuple | None = None, **muda) -> dict | None:
    """Muda um post e grava as duas cópias. `de`: só se ele ainda estiver num destes estados (a pessoa pode ter cancelado no meio)."""
    with _mudando():
        d = _ler()
        i = next((x for x in d["itens"] if x["id"] == ident), None)
        if i is None or (de and i["estado"] not in de):
            return None
        if "estado" in muda and muda["estado"] != i["estado"]:
            i["historico"] = (i.get("historico") or [])[-30:] + [[round(base.agora()), muda["estado"]]]
        i.update(muda)
        base.gravar_firme(_arq(), d)
        return dict(i)


def _impressao(arq: Path) -> dict:
    st = arq.stat()
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        while b := f.read(1024 * 1024):
            h.update(b)
    return {"caminho": str(arq), "tamanho": st.st_size, "mtime": st.st_mtime_ns, "sha256": h.hexdigest()}


def _resumo(i: dict) -> str:
    return hashlib.sha256(json.dumps([i["rede"], i["conta"], i["legenda"], i["quando"], i["arquivo"]["sha256"]], ensure_ascii=False).encode()).hexdigest()


def conferir_texto(legenda: str) -> list:
    out = []
    if len(legenda) > MAX_LEGENDA:
        out.append(f"O texto tem {len(legenda)} letras; o Instagram aceita {MAX_LEGENDA}.")
    if legenda.count("#") > MAX_TAGS:
        out.append(f"São {legenda.count('#')} hashtags; o Instagram aceita {MAX_TAGS}.")
    if legenda.count("@") > MAX_ARROBAS:
        out.append(f"São {legenda.count('@')} perfis marcados; o Instagram aceita {MAX_ARROBAS}.")
    return out


def aprovar(canal: str, lote: str, item: str, versao: str, arquivo: str, titulo: str, legenda: str, quando: float) -> dict:
    """A pessoa aprovou ESTE vídeo, com ESTE texto, NESTA conta e NESTA hora. `quando` 0 = agora."""
    conta = contas.estado(canal)
    if not conta or conta.get("recusada"):
        raise base.ErroRede("Conecte o Instagram antes.", "conta")
    legenda = legenda.strip()
    if problemas := conferir_texto(legenda):
        raise base.ErroRede(problemas[0])
    agora = base.agora()
    quando = float(quando or agora)
    if quando < agora - 300:
        raise base.ErroRede("Esse horário já passou. Escolha outro ou poste agora.")
    if quando > agora + 60 * 86400:
        raise base.ErroRede("Escolha uma data de até 60 dias.")
    arq = Path(arquivo)
    if not arq.is_file():
        raise base.ErroRede("O vídeo pronto não está mais no lugar dele. Gere de novo o lote.", "video")
    novo = {"id": "p_" + uuid.uuid4().hex[:12], "rede": "instagram", "canal": canal, "conta": conta["conta"], "usuario": conta["usuario"], "lote": lote,
            "item_id": item, "versao": versao, "titulo": titulo, "legenda": legenda, "quando": quando, "arquivo": _impressao(arq), "estado": "aguardando",
            "aprovado_em": agora, "tentativas": 0, "proxima_em": 0, "envio": None, "erro": None, "url": None, "historico": [[round(agora), "aguardando"]]}
    novo["resumo"] = _resumo(novo)
    with _mudando():
        d = _ler()
        for x in d["itens"]:
            if (x["lote"], x["item_id"], x["versao"], x["rede"]) == (lote, item, versao, "instagram") and x["estado"] in (*VIVOS, "publicado"):
                raise base.ErroRede("Este vídeo já saiu no Instagram." if x["estado"] == "publicado" else "Este vídeo já está na fila do Instagram.")
        d["itens"] = [x for x in d["itens"] if x["estado"] in VIVOS] + [x for x in d["itens"] if x["estado"] not in VIVOS][-500:] + [novo]
        base.gravar_firme(_arq(), d)
    _acorda.set()
    return next(x for x in listar() if x["id"] == novo["id"])


def cancelar(ident: str) -> dict:
    i = _mexer(ident, ("aguardando", "enviando", "processando", "pronto", "parado"), estado="cancelado", erro=None)
    if i is None:
        raise base.ErroRede("Não dá mais para cancelar: o vídeo já está saindo ou já saiu. Confira no Instagram.")
    return i


def responder(ident: str, saiu: bool) -> dict:
    """A resposta da pessoa para "este vídeo apareceu no Instagram?"."""
    i = _mexer(ident, ("duvida",), estado="publicado" if saiu else "parado", erro=None if saiu else "Você disse que ele não saiu. Pode tentar de novo.",
               envio=None)
    if i is None:
        raise base.ErroRede("Este vídeo não está mais esperando resposta.")
    if saiu:
        _avisar(i)
    return i


def resolvido_a_mao(lote: str, item: str, saiu: bool, versao: str | None = None) -> str | None:
    """A pessoa marcou "Já postei" (vale para o vídeo nas duas versões) ou "Não vou postar" (só aquela versão): o agendamento sai da fila, senão o
    vídeo sairia duas vezes. "tarde" = já está saindo. Levanta ErroRede se não deu para tirar: quem chama não pode dizer que deu certo."""
    achou = None
    with _mudando():
        for i in _ler()["itens"]:
            if (i["lote"], i["item_id"]) != (lote, item) or i["estado"] not in VIVOS or (versao and i["versao"] != versao):
                continue
            if i["estado"] == "publicando":
                achou = "tarde"                              # não dá para segurar o que já foi pedido, mas dá para nunca pedir de novo
                _mexer(i["id"], decisao="ja_postei" if saiu else "desisti")
                continue
            if saiu:
                _mexer(i["id"], estado="publicado", a_mao=True, era=i["estado"], erro=None, envio=None)
            else:
                _mexer(i["id"], estado="cancelado", erro="Você tirou da fila de postagem.")
            achou = achou or "cancelado"
    return achou


def desmarcado_a_mao(lote: str, item: str) -> None:
    """Desfez o "Já postei": o vídeo pode ser aprovado de novo, a não ser que o app não soubesse se ele saiu (aí a pergunta volta)."""
    with _mudando():
        for i in _ler()["itens"]:
            if (i["lote"], i["item_id"]) == (lote, item) and i.get("decisao") == "ja_postei" and i["estado"] == "publicando":
                _mexer(i["id"], decisao=None)
            if (i["lote"], i["item_id"]) == (lote, item) and i["estado"] == "publicado" and i.get("a_mao"):
                _mexer(i["id"], estado="duvida" if i.get("era") == "duvida" else "cancelado", a_mao=False)


def tem_marcado() -> bool:
    """Há post esperando a hora: fechar a janela não encerra o app (como na fila da noite)."""
    with base.TRAVA:
        return any(i["estado"] in ("aguardando", "enviando", "processando", "pronto", "publicando") for i in _ler()["itens"])


def segurar_acordado() -> bool:
    agora = base.agora()
    with base.TRAVA:
        return any(i["estado"] in ("aguardando", "enviando", "processando", "pronto", "publicando") and i["quando"] < agora + ACORDADO_S
                   for i in _ler()["itens"])


def tentar_de_novo(ident: str) -> dict:
    """Só para quem está parado (nunca para quem está em dúvida). Posta assim que ficar pronto, ou na hora marcada se ela ainda não passou."""
    i = _mexer(ident, ("parado",), estado="aguardando", tentativas=0, proxima_em=0, envio=None, erro=None, atrasado_ok=True)
    if i is None:
        raise base.ErroRede("Este vídeo não está parado.")
    _acorda.set()
    return i


def _avisar(i: dict) -> None:
    if _ao_publicar:
        try:
            _ao_publicar(i)
        except Exception as e:  # noqa: BLE001
            print(f"[redes] não marquei como postado: {type(e).__name__}", flush=True)       # o post saiu; a marca na tela é o de menos


def _falhou(i: dict, e: base.ErroRede, volta: str) -> None:
    n = int(i.get("tentativas") or 0)
    if e.tipo == "conta":
        with contextlib.suppress(segredos.ErroSegredos):               # a marca na tela é o de menos; o post já fica parado com o motivo
            contas.recusou(i["canal"], i["conta"])
    if e.tipo in ("passa", "limite") and n < len(ESPERAS):
        _mexer(i["id"], (i["estado"],), estado=volta, perguntas=0, tentativas=n + 1, proxima_em=base.agora() + (3600 if e.tipo == "limite" else ESPERAS[n]), erro=str(e))
    else:
        _mexer(i["id"], (i["estado"],), estado="parado", erro=str(e))


def _publicado(i: dict, post: str | None, url: str | None) -> None:
    j = _mexer(i["id"], ("publicando",), estado="publicado", post=post, url=url, erro=None, publicado_em=base.agora(), envio=None)
    if j:
        _avisar(j)


def _encerrar_na_duvida(i: dict, porque: str) -> None:
    if _decisao(i) == "ja_postei":
        _mexer(i["id"], ("publicando",), estado="publicado", a_mao=True, era="duvida", erro=None)
    else:
        _mexer(i["id"], ("publicando",), estado="duvida", erro=porque)


def _decisao(i: dict) -> str | None:
    """O que a pessoa disse ENQUANTO o app conferia (lido agora: `i` pode ser de antes do clique)."""
    return next((x.get("decisao") for x in _ler()["itens"] if x["id"] == i["id"]), None)


def _nao_saiu(i: dict) -> None:
    """A rede confirmou, várias vezes, que o vídeo não foi publicado. Só aqui dá para seguir em frente."""
    with _mudando():                       # nenhum clique entra entre olhar a decisão e devolver para a fila
        d = _decisao(i)
        if d:
            _mexer(i["id"], ("publicando",), envio=None, **({"estado": "publicado", "a_mao": True, "era": "cancelado", "erro": None} if d == "ja_postei"
                                                           else {"estado": "cancelado", "erro": "Você tirou da fila de postagem."}))
            return
        _devolver(i)


def _devolver(i: dict) -> None:
    e = base.ErroRede(i.get("recusa") or "O Instagram não publicou o vídeo.", i.get("recusa_tipo") or "passa")
    _falhou({**i, "perguntas": 0}, e, "pronto")


def _descobrir(i: dict) -> None:
    """Estava "publicando" e a resposta não veio, ou veio com erro (a rede pode publicar e MESMO ASSIM responder erro). Pergunta; NUNCA manda
    publicar de novo sem prova de que não saiu."""
    n = int(i.get("perguntas") or 0)
    try:
        chave = contas.com_chave(i["canal"], i["conta"])
        s = meta.situacao(i["envio"], chave)
        achou = meta.procurar(i["conta"], chave, i["legenda"], i["publicando_em"], {x.get("post") for x in listar()})
    except base.ErroRede as e:
        if e.tipo in ("passa", "limite") and n < 12:
            _mexer(i["id"], ("publicando",), perguntas=n + 1, proxima_em=base.agora() + 120, erro="Conferindo no Instagram se este vídeo saiu…")
        else:
            _encerrar_na_duvida(i, str(e))
        return
    n_nao = int(i.get("negativas") or 0)
    if s == "publicado":
        _publicado(i, (achou or {}).get("id"), (achou or {}).get("url"))
    elif s == "pronto" and not achou and n_nao >= 3:    # quatro confirmações, com minutos entre elas: não saiu (falta de resposta não conta)
        _nao_saiu(i)
    elif n >= (5 if achou else 12):                      # as duas respostas discordam (outro post com o mesmo texto?), ou ela não sabe dizer
        _encerrar_na_duvida(i, "O Instagram não soube dizer se este vídeo saiu.")
    else:
        _mexer(i["id"], ("publicando",), perguntas=n + 1, negativas=n_nao + 1 if s == "pronto" and not achou else 0, proxima_em=base.agora() + 120, erro="Conferindo no Instagram se este vídeo saiu…")


def _passo(i: dict) -> None:
    """UM passo de um post."""
    agora = base.agora()
    if i["estado"] == "publicando":
        return _descobrir(i)
    try:
        if agora > i["quando"] + ATRASO_MAX_S and not i.get("atrasado_ok"):
            raise base.ErroRede("Passou da hora: o PC estava desligado ou sem internet. Quer postar agora?")
        if i["resumo"] != _resumo(i):
            raise base.ErroRede("Este post mudou depois de aprovado. Cancele e aprove de novo.")
        chave = contas.com_chave(i["canal"], i["conta"])
        if i["estado"] in ("aguardando", "enviando"):                 # "enviando" aqui = o app fechou no meio: o container antigo é abandonado (não aparece)
            arq = Path(i["arquivo"]["caminho"])
            if not arq.is_file() or _impressao(arq)["sha256"] != i["arquivo"]["sha256"]:
                raise base.ErroRede("O vídeo mudou ou saiu do lugar depois de aprovado. Cancele e aprove de novo.", "video")
            if (i := _mexer(i["id"], ("aguardando", "enviando"), estado="enviando", envio=None, erro=None)) is None:
                return
            copia, _d = copia_envio.preparar(arq)
            envio = meta.criar_envio(i["conta"], chave, i["legenda"])

            def parou() -> bool:
                return _parar.is_set() or _estado(i["id"]) != "enviando"
            try:
                meta.enviar(envio, chave, copia, progresso=lambda f: _agora_enviando.__setitem__(i["id"], round(f, 3)), parar=parou)
            finally:
                _agora_enviando.pop(i["id"], None)
            _mexer(i["id"], ("enviando",), estado="processando", envio=envio, enviado_em=base.agora(), proxima_em=base.agora() + 15)
        elif i["estado"] == "processando":
            s = meta.situacao(i["envio"], chave)
            if s == "pronto":
                _mexer(i["id"], ("processando",), estado="pronto", proxima_em=0, erro=None)
            elif s in ("recusado", "vencido"):
                raise base.ErroRede("O Instagram não aceitou este vídeo.", "video") if s == "recusado" else base.ErroRede("O envio venceu.", "passa")
            elif agora - i["enviado_em"] > 3 * 3600:
                raise base.ErroRede("O Instagram está demorando demais para preparar este vídeo.", "passa")
            else:
                _mexer(i["id"], ("processando",), proxima_em=agora + 30)
        elif i["estado"] == "pronto":
            if agora - i["enviado_em"] > VALE_S:
                raise base.ErroRede("O envio venceu.", "passa")
            # a partir daqui não tem volta: primeiro grava (nas duas cópias) que vai publicar, depois publica
            j = _mexer(i["id"], ("pronto",), estado="publicando", publicando_em=agora, perguntas=0, negativas=0, decisao=None, proxima_em=0)
            if j is None:
                return
            try:
                post = meta.publicar(j["conta"], chave, j["envio"])
            except Exception as e:  # noqa: BLE001 - qualquer erro aqui pode ter vindo DEPOIS de o vídeo sair: pergunta, não repete
                rede = isinstance(e, base.ErroRede)
                _mexer(j["id"], ("publicando",), proxima_em=base.agora() + 60, erro="Conferindo no Instagram se este vídeo saiu…",
                       recusa=str(e) if rede else None, recusa_tipo=e.tipo if rede else None)
                return
            url = None
            try:
                url = meta.link(post, chave)
            except base.ErroRede:
                pass                                                  # saiu; só falta o endereço
            _publicado(j, post, url)
    except base.ErroRede as e:
        _falhou(i, e, "aguardando" if i["estado"] != "processando" or "venceu" in str(e) else "processando")
    except Exception as e:  # noqa: BLE001 - um post com defeito não derruba a fila
        print(f"[redes] {type(e).__name__} no post {i['id']} ({i['estado']})", flush=True)
        if i["estado"] != "publicando":
            _mexer(i["id"], (i["estado"],), estado="parado", erro="Não deu para preparar este vídeo para o Instagram.")


def _estado(ident: str) -> str | None:
    with base.TRAVA:
        return next((x["estado"] for x in _ler()["itens"] if x["id"] == ident), None)


def _na_vez(i: dict, agora: float) -> bool:
    if agora < (i.get("proxima_em") or 0) < agora + 2 * 3600:         # mais que isso: o relógio do PC voltou; não congela a fila
        return False
    if i["estado"] in ("aguardando", "enviando", "processando"):
        return agora >= i["quando"] - PREPARAR_ANTES_S
    return i["estado"] == "publicando" or (i["estado"] == "pronto" and agora >= i["quando"])


def rodada() -> int:
    """Dá um passo em cada post que está na vez, o que sai antes primeiro. Publicar passa na frente de enviar."""
    with base.TRAVA:
        itens = _ler()["itens"]
    agora = base.agora()
    vez = sorted((i for i in itens if _na_vez(i, agora)), key=lambda i: (i["estado"] not in ("publicando", "pronto"), i["quando"]))
    for i in vez[:1]:
        _passo(i)
    return len(vez)


def ocupada() -> bool:
    """Um post está saindo agora (não atualizar nem desligar o app)."""
    try:
        with base.TRAVA:
            return any(i["estado"] in ("enviando", "publicando") for i in _ler()["itens"])
    except base.ErroRede:
        return False


def _laco() -> None:
    acordado = False
    while not _parar.is_set():
        try:
            if segurar_acordado() != acordado:                        # o pedido vale por thread: por isso é feito aqui
                acordado = not acordado
                (midia.manter_acordado if acordado else midia.liberar_sono)()
            if rodada() > 1:
                continue
        except base.ErroRede as e:
            print(f"[redes] {e}", flush=True)
            _parar.wait(60)
        except Exception as e:  # noqa: BLE001 - a fila nunca morre calada
            print(f"[redes] fila: {type(e).__name__}", flush=True)
            _parar.wait(60)
        _acorda.wait(10)
        _acorda.clear()


def iniciar(ao_publicar=None) -> None:
    global _thread, _ao_publicar
    _ao_publicar = ao_publicar
    if _thread and _thread.is_alive():
        return
    _parar.clear()
    _thread = threading.Thread(target=_laco, daemon=True, name="postagens")
    _thread.start()


def parar() -> None:
    _parar.set()
    _acorda.set()


def dia_e_hora(texto: str) -> float:
    """"2026-12-28T18:00" (hora deste PC) -> relógio."""
    try:
        return datetime.fromisoformat(texto).timestamp()
    except ValueError:
        raise base.ErroRede("Escolha o dia e a hora.") from None
