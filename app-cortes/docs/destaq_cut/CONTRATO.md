# Destaq Cut — contrato de construção (versão 0.6, 22/12/2026)

Este arquivo é a combinação entre as equipes que constroem o Destaq Cut ao mesmo tempo. **Os nomes, campos e formatos
daqui já estão em uso por mais de uma equipe: não troque sem avisar o coordenador.** O que ainda não está aqui, cada
equipe decide na sua área e escreve no relatório de entrega. Se um fato do código desmentir algo deste arquivo, vale o
fato: faça o certo e conte o que mudou.

Leia também: `mapas/` (o que cada leitor achou no código, com arquivo e linha), `provas/` (protótipos que já rodaram)
e `../DESTAQUE_CUT.md` (plano aprovado). Onde um mapa e este contrato discordarem, vale o contrato.

## 1. O que é

Uma aba nova, `/destaq-cut`, para editar à mão, bem parecida com o CapCut, com um **chat** em que a pessoa pede a
edição falando ou digitando ("quando eu falar de grana deixa verde com o R$", "bota uma risada quando ele cai", "corta
de 2:10 a 2:40"). O projeto começa **limpo**: só as regras fixas do canal (placa borrada, bipe, dinheiro verde, legenda
do canal). O botão "Sugerir pra mim" põe ideias como itens comuns, uma por linha, cada uma com Desfazer. Tudo o que é
comum funciona **sem IA**; a IA paga é um extra que só entra depois de a pessoa ver o custo e confirmar.

Entra na primeira versão: chat com microfone; linha do tempo de várias faixas (arrastar, aparar, dividir, apagar,
copiar); prévia ao vivo com a legenda de verdade; textos na tela; zoom (inclusive o que fica), tremor, congelar,
velocidade de 0,25x a 16x, replay, transições, raiva, "to be continued"; memes, sons, emojis e animações; música, por
pedaço; cortar, dividir e devolver; riscar palavra da fala; acelerar ou cortar pausas como regra do projeto; regras de
legenda; "O que eu pedi" com desfazer e refazer; "Ver este momento" (10 s de verdade); gerar; trazer vídeo do celular
pelo QR.

Fica para depois: quadros-chave, tirar fundo, tradução, dividir em partes, achar cena pela imagem, áudio de gravador
separado, IA local.

## 2. Equipes e donos de arquivo

Só o dono mexe no arquivo. Precisa de uma linha em arquivo dos outros? Ponha no relatório de entrega (arquivo, lugar,
linha), ou faça a mudança mínima, marcada com `# destaq:`, e avise.

| Equipe | Onde | É dona de |
|---|---|---|
| **núcleo** (sessão coordenadora) | branch principal | `cortes_app/destaq/{__init__,projeto,ops,preparo,conversa,destaq_api,celular_api}.py`, `origem.py`, `pipeline.py`, `servidor.py`, `limpeza.py`, `disco.py`, `fila.py`, `config.py`, `docs/API.md`, este contrato |
| **motor** (imagem, tempo e legenda) | `claude/destaq-cut-motor` | `renderizar.py`, `editor_render.py`, `legendas.py`, `numeros.py`, `valores.py`, `pausas.py`, `copia_leve.py`, `placas.py`, `rostos.py`, `cenas.py`, `animacoes.py`; novos `cortes_app/destaq/{tempo,textos,base,janela,legenda_projeto}.py` |
| **chat** (chat, IA e som) | `claude/destaq-cut-chat` | novos `cortes_app/ia/*` e `cortes_app/destaq/{interprete,modo,resposta,vocabulario,ancoras,acervo,sugerir,ia,midia_item,bipe_narracao}.py`; `selecionar.py`, `critico.py`, `referencias.py`, `simulador.py`, `pedido.py`, `ditado.py`, `busca_fala.py`, `efeitos.py`, `extras_corte.py`, `musica_yt.py`, `memes.py`, `sfx.py`, `efeitos_prontos.py` |
| **tela** | `claude/destaq-cut-tela` | tudo em `web/src` para o Destaq Cut: `pages/DestaqCut.tsx`, `pages/destaq/*`, `lib/destaq/*`, `api/{destaq,tiposDestaq,destaqMock}.ts`, `components/AssAoVivo.tsx`, `lib/{libass,playerBase,moduloVazio}.ts`, e as mudanças de `Layout.tsx`, `App.tsx`, `index.css`, `index.html`, `vite.config.ts` |

`web/dist`, `versao.json`, `versao.sig` e `CLAUDE.md`: só o coordenador. `requirements.txt` e `web/package.json`: pode
acrescentar, avisando no relatório.

Tudo em `cortes_app/destaq/` que é modelo, operação, âncora, intérprete, tempo ou acervo é **Python puro**: no topo do
arquivo só biblioteca padrão e módulos igualmente puros. Vai rodar dentro do celular. Nada de `numpy`, `cv2`, `psutil`
nem `anthropic` no topo.

## 3. Três relógios

- **origem**: `(video, s)`, segundos do arquivo original. É assim que TUDO é guardado (itens, cortes, riscos, trocas).
- **montado**: segundos do vídeo já cortado, antes de velocidade e replay. É o relógio do `.ass`.
- **final**: depois de velocidade, replay e pausa acelerada. É o da agulha, da régua e da música.

```python
# cortes_app/destaq/tempo.py  (motor)  Python puro
def montar_tempo(corte: dict, falas: dict, infos: dict, fps: int = 30) -> dict
    # falas = {"V1": [[ini, fim, "palavra", prob], ...]}; infos = {"V1": {"dur": 508.2, "fps": 29.97, "w":3840, "h":2160}}
def para_montado(tempo: dict, video: str, s: float, trecho: str | None = None) -> float | None    # None = foi cortado
def para_final(tempo: dict, montado: float) -> float
def para_origem(tempo: dict, final: float) -> dict | None       # {"video","s","trecho"}
```
```json
{"fps":30,
 "montagem":[{"trecho":"t1","video":"V1","ini":0.0,"fim":3.0,"em":0.0},{"trecho":"t1","video":"V1","ini":3.8,"fim":5.5,"em":3.0}],
 "passadas":[{"de":0.0,"ate":3.2,"vel":1.0,"em":0.0},{"de":3.2,"ate":4.7,"vel":3.0,"em":3.2}],
 "total_montado":4.7,"total_final":3.7}
```
`montagem`: pedaços que ficaram; `em` = começo no montado; pedaço parado (congelar que acrescenta tempo) tem
`"parado":1.5` e `ini == fim`. `passadas`: `de/ate` no montado, `em` no final; replay aparece como uma passada que volta.

