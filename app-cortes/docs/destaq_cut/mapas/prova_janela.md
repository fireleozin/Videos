# Prova da janela ("Ver este momento") e do "Manter tudo"

Motor no commit 132e811 (1.7.4), só leitura. `R`, `ER` e `L` = `renderizar.py`, `editor_render.py` e `legendas.py`, em `cortes_app/`. Scripts, números, diff e imagens em `/home/user/wt/rascunho/janela/` (apaguei a mídia de teste).

**Como medi.** GoPro 4K real (GH010582, 8 min 28 s, 3,8 GB; GH010584, 70 s) e três vídeos sintéticos com fala inventada. A máquina (4 núcleos de 2,1 GHz, sem placa de vídeo) estava com carga de 15 a 38 por causa dos outros agentes. Por isso comparo **segundos de CPU**; o relógio aqui é só teto.

## O essencial

1. **A janela não pode ser "o mesmo item, mais curto".** Em 9:16, 43 de 96 legendas saíram diferentes do final. Ela deve usar as decisões do projeto inteiro e montar só o pedaço. Assim, a legenda deu 0 quadro diferente em 1.200.
2. **Cada momento novo custa 136 s de CPU em 9:16**, porque o 4K é lido três vezes. Lendo a base leve, cabe em menos de 20 s num PC fraco (conta).
3. **Um efeito longe do começo derruba o render.** É defeito do motor e já afeta a Edição completa de hoje. O conserto está provado e tem duas linhas.
4. **"Manter tudo" funciona com quatro guardas:** pedi 36,00 s, saíram 36,00 s. Sem elas, 31,53 s.
5. **Riscar palavra e acelerar pausa** saem sem estalo, numa passada só.

## 1. Consertar antes: efeito no meio de vídeo longo

`ER._ramo` (1005) atrasa o pedaço do efeito com `setpts=PTS+t0`. O `overlay` espera esse pedaço, e o FFmpeg guarda na memória tudo o que vem antes. `mapas/acervo.md` (a.3) achou o mesmo por outro caminho. O que eu acrescento:

- **Já dá erro de verdade.** A prévia de 70 s, com um congelar aos 44,5 s, foi encerrada duas vezes pelo vigia ("ffmpeg ficou 120 s sem avançar") e terminou em "A montagem do vídeo travou 2 vezes".
- **Memória com o efeito aos 20 s, em 1080p:** 1.926 MB hoje e 94 MB com o conserto. No minuto 2 seriam ~11 GB (conta).
- **Mesma imagem:** sete testes de 240 quadros (congelar, zoom, tremor, três juntos, no começo, no fim e `screen`), nenhum quadro diferente. Fora da grade de quadros, a imagem anda 1 quadro: arredonde `t0` e `t1` em `_janela` (198).

O diff pronto é `remendo_ramo.diff` (conferi que entra limpo no 132e811 com `git apply --directory=app-cortes`): troca por `tpad=start_duration=t0`, como a 1.6.3 fez nas placas, em `_ramo` e em `_pronto_imagem` (1116).

## 2. Tempo da janela de 10 s

`renderizar_corte(previa=True)` aos 128 s do GH010582, com zoom, congelar, animação "circulo", placa e legenda branca:

| Segundos de CPU | 9:16, 1ª vez | 9:16, com caches | 16:9, 1ª vez | 16:9, com caches |
|---|---|---|---|---|
| Cópia 720p para achar rostos | 42 | 0 | – | – |
| Cópia 720p para achar placas | 57 | 0 | 56 | 0 |
| Achar rostos e placas, ler brilho | 9 | 3 | 24 | 16 |
| Som, legenda e resto | 3 | 1 | 3 | 1 |
| Montagem | 25 | 24 | 28 | 26 |
| **Total** | **136** | **28** | **111** | **43** |
| Relógio, com a máquina cheia | 219 s | 53 s | 164 s | 40 s |

Com `taskset` em 2 núcleos, 9:16: 143 s de CPU e 277 s de relógio na primeira vez; 29 e 54 s com caches. Num PC de dois núcleos como estes, parado, seriam pelo menos 70 s e ~15 s. **As caches são por intervalo: cada momento novo é uma "primeira vez".**

