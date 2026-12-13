"""Dados pessoais na fala (grátis, offline): endereço, telefone, CPF, placa, CEP e nome de passageiro dito pela voz
do app de corrida ("desembarque de Fulano"). O app esconde na legenda (•••) e silencia no áudio.
"""
import re

PADROES = {
    # nome da rua em palavras com inicial maiúscula (ex.: "rua Horácio de Carvalho, 160") seguido do número
    "endereço": re.compile(r"\b(?i:rua|avenida|av\.?|travessa|alameda|estrada|rodovia|praça)\s+"
                           r"(?:[A-ZÁ-Ú][\wÀ-ú]+|d[aeo]s?)(?:\s+(?:[A-ZÁ-Ú][\wÀ-ú]+|d[aeo]s?)){0,4},?\s*(?:n[º°o]?\s*)?\d{1,5}\b"),
    "telefone": re.compile(r"\b(\(?\d{2}\)?\s?)?9\d{4}[-\s]?\d{4}\b"),
    "cpf": re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"),
    "placa": re.compile(r"\b[A-Z]{3}[-\s]?\d[A-Z0-9]\d{2}\b"),
    "cep": re.compile(r"\b\d{5}-\d{3}\b"),
    "nome": re.compile(r"\b(?:[Ee]mbarque|[Dd]esembarque|[Bb]uscar|[Pp]assageir[oa])\s+(?:de|do|da)?\s*"
                       r"([A-ZÁ-Ú][a-zá-ú]+(?:\s+[A-ZÁ-Ú][a-zá-ú]+)?)"),
}


def trechos_sensiveis(palavras: list) -> list:
    """[(ini, fim, tipo)] no tempo do vídeo, a partir das palavras da transcrição [[ini, fim, palavra, prob]]."""
    if not palavras:
        return []
    texto, posicoes = "", []
    for i, w in enumerate(palavras):
        if texto:
            texto += " "
        posicoes.append((len(texto), len(texto) + len(str(w[2])), i))
        texto += str(w[2])
    out = []
    for tipo, padrao in PADROES.items():
        for m in padrao.finditer(texto):
            a, b = (m.start(1), m.end(1)) if tipo == "nome" else (m.start(), m.end())
            idx = [i for ini, fim, i in posicoes if ini < b and fim > a]
            if idx:
                out.append((float(palavras[idx[0]][0]) - 0.05, float(palavras[idx[-1]][1]) + 0.05, tipo))
    out.sort()
    juntos = []
    for t in out:
        if juntos and t[0] <= juntos[-1][1]:
            juntos[-1] = (juntos[-1][0], max(juntos[-1][1], t[1]), juntos[-1][2])
        else:
            juntos.append(t)
    return juntos


def dentro(t: float, trechos: list) -> bool:
    return any(a <= t < b for a, b, _ in trechos)
