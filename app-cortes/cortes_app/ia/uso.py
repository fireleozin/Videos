"""Quanto a IA custa: tabela de preços, conta de cada chamada e o registro do mês (dados/uso_ia.json)."""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

from .. import config
from . import processo

# Preço por milhão de tokens (entrada, saída) em US$ — tabela pública da Anthropic (dez/2026)
PRECOS = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
NOMES_MODELOS = {"claude-opus-5-5": "Opus 5.5 (melhor)", "claude-sonnet-5-5": "Sonnet 5.5 (equilíbrio)",
                 "claude-haiku-5-5": "Haiku 5.5 (econômico)"}
# outros modelos que podem RESPONDER (reserva do servidor quando o escolhido recusa, escolha manual na config)
_OUTROS = {"claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0), "claude-sonnet-5": (2.0, 10.0),
           "claude-sonnet-4-6": (3.0, 15.0), "claude-haiku-4-5": (1.0, 5.0), "claude-fable-5-2": (8.0, 40.0)}
_FAMILIAS = {"claude-opus": (5.0, 25.0), "claude-sonnet": (3.0, 15.0), "claude-haiku": (1.0, 5.0),
             "claude-fable": (10.0, 50.0), "claude-mythos": (10.0, 50.0)}
# Haiku 5.5: pedido com MAIS de 100 mil tokens é cobrado inteiro na tabela de cima (conferido em 12/2026)
FAIXA_LONGA = {"claude-haiku-5-5": (100_000, (0.50, 2.50))}
# desconto do que é relido do cache (vezes o preço de entrada); gravar no cache (5 min) custa 1,25 vez
_RELIDO = {"claude-opus-5-5": 0.05, "claude-opus-5-6": 0.05, "claude-sonnet-5-5": 0.05, "claude-sonnet-5-6": 0.05}
GRAVAR_CACHE = 1.25
SEM_COBRANCA = ("assinatura", "local", "simulado")        # o resto conta no teto do mês


def _base(modelo: str) -> str:
    """"claude-haiku-5-5-20260101[1m]" -> "claude-haiku-5-5"."""
    return re.sub(r"(-\d{8})?(\[\w+\])?$", "", str(modelo or ""))


def preco(modelo: str, entrada: int = 0) -> tuple:
    """(entrada, saída) em US$ por milhão de tokens, para um pedido desse tamanho."""
    m = _base(modelo)
    if m in FAIXA_LONGA and entrada > FAIXA_LONGA[m][0]:
        return FAIXA_LONGA[m][1]
    if m in PRECOS or m in _OUTROS:
        return PRECOS.get(m) or _OUTROS[m]
    return next((v for k, v in _FAMILIAS.items() if m.startswith(k)), PRECOS["claude-opus-5-5"])


def custo(modelo: str, entrada: int, saida: int, relido: int = 0, escrita: int = 0) -> float:
    """US$ de uma chamada. `entrada` = tokens fora do cache; `relido` e `escrita` = lidos e gravados no cache."""
    pe, ps = preco(modelo, entrada + relido + escrita)
    cheios = entrada + relido * _RELIDO.get(_base(modelo), 0.1) + escrita * GRAVAR_CACHE
    return (cheios * pe + saida * ps) / 1e6


def tem_reserva(modelo: str) -> bool:
    """O servidor tenta outro modelo quando este recusa? (o Haiku não tem reserva: recusou, recusou)"""
    return not _base(modelo).startswith("claude-haiku")


RESERVA_MAIS_CARA = (5.0, 25.0)        # a reserva é escolhida pelo servidor e cobrada ALÉM da primeira tentativa


def custo_maximo(modelo: str, entrada: int, saida: int) -> float:
    """O pior caso de uma chamada: tudo gravado no cache, resposta no limite e, se houver, a reserva inteira também."""
    total = custo(modelo, 0, saida, escrita=entrada)
    if tem_reserva(modelo):
        total += (entrada * GRAVAR_CACHE * RESERVA_MAIS_CARA[0] + saida * RESERVA_MAIS_CARA[1]) / 1e6
    return total


# ------------------------------------------------------------------ registro do mês
def _arquivo_uso() -> Path:
    return config.DADOS / "uso_ia.json"


def _copia() -> Path:
    return config.DADOS / "uso_ia.copia.json"


