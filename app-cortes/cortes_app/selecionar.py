"""Escolha dos momentos (cortes) e roteiro de edição (vídeo longo) com o Claude, e o crítico editorial."""
import json
import re
from contextvars import ContextVar

from . import ia
from .ia import SemIA, filtro as _filtro  # noqa: F401  (SemIA: usada por pipeline, referencias e testes)
from .ia.claude import caminho_claude_code, status_claude_code  # noqa: F401  (nomes antigos, usados pelo servidor)
from .ia.uso import (NOMES_MODELOS, PRECOS, estimar_custo, registrar_uso,  # noqa: F401
                     uso_do_mes)

EMOJIS = ["risada", "chorando_de_rir", "susto", "fogo", "caveira", "choro", "vergonha", "pensando",
          "palmas", "carro", "dinheiro", "coracao", "raiva", "olhos", "cem", "pare"]

TRECHO = {"type": "object", "additionalProperties": False, "required": ["video", "inicio", "fim"],
          "properties": {"video": {"type": "string"}, "inicio": {"type": "number"}, "fim": {"type": "number"}}}

SCHEMA_CORTES = {
    "type": "object", "additionalProperties": False, "required": ["cortes"],
    "properties": {"cortes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["titulo_gancho", "ganchos_alternativos", "descricao", "motivo", "fala_chave",
                     "nota_gancho", "nota_arco", "nota_emocao", "nota_autonomia", "longo", "trechos",
                     "etiquetas", "emojis", "comentarios"],
        "properties": {
            "titulo_gancho": {"type": "string"},
            "fala_chave": {"type": "string"},          # citação LITERAL da transcrição (conferida no código)
            "ganchos_alternativos": {"type": "array", "items": {"type": "string"}},
            "descricao": {"type": "string"},
            "motivo": {"type": "string"},
            "nota_gancho": {"type": "integer"},       # 0-100: prende nos 2 primeiros segundos?
            "nota_arco": {"type": "integer"},         # 0-100: tem começo, tensão e desfecho?
            "nota_emocao": {"type": "integer"},       # 0-100: graça, surpresa, polêmica, reação
            "nota_autonomia": {"type": "integer"},    # 0-100: entende sem ter visto o resto?
            "longo": {"type": "boolean"},
            "trechos": {"type": "array", "items": TRECHO},
            "etiquetas": {"type": "array", "items": {"type": "string"}},   # motivo em 1-3 etiquetas curtas
            "emojis": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["video", "tempo", "emoji"],
                "properties": {"video": {"type": "string"}, "tempo": {"type": "number"},
                               "emoji": {"type": "string", "enum": EMOJIS}}}},
            "comentarios": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["video", "tempo", "texto"],
                "properties": {"video": {"type": "string"}, "tempo": {"type": "number"},
                               "texto": {"type": "string"}}}},
        }}}},
}

SCHEMA_EDICAO = {
    "type": "object", "additionalProperties": False,
    "required": ["titulos", "descricao", "momento_thumbnail", "cenas"],
    "properties": {
        "titulos": {"type": "array", "items": {"type": "string"}},
        "descricao": {"type": "string"},
        "momento_thumbnail": TRECHO,
        "cenas": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["video", "inicio", "fim", "capitulo"],
            "properties": {"video": {"type": "string"}, "inicio": {"type": "number"}, "fim": {"type": "number"},
                           "capitulo": {"type": "string"}}}},
    },
}

SCHEMA_CRITICA = {
    "type": "object", "additionalProperties": False, "required": ["avaliacoes"],
    "properties": {"avaliacoes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["id", "veredito", "nota", "problemas", "trechos_corrigidos"],
        "properties": {
            "id": {"type": "string"},
            "veredito": {"type": "string", "enum": ["aprovar", "ajustar", "rejeitar"]},
            "nota": {"type": "integer"},
            "problemas": {"type": "array", "items": {"type": "string"}},
            "trechos_corrigidos": {"type": "array", "items": TRECHO},   # vazio = manter os trechos
        }}}},
}

BASE = """Você trabalha num canal de vídeos curtos e vlogs. Você recebe a transcrição, frase por frase, com tempo
em segundos, de um ou mais vídeos brutos ("V1", "V2"...). Linhas "(som alto sem fala)" indicam risada, grito ou
reação: são ótimos sinais de momento forte. Linhas "(ninguém aparece na câmera)" marcam trechos em que a câmera mostra
só estrada, painel ou celular: prefira momentos em que quem fala aparece; use esses trechos só como respiro ou quando
a fala for muito boa. Frases marcadas [GPS/APP] são a voz do GPS ou do aplicativo, [ORAÇÃO] é reza e [CORTESIA] é
despedida/cumprimento com terceiros: nada disso é conteúdo e nunca entra num corte (use vários trechos para pular).
Nunca invente falas nem tempos fora dos vídeos. Siga as regras do canal.

=== REGRAS DO CANAL ===
"""

