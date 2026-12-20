# OpenCut como base do "Destaque Cut": avaliação prática (20/12/2026)

O repositório do app não foi mexido. Clonei e rodei tudo só no scratchpad:

- `repo/`: o OpenCut oficial (github.com/OpenCut-app/OpenCut, último commit `e668010`, de 24/09/2026)
- `classic/`: o editor que funciona hoje (github.com/opencut-app/opencut-classic, último commit `cf5e79e`, de 17/05/2026)
- `prints/`: as telas capturadas com Playwright
- `teste/`: os vídeos de teste (gerados com o nosso FFmpeg)

Nenhum script de instalação deles rodou (`bun install --ignore-scripts`), e o servidor que subi já foi encerrado.

---

## Resumo para a dona (5 linhas)

1. **A licença permite.** As duas versões do OpenCut são **MIT**: dá para usar, mudar e vender. Duas dependências
   pedem cuidado (MPL e LGPL) e uma é proprietária (da Vercel), mas a proprietária sai fácil.
2. **O problema não é a licença, é o estado do projeto.** O "CapCut de graça" que todos conhecem (opencut.app) foi
   **arquivado em maio** ("no longer maintained"). O OpenCut novo está sendo **reescrito do zero em Rust** e por
   enquanto é só um esqueleto, sem editor que funcione.
3. **Subi o editor antigo aqui e ele funciona no PC** (prints abaixo). Mas:
   - não abre vídeo **HEVC** (o formato do celular do Danilo) neste navegador de teste;
   - **trava a página** quando a placa de vídeo não aguenta (WebGPU);
   - **no celular, ele mesmo avisa que é "só para computador"**;
   - o vídeo final dele é gerado **no navegador**, sem placa desfocada, bipe nem legenda branca.
4. **Recomendação:** não embutir nem copiar o app inteiro. Usar o OpenCut como **molde**: o formato do projeto, o jeito
   de desfazer e a matemática da linha do tempo (pedaços pequenos, MIT, com crédito). A linha do tempo fica **nossa**,
   feita para toque no celular, e a prévia usa uma cópia leve do vídeo gerada pelo **nosso FFmpeg**.
5. **Primeira entrega:** uma "Linha do tempo do Destaque" no nosso app, que lê o `destaque.json`, toca uma prévia leve
   e deixa arrastar e cortar com o dedo ou o mouse. Ela funciona igual no PC e no celular. Detalhes na seção 6.

> **Sobre a decisão "adaptar o OpenCut".** O que dá para adaptar, de fato, é o **desenho** dele: o modelo, os comandos
> e a interface. O **código do app** não dá, porque:
> - a versão que funciona está arquivada, tem 91 mil linhas e não roda no celular;
> - a versão nova ainda não existe.

---

## 1. Licença, estado e tecnologia

### 1.1 Licença

| Item | Licença | Evidência | Pode vender? |
|---|---|---|---|
| OpenCut novo (código raiz) | **MIT** | `repo/LICENSE` ("Copyright 2026 OpenCut"); `repo/Cargo.toml` → `license = "MIT"` | Sim, mantendo o aviso de copyright |
| OpenCut clássico (código raiz) | **MIT** | `classic/LICENSE` ("Copyright 2025-2026 OpenCut") | Sim, mantendo o aviso |
| `opencut-wasm` (o núcleo em Rust compilado) | MIT | `classic/rust/wasm/Cargo.toml:7`; npm `opencut-wasm@0.2.10` | Sim |
| `mediabunny` (abre e grava os vídeos) | **MPL-2.0** | npm | Sim. É copyleft **por arquivo**: se mexermos nos arquivos dele, esses arquivos precisam ser publicados. Usar sem mexer é tranquilo. |
| `soundtouchjs` (velocidade sem mudar o tom) | **LGPL-2.1** | npm; usado em `classic/apps/web/src/retime/audio-stretch.ts:1` | Sim, como módulo separado e trocável. Mais simples é não trazer: no nosso caso a velocidade é feita no FFmpeg. |
| `botid` (anti-robô da Vercel) | **Proprietária** ("SEE LICENSE IN LICENSE.md") | `classic/apps/web/src/app/layout.tsx:8`, `next.config.ts` (`withBotId`) | Precisa sair (só serve para o site deles) |
| Hugeicons free, zustand, culori, motion, react-resizable-panels | MIT | npm | Sim |
| `@hello-pangea/dnd`, `@huggingface/transformers` | Apache-2.0 | npm | Sim |
| `wavesurfer.js` | BSD-3 | npm | Sim |
| **Nome e logo "OpenCut"** | Não são cobertos pela MIT | `README`, `brand/` | Não usar. Já é a regra do nosso app (identidade própria). |

