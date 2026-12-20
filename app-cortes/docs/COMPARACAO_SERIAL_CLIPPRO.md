# Destaq × Serial ClipPRO 3.6.0 — o que já temos (agente de premissas, 20/12)

Fonte do concorrente: os 3 prints (61–63.webp) e o código público deles, lido numa cópia rasa em
`scratchpad/clippro/repo_ext` (github.com/denishark333/SerialClipPRO-Local-AI, commit 05317bd de 18/12, versão 3.6.0).
**Licença conferida: MIT** ("Copyright (c) 2026 SerialHealer"). Já damos crédito a eles em `app-cortes/TERCEIROS.md:3`
(a divisão em planos com `scdet` veio do `core/planos.py` deles).

Nosso código: árvore de trabalho atual (HEAD a41cd66 + mudanças da 1.7.2 em andamento por outro agente; os números
de linha podem andar um pouco). Nada foi editado no repositório.

Contexto importante: **já houve uma comparação com uma versão anterior deles** (lista G1–G12 em
`docs/PLANO_1.4_A_1.6.md:72-87`). Feitos desde então: G1 Meus trechos, G2 logo PNG, G3 exportar, G4 testes + CI,
G6 diagnóstico, G7 previsão aprendida. **Ainda abertos:** G5 (Ed25519), G8 (mais sugestões), G9 (sob demanda),
G10 (IA local por placa), G11 (Webcam + Conteúdo/React), G12 (inglês).

---

## 1. Item por item

