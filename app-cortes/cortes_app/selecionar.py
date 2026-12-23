"""Escolha dos momentos (cortes) e roteiro de edição (vídeo longo) com o Claude, e o crítico editorial."""
import json
import re
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import anthropic

from . import config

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


def _cliente(cfg: dict):
    chave = (cfg.get("anthropic_api_key") or "").strip()
    # sem internet: desiste de conectar em 30 s (e o lote segue no modo sem IA); a resposta em si pode demorar
    try:
        tempo = anthropic.Timeout(900.0, connect=30.0)       # o mesmo httpx que o SDK usa (httpx ou httpx2)
    except Exception:  # noqa: BLE001
        tempo = 900.0
    return anthropic.Anthropic(api_key=chave, timeout=tempo) if chave else anthropic.Anthropic(timeout=tempo)


# Preço por milhão de tokens (entrada, saída) em US$ — tabela pública da Anthropic (dez/2026)
PRECOS = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
NOMES_MODELOS = {"claude-opus-5-5": "Opus 5.5 (melhor)", "claude-sonnet-5-5": "Sonnet 5.5 (equilíbrio)",
                 "claude-haiku-5-5": "Haiku 5.5 (econômico)"}


def _arquivo_uso() -> Path:
    return config.DADOS / "uso_ia.json"


def registrar_uso(modelo: str, entrada: int, saida: int, usd: float | None, via: str) -> None:
    """Guarda o gasto de cada chamada (para o medidor de gastos e o limite mensal)."""
    import time as _t
    if usd is None:
        pe, ps = PRECOS.get(modelo, PRECOS["claude-opus-5-5"])
        usd = entrada / 1e6 * pe + saida / 1e6 * ps
    with config.trava(_arquivo_uso()):
        dados = []
        if _arquivo_uso().exists():
            for _ in range(5):
                try:
                    dados = json.loads(_arquivo_uso().read_text(encoding="utf-8"))
                    break
                except (json.JSONDecodeError, OSError):
                    _t.sleep(0.1)
            else:
                return      # não consegui ler: melhor perder este registro do que apagar o histórico do mês
        dados.append({"quando": _t.time(), "mes": _t.strftime("%Y-%m"), "modelo": modelo, "entrada": int(entrada),
                      "saida": int(saida), "usd": round(float(usd), 5), "via": via})
        try:
            config.gravar_atomico(_arquivo_uso(), json.dumps(dados[-5000:], ensure_ascii=False))
        except OSError:
            pass


def uso_do_mes(mes: str | None = None) -> dict:
    import time as _t
    mes = mes or _t.strftime("%Y-%m")
    try:
        dados = json.loads(_arquivo_uso().read_text(encoding="utf-8")) if _arquivo_uso().exists() else []
    except (json.JSONDecodeError, OSError):
        dados = []
    do_mes = [d for d in dados if d.get("mes") == mes]
    return {"mes": mes, "chamadas": len(do_mes),
            "usd_api": round(sum(d["usd"] for d in do_mes if d.get("via") == "api"), 4),
            "usd_assinatura_equivalente": round(sum(d["usd"] for d in do_mes if d.get("via") == "assinatura"), 4)}


def estimar_custo(minutos_video: float, critico: bool = True, n_cortes: int = 7) -> list:
    """Estimativa de tokens e custo (US$) de um lote, por modelo. Base: ~260 tokens de transcrição por minuto de
    vídeo falado, ~2,5 mil de instruções, ~600 tokens de resposta por corte + o raciocínio do modelo."""
    transcricao = 260 * minutos_video
    entrada = 2500 + transcricao
    saida = 600 * n_cortes + 4000                    # resposta + raciocínio (thinking é cobrado como saída)
    if critico:
        entrada += 2500 + transcricao + 300 * n_cortes
        saida += 250 * n_cortes + 2500
    out = []
    for modelo, (pe, ps) in PRECOS.items():
        usd = entrada / 1e6 * pe + saida / 1e6 * ps
        out.append({"modelo": modelo, "nome": NOMES_MODELOS[modelo], "tokens_entrada": int(entrada),
                    "tokens_saida": int(saida), "usd": round(usd, 4), "lotes_com_10_usd": int(10 / usd) if usd else None})
    return out


class SemIA(RuntimeError):
    """O app está no modo offline (sem Claude): quem chamou usa a heurística."""


