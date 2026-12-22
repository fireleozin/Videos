# Destaq Cut: mapa da TELA

Lido no commit 132e811 (1.7.4), sem mexer em nada. Caminhos relativos a `app-cortes/web/src`. **Medido** = rodei aqui; o que não está no código é proposta.

## 0. Fatos que mudam o contrato

1. **A tela fica dentro do `Layout`** (components/Layout.tsx:342): é ele que manda o sinal a cada 20 s (L329-340); sem sinal por 10 min o app fecha (cortes_app/inicio.py:21). Com `useMatch('/destaq-cut/*')` no próprio Layout, sai o `min-w-[1000px]` (L357). No editor, a `BarraLateral` de 236 px (L142) vira 56 px de ícones e o `Cabecalho` (L260) some: `ChipAtividade` (L209) e `Notificacoes` vão para a barra de 44 px. A `FaixaAppFechado` (L286) fica.
2. **Dois donos do plano.** `usePlano` regrava o plano INTEIRO 800 ms depois de cada mudança (pages/lote/usePlano.ts:83-97, `PUT /plano`, servidor.py:789). Com o projeto aberto em `/lotes/:id`, isso passa por cima do que as operações puseram no plano. `/lotes/:id` deve redirecionar para `/destaq-cut/:id` (conserta também os links de Layout.tsx:251 e lib/contexto.tsx:98) e o servidor deve recusar esse PUT.
3. `GET …/linha_do_tempo` e `…/transcricao` **transcrevem dentro do pedido** (servidor.py:1159 e 1190). Enquanto prepara, usar só `POST …/legenda` e `GET …/onda`, que leem a fala do cache (editor_api.py:55-66 e 396), mais um campo `fala.estado`.
4. `ErroApi` só guarda status e texto (api/client.ts:23-29): um projeto dentro de um 409 se perderia. Conflito volta 200 com `recusadas`. Nada em `client.ts` reenvia pedido.
5. **O `.ass` não está no tempo final.** A legenda é queimada antes da velocidade e do replay (renderizar.py:2977 e 3117). A prova da legenda ao vivo (`/home/user/wt/prova-player`, `lib/libass.ts`) fala em "segundo do vídeo final"; com velocidade, é o montado.
6. Não há CSP nem COOP/COEP no servidor.py. Ligar COOP/COEP atinge o app inteiro (um `index.html` só, L2158-2163), inclusive o iframe do YouTube em pages/Memes.tsx:89. A legenda ao vivo não deve depender disso.
7. A janela é Edge/Chrome em `--app=` (cortes_app/janela.py:30), não um WebView2 nosso: atalhos do navegador concorrem (Alt+setas, Ctrl+roda, F5).

## (a) Reaproveitar e criar

| Direto | Uso |
|---|---|
| components/ui.tsx: `Botao`, `BotaoIcone`, `Interruptor`, `Segmentado`, `Abas`, `Selo`, `Barra`, `Esqueleto`, `Vazio`, `Aviso`, `ErroCarregar`, `Modal`, `useConfirmar` | tudo; nunca botão feito à mão |
| `BotaoMicrofone({aoTexto, desativado, aoAviso})` (components/CampoPedido.tsx:37) | chat; `POST /api/transcrever_pedido` (o plano do celular chama de `/api/ditado`: escolher um nome) |
| `OrdemVideos` (components/OrdemVideos.tsx:23) | projeto novo; arrastar é HTML5 (L107, sem dedo), mas tem ↑/↓ |
| `SobreposicaoZonas`, `conflitosZonas` (components/SobreposicaoZonas.tsx:45-56), `SeloHdr`, `IndicadorSalvo` | prévia e barra |
| `useOpcoesCanal(canal)` (lib/contexto.tsx:129) | selo das proteções |
| `NOME_EFEITO`, `DICA_EFEITO`, `DUR_FAIXA` (pages/lote/editor/tempoCorte.ts:33-51) | painel Ajustar |
| `renderizar`, `gerarANoite`, `gerarSeguro` (pages/lote/LotePagina.tsx:67, 93, 131) | extrair para um hook: "Gerar vídeo" |

