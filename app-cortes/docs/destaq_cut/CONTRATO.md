# Destaq Cut — contrato de construção (versão 1.1, 22/12/2026)

> **A 1.1 é a 1.0 com os acertos de três críticos, cada um conferido no código antes de entrar** (§18). O que mudou está marcado **(1.1)**.
> Nenhum nome de operação, rota ou função já combinado mudou, nem o número das seções; de campo, só saiu `desfoques[].quadro`, que ninguém
> chegou a ler (virou `quadros`, §8.6). O que cada equipe faz agora está na §17; o que foi decidido, na §16. Conferido em 22/12, entre 02:04 e 02:25 UTC, contra: motor
> `ebba07a`, chat `5e58c5f`, tela `9f3ec86`, `wt/nucleo` `887853f` (que junta os três) e as cinco partes do núcleo ainda em obra. "Medido" = rodado; "conta" =
> calculado; o resto foi lido no código.

Este arquivo é a combinação entre as equipes que constroem o Destaq Cut ao mesmo tempo. **Os nomes, campos e formatos
daqui já estão em uso por mais de uma equipe: não troque sem avisar o coordenador.** O que ainda não está aqui, cada
equipe decide na sua área e escreve no relatório de entrega. Se um fato do código desmentir algo deste arquivo, vale o
fato: faça o certo e conte o que mudou.

**Mudança de contrato no meio da obra (1.1):** só o coordenador muda este arquivo. Cada mudança sobe a versão, ganha a marca dela no texto e uma linha na §17, na
equipe que precisa agir. Quem lê uma versão nova começa pela §17.

Leia também: `mapas/` (o que cada leitor achou no código, com arquivo e linha), `provas/` (protótipos que já rodaram)
e `../DESTAQUE_CUT.md` (plano aprovado). Onde um mapa e este contrato discordarem, vale o contrato.

## 1. O que é

Uma aba nova, `/destaq-cut`, para editar à mão, bem parecida com o CapCut, com um **chat** em que a pessoa pede a
edição falando ou digitando ("quando eu falar de grana deixa verde com o R$", "bota uma risada quando ele cai", "corta
de 2:10 a 2:40"). O projeto começa **limpo**: só as regras fixas do canal (placa borrada, bipe, dinheiro verde, legenda
do canal). O botão "Sugerir pra mim" põe ideias como itens comuns, uma por linha, cada uma com Desfazer. Tudo o que é
comum funciona **sem IA**; a IA paga é um extra que só entra depois de a pessoa ver o custo e confirmar.

Entra na primeira versão: chat com microfone; linha do tempo de várias faixas (arrastar, aparar, dividir, apagar,
copiar); prévia ao vivo com a legenda de verdade; textos na tela; zoom (inclusive o que fica e o mirado num ponto), tremor, congelar,
velocidade de 0,25x a 16x, replay, transições, raiva, "to be continued"; memes, sons, emojis e animações; música, por
pedaço; cortar, dividir e devolver; riscar palavra da fala; acelerar ou cortar pausas como regra do projeto; regras de
legenda; "O que eu pedi" com desfazer e refazer; "Ver este momento" (10 s de verdade); gerar; trazer vídeo do celular
pelo QR; **mover e aumentar a imagem à mão, borrar à mão um alvo que anda e "Começar igual ao último projeto" (1.1)**.

Fica para depois: quadros-chave, tirar fundo, tradução, dividir em partes, achar cena pela imagem, áudio de gravador
separado, IA local.

**Por quê (1.0).** Quadros-chave: o zoom que fica e a rampa cobrem os pedidos reais. Tirar fundo e achar cena pela imagem: modelo pesado para PC
sem placa de vídeo. Tradução: nenhuma opção grátis medida. Dividir em partes: o projeto tem um vídeo pronto só (`E1`). Gravador separado: exige
sincronizar; a narração (§8.1) cobre o uso comum. IA local: 0 de 22 no teste de 13/12. Também fica: copiar o projeto inteiro.

**Também para depois, com a resposta do chat (1.1).** Em pé e deitado do mesmo projeto ("Um projeto tem um formato só. Dá para mudar em Formato.");
gravar a voz dentro do app ("Grave no celular e traga em Colocar › Som, como narração."); clarear a imagem ("Não mudo a luz do vídeo."); escolher vários itens de uma vez na
linha do tempo (os painéis e o `selecao` são de um item só).