TAREFA_CORTES = """
=== SUA TAREFA: CORTES ===
Escolha os melhores momentos para virar cortes verticais (TikTok, Reels, Shorts).
- "trechos": intervalos [inicio, fim] (s) do vídeo indicado. Use vários trechos para tirar enrolação,
  mantendo contexto e desfecho. Pode juntar trechos de vídeos diferentes (compilado), na ordem de exibição.
- O primeiro trecho já começa no gancho. Nunca corte no meio de uma fala nem antes da reação/desfecho.
- O FIM importa tanto quanto o gancho: termine logo depois de uma frase completa que fecha a ideia (a revelação,
  a conclusão, a piada, a reação). Nunca termine em "e…", "mas", "aí", num número pela metade ou no meio do
  raciocínio. Se o arquivo de vídeo acaba no meio da fala, continue no próximo vídeo quando ele for a
  continuação, ou termine na última frase completa. Em cada trecho, o fim (`fim`) vem uns 0,3 s depois da
  última palavra, para não engolir a sílaba final.
- "titulo_gancho": texto na tela no início (até ~40 caracteres, MAIÚSCULAS). "ganchos_alternativos": mais 2 opções.
- "descricao": legenda do post no estilo do canal (sem hashtags). "motivo": 1 frase para a revisão humana.
- "fala_chave": a frase mais forte do corte, COPIADA LITERALMENTE da transcrição (5 a 25 palavras, sem mudar
  nenhuma palavra), de dentro dos trechos. O app confere: corte com fala que não existe é descartado.
- Notas 0-100, seja exigente: nota_gancho (prende nos 2 primeiros segundos?), nota_arco (começo, tensão e
  desfecho?), nota_emocao (graça, surpresa, polêmica, reação), nota_autonomia (entende sem ter visto o resto?).
- "longo": true se o corte foi pensado para passar de 1 minuto.
- "etiquetas": 1 a 3 etiquetas curtas do porquê o momento é forte (ex.: "Risadas · pico de áudio",
  "Virada no final", "Passageiro inusitado", "Dica útil", "Polêmica").
- "emojis": 0 a 3 emojis de reação (memes) em momentos-chave (tempo no vídeo original, dentro dos trechos,
  depois dos 3 primeiros segundos do corte). Use só se combinar com o momento e com o estilo das referências;
  na dúvida, deixe vazio. Opções: risada, chorando_de_rir, susto, fogo, caveira, choro, vergonha, pensando,
  palmas, carro, dinheiro, coracao, raiva, olhos, cem, pare.
- "comentarios": 0 a 2 comentários curtos na tela, como um narrador que reage ao momento (até 38 caracteres, sem
  emoji, em português falado). Ex.: "Abriu a porta do motorista?", "Ele não esperava essa", "Olha o valor!".
  Tempo no vídeo original, dentro dos trechos, depois dos 3 primeiros segundos, num momento de reação ou virada.
  Nunca repita o que ele está falando nem o gancho. Na dúvida, deixe vazio.
- Se o material não render bons cortes na quantidade pedida, entregue menos.
"""

TAREFA_EDICAO = """
=== SUA TAREFA: EDIÇÃO COMPLETA (VÍDEO LONGO) ===
Monte o roteiro de edição de um vídeo longo para o YouTube com o material bruto.
- "cenas": lista, NA ORDEM DE EXIBIÇÃO, dos intervalos [inicio, fim] (s) que entram no vídeo.
  Corte enrolação, trechos parados, repetições e erros de gravação. Quando a mesma fala for repetida
  (take refeito), use só a última versão completa. Mantenha risadas e reações.
- Use trechos curtos (2-5 s) de cenas sem fala (estrada) como respiro/transição entre histórias.
- "capitulo": nome curto do capítulo a que a cena pertence (repita o mesmo nome nas cenas seguidas do
  mesmo capítulo). Os capítulos viram a lista de tempos da descrição do YouTube.
- "titulos": 3 opções de título chamativo para o YouTube. "descricao": descrição do vídeo (2-4 frases).
- "momento_thumbnail": o instante mais expressivo para a miniatura (intervalo curto).
"""

CRITICO = """Você é o CRÍTICO de qualidade do canal: exigente, direto, do lado do público.
Avalie as propostas de corte feitas por outro editor, olhando a transcrição original. Para cada uma:
- O gancho prende nos 2 primeiros segundos? O corte tem contexto suficiente e desfecho (não termina antes
  da reação)? Corta alguma fala no meio? Tem enrolação que deveria sair?
- Respeita as regras do canal (dados pessoais de passageiros, música alta, duração)?
- O texto do gancho e a descrição estão bons e sem erros de português?
Veredito: "aprovar" (bom como está), "ajustar" (bom momento com problema de corte: devolva os trechos
corrigidos em "trechos_corrigidos"), "rejeitar" (fraco ou arriscado). "nota": 0-100. "problemas": frases curtas.
Se aprovar ou rejeitar, "trechos_corrigidos" fica vazio.

=== REGRAS DO CANAL ===
"""


def chamar_claude(cfg: dict, sistema: str, pedido, schema: dict, max_tokens: int = 16000) -> dict:
    """Uma chamada com saída JSON garantida pelo schema. 'pedido' pode ser texto ou lista de blocos.
    Acesso (cfg['acesso_claude']): 'assinatura' (Claude Code no PC, padrão), 'api' (chave) ou 'offline'.
    (O trabalho mora em cortes_app/ia; aqui fica o nome que os lotes, o crítico e as referências usam.)"""
    return ia.chamar(cfg, sistema, pedido, schema, max_tokens=max_tokens).dados


# Dado pessoal não sai do PC: o filtro da chamada em andamento. As fichas (DADO1) têm que ser as mesmas na
# transcrição, no pedido e na volta, e `montar_transcricoes(videos)` é chamada com um argumento só.
_FILTRO: ContextVar = ContextVar("filtro_ia", default=None)


_FICHAS = ("\n(DADO1, DADO2… no texto são dados pessoais escondidos, como telefone e endereço: evite esses trechos e não use "
           "essas palavras em título, descrição nem comentário. Em \"fala_chave\", copie a palavra como está.)")
_TEMPO_DA_LINHA = re.compile(r"\[[\d.]+(?:-[\d.]+)?\] ")


def _pedir_filtrado(cfg: dict, sistema, montar, schema: dict, max_tokens: int = 16000) -> dict:
    """Monta o texto com `montar(filtro)`, passa a última barreira e pergunta. `sistema` também é função do filtro (as
    regras do canal e o pedido da pessoa vão dentro dele).

    Na volta, só a `fala_chave` recebe o dado de novo: ela serve para achar a fala no vídeo. Título, descrição e o resto
    podem ser publicados, e ficam com "•••"."""
    f = _filtro.Filtro()
    marca = _FILTRO.set(f)
    try:
        texto = "\n".join(_barrar_linha(ln, f) for ln in montar(f).split("\n"))
        sistema = sistema(f)
    finally:
        _FILTRO.reset(marca)
    if f.mapa:                                            # sem dado pessoal, o pedido é igual ao de sempre
        texto += _FICHAS
    return _devolver(chamar_claude(cfg, sistema, texto, schema, max_tokens=max_tokens), f)


def _barrar_linha(linha: str, f) -> str:
    """O tempo "[12.3-15.0] " e o "### V1 — GH010001.MP4" são escritos pelo app: não são dado de ninguém."""
    if linha.startswith("### V"):
        return linha
    m = _TEMPO_DA_LINHA.match(linha)
    return m.group(0) + f.esconder(linha[m.end():]) if m else f.esconder(linha)