Tudo cai na grade de quadros com `q(v) = round(v*fps)/fps`, arredondando **meio para o par** como o Python. A tela faz
igual em `web/src/lib/destaq/edl.ts` (`montarEdl(projeto, tempo?)`), e as duas são conferidas pelos **mesmos casos** em
`tests/dados/destaq/tempo.json` (dono: motor):
`[{"nome","corte","falas","infos","fps","esperado":{montagem,passadas,total_montado,total_final},"pontos":[{"video","s","montado","final"}]}]`.

## 4. O projeto: `<lote>/destaq.json`

É a verdade. O `plano.json` é compilado dele na hora de gerar. Projeto = lote com `lote.json.origem = "destaq"` e
`modo = "edicao"`.

```json
{"versao":1,"rev":41,"id":"2026-12-21_corre_ab12","nome":"Corre de sexta","canal":"","formato":"vertical","prox":{"i":9,"t":3,"r":2,"m":1,"d":1,"n":12},
 "videos":[{"id":"V1","nome":"GH010001.MP4","dur":508.2,"fps":29.97,"w":3840,"h":2160,"tem_audio":true,"gravado_em":"2026-12-20T18:03:11","sumiu":false}],
 "trechos":[{"id":"t1","video":"V1","inicio":0.0,"fim":508.2}],
 "itens":[
  {"id":"i1","faixa":"texto","tipo":"texto","video":"V1","inicio":83.2,"fim":85.7,"texto":"R$ 300 NO BOLSO","estilo":"dinheiro",
   "pos":{"modo":"alta"},"tamanho":100,"cor":null,"animacao":"pop","ligado":true,"por":"chat","pedido":8,"grupo":null,
   "ancora":{"em":"fala","texto":"trezentos conto","ocorrencia":2}},
  {"id":"i2","faixa":"efeito","tipo":"zoom","video":"V1","inicio":41.2,"fim":42.9,"intensidade":"media","fica":false,"ligado":true,"por":"mao","pedido":9},
  {"id":"i3","faixa":"midia","tipo":"midia","video":"V1","inicio":95.0,"fim":98.1,"origem":"meme","ref":"yt_7_584S6QwrM","nome":"Risada","midia":"som",
   "comeco":0.0,"pos":{"modo":"auto"},"volume_db":0,"mudo":false,"ligado":true,"por":"chat","pedido":10,"estado":"pronto"}],
 "riscos":[{"id":"r1","video":"V1","inicio":3.0,"fim":3.8,"texto":"caraca","ligado":true}],
 "pausas":{"jeito":"manter","velocidade":3.0,"minimo_s":0.7,"excecoes":[{"video":"V1","inicio":12.1,"fim":14.0,"jeito":"manter"}]},
 "volumes":[{"id":"v1","video":"V1","inicio":10.0,"fim":14.0,"ganho_db":-60}],
 "musicas":[{"id":"m1","faixa":"yt_ab12","nome":"...","video":"V1","inicio":40.0,"fim":95.0,"comeco":12.5,"volume":"medio","ajuste":0,"ligado":true}],
 "legenda":{"trocas":[{"id":"c1","video":"V1","inicio":3.0,"fim":3.4,"de":"tres sentos","para":"trezentos","todas":false}],"esconder":[]},
 "desfoques":[],"placas_ignoradas":[],"enquadramento":{"V1":{"modo":"auto"}},
 "regras":[{"id":"g1","chave":"legenda.dinheiro","valor":{"cor":"#3EE58A","prefixo":true},"frase":"grana verde com R$","nos_cortes":null}],
 "pedidos":[{"n":8,"uid":"m-8f2c","quando":"2026-12-21T20:11:03","por":"chat","frase":"quando eu falar trezentos conto bota...",
   "resumo":"Texto \"R$ 300 NO BOLSO\" em 1:23","estado":"aplicado","ligado":true,"alvos":["i1"],"ops":[],"inversas":[]}],
 "pendencias":[{"id":"p3","n":11,"resposta":{}}],
 "rev_gerada":null}
```

- Ids (`i`, `t`, `r`, `m`, `d`, `v`, `c`, `n`…) nascem no servidor, sobem sempre e nunca são reusados. A tela usa `tmp-…` só até a
  resposta chegar.
- `por`: `chat | ia | mao | sugestao`. `estado` do pedido: `aplicado | esperando | pendente | desfeito`.
- `pos` (texto e mídia): `modo` = `alta | media | baixa | livre | auto`; no `livre`, `x_pct` e `y_pct` são o **centro**
  do item em % do quadro (0 a 100) e `larg_pct` a largura (mídia).
- `itens[].estado` da mídia: `pronto | esperando` (ainda baixando: o vídeo sai sem ele, com aviso).
- Faixa e tipo: `texto`→`texto`; `efeito`→`zoom, tremor, congelar, velocidade, replay, transicao, raiva, continua`;
  `midia`→`midia`.

## 5. Âncoras ("quando")

```json
{"em":"fala","texto":"trezentos conto","ocorrencia":2}      {"em":"tempo","t":83.0}        (t = segundos do vídeo FINAL)
{"em":"agulha"}   {"em":"inicio"}   {"em":"fim"}   {"em":"item","id":"i7","borda":"inicio"}   {"em":"selecao"}
{"em":"origem","video":"V1","s":83.2}
```
`ocorrencia` 1, 2, 3… ou `"todas"`. Quem acha o tempo é o app, nunca o intérprete nem a IA:

```python
# cortes_app/destaq/ancoras.py  (chat)
def resolver(ancora: dict, ctx: dict) -> list[dict]
    # [{"video","inicio","fim","final","antes","achado","depois"}]; vazia = não achou
```

## 6. Operações

Toda mudança do projeto é uma lista de operações, venha do chat, da IA, da mão ou das sugestões. Tempos em segundos de
**origem**. A tabela é a única fonte: `cortes_app/destaq/ops.py` (`OPS`), do núcleo.

