# Mapa do ACERVO para o Destaq Cut (memes, sons, prontos, animações, música)

Lido na 1.7.4 (`132e811`); caminhos a partir de `cortes_app/`. "Medido" = mídia sintética, FFmpeg 6.1.1 e Chrome headless num Linux de 4 núcleos ocupado. Nada foi medido em Windows ou WebView2.

## 0. O que muda o contrato
1. **Meme da biblioteca num instante escolhido não existe no motor**, nem em cortes nem na Edição completa. `docs/DESTAQUE_CUT.md:187-188` ("memes → plano.extras / emojis", "sons → sfx no tempo") não bate com o código: `extras` só aceita `efeitos_prontos` e animações; `sfx` só entra pelos automáticos.
2. Menor caminho: tipo novo `"midia"` em `corte.edicoes` (tempo de origem). `editor_render.py` e `extras_corte.py` não distinguem edição de corte: o mesmo código serve aos dois.
3. **Memória antes de projeto longo (a.3):** zoom, tremor, congelar, transição "zoom" e efeitos screen/multiply guardam todo o vídeo que vem antes do efeito. Corrigir primeiro.
4. A lista do app tem **63 sons, 5 clipes e nenhuma imagem**, e nada vem baixado. "Põe um meme" quase sempre vira som.
5. **Defeito de hoje nos cortes:** som pronto em `extras` perde os últimos 0,15 s e para seco (a.2, passo 5).

## (a) Um item num instante escolhido
| Item | Cortes | Edição completa |
|---|---|---|
| Meme da biblioteca | só automático, 1 por vídeo (`_planejar_meme` renderizar.py:1639, `_escolher_meme` :1570) | não: exige vertical e não edição (:2254-2255) |
| Som, efeito pronto ou animação em `edicoes`, tipo "pronto" (origem, até 40) | sim | sim no motor; a tela não oferece (`RevisaoEdicao.tsx`) |
| Os mesmos em `extras` (tempo final, até 8) | sim | sim no motor |
| Emoji (`corte.emojis`) | só com a chave `emojis` ligada, a até 1 s de uma reação, até 2 (:2851-2857) | idem |
| pop, ding, whoosh | só automático (:3034-3044) | desligado (`sfx_edicao`) |

A narração por cima não lê `edicoes` nem `extras` (`narracao.py`). Provado num render 16:9 de um item `E1`: som, overlay, cartão, seta e `extras` entraram no tempo certo; `memes_auto:true` foi ignorado.

Por que o "pronto" não basta (editor_render.py):
- `normalizar_edicoes` (:104, ramo :140-149) descarta posição, tamanho, volume e início do clipe: a seta pedida em 20%/30% saiu no meio.
- "cartao" ocupa 70% da largura (:1116): em 16:9 cobriu quase a tela toda. Som de clipe é ignorado (:1207).
- Animação posta à mão pode mudar de lugar ou sair (`ajustar_animacao_editor`, extras_corte.py:299).
- `MAX_EDICOES=40` corta calado e conta os desligados (:42, :107). Item cujo pedaço foi cortado some sem aviso (provado).
- `SEGURO_CORTE` (renderizar.py:2094-2099) usa `_sem_prontos`, que tira também os sons, embora o comentário diga que som continua.

### a.1 Formato
```json
{"id":"m7","tipo":"midia","video":"V1","inicio":83.2,"fim":85.2,"origem":"meme","ref":"p_83618e6d53",
 "nome":"Susto","midia":"video","comeco":0,"pos":{"modo":"auto","x_pct":80,"y_pct":30,"larg_pct":30},
 "volume_db":0,"mudo":false,"borda":true,"ligado":true,"por":"chat","ancora":{"fala":"caiu","ocorrencia":1}}
```
`meme.inserir` e `som.inserir` criam este item. `origem`: `meme`, `som` (sfx), `pronto`, `animacao`, `emoji`. `pos` = centro, em % do quadro. Duração padrão = a do arquivo (imagem, 1,5 s). Animação leva `params` {x_pct, y_pct, valor, lugar}. `ligado:false` já é respeitado.