def _devolver(v, f, campo: str = ""):
    if isinstance(v, dict):
        return {k: _devolver(x, f, k) for k, x in v.items()}
    if isinstance(v, list):
        return [_devolver(x, f, campo) for x in v]
    if isinstance(v, str):
        return f.devolver(v) if campo == "fala_chave" else f.ocultar(v)
    return v


_MARCA_LIXO = {"gps": "[GPS/APP] ", "oracao": "[ORAÇÃO] ", "cortesia": "[CORTESIA] "}


def _linhas_frases(tr: dict, neutro: bool = False) -> list:
    """Uma linha por FRASE (o segmento do Whisper às vezes junta 28 s numa linha), com o lixo marcado."""
    try:
        from .heuristica import frases
        fs = frases(tr, neutro=neutro)
    except Exception:  # noqa: BLE001
        fs = []
    fs = fs or tr["segmentos"]
    textos = (_FILTRO.get() or _filtro.Filtro()).frases([f["texto"] for f in fs])
    return [(f["ini"], f"[{f['ini']:.1f}-{f['fim']:.1f}] {_MARCA_LIXO.get(f.get('lixo') or '', '')}{t}")
            for f, t in zip(fs, textos)]


# nome que a câmera ou o celular deu ("GH010001.MP4", "20251220_180311.mp4"): não conta nada da pessoa
_DATA_HORA = re.compile(r"(?<!\d)(?:19|20)\d{6}[_-]\d{6}(?!\d)")
_NOME_DE_CAMERA = re.compile(r"(?:(?:GH|GX|GP|GOPR|IMG|VID|DSC|DSCN|MVI|MOV|PXL|DJI)[_-]?)?[\d_-]+\.\w{2,4}", re.I)


def _nome_para_ia(nome) -> str:
    """O nome do vídeo só vai se for de câmera; "11987654321.mp4" (áudio de contato) é o telefone de alguém."""
    nome = str(nome or "")
    raiz = nome.rsplit(".", 1)[0]
    comum = _NOME_DE_CAMERA.fullmatch(nome) and (not _filtro.vaza(raiz) or _DATA_HORA.search(raiz))
    return f" — {nome}" if comum else ""


# 1.7.2 (P10): os textos acima são os do tipo de canal "Motorista de app" (iguais aos da 1.7.1, para o canal do
# Danilo sair igual). Nos outros tipos, os mesmos textos sem exemplos de carro, estrada e passageiro.
_NEUTRO = [
    ("só estrada, painel ou celular: prefira", "só paisagem, objetos ou uma tela: prefira"),
    ("Frases marcadas [GPS/APP] são a voz do GPS ou do aplicativo,", "Frases marcadas [GPS/APP] são a voz de um GPS ou aplicativo,"),
    ('"Passageiro inusitado", ', '"Reação inesperada", '),
    ('Ex.: "Abriu a porta do motorista?", "Ele não esperava essa"', 'Ex.: "Ninguém esperava essa", "Ele não esperava essa"'),
    ("palmas, carro, dinheiro,", "palmas, dinheiro,"),
    ("cenas sem fala (estrada) como respiro", "cenas sem fala (ambiente) como respiro"),
    ("(dados pessoais de passageiros, música alta, duração)", "(dados pessoais de outras pessoas, música alta, duração)"),
]


def _texto_do_tipo(cfg: dict, texto: str) -> str:
    from . import canais
    if canais.eh_motorista(cfg or {}, (cfg or {}).get("canal")):
        return texto
    for a, b in _NEUTRO:
        texto = texto.replace(a, b)
    return texto


def prompt_base(cfg: dict) -> str:
    return _texto_do_tipo(cfg, BASE)


def tarefa_cortes(cfg: dict) -> str:
    return _texto_do_tipo(cfg, TAREFA_CORTES)


def tarefa_edicao(cfg: dict) -> str:
    return _texto_do_tipo(cfg, TAREFA_EDICAO)


def prompt_critico(cfg: dict) -> str:
    return _texto_do_tipo(cfg, CRITICO)


def _transcricoes(videos: list, cfg: dict) -> str:
    """O que vai para o Claude: a transcrição dos vídeos; "cenas de estrada" só no canal de motorista (1.7.4)."""
    from . import canais
    t = montar_transcricoes(videos)
    if not canais.eh_motorista(cfg or {}, (cfg or {}).get("canal")):
        t = t.replace("(sem fala: cenas de estrada/ambiente)", "(sem fala: só cenas do ambiente)")
    return t


def montar_transcricoes(videos: list) -> str:
    partes = []
    for v in videos:
        tr = v["transcricao"]
        orient = "vertical (celular em pé)" if v["vertical"] else "horizontal"
        hora = f" — gravado às {str(v['gravado_em'])[11:16]}" if v.get("gravado_em") else ""
        partes.append(f"### {v['id']}{_nome_para_ia(v.get('nome'))} — {tr['duracao']:.0f} s — {orient}{hora}")
        linhas = _linhas_frases(tr, bool(v.get("_neutro")))
        linhas += [(a, f"[{a:.1f}-{b:.1f}] (som alto sem fala)") for a, b in v.get("reacoes", [])]
        from . import privacidade
        linhas += [(a, f"[{a:.1f}-{b:.1f}] (DADO PESSOAL: {t} — evite este trecho)")
                   for a, b, t in privacidade.trechos_sensiveis(tr["palavras"])]
        # trechos longos sem ninguém na câmera (estrada, painel, celular) — avisa o Claude
        ini = None
        pres = v.get("rostos") or []
        for t, n in pres + [(tr["duracao"] + 1, 1)]:
            if not n and ini is None:
                ini = t
            elif n and ini is not None:
                if t - ini >= 6:
                    linhas.append((ini, f"[{ini:.0f}-{t:.0f}] (ninguém aparece na câmera)"))
                ini = None
        if not linhas:
            partes.append("(sem fala: cenas de estrada/ambiente)")
        partes += [l for _, l in sorted(linhas)]
        ult = tr["palavras"][-1] if tr.get("palavras") else None
        if ult and tr["duracao"] - ult[1] < 0.6 and not _fim(ult[2]):
            partes.append(f"[{tr['duracao']:.0f}] (FIM DO ARQUIVO no meio da fala: a gravação parou aqui)")
        partes.append("")
    return "\n".join(partes)