- **O que domina:** só decodificar o 4K custa 2,0 s de CPU por segundo de vídeo (20 dos 25 s da montagem).
- **Cópia feita duas vezes:** a busca das placas pede 3,25 s de folga (`ER` 553), mas a cópia feita para os rostos tem 2,0 s (`copia_leve.MARGEM`). Com 3,5 s, o preparo caiu de 108 para 58,5 s. Pelo código, vale também para os Cortes de hoje. Está no mesmo diff.
- **Disco:** com o arquivo frio, a primeira janela esperou 145 s para ler o som dos 3,8 GB (`pausas.energia`), só para procurar o fim da fala.

**Para ficar abaixo de 20 s num PC fraco:** ler a base leve (já enquadrada, com placa e bipe), ligar `manter_tudo` (não lê brilho nem procura o fim da fala) e receber prontos o `.ass` e o volume. Sem o 4K, a montagem custa ~5 s de CPU; com o resto, 6 a 8 s. É conta, não medida: 540p para 540p com legenda gastou 0,42 s de CPU por segundo de vídeo, e a mesma conta com o 4K (2,47) acerta os 25 s medidos. Enquanto a base não existe, leia a cópia de 720p (0,45).

## 3. A janela bate com o final?

Comparei cinco janelas do GH010584 com o vídeo inteiro, em ensaio seco (o motor decide tudo e só o FFmpeg final é pulado).

| O que muda na janela de hoje | Medida | Mudança mínima |
|---|---|---|
| Altura da legenda, 9:16 | 23 de 96 em outra altura. Numa janela, todas em cima (y de 359 a 438); no final, 21 de 24 embaixo (y=1305). `L._y_blocos` (1196) escolhe uma altura por plano, com todos os rostos dele | queimar o `.ass` do projeto inteiro |
| Grupos de palavras | 20 de 96 em 9:16. Em 16:9, 5 de 14 frases: a da borda perde o que foi dito fora da janela | idem |
| Gancho, selos e pop-ups | nascem no zero da janela ou dependem do que veio antes | idem |
| Recorte 9:16 | 0,5 a 33 px de diferença média em 1.280; máximo 140 | gravar o enquadramento por vídeo |
| Placa | a janela borrou 3,0 s do volante; o final, não | gravar as trilhas por vídeo e aceitá-las em `ER.areas_borrar` (526) |
| Fim | de 10,0 s pedidos saíram de 9,57 a 10,57 s (`R._fim_com_respiro` 172) | guarda do "Manter tudo" |
| Efeito que começou antes | some (`ER._janela` devolve None) | começar a janela no início do efeito |
| Zoom de ênfase | entrou um que o final não tem | projeto limpo já desliga |
| Volume | −1,3 a +2,9 dB (`R._ajustar_loudness` 1944 nivela cada arquivo) | aplicar o ganho do projeto |
| Som sobe em 30 ms e some em 0,2 s | em todo arquivo | só nas pontas do projeto |

**Caminho certo, provado.** Queimei o `.ass` do vídeo inteiro na janela com o relógio deslocado: 0 de 1.200 quadros diferentes, nos dois formatos. Com o recorte gravado, 0 px de diferença.

```
setpts=PTS+T0/TB,ass=projeto.ass:fontsdir=fontes,setpts=PTS-T0/TB      (no lugar da linha 2977 de R)
```

Isso muda a "Janela" de `mapas/plano.md` (e): fatiar os trechos e chamar o motor não basta. O motor já escreve o `.ass` em 1080 × 1920 (ou 1920 × 1080) também na prévia, então um arquivo só serve ao player, à janela e ao final. Entrada sugerida: `corte["_janela"] = {"t0", "t1", "ass", "ganho_db"}`.

**Dois avisos para o contrato:**
- O final também precisa do enquadramento e das placas gravados. Hoje ele reanalisa cada pedaço cortado e pode não repetir a base.
- A legenda pula longe do corte: em 7 de 21 cortes de 3 s, outras legendas do vídeo mudaram de altura (no pior, 21 de 112). Grave a altura junto com o enquadramento, para a tela não mudar enquanto ele edita.

## 4. "Manter tudo": o que o motor fez sozinho

Três sintéticos (14 + 10 + 12 s), um trecho por vídeo, `tirar_pausas:false`, em ensaio seco:

| Situação | Duração |
|---|---|
| Motor de hoje | 31,53 s: saíram 2,1 s de imagem preta, 2,07 s do fim e 0,3 s no J-cut |
| Com `capitulo` em cada trecho | 31,03 s: duas transições para preto |
| Só as chaves do canal desligadas | 31,83 s |
| Chaves e as quatro guardas de `mapas/motor.md` (a) | **36,00 s** |