### a.2 Passos no motor
1. `TIPOS`, `DUR_PADRAO`, `DUR_FAIXA` (0,2 a 30 s), ramo em `normalizar_edicoes` e limite próprio, **com aviso**.
2. `_info_midia(e, pasta, ow, oh, dur, fps) -> {caminho, tipo, modo, fundo, tem_audio}`: meme por `memes.caminho_arquivo` (memes.py:1092); som por `sfx.caminho` (sfx.py:68); pronto e animação por `_info_pronto` (:299) com `_params_anim`; emoji por `config.EMOJIS/<nome>.png`. Conferir com `_meme_valido(caminho, tipo)` (renderizar.py:1617).
3. Imagem: ordem 5 em `filtros_antes_legenda` (:1017, ordem em :1029), depois de zoom e tremor e antes do `ass=` (renderizar.py:2975-2977): o meme não treme e a legenda fica por cima. Copiar o bloco do meme automático (:2912-2924), sem borda em PNG transparente, com `-threads 1` na entrada.
4. Posição "auto": `_lugar_meme(ass, t, dur, zonas_rosto, ow, oh, W, H)` (:1776) já desvia de rosto, legenda, selo e pop-up, mas só serve para 9:16. Em 1920x1080 deu 920x570 px, ou None com rosto no meio. Com larguras 30/24/20% e x em 80/20/50% achou lugar nos 4 casos testados. Resolver na hora da operação e gravar em `pos` (prévia = final): rostos por `rostos.amostrar(base_leve, ini, fim, inf)` (rostos.py:125), já no quadro do projeto, e `legendas.zonas_rosto([(cx, cy, 0.625*tam*ow/oh)], ow, oh)` (legendas.py:2692), a conta de `_rostos_finais`. Posição posta à mão nunca é movida, só avisada.
5. Som: por cima da voz limpa, em lista nova `Mistura.itens=[(arquivo, t, dur, ganho_db, comeco)]`. **Não usar `Mistura.extras` cru**: a entrada de 120 ms (efeitos.py:638) apaga o ataque (medido: pop 24 dB mais baixo, ding 5,5 dB). **Nem copiar `_preparar_som`** (extras_corte.py:123): o `-t` conta o silêncio de 0,15 s posto na frente (som de 1,00 s tocou 0,85 s; som menor que 0,15 s sai mudo) e `midia.info_duracao` devolve 3600 para arquivo só de som, então a saída suave não acontece. Entrada de 5 ms, saída de 80 ms.
6. Ganho num lugar só, usado pelo render e pela prévia: `ganho_item(item) -> dB` = clamp(alvo − `efeitos.loudness(arq)` + `volume_db`, −24, +6). Alvos de hoje: meme −19 LUFS (renderizar.py:68), pronto −20 em `edicoes` (editor_render.py:63) e −28 em `extras` (extras_corte.py:25): o mesmo som sai com 8 dB de diferença. Sugiro −19 para tudo que a pessoa pôs. `loudness` do pop é None (curto demais): para sfx, usar `GANHO_SFX` (efeitos.py:280).
7. Com velocidade ou replay, os sons de hoje aceleram junto (`pos_processar` :1182 mistura antes). Levar os itens à passada de `musica_depois` (:1384), com `mapear_tempo` (:1358).
8. Modo seguro: `_sem_midia_imagem` (sons ficam). Arquivo estragado: `_refinar_refazer` (renderizar.py:2037) tira só o item (`_sem_midias:["m7"]`), com aviso.
9. `_janela` (:198) = None: avisar e marcar "fora do vídeo". `tempo_final` (:174) usa a primeira cena que contém o instante: cena duplicada precisa do id da cena.

Limite atual: ao entrar na biblioteca o meme é aparado em 5 s (som) ou 4 s (clipe) (`MAX_DUR`, memes.py:33). Vídeo por cima mais longo pede outra origem (`arquivo` do projeto).

### a.3 Memória (medido, 1080p30)
| Efeito em | 5 s | 10 s | 20 s |
|---|---|---|---|
| `_ramo` hoje | 621 MB | 1.068 MB | 1.960 MB |
| com `tpad` | 178 MB | 178 MB | 178 MB |

São ~90 MB por segundo: aos 3 min pediria ~16 GB (conta, não medida). Troca em `_ramo` (:1005) e nos blends (:1130-1134): `setpts=PTS+t0/TB` por `tpad=start=<quadros até t0>:color=black`, a solução que `_cadeia_borrar` já usa (:817-820). Conferido com zoom: t0 na grade de quadros, 180 de 180 quadros iguais; fora dela, 1 quadro de diferença. Mídia com entrada própria (jeito do meme) não sofre: ~21 MB cada (30 clipes: 706 MB; com `-threads 1`, 383 MB).

## (b) Etiquetas e busca
| Meme | risada | choque | fail | vergonha | dinheiro | vitoria | confusao | suspense | raiva | tchau |
|---|---|---|---|---|---|---|---|---|---|---|
| sons | 11 | 12 | 13 | 8 | 9 | 7 | 7 | 6 | 2 | 0 |
| clipes | 1 | 0 | 0 | 0 | 0 | 0 | 2 | 1 | 1 | 0 |

