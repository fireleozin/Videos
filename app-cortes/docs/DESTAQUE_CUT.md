# Destaque Cut — premissas e plano (20/12/2026)

Agente de premissas + planejador. O repositório não foi mexido. Código lido: `editor_render.py`, `editor_api.py`,
`narracao.py`, `legendas.py`, `numeros.py`, `valores.py`, `busca_fala.py`, `ditado.py`, `pedido.py`, `canal_opcoes.py`
e `web/src/pages/lote/*`. Também li o `PLANO_1.4_A_1.6.md` (seções "EDITOR COMPLETO" e "DESTAQUE CUT"), o `LEIAME.md`
e a pesquisa de 16/12 (`pesquisa_editor/relatorio.md`).

---

## 0. A constatação que muda o tamanho da Entrega 1

Boa parte do que o Danilo pediu ao CapCut ontem **o app já faz sozinho**. Ele só não sabe disso.

| Pedido dele | O que o app faz hoje | Lacuna |
|---|---|---|
| "Quando falar de grana, deixa o número verde, com R$" | A legenda (inclusive a "branca" da narração, `legendas._r_branca`) pinta o valor em reais de verde (`COR_VERDE #3EE58A`) e escreve "R$ 1.008,69" (`numeros.converter_palavras` + `eh_dinheiro`). Também existe o pop-up de dinheiro. | Nenhuma no comportamento. Falta **mostrar** isso para ele e deixar trocar a cor. |
| "Números em algarismo, não por extenso" | Já é assim desde 10 ("quatrocentos e quatro" vira 404, "cem por cento" vira 100%, ano vira 2026). | Números menores que 10 ficam por extenso ("dois", "três"). |
| "Hora em algarismo" | **Não faz.** `converter_palavras` deixa a hora por extenso de propósito ("onze e meia", "às dez", e também "dez horas", porque `HORA_DEPOIS` casa com "horas"). | Opção nova: hora vira "11h30" / "10h", e duração vira "10 HORAS". |
| "Em tal momento coloca isso" | O editor do corte (1.6) põe zoom, tremor, congelar, replay, velocidade e efeito pronto em tempos do vídeo de origem. A busca na fala (`busca_fala.achar`) acha o momento pela palavra, sem IA. | Não há **texto livre na tela** como camada. Não há um **chat** que transforme a frase em edição. Não há edição à mão fora da revisão de um lote. |

Consequência prática:
- **Já dá para responder ao Danilo hoje:** "verde no dinheiro e números em algarismo o app já faz sozinho; a hora entra
  na próxima".
- **"Hora em algarismo"** é uma mudança pequena: uma opção no `numeros.py` mais testes. Pode sair na 1.6.3 ou numa
  1.6.4, sem esperar o Destaque Cut.

---

## 1. Premissas: o que a dona e o Danilo esperam encontrar e não está no pedido

Fiz o exercício no lugar dele: motorista, leigo, que hoje usa o CapCut no celular e fala com a IA em vez de procurar
botão. Os itens estão em ordem de importância.

1. **Desfazer, refazer e a lista do que eu já pedi.** Cada pedido vira uma linha ("Texto 'R$ 300' verde em 1:23")
   com Desfazer, Ligar/desligar e Ajustar. Sem isso, um erro da IA faz ele recomeçar tudo e desistir.
2. **Ver antes de gerar.** Ele quer ver só aquele momento logo depois de pedir, sem esperar um render de 10 min.
   O botão é "Ver este momento": prévia de uns 8–10 s em volta da mudança.
3. **Pedido que vira REGRA.** Ele vai dizer "dinheiro SEMPRE verde" ou "toda vez que eu falar Uber escreve com U
   maiúsculo". Quando a frase tiver "sempre", "toda vez" ou "nos próximos", o chat pergunta: "Guardar como regra do
   canal?". A regra vai para as opções do canal (`canal_opcoes.py`, que já guarda bipe e placa por canal) e aparece
   numa lista "Regras de edição do canal" que dá para editar.
   - **Decisão em aberto:** a regra vale também para Cortes e Edição completa (ver Pergunta 5).