**Adaptar:** `Frase` e `EditarFrase` (LegendaCorte.tsx:181 e 214: exportar); `LinhaAncora` (PainelNarracao.tsx:18: molde de "O que eu pedi", com ±0,5 s e chave); lista do `BuscaFala` (molde de "Qual delas?"); `Toast` (`w-[380px]`, L58, vaza em 390 px); `ToastDesfazer` (`bottom-[100px]`, L29, cobriria a linha do tempo); `mmss` (lib/formato.ts:4) arredonda para segundo: criar `mmssd`, com décimos.

**Não servem de base:** `LinhaDoTempo` (uma faixa, só clique); `PlayerCorte` (sobe o tempo para o pai a cada quadro, L90, e recria o `<video>` ao trocar de arquivo, L121); `LegendaPrevia` (imitação em CSS); `COR_EFEITO` (tempoCorte.ts:53: cor fixa e replay roxo).

**Criar:** `pages/DestaqCut.tsx` (lista e projeto novo); `pages/destaq/` com `Projeto`, `PlayerBase`, `CamadaLegenda`, `Chat`, `OQueEuPedi`, `PainelFala`, `PainelItem`, `LinhaFaixas`, `useProjeto`, `useAtalhosEditor`; `lib/destaq/{relogio,edl,ops}.ts`; `api/{destaq,tiposDestaq,destaqMock}.ts`. Página com `React.lazy` (hoje App.tsx importa todas). `PlayerBase` usa dois `<video>` que se revezam: o próximo pedaço já espera no ponto certo.

**Padrões obrigatórios**
- Cor só por token: são 4 temas (lib/tema.ts:4; a Brasa é a padrão) e vem um claro. `primario` só no botão principal, nas chaves e nas barras de progresso; o escolhido usa `primario-borda` (bege na Brasa) e as alças, nunca só a cor; `atencao` sempre com ícone.
- **`cor()` (lib/tema.ts:29) não vale no canvas:** devolve `var(...)`, que ele ignora calado (testei). Ler com `getComputedStyle` e reler quando `data-tema` muda.
- Faixas: criar `--tl-texto`, `--tl-efeito`, `--tl-meme` e `--tl-musica` nos 4 temas (index.css:11, 53, 95, 138). Os `capitulo-*` não servem: o 4 é roxo em Faixa e Brasa, o 6 em Painel e Grafite, e o 5 da Brasa é a cor do escolhido. Na Brasa: azul, oliva, verde-água e rosa (`capitulo-1`, `6`, `3`, `2`). Vídeo e legenda: `tl-fala`.
- Botões 32/36/44 px, raio 10; cartões 14; texto 14, mínimo 12; foco de 2 px; alvo ≥ 24 px no mouse e ≥ 44 no dedo; variantes `baixa`/`curta`/`mini` (altura até 800/740/700).
- Já cobrado pelos críticos (docs/PLANO_1.4_A_1.6.md:160-163, 178-180, 328-333, 408): todo botão com borda; nada cortado em 1093 px nem no rodapé em 1366×768; frase aberta não se perde ao sair; barra curta; singular e plural certos; porcentagem de verdade; sem cara de motorista.

## (b) Layout

Menu: "Destaq Cut" em Criar, abaixo de Estúdio (Layout.tsx:160). `/destaq-cut` = lista, com o menu de sempre; `/destaq-cut/:id` = editor, com o menu em ícones (nome na dica; Ajuda e Fechar embaixo). Abaixo de 1000 px, o menu da lista vira gaveta.

```
PC (1366 e 1920)
+---------------------------------------------------------------------------+ 44
|< Projetos  Corre de sexta  Salvo  <- ->  Protecoes  [Ver momento]  [GERAR]|
+----+-----------------+-------------------------------+--------------------+
| 56 | Pedidos  Fala   |            PREVIA             | CHAT               |
| i  | Ajustar         |        (legenda ao vivo)      |  conversa, cartoes |
| c  |                 | > 1:23,4 / 9:58   zonas  foco |                    |
| o  +-----------------+-------------------------------+                    |
| n  | +Colocar  Dividir  Apagar              - zoom +  | [Sugerir pra mim] |
| e  | Video   ######|cortado 12 s|#########            |                   |
| s  | Legenda hoje eu fiz R$ 300                       | Diga o que quer   |
|    | Textos [R$ 300]   Efeitos [Zoom]   Musica [====] |        mic enviar |
+----+--------------------------------------------------+-------------------+
390 px
+-------------------------------+ 48
| < Projetos   <- ->     GERAR  |
| PREVIA (ate 36% da altura)    |
| > 1:23,4   Protecoes ligadas  | 44
| ===linha curta====|=========  | 72  toque abre a LinhaFaixas no lugar do chat
| conversa / Diga o que quer mic|
| Chat  Pedidos  Fala  Ajustar  | 56
+-------------------------------+
```

