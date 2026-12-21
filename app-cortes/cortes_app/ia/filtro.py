"""Dado pessoal não sai do PC: um filtro só, para o chat e para os lotes.

Cada dado achado vira uma ficha ("DADO1") e o mapa ficha -> dado fica na memória deste PC. A IA trabalha com a ficha e
o app põe o valor de volta no texto que chega à pessoa. `vaza()` é a última conferência antes de enviar.

Os números comuns do canal (dinheiro, hora, quilômetro, ano do carro, tempos "[12.3-15.0]") não podem virar ficha: por
isso cada achado numérico passa por `_nao_e_dado`. O que este filtro NÃO pega: nome de conhecido solto na frase e
número de casa falado por extenso (daí o botão "Ver o que vai").
"""
from __future__ import annotations

import re

from .. import privacidade

FICHA = re.compile(r"\bDADO\d+\b", re.I)

_UNID = r"(?:zero|uma?|dois|duas|tr[eê]s|quatro|cinco|seis|meia|sete|oito|nove)"
_DIG = rf"(?:{_UNID}|onze|doze|treze|quatorze|catorze|quinze|dezenove|vinte)"
_FALADO = re.compile(rf"\b{_DIG}(?:[\s,.-]+(?:e\s+)?{_DIG}){{7,}}\b", re.I)
_VALOR = {"zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
          "meia": 6, "sete": 7, "oito": 8, "nove": 9}

_EXT = "mp4|mov|mkv|avi|mp3|wav|m4a|3ga|amr|jpe?g|png|webm|lrv"
_CHAVE = re.compile(r"\b(?:sk-[\w-]{8,}|sk_\w{12,}|gsk_\w{8,}|AIza[\w-]{10,}|gh[pousr]_\w{10,}|github_pat_\w{8,})")
_CAMINHO = re.compile(r"(?:\b[A-Za-z]:[\\/]|\\\\)[^\s\"'<>|]+|(?<![\w/])/(?:home|Users|mnt|media|storage|sdcard)/"
                      r"[^\s\"']+")
# caminho com espaço no nome ("D:\Meus vídeos\Corrida da Ana.mp4"): vai até a extensão
_CAMINHO_ARQ = re.compile(r"(?:\b[A-Za-z]:[\\/]|\\\\|(?<![\w/])/(?:home|Users|mnt|media|storage|sdcard)/)"
                          r"[^\"'<>|\n]{1,200}?"
                          rf"\.(?:{_EXT}|txt|json)\b", re.I)
_ARQUIVO = re.compile(rf"\b[\w-]+\.(?:{_EXT})\b", re.I)
_LINK = re.compile(r"\bhttps?://\S+|\bwww\.\S+|\b[\w.+-]+@[\w-]+\.[\w.-]*\w|"
                   r"(?<![\w@])@[A-Za-z0-9_](?:[A-Za-z0-9_.]*[A-Za-z0-9_])|"
                   r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|br|io|app|me|gg|ly|tv|co|site|online|link|xyz|bet)"
                   r"(?:\.br)?\b(?:/\S*)?",
                   re.I)
# celular com o 9 solto ou com +55, e telefone fixo com DDD; o formato comum já está em privacidade.PADROES
_FONE = re.compile(r"(?<![\w.,:$])(?:\+?55[\s-]?)?\(?\b\d{2}\)?[\s-]?9[\s.-]?\d{4}[\s.-]?\d{4}\b(?![.,:]\d)"
                   r"|(?<![\w.,:$])9[\s.-]\d{4}-\d{4}\b"
                   r"|(?<![\w.,:$])(?:\+?55[\s-]?)?\(?\b\d{2}\)?[\s-]?[2-5]\d{3}-\d{4}\b")
_PLACA = re.compile(r"\b[A-Z]{3}[-\s]?\d[A-Z0-9]\d{2}\b|"
                    r"\b[A-Z][\s-][A-Z][\s-][A-Z][\s-]\d[\s-][A-Z0-9][\s-]\d[\s-]\d\b")

# o que vem logo depois de um número que é quantidade, e não telefone nem CPF
_MEDIDA = re.compile(r"\s*(?:reais|real|conto|contos|pila|paus?|mil|milh[õo]es|d[óo]lares|km|quil[ôo]metros?|minutos?|"
                     r"segundos?|horas?|metros?|vezes|views|visualiza[çc][õo]es|inscritos|seguidores|"
                     r"por\s*cento|%)\b", re.I)
_ANO_DE_CARRO = re.compile(r"^(?:BMW|BYD|GOL|FOX|RAM|JAC|GTI|GTS|GTR|AMG|SUV|HRV|CRV|WRV|FIT|KIA|GWM|MIT|UNO|HB|CBR|"
                           r"CG|MAC|NBA|FIFA|PES|JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ|"
                           r"ANO|DIA)\s(?:19|20)\d{2}$")


def _nao_e_dado(tipo: str, valor: str, antes: str, depois: str) -> bool:
    """Dinheiro, medida, hora, ano ou contagem com cara de documento."""
    if tipo == "placa":
        return bool(_ANO_DE_CARRO.match(valor))
    if tipo == "falado":
        toques = re.findall(r"\w+", valor.lower())
        nums = [_VALOR.get(t) for t in toques if t != "e"]
        if None not in nums:
            passos = {b - a for a, b in zip(nums, nums[1:])}
            if passos in ({1}, {-1}, {0}):                    # "nove, oito, sete…": contagem
                return True
        return toques.count("vinte") >= 3 or bool(_MEDIDA.match(depois))
    if tipo in ("telefone", "cpf", "cep"):
        if re.search(r"(?:R\$|US\$|\$)\s*$", antes) or _MEDIDA.match(depois):
            return True
        # "95000 2025": dois números, o segundo é um ano
        return tipo == "telefone" and bool(re.fullmatch(r"9\d{4}\s(?:19|20)\d{2}", valor))
    return False


