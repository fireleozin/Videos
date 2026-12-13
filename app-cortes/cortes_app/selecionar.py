"""Escolha dos momentos (cortes) e roteiro de edição (vídeo longo) com o Claude, e o crítico editorial."""
import json
import os

import anthropic

TRECHO = {"type": "object", "additionalProperties": False, "required": ["video", "inicio", "fim"],
          "properties": {"video": {"type": "string"}, "inicio": {"type": "number"}, "fim": {"type": "number"}}}

SCHEMA_CORTES = {
    "type": "object", "additionalProperties": False, "required": ["cortes"],
    "properties": {"cortes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["titulo_gancho", "ganchos_alternativos", "descricao", "motivo",
                     "nota_gancho", "nota_arco", "nota_emocao", "nota_autonomia", "longo", "trechos"],
        "properties": {
            "titulo_gancho": {"type": "string"},
            "ganchos_alternativos": {"type": "array", "items": {"type": "string"}},
            "descricao": {"type": "string"},
            "motivo": {"type": "string"},
            "nota_gancho": {"type": "integer"},       # 0-100: prende nos 2 primeiros segundos?
            "nota_arco": {"type": "integer"},         # 0-100: tem começo, tensão e desfecho?
            "nota_emocao": {"type": "integer"},       # 0-100: graça, surpresa, polêmica, reação
            "nota_autonomia": {"type": "integer"},    # 0-100: entende sem ter visto o resto?
            "longo": {"type": "boolean"},
            "trechos": {"type": "array", "items": TRECHO},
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

BASE = """Você trabalha num canal de vídeos curtos e vlogs. Você recebe a transcrição, com tempo em segundos,
de um ou mais vídeos brutos ("V1", "V2"...). Linhas "(som alto sem fala)" indicam risada, grito ou reação:
são ótimos sinais de momento forte. Nunca invente falas nem tempos fora dos vídeos. Siga as regras do canal.

=== REGRAS DO CANAL ===
"""

TAREFA_CORTES = """
=== SUA TAREFA: CORTES ===
Escolha os melhores momentos para virar cortes verticais (TikTok, Reels, Shorts).
- "trechos": intervalos [inicio, fim] (s) do vídeo indicado. Use vários trechos para tirar enrolação,
  mantendo contexto e desfecho. Pode juntar trechos de vídeos diferentes (compilado), na ordem de exibição.
- O primeiro trecho já começa no gancho. Nunca corte no meio de uma fala nem antes da reação/desfecho.
- "titulo_gancho": texto na tela no início (até ~40 caracteres, MAIÚSCULAS). "ganchos_alternativos": mais 2 opções.
- "descricao": legenda do post no estilo do canal (sem hashtags). "motivo": 1 frase para a revisão humana.
- Notas 0-100, seja exigente: nota_gancho (prende nos 2 primeiros segundos?), nota_arco (começo, tensão e
  desfecho?), nota_emocao (graça, surpresa, polêmica, reação), nota_autonomia (entende sem ter visto o resto?).
- "longo": true se o corte foi pensado para passar de 1 minuto.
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


def _cliente(cfg: dict):
    chave = (cfg.get("anthropic_api_key") or "").strip()
    return anthropic.Anthropic(api_key=chave) if chave else anthropic.Anthropic()


def chamar_claude(cfg: dict, sistema: str, pedido, schema: dict, max_tokens: int = 16000) -> dict:
    """Uma chamada com saída JSON garantida pelo schema. 'pedido' pode ser texto ou lista de blocos."""
    if os.environ.get("CORTES_SIMULAR"):          # só para testes, sem chave
        from . import simulador
        return simulador.responder(schema.get("required", []), pedido)
    try:
        # streaming: obrigatório para respostas grandes e evita tempo limite em análises longas
        with _cliente(cfg).beta.messages.stream(
            model=cfg.get("modelo_claude", "claude-opus-5-5"),
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",          # se o modelo recusar, o próprio servidor tenta outro
            output_config={"effort": cfg.get("esforco", "high"),
                           "format": {"type": "json_schema", "schema": schema}},
            system=[{"type": "text", "text": sistema, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": pedido}],
        ) as fluxo:
            resp = fluxo.get_final_message()
    except anthropic.AuthenticationError:
        raise RuntimeError("Chave da API da Anthropic inválida ou ausente. Configure em ⚙️ Configurações.")
    except anthropic.PermissionDeniedError:
        raise RuntimeError("A chave da API não tem permissão (confira créditos e plano no console da Anthropic).")
    except anthropic.RateLimitError:
        raise RuntimeError("Limite de uso da API atingido. Tente de novo em alguns minutos.")
    except anthropic.APIConnectionError:
        raise RuntimeError("Sem conexão com a API da Anthropic. Verifique a internet.")
    except anthropic.APIStatusError as e:
        raise RuntimeError(f"Erro da API da Anthropic ({e.status_code}): {e.message}")
    if resp.stop_reason == "refusal":
        raise RuntimeError("O Claude se recusou a analisar este material.")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("A resposta do Claude foi cortada (limite de tamanho). Tente com menos vídeos por lote.")
    texto = "".join(b.text for b in resp.content if b.type == "text")
    try:
        return json.loads(texto or "{}")
    except json.JSONDecodeError:
        raise RuntimeError("O Claude devolveu uma resposta fora do formato esperado. Tente analisar de novo.")


def montar_transcricoes(videos: list) -> str:
    partes = []
    for v in videos:
        tr = v["transcricao"]
        orient = "vertical (celular em pé)" if v["vertical"] else "horizontal"
        partes.append(f"### {v['id']} — {v['nome']} — {tr['duracao']:.0f} s — {orient}")
        linhas = [(s["ini"], f"[{s['ini']:.1f}-{s['fim']:.1f}] {s['texto']}") for s in tr["segmentos"]]
        linhas += [(a, f"[{a:.1f}-{b:.1f}] (som alto sem fala)") for a, b in v.get("reacoes", [])]
        if not linhas:
            partes.append("(sem fala: cenas de estrada/ambiente)")
        partes += [l for _, l in sorted(linhas)]
        partes.append("")
    return "\n".join(partes)


def forca(c: dict) -> int:
    """Nota geral 0-100 (média ponderada das notas do Claude)."""
    return round(0.35 * c.get("nota_gancho", 0) + 0.25 * c.get("nota_arco", 0)
                 + 0.25 * c.get("nota_emocao", 0) + 0.15 * c.get("nota_autonomia", 0))


def escolher(videos: list, cfg: dict, regras: str) -> list:
    n, longos = int(cfg.get("cortes_por_lote", 5)), int(cfg.get("cortes_longos", 2))
    minimo = float(cfg.get("duracao_longa_min", 62))
    pedido = (f"Escolha até {n} cortes. Pelo menos {longos} devem ter mais de {minimo:.0f} s de conteúdo somando "
              f"os trechos (se o material permitir, sem encher linguiça); os demais entre 20 e 60 s.\n\n"
              + montar_transcricoes(videos))
    cortes = chamar_claude(cfg, BASE + regras + TAREFA_CORTES, pedido, SCHEMA_CORTES)["cortes"]
    for c in cortes:
        c["forca"] = forca(c)
    return cortes


def escolher_edicao(videos: list, cfg: dict, regras: str) -> dict:
    alvo = f"{cfg.get('duracao_edicao_min', 8)} a {cfg.get('duracao_edicao_max', 15)} minutos"
    pedido = f"Duração alvo do vídeo final: {alvo} (se o material permitir).\n\n" + montar_transcricoes(videos)
    return chamar_claude(cfg, BASE + regras + TAREFA_EDICAO, pedido, SCHEMA_EDICAO, max_tokens=32000)


def criticar(cortes: list, videos: list, cfg: dict, regras: str) -> dict:
    """Crítico editorial: devolve {id: {veredito, nota, problemas, trechos_corrigidos}}."""
    propostas = [{k: c[k] for k in ("id", "titulo_gancho", "descricao", "trechos")} |
                 {"duracao_s": c.get("duracao")} for c in cortes]
    pedido = ("PROPOSTAS DE CORTE:\n" + json.dumps(propostas, ensure_ascii=False, indent=1)
              + "\n\nTRANSCRIÇÃO ORIGINAL:\n" + montar_transcricoes(videos))
    res = chamar_claude(cfg, CRITICO + regras, pedido, SCHEMA_CRITICA)
    return {a["id"]: a for a in res["avaliacoes"]}


def ajustar_as_palavras(trechos: list, videos: list) -> list:
    """Ajusta início/fim para não cortar palavras pela metade. Só ESTENDE: nunca encurta o fim
    (depois da última palavra pode vir a risada ou a reação, que é o melhor do corte)."""
    por_id = {v["id"]: v for v in videos}
    out = []
    for t in trechos:
        v = por_id.get(t.get("video"))
        if not v:
            continue
        dur = float(v["transcricao"]["duracao"] or 0) or float(t["fim"])
        a, b = max(0.0, float(t["inicio"])), min(dur, float(t["fim"]))
        if b <= a:
            continue
        palavras = v["transcricao"]["palavras"]
        # palavra cortada no início: recua até o começo dela
        for w in palavras:
            if w[0] < a < w[1]:
                a = max(0.0, w[0] - 0.12)
                break
        else:
            antes = [w for w in palavras if a - 0.35 <= w[0] < a]   # começou logo antes
            if antes:
                a = max(0.0, antes[0][0] - 0.12)
        # palavra cortada no fim: avança até o fim dela (+ respiro)
        for w in palavras:
            if w[0] < b < w[1]:
                b = min(dur, w[1] + 0.25)
                break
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


def agendar(cortes: list, cfg: dict) -> list:
    """Os mais fortes e os longos ficam nos horários de pico (os últimos do dia)."""
    horarios = list(cfg.get("horarios") or [])
    ordem = sorted(cortes, key=lambda c: (c.get("longo", False), c.get("forca", 0)))
    for i, c in enumerate(ordem):
        c["horario"] = horarios[i] if i < len(horarios) else ""
    return sorted(ordem, key=lambda c: c["horario"] or "99")
