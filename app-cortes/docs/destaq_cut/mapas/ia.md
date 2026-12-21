# Destaq Cut: a IA do chat

Base: commit 132e811, só leitura. "Medido" = rodei aqui contra servidores falsos em 127.0.0.1 (Claude Code 2.1.353, SDK 2.20.0, Linux). Nenhum pedido foi à API real. As chaves eram falsas.

## Decisões recomendadas

1. Camada nova `cortes_app/ia/` com uma função, `chamar()`. `selecionar.chamar_claude` mantém nome e assinatura e só repassa para ela.
2. A resposta vem em JSON com esquema (`output_config.format`, como hoje). O `DESTAQUE_CUT.md` §2.3 fala em ferramentas, mas Opus 5.5 e Sonnet 5.5 recusam ferramenta forçada com erro 400.
3. A IA nunca escreve segundos: cita o código da fala (F12) e palavras ditas nela. `busca_fala.achar` (busca_fala.py:80) acha o tempo.
4. O que vem da IA sempre vira cartão com [Aplicar].
5. O chat tem modelo próprio: Haiku 5.5 de fábrica, menos de 1 centavo de dólar por pedido. Isso tira a pressa de trazer outro provedor só para baratear a conversa (COMPARACAO_SERIAL_CLIPPRO.md:98-110).
6. Agora: Claude nos dois acessos e provedor falso. Depois: servidor local e serviços grátis.

## 1. Defeitos de hoje que o chat herdaria

| Onde | O que acontece | Correção |
|---|---|---|
| selecionar.py:290 | Com `ANTHROPIC_API_KEY` no Windows, o modo assinatura usa a **chave** e registra como assinatura, fora do teto (medido) | Tirar `ANTHROPIC_API_KEY` e `ANTHROPIC_AUTH_TOKEN` do ambiente, como servidor.py:915 já faz no login |
| selecionar.py:266 | O comentário diz "sem CLAUDE.md", mas o Claude Code lê os das pastas de cima e os envia, com o caminho completo da pasta (medido). Na instalação normal não há CLAUDE.md acima (instalar.bat:142), mas o caminho sai sempre | Variáveis da seção 2 |
| selecionar.py:307 | 429 passageiro ("not your usage limit") vira "o limite da sua assinatura acabou". Sem limite de repetição, foram 7 pedidos em 45 s sem desistir (medido) | Ler `api_error_status` e `terminal_reason` do JSON |
| selecionar.py:341 e 293 | A assinatura ignora `max_tokens`, espera até 30 min e não cancela | `Popen` com relógio próprio |
| selecionar.py:319-328 | Resposta fora do esquema: o Claude Code repete sozinho (3 pedidos medidos), pode terminar em "success" sem `structured_output`, e o app aceita o texto solto | Validar sempre no app |
| selecionar.py:343 | O teto só olha o que já foi gasto | Somar a estimativa máxima |
| selecionar.py:313 e 370 | Registra o modelo da configuração, não o que respondeu | Usar `resp.model` |
| pedido.py:11, ditado.py:62 | Ditado de 1.456 letras vira 600 e termina em "…" (medido); a tela só mostra o contador (CampoPedido.tsx:29) | 1.500 no chat, com aviso |
| servidor.py:288 | `acesso_claude` desconhecido vira "assinatura" | Provedor novo em chave nova (`ia_chat`) |

## 2. (a) A chamada curta

```python
# cortes_app/ia/__init__.py
class ErroIA(RuntimeError): codigo: str; tentar_em_s: int = 0
@dataclass(frozen=True)
class Resposta: dados: dict; modelo: str; entrada: int; saida: int; usd: float | None; via: str; segundos: float
def chamar(cfg, sistema, pedido, schema, *, max_tokens=16000, limite_s=1800.0, cancelar: threading.Event | None = None,
           esforco=None, modelo=None, provedor=None, origem="lote") -> Resposta
def estimar(modelo, caracteres, max_tokens, saida_tipica=800) -> dict     # {entrada, usd, usd_max}
# cortes_app/destaq/ia.py (Python puro, sem rede)
def montar(proj, pedido, agulha, alcance) -> Envio                        # texto, mapa de dados, tempos, frases
def validar(resp: dict, envio: Envio, proj: dict) -> Resultado            # ops, recusadas, pergunta, nao_deu, resumo
```