| op | campos | confirma antes? |
|---|---|---|
| `texto.inserir` | `video, inicio, fim, texto, estilo?, pos?, tamanho?, cor?, animacao?, ancora?` | não |
| `texto.mudar` | `id` + campos acima | não |
| `efeito.inserir` | `tipo, video, inicio, fim` + campos do efeito (seção 8), `ancora?` | não |
| `efeito.mudar` | `id` + campos do efeito | não |
| `midia.inserir` | `video, inicio, fim?, origem, ref, midia, nome?, pos?, volume_db?, mudo?, comeco?, ancora?` | não |
| `midia.mudar` | `id` + campos acima | não |
| `item.mover` | `id, video, inicio, fim?` (arrastar, aparar, ±0,5 s) | não |
| `item.ligar` | `id, ligado` | não |
| `item.apagar` | `id` | mais de 3 de uma vez |
| `item.copiar` | `id, video, inicio` | não |
| `trecho.cortar` | `video, inicio, fim` | soma acima de 20 s |
| `trecho.devolver` | `video, inicio, fim` | não |
| `trecho.dividir` | `trecho, em` | não |
| `trecho.aparar` | `trecho, inicio?, fim?` | tirar mais de 20 s |
| `trecho.mover` | `trecho, antes_de` (id ou null = fim) | não |
| `trecho.copiar` | `trecho, antes_de` ou `video, inicio, fim, antes_de` | não |
| `fala.riscar` | `video, inicio, fim, texto` | mais de 20 s |
| `fala.devolver` | `id` | não |
| `pausas.definir` | `jeito: manter|acelerar|cortar, velocidade?, minimo_s?` | cortar mais de 20 s |
| `pausa.mudar` | `video, inicio, fim, jeito` | não |
| `volume.definir` | `video, inicio, fim, ganho_db` (−60 = sem som) | não |
| `musica.inserir` / `musica.mudar` / `musica.apagar` | campos de `musicas[]` / `id` + campos / `id` | não |
| `legenda.trocar` | `video, inicio, fim, de, para` ou `de, para, todas:true` | não |
| `legenda.esconder` | `video, inicio, fim, ligado` | não |
| `regra.definir` / `regra.apagar` | `chave, valor, frase?` / `chave` | não |
| `desfoque.inserir` / `desfoque.apagar` | `video, inicio, fim, x, y, w, h, motivo` / `id` | não |
| `placa.ignorar` | `video, inicio, fim, x, y, w, h` ("não é placa") | sempre |
| `enquadramento.definir` | `video, modo: auto|rosto|duplo|cinema` | não |
| `formato.definir` | `formato: vertical|horizontal` | sempre |
| `projeto.renomear` | `nome` | não |

**Não existe** operação para desligar placa, bipe ou esconder dado pessoal: pedido assim recebe `protegido`.

Chaves de `regra.definir`: `legenda.ligada` (bool), `legenda.tamanho` (40 a 200 %), `legenda.altura` (% da altura),
`legenda.cor`, `legenda.cor_destaque`, `legenda.estilo`, `legenda.caixa_alta` (bool), `legenda.fundo` (bool),
`legenda.palavras_por_vez` (1 a 6), `legenda.dinheiro` (`{cor, prefixo}`; `prefixo:true` = "trezentos reais" sai "R$ 300"),
`legenda.hora` e `legenda.numeros` (`algarismo | extenso`).

```python
# cortes_app/destaq/ops.py  (núcleo)  Python puro
OPS: dict[str, dict]                                             # nome -> campos, limites, "ia": pode vir da IA
def validar(op: dict, proj: dict) -> tuple[dict | None, str | None]      # (normalizada, None) ou (None, motivo em português)
def aplicar(proj: dict, ops: list, por: str) -> tuple[dict, list, list]  # (projeto novo, inversas, recusadas [{"i","motivo"}])
def confirma(ops: list, proj: dict) -> str | None                        # frase de confirmação, ou None
```
Casos compartilhados entre Python e TypeScript: `tests/dados/destaq/ops.json`,
`[{"nome","antes","ops","recusadas":[índices],"depois":{só as chaves do projeto que mudam}}]` (dono: núcleo; refeito por
`gerar_ops.py`, ao lado). `depois` se compara chave por chave, na ordem das listas.

### 6.1 O que a tabela pronta fixou (versão 0.2)

Está em `cortes_app/destaq/ops.py`. Só acrescenta ao que já estava combinado, menos onde diz **mudou**.

- **Tabela para a IA:** cada entrada de `OPS` é `{"rotulo","campos":{nome:{"tipo","min","max","valores","nulo","lista"}},"exige":[],"ia":bool}`.
  Tipos: `video, seg, num, int, bool, cor, texto, opcao, pos, ancora, id, tmp, chave, ref, params, regra, valor_regra`.
  Número fora do limite vai para a ponta; valor sem sentido é recusado com frase em português.
- **Também existem:** `executar(proj, ops, por)` → `{projeto, inversas, recusadas, avisos:[{"i","texto"}], feitas, alvos}`;
  `registrar(proj, ops, por, frase_pedida, resumo, uid, quando, grupo, estado)`, `desfazer(proj, n=None)` e
  `refazer(proj, n=None)` → `{projeto, pedido, recusadas, avisos}`; `frase(op, proj, quando)` e `resumir(ops, proj, quando)` para
  "O que eu pedi" (`quando(video, s)` = segundos do vídeo final); `publico(proj)`; `novo_projeto(...)`;
  `trecho_do_item(proj, item)`; `confirma(ops, proj, por="chat", pausas_s=None)`: na mão só placa e formato perguntam.
  `avisos` também vem na resposta de `/ops`: efeito esticado além do limite para no limite e avisa.
- **Pedaço mínimo: 0,1 s.** Sobra menor que isso sai junto com o corte.
- **Dividir e devolver:** o pedaço da direita de uma divisão feita pela pessoa leva `"dividido": true` e não se junta sozinho.
  Os dois lados de um corte voltam a ser um pedaço só (fica o id da esquerda).
- **Pedaço repetido** (`trecho.copiar`): leva `"copia": 1, 2…` e respeita os cortes que já existiam (pode virar mais de um
  pedaço). O item posto nele também leva `copia`, e o servidor preenche `item.trecho` sempre que o vídeo tem pedaço
  repetido; `"-"` = o pedaço dele foi cortado. Sem repetição, `trecho` não existe (só na transição). Para pôr ou mover um
  item na cópia, mande `trecho`. `trecho.cortar` sem `trecho` corta o original; com `trecho`, só aquele pedaço.