**Conclusão:** **nada AGPL e nada "não comercial"** no que importa. Se algum código deles vier para o nosso repo, levamos
o aviso MIT num `TERCEIROS.md`.

### 1.2 Estado do projeto (o ponto decisivo)

- **OpenCut novo** (`repo/`):
  - O README diz: *"OpenCut is being rewritten from the ground up"* e *"We're not set up to take outside contributions
    yet"*.
  - O que existe hoje:
    - um esqueleto de app de computador em Rust/GPUI (`apps/desktop/src/panels/timeline.rs` etc.);
    - um site com a rota do editor ainda vazia (commit "feat(web): add editor route stub", de 24/07);
    - uma API em Elysia para Cloudflare Workers.
  - São cerca de 8,5 mil linhas, quase todas componentes de interface genéricos.
  - Atividade: 6 commits em junho, 16 em julho, 1 em agosto e 1 em setembro (o build do FFmpeg). **Não há editor que
    funcione.**
- **OpenCut clássico** (`classic/`):
  - O README diz: *"It's archived and no longer maintained."*
  - Foram cerca de 1.570 commits entre 06/2025 e 05/2026, e o último é de 17/05/2026.
  - Versões publicadas: 0.1.0 (23/02/2026), 0.2.0 (01/03) e 0.3.0 (15/04; máscaras, curvas, volume, velocidade,
    stickers).
  - É um **beta**: a própria tela diz "Welcome to OpenCut Beta" (print 02).

### 1.3 Tecnologia do clássico (a que importaria)

- **Next.js 16.1.3 + React 19 + Tailwind 4 + zod 4**. Monorepo com **bun** e turbo (`classic/package.json`,
  `apps/web/package.json`). O nosso app usa React 18 + Vite 5 + Tailwind 3.
- **Núcleo em Rust → WebAssembly** (`opencut-wasm`):
  - tempo em "ticks" inteiros (`src/wasm/media-time.ts:13-27`);
  - compositor, efeitos e máscaras na placa de vídeo via **WebGPU** (wgpu 29; `services/renderer/gpu-renderer.ts`).
  - Quando a WebGPU falha, cai para canvas e mostra o aviso "For the best experience, open OpenCut in Chrome"
    (`app/editor/[project_id]/page.tsx`).
- **Abrir e gravar vídeo: `mediabunny` sobre WebCodecs** (decodificação do próprio navegador):
  - abre o vídeo em `services/video-cache/service.ts:265-283` e desiste com "Video codec not supported for decoding";
  - exporta em `services/renderer/scene-exporter.ts:94-105`: quadro a quadro num canvas, gravado em **MP4 H.264/AAC
    ou WebM VP9**, dentro da memória (`BufferTarget`).
- **Sem ffmpeg.wasm.** Sem Tauri nem Electron.
- **Transcrição no navegador** com Whisper (transformers.js, `transcription/models.ts`).
  - A legenda divide o tempo **igualmente entre as palavras** (`transcription/caption.ts:20-28`), sem o tempo real de
    cada palavra.
  - A nossa legenda branca palavra por palavra (Whisper com tempo por palavra) é bem mais precisa.

---

## 2. Arquitetura do clássico

### 2.1 Modelo do projeto e da linha do tempo

Arquivos: `src/project/types.ts` e `src/timeline/types.ts`.

```
TProject { metadata, settings{fps, canvasSize, background(cor|desfoque)}, scenes[], currentSceneId, version }
TScene   { tracks: { main: VideoTrack, overlay: (Video|Text|Graphic|Effect)Track[], audio: AudioTrack[] }, bookmarks[] }
Elemento { id, name, startTime, duration, trimStart, trimEnd, sourceDuration?, params, animations?, effects?, masks? }
  tipos: video | image | text | audio | sticker | graphic | effect     (timeline/types.ts:29-173)
```

- **Os tempos estão na linha do tempo final** (startTime = posição no vídeo pronto), em ticks.
- `params` é um dicionário genérico: o texto, a cor, a fonte e a posição ficam ali (`text/measure-element.ts`).

