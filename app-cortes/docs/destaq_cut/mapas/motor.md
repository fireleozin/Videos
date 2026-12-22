# Motor de vídeo: o que o contrato do Destaq Cut precisa saber

Lido em `/home/user/Videos/app-cortes/cortes_app/` (commit 132e811). "Provei" = rodei numa cópia minha do motor: ensaio seco (tudo menos o FFmpeg final) num clipe de 20 s, ou medição nos 25 vídeos da GoPro (35,4 min). A máquina estava carregada: os tempos são teto.

**O essencial**
1. As chaves de hoje não bastam para o "Manter tudo": quatro ações automáticas não têm chave. Com tudo desligado, o clipe de 20,0 s saiu com 17,8 s; com quatro condições novas no motor (menos de 20 linhas), 20,0 s.
2. Riscar palavra pede uma função pequena e uma linha. Provei.
3. Congelar que acrescenta tempo já existe por dentro (`trecho["_congela"]`). Provei.
4. O `.ass` do dia inteiro sai em 1,5 a 4,6 s hoje e em 0,3 a 0,6 s com caches, byte a byte igual.
5. Texto livre cabe no `.ass` com funções que já existem: desenhei os três estilos em 9:16 e 16:9.
6. A base leve sai do `previa=True`, mas hoje ele lê o 4K até três vezes e grava um quadro-chave a cada ~8 s.

## Três relógios e a ordem na imagem
- **Origem** (`video` + segundos): trechos, `edicoes`, `desfoques`, `legenda_trocas`, `ocultar`.
- **Montado** (é o do `.ass`): `offset + pausas.mapear(t, ints)` (pausas.py:188; None = o pedaço saiu). Conversores: `editor_render.tempo_final(info_trechos, video, s)` 174 e `_janela(info_trechos, e, total)` 198. Só usam `video, orig_a, ints, offset, cold`: servem na prévia sem render.
- **Final**: `editor_render.mapear_tempo(pecas, t)` 1358, depois de velocidade e replay.

`corte["extras"]` (extras_corte.py:334) conta em tempo montado; no Destaq Cut use só `edicoes`.
Ordem: desfoque, enquadramento, congelar/zoom/tremor/transição/pronto (renderizar.py:2975), legenda (2977), velocidade e replay (3117). Legenda e texto não tremem, mas aceleram junto.

## (a) Edição completa, um trecho por vídeo, `tirar_pausas=false`
`renderizar_corte(corte, videos, transcricoes, cfg, pasta_trabalho, saida, progresso=None, previa=False)` 2103.

**Sem chave hoje**

| O que o motor faz sozinho | Onde (renderizar.py) | Prova |
|---|---|---|
| Procura outro fim para o último trecho | `_fim_com_respiro` 172, chamado em 2356 | 9 de 21 vídeos reais perderiam 0,18 a 2,44 s |
| Congela a última imagem se a fala seguinte vem colada | 2372 | 2 de 21 ganhariam 0,20 e 0,47 s |
| Tira imagem preta ou escura sem fala; congela a preta com fala | 2463-2497 | 20,0 s viraram 17,8 s |
| Junta trechos colados (vão < 0,05 s) | `_sem_sobreposicao` 888, em 2169 | dividido em 5,5 s voltou a ser um só e a transição posta ali sumiu |

**Com chave**

| Ação | Desliga com |
|---|---|
| Zoom de ênfase, 8% (2208) | `aparencia.memes.zoom_enfase=false` |
| Pop-up de R$ e de números (2712) | `aparencia.memes.popup_dinheiro=false` (leva os dois) |
| Comentários (2738) | `aparencia.memes.comentarios=false` |
| J-cut, come 0,3 s por emenda (925) | `cfg.jcut_edicao=false` |
| Preto entre capítulos (922) | `cfg.transicao_capitulos=false` |
| Sfx (2216) e música (2217) | `cfg.sfx_edicao`, `cfg.musica_edicao` (já desligados) |
| Gancho (2951) | `titulo_gancho=""` (a edição já nasce assim) |
| Selo da série, só 9:16 (2959) | `cfg.selo_serie_lote=""` |
| Selos de horário (1489) | `selos_ligado=false` |
| Emojis (2851) | `sem_emojis=true`, `aparencia.legenda.emoji=false` |
| Tela final (2948: também pega edição 9:16) | `cfg.usar_tela_final=false` |
| Marca, identidade, barra, logo | `aparencia.*.mostrar` (já desligados) |
| Palavra esticada, "CHAAAMA" (2947) | `cfg.esticar_enfase=false` |
| Planos por rosto (2399), só 9:16 de fonte deitada; não cortam tempo | `corte.modo="cinema"` |