- **O pedido novo vale por cima:** `volume.definir`, `legenda.esconder`, `pausa.mudar`, `fala.devolver` e velocidade ou replay
  por cima de outro **aparam ou dividem** o antigo (não apagam inteiro). Volume 0 dB = volta ao normal. Mudar a regra geral
  das pausas não apaga as exceções. `legenda.esconder` e `pausas.excecoes` também têm `id` (`s…`, `e…`).
- **Transição:** item com `trecho` = o pedaço que começa nela. Sem `trecho`, vai para a emenda a até 1,5 s; longe de emenda,
  divide ali. Uma por emenda. Não se move: apaga e põe outra.
- **Durações padrão:** texto 2,5; zoom 1,7; tremor 0,6; imagem parada 1; velocidade 3; replay 2; transição 0,5; raiva 1,5;
  continua 3; meme, som e imagem 2 s. Máximos em `EFEITOS`. **Zoom esticado além de 4 s passa a segurar** (`fica: true`).
- **`inteiro: true`** em texto, mídia e música = do começo ao fim do vídeo pronto. No item, `video/inicio/fim` ficam só de
  referência; na música não existem. `musica` que termina em outro vídeo traz `video_fim`. Música sem `video` nasce inteira.
- **Narração** é mídia `som` com `papel:"narracao"` e `linha` (segundos no **montado**, com `dur`): não segue nenhuma cena.
  `abaixar_original_db` abaixa o som do vídeo por baixo dela. `item.mover` nela usa `linha`.
- **`item.ligar`** vale para item, música e palavra riscada.
- **Desfoque e placa:** `x, y, w, h` são **fração de 0 a 1** do quadro de origem (igual ao motor), não %.
- **`legenda.trocar`:** `de` guarda sempre o que a fala transcreveu, mesmo na correção da correção.
- **`regra.definir` de `legenda.dinheiro`** soma ao que já havia ("deixa azul" não desliga o "R$"). `nos_cortes` pode vir junto.
- **`id` provisório:** mande `tmp:"tmp-…"` na operação que cria; depois disso o servidor aceita o `tmp-…` no lugar do id.
- **Desfazer um corte antigo** deixa o vídeo como se ele nunca tivesse existido: o que os outros pedidos mandaram tirar
  continua fora, mesmo que dois cortes se cruzem. Se não muda nada (um corte maior passa por cima), a resposta traz um aviso.
- **`motivo`** (até 120 letras) nos itens inseridos e no pedido: por que o app sugeriu. `por` dentro da operação é ignorado:
  vale o `por` de quem mandou o pedido.
- O projeto que a tela recebe vem sem `ops`, `inversas`, `cob` nem `com` dentro de `pedidos` (só o que a lista mostra) e sem
  `prox`, `tmps`, `uids`, `base`, `cob_velha` e `podado`: são anotações do servidor. Cada pedido ganha **`ponto`**
  (`{"video","s"}` ou null: para onde ir ao tocar nele; num corte, onde ele começa) e **`oculto`** (true = só ligou ou desligou
  algo na mão; não vale uma linha na lista, mas o Ctrl+Z desfaz).

**Mudou na 0.3** (achados da equipe da tela ao portar; os casos novos estão no fim do `ops.json`):

- `trecho.aparar` estica só até o pedaço vizinho da mesma gravação e avisa; a mesma cena só toca duas vezes se for cópia.
- `musica.mudar` com `video_fim` igual ao `video` faz a música terminar nele; `inteiro:false` sem lugar é recusado.
- Item `inteiro` recusa `item.mover`, `item.copiar` e tempo em `*.mudar` (a não ser que venha `inteiro:false` junto; sem tempo,
  fica no começo com 2,5 s, ou 2 s se for mídia).
- `*.mudar` para um momento cortado é recusado, igual ao `item.mover`. `trecho` manda mais que `copia` quando vêm os dois.
- `itens[].estado` da mídia ganhou `erro` (não deu para baixar: o vídeo sai sem ele, com aviso).

**Mudou na 0.4** (só acrescenta; casos novos no fim do `ops.json`):

- `efeito.inserir`/`efeito.mudar` de **replay** aceitam `vezes` (1 a 4; sem o campo, 1 vez).
- `legenda.estilo` só aceita os estilos que existem (`ESTILOS_LEGENDA`, os mesmos de `config.py`).
- `ref` recusa pasta `..`, `.` ou vazia, mas "a..b.wav" é um nome válido.
- **Ctrl+Z** (`desfazer` sem número) desfaz o que **entrou por último** no vídeo, mesmo que tenha sido pedido antes de outros.
- **Pedido que espera** (pergunta aberta ou fala que não terminou): o pedido e a pendência nascem juntos e, quando ele entra no
  vídeo, **continua com o mesmo `n`**. Funções em `ops.py`, todas devolvem projeto novo com `rev` + 1:
  `pendurar(proj, resposta, por, frase_pedida, resumo, uid, quando)` → `{projeto, pedido, pendencia}`;
  `trocar_pendencia(proj, pid, resposta)` (a fala chegou e virou pergunta: mesmo cartão);
  `atender(proj, pid, ops, resumo, quando)` → como `registrar`; `dispensar(proj, pid)`;
  `acertar_midias(proj, estado_de)` (o meme baixou, ou não veio: só o `estado` do item muda).

**Mudou na 0.5** (só acrescenta; a tela não precisa portar nada disto, porque quem desfaz é o servidor):

- **Envio repetido:** `desfazer`, `refazer`, `atender`, `trocar_pendencia` e `dispensar` também aceitam `uid`. O mesmo `uid` outra
  vez **não faz de novo**: devolve o projeto de agora e o pedido daquela vez. `repetido(proj, uid)` diz o número do pedido que o
  envio já fez (ou None). O projeto lembra os últimos 1.000 envios.
- **O lugar de um item volta inteiro ou não volta:** desfazer um "mudou de lugar" antigo devolve vídeo, começo e fim juntos, mesmo que
  outro pedido tenha aparado o item depois; se outro pedido já o levou para outro lugar, ele fica onde está.

**Mudou na 0.6** (só acrescenta):

