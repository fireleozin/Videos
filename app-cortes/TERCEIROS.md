# Ideias e trechos de terceiros

## Serial ClipPRO (licença MIT)

A divisão do vídeo em **planos** para o enquadramento (`cortes_app/renderizar.py`: `_planos_do_trecho`,
`_modo_do_plano`; `cortes_app/rostos.py`: medição das trocas com o `scdet` do FFmpeg) segue a ideia do
`core/planos.py` do Serial ClipPRO: trocas de plano pelo `scdet` (limiar 10, cópia de 320 px), trocas a menos de
0,6 s juntas, rostos de cada plano decidindo o layout uma vez só e plano curto ficando com o vizinho. O código daqui
foi escrito do zero para o Destaq, antes Estúdio de Cortes (a detecção de rostos já existia e é a do app); os números (limiar 10,
320 px, 0,6 s) vêm de lá.

1.7.2: o desenho das **chaves protegidas** (`cortes_app/segredos.py`: DPAPI do Windows via ctypes, sem biblioteca a
mais, com migração do arquivo antigo) e da **atualização assinada** (`cortes_app/assinatura.py`: a assinatura cobre a
versão e o resumo SHA-256 do que se instala; o app conhece duas chaves públicas, principal e reserva) seguem as ideias
de `core/cofre.py` e `core/atualizacao.py` do Serial ClipPRO. O código daqui foi escrito do zero (arquivo no D: em vez
do Gerenciador de Credenciais; manifesto por arquivo em vez do instalador; Ed25519 em Python puro a partir da RFC 8032
em vez da biblioteca `cryptography`).

