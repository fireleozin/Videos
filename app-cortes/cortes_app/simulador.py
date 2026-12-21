"""Respostas simuladas do Claude, só para testar o app sem chave (CORTES_SIMULAR=1)."""
import re


def _segmentos(pedido) -> list:
    texto = pedido if isinstance(pedido, str) else " ".join(b.get("text", "") for b in pedido if b.get("type") == "text")
    segs, vid = [], None
    for linha in texto.splitlines():
        m = re.match(r"^### (V\d+)", linha)
        if m:
            vid = m.group(1)
        m = re.match(r"^\[([\d.]+)-([\d.]+)\] (?!\()(.+)", linha)   # ignora marcas "(som alto…)", "(ninguém…)"
        if m and vid:
            segs.append((vid, float(m.group(1)), float(m.group(2)), re.sub(r"^\[[A-ZÇÃ/]+\] ", "", m.group(3))))
    return segs


def responder(schema_req: list, pedido) -> dict:
    req = set(schema_req)
    segs = _segmentos(pedido)
    if "cortes" in req:
        cortes = []
        k = 0
        while k < len(segs) and len(cortes) < 7:
            longo = len(cortes) < 2
            alvo = 80 if longo else 30
            grupo, dur = [], 0.0
            while k < len(segs) and dur < alvo:
                grupo.append(segs[k])
                dur += segs[k][2] - segs[k][1]
                k += 1
            if not grupo:
                break
            n = len(cortes) + 1
            cortes.append({"titulo_gancho": f"Momento simulado {n}", "ganchos_alternativos": ["Opção B", "Opção C"],
                           "descricao": "Teste de descrição.", "motivo": "Simulação (sem Claude).",
                           "nota_gancho": 60 + n * 4, "nota_arco": 60, "nota_emocao": 65, "nota_autonomia": 80,
                           "longo": longo, "etiquetas": ["Simulação"], "emojis": [], "comentarios": [],
                           # fala-chave: literal do 1º trecho; o 3º corte cita uma fala que não existe (testa o descarte)
                           "fala_chave": ("frase que ninguém falou nesse vídeo" if n == 3 else
                                          " ".join(grupo[0][3].split()[:8])),
                           "trechos": [{"video": v, "inicio": a, "fim": b} for v, a, b, _ in grupo]})
        return {"cortes": cortes}
    if "cenas" in req:
        return {"titulos": ["TÍTULO SIMULADO 1", "TÍTULO 2", "TÍTULO 3"], "descricao": "Descrição simulada.",
                "momento_thumbnail": {"video": segs[0][0], "inicio": segs[0][1], "fim": segs[0][2]} if segs else
                {"video": "V1", "inicio": 0, "fim": 1},
                "cenas": [{"video": v, "inicio": a, "fim": b, "capitulo": f"Parte {i // 3 + 1}"}
                          for i, (v, a, b, _) in enumerate(segs)]}
    if "avaliacoes" in req:
        ids = re.findall(r'"id": "(C\d+)"', pedido if isinstance(pedido, str) else "")
        return {"avaliacoes": [{"id": i, "veredito": "aprovar", "nota": 78, "problemas": ["(simulação)"],
                                "trechos_corrigidos": []} for i in ids]}
    if "guia" in req:
        return {"guia": "## Gancho\n(simulação)\n## O que copiar no canal do Danilo\n- (simulação)",
                "resumo": "Guia simulado."}
    if "aprovado" in req:
        return {"nota": 80, "aprovado": True, "problemas": []}
    if "ops" in req:
        return _chat(pedido)
    if req == {"frase"}:                                  # teste de conexão
        return {"frase": "F2"}
    raise ValueError("schema desconhecido na simulação")


def _chat(pedido) -> dict:
    """Chat do Destaq Cut: um texto na primeira fala que foi junto (ou na agulha), citando o começo do pedido."""
    import json
    try:
        d = json.loads(pedido)
    except (TypeError, ValueError):
        d = {}
    nada = {"em": "nenhum", "frase": "", "palavras": "", "tempo": ""}
    cod, fala = next(iter((d.get("falas") or {}).items()), ("", ""))
    quando = dict(nada, em="fala", frase=cod, palavras=" ".join(fala.split()[:3])) if cod else dict(nada, em="agulha")
    citado = " ".join(str(d.get("pedido") or "").split()[:4])
    op = {"op": "texto.inserir", "quando": quando, "ate": nada, "todas": False, "alvo": "", "texto": "TESTE", "de": "",
          "opcao": "branco", "etiqueta": "", "do_pedido": citado}
    return {"ops": [op], "pergunta": "", "nao_deu": "", "resumo": "(simulação)"}