4. **Salvar e continuar depois.** O projeto salva sozinho, aparece numa lista na aba e abre onde parou.
   - **Risco concreto:** a limpeza automática do disco (`limpeza.py`) e a "lixeira" não podem apagar arquivos de um
     projeto do Destaque Cut em andamento.
5. **Juntar os vídeos dentro do app**, sem passar pelo editor do celular.
   - Ele solta vários arquivos (celular e GoPro), o app põe na ordem da gravação, e dá para arrastar para reordenar
     (`OrdemVideos.tsx` já existe).
   - **E o app NÃO corta nada sozinho.** Hoje a Edição completa "Conversa" tira as pausas. No Destaque Cut, quem manda
     é ele. Por isso o modo padrão precisa ser "**Manter tudo**", que é novo para vídeo com o som do próprio vídeo. A
     narração já tem o "Vídeo já montado", que não corta.
6. **Em pé ou deitado.** Ele escolhe o formato no começo (9:16 para TikTok/Reels, 16:9 para YouTube).
   - Um vídeo deitado num projeto em pé usa o enquadramento no rosto ou o fundo desfocado, que já existem no render.
   - Precisa de um aviso claro quando misturar os dois.
7. **Falar em vez de digitar.** Ele é motorista e já fez isso por voz no CapCut. O microfone do chat usa o `ditado.py`
   (Whisper no PC, sem internet e sem custo). Isso é obrigatório na Entrega 1, não é extra.
8. **Quando o chat erra, corrigir sem brigar com ele.**
   - "Não, é na OUTRA vez que eu falo trezentos": o chat mostra as ocorrências com miniatura e a frase, e ele escolhe.
   - "Um pouquinho antes": empurra ±0,5 s.
   - Clicar no marcador da linha do tempo e arrastar. O chat nunca pode ser o único jeito de consertar.
9. **O chat diz o que não sabe fazer.** Por exemplo: "Isso ainda não dá: tirar o fundo. Dá para: …". Nunca fingir que
   fez. Em pedido que não entendeu, mostra botões de sugestão e, se houver acesso, "Pedir para o Claude (≈ custo)".
10. **Continuar mexendo enquanto o app trabalha.** A transcrição e a procura de placas levam minutos num PC fraco.
    O chat aceita pedidos nessa hora: os que dependem da fala ficam "esperando a fala" e se aplicam sozinhos quando ela
    fica pronta.
11. **O que o app fazia sozinho continua garantido:** placa desfocada desde o 1º quadro, bipe com legenda C*RALHO,
    legenda branca palavra por palavra e HDR convertido. Isso aparece num selo fixo ("Proteções ligadas"), e o chat
    **não** desliga a placa só porque alguém pediu. Desligar continua sendo a chave do canal, com aviso.
12. **Começar "limpo" ou com as sugestões do app.** Quem vem do CapCut espera começar do zero e ir pedindo. A dona
    talvez prefira que o app já entregue meio pronto (legenda, zoom de ênfase, memes automáticos). É uma decisão de
    produto (Pergunta 4).
13. **Ir direto para postar.** O vídeo gerado cai em Prontos e no Publicar, como os outros (já existe).
14. **Expectativa escondida e perigosa: o celular.** Ontem ele editou no celular. Se a rotina dele é editar no celular
    (no carro, nos intervalos), um editor só no PC pode não ser usado. Ver Pergunta 1. Muda a prioridade de tudo.

### Riscos

