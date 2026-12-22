"""Dado pessoal não sai do PC: um filtro só, para o chat e para os lotes.

Cada dado achado (ver `pessoais.py`) vira uma ficha ("DADO1") e o mapa ficha -> dado fica na memória deste PC.
`vaza()` é a última conferência antes de enviar. Na volta, `devolver()` põe o dado no lugar só onde a pessoa mesma o
escreveu ou onde ele serve para achar a fala; no resto, `ocultar()` põe "•••".

O que NÃO dá para pegar: nome de conhecido solto na frase e rua sem número dita de passagem (daí o "Ver o que vai").
"""
from __future__ import annotations

import re
import unicodedata

from . import pessoais

FICHA = re.compile(r"(?<![A-Za-z0-9À-ÿ])DADO\d+(?![A-Za-z0-9À-ÿ])", re.I)
OCULTO = "•••"
# como a IA às vezes copia a ficha: "DADO 1", "DADO1s"
_FICHA_TORTA = re.compile(r"(?:DADO[ _-]?\d+)+|(?<![A-Za-z0-9])dado\d+(?!\w)")


def vaza(texto) -> list:
    """Tipos de dado pessoal que ainda estão no texto ([] = pode sair). Nunca devolve o dado."""
    return sorted({t for linha in str(texto or "").split("\n\n") for *_, t in pessoais.achar(linha)})


def apagar(texto) -> str:
    """O texto com "•••" no lugar de cada dado (mensagem de erro, que ninguém precisa ver inteira)."""
    t = str(texto or "")
    for a, b, _ in reversed(pessoais.achar(t)):
        t = t[:a] + OCULTO + t[b:]
    return t


def _sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))


def nome_solto(nome: str) -> re.Pattern:
    """Expressão que acha o nome com ou sem acento, em qualquer caixa e com espaço, "_" ou "-" no meio."""
    partes, vogais = [], {"a": "[aáàâã]", "e": "[eéê]", "i": "[ií]", "o": "[oóôõ]", "u": "[uúü]", "c": "[cç]"}
    for c in unicodedata.normalize("NFC", nome.strip()):
        b = _sem_acento(c)
        partes.append(r"[\s_-]+" if c in " _-" else f"[{re.escape(c)}{re.escape(b)}]" if b and b != c else re.escape(c))
        if b == c and c.lower() in vogais:
            partes[-1] = vogais[c.lower()]
    return re.compile(rf"(?<!\w){''.join(partes)}(?!\w)", re.I)


class Filtro:
    """Um pedido = um filtro: o mapa vive só enquanto a resposta não volta."""

    def __init__(self, conhecidos: dict | None = None):
        """`conhecidos`: nomes que o app já sabe ({"Canal Tal": "", "@canal": ""}); valor vazio vira ficha."""
        self.mapa: dict = {}
        self._n = 0
        nomes = {}
        for k, v in (conhecidos or {}).items():
            k = str(k).strip()
            if len(k) >= 3 or _sem_acento(k).lower() in pessoais.NOMES:
                nomes[k] = v
            for p in k.split():                           # "Fulano da Silva": o primeiro nome sozinho também conta
                if len(k.split()) > 1 and _sem_acento(p).lower() in pessoais.NOMES:
                    nomes.setdefault(p, v)
        self._conhecidos = [(nome_solto(k), nomes[k]) for k in sorted(nomes, key=len, reverse=True)]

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
        for rx, troca in self._conhecidos:
            t = rx.sub(lambda m, troca=troca: troca or self._ficha(m.group(0)), t)
        for _ in range(3):                                # trocar um dado pode deixar outro à vista
            achados = pessoais.achar(t)
            if not achados:
                break
            for a, b, _tipo in reversed(achados):
                t = t[:a] + self._ficha(t[a:b]) + t[b:]
        return t

    def frases(self, textos: list) -> list:
        """As falas seguidas de um vídeo, já filtradas. A procura também é feita na fala corrida: um dado partido entre
        duas frases ("onze nove oito sete." / "meia cinco quatro três dois um.") não aparece inteiro em nenhuma."""
        textos = [str(t or "") for t in textos]
        inicio, cortes = 0, [[] for _ in textos]
        comeco = []
        for t in textos:
            comeco.append(inicio)
            inicio += len(t) + 1
        k = 0
        for a, b, _tipo in pessoais.achar(" ".join(textos)):
            while k < len(textos) and comeco[k] + len(textos[k]) <= a:
                k += 1
            j = k
            while j < len(textos) and comeco[j] < b:
                x, y = max(a, comeco[j]) - comeco[j], min(b, comeco[j] + len(textos[j])) - comeco[j]
                if textos[j][x:y].strip(" .,;"):
                    cortes[j].append((x, y))
                j += 1
        out = []
        for t, cs in zip(textos, cortes):
            for x, y in reversed(cs):
                t = t[:x] + self._ficha(t[x:y]) + t[y:]
            out.append(self.esconder(t))
        return out

    def _trocar(self, valor, por, rx=FICHA):
        if isinstance(valor, str):
            return rx.sub(por, valor)
        if isinstance(valor, list):
            return [self._trocar(v, por, rx) for v in valor]
        if isinstance(valor, dict):
            return {k: self._trocar(v, por, rx) for k, v in valor.items()}
        return valor

    def devolver(self, valor):
        """O mesmo texto (ou lista, ou dicionário) com os dados no lugar das fichas."""
        return self._trocar(valor, lambda m: self.mapa.get(m.group(0).upper(), m.group(0))) if self.mapa else valor

    def ocultar(self, valor):
        """Com "•••" no lugar das fichas: para texto que vai ser publicado ou mostrado."""
        return self._trocar(valor, OCULTO, _FICHA_TORTA) if self.mapa else valor
