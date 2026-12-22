# Destaq Cut — contrato de construção (versão 1.0, 22/12/2026)

> **A 1.0 é a 0.6 inteira com acréscimos, marcados (1.0).** Nenhum nome de operação, campo, rota ou função mudou, nem o número das seções (o
> código cita "contrato, seção 7"). O que cada equipe faz agora está na §17; o que foi decidido, na §16. Os acréscimos foram conferidos em
> 22/12 lendo ou rodando o código das quatro equipes ("provado" = rodei os dois lados juntos). Três críticos ainda estão lendo este texto: o
> que eles acharem entra como 1.1, sem trocar nome de nada.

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

**Por quê (1.0).** Quadros-chave: o zoom que fica e a rampa cobrem os pedidos reais. Tirar fundo e achar cena pela imagem: modelo pesado para PC
sem placa de vídeo. Tradução: nenhuma opção grátis medida. Dividir em partes: o projeto tem um vídeo pronto só (`E1`). Gravador separado: exige
sincronizar; a narração (§8.1) cobre o uso comum. IA local: 0 de 22 no teste de 13/12. Também ficam: copiar o projeto inteiro e **editar no
celular** (é o app Android de `docs/CELULAR.md`, com este Python puro e esta tela; aqui ele só manda vídeo pelo QR).

## 2. Equipes e donos de arquivo

Só o dono mexe no arquivo. Precisa de uma linha em arquivo dos outros? Ponha no relatório de entrega (arquivo, lugar,
linha), ou faça a mudança mínima, marcada com `# destaq:`, e avise.

| Equipe | Onde | É dona de |
|---|---|---|
| **núcleo** (sessão coordenadora) | branch principal | `cortes_app/destaq/{__init__,projeto,ops,preparo,conversa,destaq_api,celular_api}.py`, `origem.py`, `pipeline.py`, `servidor.py`, `limpeza.py`, `disco.py`, `fila.py`, `config.py`, `docs/API.md`, este contrato |
| **motor** (imagem, tempo e legenda) | `claude/destaq-cut-motor` | `renderizar.py`, `editor_render.py`, `legendas.py`, `numeros.py`, `valores.py`, `pausas.py`, `copia_leve.py`, `placas.py`, `rostos.py`, `cenas.py`, `animacoes.py`; novos `cortes_app/destaq/{tempo,textos,base,janela,legenda_projeto}.py` |
| **chat** (chat, IA e som) | `claude/destaq-cut-chat` | novos `cortes_app/ia/*` e `cortes_app/destaq/{interprete,modo,resposta,vocabulario,ancoras,acervo,sugerir,ia,midia_item,bipe_narracao}.py`; `selecionar.py`, `critico.py`, `referencias.py`, `simulador.py`, `pedido.py`, `ditado.py`, `busca_fala.py`, `efeitos.py`, `extras_corte.py`, `musica_yt.py`, `memes.py`, `sfx.py`, `efeitos_prontos.py` |
| **tela** | `claude/destaq-cut-tela` | tudo em `web/src` para o Destaq Cut: `pages/DestaqCut.tsx`, `pages/destaq/*`, `lib/destaq/*`, `api/{destaq,tiposDestaq,destaqMock}.ts`, `components/AssAoVivo.tsx`, `lib/{libass,playerBase,moduloVazio}.ts`, e as mudanças de `Layout.tsx`, `App.tsx`, `index.css`, `index.html`, `vite.config.ts` |

**Arquivos que a 0.5 não listava (1.0).** `d/` = `cortes_app/destaq/`, `t/` = `tests/`.

| Equipe | Também é dona de |
|---|---|
| núcleo | `d/{conversa,conversa_ia,celular_api}.py`, `origem.py`, `celular.py`, `leve.py`, `transcrever.py`, `midia.py`, `previsao.py`, `noite_auto.py`, `agenda_dia.py`, `diagnostico.py`, `{fila,dia_a_dia,capitulos,curta,editor,narracao}_api.py`, `recursos/celular_receber.html`, `t/destaq_{motor_falso,encaixe}.py`, `t/dados/destaq/{ops.json,gerar_ops.py,encaixe.json.gz}` |
| motor | `d/{efeitos_projeto,midia_imagem,bipe_narracao}.py`, `t/{ensaio_seco,olhar_destaq}.py`, `t/dados/destaq/{tempo.json,gerar_tempo.py,igualdade.json.gz}` |
| chat | `d/{modo,resposta}.py`, `t/unit/destaq_medidor.py`, `t/dados/destaq/{frases,contextos}.json` |
| tela | `components/{LogoDestaq,CampoPedido,ui}.tsx`, `api/destaqMockAss.ts`, `tailwind.config.js`, `web/testes/destaq/*` |

**`conversa.py` é do núcleo.** O arquivo do chat com esse nome passou a se chamar **`resposta.py`** (`from . import resposta as K` em `interprete.py`).

O teste é de quem fez o que ele testa. O que da tela antiga precisa saber do projeto (Hoje, Prontos, Publicar, fila, limpeza, sininho) é do
núcleo, parte N‑D. Exceções dela já feitas e aceitas: uma linha em `busca_fala.py`, uma em `valores.py` e a lista de trabalhos de `Layout.tsx`.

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

**O que a 1.0 fixa no tempo**

- **Quadros por segundo:** `projeto.fps(proj, cfg)` (núcleo), a mesma conta do render: número em `cfg["fps_saida"]`; senão 60 se o vídeo do
  **primeiro** pedaço tem 50 ou mais; senão 30. A tela recebe em `projeto.fps` e chama `montarEdl(projeto, {fala, fps: projeto.fps})`; hoje conta sempre
  a 30 (medido: o mesmo projeto dá 20,267 s a 30 e 20,300 s a 60).
- **`falas` tem duas formas.** Lista `{"V1":[[ini,fim,"p",prob]]}`: `montar_tempo`, `ass_do_projeto`, `fazer_som` e `renderizar_janela` (vídeo sem a chave =
  ainda não ouvido). Ficha `{"V1":{"estado","ate_s","palavras","segmentos"}}`: `ctx`, `sugerir`, `ia.montar`, `gravar_emendas`, `renderizar_corte`.
  `projeto.falas` dá a ficha.