### 2.2 Estado, desfazer, prévia e exportação

- **Estado:** um objeto único, `EditorCore` (`src/core/index.ts`), com 12 "managers" (timeline, playback, renderer,
  save…). A interface lê o estado com `useEditor(...)` e zustand.
- **Desfazer:**
  - cada mudança é um `Command` com `execute/undo/redo` (`commands/base-command.ts:22-31`);
  - há o `BatchCommand` para agrupar;
  - o `CommandManager` guarda o histórico (`core/managers/commands.ts`).
- **Prévia:**
  1. `scene-builder` monta a árvore de nós;
  2. `CanvasRenderer` desenha;
  3. o compositor WASM/WebGPU aplica os efeitos;
  4. os quadros vêm do `CanvasSink` do mediabunny.
  - Ou seja, **toda a prévia depende do navegador conseguir decodificar o vídeo original**.
- **Exportação:** 100% no navegador. Ela renderiza cada quadro e codifica com WebCodecs (`scene-exporter.ts`).
- **Onde ficam os dados:**
  - os **projetos** no IndexedDB;
  - os **arquivos de vídeo são copiados para o OPFS**, o armazenamento interno do navegador
    (`services/storage/service.ts:4-5,54-56`, `opfs-adapter.ts:11,39`).
- **Servidor, banco e login:** o editor **não precisa** deles.
  - Postgres, Redis, better-auth, Marble e Freesound servem só ao site: login, blog, feedback e busca de sons
    (`app/api/*`, `src/env/web.ts`).
  - O servidor de desenvolvimento subiu com variáveis falsas e sem banco, e o editor funcionou.
  - Mesmo assim, o editor chama serviços de fora:
    - `cdn.databuddy.cc` (estatísticas de uso);
    - `unpkg.com`;
    - Google Fonts;
    - a API do Iconify (stickers);
    - a API do Freesound.
  - Aqui o proxy bloqueou os dois primeiros, e o editor seguiu funcionando.

### 2.3 O que vi rodando (Chromium da Playwright, Linux, sem placa de vídeo)

Todas as telas estão em `prints/`.

| Print | O que mostra |
|---|---|
| `01_projetos.png` | Lista de projetos |
| `02_editor_vazio.png` | Editor novo, com a janela "Welcome to OpenCut Beta" |
| `03_midia_importada.png`, `04_na_linha_do_tempo.png`, `05_tocando.png` | Vídeo H.264 9:16 importado, colocado na linha do tempo e tocando. **Funciona.** |
| `06_hevc_importado.png` | Vídeo **HEVC 10 bits** (como o do S26/iPhone/GoPro em HEVC): fica só o ícone "Video 0:06", sem miniatura e sem prévia. `VideoDecoder.isConfigSupported` deu `hevc_main10: false` e `hevc_main: false` (`prints/console.txt`). |
| `09_exportar.png` | Exportar: só formato, qualidade e áudio |
| `07_celular.png` | No celular (412×915): **"Desktop only (for now)"** (`components/editor/mobile-gate.tsx`, `innerWidth < 1024`) |
| `10_celular_mesmo_assim.png` | Passando o aviso: três painéis espremidos, inutilizável no toque |
| (sem print) | Com a WebGPU ligada num adaptador fraco (SwiftShader), o wgpu deu `panicked … createBuffer failed` e depois `RefCell already borrowed` (`rust/wasm/src/compositor.rs:76`). **A página caiu** com "Application error". Num PC fraco ou com driver ruim, isso é o Danilo perdendo a edição. |

---

## 3. Os três caminhos

### 3.1 Tabela de comparação