```
MIT License

Copyright (c) 2026 SerialHealer

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Fontes (SIL Open Font License 1.1)

Todas gratuitas, com a licença ao lado do arquivo na pasta `fontes/` (`LICENCA-*-OFL.txt`). O FFmpeg (libass) acha
as fontes por essa pasta (`fontsdir`), sem instalar nada no Windows.

| Fonte | Arquivos | Usada em | Origem |
|---|---|---|---|
| Inter | Inter-Black, Inter-BlackItalic, Inter-Bold | legenda de sempre, gancho, cartões, editorial | rsms/inter |
| Anton | Anton-Regular | gancho "palavra em destaque"/"contorno gigante", legenda "empilhado" | googlefonts/AntonFont |
| Bebas Neue | BebasNeue-Regular | gancho "fita" | Dharma Type |
| Bangers | Bangers-Regular | legenda "explosão" | googlefonts/bangers |
| Montserrat | Montserrat-Black, Montserrat-ExtraBold | legenda "uma palavra" | JulietaUla/Montserrat |
| Poppins | Poppins-Black, Poppins-ExtraBold, Poppins-SemiBold | legendas "marca-texto", "revelar", "conversa" | itfoundry/Poppins |
| TikTok Sans | TikTokSans-ExtraBold, TikTokSans-SemiBold (instâncias estáticas "36pt" da fonte variável oficial) | legendas "minimalista" e "neon" | tiktok/TikTokSans |
| Instrument Serif | InstrumentSerif-Italic | legenda "editorial" (palavra-chave) | Instrument/instrument-serif |

### Fontes da interface (telas do app)

As telas usam duas fontes, servidas pelo próprio app (instaladas pelo `npm` em `web/node_modules/@fontsource*` e
copiadas para `web/dist/assets/` no build). Nada é baixado do Google Fonts em tempo de execução: o app funciona offline.

| Fonte | Pacote npm | Usada em | Licença | Origem |
|---|---|---|---|---|
| Inter (variável) | `@fontsource-variable/inter` | texto das telas | SIL OFL 1.1 | rsms/inter (Rasmus Andersson) |
| Sora (pesos 600, 700 e 800, latim) | `@fontsource/sora` 5.x | títulos, horários e números grandes (1.7.1, visual do protótipo "Rolo") | SIL OFL 1.1 (Copyright 2019 The Sora Project Authors) | sora-xor/sora-font |

O texto da licença vai junto de cada pacote (`LICENSE`). Até a 1.7.0 os títulos usavam a Barlow Condensed (também
OFL 1.1), que saiu na 1.7.1.

Os emojis das legendas (`emojis/`) são do Noto Emoji (Apache 2.0, licença em `emojis/LICENCA-Noto-Emoji.txt`).

## Legenda ao vivo no player: libass em WebAssembly (pacote `jassub` 2.5.38)

A prévia do Destaq Cut desenha no navegador o mesmo `.ass` que o FFmpeg queima no vídeo final
(`web/src/lib/libass.ts`, `web/src/components/AssAoVivo.tsx`), com a libass compilada para WebAssembly pelo
[JASSUB](https://github.com/ThaUnknown/jassub). Tudo é servido pelo próprio app, sem internet. O que vai para
`web/dist/assets/`:

| Arquivo | O que tem dentro | Licença |
|---|---|---|
| `worker-*.js` | worker do JASSUB e abslink 1.3.1 | MIT (Copyright (c) 2021-2022 JASSUB contributors; (c) 2017-2021 JavascriptSubtitlesOctopus contributors); abslink: Apache-2.0 |
| `jassub-worker-modern-*.wasm` e a cola `jassub-worker-modern-*.js` | libass 0.17.5, FriBidi, FreeType, HarfBuzz, Brotli, mimalloc e o ambiente do Emscripten | libass: ISC; **FriBidi: LGPL-2.1 ou posterior**; FreeType: FTL; HarfBuzz, Brotli, mimalloc e Emscripten: MIT; trechos menores em NTP, Zlib e BSL-1.0 |

- O arquivo LICENSE do pacote diz MIT, mas isso vale só para o código do JASSUB. O campo `license` do `package.json`
  dele lista as licenças do que vem compilado no `.wasm`.
- **LGPL (FriBidi):** o `.wasm` fica num arquivo separado, que qualquer pessoa pode trocar por outro compilado por ela
  (código-fonte e receita no repositório do JASSUB: `git clone --recursive` e `./run-docker-build.sh`). O texto da
  licença vai junto do app em `licencas/LGPL-2.1.txt` (`web/public/licencas`). Não juntar o `.wasm` dentro de outro
  arquivo nem proibir a troca dele.
- **Nunca importar `jassub` direto:** a entrada principal do pacote traz o `rvfc-polyfill`, que é **GPL-3.0**. O app usa
  só o worker e o `.wasm`; o `vite.config.ts` troca o `rvfc-polyfill` e o `lfa-ponyfill` (que procura fontes no Google)
  por um módulo vazio, então nenhum dos dois chega ao `dist`.
- Portions of this software are copyright (c) The FreeType Project (www.freetype.org). All rights reserved.

## wordfreq (código Apache 2.0; dados CC BY-SA 4.0)

A legenda esconde a palavra que o Whisper transcreveu sem certeza e que não existe no português ("ruchada")
(`cortes_app/legendas.py`, `palavra_duvidosa`). Para saber se a palavra existe e se é comum, o app consulta a
frequência dela no português com a biblioteca [wordfreq](https://github.com/rspeer/wordfreq) (Robyn Speer), instalada
pelo `requirements.txt`. Os dados de frequência do wordfreq são CC BY-SA 4.0 (fontes: Wikipedia, legendas,
notícias, livros, web e redes sociais, conforme a documentação dele); o app só consulta, não redistribui os dados.

## Clonar voz (1.6): modelos de voz e ElevenLabs

Nada disso vem com o app: cada modelo é baixado **só quando a pessoa pede** (tela Voz › Instalar), para
`dados/voz/motor/<modelo>` (no D:), direto do Hugging Face e do PyPI. O app só oferece modelos cuja licença do
**código e dos pesos** permite uso comercial (o canal é monetizado). Conferido nos arquivos de licença em 15/12/2026:

| Modelo | Código | Pesos (modelo) | Onde |
|---|---|---|---|
| Chatterbox Multilingual (Resemble AI) | MIT (`resemble-ai/chatterbox` LICENSE) | MIT (card do `ResembleAI/chatterbox`) | `pip chatterbox-tts==0.1.7` + HF `ResembleAI/chatterbox` |
| VoxCPM2 (OpenBMB) | Apache-2.0 (LICENSE do pacote `voxcpm` 2.0.3) | Apache-2.0 (card do `openbmb/VoxCPM2`) | `pip voxcpm==2.0.3` + HF `openbmb/VoxCPM2` |

Dependências que vêm junto (PyTorch BSD-3, transformers Apache-2.0, librosa ISC, resemble-perth MIT etc.) ficam no
ambiente separado do modelo. O Chatterbox grava uma **marca d'água inaudível** (Perth, da própria Resemble AI) em todo
áudio gerado: é o jeito dele de identificar fala sintética, e o app não tira.

O botão "Ouvir exemplo" não usa áudio guardado no app (o repositório é público e não leva mídia): depois de
instalar, o próprio modelo gera um exemplo curto no PC da pessoa (`dados/voz/exemplos`), com a voz padrão dele
(Chatterbox: a voz que vem com o modelo; VoxCPM2: voz criada por uma descrição em texto), sem gravação de referência.

Ficaram de FORA do app (só foram testados para comparação): XTTS-v2 (Coqui Public Model License: proíbe uso
comercial, e a Coqui fechou, então não há como comprar a licença), F5-TTS e o ajuste PT-BR `firstpixel/F5-TTS-pt-br`
(pesos CC-BY-NC 4.0, por causa do conjunto de dados Emilia), OmniVoice (pesos CC-BY-NC), Fish Audio/OpenAudio
(licença de pesquisa) e OpenVoice v2 (MIT, mas não fala português: só converte o "timbre" de outra voz pronta).
GPT-SoVITS (MIT) não fala português. Qwen3-TTS 0.6B (Alibaba, Apache-2.0) também pode ser usado comercialmente, mas
ficou fora: mais lento no processador e trocou palavras no teste.

**VoiceStudio** (terceira opção da tela Voz; https://github.com/debpalash/VoiceStudio, AGPL-3.0): o Destaq NÃO traz
nem copia nenhuma linha do VoiceStudio. Quando a pessoa clica em "Instalar VoiceStudio", o app baixa a versão fixa
(`voz_voicestudio_local.TAG`) direto do GitHub oficial para `dados/voz/voicestudio` e roda o servidor dele como um
PROCESSO SEPARADO, só conversando por HTTP no 127.0.0.1 (agregação: o código do Destaq mantém a própria licença).
Também dá para usar um VoiceStudio já aberto à parte. O VoiceStudio põe uma marca d'água de IA no áudio. **Os modelos
dele têm licenças próprias**: o padrão (OmniVoice, k2-fsa) tem pesos CC-BY-NC = só uso não comercial; o app mostra a
licença de cada modelo e pede confirmação antes de gerar com modelo não comercial ou de licença desconhecida.
**Se o Destaq um dia for vendido ou distribuído para clientes, revisar com cuidado**: a AGPL tem regras para
quem distribui ou oferece o programa pela rede, e o próprio VoiceStudio vende uma licença comercial.

**ElevenLabs** (opção paga, desligada por padrão): API oficial `api.elevenlabs.io` e o servidor MCP hospedado deles,
usados com a chave ou o login da PRÓPRIA pessoa, nos termos de uso da ElevenLabs (a conta e os créditos são dela).
O app não guarda nada da ElevenLabs além da chave/tokens no arquivo protegido `dados/segredos.protegido` (1.7.2; antes `dados/voz/segredos.json`).

## Detector de placas melhor (opcional, baixado à parte)
Usado só se a pessoa baixar em Configurações › Canal › "Detector de placas melhor (opcional)". Não vem no
repositório nem no instalador.

| Item | Licença | Onde |
|---|---|---|
| YOLOv11 License Plate Detection (`morsetechlab/yolov11-license-plate-detection`, arquivos `license-plate-finetune-v1s.onnx` 38 MB e `-v1n.onnx` 10 MB, commit `251a30d7`) | **AGPL-3.0** (card do modelo no Hugging Face) | baixado sob demanda para `dados/modelos/placas/`; tamanho e sha256 fixados em `cortes_app/placas_ia.py` |
| onnxruntime (CPU) | MIT | `pip onnxruntime` (requirements.txt) |

A AGPL-3.0 não atrapalha o uso próprio. Se o app for **vendido ou distribuído** com esse modelo, isso exige abrir o
código; por isso a tela mostra o aviso antes de baixar ("Licença AGPL-3.0: uso próprio sem problema; se o app for
vendido/distribuído, isso exige abrir o código. Baixar mesmo assim?"). Sem o modelo, o app usa o detector simples
(só OpenCV, código próprio).