| # | Item do ClipPRO | Nós | Onde (nosso código) | O que falta |
|---|---|---|---|---|
| 1 | Grátis, código aberto MIT | **NÃO (por escolha)** | produto vendido; repositório público hoje | é decisão de negócio, não falta. Ver "premissa de venda" no fim |
| 2 | App Windows em PT e EN | **EM PARTE** | só PT. Nenhum i18n em `web/src` (nenhum `i18n`/idioma); Whisper fixo `language="pt"` (`transcrever.py:655`, `narracao.py:228`, `ditado.py:31`) | interface EN e transcrição/textos em outros idiomas |
| 3 | Whisper e render sempre no PC | **TEMOS** | `transcrever.py` (faster-whisper large-v3-turbo, `config.py:31`), render FFmpeg local (`renderizar.py`) | — |
| 4 | Sob demanda (não baixa a VOD, lê áudio da fonte, baixa só os cortes) | **NÃO TEMOS** | link baixa inteiro com yt-dlp (`pipeline.py:576-700`); `--download-sections` só em memes/música/referências (`memes.py:671`, `musica_yt.py:370`, `referencias.py:376`). Descartado em 13/12 para YouTube (`ROADMAP.md:108`) e reaberto como G9 | ler o áudio pela URL + baixar só os trechos |
| 5 | Arquivo local ou link YouTube/Twitch/Kick | **TEMOS** | detecção `servidor.py:1340`, `web/src/lib/plataforma.ts:11-12`; yt-dlp aceita os três; Drive também (`drive.py`) | eles têm queda própria do Kick (`core/kick.py`) e recusam live em andamento com aviso claro (`downloader.recusar_live`) — conferir se o nosso dá erro claro numa live ao vivo |
| 6 | 4 modos: Híbrido, Aprofundado, Picos de áudio, Meus trechos | **TEMOS EM PARTE (equivalente)** | Com IA (Claude: `selecionar.py`), Sem IA (`heuristica.py` — já soma energia da fala, risada/grito, som alto sem fala: `heuristica.py:9-10, 317-330`), Meus trechos (`editor_api.py:295-354`) | não há um "Aprofundado" (mais tempo/mais candidatos) nem um "só picos de áudio" separado — o nosso Sem IA já cobre picos, então não faz falta |
| 7 | Juntar trechos de até 5 vídeos | **TEMOS** | `editor_api.py:23` (`MAX_VIDEOS_MANUAL = 5`); a IA também monta compilado (`selecionar.py:95`) | — |
| 8 | Até 50 cortes por execução com nota e justificativa | **EM PARTE** | 4 notas 0-100 + motivo por corte (`selecionar.py:24-36, 103-107`); 5 + 2 reservas (`config.py:42-45`); 1.7.2 põe o lote por canal (`canais.py:106`) | G8 "Mostrar mais sugestões" (~15–20) não feito; nota não aparece para o Sem IA do mesmo jeito |
| 9 | Composição Webcam + Conteúdo, React, Podcast, rosto + ajuste manual | **EM PARTE** | Auto / Rosto / Dois rostos (= podcast) / Fundo desfocado (`web/src/pages/Estudio.tsx:156-161`, `renderizar.py:100-135, 1009-1210`); rosto seguido (`rostos.py:227-240`); modo por corte na revisão (`CartaoCorte.tsx:26,75`) | Webcam + Conteúdo e React (G11); **arrastar o recorte à mão** (só escolhemos o modo) |
| 10 | Legendas: 9 fontes, 10 cores, tamanho/posição, guia das áreas seguras | **TEMOS (melhor)** | 15 estilos (`config.py:162-166`), 8 famílias de fonte (`legendas.py:151-156`), cor livre, tamanho/posição (`config.py` APARENCIA.legenda), áreas de TikTok/Reels/Shorts (`components/SobreposicaoZonas.tsx`), jeito de falar, hotwords, emoji, bipe disfarçado | — |
| 11 | Logo própria em PNG, sem marca do app | **TEMOS** | `components/LogoCanal.tsx`, `pacote_canal.py:114`, render com queda segura `renderizar.py:2084`; nunca pomos marca do app | — |
| 12 | Revisão: texto, título, início/fim, enquadramento | **TEMOS** | gancho/descrição (`CartaoCorte.tsx:477-484`), início/fim na onda (`lote/editor/AjusteTrechos.tsx`), modo por corte (`CartaoCorte.tsx:75`), legenda (`LegendaCorte.tsx`), desfoque (`DesfoqueCorte.tsx`) | ajuste fino da posição do recorte (ver #9) |
| 13 | Edição: velocidade, rampa, replay, congelar, zoom, tremor, transições na linha do tempo | **EM PARTE (quase tudo)** | `editor_render.py:29-37` (velocidade 0,5-2x, replay, congelar, zoom de impacto, tremor, 5 transições, efeito pronto); tela `lote/editor/EfeitosCorte.tsx` | **rampa de velocidade** (aceleração gradual) |
| 14 | Título, descrição, hashtags pela IA no idioma da live | **TEMOS (só PT)** | com IA (`selecionar.py:103`) e SEM IA (`textos.py:1, 356, 376`) + comentário para fixar (H1) | outros idiomas |
| 15 | NVENC / AMF / Quick Sync com CPU de reserva | **TEMOS (melhor)** | `midia.py:549-560`; teste real da placa que escolhe CPU se for mais rápida (`placa_video.py:656`) | — |
| 16 | Cache: rodar a mesma VOD não refaz a análise | **EM PARTE** | transcrição em cache (`transcrever.py:78-86`), rostos/cenas/vozes em cache (`rostos.py:431`, `cenas.py:82`, `vozes.py:106`) | a escolha pela IA é refeita (gasta Claude de novo); não guardamos o resultado da seleção |
| 17 | Atualização no app com assinatura Ed25519 | **EM PARTE** | atualização no app com volta automática se falhar (`atualizador.py:1-10`) — melhor que a deles nesse ponto | **sem assinatura**: só `testzip()` (`atualizador.py:168`); confia no GitHub + `github_token.txt` (`atualizacao.py:27`). G5 desenhado em `PLANO:89-99`, não feito |
| 18 | Testes automatizados e validação do instalador no Actions | **EM PARTE** | `.github/workflows/ci.yml` (Ubuntu: rápido+API+mídia+build web) e `versao.yml` (Ubuntu com lentos + **windows-latest**) | não validamos o **instalador** (`instalar.bat`/`instalador.py`) no Actions; sem lint |
| 19 | Escolha da IA: local (Ollama) padrão, API (Gemini, Nemotron), conta ChatGPT, endpoint OpenAI-compatível | **EM PARTE** | Claude por assinatura, por chave de API (com Opus/Sonnet/Haiku e custo) ou Sem IA (`config.py:20-26`, `components/AcessoClaude.tsx`, `CustoIA.tsx`) | nenhuma IA local; nenhum outro provedor; nenhum endpoint próprio. 1.7 planejada (`PLANO:240-256`) e empurrada |
| 20 | Só o texto sai do PC; API key no cofre do Windows | **EM PARTE** | só texto vai ao Claude (sim). Mas as chaves ficam **em texto puro**: `anthropic_api_key` em `dados/config.json` (`config.py:26`, gravada em `servidor.py:260-270`), ElevenLabs/VoiceStudio em `dados/voz/segredos.json` (`voz_elevenlabs.py:75`), token do GitHub em `github_token.txt` (`atualizacao.py:27`), cookies em arquivo. Já não vão para pacote/log (`pacote_canal.py:8,51`) | cofre do Windows |
| 21 | Templates sem webcam: moldura branca, preta, fundo desfocado | **EM PARTE** | fundo desfocado (`renderizar.py:100-135`, layout "cinema") | molduras lisas branca/preta |
| 22 | Recorte da tela (FPS, minimapa, chat, placar acima do vídeo) | **NÃO TEMOS** | — | só interessa a gamer/streamer |
| 23 | Efeitos: Raiva, Seta, Círculo, Título temporário, To Be Continued | **EM PARTE** | Seta e Círculo (`animacoes.py:30-36`), 87 efeitos prontos (`efeitos_prontos/lista.json`), congelar (base do TBC), memes por emoção incl. "raiva" (`efeitos.py:725`) | Raiva (vermelho + tremor), Título temporário com entrada, To Be Continued com música |
| 24 | Título com fonte própria e 5 estilos | **TEMOS** | 6 estilos de gancho (`config.py:168`), fonte escolhida (`config.py` APARENCIA.titulo.fonte) | importar uma fonte .ttf da pessoa (nem eles parecem ter; "própria" = escolhida) |
| 25 | Temas Claro, Escuro e Sistema | **EM PARTE** | 4 temas, **todos escuros** (`web/src/index.css:11, 53, 95, 138`; `lib/tema.ts:3`) | tema claro e "seguir o Windows" |
| 26 | Prévia do corte na galeria ao parar o mouse | **NÃO TEMOS** | Meus cortes toca ao clicar (`pages/MeusCortes.tsx:165`); nenhum `onMouseEnter` de vídeo | hover com vídeo mudo |
| 27 | Mais tempo por bloco na IA local (PC fraco) | **N/A** | não temos IA local | entra na 1.7 (tempo limite adaptado à máquina) |
| 28 | Encoder da placa trava → passa para o seguinte sozinho | **TEMOS** | `renderizar.py:694-788` (refaz no processador, lembra que a placa travou no lote, modo seguro) | eles tentam a próxima PLACA antes da CPU; num PC normal só existe uma placa, então empata |
| 29 | Instalador sem assinatura (SmartScreen); candidatura SignPath | **IGUAL (também não temos)** | `instalar.bat` + `instalador.py`, sem assinatura | ver "Assinatura do instalador" abaixo |

**Placar:** TEMOS 12 · EM PARTE 13 · NÃO TEMOS 3 (sob demanda, recorte da tela, prévia no hover) · N/A/negócio 2.

### Detalhe que vale contar à dona: o "sob demanda" deles tem preço
O modo Híbrido deles (`core/hybrid.py:planejar_janelas`) **não escuta a VOD inteira**: escolhe até 40 janelas de
90 s (1/3 espalhadas no tempo, 2/3 em volta dos picos de áudio) = no máximo ~60 min de áudio. Numa live de 8 h, uns
85% do conteúdo nunca é transcrito. Nós transcrevemos tudo. Por isso o "sob demanda" bom para nós é diferente
(seção 2, item E).

---

## 2. O que não temos: vale a pena? em que ordem

Olhando como a dona (vai vender e quer o app neutro), como o Danilo (US$ 10/mês de IA no máximo, PC dele) e como os
clientes simulados da auditoria (podcast, streamer, receitas, fitness, outro motorista).

### FAZER JÁ (próximo ciclo, antes de vender)

**A. Segredos no cofre do Windows** — pequeno (1–2 dias), alto valor, nenhum risco para o vídeo.
- Hoje a chave da Anthropic do cliente está em texto puro no `config.json`, ao lado de `segredos.json` e do
  `github_token.txt`. Qualquer programa do usuário, backup do D: ou "manda a pasta dados pra eu ver" leva as chaves.
  Num produto vendido, a chave é do cliente (dinheiro dele): vazar é suporte e reputação.
- Como: Gerenciador de Credenciais do Windows (CredWriteW/CredReadW via `ctypes`, sem biblioteca nova, como o
  `core/cofre.py` deles), com **migração** automática (lê o arquivo antigo, grava no cofre, apaga a chave do arquivo)
  e **reserva** se o cofre falhar (DPAPI `CryptProtectData` num arquivo, que também é só do usuário). O cofre fica no
  perfil do Windows (C:), mas são bytes — **conferir com a dona se entra como exceção à REGRA 0** (como o VC++ e o
  atalho); a alternativa 100% D: é DPAPI em arquivo no D:, que protege igual contra cópia da pasta.
- Ponto do pacote do canal: as chaves continuam NUNCA viajando (já é assim, `pacote_canal.py:8`).
- Atenção: o Claude Code guarda a credencial da assinatura em `CLAUDE_CONFIG_DIR` (no D:) — isso é do Claude Code,
  não nosso; só documentar.

**B. Atualização assinada (Ed25519, o G5 já desenhado)** — fazer **junto** da troca do canal de atualização do
produto vendido, que já é obrigatória (auditoria P13: o cliente não tem como cumprir o token do GitHub).
- Hoje quem conseguir publicar no repositório/branch (ou um token vazado) manda código para todos os PCs, e o app
  roda sem perguntar. Com clientes pagando, isso é o maior risco técnico do produto.
- Ideias boas do código deles (MIT, reescrever do nosso jeito com crédito): a assinatura cobre **versão + nome do
  arquivo + SHA-256** (impede servir uma versão antiga assinada como nova), e o app conhece **duas chaves públicas**
  (principal + reserva guardada fora do PC) para trocar de chave sem perder as instalações. A biblioteca `cryptography`
  resolve a verificação; o nosso atualizador roda "só com a biblioteca padrão" (`atualizador.py:1`) → verificar no
  app ANTES de chamar o atualizador, ou levar a `cryptography` no Python do app.

**C. Mais sugestões por lote (G8)** — pequeno, e a 1.7.2 (lote por canal) é o momento.
- O cortador de podcast quer 8–10 por episódio; o de live quer 15–30. Teto do lote por canal até ~20 e "Mostrar mais
  sugestões" com as notas que a IA já devolve. Não ir a 50: revisar 50 cortes é trabalho que ninguém faz.

### DEPOIS (em ordem)

**D. Camada de IA "compatível com OpenAI" + IA local (1.7)** — **subir para logo depois do Destaque Cut, ou
dentro dele.** Motivo novo: o **chat do Destaque Cut precisa de IA barata**; com Claude só, o Danilo (US$ 10/mês) e a
dona (limite estourado) não vão conversar com o editor à vontade. Regra do projeto: IA paga é "plus".
- Uma peça só de código resolve quase tudo: o `llama-server` do llama.cpp (o plano I1, no D:, Vulkan na RX 6600)
  **fala o formato da OpenAI**, igual a LM Studio, Ollama, OpenRouter e o Gemini (que tem endereço compatível). Então:
  cliente OpenAI-compatível com schema JSON obrigatório (eles dizem que sem schema "os modelos esquecem campos" —
  `core/provedores.py:1-5`) → opções: Local (nosso llama.cpp) / Claude (como hoje) / Chave de outro serviço
  (Gemini Flash-Lite é muito barato e tem cota grátis) / Endereço próprio (avançado).
- Continua valendo o portão I6: o teste de 13/12 deu 0/22 com Qwen 4B (`ROADMAP.md:113`). A IA local só vira
  padrão se ganhar do Sem IA no gabarito; até lá, Sem IA é o padrão e a local é "experimente".
- NÃO usar Ollama (instala no C:, já decidido em `PLANO:241`). NÃO copiar o login da conta do ChatGPT deles: é um
  programa da OpenAI para apps de **código aberto**; o Destaq é vendido.
- Cota grátis do Gemini: conferir os termos de uso (na cota grátis o Google pode usar os dados) e avisar na tela.

**E. Sob demanda para links longos (G9) e lives** — junto da fase "monitor de lives", não antes.
- Para o Danilo (vídeos dele, no PC) não muda nada. Para o cliente streamer/cortador, uma VOD de 6–8 h ocupa
  10–30 GB e horas de download: aí é decisivo.
- Fazer melhor que eles: ler **só o áudio** pela URL direta (barato), **transcrever tudo** (não amostrar), e baixar só
  os trechos escolhidos com `--download-sections` (que já usamos em memes). Rosto/placa só nos trechos baixados.
  Ideias deles para reaproveitar: detectar "confirm you're not a bot" do YouTube e não insistir
  (`core/downloader.py:20-30`), recusar live em andamento com aviso.

**F. Modos de streamer: Webcam + Conteúdo, React, recorte da tela (FPS/chat/placar), molduras branca/preta** — com
o item E, como um pacote "cortes de live". O `core/webcam.py` deles tem uma lógica bem pensada por cena (webcam que
muda de lugar, câmera em tela cheia, sem webcam → só conteúdo; não confundir retrato de jogo com pessoa): boa
referência de regras, escrever do zero. As **molduras lisas** são baratas e servem a qualquer canal: podem entrar
antes, no editor.

**G. Efeitos que faltam (rampa de velocidade, Raiva, Título temporário, To Be Continued)** — dentro do Destaque Cut,
baixo custo (já temos tremor, congelar, ASS desenhado). O `core/sobreposicoes.py` e `core/efeitos.py` deles (Raiva =
avermelhado + tremor contínuo + bordas escuras; TBC = imagem congelada + seta entrando) dão as receitas.

**H. Tema claro + "seguir o Windows"** — barato (os temas já são variáveis CSS em `index.css`), mas precisa de
passada do crítico de interface (contraste do coral sobre branco, prévias de vídeo, sombras). Quem edita de dia em
notebook pede. Um tema claro (versão clara do Brasa) + "Sistema"; não 4 claros.

**I. Prévia no hover na galeria (Meus cortes e revisão)** — meio dia; vídeo mudo em loop ao parar o mouse, com
`preload="none"` para não pesar num PC fraco.

**J. Cache da seleção** — guardar o resultado da IA por (vídeo, canal, regras, modelo); refazer o lote não gasta
Claude de novo. Barato, e ajuda o Danilo com o limite.

**K. CI do instalador** — rodar `instalador.py` num `windows-latest` com os downloads pesados trocados por falsos,
mais um lint (ruff). Barato; pega o tipo de bug do FFmpeg master (1.6.2.3) antes de chegar ao Danilo.

**L. Assinatura do instalador (SmartScreen)** — antes de vender, mas não agora. A SignPath Foundation é **só para
código aberto**: não serve para nós. Opções pagas (certificado de assinatura de código ou serviço de assinatura na
nuvem da Microsoft) — conferir preço e se aceita pessoa/empresa do Brasil quando chegar a hora. Lembrete: hoje o
instalador é um `.bat`, que o Windows e antivírus também olham torto; um instalador `.exe` assinado melhora a
primeira impressão do cliente.

### NÃO FAZER (por enquanto)

**M. Interface em inglês (G12)** — não agora. O mercado do Destaq é o Brasil; o custo é alto (centenas de textos na
interface, textos queimados no vídeo, ganchos sem IA, heurística e léxicos em português, Whisper fixo em PT) e cada
versão nova dobra a revisão dos textos. Só barato e útil: quando mexer em transcrição, deixar o idioma da fala como
opção do canal (pt padrão; es/en para quem corta conteúdo de fora). Reavaliar se aparecer cliente de fora.

**N. Juntar 50 cortes, "Aprofundado", "Picos de áudio" como modo separado** — o nosso Sem IA já usa picos; mais
modos = mais escolha confusa no Estúdio.

---

## 3. Premissa de venda (o elefante)

Existe um concorrente **grátis, aberto, com IA local e bem feito** que sai em post de rede social. Quem procura
"cortes de live" vai achar o ClipPRO primeiro. O Destaq não ganha brigando no terreno deles (cortes de live de
streamer); ganha no que eles não fazem: **criador que grava o próprio conteúdo** (celular, GoPro, vlog, podcast,
receita, treino) e quer **o vídeo pronto para postar com privacidade e publicação planejada**, sem precisar de IA.
Recomendação: o site e a página de venda devem dizer isso claramente, e o pacote "cortes de live" (E + F) vira uma
fase posterior, não a promessa principal.

---

## 4. O que temos que ELES NÃO têm (para o site)

1. **Funciona bem sem IA nenhuma**: escolhe os cortes, escreve gancho, descrição e hashtags sozinho no PC
   (`heuristica.py`, `textos.py`). Eles precisam do Ollama rodando (ou de uma chave) para escolher automaticamente.
2. **Privacidade automática**: placa de carro borrada desde o primeiro quadro, rostos de outras pessoas borrados,
   palavrão com bipe e legenda disfarçada (C*RALHO), endereço/telefone/CPF escondidos (`placas.py`, `rostos.py`,
   `efeitos.py`).
3. **Edição completa do vídeo longo do YouTube** (16:9 ou 9:16, capítulos, J-cut, música) **e narração com voz**,
   além dos cortes — eles só fazem cortes verticais.
4. **Feito para quem grava o próprio conteúdo**: celular com HDR acertado, GoPro (junta capítulos, marcas HiLight,
   vistas estrada/interior), limpeza da voz (ronco, vento, chiado).
5. **Do corte à postagem**: horários do dia, agenda, tela "Hoje", texto pronto com comentário para fixar, envio para o
   celular por QR no Wi-Fi, versão curta até 2:59 e resultados dos posts.
6. **Canais separados**: cada canal com as suas regras, referências, estilo, @ e logo, e pacote para levar o canal
   para outro PC.
7. **Caixa de ferramentas criativa pronta**: 15 estilos de legenda no jeito de falar da pessoa, pop-ups de valores,
   música do YouTube no ritmo da batida, biblioteca de memes e 87 efeitos e sons prontos.
8. **Atualização que se desfaz sozinha se der errado** e "Testar minha placa de vídeo", que escolhe placa ou
   processador pelo que for mais rápido naquele PC.

---

## 5. Trechos deles que poderíamos aproveitar (MIT, com crédito em TERCEIROS.md; nada copiado agora)

| Ideia | Arquivo deles | Para quê |
|---|---|---|
| Cofre do Windows via advapi32 sem dependências | `core/cofre.py` | item A |
| Assinatura de versão+arquivo+SHA-256, duas chaves (principal/reserva) | `core/atualizacao.py:1-20, 72-80` | item B |
| Cliente OpenAI-compatível com schema obrigatório, limite de pedidos por minuto | `core/provedores.py` | item D |
| Janelas de áudio sob demanda (cobertura + picos) — usar só a ideia de ler pela URL | `core/hybrid.py` | item E |
| Regras de cena da webcam / React | `core/webcam.py`, `core/composition.py`, `core/estudio.py` | item F |
| Desenhos ASS de Seta/Círculo/TBC, Raiva | `core/sobreposicoes.py`, `core/efeitos.py` | item G |
| Detecção do bloqueio "not a bot" e recusa de live ao vivo | `core/downloader.py:20-38` | item E / robustez |
| Textos PT/EN em tuplas por chave, idioma do sistema | `core/textos.py`, `core/interface.py:27-66` | se um dia fizer M |

Antes de aproveitar qualquer coisa: conferir que o arquivo é deles (há uma pasta `third_party/` com outras licenças,
listadas em `THIRD_PARTY_LICENSES.md`) e manter o aviso MIT, como já fizemos em `TERCEIROS.md`.