O zoom do corte seco só roda com `tirar_pausas=true` (2206). Meme e comentário automáticos, cold open e punch-in não rodam em edição (2254, 2184, 2211). Limpeza da voz (`cfg.limpar_audio`), volume em -14 LUFS e fade de 0,2 s no fim continuam.

**`_plano_versao: 2` é obrigatório** (`_plano_v2` 1360): sem ele o bipe não é garantido (2163), volta o corte de som antigo de dado pessoal (2238) e palavras "duvidosas" somem da legenda (2629).

**Proposta.** `corte["manter_tudo"]=true` liga as quatro condições no motor. As chaves de `cfg` e `aparencia` entram em `pipeline.cfg_do_lote` 317, não dentro do render: `musica_yt.cfg_do_corte` 545 roda depois e religa a música que a pessoa escolher.
```json
{"id":"E1","edicao":true,"manter_tudo":true,"_plano_versao":2,"formato":"vertical","modo":"cinema",
 "trechos":[{"video":"v1","inicio":0,"fim":149.9}],"tirar_pausas":false,"legendas":true,"titulo_gancho":"",
 "selos_ligado":false,"sem_emojis":true,"extras":[],"edicoes":[],"riscos":[],"desfoques":[],"legenda_trocas":[]}
```

## (b) Tipo novo "texto"
1. editor_render.py: `TIPOS`, `DUR_PADRAO`, `DUR_FAIXA` (32-40) e um ramo em `normalizar_edicoes` 104, que hoje descarta "texto". `filtros_antes_legenda` (1029) e `pos_processar` (1194) já o ignoram. `MAX_EDICOES=40` (42) corta o excesso em silêncio: dê ao texto limite próprio e aviso.
2. Antes de renderizar.py:2951, converter com `_janela`.
3. `gerar_ass(..., textos=None)`: desenhar depois da legenda (legendas.py:1089) e antes dos comentários (1104), registrando em `ocupado`; comentário e pop-up passam a desviar dele.

Função que provei (`/home/user/wt/rascunho/motor/scripts/textos.py`, ~50 linhas):
`textos_na_tela(textos, W, H, ocupado, rostos_tempo, fim, cor_dinheiro) -> (eventos, faixas_em_que_a_legenda_cede)`.
Reaproveita `texto_tela` 55, `_fonte_pil` 206, `_largura` 221, `_ret_arredondado` 289 (tarja), `_ANIM_GANCHO` 303, `_linhas_cabendo` 376 e `zonas_rosto` 2692. Alta, média e baixa viram listas de alturas e ganha a de menor conflito, como em `_comentario` 2615 (peso 10 para o que já ocupa, 1 para rosto). Com x,y a posição é da pessoa e quem sai é a legenda, por `_legenda_cede` 2889.

Armadilhas:
- `_legenda_cede` só mexe nas linhas com `\pos` dos estilos 9:16. Em 16:9 (estilo Frase) não faz nada: testei.
- Use `\pos`, nunca `\move`: `_caixas_ass` (renderizar.py:1722), que evita sobreposição, só lê `\pos`. Camadas 12 e 13 estão livres.
- `texto_tela` tira emoji e quebra de linha; `_linhas_cabendo` descarta em silêncio o que passar do máximo de linhas.
- Âncora em pedaço cortado cai no começo do pedaço seguinte (174-195): esconda o item ou avise.
```json
{"id":"t1","tipo":"texto","video":"v1","inicio":83.2,"fim":85.7,"texto":"R$ 300 NO BOLSO","estilo":"verde",
 "posicao":"alta","x":null,"y":null,"tamanho":100,"animacao":"pop","ligado":true}
```

## (c) Aparência por projeto

| Pedido | Hoje | Falta |
|---|---|---|
| Tamanho | `aparencia.legenda.tamanho_pct`, 40 a 200 | nada |
| Cor, contorno, estilo (15), palavras por bloco | `cor`, `cor_destaque`, `contorno`, `estilo`, `max_palavras`, só 9:16 | 16:9 é branco fixo (legendas.py:962) e sem verde |
| Posição | `pos_y_pct` (teto: 75% da altura) | 16:9 |
| Caixa atrás | estilo "caixa" | opção no estilo "branca"; ligar/desligar caixa alta (`_Est.maiusc` 1894) |
| Cor do dinheiro | fixa | `cor_dinheiro` em legendas.py 1696, 1893, 2287; pop-up 2709, 2757, 2762, 2766; animacoes.py 27 |
| Ligar/desligar legenda | `corte.legendas` | nada |
| Trocar uma ocorrência | `corte.legenda_trocas` (`aplicar_trocas` 3157) | nada |
| Trocar sempre | `cfg.censura`, uma palavra, do canal | mesclar as trocas do projeto |
| Hora em algarismo | opção do canal | aceitar por lote (pipeline.py:340 só lê placa e bipe) |

