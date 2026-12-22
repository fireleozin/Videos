# Prova do player ao vivo — Destaq Cut

**Veredito: funciona, pode construir em cima.** A legenda desenhada no navegador sai praticamente igual à do FFmpeg, os cortes passam quase sem parar a imagem (mediana 0 ms) e nada usa internet. O que pesa é a base leve: o custo está em ler e reduzir o 4K, não em gravar o arquivo pequeno.

Medido em Linux, Chromium 158 (Playwright), sem placa de vídeo e com a máquina dividida (carga 25 a 58 em 4 núcleos): os tempos são de pior caso. **Nada foi testado no Windows, no Edge nem com placa de vídeo.** Linhas: commit `132e811`.

## Urgente para a equipe tela: dois defeitos na prévia deles

O `playerBase.ts` da branch `claude/destaq-cut-tela` (8bdd84e) nasceu da versão antiga deste protótipo. Confirmei os dois no navegador:

1. **Para numa emenda e não volta sozinho** (linha 570; o defeito era meu). Acontece quando o próximo pedaço ainda não abriu e a página fica mais pesada enquanto toca, o caso do PC fraco. Com 20 pedaços de 0,3 s e 30 ms a mais por quadro, travou em 2 de 4 rodadas (sem esse peso, em nenhuma de 3). Conserto: `if (!this.segurando && falta > this.ritmo * 1.5) return`.
2. **Não para no fim** (linha 568). Quem pula para o último pedaço enquanto o vídeo de trás ainda procura o ponto vê o que foi cortado: 3 de 3 rodadas, 10 s além do corte até eu parar. Conserto: `prox?.som` no lugar de `prox.som`.

Com o patch, 0 de 4 e 0 de 3: `../provas/player/para_a_tela.diff`. Aplica limpo em 8bdd84e e traz também um teste para cada defeito e a legenda pintada pela página (item 8). Do teste deles (`previa.mjs`) rodei só cortes, som, picotado e troca. Com o patch, o de som falhou com a máquina lotada e passou nas duas rodadas seguintes; "a base entra sem parar o vídeo" falhou com e sem o patch (1,0 e 1,8 s parada) e não repeti. **Não troquem o arquivo deles pelo meu:** o deles já faz mais (som à parte, base em partes, volume por faixa).

## 1. libass no navegador: JASSUB 2.5.38 (a mais nova no npm hoje)

- **A licença não é só MIT.** O LICENSE diz MIT, mas vale só para o código do JASSUB. O `package.json` declara `LGPL-2.1-or-later AND (FTL OR GPL-2.0-or-later) AND MIT AND MIT-Modern-Variant AND ISC AND NTP AND Zlib AND BSL-1.0`: o FriBidi (LGPL) vai compilado no `.wasm`. Dá para vender com o `.wasm` em arquivo separado, o texto da licença e o aviso (já em `TERCEIROS.md` e `web/public/licencas/`).
- **Nunca importar `'jassub'` direto:** a entrada principal traz o `rvfc-polyfill`, que é GPL-3.0. Uso só o worker e o `.wasm`; o `vite.config.ts` troca esse pacote e o `lfa-ponyfill` (busca fontes no Google) por um módulo vazio, e nenhum chega ao build.
- **Tamanho no `web/dist`:** 2,35 MB (0,96 MB comprimido). O `dist` de hoje tem 1,8 MB.
- **Com o `servidor.py` de verdade:** abre sem SharedArrayBuffer, sem COOP/COEP e com zero pedidos para fora. O app não manda CSP hoje; com uma rígida também abre, se tiver `'wasm-unsafe-eval'` e `worker-src 'self'`.
- **Tipo do arquivo importa:** `.wasm` ou `.js` servido como `text/plain` não abre. No Windows o Python lê esses tipos do registro: fixe-os (item 7).
- **Precisa de Edge ou Chrome 114 ou mais novo** (SIMD relaxado). O app abre Edge/Chrome com `--app` (`janela.py:30`), não um WebView2 embutido.
- **Quando não abre** (`.wasm` ausente, tipo errado, sem SIMD, fonte ausente), entra uma legenda simples em HTML e o `aoFalhar` diz o motivo. Sem WebGL ou sem GPU ela abre e desenha igual.

## 2. Fidelidade

Imagem (fundo sintético): `(fica fora do repositório)`. Comparei 17 arquivos `.ass` do motor em 14 instantes, 1080x1920, contra o FFmpeg 6.1.1:

| | Resultado |
|---|---|
| Diferença média nos pixels com texto (0 a 255) | 0,07 a 0,68; branca 0,28, explosão 0,19, karaokê 0,22, neon 0,68 |
| Pixels muito diferentes (acima de 32) | 0,00% (0,02% no minimalista) |
| Posição | até 2 px |