def _reservas() -> Path:
    return config.DADOS / "uso_ia.reservas.json"


class _Trava:
    """Um de cada vez na conta do mês, entre linhas e entre processos. É a trava do sistema: some sozinha quando o
    processo morre (a de arquivo, do config, fazia o próximo pedido esperar 30 s por quem já não existia)."""

    def __init__(self, espera: float = 15.0, cancelar=None):
        self.espera, self.cancelar, self.minha = espera, cancelar, False

    def __enter__(self):
        config.DADOS.mkdir(parents=True, exist_ok=True)
        self.arq = open(config.DADOS / "uso_ia.lock", "a+b")  # noqa: SIM115
        fim = time.monotonic() + self.espera
        while True:
            try:
                self._prender(True)
                self.minha = True
                return self
            except OSError:
                if time.monotonic() > fim or self.cancelar is not None and self.cancelar.is_set():
                    return self                           # quem chama olha `minha`
                time.sleep(0.03)

    def _prender(self, sim: bool) -> None:
        if os.name == "nt":
            import msvcrt
            self.arq.seek(0)
            msvcrt.locking(self.arq.fileno(), msvcrt.LK_NBLCK if sim else msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(self.arq, fcntl.LOCK_EX | fcntl.LOCK_NB if sim else fcntl.LOCK_UN)

    def __exit__(self, *a):
        try:
            if self.minha:
                self._prender(False)
        except OSError:
            pass
        self.arq.close()


def _num(v) -> float | None:
    """Número de verdade (também escrito como texto), ou None (NaN, infinito, negativo e lixo)."""
    if isinstance(v, str):
        try:
            v = float(v.strip().replace(",", "."))
        except ValueError:
            return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if 0 <= v < float("inf") else None


def _gasto(d: dict) -> float:
    """US$ de um registro. Valor estragado: refaz a conta pelos tokens."""
    v = _num(d.get("usd"))
    if v is not None:
        return v
    return custo(str(d.get("modelo") or ""), int(_num(d.get("entrada")) or 0), int(_num(d.get("saida")) or 0))


def ler_limite(v) -> float:
    """O limite do mês em US$ (0 = sem limite). Aceita "10,00" e "US$ 10". O que não dá para entender levanta ErroIA: na
    dúvida o app não gasta."""
    from . import ErroIA
    if v is None or v is False or isinstance(v, str) and not v.strip():
        return 0.0
    n = v
    if isinstance(v, str):
        t = re.sub(r"(?i)us\$|r\$|\$|usd|\s", "", v)
        duvida = re.fullmatch(r"\d{1,3}\.\d{3}", t)       # "1.000" pode ser um ou mil: pergunta
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?|\d+,\d+", t):       # 1.000,50 · 10,00
            t = t.replace(".", "").replace(",", ".")
        n = float(t) if re.fullmatch(r"[0-9]+(\.[0-9]+)?", t) and not duvida else None
    if isinstance(v, str) and n is None and duvida:
        inteiro = duvida.group().replace(".", "")
        raise ErroIA("teto", f"Não sei se o limite de gasto com a IA é mil ou um. Escreva {inteiro} ou "
                             f"{duvida.group().split('.')[0]},00 em Configurações.")
    if isinstance(n, bool) or not isinstance(n, (int, float)) or not 0 <= n < float("inf"):
        raise ErroIA("teto", "Não entendi o limite de gasto do mês com a IA. Arrume em Configurações (só o número, em "
                             "dólar) e tente de novo.")
    return float(n)


def _json(arq: Path) -> list | None:
    """A lista do arquivo; [] se ele não existe; None se está estragado (depois de insistir: pode ser antivírus)."""
    for k in range(5):
        try:
            d = json.loads(arq.read_text(encoding="utf-8"))
            return [x for x in d if isinstance(x, dict)] if isinstance(d, list) else None
        except FileNotFoundError:
            return []
        except (ValueError, RecursionError):
            if k == 4:
                return None
        except OSError:
            if k == 4:
                raise
        time.sleep(0.1)
    return None


def _ler_ou_recuperar() -> tuple:
    """(registros, a conta se perdeu?). Arquivo estragado vai para o lado e volta a cópia; arquivo apagado, também volta
    a cópia. Só chamar com a trava."""
    dados = _json(_arquivo_uso())
    if dados is not None and (_arquivo_uso().exists() or not _copia().exists()):
        return dados, False
    try:
        _arquivo_uso().replace(_arquivo_uso().with_name(f"uso_ia.estragado-{time.strftime('%Y%m%d-%H%M%S')}.json"))
    except OSError:
        pass
    copia = _json(_copia()) if _copia().exists() else None
    config.gravar_atomico(_arquivo_uso(), json.dumps(copia or [], ensure_ascii=False))
    return copia or [], copia is None


def _somar(dados: list, mes: str) -> float:
    return sum(_gasto(d) for d in dados if d.get("mes") == mes and d.get("via") not in SEM_COBRANCA)


def _reservas_vivas() -> list:
    """O que outros pedidos em andamento separaram. Processo que morreu solta a dele, e nenhuma vale mais de 2 h."""
    agora, vivas = time.time(), []
    for r in _json(_reservas()) or []:
        ate, usd = _num(r.get("ate")), _num(r.get("usd"))
        if ate is None or usd is None or ate <= agora or processo.morreu(r.get("pid"), r.get("inicio")):
            continue
        vivas.append(dict(r, usd=usd, ate=min(ate, agora + VALE_S)))
    return vivas


VALE_S = 7200


def reservar(cfg: dict, usd: float, chat: bool = True, cancelar=None) -> str:
    """Separa o que a chamada pode custar, junto com o que outras chamadas em andamento já separaram (o lote é outro
    processo). Levanta ErroIA("teto") se não couber. Devolve o recibo para `registrar_uso` ("" = sem limite)."""
    from . import ErroIA
    limite = ler_limite(cfg.get("limite_mensal_usd"))
    if limite <= 0:
        return ""
    recibo = uuid.uuid4().hex
    try:
        with _Trava(5.0 if chat else 15.0, cancelar) as t:
            if cancelar is not None and cancelar.is_set():
                raise ErroIA("cancelado", "Pedido cancelado.")
            if not t.minha:
                raise OSError("trava")
            dados, perdeu = _ler_ou_recuperar()
            vivas = _reservas_vivas()
            gasto, separado = _somar(dados, time.strftime("%Y-%m")), sum(r["usd"] for r in vivas)
            if perdeu:
                raise ErroIA("teto", "O arquivo com os gastos da IA estragou e perdi a conta deste mês. Confira o "
                                     "gasto no site da Anthropic antes de tentar de novo: a conta recomeça do zero.")
            cabe = gasto + separado + usd <= limite
            if cabe:
                vivas.append({"id": recibo, "usd": usd, "ate": time.time() + VALE_S, "pid": os.getpid(),
                              "inicio": processo.inicio(os.getpid())})
            config.gravar_atomico(_reservas(), json.dumps(vivas))       # também quando não cabe: tira as vencidas
            if gasto >= limite:
                raise ErroIA("teto", f"O limite de gasto do mês com a IA (US$ {limite:.2f}) foi atingido")
            if not cabe:
                outra = " e há outro pedido em andamento" if separado else ""
                raise ErroIA("teto", f"Este pedido pode passar do limite de gasto do mês com a IA (US$ {limite:.2f}; "
                                     f"já foram US$ {gasto:.2f}{outra})")
    except ErroIA:
        raise
    except Exception:  # noqa: BLE001  (sem conseguir ler a conta, não gasta)
        raise ErroIA("teto", "Não consegui conferir o gasto do mês com a IA (o arquivo está em uso). Tente de "
                             "novo.") from None
    return recibo


def soltar(recibo: str) -> None:
    """Desfaz a reserva de uma chamada que terminou."""
    if recibo:
        _com_trava(lambda: _tirar_reserva(recibo))


def _com_trava(func) -> None:
    """Mexe na conta do mês sem prender quem chamou: espera a vez por 2 s e, se não der, termina em segundo plano. Nunca
    levanta. (A linha de fundo não é "daemon": o processo do lote só fecha depois de o gasto estar gravado.)"""
    def tentar(espera: float, sem_vez: bool = False) -> bool:
        try:
            with _Trava(espera) as t:
                if t.minha or sem_vez:
                    func()
                    return True
        except Exception:  # noqa: BLE001  (o registro nunca derruba a resposta que já chegou)
            pass
        return False

    def insistir() -> None:
        # um minuto preso: grava sem esperar a vez, porque o gasto já aconteceu
        if not any(tentar(10.0) for _ in range(6)):
            tentar(0.0, sem_vez=True)
    if not tentar(ESPERA_REGISTRO_S):
        threading.Thread(target=insistir, name="ia-registro").start()


ESPERA_REGISTRO_S = 2.0


def _tirar_reserva(recibo: str) -> None:
    config.gravar_atomico(_reservas(), json.dumps([r for r in _reservas_vivas() if r.get("id") != recibo]))


def registrar_uso(modelo: str, entrada: int, saida: int, usd: float | None, via: str, origem: str = "lote",
                  estimado: bool = False, recibo: str = "") -> None:
    """Guarda o gasto de cada chamada (para o medidor de gastos e o limite mensal) e solta a reserva. Nunca levanta.
    `estimado`: a chamada foi interrompida e o gasto é a conta do app, não a do servidor."""
    if usd is None or usd != usd:
        usd = custo(modelo, entrada, saida)
    novo = {"quando": time.time(), "mes": time.strftime("%Y-%m"), "modelo": modelo, "entrada": int(_num(entrada) or 0),
            "saida": int(_num(saida) or 0), "usd": round(_num(usd) or 0.0, 7), "via": via, "origem": origem}
    if estimado:
        novo["estimado"] = True

    def gravar() -> None:
        dados, _perdeu = _ler_ou_recuperar()
        dados.append(novo)
        # o mês atual fica inteiro (o teto depende dele); do resto, só o recente
        velhos = [d for d in dados if d.get("mes") != novo["mes"]][-2000:]
        texto = json.dumps(velhos + [d for d in dados if d.get("mes") == novo["mes"]], ensure_ascii=False)
        config.gravar_atomico(_arquivo_uso(), texto)
        config.gravar_atomico(_copia(), texto)
        if recibo:
            _tirar_reserva(recibo)
    _com_trava(gravar)


def uso_do_mes(mes: str | None = None) -> dict:
    """`usd_api` soma TODA via paga (não só a chave da Anthropic): é o número que o teto do mês olha."""
    mes = mes or time.strftime("%Y-%m")
    try:
        dados = _json(_arquivo_uso())
        dados = _json(_copia()) if dados is None or not _arquivo_uso().exists() else dados
    except OSError:
        dados = []
    do_mes = [d for d in dados or [] if d.get("mes") == mes]
    return {"mes": mes, "chamadas": len(do_mes),
            "usd_api": round(_somar(do_mes, mes), 4),
            "usd_assinatura_equivalente": round(sum(_gasto(d) for d in do_mes
                                                    if d.get("via") == "assinatura"), 4)}


def estimar_custo(minutos_video: float, critico: bool = True, n_cortes: int = 7) -> list:
    """Estimativa de tokens e custo (US$) de um lote, por modelo. Base: ~260 tokens de transcrição por minuto de
    vídeo falado, ~2,5 mil de instruções, ~600 tokens de resposta por corte + o raciocínio do modelo."""
    transcricao = 260 * minutos_video
    chamadas = [(2500 + transcricao, 600 * n_cortes + 4000)]        # raciocínio (thinking) é cobrado como saída
    if critico:
        chamadas.append((2500 + transcricao + 300 * n_cortes, 250 * n_cortes + 2500))
    out = []
    for modelo in PRECOS:
        usd = sum(custo(modelo, e, s) for e, s in chamadas)         # a faixa de preço vale para CADA chamada
        out.append({"modelo": modelo, "nome": NOMES_MODELOS[modelo], "tokens_entrada": int(sum(e for e, _ in chamadas)),
                    "tokens_saida": int(sum(s for _, s in chamadas)), "usd": round(usd, 4),
                    "lotes_com_10_usd": int(10 / usd) if usd else None})
    return out


def texto_custo(usd: float | None, via: str = "api") -> str:
    """Custo escrito para quem não é da área."""
    if via == "assinatura":
        return "usa um pouco do limite do seu plano"
    if via in SEM_COBRANCA:
        return "grátis: roda no seu PC"
    c = float(usd or 0) * 100
    if c < 1:
        return "menos de 1 centavo de dólar"
    if c < 100:
        n = int(-(-c // 1))                                          # arredonda para cima: nunca promete menos
        return f"uns {n} centavos de dólar" if n > 1 else "1 centavo de dólar"
    return f"uns US$ {c / 100:.2f}".replace(".", ",")