`cfg_do_lote` não lê aparência do lote. Mescle sobre a aparência pronta, não sobre a salva: `cfg["aparencia_canais"] = {canal: config.mesclar(config.aparencia(cfg), projeto["aparencia"])}`. Num canal que nunca salvou estilo, mesclar no salvo desliga os campos antigos (config.py:301). Chave nova passa por `_conforme_padrao`: testei `cor_dinheiro`.

"R$" só entra quando ele não diz a moeda (numeros.py:309): "ganhei trezentos" vira "R$ 300"; "trezentos reais" vira "300 reais", tudo verde. Para ser sempre "R$ 300" falta uma opção.
```json
{"aparencia":{"legenda":{"cor_dinheiro":"#3EE58A","tamanho_pct":120,"pos_y_pct":66,"caixa":false}},
 "legendas":true,"trocas":[{"de":"mesmo","para":"memo","onde":"todas"}]}
```

## (d) Só o `.ass`, sem renderizar
`gerar_ass(palavras, total, titulo, ap, modo, censura, caminho, largura, altura, mostrar_legendas, fim_legendas, popups, comentarios, outras_vozes, rostos_tempo, planos, selos, selo_serie, duvidosas, evitar, emojis_legenda, selo_parte, hora_algarismo)` legendas.py:902. `palavras` = `[(ini, fim, palavra, idx_trecho)]` em tempo montado, só aritmética (renderizar.py:2586-2661).

Só `rostos_tempo` (`_rostos_no_tempo` 1029), `planos` (`_inicios_planos` 1002) e a quebra de bloco na troca de plano dependem de ler a imagem, e só em 9:16 de fonte deitada com modo auto, rosto ou duplo. Em 16:9, celular em pé e "cinema" o resultado é exato sem ler vídeo. No lugar: `rostos_tempo=[]` e `planos=[(offset, "cinema")]`; com a base pronta, use os que ela gravou por vídeo.

| Medido | Hoje | Com caches |
|---|---|---|
| Dia inteiro (2.820 palavras), 9:16 | 1,5 a 3,2 s | 0,43 a 0,62 s |
| Dia inteiro, 16:9 | 2,9 a 4,6 s | 0,29 a 0,37 s |
| Um vídeo de 2,4 min | 0,10 a 0,12 s | 0,03 a 0,06 s |

Caches: `numeros._toks` e `_n`, `narracao._norm`, `_largura` e o `_frases` refeito dentro do laço (legendas.py:1084). Nenhuma regra muda.

**Refazer só o vídeo mexido ainda não dá o mesmo resultado:** 34 de 2.754 eventos mudaram, porque a linha 882 olha se houve número convertido na lista inteira. Com uma regra local (duas linhas), sobrou 1 evento, 0,09 s na emenda. Isso muda ~1% das legendas atuais: rode os testes de legenda.

Contrato: uma função pura (sugestão: `montar_tempo(corte, transcricoes, infos)`, que devolve os `info_trechos` leves e as palavras), usada pelo render e pela prévia, com a mesma grade de quadros (`q`, 2457). O `ffprobe` custou 0,26 s por vídeo: guarde duração e fps no projeto. Animações do app entram no mesmo arquivo por `animacoes.eventos(anim_id, t0, dur, W, H, params)` 358. Já existem `POST /api/lotes/{lote}/legenda` (palavras com tempo, para riscar) e `GET /api/busca_fala` (editor_api.py:396 e 426); o `t_corte` de `linhas_da_fala` 3194 não desconta riscos.

## (e) Base leve
`renderizar_corte(previa=True)` com o JSON de (a), um vídeo, `legendas:false`, `edicoes:[]`: 540p, até 30 fps, com HDR convertido, placa, bipe e volume.

Medido num clipe real de 12,1 s (4K, 30 fps). A carga era de 25 a 39 em 4 núcleos: só as proporções valem.

| Etapa | Tempo | Proporção |
|---|---|---|
| Referência: um FFmpeg que só reduz o 4K para 540p | 32 s | 1,0 |
| Montagem no motor, 16:9 / 9:16 cinema | 39 / 51 s | 1,2 / 1,6 |
| Leitura de brilho (some com `manter_tudo`) | 26 a 30 s | 0,8 a 0,9 |
| Procura de placas, a mais | ~57 s | 1,8 |

Ajustes:
- acrescentar `-g` nos argumentos (3088): saíram 3 quadros-chave em 12 s, e o player trava ao pular corte;
- montar a partir de `copia_leve.criar(caminho, inicio, fim, inf)` 117 (720p, já SDR, um quadro-chave por segundo, sem som), que a procura de placas já cria: sobra uma leitura do 4K. Não provei. Ela não existe para vídeo de até 720p nem com mais de 30 min (`MAX_TRECHO`);
- `corte.desfocar` (passageiros) é ignorado na prévia (2517); `desfoques` à mão valem;
- o volume é nivelado por vídeo na base e no conjunto no final: pode soar um pouco diferente;
- `placas.placas_do_trecho(caminho, inicio, fim, ..., cortes)` 801 guarda por início, fim e cortes: a busca da base não serve ao final cortado. Guarde as trilhas do vídeo inteiro e filtre em `editor_render.areas_borrar` 526.

