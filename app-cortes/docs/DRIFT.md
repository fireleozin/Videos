# Drift (CutWire) + DriftScript: avaliação técnica e de premissas (20/12/2026)

Cópias avaliadas (só leitura, clones rasos com 1 commit cada; nada instalado nem executado; nada foi para o nosso repo):
- `/home/user/aval/drift`: github.com/CutWire-Studios/Drift, commit `df8d541` (21/12/2026, "chore(i18n): add keyframing
  rework strings"), última versão lançada **0.9.4** (`CHANGELOG.md` l. 5)
- `/home/user/aval/driftscript`: github.com/TyrionV8/DriftScript, commit `e776ff0` (03/11/2026), versão 0.1.0
  (`pyproject.toml`)

Não compilei o Drift (C++/Qt 6 com Skia, FFmpeg e ONNX Runtime é um build muito pesado). Também não consegui ver as
releases nem as estrelas pela API. Tudo abaixo vem da leitura do código e dos documentos.

## Resumo em 8 linhas

- O **Drift** é um **editor de vídeo completo e maduro**: C++/Qt 6, cerca de 408 mil linhas em `src/`. Está na
  **Microsoft Store, no Google Play e no Flathub**, e tem instalador `.exe` e **zip portátil** para Windows.
- **No Android, é o mesmo editor** (o mesmo código C++ compilado para o celular). Ele **edita e exporta no aparelho**,
  com codificador de hardware e um serviço em primeiro plano durante a exportação.
- Faz **legenda automática local** (Whisper com alinhamento por palavra), **edição pelo texto** (cortar palavras,
  tirar silêncio), 33 estilos de legenda ("hormozi", "one-word-color", "karaoke"), desfoque de rostos com rastreio,
  corte na batida e reenquadrar para vertical. **Não tem chat com IA dentro do app.**
- A IA entra por um **servidor MCP** que edita **o projeto aberto na tela** (o Concat ainda não faz isso). O MCP
  completo (stdio e sem janela) é **só para PC**. No Android, o servidor HTTP do MCP é compilado, mas não há agente lá.
- **Não faz as regras do canal:** nada de placa (só rostos), de bipe em palavrão ou da nossa legenda branca com
  dinheiro verde automático.
- **Licença GPL-3.0:** podemos usar e recomendar à vontade **como programa separado**. Copiar código para o nosso
  repo deixaria o nosso app inteiro GPL. Atenção: ele compila o **JUCE 8** (`juce_dsp`), que é **AGPLv3 ou
  comercial** (a conferir), mais um motivo para não puxar código dele.
- O **DriftScript** é um projeto pequeno: 1 autor, cerca de 2,8 mil linhas de Python mais uma tela web, v0.1.0, só
  Linux e NVIDIA. Ele **duplica o que o próprio Drift já faz** (transcrever, cortar palavras). É MIT de verdade, mas
  só serve como **ideia** (riscar em vez de apagar, acelerar em vez de cortar, "medidor de relevância").
- **Recomendação:** o Drift tem o mesmo papel do Concat, mas é **melhor candidato**: um **editor manual de bolso**
  para o Danilo testar no S26 Ultra e no PC, sem custo, sem conta e sem marca d'água. Ele **não substitui** o Destaque
  Cut (chat + regras do canal + nosso render) e **não vira base de código**. O OpenCut (MIT) continua como molde.

---

## 1. O que o Drift faz

### Funções (README.md l. 125–205, confirmadas por amostragem no código)
- Linha do tempo multipista, ripple, snap, congelar, multicâmera, keyframes com curvas, máscaras com rastreio
  (`docs/MCP.md` §Masks), mais de 150 transições e mais de 40 efeitos, 3D, Lottie, correção de cor com LUTs.
- **Legenda automática local:** Whisper, alinhador CTC por palavra, VAD Silero e separação de falantes
  (`docs/MCP.md` l. 438–494; `src/engine/ml/speech/transcription/WhisperTranscriber.cpp`). Roda via ONNX Runtime
  (`CMakeLists.txt` l. 380, 3986–4028). Os modelos são baixados no primeiro uso.
- **Edição pelo texto, nativa:** `transcribe`, `get_transcript`, `cut_words`, `keep_ranges`, `assemble` e
  `remove_silence` por VAD, com de-click automático e 1 passo de desfazer (`docs/MCP.md` l. 459–485). O
  `generate_subtitles` monta a legenda pelas palavras.
- **Estilos de legenda:** 33 pacotes, incluindo `hormozi`, `one-word-color`, `karaoke-highlight` e `word-background`
  (`docs/MCP.md` l. 1026). Dá para fazer o "dinheiro verde" à mão ou por agente, mas **não sozinho**.
- **Desfoque:** "blur every face in a clip in one click, each one tracked" (README l. 148). **Placa, não.** Um grep por
  `license plate`/`placa` em `src`/`docs` não acha nada. Placa só à mão, com máscara e rastreador.
- **Bipe/censura de palavrão:** não existe (grep `bleep|censor|profan` vazio).
- Outros: corte na batida, ducking, reenquadrar para vertical seguindo o rosto, vozes locais (Chatterbox) e na nuvem
  com chave própria (ElevenLabs/Fish), estabilizar, upscale.
- **Ainda não lançado** (só em `main`, `CHANGELOG.md` l. 11–35): projeto como pasta de JSON (`.driftproj`)
  sincronizado nos dois sentidos, `drift lint`, modelos ("Render with data"), fila e render farm, render sem tela
  (`--headless --render`).

### Maturidade
- Versão 0.9.4 lançada. Commit de 21/12 (ativo hoje). CHANGELOG organizado.
- Distribuído nas lojas oficiais (README l. 61–69) e traduzido para pt-BR (Weblate).
- Tem `tests/`, CI e dependências fixadas por hash (`third_party/sources.lock`).
- É mais maduro que o Concat (beta 0.2.x, motor Android "spike") e muito mais que o OpenCut (arquivado ou reescrito).

### Stack
- C++20, Qt 6/QML, Skia e OpenGL ES 3.0, FFmpeg 7.1/8.1, ONNX Runtime, JUCE (só `juce_dsp`, `CMakeLists.txt`
  l. 514–526), Lua, SDL3.
- Há também uma versão web/wasm (`wasm/`).

### Windows e a REGRA 0 (nada no C: no PC da dona)
- **Instalador** (Inno Setup): `DefaultDirName={autopf}\Drift`, ou seja, `C:\Program Files` por padrão
  (`installer/windows/Drift.iss` l. 43). A tela de pasta não está desativada, então dá para escolher o D:.
- **Microsoft Store (MSIX):** instala sempre no C:. Não usar no PC da dona.
- **Zip portátil x64:** existe (README l. 107). **Mas não há modo portátil de verdade.** Configurações, modelos
  baixados e caches vão para `AppData` (`QStandardPaths::AppDataLocation`, 72 usos em `src`; ex.:
  `src/engine/ml/vision/Restorer.cpp` l. 193). No Windows isso é `C:\Users\…\AppData`, e o Qt não segue a variável
  `APPDATA`. Algumas pastas de modelo podem ser mudadas por variável (`DRIFT_ALIGN_MODEL_DIR`,
  `DRIFT_FACE_MODEL_DIR` etc.).
- **Conclusão:** no PC da dona, o Drift viola a REGRA 0, a menos que se aceite uma junção (`mklink /J`) de
  `AppData\…\Drift` para o D:. No PC do Danilo, o C: é permitido.
- Para a RX 6600: exporta H.264/H.265 por AMF (`src/engine/encode/export/Exporter.cpp` l. 281–282).

### Android de verdade?
- **Sim.** A pasta `android/` é só a casca Java do app Qt: `DriftActivity`, `ExportService` (serviço em primeiro
  plano para exportar) e `Haptics`, entre outros. O editor inteiro é o mesmo C++.
- O `AndroidManifest.xml` declara `FOREGROUND_SERVICE_MEDIA_PROCESSING`, a escolha de arquivos pelo SAF e GL ES 3.0
  obrigatório.
- Decodifica HEVC por hardware (`hevc_mediacodec`, `src/engine/decode/hw/HwAccel.cpp` l. 418) e codifica por
  MediaCodec (`Exporter.cpp` l. 290).
- README l. 194: "Android is the same editor… export on the phone. Share straight from the app."
- **Não verifiquei** se a transcrição (ONNX) roda bem no celular nem o desempenho real. É isso que o teste no S26
  Ultra diria.

### 4K HEVC HDR
- **HEVC:** abre e exporta (x265, AMF, NVENC, QSV, MediaCodec), inclusive **H.265 10 bits** (`Exporter.cpp` l. 344).
- **HDR:** encontrei só a preservação das etiquetas de cor ao cortar sem recodificar (`src/engine/encode/MediaEditor.cpp`
  l. 1579–1584). **Não achei** conversão HDR→SDR no compositor (grep `tonemap|SMPTE2084|ARIB` vazio).
- O vídeo HDR do S26 pode sair lavado ou escuro na exportação comum. **Precisa de teste.** O Concat converte
  explicitamente, e o nosso render também.

### IA, MCP e addons
- **MCP:** "Settings → Agent access", desligado a cada abertura, só em localhost e com token que muda a cada sessão
  (`docs/MCP.md` l. 3–9).
- Cerca de 1.200 linhas de documentação de ferramentas: cortar, legendas, keyframes, `frames` (o agente "vê" o
  quadro), exportar.
- Edita **o projeto aberto na tela**, com desfazer.
- **No Android:** o servidor HTTP entra no build (`CMakeLists.txt` l. 2014–2023). O stdio e o modo sem janela, não
  ("desktop-only", l. 2025–2027). O guia do agente vem vazio no Android (`src/app/mcp/McpController.cpp` l. 514).
  Ou seja, não há agente no celular.
- **LLM embutido:** nenhum (sem chamadas a Anthropic/OpenAI/Ollama em `src`). **Não há chat.**
- **Addons:** efeitos, transições e modelos vêm de um repositório à parte (Drift-Addons) e de um "marketplace"
  (`market.cutwire.org`).

### Telemetria e rede
- **Relatório de falhas automático LIGADO por padrão**: `QSettings().value("privacy/sendCrashReports", true)`
  (`src/app/crash/CrashReporter.cpp` l. 105), enviado para `crash-reporting.cutwire.org` (l. 37), com o log
  "limpo" (`LogScrubber`). **Recomendo desligar** em Configurações → Privacidade.
- Verificação de atualização 1 vez por dia, via registro DNS TXT em `drift-version.cutwire.org`
  (`src/app/online/updates/UpdateChecker.cpp` l. 81).
- Índice de addons e marketplace, download de modelos e fontes, e vozes na nuvem só com chave própria.
- Não achei rastreamento de uso (analytics).

## 2. DriftScript

- **O que faz:** uma tela web estilo Descript (`driftscript/static/`, cerca de 1.440 linhas de JS) com servidor
  FastAPI em `127.0.0.1:4732`.
  - Transcreve com WhisperX + Wav2Vec2 (`transcriber.py`).
  - Mostra o texto. Palavras cortadas ficam **riscadas** e podem ser restauradas.
  - Pausas aparecem como `•`/`—`, e sílabas esticadas como `〰`.
  - Dá para **acelerar 2x/4x** em vez de cortar.
  - Tem um **"medidor de relevância"** por IA (verde, amarelo, vermelho, azul).
- **MCP próprio** com 11 ferramentas (`driftscript/mcp_server.py` l. 29–268): `transcribe`, `cut_words`,
  `restore_words`, `accelerate_words`, `set_relevance`, `sync_drift` etc.
- **Como conversa com o Drift:** é **cliente do MCP HTTP do Drift** (`http://127.0.0.1:4731/mcp`, JSON-RPC com
  Bearer). Ele lê o token de `~/.config/CutWire Drift/CutWire Drift.conf` (`config.py` l. 18, 207) e aplica tudo em
  lote com `keep_ranges` + `set_clip_speed` (`drift_client.py` l. 203–310).
- **Licença:** MIT de verdade (`LICENSE`, "Copyright (c) 2026 Davi Monteiro Alves"; `pyproject.toml`). As
  dependências também são permissivas (faster-whisper MIT, whisperx BSD, torch BSD).
- **Maturidade baixa:**
  - v0.1.0, 1 autor, cerca de 2,8 mil linhas de Python e 1 arquivo de teste (`tests/test_sync.py`).
  - O `run.sh` aponta para `/home/davi/repos/...`.
  - O caminho do token é de Linux (no Windows o Drift guarda as configurações em outro lugar).
  - Espera **CUDA/NVIDIA** (`transcriber.py` l. 661–719). A RX 6600 é AMD, então cairia na CPU.
- **Aproxima o "chat que edita"?** **Pouco.**
  - É edição **pelo texto da fala**, não pedidos livres ("quando falar de grana deixa verde"). E o chat continua
    sendo um agente de fora (Claude Code/Codex), ou seja, pago e só no PC.
  - O próprio Drift já tem `cut_words`/`remove_silence`/`transcribe` no MCP dele. O que o DriftScript acrescenta é a
    **tela** e três ideias: riscar em vez de apagar, acelerar em vez de cortar e a relevância por cor.

## 3. Licença em português simples

| O que queremos fazer | Drift (GPL-3.0) | DriftScript (MIT) |
|---|---|---|
| O Danilo/a dona **usar** o app (PC e celular), inclusive para vídeos com fins comerciais | **Sim**, livre | Sim |
| O nosso app **controlar o Drift de fora** (MCP, abrir arquivo de projeto, chamar `drift --headless --render`) | **Sim.** São programas separados conversando por protocolo e arquivo, e isso não contamina o nosso código | Sim |
| **Indicar/baixar** o Drift oficial a partir do nosso app | Sim (melhor: link da loja ou da release oficial) | Sim |
| **Empacotar o binário do Drift** junto do nosso instalador | Pode ("agregação"), mas temos de entregar a licença GPL e oferecer o código-fonte daquela versão. Mais trabalho; prefira o download oficial | — |
| **Copiar código** para o nosso repo | **Não.** Nosso app inteiro passaria a ser GPL-3.0 ao distribuir: quem comprar pode redistribuir e exigir o fonte. E o JUCE dentro dele é AGPL/comercial (regra da dona: nada AGPL) | **Sim**, mantendo o aviso MIT num `TERCEIROS.md` |
| **Vender** o nosso app | Sim, desde que o Drift fique como programa à parte | Sim |
| Usar nome/logo "Drift"/"CutWire" | Não (a GPL não cobre marca) | Não usar o nome |

## 4. Como agregaria ao nosso projeto

**(a) Programa separado, controlado pelo nosso app (PC).** Viável, licença OK.
- Botão "Ajustar à mão no Drift" no Destaque Cut. O nosso backend abre o Drift com Agent access e, via MCP (ou,
  quando lançar, escrevendo uma pasta `.driftproj`), monta a linha do tempo com os cortes do nosso `destaque.json`.
- O Danilo faz o ajuste fino, exporta **sem legenda**, e o nosso render aplica no fim a placa desde o 1º quadro, o
  bipe com "C*RALHO", a legenda branca, o dinheiro verde e o HDR→SDR.
- **Esforço M.** **Riscos:**
  - Duas linhas do tempo divergindo: o que ele mexe no Drift não volta para o nosso chat.
  - A API muda a cada versão (o MCP evolui rápido; o projeto em pasta ainda não foi lançado).
  - REGRA 0 no PC da dona (AppData no C:).
  - **No celular não serve:** lá não há agente para falar com o MCP. Só funcionaria se o nosso futuro app Android
    (CELULAR.md B3) conversasse com o MCP HTTP do Drift no próprio aparelho, o que não foi testado e depende de o
    Drift deixar o MCP ligado em segundo plano.
- **Opinião:** só fazer **se o Danilo gostar do Drift** no teste. Não é prioridade.

**(b) Aproveitar ideias ou trechos do DriftScript (MIT).** Vale, e o esforço é pequeno.
- Levar para o Destaque Cut:
  - (1) texto da fala com **riscado reversível** em vez de apagar;
  - (2) "**acelerar em vez de cortar**" pausas;
  - (3) mostrar pausas como `•`/`—` clicáveis;
  - (4) talvez a **relevância por cor** como parte do "Sugerir pra mim".
- O código em si quase não serve (preso a CUDA, Linux e Drift). Reescrever na nossa stack é **P–M**.
- **Do Drift (GPL), só ideias:** o esquema de operações do MCP é uma ótima referência de vocabulário para o
  intérprete do chat (`cut_words` com `snap:"silence"`, `keep_ranges`, de-click de 0,03 s, "1 operação = 1 desfazer",
  `dry_run`). Copiar o desenho é livre; o texto do código, não.

**(c) Só referência.** Sempre. A forma como o Drift trata o celular (mesmo motor C++ no APK + serviço de exportação em
primeiro plano + SAF) **confirma a escolha do CELULAR.md B3** ("um núcleo, dois cascos").

## 5. Premissas: no lugar do Danilo e da dona

**O Drift resolve o que o Danilo fazia no CapCut pago?** **Em parte, e só na parte manual.**
- **Ganha já:**
  - editor completo **no celular, offline**, sem conta, sem marca d'água;
  - legenda automática local com estilo "hormozi" e palavra colorida;
  - cortar pela fala;
  - reenquadrar para vertical;
  - desfocar rostos;
  - exportar em HEVC.
- **Não ganha:** o **chat** ("quando falar de grana deixa verde"). E as regras do canal (placa desde o 1º quadro,
  bipe, legenda branca com gírias, R$ em algarismo, verde automático) seriam manuais a cada vídeo.
- **Riscos:** a interface é "de editor profissional" (painéis, 3D, workspaces), mais densa que a do CapCut para um
  motorista leigo. E o HDR do S26 pode exigir cuidado.
- **Para a dona:** no PC dela, por causa da REGRA 0, só com junção do AppData para o D: (ou nem instalar lá). Desligar
  o envio de falhas.

| | **Drift** | **Concat** (CONCAT.md) | **OpenCut** (OPENCUT.md) |
|---|---|---|---|
| Licença | GPL-3.0 (+ JUCE AGPL/comercial dentro) | AGPL / "Free" com limite / comercial | **MIT** |
| Código pode entrar no nosso repo público? | Não (viraria GPL) | Não | **Sim** (com aviso) |
| Edita e exporta no Android, offline | **Sim**, nas lojas, maduro | Sim (motor "spike") | Não ("só computador") |
| Maturidade | **Alta** (0.9.4, lojas, ativo) | Beta 0.2.x, 1 dono | Arquivado / reescrita |
| IA | MCP **no projeto aberto**, só PC; sem chat | MCP sem "live", só PC; sem chat | Nenhuma útil |
| Edição pelo texto / legenda automática | Sim / Sim (33 estilos) | Parcial / Sim | Não / Não |
| HDR do S26 | Mantém etiquetas; conversão para SDR não achada | Mantém ou converte | Não abriu HEVC |
| Nossas regras (placa, bipe, legenda branca) | Não (só rostos) | Não | Não |
| Windows sem C: | Portátil sim, mas AppData no C: | Zip portátil no D: | Web |
| **Papel recomendado** | **App à parte para o Danilo** (editor manual de bolso, PC e celular) + referência do vocabulário de comandos | App à parte (alternativa) | **Molde** da linha do tempo e do modelo (como já decidido) |
| DriftScript | — | — | — (MIT: **ideias** de edição pelo texto) |

## Recomendação

1. **Agora, custo zero:** pedir ao Danilo que instale o **Drift pelo Google Play** no S26 Ultra e teste junto com o
   Concat, num mesmo vídeo real. Medir:
   - fluidez;
   - legenda em português;
   - exportar 1 min em 1080p, com vídeo HDR;
   - calor e bateria.

   Isso também serve de Passo 0 parcial do CELULAR.md. Desligar o envio de falhas.
2. **O Destaque Cut não muda:** chat + intérprete local + regras do canal + nosso render, com o OpenCut (MIT) como
   molde. **Nenhum código do Drift.** Trazer do DriftScript (MIT) as ideias de "riscar em vez de apagar" e "acelerar
   em vez de cortar" para o plano da tela de texto.
3. **Depois, opcional:** a ponte "Ajustar no Drift" no PC, se o Danilo preferir o Drift ao Concat para os retoques
   manuais.
4. **Não usar o DriftScript como programa** (Linux, NVIDIA e duplicado pelo próprio Drift).

## Perguntas para a dona (máx. 3)

1. **Posso pedir ao Danilo para instalar o Drift (Google Play, grátis, sem conta) no celular e comparar com o Concat e
   o CapCut** num vídeo real? Depois ele escolhe um só como "editor manual de bolso" até o nosso app chegar ao
   celular.
2. **No seu PC, o Drift pode deixar as configurações e os modelos numa pasta do C: redirecionada para o D:** (uma
   junção, alguns KB no C:)? Ou é melhor não instalar no seu PC e testar só no do Danilo?
3. **Topa adotar no Destaque Cut o "riscar em vez de apagar" e o "acelerar pausa em vez de cortar"** (ideias do
   DriftScript, MIT), na tela de edição pelo texto?