def caminho_claude_code(cfg: dict | None = None) -> str | None:
    """Onde está o Claude Code: configuração, pasta do app no D: ou o PATH."""
    cfg = cfg or {}
    raiz = config.BASE.parent
    proprio = cfg.get("claude_code_caminho") or ""
    # só aceita um caminho configurado se estiver dentro da pasta do app (segurança)
    if proprio and raiz.resolve() not in Path(proprio).resolve().parents:
        proprio = ""
    candidatos = [proprio, os.environ.get("CORTES_CLAUDE", ""),
                  str(raiz / "ferramentas" / "claude" / "claude.exe"), str(raiz / "ferramentas" / "claude" / "claude")]
    for c in candidatos:
        if c and Path(c).is_file():
            return c
    return shutil.which("claude")


def status_claude_code(cfg: dict) -> dict:
    """{instalado, logado, versao}. 'logado' é uma estimativa (existe credencial na pasta de configuração)."""
    exe = caminho_claude_code(cfg)
    if not exe:
        return {"instalado": False, "logado": False, "versao": ""}
    versao = ""
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        versao = r.stdout.decode("utf-8", "replace").strip()
    except Exception:
        pass
    pasta = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    logado = (pasta / ".credentials.json").exists() or bool(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"))
    return {"instalado": True, "logado": logado, "versao": versao}


def _via_claude_code(cfg: dict, sistema: str, pedido, schema: dict, timeout: int = 1800) -> dict:
    """Usa o Claude Code instalado no PC (assinatura do Claude da usuária, sem custo de API)."""
    exe = caminho_claude_code(cfg)
    if not exe:
        raise RuntimeError("Claude Code não encontrado. Rode o instalador de novo ou veja o guia (Acesso ao Claude).")
    trabalho = config.DADOS / "claude_trabalho"           # pasta vazia: sem CLAUDE.md nem arquivos do projeto
    trabalho.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=trabalho) as tmp:
        tmp = Path(tmp)
        partes, usa_imagem = [], False
        for i, bloco in enumerate(pedido if isinstance(pedido, list) else [{"type": "text", "text": pedido}]):
            if bloco.get("type") == "image":
                import base64
                arq = tmp / f"imagem_{i}.jpg"
                arq.write_bytes(base64.standard_b64decode(bloco["source"]["data"]))
                partes.append(f"[Imagem para analisar: leia o arquivo {arq.name} nesta pasta com a ferramenta Read.]")
                usa_imagem = True
            else:
                partes.append(bloco.get("text", ""))
        (tmp / "sistema.txt").write_text(sistema, encoding="utf-8")
        args = [exe, "-p", "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False),
                "--system-prompt-file", str(tmp / "sistema.txt"), "--no-session-persistence",
                "--effort", cfg.get("esforco", "medium"),
                "--tools", "Read" if usa_imagem else "", "--permission-mode", "dontAsk"]
        if usa_imagem:
            args += ["--allowedTools", "Read"]
        modelo = cfg.get("modelo_claude_code") or cfg.get("modelo_claude") or ""
        if modelo:   # mesma escolha de modelo da configuração (opus/sonnet/haiku), usando o limite da assinatura
            args += ["--model", modelo]
        env = dict(os.environ)
        env.setdefault("PYTHONUTF8", "1")
        try:
            r = subprocess.run(args, input="\n\n".join(partes).encode("utf-8"), capture_output=True, cwd=str(tmp),
                               timeout=timeout, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            raise RuntimeError("O Claude demorou demais para responder. Tente de novo com menos vídeos no lote.")
    saida = r.stdout.decode("utf-8", "replace").strip()
    erro = r.stderr.decode("utf-8", "replace").strip()
    try:
        dados = json.loads(saida.splitlines()[-1] if saida else "{}")
    except json.JSONDecodeError:
        dados = {}
    texto = " ".join([saida[-600:], erro[-600:]]).lower()
    if r.returncode != 0 or dados.get("is_error"):
        if any(k in texto for k in ("login", "not logged", "authenticat", "unauthorized", "401")):
            raise RuntimeError("O Claude Code não está conectado à sua conta. Abra 'Entrar no Claude' no menu do app.")
        if any(k in texto for k in ("usage limit", "rate limit", "limit reached", "5-hour", "weekly")):
            raise RuntimeError("O limite de uso da sua assinatura do Claude acabou por agora. "
                               "Tente mais tarde (ou use o modo sem IA).")
        raise RuntimeError(f"O Claude Code falhou: {(dados.get('result') or erro or saida)[-500:]}")
    try:
        u = dados.get("usage") or {}
        registrar_uso(cfg.get("modelo_claude", "claude-opus-5-5"),
                      int(u.get("input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0))
                      + int(u.get("cache_creation_input_tokens", 0)), int(u.get("output_tokens", 0)),
                      dados.get("total_cost_usd"), "assinatura")
    except Exception:
        pass
    if isinstance(dados.get("structured_output"), dict):
        return dados["structured_output"]
    resultado = (dados.get("result") or "").strip()
    if resultado.startswith("```"):
        resultado = resultado.strip("`")
        resultado = resultado[resultado.find("{"):]
    try:
        return json.loads(resultado[resultado.find("{"): resultado.rfind("}") + 1])
    except (json.JSONDecodeError, ValueError):
        raise RuntimeError("O Claude devolveu uma resposta fora do formato esperado. Tente analisar de novo.")


def chamar_claude(cfg: dict, sistema: str, pedido, schema: dict, max_tokens: int = 16000) -> dict:
    """Uma chamada com saída JSON garantida pelo schema. 'pedido' pode ser texto ou lista de blocos.
    Acesso (cfg['acesso_claude']): 'assinatura' (Claude Code no PC, padrão), 'api' (chave) ou 'offline'."""
    if os.environ.get("CORTES_SIMULAR"):          # só para testes, sem chave
        from . import simulador
        return simulador.responder(schema.get("required", []), pedido)
    acesso = cfg.get("acesso_claude", "assinatura")
    if acesso == "offline":
        raise SemIA("Modo sem IA")
    if acesso == "assinatura":
        return _via_claude_code(cfg, sistema, pedido, schema)
    limite = float(cfg.get("limite_mensal_usd") or 0)
    if limite > 0 and uso_do_mes()["usd_api"] >= limite:
        raise RuntimeError(f"O limite de gasto do mês com a IA (US$ {limite:.2f}) foi atingido")
    try:
        # streaming: obrigatório para respostas grandes e evita tempo limite em análises longas
        with _cliente(cfg).beta.messages.stream(
            model=cfg.get("modelo_claude", "claude-opus-5-5"),
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",          # se o modelo recusar, o próprio servidor tenta outro
            output_config={"effort": cfg.get("esforco", "medium"),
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
    try:
        u = resp.usage
        registrar_uso(cfg.get("modelo_claude", "claude-opus-5-5"),
                      (u.input_tokens or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0)
                      + (getattr(u, "cache_creation_input_tokens", 0) or 0), u.output_tokens or 0, None, "api")
    except Exception:
        pass
    if resp.stop_reason == "refusal":
        raise RuntimeError("O Claude se recusou a analisar este material.")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("A resposta do Claude foi cortada (limite de tamanho). Tente com menos vídeos por lote.")
    texto = "".join(b.text for b in resp.content if b.type == "text")
    try:
        return json.loads(texto or "{}")
    except json.JSONDecodeError:
        raise RuntimeError("O Claude devolveu uma resposta fora do formato esperado. Tente analisar de novo.")


_MARCA_LIXO = {"gps": "[GPS/APP] ", "oracao": "[ORAÇÃO] ", "cortesia": "[CORTESIA] "}


def _linhas_frases(tr: dict, neutro: bool = False) -> list:
    """Uma linha por FRASE (o segmento do Whisper às vezes junta 28 s numa linha), com o lixo marcado."""
    try:
        from .heuristica import frases
        fs = frases(tr, neutro=neutro)
    except Exception:  # noqa: BLE001
        fs = []
    if not fs:
        return [(s["ini"], f"[{s['ini']:.1f}-{s['fim']:.1f}] {s['texto']}") for s in tr["segmentos"]]
    return [(f["ini"], f"[{f['ini']:.1f}-{f['fim']:.1f}] {_MARCA_LIXO.get(f.get('lixo') or '', '')}{f['texto']}")
            for f in fs]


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
        partes.append(f"### {v['id']} — {v['nome']} — {tr['duracao']:.0f} s — {orient}{hora}")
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
    if longos > 0:
        quantos += (f"Pelo menos {longos} devem ter mais de {minimo:.0f} s de conteúdo somando os trechos depois de tirar as "
                    "pausas (se o material permitir, sem encher linguiça); os demais entre 20 e 60 s.")
    elif not cfg.get("duracao_alvo"):
        quantos += "Cada um entre 20 e 60 s de conteúdo, depois de tirar as pausas (sem encher linguiça)."
    pedido = quantos + "\n\n" + _transcricoes(videos, cfg)
    alvo = float(cfg.get("duracao_alvo") or 0)
    if alvo:
        pedido += (f"\n\nDURAÇÃO PEDIDA PELA PESSOA (vale mais que as durações acima): TODOS os cortes com cerca de {alvo:.0f} s de conteúdo, "
                   f"entre {alvo * 0.85:.0f} e {alvo * 1.2:.0f} s, somando os trechos e já sem as pausas. Para chegar lá, comece antes (o contexto) e "
                   "termine depois (a reação e o desfecho), ou junte trechos do mesmo assunto; nunca silêncio nem repetição. Mais curto, só se "
                   "o assunto não render mesmo, e diga isso em \"motivo\".")
    minutos = sum(float((v.get("transcricao") or {}).get("duracao") or 0) for v in videos) / 60
    esperado = min(n + reservas, max(1, int(minutos * 60 / max(70.0, alvo))))
    if esperado < n + reservas:              # 1.8.2: pouco material não é motivo para desistir cedo (4 min e meio davam 2)
        pedido += (f"\n\nSão {minutos:.1f} min de material: percorra o vídeo INTEIRO, do começo ao fim, e procure por volta de {esperado} "
                   "momento(s) diferente(s): cada assunto, reação, valor ou virada pode ser um corte. A pessoa quer ter opções para escolher: "
                   "devolva também os medianos, com a nota honesta. Só devolva menos se não houver mesmo outro momento.")
    from . import pedido as _pedido          # 1.4.1: "O que você quer neste vídeo?" (prioridade de conteúdo)
    extra = _pedido.bloco(cfg.get("pedido", ""))

    def chamar(texto):
        return chamar_claude(cfg, prompt_base(cfg) + regras + tarefa_cortes(cfg) + extra, texto,
                             _pedido.com_aviso(SCHEMA_CORTES) if extra else SCHEMA_CORTES,
                             max_tokens=min(32000, 16000 + 1000 * extras))
    res = chamar(pedido)
    if extra:
        cfg["_aviso_pedido"] = _pedido.ler_aviso(res)
    try:
        cortes = _cortes_validos(res, videos)
    except SemCorte:             # 1.8.1: acontece em vídeo curto ("não há 5 cortes, então nenhum"): pede uma vez mais, com o mínimo claro
        res = chamar(pedido + "\n\nATENÇÃO: a resposta anterior veio sem nenhum corte aproveitável. Devolva pelo menos 1: o melhor momento do "
                     "material, mesmo que o vídeo seja curto ou o corte não chegue à duração pedida (dê a nota que ele merece). Em \"trechos\", "
                     f"use só estes vídeos: {', '.join(v['id'] for v in videos)}; e os tempos em segundos, como na transcrição.")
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


class SemCorte(RuntimeError):
    """O Claude respondeu, mas sem nenhum corte aproveitável (lista vazia ou trechos fora do vídeo)."""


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
            try:
                c[k] = int(max(0, min(100, float(c.get(k, 0)))))
            except (TypeError, ValueError):
                c[k] = 0
        out.append(c)
    if not out:
        raise SemCorte("O Claude viu o vídeo, mas não indicou nenhum corte que desse para usar")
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
    pedido = f"Duração alvo do vídeo final: {alvo} (se o material permitir).\n\n" + _transcricoes(videos, cfg)
    from . import pedido as _pedido          # 1.4.1: "O que você quer neste vídeo?" (prioridade de conteúdo)
    extra = _pedido.bloco(cfg.get("pedido", ""))
    res = chamar_claude(cfg, prompt_base(cfg) + regras + tarefa_edicao(cfg) + extra, pedido,
                        _pedido.com_aviso(SCHEMA_EDICAO) if extra else SCHEMA_EDICAO, max_tokens=32000)
    if extra:
        cfg["_aviso_pedido"] = _pedido.ler_aviso(res)
    return res


def criticar(cortes: list, videos: list, cfg: dict, regras: str) -> dict:
    """Crítico editorial: devolve {id: {veredito, nota, problemas, trechos_corrigidos}}."""
    propostas = [{k: c[k] for k in ("id", "titulo_gancho", "descricao", "trechos")} |
                 {"duracao_s": c.get("duracao"), "fala_chave": c.get("fala_chave", "")} for c in cortes]
    pedido = ("PROPOSTAS DE CORTE:\n" + json.dumps(propostas, ensure_ascii=False, indent=1)
              + "\n\nTRANSCRIÇÃO ORIGINAL:\n" + _transcricoes(videos, cfg))
    if cfg.get("duracao_alvo"):
        pedido += (f"\n\nA pessoa pediu cortes de cerca de {float(cfg['duracao_alvo']):.0f} s: não rejeite por estar perto disso, nem corrija os trechos para "
                   "menos de 85% ou mais de 120% dessa duração.")
    from . import pedido as _pedido
    res = chamar_claude(cfg, prompt_critico(cfg) + regras + _pedido.bloco(cfg.get("pedido", ""), critico=True), pedido,
                        SCHEMA_CRITICA)
    return {a["id"]: a for a in res["avaliacoes"]}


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
    n_longos = min(n_longos, n)
    ativos = [c for c in cortes if c.get("aprovado", True)]
    alvo = float(cfg.get("duracao_alvo") or 0)

    def longe(c):          # 1.8.2: a pessoa pediu uma duração: quem está perto dela vai para a fila antes de quem só tem nota maior
        d = float(c.get("duracao_estimada") or c.get("duracao") or 0)
        return 0 if not alvo or not d or 0.8 * alvo <= d <= 1.25 * alvo else 1 if 0.55 * alvo <= d <= 1.6 * alvo else 2
    # rebaixado (o acabamento não fechou bem sem ficar curto) só entra se faltar corte (longo também)
    def rebaixado(c):
        return bool(c.get("rebaixado")) or any(str(a).startswith(("Rebaixado para a reserva", AVISO_REBAIXADO_NA_FILA))
                                               for a in c.get("avisos") or [])
    longos = sorted([c for c in ativos if c.get("longo") and not c.get("alerta_longo")],
                    key=lambda c: (rebaixado(c), longe(c), -c.get("forca", 0)))
    escolhidos = longos[:n_longos]
    resto = sorted([c for c in ativos if c not in escolhidos], key=lambda c: (rebaixado(c), longe(c), -c.get("forca", 0)))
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
    anunciar_partes(cortes, cfg)
    return sorted(cortes, key=lambda c: (c.get("horario") or "99", -c.get("forca", 0)))


_PREFIXO_PARTE = re.compile(r"^(?:PARTE [12](?:/2)? · [^·]*· |Parte 1 · a parte 2 sai (?:hoje|às \d+h\d*) · |"
                            r"Parte 2 · a parte 1 está no perfil · )")
AVISO_PARTE_FORA = "A outra parte desta história não está entre os vídeos para postar: poste as duas ou nenhuma."
AVISO_PARTE_ORDEM = "A Parte 2 está marcada para antes da Parte 1: troque os horários."


def anunciar_partes(cortes: list, cfg: dict | None = None) -> list:
    """Cortes em par ("Parte 1/2"): o público precisa saber. Põe na descrição "PARTE 1 · A PARTE 2 SAI ÀS 21H ·" e
    "PARTE 2 · A PARTE 1 ESTÁ NO PERFIL ·" (sem duplicar se já tiver), e avisa no corte quando uma parte ficou fora
    dos vídeos para postar ou a Parte 2 vem antes da Parte 1. Refeito a cada agendamento (e na edição da tela).
    Fora do canal de motorista (`cfg` do lote) o recado sai em letra normal: "Parte 1 · a parte 2 sai às 21h ·"."""
    from . import canais
    normal = bool((cfg or {}).get("canal")) and not canais.eh_motorista(cfg, cfg["canal"])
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
                    recado = f"PARTE 1 · A PARTE 2 SAI ÀS {h} · " if h else "PARTE 1 · A PARTE 2 SAI HOJE · "
                    if normal:                  # "09H" → "9h", "00H30" → "0h30"
                        recado = "Parte 1 · a parte 2 sai " + ("às " + re.sub(r"^0(?=\d)", "", h.lower()) if h else "hoje") + " · "
                    desc = recado + desc
                elif n == 2:
                    desc = ("Parte 2 · a parte 1 está no perfil · " if normal else "PARTE 2 · A PARTE 1 ESTÁ NO PERFIL · ") + desc
        c["descricao"] = desc
        if avisos:
            c["avisos"] = avisos
        else:
            c.pop("avisos", None)
    return cortes