**Enquadramento.** `modo` (auto, rosto, duplo, cinema) é do corte todo (2381), mas o motor já aceita por trecho os campos internos `_amostras` e `_modo` (2387): provei "rosto" até 10 s e "cinema" depois. Use isso também para o final repetir a decisão da base; hoje cada pedaço cortado é reanalisado e pode enquadrar diferente. Posição livre (x, y, zoom) não existe, fora `vistas_gopro`. Trocar o enquadramento refaz a base daquele vídeo. Chave: `editor_render.chave_cache(arquivo, tamanho, mtime, formato, modo, desfoques, placas_ignoradas, ocultar, vistas, versao_motor)` 1433.

## (f) O que existe e o que falta

| Pedido | Existe | Falta |
|---|---|---|
| Rampa de velocidade | constante, 0,5x a 2x (131; 3x vira 2x) | degraus: `_pecas(total, vels, replays)` 1153 aceitou 4 de 0,2 s; mínimo 0,1 s cada |
| Raiva | tremor até 3 s; sons "Soco" e "Boom de explosão" | vermelho: testei com o tremor num só `_ramo` 1005 |
| Título temporário | gancho só em t=0, 3,5 a 6 s | nada além do "texto" |
| To be continued | nada pronto | `_congela` + texto + som |
| Riscar palavra | não existe | `corte["riscos"]` |
| Acelerar pausa | não existe | velocidade nos vãos de `pausas.intervalos` 77 |

**Raiva**, filtro testado: `colorchannelmixer=rr=1.15:gg=0.45:bb=0.42,eq=contrast=1.15:saturation=1.1,vignette=angle=PI/4.5`. Grave como três edições com o mesmo `grupo`, para desfazer junto.

**Congelar.** O tipo `congelar` (1071) não acrescenta tempo: a imagem para e o som segue. `{"video":"v1","inicio":0,"fim":5.5,"_congela":1.5}` acrescenta: 20,0 s viraram 21,5 s. No meio do vídeo, só funciona com a condição que não junta trechos.

**Riscar.**
```json
"riscos":[{"id":"r1","video":"v1","inicio":3.0,"fim":3.8,"texto":"caraca","ligado":true}]
```
Depois de renderizar.py:2459: `rel = _subtrair(rel, q(x0), q(x1))` (324). Provei: a palavra some da legenda sozinha (2611-2613) e volta com `ligado:false`; a emenda já tem microfade de 8 ms. Fim da palavra: `pausas._fim_real` 71. Nas transcrições reais, 55% das palavras estão coladas dos dois lados (33% das muletas, como "né" e "mano"): o corte cai no meio da fala e deve encostar no ponto mais baixo do som ali perto. Riscar só "trezentos" deixa "reais" solto: ofereça o par.

**Acelerar pausa.** Os vãos viram `vels` extras em `pos_processar` 1182, fora do limite de 40, com volume menor; `tem_efeito_de_tempo` 1353 precisa saber. São 134 pausas, 14 de 35 min; a 3x sobrariam 4,7 min. Custa uma segunda codificação do vídeo inteiro, como toda velocidade.

O código das quatro condições, dos riscos e da linha 882 está em `/home/user/wt/rascunho/motor/remendo.diff`. Apaguei as cópias do motor por causa do disco: para repetir os testes de `scripts/`, copie `app-cortes` para `motor/app` e `motor/app2` e aplique o diff na segunda.

## Avisos para o contrato
- Cada corte vira um trecho; acima de 10 o motor monta em blocos com `.mkv` intermediário (2823). Riscos não contam: ficam dentro do trecho.
- Duplicar um pedaço: a edição cai sempre na primeira cópia (provei). O item precisa guardar o id do trecho.
- Há uma música só para o vídeo todo, sem início nem fim.
- Meme da biblioteca posto à mão não existe em edição; só "pronto" e animação.
- `ajustar_animacao_editor` (extras_corte.py:299) pode atrasar em até 3 s, ou descartar, a animação posta à mão. No Destaq Cut precisa de `"fixo":true`.
- O modo seguro tira os `pronto` da pessoa, inclusive os sons (2094), e não devolve `placas_borradas` ao corte (2135).
- `PUT /api/lotes/{lote}/plano` não valida `edicoes` (o render descarta calado) e responde 409 enquanto o lote processa (servidor.py:789): o Destaq Cut precisa de rota própria.

**Não conferi:** como os riscos soam, o tamanho dos `.mkv` em projetos longos e nada em Windows.