- **Aparar a narração:** `midia.mudar` num item de narração aceita `linha`, `comeco` e `dur` (o menor é 0,2 s; `fim = inicio + dur`), além
  do volume. `video`, `inicio`, `fim` e `inteiro` são ignorados ali. Caso no fim do `ops.json`.
- **Vídeo que chega num projeto aberto é um pedido** ("Trouxe 2 vídeos"), que dá para desfazer: `trazer_videos(proj, videos, antes_de, por, quando,
  uid)` → como `registrar`. Por dentro é a operação `video.inserir {video, antes_de}`, que só o servidor cria (a tela não precisa portar).
  Link e cartão entram quando ficam prontos, como pedido do app. Os vídeos com que o projeto nasceu não são pedido.
- **Desfazer quem criou leva tudo junto:** sem o pedido que fez a cópia ou trouxe o vídeo, os cortes e aparos feitos ali não contam (antes
  sobrava um pedaço solto). Refazer devolve tudo. Dois pedidos que esperavam a fala valem na ordem em que entraram no vídeo.

## 7. Resposta do chat

```python
# cortes_app/destaq/interprete.py  (chat)  Python puro, sem rede, sem IA
def interpretar(frase: str, ctx: dict) -> dict
```
`ctx = {"projeto", "falas": {"V1": {"estado":"ok|ouvindo|sem_fala","ate_s":620.0,"palavras":[[ini,fim,"palavra",prob]]}}, "tempo"
(seção 3), "agulha": {"video","s","final"}, "selecionado": "i7"|null, "ultimo": "i7"|null, "opcoes_canal": {}, "buscar_acervo":
função ou null, "ia": {"pode":bool}}`.

```json
{"tipo":"aplicado","resumo":"Coloquei \"R$ 300 NO BOLSO\" em 1:23.","ops":[],"ir_para":{"video":"V1","s":83.2},
 "opcoes":[],"todas":false,"pergunta":"","guardado":null,"botoes":[],"regra":null,"partes":[]}
```

| `tipo` | Quando | Campos usados |
|---|---|---|
| `aplicado` | entendeu: `ops` prontas, com tempo | `ops, resumo, ir_para` |
| `confirmar` | entendeu, mas é grande ou a certeza é média; tudo que vem da IA | `ops, resumo` |
| `escolher` | várias falas ou vários memes | `pergunta, opcoes[{"id","rotulo","ops","video","inicio","fim","final","antes","achado","depois","url","midia"}], todas` |
| `completar` | falta um pedaço ("Quando você falar o quê?") | `pergunta, guardado` |
| `esperando` | depende da fala, que ainda não terminou | `guardado, resumo` |
| `baixar` | o meme ou som não está neste PC | `opcoes, ops` (o item nasce `esperando`) |
| `nao_achei` | a fala (ou o meme) não existe | `resumo, botoes, guardado` (a fala não existe: dá para dizer onde pôr) |
| `nao_sei` | não entendeu | `resumo, botoes` (exemplos, pedir à IA) |
| `nao_da` | entendeu, mas o app não faz; diz o mais perto | `resumo, botoes` |
| `protegido` | placa, bipe, dado pessoal, voz de terceiro | `resumo, botoes` |
| `info` | "o que você faz?", "o que eu já pedi?" | `resumo` |
| `controle` | desfaz, refaz, gera, mostra | `botoes[{"id":"desfazer|refazer|gerar|ver|sugerir|publicar"}]` |
| `varios` | uma frase com dois ou mais pedidos | `partes` (cada uma é uma resposta) |

`regra`: `{"chave":"legenda.dinheiro","pergunta_cortes":true}` quando a frase diz "sempre" (o app pergunta UMA vez se vale
também nos cortes automáticos). `botoes`: `{"id","rotulo"}`. Texto do chat é puro, curto, sem link e sem termo técnico.

**Pergunta e resposta.** `escolher`, `confirmar`, `completar`, `baixar` e `esperando` viram uma pendência (`projeto.pendencias`:
`{"id":"p3","n":11,"resposta":{…}}`), e também `nao_achei` quando traz `guardado`; os outros tipos, não. `guardado` é sempre
`{"frase","agulha","selecionado","ultimo"}`. Resposta por texto a um `completar`: `interprete.completar(guardado, texto, ctx)`.
Fala que chegou: `interpretar(guardado["frase"], {**ctx, "agulha": guardado["agulha"], "selecionado": guardado["selecionado"]})`.
`varios`: cada parte que pergunta tem a própria pendência (`partes[i].pendencia`) e cada parte aplicada o próprio pedido
(`partes[i].pedido`). Quando a pendência continua viva com outra `resposta`, a tela mostra a resposta **nova**, no mesmo cartão.
A tela mostra **todas** as `linhas` e `avisos` de uma resposta da IA antes de "Aplicar".

**A palavra não foi dita** (0.5). `nao_achei` com `guardado` e o botão `{"id":"aqui"}`: o pedido fica no cartão até a pessoa dizer
onde. Vale tocar no botão (a tela manda a opção `aqui:<vídeo>:<segundo>`) ou responder "aqui", "nesse ponto", "põe em 1:20": nos dois
casos é `interprete.completar(guardado, texto, ctx)` com a agulha daquele ponto, e o **mesmo pedido** entra ali. Um pedido que esperava a fala
e não achou a palavra vira `nao_achei` no mesmo cartão, em vez de esperar para sempre.

**Certeza** (0.6). O pior erro é fazer a coisa errada com cara de certo: vale mais uma pergunta. Se sobrou palavra da frase sem uso, se a mesma
palavra serviu para duas coisas ou se falta um detalhe que a pessoa não disse, a resposta é `confirmar` com o que foi entendido e o que
ficou de fora ("Entendi: legenda amarela. Não entendi "xablau". Faço só isso?"). Nada que mude o vídeo sai de negação, pergunta,
hipótese ou citação. Pedido educado ("pode pôr um zoom aqui?") é ordem; para tirar, **uma** coisa por cima do vídeo sai direto, e pedaço do
vídeo ou mais de uma coisa vira `confirmar`. Resposta digitada a uma pergunta aberta: `interprete.responder_pendencia(resposta, texto, ctx)` →
`{"opcao"}` ou None. "Desfaz tudo" com mais de 3 pedidos vem como `confirmar` **sem** `ops`: ao receber `aplicar`, o núcleo executa o botão
`desfazer` que veio junto, com `n` (um pedido) ou `quantos` (os últimos N).