| | (a) Embutir a linha do tempo e a prévia no nosso React/Vite | (b) Fork do app inteiro com a nossa cara | (c) Referência + pedaços pequenos; linha do tempo nossa |
|---|---|---|---|
| **O que vem junto** | Linha do tempo + prévia são cerca de **22 mil linhas** (`timeline/` + `preview/`), presas ao `EditorCore` (27 arquivos usam `useEditor`/`EditorCore`), ao `opencut-wasm` (107 arquivos) e ao Next (24 arquivos com `next/…`). Na prática vem o núcleo inteiro. | Cerca de **91 mil linhas** de TypeScript + Rust/WASM, sem ninguém mantendo | Algumas centenas de linhas copiadas (com crédito) ou só as ideias |
| **Versões** | Exige React 19, Tailwind 4 e zod 4 no nosso app (hoje React 18, Tailwind 3) | Um **segundo frontend** separado (Next 16) ao lado do nosso Vite | Nenhuma mudança |
| **O que reescrever** | Trocar a exportação; converter os tempos (deles na linha final, nossos na origem); tirar Next/Link/Image; desligar WebGPU ou blindar o pânico | Tudo do (a), mais: tirar login, banco, botid, estatísticas, blog, Freesound e Marble; trocar o armazenamento (IndexedDB/OPFS → nosso backend); tradução; marca; tela de celular do zero | Escrever a linha do tempo (o plano já previa isso na Entrega 2) |
| **Prévia igual ao final?** | **Não.** O texto, a fonte e os efeitos do canvas deles não batem com o nosso `.ass`/FFmpeg (legenda branca, R$ verde, placa, bipe). É o risco "prévia diferente do final" do DESTAQUE_CUT §1. | Não | Sim. A prévia mostra a posição; o "Ver este momento" usa o **mesmo motor** do final. |
| **HEVC/HDR (S26, GoPro)** | Depende do navegador. No teste, HEVC não abriu. | Igual ao (a) | Proxy H.264 SDR gerado pelo nosso FFmpeg: abre em qualquer navegador ou WebView |
| **Vídeo grande (GoPro 4 GB)** | Lê o arquivo inteiro com WebCodecs | **Copia o vídeo para o OPFS.** No WebView2 isso cai na pasta de dados do Windows, no **C:** por padrão, o que fere a REGRA 0. No celular, duplica gigabytes. | O original fica onde está. A prévia é um proxy de cerca de 50–150 MB. |
| **WebView2 (Windows)** | Funciona (Chromium). A WebGPU depende do driver; o pânico observado derruba a página. | Igual | Só `<video>` H.264 + DOM: o mais compatível |
| **WebView do Android (Capacitor)** | Funciona tecnicamente, mas a interface é de mouse e tela grande | O próprio OpenCut se declara "Desktop only" | Feita para toque desde o início |
| **Manutenção** | Nossa, sobre código de terceiros arquivado | Nossa, sobre 91 mil linhas arquivadas | Nossa, sobre código nosso e pequeno |
| **Esforço relativo** (P/M/G do DESTAQUE_CUT §4) | **G+** (maior que escrever) | **G++**, e a parte do celular continua por fazer | **M** para a primeira linha do tempo; G para a completa (a Entrega 2 já era G) |
| **Risco** | Alto | Muito alto | Baixo/médio |

### 3.2 Por que não o (a) nem o (b)

O valor do OpenCut está em três coisas: **renderizar e exportar no navegador**, os **efeitos na WebGPU** e a
**interface de computador**. Exatamente essas três não servem para nós:

- o render final tem de ser o nosso FFmpeg (placa, bipe, legenda branca, HDR);
- o Danilo vai editar no celular;
- o PC dele é desconhecido.

Ficaria a casca da linha do tempo. Ela é o pedaço mais fácil de escrever e o mais preso ao núcleo deles.

### 3.3 Desempenho com 4K HEVC HDR (o caso real do Danilo)

- **Chrome no Windows:** decodifica HEVC por hardware quando a placa suporta.
- **WebView2 (Edge):** depende do hardware e da extensão HEVC do Windows. **Não dá para garantir.**
- **Android:** depende do decodificador do aparelho (o S26 Ultra deve ter). **Não testei no aparelho.**
- **Em qualquer um deles:** HDR 10 bits num canvas sai lavado ou estourado, sem a conversão que o nosso `SeloHdr` faz.
- **Proxy:** o FFmpeg gera, uma vez por vídeo, um proxy de **720p (ou 540p no celular), H.264 8 bits SDR, com
  quadro-chave a cada 0,5 s** (para o arrastar da agulha ficar rápido).
  - Ele reaproveita a mesma conversão HDR→SDR do render.
  - Roda em segundo plano enquanto a transcrição anda.
  - Abre em qualquer WebView.
- **O OpenCut não tem proxy:** a busca por "proxy" no `classic/apps/web/src` não acha nada.

---

## 4. Como o chat se encaixa

### 4.1 Os princípios continuam os do DESTAQUE_CUT §2–3