Grade do PC: colunas `56px clamp(300px,19vw,360px) minmax(0,1fr) clamp(340px,24vw,440px)`, linhas `44px minmax(0,1fr) clamp(196px,31vh,300px)`. Medido num esqueleto (Chromium, nada vazando):

| Janela útil | Prévia 16:9 | Prévia 9:16 | Painel | Chat | Linha |
|---|---|---|---|---|---|
| 1366×688 (*) | 654×368 | 211×375 | 300×431 | 340×644 | 970×213 |
| 1920×1000 (*) | 1048×590 | 338×600 | 360×656 | 440×956 | 1424×300 |
| 1093×534 | 423×238 | – | aba | 360×490 | 677×196 |
| 390×844 | 390×219 | 171×304 | aba | 390×405 | 390×72 |

(*) tela menos título e barra do Windows: conta minha.

- **Chat em altura cheia:** em 1366 a conversa tem 567 px; parando na linha do tempo teria 354.
- Abaixo de 1280 px o painel da esquerda vira aba do chat (Chat, Pedidos, Fala, Ajustar) e o selo das proteções vai para a barra da prévia. Ele nunca some.
- Escolher um item abre "Ajustar"; soltar volta à aba anterior. "+ Colocar": Texto, Efeito, Meme, Som, Música.
- "Ver este momento" toca no mesmo quadro, com a etiqueta "de verdade" e [Voltar].
- **Modo foco** (F): esconde ícones, painel e chat por CSS, como no CapCut. Faixa vazia não aparece; a divisória arrasta e fica guardada (`useGuardado`).
- No celular a prévia encolhe ao digitar: em 360×640 sobraram 125 px de conversa. O `index.html` precisa de `interactive-widget=resizes-content`, senão o teclado cobre o campo.

## (c) Estado e atalhos

A verdade é o `destaq.json` do servidor, com `rev` inteiro. A tela mostra `confirmado + fila`.

```ts
interface Relogio { t: number; tocando: boolean; ir(t: number): void; assinar(f: (t: number) => void): () => void } // fora do React
montarEdl(p: Projeto): Edl   // origem {video,s} <-> base <-> montado (o do .ass) <-> final (o da linha do tempo)
useProjeto(id: string): { projeto: Projeto | null; estado: EstadoSalvar; pendentes: number
  mandar(ops: Op[], o?: { grupo?: string }): void; pedir(texto: string): Promise<RespostaChat>; desfazer(): void; refazer(): void }
aplicarNaTela(p: Projeto, ops: Op[]): Projeto   // só mover, aparar, ligar, apagar, riscar e mudar texto
```

`POST /api/destaq/{lote}/ops`, a resposta e uma resposta de `/chat`:

```json
{"rev_base":41,"uid":"m-8f2c","origem":"mao","grupo":"arrasto-t1","ops":[{"op":"texto.mudar","id":"t1","inicio":84.0,"fim":86.5}]}
{"rev":42,"projeto":{},"pedido":{"n":8,"resumo":"Texto movido para 1:24"},"recusadas":[]}
{"tipo":"escolher","pergunta":"Você fala \"trezentos conto\" 3 vezes. Em qual?","todas":true,
 "opcoes":[{"id":"o1","video":"V1","inicio":83.2,"fim":84.1,"t_final":79.9,"antes":"me deu","achado":"trezentos conto","depois":"na mão"}]}
```

- Um pedido por vez; a resposta troca o confirmado e a fila é reaplicada. App fechado (`status 0`): guarda e tenta em 0,5/1/2/5 s; mesmo `uid`, o servidor não aplica duas vezes. `rev` velha não bloqueia: operação é por id, só volta em `recusadas` a que perdeu o alvo.
- Arrastar manda UMA operação, ao soltar; setas seguidas em 600 ms dividem o `grupo` (um desfazer só). Desfazer e refazer são do servidor. Ao sair, `fetch` com `keepalive`.
- Cada `rev` busca `GET …/legenda.ass?rev=`. Consulta de 1 em 1 s só enquanto prepara.
- Tipos de resposta do chat: `aplicado`, `confirmar`, `escolher`, `esperando`, `nao_sei`, `regra`, mais os de `mapas/premissas.md` (`completar`, `baixar`, `nao_da`, `protegido`). A IA roda em segundo plano, com Cancelar, e sempre volta como `confirmar`.

