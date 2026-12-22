"""H1: comentário para fixar, sugerido junto com o título e as hashtags (sem IA, por moldes).

Ideia: o primeiro comentário fixado puxa conversa ("chuta aí quanto eu fiz") e a conversa ajuda o vídeo a circular.
Usa só o que o corte já tem (pergunta do resultado, Parte 1/2, etiquetas, tipo de história, valores). Escolha estável
por corte (o mesmo corte sempre sugere o mesmo texto, até a pessoa editar). A pessoa edita na tela; o texto editado
fica em `comentario_fixar` no item do plano.
"""
import hashlib
import re

_GERAIS = [
    "Já aconteceu com você? Conta aqui embaixo 👇",
    "O que você faria no meu lugar? 👇",
    "Comenta aí: você concorda ou não? 👇",
    "Quer parte 2 dessa? Comenta \"PARTE 2\" 👇",
]
_MOTORISTA = [
    "Motorista de app, já passou por isso? Conta aqui 👇",
    "Qual foi a corrida mais doida que você já pegou? 👇",
    "Você aceitaria essa corrida? Sim ou não? 👇",
]
_DINHEIRO = [
    "Pelo que você viu, valeu a pena o dia? 💸👇",
    "Quanto você acha que sobra no fim do mês? 👇",
]
_FINANCAS = [
    "Onde você guarda a sua reserva? Tesouro, CDB ou caixinha? 👇",
    "Você já investe todo mês? Conta como começou 👇",
]
# 1.7.4: canal que não é de motorista ("valeu a pena o dia?" e "a sua reserva?" saíam numa receita de bolo)
_DINHEIRO_NEUTRO = [
    "E aí, valeu a pena ou não? 💸👇",
    "Você faria o mesmo por esse valor? 👇",
]
_RISADA = ["Marca aquele amigo que faria isso 😂👇", "Nota de 0 a 10 pra essa? 😂👇"]
_HISTORIA = ["Como você acha que essa história termina? 👇", "Fiquei sem reação. E você, o que falaria? 👇"]


def _escolha(lista: list, semente: str) -> str:
    h = int(hashlib.sha1(semente.encode("utf-8")).hexdigest()[:8], 16)
    return lista[h % len(lista)]


def _texto(c: dict) -> str:
    return " ".join(str(x) for x in [c.get("titulo_gancho", ""), c.get("titulo", ""), c.get("descricao", ""),
                                      c.get("motivo", ""), " ".join(c.get("etiquetas") or [])]).lower()


def sugerir(c: dict, tema: str | None = None, semente: str = "") -> str:
    """Comentário sugerido para o corte `c` (item do plano). `tema` = "motorista" libera os moldes de motorista."""
    if not isinstance(c, dict):
        return _GERAIS[0]
    sem = semente or str(c.get("id", ""))
    txt = _texto(c)
    parte = c.get("parte") if isinstance(c.get("parte"), dict) else None
    motorista = tema == "motorista"
    if c.get("pergunta_resultado"):
        return ("Chuta aí: quanto eu fiz hoje? O resultado sai no próximo vídeo 👇" if motorista else
                "Chuta aí: quanto você acha que foi? 👇")
    if parte and parte.get("n") == 1:
        return "A parte 2 já está no perfil (ou sai hoje). Quem acha que acaba bem? 👇"
    if parte and parte.get("n") == 2:
        return "Viu a parte 1? Está no perfil. O que você achou do final? 👇"
    if c.get("exige_consentimento") and not motorista:    # vida de outra pessoa (doença, dívida): nada de "como termina?"
        return "Já passou por algo parecido? Conta aqui embaixo 👇"
    # fora do canal de motorista, "reserva", "rendeu", "caixinha", "meta" e "resultado" são palavras comuns (receita,
    # treino, conversa): só investimento e dinheiro ditos com todas as letras
    if re.search(r"invest|cdb|tesouro|caixinha|reserva|rend(eu|imento)" if motorista else
                 r"\binvest(i|ir|indo|imento)|\bcdb\b|tesouro direto|renda fixa|\bpoupan[çc]a\b", txt):
        return _escolha(_FINANCAS, sem)
    if re.search(r"r\$|reais|fatur|meta|dinheiro|valores|resultado" if motorista else r"r\$|\breais\b|\bdinheiro\b", txt):
        return _escolha(_DINHEIRO if motorista else _DINHEIRO_NEUTRO, sem)
    if re.search(r"risad|kkk|humor|engra", txt):
        return _escolha(_RISADA, sem)
    if re.search(r"hist[óo]ria|passageir|corrida" if motorista else r"hist[óo]ria", txt):
        if motorista and re.search(r"passageir|corrida", txt):
            return _escolha(_MOTORISTA, sem)
        return _escolha(_HISTORIA, sem)
    if motorista:
        return _escolha(_MOTORISTA + _GERAIS, sem)
    return _escolha(_GERAIS, sem)


def do_item(c: dict, cfg: dict, canal: str, lote: str = "") -> dict:
    """{comentario_fixar, comentario_editado}: o editado pela pessoa, ou o sugerido."""
    salvo = c.get("comentario_fixar")
    if isinstance(salvo, str) and salvo.strip():
        return {"comentario_fixar": salvo.strip(), "comentario_editado": True}
    from . import canais
    tema = canais.tema(cfg, canal) if canal else ""
    tema = "" if tema == "generico" else tema
    return {"comentario_fixar": sugerir(c, tema, f"{lote}/{c.get('id', '')}"), "comentario_editado": False}