- `montar_tempo` aceita o projeto ou o `corte`, com o mesmo resultado (conferido).
- **Palavra riscada:** sai a faixa `emenda` do risco, se houver (§4.1); senão, a borda da palavra (`tempo.faixa_do_risco`).
- **Pausas:** folga de 0,15 s depois da fala e 0,20 antes da próxima; vídeo com menos de 3 palavras não tem pausa; silêncio do começo e do fim
  conta; `minimo_s` nunca vale menos de 0,4; miolo menor que 0,3 s não acelera; vale a **última** exceção que cobre metade da faixa menor.
- **Velocidade:** acima de 4x, sem som; rampa em 3 degraus; sobra menor que `max(2, ceil(0,06*fps))` quadros sai junto com o corte.
- **Hoje a tela passa os 80 casos de `ops.json` e 26 dos 43 de `tempo.json`**, que não está na branch dela (`node testes/destaq/tempo.mjs`). Portão da
  junção: todos. Plano B: `/ops` e `/estado` mandam `tempo` ao lado de `projeto` e a tela usa `montarEdl(p, {tempo})`, que já aceita.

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
 "desfoques":[],"placas_ignoradas":[],"dados_ignorados":[],"enquadramento":{"V1":{"modo":"auto"}},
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

### 4.1 Quem escreve, limites e versões (1.0)

| Arquivo | Quem escreve |
|---|---|
| `destaq.json`, `.bak`, `destaq/ops.jsonl` | só `projeto.fazer` e `projeto.mudar` |
| `lote.json` | só `pipeline.mudar_lote` (nasce em `projeto.criar`) |
| `plano.json` | a edição, só `projeto.compilar`, ao gerar; título, descrição, hashtags, horário, capa e `postado_em` ficam como a geração e Publicar deixaram |
| `status.json` | só a geração; parado = `"editando"` |
| `destaq/preparo.json`, `janela.json` | só `preparo.py` |

- **Limites:** 400 itens por lista, 500 pedidos (os mais velhos feitos à mão perdem o Desfazer primeiro). No vídeo: 400 textos, 600 efeitos, 80
  imagens; passou, avisa. Com 500 pedidos, `projeto` pesa 200 KB (medido).
- **`rev_gerada`** = `rev` do vídeo pronto. Mudança que não aparece no vídeo (o nome) leva os dois juntos: a tela não pede para gerar à toa.
- **Versão:** `versao: 1`. Campo novo opcional não muda o número: `ops.completar` põe o que falta. Dado que mude de forma: `versao: 2`, uma função
  `_de_1_para_2` em `ops.py`, chamada por `projeto.ler`, e o arquivo antigo em `destaq/destaq.v1.json`. Projeto de versão maior que a do app: 409
  "Este projeto foi feito num Destaq mais novo. Atualize o app para abrir.", sem gravar nada.

**Campos novos, todos opcionais:**

| Campo | Quem põe | Para quê |
|---|---|---|
| `riscos[].emenda` `[ini,fim]` | N‑A, com `pausas.gravar_emendas`, **fora** do pedido da tela (medido: ~0,2 s por palavra) | tela, legenda e vídeo cortam no mesmo ponto quieto |
| `itens[].pos.{x_pct,y_pct,larg_pct}` com `modo:"auto"` | N‑A, ao pôr ou ao voltar para `auto`, uma vez, com `midia_item.lugar` (rostos do enquadramento gravado; caixas dos `textos` de `ass_do_projeto`) | a tela usa números fixos (`previa/lugar.ts`) e o motor calcula na hora: o meme muda de lugar no vídeo pronto. `lugar` já respeita x e y prontos |
| `itens[].modo`, `itens[].tela_cheia` | `projeto.publico`, só para a tela (`modo` de `midia_item.info_midia`: `cartao, alfa, screen, multiply, lumakey, colorkey…`) | hoje fogo e fumaça entram na prévia como um cartão com fundo: usar o quadro inteiro e `mix-blend-mode` (`screen` também para `lumakey`; `colorkey`, só em "Ver este momento") |
| `fps`, `itens[].ganho_db`, `musicas[].ganho_previa` | `projeto.publico` (null = ainda não medido) | §3 e §9 |
| `desfoques[].quadro` `{x,y,w,h}` | campo opcional novo em `desfoque.inserir` (`ops.py`); N‑C preenche (§8.3) | a tela desenha o desfoque à mão |
| `regras[].sempre` | `projeto.publico` | a regra vale nos projetos novos (§7.3) |

### 4.2 API do núcleo (1.0)