def forca(c: dict) -> int:
    """Nota geral 0-100 (média ponderada das notas do Claude)."""
    return round(0.35 * c.get("nota_gancho", 0) + 0.25 * c.get("nota_arco", 0)
                 + 0.25 * c.get("nota_emocao", 0) + 0.15 * c.get("nota_autonomia", 0))


def escolher(videos: list, cfg: dict, regras: str) -> list:
    n, longos = int(cfg.get("cortes_por_lote", 5)), int(cfg.get("cortes_longos", 2))
    minimo = float(cfg.get("duracao_longa_min", 62))
    reservas = int(cfg.get("cortes_reserva", 2))
    extras = max(0, int(cfg.get("sugestoes_extras_ia") or 0))     # 1.7.2: "Mais sugestões" ligado no canal
    if extras:
        quantos = (f"Escolha até {n + reservas + extras} cortes ({n} para postar, {reservas} de reserva, caso a revisão "
                   f"descarte algum, e mais {extras} sugestões extras para a pessoa escolher se quiser; dê nota e motivo "
                   f"a todas, sem repetir momentos). ")
    else:
        quantos = f"Escolha até {n + reservas} cortes ({n} para postar e {reservas} de reserva, caso a revisão descarte algum). "
    ordem = (quantos +
              f"Pelo menos {longos} devem ter mais de {minimo:.0f} s de conteúdo somando os trechos depois de tirar as "
              f"pausas (se o material permitir, sem encher linguiça); os demais entre 20 e 60 s.\n\n")
    from . import pedido as _pedido          # 1.4.1: "O que você quer neste vídeo?" (prioridade de conteúdo)
    extra = _pedido.bloco(cfg.get("pedido", ""))
    res = _pedir_filtrado(cfg, lambda f: prompt_base(cfg) + _limpar(regras, f) + tarefa_cortes(cfg) + _limpar(extra, f),
                          lambda f: ordem + _transcricoes(videos, cfg),
                          _pedido.com_aviso(SCHEMA_CORTES) if extra else SCHEMA_CORTES,
                          max_tokens=min(32000, 16000 + 1000 * extras))
    if extra:
        cfg["_aviso_pedido"] = _pedido.ler_aviso(res)
    cortes = _cortes_validos(res, videos)
    for c in cortes:
        c["forca"] = forca(c)
        c["sugerido_por"] = "claude"
        c.setdefault("etiquetas", [])
        c["emojis"] = _emojis_validos(c.get("emojis"))
        c["comentarios"] = _comentarios_validos(c.get("comentarios"))
    conferir_fala_chave(cortes, videos)
    return cortes


# formas coloquiais × padrão: o Whisper escreve "pra", o Claude cita "para" (e vice-versa). Os dois lados viram a
# mesma forma antes de comparar. "né" e "aí" de muleta saem.
_COLOQUIAL = {"pra": ["para"], "pro": ["para", "o"], "pros": ["para", "os"], "pras": ["para", "as"],
              "ta": ["esta"], "tava": ["estava"], "tao": ["estao"], "to": ["estou"], "tamo": ["estamos"],
              "ce": ["voce"], "ces": ["voces"], "vc": ["voce"], "num": ["nao"], "ne": [], "ai": [],
              "vamo": ["vamos"], "memo": ["mesmo"], "nois": ["nos"], "pa": ["para"]}


def _cortes_validos(res, videos: list) -> list:
    """Só os cortes bem formados da resposta (trechos com vídeo do lote e tempos numéricos); os campos de texto e
    notas que faltarem ganham padrão. Resposta sem nenhum corte válido = erro (o lote segue no modo sem IA)."""
    ids = {v["id"] for v in videos}
    lista = res.get("cortes") if isinstance(res, dict) else None
    out = []
    for c in lista if isinstance(lista, list) else []:
        if not isinstance(c, dict):
            continue
        trechos = [{"video": t["video"], "inicio": t["inicio"], "fim": t["fim"]}
                   for t in trechos_validos(c.get("trechos"), videos)]
        if not trechos:
            continue
        c = dict(c, trechos=trechos)
        for k, padrao in (("titulo_gancho", ""), ("ganchos_alternativos", []), ("descricao", ""), ("motivo", ""),
                          ("fala_chave", ""), ("etiquetas", []), ("emojis", []), ("comentarios", []), ("longo", False)):
            if not isinstance(c.get(k), type(padrao)):
                c[k] = padrao
        for k in ("nota_gancho", "nota_arco", "nota_emocao", "nota_autonomia"):
            c[k] = int(max(0, min(100, _num_finito(c.get(k)) or 0)))
        out.append(c)
    if not out:
        raise RuntimeError("O Claude devolveu uma resposta fora do formato esperado (nenhum corte válido).")
    return out


def _tokens_fala(texto: str) -> list:
    from .heuristica import norm
    out = []
    for t in norm(texto).split():
        out += _COLOQUIAL.get(t, [t])
    return out


