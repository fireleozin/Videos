# Pesquisa: projetos e APIs abertos e grátis com as funções do CapCut (20/12/2026)

Pedido: achar projetos abertos e grátis, e também APIs, que façam o que o CapCut faz e possam servir de base ou de peça
do **Destaque Cut**. O repositório do app não foi mexido.

**Como verifiquei:**
- Licença: li o arquivo LICENSE de cada candidato direto do GitHub (raw.githubusercontent.com). Para os pacotes, usei
  também o campo `license` do registro npm.
- Estrelas e data do último push: busca do GitHub, consultada hoje.
- Recursos e stack: README e `package.json` de cada um. Em dois casos (OpenReel e FableCut) também listei a árvore de
  arquivos.
- **Não instalei nem rodei nenhum deles.** As conclusões sobre o comportamento no WebView2 e no Android vêm da
  documentação e da stack, não de teste.

Já descartados pela dona (aparecem só para comparação): OpenCut (MIT, arquivado e em reescrita), Concat (AGPL) e Drift (GPL).

---

## 0. Resumo em 8 linhas

1. **Nenhum projeto aberto cobre o CapCut inteiro e roda igual no PC e no Android com a nossa render** (placa desfocada,
   bipe e legenda branca). Isso confirma a linha do `OPENCUT.md`: a linha do tempo e o motor continuam **nossos**, e o
   que vem de fora entra como **peças** e **moldes**.
2. **Achado mais útil e mais barato: JASSUB** (MIT, que embrulha a libass). A nossa legenda já é um arquivo **ASS**
   queimado pela libass no FFmpeg (`renderizar.py`: `ass=legendas.ass`). Com o JASSUB, a **prévia** desenha o mesmo
   `.ass` com a mesma libass. A legenda branca palavra por palavra fica igual na prévia e no vídeo final, no PC e no
   WebView do Android.
3. **Melhor molde de produto: FableCut** (MIT, criado em 2026, ativo). O projeto inteiro é um `project.json`, a IA edita
   por MCP/REST e a pessoa vê a linha do tempo mudar. Tem layout de toque para celular, legenda karaokê, reframe 9:16,
   "Clips" (vídeo longo vira cortes 9:16 com título e legenda), silêncios, batida e versões. É o desenho mais parecido
   com o "chat que edita" do Destaque Cut. Serve de molde e fonte de trechos, não para embutir: é um `app.js` de 22 mil
   linhas e depende de um servidor Node.
4. **Peça da linha do tempo:** `@xzdarcy/react-timeline-editor` (MIT, React, usa interact.js, que aceita toque). Serve
   para começar a nossa linha do tempo sem reinventar arrastar, aparar e encaixar.
5. **Editores completos MIT/Apache que valem como referência** (não como base): **FreeCut** (MIT, React+Vite como o
   nosso, muito completo, mas exige WebGPU e File System Access e não tem celular) e **OpenReel Video** (MIT, o mais
   "CapCut": stickers, 20+ animações de texto, legenda karaokê, detecção de batida; enorme e focado em desktop).
   **HyperFrames** (Apache-2.0, da HeyGen) serve para textos animados e templates no PC.
6. **Android nativo:** **Media3 Transformer** (Apache-2.0, Google) continua sendo a única peça séria para codificar
   por hardware, se o FFmpeg no aparelho ficar lento. O **AbsentMotion** (Apache-2.0 desde a 5.5) é um ótimo molde de
   interface de celular, mas é Kotlin/Skia e não se embute no nosso React.
7. **APIs em nuvem grátis não servem:**
   - Shotstack: 10 créditos que vencem em 30 dias, com marca d'água no sandbox.
   - Creatomate: 50 créditos únicos, prévia até 480p.
   - JSON2Video: 600 créditos únicos, com marca d'água e **proibido uso comercial** no grátis.
8. **Fora pelo filtro de licença:** Twick ("Sustainable Use License"), openvideodev/react-video-editor (o antigo
   designcombo; licença OpenVideo, que cobra empresas, e usa Remotion), Kimu/trykimu (AGPL ou comercial), Etro (GPL-3),
   OpenChatCut, pireel, ComeCut e capcraft (AGPL), WannaCut, Editkin, open-video-editor e palmier-pro (GPL), e Remotion.