- O chat (o intérprete local ou o Claude) devolve **operações JSON com âncoras** (fala, tempo, agulha).
- O app resolve o tempo com o `busca_fala`, valida, aplica e grava no histórico.
- O OpenCut confirma o desenho: lá também **toda mudança é um comando com desfazer** (`Command.execute/undo`,
  `BatchCommand`, `TimelineManager.insertElement/updateElements/splitElements/deleteElements/moveElements`,
  `core/managers/timeline-manager.ts:75-300`). O README novo promete um "MCP server (for AI agents)" e uma "Editor
  API", ou seja, a mesma ideia de IA mexendo por operações. Hoje isso **não existe** em código.

### 4.2 Mapeamento: operação do chat → modelo do OpenCut (só referência) → nosso `destaque.json`/`plano`

| Operação nossa | Equivalente no OpenCut | Onde fica no nosso modelo |
|---|---|---|
| `texto.inserir/mudar/apagar` | `TextElement` numa `TextTrack` do `overlay` (`startTime`, `duration`, `params` = texto, cor, tamanho, posição) | `faixas.texto[]` → novo tipo "texto" no `editor_render` (desenhado no `.ass`) |
| `efeito.inserir` zoom/tremor/congelar/velocidade/replay/pronto | Parcial: zoom = quadros-chave de `scale`; velocidade = `retime`; "efeito" = `EffectElement` (só existe **blur**) | `plano.edicoes` (`editor_render.TIPOS`, `editor_render.py:31`) |
| `trecho.cortar/devolver` | `splitElements` + `deleteElements`, com ripple | `plano.trechos` (buraco entre trechos) |
| `meme.inserir` | `StickerElement`/`ImageElement`/`VideoElement` no `overlay` | `plano.extras`/emojis (acervo de memes) |
| `som.inserir` / `musica.definir` | `AudioElement` numa `AudioTrack` (volume em `params`) | sfx no tempo / música do lote |
| `legenda.trocar` | A legenda vira `TextElement` estático (`transcription/caption.ts`); não há troca por regra | `faixas.legenda.trocas` → `linhas_legenda` |
| `regra.definir` ("dinheiro sempre verde") | **Não existe** | `regras[]` do projeto e `canal_opcoes` (com a pergunta "vale nos cortes automáticos?") |
| `ordem.videos` | Ordem dos `VideoElement` na `main` | `videos[].ordem` |
| desfazer/refazer | `CommandManager` | `historico[]` com o patch inverso (DESTAQUE_CUT §3.3) |

### 4.3 Diferença importante de tempo

- **No OpenCut**, o tempo é a **posição no vídeo final**. Cortar um trecho antes de um texto **empurra** o texto, e
  quem cuida disso é o ripple.
- **No nosso modelo**, o tempo é o **da origem** (`video` + segundos): o texto fica preso à fala mesmo depois dos cortes.
  Isso é melhor para o chat ("quando eu falo trezentos conto").
- **Manter o nosso.** A linha do tempo só **mostra** em tempo final, por uma função de conversão que vai e volta
  (`saida = soma dos trechos anteriores + (t_origem − trecho.inicio)`). O `tempoCorte.ts` já faz parte disso.

### 4.4 O que vale copiar do OpenCut (MIT, com crédito)

O formato das faixas para o `destaque.json`:

```
faixas: { principal: trechos, sobrepostas: [texto|meme|efeito], audio: [som|musica] }
elemento: { id, tipo, video, inicio_origem, fim_origem, params }
```

- Assim, se um dia o OpenCut novo ficar pronto (e com a "Editor API"), dá para exportar para ele, ou para OTIO
  (Entrega 4).
- Ideias de código, todas pequenas e só dependentes do tipo de tempo, fáceis de trocar por segundos:
  - `timeline/snapping/*` (cerca de 90 linhas: grudar no corte, na agulha e nos marcadores);
  - `timeline/zoom-utils.ts` (90);
  - `pixel-utils.ts` (80);
  - `ruler-utils.ts` (257: régua com quadros);
  - o padrão `Command`/`BatchCommand` (cerca de 70).

---

## 5. Recomendação: caminho (c)

**Escrever a nossa linha do tempo e a nossa prévia, com o OpenCut como molde de modelo e de interface, copiando só
utilitários pequenos sob MIT.**

Justificativa, em ordem de peso:

1. **O "CapCut de graça" que existe está arquivado, e o novo ainda não tem editor.** Basear o produto em qualquer um
   dos dois é herdar sozinho um código grande, sem quem conserte.