def _acha_fala(alvo: list, tokens: list) -> float:
    """Quanto da fala `alvo` (tokens) aparece em sequência em `tokens` (0-1; 1 = literal)."""
    import difflib
    n = len(alvo)
    if not n or len(tokens) < max(2, n // 2):
        return 0.0
    melhor = 0.0
    alvo_txt = " ".join(alvo)
    for i in range(0, max(1, len(tokens) - n + 1)):
        janela = tokens[i:i + n + 2]
        if alvo[0] not in janela[:3] and alvo[-1] not in janela[-4:]:
            continue
        r = difflib.SequenceMatcher(None, alvo, janela[:n]).ratio()
        if r > melhor:
            melhor = r
            if r >= 0.999:
                break
    if melhor < 0.5 and alvo_txt in " ".join(tokens):
        melhor = 1.0
    return melhor


def conferir_fala_chave(cortes: list, videos: list) -> None:
    """A `fala_chave` do Claude existe mesmo? Compara normalizado (sem acento, sem aspas curvas, sem pontuação).
    As formas coloquiais viram a padrão nos dois lados (pra/para, pro/para o, tá/está, tô/estou, cê/você; "né" sai).
    - semelhança >= 0,8 nos trechos do corte: ok; entre 0,6 e 0,8: "aproximada", só aviso;
    - abaixo de 0,6 no corte, mas achada (>= 0,6) em algum vídeo do lote: força -10 e aviso;
    - abaixo de 0,6 em todo o lote: força -25, `aprovado` false e `descartado_por` (fala inventada)."""
    por_id = {v["id"]: v for v in videos}
    for c in cortes:
        alvo = _tokens_fala(c.get("fala_chave") or "")
        if len(alvo) < 3:
            c["fala_chave_ok"] = None
            continue
        nos_trechos = []
        for t in c.get("trechos", []):
            v = por_id.get(t.get("video"))
            if v:
                nos_trechos += [x for w in v["transcricao"].get("palavras") or []
                                if float(t["inicio"]) - 1.5 <= w[0] <= float(t["fim"]) + 1.5 for x in _tokens_fala(w[2])]
        no_corte = _acha_fala(alvo, nos_trechos)
        if no_corte >= 0.8:
            c["fala_chave_ok"] = True
            continue
        if no_corte >= 0.6:               # citação quase literal (paráfrase leve): só avisa
            c["fala_chave_ok"] = "aproximada"
            c.setdefault("avisos", []).append("A fala-chave do Claude não é literal (confira o trecho).")
            continue
        no_lote = max((_acha_fala(alvo, [x for w in v["transcricao"].get("palavras") or [] for x in _tokens_fala(w[2])])
                       for v in videos), default=0.0)
        if no_lote >= 0.6:
            c["fala_chave_ok"] = "fora_do_trecho"
            c["forca"] = max(0, int(c.get("forca", 0)) - 10)
            c.setdefault("avisos", []).append("A fala-chave citada pelo Claude está fora dos trechos do corte.")
        else:                             # não existe em lugar nenhum do lote: fala inventada
            c["fala_chave_ok"] = False
            c["forca"] = max(0, int(c.get("forca", 0)) - 25)
            c["aprovado"] = False
            c["descartado_por"] = "fala_chave_inexistente"
            c.setdefault("avisos", []).append("Descartado: a fala-chave citada pelo Claude não existe na transcrição.")


def _num_finito(x):
    if isinstance(x, bool) or not isinstance(x, (int, float, str)):
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def _emojis_validos(lista) -> list:
    """Emojis que a IA devolveu: só {video, tempo numérico, emoji da lista}; item ruim ("fogo" solto, tempo null)
    sai sozinho, sem derrubar a resposta inteira."""
    out = []
    for e in lista if isinstance(lista, list) else []:
        if not isinstance(e, dict) or e.get("emoji") not in EMOJIS:
            continue
        tempo = _num_finito(e.get("tempo"))
        if tempo is None:
            continue
        out.append(dict(e, tempo=tempo))
    return out[:3]


def trechos_validos(lista, videos: list) -> list:
    """Trechos bem formados: vídeo do lote, tempos numéricos finitos, fim > início >= 0. O resto sai."""
    ids = {v["id"] for v in videos}
    out = []
    for t in lista if isinstance(lista, list) else []:
        if not isinstance(t, dict) or t.get("video") not in ids:
            continue
        a, b = _num_finito(t.get("inicio")), _num_finito(t.get("fim"))
        if a is None or b is None or a < 0 or b <= a:
            continue
        out.append({**{k: x for k, x in t.items() if k not in ("inicio", "fim")}, "video": t["video"], "inicio": a, "fim": b})
    return out


def _comentarios_validos(lista) -> list:
    """Comentários na tela que a IA devolveu: só dicts com texto e tempo numérico (no máximo 2). Item mal formado
    ("tempo": null, texto vazio, string solta) é descartado aqui, em vez de quebrar o vídeo na hora de renderizar."""
    from .legendas import texto_tela
    out = []
    for x in lista if isinstance(lista, list) else []:
        try:
            if not isinstance(x, dict) or not texto_tela(x.get("texto")):
                continue
            tempo = x.get("tempo")
            if isinstance(tempo, bool) or not isinstance(tempo, (int, float, str)):
                continue
            tempo = float(tempo)
            if tempo != tempo or abs(tempo) == float("inf"):
                continue
            out.append(dict(x, tempo=tempo, texto=texto_tela(x.get("texto"))))
        except (TypeError, ValueError):
            continue
    return out[:2]


def escolher_edicao(videos: list, cfg: dict, regras: str) -> dict:
    alvo = f"{cfg.get('duracao_edicao_min', 8)} a {cfg.get('duracao_edicao_max', 15)} minutos"
    ordem = f"Duração alvo do vídeo final: {alvo} (se o material permitir).\n\n"
    from . import pedido as _pedido          # 1.4.1: "O que você quer neste vídeo?" (prioridade de conteúdo)
    extra = _pedido.bloco(cfg.get("pedido", ""))
    res = _pedir_filtrado(cfg, lambda f: prompt_base(cfg) + _limpar(regras, f) + tarefa_edicao(cfg) + _limpar(extra, f),
                          lambda f: ordem + _transcricoes(videos, cfg),
                          _pedido.com_aviso(SCHEMA_EDICAO) if extra else SCHEMA_EDICAO, max_tokens=32000)
    if extra:
        cfg["_aviso_pedido"] = _pedido.ler_aviso(res)
    return res


def criticar(cortes: list, videos: list, cfg: dict, regras: str) -> dict:
    """Crítico editorial: devolve {id: {veredito, nota, problemas, trechos_corrigidos}}."""
    propostas = [{k: c[k] for k in ("id", "titulo_gancho", "descricao", "trechos")} |
                 {"duracao_s": c.get("duracao"), "fala_chave": c.get("fala_chave", "")} for c in cortes]
    from . import pedido as _pedido
    extra = _pedido.bloco(cfg.get("pedido", ""), critico=True)
    res = _pedir_filtrado(cfg, lambda f: prompt_critico(cfg) + _limpar(regras, f) + _limpar(extra, f),
                          lambda f: ("PROPOSTAS DE CORTE:\n" + json.dumps(_esconder_textos(propostas, f),
                                                                          ensure_ascii=False, indent=1)
                                     + "\n\nTRANSCRIÇÃO ORIGINAL:\n" + _transcricoes(videos, cfg)), SCHEMA_CRITICA)
    return {a["id"]: a for a in res["avaliacoes"] if isinstance(a, dict) and a.get("id")}


def _limpar(texto: str, f) -> str:
    """Um texto comprido (regras do canal, guia de referência), linha a linha."""
    return "\n".join(f.esconder(ln) for ln in texto.split("\n"))


def _esconder_textos(v, f):
    """Os textos de uma estrutura (título, descrição, fala) sem dado pessoal; número de tempo não é tocado."""
    if isinstance(v, list):
        return [_esconder_textos(x, f) for x in v]
    if isinstance(v, dict):
        return {k: _esconder_textos(x, f) for k, x in v.items()}
    return f.esconder(v) if isinstance(v, str) else v


# palavras que não fecham uma ideia: um corte não termina nelas ("…o comfort, aqui e…")
_PENDURADAS = {"e", "mas", "aí", "ai", "então", "entao", "que", "porque", "pra", "pro", "de", "do", "da", "o", "a",
               "os", "as", "um", "uma", "no", "na", "com", "se", "tipo", "só", "ou", "quando", "isso", "foi", "é"}
_FIM_FRASE = (".", "!", "?")          # (compatibilidade) — use _fim(): reticências NÃO fecham frase


def _fim(palavra) -> bool:
    """A palavra fecha a frase? "..." e "…" não fecham ("Cento e..." é fala que ficou no ar)."""
    from .textos import fim_de_frase
    return fim_de_frase(palavra)


def _palavras_gps(v: dict) -> set:
    """Índices das palavras ditas pela voz do GPS/app (o segmento inteiro é voz de navegação; fora do canal de motorista,
    só a frase inteira: heuristica.palavras_de_gps)."""
    if "_gps_idx" in v:
        return v["_gps_idx"]
    from .heuristica import GPS, palavras_de_gps
    if v.get("_neutro"):
        v["_gps_idx"] = palavras_de_gps(v["transcricao"])
        return v["_gps_idx"]
    segs = [(float(s["ini"]), float(s["fim"])) for s in v["transcricao"].get("segmentos", [])
            if GPS.search(s["texto"])]
    idx = {k for k, w in enumerate(v["transcricao"].get("palavras") or [])
           if any(x - 0.05 <= float(w[0]) < y for x, y in segs)}
    v["_gps_idx"] = idx
    return idx


def _limpa(p: str) -> str:
    return re.sub(r"[^\wÀ-ú]", "", str(p)).lower()


RESPIRO_FIM = 0.6   # s depois da última palavra (o renderizar ajusta entre 0,5 e 0,7 s pelo volume)


def _fim_plausivel(w) -> float:
    """O Whisper às vezes 'estica' a palavra por cima do silêncio seguinte (ex.: 3,7 a 11 s)."""
    return min(float(w[1]), float(w[0]) + max(0.6, 0.09 * len(str(w[2])) + 0.2))


def ajustar_as_palavras(trechos: list, videos: list) -> list:
    """Encaixa início e fim de cada trecho na fala, para não engolir sílabas nem terminar no meio da ideia:
    - o Whisper marca o fim da palavra um pouco antes da hora: o fim ganha um respiro de ~0,6 s depois da última
      palavra (sem invadir a próxima nem passar do arquivo; o renderizar acerta o ponto exato entre 0,5 e 0,7 s
      pelo volume) e o começo ~0,15 s antes da primeira;
    - começou no meio da frase (a palavra anterior está colada): recua até o começo da frase (até 4 s);
    - terminou no meio da frase (a próxima palavra vem colada): avança até o fim da frase (até 5 s);
    - terminou numa palavra solta ("e…", "mas", "foi"): volta para a palavra anterior.
    Nunca corta a reação/risada que vem depois da fala (só estende o fim, ou recua uma palavra pendurada)."""
    por_id = {v["id"]: v for v in videos}
    out = []
    for t in trechos:
        v = por_id.get(t.get("video"))
        if not v:
            continue
        try:
            a0, b0 = float(t["inicio"]), float(t["fim"])
        except (KeyError, TypeError, ValueError):
            continue
        if a0 != a0 or b0 != b0 or abs(a0) == float("inf"):
            continue
        dur = float(v["transcricao"].get("duracao") or 0)
        if not (0 < dur < float("inf")):            # duração desconhecida: a última palavra (nunca "inf")
            pal_v = v["transcricao"].get("palavras") or []
            dur = max([float(w[1]) for w in pal_v] + [a0 + 1.0]) + 1.0
        a, b = max(0.0, a0), min(dur, b0)
        if b <= a:
            continue
        P = v["transcricao"]["palavras"]
        gps = _palavras_gps(v)
        if "_ini_seg" not in v:
            from .heuristica import _inicios_segmento
            v["_ini_seg"] = _inicios_segmento(v["transcricao"])
        ini_seg = v["_ini_seg"]
        if not P:
            out.append(dict(t, inicio=round(a, 2), fim=round(b, 2)))
            continue
        # ---- começo
        # (o começo só RECUA: imagem sem fala ou risada antes da primeira palavra continua no corte)
        k = next((n for n, w in enumerate(P) if w[1] > a), None)          # primeira palavra que toca o trecho
        if k is not None and P[k][0] < b and P[k][0] - a < 0.5:          # o trecho começa colado na fala
            a0 = a
            for _ in range(12):                                          # frase começou antes: recua
                if k == 0 or a0 - P[k][0] > 4.0:
                    break
                ant = P[k - 1]
                if (P[k][0] - _fim_plausivel(ant) > 0.35 or _fim(ant[2]) or (k - 1) in gps
                        or (k in ini_seg and str(P[k][2])[:1].isupper())):    # começo de frase do Whisper
                    break
                k -= 1
            limite_ini = _fim_plausivel(P[k - 1]) + 0.05 if k > 0 else 0.0
            a = min(a0, max(limite_ini, P[k][0] - 0.15, 0.0))
        # ---- fim
        m = max((n for n, w in enumerate(P) if w[0] < b), default=None)   # última palavra que começa no trecho
        if m is not None and P[m][1] > a:
            fim_orig = b
            for _ in range(15):                                          # frase continua: avança
                prox = P[m + 1] if m + 1 < len(P) else None
                if (prox is None or _fim(P[m][2]) or prox[0] - _fim_plausivel(P[m]) > 0.6
                        or _fim_plausivel(prox) - fim_orig > 5.0 or (m + 1) in gps       # nunca avança para o GPS
                        or ((m + 1) in ini_seg and str(prox[2])[:1].isupper())):        # nem para a frase seguinte
                    break
                m += 1
            recuou = False
            while (m > 0 and _limpa(P[m][2]) in _PENDURADAS
                   and (str(P[m][2]).rstrip().endswith("...") or not str(P[m][2]).rstrip().endswith((".", "!", "?")))
                   and P[m - 1][1] - a > 3.0):                                  # não termina em "e…", "mas"
                m -= 1
                recuou = True
            # a fala ficou no ar ("Foi cento e..."): a palavra seguinte (ou esta) tem reticências e não há mais
            # nada colado depois. Volta para a última frase fechada (ou começo de segmento) nos últimos 40%
            seguinte = P[m + 1] if m + 1 < len(P) else None
            no_ar = str(P[m][2]).rstrip().endswith(("...", "…")) or (
                seguinte is not None and str(seguinte[2]).rstrip().endswith(("...", "…"))
                and seguinte[0] - _fim_plausivel(P[m]) < 0.6)
            if no_ar:
                n = m - 1
                while n > 0 and P[n][1] - a >= 0.6 * (P[m][1] - a):
                    if _fim(P[n][2]) or ((n + 1) in ini_seg and str(P[n + 1][2])[:1].isupper()):
                        break
                    n -= 1
                if n > 0 and P[n][1] - a >= 0.6 * (P[m][1] - a):
                    m, recuou = n, True
                    while (m > 0 and _limpa(P[m][2]) in _PENDURADAS and not _fim(P[m][2])
                           and P[m - 1][1] - a > 3.0):
                        m -= 1
            # o arquivo acaba no meio da frase (a GoPro parou de gravar): volta para a última frase completa,
            # se ela estiver no último quarto do trecho
            if m + 1 >= len(P) and dur - P[m][1] < 0.6 and not _fim(P[m][2]):
                n = m
                while n > 0 and not _fim(P[n][2]):
                    n -= 1
                if n > 0 and P[n][1] - a >= 0.75 * (P[m][1] - a):
                    m, recuou = n, True
            prox_ini = P[m + 1][0] - 0.08 if m + 1 < len(P) else dur
            fim_fala = min(dur, _fim_plausivel(P[m]) + RESPIRO_FIM, max(prox_ini, _fim_plausivel(P[m])))
            # sem recuo, o que vinha depois da fala dentro do trecho (risada, reação) continua
            b = fim_fala if recuou else min(max(b, fim_fala), max(prox_ini, fim_fala), dur)
        if b - a >= 0.8:
            out.append(dict(t, inicio=round(a, 2), fim=round(b, 2)))
    return out


def ajustar_cortes(cortes: list, videos: list) -> list:
    finais = []
    for c in cortes:
        trechos = ajustar_as_palavras(c["trechos"], videos)
        if trechos:
            c = dict(c, trechos=trechos)
            c["duracao"] = round(sum(t["fim"] - t["inicio"] for t in trechos), 1)
            finais.append(c)
    return finais


def _par(c: dict, cortes: list):
    g = (c.get("parte") or {}).get("grupo")
    return next((x for x in cortes if x is not c and (x.get("parte") or {}).get("grupo") == g), None) if g else None


AVISO_REBAIXADO_NA_FILA = "Ficou na fila por falta de outro corte; confira o final:"


def separar_reservas(cortes: list, cfg: dict) -> list:
    """Os n melhores (garantindo os longos) ficam para postar; o resto vira reserva (fora, sem horário). Um par
    "Parte 1/2" nunca é separado: as duas partes vão juntas para postar ou juntas para a reserva."""
    n, n_longos = int(cfg.get("cortes_por_lote", 5)), int(cfg.get("cortes_longos", 2))
    ativos = [c for c in cortes if c.get("aprovado", True)]
    # rebaixado (o acabamento não fechou bem sem ficar curto) só entra se faltar corte (longo também)
    def rebaixado(c):
        return bool(c.get("rebaixado")) or any(str(a).startswith(("Rebaixado para a reserva", AVISO_REBAIXADO_NA_FILA))
                                               for a in c.get("avisos") or [])
    longos = sorted([c for c in ativos if c.get("longo") and not c.get("alerta_longo")],
                    key=lambda c: (rebaixado(c), -c.get("forca", 0)))
    escolhidos = longos[:n_longos]
    resto = sorted([c for c in ativos if c not in escolhidos], key=lambda c: (rebaixado(c), -c.get("forca", 0)))
    for c in resto:
        if len(escolhidos) >= n:
            break
        if c in escolhidos:
            continue
        par = _par(c, ativos)
        if par is None:
            escolhidos.append(c)
        elif par in escolhidos or len(escolhidos) + 2 <= n:
            escolhidos += [x for x in (c, par) if x not in escolhidos]
    for c in list(escolhidos):                  # longo escolhido com a outra parte de fora: entra junto (ou sai)
        par = _par(c, ativos)
        if par is not None and par not in escolhidos:
            fracos = [x for x in escolhidos if not x.get("longo") and _par(x, ativos) is None and x is not c]
            if fracos and len(escolhidos) >= n:
                escolhidos.remove(min(fracos, key=lambda x: x.get("forca", 0)))
            escolhidos.append(par)
    for c in cortes:                    # rebaixado que ficou na fila por falta de outro: o aviso diz a verdade
        avisos = c.get("avisos") or []
        if c in escolhidos and rebaixado(c):
            c["avisos"] = [AVISO_REBAIXADO_NA_FILA + " " + a.split(":", 1)[1].strip() if a.startswith(
                "Rebaixado para a reserva") and ":" in a else a for a in avisos]
        elif c not in escolhidos and any(a.startswith(AVISO_REBAIXADO_NA_FILA) for a in avisos):
            c["avisos"] = ["Rebaixado para a reserva: " + a[len(AVISO_REBAIXADO_NA_FILA):].strip()
                           if a.startswith(AVISO_REBAIXADO_NA_FILA) else a for a in avisos]
    for c in cortes:
        reserva = c not in escolhidos and c.get("aprovado", True)
        c["reserva"] = reserva
        if reserva:
            c["aprovado"] = False
    return cortes


def agendar(cortes: list, cfg: dict) -> list:
    """Os mais fortes e os longos ficam nos horários de pico (os últimos do dia). Só os aprovados ganham horário."""
    horarios = list(cfg.get("horarios") or [])
    for c in cortes:
        if not c.get("aprovado", True):
            c["horario"] = ""
    ordem = sorted([c for c in cortes if c.get("aprovado", True)],
                   key=lambda c: (c.get("longo", False), c.get("forca", 0)))
    # preenche a partir do último horário: o mais forte sempre fica com 21h; sobrando cortes, os mais fracos
    # ficam sem horário; sobrando horários, os primeiros do dia ficam livres
    desloc = len(horarios) - len(ordem)
    for i, c in enumerate(ordem):
        j = i + desloc
        c["horario"] = horarios[j] if 0 <= j < len(horarios) else ""

    def trocar_se(antes, depois):
        """`antes` tem de sair antes de `depois` no mesmo dia: troca os horários se estiver invertido."""
        if antes.get("horario") and depois.get("horario") and antes["horario"] > depois["horario"]:
            antes["horario"], depois["horario"] = depois["horario"], antes["horario"]

    ativos = [c for c in cortes if c.get("aprovado", True)]
    for c in ativos:          # Parte 1 → Parte 2 em horários SEGUIDOS
        par = _par(c, ativos)
        if par is None or (c.get("parte") or {}).get("n") != 1 or not c.get("horario") or not par.get("horario"):
            continue
        usados = sorted(x["horario"] for x in ativos if x.get("horario"))
        if len(usados) < 2:
            trocar_se(c, par)
            continue
        outros = [x for x in ativos if x.get("horario") and x not in (c, par)]
        forca_par = max(c.get("forca", 0), par.get("forca", 0))
        # quem fica acima do par (mais tarde): os longos e os mais fortes que ele, a não ser que o par tenha um longo
        par_longo = bool(c.get("longo") or par.get("longo"))
        acima = sorted([x for x in outros if (not par_longo and x.get("longo"))
                        or (x.get("longo") == par_longo and x.get("forca", 0) > forca_par)
                        or (par_longo and x.get("longo") and x.get("forca", 0) > forca_par)],
                       key=lambda x: (x.get("longo", False), x.get("forca", 0)))
        abaixo = sorted([x for x in outros if x not in acima], key=lambda x: (x.get("longo", False), x.get("forca", 0)))
        ordem_nova = abaixo + [c, par] + acima               # do horário mais cedo ao mais tarde
        for x, h in zip(ordem_nova, usados[-len(ordem_nova):]):
            x["horario"] = h
    revela = [c for c in ativos if c.get("arco_do_dia") or c.get("tipo_historia") == "fechamento"]
    for c in ativos:          # a pergunta do resultado prepara a revelação: vai no horário logo antes dela
        if c.get("pergunta_resultado") and revela and c.get("horario"):
            r = min((x for x in revela if x.get("horario")), key=lambda x: x["horario"], default=None)
            if r is None:
                continue
            for h in reversed([h for h in horarios if h < r["horario"]]):     # o último horário livre antes
                if h == c["horario"]:
                    break
                dono = next((x for x in ativos if x.get("horario") == h), None)
                if dono is None:
                    c["horario"] = h
                    break
                if not dono.get("longo") and not dono.get("parte"):
                    dono["horario"], c["horario"] = c["horario"], h
                    break
    anunciar_partes(cortes)
    return sorted(cortes, key=lambda c: (c.get("horario") or "99", -c.get("forca", 0)))


_PREFIXO_PARTE = re.compile(r"^PARTE [12](/2)? · [^·]*· ")
AVISO_PARTE_FORA = "A outra parte desta história não está entre os vídeos para postar: poste as duas ou nenhuma."
AVISO_PARTE_ORDEM = "A Parte 2 está marcada para antes da Parte 1: troque os horários."


def anunciar_partes(cortes: list) -> list:
    """Cortes em par ("Parte 1/2"): o público precisa saber. Põe na descrição "PARTE 1 · A PARTE 2 SAI ÀS 21H ·" e
    "PARTE 2 · A PARTE 1 ESTÁ NO PERFIL ·" (sem duplicar se já tiver), e avisa no corte quando uma parte ficou fora
    dos vídeos para postar ou a Parte 2 vem antes da Parte 1. Refeito a cada agendamento (e na edição da tela)."""
    ativos = [c for c in cortes if c.get("aprovado", True)]
    for c in cortes:
        avisos = [a for a in c.get("avisos") or [] if a not in (AVISO_PARTE_FORA, AVISO_PARTE_ORDEM)]
        desc = _PREFIXO_PARTE.sub("", str(c.get("descricao") or ""))
        parte = c.get("parte") if isinstance(c.get("parte"), dict) else None
        if parte:
            par = _par(c, cortes)
            n = parte.get("n")
            if par is None or (c in ativos) != (par in ativos):
                avisos.append(AVISO_PARTE_FORA)
            elif n == 2 and c.get("horario") and par.get("horario") and c["horario"] < par["horario"]:
                avisos.append(AVISO_PARTE_ORDEM)
            if c in ativos and par is not None and par in ativos:
                if n == 1:
                    h = (par.get("horario") or "").replace(":00", "H").replace(":", "H")
                    desc = (f"PARTE 1 · A PARTE 2 SAI ÀS {h} · " if h else "PARTE 1 · A PARTE 2 SAI HOJE · ") + desc
                elif n == 2:
                    desc = "PARTE 2 · A PARTE 1 ESTÁ NO PERFIL · " + desc
        c["descricao"] = desc
        if avisos:
            c["avisos"] = avisos
        else:
            c.pop("avisos", None)
    return cortes