**Atalhos:** Espaço/K toca; J/L −/+5 s; ←/→ um quadro (Shift, 1 s); Home/End; S divide; Del apaga; Ctrl+Z, Ctrl+Y, Ctrl+Shift+Z; `+`/`−` zoom; `,` `.` empurram o item 0,1 s (Shift, 1 s); `[` `]` aparam na agulha; Esc solta; `?` lista tudo. Não usar Alt+setas: no navegador é "voltar".

**Sem brigar:** o único atalho global é o N (Layout.tsx:140), dentro da `BarraLateral`: sem ela montada, some. `useAtalho` (lib/hooks.ts:61) não serve: ignora Ctrl e dispara com botão em foco ou janela aberta. `useAtalhosEditor` pula campo de texto, `defaultPrevented` e janela aberta, anotada na fase de captura: quando o Esc chega ao `window`, o `Modal` (ui.tsx:549) já saiu da página (testei). Com botão em foco, Espaço é do botão. Os botões da barra usam `onMouseDown preventDefault` para não roubar o foco. Ctrl+Z no campo do chat desfaz o texto digitado, não a edição.

## (d) Linha do tempo: fazer a nossa

`@xzdarcy/react-timeline-editor` 1.0.0 (MIT, 01/2026; a estável anterior é de 03/2023; um mantenedor). Medido no Chromium com CPU 4× mais lenta, mediana de 5 rodadas intercaladas. A máquina estava carregada: vale a proporção.

| 600 palavras, 60 itens | Protótipo nosso | Biblioteca | Biblioteca sem as palavras |
|---|---|---|---|
| Montar | 301 ms | 2.611 | 1.214 |
| Tocar, por quadro | 7 ms | 126 | 38 |
| Rolar | 13 ms | 316 | 70 |
| Arrastar | 21 ms | 166 | 82 |
| Zoom | 49 ms | 871 | 165 |
| Nós na página | 59 | 2.794 | 394 |
| Peso gzip | 2,5 KB | 67 KB | 67 KB |

Com 3.000 palavras e 200 itens, a máquina mais livre: 4/6/9 ms para tocar, rolar e arrastar. O motivo está no código dela: a agulha é estado da raiz (`timeline.tsx:45`), sem nenhum `memo`; `edit_row.tsx:95` desenha todos os itens; `edit_area.tsx:543` usa `columnCount={1}`, então nada fora da tela é poupado; zero teclado e zero ARIA.

**Receita** (protótipo em `/home/user/wt/rascunho/tela/linha/LinhaFaixas.tsx`):
- Palavras e régua em `<canvas>` do tamanho da janela (`position: sticky`); itens em DOM com `memo`, só os visíveis (blocos de 512 px); agulha por `transform`, via `Relogio`.
- Miniaturas da faixa Vídeo: `GET /api/miniatura` (servidor.py:1133) abre o FFmpeg a cada quadro. Pedir uma tira única por vídeo, feita junto com a base (não testei).
- Arrastar mexe no estilo direto e só chama `mandar` ao soltar.
- **Encaixe:** `Float64Array` ordenado (palavras, bordas, agulha), busca binária, 8 px; Alt desliga; linha-guia. Testado: pedi +3,075 s, grudou em +3,123.
- **Dedo** (testado com toque simulado): em item não escolhido, o dedo rola a linha; o toque escolhe; só o escolhido arrasta (`touch-action: pan-x`, e `none` no escolhido), com alças maiores. Botões − e + sempre à vista.
- **Teclado e leitor de tela:** faixa = `role="group"` com nome e contagem; item = botão com `aria-label` "Texto R$ 300, de 1:23,2 a 1:25,7" e `tabIndex=0` em um só. Com item em foco, ←/→ trocam de item, ↑/↓ de faixa, Enter abre Ajustar; `aria-live` diz "Movido para 1:24,0". O canvas é `aria-hidden`: a aba **Fala** é a versão em texto, com palavra riscada e pausa em etiqueta ("pausa 1,8 s": Deixar, Acelerar, Cortar).

## (e) Construir antes do servidor