| Risco | Como tratar |
|---|---|
| **PC do Danilo fraco ou desconhecido**: prévia lenta, transcrição lenta, IA local impossível | Prévia só da janela (540p, ~10 s, no processador se preciso). Transcrição já tem cache. A Entrega 1 **não depende** de IA local nem da placa de vídeo. Medir com o "Teste do PC" que já existe. |
| **A IA errar o TEMPO** | Nem o intérprete nem o Claude escrevem segundos "de cabeça". Eles devolvem uma **âncora**: "quando ele fala 'trezentos conto'", "1:23", "aqui" (agulha), "no começo" ou "no fim". Quem acha o tempo é o app, na transcrição com tempo por palavra (`busca_fala`). Com várias ocorrências, ele escolhe. Sem nenhuma, avisa. |
| **Whisper ouvir errado** ("trezentos" virou "três sentos") | A busca já tolera acento, número e palavra pela metade. Se ainda falhar: "não achei essa fala; toque no momento na linha do tempo". |
| **Custo do Claude** (Danilo tem ~US$ 10/mês) | O chat local resolve os pedidos comuns. O Claude só entra quando o local não entende **e** ele confirma, com o custo estimado antes (o `CustoIA` já existe). Vai só o pedido, um trecho curto da transcrição e o esquema das operações, nunca o vídeo. Modelo padrão: Haiku. A resposta é validada pelo mesmo validador do local. |
| **Briga com o automático** (meme automático em cima do texto que ele pôs) | No Destaque Cut, os automáticos "criativos" (memes, emojis, comentários, zoom de ênfase) começam desligados. Ficam só as proteções e a legenda. Se a dona escolher começar com sugestões (Pergunta 4), elas entram como itens comuns da lista, que dá para apagar. |
| **Escopo inchar** ("igual ao CapCut") | Na Entrega 1 não entram: linha do tempo de várias faixas arrastável, texto movido com o mouse na prévia, quadros-chave, stickers animados, IA local. Ver a seção 4. |
| **Prévia da janela não bater com o final** | A prévia usa o MESMO motor (`renderizar` + `editor_render`), só com menos resolução e uma janela de tempo. Nada de prévia em HTML "parecida" na Entrega 1. **Conferir antes de prometer:** se o render aceita um plano recortado numa janela (um corte temporário com os trechos limitados à janela). Pelo jeito como o plano é feito (trechos + edições em tempo de origem), deve aceitar. |

---

## 2. Vocabulário do intérprete local (sem IA)

Como funciona:
1. Normaliza a frase: sem acento, minúscula, números por extenso viram algarismos (`numeros.py`), gírias comuns.
2. Corta em pedidos ("e", "depois", "também", ponto).
3. Para cada pedido, acha a **AÇÃO**, o **OBJETO**, os **DETALHES** (cor, texto, intensidade) e a **ÂNCORA** (quando).
4. Sai uma ou mais **operações** (seção 3) com uma nota de confiança. Confiança alta: aplica na hora, com Desfazer.
   Confiança média: um cartão "Entendi assim: … [Aplicar] [Não é isso]". Confiança baixa: sugestões ou Claude.

### 2.1 Âncoras ("quando")

| Fala | Âncora |
|---|---|
| "quando eu falar trezentos conto", "na hora que eu falo da Mercedes", "onde eu falo 'bora'" | `{fala: "trezentos conto"}`, resolvida no `busca_fala.achar`. Com várias ocorrências, ele escolhe. |
| "toda vez que eu falar Uber", "sempre que aparecer grana" | `{fala: ..., todas: true}`. "Sempre" também oferece virar regra. |
| "em 1:23", "no minuto 2", "aos 40 segundos" | `{tempo: 83}` (tempo do vídeo final, convertido para tempo de origem) |
| "aqui", "agora", "nesse momento" | `{agulha: true}` (posição do player na hora do pedido) |
| "no começo", "no início", "no final", "no fim" | `{inicio}` / `{fim}` |
| "de 1:10 até 1:25", "do X até o Y" | Intervalo |
| "na parte do posto", "quando aparece a calculadora" | **Não resolve sem IA.** Precisa de visão ou de semântica. Pede para tocar no momento ou manda para o Claude. |

### 2.2 Ações da Entrega 1 (cerca de 10 intenções)