---

## 1. Tabela dos candidatos que passam no filtro de licença

Legenda da coluna "Papel":
- **Base**: dá para partir do código dele.
- **Peça**: biblioteca que entra no app.
- **Referência**: só o desenho, ou trechos copiados com crédito.
- **Nada**: não serve para o Destaque Cut.

| Projeto | Licença (LICENSE) | ★ / último push | Stack | O que cobre do CapCut | WebView2 (PC) | Android | Peso | Papel |
|---|---|---|---|---|---|---|---|---|
| **JASSUB** — [repo](https://github.com/ThaUnknown/jassub) · [LICENSE](https://github.com/ThaUnknown/jassub/blob/main/LICENSE) | MIT no wrapper; o `.wasm` traz libass (ISC), harfbuzz (MIT), freetype (FTL) e **fribidi (LGPL-2.1)** | 218 / 18/11/2026 | WASM + WebGL + Worker | Prévia exata de legenda ASS animada (karaokê, `\t`, cores, contorno) | Sim (Chromium). Pede cabeçalhos COOP/COEP, que o nosso FastAPI controla | Sim no WebView do Android (WASM, Worker, OffscreenCanvas) | ~5 MB no npm | **Peça** (prioridade 1) |
| **FableCut** — [repo](https://github.com/ronak-create/FableCut) · [LICENSE](https://github.com/ronak-create/FableCut/blob/main/LICENSE) | MIT. Fontes OFL. SFX gerados por código (MIT) | 856 / 20/12/2026 (v1.24, lançamentos a cada poucos dias) | JS puro (sem npm), servidor Node 22, FFmpeg opcional, Whisper via transformers.js (CDN) | Multipista, aparar/dividir/ripple, keyframes em ~25 propriedades, curva de velocidade, transições, 53 animações prontas e 30 templates, títulos com estilos (inclusive "Sticker"), SVG animado, legendas do transcript (karaokê, palavra destacada, "big pop"), reframe 9:16 que segue o assunto, "Clips" (longo → cortes 9:16), silêncios, batida, auto-duck, música aberta (Openverse/Freesound com a licença de cada faixa), versões, **MCP/REST para IA** | A interface roda em qualquer Chromium, mas precisa do servidor Node | A interface tem modo celular/tablet por toque. O servidor Node não roda no Android sem reescrever a API | `app.js` com 1,1 MB / 22 mil linhas; sem dependências npm | **Referência + trechos** (formato do projeto, operações de patch, desfazer da IA, ferramentas MCP, `touch.js`) |
| **react-timeline-editor** — [repo](https://github.com/xzdarcy/react-timeline-editor) · LICENSE MIT (npm `license: MIT`) | MIT | 800 / 06/12/2026 | React + interact.js + react-virtualized | Componente de linha do tempo: faixas, blocos arrastáveis e redimensionáveis, cursor, escala, motor de tempo | Sim | Sim (interact.js trata toque; precisa testar o gesto de pinça) | ~1 MB no npm | **Peça** (ponto de partida da linha do tempo) |
| **FreeCut** — [repo](https://github.com/walterlow/freecut) · [LICENSE](https://github.com/walterlow/freecut/blob/main/LICENSE) | MIT. Dependências: mediabunny (MPL-2.0), onnxruntime-web (MIT), kokoro-js (Apache) | 2.410 / 29/10/2026 | React 19 + Vite + Zustand + WebGPU + WebCodecs + OPFS + File System Access | Quase tudo do CapCut de PC: multipista, ripple/slip/slide, 25 modos de mistura, dezenas de efeitos e transições, editor de curvas de keyframe, texto animado por letra/palavra/linha, Lottie, máscaras, transcrição no aparelho (Parakeet/Whisper), legendas, TTS | Provável (WebView2 é Edge/Chromium com WebGPU). **A testar:** File System Access dentro do WebView2 | **Não**: depende de File System Access (não existe no Android) e de WebGPU; não tem interface de toque | Grande (dezenas de dependências) | **Referência** (prévia, desfazer por snapshot-diff, efeitos). Fork só no PC, se um dia valer |
| **OpenReel Video** — [repo](https://github.com/Augani/openreel-video) · [LICENSE](https://github.com/Augani/openreel-video/blob/main/LICENSE) | MIT. **Atenção:** usa `@ffmpeg/core` (build do ffmpeg.wasm com x264, GPL) e o app Electron traz um FFmpeg GPL à parte (`apps/desktop/LICENSES/GPL-*.txt`) | 6.838 / 18/12/2026 | React 18 + Zustand + WebCodecs + WebGPU + THREE.js + mediabunny; monorepo com 11 mil arquivos (~125 mil linhas só em web+core) | O mais "CapCut": multipista, keyframes com 20+ curvas, **20+ animações de texto**, **legenda karaokê palavra por palavra**, stickers e emoji, formas, **detecção de batida**, ducking, redução de ruído, LUT, velocidade 0,25–4x, transições, chat com IA, MCP | Sim no navegador. O app desktop é Electron | O README diz "para computador e navegador de PC". "Otimização para celular" está no plano. Os apps Android/iPhone citados no README não estão no repositório | Muito grande | **Referência** (lista de recursos, animações de texto, modelo "toda edição é uma ação desfazível") |
| **HyperFrames** — [repo](https://github.com/heygen-com/hyperframes) · [LICENSE](https://github.com/heygen-com/hyperframes/blob/main/LICENSE) | Apache-2.0 ("sem taxa por render e sem limite de uso comercial") | 110.968 / 20/12/2026 | HTML/CSS/JS → MP4. Render quadro a quadro em Chrome headless (Puppeteer) + FFmpeg. Pacotes `core`, `player` (web component), `studio` (editor com timeline e keyframes), `shader-transitions` | Texto animado, legendas "kinetic", transições por shader, templates (catálogo), edição por agente (skills do Claude Code) | O player e a prévia rodam no WebView2. A render exige Node 22 + Chrome; no Windows dá para usar o Edge já instalado | Só a prévia (player). A render não roda no aparelho | `core` ~5,8 MB + navegador headless | **Peça opcional no PC** (gerar overlays animados ou templates que o nosso FFmpeg compõe) ou **referência** de catálogo. Ver risco do GSAP |
| **Media3 Transformer** — [repo](https://github.com/androidx/media) · [LICENSE](https://github.com/androidx/media/blob/release/LICENSE) | Apache-2.0 | 3.132 / 19/12/2026 | Kotlin/Java nativo | Composição multi-clipe, efeitos de GPU, `TextOverlay`, codificação por hardware | — | Sim (nativo) | Pequeno | **Peça só no Android** (codificar por hardware, se o FFmpeg no aparelho ficar lento) |
| **mediabunny** — [repo](https://github.com/Vanilagy/mediabunny) · [LICENSE](https://github.com/Vanilagy/mediabunny/blob/main/LICENSE) | MPL-2.0 (aceitável se os arquivos não forem alterados) | 7.670 / 16/12/2026 | TS puro, WebCodecs | Ler e escrever MP4/WebM e decodificar quadros com precisão no navegador | Sim | Sim (WebCodecs no WebView do Android 10+; HEVC depende do aparelho) | Modular (tree-shaking) | **Peça opcional** (prévia quadro a quadro sem `<video>`, miniaturas, forma de onda) |
| **Clypra** — [repo](https://github.com/AIEraDev/Clypra) · [LICENSE](https://github.com/AIEraDev/Clypra/blob/master/LICENSE) | MIT. O engine `@clypra-studio/engine` também é MIT (npm) | 3.420 / 20/12/2026 | React 19 + Tauri v2 (Rust + FFmpeg) + **Capacitor** (alvo Android mantido no repositório) | Multipista, texto animado, filtros, waveform | Desktop via Tauri | "Capacitor targets retained"; as versões publicadas são só desktop | Médio | **Referência** de como juntar React + Capacitor num editor. **Tem telemetria ligada; desligar se copiar** |
| **AbsentMotion** — [repo](https://github.com/Comett1225/AbsentMotion) · [LICENSE](https://github.com/Comett1225/AbsentMotion/blob/main/LICENSE) | Apache-2.0 a partir da 5.5. **As versões 5.0–5.4.6 eram GPL-3**; os decoders FFamp são LGPL | 226 / 20/12/2026 | Kotlin + Compose + motor C++ sobre Skia; whisper.cpp | Alternativa ao CapCut e ao Alight Motion no celular: keyframes, transições prontas, legendas automáticas com whisper.cpp, velocidade, rastreamento, tablet e PC, funciona offline | Tem app Windows próprio; não se embute em WebView | Sim, nativo, Android 8+ | App inteiro | **Referência de interface de celular**. Não embutir. A licença já mudou duas vezes |
| **LibreCuts** — [repo](https://github.com/tharunbirla/LibreCuts) · [LICENSE](https://github.com/tharunbirla/LibreCuts/blob/main/LICENSE) | MIT. **A conferir:** o build do FFmpeg que ele usa | 1.289 / 19/12/2026 | Android nativo (Kotlin) + FFmpeg (`h264_mediacodec`) | Aparar, overlays de texto, sticker e GIF, keyframes, SRT, ducking, velocidade, transições, projeto salvo | — | Sim (nativo) | App | **Referência** (Android com FFmpeg + MediaCodec, que é o nosso plano B3) |
| **Omniclip** — [repo](https://github.com/omni-media/omniclip) · [LICENSE](https://github.com/omni-media/omniclip/blob/main/LICENSE) | MIT. Usa gsap, pixi.js, `@ffmpeg/ffmpeg` e **posthog-js** (telemetria) | 1.478 / 18/12/2026 | Lit + WebCodecs + pixi.js | Aparar, dividir, texto, transições (gl-transitions), desfazer | Sim | Não otimizado para celular | Médio | **Nada / referência fraca** (a 2.0 está sendo reescrita) |
| **Revideo** — [repo](https://github.com/midrender/revideo) · [LICENSE](https://github.com/midrender/revideo/blob/main/LICENSE) | MIT | 4.291 / 15/07/2026 | TS, cenas como gerador (fork do Motion Canvas) | Animação por código, player React | Sim | Só o player | Médio | **Nada** para editar à mão. Serve para template gerado por código |
| **Motion Canvas** — [repo](https://github.com/motion-canvas/motion-canvas) | MIT | 21.440 / 02/07/2026 | TS | Animação por código | Sim | — | — | **Nada** (animação programada, não edição de vídeo) |
| **Diffusion Studio core/editor** — [core](https://github.com/diffusionstudio/core) · [editor](https://github.com/diffusionstudio/editor) | MPL-2.0 | core 1.254 / 18/11/2025 · editor 3.693 / 18/10/2026 | TS, WebCodecs (sobre mediabunny) | Composição e edição por agente | Sim | Parcial | Médio | **Referência**. O core está parado há 1 ano |
| **WeftCut** — [repo](https://github.com/WeftCut/WeftCut) | MIT | 808 / 20/12/2026 | App desktop + MCP local | Edição por agente com "diff" da linha do tempo, legendas com whisper.cpp, "Tacks" (notas presas a um trecho) | App próprio | Não | App | **Referência** de UX do chat: mostrar o que a IA mudou (amarelo/verde/vermelho) |
| **CartCut** — [repo](https://github.com/cartesiancs/cartcut) | MIT | 845 / 09/12/2026 | Electron + Lit + FFmpeg | Camadas, keyframes, legenda Whisper, chroma | Electron | Não | Grande | **Nada** |
| **Cutia** — [repo](https://github.com/msgbyte/cutia) | MIT | 919 / 13/12/2026 | Next.js + Bun (fork do OpenCut) | O básico do OpenCut | — | Não | — | **Nada** (herda os problemas do OpenCut) |
| **Donkey Cut** — [repo](https://github.com/DonkeyCut/Donkey) | Apache-2.0 | 355 / 20/12/2026 | Next.js + nuvem (Postgres/R2) + app só para Mac | Multipista, legendas, IA | — | Não | — | **Nada** (motor local só no Mac; produto atrelado à nuvem deles) |
| **pycaps** — [repo](https://github.com/francozanardi/pycaps) | MIT. O irmão tscaps é AGPL | 237 / 30/09/2026 | Python + CSS (render com navegador) | Legendas animadas no estilo CapCut/Submagic | — | — | Pesado (Playwright) | **Referência** de estilos. A nossa legenda ASS já resolve |
| **Editly** — [repo](https://github.com/mifi/editly) | MIT | 5.683 / 12/05/2025 | Node + FFmpeg, JSON declarativo | Montagem por JSON, transições | — | — | — | **Nada** (parado e redundante com o nosso FFmpeg) |
| **auto-editor** — [repo](https://github.com/WyattBlue/auto-editor) | Unlicense (domínio público) | 6.524 / 19/12/2026 | Nim | Cortar silêncio automaticamente | — | — | — | **Referência** (o app já corta silêncio) |
| **pyJianYingDraft / pyCapCut** — [repo](https://github.com/GuanYixuan/pyJianYingDraft) | pyJianYingDraft: Apache-2.0. **pyCapCut: sem LICENSE** (todos os direitos reservados) | 5.327 / 813 | Python | Gera rascunho do CapCut/JianYing para abrir no **CapCut de Windows** e exportar lá | — | — | — | **Nada por ora**. Uma ideia "exportar para o CapCut" depende do pyCapCut, que não tem licença, e de rascunhos sem criptografia |

### Fora pelo filtro (licença)
- [Twick](https://github.com/ncounterspecialist/twick): "Sustainable Use License v1.0" (LICENSE.md), que restringe uso comercial.
- [openvideodev/react-video-editor](https://github.com/openvideodev/react-video-editor) (o antigo designcombo): "OpenVideo
  License", grátis só para pessoa física e empresa pequena. Também usa Remotion.
- [trykimu/videoeditor](https://github.com/trykimu/videoeditor) (Kimu): AGPL-3 ou comercial.
- [etro](https://github.com/etro-js/etro): GPL-3.0.
- OpenChatCut, pireel, ComeCut, capcraft-android e ArcReel: AGPL-3.0.
- WannaCut, Editkin, open-video-editor (Media3) e palmier-pro: GPL-3.0.
- Remotion: licença paga para empresas.
- OpenMotion ([nexu-io/openmotion](https://github.com/nexu-io/openmotion)): o código é Apache-2.0, mas o caminho padrão
  é a nuvem deles (OpenDesign Cloud) e os modelos pagos (GPT Image, Seedance, Suno, Eleven). Não é um editor local.
  Classificação: **nada**.

---

## 2. APIs em nuvem: há camada grátis útil?

| API | O grátis | Serve? |
|---|---|---|
| Shotstack | **10 créditos** (≈10 min de render), que **vencem em 30 dias**. O sandbox sai com marca d'água ([preços](https://www.shotstack.io/pricing), [guia de terceiros](https://www.wireflow.ai/blog/shotstack-pricing)). Pago: ~US$ 0,20–0,30 por minuto | Não. Não é permanente e tem marca d'água |
| Creatomate | **50 créditos únicos** (≈3 min). O plano grátis renderiza **até 480p** ([preços](https://creatomate.com/pricing)) | Não |
| JSON2Video | **600 créditos únicos**, **com marca d'água**, e o grátis é **só para uso não comercial** ([planos](https://json2video.com/docs/v2/reference/credits/plans), [FAQ](https://json2video.com/docs/v2/reference/credits/faq)) | Não (proíbe uso comercial) |
| tscaps API (legendas animadas) | Tem "free tier", mas os limites não aparecem no README | Não pesquisado a fundo. Redundante com a nossa legenda ASS |

Conclusão: **nenhuma API em nuvem passa no requisito "grátis de verdade"**. Isso reforça o motor local, com o FFmpeg que o app já tem.

---

## 3. Ranking top 5 para o Destaque Cut

1. **JASSUB (peça, PC e celular).** Garante o ponto mais sensível do pedido do Danilo: o que ele vê na prévia é a
   legenda branca que vai sair, com o dinheiro em verde, os palavrões disfarçados (C*RALHO) e a animação palavra por
   palavra. O mesmo `.ass` vai para o JASSUB na prévia e para o FFmpeg/libass na render. Risco baixo; detalhes em 5.
2. **FableCut (molde e trechos).** É o desenho mais próximo do Destaque Cut:
   - projeto JSON como "interface";
   - IA que aplica *patches* sem apagar o que a pessoa fez;
   - "desfazer o que a IA fez" separado do que a pessoa fez;
   - versões automáticas antes de cada edição da IA;
   - layout de toque para celular;
   - "Clips", reframe 9:16 e highlights.

   Copiar o **formato e as operações** (MIT, com crédito no `TERCEIROS.md`) para o nosso `destaque.json` e as
   ferramentas do chat. Não embutir o app.
3. **react-timeline-editor (peça).** Base da nossa linha do tempo em React, com toque. Economiza a parte chata (arrastar,
   aparar, encaixar, escala, cursor). A aparência e os gestos de celular (pinça, segurar para mover) ficam por nossa conta.
4. **FreeCut (referência e possível fonte de trechos).** Mesmo stack do nosso front (React + Vite + Zustand). Vale
   estudar:
   - o desfazer por snapshot-diff;
   - o relógio de prévia com quadro exato;
   - as transições e animações de texto por palavra.

   Não serve de base, porque não roda no Android e exporta no navegador, sem placa nem bipe.
5. **OpenReel Video (referência de recursos).** É a "lista de compras" de um CapCut aberto: animações de texto, karaokê,
   stickers, batida e ducking, com chat de IA. Usar para decidir o que entra em cada entrega e como nomear. Código grande
   demais e com `@ffmpeg/core` (GPL) a tirar.

Menções:
- **HyperFrames** (Apache-2.0): textos animados e templates gerados no PC como overlay que o nosso FFmpeg compõe. Fase
  posterior, opcional.
- **Media3 Transformer** (Apache-2.0): só se o FFmpeg no celular ficar lento.
- **AbsentMotion** e **LibreCuts**: moldes de interface de celular para o designer olhar.
- **WeftCut**: ideia de mostrar o "diff" do que a IA mudou.

---

## 4. Recomendação concreta

**Arquitetura: a mesma tela React no PC (WebView2) e no celular (Capacitor). A render final é sempre o nosso FFmpeg.**

| Camada | O que usar | PC (WebView2) | Celular (Capacitor) |
|---|---|---|---|
| Modelo do projeto | Nosso `destaque.json`, inspirado no `project.json` e nas operações de patch do FableCut (MIT, com crédito): clipes, faixas, textos, stickers, keyframes simples, velocidade, transições por nome, "pedidos" do chat com desfazer próprio | Igual | Igual (vai e volta entre PC e celular como arquivo pequeno, como prevê o `CELULAR.md`) |
| Linha do tempo | Componente próprio sobre `@xzdarcy/react-timeline-editor` (MIT). Gestos e visual no estilo CapCut desenhados por nós | Mouse e atalhos | Toque (testar pinça e arrastar; ajustar o interact.js) |
| Prévia de vídeo | `<video>` tocando uma **cópia leve** gerada pelo nosso FFmpeg (já é o plano do `OPENCUT.md`). Para quadro exato e miniaturas, depois, o mediabunny (MPL, sem alterar arquivos) | Sim | Sim (cópia leve em H.264 evita o problema do HEVC no WebView) |
| Prévia da legenda | **JASSUB** desenhando o mesmo `.ass` que o FFmpeg queima | Sim | Sim |
| Prévia de texto e sticker | DOM/CSS por cima do vídeo, com as mesmas posições do JSON. A render traduz para filtros do FFmpeg ou ASS (o `efeitos.py` e o `animacoes.py` já fazem parte disso) | Sim | Sim |
| Chat que edita | Nosso, com Claude opcional e o modo Sem IA. Ferramentas no formato das do FableCut (patch, legendas, silêncio, batida, reframe), aplicando patches no `destaque.json`. O "diff" visual vem do WeftCut | Sim | Sim |
| Render final | **Nosso FFmpeg** (placa, bipe, legenda branca, música) | Sim | FFmpeg no aparelho (plano B3). Media3 Transformer só como plano de reserva para codificar |

**Primeiro passo prático (prova de conceito pequena, antes de construir):**
1. Prévia com JASSUB carregando um `legendas.ass` real de um lote, sobre a cópia leve. Comparar um quadro com o mesmo
   tempo do vídeo renderizado pelo FFmpeg.
2. `react-timeline-editor` lendo um `destaque.json` de teste, rodando no WebView2 e num Android (Capacitor), para medir
   o toque.

Se as duas passarem, o desenho acima está validado.

---

## 5. Riscos

- **JASSUB/LGPL.** O `.wasm` inclui o fribidi (LGPL-2.1). Ele é um arquivo à parte, carregado em tempo de execução e
  substituível, o que fica no espírito de "LGPL só como biblioteca dinâmica". Mesmo assim é preciso:
  - não alterar o `.wasm` (ou publicar as mudanças);
  - listar as licenças no `TERCEIROS.md`;
  - deixar o arquivo trocável.

  O freetype tem licença dupla (FTL ou GPL); escolher a FTL e dar o crédito.
- **JASSUB/cabeçalhos.** Ele pede COOP/COEP (`credentialless` serve) e WebGL. No Android antigo, o fallback sem SIMD
  existe, mas é mais lento.
- **Fontes da prévia.** A legenda só fica idêntica se o JASSUB receber as mesmas fontes da pasta `fontes/` que o FFmpeg usa.
- **FableCut: autor único.** O projeto tem um ano de vida e um mantenedor só. Como só copiamos o desenho e trechos, o
  risco fica pequeno. Não depender dele em tempo de execução.
- **FableCut: transcrição pela internet.** O Whisper dele vem do CDN do transformers.js. Não usar essa parte; o app já
  tem o Whisper local.
- **react-timeline-editor.** Está na versão 1.0.0, mantida por uma pessoa, e foi pensado para mouse. O toque precisa de
  teste e talvez de ajustes. Se não servir, a linha do tempo fica 100% nossa, seguindo o modelo do FableCut e do FreeCut.
- **FreeCut / OpenReel.** São bases tentadoras, mas grandes demais e presas a WebGPU, File System Access e exportação no
  navegador. Adotar uma delas repetiria o problema do OpenCut: nada no celular e uma render diferente da nossa.
- **OpenReel.** `@ffmpeg/core` é um build GPL. Qualquer trecho copiado não pode trazer essa dependência.
- **HyperFrames.**
  - A render precisa de Node 22 + Chrome/Edge headless, o que pesa e acrescenta um processo.
  - Os exemplos usam **GSAP**, cuja licença "Standard No Charge" (Webflow) **proíbe uso em ferramenta visual de animação
    sem código que concorra com o Webflow** ([licença](https://gsap.com/community/standard-license/),
    [análise da Motion](https://motion.dev/docs/gsap-vs-motion)). Se usarmos o HyperFrames, usar só animação CSS ou
    WAAPI, **nunca GSAP**.
  - O `@hyperframes/core` no npm não declara licença no `package.json`; vale a do repositório (Apache-2.0).
- **WebView2.** WebGPU e File System Access nunca foram testados no nosso app. O desenho acima não depende de nenhum dos
  dois, de propósito.
- **Android.** WebCodecs e HEVC variam de aparelho para aparelho. Por isso a prévia usa a cópia leve em H.264 gerada
  pelo nosso FFmpeg.
- **Telemetria.** Clypra (telemetria de desempenho) e Omniclip (posthog) enviam dados. Se copiarmos trechos, tirar isso.
- **Licenças que mudam.** O AbsentMotion já passou por Apache → GPL → Apache. Conferir de novo o LICENSE no dia de
  copiar qualquer trecho e anotar o commit no `TERCEIROS.md`.
- **Limite desta pesquisa.** Nada foi instalado nem rodado. Recursos e compatibilidade vêm de README, LICENSE e
  `package.json`. As provas de conceito da seção 4 existem para confirmar.

---

## 6. Fontes

- Arquivos LICENSE (lidos em raw.githubusercontent.com no dia 20/12/2026):
  [FableCut](https://github.com/ronak-create/FableCut/blob/main/LICENSE),
  [JASSUB](https://github.com/ThaUnknown/jassub/blob/main/LICENSE),
  [FreeCut](https://github.com/walterlow/freecut/blob/main/LICENSE),
  [OpenReel](https://github.com/Augani/openreel-video/blob/main/LICENSE),
  [HyperFrames](https://github.com/heygen-com/hyperframes/blob/main/LICENSE),
  [Clypra](https://github.com/AIEraDev/Clypra/blob/master/LICENSE),
  [AbsentMotion](https://github.com/Comett1225/AbsentMotion/blob/main/LICENSE),
  [LibreCuts](https://github.com/tharunbirla/LibreCuts/blob/main/LICENSE),
  [Omniclip](https://github.com/omni-media/omniclip/blob/main/LICENSE),
  [Revideo](https://github.com/midrender/revideo/blob/main/LICENSE),
  [mediabunny](https://github.com/Vanilagy/mediabunny/blob/main/LICENSE),
  [Diffusion Studio core](https://github.com/diffusionstudio/core/blob/main/LICENSE),
  [Twick (SUL)](https://github.com/ncounterspecialist/twick/blob/main/LICENSE.md),
  [OpenVideo License](https://github.com/openvideodev/react-video-editor/blob/main/LICENSE),
  [Kimu (AGPL/comercial)](https://github.com/trykimu/videoeditor/blob/main/LICENSE.md),
  [WeftCut](https://github.com/WeftCut/WeftCut/blob/main/LICENSE),
  [CartCut](https://github.com/cartesiancs/cartcut/blob/main/LICENSE),
  [Cutia](https://github.com/msgbyte/cutia/blob/main/LICENSE),
  [Donkey](https://github.com/DonkeyCut/Donkey/blob/main/LICENSE),
  [OpenMotion](https://github.com/nexu-io/openmotion/blob/main/LICENSE),
  [pycaps](https://github.com/francozanardi/pycaps/blob/main/LICENSE),
  [pyJianYingDraft](https://github.com/GuanYixuan/pyJianYingDraft/blob/main/LICENSE).
- Registro npm (`license`): `@xzdarcy/react-timeline-editor` MIT, `jassub` (expressão LGPL/FTL/MIT…), `mediabunny`
  MPL-2.0, `@clypra-studio/engine` MIT, `@revideo/core` MIT, `@motion-canvas/core` MIT, `@diffusionstudio/core` MPL-2.0.
- Estrelas e datas: busca do GitHub (`search/repositories`), consultada em 20/12/2026.
- Fontes e SFX do FableCut: [`library/fonts/LICENSES.md`](https://github.com/ronak-create/FableCut/blob/main/library/fonts/LICENSES.md)
  e [`library/sfx/README.md`](https://github.com/ronak-create/FableCut/blob/main/library/sfx/README.md).
- APIs:
  [Shotstack preços](https://www.shotstack.io/pricing),
  [Shotstack (Wireflow)](https://www.wireflow.ai/blog/shotstack-pricing),
  [Creatomate preços](https://creatomate.com/pricing),
  [JSON2Video planos](https://json2video.com/docs/v2/reference/credits/plans),
  [JSON2Video FAQ](https://json2video.com/docs/v2/reference/credits/faq).
- GSAP:
  [licença Standard No Charge](https://gsap.com/community/standard-license/),
  [Webflow torna o GSAP grátis](https://webflow.com/blog/gsap-becomes-free),
  [Motion: GSAP vs Motion](https://motion.dev/docs/gsap-vs-motion).
- No repositório do app: `cortes_app/renderizar.py` (filtro `ass=legendas.ass:fontsdir=fontes`), `cortes_app/legendas.py`
  (`[V4+ Styles]`), `docs/OPENCUT.md`, `docs/CELULAR.md` e `docs/DESTAQUE_CUT.md`.
- Cópias de trabalho desta pesquisa (READMEs, `package.json` e árvores de arquivos):
  `/tmp/claude-0/-home-user-Videos/ebd10966-07d8-5291-b195-9b5891e6238c/scratchpad/pesquisa_capcut/readmes/`,
  `.../pesquisa_capcut/trees/` e `.../pesquisa_capcut/fcsrc/`.