```python
# destaq/projeto.py   erros: ErroProjeto (409 ou o código dado), Falta 404, Ocupado e SemEspaco 503, Estragado e Recusado 409
criar(arquivos, links, nome="", formato="vertical", canal="") -> str     acrescentar(lote, arquivos, links=(), antes_de=None, uid="") -> dict
ler(lote) -> dict      rev(lote) -> int      listar() -> list      resumo(lote) -> dict      publico(lote, proj=None) -> dict
fazer(lote, funcao, **args) -> dict     # funcao do ops.py -> {"projeto","rev","pedido","pendencia","recusadas","avisos"}
mudar(lote, f, subir=False) -> dict     # mudança do próprio app; f rápida, sem ler som nem vídeo
falas(lote, proj=None)   infos(lote, proj=None)   fps(proj, cfg=None)   tempo(lote, proj=None)   videos(lote)   mudar_video(lote, vid, **campos)
item(proj, dados, falas=None) -> dict   # pura: o plano.edicao da seção 8; com falas, já traz `ocultar` (§8.4)
corte(lote, proj=None) -> dict          # item + emendas, base do preparo, narração protegida e bipes
compilar(lote, qualidade=None) -> dict   gerou(lote, rev)   em_uso(proj) -> set   sumidos(lote, proj=None, so_em_uso=True) -> list
guardar_arquivo(lote, caminho, nome="")   religar(lote, vid, caminho)   apagar(lote)   restaurar(lote)   limpar_lixeira(dias=30)   citados(lote)
# destaq/preparo.py
garantir(lote)   publico(lote) -> dict   bases(lote, trechos=None, parcial=False, com_placas=True) -> dict   refazer_video(lote, vid)
caminho(lote, vid, qual, nome="") -> Path | None   cancelar(lote, oque="preparo") -> bool   ativo() -> bool   pedir_janela(lote, em, dur=10.0) -> int
janela(lote) -> dict | None   narracoes(lote, esperar=False)   narracao(lote, ref)   fala_da_narracao(lote, ref)
# destaq/conversa.py   responder(lote, corpo)   responder_cartao(lote, pid, opcao, texto="", uid="", corpo=None)   ouviu(lote) -> int   sugerir(lote, uid="")
# destaq/conversa_ia.py  estimar(lote, corpo)   pedir(lote, corpo)   ver(pedido)   cancelar(pedido)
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
| `dado.ignorar` (1.0) | `video, inicio, fim` ("não é dado pessoal": aquele bipe sai) | sempre |
| `enquadramento.definir` | `video, modo: auto|rosto|duplo|cinema` | não |
| `formato.definir` | `formato: vertical|horizontal` | sempre |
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

### 6.2 Limites, efeito e volta (1.0)

Campos e faixas saem de `OPS`. Toda operação grava a inversa em `pedidos[].inversas` (operações internas, que nunca passam pela rota). O Desfazer
funciona em qualquer ordem; sem nada para desfazer, 409.

| Família | Limites | Efeito | Desfazer devolve |
|---|---|---|---|
| `texto.*` | 160 letras, 4 linhas; tamanho 40 a 250 | item; emoji não é desenhado: o núcleo avisa ao pôr | o item de antes |
| `efeito.*` | zoom 0,3 a 4 s, tremor 0,2 a 3, congelar 0,3 a 5, velocidade desde 0,4 (0,25x a 16x), replay 0,5 a 6 (até 4 vezes), transição 0,1 a 0,5, raiva 0,4 a 4, continua 1,5 a 8 (`texto` até 40 letras) | item; no limite, para e avisa | idem |
| `midia.*` | volume −60 a 12 dB | item; o que não baixou nasce `esperando` | idem |
| `item.*` | mover para um momento cortado é recusado | troca o lugar, liga, copia | lugar inteiro ou nada |
| `trecho.*`, `fala.*` | pedaço de 0,1 s ou mais | corta, devolve, divide; os itens do pedaço ficam guardados | pedaço, ordem e itens |
| `pausas.definir`, `pausa.mudar` | 1,5x a 8x; `minimo_s` 0,3 a 10 | regra e exceção | a regra de antes |
| `volume.definir`, `legenda.*` | −60 a 12 dB; fala 60 letras | apara o antigo e vale por cima | o que havia ali |
| `musica.*` | `ajuste` −50 a 100 | por pedaço ou inteira | a música de antes |
| `regra.*`, `formato`, `enquadramento`, `renomear` | §6; nome 80 letras | vale para o projeto todo | o valor de antes |
| `desfoque.*`, `placa.ignorar` | área de 0 a 1 | borra; ou solta **aquela** placa | a área |
| `dado.ignorar` | até 15 s de fala | solta **aquele** bipe de dado pessoal, no som e na legenda | o bipe |

**Um envio = um `uid` = um pedido na lista.** Envios seguidos com o mesmo `grupo` em `registrar` viram **um** pedido (setas, arrasto). Por isso, em "Sugerir pra
mim", `grupo` vai só dentro da operação e cada ideia leva `uid` `"{uid}:{k}"`: com ele no `registrar`, 2 ideias viram 1 linha (provado).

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

### 7.1 Como o app decide sem IA (1.0)

Ordem em `POST /chat`: envio repetido → a frase responde a última pergunta aberta? (`interprete.responder_pendencia(resposta_pendente, texto, ctx)` → `{"opcao"}`,
só se nenhum pedido entrou depois dela: "sim", "a segunda" valem como o botão) → `interpretar`.

| Certeza | Resposta |
|---|---|
| ação, coisa e momento claros; a fala aparece **uma** vez | `aplicado` |
| o app ainda está ouvindo; ou vale em mais de 12 lugares; ou soma mais de 20 s de corte; ou apaga mais de 3 itens | `confirmar` |
| a fala aparece várias vezes, sem "toda vez" | `escolher`, até 40 opções |
| falta um pedaço | `completar` |
| negação, dúvida, pergunta ("não corta nada") | `info`: nunca muda o vídeo |

**`todas`:** com `todas:true`, `ops` traz as operações de **todas** as vezes e a opção `todas` aplica `ops` (sem `ops`, a soma das opções). Hoje uma palavra dita 70 vezes
dá 40 opções, e "Em todas" põe 40, calado (provado). Se há mais vezes que opções, a `pergunta` diz quantas são.

### 7.2 Botões (1.0)

`botoes` pode vir em **qualquer** tipo. Esta é a lista fechada (`pages/destaq/chat/acoes.tsx`); id fora dela é erro no teste do chat, porque a tela o esconde.

| `id` | O que a tela faz |
|---|---|
| `exemplo:<frase>` | põe a frase no campo, sem mandar (o intérprete manda `exemplo` com a frase no `rotulo`; `conversa.para_tela` converte) |
| `aplicar`, `nao`, `aqui` | `/chat/{p}` (`aqui` vira `aqui:<vídeo>:<segundo>` da agulha) |
| `desfazer`, `refazer` | a rota; com `n`, aquele pedido; com `quantos`, tantas vezes (**falta na tela**: "Desfazer os 3" desfaz 1) |
| `limpar_pedidos`, `apagar_projeto` | pergunta e desfaz um por um; pergunta e `DELETE` |
| `gerar`, `ver`, `sugerir`, `publicar`, `ia` | abre Gerar; `/janela`; `/sugerir`; Publicar; cartão do custo (§13) |
| `nao_e_placa` | toque na prévia → `placa.ignorar` com `ponto_no_quadro` |
| `nao_e_dado` | pergunta e manda `dado.ignorar` da palavra da agulha (só pela mão; §6) |
| `palavra`, `riscar`, `pausas` | aba Fala |
| `texto`, `zoom`, `duplicar` | põe na agulha e abre Ajustar; `duplicar` copia o item escolhido |
| `voz_alta` | `volume.definir` +6 dB onde a pessoa não mexeu |
| `musica`, `enviar`, `adicionar_video` | Colocar › Música; Do meu PC; mais vídeos |
| `borrar` | arrasta uma caixa na prévia → `desfoque.inserir` com `area_no_quadro` (última onda) |
| `exemplos` | mostra as frases de exemplo do chat vazio (**falta na tela**) |

### 7.3 "Sempre" (1.0)

Decisão da dona: "sempre" vale em **todo projeto novo** do canal, e o app pergunta **uma vez** por regra se vale também nos cortes automáticos. Hoje vale só no
projeto aberto.

- Resposta `aplicado` com `regra` → N‑C guarda `config["destaq_regras"][canal][chave] = {"valor","frase","nos_cortes","projeto","n","antes"}` e
  `projeto.criar` aplica nos novos. Desfazer aquele pedido devolve o `antes`. Se `nos_cortes` já tem resposta, a regra volta com `pergunta_cortes:false`.
- [Sim] manda `regra.definir` com `nos_cortes:true`: N‑C grava a aparência **inteira** do canal (`config.aparencia` com a mudança por cima; gravar só a chave faria o
  canal perder o estilo geral) em `aparencia_canais[canal]`; `legenda.hora` e `legenda.numeros` viram `hora_algarismo` do canal. Não se pergunta para `ligada`,
  `caixa_alta` e `fundo`: os cortes não sabem fazer.
- Textos: "Guardei: vale em todo vídeo novo do Destaq Cut. Quer que valha também nos cortes automáticos?" [Sim] [Só no Destaq Cut]. Na lista, a regra com `sempre`
  mostra "em todo vídeo novo"; tirar pergunta [Só deste vídeo] (`regra.apagar`) ou [De todos os novos] (`DELETE /api/destaq/regras/{chave}?canal=`).

### 7.4 Frases de teste (1.0)

`tests/dados/destaq/frases.json`: `[{"id","grupo","contexto","frase","muda"?,"tipo":[…],"ops"?:[{"op","campos","perto":{"video","inicio","folga"}}],"mais_ops"?,
"nunca"?:[…],"botoes"?,"min_opcoes"?,"partes"?,"regra"?,"porque"}]`; `contextos.json` traz os vídeos, a fala e a agulha de cada cena.
`python3 tests/unit/destaq_medidor.py medir` dá 300 de 300, nenhuma perigosa. Portão: **90 % de acerto e zero corte perigoso num lote novo de 100 frases**,
escrito por quem não viu o intérprete; as que falharem entram no conjunto.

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

### 8.2 O que mudou em cada arquivo do app (1.0)

| Arquivo | Muda só com `manter_tudo` (ou com o campo novo) |
|---|---|
| `renderizar.py` | `renderizar_corte` desliga o automático (`MANTER_CORTE`, `MANTER_CFG`, `MANTER_APARENCIA`); `_trechos_manter`, `_planos_manter` e `_fechar_pedacos` seguem o `tempo.py`; emenda de 2 ms; recorte gravado (`base.planos_gravados`); legenda por `legenda_projeto.escrever`; memes por `midia_imagem.aplicar`; sons por `midia_item.por_som` ou `som_depois` |
| `editor_render.py` | `_edicoes_do_render` (sem o teto de 40), `_janela` por `trecho`, `areas_borrar` com as placas gravadas, `pecas_do_projeto` e `_montar_em_blocos` (10 passadas por vez: a memória não cresce com o vídeo) |
| `legendas.py`, `numeros.py` | `gerar_ass(textos=, esconder=, esticar=)`; hora, número, dinheiro, maiúscula e fundo por regra |
| `pausas.py` | `gravar_emendas`, `ponto_quieto` |
| `pipeline.py` (núcleo) | `renderizar` num projeto usa `_abrir_projeto` (espera a fala, recompila, só vídeos em uso); sem série nem capítulo; `cfg_do_lote` põe `_projeto`; `serie_do_lote` e `analisar` saem cedo |

**Lote antigo igual:** os retratos `igualdade.json.gz` (o que o motor decidia no commit `82f0b42`) e `encaixe.json.gz` (lotes, filas e rotas) são conferidos em toda
junção; retrato novo, só com o motivo no commit.

### 8.3 Preparo e motor: quem junta e quem decide é o motor (1.0)

`base.py` e `janela.py` chegaram em `87c8ebb`, com mais funções: `dividir(dur)`, `juntar_enquadramento(partes)`, `juntar_placas(partes)`, `assinatura(video, de, ate,
corte, cfg)`, `assinatura_som(video, corte, cfg)`, `placa_no_ponto(base_do_video, video, s, x, y, info, formato, copia=0)`, `class Cancelado`. O que o preparo grava hoje
não serve para elas. **Provado** (a 5ª e a 7ª linhas, só lendo o código):

| Hoje | Efeito | Regra |
|---|---|---|
| `preparo._juntar_enquadro` guarda só listas e perde `versao, tam, w, h` | janela e vídeo final recusam a base e analisam de novo: lento, e o recorte pode sair diferente | guardar cada pedaço cru; `bases()` devolve `juntar_enquadramento` de **todos** os já olhados (`trechos` só diz se bastam) |
| `preparo._juntar_placas` renumera por pedaço | a placa que cruza a divisa vira duas, e "Não é placa" solta metade | `juntar_placas`, também de todos |
| `_janelas` engole sobra de 5 s; `dividir`, de 10 s | 127 s dão 3 pedaços num lado e 2 no outro | `base.dividir` |
| o pedaço é pedido com a base só dele | `fazer_pedaco` analisa o vídeo **inteiro** antes do primeiro pedaço | duas voltas (abaixo) |
| `bases()` não traz `partes` nem `som`; `projeto._corte` copia só enquadramento e placas | "Ver este momento" refaz tudo do original | levar as cinco chaves |
| `item()` não leva o enquadramento de cada vídeo | "rosto" só no V1, com dois vídeos, chega como `auto` (`base.modo_do_video`) | `corte["enquadramento"] = proj["enquadramento"]` |
| o preparo monta o item sem a fala | o som da prévia toca o telefone que o vídeo cala | `projeto.item(proj, dados, projeto.falas(lote))` |

```json
"base":{"V1":{"enquadramento":{},"placas":[],"outras_vozes":[],"partes":[{"de":0,"ate":60,"arquivo":"<caminho completo>"}],"som":"<caminho completo>"}}
```

**Duas voltas.** 1ª, por pedaço, na ordem da linha do tempo: `enquadrar`, `achar_placas` e `fazer_pedaco(…, dict(corte, desfoques=[]), …, janela=True)` com a base só daquele
pedaço: não analisa o resto. 2ª, com o vídeo todo olhado: junta e refaz só o pedaço cuja `assinatura` mudou (provado: o que não mudou é reaproveitado). O som segue
`assinatura_som`, com `corte["falas"]` em lista.

**Desfoque à mão:** não entra na base, de propósito: a tela desenha por cima (hoje não desenha). Pela rota, `desfoque.inserir` aceita `{"video","inicio","fim","motivo",
"area_no_quadro":{"x","y","w","h"}}`, em fração do quadro do **projeto**; N‑C converte com `base.area_na_origem(base_do_video, s, area, info, formato)` (função nova do motor; a
conta já existe em `base._para_a_origem`) e guarda também `quadro` para a prévia.

**Falta no motor:** `original_size` (1080x1920 ou 1920x1080) no filtro `ass` e `YCbCr Matrix: TV.709` no cabeçalho do `.ass`, para prévia e vídeo terem a mesma cor e
escala; `continua.texto` (o letreiro é sempre "To be continued"); `prefixo_dinheiro` valer no corte automático quando a pessoa disse [Sim] no "sempre".

### 8.4 Dado pessoal (1.0)

Telefone, endereço, CEP, CPF e placa falados saem com bipe e `•••` na legenda, sempre, mesmo com o bipe de palavrão desligado. N‑A já faz isso em `item()`. Faltam: o som da prévia (quadro acima); a **narração** (`bipe_narracao.faixas` só cobre palavrão, e `_dados_pessoais` só olha vídeos);
`protecoes` com `{"id":"dados","ligada":true}` (N‑C ainda não manda); e `/fala` com `protegidas:[{"inicio","fim","motivo"}]`, para o painel marcar a palavra.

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
- **428** de `/ia`: `{"detail":"frase"}` com os campos da estimativa (`usd`, `usd_max`, `texto`…) ao lado de `detail`.
- Enquanto a base não chega, a prévia toca o **original com o som dele**, com um aviso só, que cobre as duas proteções ligadas no canal:
  "Prévia provisória: a placa e o palavrão ainda aparecem aqui; no vídeo pronto saem protegidos". É só na tela de quem edita.
- `borrar` à mão é **arrastar uma caixa** (§8.3), não um toque. É a saída de quem vê uma placa que o app não achou: entra na 1ª versão, na
  última onda. Até lá o botão continua escondido.

`preparo`: `{"V1":{"arquivo":"ok","onda":"ok","fala":{"estado":"fazendo","ate_s":620},"placas":{…},"base":{"estado":"fazendo","partes":[{"de":0,"ate":60,"url":"…"}],"url":null},"original":{"url":"…"}}}`.
**A base vem só em partes** de ~60 s (`url` fica sempre null; `estado:"ok"` quando `partes` cobre o vídeo inteiro) e o som num
arquivo só. Refazer uma parte ("Não é placa") cria um arquivo com **outro nome**: a `url` da parte muda e a antiga continua
abrindo por alguns minutos.
Enquanto a base não chega, o player toca o **original**, com o aviso (chave `previa_original`, ligada). Se o navegador não tocar o original (HEVC), toca os pedaços da base que houver.

Erros: `{"detail":"frase em português que a pessoa entende"}`. Mudança que chega com `rev_base` velha **não** é erro: aplica
o que ainda tem alvo e devolve o resto em `recusadas`.

### 9.1 O que a 1.0 acrescenta às rotas

| Rota | Acréscimo |
|---|---|
| `/ops`, `/desfazer`, `/refazer`, `/chat`, `/chat/{p}` | `voltar_em_s` (número, opcional): o app ainda vai terminar algo sozinho (emenda, volume, lugar do meme); a tela pergunta `/estado` **uma vez** depois disso |
| `GET /{id}/legenda.ass` | sempre a versão de agora (`rev` só evita a do navegador); `text/plain; charset=utf-8` |
| `/midia/{video}/{base,som,tira}` | `?nome=` do arquivo, como veio em `preparo`; `tira` traz `colunas` |
| `GET /{id}/janela/{geracao}` | o trechinho pronto (206) |
| `GET /{id}/gerar` | `avisos`: meme faltando, vídeo sumido ou por ouvir, pedido sem resposta e os `avisos` de `ass_do_projeto` |
| `/ia/estimar` | `{"usd","usd_max","texto","modelo","envio","aviso"}` (`texto` e `envio` são `custo` e `vai_sair` de `ia.estimar`); o 428 de `/ia` traz os mesmos ao lado de `detail` |
| `POST /api/escolher_videos` | cada arquivo pode trazer `gravado_em, dur, vertical, miniatura_url` |
| `DELETE /api/destaq/regras/{chave}?canal=` | tira o "sempre" dos projetos novos |
| `preparo` | também o que está chegando (id `N…`, com `nome` e `progresso`) e cada narração (id do item) |

`servidor.py` declara `.wasm` e `.js` em `mimetypes`: no Windows o tipo vem do registro, e a legenda ao vivo pode não abrir.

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
| 503 | ocupado ou disco cheio | "O projeto está ocupado agora. Tente de novo em alguns segundos." | **mantém na fila** e repete. Hoje `controle.ts` descarta tudo que não é "sem resposta": a mudança some |

### 9.3 O que é perguntado de tempos em tempos

- `/estado?rev=`: 1 s, só enquanto algo trabalha em `preparo`, `render` ou `janela` ou há item `esperando`; e ao voltar o foco. Responde em menos de 50 ms com 500 pedidos.
- `GET /api/destaq`: 3 s, enquanto algum projeto prepara, está na fila ou gera. `/ia/{pedido}` e `/celular/{id}`: 1 s, com o cartão aberto.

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
10. (1.0) Nada que mude o vídeo sai de resposta que não seja `aplicado` ou de um cartão confirmado.
11. (1.0) Prévia e vídeo pronto usam o mesmo número. Diferença aceita: só a lista da §14.
12. (1.0) Nada demorado (ler som, `ffprobe`, rede) dentro de um pedido da tela: responde com `null` e termina à parte.

## 12. Aceite

Com vídeos sintéticos que imitam um dia de trabalho (celular em pé, câmera deitada em 4K e um arquivo sem fala): as 15
cenas de `mapas/premissas.md` (e), com PC de 4 núcleos e sem placa de vídeo.

### 12.1 Roteiro de ponta a ponta com vídeo sintético (1.0)

`tests/api/test_destaq_aceite.py`: rotas de verdade, motor de mentira, fala inventada, até 1 min. `tests/lento/test_destaq_aceite_video.py`: o mesmo com o FFmpeg. Os
números saíram de `ops`, `tempo` e `interprete`, rodando o roteiro sem rotas.

Vídeos (`testsrc2`, com tom onde há fala): **V1** em pé 1080×1920, 30 qps, 20 s, uma palavra a cada 0,5 s desde 1,0: "hoje eu fiz trezentos reais caraca mano bora de novo",
e desde 12,0 "agora acabou porra"; **V2** deitado, 60 qps, 40 s: "me liga no 11 98765-4321 amanhã bora", e desde 30,0 "mano bora embora"; **V3** 5 s, sem som.

| Passo | Resultado esperado |
|---|---|
| `POST /api/destaq` com os três | 3 pedaços, 65,0 s, `fps` 30, `rev` 0; nada copiado |
| `trecho.cortar` V1 7 a 11 | 61,0 s |
| `fala.riscar` "caraca" (3,5 a 3,95), sem emenda | 60,567 s; com emenda, ± 0,2 s |
| chat "quando eu falar trezentos escreve META BATIDA" | `aplicado`, texto em 2,5 s, com 2,5 s no vídeo pronto |
| "deixa a grana sempre verde com R$" | `aplicado` com `regra`; a legenda mostra "R$ 300"; projeto novo do canal já nasce com a regra |
| "quando eu falar bora dá um zoom" | `escolher` com 3 opções; "o1" põe em 4,5 s |
| "tira o borrão da placa" | `protegido`; `rev` não muda |
| "acelera de 0:20 a 0:26 em 2x" | 57,567 s |
| "escreve 180 °C aqui" com a agulha em V3 | entra no vídeo sem fala, sem aviso de erro |
| "corta tudo do segundo vídeo" → `nao` | `confirmar` (40 s); nada muda |
| "quando eu falar abacaxi bota um texto OI" → `aqui:V1:15` | `nao_achei`; depois entra em 15 s com o mesmo `n` |
| um envio repetido | mesmo `rev`, mesmo `n` |
| `/gerar`, e `legenda.cor` no meio | sai com a cor antiga; `rev_gerada` < `rev`; a tela oferece gerar de novo |
| o arquivo | 1080×1920, 30 qps, dura `total_final` ± 1 quadro; mudo no pedaço cortado; 1 kHz no palavrão e no telefone; telefone fora da legenda; imagem diferente da original onde há texto |
| "Ver este momento" em 2,5 s | a mesma imagem do vídeo pronto, em 540p |
| desfazer até o 409 | 65,0 s; trechos, itens, riscos e regras iguais aos do começo |
| `DELETE` e `restaurar` | some da lista; volta inteiro |

Depois: igualdade (§8.2), `tests/unit tests/api`, `node testes/destaq/*.mjs`, `tests/olhar_destaq.py` com os olhos e as 15 cenas de `mapas/premissas.md`. Windows, Edge, placa
de vídeo e celular de verdade ficam para o primeiro uso no PC.

## 13. A IA paga no chat (1.0)

Entra só quando o intérprete não entende **e** a pessoa vê o preço e toca em [Pedir]. Antes disso nada sai do PC.

```python
# cortes_app/destaq/ia.py  (chat)
montar(proj, pedido, agulha=None, alcance="", *, falas, tempo, selecionado, etiquetas, nomes) -> Envio    # "perto" (24 falas) ou "video"
estimar(cfg, envio) -> dict                          # sem rede: §9.1
pedir(cfg, envio, cancelar=None) -> ia.Resposta      # levanta ErroIA ou SemIA
validar(resp, envio, proj, buscar_acervo=None) -> Resultado        responder(resultado, envio) -> resposta do chat (§7)
# cortes_app/ia: chamar(cfg, sistema, pedido, schema, *, max_tokens, limite_s, cancelar, esforco, modelo, provedor, origem) -> Resposta
```

- **O que sai:** `{"pedido","tempos","agulha":"F14","regras","etiquetas","itens","falas":{"F13":"o cara do posto…"}}`. Telefone, endereço, placa e nome conhecido viram
  `DADO1`. Nunca saem caminho, nome de arquivo, canal, imagem nem som. "Ver o que vai" mostra `envio`, o texto exato.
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
| custo, com 24 falas | US$ 0,0006 (no máximo 0,0012); Sonnet 0,012 (0,024); Opus 0,024 (0,048) |
| teto do mês | gasto mais a estimativa máxima, **antes** de chamar (`ia.uso`); passou, não chama |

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
  largura: 'pc' | 'medio' | 'celular'; foco: boolean; linhaAberta: boolean; abrirLinha(v: boolean): void
  agulha(): { video: string; s: number; trecho: string } | null; irPara(video: string, s: number, o?: { tocar?: boolean; antes?: number }): void
  escreverNoChat(texto: string): void; momento: boolean; verMomento(): void; fecharMomento(): void
}
BarraTopo()  FaixaEstado()  Previa()  LinhaFaixas()  Chat()  OQueEuPedi()  PainelFala()  PainelItem()  Colocar()  BotaoGerar()  AcrescentarVideos()   // sem props
MiniLinha({ aberta: boolean, alternar(): void })     NovoProjeto({ voltar(): void })     DoCelular({ c: Celular })     DoMeuPc({ rotulo?, dedo?, trazer(x: OpcaoAcervo): void })
AjusteItem({ item: Item })   AjusteTrecho({ t: Trecho })   AjusteMusica({ m: MusicaProj })   Opcoes({ opcoes: OpcaoChat[], escolher(id: string): void, acao: string })
PedidoIA({ frase, agulha, selecionado, fechar(), acabou() })     useAcoes({ responderAqui? }): (b: BotaoChat) => Acao | null          // os botões da §7.2
AssAoVivo({ ass, tempo, largura, altura, fontes, aoQuadro?, aoFalhar?, aoAbrir?, className? })     usePlayerBase(pedacos: PedacoBase[])
MarcarArea({ rotulo: string, pronto(a: { x: number; y: number; w: number; h: number }): void, cancelar(): void })      // novo: "borrar"; 0 a 1 do quadro do projeto
CamadaDesfoque({ p: PlayerEditor })                                                                                    // novo: desenha desfoques[].quadro
```

**Layout** (`destaq.css`; medidas pela conta do CSS, menu em ícones)

| Janela | Colunas | Linhas |
|---|---|---|
| 1366×768 | painel 300 · prévia · chat 340 | 44 · resto · 246 |
| 1920×1080 | 360 · prévia · 440 | 44 · resto · 300 |
| 1000 a 1279 | prévia · 360 com abas | igual |
| até 999 (390×844) | uma | 48 · prévia (24 % da altura no chat, 36 % nas outras) · aba · 56 de abas |

Nada rola para o lado; toque de 44 px; a divisória muda a altura da linha do tempo (150 px a 60 %).

**Atalhos:** espaço ou K toca; J e L ±5 s; ← → um quadro (Shift: 1 s); Home e End; S divide; Delete apaga; Ctrl+Z, Ctrl+Y ou Ctrl+Shift+Z; vírgula e ponto movem o item 0,1 s
(Shift: 1 s); colchetes põem começo e fim na agulha; F foco; Esc solta; ? mostra a lista. Não agem com a pessoa escrevendo.

**Estados e textos** (os de `mapas/tela.md` (f), mais estes)

| Estado | Texto |
|---|---|
| preparando, tocando o original | "Preparando a prévia: 42%. Já dá para pedir no chat." · "Aqui a placa ainda aparece; no vídeo pronto sai borrada." |
| prévia falhou | "Não consegui preparar a prévia." [Tentar de novo] "Dá para continuar pedindo e gerar o vídeo." |
| ocupado (503) | "O app está ocupado. Suas mudanças estão guardadas." |
| meme `erro` | "Não consegui baixar 'X'. O vídeo sai sem ele." [Tentar de novo] [Trocar] |
| depois de gerar | "Já existe um vídeo pronto, de antes das últimas mudanças." [Gerar de novo] |

**A prévia:** cortes, tempo, legenda, textos, volume e música são os de verdade. Aproximados, com os números de `efeitos_projeto.py` (`ZOOM` suave 0,07 — a tela usa 0,08 —, leve 0,12,
média 0,22, forte 0,35; `ENTRADA`, `TREMOR`): zoom, tremor, raiva, transição, desfoque à mão e rastro da pausa acelerada. Animação do app (seta, contador) hoje aparece como um cartão
com o exemplo: passa a vir no `/legenda.ass` (`ass_do_projeto(…, animacoes=True)`, com `animacoes.eventos`), e a tela não a desenha. "Ver este momento" é o vídeo de verdade.

**Mock** (`npm run dev:mock`): `api/destaqMock.ts` responde cada rota da §9 no formato de `tiposDestaq.ts` (`node testes/destaq/exemplo.mjs` confere). Cenários `?cenario=destaq-{vazio,
preparando,longo,erro,recusada,sem-ia,sumiu,limpo,horizontal,muitos}`; na 1.0, também `ocupado` (503 duas vezes). Rota mudou, o mock muda no mesmo commit.

## 15. Pacotes de trabalho e junção (1.0)

Cada arquivo tem um pacote só; o que cada um ainda deve está na §17. `pipeline.py` é de N‑D: N‑A e N‑B entregam **funções** dele, em commits que não tocam no resto.

| Pacote | Arquivos exclusivos | Usa, e o substituto até chegar | Pronto quando |
|---|---|---|---|
| **N‑A** projeto (núcleo) | `d/projeto.py`; em `pipeline.py`: `criar_lote, gravar_lote, mudar_lote, _pasta_nova`; `t/unit/test_destaq_projeto*.py` | `ops.py` (pronto); preparo por `_do_preparo` (ausente = segue sem) | luz cortada em cada passo não perde mudança respondida; dois processos em `fazer`; §4.1 |
| **N‑B** preparo (núcleo) | `d/preparo.py`, `leve.py`, `transcrever.py`; em `pipeline.py`: `main`, `baixar_link`, `copiar_do_cartao`; `t/destaq_motor_falso.py`, `t/unit/test_destaq_preparo*.py` | M1 (pronto) → motor falso nos testes rápidos | §8.3 com o motor **de verdade** num vídeo de 3 pedaços; 1º pedaço sem analisar o resto; cancelar não deixa FFmpeg; HEVC; disco cheio |
| **N‑C** conversa e rotas (núcleo) | `d/{conversa,conversa_ia,destaq_api}.py`, `config.py`, `diagnostico.py`, `t/unit/test_destaq_conversa*.py`, `t/api/test_destaq_{rotas,aceite}.py`, `t/lento/test_destaq_aceite_video.py` | N‑A e N‑B → imitador de `t/destaq_encaixe.py` e motor falso; C1 pronto | §12.1; §7.1 a 7.3; §9.1 a 9.3 |
| **N‑D** encaixe (núcleo) | `origem.py`, `servidor.py`, `pipeline.py`, `limpeza.py`, `disco.py`, `fila.py`, `midia.py`, `previsao.py`, `noite_auto.py`, `agenda_dia.py`, as `*_api.py` da §2, `docs/API.md`, o que da tela antiga muda (§2), `t/destaq_encaixe.py` | N‑A, N‑B → o imitador | `test_destaq_lote_comum_igual.py`; 409 nas rotas do plano |
| **N‑E** celular (núcleo) | `celular.py`, `d/celular_api.py`, `recursos/celular_receber.html`, `t/api/test_destaq_celular.py`, `web/testes/celular/` | nada | 4 GB em pedaços, com queda no meio; o envio de hoje igual |
| **M1** base, janela e imagem (motor) | `d/{base,janela,efeitos_projeto,midia_imagem}.py`, `renderizar.py`, `editor_render.py`, `placas.py`, `rostos.py`, `cenas.py`, `copia_leve.py` e testes | `corte` → o JSON da §8 | igualdade; janela igual ao vídeo pronto; `area_na_origem` acha de volta o ponto de `placa_no_ponto` |
| **M2** legenda, tempo e som protegido (motor) | `legendas.py`, `numeros.py`, `valores.py`, `pausas.py`, `animacoes.py`, `d/{legenda_projeto,textos,tempo,bipe_narracao}.py`, `tempo.json` | nada | igualdade; cor da legenda igual na prévia e no vídeo; narração com telefone sai com bipe |
| **C1** chat, IA e som (chat) | tudo que a §2 dá ao chat | `ctx` → `destaq_medidor.py` | §7.1, §7.2 e o portão da §7.4 |
| **T1** contas, fila e mock (tela) | `lib/destaq/*`, `api/{destaq,tiposDestaq,destaqMock,destaqMockAss}.ts`, `web/testes/destaq/{tempo,comum,exemplo}.mjs` | os JSON de casos | todos os casos de `tempo.json` e de `ops.json` (83 na 1.0); teste do 503 e do `voltar_em_s` |
| **T2** telas (tela) | `pages/DestaqCut.tsx`, `pages/destaq/**`, `components/{AssAoVivo,LogoDestaq,CampoPedido,ui,Layout}.tsx`, `lib/{libass,playerBase,moduloVazio}.ts`, `App.tsx`, `index.css`, os outros testes | T1 e as rotas → mock | §7.2, §7.3 e §14 nas três larguras |

`d/ops.py`, `ops.json` e este contrato: só o coordenador.

**Ordem da junção** (cada passo só começa com o anterior verde: `tests/unit tests/api`, igualdade, `npm run typecheck` e `node testes/destaq/*.mjs`):
1. M1 e M2. 2. N‑A e N‑B, com o teste da §8.3 contra o motor de verdade. 3. N‑C. 4. N‑D e N‑E. 5. C1. 6. T1, depois T2, agora contra o servidor de verdade. 7. §12.1 leve e lento.
8. Críticos (90 ou mais em cada área) e premissas. Nada é publicado com a prévia sem borrão ou sem bipe.

## 16. Decidido pelo coordenador (22/12)

1. **"Não é dado pessoal": sim**, operação `dado.ignorar` (§6), já em `ops.py`: guarda em `dados_ignorados`; `projeto.item` tira aquela faixa de `ocultar`. Hoje os
   cortes automáticos já deixam a pessoa tirar um bipe na revisão; o Destaq Cut não podia ser pior.
2. **Plano B do tempo (§3): ligado desde já no servidor.** `/ops`, `/chat` e `/estado` mandam `tempo` ao lado de `projeto`; a tela usa a conta dela
   enquanto a pessoa arrasta e troca pela do servidor quando a resposta chega. Os 43 casos continuam sendo o portão.
3. **Prévia com o original:** toca, com o aviso da §9, até a base ficar pronta (padrão combinado; a dona pode mudar).
4. **Nome de outra pessoa:** a mesma regra dos cortes de hoje, por canal (`ocultar_nomes`). Nada novo aqui.
5. **Cartão "Entendi: …"** (§7, Certeza): é o `confirmar`. No portão da §7.4, cartão com a proposta certa conta como acerto; mudar o vídeo errado sem
   perguntar, nunca pode acontecer.

**Não conferido:** Windows, Edge, placa de vídeo e celular de verdade; velocidade da prévia num vídeo longo em 4K; N‑E; as partes do núcleo ainda mudam (li os commits citados e rodei só
as provas deste texto); preços vindos de `mapas/ia.md` e `ia/uso.py`.

## 17. O que mudou da 0.5 para a 1.0

**Núcleo**
- **N‑B e N‑A: o quadro da §8.3 inteiro**, com as duas voltas. É o mais urgente: sem ele a base leve não é aproveitada, e a prévia e o vídeo podem sair diferentes.
- N‑A: lugar do meme em `auto`, `itens[].modo` e `tela_cheia` (§4.1).
- N‑C: "sempre" (§7.3) com a rota de apagar; `voltar_em_s`; `protecoes.dados` e `/fala.protegidas`; `area_no_quadro` no desfoque; "Em todas" por `ops`; roteiro de aceite (§12.1).
- N‑D: `mimetypes`; 500 sem "Erro interno".

**Motor**
- `area_na_origem`; `original_size` e `TV.709`; `continua.texto`; animações no `.ass` da prévia; `prefixo_dinheiro` no corte comum; dados pessoais na narração.
- `tempo.py` não muda: as contas estão escritas na §3.

**Chat**
- **`conversa.py` vira `resposta.py` (§2)**: sem isso a junção quebra o app.
- `escolher` com `todas` traz `ops` de todas as vezes; só botões da §7.2; lote novo de 100 frases escrito por quem não viu o intérprete.

**Tela**
- Fechar os 43 casos do tempo com `projeto.fps` e `emenda`; 503 fica na fila; `voltar_em_s`.
- Meme no lugar que veio do app; `modo` e `tela_cheia`; desfoque à mão (`MarcarArea`, `CamadaDesfoque`); `n` e `quantos` no Desfazer; `exemplos`; zoom suave 0,07.
- Textos do "sempre"; o `aviso` no cartão do custo; os dois consertos do player (`mapas/prova_player_para_a_tela.diff`, ainda fora da branch).