2. **O que ele faz de melhor (exportar no navegador, WebGPU, layout de computador) é o que não queremos.** Placa,
   bipe, legenda branca e HDR continuam no nosso FFmpeg, e a prévia "Ver este momento" sai do mesmo motor. Só assim a
   prévia bate com o final.
3. **Celular primeiro.** O OpenCut é "Desktop only" e o Danilo vai editar no carro. Uma linha do tempo de toque feita
   por nós roda igual no WebView2 e no Capacitor.
4. **HEVC/HDR e arquivos de 4 GB:** o proxy do nosso FFmpeg resolve de uma vez, sem depender do navegador do Danilo e
   sem copiar vídeo para o armazenamento do navegador (nada no C:).
5. **Custo:** fica no tamanho que a Entrega 2 já tinha (G) e não cresce para "G mais adaptar 91 mil linhas".

**Como explicar à dona, em uma frase:** "a gente pega o jeito do OpenCut (a linha do tempo, as faixas, o desfazer),
mas a peça é nossa, porque a dele não roda no celular e não sabe fazer placa, bipe e legenda do canal".

**O que fica em aberto:** a OpenReel (MIT), citada na pesquisa de 16/12, não foi reavaliada aqui. Vale uma olhada
rápida do mesmo jeito (estado, celular, HEVC) antes da Entrega 2.

---

## 6. Primeira entrega concreta

**"Linha do tempo do Destaque", versão 1: ver, tocar, arrastar e cortar, no PC e no celular.**

### Backend

1. **`GET /api/destaque/{id}/proxy/{video}`**: proxy 720p (540p quando a tela for de celular), H.264 8 bits SDR, com
   quadro-chave a cada 0,5 s e `-movflags +faststart`.
   - Usa a mesma conversão HDR→SDR do render e fica em cache no D:.
   - Para a GoPro, junta os capítulos (o `gopro.py` já faz).
   - O endpoint aceita *range requests*, para o `<video>` pular de um ponto a outro.
2. **`GET /api/destaque/{id}/miniaturas/{video}`**: uma tira de miniaturas para a faixa de vídeo (1 quadro a cada
   N segundos, numa imagem só).
3. **`destaque.json` com faixas no formato da seção 4.4** e conversão de tempo origem ↔ final no Python, com testes.

### Tela

1. Componente `web/src/pages/destaque/LinhaDoTempoDestaque.tsx` (React 18, sem biblioteca nova).
   - **Faixas:**
     - Vídeo, com os trechos e a miniatura;
     - Texto;
     - Efeitos;
     - Memes e sons;
     - Música;
     - Legenda, só para ler nesta versão.
   - **Agulha** e **régua** (ideias de `ruler-utils`), com zoom por pinça ou Ctrl+roda.
   - **Grudar** no corte, na agulha e nos marcadores (ideias de `snapping`).
   - **Toque ou clique** seleciona. **Arrastar** um texto ou efeito gera `texto.mudar` ou `efeito.mudar`.
   - **"Dividir aqui"** na agulha gera `trecho.cortar`. **Apagar o trecho** não deixa buraco.
   - **Desfazer e refazer** pelo `historico`, o mesmo do chat.
2. Player `<video>` com o proxy. Os textos aparecem por cima em DOM, só para mostrar a posição, com o aviso
   "prévia de posição".
   - **"Ver este momento"** chama o render de janela já planejado.

### Fora desta entrega

Quadros-chave, mover texto na prévia com o dedo e as várias faixas de vídeo sobrepostas (picture-in-picture).

### Critério de aceite

- Projeto com 3 vídeos reais (S26 4K HEVC HDR em pé, capítulo de 4 GB da GoPro, celular deitado).
- Abrir no **WebView2 no Windows** e no **Chrome do Android** (pela rede de casa, antes do Capacitor).
- Metas:
  - rolagem e zoom suaves;
  - pular da agulha em menos de 300 ms;
  - nenhum arquivo novo no C:;
  - desfazer funcionando depois de fechar e abrir o app.
- Depois, os 3 críticos (nota ≥ 90) e o agente de premissas, como manda o CLAUDE.md.

### Crédito

Se algum utilitário do OpenCut for copiado, entra o aviso MIT ("Copyright 2025-2026 OpenCut") num `TERCEIROS.md`.
Sem nome nem logo do OpenCut na tela.
