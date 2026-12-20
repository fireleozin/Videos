# Concat (jub0t/concat) — avaliação técnica e de premissas (20/12/2026)

Cópia avaliada: `/home/user/jub0t/concat`, clone raso (1 commit), último commit `08b59d7` de 19/12/2026
("a project keeps the effects it uses…"), versão 0.2.14 (`src/Cargo.toml`). Nada foi instalado nem executado; não
compilei (Rust + FFmpeg 7 + Slint é um build pesado) e não consegui listar as releases (a API do GitHub está bloqueada
nesta sessão). Tudo abaixo vem da leitura do código e dos documentos.

## Resumo em 8 linhas

- É um **editor de vídeo completo e maduro**, em **Rust** (≈ 269 mil linhas, 24 crates) com janela em **Slint** no
  PC e um **app Android nativo em Kotlin/Jetpack Compose** (≈ 11 mil linhas) sobre o mesmo motor. Não é Tauri nem web.
- **Edita e exporta no próprio celular, sem PC e sem internet** (FFmpeg com MediaCodec, legendas com whisper.cpp no
  aparelho). HDR (HLG/PQ), HEVC, 10 bits, proxies para 4K.
- **Não tem chat com IA dentro do app.** A "IA que edita" é um **servidor MCP** (`concat --mcp`) para um agente de fora
  (Claude Code/Desktop) — **só no PC**; no Android não existe MCP nem API.
- **Não faz** as regras do canal: sem desfoque automático de placa, sem bipe de palavrão, sem a nossa legenda branca.
- **Licença tripla:** AGPL-3.0 (padrão), "Free Licence" (código fechado grátis enquanto a receita for < US$ 100 mil/ano,
  com "Powered By Concat" visível) e comercial anual (preço sob consulta).
- **A Free Licence NÃO resolve a regra "nada AGPL no repo" enquanto o nosso repo for público**: ela só permite
  distribuir o código **compilado** e manter a fonte **privada**. Colocar o código dele no GitHub público só é possível
  sob a AGPL.
- **Sem relação com o OpenCut** (autores, licenças e código diferentes; não é fork nem renomeação).
- **Recomendação:** usar o Concat **como programa separado e sem mexer nele** (teste já no S26 Ultra e no PC; no PC,
  opcionalmente controlado via MCP/JSON-RPC). **Não copiar código.** O chat e as regras do Destaque Cut continuam nossos.

---

## 1. O que ele faz, estado e plataformas

### Funções (README.md, linhas 49–80)
- Corte multipista, várias linhas do tempo por projeto, trim/ripple/split exatos no quadro, linha do tempo magnética.
- **Legenda automática** local (whisper.cpp, e Parakeet via ONNX — `THIRD_PARTY_NOTICES.md` l. 39–80), estilizada,
  com **palavras em outra cor** (`title_style_words`, `docs/MCP.md`) — dá para fazer "dinheiro verde" à mão/por agente.
- Isolamento de voz / limpeza (DeepFilterNet), TTS e clonagem de voz (**só no PC**, README l. 65).
- Remoção de fundo, chroma key, máscaras com keyframes que **seguem o objeto** (`concat-vision/src/brush.rs` l. 24,
  `lib.rs` l. 38 — rastreio de cantos), detecção de rosto (`concat-vision/src/faces.rs`).
- 100+ efeitos/filtros/transições, 25 efeitos sonoros, animações de entrada/saída/loop, keyframes com curvas, rampas de
  velocidade, congelar, reverso, estabilizar, "Enhance" até 2K, títulos e formas, templates.
- Exporta H.264/HEVC/AV1 no codificador de hardware, até 4K60 10 bits; **HDR mantido ou convertido para SDR**
  (`concat-export/src/lib.rs` l. 587 e 2056).
- Proxies embutidos para 4K fluido (README l. 76).
- **Não encontrei** (grep em `src/crates`): bipe/censura de palavrão, detecção de placa, conversão "R$ / número em
  algarismo", nada de "HyperFrames". Não há LLM embutido (nenhuma chamada a OpenAI/Anthropic/Ollama).

### IA e MCP (`docs/MCP.md`, `src/crates/concat-mcp`)
- ~60 ferramentas: projetos, importar mídia, cortar, títulos, legendas, keyframes, efeitos, máscaras, `preview_frame`
  (o agente "vê" o quadro), exportar com progresso.