| # | Intenção | Exemplos do jeito do Danilo | Operação |
|---|---|---|---|
| 1 | **Regra de legenda: dinheiro** | "quando falar de grana deixa verde", "dinheiro em verde com o R$", "os valor em verde", "deixa a grana amarela" | `regra.definir legenda.dinheiro {cor, prefixo:"R$"}` |
| 2 | **Regra de legenda: números e hora** | "hora em número", "escreve 10h e não dez horas", "número sempre em número, não por extenso", "até o dois em número" | `regra.definir legenda.hora=algarismo` / `legenda.numeros_pequenos=algarismo` |
| 3 | **Regra de legenda: aparência** | "legenda maior", "legenda mais pra cima", "tira a legenda", "legenda amarela", "sem caixa alta" | `regra.definir legenda.{tamanho, posicao, ligada, cor, caixa}` (só o que o estilo branca já permite) |
| 4 | **Texto na tela** | "quando eu falar trezentos conto coloca 'R$ 300 NO BOLSO' em verde", "em 1:20 escreve META BATIDA", "coloca o título 'Dia 12' no começo" | `texto.inserir {ancora, texto, estilo: branco|verde|tarja, duracao:2.5}` |
| 5 | **Meme ou som do acervo** | "coloca uma risada quando ele cai", "põe aquele som de dinheiro quando eu falo do Pix", "um meme de choque aqui" | `meme.inserir` / `som.inserir {ancora, etiqueta}`. Escolhe na biblioteca pela etiqueta (risada, choque, vergonha, dinheiro…). Com várias opções, mostra 3. |
| 6 | **Efeito no momento** | "dá um zoom quando eu falo isso", "treme a tela aqui", "congela nessa cara", "câmera lenta de 1:10 a 1:14", "acelera essa parte do trânsito", "repete essa parte" | `efeito.inserir {tipo: zoom|tremor|congelar|velocidade|replay|pronto, ...}`. São os tipos que já existem em `editor_render.TIPOS`. |
| 7 | **Cortar ou manter** | "tira a parte que eu tô no posto de 2:10 a 2:40", "corta essa enrolação aqui", "tira o começo até eu falar 'bora'", "volta aquela parte" | `trecho.cortar {intervalo}` / `trecho.devolver` |
| 8 | **Música** | "coloca música", "abaixa a música", "música mais alta", "tira a música", "música animada" | `musica.definir {ligada, volume: menos|mais|%, clima}`. Usa a escolha de música que já existe. |
| 9 | **Trocar palavra na legenda** | "onde tá 'uber' escreve Uber", "ele escreveu 'três sentos', é trezentos", "tira o palavrão da legenda" | `legenda.trocar {de, para, todas}` (reaproveita o `linhas_legenda`) |
| 10 | **Controle** | "desfaz", "volta", "não era isso", "refaz", "me mostra", "deixa como tava", "gera o vídeo", "o que você fez?" | `desfazer`, `refazer`, prévia, gerar, resumo |

Detalhes que mudam o resultado:
- **Cores** aceitas: verde, amarelo, vermelho, branco, azul, laranja, rosa, preto, e "a cor do canal".
- **Intensidade**: "de leve", "forte", "bem forte". **Duração**: "rapidinho", "uns 3 segundos".
- **Escopo**: "sempre", "toda vez", "em todos os vídeos" pergunta se vira regra.

Conjunto de testes: uns 150 pedidos escritos do jeito dele, com erros de digitação e transcrição de voz ("coloca",
"põe", "bota", "deixa", "faz", "quero que", "dá pra…?", "os valor"). Fica em `tests/unit/test_destaque_interprete.py`.
- **Meta:** ≥ 90% certos no conjunto e **0 ações destrutivas sem confirmação**. Cortar mais de 20 s ou apagar várias
  coisas sempre confirma.
- **Melhor fonte de frases:** o histórico real do chat dele no CapCut (Pergunta 2).

### 2.3 O que fica para a IA (Claude agora; IA local depois, se passar no teste cego)

- Âncora **por cena ou significado**: "quando aparece a calculadora", "na parte que eu brigo com o passageiro",
  "nos momentos engraçados".