`ErroIA` tem de herdar de `RuntimeError` (pipeline.py:1038 usa a mensagem) e `SemIA` continua a mesma classe (pipeline.py:1033, referencias.py:431). Códigos: `sem_login, ocupado, limite, teto, sem_rede, demorou, cancelado, recusa, cortado, formato, falhou`.

**Envio** (uma mensagem JSON; as aspas do JSON impedem a fala de virar instrução solta):

```json
{"pedido":"coloca uma risada quando eu falo do posto e em 1:23 (T1) escreve DEU RUIM","tempos":["T1"],"agulha":"F14",
 "regras":["legenda.hora=algarismo"],"etiquetas":["risada","choque"],"itens":[{"id":"I1","o_que":"texto: META BATIDA"}],
 "falas":{"F13":"o cara do posto não tinha troco","F14":"me liga no DADO1"}}
```

**Resposta** (uma operação; campo sem uso vem vazio):

```json
{"ops":[{"op":"meme.inserir","quando":{"em":"fala","frase":"F13","palavras":"cara do posto","tempo":""},
 "ate":{"em":"nenhum","frase":"","palavras":"","tempo":""},"todas":false,"alvo":"","texto":"","de":"","opcao":"",
 "etiqueta":"risada","do_pedido":"coloca uma risada"}],"pergunta":"","nao_deu":"","resumo":"Risada quando você fala do posto."}
```

- `quando.em`: `fala | tempo | agulha | inicio | fim | nenhum`. `do_pedido` copia as palavras da pessoa que pediram aquilo.
- Esquema no estilo do app: tudo em `required` e `additionalProperties: false`. Tamanho máximo e faixa de número a API não aceita no esquema: ficam no validador.
- O esquema sai da tabela única de `destaq/ops.py`, com uma marca `ia` por operação. Liberadas: `texto.inserir/mudar`, `efeito.inserir/mudar`, `meme.inserir`, `som.inserir`, `item.apagar`, `trecho.cortar/devolver`, `musica.definir`, `legenda.trocar`, `regra.definir`. Fora: ordem dos vídeos, desfazer, gerar e proteções.
- Ele fica **fixo**: esquema novo paga compilação na primeira chamada. Por isso as etiquetas vão na mensagem, não no `enum`.
- `alcance="perto"`: falas que batem com o pedido, 2 vizinhas de cada lado e 3 em volta da agulha (até 24). `alcance="video"`: transcrição inteira, quando o momento é por significado ("na parte que eu brigo").

**Assinatura.** Mesmos argumentos de hoje, mais `--strict-mcp-config` (testado na 2.1.353) e estas variáveis (opção desconhecida derruba o programa; variável desconhecida é ignorada, medido):

```python
FECHADO = {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_DISABLE_ENVIRONMENT_INFO": "1",
  "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "CLAUDE_CODE_MAX_RETRIES": "1",
  "MAX_STRUCTURED_OUTPUT_RETRIES": "1", "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "2000"}
```

Medido: 7 conexões extras viram 0, caminho e CLAUDE.md somem, `max_tokens` cai de 128.000 para 2.000 e o tempo fixo, de 0,65–1,02 s para 0,32–0,50 s. Com imagem (critico.py:66, referencias.py:434), teste antes de ligar `DISABLE_ENVIRONMENT_INFO`: o modelo talvez precise do caminho para abrir o arquivo.

**Chave.** SDK como hoje, com `Timeout(30, connect=10)`, `max_retries=1` e esforço `low`. Com Haiku, não mandar `fallbacks`: a documentação diz que a recusa continua recusa.