- **Fonte, contorno, sombra, transparência e animação:** iguais. Só precisei truncar o tempo no milissegundo, como o FFmpeg.
- **Cor:** contra o vídeo final de verdade (FFmpeg 8.1.4, yuv420p, 12 estilos) a cor cheia difere de 0,00 a 0,94. O resto (média 1,2 a 5,0) é a borda das letras: o vídeo guarda a cor em meia resolução.
- **Editorial:** pede "Inter" sem negrito, e o FFmpeg pode pegar a Inter instalada no PC.

A comparação achou **dois defeitos do motor de hoje**: o verde `#3EE58A` sai `#2FCE88` no vídeo pronto (amarelo e rosa também mudam), e em 540p, 720p e 1440p o desfoque e a sombra saem na escala errada (neon em 540p: diferença 11,5; com o conserto, 2,8). Consertos no item 7.

## 3. Quem manda no tempo

`Libass.desenhar(t)` recebe o segundo que a gente quiser, sem ligação com o `<video>`. **Correção ao enunciado:** o relógio do `.ass` é o **montado** (depois dos cortes, antes de velocidade e replay), porque o motor queima a legenda em `renderizar.py:2977` e só depois acelera e repete (`editor_render.pos_processar`). O `PlayerBase` entrega os dois a cada quadro: `aoQuadro((final, montado, adiante) => …)`.

- **Parado:** os 6 pontos testados e as 3 pausas no meio saíram no quadro exato, imagem e legenda.
- **Tocando:** quando falta processador a legenda sai depois da imagem, porque o desenho entra na fila. Mediana de 33 a 67 ms com carga ~30 (medido antes de eu adiantar o desenho) e de 133 a 200 ms com carga 52 a 58. Num PC livre não medi.
- **Projeto grande** (35 min, 4.779 palavras): abre em 0,4 a 0,5 s, troca o `.ass` inteiro em 57 a 71 ms, salta em 3,5 ms.

## 4. Pular cortes

19 emendas por rodada, com som, medidas no que apareceu na tela:

| | Imagem parada (mediana / p90 / pior) | Som sumido |
|---|---|---|
| Um `<video>` com salto, keyframe 1 s | 117 a 283 / 250 a 417 / 467 ms | em todas, 145 a 360 ms |
| Um `<video>` com salto, keyframe 0,5 s | 100 a 150 / 167 a 333 / 567 ms | em todas, 107 a 206 ms |
| **Dois `<video>` (`PlayerBase`), 1 s** | **0 / 17 a 33 / 67 ms** | 6 de 38; 5 até 17 ms, uma de 157 |
| **Dois `<video>` (`PlayerBase`), 0,5 s** | **0 / 17 a 33 / 33 ms** | 2 de 38, até 17 ms |

- O segundo vídeo espera parado no primeiro quadro do próximo pedaço, atrás do que toca. Quem sai só cala quando quem entra soou.
- Com o processador cheio, 1 em cada 4 emendas ainda mostra 1 quadro do que foi cortado.
- Cada emenda pula até 33 ms do fim do pedaço (a 60 Hz), para o quadro cortado não piscar. Música e narração seguem o relógio `final`, nunca um relógio próprio.
- Keyframe de 0,5 s quase não ganha do de 1 s. Com o espaçamento de hoje (até 8 s), arrastar a agulha leva 1.096 ms; com 1 s, 169; com 0,5 s, 186.
- **Limite:** 20 pedaços de 0,3 s levaram 10,1 s em vez de 6 (cada emenda esperou até 0,5 s). Se isso for comum, vale um terceiro `<video>`.

## 5. Base leve

60 s reais da GoPro (4K, H.264), só processador:

| Base 540p | Processador por minuto de vídeo | Tamanho |
|---|---|---|
| 9:16, primeira vez | 537 s medidos; uns 365 com o `82f0b42` (conta) | 7,5 MB/min |
| 9:16, rosto e placa em cache | 152 s | 7,5 MB/min |
| 9:16, placa desligada, rosto em cache | 152 s | 7,5 MB/min |
| 16:9, em cache (ainda leu o vídeo para enquadrar) | 222 s | 7,9 MB/min |

Os 537 s trazem **duas** cópias de 720p: a minha árvore é de antes do `82f0b42`, que aumentou a margem e evita a segunda. Descontando, com tudo em cache o custo cai 58%. Borrar a placa não custa nada, e procurar rosto e placa custa uns 45 s/min (conta). O caro é a cópia que essa procura usa: 167 s/min. Só ler o 4K são 85.