- **Pedidos abertos**: "deixa mais dinâmico", "coloca meme nos momentos certos", "faz parecido com o Guto Machado",
  "deixa no estilo do vídeo de ontem".
- **Gerar texto**: "inventa um título chamativo pra esse momento", "escreve uma frase de efeito aqui".
- **Pedido composto e longo**, ditado de uma vez com 5 coisas misturadas. O local tenta antes, por partes.

**Regra que vale para todas:** a IA nunca edita o vídeo. Ela devolve **as mesmas operações JSON** (as ferramentas no
formato de tool use), com âncoras em vez de segundos. O app valida, resolve o tempo e mostra na lista com Desfazer.

---

## 3. Arquitetura proposta

### 3.1 Princípio: o Destaque Cut é um LOTE com outro rosto, e não um motor novo

O caminho mais rápido e seguro: um projeto do Destaque Cut é, por baixo, **um lote de Edição completa** (pasta, vídeos,
transcrição em cache, placas, `plano.json`). Ele tem `origem: "destaque"` e o tipo "Manter tudo".

Vantagens:
- O render final é exatamente o de hoje (`renderizar.py` + `editor_render.py` + `legendas.py` + `narracao.py`). Placa,
  bipe, legenda branca, HDR, volume e música vêm de graça.
- Prontos, Publicar, fila da noite, modo seguro e diagnóstico funcionam sem mudança.

O que é **novo**:
- (a) o arquivo do projeto, com regras e histórico;
- (b) o intérprete;
- (c) a ponte que aplica as operações no `plano.json`;
- (d) a tela.

### 3.2 Modelo do projeto (`<lote>/destaque.json`)

```json
{
  "versao": 1,
  "formato": "9:16",
  "inicio": "limpo",
  "videos": [{"id": "v1", "ordem": 1}, {"id": "v2", "ordem": 2}],
  "narracao": null,
  "regras": [
    {"id": "r1", "chave": "legenda.dinheiro", "valor": {"cor": "#3EE58A", "prefixo": "R$"},
     "escopo": "projeto", "frase": "quando falar de grana deixa verde"}
  ],
  "faixas": {
    "video":   "→ plano.trechos (Manter tudo = 1 trecho por vídeo; cortes = buracos)",
    "texto":   [{"id": "t1", "video": "v1", "inicio": 83.2, "fim": 85.7, "texto": "R$ 300 NO BOLSO",
                 "estilo": "verde", "ancora": {"fala": "trezentos conto", "ocorrencia": 2}}],
    "efeitos": "→ plano.edicoes (zoom, tremor, congelar, velocidade, replay, pronto)",
    "memes":   "→ plano.extras / emojis (biblioteca de memes)",
    "sons":    "→ sfx no tempo",
    "musica":  "→ escolha de música do lote",
    "legenda": {"estilo": "branca", "trocas": [{"de": "uber", "para": "Uber", "todas": true}]}
  },
  "historico": [
    {"n": 7, "quando": "...", "origem": "local|claude|mao", "frase": "...",
     "ops": [{"op": "texto.inserir", "...": "..."}], "antes": {"...": "patch inverso"}, "desfeito": false}
  ]
}
```

- **Tempos em tempo do vídeo de origem** (`video` + segundos), como `edicoes` e `desfoques` já fazem. Assim um texto
  continua preso à fala mesmo que ele corte um trecho antes. A âncora textual fica guardada, para resolver de novo se a
  transcrição mudar.
- Na Entrega 1, `faixas` é uma **visão** sobre os campos que já existem no plano. Só `texto`, `regras` e
  `legenda.trocas` são dados novos.
- Na Entrega 2, a linha do tempo de várias faixas lê e escreve esse mesmo modelo. **Não é preciso reescrever a
  Entrega 1.**

### 3.3 Operações (o contrato único entre chat, mão e IA)

- `regra.definir`, `regra.apagar`
- `texto.inserir`, `texto.mudar`, `texto.apagar`
- `efeito.inserir`, `efeito.mudar`, `efeito.apagar`
- `meme.inserir`, `som.inserir`, `item.apagar`
- `trecho.cortar`, `trecho.devolver`
- `musica.definir`
- `legenda.trocar`
- `ordem.videos`