No GH010584 (70,25 s): 69,83 s hoje e 70,27 s com as guardas. Também entraram sozinhos: pop-ups de número e de dinheiro, zooms de ênfase, limpeza de voz (`highpass` e `afftdn`), volume em −14 LUFS e, em 9:16, quadro aberto entre 63,0 e 67,6 s. O bipe do palavrão continuou, como deve.

## 5. Texto livre

| | Contorno | Dinheiro | Tarja |
|---|---|---|---|
| Fonte | Montserrat Black | Montserrat Black, caixa alta | Inter Black |
| Tamanho 9:16 / 16:9 | 124 / 104 | 150 / 124 | 76 / 64 |
| Cor | branca, contorno preto 6,5 | #3EE58A, contorno #04140B 7 | fundo na cor do canal; letra #111111 ou branca (`L._claro`) |
| Sombra | 3 px, alfa 70 | 4 px, alfa 60 | sem |
| Entrelinha | 0,80 | 0,80 | 1,12; folga 0,42 × 0,20 e canto 0,24 da fonte |

Centro a 20,5% da altura em 9:16 e a 14% em 16:9. Largura até 84% e 70%, em até três linhas. Entrada `L._ANIM_GANCHO` (85, 103 e 100% em 240 ms); saída em 250 ms. Olhei em fundo claro, escuro e colorido, junto da legenda: legível em todos. O desenho passa no máximo 2 px da caixa calculada, então ela serve para as alças da tela. Ponto fraco: a quebra em três linhas pode deixar uma palavra sozinha.

Protótipo: `texto_livre.py`. Imagens com fundo inventado, em `imagens/`: `textos_9x16.jpg`, `textos_16x9.jpg`, `texto_tamanhos.jpg` e `texto_entrada.jpg`.

## 6. Riscar palavra e acelerar pausa

94 palavras reais riscadas do meio da fala. Estalo = salto do som acima do normal daquele trecho; buraco = queda abaixo do ruído de fundo.

| Emenda | Com estalo | Buraco (mediana) |
|---|---|---|
| Corte seco na borda do Whisper | 89 | – |
| Motor de hoje (fades de 8 ms) | 0 | −8,9 dB |
| Ponto mais quieto, fades de 2 ms | 0 | −3,7 dB |
| **Ponto mais quieto, fusão de 24 ms** | 2 (fala sem corte: 10 em 200) | **0 dB** |

O ponto mais quieto é a janela de 10 ms com menos energia, até 100 ms para dentro da palavra vizinha ou 60 ms da riscada. Na imagem, o corte seco pula 3,9 vezes o movimento normal; uma fusão de 3 quadros, 1,7. Em salto acima de ~4 vezes a fusão deixa fantasma: ali, corte seco.

Pausa a 4×: `atempo` estala. Funcionou acelerar a imagem e manter o som ambiente da própria pausa em velocidade normal (começo + fim, fusão de 40 ms). Deixe 0,15 s depois da fala e 0,20 s antes.

```
imagem  xfade=transition=fade:duration=0.133333:offset=0      (dois pedaços de 4 quadros, x±2 e y±2; settb=1/30)
som     [A até c+12 ms][B desde c-12 ms]acrossfade=ns=1152:c1=qsin:c2=qsin,asetpts=N/SR/TB
pausa   tmix=frames=4,setpts=PTS*q/m,fps=30,trim=end_frame=q      (m quadros viram q)
        som: acrossfade=d=0.04:c1=qsin:c2=qsin,atrim=end=q/30,apad=whole_dur=q/30
```

Cinco palavras e duas pausas em 25 s: 639 de 639 quadros, som e imagem com 21,30 s, sem a segunda codificação de `pos_processar` (1182). Para o primeiro lançamento basta `_subtrair` (`mapas/motor.md`) com a emenda no ponto mais quieto e fades de 2 ms.

## O que deu errado e o que não conferi

- Esperei mais de uma hora por vaga pesada e só consegui uma. Por isso não renderizei a janela a partir da base, nem comparei quadro a quadro a janela inteira com o final: a seção 3 vem do ensaio seco e dos quadros de legenda. Esse teste deve ser o aceite da construção.
- `amix` de dois pedaços do mesmo `asplit` engoliu 50 a 69 ms de som; `acrossfade` resolve.
- Medi os estalos, mas ninguém ouviu. Nada foi testado em Windows, com HDR ou com música (na janela, ela também precisa começar em T0).
- O detector de placas daqui era o de OpenCV (`cv`); com outro, o tempo de preparo muda.