- Prontos: 87 (52 sons, 19 overlays, 12 transições, 4 elementos), com **outro vocabulário**: comedia 15, impacto 9, celebracao 8, erro 7, cash, moeda, torcida.
- Já vêm no app: `pop` (0,09 s), `ding` (1,1 s), `whoosh` (0,45 s), `sfx.NOMES` :16; 16 emojis (carro, caveira, cem, chorando_de_rir, choro, coracao, dinheiro, fogo, olhos, palmas, pare, pensando, raiva, risada, susto, vergonha); 6 animações (contador_rs, seta, circulo, curte_segue, sininho, moldura_rec).

Não existe busca no motor (a de `EfeitosProntos.tsx:249` é filtro de tela). Proposta: `destaq/acervo.py: buscar(texto, midia=None, usados=(), limite=3) -> dict`.
- Normaliza com `efeitos._norm` (:24) palavra a palavra; casa nome, etiqueta e um mapa único de sinônimos (fail = erro, queda; vitoria = celebracao, sucesso, torcida; dinheiro = cash, moeda, pix, grana; risada = comedia; choque = susto, impacto); reserva por `ETIQUETAS_MEME` (:733).
- Fontes: `memes.biblioteca()["memes"]` (:409), `efeitos_prontos.itens()` (:205; `listar_prontos()` só mostra os baixados), `sfx.NOMES`, emojis, `animacoes.CATALOGO`.
- Ordem: nome, etiqueta, sinônimo, reserva; próprio e aprovado sobem; já usado desce; "fora" nunca. Escolher à mão aprova, como em `ExtrasCorte.tsx`.

```json
{"q":"risada","etiqueta":"risada",
 "opcoes":[{"origem":"meme","ref":"yt_7_584S6QwrM","nome":"Risada do Grinch","midia":"som","dur":3.1,
            "url":"/api/memes/yt_7_584S6QwrM/arquivo?v=1","ganho_db":-3.0}],
 "para_baixar":[{"origem":"meme","ref":"yt_xNxS6pPmEMA","nome":"Risada estourada","midia":"som"}],
 "reserva":[{"origem":"emoji","ref":"chorando_de_rir"}],"enviar":true}
```
Uma opção: põe direto. Duas ou três: mostra. **Nenhuma baixada**, nesta ordem:
1. Reserva (emoji, sfx) entra já.
2. "Baixar e pôr": `POST /api/memes/baixar {"ids":[…]}` ou `/api/efeitos_prontos/baixar`. O item nasce com `estado:"esperando"`, o render pula com aviso e ele se completa quando `memes.um(id)["baixado"]`.
3. Enviar do aparelho (`POST /api/memes/upload`, entra aprovado) ou colar link (`POST /api/memes`). Para "tchau" e para imagem só resta isto ou emoji.

## (c) Música
| Pedido | Hoje |
|---|---|
| Escolher faixa | sim: `plano.musica={"modo":"faixa","faixa":"yt_…"}`; `cfg_do_corte` (musica_yt.py:545) liga `musica_edicao` |
| Mais alta, mais baixa | sim: 3 níveis (`VOLUMES` :37, 22/18/14 LU abaixo da voz) e `ajuste` −50 a +100% (−6 a +6 dB). **Só o do lote é lido (:572-578): gravar em `plano.musica`** |
| Abaixar na fala | sim, 8 dB fixos (`duck`, efeitos.py:701). "Abaixa mais" pede parâmetro novo |
| Repetir na batida; não acelerar com velocidade | sim (`plano_laco` :485; `musica_depois`) |
| Só num pedaço; várias; começar no meio da faixa | **não**: `Mistura.musica` é uma só, de 0 ao fim (:578, :650-675) |
| "Animada" | sem etiqueta; só bpm (`ritmo.analisar` :209) |
| Enviar música do aparelho | não há rota, só a pasta "livres": falta para o celular |

Degraus do chat: baixo, medio, alto, +40%, +100%, "já está no máximo"; para baixo até −50% e então oferece desligar. Baixar do YouTube exige o aviso aceito (409 sem ele, musica_api.py:102).

Falta: `Mistura.musicas=[(arquivo, ganho, ini, fim, comeco)]`. Cada pedaço usa `plano_laco` com total = fim − ini, pontas suaves e `adelay`; soma tudo e multiplica por **um** envelope. Mexe em `entradas`, `filtro`, `preparar_musica` (:691) e `musica_depois`. Pedaço por cima da música do vídeo todo: ela some e volta.
```json
"musicas":[{"id":"mu1","faixa":"yt_ab12","video":"V1","inicio":40,"fim":95,"comeco":12.5,"volume":"medio","ajuste":0,"ligado":true}]
```

## (d) Prévia ao vivo
`/api/memes/{id}/arquivo` (memes_api.py:282) respondeu 206 com faixa certa para mp4, m4a e png. Prontos (efeitos_prontos_api.py:161) e música (musica_api.py:119) usam o mesmo `FileResponse` (não testei). **Não há rota de sfx nem de emoji**: criar `GET /api/destaq/acervo/{origem}/{ref}/arquivo`.