Como cada operação funciona:
- É validada por um esquema (`destaque/ops.py`) com limites, como o `normalizar_edicoes` já faz. Item estragado é
  ignorado e nunca derruba o projeto.
- Ao ser aplicada, grava o **patch inverso** no histórico. Desfazer e refazer são exatos e funcionam mesmo depois de
  fechar o app. Para simplificar, pode ser uma foto do pedaço do plano que a operação mexeu.
- Quem gera as operações: o intérprete local, o Claude (tool use com o mesmo esquema) **e a própria tela** (arrastar
  um marcador também vira `texto.mudar`). Por isso tudo tem histórico.

### 3.4 Prévia e render

- **"Ver este momento"**: render de uma janela de ~10 s em volta da operação. 540p, preset rápido, sem a normalização
  de volume em 2 passadas, **com placa e bipe** (a prévia nunca mostra placa).
  - Implementação: um corte temporário só com os trechos cortados na janela, passando pelo mesmo
    `renderizar` + `editor_render`.
  - Fica em cache pelo "hash" da janela, então pedir de novo é instantâneo.
  - Conferir na construção: tempo num PC só com processador. Meta: menos de 20 s.
- **"Ver tudo"**: a prévia do lote que já existe (`previa_estado`), em baixa.
- **"Gerar vídeo"**: o render final de hoje, inclusive pela fila da noite.

### 3.5 Reaproveitar do código atual

| Precisa | Já existe | Arquivo |
|---|---|---|
| Juntar vídeos, ordem, formato | Edição completa com vários vídeos, ordem | `pipeline.py`, `web/src/components/OrdemVideos.tsx` |
| Narração por cima (com .3ga/.amr/.awb) | Sim | `narracao.py` (`EXT_AUDIO`), `PainelNarracao.tsx` |
| Achar o momento pela fala | Sim, tolerante a número e acento | `busca_fala.py` (`achar`, `preparar_consulta`) |
| Dinheiro verde, números em algarismo | Sim (falta a hora) | `legendas.py` (`COR_VERDE`, `_r_branca`, `_numeros_por_extenso`), `numeros.py` |
| Zoom, tremor, congelar, velocidade, replay, efeito pronto em tempo de origem | Sim | `editor_render.py` (`normalizar_edicoes`, `filtros_antes_legenda`, `pos_processar`) |
| Memes e sons do acervo, com etiquetas | Sim | `memes.py`, `memes_api.py`, `sfx.py`, `efeitos_prontos.py` |
| Música | Sim | `musica_api.py`, `editor_render.musica_depois`, `components/Musica.tsx` |
| Placa, bipe, HDR | Sim | `editor_render.areas_borrar` / `garantir_palavroes`, `placas.py`, `SeloHdr.tsx` |
| Trocar palavra da legenda | Sim (linhas) | `editor_api.linhas_legenda`, `editor/LegendaCorte.tsx`, `LegendaEdicao.tsx` |
| Microfone transcrito no PC | Sim | `ditado.py` (+ o componente do `CampoPedido.tsx`) |
| Regras por canal | Sim | `canal_opcoes.py` (`PADROES`, `aplicar`) |
| Limpar texto do usuário antes de ir para a IA | Sim | `pedido.limpar_pedido` |
| Custo estimado da IA | Sim | `components/CustoIA.tsx` |
| Player, marcadores, linha do tempo simples | Sim | `editor/PlayerCorte.tsx`, `LinhaDoTempo.tsx`, `editor/tempoCorte.ts` |
| Desfazer (padrão visual) | Sim | `components/ToastDesfazer.tsx`, `ItemDesfazer.tsx` |

**Novo de verdade (Entrega 1):**
- `cortes_app/destaque/`: `projeto.py` (modelo e ponte com o plano), `ops.py` (validação, aplicar, desfazer),
  `interprete.py` (regras locais), `ia.py` (Claude com as ferramentas), `destaque_api.py` (rotas).