- Modo `window` (pela janela aberta) ou `headless` (motor sem janela). O agente **não edita o projeto aberto na tela**
  ("live mode" planejado, #337 — `docs/MCP.md` l. 49).
- O agente grava só dentro da pasta do usuário (C:\Users\…) a menos que se defina `CONCAT_MCP_ROOTS` (l. 47) — relevante
  para a REGRA 0 (tudo no D:).
- Quem "pensa" é o agente externo (Claude etc.), ou seja, **custa assinatura/API** — o oposto da decisão "IA paga é um
  plus". E **não existe no Android**: nenhum arquivo do `android-native` menciona automação/MCP.

### Stack
- Rust 2024 (rust-version 1.95), FFmpeg 7 (LGPL, sem processo `ffmpeg` externo), wgpu (DX12/Vulkan/Metal), ONNX Runtime
  (DirectML no Windows, NNAPI no Android), whisper.cpp. Janela do PC em **Slint (GPL-3.0)**.
- Android: Kotlin + Compose (`android-native/README.md`), motor via UniFFI (`src/crates/concat-mobile`), minSdk 26,
  targetSdk 35, só arm64 (`android-native/app/build.gradle.kts` l. 26–41).

### Windows e Android "de verdade"?
- **Windows x86_64:** setup (Inno, instala por usuário em `%LOCALAPPDATA%\Programs` = **disco C:**) e `.msi`; **sem
  assinatura de código** (SmartScreen: "Mais informações › Executar assim mesmo") — `CODE_SIGNING.md`. Há **build
  portátil em zip**: com uma pasta `portable` ao lado do .exe, nada é gravado fora dela (`concat-host/src/dirs.rs`
  l. 15–19, 272) → dá para deixar tudo no D: (REGRA 0), inclusive os modelos.
- **Android:** é release oficial, com APK assinado (`.github/workflows/release.yml`), editor, legendas no aparelho,
  exportação em serviço de primeiro plano (`export/ExportService.kt`). **Sinais de imaturidade:** o crate do motor no
  celular se descreve como "Spike" (`concat-mobile/src/lib.rs` l. 4); o APK arm64 que vai para o celular **não é
  testado automaticamente**, só o x86_64 no emulador (`CODE_SIGNING.md` l. 24); TTS só no PC.
- Mesmo formato de projeto em todas as plataformas (README l. 80).

### Maturidade
- Beta (README l. 89), versão 0.2.x, **um dono só** (Jareer Abdullah) com contribuições; muito ativo (commit ontem),
  ~28 mil estrelas, código muito bem comentado e com testes/CI sérios. Risco de "projeto de uma pessoa": pode mudar de
  licença em versões futuras (as já publicadas ficam com a licença que tinham — `LICENSE-FREE.md` §8).

### Desempenho 4K HEVC HDR
- No papel está bem servido: decodificação por hardware (hwaccel no PC, MediaCodec no Android —
  `concat-media/src/decode.rs` l. 783), proxies, compositor na GPU, HDR preservado. **Não medi** (sem build). No S26
  Ultra deve ser o melhor caso possível; HEVC HDR da HERO8 não existe (HERO8 grava H.264 SDR), o HDR viria do celular.

### Privacidade / rede (`CODE_SIGNING.md` "What Concat sends")
- Só sai rede quando o usuário pede: checar atualização (GitHub) e baixar modelos (espelho nas releases do GitHub,
  Hugging Face, hf-mirror). API remota desligada por padrão e só em 127.0.0.1 com token. **Sem telemetria.** O grep de
  hosts no código bate com isso (huggingface.co, github.com, hf-mirror.com; o resto é teste/exemplo).

---

## 2. Licença em português simples

Arquivos: `LICENSE` (AGPL-3.0-or-later), `LICENSING.md`, `LICENSE-FREE.md`, `LICENSE-COMMERCIAL.md`, `CLA.md`,
`TRADEMARK.md`, `THIRD_PARTY_NOTICES.md`.

| Queremos… | Pode? | Sob qual licença / condição |
|---|---|---|
| **Usar o app oficial** (PC e celular), inclusive para o canal (trabalho) | **Sim, grátis** | AGPL. Os vídeos são nossos (`LICENSING.md`). |
| Nosso app **abrir/controlar o Concat oficial** como programa separado (MCP/JSON-RPC, arquivos) | **Sim** | Programas separados conversando por protocolo não "contaminam" o nosso código. Se nós **distribuirmos** o binário dele junto, temos que oferecer a fonte dele (basta apontar para o GitHub/concatapp.com) e não podemos chamar de nosso. O mais simples: o usuário baixa do site oficial. |
| **Copiar/modificar código dele dentro do nosso repo público** | **Só sob AGPL** | A AGPL exigiria abrir o nosso produto inteiro sob AGPL (inclusive para quem usa via rede). Viola a regra do projeto. |
| Usar o código num **produto fechado**, vendido | **Sim, grátis, com condições** (Free Licence) | Receita total **< US$ 100 mil/ano** (soma de TUDO o que "você" fatura no ano + investimento de 3 anos, de todas as empresas ligadas — §1); "**Powered By Concat**" com link visível no app (até 2 cliques) e no site (§4.1); nome/logo próprios (§4.3); produto final, nunca biblioteca/SDK/API para terceiros (§4.4); atualizações e downloads de modelos em **servidores nossos**, não nos deles (§4.5); responder ao dono 1×/ano se perguntar (§4.6). Passou dos US$ 100 mil → 90 dias para comprar a comercial, ir para AGPL ou parar (§5). |
| …e manter esse código **no GitHub público** | **Não pela Free Licence** | Ela dá direito de distribuir **"as compiled code"** (§3.1) e de manter a fonte **privada** (§3.4); não dá direito de publicar a fonte. Fonte pública só sob AGPL. **Ou seja: a Free Licence só resolve a regra "nada AGPL no repo" se o código dele ficar num repo privado.** |
| Partes de terceiros | Atenção | **Slint** (a janela do PC) é GPL-3.0 → produto fechado precisa comprar licença do Slint ou usar a "royalty-free" com selo do Slint; o **app Android (Compose) não usa Slint**. Modelo de recorte de pessoas (RVM) é GPL → deixar de fora. FFmpeg LGPL (trocável). `concat-stretch` tem arquivos MPL-2.0. (`LICENSE-FREE.md` §7). Patentes de H.264/HEVC/AAC **não** estão cobertas por nenhuma das licenças. |
| Comercial | Pago, anual, preço sob consulta (e-mail) | Sem atribuição, sem limite de usuários; nunca perpétua (`LICENSE-COMMERCIAL.md` §4). |
| Marca | — | Não pode usar "Concat" no nome do produto (nem "Concat Pro"); pode dizer "compatível com Concat" / "abre projetos do Concat" (`TRADEMARK.md`). |

Observação: as contribuições externas entram como MIT-0 (`CLA.md`), por isso o dono pode relicenciar tudo — é isso
que torna a licença tripla válida.

---

## 3. Caminhos para agregar ao nosso projeto

### (a) Programa separado que o nosso app usa — **viável, risco baixo de licença**
- **No PC:** nosso app chama `concat --mcp headless` (ou a API JSON-RPC) para montar um projeto Concat a partir do
  nosso plano (cortes, textos, legendas com palavras coloridas), o Danilo ajusta à mão no Concat, exporta, e o nosso
  render aplica por cima **placa + bipe** (a legenda branca teria que ser feita lá, ou deixada para o nosso render).
  - Problemas: dois editores para ele aprender; a ida-e-volta (Concat → nosso render) recodifica o vídeo (perda e tempo);
    a legenda do Concat ≠ a nossa legenda branca; a placa desfocada só existe no nosso render, então a prévia dele não
    mostra a placa borrada; dependência de um projeto beta de terceiro cujo formato/API pode mudar (versão 0.2).
  - REGRA 0: usar o zip portátil no D: e `CONCAT_MCP_ROOTS=D:\…`.
- **No celular:** não há MCP/API no Android; a única integração seria por arquivo (projeto ou vídeo exportado
  compartilhado). Ele editaria **à mão** no Concat, sem chat e **sem placa/bipe** (o nosso motor ainda não roda no
  celular — plano B3 de `CELULAR.md`).
- **Esforço:** P para "usar como app à parte"; M para a ponte MCP no PC.

### (b) Incorporar código sob a Free Licence — **não recomendo**
- Exige repo **privado** (ou abrir tudo em AGPL), "Powered By Concat", servidores próprios para modelos/atualizações,
  trocar Slint, e o nosso stack é Python/React: o código Rust/Kotlin dele não encaixa sem reescrever a arquitetura.
  O único pedaço "aproveitável" seria o app Android inteiro como base de um app nosso — o que é um **fork** dele (um
  segundo produto, em outra linguagem), contrariando o "um núcleo, dois cascos" do `CELULAR.md`.
- Risco: limite de US$ 100 mil soma toda a receita da empresa da dona; versões futuras podem vir com outra licença;
  manutenção de um fork de 280 mil linhas de Rust por nós.
- **Esforço:** G+.

### (c) Só referência — **sim, sempre**
- Boa referência de produto para o celular (layout "prévia em cima, linha do tempo, ferramentas embaixo"), de lista de
  ferramentas de MCP (nosso "contrato de operações" do `DESTAQUE_CUT.md` §3.3 pode seguir a mesma ideia: cada ação do
  chat = um comando com esquema), de pasta portátil e de "sem telemetria". **Ideias** não são protegidas por licença;
  código, sim — nada de copiar trechos.

---

## 4. Premissas (no lugar do Danilo e da dona)

**O Concat resolve o que o Danilo fazia no CapCut pago (chat com IA editando)?** **Não.**
- O que ele pedia ao CapCut ("quando falar de grana deixa verde", "em tal momento coloca tal coisa") é **chat dentro do
  app**. O Concat não tem chat; precisa de um agente externo pago e só no PC. No celular, fora de casa — que é onde ele
  quer editar — não há IA nenhuma.
- Faltam as regras fixas do canal: placa desfocada desde o 1º quadro, bipe + "C*RALHO", legenda branca palavra por
  palavra com gírias, R$ e número em algarismo, verde automático. No Concat tudo isso seria manual a cada vídeo.
- O que ele **ganharia já** (e o CapCut grátis não dá): edição completa e exportação no celular, offline, sem marca
  d'água, sem conta, legenda automática no aparelho, 4K/HDR. Como **editor manual de bolso**, é provavelmente a melhor
  opção grátis hoje — vale ele testar no S26 Ultra.
- Para a dona: o PC dela tem o C: cheio — o instalador padrão grava no C:; usar só o **zip portátil no D:**.

**Substitui ou complementa o OpenCut?** Complementa como **ferramenta**, não substitui como **base de código**: a dona
decidiu "adaptar o OpenCut (MIT)" justamente para poder copiar/modificar e vender; o Concat não permite isso no repo
público.

| | **Concat** | **OpenCut** (olhada rápida em `scratchpad/opencut/repo`) |
|---|---|---|
| Licença | AGPL; Free (< US$ 100 mil, crédito, fonte privada); comercial paga | **MIT** — copiar/modificar/vender sem condições |
| Pode entrar no nosso repo público? | **Não** (só AGPL) | **Sim** (manter o aviso MIT) |
| Stack | Rust + Slint (PC) + Kotlin/Compose (Android) | Núcleo Rust + web (Next.js/TS) + desktop; "web, desktop e mobile" no README |
| Android nativo editando e exportando | **Sim**, em release (motor ainda "spike") | A confirmar pelo agente do OpenCut |
| Maturidade | Beta 0.2.14, commit 19/12, muitas funções, 1 dono | Último commit no clone: 24/09/2026 (ver avaliação própria) |
| Chat/IA | Só MCP externo, só PC | A confirmar |
| Nossas regras (placa, bipe, legenda branca) | Não | Não (teríamos de levar o nosso render) |
| Relação entre os dois | **Nenhuma**: autores, licenças e código diferentes; não é fork nem renomeação | — |

---

## Recomendação

1. **Agora (custo zero, nada no nosso repo):** o Danilo instala o **Concat oficial** no S26 Ultra (e, se quiser, no PC
   dele) e testa num vídeo real: fluidez, legenda automática em português, exportar 1 min em 1080p — isso também serve
   de **Passo 0 parcial** do `CELULAR.md` (mostra o que um S26 Ultra aguenta). Na dona, só o zip portátil no D:.
2. **Destaque Cut continua com o nosso motor** (chat + intérprete local + regras do canal) e a base de UI do OpenCut
   (MIT), como já decidido. **Nada de código do Concat.**
3. **Opcional, depois:** um botão "Abrir no Concat" no PC (ponte MCP/JSON-RPC) só se o Danilo gostar do Concat para os
   ajustes finos manuais; nosso render continua aplicando placa/bipe no final.
4. Reavaliar em 3–6 meses: se o Concat lançar "live mode" e chat próprio, ou se o motor Android deixar de ser "spike".

## Perguntas para a dona (máx. 3)

1. **Posso pedir ao Danilo para instalar o Concat oficial (grátis, sem conta, sem anúncios) no celular e testar num
   vídeo**, contando o que achou em comparação ao CapCut? (Não mexe em nada do nosso app.)
2. **Fora de casa, ele aceita por um tempo editar à mão no Concat (sem chat e sem placa/bipe automáticos)**, ficando o
   chat e as regras do canal para quando o nosso app chegar ao celular? Ou as regras têm que estar no celular desde o
   começo?
3. **O repo do app vai continuar público?** Se sim, código do Concat nunca entra (só o OpenCut, que é MIT). Se um dia
   virar privado e o produto for vendido, aceitaria mostrar "Powered By Concat" e o limite de US$ 100 mil/ano?