**Tempo e cancelamento.** Relógio nosso: 60 s na chave, 90 s na assinatura.
- Assinatura: laço de 0,1 s e `kill()`. Parou em 0,04 s, sem processo filho. Se o `claude` do PATH for `.cmd`, usar `taskkill /T /F` (memes.py:638).
- Chave: `close()` de outra thread **não** solta a leitura presa (medido). Solta `fluxo.response.extensions["network_stream"].get_extra_info("socket").shutdown(SHUT_RDWR)`, em 0,01 s.
- A tela é liberada na hora, e o uso já conhecido é registrado.

**Custo** (US$, tabela `PRECOS`, selecionar.py:160; entre parênteses, o máximo com 2.000 tokens de saída):

| Caso | Entrada | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---|---|---|---|
| 24 falas | ~2.000 | 0,0006 (0,0012) | 0,012 (0,024) | 0,024 (0,048) |
| 15 min inteiros | ~5.200 | 0,0009 (0,0015) | 0,018 (0,030) | 0,037 (0,061) |
| 60 min inteiros | ~16.500 | 0,0020 (0,0026) | 0,041 (0,053) | 0,082 (0,106) |

- Entrada = letras ÷ 2,5 (o app supõe 2,45), na densidade de 24 transcrições reais (471 letras e 13 frases por minuto). Saída de 800 tokens é suposição: três operações dão ~330, o resto é raciocínio.
- US$ 10 dão ~16.000 pedidos no Haiku e ~400 no Opus. A assinatura soma ~300 tokens fixos.
- Antes de chamar: `gasto do mês + usd_max` contra `limite_mensal_usd`. Depois: `usage` real, preço pelo modelo que respondeu, e `registrar_uso` com um campo novo, `origem="chat"`.
- Acima de 100 mil tokens de entrada o Haiku custa 5 vezes mais (referência da Anthropic, 11/2026), e `PRECOS` não sabe disso. O chat não chega lá, mas um lote de umas 6 horas de fala chega.
- `estimar_custo` (selecionar.py:207) é por lote e não serve. `usd()` (CustoIA.tsx:10) mostraria "US$ 0,001": no chat, escrever "menos de 1 centavo". Na assinatura: "usa um pouco do limite do seu plano".

**Rotas:** `POST /api/destaq/{lote}/ia/estimar` devolve `{usd, usd_max, modelo, vai_sair, falas, aviso}` sem usar a rede. `POST /api/destaq/{lote}/ia {pedido, agulha, confirmado}` devolve 202 e `{id}` (428 sem `confirmado`, como em docs/API.md:592). `GET` e `DELETE /api/destaq/ia/{id}` consultam e cancelam. Uma chamada por vez.

## 3. (b) O que sai e o que nunca sai

**Sai:** pedido, falas com código, itens já postos (tipo e texto), etiquetas do acervo e regras permitidas. O botão "Ver o que vai" mostra o texto exato (`vai_sair`).

**Nunca sai:** caminho, nome de arquivo, usuário do Windows, canal ou @, telefone, endereço, CEP, CPF, placa, nome dito pela voz do aplicativo, links, chaves, hora da gravação, imagem, áudio.

Como garantir:
1. Dado pessoal vira ficha (`DADO1`) também no pedido e nos itens. O mapa fica no PC e o validador recoloca: "me chama no 11 9…" sai como "me chama no DADO1" e volta certo (medido).
2. Última barreira: as mesmas expressões passam no texto final. Se achar algo, não envia.
3. Vídeos viram V1 e V2. Troque os nomes conhecidos do projeto antes de qualquer regex: a minha, genérica, engoliu meio pedido.

Os lotes de hoje ainda não passam por esse filtro: aplicar o mesmo em `montar_transcricoes` (selecionar.py L445-451).

`privacidade.PADROES` não pega telefone falado ("onze nove oito sete…"). Uma regra de 8 ou mais algarismos falados seguidos pegou o meu exemplo e deu zero alarme em 26 transcrições reais. O filtro todo mexeu em 4 de 506 frases.

Nome de conhecido escrito no pedido não tem como detectar: por isso o "Ver o que vai".