`MOCK` (client.ts:21; `npm run dev:mock` ou `?mock=1`) leva `pedir()` a `responderMock` (mock.ts:1103). Módulo novo tem o próprio, como api/musica.ts:61:

```ts
const pedirD = <T,>(m: string, c: string, corpo?: unknown): Promise<T> =>
  MOCK ? import('./destaqMock').then((x) => x.responderDestaq(m, c, corpo) as Promise<T>) : pedirAoApp<T>(m, c, corpo)
```

- `destaqMock.ts` guarda o projeto na memória com o mesmo `aplicarNaTela`; o chat falso reconhece umas 10 frases e cobre todos os tipos de resposta. O microfone do mock devolve sempre a mesma frase (CampoPedido.tsx:67): receber o exemplo por prop.
- `?cenario=destaq-vazio | -preparando | -longo | -erro | -recusada | -sem-ia`.
- Sem filmagem: `base.url: null` faz o relógio andar sozinho (como PlayerCorte.tsx:72) sobre a `miniatura()` desenhada (mock.ts:34). As fontes já saem no dev sem motor (`vite.fontes.js`).
- **Para o mock não mentir:** `tests/dados/destaq/*.json` com `{antes, ops, depois}`, conferidos no pytest (Python) e num script node (TypeScript).
- Ordem: tipos e mock, casca, linha do tempo, chat e pedidos, player e legenda, servidor.

## (f) Textos

| Estado | Texto |
|---|---|
| Lista vazia | **Nenhum projeto ainda.** Escolha os vídeos e vá pedindo a edição no chat. O app não corta nada sozinho. |
| Preparando | Preparando a prévia: 42%. Já dá para pedir no chat. (Se tocar o original: "Aqui a placa ainda aparece; no vídeo pronto sai borrada.") |
| Chat vazio | Diga o que quer. Ex.: "quando eu falar trezentos, coloca R$ 300 em verde". [Sugerir pra mim] |
| Sugerir | Coloquei 5 ideias na lista, cada uma com Desfazer. As de cortar esperam você confirmar. |
| Aplicado | Coloquei "R$ 300" em verde em 1:23. [Ver] [Desfazer] |
| Confirmar | Entendi assim: cortar de 2:10 a 2:40 (30 s). [Aplicar] [Não é isso] |
| Várias falas | Você fala "trezentos" 3 vezes. Em qual? [Em todas] |
| Pela metade | Quando você falar o quê? |
| Esperando a fala | Anotei. Ainda estou ouvindo o vídeo; coloco assim que achar. |
| Não achei | Não achei "Mercedes" na fala. Pare no ponto certo e diga "aqui". |
| Não sei | Isso ainda não dá: tirar o fundo. O que dá: texto, zoom, meme, música, cortar. |
| Falta baixar | Ainda não há risada neste PC. [Baixar e pôr] |
| Pedir à IA | Não entendi sozinho. Quer que a IA leia? Custa menos de 1 centavo. [Pedir] [Ver o que vai] [Escrever de outro jeito] |
| IA lendo | A IA está lendo o seu pedido. [Cancelar] |
| Regra | Guardei: hora sempre em número. Quer que valha também nos cortes automáticos? |
| Proteções | Placa borrada e bipe ligados. Para mudar: Configurações › Canal › Privacidade. (Mostra só o que está ligado.) |
| Pediu para tirar | A placa fica borrada. Se isso não é placa, toque nela. [Não é placa] |
| Prévia | Cortes e legenda são de verdade; zoom, tremor e câmera lenta são aproximados. Para conferir, use "Ver este momento". |
| Cortado, riscada | Cortado: 12 s [Devolver]. Palavra riscada: sai do vídeo. Clique de novo para voltar. |
| Sem conexão | (sob a `FaixaAppFechado`) 3 mudanças guardadas. Entram quando o app abrir. |
| Recusada | O projeto mudou em outra janela. 1 mudança sua não coube: o texto já tinha sido apagado. |
| Erro na prévia | Não consegui preparar a prévia. [Tentar de novo] Dá para continuar pedindo e gerar o vídeo. |
| Pronto | Vídeo pronto. Está em Prontos e em Publicar. |
| Apagar | Apagar este projeto? Os vídeos originais não são apagados. |

## Não conferi

Windows e Android reais, teclado do celular, pinça, leitor de tela, fluidez dos dois `<video>` e a legenda ao vivo (outra prova cuida disso).