Duas regras valem para tudo: **"isso", "essa parte"** = item escolhido, senão a frase da agulha, senão 3 s a partir dela;
**"mais", "maior", "outra cor"** = último item mexido.

## 8. O que o motor ganha

Campos novos no item da Edição completa (`plano.edicao`). **Sem eles, corte automático, edição de hoje, narração e versão
curta saem idênticos** (teste de igualdade obrigatório).

```json
{"id":"E1","edicao":true,"manter_tudo":true,"_plano_versao":2,"destaq_rev":41,"formato":"vertical","tirar_pausas":false,
 "trechos":[{"id":"t1","video":"V1","inicio":0,"fim":149.9}],
 "edicoes":[],"riscos":[],"pausas_regra":{"jeito":"acelerar","velocidade":3.0,"minimo_s":0.7,"excecoes":[]},
 "volumes":[],"musicas":[],"legenda_trocas":[],"legenda_esconder":[],"desfoques":[],
 "base":{"V1":{"enquadramento":{},"placas":[]}},"aparencia":{"legenda":{}},"_janela":null}
```

- `manter_tudo`: o motor não corta, não junta e não enfeita nada sozinho (lista em `mapas/motor.md` (a)).
- `edicoes[]` recebe os `itens` do projeto como estão (mesmos campos). Tipos novos: `texto`, `midia`, `raiva`, `continua`.
  - `texto`: `texto, estilo: contorno|dinheiro|tarja, pos, tamanho (40 a 250), cor, animacao: pop|aparecer|nenhuma`.
  - `midia`: `origem: meme|som|pronto|animacao|emoji|arquivo, ref, midia: video|imagem|som, comeco, pos, volume_db, mudo, borda, params`.
  - `velocidade`: `velocidade` 0,25 a 16 (acima de 4, sem som), `rampa: true` entra e sai suave.
  - `zoom`: `intensidade: suave|leve|media|forte`, `fica: true` segura até o `fim` (sem o limite de 4 s).
  - `congelar`: `acrescenta: true` põe tempo a mais (hoje só para a imagem).
  - `raiva` (vermelho, tremor e som) e `continua` ("To be continued": congela, texto e som) são um item só.
  - Limite próprio por tipo; passou dele, **avisa** (nunca corta calado). Item guarda `trecho` quando o pedaço foi copiado.
- `riscos[]`: some do som, da imagem e da legenda; emenda no ponto mais quieto, com 2 ms de rampa (`mapas/prova_janela.md` §6).
- `aparencia`: mesclada sobre a aparência pronta do canal. Chaves novas: `legenda.cor_dinheiro`, `legenda.prefixo_dinheiro`,
  `legenda.caixa_alta`, `legenda.fundo`. Em 16:9 a legenda também obedece cor, tamanho, altura e verde.
- `base`: enquadramento e trilhas de placa **gravados por vídeo**; a base leve, a janela e o vídeo final usam os mesmos.
  Na 0.6 ganhou `"partes":[{"de","ate","arquivo"}]` e `"som"` (caminho do `.m4a`): com eles a janela lê a base, e não o original.
- **A proteção é a do canal, igual em todo lugar** (0.6): `cfg["desfocar_placas"]` e `cfg["bipe_palavrao"]` valem na base, na janela e no vídeo
  final. Ligada, aparece já no primeiro quadro; desligada, a base não procura nem borra placa (a prévia mostra o que o vídeo vai ter). Mudou
  a chave do canal, a base daquele projeto é refeita. O botão "Placa e bipe" da tela diz o que está ligado; nenhum pedido do chat desliga.

```python
# cortes_app/destaq/legenda_projeto.py (motor)
def ass_do_projeto(corte, falas, infos, cfg, destino, fps=30) -> dict     # {"ass","eventos","segundos"}; sem ler vídeo, < 1 s
# cortes_app/destaq/base.py (motor)            tudo em pedaços e cancelável; quem agenda é o preparo.py (núcleo)
def fazer_pedaco(caminho, video, de, ate, corte, cfg, destino, cancelar=None) -> dict   # imagem 540p, sem som
def fazer_som(caminho, video, corte, cfg, destino, cancelar=None) -> dict               # .m4a do vídeo inteiro, voz limpa, bipe
def achar_placas(caminho, video, de, ate, cfg, cancelar=None) -> list                   # trilhas em % do quadro de origem
def enquadrar(caminho, video, de, ate, formato, modo, cfg, cancelar=None) -> dict
def tira_de_miniaturas(caminho, destino, passo_s=2.0, altura=54) -> dict                # {"url","passo_s","w","h","n","colunas"}
# 0.6: for de, ate in dividir(dur): enquadrar(...), achar_placas(...); juntar_enquadramento(lista) e juntar_placas(lista) ANTES de gravar em
#      corte["base"][V] (a 1ª entrada das placas é {"tipo":"cobertura"}: não apagar nem mostrar; placas em %). fazer_som sem a fala devolve
#      falta_fala: true e tem de ser refeito quando ela chegar. placa_no_ponto devolve fração de 0 a 1.
# cortes_app/destaq/janela.py (motor)
def renderizar_janela(corte, videos, falas, cfg, t0, t1, ass, destino, cancelar=None) -> Path  # t0/t1 no FINAL; lê a base quando existe
```

### 8.1 Narração gravada (0.5)

A pessoa pode trazer a gravação dela (`papel:"narracao"`, com `linha`, `comeco` e `dur`): é a fala do vídeo tanto quanto a da câmera.

- **Fala:** o núcleo ouve a gravação. Em `falas` (e em `/fala`) ela entra com o `id` do item: `{"i7":{"estado","ate_s","palavras",…}}`, palavras no
  tempo da própria gravação. **A gravação toca sempre em velocidade normal**, mesmo com a cena acelerada: a palavra `t` cai no vídeo
  **final** em `para_final(linha) + t - comeco` (sem velocidade nem replay, é o mesmo que `linha + t - comeco` no montado).
- **Bipe (proteção, vale em todos os caminhos):** `bipe_narracao.faixas(palavras, cfg)` e `bipar(...)`. O `ref` do projeto não muda; o núcleo troca
  pela cópia protegida ao montar o `corte` e ao servir o arquivo. Vídeo final e janela **esperam** a gravação ser ouvida quando o bipe do
  canal está ligado; não conseguiu ouvir = erro claro, nunca sai sem proteção.