- **Tipo de edição "texto"** no `editor_render`: texto livre por cima, desenhado no `.ass` como o gancho, em 3 estilos
  (branco, verde dinheiro, tarja), posição alta, média ou baixa e fora do rosto quando der.
- **Opção "hora em algarismo"** e **"números pequenos em algarismo"** no `numeros.converter_palavras` / `legendas.py`.
- **Tipo "Manter tudo"** na Edição completa com som do próprio vídeo.
- **Tela** `web/src/pages/DestaqueCut.tsx`: lista de projetos e o projeto aberto, com prévia à esquerda, chat à direita
  (texto + microfone + sugestões), "O que eu pedi" (o histórico com Desfazer) e uma linha do tempo simples com
  marcadores clicáveis.

---

## 4. Entregas

Tamanho relativo: **P** é como a "Buscar na fala" (1.6.2); **M** é como a narração por cima com âncoras; **G** é como o
editor do corte inteiro da 1.6.0.

### Entrega 0 — já, na 1.6.3 ou 1.6.4 (P)
- Opção de legenda **"Hora e números em algarismo"** ("10h", "11h30", "10 HORAS", "2 CORRIDAS"), por canal, ligada no
  canal do Danilo. Testes em `numeros`.
- Uma linha nas Novidades: "Valor em reais já sai verde com R$ e os números em algarismo".
- Isso resolve **2 dos 3 exemplos** dele sem esperar a aba nova.

### Entrega 1 — 1.7.0 "Destaque Cut" (M+)
Objetivo: **refazer o vídeo de ontem do Danilo inteiro, sem CapCut e sem Claude.**

1. Aba **Destaque Cut**: "Novo projeto" (soltar 1 ou mais vídeos, narração opcional, 9:16 ou 16:9, "Manter tudo") e
   a lista de projetos salvos.
2. Processamento de sempre: transcrição, placas e legenda branca. O chat aceita pedidos enquanto isso.
3. **Chat** com microfone e intérprete local com as 10 intenções da seção 2.2. Cartão "Entendi assim" quando a
   confiança é média. Escolha da ocorrência quando a fala aparece mais de uma vez.
4. **"O que eu pedi"**: cada operação com Desfazer, ligar/desligar e ±0,5 s. Desfazer e Refazer gerais.
5. **Regras do canal** a partir do chat ("sempre…"), com lista editável.
6. **Texto livre na tela** (tipo novo) em 3 estilos.
7. **Prévia "Ver este momento"** (janela de ~10 s) e **"Gerar vídeo"** pelo motor atual, que vai para Prontos.
8. **"Pedir para o Claude"** só quando o local não entende, com custo antes. Usa o acesso configurado (assinatura,
   chave ou desligado). No modo Sem IA, o botão some.

**Fica fora:** arrastar blocos numa linha do tempo de várias faixas, mover texto com o mouse na prévia, animações de
texto, quadros-chave, stickers novos, transições escolhidas por vídeo, IA local, resposta por voz.

**Antes de entregar:** os 3 críticos (nota ≥ 90) e o agente de premissas de novo, com o vídeo de ontem como caso de
aceite.

### Entrega 2 — 1.7.x "Linha do tempo à mão" (G)
- Linha do tempo de várias faixas (vídeo, legenda, texto, meme e som, música, efeitos) lendo o `destaque.json`:
  arrastar, aparar pelas pontas, dividir na agulha, apagar sem buraco, zoom.
- Texto e meme movidos e dimensionados **na prévia** (react-konva, MIT), com a prévia em HTML só para posição. O
  resultado final continua no FFmpeg.
- **Legenda editável palavra por palavra** na linha do tempo e **cortar pelo texto** (riscar palavras na transcrição,
  como no Descript).
- Galeria de estilos de texto e legenda com prévia animada e o "favorito do canal" (já aprovado em 17/12).
- **Isso cobre as etapas 2 e 3 do "editor completo"** do plano de 16/12 (ideias e partes do OpenReel, MIT).