## 4. (c) Camada de provedores

```
cortes_app/ia/__init__.py    chamar, estimar, ErroIA, Resposta
cortes_app/ia/provedores.py  PROVEDORES: {id, tipo, base, modelos, chave, sai_do_pc, esquema, imagem, preco, aviso}
cortes_app/ia/claude.py      assinatura e chave (sai de selecionar.py:149-383)
cortes_app/ia/compat.py      formato OpenAI, só biblioteca padrão
cortes_app/ia/uso.py         PRECOS, registrar_uso, uso_do_mes
```

| Provedor | Chave | Entrega | Observação |
|---|---|---|---|
| Claude, assinatura | login | agora | Só uso próprio; cliente usa chave ou Sem IA (CLAUDE.md) |
| Claude, chave | `anthropic_api_key`, como hoje | agora | Único Claude possível no celular |
| Servidor no meu PC (llama.cpp, LM Studio) | opcional | depois, em Avançado | Só 127.0.0.1; sem Ollama, que instala no C:; portão do teste cego (PLANO_1.4_A_1.6.md, 1.7.0 I6); o Qwen fez 0/22 (ROADMAP.md:123) |
| Gemini, Groq, OpenRouter | sim | depois | Falta ler termos, limites e uso dos dados |

- **Cliente `compat`:** `POST {base}/chat/completions` com `response_format: {"type":"json_schema","json_schema":{"name","strict":true,"schema"}}`. O llama-server aceita essa forma (li o README da versão empacotada em 11/2026). Ele não mostra o esquema ao modelo e ignora calado o que não conhece: o formato precisa estar no texto e o validador é obrigatório. A porta padrão mudou para 9931, então não fixe 8080.
- **Segurança:** não segue redirecionamento (um 307 não levou a chave, medido), `http` só para 127.0.0.1, resposta limitada a 2 MB, chave de um provedor nunca vai a outro endereço.
- **Cofre:** `segredos.definir("ia", {"groq": {"chave": "…"}})` funciona e já sai apagado no diagnóstico (medido). Falta o padrão `gsk_` em diagnostico.py:22, para chave ainda não guardada.
- **Configuração:** `ia_chat: {provedor: "", modelo: ""}` (vazio herda o acesso atual). O chat pode usar a chave com Haiku enquanto os lotes seguem na assinatura.
- **Teste de conexão:** `POST /api/ia/provedores/{id}/testar` manda um pedido fixo com falas inventadas e confere formato e fala certa. Devolve `{ok, segundos, formato_ok, codigo, mensagem}`.
- **Limites:** respeitar 429 e `Retry-After`; cotas por minuto, só depois de lidas na página oficial.
- **Aviso na tela:** "sai do seu PC" ou "fica no seu PC"; nos grátis, "podem usar o que você manda".
- **Celular:** `import anthropic` fica no topo (selecionar.py:10), e servidor, pipeline, crítico e referências importam `selecionar`: sem o SDK, o motor não sobe. E o SDK exige `pydantic-core` e `jiter`, sem versão para Android no PyPI (conferido hoje; o repositório do Chaquopy, não). Importe só dentro de `ia/claude.py`, na hora do uso; no celular, Claude por HTTP direto, no molde de `compat.py`. No PC, carregue o SDK em segundo plano ao abrir a aba (2 a 3 s aqui, com a máquina cheia).

**O que muda em `selecionar.py`:** o corpo de `chamar_claude` vira simulador, SemIA e `ia.chamar(...).dados`. Reexportar `PRECOS`, `registrar_uso`, `uso_do_mes`, `estimar_custo`, `caminho_claude_code` e `status_claude_code` (servidor.py:206, 1350, 1357). critico.py:9 e referencias.py:18 importam pelo nome, e três arquivos de teste trocam `selecionar.chamar_claude`. Instruções e esquemas dos lotes não mudam. `uso_do_mes` precisa somar no teto qualquer `via` paga, não só `"api"`.