- **Legenda:** onde a narração fala, a legenda é a dela, com as mesmas regras (dinheiro, hora, número, troca, esconder). Num buraco de mais de
  1 s entre as frases dela, volta a legenda da cena. Sem narração, nada muda.
- **Som:** a narração entra na mistura **depois** do passo que muda a velocidade do vídeo montado; se passasse por ele, sairia esticada e
  diferente da prévia (0.6).
- **Chat:** "quando eu falar X" procura também na narração; o item vai para a cena que está passando naquele instante.
- Fora da 1ª versão: riscar palavra da narração e casar cena com narração.
- **Ordem:** a proteção é obrigatória na 1ª versão. Legenda e chat da narração são a última onda e não seguram a entrega.

## 9. Rotas (núcleo; a tela imita com o mock até elas existirem)

| Rota | Corpo → resposta |
|---|---|
| `GET /api/destaq` | → `{"projetos":[{"id","nome","quando","dur","miniatura","estado","pronto"}]}` |
| `POST /api/destaq` | `{"arquivos":[],"links":[],"nome":"","formato":"vertical","canal":""}` → `{"id"}` |
| `GET /api/destaq/{id}` | → `{"projeto":{…},"preparo":{…},"protecoes":[{"id":"placa","ligada":true}],"ia":{"pode":true,"modelo":"…"}}` |
| `GET /api/destaq/{id}/estado?rev=41` | → `{"rev","projeto"|null,"preparo","render","janela"}` (de 1 em 1 s só enquanto algo trabalha) |
| `POST /api/destaq/{id}/ops` | `{"uid","rev_base","por":"mao","grupo":null,"ops":[]}` → `{"rev","projeto","pedido","recusadas":[],"avisos":[]}` |
| `POST /api/destaq/{id}/desfazer` · `/refazer` | `{"uid","n":null}` → igual a `/ops` |
| `POST /api/destaq/{id}/chat` | `{"uid","frase","agulha":{"video","s"},"selecionado":null}` → `{"rev","projeto","resposta","pendencia":"p3"|null}` |
| `POST /api/destaq/{id}/chat/{p}` | `{"uid","opcao":"o1"|"todas"|"aplicar"|"nao"|"texto"|"aqui:V1:12.5","texto":""}` → igual a `/chat` |
| `POST /api/destaq/{id}/sugerir` | `{"uid"}` → igual a `/ops` |
| `GET /api/destaq/{id}/legenda.ass?rev=` | → texto do `.ass` (montado) |
| `GET /api/destaq/{id}/fala` | → `{"V1":{"estado","ate_s","frases":[{"ini","fim","palavras":[…]}],"pausas":[{"inicio","fim"}]}}` |
| `GET /api/destaq/{id}/midia/{video}/{base|original|som|tira}` | arquivo com faixa (206) |
| `POST /api/destaq/{id}/janela` · `DELETE` | `{"em":83.4,"dur":10}` → `{"geracao":4}`; o resultado vem no `/estado` |
| `POST /api/destaq/{id}/gerar` | `{"qualidade":null,"a_noite":false}` → `{"ok":true}` |
| `GET /api/destaq/acervo?q=risada&midia=` | → seção 10 |
| `GET /api/destaq/acervo/{origem}/{ref}/arquivo` | arquivo |
| `POST /api/destaq/{id}/ia/estimar` · `POST /api/destaq/{id}/ia` · `GET|DELETE /api/destaq/ia/{pedido}` | `mapas/ia.md` §2 |
| `POST /api/destaq/{id}/religar` | `{"video","caminho"}` ("o vídeo mudou de lugar") |
| `DELETE /api/destaq/{id}` · `POST /api/destaq/{id}/restaurar` | vai para a lixeira por 30 dias |
| `GET /api/destaq/{id}/gerar` | antes de apertar → `{"previsao_s":240|null,"aprendido":false,"avisos":["1 meme ainda está baixando: sai sem ele."]}` |
| `DELETE /api/destaq/{id}/gerar` | cancela a geração ou tira da fila → `{"ok":true}` |
| `POST /api/destaq/{id}/videos` | `{"uid","arquivos":[],"links":[],"antes_de":null}` → igual a `/ops` (acrescenta vídeo num projeto aberto) |
| `POST /api/destaq/{id}/arquivo` | `{"caminho"}` → `{"origem":"arquivo","ref","nome","midia","dur","url"}` (foto, som, narração da pessoa) |
| `GET /api/destaq/{id}/arquivo/{ref}` | o arquivo, com faixa (206); narração com palavrão já vem com o bipe |
| `POST /api/destaq/{id}/preparar` | `{"video":"V1"}`: refaz o preparo que deu erro |
| `POST /api/escolher_videos` | `{"um":false,"tipo":"video"|"midia"}` → `{"arquivos":[{"caminho","nome","tamanho"}]}` (cancelou = lista vazia; sem janela do Windows = 404) |
| `POST /api/destaq/ditado` | o som gravado no campo do chat → `{"texto","aviso"}` |
| `POST /api/destaq/celular` | abre o recebimento pelo QR → `{"id","url","qr":"data:image/…","expira_em":900}` |
| `GET /api/destaq/celular/{id}` | → `{"estado":"esperando|recebendo|parado","arquivos":[{"nome","tamanho","recebido","caminho":null|"…","erro":null|"…"}]}` |
| `DELETE /api/destaq/celular/{id}` | fecha; o que já chegou inteiro continua valendo |

Os formatos exatos são os de `web/src/api/tiposDestaq.ts` (a tela já roda com eles). O que a 0.4 fixou:

- `/ia/estimar` recebe `{"frase","agulha","selecionado"}` e `/ia`, os mesmos mais `uid` → `{"pedido"}`. Pedir sem ter visto o custo
  daquela frase há pouco devolve **428** com a estimativa: a tela mostra o cartão do custo.