| Item | Como desenhar |
|---|---|
| Clipe, imagem, emoji | `<video muted>` ou `<img>` na % de `pos` |
| screen (26 da lista), multiply (2) | mp4 original com `mix-blend-mode`. Diferença média para o FFmpeg: 1,6 em 255 (base sozinha: 0,9). Multiply não testado |
| chroma, luma (5) | cópia WebM VP9 com alfa, feita uma vez com a **mesma** chave: 1,5 em 255; 2 s em 960x540 levaram ~2 s |
| Tela cheia opaca (2) | direto |
| Animação | juntar `animacoes.eventos(id, t0, dur, W, H, params)` (:358, linhas Dialogue) ao .ass da prévia. `previa.mp4` é opaca, só miniatura |

Som:
- WebAudio com o `<video>` mudo. `decodeAudioData` abriu m4a, mp3, ogg, flac, wav e o som de mp4; item agendado para 1,234 s tocou em 1,2340 s. `GainNode` com o `ganho_db` do servidor (`video.volume` não passa de 1).
- Música longa: `<audio>` + `createMediaElementSource`, porque decodificar 4 min ocupa ~92 MB (conta). Abafar 8 dB nas falas (0,15/0,4/0,35 s, efeitos.py:328).
- A base leve precisa sair com a voz em −14 LUFS, senão o equilíbrio engana.
- Cancelar agendados ao pausar ou pular; pré-carregar os 2 próximos; no máximo 2 vídeos por cima da base (o teto de `Lugares`, extras_corte.py:167).

## (e) "Sugerir pra mim"
Rodei em seco nas transcrições em cache (19 vídeos, 34,8 min): ~1,3 s no total, com energia já em cache. São só quantidades; não avaliei se os momentos são bons. Todas recebem `palavras=[(ini, fim, texto)]` em tempo de origem.

| Função (efeitos.py) | Achou | Vira | Com densidade |
|---|---|---|---|
| `gatilhos_texto(palavras)` :187 + `picos_de_voz(palavras, db)` :248 → `escolher_enfases(cands, espaco, …, evitar)` :204 | 22 + 100 | zoom | 41 (1 a cada 20 s) |
| `gatilhos_meme(palavras, reacoes)` :737 | 41 | `midia` meme | 16 (1 a cada 45 s, sem dinheiro) |
| `achar_dinheiro` :37 + `rotulo_dinheiro` :163; `achar_numeros` :119 | 5; 9 | pop-up | todos |
| `gatilhos_comentario` :773 + `escolher_molde` :781 | 45 | texto | 1 por minuto (proposta) |
| `agendar_sfx(eventos)` :287 | não rodei | som junto do pop-up | 3 a cada 30 s |

- Novo: `sugerir(projeto, cfg) -> [op]`, com `por:"sugestao"`, `grupo` e `motivo`. São as mesmas operações da mão e do chat: apaga um a um ou o grupo inteiro.
- `_planejar_meme` e `_comentario_auto` (:1798) devolvem só o melhor: usar os gatilhos direto. Meme não baixado: não sugerir; oferecer baixar.
- O zoom automático da edição é de 8% e suave (renderizar.py:2209); o `zoom` "leve" é de 12% e rápido: criar intensidade "suave".
- Pop-up: o render só aceita o que ele mesmo acha (:2711-2734). Aceitar lista pronta, com o mesmo cartão.
```json
{"op":"efeito.inserir","tipo":"zoom","video":"V1","inicio":41.2,"fim":42.9,"intensidade":"suave","por":"sugestao","grupo":"sg1","motivo":"falou mais alto"}
```
**Projeto limpo precisa desligar os automáticos**, senão entram em dobro. Do acervo, vêm ligados: `popup_dinheiro`, `popup_numeros`, `zoom`, `zoom_enfase` e `comentarios` (config.py:154-161). A lista completa está em `motor.md`, que propõe `corte.manter_tudo` dentro de `renderizar_corte`: assim vale igual na prévia (pipeline.py:1292) e no final (:1843).

## Ordem sugerida
1. `tpad` com teste de memória, e o conserto de `_preparar_som`.
2. `manter_tudo` e tipo `midia` (imagem, som, avisos, modo seguro por item).
3. `buscar`, rotas de sfx e emoji.
4. Camadas e som na prévia.
5. `musicas` por pedaço e envio de música.
6. `sugerir`.

## Não conferi
WebView2 e PC fraco; tempo de achar o rosto na hora da operação; se o FFmpeg do instalador (BtbN) traz libvpx; VP9 com alfa em iPhone; GIF animado como meme; tempo real de download; qualidade das sugestões; sfx na narração.