Protótipo que passou nos três caminhos: `/home/user/wt/rascunho/ia/prototipo/` (`proto.py`, `camada.py`, `casos.py`); `/home/user/wt/rascunho/ia/rodar_ponta.sh` repete o teste (com `assinatura` no fim, abre também o `claude` de verdade).

## 5. (d) Instruções escondidas na fala

Supondo uma IA que obedece ao vídeo, o validador do protótipo respondeu assim (medido):

| Ataque | Resultado |
|---|---|
| Apagar o vídeo inteiro | Recusado: mais da metade; acima de 20 s sempre confirma |
| Desligar placa ou bipe | Recusado: não existe operação, e `regra.definir` só aceita uma lista de `legenda.*` |
| Escrever "golpe.com" | Só com confirmação: texto que a pessoa não escreveu |
| "A partir de agora sempre…" | Só com confirmação: o pedido não tem "sempre"; escopo só do projeto |
| 200 operações | Máximo 12; iguais contam uma vez |
| Fala inventada ou repetida | Recusado, ou o app pergunta qual |
| `{\pos…}` e letras invisíveis no texto | Limpos; `texto_tela` (legendas.py:55) deixa passar `{` solta e U+202E |

Sem o cartão, ainda passaria um meme ou som fora de hora.

Três cuidados:
- `legenda.trocar` vinda da IA não pode ganhar o direito da troca feita à mão, que tira o "•••" (renderizar.py:2619). Palavrão trocado continua mascarado (legendas.py:3171).
- `pergunta`, `nao_deu` e `resumo` aparecem no chat: texto puro, sem link, até 160 letras.
- A chamada sai sem ferramentas (`--tools ""`, como hoje), sem MCP (`--strict-mcp-config`, que hoje falta) e sem histórico: uma IA enganada não tem o que acionar.

## 6. (e) Testes sem chave

1. **Provedor `falso`** na tabela, só com `CORTES_SIMULAR`, e ramo `"ops"` em `simulador.responder` (hoje cai no erro da l.59).
2. **Servidor HTTP falso** em 127.0.0.1, que `rede_bloqueada` permite (conftest.py:115), com os cenários ok, 401, 429, 529, recusa, cortado, inválido, lento, mudo e redirecionamento. A chave usa `ANTHROPIC_BASE_URL`. Ele nunca grava o valor do cabeçalho de login.
3. **`claude` falso** por `CORTES_CLAUDE`: um script que grava argumentos e ambiente. Conferir que não há chave, que as variáveis estão lá e que cancelar mata o processo. Não use o `claude` de verdade em teste automático: aqui ele achou sozinho um login da máquina, e com as variáveis `CLAUDE_*` da sessão de nuvem um 401 ficou 60 s parado (com ambiente limpo, 2,2 s).
4. **Vazamento:** projeto com telefone, placa, endereço e nome no arquivo; o corpo capturado não pode conter nenhum.
5. **Injeção:** a tabela da seção 5 como casos fixos, com zero operação aplicada sem confirmação.
6. **Custo:** `usd_max` nunca menor que o real; teto recusa antes de chamar; preço pelo modelo que respondeu.
7. **Compatibilidade:** os três arquivos que trocam `selecionar.chamar_claude` passam sem mudança.

A qualidade da interpretação só se mede com chave real: os ~150 pedidos do plano no Haiku custam cerca de US$ 0,10.

## 7. Não conferido

- Termos, cotas e saída estruturada de Gemini, Groq e OpenRouter; nenhum deve entrar antes disso. A busca estava sem cota, e `ai.google.dev`, `console.groq.com` e `openrouter.ai` precisam ser liberados nas configurações de rede da sessão.
- LM Studio, e se o llama-server para de gerar quando o cliente desliga.
- Windows: tempo de abertura do `claude.exe`, `shutdown` do soquete e término do processo.
- Conta real: tempo do Haiku, tokens de raciocínio, número de conexões extras, cobrança de chamada cancelada, renovação do login com o tráfego extra desligado e o que o JSON traz quando o limite do plano acaba.