- Estado do projeto na lista: `preparando | editando | fila | gerando | pronto | erro`, com `progresso` (0 a 1) quando anda.
- `/gerar` com vídeo da linha do tempo sumido → **409** com a frase; vídeo que não aparece no vídeo final não atrapalha.
- `/religar` com arquivo de outro tamanho e outra duração → **409**; dando certo, sobe o `rev`.
- `placa.ignorar` pela rota pode vir como `{"video","s","ponto_no_quadro":{"x","y"}}` (0 a 1 do quadro do **projeto**): o app acha a
  placa que está ali e troca pela área certa; não achou = recusada.
- `janela`: `de` e `ate` no relógio **final**; arquivo com faixa (206).
- Mudança do próprio app (a fala trouxe um item que esperava, um meme baixou) também sobe o `rev` e chega pelo `/estado`.

O que a 0.5 fixou:

- **Todo `POST` que muda o projeto leva `uid`** (`/ops`, `/chat`, `/chat/{p}`, `/desfazer`, `/refazer`, `/sugerir`, `/videos`). A fila da tela
  mora no navegador e pode voltar dias depois, ou de duas janelas: envio repetido devolve o mesmo resultado, com o projeto de agora.
- **Volume no projeto que a tela recebe:** `itens[].ganho_db` é o ajuste de fábrica do arquivo, **sem** o volume da pessoa: toque com
  `ganho_db + volume_db` (`volume_db` −60 = mudo; `ganho_db` null = ainda não medido, use −6). `musicas[].ganho_previa` já tem o volume e o
  ajuste, no nível das **pausas** da fala: tire 8 dB enquanto alguém fala. Som mono não ganha nem perde nada.

O que a 0.6 fixou:

- `POST /videos` repetido (mesmo `uid`) não traz duas vezes e devolve o pedido daquela vez.
- `ref` com pasta vai codificado (`%2F`) em `/arquivo/{ref}` e em `/acervo/{origem}/{ref}/arquivo`; o servidor aceita os dois jeitos.
- **428** de `/ia`: `{"detail":{"mensagem":"frase","estimativa":{…}}}`.
- Enquanto a base não chega, a prévia toca o **original com o som dele**, com um aviso só, que cobre as duas proteções ligadas no canal:
  "Prévia provisória: a placa e o palavrão ainda aparecem aqui; no vídeo pronto saem protegidos". É só na tela de quem edita.
- `borrar` por um toque na imagem (`ponto_no_quadro`) fica para depois da 1ª versão: o botão continua escondido.

`preparo`: `{"V1":{"arquivo":"ok","onda":"ok","fala":{"estado":"fazendo","ate_s":620},"placas":{…},"base":{"estado":"fazendo","partes":[{"de":0,"ate":60,"url":"…"}],"url":null},"original":{"url":"…"}}}`.
**A base vem só em partes** de ~60 s (`url` fica sempre null; `estado:"ok"` quando `partes` cobre o vídeo inteiro) e o som num
arquivo só. Refazer uma parte ("Não é placa") cria um arquivo com **outro nome**: a `url` da parte muda e a antiga continua
abrindo por alguns minutos.
Enquanto a base não chega, o player toca o **original**, com o aviso (chave `previa_original`, ligada). Se o navegador não tocar o original (HEVC), toca os pedaços da base que houver.

Erros: `{"detail":"frase em português que a pessoa entende"}`. Mudança que chega com `rev_base` velha **não** é erro: aplica
o que ainda tem alvo e devolve o resto em `recusadas`.

## 10. Acervo e som (chat)

```python
# cortes_app/destaq/acervo.py
def buscar(texto: str, midia: str | None = None, usados=(), limite: int = 3) -> dict
    # {"q","etiqueta","opcoes":[{"origem","ref","nome","midia","dur","url","ganho_db"}],"para_baixar":[…],"reserva":[…],"enviar":true}
# cortes_app/destaq/midia_item.py   (o editor_render e o Mistura chamam; a imagem entra por UM gancho no editor_render)
def info_midia(item, pasta, ow, oh, dur, fps) -> dict | None     # {"caminho","tipo","modo","fundo","tem_audio"}
def lugar(item, ow, oh, rostos, ocupado) -> dict                 # {"x_pct","y_pct","larg_pct"}: resolve o "auto" e grava no item
def ganho_item(item, projeto=None) -> float                      # dB, já com o volume_db da pessoa; serve para som mono (não some
                                                                 # nem tire nada); -120 = mudo. O que vai para a tela: §9, "O que a 0.5 fixou"
# efeitos.Mistura ganha: itens=[(arquivo, t, dur, ganho_db, comeco)] e musicas=[(arquivo, ganho_db, ini, fim, comeco)]
# cortes_app/destaq/sugerir.py
def sugerir(ctx: dict, cfg: dict) -> list[dict]                  # operações prontas, "por":"sugestao", com "motivo"
```

## 11. Regras para todas as equipes

1. Texto, comentário, commit e documentação em português do Brasil, simples. Texto na tela sem termo técnico: nada de
   "lote", "render", "trecho", "âncora", "operação".
2. O repositório é **público**: nada de mídia, chave, e-mail, nome de pessoa, caminho de PC ou texto de terceiro com licença
   GPL/AGPL. Vídeo e som de teste são gerados na hora (FFmpeg `lavfi`, voz sintética).
3. Só ferramenta grátis, com licença que permita vender o app; registre em `TERCEIROS.md`.
4. O PC de quem usa pode ser fraco (4 núcleos, sem placa de vídeo), com Windows 10/11, disco D:, nome de pasta com acento e
   espaço. Nada no C:.
5. Placa borrada desde o primeiro quadro e bipe valem em **todos** os caminhos: base, janela e vídeo final.
6. Paleta só por variável de tema (nunca roxo). Tela boa em 1366×768, 1920×1080 e 390 px.
7. Cada parte nova tem teste. Antes de entregar: `python3 -m pytest -q tests/unit tests/api` inteiro e os de mídia da sua
   área passando; e um crítico que não construiu dá **90 ou mais** em cada área (funções e robustez no Windows; interface e
   design; qualidade visual do vídeo). Abaixo disso, conserta e repete.
8. O conjunto de frases que mede o intérprete é escrito por quem **não** viu o intérprete.
9. O que não foi medido ou testado, diga que não foi.

## 12. Aceite

Com vídeos sintéticos que imitam um dia de trabalho (celular em pé, câmera deitada em 4K e um arquivo sem fala): as 15
cenas de `mapas/premissas.md` (e), com PC de 4 núcleos e sem placa de vídeo.