_P = privacidade.PADROES
_REGRAS = (("chave", _CHAVE), ("caminho", _CAMINHO_ARQ), ("caminho", _CAMINHO), ("arquivo", _ARQUIVO), ("link", _LINK),
           ("falado", _FALADO), ("endereço", _P["endereço"]), ("telefone", _FONE), ("telefone", _P["telefone"]),
           ("cpf", _P["cpf"]), ("placa", _PLACA), ("cep", _P["cep"]), ("nome", _P["nome"]))


def _achados(texto: str, rx, tipo: str) -> list:
    """[(começo, fim)] do que é dado mesmo (no "embarque de Fulano", só o nome)."""
    out = []
    for m in rx.finditer(texto):
        a, b = m.span(1) if tipo == "nome" else m.span()
        if a < b and not _nao_e_dado(tipo, texto[a:b], texto[max(0, a - 6):a], texto[b:b + 24]):
            out.append((a, b))
    return out


def vaza(texto: str) -> list:
    """Tipos de dado pessoal que ainda estão no texto ([] = pode sair). Nunca devolve o dado."""
    t = str(texto or "")
    return sorted({tipo for tipo, rx in _REGRAS if _achados(t, rx, tipo)})


class Filtro:
    """Um pedido = um filtro: o mapa vive só enquanto a resposta não volta."""

    def __init__(self, conhecidos: dict | None = None):
        """`conhecidos`: nomes que o app já sabe ({"Canal Tal": "", "@canal": ""}); valor vazio vira ficha."""
        self.mapa: dict = {}
        self._n = 0
        self._conhecidos = sorted(((k, v) for k, v in (conhecidos or {}).items() if len(str(k).strip()) >= 3),
                                  key=lambda x: -len(x[0]))

    def _ficha(self, valor: str) -> str:
        for k, v in self.mapa.items():
            if v == valor:
                return k
        self._n += 1
        k = f"DADO{self._n}"
        self.mapa[k] = valor
        return k

    def esconder(self, texto) -> str:
        """Texto com cada dado pessoal trocado por uma ficha. Sem dado, volta exatamente igual."""
        t = str(texto or "")
        # "DADO1" escrito pela pessoa: também vira ficha, senão voltaria trocado pelo dado de outro
        minhas = set(self.mapa)
        t = FICHA.sub(lambda m: m.group(0) if m.group(0) in minhas else self._ficha(m.group(0)), t)
        for nome, troca in self._conhecidos:
            rx = re.compile(rf"(?<!\w){re.escape(nome)}(?!\w)", re.I)
            t = rx.sub(lambda m, troca=troca: troca or self._ficha(m.group(0)), t)
        for _ in range(3):                                    # trocar um dado pode deixar outro à vista
            antes = t
            for tipo, rx in _REGRAS:
                for a, b in reversed(_achados(t, rx, tipo)):
                    t = t[:a] + self._ficha(t[a:b]) + t[b:]
            if t == antes:
                break
        return t

    def frases(self, frases: list, palavras: list) -> list:
        """Textos das frases [(ini, fim, texto)] já filtrados. Um telefone partido em duas frases não aparece inteiro
        em nenhuma: onde a fala corrida tem um dado, os números que sobraram nela também viram ficha."""
        numericos = ("telefone", "cpf", "cep", "placa")
        marcas = [m for m in privacidade.trechos_sensiveis(palavras or []) if m[2] in numericos]
        out = []
        for ini, fim, texto in frases:
            novo = self.esconder(texto)
            if novo == texto and any(a < fim and b > ini for a, b, _ in marcas):
                inteiro = _trecho_das_marcas(palavras, marcas, ini, fim)
                if inteiro and not _so_quantidade(inteiro):
                    novo = re.sub(r"\d[\d.-]{2,}", lambda m: self._ficha(m.group(0)), texto)
            out.append(novo)
        return out

    def devolver(self, valor):
        """O mesmo texto (ou lista, ou dicionário) com os dados no lugar das fichas."""
        if isinstance(valor, str):
            return FICHA.sub(lambda m: self.mapa.get(m.group(0).upper(), m.group(0)), valor) if self.mapa else valor
        if isinstance(valor, list):
            return [self.devolver(v) for v in valor]
        if isinstance(valor, dict):
            return {k: self.devolver(v) for k, v in valor.items()}
        return valor


def _trecho_das_marcas(palavras: list, marcas: list, ini: float, fim: float) -> str:
    """A fala dentro das marcas que tocam a frase, com um pouco do que vem antes e depois."""
    meus = [(a, b) for a, b, _ in marcas if a < fim and b > ini]
    return " ".join(str(w[2]) for w in palavras if any(a - 0.8 < float(w[0]) < b + 0.8 for a, b in meus))


def _so_quantidade(texto: str) -> bool:
    return not any(t in ("telefone", "cpf", "cep", "placa") for t in vaza(texto))