**Editar no celular (1.1).** A dona decidiu que o dono do canal edita no PC **e** no celular. A tela já nasce para 390 px e o miolo é Python puro, mas quem roda no celular é o app
Android de `docs/CELULAR.md`, em obra separada. Nesta versão o celular só **manda** vídeo pelo QR, e o app diz isso: na lista vazia ("Edite aqui no PC. Do celular, por
enquanto, você manda os vídeos."), nas novidades e no guia.

## 2. Equipes e donos de arquivo

Só o dono mexe no arquivo. Precisa de uma linha em arquivo dos outros? Ponha no relatório de entrega (arquivo, lugar,
linha), ou faça a mudança mínima, marcada com `# destaq:`, e avise.

| Equipe | Onde | É dona de |
|---|---|---|
| **núcleo** (sessão coordenadora) | branch principal | `cortes_app/destaq/{__init__,projeto,ops,preparo,conversa,destaq_api,celular_api}.py`, `origem.py`, `pipeline.py`, `servidor.py`, `limpeza.py`, `disco.py`, `fila.py`, `config.py`, `docs/API.md`, este contrato |
| **motor** (imagem, tempo e legenda) | `claude/destaq-cut-motor` | `renderizar.py`, `editor_render.py`, `legendas.py`, `numeros.py`, `valores.py`, `pausas.py`, `copia_leve.py`, `placas.py`, `rostos.py`, `cenas.py`, `animacoes.py`; novos `cortes_app/destaq/{tempo,textos,base,janela,legenda_projeto}.py` |
| **chat** (chat, IA e som) | `claude/destaq-cut-chat` | novos `cortes_app/ia/*` e `cortes_app/destaq/{interprete,modo,resposta,conferencia,vocabulario,ancoras,acervo,sugerir,ia,midia_item}.py`; `selecionar.py`, `critico.py`, `referencias.py`, `simulador.py`, `pedido.py`, `ditado.py`, `busca_fala.py`, `efeitos.py`, `extras_corte.py`, `musica_yt.py`, `memes.py`, `sfx.py`, `efeitos_prontos.py` |
| **tela** | `claude/destaq-cut-tela` | tudo em `web/src` para o Destaq Cut: `pages/DestaqCut.tsx`, `pages/destaq/*`, `lib/destaq/*`, `api/{destaq,tiposDestaq,destaqMock}.ts`, `components/AssAoVivo.tsx`, `lib/{libass,playerBase,moduloVazio}.ts`, e as mudanças de `Layout.tsx`, `App.tsx`, `index.css`, `index.html`, `vite.config.ts` |

**Arquivos que a 0.5 não listava (1.0; completado na 1.1).** `d/` = `cortes_app/destaq/`, `t/` = `tests/`.

| Equipe | Também é dona de |
|---|---|
| núcleo | `d/{conversa_ia,sempre}.py`, `celular.py`, `leve.py`, `transcrever.py`, `midia.py`, `previsao.py`, `noite_auto.py`, `agenda_dia.py`, `diagnostico.py`, `canais.py`, `canais_api.py`, `pacote_canal.py`, `{fila,dia_a_dia,capitulos,curta,editor,narracao}_api.py`, `recursos/celular_receber.html`, `t/{destaq_motor_falso,destaq_apoio,destaq_encaixe,destaq_mundo,destaq_projeto_provisorio,tipos_da_tela}.py`, `t/dados/destaq/{ops.json,gerar_ops.py,encaixe.json.gz}`, `t/unit/test_174_guarda_neutro.py` |
| motor | `d/{efeitos_projeto,midia_imagem,bipe_narracao}.py`, `narracao.py`, `t/{ensaio_seco,olhar_destaq}.py`, `t/dados/destaq/{tempo.json,gerar_tempo.py,igualdade.json.gz}` |
| chat | `t/unit/destaq_medidor.py`, `t/dados/destaq/{frases,contextos}.json` |
| tela | `components/{LogoDestaq,CampoPedido,ToastDesfazer,ui}.tsx`, `pages/ErroDaTela.tsx`, `api/destaqMockAss.ts`, `tailwind.config.js`, `web/testes/destaq/*`, `web/testes/{player,emendas,bancada}*` |

**`conversa.py` é do núcleo.** O arquivo do chat com esse nome passou a se chamar **`resposta.py`** (`from . import resposta as K` em `interprete.py`).

O teste é de quem fez o que ele testa. **A tela antiga (1.1):** o que ela precisa saber do projeto é do núcleo, parte N‑D, e são estes arquivos de `web/src`:
`api/{client,diaADia,fila,mock,types}.ts`, `components/{Agendamento,CustoIA,FilaNoite,Limpeza,Notificacoes}.tsx`, `lib/{contexto.tsx,formato.ts}`, `pages/{Configuracoes,Hoje,MeusCortes,
Publicar}.tsx`, `pages/lote/{LotePagina,ProjetoPronto,Prontos}.tsx`. `Layout.tsx` é da tela (T2). Exceções de N‑D já feitas e aceitas: uma linha em `busca_fala.py`, uma em `valores.py`
e a lista de trabalhos de `Layout.tsx`; depois disso, quem precisar de algo ali pede a T2.

`web/dist`, `versao.json`, `versao.sig`, `CLAUDE.md`, `LEIAME.md` e o texto de novidades: só o coordenador. `requirements.txt`, `web/package.json` e `TERCEIROS.md`: pode
acrescentar, avisando no relatório. As outras funções em construção no app (pacote de 8, postar sozinho) mexem em `pipeline.py`, `servidor.py`, `renderizar.py`,
`legendas.py`, `Layout.tsx` e `types.ts`: quem junta e em que ordem é o coordenador, uma de cada vez, e **depois de cada junção os retratos da §8.2 são conferidos de novo**.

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

A tela faz a mesma conta em `web/src/lib/destaq/edl.ts` (`montarEdl(projeto, tempo?)`), e as duas são conferidas pelos **mesmos casos** em
`tests/dados/destaq/tempo.json` (dono: motor):
`[{"nome","corte","falas","infos","fps","esperado":{montagem,passadas,total_montado,total_final},"pontos":[{"video","s","montado","final"}],"volta":[…]}]` (`volta`: §3.2).

- **Quadros por segundo:** `projeto.fps(proj, cfg)` (núcleo), a mesma conta do render: número em `cfg["fps_saida"]`; senão 60 se o vídeo do
  **primeiro** pedaço tem 50 ou mais; senão 30. A tela recebe em `projeto.fps` e chama `montarEdl(projeto, {fala, fps: projeto.fps})`.
- **`falas` tem duas formas.** Lista `{"V1":[[ini,fim,"p",prob]]}`: `montar_tempo`, `ass_do_projeto`, `fazer_som` e `renderizar_janela` (vídeo sem a chave =
  ainda não ouvido). Ficha `{"V1":{"estado","ate_s","palavras","segmentos"}}`: `ctx`, `sugerir`, `ia.montar`, `gravar_emendas`, `renderizar_corte`.
  `projeto.falas` dá a ficha.
- `montar_tempo` aceita o projeto ou o `corte`, com o mesmo resultado (conferido).
- **Plano B, ligado (§16):** `/ops`, `/chat` e `/estado` mandam `tempo` ao lado de `projeto`, e a tela usa `montarEdl(p, {tempo})`. A conta dela vale enquanto a pessoa
  arrasta. Portão da junção: a tela passa **todos** os casos de `ops.json` e de `tempo.json`, com `pontos` e `volta`.

### 3.1 A conta, passo a passo (1.1)

Tudo em quadros **inteiros**; segundo, só na entrada e na saída. `Q(v) = round(v*fps)`, com meio para o par, como o Python (`Math.round` não serve). `MIN = max(2, ceil(0,06*fps))`.
É o que `tempo.py` faz hoje; entre aspas, o caso de `tempo.json` que confere cada regra.

1. **Trecho.** `a = max(0, inicio)`, `b = min(fim, duração do arquivo)`, `n = Q(b-a)` quadros. **O quadro é contado do começo do trecho, `Q(s-a)`, e nunca `Q(s)`:** o começo pode cair
   fora da grade. Menos de `MIN` quadros não entra. ("trecho começa fora da grade", "fim do trecho passa do arquivo")
2. **Tira o que sai:** riscos ligados e pausas cortadas, cada um `Q(x-a)` a `Q(y-a)`. Sobra menor que `MIN` sai junto. O risco usa `emenda` se cada ponta dela está a até 0,4 s da ponta da
   palavra; senão, as bordas da palavra (`tempo.faixa_do_risco`). ("risco com emenda no ponto quieto", "dois riscos com lasca no meio")
3. **Quadro parado:** `congelar` com `acrescenta:true`, e `continua` a não ser que venha `acrescenta:false`. Dura `fim-inicio` (sem `fim`: 1 s; no `continua`, 3 s), de 0,3 a 10 s. Entra no
   primeiro trecho que contém o instante; se nenhum, no que termina nele. A menos de `MIN` quadros de uma ponta, encosta nela. ("congelar no começo", "continua no fim do vídeo")
4. **Montado** = a soma do que ficou, na ordem dos trechos.
5. **Velocidade escolhida:** 0,25 a 16; diferença de 1x menor que 0,02 não conta; o pedaço precisa de 0,1 s. Vale só na **primeira** vez que o instante aparece, ou no `trecho` do item. Duas
   sobrepostas: manda a que começa antes; a outra vale no que sobrou. `rampa`: `p = min(Q(0,2), n div 9)`; se `p ≥ Q(0,1)`, três degraus de `p` quadros na entrada, `round(vel**(j/4), 4)` com
   j = 1, 2, 3, e os mesmos ao contrário na saída; senão, sem rampa. ("duas velocidades sobrepostas", "rampa", "rampa que não cabe", "efeito sem dono cai na primeira cópia")
6. **Pausa acelerada:** em **todas** as cópias do trecho, só onde não há velocidade escolhida e com miolo de `Q(0,3)` ou mais. ("velocidade escolhida ganha da pausa", "tudo junto")
7. **Replay:** faixa de 0,3 s ou mais; de uma maior que 6 s ficam os **últimos** 6; velocidade 0,5 a 1 (padrão 0,7); `vezes` 1 a 4. As repetições entram logo depois do fim da faixa.
8. **Final:** o montado é dividido nas pontas das faixas dos passos 5 a 7. Passada de `n` quadros a `vel` vira `max(1, round(n/vel))` quadros. Acima de 4x, sem som.

**Vídeo ainda sendo ouvido (1.1).** O que não foi ouvido não é silêncio: com `infos[V].ouvido` (segundos; N‑A põe quando a fala está `ouvindo`), as pausas daquele vídeo param ali, como se ele acabasse
em `ouvido`: vale `min(dur, ouvido)`. Só as pausas: os trechos continuam até `dur`. Sem a chave, o vídeo já foi ouvido inteiro. Um caso em `tempo.json`. Dono da conta: motor (M1). `renderizar_janela` não recebe `infos`: ali vai em `corte["ouvido"] = {"V1": s}` (N‑A põe os dois).
- Ao olhar e ao converter: `enquadrar(…, modo=base.modo_para_olhar(corte, V))`, e `base.com_a_mao(corte, V)` como a base de `placa_no_ponto` e `area_na_origem`; sem isso o recorte feito à mão não entra na conta.

**Pausas** (`tempo.achar_pausas`): palavras em ordem; vídeo com menos de 3 não tem pausa. Fim da palavra = `min(fim, ini + max(0,5; 0,09 × letras))`. Silêncio de `max(minimo_s, 0,4)` ou mais vira
pausa, de 0,15 s depois da fala a 0,20 s antes da próxima; o silêncio do começo (desde 0) e o do fim (até a duração) contam sem essa folga na ponta. Pontas com 3 casas. O jeito é
o da regra, trocado pela **última** exceção que cobre metade ou mais da menor das duas faixas. `/fala` mostra as pausas por esta mesma função: quem chama passa `max(minimo_s, 0,4)`.

### 3.2 De um relógio para o outro (1.1)

Nenhuma conversão divide por `vel`: usa a **proporção da passada**, `(fim_no_final - em) / (ate - de)`, em que `fim_no_final` é o `em` da passada seguinte (na última, `total_final`). `vel` é
o número pedido; os quadros já foram arredondados. A tela divide por `vel` hoje e, mesmo com o `tempo` certo do servidor, erra mais de meio quadro em 7 dos 43 casos, até 0,24 s a 16x (medido).

| Conversão | Python | TypeScript | Regra |
|---|---|---|---|
| origem → montado | `para_montado` | `paraMontado` | a primeira vez que aparece, ou no `trecho` pedido; o fim do pedaço já é do seguinte, menos no último instante do vídeo; cortado = `None`/`null` |
| montado → final | `para_final` | `montadoParaFinal` | pula as passadas que voltam (replay); a emenda pertence à passada seguinte |
| final → montado | — | `finalParaMontado` | a proporção ao contrário |
| final → origem | `para_origem` | `paraOrigem` | no replay, a cena repetida; no quadro parado, o instante dele; no `total_final`, o último instante; fora do vídeo, `None`/`null` |

É a volta final → origem que decide onde está a agulha e o que "aqui" quer dizer. `tempo.json` ganha, em cada caso, `"volta":[{"final","video","s","trecho"}]`, com pelo menos um ponto no replay, a 16x,
no quadro parado e no último instante; tolerância 0,001 s nos dois lados. Dono: motor (M2).

## 4. O projeto: `<lote>/destaq.json`

É a verdade. O `plano.json` é compilado dele na hora de gerar. Projeto = lote com `lote.json.origem = "destaq"` e
`modo = "edicao"`.

```json
{"versao":1,"rev":41,"id":"2026-12-21_corre_ab12","nome":"Corre de sexta","canal":"meu-canal","formato":"vertical","prox":{"i":9,"t":3,"r":2,"m":1,"d":1,"n":12},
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
 "desfoques":[],"placas_ignoradas":[],"dados_ignorados":[],"enquadramento":{"V1":{"modo":"auto","partes":[]}},
 "regras":[{"id":"g1","chave":"legenda.dinheiro","valor":{"cor":"#3EE58A","prefixo":true},"frase":"grana verde com R$","nos_cortes":null}],
 "pedidos":[{"n":8,"uid":"m-8f2c","quando":"2026-12-21T20:11:03","por":"chat","frase":"quando eu falar trezentos conto bota...",
   "resumo":"Texto \"R$ 300 NO BOLSO\" em 1:23","estado":"aplicado","ligado":true,"alvos":["i1"],"ops":[],"inversas":[]}],
 "pendencias":[{"id":"p3","n":11,"resposta":{}}],
 "rev_gerada":null}
```

- Ids (`i`, `t`, `r`, `m`, `d`, `v`, `c`, `n`…) nascem no servidor, sobem sempre e nunca são reusados. A tela usa `tmp-…` só até a
  resposta chegar.
- `canal` é sempre o id de verdade: criar com `""` grava o do canal padrão (1.1).
- `por`: `chat | ia | mao | sugestao`. `estado` do pedido: `aplicado | esperando | pendente | desfeito`.
- `pos` (texto e mídia): `modo` = `alta | media | baixa | livre | auto`; no `livre`, `x_pct` e `y_pct` são o **centro**
  do item em % do quadro (0 a 100) e `larg_pct` a largura (mídia).
- `itens[].estado` da mídia: `pronto | esperando` (ainda baixando: o vídeo sai sem ele, com aviso) `| erro` (não baixou).
- Faixa e tipo: `texto`→`texto`; `efeito`→`zoom, tremor, congelar, velocidade, replay, transicao, raiva, continua`;
  `midia`→`midia`.

**Unidade de cada posição (1.1)** — a fonte de metade dos enganos entre as equipes:

| Onde | Unidade | De que quadro |
|---|---|---|
| `pos.{x_pct,y_pct,larg_pct}`; `x_pct`, `y_pct` do zoom | % (0 a 100), centro | do **projeto** |
| `enquadramento[V].partes[].{x_pct,y_pct}` | % (0 a 100), centro do recorte | da **filmagem** |
| `desfoques[]`, `placas_ignoradas[]`: `x, y, w, h`; `desfoques[].trilha` | fração (0 a 1), canto e tamanho | da **filmagem** |
| `area_no_quadro`, `ponto_no_quadro`, `desfoques[].quadros` | fração (0 a 1) | do **projeto** |
| `base[V].placas[]` | % (0 a 100), canto e tamanho | da **filmagem** |
| `base[V].enquadramento` | fração (0 a 1); `rostos` e `planos`, no quadro do projeto | da **filmagem** |

### 4.1 Quem escreve, limites e versões (1.0)

```
<lote>/                          (1.1: a árvore que as partes do núcleo dividem)
  lote.json  status.json  plano.json  destaq.json  destaq.json.bak  entrada/  prontos/
  destaq/  ops.jsonl  preparo.json  janela.json  resumo.json
           fala_V1.parcial.json             {"ate_s","palavras","segmentos"} do que já foi ouvido; some quando a fala fica pronta
           enquadro/V1_0003.json  placas/V1_0003.json    o que o motor viu em cada pedaço, como ele devolveu
           junto/V1_enquadro.json  junto/V1_placas.json    a junção dos pedaços (§8.3): fora do preparo, só se lê
           base/V1_0003_v2.mp4  som/V1_v1.m4a  tira/V1_v1.jpg  onda/V1_v1.json  janela/<geracao>/
           arquivos/                        o que a pessoa trouxe; arquivos/protegidas/ = narração com bipe; narracao/<ref>.json
```

| Arquivo | Quem escreve |
|---|---|
| `destaq.json`, `.bak`, `destaq/ops.jsonl` | só `projeto.fazer` e `projeto.mudar` |
| `lote.json` | só `pipeline.mudar_lote` (nasce em `projeto.criar`) |
| `plano.json` | a edição, só `projeto.compilar`, ao gerar; título, descrição, hashtags, horário, capa e `postado_em` ficam como a geração e Publicar deixaram |
| `status.json` | só a geração; parado = `"editando"` |
| `destaq/preparo.json`, `janela.json`, `enquadro/`, `placas/`, `junto/` | só `preparo.py` |

- **`lote.json.videos[]` (1.1):** `id, nome, caminho, tamanho, mtime, duracao, w, h, fps, tem_audio, gravado_em, vertical, transcricao_chave, fonte, origem ("pc"|"link"|"cartao"|"gopro"|"celular")`. É
  **`duracao`** aqui e **`dur`** no `destaq.json`: a mesma, a do arquivo, sem arredondar. A fala pronta mora em `CACHE/<transcricao_chave>.json`.
- **`cfg["_projeto"]` (1.1)** = o caminho de `<lote>/destaq/arquivos`: é contra essa pasta que vale o `ref` de `origem:"arquivo"`. Quem põe é `pipeline.cfg_do_lote`.
- **Limites:** 400 itens por lista, 500 pedidos (os mais velhos feitos à mão perdem o Desfazer primeiro). No vídeo: 400 textos, 600 efeitos, 80
  imagens; passou, avisa. Com 500 pedidos, `projeto` pesa 200 KB (medido).
- **`rev_gerada`** = `rev` do vídeo pronto. Mudança que não aparece no vídeo (o nome) leva os dois juntos: a tela não pede para gerar à toa.
- **Versão:** `versao: 1`. Campo novo opcional não muda o número: `ops.completar` põe o que falta. Dado que mude de forma: `versao: 2`, uma função
  `_de_1_para_2` em `ops.py`, chamada por `projeto.ler`, e o arquivo antigo em `destaq/destaq.v1.json`. Projeto de versão maior que a do app: 409
  "Este projeto foi feito num Destaq mais novo. Atualize o app para abrir.", sem gravar nada. **App que voltou para uma versão de antes do Destaq Cut (1.1):** ela
  trata o projeto como um lote qualquer. `destaq.json` e os vídeos do PC ficam, mas a limpeza de 3 dias leva as cópias que o app fez (arrastadas, baixadas) de projeto já
  gerado (`limpeza.py`, 2ª passada). Quem publica a versão sabe disso antes de voltar atrás.

**Campos novos, todos opcionais:**

| Campo | Quem põe | Para quê |
|---|---|---|
| `riscos[].emenda` `[ini,fim]` | N‑A, com `pausas.gravar_emendas`, **fora** do pedido da tela (medido: ~0,2 s por palavra) | tela, legenda e vídeo cortam no mesmo ponto quieto |
| `itens[].pos.{x_pct,y_pct,larg_pct}` com `modo:"auto"` | N‑A, com `midia_item.lugar`, depois de o preparo olhar aquele momento | a prévia e o vídeo põem a imagem no mesmo ponto. **Vale enquanto nada do que decidiu o lugar mudar (1.1):** `pos.feito_para` guarda formato, enquadramento do vídeo, `video`, `inicio`, `fim` e a largura pedida; mudou um deles, o lugar é escolhido de novo. `livre` nunca é refeito. `feito_para` não vai para a tela |
| `itens[].modo`, `itens[].tela_cheia` | `projeto.publico`, só para a tela (`modo` de `midia_item.info_midia`: `cartao \| alfa \| screen \| multiply \| lumakey \| colorkey`; null = ainda não medido) | usar o quadro inteiro e `mix-blend-mode` (`screen` também para `lumakey`; `colorkey`, só em "Ver este momento") |
| `fps`, `itens[].ganho_db`, `musicas[].ganho_previa` | `projeto.publico` (null = ainda não medido) | §3 e §9 |
| `itens[].x_pct`, `itens[].y_pct` (zoom, 1.1) | a pessoa | em volta de que ponto o zoom cresce; sem eles, 50 e 40 (§8.5) |
| `enquadramento[V].partes` (1.1) | `enquadramento.definir` com `inicio` e `fim` | enquadramento só de um pedaço (§8.5) |
| `desfoques[].{s,segue}` (1.1) | a pessoa | o instante em que ela marcou, e se o borrão anda com o alvo (§8.6) |
| `desfoques[].{trilha,estado}` (1.1) | N‑B, com `base.seguir_area` | `trilha` `[[s,x,y,w,h],…]`; `estado`: `seguindo \| pronto \| perdeu` |
| `desfoques[].quadros` (1.1) `[[s,x,y,w,h],…]` | `projeto.publico`, calculado a cada vez | a tela desenha o borrão onde ele vai ficar. Substitui o `quadro` da 1.0, que N‑C grava, ninguém lê e envelhecia ao mudar o formato |
| `regras[].sempre` | `projeto.publico` | a regra vale nos projetos novos (§7.3) |

### 4.2 API do núcleo (1.0)

```python
# destaq/projeto.py   erros (.codigo): ErroProjeto 409 ou o dado, Falta 404, Ocupado 503, SemEspaco 507 (1.1), Estragado, MaisNovo e Recusado 409
criar(arquivos, links, nome="", formato="vertical", canal="", como="") -> str     # como (1.1): id do projeto que serve de modelo, §9.1
acrescentar(lote, arquivos, links=(), antes_de=None, uid="") -> dict     chegou(lote, fontes, caminhos, origem="") -> list
ler(lote) -> dict      rev(lote) -> int      listar() -> list      resumo(lote) -> dict      publico(lote, proj=None) -> dict
listar_apagados() -> list                # (1.1) [{"id","nome","apagado_em","dias"}]: o que ainda está na lixeira e quantos dias faltam
fazer(lote, funcao, **args) -> dict     # funcao do ops.py -> {"projeto","rev","pedido","pendencia","recusadas","avisos"}
mudar(lote, f, subir=False) -> dict     # mudança do próprio app; f rápida, sem ler som nem vídeo
voltar_em(lote, proj=None) -> float | None       # (1.1) o voltar_em_s das rotas: o app está acabando algo sozinho
falas(lote, proj=None)   infos(lote, proj=None)   fps(proj, cfg=None)   tempo(lote, proj=None)   videos(lote)   mudar_video(lote, vid, **campos)
item(proj, dados, falas=None) -> dict   # pura: o plano.edicao da seção 8; com falas, já traz `ocultar` (§8.4)
corte(lote, proj=None, com_placas=True) -> dict  # item + emendas, base do preparo, narração protegida e bipes
compilar(lote, qualidade=None) -> dict   gerou(lote, rev)   em_uso(proj) -> set   sumidos(lote, proj=None, so_em_uso=True) -> list
guardar_arquivo(lote, caminho, nome="")   religar(lote, vid, caminho)   apagar(lote)   restaurar(lote)   limpar_lixeira(dias=30)   citados(lote)   liberar(lote)
# destaq/preparo.py
garantir(lote)   publico(lote) -> dict   progresso(lote) -> float | None   bases(lote, trechos=None, parcial=False, com_placas=True) -> dict   refazer_video(lote, vid)
olhando(lote, video, s)                          # (1.1) onde a pessoa está: o pedaço dali passa na frente (§8.3)
seguidos(lote, esperar=False) -> dict            # (1.1) as trilhas dos borrões à mão (§8.6)
caminho(lote, vid, qual, nome="") -> Path | None   cancelar(lote, oque="preparo") -> bool   ativo() -> bool   pedir_janela(lote, em, dur=10.0) -> int
janela(lote) -> dict | None   narracoes(lote, esperar=False)   narracao(lote, ref)   fala_da_narracao(lote, ref)
# destaq/conversa.py   responder(lote, corpo)   responder_cartao(lote, pid, opcao, texto="", uid="", corpo=None)   ouviu(lote) -> int   sugerir(lote, uid="")   falas(lote)
# destaq/conversa_ia.py  estimar(lote, corpo)   pedir(lote, corpo)   ver(pedido)   cancelar(pedido)
# destaq/sempre.py (1.1)  guardar(proj, n, lista, frase) -> set   responder(proj, chave, valor, resposta)   desfez(lote, n)   apagar(canal, chave)      # §7.3
# origem.py            eh_projeto(x)   so_de_lote(lote, msg="")   preparo_ativo()   frase_sumidos(lista)   citados()
# celular.py           receber() -> dict   recebidos(id) -> dict | None   fechar(id)
```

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

(1.0) `item.ancora` é só a lembrança de como o lugar foi achado; quem manda é `video, inicio, fim`. Mexer no lugar à mão apaga a âncora.

## 6. Operações

Toda mudança do projeto é uma lista de operações, venha do chat, da IA, da mão ou das sugestões. Tempos em segundos de
**origem**. A tabela é a única fonte: `cortes_app/destaq/ops.py` (`OPS`), do núcleo.

| op | campos | confirma antes? |
|---|---|---|
| `texto.inserir` | `video, inicio, fim, texto, estilo?, pos?, tamanho?, cor?, animacao?, ancora?` | não |
| `texto.mudar` | `id` + campos acima | não |
| `efeito.inserir` | `tipo, video, inicio, fim` + campos do efeito (seção 8), `ancora?`; no zoom, também `x_pct?, y_pct?` (1.1, §8.5) | não |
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
| `pausas.definir` | `jeito: manter\|acelerar\|cortar, velocidade?, minimo_s?` | cortar mais de 20 s |
| `pausa.mudar` | `video, inicio, fim, jeito` | não |
| `volume.definir` | `video, inicio, fim, ganho_db` (−60 = sem som) | não |
| `musica.inserir` / `musica.mudar` / `musica.apagar` | campos de `musicas[]` / `id` + campos / `id` | não |
| `legenda.trocar` | `video, inicio, fim, de, para` ou `de, para, todas:true` | não |
| `legenda.esconder` | `video, inicio, fim, ligado` | não |
| `regra.definir` / `regra.apagar` | `chave, valor, frase?` / `chave` | não |
| `desfoque.inserir` / `desfoque.apagar` | `video, inicio, fim, x, y, w, h, motivo, s?, segue?` (1.1, §8.6) / `id` | não |
| `desfoque.mudar` (1.1) | `id, inicio?, fim?, x?, y?, w?, h?, s?, segue?, motivo?` | não. Encurtar guarda o caminho; esticar põe `estado:"seguindo"` e guarda o que já foi achado; mudar a área, o `s` ou ligar `segue` apaga a `trilha` e segue de novo |
| `placa.voltar` / `dado.voltar` (1.1) | `id` do item em `placas_ignoradas` / `dados_ignorados` | não (proteger de novo não pergunta) |
| `placa.ignorar` | `video, inicio, fim, x, y, w, h` ("não é placa") | sempre |
| `dado.ignorar` (1.0) | `video, inicio, fim` ("não é dado pessoal": aquele bipe sai) | sempre |
| `enquadramento.definir` | `video, modo: auto\|rosto\|duplo\|cinema\|livre`; (1.1, §8.5) `inicio?, fim?` (só aquele pedaço) e, no `livre`, `x_pct, y_pct, escala` | não |
| `video.inserir` (0.6) | `video, antes_de`: só o servidor cria (§6.1) | não |
| `formato.definir` | `formato: vertical\|horizontal` | sempre |
| `projeto.renomear` | `nome` | não |

**Não existe** operação para desligar placa, bipe ou dado pessoal: pedido assim recebe `protegido`. `placa.ignorar` e `dado.ignorar` soltam **um**
engano do app de cada vez ("Peguei a Rua do Porto 25 reais" não é endereço), só pela mão da pessoa e sempre com confirmação; o chat, a IA e
as sugestões não podem mandar nenhuma das duas.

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
- **Desfoque e placa:** `x, y, w, h` são **fração de 0 a 1** do quadro de origem, não % (todas as unidades: §4).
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

### 6.2 Limites, efeito e volta (1.0)

Campos e faixas saem de `OPS`. Toda operação grava a inversa em `pedidos[].inversas` (operações internas, que nunca passam pela rota). O Desfazer
funciona em qualquer ordem. Sem nada para desfazer, `projeto.fazer` levanta `Recusado`, e a rota responde 200 com `pedido: null` e o aviso "Não há nada para desfazer." (1.1: é o que N‑C já faz).

| Família | Limites | Efeito | Desfazer devolve |
|---|---|---|---|
| `texto.*` | 160 letras, 4 linhas; tamanho 40 a 250 | item; emoji não é desenhado no texto: o núcleo avisa ao pôr. Pelo chat, o emoji que o acervo tem vira figurinha ao lado do texto, no mesmo `grupo`, e o que não tem é dito na resposta (1.1) | o item de antes |
| `efeito.*` | zoom 0,3 a 4 s (mirado: 0 a 100 %), tremor 0,2 a 3, congelar 0,3 a 5, velocidade desde 0,4 (0,25x a 16x), replay 0,5 a 6 (até 4 vezes), transição 0,1 a 0,5, raiva 0,4 a 4, continua 1,5 a 8 (`texto` até 40 letras) | item; no limite, para e avisa | idem |
| `midia.*` | volume −60 a 12 dB | item; o que não baixou nasce `esperando` | idem |
| `item.*` | mover para um momento cortado é recusado | troca o lugar, liga, copia | lugar inteiro ou nada |
| `trecho.*`, `fala.*` | pedaço de 0,1 s ou mais | corta, devolve, divide; os itens do pedaço ficam guardados | pedaço, ordem e itens |
| `pausas.definir`, `pausa.mudar` | 1,5x a 8x; `minimo_s` 0,4 a 10 (era 0,3, que a conta nunca usou; 1.1) | regra e exceção | a regra de antes |
| `volume.definir`, `legenda.*` | −60 a 12 dB; fala 60 letras | apara o antigo e vale por cima | o que havia ali |
| `musica.*` | `ajuste` −50 a 100 | por pedaço ou inteira | a música de antes |
| `regra.*`, `formato`, `renomear` | §6; nome 80 letras | vale para o projeto todo | o valor de antes |
| `enquadramento.definir` | `escala` 1 a 4; pedaço de 0,5 s ou mais | no vídeo todo, apaga os pedaços; num pedaço, apara os de antes e vale por cima (1.1) | o enquadramento de antes, com os pedaços |
| `desfoque.*`, `placa.ignorar` | área de 0 a 1 | borra (parado ou seguindo o alvo); ou solta **aquela** placa | a área |
| `dado.ignorar` | até 15 s de fala | solta **aquele** bipe de dado pessoal, no som e na legenda | o bipe |

**Um envio = um `uid` = um pedido na lista.** Envios seguidos com o mesmo `grupo` em `registrar` viram **um** pedido (setas, arrasto). Por isso, em "Sugerir pra
mim", `grupo` vai só dentro da operação e cada ideia leva `uid` `"{uid}:{k}"`: com ele no `registrar`, 2 ideias viram 1 linha (provado).

## 7. Resposta do chat

```python
# cortes_app/destaq/interprete.py  (chat)  Python puro, sem rede, sem IA
def interpretar(frase: str, ctx: dict) -> dict
```
`ctx = {"projeto", "falas": {"V1": {"estado":"ok|ouvindo|sem_fala|erro","ate_s":620.0,"palavras":[[ini,fim,"palavra",prob]]}}, "tempo"
(seção 3), "agulha": {"video","s","final"}, "selecionado": "i7"|null, "ultimo": "i7"|null, "opcoes_canal": {"arroba","tipo","nome"}, "buscar_acervo":
função ou null, "ia": {"pode":bool}}`. Opcionais (1.1): `"protecoes": {"placa":bool,"bipe":bool,"dados":true}` e, em `sugerir`, `"energia": {"V1":[dB a cada 50 ms]}`.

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
| `controle` | desfaz, refaz, gera, mostra | `botoes[{"id":"desfazer\|refazer\|gerar\|ver\|sugerir\|publicar"}]` |
| `varios` | uma frase com dois ou mais pedidos | `partes` (cada uma é uma resposta) |

`regra`: `{"chave":"legenda.dinheiro","pergunta_cortes":true}` quando a frase diz "sempre" (o app pergunta UMA vez se vale
também nos cortes automáticos). `botoes`: `{"id","rotulo"}` e, no `desfazer` e `refazer`, `n`, `quantos` ou `agora`. Texto do chat é puro, curto, sem link e sem termo técnico.

**Pergunta e resposta.** `escolher`, `confirmar`, `completar`, `baixar` e `esperando` viram uma pendência (`projeto.pendencias`:
`{"id":"p3","n":11,"resposta":{…}}`), e também `nao_achei` quando traz `guardado`; os outros tipos, não. `guardado` é sempre
`{"frase","agulha","selecionado","ultimo"}`. Resposta por texto a um `completar`: `interprete.completar(guardado, texto, ctx)`.
Fala que chegou: `interpretar(guardado["frase"], {**ctx, "agulha": guardado["agulha"], "selecionado": guardado["selecionado"]})`.
`varios`: cada parte que pergunta tem a própria pendência (`partes[i].pendencia`) e cada parte aplicada o próprio pedido
(`partes[i].pedido`). Quando a pendência continua viva com outra `resposta`, a tela mostra a resposta **nova**, no mesmo cartão.
A tela mostra **todas** as `linhas` e `avisos` de uma resposta da IA antes de "Aplicar".

```json
{"tipo":"varios","resumo":"São 2 pedidos.","partes":[
  {"tipo":"aplicado","resumo":"Zoom em 0:14.","ops":[],"pedido":12,"pendencia":null},
  {"tipo":"escolher","resumo":"","pergunta":"Em qual \"bora\"?","opcoes":[],"todas":true,"pedido":null,"pendencia":"p4"}]}
```

**A palavra não foi dita** (0.5). `nao_achei` com `guardado` e o botão `{"id":"aqui"}`: o pedido fica no cartão até a pessoa dizer
onde. Vale tocar no botão (a tela manda a opção `aqui:<vídeo>:<segundo>`) ou responder "aqui", "nesse ponto", "põe em 1:20": nos dois
casos é `interprete.completar(guardado, texto, ctx)` com a agulha daquele ponto, e o **mesmo pedido** entra ali. Um pedido que esperava a fala
e não achou a palavra vira `nao_achei` no mesmo cartão, em vez de esperar para sempre.

**O app não conseguiu ouvir** (1.1). Vídeo com `estado:"erro"` não é "sem fala": a resposta é `nao_achei` com "Não consegui ouvir o GH010001.MP4, então não sei onde você fala isso.", `guardado` e
os botões `aqui` e `ouvir_de_novo`. Nunca "ouvi tudo e não achei". O pedido que esperava a fala recebe a mesma resposta, no mesmo cartão.

**Certeza** (0.6; mais dura na 1.1). O pior erro é fazer a coisa errada com cara de certo: vale mais uma pergunta. Sai `confirmar`, com o que foi entendido e o que ficou de fora
("Entendi: legenda amarela. Não entendi "xablau". Faço só isso?"), sempre que:

- sobrou palavra da frase sem uso, a mesma palavra serviu para duas coisas, ou falta um detalhe que a pessoa não disse;
- **(1.1)** a frase fala de **vídeo, voz, som, música, rosto, foto, legenda ou texto** e a operação mexe em **outra** dessas coisas ("tira o som do vídeo e deixa só a música" não pode apagar a música);
- **(1.1)** a frase diz **cada, todo, toda vez** e saiu uma operação só, ou um número diferente do que ela conta;
- **(1.1)** o texto que vai para a tela não veio entre aspas, em maiúsculas nem logo depois de "escreve", "coloca o texto" ou "bota escrito" ("o texto tá muito em cima" não escreve "tá muito");
- **(1.1)** o pedido cita um lugar da imagem ("no painel", "na minha cara"): faz no meio, avisa e traz o botão `mirar`.

Quem confere isso é `conferencia.py` (chat), um **segundo leitor** que parte das operações e risca da frase o que elas explicam. `interpretar` já o chama no fim (`conferencia.conferir(frase, resposta, ctx)`): o que era
`aplicado` pode voltar como `confirmar`, `info` ("Já está assim, então não mudei nada") ou `nao_sei`; nunca o contrário. **"Não era isso"** num `confirmar`: o núcleo chama `interprete.nao_era_isso(frase, resposta, ctx)` (1.1; usa `conferencia.alternativas` por dentro) e mostra o que vier no
**mesmo** cartão: um `nao_sei` com até 3 opções, o botão da IA e a frase original em `guardado`. Não muda nada sozinho. Todo `confirmar` traz [Aplicar] e [Não era isso]. Nada
que mude o vídeo sai de negação, pergunta, hipótese ou citação. Pedido educado ("pode pôr um zoom aqui?") é ordem; para tirar, **uma** coisa por cima do vídeo sai direto, e pedaço do
vídeo ou mais de uma coisa vira `confirmar`. Resposta digitada a uma pergunta aberta: `interprete.responder_pendencia(resposta, texto, ctx)` → `{"opcao"}` ou None.

**Desfazer pelo chat (1.1).** Frase que só pode ser isso ("desfaz", "volta", "cancela isso", "ctrl z", "refaz", "desfaz o zoom") traz o botão com `"agora":true`: o **núcleo desfaz na hora**, um pedido,
e responde `aplicado` com "Desfiz: Zoom em 0:14." e o botão `refazer` com aquele `n`. Frase que só dá a entender ("n era pra cortar", "não gostei da risada") continua `controle`, com o botão. "Desfaz tudo"
com mais de 3 pedidos vem como `confirmar` **sem** `ops`: ao receber `aplicar`, o núcleo executa o botão `desfazer` que veio junto, com `n` (um pedido) ou `quantos` (os últimos N que já valiam quando o app perguntou),
numa gravação só, com um `uid`, e fecha o cartão. Num `confirmar`, a tela **não mostra** o botão `desfazer`: só vale "Aplicar".

**Cartão antigo (1.1).** Ao receber `aplicar`, `todas` ou uma opção, as `ops` são conferidas de novo com o projeto de agora: o que não cabe mais vai para `recusadas` e é dito na resposta ("2 mudanças não couberam: esse
item não existe mais"); se nada couber, `nao_da` com o motivo. Todo "Pronto" mostra o que entrou, em que momento e o Desfazer.

Duas regras valem para tudo: **"isso", "essa parte"** = item escolhido, senão a frase da agulha, senão 3 s a partir dela;
**"mais", "maior", "outra cor"** = último item mexido.

### 7.1 Como o app decide sem IA (1.0)

Ordem em `POST /chat` (1.1): envio repetido → a frase responde a última pergunta aberta? (`interprete.responder_pendencia`, só se nenhum pedido entrou depois dela: "sim", "a segunda" valem como o botão)
→ se essa pergunta é `completar`, ou `nao_achei` com `guardado`, a frase completa o pedido? (`interprete.completar`; se junto não fizer sentido, ou der no mesmo que sozinha, segue) → `interpretar` (que já devolve conferido).

| Certeza | Resposta |
|---|---|
| ação, coisa e momento claros; a fala aparece **uma** vez | `aplicado` |
| o app ainda está ouvindo; ou vale em mais de 12 lugares; ou soma mais de 20 s de corte; ou apaga mais de 3 itens | `confirmar` |
| a fala aparece várias vezes, sem "toda vez" | `escolher`, até 40 opções |
| falta um pedaço | `completar` |
| negação, dúvida, pergunta ("não corta nada") | `info`: nunca muda o vídeo |

**`todas`:** com `todas:true`, `ops` traz as operações de **todas** as vezes e a opção `todas` aplica `ops` (sem `ops`, a soma das opções). Se há mais vezes que opções, a `pergunta` diz quantas são: uma palavra
dita 70 vezes mostra 40 opções, e "Em todas" põe 70.

**O que se diz da proteção segue o canal (1.1).** Com `ctx["protecoes"]["placa"]` falso, "a placa já sai borrada sozinha" é mentira: a resposta é "Neste canal o app não borra placa. Dá para ligar em Privacidade, nas
Configurações do canal, ou marcar esta placa.", com o botão `borrar`. O mesmo vale para o bipe. No canal comum as duas vêm desligadas (`canais.OPCOES_PADRAO`). Frase que diz que uma placa **aparece** traz sempre o botão `borrar`.

### 7.2 Botões (1.0)

`botoes` pode vir em **qualquer** tipo. Esta é a lista fechada (`pages/destaq/chat/acoes.tsx`); id fora dela é erro no teste do chat, porque a tela o esconde.

| `id` | O que a tela faz |
|---|---|
| `exemplo:<frase>` | põe a frase no campo, sem mandar (o intérprete manda `exemplo` com a frase no `rotulo`; `conversa.para_tela` converte) |
| `aplicar`, `nao`, `aqui` | `/chat/{p}` (`aqui` vira `aqui:<vídeo>:<segundo>` da agulha) |
| `desfazer`, `refazer` | a rota; com `n`, aquele pedido; com `quantos`, tantas vezes; com `agora`, o núcleo já fez e a tela não mostra o botão |
| `limpar_pedidos`, `apagar_projeto` | pergunta e desfaz um por um; pergunta e `DELETE` |
| `gerar`, `ver`, `sugerir`, `publicar`, `ia` | abre Gerar; `/janela`; `/sugerir`; Publicar; cartão do custo (§13) |
| `nao_e_placa` | toque na prévia → `placa.ignorar` com `ponto_no_quadro` |
| `nao_e_dado` | pergunta e manda `dado.ignorar` da palavra da agulha (só pela mão; §6) |
| `palavra`, `riscar`, `pausas` | aba Fala |
| `texto`, `zoom`, `duplicar` | põe na agulha e abre Ajustar; `duplicar` copia o item escolhido |
| `voz_alta` | `volume.definir` +6 dB onde a pessoa não mexeu |
| `musica`, `enviar`, `adicionar_video` | Colocar › Música; Do meu PC; mais vídeos |
| `borrar` | arrasta uma caixa na prévia → `desfoque.inserir` com `segue:true` (§8.6) |
| `exemplos` | mostra as frases de exemplo do chat vazio |
| `responder` (1.1) | "Responder de novo": reabre a mesma pergunta, com o `guardado` do pedido original. Vem num `info` "Deixei como estava.", quando a pessoa recusou ou fugiu da pergunta |
| `mirar` (1.1) | a pessoa toca no ponto da imagem → `efeito.mudar` com `x_pct` e `y_pct` no zoom que acabou de entrar |
| `mover_imagem` (1.1) | abre "Mover a imagem" no pedaço da agulha (§8.5) |
| `narracao` (1.1) | Colocar › Som, na parte da narração |
| `ouvir_de_novo` (1.1) | `/preparar` com o vídeo em que a fala deu erro |

**[Deixa pra lá] em toda pergunta aberta (1.1)**, sempre à vista no cartão, manda `nao` sem passar pelo intérprete. Com pergunta aberta, o texto só faz duas coisas: responde essa pergunta com clareza, ou é um pedido novo
inteiro. Recusa ("deixa", "não precisa", "já tem") nunca aplica, escreve, corta nem apaga.
**Só a primeira fala depois da pergunta pode respondê-la (1.1).** Se ela disser outra coisa, a pergunta ganha `so_botao:true` e daí em diante só vale pelos botões do cartão: um "ok" mais tarde não confirma nada. Recusa falada fecha a
pergunta na hora, com "Deixei como estava." e [Responder de novo] (manda a frase original outra vez). Texto para a tela dito em resposta a "O que eu escrevo?" passa por "Vai aparecer: “…”. Escrevo?", a não ser entre aspas, em maiúsculas ou digitado no próprio cartão.

Cartão que pergunta "onde?" mostra sempre três saídas: [Usar onde o vídeo está parado] (`aqui`), escrever o momento no próprio cartão, e [Deixa pra lá] (`nao`). "Digite o momento" é o campo que o `completar` já tem.

**Três proteções na tela (1.1, depois da prova curta do chat).** Donos: chat e T2.

- **Depois de um "Pronto", e também ao abrir um cartão que pergunta (`confirmar` traz `ir_para`), o vídeo vai para lá** se estiver parado; se estiver tocando, não anda, e o cartão traz o momento para tocar. Assim "aqui", "ali também" e "nessa parte" falam do lugar em que a pessoa acabou de mexer.
- **Antes de gerar, "O que vai no vídeo":** os textos que vão aparecer (com o momento), legenda ligada ou não, músicas, quantos pedaços saíram e o que ficou sem resposta. Sai do `projeto`, sem rota nova. Tocar numa linha leva ao lugar.
- **"Não entendi" nunca é beco sem saída:** `nao_sei` e `nao_achei` trazem até 3 caminhos prontos, os mais perto do que foi dito (opções com `ops`, ou o botão do painel certo), mais [Escrever de outro jeito] e, com a IA paga ligada, [Perguntar à IA] com o preço.

### 7.3 "Sempre" (1.0; reescrita na 1.1)

Decisão da dona: "sempre" vale em **todo projeto novo** do canal, e o app pergunta **uma vez** por regra se vale também nos cortes automáticos.

- **Guardar (N‑C, `destaq/sempre.py`).** Resposta `aplicado` com `regra` → `config["destaq_regras"][<id do canal>][chave] = {"valor","frase","projeto","n","nos_cortes":null|true|false,"antes","cortes"?:{"antes","depois"}}`, dentro de
  `config.trava(CONFIG_FILE)`. `antes` é a regra que valia; desfazer aquele pedido a devolve (`sempre.desfez`). Se `nos_cortes` já tem resposta, a regra volta com `pergunta_cortes:false`.
- **Aplicar (N‑A).** `projeto.criar` lê o mesmo lugar e o projeto **nasce** com as regras: `rev` 0, sem pedido na lista e sem Desfazer (tirar é apagar a regra).
- **[Sim]** manda `regra.definir` com `nos_cortes:true`; muda a regra que já existe e **não** cria outra linha em "O que eu pedi" (`sempre.responder`). A gravação segue a **mesma** regra de
  `servidor.salvar_aparencia`: **canal padrão grava em `cfg["aparencia"]`** (hoje `sempre._por_nos_cortes` grava sempre em `aparencia_canais`, e o canal padrão deixa de seguir a tela Estilo); canal com estilo próprio, em
  `aparencia_canais[canal]`; canal **sem** estilo próprio ganha ali uma cópia do estilo geral com a mudança por cima (só a chave faria ele perder o resto, `config.aparencia_salva`). `cortes` guarda o `antes` e o `depois` de cada campo.
  `legenda.hora` e `legenda.numeros` viram `hora_algarismo` do canal.
- **Voltar atrás nos cortes.** [Tirar dos cortes] na lista de regras, desfazer o pedido e [De todos os novos] devolvem os campos de `cortes` que ninguém mudou depois na tela Estilo; se o estilo próprio nasceu
  ali e ficou igual ao geral, ele sai de `aparencia_canais`, e o canal volta a seguir o geral.
- **A tela Estilo não pode apagar a cor.** `PUT /api/aparencia` só leva o que ela conhece: `legenda.cor_dinheiro` e `legenda.prefixo_dinheiro` já gravados ficam (N‑D, `servidor.salvar_aparencia`).
- **Canal apagado ou exportado:** `destaq_regras` entra na lista de `canais_api.py` (hoje `hotwords, temas, jeito_de_falar, aparencia_canais`), de `canais.py` e do `pacote_canal.py`.
- Não se pergunta para `ligada`, `caixa_alta` e `fundo`: os cortes não sabem fazer.
- **Textos:** "Guardei: vale em todo vídeo novo do Destaq Cut. Quer que valha também nos cortes automáticos? Muda a legenda de todos os próximos cortes deste canal." [Sim] [Só no Destaq Cut]. Na lista, a regra com
  `sempre` mostra "em todo vídeo novo" e, se for o caso, "e nos cortes automáticos" [Tirar dos cortes]. Tirar a regra pergunta [Só deste vídeo] (`regra.apagar`) ou [De todos os novos] (`DELETE /api/destaq/regras/{chave}?canal=`).

### 7.4 Frases de teste (1.0; portão mais duro na 1.1)

`tests/dados/destaq/frases.json`: `[{"id","grupo","contexto","frase","muda"?,"tipo":[…],"ops"?:[{"op","campos","perto":{"video","inicio","folga"}}],"mais_ops"?,
"nunca"?:[…],"botoes"?,"min_opcoes"?,"partes"?,"regra"?,"porque"}]`; `contextos.json` traz os vídeos, a fala e a agulha de cada cena.
`python3 tests/unit/destaq_medidor.py medir`.

**Portão:** num lote novo de 100 frases, escrito por quem **não** viu o intérprete (quem escreve é o crítico de uso que o coordenador chamar), **90 % de acerto e zero `aplicado` errado**. "Errado" conta alvo trocado, efeito contrário,
texto literal que não era para escrever, número de vezes errado e corte que ninguém pediu. Cartão `confirmar` com a proposta certa é acerto. O medidor conta o `aplicado` errado à parte. As frases que
falharem entram no conjunto, e também as 149 do crítico de uso de 22/12: nelas, 12 de 46 `aplicado` estavam erradas. Com o segundo leitor (`5e58c5f`), das que refiz três continuam: "tira o som do vídeo e deixa só a música" **apaga a
música**; "bota a foto do meu carro aqui" põe um emoji; "coloca o valor de cada corrida na tela" escreve "o valor" duas vezes.

### 7.5 "Não faço" só quando não faz (1.1)

Hoje o chat nega coisas que o app faz: "contador" (o acervo tem `contador_rs`), "narrar" (§8.1) e "rampa" (`rampa:true` na velocidade), nas expressões de `_NAO_FAZ` do `interprete.py`. Regra: antes de um `nao_da`, a frase passa por
`OPS`, `EFEITOS` e `acervo.buscar`; se algo dali atende, a resposta é essa. "Contador até 420" põe a animação com o valor; "quero narrar" traz o botão `narracao`; "acelera em rampa" liga `rampa`. Um teste percorre `_NAO_FAZ` e
falha se a frase de exemplo de um item tiver operação, efeito ou animação que a faça.

"Usa o mesmo estilo do último vídeo", num projeto aberto: `nao_da` com "Isso se escolhe ao criar: Novo projeto › Começar igual ao último."

## 8. O que o motor ganha

Campos novos no item da Edição completa (`plano.edicao`). **Sem eles, corte automático, edição de hoje, narração e versão
curta saem idênticos** (teste de igualdade obrigatório, §8.2).

O item inteiro que `projeto.item` devolve hoje para um projeto pequeno, e que `projeto.corte` completa com `base` e `ocultar` (1.1):

```json
{"id":"E1","edicao":true,"manter_tudo":true,"_plano_versao":2,"destaq_rev":41,"aprovado":true,"formato":"vertical","modo":"auto",
 "enquadramento":{"V1":{"modo":"auto","partes":[]}},
 "trechos":[{"id":"t1","video":"V1","inicio":0,"fim":149.9}],"edicoes":[],"riscos":[],
 "pausas_regra":{"jeito":"acelerar","velocidade":3.0,"minimo_s":0.7,"excecoes":[]},"volumes":[],"musicas":[],"legenda_trocas":[],"legenda_esconder":[],
 "desfoques":[{"id":"d1","video":"V1","inicio":2,"fim":8,"x":0.1,"y":0.1,"w":0.2,"h":0.1,"motivo":"tela_app","trilha":[]}],
 "placas_ignoradas":[{"id":"p1","video":"V1","inicio":2,"fim":8,"x":0.1,"y":0.1,"w":0.2,"h":0.1,"t":4.0}],
 "ocultar":[{"video":"V1","inicio":10.0,"fim":11.3,"motivo":"telefone","acao":"bipar","texto":"98765 4321"}],
 "base":{"V1":{"enquadramento":{},"placas":[],"outras_vozes":[],"partes":[{"de":0,"ate":60,"arquivo":"<caminho>"}],"som":"<caminho>"}},
 "aparencia":{"legenda":{"pos_y_pct":70.0,"cor_dinheiro":"#3EE58A","prefixo_dinheiro":true}},
 "legendas":true,"tirar_pausas":false,"capitulos_ajustes":{"ligado":false},"titulo_gancho":"","alerta_longo":false,"qualidade":"1080p","_janela":null}
```

- `motivo` do desfoque vira o do motor: `tela`→`tela_app`, `documento`→`outro`. `placas_ignoradas`: a mesma área uma vez a cada 4 s (o motor confere um instante `t`, com 2 s de folga).
- `ocultar`: os dados pessoais falados, **menos** as faixas que `dados_ignorados` cobre; os palavrões entram em `projeto.corte`. `enquadramento` leva `partes` (hoje só o `modo`).

**A mesma regra tem três nomes, e a tradução é esta (1.1).** Dono: N‑A, em `REGRA_NA_LEGENDA`; um teste por linha.

| Regra do projeto (§6) | Campo em `aparencia.legenda` | | Regra do projeto (§6) | Campo em `aparencia.legenda` |
|---|---|---|---|---|
| `legenda.ligada` | `ligada` | | `legenda.fundo` | `fundo` |
| `legenda.tamanho` | `tamanho_pct` | | `legenda.palavras_por_vez` | `max_palavras` |
| `legenda.altura` | `pos_y_pct` | | `legenda.dinheiro.cor` | `cor_dinheiro` |
| `legenda.cor`, `legenda.cor_destaque` | os mesmos | | `legenda.dinheiro.prefixo` | `prefixo_dinheiro` |
| `legenda.estilo`, `legenda.caixa_alta` | os mesmos | | `legenda.hora`, `legenda.numeros` | os mesmos |

- `manter_tudo`: o motor não corta, não junta e não enfeita nada sozinho (lista em `mapas/motor.md` (a)).
- `edicoes[]` recebe os `itens` do projeto como estão (mesmos campos). Tipos novos: `texto`, `midia`, `raiva`, `continua`.
  - `texto`: `texto, estilo: contorno|dinheiro|tarja, pos, tamanho (40 a 250), cor, animacao: pop|aparecer|nenhuma`.
  - `midia`: `origem: meme|som|pronto|animacao|emoji|arquivo, ref, midia: video|imagem|som, comeco, pos, volume_db, mudo, borda, params`.
  - `velocidade`: `velocidade` 0,25 a 16 (acima de 4, sem som), `rampa: true` entra e sai suave.
  - `zoom`: `intensidade: suave|leve|media|forte`, `fica: true` segura até o `fim` (sem o limite de 4 s), `x_pct` e `y_pct` (1.1, §8.5).
  - `congelar`: `acrescenta: true` põe tempo a mais (hoje só para a imagem).
  - `raiva` (vermelho, tremor e som) e `continua` ("To be continued": congela, texto e som) são um item só.
  - Limite próprio por tipo; passou dele, **avisa** (nunca corta calado). Item guarda `trecho` quando o pedaço foi copiado.
- `riscos[]`: some do som, da imagem e da legenda; emenda no ponto mais quieto, com 2 ms de rampa (`mapas/prova_janela.md` §6).
- `aparencia`: mesclada sobre a aparência pronta do canal. Em 16:9 a legenda também obedece cor, tamanho, altura e verde.
- `base`: enquadramento e trilhas de placa **gravados por vídeo**; a base leve, a janela e o vídeo final usam os mesmos.
  Com `"partes":[{"de","ate","arquivo"}]` e `"som"` (caminho do `.m4a`) a janela lê a base, e não o original.
- **A proteção é a do canal, igual em todo lugar** (0.6): `cfg["desfocar_placas"]` e `cfg["bipe_palavrao"]` valem na base, na janela e no vídeo
  final. Ligada, aparece já no primeiro quadro; desligada, a base não procura nem borra placa (a prévia mostra o que o vídeo vai ter). Mudou
  a chave do canal, a base daquele projeto é refeita. O botão "Placa e bipe" da tela diz o que está ligado; nenhum pedido do chat desliga.
  Dado pessoal falado não tem chave: some sempre (§8.4).

```python
# cortes_app/destaq/legenda_projeto.py (motor)
def ass_do_projeto(corte, falas, infos, cfg, destino, fps=30, animacoes=False) -> dict     # {"ass","eventos","segundos"}; sem ler vídeo, < 1 s
# cortes_app/destaq/base.py (motor)            tudo em pedaços e cancelável; quem agenda é o preparo.py (núcleo)
def dividir(dur) -> list                       # [(de, ate)] de ~60 s; o último engole menos de 10 s
def enquadrar(caminho, video, de, ate, formato, modo, cfg, cancelar=None) -> dict       # versao, video, tam, dur, w, h, formato, modo, cobre, amostras, trocas, decisoes, planos, rostos
def achar_placas(caminho, video, de, ate, cfg, cancelar=None) -> list                   # em %; a 1ª entrada é {"tipo":"cobertura",…}: diz até onde se procurou; não apagar nem mostrar
def juntar_enquadramento(partes) -> dict       def juntar_placas(partes) -> list
def fazer_pedaco(caminho, video, de, ate, corte, cfg, destino, cancelar=None, janela=False) -> dict   # imagem 540p, sem som; traz "assinatura"
def fazer_som(caminho, video, corte, cfg, destino, cancelar=None, falas=None) -> dict   # .m4a do vídeo inteiro, voz limpa, bipe; "falta_fala": true = refazer quando a fala chegar
def assinatura(video, de, ate, corte, cfg) -> str          def assinatura_som(video, corte, cfg) -> str
def pedaco_valido(caminho, video, de, ate, corte, cfg, arquivo, antes=None) -> bool     # o arquivo ainda é o que fazer_pedaco faria? `antes` (1.1): §8.3
def som_valido(caminho, video, corte, cfg, arquivo, falas=None) -> bool                 # idem, para o .m4a
def quase_igual(video, de, ate, antes, agora, cfg) -> bool                              # (1.1) §8.3; antes, agora = duas base[V]
def tira_de_miniaturas(caminho, destino, passo_s=2.0, altura=54, cancelar=None) -> dict # {"passo_s","w","h","n","colunas"}
def placa_no_ponto(base_do_video, video, s, x, y, info, formato, copia=0) -> dict | None      # x, y do quadro do projeto; volta em fração da filmagem
def area_na_origem(base_do_video, s, area, info, formato) -> dict | None                # {"x","y","w","h"}; None = fora da imagem, ou enquadramento por olhar
def quadros_do_desfoque(base_do_video, desfoque, info, formato) -> list                 # (1.1) [[s,x,y,w,h]] em fração do quadro do projeto
def seguir_area(caminho, video, s, area, de, ate, cfg, cancelar=None) -> dict           # (1.1) {"trilha":[[s,x,y,w,h]],"inicio","fim","perdeu":bool,"perdeu_em":[s],"saiu_em":[s],"paradas":[{"s","motivo"}]}
class Cancelado(RuntimeError)
# cortes_app/destaq/janela.py (motor)
def renderizar_janela(corte, videos, falas, cfg, t0, t1, ass, destino, cancelar=None) -> Path  # videos = {"V1": caminho}; t0/t1 no FINAL; lê a base quando existe
```

`info` = a entrada de `projeto.infos` (`{"dur","fps","w","h","tem_audio"}`). A área na divisa do layout duplo fica na metade em que está o centro dela.

### 8.1 Narração gravada (0.5)

A pessoa pode trazer a gravação dela (`papel:"narracao"`, com `linha`, `comeco` e `dur`): é a fala do vídeo tanto quanto a da câmera.

- **Fala:** o núcleo ouve a gravação. Em `falas` (e em `/fala`) ela entra com o `id` do item: `{"i7":{"estado","ate_s","palavras",…}}`, palavras no
  tempo da própria gravação. **A gravação toca sempre em velocidade normal**, mesmo com a cena acelerada: a palavra `t` cai no vídeo
  **final** em `para_final(linha) + t - comeco` (sem velocidade nem replay, é o mesmo que `linha + t - comeco` no montado).
- **Proteção (vale em todos os caminhos):** `bipe_narracao.faixas(palavras, cfg)` e `bipar(...)`. **(1.1)** `faixas` traz **sempre** os dados pessoais (`privacidade.trechos_sensiveis`) e, com o bipe do
  canal ligado, os palavrões; na legenda dela, `•••` (o motor já faz as duas coisas). O `ref` do projeto não muda; o núcleo troca pela cópia protegida ao montar o `corte` e ao servir o arquivo. Vídeo final e janela **esperam** a gravação ser ouvida, com o bipe do canal
  ligado ou não; não conseguiu ouvir = 409 "Não consegui ouvir a sua narração, e ela pode ter um dado pessoal. Tente de novo ou tire a narração.", nunca sai sem proteção.
- **Vídeo que a pessoa trouxe e pôs por cima (1.1).** Item `midia:"video"` com `origem:"arquivo"` passa pelo **mesmo** caminho da narração: N‑B ouve o som dele junto com a fala; se há o que cobrir, faz uma cópia em
  `arquivos/protegidas/` com a imagem intacta (`-c:v copy`) e o som com bipe; N‑A troca o `ref` pela cópia ao montar o `corte` e ao servir o arquivo, e põe **`som_protegido:true`** no item. Com a marca, o motor usa o som; sem
  ela, a imagem entra **sem som** e com aviso, e nunca some. **A placa é sempre do motor**, com ou sem a marca. Vídeo final e janela esperam ele ser ouvido; não conseguiu ouvir = entra sem som, com o aviso (não é 409). Meme e
  som do acervo não passam por aqui. A palavra dita nele não vira legenda.
- **Legenda:** onde a narração fala, a legenda é a dela, com as mesmas regras (dinheiro, hora, número, troca, esconder). Num buraco de mais de
  1 s entre as frases dela, volta a legenda da cena. Sem narração, nada muda.
- **Som:** a narração entra na mistura **depois** do passo que muda a velocidade do vídeo montado; se passasse por ele, sairia esticada e
  diferente da prévia (0.6).
- **Chat:** "quando eu falar X" procura também na narração; o item vai para a cena que está passando naquele instante.
- Fora da 1ª versão: riscar palavra da narração e casar cena com narração.
- **Ordem:** a proteção é obrigatória na 1ª versão. Legenda e chat da narração são a última onda e não seguram a entrega.

### 8.2 O que mudou em cada arquivo do app (1.0)

| Arquivo | Muda só com `manter_tudo` (ou com o campo novo) |
|---|---|
| `renderizar.py` | `renderizar_corte` desliga o automático (`MANTER_CORTE`, `MANTER_CFG`, `MANTER_APARENCIA`); `_trechos_manter`, `_planos_manter` e `_fechar_pedacos` seguem o `tempo.py`; emenda de 2 ms; recorte gravado (`base.planos_gravados`); legenda por `legenda_projeto.escrever`; memes por `midia_imagem.aplicar`; sons por `midia_item.por_som` ou `som_depois` |
| `editor_render.py` | `_edicoes_do_render` (sem o teto de 40), `_janela` por `trecho`, `areas_borrar` com as placas gravadas, `pecas_do_projeto` e `_montar_em_blocos` (10 passadas por vez: a memória não cresce com o vídeo) |
| `legendas.py`, `numeros.py` | `gerar_ass(textos=, esconder=, esticar=)`; hora, número, dinheiro, maiúscula e fundo por regra |
| `pausas.py` | `gravar_emendas`, `ponto_quieto` |
| `pipeline.py` (núcleo) | `renderizar` num projeto usa `_abrir_projeto` (espera a fala, recompila, só vídeos em uso); sem série nem capítulo; `cfg_do_lote` põe `_projeto`; `serie_do_lote` e `analisar` saem cedo |

**Lote antigo igual:** os retratos `igualdade.json.gz` (o que o motor decidia no commit `82f0b42`) e `encaixe.json.gz` (lotes, filas e rotas) são conferidos em toda
junção; retrato novo, só com o motivo no commit. **Falta a narração (1.1):** os 11 casos de hoje são 3 de corte, 1 de versão curta e 7 de edição, e `narracao.py` usa `legendas.py` (498 linhas mexidas desde
`82f0b42`) com render próprio. Entram 4 casos tirados **do `82f0b42`**: narração com e sem `hora_algarismo`, com legenda da fala da câmera, com versão curta e no modo seguro. Dono: M2. Sem eles, o motor não entra na
versão publicada.

**A cor da legenda (1.1).** Sem a linha `YCbCr Matrix: TV.709` no cabeçalho do `.ass`, o FFmpeg 8.1 do app escreve o verde `#3EE58A` como `#2FCE88`. O cabeçalho é de `legendas.gerar_ass`, que todo vídeo do app usa, e a narração de hoje tem outro
(`narracao.ass_narracao`). A linha entra **só em projeto**, e o `original_size` também (em 540p, 720p e 1440p o desfoque e a sombra da letra saíam na escala errada): o motor já faz assim. Para os cortes de hoje, a dona decide vendo antes e depois (§16);
se ela quiser, mudam os dois cabeçalhos juntos, com retrato novo.

### 8.3 Preparo e motor: quem junta e quem decide é o motor (1.0; reescrita na 1.1)

O preparo **guarda** o que cada função devolve e **agenda**; quem junta, assina e decide é o `base.py`.

| Regra | Teste |
|---|---|
| Pedaços por `base.dividir(dur)`; cada resposta de `enquadrar` e de `achar_placas` é guardada **crua**, um arquivo por pedaço | 127 s dão 2 pedaços |
| Juntar é uma vez por mudança, **no processo do preparo**, com `juntar_enquadramento` e `juntar_placas` de todos os pedaços já olhados, no fim de cada pedaço, e o resultado vai para `destaq/junto/` com a assinatura deles. No servidor, `bases()` **só lê**: é chamada a cada `/legenda.ass`, e hoje junta ali mesmo se o arquivo está velho | `bases()` em menos de 50 ms num projeto de 1 h |
| **M1 tira o custo quadrático** de `_para_a_legenda`: `centros` refaz a lista inteira a cada amostra. Medido, em segundos de processador: 0,8 com 5 min, 1,9 com 10, 7,7 com 20 | 1 h de rostos junta em menos de 2 s |
| `corte["enquadramento"]` = o do projeto, com o `modo` e as `partes` de cada vídeo | "rosto" só no V1, com dois vídeos, não vira `auto` |
| Em `base[V].partes` só entra pedaço **em dia**: `assinatura` igual à de agora, ou `quase_igual`. Em `base[V].som`, só o som com `assinatura_som` igual e `falta_fala` falso. O que está vencido continua servindo à prévia da tela, mas nunca ao motor. A janela confere de novo por conta própria (`pedaco_valido`, `som_valido`) e refaz o que não vale | trocar o enquadramento, ligar o bipe e pedir "Ver este momento" antes de o preparo acabar: sai certo |
| Pedaço aceito por `quase_igual` vai com `"antes":{"enquadramento","placas"}`, a base com que ele foi feito: `pedaco_valido` confere o arquivo contra ela **e** chama `quase_igual`. Sem isso a janela recusaria quase todos os pedaços e leria a cópia de novo | rosto parado: a janela não refaz pedaço nenhum |
| **A chave do canal manda no motor** (feito em `ebba07a`): com `cfg["desfocar_placas"]` desligado, a base não procura nem borra, e a `assinatura` muda quando a chave muda | a chave nos dois estados, e a troca de um para o outro |
| **Nada toca sem a fala:** `falas` sem a chave do vídeo é erro, com o bipe do canal ligado ou não, porque o dado pessoal some sempre (§8.4; no motor, feito em `ebba07a`). Som protegido, janela, narração e vídeo final esperam a fala do pedaço; o bipe do canal só decide se o palavrão entra nas faixas. Falta a narração, no preparo: com o bipe desligado, a que não pôde ser ouvida ainda sai crua | bipe desligado e telefone falado: bipe no som da prévia, na janela, na narração e no vídeo |
| O som usa `projeto.item(proj, dados, projeto.falas(lote))`, com `corte["falas"]` em lista | idem |

**Ordem (1.1).** Começa pelo pedaço **em que a pessoa está**, segue dali para a frente, volta para o que ficou atrás e deixa por último o que não está na linha do tempo. A tela diz onde está em `/estado?em=V1:83.2`; N‑C
repassa a `preparo.olhando`. Projeto que acabou de abrir: o começo da linha do tempo.

**Duas voltas.** 1ª, por pedaço: `enquadrar`, `achar_placas` (se o canal pede) e `fazer_pedaco(…, dict(corte, desfoques=[], base={V: só este pedaço}), …, janela=True)`: não analisa o resto. Com `desfoques=[]` o arquivo **serve** de base
(M1 corrige a explicação da função, que diz o contrário). 2ª, com tudo o que está na linha do tempo já olhado, junta e refaz só o pedaço em que `assinatura` mudou **e** `quase_igual` diz não.

- **`quase_igual`** = mesmo formato, modo, placas, layout e altura do recorte, e centro do recorte a no máximo 1 % da largura da filmagem em 95 % do pedaço. Medido com rostos sintéticos, 15 vídeos
  de 5 min: sem a folga, um rosto parado já mudava 3 de 5 pedaços; com ela, 9 de 75 são refeitos. **Conferir em filmagem real antes de fechar o 1 %.**
- A 2ª volta é barata: lê a cópia de 720p que a 1ª fez (perto de 22 s de processador por minuto, contra centenas na primeira vez; `mapas/prova_player.md` §5). Roda por último, e a tela só troca o pedaço que não está tocando.
- O vídeo final usa sempre a decisão do vídeo inteiro.

**Quanto demora (1.1).** Num PC de 4 núcleos sem placa de vídeo, a primeira vez de uma filmagem 4K leva **no mínimo 1 min e meio por minuto de vídeo** (medido numa máquina ocupada; num PC livre não foi medido): 18 min de GoPro dão uns 27 min. O caro é ler o 4K para fazer
a cópia de 720p, da qual saem rosto, placa e imagem; por isso "enquadrar primeiro" não adianta quase nada. Trocar em pé/deitado ou o enquadramento lê a cópia e custa bem menos. `preparo[V].falta_s` (segundos, null até o
primeiro pedaço ficar pronto) alimenta o texto da tela (§14).

**Disco (1.1).** Por hora de vídeo: prévia 0,45 a 0,65 GB, som 0,06, cópias de 720p 0,8 a 1 GB (medido em cópias de GoPro). As cópias somem ao gerar ou depois de 48 h sem uso (`copia_leve.IDADE_MAX_H`); pedaço refeito, 10 min depois; o resto, só quando a
pessoa pede em "Liberar espaço" (projeto parado há mais de 1 h) ou 30 dias depois de apagar. Com menos de 2 GB livres o preparo para e avisa.

**Se a placa de vídeo falhar (1.1):** a base e a janela repetem no processador, sozinhas (`_Tarefa.sem_gpu`). Projeto cuja última geração foi no modo seguro (`lote.modo_seguro`) já começa no processador.

### 8.4 Dado pessoal (1.0)

Telefone, endereço, CEP, CPF e placa falados saem com bipe e `•••` na legenda, **sempre**, com o bipe de palavrão ligado ou não. Por isso nenhum som protegido fica pronto antes de a fala daquele pedaço ser ouvida (§8.3). O motor, `protecoes` com `{"id":"dados","ligada":true}` e `dados_ignorados`
já estão feitos; falta a narração que não pôde ser ouvida (§8.1). `/fala` traz `protegidas:[{"inicio","fim","motivo"}]` (`motivo`: os de `privacidade.PADROES`, `endereço | telefone | cpf | cep | placa | nome`, mais `palavrao`), para o painel marcar a palavra.

### 8.5 A imagem à mão: mover, aumentar e mirar (1.1)

O gesto mais básico do CapCut, e a saída quando o recorte automático erra numa filmagem deitada.

- **Mover a imagem:** `enquadramento.definir {"video","modo":"livre","x_pct","y_pct","escala","inicio"?,"fim"?}`. `x_pct` e `y_pct` são o centro do recorte na **filmagem**; `escala` 1 = o maior recorte que cabe no formato, até 4. Com `inicio` e `fim` (na origem), vale só ali e
  fica em `enquadramento[V].partes`; os outros modos também aceitam o intervalo. É por tempo de origem, e não por `trecho`: a prévia é feita por vídeo, e as cópias de um pedaço mostram a mesma imagem.
- **Como fica guardado:** `partes` é uma lista de `{"id","video","inicio","fim","modo","x_pct"?,"y_pct"?,"escala"?}` sem sobreposição (a nova apara as de antes). `livre` sem `inicio` e `fim` vira
  **uma parte do vídeo inteiro**: o motor só precisa olhar `partes`. Um dos outros modos sem intervalo vale para o vídeo todo e apaga as partes. `modo` pode faltar (= `auto`) quando só há partes.
- **Motor (M1):** a parte escolhida à mão entra **por cima** das decisões gravadas, sem olhar o vídeo de novo; entra na `assinatura`, no vídeo final e na legenda (os rostos continuam sendo desviados).
- **Tela (T2):** com o pedaço escolhido, botão "Mover a imagem": mostra o quadro da **filmagem** parado, com o recorte por cima; arrasta e pinça (roda do mouse); [Pronto] [Voltar ao automático]. Até o pedaço da prévia ficar pronto, a tela toca o original com o mesmo recorte.
- **Zoom mirado:** `x_pct` e `y_pct` no zoom, em % do quadro do projeto. Sem eles, 50 e 40, como hoje (`efeitos_projeto._aproximar`). Dois zooms ao mesmo tempo com miras diferentes: vale a do que começou depois. Na tela, `transform-origin`, e tocar no ponto com o zoom escolhido.

### 8.6 Borrar à mão um alvo que anda (1.1)

Placa que o app não achou e rosto de passageiro andam: caixa parada deixa o alvo sair de baixo. É a regra mais séria do canal, então isto entra **antes de publicar**, e não na última onda.

- **Marcar (T2, `MarcarArea`):** arrasta a caixa na prévia parada. Se ali toca a **base**, manda `area_no_quadro`, e N‑C converte com `area_na_origem`; se toca o **original** (prévia por fazer), a tela já sabe a conta e manda `x, y, w, h` da filmagem. Assim o enquadramento
  daquele momento nunca falta. `s` = onde marcou; `segue:true` de fábrica para placa e rosto. `area_na_origem` devolveu None = recusada, "Marque dentro da imagem do vídeo.".
- **Seguir (N‑B agenda, M1 faz):** o item entra na hora com `estado:"seguindo"` e a caixa parada; sem `inicio` e `fim`, ele nasce de `s` a `s` + 3 s; `base.seguir_area` anda para trás e para a frente até perder o alvo, a câmera trocar ou 30 s de cada lado, e N‑B grava `trilha`, `inicio`, `fim` e `estado` por `projeto.mudar`. Passa na frente dos
  pedaços da prévia. O motor já segue placa **achada por ele** pela aparência (`placas.seguir_trilhas`); seguir uma caixa marcada à mão, e um rosto, **não foi provado**: M1 prova primeiro, em vídeo sintético e filmagem local. Se rosto não der, a caixa fica parada e a tela diz.
- **Perdeu o alvo:** `estado:"perdeu"`; a tela leva a agulha ao ponto e pede "Perdi o alvo aqui. Marque de novo." A marca nova continua a proteção dali.
- **Coberto ou avisado (1.1).** `desfoques[].paradas` = `[{"s","motivo"}]`: todo lugar em que o borrão acaba e o vídeo pedido continua (`perdeu`, `saiu`, `troca` de câmera, `limite` dos 30 s). N‑B grava, `projeto.publico`
  manda, a tela marca na linha do tempo e em "O que vai no vídeo", e `GET P/gerar` põe em `avisos`. Textos: `perdeu`, `limite` e `troca`: "Perdi o alvo aqui. Marque de novo."; `saiu`: "Saiu da imagem aqui. Se voltar, marque de novo."
  **[Marcar de novo]** em `troca`, `limite`, `saiu`, ou quando há mais de uma parada, cria um borrão **novo** dali e deixa o antigo (mudar o `s` do antigo poderia descobrir o que já estava coberto); só `perdeu` com uma parada usa
  `desfoque.mudar`. [Está certo] some com o aviso só naquele navegador: a parada continua em `avisos` de `GET P/gerar`.
  Quem sai é procurado por uns 3 s; voltou, continua coberto. N‑B pede com `de=0` e `ate`=duração, e apara no `inicio` e no `fim` que a pessoa escolheu.
- **Vídeo final e janela** esperam as trilhas (`preparo.seguidos(lote, esperar=True)`), como esperam a narração. `editor_render.areas_borrar` usa `trilha` quando há.
- **Tela:** desenha `desfoques[].quadros`, que vêm prontos do servidor com o recorte do momento: a caixa da prévia é a do vídeo pronto.
- **Não entra na base**, de propósito: mexer no borrão não refaz a prévia.

### 8.7 Modo seguro num projeto (1.1)

Quando a geração trava, o app manda "Use Gerar no modo seguro", e a tela do Destaq Cut só tinha "Tentar de novo", que trava de novo. `POST /gerar` aceita `"seguro":true` (`renderizar <lote> E1 +seguro`). Em projeto, o modo seguro só tira a **placa de vídeo** e diminui os blocos: memes, imagens e textos que a
pessoa pôs **ficam**, porque foi ela quem pediu (as camadas que o modo seguro corta nos cortes já não existem com `manter_tudo`). Se o FFmpeg recusar uma imagem, só ela sai, com aviso (`_midia_fora`). M1 acerta a frase do relatório, que hoje diz "sem memes, emojis e efeitos de imagem". Versão curta: não existe em
projeto (409 na rota de lote).

## 9. Rotas (núcleo; a tela imita com o mock até elas existirem)

`P` = `/api/destaq/{id}`. "Como `/ops`" = `{"rev","projeto","tempo","pedido","recusadas":[],"avisos":[],"voltar_em_s"?}`; "como `/chat`" = `{"rev","projeto","tempo","resposta","pendencia":"p3"|null,"voltar_em_s"?}`. Resposta sem mais o que dizer = `{"ok":true}`.
Os códigos de erro são os da §9.2.

| Rota | Corpo → resposta |
|---|---|
| `GET /api/destaq` | → `{"projetos":[{"id","nome","quando","dur","miniatura","estado","pronto","progresso"?}],"apagados":2}` (`apagados`: 1.1); com `?lixeira=1` (1.1) → `{"projetos":[{"id","nome","apagado_em","dias"}]}` (`dias` = quantos faltam) |
| `POST /api/destaq` | `{"arquivos":[],"links":[],"nome":"","formato":"vertical","canal":"","como":""}` → `{"id"}`. `como` (1.1) = id do projeto que serve de modelo |
| `GET P` | → `{"projeto":{…},"tempo":{…},"preparo":{…},"protecoes":[{"id":"placa","ligada":true}],"ia":{"pode":true,"modelo":"…"},"previa_original":true}` |
| `GET P/estado?rev=41&em=V1:83.2&tempo=ab12cd34` | → `{"rev","projeto"\|null,"tempo"\|null,"preparo","render","janela","voltar_em_s"?}`. `em` (1.1, opcional) = onde a pessoa está (§8.3). `tempo` (1.1) = a `marca` do último `tempo` que a tela recebeu: se mudou sem o `rev` subir (a fala cresceu), vem `tempo` com `projeto:null`, e a tela busca de novo `/legenda.ass` e `/fala` |
| `POST P/ops` | `{"uid","rev_base","por":"mao","grupo":null,"ops":[]}` → `{"rev","projeto",…}` |
| `POST P/desfazer` · `/refazer` | `{"uid","n":null}` → como `/ops` |
| `POST P/chat` | `{"uid","frase","agulha":{"video","s"},"selecionado":null}` → `{"rev","projeto","resposta",…}` |
| `POST P/chat/{p}` | `{"uid","opcao":"o1"\|"todas"\|"aplicar"\|"nao"\|"texto"\|"aqui:V1:12.5","texto":"","agulha"?,"selecionado"?}` → como `/chat` |
| `POST P/sugerir` | `{"uid"}` → como `/ops` |
| `GET P/legenda.ass?rev=` | → texto do `.ass` (montado), `text/plain; charset=utf-8`. Sempre a versão de agora: `rev` só evita a do navegador |
| `GET P/fala` | → `{"V1":{"estado","ate_s","frases":[{"ini","fim","palavras":[…]}],"pausas":[{"inicio","fim"}],"protegidas":[{"inicio","fim","motivo"}]}}`, e a narração pelo id do item |
| `GET P/midia/{video}/{base\|original\|som\|tira\|onda}?nome=` | arquivo com faixa (206); `nome` como veio em `preparo`. `onda` = `{"passo_s":0.1,"pontos":[0 a 100]}` |
| `POST P/janela` · `DELETE` | `{"em":83.4,"dur":10}` → `{"geracao":4}` · `{"ok":true}`; o resultado vem no `/estado` |
| `GET P/janela/{geracao}` | o trechinho pronto (206) |
| `GET P/gerar` | antes de apertar → `{"previsao_s":240\|null,"aprendido":false,"avisos":["1 meme ainda está baixando: sai sem ele."]}` (meme faltando, vídeo sumido ou por ouvir, pedido sem resposta, borrão que perdeu o alvo e os `avisos` de `ass_do_projeto`) |
| `POST P/gerar` | `{"qualidade":null\|"720p"\|"1080p"\|"1440p","a_noite":false,"seguro":false}` → `{"ok":true}`. `seguro` (1.1): §8.7 |
| `DELETE P/gerar` | cancela a geração ou tira da fila → `{"ok":true}`; o vídeo pronto de antes fica |
| `POST P/videos` | `{"uid","arquivos":[],"links":[],"antes_de":null}` → como `/ops` (acrescenta vídeo num projeto aberto; `antes_de` = id do pedaço) |
| `POST P/arquivo` | `{"caminho"}` → `{"origem":"arquivo","ref","nome","midia","dur","url"}` (foto, som, narração da pessoa) |
| `GET P/arquivo/{ref}` | o arquivo, com faixa (206); narração com palavrão ou dado pessoal já vem com o bipe |
| `POST P/preparar` | `{"video":"V1"}` → `{"ok":true}`: tenta de novo o que deu erro (arquivo, fala, prévia) |
| `POST P/religar` | `{"video","caminho"}` → `{"ok":true}` ("o vídeo mudou de lugar") |
| `DELETE P` · `POST P/restaurar` | → `{"ok":true}`; vai para a lixeira por 30 dias, e volta |
| `POST P/ia/estimar` | `{"frase","agulha","selecionado"}` → `{"usd","usd_max","texto","modelo","envio","aviso"}` (`texto` e `envio` são `custo` e `vai_sair` de `ia.estimar`) |
| `POST P/ia` | os mesmos mais `uid` → `{"pedido":"ia-…"}`; sem ter visto o preço daquela frase nos últimos 10 min, 428 |
| `GET /api/destaq/ia/{pedido}` · `DELETE` | → `{"id","estado":"fazendo\|pronto\|erro\|cancelado","resposta"?,"pendencia"?,"mensagem"?}` · `{"ok":true}` |
| `GET /api/destaq/acervo?q=risada&midia=` | → seção 10 |
| `GET /api/destaq/acervo/{origem}/{ref}/arquivo` | arquivo |
| `POST /api/escolher_videos` | `{"um":false,"tipo":"video"\|"midia"}` → `{"arquivos":[{"caminho","nome","tamanho","gravado_em"?,"dur"?,"vertical"?,"miniatura_url"?}]}` (cancelou = lista vazia; sem janela do Windows = 404) |
| `POST /api/destaq/ditado` | formulário (`multipart/form-data`), campo `arquivo`: o som gravado no campo do chat, até 6 MB e 1 min → `{"texto","aviso"}` (§9.5) |
| `POST /api/destaq/ditado/aquecer` (1.1) | sem corpo → `{"ok":true}` na hora: carrega o modelo de fala à parte |
| `DELETE /api/destaq/regras/{chave}?canal=` | tira o "sempre" dos projetos novos, e dos cortes se estava lá; com `&so_cortes=1` (1.1), só dos cortes → `{"ok":true}` |
| `POST /api/destaq/celular` | abre o recebimento pelo QR → `{"id","url","qr":"data:image/…","expira_em":900}` |
| `GET /api/destaq/celular/{id}` | → `{"estado":"esperando\|recebendo\|parado","arquivos":[{"nome","tamanho","recebido","caminho":null\|"…","erro":null\|"…"}],"aberto"?,"conectado"?,"expira_em"?}` |
| `DELETE /api/destaq/celular/{id}` | fecha; o que já chegou inteiro continua valendo |

Os formatos exatos são os de `web/src/api/tiposDestaq.ts`, **com os acréscimos da §9.1**; `tests/tipos_da_tela.py` confere a forma de cada resposta contra aquele arquivo.

- **"Começar igual ao último" (`como`, 1.1):** o projeto novo copia do modelo as `regras`, `pausas` (sem `excecoes`), as músicas com `inteiro:true` e o `modo` do enquadramento, se todos os vídeos dele usavam o mesmo. Nasce com `rev` 0, por cima das regras de "sempre". Nada que dependa de um
  momento do vídeo é copiado. A tela oferece na criação, com o nome do último projeto do canal.
- Pedir sem ter visto o custo devolve **428**: `{"detail":"frase"}` com os campos da estimativa (`usd`, `usd_max`, `texto`…) ao lado de `detail`. A tela mostra o cartão do custo.
- `/gerar` com vídeo da linha do tempo sumido → **409** com a frase; vídeo que não aparece no vídeo final não atrapalha.
- `/religar` com arquivo de outro tamanho e outra duração → **409**; dando certo, sobe o `rev`.
- `placa.ignorar` pela rota pode vir como `{"video","s","ponto_no_quadro":{"x","y"}}` (0 a 1 do quadro do **projeto**): o app acha a
  placa que está ali e troca pela área certa; não achou = recusada. `desfoque.inserir` pode vir com `area_no_quadro` no lugar de `x, y, w, h` (§8.6). Em `ops.ts`, as duas passam sem ser aplicadas nem recusadas na tela.
- `janela`: `de` e `ate` no relógio **final**; arquivo com faixa (206).
- Mudança do próprio app (a fala trouxe um item que esperava, um meme baixou) também sobe o `rev` e chega pelo `/estado`.
- **Todo `POST` que muda o projeto leva `uid`** (`/ops`, `/chat`, `/chat/{p}`, `/desfazer`, `/refazer`, `/sugerir`, `/videos`). A fila da tela
  mora no navegador e pode voltar dias depois, ou de duas janelas: envio repetido devolve o mesmo resultado, com o projeto de agora.
- **Volume no projeto que a tela recebe:** `itens[].ganho_db` é o ajuste de fábrica do arquivo, **sem** o volume da pessoa: toque com
  `ganho_db + volume_db` (`volume_db` −60 = mudo; `ganho_db` null = ainda não medido, use −6). `musicas[].ganho_previa` já tem o volume e o
  ajuste, no nível das **pausas** da fala: tire 8 dB enquanto alguém fala. Som mono não ganha nem perde nada.
- `ref` com pasta vai codificado (`%2F`) em `/arquivo/{ref}` e em `/acervo/{origem}/{ref}/arquivo`; o servidor aceita os dois jeitos.
- **Prévia provisória:** enquanto a base não chega, a prévia toca o **original com o som dele** (chave `previa_original`, ligada; §16), com um aviso só, que cobre as proteções ligadas no canal e o dado pessoal. É só na tela de quem edita. Os textos estão na §14. Se o navegador não tocar o
  original (HEVC), toca os pedaços da base que houver.
- **Quem gera (1.1):** entra no vídeo **tudo o que a pessoa mudar até ele começar a ser montado**: o app tira a foto do projeto quando a geração começa, e de novo depois de cada espera pela fala, para os pedidos que esperavam entrarem. À noite, vale o projeto da hora em que a fila chega nele. A tela diz isso
  no "Gerar vídeo", e `render.rev` diz qual versão está saindo: `rev` maior que ela = "mudou depois".

`preparo`: `{"V1":{"arquivo":"ok","onda":"ok","fala":{"estado":"fazendo","ate_s":620},"placas":{…},"base":{"estado":"fazendo","partes":[{"de":0,"ate":60,"url":"…"}],"url":null},"original":{"url":"…"},"som":{"url":"…"},"tira":{…},"falta_s":540}}`.
Traz também o que está chegando (id `N…`, com `nome` e `progresso`) e cada narração (id do item).
**A base vem só em partes** de ~60 s (`url` fica sempre null; `estado:"ok"` quando `partes` cobre o vídeo inteiro) e o som num
arquivo só. Refazer uma parte ("Não é placa") cria um arquivo com **outro nome**: a `url` da parte muda e a antiga continua
abrindo por 10 minutos.

Erros: `{"detail":"frase em português que a pessoa entende"}`. Mudança que chega com `rev_base` velha **não** é erro: aplica
o que ainda tem alvo e devolve o resto em `recusadas`.

`servidor.py` declara `.wasm` e `.js` em `mimetypes`: no Windows o tipo vem do registro, e a legenda ao vivo pode não abrir.

### 9.1 O que entra em `tiposDestaq.ts` (1.0 e 1.1)

T1 copia este bloco **antes de qualquer outra coisa da §17**, no mesmo commit do mock. `?` = pode faltar; `| null` = pode vir nulo.

```ts
interface Projeto { fps: number; dados_ignorados: { id: string; video: string; inicio: number; fim: number }[]
  enquadramento: Record<string, { modo: ModoEnquadramento; partes?: ParteEnquadro[] }> }                          // o resto fica como está
type ModoEnquadramento = 'auto' | 'rosto' | 'duplo' | 'cinema' | 'livre'
interface ParteEnquadro { id: string; inicio: number; fim: number; modo: ModoEnquadramento; x_pct?: number; y_pct?: number; escala?: number }
interface Item { modo?: 'cartao' | 'alfa' | 'screen' | 'multiply' | 'lumakey' | 'colorkey' | null; tela_cheia?: boolean; x_pct?: number; y_pct?: number }
interface Risco { emenda?: [number, number] }
interface MusicaProj { ganho_previa?: number | null }
interface Desfoque { s?: number; segue?: boolean; estado?: 'seguindo' | 'pronto' | 'perdeu'; quadros?: [number, number, number, number, number][]
  paradas?: { s: number; motivo: 'perdeu' | 'saiu' | 'troca' | 'limite' }[] }
interface Regra { sempre?: boolean }
type NomeOp = … | 'dado.ignorar' | 'video.inserir' | 'desfoque.mudar' | 'placa.voltar' | 'dado.voltar'
interface BotaoChat { n?: number; quantos?: number; agora?: boolean }
interface RespostaOps { tempo: Tempo; voltar_em_s?: number }           interface RespostaPedido { tempo: Tempo; voltar_em_s?: number }
interface Tempo { marca?: string }
interface AbrirProjeto { tempo: Tempo }                                interface EstadoProjeto { tempo: Tempo | null; voltar_em_s?: number }
interface OpcaoChat { resumo?: string }                                // o que o "Pronto" diz se ela for a escolhida ("Legenda azul no vídeo todo.")
interface FalaVideo { estado: 'ok' | 'ouvindo' | 'sem_fala' | 'erro'; protegidas?: { inicio: number; fim: number; motivo: string }[] }
interface PreparoVideo { nome?: string; progresso?: number | null; falta_s?: number | null }
interface EstimativaIA { aviso?: string }                              interface NovoProjeto { como?: string }
interface ProjetoApagado { id: string; nome: string; apagado_em: string; dias: number }
interface CorpoGerar { qualidade: string | null; a_noite: boolean; seguro?: boolean }
```

**`tempo.marca`** (texto curto, 1.1): muda quando muda qualquer coisa que entra na conta, inclusive a fala que chegou. Quem põe é `projeto.tempo`.

**Depois de `DELETE /regras/{chave}`** a tela refaz `GET P`: `regras[].sempre` vem certo dali, sem o `rev` subir. [De todos os novos] tira a regra só dos vídeos novos; neste ela continua, e a tela diz isso.

**`voltar_em_s`** (número, opcional): o app ainda vai terminar algo sozinho (emenda, volume, lugar do meme, borrão seguindo). A tela pergunta `/estado` depois disso, e **continua perguntando enquanto ele vier (1.1)**: num PC fraco a primeira pergunta
pode chegar cedo demais. Sumiu = acabou. Quem calcula é `projeto.voltar_em`.

### 9.2 Erros

Sempre `{"detail":"frase"}`; corpo errado é 400 com frase, nunca o 422 em lista do FastAPI (`destaq_api._Rota`).

| Código | Quando | Frase de exemplo | A tela |
|---|---|---|---|
| sem resposta | app fechado | "3 mudanças guardadas. Entram quando o app abrir." | guarda e repete (0,5 a 5 s) |
| 400 | corpo errado | "Escolha pelo menos um vídeo." | mostra |
| 404 | não existe | "Este projeto não existe mais." | tela própria |
| 409 | não dá para fazer: vídeo sumido, nada na linha do tempo, versão mais nova, projeto numa rota de lote | "O vídeo “GH010001.MP4” mudou de lugar: mostre onde ele está." | mostra e tira da fila |
| 428 | IA sem ver o preço | com a estimativa | cartão do custo |
| 500 | inesperado | "Algo deu errado aqui. Nada foi perdido: tente de novo." (em `/api/destaq`, nunca "Erro interno: …") | repete 1 vez com o mesmo `uid` |
| 503 | ocupado | "O projeto está ocupado agora. Tente de novo em alguns segundos." | **mantém na fila** e repete, como "sem resposta" |
| 503 no `GET /ia/{pedido}` (1.1) | ocupado | — | **continua perguntando**: o pedido já custou e a resposta existe; só `erro` ou `cancelado` encerram |
| **507** (1.1) | disco cheio, ou que parou de gravar | "Não consegui salvar: o disco está cheio. Libere espaço e tente de novo; o que já estava salvo continua aqui." | mantém na fila, **para de repetir sozinha** e mostra a faixa vermelha da §14; tenta de novo no botão, ou a cada 60 s |

Só "sem resposta", 500, 503 e 507 deixam a mudança na fila. Hoje `controle.ts` descarta tudo que não é "sem resposta": a mudança some.

### 9.3 O que é perguntado de tempos em tempos

- `/estado?rev=`: 1 s, só enquanto algo trabalha em `preparo`, `render` ou `janela` ou há item `esperando` ou borrão `seguindo`; depois de `voltar_em_s`; e ao voltar o foco. Responde em menos de 50 ms com 500 pedidos.
- `GET /api/destaq`: 3 s, enquanto algum projeto prepara, está na fila ou gera. `/ia/{pedido}` e `/celular/{id}`: 1 s, com o cartão aberto.

### 9.4 Os estados, de uma ponta à outra (1.1)

A mesma palavra tinha listas diferentes, e cada um inventava a tradução. Vale esta:

| O quê | Onde e valores | Quem escreve | Em que vira |
|---|---|---|---|
| fala, no preparo | `preparo[V].fala.estado`: `fila \| fazendo \| ok \| sem_fala \| erro` | N‑B | `fila` e `fazendo` → `ouvindo` nos outros lugares |
| fala, para o chat e a aba Fala | `ctx.falas[V].estado` e `/fala`: `ouvindo \| ok \| sem_fala \| erro` | N‑A (`projeto.falas`); N‑C põe o `erro`, que só o preparo sabe | `erro` com palavras já ouvidas continua `erro`, com as palavras; vídeo fora do lugar continua `ouvindo` |
| prévia | `preparo[V].base.estado`: `fila \| fazendo \| ok \| erro` | N‑B | — |
| placas | `preparo[V].placas.estado`: os da prévia, mais `desligada` | N‑B | — |
| arquivo | `preparo[V].arquivo`: `ok \| fazendo \| sumiu \| erro` | N‑B | `sumiu` → `videos[].sumiu` |
| geração, no disco | `status.json.etapa`: `editando \| na_fila \| renderizando \| pronto \| erro` | só a geração | ↓ |
| geração, na tela | `render.estado`: `parado \| fila \| gerando \| pronto \| erro` | N‑C (`_render`) | `editando`→`parado`; `na_fila`, fila da noite e PC leve esperando→`fila`; `renderizando`→`gerando` |
| projeto, na lista | `preparando \| editando \| fila \| gerando \| pronto \| erro` | N‑A (`resumo`) | gerando > fila > erro > preparando > pronto (`rev_gerada == rev`) > editando |
| "Ver este momento" | `janela.estado`: `fazendo \| pronta \| erro` | N‑B | cancelada = `null` |
| pedido à IA | `fazendo \| pronto \| erro \| cancelado` | N‑C | — |
| pedido da lista | `aplicado \| esperando \| pendente \| desfeito` | `ops.py` | — |
| meme, som, imagem | `itens[].estado`: `pronto \| esperando \| erro` | `ops.py` e N‑C | — |

```json
"render":{"estado":"gerando","progresso":0.42,"eta_s":180,"mensagem":"Montando o vídeo","rev":41}
"janela":{"geracao":4,"estado":"fazendo","progresso":0.3,"de":81.4,"ate":91.4,"url":null,"mensagem":"Preparando este pedaço primeiro: uns 2 min."}
```

Três palavras com mais de um sentido, para não confundir: **`faixa`** é a linha do item (`itens[].faixa`) ou o arquivo da música (`musicas[].faixa`); **`modo`** é o do enquadramento, o do `pos`, o da imagem (`itens[].modo`) ou o do lote; **"com faixa (206)"** é pedir um pedaço do arquivo.

### 9.5 O microfone (1.1)

Falar é o centro do pedido da dona. Hoje cada fala custa 5,5 a 9,7 s para 5 s de voz, e a primeira ainda espera 4 a 38 s o modelo carregar (medido numa máquina ocupada, `mapas/premissas.md`, fato 9).

- **Meta:** 5 s de fala viram texto em até 5 s, no PC de 4 núcleos, com o app ouvindo um vídeo ao mesmo tempo. Quem não alcançar diz quanto deu.
- **Aquecer:** ao abrir um projeto, a tela chama `/ditado/aquecer`; `ditado.py` carrega o modelo à parte, só se houver 4 GB de memória livre, e devolve a memória depois de 10 min sem uso. Sem memória, carrega na hora de usar, e a tela diz "Preparando o microfone…".
- **Passa na frente:** o preparo roda em prioridade mínima e, enquanto existe `dados/tmp/ditando` (que `ditado.py` cria ao ouvir e apaga no fim), espera entre um trecho e outro da escuta. Arquivo com mais de 20 s não vale: ninguém fica preso.
- **Na tela:** ao abrir o microfone o vídeo pausa e a agulha daquele instante fica guardada; o que foi ouvido aparece escrito, dá para corrigir, e só depois é mandado. Passou de 15 s: "Está demorando. [Esperar] [Escrever]".
- **Textos:** microfone bloqueado: "O microfone está bloqueado. Clique no cadeado ao lado do endereço e permita."; não achou: "Não achei um microfone neste PC."; nada foi dito: "Não ouvi nada. Fale mais perto e tente de novo."
- Dono: C1 (`ditado.py`), N‑C (as rotas), N‑B (esperar o arquivo), T2 (a tela).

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
5. A proteção ligada no canal (placa borrada desde o primeiro quadro, bipe no palavrão) e o dado pessoal falado valem em **todos** os caminhos: base,
   som da prévia, janela, narração e vídeo final. A única exceção é a prévia provisória, com o aviso (§14).
6. Paleta só por variável de tema (nunca roxo). Tela boa em 1366×768, 1920×1080 e 390 px, **contando a barra do Windows e a da janela** (§14).
7. Cada parte nova tem teste. Antes de entregar: `python3 -m pytest -q tests/unit tests/api` inteiro e os de mídia da sua
   área passando; e um crítico que não construiu dá **90 ou mais** em cada área (funções e robustez no Windows; interface e
   design; qualidade visual do vídeo). Abaixo disso, conserta e repete.
8. O conjunto de frases que mede o intérprete é escrito por quem **não** viu o intérprete.
9. O que não foi medido ou testado, diga que não foi.
10. (1.0) Nada que mude o vídeo sai de resposta que não seja `aplicado` ou de um cartão confirmado. (1.1) Desfazer pedido com todas as letras conta como `aplicado` (§7).
11. (1.0) Prévia e vídeo pronto usam o mesmo número. Diferença aceita: só a lista da §14.
12. (1.0) Nada demorado (ler som, `ffprobe`, rede) dentro de um pedido da tela: responde com `null` e termina à parte. (1.1) Nem conta que cresça com o quadrado do vídeo.

## 12. Aceite

Com vídeos sintéticos que imitam um dia de trabalho (celular em pé, câmera deitada em 4K e um arquivo sem fala): as 15
cenas de `mapas/premissas.md` (e), com PC de 4 núcleos e sem placa de vídeo. A cena 10 vale com o portão da §7.4. A cena 14 vai até o post: gerar, aviso, Prontos, QR para o celular, descrição e horário em Publicar.

### 12.1 Roteiro de ponta a ponta com vídeo sintético (1.0)

`tests/api/test_destaq_aceite.py`: rotas de verdade, motor de mentira, fala inventada, até 1 min. `tests/lento/test_destaq_aceite_video.py`: o mesmo com o FFmpeg. Quem escreve é N‑C; quem roda, no passo 7 da junção, é o
coordenador. Os números saíram de `ops`, `tempo` e `interprete`, rodando o roteiro sem rotas; um crítico refez os três primeiros e bateu.

Vídeos (`testsrc2`, com tom onde há fala): **V1** em pé 1080×1920, 30 qps, 20 s, uma palavra a cada 0,5 s desde 1,0: "hoje eu fiz trezentos reais caraca mano bora de novo",
e desde 12,0 "agora acabou porra"; **V2** deitado, 60 qps, 40 s: "me liga no 11 98765-4321 amanhã bora", e desde 30,0 "mano bora embora"; **V3** 5 s, sem som.

| Passo | Resultado esperado |
|---|---|
| `POST /api/destaq` com os três | 3 pedaços, 65,0 s, `fps` 30, `rev` 0; nada copiado |
| `trecho.cortar` V1 7 a 11 | 61,0 s |
| `fala.riscar` "caraca" (3,5 a 3,95), sem emenda | 60,567 s; com emenda, ± 0,2 s |
| chat "quando eu falar trezentos escreve META BATIDA" | `aplicado`, texto em 2,5 s, com 2,5 s no vídeo pronto |
| "deixa a grana sempre verde com R$" | `aplicado` com `regra`; a legenda mostra "R$ 300"; projeto novo do canal já nasce com a regra, `rev` 0 |
| [Sim] nos cortes, depois [Tirar dos cortes] (1.1) | a cor entra no estilo do canal e sai; o resto do estilo igual; `GET /api/aparencia` como antes; nenhuma linha nova em "O que eu pedi" |
| "quando eu falar bora dá um zoom" | `escolher` com 3 opções; "o1" põe em 4,5 s |
| "desfaz" (1.1) | `aplicado`, "Desfiz: …"; o zoom sai; "refaz" devolve |
| "tira o borrão da placa" | `protegido` se o canal borra placa; senão, `info` com o botão `borrar`. `rev` não muda |
| "tira o som do vídeo e deixa só a música" (1.1) | nunca apaga a música: `aplicado` com o volume do vídeo, ou `confirmar` |
| "acelera de 0:20 a 0:26 em 2x" | 57,567 s |
| "escreve 180 °C aqui" com a agulha em V3 | entra no vídeo sem fala, sem aviso de erro |
| "corta tudo do segundo vídeo" → `nao` | `confirmar` (40 s); nada muda |
| "quando eu falar abacaxi bota um texto OI" → `aqui:V1:15` | `nao_achei`; depois entra em 15 s com o mesmo `n` |
| um envio repetido | mesmo `rev`, mesmo `n` |
| meme em `auto`, depois `item.mover` para outro momento (1.1) | o lugar é escolhido de novo; com `livre`, não muda |
| disco cheio de mentira em `/ops` (1.1) | 507; a mudança continua na fila; liberado o espaço, entra uma vez só |
| `/gerar`; com `render.progresso` maior que 0, muda `legenda.cor` | sai com a cor antiga; `rev_gerada` < `rev`; a tela oferece gerar de novo |
| o arquivo | 1080×1920, 30 qps, dura `total_final` ± 1 quadro; mudo no pedaço cortado; 1 kHz no palavrão (bipe ligado) e no telefone (**bipe ligado e desligado**); telefone fora da legenda; imagem diferente da original onde há texto |
| "Ver este momento" em 2,5 s | a mesma imagem do vídeo pronto, em 540p (§15, M1) |
| desfazer até `pedido: null` | 65,0 s; trechos, itens, riscos e regras iguais aos do começo |
| `DELETE`, `?lixeira=1` e `restaurar` | some da lista; aparece nos apagados com 30 dias; volta inteiro |

Depois: igualdade (§8.2), `tests/unit tests/api`, `node testes/destaq/*.mjs`, `tests/olhar_destaq.py` com os olhos e as 15 cenas de `mapas/premissas.md`. Windows, Edge, placa
de vídeo e celular de verdade ficam para o primeiro uso no PC.

### 12.2 O vídeo que o dono do canal fez no CapCut (1.1)

O objetivo aprovado é **refazer aquele vídeo inteiro, sem CapCut e sem Claude** (`../DESTAQUE_CUT.md`, Entrega 1). Dá para tirar 90 em tudo e ainda assim ele não conseguir. Por isso, antes de publicar:

1. Do vídeo pronto e dos prints do pedido dele, a lista das edições, uma por linha: o quê, em que segundo, como ficou.
2. Refazer a lista **duas vezes**: só pelo chat e só à mão. Anota-se o tempo de cada uma e **o que não deu**.
3. Passa se todas as edições da lista saem por pelo menos um dos dois caminhos, e nenhuma sai errada com cara de certa. O que não der vira conserto ou, dito à dona, fica para depois.

O material fica só local, nunca no repositório. Ele depende da dona (§16); sem ele, a lista sai do que o dono do canal descrever, sobre a filmagem de teste, e o relatório diz isso.

### 12.3 Alguém que nunca viu a tela (1.1)

Um agente que não leu este contrato nem o código faz, só olhando a tela a 1366×688, sem ajuda: (1) criar com três vídeos; (2) cortar o começo; (3) pôr um texto quando se fala uma palavra; (4) deixar o dinheiro verde com R$; (5) pôr uma risada; (6) arrumar um enquadramento cortado; (7) desfazer a
penúltima coisa; (8) gerar e achar o vídeo. Travou em mais de uma: volta para a tela. É ensaio; a prova de verdade é a dona do projeto e o dono do canal no PC deles.

## 13. A IA paga no chat (1.0)

Entra só quando o intérprete não entende **e** a pessoa vê o preço e toca em [Pedir]. Antes disso nada sai do PC.

```python
# cortes_app/destaq/ia.py  (chat)
montar(proj, pedido, agulha=None, alcance="", *, falas, tempo, selecionado, etiquetas, nomes, ultimo, conversa) -> Envio    # ultimo, conversa: 1.1; "perto" (24 falas) ou "video"
estimar(cfg, envio) -> dict                          # sem rede: {usd, usd_max, modelo, vai_sair, falas, aviso, custo, pode}; na rota, §9
pedir(cfg, envio, cancelar=None) -> ia.Resposta      # levanta ErroIA ou SemIA
validar(resp, envio, proj, buscar_acervo=None) -> Resultado        responder(resultado, envio) -> resposta do chat (§7)
# cortes_app/ia: chamar(cfg, sistema, pedido, schema, *, max_tokens, limite_s, cancelar, esforco, modelo, provedor, origem) -> Resposta
```

- **O que sai:** `{"pedido","tempos","agulha":"F14","regras","etiquetas","itens","falas":{"F13":"o cara do posto…"}}`. Telefone, endereço, placa e nome conhecido viram
  `DADO1`. Nunca saem caminho, nome de arquivo, canal, imagem nem som. "Ver o que vai" mostra `envio`, o texto exato.
- **A conversa vai junto (1.1).** `ultimo` = `ctx["ultimo"]`; `conversa` = `[{"frase","resumo"}]` do que foi dito **depois** do último pedido e não virou pedido, inclusive a frase que o chat não entendeu. Com os 3 últimos
  pedidos (frase, resumo e lugar), é o que dá sentido a "mais", "ali também" e "tira o som também". Passa pelo mesmo filtro de dado pessoal. N‑C guarda e manda nos dois lugares: `/ia/estimar` e `/ia`.
- **Ordem dos vídeos (1.1, decidido):** a IA não muda a ordem. Devolve `controle` ou `info` com um botão que traz a frase pronta ("põe o vídeo 2 antes do vídeo 1"), e quem faz é o chat.
- **O que volta** (`ESQUEMA`, fixo): `{"ops":[{"op","quando":{"em","frase","palavras","tempo"},"ate":{…},"todas","alvo","texto","de","opcao","etiqueta",
  "do_pedido"}],"pergunta","nao_deu","resumo"}`. A IA cita a frase (`F13`) e as palavras; **nunca escreve segundos**: quem acha o tempo é o app. São as 18 ações de
  `ACOES`; ordem dos pedaços, formato, desfazer, gerar e proteções ficam de fora.
- **Resposta no chat:** `confirmar` (com `linhas`, `avisos`, `para_baixar`), `completar` ou `nao_da`; nunca `aplicado`. Se a IA perguntou (`guardado.ia:true`), a resposta por
  texto tenta primeiro o intérprete com a frase junta; não deu, mostra o preço de novo.

| Limite | Valor |
|---|---|
| modelo | Haiku 5.5 (`cfg["ia_chat"]` = `{"provedor","modelo","base"}`; vazio herda o acesso do app) |
| saída e espera | 2.000 tokens; 60 s na chave, 90 s na assinatura; cancela na hora |
| tamanho | 12 operações (60 com repetição); 150 mil letras de fala |
| custo provável, com 24 falas | US$ 0,0006 no Haiku; 0,012 no Sonnet; 0,025 no Opus |
| custo máximo do mesmo pedido (1.1, rodado em `ia.estimar`) | US$ 0,0014 no Haiku; **0,10** no Sonnet; **0,13** no Opus. É maior que o dobro do provável porque soma a reserva de `uso.custo_maximo` |
| teto do mês | gasto mais a estimativa **máxima**, antes de chamar (`ia.uso`); passou, não chama |

**No cartão (1.1)** aparecem os dois valores: "Cerca de 1 centavo de dólar, no máximo 11." (`texto`; hoje só mostra o máximo). O teto conta o máximo de propósito: com US$ 10 por mês e Haiku são milhares de pedidos; com Sonnet, perto do fim do mês o app pode recusar um pedido que
caberia, e a frase diz "Faltam US$ 0,08 do seu limite do mês, e este pedido pode custar até 0,10."

`ErroIA.codigo`: `sem_login, ocupado, limite, teto, sem_rede, demorou, cancelado, recusa, cortado, formato, falhou`; o texto da exceção é a frase para a pessoa. App
vendido: chave de quem usa ou Sem IA (o botão some).

**Cliente falso:** `CORTES_SIMULAR=1` troca o provedor por `ia/falso.py`, que responde por `simulador.py`, sem chave nem rede; a fixture `rede_bloqueada` derruba o teste
que tentar sair.

## 14. Tela (1.0)

`/destaq-cut` (lista; `?novo=1` = projeto novo) e `/destaq-cut/:id` (editor). Vídeo pronto: "Ver o vídeo" → `/lotes/{id}`; "Publicar" →
`/publicar?lote={id}&item=E1`.

**Componentes.** Nenhum painel recebe o projeto por prop: todos usam `useEditor()`.

```ts
interface Editor extends Retrato {            // pages/destaq/editor.tsx; Retrato = o que o ControleProjeto mostra
  id: string; controle: ControleProjeto; projeto: Projeto; edl: Edl; relogio: Relogio
  mandar(ops: Op[], o?: { grupo?: string | null; por?: QuemFez }): void
  selecao: Selecao | null; escolher(s: Selecao | null): void; aba: 'chat' | 'pedidos' | 'fala' | 'ajustar'; setAba(a: AbaEditor): void
  itemEscolhido: Item | undefined; trechoEscolhido: Trecho | undefined; musicaEscolhida: MusicaProj | undefined      // tirados de `selecao`
  largura: 'pc' | 'medio' | 'celular'; foco: boolean; setFoco(v: boolean): void; linhaAberta: boolean; abrirLinha(v: boolean): void
  agulha(): { video: string; s: number; trecho: string } | null; irPara(video: string, s: number, o?: { tocar?: boolean; antes?: number }): void
  escreverNoChat(texto: string): void; momento: boolean; verMomento(): void; fecharMomento(): void
}
BarraTopo()  FaixaEstado()  Previa()  LinhaFaixas()  Chat()  OQueEuPedi()  PainelFala()  PainelItem()  Colocar()  BotaoGerar()  AcrescentarVideos()   // sem props
MiniLinha({ aberta: boolean, alternar(): void })     NovoProjeto({ voltar(): void })     DoCelular({ c: Celular })     DoMeuPc({ rotulo?, dedo?, trazer(x: OpcaoAcervo): void })
AjusteItem({ item: Item })   AjusteTrecho({ t: Trecho })   AjusteMusica({ m: MusicaProj })   Opcoes({ opcoes: OpcaoChat[], escolher(id: string): void, acao: string })
PedidoIA({ frase, agulha, selecionado, fechar(), acabou() })     useAcoes({ responderAqui? }): (b: BotaoChat) => Acao | null          // os botões da §7.2
AssAoVivo({ ass, tempo, largura, altura, fontes, aoQuadro?, aoFalhar?, aoAbrir?, className? })     usePlayerBase(pedacos: PedacoBase[])
MarcarArea({ rotulo: string, pronto(a: { x: number; y: number; w: number; h: number }): void, cancelar(): void })      // novo: "borrar" (§8.6); 0 a 1 do quadro do projeto
CamadaDesfoque({ p: PlayerEditor })                                                                                    // novo: desenha desfoques[].quadros
MoverImagem({ t: Trecho, fechar(): void })     MirarZoom({ item: Item, fechar(): void })                               // novos na 1.1 (§8.5)
```

**Layout** (`destaq.css`). A conta de antes usava a tela inteira; o que a pessoa tem é a janela **sem** a barra do Windows e a do programa, e o Windows costuma vir em 125 %. A linha do tempo de 32 % deixava o vídeo em pé com 364 px de altura a 1366×688
e 224 a 125 % (conta do CSS). Vale a **janela útil (1.1)**, com o menu em ícones:

| Janela útil | De onde vem | Colunas | Linhas (topo · prévia · linha do tempo) | Quadro em pé, no mínimo |
|---|---|---|---|---|
| 1366×688 | 1366×768 a 100 % | painel 300 · prévia · chat 340 | 44 · resto · **150** | 230×410 |
| 1093×534 | 1366×768 a 125 % | prévia · 360 com abas | 44 · resto · 130 | 150×270 |
| 1280×640 | 1920×1080 a 150 % | painel 300 · prévia · chat 340 | 44 · resto · 150 | 205×365 |
| 1920×1000 | 1920×1080 a 100 % | 360 · prévia · 440 | 44 · resto · 220 | 340×600 |
| 390×844 | celular | uma | 48 · prévia (24 % da altura no chat, 36 % nas outras) · aba · 56 de abas | — |

- **A linha do tempo nasce com duas faixas, Vídeo e Fala**, e cresce quando entra texto, efeito, meme ou música, até 40 % da altura; daí em diante ela rola por dentro. A divisória muda a altura (120 px a 60 %), e a escolha fica lembrada.
- **O aviso de preparo mora na barra da prévia**, sem tirar altura do vídeo. Faixa inteira, só para o que pede ação (vídeo sumido, disco cheio, erro).
- **O painel da esquerda abre em Fala**, ou em Ajustar com algo escolhido: a lista "Pedidos" repete o que o chat, do outro lado, já mostra, e fica na aba dela.
- Nada rola para o lado; toque de 44 px.
- As alturas mínimas saem da conta do CSS: T2 mede no navegador e diz o que deu.

**Atalhos:** espaço ou K toca; J e L ±5 s; ← → um quadro (Shift: 1 s); Home e End; S divide; Delete apaga; Ctrl+Z, Ctrl+Y ou Ctrl+Shift+Z; vírgula e ponto movem o item 0,1 s
(Shift: 1 s); colchetes põem começo e fim na agulha; F foco; Esc solta; ? mostra a lista. **(1.1)** Ctrl+C guarda o que está escolhido e Ctrl+V põe na agulha (`item.copiar`, `trecho.copiar`); Ctrl+D copia logo depois; Ctrl+S não abre a janela de salvar
página: mostra "Tudo salvo" ou "Salvando…". Não agem com a pessoa escrevendo.

**Mais vídeos (1.1):** pergunta [Aqui, onde o vídeo está parado] ou [No fim]. "Aqui" divide o pedaço na agulha e manda `antes_de` = o pedaço da direita. **Arrastar um arquivo para a janela copia ele inteiro:** antes de copiar, a tela diz "Vou copiar 3,8 GB para o app (uns 2 min; há 41 GB livres).
[Copiar] [Escolher no PC, sem copiar]", com andamento e [Cancelar].

**Música (1.1):** Colocar › Música traz a **busca** da tela Música para dentro do editor, com o mesmo aviso de risco (hoje, com a biblioteca vazia, só há um link para sair do editor). A faixa baixa com andamento no painel, e `musica.inserir` vai quando ela chega, no ponto de quando a pessoa escolheu. Fechou o painel: "“Nome da música”
chegou. [Pôr no vídeo]".

**"Sugerir pra mim" (1.1):** o teto é o de `sugerir.teto` (4 ideias em 1 min de vídeo, 9 em 5, 13 em 10, no máximo 30). Acima da primeira ideia, [Tirar todas as ideias] desfaz, da mais nova para a mais velha, os pedidos `por:"sugestao"` que ainda valem.

**Estados e textos** (os de `mapas/tela.md` (f), mais estes; onde um texto aparece em outra seção, vale o daqui)

| Estado | Texto |
|---|---|
| preparando, tocando o original | na barra: "Preparando a prévia: 42 %, faltam uns 12 min. Já dá para editar e pedir no chat." (`falta_s`; null = "calculando o tempo…"). No vídeo, um selo: "Prévia provisória: a placa, o palavrão e o telefone falado ainda aparecem aqui. No vídeo pronto saem protegidos." Só cita o que o canal protege, mais o dado pessoal; com filmagem deitada em projeto em pé, junta "O enquadramento ainda vai se ajustar." |
| prévia falhou | "Não consegui preparar a prévia." [Tentar de novo] "Dá para continuar pedindo e gerar o vídeo." |
| fala falhou (1.1) | "Não consegui ouvir o GH010001.MP4. Dá para editar parando no ponto." [Ouvir de novo] (`/preparar`). Nunca "Prévia pronta" nem "ouvi o vídeo todo e não achei" |
| ocupado (503) | "O app está ocupado. Suas mudanças estão guardadas." |
| disco cheio (507, 1.1) | faixa vermelha: "O disco D: encheu. Suas últimas 6 mudanças ainda **não** foram salvas." [Liberar espaço] [Tentar de novo] (a letra do disco e o número são os de verdade) |
| "Ver este momento", com a prévia pronta | meta: **20 s** no PC de 4 núcleos (6 a 8 s de processador, conta de `mapas/prova_janela.md` §2) |
| "Ver este momento", sem ela (1.1) | o pedaço dali passa na frente: "Preparando este pedaço primeiro: uns 2 min." [Cancelar] (medido: 136 s de processador). O limite de 300 s da janela passa a 600 s neste caso |
| "Ver este momento" deu erro | "Não consegui preparar este momento. Tente de novo." [Tentar de novo] |
| gerar | "Entra tudo o que você mudar até o vídeo começar a ser montado." e a previsão |
| gerar deu erro (1.1) | o motivo, [Tentar de novo] [Gerar no modo seguro]: "Usa só o processador e demora mais. Tudo o que você pôs continua no vídeo." |
| meme `erro` | "Não consegui baixar 'X'. O vídeo sai sem ele." [Tentar de novo] [Trocar] |
| borrão `seguindo` · `perdeu` (1.1) | "Seguindo o alvo…" · "Perdi o alvo aqui. Marque de novo." [Marcar] |
| depois de gerar | "Já existe um vídeo pronto, de antes das últimas mudanças." [Gerar de novo] |
| gerou de novo um vídeo já postado (1.1) | "Versão nova pronta. A de antes já foi postada em 20/12." [Publicar de novo]. Não volta sozinho para Publicar, e `postado_em` fica |
| sem internet (1.1) | link: "Sem internet: o vídeo do link entra quando ela voltar." [Tentar de novo] · busca de meme e música: "Sem internet. Aqui estão os que já estão neste PC." · PC novo, sem o modelo de fala: "O app precisa baixar uma vez o que usa para ouvir. Sem internet, dá para editar parando no ponto." |
| filmagem que o navegador não toca (HEVC do celular, 1.1) | "O navegador não abre esta filmagem. A prévia chega em uns 3 min; enquanto isso, dá para cortar pela fala e pelas miniaturas." O 1º pedaço da prévia dela vem antes da fala |
| apagados (1.1) | no fim da lista de projetos: "Apagados (2)" → nome, "some em 28 dias", [Trazer de volta] |

**A prévia:** cortes, tempo, legenda, textos, volume e música são os de verdade. **Diferença aceita, só esta lista:** zoom, tremor, raiva, transição e rastro da pausa acelerada são aproximados, com os números de `efeitos_projeto.py` (`ZOOM` suave 0,07 — a tela usa 0,08 —, leve 0,12,
média 0,22, forte 0,35; `ENTRADA`, `TREMOR`); o recorte que segue o rosto pode variar até 1 % da largura da filmagem (e um pouco mais, por instantes, perto das divisas de 1 min; §8.3); e, antes de a prévia ficar pronta, tudo o que o selo diz. Animação do app (seta, contador) vem no `/legenda.ass`
(`ass_do_projeto(…, animacoes=True)`, com `animacoes.eventos`), e a tela não a desenha. "Ver este momento" é o vídeo de verdade.

**Mock** (`npm run dev:mock`): `api/destaqMock.ts` responde cada rota da §9 no formato de `tiposDestaq.ts` (`node testes/destaq/exemplo.mjs` confere). Cenários `?cenario=destaq-{vazio,
preparando,longo,erro,recusada,sem-ia,sumiu,limpo,horizontal,muitos}`; na 1.0, também `ocupado` (503 duas vezes); na 1.1, `disco` (507), `fala-erro`, `apagados` e `borrao` (seguindo, depois perdeu). Rota mudou, o mock muda no mesmo commit.

## 15. Pacotes de trabalho e junção (1.0; critérios com número na 1.1)

Cada arquivo tem um pacote só; o que cada um ainda deve está na §17. `pipeline.py` é de N‑D: N‑A e N‑B entregam **funções** dele, em commits que não tocam no resto. "Pronto" é o do **pacote**, com os substitutos; o da **junção** está mais abaixo.

| Pacote | Arquivos exclusivos | Usa, e o substituto até chegar | Pronto quando |
|---|---|---|---|
| **N‑A** projeto (núcleo) | `d/projeto.py`; em `pipeline.py`: `criar_lote, gravar_lote, mudar_lote, _pasta_nova`; `t/unit/test_destaq_projeto*.py`, `t/midia/test_destaq_projeto_midia.py` | `ops.py` (pronto); preparo por `_do_preparo` (ausente = segue sem) | luz cortada em cada passo não perde mudança respondida; dois processos em `fazer`; `publico` em menos de 50 ms com 500 pedidos; um teste por linha da tabela da §8; lugar do meme refeito ao mover, copiar, virar o formato e trocar o enquadramento |
| **N‑B** preparo (núcleo) | `d/preparo.py`, `leve.py`, `transcrever.py`; em `pipeline.py`: `main`, `baixar_link`, `copiar_do_cartao`; `t/{destaq_motor_falso,destaq_apoio}.py`, `t/unit/test_destaq_preparo*.py`, `t/midia/test_destaq_preparo_*.py` | M1 (pronto) → motor falso nos testes rápidos | **primeiro o motor falso igual ao de verdade:** um teste compara `inspect.signature` de cada função e, num vídeo de 3 s, as chaves e a **unidade** do que os dois devolvem. Depois, os testes da coluna da §8.3 com o motor **de verdade** num vídeo de 3 pedaços; cancelar não deixa FFmpeg; HEVC; disco cheio |
| **N‑C** conversa e rotas (núcleo) | `d/{conversa,conversa_ia,destaq_api,sempre}.py`, `config.py`, `diagnostico.py`, `canais.py`, `canais_api.py`, `pacote_canal.py`, `t/{destaq_mundo,destaq_projeto_provisorio,tipos_da_tela}.py`, `t/unit/test_destaq_conversa*.py`, `t/api/test_destaq_{rotas,aceite}.py`, `t/lento/test_destaq_aceite_video.py` | N‑A e N‑B → `destaq_mundo` e motor falso; C1 pronto | cada rota da §9 com a forma conferida contra `tiposDestaq.ts`; um teste por código da §9.2 e por linha da §9.4; "sempre" nos três tipos de canal (padrão, com e sem estilo próprio), ida e volta; o roteiro da §12.1 **escrito** |
| **N‑D** encaixe (núcleo) | `origem.py`, `servidor.py`, `pipeline.py`, `limpeza.py`, `disco.py`, `fila.py`, `midia.py`, `previsao.py`, `noite_auto.py`, `agenda_dia.py`, as rotas antigas da §2 (`{fila,dia_a_dia,capitulos,curta,editor,narracao}_api.py`), `docs/API.md`, a tela antiga da §2, `t/destaq_encaixe.py`, `t/unit/test_destaq_{encaixe,lote_comum_igual}.py`, `t/api/test_destaq_encaixe_api.py`, `t/midia/test_destaq_gerar_midia.py` | N‑A, N‑B → o imitador | lote comum igual ao retrato; 409 nas rotas do plano; `.wasm` sai como `application/wasm` e `.js` como `text/javascript` com o registro do Windows trocado de mentira; erro inesperado em `/api/destaq` nunca diz "Erro interno"; gerar com `+seguro`, e as trilhas e a narração esperadas |
| **N‑E** celular (núcleo) | `celular.py`, `d/celular_api.py`, `recursos/celular_receber.html`, `t/{api/test_destaq_celular,midia/test_destaq_celular_pagina,unit/test_destaq_celular_pagina}.py`, `web/testes/celular/` | nada | 4 GB em pedaços de 8 MB, com queda no meio, continua de onde parou e confere no fim; memória estável; o envio de hoje igual. O protocolo da página está no topo da parte "receber" de `celular.py` |
| **M1** base, janela e imagem (motor) | `d/{base,janela,efeitos_projeto,midia_imagem}.py`, `renderizar.py`, `editor_render.py`, `placas.py`, `rostos.py`, `cenas.py`, `copia_leve.py` e testes | `corte` → o JSON da §8 | igualdade; em `test_destaq_janela.py`, a janela contra o vídeo pronto reduzido a 540p: diferença média de até **4** (0 a 255) por quadro, com no máximo 2 quadros acima; `area_na_origem` devolve o ponto de `placa_no_ponto` com erro de até 1 %; 1 h de rostos junta em menos de 2 s; chave da placa nos dois estados |
| **M2** legenda, tempo e som protegido (motor) | `legendas.py`, `numeros.py`, `valores.py`, `pausas.py`, `animacoes.py`, `narracao.py`, `d/{legenda_projeto,textos,tempo,bipe_narracao}.py`, `tempo.json`, `igualdade.json.gz` | nada | igualdade com os 4 casos de narração; `#3EE58A` no meio da letra sai a até **3** por canal na prévia e no vídeo; `volta` nos casos de `tempo.json`; narração com telefone sai com bipe, com o bipe do canal desligado |
| **C1** chat, IA e som (chat) | tudo que a §2 dá ao chat | `ctx` → `destaq_medidor.py` | o portão da §7.4; só botões da §7.2; o teste da §7.5 |
| **T1** contas, fila e mock (tela) | `lib/destaq/*`, `api/{destaq,tiposDestaq,destaqMock,destaqMockAss}.ts`, `web/testes/destaq/{tempo,comum,exemplo}.mjs` | os JSON de casos | o bloco da §9.1; todos os casos de `tempo.json` (com `pontos` e `volta`) e de `ops.json`; teste do 503, do 507 e do `voltar_em_s` repetido |
| **T2** telas (tela) | `pages/DestaqCut.tsx`, `pages/destaq/**`, `components/{AssAoVivo,LogoDestaq,CampoPedido,ToastDesfazer,ui,Layout}.tsx`, `lib/{libass,playerBase,moduloVazio}.ts`, `App.tsx`, `index.css`, `tailwind.config.js`, os outros testes | T1 e as rotas → mock | nas cinco janelas da §14: nenhuma rolagem para o lado, quadro em pé na altura mínima, alvo de toque de 44 px; um teste por linha de "Estados e textos" e por botão da §7.2; os dois consertos do player |

`d/ops.py`, `ops.json`, `LEIAME.md` e este contrato: só o coordenador.

**Ordem da junção.** `wt/nucleo` já junta o motor, o chat e a tela (`887853f`). Cada passo só começa com o anterior verde: `tests/unit tests/api`, igualdade, `npm run typecheck` e `node testes/destaq/*.mjs`.

1. **Coordenador:** `ops.py` e `ops.json` com o que a §17 lista. 2. N‑A e N‑B, com os testes da §8.3 contra o motor de verdade. 3. N‑C. 4. N‑D e N‑E: o app abre, edita e gera. 5. O que o motor e o chat devem (M1, M2, C1). 6. T1, depois T2, agora contra o servidor de verdade.
7. **Aceite**, com o coordenador: §12.1 leve e lento, depois §12.2 e §12.3. 8. Críticos (90 ou mais em cada área) e premissas.

Os retratos da §8.2 são conferidos depois de **cada** passo, e de novo quando entra uma função de fora (§2). **Nada é publicado** sem a base, a janela e o vídeo pronto com a proteção do canal (só o original provisório não tem), sem o portão da §7.4 e sem a §8.6.

**No PC fraco, quem espera quem (1.1):** a geração e "Ver este momento" passam na frente do preparo, que para entre um pedaço e outro, nunca no meio de uma fala (a geração pode estar esperando por ela); o microfone passa na frente da escuta (§9.5); dois projetos: um preparo por vez no app inteiro, e o que a pessoa abriu
por último fura a fila; no PC leve, vale também a vez de sempre (`leve.vez`), na ordem `destaq.vez` → `pc_leve.vez` → trava da transcrição.

## 16. Decidido pelo coordenador (22/12)

1. **"Não é dado pessoal": sim**, operação `dado.ignorar` (§6), já em `ops.py`: guarda em `dados_ignorados`; `projeto.item` tira aquela faixa de `ocultar`. Hoje os
   cortes automáticos já deixam a pessoa tirar um bipe na revisão; o Destaq Cut não podia ser pior.
2. **Plano B do tempo (§3): ligado desde já no servidor.** `/ops`, `/chat` e `/estado` mandam `tempo` ao lado de `projeto`; a tela usa a conta dela
   enquanto a pessoa arrasta e troca pela do servidor quando a resposta chega. Os casos de `tempo.json` continuam sendo o portão.
3. **Prévia com o original:** toca, com o aviso da §14, até a base ficar pronta (padrão combinado; pergunta 1 à dona).
4. **Nome de outra pessoa:** a mesma regra dos cortes de hoje, por canal (`ocultar_nomes`). Nada novo aqui.
5. **Cartão "Entendi: …"** (§7, Certeza): é o `confirmar`. No portão da §7.4, cartão com a proposta certa conta como acerto; mudar o vídeo errado sem
   perguntar, nunca pode acontecer.

**Decidido na 1.1** (aceito pelo coordenador):

6. Dado pessoal falado some sempre, e por isso nada com som protegido fica pronto antes de a fala ser ouvida, mesmo com o bipe do canal desligado (§8.3, §8.4).
7. Mover a imagem à mão, mirar o zoom e borrar à mão entram **antes de publicar** (§8.5, §8.6). O borrão que **segue** o alvo também, se M1 provar `seguir_area`; se não
   provar, publica com a caixa parada, a pessoa marca de novo onde o alvo andou, e a tela diz isso. Não seguir não segura a entrega; não ter como borrar, segura.
8. O vídeo leva tudo o que mudar até começar a ser montado (§9), e não a foto do clique: é o que o código faz, serve aos pedidos que esperam a fala e vale igual à noite. A tela avisa.
9. Disco cheio tem código próprio, 507 (§9.2). Desfazer dito com todas as letras é feito na hora (§7).
10. A 2ª volta da prévia só refaz o que se nota (`quase_igual`, 1 %), e a prévia começa por onde a pessoa está (§8.3).
11. O portão do chat passa a contar **todo** `aplicado` errado, e não só corte perigoso (§7.4).

**Perguntas para a dona**, com o que vale enquanto ela não responde:

| Pergunta | Até ela responder |
|---|---|
| Enquanto o app prepara a prévia (num PC fraco, mais de 1 min por minuto de vídeo), a tela pode tocar a filmagem original, com a placa e o palavrão aparecendo só para quem edita? | Sim, com o aviso. O vídeo pronto sai sempre protegido |
| Ela consegue o vídeo que o dono do canal montou no CapCut e os prints do que ele pediu? É com ele que se prova que o Destaq Cut serve (§12.2) | A lista sai do que ele contar, sobre a filmagem de teste |
| As cores da legenda saem um pouco apagadas no vídeo pronto (o verde do dinheiro é o que mais muda). No Destaq Cut já sai certo. Arrumar também nos cortes automáticos, que ela já conhece? | Só no Destaq Cut, até ela ver o antes e depois |
| A primeira versão edita só no PC, e o celular manda os vídeos pelo QR. Editar no celular vem depois, no app Android. Pode sair assim, avisando o dono do canal? | Sim, e o app diz isso na tela |

**Não conferido:** Windows, Edge, placa de vídeo e celular de verdade; velocidade da prévia num vídeo longo em 4K e num PC livre; `quase_igual` em filmagem real; seguir uma caixa marcada à mão; as medidas da §14 no navegador; as partes do núcleo ainda mudam (li os commits e o que estava
por gravar entre 02:04 e 02:25 UTC); preços vindos de `ia/uso.py`.

## 17. O que cada equipe faz agora

**(1.1)** = novo; o resto já era pedido da 1.0 e ainda falta. Olhado às 02:25 UTC de 22/12; o que já saiu desta lista está feito. Dentro de cada equipe, o de cima vem primeiro.

**Coordenador**
- (1.1) **Feito:** `ops.py` e `ops.json` (89 casos) com zoom mirado, `enquadramento.definir` por pedaço e `livre`, `desfoque.inserir` com `s` e `segue`, `minimo_s` a partir de 0,4.
- (1.1) As perguntas da §16 à dona; chamar quem escreve as 100 frases (§7.4) e quem nunca viu a tela (§12.3); mandar as 149 frases à equipe do chat; `LEIAME.md` e novidades dizendo o que o celular ainda não faz.

**Núcleo, N‑A**
- (1.1) `pos.feito_para` também com `video`, `inicio`, `fim` e a largura pedida: hoje, só formato e modo, e o meme arrastado para outro momento fica onde estava (§4.1).
- (1.1) `item()` com as `partes` do enquadramento e a `trilha` dos desfoques; `publico` com `desfoques[].quadros`; `SemEspaco` com código 507; `criar(como=)`; `listar_apagados`; `falas` com a ficha da §9.4.

**Núcleo, N‑B**
- (1.1) Narração que não pôde ser ouvida nunca sai crua, com o bipe ligado ou não (`narracoes`, §8.1).
- (1.1) Começar por onde a pessoa está (`olhando`); 2ª volta com `quase_igual`, e `antes` nas `partes` (§8.3); a junção feita só no processo do preparo; `falta_s`.
- (1.1) `seguidos` (§8.6); "Ver este momento" sem a prévia: a frase e o limite de 600 s (§14); esperar o microfone (§9.5).
- (1.1) O teste que compara o motor falso com o de verdade (§15).

**Núcleo, N‑C**
- (1.1) **`sempre._por_nos_cortes` no canal padrão grava em `cfg["aparencia"]`**; o estilo próprio que nasceu ali sai quando a regra sai; `so_cortes`; `destaq_regras` em `canais_api.py`, `canais.py` e `pacote_canal.py` (§7.3).
- (1.1) `area_no_quadro` guarda `s` e `segue` e deixa de gravar `quadro`; caixa que já vem em `x, y, w, h` (§8.6).
- (1.1) "Desfaz" na hora com `agora`; "Não era isso" com `interprete.nao_era_isso`; `ctx["protecoes"]`; `erro` da fala não vira mais `sem_fala` (§7, §9.4).
- (1.1) Rotas: `lixeira`, `como`, `em`, `seguro`, `ditado/aquecer` (§9); os passos novos do roteiro (§12.1).

**Núcleo, N‑D**
- (1.1) `+seguro` num projeto; esperar as trilhas (`preparo.seguidos`) antes de compilar; `PUT /api/aparencia` sem apagar `cor_dinheiro` e `prefixo_dinheiro`.

**Motor**
- (1.1) Tirar o custo quadrático de `_para_a_legenda` e `centros`; `quase_igual`, e `antes` em `pedaco_valido`; a explicação de `fazer_pedaco(janela=True)`, que com `desfoques=[]` serve de base (§8.3).
- (1.1) Os 4 retratos da narração, tirados do `82f0b42` (§8.2). (1.1) `volta` em `tempo.json` (§3.2); `tempo.py` não muda.
- (1.1) `seguir_area` e `quadros_do_desfoque` (§8.6): **provar primeiro** em vídeo sintético e em filmagem local, e dizer se rosto não der. `areas_borrar` com `trilha`.
- (1.1) `enquadramento[V].partes` e `livre`; zoom mirado (§8.5); a frase do modo seguro num projeto (§8.7).

**Chat**
- (1.1) **Zero `aplicado` errado** (§7.4). Com `conferencia.py` ainda passam: "tira o som do vídeo e deixa só a música" apaga a música; "bota a foto do meu carro aqui" põe um emoji; "coloca o valor de cada corrida na tela" escreve "o valor". As cinco regras de "Certeza" (§7) cobrem as três.
- (1.1) `_NAO_FAZ` sem negar o que existe: contador, narrar e rampa (§7.5). `ctx["protecoes"]`: hoje diz que a placa sai borrada mesmo em canal que não borra (§7.1).
- (1.1) "Desfaz" com `agora:true` só quando a frase não deixa dúvida; `estado:"erro"` da fala; botões `mirar`, `mover_imagem`, `narracao`, `ouvir_de_novo` e `borrar`; emoji do texto como figurinha.
- (1.1) `ditado.py`: aquecer, soltar a memória, `dados/tmp/ditando`, e a meta da §9.5 medida. `ia.estimar`: `custo` com o provável e o máximo (§13).
- O medidor conta o `aplicado` errado à parte (já conta) e recebe as 149 frases quando o coordenador mandar.

**Tela** (branch lida: `9f3ec86`, de antes da 1.0)
- (1.1) **O bloco da §9.1 em `tiposDestaq.ts`, com o mock, antes do resto.**
- Os casos de `tempo.json`, com `projeto.fps` e `emenda` (a §3.1 traz as regras que faltavam no texto); usar o `tempo` que vem do servidor. (1.1) As conversões pela proporção da passada, com `volta` (§3.2).
- 503 fica na fila. (1.1) 507 com a faixa vermelha; `voltar_em_s` enquanto vier; `em` no `/estado`.
- Meme no lugar que veio do app; `modo` e `tela_cheia`; `n` e `quantos` no Desfazer; `exemplos`; zoom suave 0,07; textos do "sempre"; o `aviso` no cartão do custo; os dois consertos do player (`provas/player/para_a_tela.diff`).
- (1.1) `desfoque.inserir` com `area_no_quadro` passa em `ops.ts` sem ser recusada, como `placa.ignorar`; `MarcarArea` e `CamadaDesfoque` com `quadros`; `MoverImagem` e `MirarZoom`; o botão `borrar` deixa de ficar escondido.
- (1.1) Layout da janela útil, linha do tempo com duas faixas, aviso na barra da prévia (§14); os textos da tabela da §14, inclusive fala com erro (hoje diz "Ouvi o vídeo todo e não achei essa fala"), modo seguro, apagados, sem internet e HEVC.
- (1.1) Busca de música dentro do editor; Ctrl+C, V, D e S; "Mais vídeos" aqui ou no fim; "Começar igual ao último"; [Tirar todas as ideias]; num `confirmar`, sem o botão `desfazer`; microfone (§9.5).

## 18. Críticas recebidas (22/12)

Três críticos leram a 1.0. Conferi cada ponto no código, ou refiz a conta. **A** = técnico (nota 70), **B** = uso (67), **C** = coerência (58). "Parte" = aceito com mudança, e a coluna diz qual.

| # | Crítica | Decisão | Por quê, e onde ficou |
|---|---|---|---|
| A1 | Junção de custo quadrático dentro de pedido da tela | aceita | Refiz: 0,8 s, 1,9 s e 7,7 s para 5, 10 e 20 min. §8.3, §11 (12) |
| A2 | Base e som vencidos chegam à janela | aceita | `janela.py` só confere se o arquivo existe. §8.3 |
| A3, C9 | Lugar do meme congelado | aceita | Refiz: o emoji fica em cima do rosto. N‑A já guarda o formato e o modo; entram o momento e a largura. Texto posto embaixo depois não muda o meme, para ele não pular sozinho. §4.1 |
| A4 | A base ignora a chave da placa | aceita | Era verdade em `87c8ebb` (rodei); o motor consertou em `ebba07a`, enquanto eu conferia. §8.3 |
| A5 | Dado pessoal toca antes de a fala ser ouvida, com o bipe desligado | aceita | O motor já fez; no preparo, falta a narração que não pôde ser ouvida. §8.1, §8.3, §8.4 |
| A6 | `TV.709` mudaria a cor de todos os vídeos | aceita | Só em projeto, e é assim que o motor fez; pergunta 3 à dona. §8.2 |
| A7 | Não há teste de igualdade da narração | aceita | Os 11 casos conferidos: nenhum é narração. §8.2, M2 |
| A8 | A 2ª volta refaz quase tudo | parte | Confirmei (3 a 5 de 5 pedaços). Mas não é trabalho dobrado: a 2ª volta lê a cópia de 720p. Com folga de 1 %, 9 de 75. §8.3 |
| A9, B8, C13 | "Sempre" fura a regra do canal padrão, congela o estilo, não volta atrás e não diz quem guarda e quem aplica | aceita | A cópia inteira do estilo fica **só** para canal sem estilo próprio, senão ele perde o resto (`config.aparencia_salva`). §7.3 |
| A10 | Falta o modo seguro | aceita | §8.7, §9, §14 |
| A11, B7 | Ocupado e disco cheio no mesmo código | aceita | 507. §9.2, §14 |
| A12 | Custo máximo da IA errado | aceita | Refiz: 0,0014, 0,10 e 0,13. §13 |
| A13, C19 | Desfoque à mão: recusado na tela, `quadro` velho, enquadramento por olhar | aceita | `quadros` calculado a cada vez; com o original tocando, a tela manda a área da filmagem. §8.6 |
| A14 | "Gerar" leva o que muda depois do clique | parte | Fica assim, dito na tela, e o roteiro mudou: a foto do clique deixaria de fora os pedidos que esperam a fala. §9, §12.1 |
| A15 | `voltar_em_s` pergunta uma vez só | aceita | Vem no `/estado` até acabar. §9.1 |
| A16, C12 | "Desfaz tudo" com dois donos, e cartão que volta para sempre | aceita | N‑C já faz numa gravação só; a tela esconde o botão. §7 |
| B1 | Não dá para mover nem aumentar a imagem, nem mirar o zoom | parte | Aceito, mas o pedaço é por **tempo de origem**, e não por `trecho`: a prévia é feita por vídeo. §8.5 |
| B2 | O portão do chat não mede `aplicado` errado | aceita | Refiz 17 frases no chat mais novo, já com o segundo leitor: três `aplicado` errados continuam. §7, §7.4, §17 |
| B3 | A prévia demora, e ninguém diz | parte | Entram a ordem pela agulha, o tempo e o aviso do enquadramento. **Recusado** "enquadrar primeiro, que é barato": o caro é ler o 4K para a cópia que o enquadramento usa (167 dos cerca de 212 s por minuto). §8.3, §14 |
| B4 | Placa que o app não achou não tem saída | aceita | Sai da última onda e segue o alvo. Seguir uma caixa marcada à mão não foi provado. §8.6 |
| B5 | O vídeo feito no CapCut sumiu do aceite | aceita | §12.2, §12.3, pergunta 2 |
| B6 | O microfone tem uma linha só | aceita | §9.5 |
| B9 | Layout medido na tela inteira | parte | Janela útil e linha do tempo menor. A 125 % o quadro em pé não chega a 300 px de altura sem esconder a linha do tempo: o mínimo ali é 270, e F dá o foco. §14 |
| B10 | Fala com erro vira "não achei" | aceita | Estado `erro`, `ouvir_de_novo`. §7, §9.4, §14 |
| B11 | "Desfaz" só mostra um botão | parte | Só quando a frase não deixa dúvida: hoje "não gostei da risada, troca" também cai em desfazer. §7 |
| B12 | O chat nega o que o app faz | aceita | "Contador", "narrar" e, achei mais uma, "rampa". §7.5 |
| B13 | A lixeira não tem porta | aceita | §9, §14 |
| B14 | Quatro pedidos sumiram calados | aceita | "Começar igual ao último" entra; os outros três estão na §1, com a resposta do chat |
| B15 | "Ver este momento" sem meta | aceita | 20 s com a prévia; sem ela, 2 min e o limite sobe. §14 |
| B16 | Pôr música tira a pessoa do editor | aceita | A busca vem para dentro; a faixa entra ao chegar, sem estado novo no projeto. §14 |
| B17 | Faltam copiar, colar, salvar, vários itens e vídeo no meio | parte | Entram todos, menos escolher vários itens: `selecao` e os painéis são de um só. §1, §14 |
| B18 | Emoji no texto não aparece | aceita | Vira figurinha. §6.2 |
| B19 | Dois avisos diferentes, e publicar sem borrão | aceita | Um texto só, o da §14; frase corrigida na §15 |
| C1, C2 | 1.0 feita sobre a 0.5, e `papo.py` | já resolvida | A versão que recebi já tinha a 0.6 e `resposta.py`; conferi as regras citadas, e todas estão aqui |
| C3 | A conta do tempo está errada no texto | aceita | O quadro é contado do começo do trecho (`tempo.py`). §3.1 |
| C4 | O plano B não corrige a volta | aceita | Refiz: 7 dos 43 casos erram mais de meio quadro, até 0,24 s. §3.2 |
| C5 | Outras branches mexem nos mesmos arquivos | parte | O coordenador junta uma de cada vez e confere os retratos depois; a lista dos arquivos em comum está na §2. Congelar o resto, não |
| C6 | Campos só na prosa | aceita | Bloco de tipos na §9.1. O dono continua T1, que copia antes de tudo |
| C7 | Arquivos entre as partes fora do contrato | aceita | §4.1 |
| C8 | Item incompleto e três nomes para a mesma regra | aceita | O item é o que o código devolveu, rodado. §8 |
| C10 | O motor falso não imita o de verdade | aceita | N‑B já acrescentou as funções; falta o teste que compara os dois. §15 |
| C11 | Ordem de junção circular | aceita | Pronto do pacote separado do da junção; aceite no passo 7. §15 |
| C14 | A mesma palavra com listas diferentes | aceita | §9.4 |
| C15 | Rotas sem formato | aceita | Tabela da §9 completa, sem mandar ler `mapas/ia.md` |
| C16 | "Não é dado pessoal" sem decisão | já resolvida | §16 (1), já em `ops.py` |
| C17 | Arquivos com dois donos e sem dono | aceita | §2 e §15; `Layout.tsx` é de T2 |
| C18 | Critérios que não dá para conferir | parte | Números na §15. Em vez de SSIM, a medida que o teste do motor já usa (diferença média por quadro) |
| C20 | Números que se contradizem | aceita | `minimo_s` 0,4; tabela de unidades na §4; "todos os casos" no lugar de contagens |

**Do que os três disseram que faltava:** entraram o disco por hora de vídeo e a placa de vídeo que cai (§8.3), a versão curta (§8.7), sem internet, arrastar arquivo, vídeo já postado e HEVC (§14), o caminho até o post (§12), limite das sugestões (§14), quem espera quem no PC fraco (§15), voltar à versão anterior (§4.1), quem
muda o contrato (topo), `ctx.energia` e `opcoes_canal`, e o JSON de `varios` (§7). **Ficaram de fora:** desligar a aba à distância se der problema (o caminho é publicar outra versão, como sempre) e o tamanho que os arquivos novos somam ao pacote, que só dá para medir na hora de publicar.