**Na prática:** em 4 núcleos como os desta máquina, sem placa de vídeo ajudando, a primeira vez leva no mínimo 1 min e meio por minuto de vídeo, ou 1 min com o atalho abaixo. Faça em partes, começando pela agulha.

**Atalho que recomendo:** ler o 4K uma vez só e fazer a base a partir da cópia de 720p que o app já cria (`copia_leve.py`). Custa 22 s/min, contra 101 direto do 4K com a mesma receita; a qualidade cai de VMAF 66,7 para 60,3 (vindo de uma cópia de 1080p: 33 s/min e 64,0). Trocar 9:16 por 16:9 também sai por 22 s/min. Medi com recorte fixo, sem placa e fora do motor.

| Receita (9:16, saindo do motor) | Processador | Tamanho | VMAF |
|---|---|---|---|
| hoje: veryfast crf 26, sem `-g` | 23 s/min | 6,3 MB/min | 59,6 |
| veryfast crf 26 `-g 30` | 23 | 7,0 | 60,8 |
| superfast crf 26 `-g 15` | 12 | 10,7 | 64,9 |
| ultrafast crf 24 `-g 15` | 6 | 22,4 | 68,4 |

**Receita:** `-preset superfast -crf 26 -g 30 -r 30`, `+faststart` (deu 11,0 MB/min); som em AAC 128k.

## 6. O que está no commit `6419eff` (branch local `wt/prova-player`, sem push)

```tsx
const p = usePlayerBase(pedacos)   // [{ url, inicio, fim, velocidade?, mudo?, montado?, parado? }]
<video ref={p.refA}/><video ref={p.refB}/>
<AssAoVivo ass={ass} tempo={p.montado} largura={l} altura={a} aoQuadro={p.aoQuadro} aoFalhar={avisar}/>
```

`components/AssAoVivo.tsx`, `lib/{playerBase,libass,libass.worker,moduloVazio}.ts`, `jassub` e `abslink` com versão exata, ajustes em `vite.config.ts` e `tsconfig.json`, `TERCEIROS.md` e a licença. Sem a propriedade `fontes`, carrega as 14 do app (uns 0,45 s a mais ao abrir): fonte que falta não dá erro na libass, o texto só some. `tocar()` precisa vir de um clique ou tecla, que libera o som. Teste no navegador: `npm run teste:player`. Última rodada: 15 conferências certas; a de sincronia ficou "sem medida", com a máquina lotada (na anterior: mediana de 1 quadro, pior 8).

## 7. O que muda no contrato 0.5 (só acréscimos, nenhum nome muda)

1. **Núcleo**, `servidor.py`: `mimetypes.add_type("application/wasm", ".wasm")` e `("text/javascript", ".js")`.
2. **Núcleo**, `GET /legenda.ass`: responder `text/plain; charset=utf-8` (o Python chuta `audio/aac` para `.ass`).
3. **Motor**, `base.fazer_pedaco`: a receita e o atalho do item 5.
4. **Motor**, `renderizar.py:3088`: `-g 30`.
5. **Motor**, `renderizar.py:2977`: `ass=legendas.ass:original_size=1080x1920:…` (o PlayRes do arquivo) conserta o desfoque fora de 1080p.
6. **Motor**, `legendas.py:952`: a linha `YCbCr Matrix: TV.709` conserta as cores no FFmpeg 8.1.4 do app (o verde vira 61, 228, 138). O 6.1.1 ignora.
7. **Tela:** o patch do começo. Emojis, memes, marca, tela final e o segundo `.ass` do `animacoes.py` ficam fora do `.ass` principal; o segundo pode ser outro `AssAoVivo` por cima (não testei).

## 8. Deu errado ou ficou sem prova

- Deixar o worker do JASSUB pintar direto na tela: 367 ms de atraso (mediana, carga 55, WebGL por software). Agora a página pinta a imagem pronta, pedida um tico adiantada: 200 ms. Sem GPU deu empate (117 e 133 ms).
- Soltar o segundo vídeo um pouco antes da emenda: imagem parada até 167 ms, e pulava conteúdo. Esperar parado no primeiro quadro ganhou.
- Não provado: Windows, Edge, placa de vídeo, tela de 144 Hz, celular, e dois originais em 4K tocando ao mesmo tempo enquanto a base não fica pronta.
- `web/node_modules` desta árvore voltou a ser atalho para a principal, que ainda não tem `jassub`: rode `npm ci` antes de compilar.
- Não rodei o pytest completo, só o teste novo (`test_fontes_da_previa.py`). Medidores em `(pasta de rascunho)`.