### Entrega 3 — 1.8 "Mais IA e mais efeitos" (G)
- **IA local como ponte** (llama.cpp Vulkan, Gemma E4B, saída presa à gramática das operações) **só se** o teste cego
  mostrar ganho sobre o intérprete local num PC parecido com o do Danilo. Senão, fica só o Claude.
- Âncora por cena (o que aparece na imagem). Pedidos abertos ("mais dinâmico").
- Animação de entrada e saída do texto, transições entre os vídeos, música no ritmo, quadros-chave básicos.

### Entrega 4 (P–M)
- Exportar o projeto para DaVinci, Premiere e FilmCraft (OTIO/FCPXML + SRT). É a etapa 1 do plano de 16/12, que
  desceu de prioridade.
- Abrir no FilmCraft como opção avançada.

**Ordem recomendada:** 0 → 1 → (usar com o Danilo por 1 a 2 semanas e juntar os pedidos que o local não entendeu)
→ 2 → 3. Os pedidos que falharam na Entrega 1 viram o conjunto de testes e o vocabulário da Entrega 3.

---

## 5. Perguntas que só a dona ou o Danilo respondem (mudam o plano)

1. **O Danilo vai editar no PC ou quer editar no celular?** Se for no celular, a Entrega 1 precisa abrir pelo navegador
   do celular na mesma rede de Wi-Fi, ou o plano muda.
2. **Dá para mandar o que ele falou para a IA do CapCut ontem** (prints do chat) **e o vídeo que saiu?** Vira o
   conjunto de testes e o critério de aceite da Entrega 1.
3. **Qual é o PC do Danilo** (processador, memória, placa de vídeo)? Decide a prévia e se a IA local tem futuro para ele.
4. **O projeto começa "limpo"** (só o que ele pedir, como no CapCut) **ou já vem com as sugestões do app** (zoom de
   ênfase, memes e pop-ups automáticos) para ele ajustar?
5. **Quando ele diz "sempre"** (ex.: "dinheiro sempre verde"), a regra vale só para o Destaque Cut ou também para os
   Cortes e a Edição completa automáticos do canal?

## Decisões da dona (20/12, depois do plano)
- Danilo edita no PC E no celular, inclusive fora de casa com o PC desligado (plano do celular: docs/CELULAR.md).
- Projeto do Destaque Cut começa LIMPO (só as regras fixas do canal: placa, bipe, dinheiro verde, legenda branca);
  sugestões automáticas só com o botão "Sugerir pra mim".
- "Sempre" no chat vale no Destaque Cut. O app PERGUNTA uma vez ("Guardei. Quer que valha também nos cortes
  automáticos?"); se ele disser sim, a regra passa a valer também nos cortes automáticos do canal.
- Base do editor: adaptar o OpenCut (MIT, "CapCut de graça") ao nosso modelo, em vez de fazer do zero.
- Danilo usava o CapCut PAGO; ele vai gravar um vídeo mostrando como usa (referência para o chat e a tela).
- O diagnóstico de 16/12 (RX 6600, D: 1 TB) era da dona, não do Danilo; o PC dele ainda é desconhecido.
- (20/12, mais tarde) OpenCut, Concat e Drift: ABANDONADOS pela dona (nenhum vira base, nada instalado no PC dela, o
  Danilo não vai testar). A linha do tempo do Destaque Cut é nossa. Ideias adotadas (do DriftScript, só a ideia):
  "riscar a palavra em vez de apagar" (dá para voltar) e "acelerar a pausa em vez de cortar" (evita corte seco).
  Nova pesquisa de projetos/APIs abertos e grátis tipo CapCut em andamento.
- (21/12) NOME da aba: **Destaq Cut** (decisão da dona; antes "Destaque Cut", nome provisório). O app passa a se
  chamar Destaq na 1.7.0. Busca no INPI do nome "Destaq" (classes 9 e 42): fazer antes do site/venda, não trava versões.
